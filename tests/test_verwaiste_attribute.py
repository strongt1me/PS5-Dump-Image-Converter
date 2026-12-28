# -*- coding: utf-8 -*-
"""Sucht ``getattr(self, "name", vorgabe)`` fuer Attribute, die es nicht gibt.

Diese Schreibweise wirft nicht. Fehlt das Attribut, liefert sie stumm die
Vorgabe - und der Zweig dahinter laeuft nie. Das Projekt hatte den Fehler
schon zweimal:

* ``getattr(self, "_settings", {})`` las ins Leere; das Attribut gab es nie.
* ``getattr(self, "_engine_done_event", None)`` in ``_kill_task``: Der
  dokumentierte Schritt 3 ("file_monitor-Thread stoppen") tat deshalb
  nichts. Das Ereignis entstand als lokale Variable und hiess auf ``self``
  anders. Der Messfaden pollte nach einem Abbruch alle 150 ms weiter, bis
  mkpfs von sich aus fertig war - bei grossen Abbildern minutenlang.
  Gefunden am 23.08.2026.

Beide Male half kein Test, weil nichts abstuerzt. Diese Pruefung sucht die
Faelle strukturell.
"""
from __future__ import annotations

import ast
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

HAUPTDATEI = Path(__file__).resolve().parent.parent / "PS5ImageConverter_Pro_FINAL_revised.py"


def _gelesen_und_gesetzt(quelle: str) -> tuple[dict[str, list[int]], set[str]]:
    """Sammelt gelesene ``getattr``-Namen und alle je gesetzten Attribute."""
    baum = ast.parse(quelle)
    gelesen: dict[str, list[int]] = {}
    gesetzt: set[str] = set()

    for knoten in ast.walk(baum):
        if (isinstance(knoten, ast.Call) and isinstance(knoten.func, ast.Name)
                and knoten.func.id == "getattr" and len(knoten.args) == 3
                and isinstance(knoten.args[0], ast.Name)
                and knoten.args[0].id == "self"
                and isinstance(knoten.args[1], ast.Constant)
                and isinstance(knoten.args[1].value, str)):
            gelesen.setdefault(knoten.args[1].value, []).append(knoten.lineno)

        # x.name = ... - der Traeger ist egal. Attribute werden auch von
        # aussen gesetzt (app._cli_param_online = ...), nicht nur ueber self.
        if isinstance(knoten, (ast.Assign, ast.AnnAssign, ast.AugAssign)):
            ziele = (knoten.targets if isinstance(knoten, ast.Assign)
                     else [knoten.target])
            for ziel in ziele:
                if isinstance(ziel, ast.Attribute):
                    gesetzt.add(ziel.attr)
                elif isinstance(ziel, ast.Name):
                    gesetzt.add(ziel.id)      # Klassenvariable

        # setattr(self, name, ...) - der Name kann eine Variable sein.
        if (isinstance(knoten, ast.Call) and isinstance(knoten.func, ast.Name)
                and knoten.func.id == "setattr" and len(knoten.args) >= 2):
            if isinstance(knoten.args[1], ast.Constant):
                gesetzt.add(knoten.args[1].value)

    return gelesen, gesetzt


def _aufrufe_ins_leere(baum: ast.AST, traeger: "tuple[str, ...]", vorhanden: "set[str]") -> "dict[str, int]":
    """``traeger.name(...)`` mit einem ``name``, den es nicht gibt - ohne die Koerper eingebetteter Klassen (dort ist ``self`` ein anderes)."""
    treffer: "dict[str, int]" = {}
    offen = list(ast.iter_child_nodes(baum))
    while offen:
        knoten = offen.pop()
        if isinstance(knoten, ast.ClassDef):
            continue
        if (isinstance(knoten, ast.Call) and isinstance(knoten.func, ast.Attribute)
                and ast.unparse(knoten.func.value) in traeger and knoten.func.attr not in vorhanden):
            treffer.setdefault(knoten.func.attr, knoten.lineno)
        offen.extend(ast.iter_child_nodes(knoten))
    return treffer


class AufrufeInsLeereTests(unittest.TestCase):
    """``self.methode(...)``, die es in der Klasse nicht gibt, wirft erst beim Aufruf - und ein breites ``except`` verschluckt auch das.

    So wirkte eine Korrektur der Gesamtpruefung vom 28.12.2026 nie: ``self._meta_mischen`` gibt es nur im Metadatenleser."""

    @classmethod
    def setUpClass(cls) -> None:
        import PS5ImageConverter_Pro_FINAL_revised as haupt
        cls.vorhanden = set(dir(haupt.PS5ConverterGUI)) | {"root"}
        cls.baum = ast.parse(HAUPTDATEI.read_text(encoding="utf-8"))
        cls.klasse = next(k for k in cls.baum.body if isinstance(k, ast.ClassDef) and k.name == "PS5ConverterGUI")
        cls.gesetzt = _gelesen_und_gesetzt(HAUPTDATEI.read_text(encoding="utf-8"))[1]

    def test_im_hauptfenster(self) -> None:
        self.assertEqual({}, _aufrufe_ins_leere(self.klasse, ("self",), self.vorhanden | self.gesetzt))

    def test_aus_den_anderen_fenstern(self) -> None:
        for datei in sorted((HAUPTDATEI.parent / "ps5_validator" / "ui").glob("*.py")):
            baum = ast.parse(datei.read_text(encoding="utf-8"))
            dort = _gelesen_und_gesetzt(datei.read_text(encoding="utf-8"))[1]
            offen = {}
            for klasse in [k for k in ast.walk(baum) if isinstance(k, ast.ClassDef)]:
                offen.update(_aufrufe_ins_leere(klasse, ("self.g", "self.gui", "self.app"), self.vorhanden | self.gesetzt | dort))
            with self.subTest(datei=datei.name):
                self.assertEqual({}, offen)

    def test_der_scan_findet_einen_solchen_aufruf(self) -> None:
        baum = ast.parse("class A:\n    def a(self):\n        self.b()\n        self.a()\n    class B:\n        def c(self):\n            self.d()\n")
        self.assertEqual({"b": 3}, _aufrufe_ins_leere(baum.body[0], ("self",), {"a"}))


class VerwaisteAttributeTests(unittest.TestCase):
    """Kein ``getattr`` darf auf ein Attribut zeigen, das nie entsteht."""

    #: Diese Namen werden ueber eine Schleife mit ``setattr`` gesetzt, deren
    #: Namensliste erst zur Laufzeit feststeht - der Scan sieht sie nicht.
    #: Am 23.08.2026 einzeln von Hand nachgeprueft.
    UEBER_SCHLEIFE_GESETZT = {
        "verify_title",         # Zeile 4958, Schleife ueber Kartentitel
        "worker_title",         # Zeile 4957, dieselbe Schleife
    }

    #: Diese sind Methoden. ``getattr(self, "name", None)`` fragt dort nach
    #: einer Faehigkeit, nicht nach einem Wert - das ist Absicht.
    METHODEN = {"_load_setting"}

    #: Diese Merker setzt ein anderes Modul von aussen auf das Hauptfenster (``g.name = ...``). Der Test haelt
    #: nach, dass sie dort wirklich noch gesetzt werden - sonst waere die Ausnahme selbst verwaist.
    IN_ANDEREM_MODUL_GESETZT = {
        "_haken_behalten": "ps5_validator/ui/ps5_pkg_fenster.py",     # _uebergeben, Haken beim Umschalten behalten
        "_seite7_uebergibt": "ps5_validator/ui/ps5_pkg_fenster.py",   # _uebergeben, Start aus Seite 7 zulassen
    }

    @classmethod
    def setUpClass(cls) -> None:
        cls.quelle = HAUPTDATEI.read_text(encoding="utf-8")
        cls.gelesen, cls.gesetzt = _gelesen_und_gesetzt(cls.quelle)

    def test_es_gibt_ueberhaupt_solche_zugriffe(self) -> None:
        """Sonst prueft der Test unbemerkt nichts mehr."""
        self.assertGreater(len(self.gelesen), 50,
                           "So wenige Zugriffe? Vermutlich greift der Scan "
                           "nicht mehr.")

    def test_kein_zugriff_laeuft_ins_leere(self) -> None:
        verwaist = {}
        for name, zeilen in self.gelesen.items():
            if name in self.gesetzt:
                continue
            if name in self.UEBER_SCHLEIFE_GESETZT or name in self.METHODEN:
                continue
            if name in self.IN_ANDEREM_MODUL_GESETZT:
                modul = HAUPTDATEI.parent / self.IN_ANDEREM_MODUL_GESETZT[name]
                _l, dort_gesetzt = _gelesen_und_gesetzt(modul.read_text(encoding="utf-8"))
                self.assertIn(name, dort_gesetzt,
                              "%s wird in %s nicht mehr gesetzt - Ausnahme pruefen" % (name, modul.name))
                continue
            if ("def %s(" % name) in self.quelle:
                continue      # doch eine Methode
            verwaist[name] = zeilen

        self.assertEqual(
            verwaist, {},
            "Diese Attribute werden gelesen, aber nie gesetzt - der Zweig "
            "dahinter laeuft nie:\n" + "\n".join(
                "   %s (Zeilen %s)" % (n, z) for n, z in sorted(verwaist.items())))

    def _methode(self, name: str) -> ast.FunctionDef:
        klasse = next(k for k in ast.walk(ast.parse(self.quelle))
                      if isinstance(k, ast.ClassDef)
                      and k.name == "PS5ConverterGUI")
        return next(m for m in klasse.body
                    if isinstance(m, ast.FunctionDef) and m.name == name)

    def test_der_abbruch_erreicht_den_messfaden(self) -> None:
        """Der konkrete Fall von damals, festgehalten - ueber den Baum.

        ``_kill_task`` nennt in seiner Ablaufbeschreibung Schritt 3
        ausdruecklich. Damit der nicht wieder still ins Leere greift, muss
        das Ereignis dort entstehen, wo mkpfs laeuft, auf ``self`` liegen und
        vom Messfaden abgefragt werden.

        Es darf aber NICHT das Fertig-Ereignis der Engine sein. Bis v1.9.24
        war es dasselbe: Der Abbruch meldete "Engine fertig", obwohl mkpfs im
        Prozess weiterlief. Die Warteschleife endete ohne abort_requested,
        der Abbruchzweig lief nie, und ein Neustart geriet an den noch
        schreibenden alten Lauf.
        """
        methode = self._methode("_execute_mkpfs_einmal")

        veroeffentlicht = [
            k.value.id for k in ast.walk(methode)
            if isinstance(k, ast.Assign) and isinstance(k.value, ast.Name)
            and any(isinstance(z, ast.Attribute) and z.attr == "_engine_done_event"
                    and isinstance(z.value, ast.Name) and z.value.id == "self"
                    for z in k.targets)]
        self.assertEqual(
            len(veroeffentlicht), 1,
            "_execute_mkpfs veroeffentlicht das Abbruch-Ereignis nicht mehr "
            "(genau eine Zuweisung self._engine_done_event = <Ereignis>) - "
            "der Abbruch kann den Messfaden dann nicht stoppen.")
        griff = veroeffentlicht[0]

        gewartet = [
            k.test.operand.func.value.id for k in ast.walk(methode)
            if isinstance(k, ast.While) and isinstance(k.test, ast.UnaryOp)
            and isinstance(k.test.op, ast.Not)
            and isinstance(k.test.operand, ast.Call)
            and isinstance(k.test.operand.func, ast.Attribute)
            and k.test.operand.func.attr == "wait"
            and isinstance(k.test.operand.func.value, ast.Name)]
        self.assertTrue(
            gewartet,
            "Die Warteschleife 'while not <fertig>.wait(...)' fehlt - der "
            "Test misst sonst nichts.")
        self.assertNotIn(
            griff, gewartet,
            "Das veroeffentlichte Abbruch-Ereignis ist dasselbe, auf das die "
            "Warteschleife als 'Engine fertig' wartet. Ein Abbruch beendet "
            "dann die Schleife ohne abort_requested, obwohl mkpfs weiterlaeuft.")

        abgefragt = any(
            isinstance(k, ast.Call) and isinstance(k.func, ast.Attribute)
            and k.func.attr in ("is_set", "wait")
            and isinstance(k.func.value, ast.Name) and k.func.value.id == griff
            for innen in ast.walk(methode)
            if isinstance(innen, ast.FunctionDef) and innen is not methode
            for k in ast.walk(innen))
        self.assertTrue(
            abgefragt,
            "Kein innerer Faden fragt das Abbruch-Ereignis '%s' ab - der "
            "Messfaden laeuft nach einem Abbruch weiter." % griff)

        for name in ("_kill_task", "on_closing", "_shutdown_cleanup_and_execute"):
            with self.subTest(abbruchweg=name):
                liest = any(
                    isinstance(k, ast.Call) and isinstance(k.func, ast.Name)
                    and k.func.id == "getattr" and len(k.args) >= 2
                    and isinstance(k.args[1], ast.Constant)
                    and k.args[1].value == "_engine_done_event"
                    for k in ast.walk(self._methode(name)))
                self.assertTrue(
                    liest, "%s liest das Abbruch-Ereignis nicht mehr." % name)


if __name__ == "__main__":
    unittest.main(verbosity=2)
