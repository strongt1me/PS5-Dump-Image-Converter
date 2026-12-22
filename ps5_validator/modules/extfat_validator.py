"""
PS5 Dump Validator – .extfat Datei-Prüfung
Streaming-Read, SHA-256, exFAT-Struktur-Parsing (Boot-Sektor).
"""
from __future__ import annotations

import struct
from pathlib import Path
from typing import Callable

from ps5_validator.core.validator_base import (
    GEMEINSAME_MELDUNGEN, BaseValidator, ValidationResult,
)
from ps5_validator.modules.ffpfs_validator import _ensure_mkpfs_importable
from ps5_validator.utils.exfat_bearbeiten import _satz_pruefsumme
from ps5_validator.utils.hashing import sha256_stream
from ps5_validator.utils.file_io import fmt_bytes
from ps5_validator.utils.logger import get_logger

# exFAT Boot-Sektor Signatur (Offset 0x1FE): 0x55AA
EXFAT_BOOT_SIG = b"\x55\xAA"
# exFAT OEM-Name (Offset 0x03): "EXFAT   " (8 Bytes)
EXFAT_OEM_NAME = b"EXFAT   "
# Sektor-Grösse für exFAT-Parsing
SECTOR_SIZE    = 512


def _genau(anzahl: int) -> str:
    """Groesse gerundet und byte-genau - ein fehlender Block ginge sonst in
    der Rundung unter ("nennt 6.1 MB, hat nur 6.1 MB")."""
    return f"{fmt_bytes(anzahl)} ({anzahl:,} Bytes)".replace(",", ".")


#: Die Befunde als Vorlagen (Durchsicht, Runde 17) - deutsch als Vorgabe,
#: uebersetzt ueber ``texte=`` (Praefix "validator." in i18n).
MELDUNGEN: dict[str, str] = {
    **GEMEINSAME_MELDUNGEN,
    "exfat_sektorgroesse": "Sektorgröße im Boot-Sektor ungültig (BytesPerSectorShift={wert}).",
    "exfat_boot_signatur": "Boot-Signatur ungültig (0x55AA erwartet).",
    "exfat_kein_oem": ("Kein exFAT-OEM-Name gefunden (gefunden: '{oem}'). "
                       "Möglicherweise kein exFAT-Container oder beschädigt."),
    "exfat_zu_klein": "Datei zu klein für Boot-Sektor (<512 Bytes).",
    "exfat_boot_pruefsumme": ("Die Prüfsumme der Boot-Region stimmt nicht (berechnet {soll}, "
                              "gespeichert {ist}): Der Anfang des Abbilds ist beschädigt."),
    "exfat_boot_pruefsumme_ok": "in Ordnung",
    "exfat_boot_lesefehler": "Boot-Sektor Lesefehler: {fehler}",
    "exfat_abgeschnitten": ("Abbild abgeschnitten: Der Boot-Sektor nennt {soll}, "
                            "die Datei hat nur {ist} (es fehlen {fehlend}). "
                            "Typisch für eine abgebrochene Kopie oder Übertragung – die Datei "
                            "neu kopieren oder neu erzeugen."),
    "exfat_lesefehler_beschaedigt": "{anzahl} Lesefehler – Container beschädigt.",
    "exfat_inhalt_defekt": ("Das Inhaltsverzeichnis des Abbilds ist beschädigt ({fehler}) – "
                            "die Dateien darin lassen sich nicht lesen."),
    "exfat_inhalt_name": ("Das Inhaltsverzeichnis enthält einen Namen, den dieses System nicht lesen kann "
                          "({fehler}). Die Dateien im Abbild wurden deshalb nicht durchgesehen."),
    "exfat_inhalt_leer": "Das Abbild enthält keine Dateien.",
    "exfat_inhalt_eintrag": ("Das Inhaltsverzeichnis des Abbilds ist beschädigt: Im Ordner '{ordner}' steht ein ungültiger "
                             "Eintrag (Art {art}) – die Dateien darin lassen sich nicht lesen."),
    "exfat_inhalt_pruefsumme": ("Das Inhaltsverzeichnis des Abbilds ist beschädigt: Im Ordner '{ordner}' stimmt die "
                                "Prüfsumme eines Dateieintrags nicht (berechnet {soll}, gespeichert {ist})."),
    "exfat_inhalt_verwaist": ("Im Abbild sind {groesse} belegt ({anzahl} Cluster), die zu keiner Datei im "
                              "Inhaltsverzeichnis gehören – möglicherweise fehlen Dateien, oder ein Ordner ist beschädigt."),
}

# ── Rohe Verzeichniseintraege ────────────────────────────────────────────────
# Der Leser (``mkpfs.exfat.ExfatReader``) uebergeht jeden Eintrag, den er nicht kennt, und prueft keine Pruefsumme.
# Gesamtpruefung 22.12.2026, Runde 2: Ein Unterordner aus Zufallsbytes, 0xFF oder Nullen ergab deshalb nur weniger
# Dateien - und das Urteil OK. ``_durchsicht`` sieht jeden Eintrag roh an, bevor der Leser ihn deutet.
_EXFAT_BITMAP, _EXFAT_UPCASE, _EXFAT_DATEI, _EXFAT_STROM = 0x81, 0x82, 0x85, 0xC0
#: Benutzte Eintraege (Bit 7 gesetzt), die kein Schreiber ausserhalb eines Dateisatzes hinterlaesst: Pflichteintraege, die
#: exFAT 1.00 nicht kennt (0x80-0x9F ausser Bitmap, Upcase, Name des Volumes und Datei; 0xC3-0xDF), und Folgeeintraege
#: ohne festgelegte Bedeutung (0xE2-0xFF). Ohne Befund bleiben: geloeschte Eintraege (Bit 7 aus), unbekannte
#: Zusatzeintraege 0xA0-0xBF (die muss jeder Leser uebergehen) und liegengebliebene Folgeeintraege bekannter Art
#: (Strom 0xC0, Name 0xC1, Zugriffsrechte von Windows CE 0xC2, Hersteller 0xE0/0xE1). fsck.exfat ist strenger.
_EXFAT_KEINE_ART = frozenset({0x80, 0x84, *range(0x86, 0xA0), *range(0xC3, 0xE0), *range(0xE2, 0x100)})
#: Groesste Belegungstabelle (ein Bit je Cluster), die fuer das Zaehlen der belegten Cluster gelesen wird - bei 4-KiB-Clustern
#: sind das 2 TiB; ein 100-GB-Abbild braucht 3,2 MiB (4 KiB je Cluster) bzw. 0,4 MiB (32 KiB).
_BITMAP_MAX = 64 * 1024 * 1024


class _Verzeichnisschaden(Exception):
    """Ein roher Verzeichniseintrag, der sicher beschaedigt ist: die Kennung des Satzes und seine Werte."""

    def __init__(self, kennung: str, **werte: object) -> None:
        super().__init__(kennung)
        self.kennung, self.werte = kennung, werte


def _durchsicht(leser: type) -> type:
    """Leitet von ``ExfatReader`` einen Leser ab, der auf demselben Gang jeden Verzeichniseintrag roh ansieht.

    Erst hier und nicht als Klasse des Moduls, weil mkpfs spaet geladen wird (``_ensure_mkpfs_importable``). Was er
    beanstandet (``_Verzeichnisschaden``), schreibt kein Schreiber - gemessen an allen heilen Bauformen der
    Gesamtpruefung (Schreiber und Editor des Programms, mkfs.exfat, Dump Forge, mit und ohne FAT-Kette):

    * ein benutzter Eintrag einer Art, die es nicht gibt (``_EXFAT_KEINE_ART``) - Zufallsbytes, 0xFF;
    * ein Dateieintrag ohne seine Folgeeintraege (der Leser uebergeht ihn still, die Datei fehlt dann einfach);
    * ein Satz, dessen Pruefsumme nicht stimmt - er wurde nach dem Schreiben veraendert (Windows zeigt eine solche
      Datei nicht mehr an).

    Ein genullter Unterordner sieht dagegen aus wie ein leerer. Ihn verraten nur die Cluster seiner Dateien, die in der
    Belegungstabelle weiter als belegt stehen (``verwaist``) - ein Hinweis, kein Urteil: Auch ein Datentraeger, der
    nicht sauber ausgehaengt wurde, hat solche Cluster.
    """

    class Durchsicht(leser):
        ordner = ""                               # der Ordner, dessen Eintraege gerade gelesen werden
        gebraucht = 0                             # Cluster der gefundenen Dateien, Ordner und Tabellen
        ungewiss = False                          # Eintrag mit Cluster, aber ohne Laenge: die Rechnung ginge nicht auf
        bitmap: "tuple[int, int] | None" = None   # erster Cluster und Laenge der Belegungstabelle

        def _walk_directory(self, first_cluster, no_fat_chain, length, rel_dir):
            self.ordner = rel_dir
            return super()._walk_directory(first_cluster, no_fat_chain, length, rel_dir)

        def _read_directory_entries(self, first_cluster, no_fat_chain, length):
            eintraege = list(super()._read_directory_entries(first_cluster, no_fat_chain, length))
            ordner, cluster = self.ordner or "/", self.geometry.cluster_size
            nummer = 0
            while nummer < len(eintraege):
                art = eintraege[nummer][0]
                if art == _EXFAT_DATEI:
                    folge = eintraege[nummer][1]
                    satz = eintraege[nummer:nummer + 1 + folge]
                    if not folge or len(satz) <= folge or satz[1][0] != _EXFAT_STROM:
                        raise _Verzeichnisschaden("exfat_inhalt_eintrag", ordner=ordner, art="0x%02X" % art)
                    soll, ist = _satz_pruefsumme(b"".join(satz)), struct.unpack_from("<H", satz[0], 2)[0]
                    if soll != ist:
                        raise _Verzeichnisschaden("exfat_inhalt_pruefsumme", ordner=ordner,
                                                  soll="0x%04X" % soll, ist="0x%04X" % ist)
                    erster, laenge = struct.unpack_from("<IQ", satz[1], 0x14)
                    if erster >= 2:
                        self.gebraucht += -(-laenge // cluster)
                        self.ungewiss = self.ungewiss or not laenge
                    nummer += 1 + folge
                    continue
                if art in _EXFAT_KEINE_ART:
                    raise _Verzeichnisschaden("exfat_inhalt_eintrag", ordner=ordner, art="0x%02X" % art)
                if art in (_EXFAT_BITMAP, _EXFAT_UPCASE):
                    erster, laenge = struct.unpack_from("<IQ", eintraege[nummer], 0x14)
                    self.gebraucht += -(-laenge // cluster)
                    if art == _EXFAT_BITMAP and self.bitmap is None:
                        self.bitmap = (erster, laenge)
                nummer += 1
            return iter(eintraege)

        def verwaist(self) -> int:
            """Wie viele Cluster belegt sind, ohne einer gefundenen Datei zu gehoeren; 0 auch, wenn es sich nicht rechnen laesst."""
            geo = self.geometry
            noetig = (geo.cluster_count + 7) // 8
            if self.ungewiss or self.bitmap is None or not 0 < noetig <= min(self.bitmap[1], _BITMAP_MAX):
                return 0
            try:
                tabelle = bytearray()
                for nummer in self._iter_clusters(self.bitmap[0], False, noetig):
                    self._fh.seek(self._cluster_byte_offset(nummer))
                    tabelle += self._fh.read(geo.cluster_size)
                wurzel = sum(1 for _ in self._iter_clusters(geo.root_dir_cluster, False, 0))
            except (OSError, ValueError):
                return 0
            if len(tabelle) < noetig:
                return 0
            del tabelle[noetig:]
            if geo.cluster_count % 8:
                tabelle[-1] &= (1 << geo.cluster_count % 8) - 1
            return max(0, int.from_bytes(tabelle, "little").bit_count() - self.gebraucht - wurzel)

    return Durchsicht


class ExtfatValidator(BaseValidator):
    """Validiert eine .extfat Container-Datei."""

    MELDUNGEN = MELDUNGEN

    def __init__(
        self,
        progress_cb: Callable | None = None,
        cancel_flag: Callable | None = None,
        verbose: bool = False,
        texte: dict | None = None,
    ) -> None:
        super().__init__(progress_cb, cancel_flag, verbose, texte=texte)
        self._log = get_logger()

    def _volumen_bytes(self, boot: bytes, result: ValidationResult) -> int:
        """Die Volumengroesse laut Boot-Sektor in Bytes, 0 wenn unbrauchbar.

        VolumeLength (Offset 0x48, 8 Bytes) zaehlt Sektoren,
        BytesPerSectorShift (0x6C) liegt laut exFAT-Spezifikation zwischen
        9 und 12 (512 bis 4096 Bytes je Sektor).
        """
        if len(boot) < 0x70:
            return 0
        sektoren = struct.unpack_from("<Q", boot, 0x48)[0]
        verschiebung = boot[0x6C]
        if not 9 <= verschiebung <= 12:
            # Beschaedigt, nicht nur ein Hinweis (Gesamtpruefung 22.12.2026: BytesPerSectorShift 0 und 13 ergaben
            # "BESTANDEN: WARNING", obwohl der Leser das Abbild ablehnt - und Groessen- und Pruefsummenprobe entfielen).
            result.set_corrupted(self._text("exfat_sektorgroesse", wert=verschiebung))
            return 0
        return sektoren << verschiebung

    def _boot_region_defekt(self, fpath: Path, boot: bytes, result: ValidationResult) -> bool:
        """Haelt die Boot-Region gegen ihre Pruefsumme (exFAT-Spezifikation, 3.1.x).

        Die Sektoren 0 bis 10 ergeben eine 32-Bit-Summe (rotieren, addieren);
        Sektor 11 wiederholt sie. Sektor 0 zaehlt ohne VolumeFlags (Offset 106,
        107) und PercentInUse (112) - die aendern sich im Betrieb.

        Gemessen am 04.11.2026 an 20 fremden Abbildern von E: und am eigenen:
        alle bestehen. Die **Sicherungsregion** (Sektoren 12 bis 23) dagegen
        ist bei 19 der 20 fremden leer - ihr Vergleich wuerde gesunde Abbilder
        beanstanden und unterbleibt deshalb.

        Matrixlauf vom selben Tag: Ein verfaelschter Pruefsummen-Sektor ging
        bis dahin als ``OK`` durch.

        Returns:
            True, wenn die Summe nicht stimmt (Ergebnis ist dann gesetzt).
        """
        verschiebung = boot[0x6C] if len(boot) > 0x6C else 0
        if not 9 <= verschiebung <= 12:
            return False                      # als Sektorgroesse schon gemeldet
        sektor = 1 << verschiebung
        try:
            with open(fpath, "rb") as fh:
                region = fh.read(12 * sektor)
        except OSError as exc:
            self._log.info(f"Boot-Region nicht lesbar: {exc}")
            return False
        if len(region) < 12 * sektor:
            return False                      # zu kurz - die Groessenpruefung meldet es
        summe = 0
        for i, byte in enumerate(region[:11 * sektor]):
            if i in (106, 107, 112):
                continue
            summe = ((((summe & 1) << 31) | (summe >> 1)) + byte) & 0xFFFFFFFF
        gespeichert = struct.unpack_from("<%dI" % (sektor // 4), region, 11 * sektor)
        if all(wert == summe for wert in gespeichert):
            result.summary["boot_checksum"] = self._text("exfat_boot_pruefsumme_ok")
            return False
        abweichend = next(wert for wert in gespeichert if wert != summe)
        result.summary["boot_checksum"] = "0x%08X" % abweichend
        result.set_corrupted(self._text("exfat_boot_pruefsumme", soll="0x%08X" % summe,
                                        ist="0x%08X" % abweichend))
        return True

    def _inhalt_beanstandet(self, fpath: Path, result: ValidationResult) -> bool:
        """Geht das Inhaltsverzeichnis einmal durch - nur FAT und Verzeichnisse, keine Nutzdaten.

        Bis dahin sah Aufgabe 8 von einem ``.exfat`` nur die Boot-Region (Gesamtpruefung 22.12.2026: Wurzelverzeichnis
        genullt, der Leser findet 0 Dateien, Urteil ``OK``). Gelesen wird mit dem Leser, mit dem das Programm ein
        ``.exfat`` auch entpackt und umwandelt (``mkpfs.exfat.ExfatReader``, wie ``FfpfsValidator._check_exfat_inner``
        beim exFAT-Abbild im Container):

        * Der Leser scheitert am Aufbau (Clusterkette, Verzeichnis hinter dem Dateiende, Schleife): beschaedigt.
        * Ein Verzeichnis enthaelt einen ungueltigen Eintrag oder einen Satz mit falscher Pruefsumme: beschaedigt
          (``_durchsicht``, Runde 2 - der Leser allein ueberging solche Eintraege, und es blieb beim Urteil OK).
        * Cluster sind belegt, gehoeren aber zu keiner gefundenen Datei (so sieht ein genullter Unterordner aus): ein
          Hinweis.
        * Er findet keine einzige Datei: beanstandet, wie beim exFAT-Abbild im Container (``pfs_exfat_leer``).
        * Er lehnt einen Namen ab (Steuerzeichen; unter Windows auch ``:`` und ``\\``, die unter Linux gewoehnliche
          Zeichen sind): kein Schaden, nur ein Hinweis.
        * Alles andere (mkpfs fehlt, Lesefehler, Speicher, Ordnertiefe) ist kein Urteil ueber die Datei; Lesefehler
          meldet der Durchgang danach.

        WELCHE Dateien im Abbild liegen, wird nicht bewertet: Heile, mit dem Editor bearbeitete Abbilder ohne
        ``eboot.bin`` wechselten sonst ihr Urteil (gemessen an den Bauformen der Gesamtpruefung).

        Returns:
            True, wenn ein Urteil gefallen ist (beschaedigt oder beanstandet).
        """
        if not _ensure_mkpfs_importable():
            return False
        try:
            from mkpfs.exfat import ExfatError, ExfatReader
        except ImportError as exc:
            self._log.info(f"Inhaltsverzeichnis nicht geprüft: {exc}")
            return False
        try:
            with open(fpath, "rb") as fh:
                leser = _durchsicht(ExfatReader)(fh)
                dateien = sum(1 for _ in leser.iter_files())
                verwaist = leser.verwaist()
        except _Verzeichnisschaden as exc:
            result.set_corrupted(self._text(exc.kennung, **exc.werte))
            return True
        except ExfatError as exc:
            if "invalid entry name" in str(exc):
                result.add_error(self._text("exfat_inhalt_name", fehler=exc))
                return False
            result.set_corrupted(self._text("exfat_inhalt_defekt", fehler=exc))
            return True
        except Exception as exc:
            self._log.info(f"Inhaltsverzeichnis nicht prüfbar: {exc}")
            return False
        result.summary["image_files"] = dateien
        if not dateien:
            result.set_failed(self._text("exfat_inhalt_leer"))
            return True
        if verwaist:
            result.add_error(self._text("exfat_inhalt_verwaist", anzahl=verwaist,
                                        groesse=fmt_bytes(verwaist * leser.geometry.cluster_size)))
        return False

    def validate(self, path: str) -> ValidationResult:
        result = ValidationResult(mode="extfat")
        fpath  = Path(path)

        # ── Existenz prüfen ──────────────────────────────────────────────────
        if not fpath.exists():
            result.set_missing(self._text("datei_fehlt", pfad=path))
            return result
        if not fpath.is_file():
            result.set_failed(self._text("keine_regulaere_datei", pfad=path))
            return result

        try:
            file_size = fpath.stat().st_size
        except OSError as exc:
            result.set_failed(self._text("groesse_unlesbar", fehler=exc))
            return result

        if file_size == 0:
            result.set_corrupted(self._text("datei_leer"))
            return result

        self._log.info(f"Starte exFAT-Validierung: {fpath.name} ({fmt_bytes(file_size)})")
        result.summary["file_size"]     = fmt_bytes(file_size)
        result.summary["files_scanned"] = 1

        # ── exFAT Boot-Sektor parsen ─────────────────────────────────────────
        parse_ok     = False
        cluster_count = 0
        volumen_bytes = 0
        try:
            with open(fpath, "rb") as fh:
                boot = fh.read(SECTOR_SIZE)

            if len(boot) >= SECTOR_SIZE:
                # OEM-Name prüfen (Offset 3, 8 Bytes)
                oem = boot[3:11]
                if oem == EXFAT_OEM_NAME:
                    parse_ok = True
                    # Boot-Signatur prüfen (Offset 510)
                    if boot[SECTOR_SIZE - 2:SECTOR_SIZE] != EXFAT_BOOT_SIG:
                        result.add_error(self._text("exfat_boot_signatur"))
                    # Cluster-Anzahl (Offset 0x5C, 4 Bytes LE)
                    if len(boot) >= 0x60:
                        cluster_count = struct.unpack_from("<I", boot, 0x5C)[0]
                    volumen_bytes = self._volumen_bytes(boot, result)
                    self._log.info(f"exFAT erkannt | Cluster: {cluster_count}")
                else:
                    # Ohne den Namen "EXFAT   " im Boot-Sektor ist es kein
                    # exFAT-Abbild - die Spezifikation schreibt ihn vor. Bis
                    # zum 04.11.2026 war das nur ein Hinweis ("BESTANDEN:
                    # WARNING"): Eine leere Textdatei und ein Abbild mit
                    # zerstoertem Anfang galten als bestanden.
                    oem_str = oem.decode("ascii", errors="replace").strip()
                    result.set_corrupted(self._text("exfat_kein_oem", oem=oem_str))
            else:
                result.set_corrupted(self._text("exfat_zu_klein"))

        except OSError as exc:
            result.add_error(self._text("exfat_boot_lesefehler", fehler=exc))

        result.summary["exfat_detected"]   = parse_ok
        result.summary["cluster_count"]    = cluster_count
        if result.status == "CORRUPTED":
            return result                     # das Urteil steht - Lesen und Hashen brachte nichts mehr

        # ── Groesse gegen den Boot-Sektor ────────────────────────────────────
        # Bis v1.9.24 fehlte dieser Vergleich. Eine abgebrochene Kopie oder
        # Uebertragung las sich ohne Lesefehler bis zu ihrem (zu fruehen)
        # Ende, und Aufgabe 8 meldete "OK" - gemessen am 17.09.2026 an einem
        # auf 1 MB gekuerzten Abbild. Ein vom Programm gebautes .exfat ist
        # genau VolumeLength Sektoren gross (12 von 12 Abbildern gemessen).
        if volumen_bytes:
            result.summary["volume_size"] = fmt_bytes(volumen_bytes)
            if file_size < volumen_bytes:
                fehlend = volumen_bytes - file_size
                result.summary["missing_bytes"] = fehlend
                result.set_corrupted(self._text(
                    "exfat_abgeschnitten", soll=_genau(volumen_bytes),
                    ist=_genau(file_size), fehlend=_genau(fehlend)))
                return result

        # ── Pruefsumme der Boot-Region ───────────────────────────────────────
        if parse_ok and self._boot_region_defekt(fpath, boot, result):
            return result

        # ── Inhaltsverzeichnis ───────────────────────────────────────────────
        # Nur nach einem Boot-Sektor ohne Befund: Mit ungueltiger Boot-Signatur lehnte der Leser das Abbild
        # schon am Anfang ab, und aus dem Hinweis von oben wuerde "beschaedigt".
        if parse_ok and not result.errors and self._inhalt_beanstandet(fpath, result):
            return result

        # ── Vollständiger Streaming-Read + SHA-256 ───────────────────────────
        read_errors: list[str] = []
        file_hash = ""
        try:
            with open(fpath, "rb") as fh:
                file_hash, read_errors = sha256_stream(
                    fh,
                    total_size=file_size,
                    progress_cb=lambda d, t: self._report_progress(d, t, fpath.name),
                    cancel_cb=self._is_cancelled,
                    lesefehler=self._vorlage("lesefehler_byte"),
                )
        except OSError as exc:
            result.set_corrupted(self._text("datei_unlesbar", fehler=exc))
            return result

        if self._is_cancelled():
            result.set_skipped(self._text("abgebrochen_ungelesen"))
            return result

        result.hashes[fpath.name] = file_hash
        result.summary["read_errors"] = read_errors

        if read_errors:
            for e in read_errors:
                result.add_error(e)
            result.set_corrupted(self._text("exfat_lesefehler_beschaedigt",
                                            anzahl=len(read_errors)))
        # Sonst bleibt der Stand stehen. Bis v1.9.24 stand hier
        # ``result.status = "OK"`` - eine ungueltige Boot-Signatur (add_error
        # oben) wurde damit wieder zu "OK". Der Zweig "kein exFAT-Name -> WARNING"
        # ist seit dem 04.11.2026 weg: Dieser Fall endet weiter oben als beschaedigt.

        self._log.info(
            f"exFAT-Validierung abgeschlossen: {result.status} | SHA-256: {file_hash[:16]}..."
        )
        return result
