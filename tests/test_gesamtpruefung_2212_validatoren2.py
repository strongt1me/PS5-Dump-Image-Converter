# -*- coding: utf-8 -*-
"""Gesamtpruefung vom 22.12.2026, Runde 2: Luecken, die ein Gegenleser in den Korrekturen fuer Aufgabe 8 fand.

Die Korrekturen selbst haelt ``test_gesamtpruefung_2212_validatoren`` fest; von dort kommen die Abbilder und die Helfer.
Zu jedem Befund gehoert eine Gegenprobe: ohne die Korrektur schlaegt der Test an. Jeder Test prueft auch die heile Seite -
ein falscher Alarm an einem heilen Abbild waere schlimmer als der Befund.

PFS-Abbilder (``FfpfsValidator._aufbau_beurteilbar``, ``_baum_beschaedigt``)
* V7   Zufallsbytes in der Inode-Tabelle schalten das Urteil nicht ab (sie sahen aus wie "verstreute Bloecke")
* V8   Als verstreut zaehlt ein Inode nur, wenn seine Zeiger im Abbild liegen; echte verstreute Abbilder bleiben wie bisher
* V9   Ein Name ausserhalb von ASCII nimmt nur den doppelten Namen aus, der aus dem Ersetzen folgt - nicht jeden Befund
* V10  Ein Lesefehler des Datentraegers, den MkPFS in "failed to ..." verpackt, ist kein Schaden am Aufbau

exFAT-Abbilder (``ExtfatValidator._inhalt_beanstandet``)
* X7   Ein Unterordner aus Zufallsbytes oder 0xFF ist ein Schaden (der Leser ueberging die Eintraege, Urteil OK)
* X8   Ein genullter Unterordner sieht aus wie ein leerer - ihn verraten die belegten Cluster ohne Datei: ein Hinweis
* X9   Die Pruefsumme jedes Dateieintrags wird geprueft; ein Dateieintrag ohne Folgeeintraege ist ein Schaden
* X10  Die neuen Saetze gibt es in allen fuenf Sprachen
* X11  Dasselbe gilt fuer ein exFAT-Abbild im Container
"""
from __future__ import annotations

import re
import struct
import sys
import unittest
from pathlib import Path
from unittest import mock

PROJEKT = Path(__file__).resolve().parent.parent
for _pfad in (str(Path(__file__).resolve().parent), str(PROJEKT)):
    if _pfad not in sys.path:
        sys.path.insert(0, _pfad)

import test_gesamtpruefung_2212_validatoren as t1                                # noqa: E402  (Abbilder und Helfer)
from ps5_validator.modules import extfat_validator as xv                         # noqa: E402
from ps5_validator.utils import exfat_bearbeiten                                 # noqa: E402
from ps5_validator.utils import i18n                                             # noqa: E402

tearDownModule = t1.tearDownModule


# ───────────────────────────────────────────────────────────────── PFS

class PfsUrteilBleibtAnTests(t1._Abbilder, unittest.TestCase):
    """Runde 2 zu A4-3: Der Schaden selbst schaltete das Urteil ab - ein unlesbares Abbild galt als "BESTANDEN: WARNING"."""

    def ebenen(self) -> "tuple[tuple[str, Path, int], ...]":
        """Die aeussere Ebene (flaches ``.ffpfs``) und die innere Ebene eines unkomprimierten Containers: Name, Abbild, Anfang."""
        aussen = t1._PfsBild(self.container)
        (nummer,) = aussen.dateien.values()
        return ("aussen", self.flach, 0), ("innen", self.container, aussen.block(nummer))

    def zeiger(self, bild: Path, basis: int, datei: str, feld: int, wert: int) -> None:
        """Schreibt einen Blockzeiger in den Inode von ``datei``: ``feld`` 1..11 = ``db[feld]``, 12..16 = ``ib[feld - 12]``."""
        lage = t1._PfsBild(bild, basis)
        t1._schreiben(bild, lage.inode(lage.dateien[datei]) + 0x64 + 4 * feld, struct.pack("<i", wert))

    def test_v7_zufallsbytes_in_der_inodetabelle(self) -> None:
        urteile = {}
        for ebene, quelle, basis in self.ebenen():
            self.assertEqual("OK", t1._urteil(quelle).status)
            # Die Inode-Tabelle beginnt im zweiten Block; 0xA8 Bytes je Inode.
            for schaden, ab in (("ganzer Block", 0), ("ab Byte 200", 200), ("ab dem vierten Inode", 3 * 0xA8)):
                bild = self.kopie(quelle)
                t1._schreiben(bild, basis + t1.BLOCK + ab, t1._daten(t1.BLOCK - ab, 9))
                urteile[ebene, schaden] = t1._urteil(bild).status
        # Bis zur Korrektur: aussen FAILED ("Pflichtdateien fehlen"), innen zweimal OK - irgendein Zufallszeiger ungleich -1
        # galt als "verstreut gespeichert", und damit zaehlte kein Befund mehr.
        self.assertEqual({}, {fall: urteil for fall, urteil in urteile.items() if urteil != "CORRUPTED"})

    def test_v8_verstreut_nur_mit_zeigern_im_abbild(self) -> None:
        for ebene, quelle, basis in self.ebenen():
            with self.subTest(ebene=ebene):
                bloecke = t1._PfsBild(quelle, basis).kopf.ndblock
                erster = t1._PfsBild(quelle, basis).inodes[t1._PfsBild(quelle, basis).dateien["gross.bin"]].db[0]
                # Wirklich verstreut gespeichert (alle Zeiger im Abbild): MkPFS liest so etwas anders, als es gemeint ist -
                # es bleibt beim Hinweis, auch wenn es ein Verzeichnis beanstandet. So war es, so bleibt es.
                for name, feld, wert in (("zweiter direkter Zeiger", 1, erster + 1), ("unbenutzte Zeiger 0 statt -1", 5, 0),
                                         ("indirekter Zeiger", 12, bloecke - 1)):
                    bild = self.kopie(quelle)
                    self.zeiger(bild, basis, "gross.bin", feld, wert)
                    self.assertEqual("OK", t1._urteil(bild).status, name)
                    t1._pfs_schaden(bild, "unterordner_genullt", basis)
                    self.assertEqual("WARNING", t1._urteil(bild).status, name)
                # Ein Zeiger, der nicht im Abbild liegt, macht daraus keine fremde Bauweise: das genullte Verzeichnis zaehlt.
                for name, feld, wert in (("direkter Zeiger hinter dem Ende", 1, 0x7FFFFFF0), ("direkter Zeiger negativ", 1, -7),
                                         ("indirekter Zeiger hinter dem Ende", 12, 0x12345678)):
                    bild = self.kopie(quelle)
                    self.zeiger(bild, basis, "zwei.bin", feld, wert)
                    t1._pfs_schaden(bild, "unterordner_genullt", basis)
                    ergebnis = t1._urteil(bild)
                    self.assertEqual("CORRUPTED", ergebnis.status, (name, ergebnis.errors))
                    self.assertTrue(any("directory 'a' must contain exactly one '.' entry" in zeile for zeile in ergebnis.errors))

    def test_v9_name_ausserhalb_von_ascii_nimmt_nur_seine_folge_aus(self) -> None:
        for ebene, quelle, basis in self.ebenen():
            with self.subTest(ebene=ebene):
                # Ein solcher Name allein bleibt ein Hinweis - auch wenn zwei Namen nach dem Ersetzen zusammenfallen.
                bild = self.kopie(quelle)
                lage = t1._PfsBild(bild, basis)
                stellen = [lage.eintrag(lage.ordner["viele"], name) for name in ("datei_010.dat", "datei_020.dat")]
                for stelle, byte in zip(stellen, (0xE4, 0xF6)):
                    t1._schreiben(bild, stelle + 16 + 7, bytes([byte]))              # beide heissen danach "datei_0\ufffd0.dat"
                ergebnis = t1._urteil(bild)
                self.assertTrue(any("has duplicate entry 'datei_0\ufffd0.dat'" in zeile for zeile in ergebnis.errors), ergebnis.errors)
                self.assertEqual("WARNING", ergebnis.status, ergebnis.errors)
                # ... aber er nimmt keinen anderen Befund desselben Abbilds mehr aus: dazu ein genullter Unterordner.
                ordner_a = lage.ordner["a"]
                t1._schreiben(bild, lage.block(ordner_a), bytes(lage.inodes[ordner_a].size))
                ergebnis = t1._urteil(bild)
                self.assertTrue(any("directory 'a' must contain exactly one '.' entry" in zeile for zeile in ergebnis.errors), ergebnis.errors)
                self.assertEqual("CORRUPTED", ergebnis.status, ergebnis.errors)
                # Zufallsbytes in einem Verzeichnis ergeben beides zugleich: "non-ascii" und einen unlesbaren Eintrag.
                bild = self.kopie(quelle)
                lage = t1._PfsBild(bild, basis)
                viele = lage.ordner["viele"]
                t1._schreiben(bild, lage.block(viele) + 200, t1._daten(lage.inodes[viele].size - 200, 9))
                ergebnis = t1._urteil(bild)
                self.assertTrue(any("non-ascii dirent name" in zeile for zeile in ergebnis.errors), ergebnis.errors)
                self.assertTrue(any(": invalid dirent size " in zeile for zeile in ergebnis.errors), ergebnis.errors)
                self.assertEqual("CORRUPTED", ergebnis.status, ergebnis.errors)

    def test_v10_lesefehler_des_datentraegers_ist_kein_schaden(self) -> None:
        from mkpfs import pfs as mk

        def urteil_mit(schritt: str, fehler: Exception):
            echt, aufrufe = getattr(mk, schritt), [0]

            def einmal(*args, **kwargs):
                aufrufe[0] += 1
                if aufrufe[0] == 1:
                    raise fehler
                return echt(*args, **kwargs)

            with mock.patch.object(mk, schritt, einmal):
                return t1._urteil(self.flach)

        self.assertEqual("OK", t1._urteil(self.flach).status)
        for schritt in ("parse_image_inodes", "parse_superroot_and_indexes", "build_tree_from_uroot"):
            with self.subTest(schritt=schritt):
                # MkPFS meldet "failed to ...: [Errno 5] ..." (unter Windows auch "[WinError 59] ...") - der Baum ist dann
                # nicht gelesen, das Urteil wie vor der Korrektur ("Pflichtdateien fehlen"), aber nicht "beschaedigt".
                for fehler in (OSError(5, "Eingabe-/Ausgabefehler"), OSError(22, "Unerwarteter Netzwerkfehler", None, 59)):
                    ergebnis = urteil_mit(schritt, fehler)
                    self.assertTrue(any("failed to " in zeile and str(fehler) in zeile for zeile in ergebnis.errors), ergebnis.errors)
                    self.assertEqual("FAILED", ergebnis.status, ergebnis.errors)
                # Derselbe Schritt scheitert am Inhalt des Abbilds: das bleibt ein Schaden.
                ergebnis = urteil_mit(schritt, ValueError("truncated read at offset 65536 (wanted 168, got 0)"))
                self.assertEqual("CORRUPTED", ergebnis.status, ergebnis.errors)


# ───────────────────────────────────────────────────────────────── exFAT

class ExfatVerzeichnisTests(t1._Abbilder, unittest.TestCase):
    """Runde 2 zu A4-4: Ein zerstoerter Unterordner ergab weiter OK - der Leser uebergeht, was er nicht kennt."""

    def ordner(self, pfad: str) -> int:
        """Dateiposition des (einzigen) Clusters des Ordners ``pfad`` im heilen Abbild."""
        from mkpfs.exfat import ExfatReader
        with open(self.exfat, "rb") as fh:
            knoten = ExfatReader(fh).root_entries()
        for teil in pfad.split("/"):
            eintrag = next(k for k in knoten if k.name == teil)
            knoten = eintrag.children
        lage = t1._exfat_lage(self.exfat)
        return lage["heap"] + (eintrag.first_cluster - 2) * lage["cluster"]

    def erste_datei(self, pfad: str) -> "tuple[int, int, int]":
        """Erste Datei im Ordner ``pfad``: Position von Dateieintrag, Stream-Erweiterung und erstem Namenseintrag."""
        anfang = self.ordner(pfad)
        with open(self.exfat, "rb") as fh:
            fh.seek(anfang)
            roh = fh.read(4096)
        for versatz in range(0, len(roh), 32):
            if roh[versatz] == 0x85 and not struct.unpack_from("<H", roh, versatz + 4)[0] & 0x10:
                return anfang + versatz, anfang + versatz + 32, anfang + versatz + 64
        raise KeyError(pfad)

    def test_x7_unterordner_aus_zufall_oder_0xff_ist_ein_schaden(self) -> None:
        heil = t1._urteil(self.exfat, "extfat")
        self.assertEqual(("OK", [], 36), (heil.status, heil.errors, heil.summary["image_files"]))
        anfang = "Das Inhaltsverzeichnis des Abbilds ist beschädigt: Im Ordner '%s' st"
        urteile = {}
        for pfad, name, ab, daten in (("viele", "0xFF", 0, b"\xff" * 4096), ("viele", "Zufall", 0, t1._daten(4096, 3)),
                                      ("viele", "Zufall ab Byte 512", 512, t1._daten(4096 - 512, 3)),
                                      ("a/b", "0xFF", 0, b"\xff" * 4096), ("a/b/c", "Zufall", 0, t1._daten(4096, 4))):
            bild = self.kopie(self.exfat)
            t1._schreiben(bild, self.ordner(pfad) + ab, daten)
            ergebnis = t1._urteil(bild, "extfat")
            urteile[pfad, name] = (ergebnis.status, [zeile[:len(anfang % pfad)] for zeile in ergebnis.errors])
        # Bis zur Korrektur fuenfmal ("OK", []): Der Leser fand nur weniger Dateien.
        self.assertEqual({(pfad, name): ("CORRUPTED", [anfang % pfad]) for pfad, name in urteile}, urteile)
        # Der Wortlaut bei 0xFF: eine Eintragsart, die es nicht gibt.
        bild = self.kopie(self.exfat)
        t1._schreiben(bild, self.ordner("viele"), b"\xff" * 4096)
        self.assertEqual(["Das Inhaltsverzeichnis des Abbilds ist beschädigt: Im Ordner 'viele' steht ein ungültiger Eintrag "
                          "(Art 0xFF) – die Dateien darin lassen sich nicht lesen."], t1._urteil(bild, "extfat").errors)

    def test_x11_dasselbe_im_container(self) -> None:
        """Ein exFAT-Abbild in einem ``.ffpfsc``: Bis zum 22.12.2026 fehlten die Dateien eines zerstoerten Ordners still."""
        from test_validator_nesting import _mkpfs
        urteile = {}
        for name, daten in (("heil", b""), ("0xFF", b"\xff" * 4096), ("Zufall", t1._daten(4096, 3)), ("Nullen", b"\0" * 4096)):
            bild = self.kopie(self.exfat)
            if daten:
                t1._schreiben(bild, self.ordner("viele"), daten)
            huelle = bild.with_suffix(".ffpfsc")
            _mkpfs("pack", "file", "--compress", "--no-verify-structure", "--no-adjust-output-file-extension", "--version", "PS5",
                   "--inode-bits", "32", "--block-size", "65536", str(bild), str(huelle))
            ergebnis = t1._urteil(huelle)
            self.assertEqual("exfat", ergebnis.summary.get("inner_kind"))
            urteile[name] = (ergebnis.status, [zeile[:40] for zeile in ergebnis.errors])
        schaden = "Das Inhaltsverzeichnis des Abbilds ist beschädigt: Im Ordner 'viele' st"[:40]
        self.assertEqual({"heil": ("OK", []), "0xFF": ("CORRUPTED", [schaden]), "Zufall": ("CORRUPTED", [schaden]),
                          "Nullen": ("WARNING", ["Im Abbild sind "])},
                         {name: (status, [z[:15] if name == "Nullen" else z for z in zeilen]) for name, (status, zeilen) in urteile.items()})

    def test_x8_genullter_unterordner_ist_ein_hinweis(self) -> None:
        self.assertEqual("OK", t1._urteil(self.exfat, "extfat").status)
        # Heile Seite zuerst: Ordner, die der Editor sauber leert, loescht oder leer anlegt, geben keinen Hinweis.
        sauber = self.kopie(self.exfat)
        with exfat_bearbeiten.ExfatAbbild(str(sauber)) as abbild:
            for nummer in range(30):
                abbild.loeschen("viele/datei_%03d.dat" % nummer)
            abbild.loeschen("a")
            abbild.ordner_anlegen("leerer_ordner")
            abbild.speichern()
        ergebnis = t1._urteil(sauber, "extfat")
        self.assertEqual(("OK", [], 5), (ergebnis.status, ergebnis.errors, ergebnis.summary["image_files"]))

        # Ein genullter Ordner sieht genauso aus wie ein leerer. Seine 30 Dateien (je ein Cluster) stehen aber weiter in der
        # Belegungstabelle - bis zur Korrektur war das Urteil OK, die Dateien fehlten einfach.
        bild = self.kopie(self.exfat)
        t1._schreiben(bild, self.ordner("viele"), bytes(4096))
        gelesen = [0]

        class _Zaehlend:
            def __init__(self, fh) -> None:
                self._fh = fh

            def read(self, n: int = -1) -> bytes:
                daten = self._fh.read(n)
                gelesen[0] += len(daten)
                return daten

            def __getattr__(self, name: str):
                return getattr(self._fh, name)

            def __enter__(self):
                return self

            def __exit__(self, *_):
                self._fh.close()

        ergebnis = xv.ValidationResult(mode="extfat")
        with mock.patch.object(xv, "open", lambda *a, **k: _Zaehlend(open(*a, **k)), create=True):
            self.assertFalse(xv.ExtfatValidator()._inhalt_beanstandet(bild, ergebnis))
        self.assertEqual("WARNING", ergebnis.status, ergebnis.errors)
        self.assertEqual(["Im Abbild sind 120.0 KB belegt (30 Cluster), die zu keiner Datei im Inhaltsverzeichnis gehören – "
                          "möglicherweise fehlen Dateien, oder ein Ordner ist beschädigt."], ergebnis.errors)
        self.assertEqual(6, ergebnis.summary["image_files"])
        # Auch mit der Belegungstabelle bleibt der Durchgang bei den Verzeichnissen (0,7 MiB Nutzdaten im Abbild).
        self.assertLess(gelesen[0], 64 * 1024, "der Durchgang las %d Bytes" % gelesen[0])
        # Ein Hinweis, kein Urteil: Die Datei wird danach wie sonst ganz gelesen.
        ganz = t1._urteil(bild, "extfat")
        self.assertEqual("WARNING", ganz.status, ganz.errors)
        self.assertTrue(ganz.hashes)

    def test_x9_pruefsumme_der_dateieintraege(self) -> None:
        self.assertEqual("OK", t1._urteil(self.exfat, "extfat").status)
        datei, stream, name = self.erste_datei("viele")
        satz = "Das Inhaltsverzeichnis des Abbilds ist beschädigt: Im Ordner 'viele' stimmt die Prüfsumme eines Dateieintrags"
        urteile = {}
        for schaden, stelle, daten in (("Groesse", stream + 0x18, None), ("erster Cluster", stream + 0x14, None),
                                       ("Zeitstempel", datei + 0x08, None), ("Steuerzeichen im Namen", name + 2 + 2, b"\x01\x00")):
            bild = self.kopie(self.exfat)
            if daten is None:
                t1._kippen(bild, stelle)
            else:
                t1._schreiben(bild, stelle, daten)
            ergebnis = t1._urteil(bild, "extfat")
            urteile[schaden] = (ergebnis.status, [zeile[:len(satz)] for zeile in ergebnis.errors])
        # Bis zur Korrektur: dreimal ("OK", []) und beim Namen ein Hinweis.
        self.assertEqual({schaden: ("CORRUPTED", [satz]) for schaden in urteile}, urteile)

        # Ein Dateieintrag ohne seine Folgeeintraege: Der Leser uebergeht ihn still, die Datei fehlt dann einfach.
        bild = self.kopie(self.exfat)
        t1._schreiben(bild, datei + 1, b"\0")
        ergebnis = t1._urteil(bild, "extfat")
        self.assertEqual("CORRUPTED", ergebnis.status, ergebnis.errors)
        self.assertEqual(["Das Inhaltsverzeichnis des Abbilds ist beschädigt: Im Ordner 'viele' steht ein ungültiger Eintrag "
                          "(Art 0x85) – die Dateien darin lassen sich nicht lesen."], ergebnis.errors)

        # Gegenstueck: Derselbe Name, vom Schreiber so angelegt (die Pruefsumme stimmt), bleibt ein Hinweis wie bisher.
        bild = self.kopie(self.exfat)
        t1._schreiben(bild, name + 2 + 2, b"\x01\x00")
        t1._exfat_satzsumme(bild, datei)
        ergebnis = t1._urteil(bild, "extfat")
        self.assertEqual("WARNING", ergebnis.status, ergebnis.errors)
        self.assertIn("invalid entry name", ergebnis.errors[0])

    def test_x10_saetze_in_fuenf_sprachen(self) -> None:
        platzhalter = re.compile(r"\{[a-z_]+\}")
        for kennung in ("exfat_inhalt_eintrag", "exfat_inhalt_pruefsumme", "exfat_inhalt_verwaist"):
            with self.subTest(kennung=kennung):
                vorgabe = xv.ExtfatValidator.MELDUNGEN[kennung]
                eintrag = i18n.STRINGS["validator." + kennung]
                self.assertEqual(set(i18n.SUPPORTED_LANGUAGES), set(eintrag))
                self.assertEqual(vorgabe, eintrag["de"])
                for sprache, text in eintrag.items():
                    self.assertEqual(sorted(platzhalter.findall(vorgabe)), sorted(platzhalter.findall(text)), sprache)
                    self.assertTrue(text.strip())
                self.assertEqual(5, len(set(eintrag.values())), "jede Sprache hat ihren eigenen Satz")


if __name__ == "__main__":
    unittest.main()
