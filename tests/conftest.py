# -*- coding: utf-8 -*-
"""Gemeinsame pytest-Einstellungen der Testreihe: nach jeder Testklasse aufraeumen.

Im Volllauf vom 19.09.2026 wuchs der pytest-Prozess auf 6,5 GB privaten
Speicher, frei blieben zuletzt 25 MB; im Lauf davor scheiterte der Aufbau von
``test_werkzeugfeinheiten`` mit ``MemoryError`` - zweimal sogar als
scheinbares ``SyntaxError: invalid syntax`` in einer gueltigen Zeile. Zwei
Dinge blieben bis zum Laufende liegen, weil Klassen so lange leben wie der
Lauf:

**Syntaxbaeume.** Rund zwanzig Klassen parsen das Hauptmodul in
``setUpClass`` (``cls.baum = ast.parse(...)``). Ein Baum belegt rund 80 MB
(2,8 MB Quelltext, 266.898 Knoten). Freigegeben werden Klassenattribute, die
ein ``ast.AST`` sind. Danach: Spitze 4,0 statt 6,5 GB.

**Programmfenster.** Klassen legen ein ganzes ``PS5ConverterGUI`` an
(``cls.app``) - ``test_platzpruefung`` fuenf, ``test_fensterlayout`` sieben;
je Datei zuletzt +544 bzw. +562 MB. Die Referenz loszulassen genuegt nicht:
Gemessen blieb das Fenster am Leben, gehalten von der Tk-Wurzel
(``report_callback_exception`` zeigt auf eine seiner Methoden) und von den
Tcl-Befehlen seiner Variablen (``trace_add``). Abgebaut wird deshalb, was
seit Beginn der Klasse an der Wurzel dazukam - Zeitgeber, Kindfenster,
Bindungen, Tcl-Befehle, Bilder, Fehlermelder, Schliessen-Handler - und die
Befehle der Variablen des Fensters. Gemessen: danach lebt kein Fenster mehr,
der Speicher faellt auf den Ausgangswert (drei Runden: +5 statt +73 MB).

Die Tk-Wurzel selbst bleibt stehen - eine Wurzel je Prozess, nie zerstoeren
(sonst kippt Tcl, siehe ``pruefumgebung``). Abgebaut wird nur bei Klassen,
die selbst ein Programmfenster als Attribut halten; ein modulweit geteiltes
Fenster (``test_debuglauf_befunde._app``) bleibt unberuehrt.

**Dialogfenster.** Kein Test darf ein echtes, modales Fenster oeffnen - es
haelt den ganzen Lauf an (``_keine_echten_dialoge``, seit 24.09.2026).
"""
from __future__ import annotations

import ast
import gc
import importlib
import logging
import os
import sys

import pytest

import pruefumgebung

# Kein Testlauf schreibt in den Einstellungsordner des Anwenders. Viele
# Testdateien lenken selbst um (pruefumgebung.umlenken), etliche aber nicht -
# wer eine davon einzeln startete, ohne PS5CONV_KONFIGORDNER zu setzen,
# veraenderte %APPDATA%\PS5ImageConverterPro\paths.json (Durchsicht vom
# 23.09.2026, B-1). Hier, vor dem Laden jeder Testdatei, gilt deshalb ein
# eigener Ordner - es sei denn, der Aufrufer hat schon einen gesetzt.
if not os.environ.get(pruefumgebung.UMGEBUNGSNAME):
    pruefumgebung.umlenken("conftest")

# Ebenso der Standard-Arbeitsordner: Seit v1.9.79 ist das unter Windows "Temp - Dump-Image Converter" im Wurzelverzeichnis
# des Systemlaufwerks. Die Testreihe soll dort nichts anlegen - auch nicht, wenn der Aufrufer nur
# PS5CONV_KONFIGORDNER gesetzt hat (dann lief umlenken() oben nicht).
pruefumgebung.arbeitsordner_umlenken()

# Dieselbe DPI-Einstellung wie das Programm (Kopf des Hauptmoduls) - und zwar
# bevor irgendeine Testdatei ihre Tk-Wurzel anlegt. Tk uebernimmt die
# Aufloesung beim Anlegen der Wurzel: Kam eine Testdatei ohne Import des
# Hauptmoduls zuerst dran, hatte die gemeinsame Wurzel 96 statt 120 dpi
# ("tk scaling" 1.3346 statt 1.6683). Messungen, die auf 125 % umrechnen,
# lagen dann je nach Reihenfolge daneben - am 25.09.2026 der Hoehentest der
# ActRemoteLink-Seite: 719 px, allein gelaufen unter 700.
if os.name == "nt":
    import ctypes
    try:
        ctypes.windll.shcore.SetProcessDpiAwareness(2)
    except Exception:  # noqa: BLE001 - aeltere Windows-Fassungen
        try:
            ctypes.windll.user32.SetProcessDPIAware()
        except Exception:  # noqa: BLE001
            pass

#: SEM_FAILCRITICALERRORS | SEM_NOGPFAULTERRORBOX: Windows zeigt keine Fehlerfenster fuer diesen Prozess und seine Kinder.
WINDOWS_FEHLERMODUS = 0x0001 | 0x0002

# Startet ein Test eine Datei, die kein Programm ist (absichtlich kaputtes Werkzeug), fragt Windows mit Fehlermodus 0 in
# einem Meldungsfenster nach ("16-Bit-Anwendung", NtVdm64RaiseInvalid16BitError) und CreateProcess kehrt erst nach dem
# Wegklicken zurueck. Im unsichtbaren, erhoehten Volllauf (Start-Process -Verb RunAs erbt Modus 0) sieht das Fenster
# niemand: Am 12.12.2026 hing test_gp5_runde4 ... test_entpacken neun Stunden darin. Mit SEM_FAILCRITICALERRORS kommt
# derselbe Start nach 0,04 s mit WinError 216 zurueck (gemessen in beide Richtungen). Den bestehenden Modus behalten.
if os.name == "nt":
    try:
        _k32 = ctypes.windll.kernel32
        _k32.SetErrorMode(_k32.GetErrorMode() | WINDOWS_FEHLERMODUS)
    except Exception:  # noqa: BLE001 - ohne kernel32-Zugriff bleibt es beim geerbten Modus
        pass

try:
    import tkinter as tk
except ImportError:  # pragma: no cover - ohne Tk gibt es keine Fenster
    tk = None  # type: ignore[assignment]

#: Misst die Reihe mit einer anderen Anzeigeskalierung als der dieses Rechners (Tk: 1.3333 = 100 %, 1.6683 = 125 %). Seit dem
#: 16.12.2026 laeuft Windows hier mit 100 %; viele Pixelmasse stammen von 125 %.
SKALIERUNG_NAME = "PS5CONV_TEST_SKALIERUNG"
if tk is not None and os.environ.get(SKALIERUNG_NAME):
    _tk_anlegen = tk.Tk.__init__

    def _tk_mit_skalierung(self, *args, **kwargs) -> None:
        _tk_anlegen(self, *args, **kwargs)
        self.tk.call("tk", "scaling", float(os.environ[SKALIERUNG_NAME]))

    tk.Tk.__init__ = _tk_mit_skalierung

logger = logging.getLogger(__name__)

#: Bindungsziele, die ein Programmfenster setzt - nach dem Abbau wie vorher.
_TK_ZIELE = ("all", "Text", "Entry", "TEntry", "Canvas", "Listbox", "TCombobox",
             "Treeview", "Button", "Label", "Frame", "Toplevel", "Scrollbar")
#: So heisst die Klasse des Programmfensters - in jeder Ladeweise gleich.
_FENSTERKLASSE = "PS5ConverterGUI"


@pytest.fixture(autouse=True, scope="class")
def _syntaxbaeume_freigeben(request: pytest.FixtureRequest):
    """Nach der letzten Pruefung einer Klasse: ihre Syntaxbaeume loslassen."""
    yield
    klasse = request.cls
    if klasse is None:
        return
    for name, wert in list(vars(klasse).items()):
        if isinstance(wert, ast.AST):
            delattr(klasse, name)


@pytest.fixture(autouse=True, scope="class")
def _gespeicherte_sprache_vergessen():
    """Vor jeder Testklasse: Eine Sprache, die ein frueherer Test gespeichert hat, gilt nicht mehr.

    Siehe :func:`pruefumgebung.gespeicherte_sprache_vergessen` (Befund vom 14.11.2026). Laeuft vor ``setUpClass``, wo die Fenster
    gebaut werden, und nach ``setUpModule``, das den Einstellungsordner einer Datei festlegt.
    """
    try:
        pruefumgebung.gespeicherte_sprache_vergessen()
    except Exception as exc:  # noqa: BLE001 - die Aufraeumhilfe darf keinen Test verhindern
        logger.debug("Gespeicherte Sprache nicht entfernbar: %s", exc)
    yield


def _tk_stand(wurzel) -> dict:
    """Was an der Wurzel haengt - zum Zuruecksetzen nach der Klasse."""
    ziele = _TK_ZIELE + (str(wurzel),)
    return {
        "after": set(wurzel.tk.splitlist(wurzel.tk.call("after", "info"))),
        "kinder": set(wurzel.winfo_children()),
        "bind": {z: {s: wurzel.tk.call("bind", z, s)
                     for s in wurzel.tk.splitlist(wurzel.tk.call("bind", z))}
                 for z in ziele},
        "befehle": set(getattr(wurzel, "_tclCommands", None) or []),
        "bilder": set(wurzel.image_names()),
        "melder": wurzel.__dict__.get("report_callback_exception"),
        "schliessen": wurzel.protocol("WM_DELETE_WINDOW"),
    }


def _ablage_abbauen(wurzel) -> None:
    """Nimmt die Ablage als Administrator (``ablegen_admin``) von der Wurzel: Fensterprozeduren zurueck, Aufschub beenden.

    Volllauf als Administrator, 19.12.2026: Das Zuruecksetzen bricht alle neuen Zeitgeber ab, auch den Abholtakt der Ablage
    (er plant sich alle 100 ms mit neuer Kennung neu). Blieb die Wurzel trotzdem zum Aufschub angemeldet, wartete danach jeder
    Finalizer von Bild, Variable und Schrift fuer immer - nach rund 6000 Tests waren die 10.000 GDI-Objekte von Windows
    verbraucht, Tk brach in ``create_image`` mit 0x80000003 ab (``test_gp5_runde11``), und ``test_fenster_leck`` schlug
    vorher dreimal fehl. Ohne Adminrechte haengt die Ablage nicht ein, dort aendert sich nichts.
    """
    ablegen_admin = sys.modules.get("ps5_validator.utils.ablegen_admin")
    if ablegen_admin is None:
        return
    zustand = getattr(wurzel, "_ablegen_admin_zustand", None)
    if zustand is not None and sys.platform == "win32":
        # Erst die alten Prozeduren zurueck - danach darf ein Finalizer wieder ueberall Tcl rufen.
        import ctypes
        user32 = ctypes.windll.user32
        user32.SetWindowLongPtrW.restype = ctypes.c_void_p
        user32.SetWindowLongPtrW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_void_p]
        for hwnd, alt in zustand["alte"].items():
            user32.SetWindowLongPtrW(hwnd, ablegen_admin.GWL_WNDPROC, alt)
        del wurzel._ablegen_admin_zustand
    if id(wurzel) in ablegen_admin._Aufschub.wurzeln or id(wurzel) in ablegen_admin._Aufschub.nur_fremde:
        ablegen_admin.aufschub_beenden(wurzel)          # fuehrt das Wartende aus, danach gilt wieder der sofortige Weg
    ablegen_admin._Aufschub.gebunden.discard(id(wurzel))   # die <Destroy>-Bindung nimmt das Zuruecksetzen unten mit


def _wurzel_zuruecksetzen(wurzel, vorher: dict) -> None:
    """Nimmt zurueck, was seit ``vorher`` an der Wurzel dazukam."""
    _ablage_abbauen(wurzel)
    # Nur den Zeitgeber abbrechen (``after cancel``), den Tcl-Befehl dahinter NICHT loeschen: ``Misc.after_cancel`` loescht ihn
    # auch dann, wenn er einem Kind-Widget gehoert (``widget.after``) - dessen ``destroy()`` loescht ihn danach ein zweites Mal
    # und wirft "can't delete Tcl command", der Abbau bricht mitten im Baum ab, ein Canvas samt Rueckruf bleibt stehen und haelt
    # das Programmfenster fest (Volllauf 16.11.2026: ``content_area.after``). Befehle der Wurzel raeumt die Schleife unten ab,
    # die der Kinder deren ``destroy()``.
    for job in set(wurzel.tk.splitlist(wurzel.tk.call("after", "info"))) - vorher["after"]:
        try:
            wurzel.tk.call("after", "cancel", job)
        except tk.TclError:
            pass
    for kind in list(wurzel.winfo_children()):
        if kind not in vorher["kinder"]:
            try:
                kind.destroy()
            except tk.TclError:
                pass
    for ziel, alt in vorher["bind"].items():
        for seq in wurzel.tk.splitlist(wurzel.tk.call("bind", ziel)):
            if alt.get(seq) != wurzel.tk.call("bind", ziel, seq):
                wurzel.tk.call("bind", ziel, seq, alt.get(seq, ""))
    try:
        wurzel.tk.call("wm", "protocol", wurzel._w, "WM_DELETE_WINDOW",
                       vorher["schliessen"] or "")
    except tk.TclError:
        pass
    for name in list(getattr(wurzel, "_tclCommands", None) or []):
        if name not in vorher["befehle"]:
            try:
                wurzel.deletecommand(name)
            except tk.TclError:
                pass
    for bild in set(wurzel.image_names()) - vorher["bilder"]:
        try:
            wurzel.tk.call("image", "delete", bild)
        except tk.TclError:
            pass
    if vorher["melder"] is None:
        wurzel.__dict__.pop("report_callback_exception", None)
    else:
        wurzel.report_callback_exception = vorher["melder"]


def _variablen(obj, tiefe: int = 2, gesehen: "set | None" = None):
    """Die Tk-Variablen eines Fensters: Attribute, Listen und Woerterbuecher darin."""
    gesehen = gesehen if gesehen is not None else set()
    if id(obj) in gesehen or tiefe < 0:
        return
    gesehen.add(id(obj))
    if isinstance(obj, tk.Variable):
        yield obj
        return
    if isinstance(obj, dict):
        werte = list(obj.values())
    elif isinstance(obj, (list, tuple, set)):
        werte = list(obj)
    elif hasattr(obj, "__dict__") and not isinstance(obj, (type, tk.Misc)):
        werte = list(vars(obj).values())
    else:
        return
    for wert in werte:
        yield from _variablen(wert, tiefe - 1, gesehen)


def _variablen_loesen(fenster) -> None:
    """Loescht die Tcl-Befehle (trace_add) der Variablen - sie halten Methoden fest."""
    for var in _variablen(vars(fenster)):
        for name in list(var._tclCommands or []):
            try:
                var._tk.deletecommand(name)
            except tk.TclError:
                pass
        var._tclCommands = None


@pytest.fixture(autouse=True, scope="class")
def _programmfenster_abbauen(request: pytest.FixtureRequest):
    """Nach der letzten Pruefung einer Klasse: ihr Programmfenster abbauen."""
    wurzel = getattr(tk, "_default_root", None) if tk is not None else None
    vorher = None
    if wurzel is not None:
        try:
            vorher = _tk_stand(wurzel)
        except tk.TclError as exc:
            logger.debug("Tk-Stand nicht lesbar: %s", exc)
    yield
    klasse = request.cls
    if klasse is None or vorher is None or tk._default_root is not wurzel:
        return
    fenster = [(name, wert) for name, wert in list(vars(klasse).items())
               if type(wert).__name__ == _FENSTERKLASSE]
    if not fenster:
        return  # Fenster, die pro Test entstehen, raeumt ``_wurzel_nach_der_datei_zuruecksetzen`` ab
    try:
        _wurzel_zuruecksetzen(wurzel, vorher)
        for _name, app in fenster:
            _variablen_loesen(app)
    except Exception as exc:  # noqa: BLE001 - Aufraeumen darf keinen Test kippen
        logger.warning("Programmfenster von %s nicht vollstaendig abgebaut: %s",
                       klasse.__name__, exc)
    for name, _app in fenster:
        delattr(klasse, name)
    gc.collect()


@pytest.fixture(autouse=True, scope="module")
def _wurzel_nach_der_datei_zuruecksetzen():
    """Nach der letzten Pruefung einer Datei: alles abbauen, was seitdem an der Wurzel dazukam.

    Viele Tests bauen ihr Programmfenster pro Test (``setUp`` oder im Test selbst) oder teilen eines auf Modulebene ueber
    mehrere Klassen (``_INSTANZ`` in ``test_debuglauf_befunde``). ``_programmfenster_abbauen`` erfasst nur ``cls.app``;
    alles andere blieb samt Bildern an der gemeinsamen Wurzel haengen - im Volllauf in einem Prozess zuletzt 152 Fenster
    und 1470 Bilder, bis die GDI-Grenze von 10.000 Handles je Prozess erreicht war und Tk mit 0x80000003 abbrach (Volllauf
    11.12.2026 in ``test_umbeschriften``, nachgemessen mit GetGuiResources). Nach jeder Klasse zurueckzusetzen geht nicht:
    das zerstoert das Fenster, das sich die Klassen einer Datei teilen. Kein Hilfsmodul teilt ein Tk-Fenster ueber
    Dateigrenzen.
    """
    wurzel = getattr(tk, "_default_root", None) if tk is not None else None
    vorher = None
    if wurzel is not None:
        try:
            vorher = _tk_stand(wurzel)
        except tk.TclError as exc:
            logger.debug("Tk-Stand nicht lesbar: %s", exc)
    yield
    jetzt = getattr(tk, "_default_root", None) if tk is not None else None
    if jetzt is None:
        return
    if jetzt is not wurzel or vorher is None:
        # Die Datei hat die Wurzel erst in einem Test gebaut: nur ihre Fenster und Zeitgeber abbauen. Bilder und Bindungen
        # bleiben - darunter waeren auch die, die Tk und ttk beim Anlegen der Wurzel selbst setzen.
        wurzel = jetzt
        try:
            vorher = _tk_stand(wurzel)
        except tk.TclError:
            return
        vorher["kinder"] = set()
        vorher["after"] = set()
    try:
        _wurzel_zuruecksetzen(wurzel, vorher)
    except Exception as exc:  # noqa: BLE001 - Aufraeumen darf keinen Test kippen
        logger.warning("Wurzel nach der Datei nicht vollstaendig zurueckgesetzt: %s", exc)
    gc.collect()


#: Die modalen Tk-Dialoge. Oeffnet ein Test einen davon wirklich, wartet das
#: Fenster auf einen Klick, den niemand gibt - und mit ihm der ganze Lauf.
_DIALOGE = {
    "tkinter.messagebox": ("showinfo", "showwarning", "showerror", "askquestion",
                           "askokcancel", "askyesno", "askyesnocancel",
                           "askretrycancel"),
    "tkinter.filedialog": ("askopenfilename", "askopenfilenames",
                           "asksaveasfilename", "askdirectory", "askopenfile",
                           "askopenfiles", "asksaveasfile"),
    "tkinter.simpledialog": ("askstring", "askinteger", "askfloat"),
}


#: Die Dialoge, wie tkinter sie mitbringt - festgehalten beim Laden dieser
#: Datei, bevor ein Test etwas ersetzt.
_ORIGINALE: dict = {}
for _modulname, _namen in _DIALOGE.items():
    try:
        _modul = importlib.import_module(_modulname)
    except ImportError:  # pragma: no cover - ohne Tk gibt es keine Dialoge
        continue
    for _name in _namen:
        if hasattr(_modul, _name):
            _ORIGINALE[(_modulname, _name)] = getattr(_modul, _name)


class EchterDialogImTest(AssertionError):
    """Ein Test hat ein echtes, modales Fenster geoeffnet."""


def _dialogsperre(name: str, geoeffnet: list):
    def _dialog(*args, **kwargs):
        titel = kwargs.get("title", args[0] if args else "")
        eintrag = "%s(%r)" % (name, titel)
        geoeffnet.append(eintrag)
        raise EchterDialogImTest("Echter Dialog im Test: " + eintrag)
    return _dialog


def _auswahlsperre(geoeffnet: list):
    """Die Sperre fuer ``PS5ConverterGUI._auswahl_dialog`` (ein Auswahlfenster mit Knoepfen, kein tkinter-Dialog)."""
    def _auswahl_sperre(self, titel="", *args, **kwargs):
        eintrag = "PS5ConverterGUI._auswahl_dialog(%r)" % (titel,)
        geoeffnet.append(eintrag)
        raise EchterDialogImTest("Echter Dialog im Test: " + eintrag)
    return _auswahl_sperre


@pytest.fixture(autouse=True)
def _keine_echten_dialoge(monkeypatch: pytest.MonkeyPatch):
    """Ein echter Dialog laesst den Test sofort scheitern, statt den Lauf anzuhalten.

    Zweimal ist die Testreihe schon an einem Fenster stehen geblieben, das
    niemand beantworten konnte: am 17.09.2026 der Adminlauf eine halbe Stunde
    lang an "param.json beanstandet", am 23.09.2026 der Volllauf an
    "Content-ID fehlt" (``test_debuglauf_befunde``, der .ffpkg-Bau fragte
    neuerdings nach). Beide Male war nichts zu sehen als ein stehender
    Fortschritt - welcher Test es war, liess sich erst mit Zeitgrenzen
    einkreisen.

    Jetzt ersetzt jeder Test die Dialoge durch eine Sperre. Wird sie
    ausgeloest, wirft sie ``EchterDialogImTest``, und der Test scheitert beim
    Abbau mit Titel und Art des Fensters - auch wenn das Programm die Ausnahme
    selbst verschluckt. Tests, die eine Rueckfrage beantworten wollen, ersetzen
    den Dialog wie bisher mit ``mock.patch``; das geht der Sperre vor.

    Ersetzt wird nur, was noch der echte Dialog ist. Manche Klassen setzen
    ihre Antworten schon in ``setUpClass`` (``test_fensterlayout`` oeffnet so
    jedes Werkzeugfenster samt Ordnerwahl) - die Sperre ueberschrieb sie im
    ersten Volllauf und liess genau diese Klasse scheitern.
    """
    geoeffnet: list[str] = []
    for (modulname, name), original in _ORIGINALE.items():
        modul = importlib.import_module(modulname)
        if getattr(modul, name, None) is not original:
            continue  # schon durch eine Antwort des Tests ersetzt
        monkeypatch.setattr(modul, name,
                            _dialogsperre("%s.%s" % (modulname, name), geoeffnet))
    # Der Auswahldialog des Programms (``PS5ConverterGUI._auswahl_dialog``) ist ein eigenes Toplevel und kein tkinter-Dialog:
    # Ohne diese Sperre hielt ihn ein Test mit der echten Befehlszeile von Dump Forge fuer immer an (17.11.2026: die Frage
    # nach der Firmware der Konsole vor dem Paketbau). Nur der echte wird ersetzt - was ein Test selbst gesetzt hat, bleibt.
    haupt = sys.modules.get("PS5ImageConverter_Pro_FINAL_revised")
    klasse = getattr(haupt, "PS5ConverterGUI", None)
    echt = klasse.__dict__.get("_auswahl_dialog") if klasse is not None else None
    if echt is not None and getattr(echt, "__qualname__", "") == "PS5ConverterGUI._auswahl_dialog":
        monkeypatch.setattr(klasse, "_auswahl_dialog", _auswahlsperre(geoeffnet))
    yield
    if geoeffnet:
        pytest.fail("Der Test hat ein echtes Dialogfenster geoeffnet: "
                    + "; ".join(geoeffnet), pytrace=False)


#: Die Dateien, nach denen ein Dialog nicht mehr der echte war - am Ende des Laufs in der Zusammenfassung genannt.
DIALOGE_LIEGEN_GEBLIEBEN: list[str] = []


def pytest_terminal_summary(terminalreporter, exitstatus, config) -> None:  # noqa: ARG001 - Pflichtsignatur des Hakens
    """Nennt die Dateien, die Dialog-Antworten liegen liessen (zurueckgesetzt wurden sie schon nach der Datei)."""
    if DIALOGE_LIEGEN_GEBLIEBEN:
        terminalreporter.write_line("HINWEIS Dialog-Antworten nach der Datei zurueckgesetzt: "
                                    + "; ".join(DIALOGE_LIEGEN_GEBLIEBEN))


@pytest.fixture(autouse=True, scope="module")
def _dialoge_nach_der_datei_zuruecksetzen(request: pytest.FixtureRequest):
    """Nach jeder Testdatei gelten wieder die echten tkinter-Dialoge (``_DIALOGE``) - und damit fuer die naechste Datei die Sperre oben.

    Eine Klasse, die in ``setUpClass`` einen Dialog direkt ersetzt und ihn nicht zuruecksetzt, liess ihre Antwort fuer den
    ganzen Prozess stehen. Die Sperre oben ersetzt nur, was noch der echte Dialog ist, und sah sie deshalb nicht. Im Volllauf
    14.12.2026 beantwortete so ``test_randlos`` (``askokcancel`` -> False) in ``test_startzustand`` eine Vorabwarnung "wenig
    Arbeitsspeicher" mit "Abbrechen": Der Start endete ohne die erwartete Meldung - nur in Teil 4, nur bei knappem Speicher.

    Nur die Funktionen in ``tkinter.messagebox``/``filedialog``/``simpledialog``. Wer ``PS5ConverterGUI._auswahl_dialog`` oder einen
    Dialog unter anderem Namen (``from tkinter import messagebox`` in einem Programmmodul ist dasselbe Modul, eine eigene Kopie des
    Hauptmoduls nicht) in ``setUpClass`` ersetzt, muss ihn selbst zuruecksetzen (Pruefung 15.12.2026).
    """
    yield
    for (modulname, name), original in _ORIGINALE.items():
        modul = sys.modules.get(modulname)
        if modul is not None and getattr(modul, name, None) is not original:
            DIALOGE_LIEGEN_GEBLIEBEN.append("%s: %s.%s" % (request.node.nodeid, modulname, name))
            setattr(modul, name, original)


@pytest.fixture(autouse=True, scope="session")
def _keine_startfaeden_im_test():
    """Die Startarbeiten (Engine vorwaermen, Einhaengungen aufraeumen, Temp-Suche) laufen in Testlaeufen nicht.

    Jede ``PS5ConverterGUI`` startet sie in Hintergrundfaeden; die schreiben (``_append_to_log`` -> ``root.after``) in die
    Oberflaeche, waehrend der Test im Hauptfaden ``update()`` ruft. Im Volllauf stuerzte der Prozess dabei zweimal an
    derselben Stelle ab (31.10.2026: ``Fatal Python error: Aborted`` unter Tk 9, ``access violation`` unter Tk 8.6, beide in
    ``after`` -> ``_register`` des Warmup-Fadens, Hauptfaden in ``update()``), einzeln lief jede Datei fehlerfrei. Im Programm
    laeuft die Hauptschleife, dort ist es kein Problem.

    Ebenso die Suche nach einer neueren Fassung beim Oeffnen der Seite "WebKit Autoloader" (seit 30.12.2026): Sie fragt GitHub.
    Wer sie prueft (test_webkit_seite), setzt sie mit einem Netz-Ersatz wieder ein.
    """
    try:
        haupt = importlib.import_module("PS5ImageConverter_Pro_FINAL_revised")
    except Exception:  # noqa: BLE001 - ohne Hauptmodul gibt es nichts zu sperren
        yield
        return
    klasse = getattr(haupt, "PS5ConverterGUI", None)
    if klasse is None:
        yield
        return
    alt = klasse._run_startup_maintenance
    klasse._run_startup_maintenance = lambda self: None
    suche = klasse._webkit_neueste_suchen
    klasse._webkit_neueste_suchen = lambda self: False
    try:
        yield
    finally:
        klasse._run_startup_maintenance = alt
        klasse._webkit_neueste_suchen = suche


@pytest.fixture(autouse=True, scope="session")
def _wurzelsymbol_nur_einmal():
    """Dasselbe Fenstersymbol setzt Tk an derselben Wurzel nur einmal.

    Jede ``PS5ConverterGUI`` setzt in ``__init__`` das Symbol der Wurzel (``iconbitmap(datei)`` und ``iconbitmap(default=
    datei)``). Jeder Aufruf kostet 19 GDI- und 6 USER-Objekte, die Tk nie freigibt (am 05.10.2026 gemessen, siehe
    ``_apply_icon_to_window``). Im Programm geschieht das einmal je Start. Die Tests bauen aber Hunderte Programmfenster auf
    derselben Wurzel: Je Aufbau blieben 38 GDI- und 12 USER-Handles liegen, auch nach vollstaendigem Abbau (Sonde
    11.12.2026), bis die GDI-Grenze von 10.000 je Prozess erreicht war und Tk mit 0x80000003 abbrach. Ersetzt wird
    ``tkinter.Wm`` selbst, weil manche Dateien das Hauptprogramm als eigene Modulkopie laden. Ein anderes Symbol, ein
    Toplevel oder eine Abfrage ohne Argumente gehen unveraendert durch; ein ``mock.patch`` eines Tests geht vor.
    """
    if tk is None:
        yield
        return
    alt = tk.Wm.wm_iconbitmap
    gesetzt: dict = {}

    def wm_iconbitmap(self, bitmap=None, default=None):
        if not isinstance(self, tk.Tk) or (bitmap is None and default is None):
            return alt(self, bitmap, default)
        schluessel = (id(self.tk), str(self), "default" if default is not None else "bitmap")
        wert = default if default is not None else bitmap
        if gesetzt.get(schluessel) == wert:
            return ""
        ergebnis = alt(self, bitmap, default)
        gesetzt[schluessel] = wert
        return ergebnis

    tk.Wm.wm_iconbitmap = wm_iconbitmap
    tk.Wm.iconbitmap = wm_iconbitmap
    try:
        yield
    finally:
        tk.Wm.wm_iconbitmap = alt
        tk.Wm.iconbitmap = alt
