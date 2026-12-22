"""
PS5 Dump Validator – .ffpfs / .ffpfsc Datei-Prüfung
Streaming-Read, SHA-256, Magic-Header-Check, Verschachtelungsprüfung,
Entpackprüfung der komprimierten Nutzdaten.

PFS-Image-Header-Struktur (erzeugt von mkpfs pack file):
  Offset 0x00  int64  version  = 2          (PFS-Version)
  Offset 0x08  int64  magic    = 0x1332A0B  (PFS_MAGIC)

PFSC-Block-Header (innerhalb des PFS-Images):
  Offset 0x00  int32  magic    = 0x43534650 (PFSC_MAGIC = "PFSC")
  Offset 0x04  int32  unk4     = 0
  Offset 0x08  int32  unk8     = 6
  Offset 0x0C  int32  block_sz = 65536
"""
from __future__ import annotations

import re
import struct
import sys
from pathlib import Path
from typing import Callable

from ps5_validator.core.validator_base import (
    GEMEINSAME_MELDUNGEN, BaseValidator, ValidationResult, vorlage_fuellen,
)
from ps5_validator.utils import pfs_bearbeiten
from ps5_validator.utils.hashing import sha256_stream
from ps5_validator.utils.file_io import fmt_bytes
from ps5_validator.utils.logger import get_logger

# ── PFS-Image-Header (äußerer Container, erzeugt von mkpfs pack file) ──────
# Header-Struktur: version (int64) @ 0x00, magic (int64) @ 0x08
PFS_MAGIC_VALUE  = 0x1332A0B   # mkpfs consts.PFS_MAGIC
PFS_VERSION_FFPFSC = 2          # Standard-Version für .ffpfsc

# ── PFSC-Block-Header (innerhalb des PFS-Images) ────────────────────────────
PFSC_MAGIC_VALUE = 0x43534650  # "PFSC" in little-endian

# Bekannte Versionen im PFS-Kopf - als Kennung der Vorlage in MELDUNGEN
# (bis zur Durchsicht, Runde 17, stand hier der deutsche Text selbst).
KNOWN_PFS_VERSIONS = {
    2: "pfs_version_2",
    1: "pfs_version_1",
}

# ── exFAT-Bootsektor ────────────────────────────────────────────────────────
# Ein exFAT-Abbild trägt ab Offset 0x03 die Kennung "EXFAT   " (mit drei
# Leerzeichen). Wird sie auf der innersten Ebene gefunden, steckt dort ein
# exFAT-Abbild statt der Spieldateien – siehe _check_nesting().
EXFAT_SIGNATURE = b"EXFAT   "
EXFAT_SIGNATURE_OFFSET = 0x03

# ── UFS2-Superblock (ein eingebettetes .ffpkg) ──────────────────────────────
# Ein .ffpkg ist ein rohes UFS2-Abbild. Sein Superblock liegt bei 65536, die
# Kennung 0x19540119 darin bei Offset 1372.
UFS2_MAGIC_VALUE = 0x19540119
UFS2_SUPERBLOCK_OFFSET = 65536
UFS2_MAGIC_OFFSET_IN_SB = 1372

# Dateiendungen, die auf der innersten Ebene nichts zu suchen haben: Wer dort
# ein weiteres Abbild findet, hat einen falsch verschachtelten Container.
NESTED_IMAGE_SUFFIXES = (".exfat", ".pfs", ".ffpfs", ".ffpfsc", ".ffpkg", ".img")

# ── Befunde von MkPFS, die ein Schaden sind ─────────────────────────────────
# ``inspect_pfs_image`` mischt in ``errors`` zweierlei: Befunde, an denen das Lesen des Inhaltsverzeichnisses selbst
# scheitert (Inode-Tabelle, Superroot, Pfadtabelle, Verzeichnisse - die Meldungen aus ``parse_superroot_and_indexes``
# und ``build_tree_from_uroot``, bei denen auch der Lesebaum des Programms aufgibt), und Vergleiche, nach denen der
# Baum ganz lesbar bleibt (Inode-Zahl im Kopf, Ueberlappungen, erwartete Hashwerte, verwaiste Inodes). Nur die ersten
# stehen hier - am Anfang der Meldung, woertlich wie MkPFS 1.1.0 sie schreibt. Kennt eine spaetere Fassung einen
# Wortlaut nicht mehr, bleibt es fuer ihn beim Hinweis (test_gesamtpruefung_2212_validatoren haelt die Wortlaute fest).
# Nicht dabei, mit Absicht: "non-ascii dirent name" (eine Namensfrage, kein Schaden) und "unsupported dirent type".
_BAUM_BEFUND = re.compile(
    r"failed to (?:parse inode table|parse superroot and indexes|build filesystem tree)\b"
    r"|superroot(?:: | missing ')"
    r"|flat_path_table (?:size is not divisible by 8|has duplicate hash |has collision entries but no collision_resolver)"
    r"|collision_resolver (?:offset|hash) "
    r"|directory inode \d+ is (?:out of range|reachable from multiple paths)"
    r"|inode \d+ referenced as directory but mode "
    r"|inode \d+: (?:invalid dirent |dirent at offset )"
    r"|directory '.*' (?:must contain exactly one |missing '\.\.?' entry|has '\.\.?' |has duplicate entry |has invalid entry name )"
    r"|entry '.*' (?:references out-of-range inode |typed (?:directory|file) but inode mode )"
    r"|directory cycle detected ")
# Zwei Befunde sind trotz ihres Wortlauts kein Schaden am Aufbau (Gesamtpruefung 22.12.2026, Runde 2):
# * MkPFS verpackt auch einen Lesefehler des Datentraegers in "failed to ...: [Errno 5] ..." (unter Windows auch
#   "[WinError 59] ...") - gemessen: ein einziger OSError beim Lesen der Inode-Tabelle ergab "beschaedigt". Den Lesefehler
#   meldet der Durchgang ueber die Nutzdaten.
# * Namen ausserhalb von ASCII ersetzt MkPFS durch U+FFFD; fallen zwei solche Namen dabei zusammen, meldet es
#   "has duplicate entry" - der einzige Befund, der aus dem Ersetzen folgt. Alle anderen Befunde desselben Abbilds zaehlen
#   (gemessen: Zufallsbytes in einem Verzeichnis ergaben "non-ascii" neben "invalid dirent size", Urteil WARNING).
_KEIN_SCHADEN = re.compile(r"failed to [a-z ]+: \[(?:Errno|WinError) |.* has duplicate entry '.*\ufffd")
# Ein Inode, dessen Inhalt nicht im Abbild liegt - ein Schaden nur, wenn er wirklich hinter dem Dateiende liegt
# (``ndblock`` im Kopf allein kann zu klein sein, waehrend alle Daten da sind).
_LAGE_BEFUND = re.compile(r"inode (\d+) (?:has negative db\[0\]|range \[)")
# Bauweisen, deren Aufbau MkPFS ohne Schluessel nicht nachrechnen kann (wie im Editor, ``pfs_bearbeiten``).
_MODUS_FREMD = pfs_bearbeiten.MODE_SIGNIERT | pfs_bearbeiten.MODE_VERSCHLUESSELT | pfs_bearbeiten.MODE_64BIT

_ERNEUT = "Typisch für eine abgebrochene Kopie oder Übertragung – die Datei neu kopieren oder neu erzeugen."
_FFPFS_KEIN_CONTAINER = (
    "Eine .ffpfs ist ein Abbild-Spiel, kein Container – sce_sys/param.json muss direkt "
    "in der Abbildwurzel liegen. ShadowMount+ meldet sonst „missing/invalid param.json“ "
    "und zeigt das Spiel nicht an. Neu bauen lassen oder als .ffpfsc verwenden.")

#: Befunde und Zusammenfassungswerte als Vorlagen (Durchsicht, Runde 17) -
#: deutsch als Vorgabe, uebersetzt ueber ``texte=`` (Praefix "validator.").
#: Die Vorgaben sind wortgleich mit dem frueheren Text: test_validator_nesting
#: und test_ffpfs_bauform lesen sie. "vollstaendig" ist ein Merker, den
#: test_incomplete_dump vergleicht - deshalb in Umschrift.
MELDUNGEN: dict[str, str] = {
    **GEMEINSAME_MELDUNGEN,
    "pfs_abgeschnitten": ("Abbild abgeschnitten: Der PFS-Kopf nennt {soll} ({bloecke} Blöcke "
                          "zu je {blockgroesse}), die Datei hat nur {ist} (es fehlen "
                          "{fehlend}). " + _ERNEUT),
    "pfs_letzter_block_kurz": ("nicht aufgefüllt, aber vollständig (das Werkzeug, mit dem das Abbild "
                               "entstand, spart die Nullen am Ende)"),
    "pfs_empfohlen_fehlt": "Empfohlene Datei fehlt im Container: {dateien}",
    "pfs_kritisch_vollstaendig": "vollstaendig",
    "pfs_kritisch_unvollstaendig": "unvollständig ({anzahl} fehlen)",
    "pfs_pflicht_fehlt": ("Pflichtdateien fehlen im Container: {dateien}. Der Container wurde "
                          "vermutlich aus einem unvollständigen Dump gebaut und startet auf "
                          "der Konsole nicht."),
    "pfs_innen_dateien_unlesbar": "nicht lesbar ({fehler})",
    "pfs_innen_exfat_unlesbar": ("Das exFAT-Abbild im Container lässt sich nicht lesen ({fehler}). Die Spieldateien - auch die "
                                 "Pflichtdateien - konnten nicht geprüft werden; das Abbild ist vermutlich beschädigt."),
    "pfs_nesting_exfat_leer": "falsch aufgebaut (exFAT-Abbild ohne Dateien)",
    "pfs_exfat_leer": "Das exFAT-Abbild im Container enthält keine Dateien.",
    "pfs_nesting_ohne_mkpfs": "nicht geprüft (mkpfs nicht verfügbar)",
    "pfs_aussen_befund": "Äußere Ebene: {befund}",
    "pfs_aussen_weitere": "Äußere Ebene: {anzahl} weitere Befunde",
    "pfs_nesting_flach_ffpfs": ("flach aufgebaut ({anzahl} Einträge in der Abbildwurzel) "
                                "– die vorgeschriebene Form für .ffpfs"),
    "pfs_nesting_flach_container": ("flach aufgebaut ({anzahl} Einträge direkt im Container, "
                                    "kein inneres Image)"),
    "pfs_flach_ffpfsc": ("Ungewöhnlicher Aufbau: Der Container enthält {anzahl} Einträge "
                         "direkt statt genau eines inneren PFS-Images. Eine .ffpfsc ist ein "
                         "Container und trägt genau ein inneres Abbild."),
    "pfs_flach_pfs": ("Ungewöhnlicher Aufbau: Der Container enthält {anzahl} Einträge direkt "
                      "statt genau eines inneren PFS-Images. Sieht aus wie das innere Abbild "
                      "eines Containers – dann ist nicht diese Datei zu prüfen, sondern die "
                      ".ffpfsc darum herum."),
    "pfs_nesting_geschachtelt": "geschachtelt (ein eingebettetes Abbild statt der Spieldateien)",
    "pfs_ffpfs_eingebettet_name": ("Ungewöhnlicher Aufbau: In der Wurzel dieser .ffpfs liegt "
                                   "nur „{name}“. " + _FFPFS_KEIN_CONTAINER),
    "pfs_ffpfs_eingebettet": ("Ungewöhnlicher Aufbau: In der Wurzel dieser .ffpfs liegt nur "
                              "ein einzelner Eintrag. " + _FFPFS_KEIN_CONTAINER),
    "pfs_nesting_nicht_zusammenhaengend": "nicht prüfbar (Nutzlast nicht zusammenhängend)",
    "pfs_nesting_ok_exfat": "in Ordnung (exFAT-Abbild im Container)",
    "pfs_nesting_ok_ufs2": "in Ordnung (UFS2-Abbild im Container)",
    "pfs_nesting_weder": "falsch aufgebaut (innen weder PFS- noch exFAT-Abbild)",
    "pfs_innen_weder": ("Innere Ebene ist weder ein PFS- noch ein exFAT-Abbild "
                        "(magic=0x{magic}) - der Container enthält nicht das, was eine der "
                        "beiden regulären Bauformen erwarten lässt."),
    "pfs_innen_befund": "Innere Ebene: {befund}",
    "pfs_nesting_innen_leer": "falsch aufgebaut (innere Ebene leer)",
    "pfs_innen_leer": "Innere Ebene enthält keine Dateien.",
    "pfs_art_exfat": "exFAT-Abbild",
    "pfs_art_pfs": "PFS-Image",
    "pfs_art_weiteres": "weiteres Abbild",
    "pfs_nesting_falsch": "falsch verschachtelt ({name}, {art})",
    "pfs_falsch_verschachtelt": ("Falsch verschachtelt: Auf der innersten Ebene liegt {art} "
                                 "'{name}' statt der Spieldateien. So gebaute Container sind "
                                 "auf der Konsole unbrauchbar. Ursache ist ein inneres Image "
                                 "ohne --raw; die Datei muss neu erzeugt werden."),
    "pfs_nesting_ok": "in Ordnung (Spieldateien auf der innersten Ebene)",
    "pfs_nesting_nicht_pruefbar": "nicht prüfbar ({fehler})",
    "pfs_magic_unbekannt": "unbekannt",
    "pfs_magic_pfs": "PFS-Image ({version})",
    "pfs_version_2": "PFS-Image v2 (ffpfsc, mkpfs pack file)",
    "pfs_version_1": "PFS-Image v1 (ffpfs, unkomprimiert)",
    "pfs_version_andere": "v{version}",
    "pfs_magic_pfsc_ohne": "PFSC-Block (raw, ohne PFS-Container)",
    "pfs_magic_pfsc": "PFSC-Block (raw)",
    "pfs_magic_unbekannt_kopf": "unbekannt (version=0x{version}, magic=0x{magic})",
    "pfs_magic_unbekannt_32": "unbekannt (0x{magic})",
    "pfs_kopf_unbekannt": "Unbekannter PFS-Header: version=0x{version}, magic=0x{magic}",
    "pfs_magic32_unbekannt": "Unbekannter Magic-Header: 0x{magic}",
    "pfs_kopf_lesefehler": "Header-Lesefehler: {fehler}",
    "pfs_nutzdaten_defekt": ("Nutzdaten beschädigt: {anzahl} Datei(en) im Container lassen sich "
                             "nicht vollständig entpacken ({erster}). " + _ERNEUT),
    "pfs_nutzdaten_kurz_defekt": "beschädigt ({anzahl} Fehler)",
    "pfs_nutzdaten_ok": "in Ordnung (alle Blöcke entpackt und geprüft, {dateien} Datei(en))",
    "pfs_nutzdaten_unkomprimiert": ("nicht prüfbar (unkomprimiert – das Abbild enthält keine "
                                    "Prüfwerte für die Nutzdaten)"),
    "pfs_nutzdaten_nicht_pruefbar": "nicht prüfbar ({fehler})",
    "pfs_phase_entpacken": "{name} – Blöcke entpacken und prüfen",
}


def _ensure_mkpfs_importable() -> bool:
    """Legt den mitgelieferten MkPFS-Quellordner auf den Importpfad.

    Im Programm hängt mkpfs meist schon im Pfad (die Oberfläche entpackt die
    eingebettete Engine beim Start). Beim eigenständigen Aufruf des Validators
    – etwa aus Tests oder der Kommandozeile – steht der Quellordner dagegen nur
    im Projektstamm, z. B. ``MkPFS-1.1.0/``.

    **Der mitgelieferte Ordner hat Vorrang, und zwar ausdrücklich.** Bis zum
    30.08.2026 stand hier zuerst ein blankes ``import mkpfs`` und die Suche
    nach dem Quellordner erst als Rückfall. Auf einer Anlage mit ``pip install
    mkpfs`` gewann damit die Fassung aus ``site-packages`` – gemessen am
    30.08.2026: beide meldeten Version ``0.0.9``, aber nur die mitgelieferte
    kannte ``fold_inner_name_to_ascii``. Acht Tests fielen deshalb wochenlang,
    und die Ursache wurde als „hypothesis fehlt" fehlgedeutet. Seit dem
    01.09.2026 liegt hier 1.0.0; die installierte Fassung ist damit an der
    Nummer erkennbar – verlassen kann man sich darauf aber nicht, der Vorrang
    gilt weiter.

    Schlimmer als die roten Tests war die stille Wirkung: Das Programm selbst
    lud dann die fremde Engine – dieselbe, gegen die es seine eigenen
    Anpassungen mitliefert.
    """
    projekt_stamm = Path(__file__).resolve().parents[2]
    for kandidat in sorted(projekt_stamm.glob("MkPFS-*"), reverse=True):
        if not (kandidat / "mkpfs" / "__init__.py").is_file():
            continue
        if str(kandidat) not in sys.path:
            sys.path.insert(0, str(kandidat))
        # Hat schon jemand eine fremde Fassung geladen, hält sys.modules sie
        # fest und ein neuer sys.path-Eintrag käme zu spät. Dann muss der
        # Eintrag weichen - aber nur, wenn er wirklich woandershin zeigt.
        geladen = sys.modules.get("mkpfs")
        herkunft = getattr(geladen, "__file__", "") or ""
        if geladen is not None and not str(herkunft).startswith(str(kandidat)):
            for name in [n for n in sys.modules
                         if n == "mkpfs" or n.startswith("mkpfs.")]:
                del sys.modules[name]
        try:
            import mkpfs  # noqa: F401
            return True
        except ImportError:
            continue

    # Kein mitgelieferter Ordner - dann ist eine installierte Fassung besser
    # als gar keine.
    try:
        import mkpfs  # noqa: F401
        return True
    except ImportError:
        return False


def ermittle_bauform(pfad: str | Path) -> dict[str, object] | None:
    """Ermittelt, wie ein ``.ffpfsc``/``.ffpfs`` aufgebaut ist - ohne Urteil.

    Reine Feststellung, gedacht fuer die Anzeige neben dem Quellfeld: Welche
    Ebenen stecken im Container? Gelesen werden nur Kopf, Inode-Tabelle und
    Verzeichnisbloecke, nie Nutzdaten - unabhaengig von der Dateigroesse sind
    das weniger als 1 MB.

    Der Unterschied zu :meth:`FfpfsValidator._check_nesting`: Diese Funktion
    stellt nur fest, *was* da ist. Ob das in Ordnung ist, entscheidet weiterhin
    der Validator - er meldet z. B. die dreifache Verschachtelung als Fehler.

    Args:
        pfad: Pfad zur Container-Datei.

    Returns:
        ``{"bauform": ..., "inneres_abbild": ..., "aeussere_dateien": ...}``
        mit ``bauform`` aus:

        * ``"flach"``     - die Dateien liegen direkt in der Wurzel
                            (``mkpfs pack folder --raw``). Fuer eine ``.ffpfs``
                            ist das die vorgeschriebene Form, fuer eine
                            ``.ffpfsc`` fehlt dann die Containerebene.
        * ``"pfs"``       - Container -> rohes PFS -> Dateien
                            (der Aufbau einer ``.ffpfsc`` aus einem Dump-Ordner)
        * ``"exfat"``     - Container -> exFAT-Abbild -> Dateien
                            (``mkpfs pack folder`` ohne ``--raw``,
                            ``mkpfs pack file`` auf eine ``.exfat``)
        * ``"ufs2"``      - Container -> UFS2-Abbild (eingebettete ``.ffpkg``)
        * ``"dreifach"``  - Container -> PFS -> Abbild -> Dateien, eine Ebene
                            zu viel
        * ``"unbekannt"`` - Aufbau nicht bestimmbar

        ``None``, wenn die Datei kein lesbarer PFS-Container ist.
    """
    if not _ensure_mkpfs_importable():
        return None
    try:
        from mkpfs import pfs as mkpfs_pfs
    except ImportError:
        return None

    fpath = Path(pfad)
    befund: dict[str, object] = {"bauform": "unbekannt", "inneres_abbild": "", "aeussere_dateien": 0}
    handle = None
    try:
        aussen = mkpfs_pfs.inspect_pfs_image(fpath, verify_payloads=False)
        # Ohne gueltige PFS-Kennung ist es kein Container - dann gibt es auch
        # nichts anzuzeigen. parse_image_header liest die Kopfbytes ohne
        # Ruecksicht auf die Magic, eine beliebige Datei kaeme sonst durch.
        if aussen.header is None or aussen.header.magic != PFS_MAGIC_VALUE:
            return None
        befund["aeussere_dateien"] = len(aussen.file_inodes)
        if len(aussen.file_inodes) != 1:
            befund["bauform"] = "flach"
            return befund

        geoeffnet = mkpfs_pfs.open_inner_file_view(fpath)
        if geoeffnet is None:
            return befund
        view, handle, inner_name = geoeffnet
        befund["inneres_abbild"] = inner_name

        view.seek(0)
        kopf = view.read(16)
        if kopf[EXFAT_SIGNATURE_OFFSET:EXFAT_SIGNATURE_OFFSET + len(EXFAT_SIGNATURE)] == EXFAT_SIGNATURE:
            befund["bauform"] = "exfat"
            return befund

        try:
            view.seek(UFS2_SUPERBLOCK_OFFSET + UFS2_MAGIC_OFFSET_IN_SB)
            ufs2_magic = struct.unpack("<i", view.read(4))[0] & 0xFFFFFFFF
        except Exception:
            ufs2_magic = 0
        if ufs2_magic == UFS2_MAGIC_VALUE:
            befund["bauform"] = "ufs2"
            return befund

        view.seek(0)
        inner_header = mkpfs_pfs.parse_image_header(view)
        if inner_header.magic != PFS_MAGIC_VALUE:
            return befund

        inodes = mkpfs_pfs.parse_image_inodes(view, inner_header)
        fehler: list[str] = []
        uroot, _fpt, _dirents, _spezial = mkpfs_pfs.parse_superroot_and_indexes(
            view, inner_header, inodes, fehler)
        dateien, ordner, _rest = mkpfs_pfs.build_tree_from_uroot(
            view, inner_header, inodes, uroot, fehler)
        befund["innere_dateien"] = len(dateien)

        # Genau ein Eintrag ohne Unterordner, und der ist selbst ein Abbild:
        # dann steckt eine Ebene zu viel darin.
        if len(dateien) == 1 and max(0, len(ordner) - 1) == 0:
            rel_name, inode_nummer = next(iter(dateien.items()))
            innerster = FfpfsValidator._read_innermost_head(
                mkpfs_pfs, view, inner_header, inodes[inode_nummer])
            ist_exfat = (innerster[EXFAT_SIGNATURE_OFFSET:EXFAT_SIGNATURE_OFFSET + len(EXFAT_SIGNATURE)]
                         == EXFAT_SIGNATURE)
            ist_pfs = (len(innerster) >= 16
                       and struct.unpack_from("<q", innerster, 0x08)[0] == PFS_MAGIC_VALUE)
            if ist_exfat or ist_pfs or rel_name.lower().endswith(NESTED_IMAGE_SUFFIXES):
                befund["bauform"] = "dreifach"
                return befund

        befund["bauform"] = "pfs"
        return befund
    except Exception:
        return befund if befund["bauform"] != "unbekannt" else None
    finally:
        if handle is not None:
            try:
                handle.close()
            except Exception:
                pass


class FfpfsValidator(BaseValidator):
    """Validiert eine .ffpfs oder .ffpfsc Datei."""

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

    @staticmethod
    def _read_innermost_head(mkpfs_pfs, view, header, inode, size: int = 32) -> bytes:
        """Liest die ersten Bytes einer Datei INNERHALB des inneren Images.

        Unkomprimierte Nutzlasten lassen sich direkt an ihrem Blockversatz
        lesen. Komprimierte brauchen die logische Sicht von mkpfs, die nur die
        angefassten Blöcke entpackt. Fehlt sie in einer künftigen
        mkpfs-Version, liefert die Funktion leere Bytes statt zu scheitern –
        die Entscheidung stützt sich dann auf Anzahl und Namen der Einträge.
        """
        try:
            if not inode.is_compressed and inode.blocks > 0 and inode.db:
                return mkpfs_pfs.read_image_bytes(view, header, inode.db[0] * header.block_size, size)
            view_cls = getattr(mkpfs_pfs, "_LogicalFileView", None)
            if view_cls is None:
                return b""
            return view_cls(view, header, inode).read(size)
        except Exception:
            return b""

    def _check_size(self, fpath: Path, file_size: int, result: ValidationResult) -> bool:
        """Haelt die Dateigroesse gegen die Blockzahl im PFS-Kopf.

        Ein vom Programm gebautes Abbild ist genau ``ndblock * block_size``
        Bytes gross - am 17.09.2026 an 9 von 9 frisch gebauten .ffpfs und
        .ffpfsc (komprimiert und unkomprimiert) gemessen. Ist die Datei
        kleiner, fehlen Bloecke am Ende. Groesser ist kein Fehler (angehaengte
        Bytes liest niemand) und wird nur vermerkt. Ebenfalls kein Fehler: Ein
        fremdes Werkzeug hat nur die Nullen hinter dem letzten Datenbyte
        gespart (``pfs_bearbeiten.nur_auffuellung_fehlt``).

        Returns:
            False, wenn das Abbild abgeschnitten ist (Ergebnis ist dann gesetzt).
        """
        if not _ensure_mkpfs_importable():
            return True
        try:
            from mkpfs import pfs as mkpfs_pfs

            with open(fpath, "rb") as fh:
                kopf = mkpfs_pfs.parse_image_header(fh)
        except Exception as exc:
            self._log.info(f"PFS-Kopf für die Größenprüfung nicht lesbar: {exc}")
            return True
        if kopf.magic != PFS_MAGIC_VALUE or kopf.block_size <= 0 or kopf.ndblock <= 0:
            return True

        soll = int(kopf.ndblock) * int(kopf.block_size)
        result.summary["image_size"] = fmt_bytes(soll)
        if file_size >= soll:
            if file_size > soll:
                result.summary["trailing_bytes"] = file_size - soll
            return True

        if pfs_bearbeiten.nur_auffuellung_fehlt(str(fpath)):
            result.summary["last_block"] = self._text("pfs_letzter_block_kurz")
            return True

        fehlend = soll - file_size
        result.summary["missing_bytes"] = fehlend
        def _genau(anzahl: int) -> str:
            # Gerundet und byte-genau: ein fehlender Block ginge sonst in der
            # Rundung unter ("nennt 6.2 MB, hat nur 6.2 MB").
            return f"{fmt_bytes(anzahl)} ({anzahl:,} Bytes)".replace(",", ".")

        result.set_corrupted(self._text(
            "pfs_abgeschnitten", soll=_genau(soll), bloecke=kopf.ndblock,
            blockgroesse=fmt_bytes(kopf.block_size), ist=_genau(file_size),
            fehlend=_genau(fehlend)))
        return False

    def _check_critical_files(self, inner_files: dict, result: ValidationResult) -> None:
        """Prüft, ob die Pflichtdateien eines Dumps im Container liegen.

        Verwendet dieselben Listen wie die Ordnerprüfung
        (``dump_validator.CRITICAL_FILES`` bzw. ``CRITICAL_FILES_PS4``), damit
        ein Ordner und der daraus gebaute Container zum selben Urteil kommen.
        Vergleich ohne Rücksicht auf Groß-/Kleinschreibung, weil PFS Namen
        unabhängig davon ablegen kann.

        Ein **PS4-Spiel** wird an ``sce_sys/param.sfo`` erkannt und an seiner
        eigenen Liste gemessen (``param.sfo`` und ``param.json``, kein
        PFS-Version-Marker). Die ``param.json`` gehört dazu: Ohne sie erkennt
        ShadowMount+ das Spiel, das System bricht den Start aber ab (an der
        Konsole gemessen am 01.12.2026, ``param_check.pruefe_ps4``). Hier gibt
        es nur die Namensliste, nicht das Programm selbst; deshalb entscheidet
        die ``param.sfo`` allein über PS4 (PS5-Dumps tragen keine: 0 von 37
        gemessenen, 21.11.2026).
        """
        try:
            from ps5_validator.modules.dump_validator import (
                CRITICAL_FILES, CRITICAL_FILES_PS4, RECOMMENDED_FILES, RECOMMENDED_FILES_PS4)
        except Exception as exc:  # pragma: no cover - nur bei kaputter Installation
            self._log.info(f"Kritische Dateiliste nicht ladbar: {exc}")
            return

        vorhanden = {name.replace("\\", "/").lower() for name in inner_files}
        if "sce_sys/param.sfo" in vorhanden:
            result.summary["plattform"] = "PS4"
            CRITICAL_FILES, RECOMMENDED_FILES = CRITICAL_FILES_PS4, RECOMMENDED_FILES_PS4

        def _fehlend(liste) -> list[str]:
            return [eintrag for eintrag in liste
                    if eintrag.replace("\\", "/").lower() not in vorhanden]

        # Empfohlene Dateien nur als Hinweis - sie fehlen je nach Dumper auch
        # bei einwandfreien Backups (siehe Kommentar in dump_validator.py).
        nur_empfohlen = _fehlend(RECOMMENDED_FILES)
        if nur_empfohlen:
            result.summary["recommended_missing"] = nur_empfohlen
            result.add_error(self._text("pfs_empfohlen_fehlt", dateien=", ".join(nur_empfohlen)))

        fehlend = _fehlend(CRITICAL_FILES)
        if not fehlend:
            result.summary["critical_files"] = self._text("pfs_kritisch_vollstaendig")
            return

        result.summary["critical_missing"] = fehlend
        result.summary["critical_files"] = self._text("pfs_kritisch_unvollstaendig",
                                                      anzahl=len(fehlend))
        result.set_failed(self._text("pfs_pflicht_fehlt", dateien=", ".join(fehlend)))

    def _check_exfat_inner(self, view, result: ValidationResult) -> None:
        """Prueft die Spieldateien in einem exFAT-Abbild innerhalb des Containers.

        So gebaute Container entstehen bei ``mkpfs pack folder`` ohne ``--raw``
        (dann legt mkpfs das exFAT von sich aus dazwischen) und bei
        ``mkpfs pack file`` auf eine ``.exfat``. Beide Wege sind regulaer -
        nur blieb die innerste Ebene bisher ungeprueft, sodass ein aus einem
        unvollstaendigen Dump gebauter Container als fehlerfrei durchging.

        Gelesen werden nur die Verzeichnisbloecke des Abbilds, nicht die
        Nutzdaten; bei einem 117-GB-Container sind das rund 16 Sekunden.
        Fehlt mkpfs (``ImportError``), bleibt es beim Vermerk - die uebrige
        Pruefung soll daran nicht haengen. Ist das innere exFAT dagegen nicht
        lesbar (beschaedigtes Verzeichnis, fehlende Bootsignatur), ist das
        Abbild defekt: Ohne lesbare Spieldateien liesse sich auch kein
        Pflichtfile pruefen, und ein gruenes "OK" hielt den Anwender fuer
        "geprueft" - bis die Konsole den Fehler zeigt (Gesamtpruefung
        03.12.2026, stille-1).

        Args:
            view:   Logische Sicht von mkpfs auf das innere Abbild.
            result: Ergebnisobjekt, das ergaenzt wird.
        """
        from ps5_validator.modules import extfat_validator as flach     # erst hier: Das Modul bindet dieses hier ein

        try:
            from mkpfs.exfat import ExfatReader

            view.seek(0)
            # Dieselbe Durchsicht wie bei einer ``.exfat`` (Gesamtpruefung 22.12.2026): Der Leser uebergeht ungueltige Eintraege, ein
            # zerstoerter Unterordner fehlte nur still.
            leser = flach._durchsicht(ExfatReader)(view)
            eintraege = list(leser.iter_files())
            verwaist = leser.verwaist()
        except flach._Verzeichnisschaden as exc:
            satz = vorlage_fuellen(flach.MELDUNGEN, self._texte, exc.kennung, **exc.werte)
            result.summary["inner_files"] = self._text("pfs_innen_dateien_unlesbar", fehler=satz)
            result.set_corrupted(satz)
            return
        except Exception as exc:
            result.summary["inner_files"] = self._text("pfs_innen_dateien_unlesbar", fehler=exc)
            self._log.info(f"exFAT-Innenebene nicht lesbar: {exc}")
            if not isinstance(exc, ImportError):
                result.set_failed(self._text("pfs_innen_exfat_unlesbar", fehler=exc))
            return

        result.summary["inner_files"] = len(eintraege)
        result.summary["inner_bytes"] = sum(max(0, int(e.length)) for e in eintraege)
        if not eintraege:
            result.summary["nesting"] = self._text("pfs_nesting_exfat_leer")
            result.set_failed(self._text("pfs_exfat_leer"))
            return
        if verwaist:
            result.add_error(vorlage_fuellen(flach.MELDUNGEN, self._texte, "exfat_inhalt_verwaist", anzahl=verwaist,
                                             groesse=fmt_bytes(verwaist * leser.geometry.cluster_size)))

        self._check_critical_files({e.rel_path: e for e in eintraege}, result)

    @staticmethod
    def _aufbau_beurteilbar(kopf, inodes, groesse: "int | None" = None) -> bool:
        """Kann MkPFS den Aufbau dieses Abbilds sicher beurteilen? Nur dann ist ein Befund am Baum ein Schaden.

        MkPFS liest jeden Inode am Stueck ab ``db[0]`` (die Bauweise von MkPFS, Dump Forge und dem Editor dieses
        Programms). Ein signiertes oder verschluesseltes Abbild oder eines mit verstreuten Bloecken (weitere direkte oder
        indirekte Blockzeiger, etwa von Game Compressor) liest es anders, als es gemeint ist - was es dort beanstandet,
        ist kein Schaden, und es bleibt beim Hinweis wie bisher.

        Als verstreut zaehlt ein Inode nur, wenn seine Zeiger auch im Abbild liegen (Gesamtpruefung 22.12.2026, Runde 2):
        Zufallsbytes in der Inode-Tabelle haben fast immer irgendeinen weiteren Zeiger ungleich -1 - der Schaden selbst
        schaltete das Urteil ab, und ein unlesbares Abbild galt als bestanden. Ein Abbild, das wirklich verstreut
        gespeichert ist, hat alle seine Zeiger im Abbild.

        Args:
            groesse: Groesse des Abbilds dieser Ebene in Bytes; ohne Angabe gilt ``ndblock`` aus dem Kopf.
        """
        if kopf is None or kopf.magic != PFS_MAGIC_VALUE or kopf.mode & _MODUS_FREMD:
            return False
        bloecke = kopf.ndblock if groesse is None or kopf.block_size <= 0 else -(-groesse // kopf.block_size)

        def verstreut(inode) -> bool:
            weitere = [zeiger for zeiger in inode.db[1:] if zeiger != -1] if inode.blocks > 1 else []
            weitere += [zeiger for zeiger in inode.ib if zeiger not in (0, -1)]
            return bool(weitere) and inode.blocks <= bloecke and all(
                0 <= zeiger < bloecke for zeiger in (inode.db[0], *weitere))

        return not any(verstreut(inode) for inode in inodes)

    def _baum_beschaedigt(self, result: ValidationResult, kennung: str, kopf, inodes, befunde,
                          dateigroesse: "int | None" = None) -> bool:
        """Setzt ``CORRUPTED``, wenn unter ``befunde`` einer ist, an dem das Lesen des Inhaltsverzeichnisses scheitert.

        Gesamtpruefung 22.12.2026: Solche Befunde waren nur Hinweise, das Urteil blieb "BESTANDEN: WARNING" - gemessen
        an gezielt beschaedigten Abbildern (Unterordner genullt, Pfadtabelle genullt, Verzeichniseintrag zeigt ins
        Leere, Inode hinter dem Dateiende ...), die weder der Lesebaum des Programms noch ``mkpfs unpack`` mehr lesen.
        Heile Abbilder haben keinen Befund (129 Abbilder aller Bauformen, eigene, bearbeitete und fremde); was ein
        Schaden ist, steht bei ``_BAUM_BEFUND``.

        Args:
            kennung:      ``pfs_aussen_befund`` oder ``pfs_innen_befund``.
            kopf, inodes: Kopf und Inode-Tabelle der Ebene; ohne lesbaren Kopf (``None``) faellt hier kein Urteil.
            befunde:      Die Meldungen von MkPFS zu dieser Ebene.
            dateigroesse: Groesse des Abbilds dieser Ebene - fuer Inodes hinter dem Ende (die meldet MkPFS nur fuer die
                          aeussere Ebene) und fuer die Frage, ob ein Inode verstreut gespeichert ist.

        Returns:
            True, wenn das Urteil gefallen ist; der Aufrufer prueft dann nicht weiter.
        """
        hart: list[str] = []
        if self._aufbau_beurteilbar(kopf, inodes, dateigroesse):
            for befund in befunde:
                lage = _LAGE_BEFUND.match(befund)
                if lage is None:
                    if _BAUM_BEFUND.match(befund) and not _KEIN_SCHADEN.match(befund):
                        hart.append(befund)
                elif dateigroesse is not None and int(lage.group(1)) < len(inodes):
                    inode = inodes[int(lage.group(1))]
                    if inode.db[0] < 0 or inode.db[0] * kopf.block_size + inode.stored_size > dateigroesse:
                        hart.append(befund)
        if not hart:
            return False
        satz = self._text(kennung, befund=hart[0])
        result.summary["nesting"] = self._text("pfs_nesting_nicht_pruefbar", fehler=hart[0])
        result.set_corrupted(None if satz in result.errors else satz)
        return True

    def _check_nesting(self, fpath: Path, result: ValidationResult) -> None:
        """Prüft die innere Verschachtelung des Containers (Tiefenprüfung).

        **Die beiden Endungen haben verschiedene Sollformen** - das ist der
        Grund, warum die Prüfung hier gleich zu Anfang verzweigt. ShadowMount+
        (README 1.7alpha12, Z. 229-233 und 533):

        * ``.ffpfsc`` ist ein **Container**: außen genau ein Eintrag, und das
          ist ein Abbild, dessen Inhalt die Spieldateien sind.
        * ``.ffpfs`` ist ein **Abbild-Spiel** wie ``.ffpkg`` und ``.exfat``:
          "sce_sys/param.json must be at image root (no extra top-level
          folder)". Flach ist dort die *richtige* Form, und ein eingebettetes
          Abbild ist der Fehler.

        Bis 05.09.2026 wurden beide gleich behandelt. Eine tadellose, auf der
        Konsole laufende ``.ffpfs`` bekam deshalb den Fehler "Ungewöhnlicher
        Aufbau" - der Anwender verwarf eine gute Datei oder baute sie in genau
        die Form um, mit der ShadowMount+ nichts anfangen kann.

        Für den Container gilt weiter: Ein korrektes ``.ffpfsc`` besteht aus
        zwei Ebenen: dem äußeren Container und darin genau einem rohen,
        unkomprimierten PFS-Image, das die Spieldateien enthält. Fehlt beim
        Bauen des inneren Images ``--raw``, legt mkpfs von sich aus noch ein
        exFAT-Abbild dazwischen. Von außen sieht der Container identisch aus,
        enthält innen aber ein Abbild statt der Spieldateien und ist auf der
        Konsole unbrauchbar.

        ``mkpfs tree`` und ``inspect`` zeigen den Unterschied nicht, weil beide
        nur die äußere Ebene auflisten – dort steht in beiden Fällen genau ein
        Eintrag mit demselben Namen.

        Vollständiges Entpacken wäre dafür unverhältnismäßig, ist aber auch
        nicht nötig: Über die logische Sicht von mkpfs auf die innere Datei
        (``open_inner_file_view``) werden nur Kopf, Inode-Tabelle und
        Verzeichnisblöcke entpackt. Gemessen an einer 392-MB-Datei sind das
        rund 750 KB in 25 Zugriffen und unter 10 ms – unabhängig von der
        Dateigröße, weil der Aufwand an der Zahl der Einträge hängt und nicht
        an den Nutzdaten.
        """
        if not _ensure_mkpfs_importable():
            result.summary["nesting"] = self._text("pfs_nesting_ohne_mkpfs")
            self._log.info("Verschachtelungsprüfung übersprungen: mkpfs nicht importierbar")
            return
        try:
            from mkpfs import pfs as mkpfs_pfs
        except ImportError as exc:
            result.summary["nesting"] = self._text("pfs_nesting_ohne_mkpfs")
            self._log.info(f"Verschachtelungsprüfung übersprungen: {exc}")
            return

        # Drei Faelle, nicht zwei: Neben den beiden Endungen des
        # Programms landet hier auch eine rohe ".pfs" - das innere
        # Abbild, das jemand versehentlich statt des Containers
        # prueft. Fuer die bleibt es beim Hinweis von frueher.
        endung = fpath.suffix.lower()
        ist_container = endung == ".ffpfsc"
        ist_abbildspiel = endung == ".ffpfs"
        handle = None
        innen_kopf = None                       # gesetzt, solange der Baum der inneren Ebene gelesen wird
        innen_inodes: list = []
        innen_groesse: "int | None" = None
        try:
            # Aeussere Ebene zuerst: Wie viele Eintraege liegen im Container?
            # verify_payloads=False laesst die teuren Nutzdaten-Durchlaeufe weg.
            aussen = mkpfs_pfs.inspect_pfs_image(fpath, verify_payloads=False)
            # Die Strukturbefunde der aeusseren Ebene (Inode-Bereiche jenseits
            # des Abbilds, Ueberlappungen, Namenstabellen) wurden bis v1.9.24
            # verworfen. Fuer unversehrte Abbilder dieses Programms sind es
            # null (am 17.09.2026 gemessen) - jeder Eintrag ist ein echter Befund.
            for befund in aussen.errors[:5]:
                result.add_error(self._text("pfs_aussen_befund", befund=befund))
            if len(aussen.errors) > 5:
                result.add_error(self._text("pfs_aussen_weitere", anzahl=len(aussen.errors) - 5))
            aussen_dateien = len(aussen.file_inodes)
            result.summary["outer_files"] = aussen_dateien
            # Vor allem Weiteren: Aus einem Baum, der sich nicht lesen laesst, folgt kein Urteil ueber Bauform und
            # Pflichtdateien - "Pflichtdateien fehlen" (FAILED) ueberschriebe sonst den eigentlichen Befund.
            if self._baum_beschaedigt(result, "pfs_aussen_befund", aussen.header, aussen.inodes, aussen.errors,
                                      aussen.size_bytes):
                return

            if aussen_dateien != 1:
                if ist_abbildspiel:
                    # Eine .ffpfs mit den Spieldateien in der Wurzel: genau so
                    # gehoert es sich. Geprueft wird dann dasselbe wie bei
                    # einem Dump-Ordner - ob die Pflichtdateien da sind.
                    result.summary["nesting"] = self._text("pfs_nesting_flach_ffpfs",
                                                           anzahl=aussen_dateien)
                    self._check_critical_files(aussen.file_inodes, result)
                    return
                # Die von diesem Programm erzeugten Container sind zweistufig:
                # aussen genau ein Eintrag (das rohe innere Image). Liegen die
                # Dateien direkt darin, fehlt diese Stufe.
                result.summary["nesting"] = self._text("pfs_nesting_flach_container",
                                                       anzahl=aussen_dateien)
                result.add_error(self._text(
                    "pfs_flach_ffpfsc" if ist_container else "pfs_flach_pfs",
                    anzahl=aussen_dateien))
                return

            if ist_abbildspiel:
                # Genau ein Eintrag in einer .ffpfs - das ist der Fall, den
                # dieses Programm bis 05.09.2026 selbst gebaut hat: aussen
                # "pfs_image.dat" (oder "Spiel.exfat"/"Spiel.ffpkg"), innen
                # erst die Spieldateien. ShadowMount+ haengt eine .ffpfs als
                # Abbild ein und sucht sce_sys/param.json in der Wurzel - es
                # findet nur dieses eine Abbild und laesst das Spiel weg.
                name_innen = ""
                try:
                    name_innen = next(iter(aussen.file_inodes))
                except StopIteration:
                    pass
                result.summary["nesting"] = self._text("pfs_nesting_geschachtelt")
                result.add_error(
                    self._text("pfs_ffpfs_eingebettet_name", name=name_innen) if name_innen
                    else self._text("pfs_ffpfs_eingebettet"))
                return

            opened = mkpfs_pfs.open_inner_file_view(fpath)
            if opened is None:
                # Einzeldatei, aber nicht als zusammenhaengende, unsignierte
                # Nutzlast abgelegt (z. B. signiert oder verstreut). Kein
                # Fehler - nur nicht auf diesem Weg pruefbar.
                result.summary["nesting"] = self._text("pfs_nesting_nicht_zusammenhaengend")
                return
            view, handle, inner_name = opened
            result.summary["inner_image"] = inner_name

            # Es gibt DREI regulaere Bauformen, je nach Quelle der Konvertierung:
            #   a) aus einem Dump-Ordner: Container -> rohes PFS -> Spieldateien
            #   b) aus einer .exfat:      Container -> exFAT-Abbild
            #   c) aus einer .ffpkg:      Container -> UFS2-Abbild
            # (b) und (c) sind Absicht: Aufgabe 3 und 4 betten die Quelldatei in
            # einem Schritt ein ("mkpfs pack file bettet die .exfat/.ffpkg als
            # einzelne Datei in einen PFS-Container ein"). Wer das als Fehler
            # meldet, erzeugt einen Fehlalarm fuer jeden so gebauten Container.
            view.seek(0)
            kopf = view.read(16)
            if kopf[EXFAT_SIGNATURE_OFFSET:EXFAT_SIGNATURE_OFFSET + len(EXFAT_SIGNATURE)] == EXFAT_SIGNATURE:
                result.summary["nesting"] = self._text("pfs_nesting_ok_exfat")
                result.summary["inner_kind"] = "exfat"
                self._log.info(f"Container enthält ein exFAT-Abbild: {inner_name}")
                self._check_exfat_inner(view, result)
                return

            try:
                view.seek(UFS2_SUPERBLOCK_OFFSET + UFS2_MAGIC_OFFSET_IN_SB)
                ufs2_magic = struct.unpack("<i", view.read(4))[0] & 0xFFFFFFFF
            except Exception:
                ufs2_magic = 0
            if ufs2_magic == UFS2_MAGIC_VALUE:
                result.summary["nesting"] = self._text("pfs_nesting_ok_ufs2")
                result.summary["inner_kind"] = "ffpkg"
                self._log.info(f"Container enthält ein UFS2-Abbild: {inner_name}")
                return

            view.seek(0)
            inner_header = mkpfs_pfs.parse_image_header(view)
            if inner_header.magic != PFS_MAGIC_VALUE:
                result.summary["nesting"] = self._text("pfs_nesting_weder")
                result.set_failed(self._text("pfs_innen_weder",
                                             magic=f"{inner_header.magic:016X}"))
                return
            result.summary["inner_kind"] = "pfs"

            innen_kopf = inner_header
            innen_groesse = aussen.inodes[next(iter(aussen.file_inodes.values()))].logical_size
            inodes = mkpfs_pfs.parse_image_inodes(view, inner_header)
            innen_inodes = inodes
            parse_errors: list[str] = []
            uroot, _fpt, _dirents, _special = mkpfs_pfs.parse_superroot_and_indexes(
                view, inner_header, inodes, parse_errors
            )
            files, dirs, _ = mkpfs_pfs.build_tree_from_uroot(
                view, inner_header, inodes, uroot, parse_errors
            )
            innen_kopf = None                   # der Baum ist gelesen
            file_count = len(files)
            dir_count = max(0, len(dirs) - 1)   # der Wurzeleintrag "" zaehlt nicht mit
            result.summary["inner_files"] = file_count
            result.summary["inner_dirs"] = dir_count
            for parse_error in parse_errors[:5]:
                result.add_error(self._text("pfs_innen_befund", befund=parse_error))
            if self._baum_beschaedigt(result, "pfs_innen_befund", inner_header, inodes, parse_errors, innen_groesse):
                return

            if file_count == 0:
                result.summary["nesting"] = self._text("pfs_nesting_innen_leer")
                result.set_failed(self._text("pfs_innen_leer"))
                return

            # Der eigentliche Fehlerfall: genau ein Eintrag, keine Ordner - und
            # dieser Eintrag ist selbst wieder ein Abbild.
            if file_count == 1 and dir_count == 0:
                rel_name, inode_number = next(iter(files.items()))
                head = self._read_innermost_head(
                    mkpfs_pfs, view, inner_header, inodes[inode_number]
                )
                ist_exfat = head[EXFAT_SIGNATURE_OFFSET:EXFAT_SIGNATURE_OFFSET + len(EXFAT_SIGNATURE)] == EXFAT_SIGNATURE
                ist_pfs = len(head) >= 16 and struct.unpack_from("<q", head, 0x08)[0] == PFS_MAGIC_VALUE
                heisst_wie_abbild = rel_name.lower().endswith(NESTED_IMAGE_SUFFIXES)
                if ist_exfat or ist_pfs or heisst_wie_abbild:
                    art = self._text("pfs_art_exfat" if ist_exfat else (
                        "pfs_art_pfs" if ist_pfs else "pfs_art_weiteres"))
                    result.summary["nesting"] = self._text("pfs_nesting_falsch",
                                                           name=rel_name, art=art)
                    result.set_failed(self._text("pfs_falsch_verschachtelt",
                                                 art=art, name=rel_name))
                    return

            result.summary["nesting"] = self._text("pfs_nesting_ok")
            self._log.info(
                f"Verschachtelung geprüft: {file_count} Dateien in {dir_count} Ordnern "
                f"innerhalb von {inner_name}"
            )

            # Die Namensliste der innersten Ebene liegt jetzt ohnehin vor - also
            # gleich pruefen, ob die Pflichtdateien eines PS5-Dumps enthalten
            # sind. Ein aus einem unvollstaendigen Ordner gebauter Container ist
            # formal gueltig, startet auf der Konsole aber nicht; ohne diese
            # Pruefung faellt das nur auf, wenn man den Ordner selbst prueft.
            self._check_critical_files(files, result)
        except Exception as exc:
            # Eine misslungene Tiefenpruefung darf die uebrige Validierung nicht
            # scheitern lassen - sie wird als Hinweis vermerkt.
            result.summary["nesting"] = self._text("pfs_nesting_nicht_pruefbar", fehler=exc)
            self._log.info(f"Verschachtelungsprüfung fehlgeschlagen: {exc}")
            # Ausnahme davon: Der Baum der inneren Ebene liess sich nicht lesen, weil er hinter das Ende des inneren
            # Abbilds zeigt oder die Inode-Tabelle nicht passt (MkPFS: ValueError, "truncated read ..."; auf der
            # aeusseren Ebene meldet inspect_pfs_image dasselbe als "failed to ..."). Gesamtpruefung 22.12.2026:
            # Ordner-Inode der inneren Ebene hinter dem Ende, Urteil "OK". Ein Lesefehler des Datentraegers (OSError)
            # ist kein Urteil ueber den Aufbau - den meldet der Durchgang danach.
            if (innen_kopf is not None and isinstance(exc, ValueError) and not isinstance(exc, UnicodeError)
                    and self._aufbau_beurteilbar(innen_kopf, innen_inodes, innen_groesse)):
                result.set_corrupted(self._text("pfs_innen_befund", befund=exc))
        finally:
            if handle is not None:
                try:
                    handle.close()
                except Exception:
                    pass

    def _check_payload(self, fpath: Path, file_size: int, result: ValidationResult) -> bool:
        """Entpackt jeden Block des Containers und haelt ihn gegen seine Pruefwerte.

        Die Nutzdaten eines ``.ffpfsc`` liegen zlib-komprimiert vor, und jeder
        Block traegt seine Pruefsumme (Adler-32). Das Lesen der Datei
        (``sha256_stream``) bemerkt ein gekipptes Bit darin nicht - der
        Datentraeger liefert es klaglos aus. Erst das Entpacken schlaegt an.

        Gemessen am 04.11.2026 (Matrixlauf, Aufgabe 8): ein Byte in der Mitte
        einer frisch gebauten ``.ffpfsc`` verfaelscht, Validator ``OK``;
        ``mkpfs verify`` (Fehler: 1) und ``mkpfs unpack --deep`` (zlib:
        "incorrect data check") meldeten es. Dieselbe Pruefung macht das
        Programm nach jedem Bau (``abbild_pruefen``).

        Die Pruefung dauert so lange wie das Entpacken - bei einem grossen
        Titel Minuten - und belegt deshalb die erste Haelfte des Balkens
        (``self._skala``); das anschliessende SHA-256 die zweite.

        Grenzen, die dieser Test nicht ueberwindet: Ein Block, den mkpfs
        unkomprimiert abgelegt hat (nicht kleiner geworden), und ein
        unkomprimiertes ``.ffpfs`` tragen keinen Pruefwert - ein Bitfehler
        dort faellt nicht auf.

        Returns:
            False, wenn die Pruefung hier endet (Befund oder Abbruch; das
            Ergebnis ist dann gesetzt), sonst True.
        """
        if not _ensure_mkpfs_importable():
            return True
        try:
            from mkpfs import pfs as mkpfs_pfs
            from mkpfs.pbar import Progress
        except ImportError as exc:
            result.summary["payload"] = self._text("pfs_nutzdaten_nicht_pruefbar", fehler=exc)
            self._log.info(f"Entpackprüfung übersprungen: {exc}")
            return True

        try:
            kopf = mkpfs_pfs.inspect_pfs_image(fpath, verify_payloads=False)
            komprimiert = [rel for rel, nr in kopf.file_inodes.items()
                           if kopf.inodes[nr].is_compressed]
        except Exception as exc:
            result.summary["payload"] = self._text("pfs_nutzdaten_nicht_pruefbar", fehler=exc)
            self._log.info(f"Entpackprüfung nicht möglich: {exc}")
            return True
        if kopf.header is None or not komprimiert:
            result.summary["payload"] = self._text("pfs_nutzdaten_unkomprimiert")
            return True

        class _Abbruch(Exception):
            """Wird aus dem Fortschrittshoerer geworfen und beendet den Lauf."""

        etikett = self._text("pfs_phase_entpacken", name=fpath.name)
        gesamt = max(1, int(file_size))

        def _hoeren(aktion, *werte) -> None:
            # Vor dem Takt: Abbrechen soll nicht auf die naechste Anzeige warten.
            if self._is_cancelled():
                raise _Abbruch()
            if aktion != "step" or len(werte) < 3:
                return
            insgesamt = max(1, int(werte[2] or 1))
            fertig = min(insgesamt, max(0, int(werte[1] or 0)))
            self._report_progress(fertig * gesamt // insgesamt, 2 * gesamt, etikett)

        fehler: list[str] = []
        try:
            with open(fpath, "rb") as fh:
                geprueft, _crc, _manifest = mkpfs_pfs.verify_file_payload_hashes(
                    fh, kopf.header, kopf.inodes, kopf.file_inodes, fehler,
                    progress=Progress(enabled=False, listener=_hoeren))
        except _Abbruch:
            result.set_skipped(self._text("abgebrochen_ungelesen"))
            return False
        except Exception as exc:
            result.summary["payload"] = self._text("pfs_nutzdaten_nicht_pruefbar", fehler=exc)
            self._log.info(f"Entpackprüfung fehlgeschlagen: {exc}")
            return True

        # Ab hier gehoert dem SHA-256 nur noch die zweite Haelfte des Balkens.
        self._skala = (gesamt, 2 * gesamt)
        self._log.info(f"Entpackprüfung: {geprueft} Dateien, {len(fehler)} Fehler")
        if fehler:
            result.summary["payload"] = self._text("pfs_nutzdaten_kurz_defekt", anzahl=len(fehler))
            result.set_corrupted(self._text("pfs_nutzdaten_defekt", anzahl=len(fehler),
                                            erster=fehler[0]))
            return False
        result.summary["payload"] = self._text("pfs_nutzdaten_ok", dateien=geprueft)
        return True

    def validate(self, path: str) -> ValidationResult:
        result = ValidationResult(mode="ffpfs")
        fpath  = Path(path)
        #: (Versatz, Gesamtmass) des Balkens fuer das SHA-256; die Entpackpruefung
        #: nimmt sich die erste Haelfte, wenn sie laeuft (siehe ``_check_payload``).
        self._skala = (0, 0)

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

        self._log.info(f"Starte FFPFS-Validierung: {fpath.name} ({fmt_bytes(file_size)})")
        result.summary["file_size"] = fmt_bytes(file_size)
        result.summary["files_scanned"] = 1

        # ── Magic-Header prüfen (erste 16 Bytes) ────────────────────────────
        # PFS-Image-Header: version (int64) @ 0x00, magic (int64) @ 0x08
        magic_info = self._text("pfs_magic_unbekannt")
        ist_pfs_abbild = False
        try:
            with open(fpath, "rb") as fh:
                header = fh.read(16)

            if len(header) >= 16:
                # PFS-Image-Header: version @ 0x00 (int64), magic @ 0x08 (int64)
                version = struct.unpack_from("<q", header, 0x00)[0]
                magic   = struct.unpack_from("<q", header, 0x08)[0]

                if magic == PFS_MAGIC_VALUE:
                    # Korrekter PFS-Image-Container (mkpfs pack file)
                    ist_pfs_abbild = True
                    kennung = KNOWN_PFS_VERSIONS.get(version)
                    ver_name = (self._text(kennung) if kennung
                                else self._text("pfs_version_andere", version=version))
                    magic_info = self._text("pfs_magic_pfs", version=ver_name)
                    self._log.info(
                        f"PFS-Header erkannt: version={version}, "
                        f"magic=0x{magic:016X} ({magic_info})"
                    )
                else:
                    # Kein PFS-Image – prüfe ob es ein roher PFSC-Block ist
                    if len(header) >= 4:
                        pfsc_magic = struct.unpack_from("<I", header, 0x00)[0]
                        if pfsc_magic == PFSC_MAGIC_VALUE:
                            magic_info = self._text("pfs_magic_pfsc_ohne")
                            self._log.info(f"PFSC-Magic erkannt (raw): 0x{pfsc_magic:08X}")
                        else:
                            magic_info = self._text("pfs_magic_unbekannt_kopf",
                                                    version=f"{version:016X}",
                                                    magic=f"{magic:016X}")
                            # Weder PFS- noch PFSC-Kennung: Das ist kein
                            # Abbild. Bis zum 04.11.2026 nur ein Hinweis
                            # ("BESTANDEN: WARNING") - ein Container mit
                            # zerstoertem Anfang galt als bestanden.
                            result.set_corrupted(self._text("pfs_kopf_unbekannt",
                                                            version=f"{version:016X}",
                                                            magic=f"{magic:016X}"))
            elif len(header) >= 4:
                # Datei zu kurz für vollständigen Header – nur int32 lesen
                magic32 = struct.unpack_from("<I", header, 0x00)[0]
                if magic32 == PFSC_MAGIC_VALUE:
                    magic_info = self._text("pfs_magic_pfsc")
                else:
                    magic_info = self._text("pfs_magic_unbekannt_32", magic=f"{magic32:08X}")
                    result.set_corrupted(self._text("pfs_magic32_unbekannt", magic=f"{magic32:08X}"))

        except OSError as exc:
            result.add_error(self._text("pfs_kopf_lesefehler", fehler=exc))

        result.summary["magic"] = magic_info
        if result.status == "CORRUPTED":
            return result                     # kein Abbild - weiter zu lesen brachte nichts mehr

        # ── Groesse gegen den PFS-Kopf ──────────────────────────────────────
        # Vor allem anderen: Einem abgeschnittenen Abbild fehlen die Bloecke am
        # Ende, Kopf und Verzeichnisse am Anfang sind aber da. Bis v1.9.24 kam
        # es deshalb durch alle Pruefungen - gemessen am 17.09.2026: auf 1 MB
        # gekuerzte .ffpfs/.ffpfsc galten als bestanden.
        if ist_pfs_abbild and not self._check_size(fpath, file_size, result):
            return result

        # ── Tiefenprüfung der Verschachtelung ───────────────────────────────
        # Vor dem teuren Streaming-Read, damit ein falsch aufgebauter Container
        # sofort auffällt. Kostet nach Messung unter 1 MB und ~10 ms.
        self._check_nesting(fpath, result)

        # ── Nutzdaten entpacken (nur komprimierte Container) ─────────────────
        # Ein gekipptes Bit in den komprimierten Bloecken faellt beim blossen
        # Lesen nicht auf (siehe _check_payload). Nach einem Urteil ueber den
        # Aufbau lohnt es nicht mehr: Was schon beanstandet ist, braucht keine
        # Viertelstunde Entpacken.
        if ist_pfs_abbild and result.status in ("OK", "WARNING"):
            if not self._check_payload(fpath, file_size, result):
                return result

        # ── Vollständiger Streaming-Read + SHA-256 ───────────────────────────
        read_errors: list[str] = []
        file_hash = ""
        versatz, skala = self._skala
        try:
            with open(fpath, "rb") as fh:
                file_hash, read_errors = sha256_stream(
                    fh,
                    total_size=file_size,
                    progress_cb=lambda d, t: self._report_progress(
                        versatz + d, skala or t, fpath.name),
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
            result.set_corrupted(self._text("lesefehler_beschaedigt", anzahl=len(read_errors)))
        elif not result.errors:
            # Nur OK wenn kein Header-Fehler und keine Lesefehler
            result.status = "OK"

        self._log.info(
            f"FFPFS-Validierung abgeschlossen: {result.status} | "
            f"SHA-256: {file_hash[:16]}..."
        )
        return result
