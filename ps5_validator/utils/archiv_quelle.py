# -*- coding: utf-8 -*-
"""Archive (``.zip``, ``.7z``, ``.rar``) als Quelle fuer Aufgabe 1 - seit v1.9.70.

Ein Archiv mit einem Spielordner wird in einen Arbeitsordner entpackt; das Programm arbeitet danach mit dem
entpackten Dump-Ordner wie mit jedem anderen. Die Idee stammt aus PS5 FFPFSC PRO 1.3.0 ("supports .zip, .rar and
.7z") und aus PS5 Upload ("uploads of games, folders, disk images and .zip / .7z / .rar archives"); der Code ist neu.

* ``.zip`` entpackt die Standardbibliothek (``zipfile``), mit Pfadpruefung gegen ``..`` und absolute Pfade.
* ``.7z`` und ``.rar`` entpackt **7-Zip** (LGPL; fuer RAR gilt zusaetzlich die unRAR-Einschraenkung, die nur das
  Nachbauen des RAR-Packers verbietet): das mitgelieferte (``7-Zip-26.07/``) oder, wenn das fehlt, eines im
  Suchpfad bzw. unter ``C:\\Program Files\\7-Zip``.
"""
from __future__ import annotations

import collections
import lzma
import os
import platform
import re
import shutil
import stat
import subprocess
import sys
import threading
import time
import zipfile
import zlib
from pathlib import Path
from typing import Callable, Iterable

from ps5_validator.utils.authenticode import im_suchpfad
from ps5_validator.utils.dlc_emu import ist_dlc_ordnername

try:                                                    # ZIP-Methode 93 (Zstandard): ab Python 3.14 in ``zipfile``
    from compression.zstd import ZstdError as _ZstdFehler
except ImportError:                                     # aeltere Python-Fassungen: ``zipfile`` kennt die Methode nicht
    _ZstdFehler = ValueError

ENDUNGEN = (".zip", ".7z", ".rar")
#: Name des mitgelieferten 7-Zip-Ordners.
ORDNER = "7-Zip-26.07"

_Melder = Callable[[str], None]

#: So viel Platz muss auf dem Ziellaufwerk nach dem Entpacken noch frei sein (Gesamtpruefung 11.11.2026, SEC5): Die Pruefung
#: vor dem Start sah nur die Groesse der Archivdatei - ein Archiv, das ausgepackt ein Vielfaches braucht (oder absichtlich
#: aufgeblaeht ist), fuellte das Laufwerk, auf dem auch Windows liegt.
PLATZ_RESERVE = 1 << 30


def _platz_pruefen(ziel: str, benoetigt: int, reserve: int) -> None:
    """Bricht ab, wenn ``benoetigt`` plus ``reserve`` nicht mehr auf das Laufwerk von ``ziel`` passt."""
    try:
        frei = shutil.disk_usage(ziel).free
    except OSError:
        return                       # nicht pruefbar - dann gilt die Pruefung des Aufrufers
    if frei - benoetigt < reserve:
        raise ArchivFehler.aus("archiv_platz", frei=frei, noetig=benoetigt, reserve=reserve)


#: So lange darf das Lesen des Verzeichnisses eines Archivs dauern (Sekunden), bevor die entpackte Groesse als unbekannt gilt.
LISTE_FRIST = 30.0
#: Die Schlusszeile von ``7z l``: ``<Datum> <Uhrzeit>  <entpackt>  <gepackt>  <Anzahl> files, <Anzahl> folders`` (Datum und die Spalte
#: der gepackten Groesse fehlen bei manchen Formaten).
_LISTE_SUMME = re.compile(r"^\s*(?:\d{4}-\d{2}-\d{2}\s+\d{2}:\d{2}:\d{2})?\s+(\d+)\s+(?:\d+\s+)?\d+ files", re.M)


def summe_aus_liste(ausgabe: str) -> "int | None":
    """Die entpackte Gesamtgroesse aus dem Ende der Ausgabe von ``7z l``; ``None``, wenn die Schlusszeile fehlt."""
    treffer = _LISTE_SUMME.findall(ausgabe)
    return int(treffer[-1]) if treffer else None


def entpackte_groesse(archiv: str, wurzeln: "list[str] | None" = None, popen_extra: "dict | None" = None,
                      passwort: str = "", frist: float = LISTE_FRIST) -> "int | None":
    """Wie viele Bytes das Archiv entpackt belegt - aus seinem Verzeichnis, ohne etwas zu entpacken.

    Die Dateigroesse des Archivs sagt es nicht: Ein 7z von 36 GB brauchte entpackt 160 GB. ``.zip`` liest ``zipfile``, ``.7z`` und
    ``.rar`` das Verzeichnis ueber ``7z l``. ``None``, wenn es sich nicht lesen laesst (verschluesseltes Verzeichnis, kein 7-Zip, mehr
    als ``frist`` Sekunden, Fehler) - dann gilt die Pruefung des Aufrufers wie bisher.
    """
    endung = os.path.splitext(archiv)[1].lower()
    if endung not in ENDUNGEN or not os.path.isfile(archiv):
        return None
    if endung == ".zip":
        try:
            with zipfile.ZipFile(archiv) as z:
                return sum(max(0, i.file_size) for i in z.infolist())
        except (zipfile.BadZipFile, OSError, NotImplementedError, EOFError, ValueError):        # ValueError: Name nicht UTF-8 trotz Flag 0x800
            return None
    programm = siebenzip_suchen(wurzeln)
    if not programm:
        return None
    try:
        prozess = subprocess.Popen([programm, "l", "-y", "-p" + passwort, archiv], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                   stdin=subprocess.DEVNULL, **(popen_extra or {}))
    except OSError:
        return None
    wachter = threading.Timer(max(1.0, float(frist)), prozess.kill)
    wachter.daemon = True
    wachter.start()
    ende: "collections.deque[bytes]" = collections.deque(maxlen=8)        # die Liste kann Zehntausende Zeilen haben: nur das Ende zaehlt
    try:
        assert prozess.stdout is not None
        for zeile in prozess.stdout:
            ende.append(zeile)
        rc = prozess.wait()
    finally:
        wachter.cancel()
        if prozess.poll() is None:
            prozess.kill()
            prozess.wait()
    if rc != 0:
        return None
    return summe_aus_liste(b"".join(ende).decode("utf-8", errors="replace"))


#: Kennung -> deutscher Satz fuer ``str(exc)`` (Protokolldatei). Die Oberflaeche bildet den Satz ueber ``konsole_ftp.fehler_text`` aus
#: ``ftp.fehler.<kennung>`` (bis 28.12.2026 stand er in jeder Sprache deutsch im Fenster). ``{grund}``/``{ausgabe}`` sind der rohe
#: Text von ``zipfile``, Betriebssystem oder 7-Zip.
SAETZE = {
    "archiv_platz": "Zu wenig Platz auf dem Ziellaufwerk: {frei} Byte frei, {noetig} Byte muessten entpackt werden "
                    "({reserve} Byte bleiben mindestens frei)",
    "archiv_abgebrochen": "abgebrochen",
    "archiv_pfad": "Unzulaessiger Pfad im Archiv: {pfad}",
    "archiv_kein_zip": "Kein gueltiges ZIP-Archiv: {grund}",
    "archiv_zip_defekt": "ZIP nicht entpackbar: {grund}",
    "archiv_7zip_start": "7-Zip laesst sich nicht starten: {grund}",
    "archiv_7zip_meldet": "7-Zip meldet Fehler (Code {code}): {ausgabe}",
    "archiv_7zip_fehlt": "7-Zip nicht gefunden",
    "archiv_kein_archiv": "Kein Archiv: {pfad}",
    "archiv_verweis": "Unzulaessige Verknuepfung im Archiv: {pfad} -> {ziel}",
    "archiv_passwort": "Das Archiv ist verschluesselt und kein bekanntes Passwort passt",
}


class ArchivFehler(Exception):
    """Entpacken gescheitert; die Meldung ist fuer das Protokoll gedacht (``art``/``werte`` wie bei ``konsole_ftp.FtpFehler``)."""

    #: ``konsole_ftp.fehler_text`` uebersetzt Fehler dieser Klasse ueber ``ftp.fehler.<art>``.
    KENNUNG_UEBERSETZBAR = True

    def __init__(self, text: str = "", *, art: str = "", werte: "dict | None" = None) -> None:
        super().__init__(text)
        self.art = art
        self.werte = dict(werte or {})

    @classmethod
    def aus(cls, art: str, **werte: object) -> "ArchivFehler":
        """Der Fehler der Art ``art`` mit dem deutschen Satz aus :data:`SAETZE` als Text."""
        return cls(SAETZE[art].format(**werte), art=art, werte=werte)


class PasswortFehler(ArchivFehler):
    """Das Archiv ist verschluesselt und ein Passwort fehlt oder ist falsch.

    Ohne diese Unterscheidung meldete 7-Zip "Break signaled" (Code 255): Es fragt auf der Konsole nach dem Passwort,
    liest aber nichts (``stdin`` ist ``NUL``, das Programm hat keine Konsole) - Meldung des Anwenders am 14.10.2026 mit
    einer passwortgeschuetzten .rar.
    """


#: Passwoerter, mit denen Spiel-Archive aus der Szene ueblicherweise verschluesselt sind (Angabe des Anwenders,
#: 14.10.2026). Sie werden der Reihe nach probiert, bevor das Programm den Anwender fragt.
BEKANNTE_PASSWOERTER = ("pippo", "DLPSGAME.COM")

#: Woran sich bei 7-Zip ein fehlendes oder falsches Passwort erkennen laesst.
_PASSWORT_MUSTER = re.compile(r"wrong password|encrypted archive|data error in encrypted|enter password|break signaled",
                              re.IGNORECASE)


def ist_archiv(pfad: str) -> bool:
    return os.path.isfile(pfad) and os.path.splitext(pfad)[1].lower() in ENDUNGEN


#: Ein Teil eines mit 7-Zip geteilten Archivs: ``spiel.7z.001``, ``spiel.zip.002`` ...
_TEILARCHIV = re.compile(r"\.(7z|zip)\.\d{3}$", re.IGNORECASE)


def ist_teilarchiv(pfad: str) -> bool:
    """Ob ``pfad`` nach seinem Namen ein Teil eines geteilten Archivs ist (``spiel.7z.001``).

    Solche Teile nimmt das Programm nicht als Quelle. Ohne eigene Meldung hiess es nur "kein Ordner" oder "kein Archiv"
    (Gesamtpruefung 28.12.2026). Mehrteilige ``.rar`` gehoeren nicht dazu: Ihr erster Teil endet auf ``.rar`` und geht ueber 7-Zip.
    """
    return bool(_TEILARCHIV.search(os.path.basename(pfad))) and os.path.isfile(pfad)


#: Baende eines mehrteiligen RAR. Neue Zaehlung: ``spiel.part1.rar``, ``spiel.part2.rar`` ... (auch ``part01``); alte Zaehlung:
#: ``spiel.rar``, dann ``spiel.r00``, ``spiel.r01`` ... (nach ``r99`` folgt ``s00``).
_RAR_NEU = re.compile(r"^(?P<stamm>.+)\.part(?P<nr>\d+)\.rar$", re.IGNORECASE)
_RAR_ALT = re.compile(r"^(?P<stamm>.+)\.[r-z]\d\d$", re.IGNORECASE)


def _rar_band(pfad: str) -> "bool | None":
    """Sagt der Archivkopf, dass ``pfad`` ein Band eines mehrteiligen RAR ist?

    ``False`` auch fuer alles, was kein RAR ist. ``None``: ein RAR, dessen Kopf sich nicht lesen laesst (RAR 5 mit verschluesselten
    Koepfen) - dann entscheidet der Name. Gemessen am 28.12.2026 an Baenden aus RAR 6.24: RAR 5 fuehrt das Merkmal in den
    Archiv-Flags (Bit 0), RAR 4 in den Flags des Hauptkopfs (``MHD_VOLUME``, Bit 0).
    """
    try:
        with open(pfad, "rb") as datei:
            kopf = datei.read(64)
    except OSError:
        return False
    if kopf.startswith(b"Rar!\x1a\x07\x01\x00"):                           # RAR 5: Kennung, CRC32, dann Zahlen wechselnder Laenge
        stelle = 12

        def _zahl() -> int:
            nonlocal stelle
            wert = schritt = 0
            while stelle < len(kopf):
                byte = kopf[stelle]
                stelle += 1
                wert |= (byte & 0x7F) << schritt
                schritt += 7
                if not byte & 0x80:
                    return wert
            return -1

        _groesse, art, kopf_flags = _zahl(), _zahl(), _zahl()
        if art != 1 or kopf_flags < 0:                                        # Art 4 = Verschluesselungskopf: Archivkopf nicht lesbar
            return None
        if kopf_flags & 0x01:
            _zahl()                                                           # Groesse des Zusatzbereichs
        if kopf_flags & 0x02:
            _zahl()                                                           # Groesse des Datenbereichs
        flags = _zahl()
        return None if flags < 0 else bool(flags & 0x01)
    if kopf.startswith(b"Rar!\x1a\x07\x00") and len(kopf) >= 12 and kopf[9] == 0x73:
        return bool(int.from_bytes(kopf[10:12], "little") & 0x0001)          # RAR 4: CRC (2), Art 0x73, Flags (2)
    return False


def _im_ordner(ordner: str) -> "list[str]":
    try:
        return os.listdir(ordner or ".")
    except OSError:
        return []


def rar_erster_teil(pfad: str) -> str:
    """Zu einem spaeteren Band eines mehrteiligen RAR der Pfad des ersten - ``""``, wenn ``pfad`` kein spaeteres Band ist.

    ``spiel.part2.rar`` -> ``spiel.part1.rar``, ``spiel.r00`` -> ``spiel.rar``. 7-Zip liest ein mehrteiliges RAR nur vom ersten Band aus;
    mit einem spaeteren scheiterte das Entpacken mit "Headers Error" (gemessen 28.12.2026). Der Name allein genuegt nicht: Die Datei
    muss nach ihrem Kopf ein Band sein (bei der neuen Zaehlung auch ein RAR mit verschluesselten Koepfen).
    """
    ordner, name = os.path.split(pfad)
    neu = _RAR_NEU.match(name)
    if neu:
        if int(neu.group("nr")) <= 1 or _rar_band(pfad) is False:
            return ""
        erster = "%s.part%s.rar" % (neu.group("stamm"), "1".zfill(len(neu.group("nr"))))
    elif _RAR_ALT.match(name) and _rar_band(pfad) is True:
        erster = name[:-4] + ".rar"
    else:
        return ""
    vorhanden = {os.path.normcase(anderer): anderer for anderer in _im_ordner(ordner)}
    return os.path.join(ordner, vorhanden.get(os.path.normcase(erster), erster))


def rar_weitere_teile(pfad: str) -> "list[str]":
    """Die uebrigen Baende des mehrteiligen RAR, dessen erster Teil ``pfad`` ist - leer bei einem einteiligen Archiv.

    Fuer "Quelle nach Erfolg loeschen": Bis zum 28.12.2026 verschwand nur der erste Teil, die uebrigen blieben nutzlos liegen
    (gemessen). Gezaehlt wird nur, was im selben Ordner liegt, dem Namen nach zum selben Archiv gehoert und nach seinem Kopf selbst
    ein Band ist; ist schon ``pfad`` nach seinem Kopf keines, gibt es keine.
    """
    ordner, name = os.path.split(pfad)
    erster = _rar_band(pfad)
    if not name.lower().endswith(".rar") or erster is False:
        return []
    neu = _RAR_NEU.match(name)
    if neu and int(neu.group("nr")) != 1:
        return []                                                             # ein spaeteres Band ist nicht der Anfang eines Archivs
    if not neu and erster is not True:
        return []                                                             # alte Zaehlung gibt es nur mit lesbarem Kopf (RAR 4)
    stamm = os.path.normcase(neu.group("stamm") if neu else name[:-4])
    teile = []
    for anderer in _im_ordner(ordner):
        if neu:
            treffer = _RAR_NEU.match(anderer)
            if not treffer or os.path.normcase(treffer.group("stamm")) != stamm or int(treffer.group("nr")) <= 1:
                continue
            rang = int(treffer.group("nr"))
        else:
            if not _RAR_ALT.match(anderer) or os.path.normcase(anderer[:-4]) != stamm:
                continue
            rang = (ord(anderer[-3].lower()) - ord("r")) * 100 + int(anderer[-2:])
        voll = os.path.join(ordner, anderer)
        band = _rar_band(voll) if os.path.isfile(voll) else False
        if band is True or (band is None and neu):
            teile.append((rang, voll))
    return [voll for _rang, voll in sorted(teile)]


def ohne_folgeteile(pfade: "list[str]") -> "list[str]":
    """``pfade`` ohne die spaeteren Baende, deren erster Teil auch in der Liste steht: Alle Teile zusammen gewaehlt sind ein Archiv."""
    da = {os.path.normcase(os.path.abspath(pfad)) for pfad in pfade}
    bleiben = []
    for pfad in pfade:
        erster = rar_erster_teil(pfad)
        if erster and os.path.normcase(os.path.abspath(erster)) in da:
            continue
        bleiben.append(pfad)
    return bleiben


def _unterordner() -> str:
    if sys.platform == "win32":
        return "windows"
    if sys.platform == "darwin":
        # Ab 7-Zip 26.06 gibt es fuer macOS je Architektur ein eigenes Paket (26.05 war ein Universal-Binary).
        return "macos-arm64" if platform.machine().lower() in ("arm64", "aarch64") else "macos-x64"
    return "linux-x64"


def siebenzip_suchen(wurzeln: list[str] | None = None) -> str:
    """Pfad zu einem 7-Zip, das ``.7z`` und ``.rar`` kann, sonst ``""``.

    ``7za`` und ``7zr`` (die schlanken Fassungen) koennen kein RAR und gelten deshalb nicht.
    """
    exe = "7z.exe" if sys.platform == "win32" else "7zz"
    for wurzel in wurzeln or []:
        kandidat = os.path.join(wurzel, ORDNER, _unterordner(), exe)
        if os.path.isfile(kandidat):
            return kandidat
    namen = ("7z", "7zz", "7zzs") if sys.platform != "win32" else ("7z",)
    for name in namen:
        gefunden = im_suchpfad(name)
        if gefunden:
            return gefunden
    if sys.platform == "win32":
        for basis in (os.environ.get("ProgramFiles", r"C:\Program Files"),
                      os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")):
            kandidat = os.path.join(basis, "7-Zip", "7z.exe")
            if os.path.isfile(kandidat):
                return kandidat
    return ""


def hat_spiel(ordner: str) -> bool:
    """Liegt in ``ordner`` ein Spiel (``sce_sys/param.json``)?"""
    return os.path.isfile(os.path.join(ordner, "sce_sys", "param.json"))


def spielwurzel(ordner: str) -> str:
    """Der Ordner im entpackten Baum, der ein Spiel enthaelt (``sce_sys/param.json``).

    Archive legen den Spiel-Ordner oft eine Ebene tiefer ab (``Spiel/sce_sys/...``). Gesucht wird, hoechstens
    drei Ebenen tief, zuerst am Stamm, dann ueber Ordner mit nur einem Eintrag nach unten, zuletzt breit. Findet
    sich nichts, bleibt der Stamm.
    """
    if hat_spiel(ordner):
        return ordner
    aktuell = ordner
    for _ in range(3):
        try:
            eintraege = [e for e in os.scandir(aktuell)]
        except OSError:
            break
        unter = [e.path for e in eintraege if e.is_dir()]
        if len(eintraege) == 1 and len(unter) == 1:
            aktuell = unter[0]
            if hat_spiel(aktuell):
                return aktuell
            continue
        break
    # Alle Treffer bis drei Ebenen tief, dann wie beim ZIP (archiv_baum.spielwurzel_aus_namen): der flachste, ein DLC-Ordner des
    # PS5-App-Dumpers ("EP9000-PPSA01234_00-...-ac") nach einem Spiel, dann nach dem Namen. Die Tiefensuche nahm den ersten Treffer -
    # ein DLC-Ordner mit eigener param.json in "A_DLC/" kam vor dem Spiel in "Z_Spiel/" (Gesamtpruefung 14.11.2026, R2-P5, R3-A2).
    treffer: "list[tuple[int, bool, str]]" = []
    for tiefe_wurzel, _dirs, _files in os.walk(ordner):
        rel = os.path.relpath(tiefe_wurzel, ordner)
        tiefe = 0 if rel == "." else rel.count(os.sep) + 1
        if tiefe > 3:
            _dirs[:] = []
            continue
        if tiefe and hat_spiel(tiefe_wurzel):
            # Mit "/" verglichen wie beim ZIP: "\" sortiert anders ("Games\..." nach "Games2\..."; R4-1).
            treffer.append((tiefe, ist_dlc_ordnername(os.path.basename(tiefe_wurzel)), rel.replace(os.sep, "/")))
            _dirs[:] = []                                   # in einem Spiel liegt kein zweites
    if treffer:
        return os.path.join(ordner, *sorted(treffer)[0][2].split("/"))
    return ordner


#: Was ein Packprogramm, das Betriebssystem oder die Szene dazulegt: Das vermisst niemand, wenn das Archiv geloescht wird.
_BEIWERK_NAMEN = ("thumbs.db", "desktop.ini", ".ds_store")
_BEIWERK_ENDUNGEN = (".nfo", ".diz", ".sfv", ".md5", ".sha1", ".sha256", ".url", ".txt")
_KENNDATEIEN = ("sce_sys/param.json", "sce_sys/param.sfo")


def _ist_beiwerk(name: str) -> bool:
    klein = name.lower()
    datei = klein.rsplit("/", 1)[-1]
    return (datei in _BEIWERK_NAMEN or datei.startswith("._") or datei.endswith(_BEIWERK_ENDUNGEN)
            or "__macosx" in klein.split("/"))


def neben_dem_spiel_namen(namen: "Iterable[str]", wurzel: str) -> "tuple[list[str], int]":
    """Was ausser dem Spiel unter ``wurzel`` noch im Archiv liegt: ``(Ordner weiterer Spiele, Zahl der uebrigen Dateien)``.

    ``namen`` sind die Eintraege mit ``/``, ``wurzel`` der Ordner des umgewandelten Spiels (``""`` = das Spiel liegt an der Wurzel, dann
    gehoert alles dazu). Umgewandelt wird immer nur EIN Spiel je Archiv (:func:`spielwurzel`). "Quelle nach Erfolg loeschen" entfernte
    trotzdem das ganze Archiv, samt dem zweiten Spiel und allem anderen darin (Gesamtpruefung 28.12.2026, gemessen).
    """
    vorne = wurzel.strip("/") + "/"
    if vorne == "/":
        return [], 0
    rest = [n for n in (str(name).replace("\\", "/") for name in namen)
            if n and not n.endswith("/") and not n.startswith(vorne) and not _ist_beiwerk(n)]
    spiele: "set[str]" = set()
    for name in rest:
        for kenndatei in _KENNDATEIEN:
            if name.lower().endswith("/" + kenndatei):
                ordner = name[:-len(kenndatei) - 1]
                if not ist_dlc_ordnername(ordner.rsplit("/", 1)[-1]):
                    spiele.add(ordner)
    uebrige = sum(1 for name in rest if not any(name.startswith(ordner + "/") for ordner in spiele))
    return sorted(spiele), uebrige


def neben_dem_spiel(ordner: str, wurzel: str) -> "tuple[list[str], int]":
    """Wie :func:`neben_dem_spiel_namen`, fuer ein entpacktes Archiv: ``ordner`` ist der Entpackordner, ``wurzel`` das Spiel darin."""
    rel = os.path.relpath(wurzel, ordner).replace(os.sep, "/")
    if rel == ".":
        return [], 0
    namen: "list[str]" = []
    for pfad, unter, dateien in os.walk(ordner):
        hier = os.path.relpath(pfad, ordner).replace(os.sep, "/")
        vorne = "" if hier == "." else hier + "/"
        unter[:] = [u for u in unter if vorne + u != rel]       # das Spiel selbst (oft Zehntausende Dateien) nicht mitlesen
        namen.extend(vorne + d for d in dateien)
    return neben_dem_spiel_namen(namen, rel)


def zip_ist_aes(archiv: str) -> bool:
    """Ob ein ZIP-Archiv AES-verschluesselte Eintraege hat (Packverfahren 99); ein unlesbares Archiv gilt als nicht AES."""
    try:
        with zipfile.ZipFile(archiv) as z:
            return any(i.compress_type == 99 for i in z.infolist())
    except (zipfile.BadZipFile, OSError, NotImplementedError, ValueError):      # NotImplementedError: "version needed" ueber 6.3 (F-5); ValueError: Name nicht UTF-8
        return False


#: Die Packverfahren, die ``zipfile`` entpacken kann: Stored, Deflate, BZip2, LZMA.
_ZIPFILE_VERFAHREN = (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED, zipfile.ZIP_BZIP2, zipfile.ZIP_LZMA)


def zip_braucht_7zip(archiv: str) -> bool:
    """Ob ein ZIP ein Packverfahren nutzt, das ``zipfile`` nicht kann (AES 99, Deflate64 9, PPMd 98, ...) - dann entpackt 7-Zip.

    Gesamtpruefung 14.11.2026 (R2-P1): Nur AES ging an 7-Zip. Ein ZipCrypto-Archiv mit Deflate64 oder PPMd scheiterte in ``zipfile`` mit
    "nicht unterstuetzt" - und die Passwortprobe hielt das fuer ein falsches Passwort: Der Anwender wurde immer wieder gefragt.
    """
    try:
        with zipfile.ZipFile(archiv) as z:
            return any(i.compress_type not in _ZIPFILE_VERFAHREN for i in z.infolist() if not i.is_dir())
    except (NotImplementedError, ValueError):
        # ``zipfile`` kennt die noetige ZIP-Version nicht ("zip file version 15.8", z. B. LZMA/PPMd von 7-Zip): ein Fall fuer 7-Zip
        # statt eines rohen Fehlertextes (Gesamtpruefung 03.12.2026, F-5). Ebenso ein Eintrag mit UTF-8-Flag und ungueltigem Namen
        # (``UnicodeDecodeError`` ist ein ``ValueError``): 7-Zip liest ihn (Pruefrunde 03.12.2026, B3).
        return True
    except (zipfile.BadZipFile, OSError):
        return False


def _zip_passwort_passt(z: zipfile.ZipFile, eintraege: "list[zipfile.ZipInfo]", kennwort: "bytes | None") -> bool:
    """Liest die kleinste verschluesselte Datei ganz: passt das Passwort? Ohne verschluesselte Datei immer ``True``.

    Gesamtpruefung 14.11.2026 (A2): Ein falsches Passwort trifft das Pruefbyte von ZipCrypto in 1 von 256 Faellen. Dann entschluesselt
    ``zipfile`` Unsinn, und das Entpacken scheitert mit zlib.error, LZMAError oder einer falschen Pruefsumme statt mit "Bad password" -
    die Liste der Passwoerter brach dort ab, statt das naechste zu probieren. Erst die ganze Datei samt Pruefsumme entscheidet.
    """
    verschluesselt = [i for i in eintraege if i.flag_bits & 0x1 and i.file_size > 0 and not i.is_dir()]
    if not verschluesselt:
        return True
    if kennwort is None:
        return False
    probe = min(verschluesselt, key=lambda i: i.file_size)
    try:
        with z.open(probe, pwd=kennwort) as quelle:
            while quelle.read(1 << 20):
                pass
    except Exception:  # noqa: BLE001 - jeder Fehler hier heisst: dieses Passwort passt nicht
        return False
    return True


#: Ab dieser Groesse wird ein ZIP-Eintrag stueckweise entpackt, mit Abbruchfrage je Stueck: ``z.extract`` einer Datei von mehreren GB
#: lief ununterbrochen durch, und das Beenden des Programms wartete vergeblich (Gesamtpruefung 23.11.2026).
_STROM_AB = 64 * 1024 * 1024
_STROM_STUECK = 8 * 1024 * 1024
_WINDOWS_UNZULAESSIG = re.compile(r'[:<>|"?*\x00-\x1f]')


def _name_schlicht(name: str) -> bool:
    """Ein Name, den ``zipfile`` beim Entpacken unveraendert uebernimmt (kein Teil mit Sonderzeichen, Punkt/Leerzeichen am Ende, ..)."""
    teile = [t for t in name.replace("\\", "/").split("/") if t]
    return bool(teile) and all(t not in (".", "..") and not _WINDOWS_UNZULAESSIG.search(t) and t.rstrip(" .") == t
                               for t in teile)


def _zip_datei_stroemen(z: zipfile.ZipFile, info: zipfile.ZipInfo, ziel_pfad: str, kennwort: "bytes | None",
                        abbruch: Callable[[], bool] | None) -> None:
    os.makedirs(os.path.dirname(ziel_pfad), exist_ok=True)
    with z.open(info, pwd=kennwort) as quelle, open(ziel_pfad, "wb") as ziel:
        while True:
            if abbruch and abbruch():
                raise ArchivFehler.aus("archiv_abgebrochen")
            block = quelle.read(_STROM_STUECK)
            if not block:
                break
            ziel.write(block)


def _zip_entpacken(archiv: str, ziel: str, melden: _Melder | None, abbruch: Callable[[], bool] | None,
                   passwort: str = "", reserve: int = PLATZ_RESERVE) -> None:
    ziel_abs = os.path.realpath(ziel)
    kennwort = passwort.encode("utf-8") if passwort else None
    try:
        with zipfile.ZipFile(archiv) as z:
            eintraege = z.infolist()
            if not _zip_passwort_passt(z, eintraege, kennwort):
                raise PasswortFehler("Bad password for file %s" % os.path.basename(archiv))
            # Die entpackte Groesse steht im Verzeichnis des Archivs (``file_size``); ``zipfile`` liest nie mehr, als dort steht.
            _platz_pruefen(ziel_abs, sum(max(0, i.file_size) for i in eintraege), reserve)
            gesamt = max(1, len(eintraege))
            letzte = -1
            for i, info in enumerate(eintraege, 1):
                if abbruch and abbruch():
                    raise ArchivFehler.aus("archiv_abgebrochen")
                ziel_pfad = os.path.realpath(os.path.join(ziel_abs, info.filename))
                if ziel_pfad != ziel_abs and not ziel_pfad.startswith(ziel_abs + os.sep):
                    raise ArchivFehler.aus("archiv_pfad", pfad=info.filename)
                if not info.is_dir() and info.file_size >= _STROM_AB and _name_schlicht(info.filename):
                    _zip_datei_stroemen(z, info, ziel_pfad, kennwort, abbruch)
                else:
                    z.extract(info, ziel_abs, pwd=kennwort)
                prozent = i * 100 // gesamt
                if melden and prozent != letzte and prozent % 5 == 0:
                    letzte = prozent
                    melden("%d%%" % prozent)
    except zipfile.BadZipFile as exc:
        raise ArchivFehler.aus("archiv_kein_zip", grund=exc) from exc
    except RuntimeError as exc:
        # zipfile meldet "File ... is encrypted, password required" bzw. "Bad password for file ..."
        if "password" in str(exc).lower():
            raise PasswortFehler(str(exc)) from exc
        raise ArchivFehler.aus("archiv_zip_defekt", grund=exc) from exc
    except (OSError, zlib.error, lzma.LZMAError, EOFError, NotImplementedError, ValueError, _ZstdFehler) as exc:        # ValueError: Name nicht UTF-8 (B3)
        raise ArchivFehler.aus("archiv_zip_defekt", grund=exc) from exc


def _siebenzip_entpacken(archiv: str, ziel: str, programm: str, melden: _Melder | None,
                         abbruch: Callable[[], bool] | None, popen_extra: dict | None, passwort: str = "",
                         reserve: int = PLATZ_RESERVE, prozess_ablage: "dict | None" = None) -> None:
    if sys.platform != "win32":
        try:
            os.chmod(programm, os.stat(programm).st_mode | stat.S_IXUSR | stat.S_IXGRP | stat.S_IXOTH)
        except OSError:
            pass
    # -y: keine Rueckfragen, -bsp1: Fortschritt in Prozent auf stdout, -bso0/-bse1: nur Fehler auf stderr.
    # -p<Passwort> immer mitgeben (leer = keines): Sonst fragt 7-Zip bei einem verschluesselten Archiv auf der Konsole
    # nach, bekommt von stdin nichts und bricht mit "Break signaled" ab.
    befehl = [programm, "x", "-y", "-bsp1", "-bso0", "-bse1", "-p" + passwort, "-o" + ziel, archiv]
    try:
        prozess = subprocess.Popen(befehl, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                                   stdin=subprocess.DEVNULL, **(popen_extra or {}))
    except OSError as exc:
        raise ArchivFehler.aus("archiv_7zip_start", grund=exc) from exc
    if prozess_ablage is not None:
        # Wer beendet (Programmende), haelt 7-Zip damit sofort an - die Abbruchfrage unten kommt erst nach dem naechsten
        # Stueck Ausgabe, und bei einer grossen Datei schreibt 7-Zip lange nichts (Gesamtpruefung 23.11.2026).
        prozess_ablage["prozess"] = prozess
    ausgabe: list[str] = []
    letzte = -1
    assert prozess.stdout is not None
    puffer = b""
    platz_geprueft = float("-inf")
    while True:
        if abbruch and abbruch():
            prozess.kill()
            prozess.wait()
            raise ArchivFehler.aus("archiv_abgebrochen")
        # Die entpackte Groesse nennt 7-Zip vorab nicht: Waehrend des Entpackens nachsehen, ob das Laufwerk noch Platz
        # fuer die Reserve hat, und sonst anhalten, bevor es voll ist.
        jetzt = time.monotonic()
        if jetzt - platz_geprueft >= 1.0:
            platz_geprueft = jetzt
            try:
                _platz_pruefen(ziel, 0, reserve)
            except ArchivFehler:
                prozess.kill()
                prozess.wait()
                raise
        # read1: was gerade da ist (hoechstens 256 Bytes) - ``read(256)`` wartete, bis 256 Bytes beisammen waren, und die
        # Abbruchfrage oben kam entsprechend selten.
        lesen = getattr(prozess.stdout, "read1", prozess.stdout.read)
        stueck = lesen(256)
        if not stueck:
            break
        puffer += stueck
        text = puffer.decode("utf-8", errors="replace")
        for treffer in re.finditer(r"(\d{1,3})%", text):
            wert = int(treffer.group(1))
            if wert != letzte and wert % 5 == 0 and melden:
                letzte = wert
                melden("%d%%" % wert)
        puffer = puffer[-16:]
        ausgabe.append(stueck.decode("utf-8", errors="replace"))
    rc = prozess.wait()
    if rc != 0:
        roh = "".join(ausgabe)
        # 7-Zip schreibt den Fortschritt mit \r in dieselbe Zeile wie die Fehlermeldung: nur bis \r oder \n wegschneiden
        # ("0%\rERROR: Wrong password" ging sonst samt Meldung verloren).
        rest = re.sub(r"\s*\d{1,3}%[^\r\n]*", " ", roh.replace("\r", "\r\n"))
        zeilen = [z.strip() for z in rest.splitlines() if z.strip()]
        if _PASSWORT_MUSTER.search(roh):
            raise PasswortFehler(" | ".join(zeilen[-4:])[:400])
        raise ArchivFehler.aus("archiv_7zip_meldet", code=rc, ausgabe=" | ".join(zeilen[-4:])[:400])


def entpacken(archiv: str, ziel: str, *, wurzeln: list[str] | None = None, melden: _Melder | None = None,
              abbruch: Callable[[], bool] | None = None, popen_extra: dict | None = None,
              passwort: str = "", platz_reserve: int = PLATZ_RESERVE,
              weitere_passwoerter: "list[str] | tuple[str, ...]" = (),
              prozess_ablage: "dict | None" = None) -> str:
    """Entpackt ``archiv`` nach ``ziel`` und gibt den Spiel-Ordner darin zurueck.

    Args:
        prozess_ablage: Nimmt den laufenden 7-Zip-Prozess unter ``"prozess"`` auf, damit das Programmende ihn beenden kann.
        platz_reserve: Soviel Platz bleibt auf dem Ziellaufwerk mindestens frei; wird es knapp, bricht das Entpacken ab.
        weitere_passwoerter: Die Passwortliste des Anwenders (Einstellung ``archiv_passwoerter``); sie wird nach den bekannten
            probiert, wenn kein ``passwort`` angegeben ist.

    Raises:
        PasswortFehler: Das Archiv ist verschluesselt, ``passwort`` fehlt oder stimmt nicht.
        ArchivFehler: Archiv unlesbar, 7-Zip fehlt (bei ``.7z``/``.rar``), zu wenig Platz, Abbruch oder Fehler beim
            Entpacken.
    """
    endung = os.path.splitext(archiv)[1].lower()
    if endung not in ENDUNGEN or not os.path.isfile(archiv):
        raise ArchivFehler.aus("archiv_kein_archiv", pfad=archiv)
    Path(ziel).mkdir(parents=True, exist_ok=True)
    programm = ""
    # Ein Packverfahren, das ``zipfile`` nicht kann - AES (WinZip, 99), Deflate64, PPMd ... -, entpackt 7-Zip (Gesamtpruefung
    # 14.11.2026, A6 und R2-P1).
    mit_zipfile = endung == ".zip" and not zip_braucht_7zip(archiv)
    if not mit_zipfile:
        programm = siebenzip_suchen(wurzeln)
        if not programm:
            raise ArchivFehler.aus("archiv_7zip_fehlt")
    # Ohne Angabe: erst ohne Passwort, dann die bekannten, dann die Liste des Anwenders. Mit Angabe nur dieses - ein falsches
    # Passwort des Anwenders soll nicht still durch ein anderes ersetzt werden, sondern ihn noch einmal fragen lassen.
    kandidaten = [passwort] if passwort else list(dict.fromkeys(["", *BEKANNTE_PASSWOERTER,
                                                                  *(p for p in weitere_passwoerter if p)]))
    letzter: PasswortFehler | None = None
    for kandidat in kandidaten:
        try:
            if mit_zipfile:
                _zip_entpacken(archiv, ziel, melden, abbruch, kandidat, platz_reserve)
            else:
                _siebenzip_entpacken(archiv, ziel, programm, melden, abbruch, popen_extra, kandidat, platz_reserve,
                                     prozess_ablage=prozess_ablage)
            letzter = None
            break
        except PasswortFehler as exc:
            letzter = exc
            _ziel_leeren(ziel)          # was vor dem Fehler entpackt war, wird nicht gebraucht
    if letzter is not None:
        raise letzter
    verknuepfung_nach_aussen(ziel)
    return spielwurzel(ziel)


def verknuepfung_nach_aussen(ziel: str) -> None:
    """Bricht ab, wenn das entpackte Archiv eine Verknuepfung enthaelt, die aus dem Ordner herauszeigt.

    ZIP legt beim Entpacken nie Verknuepfungen an (und prueft jeden Pfad vorher); 7-Zip dagegen kann sie aus
    7z- und RAR-Archiven wiederherstellen. Ein Spiele-Dump hat solche Verknuepfungen nicht - zeigt eine nach
    ``/etc`` oder in den Benutzerordner, wuerde das Programm beim Einlesen, Packen oder Loeschen
    dort hineinlaufen. Deshalb gilt: Verknuepfung, die ausserhalb von ``ziel`` endet = Fehler.

    Raises:
        ArchivFehler: Mit dem Namen der ersten gefundenen Verknuepfung.
    """
    wurzel = os.path.realpath(ziel)
    ist_knoten = getattr(os.path, "isjunction", lambda _pfad: False)
    offen = [ziel]
    while offen:
        ordner = offen.pop()
        try:
            eintraege = list(os.scandir(ordner))
        except OSError:
            continue
        for eintrag in eintraege:
            # DirEntry kennt Verknuepfung und Ordner schon aus dem Auflisten - kein weiterer Aufruf je Datei.
            ist_link = eintrag.is_symlink() or ist_knoten(eintrag.path)
            if ist_link:
                echt = os.path.realpath(eintrag.path)
                if echt != wurzel and not echt.startswith(wurzel + os.sep):
                    raise ArchivFehler.aus("archiv_verweis", pfad=os.path.relpath(eintrag.path, ziel), ziel=echt)
            elif eintrag.is_dir(follow_symlinks=False):
                offen.append(eintrag.path)


def _ziel_leeren(ziel: str) -> None:
    """Raeumt den Inhalt des Entpackordners weg (der Ordner selbst bleibt)."""
    try:
        for eintrag in os.scandir(ziel):
            if eintrag.is_dir(follow_symlinks=False):
                shutil.rmtree(eintrag.path, ignore_errors=True)
            else:
                try:
                    os.unlink(eintrag.path)
                except OSError:
                    pass
    except OSError:
        pass
