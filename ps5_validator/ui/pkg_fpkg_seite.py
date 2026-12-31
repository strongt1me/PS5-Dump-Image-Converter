# -*- coding: utf-8 -*-
"""Aufgabe 7 "PKG / FPKG" als Seite im rechten Bereich der Ansicht UMWANDELN (seit 12.10.2026).

Bis zum 12.10.2026 abends war das nur ein Platzhalter. Danach zeigte die Seite oben zwei Knoepfe, **PKG** und **FPKG**,
darunter eine von zwei eingebetteten Seiten. Seit dem 30.10.2026 (Nutzerwunsch: "so, dass alle Aufgaben 1-8 im rechten
Fenster etwa aehnlich aussehen") gleicht die Seite den Aufgaben 1 bis 6: Ueberschrift, Untertitel, **ein** Quellfeld
(QUELLE: Datei waehlen, Ordner waehlen, Ablegen) - und der Bereich darunter richtet sich nach der Quelle:

* ein **PS4-Paket** oeffnet :mod:`ps5_validator.ui.ps4_dump_image` ("PS4 PKG"),
* ein **PS5-Paket** :mod:`ps5_validator.ui.ps5_pkg_fenster` ("PS5 PKG").

Die Entscheidung trifft :func:`ps5_validator.utils.pkg_plattform.erkennen` am Format der Datei (nicht am Namen); einen
Umschalter gibt es nicht mehr. Vor der ersten Wahl steht der zuletzt benutzte Bereich da (Vorgabe: PS5), damit die Seite
nie leer wirkt.

Beide Module bauen ihr ``self.win`` als ``tk.Frame`` - diese Seite reicht ihnen beim ersten Zeigen ihren Bereichsrahmen
(``self.bereich``) als ``master`` herein und baut sie dadurch direkt an ihren Platz; danach wird nur noch ein- und
ausgeblendet (``pack``/``pack_forget``), kein Neuaufbau. Beide bleiben Singletons (``ps4_dump_image.FENSTER_ATTRIBUT`` /
``ps5_pkg_fenster.FENSTER_ATTRIBUT`` auf ``gui``) - die Bibliothek reicht ein umzuwandelndes Paket weiterhin ueber
``PS5ConverterGUI._show_ps4_pkg_converter`` herein.

Gleicher Grundmechanismus wie :mod:`ampr_seite`: eine eigene Flaeche in der Zelle (1, 1), die die Rollflaeche mit
den Aufgabenkarten ersetzt (``PS5ConverterGUI._pkg_fpkg_seite_einblenden``).
"""
from __future__ import annotations

import logging
import os
import sys
import time
import tkinter as tk
import tkinter.font as tkfont
from tkinter import filedialog
from typing import Callable

from PIL import Image, ImageTk

from ps5_validator.ui import ps4_dump_image
from ps5_validator.ui import ps5_pkg_fenster
from ps5_validator.ui import seitenbild
from ps5_validator.utils import hinweisfeld
from ps5_validator.utils import pkg_plattform

logger = logging.getLogger("PS5Converter.ui.pkg_fpkg_seite")

SEITE_ATTRIBUT = "_pkg_fpkg_seite"

UNTERSEITE_PKG = "pkg"
UNTERSEITE_FPKG = "fpkg"

#: Der zuletzt benutzte Bereich (``_load_setting``/``_save_setting``).
EINST_BEREICH = "pkg_fpkg_bereich"


def _haupt(gui):
    """Das Modul des Hauptprogramms (``pt``, Schriften, ``RoundedButton``)."""
    return sys.modules[type(gui).__module__]


class _Bezug:
    """Eine Attrappe mit Breite und Hoehe fuer ``_flaechen_ausschnitt`` (die Flaeche der Seite samt Titelleiste)."""

    def __init__(self, breite: int, hoehe: int) -> None:
        self._b, self._h = int(breite), int(hoehe)

    def winfo_width(self) -> int:
        return self._b

    def winfo_height(self) -> int:
        return self._h


class PkgFpkgSeite:
    """Die Seite: Kopf wie bei den Aufgaben 1 bis 6, ein Quellfeld, darunter der Bereich, den die Quelle verlangt."""

    def __init__(self, gui) -> None:
        self.g = gui
        self.h = _haupt(gui)
        self.t = gui._t
        self.c = gui._COLORS
        self.unterseite = ""
        self._sichtbar: "tk.Frame | None" = None
        self._vorbau_geplant = False
        #: Das Objekt des sichtbaren Bereichs.
        self._aktiv = None
        #: Das Ergebnis der letzten Erkennung (``pkg_plattform.Erkennung``) - ``None`` vor der ersten Wahl.
        self.erkennung: "pkg_plattform.Erkennung | None" = None
        #: Beschriftungen direkt auf dem Hauptbild (Ueberschrift, Untertitel): ihr Grund ist der Bildausschnitt.
        self._auf_bild: "list[tk.Label]" = []
        self._grund_foto = None
        self._nachziehen_nach: "str | None" = None
        #: Ob schon ein Paket gewaehlt und erkannt wurde - erst dann nennt der Untertitel den Bereich (31.10.2026).
        self._gewaehlt = False
        #: Mindestgroesse des Hauptfensters vor der Anhebung durch diese Seite - ``None``, solange nichts angehoben ist.
        self._min_basis: "tuple[int, int] | None" = None
        #: Die Hoehe, auf die diese Seite das Fenster zuletzt gesetzt hat (``None``: noch nie).
        self._gesetzte_hoehe: "int | None" = None
        #: Ob seit dem Einblenden schon einmal verkleinert wurde - hoechstens einmal je Einblenden, sonst koennte ein Bedarf,
        #: der von der Hoehe abhaengt, das Fenster endlos wachsen und schrumpfen lassen (Haenger im Grosslauf 09.12.2026).
        self._geschrumpft = False
        #: Das letzte Ziel (Breite, Hoehe) einer Vergroesserung und die Hoehe davor: Bleibt das Fenster trotzdem kleiner
        #: (Fensterverwaltung, ``maxsize``), wird dasselbe Ziel nicht immer wieder angefordert.
        self._letzter_versuch: "tuple[int, int, int] | None" = None
        #: Die Hoehe des Fensters, bevor diese Seite es wachsen liess - darunter schrumpft es nicht (gp5 R12C-1).
        self._hoehe_vorher: "int | None" = None
        self._mindesthoehe_nach: "str | None" = None
        #: Wie eng die Abstaende fuer einen niedrigen Bildschirm stehen (0 normal, 1 eng, 2 sehr eng, 3 am engsten), und die Rahmen in den
        #: Karten, die das betrifft.
        self._eng = 0
        self._karten_innen: "list[tk.Frame]" = []
        #: Ob seit dem Einblenden schon um die Mindestbreite gebeten wurde (hoechstens einmal, wie beim Schrumpfen).
        self._breite_versucht = False
        self._bauen()

    # ------------------------------------------------------------------
    # Aufbau
    # ------------------------------------------------------------------
    #: Seitenrand links und rechts - wie der Inhalt der Aufgaben 1 bis 6 (``content_area``: 40 px).
    _RAND = 40

    def _bauen(self) -> None:
        g, h, c = self.g, self.h, self.c
        F, pt = h.UI_SCHRIFT, h.pt
        self.rahmen = tk.Frame(g.root, bg=c["bg_main"])
        # Wer auf dieser Seite steht (Pillen, Haken, runde Karten), holt sich den Bildausschnitt hinter sich hier.
        self.rahmen._seitenbild = self.bild_hinter
        self.bild = seitenbild.Seitenbild(g, self.rahmen, self.bild_hinter)
        # Das Hauptbild liegt unter allem: dasselbe Bild in derselben Lage wie hinter den Aufgaben 1 bis 6.
        self._grund = tk.Label(self.rahmen, bg=c["bg_main"], bd=0, highlightthickness=0, padx=0, pady=0)
        self._grund._sb_eigen = True
        self._grund.place(x=0, y=0, relwidth=1.0, relheight=1.0)

        # Kopf und Flaeche liegen als einzelne Teile im Raster der Seite, nicht in Zwischenrahmen: Ein Rahmen waere
        # eine einfarbige Flaeche und deckte das Hauptbild zu.
        self.rahmen.columnconfigure(0, weight=1)
        self.rahmen.rowconfigure(2, weight=1)
        self._titel = self._beschriftung(self.rahmen, self.t("mode.pkg_fpkg"), (F, pt(22), "bold"), c["fg_accent"])
        # Abstaende und Schrift wie ``header_label``/``subtitle_label`` der Aufgabe 1 (gemessen: Titel y 38, Untertitel
        # y 93, Karte y 146 bei 1920 px Fensterbreite; die Seite beginnt 32 px unter der Titelleiste).
        self._titel.grid(row=0, column=0, sticky="w", padx=self._RAND, pady=(6, 5))
        self._untertitel = self._beschriftung(self.rahmen, "", (F, pt(10)), c["fg_secondary"])
        self._untertitel.grid(row=1, column=0, sticky="w", padx=self._RAND, pady=(0, 30))

        # Der Inhalt ist ein Rahmen ohne eigene Farbe (``Seitenbild`` legt ihm den Bildausschnitt unter). Die Karte wie bei
        # den Aufgaben 1 bis 6 (getoent, runde Ecken, mit Quelle und Einstellungen darin) baut jeder Bereich in seiner
        # Rollflaeche selbst (``karte_bauen``) - sie rollt mit dem Inhalt.
        self.inhalt = tk.Frame(self.rahmen, bg=c["bg_main"])
        self.inhalt.grid(row=2, column=0, sticky="nsew", padx=(self._RAND - self._BEREICH_RAND,
                                                              self._RAND - self._BEREICH_RAND - self._ROLLLEISTE),
                         pady=(0, 10))
        #: Die Quellfelder der Bereiche (je eines in der Karte jedes Bereichs), nach Kennung.
        self._quellsaetze: "dict[str, dict]" = {}
        self.quelle_var = tk.StringVar(value="")
        #: Der Text im Feld, der zuletzt uebernommen wurde (:meth:`quelle_abgleichen`).
        self._quelle_gilt = ""
        #: Die Zeile unter dem Feld zeigt nur, was die Wahl ergeben hat (erkannt, Fehler). Der Hinweis "hierher ziehen
        #: oder waehlen" steht wie bei den Aufgaben 1 bis 6 grau im leeren Feld selbst (``Hinweisfeld``, 11.11.2026).
        self._hinweis_text = ""
        self._hinweis_farbe = c["fg_secondary"]
        self._hinweisfelder: "list[hinweisfeld.Hinweisfeld]" = []
        # Hier stehen die beiden Bereiche (PS4 PKG / PS5 PKG), einer sichtbar.
        self.bereich = tk.Frame(self.inhalt, bg=c["bg_main"])
        self.bereich.pack(fill="both", expand=True)
        self.rahmen.bind("<Configure>", lambda _e: self._nachziehen_planen(), add="+")
        self.rahmen.bind("<Map>", lambda e: e.widget is self.rahmen and self._beim_einblenden(), add="+")
        self.rahmen.bind("<Unmap>", lambda e: e.widget is self.rahmen and self._mindesthoehe_aufheben(), add="+")
        self._untertitel_aktualisieren()

    #: Linker Rand der Bereiche in ``bereich`` (die Karte steht dort x Pixel weiter rechts als der Seitenrand).
    _BEREICH_RAND = 14
    #: Was rechts von der Karte fehlt: die Rollleiste des Bereichs steht in seiner Flaeche, bei Aufgabe 1 daneben.
    _ROLLLEISTE = 8

    def quelle_zeile_bauen(self, eltern, kennung: str = "") -> tk.Frame:
        """QUELLE in der Karte eines Bereichs: Beschriftung, rundes Feld mit den Waehl-Knoepfen rechts, Hinweis darunter.

        Jeder Bereich baut seine Karte in seiner eigenen Rollflaeche und ruft dies fuer seine Quelle auf (``kennung`` =
        ``UNTERSEITE_PKG``/``UNTERSEITE_FPKG``); alle Felder teilen sich ``quelle_var`` und den Hinweistext.
        Zurueck kommt der Rahmen - platzieren muss ihn der Aufrufer.
        """
        g, h, c = self.g, self.h, self.c
        t = self.t
        F, pt = h.UI_SCHRIFT, h.pt
        pw = g._pw
        zeile = tk.Frame(eltern, bg=c["bg_main"])
        tk.Label(zeile, text=t("ps4pkg.source_label").upper(), font=(F, pt(9), "bold"), bg=c["bg_main"],
                 fg=c["fg_primary"], anchor="w").pack(fill="x", pady=(0, 5))
        feld_zeile = tk.Frame(zeile, bg=c["bg_main"])
        feld_zeile.pack(fill="x")
        feld = pw.Entry(feld_zeile, textvariable=self.quelle_var, font=(F, pt(12)))
        feld.pack(side="left", fill="x", expand=True, ipady=3)
        datei = pw.Button(feld_zeile, text=t("ps5pkg.choose_file"), command=self._datei_waehlen, hoehe=36, fett=True)
        datei.pack(side="left", padx=(8, 0))
        ordner = pw.Button(feld_zeile, text=t("ps5pkg.choose_folder"), command=self._ordner_waehlen, hoehe=36, fett=True)
        ordner.pack(side="left", padx=(8, 0))
        feld.bind("<Return>", lambda _e: self._quelle_eingegeben(), add="+")
        feld.bind("<KP_Enter>", lambda _e: self._quelle_eingegeben(), add="+")
        self._hinweisfelder.append(hinweisfeld.Hinweisfeld(feld, self.quelle_var,
                                                           lambda: self.t("pkg_fpkg_seite.source_hint")))
        hinweis = tk.Label(zeile, text=self._hinweis_text, font=(F, pt(9)), bg=c["bg_main"],
                           fg=self._hinweis_farbe, anchor="w", justify="left", wraplength=560)
        if self._hinweis_text:
            hinweis.pack(fill="x", pady=(5, 0))
        # Der Umbruch folgt der Breite der Zeile, nicht des Labels selbst (das hat die Groesse seines Textes).
        zeile.bind("<Configure>", lambda e: hinweis.configure(wraplength=max(160, e.width - 4)), add="+")
        dnd = getattr(self.h, "DND_FILES", None)
        if dnd:
            self.bild.dnd_weitergeben(zeile, dnd, self._abgelegt)
            for ziel in (feld, zeile):
                try:
                    ziel.drop_target_register(dnd)
                    ziel.dnd_bind("<<Drop>>", self._abgelegt)
                except Exception as exc:  # noqa: BLE001
                    logger.debug("Ablegen nicht verfuegbar: %s", exc)
        self._quellsaetze[kennung] = {"zeile": zeile, "feld": feld, "hinweis": hinweis, "datei": datei, "ordner": ordner}
        return zeile

    def _satz(self) -> "dict | None":
        """Das Quellfeld des sichtbaren Bereichs (sonst eines der vorhandenen)."""
        kennung = self.unterseite or self._letzter_bereich()
        satz = self._quellsaetze.get(kennung)
        if satz is None and self._quellsaetze:
            satz = next(iter(self._quellsaetze.values()))
        return satz

    @property
    def quelle_feld(self):
        satz = self._satz()
        return satz["feld"] if satz else None

    @property
    def _quelle_zeile(self):
        satz = self._satz()
        return satz["zeile"] if satz else None

    @property
    def _hinweis(self):
        satz = self._satz()
        return satz["hinweis"] if satz else None

    def karte_bauen(self, eltern, **optionen) -> "tuple[tk.Frame, tk.Frame]":
        """Die Karte eines Bereichs wie ``path_card`` der Aufgabe 1: getoentes Bild, runde Ecken, 30 px Polster.

        Liefert ``(karte, innen)``; die Felder gehoeren in ``innen``. ``Seitenbild`` legt der Karte ihr Bild unter
        (``bild_karte``), und alles darin steht auf diesem getoenten Ausschnitt statt auf dem reinen Hauptbild.
        """
        c = self.c
        karte = tk.Frame(eltern, bg=c["bg_card"], **optionen)
        # Die Karte ist so hoch wie ihr Inhalt: Waechst der (BAUFORM bei .ffpfsc, die Zeilen zur Konsole), ruft nichts sonst
        # die Rechnung auf - die Seite selbst bleibt gleich gross (gp5 offen: 50 bis 82 px zu niedrig).
        karte.bind("<Configure>", lambda _e: self._mindesthoehe_planen(), add="+")
        karte._sb_karte = True
        karte._sb_bild = self.bild_karte
        innen = tk.Frame(karte, bg=c["bg_card"])
        innen.pack(fill="both", expand=True, padx=30, pady=self._karten_polster())
        self._karten_innen.append(innen)
        return karte, innen

    #: Je Stufe (:meth:`_eng_setzen`): Polster in der Karte oben und unten.
    _KARTEN_POLSTER = (30, 10, 2, 0)

    def _karten_polster(self) -> int:
        return self._KARTEN_POLSTER[self._eng]

    def _eng_setzen(self, eng: int) -> None:
        """Auf einem niedrigen Bildschirm ruecken die Teile zusammen, damit nichts unter den Rand faellt: Stufe 1 (1080p)
        Untertitel und Karte (64 px); Stufe 2 (1080p bei 150 %) dazu ohne Untertitel - den Bereich nennt auch die Zeile
        unter dem Quellfeld - und ohne die Raender oben und unten (zusammen rund 130 px); Stufe 3 (768 Zeilen bei 125 %, 1080p
        bei 175 %) dazu ohne die Ueberschrift - die Aufgabe ist in der Seitenleiste markiert."""
        if eng == self._eng:
            return
        self._eng = eng
        self._titel.grid()
        self._titel.grid_configure(pady=(0, 2) if eng >= 2 else (6, 5))
        if eng >= 3:
            self._titel.grid_remove()
        self.inhalt.grid_configure(pady=(0, 0 if eng >= 2 else 10))
        if eng >= 2:
            self._untertitel.grid_remove()
        else:
            self._untertitel.grid()
            self._untertitel.grid_configure(pady=(0, 6 if eng else 30))
        self._karten_innen = [innen for innen in self._karten_innen if innen.winfo_exists()]
        for innen in self._karten_innen:
            innen.pack_configure(pady=self._karten_polster())

    # ------------------------------------------------------------------
    # Hauptbild
    # ------------------------------------------------------------------
    def _ausschnitt(self, widget, breite: int, hoehe: int, versatz: tuple, roh: bool):
        """Der Ausschnitt des Hauptbilds (``roh``: des ungetoenten, aus dem die Karten ihr Bild mischen) hinter ``widget``."""
        g = self.g
        quelle = getattr(g, "_bg_image_raw" if roh else "_bg_image_cache", None)
        if quelle is None or breite <= 1 or hoehe <= 1:
            return None
        try:
            b, hoch = int(self.rahmen.winfo_width()), int(self.rahmen.winfo_height())
            if b <= 1 or hoch <= 1:
                return None
            leiste = int(g._titelleiste_hoehe())
            x0 = widget.winfo_rootx() - self.rahmen.winfo_rootx() + int(versatz[0])
            y0 = widget.winfo_rooty() - self.rahmen.winfo_rooty() + leiste + int(versatz[1])
            voll = g._flaechenbild(quelle, b, hoch + leiste)
            if voll is None:
                return None
            # Ein Teil darf ueber die Seite hinausragen (ein Rollinhalt, der weiter rollt als sichtbar): Es bekommt
            # sein Stueck des Bildes an der richtigen Stelle - ohne es zu dehnen.
            breite, hoehe = int(breite), int(hoehe)
            ziel = Image.new("RGB", (breite, hoehe), (0, 0, 0))
            box = (max(0, x0), max(0, y0), min(b, x0 + breite), min(hoch + leiste, y0 + hoehe))
            if box[2] > box[0] and box[3] > box[1]:
                ziel.paste(voll.crop(box).convert("RGB"), (box[0] - x0, box[1] - y0))
            return ziel
        except (tk.TclError, AttributeError, ValueError):
            return None

    def _in_karte(self, widget) -> bool:
        """Liegt ``widget`` (oder es selbst) in einer Karte (``karte_bauen``)?"""
        knoten = widget
        for _ in range(40):
            if knoten is None or knoten is self.rahmen:
                return False
            if getattr(knoten, "_sb_karte", False):
                return True
            knoten = getattr(knoten, "master", None)
        return False

    def bild_hinter(self, widget, breite: int, hoehe: int, versatz: tuple = (0, 0)):
        """Der Ausschnitt des Hauptbilds, der an der Stelle von ``widget`` liegt - oder ``None`` ohne Hauptbild.

        Gerechnet wie bei der Inhaltsflaeche der Aufgaben (``_compute_content_bg_crop``), nur gegen diese Seite: Das Bild
        reicht ueber die Zelle samt der Titelleiste, die Seite beginnt darunter. Steht ``widget`` in einer Karte, ist es
        der Ausschnitt der Karte (``_blend_bg_image_for_card`` - wie ``_compute_card_bg_image`` der Aufgabe 1).
        """
        if self._in_karte(widget):
            roh = self._ausschnitt(widget, breite, hoehe, versatz, True)
            if roh is not None:
                try:
                    return self.g._blend_bg_image_for_card(roh)
                except Exception:  # noqa: BLE001
                    logger.debug("Kartenausschnitt nicht berechenbar", exc_info=True)
        return self._ausschnitt(widget, breite, hoehe, versatz, False)

    def bild_karte(self, karte, breite: int, hoehe: int, versatz: tuple = (0, 0)):
        """Das Bild der Karte selbst: der getoente Ausschnitt, in den Ecken (``_KARTEN_ECKE``) das Hauptbild dahinter."""
        g = self.g
        roh = self._ausschnitt(karte, breite, hoehe, versatz, True)
        hinten = self._ausschnitt(karte, breite, hoehe, versatz, False)
        if roh is None or hinten is None:
            return None
        try:
            vorn = g._blend_bg_image_for_card(roh).convert("RGB")
            r = int(g._KARTEN_ECKE)
            breite, hoehe = int(breite), int(hoehe)
            if breite <= 2 * r or hoehe <= 2 * r:
                return vorn
            maske = Image.new("L", (breite, hoehe), 255)
            for ecke, (x, y) in {"ol": (0, 0), "or": (breite - r, 0), "ul": (0, hoehe - r),
                                 "ur": (breite - r, hoehe - r)}.items():
                maske.paste(g._eckmaske(ecke, r), (x, y))
            return Image.composite(vorn, hinten, maske)
        except Exception:  # noqa: BLE001
            logger.debug("Kartenbild nicht berechenbar", exc_info=True)
            return None

    def _beschriftung(self, eltern, text: str, schrift, farbe: str) -> tk.Label:
        """Ein Text direkt auf dem Hauptbild: ein Label ohne Kasten, dessen Bild der Ausschnitt dahinter ist."""
        c = self.c
        label = tk.Label(eltern, text=text, font=schrift, fg=farbe, bg=c["bg_main"], bd=0, highlightthickness=0,
                         padx=0, pady=0, anchor="w", compound="center")
        label._sb_eigen = True
        self._auf_bild.append(label)
        # Erst wenn das Label abgebildet ist, steht seine Lage fest: Dann bekommt es seinen Bildausschnitt.
        label.bind("<Map>", lambda _e: self._nachziehen_planen(), add="+")
        return label

    def _beschriftung_setzen(self, label: tk.Label, text: str) -> None:
        if str(label.cget("text")) != text:
            label.configure(text=text, image="")
            label._natuerlich = None

    def _natuerliche_groesse(self, label: tk.Label) -> "tuple[int, int]":
        gemerkt = getattr(label, "_natuerlich", None)
        if gemerkt is None:
            schrift = tkfont.Font(root=label, font=label.cget("font"))
            gemerkt = (max(2, int(schrift.measure(str(label.cget("text"))))),
                       max(2, int(schrift.metrics("linespace"))))
            label._natuerlich = gemerkt
        return gemerkt

    #: Wartezeit, bis nach einer Aenderung die Mindesthoehe neu bestimmt wird (die Zeilen brauchen erst ihr Layout).
    _MINDESTHOEHE_NACH_MS = 120
    #: ``tk scaling`` bei 125 % - dort sind die folgenden Masse gemessen.
    _MASSE_BEI = 1.6683
    #: Mindestbreite des Fensters auf dieser Seite (bei 125 %). Schmaler braucht der Bereich mehr Hoehe, als ein Bildschirm hat
    #: (gemessen 10.12.2026: 1182 px bei 1260 Breite, 1073 px bei 1600).
    _MINDESTBREITE = 1600
    #: Bietet der Bildschirm weniger Hoehe (bei 125 %; 1080p), bekommt das Fenster die ganze Breite und engere Abstaende.
    _HOEHE_REICHT = 1080
    #: Darunter (bei 125 %; 1080p oder 1200p mit 150 %) gilt die zweite, engste Stufe.
    _HOEHE_KNAPP = 960
    #: Und darunter (bei 125 %; 768 Zeilen, oder 1080p mit 175 %) die dritte: STARTEN lag sonst bis zu 102 px unter dem Rand
    #: (gemessen 30.12.2026).
    _HOEHE_SEHR_KNAPP = 760
    #: Kleinster Faktor fuer diese beiden Hoehen: Der Bedarf schrumpft bei 100 % weniger als die Schrift (gemessen 16.12.2026:
    #: 946 px bei 1264 Breite, nicht 864) - auf 1280 x 1024 blieb vom Protokoll des PS4-Bereichs ein Punkt.
    _HOEHE_FAKTOR_MIN = 0.88

    def _mindesthoehe_planen(self) -> None:
        if self._mindesthoehe_nach is not None:
            return
        try:
            self._mindesthoehe_nach = self.rahmen.after(self._MINDESTHOEHE_NACH_MS, self._mindesthoehe_setzen)
        except tk.TclError:
            self._mindesthoehe_nach = None

    def _mindesthoehe_setzen(self) -> None:
        """Haelt die Mindestgroesse des Hauptfensters bei dem, was der sichtbare Bereich braucht.

        Die Seite rollt nicht (Nutzerwunsch 01.11.2026): Das Protokoll nimmt die uebrige Hoehe, ist aber nur eine Zeile
        hoch, wenn nichts uebrig bleibt. In einem kleinen Fenster (1260 x 700 bei 125 %) lagen dann Zielordner und
        Start-Knopf unterhalb des Randes (gemessen, gp5 R10D-6). Seit 09.12.2026 waechst das Fenster auf die Hoehe, die der
        Bereich anfordert - nie ueber den Bildschirm. Seit 10.12.2026 (Nutzerwunsch) hat es dazu eine Mindestbreite
        (:attr:`_MINDESTBREITE`), und auf niedrigen Bildschirmen ruecken die Abstaende zusammen. Die Anforderung haengt nur
        von der Breite ab (Umbruch der Hinweise), nicht von der Hoehe: Erst die Breite, im naechsten Durchgang die Hoehe.
        """
        self._mindesthoehe_nach = None
        g = self.g
        root = g.root
        try:
            if self._sichtbar is None or not self.rahmen.winfo_ismapped():
                return
            self.rahmen.update_idletasks()
            if self._min_basis is None:
                self._min_basis = (int(root.minsize()[0]), int(root.minsize()[1]))
            basis_b, basis_h = self._min_basis
            x, y, bereich_b, bereich_h = g._arbeitsbereich_fenster(root)        # der Bildschirm, auf dem es steht
            rahmen = self.h.knopfmass(g._FENSTER_RAHMEN_HOEHE, root)
            rand = self.h.knopfmass(16, root)
            # Nie unter die Taskleiste: der Arbeitsbereich zaehlt samt Fensterrahmen (gp5 R11C-2).
            grenze = min(bereich_h - rahmen, int(root.maxsize()[1]))
            grenze_b = min(bereich_b - rand, int(root.maxsize()[0]))
            if g._aufloesung_verkleinert():                 # von Hand kleiner gewaehlte Aufloesung
                grenze = min(grenze, g._bildschirm_fuer_fenster()[1] - 72)
                grenze_b = min(grenze_b, g._bildschirm_fuer_fenster()[0] - rand)
            # Die Masse sind bei 125 % gemessen. Anders als ``knopfmass`` auch nach unten umgerechnet: Bei 100 % ist alles
            # kleiner, und das Fenster muss auf 1080p nicht die ganze Breite nehmen.
            faktor = float(root.tk.call("tk", "scaling")) / self._MASSE_BEI
            faktor_h = max(faktor, self._HOEHE_FAKTOR_MIN)
            eng = sum(grenze < hoehe_ * faktor_h for hoehe_ in (self._HOEHE_REICHT, self._HOEHE_KNAPP,
                                                                         self._HOEHE_SEHR_KNAPP))
            self._eng_setzen(eng)
            for name in (ps4_dump_image.FENSTER_ATTRIBUT, ps5_pkg_fenster.FENSTER_ATTRIBUT):
                fenster = getattr(g, name, None)            # auch ein inzwischen erst gebauter Bereich
                if fenster is not None:
                    fenster.eng_setzen(eng)
            breit = grenze_b if eng else min(round(self._MINDESTBREITE * faktor), grenze_b)
            breit = max(basis_b, breit)
            nur_normal = root.state() == "normal"
            if root.minsize()[0] != breit:
                root.minsize(breit, root.minsize()[1])
            if nur_normal and root.winfo_width() < breit and not self._breite_versucht:
                self._breite_versucht = True
                links = max(x, min(root.winfo_x(), x + bereich_b - breit - rand))
                root.geometry("%dx%d+%d+%d" % (breit, root.winfo_height(), links, root.winfo_y()))
                self._mindesthoehe_planen()         # die Hoehe haengt von der Breite ab: im naechsten Durchgang
                return
            self.rahmen.update_idletasks()
            fehlt = self.bereich.winfo_reqheight() - self.bereich.winfo_height()
            hoehe = root.winfo_height()
            neu = max(basis_h, min(hoehe + fehlt, grenze))
            if tuple(root.minsize()) != (breit, neu):
                root.minsize(breit, neu)
            versuch = (root.winfo_width(), neu, hoehe)
            # Nie unter die Hoehe, die das Fenster vor dem ersten Wachsen hatte (gp5 R12C-1: 1000 -> 1132 -> 894).
            ziel = max(neu, self._hoehe_vorher or 0)
            if nur_normal and hoehe < neu and versuch != self._letzter_versuch:
                if hoehe != self._gesetzte_hoehe:       # nicht der zweite Schritt eines eigenen Wachsens
                    self._hoehe_vorher = hoehe
                oben = max(y, min(root.winfo_y(), y + bereich_h - neu - rahmen))
                root.geometry("%dx%d+%d+%d" % (root.winfo_width(), neu, root.winfo_x(), oben))
                self._gesetzte_hoehe = neu
                self._letzter_versuch = versuch
            elif nur_normal and hoehe > ziel and hoehe == self._gesetzte_hoehe and not self._geschrumpft:
                # Die erste Messung sah noch ein unfertiges Layout und gab zu viel: zurueck auf das, was gebraucht wird (R11D-3).
                # Nur, wenn die Hoehe noch die ist, die diese Seite gesetzt hat - eine vom Nutzer gezogene bleibt.
                root.geometry("%dx%d" % (root.winfo_width(), ziel))
                self._gesetzte_hoehe = ziel
                self._geschrumpft = True
        except (tk.TclError, ValueError) as exc:
            logger.debug("Mindesthoehe nicht setzbar: %s", exc)

    def _beim_einblenden(self) -> None:
        self._neu_messen()

    def _neu_messen(self) -> None:
        """Ein neuer Bereich oder ein neues Einblenden darf wieder einmal wachsen und einmal schrumpfen (gp5 R12D-2:
        nach PS4 -> PS5 blieb das Fenster bis 173 px zu hoch, weil die PS4-Seite das Schrumpfen schon verbraucht hatte)."""
        self._geschrumpft = False
        self._letzter_versuch = None
        self._breite_versucht = False
        self._mindesthoehe_planen()

    def _mindesthoehe_aufheben(self) -> None:
        """Beim Verlassen der Seite gilt wieder die Mindestgroesse des Hauptfensters."""
        basis, self._min_basis = self._min_basis, None
        if basis is not None:
            try:
                self.g.root.minsize(*basis)
            except tk.TclError:
                pass

    def _nachziehen_planen(self) -> None:
        self._mindesthoehe_planen()
        if self._nachziehen_nach is not None:
            return
        try:
            self._nachziehen_nach = self.rahmen.after_idle(self._nachziehen)
        except tk.TclError:
            self._nachziehen_nach = None

    def _nachziehen(self) -> None:
        """Malt das Hauptbild und die Beschriftungen darauf neu - nach Groessen- oder Lageaenderung."""
        self._nachziehen_nach = None
        self.bild.planen()
        try:
            if not self.rahmen.winfo_exists():
                return
            b, hoch = int(self.rahmen.winfo_width()), int(self.rahmen.winfo_height())
            if b <= 1 or hoch <= 1:
                return
            quelle = getattr(self.g, "_bg_image_cache", None)
            if quelle is None:
                self._grund_foto = None
                self._grund.configure(image="")
            else:
                leiste = int(self.g._titelleiste_hoehe())
                voll = self.g._flaechenbild(quelle, b, hoch + leiste)
                if voll is not None:
                    self._grund_foto = ImageTk.PhotoImage(voll.crop((0, leiste, b, leiste + hoch)), master=self.g.root)
                    self._grund.configure(image=self._grund_foto)
            for label in self._auf_bild:
                if not label.winfo_exists() or not label.winfo_ismapped():
                    continue
                w, hh = self._natuerliche_groesse(label)
                ausschnitt = self.bild_hinter(label, w, hh)
                seitenbild.lesbar(self.g, label, ausschnitt)
                if ausschnitt is None:
                    label.configure(image="")
                    continue
                foto = ImageTk.PhotoImage(ausschnitt, master=self.g.root)
                label._bild_foto = foto
                label.configure(image=foto)
        except tk.TclError:
            pass

    def _untertitel_aktualisieren(self) -> None:
        """Der Untertitel nennt den Bereich erst, wenn ein Paket gewaehlt und erkannt wurde (Nutzerwunsch 31.10.2026).

        Vorher steht ein geschuetztes Leerzeichen da, damit die Zeile ihre Hoehe behaelt und nichts springt. Der Bereich
        selbst (zuletzt benutzt, Vorgabe PS5) bleibt die Grundlage der Seite.
        """
        if self._gewaehlt:
            kennung = self.unterseite or self._letzter_bereich()
            text = self.t("main.config_for", task=self._bereich_text(kennung))
        else:
            text = "\u00a0"
        self._beschriftung_setzen(self._untertitel, text)
        self._nachziehen_planen()

    def _bereich_text(self, kennung: str) -> str:
        return self.t("pkg_fpkg_seite.tab_pkg" if kennung == UNTERSEITE_PKG else "pkg_fpkg_seite.tab_fpkg")

    def _letzter_bereich(self) -> str:
        """Der zuletzt benutzte Bereich - Vorgabe PS5."""
        try:
            wert = str(self.g._load_setting(EINST_BEREICH, UNTERSEITE_FPKG) or UNTERSEITE_FPKG)
        except Exception:  # noqa: BLE001
            wert = UNTERSEITE_FPKG
        return wert if wert in (UNTERSEITE_PKG, UNTERSEITE_FPKG) else UNTERSEITE_FPKG

    def _bereich_merken(self, kennung: str) -> None:
        try:
            self.g._save_setting(EINST_BEREICH, kennung)
        except Exception:  # noqa: BLE001
            logger.debug("Bereich nicht gespeichert", exc_info=True)

    # ------------------------------------------------------------------
    # Quelle waehlen und erkennen
    # ------------------------------------------------------------------
    def _datei_waehlen(self) -> None:
        pfade = filedialog.askopenfilenames(
            parent=self.rahmen, title=self.t("pkg_fpkg_seite.choose_files"),
            filetypes=[(self.t("pkg_fpkg_seite.filetype_sources"), "*.pkg *.ffpkg *.ffpfsc *.ffpfs *.exfat"),
                       ("PKG", "*.pkg"), (self.t("filetype.all_files"), "*.*")])
        if pfade:
            self.quelle_waehlen([os.path.normpath(p) for p in pfade])

    def _ordner_waehlen(self) -> None:
        ordner = filedialog.askdirectory(parent=self.rahmen, title=self.t("pkg_fpkg_seite.choose_folder"),
                                         initialdir=self._startordner() or None)
        if ordner:
            self.quelle_waehlen([os.path.normpath(ordner)])

    def _startordner(self) -> str:
        try:
            return str(self.g._get_source_dialog_initial_dir() or "")
        except Exception:  # noqa: BLE001
            return ""

    def _abgelegt(self, ereignis) -> None:
        try:
            pfade = [os.path.normpath(p) for p in self.rahmen.tk.splitlist(ereignis.data)]
        except tk.TclError:
            return
        if pfade:
            self.quelle_waehlen(pfade)

    def _pfade_im_feld(self) -> "list[str]":
        return [os.path.normpath(p.strip().strip('"')) for p in self.quelle_var.get().split(os.pathsep) if p.strip()]

    def _quelle_eingegeben(self) -> None:
        """Ein von Hand getippter oder eingefuegter Pfad (mehrere mit ``os.pathsep`` getrennt)."""
        pfade = self._pfade_im_feld()
        if pfade:
            self.quelle_waehlen(pfade)

    def quelle_abgleichen(self) -> bool:
        """Vor STARTEN: Gilt, was im Quellfeld steht?

        Ein getippter Pfad gilt sonst erst mit der Eingabetaste. Ohne sie wandelte STARTEN das vorige Paket um, waehrend im Feld schon
        das naechste stand (Gesamtpruefung 28.12.2026). Steht etwas anderes im Feld, wird es jetzt uebernommen; gestartet wird erst
        beim naechsten Druck - bis dahin ist es eingelesen und zu sehen.
        """
        if self.quelle_var.get().strip() == self._quelle_gilt:
            return True
        pfade = self._pfade_im_feld()
        if not pfade:
            text = self.t("pkg_fpkg_seite.feld_leer")
            self._hinweis_setzen(text, fehler=True, neu=lambda: self.t("pkg_fpkg_seite.feld_leer"))
            self._meldung_in_bereich(text)
        elif self.quelle_waehlen(pfade).plattform is not None:
            self._meldung_in_bereich(self.t("pkg_fpkg_seite.neue_quelle"))
        return False

    def _quelle_aus_liste(self, pfad: str) -> None:
        """In der Paketliste angeklickt (oder in den Optionen entfernt, dann das naechste): Das Quellfeld zeigt dasselbe Paket."""
        if self.unterseite != UNTERSEITE_FPKG:
            return                                    # die Optionen des PS5-Bereichs blieben offen, das Feld zeigt laengst eine PS4-Quelle
        self._quelle_gilt = pfad
        self.quelle_var.set(pfad)
        if not pfad:
            self._hinweis_setzen("")

    def _hinweis_setzen(self, text: str, fehler: bool = False, neu: "Callable[[], str] | None" = None) -> None:
        """``neu`` bildet den Text beim Sprachwechsel noch einmal (er ist zusammengesetzt, ``umbeschriften`` kennt ihn nicht)."""
        c = self.c
        self._hinweis_text = text
        self._hinweis_farbe = c.get("fg_error", "#ff6b6b") if fehler else c["fg_secondary"]
        for satz in self._quellsaetze.values():
            try:
                label = satz["hinweis"]
                label.configure(text=self._hinweis_text, fg=self._hinweis_farbe)
                label._neu_beschriften = None if neu is None else (lambda: self._hinweis_setzen(neu(), fehler, neu))
                # Leer: keine leere Zeile unter dem Feld stehen lassen.
                if self._hinweis_text and not label.winfo_manager():
                    label.pack(fill="x", pady=(5, 0))
                elif not self._hinweis_text and label.winfo_manager():
                    label.pack_forget()
            except tk.TclError:
                pass
        # Eine zweizeilige Fehlermeldung braucht mehr Hoehe als die leere Zeile (gp5 R11D-1).
        self._mindesthoehe_planen()

    def _meldung_in_bereich(self, text: str) -> None:
        """Dieselbe Meldung auch ins Protokoll des gerade sichtbaren Bereichs - eine Fehlwahl bleibt nicht stumm."""
        aktiv = self._aktiv
        if aktiv is None:
            return
        try:
            aktiv._protokoll(text)
        except Exception:  # noqa: BLE001
            logger.debug("Meldung nicht ins Protokoll geschrieben", exc_info=True)

    def quelle_waehlen(self, pfade: "list[str]") -> "pkg_plattform.Erkennung":
        """Die gewaehlte Quelle gilt: erkennen, den passenden Bereich zeigen und ihm die Quelle geben.

        Nichts Erkennbares (keine bekannte Paketkennung, ein Ordner ohne Spiel und ohne ``.pkg``): eine klare Meldung,
        Bereich und Feld bleiben unveraendert.
        """
        t = self.t
        erg = pkg_plattform.erkennen(pfade)
        self.erkennung = erg
        if erg.plattform is None:
            ordner = any(os.path.isdir(p) for p in pfade)

            def unbekannt() -> str:
                grund = t("pkg_fpkg_seite.reason_nothing" if ordner else "pkg_fpkg_seite.reason_magic")
                return t("pkg_fpkg_seite.invalid", grund=grund)

            meldung = unbekannt()
            self._hinweis_setzen(meldung, fehler=True, neu=unbekannt)
            self._meldung_in_bereich(meldung)
            return erg
        self._quelle_gilt = os.pathsep.join(pfade)
        self.quelle_var.set(self._quelle_gilt)
        self._gewaehlt = True

        def erkannt() -> str:
            if erg.gemischt:
                return t("pkg_fpkg_seite.mixed", ps4=erg.anzahl_ps4, ps5=erg.anzahl_ps5)
            kennung = UNTERSEITE_PKG if erg.plattform == pkg_plattform.PS4 else UNTERSEITE_FPKG
            return t("pkg_fpkg_seite.detected", art=self._bereich_text(kennung), grund=erg.grund)

        text = erkannt()
        self._hinweis_setzen(text, neu=erkannt)
        if erg.plattform == pkg_plattform.PS4:
            fenster = self.pkg_zeigen()
            fenster.quelle_von_seite(erg.art, pfade)
        else:
            fenster = self.fpkg_zeigen()
            fenster._pakete_hinzufuegen(pfade, waehlen=True)
        if erg.gemischt:
            self._meldung_in_bereich(text)
        return erg

    # ------------------------------------------------------------------
    # Bereiche
    # ------------------------------------------------------------------
    #: Wie oft das Layout eines neu gebauten Bereichs vor dem Zeigen nachgezogen wird. Karten, Rollbereich und
    #: Spalten stellen ihre Breite erst auf ein Groessenereignis ein; meist reichen zwei Durchgaenge.
    _VORLEGEN_DURCHGAENGE = 4

    def _bauer(self, kennung: str) -> dict:
        """Was ein Bereich beim Bauen braucht: seine Karte und das Quellfeld darin (siehe ``karte_bauen``)."""
        return {"karte_bauer": self.karte_bauen,
                "quelle_bauer": lambda eltern, _k=kennung: self.quelle_zeile_bauen(eltern, _k)}

    def _vorlegen(self, win: "tk.Frame") -> "tk.Frame | None":
        """Legt einen neu gebauten Bereich an seinem endgueltigen Platz fertig aus, ohne dass man es sieht.

        Gemeldet am 30.10.2026: Beim ersten Klick auf PS5 PKG baute sich die Ansicht sichtbar auf - leere Flaeche,
        ein Geruest mit schmaler Karte, dann die endgueltige Breite und Stueck fuer Stueck der Inhalt. Beim zweiten
        Mal war sie schon geordnet, nichts sprang. Die runden Karten rechnen sich bei jeder Lage neu (sie nehmen den
        Hintergrund an ihrer Stelle auf); der Bereich darf also nicht an anderer Stelle vorbereitet und dann
        verschoben werden. Er steht deshalb gleich an seinem Platz, verdeckt: hinter dem bisherigen Bereich - oder,
        wenn es keinen gibt, unter einer Abdeckung. Zurueck kommt die Abdeckung (oder ``None``); der Aufrufer
        entfernt sie, nachdem der Bereich gepackt ist.
        """
        if getattr(win, "_vorgelegt", False):
            return None
        win._vorgelegt = True
        abdeckung = None
        try:
            # Beim ersten Klick steht die Seite eben erst im Raster: ohne diesen Durchgang waere der Bereich noch 1x1
            # gross, das Vorlegen unterbliebe und alles ordnete sich sichtbar danach (gemessen 31.10.2026: ~1 s).
            self.rahmen.update_idletasks()
            if int(self.bereich.winfo_width()) <= 1 or int(self.bereich.winfo_height()) <= 1:
                return None
            if self._sichtbar is None:
                abdeckung = tk.Frame(self.bereich, bg=self.c["bg_main"])
                abdeckung._sb_eigen = True
                abdeckung.place(x=0, y=0, relwidth=1, relheight=1)
            win.place(in_=self.bereich, x=0, y=0, relwidth=1, relheight=1)
            if abdeckung is not None:
                abdeckung.lift()
            else:
                win.lower()
            with self.bild.ruhen():
                for _ in range(self._VORLEGEN_DURCHGAENGE):
                    win.update_idletasks()
                    self.rahmen.update()
            win.place_forget()
        except tk.TclError:
            try:
                win.place_forget()
            except tk.TclError:
                pass
        return abdeckung

    #: Hoechstzahl der Durchgaenge, mit denen ein frisch gepackter Bereich unter der Abdeckung zur Ruhe kommt.
    _SETZEN_DURCHGAENGE = 8

    def _setzen_lassen(self) -> None:
        """Laesst Layout und Unterlegbilder eines frisch gepackten Bereichs unter der Abdeckung zur Ruhe kommen.

        Gemeldet am 31.10.2026: Der erste Klick auf PKG / FPKG zeigte sekundenlang eine sich neu ordnende Seite -
        jedes Unterlegen verschob Karten, das loeste das naechste aus (gemessen: 27 Durchgaenge in 0,9 s, sichtbar).
        Jetzt laufen sie, bevor die Abdeckung fällt; ein Durchgang ohne Wirkung (unter 3 ms) beendet es.
        """
        try:
            for _ in range(self._SETZEN_DURCHGAENGE):
                self.rahmen.update_idletasks()
                self.rahmen.update()
                t0 = time.perf_counter()
                self.bild.jetzt()
                if time.perf_counter() - t0 < 0.003:
                    break
        except tk.TclError:
            pass

    def _umschalten(self, kennung: str, win: "tk.Frame") -> None:
        abdeckung = self._vorlegen(win) if win.winfo_manager() != "pack" else None
        if self._sichtbar is not None and self._sichtbar is not win:
            self._sichtbar.pack_forget()
            self._geschrumpft = False
            self._letzter_versuch = None
        if win.winfo_manager() != "pack":
            win.pack(fill="both", expand=True)
        if abdeckung is not None:
            self._setzen_lassen()
            try:
                abdeckung.destroy()
            except tk.TclError:
                pass
        self._sichtbar = win
        self.unterseite = kennung
        self._bereich_merken(kennung)
        self._untertitel_aktualisieren()

    def _rest_fertig(self, fenster, geaendert: bool) -> None:
        """Wurde der Rest eines Bereichs eben eingeblendet (erste gueltige Wahl), steht er gleich fertig da.

        Ausgelegt und unterlegt wird noch vor dem naechsten Zeichnen, damit nichts aufblitzt oder springt: erst das
        Layout, dann das Hauptbild hinter jedem Teil (``Seitenbild.jetzt`` sonst erst im Leerlauf danach).
        """
        if not geaendert or not self._gewaehlt:
            return
        try:
            with self.bild.ruhen():
                for _ in range(2):
                    fenster.win.update_idletasks()
                    self.rahmen.update()
            self.bild.jetzt()
        except tk.TclError:
            pass

    def pkg_zeigen(self, vorgabe: str = "") -> "ps4_dump_image.Ps4DumpImageFenster":
        """Zeigt "PS4 PKG" (``ps4_dump_image``) - eine Vorgabe (aus der Bibliothek) wird gleich eingelesen."""
        h = self.h
        fenster = ps4_dump_image.oeffnen(self.g, h.UI_SCHRIFT, h.MONO_SCHRIFT, h.pt, vorgabe, master=self.bereich,
                                       **self._bauer(UNTERSEITE_PKG))
        kam_von_fpkg = self.unterseite == UNTERSEITE_FPKG
        self._aktiv = fenster
        fenster.vor_start = self.quelle_abgleichen
        if vorgabe:
            self._gewaehlt = True
            self._quelle_gilt = vorgabe.strip()
            self.quelle_var.set(vorgabe)
        geaendert = fenster.rest_zeigen(self._gewaehlt)
        self._umschalten(UNTERSEITE_PKG, fenster.win)
        self._rest_fertig(fenster, geaendert)
        self._nachziehen_planen()
        if kam_von_fpkg:
            # Die Angaben des PS5-Pakets in Seitenleiste und Info-Box gehoeren nicht zu "PS4 PKG".
            ps5_pkg_fenster.spielinfo_zuruecksetzen(self.g)
        fenster.spielinfo_nachziehen()
        self._vorbau_planen()
        return fenster

    #: Wartezeit, bis der andere Bereich im Leerlauf vorgebaut wird (nach dem Zeigen des ersten).
    _VORBAU_NACH_MS = 900

    def _vorbau_planen(self) -> None:
        if not self._vorbau_geplant:
            self._vorbau_geplant = True
            try:
                self.rahmen.after(self._VORBAU_NACH_MS, self._anderen_vorbauen)
            except tk.TclError:
                pass

    def _anderen_vorbauen(self) -> None:
        """Baut den Bereich, der gerade nicht sichtbar ist, im Leerlauf vor."""
        if self.unterseite == UNTERSEITE_PKG:
            self._fpkg_vorbauen()
        else:
            self._pkg_vorbauen()

    def _fpkg_vorbauen(self) -> None:
        """Baut und legt die PS5-Ansicht vor, solange der Anwender den PS4-Bereich liest.

        Gemessen am 30.10.2026: Der erste Wechsel auf PS5 PKG brauchte 0,66 s (Aufbau 0,1 s, erstes Auslegen 0,5 s),
        der zweite 0,08 s. Die Ansicht entsteht jetzt kurz nach dem Zeigen des anderen Bereichs, hinter ihm und
        ungepackt; das Zeigen packt sie nur noch. Ist die Seite dann nicht sichtbar (andere Ansicht) oder die
        PS5-Ansicht schon da, geschieht nichts - das Zeigen baut sie wie bisher.
        """
        try:
            if (not self.rahmen.winfo_exists() or not self.bereich.winfo_ismapped()
                    or getattr(self.g, ps5_pkg_fenster.FENSTER_ATTRIBUT, None) is not None):
                return
            h = self.h
            fenster = ps5_pkg_fenster.oeffnen(self.g, h.UI_SCHRIFT, h.MONO_SCHRIFT, h.pt, "", master=self.bereich,
                                            **self._bauer(UNTERSEITE_FPKG))
            fenster.rest_zeigen(self._gewaehlt)
            self._vorlegen(fenster.win)
        except tk.TclError:
            pass

    def _pkg_vorbauen(self) -> None:
        """Wie :meth:`_fpkg_vorbauen`, fuer den PS4-Bereich."""
        try:
            if (not self.rahmen.winfo_exists() or not self.bereich.winfo_ismapped()
                    or getattr(self.g, ps4_dump_image.FENSTER_ATTRIBUT, None) is not None):
                return
            h = self.h
            fenster = ps4_dump_image.oeffnen(self.g, h.UI_SCHRIFT, h.MONO_SCHRIFT, h.pt, "", master=self.bereich,
                                           **self._bauer(UNTERSEITE_PKG))
            fenster.rest_zeigen(self._gewaehlt)
            self._vorlegen(fenster.win)
        except tk.TclError:
            pass

    def fpkg_zeigen(self, vorgabe: str = "") -> "ps5_pkg_fenster.Ps5PkgFenster":
        """Zeigt "PS5 PKG" (``ps5_pkg_fenster``)."""
        h = self.h
        fenster = ps5_pkg_fenster.oeffnen(self.g, h.UI_SCHRIFT, h.MONO_SCHRIFT, h.pt, vorgabe, master=self.bereich,
                                        **self._bauer(UNTERSEITE_FPKG))
        self._aktiv = fenster
        fenster.vor_start, fenster.aus_liste_gewaehlt = self.quelle_abgleichen, self._quelle_aus_liste
        if vorgabe:
            self._gewaehlt = True
        geaendert = fenster.rest_zeigen(self._gewaehlt)
        self._umschalten(UNTERSEITE_FPKG, fenster.win)
        self._rest_fertig(fenster, geaendert)
        fenster.spielinfo_nachziehen()
        fenster.haken_nachziehen()
        self._nachziehen_planen()
        self._vorbau_planen()
        return fenster


def seite(gui) -> PkgFpkgSeite:
    """Die Seite des Programms - beim ersten Zeigen gebaut."""
    vorhanden = getattr(gui, SEITE_ATTRIBUT, None)
    if vorhanden is None:
        vorhanden = PkgFpkgSeite(gui)
        setattr(gui, SEITE_ATTRIBUT, vorhanden)
    return vorhanden


def zeigen(gui) -> PkgFpkgSeite:
    """Blendet die Seite im rechten Bereich ein. Nur beim allerersten Mal waehlt sie den zuletzt benutzten Bereich
    (Vorgabe PS5) von selbst - ein spaeterer Aufruf (ein erneuter Druck auf "7.") laesst den gewaehlten stehen."""
    s = seite(gui)
    gui._pkg_fpkg_seite_einblenden(s.rahmen)
    if not s.unterseite:
        if s._letzter_bereich() == UNTERSEITE_PKG:
            s.pkg_zeigen()
        else:
            s.fpkg_zeigen()
    return s
