# -*- coding: utf-8 -*-
"""Liest die Dateinamen eines PS4-Pakets, ohne es zu entpacken - und sagt, ob einer aus dem Zielordner herausfuehrt.

Warum: ``ps4_pkg_extract`` (der Entpacker ohne OrbisPkgTool, unter Linux und macOS der einzige) uebernimmt die Namen aus dem
Paket ungeprueft. Ein praepariertes Paket mit ``../../x``, ``..\\..\\x`` oder ``C:\\x`` schreibt damit neben den Zielordner, und der
Entpacker meldet Erfolg (Gesamtpruefung 30.12.2026, gemessen unter Windows). OrbisPkgTool laesst solche Namen aus.

Gelesen werden nur Verzeichnisse: Paketkopf -> aeusseres PFS (AES-XTS) -> ``pfs_image.dat`` (PFSC) -> inneres PFS. An drei echten
Paketen (59-158 MB, je unter 0,1 s) stimmt die Liste mit der von OrbisPkgTool ueberein. Der Schluessel gilt fuer den ueblichen
Passcode aus 32 Nullen; Pakete mit eigenem Passcode sind ``unlesbar`` - der Entpacker kann sie trotzdem, der Aufrufer sagt dann, dass
die Namen ungeprueft sind.
"""
from __future__ import annotations

import hashlib
import hmac
import os
import struct
import zlib
from typing import Any, BinaryIO, Callable, Iterator

GUT, UNSICHER, UNLESBAR = "", "unsicher", "unlesbar"

_PFS_MAGIE = 20130315
_SEKTOR = 0x1000
_TYP_DATEI, _TYP_ORDNER = 2, 3
#: Grenzen gegen kaputte oder praeparierte Pakete - weit ueber allem, was ein Spiel hat.
_MAX_EINTRAEGE = 2_000_000
_MAX_TIEFE = 64

_Lesen = Callable[[int, int], bytes]


class NamenFehler(ValueError):
    """Die Namen liessen sich nicht lesen (kein PS4-Paket, eigener Passcode, kaputt)."""


def unsicherer_name(name: str, windows: "bool | None" = None) -> bool:
    """``True``, wenn ein einzelner Datei- oder Ordnername aus seinem Ordner herausfuehren kann.

    Ein Name in einem PFS-Verzeichnis ist genau eine Pfadstufe: Ein ``/`` darin gibt es nicht. ``\\`` und ``:`` sind nur unter
    Windows Trennzeichen (Laufwerk, Datenstrom); dort fallen ausserdem Punkte und Leerzeichen am Ende weg (``.. `` wird ``..``).
    """
    if windows is None:
        windows = os.name == "nt"
    if not name or "/" in name or "\0" in name or name in (".", ".."):
        return True
    return windows and ("\\" in name or ":" in name or not name.rstrip(". "))


class _Aussen:
    """Das aeussere, verschluesselte PFS eines Pakets als Bytefolge."""

    def __init__(self, datei: BinaryIO) -> None:
        self._datei = datei
        kopf = self._roh(0, 0x440)
        if kopf[:4] != b"\x7fCNT":
            raise NamenFehler("kein PS4-Paket")
        self._ab = struct.unpack_from(">Q", kopf, 0x410)[0]
        if not self._ab:
            raise NamenFehler("ohne Dateisystem")
        start = self._roh(self._ab, 0x400)
        self._verschluesselt = struct.unpack_from("<H", start, 0x1C)[0] & 4
        self._block = struct.unpack_from("<I", start, 0x20)[0]

        def _h(b: bytes) -> bytes:
            return hashlib.sha256(b).digest()

        inhalt = kopf[0x40:0x64].rstrip(b"\0").ljust(48, b"\0")
        ekpfs = _h(_h(struct.pack(">I", 1)) + _h(inhalt) + b"0" * 32)
        schluessel = hmac.new(ekpfs, struct.pack("<I", 1) + start[0x370:0x380], hashlib.sha256).digest()
        self._xts = schluessel[16:] + schluessel[:16]

    def _roh(self, ab: int, laenge: int) -> bytes:
        self._datei.seek(ab)
        daten = self._datei.read(laenge)
        if len(daten) != laenge:
            raise NamenFehler("Paket endet zu frueh")
        return daten

    def lesen(self, ab: int, laenge: int) -> bytes:
        if not self._verschluesselt or ab < self._block:        # der Kopfblock ist nie verschluesselt
            return self._roh(self._ab + ab, laenge)
        from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes  # noqa: PLC0415 - nur hier
        anfang = ab // _SEKTOR * _SEKTOR
        ende = -(-(ab + laenge) // _SEKTOR) * _SEKTOR
        roh, klar = self._roh(self._ab + anfang, ende - anfang), bytearray()
        for i in range(0, len(roh), _SEKTOR):
            nummer = ((anfang + i) // _SEKTOR).to_bytes(16, "little")
            klar += Cipher(algorithms.AES(self._xts), modes.XTS(nummer)).decryptor().update(roh[i:i + _SEKTOR])
        return bytes(klar[ab - anfang:ab - anfang + laenge])


class _Pfsc:
    """Eine PFSC-gepackte Datei als entpackte Bytefolge."""

    def __init__(self, lesen: _Lesen) -> None:
        self._lesen = lesen
        kopf = lesen(0, 0x30)
        if kopf[:4] != b"PFSC":
            raise NamenFehler("pfs_image.dat ohne PFSC")
        self._block, self._tabelle = struct.unpack_from("<QQ", kopf, 0x10)
        if not 0x1000 <= self._block <= 0x100000:
            raise NamenFehler("PFSC-Blockgroesse")
        self._merken: dict[int, bytes] = {}

    def lesen(self, ab: int, laenge: int) -> bytes:
        aus = bytearray()
        while laenge > 0:
            nummer, weg = divmod(ab, self._block)
            stueck = self._einer(nummer)[weg:weg + laenge]
            if not stueck:
                raise NamenFehler("PFSC-Block zu kurz")
            aus += stueck
            ab += len(stueck)
            laenge -= len(stueck)
        return bytes(aus)

    def _einer(self, nummer: int) -> bytes:
        if nummer not in self._merken:
            anfang, ende = struct.unpack("<QQ", self._lesen(self._tabelle + 8 * nummer, 16))
            if not 0 < ende - anfang <= self._block:
                raise NamenFehler("PFSC-Blocktabelle")
            daten = self._lesen(anfang, ende - anfang)
            if len(daten) < self._block:
                daten = zlib.decompressobj().decompress(daten, self._block)
            if len(self._merken) >= 64:
                self._merken.clear()
            self._merken[nummer] = daten
        return self._merken[nummer]


class _Pfs:
    """Verzeichnisse eines PFS (32-Bit-Inodes, mit oder ohne Signaturen)."""

    def __init__(self, lesen: _Lesen) -> None:
        self._lesen = lesen
        kopf = lesen(0, 0x400)
        if struct.unpack_from("<Q", kopf, 8)[0] != _PFS_MAGIE:
            raise NamenFehler("kein PFS")
        modus, self.block = struct.unpack_from("<H2xI", kopf, 0x1C)
        if modus & 2:
            raise NamenFehler("64-Bit-Inodes")
        if not 0x1000 <= self.block <= 0x100000:
            raise NamenFehler("Blockgroesse")
        self.wurzel = struct.unpack_from("<Q", kopf, 0x48)[0]
        # Je Zeiger 4 Bytes, in signierten Abbildern mit einer 32-Byte-Signatur davor.
        self._vor = 32 if modus & 1 else 0
        self._inode = 0x2C8 if modus & 1 else 0xA8
        self._tafeln: dict[int, bytes] = {}

    def _zeiger(self, daten: bytes, ab: int, nummer: int) -> int:
        return struct.unpack_from("<i", daten, ab + nummer * (self._vor + 4) + self._vor)[0]

    def inode(self, nummer: int) -> "tuple[int, int, bytes]":
        """``(Schalter, Bloecke, Rohbytes)``."""
        je_block = self.block // self._inode
        tafel, stelle = 1 + nummer // je_block, nummer % je_block * self._inode
        if tafel not in self._tafeln:
            self._tafeln[tafel] = self._lesen(tafel * self.block, self.block)
        roh = self._tafeln[tafel][stelle:stelle + self._inode]
        return struct.unpack_from("<I", roh, 4)[0], struct.unpack_from("<I", roh, 0x60)[0], roh

    def bloecke(self, nummer: int) -> list[int]:
        _schalter, anzahl, roh = self.inode(nummer)
        if anzahl > _MAX_EINTRAEGE:
            raise NamenFehler("Verzeichnis zu gross")
        direkt = [self._zeiger(roh, 0x64, i) for i in range(12)]
        if anzahl > 1 and direkt[1] == -1:                      # am Stueck abgelegt
            return [direkt[0] + i for i in range(anzahl)]
        if anzahl <= 12:
            return direkt[:anzahl]
        je_block = self.block // (self._vor + 4)
        if anzahl > 12 + je_block:
            raise NamenFehler("Verzeichnis zu gross")
        weitere = self._lesen(self._zeiger(roh, 0x64, 12) * self.block, self.block)
        return direkt + [self._zeiger(weitere, 0, i) for i in range(anzahl - 12)]

    def eintraege(self, nummer: int) -> "Iterator[tuple[int, int, str]]":
        """``(Inode, Typ, Name)`` je Datei und Ordner; ``.`` und ``..`` haben eigene Typen und fehlen hier."""
        for block in self.bloecke(nummer):
            daten, ab = self._lesen(block * self.block, self.block), 0
            while ab + 16 <= len(daten):
                inode, typ, laenge, schritt = struct.unpack_from("<4I", daten, ab)
                if schritt == 0:
                    break
                if schritt < 16 or laenge > schritt - 16 or ab + schritt > len(daten):
                    raise NamenFehler("Verzeichniseintrag")
                if typ in (_TYP_DATEI, _TYP_ORDNER):
                    yield inode, typ, daten[ab + 16:ab + 16 + laenge].decode("utf-8", "replace")
                ab += schritt


def _inneres(aussen: _Pfs, lesen: _Lesen) -> _Pfs:
    for wurzel_inode, _typ, name in aussen.eintraege(aussen.wurzel):
        if name != "uroot":
            continue
        for inode, _t, datei in aussen.eintraege(wurzel_inode):
            if datei != "pfs_image.dat":
                continue
            schalter, _anzahl, _roh = aussen.inode(inode)
            bloecke = aussen.bloecke(inode)
            if not bloecke or bloecke[-1] != bloecke[0] + len(bloecke) - 1:
                raise NamenFehler("pfs_image.dat nicht am Stueck")
            basis = bloecke[0] * aussen.block

            def _ab(ab: int, laenge: int, basis: int = basis) -> bytes:
                return lesen(basis + ab, laenge)

            return _Pfs(_Pfsc(_ab).lesen if schalter & 1 else _ab)
    raise NamenFehler("ohne pfs_image.dat")


def _alle(paket: str) -> "Iterator[tuple[str, str]]":
    """``(Pfad, letzter Name)`` je Datei und Ordner des Spiels."""
    with open(paket, "rb") as datei:
        aussen = _Aussen(datei)
        innen = _inneres(_Pfs(aussen.lesen), aussen.lesen)
        stapel, gesehen = [(innen.wurzel, "", 0)], 0
        while stapel:
            nummer, vorn, tiefe = stapel.pop()
            for inode, typ, name in innen.eintraege(nummer):
                gesehen += 1
                if gesehen > _MAX_EINTRAEGE or tiefe > _MAX_TIEFE:
                    raise NamenFehler("zu viele Eintraege")
                yield vorn + name, name
                if typ == _TYP_ORDNER:
                    stapel.append((inode, vorn + name + "/", tiefe + 1))


def namen(paket: str) -> list[str]:
    """Alle Pfade im Paket mit ``/``, die Spieldateien unter ``uroot/``.

    Raises:
        NamenFehler: Die Namen liessen sich nicht lesen.
    """
    return [pfad for pfad, _name in _lesend(_alle(paket))]


def _lesend(folge: "Iterator[Any]") -> "Iterator[Any]":
    try:
        yield from folge
    except NamenFehler:
        raise
    except (OSError, struct.error, zlib.error, ValueError, OverflowError) as exc:
        raise NamenFehler(str(exc) or type(exc).__name__) from exc


def pruefen(paket: str, windows: "bool | None" = None) -> "tuple[str, str]":
    """``(GUT, "")``, ``(UNSICHER, Pfad)`` oder ``(UNLESBAR, Grund)``."""
    try:
        for pfad, name in _lesend(_alle(paket)):
            if unsicherer_name(name, windows):
                return UNSICHER, pfad
    except NamenFehler as exc:
        return UNLESBAR, str(exc)
    return GUT, ""
