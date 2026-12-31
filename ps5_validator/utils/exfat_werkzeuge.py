# -*- coding: utf-8 -*-
"""Hilfswerkzeuge fuer exFAT-Abbilder (seit v1.9.83):
- Boot-Sektor-Reparatur aus dem Backup-VBR
- Inhalt entpacken und neu aufbauen (ueber MkPFS CLI)
"""
from __future__ import annotations

import glob
import logging
import os
import struct
import subprocess
import sys
import threading
import time
import weakref
from typing import Callable

from ps5_validator.utils import file_io, pfadvergleich, plattform, prozess_beenden, vorabpruefung

logger = logging.getLogger(__name__)

# exFAT VBR-Struktur: 12 Sektoren a 512 Bytes
_VBR_SEKTOREN = 12
_SEKTOR_BYTES = 512
_VBR_BYTES = _VBR_SEKTOREN * _SEKTOR_BYTES

_OEM_VERSATZ = 3
_OEM_NAME = b"EXFAT   "
_SIG_VERSATZ = 510
_BOOT_SIG = b"\x55\xAA"

#: Die eigenen Saetze dieses Moduls: Kennung -> deutscher Satz (Rueckgabe ohne ``t``, Protokoll, aeltere Aufrufer). Mit ``t``
#: bildet :func:`_satz` den Text aus ``exfat.fehler.<kennung>`` in der Sprache des Fensters. Bis 08.12.2026 (gp5 R3S-1) kamen
#: diese Saetze im PKG-Fenster in jeder Sprache deutsch an ("Repair failed: Weder primaerer noch Backup-VBR ist gueltig ...").
SAETZE = {
    "vbr_zu_klein": "Datei zu klein fuer einen vollstaendigen primaeren VBR.",
    "kein_backup": "Kein Backup-VBR vorhanden (Datei zu kurz).",
    "vbr_ungueltig": "Weder primaerer noch Backup-VBR ist gueltig – Reparatur nicht moeglich.",
    "mkpfs_fehlt": "MkPFS-Ordner nicht gefunden.",
    "abgebrochen": "Abgebrochen.",
    "zeitgrenze": "Zeitüberschreitung ({timeout} s).",
    "ordner_fehlt": "Ordner nicht gefunden: {ordner}",
    "ziel_im_ordner": "Das Ziel liegt im Ordner, der gepackt wird – bitte ein Ziel außerhalb wählen.",
    "ziel_ist_ordner": "Das Ziel ist ein Ordner: {ziel}",
    "kein_abbild": "MkPFS hat kein Abbild geschrieben.",
    "namen_kollidieren": "{count} Namen kollidieren unter Windows: {names}",
    "namen_gekuerzt": "{count} Namen enden mit Punkt oder Leerzeichen, Windows wuerde sie umbenennen: {names}",
}


def _satz(t: "Callable[..., str] | None", art: str, **werte: object) -> str:
    """Der Satz ``art`` aus :data:`SAETZE` - mit ``t`` in der Sprache des Fensters, sonst deutsch."""
    if t is not None:
        schluessel = "exfat.fehler." + art
        try:
            text = t(schluessel, **werte)
        except (KeyError, IndexError, ValueError):
            text = schluessel
        if text != schluessel:
            return text
    return SAETZE[art].format(**werte)


#: Rueckgabe-Marker von :func:`exfat_boot_sektor_reparieren`.
MARKER_PRIMAER_OK = "primaer_ok"
MARKER_REPARIERT = "repariert"

#: Mindest-Zeitgrenzen fuer MkPFS-Unterprozesse (Sekunden); bei einem grossen Abbild waechst die Grenze mit der Groesse
#: (:func:`_zeitgrenze`) - die festen 300/600 s rissen auf einer USB-Festplatte ab etwa 18 GB ab (Gesamtpruefung 03.12.2026, PF-4).
TIMEOUT_ENTPACKEN = 300
TIMEOUT_AUFBAUEN = 600


def exfat_vbr_gueltig(vbr: bytes) -> bool:
    """True wenn OEM-Name und Boot-Signatur eines exFAT-VBR stimmen."""
    if len(vbr) < _SEKTOR_BYTES:
        return False
    return (
        vbr[_OEM_VERSATZ : _OEM_VERSATZ + 8] == _OEM_NAME
        and vbr[_SIG_VERSATZ : _SIG_VERSATZ + 2] == _BOOT_SIG
    )


#: Die Sektorgroessen, die exFAT erlaubt (BytesPerSectorShift 9 bis 12, Offset 0x6C).
_SEKTORGROESSEN = (512, 1024, 2048, 4096)


def exfat_boot_region_gueltig(region: bytes) -> bool:
    """True, wenn eine exFAT-Boot-Region (12 Sektoren ab ihrem Boot-Sektor) unversehrt ist: OEM-Name, Boot-Signatur, eine erlaubte
    Sektorgroesse und die Pruefsumme.

    Die Sektoren 0 bis 10 ergeben eine 32-Bit-Summe (rotieren, addieren), Sektor 11 wiederholt sie; VolumeFlags (Offset 106, 107)
    und PercentInUse (112) zaehlen nicht mit, weil sie sich im Betrieb aendern - dieselbe Rechnung wie in
    ``ExtfatValidator._boot_region_defekt`` (Aufgabe 8). ``region`` darf laenger sein als die Region.
    """
    if not exfat_vbr_gueltig(region) or not 9 <= region[0x6C] <= 12:
        return False
    sektor = 1 << region[0x6C]
    if len(region) < _VBR_SEKTOREN * sektor:
        return False
    summe = 0
    for i, byte in enumerate(region[:11 * sektor]):
        if i in (106, 107, 112):
            continue
        summe = ((((summe & 1) << 31) | (summe >> 1)) + byte) & 0xFFFFFFFF
    return all(wert == summe for wert in struct.unpack_from("<%dI" % (sektor // 4), region, 11 * sektor))


def exfat_boot_sektor_reparieren(pfad: str, t: "Callable[..., str] | None" = None) -> tuple[bool, str]:
    """Stellt die primaere Boot-Region (Sektoren 0-11) aus der Sicherung (12-23) wieder her.

    Gibt ``(True, MARKER_PRIMAER_OK)`` zurueck, wenn die primaere Region unversehrt ist.
    Gibt ``(True, MARKER_REPARIERT)`` zurueck, wenn die Sicherung erfolgreich eingespielt wurde.
    Gibt ``(False, Fehlermeldung)`` zurueck, wenn die Reparatur nicht moeglich ist (mit ``t`` uebersetzt, R3S-1).

    Beide Regionen werden an ihrer Pruefsumme gemessen (:func:`exfat_boot_region_gueltig`). Bis zur Gesamtpruefung 22.12.2026
    zaehlten nur OEM-Name und 0x55AA: Sechs von sechs Schaeden am Boot-Sektor (FatOffset, ClusterHeapOffset, Wurzelcluster,
    Sektor- und Clustergroesse, Pruefsummen-Sektor) meldeten "bereits in Ordnung" und blieben stehen, obwohl die Sicherung heil
    war - und eine beschaedigte Sicherung wurde ueber den primaeren Bereich geschrieben und als Erfolg gemeldet. Die Sicherung
    liegt 12 Sektoren hinter dem Anfang; bei beschaedigter Sektorgroesse im Boot-Sektor wird sie an allen vier Stellen gesucht.
    """
    try:
        with open(pfad, "rb") as fh:
            anfang = fh.read(2 * _VBR_SEKTOREN * _SEKTORGROESSEN[-1])
    except OSError as exc:
        return False, str(exc)

    if len(anfang) < _VBR_BYTES:
        return False, _satz(t, "vbr_zu_klein")
    if len(anfang) < 2 * _VBR_BYTES:
        return False, _satz(t, "kein_backup")

    if exfat_boot_region_gueltig(anfang):
        return True, MARKER_PRIMAER_OK
    for sektor in _SEKTORGROESSEN:
        backup = anfang[_VBR_SEKTOREN * sektor:2 * _VBR_SEKTOREN * sektor]
        # Die Sicherung muss ihre eigene Lage bestaetigen (ihre Sektorgroesse = die, mit der sie gefunden wurde).
        if len(backup) > 0x6C and 1 << backup[0x6C] == sektor and exfat_boot_region_gueltig(backup):
            break
    else:
        return False, _satz(t, "vbr_ungueltig")

    try:
        with open(pfad, "r+b") as fh:
            fh.seek(0)
            fh.write(backup)
    except OSError as exc:
        return False, str(exc)

    return True, MARKER_REPARIERT


def mkpfs_eltern_suchen(wurzeln: list[str]) -> str:
    """Gibt den Elternordner des ``MkPFS-*``-Verzeichnisses zurueck, sonst ``""``."""
    for wurzel in wurzeln or []:
        for treffer in glob.glob(os.path.join(wurzel, "MkPFS-*")):
            if os.path.isdir(os.path.join(treffer, "mkpfs")):
                return wurzel
    return ""


#: Interner Selbstaufruf der gebauten Fassung (steht im Hauptmodul vor der Rechtepruefung, wie ``--ps4-mkpfs``).
SELBSTAUFRUF = "--mkpfs-exfat"

#: Angenommene Mindestgeschwindigkeit (Bytes je Sekunde), nach der die Zeitgrenze mit der Groesse waechst:
#: eine USB-Festplatte, die zugleich liest und schreibt, schafft rund 5 MiB/s. Die festen 300/600 s rissen ab etwa 18 GB ab.
_MINDEST_TEMPO = 5 * 1024 * 1024

#: Laufende MkPFS-Prozesse dieses Moduls - ``alle_beenden`` beendet sie beim Programmende.
_LAUFENDE: set = set()
#: Faeden der Laeufe, die ein Fenster gestartet hat (:func:`faden_anmelden`) - ``alle_beenden`` wartet auf sie.
_FAEDEN: set = set()
#: Faeden, fuer die :func:`alle_beenden` gerufen wurde: Ein Lauf in einem solchen Faden startet keinen MkPFS mehr und beendet seinen
#: laufenden Prozess im naechsten Takt (Pruefrunde 03.12.2026, F-C: Ein Faden in der Vorphase - Baum pruefen, Ordner messen - startete
#: seinen Prozess erst nach dem Schnappschuss von ``alle_beenden``; er lief beim Programmende verwaist weiter). Je Faden, nicht
#: global: Ein spaeterer Lauf in einem neuen Faden (oder in einem Test) bleibt davon unberuehrt.
_BEENDET: "weakref.WeakSet[threading.Thread]" = weakref.WeakSet()
_SPERRE = threading.Lock()


def _faden_beendet() -> bool:
    return threading.current_thread() in _BEENDET


def faden_anmelden(faden: "threading.Thread") -> None:
    """Merkt sich den Faden eines Laufs, damit :func:`alle_beenden` beim Programmende auf sein Aufraeumen warten kann."""
    with _SPERRE:
        _FAEDEN.difference_update({f for f in _FAEDEN if not f.is_alive()})
        _FAEDEN.add(faden)


def alle_beenden(warten: float = 0.0) -> None:
    """Beendet jeden noch laufenden MkPFS-Prozess samt Nachkommen - **beim Programmende**, nicht beim Schliessen eines Fensters.

    Ein Fenster setzt beim Schliessen nur den Abbruch seines eigenen Laufs (der beendet seinen Prozess selbst, alle 0,2 s). Endet aber
    das ganze Programm, bevor dieser Faden den Abbruch bemerkt hat, blieb MkPFS verwaist zurueck, schrieb unsichtbar weiter und liess
    ``<ziel>.ps5conv_neu`` liegen (Pruefrunde 03.12.2026, TK3-1). Darum beendet der Abbau des Programms hier alle Prozesse und wartet bis
    zu ``warten`` Sekunden auf die angemeldeten Faeden, die danach ihr halbes Ergebnis wegraeumen.
    """
    with _SPERRE:
        prozesse = list(_LAUFENDE)
        faeden = list(_FAEDEN)
        _BEENDET.update(faeden)                  # ihre Laeufe starten nichts mehr (siehe ``_BEENDET``)
    for prozess in prozesse:
        try:
            prozess_beenden.baum_beenden(prozess)
        except Exception as exc:  # noqa: BLE001 - ein schon beendeter Prozess ist kein Fehler
            logger.debug("MkPFS-Prozess nicht beendet: %s", exc)
    ende = time.monotonic() + max(0.0, warten)
    for faden in faeden:
        rest = ende - time.monotonic()
        if rest <= 0:
            break
        if faden is not threading.current_thread() and faden.is_alive():         # ein nicht gestarteter oder fertiger Faden braucht kein join
            faden.join(rest)


def befehl(mkpfs_ordner: str, argumente: list[str]) -> list[str]:
    """Der Aufruf von MkPFS als eigener Prozess.

    In der gebauten Fassung ist ``sys.executable`` die Programmdatei: ``[sys.executable, "-m", "mkpfs"]`` startete dort
    das ganze Programm noch einmal (Gesamtpruefung 03.12.2026, PF-1; der Kommentar bei ``_build_pip_command`` im Hauptmodul
    beschreibt denselben Fall fuer pip). Darum ruft sich die gebaute Fassung mit :data:`SELBSTAUFRUF` selbst auf.
    """
    if getattr(sys, "frozen", False):
        return [sys.executable, SELBSTAUFRUF, mkpfs_ordner] + list(argumente)
    return [sys.executable, "-m", "mkpfs"] + list(argumente)


def _zeitgrenze(mindestens: int, groesse: int) -> int:
    return int(max(mindestens, groesse // _MINDEST_TEMPO))


def _ordner_groesse(ordner: str) -> int:
    summe = 0
    try:
        for wurzel, _ordner, dateien in os.walk(ordner):
            for name in dateien:
                try:
                    summe += os.path.getsize(os.path.join(wurzel, name))
                except OSError:
                    continue
    except OSError:
        return summe
    return summe


def _mkpfs_ordner(mkpfs_eltern: str) -> str:
    """Der ``MkPFS-*``-Ordner (mit dem Paket ``mkpfs``) unterhalb von ``mkpfs_eltern`` - ``""``, wenn keiner da ist."""
    return next((t for t in sorted(glob.glob(os.path.join(mkpfs_eltern, "MkPFS-*")))
                 if os.path.isdir(os.path.join(t, "mkpfs"))), "")


def _mkpfs_ausfuehren(
    mkpfs_eltern: str,
    argumente: list[str],
    timeout: int,
    ausgabe_cb: Callable[[str], None] | None = None,
    abbruch: Callable[[], bool] | None = None,
    t: Callable[..., str] | None = None,
) -> tuple[bool, str]:
    """Fuehrt MkPFS CLI als Unterprozess aus und gibt (Erfolg, Ausgabe) zurueck (``t`` uebersetzt die eigenen Saetze).

    Die Ausgabe ist UTF-8 (``PYTHONUTF8``/``PYTHONIOENCODING``): Unter Windows stand der Strom des Kindes auf cp1252, und
    ein Pfad mit ``Ōkami``, Japanisch oder ``★`` brach MkPFS mit ``UnicodeEncodeError`` ab (PF-3). ``abbruch`` wird alle
    0,2 s gefragt; ``True`` beendet den Prozess samt Nachkommen. Bei Misserfolg steht am Ende der Ausgabe der Grund.
    """
    mkpfs_ordner = _mkpfs_ordner(mkpfs_eltern)
    if not mkpfs_ordner:
        return False, _satz(t, "mkpfs_fehlt")

    if _faden_beendet():                                      # das Programm endet (``alle_beenden``): nichts mehr starten
        return False, _satz(t, "abgebrochen")
    umgebung = {**os.environ, "PYTHONPATH": mkpfs_ordner, "PYTHONUTF8": "1", "PYTHONIOENCODING": "utf-8"}
    try:
        prozess = subprocess.Popen(
            befehl(mkpfs_ordner, argumente),
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding="utf-8", errors="replace",
            cwd=mkpfs_ordner, env=umgebung,
            **plattform.prozess_flags(),
        )
    except OSError as exc:
        return False, str(exc)

    with _SPERRE:
        _LAUFENDE.add(prozess)
    zeilen: list[str] = []                    # ganz: ``tree`` liefert Text, den der Aufrufer auswertet

    def _lesen() -> None:
        try:
            for zeile in prozess.stdout:                      # type: ignore[union-attr]
                zeile = zeile.rstrip()
                if not zeile:
                    continue
                zeilen.append(zeile)
                if ausgabe_cb:
                    try:
                        ausgabe_cb(zeile)
                    except Exception as exc:  # noqa: BLE001 - die Anzeige darf den Lauf nicht beenden
                        logger.debug("Ausgabe-Rueckruf: %s", exc)
        except (OSError, ValueError):
            pass

    leser = threading.Thread(target=_lesen, name="mkpfs-exfat-ausgabe", daemon=True)
    leser.start()
    ende = time.monotonic() + timeout
    grund = ""
    try:
        while prozess.poll() is None:
            if (abbruch is not None and abbruch()) or _faden_beendet():
                grund = _satz(t, "abgebrochen")
                break
            if time.monotonic() > ende:
                grund = _satz(t, "zeitgrenze", timeout=timeout)
                break
            time.sleep(0.2)
        if grund:
            prozess_beenden.baum_beenden(prozess)
        leser.join(timeout=10)
    finally:
        with _SPERRE:
            _LAUFENDE.discard(prozess)
        try:
            if prozess.stdout is not None:
                prozess.stdout.close()
        except OSError:
            pass
    ausgabe = "\n".join(zeilen).strip()
    if grund:
        return False, (ausgabe + "\n" + grund).strip()
    return prozess.returncode == 0, ausgabe


def abbild_pfade(mkpfs_eltern: str, quelle: str) -> list[str]:
    """Alle Pfade im exFAT-Abbild; leer, wenn es hier nicht lesbar ist (dann meldet MkPFS den Lesefehler selbst).

    Auf ``sys.path`` gehoert der ``MkPFS-*``-Ordner selbst (darin liegt das Paket ``mkpfs``), nicht ``mkpfs_eltern``: Bis R3U-1
    liess sich der Leser in einem frischen Prozess (Start aus dem Quelltext) nicht laden, die Pruefung lieferte still ``[]``.
    """
    mkpfs_ordner = _mkpfs_ordner(mkpfs_eltern) or mkpfs_eltern
    bekannt = mkpfs_ordner in sys.path
    try:
        if not bekannt:
            sys.path.insert(0, mkpfs_ordner)
        try:
            from mkpfs.exfat import ExfatReader  # noqa: PLC0415  # pyright: ignore[reportMissingImports]
        except ImportError as exc:
            logger.warning("exFAT-Namen nicht pruefbar, der Leser von MkPFS fehlt: %s", exc)
            return []
        with open(quelle, "rb") as fh:
            stapel = list(ExfatReader(fh).root_entries())
            pfade: list[str] = []
            while stapel:
                eintrag = stapel.pop()
                pfade.append(str(eintrag.rel_path))
                stapel.extend(getattr(eintrag, "children", None) or [])
    except Exception as exc:  # noqa: BLE001 - MkPFS selbst meldet einen Lesefehler verstaendlicher
        logger.debug("exFAT-Namen nicht pruefbar: %s", exc)
        return []
    finally:
        if not bekannt and mkpfs_ordner in sys.path:
            sys.path.remove(mkpfs_ordner)
    return pfade


def namenskollisionen(mkpfs_eltern: str, quelle: str) -> list[str]:
    """Pfade im exFAT-Abbild, die Windows als denselben Namen ansieht (``ufs2_dateisystem.namenskollisionen_pfade``).

    ``mkpfs unpack`` prueft das nicht und ueberschreibt die zweite Datei still mit der ersten (Gesamtpruefung 08.12.2026, R2H-1).
    """
    from ps5_validator.utils import ufs2_dateisystem  # noqa: PLC0415
    return ufs2_dateisystem.namenskollisionen_pfade(abbild_pfade(mkpfs_eltern, quelle))


def namen_gekuerzt(mkpfs_eltern: str, quelle: str) -> list[str]:
    """Pfade im exFAT-Abbild, denen Windows das letzte Zeichen naehme (``ufs2_dateisystem.namen_die_windows_kuerzt``)."""
    from ps5_validator.utils import ufs2_dateisystem  # noqa: PLC0415
    return ufs2_dateisystem.namen_die_windows_kuerzt(abbild_pfade(mkpfs_eltern, quelle))


def exfat_entpacken(
    wurzeln: list[str],
    quelle: str,
    ziel: str,
    ausgabe_cb: Callable[[str], None] | None = None,
    abbruch: Callable[[], bool] | None = None,
    t: Callable[..., str] | None = None,
) -> tuple[bool, str]:
    """Entpackt ein ``.exfat``-Abbild in einen Ordner (MkPFS ``unpack``).

    Traegt das Abbild Namen, die Windows gleichsetzt, wird nichts entpackt (``t`` uebersetzt die Meldung, R2H-1).
    """
    eltern = mkpfs_eltern_suchen(wurzeln)
    if not eltern:
        return False, _satz(t, "mkpfs_fehlt")
    for art, pruefen in (("namen_kollidieren", namenskollisionen), ("namen_gekuerzt", namen_gekuerzt)):
        betroffen = pruefen(eltern, quelle)
        if betroffen:
            # Kernaussage vorn, hoechstens drei gekuerzte Beispiele hinten: Die Statuszeile des Fensters ist begrenzt (R3S-2).
            beispiele = ", ".join(repr(n if len(n) <= 60 else "…" + n[-59:]) for n in betroffen[:3])
            return False, _satz(t, art, count=len(betroffen), names=beispiele + (", …" if len(betroffen) > 3 else ""))
    try:
        groesse = os.path.getsize(quelle)
    except OSError:
        groesse = 0
    return _mkpfs_ausfuehren(
        eltern, ["unpack", "--overwrite", quelle, ziel],
        _zeitgrenze(TIMEOUT_ENTPACKEN, groesse), ausgabe_cb, abbruch, t,
    )


def _ignoriert_funktion(mkpfs_ordner: str) -> "Callable[[str], bool] | None":
    """MkPFS' eigene Regel, welche Namen es auslaesst (``.DS_Store``, ``Thumbs.db``, ``._*``); ``None``, wenn sie sich nicht laden laesst.

    Ohne sie beurteilte die Vorabpruefung auch Dateien, die MkPFS gar nicht ins Abbild schreibt.
    """
    bekannt = mkpfs_ordner in sys.path
    try:
        if not bekannt:
            sys.path.insert(0, mkpfs_ordner)
        from mkpfs.utils import is_ignored_name  # noqa: PLC0415  # pyright: ignore[reportMissingImports]
        return is_ignored_name
    except Exception as exc:  # noqa: BLE001 - die Pruefung ist dann nur strenger
        logger.debug("MkPFS-Ignorierregel nicht ladbar: %s", exc)
        return None
    finally:
        if not bekannt and mkpfs_ordner in sys.path:
            sys.path.remove(mkpfs_ordner)


def baum_befunde(ordner: str, ignoriert: "Callable[[str], bool] | None" = None) -> "list[vorabpruefung.Befund]":
    """Was MkPFS am Ordner ablehnen wuerde (Nicht-ASCII-Namen, Verweise, verbotene Zeichen, Namenskollisionen) - nur die Fehler.

    Dieselbe Pruefung wie vor den Aufgaben (:func:`vorabpruefung.quellbefunde` fuer ``exfat``); die Texte dazu stehen unter
    ``preflight.vorab_<art>``.
    """
    abtastung = vorabpruefung.scan(ordner, ignoriert=ignoriert)
    return [b for b in vorabpruefung.quellbefunde(abtastung, "exfat") if b.schwere == "fehler"]


def _baum_text(befunde: "list[vorabpruefung.Befund]") -> str:
    """Die Befunde als kurzer Satz (nur fuer Aufrufer ohne Uebersetzung; das Fenster nimmt ``preflight.vorab_*``)."""
    teile = []
    for b in befunde:
        beispiele = ", ".join(b.eintraege[:3]) + (" …" if len(b.eintraege) > 3 or b.mehr else "")
        teile.append(f"{b.art}: {beispiele}")
    return "Der Ordner lässt sich nicht als exFAT-Abbild bauen – " + "; ".join(teile)


def ziel_im_ordner(ordner: str, ziel: str) -> bool:
    """Liegt das Ziel innerhalb des Ordners, der gepackt wird? Das Abbild enthielte sich selbst."""
    return bool(ziel) and bool(ordner) and pfadvergleich.liegt_in(ziel, ordner)


def exfat_aufbauen(
    wurzeln: list[str],
    ordner: str,
    ziel: str,
    ausgabe_cb: Callable[[str], None] | None = None,
    abbruch: Callable[[], bool] | None = None,
    befund_text: "Callable[[list[vorabpruefung.Befund]], str] | None" = None,
    t: Callable[..., str] | None = None,
) -> tuple[bool, str]:
    """Baut ein ``.exfat``-Abbild aus einem Ordner (MkPFS ``pack exfat``).

    ``befund_text`` formuliert die Befunde der Vorpruefung (das Fenster uebersetzt sie ueber ``preflight.vorab_*``); ohne ihn
    steht ein deutscher Satz in der Rueckgabe.

    Gebaut wird neben dem Ziel unter einem Zwischennamen; erst das fertige, nicht leere Abbild ersetzt das Ziel
    (auch ein schreibgeschuetztes). MkPFS oeffnet ein Ziel mit ``--overwrite`` vor der Pruefung des Baums - ein Fehler
    (Nicht-ASCII-Name, Zeitgrenze, voller Datentraeger) liess von einem vorhandenen Abbild 0 Byte uebrig (Gesamtpruefung
    03.12.2026, PF-2, gemessen 720 896 -> 0). Vorher prueft :func:`baum_befunde` den Ordner, und ein Ziel innerhalb
    des Ordners wird abgewiesen (das Abbild enthielte sich selbst).
    """
    eltern = mkpfs_eltern_suchen(wurzeln)
    if not eltern:
        return False, _satz(t, "mkpfs_fehlt")
    if not os.path.isdir(ordner):
        return False, _satz(t, "ordner_fehlt", ordner=ordner)
    if ziel_im_ordner(ordner, ziel):
        return False, _satz(t, "ziel_im_ordner")
    if os.path.isdir(ziel):
        return False, _satz(t, "ziel_ist_ordner", ziel=ziel)
    befunde = baum_befunde(ordner, _ignoriert_funktion(_mkpfs_ordner(eltern)))
    if befunde:
        return False, (befund_text or _baum_text)(befunde)
    zwischen = ziel + ".ps5conv_neu"
    try:
        if os.path.lexists(zwischen):
            os.remove(zwischen)                  # Rest eines frueheren, abgebrochenen Laufs dieses Programms
    except OSError as exc:
        return False, str(exc)
    ok, ausgabe = _mkpfs_ausfuehren(
        eltern,
        ["pack", "exfat", "--overwrite", ordner, zwischen],
        _zeitgrenze(TIMEOUT_AUFBAUEN, _ordner_groesse(ordner)),
        ausgabe_cb,
        abbruch,
        t,
    )
    try:
        if ok and (not os.path.isfile(zwischen) or os.path.getsize(zwischen) <= 0):
            ok, ausgabe = False, (ausgabe + "\n" + _satz(t, "kein_abbild")).strip()
        if ok:
            file_io.datei_ersetzen(zwischen, ziel)
    except OSError as exc:
        ok, ausgabe = False, (ausgabe + "\n" + str(exc)).strip()
    finally:
        try:
            if os.path.lexists(zwischen):
                os.remove(zwischen)
        except OSError:
            pass
    return ok, ausgabe
