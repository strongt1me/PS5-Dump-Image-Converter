# -*- coding: utf-8 -*-
"""Nachlaufende ``after``-Auftraege zerstoerter Fenster abbrechen.

Gesamtpruefung 03.12.2026, OB-1. ``widget.after(ms, func)`` legt einen Tcl-Befehl an, der **dem Widget gehoert**; ``widget.destroy()`` loescht
ihn wieder - der Auftrag selbst bleibt aber im Zeitplan von Tcl. Wird ein Werkzeugfenster innerhalb der Wartezeit geschlossen (Esc, schneller
Doppelklick, Wechsel im Menue WEITERE TOOLS), passiert beim Faelligwerden eines von zwei Dingen:

* der Befehl ist weg: Tcl meldet ``invalid command name "1234567<lambda>"`` (im gemessenen Volllauf 935 Mal, bei fast jedem Oeffnen und
  Schliessen eines Werkzeugfensters; unter ``pythonw`` sieht der Anwender nichts davon),
* der Befehlsname ist inzwischen **neu vergeben** (Tkinter nennt ihn ``<id des Python-Objekts><Funktionsname>``, und die Adresse eines
  freigegebenen Lambdas wird wiederverwendet): Dann fuehrt der alte Auftrag eine **fremde** Funktion aus, ohne Argumente, zur falschen Zeit
  und im falschen Fenster. Gemessen: 4 belegte Treffer in 60 Runden Oeffnen/Schliessen (``TypeError: ... missing 1 required positional
  argument: '_e'`` aus ``RunderHaken`` und ``Entry``); ein getroffenes Lambda ohne Parameter wuerde still laufen, etwa ein ``command=lambda:
  ...`` hinter "Senden" oder "Loeschen".

Ein Auftrag, dessen Widget weg ist, kann nie mehr gelingen - sein Befehl ist geloescht. Ihn beim Zerstoeren des Widgets abzubrechen ist
darum immer richtig. Das geschieht hier fuer **jedes** Widget zentral (statt an den rund 180 ``after``/``after_idle``-Stellen des Programms
einzeln): :func:`installieren` umhuellt ``tkinter.Misc.after``, ``after_cancel`` und ``destroy``. Ausser der Buchfuehrung und diesem
Abbrechen offener Auftraege beim Zerstoeren aendert sich nichts: Ein Auftrag, dessen Widget lebt, laeuft wie sonst.

Nur das echte Programm installiert den Schutz (``__main__``-Block am Ende des Hauptmoduls); die Testlaeufe tun es nicht, ausser den Tests
dieses Moduls (``tests/test_gp4_oberflaeche.py``) - die uebrigen Tests prueften die Umhuellung also nicht mit.
"""
from __future__ import annotations

import functools
import threading
import tkinter as tk

#: Name des Attributs am Widget, in dem die offenen Auftrags-Kennungen stehen.
_ATTRIBUT = "_ps5_offene_after"

_ORIGINAL: dict[str, object] = {}

#: Schuetzt das Eintragen/Austragen einer Kennung: Ein Arbeitsfaden plant mit ``root.after(0, ...)``, und der Hauptfaden kann den
#: Auftrag ausfuehren, **bevor** der Faden von ``after`` zurueck ist und die Kennung eintraegt (Pruefrunde 03.12.2026, F2).
_SPERRE = threading.Lock()


def _offene(widget) -> set:
    return widget.__dict__.setdefault(_ATTRIBUT, set())


def _after(self, ms, func=None, *args, **kw):
    if func is None:                                   # ``after(ms)`` allein ist nur ein Schlaf
        return _ORIGINAL["after"](self, ms)
    offene = _offene(self)
    stand = {"kennung": None, "gelaufen": False}

    @functools.wraps(func)
    def aufruf(*a, **k):
        try:
            return func(*a, **k)
        finally:
            with _SPERRE:
                stand["gelaufen"] = True
                offene.discard(stand["kennung"])

    erledigt = _ORIGINAL["after"](self, ms, aufruf, *args, **kw)
    with _SPERRE:
        stand["kennung"] = erledigt
        if not stand["gelaufen"]:                      # lief der Auftrag schon, bliebe die Kennung sonst fuer immer im Satz
            offene.add(erledigt)
    return erledigt


def _after_cancel(self, id):                           # noqa: A002 - Name wie in tkinter
    _offene(self).discard(id)
    return _ORIGINAL["after_cancel"](self, id)


def _destroy(self):
    for kennung in tuple(self.__dict__.get(_ATTRIBUT, ())):
        try:
            _ORIGINAL["after_cancel"](self, kennung)
        except (tk.TclError, ValueError):              # der Tcl-Interpreter ist schon weg, oder der Auftrag lief gerade
            pass
    self.__dict__.pop(_ATTRIBUT, None)
    return _ORIGINAL["destroy"](self)


def ist_installiert() -> bool:
    return bool(_ORIGINAL)


def installieren() -> None:
    """Umhuellt ``tkinter.Misc.after``/``after_cancel``/``destroy`` - mehrfaches Aufrufen ist harmlos."""
    if _ORIGINAL:
        return
    _ORIGINAL.update(after=tk.Misc.after, after_cancel=tk.Misc.after_cancel, destroy=tk.Misc.destroy)
    tk.Misc.after = _after                             # type: ignore[method-assign]
    tk.Misc.after_cancel = _after_cancel               # type: ignore[method-assign]
    tk.Misc.destroy = _destroy                         # type: ignore[method-assign]


def entfernen() -> None:
    """Stellt die urspruenglichen Methoden wieder her (fuer Tests)."""
    if not _ORIGINAL:
        return
    tk.Misc.after = _ORIGINAL["after"]                 # type: ignore[method-assign]
    tk.Misc.after_cancel = _ORIGINAL["after_cancel"]   # type: ignore[method-assign]
    tk.Misc.destroy = _ORIGINAL["destroy"]             # type: ignore[method-assign]
    _ORIGINAL.clear()
