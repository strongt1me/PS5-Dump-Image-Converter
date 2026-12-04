# -*- coding: utf-8 -*-
"""Waechter: Die Ablehnungen von "Direkt aendern" kommen in der Sprache der Oberflaeche (03.12.2026).

Vorher bauten die drei Editoren (``pfs_bearbeiten``, ``exfat_bearbeiten``, ``ufs2_bearbeiten``), das Undo-Journal und die
Formaterkennung (``abbild_direkt``) ihre Saetze deutsch in die Ausnahme - das Fenster "Abbild bearbeiten" zeigte sie auch in
englischer Oberflaeche so (offener Punkt der Gesamtpruefung 03.12.2026). Jetzt traegt jede Ablehnung eine Kennung (``MELDUNGEN`` des
Moduls, sonst ``abbild_journal.MELDUNGEN``) samt Werten, und ``abbild_bearbeiten_fenster.fehlertext`` uebersetzt sie. Geprueft:

* im Quelltext: keine Editor-Ausnahme mehr mit eigenem Text - jede entsteht ueber ``_fehler``/``direkt_fehler``;
* jede genannte Kennung gibt es, und die Namen der Werte sind genau die Platzhalter ihres Satzes;
* jeder Satz wird benutzt, und keine Kennung steht zugleich im Modul und bei den gemeinsamen;
* zu jedem Satz gibt es den Schluessel in allen fuenf Sprachen: Deutsch gleich dem Modul, gleiche Platzhalter, sonst uebersetzt;
* an echten Ablehnungen gemessen: ohne Uebersetzung deutsch (Protokoll, Tests), mit ihr in jeder Sprache;
* im Fenster (vier Pruefrunden): jede abgefangene Ausnahme erreicht eine Meldung nur ueber ``fehlertext(..., self._t_satz)``, und
  ``_t_satz`` uebersetzt ohne die Umschreibung von ``gui._t``; die Klassen (Platz, Huelle, Grundklasse) bleiben, wie sie waren;
* ``MeldewegeTests``: die vier Meldewege des Fensters (Oeffnen, Baum, Aendern, Anwenden) ohne Tk mit echten Ablehnungen in
  englischer Oberflaeche - englisch in der Meldung, nirgends deutsch (Text, Titel, ``detail=``, Statuszeile).
"""
from __future__ import annotations

import ast
import importlib
import os
import shutil
import string
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

PROJEKT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJEKT))

from ps5_validator.ui import abbild_bearbeiten_fenster as fz     # noqa: E402
from ps5_validator.utils import abbild_direkt                    # noqa: E402
from ps5_validator.utils import abbild_journal as aj             # noqa: E402
from ps5_validator.utils import exfat_bearbeiten as eb           # noqa: E402
from ps5_validator.utils import pfs_bearbeiten as pb             # noqa: E402
from ps5_validator.utils import ufs2_bearbeiten as ub            # noqa: E402
from ps5_validator.utils.i18n import STRINGS, SUPPORTED_LANGUAGES, translate  # noqa: E402

#: Modul -> (Name des Bauhelfers darin, eigene Saetze, Praefix)
MODULE = {
    "pfs_bearbeiten": ("_fehler", pb.MELDUNGEN, pb.PRAEFIX),
    "exfat_bearbeiten": ("_fehler", eb.MELDUNGEN, eb.PRAEFIX),
    "ufs2_bearbeiten": ("_fehler", ub.MELDUNGEN, ub.PRAEFIX),
    "abbild_journal": ("direkt_fehler", {}, aj.PRAEFIX),
    "abbild_direkt": ("direkt_fehler", {}, aj.PRAEFIX),
}


def _platzhalter(vorlage: str) -> "set[str]":
    return {feld for _t, feld, _s, _k in string.Formatter().parse(vorlage) if feld}


def _quelle(name: str) -> str:
    return (PROJEKT / "ps5_validator" / "utils" / (name + ".py")).read_text(encoding="utf-8")


def _fenster_quelle() -> str:
    return (PROJEKT / "ps5_validator" / "ui" / "abbild_bearbeiten_fenster.py").read_text(encoding="utf-8")


def _ist_meldung(aufruf: ast.Call) -> bool:
    """Ein Aufruf, dessen Text der Nutzer sieht: ``messagebox.*``, ``self.t``, ``self._status``."""
    f = aufruf.func
    if not (isinstance(f, ast.Attribute) and isinstance(f.value, ast.Name)):
        return False
    return f.value.id == "messagebox" or (f.value.id == "self" and f.attr in ("t", "_status"))


def _ausnahme_namen(funktion: ast.AST) -> "set[str]":
    """Die Namen abgefangener Ausnahmen in ``funktion`` (``except ... as exc``, ausser ``OSError`` - dessen Text kommt vom System)
    und die aus dem Ergebnis des Hintergrundfadens (``fehler = ergebnis["fehler"]``)."""
    namen: "set[str]" = set()
    for k in ast.walk(funktion):
        if isinstance(k, ast.ExceptHandler) and k.name and (k.type is None or ast.unparse(k.type) != "OSError"):
            namen.add(k.name)
        elif isinstance(k, ast.Assign) and isinstance(k.value, ast.Subscript) and ast.unparse(k.value.slice) == "'fehler'":
            namen.update(z.id for z in k.targets if isinstance(z, ast.Name))
    return namen


def _klassen(modul: object) -> "set[str]":
    """Die Namen aller Editor-Ausnahmen, die das Modul kennt (eigene und eingefuehrte)."""
    return {n for n, w in vars(modul).items() if isinstance(w, type) and issubclass(w, aj.DirektFehler)}


def _uebersetzer(sprache: str):
    return lambda schluessel, **werte: translate(sprache, schluessel, **werte)


def _satz(modul: str, kennung: str) -> "tuple[str, str]":
    """(deutscher Satz, i18n-Schluessel) - wie ``abbild_journal.fehler_bauen`` ihn waehlt."""
    _helfer, eigene, praefix = MODULE[modul]
    if kennung in eigene:
        return eigene[kennung], praefix + kennung
    return aj.MELDUNGEN[kennung], aj.PRAEFIX + kennung


class QuelltextTests(unittest.TestCase):
    """Jede Ablehnung geht ueber eine Kennung."""

    def _aufrufe(self, name: str) -> "list[ast.Call]":
        helfer = MODULE[name][0]
        return [k for k in ast.walk(ast.parse(_quelle(name)))
                if isinstance(k, ast.Call) and isinstance(k.func, ast.Name) and k.func.id == helfer]

    def test_keine_editor_ausnahme_mit_eigenem_text(self) -> None:
        for name in MODULE:
            modul = importlib.import_module("ps5_validator.utils." + name)
            klassen = _klassen(modul)
            self.assertIn("DirektFehler", klassen)
            with self.subTest(modul=name):
                baum = ast.parse(_quelle(name))
                direkt = ["%d: %s(...)" % (k.lineno, k.func.id) for k in ast.walk(baum)
                          if isinstance(k, ast.Call) and isinstance(k.func, ast.Name) and k.func.id in klassen]
                self.assertEqual([], direkt, "Editor-Ausnahme ohne Kennung - kommt in jeder Sprache deutsch")
                # Pruefung 03.12.2026, B2: auch ``raise Klasse``, ``raise modul.Klasse("...")``, ein Alias oder ``ValueError("...")``
                # zeigten einen deutschen Satz. Darum: Jedes ``raise`` mit Ausnahme ist ein Aufruf des Bauhelfers (blankes ``raise``
                # reicht eine schon gebaute weiter).
                helfer = MODULE[name][0]
                fremd = ["%d: %s" % (k.lineno, ast.unparse(k.exc)[:60]) for k in ast.walk(baum)
                         if isinstance(k, ast.Raise) and k.exc is not None
                         and not (isinstance(k.exc, ast.Call) and getattr(k.exc.func, "id", "") == helfer)]
                self.assertEqual([], fremd, "raise ohne %s - kommt in jeder Sprache deutsch" % helfer)

    #: Ablehnungen, auf deren Klasse ein Aufrufer reagiert (``except DirektPlatzFehlt`` im Fenster -> Rat "Entpacken";
    #: ``_HuelleAbgeschnitten`` in ``_huelle_suchen``) - Stand 03.12.2026, gleich dem Stand vor der Uebersetzung.
    KLASSEN = {
        ("pfs_bearbeiten", "PfsPlatzFehlt"): {"inodes_voll"},
        ("pfs_bearbeiten", "_HuelleAbgeschnitten"): {"abgeschnitten", "huelle_innen_abgeschnitten"},
        ("exfat_bearbeiten", "PlatzFehlt"): {"cluster_fehlen", "ordner_voll_ohne_kette", "journal_zu_gross"},
        ("ufs2_bearbeiten", "Ufs2PlatzFehlt"): {"keine_inode", "bloecke_fehlen", "ordner_fragmentiert", "ordner_zu_gross",
                                                "journal_zu_gross"},
    }

    def test_die_platz_und_huellen_klassen_bleiben(self) -> None:
        """Pruefung 03.12.2026, Hinweis 2: Die Wahl der Klasse stand nur in den Modultests."""
        gefunden: "dict[tuple[str, str], set[str]]" = {}
        for name in ("pfs_bearbeiten", "exfat_bearbeiten", "ufs2_bearbeiten"):
            for aufruf in self._aufrufe(name):
                if len(aufruf.args) > 1 and isinstance(aufruf.args[0], ast.Constant):
                    gefunden.setdefault((name, aufruf.args[1].id), set()).add(aufruf.args[0].value)
        self.assertEqual(self.KLASSEN, gefunden)
        # ohne eigene Klasse darf keine der Platz-Kennungen vorkommen (sonst fehlt dort der Rat "Entpacken")
        for (name, klasse), kennungen in self.KLASSEN.items():
            if klasse == "_HuelleAbgeschnitten":
                continue
            for aufruf in self._aufrufe(name):
                if isinstance(aufruf.args[0], ast.Constant) and aufruf.args[0].value in kennungen:
                    with self.subTest(modul=name, zeile=aufruf.lineno):
                        self.assertEqual(2, len(aufruf.args), "Platz-Ablehnung ohne ihre Klasse")

    def test_jede_meldestelle_im_fenster_uebersetzt(self) -> None:
        """Pruefung 03.12.2026, B3: Nur ``_direkt_aendern`` hatte einen Fenstertest in fremder Sprache; ``fehlertext(exc)`` ohne
        Uebersetzer an den anderen vier Stellen brachte den deutschen Satz zurueck."""
        aufrufe = [k for k in ast.walk(ast.parse(_fenster_quelle()))
                   if isinstance(k, ast.Call) and getattr(k.func, "id", "") == "fehlertext"]
        self.assertGreaterEqual(len(aufrufe), 5)
        for aufruf in aufrufe:
            with self.subTest(zeile=aufruf.lineno):
                self.assertEqual(2, len(aufruf.args))
                self.assertEqual("self._t_satz", ast.unparse(aufruf.args[1]))

    def test_keine_ausnahme_ohne_fehlertext_in_einer_meldung(self) -> None:
        """Pruefung 03.12.2026, Runde 2, B2: Eine neue Meldestelle in der Form vor dem Umbau (``detail=fehler``, ``str(exc)``) saehe
        der Zaehler oben nicht - die Ablehnung kaeme in jeder Sprache deutsch. Darum: Eine abgefangene Ausnahme steht in
        ``messagebox.*``, ``self.t`` und ``self._status`` nur als erstes Argument von ``fehlertext``."""
        baum = ast.parse(_fenster_quelle())
        funktionen = [k for k in baum.body if isinstance(k, ast.FunctionDef)]
        for klasse in (k for k in baum.body if isinstance(k, ast.ClassDef)):
            funktionen += [k for k in klasse.body if isinstance(k, ast.FunctionDef)]
        verstoesse, stellen = [], set()
        for funktion in funktionen:
            namen = _ausnahme_namen(funktion)
            for aufruf in (k for k in ast.walk(funktion) if isinstance(k, ast.Call) and _ist_meldung(k)):
                erlaubt = {id(a.args[0]) for a in ast.walk(aufruf)
                           if isinstance(a, ast.Call) and getattr(a.func, "id", "") == "fehlertext" and a.args}
                for knoten in ast.walk(aufruf):
                    if isinstance(knoten, ast.Name) and knoten.id in namen:
                        if id(knoten) in erlaubt:
                            stellen.add((funktion.name, knoten.lineno))
                        else:
                            verstoesse.append("%s, Zeile %d: %s" % (funktion.name, knoten.lineno, knoten.id))
        self.assertEqual([], verstoesse, "Ausnahme ohne fehlertext in einer Meldung - kommt in jeder Sprache deutsch")
        # Runde 3, H1: verschiedene Meldestellen zaehlen, nicht Knoten (jede steckt in messagebox UND self.t)
        self.assertGreaterEqual(len(stellen), 5, "die Pruefung muss die heutigen Meldestellen sehen")

    def test_ohne_klasse_kommt_die_grundklasse(self) -> None:
        """Pruefung 03.12.2026, Runde 2, B3: Waere die Standardklasse des Bauhelfers eine Platz-Klasse, kaeme jede Ablehnung als
        "nicht genug Platz ... Entpacken" - die Tabelle oben sieht nur die ausdruecklich genannten Klassen."""
        for modul, klasse in ((pb, pb.PfsBearbeitenFehler), (eb, eb.ExfatBearbeitenFehler), (ub, ub.Ufs2BearbeitenFehler)):
            with self.subTest(modul=modul.__name__):
                exc = modul._fehler("wurzel_fest")
                self.assertIs(klasse, type(exc))
                self.assertNotIsInstance(exc, aj.DirektPlatzFehlt)
        self.assertIs(aj.DirektFehler, type(aj.direkt_fehler("wurzel_fest")))

    def test_jede_kennung_gibt_es_und_die_werte_passen(self) -> None:
        gesamt = 0
        for name in MODULE:
            modul = importlib.import_module("ps5_validator.utils." + name)
            klassen = _klassen(modul)
            for aufruf in self._aufrufe(name):
                gesamt += 1
                with self.subTest(modul=name, zeile=aufruf.lineno):
                    self.assertTrue(aufruf.args, "ohne Kennung")
                    kennung_knoten = aufruf.args[0]
                    if isinstance(kennung_knoten, ast.Constant) and isinstance(kennung_knoten.value, str):
                        kennungen = [kennung_knoten.value]
                    elif isinstance(kennung_knoten, ast.IfExp):
                        kennungen = [kennung_knoten.body.value, kennung_knoten.orelse.value]   # beide Zweige feste Texte
                    else:
                        # nur der Grund aus ``_lage_pruefen`` kommt als Name; seine Kennungen prueft der naechste Test
                        self.assertEqual(("pfs_bearbeiten", "grund"), (name, getattr(kennung_knoten, "id", "")))
                        continue
                    for zusatz in aufruf.args[1:]:
                        self.assertIsInstance(zusatz, ast.Name)
                        self.assertIn(zusatz.id, klassen, "die Klasse muss eine Editor-Ausnahme sein")
                    werte = {kw.arg for kw in aufruf.keywords}
                    self.assertNotIn(None, werte, "**werte nur beim Lage-Grund")
                    for kennung in kennungen:
                        vorlage, _schluessel = _satz(name, kennung)
                        self.assertEqual(_platzhalter(vorlage), werte, kennung)
        self.assertGreaterEqual(gesamt, 110, "so viele Ablehnungen hatten die Editoren am 03.12.2026")

    def test_die_lage_gruende_haben_ihre_werte(self) -> None:
        funktion = next(k for k in ast.walk(ast.parse(_quelle("pfs_bearbeiten")))
                        if isinstance(k, ast.FunctionDef) and k.name == "_lage_pruefen")
        gefunden = {}
        for k in ast.walk(funktion):
            if isinstance(k, ast.Tuple) and len(k.elts) == 2 and isinstance(k.elts[0], ast.Constant) \
                    and isinstance(k.elts[1], ast.Dict) and k.elts[0].value:
                gefunden[k.elts[0].value] = {schl.value for schl in k.elts[1].keys}
        self.assertEqual({"lage_ohne_bloecke", "lage_ausserhalb", "lage_direkt", "lage_indirekt", "lage_zu_wenig"}, set(gefunden))
        for kennung, werte in gefunden.items():
            with self.subTest(kennung=kennung):
                self.assertEqual(_platzhalter(pb.MELDUNGEN[kennung]), werte | {"nummer"})

    def test_wer_die_lage_prueft_wertet_die_kennung_aus(self) -> None:
        """``_lage_pruefen`` liefert ein Paar; ``if _lage_pruefen(...)`` waere immer wahr. Am 03.12.2026 lehnte die Huellenerkennung
        deshalb jede Huelle ab (11 Tests rot), bis beide Stellen ``[0]`` bekamen."""
        baum = ast.parse(_quelle("pfs_bearbeiten"))
        eltern = {kind: knoten for knoten in ast.walk(baum) for kind in ast.iter_child_nodes(knoten)}
        aufrufe = [k for k in ast.walk(baum) if isinstance(k, ast.Call) and getattr(k.func, "id", "") == "_lage_pruefen"]
        self.assertGreaterEqual(len(aufrufe), 3)
        for aufruf in aufrufe:
            with self.subTest(zeile=aufruf.lineno):
                oben = eltern[aufruf]
                entpackt = isinstance(oben, ast.Assign) and isinstance(oben.targets[0], ast.Tuple)
                indiziert = isinstance(oben, ast.Subscript) and oben.value is aufruf
                self.assertTrue(entpackt or indiziert, "Ergebnis von _lage_pruefen nur als Wahrheitswert benutzt")

    def test_jeder_satz_wird_benutzt(self) -> None:
        benutzt: "dict[str, set[str]]" = {name: set() for name in MODULE}
        for name in MODULE:
            for aufruf in self._aufrufe(name):
                k = aufruf.args[0]
                if isinstance(k, ast.Constant):
                    benutzt[name].add(k.value)
                elif isinstance(k, ast.IfExp):
                    benutzt[name] |= {k.body.value, k.orelse.value}
        benutzt["pfs_bearbeiten"] |= {k for k in pb.MELDUNGEN if k.startswith("lage_")}
        gemeinsam_benutzt = set()
        for name, (_h, eigene, _p) in MODULE.items():
            with self.subTest(modul=name):
                self.assertEqual(set(), set(eigene) - benutzt[name], "Satz ohne Aufruf")
                self.assertEqual(set(), set(eigene) & set(aj.MELDUNGEN), "dieselbe Kennung im Modul und bei den gemeinsamen")
            gemeinsam_benutzt |= benutzt[name] - set(eigene)
        self.assertEqual(set(), gemeinsam_benutzt - set(aj.MELDUNGEN), "unbekannte Kennung")
        self.assertEqual(set(), set(aj.MELDUNGEN) - gemeinsam_benutzt, "gemeinsamer Satz ohne Aufruf")


class SprachenTests(unittest.TestCase):
    """Jeder Satz in allen fuenf Sprachen."""

    TABELLEN = ((aj.MELDUNGEN, aj.PRAEFIX), (pb.MELDUNGEN, pb.PRAEFIX), (eb.MELDUNGEN, eb.PRAEFIX), (ub.MELDUNGEN, ub.PRAEFIX))

    def test_jeder_satz_hat_alle_sprachen(self) -> None:
        anzahl = 0
        for meldungen, praefix in self.TABELLEN:
            for kennung, deutsch in meldungen.items():
                anzahl += 1
                schluessel = praefix + kennung
                with self.subTest(schluessel=schluessel):
                    self.assertIn(schluessel, STRINGS)
                    eintrag = STRINGS[schluessel]
                    self.assertEqual(deutsch, eintrag["de"], "der deutsche Satz der Oberflaeche ist der des Moduls")
                    for sprache in SUPPORTED_LANGUAGES:
                        text = eintrag.get(sprache, "")
                        self.assertTrue(text.strip(), sprache)
                        self.assertEqual(_platzhalter(deutsch), _platzhalter(text), sprache)
                        if sprache != "de":
                            self.assertNotEqual(deutsch, text, "%s nicht uebersetzt" % sprache)
        self.assertEqual(88, anzahl)

    def test_die_praefixe_sind_getrennt(self) -> None:
        self.assertEqual(4, len({p for _m, p in self.TABELLEN}))
        for _m, p in self.TABELLEN:
            self.assertTrue(p.startswith("direkt.") and p.endswith("."), p)


class GemesseneAblehnungenTests(unittest.TestCase):
    """Echte Ablehnungen, ohne und mit Uebersetzung."""

    def setUp(self) -> None:
        self.tmp = tempfile.mkdtemp(prefix="editor_meldungen_")
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def _datei(self, name: str, daten: bytes) -> str:
        pfad = os.path.join(self.tmp, name)
        Path(pfad).write_bytes(daten)
        return pfad

    def _pruefen(self, exc: BaseException, klasse: type, schluessel: str, werte: dict) -> None:
        self.assertIsInstance(exc, klasse)
        self.assertEqual(schluessel, exc.schluessel)
        self.assertEqual(werte, exc.werte)
        deutsch = STRINGS[schluessel]["de"].format(**werte)
        self.assertEqual(deutsch, str(exc), "str() bleibt der deutsche Satz")
        self.assertEqual(deutsch, fz.fehlertext(exc), "ohne Uebersetzung deutsch")
        for sprache in SUPPORTED_LANGUAGES:
            with self.subTest(schluessel=schluessel, sprache=sprache):
                self.assertEqual(STRINGS[schluessel][sprache].format(**werte), fz.fehlertext(exc, _uebersetzer(sprache)))
        self.assertNotEqual(deutsch, fz.fehlertext(exc, _uebersetzer("en")))

    def test_pfs_verzeichniseintrag(self) -> None:
        with self.assertRaises(pb.PfsBearbeitenFehler) as ctx:
            pb.dirents_lesen(b"\x05\x00\x00\x00" + b"\x02\x00\x00\x00" + b"\x01\x00\x00\x00" + b"\x08\x00\x00\x00")
        self._pruefen(ctx.exception, pb.PfsBearbeitenFehler, "direkt.pfs.eintrag_beschaedigt", {"pos": 0})
        self.assertEqual("Directory entry damaged at 0", fz.fehlertext(ctx.exception, _uebersetzer("en")))

    def test_pfs_kein_abbild(self) -> None:
        with self.assertRaises(pb.PfsBearbeitenFehler) as ctx:
            pb.PfsAbbild(self._datei("klein.ffpfs", bytes(100)))
        self._pruefen(ctx.exception, pb.PfsBearbeitenFehler, "direkt.pfs.zu_klein", {})
        with self.assertRaises(pb.PfsBearbeitenFehler) as ctx:
            pb.PfsAbbild(self._datei("null.ffpfs", bytes(0x1000)))
        self._pruefen(ctx.exception, pb.PfsBearbeitenFehler, "direkt.pfs.kein_pfs", {})

    def test_ufs2_kein_abbild(self) -> None:
        with self.assertRaises(ub.Ufs2BearbeitenFehler) as ctx:
            ub.Ufs2Abbild(self._datei("klein.ffpkg", bytes(100)))
        self._pruefen(ctx.exception, ub.Ufs2BearbeitenFehler, "direkt.ufs2.zu_klein", {})

    def test_exfat_kein_abbild(self) -> None:
        with self.assertRaises(eb.ExfatBearbeitenFehler) as ctx:
            eb.ExfatAbbild(self._datei("null.exfat", bytes(0x2000)))
        self._pruefen(ctx.exception, eb.ExfatBearbeitenFehler, "direkt.exfat.kein_exfat", {})

    def test_formaterkennung(self) -> None:
        fehlt = os.path.join(self.tmp, "fehlt.exfat")
        with self.assertRaises(aj.DirektFehler) as ctx:
            abbild_direkt.oeffnen(fehlt)
        self._pruefen(ctx.exception, aj.DirektFehler, "direkt.keine_datei", {"pfad": fehlt})
        with self.assertRaises(aj.DirektFehler) as ctx:
            abbild_direkt.oeffnen(self._datei("null.exfat", bytes(0x10000)))
        self._pruefen(ctx.exception, aj.DirektFehler, "direkt.unbekanntes_format", {})

    def test_liegengebliebenes_journal(self) -> None:
        bild = self._datei("bild.exfat", bytes(4096))
        Path(aj.journal_pfad(bild)).write_bytes(b"kein Journal")
        with self.assertRaises(aj.DirektFehler) as ctx:
            aj.journal_schreiben(aj.journal_pfad(bild), [(0, b"\x00")])
        self._pruefen(ctx.exception, aj.DirektFehler, "direkt.journal_liegt", {"datei": "bild.exfat.undo"})
        self.assertIn("undo journal", fz.fehlertext(ctx.exception, _uebersetzer("en")))

    def test_platz_klasse_traegt_den_schluessel_auch(self) -> None:
        exc = pb._fehler("inodes_voll", pb.PfsPlatzFehlt, platz=3, anzahl=9)
        self._pruefen(exc, aj.DirektPlatzFehlt, "direkt.pfs.inodes_voll", {"platz": 3, "anzahl": 9})
        self.assertIsInstance(exc, pb.PfsBearbeitenFehler)


class FehlertextTests(unittest.TestCase):
    """Was ``fehlertext`` mit Ausnahmen ohne oder mit unbekanntem Schluessel macht."""

    def test_ohne_schluessel_bleibt_der_text(self) -> None:
        en = _uebersetzer("en")
        self.assertEqual("kaputt", fz.fehlertext(OSError("kaputt"), en))
        self.assertEqual("MemoryError", fz.fehlertext(MemoryError(), en))
        self.assertEqual("alt", fz.fehlertext(aj.DirektFehler("alt"), en), "eine Editor-Ausnahme ohne Kennung zeigt ihren Text")

    def test_unbekannter_schluessel_zeigt_den_deutschen_text(self) -> None:
        exc = aj.DirektFehler("Deutscher Satz", "direkt.gibt_es_nicht", {})
        self.assertEqual("Deutscher Satz", fz.fehlertext(exc, _uebersetzer("en")))

    def test_andere_ausnahmen_mit_schluessel_bleiben_unberuehrt(self) -> None:
        """``abbild_bearbeiten.BearbeitenFehler`` traegt auch ein ``schluessel``, aber keine Werte - dessen Satz haette offene
        Platzhalter; er hat seine eigene Meldung (``_fehler`` des Fensters)."""
        from ps5_validator.utils import abbild_bearbeiten as ab
        exc = ab.BearbeitenFehler("bearbeiten.geschuetzt", "sce_sys/param.json")
        self.assertEqual("sce_sys/param.json", fz.fehlertext(exc, _uebersetzer("en")))

    def test_scheitert_die_uebersetzung_bleibt_der_deutsche_satz(self) -> None:
        """Pruefung 03.12.2026, Runde 2, Hinweis: Das Fangnetz in ``fehlertext`` (ein Wert namens ``key``/``language`` oder ein
        kaputtes ``__format__`` liess den Uebersetzer werfen) - statt einer Ausnahme in der Fehlermeldung der deutsche Satz."""
        def kaputt(schluessel: str, **werte: object) -> str:
            raise KeyError(schluessel)
        self.assertEqual("Nicht gefunden: x", fz.fehlertext(aj.direkt_fehler("nicht_gefunden", pfad="x"), kaputt))

    def test_der_satz_kommt_ohne_die_umschreibung_der_oberflaeche(self) -> None:
        """Pruefung 03.12.2026, B1 (Runde 1, Verhalten nachgereicht in Runde 2): ``gui._t`` schreibt bei ShadowMount-Format 2 alte
        Schluessel um, auch in Werten (bis zur Behebung in ``shadowmount_config.uebersetzen`` am selben Tag auch in Pfaden:
        ``data/[general] quiet_mode.txt``); der Rahmen ``bearbeiten.direkt_fehler`` tut das schon einmal.
        ``BearbeitenFenster._t_satz`` uebersetzt deshalb nur - in der Sprache der Oberflaeche, ohne ``gui._t``/``self.t``."""
        def umschreiben(schluessel: str, **werte: object) -> str:
            return "UMGESCHRIEBEN"
        exc = aj.direkt_fehler("nicht_gefunden", pfad="data/quiet_mode.txt")
        for sprache in SUPPORTED_LANGUAGES:
            attrappe = types.SimpleNamespace(g=types.SimpleNamespace(_current_language=sprache, _t=umschreiben), t=umschreiben)
            with self.subTest(sprache=sprache):
                satz = fz.fehlertext(exc, lambda s, **w: fz.BearbeitenFenster._t_satz(attrappe, s, **w))
                self.assertEqual(STRINGS["direkt.nicht_gefunden"][sprache].format(pfad="data/quiet_mode.txt"), satz)


class _Variable:
    """Statt ``tk.StringVar`` (ohne Tk)."""

    def __init__(self, wert: str = "") -> None:
        self.wert = wert

    def set(self, wert: str) -> None:
        self.wert = wert

    def get(self) -> str:
        return self.wert


class MeldewegeTests(unittest.TestCase):
    """Pruefung 03.12.2026, Runde 3, B1: Die Quelltext-Lesart oben sieht nicht jede Form einer neuen Meldestelle (Zwischenvariable
    ``detail = str(fehler)``, ``ergebnis.get("fehler")``, ``self._fehler(fehler)``, ``self.status_var.set(str(exc))`` ...). Darum
    das Verhalten: Die vier Meldewege des Fensters - Oeffnen, Baum fuellen, Aendern, Anwenden - bekommen echte Ablehnungen (eine
    gewoehnliche und zwei Platz-Ablehnungen) in englischer Oberflaeche, ohne Tk (Fenster ohne ``__init__``, ``messagebox`` als
    Rekorder). Der englische Satz muss in der Meldung stehen, der deutsche weder dort noch in der Statuszeile."""

    def setUp(self) -> None:
        self.tmp = tempfile.mkdtemp(prefix="editor_meldewege_")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.bild = os.path.join(self.tmp, "probe.exfat")
        Path(self.bild).write_bytes(bytes(512))

    def _fenster(self, bild: str = "") -> object:
        f = object.__new__(fz.BearbeitenFenster)
        f.g = types.SimpleNamespace(_current_language="en", _fenster_lebt=lambda win: True)
        f.t = _uebersetzer("en")
        f.win, f.beschaeftigt, f.direkt_offen, f.direkt, f.bild = None, False, 1, None, ""
        f.status_var, f.bild_var = _Variable(), _Variable(bild)
        f._zustand_setzen = lambda: None
        f._hat_ungespeichertes = lambda: False
        f._arbeitsordner_leeren = lambda: None
        return f

    def _melden(self, f: object, aufruf) -> "tuple[list[str], list[str]]":
        """(Meldungstexte, alles andere Sichtbare: Titel, Schluesselwoerter wie ``detail=``, Statuszeile)."""
        texte: "list[str]" = []
        sonst: "list[str]" = []

        def zeigen(titel: str, text: str, **k: object) -> None:
            texte.append(text)
            sonst.extend([str(titel)] + [str(w) for w in k.values()])     # Runde 4, H1: auch Titel und detail=
        rekorder = types.SimpleNamespace(showerror=zeigen, showwarning=zeigen, showinfo=zeigen, askyesno=lambda *a, **k: True)
        with mock.patch.object(fz, "messagebox", rekorder):
            aufruf()
        return texte, sonst + [f.status_var.get()]

    def _wege(self, exc: BaseException) -> "list[tuple[str, tuple[list[str], list[str]]]]":
        wege = []
        f = self._fenster(self.bild)
        with mock.patch.object(abbild_direkt, "zurueckspielen", side_effect=exc):
            wege.append(("oeffnen", self._melden(f, f._direkt_oeffnen)))

        f = self._fenster()
        aufrufe: "list[str]" = []

        def baum_fuellen(auswahl: str = "") -> None:
            aufrufe.append(auswahl)
            if len(aufrufe) == 1:                                       # erst der Leser scheitert, das Leeren danach nicht
                raise exc
        f._baum_fuellen = baum_fuellen
        wege.append(("baum", self._melden(f, f._direkt_baum_sicher_fuellen)))

        def aktion() -> None:
            raise exc
        f = self._fenster()
        f._direkt_baum_sicher_fuellen = lambda auswahl="": True
        wege.append(("aendern", self._melden(f, lambda: f._direkt_aendern(aktion))))

        f = self._fenster()
        f._direkt_baum_sicher_fuellen = lambda auswahl="": True
        wege.append(("anwenden", self._melden(f, lambda: f._direkt_angewendet_melden({"fehler": exc})())))
        return wege

    def test_jeder_meldeweg_zeigt_die_ablehnung_in_der_gewaehlten_sprache(self) -> None:
        ablehnungen = (aj.direkt_fehler("nicht_gefunden", pfad="data/x.bin"),
                       eb._fehler("journal_zu_gross", eb.PlatzFehlt, mib=900),
                       ub._fehler("bloecke_fehlen", ub.Ufs2PlatzFehlt, gebraucht=5, frei=2))
        for exc in ablehnungen:
            deutsch = str(exc)
            englisch = translate("en", exc.schluessel, **exc.werte)
            self.assertNotEqual(deutsch, englisch)
            for weg, (texte, sonst) in self._wege(exc):
                with self.subTest(weg=weg, schluessel=exc.schluessel):
                    self.assertEqual(1, len(texte), "genau eine Meldung: %r" % texte)
                    self.assertIn(englisch, texte[0])
                    for text in texte + sonst:
                        self.assertNotIn(deutsch, text)


if __name__ == "__main__":
    unittest.main()
