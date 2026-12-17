# -*- coding: utf-8 -*-
"""Tests gegen eine unaufgeraeumte Pfad-Karte.

Am 21.08.2026 gemessener Ausgangszustand des Bereichs unter ZIELFORMAT:

* Die fuenf Elemente der Einbauzeile standen ueber **sechs Pixel** verteilt
  (y=218 bis y=224), weil jedes mit ``rely=0.5`` am *vorherigen* hing. Sind
  die Nachbarn unterschiedlich hoch - Kaestchen 25 px, Klappliste 34 px -,
  rundet Tk bei jedem Schritt um einen halben Pixel, und der Fehler summiert
  sich ueber die Kette.
* Die Abstaende in derselben Zeile waren 5, 8, 15 und 5 px.
* Ueber drei Bedienelementen stand **eine** 387 px breite Ueberschrift
  ("KOMPRESSION (PFS) / WORKER-THREADS / PRUEFUNG") - man sah nicht, welches
  Wort zu welchem Kasten gehoert.
* Der Hinweistext darunter begann bei y=250, die Kaestchen endeten bei y=249.

Die Messungen brauchen einen laufenden Tk-Baum; ohne Anzeige entfallen sie.
Die Quelltextpruefungen laufen immer.
"""
import io
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

HAUPTDATEI = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                          "PS5ImageConverter_Pro_FINAL_revised.py")

#: Fensterbreite, bei der rechts sicher Platz fuer die Einbauzeile ist.
#:
#: Der Umschlagpunkt haengt an der Breite der Zeile und ist deshalb gewandert:
#: Mit fuenf Bedienelementen lag er bei rund 1780 px, seit die Methodenliste
#: (v1.9.8) dazugekommen ist bei rund 1930 px. Hier nachgemessen am
#: 08.09.2026: Bei 1900 px ist die Karte 1312 px breit und die Zeile braucht
#: 1285 px - drei Pixel mehr, als der Innenrand uebriglaesst. Bei 2000 px
#: erreicht die Karte ihre Hoechstbreite von 1336 px, und es passt.
BREIT_GENUG = 2000

try:
    import tkinter as tk
    TK_DA = True
except Exception:                                    # pragma: no cover
    TK_DA = False
    tk = None


def _lade_hauptprogramm():
    import importlib.util
    if "hauptprogramm" in sys.modules:
        return sys.modules["hauptprogramm"]
    spec = importlib.util.spec_from_file_location("hauptprogramm", HAUPTDATEI)
    modul = importlib.util.module_from_spec(spec)
    sys.modules["hauptprogramm"] = modul
    spec.loader.exec_module(modul)
    return modul


class QuelltextTests(unittest.TestCase):
    """Was sich ohne Anzeige pruefen laesst."""

    @classmethod
    def setUpClass(cls):
        with io.open(HAUPTDATEI, encoding="utf-8") as datei:
            cls.quelltext = datei.read()

    def test_ausrichter_haengt_alles_am_ersten_element(self):
        """Kein ``in_=`` auf den jeweiligen Vorgaenger mehr.

        Genau diese Kette war die Ursache der Sechs-Pixel-Treppe.
        """
        for vorgaenger in ("in_=self.worker_knob",
                           "in_=self.ampr_version_combo",
                           "in_=self.ampr_playgo_check"):
            self.assertNotIn(
                vorgaenger, self.quelltext,
                "%s haengt wieder am Vorgaenger - die Rundungsfehler "
                "summieren sich dann erneut." % vorgaenger)

    def test_abstaende_kommen_aus_konstanten(self):
        for name in ("_ZEILE_ABSTAND_ENG", "_ZEILE_ABSTAND_GRUPPE",
                     "_ZEILE_ABSTAND_BESCHRIFTUNG"):
            self.assertIn(name + " = ", self.quelltext)

    def test_die_arbeitsordner_regel_steuert_auch_den_dump_haken(self):
        """TEMP-ORDNER und der Haken "Dump-Ordner im Arbeitsordner" haengen an derselben Regel (``_arbeitsordner_noetig``)."""
        rumpf = self.quelltext[self.quelltext.index("def _arbeitsordner_sichtbarkeit_setzen"):]
        rumpf = rumpf[:rumpf.index("\n    def ", 10)]
        self.assertIn("self._dump_haken_zeigen(sichtbar)", rumpf)
        self.assertIn("sichtbar = self._arbeitsordner_noetig()", rumpf)
        aufbau = self.quelltext[self.quelltext.index("self.arbeitskopie_check.grid(row=15"):]
        self.assertIn("self._arbeitsordner_sichtbarkeit_setzen()", aufbau[:900],
                      "nach dem Bau des Hakens muss die Sichtbarkeit noch einmal gesetzt werden")

    def test_nach_dem_aufbau_wird_ausgerichtet(self):
        self.assertIn("self.root.after_idle(self._kartenzeilen_ordnen)",
                      self.quelltext)

    def test_sprachwechsel_richtet_neu_aus(self):
        """Die Textbreiten aendern sich mit der Sprache, die Abstaende auch."""
        anfang = self.quelltext.index("def _apply_language")
        ende = self.quelltext.index("def _get_config_path")
        self.assertIn("_kartenzeilen_ordnen", self.quelltext[anfang:ende])

    def test_sprachwechsel_passt_den_drehknopf_an_seine_beschriftung_an(self):
        """Der Knopf ist so breit wie seine Beschriftung; WORKERS ist breiter als WORKER (Volllauf 14.11.2026)."""
        anfang = self.quelltext.index("def _apply_language")
        ende = self.quelltext.index("def _get_config_path")
        self.assertIn("self.root.after_idle(self._worker_knopf_hoehe_angleichen)", self.quelltext[anfang:ende])

    def test_wache_zieht_spaetere_breitenaenderungen_nach(self):
        """Das Zahlenfeld wird nach dem ersten Ausrichten noch schmaler."""
        self.assertIn("def _kartenzeilen_ueberwachen", self.quelltext)
        self.assertIn("def _kartenzeilen_nachziehen", self.quelltext)
        rumpf = self.quelltext[self.quelltext.index("def _kartenzeilen_nachziehen"):]
        rumpf = rumpf[:rumpf.index("\n    def ", 10)]
        self.assertIn("_zeilen_ordnen_laeuft", rumpf,
                      "Ohne Sperre richtet sich die Wache selbst wieder aus.")
        self.assertIn("after_cancel", rumpf,
                      "Ohne Abbruch des alten Auftrags laufen mehrere "
                      "Ausrichtungen uebereinander.")

    def test_jedes_bedienelement_hat_seine_eigene_beschriftung(self):
        self.assertNotIn("main.compression_worker_label", self.quelltext,
                         "Die gemeinsame Ueberschrift ueber drei Kaesten "
                         "ist wieder da.")
        for schluessel in ("main.compression_label", "main.worker_label",
                           "main.verify_label"):
            self.assertIn(schluessel, self.quelltext)

    def test_die_drei_beschriftungen_sind_uebersetzt(self):
        from ps5_validator.utils import i18n
        for schluessel in ("main.compression_label", "main.worker_label",
                           "main.verify_label"):
            eintrag = i18n.STRINGS.get(schluessel)
            self.assertIsNotNone(eintrag, "%s fehlt" % schluessel)
            for sprache in i18n.SUPPORTED_LANGUAGES:
                self.assertTrue(eintrag.get(sprache),
                                "%s fehlt auf %s" % (schluessel, sprache))

    def test_hinweistext_hat_luft_nach_oben(self):
        stelle = self.quelltext.index("self.format_info_label.grid(")
        zeile = self.quelltext[stelle:stelle + 250]
        self.assertNotIn("pady=(0,", zeile,
                         "Der Hinweis klebt wieder an den Kaestchen darueber.")


@unittest.skipUnless(TK_DA, "Keine Anzeige verfuegbar")
class KartenzeilenTests(unittest.TestCase):
    """Misst die fertige Karte aus."""

    @classmethod
    def setUpClass(cls):
        # Eine vorhandene Wurzel mitbenutzen. Laeuft dieser Test gemeinsam
        # mit einem anderen, der beim Import schon ein ``tk.Tk()`` anlegt
        # (test_fensterlayout.py tut das), haengen dessen PhotoImage-Objekte
        # an der ersten Wurzel - eine zweite sieht sie nicht und der Aufbau
        # bricht mit ``image "pyimageNNN" doesn't exist`` ab.
        cls._eigene_wurzel = tk._default_root is None
        cls.wurzel = tk._default_root or tk.Tk()
        cls.wurzel.withdraw()
        haupt = _lade_hauptprogramm()
        cls.haupt = haupt
        for name in ("askopenfilename", "askdirectory", "asksaveasfilename"):
            setattr(haupt.filedialog, name, lambda *a, **k: "")
        for name in ("showinfo", "showwarning", "showerror"):
            setattr(haupt.messagebox, name, lambda *a, **k: None)
        haupt.messagebox.askyesno = lambda *a, **k: False
        cls.app = haupt.PS5ConverterGUI(cls.wurzel)
        # Nichts aus dem Netz holen.
        cls.app._online_nachschlag_erlaubt = lambda: False
        # Die Sprache kommt aus dem Einstellungsordner, und der gehoert im ganzen Lauf allen Testdateien: Ein Test, der
        # "en" gespeichert hat, liess diese Karte im Volllauf vom 14.11.2026 englisch bauen ("WORKERS" statt "WORKER",
        # der Drehknopf 8 px breiter) - die Masse hingen am Zufall der Reihenfolge. Die Messungen unten gelten fuer Deutsch.
        cls.app._current_language = "de"
        cls.app._apply_language()
        cls._beruhigen(cls.wurzel)

    @classmethod
    def tearDownClass(cls):
        if not cls._eigene_wurzel:
            return
        try:
            cls.wurzel.destroy()
        except Exception:
            pass

    @staticmethod
    def _beruhigen(wurzel, sekunden=1.5):
        """Laesst die verzoegerten Auftraege der Oberflaeche auslaufen."""
        import time
        ende = time.perf_counter() + sekunden
        while time.perf_counter() < ende:
            wurzel.update()
            time.sleep(0.01)

    def _zeilen(self):
        eng = self.haupt.PS5ConverterGUI._ZEILE_ABSTAND_ENG
        gruppe = self.haupt.PS5ConverterGUI._ZEILE_ABSTAND_GRUPPE
        # Seit dem 12.11.2026 steht in den Luecken zwischen Zielformat, Kompression, Worker und Pruefung sowie zwischen
        # Methode und Fassung ein Pfeil (Nutzerwunsch); die Methode steht jetzt vor der Fassung.
        pfeil = self.haupt.PS5ConverterGUI._ZEILE_ABSTAND_PFEIL
        return (
            ("Pruefzeile", [("compression_combo", None),
                            ("worker_knob", pfeil),
                            ("verify_combo", pfeil)]),
            ("Einbauzeile", [("ampr_integrate_check", None),
                             ("ampr_methode_combo", eng),
                             ("ampr_version_combo", pfeil),
                             ("ampr_playgo_check", eng),
                             ("backport_integrate_check", gruppe),
                             ("backport_fw_combo", eng)]),
        )

    def test_die_abstaende_stimmen_genau(self):
        for name, kette in self._zeilen():
            with self.subTest(zeile=name):
                rechts_vorher = None
                for attribut, soll in kette:
                    widget = getattr(self.app, attribut)
                    links = widget.winfo_rootx()
                    if soll is not None:
                        self.assertEqual(
                            links - rechts_vorher, soll,
                            "%s/%s: Abstand %d statt %d px"
                            % (name, attribut, links - rechts_vorher, soll))
                    rechts_vorher = links + widget.winfo_width()

    def test_jede_zeile_steht_auf_einer_linie(self):
        """Gleich hohe Elemente muessen dieselbe Oberkante haben.

        Unterschiedlich hohe koennen es bauartbedingt nicht - ein 25 px
        hohes Kaestchen und eine 34 px hohe Klappliste haben bei gleicher
        Mitte verschiedene Oberkanten. Geprueft wird deshalb die Mitte, und
        zwar auf ein Pixel genau.
        """
        for name, kette in self._zeilen():
            with self.subTest(zeile=name):
                mitten = []
                for attribut, _soll in kette:
                    widget = getattr(self.app, attribut)
                    mitten.append((attribut,
                                   widget.winfo_rooty()
                                   + widget.winfo_height() / 2.0))
                bezug = mitten[0][1]
                for attribut, mitte in mitten[1:]:
                    self.assertLessEqual(
                        abs(mitte - bezug), 1.0,
                        "%s/%s sitzt %.1f px neben der Zeilenmitte - "
                        "genau so entstand die Sechs-Pixel-Treppe."
                        % (name, attribut, abs(mitte - bezug)))

    def test_jede_beschriftung_steht_ueber_ihrem_bedienelement(self):
        for beschriftung, bedienelement in (("perf_title", "compression_combo"),
                                            ("worker_title", "worker_knob"),
                                            ("verify_title", "verify_combo")):
            with self.subTest(beschriftung=beschriftung):
                oben = getattr(self.app, beschriftung)
                unten = getattr(self.app, bedienelement)
                self.assertEqual(
                    oben.winfo_rootx(), unten.winfo_rootx(),
                    "%s ist gegen %s verschoben" % (beschriftung, bedienelement))
                abstand = unten.winfo_rooty() - (oben.winfo_rooty()
                                                 + oben.winfo_height())
                self.assertGreaterEqual(abstand, 0,
                                        "%s ueberlappt sein Bedienelement"
                                        % beschriftung)
                self.assertLessEqual(abstand, 12,
                                     "%s schwebt %d px ueber seinem "
                                     "Bedienelement" % (beschriftung, abstand))

    def test_die_beschriftungen_ueberlappen_einander_nicht(self):
        folge = ("perf_title", "worker_title", "verify_title")
        for links_name, rechts_name in zip(folge, folge[1:]):
            links = getattr(self.app, links_name)
            rechts = getattr(self.app, rechts_name)
            self.assertLessEqual(
                links.winfo_rootx() + links.winfo_width(),
                rechts.winfo_rootx(),
                "%s laeuft in %s hinein" % (links_name, rechts_name))

    def test_hinweistext_klebt_nicht_an_den_kaestchen(self):
        # Seit 29.10.2026 steht der Hinweis direkt unter dem Zielformat; Luft braucht er jetzt zur
        # Ueberschrift der Einbauzeile darunter.
        # (Die Einbauzeile liegt per place neben der Zielformat-Liste, darunter folgt die Bauform.)
        hinweis = self.app.format_info_label
        combo = self.app.format_combo
        self.assertGreaterEqual(hinweis.winfo_rooty(), combo.winfo_rooty() + combo.winfo_height(),
                                "Der Hinweis steht unter der Zielformat-Liste.")
        self.assertLessEqual(hinweis.winfo_rooty() - (combo.winfo_rooty() + combo.winfo_height()), 12,
                             "Der Hinweis steht gleich unter der Liste, nicht weit darunter.")
        titel = self.app.bauform_title
        abstand = titel.winfo_rooty() - (hinweis.winfo_rooty() + hinweis.winfo_height())
        self.assertGreaterEqual(abstand, 8, "Nur %d px zwischen dem Hinweis und der Zeile darunter." % abstand)

    def test_beide_zeilen_passen_bei_mindestbreite(self):
        """Bei ``WINDOW_MIN_WIDTH`` darf nichts ueber die Karte hinausragen.

        Geprueft wird beides: hoch (Bildlaufleiste aus) und auf
        ``WINDOW_MIN_HEIGHT`` (Leiste an). Die Leiste nimmt 15 px von der
        Karte - genau daran scheiterte v1.8.73 um einen Pixel, weil die
        Reserve nur fuer den Fall ohne Leiste gerechnet war.
        """
        self.wurzel.deiconify()
        try:
            self.wurzel.state("normal")
        except Exception:
            pass
        try:
            for hoehe in (1050, self.haupt.WINDOW_MIN_HEIGHT):
                self.wurzel.geometry("%dx%d"
                                     % (self.haupt.WINDOW_MIN_WIDTH, hoehe))
                self._beruhigen(self.wurzel, 1.2)
                karte = self.app.path_card
                breite = karte.winfo_width()
                leiste = getattr(self.app, "content_scrollbar", None)
                an = bool(leiste.winfo_ismapped()) if leiste is not None else False
                for name, kette in self._zeilen():
                    letztes = getattr(self.app, kette[-1][0])
                    ende = (letztes.winfo_rootx() - karte.winfo_rootx()
                            + letztes.winfo_width())
                    with self.subTest(hoehe=hoehe, zeile=name):
                        self.assertGreater(breite, 100, "Karte nicht vermessbar")
                        self.assertLessEqual(
                            ende, breite,
                            "%s braucht %d px, die Karte ist bei Mindestbreite "
                            "und Fensterhoehe %d nur %d px breit "
                            "(Bildlaufleiste %s)."
                            % (name, ende, hoehe, breite,
                               "sichtbar" if an else "aus"))
        finally:
            self.wurzel.withdraw()

    def test_die_mindestbreite_rechnet_die_bildlaufleiste_mit(self):
        """Die Leiste ist bei ``WINDOW_MIN_HEIGHT`` immer da.

        Sie nimmt 15 px. Wird die Mindestbreite wieder auf einen Wert
        gesetzt, der nur ohne Leiste aufgeht, faellt das hier auf, bevor es
        jemand am schmalen Fenster bemerkt.
        """
        self.wurzel.deiconify()
        try:
            self.wurzel.state("normal")
        except Exception:
            pass
        try:
            self.wurzel.geometry("%dx%d" % (self.haupt.WINDOW_MIN_WIDTH,
                                            self.haupt.WINDOW_MIN_HEIGHT))
            self._beruhigen(self.wurzel, 1.2)
            karte = self.app.path_card
            verify = self.app.verify_combo
            ende = (verify.winfo_rootx() - karte.winfo_rootx()
                    + verify.winfo_width())
            reserve = karte.winfo_width() - ende
            self.assertGreaterEqual(
                reserve, 8,
                "Nur %d px Reserve rechts neben der Pruefstufe (Karte %d, "
                "Zeile endet %d). Mit der Bildlaufleiste bleibt kein "
                "Spielraum mehr." % (reserve, karte.winfo_width(), ende))
        finally:
            self.wurzel.withdraw()

    def _arbeitsordner(self, noetig):
        """Erzwingt die Regel, die TEMP-ORDNER und den Dump-Ordner-Haken steuert, und setzt die Sichtbarkeit neu."""
        self.app._arbeitsordner_noetig = lambda: noetig
        self.app._arbeitsordner_sichtbarkeit_setzen()
        self.wurzel.update()

    def _arbeitsordner_zuruecksetzen(self):
        self.app.__dict__.pop("_arbeitsordner_noetig", None)
        self.app._arbeitsordner_sichtbarkeit_setzen()
        self.wurzel.update()

    def test_dump_haken_stehen_bei_platz_rechts_neben_den_ersten_beiden(self):
        """Wunsch 23.10.2026: zwei Spalten - herunterfahren/senden links, Arbeitsordner/Arbeitskopie rechts.

        Seit 15.11.2026 zeigt sich der Arbeitsordner-Haken nur, wo ein Arbeitsordner gebraucht wird - hier erzwungen.
        """
        self.addCleanup(self._arbeitsordner_zuruecksetzen)
        self._arbeitsordner(True)
        self._fenster_auf(BREIT_GENUG)
        try:
            a = self.app
            self.assertTrue(a._optionen_daneben)
            for links, rechts in ((a.shutdown_check, a.dump_ordner_check), (a.senden_check, a.arbeitskopie_check)):
                self.assertLessEqual(abs(links.winfo_rooty() - rechts.winfo_rooty()), 2,
                                     "Die Haken stehen nicht auf einer Linie.")
                self.assertGreater(rechts.winfo_rootx(), links.winfo_rootx() + links.winfo_reqwidth())
            karte = a.path_card
            self.assertLessEqual(a.arbeitskopie_check.winfo_rootx() + a.arbeitskopie_check.winfo_width(),
                                 karte.winfo_rootx() + karte.winfo_width())
            self.assertEqual(a.dump_ordner_check.winfo_rootx(), a.arbeitskopie_check.winfo_rootx(),
                             "Die rechte Spalte ist schief.")
        finally:
            self.wurzel.withdraw()

    def test_dump_haken_fallen_bei_schmaler_karte_unter_die_ersten_zwei(self):
        from unittest import mock
        self.addCleanup(self._arbeitsordner_zuruecksetzen)
        self._arbeitsordner(True)
        self._fenster_auf(BREIT_GENUG)
        try:
            a = self.app
            with mock.patch.object(a.path_card, "winfo_width", return_value=700):
                a._optionskaesten_ordnen()
                self.wurzel.update()
                self.assertFalse(a._optionen_daneben)
                zeilen = [w.winfo_rooty() for w in (a.shutdown_check, a.senden_check, a.dump_ordner_check,
                                                    a.arbeitskopie_check)]
                self.assertEqual(sorted(zeilen), zeilen, "Reihenfolge von oben nach unten")
                self.assertEqual(4, len(set(zeilen)), "Vier Zeilen, keine Ueberlappung")
            a._optionskaesten_ordnen()
            self.wurzel.update()
            self.assertTrue(a._optionen_daneben)
        finally:
            self.wurzel.withdraw()

    def test_dump_haken_zeigt_sich_nur_wo_ein_arbeitsordner_gebraucht_wird(self):
        """Nutzerwunsch 15.11.2026: "Dump-Ordner im Arbeitsordner statt beim Ziel anlegen" nur, wo auch TEMP-ORDNER erscheint.

        Mit der Vorgabe (Strom an, kein LZ4-Asset-Pack) entsteht kein Zwischenordner und damit kein Dump-Ordner zum Umlenken.
        """
        a = self.app
        self.addCleanup(self._arbeitsordner_zuruecksetzen)
        self._fenster_auf(BREIT_GENUG)
        self._arbeitsordner(False)
        self.assertEqual("", a.dump_ordner_check.winfo_manager(), "ohne Arbeitsordner ist der Haken weg")
        self.assertEqual("", a.temp_entry.winfo_manager(), "wie das Feld TEMP-ORDNER")
        self.assertNotEqual("", a.arbeitskopie_check.winfo_manager(), "der Nachbar bleibt")
        self._arbeitsordner(True)
        self.assertNotEqual("", a.dump_ordner_check.winfo_manager())
        self.assertNotEqual("", a.temp_entry.winfo_manager())
        self._arbeitsordner(False)
        self.assertEqual("", a.dump_ordner_check.winfo_manager(), "und wieder weg")

    def test_dump_haken_folgt_der_regel_aus_den_einstellungen(self):
        """Ohne Erzwingen: Strom an und kein LZ4-Asset-Pack -> weg; AMPR EMU mit LZ4-Asset-Pack -> nur da, wo der Rueckfall auf den Ordner feststeht."""
        from unittest import mock
        a = self.app
        self.addCleanup(self._arbeitsordner_zuruecksetzen)
        self._fenster_auf(BREIT_GENUG)
        a._arbeitsordner_sichtbarkeit_setzen()
        self.assertEqual("", a.dump_ordner_check.winfo_manager(), "Vorgabe: Strom an, nichts eingebaut")
        with mock.patch.object(a, "_ampr_wird_eingebaut", return_value=True), \
                mock.patch.object(a, "_ampr_methode", return_value=self.haupt.AMPR_METHODE_ASSETPACK), \
                mock.patch.object(a, "_ampr_pack_verfahren", return_value="lz4"):
            with mock.patch.object(a, "_lz4_rueckfall_steht_fest", return_value=False):
                a._arbeitsordner_sichtbarkeit_setzen()
                self.wurzel.update()
                self.assertEqual("", a.dump_ordner_check.winfo_manager(), "LZ4-Asset-Pack, aber der Strom packt: kein Zwischenordner")
            with mock.patch.object(a, "_lz4_rueckfall_steht_fest", return_value=True):
                a._arbeitsordner_sichtbarkeit_setzen()
                self.wurzel.update()
                self.assertNotEqual("", a.dump_ordner_check.winfo_manager(), "LZ4-Asset-Pack mit feststehendem Rueckfall: Zwischenordner")
        with mock.patch.object(a, "_ampr_wird_eingebaut", return_value=True), \
                mock.patch.object(a, "_ampr_methode", return_value=self.haupt.AMPR_METHODE_ASSETPACK), \
                mock.patch.object(a, "_ampr_pack_verfahren", return_value="zstd"):
            a._arbeitsordner_sichtbarkeit_setzen()
            self.wurzel.update()
            self.assertEqual("", a.dump_ordner_check.winfo_manager(), "zstd laeuft im Strom")

    def test_ausgeblendeter_dump_haken_laesst_keine_luecke_und_behaelt_die_wahl(self):
        """Bei Platz rueckt "Arbeitskopie" in die erste Zeile der rechten Spalte; schmal fallen die Haken ohne Leerzeile untereinander."""
        from unittest import mock
        a = self.app
        self.addCleanup(self._arbeitsordner_zuruecksetzen)
        self._fenster_auf(BREIT_GENUG)
        gewaehlt = a.dump_in_arbeitsordner.get()
        # Mit dem Haken erscheint auch TEMP-ORDNER darueber: Der ganze Block verschiebt sich, gemessen wird daher je Zustand.
        self._arbeitsordner(True)
        self.assertLessEqual(abs(a.arbeitskopie_check.winfo_rooty() - a.senden_check.winfo_rooty()), 2,
                             "sichtbar: Arbeitskopie in der zweiten Zeile")
        self._arbeitsordner(False)
        self.assertTrue(a._optionen_daneben)
        self.assertLessEqual(abs(a.arbeitskopie_check.winfo_rooty() - a.shutdown_check.winfo_rooty()), 2,
                             "versteckt: Arbeitskopie rueckt nach oben")
        self.assertEqual(a.dump_ordner_check.winfo_manager(), "")
        self.assertEqual(gewaehlt, a.dump_in_arbeitsordner.get(), "die gespeicherte Wahl bleibt")
        with mock.patch.object(a.path_card, "winfo_width", return_value=700):
            a._optionskaesten_ordnen()
            self.wurzel.update()
            self.assertFalse(a._optionen_daneben)
            self.assertEqual("", a.dump_ordner_check.winfo_manager(), "auch gestapelt bleibt er weg")
            zeilen = [w.winfo_rooty() for w in (a.shutdown_check, a.senden_check, a.arbeitskopie_check)]
            self.assertEqual(sorted(zeilen), zeilen)
            self.assertEqual(3, len(set(zeilen)))
            luecke = zeilen[2] - zeilen[1]
            self._arbeitsordner(True)
            normal = a.arbeitskopie_check.winfo_rooty() - a.senden_check.winfo_rooty()
            self.assertLess(luecke, normal, "gestapelt entfaellt die Zeile des Hakens ganz")
        a._optionskaesten_ordnen()
        self.wurzel.update()
        self.assertTrue(a._optionen_daneben)

    def _fenster_auf(self, breite):
        """Stellt das Fenster auf eine Breite und laesst es zur Ruhe kommen."""
        self.wurzel.deiconify()
        try:
            self.wurzel.state("normal")
        except Exception:
            pass
        self.wurzel.geometry("%dx%d" % (breite, self.haupt.WINDOW_MIN_HEIGHT))
        self._beruhigen(self.wurzel, 1.2)

    def test_einbauzeile_wandert_neben_die_pruefstufe(self):
        """Ist rechts Platz, gehoert die Einbauzeile dorthin.

        Das spart eine ganze Zeile Hoehe und nutzt Flaeche, die sonst leer
        bleibt. Der Umschlagpunkt liegt bei rund 1930 px Fensterbreite
        (siehe BREIT_GENUG).
        """
        self._fenster_auf(BREIT_GENUG)
        try:
            self.assertTrue(
                self.app._einbauzeile_daneben,
                "Bei %d px Fensterbreite ist rechts genug Platz, die "
                "Einbauzeile steht aber immer noch in ihrer eigenen Zeile."
                % BREIT_GENUG)
            pruefstufe = self.app.verify_combo
            kaestchen = self.app.ampr_integrate_check
            abstand = kaestchen.winfo_rootx() - (pruefstufe.winfo_rootx()
                                                 + pruefstufe.winfo_width())
            self.assertEqual(
                abstand, self.haupt.PS5ConverterGUI._ZEILE_ABSTAND_GRUPPE,
                "Abstand zur Pruefstufe ist %d px" % abstand)
        finally:
            self.wurzel.withdraw()

    def test_in_schmalen_fenstern_liegt_die_zweite_einbauzeile_nicht_ueber_bauform(self):
        """Forum/Nutzer 12.11.2026: Die Zeile mit DLC EMU, Packverfahren, Packstufe und "Vollstaendige Pruefung" lag bei
        Mindestbreite ueber der Zeile BAUFORM. Die Rasterzeile, die die Hoehe der Einbauzeile haelt, war die der
        Ueberschrift (5) statt die des Kaestchens (6), und das Kaestchen stand mittig statt oben."""
        a = self.app
        a.ampr_integrate_var.set(True)
        a._on_integration_changed(speichern=False)
        self._fenster_auf(self.haupt.WINDOW_MIN_WIDTH)
        try:
            self.assertFalse(a._einbauzeile_daneben, "bei Mindestbreite steht die Einbauzeile in einer eigenen Zeile")
            unten_zweite_zeile = max(w.winfo_rooty() + w.winfo_height()
                                     for w in (a.dlc_integrate_check, a.ampr_pack_combo, a.ampr_stufe_combo,
                                               a.ampr_voll_check))
            oben_bauform = min(a.bauform_combo.winfo_rooty(), a.bauform_title.winfo_rooty())
            self.assertLessEqual(unten_zweite_zeile, oben_bauform,
                                 "die zweite Einbauzeile ragt %d px in BAUFORM" % (unten_zweite_zeile - oben_bauform))
            master = a.ampr_integrate_check.master
            self.assertEqual(0, int(master.grid_rowconfigure(5)["minsize"]), "die Ueberschrift bekommt keine Zusatzhoehe")
            self.assertGreaterEqual(int(master.grid_rowconfigure(6)["minsize"]), a._dlc_zeile_hoehe())
        finally:
            self.wurzel.withdraw()

    def test_bei_mindestbreite_bleiben_die_bedienzeilen_innerhalb_der_karte(self):
        """Code-Review 12.11.2026: Mit den Pfeilen in den Luecken reichte die Einbauzeile bis auf 10 px an den Kartenrand und
        die Pruefstufe ueber den Innenrand. Rechte Kanten gegen die Karte, nicht nur Abstaende untereinander."""
        self._rand_bei_mindestbreite_pruefen()

    def _rand_bei_mindestbreite_pruefen(self, wie_gebaut=False):
        """``wie_gebaut``: Den Drehknopf so breit machen, wie ihn das Programm beim Bauen misst.

        ``_worker_knopf_hoehe_angleichen`` misst die Beschriftung beim Bauen als reinen Text (samt Textrand), bevor das erste
        Neuzeichnen ihr ein Bild gibt - gemessen am 14.11.2026 auf 125 %: 68 px (WORKER) und 76 px (WORKERS) statt 64 und 72.
        Wer englisch, spanisch, italienisch oder franzoesisch startet, hat den Knopf also so breit, nicht wie nach einem Wechsel.
        """
        a = self.app
        if wie_gebaut:
            from tkinter import ttk
            probe = ttk.Label(a.path_card, text=a.worker_title.cget("text"), font=a.worker_title.cget("font"))
            try:
                breite = probe.winfo_reqwidth()
            finally:
                probe.destroy()
            a.worker_knob.durchmesser_setzen(a.worker_knob.winfo_reqheight(), breite=breite)
        self._fenster_auf(self.haupt.WINDOW_MIN_WIDTH)
        try:
            karte = a.path_card
            rechts = lambda w: w.winfo_rootx() - karte.winfo_rootx() + w.winfo_width()
            grenze = karte.winfo_width() - a._KARTEN_INNENRAND
            self.assertLessEqual(rechts(a.verify_combo), grenze,
                                 "die Pruefstufe ragt %d px ueber den Innenrand" % (rechts(a.verify_combo) - grenze))
            self.assertLessEqual(rechts(a.backport_fw_combo), karte.winfo_width() - 10,
                                 "die Firmware-Liste reicht bis %d px an den Kartenrand" % (karte.winfo_width() - rechts(a.backport_fw_combo)))
        finally:
            if wie_gebaut:
                a._worker_knopf_hoehe_angleichen()
                self._beruhigen(self.wurzel, 0.6)
            self.wurzel.withdraw()

    def test_jeder_listenwert_der_einbauzeile_steht_im_feld_ganz(self):
        """Gemessen 19.11.2026 mit ``Entry.xview()``: Das Methode-Feld war 9 Zeichen breit, "Asset-Pack" brauchte etwas mehr - bei 100 % und
        175 % Skalierung fehlte das "k" (bei 125 % blieb 1 px Luft). Die Testreihe laeuft mit 125 % (``conftest``: DPI-bewusst), und ``tk
        scaling`` laesst sich nach dem Bau nicht umstellen - deshalb gilt neben "ganz sichtbar" (``xview``) ein Mindestabstand: Bei 125 % muss
        der Text ``LUFT`` px weniger breit sein als der Textbereich (bei 100 % fehlten 4 px; mit 9 Zeichen blieb 1 px, mit 10 sind es 9).
        Jeder Wert der Listen zaehlt; bei der Firmware-Liste auch die zweistelligen Staende eines eigenen Satzes (10 bis 13)."""
        import tkinter.font as tkfont
        # Bei 100 % zaehlt allein "ganz sichtbar": Der knappste Fall wird dort unmittelbar gemessen (16.12.2026: 2 px Luft).
        LUFT = 4 if float(self.wurzel.tk.call("tk", "scaling")) >= 1.5 else 0
        a = self.app
        self._fenster_auf(self.haupt.WINDOW_MIN_WIDTH)
        try:
            for name, var_name, mehr in (("ampr_methode_combo", "ampr_methode_var", ()), ("ampr_pack_combo", "_ampr_pack_var", ()),
                                         ("ampr_stufe_combo", "_ampr_stufe_var", ()),
                                         ("backport_fw_combo", "backport_fw_var", ("10", "13"))):
                feld, variable = getattr(a, name), getattr(a, var_name)
                werte = [*self.wurzel.tk.splitlist(feld.cget("values")), *mehr]
                if name != "ampr_stufe_combo":                  # die Stufen stehen nur mit Asset-Pack in der Liste
                    self.assertTrue(werte, "%s hat Listenwerte" % name)
                mitte = feld.winfo_height() // 2
                bereich = sum(1 for x in range(feld.winfo_width()) if feld.identify(x, mitte) == "textarea")
                schrift = tkfont.Font(font=str(feld.cget("font")))
                vorher = variable.get()
                try:
                    for wert in werte:
                        with self.subTest(feld=name, wert=wert):
                            variable.set(wert)
                            self._beruhigen(self.wurzel, 0.1)
                            feld.xview_moveto(0)
                            self.wurzel.update()
                            self.assertGreaterEqual(feld.xview()[1], 0.999,
                                                    "%s zeigt %r nur zu %d %%" % (name, wert, round(feld.xview()[1] * 100)))
                            self.assertGreaterEqual(bereich - schrift.measure(wert), LUFT,
                                                    "%s: %r hat nur %d px Luft im Textbereich (%d px)"
                                                    % (name, wert, bereich - schrift.measure(wert), bereich))
                finally:
                    variable.set(vorher)
        finally:
            self.wurzel.withdraw()

    def test_die_hoehe_der_einbauzeile_haengt_an_der_zeile_des_kaestchens(self):
        with io.open(HAUPTDATEI, encoding="utf-8") as datei:
            text = datei.read()
        quelle = text[text.index("def _integrationszeile_hoehe_setzen"):]
        quelle = quelle[:quelle.index("def _hintergrund_ist_aktuell")]
        self.assertRegex(quelle, r"grid_rowconfigure\(\s*6,", "das Kaestchen steht in Rasterzeile 6")
        self.assertNotRegex(quelle, r"grid_rowconfigure\(\s*5,")

    def test_bauform_steht_direkt_unter_dem_hinweis_wenn_die_einbauzeile_daneben_steht(self):
        """Die beiden Rasterzeilen der Einbauzeile fallen dann zusammen - kein Loch zwischen Hinweis und BAUFORM.

        Nutzerwunsch 30.10.2026: BAUFORM (Container) soll unter dem Formathinweis stehen. Vorher blieben gut 100 px
        leer, weil die Zeilen fuer die Einbauzeile ihre Hoehe behielten, obwohl sie rechts daneben steht.
        """
        self._fenster_auf(BREIT_GENUG)
        try:
            self.assertTrue(self.app._einbauzeile_daneben)
            hinweis = self.app.format_info_label
            bauform = self.app.bauform_title
            if not (hinweis.winfo_ismapped() and bauform.winfo_ismapped()):
                self.skipTest("Hinweis oder BAUFORM sind in diesem Modus nicht sichtbar.")
            luecke = bauform.winfo_rooty() - (hinweis.winfo_rooty() + hinweis.winfo_height())
            self.assertLessEqual(luecke, 40, "Zwischen Hinweis und BAUFORM liegen %d px." % luecke)
        finally:
            self.wurzel.withdraw()

    def test_zielordner_und_temp_springen_bei_keiner_aufgabe_und_keinem_format(self):
        """Hinweis (eine oder zwei Zeilen) und BAUFORM (sichtbar oder nicht) halten ihre Hoehe: nichts springt.

        Gemessen am 30.10.2026 vor der Aenderung: ZIELORDNER stand bei y=187, 202 oder 247, TEMP bei 265, 280 oder
        325 - je nach Aufgabe und Zielformat. Aufgabe 8 (Validator) hat kein Ziel und bleibt aussen vor.
        """
        self._fenster_auf(BREIT_GENUG)
        app = self.app
        vorher = (app.current_mode.get(), app.target_format.get())
        try:
            ziele, temps, luecken = set(), set(), []
            for modus in ("pack_folder", "unpack_to_exfat", "pack_file", "ffpkg_to_ffpfsc",
                          "batch_convert", "universal_convert"):
                app._set_mode_from_sidebar(modus)
                self.wurzel.update_idletasks()
                for wahl in list(app.format_combo["values"]):
                    app.target_format.set(wahl)
                    app._format_hinweis_setzen(modus)
                    self.wurzel.update_idletasks()
                    if not app.dest_title.winfo_ismapped():
                        continue
                    ziele.add(app.dest_title.winfo_rooty())
                    temps.add(app.temp_title.winfo_rooty())
                    unten = app.format_info_label.winfo_rooty() + app.format_info_label.winfo_height()
                    luecken.append(app.dest_title.winfo_rooty() - unten)
            self.assertEqual(1, len(ziele), "ZIELORDNER springt: %s" % sorted(ziele))
            self.assertEqual(1, len(temps), "TEMP-ORDNER springt: %s" % sorted(temps))
            self.assertGreaterEqual(min(luecken), 12, "ZIELORDNER klebt am Hinweis (%d px)." % min(luecken))
        finally:
            app._set_mode_from_sidebar(vorher[0])
            app.target_format.set(vorher[1])
            self.wurzel.withdraw()

    def test_einbauzeile_faellt_bei_schmalem_fenster_zurueck(self):
        """Reicht die Breite nicht, muss sie zurueck in die eigene Zeile.

        Sonst steht ihr Ende ausserhalb der Karte - unsichtbar und nicht
        anklickbar. Genau dieser Fehler wurde in v1.8.69 behoben.
        """
        self._fenster_auf(self.haupt.WINDOW_MIN_WIDTH)
        try:
            self.assertFalse(
                self.app._einbauzeile_daneben,
                "Bei Mindestbreite passt die Einbauzeile nicht neben die "
                "Pruefstufe, sie steht aber trotzdem dort.")
            karte = self.app.path_card
            letztes = self.app.backport_fw_combo
            ende = (letztes.winfo_rootx() - karte.winfo_rootx()
                    + letztes.winfo_width())
            self.assertLessEqual(ende, karte.winfo_width())
        finally:
            self.wurzel.withdraw()

    def test_der_umbruch_geht_in_beide_richtungen(self):
        """Breiter, schmaler, wieder breiter - der Zustand muss folgen."""
        try:
            for breite, erwartet in ((BREIT_GENUG, True),
                                     (self.haupt.WINDOW_MIN_WIDTH, False),
                                     (BREIT_GENUG, True)):
                self._fenster_auf(breite)
                with self.subTest(breite=breite):
                    self.assertEqual(bool(self.app._einbauzeile_daneben),
                                     erwartet)
        finally:
            self.wurzel.withdraw()

    def test_alle_beschriftungen_stehen_auf_einer_linie(self):
        """Auch die Einbau-Ueberschrift, wenn die Zeile daneben steht.

        Ihr Kaestchen ist niedriger als die Klapplisten der oberen Zeile und
        sitzt deshalb tiefer. Ueber dem Kaestchen ausgerichtet saesse die
        Ueberschrift acht Pixel unter den anderen.
        """
        self._fenster_auf(BREIT_GENUG)
        try:
            namen = ("format_title", "perf_title", "worker_title",
                     "verify_title", "integrate_title")
            hoehen = {n: getattr(self.app, n).winfo_rooty() for n in namen}
            bezug = hoehen["format_title"]
            for name, y in hoehen.items():
                self.assertLessEqual(
                    abs(y - bezug), 1,
                    "%s steht %d px neben der Beschriftungslinie"
                    % (name, abs(y - bezug)))
        finally:
            self.wurzel.withdraw()

    def test_sprachwechsel_laesst_die_zeilen_in_ordnung(self):
        vorher = self.app._current_language
        try:
            # Volllauf 14.11.2026: Auf Englisch, Spanisch, Italienisch und Franzoesisch heisst die Beschriftung
            # ueber dem Drehknopf "WORKERS" - 8 px breiter als "WORKER" - und die Pruefstufe stand bei Mindestbreite 4 px
            # ueber dem Innenrand. Deutsch allein sah es nicht.
            for sprache in ("en", "es", "it", "fr", "de"):
                self.app._current_language = sprache
                self.app._apply_language()
                self._beruhigen(self.wurzel, 1.2)
                with self.subTest(sprache=sprache):
                    self.test_die_abstaende_stimmen_genau()
                    self.test_die_beschriftungen_ueberlappen_einander_nicht()
                    # Der Knopf folgt der Beschriftung: ohne das stuende er nach dem Wechsel noch in der Breite der Startsprache.
                    titel = self.app.worker_title.winfo_reqwidth()
                    self.assertEqual(self.app.worker_knob.winfo_reqwidth(), max(titel, self.app.worker_knob.winfo_reqheight()),
                                     "der Drehknopf ist nicht so breit wie seine Beschriftung (%d px)" % titel)
                    self._rand_bei_mindestbreite_pruefen()
                    self._rand_bei_mindestbreite_pruefen(wie_gebaut=True)
        finally:
            self.app._current_language = vorher
            self.app._apply_language()
            self._beruhigen(self.wurzel, 1.0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
