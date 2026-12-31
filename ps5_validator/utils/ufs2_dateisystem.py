# -*- coding: utf-8 -*-
"""Schreibgeschuetzter UFS2-Leser fuer ``.ffpkg`` - ohne UFS2Tool, ohne Dokan, ohne Administratorrechte (Stufe 3).

Eine ``.ffpkg`` ist ein UFS2-Dateisystem in einer Datei (``UFS2Tool newfs -O 2``). Bisher las das Programm sie nur ueber
UFS2Tool: unter Windows mit einem Dokan-Laufwerk und Administratorrechten, anderswo ueber ``extract`` - und immer als **Entpacken
in einen Ordner**. Dieses Modul liest Superblock, Inodes, Verzeichnisse und Dateiinhalt selbst und liefert die Dateien als Strom;
:class:`spielbaum.Ufs2Baum` macht daraus einen Lesebaum.

Das ist **der eine** Parser fuer UFS2 im Programm: ``ufs2_leser`` (einzelne Dateien nach Pfad, fuer die Bibliothek: ``sce_sys/param.json``,
``icon0.png``) ist seit dem 14.11.2026 nur noch eine Huelle darum, und ``ufs2_schreiber`` uebernimmt die Konstanten des Formats von hier.
Dieses Modul geht durch das **ganze** Dateisystem und liest beliebig grosse Dateien als Strom (indirekte Bloecke, Loecher).

Gelesen wird nur, was UFS2Tool ``newfs`` anlegt: UFS2 (Magic ``0x19540119``), Inodes zu 256 Bytes, 12 direkte und 3 indirekte Zeiger,
Verzeichniseintraege im ``struct direct``-Format. Aufbau nach dem Leser in ``UFS2Tool-4.1/patch/Ufs2Image.cs`` (BSD-2-Clause, SvenGDK)
und der FreeBSD-Beschreibung (``sys/ufs/ffs/fs.h``, ``dinode.h``, ``dir.h``); gemessen an echten Abbildern von UFS2Tool 4.1.

Was kein Spiel-Datei ist (Verweise, Geraete, Pipes), wird gemeldet (``baum().uebersprungen``), nicht verschwiegen. Jede Abweichung des
Abbilds (Zeiger hinter dem Ende, Zyklus im Verzeichnisbaum, abgeschnittene Datei) ist ein :class:`Ufs2Fehler`.
"""
from __future__ import annotations

import os
import struct
from collections import OrderedDict
from dataclasses import dataclass, field
from typing import BinaryIO, Callable, Iterator

#: Der Superblock liegt bei 64 KiB, sein Magic bei Byte 1372 darin.
SUPERBLOCK_OFFSET = 65536
SUPERBLOCK_GROESSE = 1376
MAGIC_OFFSET = 1372
UFS2_MAGIC = 0x19540119
INODE_GROESSE = 256
WURZEL_INODE = 2
N_DIREKT = 12
N_INDIREKT = 3

S_IFMT = 0o170000
S_IFDIR = 0o040000
S_IFREG = 0o100000

#: Wie viele Inode-Bloecke der Leser zwischenspeichert (ein Block = ``bsize`` Bytes).
INODE_CACHE_BLOECKE = 64
LESE_STUECK = 4 * 1024 * 1024

#: Ein Verzeichnis ist nie so gross (14.000 Eintraege sind rund 1 MiB); mehr ist ein beschaedigtes Abbild.
VERZEICHNIS_MAX = 256 << 20
MAX_TIEFE = 256


def soll_groesse(superblock: bytes) -> int:
    """Wie viele Bytes das Abbild nach seinem Superblock haben muss (``fs_size`` mal ``fs_fsize``); 0, wenn er nichts Brauchbares nennt."""
    if len(superblock) < SUPERBLOCK_GROESSE or struct.unpack_from("<I", superblock, MAGIC_OFFSET)[0] != UFS2_MAGIC:
        return 0
    fragment = struct.unpack_from("<i", superblock, 52)[0]
    anzahl = struct.unpack_from("<q", superblock, 1080)[0]
    return anzahl * fragment if fragment > 0 and anzahl > 0 else 0


class Ufs2Fehler(ValueError):
    """Das Abbild ist kein lesbares UFS2 oder in sich widerspruechlich."""


@dataclass(frozen=True)
class Ufs2Inode:
    nummer: int
    modus: int
    groesse: int
    direkt: tuple
    indirekt: tuple
    #: Aenderungszeit (``di_mtime``, Sekunden seit 1970).
    mtime: int = 0

    @property
    def ist_verzeichnis(self) -> bool:
        return self.modus & S_IFMT == S_IFDIR

    @property
    def ist_datei(self) -> bool:
        return self.modus & S_IFMT == S_IFREG


@dataclass(frozen=True)
class Ufs2Eintrag:
    """Eine Datei im Abbild: Pfad (mit ``/``, ohne Wurzel), Inode-Nummer, Groesse und Aenderungszeit (Sekunden seit 1970)."""

    rel: str
    inode: int
    groesse: int
    mtime: int = 0


@dataclass
class Ufs2Baum:
    """Das Ergebnis von :meth:`Ufs2Leser.baum`: Dateien, Verzeichnisse (auch leere) und was uebergangen wurde."""

    dateien: list[Ufs2Eintrag] = field(default_factory=list)
    ordner: list[str] = field(default_factory=list)
    uebersprungen: list[str] = field(default_factory=list)


class Ufs2Leser:
    """Liest ein UFS2-Abbild aus einer geoeffneten Datei. Nicht fadensicher: Jeder Faden braucht seine Datei und seinen Leser."""

    def __init__(self, fh: BinaryIO) -> None:
        self._fh = fh
        fh.seek(0, 2)
        self._ende = fh.tell()
        if self._ende < SUPERBLOCK_OFFSET + SUPERBLOCK_GROESSE:
            raise Ufs2Fehler("Datei zu klein fuer ein UFS2-Abbild (%d Bytes)" % self._ende)
        fh.seek(SUPERBLOCK_OFFSET)
        sb = fh.read(SUPERBLOCK_GROESSE)
        if len(sb) < SUPERBLOCK_GROESSE:
            raise Ufs2Fehler("Superblock abgeschnitten")
        magic = struct.unpack_from("<I", sb, MAGIC_OFFSET)[0]
        if magic != UFS2_MAGIC:
            raise Ufs2Fehler("kein UFS2-Superblock (Magic 0x%08X)" % magic)
        self.iblkno = struct.unpack_from("<i", sb, 16)[0]
        self.ncg = struct.unpack_from("<I", sb, 44)[0]
        self.bsize = struct.unpack_from("<i", sb, 48)[0]
        self.fsize = struct.unpack_from("<i", sb, 52)[0]
        self.frag = struct.unpack_from("<i", sb, 56)[0]
        self.ipg = struct.unpack_from("<I", sb, 184)[0]
        self.fpg = struct.unpack_from("<i", sb, 188)[0]
        if (self.bsize < 4096 or self.bsize > (1 << 20) or self.bsize & (self.bsize - 1)
                or self.fsize < 512 or self.fsize > self.bsize or self.fsize & (self.fsize - 1)
                or self.frag != self.bsize // self.fsize or self.ncg <= 0 or self.ipg <= 0 or self.fpg <= 0
                or self.iblkno <= 0):
            raise Ufs2Fehler("unplausible Werte im Superblock (bsize=%d fsize=%d frag=%d ncg=%d ipg=%d fpg=%d)" % (
                self.bsize, self.fsize, self.frag, self.ncg, self.ipg, self.fpg))
        self.nindir = self.bsize // 8
        self._inode_bloecke: "OrderedDict[int, bytes]" = OrderedDict()

    # -- Inodes ---------------------------------------------------------------------------------------------------------------

    def _lesen(self, offset: int, laenge: int) -> bytes:
        if offset < 0 or laenge < 0 or offset + laenge > self._ende:
            raise Ufs2Fehler("Zugriff hinter dem Ende des Abbilds (Offset %d, %d Bytes, Abbild %d)" % (offset, laenge, self._ende))
        self._fh.seek(offset)
        daten = self._fh.read(laenge)
        if len(daten) != laenge:
            raise Ufs2Fehler("Abbild abgeschnitten bei Offset %d" % offset)
        return daten

    def inode(self, nummer: int) -> Ufs2Inode:
        if nummer < 0 or nummer >= self.ncg * self.ipg:
            raise Ufs2Fehler("Inode %d ausserhalb des Dateisystems" % nummer)
        gruppe, index = divmod(nummer, self.ipg)
        offset = gruppe * self.fpg * self.fsize + self.iblkno * self.fsize + index * INODE_GROESSE
        block = offset // self.bsize
        daten = self._inode_bloecke.get(block)
        if daten is None:
            # Einen Block zugleich: Die Inodes eines Verzeichnisses liegen meist dicht beieinander.
            beginn = block * self.bsize
            daten = self._lesen(beginn, min(self.bsize, self._ende - beginn))
            self._inode_bloecke[block] = daten
            if len(self._inode_bloecke) > INODE_CACHE_BLOECKE:
                self._inode_bloecke.popitem(last=False)
        else:
            self._inode_bloecke.move_to_end(block)
        rel = offset - block * self.bsize
        blob = daten[rel:rel + INODE_GROESSE]
        if len(blob) != INODE_GROESSE:
            raise Ufs2Fehler("Inode %d liegt nicht vollstaendig im Abbild" % nummer)
        modus = struct.unpack_from("<H", blob, 0)[0]
        groesse = struct.unpack_from("<Q", blob, 16)[0]
        direkt = struct.unpack_from("<12q", blob, 112)
        indirekt = struct.unpack_from("<3q", blob, 208)
        return Ufs2Inode(nummer, modus, groesse, direkt, indirekt, struct.unpack_from("<q", blob, 40)[0])

    # -- Dateiinhalt ----------------------------------------------------------------------------------------------------------

    def _zeiger(self, adresse: int, stufe: int, bedarf: int) -> Iterator[int]:
        """Die Blockzeiger unter einem Indirektblock der ``stufe`` (1 = einfach); genau ``min(bedarf, nindir**stufe)``, 0 = Loch."""
        gesamt = min(bedarf, self.nindir ** stufe)
        if adresse == 0:
            yield from (0 for _ in range(gesamt))
            return
        zeiger = struct.unpack("<%dq" % self.nindir, self._lesen(adresse * self.fsize, self.bsize))
        if stufe == 1:
            yield from zeiger[:gesamt]
            return
        je_zweig = self.nindir ** (stufe - 1)
        rest = gesamt
        for z in zeiger:
            if rest <= 0:
                return
            n = min(rest, je_zweig)
            yield from self._zeiger(z, stufe - 1, n)
            rest -= n

    def _groesse_pruefen(self, inode: Ufs2Inode, pfad: str = "") -> None:
        """``Ufs2Fehler``, wenn die Groessenangabe einer Datei mehr als das Doppelte des Abbilds nennt.

        Eine echte Datei traegt hoechstens das Abbild an belegten Bloecken und hoechstens noch einmal so viel an Loechern (die Grenze in
        :meth:`_lesen_stuecke`). Mehr geht nur mit wiederholten Blockzeigern (alle auf denselben Block) - 08.12.2026, Gesamtpruefung gp5
        F1-1/F1-2: ein 10,9-MB-Abbild meldete eine ``eboot.bin`` von 64 GiB, die Umwandlung schrieb bis die Platte voll war, und
        ``lesen_bereich`` zaehlte an Stelle 2**44 51 s lang Zeiger ab. Je Inode; die Summe ueber verschiedene Inodes prueft :meth:`baum`
        (Hartlinks dort nur einmal). ``pfad`` (wenn bekannt) kommt in die Meldung, damit der Anwender die Datei findet (gp5 R2U-2).
        """
        if inode.groesse > 2 * self._ende:
            wer = "%s (Inode %d)" % (pfad, inode.nummer) if pfad else "Inode %d" % inode.nummer
            raise Ufs2Fehler("%s: Groessenangabe %d Bytes bei einem Abbild von %d Bytes ist unplausibel" % (
                wer, inode.groesse, self._ende))

    def _zeiger_von_block(self, inode: Ufs2Inode, nummer: int, zwischen: "dict[int, tuple]") -> int:
        """Der Blockzeiger des logischen Blocks ``nummer`` direkt berechnet (Stufe + Indizes, hoechstens drei Indirektbloecke);
        0 = Loch. ``zwischen`` merkt gelesene Indirektbloecke fuer weitere Bloecke desselben Bereichs.

        08.12.2026 (gp5 F1-1): vorher zaehlte :meth:`lesen_bereich` alle Zeiger ab Block 0 bis zur Stelle ab - linear in der Stelle.
        """
        if nummer < N_DIREKT:
            return inode.direkt[nummer]
        rest = nummer - N_DIREKT
        for stufe, adresse in enumerate(inode.indirekt, start=1):
            umfang = self.nindir ** stufe
            if rest >= umfang:
                rest -= umfang
                continue
            for tiefe in range(stufe, 0, -1):
                if adresse == 0:
                    return 0
                zeiger = zwischen.get(adresse)
                if zeiger is None:
                    zeiger = struct.unpack("<%dq" % self.nindir, self._lesen(adresse * self.fsize, self.bsize))
                    zwischen[adresse] = zeiger
                index, rest = divmod(rest, self.nindir ** (tiefe - 1))
                adresse = zeiger[index]
            return adresse
        raise Ufs2Fehler("Inode %d: Datei (%d Bytes) laenger als ihre Zeiger tragen" % (inode.nummer, inode.groesse))

    def _bloecke(self, inode: Ufs2Inode) -> Iterator[int]:
        """Die Blockzeiger der Datei in Reihenfolge, einer je logischem Block (``bsize`` Bytes; der letzte kann kuerzer sein)."""
        self._groesse_pruefen(inode)
        anzahl = -(-inode.groesse // self.bsize)
        gewesen = 0
        for z in inode.direkt:
            if gewesen >= anzahl:
                return
            yield z
            gewesen += 1
        for stufe, adresse in enumerate(inode.indirekt, start=1):
            if gewesen >= anzahl:
                return
            n = min(anzahl - gewesen, self.nindir ** stufe)
            yield from self._zeiger(adresse, stufe, n)
            gewesen += n
        if gewesen < anzahl:
            raise Ufs2Fehler("Inode %d: Datei (%d Bytes) laenger als ihre Zeiger tragen" % (inode.nummer, inode.groesse))

    def lesen(self, inode: Ufs2Inode, stueck: int = LESE_STUECK) -> Iterator[bytes]:
        """Der Inhalt einer Datei in Stuecken zu hoechstens ``stueck`` Bytes; Loecher (Zeiger 0) kommen als Nullen. Die Summe ist ``groesse``.

        Intern wird in Stuecken von mindestens einem Block gelesen (ein Lesen je zusammenhaengendem Lauf); ein kleineres ``stueck`` schneidet
        die Stuecke hier zu, so dass der Vertrag "hoechstens ``stueck``" auch dann haelt.
        """
        stueck = max(1, int(stueck))
        for daten in self._lesen_stuecke(inode, max(self.bsize, stueck)):
            if len(daten) <= stueck:
                yield daten
            else:
                for ab in range(0, len(daten), stueck):
                    yield daten[ab:ab + stueck]

    def _lesen_stuecke(self, inode: Ufs2Inode, stueck: int) -> Iterator[bytes]:
        if not inode.ist_datei and not inode.ist_verzeichnis:
            raise Ufs2Fehler("Inode %d ist keine Datei" % inode.nummer)
        groesse = inode.groesse
        geliefert = 0
        loecher = 0                           # Bytes, die als Loch (Zeiger 0) zu Nullen wurden
        lauf_start = -1                       # Byte-Offset im Abbild des laufenden zusammenhaengenden Stuecks (-1 = keins)
        lauf_laenge = 0

        def leeren() -> Iterator[bytes]:
            nonlocal lauf_start, lauf_laenge, geliefert
            if lauf_start >= 0 and lauf_laenge:
                daten = self._lesen(lauf_start, lauf_laenge)
                geliefert += len(daten)
                yield daten
            lauf_start, lauf_laenge = -1, 0

        for nummer, zeiger in enumerate(self._bloecke(inode)):
            laenge = min(self.bsize, groesse - nummer * self.bsize)
            if zeiger == 0:                                    # Loch: Nullen
                # Mehr Nullen, als das ganze Abbild gross ist, sind keine Sparse-Datei eines Spiels, sondern eine verdorbene Groessenangabe:
                # ``di_size`` wurde nie gegen die belegten Bloecke geprueft, und ein Inode mit 64 GiB lieferte Gigabytes an Nullen ohne
                # Fehler (Gesamtpruefung 03.12.2026, F-3; gemessen an einem 256-KB-Abbild).
                loecher += laenge
                if loecher > self._ende:
                    raise Ufs2Fehler("Inode %d: mehr als %d Bytes Loch (Zeiger 0) bei einem Abbild von %d Bytes - die Groessenangabe "
                                     "(%d Bytes) ist unplausibel" % (inode.nummer, self._ende, self._ende, groesse))
                yield from leeren()
                rest = laenge
                while rest > 0:
                    n = min(rest, stueck)
                    yield bytes(n)
                    geliefert += n
                    rest -= n
                continue
            offset = zeiger * self.fsize
            if lauf_start >= 0 and offset == lauf_start + lauf_laenge and lauf_laenge + laenge <= stueck:
                lauf_laenge += laenge
            else:
                yield from leeren()
                lauf_start, lauf_laenge = offset, laenge
        yield from leeren()
        if geliefert != groesse:
            raise Ufs2Fehler("Inode %d: %d von %d Bytes gelesen" % (inode.nummer, geliefert, groesse))

    def lesen_bereich(self, inode: Ufs2Inode, ab: int, laenge: int) -> bytes:
        """Die Bytes ``[ab, ab + laenge)`` einer Datei, am Dateiende gekuerzt; Loecher kommen als Nullen.

        Liest nur die Bloecke, die den Bereich tragen, und die hoechstens drei Indirektbloecke auf dem Weg dorthin (seit 08.12.2026 direkt
        berechnet, vorher wurden alle Zeiger davor abgezaehlt) - so genuegt ein Blick in den Kopf einer 300-MB-``eboot.bin``, ohne sie
        zu laden. Gedacht fuer kleine Bereiche.

        Raises:
            Ufs2Fehler: der Inode ist keine Datei, seine Groesse ist unplausibel, oder das Abbild ist an der Stelle beschaedigt.
        """
        if not inode.ist_datei:
            raise Ufs2Fehler("Inode %d ist keine Datei" % inode.nummer)
        self._groesse_pruefen(inode)
        anfang = max(0, int(ab))
        ende = min(inode.groesse, anfang + max(0, int(laenge)))
        if ende <= anfang:
            return b""
        erster, letzter = anfang // self.bsize, (ende - 1) // self.bsize
        teile: list[bytes] = []
        zwischen: "dict[int, tuple]" = {}
        for nummer in range(erster, letzter + 1):
            zeiger = self._zeiger_von_block(inode, nummer, zwischen)
            blocklaenge = min(self.bsize, inode.groesse - nummer * self.bsize)
            teile.append(bytes(blocklaenge) if zeiger == 0 else self._lesen(zeiger * self.fsize, blocklaenge))
        daten = b"".join(teile)
        rel = anfang - erster * self.bsize
        return daten[rel:rel + (ende - anfang)]

    # -- Verzeichnisse --------------------------------------------------------------------------------------------------------

    def verzeichnis(self, inode: Ufs2Inode, *, nachsichtig: bool = False) -> list[tuple[str, int, int]]:
        """Die Eintraege eines Verzeichnisses als ``(Name, Inode-Nummer, Typ)`` ohne ``.`` und ``..`` und ohne freie Plaetze.

        Streng (Vorgabe): Jede Abweichung ist ein ``Ufs2Fehler``; so liest der Lesebaum, denn ein still uebergangener Eintrag waere eine
        Datei, die in der Umwandlung fehlt. ``nachsichtig`` (``ufs2_leser``, ein Blick auf ``param.json`` und ``icon0.png``): Eine
        unbrauchbare Eintragslaenge springt zum naechsten 512-Byte-Abschnitt, ein Eintrag mit unbrauchbarem Namen wird uebergangen.
        """
        if not inode.ist_verzeichnis:
            raise Ufs2Fehler("Inode %d ist kein Verzeichnis" % inode.nummer)
        if inode.groesse > VERZEICHNIS_MAX:
            # Ein beschaedigtes oder manipuliertes Abbild kann eine riesige Groesse nennen (Zeiger 0 = Loch = Nullen im Speicher).
            raise Ufs2Fehler("Verzeichnis (Inode %d): unglaubwuerdige Groesse %d Bytes" % (inode.nummer, inode.groesse))
        daten = b"".join(self.lesen(inode))
        eintraege: list[tuple[str, int, int]] = []
        pos = 0
        while pos + 8 <= len(daten):
            ino, reclen, typ, namlen = struct.unpack_from("<IHBB", daten, pos)
            if reclen < 8 or reclen % 4 or pos + reclen > len(daten):
                if nachsichtig:
                    pos = (pos // 512 + 1) * 512                 # DIRBLKSIZ: der naechste Abschnitt
                    continue
                raise Ufs2Fehler("Verzeichnis (Inode %d): unbrauchbare Eintragslaenge %d bei %d" % (inode.nummer, reclen, pos))
            if ino != 0:
                if namlen == 0 or 8 + namlen > reclen:
                    if not nachsichtig:
                        raise Ufs2Fehler("Verzeichnis (Inode %d): unbrauchbare Namenslaenge %d bei %d" % (inode.nummer, namlen, pos))
                else:
                    name = daten[pos + 8:pos + 8 + namlen].decode("utf-8", errors="replace")
                    if not nachsichtig and ("/" in name or "\x00" in name):
                        # In UFS2 ist ein Name kein Pfad: Mit "/" wuerde ``sce_sys/x`` als EIN Name zum Pfad ``sce_sys/x`` und
                        # eine Datei wanderte still in einen anderen Ordner (Gesamtpruefung 03.12.2026, F-7).
                        raise Ufs2Fehler("Verzeichnis (Inode %d): unbrauchbarer Name %r bei %d" % (inode.nummer, name, pos))
                    if name not in (".", ".."):
                        eintraege.append((name, ino, typ))
            pos += reclen
        return eintraege

    def baum(self, abbruch: Callable[[], bool] = lambda: False) -> Ufs2Baum:
        """Geht vom Wurzelverzeichnis durch alle Verzeichnisse: Dateien, Verzeichnisse (auch leere), Uebergangenes."""
        ergebnis = Ufs2Baum()
        besucht = {WURZEL_INODE}
        # gp5 R2U-1: viele VERSCHIEDENE Inodes, jeder knapp unter der Grenze je Datei, alle Zeiger auf denselben Block - zusammen ein
        # Vielfaches des Abbilds (gemessen: 4084x), und die Umwandlung schrieb bis die Platte voll war. Hartlinks (gleiche Nummer) einmal.
        datei_inodes: set[int] = set()
        summe = 0
        stapel: list[tuple[int, str, int]] = [(WURZEL_INODE, "", 0)]
        while stapel:
            if abbruch():
                raise Ufs2Fehler("abgebrochen")
            nummer, rel, tiefe = stapel.pop()
            if tiefe > MAX_TIEFE:
                raise Ufs2Fehler("Verzeichnisse zu tief verschachtelt bei %s" % rel)
            for name, ino, _typ in self.verzeichnis(self.inode(nummer)):
                pfad = "%s/%s" % (rel, name) if rel else name
                kind = self.inode(ino)
                if kind.ist_verzeichnis:
                    if ino in besucht:
                        raise Ufs2Fehler("Zyklus im Verzeichnisbaum bei %s" % pfad)
                    besucht.add(ino)
                    ergebnis.ordner.append(pfad)
                    stapel.append((ino, pfad, tiefe + 1))
                elif kind.ist_datei:
                    # 08.12.2026 (gp5 F1-2): eine unplausible Groesse schon hier melden - sonst plante die Umwandlung 64 GiB ein.
                    self._groesse_pruefen(kind, pfad)
                    if ino not in datei_inodes:
                        datei_inodes.add(ino)
                        summe += kind.groesse
                        if summe > 2 * self._ende:
                            raise Ufs2Fehler("%s (Inode %d): die Dateien nennen zusammen %d Bytes bei einem Abbild von %d Bytes - "
                                             "unplausibel (wiederholte Blockzeiger)" % (pfad, ino, summe, self._ende))
                    ergebnis.dateien.append(Ufs2Eintrag(pfad, ino, kind.groesse, kind.mtime))
                else:
                    ergebnis.uebersprungen.append(pfad)        # Verweis, Geraet, Pipe, Socket
        ergebnis.dateien.sort(key=lambda e: e.rel)
        ergebnis.ordner.sort()
        ergebnis.uebersprungen.sort()
        return ergebnis


#: Zeichen, die Windows in einem Namen nicht speichert (wie ``konsole_ftp``; ``:`` legte einen Datenstrom an, ``\`` fuehrt aus dem Ordner).
_WINDOWS_VERBOTEN = frozenset('<>:"|?*\\')

#: Namen, die Windows als Geraet liest (auch mit Endung: ``nul.txt``); wie ``ausgabename._GERAETE``.
_WINDOWS_GERAETE = frozenset({"CON", "PRN", "AUX", "NUL"} | {"%s%s" % (art, z) for art in ("COM", "LPT") for z in "0123456789¹²³"})


def unter_windows() -> bool:
    """Ob das Programm unter Windows laeuft (eigene Funktion, damit Tests den Wert ersetzen koennen)."""
    return os.name == "nt"


def name_unsicher(name: str, *, windows: "bool | None" = None) -> bool:
    """Laesst sich dieser **einzelne** Name (eine Komponente aus einem UFS2-Verzeichnis) nicht sicher in ein Ordnerabbild schreiben?

    Unter FreeBSD ist ein Name beliebig ausser ``/`` und NUL; ``UFS2Tool extract`` setzt ihn ungeprueft mit dem Zielordner zusammen:
    ``..\\..\\x`` schrieb unter Windows zwei Ebenen oberhalb, ein absoluter Name ersetzte den Zielordner, ``eboot:x`` legte einen
    NTFS-Datenstrom an (gemessen, Gesamtpruefung 03.12.2026, SIC-1). Ueberall unsicher: leer, ``.``, ``..``, ``/``, NUL und
    Steuerzeichen; unter Windows zusaetzlich ``<>:"|?*\\`` und ein Punkt oder Leerzeichen am Ende (Windows liesse es still fallen).

    Args:
        windows: ``None`` = das laufende System (:func:`unter_windows`).
    """
    if windows is None:
        windows = unter_windows()
    if name in ("", ".", "..") or "/" in name or any(ord(z) < 32 for z in name):
        return True
    if windows:
        if any(z in _WINDOWS_VERBOTEN for z in name):
            return True
        if name.rstrip(" .") != name:
            return True
        if name.split(".", 1)[0].strip().upper() in _WINDOWS_GERAETE:
            return True                                      # ``CON``, ``nul.txt``, ``COM1``: Geraete, keine Dateien (Pruefrunde 03.12.2026)
    return False


_UPCASE: "Callable[[int], int] | None | bool" = None


def _upcase_funktion() -> "Callable[[int], int] | None":
    """``RtlUpcaseUnicodeChar`` aus ``ntdll`` - die Tabelle, nach der Windows (NTFS) Namen gleichsetzt; ``None`` ausserhalb von Windows."""
    global _UPCASE
    if _UPCASE is None:
        try:
            import ctypes                                                   # noqa: PLC0415
            funktion = ctypes.WinDLL("ntdll").RtlUpcaseUnicodeChar          # type: ignore[attr-defined]
            funktion.argtypes = [ctypes.c_ushort]
            funktion.restype = ctypes.c_ushort
            _UPCASE = funktion
        except (ImportError, OSError, AttributeError):
            _UPCASE = False
    return _UPCASE or None


def _namensschluessel(pfad: str) -> "str | tuple[int, ...]":
    """Was Windows an einem Namen als gleich ansieht: gleiche Schluessel = dieselbe Datei.

    ``str.casefold`` ist nicht diese Gleichsetzung: ``straße`` und ``strasse``, ``k`` und das Kelvin-Zeichen (U+212A), ``s`` und ``ſ``
    oder ``σ`` und ``ς`` liegen auf NTFS nebeneinander (gemessen an echten Dateien, Pruefrunde 03.12.2026, B8) - ``casefold`` meldete
    dort eine Kollision und das Entpacken brach ab. Genau diese Tabelle hat ``RtlUpcaseUnicodeChar`` (je UTF-16-Einheit); wo es sie
    nicht gibt (Tests auf anderen Systemen), bleibt ``casefold``.
    """
    funktion = _upcase_funktion()
    if funktion is None:
        return pfad.casefold()
    roh = pfad.encode("utf-16-le", "surrogatepass")
    return tuple(funktion(einheit) for einheit in struct.unpack("<%dH" % (len(roh) // 2), roh))


def namenskollisionen(baum: Ufs2Baum, *, windows: "bool | None" = None) -> list[str]:
    """Pfade im Baum, die Windows als denselben Namen ansieht (Gross-/Kleinschreibung nach der NTFS-Tabelle, :func:`_namensschluessel`).

    UFS2 unterscheidet Gross und Klein (``A.bin`` und ``a.bin`` nebeneinander); NTFS bildet beide auf eine Datei ab, und das Entpacken
    schriebe die zweite ueber die erste. Nicht auf Windows: leere Liste. Jeder Fund ist ``"a.bin / A.bin"`` (die Schreibweisen).
    """
    if windows is None:
        windows = unter_windows()
    if not windows:
        return []
    gruppen: "dict[str | tuple[int, ...], dict[str, None]]" = {}
    for pfad in [*baum.ordner, *(e.rel for e in baum.dateien)]:
        if pfad:
            gruppen.setdefault(_namensschluessel(pfad), {}).setdefault(pfad)
    return [" / ".join(schreibweisen) for schreibweisen in gruppen.values() if len(schreibweisen) > 1]


def namenskollisionen_pfade(pfade: "list[str]", *, windows: "bool | None" = None) -> list[str]:
    """Wie :func:`namenskollisionen`, fuer eine Liste von Pfaden (mit ``/``) - und ein Punkt oder Leerzeichen am Ende eines Namens zaehlt
    nicht mit, weil Windows ihn beim Anlegen still entfernt (``a``, ``a.``, ``a `` und ``A`` sind dort eine Datei).

    08.12.2026 (gp5 F1-3): Das exFAT-Entpacken mit MkPFS ueberschrieb solche Namen still (keine Fehlermeldung, eine Datei im Ziel).
    Nicht auf Windows: leere Liste (wie :func:`namenskollisionen`).
    """
    if windows is None:
        windows = unter_windows()
    if not windows:
        return []
    gruppen: "dict[str | tuple[int, ...], dict[str, None]]" = {}
    for pfad in pfade:
        if pfad:
            gleich = "/".join(teil.rstrip(" .") for teil in pfad.split("/"))
            gruppen.setdefault(_namensschluessel(gleich), {}).setdefault(pfad)
    return [" / ".join(schreibweisen) for schreibweisen in gruppen.values() if len(schreibweisen) > 1]


def namen_die_windows_kuerzt(pfade: "list[str]", *, windows: "bool | None" = None) -> list[str]:
    """Die Pfade, in denen ein Name mit Punkt oder Leerzeichen endet: Windows laesst das Zeichen beim Anlegen still fallen.

    Bis zum 30.12.2026 kam ein solches Abbild umbenannt im Ordner an, der Lauf meldete Erfolg und loeschte auf Wunsch die Quelle
    (Gesamtpruefung). Nicht auf Windows: leere Liste.
    """
    if not (unter_windows() if windows is None else windows):
        return []
    return [p for p in pfade if any(teil.rstrip(" .") != teil for teil in p.strip("/").split("/"))]


def unsichere_namen(baum: Ufs2Baum, *, windows: "bool | None" = None) -> list[str]:
    """Die Namen (Komponenten) im Baum, die :func:`name_unsicher` meldet - jeder Name einmal, in der Reihenfolge des Fundes.

    Geprueft werden Dateien, Ordner und Uebergangenes; ein Ordner mit unsicherem Namen zaehlt einmal, nicht fuer jede Datei darin.
    """
    gefunden: dict[str, None] = {}
    pfade = list(baum.ordner) + [e.rel for e in baum.dateien] + list(baum.uebersprungen)
    for pfad in pfade:
        for teil in pfad.split("/"):
            if name_unsicher(teil, windows=windows):
                gefunden.setdefault(teil)
    return list(gefunden)
