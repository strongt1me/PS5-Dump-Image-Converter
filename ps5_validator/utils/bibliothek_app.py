# -*- coding: utf-8 -*-
"""Das Aussehen der Bibliothek: wie der Bereich "Spiele" der Cooling-Center-App.

Die Bibliothek des Programms sieht in jedem Design so aus wie die Seite
"Spiele" der App "PS5 Cooling & System Center": dunkelblaue Karten mit
blauem Leuchtrand, dieselben Knoepfe in derselben Anordnung, dieselben
Marken. Alle Farben, Groessen und Abstaende hier sind am 23.12.2026 an der
laufenden Seite der App gemessen (Fassung 2.16.0, Fenster 1440 x 900, 100 %)
- nicht geschaetzt. Wo der Browser eine Farbe halb durchsichtig ueber eine
andere legt (``rgba``), steht hier das Ergebnis: Tk kennt keine Deckkraft.

Dieses Modul kennt keine Programmtexte und keine Einstellungen. Es liefert

* ``PALETTE`` - die Rollenfarben, mit denen die Seite ihre Widgets faerbt,
* ``AppZeichner`` - Schriften, Knopf- und Markenfarben, Kartenbilder,
* ``KopfKarte`` - die Karte ueber dem Raster mit Abzeichen, Titel und Bild.
"""

from __future__ import annotations

import io
import tkinter as tk
import tkinter.font as tkfont
from typing import Any

from PIL import Image, ImageTk

from ps5_validator.utils import bibliothek_zeichnen as zeichnen
from ps5_validator.utils.bibliothek_raster import KnopfSpec, Zeichner

# ---------------------------------------------------------------------------
# Farben der App
# ---------------------------------------------------------------------------

SEITE = "#0b1220"                         # Grund der Seite
KARTE_OBEN, KARTE_UNTEN = "#0d1732", "#070d1f"   # senkrechter Verlauf jeder Karte
#: Die Farbe des Verlaufs dort, wo auf einer Karte Marken und Knoepfe stehen (untere Haelfte). Darueber werden die halb
#: durchsichtigen Farben der App verrechnet; der Unterschied zum genauen Ort (hoechstens 3 von 255 Stufen) ist unsichtbar.
KARTE_GRUND = zeichnen.mischen(KARTE_OBEN, KARTE_UNTEN, 0.70)
#: Der Grund hinter den Bedienelementen der Kopfkarte. Ein Widget hat in Tk eine einzige Grundfarbe - der Verlauf der
#: Kopfkarte bleibt deshalb auf der Hoehe ihrer Bedienelemente bei genau dieser Farbe stehen (``KopfKarte``).
KOPF_BAND = zeichnen.mischen(KARTE_OBEN, KARTE_UNTEN, 0.75)
BLAU = "#3880ff"                          # Rand und Leuchtrand der Karten: rgb(56,128,255)
TINTE, TINTE_2, GEDAEMPFT = "#f3f6fd", "#d3dbee", "#a9b5d0"
GRUEN = "#2bd96b"                         # Rand und Schein der Karte des laufenden Spiels
KNOPF, KNOPF_HOVER = "#1a2334", "#222c40"
AKZENT_LINKS, AKZENT_RECHTS, AKZENT_SCHEIN = "#2c72d2", "#7154e6", "#3987e5"
VERTIEFT = zeichnen.mischen(KOPF_BAND, "#060c1e", 0.72)     # Suchfeld und Klapplisten: rgba(6,12,30,.72)
TITELBILD_GRUND = "#0c1320"

#: Rand jeder Karte und die Ringe ihres Leuchtrands: ``(breite bei 100 %, deckkraft)`` von ``BLAU``.
KARTEN_RAND = 0.34
KARTEN_RINGE = ((1.0, 0.07), (3.0, 0.05), (6.0, 0.024))
KANTE_OBEN = ("#96beff", 0.09)            # Lichtkante innen am oberen Rand


def _ueber(grund: str, farbe: str, deckkraft: float) -> str:
    return zeichnen.farbe_ueber(grund, farbe, deckkraft)


#: Die Rollenfarben der Seite. Dieselben Namen wie in den Designs des Programms - die Bibliothek faerbt ihre Widgets
#: daraus, gleich welches Design gewaehlt ist.
PALETTE: dict[str, str] = {
    "bg_main": SEITE,
    "bg_card": KOPF_BAND,
    "console_bg": VERTIEFT,
    "poster_grund": TITELBILD_GRUND,
    "border": _ueber(KOPF_BAND, "#ffffff", 0.09),            # Haarlinie: rgba(255,255,255,.09)
    "karten_rand": _ueber(SEITE, BLAU, KARTEN_RAND),
    "fg_primary": TINTE,
    "fg_secondary": GEDAEMPFT,
    "fg_accent": "#9cc4ff",
    "accent_btn": AKZENT_SCHEIN,
    "fg_success": GRUEN,
    "fg_warning": "#ffd57b",
    "fg_error": "#ff9b9b",
    "bg_header": SEITE,
    "bg_input": VERTIEFT,
}

#: Marken einer Karte: ``art -> (ton, deckkraft fuellung, deckkraft rand, schrift)``. Der Rand liegt ueber der Fuellung.
_MARKEN: dict[str, tuple[str, float, float, str]] = {
    "neutral": ("#ffffff", 0.07, 0.20, TINTE_2),
    "backport": ("#fab219", 0.16, 0.38, "#ffd57b"),
    "ampr": ("#3987e5", 0.16, 0.40, "#9cc4ff"),
    "assetpack": ("#3987e5", 0.16, 0.40, "#9cc4ff"),
    "zstd": ("#2ecc71", 0.16, 0.42, "#8ff0b5"),
    "playgo": ("#199e70", 0.16, 0.40, "#7fe0bc"),
    "gedumpt": ("#199e70", 0.16, 0.40, "#7fe0bc"),
}

#: Schriften: ``rolle -> (pixel bei 100 %, gewicht wie in der App)``.
_SCHRIFTEN: dict[str, tuple[float, int]] = {
    "titel": (14.5, 700), "chip": (10.5, 800), "plakette": (11.0, 800),
    "knopf": (13.5, 600), "knopf_fett": (13.5, 600), "knopf_klein": (11.5, 600),
    "klein": (12.5, 400), "klein_fett": (12.5, 700),
    "kopf_titel": (26.0, 800), "kopf_unter": (15.0, 400),
    "eingabe": (13.5, 400), "filter": (12.5, 600), "auswahl": (13.0, 400),
}

#: Hoehe der Knoepfe als Widget (Kopfkarte), bei 100 %.
_KNOPF_HOEHEN = {"chip": 35, "chip_an": 35, "auswahl": 38}


class AppZeichner(Zeichner):
    """Der Zeichner der Bibliothek: Schriften, Farben und Kartenbilder wie in der App."""

    GLOW_UNSCHAERFE = 10.0                # box-shadow: 0 8px 20px rgba(57,135,229,.28)
    GLOW_VERSATZ = 8.0
    GLOW_STAERKE = 0.28

    #: Die Schrift der App (ihr ``font-family`` beginnt mit "Segoe UI"). Fehlt sie (Linux, macOS), bleibt die
    #: Oberflaechenschrift des Programms.
    APP_SCHRIFT = "Segoe UI"

    def __init__(self, *args: Any, **kwargs: Any) -> None:
        super().__init__(*args, **kwargs)
        self._familien: set[str] | None = None
        if self._familie_da(self.APP_SCHRIFT):
            self.familie = self.APP_SCHRIFT

    # --- Schriften -------------------------------------------------------------------------------------
    def _familie_da(self, name: str) -> bool:
        if self._familien is None:
            try:
                self._familien = {str(f) for f in tkfont.families(root=self.wurzel)}
            except tk.TclError:
                self._familien = set()
        return name in self._familien

    def schrift_angabe(self, rolle: str) -> tuple[str, int, str]:
        """Familie, Groesse in Pixeln (negativ, wie Tk es verlangt) und Gewicht.

        Die App schreibt Gewichte, die Tk nicht kennt: 600 und 800. Unter Windows gibt es dafuer eigene Schnitte der
        Oberflaechenschrift ("Segoe UI Semibold", "Segoe UI Black" - der Browser nimmt fuer 800 den naechstschwereren);
        wo sie fehlen, steht fett.
        """
        if rolle not in _SCHRIFTEN:
            return super().schrift_angabe(rolle)
        pixel, gewicht = _SCHRIFTEN[rolle]
        groesse = -max(6, int(pixel * self.faktor * (self._pt(10.0) / 10.0) + 0.5))
        if gewicht >= 800 and self._familie_da(self.familie + " Black"):
            return (self.familie + " Black", groesse, "normal")
        if gewicht == 600 and self._familie_da(self.familie + " Semibold"):
            return (self.familie + " Semibold", groesse, "normal")
        return (self.familie, groesse, "bold" if gewicht >= 600 else "normal")

    def knopf_schrift(self, spec: KnopfSpec) -> str:
        if spec.stil == "auswahl":
            return "auswahl"
        return super().knopf_schrift(spec)

    # --- Knoepfe ---------------------------------------------------------------------------------------
    def knopf_radius(self, stil: str, hoehe: int) -> float:
        if stil in ("chip", "chip_an"):
            return hoehe / 2.0
        return float(self.px(9 if stil == "auswahl" else 11))

    def knopf_luft(self, stil: str) -> int:
        return self.px(13 if stil in ("chip", "chip_an", "auswahl") else 18)

    def knopf_hoehe(self, stil: str) -> float:
        return _KNOPF_HOEHEN.get(stil, 44)

    def knopf_farben(self, stil: str, zustand: str = "normal") -> dict[str, Any]:
        """Farben eines Knopfs.

        Stile: ``akzent`` (der blaue Knopf), ``flaeche`` (die Knoepfe einer Karte), ``geist`` (ohne Flaeche,
        "Aktualisieren"), ``auswahl`` (Klappliste), ``chip`` und ``chip_an`` (Filter). Ein gesperrter Knopf ist in der
        App derselbe Knopf mit 42 % Deckkraft (``akzent``: 55 %).
        """
        if stil == "akzent":
            links, rechts, text, schein = AKZENT_LINKS, AKZENT_RECHTS, "#ffffff", AKZENT_SCHEIN
            if zustand == "gesperrt":
                return {"links": _ueber(KARTE_GRUND, links, 0.55), "rechts": _ueber(KARTE_GRUND, rechts, 0.55),
                        "rand": "", "text": _ueber(KARTE_GRUND, text, 0.55), "glow": ""}
            if zustand == "hover":
                links, rechts = _ueber(links, "#ffffff", 0.10), _ueber(rechts, "#ffffff", 0.10)
            elif zustand == "gedrueckt":
                links, rechts, schein = _ueber(links, "#000000", 0.16), _ueber(rechts, "#000000", 0.16), ""
            return {"links": links, "rechts": rechts, "rand": "", "text": text, "glow": schein}
        if stil in ("chip", "chip_an"):
            if stil == "chip_an":
                fuellung, text = _ueber(KOPF_BAND, "#3b82f6", 0.18), TINTE
                rand = _ueber(fuellung, "#3b82f6", 0.40)
            else:
                fuellung, text = _ueber(KOPF_BAND, "#142246", 0.90), TINTE_2
                rand = _ueber(fuellung, "#ffffff", 0.22 if zustand in ("hover", "gedrueckt") else 0.09)
            if zustand == "gesperrt":
                fuellung, rand, text = (_ueber(KOPF_BAND, f, 0.42) for f in (fuellung, rand, text))
            return {"fuellung": fuellung, "rand": rand, "text": text, "glow": ""}
        if stil == "auswahl":
            rand = _ueber(VERTIEFT, "#ffffff", 0.22 if zustand in ("hover", "gedrueckt") else 0.09)
            fuellung, text = VERTIEFT, TINTE
            if zustand == "gesperrt":
                rand, text = _ueber(KOPF_BAND, rand, 0.42), _ueber(KOPF_BAND, text, 0.42)
            return {"fuellung": fuellung, "rand": rand, "text": text, "glow": ""}
        if stil == "geist":
            aktiv = zustand in ("hover", "gedrueckt")
            fuellung = _ueber(KOPF_BAND, "#ffffff", 0.05) if aktiv else ""
            rand = _ueber(KOPF_BAND, "#ffffff", 0.22 if aktiv else 0.09)
            text = TINTE
            if zustand == "gesperrt":
                rand, text = _ueber(KOPF_BAND, rand, 0.42), _ueber(KOPF_BAND, text, 0.42)
            return {"fuellung": fuellung, "rand": rand, "text": text, "glow": ""}
        # flaeche - und jeder unbekannte Stil
        aktiv = zustand in ("hover", "gedrueckt")
        fuellung = KNOPF_HOVER if aktiv else KNOPF
        if zustand == "gedrueckt":
            fuellung = _ueber(fuellung, "#000000", 0.14)
        rand = _ueber(fuellung, "#ffffff", 0.22 if aktiv else 0.09)
        text = TINTE
        if zustand == "gesperrt":
            fuellung, rand, text = (_ueber(KARTE_GRUND, f, 0.42) for f in (fuellung, rand, text))
        return {"fuellung": fuellung, "rand": rand, "text": text, "glow": ""}

    # --- Marken ----------------------------------------------------------------------------------------
    def chip_farben(self, art: str) -> dict[str, Any]:
        if art == "unbekannt":
            return {"fuellung": "", "rand": _ueber(KARTE_GRUND, "#ffffff", 0.18), "text": GEDAEMPFT,
                    "gestrichelt": True}
        ton, d_fuellung, d_rand, text = _MARKEN.get(art, _MARKEN["neutral"])
        fuellung = _ueber(KARTE_GRUND, ton, d_fuellung)
        return {"fuellung": fuellung, "rand": _ueber(fuellung, ton, d_rand), "text": text, "gestrichelt": False}

    # --- Karten ----------------------------------------------------------------------------------------
    def karten_masse(self, beenden: bool = False,
                     knopfzeilen: tuple[tuple[str, ...], ...] = zeichnen.KNOPFZEILEN["pc"]) -> zeichnen.KartenMasse:
        f = self.faktor
        return zeichnen.KartenMasse(faktor=f, titel_zeile=max(self.zeilenhoehe("titel"), int(18.85 * f + 0.5)),
                                    chip_zeile=int(21.75 * f + 0.5), beenden=beenden, knopfzeilen=knopfzeilen)

    def karten_ueberstand(self, masse: zeichnen.KartenMasse) -> int:
        return masse.leuchtrand

    def karten_bild(self, breite: int, hoehe: int, masse: zeichnen.KartenMasse, zustand: str) -> "Image.Image":
        f = self.faktor
        if zustand == "laeuft":
            rand, ring_farbe, ringe = (GRUEN, 1.0), GRUEN, ((1.0, 1.0),)
        elif zustand == "gewaehlt":
            rand, ring_farbe = ("#6aa5ff", 1.0), BLAU
            ringe = ((1.0, 0.30), (3.0, 0.12), (6.0, 0.05))
        else:
            rand, ring_farbe, ringe = (BLAU, KARTEN_RAND), BLAU, KARTEN_RINGE
        return zeichnen.leucht_karte(
            breite, hoehe, masse.ecke, oben=KARTE_OBEN, unten=KARTE_UNTEN, rand=rand,
            randbreite=float(masse.randbreite), ringe=tuple((max(1.0, w * f), d) for w, d in ringe),
            ring_farbe=ring_farbe, kante_oben=KANTE_OBEN, aussen=masse.leuchtrand)

    def schein_ueberstand(self, masse: zeichnen.KartenMasse) -> int:
        return self.px(36)

    def karten_schein(self, breite: int, hoehe: int, masse: zeichnen.KartenMasse,
                      staerke: float = 1.0) -> "Image.Image | None":
        """Der gruene Schein um das laufende Spiel: ``0 0 14px rgba(43,217,107,.5), 0 0 34px rgba(43,217,107,.22)``."""
        f = self.faktor
        return zeichnen.schein_bild(breite, hoehe, masse.ecke, GRUEN,
                                    ((0.0, 14.0 * f, 0.5 * staerke), (0.0, 34.0 * f, 0.22 * staerke)),
                                    self.schein_ueberstand(masse))

    def plaketten_masse(self, text: str) -> tuple[int, int]:
        return self.messen("plakette", text) + self.px(22), int(24.5 * self.faktor + 0.5)

    def plaketten_bild(self, breite: int, hoehe: int, art: str) -> "Image.Image":
        if art == "laeuft":
            return zeichnen.rund_rechteck(breite, hoehe, hoehe / 2.0, "#0ca30c", "")
        return zeichnen.rund_flaeche(breite, hoehe, hoehe / 2.0, ("#090f1e", 0.82), ("#ffffff", 0.18),
                                     max(1.0, self.faktor))

    # --- Kopfkarte -------------------------------------------------------------------------------------
    def kopf_bild(self, breite: int, hoehe: int, band: tuple[int, int],
                  banner: "Image.Image | None" = None) -> "Image.Image":
        """Das Bild der Kopfkarte samt Leuchtrand, fertig auf den Grund der Seite gelegt (RGB).

        ``band``: von wo bis wo (Pixel von der Oberkante des Bilds) die Bedienelemente der Karte stehen - dort hat der
        Verlauf genau die Farbe ``KOPF_BAND``.
        """
        aussen = self.px(6)
        b, h = max(8, breite - 2 * aussen), max(8, hoehe - 2 * aussen)
        radius = self.px(20)
        von = max(0.0, min(1.0, (band[0] - aussen) / float(h)))
        bis = max(von, min(1.0, (band[1] - aussen) / float(h)))
        karte = zeichnen.leucht_karte(
            b, h, radius, oben=KARTE_OBEN, unten=KARTE_UNTEN, stuetzen=((von, KOPF_BAND), (bis, KOPF_BAND)),
            rand=(BLAU, KARTEN_RAND), randbreite=float(max(1, self.px(1))),
            ringe=tuple((max(1.0, w * self.faktor), d) for w, d in KARTEN_RINGE), ring_farbe=BLAU,
            kante_oben=KANTE_OBEN, aussen=aussen)
        if banner is not None:
            karte = zeichnen.banner_einblenden(karte, banner, anteil=0.44, hoehe=self.px(132), versatz=aussen,
                                               radius=radius, randbreite=max(1, self.px(1)))
        flach = Image.new("RGBA", karte.size, zeichnen.hex_zu_rgb(SEITE) + (255,))
        flach.alpha_composite(karte)
        return flach.convert("RGB")

    def abzeichen_bild(self, groesse: int) -> "Image.Image":
        """Das Abzeichen der Kopfkarte: ein Gamepad auf einem blauen Feld (48 x 48 bei 100 %)."""
        grund = KARTE_OBEN
        zeichen = zeichnen.gamepad_zeichen(int(groesse * 0.5), "#e3eeff", 1.8)
        return zeichnen.abzeichen(
            groesse, self.px(13), rand=("#78aaff", 0.55), innen=_ueber(grund, "#5096ff", 0.55),
            mitte=_ueber(grund, "#163caa", 0.55), aussen_farbe=_ueber(grund, "#091640", 0.90), zeichen=zeichen)


# ---------------------------------------------------------------------------
# Die Kopfkarte
# ---------------------------------------------------------------------------

_BANNER: list["Image.Image | None"] = []


def banner_bild() -> "Image.Image | None":
    """Das Bild rechts in der Kopfkarte - einmal entpackt; ``None``, wenn es sich nicht lesen laesst."""
    if not _BANNER:
        bild = None
        try:
            from ps5_validator.utils import bibliothek_bannerbild  # noqa: PLC0415 - 160 KB Daten erst bei Bedarf

            with Image.open(io.BytesIO(bibliothek_bannerbild.daten())) as quelle:
                bild = quelle.convert("RGB")
        except (ImportError, OSError, ValueError):
            bild = None
        _BANNER.append(bild)
    return _BANNER[0]


class KopfText:
    """Ein Text der Kopfkarte, ansprechbar wie ein Label: ``configure(text=...)``, ``cget("text")``.

    Die Seite fuehrt Titel und Zaehlzeile wie Labels (Sprachwechsel, Zaehlung, Tests) - auf der Karte sind sie aber
    Schrift auf einer Zeichenflaeche. Farben, die jemand setzt, gelten der Schrift; ein Hintergrund hat sie nicht.
    """

    def __init__(self, karte: "KopfKarte", name: str) -> None:
        self._karte, self._name = karte, name

    def configure(self, cnf: Any = None, **kwargs: Any) -> None:
        werte = dict(cnf or {}, **kwargs)
        if "text" in werte:
            self._karte.beschriften(**{self._name: str(werte["text"])})
        farbe = werte.get("fg", werte.get("foreground"))
        if farbe:
            self._karte.schriftfarbe(self._name, str(farbe))

    config = configure

    def cget(self, key: str) -> Any:
        if key == "text":
            return self._karte.titel_text() if self._name == "titel" else self._karte.unter_text()
        if key in ("fg", "foreground"):
            return self._karte.schriftfarbe_von(self._name)
        if key in ("bg", "background"):
            return str(self._karte.kopf.cget("bg"))
        raise tk.TclError('unknown option "-%s"' % key)

    def winfo_manager(self) -> str:
        """Wie bei einem Label: leer, solange der Kopf der Karte nirgends steht."""
        try:
            return str(self._karte.kopf.winfo_manager())
        except tk.TclError:
            return ""

    def __getitem__(self, key: str) -> Any:
        return self.cget(key)

    def winfo_exists(self) -> bool:
        try:
            return bool(self._karte.winfo_exists())
        except tk.TclError:
            return False


class KopfKarte(tk.Frame):
    """Die Karte ueber dem Raster: Abzeichen, Titel, Zaehlzeile, rechts ein Bild - darunter die Bedienelemente.

    Hinter allem liegt ein Label mit dem Bild der ganzen Karte (Verlauf, Rand, Leuchtrand, Bild rechts). ``kopf`` ist
    eine Zeichenflaeche, die denselben Ausschnitt dieses Bilds zeigt und darauf Abzeichen und Schrift traegt; ``inhalt``
    ist ein gewoehnlicher Rahmen in der Farbe ``KOPF_BAND``, in den die Seite ihre Zeilen legt (Suche, Filter, ...).
    Die Hoehe der Karte folgt ihrem Inhalt.
    """

    def __init__(self, master: tk.Misc, zeichner: AppZeichner, *, titel: str = "", unter: str = "",
                 banner: "Image.Image | None" = None, grund: str = "bg_main") -> None:
        self._z = zeichner
        self._grund = grund
        self._banner = banner
        self._titel, self._unter = titel, unter
        p = zeichner.palette
        super().__init__(master, bg=p.get(grund, SEITE), bd=0, highlightthickness=0)
        self._hintergrund = tk.Label(self, bd=0, highlightthickness=0, padx=0, pady=0, bg=p.get(grund, SEITE))
        self._hintergrund.place(x=0, y=0, relwidth=1.0, relheight=1.0)
        z = zeichner
        aussen = z.px(6) + max(1, z.px(1))               # Leuchtrand und Kartenrand
        seite, oben = aussen + z.px(22), aussen + z.px(20)
        self._kopf_hoehe = z.px(100)
        self.kopf = tk.Canvas(self, height=self._kopf_hoehe + z.px(18), bd=0, highlightthickness=0, bg=KOPF_BAND,
                              takefocus=0)
        self.kopf.pack(fill="x", padx=seite, pady=(oben, 0))
        self.inhalt = tk.Frame(self, bg=KOPF_BAND, bd=0, highlightthickness=0)
        self.inhalt.pack(fill="x", padx=seite, pady=(0, oben))
        self._foto: Any = None
        self._abzeichen: Any = None
        self._gemalt: tuple[int, int, int, int] = (0, 0, 0, 0)
        self._nach: str | None = None
        self._ids: dict[str, int] = {}
        self._raender, self._kompakt = (oben, aussen + z.px(6)), False
        self._kopf_bauen()
        self.titel_feld, self.unter_feld = KopfText(self, "titel"), KopfText(self, "unter")
        self.bind("<Configure>", self._groesse, add="+")
        self.inhalt.bind("<Configure>", self._groesse, add="+")
        self.bind("<Destroy>", self._bild_freigeben, add="+")

    # --- Kopf: Abzeichen und Schrift -----------------------------------------------------------------------
    def _kopf_bauen(self) -> None:
        z, c = self._z, self.kopf
        groesse = z.px(48)
        self._ids["grund"] = c.create_image(0, 0, anchor="nw")
        self._abzeichen = ImageTk.PhotoImage(z.abzeichen_bild(groesse), master=z.wurzel)
        self._ids["abzeichen"] = c.create_image(0, (self._kopf_hoehe - groesse) // 2, image=self._abzeichen,
                                                anchor="nw")
        titel_h, unter_h = z.zeilenhoehe("kopf_titel"), z.zeilenhoehe("kopf_unter")
        block = titel_h + z.px(2) + unter_h
        x, y = groesse + z.px(14), (self._kopf_hoehe - block) // 2
        self._ids["titel"] = c.create_text(x, y, text=self._titel, anchor="nw", fill=TINTE,
                                           font=z.schrift_angabe("kopf_titel"))
        self._ids["unter"] = c.create_text(x, y + titel_h + z.px(2), text=self._unter, anchor="nw", fill=GEDAEMPFT,
                                           font=z.schrift_angabe("kopf_unter"))

    def kompakt_setzen(self, an: bool) -> None:
        """Fuer niedrige Fenster: ohne Abzeichen, Titel und Zaehlzeile nebeneinander, schmale Raender oben und unten."""
        if bool(an) == self._kompakt:
            return
        self._kompakt = bool(an)
        z, c = self._z, self.kopf
        rand = self._raender[1 if an else 0]
        try:
            c.configure(height=z.zeilenhoehe("kopf_titel") + z.px(12) if an else self._kopf_hoehe + z.px(18))
            c.itemconfigure(self._ids["abzeichen"], state="hidden" if an else "normal")
            c.pack_configure(pady=(rand, 0))
            self.inhalt.pack_configure(pady=(0, rand))
            self._schrift_setzen()
        except tk.TclError:
            pass
        self._groesse()

    def _schrift_setzen(self) -> None:
        """Titel und Zaehlzeile an ihren Platz: untereinander neben dem Abzeichen, kompakt in einer Zeile."""
        z, c = self._z, self.kopf
        titel_h, unter_h = z.zeilenhoehe("kopf_titel"), z.zeilenhoehe("kopf_unter")
        if self._kompakt:
            c.coords(self._ids["titel"], 0, 0)
            rechts = (c.bbox(self._ids["titel"]) or (0, 0, 0, 0))[2]
            laenge = z.messen("kopf_unter", self._unter)
            # Rechts laeuft das Bild in die Karte (44 % der Breite): Eine lange Zaehlzeile steht dann unter dem Titel.
            darunter = c.winfo_width() > 1 and rechts + z.px(14) + laenge > 0.58 * c.winfo_width()
            c.itemconfigure(self._ids["unter"], width=c.winfo_width() if darunter else 0)       # umbrechen statt abschneiden
            if darunter:
                c.coords(self._ids["unter"], 0, titel_h)
            else:
                c.coords(self._ids["unter"], rechts + z.px(14), max(0, titel_h - unter_h - z.px(3)))
            unten = (c.bbox(self._ids["unter"]) or (0, 0, 0, 0))[3] if darunter else titel_h
            hoehe = max(titel_h, unten) + z.px(12)
            if int(str(c.cget("height"))) != hoehe:
                c.configure(height=hoehe)
        else:
            x, y = z.px(48) + z.px(14), (self._kopf_hoehe - titel_h - z.px(2) - unter_h) // 2
            c.itemconfigure(self._ids["unter"], width=max(0, c.winfo_width() - x))
            c.coords(self._ids["titel"], x, y)
            c.coords(self._ids["unter"], x, y + titel_h + z.px(2))

    def beschriften(self, titel: str | None = None, unter: str | None = None) -> None:
        """Setzt Titel und Zaehlzeile (``None`` laesst den Text, wie er ist)."""
        try:
            if titel is not None:
                self._titel = titel
                self.kopf.itemconfigure(self._ids["titel"], text=titel)
                if self._kompakt:
                    self._schrift_setzen()              # die Zaehlzeile steht rechts vom Titel
            if unter is not None:
                self._unter = unter
                self.kopf.itemconfigure(self._ids["unter"], text=unter)
                if self._kompakt:
                    self._schrift_setzen()              # eine lange steht darunter
        except (tk.TclError, KeyError):
            pass

    def schriftfarbe(self, name: str, farbe: str) -> None:
        try:
            self.kopf.itemconfigure(self._ids[name], fill=farbe)
        except (tk.TclError, KeyError):
            pass

    def schriftfarbe_von(self, name: str) -> str:
        try:
            return str(self.kopf.itemcget(self._ids[name], "fill"))
        except (tk.TclError, KeyError):
            return ""

    @property
    def innen(self) -> tk.Frame:
        """Der Rahmen fuer den Inhalt - derselbe Name wie bei ``RundeKarte``."""
        return self.inhalt

    def unter_text(self) -> str:
        return self._unter

    def titel_text(self) -> str:
        return self._titel

    # --- Bild ----------------------------------------------------------------------------------------------
    def _bild_freigeben(self, e: Any) -> None:
        if e.widget is self:
            self._foto = None
            self._abzeichen = None

    def _groesse(self, _e: Any = None) -> None:
        if self._nach is None:
            try:
                self._nach = self.after_idle(self._bild_neu)
            except tk.TclError:
                self._nach = None

    def _bild_neu(self) -> None:
        self._nach = None
        try:
            breite, hoehe = int(self.winfo_width()), int(self.winfo_height())
            band = (int(self.inhalt.winfo_y()), int(self.inhalt.winfo_y()) + int(self.inhalt.winfo_height()))
            kx, ky = int(self.kopf.winfo_x()), int(self.kopf.winfo_y())
        except tk.TclError:
            return
        if breite < 40 or hoehe < 40:
            return
        if (breite, hoehe) + band == self._gemalt:
            return
        self._gemalt = (breite, hoehe) + band
        self._schrift_setzen()                          # haengt an der Breite
        self._foto = ImageTk.PhotoImage(self._z.kopf_bild(breite, hoehe, band, self._banner), master=self._z.wurzel)
        try:
            self._hintergrund.configure(image=self._foto)
            self.kopf.itemconfigure(self._ids["grund"], image=self._foto)
            self.kopf.coords(self._ids["grund"], -kx, -ky)
        except (tk.TclError, KeyError):
            pass

    def neu_malen(self) -> None:
        """Malt die Karte sofort neu (Tests, Bildschirmfotos)."""
        if self._nach is not None:
            try:
                self.after_cancel(self._nach)
            except tk.TclError:
                pass
            self._nach = None
        self._gemalt = (0, 0, 0, 0)
        self._bild_neu()

    def neu_faerben(self) -> None:
        """Die Farben der Karte haengen nicht am Design - nur der Grund, auf dem sie steht, wird nachgezogen."""
        try:
            farbe = self._z.palette.get(self._grund, SEITE)
            tk.Frame.configure(self, bg=farbe)
            self._hintergrund.configure(bg=farbe)
        except tk.TclError:
            return
        self.neu_malen()
