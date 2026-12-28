# -*- coding: utf-8 -*-
"""Ein Spiel am Rechner in einen anderen Ordner verschieben - der Knopf "Verschieben" der Bibliothek (seit dem 25.12.2026).

Ein Spiel ist ein Dump-Ordner, ein Abbild oder ein Paket. Zwei Wege, je nachdem, wo das Ziel liegt:

* **Derselbe Datentraeger:** :func:`umbenennen` - ein einziger Schritt des Dateisystems, sofort fertig oder gar nicht geschehen.
* **Ein anderer Datentraeger:** :func:`durch_kopie`. Kopiert wird in einen Zwischennamen im Zielordner (``~ps5neu_...``, den kennt die
  Betriebsdiagnose), dann wird jede Datei vom Ziellaufwerk zurueckgelesen und mit ihrer Pruefsumme verglichen, dann bekommt die
  Kopie ihren Namen, und **erst danach** verschwindet das Original - und nur, wenn es noch Datei fuer Datei das kopierte ist.
  Abbruch, Fehler oder eine veraenderte Quelle raeumen nur die Kopie weg.

Ueberschrieben wird nie: Gibt es am Ziel schon etwas mit diesem Namen, endet der Vorgang vorher.

Kein Tk und keine Einstellungen: Fenster, Fragen und Protokoll gehoeren dem Hauptmodul (``_bibliothek_verschieben``). Ablehnungen
kommen als :class:`Fehler` mit einer Kennung aus :data:`MELDUNGEN`; das Hauptmodul zeigt sie in der eingestellten Sprache.
"""
from __future__ import annotations

import ctypes
import errno
import hashlib
import logging
import os
import shutil
import sys
import time
import uuid
from dataclasses import dataclass, field
from typing import Callable

from ps5_validator.utils import bibliothek, file_io, pfadvergleich, quelle_loeschen, reste_karte

log = logging.getLogger(__name__)

#: Die Ablehnungen: Kennung -> Satz. Das Hauptmodul nimmt die uebersetzten (``library.verschieben.<kennung>``).
MELDUNGEN: dict[str, str] = {
    "quelle_fehlt": "Die Quelle gibt es nicht mehr: {pfad}",
    "verknuepfung": "Das ist eine Verknüpfung, kein eigener Ordner: {pfad}",
    "geschuetzt": "Das ist ein Laufwerk oder ein Ordner des Systems, der bleibt, wo er ist: {pfad}",
    "teilpaket": "Das ist ein Teil eines geteilten Pakets. Einzeln verschoben wäre das Paket unbrauchbar.",
    "in_gebrauch": "Die laufende Aufgabe benutzt dieses Spiel gerade.",
    "ziel_fehlt": "Den Zielordner gibt es nicht: {pfad}",
    "schon_dort": "Das Spiel liegt schon in diesem Ordner.",
    "ziel_in_quelle": "Der Zielordner liegt im Spielordner selbst.",
    "ziel_ist_spiel": "Der Zielordner gehört zu einem anderen Spiel: {pfad}",
    "ziel_gibt_es": "Am Ziel gibt es schon etwas mit diesem Namen: {pfad}",
    "verknuepfung_drin": "Im Spielordner liegt eine Verknüpfung, die sich nicht sicher kopieren lässt: {pfad}",
    "platz": "Am Ziel ist zu wenig Platz: gebraucht werden {noetig}, frei sind {frei}.",
    "fat32": "Das Ziel ist mit FAT32 formatiert, dort endet jede Datei bei 4 GB. Zu groß ist: {name}",
    "geaendert": "Das Spiel wurde während des Kopierens verändert.",
    "abweichung": "Die Kopie stimmt nicht mit dem Original überein: {name}",
    "kopie_fertig": "Die Kopie ist fertig und geprüft, bekam aber ihren Namen nicht, weil ein anderes Programm sie festhält. "
                    "Sie liegt hier: {pfad}",
}

#: Gelesen und geschrieben wird in Stuecken dieser Groesse; dazwischen wirkt der Abbruch.
BLOCK = 8 * 1024 * 1024
#: Ab dieser Groesse wird eine Datei beim Schliessen auf den Datentraeger geschrieben (``fsync``) statt nur in den Puffer. Fuer
#: Tausende kleiner Dateien kostete das auf einer Festplatte mehr Zeit als das Kopieren.
FSYNC_AB = 1024 * 1024
#: So lange (Sekunden) wird ein Umbenennen wiederholt, das am Griff eines anderen Programms scheitert - meist ist es der
#: Virenscanner, der die frische Kopie ansieht.
GEDULD_S = 30.0
#: Groesste Datei auf FAT32.
FAT32_GRENZE = 4 * 1024 ** 3 - 1

KOPIEREN, PRUEFEN, LOESCHEN = "kopieren", "pruefen", "loeschen"


class Fehler(Exception):
    """Verschoben wird nicht; das Original ist unveraendert. ``kennung`` ist ein Schluessel aus :data:`MELDUNGEN`.

    Liess sich die halbe Kopie nicht wegraeumen, traegt die Ausnahme (jede aus :func:`durch_kopie`) ihren Pfad als ``rest``.
    """

    def __init__(self, kennung: str, **werte: str) -> None:
        super().__init__(MELDUNGEN[kennung].format(**werte))
        self.kennung = kennung
        self.werte = werte


class Abgebrochen(Exception):
    """Der Anwender hat abgebrochen; die Kopie ist weggeraeumt, das Original unveraendert."""


@dataclass
class Bestand:
    """Was zu kopieren ist. ``dateien``: ``(relativer Pfad, Groesse, Aenderungszeit in ns)`` - bei einer einzelnen Datei ``""``."""

    dateien: list[tuple[str, int, int]] = field(default_factory=list)
    ordner: list[str] = field(default_factory=list)
    bytes: int = 0


@dataclass
class Ergebnis:
    """Wie es ausging. ``rest``: Hier liegt vom Original noch etwas (``""`` = alles weg), ``grund`` sagt warum.

    ``kennung`` ist gesetzt, wenn der Grund ein Satz aus :data:`MELDUNGEN` ist und keiner des Betriebssystems.
    """

    ziel: str
    rest: str = ""
    grund: str = ""
    kennung: str = ""


def _lang(pfad: str) -> str:
    """Windows: ``\\\\?\\``-Schreibweise - tief im Spielordner reichen die ueblichen 260 Zeichen nicht immer. Sonst unveraendert."""
    if sys.platform != "win32":
        return pfad
    pfad = os.path.abspath(pfad)
    if pfad.startswith("\\\\?\\"):
        return pfad
    return "\\\\?\\UNC\\" + pfad[2:] if pfad.startswith("\\\\") else "\\\\?\\" + pfad


def _in(wurzel: str, relativ: str) -> str:
    return _lang(os.path.join(wurzel, relativ) if relativ else wurzel)


def _spiel_um(ordner: str) -> str:
    """Der Spielordner, in dem ``ordner`` liegt oder der er selbst ist - sonst ``""``.

    Dort hinein verschoben wuerde das Spiel Teil des anderen: Die Bibliothek sucht in einem Spielordner nicht weiter, und wer das
    andere packt oder loescht, trifft beide (Gesamtpruefung 28.12.2026). Die Wurzel eines Laufwerks zaehlt nicht.
    """
    ort = os.path.abspath(ordner)
    while os.path.dirname(ort) != ort:
        if bibliothek._ist_dump_ordner(ort):
            return ort
        ort = os.path.dirname(ort)
    return ""


def ziel_pruefen(quelle: str, zielordner: str, *, in_gebrauch: "Callable[[str], bool] | None" = None) -> str:
    """Der kuenftige Pfad des Spiels - oder :class:`Fehler`, wenn es nicht dorthin kann. Aendert nichts."""
    quelle = os.path.abspath(quelle)
    if not os.path.lexists(quelle):
        raise Fehler("quelle_fehlt", pfad=quelle)
    if quelle_loeschen.ist_verknuepfung(quelle):
        raise Fehler("verknuepfung", pfad=quelle)
    if quelle_loeschen.geschuetzter_ort(quelle):
        raise Fehler("geschuetzt", pfad=quelle)
    if bibliothek.ist_teilpaket(quelle):
        raise Fehler("teilpaket")
    if in_gebrauch is not None and in_gebrauch(quelle):
        raise Fehler("in_gebrauch")
    if not os.path.isdir(zielordner):
        raise Fehler("ziel_fehlt", pfad=zielordner)
    if pfadvergleich.gleicher_ort(os.path.dirname(quelle), zielordner):
        raise Fehler("schon_dort")
    if os.path.isdir(quelle) and pfadvergleich.liegt_in(zielordner, quelle):
        raise Fehler("ziel_in_quelle")
    fremd = _spiel_um(zielordner)
    if fremd:
        raise Fehler("ziel_ist_spiel", pfad=fremd)
    ziel = os.path.join(os.path.abspath(zielordner), os.path.basename(quelle))
    if os.path.lexists(ziel):
        raise Fehler("ziel_gibt_es", pfad=ziel)
    return ziel


def gleicher_datentraeger(quelle: str, zielordner: str) -> bool:
    """Reicht vermutlich ein Umbenennen? Im Zweifel ``False`` (dann wird kopiert und geprueft)."""
    try:
        return os.stat(quelle).st_dev == os.stat(zielordner).st_dev
    except OSError:
        return False


def messen(quelle: str, *, abbruch: Callable[[], bool] = lambda: False,
           melden: "Callable[[int, int], None] | None" = None) -> Bestand:
    """Zaehlt, was zu kopieren ist. ``melden(Dateien, Bytes)`` nach jedem gelesenen Ordner."""
    bestand = Bestand()
    if os.path.isfile(quelle):
        st = os.stat(_lang(quelle))
        bestand.dateien.append(("", st.st_size, st.st_mtime_ns))
        bestand.bytes = st.st_size
        return bestand
    offen = [""]
    while offen:
        if abbruch():
            raise Abgebrochen()
        relativ = offen.pop()
        with os.scandir(_in(quelle, relativ)) as eintraege:
            for e in eintraege:
                pfad = os.path.join(relativ, e.name) if relativ else e.name
                if e.is_symlink() or getattr(e, "is_junction", lambda: False)():
                    raise Fehler("verknuepfung_drin", pfad=pfad)
                if e.is_dir(follow_symlinks=False):
                    bestand.ordner.append(pfad)
                    offen.append(pfad)
                    continue
                st = os.stat(_in(quelle, pfad))
                bestand.dateien.append((pfad, st.st_size, st.st_mtime_ns))
                bestand.bytes += st.st_size
        if melden is not None:
            melden(len(bestand.dateien), bestand.bytes)
    bestand.ordner.sort()
    # ``sce_sys`` und ganz am Ende ``eboot.bin``: Reisst der Lauf ab (Stromausfall), sieht die halbe Kopie nicht fertig aus.
    zuletzt = {n: i for i, n in enumerate(reste_karte.startdateien_zuletzt(sorted({d[0].split(os.sep, 1)[0] for d in bestand.dateien})))}
    bestand.dateien.sort(key=lambda d: (zuletzt[d[0].split(os.sep, 1)[0]], d[0]))
    return bestand


def platz_pruefen(bestand: Bestand, zielordner: str, *, dateisystem: str = "",
                  lesbar: Callable[[int], str] = str) -> None:
    """Passt der Bestand dorthin? Sonst :class:`Fehler`. ``lesbar`` macht aus Bytes einen Text."""
    if dateisystem.upper() in ("FAT", "FAT16", "FAT32"):
        for name, groesse, _zeit in bestand.dateien:
            if groesse > FAT32_GRENZE:
                raise Fehler("fat32", name="%s (%s)" % (name, lesbar(groesse)) if name else lesbar(groesse))
    try:
        frei = shutil.disk_usage(zielordner).free
    except OSError as exc:
        log.debug("Freier Platz in %s nicht lesbar: %s", zielordner, exc)
        return
    # Verwaltung des Dateisystems: ein Block je Datei und Ordner.
    noetig = bestand.bytes + 4096 * (len(bestand.dateien) + len(bestand.ordner))
    if noetig > frei:
        raise Fehler("platz", noetig=lesbar(noetig), frei=lesbar(frei))


def umbenennen(quelle: str, ziel: str) -> bool:
    """Verschiebt innerhalb eines Datentraegers. ``False``: Es ist doch ein anderer (Einhaengepunkt, Netzlaufwerk) - dann kopieren."""
    if os.path.lexists(ziel):
        raise Fehler("ziel_gibt_es", pfad=ziel)
    try:
        os.rename(_lang(quelle), _lang(ziel))
    except OSError as exc:
        if exc.errno == errno.EXDEV or getattr(exc, "winerror", None) == 17:
            return False
        raise
    return True


def _wegraeumen(pfad: str) -> str:
    """Entfernt Datei oder Ordner (auch schreibgeschuetzte Dateien darin). ``""`` oder der Fehlertext."""
    def _ordner(p: str) -> None:
        def _nachhelfen(tun, name, _fehler) -> None:
            os.chmod(name, 0o700)
            tun(name)
        if sys.version_info >= (3, 12):
            shutil.rmtree(p, onexc=_nachhelfen)
        else:
            shutil.rmtree(p, onerror=_nachhelfen)

    if not os.path.lexists(_lang(pfad)):
        return ""
    return quelle_loeschen.loeschen(_lang(pfad), ordner_loeschen=_ordner, datei_loeschen=file_io.datei_entfernen)


def _umbenennen_geduldig(von: str, nach: str, vorher: Callable[[], None] = lambda: None) -> None:
    """``os.rename``, bis zu :data:`GEDULD_S` Sekunden lang wiederholt. ``vorher`` laeuft vor jedem Versuch und darf abbrechen."""
    ende = time.monotonic() + GEDULD_S
    while True:
        vorher()
        try:
            os.rename(_lang(von), _lang(nach))
            return
        except PermissionError:
            # Nur Windows verweigert das Umbenennen, solange jemand liest; anderswo fehlt das Recht, und Warten hilft nicht.
            if sys.platform != "win32" or time.monotonic() >= ende:
                raise
        time.sleep(0.25)


def _speicher_verwerfen(pfad: str) -> None:
    """Sorgt dafuer, dass ``pfad`` gleich vom Datentraeger gelesen wird und nicht aus dem Arbeitsspeicher.

    Gemessen am 25.12.2026 (64 MB, NTFS): Direkt nach dem Schreiben kommt beim Zuruecklesen kein einziges Byte vom Laufwerk - ein
    Stick mit falscher Groessenangabe bestuende die Pruefung, und danach ginge das Original. Unter Windows schreibt und verwirft
    das Oeffnen ohne Zwischenspeicher den Puffer der Datei, unter Linux ``posix_fadvise``. Unter macOS schreibt schon
    :func:`_datei_kopieren` am Puffer vorbei (dort nicht gemessen). Es ist eine Verschaerfung: Scheitert es, wird trotzdem geprueft.
    """
    try:
        if sys.platform == "win32":
            kernel = ctypes.WinDLL("kernel32", use_last_error=True)
            kernel.CreateFileW.restype = ctypes.c_void_p
            kernel.CreateFileW.argtypes = [ctypes.c_wchar_p, ctypes.c_uint32, ctypes.c_uint32, ctypes.c_void_p, ctypes.c_uint32,
                                           ctypes.c_uint32, ctypes.c_void_p]
            kernel.CloseHandle.argtypes = [ctypes.c_void_p]
            # GENERIC_READ, alle Freigaben, OPEN_EXISTING, FILE_FLAG_NO_BUFFERING
            griff = kernel.CreateFileW(_lang(pfad), 0x80000000, 7, None, 3, 0x20000000, None)
            if griff in (None, ctypes.c_void_p(-1).value):
                raise ctypes.WinError(ctypes.get_last_error())
            kernel.CloseHandle(griff)
        elif hasattr(os, "posix_fadvise"):
            fd = os.open(pfad, os.O_RDONLY)
            try:
                os.fsync(fd)
                os.posix_fadvise(fd, 0, 0, os.POSIX_FADV_DONTNEED)
            finally:
                os.close(fd)
    except OSError as exc:
        log.debug("Zwischenspeicher von %s nicht verworfen: %s", pfad, exc)


def _datei_kopieren(von: str, nach: str, groesse: int, zeit: int, weiter: Callable[[int], None]) -> bytes:
    summe, gelesen = hashlib.sha256(), 0
    with open(von, "rb") as quelle, open(nach, "xb") as ziel:
        if sys.platform == "darwin":                                 # siehe _speicher_verwerfen
            import fcntl
            fcntl.fcntl(ziel.fileno(), fcntl.F_NOCACHE, 1)
        while True:
            stueck = quelle.read(BLOCK)
            if not stueck:
                break
            ziel.write(stueck)
            summe.update(stueck)
            gelesen += len(stueck)
            weiter(len(stueck))
        ziel.flush()
        if groesse >= FSYNC_AB:
            os.fsync(ziel.fileno())
    if gelesen != groesse:
        raise Fehler("geaendert")
    try:
        os.utime(nach, ns=(zeit, zeit))
    except OSError as exc:
        # FAT und exFAT kennen keine Zeiten vor 1980 - deshalb bleibt kein Spiel liegen.
        log.debug("Aenderungszeit von %s nicht gesetzt: %s", nach, exc)
    return summe.digest()


def durch_kopie(quelle: str, ziel: str, bestand: Bestand, *, abbruch: Callable[[], bool] = lambda: False,
                fortschritt: "Callable[[str, int, int, str], None] | None" = None,
                in_gebrauch: "Callable[[str], bool] | None" = None) -> Ergebnis:
    """Verschiebt auf einen anderen Datentraeger: kopieren, pruefen, benennen, Original loeschen.

    Args:
        fortschritt: ``(Abschnitt, Bytes, Dateien fertig, Name)`` - Abschnitt ist :data:`KOPIEREN`, :data:`PRUEFEN` oder
            :data:`LOESCHEN`, die Bytes gelten je Abschnitt.
        in_gebrauch: Wird vor dem Loeschen noch einmal gefragt - benutzt inzwischen eine Aufgabe das Original, bleibt es liegen.

    Raises:
        Fehler, Abgebrochen, OSError: Das Original ist unveraendert, die Kopie weggeraeumt (sonst steht ihr Pfad in ``rest`` der
            Ausnahme). Nur bei ``kopie_fertig`` bleibt sie mit Absicht: Sie ist geprueft und bekam bloss ihren Namen nicht.
    """
    kennung = uuid.uuid4().hex[:8]
    neu = os.path.join(os.path.dirname(ziel), bibliothek.ZWISCHENNAME_NEU + kennung)
    stand = {"abschnitt": KOPIEREN, "bytes": 0, "dateien": 0, "name": ""}

    def _weiter(menge: int) -> None:
        if abbruch():
            raise Abgebrochen()
        stand["bytes"] += menge
        if fortschritt is not None:
            fortschritt(stand["abschnitt"], stand["bytes"], stand["dateien"], stand["name"])

    def _bereit() -> None:
        """Unmittelbar vor dem Umbenennen der Kopie: Will der Anwender noch, ist das Original noch dasselbe, das Ziel noch frei?"""
        if messen(quelle, abbruch=abbruch) != bestand:
            raise Fehler("geaendert")
        if os.path.lexists(ziel):
            raise Fehler("ziel_gibt_es", pfad=ziel)
        if abbruch():
            raise Abgebrochen()

    summen: list[bytes] = []
    try:
        # Zwischen dem Zaehlen und hier stand die Rueckfrage beliebig lange offen: Was seitdem dazukam, stuende nicht im Bestand.
        _bereit()
        if os.path.isdir(quelle):
            os.mkdir(_lang(neu))
            for relativ in bestand.ordner:
                os.mkdir(_in(neu, relativ))
        for relativ, groesse, zeit in bestand.dateien:
            stand["name"] = relativ or os.path.basename(quelle)
            summen.append(_datei_kopieren(_in(quelle, relativ), _in(neu, relativ), groesse, zeit, _weiter))
            stand["dateien"] += 1
            _weiter(0)
        stand.update(abschnitt=PRUEFEN, bytes=0, dateien=0)
        for (relativ, _groesse, _zeit), soll in zip(bestand.dateien, summen):
            stand["name"] = relativ or os.path.basename(quelle)
            _speicher_verwerfen(_in(neu, relativ))
            summe = hashlib.sha256()
            with open(_in(neu, relativ), "rb") as datei:
                while stueck := datei.read(BLOCK):
                    summe.update(stueck)
                    _weiter(len(stueck))
            if summe.digest() != soll:
                raise Fehler("abweichung", name=stand["name"])
            stand["dateien"] += 1
            _weiter(0)
        try:
            _umbenennen_geduldig(neu, ziel, _bereit)
        except PermissionError as exc:
            raise Fehler("kopie_fertig", pfad=neu) from exc
    except BaseException as exc:
        if getattr(exc, "kennung", "") != "kopie_fertig":
            grund = _wegraeumen(neu)
            if grund:
                log.warning("Verschieben: Zwischenstand %s bleibt liegen (%s)", neu, grund)
                exc.rest = neu  # type: ignore[attr-defined]
        raise
    # Ab hier liegt die gepruefte Kopie unter ihrem Namen; ein Abbruch wirkt nicht mehr.
    if fortschritt is not None:
        fortschritt(LOESCHEN, bestand.bytes, len(bestand.dateien), "")
    if in_gebrauch is not None and in_gebrauch(quelle):
        return Ergebnis(ziel, quelle, MELDUNGEN["in_gebrauch"], "in_gebrauch")
    beiseite = os.path.join(os.path.dirname(quelle), bibliothek.ZWISCHENNAME_ALT + kennung)
    try:
        # Erst beiseite benennen: Haelt ein Programm noch eine Datei darin offen, scheitert schon das - und das Original ist ganz.
        _umbenennen_geduldig(quelle, beiseite)
    except OSError as exc:
        return Ergebnis(ziel, quelle, exc.strerror or str(exc))
    # Jetzt kommt unter dem alten Namen niemand mehr heran: der letzte Blick, ob alles darin auch in der Kopie steckt.
    try:
        gleich = messen(beiseite) == bestand
    except (Fehler, OSError) as exc:
        log.warning("Verschieben: Original %s nicht nachpruefbar (%s)", beiseite, exc)
        gleich = False
    if not gleich:
        try:
            os.rename(_lang(beiseite), _lang(quelle))
        except OSError as exc:
            log.warning("Verschieben: Original bleibt unter %s (%s)", beiseite, exc)
            return Ergebnis(ziel, beiseite, MELDUNGEN["geaendert"], "geaendert")
        return Ergebnis(ziel, quelle, MELDUNGEN["geaendert"], "geaendert")
    grund = _wegraeumen(beiseite)
    return Ergebnis(ziel, beiseite if grund else "", grund)


def beigabe_mitnehmen(quelle: str, ziel: str) -> str:
    """Das Packprofil neben dem Spiel (``<Spiel>_ampr_pack.toml``) zieht mit um. Rueckgabe: der Pfad, falls es zurueckbleibt."""
    alt, neu = quelle + bibliothek.PROFIL_ANHANG, ziel + bibliothek.PROFIL_ANHANG
    if not os.path.isfile(alt):
        return ""
    try:
        if os.path.lexists(neu):
            return alt
        if not umbenennen(alt, neu):
            try:
                shutil.copy2(alt, neu)
            except OSError:
                # Platte voll oder Laufwerk weg: Das Original bleibt, die angefangene Kopie nicht - sie galt sonst beim Packen als
                # das Profil des Spiels (Gesamtpruefung 28.12.2026).
                try:
                    file_io.datei_entfernen(neu)
                except OSError:
                    pass
                raise
            file_io.datei_entfernen(alt)
    except OSError as exc:
        log.warning("Verschieben: Packprofil %s bleibt zurueck (%s)", alt, exc)
        return alt
    return ""
