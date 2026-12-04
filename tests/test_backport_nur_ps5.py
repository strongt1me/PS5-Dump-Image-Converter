# -*- coding: utf-8 -*-
"""BACKPORT nur fuer PS5-Spiele (Nutzerwunsch 03.12.2026, drei Punkte bestaetigt).

1. Ein PS4-Spiel bekommt nur den Hinweis "nur fuer PS5-Spiele" - kein Urteil "nicht noetig/hoeher".
2. Erkannt wird an der ``eboot.bin`` selbst (``PT_SCE_DYNLIBDATA``, ``PT_SCE_RELRO``/``PT_GNU_RELRO``, ``EI_ABIVERSION``,
   PS5-SDK); die Title-ID ist nur Gegenprobe. Im Zweifel kein BACKPORT, mit Hinweis.
3. "Nur PS5" heisst jedes PS5-Programm, auch die PS5-Fassung eines Cross-Gen-Spiels.

Die Merkmale stammen aus der Recherche vom 03.12.2026 (45 Spielordner, 171 Module, ohne Ausnahme getrennt; kstuff
``uelf/fself.c:108``, openprospero ``s12-format-prospero.md`` Z. 163-174).
"""
from __future__ import annotations

import json
import os
import re
import shutil
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace

PROJEKT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJEKT))
sys.path.insert(0, str(PROJEKT / "tests"))

import pruefumgebung                                        # noqa: E402,F401
from ps5_validator.utils import ps5_backport as bp          # noqa: E402
from ps5_validator.utils.i18n import STRINGS                # noqa: E402
from test_backport import baue_elf                          # noqa: E402

HAUPTDATEI = PROJEKT / "PS5ImageConverter_Pro_FINAL_revised.py"
BASIS = str(PROJEKT / "Backport_Fakelibs")


class _Ordner(unittest.TestCase):
    def setUp(self) -> None:
        self.wurzel = tempfile.mkdtemp(prefix="bp_nur_ps5_")
        self.addCleanup(shutil.rmtree, self.wurzel, True)
        self.spiel = os.path.join(self.wurzel, "spiel")
        os.makedirs(os.path.join(self.spiel, "sce_sys"))

    def _eboot(self, daten: bytes, name: str = "eboot.bin") -> None:
        Path(self.spiel, name).write_bytes(daten)

    def _param_json(self, **felder) -> None:
        Path(self.spiel, "sce_sys", "param.json").write_text(json.dumps(felder), encoding="utf-8")

    def _befund(self) -> "bp.PlattformBefund":
        return bp.backport_plattform(self.spiel)


class ErkennungTests(_Ordner):
    def test_ps5_programm_ist_erlaubt(self) -> None:
        self._eboot(baue_elf(ps5_sdk=0x09000040))
        self._param_json(titleId="PPSA01234")
        befund = self._befund()
        self.assertEqual((bp.PLATTFORM_PS5, "", "PPSA01234"), befund[:3])
        self.assertTrue(befund.erlaubt)
        self.assertEqual("ABI 2, PS5-SDK 9.00", befund.merkmale)

    def test_cross_gen_ps5_fassung_ist_erlaubt(self) -> None:
        """Punkt 3: Die PS5-Fassung eines Cross-Gen-Spiels ist ein PS5-Programm (GTA5 PPSA04264 laeuft mit dem BACKPORT auf FW 4)."""
        self._eboot(baue_elf(ps5_sdk=0x04000031))
        self._param_json(titleId="PPSA04264", savedata={"titleIdForTransferringPs4": ["CUSA00411", "CUSA00419"]})
        self.assertTrue(self._befund().erlaubt)

    def test_ps4_programm_ist_ps4_auch_mit_param_json(self) -> None:
        """Punkt 2: Die Kenndateien entscheiden nicht - PS4 FFPFSC und dieses Programm legen PS4-Spielen eine param.json an."""
        from test_ps4pkg_bibliothek import sfo_bauen
        self._eboot(baue_elf(ps5_sdk=0, ps4_sdk=0x07008001, plattform="ps4"))
        Path(self.spiel, "sce_sys", "param.sfo").write_bytes(sfo_bauen({"TITLE_ID": "CUSA17678", "CATEGORY": "gd"}))
        befund = self._befund()
        self.assertEqual((bp.PLATTFORM_PS4, "", "CUSA17678"), befund[:3], "Title-ID aus der param.sfo, ohne param.json")
        self.assertEqual("PT_SCE_DYNLIBDATA, PT_SCE_RELRO, ABI 0, PS5-SDK 0", befund.merkmale)
        self._param_json(titleId="CUSA17678")
        self.assertEqual(bp.PLATTFORM_PS4, self._befund().art)
        self._param_json(gameIntent={"permittedIntents": []})                # neuere PS4-Pakete: param.json ohne titleId
        self.assertEqual((bp.PLATTFORM_PS4, "CUSA17678"), (self._befund().art, self._befund().titel_id))

    def test_eboot_in_grossbuchstaben_wird_gefunden(self) -> None:
        self._eboot(baue_elf(), name="EBOOT.BIN")
        self.assertTrue(self._befund().erlaubt)

    def test_die_eboot_im_self_container_wird_gelesen(self) -> None:
        self._eboot(bp.elf_signieren(baue_elf(ps5_sdk=0x07000038)))
        self.assertEqual(bp.TYP_SELF, bp.dateityp(Path(self.spiel, "eboot.bin").read_bytes()))
        self.assertEqual((bp.PLATTFORM_PS5, "ABI 2, PS5-SDK 7.00"), (self._befund().art, self._befund().merkmale))
        self._eboot(bp.elf_signieren(baue_elf(ps5_sdk=0, ps4_sdk=0x07008001, plattform="ps4")))
        self.assertEqual(bp.PLATTFORM_PS4, self._befund().art)

    def test_die_ps5_self_kennung_wird_gelesen(self) -> None:
        """Runde 13, Testluecke: neben ``4F 15 3D 1D`` auch die zweite SELF-Kennung ``54 14 F5 EE`` (``MAGIC_SELF_B``)."""
        for daten, art in ((baue_elf(ps5_sdk=0x07000038), bp.PLATTFORM_PS5),
                           (baue_elf(ps5_sdk=0, ps4_sdk=0x07008001, plattform="ps4"), bp.PLATTFORM_PS4)):
            with self.subTest(art=art):
                roh = b"\x54\x14\xf5\xee" + bp.elf_signieren(daten)[4:]
                self.assertEqual(bp.MAGIC_SELF_B, struct.unpack_from("<I", roh)[0])
                self.assertEqual(bp.TYP_SELF, bp.dateityp(roh))
                self._eboot(roh)
                self.assertEqual(art, self._befund().art)

    def test_gnu_relro_zaehlt_fuer_ps5(self) -> None:
        elf = bytearray(baue_elf())
        phoff = struct.unpack_from("<Q", elf, bp.E_PHOFF_OFFSET)[0]
        struct.pack_into("<I", elf, phoff + bp.PHDR_SIZE * 2, bp.PT_GNU_RELRO)     # PT_SCE_COMMENT -> PT_GNU_RELRO
        self._eboot(bytes(elf))
        self.assertEqual((bp.PLATTFORM_PS5, "PT_GNU_RELRO, ABI 2, PS5-SDK 9.00"), (self._befund().art, self._befund().merkmale))


class ImZweifelTests(_Ordner):
    """Punkt 2: Im Zweifel kein BACKPORT - mit Grund."""

    def _unklar(self, grund: str) -> "bp.PlattformBefund":
        befund = self._befund()
        self.assertEqual((bp.PLATTFORM_UNKLAR, grund), befund[:2], befund)
        self.assertFalse(befund.erlaubt)
        return befund

    def test_ohne_eboot(self) -> None:
        self._unklar(bp.GRUND_KEINE_EBOOT)
        os.makedirs(os.path.join(self.spiel, "eboot.bin"))                          # ein Ordner dieses Namens ist keine Datei
        self._unklar(bp.GRUND_KEINE_EBOOT)

    def test_unlesbare_eboot(self) -> None:
        for daten in (b"", b"\x00" * 64, b"\x7fELF" + b"\x00" * 60, b"\x7fELF" + b"\x02" * 12):
            with self.subTest(daten=daten[:8]):
                self._eboot(daten)
                self._unklar(bp.GRUND_UNLESBAR)

    def test_programmkopf_ausserhalb_des_kopfs(self) -> None:
        elf = bytearray(baue_elf())
        struct.pack_into("<Q", elf, bp.E_PHOFF_OFFSET, 0xFFFF0)
        self._eboot(bytes(elf))
        self._unklar(bp.GRUND_UNLESBAR)

    def test_ps5_programm_ohne_lesbares_sdk(self) -> None:
        """Ohne lesbaren Modulkopf koennte der BACKPORT die eboot.bin ohnehin nicht herabsetzen."""
        self._eboot(baue_elf(mit_param=False))
        self.assertEqual("ABI 2", self._unklar(bp.GRUND_SDK_UNLESBAR).merkmale)

    def test_widerspruechliche_merkmale(self) -> None:
        for daten, merkmale in (
                (baue_elf(ps5_sdk=0), "PS5-SDK 0, ABI 2"),
                (baue_elf(ps5_sdk=0x09000040, plattform="ps4"), "PT_SCE_DYNLIBDATA, PT_SCE_RELRO, ABI 0, PS5-SDK 9.00")):
            with self.subTest(merkmale=merkmale):
                self._eboot(daten)
                self.assertEqual(merkmale, self._unklar(bp.GRUND_WIDERSPRUCH).merkmale)

    def test_title_id_einer_anderen_konsole(self) -> None:
        self._eboot(baue_elf())
        self._param_json(titleId="CUSA17678")
        self._unklar(bp.GRUND_TITEL_ID)
        self._eboot(baue_elf(ps5_sdk=0, ps4_sdk=0x07008001, plattform="ps4"))
        self._param_json(titleId="PPSA01234")
        self._unklar(bp.GRUND_TITEL_ID)

    def test_tief_verschachtelte_param_json_wirft_nicht(self) -> None:
        """Pruefung 03.12.2026, A1: ``json.load`` wirft hier ``RecursionError`` - ungefangen starb der Analysefaden des Fensters."""
        self._eboot(baue_elf())
        Path(self.spiel, "sce_sys", "param.json").write_bytes(b"[" * 200000 + b"]" * 200000)
        self.assertEqual("", bp.titel_id_aus_param(self.spiel))
        self.assertEqual((bp.PLATTFORM_PS5, ""), (self._befund().art, self._befund().titel_id))

    def test_unbekannte_title_id_ist_kein_widerspruch(self) -> None:
        self._eboot(baue_elf())
        for titel in ("ABCD12345", ""):
            with self.subTest(titel=titel):
                self._param_json(titleId=titel)
                self.assertTrue(self._befund().erlaubt)


class BackportOrdnerTests(_Ordner):
    def test_kein_ordner_ohne_sicheres_ps5_spiel(self) -> None:
        ausgabe = os.path.join(self.wurzel, "ausgabe")
        for daten, art in ((baue_elf(ps5_sdk=0, plattform="ps4"), bp.PLATTFORM_PS4), (baue_elf(ps5_sdk=0), bp.PLATTFORM_UNKLAR)):
            with self.subTest(art=art):
                self._eboot(daten)
                erg = bp.backport_ordner_bauen(self.spiel, ausgabe, "PPSA01234", 4, BASIS)
                self.assertEqual(art, erg["gesperrt"].art)
                self.assertFalse(os.path.exists(erg["ziel"]))

    def test_ein_ps5_spiel_bekommt_seinen_ordner(self) -> None:
        self._eboot(baue_elf(ps5_sdk=0x09000040))
        self._param_json(titleId="PPSA01234")
        erg = bp.backport_ordner_bauen(self.spiel, os.path.join(self.wurzel, "ausgabe"), "PPSA01234", 4, BASIS)
        self.assertIsNone(erg["gesperrt"])
        self.assertEqual(1, erg["gepatcht"])
        self.assertTrue(os.path.isfile(os.path.join(erg["ziel"], "eboot.bin")))


class HinweisTests(unittest.TestCase):
    """Punkt 1: Die Texte - fuer PS4 nur "nur fuer PS5-Spiele", fuer "unklar" mit Grund."""

    @staticmethod
    def _text(befund: "bp.PlattformBefund", sprache: str = "de", ordner: str = r"C:\Spiele\Mein Spiel") -> str:
        import PS5ImageConverter_Pro_FINAL_revised as APP
        gui = SimpleNamespace(_t=lambda schluessel, **werte: STRINGS[schluessel][sprache].format(**werte))
        return APP.PS5ConverterGUI._backport_plattform_text(gui, ordner, befund)

    def test_ps5_ohne_hinweis(self) -> None:
        self.assertEqual("", self._text(bp.PlattformBefund(bp.PLATTFORM_PS5, "", "PPSA01234")))

    def test_ps4_nur_fuer_ps5_ohne_urteil(self) -> None:
        for sprache in ("de", "en", "es", "it", "fr"):
            with self.subTest(sprache=sprache):
                text = self._text(bp.PlattformBefund(bp.PLATTFORM_PS4, "", "CUSA17678"), sprache)
                self.assertIn("CUSA17678", text)
                self.assertIn("PS5", text)
                for urteil in ("nicht nötig", "not needed", "höher", "higher", "{"):
                    self.assertNotIn(urteil, text)

    def test_ohne_title_id_steht_der_ordnername(self) -> None:
        self.assertIn("Mein Spiel", self._text(bp.PlattformBefund(bp.PLATTFORM_PS4)))

    def test_jeder_grund_hat_seinen_text(self) -> None:
        for grund in bp.PLATTFORM_GRUENDE:
            for sprache in ("de", "en", "es", "it", "fr"):
                with self.subTest(grund=grund, sprache=sprache):
                    text = self._text(bp.PlattformBefund(bp.PLATTFORM_UNKLAR, grund, "PPSA01234", "ABI 0, PS5-SDK 9.00"), sprache)
                    self.assertIn("PPSA01234", text)
                    self.assertIn(STRINGS["backport.nur_ps5_grund_" + grund][sprache].split(" (")[0], text)
                    self.assertNotIn("{", text)
                    if grund in (bp.GRUND_WIDERSPRUCH, bp.GRUND_TITEL_ID):
                        self.assertIn("ABI 0, PS5-SDK 9.00", text)

    def test_texte_in_allen_sprachen_mit_gleichen_platzhaltern(self) -> None:
        for schluessel in [k for k in STRINGS if k.startswith("backport.nur_ps5_")]:
            sollen = set(re.findall(r"\{(\w+)\}", STRINGS[schluessel]["de"]))
            for sprache in ("en", "es", "it", "fr"):
                with self.subTest(schluessel=schluessel, sprache=sprache):
                    self.assertEqual(sollen, set(re.findall(r"\{(\w+)\}", STRINGS[schluessel][sprache])))
        self.assertEqual(3 + len(bp.PLATTFORM_GRUENDE), len([k for k in STRINGS if k.startswith("backport.nur_ps5_")]))


class VerdrahtungTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.quelle = HAUPTDATEI.read_text(encoding="utf-8").replace("\r\n", "\n")

    def _methode(self, name: str) -> str:
        teil = self.quelle[self.quelle.find(f"def {name}("):]
        return teil[:teil.find("\n    def ", 10)]

    def test_die_sperre_fragt_die_eboot(self) -> None:
        sperre = self._methode("_backport_nur_ps5")
        self.assertIn("ps5_backport.backport_plattform(ordner)", sperre)
        self.assertIn('messagebox.showinfo(self._t("backport.nur_ps5_title")', sperre)
        self.assertIn("self._append_to_log(", sperre)

    def test_einbau_beim_erstellen_laeuft_ohne_backport_weiter(self) -> None:
        einbau = self._methode("_integration_backport")
        self.assertIn("if self._backport_nur_ps5(ordner):\n            return True", einbau)

    def test_die_pruefung_im_fenster_nennt_den_grund(self) -> None:
        fenster = self._methode("_render_backport_window")
        self.assertIn('plattform_hinweis["text"] = self._backport_plattform_text(ordner, ps5_backport.backport_plattform(ordner))',
                      fenster)
        self.assertIn('stand_var.set(stand_var.get() + " " + plattform_hinweis["text"])', fenster)
        # Starten, noch einmal unmittelbar vor dem Arbeitsfaden (nach Platzmessung und Rueckfrage, Runde 13) und Backport-Ordner.
        self.assertEqual(3, fenster.count("self._backport_nur_ps5(ordner, win)"), "Starten, vor dem Faden und Backport-Ordner")


if __name__ == "__main__":
    unittest.main(verbosity=2)
