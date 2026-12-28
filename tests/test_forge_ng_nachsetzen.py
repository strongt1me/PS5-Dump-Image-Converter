# -*- coding: utf-8 -*-
"""Dump Forge setzt beim Umwandeln seine mitgebrachte ampr-emu-ng ein - das Programm danach die neueste aus dem Versionsspeicher.

Nutzerwunsch 05.12.2026: "die aktuellste AMPR EMU NG Version fuer Dump Forge nutzen". Forge 0.6.2 bringt ampr-emu-ng 0.5.1 mit, der
Versionsspeicher des Programms 0.5.2; ``forge_cli.ng_einsetzen`` tauscht die Datei mit ``edit`` im fertigen Abbild (die Messung an der
echten Befehlszeile steht dort im Abschnitt "NG nachsetzen"). Geprueft werden hier die reinen Teile in ``forge_cli`` (Fassungen,
Argumente, Ablauf mit ersetztem ``inspect``/``edit``), die Wahl der neuesten NG im Hauptmodul und der Weg der Aufgaben 1 bis 6
(``_forge_umwandeln``). Den Weg der Seite "PKG / FPKG" prueft ``test_ps5_pkg_forge.py``.
"""
from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

PROJEKT = Path(__file__).resolve().parent.parent
if str(PROJEKT) not in sys.path:
    sys.path.insert(0, str(PROJEKT))
TESTS = Path(__file__).resolve().parent
if str(TESTS) not in sys.path:
    sys.path.insert(0, str(TESTS))

import pruefumgebung                                        # noqa: E402
pruefumgebung.umlenken("forgeng")

from ps5_validator.utils import forge_cli as fc              # noqa: E402
from ps5_validator.utils import ng_indexspeicher             # noqa: E402
from ps5_validator.utils import ps5_pkg_werkzeug as wz       # noqa: E402
from ps5_validator.utils.i18n import STRINGS                 # noqa: E402

try:
    import tkinter as tk
    _WURZEL = tk._default_root or tk.Tk()
    _WURZEL.withdraw()
    TK_DA = True
except Exception:   # noqa: BLE001 - keine Anzeige
    TK_DA = False
    _WURZEL = None


def _de(schluessel: str, **kw) -> str:
    return STRINGS[schluessel]["de"].format(**kw)


def _inspect(laufzeit: str = "zstd", fassung: "str | None" = "0.5.1") -> dict:
    """Eine ``inspect``-Antwort wie von Forge 0.6.2 und 0.6.3 (gemessen 05.12.2026 an einem Abbild nach ``convert``)."""
    return {"lz4": {"imports_ampr": True, "runtime": laufzeit, "runtime_version": fassung, "shipped_runtime_version": "0.4.2.1",
                    "runtime_action": "keep", "pkg_runtime_action": "omit", "index": "ok"}}


class ReineTeileTests(unittest.TestCase):

    def test_fassungen_werden_als_zahlen_verglichen(self) -> None:
        self.assertEqual((0, 5, 2), fc.fassung_teile("0.5.2"))
        self.assertEqual((0, 10, 1), fc.fassung_teile("v0.10.1"))
        self.assertEqual((), fc.fassung_teile(""))
        self.assertEqual((), fc.fassung_teile(None))
        for im_spiel, neueste, erwartet in (("0.5.1", "0.5.2", True), ("0.5.2", "0.5.2", False), ("0.5.10", "0.5.2", False),
                                            ("0.5.9", "0.5.10", True), ("", "0.5.2", False), ("0.5.1", "", False)):
            with self.subTest(im_spiel=im_spiel, neueste=neueste):
                self.assertIs(erwartet, fc.ng_aelter(im_spiel, neueste))

    def test_nur_eine_ng_hat_eine_fassung(self) -> None:
        self.assertEqual("0.5.1", fc.ng_fassung(_inspect()))
        self.assertEqual("", fc.ng_fassung(_inspect("other", None)), "der AMPR EMU von drakmor")
        self.assertEqual("", fc.ng_fassung(_inspect("forge_release", "0.4.2.1")))
        self.assertEqual("", fc.ng_fassung({"lz4": None}), "ein Spiel ohne libSceAmpr-Import")
        self.assertEqual("", fc.ng_fassung({}))
        self.assertEqual("", fc.ng_fassung(_inspect("zstd", None)))

    def test_die_argumente_von_edit(self) -> None:
        laufzeit = r"C:\Programm\PlayGo & AMPR_EMU\AMPR_EMU\0.5.2 ng\libSceAmpr.sprx"
        self.assertEqual(["edit", "a.ffpkg", "--add", laufzeit + ":fakelib/libSceAmpr.sprx"],
                         fc.edit_argumente("a.ffpkg", [(laufzeit, fc.LAUFZEIT_PFAD)]),
                         "das Laufwerk bleibt links, Forge trennt am ersten Doppelpunkt danach")
        self.assertEqual(["edit", "a.ffpfsc", "--add", "x:fakelib/y", "--rebuild"],
                         fc.edit_argumente("a.ffpfsc", [("x", "\\fakelib\\y")], neu_schreiben=True))

    def test_die_argumente_von_edit_mit_loeschen_stufe_und_neuer_datei(self) -> None:
        self.assertEqual(["edit", "a.pkg", "--add", "C:\\t\\eboot.bin:eboot.bin", "--delete", "decrypted", "--delete", "x/y.prx", "--rebuild",
                          "--kraken", "fast", "-o", "b.pkg"],
                         fc.edit_argumente("a.pkg", [("C:\\t\\eboot.bin", "eboot.bin")], loeschen=["decrypted", "x/y.prx"], kraken="fast",
                                           ausgabe="b.pkg", neu_schreiben=True))
        self.assertNotIn("--kraken", fc.edit_argumente("a.pkg", [], kraken="unbekannt"))

    def test_nur_pfs_abbilder_werden_neu_geschrieben(self) -> None:
        self.assertEqual({"ffpfs", "ffpfsc"}, set(fc.EDIT_NEU_SCHREIBEN))
        self.assertTrue(set(fc.EDIT_NEU_SCHREIBEN) <= set(fc.ABBILD_ZIELE))


class NgEinsetzenTests(unittest.TestCase):
    """Der Ablauf von ``ng_einsetzen`` mit ersetztem ``inspect`` und ``edit``."""

    def _lauf(self, abbild: str, antworten: list, edit_fehler: "Exception | None" = None, neueste: str = "0.5.2"):
        edits: list = []

        def edit(werkzeug, argumente, ziel, **_kw):
            edits.append(argumente)
            if edit_fehler is not None:
                raise edit_fehler
            return fc.ForgeBau(pfad=ziel)
        with mock.patch.object(fc, "inspect_daten", side_effect=antworten) as inspect, \
                mock.patch.object(fc, "_ausfuehren", side_effect=edit):
            erg = fc.ng_einsetzen("forge", abbild, "neu.sprx", neueste)
        return erg, edits, inspect.call_count

    def test_eine_aeltere_ng_wird_getauscht_und_nachgemessen(self) -> None:
        for endung, rebuild in ((".ffpkg", False), (".exfat", False), (".ffpfs", True), (".ffpfsc", True)):
            with self.subTest(endung=endung):
                erg, edits, gelesen = self._lauf("t" + endung, [_inspect(fassung="0.5.1"), _inspect(fassung="0.5.2")])
                self.assertEqual(("0.5.1", "0.5.2", "", True), (erg.vorher, erg.nachher, erg.fehler, erg.getauscht))
                self.assertEqual(2, gelesen, "vorher und danach")
                self.assertEqual([["edit", "t" + endung, "--add", "neu.sprx:fakelib/libSceAmpr.sprx"] + (["--rebuild"] if rebuild else [])],
                                 edits)

    def test_eine_gleiche_oder_neuere_ng_bleibt(self) -> None:
        for fassung in ("0.5.2", "0.5.3", "0.6.0"):
            with self.subTest(fassung=fassung):
                erg, edits, gelesen = self._lauf("t.ffpkg", [_inspect(fassung=fassung)])
                self.assertEqual([], edits)
                self.assertEqual(1, gelesen)
                self.assertEqual((fassung, fassung, False), (erg.vorher, erg.nachher, erg.getauscht))

    def test_ohne_ng_bleibt_das_abbild_unberuehrt(self) -> None:
        for antwort in (_inspect("other", None), {"lz4": None}, _inspect("none", None)):
            with self.subTest(antwort=antwort):
                erg, edits, _ = self._lauf("t.exfat", [antwort])
                self.assertEqual([], edits)
                self.assertEqual(("", "", "", False), (erg.vorher, erg.nachher, erg.fehler, erg.getauscht))

    def test_ein_unlesbares_abbild_ist_kein_fehler(self) -> None:
        erg, edits, _ = self._lauf("t.exfat", [wz.Fehler("kaputt")])
        self.assertEqual([], edits)
        self.assertEqual(("", "kaputt"), (erg.vorher, erg.fehler))

    def test_scheitert_edit_bleibt_die_alte_fassung_und_der_grund(self) -> None:
        erg, edits, _ = self._lauf("t.ffpkg", [_inspect(fassung="0.5.1"), _inspect(fassung="0.5.1")], edit_fehler=wz.Fehler("voll"))
        self.assertEqual(1, len(edits))
        self.assertEqual(("0.5.1", "0.5.1", "voll", False), (erg.vorher, erg.nachher, erg.fehler, erg.getauscht))

    def test_meldet_forge_erfolg_ohne_neue_fassung_ist_es_kein_tausch(self) -> None:
        erg, _, _ = self._lauf("t.ffpkg", [_inspect(fassung="0.5.1"), _inspect(fassung="0.5.1")])
        self.assertFalse(erg.getauscht)
        self.assertIn("0.5.1", erg.fehler)

    def test_ist_das_abbild_danach_unlesbar_ist_das_ein_fehler(self) -> None:
        with self.assertRaises(wz.Fehler) as ctx:
            self._lauf("t.ffpkg", [_inspect(fassung="0.5.1"), wz.Fehler("zerstoert")], edit_fehler=wz.Fehler("voll"))
        self.assertIn("voll", str(ctx.exception))
        self.assertIn("zerstoert", str(ctx.exception))

    def test_ein_abbruch_geht_durch(self) -> None:
        faelle = (([wz.Fehler("abgebrochen")], None), ([_inspect(fassung="0.5.1")], wz.Fehler("abgebrochen")),
                  ([_inspect(fassung="0.5.1"), wz.Fehler("abgebrochen")], None))
        for antworten, edit_fehler in faelle:
            with self.subTest(antworten=antworten, edit_fehler=edit_fehler):
                with self.assertRaises(wz.Fehler) as ctx:
                    self._lauf("t.ffpkg", antworten, edit_fehler=edit_fehler)
                self.assertEqual("abgebrochen", str(ctx.exception))


@unittest.skipUnless(TK_DA, "Keine Anzeige verfuegbar")
class HauptmodulTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls) -> None:
        import PS5ImageConverter_Pro_FINAL_revised as haupt
        cls.haupt = haupt
        cls.app = haupt.PS5ConverterGUI(_WURZEL)
        cls.app._current_language = "de"

    def setUp(self) -> None:
        self.app._current_language = "de"
        self._temp = tempfile.TemporaryDirectory()
        self.addCleanup(self._temp.cleanup)
        self.t = Path(self._temp.name)

    def _eintrag(self, fassung: str, variante: str, lib: str = "libSceAmpr.sprx") -> dict:
        ordner = self.t / ("%s %s" % (fassung, variante))
        ordner.mkdir(exist_ok=True)
        (ordner / lib).write_bytes(b"x")
        return {"lib": lib, "version": fassung, "variant": variante, "path": str(ordner / lib)}

    def test_die_neueste_ng_ohne_debug_und_nach_zahlen(self) -> None:
        eintraege = [self._eintrag("0.4.2.1", "no debug"), self._eintrag("0.5.2", "ng"), self._eintrag("0.5.10", "ng"),
                     self._eintrag("0.6.0", "ng-debug"), self._eintrag("0.5.1", "ng"), self._eintrag("0.9.0", "ng", "libScePlayGo.sprx")]
        with mock.patch.object(self.app, "_ampr_alle_fassungen", return_value=eintraege):
            pfad, fassung = self.app._ampr_neueste_ng()
        self.assertEqual("0.5.10", fassung, "0.5.10 ist neuer als 0.5.2; ng-debug und der PlayGo-Stub zaehlen nicht")
        self.assertEqual(str(self.t / "0.5.10 ng" / "libSceAmpr.sprx"), pfad)

    def test_ohne_ng_oder_ohne_datei_gibt_es_keine(self) -> None:
        weg = self._eintrag("0.5.2", "ng")
        os.remove(weg["path"])
        for eintraege in ([], [self._eintrag("0.4.2.1", "no debug")], [weg]):
            with self.subTest(eintraege=eintraege):
                with mock.patch.object(self.app, "_ampr_alle_fassungen", return_value=eintraege):
                    self.assertEqual(("", ""), self.app._ampr_neueste_ng())

    def test_der_mitgelieferte_speicher_hat_mindestens_die_ng_des_indexmodells(self) -> None:
        pfad, fassung = self.app._ampr_neueste_ng()
        self.assertTrue(os.path.isfile(pfad), pfad)
        self.assertEqual("libsceampr.sprx", os.path.basename(pfad).lower())
        self.assertGreaterEqual(fc.fassung_teile(fassung), fc.fassung_teile(ng_indexspeicher.NEUESTE_FASSUNG))

    def _nachsetzen(self, tausch=None, neueste=("C:/ng/libSceAmpr.sprx", "0.5.2"), fehler=None):
        zeilen: list[str] = []
        with mock.patch.object(self.app, "_ampr_neueste_ng", return_value=neueste), \
                mock.patch.object(fc, "ng_einsetzen", return_value=tausch, side_effect=fehler) as einsetzen:
            self.app._forge_ng_nachsetzen("forge", "x.ffpkg", melden=zeilen.append)
        return zeilen, einsetzen

    def test_der_tausch_steht_im_protokoll(self) -> None:
        zeilen, einsetzen = self._nachsetzen(fc.NgTausch(vorher="0.5.1", nachher="0.5.2"))
        self.assertEqual([_de("ps5pkg.forge_ng_eingesetzt", alt="0.5.1", neu="0.5.2")], zeilen)
        self.assertEqual(("forge", "x.ffpkg", "C:/ng/libSceAmpr.sprx", "0.5.2"), einsetzen.call_args.args)

    def test_ohne_ng_im_speicher_wird_forge_nicht_gefragt(self) -> None:
        zeilen, einsetzen = self._nachsetzen(neueste=("", ""))
        einsetzen.assert_not_called()
        self.assertEqual([], zeilen)

    def test_ein_gescheiterter_tausch_wird_gemeldet(self) -> None:
        zeilen, _ = self._nachsetzen(fc.NgTausch(vorher="0.5.1", nachher="0.5.1", fehler="voll"))
        self.assertEqual([_de("ps5pkg.forge_ng_nicht_eingesetzt", neu="0.5.2", alt="0.5.1", grund="voll")], zeilen)
        self.assertTrue(zeilen[0].startswith("⚠"), "im Fenster PKG / FPKG eine Hinweiszeile")

    def test_nichts_zu_tun_ergibt_keine_zeile(self) -> None:
        for tausch in (fc.NgTausch(), fc.NgTausch(vorher="0.5.2", nachher="0.5.2"), fc.NgTausch(fehler="nicht lesbar")):
            with self.subTest(tausch=tausch):
                zeilen, _ = self._nachsetzen(tausch)
                self.assertEqual([], zeilen)

    def test_ein_abbruch_geht_an_den_aufrufer(self) -> None:
        with self.assertRaises(wz.Fehler):
            self._nachsetzen(fehler=wz.Fehler("abgebrochen"))

    # ---------------- Aufgaben 1 bis 6: ein PS5-Paket als Quelle (_forge_umwandeln) ----------------
    def _umwandeln(self, format_: str, nachsetzen=None, playgo_zu_wenig=None) -> "tuple[bool, list, list]":
        app = self.app
        ziel = self.t / "ziel"
        ziel.mkdir(exist_ok=True)
        gesehen: list = []

        def bauen(exe, quelle, ausgabe, **_kw):
            Path(ausgabe).write_bytes(b"abbild")
            return fc.ForgeBau(pfad=ausgabe, playgo_zu_wenig=playgo_zu_wenig)

        def ng(exe, abbild, **kw):
            gesehen.append((abbild, os.path.isfile(abbild)))
            if nachsetzen is not None:
                nachsetzen()
        zeilen: list[str] = []
        alt = app.is_running
        app.is_running = True
        self.addCleanup(setattr, app, "is_running", alt)
        self.status: list[str] = []
        with mock.patch.object(app, "_forge_befehlszeile", return_value="forge"), \
                mock.patch.object(app, "progress_engine") as self.engine, \
                mock.patch.object(app, "_set_status", side_effect=self.status.append), \
                mock.patch.object(app, "_append_to_log", side_effect=zeilen.append), \
                mock.patch.object(fc, "bauen", side_effect=bauen), \
                mock.patch.object(app, "_forge_ng_nachsetzen", side_effect=ng):
            ok = app._forge_umwandeln(str(self.t / "quelle.pkg"), str(ziel), "Spiel", format_)
        return ok, gesehen, zeilen

    def test_aufgaben_1_bis_6_setzen_die_ng_vor_dem_ablegen_nach(self) -> None:
        ok, gesehen, _ = self._umwandeln("ffpkg")
        self.assertTrue(ok)
        self.assertEqual(1, len(gesehen))
        abbild, da = gesehen[0]
        self.assertTrue(da, "das fertige Abbild liegt im Arbeitsordner")
        self.assertTrue(os.path.basename(os.path.dirname(abbild)).startswith("ps5conv_forge_"), abbild)
        self.assertEqual(["Spiel.ffpkg"], os.listdir(self.t / "ziel"))

    def test_beim_paket_der_aufgaben_5_und_6_nicht(self) -> None:
        ok, gesehen, _ = self._umwandeln("pkg")
        self.assertTrue(ok)
        self.assertEqual([], gesehen)

    def test_zu_wenige_playgo_chunks_stehen_nach_dem_paket_als_warnung(self) -> None:
        """Forum 14.12.2026: Ein Paket mit weniger PlayGo-Chunks, als das Spiel nutzt, wartet an der Konsole auf einen "Download"."""
        ok, _, zeilen = self._umwandeln("pkg", playgo_zu_wenig=(6, 1))
        self.assertTrue(ok, "gebaut ist es trotzdem")
        warnung = _de("ps5pkg.forge_playgo_zu_wenig", spiel=6, paket=1) + "\n"
        self.assertEqual(warnung, zeilen[-1], "die letzte Zeile nach dem Ergebnis")
        self.assertTrue(warnung.startswith("⚠"))
        self.assertEqual("ergebnis_warnung", self.app._quelle_loeschen_sperre("quelle", str(self.t / "ziel" / "Spiel.pkg")),
                         "mit Warnung bleibt die Quelle")

    def _ueber_kopie(self, abbruch_nach_block: bool) -> "tuple[bool, list]":
        """``os.replace`` aus dem Arbeitsordner geht nicht (anderes Laufwerk): Das Paket wird neben das Ziel kopiert, ein Byte je Block."""
        from ps5_validator.utils import file_io
        echt_replace, echt_kopie = os.replace, file_io.datei_kopieren_abbrechbar
        bloecke: list = []

        def replace(quelle, nach, *a, **k):
            if os.path.basename(str(quelle)) == os.path.basename(str(nach)) == "Spiel.pkg":
                raise OSError(18, "anderes Laufwerk")
            return echt_replace(quelle, nach, *a, **k)

        def kopie(quelle, nach, *, abbruch, fortschritt=None):
            def weiter(kopiert, gesamt):
                bloecke.append(kopiert)
                if abbruch_nach_block:
                    self.app.is_running = False             # "Abbrechen" kommt, als der erste Block kopiert ist
                if fortschritt is not None:
                    fortschritt(kopiert, gesamt)
            return echt_kopie(quelle, nach, abbruch=abbruch, fortschritt=weiter)

        with mock.patch.object(os, "replace", side_effect=replace), mock.patch.object(file_io, "KOPIE_BLOCK", 1), \
                mock.patch.object(file_io, "datei_kopieren_abbrechbar", side_effect=kopie):
            ok, _, _ = self._umwandeln("pkg")
        return ok, bloecke

    def test_ueber_eine_kopie_neben_das_ziel(self) -> None:
        ok, bloecke = self._ueber_kopie(abbruch_nach_block=False)
        self.assertTrue(ok)
        self.assertEqual(list(range(1, len(b"abbild") + 1)), bloecke)
        self.assertEqual(["Spiel.pkg"], os.listdir(self.t / "ziel"))
        self.assertEqual(b"abbild", (self.t / "ziel" / "Spiel.pkg").read_bytes())

    def test_die_kopie_ist_ein_eigener_teilschritt_mit_eigener_uhr(self) -> None:
        """Vorher lief sie unter Forges Stufe "Abschliessen": Die Restzeit rechnete ab dem Beginn des ganzen Baus, und die Statuszeile
        nannte Dump Forge, waehrend das Programm kopierte (Pruefung 28.12.2026)."""
        ok, _ = self._ueber_kopie(abbruch_nach_block=False)
        self.assertTrue(ok)
        beginn = mock.call.teilschritt(_de("pkgquelle.schritt_ablegen", ziel="Spiel.pkg"))
        aufrufe = self.engine.mock_calls
        self.assertIn(beginn, aufrufe)
        staende = [a for a in aufrufe if a[0] == "teilschritt_stand"]
        self.assertEqual([mock.call.teilschritt_stand(float(n), 6.0) for n in range(1, 7)], staende, "Bytes der Kopie")
        self.assertLess(aufrufe.index(beginn), aufrufe.index(staende[0]), "der Teilschritt beginnt vor dem ersten Stand")
        self.assertEqual([_de("pkgquelle.status_ablegen", ziel="Spiel.pkg", prozent=p) for p in (16, 33, 50, 66, 83, 100)], self.status)
        self.assertFalse([z for z in self.status if "Dump Forge" in z])

    def test_abbrechen_waehrend_der_kopie_neben_das_ziel_legt_nichts_ab(self) -> None:
        """Bis zum 28.12.2026 kopierte ``shutil.copy2`` am Stueck - "Abbrechen" wirkte bei einem grossen Paket erst nach Minuten."""
        ok, bloecke = self._ueber_kopie(abbruch_nach_block=True)
        self.assertFalse(ok)
        self.assertEqual([1], bloecke, "nach dem ersten Block war Schluss")
        self.assertEqual([], os.listdir(self.t / "ziel"), "weder das Paket noch die halbe Kopie")

    def test_ohne_playgo_warnung_keine_zeile(self) -> None:
        ok, _, zeilen = self._umwandeln("pkg")
        self.assertTrue(ok)
        self.assertFalse([z for z in zeilen if "PlayGo" in z], zeilen)

    def test_ein_abbruch_beim_tausch_legt_nichts_ab(self) -> None:
        def abbrechen():
            self.app.is_running = False
            raise wz.Fehler("abgebrochen")
        ok, gesehen, _ = self._umwandeln("exfat", nachsetzen=abbrechen)
        self.assertFalse(ok)
        self.assertEqual(1, len(gesehen))
        self.assertEqual([], os.listdir(self.t / "ziel"), "auch der Arbeitsordner ist weg")

    def test_ein_unlesbares_abbild_nach_dem_tausch_ist_ein_fehler(self) -> None:
        def kaputt():
            raise wz.Fehler("Abbild unlesbar")
        ok, _, zeilen = self._umwandeln("ffpfsc", nachsetzen=kaputt)
        self.assertFalse(ok)
        self.assertEqual([], os.listdir(self.t / "ziel"))
        self.assertTrue(any("Abbild unlesbar" in z for z in zeilen), zeilen)


if __name__ == "__main__":
    unittest.main()
