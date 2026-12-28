# -*- coding: utf-8 -*-
"""Gesamtpruefung 28.12.2026, Nachtrag 2: die zuerst belassenen Punkte (Diagnosebericht, ps4ffpsc, ...)."""
from __future__ import annotations

import importlib.util
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

PROJEKT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJEKT))

import pruefumgebung                                        # noqa: E402
pruefumgebung.umlenken("gp7_zehn")
import PS5ImageConverter_Pro_FINAL_revised as APP           # noqa: E402
from ps5_validator.utils import authenticode, i18n          # noqa: E402

try:
    import tkinter as tk
    _WURZEL = tk._default_root or tk.Tk()
    _WURZEL.withdraw()
    _TK_DA = True
except Exception:  # noqa: BLE001
    _WURZEL = None
    _TK_DA = False

GUI = APP.PS5ConverterGUI
SPRACHEN = ("de", "en", "es", "it", "fr")


def _alle(widget):
    for kind in widget.winfo_children():
        yield kind
        yield from _alle(kind)


@unittest.skipUnless(_TK_DA, "Keine Anzeige verfuegbar")
class DiagnoseberichtHinweisTests(unittest.TestCase):
    """Der Bericht nennt Benutzerpfade und die Adresse der PS5 - das Fenster sagt es, bevor ihn jemand weitergibt."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.app = GUI(_WURZEL)

    def _fenster(self, sprache: str):
        self.app._current_language = sprache
        vorher = set(_WURZEL.winfo_children())
        self.app._render_diagnostic_report_window(os.path.join("ordner", "Diagnosebericht_x.txt"), "Zeile 1\nZeile 2\n" * 80)
        neu = [w for w in _WURZEL.winfo_children() if w not in vorher and isinstance(w, tk.Toplevel)]
        self.assertEqual(1, len(neu))
        self.addCleanup(lambda: neu[0].winfo_exists() and neu[0].destroy())
        return neu[0]

    def tearDown(self) -> None:
        self.app._current_language = "de"

    def test_der_hinweis_steht_im_fenster_in_jeder_sprache(self) -> None:
        for sprache in SPRACHEN:
            with self.subTest(sprache=sprache):
                fenster = self._fenster(sprache)
                soll = i18n.STRINGS["diagnostics.privacy_hint"][sprache]
                texte = [str(w.cget("text")) for w in _alle(fenster) if isinstance(w, tk.Label)]
                self.assertIn(soll, texte)
                fenster.destroy()

    def test_der_hinweis_nennt_benutzername_und_ps5(self) -> None:
        for sprache in SPRACHEN:
            with self.subTest(sprache=sprache):
                text = i18n.STRINGS["diagnostics.privacy_hint"][sprache]
                self.assertIn("PS5", text)
                self.assertNotIn("{", text)
        self.assertIn("Benutzername", i18n.STRINGS["diagnostics.privacy_hint"]["de"])

    def test_hinweis_und_knoepfe_bleiben_bei_mindestgroesse_im_fenster(self) -> None:
        """Bei 560 x 420 (der Mindestgroesse) nimmt das Textfeld den Rest - Hinweis und Knopfreihe stehen ganz im Fenster."""
        fenster = self._fenster("de")
        fenster.deiconify()
        fenster.geometry("560x420")
        for _ in range(6):
            _WURZEL.update()
        soll = i18n.STRINGS["diagnostics.privacy_hint"]["de"]
        hinweis = next(w for w in _alle(fenster) if isinstance(w, tk.Label) and str(w.cget("text")) == soll)
        unten = fenster.winfo_rooty() + fenster.winfo_height()
        rechts = fenster.winfo_rootx() + fenster.winfo_width()
        self.assertLessEqual(hinweis.winfo_rooty() + hinweis.winfo_height(), unten)
        self.assertLessEqual(hinweis.winfo_rootx() + hinweis.winfo_reqwidth(), rechts + 1, "Der Hinweis ist nicht umgebrochen.")
        knoepfe = [w for w in _alle(fenster) if w.winfo_class() in ("TButton", "Button", "Canvas")
                   and w.winfo_rooty() > hinweis.winfo_rooty()]
        self.assertTrue(knoepfe, "Unter dem Hinweis steht keine Knopfreihe.")
        for knopf in knoepfe:
            self.assertLessEqual(knopf.winfo_rooty() + knopf.winfo_height(), unten)


class Ps4ffpscBefehlTests(unittest.TestCase):
    """Das eingebettete ps4ffpsc startet ``taskkill`` nicht mehr mit dem blossen Namen (Windows sucht den zuerst im Arbeitsordner)."""

    @classmethod
    def setUpClass(cls) -> None:
        datei = sorted(PROJEKT.glob("PS4FFPFSC-*/ps4ffpsc/runtime.py"))[-1]
        spez = importlib.util.spec_from_file_location("gp7_zehn_ps4ffpsc_runtime", datei)
        cls.runtime = importlib.util.module_from_spec(spez)
        spez.loader.exec_module(cls.runtime)

    def _befehl(self) -> "list[str]":
        with mock.patch.object(self.runtime.subprocess, "run", return_value=mock.Mock(returncode=0)) as lauf:
            self.assertTrue(self.runtime.terminate_process_tree(4711, platform_name="win32"))
        (befehl,), _schluessel = lauf.call_args
        return befehl

    @unittest.skipUnless(sys.platform == "win32", "Den Systemordner gibt es nur unter Windows.")
    def test_taskkill_kommt_aus_dem_systemordner(self) -> None:
        befehl = self._befehl()
        self.assertEqual(os.path.normcase(authenticode.systembefehl("taskkill")), os.path.normcase(befehl[0]))
        self.assertTrue(os.path.isabs(befehl[0]))
        self.assertEqual(["/PID", "4711", "/T", "/F"], befehl[1:])

    def test_ohne_systemordner_bleibt_der_blosse_name(self) -> None:
        """Laesst sich der Ordner nicht bestimmen, bricht nichts - dann gilt wie bisher der Suchpfad."""
        import ctypes
        with mock.patch.object(ctypes, "create_unicode_buffer", side_effect=OSError("kein Windows")):
            self.assertEqual("taskkill", self.runtime.windows_system_command("taskkill"))
            self.assertEqual("taskkill", self._befehl()[0])

    def test_ein_fehlender_befehl_wird_nicht_als_pfad_geliefert(self) -> None:
        self.assertEqual("gibtesnicht_gp7", self.runtime.windows_system_command("gibtesnicht_gp7"))


#: Die ersten 40 Bytes echter Baende und Archive (RAR 6.24, gebaut am 28.12.2026) - daran haengt, was als Band gilt.
_K = {name: bytes.fromhex(kopf) for name, kopf in {
    "5_band1": "526172211a07010090824b7b0c0105080107010199df928000ad1adf132d02130bd6de120480cc3a",
    "5_band2": "526172211a0701007f2020650d010508030107010199df9280001434bf0d2d021b0bd5de120480cc",
    "5_allein": "526172211a070100ef919e680c010508000701019ccdba800012f356d72d02030b80cc3a0480cc3a",
    "5_verschluesselt": "526172211a07010048bba40921040000010f5b93f6244ad8bd8fe8a3df090ebf1f3ac44bda1caaaa",
    "4_alt_band1": "526172211a0700b2ef7301010d00000000000000f3bf7422903400a4af040000a60e0002e0ac5be0",
    "4_alt_band2": "526172211a0700f1fb7301000d0000000000000061af7423903400a4af040000a60e0002be8e5094",
    "4_allein": "526172211a0700cf907300000d000000000000001a28742090340000a60e0000a60e0002c0938e67",
    "4_neu_band1": "526172211a07005a6e7311010d00000000000000f3bf7422903400a4af040000a60e0002e0ac5be0",
    "4_neu_band2": "526172211a0700197a7311000d0000000000000061af7423903400a4af040000a60e0002be8e5094",
}.items()}


class _MitOrdner(unittest.TestCase):
    def setUp(self) -> None:
        import tempfile
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.ordner = Path(self._tmp.name)

    def lege(self, **dateien: str) -> None:
        """``name=Kopf``: eine Datei mit diesem Kopf (Schluessel von ``_K``) oder, bei ``"text"``, ohne RAR-Kennung."""
        for name, kopf in dateien.items():
            (self.ordner / name.replace("__", ".")).write_bytes((_K[kopf] if kopf in _K else b"kein Archiv ") + bytes(300))

    def namen(self, pfade) -> "list[str]":
        return [os.path.basename(p) for p in pfade]


class RarBandTests(_MitOrdner):
    """Was ein Band eines mehrteiligen RAR ist, sagt sein Kopf - gemessen an echten Archiven beider Formate."""

    def test_der_kopf_entscheidet(self) -> None:
        from ps5_validator.utils import archiv_quelle as aq
        soll = {"5_band1": True, "5_band2": True, "5_allein": False, "5_verschluesselt": None, "4_alt_band1": True,
                "4_alt_band2": True, "4_allein": False, "4_neu_band1": True, "4_neu_band2": True}
        for name, erwartet in soll.items():
            with self.subTest(kopf=name):
                self.lege(**{"x__rar": name})
                self.assertIs(erwartet, aq._rar_band(str(self.ordner / "x.rar")))
        self.lege(**{"x__rar": "text"})
        self.assertIs(False, aq._rar_band(str(self.ordner / "x.rar")))
        self.assertIs(False, aq._rar_band(str(self.ordner / "fehlt.rar")))
        (self.ordner / "kurz.rar").write_bytes(_K["5_band1"][:13])
        self.assertIsNone(aq._rar_band(str(self.ordner / "kurz.rar")))

    def test_neue_zaehlung_alle_weiteren_teile_in_der_reihenfolge_der_nummern(self) -> None:
        from ps5_validator.utils import archiv_quelle as aq
        self.lege(spiel__part1__rar="5_band1", spiel__part2__rar="5_band2", spiel__part10__rar="5_band2", spiel__part3__rar="5_band2",
                  anderes__part2__rar="5_band2", spiel__part4__txt="5_band2", spiel__part5__rar="text", spiel__part6__rar="5_allein")
        self.assertEqual(["spiel.part2.rar", "spiel.part3.rar", "spiel.part10.rar"],
                         self.namen(aq.rar_weitere_teile(str(self.ordner / "spiel.part1.rar"))))
        self.assertEqual([], aq.rar_weitere_teile(str(self.ordner / "spiel.part2.rar")), "ein spaeterer Teil ist kein Anfang")

    def test_neue_zaehlung_mit_fuehrenden_nullen_und_rar4(self) -> None:
        from ps5_validator.utils import archiv_quelle as aq
        self.lege(a__part01__rar="4_neu_band1", a__part02__rar="4_neu_band2", a__part03__rar="4_neu_band2")
        self.assertEqual(["a.part02.rar", "a.part03.rar"], self.namen(aq.rar_weitere_teile(str(self.ordner / "a.part01.rar"))))
        self.assertEqual("a.part01.rar", os.path.basename(aq.rar_erster_teil(str(self.ordner / "a.part03.rar"))))

    def test_alte_zaehlung(self) -> None:
        from ps5_validator.utils import archiv_quelle as aq
        self.lege(spiel__rar="4_alt_band1", spiel__r00="4_alt_band2", spiel__r01="4_alt_band2", spiel__s00="4_alt_band2",
                  spiel__r02="text", fremd__r00="4_alt_band2")
        self.assertEqual(["spiel.r00", "spiel.r01", "spiel.s00"], self.namen(aq.rar_weitere_teile(str(self.ordner / "spiel.rar"))))
        self.assertEqual("spiel.rar", os.path.basename(aq.rar_erster_teil(str(self.ordner / "spiel.r01"))))
        self.assertEqual("", aq.rar_erster_teil(str(self.ordner / "spiel.r02")), "eine Datei ohne RAR-Kopf ist kein Band")

    def test_ein_einteiliges_archiv_hat_keine_weiteren_teile_auch_wenn_namen_dazu_passen(self) -> None:
        from ps5_validator.utils import archiv_quelle as aq
        self.lege(spiel__rar="4_allein", spiel__r00="4_alt_band2", solo__part1__rar="5_allein", solo__part2__rar="5_band2",
                  text__part1__rar="text", text__part2__rar="5_band2")
        for name in ("spiel.rar", "solo.part1.rar", "text.part1.rar"):
            with self.subTest(name=name):
                self.assertEqual([], aq.rar_weitere_teile(str(self.ordner / name)))
        self.lege(einzeln__part2__rar="5_allein")
        self.assertEqual("", aq.rar_erster_teil(str(self.ordner / "einzeln.part2.rar")), "heisst nur so, ist aber ein ganzes Archiv")
        self.assertEqual("", aq.rar_erster_teil(str(self.ordner / "solo.part1.rar")))

    def test_verschluesselte_koepfe_zaehlen_nach_dem_namen_nur_in_der_neuen_zaehlung(self) -> None:
        from ps5_validator.utils import archiv_quelle as aq
        self.lege(g__part1__rar="5_verschluesselt", g__part2__rar="5_verschluesselt", h__rar="5_verschluesselt",
                  h__r00="5_verschluesselt")
        self.assertEqual(["g.part2.rar"], self.namen(aq.rar_weitere_teile(str(self.ordner / "g.part1.rar"))))
        self.assertEqual("g.part1.rar", os.path.basename(aq.rar_erster_teil(str(self.ordner / "g.part2.rar"))))
        self.assertEqual([], aq.rar_weitere_teile(str(self.ordner / "h.rar")))
        self.assertEqual("", aq.rar_erster_teil(str(self.ordner / "h.r00")))

    def test_alle_teile_zusammen_gewaehlt_sind_ein_archiv(self) -> None:
        from ps5_validator.utils import archiv_quelle as aq
        self.lege(spiel__part1__rar="5_band1", spiel__part2__rar="5_band2", spiel__part3__rar="5_band2", waise__part2__rar="5_band2")
        pfade = [str(self.ordner / n) for n in ("spiel.part2.rar", "spiel.part1.rar", "spiel.part3.rar", "waise.part2.rar")]
        self.assertEqual(["spiel.part1.rar", "waise.part2.rar"], self.namen(aq.ohne_folgeteile(pfade)))
        self.assertEqual(["spiel.part2.rar"], self.namen(aq.ohne_folgeteile(pfade[:1])), "ohne den ersten Teil bleibt er stehen")


@unittest.skipUnless(_TK_DA, "Keine Anzeige verfuegbar")
class RarQuelleTests(_MitOrdner):
    """Mehrteiliges RAR als Quelle: Frage, Loeschen und Meldungen kennen alle Teile."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.app = GUI(_WURZEL)
        cls.app._current_language = "de"

    def setUp(self) -> None:
        super().setUp()
        self.lege(spiel__part1__rar="5_band1", spiel__part2__rar="5_band2", spiel__part3__rar="5_band2", allein__rar="5_allein")
        self.erster = str(self.ordner / "spiel.part1.rar")
        self.ergebnis = self.ordner / "ziel" / "SPIEL.exfat"
        self.ergebnis.parent.mkdir()
        self.ergebnis.write_bytes(b"x" * 64)
        self.zeilen: "list[str]" = []
        for name, wert in (("_append_to_log", lambda text, *_a, **_k: self.zeilen.append(text)), ("_set_status", lambda *_a, **_k: None)):
            flicken = mock.patch.object(self.app, name, wert)
            flicken.start()
            self.addCleanup(flicken.stop)
        self.app._lauf_quelle_loeschen = True
        self.addCleanup(setattr, self.app, "_lauf_quelle_loeschen", False)

    def _loeschen(self, quelle: str) -> bool:
        from ps5_validator.utils import quelle_loeschen
        return self.app._quelle_nach_erfolg_loeschen(quelle, str(self.ergebnis), quelle_loeschen.stempel_nehmen(quelle))

    def _da(self) -> "list[str]":
        return sorted(p.name for p in self.ordner.iterdir() if p.is_file())

    def test_nach_erfolg_verschwinden_alle_teile(self) -> None:
        self.assertTrue(self._loeschen(self.erster))
        self.assertEqual(["allein.rar"], self._da())
        protokoll = "".join(self.zeilen)
        self.assertIn("alle 3 Teile", protokoll)
        self.assertEqual(2, protokoll.count("spiel.part1.rar"))

    def test_ein_einteiliges_archiv_wie_bisher(self) -> None:
        self.assertTrue(self._loeschen(str(self.ordner / "allein.rar")))
        self.assertEqual(["spiel.part1.rar", "spiel.part2.rar", "spiel.part3.rar"], self._da())
        self.assertNotIn("Teile", "".join(self.zeilen))

    def test_laesst_sich_ein_teil_nicht_loeschen_steht_er_im_protokoll(self) -> None:
        echt = APP.file_io.datei_entfernen

        def _entfernen(pfad):
            if pfad.endswith("part3.rar"):
                raise PermissionError(13, "Zugriff verweigert", pfad)
            echt(pfad)

        with mock.patch.object(APP.file_io, "datei_entfernen", _entfernen):
            self.assertFalse(self._loeschen(self.erster))
        self.assertEqual(["allein.rar", "spiel.part3.rar"], self._da())
        self.assertIn("es bleiben: spiel.part3.rar", "".join(self.zeilen))

    def test_die_frage_vor_dem_start_nennt_alle_teile(self) -> None:
        fragen = []
        with mock.patch.object(APP.messagebox, "askyesnocancel", lambda _titel, text, **_k: fragen.append(text) or False):
            self.assertIs(False, self.app._quelle_loeschen_bestaetigen("pack_folder", self.erster))
        for name in ("spiel.part1.rar", "spiel.part2.rar", "spiel.part3.rar"):
            self.assertIn(name, fragen[0])
        self.assertNotIn("allein.rar", fragen[0])

    def test_ein_spaeterer_teil_als_quelle_nennt_den_ersten(self) -> None:
        self.lege(alt__rar="4_alt_band1", alt__r00="4_alt_band2")
        for modus in ("pack_folder", "batch_convert"):
            for name, erster in (("spiel.part2.rar", "spiel.part1.rar"), ("alt.r00", "alt.rar")):
                with self.subTest(modus=modus, name=name):
                    text = self.app._validate_source_path(str(self.ordner / name), modus)
                    self.assertIn("nicht der erste Teil", text)
                    self.assertIn(erster, text)
        self.assertNotIn("nicht der erste Teil", str(self.app._validate_source_path(self.erster, "batch_convert") or ""))
        meldungen = []
        with mock.patch.object(APP.messagebox, "showerror", lambda _titel, text, **_k: meldungen.append(text)), \
                mock.patch.object(self.app, "_archiv_ordner_klaeren", side_effect=AssertionError("darf nicht entpacken")) as klaeren:
            self.app._archiv_waehlen(str(self.ordner / "spiel.part3.rar"))
        klaeren.assert_not_called()
        self.assertIn("spiel.part1.rar", meldungen[0])

    def test_ohne_fenster_nennt_ein_spaeterer_teil_den_ersten_statt_zu_entpacken(self) -> None:
        with mock.patch.object(APP.archiv_quelle, "entpacken", side_effect=AssertionError("darf nicht entpacken")) as entpacken:
            spiel, entpackt, fehler = self.app._archiv_blockierend_entpacken(str(self.ordner / "spiel.part2.rar"))
        entpacken.assert_not_called()
        self.assertEqual(("", ""), (spiel, entpackt))
        self.assertIn("nicht der erste Teil", fehler)
        self.assertIn("spiel.part1.rar", fehler)

    def test_ein_ordner_nur_mit_archiven_nennt_in_aufgabe_5_den_grund(self) -> None:
        nur_archive = self.ordner / "archive"
        nur_archive.mkdir()
        for name in ("a.zip", "b.rar"):
            (nur_archive / name).write_bytes(b"x")
        text = self.app._validate_source_path(str(nur_archive), "batch_convert")
        self.assertIn("nur Archive (2)", text)
        self.assertIn(str(nur_archive), text)
        (nur_archive / "c.7z.001").write_bytes(b"x")
        text = self.app._validate_source_path(str(nur_archive), "batch_convert")
        self.assertIn("geteilten Archivs", text)
        self.assertIn("c.7z.001", text)
        leer = self.ordner / "leer"
        leer.mkdir()
        self.assertIn("nichts davon", self.app._validate_source_path(str(leer), "batch_convert"))

    def test_alle_teile_zusammen_abgelegt_zaehlen_als_ein_archiv(self) -> None:
        pfade = [str(self.ordner / n) for n in ("spiel.part3.rar", "spiel.part1.rar", "spiel.part2.rar")]
        gewaehlt, meldungen = [], []
        self.app.current_mode.set("pack_folder")
        with mock.patch.object(self.app, "_split_dropped_paths", return_value=pfade), \
                mock.patch.object(self.app, "_archiv_waehlen", gewaehlt.append), \
                mock.patch.object(APP.messagebox, "showerror", lambda _titel, text, **_k: meldungen.append(text)):
            self.app._on_source_dropped(mock.Mock(data=""))
        self.assertEqual([], meldungen)
        self.assertEqual(["spiel.part1.rar"], self.namen(gewaehlt))

    def test_die_teile_eines_7z_zusammen_abgelegt_nennen_den_grund(self) -> None:
        for name in ("spiel.7z.001", "spiel.7z.002"):
            (self.ordner / name).write_bytes(b"7z" + bytes(64))
        meldungen = []
        self.app.current_mode.set("pack_folder")
        with mock.patch.object(self.app, "_split_dropped_paths",
                               return_value=[str(self.ordner / "spiel.7z.001"), str(self.ordner / "spiel.7z.002")]), \
                mock.patch.object(APP.messagebox, "showerror", lambda _titel, text, **_k: meldungen.append(text)):
            self.app._on_source_dropped(mock.Mock(data=""))
        self.assertEqual(1, len(meldungen))
        self.assertIn("geteilten Archivs", meldungen[0])
        self.assertIn("spiel.7z.001", meldungen[0])


class UnbenutzteTexteTests(unittest.TestCase):
    """Punkt 14: 456 Texte, die das Programm nirgends mehr abrief, sind entfernt - neue sollen auffallen.

    Ein Schluessel gilt als benutzt, wenn er im Programm als ganze Zeichenkette steht oder ein Anfang von ihm
    (``"dienst.%s"``, ``"mode." + name``, ``schluessel + "_detail"`` mit dem Grundschluessel im Programm). Das ist
    grosszuegig: Unter einem zusammengesetzten Anfang faellt ein toter Schluessel nicht auf. Am Stand vor dem
    Entfernen fand die Regel 450 der 456.
    """

    @classmethod
    def setUpClass(cls) -> None:
        import ast
        import re
        i18n_datei = PROJEKT / "ps5_validator" / "utils" / "i18n.py"
        quelle = i18n_datei.read_text(encoding="utf-8")
        cls.ganz, cls.anfang = set(), set()
        dateien = [PROJEKT / "PS5ImageConverter_Pro_FINAL_revised.py"] + sorted((PROJEKT / "ps5_validator").rglob("*.py"))
        for datei in dateien:
            if "__pycache__" in datei.parts:
                continue
            # i18n.py nennt Schluessel in seinen Tabellen vor STRINGS (VERIFY_STUFEN, BAUFORM_KEYS ...).
            text = quelle[:quelle.index("STRINGS: dict")] if datei == i18n_datei else datei.read_text(encoding="utf-8")
            for knoten in ast.walk(ast.parse(text)):
                if isinstance(knoten, ast.Constant) and isinstance(knoten.value, str) and knoten.value:
                    cls.ganz.add(knoten.value)
                    cls.anfang.add(re.split(r"[%{|:]", knoten.value, maxsplit=1)[0])
        cls.anfang |= cls.ganz

    def _unbenutzt(self, schluessel) -> "list[str]":
        return [k for k in schluessel
                if k not in self.anfang and not any(k[:i] in self.anfang for i in range(4, len(k)) if "." in k[:i])]

    def test_jeder_text_wird_vom_programm_genannt(self) -> None:
        from ps5_validator.utils.i18n import STRINGS
        self.assertGreater(len(STRINGS), 5000)
        self.assertEqual([], self._unbenutzt(STRINGS))

    def test_die_regel_erkennt_einen_unbenutzten_text(self) -> None:
        self.assertEqual(["ps4ota.btn_leeren", "log.console.0007", "fakelib.remove_button"],
                         self._unbenutzt(["ps4ota.btn_leeren", "log.console.0007", "action.cancel", "fakelib.remove_button",
                                          "dienst.shadowmount_zweck", "ampr_zstd.band_kurz_detail", "ps5upd.netz"]))

    def test_die_entfernten_gruppen_sind_weg(self) -> None:
        from ps5_validator.utils.i18n import STRINGS
        for schluessel in ("ps4ota.window_title", "log.console.0000", "log.console.0032", "fakelib.remove_button",
                           "ps5pkg.res_title_id", "titlebar.ampr_mitschnitt", "titlebar.asset_pack", "amprgen.no_ip",
                           "dialog.msg.param_json_online_lookup", "ps4ota.fehler_ota_lesen", "ampr_pack.kein_python"):
            with self.subTest(schluessel=schluessel):
                self.assertNotIn(schluessel, STRINGS)
        # Nachbarn, die das Programm zusammensetzt, bleiben.
        for schluessel in ("ampr_zstd.band_kurz_detail", "ps5upd.netz", "orbitplay.status_gestartet_ohne_ip",
                           "prosperopkg.nicht_gefunden", "log.console.0036"):
            with self.subTest(schluessel=schluessel):
                self.assertIn(schluessel, STRINGS)


if __name__ == "__main__":
    unittest.main()
