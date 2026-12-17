# -*- coding: utf-8 -*-
"""Zielformat .pkg: Die Bedienzeile zeigt die Einstellungen des Paketbaus (Nutzerwunsch 17.12.2026).

Bis dahin standen dort Felder ohne Wirkung auf das Paket, und die wirksamen (Kompressionsstufe, Pruefung, Kerne) lagen hinter einem
Rechtsklick auf Seite 7. "Backport-Bibliotheken weglassen" bleibt bewusst dort: Ein Backport im Spiel gehoert ins Paket.
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

PROJEKT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJEKT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pruefumgebung                                        # noqa: E402
pruefumgebung.umlenken("paketfelder")

from ps5_validator.utils import forge_cli, ps5_pkg_optionen as opt          # noqa: E402
from ps5_validator.utils.i18n import STRINGS, SUPPORTED_LANGUAGES           # noqa: E402

try:
    import tkinter as tk
    _WURZEL = tk._default_root or tk.Tk()
    _WURZEL.withdraw()
    TK_DA = True
except Exception:                                            # pragma: no cover
    TK_DA = False

SCHLUESSEL = ("paketfeld.kompression", "paketfeld.worker_hint", "paketfeld.pruefung_hint", "pkgquelle.ziel_hint",
              "pkgquelle.ziel_hint_ohne_backport") + tuple("paketfeld.stufe_" + s for s in opt.FORGE_KRAKEN_STUFEN)
ABBILD = ("compression_level_var", "verify_var", "worker_count_var")


def _lade():
    import importlib.util
    if "hauptprogramm" in sys.modules:
        return sys.modules["hauptprogramm"]
    spec = importlib.util.spec_from_file_location("hauptprogramm", PROJEKT / "PS5ImageConverter_Pro_FINAL_revised.py")
    modul = importlib.util.module_from_spec(spec)
    sys.modules["hauptprogramm"] = modul
    spec.loader.exec_module(modul)
    return modul


class TextTests(unittest.TestCase):
    def test_texte_in_allen_sprachen(self) -> None:
        for schluessel in SCHLUESSEL:
            for sprache in SUPPORTED_LANGUAGES:
                with self.subTest(schluessel=schluessel, sprache=sprache):
                    self.assertTrue(STRINGS[schluessel][sprache])

    def test_die_stufen_einer_sprache_sind_verschieden(self) -> None:
        """Zurueckuebersetzt wird ueber den Anzeigetext - zwei gleiche Texte waeren eine Stufe."""
        for sprache in SUPPORTED_LANGUAGES:
            texte = {STRINGS["paketfeld.stufe_" + s][sprache] for s in opt.FORGE_KRAKEN_STUFEN}
            self.assertEqual(len(opt.FORGE_KRAKEN_STUFEN), len(texte), sprache)

    def test_die_stufen_kennt_die_befehlszeile(self) -> None:
        self.assertEqual(opt.FORGE_KRAKEN_STUFEN, forge_cli.KRAKEN_STUFEN)


@unittest.skipUnless(TK_DA, "keine Anzeige")
class HauptfensterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = _lade().PS5ConverterGUI(_WURZEL)
        cls.app._current_language = "de"

    def setUp(self) -> None:
        for schluessel in (opt.FORGE_KRAKEN, opt.FORGE_VOLL_PRUEFEN, opt.FORGE_BACKPORT_ENTFERNEN, opt.KRAKEN_KERNE):
            self.app._save_setting(schluessel, opt.STANDARD[schluessel])
        self.app._paket_werte_zeigen()
        self.addCleanup(self._ziel, "pack_folder", "ffpfsc")

    def _ziel(self, modus: str, schluessel: str) -> None:
        app = self.app
        app.current_mode.set(modus)
        app._refresh_target_format_options(modus)
        app.target_format.set(app._zielformat_label(schluessel, modus))
        app._format_hinweis_setzen(modus)

    def _gespeichert(self, schluessel: str):
        return self.app._load_setting(schluessel, None)

    def _einbau_da(self) -> bool:
        return any(w.winfo_manager() for w in (self.app.integrate_title, self.app.ampr_integrate_check))

    def test_nur_beim_paket_wechselt_die_zeile(self) -> None:
        app = self.app
        for modus in ("batch_convert", "universal_convert"):
            for ziel in ("pkg", "ffpfsc", "pkg", "exfat", "ffpkg"):
                with self.subTest(modus=modus, ziel=ziel):
                    self._ziel(modus, ziel)
                    paket = ziel == "pkg"
                    self.assertEqual(paket, app._paket_felder_an)
                    self.assertEqual(app._t("paketfeld.kompression" if paket else "main.compression_label"),
                                     str(app.perf_title.cget("text")))
                    self.assertEqual(tuple(app._paket_stufen if paket else app._zstd_level_options),
                                     tuple(app.compression_combo.cget("values")))
                    self.assertEqual(tuple(app._paket_pruefungen if paket else app._verify_optionen),
                                     tuple(app.verify_combo.cget("values")))
                    self.assertIs(app.paket_kerne_var if paket else app.worker_count_var, app.worker_knob._variable)
                    self.assertEqual("readonly" if paket or ziel == "ffpfsc" else "disabled",
                                     str(app.compression_combo.cget("state")))
                    self.assertEqual(not paket, self._einbau_da(), "ein Paket nimmt keinen Einbau auf")

    def test_die_werte_der_abbilder_bleiben_unberuehrt(self) -> None:
        app = self.app
        self._ziel("batch_convert", "ffpfsc")
        vorher = [getattr(app, n).get() for n in ABBILD] + [app.zstd_level, app.mkpfs_verify]
        self._ziel("batch_convert", "pkg")
        app.compression_combo.set(app._t("paketfeld.stufe_stored"))
        app.compression_combo.event_generate("<<ComboboxSelected>>")
        app.verify_combo.set(app._t("verify.full"))
        app.verify_combo.event_generate("<<ComboboxSelected>>")
        app.worker_knob._wert_setzen(1)
        app.root.update_idletasks()
        self.assertEqual(("stored", True, 1), tuple(self._gespeichert(s) for s in
                                                    (opt.FORGE_KRAKEN, opt.FORGE_VOLL_PRUEFEN, opt.KRAKEN_KERNE)))
        self._ziel("batch_convert", "ffpfsc")
        self.assertEqual(vorher, [getattr(app, n).get() for n in ABBILD] + [app.zstd_level, app.mkpfs_verify])
        self.assertEqual(vorher[0], app.compression_combo.get())

    def test_jede_stufe_wird_mit_ihrem_schluessel_gespeichert(self) -> None:
        app = self.app
        for stufe in opt.FORGE_KRAKEN_STUFEN:
            app.paket_stufe_var.set(app._t("paketfeld.stufe_" + stufe))
            app._paket_stufe_gewaehlt()
            self.assertEqual(stufe, self._gespeichert(opt.FORGE_KRAKEN))

    def test_ganz_aufgedreht_heisst_alle_kerne(self) -> None:
        app, grenze = self.app, self.app._worker_obergrenze()
        self.assertEqual(grenze, app.paket_kerne_var.get(), "die Vorgabe 0 steht als volle Zahl da")
        app.paket_kerne_var.set(1)
        app._paket_kerne_gewaehlt()
        self.assertEqual(1 if grenze > 1 else 0, self._gespeichert(opt.KRAKEN_KERNE))
        app.paket_kerne_var.set(grenze)
        app._paket_kerne_gewaehlt()
        self.assertEqual(0, self._gespeichert(opt.KRAKEN_KERNE), "0 = alle Kerne, auch auf einem anderen Rechner")

    def test_eine_neue_zahl_aus_den_optionen_steht_auch_in_der_kurzinfo(self) -> None:
        app = self.app
        self._ziel("universal_convert", "pkg")
        if app._worker_obergrenze() < 2:
            self.skipTest("nur ein Kern")
        for kerne in (1, 2):
            app._save_setting(opt.KRAKEN_KERNE, kerne)          # so speichert das Fenster "Optionen"
            app._paket_werte_zeigen()
            self.assertEqual(app._t("paketfeld.worker_hint", v0=kerne, v1=app._worker_obergrenze()), app._worker_tooltip.text)

    def test_unbrauchbares_in_der_datei_wird_zur_vorgabe(self) -> None:
        app = self.app
        app._save_setting(opt.FORGE_KRAKEN, "irgendwas")
        app._save_setting(opt.FORGE_VOLL_PRUEFEN, "ja")
        app._save_setting(opt.KRAKEN_KERNE, 9999)
        app._paket_werte_zeigen()
        self.assertEqual((app._t("paketfeld.stufe_fast"), app._t("verify.quick"), app._worker_obergrenze()),
                         (app.paket_stufe_var.get(), app.paket_pruefung_var.get(), app.paket_kerne_var.get()))

    def test_der_hinweis_sagt_was_mit_dem_backport_geschieht(self) -> None:
        app = self.app
        self._ziel("batch_convert", "pkg")
        self.assertIn(app._t("pkgquelle.ziel_hint"), str(app.format_info_label.cget("text")))
        app._save_setting(opt.FORGE_BACKPORT_ENTFERNEN, True)
        self._ziel("batch_convert", "pkg")
        self.assertIn(app._t("pkgquelle.ziel_hint_ohne_backport"), str(app.format_info_label.cget("text")))

    def test_der_sprachwechsel_behaelt_die_wahl(self) -> None:
        app = self.app
        self._ziel("batch_convert", "pkg")
        app._save_setting(opt.FORGE_KRAKEN, "smallest")
        app._paket_werte_zeigen()
        self.addCleanup(app._apply_language)
        self.addCleanup(setattr, app, "_current_language", "de")
        for sprache in ("en", "fr", "it", "es", "de"):
            with self.subTest(sprache=sprache):
                app._current_language = sprache
                app._apply_language()
                self.assertEqual(STRINGS["paketfeld.stufe_smallest"][sprache], app.compression_combo.get())
                self.assertEqual(STRINGS["paketfeld.kompression"][sprache], str(app.perf_title.cget("text")))
                self.assertIn(app.compression_combo.get(), app.compression_combo.cget("values"))
                app._paket_stufe_gewaehlt()
                self.assertEqual("smallest", self._gespeichert(opt.FORGE_KRAKEN))

    def test_die_kurzinfos_gehoeren_zum_angezeigten(self) -> None:
        app = self.app
        self._ziel("batch_convert", "pkg")
        self.assertEqual(app._t("ps5pkg.opt_forge_level_hint"), app._kompression_tooltip.text)
        self.assertEqual(app._t("paketfeld.pruefung_hint"), app._verify_tooltip.text)
        self.assertEqual(app._t("paketfeld.worker_hint", v0=app.paket_kerne_var.get(), v1=app._worker_obergrenze()),
                         app._worker_tooltip.text)
        self._ziel("batch_convert", "ffpfsc")
        self.assertEqual(app._t("main.kompression_hint"), app._kompression_tooltip.text)
        self.assertEqual(app._t("verify.hint"), app._verify_tooltip.text)
        self.assertNotIn(app._t("paketfeld.worker_hint").split("{")[0], app._worker_tooltip.text)


if __name__ == "__main__":
    unittest.main()
