# -*- coding: utf-8 -*-
"""Gesamtpruefung 03.12.2026 (gp4), PF-1 bis PF-4: "exFAT-Inhalt bearbeiten" (WEITERE TOOLS -> PKG-Extras).

* PF-1: In der gebauten Fassung ist ``sys.executable`` die Programmdatei - ``[sys.executable, "-m", "mkpfs", ...]`` startete dort
  das ganze Programm noch einmal und meldete danach Erfolg. Die gebaute Fassung ruft sich jetzt mit ``--mkpfs-exfat`` selbst auf.
* PF-2: ``pack exfat --overwrite`` oeffnet das Ziel vor der Pruefung des Baums - ein Fehler liess von einem vorhandenen Abbild
  0 Byte uebrig (gemessen 720 896 -> 0). Gebaut wird jetzt neben dem Ziel; erst das fertige Abbild ersetzt es.
* PF-3: Der Kindprozess stand unter Windows auf cp1252 - ein Ordner mit ``Ōkami`` oder Japanisch brach den Bau ab.
* PF-4: Feste Zeitgrenzen (300/600 s) und kein Abbruch; die Grenze waechst jetzt mit der Groesse, der Lauf laesst sich beenden.
"""
from __future__ import annotations

import os
import shutil
import stat
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

PROJEKT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJEKT))
sys.path.insert(0, str(PROJEKT / "tests"))

import pruefumgebung                                        # noqa: E402,F401
from ps5_validator.utils import exfat_werkzeuge as ew       # noqa: E402

WURZELN = [str(PROJEKT)]
HAUPTDATEI = PROJEKT / "PS5ImageConverter_Pro_FINAL_revised.py"


class _Temp(unittest.TestCase):
    def setUp(self) -> None:
        self.wurzel = tempfile.mkdtemp(prefix="gp4_exfat_")
        self.addCleanup(self._weg)

    def _weg(self) -> None:
        for ordner, _o, dateien in os.walk(self.wurzel):
            for name in dateien:
                try:
                    os.chmod(os.path.join(ordner, name), stat.S_IWRITE | stat.S_IREAD)
                except OSError:
                    pass
        shutil.rmtree(self.wurzel, ignore_errors=True)

    def spiel(self, name: str = "spiel", dateien=("eboot.bin", "sce_sys/param.json")) -> str:
        ordner = os.path.join(self.wurzel, name)
        for rel in dateien:
            voll = os.path.join(ordner, *rel.split("/"))
            os.makedirs(os.path.dirname(voll), exist_ok=True)
            Path(voll).write_bytes(b"x" * 3000)
        return ordner


class BefehlTests(unittest.TestCase):
    def test_im_quelltext_ruft_er_mkpfs_als_modul_auf(self) -> None:
        with mock.patch.object(sys, "frozen", False, create=True):
            befehl = ew.befehl("C:/mkpfs", ["unpack", "a", "b"])
        self.assertEqual([sys.executable, "-m", "mkpfs", "unpack", "a", "b"], befehl)

    def test_die_gebaute_fassung_ruft_sich_selbst_auf_und_nie_mit_dash_m(self) -> None:
        """PF-1: ``[sys.executable, "-m", ...]`` startete in der EXE das ganze Programm noch einmal."""
        with mock.patch.object(sys, "frozen", True, create=True):
            befehl = ew.befehl("C:/mkpfs", ["pack", "exfat", "x", "y"])
        self.assertEqual([sys.executable, ew.SELBSTAUFRUF, "C:/mkpfs", "pack", "exfat", "x", "y"], befehl)
        self.assertNotIn("-m", befehl)

    def test_der_selbstaufruf_steht_im_hauptmodul_vor_der_rechtepruefung(self) -> None:
        quelle = HAUPTDATEI.read_text(encoding="utf-8")
        marke = "sys.argv[1] == exfat_werkzeuge.SELBSTAUFRUF"
        self.assertIn(marke, quelle)
        self.assertLess(quelle.index(marke), quelle.index('sys.argv[1] in ("--doktor", "--doctor")'))
        self.assertLess(quelle.index(marke), quelle.index("_request_elevation()", quelle.index(marke)))

    def test_der_selbstaufruf_fuehrt_mkpfs_im_prozess_aus(self) -> None:
        """Der interne Modus ruft ``cli_mkpfs_main`` mit den Argumenten hinter dem MkPFS-Ordner auf."""
        import PS5ImageConverter_Pro_FINAL_revised as app
        ordner = str(PROJEKT / "MkPFS-1.1.0")
        aufgerufen: list = []

        def falsch(argv):
            aufgerufen.append(argv)
            return 0

        with mock.patch.object(sys, "path", [ordner] + list(sys.path)):     # nur fuer diesen Test; der Selbstaufruf haengt ihn selbst ein
            import mkpfs.cli as cli                          # noqa: PLC0415
            with mock.patch.object(cli, "cli_mkpfs_main", falsch):
                code = app._run_mkpfs_exfat_subcommand([ordner, "tree", "x.exfat"])
        self.assertEqual(0, code)
        self.assertEqual([["tree", "x.exfat"]], aufgerufen)

    def test_der_selbstaufruf_ohne_mkpfs_ordner_meldet_einen_fehler(self) -> None:
        import PS5ImageConverter_Pro_FINAL_revised as app
        with mock.patch("sys.stderr"):
            self.assertEqual(2, app._run_mkpfs_exfat_subcommand([]))
            self.assertEqual(2, app._run_mkpfs_exfat_subcommand([str(PROJEKT / "gibt_es_nicht"), "tree"]))


class ZeitgrenzeTests(unittest.TestCase):
    def test_kleine_abbilder_behalten_die_alte_grenze(self) -> None:
        self.assertEqual(300, ew._zeitgrenze(ew.TIMEOUT_ENTPACKEN, 10 << 20))
        self.assertEqual(600, ew._zeitgrenze(ew.TIMEOUT_AUFBAUEN, 0))

    def test_grosse_abbilder_bekommen_mehr_zeit(self) -> None:
        """PF-4: Die festen 300/600 s rissen auf einer USB-Festplatte ab etwa 18 GB ab."""
        self.assertGreater(ew._zeitgrenze(ew.TIMEOUT_ENTPACKEN, 50 << 30), 600)
        self.assertEqual((50 << 30) // ew._MINDEST_TEMPO, ew._zeitgrenze(ew.TIMEOUT_ENTPACKEN, 50 << 30))


class AufbauenTests(_Temp):
    def test_ein_gewoehnlicher_bau_gelingt(self) -> None:
        ziel = os.path.join(self.wurzel, "neu.exfat")
        ok, ausgabe = ew.exfat_aufbauen(WURZELN, self.spiel(), ziel)
        self.assertTrue(ok, ausgabe)
        self.assertGreater(os.path.getsize(ziel), 0)
        self.assertFalse(os.path.exists(ziel + ".ps5conv_neu"), "Die Zwischendatei ist weg.")

    def test_ein_scheiternder_bau_laesst_ein_vorhandenes_abbild_unveraendert(self) -> None:
        """PF-2 (gemessen 720 896 -> 0 Byte): Der Name mit ``Ü`` lehnt MkPFS ab, nachdem es das Ziel geleert hat."""
        ziel = os.path.join(self.wurzel, "bestand.exfat")
        ok, ausgabe = ew.exfat_aufbauen(WURZELN, self.spiel("a"), ziel)
        self.assertTrue(ok, ausgabe)
        vorher = Path(ziel).read_bytes()
        boese = self.spiel("b", ("eboot.bin", "Übersetzung.txt"))
        ok, ausgabe = ew.exfat_aufbauen(WURZELN, boese, ziel)
        self.assertFalse(ok)
        self.assertEqual(vorher, Path(ziel).read_bytes(), "Das bisherige Abbild bleibt, wie es war.")
        self.assertFalse(os.path.exists(ziel + ".ps5conv_neu"))

    def test_auch_ohne_die_vorabpruefung_bleibt_das_ziel_heil(self) -> None:
        """Scheitert MkPFS erst im Lauf (hier: Rueckgabewert 1 und eine halbe Zwischendatei), bleibt das Ziel unberuehrt."""
        ziel = os.path.join(self.wurzel, "bestand.exfat")
        Path(ziel).write_bytes(b"ALT" * 1000)

        def falsch(eltern, argumente, timeout, ausgabe_cb=None, abbruch=None, t=None):
            Path(argumente[-1]).write_bytes(b"halb")          # die Zwischendatei
            return False, "Platte voll"

        with mock.patch.object(ew, "_mkpfs_ausfuehren", falsch):
            ok, ausgabe = ew.exfat_aufbauen(WURZELN, self.spiel(), ziel)
        self.assertFalse(ok)
        self.assertEqual(b"ALT" * 1000, Path(ziel).read_bytes())
        self.assertFalse(os.path.exists(ziel + ".ps5conv_neu"))

    def test_ein_erfolg_ohne_abbild_gilt_nicht_als_erfolg(self) -> None:
        ziel = os.path.join(self.wurzel, "bestand.exfat")
        Path(ziel).write_bytes(b"ALT" * 1000)
        with mock.patch.object(ew, "_mkpfs_ausfuehren", lambda *a, **k: (True, "")):
            ok, ausgabe = ew.exfat_aufbauen(WURZELN, self.spiel(), ziel)
        self.assertFalse(ok)
        self.assertEqual(b"ALT" * 1000, Path(ziel).read_bytes())

    def test_ein_schreibgeschuetztes_ziel_wird_ersetzt(self) -> None:
        ziel = os.path.join(self.wurzel, "bestand.exfat")
        Path(ziel).write_bytes(b"ALT" * 1000)
        os.chmod(ziel, stat.S_IREAD)
        ok, ausgabe = ew.exfat_aufbauen(WURZELN, self.spiel(), ziel)
        self.assertTrue(ok, ausgabe)
        self.assertNotEqual(b"ALT" * 1000, Path(ziel).read_bytes())

    def test_ein_ziel_im_gepackten_ordner_wird_abgewiesen(self) -> None:
        spiel = self.spiel()
        ziel = os.path.join(spiel, "selbst.exfat")
        ok, ausgabe = ew.exfat_aufbauen(WURZELN, spiel, ziel)
        self.assertFalse(ok)
        self.assertFalse(os.path.exists(ziel))
        self.assertTrue(ew.ziel_im_ordner(spiel, ziel))
        self.assertFalse(ew.ziel_im_ordner(spiel, os.path.join(self.wurzel, "ausserhalb.exfat")))

    def test_ein_ordner_als_ziel_wird_abgewiesen(self) -> None:
        ziel = os.path.join(self.wurzel, "ordner_als_ziel")
        os.makedirs(ziel)
        ok, _ausgabe = ew.exfat_aufbauen(WURZELN, self.spiel(), ziel)
        self.assertFalse(ok)
        self.assertTrue(os.path.isdir(ziel))

    def test_die_vorabpruefung_nennt_den_namen(self) -> None:
        befunde = ew.baum_befunde(self.spiel("c", ("eboot.bin", "Übersetzung.txt")))
        self.assertEqual(["nicht_ascii"], [b.art for b in befunde])
        self.assertEqual([], ew.baum_befunde(self.spiel("d")))

    def test_was_mkpfs_selbst_auslaesst_zaehlt_nicht(self) -> None:
        """``._*`` (AppleDouble) schreibt MkPFS nicht ins Abbild - die Vorabpruefung urteilt auch nicht darueber."""
        ordner = self.spiel("e", ("eboot.bin", "._Übersetzung.txt"))
        ignoriert = ew._ignoriert_funktion(ew._mkpfs_ordner(str(PROJEKT)))
        self.assertIsNotNone(ignoriert)
        self.assertEqual([], ew.baum_befunde(ordner, ignoriert))

    def test_ein_ordner_mit_zeichen_ausserhalb_von_cp1252_baut_und_entpackt(self) -> None:
        """PF-3: ``Ōkami`` und Japanisch brachen den Kindprozess mit UnicodeEncodeError ab."""
        for name in ("Ōkami HD", "鬼滅の刃 ★ Ünïcödé 🎮"):
            with self.subTest(name=name):
                quelle = self.spiel(name)
                ziel = os.path.join(self.wurzel, "u_%d.exfat" % len(os.listdir(self.wurzel)))
                ok, ausgabe = ew.exfat_aufbauen(WURZELN, quelle, ziel)
                self.assertTrue(ok, ausgabe)
                raus = os.path.join(self.wurzel, "raus_%d" % len(os.listdir(self.wurzel)))
                ok, ausgabe = ew.exfat_entpacken(WURZELN, ziel, raus)
                self.assertTrue(ok, ausgabe)
                self.assertTrue(os.path.isfile(os.path.join(raus, "eboot.bin")))

    def test_die_ausgabe_kommt_zeilenweise_beim_aufrufer_an(self) -> None:
        zeilen: list[str] = []
        ziel = os.path.join(self.wurzel, "z.exfat")
        ok, ausgabe = ew.exfat_aufbauen(WURZELN, self.spiel(), ziel, ausgabe_cb=zeilen.append)
        self.assertTrue(ok, ausgabe)
        self.assertTrue(zeilen, "MkPFS meldet seinen Stand.")


class LaufUndAbbruchTests(unittest.TestCase):
    SCHLAF = [sys.executable, "-c", "import time; time.sleep(120)"]

    def test_der_abbruch_beendet_den_prozess(self) -> None:
        """PF-4: Der Aufruf ist abbrechbar."""
        beginn = time.monotonic()
        with mock.patch.object(ew, "befehl", lambda *a, **k: self.SCHLAF):
            ok, ausgabe = ew._mkpfs_ausfuehren(str(PROJEKT), ["x"], 600, abbruch=lambda: time.monotonic() - beginn > 0.6)
        self.assertFalse(ok)
        self.assertLess(time.monotonic() - beginn, 30)
        self.assertIn("Abgebrochen", ausgabe)
        self.assertEqual(set(), ew._LAUFENDE)

    def test_die_zeitgrenze_beendet_den_prozess(self) -> None:
        beginn = time.monotonic()
        with mock.patch.object(ew, "befehl", lambda *a, **k: self.SCHLAF):
            ok, ausgabe = ew._mkpfs_ausfuehren(str(PROJEKT), ["x"], 1)
        self.assertFalse(ok)
        self.assertLess(time.monotonic() - beginn, 30)
        self.assertIn("Zeit", ausgabe)
        self.assertEqual(set(), ew._LAUFENDE)

    def test_alle_beenden_beendet_einen_laufenden_prozess(self) -> None:
        """``alle_beenden`` (Programmende, ``_shutdown``) beendet einen laufenden Prozess - kein verwaister MkPFS im Hintergrund."""
        ergebnis: list = []

        def lauf() -> None:
            with mock.patch.object(ew, "befehl", lambda *a, **k: self.SCHLAF):
                ergebnis.append(ew._mkpfs_ausfuehren(str(PROJEKT), ["x"], 600))

        faden = threading.Thread(target=lauf, daemon=True)
        faden.start()
        for _ in range(100):
            if ew._LAUFENDE:
                break
            time.sleep(0.05)
        self.assertTrue(ew._LAUFENDE, "der Prozess laeuft")
        ew.alle_beenden()
        faden.join(timeout=30)
        self.assertFalse(faden.is_alive())
        self.assertFalse(ergebnis[0][0])
        self.assertEqual(set(), ew._LAUFENDE)

    def _faeden_zuruecksetzen(self) -> None:
        with ew._SPERRE:
            ew._FAEDEN.clear()

    def test_alle_beenden_wartet_auf_den_angemeldeten_faden(self) -> None:
        """Pruefrunde 03.12.2026, TK3-1: Endet das Programm, wartet der Abbau, bis der Lauf sein halbes Ergebnis weggeraeumt hat."""
        self.addCleanup(self._faeden_zuruecksetzen)
        aufgeraeumt = threading.Event()

        def lauf() -> None:
            with mock.patch.object(ew, "befehl", lambda *a, **k: self.SCHLAF):
                ew._mkpfs_ausfuehren(str(PROJEKT), ["x"], 600)
            time.sleep(0.6)                                  # das Wegraeumen nach dem Ende des Prozesses
            aufgeraeumt.set()

        faden = threading.Thread(target=lauf, daemon=True)
        ew.faden_anmelden(faden)
        faden.start()
        for _ in range(100):
            if ew._LAUFENDE:
                break
            time.sleep(0.05)
        self.assertTrue(ew._LAUFENDE, "der Prozess laeuft")
        ew.alle_beenden(warten=20.0)
        self.assertTrue(aufgeraeumt.is_set(), "alle_beenden hat bis zum Ende des Aufraeumens gewartet")
        self.assertFalse(faden.is_alive())
        self.assertEqual(set(), ew._LAUFENDE)

    def test_ein_lauf_in_der_vorphase_startet_nach_alle_beenden_keinen_prozess(self) -> None:
        """Pruefrunde 03.12.2026, F-C: Der Faden steckt noch in der Vorphase (Baum pruefen, Ordner messen), kein Prozess ist angemeldet - er
        startete MkPFS erst nach dem Schnappschuss von ``alle_beenden`` und lief beim Programmende verwaist weiter."""
        self.addCleanup(self._faeden_zuruecksetzen)
        gestartet: list = []
        ergebnis: list = []
        in_der_vorphase = threading.Event()

        def lauf() -> None:
            in_der_vorphase.set()
            time.sleep(1.0)                                  # die Vorphase
            with mock.patch.object(ew, "befehl", lambda *a, **k: gestartet.append(1) or self.SCHLAF):
                ergebnis.append(ew._mkpfs_ausfuehren(str(PROJEKT), ["x"], 600))

        faden = threading.Thread(target=lauf, daemon=True)
        ew.faden_anmelden(faden)
        faden.start()
        self.assertTrue(in_der_vorphase.wait(10))
        self.assertEqual(set(), ew._LAUFENDE, "noch kein Prozess - nichts zu beenden")
        ew.alle_beenden(warten=20.0)
        self.assertFalse(faden.is_alive(), "alle_beenden hat auf den Faden gewartet")
        self.assertEqual([], gestartet, "es wurde gar kein Prozess mehr gestartet")
        self.assertEqual((False, "Abgebrochen."), ergebnis[0])
        self.assertEqual(set(), ew._LAUFENDE)

    def test_ein_lauf_in_einem_neuen_faden_ist_von_einem_frueheren_alle_beenden_unberuehrt(self) -> None:
        """Das Beenden gilt je Faden: Ein spaeterer Lauf (und jeder andere Test) startet wieder normal."""
        self.addCleanup(self._faeden_zuruecksetzen)
        ew.alle_beenden(warten=0.1)
        ergebnis: list = []

        def lauf() -> None:
            with mock.patch.object(ew, "befehl", lambda *a, **k: [sys.executable, "-c", "print('ok')"]):
                ergebnis.append(ew._mkpfs_ausfuehren(str(PROJEKT), ["x"], 60))

        faden = threading.Thread(target=lauf, daemon=True)
        ew.faden_anmelden(faden)
        faden.start()
        faden.join(60)
        self.assertEqual((True, "ok"), ergebnis[0])

    def test_ohne_warten_kehrt_alle_beenden_sofort_zurueck(self) -> None:
        """Der Aufruf ohne Frist (Standard) wartet auf keinen Faden - wie vor der Pruefrunde."""
        self.addCleanup(self._faeden_zuruecksetzen)
        ende = threading.Event()
        faden = threading.Thread(target=lambda: ende.wait(10), daemon=True)
        ew.faden_anmelden(faden)
        faden.start()
        self.addCleanup(ende.set)
        beginn = time.monotonic()
        ew.alle_beenden()
        self.assertLess(time.monotonic() - beginn, 1.0)
        self.assertTrue(faden.is_alive())

    def test_die_frist_begrenzt_das_warten(self) -> None:
        self.addCleanup(self._faeden_zuruecksetzen)
        ende = threading.Event()
        faden = threading.Thread(target=lambda: ende.wait(30), daemon=True)
        ew.faden_anmelden(faden)
        faden.start()
        self.addCleanup(ende.set)
        beginn = time.monotonic()
        ew.alle_beenden(warten=0.5)
        dauer = time.monotonic() - beginn
        self.assertGreaterEqual(dauer, 0.4)
        self.assertLess(dauer, 5.0)

    def test_ein_nicht_gestarteter_faden_stoert_nicht(self) -> None:
        self.addCleanup(self._faeden_zuruecksetzen)
        ew.faden_anmelden(threading.Thread(target=lambda: None, daemon=True))      # angemeldet, nie gestartet
        ew.alle_beenden(warten=1.0)                                                # kein RuntimeError ("cannot join thread before it is started")

    def test_beendete_faeden_werden_beim_anmelden_vergessen(self) -> None:
        self.addCleanup(self._faeden_zuruecksetzen)
        alt = threading.Thread(target=lambda: None, daemon=True)
        ew.faden_anmelden(alt)
        alt.start()
        alt.join(10)
        neu = threading.Thread(target=lambda: None, daemon=True)
        ew.faden_anmelden(neu)
        self.assertNotIn(alt, ew._FAEDEN)
        self.assertIn(neu, ew._FAEDEN)

    def test_der_abbau_des_programms_ruft_alle_beenden_mit_frist_auf(self) -> None:
        """TK3-1: ``_shutdown`` im Hauptmodul beendet laufende exFAT-Laeufe und wartet auf ihr Aufraeumen; das Fenster meldet seinen Faden an."""
        haupt = HAUPTDATEI.read_text(encoding="utf-8")
        self.assertRegex(haupt, r"exfat_werkzeuge\.alle_beenden\(warten=\d")
        fenster = (PROJEKT / "ps5_validator" / "ui" / "ps5_pkg_fenster.py").read_text(encoding="utf-8")
        self.assertIn("faden_anmelden(faden)", fenster)

    def test_der_tree_aufruf_des_playgo_pruefers_liefert_text(self) -> None:
        """``ps5_pkg_werkzeug.playgo_erklaert_archiv`` wertet die Ausgabe von ``tree`` aus (Aufruf mit ``timeout=15``)."""
        tmp = tempfile.mkdtemp(prefix="gp4_tree_")
        self.addCleanup(shutil.rmtree, tmp, True)
        quelle = os.path.join(tmp, "s")
        os.makedirs(os.path.join(quelle, "sce_sys"))
        Path(quelle, "eboot.bin").write_bytes(b"x" * 100)
        Path(quelle, "sce_sys", "param.json").write_bytes(b"{}")
        abbild = os.path.join(tmp, "a.exfat")
        ok, ausgabe = ew.exfat_aufbauen(WURZELN, quelle, abbild)
        self.assertTrue(ok, ausgabe)
        ok, text = ew._mkpfs_ausfuehren(str(PROJEKT), ["tree", abbild], timeout=15)
        self.assertTrue(ok, text)
        self.assertIn("eboot.bin", text)


if __name__ == "__main__":
    unittest.main()
