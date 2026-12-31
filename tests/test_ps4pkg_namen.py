# -*- coding: utf-8 -*-
"""Dateinamen eines PS4-Pakets vor dem Entpacken pruefen (``ps4pkg_namen``, Gesamtpruefung 30.12.2026).

``ps4_pkg_extract`` uebernimmt die Namen ungeprueft: Ein praepariertes Paket schrieb neben den Zielordner, und es hiess "fertig".
Die Pakete hier baut der Test selbst (Kopf, aeusseres PFS mit Signatur-Inodes und AES-XTS, PFSC, inneres PFS); ob das Modul echte
Pakete versteht, prueft ``EchtesPaketTests`` gegen OrbisPkgTool (nur Windows).
"""
from __future__ import annotations

import hashlib
import hmac
import os
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path
from unittest import mock

PROJEKT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJEKT))

import pruefumgebung                                        # noqa: E402
pruefumgebung.umlenken("ps4pkg_namen")

from cryptography.hazmat.primitives.ciphers import Cipher, algorithms, modes  # noqa: E402

from ps5_validator.utils import orbispkg, pkg_entpacken, ps4_abbild  # noqa: E402
from ps5_validator.utils import ps4pkg_aufgaben as au       # noqa: E402
from ps5_validator.utils import ps4pkg_namen as pn          # noqa: E402
from ps5_validator.utils.i18n import STRINGS                # noqa: E402

BLOCK = 0x1000
INHALT = b"EP0000-CUSA00001_00-TESTSPIEL0000001"


def _verzeichnis(eintraege) -> bytes:
    aus = b""
    for inode, typ, name in eintraege:
        schritt = (16 + len(name) + 8) // 8 * 8
        aus += struct.pack("<4I", inode, typ, len(name), schritt) + name.ljust(schritt - 16, b"\0")
    return aus


def pfs(baum, signiert: bool, modus: int = 0) -> bytes:
    """``baum``: Liste ``(Schalter, Daten)`` je Inode; Inode 0 ist die Wurzel. Jede Datei liegt am Stueck."""
    vor, groesse = (32, 0x2C8) if signiert else (0, 0xA8)
    tafeln = -(-len(baum) // (BLOCK // groesse))
    kopf = bytearray(BLOCK)
    struct.pack_into("<QQ", kopf, 0, 1, 20130315)
    struct.pack_into("<HHI", kopf, 0x1C, modus | (1 if signiert else 0), 0, BLOCK)
    struct.pack_into("<QQQQ", kopf, 0x30, len(baum), 0, tafeln, 0)
    kopf[0x370:0x380] = bytes(range(16))
    tafel, daten, naechster = bytearray(tafeln * BLOCK), bytearray(), 1 + tafeln
    for nummer, (schalter, inhalt) in enumerate(baum):
        bloecke = max(1, -(-len(inhalt) // BLOCK))
        inode = bytearray(groesse)
        struct.pack_into("<HHIqq", inode, 0, 0, 1, schalter, len(inhalt), len(inhalt))
        struct.pack_into("<I", inode, 0x60, bloecke)
        for i in range(12):
            struct.pack_into("<i", inode, 0x64 + i * (vor + 4) + vor, naechster if i == 0 else -1)
        je = BLOCK // groesse
        ab = nummer // je * BLOCK + nummer % je * groesse
        tafel[ab:ab + groesse] = inode
        daten += inhalt.ljust(bloecke * BLOCK, b"\0")
        naechster += bloecke
    return bytes(kopf + tafel + daten)


def pfsc(roh: bytes) -> bytes:
    bloecke = [roh[i:i + BLOCK] for i in range(0, len(roh), BLOCK)]
    gepackt = [min(zlib.compress(b), b, key=len) for b in bloecke]
    ab, tabelle = 0x400 + 8 * (len(bloecke) + 1), []
    for stueck in gepackt:
        tabelle.append(ab)
        ab += len(stueck)
    tabelle.append(ab)
    kopf = b"PFSC" + b"\0" * 12 + struct.pack("<4Q", BLOCK, 0x400, tabelle[0], len(roh))
    return kopf.ljust(0x400, b"\0") + struct.pack("<%dQ" % len(tabelle), *tabelle) + b"".join(gepackt)


def paket(namen, *, passcode: bytes = b"0" * 32, verschluesselt: bool = True) -> bytes:
    """Ein PS4-Paket, dessen Ordner ``uroot/daten`` die ``namen`` enthaelt."""
    innen = pfs([(0, _verzeichnis([(1, 2, b"flat_path_table"), (2, 3, b"uroot")])), (0, b"x"),
                 (0, _verzeichnis([(2, 4, b"."), (0, 5, b".."), (3, 3, b"daten"), (1, 2, b"eboot.bin")])),
                 (0, _verzeichnis([(1, 2, n) for n in namen]))], signiert=False)
    aussen = bytearray(pfs([(0, _verzeichnis([(2, 2, b"flat_path_table"), (1, 3, b"uroot")])),
                            (0, _verzeichnis([(3, 2, b"pfs_image.dat")])), (0, b"y"), (1, pfsc(innen))],
                           signiert=True, modus=4 if verschluesselt else 0))
    if verschluesselt:
        def _h(b):
            return hashlib.sha256(b).digest()
        ekpfs = _h(_h(struct.pack(">I", 1)) + _h(INHALT.ljust(48, b"\0")) + passcode)
        k = hmac.new(ekpfs, struct.pack("<I", 1) + bytes(range(16)), hashlib.sha256).digest()
        for ab in range(BLOCK, len(aussen), 0x1000):
            xts = Cipher(algorithms.AES(k[16:] + k[:16]), modes.XTS((ab // 0x1000).to_bytes(16, "little"))).encryptor()
            aussen[ab:ab + 0x1000] = xts.update(bytes(aussen[ab:ab + 0x1000]))
    kopf = bytearray(0x1000)
    kopf[:4] = b"\x7fCNT"
    kopf[0x40:0x64] = INHALT
    struct.pack_into(">QQ", kopf, 0x410, len(kopf), len(aussen))
    return bytes(kopf + aussen)


GUTE = [b"a.txt", b"..versteckt", b"mit punkt.", b"zwei..punkte", "\u00fc\u6f22.bin".encode()]


class _MitOrdner(unittest.TestCase):

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.tmp = Path(self._tmp.name)

    def _paket(self, namen, **kw) -> str:
        ziel = self.tmp / ("p%d.pkg" % len(list(self.tmp.iterdir())))
        ziel.write_bytes(paket(namen, **kw))
        return str(ziel)


class NamenTests(_MitOrdner):

    def test_die_namen_kommen_vollstaendig(self) -> None:
        for verschluesselt in (True, False):
            with self.subTest(verschluesselt=verschluesselt):
                pfad = self._paket(GUTE, verschluesselt=verschluesselt)
                self.assertEqual(sorted(["flat_path_table", "uroot", "uroot/daten", "uroot/eboot.bin"]
                                        + ["uroot/daten/" + n.decode() for n in GUTE]), sorted(pn.namen(pfad)))
                for windows in (True, False):
                    self.assertEqual((pn.GUT, ""), pn.pruefen(pfad, windows))

    def test_ein_ordner_ueber_viele_bloecke(self) -> None:
        """Am Stueck abgelegt und mehr als ein Block - der letzte Eintrag zaehlt wie der erste."""
        viele = [b"datei_%05d.bin" % i for i in range(2000)] + [b"../weg"]
        self.assertEqual((pn.UNSICHER, "uroot/daten/../weg"), pn.pruefen(self._paket(viele), False))

    def test_namen_die_herausfuehren(self) -> None:
        for name, unter_linux in ((b"..", True), (b".", True), (b"../x", True), (b"/etc/x", True), (b"a/b", True), (b"", True),
                                  (b"..\\..\\x", False), (b"C:\\x", False), (b"C:x", False), (b"eboot:strom", False),
                                  (b".. ", False), (b"...", False)):
            with self.subTest(name=name):
                pfad = self._paket([b"gut.txt", name])
                self.assertEqual(pn.UNSICHER, pn.pruefen(pfad, True)[0])
                self.assertEqual(pn.UNSICHER if unter_linux else pn.GUT, pn.pruefen(pfad, False)[0])

    def test_unlesbares_ist_kein_absturz(self) -> None:
        ganz = paket(GUTE)
        faelle = {"leer": b"", "kein Paket": b"\x7fFIH" + b"\0" * 0x2000, "abgeschnitten": ganz[:len(ganz) // 2],
                  "Muell": ganz[:0x2000] + os.urandom(len(ganz) - 0x2000)}
        for name, daten in faelle.items():
            with self.subTest(fall=name):
                pfad = self.tmp / "kaputt.pkg"
                pfad.write_bytes(daten)
                self.assertEqual(pn.UNLESBAR, pn.pruefen(str(pfad))[0])
        self.assertEqual(pn.UNLESBAR, pn.pruefen(self._paket(GUTE, passcode=b"A" * 32))[0])
        self.assertEqual(pn.UNLESBAR, pn.pruefen(str(self.tmp / "fehlt.pkg"))[0])

    def test_ein_ordner_der_sich_selbst_enthaelt_endet(self) -> None:
        kreis = pfs([(0, _verzeichnis([(0, 3, b"uroot")]))], signiert=False)
        aussen = pfs([(0, _verzeichnis([(1, 3, b"uroot")])), (0, _verzeichnis([(2, 2, b"pfs_image.dat")])), (0, kreis)], signiert=True)
        kopf = bytearray(0x1000)
        kopf[:4] = b"\x7fCNT"
        struct.pack_into(">QQ", kopf, 0x410, len(kopf), len(aussen))
        pfad = self.tmp / "kreis.pkg"
        pfad.write_bytes(bytes(kopf) + aussen)
        self.assertEqual((pn.UNLESBAR, "zu viele Eintraege"), pn.pruefen(str(pfad)))


class EinbauTests(_MitOrdner):
    """Beide Wege zum alten Entpacker fragen vorher nach."""

    def test_das_entpackfenster_startet_den_entpacker_gar_nicht(self) -> None:
        ereignisse = []
        with mock.patch.object(pkg_entpacken.subprocess, "Popen") as popen:
            erg = pkg_entpacken.entpacken("entpacker", self._paket([b"../x"]), str(self.tmp / "z"), fortschritt=ereignisse.append)
        popen.assert_not_called()
        self.assertEqual((False, "unsicherer_name", "uroot/daten/../x"), (erg["ok"], erg["grund"], erg["name"]))
        self.assertFalse((self.tmp / "z.partial").exists())
        self.assertEqual([], ereignisse)

    def test_ungepruefte_namen_werden_gesagt_und_es_geht_weiter(self) -> None:
        ereignisse = []
        with mock.patch.object(pkg_entpacken.subprocess, "Popen", side_effect=RuntimeError("gestartet")):
            with self.assertRaisesRegex(RuntimeError, "gestartet"):
                pkg_entpacken.entpacken("entpacker", self._paket(GUTE, passcode=b"A" * 32), str(self.tmp / "z"),
                                        fortschritt=ereignisse.append)
        self.assertEqual(["namen_ungeprueft"], [e["event"] for e in ereignisse])

    def _abbild(self, daten: bytes) -> "tuple[list, list]":
        pfad = self.tmp / "spiel.pkg"
        pfad.write_bytes(daten)
        eintrag = mock.Mock(pfad=str(pfad), groesse=len(daten), app_ver="01.00", datei="spiel.pkg")
        spiel = ps4_abbild.Spiel(title_id="CUSA00001", titel="Test", basen=[eintrag], basis=eintrag)
        befehle, zeilen = [], []
        aufgabe = au.Aufgabe(1, "abbild", "Test")
        with mock.patch.object(aufgabe, "schreiben", zeilen.append):
            ps4_abbild.arbeit_abbild(aufgabe, spiel, str(self.tmp / "ziel"), "ffpfsc", lambda k, **w: STRINGS[k]["de"].format(**w),
                                     arbeitsordner=str(self.tmp / "a"), engine_orbis=False,
                                     lauf=lambda befehl, **_kw: (befehle.append(befehl), (0, []))[1])
        return befehle, zeilen

    def test_der_abbildbau_ohne_orbispkgtool_lehnt_das_paket_ab(self) -> None:
        with self.assertRaises(au.AufgabeFehler) as f:
            self._abbild(paket([b"../x"]))
        self.assertEqual("unsicherer_name", f.exception.schluessel)
        self.assertEqual({"datei": "spiel.pkg", "name": "uroot/daten/../x"}, f.exception.werte)
        text = STRINGS["ps4ota.fehler_unsicherer_name"]
        for sprache in ("de", "en", "es", "it", "fr"):
            self.assertIn("spiel.pkg", text[sprache].format(**f.exception.werte))

    def test_der_abbildbau_mit_gutem_und_mit_unlesbarem_paket(self) -> None:
        for daten, hinweis in ((paket(GUTE), False), (paket(GUTE, passcode=b"A" * 32), True)):
            with self.subTest(hinweis=hinweis):
                befehle, zeilen = self._abbild(daten)
                self.assertEqual(1, len(befehle))
                self.assertEqual(hinweis, any("nicht prüfen" in z for z in zeilen), zeilen)


@unittest.skipUnless(orbispkg.verfuegbar(), "OrbisPkgTool fehlt")
class EchtesPaketTests(_MitOrdner):

    def test_die_liste_gleicht_der_von_orbispkgtool(self) -> None:
        import test_ps4_abbild
        quelle = self.tmp / "spiel"
        for pfad, daten in (("eboot.bin", b"\x7fELF" + b"E" * 5000), ("daten/tief/a.txt", b"A" * 70000), ("daten/leer.bin", b""),
                            ("sce_sys/param.sfo", test_ps4_abbild._sfo({
                                "APP_VER": "01.00", "CATEGORY": "gd", "CONTENT_ID": INHALT.decode(), "TITLE": "Test",
                                "TITLE_ID": "CUSA00001", "VERSION": "01.00"}))):
            (quelle / pfad).parent.mkdir(parents=True, exist_ok=True)
            (quelle / pfad).write_bytes(daten)
        gp4, ziel = str(self.tmp / "p.gp4"), str(self.tmp / "echt.pkg")
        orbispkg.projekt_erzeugen(str(quelle), gp4)
        self.assertTrue(orbispkg.bauen(gp4, str(quelle), ziel).ok)
        soll = {e.pfad.replace("\\", "/").split("Image0/", 1)[1] for e in orbispkg.liste(ziel) if "Image0/" in e.pfad.replace("\\", "/")}
        self.assertIn("daten/tief/a.txt", soll)
        self.assertEqual(soll, {n[len("uroot/"):] for n in pn.namen(ziel) if n.startswith("uroot/")})
        self.assertEqual((pn.GUT, ""), pn.pruefen(ziel))


if __name__ == "__main__":
    unittest.main()
