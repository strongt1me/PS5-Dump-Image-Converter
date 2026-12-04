# -*- coding: utf-8 -*-
"""Gesamtpruefung 03.12.2026 (gp4), Befunde "oberflaeche" (ein Crawler fuhr das echte Programm in 5 Sprachen x 7 Designs durch).

* OB-1  Nachlaufende ``after``-Auftraege geschlossener Werkzeugfenster: 935 Tcl-Fehler im Volllauf, 4 belegte Treffer fremder Rueckrufe.
* OB-2  JS-Loader: "Payload Wahl - direkt senden" schickte ohne gespeicherte Adresse an die Beispieladresse 192.168.1.77 und trug sie als
  zentrale ``ps5_ip`` ein.
* OB-4  Statuszeile der Konsolentafel brach nicht um und war bei Mindestgroesse in allen Sprachen abgeschnitten.
* OB-6  Die Zahl der Tcl-Globalen wuchs je Sprach-/Designwechsel (der messende Zwilling von ``RunderHaken`` ohne eigene Variable).
"""
from __future__ import annotations

import ast
import sys
import types
import unittest
from pathlib import Path
from unittest import mock

PROJEKT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJEKT))

import pruefumgebung                                        # noqa: E402
pruefumgebung.umlenken("gp4_oberflaeche")

import PS5ImageConverter_Pro_FINAL_revised as APP           # noqa: E402
from ps5_validator.ui import tk_nachlauf                    # noqa: E402
from ps5_validator.utils import i18n                        # noqa: E402

try:
    import tkinter as tk
    _WURZEL = tk._default_root or tk.Tk()
    _WURZEL.withdraw()
    _TK_DA = True
except Exception:  # noqa: BLE001
    _WURZEL = None
    _TK_DA = False

SPRACHEN = ("de", "en", "es", "it", "fr")
_BAUM: list = []


def _baum() -> ast.Module:
    if not _BAUM:
        _BAUM.append(ast.parse(Path(APP.__file__).read_text(encoding="utf-8")))
    return _BAUM[0]


def _methode(name: str) -> ast.FunctionDef:
    return next(k for k in ast.walk(_baum()) if isinstance(k, ast.FunctionDef) and k.name == name)


def _tcl_fehler_sammeln() -> None:
    """Ersetzt ``bgerror`` so, dass die Meldungen in einer Tcl-Liste landen (statt auf stderr)."""
    _WURZEL.tk.eval("set ::gp4_bgfehler {}; proc bgerror {msg} {lappend ::gp4_bgfehler $msg}")


def _tcl_fehler() -> list:
    return list(_WURZEL.tk.splitlist(_WURZEL.tk.eval("set ::gp4_bgfehler")))


def _tote_fremde_auftraege_abbrechen() -> int:
    """Bricht Auftraege frueherer Tests ab, deren Befehl schon geloescht ist.

    Im Volllauf teilen sich alle Tests einen Tcl-Interpreter, und die meisten installieren den Schutz nicht: Ihre zerstoerten Fenster lassen
    Auftraege im Zeitplan, die waehrend ``_schleife`` faellig werden und hier als fremder ``invalid command name "...<lambda>"`` mitzaehlen
    (Volllauf 04.12.2026, ``test_after_idle_eines_zerstoerten_fensters_laeuft_nicht``). Solche Auftraege koennen nie mehr gelingen; nur
    sie werden abgebrochen, lebende Auftraege bleiben unberuehrt. Rueckgabe: Zahl der abgebrochenen.
    """
    abgebrochen = 0
    for kennung in _WURZEL.tk.splitlist(_WURZEL.tk.call("after", "info")):
        try:
            skript = _WURZEL.tk.splitlist(_WURZEL.tk.call("after", "info", kennung))[0]
            befehl = _WURZEL.tk.splitlist(skript)[0] if skript else ""
        except tk.TclError:                                 # inzwischen gelaufen
            continue
        if befehl and not _WURZEL.tk.call("info", "commands", befehl):
            _WURZEL.tk.call("after", "cancel", kennung)
            abgebrochen += 1
    return abgebrochen


def _schleife(sekunden: float) -> None:
    """Die Ereignisschleife laufen lassen, ohne ``mainloop`` (``after`` feuert ueber ``update``)."""
    import time
    ende = time.monotonic() + sekunden
    while time.monotonic() < ende:
        _WURZEL.update()
        time.sleep(0.005)


@unittest.skipUnless(_TK_DA, "ohne Anzeige kein Fenster")
class AfterNachlaufTests(unittest.TestCase):
    """OB-1."""

    def setUp(self) -> None:
        self.war_installiert = tk_nachlauf.ist_installiert()
        _tote_fremde_auftraege_abbrechen()
        _tcl_fehler_sammeln()

    def tearDown(self) -> None:
        if not self.war_installiert:
            tk_nachlauf.entfernen()

    def _oeffnen_und_schliessen(self, aufrufe: list) -> None:
        fenster = tk.Toplevel(_WURZEL)
        fenster.after(30, lambda: aufrufe.append("auftrag nach dem Schliessen"))
        fenster.after(60, lambda: fenster.attributes("-topmost", False))       # wie _build_modern_toplevel und die topmost-Stellen
        fenster.destroy()
        _schleife(0.25)

    def test_ohne_den_schutz_gibt_es_den_tcl_fehler(self) -> None:
        """Gegenprobe: So war es - das zerstoerte Fenster laesst Auftraege im Zeitplan, die ihren Befehl nicht mehr finden."""
        tk_nachlauf.entfernen()
        aufrufe: list = []
        self._oeffnen_und_schliessen(aufrufe)
        fehler = _tcl_fehler()
        self.assertTrue(any("invalid command name" in f for f in fehler), fehler)

    def test_mit_dem_schutz_laeuft_nichts_nach(self) -> None:
        tk_nachlauf.installieren()
        aufrufe: list = []
        self._oeffnen_und_schliessen(aufrufe)
        self.assertEqual([], _tcl_fehler())
        self.assertEqual([], aufrufe, "ein Auftrag eines zerstoerten Fensters darf nicht mehr laufen")

    def test_ein_lebendes_fenster_bekommt_seine_auftraege(self) -> None:
        tk_nachlauf.installieren()
        aufrufe: list = []
        fenster = tk.Toplevel(_WURZEL)
        self.addCleanup(fenster.destroy)
        fenster.after(20, lambda: aufrufe.append("a"))
        fenster.after(40, aufrufe.append, "b")                                   # mit Argument
        fenster.after_idle(lambda: aufrufe.append("idle"))
        _schleife(0.2)
        self.assertEqual({"a", "b", "idle"}, set(aufrufe))
        self.assertEqual([], _tcl_fehler())
        self.assertFalse(fenster.__dict__.get(tk_nachlauf._ATTRIBUT), "erledigte Auftraege duerfen nicht in der Buchfuehrung bleiben")

    def test_abgebrochene_auftraege_bleiben_nicht_in_der_buchfuehrung(self) -> None:
        tk_nachlauf.installieren()
        fenster = tk.Toplevel(_WURZEL)
        self.addCleanup(fenster.destroy)
        for _ in range(50):
            kennung = fenster.after(10_000, lambda: None)
            fenster.after_cancel(kennung)
        self.assertEqual(set(), fenster.__dict__.get(tk_nachlauf._ATTRIBUT, set()))

    def test_ein_auftrag_im_auftrag_laeuft_weiter(self) -> None:
        """Ein Zeitgeber, der sich selbst neu setzt (Abfrageschleife), laeuft, solange das Fenster lebt - und endet mit ihm."""
        tk_nachlauf.installieren()
        zaehler = {"n": 0}
        fenster = tk.Toplevel(_WURZEL)

        def tick() -> None:
            zaehler["n"] += 1
            fenster.after(10, tick)

        fenster.after(10, tick)
        _schleife(0.2)
        for _ in range(20):                                 # ein belasteter Rechner laesst in 0,2 s nicht immer vier Runden zu (04.12.2026)
            if zaehler["n"] > 3:
                break
            _schleife(0.1)
        gelaufen = zaehler["n"]
        self.assertGreater(gelaufen, 3)
        fenster.destroy()
        _schleife(0.15)
        self.assertEqual(gelaufen, zaehler["n"], "nach dem Zerstoeren darf der Zeitgeber nicht weiterlaufen")
        self.assertEqual([], _tcl_fehler())

    def _fremder_rueckruf(self) -> int:
        """Erzeugt den Fall 2 **zwangslaeufig**: Ein zerstoertes Fenster laesst einen Auftrag zurueck, und unter dem Namen seines Befehls
        meldet jemand anderes einen neuen Befehl an (so geschah es durch die Wiederverwendung von ``id()`` - hier ohne Zufall).

        Rueckgabe: wie oft der Befehl des NEUEN Besitzers lief. 0 = der alte Auftrag traf ihn nicht; 1 = er lief durch den alten Auftrag.
        """
        fenster = tk.Toplevel(_WURZEL)
        fenster.after(30, lambda: None)
        name = fenster._tclCommands[-1]                    # der Tcl-Befehl, den ``after`` fuer diesen Auftrag angelegt hat
        fenster.destroy()                                  # loescht den Befehl; der Auftrag steht ohne Schutz weiter im Zeitplan
        neu = {"n": 0}
        _WURZEL.tk.createcommand(name, lambda *a: neu.__setitem__("n", neu["n"] + 1))
        try:
            _schleife(0.15)
        finally:
            _WURZEL.tk.deletecommand(name)
        return neu["n"]

    def test_ohne_den_schutz_trifft_der_alte_auftrag_einen_fremden_rueckruf(self) -> None:
        """Gegenprobe: So war es - der Auftrag des zerstoerten Fensters fuehrt den Rueckruf des neuen Besitzers aus."""
        tk_nachlauf.entfernen()
        self.assertEqual(1, self._fremder_rueckruf())

    def test_kein_fremder_rueckruf_bei_neu_vergebenem_namen(self) -> None:
        """Der Kern von Fall 2: Ein Auftrag eines zerstoerten Fensters trifft nie einen spaeter unter demselben Namen angelegten Rueckruf."""
        tk_nachlauf.installieren()
        self.assertEqual(0, self._fremder_rueckruf())
        self.assertEqual([], _tcl_fehler())

    def test_after_idle_eines_zerstoerten_fensters_laeuft_nicht(self) -> None:
        tk_nachlauf.installieren()
        aufrufe: list = []
        fenster = tk.Toplevel(_WURZEL)
        fenster.after_idle(lambda: aufrufe.append("idle"))
        fenster.destroy()
        _schleife(0.1)
        self.assertEqual([], aufrufe)
        self.assertEqual([], _tcl_fehler())

    def test_tote_fremde_auftraege_werden_abgeraeumt_lebende_nicht(self) -> None:
        """Gegenprobe zum Abraeumen in ``setUp``: Ein toter Auftrag wird abgebrochen, ein lebender laeuft weiter."""
        tk_nachlauf.entfernen()
        lebend: list = []
        # Der lebende Auftrag zuerst: Danach angelegt, bekaeme sein Befehl oft die freigewordene Adresse und damit den Namen des toten
        # (Fall 2 oben) - der tote Auftrag zeigte dann auf einen lebenden Befehl und waere nicht mehr als tot erkennbar.
        _WURZEL.after(30, lambda: lebend.append(1))
        fenster = tk.Toplevel(_WURZEL)
        fenster.after(30, lambda: None)
        fenster.destroy()                                  # ohne Schutz: der Auftrag bleibt, sein Befehl ist weg
        self.assertEqual(1, _tote_fremde_auftraege_abbrechen())
        _schleife(0.15)
        self.assertEqual([], _tcl_fehler())
        self.assertEqual([1], lebend)

    def test_ein_fenster_das_sich_im_eigenen_auftrag_zerstoert(self) -> None:
        tk_nachlauf.installieren()
        fenster = tk.Toplevel(_WURZEL)
        fenster.after(10, fenster.destroy)
        _schleife(0.15)
        self.assertFalse(fenster.winfo_exists())
        self.assertEqual([], _tcl_fehler())

    def test_funktionen_ohne_namen_und_mit_argumenten(self) -> None:
        """``functools.partial`` und ``mock`` haben keinen ``__name__``; Schluesselwort-Argumente gibt es erst ab Python 3.14."""
        import functools
        import inspect
        from unittest import mock
        tk_nachlauf.installieren()
        aufrufe: list = []
        fenster = tk.Toplevel(_WURZEL)
        self.addCleanup(fenster.destroy)
        fenster.after(10, functools.partial(aufrufe.append, "partial"))
        mock_auftrag = mock.Mock()
        fenster.after(10, mock_auftrag)
        if "kw" in inspect.signature(tk_nachlauf._ORIGINAL["after"]).parameters:
            fenster.after(10, lambda **kw: aufrufe.append(kw), wert=7)
        _schleife(0.15)
        self.assertIn("partial", aufrufe)
        mock_auftrag.assert_called_once_with()
        if "kw" in inspect.signature(tk_nachlauf._ORIGINAL["after"]).parameters:
            self.assertIn({"wert": 7}, aufrufe)
        self.assertEqual([], _tcl_fehler())

    def test_ein_zweites_wurzelfenster_wird_sauber_zerstoert(self) -> None:
        tk_nachlauf.installieren()
        # Ein zweiter Tcl-Interpreter scheitert unter Windows gelegentlich schon beim Anlegen ("Can't find a usable init.tcl ...
        # couldn't read file ...: No error", 4 von 43 Einzellaeufen am 04.12.2026, die Datei war da). Das gehoert nicht zu dem, was
        # hier geprueft wird - also bis zu dreimal anlegen.
        for versuch in range(3):
            try:
                zweite = tk.Tk()
                break
            except tk.TclError:
                if versuch == 2:
                    raise
        zweite.withdraw()
        zweite.after(10_000, lambda: None)
        self.assertEqual(1, len(zweite.__dict__.get(tk_nachlauf._ATTRIBUT, ())), "der offene Auftrag steht in der Buchfuehrung")
        zweite.destroy()                                   # ``Tk.destroy`` fuehrt ueber ``Misc.destroy``: kein Fehler, kein Nachlauf
        self.assertNotIn(tk_nachlauf._ATTRIBUT, zweite.__dict__, "die Buchfuehrung des zerstoerten Fensters ist weg")
        with self.assertRaises(tk.TclError):
            zweite.winfo_exists()                          # das zweite Wurzelfenster ist wirklich zerstoert
        _schleife(0.05)
        self.assertEqual([], _tcl_fehler())

    def test_ein_auftrag_der_vor_dem_eintragen_schon_lief_bleibt_nicht_in_der_buchfuehrung(self) -> None:
        """Ein Arbeitsfaden plant mit ``root.after(0, ...)``; der Hauptfaden fuehrt den Auftrag aus, bevor ``after`` zurueck ist."""
        tk_nachlauf.installieren()

        def sofort(self, _ms, func, *a, **k):              # wie der Hauptfaden: der Auftrag laeuft, bevor ``after`` die Kennung liefert
            func(*a, **k)
            return "after#1"

        widget = types.SimpleNamespace()
        with mock.patch.dict(tk_nachlauf._ORIGINAL, {"after": sofort}):
            self.assertEqual("after#1", tk_nachlauf._after(widget, 0, lambda: None))
        self.assertEqual(set(), widget.__dict__.get(tk_nachlauf._ATTRIBUT))

    def test_schlaf_ohne_funktion_bleibt_ein_schlaf(self) -> None:
        tk_nachlauf.installieren()
        self.assertIsNone(_WURZEL.after(1))

    def test_mehrfaches_installieren_umhuellt_nicht_doppelt(self) -> None:
        tk_nachlauf.installieren()
        erste = tk.Misc.after
        tk_nachlauf.installieren()
        self.assertIs(erste, tk.Misc.after)
        tk_nachlauf.entfernen()
        self.assertFalse(tk_nachlauf.ist_installiert())
        tk_nachlauf.installieren()

    def test_das_programm_installiert_den_schutz_vor_dem_ersten_fenster(self) -> None:
        # Der Programmstart steht im ``if __name__ == "__main__":``-Block am Ende der Datei.
        start = next(k for k in _baum().body if isinstance(k, ast.If) and "__main__" in ast.unparse(k.test))
        aufrufe = [(k.lineno, ast.unparse(k.func)) for k in ast.walk(start) if isinstance(k, ast.Call)]
        zeile_schutz = min(z for z, n in aufrufe if n == "tk_nachlauf.installieren")
        zeile_fenster = min(z for z, n in aufrufe if n == "_hauptfenster_anlegen")
        self.assertLess(zeile_schutz, zeile_fenster)


class JsLoaderAdresseTests(unittest.TestCase):
    """OB-2: Keine Beispieladresse als Vorgabe, und ohne Adresse wird nicht gesendet."""

    def test_keine_beispieladresse_mehr_im_js_loader(self) -> None:
        methode = _methode("_show_js_loader")
        konstanten = [k.value for k in ast.walk(methode) if isinstance(k, ast.Constant) and isinstance(k.value, str)]
        self.assertEqual([], [t for t in konstanten if "192.168.1.77" in t])

    def test_senden_ohne_adresse_wird_abgewiesen(self) -> None:
        methode = _methode("_show_js_loader")
        senden = next(k for k in ast.walk(methode) if isinstance(k, ast.FunctionDef) and k.name == "_send_path")
        quelle = ast.get_source_segment(Path(APP.__file__).read_text(encoding="utf-8"), senden) or ""
        pruefung = quelle.index("if not ip:")
        self.assertIn("jsloader.ip_fehlt", quelle[pruefung:pruefung + 200])
        self.assertLess(pruefung, quelle.index("_save_ip_ini()"), "erst pruefen, dann merken")
        self.assertLess(pruefung, quelle.index("connect(("), "erst pruefen, dann verbinden")

    def test_der_text_gibt_es_in_allen_sprachen(self) -> None:
        self.assertEqual(set(SPRACHEN), set(i18n.STRINGS["jsloader.ip_fehlt"]))
        for sprache in SPRACHEN:
            text = i18n.translate(sprache, "jsloader.ip_fehlt")
            self.assertTrue(text.startswith("[FEHLER]" if sprache == "de" else "[ERRO") or text.startswith("[ERR"), (sprache, text))
            self.assertFalse(text.endswith("\n"), "_log setzt den Zeilenumbruch selbst")


class StatuszeileTests(unittest.TestCase):
    """OB-4."""

    def test_die_statuszeile_der_konsolentafel_bricht_um(self) -> None:
        quelle = Path(APP.__file__).read_text(encoding="utf-8")
        beginn = quelle.index("tafel_status = tk.Label(tafel, textvariable=status_var")
        ausschnitt = quelle[beginn:beginn + 900]
        self.assertIn('tafel_status.bind("<Configure>"', ausschnitt)
        self.assertIn("wraplength=max(200, e.width - 8)", ausschnitt)


@unittest.skipUnless(_TK_DA, "ohne Anzeige kein Fenster")
class TclGlobaleTests(unittest.TestCase):
    """OB-6."""

    def _globale(self) -> int:
        return len(_WURZEL.tk.splitlist(_WURZEL.tk.eval("info globals")))

    def test_neu_messen_legt_keine_globalen_an(self) -> None:
        rahmen = tk.Frame(_WURZEL)
        self.addCleanup(rahmen.destroy)
        haken = APP.RunderHaken(rahmen, text="Quelle nach Erfolg loeschen", variable=tk.BooleanVar(master=rahmen),
                                font=("Segoe UI", 10))
        haken.pack()
        _WURZEL.update_idletasks()
        haken._groesse_setzen()                                    # das erste Mal legt die eigene Messvariable an
        vorher = self._globale()
        for _ in range(40):
            haken._groesse_setzen()
        self.assertEqual(vorher, self._globale(), "jedes Neumessen eines Hakens hinterliess eine globale Tcl-Variable")
        self.assertGreater(haken.winfo_reqwidth(), 20)

    def test_kein_checkbutton_ohne_variable_im_eigenen_code(self) -> None:
        """Wie die Messung selbst: jeder ``Checkbutton``/``Radiobutton`` im Programm hat eine ``variable`` (oder reicht ``**``-Optionen durch)."""
        ohne: list = []
        pakete = [Path(APP.__file__)] + sorted((PROJEKT / "ps5_validator").rglob("*.py"))
        for datei in pakete:
            for knoten in ast.walk(ast.parse(datei.read_text(encoding="utf-8"))):
                if not isinstance(knoten, ast.Call):
                    continue
                name = knoten.func.attr if isinstance(knoten.func, ast.Attribute) else getattr(knoten.func, "id", "")
                if name in ("Checkbutton", "Radiobutton"):
                    kw = {k.arg for k in knoten.keywords}
                    if "variable" not in kw and None not in kw:
                        ohne.append("%s:%d" % (datei.name, knoten.lineno))
        self.assertEqual([], ohne)


if __name__ == "__main__":
    unittest.main()
