# -*- coding: utf-8 -*-
"""Arbeitsfaeden lesen keine Tk-Variablen (Gesamtpruefung 28.11.2026, Faden-Befunde F2a/F2b).

Tk ist nicht fadenfest: Eine Variable aus einem Arbeitsfaden zu lesen, geht meistens gut und haengt manchmal - dann steht das
Programm, ohne dass ein Protokoll etwas sagt. Gefunden wurden zwei Stellen:

* ``_quick_meta_from_path`` las ohne ``candidate_roots`` das Feld der Aufgabe (``current_mode``) - aufgerufen aus dem Faden der
  Sammelkonvertierung (``_batch_spiel_angaben``).
* ``_patch_abruf_ausloesen`` startete ``_fetch_patches_async`` in einem Faden, der dort das Feld QUELLE las.
"""
from __future__ import annotations

import sys
import threading
import unittest
from pathlib import Path
from unittest import mock

PROJEKT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJEKT))

import pruefumgebung                                        # noqa: E402
pruefumgebung.umlenken("faden_tk_zugriffe")

import PS5ImageConverter_Pro_FINAL_revised as APP           # noqa: E402


class _VerboteneVariable:
    def get(self):
        raise AssertionError("Tk-Variable aus einem Arbeitsfaden gelesen")


def _im_faden(funktion, *args, **kwargs):
    ergebnis: dict = {}

    def lauf() -> None:
        try:
            ergebnis["wert"] = funktion(*args, **kwargs)
        except BaseException as exc:  # noqa: BLE001
            ergebnis["fehler"] = exc

    faden = threading.Thread(target=lauf)
    faden.start()
    faden.join(20)
    if "fehler" in ergebnis:
        raise ergebnis["fehler"]
    return ergebnis.get("wert")


class QuickMetaTests(unittest.TestCase):
    def test_ohne_kandidaten_liest_der_faden_das_aufgabenfeld_nicht(self) -> None:
        gui = APP.PS5ConverterGUI.__new__(APP.PS5ConverterGUI)
        gui.current_mode = _VerboteneVariable()
        gui._read_game_meta = lambda *a, **k: {}
        meta = _im_faden(gui._quick_meta_from_path, str(PROJEKT / "gibt_es_nicht.ffpfsc"))
        self.assertIsInstance(meta, dict)

    def test_die_sammelkonvertierung_gibt_ihre_kandidaten_mit(self) -> None:
        gui = APP.PS5ConverterGUI.__new__(APP.PS5ConverterGUI)
        gui.current_mode = _VerboteneVariable()
        gesehen: dict = {}

        def quick(quelle, candidate_roots=None):  # noqa: ANN001, ANN202
            gesehen["kandidaten"] = candidate_roots
            return {"title": "X"}

        gui._quick_meta_from_path = quick
        gui._preview_candidate_dirs = lambda src, mode, **_k: ["K:" + mode]
        gui._bibliothek_bildspeicher = lambda: mock.Mock(lesen=lambda _q: "")
        _im_faden(gui._batch_spiel_angaben, str(PROJEKT / "gibt_es_nicht.ffpfsc"))
        self.assertEqual(["K:batch_convert"], gesehen.get("kandidaten"),
                         "ohne Kandidaten liest _quick_meta_from_path das Aufgabenfeld")


class PatchAbrufTests(unittest.TestCase):
    def test_der_abruf_liest_die_quelle_im_hauptfaden(self) -> None:
        gui = APP.PS5ConverterGUI.__new__(APP.PS5ConverterGUI)
        gui._cached_title_id = "PPSA01234"
        gui._patch_abruf_knopf = None
        gui._patch_status_var = mock.Mock()
        gelesen: list = []

        class _Quelle:
            def get(self_inner):  # noqa: N805
                gelesen.append(threading.current_thread() is threading.main_thread())
                return r"D:\Spiele\X.ffpfsc"

        gui.source_path = _Quelle()
        aufgerufen = threading.Event()
        uebergeben: dict = {}

        def holen(tid, quelle=None):  # noqa: ANN001, ANN202
            uebergeben.update(tid=tid, quelle=quelle)
            aufgerufen.set()

        gui._fetch_patches_async = holen
        gui._hauptfaden_planen = lambda *a, **k: None
        gui._patch_abruf_ausloesen()
        self.assertTrue(aufgerufen.wait(5))
        self.assertEqual([True], gelesen, "das Feld QUELLE wurde im Faden gelesen")
        self.assertEqual({"tid": "PPSA01234", "quelle": r"D:\Spiele\X.ffpfsc"}, uebergeben)


if __name__ == "__main__":
    unittest.main()
