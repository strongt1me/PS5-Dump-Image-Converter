# -*- coding: utf-8 -*-
"""Linux: Handbuch, FAQ und Anleitungen muessen auch ein Snap-Browser oeffnen koennen (U4-B5).

**Was schiefging (17.09.2026 gefunden, entschieden 14.12.2026).** Die Linux-Fassung ist onefile und entpackt sich
nach ``/tmp/_MEI…``; dort liegen Handbuch, FAQ und Anleitungen, und ``anleitung.schreiben`` legt seine Seiten in den
Temp-Ordner. Ein Snap-Browser (Firefox unter Ubuntu) hat ein eigenes ``/tmp`` und sieht ausserhalb des
Heimatverzeichnisses nichts; ``xdg-open`` meldete trotzdem Erfolg. Nutzerentscheid: Kopie in einen sichtbaren Ordner
im Heimatverzeichnis (``plattform.HILFE_ORDNER``), statt eines lokalen Webservers.

Alle Hilfeseiten laufen ueber ``_oeffnen_oder_melden`` -> ``plattform.oeffnen_versuchen``; dort sitzt die Kopie.
"""
from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

PROJEKT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJEKT))

import pruefumgebung                                        # noqa: E402
pruefumgebung.umlenken("hilfe_linux_snap")

from ps5_validator.utils import plattform                   # noqa: E402


class _MitHeim(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        wurzel = Path(self._tmp.name)
        self.heim = wurzel / "heim"
        self.heim.mkdir()
        self.draussen = wurzel / "tmp" / "_MEI12345"      # wie der Entpackordner der onefile-Fassung
        self.draussen.mkdir(parents=True)
        self.hilfe = self.heim.joinpath(*plattform.HILFE_ORDNER)

    def _seite(self, ordner: Path, name: str = "BENUTZERHANDBUCH.html", text: str = "<html>Hilfe</html>") -> Path:
        ordner.mkdir(parents=True, exist_ok=True)
        datei = ordner / name
        datei.write_text(text, encoding="utf-8")
        return datei


class SichtbarTests(_MitHeim):
    def test_im_heim_ohne_punktordner_ist_sichtbar(self) -> None:
        self.assertTrue(plattform.im_sichtbaren_heim(str(self._seite(self.heim / "Dokumente")), str(self.heim)))

    def test_punktordner_im_heim_ist_unsichtbar(self) -> None:
        self.assertFalse(plattform.im_sichtbaren_heim(str(self._seite(self.heim / ".cache" / "x")), str(self.heim)))

    def test_ausserhalb_des_heims_ist_unsichtbar(self) -> None:
        self.assertFalse(plattform.im_sichtbaren_heim(str(self._seite(self.draussen)), str(self.heim)))

    def test_das_heim_selbst_ist_keine_datei_darin(self) -> None:
        self.assertFalse(plattform.im_sichtbaren_heim(str(self.heim), str(self.heim)))


class BereitstellenTests(_MitHeim):
    def test_aus_tmp_kommt_eine_kopie_ins_sichtbare_heim(self) -> None:
        quelle = self._seite(self.draussen)
        kopie = plattform.fuer_browser_bereitstellen(str(quelle), str(self.heim), linux=True)
        self.assertEqual(str(self.hilfe / quelle.name), kopie)
        self.assertEqual(quelle.read_bytes(), Path(kopie).read_bytes())
        self.assertTrue(plattform.im_sichtbaren_heim(kopie, str(self.heim)))

    def test_eine_zweite_kopie_ersetzt_die_alte(self) -> None:
        """Nach einem Update muss die neue Fassung zu sehen sein, nicht die beim ersten Oeffnen kopierte."""
        quelle = self._seite(self.draussen, text="alt")
        plattform.fuer_browser_bereitstellen(str(quelle), str(self.heim), linux=True)
        quelle.write_text("neu", encoding="utf-8")
        kopie = plattform.fuer_browser_bereitstellen(str(quelle), str(self.heim), linux=True)
        self.assertEqual("neu", Path(kopie).read_text(encoding="utf-8"))

    def test_aus_punktordner_im_heim_ebenfalls(self) -> None:
        quelle = self._seite(self.heim / ".local" / "share", "Anleitung_de.html")
        kopie = plattform.fuer_browser_bereitstellen(str(quelle), str(self.heim), linux=True)
        self.assertEqual(str(self.hilfe / "Anleitung_de.html"), kopie)

    def test_schon_sichtbar_bleibt_wo_es_ist(self) -> None:
        quelle = self._seite(self.heim / "Programme" / "PS5")
        self.assertEqual(str(quelle), plattform.fuer_browser_bereitstellen(str(quelle), str(self.heim), linux=True))
        self.assertFalse(self.hilfe.exists(), "Nichts anlegen, wenn nichts zu kopieren ist.")

    def test_nicht_unter_linux_unveraendert(self) -> None:
        quelle = self._seite(self.draussen)
        self.assertEqual(str(quelle), plattform.fuer_browser_bereitstellen(str(quelle), str(self.heim), linux=False))
        self.assertFalse(self.hilfe.exists())

    def test_nur_seiten_fuer_den_browser(self) -> None:
        protokoll = self._seite(self.draussen, "ps5converter.log", "x")
        for pfad in (str(protokoll), str(self.draussen), "https://example.invalid/a.html", ""):
            with self.subTest(pfad=pfad):
                self.assertEqual(pfad, plattform.fuer_browser_bereitstellen(pfad, str(self.heim), linux=True))
        self.assertFalse(self.hilfe.exists())

    def test_pdf_auch(self) -> None:
        quelle = self._seite(self.draussen, "BENUTZERHANDBUCH.pdf", "%PDF")
        self.assertEqual(str(self.hilfe / "BENUTZERHANDBUCH.pdf"),
                         plattform.fuer_browser_bereitstellen(str(quelle), str(self.heim), linux=True))

    def test_relative_verweise_ziehen_mit_aber_nichts_von_ausserhalb(self) -> None:
        (self.draussen / "bilder").mkdir()
        (self.draussen / "bilder" / "a.png").write_bytes(b"PNG")
        (self.draussen / "CHANGELOG.md").write_text("log", encoding="utf-8")
        (self.draussen.parent / "geheim.txt").write_text("nein", encoding="utf-8")
        quelle = self._seite(self.draussen, text=(
            '<img src="bilder/a.png"><a href="CHANGELOG.md">c</a><a href="../geheim.txt">g</a>'
            '<a href="https://example.invalid/x">w</a><a href="#kap1">k</a><img src="fehlt.png">'))
        plattform.fuer_browser_bereitstellen(str(quelle), str(self.heim), linux=True)
        self.assertEqual(b"PNG", (self.hilfe / "bilder" / "a.png").read_bytes())
        self.assertEqual("log", (self.hilfe / "CHANGELOG.md").read_text(encoding="utf-8"))
        self.assertFalse((self.hilfe.parent / "geheim.txt").exists())
        self.assertFalse((self.hilfe / "geheim.txt").exists())
        self.assertFalse((self.hilfe / "fehlt.png").exists())

    def test_verweise_mit_anker_oder_abfrage_ziehen_auch_mit(self) -> None:
        """Pruefung 15.12.2026: ``FAQ_EN.html#frage`` und ``bild.png?v=2`` blieben liegen - der Ausdruck nahm nur Verweise ohne Anker."""
        (self.draussen / "FAQ_EN.html").write_text("faq", encoding="utf-8")
        (self.draussen / "bild.png").write_bytes(b"PNG")
        quelle = self._seite(self.draussen, text='<a href="FAQ_EN.html#frage">f</a><img src="bild.png?v=2"><a href="#oben">o</a>')
        plattform.fuer_browser_bereitstellen(str(quelle), str(self.heim), linux=True)
        self.assertEqual("faq", (self.hilfe / "FAQ_EN.html").read_text(encoding="utf-8"))
        self.assertEqual(b"PNG", (self.hilfe / "bild.png").read_bytes())

    def test_nur_seiten_des_programms_werden_bereitgestellt(self) -> None:
        """Pruefung 15.12.2026: Eine fremde Seite (Bericht auf einem USB-Stick) kam ungefragt mit nach ``~/PS5ImageConverterPro/Hilfe``.
        Bereitgestellt wird nur, was im Temp-Ordner, im Entpackordner der Fassung (``sys._MEIPASS``) oder im Programmordner liegt."""
        quelle = self._seite(self.draussen)
        anderes_tmp = str(self.heim / "anderes_tmp")
        with mock.patch.object(plattform.tempfile, "gettempdir", return_value=anderes_tmp):
            self.assertEqual(str(quelle), plattform.fuer_browser_bereitstellen(str(quelle), str(self.heim), linux=True))
            self.assertFalse(self.hilfe.exists(), "nichts kopiert")
            with mock.patch.object(plattform.sys, "_MEIPASS", str(self.draussen), create=True):
                self.assertEqual(str(self.hilfe / quelle.name),
                                 plattform.fuer_browser_bereitstellen(str(quelle), str(self.heim), linux=True))
        projekt = Path(plattform.__file__).resolve().parents[2]
        self.assertTrue(plattform._programm_eigen(str(projekt / "BENUTZERHANDBUCH.html")), "das Handbuch im Programmordner")
        self.assertFalse(plattform._programm_eigen(str(projekt.parent / "fremd.html")), "daneben nicht")

    def test_der_arbeitsordner_ist_kein_programmordner(self) -> None:
        """Schlusspruefung 15.12.2026: Beim Start ueber PATH ist ``sys.argv[0]`` ein blosser Name - der Arbeitsordner galt dann als
        Programmordner, und eine fremde Seite darin kam mit nach ``~/PS5ImageConverterPro/Hilfe``. Gebaut zaehlt der Ordner von
        ``sys.executable``; eine Dateisystem- oder Laufwerkswurzel nie."""
        quelle = self._seite(self.draussen)
        anderes_tmp = str(self.heim / "anderes_tmp")
        vorher = os.getcwd()
        with mock.patch.object(plattform.tempfile, "gettempdir", return_value=anderes_tmp), \
                mock.patch.object(plattform.sys, "argv", ["ps5conv"]):
            os.chdir(self.draussen)
            try:
                self.assertFalse(plattform._programm_eigen(str(quelle)), "der Arbeitsordner")
            finally:
                os.chdir(vorher)
            with mock.patch.object(plattform.sys, "frozen", True, create=True), \
                    mock.patch.object(plattform.sys, "executable", str(self.draussen / "ps5conv")):
                self.assertTrue(plattform._programm_eigen(str(quelle)), "neben der gebauten Fassung")
            with mock.patch.object(plattform.sys, "frozen", True, create=True), \
                    mock.patch.object(plattform.sys, "executable", os.path.join(os.path.abspath(os.sep), "ps5conv")):
                self.assertFalse(plattform._programm_eigen(str(quelle)), "nie die Wurzel")

    def test_verschluesselte_und_verknuepfte_wege_hinaus_zaehlen_auch(self) -> None:
        """Vor-Release-Pruefung 14.12.2026: ``%2e%2e/`` ist fuer den Browser ``../``, und ein symbolischer Verweis im Ordner kann
        hinaus zeigen. Gegenprobe: ``%20`` im Namen wird entschluesselt und die Datei gefunden."""
        (self.draussen.parent / "geheim.txt").write_text("nein", encoding="utf-8")
        (self.draussen / "mit leer.png").write_bytes(b"PNG")
        verknuepft = self.draussen / "link.txt"
        try:
            os.symlink(self.draussen.parent / "geheim.txt", verknuepft)
            link_da = True
        except (OSError, NotImplementedError):
            link_da = False                     # Windows ohne Entwicklermodus: dann nur der verschluesselte Weg
        quelle = self._seite(self.draussen, text=(
            '<a href="%2e%2e/geheim.txt">g</a><a href="%2E%2E%2Fgeheim.txt">h</a><a href="link.txt">l</a>'
            '<img src="mit%20leer.png">'))
        plattform.fuer_browser_bereitstellen(str(quelle), str(self.heim), linux=True)
        self.assertFalse((self.hilfe.parent / "geheim.txt").exists())
        self.assertFalse((self.hilfe / "geheim.txt").exists())
        if link_da:
            self.assertFalse((self.hilfe / "link.txt").exists(), "der Verweis zeigt aus dem Ordner hinaus")
        self.assertEqual(b"PNG", (self.hilfe / "mit leer.png").read_bytes())

    def test_scheitert_das_kopieren_gilt_das_original(self) -> None:
        quelle = self._seite(self.draussen)
        with mock.patch.object(plattform.shutil, "copyfile", side_effect=OSError("schreibgeschuetzt")):
            self.assertEqual(str(quelle), plattform.fuer_browser_bereitstellen(str(quelle), str(self.heim), linux=True))


class OeffnenTests(_MitHeim):
    """Der Weg, den jeder Hilfe-Knopf nimmt: ``oeffnen_versuchen`` gibt ``xdg-open`` die Kopie, nicht /tmp."""

    def _unter_linux_oeffnen(self, pfad: str):
        lauf = mock.Mock()
        lauf.wait.return_value = 0
        with mock.patch.object(plattform, "IST_WINDOWS", False), \
             mock.patch.object(plattform, "IST_MACOS", False), \
             mock.patch.object(plattform, "IST_LINUX", True), \
             mock.patch.dict(os.environ, {"HOME": str(self.heim), "USERPROFILE": str(self.heim)}), \
             mock.patch.object(plattform.shutil, "which", return_value="/usr/bin/xdg-open"), \
             mock.patch.object(plattform.subprocess, "Popen", return_value=lauf) as popen:
            ok, grund = plattform.oeffnen_versuchen(pfad)
        self.assertTrue(ok, grund)
        return popen.call_args.args[0]

    def test_xdg_open_bekommt_die_kopie(self) -> None:
        quelle = self._seite(self.draussen, "FAQ.html")
        befehl = self._unter_linux_oeffnen(str(quelle))
        self.assertEqual(["xdg-open", str(self.hilfe / "FAQ.html")], befehl)

    def test_ein_ordner_geht_unveraendert_an_xdg_open(self) -> None:
        befehl = self._unter_linux_oeffnen(str(self.draussen))
        self.assertEqual(["xdg-open", str(self.draussen)], befehl)
        self.assertFalse(self.hilfe.exists())


if __name__ == "__main__":
    unittest.main()
