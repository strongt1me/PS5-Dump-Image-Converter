# -*- coding: utf-8 -*-
"""Mehrfache Schluessel bearbeiten, und den Bestand der Konsole sichern.

Beides ist am 05.09.2026 aus der fuehrenden Arbeitskopie uebernommen worden
(siehe deren ``ini_config.py`` und ``_smp_sicherung_ablegen``), aber gegen
diesen Quelltext geprueft statt abgeschrieben.

**Warum mehrfache Schluessel ueberhaupt ein Thema sind.** Die
``config.ini`` von ShadowMount+ kennt sieben Schluessel, die auf mehreren
Zeilen stehen duerfen - eine je Suchpfad, je Abbild, je Titel. Ein
gewoehnliches Woerterbuch kann das nicht abbilden: ``parse_flat_ini``
behaelt den letzten Wert, und aus drei Suchpfaden wird einer. Die Zeilenzahl
bleibt dabei gleich, also faellt es niemandem auf.

Bis v1.9.5 half sich dieses Projekt damit, solche Zeilen **unangetastet** zu
lassen - kein Verlust, aber auch nicht bearbeitbar. Jetzt werden die sieben
benannten Schluessel mit ``" | "`` zu einer Editorzeile zusammengezogen und
beim Schreiben wieder verteilt. Jeder ANDERE mehrfache Schluessel bleibt
weiterhin woertlich stehen: Die naechste Payload-Fassung kann eigene
Schluessel bringen.
"""
from __future__ import annotations

import io
import os
import sys
import tempfile
import unittest
from pathlib import Path

PROJEKT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJEKT))

import pruefumgebung                                        # noqa: E402
pruefumgebung.umlenken("smp_konfig")

from ps5_validator.utils.ini_config import (                # noqa: E402
    WIEDERHOLBARE_SCHLUESSEL,
    datei_text,
    fuer_anzeige,
    fuer_datei,
    mehrfach_schluessel,
    merge_flat_ini,
    parse_flat_ini,
    parse_flat_ini_multi,
    render_flat_ini,
)
import PS5ImageConverter_Pro_FINAL_revised as APP           # noqa: E402

VORLAGE = """# ShadowMount+ Konfiguration
# scanpath=<absolute_path>  (wiederholbar)

scanpath=/mnt/usb0
scanpath=/data/games
debug=1
# api_port=9090
"""


class LesenTests(unittest.TestCase):
    """Kein Wert geht beim Lesen verloren."""

    def test_der_einfache_leser_verliert_werte(self):
        """Die Vorbedingung - ohne sie braeuchte es das alles nicht."""
        einfach = parse_flat_ini(VORLAGE)
        self.assertEqual("/data/games", einfach["scanpath"],
                         "Der letzte gewinnt - der erste ist weg.")

    def test_der_mehrfachleser_behaelt_alle(self):
        mehr = parse_flat_ini_multi(VORLAGE)
        self.assertEqual(["/mnt/usb0", "/data/games"], mehr["scanpath"])
        self.assertEqual(["1"], mehr["debug"])

    def test_auskommentiertes_zaehlt_nicht(self):
        mehr = parse_flat_ini_multi(VORLAGE)
        self.assertNotIn("api_port", mehr,
                         "Eine auskommentierte Vorlage ist kein Wert.")

    def test_die_anzeige_zieht_sie_zu_einer_zeile(self):
        anzeige = fuer_anzeige(parse_flat_ini_multi(VORLAGE))
        self.assertEqual("/mnt/usb0 | /data/games", anzeige["scanpath"])
        self.assertEqual("1", anzeige["debug"],
                         "Ein einfacher Schluessel bleibt einfach.")

    def test_der_trenner_taugt_fuer_die_echten_werte(self):
        """Doppelpunkt und Leerzeichen kaemen nicht infrage.

        ``image_sector`` traegt selbst einen Doppelpunkt, und Dateinamen
        duerfen Leerzeichen haben.
        """
        mehr = {"image_sector": ["mein spiel.ffpkg:4096", "anderes.ffpkg:512"]}
        anzeige = fuer_anzeige(mehr)
        self.assertEqual(["mein spiel.ffpkg:4096", "anderes.ffpkg:512"],
                         fuer_datei(anzeige)["image_sector"])


class SchreibenTests(unittest.TestCase):
    """Was der Editor zeigt, kommt so auf der Konsole an."""

    def _zeilen(self, text: str, schluessel: str) -> list[str]:
        return [z.split("=", 1)[1] for z in text.splitlines()
                if z.strip().startswith(schluessel + "=")]

    def test_geaenderte_werte_landen_je_auf_ihrer_zeile(self):
        anzeige = fuer_anzeige(parse_flat_ini_multi(VORLAGE))
        anzeige["scanpath"] = "/mnt/usb1 | /data/spiele"
        neu = merge_flat_ini(VORLAGE, fuer_datei(anzeige))
        self.assertEqual(["/mnt/usb1", "/data/spiele"],
                         self._zeilen(neu, "scanpath"))

    def test_ein_dritter_wert_kommt_in_den_anhang(self):
        """Die Vorlage hat zwei Zeilen, der Editor drei Werte."""
        anzeige = fuer_anzeige(parse_flat_ini_multi(VORLAGE))
        anzeige["scanpath"] = "/a | /b | /c"
        neu = merge_flat_ini(VORLAGE, fuer_datei(anzeige), header_comment="Neu")
        self.assertEqual(["/a", "/b", "/c"], self._zeilen(neu, "scanpath"),
                         "Der dritte Wert ist stillschweigend verschwunden.")

    def test_ein_wert_weniger_kommentiert_die_uebrige_zeile_aus(self):
        anzeige = fuer_anzeige(parse_flat_ini_multi(VORLAGE))
        anzeige["scanpath"] = "/nur-einer"
        neu = merge_flat_ini(VORLAGE, fuer_datei(anzeige))
        self.assertEqual(["/nur-einer"], self._zeilen(neu, "scanpath"))
        self.assertIn("# scanpath=/data/games", neu,
                      "Die zweite Zeile muss auskommentiert dastehen, nicht "
                      "geloescht - auf der Konsole ist das umkehrbar.")

    def test_eine_geleerte_zeile_kommentiert_alle_aus(self):
        anzeige = fuer_anzeige(parse_flat_ini_multi(VORLAGE))
        anzeige["scanpath"] = ""
        neu = merge_flat_ini(VORLAGE, fuer_datei(anzeige))
        self.assertEqual([], self._zeilen(neu, "scanpath"))
        self.assertIn("# scanpath=/mnt/usb0", neu)

    def test_kommentare_und_vorlagen_bleiben(self):
        anzeige = fuer_anzeige(parse_flat_ini_multi(VORLAGE))
        anzeige["scanpath"] = "/a | /b"
        neu = merge_flat_ini(VORLAGE, fuer_datei(anzeige))
        self.assertIn("# ShadowMount+ Konfiguration", neu)
        self.assertIn("# api_port=9090", neu)

    def test_render_schreibt_listen_zeilenweise(self):
        """Sonst stuende dort die Python-Schreibweise."""
        text = render_flat_ini({"scanpath": ["/a", "/b"], "debug": "1"})
        self.assertIn("scanpath=/a", text)
        self.assertIn("scanpath=/b", text)
        self.assertNotIn("[", text)


class FremdeSchluesselTests(unittest.TestCase):
    """Was nicht benannt ist, bleibt unangetastet."""

    FREMD = "eigener_pfad=/x\neigener_pfad=/y\ndebug=1\n"

    def test_ein_unbekannter_mehrfachschluessel_wird_nicht_gleichgemacht(self):
        """Eine Payload-Fassung kann eigene Mehrfachschluessel bringen.

        Ohne diese Sperre bekaeme jede ihrer Zeilen denselben Wert - der
        Verlust, den die Namensliste allein nicht verhindert.
        """
        self.assertNotIn("eigener_pfad", WIEDERHOLBARE_SCHLUESSEL)
        self.assertIn("eigener_pfad", mehrfach_schluessel(self.FREMD))
        neu = merge_flat_ini(self.FREMD, {"eigener_pfad": "/z", "debug": "0"})
        self.assertIn("eigener_pfad=/x", neu)
        self.assertIn("eigener_pfad=/y", neu)
        self.assertNotIn("eigener_pfad=/z", neu)
        self.assertIn("debug=0", neu, "Der einfache Schluessel muss wirken.")

    def test_mit_einer_liste_laesst_er_sich_doch_setzen(self):
        """Wer es ausdruecklich will, kann - eine Liste sagt die Absicht."""
        neu = merge_flat_ini(self.FREMD, {"eigener_pfad": ["/z", "/w"]})
        self.assertIn("eigener_pfad=/z", neu)
        self.assertIn("eigener_pfad=/w", neu)


class SicherungTests(unittest.TestCase):
    """Der Bestand der Konsole wird gesichert, bevor jemand ihn ueberschreibt."""

    def setUp(self):
        self.gui = APP.PS5ConverterGUI.__new__(APP.PS5ConverterGUI)
        self.ordner = tempfile.mkdtemp(prefix="smpbak_")
        self.addCleanup(lambda: __import__("shutil").rmtree(self.ordner,
                                                            ignore_errors=True))
        # Das Original merken und zuruecksetzen, nicht mit "del" entfernen:
        # Es ist eine Methode der echten Klasse, und ein del liesse sie fuer
        # jede spaetere Testdatei im selben Prozess fehlen.
        self._original = APP.PS5ConverterGUI.__dict__["_smp_sicherungsorte"]
        self.addCleanup(setattr, APP.PS5ConverterGUI, "_smp_sicherungsorte",
                        self._original)
        APP.PS5ConverterGUI._smp_sicherungsorte = classmethod(
            lambda cls, _o=self.ordner: [_o])

    def test_der_gelesene_text_wird_abgelegt(self):
        pfad, fehler = self.gui._smp_sicherung_ablegen(
            "/data/shadowmount/config.ini", "debug=1\nscanpath=/a\n")
        self.assertEqual("", fehler)
        self.assertTrue(os.path.isfile(pfad))
        with io.open(pfad, encoding="utf-8") as fh:
            self.assertEqual("debug=1\nscanpath=/a\n", fh.read())

    def test_der_name_traegt_die_datei_und_die_zeit(self):
        pfad, _ = self.gui._smp_sicherung_ablegen(
            "/data/shadowmount/config.ini", "debug=1\n")
        name = os.path.basename(pfad)
        self.assertTrue(name.startswith("config.ini_"), name)
        self.assertTrue(name.endswith(".bak"), name)

    def test_zwei_sicherungen_ueberschreiben_sich_nicht(self):
        """Zwei Sicherungen in derselben Sekunde bleiben beide erhalten.

        Bis zum 17.09.2026 pruefte dieser Test nur, dass im Namen ein "_"
        steht - das kommt aus dem festen Format und stuende auch bei leerem
        Stempel da. Der Stempel geht auf Sekunden, geoeffnet wurde mit "w":
        Die zweite Sicherung ersetzte die erste still.
        """
        from unittest import mock
        with mock.patch.object(APP.time, "strftime",
                               lambda *_a: "2026-09-17_12-00-00"):
            erste, f1 = self.gui._smp_sicherung_ablegen("/x/config.ini", "a=1\n")
            zweite, f2 = self.gui._smp_sicherung_ablegen("/x/config.ini", "a=2\n")
        self.assertEqual(("", ""), (f1, f2))
        self.assertNotEqual(erste, zweite, "Beide Sicherungen tragen denselben Namen.")
        with io.open(erste, encoding="utf-8") as fh:
            self.assertEqual("a=1\n", fh.read(), "Die erste Sicherung wurde ersetzt.")
        with io.open(zweite, encoding="utf-8") as fh:
            self.assertEqual("a=2\n", fh.read())

    def test_ohne_inhalt_wird_nichts_abgelegt(self):
        pfad, fehler = self.gui._smp_sicherung_ablegen("/x/config.ini", "")
        self.assertEqual("", pfad)
        self.assertEqual("smpbak.error_empty", fehler)
        self.assertEqual([], os.listdir(self.ordner))

    def test_ein_unbeschreibbarer_ort_meldet_sich(self):
        # Eine Datei dort, wo ein Ordner entstehen muesste - os.makedirs
        # scheitert daran mit OSError, ohne dass es Rechte braucht.
        with io.open(os.path.join(self.ordner, "datei_statt_ordner"), "w") as fh:
            fh.write("x")
        APP.PS5ConverterGUI._smp_sicherungsorte = classmethod(
            lambda cls, _o=self.ordner: [os.path.join(_o, "datei_statt_ordner", "tiefer")])
        pfad, fehler = self.gui._smp_sicherung_ablegen("/x/config.ini", "a=1\n")
        self.assertEqual("", pfad)
        self.assertEqual("smpbak.error_write", fehler)

    def test_eine_datei_in_ansi_wird_byte_fuer_byte_gesichert(self):
        """Eine config.ini, die nicht in UTF-8 vorlag ("ANSI", Pruefung 04.12.2026).

        Der Editor liest sie seitdem verlustfrei (``datei_text``). Bis dahin stand in der Sicherung ``EF BF BD``
        statt des Umlauts; mit ``encoding="utf-8"`` braeche das verlustfreie Lesen die Sicherung mit
        ``UnicodeEncodeError`` ab - und der ist kein ``OSError``.
        """
        roh = b"# Spiele f\xfcr mich\r\ndebug=1\r\nscanpath=/mnt/k\xe4se\r\n"
        pfad, fehler = self.gui._smp_sicherung_ablegen("/data/shadowmount/config.ini", datei_text(roh))
        self.assertEqual("", fehler)
        with io.open(pfad, "rb") as fh:
            self.assertEqual(roh, fh.read())


class AnzeigeTests(unittest.TestCase):
    """Ein ungueltiges Byte aus einer Datei der Konsole erscheint im Protokoll als U+FFFD (Pruefung 04.12.2026).

    Das verlustfreie Lesen (``datei_text``) laesst es als Ersatz-Surrogat im Text. Im Protokoll zeigte Tk es falsch,
    und der Diagnosebericht, der den Protokollschwanz enthaelt, wird streng in UTF-8 geschrieben.
    """

    def test_protokollzeile_traegt_das_ersatzzeichen(self):
        gui = APP.PS5ConverterGUI.__new__(APP.PS5ConverterGUI)
        zeile = gui._clean_log_text("scanpath: " + datei_text(b"/mnt/f\xfcr") + "\n")
        self.assertEqual("scanpath: /mnt/f" + chr(0xFFFD) + "r\n", zeile)
        zeile.encode("utf-8")


class SicherungsortTests(unittest.TestCase):
    """Zwei Orte, weil der erste schreibgeschuetzt sein kann."""

    def test_im_testlauf_wird_nicht_neben_das_programm_geschrieben(self):
        """Sonst legt ein Testlauf echte Sicherungen im Projektordner ab.

        Genau das ist am 05.09.2026 passiert: test_shadowmount_editor setzt
        ``messagebox.askyesno`` auf ``True`` und beantwortet damit auch die
        Frage nach der Sicherung. Acht .bak-Dateien lagen danach neben dem
        Quelltext. Der erste Ort ist aus der Quelle gestartet nun einmal der
        Projektordner.
        """
        projekt = os.path.normcase(str(PROJEKT))
        for ort in APP.PS5ConverterGUI._smp_sicherungsorte():
            with self.subTest(ort=ort):
                self.assertNotEqual(projekt,
                                    os.path.normcase(os.path.dirname(ort)),
                                    "Ein Testlauf wuerde hier schreiben.")

    def test_ausserhalb_des_testlaufs_gibt_es_beide_orte(self):
        """Die Gegenrichtung - sonst waere die Sperre oben zu grob.

        Im echten Betrieb muss der Ort neben dem Programm bestehen bleiben:
        Wer die EXE weitergibt, findet seine Sicherungen daneben.
        """
        from unittest import mock
        with mock.patch.object(APP, "_IM_TESTLAUF", False):
            orte = APP.PS5ConverterGUI._smp_sicherungsorte()
        self.assertGreaterEqual(len(orte), 2,
                                "Unter Programme\\ ist der erste Ort nicht "
                                "beschreibbar - dann braucht es den zweiten.")

    def test_der_zweite_ort_folgt_der_umlenkung(self):
        """Sonst schriebe ein Testlauf in den Bestand des Anwenders."""
        orte = APP.PS5ConverterGUI._smp_sicherungsorte()
        umgelenkt = os.environ.get("PS5CONV_KONFIGORDNER", "")
        if not umgelenkt:
            self.skipTest("Ohne Umlenkung nicht pruefbar")
        self.assertTrue(
            any(os.path.normcase(umgelenkt) in os.path.normcase(o) for o in orte),
            "Kein Ort liegt im umgelenkten Einstellungsordner: %r" % (orte,))

    def test_der_ordner_wird_nicht_im_voraus_angelegt(self):
        """Ein leerer Ordner neben dem Programm waere nur Verwirrung.

        Bis zum 17.09.2026 prueften die Zusicherungen nur, dass zweimal
        derselbe Name kommt - ob danach ein Ordner existiert, sah niemand
        nach. Jetzt an einem Ort, den es sicher noch nicht gibt.
        """
        basis = tempfile.mkdtemp(prefix="smpbak_ort_")
        self.addCleanup(lambda: __import__("shutil").rmtree(basis, ignore_errors=True))
        orte = [os.path.join(basis, "erster"), os.path.join(basis, "zweiter")]
        original = APP.PS5ConverterGUI.__dict__["_smp_sicherungsorte"]
        self.addCleanup(setattr, APP.PS5ConverterGUI, "_smp_sicherungsorte", original)
        APP.PS5ConverterGUI._smp_sicherungsorte = classmethod(lambda cls, _o=orte: list(_o))
        ordner = APP.PS5ConverterGUI._smp_sicherungsordner()
        self.assertEqual(orte[0], ordner, "Es muss der erste Ort genannt werden.")
        self.assertEqual([], os.listdir(basis),
                         "Die blosse Abfrage hat einen Ordner angelegt.")


if __name__ == "__main__":
    unittest.main()
