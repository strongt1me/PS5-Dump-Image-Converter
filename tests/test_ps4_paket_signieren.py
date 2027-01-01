# -*- coding: utf-8 -*-
"""PS4-Pakete von Dump Forge: einfache ELF darin nachtraeglich signieren (``ps4_paket_signieren``, seit 25.12.2026).

Dump Forge bis 0.7.2 signierte nur die Programme von PS5-Spielen (seit 0.7.3 auch PS4); ein PS4-Paket mit einer einfachen ELF startet nicht (CE-100008-9).
Geprueft werden die reinen Teile, der Ablauf mit ersetztem Forge, der Weg im Hauptmodul (Aufgaben 5 und 6) und - wo eine Befehlszeile
beiliegt - Ende zu Ende mit dem echten ``ps5-dump-forge``: aus Ordner und jedem Abbildformat, das Paket danach wieder entpackt.
"""
from __future__ import annotations

import json
import os
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

PROJEKT = Path(__file__).resolve().parent.parent
TESTS = Path(__file__).resolve().parent
for _pfad in (str(PROJEKT), str(TESTS)):
    if _pfad not in sys.path:
        sys.path.insert(0, _pfad)

import pruefumgebung                                        # noqa: E402
pruefumgebung.umlenken("ps4sign")

from ps5_validator.utils import abbild_pruefen, pkg_entpacken, pkg_quelle, ps4pkg_bibliothek  # noqa: E402
from ps5_validator.utils import fake_signieren as fs         # noqa: E402
from ps5_validator.utils import forge_cli as fc              # noqa: E402
from ps5_validator.utils import ps4_paket_signieren as ps    # noqa: E402
from ps5_validator.utils import ps5_backport as bp           # noqa: E402
from ps5_validator.utils import ps5_pkg_werkzeug as wz       # noqa: E402
from ps5_validator.utils import spielbaum                    # noqa: E402
from ps5_validator.utils.i18n import STRINGS, translate                 # noqa: E402
from test_backport import baue_elf                           # noqa: E402
from test_pkg_quelle import ps4_paket                        # noqa: E402
from test_ps4pkg_bibliothek import sfo_bauen                 # noqa: E402

_EXE = fc.werkzeug_suchen([str(PROJEKT)])


def _elf(e_type: int) -> bytes:
    daten = bytearray(baue_elf(ps5_sdk=0, ps4_sdk=0x07008001, plattform="ps4"))
    struct.pack_into("<H", daten, 0x10, e_type)
    return bytes(daten)


def _spiel(ordner: Path) -> "dict[str, bytes]":
    """Ein kleines PS4-Spiel mit jeder Sorte: alle drei ELF-Typen, Kopie eines Dumpers, eigene Dateien unter ``decrypted/``."""
    dateien = {
        "sce_sys/param.sfo": sfo_bauen({"TITLE_ID": "CUSA00001", "CATEGORY": "gd", "TITLE": "Probe", "APP_VER": "01.00",
                                        "VERSION": "01.00", "CONTENT_ID": "UP0000-CUSA00001_00-PROBE00000000000"}),
        "eboot.bin": _elf(0xFE00),
        "programm.elf": _elf(0xFE10),
        "sce_module/libc.prx": _elf(0xFE18),
        "sce_module/tief/zwei.prx": _elf(0xFE18),
        "sce_module/fertig.prx": bp.elf_signieren(_elf(0xFE18)),
        "decrypted/eboot.bin": _elf(0xFE00),                   # Gegenstueck da: Kopie des Dumpers
        "decrypted/eigen.prx": _elf(0xFE18),                   # ohne Gegenstueck: gehoert zum Spiel
        "decrypted/level.dat": b"eigen" * 99,
        "data/a.dat": bytes(range(256)) * 1200,
    }
    for rel, daten in dateien.items():
        ziel = ordner.joinpath(*rel.split("/"))
        ziel.parent.mkdir(parents=True, exist_ok=True)
        ziel.write_bytes(daten)
    return dateien


def _playgo_ps4(chunks: int) -> bytes:
    """Eine ``playgo-chunk.dat`` der PS4 (``plgo``) mit so vielen Chunks und einem Szenario, nach dem Aufbau aus Forges Quelltext."""
    namen = [b"Chunk #%d\0" % i for i in range(chunks)]
    saetze = b"".join(struct.pack("<B1xB11xHQII", 0x80, 3, 1, (1 << 64) - 1, i * 2, sum(map(len, namen[:i]))) for i in range(chunks))
    nummern = b"".join(struct.pack("<H", i) for i in range(chunks))
    lagen = b"".join(struct.pack("<QQ", i << 16, 1 << 16) for i in range(chunks))
    szenario = struct.pack("<B19xHHII", 1, chunks, chunks, 0, 0)
    daten = bytearray(0x100)
    daten[0:4] = b"plgo"
    struct.pack_into("<HHHH", daten, 8, 1, chunks, chunks, 1)
    struct.pack_into("<H", daten, 0x16, 1)
    daten[0x20:0x40] = b"\xff" * 32
    daten[0x40:0x64] = b"UP0000-CUSA00001_00-PROBE00000000000"
    for platz, teil in ((0, saetze), (1, nummern), (2, b"".join(namen)), (3, lagen), (7, lagen), (4, szenario), (5, nummern),
                        (6, b"Scenario #0\0")):
        daten += bytes(-len(daten) % 16)
        struct.pack_into("<II", daten, 0xC0 + 8 * platz, len(daten), len(teil))
        daten += teil
    daten += bytes(-len(daten) % 16)
    struct.pack_into("<I", daten, 0x10, len(daten))
    return bytes(daten)


PROGRAMME = ["decrypted/eigen.prx", "eboot.bin", "programm.elf", "sce_module/libc.prx", "sce_module/tief/zwei.prx"]


class ReineTeileTests(unittest.TestCase):

    def test_die_loeschliste_nimmt_ganze_ordner_nur_wenn_nichts_bleibt(self) -> None:
        vorhanden = ["eboot.bin", "decrypted/eboot.bin", "decrypted/m/a.prx", "decrypted/m/b.prx", "decrypted/n/c.prx"]
        self.assertEqual(["decrypted"], ps.loeschliste(vorhanden[1:], vorhanden))
        self.assertEqual(["decrypted/eboot.bin", "decrypted/m"], ps.loeschliste(vorhanden[1:4], vorhanden))
        self.assertEqual(["decrypted/m/a.prx"], ps.loeschliste(["decrypted/m/a.prx"], vorhanden))
        self.assertEqual([], ps.loeschliste([], vorhanden))

    def test_nur_ein_ps4_paket_zaehlt(self) -> None:
        with tempfile.TemporaryDirectory() as t:
            datei = Path(t) / "x.pkg"
            for anfang, soll in ((b"\x7fCNT" + bytes(60), True), (b"\x7fFIH" + bytes(60), False), (b"\x7fLIH", False), (b"", False)):
                with self.subTest(anfang=anfang[:4]):
                    datei.write_bytes(anfang)
                    self.assertIs(soll, ps.ist_ps4_datei(str(datei)))
            self.assertFalse(ps.ist_ps4_datei(str(Path(t) / "fehlt.pkg")))

    def test_im_baum_gelten_dieselben_regeln_wie_im_ordner(self) -> None:
        with tempfile.TemporaryDirectory() as t:
            _spiel(Path(t))
            with spielbaum.OrdnerBaum(t) as baum:
                programme, kopien = ps.unsignierte_im_baum(baum.dateien())
            self.assertEqual(PROGRAMME, sorted(programme))
            self.assertEqual({"decrypted/eboot.bin"}, kopien)
            self.assertEqual(sorted(fs.unsignierte_finden(t)), sorted(programme))


def _sfo(**anders) -> bytes:
    werte = {"TITLE_ID": "CUSA00001", "CATEGORY": "gd", "TITLE": "Probe", "APP_VER": "01.00", "VERSION": "01.00",
             "CONTENT_ID": "UP0000-CUSA00001_00-PROBE00000000000"}
    return sfo_bauen({**werte, **anders})


class KennungsTests(unittest.TestCase):
    """``falsche_kennungen``: vor dem Bau eines PS4-Pakets, aus dem Ordner oder dem Abbild."""

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.quelle = Path(tmp.name) / "Spiel"
        _spiel(self.quelle)
        self.sys = self.quelle / "sce_sys"

    def test_ein_gesundes_spiel_hat_keinen_befund(self) -> None:
        self.assertEqual([], ps.falsche_kennungen(str(self.quelle)))

    def test_die_falsche_version_faellt_auf_nur_die_quelle_wird_gelesen(self) -> None:
        (self.sys / "param.sfo").write_bytes(_sfo(APP_VER="1.14"))
        vorher = {p: p.read_bytes() for p in self.quelle.rglob("*") if p.is_file()}
        self.assertEqual([("APP_VER", "1.14", "01.00")], ps.falsche_kennungen(str(self.quelle)))
        self.assertEqual(vorher, {p: p.read_bytes() for p in self.quelle.rglob("*") if p.is_file()})

    def test_nur_was_ein_ps4_paket_wird_zaehlt(self) -> None:
        """An Dump Forge 0.7.2 gemessen: Eine PPSA-Kennung in der param.json macht ein PS5-Paket, alles andere ein PS4-Paket."""
        (self.sys / "param.sfo").write_bytes(_sfo(APP_VER="1.14"))
        inhalt = "UP0000-PPSA00001_00-0000000000000000"
        for text, ps4 in (('{"titleId": "PPSA00001"}', False), ('{"contentId": "%s"}' % inhalt, False),
                          ('{"titleId": "CUSA00001", "contentId": "%s"}' % inhalt, True), ('{"titleId": "LAPY20001"}', True),
                          ('{"titleId": "ppsa00001"}', True), ("{}", True), ("[]", True), ("{kaputt", True), ("", True)):
            with self.subTest(param_json=text):
                (self.sys / "param.json").write_text(text, encoding="utf-8")
                self.assertIs(ps4, bool(ps.falsche_kennungen(str(self.quelle))))

    def test_ohne_param_sfo_ist_es_kein_ps4_spiel(self) -> None:
        (self.sys / "param.sfo").unlink()
        self.assertEqual([], ps.falsche_kennungen(str(self.quelle)))
        self.assertEqual([], ps.falsche_kennungen(str(self.quelle / "fehlt.pkg")))

    def test_ein_unlesbares_paket_meldet_sich(self) -> None:
        paket = self.quelle / "x.pkg"
        paket.write_bytes(b"\x7fCNT" + bytes(5000))
        with self.assertRaises(ValueError):
            ps.falsche_kennungen(str(paket))


class AblaufTests(unittest.TestCase):
    """``nachtragen`` mit ersetztem ``inspect`` und ``edit``: Das Paket ist nur eine Attrappe mit der Kennung eines PS4-Pakets."""

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.t = Path(tmp.name)
        self.quelle = self.t / "Spiel"
        self.dateien = _spiel(self.quelle)
        self.paket = self.t / "aus" / "Spiel.pkg"
        self.paket.parent.mkdir()
        self.paket.write_bytes(b"\x7fCNT" + b"alt" * 20)
        self.drin = {rel: len(daten) for rel, daten in self.dateien.items()}
        self.edits: "list[list[str]]" = []

    def _lauf(self, *, edit_fehler: "Exception | None" = None, wirkt: bool = True, inspect_fehler: "Exception | None" = None, **kw):
        stand = dict(self.drin)

        def inspect(_werkzeug, pfad, **_kw):
            if inspect_fehler is not None:
                raise inspect_fehler
            liste = stand if pfad == str(self.paket) else self.neu
            return {"kind": "pkg", "ps4_kind": "app", "files": [{"path": p, "size": g} for p, g in liste.items()]}

        def ausfuehren(_werkzeug, argumente, ziel, **_kw):
            self.edits.append(argumente)
            if edit_fehler is not None:
                raise edit_fehler
            Path(ziel).write_bytes(b"\x7fCNTneu")
            self.neu = dict(stand)
            if wirkt:
                for i, teil in enumerate(argumente):
                    if teil == "--add":
                        von, _, nach = argumente[i + 1].rpartition(":")
                        for datei in ([Path(von)] if os.path.isfile(von) else [p for p in Path(von).rglob("*") if p.is_file()]):
                            rel = nach if os.path.isfile(von) else nach + "/" + datei.relative_to(von).as_posix()
                            self.neu[rel] = datei.stat().st_size
                    elif teil == "--delete":
                        weg = argumente[i + 1]
                        self.neu = {p: g for p, g in self.neu.items() if p != weg and not p.startswith(weg + "/")}
            return fc.ForgeBau(pfad=ziel)
        self.neu: "dict[str, int]" = {}
        with mock.patch.object(fc, "inspect_daten", side_effect=inspect), mock.patch.object(fc, "_ausfuehren", side_effect=ausfuehren):
            return ps.nachtragen("forge", str(self.paket), str(self.quelle), kraken="fast", **kw)

    def _keine_reste(self) -> None:
        self.assertEqual(["Spiel.pkg"], os.listdir(self.paket.parent), "der Arbeitsordner ist weg")

    def test_signiert_alles_und_nimmt_die_kopie_heraus(self) -> None:
        gemeldet = []
        erg = self._lauf(melden=lambda n, k: gemeldet.append((n, k)))
        self.assertEqual((PROGRAMME, ["decrypted/eboot.bin"], []), (erg.signiert, erg.weggelassen, erg.offen))
        self.assertEqual([(5, 1)], gemeldet)
        self.assertEqual(1, len(self.edits))
        edit = self.edits[0]
        self.assertEqual(["edit", str(self.paket)], edit[:2])
        self.assertEqual("decrypted/eboot.bin", edit[edit.index("--delete") + 1], "decrypted/ traegt noch eigene Dateien")
        self.assertEqual(1, edit.count("--delete"))
        self.assertIn("--rebuild", edit)
        self.assertEqual("fast", edit[edit.index("--kraken") + 1], "die Stufe des Baus, nicht Forges Vorgabe")
        self.assertEqual(b"\x7fCNTneu", self.paket.read_bytes())
        self.assertEqual(self.dateien, {p.relative_to(self.quelle).as_posix(): p.read_bytes()
                                        for p in self.quelle.rglob("*") if p.is_file()}, "die Quelle bleibt, wie sie war")
        self._keine_reste()

    def test_signiert_forge_eines_tages_selbst_ist_nichts_zu_tun(self) -> None:
        for rel in PROGRAMME:
            self.drin[rel] = len(bp.elf_signieren(self.dateien[rel]))
        del self.drin["decrypted/eboot.bin"]
        erg = self._lauf()
        self.assertEqual(ps.Nachtrag(), erg)
        self.assertEqual([], self.edits)

    def test_ein_ps5_paket_und_ein_paket_als_quelle_bleiben_unberuehrt(self) -> None:
        self.paket.write_bytes(b"\x7fFIH" + bytes(60))
        self.assertEqual(ps.Nachtrag(), self._lauf())
        self.paket.write_bytes(b"\x7fCNT" + bytes(60))
        self.quelle = self.t / "quelle.pkg"
        self.quelle.write_bytes(b"\x7fCNT" + bytes(60))
        self.assertEqual(ps.Nachtrag(), self._lauf())
        self.assertEqual([], self.edits)

    def test_scheitert_edit_bleibt_das_paket_und_alles_steht_offen_da(self) -> None:
        vorher = self.paket.read_bytes()
        for kw in ({"edit_fehler": wz.Fehler("kaputt")}, {"wirkt": False}):
            with self.subTest(**kw):
                erg = self._lauf(**kw)
                self.assertEqual(([], PROGRAMME, ["decrypted/eboot.bin"]), (erg.signiert, sorted(erg.offen), erg.kopien_bleiben))
                self.assertTrue(str(erg.grund))
                self.assertEqual(vorher, self.paket.read_bytes())
                self._keine_reste()

    def test_ist_das_paket_nicht_lesbar_steht_alles_offen_da(self) -> None:
        erg = self._lauf(inspect_fehler=wz.Fehler("kaputt"))
        self.assertEqual((PROGRAMME, "kaputt"), (erg.offen, str(erg.grund)))
        self.assertEqual([], self.edits)

    def test_ein_programm_das_sich_nicht_signieren_laesst_bleibt_offen_die_anderen_nicht(self) -> None:
        echt = bp.elf_signieren

        def signieren(daten):
            if len(daten) == len(self.dateien["eboot.bin"]) and daten[0x10:0x12] == b"\x00\xfe":
                raise bp.BackportFehler("geht nicht")
            return echt(daten)
        with mock.patch.object(bp, "elf_signieren", side_effect=signieren):
            erg = self._lauf()
        self.assertEqual((["eboot.bin"], [p for p in PROGRAMME if p != "eboot.bin"]), (erg.offen, erg.signiert))
        self.assertIn("geht nicht", erg.grund)

    def test_ohne_platz_wird_nichts_geschrieben(self) -> None:
        with mock.patch.object(ps.shutil, "disk_usage", return_value=SimpleNamespace(free=1000)):
            erg = self._lauf()
        self.assertEqual((1000, PROGRAMME), (erg.platz[1], erg.offen))
        self.assertGreater(erg.platz[0], ps.PLATZ_RESERVE)
        self.assertEqual([], self.edits)

    def test_eine_quelle_ohne_spiel_in_der_wurzel_heisst_ungeprueft_nie_in_ordnung(self) -> None:
        self.quelle = self.t / "leer"
        self.quelle.mkdir()
        (self.quelle / "CUSA00001.ffpkg").write_bytes(b"x" * 100)
        erg = self._lauf()
        self.assertTrue(erg.ungeprueft)
        self.quelle = self.t / "kaputt.ffpkg"
        self.quelle.write_bytes(b"x" * 100)
        erg = self._lauf()
        self.assertTrue(erg.ungeprueft and erg.grund)

    def test_kommt_das_signierte_paket_nicht_an_seinen_platz_steht_alles_offen_da(self) -> None:
        vorher = self.paket.read_bytes()
        with mock.patch.object(ps.os, "replace", side_effect=PermissionError(13, "gesperrt")):
            erg = self._lauf()
        self.assertEqual(([], PROGRAMME, ["decrypted/eboot.bin"]), (erg.signiert, sorted(erg.offen), erg.kopien_bleiben))
        self.assertIn("gesperrt", str(erg.grund))
        self.assertEqual(vorher, self.paket.read_bytes())
        self._keine_reste()

    def test_ein_abbruch_geht_durch_und_laesst_das_paket_stehen(self) -> None:
        vorher = self.paket.read_bytes()
        for kw in ({"abbruch": lambda: True}, {"edit_fehler": wz.Fehler("abgebrochen")}, {"inspect_fehler": wz.Fehler("abgebrochen")}):
            with self.subTest(fall=list(kw)):
                with self.assertRaises(wz.Fehler) as ctx:
                    self._lauf(**kw)
                self.assertEqual("abgebrochen", str(ctx.exception))
                self.assertEqual(vorher, self.paket.read_bytes())
                self._keine_reste()


try:
    import tkinter as tk
    _WURZEL = tk._default_root or tk.Tk()
    _WURZEL.withdraw()
    TK_DA = True
except Exception:   # noqa: BLE001 - keine Anzeige
    TK_DA = False
    _WURZEL = None


@unittest.skipUnless(TK_DA, "Keine Anzeige verfuegbar")
class HauptmodulTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls) -> None:
        import PS5ImageConverter_Pro_FINAL_revised as haupt
        cls.app = haupt.PS5ConverterGUI(_WURZEL)

    def setUp(self) -> None:
        self.app._current_language = "de"
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.t = Path(tmp.name)

    @staticmethod
    def _de(schluessel: str, **kw) -> str:
        return translate("de", schluessel, **kw)

    def _meldung(self, erg: ps.Nachtrag) -> "tuple[str, list[str]]":
        zeilen: "list[str]" = []

        def nachtragen(*_a, melden, **_kw):
            if erg.signiert or erg.weggelassen:
                melden(len(erg.signiert), len(erg.weggelassen))
            return erg
        with mock.patch.object(ps, "nachtragen", side_effect=nachtragen):
            return self.app._ps4_paket_nachsignieren("forge", "p.pkg", "q", kraken="fast", melden=zeilen.append), zeilen

    def test_was_getan_ist_steht_im_protokoll(self) -> None:
        warnung, zeilen = self._meldung(ps.Nachtrag(signiert=["eboot.bin", "a.prx"], weggelassen=["decrypted/eboot.bin"]))
        self.assertEqual("", warnung)
        self.assertEqual([self._de("ps4sign.start", count=2), self._de("ps4sign.start_kopien", count=1),
                          self._de("ps4sign.fertig", count=2, kopien=1)], zeilen)

    def test_was_unsigniert_bleibt_ist_eine_warnung(self) -> None:
        warnung, _ = self._meldung(ps.Nachtrag(offen=["eboot.bin"], grund="kaputt"))
        self.assertEqual(self._de("ps4sign.offen", count=1, beispiel="eboot.bin", grund="kaputt"), warnung)
        warnung, _ = self._meldung(ps.Nachtrag(offen=["eboot.bin"], platz=(5, 1)))
        self.assertIn("zu wenig Platz", warnung)
        warnung, _ = self._meldung(ps.Nachtrag(ungeprueft=True))
        self.assertIn(self._de("ps4sign.kein_spiel"), warnung)
        for text in (warnung,):
            self.assertTrue(text.startswith("⚠"))

    def test_bleibt_nur_eine_kopie_ist_es_ein_hinweis_keine_warnung(self) -> None:
        warnung, zeilen = self._meldung(ps.Nachtrag(kopien_bleiben=["decrypted/eboot.bin"], grund="kaputt"))
        self.assertEqual("", warnung)
        self.assertEqual([self._de("ps4sign.kopien_bleiben", count=1, grund="kaputt")], zeilen)

    def test_der_grund_nennt_jede_falsche_angabe(self) -> None:
        maengel = [("APP_VER", "1.14", "01.00"), ("TITLE_ID", None, "CUSA00000"), ("VERSION", "1\n" + "9" * 80, "01.00")]
        with mock.patch.object(ps, "falsche_kennungen", return_value=maengel):
            grund = self.app._ps4_kennung_grund("q")
        self.assertIn("APP_VER ist „1.14“ (richtige Form: 01.00); TITLE_ID fehlt (Form: CUSA00000); VERSION ist „1·9999", grund)
        self.assertNotIn("9" * 40, grund, "ein langer Wert wird gekuerzt")
        with mock.patch.object(ps, "falsche_kennungen", return_value=[("", None, "")]):
            self.assertIn(self._de("ps4sign.kennung_kaputt"), self.app._ps4_kennung_grund("q"))
        for sprache in ("de", "en", "es", "fr", "it"):
            self.app._current_language = sprache
            with mock.patch.object(ps, "falsche_kennungen", return_value=maengel):
                self.assertNotIn("{", self.app._ps4_kennung_grund("q"), sprache)

    def test_ohne_befund_und_bei_unlesbarer_quelle_geht_der_bau_weiter(self) -> None:
        with mock.patch.object(ps, "falsche_kennungen", return_value=[]):
            self.assertEqual("", self.app._ps4_kennung_grund("q"))
        for fehler in (OSError("weg"), ValueError("kaputt"), spielbaum.BaumFehler("kaputt")):
            with mock.patch.object(ps, "falsche_kennungen", side_effect=fehler), self.assertLogs(level="WARNING"):
                self.assertEqual("", self.app._ps4_kennung_grund("q"))

    def test_aufgaben_5_und_6_bauen_mit_falscher_kennung_nichts(self) -> None:
        """Vor jeder Rueckfrage: Weder Forge noch die Frage nach Sonys Metadaten kommt an die Reihe."""
        zeilen: "list[str]" = []
        with mock.patch.object(self.app, "_append_to_log", side_effect=zeilen.append), \
                mock.patch.object(self.app, "_ps4_kennung_grund", return_value="APP_VER falsch") as geprueft, \
                mock.patch.object(self.app, "_quellfakten_der_quelle") as fakten, \
                mock.patch.object(self.app, "_sony_metadaten_klaeren") as frage, mock.patch.object(self.app, "_forge_umwandeln") as bau:
            self.assertFalse(self.app._mode_zu_paket("C:/Spiel", "C:/Ziel"))
        geprueft.assert_called_once_with("C:/Spiel")
        for nicht in (fakten, frage, bau):
            nicht.assert_not_called()
        self.assertEqual([self._de("log.auto.0088", v0="APP_VER falsch")], zeilen)

    def test_faellt_es_erst_am_fertigen_paket_auf_kommt_es_nicht_ins_ziel(self) -> None:
        with mock.patch.object(self.app, "_ps4_kennung_grund", return_value="APP_VER falsch"):
            ok, gesehen, zeilen = self._umwandeln("pkg")
        self.assertEqual((False, []), (ok, gesehen))
        self.assertEqual([], os.listdir(self.t / "ziel"), "auch der Arbeitsordner ist weg")
        self.assertIn(self._de("log.auto.0088", v0="APP_VER falsch"), zeilen)

    def _umwandeln(self, format_: str, warnung: str = "") -> "tuple[bool, list, list[str]]":
        app, ziel, gesehen, zeilen = self.app, self.t / "ziel", [], []
        ziel.mkdir(exist_ok=True)

        def bauen(_exe, _quelle, ausgabe, **_kw):
            Path(ausgabe).write_bytes(b"\x7fCNT")
            return fc.ForgeBau(pfad=ausgabe)

        def nachsignieren(_exe, paket, quelle, **kw):
            gesehen.append((os.path.isfile(paket), os.path.dirname(paket) != str(ziel), quelle, kw["kraken"]))
            return warnung
        alt = app.is_running
        app.is_running = True
        self.addCleanup(setattr, app, "is_running", alt)
        with mock.patch.object(app, "_forge_befehlszeile", return_value="forge"), mock.patch.object(app, "progress_engine"), \
                mock.patch.object(app, "_append_to_log", side_effect=zeilen.append), mock.patch.object(fc, "bauen", side_effect=bauen), \
                mock.patch.object(app, "_forge_ng_nachsetzen"), \
                mock.patch.object(app, "_ps4_paket_nachsignieren", side_effect=nachsignieren):
            ok = app._forge_umwandeln(str(self.t / "Spiel"), str(ziel), "Spiel", format_)
        return ok, gesehen, zeilen

    def test_aufgaben_5_und_6_signieren_das_paket_vor_dem_ablegen(self) -> None:
        ok, gesehen, zeilen = self._umwandeln("pkg", warnung="⚠ etwas offen")
        self.assertTrue(ok)
        self.assertEqual(1, len(gesehen))
        self.assertEqual((True, True, str(self.t / "Spiel")), gesehen[0][:3], "noch im Arbeitsordner, mit der Quelle des Laufs")
        self.assertIn("⚠ etwas offen\n", zeilen)

    def test_die_abschlusspruefung_nimmt_ein_ps4_paket_an(self) -> None:
        """Bis 26.12.2026 galt nur die Kennung eines PS5-Pakets: Aufgabe 5 und 6 endeten mit "Fehler", das Paket lag fertig im Ziel."""
        paket = ps4_paket(self.t / "ps4.pkg")
        ganz = paket.read_bytes()
        pruefen = self.app._verify_output_artifact
        for aufgabe in ("batch_convert", "universal_convert"):
            with self.subTest(aufgabe=aufgabe):
                erg = pruefen(aufgabe, str(paket))
                self.assertEqual((True, "pkg-kopf", self._de("verify.pkg_ok_ps4")), (erg["ok"], erg["method"], erg["detail"]))
        for name, inhalt, teil in (("nur Kennung", ganz[:4], "Kennung fehlt"), ("abgeschnitten", ganz[:0x1100], ""),
                                   ("kein Paket", b"PK\x03\x04" + ganz[4:], self._de("verify.pkg_kein_kopf"))):
            with self.subTest(fall=name):
                paket.write_bytes(inhalt)
                erg = pruefen("universal_convert", str(paket))
                self.assertFalse(erg["ok"])
                self.assertIn(teil, erg["detail"])

    def test_ein_ps4_ordner_ohne_param_json_ist_fuer_ein_paket_vollstaendig(self) -> None:
        spiel = self.t / "Spiel"
        _spiel(spiel)

        def warnung(ziel: str) -> "list[str]":
            _fehler, warnungen = self.app._run_preflight_checks("universal_convert", str(spiel), str(self.t), target_type=ziel)
            return [w for w in warnungen if "Pflichtdateien" in w]
        self.assertEqual([], warnung("pkg"), "die param.json braucht das Spiel nur als Ordner oder Abbild")
        self.assertIn("sce_sys/param.json", "".join(warnung("ffpfsc")))
        (spiel / "eboot.bin").unlink()
        self.assertEqual([self._de("preflight.incomplete_dump", files="eboot.bin")], warnung("pkg"))

    def test_ein_ps5_ordner_ohne_param_json_bleibt_unvollstaendig(self) -> None:
        spiel = self.t / "PS5"
        (spiel / "sce_sys").mkdir(parents=True)
        (spiel / "eboot.bin").write_bytes(baue_elf(ps5_sdk=0x07000001, ps4_sdk=0, plattform="ps5"))
        _fehler, warnungen = self.app._run_preflight_checks("universal_convert", str(spiel), str(self.t), target_type="pkg")
        self.assertIn("sce_sys/param.json", "".join(w for w in warnungen if "Pflichtdateien" in w))

    def test_ein_abbild_als_ziel_wird_nicht_angefasst(self) -> None:
        ok, gesehen, _ = self._umwandeln("ffpkg")
        self.assertTrue(ok)
        self.assertEqual([], gesehen)


@unittest.skipUnless(_EXE, "fuer diese Plattform liegt keine Dump-Forge-Befehlszeile bei")
class EchteBefehlszeileTests(unittest.TestCase):
    """Ende zu Ende: Spiel -> (Abbild ->) Paket -> nachtragen -> wieder entpackt."""

    @classmethod
    def setUpClass(cls) -> None:
        tmp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(tmp.cleanup)
        cls.t = Path(tmp.name)
        cls.spiel = cls.t / "Spiel"
        cls.dateien = _spiel(cls.spiel)

    def _forge(self, *argumente: str) -> None:
        lauf = subprocess.run([_EXE, *argumente], capture_output=True, text=True, encoding="utf-8", errors="replace",
                              creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        self.assertEqual(0, lauf.returncode, lauf.stderr[-400:])

    def _entpacken(self, paket: Path, name: str) -> "dict[str, bytes]":
        aus = self.t / name
        self._forge("convert", str(paket), "--to", "folder", "-o", str(aus))
        return {p.relative_to(aus).as_posix(): p.read_bytes() for p in aus.rglob("*") if p.is_file()}

    def test_aus_ordner_und_jedem_abbild_ist_im_paket_nichts_unsigniert(self) -> None:
        soll = {rel: (bp.elf_signieren(daten) if rel in PROGRAMME else daten) for rel, daten in self.dateien.items()
                if rel not in ("decrypted/eboot.bin", "sce_sys/param.sfo")}         # die param.sfo schreibt Forge selbst neu
        faelle = (("Ordner", "", ""), ("exfat", "exfat", ""), ("ffpkg", "ffpkg", ""), ("ffpfs", "ffpfs", ""), ("ffpfsc", "ffpfsc", ""),
                  ("ffpfsc_exfat", "ffpfsc", "exfat"), ("ffpfsc_ffpfs", "ffpfsc", "ffpfs"))
        for name, art, innen in faelle:
            with self.subTest(quelle=name):
                quelle = self.spiel
                if art:
                    quelle = self.t / ("%s.%s" % (name, art))
                    self._forge("convert", str(self.spiel), "--to", art, *(("--inner", innen) if innen else ()), "-o", str(quelle))
                paket = self.t / ("p_%s" % name) / "Spiel.pkg"
                paket.parent.mkdir()
                fc.bauen(_EXE, str(quelle), str(paket), kraken="fast")
                # Seit 0.7.3 signiert Forge auch PS4-Programme selbst (gemessen 28.12.2026): Der eigene Schritt findet nichts mehr und
                # laesst das Paket, wie es ist. Bis 0.7.2 hat er hier alle Programme signiert.
                stand = (paket.stat().st_size, paket.stat().st_mtime_ns)
                self.assertEqual(ps.Nachtrag(), ps.nachtragen(_EXE, str(paket), str(quelle), kraken="fast"))
                self.assertEqual(stand, (paket.stat().st_size, paket.stat().st_mtime_ns), "nicht noch einmal geschrieben")
                drin = self._entpacken(paket, "aus_" + name)
                self.assertEqual([], [rel for rel, d in drin.items() if fs.ist_unsigniert(d[:0x12])])
                self.assertNotIn("decrypted/eboot.bin", drin)
                self.assertEqual([], [rel for rel, d in soll.items() if drin.get(rel) != d], "sonst ist alles wie im Spiel")
                self.assertEqual(["Spiel.pkg"], os.listdir(paket.parent))
                self.assertEqual([[], []], [ps.falsche_kennungen(str(quelle)), ps.falsche_kennungen(str(paket))])
        self.assertEqual(self.dateien, {p.relative_to(self.spiel).as_posix(): p.read_bytes()
                                        for p in self.spiel.rglob("*") if p.is_file()}, "die Quelle bleibt, wie sie war")

    def test_ein_ps4_paket_behaelt_playgo_teile_und_trophaeen(self) -> None:
        """Seit 0.7.4 (gemessen 01.01.2027): bis 0.7.3 trug das Paket immer einen Chunk und keine Trophaeen als Eintrag; eine Kopie, die
        ein Dumper als ``trophy00.trp`` danebenlegt, bleibt weg."""
        trophaee = b"\xDC\xA2\x4D\x00" + b"trophaeen" * 500
        for name, chunks, trp in (("ohne", 0, ("trophy00.trp",)), ("fuenf", 5, ("trophy00.trp",)),
                                  ("kopie", 5, ("trophy00.trp", "trophy01.trp"))):
            with self.subTest(fall=name):
                spiel = self.t / ("Teile_" + name)
                _spiel(spiel)
                (spiel / "sce_sys" / "trophy").mkdir()
                for datei in trp:
                    (spiel / "sce_sys" / "trophy" / datei).write_bytes(trophaee)
                (spiel / "sce_sys" / "npbind.dat").write_bytes(bytes(64) + b"NPWR01234_00" + bytes(64))
                if chunks:
                    (spiel / "sce_sys" / "playgo-chunk.dat").write_bytes(_playgo_ps4(chunks))
                zeilen: "list[str]" = []
                erg = fc.bauen(_EXE, str(spiel), str(self.t / ("teile_%s.pkg" % name)), zeile=zeilen.append)
                eintraege = {e["kennung"]: e for e in ps4pkg_bibliothek.lese_eintragsliste(erg.pfad)}
                ab = eintraege[0x1001]["offset"]
                with open(erg.pfad, "rb") as fh:
                    fh.seek(ab + 0x0A)
                    self.assertEqual(chunks or 1, struct.unpack("<H", fh.read(2))[0])
                self.assertEqual([0x1400 + int(trp[-1][6:8])], sorted(k for k in eintraege if 0x1400 <= k < 0x1480))
                de = [fc.zeile_verstaendlich(z, lambda s, **w: STRINGS[s]["de"].format(**w)) for z in zeilen]
                self.assertTrue([z for z in de if STRINGS["ps5pkg.forge_ps4_playgo_chunks"]["de"].format(n=chunks or 1) in z], zeilen)

    def test_ein_dlc_nur_mit_schluessel_gilt_ueberall_als_ps5(self) -> None:
        """Seit 0.7.4 baut Forge ihn als blossen ``\\x7fCNT``-Behaelter - so beginnt sonst nur ein PS4-Paket. Gemessen 01.01.2027: Die
        Leser des Programms hielten ihn dafuer, das Nachsignieren und die Abschlusspruefung ebenso."""
        import PS5ImageConverter_Pro_FINAL_revised as haupt
        dlc = self.t / "Schluessel"
        (dlc / "sce_sys").mkdir(parents=True)
        (dlc / "sce_sys" / "param.json").write_text(json.dumps({
            "contentId": "EP9999-PPSA99999_00-SCHLUESSEL000001", "titleId": "PPSA99999", "conceptId": "10001234", "masterVersion": "01.00",
            "requiredSystemSoftwareVersion": "0x0500000000000000",
            "localizedParameters": {"defaultLanguage": "de-DE", "de-DE": {"titleName": "Schluessel"}}}), encoding="utf-8")
        (dlc / "entitlement_key.dat").write_text("00112233445566778899aabbccddeeff", encoding="ascii")
        ziel = self.t / "schluessel.pkg"
        with self.assertRaises(wz.Fehler) as ctx:                   # ohne Bild sagt Forge, was fehlt
            fc.bauen(_EXE, str(dlc), str(ziel))
        self.assertEqual(STRINGS["ps5pkg.forge_schluesselpaket_icon_fehlt"]["de"].format(pfad="sce_sys/icon0.png"),
                         fc.fehler_verstaendlich(str(ctx.exception), lambda s, **w: STRINGS[s]["de"].format(**w)))
        (dlc / "sce_sys" / "icon0.png").write_bytes(b"\x89PNG\r\n\x1a\n" + bytes(64))
        paket = fc.bauen(_EXE, str(dlc), str(ziel)).pfad
        self.assertEqual(b"\x7fCNT", Path(paket).read_bytes()[:4], "sonst misst der Test nichts")
        self.assertEqual("ps5", pkg_entpacken.paket_art(paket))
        self.assertFalse(ps.ist_ps4_datei(paket))
        self.assertEqual(ps.Nachtrag(), ps.nachtragen(_EXE, paket, str(dlc), kraken="fast"))
        gelesen = pkg_quelle.lesen(paket)
        self.assertEqual((pkg_quelle.PS5, pkg_quelle.ART_ZUSATZ, pkg_quelle.GRUND_PS5_ZUSATZ), (gelesen.plattform, gelesen.art, gelesen.grund))
        self.assertEqual("ps5", haupt.PS5ConverterGUI._pkg_konsole_am_magic(SimpleNamespace(_PKG_MAGIC_PS4=b"\x7fCNT", _PKG_MAGIC_PS5=b"\x7fFIH"), paket))
        stand = SimpleNamespace(_t=lambda s, **w: STRINGS[s]["de"].format(**w))
        erg = abbild_pruefen.Pruefstand._verify_output_artifact(stand, "universal_convert", paket)
        self.assertEqual((True, STRINGS["verify.pkg_ok"]["de"]), (erg["ok"], erg["detail"]))

    def test_ein_ps4_update_lehnt_forge_ab_und_das_programm_sagt_warum(self) -> None:
        """``CATEGORY`` "gp" (gemessen 28.12.2026 mit 0.7.2 und 0.7.3): kein Paket, kein Abbild - der Grund kommt uebersetzt an."""
        spiel = self.t / "Update"
        _spiel(spiel)
        (spiel / "sce_sys" / "param.sfo").write_bytes(_sfo(CATEGORY="gp"))
        for art in ("pkg", "exfat"):
            ziel = self.t / ("update." + art)
            with self.subTest(ziel=art), self.assertRaises(wz.Fehler) as ctx:
                fc.bauen(_EXE, str(spiel), str(ziel), format=art)
            self.assertFalse(ziel.exists())
            for sprache in ("de", "en", "es", "it", "fr"):
                text = fc.fehler_verstaendlich("Fehler: " + str(ctx.exception), lambda s, **w: STRINGS[s][sprache].format(**w))
                self.assertEqual(STRINGS["ps5pkg.forge_ps4_update"][sprache], text)

    def test_die_falsche_version_faellt_in_jedem_abbild_und_im_fertigen_paket_auf(self) -> None:
        spiel = self.t / "Falsch"
        _spiel(spiel)
        (spiel / "sce_sys" / "param.sfo").write_bytes(_sfo(APP_VER="1.14"))
        soll = [("APP_VER", "1.14", "01.00")]
        for name, art, innen in (("exfat", "exfat", ""), ("ffpkg", "ffpkg", ""), ("ffpfs", "ffpfs", ""), ("ffpfsc", "ffpfsc", ""),
                                 ("ffpfsc_exfat", "ffpfsc", "exfat"), ("paket", "pkg", "")):
            with self.subTest(quelle=name):
                quelle = self.t / ("falsch_%s.%s" % (name, art))
                self._forge("convert", str(spiel), "--to", art, *(("--inner", innen) if innen else ()), "-o", str(quelle))
                self.assertEqual(soll, ps.falsche_kennungen(str(quelle)))


if __name__ == "__main__":
    unittest.main()
