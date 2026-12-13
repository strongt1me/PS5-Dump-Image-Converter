# -*- coding: utf-8 -*-
"""Prueft die Umlenkung, die den Bestand des Anwenders schuetzt.

``pruefumgebung.umlenken()`` setzt ``PS5CONV_KONFIGORDNER``, und
``plattform.konfigurationsordner()`` gibt dieser Variablen den Vorrang.
Ohne die Kette schreibt jeder Pruefstand in
``%APPDATA%\\PS5ImageConverterPro`` - am 03.09.2026 hier nachgemessen:
Ein Gesamtlauf legte dort einen Diagnosebericht ab und rollte dabei den
aeltesten der zehn weg.

Zwei Sachen werden bewacht, nicht eine:

* dass die Umlenkung **wirkt**, und
* dass ``leeren`` weiterhin auf ``False`` steht. Das ist kein
  Schoenheitsfehler: Mit ``True`` als Vorgabe hat drueben am 29.08.2026
  ein blosser Import die Ablage eines vorangegangenen Laufs geloescht -
  und damit das Beweisstueck, das eine Untersuchung gerade brauchte.

Jede Pruefung stellt die Umgebung hinterher wieder her. Eine
liegengebliebene Variable wuerde sonst alle spaeter geladenen Pruefungen
mit umlenken, und dann bewacht diese Datei nicht mehr, sondern stoert.
"""
from __future__ import annotations

import inspect
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path

PROJEKT = Path(__file__).resolve().parent.parent
if str(PROJEKT) not in sys.path:
    sys.path.insert(0, str(PROJEKT))

import pruefumgebung  # noqa: E402
from ps5_validator.utils import plattform  # noqa: E402


class _MitSauberterUmgebung(unittest.TestCase):
    """Merkt sich die Variable und legt sie hinterher zurueck."""

    def setUp(self) -> None:
        self._gemerkt = os.environ.get(pruefumgebung.UMGEBUNGSNAME)

    def tearDown(self) -> None:
        if self._gemerkt is None:
            os.environ.pop(pruefumgebung.UMGEBUNGSNAME, None)
        else:
            os.environ[pruefumgebung.UMGEBUNGSNAME] = self._gemerkt


class UmlenkungTests(_MitSauberterUmgebung):
    def test_die_umlenkung_kommt_beim_programm_an(self) -> None:
        ordner = pruefumgebung.umlenken("pruefung_der_pruefung")
        self.assertEqual(plattform.konfigurationsordner(), ordner)
        self.assertTrue(os.path.isdir(ordner), "Der Ordner wurde nicht angelegt.")

    def test_ohne_umlenkung_gilt_wieder_der_bestand(self) -> None:
        """Gegenprobe - sonst sagt die Pruefung oben nichts aus."""
        echt = pruefumgebung.bestandsordner()
        pruefumgebung.umlenken("pruefung_der_pruefung")
        os.environ.pop(pruefumgebung.UMGEBUNGSNAME, None)
        self.assertEqual(plattform.konfigurationsordner(), echt)

    def test_zwei_namen_zwei_ordner(self) -> None:
        eins = pruefumgebung.umlenken("eins")
        zwei = pruefumgebung.umlenken("zwei")
        self.assertNotEqual(eins, zwei)

    def test_der_ordner_liegt_im_temp(self) -> None:
        """Nirgends sonst - schon gar nicht neben dem Bestand."""
        ordner = pruefumgebung.umlenken("wo_denn")
        self.assertTrue(
            ordner.startswith(tempfile.gettempdir()),
            "Die Ablage liegt ausserhalb des Temp-Ordners: %s" % ordner)


class BestandsordnerTests(_MitSauberterUmgebung):
    """``bestandsordner()`` muss an der Umlenkung vorbeisehen."""

    def test_er_meldet_den_echten_ordner(self) -> None:
        os.environ[pruefumgebung.UMGEBUNGSNAME] = os.path.join("Z:", "erfunden")
        self.assertNotEqual(pruefumgebung.bestandsordner(),
                            os.path.join("Z:", "erfunden"))

    def test_er_laesst_die_variable_stehen(self) -> None:
        """Er nimmt sie zum Nachsehen heraus - und legt sie zurueck."""
        os.environ[pruefumgebung.UMGEBUNGSNAME] = os.path.join("Z:", "erfunden")
        pruefumgebung.bestandsordner()
        self.assertEqual(os.environ.get(pruefumgebung.UMGEBUNGSNAME),
                         os.path.join("Z:", "erfunden"))


class LeerenTests(_MitSauberterUmgebung):
    """Die Vorgabe ``leeren=False`` ist eine Lehre, keine Bequemlichkeit."""

    def test_die_vorgabe_raeumt_nicht_weg(self) -> None:
        ordner = pruefumgebung.umlenken("beweisstueck")
        spur = os.path.join(ordner, "beweis.txt")
        with open(spur, "w", encoding="utf-8") as datei:
            datei.write("Ergebnis eines frueheren Laufs")
        pruefumgebung.umlenken("beweisstueck")
        self.assertTrue(os.path.isfile(spur),
                        "Ein blosser Aufruf hat die Ablage geleert.")

    def test_die_unterschrift_sagt_es_auch(self) -> None:
        """Damit niemand die Vorgabe im Vorbeigehen umdreht."""
        vorgabe = inspect.signature(pruefumgebung.umlenken).parameters["leeren"].default
        self.assertIs(vorgabe, False)

    def test_ausdruecklich_geleert_wird_geleert(self) -> None:
        ordner = pruefumgebung.umlenken("wegraeumen")
        spur = os.path.join(ordner, "beweis.txt")
        with open(spur, "w", encoding="utf-8") as datei:
            datei.write("weg damit")
        pruefumgebung.umlenken("wegraeumen", leeren=True)
        self.assertFalse(os.path.isfile(spur))


class UnberuehrtTests(_MitSauberterUmgebung):
    """``unberuehrt()`` ist das Nachsehen, ob ein Lauf brav war."""

    def test_eine_unveraenderte_datei_gilt_als_unberuehrt(self) -> None:
        datei = os.path.join(pruefumgebung.bestandsordner(), "paths.json")
        if not os.path.isfile(datei):
            self.skipTest("Auf dieser Anlage gibt es keine Einstellungsdatei.")
        ok, satz = pruefumgebung.unberuehrt(time.time())
        self.assertTrue(ok, satz)

    def test_eine_juengere_datei_faellt_auf(self) -> None:
        """Gegenprobe ueber einen umgelenkten Bestand.

        Gemessen wird an einer echten Datei, nicht an einer Nachbildung:
        ``unberuehrt`` liest ``getmtime``, und das lasst sich nur an
        einer wirklich geschriebenen Datei pruefen.
        """
        ordner = pruefumgebung.umlenken("unberuehrt_gegenprobe", leeren=True)
        vorher = time.time() - 60
        with open(os.path.join(ordner, "paths.json"), "w", encoding="utf-8") as datei:
            datei.write("{}")
        # bestandsordner() sieht an der Umlenkung vorbei - fuer diese eine
        # Pruefung muss es sie aber sehen. Deshalb wird es auf den Ordner
        # gestellt. Bis zum 17.09.2026 rief dieser Test unberuehrt() gar nicht
        # auf: Er pruefte nur, dass eine eben geschriebene Datei juenger ist
        # als vor einer Minute - der Alarmzweig blieb ungeprueft.
        from unittest import mock
        with mock.patch.object(pruefumgebung, "bestandsordner", lambda: ordner):
            ok, satz = pruefumgebung.unberuehrt(vorher)
            self.assertFalse(ok, "Eine juengere Einstellungsdatei faellt nicht auf.")
            self.assertIn("veraendert", satz)
            # Gegenrichtung: Merken nach dem Schreiben -> unberuehrt.
            ok, satz = pruefumgebung.unberuehrt(time.time() + 1)
            self.assertTrue(ok, satz)


class UmlenkungHaeltImGesamtlaufTests(unittest.TestCase):
    """Wer den Ordner beim Import merkt, muss ihn vor dem Lauf erneuern.

    ``umlenken()`` setzt eine **Umgebungsvariable des Prozesses**. In einem
    Gesamtlauf importiert pytest zuerst alle Pruefstaende und laesst danach
    laufen; von den zwei Dutzend Dateien, die beim Import umlenken, gewinnt
    also die zuletzt importierte. Ein Pruefstand, der sich den Ordner beim
    Import in eine Modulvariable schreibt, liest danach an einer Stelle,
    an die das Programm gar nicht mehr schreibt.

    Das ist keine Theorie: Am 08.09.2026 fielen sieben Pruefungen in
    ``test_schreibwege.py`` mit "paths.json nicht gefunden" aus - einzeln
    aufgerufen liefen alle durch. Ein solcher Scheinbefund ist schlimmer
    als gar keine Pruefung, weil er einen echten Befund verdeckt.
    """

    def test_wer_den_ordner_merkt_hat_ein_setupmodule(self) -> None:
        import ast

        projekt = Path(__file__).resolve().parent.parent
        betroffen = []
        for datei in sorted((projekt / "tests").glob("test_*.py")):
            baum = ast.parse(datei.read_text(encoding="utf-8"))
            merkt = any(
                isinstance(k, ast.Assign)
                and isinstance(k.value, ast.Call)
                and isinstance(k.value.func, ast.Attribute)
                and k.value.func.attr == "umlenken"
                for k in baum.body
            )
            if merkt:
                betroffen.append((datei.name, baum))

        # Anker: Faende die Suche gar nichts mehr, waere die Pruefung
        # klaglos gruen und trotzdem wertlos.
        self.assertTrue(betroffen,
                        "Kein Pruefstand merkt sich den Ordner beim Import "
                        "- dann greift diese Wache ins Leere.")

        for name, baum in betroffen:
            with self.subTest(pruefstand=name):
                aufbauten = [k for k in baum.body
                             if isinstance(k, ast.FunctionDef)
                             and k.name == "setUpModule"]
                self.assertTrue(
                    aufbauten,
                    "%s merkt sich den Ordner beim Import, hat aber kein "
                    "setUpModule(), das die Umlenkung vor dem Lauf wieder "
                    "geltend macht." % name)
                quelle = ast.unparse(aufbauten[0])
                self.assertIn(
                    "PS5CONV_KONFIGORDNER", quelle,
                    "%s: setUpModule() setzt die Umlenkung nicht neu."
                    % name)


@unittest.skipUnless(os.name == "nt", "Fehlermodus gibt es nur unter Windows")
class KeineUnsichtbarenFehlerfensterTests(unittest.TestCase):
    """12.12.2026: Ein Test startete eine Datei, die kein Programm ist; Windows fragte mit Fehlermodus 0 in einem
    Meldungsfenster nach, das im unsichtbaren, erhoehten Volllauf niemand sah - neun Stunden Stillstand."""

    #: SEM_FAILCRITICALERRORS | SEM_NOGPFAULTERRORBOX - wie ``conftest.WINDOWS_FEHLERMODUS`` (hier nicht importiert: conftest
    #: ist ein Plugin von pytest, ein zweiter Import liefe seinen Kopf ein weiteres Mal ab).
    FEHLERMODUS = 0x0001 | 0x0002

    def test_fehlermodus_im_testprozess(self) -> None:
        import ctypes

        if "pytest" not in sys.modules:
            self.skipTest("den Fehlermodus setzt conftest.py - nur unter pytest geladen")
        modus = ctypes.windll.kernel32.GetErrorMode()
        self.assertEqual(self.FEHLERMODUS, modus & self.FEHLERMODUS)

    def test_kaputtes_werkzeug_kehrt_sofort_zurueck(self) -> None:
        # In einem Kindprozess (er erbt den Fehlermodus): Fehlte der Schutz, haengt dieser Test nicht selbst, sondern
        # scheitert nach der Zeitgrenze - subprocess.run beendet den haengenden Kindprozess dabei.
        import subprocess

        with tempfile.TemporaryDirectory() as ordner:
            kaputt = os.path.join(ordner, "werkzeug.exe")
            Path(kaputt).write_bytes(b"kein programm")
            befehl = ("import subprocess, sys\n"
                      "try:\n"
                      "    subprocess.Popen([sys.argv[1]], stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,\n"
                      "                     stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)\n"
                      "except OSError as e:\n"
                      "    print('OSError', getattr(e, 'winerror', None))\n")
            beginn = time.monotonic()
            try:
                erg = subprocess.run([sys.executable, "-c", befehl, kaputt], capture_output=True, text=True, timeout=60,
                                     creationflags=subprocess.CREATE_NO_WINDOW)
            except subprocess.TimeoutExpired:
                self.fail("Start einer kaputten EXE haengt (unsichtbares Fehlerfenster) - Fehlermodus fehlt")
            self.assertIn("OSError", erg.stdout)
            self.assertLess(time.monotonic() - beginn, 30.0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
