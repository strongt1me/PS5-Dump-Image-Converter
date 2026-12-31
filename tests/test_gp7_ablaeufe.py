# -*- coding: utf-8 -*-
"""Behobene Befunde der Gesamtpruefung vom 28.12.2026 - gleichzeitige Ablaeufe.

* D1  Design- und Anzeigewechsel starten nicht neu, solange die Seite "PKG / FPKG", ein Archiv, ein Mitschnitt oder ein Werkzeug arbeitet
* D2  "Nach Erfolg herunterfahren" wartet auf Werkzeuge, Uebertragungen und Downloads daneben - und holt es danach nach
* D4  Raeumt ein Arbeitsfaden Tk-Variablen oder Bilder weg, wartet er nicht auf das Hauptfenster

Kein Test startet das Programm neu oder faehrt den Rechner herunter: Beide Wege sind in jedem Test durch Attrappen ersetzt.
"""
from __future__ import annotations

import ast
import contextlib
import os
import re
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

PROJEKT = Path(__file__).resolve().parent.parent
if str(PROJEKT) not in sys.path:
    sys.path.insert(0, str(PROJEKT))

import pruefumgebung                                        # noqa: E402
pruefumgebung.umlenken("gp7_ablaeufe")

import PS5ImageConverter_Pro_FINAL_revised as APP           # noqa: E402
from ps5_validator.ui import ps4_dump_image                  # noqa: E402
from ps5_validator.ui import ps5_pkg_fenster as fz           # noqa: E402
from ps5_validator.utils import ampr_zstdpack                # noqa: E402
from ps5_validator.utils import ps5_pkg_werkzeug as wz       # noqa: E402

try:
    import tkinter as tk
    _WURZEL = tk._default_root or tk.Tk()
    _WURZEL.withdraw()
    _TK_DA = True
except Exception:  # noqa: BLE001
    _WURZEL = None
    _TK_DA = False

KLASSE = APP.PS5ConverterGUI


def _schleife_bis(bedingung, grenze: float = 10.0) -> bool:
    """Eine echte Hauptschleife, bis ``bedingung`` gilt - nur so kommen die Rueckrufe der Faeden an."""
    ende = time.monotonic() + grenze

    def _takt() -> None:
        if bedingung() or time.monotonic() > ende:
            _WURZEL.quit()
        else:
            _WURZEL.after(10, _takt)

    _WURZEL.after(0, _takt)
    _WURZEL.mainloop()
    return bool(bedingung())


def _alle(widget):
    for kind in widget.winfo_children():
        yield kind
        yield from _alle(kind)


def _druecken(fenster, passt) -> None:
    """Drueckt den ersten Knopf (keine Auswahlpunkte), dessen Beschriftung passt."""
    for kind in _alle(fenster):
        art = type(kind).__name__
        if "utton" in art and "adio" not in art and passt(str(kind.cget("text"))):
            kind.invoke()
            return
    raise AssertionError("Der Knopf fehlt.")


@unittest.skipUnless(_TK_DA, "ohne Anzeige kein Fenster")
class _MitProgramm(unittest.TestCase):

    @classmethod
    def setUpClass(cls) -> None:
        cls.app = KLASSE(_WURZEL)
        cls.app._current_language = "de"

    def setUp(self) -> None:
        self.neustarts: list = []
        self.countdowns: list = []
        self.meldungen: list[str] = []
        self.protokoll: list[str] = []
        nie = AssertionError("Hier darf nichts herunterfahren.")
        for ziel, name, ersatz in (
                (self.app, "_restart_application", lambda: self.neustarts.append(1)),
                (self.app, "_run_shutdown_sequence", mock.Mock(side_effect=nie)),
                (self.app, "_shutdown_cleanup_and_execute", mock.Mock(side_effect=nie)),
                (APP, "_system_herunterfahren", mock.Mock(side_effect=nie)),
                (self.app, "_append_to_log", lambda text, *_a, **_k: self.protokoll.append(str(text).strip())),
                (APP.messagebox, "showinfo", lambda _titel, text="", **_k: self.meldungen.append(str(text))),
                (APP.messagebox, "showwarning", lambda _titel, text="", **_k: self.meldungen.append(str(text)))):
            flicken = mock.patch.object(ziel, name, ersatz)
            flicken.start()
            self.addCleanup(flicken.stop)
        self.halt = threading.Event()
        self.addCleanup(self.halt.set)

    @contextlib.contextmanager
    def _faden(self, name: str):
        """Ein Faden, der arbeitet, bis der Block verlassen wird."""
        halt = threading.Event()
        faden = threading.Thread(target=halt.wait, args=(20,), daemon=True, name=name)
        faden.start()
        try:
            yield
        finally:
            halt.set()
            faden.join(5)

    @contextlib.contextmanager
    def _attribut(self, name: str, wert):
        alt = getattr(self.app, name, None)
        setattr(self.app, name, wert)
        try:
            yield
        finally:
            setattr(self.app, name, alt)

    @contextlib.contextmanager
    def _seite7(self):
        """Die Seite "PKG / FPKG" entpackt gerade ein Paket."""
        seite = fz.oeffnen(self.app, APP.UI_SCHRIFT, APP.MONO_SCHRIFT, APP.pt)
        halt, drin = threading.Event(), threading.Event()

        def _lauf(*_a) -> None:
            drin.set()
            halt.wait(20)
            with seite._sperre:
                seite._z["fertig"] = {"ok": True, "abgebrochen": True, "text": ""}

        with tempfile.TemporaryDirectory(prefix="gp7_abl_", ignore_cleanup_errors=True) as ordner:
            info = wz.PaketInfo(pfad=os.path.join(ordner, "alpha.pkg"), groesse=10, typ="FullDebug", content_id="",
                                title_id="PPSA00001", titel="Alpha", param={})
            seite._job_starten("extrahieren", _lauf, info, os.path.join(ordner, "Alpha"))
            try:
                self.assertTrue(drin.wait(10))
                yield
            finally:
                halt.set()
                _schleife_bis(lambda: not seite.beschaeftigt())
                if seite.win.winfo_exists():
                    seite.win.destroy()

    def _arbeiten(self):
        """Was alles daneben laufen kann: Name -> Umgebung, in der es laeuft."""
        return {
            "Seite PKG / FPKG": self._seite7,
            "Archiv wird entpackt": lambda: self._attribut("_archiv_laeuft", True),
            "AMPR-Mitschnitt": lambda: self._attribut("_mitschnitt_laeufe", {1: {"fenster": None, "abbrechen": lambda: None}}),
            "Asset-Pack-Werkzeug": lambda: self._faden("asset-pack-werkzeug"),
            "BACKPORT": lambda: self._faden("backport-einbau"),
            "Download": lambda: self._faden("download-laden"),
        }


class NeustartTests(_MitProgramm):
    """D1: ``_restart_application`` beendet den Prozess mitten in der Arbeit."""

    def _anzeige(self) -> None:
        dlg = tk.Toplevel(_WURZEL)
        dlg.withdraw()
        try:
            self.app._neustart_wegen_anzeige(dlg)
        finally:
            if dlg.winfo_exists():
                dlg.destroy()

    def _design(self) -> None:
        """Waehlt im Design-Fenster ein anderes Design und drueckt "Uebernehmen"."""
        vorher = set(_WURZEL.winfo_children())
        self.app._show_theme_dialog()
        dlg = next(k for k in _WURZEL.winfo_children() if k not in vorher and isinstance(k, tk.Toplevel))
        try:
            anderes = "hell" if self.app._current_theme != "hell" else "dunkel"
            text = self.app._t("theme_dialog.theme_%s_label" % anderes)
            wahl = next(k for k in _alle(dlg) if "adiobutton" in type(k).__name__ and str(k.cget("text")) == text)
            wahl.invoke()
            with mock.patch.object(self.app, "_apply_theme"), mock.patch.object(self.app, "_save_setting"):
                _druecken(dlg, lambda beschriftung: beschriftung == self.app._t("theme_dialog.apply_button"))
        finally:
            if dlg.winfo_exists():
                dlg.destroy()

    def test_was_gerade_arbeitet_haelt_den_neustart_auf(self) -> None:
        for weg in (self._anzeige, self._design):
            for name, umgebung in self._arbeiten().items():
                with self.subTest(weg=weg.__name__, arbeit=name):
                    self.neustarts.clear()
                    self.meldungen.clear()
                    with umgebung():
                        weg()
                    self.assertEqual([], self.neustarts, "Der Neustart risse die Arbeit ab.")
                    self.assertEqual(1, len(self.meldungen), "Der Anwender erfaehrt nicht, warum nichts geschieht.")

    def test_ohne_arbeit_startet_das_programm_neu(self) -> None:
        for weg in (self._anzeige, self._design):
            with self.subTest(weg=weg.__name__):
                self.neustarts.clear()
                weg()
                self.assertEqual([1], self.neustarts)
        self.assertEqual([], self.meldungen)


class HerunterfahrenTests(_MitProgramm):
    """D2: Aufgabe fertig, daneben schreibt noch etwas."""

    def setUp(self) -> None:
        super().setUp()
        for name, wert in (("_last_task_ok", True), ("is_running", False), ("_shutdown_pending", False), ("_shutdown_wartet", False)):
            alt = getattr(self.app, name, False)
            setattr(self.app, name, wert)
            self.addCleanup(setattr, self.app, name, alt)
        for name, ersatz in (("_shutdown_after_success_enabled", lambda: self.gewuenscht),
                             ("_start_shutdown_countdown", lambda: self.countdowns.append(1))):
            flicken = mock.patch.object(self.app, name, ersatz)
            flicken.start()
            self.addCleanup(flicken.stop)
        self.gewuenscht = True
        flicken = mock.patch.object(KLASSE, "_SHUTDOWN_NACHSEHEN_MS", 30, create=True)
        flicken.start()
        self.addCleanup(flicken.stop)

    def test_ohne_arbeit_daneben_beginnt_der_countdown(self) -> None:
        self.app._maybe_shutdown_after_task()
        self.assertEqual([1], self.countdowns)

    def test_schreibt_ein_werkzeug_wartet_der_rechner_und_faehrt_danach_herunter(self) -> None:
        for name in ("asset-pack-werkzeug", "pkg-entpacken", "backport-einbau", "exfat-bearbeiten", "download-laden"):
            with self.subTest(faden=name):
                self.countdowns.clear()
                self.protokoll.clear()
                with self._faden(name):
                    self.app._maybe_shutdown_after_task()
                    _schleife_bis(lambda: False, 0.15)      # mehrmals nachgesehen: Es laeuft noch
                    self.assertEqual([], self.countdowns, "Der Rechner ginge mitten im Schreiben aus.")
                    self.assertEqual(1, len(self.protokoll), "Es steht nicht (einmal) da, warum der Rechner anbleibt.")
                self.assertTrue(_schleife_bis(lambda: bool(self.countdowns), 3.0), "Danach bleibt der Rechner ohne ein Wort an.")
                self.assertEqual([1], self.countdowns)

    def test_eine_uebertragung_wird_ebenso_abgewartet(self) -> None:
        with self._attribut("_bibliothek_uebertragungen", 1):
            self.app._maybe_shutdown_after_task()
            _schleife_bis(lambda: False, 0.1)
            self.assertEqual([], self.countdowns)
            self.assertEqual(1, len(self.protokoll))
        self.assertTrue(_schleife_bis(lambda: bool(self.countdowns), 3.0))

    def _bereich(self, attribut: str, **antworten):
        """Ein Bereich der Seite "PKG / FPKG", der arbeitet, bis ``bereich.beschaeftigt.return_value`` ``False`` wird."""
        bereich = mock.Mock(spec=["beschaeftigt", *antworten])
        bereich.beschaeftigt.return_value = True
        for name, wert in antworten.items():
            getattr(bereich, name).return_value = wert
        alt = getattr(self.app, attribut, None)
        setattr(self.app, attribut, bereich)
        self.addCleanup(setattr, self.app, attribut, alt)
        return bereich

    def test_auf_die_seite_pkg_fpkg_wird_gewartet(self) -> None:
        """Nachtrag: Der PS4-Bereich stoesst das Herunterfahren nie selbst an - der Rechner blieb danach wortlos an."""
        for attribut, antworten in ((ps4_dump_image.FENSTER_ATTRIBUT, {}), (fz.FENSTER_ATTRIBUT, {"meldet_herunterfahren": False})):
            with self.subTest(bereich=attribut):
                self.countdowns.clear()
                self.protokoll.clear()
                bereich = self._bereich(attribut, **antworten)
                self.app._maybe_shutdown_after_task()
                _schleife_bis(lambda: False, 0.15)
                self.assertEqual([], self.countdowns)
                self.assertEqual(1, len(self.protokoll), "Es steht nicht (einmal) da, warum der Rechner anbleibt.")
                bereich.beschaeftigt.return_value = False
                self.assertTrue(_schleife_bis(lambda: bool(self.countdowns), 3.0))
                _schleife_bis(lambda: False, 0.15)
                self.assertEqual([1], self.countdowns)

    def test_raeumt_seite_7_nach_ihrer_aufgabe_auf_meldet_sie_sich_selbst(self) -> None:
        """Gegenprobe: Dann wartet niemand im Takt - sonst kaeme der Countdown zweimal."""
        bereich = self._bereich(fz.FENSTER_ATTRIBUT, meldet_herunterfahren=True)
        self.app._maybe_shutdown_after_task()
        self.assertTrue(self.app._shutdown_nachholen)
        bereich.beschaeftigt.return_value = False
        _schleife_bis(lambda: False, 0.2)
        self.assertEqual([], self.countdowns)
        self.app._maybe_shutdown_after_task()                 # so ruft ``Ps5PkgFenster._nach_erfolg_weiter``
        self.assertEqual([1], self.countdowns)

    def test_nach_einem_abgebrochenen_countdown_kommt_kein_zweiter(self) -> None:
        """Seite 7 endet mit Erfolg und stoesst den Countdown selbst an, waehrend der Takt noch wartet; der Anwender bricht ab."""
        bereich = self._bereich(fz.FENSTER_ATTRIBUT, meldet_herunterfahren=False)
        self.app._maybe_shutdown_after_task()
        bereich.beschaeftigt.return_value = False
        with mock.patch.object(self.app, "_start_shutdown_countdown", lambda: KLASSE._start_shutdown_countdown(self.app)):
            self.app._maybe_shutdown_after_task()
            fenster = next(k for k in reversed(_WURZEL.winfo_children()) if isinstance(k, tk.Toplevel))
            _druecken(fenster, lambda text: text == self.app._t("shutdown.abort_button"))
        self.assertTrue(self.app._shutdown_aborted)
        _schleife_bis(lambda: False, 0.2)
        self.assertEqual([], self.countdowns, "Kaum abgebrochen, begann der Countdown von vorn.")

    def test_wird_der_haken_inzwischen_weggenommen_bleibt_der_rechner_an(self) -> None:
        with self._faden("asset-pack-werkzeug"):
            self.app._maybe_shutdown_after_task()
            self.gewuenscht = False
        _schleife_bis(lambda: False, 0.3)
        self.assertEqual([], self.countdowns)

    def test_das_asset_pack_werkzeug_am_echten_knopf(self) -> None:
        """Der Weg des Anwenders: Der Knopf startet einen Faden, den das Herunterfahren kennt - nicht nur ein Name im Test."""
        drin = threading.Event()

        def _packen(*_a, **_k) -> dict:
            drin.set()
            self.halt.wait(15)
            return {"dateien": 1, "baender": 1, "originale_entfernt": 0}

        with tempfile.TemporaryDirectory(prefix="gp7_abl_", ignore_cleanup_errors=True) as ordner:
            (Path(ordner) / "fakelib").mkdir()
            (Path(ordner) / "eboot.bin").write_bytes(b"x")
            (Path(ordner) / "fakelib" / self.app._AMPR_SPRX_NAME).write_bytes(b"x")
            with mock.patch.object(self.app, "_asset_pack_zstd_in_ordner", side_effect=_packen), \
                    mock.patch.object(self.app, "_sm_format_klaeren"), \
                    mock.patch.object(ampr_zstdpack, "verfuegbar", return_value=True), \
                    mock.patch.object(APP.messagebox, "askyesno", return_value=True):
                self.app._show_asset_pack_werkzeug()
                fenster = self.app._asset_pack_win
                try:
                    feld = next(k for k in _alle(fenster) if k.winfo_class() in ("Entry", "TEntry"))
                    feld.delete(0, "end")
                    feld.insert(0, ordner)
                    _druecken(fenster, lambda text: "PACK" in text.upper() and "ENTPACK" not in text.upper())
                    self.assertTrue(_schleife_bis(drin.is_set), "Das Werkzeug hat nicht angefangen.")
                    self.app._maybe_shutdown_after_task()
                    self.assertEqual([], self.countdowns, "Der Rechner ginge aus, waehrend der Spielordner umgebaut wird.")
                    self.halt.set()
                    self.assertTrue(_schleife_bis(lambda: bool(self.countdowns), 5.0))
                finally:
                    self.halt.set()
                    _schleife_bis(lambda: not any(f.name == "asset-pack-werkzeug" for f in threading.enumerate()), 5.0)
                    _schleife_bis(lambda: False, 0.05)
                    if fenster.winfo_exists():
                        fenster.destroy()


class CountdownTests(_MitProgramm):
    """D2: Ein Werkzeug, das waehrend des Countdowns beginnt, haelt ihn an - wie bisher schon eine neue Aufgabe."""

    def _countdown(self) -> None:
        with mock.patch.object(self.app, "SHUTDOWN_COUNTDOWN_SECONDS", 0), \
                mock.patch.object(self.app, "_run_shutdown_sequence",
                                  side_effect=lambda fenster=None: (self.countdowns.append(1), fenster and fenster.destroy())):
            self.app._start_shutdown_countdown()
        self.app._shutdown_pending = False

    def test_ein_werkzeug_haelt_den_countdown_an(self) -> None:
        with self._faden("backport-einbau"):
            self._countdown()
        self.assertEqual([], self.countdowns)
        self.assertTrue(self.app._shutdown_aborted)

    def test_ohne_werkzeug_laeuft_er_ab(self) -> None:
        self._countdown()
        self.assertEqual([1], self.countdowns)


class FadennamenTests(unittest.TestCase):
    """Das Herunterfahren erkennt die Werkzeuge am Namen ihres Fadens. Wer einen umbenennt, muss das merken."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.starts: list[tuple[str, str]] = []              # (Ziel, Name) jedes Thread(...)
        for datei in (PROJEKT / "PS5ImageConverter_Pro_FINAL_revised.py", *sorted((PROJEKT / "ps5_validator").rglob("*.py"))):
            for knoten in ast.walk(ast.parse(datei.read_text(encoding="utf-8"))):
                if isinstance(knoten, ast.Call) and getattr(knoten.func, "attr", getattr(knoten.func, "id", "")) == "Thread":
                    angaben = {k.arg: k.value for k in knoten.keywords}
                    name = angaben.get("name")
                    cls.starts.append((ast.unparse(angaben["target"]) if "target" in angaben else "",
                                       name.value if isinstance(name, ast.Constant) else ""))

    def test_jeder_name_gehoert_zu_einem_faden(self) -> None:
        namen = {name for _ziel, name in self.starts}
        self.assertEqual(set(), set(getattr(KLASSE, "_SCHREIBENDE_FAEDEN", {"fehlt"})) - namen)

    def test_wer_an_die_konsole_oder_in_einen_ordner_schreibt_steht_drin(self) -> None:
        """Nachtrag: ``backport-ordner`` schreibt einen ganzen Ergebnisordner, App-Installation und Autoloader hatten keinen Namen."""
        bekannt = getattr(KLASSE, "_SCHREIBENDE_FAEDEN", frozenset())
        for name in ("backport-ordner", "programm-update-laden", "orbit-laden", "webkit-host-laden", "webkit-usb", "klog-usb",
                     "konsole-plugin", "app-installieren", "autoloader-auftrag", "ini-schreiben", "ampr-index-bauen", "ampr-index-ftp",
                     "ampr-auswahl-ftp", "ampr-ablauf", "werkzeug-installation", "y2jb-download", "y2jb-upload", "y2jb-update-download", "y2jb-update-upload"):
            with self.subTest(faden=name):
                self.assertIn(name, bekannt)

    def test_ein_neuer_schreibender_faden_faellt_auf(self) -> None:
        """Wer dem Namen nach laedt, sendet, einbaut oder ablegt, steht in der Liste - oder hier mit Grund."""
        nur_lesend = {
            "backport-analyse", "backport-platz", "webkit-host-pruefen", "webkit-sondieren", "ampr-auswahl-verbinden", "bibliothek-updates",
            "klog-vorabpruefung", "ampr-fassungen", "download-herzschlag",
            "ampr-mitschnitt",                                  # ``_mitschnitt_laeuft`` kennt ihn
            "bibliothek-transfer", "nach-erfolg-senden",        # ``_bibliothek_uebertragungen`` zaehlt sie
            "ampr_updates", "werkzeug_updates", "programm_update",      # suchen nur; geholt wird unter eigenem Namen
            "quelle-einbauten", "bibliothek-einbauten", "infobox-ampr-stand",
            "archiv-entpacken",                                 # ``_archiv_laeuft`` kennt ihn
            "webkit-neueste",                                   # 2 MB, nur fertig geprueft abgelegt; der naechste Besuch der Seite holt es nach
            "klog-senden", "orbit-senden", "webkit-senden", "unjail-send", "konsole-payload",     # ein Payload, Sekunden, nichts bleibt halb
            "ufs2tool-entpacken", "ampr-zstd-lesen", "ampr-pack-stdout", "ampr-pack-abbruch",
            "ps4ota-abbruch", "ps5pkg-abbruch",          # Beobachter einer Aufgabe
        }
        muster = re.compile(r"laden|load|send|upload|usb|ftp|transfer|schreib|einbau|install|index|entpack|extract|update|ampr|backport|webkit|klog")
        offen = {name for _ziel, name in self.starts if muster.search(name)} - getattr(KLASSE, "_SCHREIBENDE_FAEDEN", frozenset()) - nur_lesend
        self.assertEqual(set(), offen)

    def test_downloads_und_backport_tragen_einen_dieser_namen(self) -> None:
        bekannt = getattr(KLASSE, "_SCHREIBENDE_FAEDEN", frozenset())
        gemeint = [(ziel, name) for ziel, name in self.starts if ziel in ("self._download_worker", "self._backport_worker")]
        self.assertGreaterEqual(len(gemeint), 4)
        self.assertEqual([], [paar for paar in gemeint if paar[1] not in bekannt])


class QuelleWirdGeloeschtTests(unittest.TestCase):
    """D5: Nach dem Erfolg loescht Seite 7 die Quelle in einem Faden - so lange fasst auch die Bibliothek sie nicht an."""

    def test_die_quelle_gilt_bis_zum_ende_des_loeschens_als_in_arbeit(self) -> None:
        f = fz.Ps5PkgFenster.__new__(fz.Ps5PkgFenster)
        quelle = os.path.abspath("Spiel")
        f._job, f._uebergabe, f._nachlauf, f._nachlauf_quelle = None, None, False, quelle
        self.assertEqual(([], []), f.pfade_in_arbeit())
        f._nachlauf = True
        self.assertEqual(([quelle], []), f.pfade_in_arbeit())


class AufraeumenImFadenTests(_MitProgramm):
    """D4: Der letzte Verweis auf eine Tk-Variable faellt in einem Arbeitsfaden, waehrend der Hauptfaden beschaeftigt ist."""

    def _gibt_es(self, name: str) -> bool:
        return bool(_WURZEL.tk.getboolean(_WURZEL.tk.call("info", "exists", name)))

    def _wegraeumen(self, halter: list) -> bool:
        """Leert ``halter`` in einem Faden, auf den der Hauptfaden wartet. Wahr, wenn der Faden von selbst fertig wird."""
        ergebnis: list = []

        def _im_hauptfaden() -> None:
            faden = threading.Thread(target=halter.clear, daemon=True)
            faden.start()
            faden.join(1.5)                                 # so lange haelt der Hauptfaden zum Beispiel eine Sperre fest
            ergebnis.append(not faden.is_alive())

        _WURZEL.after(0, _im_hauptfaden)
        self.assertTrue(_schleife_bis(lambda: bool(ergebnis), 5.0))
        return ergebnis[0]

    def test_der_faden_wartet_nicht_auf_den_hauptfaden(self) -> None:
        for art, bauen in (("Variable", lambda: tk.StringVar(_WURZEL, value="x")),
                           ("Bild", lambda: tk.PhotoImage(master=_WURZEL, width=2, height=2))):
            with self.subTest(art=art):
                self.assertTrue(self._wegraeumen([bauen()]), "Der Arbeitsfaden haengt am Hauptfaden - mit einer Sperre steht alles.")

    def test_weggeraeumt_wird_trotzdem(self) -> None:
        variable = tk.StringVar(_WURZEL, value="x")
        name = str(variable)
        halter = [variable]
        del variable
        self._wegraeumen(halter)
        self.assertTrue(_schleife_bis(lambda: not self._gibt_es(name), 3.0), "Die Variable bleibt fuer immer liegen.")

    def test_im_hauptfaden_geht_es_wie_bisher_sofort(self) -> None:
        if APP._is_admin():
            self.skipTest("Mit Adminrechten wartet auch der Hauptfaden (ablegen_admin.aufraeumen_verschieben).")
        variable = tk.StringVar(_WURZEL, value="x")
        name = str(variable)
        del variable
        self.assertFalse(self._gibt_es(name))


if __name__ == "__main__":
    unittest.main()
