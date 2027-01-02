# -*- coding: utf-8 -*-
"""Gesamtpruefung 08.12.2026, Runde 4: Ladefehler in der Sprache, nie leere Fehlertexte, Y2JB-Statuszeilen."""
from __future__ import annotations

import ast
import io
import os
import subprocess
import tempfile
import threading
import time
import tkinter as tk
import types
import unittest
from pathlib import Path
from unittest import mock

import pytest  # noqa: F401  (Dialogsperre aus conftest)

import PS5ImageConverter_Pro_FINAL_revised as APP
from ps5_validator.ui import updates_fenster as uf
from ps5_validator.ui.schmale_zeile import hinweise_bei_platzmangel_ausblenden
from ps5_validator.utils import (ampr_updates, forge_cli, konsole_ftp, ps5_pkg_werkzeug as wz, sdk_werkzeuge,
                                 werkzeug_updates as wu)
from ps5_validator.utils.i18n import STRINGS

PROJEKT = Path(__file__).resolve().parents[1]
SPRACHEN = ("de", "en", "es", "it", "fr")


def _t(sprache: str):
    def t(schluessel: str, **werte) -> str:
        eintrag = STRINGS.get(schluessel)
        return schluessel if eintrag is None else eintrag[sprache].format(**werte)
    return t


def _alle(widget):
    for kind in widget.winfo_children():
        yield kind
        yield from _alle(kind)


class _Antwort(io.BytesIO):
    def __init__(self, inhalt: bytes, laenge: "int | None") -> None:
        super().__init__(inhalt)
        self.headers = {} if laenge is None else {"Content-Length": str(laenge)}


class LadefehlerSpracheTests(unittest.TestCase):
    """R4S-2/V4S-1: Ablehnungen beim Laden standen deutsch in jeder Sprache."""

    def _laden(self, antwort: _Antwort, grenze: int) -> wu.LadeFehler:
        with tempfile.TemporaryDirectory() as ordner, \
                mock.patch.object(wu.urllib.request, "urlopen", return_value=antwort):
            with self.assertRaises(wu.LadeFehler) as ctx:
                wu.Netz().laden("https://github.com/x/y", os.path.join(ordner, "z"), grenze=grenze)
        return ctx.exception

    def test_zu_gross_angekuendigt_und_waehrend_des_ladens(self) -> None:
        faelle = ((_Antwort(b"", 500), 100, "Datei zu gross: 500 Bytes", "File too large: 500 B"),
                  (_Antwort(b"x" * 300, None), 100, "Datei zu gross: ueber 100 Bytes", "File too large: more than 100 B"))
        for antwort, grenze, deutsch, englisch in faelle:
            fehler = self._laden(antwort, grenze)
            self.assertEqual(deutsch, str(fehler))
            self.assertEqual(englisch, konsole_ftp.fehler_text(fehler, _t("en")))

    def test_jede_kennung_in_jeder_sprache_vollstaendig(self) -> None:
        werte = {"ist": 5, "soll": 7, "adresse": "a", "ziel": "z", "name": "n", "pfad": "p", "grund": "g", "code": 3,
                 "ausgabe": "o"}
        for modul in (wu, ampr_updates, sdk_werkzeuge):
            for art in modul.SAETZE:
                for sprache in SPRACHEN:
                    with self.subTest(art=art, sprache=sprache):
                        self.assertIn("ftp.fehler." + art, STRINGS)
                        text = STRINGS["ftp.fehler." + art][sprache].format(**werte)
                        self.assertNotIn("{", text)

    def test_updates_protokoll_in_der_sprache_des_fensters(self) -> None:
        post = uf._Postfach()
        ursache = wu.LadeFehler("wu_sha", ziel="a.elf")
        post.melden("fehler", name="elfldr", text=konsole_ftp.Meldung(str(ursache), ursache))
        zeilen: list = []
        fenster = mock.Mock()
        fenster._post = post
        fenster.t = _t("en")
        fenster._protokoll = zeilen.append
        uf.UpdatesFenster._takt_arbeiten(fenster)
        self.assertEqual(1, len(zeilen))
        self.assertIn("a.elf: SHA-256 does not match", zeilen[0])
        self.assertNotIn("stimmt nicht", zeilen[0])

    def test_holen_gibt_die_ursache_mit(self) -> None:
        meldungen: list = []
        werkzeug = wu.werkzeug("elfldr")
        teil = wu.Teil("elfldr.elf", "elfldr_v9.elf", (wu.ORT_PAYLOADS,), "https://example.com/x", 1, "")
        befund = wu.Befund(werkzeug=werkzeug, status=wu.STATUS_NEU, teile=(teil,))
        with tempfile.TemporaryDirectory() as ordner:
            ergebnis = wu.holen([befund], ordner, mock.Mock(), lambda art, **w: meldungen.append((art, w)))
        self.assertEqual(1, len(ergebnis.fehler))
        grund = next(w["text"] for art, w in meldungen if art == "fehler")
        self.assertIn("Adresse nicht erlaubt", grund)
        self.assertIn("Address not allowed", konsole_ftp.meldung_text(grund, _t("en")))

    def test_ampr_holen_und_adresse(self) -> None:
        angebot = mock.Mock(beschriftung="0.5.2 ng", adresse="https://example.com/x", groesse=10, sha256="")
        _abgelegt, fehler = ampr_updates.holen("unbenutzt", [angebot], lambda _a: b"")
        self.assertEqual("0.5.2 ng: Leerer Inhalt fuer 0.5.2 ng", fehler[0])
        self.assertEqual("0.5.2 ng: Empty content for 0.5.2 ng", konsole_ftp.meldung_text(fehler[0], _t("en")))
        _abgelegt, fehler = ampr_updates.holen("unbenutzt", [angebot], lambda _a: b"abc")
        self.assertIn("Incomplete: 3 B of 10 B", konsole_ftp.meldung_text(fehler[0], _t("en")))
        _abgelegt, fehler = wu.holen_emu(mock.Mock(ampr=[angebot]), "unbenutzt", mock.Mock())
        self.assertIn("Address not allowed", konsole_ftp.meldung_text(fehler[0], _t("en")))

    def test_gewoehnliche_meldung_bleibt(self) -> None:
        self.assertEqual("roh", konsole_ftp.meldung_text("roh", _t("en")))
        self.assertEqual("TimeoutError", konsole_ftp.meldung_text(
            konsole_ftp.Meldung("TimeoutError", TimeoutError()), _t("en")))

    def test_ampr_dialog_uebersetzt(self) -> None:
        quelle = (PROJEKT / "PS5ImageConverter_Pro_FINAL_revised.py").read_text(encoding="utf-8")
        self.assertEqual(1, quelle.count('self._t("ampr.update_fehler", fehler=konsole_ftp.meldung_text(zeile, self._t))'))


class FehlertextNieLeerTests(unittest.TestCase):
    """Eine Ausnahme ohne Text (``EOFError`` von ftplib) galt auf der Y2JB-Seite als Erfolg: ``if fehler:`` sah nichts."""

    def test_ohne_text_steht_der_name_der_ausnahme(self) -> None:
        gui = mock.Mock()
        gui._t = _t("en")
        gui._fmt_bytes = lambda n: "%d B" % n
        for exc in (EOFError(), TimeoutError()):
            self.assertEqual(type(exc).__name__, APP.PS5ConverterGUI._ftp_fehler_text(gui, exc))
        self.assertEqual("kaputt", APP.PS5ConverterGUI._ftp_fehler_text(gui, OSError("kaputt")))

    def test_die_y2jb_wege_nutzen_ihn(self) -> None:
        quelle = (PROJEKT / "PS5ImageConverter_Pro_FINAL_revised.py").read_text(encoding="utf-8")
        seite = quelle[quelle.index("def _konsole_y2jb_bauen"):quelle.index("def _konsole_y2jb_beschriften")]
        self.assertEqual(2, seite.count('ergebnis = (self._ftp_fehler_text(exc), "")'))
        self.assertEqual(1, seite.count("ergebnis = (self._ftp_fehler_text(exc)[:200], [])"))
        self.assertNotIn("str(exc)", seite)


class DdsFehlerTests(unittest.TestCase):
    """R4S-4/V4S-2: deutsche Saetze, und ein ``OSError`` flog ungefangen aus dem Knopf."""

    def test_jeder_weg_endet_in_fehler_mit_kennung(self) -> None:
        with tempfile.TemporaryDirectory() as ordner:
            werkzeug = os.path.join(ordner, "w.exe")
            quelle = os.path.join(ordner, "q.dds")
            for pfad in (werkzeug, quelle):
                Path(pfad).write_bytes(b"x")
            faelle = (
                ("sdk_fehlt", ("", quelle), None),
                ("sdk_quelle_fehlt", (werkzeug, quelle + ".nix"), None),
                ("sdk_nicht_ausfuehrbar", (werkzeug, quelle), PermissionError("Zugriff verweigert")),
                ("sdk_nicht_ausfuehrbar", (werkzeug, quelle), OSError(193, "keine gueltige Anwendung")),
                ("sdk_zeit", (werkzeug, quelle), subprocess.TimeoutExpired("w", 60)),
            )
            for art, (w, q), wirft in faelle:
                with self.subTest(art=art, wirft=wirft), \
                        mock.patch.object(sdk_werkzeuge.subprocess, "run", side_effect=wirft):
                    with self.assertRaises(sdk_werkzeuge.Fehler) as ctx:
                        sdk_werkzeuge.dds_zu_png(w, q, os.path.join(ordner, "z.png"))
                    self.assertEqual(art, ctx.exception.art)
                    self.assertNotEqual(str(ctx.exception), konsole_ftp.fehler_text(ctx.exception, _t("en")))
            lauf = mock.Mock(returncode=2, stdout=b"", stderr=b"")
            with mock.patch.object(sdk_werkzeuge.subprocess, "run", return_value=lauf):
                with self.assertRaises(sdk_werkzeuge.Fehler) as ctx:
                    sdk_werkzeuge.dds_zu_png(werkzeug, quelle, os.path.join(ordner, "z.png"))
            self.assertEqual("Exit code 2: -", konsole_ftp.fehler_text(ctx.exception, _t("en")))

    def test_das_fenster_uebersetzt(self) -> None:
        quelle = (PROJEKT / "ps5_validator" / "ui" / "ps5_pkg_fenster.py").read_text(encoding="utf-8")
        stelle = quelle[quelle.index("except sdk.Fehler as exc:"):][:200]
        self.assertIn("text=ftp.fehler_text(exc, self.t)", stelle)


class WerkzeugOhneTextTests(unittest.TestCase):
    """R4S-3: "kein Text" stand in jeder Sprache."""

    def test_stummer_lauf_hat_eine_kennung(self) -> None:
        with mock.patch.object(wz, "laufen", return_value=(1, "  \n")):
            with self.assertRaises(wz.Fehler) as ctx:
                wz.inspect("w", "p")
        self.assertEqual("The tool printed no error message", konsole_ftp.fehler_text(ctx.exception, _t("en")))
        with mock.patch.object(wz, "laufen", return_value=(1, "[error] boese\n")):
            with self.assertRaises(wz.Fehler) as ctx:
                wz.inspect("w", "p")
        self.assertEqual("[error] boese", str(ctx.exception))

    def test_kein_lauf_umgeht_den_helfer(self) -> None:
        baum = ast.parse((PROJEKT / "ps5_validator" / "utils" / "ps5_pkg_werkzeug.py").read_text(encoding="utf-8"))
        def ist_text(knoten: ast.AST, namen: set) -> bool:
            return (isinstance(knoten, ast.Name) and knoten.id in namen
                    or isinstance(knoten, ast.Call) and getattr(knoten.func, "id", "") == "_fehlertext")

        stellen = []
        for f in (f for f in ast.walk(baum) if isinstance(f, ast.FunctionDef)):
            # Auch der Umweg ueber eine Variable zaehlt: ``text = _fehlertext(aus)`` und spaeter ``Fehler(text)``.
            namen = {z.id for k in ast.walk(f) if isinstance(k, ast.Assign) and ist_text(k.value, set())
                     for z in k.targets if isinstance(z, ast.Name)}
            stellen += [f.name for k in ast.walk(f) if isinstance(k, ast.Call) and getattr(k.func, "id", "") == "Fehler"
                        and k.args and ist_text(k.args[0], namen)]
        self.assertEqual(["_lauf_fehler"], stellen)


class PaketwerkzeugSpracheTests(unittest.TestCase):
    """R5S-1: Aufgabe 1-6 mit PKG-Quelle und der NG-Tausch zeigten die Saetze des PKG-Werkzeugs deutsch."""

    DEUTSCH = ("laesst sich nicht starten", "kein Text")

    def _gui(self, protokoll: list):
        gui = mock.Mock()
        gui.is_running = True
        gui.task_progress = 0.0
        gui._t = _t("en")
        gui._append_to_log = protokoll.append
        gui._werkzeug_popen_extra = lambda: {}
        gui._fmt_bytes = lambda n: "%d B" % n
        return gui

    def _pruefen(self, protokoll: list, erwartet: str) -> None:
        text = "\n".join(str(z) for z in protokoll)
        self.assertIn(erwartet, text)
        for satz in self.DEUTSCH:
            self.assertNotIn(satz, text)

    def test_entpacken(self) -> None:
        with tempfile.TemporaryDirectory() as ordner:
            kaputt = os.path.join(ordner, "werkzeug.exe")
            Path(kaputt).write_bytes(b"kein programm")
            paket = types.SimpleNamespace(pfad=kaputt, anzeigename="a")
            protokoll: list = []
            self.assertFalse(APP.PS5ConverterGUI._paket_entpacken(self._gui(protokoll), kaputt, paket,
                                                                 os.path.join(ordner, "a")))
            self._pruefen(protokoll, "The tool cannot be started")
            protokoll = []
            with mock.patch.object(wz, "laufen", return_value=(1, "")):
                APP.PS5ConverterGUI._paket_entpacken(self._gui(protokoll), kaputt, paket, os.path.join(ordner, "b"))
            self._pruefen(protokoll, "The tool printed no error message")

    def test_dump_forge_weg(self) -> None:
        with tempfile.TemporaryDirectory() as ordner:
            quelle = os.path.join(ordner, "a.pkg")
            Path(quelle).write_bytes(b"\0" * 4096)
            ziel = os.path.join(ordner, "ziel")
            os.makedirs(ziel)
            protokoll: list = []
            gui = self._gui(protokoll)
            gui._forge_befehlszeile = lambda: os.path.join(ordner, "fehlt.exe")
            gui._temp_ordner_anlegen = lambda praefix, dst: tempfile.mkdtemp(prefix=praefix, dir=dst)
            gui._forge_stufe_text = lambda x: x
            self.assertFalse(APP.PS5ConverterGUI._forge_umwandeln(gui, quelle, ziel, "stamm", "ffpkg"))
            self._pruefen(protokoll, "The tool cannot be started")

    def test_ng_tausch(self) -> None:
        for wo in ("inspect", "edit"):
            with self.subTest(wo=wo):
                fehler = wz.Fehler.aus("pkgwz_startet_nicht", grund="WinError 216")
                inspect = {"side_effect": fehler} if wo == "inspect" else {"return_value": {}}
                with mock.patch.object(forge_cli, "inspect_daten", **inspect), \
                        mock.patch.object(forge_cli, "ng_fassung", return_value="0.4.0"), \
                        mock.patch.object(forge_cli, "_ausfuehren", side_effect=fehler):
                    protokoll: list = []
                    gui = self._gui(protokoll)
                    gui._ampr_neueste_ng = lambda: ("libSceAmpr.sprx", "0.5.2")
                    tausch = forge_cli.ng_einsetzen("w", "a.ffpkg", "libSceAmpr.sprx", "0.5.2")
                    self.assertEqual("The tool cannot be started: WinError 216",
                                     konsole_ftp.meldung_text(tausch.fehler, _t("en")))
                    if wo == "edit":
                        APP.PS5ConverterGUI._forge_ng_nachsetzen(gui, "w", "a.ffpkg", melden=protokoll.append)
                        self._pruefen(protokoll, "The tool cannot be started")

    def test_ng_tausch_wenn_auch_inspect_scheitert(self) -> None:
        """R6C-2: Der zusammengesetzte Fehler behaelt beide Kennungen."""
        start = wz.Fehler.aus("pkgwz_startet_nicht", grund="WinError 225")
        en = "The tool cannot be started: WinError 225"
        for name, beim_edit, erwartet in (("kennung", start, "%s (%s)" % (en, en)),
                                          ("ohne Fehler beim edit", None, "Dump Forge edit (%s)" % en),
                                          ("eigener Satz", wz.Fehler(forge_cli.EIGENE_SAETZE["ohne_text"]), None)):
            with self.subTest(name):
                with mock.patch.object(forge_cli, "inspect_daten", side_effect=[{}, start]),                         mock.patch.object(forge_cli, "ng_fassung", return_value="0.4.0"),                         mock.patch.object(forge_cli, "_ausfuehren", side_effect=beim_edit):
                    with self.assertRaises(wz.Fehler) as ctx:
                        forge_cli.ng_einsetzen("w", "a.ffpkg", "libSceAmpr.sprx", "0.5.2")
                text = forge_cli.fehler_verstaendlich(konsole_ftp.fehler_text(ctx.exception, _t("en")), _t("en"))
                if erwartet is not None:
                    self.assertEqual(erwartet, text)
                for satz in ("laesst sich nicht starten", "ohne Text"):
                    self.assertNotIn(satz, text)

    def test_einlesen_eines_abbilds(self) -> None:
        """R6C-1: Seite 7 zeigte Forges "ohne Text" beim Einlesen in jeder Sprache deutsch."""
        from ps5_validator.ui import ps5_pkg_fenster as fz  # noqa: PLC0415
        with tempfile.TemporaryDirectory() as ordner:
            fenster = mock.Mock()
            fenster.t = _t("en")
            fenster._sperre = threading.Lock()
            fenster._z = {"lesen_laeuft": 0, "verworfen": set(), "gelesen": [], "lesefehler": ""}
            fenster._arbeitsordner.return_value = ordner
            fenster._popen_extra.return_value = {}
            with mock.patch.object(fz.threading, "Thread") as faden,                     mock.patch.object(fz.forge, "abbild_art", return_value="ffpkg"),                     mock.patch.object(wz, "laufen", return_value=(1, "")):
                fz.Ps5PkgFenster._lesen_starten(fenster, [os.path.join(ordner, "a.ffpkg")])
                faden.call_args.kwargs["target"]()
        text = fenster._z["lesefehler"]
        self.assertIn("a.ffpkg", text)
        self.assertIn("Dump Forge", text)
        self.assertNotIn("ohne Text", text)

    def test_kleine_datei_zu_gross(self) -> None:
        with mock.patch.object(wu.urllib.request, "urlopen", return_value=_Antwort(b"x" * 20, None)):
            with self.assertRaises(wu.LadeFehler) as ctx:
                wu.Netz().bytes("https://github.com/x/y", grenze=10)
        self.assertEqual("File too large: more than 10 B", konsole_ftp.fehler_text(ctx.exception, _t("en")))


class UeberschriftNachAufgabenwechselTests(unittest.TestCase):
    """R5D-1: Nach dem Wechsel der Aufgabe passt der Hintergrundausschnitt von Ueberschrift und Untertitel zum Text."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.root = tk._default_root or tk.Tk()
        cls.root.withdraw()
        cls.app = APP.PS5ConverterGUI(cls.root)
        cls.app._current_language = "de"
        for kind in cls.root.winfo_children():
            if isinstance(kind, tk.Toplevel):
                kind.withdraw()

    def ruhen(self, sekunden: float) -> None:
        ende = time.time() + sekunden
        while time.time() < ende:
            self.root.update()
            time.sleep(0.02)

    def test_kein_kasten_neben_dem_laengeren_titel(self) -> None:
        from PIL import Image
        app = self.app
        self.root.deiconify()
        self.addCleanup(self.root.withdraw)
        self.root.geometry("1600x900+-4000+0")
        self.ruhen(0.8)
        if app._bg_image_cache is None:
            app._bg_image_cache = Image.new("RGB", (1920, 1080), (30, 60, 90))
        app._set_mode_from_sidebar("unpack_to_exfat")          # der kuerzere Titel
        self.ruhen(0.4)
        app._redraw_content_captions()
        self.ruhen(0.4)
        kurz = app.header_label._caption_bg_photo.width()
        # Die Nachpruefung im Telemetrietakt schneidet auch nach - ob sie in die Wartezeit faellt, ist Zufall.
        with mock.patch.object(app, "_beschriftungen_nach_text_pruefen"):
            app._set_mode_from_sidebar("pack_folder")
            self.ruhen(0.6)
        self.assertGreater(app.header_label.winfo_width(), kurz, "der zweite Titel ist nicht laenger - der Test misst nichts")
        for label in (app.header_label, app.subtitle_label):
            with self.subTest(text=str(label.cget("text"))):
                self.assertLessEqual(label.winfo_width() - label._caption_bg_photo.width(), 2)


class HinweisSperreTests(unittest.TestCase):
    """R4H-1, R4D-1, R4D-4 an der Hilfsfunktion selbst."""

    def setUp(self) -> None:
        self.root = tk._default_root or tk.Tk()
        fenster = tk.Toplevel(self.root)
        self.addCleanup(fenster.destroy)
        fenster.geometry("320x700+-4000+0")
        self.seite = tk.Frame(fenster)
        self.seite.place(x=0, y=0, width=300, height=100)
        self.anker = tk.Label(self.seite, text="a")
        self.anker.pack()
        self.hinweis = tk.Label(self.seite, text="h")
        self.hinweis.pack()
        self.mehr = tk.Label(self.seite, text="m")
        self.mehr.pack()
        self.sperre = {"an": False}
        self.pruefen = hinweise_bei_platzmangel_ausblenden(self.seite, ((self.hinweis, self.anker),),
                                                          gesperrt=lambda: self.sperre["an"])
        self.root.update()

    def _hoehe(self, hoehe: int) -> None:
        self.seite.place_configure(height=hoehe)
        self.root.update_idletasks()

    def test_gesperrt_haelt_die_hinweise_weg(self) -> None:
        self.hinweis.configure(text="h\n" * 8)
        self.pruefen()
        self.assertEqual("", self.hinweis.winfo_manager())
        self.sperre["an"] = True
        self._hoehe(600)
        self.pruefen()
        self.assertEqual("", self.hinweis.winfo_manager(), "gesperrt: die Hinweise duerfen nicht zurueck")
        self.sperre["an"] = False
        self.pruefen()
        self.assertEqual("pack", self.hinweis.winfo_manager())

    def test_noch_nicht_gesetzter_bedarf_wird_gesehen(self) -> None:
        """R4D-1: Die Pruefung laesst die Umbrueche erst setzen, statt den alten Bedarf zu messen."""
        self.assertEqual("pack", self.hinweis.winfo_manager())
        self.mehr.configure(text="m\n" * 12)          # ohne update - der Bedarf der Seite ist noch der alte
        self.pruefen()
        self.assertEqual("", self.hinweis.winfo_manager())

    def test_spaeterer_platz_holt_die_hinweise_zurueck(self) -> None:
        """R5C-1: Das gescheiterte Zurueck direkt nach dem Sprachwechsel darf spaeteren Platz nicht verschenken."""
        self.hinweis.configure(text="h\n" * 8)
        self.mehr.configure(text="m\n" * 12)
        self.root.update_idletasks()
        self._hoehe(self.seite.winfo_reqheight() - 10)          # passt nur ohne den Hinweis
        self.pruefen()
        self.assertEqual("", self.hinweis.winfo_manager())
        self.pruefen.zuruecksetzen()
        self.pruefen()                                          # das Zurueck scheitert
        self.assertEqual("", self.hinweis.winfo_manager())
        self.mehr.configure(text="m")                           # kurze Meldung: wieder Platz bei gleicher Hoehe
        self.pruefen()
        self.assertEqual("pack", self.hinweis.winfo_manager())

    def test_zuruecksetzen_vergisst_die_alte_sprache(self) -> None:
        """R4D-4: Der gemerkte Bedarf stammt von den alten Texten."""
        self.hinweis.configure(text="h\n" * 8)
        self.pruefen()
        self.hinweis.configure(text="h\n" * 40)       # laenger geworden: das Zurueck scheitert und sperrt diese Hoehe
        self._hoehe(300)
        self.pruefen()
        self.assertEqual("", self.hinweis.winfo_manager())
        self.hinweis.configure(text="h")
        self.pruefen()
        self.assertEqual("", self.hinweis.winfo_manager())
        self.pruefen.zuruecksetzen()
        self.pruefen()
        self.assertEqual("pack", self.hinweis.winfo_manager())


class Y2jbZweiZeilenTests(unittest.TestCase):
    """R4H-1/R4H-2: gemeinsame Kuerzung; voller Text geht vor den Hinweisen."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.root = tk._default_root or tk.Tk()
        cls.root.withdraw()
        cls.app = APP.PS5ConverterGUI(cls.root)
        cls.app._current_language = "de"
        cls.root.withdraw()
        for kind in cls.root.winfo_children():
            if isinstance(kind, tk.Toplevel):
                kind.withdraw()

    def ruhen(self, sekunden: float) -> None:
        ende = time.time() + sekunden
        while time.time() < ende:
            self.root.update()
            time.sleep(0.02)

    def setUp(self) -> None:
        self.root.deiconify()
        self.addCleanup(self.root.withdraw)
        self.app._ansicht_setzen("konsole")
        self.app._konsole_seite_setzen("y2jbupdater")
        self.addCleanup(self.app._ansicht_setzen, "umwandeln")
        self.addCleanup(self.app._konsole_seite_setzen, "uebersicht")
        self.mb, self.mh = self.root.minsize()[0] or 1260, self.root.minsize()[1] or 700
        self.root.geometry("%dx%d+-4000+0" % (self.mb, self.mh))
        self.ruhen(1.2)
        self.seite = self.app._konsole_y2jb
        self.zeilen = self.app._konsole_y2jb_ruhezeilen
        self.labels = [w for w in _alle(self.seite) if isinstance(w, tk.Label)
                       and getattr(w, "_volltext_var", None) in self.zeilen]
        texte = {self.app._t("y2jbupdater.hint_target"), self.app._t("y2jbupdater.hint_autoloader")}
        self.hinweise = [w for w in _alle(self.seite) if isinstance(w, tk.Label) and str(w.cget("text")) in texte]
        lang = self.app._t("ftp.fehler.ersetzen_unvollstaendig", pfad="/user/download/PPSA01650/download0.dat.tmp",
                           grund="550 Permission denied.", beiseite="/user/download/PPSA01650/download0.dat.alt",
                           zurueck="550 Permission denied.")
        self.voll = self.app._t("y2jbupdater.status_upload_failed", fehler=lang)
        self.addCleanup(lambda: [v.set(self.app._t("y2jbupdater.status_keine_datei")) for v in self.zeilen])
        # Bei 100 % passte der Text ganz hinein, und beide Tests massen nichts: verlaengern, bis gekuerzt wird (28.12.2026).
        for _versuch in range(6):
            for variable in self.zeilen:
                variable.set(self.voll)
            self.ruhen(1.2)
            if str(self.labels[0].cget("text")) != self.voll:
                break
            self.voll += " " + lang

    def test_beide_zeilen_gleich_weit_gekuerzt(self) -> None:
        angezeigt = [str(label.cget("text")) for label in self.labels]
        self.assertNotIn(self.voll, angezeigt, "Ohne Kuerzung misst der Test nichts.")
        self.assertEqual(angezeigt[0], angezeigt[1])

    def test_nach_dem_vergroessern_geht_der_volle_text_vor_den_hinweisen(self) -> None:
        self.assertFalse(any(h.winfo_ismapped() for h in self.hinweise) or str(self.labels[0].cget("text")) == self.voll,
                         "Ausgangslage ohne Kuerzung")
        gemerkt = [label._anzeige_var.get() for label in self.labels]
        for label in self.labels:
            label._anzeige_var.set(self.voll)
        self.seite.update_idletasks()
        noetig = self.seite.winfo_reqheight()
        for label, text in zip(self.labels, gemerkt):
            label._anzeige_var.set(text)
        hoehe = self.mh + noetig - self.seite.winfo_height() + 2
        if hoehe > self.root.winfo_screenheight() - 40:
            self.skipTest("Bildschirm zu klein")
        self.root.geometry("%dx%d+-4000+0" % (self.mb, hoehe))
        self.ruhen(2.0)
        if self.seite.winfo_height() < noetig:
            self.skipTest("Fenster nicht so hoch geworden")
        for label in self.labels:
            self.assertEqual(self.voll, str(label.cget("text")))


class Y2jbWeitereTests(unittest.TestCase):
    """R4D-2, R4D-3, R4D-4 am echten Fenster."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.root = tk._default_root or tk.Tk()
        cls.root.withdraw()
        cls.app = APP.PS5ConverterGUI(cls.root)
        cls.app._current_language = "de"
        cls.root.withdraw()
        for kind in cls.root.winfo_children():
            if isinstance(kind, tk.Toplevel):
                kind.withdraw()

    def ruhen(self, sekunden: float) -> None:
        ende = time.time() + sekunden
        while time.time() < ende:
            self.root.update()
            time.sleep(0.02)

    def setUp(self) -> None:
        self.root.deiconify()
        self.addCleanup(self.root.withdraw)
        self.root.geometry("%dx%d+-4000+0" % (self.root.minsize()[0] or 1260, self.root.minsize()[1] or 700))

    def _y2jb(self):
        self.app._ansicht_setzen("konsole")
        self.app._konsole_seite_setzen("y2jbupdater")
        self.addCleanup(self.app._ansicht_setzen, "umwandeln")
        self.addCleanup(self.app._konsole_seite_setzen, "uebersicht")
        self.ruhen(1.0)
        seite = self.app._konsole_y2jb
        zeilen = self.app._konsole_y2jb_ruhezeilen
        labels = [w for w in _alle(seite) if isinstance(w, tk.Label) and getattr(w, "_volltext_var", None) in zeilen]
        return seite, zeilen, labels

    def test_kurzer_text_bleibt_ganz_wenn_kuerzen_nichts_spart(self) -> None:
        seite, zeilen, labels = self._y2jb()
        ruhe = self.app._t("y2jbupdater.status_keine_datei")
        self.assertGreater(len(ruhe), 22)
        ballast = tk.Frame(seite, height=900, width=1)
        if seite.winfo_children()[0].winfo_manager() == "grid":
            ballast.grid(row=99, column=0)
        else:
            ballast.pack(side="top")
        self.addCleanup(ballast.destroy)
        for variable in zeilen:
            variable.set(ruhe)
        self.ruhen(1.8)
        self.assertGreater(seite.winfo_reqheight(), seite.winfo_height(), "Ausgangslage: die Seite ist zu hoch")
        for label in labels:
            self.assertEqual(ruhe, str(label.cget("text")))
            self.assertEqual("", label._volltext_tipp.text)

    def test_sprachwechsel_passt_neu_ein(self) -> None:
        self._y2jb()
        with mock.patch.object(self.app, "_konsole_y2jb_neu_einpassen") as anstoss:
            self.app._konsole_y2jb_beschriften()
        anstoss.assert_called_once_with()

    def test_ausschnitt_folgt_der_spaet_gerueckten_statuszeile(self) -> None:
        if self.app._bg_image_cache is None:
            self.skipTest("ohne Hintergrundbild")
        self.app._ansicht_setzen("umwandeln")
        label = self.app.status_label
        alt = label.cget("text")
        self.addCleanup(label.config, text=alt)
        label.config(text="Fertig")
        self.app._schedule_caption_redraw(self.app._redraw_content_captions)
        self.ruhen(0.8)
        if not label.winfo_ismapped() or getattr(label, "_caption_lage", None) is None:
            self.skipTest("Statuszeile hier ohne Bild")
        vorher = label._caption_lage
        pady = label.grid_info().get("pady", 0)
        self.addCleanup(label.grid_configure, pady=pady)
        label.grid_configure(pady=(30, 30))       # rueckt, ob die Zeilen darueber nachgeben oder nicht
        self.ruhen(0.8)
        jetzt = self.app._caption_lage_im_inhalt(label)
        if jetzt == vorher:
            self.skipTest("Zeile ist nicht gerueckt")
        self.assertEqual(jetzt, label._caption_lage)


if __name__ == "__main__":
    unittest.main()
