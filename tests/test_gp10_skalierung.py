# -*- coding: utf-8 -*-
"""Anzeige ab 125 % und auf kleinen Bildschirmen (Messung vom 30.12.2026, 1366 x 768 bei 125 %).

* S1  Bibliothek: Karten und Liste behalten Platz; die Kopfkarte wird in einem niedrigen Fenster kompakt
* S2  Seite PKG / FPKG: STARTEN bleibt in allen Sprachen im Fenster (dritte Stufe des Zusammenrueckens)
* S3  Optionen, "Ausgabe & Vorgaben": rollbar, und nur das sichtbare Register rollt
* S4  Ein Fenster, das das Hauptfenster sperrt, bekommt auch die Tastatur
* S5  Reste-Karte: Die Knoepfe bleiben sichtbar, egal wie viele Reste es sind
* S6  SELF-Inspektor: Die Spaltenkoepfe passen in ihre Spalten
* S7  PKG zusammenfuegen: Die Frage warnt nicht vor einem Loeschen, das nicht stattfindet
"""
from __future__ import annotations

import ast
import re
import sys
import tkinter as tk
import types
import unittest
from pathlib import Path
from unittest import mock

import pytest  # noqa: F401  (Dialogsperre aus conftest)

PROJEKT = Path(__file__).resolve().parent.parent
if str(PROJEKT) not in sys.path:
    sys.path.insert(0, str(PROJEKT))

import pruefumgebung                                        # noqa: E402
pruefumgebung.umlenken("gp10_skalierung")

import PS5ImageConverter_Pro_FINAL_revised as APP           # noqa: E402
import test_gp5_mindestmass as mass                         # noqa: E402
import test_gp5_runde11 as r11                              # noqa: E402
from ps5_validator.ui import ps5_pkg_fenster, ps5_pkg_optionen  # noqa: E402
from ps5_validator.utils import bibliothek_app, reste_karte  # noqa: E402
from ps5_validator.utils.i18n import STRINGS, SUPPORTED_LANGUAGES  # noqa: E402

GUI = APP.PS5ConverterGUI
HAUPT = (PROJEKT / "PS5ImageConverter_Pro_FINAL_revised.py").read_text(encoding="utf-8")


def bei_125() -> bool:
    return float(tk._default_root.tk.call("tk", "scaling")) >= 1.5


class _MitProgramm(unittest.TestCase):
    ruhen = r11.MindesthoeheTests.ruhen
    sprache = r11.MindesthoeheTests.sprache

    @classmethod
    def setUpClass(cls) -> None:
        cls.root = tk._default_root or tk.Tk()
        cls.root.withdraw()
        cls.app = GUI(cls.root)
        cls.app._current_language = "de"

    def zeigen(self, masse: str) -> None:
        self.root.deiconify()
        self.addCleanup(self.root.withdraw)
        self.root.state("normal")
        self.root.geometry(masse)
        self.ruhen(0.4)

    def tearDown(self) -> None:
        for w in list(self.root.winfo_children()):
            if isinstance(w, tk.Toplevel) and w.winfo_viewable():
                w.destroy()


# ------------------------------------------------------------------------------------------------------------- S1
class BibliothekTests(_MitProgramm):
    def setUp(self) -> None:
        self.einst = {"library_scan_folders": ["C:\\Spiele", "D:\\Dumps"], "library_quelle": "pc", "library_ansicht": "kacheln"}
        alt = self.app._load_setting
        for name, ersatz in (("_load_setting", lambda k, v=None: self.einst.get(k, alt(k, v))),
                             ("_save_setting", lambda k, v: self.einst.__setitem__(k, v)),
                             ("_metadaten_online_erlaubt", lambda *_a, **_k: False)):
            p = mock.patch.object(self.app, name, ersatz)
            p.start()
            self.addCleanup(p.stop)
        self.zeigen("1260x700+0+0")
        self.addCleanup(self.app._ansicht_setzen, "umwandeln")
        self.addCleanup(self.app._konsole_seite_setzen, "uebersicht")
        self.app._ansicht_setzen("konsole")
        self.app._konsole_seite_setzen("bibliothek")
        self.z = self.app._bibliothek
        self.z["ordnerliste"].delete(0, "end")
        self.z["ordnerliste"].insert("end", *self.einst["library_scan_folders"])
        self.z["ansicht"].pop("ordner_offen", None)

    def niedrig(self, an: bool) -> None:
        """Unabhaengig von Bildschirm und Skalierung: Die Schwelle liegt weit ueber oder unter jeder Fensterhoehe."""
        p = mock.patch.multiple(GUI, _BIBLIOTHEK_NIEDRIG=9000 if an else 1, _BIBLIOTHEK_REST=-9000)
        p.start()
        self.addCleanup(p.stop)
        self.z["ansicht"]["bedarf"] = 0                      # der gemerkte Bedarf stammt noch von der echten Vorgabe
        breite = self.root.winfo_width()
        self.root.geometry("%dx%d" % (breite + (7 if breite % 2 else 5), self.root.winfo_height()))      # ein echtes <Configure>
        self.app._bibliothek_seite.event_generate("<Configure>")
        self.ruhen(0.5)

    def _da(self, w) -> bool:
        return bool(w.winfo_manager())

    def test_im_kleinsten_fenster_bleibt_platz_fuer_karten_und_liste(self) -> None:
        """Vorher 0 px bei 125 %: Die Kopfkarte fuellte die Seite."""
        self.z["eintraege"][:] = [{"path": "C:\\x%d.ffpfsc" % i, "kind": "ffpfsc", "name": "Spiel %d" % i, "size": 1, "meta": {}}
                                  for i in range(4)]
        self.addCleanup(self.z["eintraege"].clear)
        self.z["filtern"]()
        for art, flaeche in (("kacheln", self.z["kachelflaeche"]), ("liste", self.z["liste"])):
            with self.subTest(ansicht=art):
                self.z["ansicht_waehlen"](art)
                self.ruhen(0.6)
                self.assertTrue(flaeche.winfo_ismapped())
                self.assertGreaterEqual(flaeche.winfo_height(), 120)
        self.z["ansicht_waehlen"]("kacheln")

    def test_braucht_die_kopfkarte_zu_viel_wird_sie_auch_in_einem_hohen_fenster_kompakt(self) -> None:
        """Linux bei 100 %: Mit breiterer Schrift bricht die Karte um; der Liste blieben 57 px."""
        self.niedrig(False)
        self.assertFalse(self.z["ansicht"].get("niedrig"))
        with mock.patch.multiple(GUI, _BIBLIOTHEK_NIEDRIG=1, _BIBLIOTHEK_REST=600):
            self.root.geometry("1262x700")
            self.app._bibliothek_seite.event_generate("<Configure>")
            self.ruhen(0.8)
            self.assertTrue(self.z["ansicht"].get("niedrig"))
            bedarf = self.z["ansicht"]["bedarf"]
            self.root.geometry("1266x700")
            self.ruhen(0.5)
            self.assertTrue(self.z["ansicht"].get("niedrig"), "sie springt nicht hin und her")
            self.assertEqual(bedarf, self.z["ansicht"]["bedarf"])

    def test_niedrig_ist_die_karte_kompakt_und_die_ordnerzeile_zu(self) -> None:
        self.niedrig(False)
        hoch = self.z["kopf"].winfo_reqheight()
        self.assertFalse(self._da(self.z["ordner_knopf"]))
        self.assertTrue(self._da(self.z["ordnerzeile"]))
        self.niedrig(True)
        self.assertLess(self.z["kopf"].winfo_reqheight(), hoch - 100)
        self.assertTrue(self._da(self.z["ordner_knopf"]))
        self.assertFalse(self._da(self.z["ordnerzeile"]))
        self.z["ordner_knopf"]._command()
        self.ruhen(0.3)
        self.assertTrue(self._da(self.z["ordnerzeile"]), "auf Knopfdruck")
        self.z["ordner_knopf"]._command()
        self.ruhen(0.3)
        self.assertFalse(self._da(self.z["ordnerzeile"]))
        self.niedrig(False)
        self.assertEqual(hoch, self.z["kopf"].winfo_reqheight(), "zurueck wie vorher")
        self.assertTrue(self._da(self.z["ordnerzeile"]))
        self.assertFalse(self._da(self.z["ordner_knopf"]))

    def test_ohne_ordner_bleibt_die_zeile_stehen(self) -> None:
        """Sonst faende ein neuer Anwender den Knopf "Ordner hinzufuegen" nicht."""
        self.niedrig(False)
        self.z["ordnerliste"].delete(0, "end")
        self.niedrig(True)
        self.assertTrue(self._da(self.z["ordnerzeile"]))
        self.assertFalse(self._da(self.z["ordner_knopf"]))
        knopf = next(k for k in self._unter(self.z["ordnerzeile"])
                     if getattr(k, "_text", "") == STRINGS["library.add_folder_button"]["de"])
        with mock.patch.object(APP.filedialog, "askdirectory", return_value="C:\\Neu"):
            knopf._command()
        self.ruhen(0.3)
        self.assertTrue(self._da(self.z["ordnerzeile"]), "wer gerade Ordner eintraegt, behaelt die Zeile")
        self.assertTrue(self._da(self.z["ordner_knopf"]))

    def _unter(self, w):
        for k in w.winfo_children():
            yield k
            yield from self._unter(k)

    def test_bei_der_quelle_ps5_steht_die_adresse_da(self) -> None:
        self.niedrig(True)
        self.addCleanup(lambda: (self.z["quelle"].set("pc"), self.z["quelle_gewechselt"]()))
        with mock.patch.object(self.app, "_bibliothek_ps5_adresse", return_value=""), \
                mock.patch.object(APP.threading, "Thread"):
            self.z["quelle"].set("ps5")
            self.z["quelle_gewechselt"]()
        self.assertTrue(self._da(self.z["adresse"]["zeile"]))
        self.assertFalse(self._da(self.z["ordnerzeile"]))
        self.assertFalse(self._da(self.z["ordner_knopf"]))

    def test_eine_lange_zaehlzeile_steht_unter_dem_titel_und_bricht_um(self) -> None:
        kopf = self.z["kopf"]
        self.niedrig(True)
        self.addCleanup(kopf.beschriften, None, kopf.unter_text())
        kopf.beschriften(unter="4 Spiele")
        self.ruhen(0.2)
        titel, unter = (kopf.kopf.bbox(kopf._ids[n]) for n in ("titel", "unter"))
        self.assertGreater(unter[0], titel[2], "kurz: daneben")
        kopf.beschriften(unter="Noch keine Titel und noch viel mehr Worte " * 4)
        self.ruhen(0.3)
        unter = kopf.kopf.bbox(kopf._ids["unter"])
        self.assertGreaterEqual(unter[1], titel[3] - 12, "lang: darunter")
        self.assertLessEqual(unter[2], kopf.kopf.winfo_width() + 2, "nichts abgeschnitten")
        self.assertLessEqual(unter[3], kopf.kopf.winfo_height())


# ------------------------------------------------------------------------------------------------------------- S2
@mass.nur_windows
class NiedrigsterBildschirmTests(mass.MindestmassTests):
    """1366 x 768 bei 125 % (bei 100 % entspricht dem ein noch niedrigerer Arbeitsbereich)."""

    def setUp(self) -> None:
        super().setUp()
        self.bildschirm(1366, 720 if bei_125() else 690)
        if bei_125():
            self.addCleanup(self.root.maxsize, *self.root.maxsize())
            self.root.maxsize(1366, 768)

    def test_starten_liegt_in_jeder_sprache_im_fenster(self) -> None:
        for bereich, oeffnen in (("ps5", self.ps5), ("ps4", self.ps4)):
            for sprache in SUPPORTED_LANGUAGES:
                with self.subTest(bereich=bereich, sprache=sprache):
                    self.sprache(sprache)
                    fenster = oeffnen()
                    self.assertEqual(3, self.seite._eng)
                    unten = self.root.winfo_rooty() + self.root.winfo_height()
                    letzte = fenster.start_knopf if bereich == "ps5" else fenster.balken
                    self.assertLess(letzte.winfo_rooty() + letzte.winfo_height(), unten - 25)

    def test_auf_einem_grossen_bildschirm_steht_alles_wieder_wie_vorher(self) -> None:
        ps5 = self.ps5()
        self.assertEqual("", self.seite._titel.winfo_manager())
        self.assertNotIn("\n", ps5.einbau.format_hinweis.cget("text"))
        ps4 = self.ps4()
        self.assertEqual(2, int(str(ps4.liste.cget("height"))))
        self.root.maxsize(3840, 2400)
        self.bildschirm(3840, 2360)
        self.seite._neu_messen()
        self.ruhen(1.2)
        self.assertEqual(0, self.seite._eng)
        self.assertEqual("grid", self.seite._titel.winfo_manager())
        self.assertEqual((4, 20), (int(str(ps4.liste.cget("height"))), int(str(ps4.format_box.cget("width")))))
        self.assertEqual((24, 10), ps4.einstell._abstand)
        self.assertEqual(ps5._format_hinweis(), ps5.einbau.format_hinweis.cget("text"))
        self.assertIn("9" if not bei_125() else "", str(ps5.paket_playgo.cget("font")))

    # Die geerbten Pruefungen laufen schon in ihrer eigenen Datei.
    test_die_seite_hat_eine_mindestbreite_und_gibt_sie_zurueck = None
    test_auf_1080p_passt_der_ps4_bereich_in_voller_breite = None
    test_auf_sehr_niedrigem_bildschirm_rueckt_alles_zusammen_und_wieder_zurueck = None
    test_eine_neue_zeile_in_der_karte_laesst_das_fenster_wachsen = None
    test_ausgeblendete_teile_bleiben_beim_zusammenruecken_ausgeblendet = None


class HakenAnordnungTests(unittest.TestCase):
    """Fuenf Haken in Breiten wie auf Deutsch und Franzoesisch, 724 px Platz."""

    def _ort(self, breiten: dict, engste: bool, platz: int = 724) -> dict:
        f = ps5_pkg_fenster.Ps5PkgFenster.__new__(ps5_pkg_fenster.Ps5PkgFenster)
        ort: dict = {}
        f.nach_erfolg_haken = {
            n: types.SimpleNamespace(winfo_reqwidth=lambda b=b: b, grid_remove=lambda: None,
                                     grid=lambda n=n, **k: ort.__setitem__(n, (k["row"], k["column"], k.get("columnspan", 1))))
            for n, b in breiten.items()}
        f._knapp = f._engste = engste
        f._haken_anordnen(platz)
        return ort

    DE = {"ueberschreiben": 203, "arbeitskopie": 424, "herunterfahren": 374, "senden": 376, "loeschen": 196}
    FR = {"ueberschreiben": 152, "arbeitskopie": 570, "herunterfahren": 275, "senden": 328, "loeschen": 244}

    def test_drei_zeilen_statt_fuenf(self) -> None:
        self.assertEqual(5, 1 + max(z for z, _s, _n in self._ort(self.DE, False).values()), "sonst unveraendert untereinander")
        self.assertEqual({"arbeitskopie": (0, 0, 1), "herunterfahren": (1, 0, 1), "senden": (2, 0, 1),
                          "ueberschreiben": (0, 1, 1), "loeschen": (1, 1, 1)}, self._ort(self.DE, True))

    def test_der_laengste_bekommt_wenn_noetig_eine_zeile_fuer_sich(self) -> None:
        self.assertEqual({"arbeitskopie": (0, 0, 2), "herunterfahren": (1, 0, 1), "senden": (2, 0, 1),
                          "ueberschreiben": (1, 1, 1), "loeschen": (2, 1, 1)}, self._ort(self.FR, True))

    def test_passt_nichts_nebeneinander_bleiben_sie_untereinander(self) -> None:
        self.assertEqual([0, 1, 2, 3, 4], sorted(z for z, _s, _n in self._ort(self.FR, True, 400).values()))


# ------------------------------------------------------------------------------------------------------------- S3
class RollflaechenTests(_MitProgramm):
    def test_nur_die_sichtbare_rollflaeche_reagiert_auf_das_rad(self) -> None:
        self.zeigen("1260x700+0+0")
        oben = tk.Toplevel(self.root)
        self.addCleanup(oben.destroy)
        oben.geometry("400x200+0+0")
        flaechen = []
        for _ in range(2):
            aussen, inhalt = self.app._build_scrollable_body(oben)
            tk.Frame(inhalt, height=2000, width=100).pack()
            aussen.grid(row=0, column=0, sticky="nsew")
            flaechen.append((aussen, inhalt.master))
        oben.rowconfigure(0, weight=1)
        flaechen[0][0].grid_remove()
        self.ruhen(0.4)
        oben.event_generate("<MouseWheel>", delta=-360, x=5, y=5)
        self.ruhen(0.2)
        self.assertEqual(0.0, flaechen[0][1].yview()[0], "das ausgeblendete Register bleibt stehen")
        self.assertGreater(flaechen[1][1].yview()[0], 0.0)

    def test_das_register_ausgabe_liegt_in_einer_rollflaeche_und_nur_eines_ist_eingeblendet(self) -> None:
        quelle = Path(ps5_pkg_optionen.__file__).read_text(encoding="utf-8")
        for name in ("_register_ausgabe", "_register_bau"):
            with self.subTest(register=name):
                koerper = re.search(r"def %s\(.*?(?=\n    def )" % name, quelle, re.S).group(0)
                self.assertIn("_build_scrollable_body(karte)", koerper)
        d = types.SimpleNamespace(c={"fg_accent": "#fff", "fg_secondary": "#aaa", "bg_main": "#000"}, _register_tabs={},
                                  _register_rahmen={n: mock.Mock(name=n) for n in ("ausgabe", "bau")})
        ps5_pkg_optionen.Optionen.zeigen(d, "bau")
        d._register_rahmen["bau"].grid.assert_called_once_with()
        d._register_rahmen["ausgabe"].grid_remove.assert_called_once_with()


# ------------------------------------------------------------------------------------------------------------- S4
class TastaturTests(_MitProgramm):
    def test_nach_jeder_sperre_bekommt_das_fenster_die_tastatur(self) -> None:
        """Jede Funktion des Hauptmoduls, die ein eigenes Fenster sperrt (``grab_set``), setzt auch den Fokus."""
        zeilen = HAUPT.splitlines()
        sperren = [i for i, z in enumerate(zeilen, 1) if re.fullmatch(r"\s*[\w.]+\.grab_set\(\)\s*(#.*)?", z)]
        self.assertGreater(len(sperren), 10)
        funktionen = [f for f in ast.walk(ast.parse(HAUPT)) if isinstance(f, ast.FunctionDef)]
        ohne = []
        for zeile in sperren:
            f = max((f for f in funktionen if f.lineno <= zeile <= f.end_lineno), key=lambda f: f.lineno)
            danach = "\n".join(zeilen[zeile - 1:f.end_lineno])
            if not re.search(r"_dialog_fokus\(|focus_force\(|focus_set\(", danach):
                ohne.append((f.name, zeile))
        self.assertEqual([], ohne)

    def _gui(self, vordergrund: bool):
        g = GUI.__new__(GUI)
        g.root = mock.Mock()
        g.root.focus_displayof.return_value = object() if vordergrund else None
        return g

    def test_ein_feld_das_den_fokus_schon_hat_behaelt_ihn(self) -> None:
        feld, fenster = mock.Mock(), mock.Mock()
        fenster.focus_lastfor.return_value = feld
        self._gui(True)._dialog_fokus(fenster)
        feld.focus_force.assert_called_once_with()
        fenster.focus_force.assert_not_called()

    def test_einem_anderen_programm_wird_die_tastatur_nicht_genommen(self) -> None:
        fenster = mock.Mock()
        fenster.focus_lastfor.return_value = fenster
        self._gui(False)._dialog_fokus(fenster)
        fenster.focus_force.assert_not_called()
        fenster.focus_set.assert_called_once_with()

    def test_ein_schon_geschlossenes_fenster_stoert_nicht(self) -> None:
        fenster = mock.Mock()
        fenster.focus_lastfor.side_effect = tk.TclError("bad window path name")
        self._gui(True)._dialog_fokus(fenster)


# ------------------------------------------------------------------------------------------------------------- S5
class ResteKarteTests(_MitProgramm):
    def test_bei_acht_resten_sind_beide_knoepfe_zu_sehen(self) -> None:
        self.zeigen("1260x700+0+0")
        reste = [reste_karte.Rest(pfad="C:\\Ziel\\Ein recht langer Name %d\\rest" % i, bytes=5, ordner=True, art=reste_karte.ART_NEBEN)
                 for i in range(8)]
        vorher = set(self.root.winfo_children())
        self.app._reste_karte_zeigen(reste, "C:\\Quelle")
        self.ruhen(0.6)
        fenster = next(w for w in self.root.winfo_children() if w not in vorher and isinstance(w, tk.Toplevel))
        self.addCleanup(lambda: fenster.winfo_exists() and fenster.destroy())
        unten = fenster.winfo_rooty() + fenster.winfo_height()
        gefunden = []
        for w in self._unter(fenster):
            text = str(getattr(w, "_text", "") or (w.cget("text") if "text" in w.keys() else ""))
            if text in (STRINGS["reste.entfernen"]["de"], STRINGS["reste.behalten"]["de"]):
                gefunden.append(text)
                self.assertTrue(w.winfo_viewable(), text)
                self.assertLessEqual(w.winfo_rooty() + w.winfo_height(), unten, text)
        self.assertEqual(2, len(set(gefunden)))

    def _unter(self, w):
        for k in w.winfo_children():
            yield k
            yield from self._unter(k)


# --------------------------------------------------------------------------------------------------------- S6, S7
class TabellenUndFragenTests(unittest.TestCase):
    def test_der_self_inspektor_sichert_seine_spalten(self) -> None:
        koerper = re.search(r"def _render_self_inspector_window\(.*?(?=\n    def )", HAUPT, re.S).group(0)
        self.assertIn('tree.spalten_sichern(inhalt=("offset",))', koerper)
        self.assertLess(koerper.index("tree.insert("), koerper.index("spalten_sichern("), "erst fuellen, dann messen")

    def test_die_frage_beim_zusammenfuegen_kuendigt_kein_loeschen_an(self) -> None:
        for sprache in SUPPORTED_LANGUAGES:
            with self.subTest(sprache=sprache):
                text = STRINGS["pkg_merger.ask_overwrite_one"][sprache]
                self.assertIn("{path}", text)
                self.assertIsNone(re.search(r"gelösch|delet|elimin|supprim", text, re.I))
        anfang = HAUPT.index('self._t("pkg_merger.ask_overwrite_many"')
        self.assertIn('self._t("pkg_merger.ask_overwrite_one"', HAUPT[anfang - 700:anfang])


class KopfKarteTests(_MitProgramm):
    def test_kompakt_und_zurueck(self) -> None:
        oben = tk.Toplevel(self.root)
        self.addCleanup(oben.destroy)
        zeichner = bibliothek_app.AppZeichner(self.root, lambda: bibliothek_app.PALETTE, APP.UI_SCHRIFT, APP.pt)
        karte = bibliothek_app.KopfKarte(oben, zeichner, titel="Bibliothek", unter="3 Spiele")
        karte.pack(fill="x")
        oben.geometry("900x500+0+0")
        self.ruhen(0.3)
        vorher = (karte.winfo_reqheight(), karte.kopf.coords(karte._ids["titel"]), karte.kopf.coords(karte._ids["unter"]))
        karte.kompakt_setzen(True)
        self.ruhen(0.3)
        self.assertLess(karte.winfo_reqheight(), vorher[0] * 0.6)
        self.assertEqual("hidden", karte.kopf.itemcget(karte._ids["abzeichen"], "state"))
        karte.kompakt_setzen(False)
        self.ruhen(0.3)
        self.assertEqual(vorher, (karte.winfo_reqheight(), karte.kopf.coords(karte._ids["titel"]),
                                  karte.kopf.coords(karte._ids["unter"])))


if __name__ == "__main__":
    unittest.main()
