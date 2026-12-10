# -*- coding: utf-8 -*-
"""Feste Beschriftungen bereits gebauter Seiten beim Sprachwechsel nachziehen.

Die eingebetteten Seiten (PKG / FPKG, AMPR EMU Manager, Mitschnitt-Assistent) werden einmal gebaut und blieben nach dem
Sprachwechsel in der alten Sprache (gemessen 08.12.2026: 42 Texte allein auf der Seite PKG / FPKG). Neu bauen kann man
sie nicht ohne Verlust - sie halten Auswahl, Listen und laufende Auftraege.

Nachgezogen wird deshalb nur, was sicher eine feste Beschriftung ist: die Option ``text`` (und Spaltenkoepfe, Reiter,
Kurzhinweise), deren Wortlaut genau einem Text der alten Sprache entspricht; dazu die Textvariable eines reinen
Anzeige-Labels ("Getrennt", "Bereit."). Auswahlfelder, Eingaben, gezeichnete Texte und Protokolle bleiben unberuehrt - dort stehen Werte, die das Programm wieder liest (eine uebersetzte
Auswahl waehlte beim Pruefen still ein anderes PS4-Zielformat), oder Namen des Anwenders. Auswahlfelder und
zusammengesetzte Anzeigen erneuert jede Seite selbst (``sprache_nachziehen``).
"""
from __future__ import annotations

import logging
import tkinter as tk
from collections import Counter
from tkinter import ttk

logger = logging.getLogger("PS5Converter.umbeschriften")

#: Merker je Text: (Schluessel, in Grossbuchstaben, ohne Doppelpunkt am Ende, mit angehaengtem Doppelpunkt).
Merker = "tuple[str, bool, bool, bool]"


def _form(text: str, gross: bool, ohne_punkt: bool, mit_punkt: bool = False) -> str:
    if ohne_punkt:
        text = text.rstrip(":   ")
    if mit_punkt and not ohne_punkt and not text.endswith(":"):
        text += ":"                                  # Labels wie ``self._t(schluessel) + ":"`` (gp5 R10D-3)
    return text.upper() if gross else text


class Uebersetzer:
    """Findet zu einer festen Beschriftung der Sprache ``alt`` die der Sprache ``neu``.

    Args:
        tabelle: ``{Schluessel: {Sprache: Text}}``.
        benutzt: Schluessel, die das Programm wirklich abgerufen hat - sie entscheiden bei gleichlautenden Texten.
    """

    def __init__(self, tabelle: "dict[str, dict[str, str]]", alt: str, neu: str,
                 benutzt: "set[str] | None" = None) -> None:
        self.tabelle, self.alt, self.neu = tabelle, alt, neu
        self._benutzt = benutzt or set()
        self._fest: "dict[str, list[tuple[str, bool, bool, bool]]]" = {}
        brauchbar = [(k, e[alt], e[neu]) for k, e in tabelle.items()
                     if e.get(alt) and e.get(neu) and "{" not in e[alt]]
        for gross in (False, True):
            for ohne_punkt, mit_punkt in ((False, False), (True, False), (False, True)):
                for schluessel, von, nach in brauchbar:
                    form = _form(von, gross, ohne_punkt, mit_punkt)
                    if (gross or ohne_punkt or mit_punkt) and form == von:
                        continue
                    self._fest.setdefault(form, []).append((schluessel, gross, ohne_punkt, mit_punkt))
        # Nur wortgleiche Texte: Ein beliebiges "worker" in Grossbuchstaben hielt "WORKER" sonst fuer schon uebersetzt.
        self._neue_texte = {nach for _k, _von, nach in brauchbar}

    def _ziel(self, merker: "tuple[str, bool, bool, bool]") -> str:
        schluessel, *form = merker
        return _form(self.tabelle[schluessel][self.neu], *form)

    def text(self, angezeigt: str, merker: "tuple | None" = None) -> "tuple[str, tuple] | None":
        """``(neuer Text, Merker)`` oder ``None``, wenn ``angezeigt`` nicht sicher ein Text der alten Sprache ist."""
        if not angezeigt.strip():
            return None
        if merker is not None:
            eintrag = self.tabelle.get(merker[0], {})
            if angezeigt == _form(eintrag.get(self.alt, ""), *merker[1:]) and eintrag.get(self.neu):
                return self._ziel(merker), merker
        kandidaten = self._fest.get(angezeigt)
        if not kandidaten or angezeigt in self._neue_texte:      # steht schon (auch) in der neuen Sprache da
            return None
        kandidaten = [k for k in kandidaten if k[0] in self._benutzt] or kandidaten
        # Genaue Schreibung geht vor: Eine abgeleitete Form (Grossbuchstaben, ohne Doppelpunkt) verdraengt keinen
        # wortgleichen Text - ausser das Programm hat nur den Schluessel der abgeleiteten abgerufen.
        kandidaten = [k for k in kandidaten if k[1:] == (False, False, False)] or kandidaten
        haeufigstes = Counter(self._ziel(k) for k in kandidaten).most_common(1)[0][0]
        wahl = next(k for k in kandidaten if self._ziel(k) == haeufigstes)
        return haeufigstes, wahl


def _neuer_text(widget: tk.Misc, stelle: str, angezeigt: str, uebersetzer: Uebersetzer) -> "str | None":
    merker = widget.__dict__.setdefault("_umbeschriftet", {})
    ergebnis = uebersetzer.text(angezeigt, merker.get(stelle))
    if ergebnis is None:
        return None
    neu, merker[stelle] = ergebnis
    return neu if neu != angezeigt else None


def _widget_nachziehen(w: tk.Misc, uebersetzer: Uebersetzer, eingabe_variablen: "frozenset[str]" = frozenset()) -> int:
    geaendert = 0
    try:
        w.cget("values")                      # ein Auswahlfeld: sein Text ist ein Wert, keine Beschriftung
        auswahlfeld = True
    except (tk.TclError, ValueError, AttributeError, KeyError):
        auswahlfeld = False
    try:
        angezeigt = "" if auswahlfeld else str(w.cget("text"))
    except (tk.TclError, ValueError, AttributeError, KeyError):
        angezeigt = ""
    neu = _neuer_text(w, "text", angezeigt, uebersetzer)
    if neu is not None:
        w.configure(text=neu)
        if getattr(w, "_natuerlich", None) is not None:      # Text auf dem Hauptbild: neu zuschneiden
            w._natuerlich = None
            w.configure(image="")
        geaendert += 1
    if isinstance(w, (tk.Label, ttk.Label)):
        try:
            name = str(w.cget("textvariable"))
            aktuell = str(w.getvar(name)) if name else ""
        except (tk.TclError, ValueError, AttributeError, KeyError):
            name, aktuell = "", ""
        # Teilt sich ein Eingabefeld (Eintrag, Auswahlfeld, Haken ...) die Variable, ist ihr Inhalt ein Wert (gp5 R11).
        neu = (_neuer_text(w, "variable", aktuell, uebersetzer)
               if name and name not in eingabe_variablen else None)
        if neu is not None:
            w.setvar(name, neu)
            geaendert += 1
    if isinstance(w, ttk.Treeview):
        koepfe_neu = False
        for spalte in ("#0",) + tuple(w.cget("columns")):
            neu = _neuer_text(w, "spalte:" + str(spalte), str(w.heading(spalte, "text")), uebersetzer)
            if neu is not None:
                w.heading(spalte, text=neu, anchor=str(w.heading(spalte, "anchor")) or "w")
                geaendert += 1
                koepfe_neu = True
        sicherung = getattr(w, "_spalten_sicherung", None)
        if koepfe_neu and sicherung is not None:      # eine laengere Ueberschrift braucht eine breitere Spalte (gp5 R15)
            w.spalten_sichern(*sicherung)
    if isinstance(w, ttk.Notebook):
        for reiter in w.tabs():
            neu = _neuer_text(w, "reiter:" + str(reiter), str(w.tab(reiter, "text")), uebersetzer)
            if neu is not None:
                w.tab(reiter, text=neu)
                geaendert += 1
    for tipp in getattr(w, "_kurzhinweise", ()):
        neu = _neuer_text(w, "tipp:%d" % id(tipp), str(tipp.text), uebersetzer)
        if neu is not None:
            tipp.text = neu
            geaendert += 1
    neu_beschriften = getattr(w, "_neu_beschriften", None)
    if neu_beschriften is not None:     # zusammengesetzte feste Texte (Platzhalter, Vorsatz): das Widget baut sie neu (gp5 R16)
        neu_beschriften()
        geaendert += 1
    feld_hinweis = getattr(w, "_hinweisfeld", None)
    if feld_hinweis is not None:
        feld_hinweis.aktualisieren()
    return geaendert


def _eingabe_variablen(wurzel: tk.Misc) -> "frozenset[str]":
    """Namen der Variablen, an denen ein Widget haengt, das keine blosse Anzeige ist (sie halten Werte)."""
    namen: set[str] = set()
    stapel = [wurzel]
    while stapel:
        w = stapel.pop()
        try:
            stapel.extend(w.winfo_children())
            if isinstance(w, (tk.Label, ttk.Label)):
                continue
            for option in ("textvariable", "variable"):
                try:
                    name = str(w.cget(option))
                except (tk.TclError, ValueError, AttributeError, KeyError):
                    continue
                if name:
                    namen.add(name)
        except (tk.TclError, KeyError, AttributeError):
            continue
    return frozenset(namen)


def nachziehen(wurzel: tk.Misc, uebersetzer: Uebersetzer, auslassen: "set[str] | None" = None) -> int:
    """Zieht alle Widgets unter ``wurzel`` nach; ``auslassen`` = Pfadnamen, die ihre Texte selbst setzen."""
    auslassen = auslassen or set()
    geaendert = 0
    eingabe_variablen = _eingabe_variablen(wurzel)
    stapel = [wurzel]
    while stapel:
        w = stapel.pop()
        try:
            stapel.extend(w.winfo_children())
            if str(w) not in auslassen:
                geaendert += _widget_nachziehen(w, uebersetzer, eingabe_variablen)
        except (tk.TclError, KeyError, AttributeError) as exc:
            logger.debug("Beschriftung nicht nachziehbar: %s", exc)
    return geaendert
