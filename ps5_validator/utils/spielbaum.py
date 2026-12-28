# -*- coding: utf-8 -*-
"""Lesebaum: die Dateien eines Spiels als Liste mit Lesefunktion - ohne sie vorher irgendwohin zu entpacken.

Erste Etappe von "Strom ohne Zwischenordner" (Stufe 3 nach dem Vorbild von Dump Forge, 13.11.2026). Bis dahin entpackt jeder
Weg, der eine ``.exfat`` umbaut, das ganze Spiel in einen Ordner auf dem Ziellaufwerk (151 GB geschrieben, 4-faches Lesen) und
baut daraus das Ergebnis. Ein Lesebaum kennt nur, **was** im Spiel liegt (Pfad, Groesse) und **wie** man es liest; wer ihn
benutzt, braucht keinen Ordner mehr.

Fuenf Arten:

* :class:`Ufs2Baum` - ein ``.ffpkg`` (UFS2), gelesen mit dem eigenen Leser: kein UFS2Tool, kein Dokan, keine Administratorrechte.
* :class:`PfsBaum` - ein ``.ffpfs``/``.ffpfsc`` (flach oder mit innerem exFAT/PFS), die PFSC-Bloecke werden erst beim Lesen entpackt.
* :class:`OrdnerBaum` - ein Ordner auf der Platte (wie bisher).
* :class:`ExfatBaum` - eine ``.exfat``-Datei, gelesen mit dem eingebetteten Leser von MkPFS. Jeder Faden bekommt seinen eigenen
  Dateigriff und Leser (der Leser merkt sich nur eine Stelle in der Datei und darf nicht von zwei Faeden zugleich benutzt werden).
* :class:`UeberlagerBaum` - ein Baum, dessen Dateien durch die eines zweiten ersetzt, ergaenzt oder entfernt sind. So bleiben die
  wenigen Dateien, die der Einbau veraendert (Backport, Fake-Signatur, DLC EMU, AMPR-Bibliothek), in einem kleinen Ordner, und
  der Rest kommt weiter aus der Quelle.

Alle drei liefern ``dateien()`` als Liste von :class:`BaumDatei` in fester Reihenfolge (nach Pfad) und ``stempel()``, womit sich
vor dem Ersetzen der Quelle pruefen laesst, ob sie waehrenddessen geaendert wurde (SourceStamp bei Forge).
"""
from __future__ import annotations

import os
import struct
import threading
from dataclasses import dataclass
from typing import Any, Callable, Iterable, Iterator

from ps5_validator.utils import konsole_ftp

#: Wie gross ein Stueck ist, das ``lesen`` in einem Zug liefert (hoechstens).
LESE_STUECK = 4 * 1024 * 1024


#: Kennung -> deutscher Satz fuer ``str(exc)`` (Protokolldatei). Die Oberflaeche bildet den Satz ueber ``konsole_ftp.fehler_text`` aus
#: ``ftp.fehler.<kennung>`` (bis 28.12.2026 stand er in jeder Sprache deutsch im Protokoll). ``{grund}`` ist der rohe Text des Lesers.
#: ``baum_zip_*`` und ``baum_kein_archiv`` wirft :mod:`archiv_baum`.
SAETZE = {
    "baum_gewachsen": "{datei} ist waehrend des Lesens gewachsen",
    "baum_kuerzer": "{datei} ist kuerzer als gemeldet ({ist} von {soll} Bytes)",
    "baum_kein_ordner": "kein Ordner: {pfad}",
    "baum_ordner_unlesbar": "Ordner nicht lesbar: {grund}",
    "baum_keine_datei": "keine Datei: {pfad}",
    "baum_datei": "{datei}: {grund}",
    "baum_exfat": "exFAT-Abbild nicht lesbar: {grund}",
    "baum_ufs2": "UFS2-Abbild nicht lesbar: {grund}",
    "baum_abbild": "Abbild nicht lesbar: {grund}",
    "baum_unbekannt": "weder exFAT noch PFS (Kennung {magic})",
    "baum_pfs_block": "PFS mit unbrauchbarer Blockgroesse {n}",
    "baum_pfs_wurzel": "PFS ohne Wurzelverzeichnis",
    "baum_pfs_fehlerhaft": "PFS-Baum fehlerhaft: {grund}",
    "baum_pfs_inhalt": "kein PFS mit genau einem inneren Abbild: {pfad}",
    "baum_verschachtelt": "mehr als {n} verschachtelte Abbilder",
    "baum_speicher": "nicht genug Arbeitsspeicher, oder ein beschaedigter Blockversatz verlangt unplausibel viel davon",
    "baum_kein_archiv": "kein Archiv: {pfad}",
    "baum_zip_pfad": "Unzulaessiger Pfad im Archiv: {pfad}",
    "baum_zip_unlesbar": "Kein lesbares ZIP-Archiv: {grund}",
    "baum_zip_aes": "Das Archiv ist AES-verschluesselt; das kann der Lesebaum nicht (7-Zip entpackt es)",
    "baum_zip_kein_spiel": "Im Archiv liegt kein Spiel (sce_sys/param.json fehlt)",
    "baum_zip_verfahren": "Packverfahren {nummer} im Archiv wird nicht unterstuetzt: {datei}",
    "baum_zip_doppelt": "Der Pfad steht zweimal im Archiv: {pfad}",
    "baum_zip_beschaedigt": "{datei} ist im Archiv beschaedigt: {grund}",
    "baum_zip_datei": "{datei} laesst sich im Archiv nicht lesen: {grund}",
}


class BaumFehler(RuntimeError):
    """Ein Lesebaum laesst sich nicht aufbauen oder eine Datei darin nicht lesen (``art``/``werte`` wie bei ``konsole_ftp.FtpFehler``)."""

    #: ``konsole_ftp.fehler_text`` uebersetzt Fehler dieser Klasse ueber ``ftp.fehler.<art>``.
    KENNUNG_UEBERSETZBAR = True

    def __init__(self, text: str = "", *, art: str = "", werte: "dict | None" = None) -> None:
        super().__init__(text)
        self.art = art
        self.werte = dict(werte or {})

    @classmethod
    def aus(cls, art: str, **werte: object) -> "BaumFehler":
        """Der Fehler der Art ``art`` mit dem deutschen Satz aus :data:`SAETZE` als Text."""
        return cls(SAETZE[art].format(**werte), art=art, werte=werte)


def _fehlertext(fehler: BaseException) -> str:
    """Der Text zu einem Lesefehler; ein ``MemoryError`` hat keinen eigenen.

    Ein beschaedigter PFSC-Blockversatz wird vom MkPFS-Leser als Lesegroesse benutzt und endet als ``MemoryError`` (Gesamtpruefung
    03.12.2026, F-2). Der Text nennt beide moeglichen Gruende, statt "Arbeitsspeicher erschoepft" allein zu behaupten.
    """
    if isinstance(fehler, MemoryError):
        satz = BaumFehler.aus("baum_speicher")
        return konsole_ftp.Meldung(str(satz), satz)         # im Platzhalter ``{grund}`` ebenfalls uebersetzbar
    return str(fehler)


def _exfat_dateien_und_ordner(eintraege: Any) -> "tuple[list[Any], list[str]]":
    """Teilt den Baum des exFAT-Lesers (``root_entries``) in die Datei-Eintraege und die Pfade aller Verzeichnisse."""
    dateien: list[Any] = []
    ordner: list[str] = []

    def gehen(knoten: Any) -> None:
        for k in knoten:
            if k.is_dir:
                ordner.append(k.rel_path)
                gehen(k.children)
            else:
                dateien.append(k)

    gehen(eintraege)
    return dateien, ordner


def _ordner_ohne_ignorierte(ordner: "Iterable[str]", ignoriert: "Callable[[str], bool] | None") -> list[str]:
    """Sortierte Verzeichnispfade ohne die, in deren Pfad ein ignorierter Name vorkommt (Betriebssystem-Dateien)."""
    if ignoriert is None:
        return sorted(ordner)
    return sorted(o for o in ordner if not any(ignoriert(t) for t in o.split("/")))


@dataclass(frozen=True)
class BaumDatei:
    """Eine Datei im Spiel: Pfad (mit ``/``, ohne fuehrenden Schraegstrich), Groesse und wie man sie liest."""

    rel: str
    groesse: int
    _leser: Callable[[int], Iterator[bytes]]
    #: Aenderungszeit in Sekunden seit 1970, wenn die Quelle eine nennt (bisher nur UFS2); sonst 0.
    mtime: int = 0

    def lesen(self, stueck: int = LESE_STUECK) -> Iterator[bytes]:
        """Die Bytes der Datei in Stuecken zu hoechstens ``stueck`` Bytes. Ihre Summe ist genau ``groesse``."""
        gelesen = 0
        for daten in self._leser(max(1, int(stueck))):
            gelesen += len(daten)
            if gelesen > self.groesse:
                raise BaumFehler.aus("baum_gewachsen", datei=self.rel)
            yield daten
        if gelesen < self.groesse:
            raise BaumFehler.aus("baum_kuerzer", datei=self.rel, ist=gelesen, soll=self.groesse)


class _Baum:
    """Gemeinsames: ``dateien``, ``suchen``, Schliessen."""

    def dateien(self) -> list[BaumDatei]:
        raise NotImplementedError

    def stempel(self) -> tuple:
        raise NotImplementedError

    def suchen(self) -> dict[str, BaumDatei]:
        """Alle Dateien nach Pfad."""
        return {d.rel: d for d in self.dateien()}

    def ordner(self) -> list[str]:
        """Die Verzeichnisse des Spiels (Pfad mit ``/``, ohne Wurzel), **auch leere** - ein Ordner ohne Datei darin steht nur hier.

        Ein Abbild, das aus der Dateiliste allein gebaut wird, kennt leere Verzeichnisse nicht; der Ordnerweg kannte sie
        (``exfat_writer._scan_tree``), ebenso das Entpacken eines Abbilds. Verzeichnisse mit Dateien darin duerfen fehlen.
        """
        return []

    def schliessen(self) -> None:
        """Gibt Dateigriffe frei. Mehrfaches Rufen schadet nicht."""

    def __enter__(self) -> "_Baum":
        return self

    def __exit__(self, *_a: Any) -> None:
        self.schliessen()


class OrdnerBaum(_Baum):
    """Die regulaeren Dateien eines Ordners. Verweise (Symlinks) und Sonderdateien zaehlen nicht, werden aber gemerkt."""

    def __init__(self, wurzel: str, ignoriert: "Callable[[str], bool] | None" = None) -> None:
        self.wurzel = os.path.abspath(wurzel)
        if not os.path.isdir(self.wurzel):
            raise BaumFehler.aus("baum_kein_ordner", pfad=self.wurzel)
        self._ignoriert = ignoriert
        self.uebersprungen: list[str] = []
        self._dateien: "list[BaumDatei] | None" = None
        self._ordner: list[str] = []
        self._stempel_oeffnen: "tuple | None" = None

    def _leser_fuer(self, voll: str) -> Callable[[int], Iterator[bytes]]:
        def lesen(stueck: int) -> Iterator[bytes]:
            with open(voll, "rb") as fh:
                while True:
                    daten = fh.read(stueck)
                    if not daten:
                        return
                    yield daten
        return lesen

    def dateien(self) -> list[BaumDatei]:
        if self._dateien is not None:
            return self._dateien

        def _fehler(exc: OSError) -> None:
            # ``os.walk`` ueberging bis hier jeden Ordner, den es nicht auflisten konnte (Zugriff verweigert, zu langer Pfad):
            # Die Dateien darin fehlten im Abbild, und die Rueckleseprobe verglich gegen dieselbe Liste. Jetzt ist es ein Fehler.
            raise BaumFehler.aus("baum_ordner_unlesbar", grund=exc)

        gefunden: list[BaumDatei] = []
        ordner_liste: list[str] = []
        self.uebersprungen = []
        for ordner, unter, namen in os.walk(self.wurzel, onerror=_fehler):
            unter.sort()
            for name in list(unter):
                voll = os.path.join(ordner, name)
                rel = os.path.relpath(voll, self.wurzel).replace(os.sep, "/")
                if self._ignoriert is not None and any(self._ignoriert(t) for t in rel.split("/")):
                    unter.remove(name)                       # ein ignorierter Ordner wird nicht betreten
                    continue
                if os.path.islink(voll):
                    unter.remove(name)                       # ein Verweis auf einen Ordner: nicht betreten, aber nicht verschweigen
                    self.uebersprungen.append(rel)
                    continue
                ordner_liste.append(rel)
            for name in sorted(namen):
                voll = os.path.join(ordner, name)
                rel = os.path.relpath(voll, self.wurzel).replace(os.sep, "/")
                if self._ignoriert is not None and any(self._ignoriert(t) for t in rel.split("/")):
                    continue
                if os.path.islink(voll) or not os.path.isfile(voll):
                    self.uebersprungen.append(rel)
                    continue
                gefunden.append(BaumDatei(rel, os.path.getsize(voll), self._leser_fuer(voll)))
        gefunden.sort(key=lambda d: d.rel)
        ordner_liste.sort()
        self._ordner = ordner_liste
        self._dateien = gefunden
        # Der Stand beim Oeffnen (= beim ersten Auflisten), gegen den :meth:`unveraendert` spaeter vergleicht.
        self._stempel_oeffnen = self.stempel()
        return gefunden

    def ordner(self) -> list[str]:
        self.dateien()
        return list(self._ordner)

    def stempel(self) -> tuple:
        """Pfad, Groesse und Aenderungszeit jeder Datei und die Verzeichnisse - ein Spiel mit 84.000 Dateien braucht dafuer Sekunden."""
        zeilen = []
        for d in self.dateien():
            try:
                st = os.stat(os.path.join(self.wurzel, *d.rel.split("/")))
            except OSError:
                zeilen.append((d.rel, -1, -1))
                continue
            zeilen.append((d.rel, st.st_size, st.st_mtime_ns))
        return ("ordner", self.wurzel, tuple(zeilen), tuple(self._ordner))

    def unveraendert(self) -> bool:
        """Ob die Dateien noch so sind wie beim ersten Auflisten (Pfad, Groesse, Aenderungszeit); neue oder fehlende Dateien zaehlen mit."""
        if self._stempel_oeffnen is None:
            return True
        # Neu auflisten: eine Datei, die dazugekommen ist, steht nicht in der gemerkten Liste.
        try:
            jetzt = OrdnerBaum(self.wurzel, ignoriert=self._ignoriert)
            jetzt.dateien()                       # merkt den Stand dieses Augenblicks in ``_stempel_oeffnen``
            return jetzt._stempel_oeffnen == self._stempel_oeffnen
        except (OSError, BaumFehler):
            return False


class ExfatBaum(_Baum):
    """Die Dateien in einer ``.exfat``-Datei, gelesen ohne Einhaengen und ohne Entpacken.

    ``mkpfs_ordner`` ist der Ordner, der das Paket ``mkpfs`` enthaelt (Hauptmodul: ``_extract_embedded_mkpfs()``); ohne Angabe
    muss ``mkpfs`` schon importierbar sein.
    """

    #: Was ein beschaedigtes Abbild ausser ``ExfatError`` aus dem Leser holen kann: ``RecursionError`` bei Ordnern ab etwa 520 Ebenen Tiefe (das
    #: vendorte ``_walk_directory`` und ``_exfat_dateien_und_ordner`` sind rekursiv; Pruefrunde 03.12.2026, Runde 4, F4), dazu dieselben Arten wie bei ``PfsBaum``.
    _FEHLER_ARTEN = (RecursionError, MemoryError, OverflowError, IndexError, struct.error)

    def __init__(self, pfad: str, mkpfs_ordner: str = "", ignoriert: "Callable[[str], bool] | None" = None) -> None:
        self.pfad = os.path.abspath(pfad)
        if not os.path.isfile(self.pfad):
            raise BaumFehler.aus("baum_keine_datei", pfad=self.pfad)
        if mkpfs_ordner:
            import sys
            if mkpfs_ordner not in sys.path:
                sys.path.insert(0, mkpfs_ordner)
        try:
            from mkpfs.exfat import ExfatError, ExfatReader     # noqa: PLC0415  # pyright: ignore[reportMissingImports]
        except ImportError as exc:                                 # pragma: no cover - ohne MkPFS gibt es das Programm nicht
            raise BaumFehler("MkPFS nicht gefunden: %s" % exc) from exc
        self._ExfatReader = ExfatReader
        self._ExfatError = ExfatError
        self._ignoriert = ignoriert
        self._lokal = threading.local()
        self._griffe: list[Any] = []
        self._sperre = threading.Lock()
        self._stempel = self._datei_stempel()
        self._dateien: "list[BaumDatei] | None" = None
        self._ordner: list[str] = []
        self._geschlossen = False

    def _datei_stempel(self) -> tuple:
        st = os.stat(self.pfad)
        return ("exfat", self.pfad, st.st_size, st.st_mtime_ns)

    def _leser(self) -> Any:
        """Der Leser dieses Fadens; der erste Aufruf je Faden oeffnet Datei und liest die FAT."""
        leser = getattr(self._lokal, "leser", None)
        if leser is None:
            if self._geschlossen:
                raise BaumFehler("Lesebaum ist geschlossen")
            fh = open(self.pfad, "rb")
            try:
                leser = self._ExfatReader(fh)
            except Exception:
                fh.close()
                raise
            with self._sperre:
                self._griffe.append(fh)
            self._lokal.leser = leser
        return leser

    def dateien(self) -> list[BaumDatei]:
        if self._dateien is not None:
            return self._dateien
        try:
            eintraege, ordner = _exfat_dateien_und_ordner(self._leser().root_entries())
        except (self._ExfatError, *self._FEHLER_ARTEN) as exc:
            raise BaumFehler.aus("baum_exfat", grund=_fehlertext(exc)) from exc
        gefunden: list[BaumDatei] = []
        for eintrag in eintraege:
            rel = eintrag.rel_path
            if self._ignoriert is not None and any(self._ignoriert(t) for t in rel.split("/")):
                continue
            gefunden.append(BaumDatei(rel, int(eintrag.length), self._leser_fuer(eintrag)))
        gefunden.sort(key=lambda d: d.rel)
        self._ordner = _ordner_ohne_ignorierte(ordner, self._ignoriert)
        self._dateien = gefunden
        return gefunden

    def ordner(self) -> list[str]:
        self.dateien()
        return list(self._ordner)

    def _leser_fuer(self, eintrag: Any) -> Callable[[int], Iterator[bytes]]:
        def lesen(stueck: int) -> Iterator[bytes]:
            try:
                yield from self._leser().read_file(eintrag, chunk_size=stueck)
            except (self._ExfatError, ValueError, *self._FEHLER_ARTEN) as exc:        # ValueError: der Griff wurde (Abbruch) schon geschlossen
                raise BaumFehler.aus("baum_datei", datei=eintrag.rel_path, grund=_fehlertext(exc)) from exc
        return lesen

    def stempel(self) -> tuple:
        """Stand der Abbilddatei **jetzt** (Groesse und Zeit); mit dem beim Oeffnen gemerkten zu vergleichen: :meth:`unveraendert`."""
        return self._datei_stempel()

    def unveraendert(self) -> bool:
        """Ob die Abbilddatei noch so ist wie beim Oeffnen des Baums."""
        try:
            return self._datei_stempel() == self._stempel
        except OSError:
            return False

    def schliessen(self) -> None:
        with self._sperre:
            self._geschlossen = True
            griffe, self._griffe = self._griffe, []
        for fh in griffe:
            try:
                fh.close()
            except OSError:
                pass
        self._lokal = threading.local()


class PfsBaum(_Baum):
    """Die Dateien in einem ``.ffpfs``/``.ffpfsc`` (PFS-Abbild, mit oder ohne PFSC-Kompression), gelesen ohne Entpacken.

    Drei Bauformen, die der Baum selbst erkennt (nicht an der Endung, sondern am Inhalt):

    * **flach** - die Spieldateien liegen im PFS (``mkpfs pack folder``): ``art == "pfs"``,
    * **umhuellend** - das PFS enthaelt genau eine Datei, ein inneres ``exFAT``-Abbild (die Bauform dieses Programms):
      ``art == "exfat"``, gelesen mit dem exFAT-Leser ueber eine Ansicht, die die PFSC-Bloecke erst beim Lesen entpackt,
    * **mehrfach umhuellt** - das innere Abbild ist selbst ein PFS (``ebenen`` zaehlt die Huellen).

    Signierte oder verstreut gespeicherte Dateien kann die Ansicht nicht bedienen; ein solches Abbild oder jedes, dessen
    Baum Fehler meldet, ist ein :class:`BaumFehler` - der Aufrufer nimmt dann den Weg ueber das Entpacken. Jeder Faden bekommt
    seinen eigenen Dateigriff (und bei exFAT seinen eigenen Leser); der Aufbau (Kopf, Inode-Tabelle, Baum) wird nur einmal gelesen.
    """

    MAX_EBENEN = 4

    def __init__(self, pfad: str, mkpfs_ordner: str = "", ignoriert: "Callable[[str], bool] | None" = None) -> None:
        self.pfad = os.path.abspath(pfad)
        if not os.path.isfile(self.pfad):
            raise BaumFehler.aus("baum_keine_datei", pfad=self.pfad)
        if mkpfs_ordner:
            import sys
            if mkpfs_ordner not in sys.path:
                sys.path.insert(0, mkpfs_ordner)
        try:
            from mkpfs import consts as _consts                           # noqa: PLC0415  # pyright: ignore[reportMissingImports]
            from mkpfs import pfs as _pfs                                 # noqa: PLC0415  # pyright: ignore[reportMissingImports]
            from mkpfs.compression import CompressionError                # noqa: PLC0415  # pyright: ignore[reportMissingImports]
            from mkpfs.exfat import EXFAT_SIGNATURE, ExfatError, ExfatReader   # noqa: PLC0415  # pyright: ignore[reportMissingImports]
        except ImportError as exc:                                         # pragma: no cover - ohne MkPFS gibt es das Programm nicht
            raise BaumFehler("MkPFS nicht gefunden: %s" % exc) from exc
        self._consts, self._pfs = _consts, _pfs
        self._ExfatReader, self._ExfatError, self._EXFAT = ExfatReader, ExfatError, EXFAT_SIGNATURE
        # ``IndexError``/``struct.error``/``OverflowError``: Ein feindliches Abbild mit einer groesseren logischen Groesse als der Zahl seiner
        # PFSC-Bloecke (``_offsets[index + 1]``), mit abgeschnittener Offset-Tabelle oder mit Offsets ab 2**63 liefert sie aus dem MkPFS-Leser;
        # ohne sie ging die Ausnahme am Fangblock vorbei in den Rueckruf (Pruefrunde 03.12.2026).
        # ``RecursionError``: ein exFAT-Abbild mit Ordnern ab etwa 520 Ebenen Tiefe (das vendorte ``_walk_directory`` ist rekursiv).
        self._fehler_arten = (ValueError, CompressionError, MemoryError, OverflowError, IndexError, struct.error, RecursionError)
        self._ignoriert = ignoriert
        self._lokal = threading.local()
        self._griffe: list[Any] = []
        self._sperre = threading.Lock()
        self._stempel = self._datei_stempel()
        self._dateien: "list[BaumDatei] | None" = None
        self._geschlossen = False
        #: ``"exfat"`` oder ``"pfs"``; erst nach dem ersten Auflisten gesetzt.
        self.art = ""
        #: Wie viele Huellen (PFS mit genau einem inneren Abbild) um das eigentliche Spiel liegen.
        self.ebenen = 0
        self._huellen: list[tuple[Any, Any]] = []            # je Huelle (Kopf, Inode) der einen inneren Datei
        self._flach: "tuple[Any, list[Any], dict[str, int]] | None" = None     # (Kopf, Inodes, Pfad -> Inode-Nummer)
        self._flach_ordner: list[str] = []
        self._ordner: list[str] = []

    def _datei_stempel(self) -> tuple:
        st = os.stat(self.pfad)
        return ("pfs", self.pfad, st.st_size, st.st_mtime_ns)

    # -- Aufbau ---------------------------------------------------------------------------------------------------------

    def _ansicht(self, unten: Any, huellen: "list[tuple[Any, Any]]") -> Any:
        """Die Ansicht auf das innerste Abbild: je Huelle eine Ansicht auf die eine Datei darin."""
        aktuell = unten
        for kopf, inode in huellen:
            aktuell = self._pfs._LogicalFileView(aktuell, kopf, inode)
        return aktuell

    def _aufloesen(self) -> None:
        """Erkennt die Bauform: liest Kopf, Inode-Tabelle und Verzeichnisse (keine Nutzdaten) und merkt sie sich."""
        pfs, consts = self._pfs, self._consts
        self._huellen = []                      # eine zweite Aufloesung (nach einem BaumFehler) beginnt wieder bei der aeusseren Huelle
        self.art = ""
        self._flach = None
        try:
            fh = open(self.pfad, "rb")
        except OSError as exc:
            raise BaumFehler.aus("baum_abbild", grund=exc) from exc
        try:
            aktuell: Any = fh
            for _ in range(self.MAX_EBENEN):
                aktuell.seek(0)
                kopf16 = aktuell.read(16)
                if len(kopf16) >= 11 and kopf16[3:11] == self._EXFAT:
                    self.art = "exfat"
                    return
                kopf = pfs.parse_image_header(aktuell)
                if kopf.magic != consts.PFS_MAGIC:
                    raise BaumFehler.aus("baum_unbekannt", magic="0x%X" % kopf.magic)
                if kopf.block_size <= 0 or (kopf.block_size & (kopf.block_size - 1)) != 0:
                    raise BaumFehler.aus("baum_pfs_block", n=kopf.block_size)
                inodes = pfs.parse_image_inodes(aktuell, kopf)
                fehler: list[str] = []
                wurzel, _fpt, _koll, _bes = pfs.parse_superroot_and_indexes(aktuell, kopf, inodes, fehler)
                if wurzel < 0:
                    raise BaumFehler.aus("baum_pfs_wurzel")
                dateien, ordner_inodes, _eintraege = pfs.build_tree_from_uroot(aktuell, kopf, inodes, wurzel, fehler)
                if fehler:
                    raise BaumFehler.aus("baum_pfs_fehlerhaft", grund="; ".join(fehler[:3]))
                if len(dateien) == 1:
                    _rel, nummer = next(iter(dateien.items()))
                    inode = inodes[nummer]
                    if not (inode.db_sig or inode.ib_sig) and inode.blocks > 0 and inode.logical_size >= 16:
                        sicht = pfs._LogicalFileView(aktuell, kopf, inode)
                        sicht.seek(0)
                        innen = sicht.read(16)
                        ist_exfat = innen[3:11] == self._EXFAT
                        ist_pfs = len(innen) == 16 and int.from_bytes(innen[8:16], "little", signed=True) == consts.PFS_MAGIC
                        if ist_exfat or ist_pfs:
                            self._huellen.append((kopf, inode))
                            aktuell = sicht
                            continue
                self.art = "pfs"
                self._flach = (kopf, inodes, dateien)
                self._flach_ordner = [pfad for pfad in ordner_inodes if pfad]       # "" ist die Wurzel
                return
            raise BaumFehler.aus("baum_verschachtelt", n=self.MAX_EBENEN)
        except BaumFehler:
            raise
        except (OSError, *self._fehler_arten, self._ExfatError) as exc:
            raise BaumFehler.aus("baum_abbild", grund=_fehlertext(exc)) from exc
        finally:
            self.ebenen = len(self._huellen)
            fh.close()

    def _stapel(self) -> tuple[Any, Any]:
        """``(Datei oder Ansicht, exFAT-Leser | None)`` dieses Fadens; der erste Aufruf je Faden oeffnet die Datei."""
        stapel = getattr(self._lokal, "stapel", None)
        if stapel is None:
            if self._geschlossen:
                raise BaumFehler("Lesebaum ist geschlossen")
            fh = open(self.pfad, "rb")
            try:
                ansicht = self._ansicht(fh, self._huellen)
                leser = self._ExfatReader(ansicht) if self.art == "exfat" else None
            except Exception:
                fh.close()
                raise
            with self._sperre:
                self._griffe.append(fh)
            stapel = self._lokal.stapel = (ansicht, leser)
        return stapel

    # -- Dateien --------------------------------------------------------------------------------------------------------

    def dateien(self) -> list[BaumDatei]:
        if self._dateien is not None:
            return self._dateien
        self._aufloesen()
        gefunden: list[BaumDatei] = []
        try:
            if self.art == "exfat":
                _ansicht, leser = self._stapel()
                eintraege, ordner = _exfat_dateien_und_ordner(leser.root_entries())
                for eintrag in eintraege:
                    gefunden.append(BaumDatei(eintrag.rel_path, int(eintrag.length), self._exfat_leser(eintrag)))
            else:
                kopf, inodes, pfade = self._flach
                ordner = list(self._flach_ordner)
                for rel, nummer in pfade.items():
                    inode = inodes[nummer]
                    gefunden.append(BaumDatei(rel, max(0, int(inode.logical_size)), self._pfs_leser(kopf, inode, rel)))
        except (*self._fehler_arten, self._ExfatError) as exc:
            raise BaumFehler.aus("baum_abbild", grund=_fehlertext(exc)) from exc
        if self._ignoriert is not None:
            gefunden = [d for d in gefunden if not any(self._ignoriert(t) for t in d.rel.split("/"))]
        gefunden.sort(key=lambda d: d.rel)
        self._ordner = _ordner_ohne_ignorierte(ordner, self._ignoriert)
        self._dateien = gefunden
        return gefunden

    def ordner(self) -> list[str]:
        self.dateien()
        return list(self._ordner)

    def _exfat_leser(self, eintrag: Any) -> Callable[[int], Iterator[bytes]]:
        def lesen(stueck: int) -> Iterator[bytes]:
            try:
                yield from self._stapel()[1].read_file(eintrag, chunk_size=stueck)
            # ``OSError``: ein Offset im Abbild, der ``seek`` unmoeglich macht (negativ: ``[Errno 22]``), kam ohne Dateinamen beim Aufrufer an.
            except (OSError, *self._fehler_arten, self._ExfatError) as exc:
                raise BaumFehler.aus("baum_datei", datei=eintrag.rel_path, grund=_fehlertext(exc)) from exc
        return lesen

    def innere_ansicht(self) -> Any:
        """Eine Ansicht (``seek``/``read``) auf die einzige Datei eines flachen PFS, fuer den Faden, der sie holt.

        Dump Forge legt in eine ``.ffpfsc`` als Vorgabe eine ``.ffpkg`` (UFS2). Dieser Baum loest nur exFAT und PFS selbst auf und zeigt
        dann die eine Datei; :class:`Ufs2Baum` liest mit ``huelle`` darin weiter.

        Raises:
            BaumFehler: Das PFS hat nicht genau eine Datei.
        """
        if len(self.dateien()) != 1 or self.art != "pfs" or self._flach is None:
            raise BaumFehler.aus("baum_pfs_inhalt", pfad=self.pfad)
        kopf, inodes, pfade = self._flach
        try:
            return self._pfs._LogicalFileView(self._stapel()[0], kopf, inodes[next(iter(pfade.values()))])
        except (OSError, *self._fehler_arten) as exc:
            raise BaumFehler.aus("baum_abbild", grund=_fehlertext(exc)) from exc

    def _pfs_leser(self, kopf: Any, inode: Any, rel: str) -> Callable[[int], Iterator[bytes]]:
        def lesen(stueck: int) -> Iterator[bytes]:
            try:
                for block in self._pfs.iter_inode_logical_blocks(self._stapel()[0], kopf, inode, chunk_size=stueck):
                    # Ein PFSC-Block ist so gross wie die Blockgroesse des Abbilds (meist 64 KiB), nicht wie ``stueck``.
                    if len(block) <= stueck:
                        yield block
                    else:
                        for ab in range(0, len(block), stueck):
                            yield block[ab:ab + stueck]
            except (OSError, *self._fehler_arten) as exc:             # OSError: negativer Offset im Abbild -> ``[Errno 22]`` ohne Dateinamen
                raise BaumFehler.aus("baum_datei", datei=rel, grund=_fehlertext(exc)) from exc
        return lesen

    def stempel(self) -> tuple:
        """Stand der Abbilddatei **jetzt** (Groesse und Zeit); mit dem beim Oeffnen gemerkten zu vergleichen: :meth:`unveraendert`."""
        return self._datei_stempel()

    def unveraendert(self) -> bool:
        """Ob die Abbilddatei noch so ist wie beim Oeffnen des Baums."""
        try:
            return self._datei_stempel() == self._stempel
        except OSError:
            return False

    def schliessen(self) -> None:
        with self._sperre:
            self._geschlossen = True
            griffe, self._griffe = self._griffe, []
        for fh in griffe:
            try:
                fh.close()
            except OSError:
                pass
        self._lokal = threading.local()


class Ufs2Baum(_Baum):
    """Die Dateien in einem ``.ffpkg`` (UFS2), gelesen mit dem eigenen Leser (:mod:`ufs2_dateisystem`) - ohne Entpacken, ohne UFS2Tool,
    ohne Dokan und ohne Administratorrechte. Jeder Faden bekommt seinen eigenen Dateigriff und Leser.

    Verweise, Geraete und Pipes im Abbild zaehlen nicht, stehen aber in ``uebersprungen`` (wie bei :class:`OrdnerBaum`).

    Mit ``huelle`` (ein :class:`PfsBaum` zu derselben Datei) liegt das UFS2 als einzige Datei in einem PFS - so baut Dump Forge eine
    ``.ffpfsc``. Der Baum uebernimmt die Huelle und schliesst sie mit.
    """

    def __init__(self, pfad: str, ignoriert: "Callable[[str], bool] | None" = None, huelle: "PfsBaum | None" = None) -> None:
        self.pfad = os.path.abspath(pfad)
        if not os.path.isfile(self.pfad):
            raise BaumFehler.aus("baum_keine_datei", pfad=self.pfad)
        from ps5_validator.utils import ufs2_dateisystem                  # noqa: PLC0415
        self._modul = ufs2_dateisystem
        self._huelle = huelle
        self._fehler_arten = (ufs2_dateisystem.Ufs2Fehler, OSError, *(huelle._fehler_arten if huelle is not None else ()))
        self._ignoriert = ignoriert
        self._lokal = threading.local()
        self._griffe: list[Any] = []
        self._sperre = threading.Lock()
        self._stempel = self._datei_stempel()
        self._dateien: "list[BaumDatei] | None" = None
        self._ordner: list[str] = []
        self.uebersprungen: list[str] = []
        self._geschlossen = False

    def _datei_stempel(self) -> tuple:
        st = os.stat(self.pfad)
        return ("ufs2", self.pfad, st.st_size, st.st_mtime_ns)

    def _leser(self) -> Any:
        """Der Leser dieses Fadens; der erste Aufruf je Faden oeffnet die Datei und liest den Superblock."""
        leser = getattr(self._lokal, "leser", None)
        if leser is None:
            if self._geschlossen:
                raise BaumFehler("Lesebaum ist geschlossen")
            if self._huelle is not None:
                leser = self._lokal.leser = self._modul.Ufs2Leser(self._huelle.innere_ansicht())
                return leser
            fh = open(self.pfad, "rb")
            try:
                leser = self._modul.Ufs2Leser(fh)
            except Exception:
                fh.close()
                raise
            with self._sperre:
                self._griffe.append(fh)
            self._lokal.leser = leser
        return leser

    def dateien(self) -> list[BaumDatei]:
        if self._dateien is not None:
            return self._dateien
        try:
            baum = self._leser().baum()
        except self._fehler_arten as exc:
            raise BaumFehler.aus("baum_ufs2", grund=_fehlertext(exc)) from exc
        gefunden = [BaumDatei(e.rel, int(e.groesse), self._datei_leser(e.inode, e.rel), int(e.mtime)) for e in baum.dateien
                    if self._ignoriert is None or not any(self._ignoriert(t) for t in e.rel.split("/"))]
        gefunden.sort(key=lambda d: d.rel)
        self._ordner = _ordner_ohne_ignorierte(baum.ordner, self._ignoriert)
        self.uebersprungen = list(baum.uebersprungen)
        self._dateien = gefunden
        return gefunden

    def ordner(self) -> list[str]:
        self.dateien()
        return list(self._ordner)

    def _datei_leser(self, nummer: int, rel: str) -> Callable[[int], Iterator[bytes]]:
        def lesen(stueck: int) -> Iterator[bytes]:
            leser = self._leser()
            try:
                yield from leser.lesen(leser.inode(nummer), stueck)
            except (*self._fehler_arten, ValueError) as exc:      # ValueError: der Griff wurde (Abbruch) schon geschlossen
                raise BaumFehler.aus("baum_datei", datei=rel, grund=_fehlertext(exc)) from exc
        return lesen

    def stempel(self) -> tuple:
        """Stand der Abbilddatei **jetzt**; mit dem beim Oeffnen gemerkten zu vergleichen: :meth:`unveraendert`."""
        return self._datei_stempel()

    def unveraendert(self) -> bool:
        """Ob die Abbilddatei noch so ist wie beim Oeffnen des Baums."""
        try:
            return self._datei_stempel() == self._stempel
        except OSError:
            return False

    def schliessen(self) -> None:
        with self._sperre:
            self._geschlossen = True
            griffe, self._griffe = self._griffe, []
        for fh in griffe:
            try:
                fh.close()
            except OSError:
                pass
        self._lokal = threading.local()
        if self._huelle is not None:
            self._huelle.schliessen()


class UeberlagerBaum(_Baum):
    """``basis`` mit Aenderungen: Dateien aus ``ueberlager`` ersetzen oder ergaenzen, ``entfernt`` faellt weg."""

    def __init__(self, basis: _Baum, ueberlager: "_Baum | None" = None, entfernt: Iterable[str] = ()) -> None:
        self.basis = basis
        self.ueberlager = ueberlager
        self.entfernt = frozenset(str(e).replace("\\", "/").strip("/") for e in entfernt)

    def dateien(self) -> list[BaumDatei]:
        ersetzt = self.ueberlager.suchen() if self.ueberlager is not None else {}
        ergebnis = [d for d in self.basis.dateien() if d.rel not in ersetzt and d.rel not in self.entfernt]
        ergebnis.extend(d for rel, d in ersetzt.items() if rel not in self.entfernt)
        ergebnis.sort(key=lambda d: d.rel)
        return ergebnis

    def ordner(self) -> list[str]:
        """Die Verzeichnisse beider Baeume zusammen, auch die leeren (siehe :meth:`_Baum.ordner`)."""
        alle = set(self.basis.ordner())
        if self.ueberlager is not None:
            alle.update(self.ueberlager.ordner())
        return sorted(alle)

    def stempel(self) -> tuple:
        return ("ueberlagert", self.basis.stempel(),
                self.ueberlager.stempel() if self.ueberlager is not None else (), tuple(sorted(self.entfernt)))

    def schliessen(self) -> None:
        self.basis.schliessen()
        if self.ueberlager is not None:
            self.ueberlager.schliessen()


def einordnen(baum: _Baum) -> list[tuple[str, int]]:
    """``(Pfad, Groesse)`` aller Dateien des Baums - die Eingabe fuer ``ampr_zstdpack.auswahl_aus_liste``."""
    return [(d.rel, d.groesse) for d in baum.dateien()]
