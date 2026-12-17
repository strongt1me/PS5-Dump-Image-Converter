# -*- coding: utf-8 -*-
"""Kein Weg loescht etwas, bevor der Ersatz fertig ist.

Vier Befunde des Pruefstands vom 06.09.2026, alle derselben Bauart: Erst
wird geloescht, dann gebaut. Scheitert der Bau - voller Datentraeger,
Abbruch durch den Anwender, Fehler im Werkzeug -, hat der Anwender beides
verloren.

**Aufgabe 4 mit Zielformat .ffpkg loeschte die QUELLE.** Steht im Feld ZIEL
derselbe Ordner, in dem die Quelle liegt - der Normalfall, wenn alles in
einem Spieleordner liegt -, dann zeigt der "erwartete Ausgabepfad" auf die
Quelldatei selbst. Gemessen:

    _get_expected_output_path("ffpkg_to_ffpfsc",
                              r"D:\\PS5 Spiele\\Spiel.ffpkg",
                              r"D:\\PS5 Spiele")
    -> "D:\\PS5 Spiele\\Spiel.ffpkg"

Auf "ja, ueberschreiben" folgte ``os.remove`` auf genau diese Datei, bevor
ein einziger Arbeitsschritt begonnen hatte.

**Aufgabe 5 fragte gar nicht.** ``_get_expected_output_path`` liefert fuer
``batch_convert`` ``None``, womit der ganze Ueberschreib-Block in
``_launch_task`` uebersprungen wurde. Der erste Packschritt entfernte eine
vorhandene Zieldatei dann kommentarlos. Ausgerechnet in der Aufgabe, in der
zehn Dateien in einen Ordner gehen und Namensgleichheit beim
Wiederholungslauf der Normalfall ist.

**Der AMPR-Manager loeschte den Container**, bevor der neue gebaut war -
in beiden Zweigen (.ffpfsc/.ffpfs und .exfat).

Das Muster dagegen steht im Programm schon: ``_build_ffpkg_from_folder``
baut ueber eine Zwischendatei und uebernimmt erst am Schluss mit
``os.replace``. Auf demselben Datentraeger ist das unteilbar - entweder
steht die neue Datei da oder die alte, nie ein Rumpf.
"""
from __future__ import annotations

import ast
import io
import os
import sys
import tempfile
import unittest
from pathlib import Path

PROJEKT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJEKT))

import pruefumgebung                                        # noqa: E402
pruefumgebung.umlenken("ueberschreiben")

from ps5_validator.utils import i18n                        # noqa: E402
import PS5ImageConverter_Pro_FINAL_revised as APP           # noqa: E402


class _Var:
    """So viel von tk.StringVar, wie _get_selected_target_type anfasst."""

    def __init__(self, wert: str) -> None:
        self._wert = wert

    def get(self) -> str:
        return self._wert


def _gui():
    return APP.PS5ConverterGUI.__new__(APP.PS5ConverterGUI)


class ZielIstQuelleTests(unittest.TestCase):
    """Der Fall, in dem der Ausgabepfad auf die Quelle zeigt."""

    def test_der_ausgabepfad_kann_die_quelle_sein(self):
        """Die Vorbedingung des Befunds - gemessen, nicht angenommen."""
        gui = _gui()
        gui.target_format = _Var(".ffpkg")
        quelle = os.path.join("D:", os.sep, "PS5 Spiele", "Spiel.ffpkg")
        ziel = os.path.dirname(quelle)
        pfad = gui._get_expected_output_path("ffpkg_to_ffpfsc", quelle, ziel)
        self.assertEqual(os.path.normcase(os.path.abspath(quelle)),
                         os.path.normcase(os.path.abspath(pfad)))

    def test_dann_wird_nicht_geloescht(self):
        """Ueber den Syntaxbaum: Vor dem os.remove steht der Vergleich."""
        with io.open(APP.__file__, "rb") as fh:
            baum = ast.parse(fh.read().decode("utf-8"))
        knoten = next(k for k in ast.walk(baum)
                      if isinstance(k, ast.FunctionDef) and k.name == "_run_engine_thread")
        quelltext = ast.unparse(knoten)
        # Seit 14.11.2026 ueber pfadvergleich (auch dieselbe Datei in anderer Schreibung auf macOS/exFAT unter Linux).
        self.assertIn("pfadvergleich.gleicher_ort(output_exists_path, src)",
                      quelltext,
                      "Der Vergleich Ziel==Quelle fehlt - dann loescht der "
                      "Ueberschreib-Zweig wieder die Quelldatei.")

    def test_der_hinweis_gibt_es_in_beiden_sprachen(self):
        eintrag = i18n.STRINGS["log.ziel_ist_quelle"]
        self.assertTrue(eintrag.get("de"))
        self.assertTrue(eintrag.get("en"))

    def test_der_ueberschreib_dialog_ist_nicht_mehr_fest_deutsch(self):
        with io.open(APP.__file__, "rb") as fh:
            baum = ast.parse(fh.read().decode("utf-8"))
        knoten = next(k for k in ast.walk(baum)
                      if isinstance(k, ast.FunctionDef) and k.name == "_run_engine_thread")
        quelltext = ast.unparse(knoten)
        self.assertNotIn("Datei überschreiben?", quelltext)
        self.assertNotIn("Die Ausgabedatei existiert bereits", quelltext)
        self.assertIn("dialog.msg.target_file_exists_overwrite_confirm", quelltext)


class SammelUeberschreibenTests(unittest.TestCase):
    """Aufgabe 5 fragt jetzt - einmal, nicht zehnmal."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="ueberschreiben_")
        self.ordner = Path(self.tmp.name)
        self.quelle = self.ordner / "Spiel.exfat"
        self.quelle.write_bytes(b"Q" * 64)
        self.vorhanden = self.ordner / "Spiel.ffpfsc"
        self.vorhanden.write_bytes(b"altes Ergebnis")

    def tearDown(self):
        self.tmp.cleanup()

    def _gui(self, antwort: bool):
        gui = _gui()
        gui.root = object()      # nur die Anwesenheit zaehlt
        gui._t = lambda s, **kw: s
        self.protokoll: list[str] = []
        gui._append_to_log = self.protokoll.append
        self.gefragt: list[str] = []

        def _fragen(titel, text, **_k):
            self.gefragt.append(titel)
            return antwort
        gui._ask_yesno_threadsafe = _fragen
        gui._batch_ueberschreiben = None
        return gui

    def test_bei_vorhandener_datei_wird_gefragt(self):
        gui = self._gui(antwort=True)
        self.assertTrue(gui._batch_ueberschreiben_klaeren(
            str(self.quelle), str(self.ordner), "ffpfsc"))
        self.assertEqual(1, len(self.gefragt))

    def test_ein_nein_ueberspringt_die_datei(self):
        gui = self._gui(antwort=False)
        self.assertFalse(gui._batch_ueberschreiben_klaeren(
            str(self.quelle), str(self.ordner), "ffpfsc"))
        self.assertIn("batch.uebersprungen_vorhanden", self.protokoll[0])

    def test_die_datei_bleibt_dabei_unangetastet(self):
        gui = self._gui(antwort=False)
        gui._batch_ueberschreiben_klaeren(str(self.quelle), str(self.ordner),
                                          "ffpfsc")
        self.assertEqual(b"altes Ergebnis", self.vorhanden.read_bytes())

    def test_gefragt_wird_nur_einmal_je_lauf(self):
        """Zehn Adressen, ein Fenster - sonst klickt der Anwender zehnmal."""
        gui = self._gui(antwort=True)
        for _ in range(10):
            gui._batch_ueberschreiben_klaeren(str(self.quelle),
                                              str(self.ordner), "ffpfsc")
        self.assertEqual(1, len(self.gefragt))

    def test_ohne_vorhandene_datei_wird_nicht_gefragt(self):
        gui = self._gui(antwort=True)
        self.assertTrue(gui._batch_ueberschreiben_klaeren(
            str(self.quelle), str(self.ordner), "ffpkg"))
        self.assertEqual([], self.gefragt)

    def test_ziel_gleich_quelle_fragt_nicht(self):
        # Dieselbe Datei - die Wege bauen daneben und ersetzen am Schluss.
        gui = self._gui(antwort=False)
        self.assertTrue(gui._batch_ueberschreiben_klaeren(
            str(self.quelle), str(self.ordner), "exfat"))
        self.assertEqual([], self.gefragt)

    def test_ohne_oberflaeche_wird_nicht_gefragt(self):
        """Automatisierung und --cli haben schon entschieden."""
        gui = _gui()
        gui._t = lambda s, **kw: s
        gui._append_to_log = lambda _t: None
        gui._batch_ueberschreiben = None
        self.assertTrue(gui._batch_ueberschreiben_klaeren(
            str(self.quelle), str(self.ordner), "ffpfsc"))

    def test_die_antwort_gilt_nicht_fuer_den_naechsten_lauf(self):
        with io.open(APP.__file__, "rb") as fh:
            baum = ast.parse(fh.read().decode("utf-8"))
        knoten = next(k for k in ast.walk(baum)
                      if isinstance(k, ast.FunctionDef)
                      and k.name == "_run_flexible_conversion")
        self.assertIn("self._batch_ueberschreiben = None", ast.unparse(knoten),
                      "Ohne Ruecksetzer entscheidet der vorige Lauf ueber die "
                      "Dateien des naechsten.")

    def test_die_schleife_fragt_vor_dem_bauen(self):
        with io.open(APP.__file__, "rb") as fh:
            baum = ast.parse(fh.read().decode("utf-8"))
        knoten = next(k for k in ast.walk(baum)
                      if isinstance(k, ast.FunctionDef)
                      and k.name == "_run_flexible_conversion")
        text = ast.unparse(knoten)
        i_frage = text.find("_batch_ueberschreiben_klaeren")
        i_bau = text.find("_execute_conversion_by_type")
        self.assertGreater(i_frage, 0, "Es wird gar nicht gefragt")
        self.assertLess(i_frage, i_bau, "Gefragt wird erst nach dem Bauen")

    def test_ein_ergebnis_dieses_laufs_bleibt_stehen(self):
        """Pruefmatrix J1, 12.09.2026: Spiel.exfat und Spiel.ffpkg zeigen auf
        dieselbe Spiel.ffpfsc - die zweite entfernte das Ergebnis der ersten."""
        gui = self._gui(antwort=True)
        gui._batch_erzeugte_ziele = {
            os.path.normcase(os.path.abspath(str(self.vorhanden)))}
        self.assertFalse(gui._batch_ueberschreiben_klaeren(
            str(self.quelle), str(self.ordner), "ffpfsc"))
        self.assertEqual([], self.gefragt,
                         "Gefragt wird nicht - ein Ja zerstoerte das eigene Ergebnis.")
        self.assertIn("batch.namensgleich_uebersprungen", self.protokoll[0])
        self.assertEqual(b"altes Ergebnis", self.vorhanden.read_bytes())

    def test_ein_ergebnis_dieses_laufs_bleibt_auch_ohne_fenster_stehen(self):
        """Gerade dort: Mit --yes oder ohne Oberflaeche wird nie gefragt."""
        gui = _gui()
        gui._t = lambda s, **kw: s
        gui._append_to_log = lambda _t: None
        gui._batch_ueberschreiben = None
        gui._batch_erzeugte_ziele = {
            os.path.normcase(os.path.abspath(str(self.vorhanden)))}
        self.assertFalse(gui._batch_ueberschreiben_klaeren(
            str(self.quelle), str(self.ordner), "ffpfsc"))

    def test_ein_frueherer_lauf_wird_weiter_gefragt(self):
        """Die Gegenprobe: Liegt die Datei schon vor dem Lauf da, gilt die Frage."""
        gui = self._gui(antwort=True)
        gui._batch_erzeugte_ziele = set()
        self.assertTrue(gui._batch_ueberschreiben_klaeren(
            str(self.quelle), str(self.ordner), "ffpfsc"))
        self.assertEqual(1, len(self.gefragt))

    def test_die_schleife_merkt_sich_was_sie_schreibt(self):
        with io.open(APP.__file__, "rb") as fh:
            baum = ast.parse(fh.read().decode("utf-8"))
        knoten = next(k for k in ast.walk(baum)
                      if isinstance(k, ast.FunctionDef)
                      and k.name == "_run_flexible_conversion")
        text = ast.unparse(knoten)
        self.assertIn("self._batch_erzeugte_ziele = set()", text,
                      "Ohne Ruecksetzer gaelten Ergebnisse des vorigen Laufs "
                      "als eigene.")
        i_merken = text.find("self._batch_erzeugte_ziele.add(")
        i_bau = text.find("_execute_conversion_by_type")
        self.assertGreater(i_merken, i_bau, "Gemerkt wird nicht nach dem Bauen.")

    def test_die_texte_gibt_es_in_beiden_sprachen(self):
        for schluessel in ("batch.ueberschreiben_frage",
                           "batch.uebersprungen_vorhanden",
                           "batch.namensgleich_uebersprungen"):
            eintrag = i18n.STRINGS[schluessel]
            self.assertTrue(eintrag.get("de"), schluessel)
            self.assertTrue(eintrag.get("en"), schluessel)

    def test_die_schlusszeile_nennt_den_richtigen_grund(self):
        """Matrixlauf 03.11.2026: Zwei Abbilder gleichen Namens, die zweite wurde
        mit der Meldung "namensgleich" uebersprungen - die Schlusszeile sagte
        trotzdem, sie habe "bereits im Zielformat vorgelegen"."""
        with io.open(APP.__file__, "rb") as fh:
            baum = ast.parse(fh.read().decode("utf-8"))
        knoten = next(k for k in ast.walk(baum)
                      if isinstance(k, ast.FunctionDef)
                      and k.name == "_run_flexible_conversion")
        text = ast.unparse(knoten)
        # Der Zweig "Datei vorhanden / namensgleich" kennzeichnet sich selbst ...
        i_vorhanden = text.find("'detail': self._t('batch.uebersprungen_vorhanden')")
        self.assertGreater(i_vorhanden, 0)
        self.assertIn("'skipped_vorhanden': True", text[max(0, i_vorhanden - 200):i_vorhanden])
        # ... und die Zusammenfassung zaehlt beide Gruende getrennt.
        self.assertIn("batch.skipped_summary_vorhanden", text)
        self.assertIn("batch.nothing_to_do_vorhanden", text)
        self.assertIn("uebersprungen - vorhanden", text.replace("  ", " "),
                      "Die Zeile 'bereits im Zielformat' darf die anderen nicht mitzaehlen.")

    def test_die_neuen_schlusszeilen_gibt_es_in_allen_sprachen(self):
        for schluessel in ("batch.skipped_summary_vorhanden", "batch.nothing_to_do_vorhanden"):
            eintrag = i18n.STRINGS[schluessel]
            for sprache in ("de", "en", "es", "it", "fr"):
                self.assertTrue(eintrag.get(sprache), (schluessel, sprache))
        self.assertIn("{count}", i18n.STRINGS["batch.skipped_summary_vorhanden"]["de"])


class BatchVorpruefungTests(unittest.TestCase):
    """_batch_vorpruefung klaert alle Rueckfragen vor dem ersten Byte Arbeit."""

    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix="vorpruef_")
        self.ordner = Path(self.tmp.name)
        # Quellordner (fuer Arbeitskopie-Pruefung)
        self.src_ordner = self.ordner / "Spiel_A"
        self.src_ordner.mkdir()
        # Quelldatei (kein Ordner)
        self.src_datei = self.ordner / "Spiel_B.exfat"
        self.src_datei.write_bytes(b"X" * 32)
        # Vorhandene Zieldatei fuer Ueberschreib-Test
        self.vorhanden = self.ordner / "Spiel_B.ffpfsc"
        self.vorhanden.write_bytes(b"alt")

    def tearDown(self):
        self.tmp.cleanup()

    def _gui(self, antwort=True, ampr=False, backport=False, arbeitskopie_vorher=False):
        gui = _gui()
        gui.root = object()
        gui._t = lambda s, **kw: s
        gui._append_to_log = lambda _: None
        self.gefragt: list[str] = []

        def _fragen(_titel, _text, **_k):
            self.gefragt.append(_titel)
            return antwort
        gui._ask_yesno_threadsafe = _fragen
        gui._batch_ueberschreiben = None
        gui._batch_arbeitskopie_vorab = None
        gui._tk_wert = lambda k, dflt=None: (
            ampr if k == "ampr_integrate_var" else
            backport if k == "backport_integrate_var" else dflt)
        gui._arbeitskopie_vorher_aktiv = lambda: arbeitskopie_vorher
        return gui

    def test_gibt_true_zurueck_wenn_kein_konflikt(self):
        gui = self._gui()
        self.assertTrue(gui._batch_vorpruefung(
            [str(self.src_datei)], str(self.ordner), "ffpkg"))
        self.assertEqual([], self.gefragt)

    def test_vorhanden_zieldatei_loest_frage_aus(self):
        """Zieldatei existiert bereits -> Ueberschreiben-Dialog vorab."""
        gui = self._gui(antwort=True)
        gui._batch_vorpruefung(
            [str(self.src_datei)], str(self.ordner), "ffpfsc")
        self.assertEqual(1, len(self.gefragt))
        self.assertIs(True, gui._batch_ueberschreiben)

    def test_nicht_vorhanden_keine_frage(self):
        gui = self._gui()
        gui._batch_vorpruefung(
            [str(self.src_datei)], str(self.ordner), "ffpkg")
        self.assertEqual([], self.gefragt)
        self.assertIsNone(gui._batch_ueberschreiben)

    def test_ohne_fenster_keine_dialoge(self):
        gui = self._gui()
        gui.root = None
        self.assertTrue(gui._batch_vorpruefung(
            [str(self.src_datei)], str(self.ordner), "ffpfsc"))
        self.assertEqual([], self.gefragt)

    def test_arbeitskopie_frage_bei_ampr_und_ordner(self):
        """AMPR aktiv + Ordner-Quelle -> Arbeitskopie einmalig vorab fragen."""
        gui = self._gui(antwort=True, ampr=True)
        gui._batch_vorpruefung(
            [str(self.src_ordner)], str(self.ordner), "ffpfsc")
        self.assertEqual(1, len(self.gefragt))
        self.assertIs(True, gui._batch_arbeitskopie_vorab)

    def test_arbeitskopie_nein_wird_gespeichert(self):
        gui = self._gui(antwort=False, backport=True)
        gui._batch_vorpruefung(
            [str(self.src_ordner)], str(self.ordner), "ffpfsc")
        self.assertIs(False, gui._batch_arbeitskopie_vorab)

    def test_arbeitskopie_nicht_gefragt_ohne_ordner_quelle(self):
        """Nur Datei-Quellen -> Arbeitskopie-Frage entfallt."""
        gui = self._gui(antwort=True, ampr=True)
        gui._batch_vorpruefung(
            [str(self.src_datei)], str(self.ordner), "ffpfsc")
        # Nur Ueberschreiben-Dialog koennte kommen (Ziel existiert), kein 2. fuer Kopie.
        self.assertIsNone(gui._batch_arbeitskopie_vorab)

    def test_arbeitskopie_nicht_gefragt_wenn_einstellung_aktiv(self):
        gui = self._gui(antwort=True, ampr=True, arbeitskopie_vorher=True)
        gui._batch_vorpruefung(
            [str(self.src_ordner)], str(self.ordner), "ffpfsc")
        self.assertIsNone(gui._batch_arbeitskopie_vorab)

    def test_arbeitskopie_nicht_gefragt_ohne_ampr_oder_backport(self):
        gui = self._gui(antwort=True, ampr=False, backport=False)
        gui._batch_vorpruefung(
            [str(self.src_ordner)], str(self.ordner), "ffpfsc")
        self.assertIsNone(gui._batch_arbeitskopie_vorab)

    def test_ordner_mit_punkt_im_namen_wird_erkannt(self):
        """Gesamtpruefung 14.11.2026, S-B: "Astro.Bot.PS5" baut "Astro.Bot.PS5.ffpfsc", nicht "Astro.Bot.ffpfsc"."""
        quelle = self.ordner / "quellen" / "Astro.Bot.PS5"
        (quelle / "sce_sys").mkdir(parents=True)
        (self.ordner / "Astro.Bot.PS5.ffpfsc").write_bytes(b"frueheres Ergebnis")
        gui = self._gui(antwort=False)
        gui._batch_vorpruefung([str(quelle), str(self.src_datei)], str(self.ordner), "ffpfsc")
        self.assertEqual(1, len(self.gefragt))
        gui._batch_ueberschreiben = None
        self.gefragt.clear()
        gui._batch_erzeugte_ziele = set()
        self.assertFalse(gui._batch_ueberschreiben_klaeren(str(quelle), str(self.ordner), "ffpfsc"))
        self.assertEqual(1, len(self.gefragt))
        self.assertEqual(b"frueheres Ergebnis", (self.ordner / "Astro.Bot.PS5.ffpfsc").read_bytes())

    def test_gegenprobe_die_gekuerzte_datei_loest_nichts_aus(self):
        """Nur die Datei mit dem ganzen Ordnernamen zaehlt - "Astro.Bot.ffpfsc" ist ein anderes Ergebnis."""
        quelle = self.ordner / "quellen" / "Astro.Bot.PS5"
        (quelle / "sce_sys").mkdir(parents=True)
        (self.ordner / "Astro.Bot.ffpfsc").write_bytes(b"anderes Spiel")
        gui = self._gui(antwort=False)
        gui._batch_erzeugte_ziele = set()
        self.assertTrue(gui._batch_ueberschreiben_klaeren(str(quelle), str(self.ordner), "ffpfsc"))
        self.assertEqual([], self.gefragt)

    def test_ordner_zu_ordner_raeumt_vorab_nichts(self):
        """Gesamtpruefung 01.12.2026, G1: Dump-Ordner -> Dump-Ordner fragt und ersetzt erst _mode_ordner_einbau."""
        quelle = self.ordner / "quellen" / "Spiel_A"
        quelle.mkdir(parents=True)
        ziel = self.ordner / "ziel"
        vorhanden = ziel / "Spiel_A"
        vorhanden.mkdir(parents=True)
        (vorhanden / "frueher.bin").write_bytes(b"frueheres Ergebnis")
        gui = self._gui(antwort=True, ampr=True)
        gui._ausgabe_vorlage = lambda: APP.ausgabename.STANDARD
        gui._batch_erzeugte_ziele = set()
        gui._batch_ueberschreiben = True
        self.assertTrue(gui._batch_ueberschreiben_klaeren(str(quelle), str(ziel), "folder"))
        self.assertTrue((vorhanden / "frueher.bin").is_file())
        gui._batch_ueberschreiben = None
        self.assertTrue(gui._batch_vorpruefung([str(quelle)], str(ziel), "folder"))
        # Weder die Ueberschreib- noch die Arbeitskopie-Frage: beide stellt der Weg selbst.
        self.assertEqual([], self.gefragt)
        self.assertIsNone(gui._batch_arbeitskopie_vorab)
        self.assertTrue((vorhanden / "frueher.bin").is_file())

    def test_dateiquelle_verliert_nur_die_endung(self):
        gui = self._gui()
        self.assertEqual("Spiel_B", gui._batch_zielname(str(self.src_datei), "ffpfsc"))
        self.assertEqual("Spiel_A", gui._batch_zielname(str(self.src_ordner), "ffpfsc"))

    def test_i18n_schluessel_vorhanden(self):
        from ps5_validator.utils import i18n
        eintrag = i18n.STRINGS.get("batch.vorpruef_arbeitskopie_frage")
        self.assertIsNotNone(eintrag, "i18n-Schluessel fehlt")
        self.assertTrue(eintrag.get("de"))
        self.assertTrue(eintrag.get("en"))


class AmprManagerTests(unittest.TestCase):
    """Der Container wird nicht mehr vor dem Bau entfernt."""

    @classmethod
    def setUpClass(cls):
        with io.open(APP.__file__, "rb") as fh:
            baum = ast.parse(fh.read().decode("utf-8"))
        knoten = next(k for k in ast.walk(baum)
                      if isinstance(k, ast.FunctionDef)
                      and k.name == "_mode_ampr_manager")
        cls.text = ast.unparse(knoten)

    def test_es_wird_daneben_gebaut(self):
        self.assertIn("final_out + '.neu'", self.text)

    def test_und_erst_danach_uebernommen(self):
        self.assertIn("os.replace(bau_ziel, final_out)", self.text)

    def test_beide_zweige_sind_umgestellt(self):
        """.ffpfsc/.ffpfs UND .exfat - einer allein reicht nicht."""
        self.assertEqual(2, self.text.count("os.replace(bau_ziel, final_out)"))

    def test_kein_vorab_loeschen_mehr(self):
        self.assertNotIn("os.remove(final_out)", self.text,
                         "Der Container wird wieder vor dem Bau entfernt.")

    def test_ein_halber_bau_bleibt_nicht_liegen(self):
        # Sonst saehe er beim naechsten Lauf wie ein Ergebnis aus.
        self.assertIn("os.remove(bau_ziel)", self.text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
