"""
PS5 Dump Validator – File I/O Utilities
Hilfsfunktionen für Dateizugriff, Grössen-Formatierung und Cache.
"""
from __future__ import annotations

import json
import os
import shutil
import stat
from pathlib import Path
from typing import Any, Callable, NamedTuple


CACHE_FILENAME = ".ps5val_cache.json"


def _weiterreichen(fehler: OSError) -> None:
    raise fehler


#: Zwei Ordner, die Windows in jede Laufwerkswurzel legt (kleingeschrieben). Der erste ist nicht lesbar, und zu einem Spiel gehoert keiner:
#: Wer bei einem unlesbaren Ordner abbricht, laesst sie in der Wurzel der Quelle aus - ein Spiel darf in der Wurzel eines Laufwerks liegen
#: (wie ``is_ignored_name`` in MkPFS).
WINDOWS_SYSTEMORDNER = ("system volume information", "$recycle.bin")


def datei_ersetzen(zwischen: str, ziel: str) -> None:
    """``os.replace`` - auch auf eine schreibgeschuetzte Zieldatei.

    Unter Windows scheitert ``os.replace`` an einem Ziel mit Schreibschutz-Attribut (``[WinError 5]``). Dumps aus Abbildern
    tragen es oft: ``robocopy /COPY:DAT`` und UFS2Tool/Dokan uebernehmen es. Der BACKPORT der ELF-Dateien war seit 24.09.2026
    (H7-5) dagegen geschuetzt; das Fake-Signieren, die ``param.json`` und der Bau eines ``.exfat`` nicht - der Bau meldete
    Erfolg, das Spiel startete nie (Gesamtpruefung 03.12.2026, stille-2/3). Das Attribut wird nur im Fehlerfall
    zurueckgesetzt, und nur an der Datei, die gleich ersetzt wird; ein fehlendes Ziel oder ein anderer Fehler bleibt ein Fehler.

    Raises:
        OSError: ``zwischen`` fehlt, oder das Ersetzen scheitert auch nach dem Zuruecksetzen; der Inhalt des Ziels bleibt dann, wie er war
            - und sein Schreibschutz auch (Pruefrunde 03.12.2026: vorher blieb das Attribut nach dem zweiten Fehlschlag entfernt).
    """
    try:
        os.replace(zwischen, ziel)
    except PermissionError:
        if not os.path.isfile(ziel):
            raise
        alt = stat.S_IMODE(os.stat(ziel).st_mode)
        os.chmod(ziel, stat.S_IWRITE | stat.S_IREAD)
        try:
            os.replace(zwischen, ziel)
        except OSError:
            try:
                os.chmod(ziel, alt)
            except OSError:
                pass
            raise


def datei_entfernen(pfad: str) -> None:
    """``os.remove`` - auch fuer eine schreibgeschuetzte Datei (Windows: sonst ``[WinError 5]``).

    Gegenstueck zu :func:`datei_ersetzen`: Ein Ordner aus einem ``.ffpkg`` trug bis zum 17.12.2026 an jeder Datei Schreibschutz; die
    Asset-Packs liessen sich darin nicht einbauen, weil schon der alte Index und die gepackten Originale nicht zu entfernen waren.

    Raises:
        OSError: ``pfad`` fehlt oder laesst sich auch ohne Schreibschutz nicht entfernen; das Attribut ist dann wieder wie vorher.
    """
    try:
        os.remove(pfad)
    except PermissionError:
        if not os.path.isfile(pfad):
            raise
        alt = stat.S_IMODE(os.stat(pfad).st_mode)
        os.chmod(pfad, stat.S_IWRITE | stat.S_IREAD)
        try:
            os.remove(pfad)
        except OSError:
            try:
                os.chmod(pfad, alt)
            except OSError:
                pass
            raise


#: Endung der eigenen Zwischendateien neben dem Ziel - so benannt, dass keine Datei des Anwenders gemeint sein kann (eine
#: ``<name>.teil`` von ihm bliebe sonst nicht heil). Endet auf ``.teil``: Der BACKPORT haelt sie nie fuer ein Programm.
ZWISCHEN_ENDUNG = ".ps5conv.teil"


def datei_einsetzen(zwischen: str, ziel: str) -> None:
    """Setzt die fertige Zwischendatei an den Platz von ``ziel`` - wie :func:`datei_ersetzen`, und auch auf ein Ziel, das ein anderes
    Programm gerade offen haelt.

    ``os.replace`` braucht unter Windows die Loeschfreigabe des anderen Programms; hineinschreiben darf man oft trotzdem, und so ging
    es bis zum 22.12.2026 auch (``copy2``/``open("w")`` direkt auf das Ziel). Diese zweite Moeglichkeit bleibt (Gegenlesen 22.12.2026).

    Raises:
        OSError: beides scheiterte; es kommt der Fehler des Ersetzens.
    """
    try:
        datei_ersetzen(zwischen, ziel)
    except PermissionError as fehler:
        if not os.path.isfile(ziel):
            raise
        try:
            shutil.copyfile(zwischen, ziel)
        except OSError:
            raise fehler from None
        shutil.copystat(zwischen, ziel)
        datei_entfernen(zwischen)


def datei_kopieren(quelle: "str | os.PathLike[str]", ziel: "str | os.PathLike[str]") -> None:
    """``shutil.copy2`` - ganz oder gar nicht, und auch auf eine schreibgeschuetzte Zieldatei.

    Die Kopie entsteht neben dem Ziel (:data:`ZWISCHEN_ENDUNG`) und nimmt seinen Platz erst ein, wenn sie vollstaendig ist
    (:func:`datei_einsetzen`). ``shutil.copy2`` direkt auf das Ziel scheitert unter Windows an einer Datei mit
    Schreibschutz-Attribut, und die Kopie einer solchen Datei traegt das Attribut weiter: Der Einbau von DLC EMU brach an einer
    ``fakelib/*.sprx`` aus einem kopierten Dump mitten zwischen den drei Bibliotheken ab, der Backport-Ordner beim zweiten Lauf
    an seiner eigenen Kopie (Gesamtpruefung 22.12.2026, gemessen: ``PermissionError``). Zeitstempel und Attribute kommen wie bei
    ``copy2`` von der Quelle.

    Raises:
        OSError: Lesen, Schreiben oder Ersetzen scheiterte. Das Ziel ist dann, wie es war - Inhalt und Schreibschutz -, und die
            Zwischendatei ist entfernt.
    """
    quelle, ziel = os.fspath(quelle), os.fspath(ziel)
    zwischen = ziel + ZWISCHEN_ENDUNG
    try:
        if os.path.lexists(zwischen):
            datei_entfernen(zwischen)               # Rest eines abgebrochenen Laufs - er kann selbst Schreibschutz tragen
        shutil.copy2(quelle, zwischen)
        datei_einsetzen(zwischen, ziel)
    except BaseException:
        try:
            if os.path.lexists(zwischen):
                datei_entfernen(zwischen)
        except OSError:
            pass
        raise


class KopieAbgebrochen(Exception):
    """:func:`datei_kopieren_abbrechbar`: Der Aufrufer hat waehrend der Kopie abgebrochen; die Zieldatei gibt es nicht."""


#: Blockgroesse von :func:`datei_kopieren_abbrechbar`. 16 MiB: Ein Abbruch wirkt nach hoechstens einem Block, und die Zahl der
#: Meldungen bleibt klein (wie ``_KOPIE_BLOCK`` im Hauptmodul).
KOPIE_BLOCK = 16 * 1024 * 1024


def datei_kopieren_abbrechbar(quelle: "str | os.PathLike[str]", ziel: "str | os.PathLike[str]", *,
                              abbruch: Callable[[], bool],
                              fortschritt: "Callable[[int, int], None] | None" = None) -> None:
    """Kopiert ``quelle`` in Bloecken nach ``ziel`` - mit Abbruch und Meldung zwischen den Bloecken.

    Fuer grosse Dateien: ``shutil.copy2`` kopiert am Stueck, ein fertiges Paket von vielen GB also Minuten lang, in denen
    "Abbrechen" nicht wirkte und die Anzeige stand (Gesamtpruefung 28.12.2026). Zeitstempel kommen wie bei ``copy2`` von der Quelle.

    Args:
        abbruch: wird vor jedem Block gefragt; ``True`` beendet die Kopie.
        fortschritt: ``(kopierte_bytes, gesamt_bytes)`` nach jedem Block.

    Raises:
        KopieAbgebrochen: ``abbruch()`` war wahr. Die angefangene Zieldatei ist entfernt.
        OSError: Lesen oder Schreiben scheiterte; auch dann bleibt keine halbe Zieldatei.
    """
    quelle, ziel = os.fspath(quelle), os.fspath(ziel)
    gesamt, kopiert = os.path.getsize(quelle), 0
    angelegt = fertig = False
    try:
        with open(quelle, "rb") as ein, open(ziel, "wb") as aus:
            angelegt = True
            puffer = bytearray(max(1, min(KOPIE_BLOCK, gesamt)))
            sicht = memoryview(puffer)
            while True:
                if abbruch():
                    raise KopieAbgebrochen()
                anzahl = ein.readinto(puffer)
                if not anzahl:
                    break
                aus.write(sicht[:anzahl])
                kopiert += anzahl
                if fortschritt is not None:
                    fortschritt(kopiert, gesamt)
        fertig = True
    finally:
        if angelegt and not fertig:     # nur die eigene halbe Datei - nie eine vorhandene, die sich nicht oeffnen liess
            try:
                os.remove(ziel)
            except OSError:
                pass
    try:
        shutil.copystat(quelle, ziel)
    except OSError:
        pass                    # etwa exFAT ohne Rechteverwaltung: Die Daten sind trotzdem vollstaendig


def schreibschutz_aufheben(ordner: str) -> int:
    """Nimmt allen Dateien unter ``ordner`` das Windows-Attribut "schreibgeschuetzt"; Rueckgabe = Anzahl geaenderter Dateien.

    Fuer Schritte, in denen ein fremdes Werkzeug selbst loescht. Unter Linux/macOS haengt das Loeschen nicht an der Datei - dort
    bleibt alles, wie es ist. Verweisen wird nicht gefolgt; eine Datei, die sich nicht aendern laesst, bleibt stehen (der Schritt
    danach nennt sie dann).

    Ohne Anzeige: ``os.scandir`` bringt das Attribut unter Windows gleich mit - gemessen 38 ms je 30.000 Dateien (``os.walk`` mit
    ``lstat`` je Datei: 1.730 ms).
    """
    if os.name != "nt":
        return 0
    anzahl, offen = 0, [ordner]
    while offen:
        try:
            with os.scandir(offen.pop()) as lauf:
                eintraege = list(lauf)
        except OSError:
            continue
        for eintrag in eintraege:
            try:
                if eintrag.is_dir(follow_symlinks=False):
                    pruefen = getattr(eintrag, "is_junction", None)         # erst ab Python 3.12
                    if pruefen is None or not pruefen():
                        offen.append(eintrag.path)
                elif eintrag.is_file(follow_symlinks=False) and not eintrag.stat(follow_symlinks=False).st_mode & stat.S_IWRITE:
                    os.chmod(eintrag.path, stat.S_IWRITE | stat.S_IREAD)
                    anzahl += 1
            except OSError:
                continue                # nur diese eine Datei bleibt, wie sie ist
    return anzahl


def get_all_files(root: str | Path) -> list[Path]:
    """Alle Dateien in einem Verzeichnis rekursiv auflisten.

    Raises:
        OSError: Ein Ordner darin ist nicht lesbar. ``os.walk`` uebergeht
            solche Ordner sonst still - bis zum 24.09.2026 pruefte die
            Dump-Pruefung dann nur einen Teil, und das Ergebnis konnte
            trotzdem "bestanden" lauten (Durchsicht, U4-2). Der Aufrufer
            faengt den Fehler ab: "Verzeichnis nicht lesbar".
    """
    root = Path(root)
    files: list[Path] = []
    for dirpath, _, filenames in os.walk(root, onerror=_weiterreichen):
        for fn in filenames:
            files.append(Path(dirpath) / fn)
    return sorted(files)


class Groesse(NamedTuple):
    """Ergebnis von :func:`groesse_summieren`."""

    summe: int            #: Bytes aller gezaehlten Dateien
    dateien: int          #: Zahl der gezaehlten Dateien
    fehler: int           #: Eintraege und Ordner, die nicht lesbar waren (nicht in ``summe``)
    abgebrochen: bool     #: ``abbruch`` lieferte ``True`` - ``summe`` ist, was bis dahin gezaehlt war
    verknuepfungen: int = 0                   #: gefundene Verknuepfungen (Symlinks), NTFS-Verbindungen (Junctions) und andere Reparsepunkte
    beispiele: "tuple[str, ...]" = ()         #: die ersten davon (:data:`VERKNUEPFUNG_BEISPIELE`), Pfad unter dem Ordner mit ``/``


#: So viele Verknuepfungen nennt :class:`Groesse` mit Namen; gezaehlt werden alle.
VERKNUEPFUNG_BEISPIELE = 3

#: Das Windows-Merkmal "Reparsepunkt" (``st_file_attributes``): Verknuepfung, Junction, aber auch OneDrive-Platzhalter und Dateien der
#: Datendeduplizierung. Dump Forge lehnt jeden Reparsepunkt im Spielordner ab (``scan.rs``: ``is_symlink() || is_reparse_point``).
#: Gemessen 19.11.2026 an der echten Befehlszeile: Ein mit ``ln -s`` aus WSL auf NTFS angelegter Symlink (Tag ``LX_SYMLINK``) ist fuer ``is_symlink()``
#: und ``is_junction()`` keiner, traegt aber dieses Merkmal - Forge lehnt ihn ab ("symlink (not followed)"), die Zaehlung vermerkt ihn (im Ordnerbaum
#: des Projekts sind es fuenf, ``.venv-linux``). Eine mit ``compact /exe`` komprimierte Datei traegt das Merkmal nicht; Forge wandelt sie um.
REPARSEPUNKT = stat.FILE_ATTRIBUTE_REPARSE_POINT


def _ist_reparsepunkt(eintrag: "os.DirEntry[str]") -> bool:
    """Trägt der Eintrag selbst (nicht sein Ziel) das Merkmal Reparsepunkt? Nur unter Windows gibt es ``st_file_attributes``.

    ``DirEntry.stat(follow_symlinks=False)`` kommt unter Windows aus den Verzeichnisdaten, ohne weiteren Aufruf je Eintrag.
    """
    try:
        return bool(getattr(eintrag.stat(follow_symlinks=False), "st_file_attributes", 0) & REPARSEPUNKT)
    except OSError:
        return False


def groesse_summieren(ordner: str | Path, *, beobachter: Callable[[int, int], None] | None = None,
                      abbruch: Callable[[], bool] | None = None, verbindungen_folgen: bool = False,
                      genau: bool = False) -> Groesse:
    """Die Summe der Dateigroessen unter ``ordner`` - mit ``os.scandir`` statt ``os.walk`` und ``getsize`` je Datei.

    ``DirEntry.stat()`` liefert die Groesse unter Windows aus den Verzeichnisdaten, ohne einen weiteren Aufruf je Datei; die
    fruehere Zaehlung (``os.walk`` und ``os.path.getsize`` fuer jede Datei) brauchte fuer Ghost of Yotei (84.218 Dateien,
    150,75 GB) 348 s, ``scandir`` zaehlt dieselben Dateien und Bytes in rund 14 s (gemessen 19.11.2026). Am 12.09.2026 stand an
    einer USB-exFAT-Platte mit 17.000 Dateien einmal eine halbe Stunde.

    Args:
        beobachter: bekommt nach jeder gezaehlten Datei ``(summe, dateien)`` - der Aufrufer drosselt selbst.
        abbruch: wird je Verzeichnis gefragt; ``True`` beendet das Zaehlen sofort (``abgebrochen``).
        verbindungen_folgen: ``True`` folgt NTFS-Verbindungen (Junctions) wie ``os.walk`` es tat, ``False`` zaehlt sie nicht.
            Verknuepfungen (Symlinks) auf Ordner werden nie verfolgt. Beide stehen in ``Groesse.verknuepfungen`` (mit den ersten
            Namen in ``beispiele``), auch wenn ihnen gefolgt wird, dazu jeder andere Reparsepunkt unter Windows (OneDrive-Platzhalter,
            Datendeduplizierung): Dump Forge lehnt einen Ordner mit einem davon ab ("symlink (not followed)", gemessen 19.11.2026), und
            Seite 7 sagt das, bevor der Anwender STARTEN waehlt. Eine Verknuepfung auf eine Datei wird wie bisher mit der Groesse ihres
            Ziels gezaehlt und ebenfalls vermerkt; ein Reparsepunkt, der keine Verknuepfung ist, zaehlt mit seiner Groesse und wird vermerkt.
        genau: ``True`` fragt die Groesse je Datei mit ``os.stat`` ab (ein Aufruf je Datei, wie frueher). ``DirEntry.stat()`` gibt
            unter Windows die Groesse aus dem Verzeichniseintrag, und der bleibt bei einer Datei, die gerade geschrieben wird, auf dem
            alten Stand (gemessen 19.11.2026: 0 Bytes bei einem offenen Schreiber, ``os.stat`` 4 bis 400 MB). Wer ein Ziel waehrend
            des Kopierens abfragt (Fortschritt), braucht ``genau``; fuer einen ruhenden Ordner (Quelle) genuegt die schnelle Zaehlung.

    Fehler werden nicht geworfen, sondern gezaehlt (``fehler``): Der Aufrufer entscheidet, ob eine Teilsumme taugt. Ein Eintrag, der
    zwischen Auflisten und Abfragen verschwindet (``FileNotFoundError``: geloescht, oder ein Symlink ohne Ziel), ist kein Fehler -
    ``os.walk`` und ``getsize`` liessen ihn ebenfalls aus. Der Wurzelordner selbst muss da sein. Eine Ausnahme aus ``beobachter`` oder
    ``abbruch`` geht unveraendert an den Aufrufer (sie zaehlt nicht als Verzeichnisfehler).
    """
    summe = dateien = fehler = verknuepft = 0
    beispiele: list[str] = []
    wurzel = str(ordner)
    stapel = [wurzel]

    def vermerken(pfad_der_verknuepfung: str) -> None:
        nonlocal verknuepft
        verknuepft += 1
        if len(beispiele) < VERKNUEPFUNG_BEISPIELE:
            beispiele.append(os.path.relpath(pfad_der_verknuepfung, wurzel).replace(os.sep, "/"))

    def ergebnis(abgebrochen: bool) -> Groesse:
        return Groesse(summe, dateien, fehler, abgebrochen, verknuepft, tuple(beispiele))

    while stapel:
        if abbruch is not None and abbruch():
            return ergebnis(True)
        pfad = stapel.pop()
        try:
            verzeichnis = os.scandir(pfad)
        except FileNotFoundError:
            if pfad == wurzel:
                fehler += 1                                # die Wurzel fehlt: das ist ein Fehler (nichts zu zaehlen waere eine falsche 0)
            continue
        except OSError:
            fehler += 1
            continue
        # Nur das Lesen des Verzeichnisses und die Abfrage eines Eintrags stehen unter ``except OSError``: ``beobachter`` und ``abbruch``
        # sind Rueckrufe des Aufrufers - ein ``OSError`` aus ihnen ist kein Verzeichnisfehler und darf nicht als einer gezaehlt werden
        # (er liess sonst den Rest des Ordners still aus; Gegenlese 19.11.2026).
        with verzeichnis as eintraege:
            while True:
                try:
                    eintrag = next(eintraege)
                except StopIteration:
                    break
                except FileNotFoundError:
                    if pfad == wurzel:
                        fehler += 1
                    break
                except OSError:
                    fehler += 1                            # das Verzeichnis liess sich nicht zu Ende lesen: der Rest fehlt
                    break
                try:
                    if eintrag.is_dir(follow_symlinks=False):
                        pruefen = getattr(eintrag, "is_junction", None)   # DirEntry.is_junction gibt es ab Python 3.12
                        ist_verbindung = pruefen is not None and pruefen()
                        if ist_verbindung or _ist_reparsepunkt(eintrag):
                            vermerken(eintrag.path)
                        if verbindungen_folgen or not ist_verbindung:
                            stapel.append(eintrag.path)    # ein anderer Reparsepunkt (OneDrive-Ordner) wird wie bisher gelesen
                        continue
                    if eintrag.is_symlink():
                        vermerken(eintrag.path)
                        if eintrag.is_dir():
                            continue                       # eine Verknuepfung auf einen Ordner: wie ``os.walk``, nicht gezaehlt
                    elif _ist_reparsepunkt(eintrag):
                        vermerken(eintrag.path)            # z. B. ein OneDrive-Platzhalter: zaehlt mit, wird aber vermerkt
                    summe += (os.stat(eintrag.path) if genau else eintrag.stat()).st_size
                except FileNotFoundError:
                    continue                               # verschwunden oder Symlink ohne Ziel: nichts zu zaehlen, kein Fehler
                except OSError:
                    fehler += 1
                    continue
                dateien += 1
                if beobachter is not None:
                    beobachter(summe, dateien)
                if abbruch is not None and dateien % 512 == 0 and abbruch():
                    return ergebnis(True)                  # auch in einem Ordner mit zehntausenden Dateien
    return ergebnis(False)


class Endgroesse:
    """Ist die Groesse einer Zieldatei, die gerade geschrieben wird, schon ihre Endgroesse?

    Manche Schreiber legen die Datei gleich in voller Groesse an, bei anderen waechst sie mit. Nur im ersten Fall taugt die Groesse als
    Nenner der Anzeige. Eine Datei, die sich nie veraendert hat und ``ruhe`` Sekunden lang gleich gross ist, gilt als vorab angelegt; ist
    sie so gross wie die Quelle, gilt ihre Groesse in jedem Fall.
    """

    def __init__(self, quellgroesse: int, ruhe: float = 2.0) -> None:
        self._quelle = max(1, int(quellgroesse))
        self._ruhe = ruhe
        self._letzte = 0
        self._seit = 0.0
        self._waechst = False

    def melden(self, groesse: int, jetzt: float) -> int:
        """Nimmt die gemessene Groesse entgegen; gibt die Endgroesse zurueck oder 0, solange sie nicht bekannt ist."""
        groesse = int(groesse)
        if groesse <= 0:
            return 0
        if groesse != self._letzte:
            self._waechst = self._letzte > 0
            self._letzte, self._seit = groesse, jetzt
        if groesse >= self._quelle or (not self._waechst and jetzt - self._seit >= self._ruhe):
            return groesse
        return 0


def fmt_bytes(n: int) -> str:
    """Bytes in lesbare Grösse umwandeln."""
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if n < 1024:
            return f"{n:.1f} {unit}"
        n /= 1024
    return f"{n:.1f} PB"


def load_cache(cache_path: str | Path) -> dict[str, Any]:
    """Hash-Cache aus JSON-Datei laden."""
    try:
        with open(cache_path, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except (FileNotFoundError, json.JSONDecodeError):
        return {}


def save_cache(cache_path: str | Path, data: dict[str, Any]) -> None:
    """Hash-Cache in JSON-Datei speichern."""
    try:
        with open(cache_path, "w", encoding="utf-8") as fh:
            json.dump(data, fh, indent=2, ensure_ascii=False)
    except OSError:
        pass


def get_cache_path(root: str | Path) -> Path:
    """Cache-Pfad für ein Verzeichnis oder eine Datei bestimmen."""
    root = Path(root)
    if root.is_dir():
        return root / CACHE_FILENAME
    return root.parent / CACHE_FILENAME


def write_json_report(output_path: str | Path, data: dict[str, Any]) -> None:
    """JSON-Bericht in Datei schreiben."""
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)
    with open(output_path, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, ensure_ascii=False)
