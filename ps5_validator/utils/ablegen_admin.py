# -*- coding: utf-8 -*-
"""Ziehen und Ablegen fuer ein Programm, das als Administrator laeuft (Windows).

Das Programm startet sich selbst mit erhoehten Rechten neu. Der Explorer laeuft mit normalen Rechten, und
Windows (UIPI) laesst eine OLE-Ablage von dort in ein erhoehtes Fenster nicht durch - ``tkinterdnd2`` nutzt
genau diesen Weg, das Ablegen bleibt ohne jede Meldung wirkungslos.

Der aeltere Weg ueber ``WM_DROPFILES`` funktioniert dagegen, wenn das Fenster ihn ausdruecklich zulaesst
(``ChangeWindowMessageFilterEx`` fuer ``WM_DROPFILES``, ``WM_COPYGLOBALDATA`` und ``WM_COPYDATA``) und keine
OLE-Ablage fuer dasselbe Fenster angemeldet ist. Dieses Modul haengt sich dafuer in die Fensterprozeduren der
Zielfelder und des Hauptfensters ein.

**Nicht ueberall gemessen:** ob der Explorer die Ablage bei einem Tk-Kindfenster bis zum Hauptfenster
weiterreicht, zeigt nur der Versuch am laufenden Programm.

**In der Fensterprozedur nie ein Tk-Aufruf** (gemessen am 19.12.2026, Forum: "Fenster schliessen, das Tool stuerzt
ganz ab"): Die Prozedur laeuft mitten in Tcls Ereignisschleife, aber ausserhalb der Klammer, mit der ``_tkinter``
seinen Python-Zustand verwaltet. Ein Tk-Aufruf dort setzt diesen Zustand zurueck, und der naechste Rueckruf derselben
Runde (ein ``after``-Zeitgeber genuegt) beendet den Prozess: ``Fatal Python error: PyEval_RestoreThread ... the
current Python thread state is NULL`` - das Fenster ist ohne Meldung weg. Zwei Wege fuehrten dorthin:

* die Zielwahl (``winfo_rootx`` ...) lief in der Prozedur - jetzt reiht sie nur ein, der Abholtakt waehlt;
* die Speicherbereinigung darf in **jeder** Python-Zeile zuschlagen, also auch in der Prozedur, und ruft dann die
  Finalizer von ``tk.Variable``, ``tk.Image``, ``tkinter.font.Font`` und ``ImageTk.PhotoImage`` auf - alle rufen
  Tcl. Typisch nach dem Schliessen eines Fensters (Muell mit Variablen und Bildern, dazu ein Schwall Nachrichten ans
  Hauptfenster). :func:`aufraeumen_verschieben` laesst diese Finalizer deshalb nur noch einreihen; ausgefuehrt
  werden sie im Abholtakt, einem gewoehnlichen Rueckruf des Hauptfadens.
"""
from __future__ import annotations

import logging
import queue
import sys
import threading
from typing import Callable, Sequence

logger = logging.getLogger("PS5Converter.ablegen")

WM_DROPFILES = 0x0233
WM_COPYDATA = 0x004A
WM_COPYGLOBALDATA = 0x0049
MSGFLT_ALLOW = 1
GWL_WNDPROC = -4
GA_ROOT = 2


def pfade_in_liste(pfade: Sequence[str], tk) -> tuple[str, ...]:
    """Die Pfade als Tupel: ``splitlist`` der Behandler reicht ein Tupel unveraendert durch (Leerzeichen bleiben heil)."""
    return tuple(pfade)


class _Ereignis:
    """Das Wenige, das die Ablage-Behandler von ``tkinterdnd2`` brauchen: ``.data``."""

    def __init__(self, data: str) -> None:
        self.data = data


def ziel_waehlen(punkt: tuple[int, int], ziele: Sequence[tuple[object, Callable]]):
    """Der Behandler des Feldes, in dem der Bildschirmpunkt liegt - sonst der des ersten Feldes."""
    if not ziele:
        return None
    x, y = punkt
    for widget, behandler in ziele:
        try:
            links, oben = widget.winfo_rootx(), widget.winfo_rooty()
            if links <= x < links + widget.winfo_width() and oben <= y < oben + widget.winfo_height():
                return behandler
        except Exception:  # noqa: BLE001
            continue
    return ziele[0][1]


class _Aufschub:
    """Der Stand des Verschiebens: was wartet, welche Wurzeln einen Abholtakt haben, die urspruenglichen Finalizer."""

    schlange: "queue.SimpleQueue" = queue.SimpleQueue()      # put() ist aus Finalizern heraus erlaubt (wiedereintrittsfest)
    wurzeln: "set[int]" = set()
    #: Wurzeln ohne die Fensterprozedur (Linux, macOS, Windows ohne Adminrechte): Dort wartet nur, was ein fremder Faden wegraeumt -
    #: Kennung der Wurzel -> Kennung ihres Fadens (:func:`fremde_faeden_verschieben`).
    nur_fremde: "dict[int, int]" = {}
    gebunden: "set[int]" = set()        # Wurzeln, an denen <Destroy> schon haengt - ein zweites Anmelden bindet nicht noch einmal
    originale: dict = {}


#: Merkmal am Objekt: sein urspruenglicher Finalizer ist gelaufen (oder laeuft gerade) - nicht noch einmal einreihen.
_AUFGERAEUMT = "_ablegen_admin_aufgeraeumt"


def _aufschub_klassen() -> list:
    """Die Klassen, deren Finalizer Tcl rufen: Variablen, Bilder, Schriften - und die Bilder von Pillow."""
    import tkinter
    import tkinter.font
    klassen = [tkinter.Variable, tkinter.Image, tkinter.font.Font]
    try:
        from PIL import ImageTk
        klassen += [ImageTk.PhotoImage, ImageTk.BitmapImage]
    except Exception:  # noqa: BLE001 - ohne Pillow gibt es diese Bilder nicht
        pass
    return klassen


def _ersatz_bauen(original):
    def __del__(self):
        if getattr(self, _AUFGERAEUMT, False):
            return
        if _Aufschub.wurzeln or (_Aufschub.nur_fremde and threading.get_ident() not in _Aufschub.nur_fremde.values()):
            # Haelt das Objekt am Leben, bis der Abholtakt es holt - dort erst laeuft der Tcl-Aufruf.
            _Aufschub.schlange.put((original, self))
            return
        original(self)

    __del__._ablegen_admin_ersatz = True
    return __del__


def aufgeschobenes_abholen() -> int:
    """Fuehrt die eingereihten Finalizer aus - nur aus einem Rueckruf des Hauptfadens. Gibt ihre Zahl zurueck."""
    anzahl = 0
    while True:
        try:
            original, objekt = _Aufschub.schlange.get_nowait()
        except queue.Empty:
            break
        anzahl += 1
        try:
            try:
                setattr(objekt, _AUFGERAEUMT, True)
            except Exception:  # noqa: BLE001 - ohne das Merkmal ruft Python den Finalizer trotzdem nur einmal
                pass
            original(objekt)
        except Exception:  # noqa: BLE001 - Fenster oder Interpreter schon weg: wie beim urspruenglichen Finalizer
            pass
        del objekt
    return anzahl


def aufschub_beenden(root) -> None:
    """Die Wurzel hat keinen Abholtakt mehr (zerstoert): Wartendes jetzt ausfuehren, danach gilt wieder der alte Weg."""
    _Aufschub.wurzeln.discard(id(root))
    _Aufschub.nur_fremde.pop(id(root), None)
    aufgeschobenes_abholen()


def _finalizer_ersetzen() -> None:
    for klasse in _aufschub_klassen():
        original = klasse.__dict__.get("__del__")
        if original is None or getattr(original, "_ablegen_admin_ersatz", False):
            continue
        _Aufschub.originale[klasse] = original
        klasse.__del__ = _ersatz_bauen(original)


def fremde_faeden_verschieben(root, takt_ms: int = 100) -> None:
    """Laesst Variablen, Bilder und Schriften, die ein Arbeitsfaden wegraeumt, im Faden der Oberflaeche freigeben.

    Raeumt Python sie dort weg, wo es gerade laeuft, wartet der Arbeitsfaden auf die Hauptschleife. Haelt er dabei eine Sperre, die
    der Hauptfaden will, steht das Programm (Gesamtpruefung 28.12.2026, gemessen an den Einstellungen). Mit Adminrechten unter
    Windows uebernimmt das :func:`aufraeumen_verschieben`; hier geht es um alle anderen. Was der Hauptfaden selbst wegraeumt,
    geht wie bisher sofort.
    """
    if id(root) in _Aufschub.wurzeln or id(root) in _Aufschub.nur_fremde:
        return
    _finalizer_ersetzen()
    _Aufschub.nur_fremde[id(root)] = threading.get_ident()

    def _takt() -> None:
        if id(root) not in _Aufschub.nur_fremde:
            return
        aufgeschobenes_abholen()
        try:
            root.after(takt_ms, _takt)
        except Exception:  # noqa: BLE001 - Fenster schon weg
            aufschub_beenden(root)

    def _wurzel_weg(ereignis, root=root) -> None:
        if getattr(ereignis, "widget", None) is root:
            aufschub_beenden(root)

    root.bind("<Destroy>", _wurzel_weg, add="+")
    root.after(takt_ms, _takt)


def aufraeumen_verschieben(root) -> None:
    """Laesst die Finalizer der Tk-Objekte nur noch einreihen, solange ``root`` einen Abholtakt hat.

    Ohne angemeldete Wurzel bleibt alles beim Alten (sofort ausfuehren) - fuer Programme ohne die Fensterprozedur
    aendert sich also nichts. Mehrfaches Anmelden derselben Wurzel ist folgenlos.
    """
    _finalizer_ersetzen()
    _Aufschub.wurzeln.add(id(root))
    if id(root) in _Aufschub.gebunden:
        return

    def _wurzel_weg(ereignis, root=root):
        if getattr(ereignis, "widget", None) is root:
            _Aufschub.gebunden.discard(id(root))
            aufschub_beenden(root)

    try:
        root.bind("<Destroy>", _wurzel_weg, add="+")
        _Aufschub.gebunden.add(id(root))
    except Exception:  # noqa: BLE001 - ohne die Bindung bleibt der Aufschub, bis das Programm endet
        logger.debug("Aufschub der Tk-Finalizer: <Destroy> nicht gebunden", exc_info=True)


def installieren(root, ziele: Sequence[tuple[object, Callable]]) -> bool:
    """Meldet ``WM_DROPFILES`` fuer das Hauptfenster und die Zielfelder an. ``True``, wenn es eingerichtet ist.

    Args:
        root: die Tk-Wurzel.
        ziele: ``(Feld, Behandler)`` - der Behandler bekommt ein Objekt mit ``.data`` (Tcl-Liste der Pfade).
    """
    if sys.platform != "win32":
        return False
    try:
        import ctypes
        from ctypes import wintypes
    except Exception:  # noqa: BLE001
        return False

    user32 = ctypes.windll.user32
    shell32 = ctypes.windll.shell32
    LRESULT = ctypes.c_ssize_t
    WNDPROC = ctypes.WINFUNCTYPE(LRESULT, wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM)
    user32.SetWindowLongPtrW.restype = ctypes.c_void_p
    user32.SetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_void_p]
    user32.CallWindowProcW.restype = LRESULT
    user32.CallWindowProcW.argtypes = [ctypes.c_void_p, wintypes.HWND, wintypes.UINT, wintypes.WPARAM,
                                       wintypes.LPARAM]
    user32.GetAncestor.restype = wintypes.HWND
    user32.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
    user32.ClientToScreen.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.POINT)]
    shell32.DragQueryFileW.argtypes = [wintypes.HANDLE, wintypes.UINT, wintypes.LPWSTR, wintypes.UINT]
    shell32.DragQueryPoint.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.POINT)]
    shell32.DragFinish.argtypes = [wintypes.HANDLE]
    shell32.DragAcceptFiles.argtypes = [wintypes.HWND, wintypes.BOOL]

    user32.GetWindowLongPtrW.restype = ctypes.c_void_p
    user32.GetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int]

    # Ein Zustand je Wurzel: EINE Fensterprozedur, die alten Prozeduren und die aktuellen Ziele. Volllauf 01.11.2026
    # (als Administrator): Jeder Programmaufbau auf derselben Wurzel hing eine weitere Prozedur vor das Hauptfenster
    # - nach Dutzenden lief jede Nachricht durch Dutzende Python-Rueckrufe, bis update() mit einer Zugriffsverletzung
    # abstuerzte; und die Rueckrufe hielten jedes alte Programmfenster fest.
    zustand = getattr(root, "_ablegen_admin_zustand", None)
    if zustand is None:
        zustand = root._ablegen_admin_zustand = {"alte": {}, "ziele": [], "rueckruf": None}
    # Schwach gehalten: Ein neuer Aufbau ersetzt die Ziele, ohne das vorige Programmfenster am Leben zu halten.
    zustand["ziele"] = [(_schwach(w), _schwach(b)) for w, b in ziele]
    if zustand["rueckruf"] is None:
        zustand["rueckruf"] = _prozedur_bauen(root, zustand, ctypes, wintypes, user32, shell32, WNDPROC)
    rueckruf = zustand["rueckruf"]
    alte: dict[int, int] = zustand["alte"]
    eigene = ctypes.cast(rueckruf, ctypes.c_void_p).value

    fenster: list[int] = []
    try:
        root.update_idletasks()
        innen = root.winfo_id()
        wurzel_hwnd = user32.GetAncestor(innen, GA_ROOT) or innen
        for kandidat in [wurzel_hwnd, innen] + [w.winfo_id() for w, _b in ziele]:
            if kandidat and int(kandidat) not in fenster:
                fenster.append(int(kandidat))
    except Exception as exc:  # noqa: BLE001
        logger.warning("Ablage ueber WM_DROPFILES: Fenster nicht ermittelt (%s)", exc)
        return False

    eingerichtet = 0
    for hwnd in fenster:
        try:
            if user32.GetWindowLongPtrW(hwnd, GWL_WNDPROC) == eigene:
                eingerichtet += 1       # schon eingehaengt - ein zweites Mal riefe sich die Prozedur selbst auf
                continue
            for nachricht in (WM_DROPFILES, WM_COPYGLOBALDATA, WM_COPYDATA):
                user32.ChangeWindowMessageFilterEx(hwnd, nachricht, MSGFLT_ALLOW, None)
            vorher = user32.SetWindowLongPtrW(hwnd, GWL_WNDPROC, eigene)
            if not vorher:
                continue
            alte[hwnd] = vorher
            shell32.DragAcceptFiles(hwnd, True)
            eingerichtet += 1
        except Exception as exc:  # noqa: BLE001
            logger.warning("Ablage ueber WM_DROPFILES: Fenster %s nicht eingerichtet (%s)", hwnd, exc)
    logger.info("Ablage ueber WM_DROPFILES eingerichtet fuer %d von %d Fenstern %s", eingerichtet, len(fenster), fenster)
    if eingerichtet > 0:
        # Die Prozedur haengt: Ab jetzt darf kein Finalizer mehr Tcl rufen, wo die Speicherbereinigung ihn gerade trifft.
        aufraeumen_verschieben(root)
    return eingerichtet > 0


def _schwach(obj):
    """Schwacher Verweis auf ein Feld oder eine gebundene Methode; was keinen erlaubt, bleibt fest gehalten."""
    import weakref
    if hasattr(obj, "__self__") and hasattr(obj, "__func__"):
        return weakref.WeakMethod(obj)
    try:
        return weakref.ref(obj)
    except TypeError:
        return lambda: obj


def lebende_ziele(zustand: dict) -> list[tuple[object, Callable]]:
    """Die Ziele des Zustands, deren Feld und Behandler noch leben."""
    lebend = []
    for feld_ref, behandler_ref in zustand.get("ziele", ()):
        feld, behandler = feld_ref(), behandler_ref()
        if feld is not None and behandler is not None:
            lebend.append((feld, behandler))
    return lebend


def _prozedur_bauen(root, zustand: dict, ctypes, wintypes, user32, shell32, WNDPROC):
    """Die Fensterprozedur der Wurzel samt Abholtakt - einmal je Wurzel, sie liest die Ziele aus ``zustand``."""
    alte: dict[int, int] = zustand["alte"]

    def _pfade(hdrop) -> list[str]:
        anzahl = shell32.DragQueryFileW(hdrop, 0xFFFFFFFF, None, 0)
        namen = []
        for i in range(anzahl):
            laenge = shell32.DragQueryFileW(hdrop, i, None, 0)
            puffer = ctypes.create_unicode_buffer(laenge + 1)
            shell32.DragQueryFileW(hdrop, i, puffer, laenge + 1)
            namen.append(puffer.value)
        return namen

    warteschlange: queue.SimpleQueue = queue.SimpleQueue()

    def _abholen():
        # Tk-Aufrufe gehoeren nicht in die Fensterprozedur: sie reiht nur ein, dieser Takt fuehrt aus - die Zielwahl
        # (Feldgeometrie), die Behandler und die aufgeschobenen Finalizer der Tk-Objekte.
        try:
            aufgeschobenes_abholen()
            while True:
                try:
                    hwnd_zahl, punkt, namen = warteschlange.get_nowait()
                except queue.Empty:
                    break
                if punkt is None:
                    logger.warning("Ablage ueber WM_DROPFILES fehlgeschlagen: %s", namen)
                    continue
                logger.info("Ablage ueber WM_DROPFILES bei Fenster %s: %d Pfad(e) bei (%d,%d)",
                            hwnd_zahl, len(namen), punkt[0], punkt[1])
                behandler = ziel_waehlen(punkt, lebende_ziele(zustand))
                if behandler is not None and namen:
                    _aufrufen(behandler, pfade_in_liste(namen, root.tk))
            root.after(100, _abholen)
        except Exception:  # noqa: BLE001  - Fenster schon zerstoert
            pass

    def _aufrufen(behandler, daten):
        logger.info("Ablage wird uebergeben: %s", daten)
        try:
            behandler(_Ereignis(daten))
        except Exception:  # noqa: BLE001
            logger.exception("Ablage-Behandler fehlgeschlagen")

    def _prozedur(hwnd, msg, wparam, lparam):
        # Hier nie ein Tk-Aufruf, auch kein mittelbarer (Feldgeometrie, Protokoll): siehe Modulkopf. Nur Win32 und
        # einreihen - Zielwahl und Meldungen macht der Abholtakt.
        hwnd_zahl = int(hwnd or 0)
        if msg == WM_DROPFILES:
            try:
                punkt = wintypes.POINT()
                shell32.DragQueryPoint(wparam, ctypes.byref(punkt))
                namen = _pfade(wparam)
                shell32.DragFinish(wparam)
                user32.ClientToScreen(hwnd, ctypes.byref(punkt))
                warteschlange.put((hwnd_zahl, (punkt.x, punkt.y), namen))
            except Exception as exc:  # noqa: BLE001
                warteschlange.put((hwnd_zahl, None, str(exc)))
            return 0
        return user32.CallWindowProcW(alte.get(hwnd_zahl), hwnd, msg, wparam, lparam)

    rueckruf = WNDPROC(_prozedur)      # bleibt ueber ``zustand`` an der Wurzel am Leben
    root.after(100, _abholen)
    return rueckruf
