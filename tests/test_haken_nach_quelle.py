# -*- coding: utf-8 -*-
"""PlayGo und DLC EMU werden nach dem gewaehlten Spiel selbst angehakt (Nutzerwunsch 18.11.2026).

"Wenn ein Spiel PlayGo-Inhalt enthaelt, soll PlayGo bitte automatisch angehakt werden. Das selbe bitte auch bei DLC-Inhalt."
Bis dahin stand nur der Hinweis "PlayGo empfohlen ... Beim Erstellen den Haken setzen" im Protokoll.

Die Regeln, die hier gehalten werden:

* Hat das Spiel die Inhalte, geht der Haken an - ohne Rueckfrage, ohne dass es gespeichert wird.
* Ein Haken, den das Programm gesetzt hat, wird wieder zurueckgenommen, wenn das naechste Spiel ihn nicht braucht oder es kein
  einzelnes Spiel mehr gibt (sonst bekaeme es stumm einen Stub, den es nicht braucht).
* Ein Haken, den der Anwender selbst gesetzt hat, wird nie angefasst.
* Nicht einsehbare Quelle (``None``): ein Haken des Anwenders bleibt, einen vom Programm gesetzten nimmt es zurueck (19.11.2026) -
  sonst bekaeme die neue Quelle stumm den Stub der vorigen. Laufender Auftrag: nichts aendert sich.
* PlayGo nur anhaken, wo das Kaestchen bedienbar ist (AMPR-Bestand da). Ein Ergebnis, das nicht mehr zur gewaehlten Quelle gehoert,
  wird im Hauptfaden verworfen (``gilt``).
* Klickt der Anwender irgendeinen Haken an, speichert ``_on_integration_changed`` alle - ein automatisch gesetzter darf dabei
  nicht festgeschrieben werden.
"""
from __future__ import annotations

import ast
import shutil
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

PROJEKT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJEKT))

import pruefumgebung                                        # noqa: E402
pruefumgebung.umlenken("haken_nach_quelle")

import PS5ImageConverter_Pro_FINAL_revised as APP           # noqa: E402
from ps5_validator.utils.i18n import STRINGS                # noqa: E402

GUI = APP.PS5ConverterGUI
HAUPTDATEI = PROJEKT / "PS5ImageConverter_Pro_FINAL_revised.py"
PLAYGO = "sce_sys/playgo-scenario.json"


class _Wert:
    """Steht fuer eine Tk-Variable: get und set, sonst nichts."""

    def __init__(self, wert) -> None:
        self.wert = wert

    def get(self):
        return self.wert

    def set(self, wert) -> None:
        self.wert = wert


def _gui(playgo: bool = False, dlc: bool = False) -> GUI:
    gui = GUI.__new__(GUI)
    gui._current_language = "de"
    gui._calc_generation = 7
    gui.is_running = False
    gui.zeilen = []
    gui._append_to_log = gui.zeilen.append
    gui._hauptfaden_planen = lambda *a, **k: None
    gui.ampr_playgo_var = _Wert(playgo)
    gui.dlc_integrate_var = _Wert(dlc)
    gui.nachgezogen = []
    gui._on_integration_changed = lambda speichern=True: gui.nachgezogen.append(speichern)
    gui.gespeichert = []
    gui._save_setting = lambda schluessel, wert: gui.gespeichert.append((schluessel, wert))
    gui._ampr_versionsauswahl = {"Fassung": object()}       # mit AMPR-Bestand ist das Kaestchen PlayGo bedienbar
    return gui


class _Spiele(unittest.TestCase):
    def setUp(self) -> None:
        self.wurzel = Path(tempfile.mkdtemp(prefix="haken_nach_quelle_"))
        self.addCleanup(shutil.rmtree, self.wurzel, True)

    def spiel(self, name: str, *, playgo: bool = False, dlc: bool = False) -> str:
        ordner = self.wurzel / name
        (ordner / "sce_sys").mkdir(parents=True)
        (ordner / "eboot.bin").write_bytes(b"x")
        if playgo:
            (ordner / "sce_sys" / "playgo-scenario.json").write_text("{}", encoding="utf-8")
        if dlc:
            (ordner / "addcont0").mkdir()
            (ordner / "addcont0" / "inhalt.pkg").write_bytes(b"x")
        return str(ordner)

    @staticmethod
    def waehlen(gui: GUI, quelle: str) -> str:
        """Was beim Waehlen einer Quelle im Hintergrund geschieht (Aufgaben 1 bis 6) - hier im Hauptfaden."""
        gui._quelle_einbauten_pruefen(quelle, 7)
        return "".join(gui.zeilen)


class AnhakenTests(_Spiele):
    def test_playgo_inhalt_hakt_playgo_an_ohne_zu_speichern(self) -> None:
        gui = _gui()
        text = self.waehlen(gui, self.spiel("a", playgo=True))
        self.assertTrue(gui.ampr_playgo_var.get())
        self.assertFalse(gui.dlc_integrate_var.get())
        self.assertIn("Haken „PlayGo“ automatisch gesetzt", text)
        self.assertIn(PLAYGO, text)
        self.assertEqual([], gui.gespeichert, "ein automatischer Haken ist keine Einstellung")
        self.assertEqual([False], gui.nachgezogen, "Listen und Sperren ziehen nach, ohne zu speichern")

    def test_dlc_inhalt_hakt_dlc_an(self) -> None:
        gui = _gui()
        text = self.waehlen(gui, self.spiel("b", dlc=True))
        self.assertTrue(gui.dlc_integrate_var.get())
        self.assertFalse(gui.ampr_playgo_var.get())
        self.assertIn("Haken „DLC EMU“ automatisch gesetzt", text)
        self.assertEqual([], gui.gespeichert)

    def test_die_hinweise_zu_playgo_und_dlc_stehen_im_protokoll(self) -> None:
        """Nutzerwunsch 18.11.2026: Die Meldung "⚠ PlayGo-Dateien gefunden (...) - PlayGo beim Backup einbinden!" von Seite 7 steht
        so im Status-Log, und derselbe Hinweis gilt fuer Zusatzinhalte (DLC)."""
        text = self.waehlen(_gui(), self.spiel("h", playgo=True, dlc=True))
        self.assertIn("⚠ PlayGo-Dateien gefunden (sce_sys/playgo-scenario.json) – PlayGo beim Backup einbinden!", text)
        self.assertIn("⚠ DLC-Inhalte gefunden (addcont0/) – DLC EMU beim Backup einbinden!", text)

    def test_ohne_dlc_kein_dlc_hinweis(self) -> None:
        text = self.waehlen(_gui(), self.spiel("i", playgo=True))
        self.assertIn("PlayGo-Dateien gefunden", text)
        self.assertNotIn("DLC-Inhalte gefunden", text)

    def test_beides_zusammen(self) -> None:
        gui = _gui()
        self.waehlen(gui, self.spiel("c", playgo=True, dlc=True))
        self.assertTrue(gui.ampr_playgo_var.get())
        self.assertTrue(gui.dlc_integrate_var.get())

    def test_ohne_inhalte_bleibt_alles_aus(self) -> None:
        gui = _gui()
        text = self.waehlen(gui, self.spiel("d"))
        self.assertFalse(gui.ampr_playgo_var.get())
        self.assertFalse(gui.dlc_integrate_var.get())
        self.assertNotIn("automatisch gesetzt", text)
        self.assertEqual([], gui.nachgezogen)

    def test_der_hinweis_verlangt_den_haken_nicht_mehr_vom_anwender(self) -> None:
        text = self.waehlen(_gui(), self.spiel("e", playgo=True))
        self.assertIn("PlayGo-Dateien gefunden", text)
        self.assertNotIn("Beim Erstellen den Haken", text)

    def test_ein_schon_gesetzter_haken_wird_nicht_zum_automatischen(self) -> None:
        """Der Anwender hat PlayGo selbst angehakt: kein Protokolleintrag, und beim naechsten Spiel bleibt er stehen."""
        gui = _gui(playgo=True)
        text = self.waehlen(gui, self.spiel("f", playgo=True))
        self.assertNotIn("automatisch gesetzt", text)
        self.assertFalse(gui._haken_auto.get("ampr_playgo_var"))
        self.waehlen(gui, self.spiel("g"))
        self.assertTrue(gui.ampr_playgo_var.get(), "der eigene Haken des Anwenders bleibt")


class ZuruecknehmenTests(_Spiele):
    def test_naechstes_spiel_ohne_inhalt_nimmt_den_automatischen_haken_zurueck(self) -> None:
        gui = _gui()
        self.waehlen(gui, self.spiel("a", playgo=True, dlc=True))
        gui.zeilen.clear()
        text = self.waehlen(gui, self.spiel("b"))
        self.assertFalse(gui.ampr_playgo_var.get())
        self.assertFalse(gui.dlc_integrate_var.get())
        self.assertIn("Haken „PlayGo“ wieder entfernt", text)
        self.assertIn("Haken „DLC EMU“ wieder entfernt", text)
        self.assertEqual([], gui.gespeichert)

    def test_der_eigene_haken_des_anwenders_wird_nie_zurueckgenommen(self) -> None:
        gui = _gui(dlc=True)                 # vom Anwender angehakt
        self.waehlen(gui, self.spiel("a", playgo=True))   # PlayGo kommt automatisch dazu
        self.waehlen(gui, self.spiel("b"))
        self.assertFalse(gui.ampr_playgo_var.get(), "der automatische geht wieder")
        self.assertTrue(gui.dlc_integrate_var.get(), "der eigene bleibt")

    def test_zwei_spiele_mit_inhalt_hintereinander_lassen_den_haken_stehen(self) -> None:
        gui = _gui()
        self.waehlen(gui, self.spiel("a", playgo=True))
        gui.zeilen.clear()
        text = self.waehlen(gui, self.spiel("b", playgo=True))
        self.assertTrue(gui.ampr_playgo_var.get())
        self.assertNotIn("wieder entfernt", text)

    def test_ohne_einzelspiel_gehen_die_automatischen_haken_zurueck(self) -> None:
        gui = _gui()
        self.waehlen(gui, self.spiel("a", playgo=True, dlc=True))
        gui._einbauten_geprueft_fuer = ("etwas", 1)
        gui._haken_auto_zuruecknehmen()
        self.assertFalse(gui.ampr_playgo_var.get())
        self.assertFalse(gui.dlc_integrate_var.get())
        self.assertIsNone(gui._einbauten_geprueft_fuer,
                          "dasselbe Spiel muss danach wieder geprueft werden, sonst bliebe es ohne Haken")

    def test_zuruecknehmen_ohne_automatische_haken_laesst_die_haken_des_anwenders_stehen(self) -> None:
        gui = _gui(playgo=True, dlc=True)
        gui._haken_auto_zuruecknehmen()
        self.assertTrue(gui.ampr_playgo_var.get())
        self.assertTrue(gui.dlc_integrate_var.get())

    def test_zuruecknehmen_gibt_die_pruefung_auch_ohne_automatische_haken_frei(self) -> None:
        """Seite 7 kann die automatischen Haken schon zurueckgenommen haben; wird dieselbe Quelle bei Aufgabe 1 wieder gewaehlt, stand
        der Schluessel noch - die Pruefung lief nicht, das Spiel blieb ohne Haken (Pruefung 19.11.2026)."""
        gui = _gui()
        gui._einbauten_geprueft_fuer = ("etwas", 1)
        gui._haken_auto_zuruecknehmen()
        self.assertIsNone(gui._einbauten_geprueft_fuer)

    def test_eine_quelle_die_nach_der_pruefung_weg_ist_wird_im_hauptfaden_nicht_angehakt(self) -> None:
        """Die Pruefung laeuft im Faden durch, der Anwender wechselt oder leert die Quelle, bevor der Hauptfaden an der Reihe ist: Im
        Hauptfaden fragt ``setzen`` noch einmal (``aktuell``) - ohne diese Frage hakte die Pruefung nach dem Leeren noch an
        (Gegenlese 19.11.2026: der Mutant ohne ``_aktuell()`` ueberlebte alle Tests)."""
        quelle = self.spiel("a", playgo=True)
        for noch_aktuell in (True, False):
            with self.subTest(noch_aktuell=noch_aktuell):
                gui = _gui()
                geplant: list = []
                gui._hauptfaden_planen = lambda f, *a, _g=geplant, **k: _g.append(f)
                stand = {"aktuell": True}
                faden = threading.Thread(target=gui._quelle_einbauten_zeilen, args=(quelle, lambda: stand["aktuell"]))
                faden.start()
                faden.join(10)
                self.assertEqual(1, len(geplant), "gesetzt wird im Hauptfaden, nicht im Faden")
                self.assertFalse(gui.ampr_playgo_var.get())
                stand["aktuell"] = noch_aktuell                     # inzwischen: dieselbe oder keine Quelle mehr
                geplant[0]()
                self.assertEqual(noch_aktuell, gui.ampr_playgo_var.get())

    def test_die_frage_der_aufgabe_wird_im_hauptfaden_gestellt(self) -> None:
        """Seite 7 reicht ``haken_gilt`` (nur die aktive Aufgabe 7 darf die gemeinsamen Haken setzen): Es zaehlt der Stand beim Eintreffen."""
        quelle = self.spiel("b", playgo=True)
        for gilt in (True, False):
            with self.subTest(gilt=gilt):
                gui = _gui()
                geplant: list = []
                gui._hauptfaden_planen = lambda f, *a, _g=geplant, **k: _g.append(f)
                stand = {"gilt": True}
                faden = threading.Thread(target=gui._quelle_einbauten_zeilen,
                                         args=(quelle, lambda: True, lambda: stand["gilt"]))
                faden.start()
                faden.join(10)
                stand["gilt"] = gilt
                geplant[0]()
                self.assertEqual(gilt, gui.ampr_playgo_var.get())

    def test_zuruecknehmen_macht_eine_laufende_pruefung_veraltet(self) -> None:
        """Ohne Quelle gibt es keine ``_calc_generation``-Zaehlung mehr: Eine Pruefung, die dann noch eintrifft, haette angehakt."""
        gui = _gui()
        vorher = gui._calc_generation
        gui._haken_auto_zuruecknehmen()
        self.assertGreater(gui._calc_generation, vorher)


class GrenzenTests(_Spiele):
    def test_nicht_einsehbar_nimmt_nur_den_haken_zurueck_den_das_programm_gesetzt_hat(self) -> None:
        """Quelle B nicht einsehbar (Archiv, ``.ffpkg`` ohne Dump Forge): Ein Haken, den das Programm fuer Spiel A gesetzt hat, bliebe
        sonst stehen, und ``_playgo_vor_dem_lauf_klaeren`` fragt bei einem gesetzten Haken nie - B bekaeme den Stub von A stumm."""
        gui = _gui()
        self.waehlen(gui, self.spiel("a", playgo=True, dlc=True))
        gui.zeilen.clear()
        gui._haken_nach_quelle(None, None)
        self.assertFalse(gui.ampr_playgo_var.get(), "der Haken galt nur fuer das vorige Spiel")
        self.assertFalse(gui.dlc_integrate_var.get())
        self.assertIn("Haken „PlayGo“ wieder entfernt", "".join(gui.zeilen))
        self.assertEqual([], gui.gespeichert)

    def test_nicht_einsehbar_laesst_den_haken_des_anwenders_stehen(self) -> None:
        gui = _gui(playgo=True, dlc=True)                    # vom Anwender angehakt
        gui._haken_nach_quelle(None, None)
        self.assertTrue(gui.ampr_playgo_var.get(), "unbekannt heisst nicht 'nicht noetig'")
        self.assertTrue(gui.dlc_integrate_var.get())
        gui2 = _gui()
        gui2._haken_nach_quelle(PLAYGO, None)
        self.assertTrue(gui2.ampr_playgo_var.get())
        self.assertFalse(gui2.dlc_integrate_var.get())

    def test_ohne_ampr_fassung_wird_playgo_nicht_angehakt_dlc_schon(self) -> None:
        """Ohne Versionsspeicher ist das Kaestchen PlayGo gesperrt (``_on_integration_changed``): Ein Haken, den niemand abwaehlen
        kann, liesse den Lauf an ``integrate_ampr_no_version`` scheitern."""
        gui = _gui()
        gui._ampr_versionsauswahl = {}
        gui._haken_nach_quelle(PLAYGO, "addcont0/")
        self.assertFalse(gui.ampr_playgo_var.get())
        self.assertTrue(gui.dlc_integrate_var.get())
        self.assertFalse(gui._haken_auto.get("ampr_playgo_var"), "ein nicht gesetzter Haken ist auch nicht als automatisch gemerkt")

    def test_ein_ergebnis_von_seite_7_hakt_nichts_an_wenn_eine_andere_aufgabe_aktiv_ist(self) -> None:
        """Die Haken gehoeren allen Aufgaben: Ein spaetes Ergebnis der Seite-7-Pruefung darf sie nicht umlegen, wenn der Anwender
        inzwischen bei Aufgabe 1 ist (``haken_gilt``). Die [Pruefung]-Zeilen kommen trotzdem."""
        gui = _gui()
        quelle = self.spiel("a", playgo=True)
        zeilen = gui._quelle_einbauten_zeilen(quelle, None, lambda: False)
        self.assertTrue(zeilen, "die Pruefzeilen stehen weiter im Protokoll")
        self.assertFalse(gui.ampr_playgo_var.get())
        gui._quelle_einbauten_zeilen(quelle, None, lambda: True)
        self.assertTrue(gui.ampr_playgo_var.get(), "Gegenprobe: gilt es, wird angehakt")

    def test_ein_veraltetes_ergebnis_wird_im_hauptfaden_verworfen(self) -> None:
        """Die Pruefung lief im Faden, die Quelle wurde inzwischen geleert: ``gilt`` wird im Hauptfaden noch einmal gefragt."""
        gui = _gui()
        geplant: list = []
        gui._hauptfaden_planen = lambda rueckruf, *a, **k: geplant.append((rueckruf, a))
        gueltig = [True]
        faden = threading.Thread(target=lambda: gui._haken_nach_quelle(PLAYGO, "", lambda: gueltig[0]))
        faden.start()
        faden.join()
        gueltig[0] = False                                   # der Anwender leert die Quelle, bevor der Hauptfaden dran ist
        rueckruf, args = geplant[0]
        rueckruf(*args)
        self.assertFalse(gui.ampr_playgo_var.get(), "ein veraltetes Ergebnis hakt nichts an")
        gueltig[0] = True
        rueckruf(*args)
        self.assertTrue(gui.ampr_playgo_var.get(), "Gegenprobe: gilt es noch, wird angehakt")

    def test_waehrend_eines_laufs_aendert_sich_nichts(self) -> None:
        gui = _gui()
        gui.is_running = True
        gui._haken_nach_quelle(PLAYGO, "addcont0/")
        self.assertFalse(gui.ampr_playgo_var.get())
        self.assertFalse(gui.dlc_integrate_var.get())
        gui.is_running = False
        gui._haken_nach_quelle(PLAYGO, "")
        gui.is_running = True
        gui._haken_nach_quelle("", "")
        self.assertTrue(gui.ampr_playgo_var.get(), "auch das Zuruecknehmen wartet bis nach dem Lauf")

    def test_aus_einem_faden_wird_im_hauptfaden_gesetzt(self) -> None:
        gui = _gui()
        geplant: list = []
        gui._hauptfaden_planen = lambda rueckruf, *a, **k: geplant.append((rueckruf, a))
        faden = threading.Thread(target=lambda: gui._haken_nach_quelle(PLAYGO, ""))
        faden.start()
        faden.join()
        self.assertFalse(gui.ampr_playgo_var.get(), "im Faden wird kein Tk-Wert angefasst")
        self.assertEqual(1, len(geplant))
        rueckruf, args = geplant[0]
        rueckruf(*args)
        self.assertTrue(gui.ampr_playgo_var.get())


class SpeichernTests(unittest.TestCase):
    def test_ein_automatischer_haken_wird_nicht_festgeschrieben(self) -> None:
        gui = _gui(playgo=True)
        gui._haken_auto = {"ampr_playgo_var": True}
        self.assertFalse(gui._haken_wert_zum_speichern("ampr_playgo_var"))

    def test_ein_eigener_haken_wird_gespeichert(self) -> None:
        gui = _gui(playgo=True, dlc=True)
        self.assertTrue(gui._haken_wert_zum_speichern("ampr_playgo_var"))
        gui._haken_auto = {"ampr_playgo_var": True}
        self.assertTrue(gui._haken_wert_zum_speichern("dlc_integrate_var"), "ein anderer Haken ist davon unberuehrt")

    def test_hakt_der_anwender_ihn_ab_ist_er_nicht_mehr_automatisch(self) -> None:
        gui = _gui(playgo=True)
        gui._haken_auto = {"ampr_playgo_var": True}
        gui.ampr_playgo_var.set(False)
        self.assertFalse(gui._haken_wert_zum_speichern("ampr_playgo_var"))
        self.assertFalse(gui._haken_auto["ampr_playgo_var"])
        gui.ampr_playgo_var.set(True)                       # der Anwender hakt ihn selbst wieder an
        self.assertTrue(gui._haken_wert_zum_speichern("ampr_playgo_var"))

    def test_der_hakenhandler_speichert_ueber_diese_stelle(self) -> None:
        """Wer in ``_on_integration_changed`` wieder ``.get()`` speichert, schreibt den automatischen Haken fest."""
        quelle = HAUPTDATEI.read_text(encoding="utf-8")
        baum = ast.parse(quelle)
        funktion = next(n for n in ast.walk(baum)
                        if isinstance(n, ast.FunctionDef) and n.name == "_on_integration_changed")
        text = ast.get_source_segment(quelle, funktion) or ""
        for schluessel, name in (("integrate_playgo", "ampr_playgo_var"), ("integrate_dlc", "dlc_integrate_var")):
            with self.subTest(haken=name):
                self.assertIn('self._save_setting("%s", self._haken_wert_zum_speichern("%s"))' % (schluessel, name), text)
                self.assertNotIn('self._save_setting("%s", bool(self.%s.get()))' % (schluessel, name), text)


try:
    import tkinter as tk
    _WURZEL = tk._default_root or tk.Tk()
    _WURZEL.withdraw()
    TK_DA = True
except Exception:                                    # pragma: no cover
    TK_DA = False
    _WURZEL = None


@unittest.skipUnless(TK_DA, "keine Anzeige")
class EchtesFensterTests(_Spiele):
    """Das fertige Hauptfenster: Waehlen -> Hintergrundpruefung -> Haken im Fenster; Klick speichert nur die eigene Wahl."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.app = GUI(_WURZEL)
        cls.app._online_nachschlag_erlaubt = lambda: False
        cls.app._current_language = "de"

    def setUp(self) -> None:
        super().setUp()
        app = self.app
        self.protokoll: list = []
        self.gespeichert: list = []
        app._append_to_log = lambda text, *a, **k: self.protokoll.append(text)
        app._save_setting = lambda schluessel, wert: self.gespeichert.append((schluessel, wert))
        # PlayGo hakt nur an, wo das Kaestchen bedienbar ist (AMPR-Bestand da); die Testumgebung hat keinen.
        alt_auswahl = getattr(app, "_ampr_versionsauswahl", {})
        app._ampr_versionsauswahl = {"Fassung": object()}
        self.addCleanup(setattr, app, "_ampr_versionsauswahl", alt_auswahl)
        self.addCleanup(self._zuruecksetzen)
        self._zuruecksetzen(erst=True)

    def _zuruecksetzen(self, erst: bool = False) -> None:
        app = self.app
        app.is_running = False
        app.ampr_playgo_var.set(False)
        app.dlc_integrate_var.set(False)
        app._haken_auto = {}
        app._einbauten_geprueft_fuer = None
        if not erst:
            for name in ("_append_to_log", "_save_setting"):
                app.__dict__.pop(name, None)

    def _laufen(self, anlass, bedingung, sekunden: float = 20.0) -> bool:
        """Fuehrt ``anlass`` in der Hauptschleife aus und wartet dort auf ``bedingung``.

        Die Hauptschleife muss laufen: Ein Faden darf ``root.after`` nur dann aufrufen (sonst "main thread is not in main loop",
        und ``_hauptfaden_planen`` schluckt den Fehler) - mit blossem ``update()`` ginge der Rueckruf des Pruefthreads verloren.
        """
        import time
        ende = time.monotonic() + sekunden

        def pruefen() -> None:
            if bedingung() or time.monotonic() > ende:
                _WURZEL.quit()
            else:
                _WURZEL.after(20, pruefen)

        _WURZEL.after(0, anlass)
        _WURZEL.after(20, pruefen)
        _WURZEL.mainloop()
        return bool(bedingung())

    def _waehlen(self, quelle: str, bedingung) -> bool:
        """Waehlt eine Quelle wie der Anwender (Aufgabe 1, Dump-Ordner: Modus und Quellfeld) und wartet auf ``bedingung``.

        Der Weg ist der echte: die Spur auf dem Quellfeld ruft ``_on_source_path_changed``, das die Pruefung anstoesst.
        """
        modus, alte_quelle = self.app.current_mode.get(), self.app.source_path.get()
        self.addCleanup(self.app.source_path.set, alte_quelle)
        self.addCleanup(self.app.current_mode.set, modus)

        def waehlen() -> None:
            self.app.current_mode.set("pack_folder")
            self.app.source_path.set(quelle)

        return self._laufen(waehlen, bedingung)

    def test_waehlen_hakt_die_kaestchen_an_und_ein_klick_schreibt_sie_nicht_fest(self) -> None:
        app = self.app
        self.assertTrue(self._waehlen(self.spiel("a", playgo=True, dlc=True),
                                      lambda: app.ampr_playgo_var.get() and app.dlc_integrate_var.get()),
                        "".join(self.protokoll))
        self.assertEqual([], self.gespeichert, "das Anhaken allein speichert nichts")
        # Der Anwender klickt irgendeinen Haken: ``_on_integration_changed`` speichert alle - hier nur seine eigene Wahl.
        app._on_integration_changed()
        gespeichert = dict(self.gespeichert)
        self.assertIs(False, gespeichert["integrate_playgo"])
        self.assertIs(False, gespeichert["integrate_dlc"])
        self.assertTrue(app.ampr_playgo_var.get(), "im Fenster bleibt der Haken gesetzt")

    def test_ein_anderes_spiel_ohne_inhalt_nimmt_sie_zurueck(self) -> None:
        app = self.app
        self.assertTrue(self._waehlen(self.spiel("a", playgo=True), lambda: app.ampr_playgo_var.get()))
        self.assertTrue(self._waehlen(self.spiel("b"), lambda: not app.ampr_playgo_var.get()), "".join(self.protokoll))
        self.assertIn("wieder entfernt", "".join(self.protokoll))

    def test_ein_hinweis_steht_im_status_log_in_der_warnfarbe(self) -> None:
        """Eine Zeile mit "⚠" steht im Status-Log in der Warnfarbe des Designs, jede andere in der gewohnten."""
        app = self.app
        for name in ("_append_to_log",):
            app.__dict__.pop(name, None)                         # hier zaehlt das echte Protokoll, nicht der Mitschreiber
        ansicht = app.console_view
        ansicht.delete("1.0", "end")
        app._append_to_log("[Prüfung] eine gewöhnliche Zeile\n")
        app._append_to_log("⚠ PlayGo-Dateien gefunden (sce_sys/playgo-scenario.json) – PlayGo beim Backup einbinden!\n")
        app._append_to_log("⚠ DLC-Inhalte gefunden (addcont0/) – DLC EMU beim Backup einbinden!\n")
        for _ in range(20):
            _WURZEL.update()
        markiert = ansicht.tag_ranges(app._LOG_HINWEIS_TAG)
        # Aneinanderliegende markierte Zeilen fasst Tk zu einem Bereich zusammen - darum nach Zeilen aufteilen.
        zeilen = [z.strip() for a, e in zip(markiert[0::2], markiert[1::2])
                  for z in ansicht.get(str(a), str(e)).splitlines() if z.strip()]
        self.assertEqual(["⚠ PlayGo-Dateien gefunden (sce_sys/playgo-scenario.json) – PlayGo beim Backup einbinden!",
                          "⚠ DLC-Inhalte gefunden (addcont0/) – DLC EMU beim Backup einbinden!"], zeilen)
        self.assertEqual(app._COLORS.get("fg_warning"), str(ansicht.tag_cget(app._LOG_HINWEIS_TAG, "foreground")))
        self.assertIn("gewöhnliche Zeile", ansicht.get("1.0", "end"))

    def test_eine_geleerte_quelle_nimmt_die_haken_zurueck_und_dieselbe_quelle_wird_danach_neu_geprueft(self) -> None:
        """Quelle leeren: Der Auto-Haken geht weg (vorher nur im Quelltext des Nachlaufs bewacht). Wird dasselbe Spiel danach wieder
        gewaehlt, muss es neu geprueft werden - stand der Schluessel noch, blieb es ohne Haken (Pruefung 19.11.2026)."""
        app = self.app
        quelle = self.spiel("a", playgo=True)
        self.assertTrue(self._waehlen(quelle, lambda: app.ampr_playgo_var.get()), "".join(self.protokoll))
        self.assertTrue(self._laufen(lambda: app.source_path.set(""), lambda: not app.ampr_playgo_var.get()),
                        "die leere Quelle nimmt den automatischen Haken zurueck")
        self.assertTrue(self._waehlen(quelle, lambda: app.ampr_playgo_var.get()),
                        "dieselbe Quelle noch einmal: neu geprueft und wieder angehakt - " + "".join(self.protokoll))

    def test_die_sammelkonvertierung_bekommt_keinen_haken_vom_vorigen_spiel(self) -> None:
        app = self.app
        self.assertTrue(self._waehlen(self.spiel("a", playgo=True), lambda: app.ampr_playgo_var.get()),
                        "".join(self.protokoll))
        # Kein Einzelspiel mehr: Die Sammelkonvertierung wuerde sonst jedes ihrer Spiele mit PlayGo einbauen.
        self.assertTrue(self._laufen(lambda: app.current_mode.set("batch_convert"),
                                     lambda: not app.ampr_playgo_var.get()), "".join(self.protokoll))

    def _uebergeben(self, vorher: str = "", haken: "dict | None" = None) -> dict:
        """Seite 7 uebergibt ihr Spiel an Aufgabe 1; geliefert wird, was Aufgabe 1 beim Start vorfindet."""
        import types
        from ps5_validator.ui import ps5_pkg_fenster as fz
        app = self.app
        modus, quelle, ziel = app.current_mode.get(), app.source_path.get(), app.dest_path.get()
        self.addCleanup(app.dest_path.set, ziel)
        self.addCleanup(app.source_path.set, quelle)
        self.addCleanup(app.current_mode.set, modus)
        app.source_path.set(vorher)
        app.current_mode.set("pkg_fpkg")
        seite = types.SimpleNamespace(g=app, ziel_var=types.SimpleNamespace(get=lambda: ""), format_schluessel="ffpkg",
                                      _uebergabe={"haken": haken})
        stand: dict = {}
        ordner = self.spiel("uebergeben%d" % len(list(self.wurzel.iterdir())), playgo=True)

        def start() -> None:
            stand.update(playgo=app.ampr_playgo_var.get(), dlc=app.dlc_integrate_var.get(), quelle=app.source_path.get(),
                         modus=app.current_mode.get())
            app._task_thread = threading.Thread(target=lambda: None, daemon=True)         # daran erkennt Seite 7 den begonnenen Lauf
            app._task_thread.start()

        with mock.patch.object(app, "_launch_task", side_effect=start):
            self.assertTrue(fz.Ps5PkgFenster._uebergeben(seite, ordner))
        return stand

    def test_seite_7_uebergibt_ihr_spiel_samt_haken(self) -> None:
        """Vorher nahm Aufgabe 1 beim Umschalten den Haken zurueck (ihre alte Quelle war leer) und fragte dann danach (17.12.2026)."""
        app = self.app
        for vorher in ("", self.spiel("altes", playgo=False)):
            with self.subTest(alte_quelle=bool(vorher)):
                app._haken_nach_quelle_setzen({"ampr_playgo_var": "sce_sys/playgo-scenario.json", "dlc_integrate_var": "x"})
                self.protokoll.clear()
                stand = self._uebergeben(vorher)
                self.assertEqual("pack_folder", stand["modus"])
                self.assertIn("uebergeben", Path(stand["quelle"]).name)
                self.assertTrue(stand["playgo"] and stand["dlc"], stand)
                self.assertNotIn("wieder entfernt", "".join(self.protokoll))
                self.assertFalse(app._haken_behalten, "gilt nur fuer das Umschalten")
                self.assertIsNone(app._einbauten_pruefung, "die Pruefung der alten Quelle hakt nichts mehr um")
                self._zuruecksetzen(erst=True)
        # Danach gilt wieder die alte Regel: Ist die Quelle weg (der Arbeitsordner ist geraeumt), gehen die Haken zurueck.
        app._haken_nach_quelle_setzen({"ampr_playgo_var": "sce_sys/playgo-scenario.json", "dlc_integrate_var": ""})
        app._haken_auto_zuruecknehmen()
        self.assertFalse(app.ampr_playgo_var.get())

    def test_ein_haken_des_anwenders_bleibt_bei_der_uebergabe_und_ohne_haken_kommt_keiner_dazu(self) -> None:
        app = self.app
        self.assertEqual((False, False), (lambda s: (s["playgo"], s["dlc"]))(self._uebergeben()))
        app.ampr_playgo_var.set(True)
        self.assertTrue(self._uebergeben()["playgo"])

    def test_haken_eines_anderen_spiels_wandern_nicht_in_die_uebergabe(self) -> None:
        """Gesamtpruefung 17.12.2026: Seite 7 entpackt Spiel A, der Anwender waehlt derweil Spiel B - dessen Haken gingen an A."""
        app = self.app
        merkmal, beide = "sce_sys/playgo-scenario.json", ("ampr_playgo_var", "dlc_integrate_var")
        for fuer_a, fuer_b in (("", merkmal), (merkmal, "")):
            with self.subTest(a=bool(fuer_a), b=bool(fuer_b)):
                app._haken_nach_quelle_setzen(dict.fromkeys(beide, fuer_a))
                stand = app._haken_stand()                        # Seite 7 beginnt zu entpacken
                app._haken_nach_quelle_setzen(dict.fromkeys(beide, fuer_b))
                self.assertEqual(bool(fuer_b), app.ampr_playgo_var.get())
                start = self._uebergeben(haken=stand)
                self.assertEqual((bool(fuer_a), bool(fuer_a)), (start["playgo"], start["dlc"]))
                self.assertEqual(stand, app._haken_stand(), "auch der Merker 'vom Programm gesetzt' stimmt wieder")
                self._zuruecksetzen(erst=True)
        # Was der Anwender waehrenddessen selbst anhakt, bleibt seine Wahl.
        stand = app._haken_stand()
        app.ampr_playgo_var.set(True)
        self.assertTrue(self._uebergeben(haken=stand)["playgo"])

    def test_was_der_anwender_waehrend_des_entpackens_abhakt_kommt_nicht_wieder(self) -> None:
        """Schlusspruefung 17.12.2026: Das Abhaken von Hand sah aus wie ein Zuruecknehmen durch das Programm - der Stub kam trotzdem hinein."""
        app, merkmal = self.app, "sce_sys/playgo-scenario.json"

        def klick(an: bool) -> None:
            app.ampr_playgo_var.set(an)
            app._on_integration_changed()                         # der Befehl des Kaestchens

        def anderes_spiel(playgo: str) -> None:
            app._haken_nach_quelle_setzen({"ampr_playgo_var": playgo, "dlc_integrate_var": ""})

        wege = {"abgehakt": ([lambda: klick(False)], False),
                "abgehakt, dann ein anderes Spiel mit PlayGo": ([lambda: klick(False), lambda: anderes_spiel(merkmal)], False),
                "erst ein anderes Spiel, dann an und wieder ab": ([lambda: anderes_spiel(""), lambda: klick(True), lambda: klick(False)], False),
                "ab und wieder an": ([lambda: klick(False), lambda: klick(True)], True),
                "nur ein anderes Spiel": ([lambda: anderes_spiel("")], True)}
        for name, (schritte, erwartet) in wege.items():
            with self.subTest(weg=name):
                app._haken_nach_quelle_setzen({"ampr_playgo_var": merkmal, "dlc_integrate_var": merkmal})
                stand = app._haken_stand()                        # Seite 7 beginnt zu entpacken
                for schritt in schritte:
                    schritt()
                start = self._uebergeben(haken=stand)
                self.assertEqual(erwartet, start["playgo"])
                self.assertTrue(start["dlc"], "DLC EMU hat niemand abgehakt")
                self.assertIsNone(app._haken_merkstand, "nach der Uebergabe merkt sich niemand mehr etwas")
                app.ampr_playgo_var.set(False)
                app.dlc_integrate_var.set(False)
                self._zuruecksetzen(erst=True)


class QuellwechselTests(unittest.TestCase):
    def test_bei_leerer_quelle_und_anderen_aufgaben_werden_die_haken_zurueckgenommen(self) -> None:
        quelle = HAUPTDATEI.read_text(encoding="utf-8")
        funktion = next(n for n in ast.walk(ast.parse(quelle))
                        if isinstance(n, ast.FunctionDef) and n.name == "_on_source_path_changed")
        text = ast.get_source_segment(quelle, funktion) or ""
        self.assertIn("self._haken_auto_zuruecknehmen()", text)
        # Seite 7 fuehrt ihre Haken nach ihrer eigenen Wahl nach - ein Quellwechsel im Hauptfenster darf sie nicht abraeumen.
        self.assertIn('mode != "pkg_fpkg"', text)
        self.assertIn("mode not in self._EINBAU_PRUEFEN_MODI", text)

    def test_seite_7_und_aufgaben_nutzen_dieselbe_stelle(self) -> None:
        """Beide Wege (Aufgaben 1-6 und Seite 7) lesen ihre Zeilen aus ``_quelle_einbauten_zeilen`` - dort wird angehakt."""
        quelle = HAUPTDATEI.read_text(encoding="utf-8")
        funktion = next(n for n in ast.walk(ast.parse(quelle))
                        if isinstance(n, ast.FunctionDef) and n.name == "_quelle_einbauten_zeilen")
        self.assertIn("self._haken_nach_quelle(", ast.get_source_segment(quelle, funktion) or "")
        seite7 = (PROJEKT / "ps5_validator" / "ui" / "ps5_pkg_fenster.py").read_text(encoding="utf-8")
        self.assertIn("self.g._quelle_einbauten_zeilen(", seite7)


class TexteTests(unittest.TestCase):
    SPRACHEN = ("de", "en", "es", "it", "fr")

    def test_die_neuen_texte_gibt_es_in_allen_sprachen(self) -> None:
        for schluessel, felder in (("einbau_pruefung.haken_gesetzt", ("{name}", "{merkmal}")),
                                   ("einbau_pruefung.haken_entfernt", ("{name}",))):
            for sprache in self.SPRACHEN:
                with self.subTest(schluessel=schluessel, sprache=sprache):
                    text = STRINGS[schluessel][sprache]
                    self.assertTrue(text.startswith("["), text)
                    self.assertTrue(text.endswith("\n"), text)
                    for feld in felder:
                        self.assertIn(feld, text)

    #: Die Aufforderung, den Haken selbst zu setzen, je Sprache - sie ist mit dem automatischen Haken ueberfluessig.
    AUFFORDERUNG = {"de": "Haken", "en": "Tick", "es": "Marque", "it": "spuntare", "fr": "Cochez"}

    def test_der_playgo_hinweis_ohne_aufforderung_in_allen_sprachen(self) -> None:
        for sprache in self.SPRACHEN:
            with self.subTest(sprache=sprache):
                text = STRINGS["einbau_pruefung.playgo_noetig"][sprache]
                self.assertIn("{datei}", text)
                self.assertNotIn(self.AUFFORDERUNG[sprache], text)

    def test_die_hinweise_tragen_die_marke_der_warnfarbe_in_allen_sprachen(self) -> None:
        """Das Status-Log faerbt jede Zeile, die mit der Warnmarke beginnt - die beiden Hinweise muessen sie tragen."""
        for schluessel, feld in (("einbau_pruefung.playgo_noetig", "{datei}"), ("einbau_pruefung.dlc_gefunden", "{merkmal}")):
            for sprache in self.SPRACHEN:
                with self.subTest(schluessel=schluessel, sprache=sprache):
                    text = STRINGS[schluessel][sprache]
                    self.assertTrue(text.startswith(GUI._LOG_HINWEIS_MARKE + " "), text)
                    self.assertIn(feld, text)
                    self.assertTrue(text.endswith("\n"), text)

    def test_der_playgo_hinweis_ist_wortgleich_der_meldung_auf_seite_7(self) -> None:
        """Nutzerwunsch 18.11.2026: "so wie sie aussieht" - derselbe Text wie das fruehere Etikett unter der Quelle (``pkg.playgo_hinweis``)."""
        for sprache in self.SPRACHEN:
            with self.subTest(sprache=sprache):
                self.assertEqual(STRINGS["pkg.playgo_hinweis"][sprache] + "\n", STRINGS["einbau_pruefung.playgo_noetig"][sprache])


if __name__ == "__main__":
    unittest.main()
