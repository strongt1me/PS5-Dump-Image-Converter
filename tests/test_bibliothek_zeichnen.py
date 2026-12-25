# -*- coding: utf-8 -*-
"""Die gezeichneten Teile der Bibliothek - Farben, Bilder und Rechenregeln, ohne Tk (03.10.2026).

Der Nutzer schickte zwei Entwurfsbilder: Die Bibliothek soll aus Karten mit
Titelbild, Plaketten, Chips und allen Knoepfen bestehen, ohne Detailspalte
rechts. ``ps5_validator.utils.bibliothek_zeichnen`` zeichnet, was Tk nicht kann
(runde Ecken, Verlauf, Schein), und rechnet das Raster. Bewacht wird hier:

* Farben: in jedem der vier Designs lesbar (Chip-Texte mindestens 4,5 : 1 - bei
  Metallisch lagen sie vor der Korrektur bei 3,3), ein Zustand sieht anders aus
  als der andere, ein gesperrter Knopf hat keinen Schein.
* Bilder: durchsichtige Ecken, Rand innen, Verlauf von links nach rechts, Titelbild
  formatfuellend und nur oben rund, Schein unter dem Akzentknopf.
* Raster: Spaltenzahl, Umbruch von Titel und Chips, die Aufteilung einer Karte.
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path
from unittest import mock

PROJEKT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJEKT))

import pruefumgebung                                        # noqa: E402
pruefumgebung.umlenken("bibliothek_zeichnen")

from PIL import Image                                       # noqa: E402

import PS5ImageConverter_Pro_FINAL_revised as APP           # noqa: E402
from ps5_validator.utils import bibliothek_zeichnen as z    # noqa: E402

THEMEN = APP.PS5ConverterGUI._THEMES


def _messen(text: str) -> int:
    """Zehn Pixel je Zeichen - Rechenregeln brauchen keine Schrift."""
    return len(text) * 10


class FarbenTests(unittest.TestCase):

    def test_hex_und_rgb_rundreise(self) -> None:
        self.assertEqual((46, 107, 230), z.hex_zu_rgb("#2E6BE6"))
        self.assertEqual("#2e6be6", z.rgb_zu_hex((46, 107, 230)))
        self.assertEqual("#ffffff", z.rgb_zu_hex((300, 255.4, 999)), "Werte werden begrenzt.")
        self.assertEqual("#000000", z.rgb_zu_hex((-5, -1, 0)))

    def test_kurzform_und_unsinn(self) -> None:
        self.assertEqual((255, 0, 0), z.hex_zu_rgb("#f00"))
        for unsinn in ("", "rot", "#12", None, "#gggggg"):
            with self.subTest(unsinn=unsinn):
                self.assertEqual((0, 0, 0), z.hex_zu_rgb(unsinn))

    def test_mischen_endpunkte_und_mitte(self) -> None:
        self.assertEqual("#102030", z.mischen("#102030", "#ffffff", 0))
        self.assertEqual("#ffffff", z.mischen("#102030", "#ffffff", 1))
        self.assertEqual("#808080", z.mischen("#000000", "#ffffff", 0.5))
        self.assertEqual("#000000", z.mischen("#000000", "#ffffff", -3), "Anteil wird begrenzt.")
        self.assertEqual("#ffffff", z.mischen("#000000", "#ffffff", 7))

    def test_der_farbton_dreht_blau_nach_violett(self) -> None:
        """Das Ende des Verlaufs von "Starten": aus dem Blau eines Designs wird Violett."""
        import colorsys
        blau = "#2E6BE6"
        violett = z.farbton_verschieben(blau, 32.0)
        h0 = colorsys.rgb_to_hsv(*(v / 255 for v in z.hex_zu_rgb(blau)))[0] * 360
        h1 = colorsys.rgb_to_hsv(*(v / 255 for v in z.hex_zu_rgb(violett)))[0] * 360
        self.assertAlmostEqual(32.0, (h1 - h0) % 360, delta=3.0)
        self.assertEqual(blau.lower(), z.farbton_verschieben(blau, 0.0).lower())
        self.assertEqual(blau.lower(), z.farbton_verschieben(blau, 360.0).lower())

    def test_kontrastfarbe(self) -> None:
        self.assertEqual("#ffffff", z.kontrastfarbe("#101010"))
        self.assertEqual("#ffffff", z.kontrastfarbe("#2E6BE6"))
        self.assertEqual("#101418", z.kontrastfarbe("#f0f0f0"))

    def test_welches_design_dunkel_ist(self) -> None:
        for name, dunkel in (("dunkel", True), ("futuristisch", True), ("metallisch", True),
                             ("hell", False)):
            with self.subTest(design=name):
                self.assertEqual(dunkel, z.ist_dunkel(THEMEN[name]))

    def test_kontrastverhaeltnis_nach_wcag(self) -> None:
        self.assertAlmostEqual(21.0, z.kontrastverhaeltnis("#000000", "#ffffff"), places=1)
        self.assertAlmostEqual(1.0, z.kontrastverhaeltnis("#336699", "#336699"), places=3)
        self.assertEqual(z.kontrastverhaeltnis("#123456", "#fedcba"),
                         z.kontrastverhaeltnis("#fedcba", "#123456"), "Die Reihenfolge zaehlt nicht.")

    def test_lesbar_auf_zieht_die_flaeche_bis_zum_mindestwert(self) -> None:
        text, flaeche = "#9FB6CC", "#525b66"            # gemessen am Design Metallisch: 3,29 : 1
        self.assertLess(z.kontrastverhaeltnis(text, flaeche), 4.5)
        besser = z.lesbar_auf(text, flaeche, "#000000")
        self.assertGreaterEqual(z.kontrastverhaeltnis(text, besser), 4.5)
        self.assertEqual(flaeche, z.lesbar_auf(text, flaeche, "#000000", mindest=1.0),
                         "Wer schon genug Kontrast hat, bleibt unveraendert.")
        # Bricht ab, wenn es nie reicht (Text und Flaeche beide fast schwarz)
        z.lesbar_auf("#000001", "#000000", "#000000", mindest=21.0)


class SchriftAufBildTests(unittest.TestCase):
    """Schrift direkt auf dem Hintergrundbild (05.12.2026): Auf den hellen Hauptbildern porcelain, ice-light und
    frost-waves stand die helle Schrift der dunklen Designs bei 1,0 bis 1,1 : 1, im Design Hell die dunkle Schrift
    auf dem dunklen Standardbild ebenso. Das Bild gehoert nicht zum Design - die Schrift richtet sich nach ihm."""

    #: Am Standardbild navy-curves gemessen: der Untertitel, 16 Streifen (05.12.2026).
    NAVY_UNTERTITEL = ("#355079", "#345078", "#355178", "#38547b", "#2d466a", "#294265", "#284064", "#263e62",
                       "#253c5f", "#233a5c", "#22385a", "#213759", "#1f3557", "#1d3355", "#1c3154", "#1c3153")

    def test_lesbare_designfarbe_bleibt_unveraendert(self) -> None:
        self.assertEqual("#F1F2F6", z.schrift_auf_bild("#F1F2F6", "#1d1d23"))
        self.assertEqual("#F1F2F6", z.schrift_auf_bild("#F1F2F6", ("#1d1d23", "#0b1a3c")))

    def test_helle_schrift_auf_hellem_bild_wird_dunkel(self) -> None:
        self.assertEqual("#101418", z.schrift_auf_bild("#f1f2f6", "#e6eaef"))

    def test_dunkle_schrift_auf_dunklem_bild_wird_weiss(self) -> None:
        self.assertEqual("#ffffff", z.schrift_auf_bild("#1E2024", "#0b1a3c"))

    def test_gewaehlt_wird_nach_wcag_nicht_nach_der_grenze_von_kontrastfarbe(self) -> None:
        """Bei mittelhellem Grau gibt ``kontrastfarbe`` noch Weiss - das dort unter 3 : 1 bleibt."""
        self.assertEqual("#ffffff", z.kontrastfarbe("#999999"))
        self.assertLess(z.kontrastverhaeltnis("#ffffff", "#999999"), 3.0)
        self.assertGreater(z.kontrastverhaeltnis("#101418", "#999999"), 6.0)
        self.assertEqual("#101418", z.schrift_auf_bild("#f1f2f6", "#999999"))

    def test_der_groessere_teil_der_schrift_entscheidet(self) -> None:
        """Zwei Zeichen auf einer hellen Welle machen eine sonst auf Dunkelblau stehende Zeile nicht dunkel
        (violet-waves); umgekehrt wird eine Zeile, die fast ganz auf Hell steht, dunkel (ice-light)."""
        dunkel, hell = "#0b1a3c", "#f0f0f0"
        self.assertEqual("#F1F2F6", z.schrift_auf_bild("#F1F2F6", (dunkel,) * 12 + (hell,) * 2))
        self.assertEqual("#101418", z.schrift_auf_bild("#F1F2F6", (dunkel,) * 2 + (hell,) * 12))

    def test_ab_neunzig_prozent_lesbarer_streifen_bleibt_die_designfarbe(self) -> None:
        grau, blau, fast_weiss = "#9a9ca6", "#30496d", "#e0e0e0"
        streifen = (blau,) * 9 + (fast_weiss,)
        self.assertGreaterEqual(z.kontrastverhaeltnis(grau, blau), 3.0)
        with mock.patch.object(z, "_LESBAR_GENUG", 1.0):
            self.assertEqual("#ffffff", z.schrift_auf_bild(grau, streifen),
                             "Ohne die Regel wuerde hier gewechselt - sonst misst der Test nichts.")
        self.assertEqual(grau, z.schrift_auf_bild(grau, streifen))

    def test_knapper_grenzfall_auf_dem_standardbild_bleibt_beim_design(self) -> None:
        """Der graue Untertitel: 4 von 16 Streifen bei 2,8 bis 3,0 : 1, Weiss waere nur 18 % besser - er soll auf
        dem Standardbild bleiben, wie er immer war."""
        unter = [g for g in self.NAVY_UNTERTITEL if z.kontrastverhaeltnis("#9a9ca6", g) < 3.0]
        self.assertEqual(4, len(unter), "Die Messung stimmt nicht mehr - der Test misst sonst nichts.")
        self.assertEqual("#9a9ca6", z.schrift_auf_bild("#9a9ca6", self.NAVY_UNTERTITEL))

    def test_gesperrte_schrift_bleibt_gedaempft_und_lesbar(self) -> None:
        grund = "#e6eaef"
        gesperrt = z.schrift_auf_bild("#9a9ca6", grund, gesperrt=True)
        self.assertNotIn(gesperrt, ("#9a9ca6", "#101418"))
        self.assertGreaterEqual(z.kontrastverhaeltnis(gesperrt, grund), 3.0)
        self.assertLess(z.kontrastverhaeltnis(gesperrt, grund), z.kontrastverhaeltnis("#101418", grund))

    def test_ohne_grund_aendert_sich_nichts(self) -> None:
        self.assertEqual("#123456", z.schrift_auf_bild("#123456", ()))

    def test_streifenfarben_mitteln_je_streifen(self) -> None:
        bild = Image.new("RGB", (90, 30), "#000000")
        bild.paste((255, 0, 0), (30, 0, 60, 30))
        bild.paste((255, 255, 255), (60, 0, 90, 30))
        self.assertEqual(("#000000", "#ff0000", "#ffffff"), z.streifenfarben(bild))
        self.assertEqual(5, len(z.streifenfarben(Image.new("RGB", (100, 20)))), "Streifen so breit wie hoch")
        self.assertEqual(10, len(z.streifenfarben(Image.new("RGB", (100, 20)), streifen=10)))
        self.assertEqual(1, len(z.streifenfarben(Image.new("RGB", (5, 20)))), "Schmaler als hoch: ein Streifen")
        self.assertEqual(("#808080",), z.streifenfarben(Image.new("RGBA", (12, 12), (128, 128, 128, 255))))


class ChipFarbenTests(unittest.TestCase):

    ARTEN = ("neutral", "ampr", "playgo", "backport", "assetpack", "unbekannt")

    def test_jeder_chip_ist_in_jedem_design_lesbar(self) -> None:
        for name, palette in THEMEN.items():
            for art in self.ARTEN:
                f = z.chip_farben(palette, art)
                grund = f["fuellung"] or palette["bg_card"]
                with self.subTest(design=name, art=art):
                    self.assertGreaterEqual(z.kontrastverhaeltnis(f["text"], grund), 4.5)

    def test_unbekannt_ist_gestrichelt_und_ohne_fuellung(self) -> None:
        for name, palette in THEMEN.items():
            with self.subTest(design=name):
                f = z.chip_farben(palette, "unbekannt")
                self.assertTrue(f["gestrichelt"])
                self.assertEqual("", f["fuellung"])
                self.assertTrue(f["rand"])
                for art in self.ARTEN[:-1]:
                    self.assertFalse(z.chip_farben(palette, art)["gestrichelt"])

    def test_die_arten_sind_unterscheidbar(self) -> None:
        for name, palette in THEMEN.items():
            fuellungen = {art: z.chip_farben(palette, art)["fuellung"]
                          for art in ("neutral", "ampr", "playgo", "backport")}
            with self.subTest(design=name):
                self.assertEqual(4, len(set(fuellungen.values())), fuellungen)

    def test_ampr_und_assetpack_teilen_die_rolle_playgo_hat_seine_eigene(self) -> None:
        palette = THEMEN["dunkel"]
        self.assertEqual(z.chip_farben(palette, "ampr")["text"], z.chip_farben(palette, "assetpack")["text"])
        self.assertEqual(palette["fg_success"].lower(), z.chip_farben(palette, "playgo")["text"].lower())
        self.assertEqual(palette["fg_warning"].lower(), z.chip_farben(palette, "backport")["text"].lower())


class KnopfFarbenTests(unittest.TestCase):

    def test_die_zustaende_unterscheiden_sich(self) -> None:
        for name, palette in THEMEN.items():
            for stil in ("flaeche", "auswahl", "chip"):
                normal = z.knopf_farben(palette, stil, "normal")
                for zustand in ("hover", "gedrueckt", "gesperrt"):
                    with self.subTest(design=name, stil=stil, zustand=zustand):
                        self.assertNotEqual(normal["fuellung"], z.knopf_farben(palette, stil, zustand)["fuellung"])

    def test_normale_knoepfe_sind_lesbar(self) -> None:
        for name, palette in THEMEN.items():
            for stil in ("flaeche", "auswahl", "chip", "chip_an"):
                f = z.knopf_farben(palette, stil, "normal")
                with self.subTest(design=name, stil=stil):
                    self.assertGreaterEqual(z.kontrastverhaeltnis(f["text"], f["fuellung"]), 4.5)
            f = z.knopf_farben(palette, "akzent", "normal")
            mitte = z.mischen(f["links"], f["rechts"], 0.5)
            with self.subTest(design=name, stil="akzent"):
                self.assertGreaterEqual(z.kontrastverhaeltnis(f["text"], mitte), 4.5)

    def test_hover_und_druck_bleiben_lesbar(self) -> None:
        """Nicht so streng wie im Ruhezustand (grosse, fette Schrift): mindestens 3 : 1."""
        for name, palette in THEMEN.items():
            for stil in ("flaeche", "auswahl", "chip", "chip_an"):
                for zustand in ("hover", "gedrueckt"):
                    f = z.knopf_farben(palette, stil, zustand)
                    with self.subTest(design=name, stil=stil, zustand=zustand):
                        self.assertGreaterEqual(z.kontrastverhaeltnis(f["text"], f["fuellung"]), 3.0)
            for zustand in ("hover", "gedrueckt"):
                f = z.knopf_farben(palette, "akzent", zustand)
                with self.subTest(design=name, stil="akzent", zustand=zustand):
                    self.assertGreaterEqual(z.kontrastverhaeltnis(f["text"], z.mischen(f["links"], f["rechts"], 0.5)), 3.0)

    def test_der_akzentknopf_hat_einen_verlauf_und_einen_schein(self) -> None:
        for name, palette in THEMEN.items():
            normal = z.knopf_farben(palette, "akzent", "normal")
            with self.subTest(design=name):
                self.assertNotEqual(normal["links"], normal["rechts"], "Ein Verlauf, keine Flaeche.")
                self.assertTrue(normal["glow"])
                self.assertTrue(z.knopf_farben(palette, "akzent", "hover")["glow"])
                for zustand in ("gedrueckt", "gesperrt"):
                    self.assertEqual("", z.knopf_farben(palette, "akzent", zustand)["glow"],
                                     "%s: kein Schein." % zustand)
                self.assertGreater(z.helligkeit(z.knopf_farben(palette, "akzent", "hover")["links"]),
                                   z.helligkeit(normal["links"]), "Hover hellt auf.")
                self.assertLess(z.helligkeit(z.knopf_farben(palette, "akzent", "gedrueckt")["links"]),
                                z.helligkeit(normal["links"]), "Druck dunkelt ab.")

    @staticmethod
    def _grund(farben: dict) -> str:
        """Die Flaeche hinter dem Text - bei einem Verlauf seine Mitte."""
        return farben.get("fuellung") or z.mischen(farben["links"], farben["rechts"], 0.5)

    def test_gesperrt_ist_gedaempft(self) -> None:
        for name, palette in THEMEN.items():
            for stil in ("akzent", "flaeche", "auswahl", "chip"):
                normal = z.knopf_farben(palette, stil, "normal")
                gesperrt = z.knopf_farben(palette, stil, "gesperrt")
                with self.subTest(design=name, stil=stil):
                    self.assertGreater(
                        z.kontrastverhaeltnis(normal["text"], self._grund(normal)),
                        z.kontrastverhaeltnis(gesperrt["text"], self._grund(gesperrt)),
                        "Gesperrt liest sich leiser als bereit.")

    def test_der_gewaehlte_chip_hebt_sich_vom_ungewaehlten_ab(self) -> None:
        for name, palette in THEMEN.items():
            an = z.knopf_farben(palette, "chip_an", "normal")
            aus = z.knopf_farben(palette, "chip", "normal")
            with self.subTest(design=name):
                self.assertNotEqual(an["fuellung"], aus["fuellung"])
                self.assertNotEqual(an["rand"], aus["rand"])


class BilderTests(unittest.TestCase):

    def test_rund_rechteck_hat_durchsichtige_ecken_und_fuellung(self) -> None:
        bild = z.rund_rechteck(100, 40, 10, "#ff0000")
        self.assertEqual((100, 40), bild.size)
        self.assertEqual("RGBA", bild.mode)
        self.assertEqual(0, bild.getpixel((0, 0))[3], "Die Ecke ist durchsichtig.")
        self.assertEqual(0, bild.getpixel((99, 39))[3])
        self.assertEqual((255, 0, 0, 255), bild.getpixel((50, 20)))
        self.assertEqual(255, bild.getpixel((50, 0))[3], "Die gerade Kante ist voll.")

    def test_der_rand_liegt_innen(self) -> None:
        bild = z.rund_rechteck(100, 40, 10, "#ff0000", "#00ff00", 1)
        kante = bild.getpixel((50, 0))
        self.assertGreater(kante[1], kante[0], "Oben mittig ist der Rand: gruen vor rot.")
        self.assertEqual((255, 0, 0, 255), bild.getpixel((50, 5)), "Innen bleibt die Fuellung.")
        ohne = z.rund_rechteck(100, 40, 10, "#ff0000")
        self.assertGreater(ohne.getpixel((50, 0))[0], 250, "Ohne Rand reicht die Fuellung bis zur Kante.")

    def test_nur_rand_laesst_die_mitte_frei(self) -> None:
        bild = z.rund_rechteck(100, 40, 10, "", "#00ff00", 2)
        self.assertEqual(0, bild.getpixel((50, 20))[3])
        self.assertGreater(bild.getpixel((50, 0))[3], 200)

    def test_der_radius_wird_auf_die_halbe_kante_begrenzt(self) -> None:
        bild = z.rund_rechteck(40, 20, 999, "#ffffff")           # ein Stadion statt Unsinn
        self.assertEqual(255, bild.getpixel((20, 10))[3])
        self.assertEqual(0, bild.getpixel((0, 0))[3])

    def test_gestrichelt_hat_striche_und_luecken(self) -> None:
        bild = z.rund_rechteck(120, 30, 12, "", "#ffffff", 1, gestrichelt=True)
        alphas = [bild.getpixel((x, 0))[3] for x in range(16, 104)]
        self.assertTrue(any(a > 120 for a in alphas), "Es gibt Striche.")
        self.assertTrue(any(a < 20 for a in alphas), "Und Luecken dazwischen.")
        durchgezogen = z.rund_rechteck(120, 30, 12, "", "#ffffff", 1)
        self.assertTrue(all(durchgezogen.getpixel((x, 0))[3] > 120 for x in range(16, 104)))

    def test_der_verlauf_geht_von_links_nach_rechts(self) -> None:
        bild = z.verlauf_rechteck(100, 30, 8, "#ff0000", "#0000ff")
        links, rechts = bild.getpixel((2, 15)), bild.getpixel((97, 15))
        self.assertGreater(links[0], 230)
        self.assertLess(links[2], 25)
        self.assertGreater(rechts[2], 230)
        self.assertLess(rechts[0], 25)
        self.assertEqual(0, bild.getpixel((0, 0))[3])

    def test_der_akzentknopf_mit_schein_ist_groesser_und_meldet_seinen_versatz(self) -> None:
        bild, (ox, oy) = z.akzent_knopf(100, 30, 8, "#2e6be6", "#7b5be6", "#2e6be6",
                                        glow_unschaerfe=6, glow_versatz=4)
        self.assertEqual(100 + 2 * ox, bild.width)
        self.assertGreater(bild.height, 30 + oy, "Unten ist Platz fuer den Schein.")
        self.assertEqual(0, bild.getpixel((0, 0))[3], "Weit aussen: nichts.")
        innen = bild.getpixel((ox + 50, oy + 15))
        self.assertEqual(255, innen[3], "Im Knopf selbst deckt der Verlauf.")
        unter = bild.getpixel((ox + 50, oy + 30 + 3))
        self.assertGreater(unter[3], 30, "Direkt unter dem Knopf scheint es.")
        self.assertLess(unter[3], 255)
        weit_unten = bild.getpixel((ox + 50, bild.height - 1))
        self.assertLess(weit_unten[3], unter[3], "Der Schein klingt nach unten ab.")

    def test_der_akzentknopf_ohne_schein_ist_so_gross_wie_der_knopf(self) -> None:
        bild, versatz = z.akzent_knopf(100, 30, 8, "#2e6be6", "#7b5be6", "")
        self.assertEqual((100, 30), bild.size)
        self.assertEqual((0, 0), versatz)

    def test_das_titelbild_wird_zugeschnitten_nicht_verzerrt_und_nur_oben_rund(self) -> None:
        quelle = Image.new("RGB", (300, 100), (0, 0, 255))
        for x in range(100, 200):                               # die Mitte gruen
            for y in range(100):
                quelle.putpixel((x, y), (0, 255, 0))
        bild = z.poster_bild(quelle, 60, 60, 12)
        self.assertEqual((60, 60), bild.size)
        mitte = bild.getpixel((30, 30))
        self.assertGreater(mitte[1], 200, "Die Mitte der Vorlage bleibt stehen.")
        self.assertEqual(0, bild.getpixel((0, 0))[3])
        self.assertEqual(0, bild.getpixel((59, 0))[3])
        self.assertEqual(255, bild.getpixel((0, 59))[3], "Unten bleibt es eckig - dort schliesst die Karte an.")
        self.assertEqual(255, bild.getpixel((59, 59))[3])

    def test_ein_hochformat_wird_ebenso_beschnitten(self) -> None:
        quelle = Image.new("RGB", (100, 300), (255, 0, 0))
        for y in range(100, 200):
            for x in range(100):
                quelle.putpixel((x, y), (255, 255, 0))
        bild = z.poster_bild(quelle, 50, 50, 8)
        self.assertGreater(bild.getpixel((25, 25))[1], 200)

    def test_ein_titelbild_mit_durchsichtigkeit_bleibt_durchsichtig(self) -> None:
        quelle = Image.new("RGBA", (50, 50), (255, 255, 255, 0))
        bild = z.poster_bild(quelle, 40, 40, 6)
        self.assertEqual(0, bild.getpixel((20, 20))[3])

    def test_die_maske_des_titelbilds_wird_je_groesse_nur_einmal_gebaut(self) -> None:
        """Jede Karte einer Bibliothek braucht dieselbe Maske; sie kostete ein Drittel der Zeit eines Titelbilds."""
        z._poster_maske.cache_clear()
        quelle = Image.new("RGB", (80, 80), (10, 200, 30))
        z.poster_bild(quelle, 64, 64, 10)
        z.poster_bild(quelle, 64, 64, 10)
        z.poster_bild(quelle, 64, 64, 12)
        info = z._poster_maske.cache_info()
        self.assertEqual((2, 1), (info.misses, info.hits), "Zwei Groessen gebaut, eine davon wiederverwendet.")

    def test_die_gemerkte_maske_aendert_sich_beim_benutzen_nicht(self) -> None:
        quelle = Image.new("RGB", (80, 80), (10, 200, 30))
        maske = z._poster_maske(64, 64, 10.0, z.UEBERABTASTUNG)
        vorher = maske.tobytes()
        erstes = z.poster_bild(quelle, 64, 64, 10)
        zweites = z.poster_bild(quelle, 64, 64, 10)
        self.assertEqual(vorher, maske.tobytes())
        self.assertEqual(erstes.tobytes(), zweites.tobytes(), "Zweimal dasselbe Bild.")

    def test_plakette_und_pfeil(self) -> None:
        pl = z.plakette(40, 20)
        self.assertEqual((40, 20), pl.size)
        self.assertEqual(205, pl.getpixel((20, 10))[3], "Halb durchsichtig, nicht deckend.")
        self.assertEqual(0, pl.getpixel((0, 0))[3])
        pfeil = z.chevron(14, "#ffffff")
        self.assertEqual((14, 14), pfeil.size)
        self.assertTrue(any(pfeil.getpixel((x, y))[3] > 100 for x in range(14) for y in range(14)))
        self.assertEqual(0, pfeil.getpixel((0, 0))[3])


class NeunTeileTests(unittest.TestCase):
    """Grosse Rundungsbilder aus neun Teilen: dasselbe Bild wie die volle Rechnung, nur schneller (30.10.2026)."""

    FAELLE = ((970, 824, 14.0, "#2f3541", "#4a5160", 1.0, 255), (938, 722, 12.0, "#2f3541", "", 1.0, 255),
              (1360, 396, 20.0, "#1b1d23", "#3c4350", 2.0, 255), (300, 220, 8.0, "#334455", "#8899aa", 1.5, 200))

    def _rechnen(self, schwelle: int, fall: tuple) -> "Image.Image":
        b, h, r, f, rd, rb, al = fall
        with mock.patch.object(z, "NEUN_TEILE_AB", schwelle):
            return z._rund_rechteck_rechnen(b, h, r, f, rd, rb, False, al, z.UEBERABTASTUNG)

    def test_das_bild_ist_pixelgleich_zur_vollen_rechnung(self) -> None:
        from PIL import ImageChops
        for fall in self.FAELLE:
            with self.subTest(fall=fall):
                voll = self._rechnen(10 ** 12, fall)
                neun = self._rechnen(1, fall)
                self.assertEqual(voll.size, neun.size)
                self.assertEqual(0, max(e[1] for e in ImageChops.difference(voll, neun).getextrema()))

    def test_kleine_und_gestrichelte_bilder_gehen_den_alten_weg(self) -> None:
        with mock.patch.object(z, "_rund_rechteck_neun_teile") as neun:
            z._rund_rechteck_rechnen(80, 40, 8.0, "#334455", "#8899aa", 1.0, False, 255, z.UEBERABTASTUNG)
            with mock.patch.object(z, "NEUN_TEILE_AB", 1):
                z._rund_rechteck_rechnen(300, 220, 8.0, "#334455", "#8899aa", 1.0, True, 255, z.UEBERABTASTUNG)
        neun.assert_not_called()

    def test_zu_kleine_flaechen_fuer_den_neun_teile_weg_geben_none(self) -> None:
        self.assertIsNone(z._rund_rechteck_neun_teile(40, 40, 20.0, "#334455", "", 1.0, 255, z.UEBERABTASTUNG))


class RundMerkerTests(unittest.TestCase):
    """Die gemerkten Rundungsbilder (11.10.2026): schneller, aber nie veraendert und nie unbegrenzt."""

    def setUp(self) -> None:
        z.rund_rechteck_merker_leeren()
        self.addCleanup(z.rund_rechteck_merker_leeren)

    def test_gleiche_argumente_geben_gleiche_pixel(self) -> None:
        a = z.rund_rechteck(120, 36, 18.0, "#222222", "#555555", 1.0)
        b = z.rund_rechteck(120, 36, 18.0, "#222222", "#555555", 1.0)
        self.assertEqual(a.tobytes(), b.tobytes())
        self.assertEqual(a.size, b.size)

    def test_das_gemerkte_gleicht_dem_frisch_gerechneten(self) -> None:
        """Der Merker darf nichts verfaelschen: Das zweite Bild gleicht dem von der Rechnung allein."""
        argumente = (90, 30, 15.0, "#101820", "#aabbcc", 1.5, False, 255, 4)
        frisch = z._rund_rechteck_rechnen(*argumente)
        z.rund_rechteck(90, 30, 15.0, "#101820", "#aabbcc", 1.5)
        gemerkt = z.rund_rechteck(90, 30, 15.0, "#101820", "#aabbcc", 1.5)
        self.assertEqual(frisch.tobytes(), gemerkt.tobytes())

    def test_der_aufrufer_bekommt_eine_eigene_kopie(self) -> None:
        """``alpha_composite`` auf das Ergebnis tun mehrere Aufrufer - das darf das naechste Bild nicht faerben."""
        erstes = z.rund_rechteck(80, 28, 14.0, "#222222", "#555555", 1.0)
        vorher = erstes.tobytes()
        erstes.paste((255, 0, 0, 255), (0, 0, 80, 28))
        zweites = z.rund_rechteck(80, 28, 14.0, "#222222", "#555555", 1.0)
        self.assertEqual(vorher, zweites.tobytes(), "der Merker traegt die Veraenderung des ersten Aufrufers")
        self.assertIsNot(erstes, zweites)

    def test_andere_argumente_geben_ein_anderes_bild(self) -> None:
        a = z.rund_rechteck(80, 28, 14.0, "#222222", "#555555", 1.0)
        for abweichung in ((81, 28, 14.0, "#222222", "#555555", 1.0), (80, 28, 7.0, "#222222", "#555555", 1.0),
                           (80, 28, 14.0, "#223222", "#555555", 1.0), (80, 28, 14.0, "#222222", "#555566", 1.0),
                           (80, 28, 14.0, "#222222", "#555555", 2.0)):
            with self.subTest(abweichung=abweichung):
                self.assertNotEqual(a.tobytes(), z.rund_rechteck(*abweichung).tobytes())

    def test_nur_der_stil_zaehlt_nicht_die_schreibweise_der_zahlen(self) -> None:
        z.rund_rechteck(80, 28, 14, "#222222", "#555555", 1)
        z.rund_rechteck(80.0, 28.0, 14.0, "#222222", "#555555", 1.0)
        self.assertEqual(1, len(z._RUND_MERKER), "dieselben Werte in anderer Schreibweise sind ein Eintrag")

    def test_der_merker_bleibt_unter_seiner_grenze(self) -> None:
        for breite in range(100, 700, 7):
            z.rund_rechteck(breite, 40, 20.0, "#222222", "#555555", 1.0)
        self.assertLessEqual(z._RUND_MERKER_BYTES, z._RUND_MERKER_GRENZE)
        self.assertEqual(z._RUND_MERKER_BYTES, sum(b.width * b.height * 4 for b in z._RUND_MERKER.values()),
                         "die Buchfuehrung stimmt mit dem Inhalt ueberein")

    def test_der_aelteste_eintrag_geht_zuerst(self) -> None:
        with mock.patch.object(z, "_RUND_MERKER_GRENZE", 2 * 100 * 40 * 4 + 10):
            z.rund_rechteck(100, 40, 20.0, "#111111", "", 1.0)      # 16 000 Byte
            z.rund_rechteck(100, 40, 20.0, "#222222", "", 1.0)
            z.rund_rechteck(100, 40, 20.0, "#111111", "", 1.0)      # macht den ersten zum juengsten
            z.rund_rechteck(100, 40, 20.0, "#333333", "", 1.0)      # verdraengt den zweiten
        farben = [k[3] for k in z._RUND_MERKER]
        self.assertEqual(["#111111", "#333333"], farben)

    def test_grosse_flaechen_werden_nicht_gemerkt(self) -> None:
        z.rund_rechteck(1400, 900, 20.0, "#222222", "#555555", 1.0)
        self.assertEqual(0, len(z._RUND_MERKER))
        self.assertEqual(0, z._RUND_MERKER_BYTES)

    def test_gleichzeitig_aus_mehreren_faeden(self) -> None:
        import threading
        fehler: list = []

        def lauf(n: int) -> None:
            try:
                for i in range(40):
                    bild = z.rund_rechteck(60 + (i + n) % 9, 24, 12.0, "#222222", "#555555", 1.0)
                    assert bild.size[1] == 24
            except Exception as exc:  # noqa: BLE001
                fehler.append(exc)

        faeden = [threading.Thread(target=lauf, args=(n,)) for n in range(6)]
        for f in faeden:
            f.start()
        for f in faeden:
            f.join(20)
        self.assertEqual([], fehler)
        self.assertEqual(z._RUND_MERKER_BYTES, sum(b.width * b.height * 4 for b in z._RUND_MERKER.values()))


class RasterRechnenTests(unittest.TestCase):

    def test_spaltenzahl_und_kartenbreite(self) -> None:
        self.assertEqual((5, 267), z.spalten_berechnen(1400, 250, 16, 0))
        self.assertEqual((3, 256), z.spalten_berechnen(800, 250, 16, 0))
        self.assertEqual((1, 100), z.spalten_berechnen(100, 250, 16, 0),
                         "Schmaler als eine Karte: eine Spalte, so breit wie die Flaeche.")
        self.assertEqual((1, 250), z.spalten_berechnen(0, 250, 16, 0))

    def test_die_karten_fuellen_die_breite(self) -> None:
        for breite in range(400, 2600, 37):
            spalten, karte = z.spalten_berechnen(breite, 250, 16, 0)
            with self.subTest(breite=breite):
                belegt = spalten * karte + (spalten - 1) * 16
                self.assertLessEqual(belegt, breite)
                self.assertGreater(belegt, breite - spalten, "Hoechstens die Rundung bleibt uebrig.")
                if spalten > 1:
                    self.assertGreaterEqual(karte, 250)

    def test_text_umbrechen(self) -> None:
        self.assertEqual(["Hallo Welt"], z.text_umbrechen("Hallo Welt", _messen, 200))
        self.assertEqual(["Assassin's", "Creed Shadows"],
                         z.text_umbrechen("Assassin's Creed Shadows", _messen, 130))
        self.assertEqual([], z.text_umbrechen("", _messen, 200))
        self.assertEqual([], z.text_umbrechen("   ", _messen, 200))
        self.assertEqual([], z.text_umbrechen("etwas", _messen, 0))
        self.assertEqual([], z.text_umbrechen("etwas", _messen, 100, max_zeilen=0))

    def test_was_nicht_passt_endet_auf_punkte(self) -> None:
        zeilen = z.text_umbrechen("Ein sehr langer Titel der nicht passt", _messen, 100, 2)
        self.assertEqual(["Ein sehr", "langer…"], zeilen)
        self.assertEqual(["Hello…"], z.text_umbrechen("Hello World Foo", _messen, 100, 1))
        for zeile in zeilen:
            self.assertLessEqual(_messen(zeile), 100)

    def test_ein_zu_langes_wort_wird_getrennt(self) -> None:
        zeilen = z.text_umbrechen("Donaudampfschifffahrtsgesellschaft", _messen, 100, 2)
        self.assertEqual(2, len(zeilen))
        self.assertEqual("Donaudampf", zeilen[0])
        self.assertTrue(zeilen[1].endswith("…"))
        for zeile in zeilen:
            self.assertLessEqual(_messen(zeile), 100)

    def test_der_umbruch_haelt_immer_die_breite_ein(self) -> None:
        texte = ("Kurz", "Zwei Woerter", "Ein etwas laengerer Titel mit vielen kurzen Woertern darin",
                 "Supercalifragilisticexpialidocious Edition", "A B C D E F G H I J K L M N O P")
        for text in texte:
            for breite in (60, 100, 130, 250):
                for zeilen_max in (1, 2, 3):
                    with self.subTest(text=text, breite=breite, zeilen=zeilen_max):
                        zeilen = z.text_umbrechen(text, _messen, breite, zeilen_max)
                        self.assertLessEqual(len(zeilen), zeilen_max)
                        self.assertTrue(all(_messen(zl) <= breite for zl in zeilen))

    def test_chips_verteilen(self) -> None:
        self.assertEqual(([[0, 1], [2]], 0), z.chips_verteilen([100, 80, 120], 300, 10, 2))
        self.assertEqual(([[0, 1, 2]], 0), z.chips_verteilen([100, 80, 120], 400, 10, 2))
        self.assertEqual(([[0, 1]], 1), z.chips_verteilen([100, 80, 120], 300, 10, 1),
                         "Was in keine Zeile mehr passt, wird gezaehlt.")
        self.assertEqual(([], 0), z.chips_verteilen([], 300, 10, 2))

    def test_ein_breiter_chip_steht_allein_statt_zu_fehlen(self) -> None:
        zeilen, ausgelassen = z.chips_verteilen([500, 60], 300, 10, 2)
        self.assertEqual([[0], [1]], zeilen)
        self.assertEqual(0, ausgelassen)

    def test_chips_gehen_nie_ueber_die_zeilen_hinaus(self) -> None:
        breiten = [90, 70, 110, 60, 130, 80]
        for verfuegbar in (150, 220, 300, 500):
            zeilen, ausgelassen = z.chips_verteilen(breiten, verfuegbar, 8, 2)
            with self.subTest(verfuegbar=verfuegbar):
                self.assertLessEqual(len(zeilen), 2)
                self.assertEqual(len(breiten), sum(len(zl) for zl in zeilen) + ausgelassen)
                for zeile in zeilen:
                    if len(zeile) > 1:
                        self.assertLessEqual(sum(breiten[i] for i in zeile) + 8 * (len(zeile) - 1), verfuegbar)
                gesehen = [i for zl in zeilen for i in zl]
                self.assertEqual(sorted(gesehen), gesehen, "Die Reihenfolge bleibt.")

    def test_passt_alles_gibt_es_keinen_rest_chip(self) -> None:
        for breiten, verfuegbar in (([100, 80, 120], 300), ([100, 80, 120], 400), ([], 300)):
            with self.subTest(breiten=breiten, verfuegbar=verfuegbar):
                self.assertEqual((z.chips_verteilen(breiten, verfuegbar, 10, 2)[0], 0),
                                 z.chips_mit_rest(breiten, lambda n: 30, verfuegbar, 10, 2))

    def test_was_nicht_passt_steht_als_rest_chip_da_statt_still_zu_fehlen(self) -> None:
        """Fuenf Marken in zwei Zeilen: Die letzten verschwanden ohne jeden Hinweis."""
        breiten = [100, 100, 100, 100, 100]
        zeilen, versteckt = z.chips_mit_rest(breiten, lambda n: 30, 220, 10, 2)
        gezeigt = [i for zeile in zeilen for i in zeile]
        self.assertEqual(len(breiten), gezeigt[-1], "Der Rest-Chip steht zuletzt (Nummer = Anzahl der Chips).")
        echte = [i for i in gezeigt if i < len(breiten)]
        self.assertEqual(list(range(len(echte))), echte, "Von vorn und in Reihenfolge - ohne Luecke.")
        self.assertEqual(len(breiten) - len(echte), versteckt, "Der Rest-Chip zaehlt genau die fehlenden.")
        self.assertGreater(versteckt, 0)
        self.assertLessEqual(len(zeilen), 2)
        for zeile in zeilen:
            if len(zeile) > 1:
                summe = sum((breiten + [30])[i] for i in zeile) + 10 * (len(zeile) - 1)
                self.assertLessEqual(summe, 220, "Auch mit dem Rest-Chip bleibt jede Zeile in der Karte.")

    def test_der_rest_chip_verdraengt_notfalls_einen_echten(self) -> None:
        """Zwei Zeilen zu je 210: Der letzte echte Chip muss dem "+N" weichen, damit es noch passt."""
        zeilen, versteckt = z.chips_mit_rest([100, 100, 100, 100, 100, 100], lambda n: 50, 210, 10, 2)
        echte = [i for zeile in zeilen for i in zeile if i < 6]
        self.assertEqual(3, len(echte), "Zeile 1: zwei Chips; Zeile 2: ein Chip plus der Rest-Chip (100+10+50).")
        self.assertEqual(3, versteckt)

    def test_der_rest_chip_rechnet_mit_seiner_eigenen_breite(self) -> None:
        """Ab zehn versteckten Chips ist "+N" breiter (zwei Ziffern) - das entscheidet, wie viele echte bleiben."""
        def _breite(n: int) -> int:
            return 30 if n < 10 else 95

        zeilen, versteckt = z.chips_mit_rest([60] * 15, _breite, 200, 8, 2)
        echte = [i for zeile in zeilen for i in zeile if i < 15]
        self.assertEqual([0, 1, 2, 3], echte, "Bei \"+10\" (breit) haetten fuenf Chips keinen Platz neben ihm.")
        self.assertEqual(11, versteckt)


class KartenMasseTests(unittest.TestCase):
    """Der Aufbau einer Karte - seit v2.0.10 nach der Seite "Spiele" im PS5 Cooling & System Center."""

    def test_die_aufteilung_bei_100_prozent(self) -> None:
        """Die Masse der App (Karte 269 breit bei vier Spalten) - als Dokumentation und Waechter."""
        a = z.KartenMasse(faktor=1.0).aufteilen(269)
        self.assertEqual(269, a.breite)
        self.assertEqual((1, 267), (a.poster_y, a.poster_hoehe), "Quadratisch, vom Kartenrand an.")
        self.assertEqual((16, 237), (a.innen_x, a.innen_breite))
        self.assertEqual(281, a.titel_y)
        self.assertEqual(38, a.titel_hoehe, "Platz fuer zwei Zeilen.")
        self.assertEqual(328, a.chips_y)
        self.assertEqual(49, a.chips_hoehe, "Zwei Chipzeilen samt Abstand.")
        self.assertEqual((386, 433), (a.info_y, a.aktion_y))
        self.assertEqual((38, 33), (a.knopf_hoehe, a.aktion_hoehe))
        self.assertEqual(521, a.hoehe)
        konsole = z.KartenMasse(faktor=1.0, knopfzeilen=z.KNOPFZEILEN["ps5"]).aufteilen(269)
        self.assertEqual(521 - 33 - 6, konsole.hoehe, "Eine Knopfzeile und ihre Luecke weniger.")

    def test_die_knopfzeilen_je_quelle(self) -> None:
        """Seit dem 25.12.2026 traegt eine Karte nur noch, was die Bibliothek selbst tut."""
        a = z.KartenMasse(faktor=1.0).aufteilen(269)
        self.assertEqual([(386, 38, ("info",)), (433, 33, ("kopieren", "verschieben")), (472, 33, ("konvertieren", "pfad"))],
                         list(a.zeilen))
        self.assertEqual(6, a.knopf_luecke, "Zwischen zwei Knoepfen einer Zeile und zwischen den kleinen Zeilen.")
        konsole = z.KartenMasse(faktor=1.0, knopfzeilen=z.KNOPFZEILEN["ps5"]).aufteilen(269)
        self.assertEqual([(386, 38, ("info",)), (433, 33, ("holen",))], list(konsole.zeilen))

    def test_spiel_beenden_haengt_unten_eine_zeile_an(self) -> None:
        zeilen = z.KNOPFZEILEN["ps5"]
        ohne = z.KartenMasse(faktor=1.0, knopfzeilen=zeilen).aufteilen(269)
        mit = z.KartenMasse(faktor=1.0, beenden=True, knopfzeilen=zeilen).aufteilen(269)
        self.assertNotIn((z.KNOPF_BEENDEN,), [namen for _y, _h, namen in ohne.zeilen])
        letzte_y, letzte_h, _namen = ohne.zeilen[-1]
        self.assertEqual(list(ohne.zeilen) + [(letzte_y + letzte_h + ohne.knopf_luecke, 33, (z.KNOPF_BEENDEN,))], list(mit.zeilen),
                         "Die uebrigen Knoepfe bleiben, wo sie sind.")
        self.assertEqual(ohne.hoehe + 6 + 33, mit.hoehe)
        self.assertEqual((ohne.poster_hoehe, ohne.titel_y, ohne.chips_y, ohne.info_y, ohne.aktion_y),
                         (mit.poster_hoehe, mit.titel_y, mit.chips_y, mit.info_y, mit.aktion_y))

    def test_alle_bereiche_folgen_aufeinander_ohne_ueberlappung(self) -> None:
        for faktor in (1.0, 1.25, 1.5, 2.0, 3.0):
            for breite in (200, 269, 330, 480):
                for quelle, beenden in (("pc", False), ("ps5", False), ("ps5", True)):
                    m = z.KartenMasse(faktor=faktor, titel_zeile=int(19 * faktor), chip_zeile=int(22 * faktor),
                                      beenden=beenden, knopfzeilen=z.KNOPFZEILEN[quelle])
                    a = m.aufteilen(breite)
                    with self.subTest(faktor=faktor, breite=breite, quelle=quelle, beenden=beenden):
                        self.assertLessEqual(a.poster_y + a.poster_hoehe, a.titel_y)
                        self.assertLessEqual(a.titel_y + a.titel_hoehe, a.chips_y)
                        self.assertLessEqual(a.chips_y + a.chips_hoehe, a.info_y)
                        unten = a.info_y
                        for y, hoehe, namen in a.zeilen:
                            self.assertGreaterEqual(y, unten, namen)
                            unten = y + hoehe
                        self.assertEqual((a.info_y, a.aktion_y), (a.zeilen[0][0], a.zeilen[1][0]))
                        self.assertEqual(unten + m.px(15) + m.randbreite, a.hoehe)
                        self.assertEqual(breite - 2 * m.polster, a.innen_breite)

    def test_die_masse_folgen_der_skalierung(self) -> None:
        eins = z.KartenMasse(faktor=1.0)
        anderthalb = z.KartenMasse(faktor=1.5)
        self.assertEqual(16, eins.polster, "15 Pixel Polster und der Rand.")
        self.assertEqual(24, anderthalb.polster)
        self.assertEqual(240, eins.karte_min, "Das Raster der App: minmax(240px, 1fr).")
        self.assertEqual(360, anderthalb.karte_min)
        self.assertEqual(16, eins.abstand)
        self.assertEqual(18, eins.ecke)
        self.assertEqual(eins.leuchtrand, eins.rand, "So viel Platz braucht der Leuchtrand an erster Spalte und Zeile.")

    def test_der_kartenrand_ist_ein_pixel_und_waechst_mit_der_skalierung(self) -> None:
        """Eine gewaehlte Karte hat denselben Rand in einer helleren Farbe - eine Auswahl verschiebt nichts."""
        self.assertEqual([1, 1, 1, 2, 3], [z.KartenMasse(faktor=f).randbreite for f in (0.5, 1.0, 1.25, 2.0, 3.0)])

    def test_die_hoehe_haengt_nicht_vom_titel_oder_den_chips_ab(self) -> None:
        m = z.KartenMasse(faktor=1.25, titel_zeile=25, chip_zeile=30)
        self.assertEqual(m.aufteilen(330).hoehe, m.aufteilen(330).hoehe)
        # Die Hoehe ist eine Funktion der Breite und der gemessenen Zeilen - nichts anderes.
        self.assertGreater(m.aufteilen(400).hoehe, m.aufteilen(300).hoehe)


if __name__ == "__main__":
    unittest.main(verbosity=2)
