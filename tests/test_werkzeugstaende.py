# -*- coding: utf-8 -*-
"""Waechter fuer die Werkzeugpflege (17.09.2026).

Anlass: Am 17.09.2026 fielen beim Nachsehen drei Abweichungen auf, die seit
Monaten niemandem aufgefallen waren - die Lizenzdatei nannte eine falsche
Fassung von PS5Upload, eine ShadowMount+-Bezeichnung, die es beim Autor nie
gab, und fuenf Nutzlasten fehlten dort ganz. Seitdem vergleicht der
Diagnosebericht Ordner und Lizenzdatei bei jedem Lauf.

Gemessen wird an echten Dateien in einem Wegwerfordner und an einer
mitgelieferten Liste - **nie am Netz**: Ein Testlauf darf nicht davon
abhaengen, ob GitHub gerade erreichbar ist, und soll auch nichts dorthin
schicken.
"""
from __future__ import annotations

import ast
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

PROJEKT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJEKT))

import pruefumgebung                                        # noqa: E402
pruefumgebung.umlenken("werkzeugstaende")

from ps5_validator.utils import werkzeugstaende as ws       # noqa: E402

HAUPTDATEI = PROJEKT / "PS5ImageConverter_Pro_FINAL_revised.py"

#: Ein Ausschnitt der oeffentlichen Liste, wie sie am 17.09.2026 aussah.
LISTE = [
    {"name": "ftpsrv", "filename": "ftpsrv-ps5_v0.21.1.elf", "version": "v0.21.1",
     "source": "https://github.com/ps5-payload-dev/ftpsrv/releases"},
    {"name": "kstuff-lite", "filename": "kstuff_lite_v1.10.elf", "version": "v1.10",
     "source": "https://github.com/EchoStretch/kstuff-lite/releases"},
    {"name": "ShadowMountPlus", "filename": "ShadowMountPlus_1.6beta16.zip",
     "version": "1.6beta16",
     "source": "https://github.com/drakmor/ShadowMountPlus/releases"},
    {"name": "ps5upload", "filename": "ps5upload_v5.28.0.elf", "version": "v5.28.0",
     "source": "https://github.com/phantomptr/ps5upload/releases"},
]


class FassungAusNamenTests(unittest.TestCase):
    """Die Fassung steht im Dateinamen - in mehreren Schreibweisen."""

    def test_uebliche_schreibweisen(self) -> None:
        for name, erwartet in (
                ("elfldr-ps5_v0.27.elf", "0.27"),
                ("ps5upload-5.28.0.elf", "5.28.0"),
                ("game-compressor_v1.0.4.elf", "1.0.4"),
                ("shadowmountplus_v1.7alpha13fix1.elf", "1.7alpha13fix1"),
                ("kstuff_lite_v1.2-dr_Beta2.elf", "1.2"),
                ("OnionHEN_v1.0.0-beta3.elf", "1.0.0-beta3"),         # gp5: die Vorabkennung gehoert dazu
                ("tool_v2.1_RC1.elf", "2.1-rc1"),
                ("tool_v2.1-betatest.elf", "2.1"),                    # kein eigenes Wort - faellt weg
                ("ProsperoMgr.elf", ""),
                ("", "")):
            with self.subTest(name=name):
                self.assertEqual(ws.fassung_aus_name(name), erwartet)


class KennungTests(unittest.TestCase):
    """Zwei Reihen mit aehnlichem Namen duerfen nicht zusammenfallen."""

    def test_eigene_reihen_bleiben_getrennt(self) -> None:
        self.assertNotEqual(ws.kennung_aus_name("kstuff_lite_v1.2-dr_Beta2.elf"),
                            ws.kennung_aus_name("kstuff_lite_v1.10_Beta.elf"))
        self.assertNotEqual(ws.kennung_aus_name("ftpsrv-ps5_v1.15-ng.elf"),
                            ws.kennung_aus_name("ftpsrv-ps5_v0.21.elf"))
        self.assertNotEqual(ws.kennung_aus_name("zftpd-ps5-zhttp-v1.5.0.elf"),
                            ws.kennung_aus_name("zftpd-ps5-v1.5.0.elf"))

    def test_beta_unterscheidet_nichts(self) -> None:
        self.assertEqual(ws.kennung_aus_name("kstuff_lite_v1.10_Beta.elf"),
                         ws.kennung_aus_name("kstuff_lite_v1.10.elf"))
        self.assertEqual(ws.kennung_aus_name("ps5-app-dumper_v1.11_Beta.elf"),
                         ws.kennung_aus_name("ps5-app-dumper_v1.11.elf"))

    def test_schreibweise_des_spiegels_trifft_unsere(self) -> None:
        for spiegel, unser in (("elfldr", "elfldr-ps5_v0.27.elf"),
                               ("ftpsrv", "ftpsrv-ps5_v0.21.elf"),
                               ("klogsrv", "klogsrv-ps5_v0.9.elf"),
                               ("websrv", "websrv-ps5_v0.34.elf"),
                               ("zftpd", "zftpd-ps5-v1.5.0.elf")):
            with self.subTest(spiegel=spiegel):
                self.assertEqual(ws.kennung_aus_name(spiegel),
                                 ws.kennung_aus_name(unser))


class VergleichTests(unittest.TestCase):
    """Nur eindeutige Faelle gelten - sonst wird nichts behauptet."""

    def test_zahlen_werden_als_zahlen_verglichen(self) -> None:
        self.assertEqual(ws.vergleiche("1.2", "1.10"), "aelter")
        self.assertEqual(ws.vergleiche("0.21", "0.21.1"), "aelter")
        self.assertEqual(ws.vergleiche("5.28.0", "5.28.0"), "gleich")
        self.assertEqual(ws.vergleiche("1.7alpha13fix1", "1.6beta16"), "neuer")

    def test_vorabfassung_ist_aelter_als_die_fertige(self) -> None:
        """gp5: 1.0.0-beta3 steht vor 1.0.0 - und gleich zu sich selbst."""
        self.assertEqual(ws.vergleiche("1.0.0-beta3", "1.0.0-beta3"), "gleich")
        self.assertEqual(ws.vergleiche("1.0.0-beta3", "1.0.0"), "aelter")
        self.assertEqual(ws.vergleiche("1.0.0", "1.0.0-beta3"), "neuer")
        self.assertEqual(ws.vergleiche("0.9.0", "1.0.0-beta3"), "aelter")
        self.assertEqual(ws.vergleiche("1.0.0-beta2", "1.0.0-beta3"), "aelter")

    def test_mitgelieferte_beta_gilt_nicht_als_rueckstand(self) -> None:
        """gp5: Der Spiegel nennt ``1.0.0-beta3``; die gleichnamige Datei darf nicht als veraltet erscheinen."""
        liste = [{"name": "OnionHEN", "filename": "OnionHEN_v1.0.0-beta3.elf", "version": "1.0.0-beta3",
                  "source": "https://example.invalid/onionhen"}]
        payloads = {n: ws.fassung_aus_name(n) for n in ("OnionHEN_v1.0.0-beta3.elf", "OnionHEN_v0.9.0.elf")}
        self.assertEqual(["OnionHEN_v0.9.0.elf"], [b[0] for b in ws.rueckstaende(payloads, liste)])

    def test_vorabkennung_gehoert_nicht_zur_kennung(self) -> None:
        """gp5 R4T-3: ``-rc1``/``-alpha2`` machten aus der Datei ein anderes Werkzeug - kein Rueckstand mehr gefunden."""
        for name in ("tool_v2.0-alpha2.elf", "tool_v2.0-rc1.elf", "tool_v2.0-pre.elf", "tool_v2.0-beta1.elf"):
            with self.subTest(name=name):
                self.assertEqual(ws.kennung_aus_name("tool_v2.0.elf"), ws.kennung_aus_name(name))
        liste = [{"name": "tool", "filename": "tool_v2.0.elf", "version": "2.0", "source": "x"}]
        befunde = ws.rueckstaende({"tool_v2.0-rc1.elf": ws.fassung_aus_name("tool_v2.0-rc1.elf")}, liste)
        self.assertEqual(["tool_v2.0-rc1.elf"], [b[0] for b in befunde])

    def test_eine_vertippte_marke_des_autors_ist_kein_rueckstand(self) -> None:
        """30.12.2026: Der Spiegel uebernimmt die Marke ``1.17beta13b`` (gemeint ist 1.7beta13b) - ShadowMount+ 1.7beta14a stand
        deshalb bei jeder Werkzeugpruefung als veraltet da."""
        from ps5_validator.utils import werkzeug_updates as wu
        falsch = {alt: neu for w in wu.WERKZEUGE for alt, neu in w.marke_statt}
        self.assertEqual("1.7beta13b", falsch.get("1.17beta13b"))
        datei = {"shadowmountplus_v1.7beta14a.elf": "1.7beta14a"}
        for marke, veraltet in (("1.17beta13b", False), ("1.7beta15", True)):
            with self.subTest(marke=marke):
                liste = [{"name": "ShadowMountPlus", "filename": "shadowmountplus.elf", "version": marke, "source": "x"}]
                self.assertEqual(veraltet, bool(ws.rueckstaende(datei, liste, falsch)))

    def test_unvergleichbares_bleibt_unklar(self) -> None:
        self.assertEqual(ws.vergleiche("1.7alpha13", "1.7beta2"), "unklar")
        self.assertEqual(ws.vergleiche("", "1.0"), "unklar")
        self.assertEqual(ws.vergleiche("1.0", ""), "unklar")


class BestandAbgleichTests(unittest.TestCase):
    """Ordner gegen Lizenzdatei - an echten Dateien gemessen."""

    LIZENZ = (
        "# Lizenzen\n\n"
        "## Payloads im Ordner `helloworld/`\n\n"
        "| Datei | Projekt |\n| --- | --- |\n"
        "| `alpha_v1.0.elf` | Alpha |\n"
        "| `fehlt_v2.0.elf` | Fehlt im Ordner |\n\n"
        "## Verfahren, die nachgebaut wurden\n\n"
        "| **BestPig** | Starter `ps5-backpork.elf` |\n"
    )

    def _aufbau(self, basis: str) -> tuple[str, str]:
        ordner = os.path.join(basis, "helloworld")
        os.makedirs(ordner)
        for name in ("alpha_v1.0.elf", "ohne_zeile_v3.0.elf"):
            with open(os.path.join(ordner, name), "wb") as fh:
                fh.write(b"\x7fELF")
        lizenz = os.path.join(basis, "THIRD_PARTY_LICENSES.md")
        with open(lizenz, "w", encoding="utf-8") as fh:
            fh.write(self.LIZENZ)
        return ordner, lizenz

    def test_beide_richtungen_werden_gemeldet(self) -> None:
        with tempfile.TemporaryDirectory() as basis:
            ordner, lizenz = self._aufbau(basis)
            befund = ws.bestand_abgleichen(ordner, lizenz)
            self.assertEqual(befund["ohne_zeile"], ["ohne_zeile_v3.0.elf"])
            self.assertEqual(befund["ohne_datei"], ["fehlt_v2.0.elf"])

    def test_andere_abschnitte_zaehlen_nicht_mit(self) -> None:
        """``ps5-backpork.elf`` steht in der Danksagung und liegt woanders.

        Der erste Lauf am 17.09.2026 meldete genau diese Datei als fehlend.
        """
        with tempfile.TemporaryDirectory() as basis:
            _ordner, lizenz = self._aufbau(basis)
            self.assertNotIn("ps5-backpork.elf", ws.dokumentierte_dateien(lizenz))

    def test_ohne_abschnitt_wird_nichts_behauptet(self) -> None:
        with tempfile.TemporaryDirectory() as basis:
            lizenz = os.path.join(basis, "leer.md")
            with open(lizenz, "w", encoding="utf-8") as fh:
                fh.write("# Ohne Payload-Abschnitt\n\n`irgendwas.elf`\n")
            self.assertEqual(ws.dokumentierte_dateien(lizenz), set())

    def test_unlesbarer_ordner_liefert_nichts(self) -> None:
        self.assertEqual(ws.payloads_lesen(os.path.join(str(PROJEKT), "gibt-es-nicht")), {})


class RueckstandTests(unittest.TestCase):
    """Der Vergleich gegen die Liste - ohne Netz, mit fester Liste."""

    def test_aeltere_fassung_wird_gemeldet(self) -> None:
        befunde = ws.rueckstaende({"ftpsrv-ps5_v0.21.elf": "0.21"}, LISTE)
        self.assertEqual(len(befunde), 1, befunde)
        datei, unsere, ihre, quelle = befunde[0]
        self.assertEqual((datei, unsere, ihre), ("ftpsrv-ps5_v0.21.elf", "0.21", "0.21.1"))
        self.assertIn("github.com", quelle)

    def test_neuere_und_gleiche_bleiben_stumm(self) -> None:
        self.assertEqual(ws.rueckstaende({"ps5upload-5.28.0.elf": "5.28.0"}, LISTE), [])
        self.assertEqual(ws.rueckstaende(
            {"shadowmountplus_v1.7alpha13fix1.elf": "1.7alpha13fix1"}, LISTE), [])

    def test_fremde_reihe_wird_nicht_verglichen(self) -> None:
        """Die dr-Fassung von kstuff lite gehoert nicht zur Reihe 1.10."""
        self.assertEqual(ws.rueckstaende({"kstuff_lite_v1.2-dr_Beta2.elf": "1.2"}, LISTE), [])

    def test_ohne_fassung_kein_urteil(self) -> None:
        self.assertEqual(ws.rueckstaende({"ProsperoMgr.elf": ""}, LISTE), [])

    def test_leere_liste_meldet_nichts(self) -> None:
        self.assertEqual(ws.rueckstaende({"ftpsrv-ps5_v0.21.elf": "0.21"}, []), [])

    def test_pkg_manager_trotz_anderer_schreibweise(self) -> None:
        """Der Spiegel schreibt "PKG-Manager", unser Ordner "pkgmgr".

        Am 23.09.2026 gemessen: Die Liste fuehrte v1.2.4, bei uns lag 1.2.2 -
        und der Lauf schwieg, weil er die beiden Namen nie zusammenbrachte.
        """
        liste = [{"name": "PKG-Manager", "filename": "PKG-Manager_v1.2.4.elf",
                  "version": "v1.2.4",
                  "source": "https://github.com/itsPLK/ps5-pkg-manager/releases"}]
        befunde = ws.rueckstaende({"pkgmgr_v1.2.2.elf": "1.2.2"}, liste)
        self.assertEqual([b[:3] for b in befunde],
                         [("pkgmgr_v1.2.2.elf", "1.2.2", "1.2.4")])
        self.assertEqual(ws.rueckstaende({"pkgmgr_v1.2.4.elf": "1.2.4"}, liste), [])


class IconTests(unittest.TestCase):
    """Icons aus der Spiegelliste (19.10.2026) - ohne Netz, mit fester Liste."""

    #: 1x1-PNG (transparent), echte Bytes - taugt fuer eine echte Dekodierprobe.
    _MINI_PNG_B64 = (
        "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42"
        "YAAAAASUVORK5CYII=")

    def _liste(self) -> list:
        return [
            {"name": "ps5upload", "filename": "ps5upload_v7.1.8.elf",
             "icon_key": "schluessel-upload"},
            {"name": "PKG-Manager", "filename": "PKG-Manager_v1.5.1.elf",
             "icon_key": "schluessel-pkgmgr"},
            {"name": "onionHEN", "filename": "onionHEN_v0.9.0.elf"},  # ohne icon_key
        ]

    def test_icon_schluessel_je_kennung(self) -> None:
        zuordnung = ws.icon_schluessel_je_kennung(self._liste())
        self.assertEqual(zuordnung.get("ps5upload"), "schluessel-upload")
        self.assertEqual(zuordnung.get("pkgmgr"), "schluessel-pkgmgr")
        self.assertNotIn("onionhen", zuordnung)

    def test_icon_bytes_aus_data_uri(self) -> None:
        roh = ws.icon_bytes_aus_data_uri("data:image/png;base64,%s" % self._MINI_PNG_B64)
        self.assertTrue(roh.startswith(b"\x89PNG"))

    def test_icon_bytes_ohne_data_uri_meldet_fehler(self) -> None:
        with self.assertRaises(ValueError):
            ws.icon_bytes_aus_data_uri("https://example.com/bild.png")

    def test_icon_bytes_mit_kaputtem_base64_meldet_fehler(self) -> None:
        with self.assertRaises(ValueError):
            ws.icon_bytes_aus_data_uri("data:image/png;base64,***nicht_base64***")

    def test_icon_ist_raster_unterscheidet_png_von_svg(self) -> None:
        """Fund 19.10.2026: ein Teil der Spiegel-Icons liegt als SVG vor - Pillow/Tk
        koennen das nicht oeffnen (ohne cairosvg, nicht in requirements.txt). Eine
        solche Datei darf nie als ``.png`` abgelegt werden, nur um dann nie zu laden."""
        self.assertTrue(ws.icon_ist_raster("data:image/png;base64,%s" % self._MINI_PNG_B64))
        self.assertFalse(ws.icon_ist_raster("data:image/svg+xml;base64,PHN2Zz48L3N2Zz4="))
        self.assertFalse(ws.icon_ist_raster("nicht-einmal-eine-data-uri"))

    def test_icons_ablegen_ueberspringt_svg(self) -> None:
        ordner = tempfile.mkdtemp(prefix="icons_test_svg_")
        self.addCleanup(shutil.rmtree, ordner, ignore_errors=True)
        liste = [{"name": "webkit", "filename": "webkit-autoloader-installer_v0.6.1.elf",
                 "icon_key": "schluessel-svg"}]
        icons = {"schluessel-svg": "data:image/svg+xml;base64,PHN2Zz48L3N2Zz4="}
        ergebnis = ws.icons_ablegen(
            ordner, {"webkit-autoloader-installer_v0.6.1.elf": "0.6.1"}, liste, icons)
        self.assertEqual(ergebnis, {})

    def test_icons_ablegen_schreibt_nur_passende_dateien(self) -> None:
        ordner = tempfile.mkdtemp(prefix="icons_test_")
        self.addCleanup(shutil.rmtree, ordner, ignore_errors=True)
        icons = {"schluessel-upload": "data:image/png;base64,%s" % self._MINI_PNG_B64}
        payloads = {"ps5upload-7.1.8.elf": "7.1.8", "pkgmgr_v1.5.1.elf": "1.5.1",
                    "ps5-syslang-de-v0.3.elf": "0.3"}
        ergebnis = ws.icons_ablegen(ordner, payloads, self._liste(), icons)
        # ps5upload: Treffer in der Liste UND Icon vorhanden -> geschrieben.
        self.assertEqual(set(ergebnis), {"ps5upload"})
        self.assertTrue(os.path.isfile(ergebnis["ps5upload"]))
        with open(ergebnis["ps5upload"], "rb") as datei:
            self.assertTrue(datei.read().startswith(b"\x89PNG"))
        # pkgmgr: Treffer in der Liste, aber kein Icon in icons.json -> nichts geschrieben.
        # ps5-syslang-de: kein Treffer in der Liste ueberhaupt -> nichts geschrieben.
        self.assertFalse(os.path.exists(os.path.join(ordner, "pkgmgr.png")))

    def test_icons_ablegen_ohne_treffer_legt_nichts_an(self) -> None:
        basis = tempfile.mkdtemp(prefix="icons_test_leer_")
        self.addCleanup(shutil.rmtree, basis, ignore_errors=True)
        ordner = os.path.join(basis, "Payload-Icons")  # bewusst noch nicht angelegt
        ergebnis = ws.icons_ablegen(ordner, {"unbekannt_v1.0.elf": "1.0"}, self._liste(), {})
        self.assertEqual(ergebnis, {})
        self.assertFalse(os.path.isdir(ordner), "Ein leerer Treffer soll den Ordner nicht erst anlegen.")


class EchterBestandTests(unittest.TestCase):
    """Der wirkliche Bestand dieses Projekts, nicht nur ein Nachbau.

    Die uebrigen Pruefungen arbeiten mit Wegwerfordnern - sie wuerden nicht
    merken, wenn jemand eine Nutzlast hinzulegt und die Zeile in
    THIRD_PARTY_LICENSES.md vergisst. Genau das war am 17.09.2026 fuenfmal der
    Fall. Diese Pruefung sieht in den echten Ordner.
    """

    def test_helloworld_und_lizenzdatei_stimmen_ueberein(self) -> None:
        befund = ws.bestand_abgleichen(str(PROJEKT / "helloworld"),
                                       str(PROJEKT / "THIRD_PARTY_LICENSES.md"))
        self.assertEqual(befund, {"ohne_zeile": [], "ohne_datei": []})

    def test_es_gibt_ueberhaupt_nutzlasten(self) -> None:
        """Gegenprobe: Ein leerer Ordner bestuende die Pruefung oben immer."""
        payloads = ws.payloads_lesen(str(PROJEKT / "helloworld"))
        self.assertGreater(len(payloads), 20)
        ohne_fassung = [n for n, f in payloads.items() if not f]
        # Sieben am 02.10.2026: bdj_unpatch_1340 und unjail-ps5app-payload trugen
        # nie eine Punktzahl; dazu kamen PoorDS4 (Vorabfassung "rc51", dreimal),
        # garlic-worker (Freigabe "latest", benannt nach dem Datum) und MemDBG
        # (Nachtbau, benannt nach dem Datum). Ein kaputter Fassungsleser lieferte
        # fuer fast alle 53 Dateien nichts - das faengt die Grenze weiter ab.
        self.assertLessEqual(len(ohne_fassung), 9,
                             "Mehr Dateien ohne Fassung im Namen als erwartet: %s"
                             % ohne_fassung)


class FremdwerkzeugFassungTests(unittest.TestCase):
    """Der Bericht nennt die Fassung selbst installierter Werkzeuge.

    Anlass: Die hier installierte OSFMount-Fassung war 3.1.1003 vom Maerz
    2024, waehrend der Hersteller in 3.2 einen Treiberabsturz behoben hat. Im
    Programm stand davon nichts - nur der Pfad.
    """

    def test_ohne_datei_keine_fassung(self) -> None:
        from ps5_validator.utils.diagnose_befund import Diagnosebericht
        self.assertEqual(Diagnosebericht._dateifassung(""), "")
        self.assertEqual(Diagnosebericht._dateifassung(
            str(PROJEKT / "gibt-es-nicht-xyz.exe")), "")

    @unittest.skipUnless(os.name == "nt", "Fassungsangaben gibt es nur unter Windows")
    def test_windows_programm_hat_eine_fassung(self) -> None:
        from ps5_validator.utils.diagnose_befund import Diagnosebericht
        fassung = Diagnosebericht._dateifassung(sys.executable)
        self.assertRegex(fassung, r"^\d+\.\d+\.\d+\.\d+$",
                         "Keine Fassung aus %s gelesen" % sys.executable)

    def test_der_bericht_nennt_sie(self) -> None:
        """Am Syntaxbaum: Der Abschnitt der Fremdwerkzeuge fragt danach."""
        bericht = ast.parse(
            (PROJEKT / "ps5_validator" / "utils" / "diagnose_befund.py").read_text(
                encoding="utf-8"))
        abschnitt = next(k for k in ast.walk(bericht)
                         if isinstance(k, ast.FunctionDef)
                         and k.name == "_diagnose_werkzeuge")
        self.assertIn("_dateifassung",
                      {k.func.attr for k in ast.walk(abschnitt)
                       if isinstance(k, ast.Call) and isinstance(k.func, ast.Attribute)})


class EingehaengtTests(unittest.TestCase):
    """Die Pruefung muss im Bericht und an der Kommandozeile ankommen."""

    def test_abschnitt_steht_im_bericht(self) -> None:
        from ps5_validator.utils import diagnose_befund
        namen = [bauer for _schluessel, bauer in diagnose_befund.Diagnosebericht.ABSCHNITTE]
        self.assertIn("_diagnose_werkzeugpflege", namen)
        self.assertTrue(hasattr(diagnose_befund.Diagnosebericht, "_diagnose_werkzeugpflege"))

    def test_hauptfenster_reicht_den_abschnitt_durch(self) -> None:
        """Ohne Weiterleitung faellt der Abschnitt im Fenster stillschweigend aus."""
        baum = ast.parse(HAUPTDATEI.read_text(encoding="utf-8"))
        namen = {k.name for k in ast.walk(baum) if isinstance(k, ast.FunctionDef)}
        self.assertIn("_diagnose_werkzeugpflege", namen)
        self.assertIn("_run_werkzeugpflege", namen)

    def test_der_schalter_ist_verdrahtet(self) -> None:
        text = HAUPTDATEI.read_text(encoding="utf-8")
        stelle = text.index('"--werkzeuge-pruefen"')
        self.assertIn("_run_werkzeugpflege", text[stelle:stelle + 200])

    #: Nur diese beiden Funktionen duerfen ins Netz - beide nur aus einem
    #: ausdruecklichen Aufruf heraus (Knopf "Updates" bzw. "Icons laden"),
    #: nie von einem Diagnoselauf oder Programmstart.
    _NETZFUNKTIONEN = frozenset({"spiegel_holen", "icons_holen"})

    def test_ohne_schalter_kein_netz(self) -> None:
        """Nur die bekannten Netzfunktionen duerfen ins Netz - und nur von dort gerufen."""
        quelle = (PROJEKT / "ps5_validator" / "utils" / "werkzeugstaende.py").read_text(
            encoding="utf-8")
        baum = ast.parse(quelle)
        for knoten in ast.walk(baum):
            if not isinstance(knoten, ast.FunctionDef):
                continue
            text = ast.unparse(knoten)
            if knoten.name in self._NETZFUNKTIONEN:
                self.assertIn("urlopen", text)
            else:
                self.assertNotIn("urlopen", text,
                                 "%s geht selbst ins Netz" % knoten.name)
        # Am Syntaxbaum, nicht am Wortlaut: Der Abschnitt **erklaert** in
        # seinem Kommentar, dass er nicht ins Netz geht, und nennt dabei die
        # Funktion, die es taete. Eine Textsuche schlug genau darauf an.
        bericht = ast.parse(
            (PROJEKT / "ps5_validator" / "utils" / "diagnose_befund.py").read_text(
                encoding="utf-8"))
        abschnitt = next(k for k in ast.walk(bericht)
                         if isinstance(k, ast.FunctionDef)
                         and k.name == "_diagnose_werkzeugpflege")
        gerufen = {k.func.attr for k in ast.walk(abschnitt)
                   if isinstance(k, ast.Call) and isinstance(k.func, ast.Attribute)}
        self.assertTrue(gerufen, "Keine Aufrufe gefunden - der Test misst nichts")
        for netz in ("spiegel_holen", "icons_holen", "urlopen", "urlretrieve"):
            with self.subTest(aufruf=netz):
                self.assertNotIn(netz, gerufen,
                                 "Der Diagnosebericht geht von selbst ins Netz")


class NennungTests(unittest.TestCase):
    """Wird jeder mitgelieferte Fremdbestand in THIRD_PARTY_LICENSES.md genannt?

    Gemessen am 20.09.2026: Zwei Ordner lagen in jeder Auslieferung, ohne in
    der Lizenzdatei zu stehen - ``AMPR_PackTools-4.0`` (Werkzeugkette zum AMPR
    EMU, 13 Dateien in der EXE) und ``PS5-AppInstall`` (appinst.elf, abgeleitet
    vom PS5 Payload SDK, GPL-3). Dieser Waechter zwingt bei jedem neuen Ordner
    zu einer Entscheidung: eigener Bestand oder Nennung.
    """

    #: Fremdbestand: Ordner -> ein Text, der dafuer in der Lizenzdatei steht.
    FREMD = {
        # Seit v1.9.70: 7-Zip fuer Archive als Quelle (Zip, 7z, RAR). Fiel erst im Volllauf von v1.9.71 auf.
        "7-Zip-26.07": "7-Zip",
        "AMPR_PackTools-4.0": "AMPR PackTools",
        "Backport_Fakelibs": "Backport_Fakelibs",
        # Seit v2.0.0: die Befehlszeile von Dump Forge (quer3q), der Paketersteller des Bereichs "PKG / FPKG". Fiel erst im Volllauf vom
        # 18.11.2026 auf - die Lizenzdatei nannte sie schon, der Wächter kannte den Ordner nicht.
        "Dump-Forge-CLI": "Dump-Forge-CLI/",
        "MkPFS-1.1.0": "MkPFS 1.1.0",
        "OrbisPkgTool-1.0.0": "OrbisPkgTool",
        "PS4FFPFSC-0.2.9": "PS4 FFPFSC",
        "PS5-AppInstall": "PS5-AppInstall",
        # Seit v1.9.71: das Werkzeug hinter "PS5 PKG Dump & Image Converter" (net10.0, je Plattform ein Ordner).
        "PS5-PKG-Tool": "PS5-PKG-Tool",
        "PS5-Wee-Tools-0.1.8": "PS5 Wee Tools",
        "PS5 WebKit Autoloader": "PS5 WebKit Autoloader",
        "PlayGo & AMPR_EMU": "libScePlayGo-Stub",
        "ProsperoPkg-2.5": "LibProsperoPkg",
        "UFS2Tool-4.1": "UFS2Tool",
        # Seit v1.9.64: oeffentliche GitHub-Profilbilder fuer das Credits-Fenster. Fiel erst nach dem
        # Release-Commit auf - die Pruefung liest nur verfolgte Dateien, und im Volllauf davor war der
        # Ordner noch unverfolgt.
        "credits": "Profilbilder im Fenster CREDITS",
        "helloworld": "helloworld",
    }
    #: Eigener Bestand - hier gibt es nichts zu nennen.
    #: Eigene Ordner. ``libs`` traegt im Repo **nur** die eigene Anleitung -
    #: was der Anwender hineinlegt (eine eigene LibProsperoPkg, ein
    #: SDK-Baukasten) ist gitignoriert und wird nicht mitgeliefert. Er gehoert
    #: deshalb nicht nach FREMD: In THIRD_PARTY_LICENSES.md stuende sonst eine
    #: Zeile fuer etwas, das wir gar nicht weitergeben. (``Streaming`` stand
    #: hier bis zum 25.09.2026 - mit ProsperoLight ist der Ordner heraus.)
    EIGEN = {"ps5_validator", "Hintergrundbilder", "Anleitungen", ".github",
             "libs", "release_notes", "scripts", "tests", "docs"}

    @classmethod
    def setUpClass(cls) -> None:
        import subprocess

        def _git(*argumente) -> list:
            lauf = subprocess.run(["git", "ls-files", *argumente], cwd=str(PROJEKT),
                                  capture_output=True, text=True, encoding="utf-8",
                                  errors="replace", check=False)
            return lauf.stdout.splitlines()

        # Geloescht, aber noch nicht eingetragen, liefert kein Bau mehr aus
        # (25.09.2026: Streaming/README.md stand noch im Index, nachdem
        # ProsperoLight heraus war). Gleiche Schreibweise in beiden Listen -
        # deshalb abziehen statt den Pfad auf der Platte nachzusehen.
        geloescht = set(_git("--deleted"))
        cls.ordner = {zeile.split("/", 1)[0] for zeile in _git()
                      if "/" in zeile and zeile not in geloescht}
        cls.lizenzen = (PROJEKT / "THIRD_PARTY_LICENSES.md").read_text(
            encoding="utf-8", errors="replace")

    def test_die_pruefung_sieht_die_ordner_ueberhaupt(self) -> None:
        """Anker - ohne Git-Arbeitskopie waere alles darunter stumm richtig."""
        if not self.ordner:
            self.skipTest("keine Git-Arbeitskopie")
        self.assertIn("ps5_validator", self.ordner)

    def test_jeder_ordner_ist_eingeordnet(self) -> None:
        if not self.ordner:
            self.skipTest("keine Git-Arbeitskopie")
        unbekannt = sorted(self.ordner - set(self.FREMD) - self.EIGEN)
        self.assertEqual(
            [], unbekannt,
            "Neuer mitgelieferter Ordner: entweder in FREMD mit einer Nennung "
            "in THIRD_PARTY_LICENSES.md oder in EIGEN aufnehmen:\n  "
            + "\n  ".join(unbekannt))

    def test_jeder_fremdordner_steht_in_der_lizenzdatei(self) -> None:
        for ordner, nennung in sorted(self.FREMD.items()):
            with self.subTest(ordner=ordner):
                self.assertIn(nennung, self.lizenzen,
                              "%s liegt bei, wird aber nicht genannt" % ordner)

    def test_die_credits_nennen_die_werkzeuge(self) -> None:
        """Das Fenster CREDITS nennt die Werkzeuge, nicht nur die Lizenzdatei."""
        from ps5_validator.utils.i18n import STRINGS
        zeile = STRINGS["credits.tools_line"]
        for name in ("UFS2Tool", "LibProsperoPkg", "PS4 FFPFSC", "OrbisPkgTool", "PS5 Wee Tools",
                     "AMPR PackTools", "PS5 Payload SDK"):
            for sprache in ("de", "en"):
                with self.subTest(name=name, sprache=sprache):
                    self.assertIn(name, zeile[sprache])


class GplTextTests(unittest.TestCase):
    """Der Wortlaut der GPL liegt bei den GPL-Payloads in ``helloworld``.

    Bis zum 25.09.2026 stand diese Pruefung beim Koppel-Assistenten (Remote
    Play), der mit ActRemoteLink den Anlass gab. Der Assistent ist heraus -
    der Text gilt weiter fuer PKG Manager, ActRemoteLink, OnionHEN und unjail.
    """

    #: SHA-256 des unveraenderten GPL-3.0-Textes der FSF (35.149 Bytes) -
    #: derselbe wie ``PS4FFPFSC-0.2.9/LICENSES/MkPFS-GPL-3.0.txt``.
    GPL3_SHA256 = "3972dc9744f6499f0f9b2dbf76696f2ae7ad8af9b23dde66d6af86c9dfb36986"

    #: Woher die beiden ActRemoteLink-Payloads kommen (Release v2.0).
    ACTREMOTELINK = ("https://github.com/francoataffarel/ActRemoteLink/releases/"
                     "download/v2.0/ActRemoteLink.zip")

    def test_der_gpl_text_liegt_bei(self) -> None:
        """Wunsch des Nutzers (24.09.2026) - und damit in jedem Bau, denn alle
        drei Specs betten den ganzen Ordner ein."""
        import hashlib
        pfad = PROJEKT / "helloworld" / "LICENSE-GPL-3.0.txt"
        self.assertTrue(pfad.is_file(), "helloworld/LICENSE-GPL-3.0.txt fehlt.")
        self.assertEqual(self.GPL3_SHA256, hashlib.sha256(pfad.read_bytes()).hexdigest(),
                         "Der Lizenztext muss unveraendert beiliegen.")
        liste = (PROJEKT / "THIRD_PARTY_LICENSES.md").read_text(encoding="utf-8")
        self.assertIn("`helloworld/LICENSE-GPL-3.0.txt`", liste)
        for spec in ("PS5ImageConverter_Pro.spec", "PS5ImageConverter_Pro_linux.spec",
                     "PS5ImageConverter_Pro_macos.spec"):
            with self.subTest(spec=spec):
                self.assertIn("_datas.append((_helloworld, 'helloworld'))",
                              (PROJEKT / spec).read_text(encoding="utf-8"))

    #: Seit 03.12.2026: Apache-2.0 (ps-patch-system, LICENSE des Projekts, 11.357 Bytes) und LGPL-2.1 (libsmb2 in ps5-smbd,
    #: ``third_party/libsmb2-LICENCE-LGPL-2.1.txt``, 26.530 Bytes) - beide gleich den bekannten Texten von apache.org bzw. der FSF.
    WEITERE_TEXTE = {
        "LICENSE-Apache-2.0.txt": ("c71d239df91726fc519c6eb72d318ec65820627232b2f796219e87dcf35d0ab4", "ps-patch-system_"),
        "LICENSE-LGPL-2.1.txt": ("dc626520dcd53a22f727af3ee42c770e56c97a64fe3adb063799d8ab032fe551", "ps5-smbd_v"),
    }

    def test_die_weiteren_lizenztexte_liegen_bei_ihren_payloads(self) -> None:
        """Wer ein Payload unter einer anderen Lizenz mitliefert, legt deren Wortlaut bei - und nennt ihn in der Liste."""
        import hashlib
        liste = (PROJEKT / "THIRD_PARTY_LICENSES.md").read_text(encoding="utf-8")
        for name, (summe, payload) in self.WEITERE_TEXTE.items():
            with self.subTest(name=name):
                pfad = PROJEKT / "helloworld" / name
                self.assertTrue(pfad.is_file(), "helloworld/%s fehlt." % name)
                self.assertEqual(summe, hashlib.sha256(pfad.read_bytes()).hexdigest(), "Der Lizenztext muss unveraendert beiliegen.")
                self.assertIn("`helloworld/%s`" % name, liste)
                self.assertTrue(any(p.name.startswith(payload) for p in (PROJEKT / "helloworld").glob("*.elf")),
                                "Der Text gehoert zu %s* - liegt das Payload nicht mehr bei, gehoert er mit heraus." % payload)

    def test_die_lizenzliste_nennt_die_quelle_von_actremotelink(self) -> None:
        """Die beiden Payloads bleiben in ``helloworld`` - und mit ihnen die Quelle."""
        liste = (PROJEKT / "THIRD_PARTY_LICENSES.md").read_text(encoding="utf-8")
        self.assertIn(self.ACTREMOTELINK, liste)
        for muster in ("actremotelink_agent_v", "actremotelink_pin_notify_v"):
            with self.subTest(muster=muster):
                self.assertTrue(any(p.name.startswith(muster)
                                    for p in (PROJEKT / "helloworld").glob("*.elf")))


if __name__ == "__main__":
    unittest.main()
