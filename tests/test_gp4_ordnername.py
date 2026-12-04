# -*- coding: utf-8 -*-
"""Gesamtpruefung 03.12.2026 (gp4), D-1 und D-7: Laufwerkswurzel als Quelle.

``os.path.basename(os.path.normpath("W:\\\\"))`` ist ``""``. Bei "Dump-Ordner mit Einbau" wurde daraus ``join(ziel, "")`` - der Zielordner
selbst; die Rueckfrage "ueberschreiben?" betraf ihn, mit Ja (in der Kommandozeile mit ``--yes`` still) wurde er samt fremder Spiele
geleert. Bei Ordner -> Abbild hiess das Ergebnis ``.ffpfsc``. Jetzt liefert :func:`pfadvergleich.ordnername` immer einen Namen.
"""
from __future__ import annotations

import os
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

PROJEKT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJEKT))
sys.path.insert(0, str(PROJEKT / "tests"))

import pruefumgebung                                        # noqa: E402,F401
from ps5_validator.utils import i18n, pfadvergleich         # noqa: E402
import PS5ImageConverter_Pro_FINAL_revised as APP          # noqa: E402

HAUPTDATEI = PROJEKT / "PS5ImageConverter_Pro_FINAL_revised.py"


class OrdnernameTests(unittest.TestCase):
    def test_gewoehnliche_ordner_behalten_ihren_namen(self) -> None:
        self.assertEqual("Spiel", pfadvergleich.ordnername(os.path.join("D:" + os.sep, "PS5", "Spiel")))
        self.assertEqual("Spiel", pfadvergleich.ordnername(os.path.join("D:" + os.sep, "PS5", "Spiel") + os.sep))
        self.assertEqual("Spiel", pfadvergleich.ordnername(os.path.join("D:" + os.sep, "PS5", "x", "..", "Spiel")))

    def test_eine_wurzel_hat_nie_einen_leeren_namen(self) -> None:
        wurzel = os.path.abspath(os.sep)
        name = pfadvergleich.ordnername(wurzel)
        self.assertTrue(name, repr(wurzel))
        self.assertNotIn(os.sep, name)
        self.assertNotIn(":", name)

    @unittest.skipUnless(os.name == "nt", "Laufwerksbuchstaben und UNC gibt es nur unter Windows")
    def test_laufwerke_und_freigaben_unter_windows(self) -> None:
        self.assertEqual("W", pfadvergleich.ordnername("W:\\"))
        self.assertEqual("W", pfadvergleich.ordnername("W:/"))
        self.assertEqual("W", pfadvergleich.ordnername("W:"))
        self.assertEqual("Freigabe", pfadvergleich.ordnername("\\\\NAS\\Freigabe"))
        self.assertEqual("Freigabe", pfadvergleich.ordnername("\\\\NAS\\Freigabe\\"))

    def test_relative_quellen_bekommen_ihren_echten_namen(self) -> None:
        """Pruefrunde 03.12.2026, K3-1: ``normpath(".")`` ist ``"."`` - ``join(ziel, ".")`` ist wieder der Zielordner selbst."""
        for relativ in (".", "..", "x" + os.sep + ".."):
            name = pfadvergleich.ordnername(relativ)
            self.assertNotIn(name, ("", ".", ".."), relativ)
            self.assertEqual(os.path.basename(os.path.abspath(relativ)) or name, name, relativ)

    def test_der_alte_ausdruck_war_leer(self) -> None:
        """Die Gegenprobe: Genau das lieferte ``os.path.basename(os.path.normpath(...))``."""
        self.assertEqual("", os.path.basename(os.path.normpath(os.path.abspath(os.sep))))


class _Gui:
    @staticmethod
    def bauen() -> "APP.PS5ConverterGUI":
        gui = APP.PS5ConverterGUI.__new__(APP.PS5ConverterGUI)
        gui.protokoll = []
        gui._t = lambda schluessel, **w: schluessel + repr(sorted(w.items()))
        gui._append_to_log = gui.protokoll.append
        gui.is_running = True
        gui.meldungen = []
        gui._hauptfaden_planen = lambda f, *a, **k: gui.meldungen.append(a)

        def _ja(*a, **k):
            raise AssertionError("Die Rueckfrage 'ueberschreiben?' darf hier nie kommen.")
        gui._ask_yesno_threadsafe = _ja
        return gui


class EinbauMitWurzelAlsQuelleTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.mkdtemp(prefix="gp4_wurzel_")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.ziel = os.path.join(self.tmp, "ziel")
        os.makedirs(os.path.join(self.ziel, "anderes_spiel"))
        Path(self.ziel, "anderes_spiel", "wichtig.bin").write_bytes(b"x" * 100)

    def test_die_sicherung_bekommt_einen_eigenen_namen(self) -> None:
        gui = _Gui.bauen()
        gewaehlt: list[str] = []
        gui._quellgroesse_ermitteln = lambda q: 0
        gui._ordner_einbau_wahl = lambda quelle, sicherung: (gewaehlt.append(sicherung), "")[1]
        wurzel = os.path.abspath(os.sep)
        self.assertFalse(gui._mode_ordner_einbau(wurzel, self.ziel))
        self.assertEqual(1, len(gewaehlt))
        self.assertNotEqual(os.path.normcase(os.path.normpath(self.ziel)), os.path.normcase(os.path.normpath(gewaehlt[0])))
        self.assertEqual(os.path.normcase(os.path.normpath(self.ziel)), os.path.normcase(os.path.dirname(os.path.normpath(gewaehlt[0]))))

    def test_eine_sicherung_ohne_namen_wird_nie_geleert(self) -> None:
        """Auch ein kuenftiger Aufrufer, der ``join(ziel, "")`` bildet, loescht den Zielordner nicht."""
        gui = _Gui.bauen()
        sicherung = os.path.join(self.ziel, "")
        self.assertEqual("", gui._ordner_einbau_sicherung(os.path.join(self.tmp, "quelle"), sicherung))
        self.assertTrue(any("ordner_einbau.sicherung_ohne_namen" in z for z in gui.protokoll), gui.protokoll)
        self.assertTrue(os.path.isfile(os.path.join(self.ziel, "anderes_spiel", "wichtig.bin")), "Der Zielordner ist unberuehrt.")

    def test_eine_sicherung_mit_punkt_als_name_wird_nie_geleert(self) -> None:
        """``join(ziel, ".")`` und ``join(ziel, "..")`` sind das Ziel bzw. dessen Elternordner - dieselbe Wache wie fuer den leeren Namen."""
        for punkt in (".", ".."):
            gui = _Gui.bauen()
            self.assertEqual("", gui._ordner_einbau_sicherung(os.path.join(self.tmp, "quelle"), os.path.join(self.ziel, punkt)), punkt)
            self.assertTrue(any("ordner_einbau.sicherung_ohne_namen" in z for z in gui.protokoll), (punkt, gui.protokoll))
            self.assertTrue(os.path.isfile(os.path.join(self.ziel, "anderes_spiel", "wichtig.bin")), punkt)

    def test_eine_relative_quelle_leert_das_ziel_nicht(self) -> None:
        """Ende zu Ende: ``--source .`` (Arbeitsverzeichnis = Dump-Ordner) mit vorhandenem Ziel - die Sicherung liegt in einem Unterordner
        mit dem Namen des Arbeitsverzeichnisses, die Rueckfrage 'ueberschreiben?' kommt nicht (``_ja`` wirft sonst)."""
        arbeit = os.path.join(self.tmp, "dump_ordner")
        os.makedirs(arbeit)
        gui = _Gui.bauen()
        gewaehlt: list[str] = []
        gui._quellgroesse_ermitteln = lambda q: 0
        gui._ordner_einbau_wahl = lambda quelle, sicherung: (gewaehlt.append(sicherung), "")[1]
        alt = os.getcwd()
        self.addCleanup(os.chdir, alt)
        os.chdir(arbeit)
        self.assertFalse(gui._mode_ordner_einbau(".", self.ziel))
        self.assertEqual([os.path.join(self.ziel, "dump_ordner")], [os.path.normpath(s) for s in gewaehlt])
        self.assertTrue(os.path.isfile(os.path.join(self.ziel, "anderes_spiel", "wichtig.bin")))

    def test_der_text_gibt_es_in_allen_sprachen(self) -> None:
        for sprache in ("de", "en", "es", "it", "fr"):
            self.assertIn("{ziel}", i18n.STRINGS["ordner_einbau.sicherung_ohne_namen"][sprache], sprache)


class QuelltextTests(unittest.TestCase):
    def test_die_namen_aus_ordnerquellen_kommen_nicht_mehr_aus_basename_normpath(self) -> None:
        """Wo aus dem Namen eines Quellordners ein Ergebnis- oder Sicherungsname wird, steht ``pfadvergleich.ordnername``."""
        quelle = HAUPTDATEI.read_text(encoding="utf-8")
        rest = [z.strip() for z in quelle.splitlines()
                if "os.path.basename(os.path.normpath(" in z and re.search(r"\b(base_name|folder_name|sicherung|ordner_ziel|stamm|standard|source_name|kopie)\b\s*=", z)]
        self.assertEqual([], rest)
        self.assertGreaterEqual(quelle.count("pfadvergleich.ordnername("), 11)


if __name__ == "__main__":
    unittest.main()
