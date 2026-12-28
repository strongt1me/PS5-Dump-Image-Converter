# -*- coding: utf-8 -*-
"""Gezeichnetes fuer die Bibliothek - Bilder und Rechenregeln, ohne Tk.

Die Bibliothek zeigt ihre Titel als Karten: abgerundete Flaechen mit Titelbild,
Plaketten, Chips und Knoepfen. Tk kennt weder runde Ecken noch Verlaeufe noch
Schatten. Was rund und weich aussehen soll, wird hier mit PIL gezeichnet -
vierfach gross und dann verkleinert, sonst stehen die Ecken als Treppe da. Der
**Text bleibt Tk**: Schrift, Zeilenhoehe und Zeichensatz sind die des Programms,
und sie folgen der Anzeigeskalierung von selbst. Eine mit PIL gesetzte Schrift
sah unter Windows, Linux und macOS je anders aus oder fehlte ganz.

Gerechnet und gezeichnet wird hier, platziert im Hauptprogramm. Die Trennung ist
Absicht: Jede Regel laesst sich so mit erfundenen Zahlen und ohne Fenster
pruefen (``test_bibliothek_zeichnen.py``).

Drei Gruppen:

* Farben (``mischen``, ``farbton_verschieben``, ``chip_farben``,
  ``knopf_farben``): leiten alles aus der Palette des gewaehlten Designs ab -
  die Karten sind in jedem der vier Designs lesbar, ohne eigene Farbtabelle.
  ``schrift_auf_bild`` haelt Schrift lesbar, die direkt auf einem
  Hintergrundbild steht - das Bild gehoert nicht zum Design.
* Bilder (``rund_rechteck``, ``akzent_knopf``, ``poster_bild``, ``plakette``,
  ``chevron``): fertige RGBA-Bilder, die Tk mit seinem eigenen Alphakanal
  ueber die Flaeche legt.
* Raster (``spalten_berechnen``, ``chips_verteilen``, ``text_umbrechen``,
  ``KartenMasse``): wie viele Spalten, wo ein Chip umbricht, wo der Titel
  endet und wie hoch eine Karte wird.
"""
from __future__ import annotations

import collections
import colorsys
import functools
import math
import threading
from dataclasses import dataclass
from typing import Callable

from PIL import Image, ImageChops, ImageDraw, ImageFilter

try:                                                    # Pillow >= 9.1
    _LANCZOS = Image.Resampling.LANCZOS
except AttributeError:                                  # pragma: no cover - alte Pillow
    _LANCZOS = Image.LANCZOS                            # type: ignore[attr-defined]

#: Wie fein gezeichnet wird, bevor verkleinert wird. Dieselbe Zahl wie
#: ``PS5ConverterGUI._ECKE_FEIN`` bei den Kartenecken des Hauptbereichs.
UEBERABTASTUNG = 4


# ---------------------------------------------------------------------------
# Farben
# ---------------------------------------------------------------------------

def hex_zu_rgb(farbe: str) -> tuple[int, int, int]:
    """``#rrggbb`` (oder ``#rgb``) als Zahlentripel; alles andere als Schwarz."""
    text = str(farbe or "").strip().lstrip("#")
    if len(text) == 3:
        text = "".join(zeichen * 2 for zeichen in text)
    try:
        return (int(text[0:2], 16), int(text[2:4], 16), int(text[4:6], 16))
    except (ValueError, IndexError):
        return (0, 0, 0)


def rgb_zu_hex(rgb) -> str:
    """Zahlentripel als ``#rrggbb`` - jeder Wert auf 0..255 begrenzt."""
    r, g, b = (max(0, min(255, int(round(wert)))) for wert in tuple(rgb)[:3])
    return "#%02x%02x%02x" % (r, g, b)


def mischen(a: str, b: str, anteil: float) -> str:
    """``a`` zu ``anteil`` (0..1) in Richtung ``b`` gemischt: 0 = a, 1 = b."""
    t = max(0.0, min(1.0, float(anteil)))
    ra, rb = hex_zu_rgb(a), hex_zu_rgb(b)
    return rgb_zu_hex(tuple(x * (1.0 - t) + y * t for x, y in zip(ra, rb)))


def farbton_verschieben(farbe: str, grad: float) -> str:
    """Dreht den Farbton um ``grad`` Grad; Helligkeit und Saettigung bleiben.

    Aus dem Blau eines Designs wird so das Violett am Ende des Verlaufs
    ("Starten"), aus dem Tuerkis ein Blau - ohne dass jedes Design einen
    zweiten Farbwert braucht.
    """
    r, g, b = (wert / 255.0 for wert in hex_zu_rgb(farbe))
    h, s, v = colorsys.rgb_to_hsv(r, g, b)
    h = (h + grad / 360.0) % 1.0
    return rgb_zu_hex(tuple(wert * 255.0 for wert in colorsys.hsv_to_rgb(h, s, v)))


def helligkeit(farbe: str) -> float:
    """Wahrgenommene Helligkeit 0..1 (Rec. 709) - zum Entscheiden, ob ein Design dunkel ist."""
    r, g, b = hex_zu_rgb(farbe)
    return (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255.0


def ist_dunkel(palette: dict[str, str]) -> bool:
    """Ob das Design eine dunkle Kartenflaeche hat (``bg_card``)."""
    return helligkeit(str(palette.get("bg_card", "#000000"))) < 0.5


def kontrastfarbe(grund: str) -> str:
    """Weiss oder Fast-Schwarz - was auf ``grund`` besser lesbar ist."""
    return "#ffffff" if helligkeit(grund) < 0.62 else "#101418"


def _leuchtdichte(farbe: str) -> float:
    def kanal(wert: int) -> float:
        v = wert / 255.0
        return v / 12.92 if v <= 0.03928 else ((v + 0.055) / 1.055) ** 2.4

    r, g, b = hex_zu_rgb(farbe)
    return 0.2126 * kanal(r) + 0.7152 * kanal(g) + 0.0722 * kanal(b)


def kontrastverhaeltnis(a: str, b: str) -> float:
    """Kontrastverhaeltnis zweier Farben nach WCAG 2 (1 = gleich, 21 = Schwarz auf Weiss)."""
    hell, dunkel = sorted((_leuchtdichte(a), _leuchtdichte(b)), reverse=True)
    return (hell + 0.05) / (dunkel + 0.05)


def lesbar_auf(text: str, fuellung: str, richtung: str, mindest: float = 4.5) -> str:
    """Zieht ``fuellung`` Schritt fuer Schritt nach ``richtung`` (Farbe), bis ``text`` darauf lesbar ist.

    Die Flaeche eines Chips ist ein Mischton aus Karte und Rollenfarbe. Bei
    einer mittelhellen Karte (das Design Metallisch) kam der Text darauf nur
    auf 3,3 : 1; die Flaeche wird dann dunkler, nicht der Text heller - so bleibt
    die Rollenfarbe erkennbar.
    """
    for _ in range(24):
        if kontrastverhaeltnis(text, fuellung) >= mindest:
            break
        fuellung = mischen(fuellung, richtung, 0.07)
    return fuellung


def lesbare_farbe(farbe: str, grund: str, mindest: float = 4.5) -> str:
    """Zieht ``farbe`` so weit vom ``grund`` weg, bis sie als Schrift darauf lesbar ist - zu Weiss oder zu Schwarz.

    Gegenstueck zu ``lesbar_auf``: Dort weicht die Flaeche, hier die Schrift. Gedacht fuer Farben, die eigentlich
    Flaechen faerben (das Rot der Fehlerknoepfe) und an einer Stelle als Schrift oder Zeichen dienen. Wer schon
    genug Kontrast hat, bleibt unveraendert; der Farbton bleibt erkennbar, weil nur aufgehellt oder abgedunkelt wird.
    """
    if kontrastverhaeltnis(farbe, grund) >= mindest:
        return farbe
    richtung = "#FFFFFF" if kontrastverhaeltnis("#FFFFFF", grund) >= kontrastverhaeltnis("#000000", grund) else "#000000"
    for _ in range(48):
        farbe = mischen(farbe, richtung, 0.06)
        if kontrastverhaeltnis(farbe, grund) >= mindest:
            return farbe
    return richtung


def streifenfarben(bild: "Image.Image", streifen: int = 0) -> tuple[str, ...]:
    """Die Mittelfarben senkrechter Streifen eines Ausschnitts.

    Das ist der Grund, auf dem eine Schrift steht, Stueck fuer Stueck. Ein Streifen ist so breit wie der Ausschnitt
    hoch (``streifen`` = 0), bei einer Zeile Schrift also etwa ein bis zwei Zeichen. Eine einzige Mittelfarbe genuegt
    nicht: Laeuft die Schrift ueber einen dunklen Streifen in einem
    hellen Bild, liegt der Mittelwert dazwischen, und ein Teil der Schrift bleibt unlesbar (ice-light, 05.12.2026:
    "ZIELFORMAT" halb auf Weiss). Gerechnet in einem Schritt (Verkleinern mit ``BOX`` mittelt je Streifen).
    """
    bild = bild.convert("RGB")
    breite, hoehe = bild.size
    if breite <= 0 or hoehe <= 0:
        return ()
    anzahl = max(1, int(round(breite / float(max(1, streifen or hoehe)))))
    klein = bild.resize((anzahl, 1), Image.Resampling.BOX if hasattr(Image, "Resampling") else Image.BOX)
    return tuple(rgb_zu_hex(klein.getpixel((i, 0))) for i in range(anzahl))


#: Ab diesem Kontrast bleibt eine Schrift auf dem Hintergrundbild so, wie das Design sie vorgibt (WCAG-Wert fuer
#: grosse Schrift; dieselbe Grenze wie bei den Beschriftungen der Seitenleiste seit 13.10.2026). Am 05.12.2026 an
#: allen 20 mitgelieferten Hauptbildern gemessen: Die hellen (porcelain, ice-light, frost-waves) bringen die helle
#: Schrift der dunklen Designs auf 1,0 bis 1,1 : 1, die meisten dunklen lassen jede Schrift ueber 3,8 : 1.
SCHRIFT_AUF_BILD_MINDEST = 3.0

#: Mehr Kontrast als dieser (WCAG fuer kleine Schrift) zaehlt beim Abwaegen nicht mehr: Sonst gewaenne eine Farbe,
#: die auf wenigen Streifen sehr stark und auf den uebrigen unlesbar ist.
_KONTRAST_GENUG = 4.5

#: Um so viel muss eine Ersatzfarbe ueber die ganze Schrift besser sein, damit sie die Farbe des Designs ersetzt.
#: Ohne diesen Abstand wuerde auf dunklen Bildern das Fast-Weiss der Designs (#F1F2F6) gegen reines Weiss getauscht,
#: und auf dem Standardbild navy-curves der graue Untertitel weiss (4 von 16 Streifen bei 2,8 bis 3,0 : 1, Weiss nur
#: 18 % besser; 05.12.2026 gemessen). Die wirklich unlesbaren Faelle liegen weit darueber (helle Bilder: Faktor 3
#: bis 4).
_ERSATZ_VORSPRUNG = 1.25

#: Ist die Farbe des Designs auf so vielen Streifen lesbar, bleibt sie ohne Abwaegen.
_LESBAR_GENUG = 0.9


def schrift_auf_bild(farbe: str, grund, gesperrt: bool = False,
                     mindest: float = SCHRIFT_AUF_BILD_MINDEST) -> str:
    """Die Schriftfarbe des Designs - oder Weiss bzw. Fast-Schwarz, wenn sie auf ``grund`` nicht lesbar waere.

    ``grund`` ist eine Farbe oder - besser - die Folge der Streifenfarben hinter der Schrift
    (:func:`streifenfarben`). Erreicht ``farbe`` auf mindestens 90 % der Streifen ``mindest`` : 1, bleibt sie - wo
    das Design schon lesbar ist, aendert sich nichts. Sonst wird ueber die ganze Schrift abgewogen: Jeder Streifen
    zaehlt mit seinem Kontrast, gedeckelt bei 4,5 : 1. Die bessere der beiden Ersatzfarben gewinnt nur mit Vorsprung
    (``_ERSATZ_VORSPRUNG``). Laeuft eine Schrift ueber Hell und Dunkel zugleich, bekommt so der groessere Teil seine
    lesbare Farbe - nicht der Streifen mit dem schlechtesten Wert (violet-waves, 05.12.2026: zwei Zeichen auf einer
    hellen Welle haetten eine sonst auf Dunkelblau stehende Zeile dunkel gemacht).

    Bewusst nicht :func:`kontrastfarbe`: Deren Grenze (Helligkeit 0,62) gibt mittelhellem Grau noch Weiss, das dort
    unter 3 : 1 bleibt (``#999999``: Weiss 2,8 : 1, Fast-Schwarz 6,5 : 1).

    ``gesperrt``: Gesperrte Schrift soll gedaempft bleiben - die Ersatzfarbe wird zu 35 % zur mittleren Farbe des
    Grunds gezogen.
    """
    gruende = (grund,) if isinstance(grund, str) else tuple(grund)
    if not gruende:
        return farbe
    if sum(1 for g in gruende if kontrastverhaeltnis(farbe, g) >= mindest) >= _LESBAR_GENUG * len(gruende):
        return farbe

    def lesbarkeit(f: str) -> float:
        return sum(min(kontrastverhaeltnis(f, g), _KONTRAST_GENUG) for g in gruende)

    hell, dunkel = "#ffffff", "#101418"
    ersatz = hell if lesbarkeit(hell) >= lesbarkeit(dunkel) else dunkel
    if lesbarkeit(ersatz) <= lesbarkeit(farbe) * _ERSATZ_VORSPRUNG:
        return farbe
    if gesperrt:
        mitte = rgb_zu_hex(tuple(sum(hex_zu_rgb(g)[k] for g in gruende) / len(gruende) for k in range(3)))
        return mischen(ersatz, mitte, 0.35)
    return ersatz


def chip_farben(palette: dict[str, str], art: str) -> dict[str, str | bool]:
    """Farben eines Chips: ``fuellung``, ``rand``, ``text`` und ``gestrichelt``.

    Arten: ``neutral`` (Format), ``ampr``, ``playgo``, ``backport``,
    ``assetpack``, ``unbekannt`` (gestrichelt, ohne Fuellung). Alles wird aus
    Kartenfarbe und den Rollenfarben des Designs gemischt: Eine Rolle, die in
    einem Design hell ist, bleibt es auch im Chip. (Die Plakette PS4/PS5 auf dem
    Titelbild ist ein eigenes Bild: ``plakette``.)
    """
    karte = str(palette.get("bg_card", "#1d1d23"))
    sekundaer = str(palette.get("fg_secondary", "#9a9ca6"))
    rollen = {"ampr": "fg_accent", "assetpack": "fg_accent",
              "playgo": "fg_success", "backport": "fg_warning"}
    dunkel = ist_dunkel(palette)
    richtung = "#000000" if dunkel else "#ffffff"
    if art in rollen:
        ton = str(palette.get(rollen[art], "#7fb2ff"))
        text = ton if dunkel else mischen(ton, "#000000", 0.25)
        return {"fuellung": lesbar_auf(text, mischen(karte, ton, 0.22 if dunkel else 0.16), richtung),
                "rand": mischen(karte, ton, 0.55 if dunkel else 0.45),
                "text": text, "gestrichelt": False}
    if art == "unbekannt":
        return {"fuellung": "", "rand": mischen(karte, sekundaer, 0.6),
                "text": sekundaer, "gestrichelt": True}
    # neutral - das Format. Etwas heller als die Karte, mit sichtbarem Rand.
    text = mischen(sekundaer, str(palette.get("fg_primary", "#ffffff")), 0.35)
    return {"fuellung": lesbar_auf(text, mischen(karte, sekundaer, 0.20), richtung),
            "rand": mischen(karte, sekundaer, 0.34), "text": text, "gestrichelt": False}


def knopf_farben(palette: dict[str, str], stil: str, zustand: str = "normal") -> dict[str, str | bool]:
    """Farben eines Knopfs in einem Zustand.

    ``stil``: ``akzent`` (Verlauf, "Starten"), ``flaeche`` und ``auswahl``
    (dunkle Flaeche mit Rand), ``chip`` (Filter, ausgeschaltet) und
    ``chip_an`` (Filter, gewaehlt). ``zustand``: ``normal``, ``hover``,
    ``gedrueckt``, ``gesperrt``.

    Returns:
        ``fuellung`` (bei ``akzent`` ``links``/``rechts`` statt dessen),
        ``rand``, ``text`` und ``glow`` (leer = kein Schein).
    """
    karte = str(palette.get("bg_card", "#1d1d23"))
    tief = str(palette.get("console_bg", "#121216"))
    rand = str(palette.get("border", "#34353d"))
    primaer = str(palette.get("fg_primary", "#f1f2f6"))
    sekundaer = str(palette.get("fg_secondary", "#9a9ca6"))
    akzent = str(palette.get("accent_btn", "#2e6be6"))
    akzent_hell = str(palette.get("fg_accent", "#7fb2ff"))
    dunkel = ist_dunkel(palette)

    if stil == "akzent":
        links, rechts = akzent, farbton_verschieben(akzent, 32.0)
        if zustand == "gesperrt":
            return {"links": mischen(karte, sekundaer, 0.16), "rechts": mischen(karte, sekundaer, 0.16),
                    "rand": mischen(rand, karte, 0.4), "text": mischen(sekundaer, karte, 0.30), "glow": ""}
        if zustand == "hover":
            links, rechts = mischen(links, "#ffffff", 0.16), mischen(rechts, "#ffffff", 0.16)
        elif zustand == "gedrueckt":
            links, rechts = mischen(links, "#000000", 0.20), mischen(rechts, "#000000", 0.20)
        return {"links": links, "rechts": rechts, "rand": "",
                "text": kontrastfarbe(mischen(links, rechts, 0.5)),
                "glow": akzent if zustand != "gedrueckt" else ""}

    if stil in ("chip_an",):
        fuellung = mischen(karte, akzent, 0.55 if dunkel else 0.95)
        umrandung = mischen(akzent, akzent_hell, 0.55)
        if zustand == "hover":
            fuellung = mischen(fuellung, "#ffffff", 0.10)
        text = kontrastfarbe(fuellung)
        return {"fuellung": fuellung, "rand": umrandung, "text": text, "glow": ""}

    # flaeche / auswahl / chip: dunkle Flaeche mit Rand
    fuellung = tief if stil != "chip" else mischen(tief, karte, 0.35)
    umrandung = rand
    text = primaer if stil != "chip" else mischen(primaer, sekundaer, 0.30)
    if zustand == "hover":
        fuellung = mischen(fuellung, akzent_hell, 0.10)
        umrandung = mischen(rand, akzent_hell, 0.55)
        text = primaer
    elif zustand == "gedrueckt":
        fuellung = mischen(fuellung, "#000000", 0.18) if dunkel else mischen(fuellung, "#000000", 0.08)
    elif zustand == "gesperrt":
        fuellung = mischen(karte, tief, 0.5)
        umrandung = mischen(rand, karte, 0.5)
        text = mischen(sekundaer, karte, 0.35)
    return {"fuellung": fuellung, "rand": umrandung, "text": text, "glow": ""}


# ---------------------------------------------------------------------------
# Bilder
# ---------------------------------------------------------------------------

def _rgba(farbe: str, alpha: int = 255) -> tuple[int, int, int, int]:
    r, g, b = hex_zu_rgb(farbe)
    return (r, g, b, max(0, min(255, int(alpha))))


def _maske(breite: int, hoehe: int, radius: float, ecken: tuple[bool, bool, bool, bool]
           = (True, True, True, True), ueber: int = UEBERABTASTUNG) -> "Image.Image":
    """Rundrechteck-Maske (``L``) in Zielgroesse, vierfach gezeichnet.

    ``ecken``: oben links, oben rechts, unten rechts, unten links - nicht
    gewaehlte bleiben eckig (das Titelbild ist nur oben rund).
    """
    gross = Image.new("L", (breite * ueber, hoehe * ueber), 0)
    zeichner = ImageDraw.Draw(gross)
    r = max(0.0, min(float(radius), breite / 2.0, hoehe / 2.0)) * ueber
    box = (0, 0, breite * ueber - 1, hoehe * ueber - 1)
    if r <= 0:
        zeichner.rectangle(box, fill=255)
    else:
        zeichner.rounded_rectangle(box, radius=r, fill=255, corners=ecken)
    return gross.resize((breite, hoehe), _LANCZOS)


def _rundpfad(breite: float, hoehe: float, radius: float, schritte: int = 12) -> list[tuple[float, float]]:
    """Stuetzpunkte der Randlinie eines Rundrechtecks, im Uhrzeigersinn ab oben links nach der Ecke."""
    r = max(0.0, min(radius, breite / 2.0, hoehe / 2.0))
    punkte: list[tuple[float, float]] = []
    mitten = ((breite - r, r, -90), (breite - r, hoehe - r, 0), (r, hoehe - r, 90), (r, r, 180))
    for cx, cy, start in mitten:
        for i in range(schritte + 1):
            winkel = math.radians(start + 90.0 * i / schritte)
            punkte.append((cx + r * math.cos(winkel), cy + r * math.sin(winkel)))
    punkte.append(punkte[0])
    return punkte


def _gestrichelt_zeichnen(bild: "Image.Image", breite: int, hoehe: int, radius: float, farbe: tuple[int, int, int, int],
                          strich: float, luecke: float, staerke: float, ueber: int) -> None:
    """Zeichnet die Randlinie als Strichfolge (auf das vierfach grosse Bild)."""
    zeichner = ImageDraw.Draw(bild)
    pfad = _rundpfad(breite * ueber - 1, hoehe * ueber - 1, radius * ueber, 16)
    laenge_strich, laenge_luecke = strich * ueber, luecke * ueber
    zu_laufen, malen = laenge_strich, True
    aktuell: list[tuple[float, float]] = [pfad[0]]
    for (x0, y0), (x1, y1) in zip(pfad, pfad[1:]):
        rest = math.hypot(x1 - x0, y1 - y0)
        if rest <= 0:
            continue
        dx, dy = (x1 - x0) / rest, (y1 - y0) / rest
        x, y = x0, y0
        while rest > 1e-6:
            schritt = min(rest, zu_laufen)
            x, y = x + dx * schritt, y + dy * schritt
            rest -= schritt
            zu_laufen -= schritt
            if malen:
                aktuell.append((x, y))
            if zu_laufen <= 1e-6:
                if malen and len(aktuell) > 1:
                    zeichner.line(aktuell, fill=farbe, width=max(1, int(round(staerke * ueber))),
                                  joint="curve")
                malen = not malen
                zu_laufen = laenge_strich if malen else laenge_luecke
                aktuell = [(x, y)] if malen else []
    if malen and len(aktuell) > 1:
        zeichner.line(aktuell, fill=farbe, width=max(1, int(round(staerke * ueber))), joint="curve")


#: Ab dieser Flaeche (Punkte) wird ein Rundungsbild aus neun Teilen zusammengesetzt, statt es vierfach gross zu
#: zeichnen und zu verkleinern. Bei Kartenflaechen (um 1000 x 800) dauerte allein das Verkleinern gut 100 ms je Karte;
#: eine Ansicht mit zwanzig Karten brauchte beim ersten Zeigen so ueber eine Sekunde (30.10.2026 gemessen).
NEUN_TEILE_AB = 60_000


def _rund_rechteck_neun_teile(breite: int, hoehe: int, radius: float, fuellung: str, rand: str,
                              randbreite: float, alpha: int, ueber: int) -> "Image.Image | None":
    """Dasselbe Bild wie :func:`_rund_rechteck_rechnen`, aber nur die vier Ecken werden fein gerechnet.

    Ein abgerundetes Rechteck ist ausserhalb seiner Ecken gleichmaessig: Die geraden Raender und die Mitte tragen in
    jeder Zeile bzw. Spalte dieselben Punkte. Gerechnet wird deshalb ein kleines Bild mit allen vier Ecken; die
    Ecken werden daraus kopiert, Raender und Mitte aus je einer Punktzeile gestreckt. ``None``, wenn das Bild fuer
    diesen Weg zu klein ist.
    """
    ecke = int(math.ceil(max(0.0, min(float(radius), breite / 2.0, hoehe / 2.0)))) + int(math.ceil(randbreite)) + 3
    klein_b = klein_h = 2 * ecke + 2
    if breite < klein_b + 8 or hoehe < klein_h + 8:
        return None
    klein = _rund_rechteck_rechnen(klein_b, klein_h, radius, fuellung, rand, randbreite, False, alpha, ueber)
    bild = Image.new("RGBA", (breite, hoehe), (0, 0, 0, 0))
    bild.paste(klein.crop((0, 0, ecke, ecke)), (0, 0))
    bild.paste(klein.crop((klein_b - ecke, 0, klein_b, ecke)), (breite - ecke, 0))
    bild.paste(klein.crop((0, klein_h - ecke, ecke, klein_h)), (0, hoehe - ecke))
    bild.paste(klein.crop((klein_b - ecke, klein_h - ecke, klein_b, klein_h)), (breite - ecke, hoehe - ecke))
    mitte_b, mitte_h = breite - 2 * ecke, hoehe - 2 * ecke
    nahe = Image.NEAREST
    bild.paste(klein.crop((ecke, 0, ecke + 1, ecke)).resize((mitte_b, ecke), nahe), (ecke, 0))
    bild.paste(klein.crop((ecke, klein_h - ecke, ecke + 1, klein_h)).resize((mitte_b, ecke), nahe),
               (ecke, hoehe - ecke))
    bild.paste(klein.crop((0, ecke, ecke, ecke + 1)).resize((ecke, mitte_h), nahe), (0, ecke))
    bild.paste(klein.crop((klein_b - ecke, ecke, klein_b, ecke + 1)).resize((ecke, mitte_h), nahe),
               (breite - ecke, ecke))
    bild.paste(klein.crop((ecke, ecke, ecke + 1, ecke + 1)).resize((mitte_b, mitte_h), nahe), (ecke, ecke))
    return bild


def _rund_rechteck_rechnen(breite: int, hoehe: int, radius: float, fuellung: str, rand: str,
                           randbreite: float, gestrichelt: bool, alpha: int, ueber: int) -> "Image.Image":
    """Die Rechnung hinter :func:`rund_rechteck` - vierfach gross zeichnen, dann verkleinern."""
    breite, hoehe = max(2, int(breite)), max(2, int(hoehe))
    if not gestrichelt and breite * hoehe >= NEUN_TEILE_AB:
        teile = _rund_rechteck_neun_teile(breite, hoehe, radius, fuellung, rand, randbreite, alpha, ueber)
        if teile is not None:
            return teile
    gross = Image.new("RGBA", (breite * ueber, hoehe * ueber), (0, 0, 0, 0))
    zeichner = ImageDraw.Draw(gross)
    r = max(0.0, min(float(radius), breite / 2.0, hoehe / 2.0)) * ueber
    box = (0, 0, breite * ueber - 1, hoehe * ueber - 1)
    if fuellung:
        zeichner.rounded_rectangle(box, radius=r, fill=_rgba(fuellung, alpha))
    if rand and randbreite > 0:
        if gestrichelt:
            _gestrichelt_zeichnen(gross, breite, hoehe, float(radius), _rgba(rand, alpha),
                                  strich=3.0, luecke=2.5, staerke=randbreite, ueber=ueber)
        else:
            zeichner.rounded_rectangle(box, radius=r, outline=_rgba(rand, alpha),
                                       width=max(1, int(round(randbreite * ueber))))
    return gross.resize((breite, hoehe), _LANCZOS)


#: Gemerkte Rundungsbilder (Schluessel: alle Argumente) und ihre Obergrenze in Byte. Gemessen am 11.10.2026: Jede
#: Umschaltung zwischen Ansichten und Aufgaben zeichnet alle runden Flaechen neu - 80 bis 120 Mal dieselbe Rundung, je
#: vierfach gross gezeichnet und mit LANCZOS verkleinert, zusammen 0,4 bis 0,6 s der 1,0 bis 1,6 s einer Umschaltung.
#: Dieselben Argumente ergeben dasselbe Bild, also wird es gemerkt. Grosse Bilder (Kartenflaechen) bleiben draussen:
#: Sie kommen selten wieder und wuerden den Speicher fuellen.
_RUND_MERKER: "collections.OrderedDict[tuple, Image.Image]" = collections.OrderedDict()
_RUND_MERKER_BYTES = 0
_RUND_MERKER_GRENZE = 32 * 1024 * 1024
_RUND_MERKER_EINZEL = 2 * 1024 * 1024
_RUND_MERKER_SCHLOSS = threading.Lock()


def rund_rechteck(breite: int, hoehe: int, radius: float, fuellung: str = "", rand: str = "",
                  randbreite: float = 1.0, *, gestrichelt: bool = False, alpha: int = 255,
                  ueber: int = UEBERABTASTUNG) -> "Image.Image":
    """Ein abgerundetes Rechteck als RGBA-Bild: Fuellung, Rand innen.

    Leere ``fuellung`` heisst durchsichtig (nur der Rand), leerer ``rand`` kein
    Rand. ``gestrichelt`` zeichnet den Rand als Strichfolge (Chip
    "Anpassungen unbekannt"). Die vier Ecken sind weich geglaettet; ausserhalb
    der Rundung ist das Bild durchsichtig - Tk legt es mit dem eigenen
    Alphakanal auf die Flaeche dahinter, ohne dass die Ecken wissen muessen,
    was dort liegt.

    Kleine Bilder werden gemerkt (siehe ``_RUND_MERKER``); der Aufrufer bekommt
    immer eine **eigene Kopie** und darf sie verandern (``alpha_composite`` auf
    das Ergebnis tun mehrere).
    """
    global _RUND_MERKER_BYTES
    schluessel = (int(breite), int(hoehe), float(radius), str(fuellung or ""), str(rand or ""), float(randbreite),
                  bool(gestrichelt), int(alpha), int(ueber))
    with _RUND_MERKER_SCHLOSS:
        gemerkt = _RUND_MERKER.get(schluessel)
        if gemerkt is not None:
            _RUND_MERKER.move_to_end(schluessel)
            return gemerkt.copy()
    bild = _rund_rechteck_rechnen(*schluessel[:2], schluessel[2], schluessel[3], schluessel[4], schluessel[5],
                                  schluessel[6], schluessel[7], schluessel[8])
    groesse = bild.width * bild.height * 4
    if groesse <= _RUND_MERKER_EINZEL:
        with _RUND_MERKER_SCHLOSS:
            if schluessel not in _RUND_MERKER:
                _RUND_MERKER[schluessel] = bild.copy()
                _RUND_MERKER_BYTES += groesse
            while _RUND_MERKER_BYTES > _RUND_MERKER_GRENZE and _RUND_MERKER:
                _schluessel, aelteste = _RUND_MERKER.popitem(last=False)
                _RUND_MERKER_BYTES -= aelteste.width * aelteste.height * 4
    return bild


def rund_rechteck_merker_leeren() -> None:
    """Leert die gemerkten Rundungsbilder (Tests; bei einem Designwechsel aendern sich die Schluessel von selbst)."""
    global _RUND_MERKER_BYTES
    with _RUND_MERKER_SCHLOSS:
        _RUND_MERKER.clear()
        _RUND_MERKER_BYTES = 0


def verlauf_rechteck(breite: int, hoehe: int, radius: float, links: str, rechts: str,
                     *, ueber: int = UEBERABTASTUNG) -> "Image.Image":
    """Ein abgerundetes Rechteck mit waagerechtem Farbverlauf (RGBA)."""
    breite, hoehe = max(2, int(breite)), max(2, int(hoehe))
    kurve = Image.new("RGB", (breite, 1))
    a, b = hex_zu_rgb(links), hex_zu_rgb(rechts)
    kurve.putdata([tuple(int(round(a[k] + (b[k] - a[k]) * (x / max(1, breite - 1)))) for k in range(3))
                   for x in range(breite)])
    flaeche = kurve.resize((breite, hoehe), Image.NEAREST).convert("RGBA")
    flaeche.putalpha(_maske(breite, hoehe, radius, ueber=ueber))
    return flaeche


def akzent_knopf(breite: int, hoehe: int, radius: float, links: str, rechts: str, glow: str = "",
                 *, glow_unschaerfe: float = 8.0, glow_versatz: float = 4.0, glow_staerke: float = 0.55,
                 rand_oben: float = 0.0) -> tuple["Image.Image", tuple[int, int]]:
    """Der Knopf "Starten": Verlauf mit weichem Schein darunter.

    Returns:
        ``(bild, (versatz_x, versatz_y))``. Das Bild ist groesser als der
        Knopf - der Schein braucht Platz um ihn herum. Der Knopf selbst sitzt
        im Bild bei ``(versatz_x, versatz_y)``; wer das Bild bei ``(x, y)``
        des Knopfes platzieren will, rueckt es um diesen Versatz nach links
        oben.
    """
    breite, hoehe = max(2, int(breite)), max(2, int(hoehe))
    if not glow:
        return verlauf_rechteck(breite, hoehe, radius, links, rechts), (0, 0)
    pad = int(math.ceil(glow_unschaerfe * 2.0))
    unten = pad + int(math.ceil(glow_versatz))
    oben = max(0, pad - int(math.floor(glow_versatz)))
    gesamt = Image.new("RGBA", (breite + 2 * pad, hoehe + oben + unten), (0, 0, 0, 0))
    schein = Image.new("L", gesamt.size, 0)
    schein.paste(_maske(breite, hoehe, radius), (pad, oben + int(round(glow_versatz))))
    schein = schein.filter(ImageFilter.GaussianBlur(glow_unschaerfe))
    schein = schein.point(lambda p: int(p * max(0.0, min(1.0, glow_staerke))))
    farbe = Image.new("RGBA", gesamt.size, _rgba(glow, 255))
    farbe.putalpha(schein)
    gesamt = Image.alpha_composite(gesamt, farbe)
    knopf = verlauf_rechteck(breite, hoehe, radius, links, rechts)
    gesamt.alpha_composite(knopf, (pad, oben))
    return gesamt, (pad, oben)


@functools.lru_cache(maxsize=16)
def _poster_maske(breite: int, hoehe: int, radius: float, ueber: int) -> "Image.Image":
    """Die Maske des Titelbilds (oben rund, unten eckig) - fuer alle Karten einer Groesse dieselbe.

    Gemerkt, weil jede Karte einer Bibliothek dieselbe braucht und das vierfache
    Zeichnen samt Verkleinern ein Drittel der Zeit eines Titelbilds kostet. Nie
    veraendern: Der Aufrufer legt sie nur ueber ein Bild.
    """
    return _maske(breite, hoehe, radius, (True, True, False, False), ueber)


def poster_bild(quelle: "Image.Image", breite: int, hoehe: int, radius: float,
                *, ueber: int = UEBERABTASTUNG) -> "Image.Image":
    """Das Titelbild einer Karte: formatfuellend zugeschnitten, oben abgerundet (RGBA).

    Ein Titelbild ist meist quadratisch (``icon0.png``, 512 x 512), manchmal
    nicht. Es wird wie ``object-fit: cover`` beschnitten - Mitte bleibt -,
    nie verzerrt. Unten bleibt es eckig: Dort schliesst die Karte an.
    """
    breite, hoehe = max(2, int(breite)), max(2, int(hoehe))
    bild = quelle.convert("RGBA")
    if bild.width <= 0 or bild.height <= 0:
        bild = Image.new("RGBA", (breite, hoehe), (0, 0, 0, 255))
    faktor = max(breite / bild.width, hoehe / bild.height)
    neu = (max(breite, int(round(bild.width * faktor))), max(hoehe, int(round(bild.height * faktor))))
    bild = bild.resize(neu, _LANCZOS)
    links, oben = (neu[0] - breite) // 2, (neu[1] - hoehe) // 2
    bild = bild.crop((links, oben, links + breite, oben + hoehe))
    maske = _poster_maske(breite, hoehe, float(radius), int(ueber))
    alt = bild.getchannel("A")
    bild.putalpha(ImageChops.multiply(alt, maske))
    return bild


def plakette(breite: int, hoehe: int, fuellung: str = "#0a0f1a", alpha: int = 205) -> "Image.Image":
    """Die Plakette PS4/PS5 oben links auf dem Titelbild: dunkel, halb durchsichtig, ganz rund."""
    return rund_rechteck(breite, hoehe, hoehe / 2.0, fuellung, "", alpha=alpha)


def chevron(groesse: int, farbe: str, staerke: float = 1.6, *, ueber: int = UEBERABTASTUNG) -> "Image.Image":
    """Der kleine Pfeil nach unten am Auswahlknopf (RGBA, quadratisch).

    Gezeichnet statt als Zeichen "v" oder Dreieck aus einer Schrift: Ein
    Zeichen aus einer Schrift sieht auf jedem System anders aus oder fehlt.
    """
    g = max(6, int(groesse))
    gross = Image.new("RGBA", (g * ueber, g * ueber), (0, 0, 0, 0))
    zeichner = ImageDraw.Draw(gross)
    s = g * ueber
    zeichner.line([(s * 0.18, s * 0.34), (s * 0.5, s * 0.68), (s * 0.82, s * 0.34)],
                  fill=_rgba(farbe), width=max(1, int(round(staerke * ueber))), joint="curve")
    return gross.resize((g, g), _LANCZOS)


def verlauf_senkrecht(breite: int, hoehe: int, oben: str, unten: str, stuetzen: tuple = ()) -> "Image.Image":
    """Ein Rechteck mit senkrechtem Farbverlauf (RGB), ohne Rundung.

    ``stuetzen``: ``((anteil, farbe), ...)`` zwischen 0 und 1 - weitere Farben auf dem Weg von ``oben`` nach ``unten``
    (die Kopfkarte haelt den Verlauf im Band ihrer Bedienelemente an, damit deren Grund nirgends eine Stufe zeigt).
    """
    breite, hoehe = max(1, int(breite)), max(1, int(hoehe))
    punkte = [(0.0, hex_zu_rgb(oben))] + [(max(0.0, min(1.0, float(a))), hex_zu_rgb(f)) for a, f in stuetzen] + [
        (1.0, hex_zu_rgb(unten))]
    punkte.sort(key=lambda p: p[0])
    werte = []
    for y in range(hoehe):
        t = y / max(1, hoehe - 1)
        for (a0, f0), (a1, f1) in zip(punkte, punkte[1:]):
            if t <= a1 or a1 >= 1.0:
                teil = 0.0 if a1 <= a0 else max(0.0, min(1.0, (t - a0) / (a1 - a0)))
                werte.append(tuple(int(round(f0[k] + (f1[k] - f0[k]) * teil)) for k in range(3)))
                break
    spalte = Image.new("RGB", (1, hoehe))
    spalte.putdata(werte)
    return spalte.resize((breite, hoehe), Image.NEAREST)


def farbe_ueber(grund: str, farbe: str, deckkraft: float) -> str:
    """``farbe`` mit ``deckkraft`` (0..1) ueber ``grund`` gelegt - was der Browser bei ``rgba(...)`` zeigt."""
    return mischen(grund, farbe, max(0.0, min(1.0, float(deckkraft))))


def rund_flaeche(breite: int, hoehe: int, radius: float, fuellung: tuple | None = None, rand: tuple | None = None,
                 randbreite: float = 1.0, *, gestrichelt: bool = False) -> "Image.Image":
    """Ein abgerundetes Rechteck, dessen Fuellung und Rand je eine eigene Deckkraft haben (RGBA).

    ``fuellung`` und ``rand``: ``(farbe, deckkraft)`` mit der Deckkraft zwischen 0 und 1 - oder ``None``. Der Rand liegt,
    wie im Browser, ueber der Fuellung.
    """
    breite, hoehe = max(2, int(breite)), max(2, int(hoehe))
    bild = Image.new("RGBA", (breite, hoehe), (0, 0, 0, 0))
    if fuellung and fuellung[0]:
        bild = rund_rechteck(breite, hoehe, radius, fuellung[0], "", alpha=int(round(255 * float(fuellung[1]))))
    if rand and rand[0] and randbreite > 0:
        bild.alpha_composite(rund_rechteck(breite, hoehe, radius, "", rand[0], randbreite, gestrichelt=gestrichelt,
                                           alpha=int(round(255 * float(rand[1])))))
    return bild


def leucht_karte(breite: int, hoehe: int, radius: float, *, oben: str, unten: str, stuetzen: tuple = (),
                 rand: tuple = ("", 0.0), randbreite: float = 1.0, ringe: tuple = (), ring_farbe: str = "",
                 kante_oben: tuple = ("", 0.0), aussen: int = 0) -> "Image.Image":
    """Eine Karte mit senkrechtem Verlauf, Rand und Leuchtrand aus Ringen (RGBA).

    Das Bild ist rundum ``aussen`` Pixel groesser als die Karte - dort liegen die Ringe. Wer die Karte bei ``(x, y)``
    haben will, setzt das Bild auf ``(x - aussen, y - aussen)``.

    Args:
        rand: ``(farbe, deckkraft)`` des Rands innen an der Kartenkante.
        ringe: ``((breite, deckkraft), ...)`` - Ringe um die Karte, jeder von der Kartenkante aus ``breite`` Pixel weit
            (im Browser: ``box-shadow: 0 0 0 <breite> rgba(...)``); sie liegen uebereinander.
        kante_oben: ``(farbe, deckkraft)`` einer Lichtkante von einem Pixel innen am oberen Rand.
    """
    breite, hoehe, aussen = max(2, int(breite)), max(2, int(hoehe)), max(0, int(aussen))
    gesamt = Image.new("RGBA", (breite + 2 * aussen, hoehe + 2 * aussen), (0, 0, 0, 0))
    if ring_farbe:
        for weite, deckkraft in sorted(ringe, key=lambda r: -float(r[0])):
            w = min(aussen, max(1, int(round(float(weite)))))
            maske = _maske(breite + 2 * w, hoehe + 2 * w, float(radius) + w)
            schicht = Image.new("RGBA", maske.size, _rgba(ring_farbe, 255))
            schicht.putalpha(maske.point(lambda p, d=float(deckkraft): int(p * d)))
            gesamt.alpha_composite(schicht, (aussen - w, aussen - w))
    maske = _maske(breite, hoehe, radius)
    flaeche = verlauf_senkrecht(breite, hoehe, oben, unten, stuetzen).convert("RGBA")
    flaeche.putalpha(maske)
    # Die Karte deckt, was die Ringe unter ihr gemalt haben: erst ausstanzen, dann auflegen.
    loch = Image.new("RGBA", flaeche.size, (0, 0, 0, 0))
    gesamt.paste(loch, (aussen, aussen), maske)
    gesamt.alpha_composite(flaeche, (aussen, aussen))
    if kante_oben[0] and kante_oben[1] > 0 and hoehe > 4:
        versetzt = Image.new("L", maske.size, 0)
        versetzt.paste(maske, (0, max(1, int(round(randbreite)))))
        linie = ImageChops.subtract(maske, versetzt)
        schicht = Image.new("RGBA", maske.size, _rgba(kante_oben[0], 255))
        schicht.putalpha(linie.point(lambda p, d=float(kante_oben[1]): int(p * d)))
        gesamt.alpha_composite(schicht, (aussen, aussen))
    if rand[0] and rand[1] > 0 and randbreite > 0:
        gesamt.alpha_composite(rund_rechteck(breite, hoehe, radius, "", rand[0], randbreite,
                                             alpha=int(round(255 * float(rand[1])))), (aussen, aussen))
    return gesamt


def schein_bild(breite: int, hoehe: int, radius: float, farbe: str, stufen: tuple, aussen: int) -> "Image.Image":
    """Der weiche Schein um eine Karte (RGBA) - nur der Schein, die Flaeche der Karte selbst bleibt frei.

    ``stufen``: ``((ausdehnung, unschaerfe, deckkraft), ...)`` wie im Browser ``box-shadow: 0 0 <unschaerfe> <ausdehnung>``.
    Das Bild ist rundum ``aussen`` Pixel groesser als die Karte.
    """
    breite, hoehe, aussen = max(2, int(breite)), max(2, int(hoehe)), max(1, int(aussen))
    groesse = (breite + 2 * aussen, hoehe + 2 * aussen)
    alpha = Image.new("L", groesse, 0)
    for ausdehnung, unschaerfe, deckkraft in stufen:
        w = max(0, int(round(float(ausdehnung))))
        form = Image.new("L", groesse, 0)
        form.paste(_maske(breite + 2 * w, hoehe + 2 * w, float(radius) + w), (aussen - w, aussen - w))
        # Der Browser nennt den Durchmesser der Unschaerfe, der Filter hier die Streuung: die Haelfte.
        form = form.filter(ImageFilter.GaussianBlur(max(0.1, float(unschaerfe) / 2.0)))
        alpha = ImageChops.lighter(alpha, form.point(lambda p, d=float(deckkraft): int(p * d)))
    innen = Image.new("L", groesse, 0)
    innen.paste(_maske(breite, hoehe, radius), (aussen, aussen))
    alpha = ImageChops.subtract(alpha, innen)
    bild = Image.new("RGBA", groesse, _rgba(farbe, 255))
    bild.putalpha(alpha)
    return bild


def gamepad_zeichen(groesse: int, farbe: str, staerke: float = 1.8, *, ueber: int = UEBERABTASTUNG) -> "Image.Image":
    """Das Zeichen im Abzeichen der Kopfkarte: ein Gamepad aus Linien (RGBA, quadratisch).

    Dieselbe Zeichnung wie das Sinnbild ``ck-pad`` der App auf einem Feld von 24 x 24: ein Rechteck mit runden Enden,
    links das Steuerkreuz, rechts zwei Punkte.
    """
    g = max(8, int(groesse))
    s = g * ueber / 24.0
    gross = Image.new("RGBA", (g * ueber, g * ueber), (0, 0, 0, 0))
    z = ImageDraw.Draw(gross)
    strich = max(1, int(round(staerke * s)))
    voll = _rgba(farbe)
    z.rounded_rectangle((2.5 * s, 7 * s, 21.5 * s, 17 * s), radius=5 * s, outline=voll, width=strich)
    z.line([(7.5 * s, 10.5 * s), (7.5 * s, 13.5 * s)], fill=voll, width=strich)
    z.line([(6 * s, 12 * s), (9 * s, 12 * s)], fill=voll, width=strich)
    for cx, cy in ((15.5, 11.0), (17.5, 13.0)):
        r = strich / 2.0
        z.ellipse((cx * s - r, cy * s - r, cx * s + r, cy * s + r), fill=voll)
    return gross.resize((g, g), _LANCZOS)


def abzeichen(groesse: int, radius: float, *, rand: tuple, innen: str, mitte: str, aussen_farbe: str,
              zeichen: "Image.Image | None" = None) -> "Image.Image":
    """Das Abzeichen links im Kopf einer Karte: ein Feld mit rundem Farbverlauf, Rand und einem Zeichen (RGBA).

    Der Verlauf geht von einem Punkt links oben (30 % / 15 %) nach aussen: ``innen`` -> ``mitte`` (bei 45 %) ->
    ``aussen_farbe``; die drei Farben sind schon mit dem Grund der Karte verrechnet.
    """
    g = max(8, int(groesse))
    a, m, e = hex_zu_rgb(innen), hex_zu_rgb(mitte), hex_zu_rgb(aussen_farbe)
    cx, cy = 0.30 * g, 0.15 * g
    weite = 1.2 * g * 1.0
    werte = []
    for y in range(g):
        for x in range(g):
            t = min(1.0, math.hypot(x - cx, y - cy) / weite)
            if t <= 0.45:
                k, f0, f1 = t / 0.45, a, m
            else:
                k, f0, f1 = (t - 0.45) / 0.55, m, e
            werte.append(tuple(int(round(f0[i] + (f1[i] - f0[i]) * k)) for i in range(3)))
    feld = Image.new("RGB", (g, g))
    feld.putdata(werte)
    bild = feld.convert("RGBA")
    bild.putalpha(_maske(g, g, radius))
    if rand[0] and rand[1] > 0:
        bild.alpha_composite(rund_rechteck(g, g, radius, "", rand[0], 1.0, alpha=int(round(255 * float(rand[1])))))
    if zeichen is not None:
        bild.alpha_composite(zeichen, ((g - zeichen.width) // 2, (g - zeichen.height) // 2))
    return bild


def banner_einblenden(karte: "Image.Image", banner: "Image.Image", *, anteil: float = 0.44, hoehe: int = 132,
                      versatz: int = 0, radius: float = 0.0, randbreite: int = 1) -> "Image.Image":
    """Legt das Bild rechts oben in eine Kopfkarte und blendet es nach links und unten aus.

    Wie in der App: Das Bild fuellt ``anteil`` der Breite und ``hoehe`` Pixel, formatfuellend und rechts buendig. Nach
    links ist es bei 0 % unsichtbar, bei 28 % zu 45 % da und ab 62 % ganz; nach unten laeuft es ab 72 % der Hoehe aus.
    (Die App legt dafuer zwei Verlaeufe in der Kartenfarbe darueber; hier wird das Bild selbst durchsichtig - das
    Ergebnis ist dasselbe, nur ohne Kante, wo die Karte darunter schon dunkler ist.) ``versatz``: Rand des Kartenbilds
    (Leuchtrand); ``radius``: die Rundung der Karte; der Kartenrand (``randbreite``) bleibt frei.
    """
    innen_b, innen_h = karte.width - 2 * versatz, karte.height - 2 * versatz
    b = max(2, int(round(innen_b * float(anteil))))
    h = max(2, min(int(hoehe), innen_h))
    quelle = banner.convert("RGB")
    faktor = max(b / quelle.width, h / quelle.height)
    neu = (max(b, int(round(quelle.width * faktor))), max(h, int(round(quelle.height * faktor))))
    quelle = quelle.resize(neu, _LANCZOS)
    links, oben = neu[0] - b, (neu[1] - h) // 2                      # rechts buendig, senkrecht mittig
    stueck = quelle.crop((links, oben, links + b, oben + h)).convert("RGBA")
    spalten = []
    for x in range(b):
        t = x / max(1, b - 1)
        if t <= 0.28:
            sichtbar = 0.45 * (t / 0.28)
        elif t <= 0.62:
            sichtbar = 0.45 + 0.55 * ((t - 0.28) / 0.34)
        else:
            sichtbar = 1.0
        spalten.append(int(round(255 * sichtbar)))
    zeilen = [255 if (y / max(1, h - 1)) <= 0.72 else int(round(255 * (1.0 - (y / max(1, h - 1) - 0.72) / 0.28)))
              for y in range(h)]
    quer = Image.new("L", (b, 1))
    quer.putdata(spalten)
    hoch = Image.new("L", (1, h))
    hoch.putdata(zeilen)
    deckung = ImageChops.multiply(quer.resize((b, h), Image.NEAREST), hoch.resize((b, h), Image.NEAREST))
    r = max(0, int(randbreite))
    form = Image.new("L", karte.size, 0)
    form.paste(_maske(max(2, innen_b - 2 * r), max(2, innen_h - 2 * r), max(0.0, float(radius) - r)),
               (versatz + r, versatz + r))
    lage = Image.new("RGBA", karte.size, (0, 0, 0, 0))
    lage.paste(stueck, (karte.width - versatz - b, versatz))
    maske = Image.new("L", karte.size, 0)
    maske.paste(deckung, (karte.width - versatz - b, versatz))
    lage.putalpha(ImageChops.multiply(maske, form))
    ergebnis = karte.copy()
    ergebnis.alpha_composite(lage)
    return ergebnis


# ---------------------------------------------------------------------------
# Raster
# ---------------------------------------------------------------------------

def spalten_berechnen(breite: int, mindest_karte: int, abstand: int, rand: int) -> tuple[int, int]:
    """Wie viele Spalten passen, und wie breit jede Karte wird.

    Die Karten fuellen die Breite: Bei mehr Platz wachsen sie, bis eine
    weitere Spalte hineinpasst. So steht rechts nie eine leere Flaeche.

    Returns:
        ``(spalten, kartenbreite)`` - mindestens eine Spalte, auch wenn die
        Flaeche schmaler als eine Karte ist (dann so breit wie die Flaeche).
    """
    nutz = int(breite) - 2 * int(rand)
    if nutz <= 0:
        return 1, max(1, int(mindest_karte))
    spalten = max(1, (nutz + abstand) // (mindest_karte + abstand))
    karte = (nutz - (spalten - 1) * abstand) // spalten
    return spalten, max(1, karte)


def text_umbrechen(text: str, messen: Callable[[str], int], breite: int, max_zeilen: int = 2) -> list[str]:
    """Bricht ``text`` auf ``breite`` Pixel um - hoechstens ``max_zeilen`` Zeilen.

    ``messen(text) -> int`` ist die Breite in Pixeln (``tkfont.Font.measure``).
    Was nicht mehr hineinpasst, wird mit ``…`` abgeschlossen; ein Wort, das
    allein breiter ist als eine Zeile, wird mitten im Wort getrennt. Leerer
    Text ergibt keine Zeilen.
    """
    rest = str(text or "").split()
    if not rest or breite <= 0 or max_zeilen <= 0:
        return []
    zeilen: list[str] = []
    aktuell = ""
    while rest and len(zeilen) < max_zeilen:
        wort = rest[0]
        probe = wort if not aktuell else aktuell + " " + wort
        if messen(probe) <= breite:
            aktuell = probe
            rest.pop(0)
            continue
        if aktuell:                                     # die Zeile ist voll - das Wort kommt in die naechste
            zeilen.append(aktuell)
            aktuell = ""
            continue
        # Ein einzelnes, zu langes Wort: Zeichen fuer Zeichen trennen
        stueck = ""
        for zeichen in wort:
            if stueck and messen(stueck + zeichen) > breite:
                break
            stueck += zeichen
        zeilen.append(stueck)
        if len(stueck) < len(wort):
            rest[0] = wort[len(stueck):]
        else:
            rest.pop(0)
    if aktuell and len(zeilen) < max_zeilen:
        zeilen.append(aktuell)
        aktuell = ""
    # Was nach der letzten erlaubten Zeile noch uebrig ist, wird mit "…" angedeutet.
    if (rest or aktuell) and zeilen:
        letzte = zeilen[-1].rstrip(" …")
        while letzte and messen(letzte + "…") > breite:
            letzte = letzte[:-1].rstrip()
        zeilen[-1] = letzte + "…"
    return zeilen


def chips_verteilen(breiten: list[int], verfuegbar: int, abstand: int,
                    max_zeilen: int = 2) -> tuple[list[list[int]], int]:
    """Verteilt Chips der Reihe nach auf Zeilen - hoechstens ``max_zeilen``.

    Returns:
        ``(zeilen, ausgelassen)``: je Zeile die Nummern der Chips; ``ausgelassen``
        zaehlt die Chips, die in keine Zeile mehr passten. Ein Chip, der allein
        breiter ist als die Zeile, steht trotzdem allein in seiner Zeile - er
        wird beschnitten dargestellt, aber nicht weggelassen.
    """
    zeilen: list[list[int]] = [[]]
    benutzt = 0
    ausgelassen = 0
    for nummer, breite in enumerate(breiten):
        noetig = breite if not zeilen[-1] else abstand + breite
        if zeilen[-1] and benutzt + noetig > verfuegbar:
            if len(zeilen) >= max_zeilen:
                ausgelassen += 1
                continue
            zeilen.append([])
            benutzt = 0
            noetig = breite
        zeilen[-1].append(nummer)
        benutzt += noetig
    return ([zeile for zeile in zeilen if zeile], ausgelassen)


def chips_mit_rest(breiten: list[int], rest_breite, verfuegbar: int, abstand: int,
                   max_zeilen: int = 2) -> tuple[list[list[int]], int]:
    """Wie :func:`chips_verteilen`, laesst aber nichts still weg: Der Rest wird als ``+N`` angedeutet.

    Passen nicht alle Chips in ``max_zeilen`` Zeilen, werden so viele **von vorn** gezeigt,
    wie samt einem Rest-Chip hineinpassen - in der Reihenfolge der Vorlage, ohne dass ein
    schmaler spaeterer Chip den Platz eines uebersprungenen breiten nimmt.

    Args:
        breiten: Breite je Chip.
        rest_breite: ``(anzahl) -> int`` - Breite des Rest-Chips "+anzahl".
        verfuegbar: Breite einer Zeile.
        abstand: Abstand zwischen zwei Chips.
        max_zeilen: Hoechstens so viele Zeilen.

    Returns:
        ``(zeilen, versteckt)``. Die Rest-Chip hat die Nummer ``len(breiten)`` und steht als
        letzter in der letzten Zeile; ``versteckt`` ist, wie viele Chips er vertritt (0 = alle
        gezeigt, dann gibt es keinen Rest-Chip).
    """
    zeilen, ausgelassen = chips_verteilen(breiten, verfuegbar, abstand, max_zeilen)
    if not ausgelassen:
        return zeilen, 0
    for gezeigt in range(len(breiten) - 1, -1, -1):
        versteckt = len(breiten) - gezeigt
        probe, uebrig = chips_verteilen(list(breiten[:gezeigt]) + [int(rest_breite(versteckt))],
                                        verfuegbar, abstand, max_zeilen)
        if not uebrig:
            return ([[len(breiten) if nummer == gezeigt else nummer for nummer in zeile]
                     for zeile in probe], versteckt)
    return zeilen, 0                                    # unerreichbar: gezeigt=0 passt immer (ein Chip steht allein)


#: Der grosse Knopf jeder Karte: "Infos & Metadaten".
KNOPF_INFO = "info"
#: Die kleinen Knopfzeilen darunter, je Quelle, von oben nach unten (Namen der ``KnopfSpec``). Eine Zeile mit einem Namen
#: fuellt die Breite, eine mit zweien teilt sie. Seit dem 25.12.2026 traegt eine Karte nur noch, was die Bibliothek selbst
#: tut; Starten, Loeschen, Ein- und Aushaengen erledigt auf der Konsole das PS5 Cooling & System Center.
KNOPFZEILEN: dict[str, tuple[tuple[str, ...], ...]] = {
    "pc": (("kopieren", "verschieben"), ("konvertieren", "pfad")),
    "ps5": (("holen",),),
}
#: Der Knopf, den nur das laufende Spiel hat - er steht unter den anderen.
KNOPF_BEENDEN = "beenden"


@dataclass(frozen=True)
class KartenAufteilung:
    """Wo in einer Karte was steht - alle Masse in Pixeln, von der Kartenkante aus."""

    breite: int
    hoehe: int
    innen_x: int           # linker Rand des Inhalts unter dem Titelbild
    innen_breite: int
    poster_hoehe: int
    titel_y: int
    titel_hoehe: int
    chips_y: int
    chips_hoehe: int
    info_y: int
    aktion_y: int          # die erste Zeile der kleinen Knoepfe
    knopf_hoehe: int       # der Knopf "Infos & Metadaten"
    aktion_hoehe: int      # ein kleiner Knopf
    poster_y: int = 0      # Oberkante des Titelbilds: der Kartenrand
    #: Alle Knopfzeilen: ``(y, hoehe, (name, ...))`` - siehe ``KNOPFZEILEN``.
    zeilen: tuple = ()
    knopf_luecke: int = 6  # zwischen zwei Knoepfen einer Zeile


@dataclass(frozen=True)
class KartenMasse:
    """Die Masse einer Karte bei einer Anzeigeskalierung.

    Alle Werte sind auf 100 % (96 dpi) geschrieben, wie sie an der Seite der
    App gemessen sind (Karte 269 breit bei vier Spalten), und werden mit
    ``faktor`` auf den Schirm umgerechnet (``tk scaling`` geteilt durch
    96/72). Zeilenhoehen kommen gemessen herein - eine Schrift ist je System
    anders hoch.
    """

    faktor: float = 1.0
    titel_zeile: int = 19          # gemessene Zeilenhoehe der Titelschrift (Pixel, schon skaliert)
    chip_zeile: int = 22           # gemessene Hoehe eines Chips (Pixel, schon skaliert)
    titel_zeilen: int = 2
    chip_zeilen: int = 2
    #: Eine Zeile mehr ganz unten: "Spiel beenden". Nur wenn eine der gezeigten Karten das laufende Spiel ist - alle Karten des
    #: Rasters sind gleich hoch, die uebrigen lassen die Zeile frei (unten, damit kein Loch zwischen ihren Knoepfen klafft).
    beenden: bool = False
    #: Die kleinen Knopfzeilen der gezeigten Karten (``KNOPFZEILEN`` der Quelle).
    knopfzeilen: tuple[tuple[str, ...], ...] = KNOPFZEILEN["pc"]

    def px(self, wert: float) -> int:
        return int(round(wert * self.faktor))

    @property
    def rand(self) -> int:
        """Abstand der Karten zum Rand der Flaeche: so viel, wie der Leuchtrand einer Karte braucht.

        Die Ringe um eine Karte reichen 6 Pixel ueber ihre Kante hinaus (``leuchtrand``); ohne diesen Platz schnitte die
        Flaeche sie an der ersten Spalte und der ersten Zeile ab.
        """
        return self.leuchtrand

    @property
    def leuchtrand(self) -> int:
        """Wie weit die Ringe um eine Karte ueber ihre Kante hinausreichen."""
        return self.px(6)

    @property
    def abstand(self) -> int:
        return self.px(16)

    @property
    def karte_min(self) -> int:
        return self.px(240)

    @property
    def ecke(self) -> int:
        return self.px(18)

    @property
    def polster(self) -> int:
        """Abstand des Inhalts von der Kartenkante: 15 Pixel Polster und der Rand."""
        return self.px(15) + self.randbreite

    @property
    def randbreite(self) -> int:
        """Der Kartenrand: 1 Pixel bei 100 %. Eine gewaehlte Karte hat denselben Rand in einer helleren Farbe - nichts verschiebt sich."""
        return max(1, self.px(1))

    @property
    def chip_luft(self) -> int:
        """Polster links und rechts in einem Chip."""
        return self.px(8)

    @property
    def chip_abstand(self) -> int:
        return self.px(5)

    @property
    def plakette_abstand(self) -> int:
        """Abstand der Plaketten (PS4/PS5, "laeuft") von der Kante des Titelbilds."""
        return self.px(10)

    def aufteilen(self, breite: int) -> KartenAufteilung:
        """Zerlegt eine Karte der Breite ``breite`` in ihre Bereiche."""
        b = int(breite)
        rb = self.randbreite
        poster = max(1, b - 2 * rb)                                  # quadratisch, ohne den Rand
        innen_x = self.polster
        innen_b = max(1, b - 2 * self.polster)
        poster_y = rb
        luft = self.px(9)                                            # zwischen Titel, Chips und den grossen Knoepfen
        titel_y = poster_y + poster + self.px(13)
        titel_h = self.titel_zeile * self.titel_zeilen
        chips_y = titel_y + titel_h + luft
        chips_h = self.chip_zeile * self.chip_zeilen + self.chip_abstand * (self.chip_zeilen - 1)
        knopf_h, aktion_h = self.px(38), self.px(33)
        luecke = self.px(6)
        zeilen: list[tuple[int, int, tuple[str, ...]]] = []
        y = chips_y + chips_h + luft
        info_y = y
        zeilen.append((y, knopf_h, (KNOPF_INFO,)))
        y += knopf_h
        y += luft
        aktion_y = y
        for nummer, namen in enumerate(self.knopfzeilen):
            if nummer:
                y += luecke
            zeilen.append((y, aktion_h, namen))
            y += aktion_h
        if self.beenden:
            y += luecke
            zeilen.append((y, aktion_h, (KNOPF_BEENDEN,)))
            y += aktion_h
        hoehe = y + self.px(15) + rb
        return KartenAufteilung(
            breite=b, hoehe=hoehe, innen_x=innen_x, innen_breite=innen_b, poster_hoehe=poster,
            titel_y=titel_y, titel_hoehe=titel_h, chips_y=chips_y, chips_hoehe=chips_h,
            info_y=info_y, aktion_y=aktion_y, knopf_hoehe=knopf_h,
            aktion_hoehe=aktion_h, poster_y=poster_y,
            zeilen=tuple(zeilen), knopf_luecke=luecke)
