# -*- coding: utf-8 -*-
"""Punkte, die nach der Gesamtpruefung vom 30.12.2026 zunaechst so geblieben waren - Pakete, Texte, Beigaben.

* B1  PS5-Pakete mit eigenem Passcode: Der Debug-Passcode der Seite "PKG / FPKG" gilt auch in den Aufgaben 5 und 6, und ohne ihn sagt
      die Meldung, wo er hingehoert
* B2  Die Hinweise der MkPFS-Pruefung stehen in der Sprache des Programms im Protokoll
* B3  Pillows ImageMath gehoert nicht in die gebauten Programme
"""
from __future__ import annotations

import ast
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

PROJEKT = Path(__file__).resolve().parent.parent
if str(PROJEKT) not in sys.path:
    sys.path.insert(0, str(PROJEKT))

import pruefumgebung                                        # noqa: E402
pruefumgebung.umlenken("gp10_pakete")

import PS5ImageConverter_Pro_FINAL_revised as APP           # noqa: E402
from ps5_validator.utils import abbild_strom, forge_cli, forge_meldungen, i18n, ps5_pkg_werkzeug as wz   # noqa: E402

GUI = APP.PS5ConverterGUI
#: Wortgleich gemessen am 30.12.2026 an einem Paket mit eigenem Passcode.
WERKZEUG_SATZ = "[error] InvalidDataException: outer PFS did not parse (Inode 0 is corrupt. ) — wrong --passcode?\n"
FORGE_SATZ = r"C:\x\spiel.pkg: wrong passcode: the container's key check fails for this passcode"
EIGENER = "ABCDEFGHIJKLMNOPQRSTUVWXYZ012345"


def _t(schluessel: str, **w) -> str:
    return schluessel + ("|" + ",".join("%s=%s" % kv for kv in sorted(w.items())) if w else "")


class PasscodeTests(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory(prefix="gp10_", ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.t = Path(tmp.name)
        self.log: list[str] = []
        g = self.g = GUI.__new__(GUI)
        g._t = _t
        g._append_to_log = self.log.append
        g.is_running = True
        g.task_progress = 0.0
        g.progress_engine = mock.Mock()
        g._werkzeug_popen_extra = dict
        g._ergebnis_warnung_merken = mock.Mock()
        g._looks_like_dump_folder = lambda _o: True
        g._integration_gewaehlt = lambda: False
        g._paket_quelle_stamm = lambda _p, _z: "Spiel"
        g.bauform = APP.BAUFORM_EXFAT
        self.passcode = EIGENER
        g._load_setting = lambda _k, vorgabe=None: self.passcode
        self.paket = types.SimpleNamespace(anzeigename="Spiel", pfad=str(self.t / "spiel.pkg"))

    def _entpacken(self, wirkung) -> "tuple[bool, list[str]]":
        benutzt: list[str] = []

        def extrahieren(_w, _p, _o, *, passcode="", **_kw):
            benutzt.append(passcode)
            return wirkung(passcode)

        with mock.patch.object(wz, "extrahieren", side_effect=extrahieren):
            return self.g._paket_entpacken("w", self.paket, str(self.t / "ziel")), benutzt

    @staticmethod
    def _braucht_eigenen(passcode: str) -> str:
        if passcode != EIGENER:
            raise wz.Fehler.aus("pkgwz_passcode")
        return "OK - extracted 3 files"

    def test_der_satz_des_werkzeugs_wird_erkannt(self) -> None:
        self.assertEqual("pkgwz_passcode", wz._lauf_fehler(WERKZEUG_SATZ).art)
        self.assertEqual("", wz._lauf_fehler("[error] IOException: disk full\n").art)

    def test_ein_falscher_passcode_wird_nicht_ein_zweites_mal_am_stueck_versucht(self) -> None:
        # Der zweite Versuch meldete nur noch "Inode 0 is corrupt" - daraus war nicht zu erkennen, dass der Passcode fehlt.
        with mock.patch.object(wz, "laufen", return_value=(1, WERKZEUG_SATZ)) as lauf:
            with self.assertRaises(wz.Fehler) as gefangen:
                wz.extrahieren("w", "p.pkg", str(self.t / "z"))
        self.assertEqual("pkgwz_passcode", gefangen.exception.art)
        self.assertEqual(1, lauf.call_count)

    def test_erst_der_standard_dann_der_eingetragene(self) -> None:
        ok, benutzt = self._entpacken(self._braucht_eigenen)
        self.assertTrue(ok)
        self.assertEqual(["", EIGENER], benutzt)
        self.assertIn("pkgquelle.log_eigener_passcode", self.log)

    def test_ein_gewoehnliches_paket_bleibt_beim_standard(self) -> None:
        ok, benutzt = self._entpacken(lambda _p: "OK - extracted 3 files")
        self.assertTrue(ok)
        self.assertEqual([""], benutzt)
        self.assertNotIn("pkgquelle.log_eigener_passcode", self.log)

    def test_ohne_oder_mit_ungueltigem_passcode_steht_der_grund_da(self) -> None:
        for gesetzt in ("", "zu kurz", None):
            with self.subTest(gesetzt=gesetzt):
                self.passcode, self.log[:] = gesetzt, []
                ok, benutzt = self._entpacken(self._braucht_eigenen)
                self.assertFalse(ok)
                self.assertEqual([""], benutzt)
                self.assertTrue(any("Passcode passt nicht" in z for z in self.log), self.log)

    def test_ein_anderer_fehler_loest_keinen_zweiten_versuch_aus(self) -> None:
        def kaputt(_passcode):
            raise wz.Fehler("[error] IOException: disk full")

        ok, benutzt = self._entpacken(kaputt)
        self.assertFalse(ok)
        self.assertEqual([""], benutzt)

    def _umwandeln(self, *, forge_liest_nicht: bool) -> "tuple[mock.Mock, mock.Mock, mock.Mock]":
        self.g._forge_befehlszeile = lambda: "forge"
        self.g._forge_umwandeln = mock.Mock(return_value=True)
        self.g._paket_ps5_ueber_ordner = mock.Mock(return_value=True)
        wirkung = {"side_effect": wz.Fehler(FORGE_SATZ)} if forge_liest_nicht else {"return_value": {}}
        with mock.patch.object(forge_cli, "inspect_daten", **wirkung) as frage:
            self.assertTrue(self.g._paket_ps5_umwandeln(self.paket, str(self.t), "exfat"))
        return self.g._forge_umwandeln, self.g._paket_ps5_ueber_ordner, frage

    def test_ein_abbild_entsteht_dann_ueber_den_ordner(self) -> None:
        direkt, ordner, _frage = self._umwandeln(forge_liest_nicht=True)
        direkt.assert_not_called()
        ordner.assert_called_once()
        self.assertIn("pkgquelle.log_ueber_ordner_passcode", self.log)

    def test_ein_gewoehnliches_paket_geht_weiter_direkt(self) -> None:
        direkt, ordner, _frage = self._umwandeln(forge_liest_nicht=False)
        direkt.assert_called_once()
        ordner.assert_not_called()

    def test_ohne_eingetragenen_passcode_wird_nicht_nachgesehen(self) -> None:
        self.passcode = ""
        direkt, ordner, frage = self._umwandeln(forge_liest_nicht=True)
        frage.assert_not_called()
        direkt.assert_called_once()
        ordner.assert_not_called()

    def test_die_meldungen_nennen_die_option(self) -> None:
        for sprache in ("de", "en", "es", "it", "fr"):
            with self.subTest(sprache=sprache):
                t = lambda k, **w: i18n.translate(sprache, k, **w)   # noqa: E731, B023
                option = t("ps5pkg.opt_passcode").rstrip(":")
                self.assertIn(option, t("ftp.fehler.pkgwz_passcode"))
                self.assertIn(option, forge_meldungen.fehler(FORGE_SATZ, t))
                self.assertIn(t("ps5pkg.opt_tab_output"), t("ftp.fehler.pkgwz_passcode"))


class PruefHinweiseTests(unittest.TestCase):
    def test_jeder_hinweis_von_mkpfs_hat_einen_text(self) -> None:
        quelle = (PROJEKT / "MkPFS-1.1.0" / "mkpfs" / "pfs.py").read_text(encoding="utf-8")
        gemeldet = {k.args[0].value for k in ast.walk(ast.parse(quelle))
                    if isinstance(k, ast.Call) and isinstance(k.func, ast.Attribute) and k.func.attr == "append"
                    and isinstance(k.func.value, ast.Name) and k.func.value.id == "warnings"
                    and k.args and isinstance(k.args[0], ast.Constant)}
        self.assertEqual(set(abbild_strom.PRUEF_HINWEISE), gemeldet)
        for schluessel in filter(None, abbild_strom.PRUEF_HINWEISE.values()):
            self.assertEqual({"de", "en", "es", "it", "fr"}, set(i18n.STRINGS[schluessel]))


class PillowTests(unittest.TestCase):
    def test_imagemath_ist_ausgeschlossen_und_wird_nicht_gebraucht(self) -> None:
        for name in ("", "_linux", "_macos"):
            text = (PROJEKT / ("PS5ImageConverter_Pro%s.spec" % name)).read_text(encoding="utf-8")
            aus = text[text.index("excludes=["):]
            aus = aus[:aus.index("\n    ],")]
            self.assertIn("'PIL.ImageMath'", aus)
            self.assertIn("'PIL._imagingmath'", aus)
        for datei in [PROJEKT / "PS5ImageConverter_Pro_FINAL_revised.py", *(PROJEKT / "ps5_validator").rglob("*.py")]:
            self.assertNotIn("ImageMath", datei.read_text(encoding="utf-8"), datei.name)


if __name__ == "__main__":
    unittest.main()
