"""Regressionstest: Protokollspiegelung im CLI-Modus darf nie abbrechen.

Gefunden beim Durchtesten aller Aufgaben: Leitet man die Ausgabe des
CLI-Modus in eine Datei um, wählt Windows dafür die Codepage der Konsole
(meist cp1252). Eine Protokollzeile mit „→" – etwa die Größenangabe
„618.4 MB → ~347.6 MB" – löste dort einen UnicodeEncodeError aus. Der schlug
bis in den Aufgaben-Thread durch und beendete die Konvertierung als
„Unerwarteter Fehler", obwohl die Arbeit bereits fertig war.

Zwei Ebenen sichern das ab:
  1. `_prepare_cli_streams()` stellt stdout/stderr auf UTF-8 um.
  2. `_append_to_log()` fängt Kodierfehler zusätzlich ab und ersetzt die
     Zeichen, statt die Aufgabe scheitern zu lassen.
"""
from __future__ import annotations

import io
import sys
import unittest
from pathlib import Path

PROJEKT = Path(__file__).resolve().parent.parent
if str(PROJEKT) not in sys.path:
    sys.path.insert(0, str(PROJEKT))

from PS5ImageConverter_Pro_FINAL_revised import PS5ConverterGUI, _prepare_cli_streams

PFEIL_ZEILE = "618.4 MB → ~347.6 MB\n"


class _Root:
    """Minimaler Ersatz für das Tk-Fenster."""

    @staticmethod
    def after(*_args, **_kwargs) -> None:
        return None


def _gui_im_cli_modus() -> PS5ConverterGUI:
    gui = PS5ConverterGUI.__new__(PS5ConverterGUI)
    gui._cli_mode = True
    gui._cli_quiet = False
    gui._clean_log_text = lambda text: text
    gui.root = _Root()
    return gui


class CliProtokollTests(unittest.TestCase):
    def setUp(self) -> None:
        self._stdout = sys.stdout

    def tearDown(self) -> None:
        sys.stdout = self._stdout

    def _mit_kodierung(self, kodierung: str, fehlerbehandlung: str = "strict") -> io.BytesIO:
        puffer = io.BytesIO()
        sys.stdout = io.TextIOWrapper(puffer, encoding=kodierung, errors=fehlerbehandlung, newline="")
        return puffer

    def test_pfeil_bricht_cp1252_ausgabe_nicht_ab(self):
        """Der eigentliche Fehlerfall: umgeleitete Ausgabe unter Windows."""
        puffer = self._mit_kodierung("cp1252")
        gui = _gui_im_cli_modus()
        gui._append_to_log(PFEIL_ZEILE)          # darf nicht werfen
        sys.stdout.flush()
        ausgabe = puffer.getvalue().decode("cp1252")
        self.assertIn("618.4 MB", ausgabe)
        self.assertIn("347.6 MB", ausgabe)

    def test_utf8_erhaelt_das_zeichen(self):
        puffer = self._mit_kodierung("utf-8")
        gui = _gui_im_cli_modus()
        gui._append_to_log(PFEIL_ZEILE)
        sys.stdout.flush()
        self.assertIn("→", puffer.getvalue().decode("utf-8"))

    def test_ascii_ausgabe_bricht_nicht_ab(self):
        """Auch die engste Kodierung darf die Aufgabe nicht scheitern lassen."""
        puffer = self._mit_kodierung("ascii")
        gui = _gui_im_cli_modus()
        gui._append_to_log("Fortschritt: 50 % → fertig\n")
        sys.stdout.flush()
        self.assertIn("Fortschritt", puffer.getvalue().decode("ascii", errors="replace"))

    def test_stille_gibt_gar_nichts_aus(self):
        puffer = self._mit_kodierung("cp1252")
        gui = _gui_im_cli_modus()
        gui._cli_quiet = True
        gui._append_to_log(PFEIL_ZEILE)
        sys.stdout.flush()
        self.assertEqual(puffer.getvalue(), b"")

    def test_stroeme_werden_auf_utf8_gestellt(self):
        puffer = self._mit_kodierung("cp1252")
        _prepare_cli_streams()
        self.assertEqual(sys.stdout.encoding.lower().replace("-", ""), "utf8")
        gui = _gui_im_cli_modus()
        gui._append_to_log(PFEIL_ZEILE)
        sys.stdout.flush()
        self.assertIn("→", puffer.getvalue().decode("utf-8"))


class RechtepruefungTests(unittest.TestCase):
    """Ohne Administratorrechte darf der CLI-Modus keinen Erfolg melden.

    Gemessen am 22.08.2026: Ein Aufruf wie
    ``--cli --task 3 --source ... --dest ...`` beendete sich unter Windows
    ohne erhoehte Rechte mit **Rueckgabe 0**, ohne irgendetwas getan zu
    haben. Das Programm ruft dort ShellExecuteW mit "runas" auf; der
    abgekoppelte Prozess kann seine Ausgabe und seinen Rueckgabewert nicht
    an den Aufrufer zurueckgeben, und ein Skript hielt die Aufgabe fuer
    erledigt.

    Der Zweig laesst sich hier nicht ausfuehren - er haengt an
    ``_is_admin()`` und beendet den Prozess. Geprueft wird deshalb der
    Quelltext an genau dieser Stelle.
    """

    @classmethod
    def setUpClass(cls) -> None:
        cls.quelltext = (PROJEKT / "PS5ImageConverter_Pro_FINAL_revised.py").read_text(
            encoding="utf-8")

    def _rechteblock(self) -> str:
        anfang = self.quelltext.index("    if sys.platform == \"win32\" and not _is_admin():")
        ende = self.quelltext.index("sys.exit(0)", anfang) + len("sys.exit(0)")
        return self.quelltext[anfang:ende]

    def test_der_cli_modus_wird_vorher_abgefangen(self) -> None:
        block = self._rechteblock()
        self.assertIn('if "--cli" in sys.argv[1:]:', block,
                      "Der CLI-Modus laeuft wieder in die Neustartlogik.")
        # Die Abfrage muss VOR dem Neustart stehen, sonst ist sie wirkungslos.
        self.assertLess(block.index('if "--cli"'), block.index("_request_elevation()"),
                        "Die CLI-Abfrage steht hinter dem Neustart.")

    def test_der_rueckgabewert_ist_nicht_null(self) -> None:
        block = self._rechteblock()
        cli_teil = block[block.index('if "--cli"'):block.index("_request_elevation()")]
        self.assertIn("sys.exit(3)", cli_teil)
        self.assertNotIn("sys.exit(0)", cli_teil,
                         "Der stille Erfolg ist zurueck.")

    def test_die_meldung_sagt_was_zu_tun_ist(self) -> None:
        cli_teil = self._rechteblock()
        self.assertIn("[FEHLER]", cli_teil)
        self.assertIn("Administrator", cli_teil)

    def test_die_stroeme_stehen_vor_der_meldung(self) -> None:
        """Sonst scheitert der Umlaut, sobald jemand umleitet.

        Genau dafuer gibt es _prepare_cli_streams - die Meldung erscheint
        aber, bevor _run_cli sie sonst aufruft.
        """
        cli_teil = self._rechteblock()
        self.assertIn("_prepare_cli_streams()", cli_teil)
        self.assertLess(cli_teil.index("_prepare_cli_streams()"),
                        cli_teil.index("[FEHLER]"))

    def test_eine_gescheiterte_erhoehung_endet_nicht_stumm_mit_null(self) -> None:
        """Gesamtpruefung 01.12.2026 (T8): ShellExecuteW wirft nicht, es meldet ein Scheitern (auch die abgelehnte
        UAC-Abfrage) mit einem Wert <= 32. Der wurde nicht gelesen - das Programm endete ohne Wort mit 0."""
        import ctypes  # noqa: PLC0415
        from unittest import mock  # noqa: PLC0415
        import PS5ImageConverter_Pro_FINAL_revised as APP  # noqa: PLC0415
        if not hasattr(ctypes, "windll"):
            self.skipTest("nur unter Windows")
        for rueckgabe, erwartet, gemeldet in ((5, False, 1), (0, False, 1), (42, True, 0)):
            with self.subTest(rueckgabe=rueckgabe), \
                    mock.patch.object(ctypes.windll.shell32, "ShellExecuteW", return_value=rueckgabe), \
                    mock.patch("tkinter.Tk"), \
                    mock.patch("tkinter.messagebox.showerror") as fehler:
                self.assertIs(erwartet, APP._request_elevation())
                self.assertEqual(gemeldet, fehler.call_count)
        block = self._rechteblock()
        self.assertIn("if not _request_elevation():", block)
        self.assertIn("sys.exit(1)", block[block.index("if not _request_elevation():"):])


class HilfeTests(unittest.TestCase):
    """``--help`` und ``--version`` brauchen weder Rechte noch Fenster.

    Bis zum 17.12.2026 kannte der Startblock beides nicht: ``--help`` loeste die UAC-Abfrage aus und oeffnete das Programm.
    Nie als eigener Prozess pruefen - scheiterte die Korrektur, ginge beim Anwender genau dieses Fenster auf.
    """

    def _ausgabe(self, *argumente: str) -> str:
        import contextlib  # noqa: PLC0415
        import PS5ImageConverter_Pro_FINAL_revised as APP  # noqa: PLC0415
        puffer = io.StringIO()
        with contextlib.redirect_stdout(puffer):
            self.assertEqual(0, APP._hilfe_oder_fassung(list(argumente)))
        return puffer.getvalue()

    def test_die_hilfe_nennt_die_schalter(self) -> None:
        for argumente in (("--help",), ("-h",), ("--cli", "--help")):
            with self.subTest(argumente=argumente):
                text = self._ausgabe(*argumente)
                for schalter in ("--cli", "--task", "--source", "--doktor", "--werkzeuge-pruefen", "--anzeige-diagnose", "--version"):
                    self.assertIn(schalter, text)

    def test_die_fassung_steht_allein(self) -> None:
        import PS5ImageConverter_Pro_FINAL_revised as APP  # noqa: PLC0415
        self.assertEqual("PS5 Dump & Image Converter %s" % APP.APP_VERSION, self._ausgabe("--version").strip())

    def test_beides_steht_vor_rechten_lizenz_und_fenster(self) -> None:
        quelltext = (PROJEKT / "PS5ImageConverter_Pro_FINAL_revised.py").read_text(encoding="utf-8")
        start = quelltext[quelltext.index('if __name__ == "__main__":'):]
        hilfe = start.index("sys.exit(_hilfe_oder_fassung(sys.argv[1:]))")
        for danach in ("= _register_license_runtime()", "not _is_admin()", "_hauptfenster_anlegen()"):
            self.assertLess(hilfe, start.index(danach), danach)
        for davor in ("_run_ps4_subcommand(sys.argv", "wee_tools.SELBSTAUFRUF"):
            self.assertLess(start.index(davor), hilfe, "die internen Modi haben eigene Schalter: " + davor)


class CliRueckfragenTests(unittest.TestCase):
    """Jede Rueckfrage des Systems, die das Programm stellt, bekommt im CLI-Modus eine Antwort.

    Gemessen am 03.11.2026 (Matrixlauf der Aufgaben 1-8): ``--cli --task 1 --yes`` mit einem Dump, der
    Preflight-Warnungen ausloeste, blieb stehen. ``_launch_task`` fragt dann mit ``messagebox.askokcancel``; ``_run_cli``
    ersetzte aber nur askyesno/askquestion/showerror/showwarning/showinfo. Der echte Dialog blieb ohne sichtbares Fenster
    offen, und der Lauf wartete fuer immer (im Skript ohne jede Meldung).
    """

    @classmethod
    def setUpClass(cls) -> None:
        import ast  # noqa: PLC0415
        baum = ast.parse((PROJEKT / "PS5ImageConverter_Pro_FINAL_revised.py").read_text(encoding="utf-8"))
        cls.baum = baum
        cls.run_cli = next(k for k in baum.body if isinstance(k, ast.FunctionDef) and k.name == "_run_cli")

    @staticmethod
    def _messagebox_namen(knoten) -> set:
        import ast  # noqa: PLC0415
        return {n.attr for n in ast.walk(knoten) if isinstance(n, ast.Attribute)
                and isinstance(n.value, ast.Name) and n.value.id == "messagebox"}

    def _ersetzt(self) -> set:
        import ast  # noqa: PLC0415
        namen = set()
        for k in ast.walk(self.run_cli):
            if isinstance(k, ast.Assign):
                for ziel in k.targets:
                    if (isinstance(ziel, ast.Attribute) and isinstance(ziel.value, ast.Name)
                            and ziel.value.id == "messagebox"):
                        namen.add(ziel.attr)
        return namen

    def test_jede_benutzte_rueckfrage_wird_im_cli_modus_ersetzt(self) -> None:
        benutzt = {n for n in self._messagebox_namen(self.baum) if n.startswith("ask")}
        self.assertGreaterEqual(len(benutzt), 3, "der Syntaxbaum zeigt die benutzten Funktionen nicht mehr")
        self.assertEqual(set(), benutzt - self._ersetzt(),
                         "Diese messagebox-Funktionen sind im CLI-Modus nicht ersetzt - der Lauf wuerde an einem "
                         "unsichtbaren Dialog haengen bleiben")

    def test_gegenprobe_der_alte_stand_faellt_auf(self) -> None:
        """Mit dem Stand vor der Korrektur (ohne askokcancel) schluege der Waechter an."""
        benutzt = {n for n in self._messagebox_namen(self.baum) if n.startswith("ask")}
        alt = self._ersetzt() - {"askokcancel", "askyesnocancel", "askretrycancel"}
        self.assertIn("askokcancel", benutzt - alt)

    @staticmethod
    def _fragen(art: str, yes: bool, *args, **kwargs) -> tuple[object, str]:
        from contextlib import redirect_stdout  # noqa: PLC0415

        from PS5ImageConverter_Pro_FINAL_revised import _cli_rueckfrage  # noqa: PLC0415
        puffer = io.StringIO()
        with redirect_stdout(puffer):
            antwort = _cli_rueckfrage(art, yes)(*args, **kwargs)
        return antwort, puffer.getvalue()

    def test_ohne_zusage_gilt_nie_weiter(self) -> None:
        """Ohne --yes antworten die Ersatzfunktionen mit Nein/Abbrechen, nie mit Weiter; eine Wiederholung nie."""
        erwartet = {"askyesno": (True, False), "askquestion": ("yes", "no"), "askokcancel": (True, False),
                    "askyesnocancel": (True, None), "askretrycancel": (False, False)}
        for art, (mit, ohne) in erwartet.items():
            with self.subTest(art=art):
                self.assertEqual(mit, self._fragen(art, True, "Titel", "Frage?")[0])
                self.assertEqual(ohne, self._fragen(art, False, "Titel", "Frage?")[0])
        self.assertEqual(set(erwartet), self._ersetzt() & set(erwartet), "jede Art ist in _run_cli ersetzt")

    def test_frage_und_antwort_stehen_in_der_ausgabe(self) -> None:
        """Gemessen 15.12.2026: Ein Paketbau ohne --yes endete mit Rueckgabe 1 ohne jeden Grund - die Vorpruefung hatte wegen
        wenig freiem Arbeitsspeicher "Trotzdem fortfahren?" gefragt, und die Befehlszeile antwortete still mit Abbrechen."""
        frage = "Es wurden Risiken erkannt:\n\n- Es sind nur noch 691.2 MB Arbeitsspeicher frei.\n\nTrotzdem fortfahren?"
        antwort, ausgabe = self._fragen("askokcancel", False, "Preflight-Warnungen", frage, parent=None)
        self.assertFalse(antwort)
        self.assertIn("[FRAGE] Preflight-Warnungen: " + frage, ausgabe)
        self.assertIn("[ANTWORT] Abbrechen (ohne --yes", ausgabe)
        self.assertIn("[ANTWORT] OK (--yes)", self._fragen("askokcancel", True, "T", "F")[1])
        self.assertIn("[ANTWORT] Ja (--yes)", self._fragen("askyesno", True, title="T", message="F")[1])
        self.assertIn("Zusatz", self._fragen("askyesno", False, "T", "F", detail="Zusatz")[1], "detail= steht mit drin")
        self.assertIn("Wiederholung gibt es", self._fragen("askretrycancel", True, "T", "F")[1])

    def test_die_befehlszeile_sendet_nie_an_die_konsole(self) -> None:
        """Pruefung 16.12.2026: Der im Fenster gespeicherte Haken "Ergebnis an PS5 senden" galt auch fuer ``--cli``. ``--yes``
        bestaetigte die Frage und das Senden begann; eine Sammelkonvertierung oeffnete ein Auswahlfenster ohne Zuschauer."""
        from types import SimpleNamespace  # noqa: PLC0415
        for cli, erwartet in ((False, True), (True, False)):
            with self.subTest(cli=cli):
                app = SimpleNamespace(_cli_mode=cli, _interner_lauf=lambda: False,
                                      senden_nach_erfolg_var=SimpleNamespace(get=lambda: True))
                self.assertIs(erwartet, PS5ConverterGUI._senden_nach_erfolg_enabled(app))


if __name__ == "__main__":
    unittest.main(verbosity=2)
