# -*- coding: utf-8 -*-
"""Die Bibliothek als Seite der Ansicht KONSOLE (25.09.2026).

Wuensche des Nutzers, die hier festgehalten werden:

* "den Knopf oben (Bibliothek) in die neue Ansicht (Konsole) anstatt den
  Klog-Knopf": kein Knopf BIBLIOTHEK mehr in der Titelleiste; in der Ansicht
  KONSOLE steht "3. Bibliothek" an der Stelle des Kernel-Protokolls, KLOG
  bleibt oben.
* "die Funktionen vom Knopf holen und dem Knopf Senden (Spiel) in die
  Bibliothek": "Spiel holen" und "Zurueckspielen" sind in ihr aufgegangen -
  sie holt und sendet jetzt auch Ordner, startet den App-Dumper und oeffnet
  den Dateimanager der PS5.
* "Rechts als Seite": wie ActRemoteLink, kein eigenes Fenster.
* Aus dem "PKG Viewer" (Loopayeh, MIT; nur Ideen): mehr Angaben mit
  Firmware-Abgleich, Update-Vergleich, einheitlich umbenennen samt
  Rueckgaengig, Titelbild speichern/kopieren, Angaben kopieren.

Dazu zwei Befunde, die beim Bauen auffielen und hier bewacht werden: Die
Titelleiste faltete nach einem Sprachwechsel nicht neu, und die Tk-Wurzel
der Tests hatte je nach Reihenfolge 96 statt 120 dpi (conftest.py).
"""
from __future__ import annotations

import ast
import json
import os
import re
import string
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

PROJEKT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJEKT))

import pruefumgebung                                        # noqa: E402
pruefumgebung.umlenken("bibliothek_seite")

import PS5ImageConverter_Pro_FINAL_revised as APP           # noqa: E402
from ps5_validator.utils import bibliothek as bib           # noqa: E402
from ps5_validator.utils import bibliothek_app              # noqa: E402
from ps5_validator.utils import plattform                   # noqa: E402
from ps5_validator.utils.i18n import STRINGS, SUPPORTED_LANGUAGES  # noqa: E402

try:
    import tkinter as tk
    _WURZEL = tk._default_root or tk.Tk()
    _WURZEL.withdraw()
    _TK_DA = True
except Exception:  # noqa: BLE001
    _WURZEL = None
    _TK_DA = False

HAUPTDATEI = PROJEKT / "PS5ImageConverter_Pro_FINAL_revised.py"
_BAUM: list = []


def _baum() -> ast.Module:
    if not _BAUM:
        _BAUM.append(ast.parse(HAUPTDATEI.read_text(encoding="utf-8")))
    return _BAUM[0]


def _methode(name: str) -> ast.FunctionDef:
    klasse = next(k for k in _baum().body
                  if isinstance(k, ast.ClassDef) and k.name == "PS5ConverterGUI")
    return next(k for k in klasse.body
                if isinstance(k, ast.FunctionDef) and k.name == name)


def _innere(aussen: str, innen: str) -> ast.FunctionDef:
    return next(k for k in ast.walk(_methode(aussen))
                if isinstance(k, ast.FunctionDef) and k.name == innen)


def _aufgerufen(knoten) -> set:
    namen = set()
    for k in ast.walk(knoten):
        if isinstance(k, ast.Call):
            ziel = k.func
            namen.add(ziel.attr if isinstance(ziel, ast.Attribute)
                      else getattr(ziel, "id", ""))
    return namen


def _platzhalter(text: str) -> set:
    return {feld for _v, feld, _f, _k in string.Formatter().parse(text) if feld}


def _eintrag(pfad: str, **meta) -> dict:
    angaben = {"title": "Elden Ring", "title_id": "PPSA04610",
               "version": "01.017.000",
               "content_id": "EP0700-PPSA04610_00-ELDENRING0000000"}
    angaben.update(meta)
    return {"path": pfad, "kind": "folder" if os.path.isdir(pfad) else "ffpfsc",
            "meta": angaben, "size": None}


def _schleife_bis(bedingung, grenze: float = 10.0) -> bool:
    """Eine echte Hauptschleife, bis ``bedingung`` gilt - Rueckrufe aus
    Faeden kommen nur an, solange mainloop laeuft."""
    ende = time.monotonic() + grenze

    def _takt() -> None:
        if bedingung() or time.monotonic() > ende:
            _WURZEL.quit()
        else:
            _WURZEL.after(20, _takt)

    _WURZEL.after(0, _takt)
    _WURZEL.mainloop()
    return bool(bedingung())


# ---------------------------------------------------------------------------
# Die Logik im Modul bibliothek - ohne Tk
# ---------------------------------------------------------------------------

class NamenUndFassungenTests(unittest.TestCase):

    def test_region_kommt_zuerst_aus_der_content_id(self) -> None:
        self.assertEqual("EU", bib.region_kurz({"content_id": "EP0700-PPSA04610_00-X"}))
        self.assertEqual("US", bib.region_kurz({"content_id": "UP9000-PPSA26344_00-X",
                                                "region": "Europa"}))
        self.assertEqual("EU", bib.region_kurz({"region": "Europa"}))
        self.assertEqual("JP", bib.region_kurz({"region": "JPN"}))
        self.assertEqual("", bib.region_kurz({"region": "–"}))

    def test_fassung_kurz(self) -> None:
        self.assertEqual("1.8.0", bib.fassung_kurz("01.008.000"))
        self.assertEqual("4.40.100", bib.fassung_kurz("04.040.100"))
        self.assertEqual("1.0 beta", bib.fassung_kurz("1.0 beta"))

    def test_fassungen_werden_als_zahlen_verglichen(self) -> None:
        self.assertEqual(-1, bib.fassung_vergleichen("01.008.000", "01.010.000"))
        self.assertEqual(0, bib.fassung_vergleichen("1.8", "01.008.000"))
        self.assertEqual(1, bib.fassung_vergleichen("01.018.000", "01.017.000"))
        self.assertIsNone(bib.fassung_vergleichen("", "01.000.000"))

    def test_firmware_in_beiden_schreibweisen(self) -> None:
        self.assertEqual((10, 0), bib.firmware_teile("10.00.00.00"))
        self.assertEqual((9, 0), bib.firmware_teile("9.00"))
        self.assertEqual((12, 0), bib.firmware_teile("12000020"))
        self.assertEqual((10, 50), bib.firmware_teile("0x1050000000000000"))
        self.assertIsNone(bib.firmware_teile("–"))
        self.assertEqual("13.00", bib.firmware_kurz("13.00.00.00"))
        self.assertEqual("", bib.firmware_kurz(""))

    def test_firmware_vergleich_sagt_wann_backport_noetig_ist(self) -> None:
        self.assertEqual(1, bib.firmware_vergleichen("13.00.00.00", "12000020"))
        self.assertEqual(-1, bib.firmware_vergleichen("09.00.00.00", "12000020"))
        self.assertEqual(0, bib.firmware_vergleichen("12.00", "12000020"))
        self.assertIsNone(bib.firmware_vergleichen("13.00.00.00", ""))

    def test_die_vier_namensformen(self) -> None:
        angaben = _eintrag("x")["meta"]
        erwartet = {
            "titel_kennung_fassung_region": "Elden Ring - PPSA04610 - v1.17.0 - EU",
            "kennung_titel_fassung": "PPSA04610 Elden Ring (01.017.000)",
            "kennung_titel": "PPSA04610 Elden Ring",
            "kennung": "PPSA04610",
        }
        self.assertEqual(tuple(erwartet), bib.NAMENSFORMEN)
        for form, name in erwartet.items():
            with self.subTest(form=form):
                self.assertEqual(name, bib.neuer_name(angaben, form))

    def test_ohne_title_id_gibt_es_keinen_namen(self) -> None:
        self.assertEqual("", bib.neuer_name({"title": "Nur ein Titel"},
                                            "titel_kennung_fassung_region"))
        self.assertEqual("", bib.neuer_name({"title_id": "–"}, "kennung"))

    def test_verbotene_zeichen_fallen_weg(self) -> None:
        name = bib.neuer_name({"title": 'Tom: "Ein" Spiel?', "title_id": "PPSA00001"},
                              "kennung_titel")
        self.assertEqual("PPSA00001 Tom Ein Spiel", name)


class UmbenennenTests(unittest.TestCase):

    def setUp(self) -> None:
        self._ordner = tempfile.TemporaryDirectory()
        self.addCleanup(self._ordner.cleanup)
        self.basis = self._ordner.name
        self.protokolle = os.path.join(self.basis, "protokolle")

    def _datei(self, name: str) -> str:
        pfad = os.path.join(self.basis, name)
        Path(pfad).write_bytes(b"abbild")
        return pfad

    def test_der_plan_kennt_alle_zustaende(self) -> None:
        bereit = self._datei("elden.ffpfsc")
        gleich = self._datei("Elden Ring - PPSA04610 - v1.17.0 - EU.ffpkg")
        zweites = self._datei("elden_kopie.ffpfsc")
        ohne = self._datei("ohne.ffpfsc")
        belegt = self._datei("stray.exfat")
        self._datei("Stray - PPSA02100 - v1.5.0 - US.exfat")
        ordner = os.path.join(self.basis, "dump")
        os.makedirs(ordner)
        eintraege = [
            _eintrag(bereit),
            _eintrag(gleich),
            _eintrag(zweites),
            _eintrag(ohne, title_id=""),
            _eintrag(belegt, title="Stray", title_id="PPSA02100", version="01.005.000",
                     content_id="UP4040-PPSA02100_00-X"),
            dict(_eintrag("/mnt/usb0/Spiel.ffpfsc"), ps5=True),
            _eintrag(os.path.join(self.basis, "weg.ffpfsc")),
            _eintrag(ordner, title="Astro Bot", title_id="PPSA12345",
                     version="01.020.000", content_id="EP9000-PPSA12345_00-X"),
        ]
        plan = bib.umbenennen_planen(eintraege, "titel_kennung_fassung_region")
        zustaende = [z["zustand"] for z in plan]
        self.assertEqual([bib.BEREIT, bib.GLEICH, bib.DOPPELT, bib.OHNE_KENNUNG,
                          bib.ZIEL_VORHANDEN, bib.AUF_KONSOLE, bib.FEHLT, bib.BEREIT],
                         zustaende)
        self.assertEqual("Elden Ring - PPSA04610 - v1.17.0 - EU.ffpfsc",
                         os.path.basename(plan[0]["neu"]))
        self.assertEqual("Astro Bot - PPSA12345 - v1.20.0 - EU",
                         os.path.basename(plan[7]["neu"]),
                         "Ein Ordner bekommt keine Endung.")

    def test_nur_die_schreibweise_anders_ist_bereit(self) -> None:
        klein = self._datei("ppsa04610.ffpfsc")
        plan = bib.umbenennen_planen([_eintrag(klein)], "kennung")
        self.assertEqual(bib.BEREIT, plan[0]["zustand"])

    def test_ausfuehren_und_rueckgaengig(self) -> None:
        alt = self._datei("elden.ffpfsc")
        plan = bib.umbenennen_planen([_eintrag(alt)], "kennung_titel")
        ergebnis = bib.umbenennen_ausfuehren(plan, self.protokolle)
        neu = os.path.join(self.basis, "PPSA04610 Elden Ring.ffpfsc")
        self.assertEqual([(alt, neu)], ergebnis["erledigt"])
        self.assertTrue(os.path.exists(neu))
        self.assertFalse(os.path.exists(alt))
        liste = bib.protokolle(self.protokolle)
        self.assertEqual([ergebnis["protokoll"]], liste)
        with open(liste[0], encoding="utf-8") as datei:
            self.assertEqual([[alt, neu]], json.load(datei)["paare"])
        zurueck = bib.rueckgaengig(liste[0])
        self.assertEqual([(neu, alt)], zurueck["erledigt"])
        self.assertTrue(os.path.exists(alt))
        self.assertEqual([], bib.protokolle(self.protokolle),
                         "Ein erledigtes Protokoll wird nicht noch einmal angeboten.")

    def test_ein_gesperrter_rest_bleibt_zum_nochmal_versuchen(self) -> None:
        """Gesamtpruefung 28.11.2026: Scheiterte ein Zurueckbenennen (WinError 32, Datei offen), wurde das Protokoll trotzdem als
        erledigt abgelegt - der Rest liess sich nie mehr zurueckbenennen."""
        a1, a2 = self._datei("elden.ffpfsc"), self._datei("astro.ffpfsc")
        plan = bib.umbenennen_planen([_eintrag(a1), _eintrag(a2, title="Astro Bot", title_id="PPSA01234",
                                                             content_id="EP9000-PPSA01234_00-ASTROBOT00000000")],
                                     "kennung_titel")
        ergebnis = bib.umbenennen_ausfuehren(plan, self.protokolle)
        self.assertEqual(2, len(ergebnis["erledigt"]))
        gesperrt = ergebnis["erledigt"][0][1]

        def umbenennen(quelle: str, ziel: str) -> None:
            if quelle == gesperrt:
                raise PermissionError(32, "Datei wird verwendet")
            os.rename(quelle, ziel)

        protokoll = bib.protokolle(self.protokolle)[0]
        zurueck = bib.rueckgaengig(protokoll, umbenennen=umbenennen)
        self.assertEqual(1, len(zurueck["erledigt"]))
        self.assertEqual(1, len(zurueck["fehler"]))
        self.assertEqual([protokoll], bib.protokolle(self.protokolle), "der Rest wird wieder angeboten")
        zurueck = bib.rueckgaengig(protokoll)
        self.assertEqual([(gesperrt, ergebnis["erledigt"][0][0])], zurueck["erledigt"])
        self.assertTrue(os.path.exists(a1) and os.path.exists(a2))
        self.assertEqual([], bib.protokolle(self.protokolle))

    def test_ein_dauerhaft_gesperrter_rest_blockiert_nicht_fuer_immer(self) -> None:
        """Runde 2: Ein Paar, das immer scheitert, hielt das Protokoll fuer immer offen - aeltere Laeufe waren nie mehr erreichbar."""
        a1 = self._datei("elden.ffpfsc")
        plan = bib.umbenennen_planen([_eintrag(a1)], "kennung_titel")
        bib.umbenennen_ausfuehren(plan, self.protokolle)
        protokoll = bib.protokolle(self.protokolle)[0]

        def immer_gesperrt(quelle: str, ziel: str) -> None:
            raise PermissionError(5, "Zugriff verweigert")

        for versuch in range(1, bib.RUECKGAENGIG_VERSUCHE + 1):
            zurueck = bib.rueckgaengig(protokoll, umbenennen=immer_gesperrt)
            self.assertEqual(1, len(zurueck["fehler"]))
            erwartet = [] if versuch >= bib.RUECKGAENGIG_VERSUCHE else [protokoll]
            self.assertEqual(erwartet, bib.protokolle(self.protokolle), "Versuch %d" % versuch)

    def test_abgewaehlte_zeilen_bleiben_wie_sie_sind(self) -> None:
        alt = self._datei("elden.ffpfsc")
        plan = bib.umbenennen_planen([_eintrag(alt)], "kennung")
        plan[0]["gewaehlt"] = False
        ergebnis = bib.umbenennen_ausfuehren(plan, self.protokolle)
        self.assertEqual([], ergebnis["erledigt"])
        self.assertTrue(os.path.exists(alt))
        self.assertEqual("", ergebnis["protokoll"])

    def test_ein_spaeter_aufgetauchtes_ziel_wird_nicht_ueberschrieben(self) -> None:
        alt = self._datei("elden.ffpfsc")
        plan = bib.umbenennen_planen([_eintrag(alt)], "kennung")
        dazwischen = self._datei("PPSA04610.ffpfsc")
        Path(dazwischen).write_bytes(b"fremd")
        ergebnis = bib.umbenennen_ausfuehren(plan, self.protokolle)
        self.assertEqual([(alt, bib.ZIEL_VORHANDEN)], ergebnis["fehler"])
        self.assertEqual(b"fremd", Path(dazwischen).read_bytes())


class BildspeicherAngabenTests(unittest.TestCase):

    def setUp(self) -> None:
        self._ordner = tempfile.TemporaryDirectory()
        self.addCleanup(self._ordner.cleanup)
        self.speicher = bib.Bildspeicher(os.path.join(self._ordner.name, "cover"))
        self.datei = os.path.join(self._ordner.name, "spiel.ffpfsc")
        Path(self.datei).write_bytes(b"x")

    def test_angaben_allein_heissen_nicht_ohne_bild(self) -> None:
        self.speicher.angaben_schreiben(self.datei, {"required_firmware": "10.00.00.00"})
        self.assertEqual({"required_firmware": "10.00.00.00"},
                         self.speicher.angaben_lesen(self.datei))
        self.assertFalse(self.speicher.kennt_ohne_bild(self.datei),
                         "Ein Eintrag nur mit Angaben galt als 'hat kein Titelbild'.")

    def test_ein_bild_laesst_die_angaben_stehen(self) -> None:
        self.speicher.angaben_schreiben(self.datei, {"sdk": "10.00.00.00"})
        self.speicher.schreiben(self.datei, b"\x89PNG")
        self.assertEqual({"sdk": "10.00.00.00"}, self.speicher.angaben_lesen(self.datei))
        self.assertTrue(self.speicher.lesen(self.datei))

    def test_umziehen_nimmt_bild_und_angaben_mit(self) -> None:
        self.speicher.schreiben(self.datei, b"\x89PNG")
        self.speicher.angaben_schreiben(self.datei, {"sdk": "10.00.00.00"})
        alter_schluessel = self.speicher.schluessel(self.datei)
        neu = os.path.join(self._ordner.name, "Spiel neu.ffpfsc")
        os.rename(self.datei, neu)
        self.assertTrue(self.speicher.umziehen(alter_schluessel, neu))
        self.assertTrue(self.speicher.lesen(neu))
        self.assertEqual({"sdk": "10.00.00.00"}, self.speicher.angaben_lesen(neu))


class ZwischenablageTests(unittest.TestCase):

    def test_leere_daten_gehen_nicht_hinein(self) -> None:
        self.assertFalse(plattform.bild_in_zwischenablage(b""))

    def test_linux_ohne_werkzeug_sagt_nein(self) -> None:
        with mock.patch.object(plattform, "IST_WINDOWS", False), \
                mock.patch.object(plattform, "IST_MACOS", False), \
                mock.patch.object(plattform.shutil, "which", return_value=None), \
                mock.patch.object(plattform.subprocess, "run") as starten:
            self.assertFalse(plattform.bild_in_zwischenablage(b"\x89PNG"))
        starten.assert_not_called()

    def test_linux_wartet_nicht_auf_die_ausgabe(self) -> None:
        """xclip/wl-copy bleiben stehen - mit abgefangener Ausgabe hinge run()."""
        with mock.patch.object(plattform, "IST_WINDOWS", False), \
                mock.patch.object(plattform, "IST_MACOS", False), \
                mock.patch.object(plattform.shutil, "which", return_value="/usr/bin/xclip"), \
                mock.patch.object(plattform.subprocess, "run",
                                  return_value=mock.Mock(returncode=0)) as starten:
            self.assertTrue(plattform.bild_in_zwischenablage(b"\x89PNG"))
        _befehl, kwargs = starten.call_args
        self.assertIs(plattform.subprocess.DEVNULL, kwargs["stdout"])
        self.assertIs(plattform.subprocess.DEVNULL, kwargs["stderr"])


# ---------------------------------------------------------------------------
# Das Hauptmodul - am Syntaxbaum und an Texten
# ---------------------------------------------------------------------------

class KnoepfeUndTitelleisteTests(unittest.TestCase):

    def test_die_titelleiste_hat_keinen_knopf_bibliothek(self) -> None:
        namen = [n for n, _s, _b in APP.PS5ConverterGUI._FALTBARE_TITELKNOEPFE]
        self.assertNotIn("_btn_library_title", namen)
        self.assertIn("_btn_klog_title", namen, "KLOG bleibt oben.")
        self.assertNotIn("self._btn_library_title =",
                         HAUPTDATEI.read_text(encoding="utf-8"))

    def test_die_ansicht_konsole_hat_zwoelf_knoepfe(self) -> None:
        """Sechs am 25.09.2026, am Abend kurz fuenf, dann drei (Remote Play
        samt ActRemoteLink und ProsperoLight ganz heraus), seit dem
        30.09.2026 vier ("4. Prospero Manager" dazu), seit dem 04.10.2026
        sieben (Knopf 2 ist der WebKit Autoloader statt der Spielstaende, dazu
        CoolSysCent-Pro, ShadowMount+ und SMPlusGui), seit dem 05.10.2026
        acht: "8. Direct Stream", seit dem 07.10.2026 "8. BFpilot", seit dem
        12.10.2026 neun: "9. AMPR EMU Manager" (zuvor Aufgabe 7 der Seitenleiste
        UMWANDELN, siehe test_pkg_fpkg_seite.py), seit dem 14.10.2026 zehn:
        "10. AMPR-Mitschnitt" (zuvor unter WEITERE TOOLS), seit dem 18.10.2026
        zwoelf: "11. Asset-Pack" (zuvor WEITERE TOOLS) und "12. Y2JB Updater"
        (neu)."""
        kennungen = [k for _s, k in APP.PS5ConverterGUI._KONSOLE_KNOEPFE]
        self.assertEqual(["dienste", "webkit", "bibliothek", "prosperomgr",
                          "coolsyscent", "shadowmount", "smplusgui",
                          "bfpilot", "amprmgr", "amprmitschnitt",
                          "assetpack", "y2jbupdater", "orbitplay"], kennungen)
        for weg in ("konsole.btn_actremotelink", "konsole.btn_remoteplay",
                    "konsole.btn_prosperolight"):
            self.assertNotIn(weg, STRINGS)
        for nummer, (schluessel, _k) in enumerate(APP.PS5ConverterGUI._KONSOLE_KNOEPFE,
                                                  start=1):
            for sprache in SUPPORTED_LANGUAGES:
                with self.subTest(schluessel=schluessel, sprache=sprache):
                    self.assertTrue(STRINGS[schluessel][sprache].startswith("%d. " % nummer))

    def test_holen_senden_und_klog_sind_keine_knoepfe_mehr(self) -> None:
        klasse = APP.PS5ConverterGUI
        for kennung in ("spiel_holen", "zurueckspielen", "klog"):
            with self.subTest(kennung=kennung):
                self.assertNotIn(kennung, klasse._KONSOLE_FENSTER)
        for methode in ("_show_konsole_spiel_holen", "_show_konsole_zurueckspielen",
                        "_show_library_window", "_konsole_schliessen_bewachen"):
            with self.subTest(methode=methode):
                self.assertFalse(hasattr(klasse, methode))

    def test_vier_seiten_mit_bauplan(self) -> None:
        klasse = APP.PS5ConverterGUI
        # Seit dem 26.09.2026 zeigen alle drei Knoepfe eine Seite: "Konsole &
        # Payloads" ist die Uebersicht, und auch der WebKit Autoloader (damals
        # noch die Spielstaende) ist kein eigenes Fenster mehr. Seit dem
        # 12.10.2026 kommt "amprmgr" dazu (AMPR EMU Manager, Knopf 9).
        # Seit dem 14.10.2026 "amprmitschnitt" (AMPR-Mitschnitt, Knopf 10).
        # Dazu seit dem 26.09.2026 die Seite einer Weboberflaeche - ohne Knopf.
        # Seit dem 18.10.2026 "y2jbupdater" (Knopf 12); "assetpack" (Knopf 11)
        # ist dagegen ein Fenster (_KONSOLE_FENSTER), keine Seite.
        self.assertEqual({"uebersicht", "webkit", "bibliothek", "amprmgr",
                          "amprmitschnitt", "y2jbupdater", "orbitplay", "web"},
                         set(klasse._KONSOLE_SEITENBAU))
        self.assertEqual("", klasse._KONSOLE_SEITENBAU["web"][2])
        for seite, (_attr, bauen, _knopf) in klasse._KONSOLE_SEITENBAU.items():
            with self.subTest(seite=seite):
                self.assertTrue(callable(getattr(klasse, bauen, None)))
        self.assertEqual({"dienste": "_konsole_dienste_zeigen",
                          "webkit": "_konsole_webkit_zeigen",
                          "bibliothek": "_konsole_bibliothek_umschalten",
                          "amprmgr": "_konsole_amprmgr_zeigen",
                          "amprmitschnitt": "_show_ampr_mitschnitt_assistent",
                          "y2jbupdater": "_konsole_y2jb_zeigen",
                          "orbitplay": "_konsole_orbit_zeigen"},
                         klasse._KONSOLE_SEITEN)
        self.assertEqual({"assetpack": "_show_asset_pack_werkzeug"}, klasse._KONSOLE_FENSTER)
        self.assertFalse(hasattr(klasse, "_show_konsole_remoteplay"))

    def test_kein_text_nennt_einen_alten_knopf(self) -> None:
        """Knoepfe der Ansicht sind umgezogen (8 -> 6 -> in 4) und gegangen.

        Bis zum 25.09.2026 stand "8. ActRemoteLink" fest in einem Hinweis und
        wurde nach dem ersten Umzug zum falschen Verweis. Kein Text nennt
        deshalb einen dieser Knoepfe mit Nummer - Remote Play und
        ProsperoLight gibt es seit dem Abend desselben Tages nicht mehr.
        """
        muster = re.compile(r"\d\.\s*(ActRemoteLink|Remote Play|ProsperoLight)")
        treffer = sorted("%s (%s)" % (schluessel, sprache)
                         for schluessel, texte in STRINGS.items()
                         for sprache in ("de", "en")
                         if muster.search(str(texte.get(sprache, ""))))
        self.assertEqual([], treffer)


class SeitenQuelltextTests(unittest.TestCase):

    def test_als_quelle_uebernehmen_schaltet_zur_umwandlung(self) -> None:
        fn = _innere("_render_library_window", "_use_as_source")
        self.assertIn("_ansicht_setzen", _aufgerufen(fn))
        self.assertNotIn("destroy", _aufgerufen(fn))

    def test_konsoleneintraege_finden_ihr_bild_h9_2(self) -> None:
        """H9-2: Die Detailspalte fragte mit dem Konsolenpfad und bekam nie ein Bild."""
        self.assertIn("_bibliothek_ps5_merkname",
                      _aufgerufen(_innere("_render_library_window", "_details_zeigen")))
        self.assertIn("_bibliothek_ps5_merkname",
                      _aufgerufen(_methode("_bibliothek_ps5_bilder_nachladen")))

    def test_der_update_vergleich_fragt_den_schalter_vorher(self) -> None:
        text = ast.unparse(_innere("_render_library_window", "_update_anstossen"))
        self.assertLess(text.index("_metadaten_online_erlaubt()"),
                        text.index("threading.Thread"))

    def test_spiel_info_und_bibliothek_lesen_dieselbe_seite(self) -> None:
        self.assertIn("_patchseite_lesen", _aufgerufen(_methode("_fetch_patches_async")))
        self.assertIn("_patchseite_lesen", _aufgerufen(_methode("_patchliste_holen")))
        self.assertNotIn("urlopen", _aufgerufen(_methode("_fetch_patches_async")))

    def test_sprachwechsel_faltet_die_titelleiste(self) -> None:
        """Ohne das stand nach DE -> EN -> DE der linke Knopf abgeschnitten da."""
        text = ast.unparse(_methode("_apply_language"))
        self.assertIn("self._titelleiste_anpassen", text)
        self.assertIn("self._bibliothek['beschriften']()", text)

    def test_die_uebersicht_merkt_sich_die_firmware(self) -> None:
        """Am Ende der Pruefung legt der Takt die Firmware ab - einmal.

        Am wirklichen Takt gemessen: Eine Textsuche nach dem Schluessel fand
        ihn auch im ``_load_setting`` daneben und blieb gruen, als das
        Speichern fehlte (Gegenprobe 25.09.2026).
        """
        gui = APP.PS5ConverterGUI.__new__(APP.PS5ConverterGUI)
        gui._konsole_tafel_stand = {"konsole": mock.Mock(firmware="12.00")}
        gui._konsole_tafel_laeuft = {"aktiv": False}
        gui._konsole_tafel_zustand = mock.Mock()
        gui._konsole_tafel_status = mock.Mock()
        gui._konsole_tafel_knoepfe = (mock.Mock(),)
        gui._konsole_tafel_puffer = []
        gui._konsole_tafel_gezeigt = 0
        gui._konsole_tafel_protokoll = mock.Mock()
        gui._konsole_tafel_zustandstext = lambda stand: ""
        gui._konsole_tafel_statustext = lambda stand, aktiv: ""
        gespeichert: dict = {}
        gui._load_setting = lambda schluessel, vorgabe=None: gespeichert.get(schluessel, vorgabe)
        gui._save_setting = mock.Mock(side_effect=gespeichert.__setitem__)
        APP.PS5ConverterGUI._konsole_tafel_takt(gui)
        self.assertEqual("12.00", gespeichert.get("konsole_firmware"))
        APP.PS5ConverterGUI._konsole_tafel_takt(gui)
        self.assertEqual(1, gui._save_setting.call_count,
                         "Dieselbe Firmware nicht bei jedem Takt schreiben.")

    def test_die_schaetzung_nimmt_die_richtung(self) -> None:
        """Holen mit TEMPO_RUNTER, Senden mit TEMPO_HOCH - gemessen am 26.09.2026.

        Bis dahin rechneten beide ohne Angabe mit den festen 1,1 MB/s des
        alten Rechners, und die Rueckfragen nannten diese Zahl woertlich.
        """
        methode = _methode("_bibliothek_ordner_uebertragen")
        erwartet = {"_holen": "TEMPO_RUNTER", "_senden": "TEMPO_HOCH"}
        for name, tempo in erwartet.items():
            inner = next(k for k in ast.walk(methode)
                         if isinstance(k, ast.FunctionDef) and k.name == name)
            aufrufe = [k for k in ast.walk(inner) if isinstance(k, ast.Call)
                       and getattr(k.func, "attr", "") == "dauer_schaetzen"]
            with self.subTest(funktion=name):
                self.assertEqual(1, len(aufrufe))
                self.assertEqual(2, len(aufrufe[0].args), "Ohne Richtung gilt nur die Vorgabe.")
                self.assertEqual("konsole_ftp." + tempo, ast.unparse(aufrufe[0].args[1]))
        for schluessel in ("library.ordner_holen_frage", "library.ordner_senden_frage"):
            for sprache in ("de", "en"):
                text = STRINGS[schluessel][sprache]
                with self.subTest(schluessel=schluessel, sprache=sprache):
                    self.assertIn("{tempo}", text)
                    self.assertNotRegex(text, r"1[.,]1\s?MB/s")

    def test_die_ordneruebertragung_schliesst_ueber_den_takt(self) -> None:
        """Der Faden legt nur ``ende`` ab; ein after() aus ihm kaeme nur mit
        laufender Hauptschleife an (Durchsicht H3-14)."""
        for name in ("_bibliothek_ordner_uebertragen", "_bibliothek_verschieben"):
            self.assertIn("self._bibliothek_lauf(", ast.unparse(_methode(name)), name)
            self.assertNotIn("_spaeter_im_fenster", _aufgerufen(_methode(name)), name)
        methode = _methode("_bibliothek_lauf")
        arbeit = next(k for k in ast.walk(methode)
                      if isinstance(k, ast.FunctionDef) and k.name == "_im_faden")
        self.assertNotIn("_spaeter_im_fenster", _aufgerufen(arbeit))
        self.assertIn("lauf['ende'] = True", ast.unparse(arbeit))
        self.assertIn("_abschluss", _aufgerufen(next(
            k for k in ast.walk(methode)
            if isinstance(k, ast.FunctionDef) and k.name == "_anzeigen")))

    def test_der_kartentitel_bricht_ueber_die_rechenregel_um(self) -> None:
        """Seit v1.9.58 zeichnet das Raster die Karten (``KartenRaster``); der Titel bricht
        ueber ``text_umbrechen`` auf zwei Zeilen um - die Pruefung am Verhalten steht in
        ``test_bibliothek_raster``, hier nur, dass es nicht wieder ein ``wraplength`` wird."""
        quelle = (PROJEKT / "ps5_validator" / "utils" / "bibliothek_raster.py").read_text(encoding="utf-8")
        self.assertIn("text_umbrechen", quelle)
        # Das Fortschrittsfenster (SuchlaufAnzeige, seit dem 03.10.2026, ganz am Ende des Moduls) ist ein
        # gewoehnliches Fenster mit Labels und bricht mit wraplength um - die Karten nicht.
        karten_teil = quelle.split("class SuchlaufAnzeige", 1)[0]
        self.assertNotIn("wraplength", karten_teil)

    def test_alle_knoepfe_der_seite_sind_kompakt(self) -> None:
        """Mit dem normalen Knopf (Polsterung 18/11) passte die Seite nicht in 700 px."""
        gefunden = 0
        for knoten in ast.walk(_methode("_render_library_window")):
            # ``ttk.Button`` und das Fenster-Kit ``self._pw.Button`` - seit 06.10.2026 gibt es dort nur noch dieses, und der Test
            # fand bis 28.12.2026 keinen einzigen Knopf.
            if not (isinstance(knoten, ast.Call) and isinstance(knoten.func, ast.Attribute)
                    and knoten.func.attr == "Button"
                    and (getattr(knoten.func.value, "id", "") == "ttk" or getattr(knoten.func.value, "attr", "") == "_pw")):
                continue
            gefunden += 1
            stil = next((w.value for w in knoten.keywords if w.arg == "style"), None)
            with self.subTest(zeile=knoten.lineno):
                self.assertIsNotNone(stil, "ttk.Button ohne kompakten Stil")
                if isinstance(stil, ast.Constant):
                    self.assertIn(stil.value, ("Klein.TButton", "KleinAccent.TButton"))
        self.assertGreater(gefunden, 0, "Kein Knopf gefunden - die Pruefung greift nicht.")

    def test_statuszeilen_passen_zu_ihren_texten(self) -> None:
        """_status(...) umgeht die Platzhalterpruefung von test_i18n."""
        fn = _methode("_render_library_window")
        gesehen = 0
        for k in ast.walk(fn):
            if not (isinstance(k, ast.Call) and getattr(k.func, "id", "") == "_status"
                    and k.args and isinstance(k.args[0], ast.Constant)):
                continue
            schluessel = k.args[0].value
            gegeben = {w.arg for w in k.keywords}
            for sprache in ("de", "en"):
                with self.subTest(schluessel=schluessel, sprache=sprache):
                    self.assertEqual(_platzhalter(STRINGS[schluessel][sprache]), gegeben)
            gesehen += 1
        self.assertGreaterEqual(gesehen, 5, "Die Pruefung findet kaum Aufrufe.")

    def test_zusammengesetzte_schluessel_gibt_es(self) -> None:
        schluessel = (["library.zustand." + z for z in (
            bib.BEREIT, bib.GLEICH, bib.OHNE_KENNUNG, bib.ZIEL_VORHANDEN,
            bib.DOPPELT, bib.AUF_KONSOLE, bib.FEHLT)]
            + ["library.form." + f for f in bib.NAMENSFORMEN]
            + ["library.update_" + a for a in ("aus", "fehler", "keine")])
        for k in schluessel:
            with self.subTest(schluessel=k):
                self.assertTrue(STRINGS[k]["de"])
                self.assertTrue(STRINGS[k]["en"])
                self.assertEqual(set(), _platzhalter(STRINGS[k]["de"]))


class SuchordnerEinstellungTests(unittest.TestCase):
    """Gesamtpruefung 01.12.2026 (T9): ``list(...)`` machte aus einem einzelnen Text in der Einstellungsdatei
    (``"library_scan_folders": "D:\\\\Spiele"``) Einzelzeichen als Suchordner."""

    def _suchordner(self, wert) -> list:
        g = APP.PS5ConverterGUI.__new__(APP.PS5ConverterGUI)
        g._load_setting = lambda _k, _d=None: wert
        return g._bibliothek_suchordner()

    def test_ein_einzelner_text_ist_ein_ordner(self) -> None:
        self.assertEqual(["D:\\Spiele"], self._suchordner("D:\\Spiele"))

    def test_eine_liste_bleibt_und_unsinn_faellt_weg(self) -> None:
        self.assertEqual(["D:\\A", "E:\\B"], self._suchordner(["D:\\A", "", 7, None, "E:\\B"]))
        self.assertEqual([], self._suchordner({"D:\\A": 1}))
        self.assertEqual([], self._suchordner(None))

    def test_beide_leser_nehmen_den_helfer(self) -> None:
        quelle = Path(APP.__file__).read_text(encoding="utf-8")
        self.assertEqual(1, quelle.count('self._load_setting("library_scan_folders"'),
                         "ein Leser der Suchordner geht am Helfer vorbei")


class PatchlisteTests(unittest.TestCase):
    """Der Update-Vergleich geht ohne Freigabe nicht ins Netz."""

    def _gui(self):
        gui = APP.PS5ConverterGUI.__new__(APP.PS5ConverterGUI)
        gui._current_language = "de"
        gui._patch_cache = {}
        gui._patch_cache_seiten = {}
        gui._PATCH_CACHE_TTL = 3600          # wie im Konstruktor
        return gui

    def test_ohne_freigabe_nur_der_zwischenspeicher(self) -> None:
        # Gezaehlt, nicht geworfen: _patchseite_lesen faengt jede Ausnahme ab
        # und meldet "gescheitert" - also dasselbe ([], False) wie die Sperre.
        # Mit side_effect=AssertionError blieb die Gegenprobe gruen.
        gui = self._gui()
        with mock.patch.object(APP.urllib.request, "urlopen",
                               side_effect=OSError("ins Netz")) as netz:
            self.assertEqual(([], False), gui._patchliste_holen("PPSA01234", online=False))
            eintrag = ("PS5", "01.002.000", "1 GB", "10.00", "2026-03-12", True, "")
            gui._patch_cache["PPSA01234"] = (time.time(), [eintrag])
            self.assertEqual(([eintrag], True),
                             gui._patchliste_holen("PPSA01234", online=False))
        netz.assert_not_called()

    def test_eine_gescheiterte_abfrage_kommt_nicht_in_den_speicher(self) -> None:
        gui = self._gui()
        with mock.patch.object(APP.urllib.request, "urlopen", side_effect=OSError("weg")):
            self.assertEqual(([], False), gui._patchliste_holen("PPSA01234", online=True))
        self.assertNotIn("PPSA01234", gui._patch_cache_seiten)

    def test_bibliothek_schreibt_nicht_in_den_speicher_des_info_fensters(self) -> None:
        gui = self._gui()
        antwort = mock.MagicMock()
        antwort.__enter__.return_value.read.return_value = b"<html>404 - not here</html>"
        with mock.patch.object(APP.urllib.request, "urlopen", return_value=antwort):
            gui._patchliste_holen("PPSA01234", online=True)
        self.assertEqual({}, gui._patch_cache)

    def test_keine_updates_ist_eine_antwort(self) -> None:
        gui = self._gui()
        antwort = mock.MagicMock()
        antwort.__enter__.return_value.read.return_value = b"<html>404 - not here</html>"
        with mock.patch.object(APP.urllib.request, "urlopen", return_value=antwort):
            self.assertEqual(([], True), gui._patchliste_holen("PPSA01234", online=True))
        self.assertEqual([], gui._patch_cache_seiten["PPSA01234"][1])

    def test_die_neueste_fassung(self) -> None:
        liste = [("PS5", "01.010.000", "", "", "", False, ""),
                 ("PS5", "01.002.000", "", "", "", False, "")]
        self.assertEqual("01.010.000", APP.PS5ConverterGUI._neueste_aus_patchliste(liste)[1])
        liste.append(("PS5", "01.005.000", "", "", "", True, ""))
        self.assertEqual("01.005.000", APP.PS5ConverterGUI._neueste_aus_patchliste(liste)[1],
                         "Die Seite markiert die neueste selbst - das gilt.")
        self.assertIsNone(APP.PS5ConverterGUI._neueste_aus_patchliste([]))


# ---------------------------------------------------------------------------
# Die Seite am wirklichen Programm
# ---------------------------------------------------------------------------

@unittest.skipUnless(_TK_DA, "ohne Anzeige kein Fenster")
class SeiteTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls) -> None:
        cls.app = APP.PS5ConverterGUI(_WURZEL)
        cls.app._current_language = "de"
        # Weder Suchordner noch PS5: Der Aufbau soll nichts suchen.
        cls._einstellungen = {"library_scan_folders": [], "library_quelle": "pc",
                              "library_ansicht": "kacheln"}
        cls._laden = mock.patch.object(
            cls.app, "_load_setting",
            side_effect=lambda k, v=None, _alt=cls.app._load_setting:
            cls._einstellungen.get(k, _alt(k, v)))
        cls._laden.start()
        cls._speichern = mock.patch.object(cls.app, "_save_setting",
                                           lambda k, v: cls._einstellungen.__setitem__(k, v))
        cls._speichern.start()
        # Eine Karte zu waehlen fragt nach Updates - und ginge dafuer ins Netz. Seit v1.9.58
        # waehlt jeder Knopf einer Karte die Karte zuerst; ein Test, der das ausloest, darf
        # nichts anfragen (und keine Anfrage "laufen" lassen, die den naechsten Test sperrt).
        cls._online = mock.patch.object(cls.app, "_metadaten_online_erlaubt", return_value=False)
        cls._online.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls._online.stop()
        cls._speichern.stop()
        cls._laden.stop()

    def tearDown(self) -> None:
        self.app._konsole_seite_setzen("uebersicht")
        self.app._ansicht_setzen("umwandeln")
        _WURZEL.update()

    def _seite(self) -> dict:
        self.app._ansicht_setzen("konsole")
        self.app._konsole_seite_setzen("bibliothek")
        _WURZEL.update()
        return self.app._bibliothek

    @staticmethod
    def _gezeigt(widget) -> bool:
        return bool(widget is not None and widget.winfo_manager())

    def _knopf(self, schluessel: str):
        for knopf, s in self.app._konsole_knoepfe:
            if s == schluessel:
                return knopf
        self.fail("Knopf %s fehlt" % schluessel)

    def test_der_knopf_zeigt_die_seite_und_nimmt_sie_wieder(self) -> None:
        app = self.app
        app._ansicht_setzen("konsole")
        vorher = {t.name for t in threading.enumerate()}
        app._konsole_bibliothek_umschalten()
        _WURZEL.update()
        seite = app._bibliothek_seite
        self.assertTrue(self._gezeigt(seite))
        lage = seite.grid_info()
        self.assertEqual((1, 1), (int(lage["row"]), int(lage["column"])))
        self.assertFalse(self._gezeigt(app._konsole_tafel))
        self.assertEqual(app._COLORS["fg_accent"], self._knopf("konsole.btn_bibliothek")._bg)
        neu = {t.name for t in threading.enumerate()} - vorher
        self.assertFalse({n for n in neu if n.startswith("bibliothek")},
                         "Ohne Suchordner startet der Aufbau keinen Suchlauf.")
        # Ein zweiter Druck auf denselben Knopf bleibt auf der Seite (07.10.2026: vorher sprang
        # die Auswahl auf den zuvor gewaehlten Knopf zurueck).
        app._konsole_bibliothek_umschalten()
        _WURZEL.update()
        self.assertTrue(self._gezeigt(seite))
        self.assertFalse(self._gezeigt(app._konsole_tafel))
        self.assertEqual(app._COLORS["fg_accent"], self._knopf("konsole.btn_bibliothek")._bg)
        # Zurueck geht es mit dem Knopf der anderen Seite; abgewaehlt ist die dunkle Pillenflaeche.
        app._konsole_seite_setzen("uebersicht")
        _WURZEL.update()
        self.assertFalse(self._gezeigt(seite))
        self.assertTrue(self._gezeigt(app._konsole_tafel))
        self.assertEqual(app._COLORS["seitenknopf_bg"], self._knopf("konsole.btn_bibliothek")._bg)

    def test_zweiter_druck_springt_nicht_auf_den_vorigen_knopf(self) -> None:
        """Meldung 07.10.2026: Knopf A, Knopf B, nochmals B - die Auswahl sprang auf A zurueck."""
        app = self.app
        app._ansicht_setzen("konsole")
        app._konsole_seite_setzen("uebersicht")
        for _ in range(3):
            app._konsole_webkit_zeigen()
            self.assertEqual("webkit", app._konsole_seite)
        for _ in range(3):
            app._konsole_bibliothek_umschalten()
            self.assertEqual("bibliothek", app._konsole_seite)
        self.assertEqual(app._COLORS["fg_accent"], self._knopf("konsole.btn_bibliothek")._bg)
        self.assertEqual(app._COLORS["seitenknopf_bg"], self._knopf("konsole.btn_webkit")._bg)

    def test_der_gedrueckte_webdienst_knopf_ist_hervorgehoben(self) -> None:
        app = self.app
        app._ansicht_setzen("konsole")
        app._konsole_seite_setzen("bibliothek")
        app._konsole_aktiver_knopf = "konsole.btn_bfpilot"
        app._konsole_seite_setzen("web")
        self.assertEqual(app._COLORS["fg_accent"], self._knopf("konsole.btn_bfpilot")._bg)
        self.assertEqual(app._COLORS["seitenknopf_bg"], self._knopf("konsole.btn_bibliothek")._bg)
        self.assertEqual(app._COLORS["seitenknopf_bg"], self._knopf("konsole.btn_dienste")._bg)
        app._konsole_seite_setzen("webkit")
        self.assertEqual(app._COLORS["seitenknopf_bg"], self._knopf("konsole.btn_bfpilot")._bg)
        self.assertEqual("", app._konsole_aktiver_knopf)

    def test_die_seiten_verdraengen_einander(self) -> None:
        self._seite()
        self.app._konsole_seite_setzen("uebersicht")
        _WURZEL.update()
        self.assertFalse(self._gezeigt(self.app._bibliothek_seite))
        self.assertTrue(self._gezeigt(self.app._konsole_tafel))
        self.assertEqual(self.app._COLORS["seitenknopf_bg"],
                         self._knopf("konsole.btn_bibliothek")._bg)

    def test_umschalter_bleibt_nicht_hervorgehoben_bei_maus_darauf(self) -> None:
        """Regressionstest zur Meldung vom 01.10.2026: Nach "Bibliothek",
        dann nochmals "Bibliothek" (abwaehlen) blieben beide Knoepfe
        hervorgehoben, solange die Maus - vom Klick her - noch auf
        "Bibliothek" stand. Grund war, dass ``_konsole_knopf_hervorheben``
        nur ``bg``/``fg`` setzte, ``RoundedButton._redraw`` waehrend des
        Hovers aber ``activebackground`` zeichnet - und das stand weiter auf
        der Hervorhebungsfarbe aus dem Aufbau."""
        app = self.app
        app._ansicht_setzen("konsole")
        app._konsole_seite_setzen("uebersicht")
        _WURZEL.update()
        app._konsole_bibliothek_umschalten()
        _WURZEL.update()
        bibliothek_knopf = self._knopf("konsole.btn_bibliothek")
        # Die Maus steht vom Klick her noch auf dem Knopf - RoundedButton
        # setzt das sonst erst beim naechsten <Leave>.
        bibliothek_knopf._hovering = True
        app._konsole_seite_setzen("uebersicht")  # seit 07.10.2026 waehlt man so ab
        _WURZEL.update()

        def effektive_farbe(knopf):
            return knopf._activebackground if knopf._hovering else knopf._bg

        self.assertEqual(
            self.app._COLORS["seitenknopf_bg"], effektive_farbe(bibliothek_knopf),
            "Der abgewaehlte Knopf darf nicht weiter die Hervorhebungsfarbe "
            "zeichnen, nur weil die Maus noch darauf steht.")
        self.assertEqual(self.app._COLORS["fg_accent"],
                         effektive_farbe(self._knopf("konsole.btn_dienste")))

    def test_die_knoepfe_der_ansicht_konsole_leuchten_beim_ueberfahren_auf(self) -> None:
        """Meldung vom 10.10.2026: In UMWANDELN leuchten die Seitenknoepfe unter der Maus auf, in KONSOLE nicht.

        Grund: ``_konsole_knopf_hervorheben`` setzte ``activebackground`` der nicht gewaehlten Knoepfe auf die
        Grundfarbe (Notloesung zur Meldung vom 01.10.2026, siehe oben). Jetzt steht dort die Akzentfarbe wie in
        UMWANDELN - und der Hover-Zustand wird beim Seitenwechsel zurueckgesetzt."""
        app = self.app
        app._ansicht_setzen("konsole")
        app._konsole_seite_setzen("uebersicht")
        _WURZEL.update()
        c = app._COLORS
        waehlbar = self._knopf("konsole.btn_bibliothek")
        gewaehlt = self._knopf("konsole.btn_dienste")
        self.assertEqual(c["fg_accent"], waehlbar._activebackground, "beim Ueberfahren muss der Knopf aufleuchten")
        self.assertEqual(c["bg_main"], waehlbar._activeforeground)
        self.assertEqual(c["seitenknopf_bg"], waehlbar._bg, "im Ruhezustand bleibt er dunkel")
        waehlbar._on_enter()
        self.assertTrue(waehlbar._hovering)
        # Gegenprobe zu UMWANDELN: dort steht es genauso
        umwandeln = app.mode_buttons[0][0]
        self.assertEqual(umwandeln._activebackground, waehlbar._activebackground)
        # Ein Seitenwechsel setzt den Hover der nicht gewaehlten Knoepfe zurueck (Meldung vom 01.10.2026)
        app._konsole_seite_setzen("uebersicht")
        _WURZEL.update()
        self.assertFalse(waehlbar._hovering)
        self.assertEqual(c["fg_accent"], gewaehlt._bg, "der gewaehlte bleibt hervorgehoben")
        waehlbar._on_enter()                    # die Maus betritt ihn neu: er leuchtet wieder
        self.assertTrue(waehlbar._hovering)

    def test_die_knopfreihe_gehoert_zum_rechner(self) -> None:
        """Unten stehen nur die Werkzeuge, die zu keinem einzelnen Titel gehoeren - und die gibt es nur am Rechner."""
        zustand = self._seite()
        reihe, ordner, adresse = zustand["knopfreihe"], zustand["ordnerzeile"], zustand["adresse"]["zeile"]
        self.assertEqual([self.app._t(s) for s in ("library.btn_alle_umbenennen", "library.btn_rueckgaengig")],
                         [str(k.cget("text")) for k in zustand["knoepfe"]])
        self.assertTrue(self._gezeigt(reihe))
        self.assertEqual((True, False), (self._gezeigt(ordner), self._gezeigt(adresse)))
        with mock.patch.object(self.app, "_bibliothek_ps5_scannen", return_value=([], "")):
            zustand["quelle"].set("ps5")
            zustand["quelle_gewechselt"]()
            try:
                self.assertFalse(self._gezeigt(reihe), "Auf der Konsole gibt es keine Werkzeuge - oben steht Aktualisieren.")
                self.assertEqual((False, True), (self._gezeigt(ordner), self._gezeigt(adresse)),
                                 "Statt der Scan-Ordner steht dort die Adresse der PS5.")
            finally:
                zustand["quelle"].set("pc")
                zustand["quelle_gewechselt"]()
        self.assertTrue(self._gezeigt(reihe))
        self.assertEqual((True, False), (self._gezeigt(ordner), self._gezeigt(adresse)))

    def test_die_firmware_zeile_sagt_wann_backport_noetig_ist(self) -> None:
        zustand = self._seite()
        with tempfile.TemporaryDirectory() as ordner, \
                mock.patch.object(self.app, "_konsole_firmware", return_value="12000020"), \
                mock.patch.object(self.app, "_metadaten_online_erlaubt", return_value=False):
            for verlangt, rolle, stueck in (("13.00.00.00", "fg_warning", "BACKPORT"),
                                           ("09.00.00.00", "fg_success", "9.00")):
                eintrag = _eintrag(ordner, required_firmware=verlangt, sdk=verlangt)
                zustand["details"](eintrag)
                feld = zustand["zeilen"]["firmware"]
                with self.subTest(verlangt=verlangt):
                    self.assertIn(stueck, feld.cget("text"))
                    self.assertIn("12.00", feld.cget("text"))
                    self.assertEqual(bibliothek_app.PALETTE[rolle], str(feld.cget("fg")))
                    self.assertIn("SDK", zustand["zeilen"]["sdk"].cget("text"))

    def test_die_firmware_zeile_urteilt_wie_das_pkg_fenster(self) -> None:
        """Ab FW 12 zaehlt das SDK der Programme (Marsupilami 2 an FW 12.00 ohne Backport installiert und gestartet, 05.12.2026), die
        param.json nur als Hinweis; darunter und ohne gelesenes SDK zaehlt sie mit (``forge_cli.QuellFakten.verlangt_fuer``)."""
        zustand = self._seite()
        t = self.app._t
        faelle = (
            ("12000020", dict(required_firmware="13.60.00.00", eboot_sdk="12.00"), "fg_success",
             t("library.fw_param_hoeher", fw="13.60", sdk="12.00", konsole="12.00")),
            ("12000020", dict(required_firmware="13.60.00.00", eboot_sdk="11.00"), "fg_success",
             t("library.fw_param_hoeher", fw="13.60", sdk="11.00", konsole="12.00")),
            ("12000020", dict(required_firmware="13.60.00.00", eboot_sdk="13.00"), "fg_warning",
             t("library.fw_backport", fw="13.00", konsole="12.00")),
            ("12000020", dict(required_firmware="13.60.00.00", eboot_sdk="12.00", module_sdk="13.00"), "fg_warning",
             t("library.fw_backport", fw="13.00", konsole="12.00")),
            ("12000020", dict(required_firmware="13.60.00.00"), "fg_warning",            # SDK nicht gelesen: die param.json urteilt
             t("library.fw_backport", fw="13.60", konsole="12.00")),
            ("12000020", dict(required_firmware="13.60.00.00", module_sdk="12.00"), "fg_warning",   # die Module allein messen nicht
             t("library.fw_backport", fw="13.60", konsole="12.00")),
            ("12000020", dict(required_firmware="09.00.00.00", eboot_sdk="7.00"), "fg_success",
             t("library.fw_passt", fw="9.00", konsole="12.00")),
            # Unter FW 12 zaehlt die param.json mit (laut ps5upload-fpkg lehnte eine FW 5.10 ein solches Paket ab).
            ("07000020", dict(required_firmware="09.20.00.00", eboot_sdk="3.00"), "fg_warning",
             t("library.fw_backport", fw="9.20", konsole="7.00")),
            ("11000020", dict(required_firmware="13.60.00.00", eboot_sdk="11.00"), "fg_warning",
             t("library.fw_backport", fw="13.60", konsole="11.00")),
            ("07000020", dict(required_firmware="06.00.00.00", eboot_sdk="7.50"), "fg_warning",  # ein Programm ueber der Konsole
             t("library.fw_backport", fw="7.50", konsole="7.00")),
            ("07000020", dict(required_firmware="06.00.00.00", eboot_sdk="6.00"), "fg_success",
             t("library.fw_passt", fw="6.00", konsole="7.00")),
        )
        with tempfile.TemporaryDirectory() as ordner, \
                mock.patch.object(self.app, "_metadaten_online_erlaubt", return_value=False):
            for konsole, meta, rolle, text in faelle:
                with self.subTest(konsole=konsole, meta=meta), \
                        mock.patch.object(self.app, "_konsole_firmware", return_value=konsole):
                    zustand["details"](_eintrag(ordner, **meta))
                    feld = zustand["zeilen"]["firmware"]
                    self.assertEqual(text, feld.cget("text"))
                    self.assertEqual(bibliothek_app.PALETTE[rolle], str(feld.cget("fg")))

    def test_die_firmware_zeile_liest_das_sdk_der_programme_nach(self) -> None:
        """Der Suchlauf kennt das SDK der Programme nicht: Es kommt beim Auswaehlen im Faden dazu, auch bei einem Ordner mit allen
        Angaben - dann nur das SDK, nicht die Angaben (``_bibliothek_programm_sdk``)."""
        zustand = self._seite()
        ganz_gelesen: list = []
        with tempfile.TemporaryDirectory() as ordner, \
                mock.patch.object(self.app, "_konsole_firmware", return_value="12000020"), \
                mock.patch.object(self.app, "_metadaten_online_erlaubt", return_value=False), \
                mock.patch.object(self.app, "_bibliothek_erweiterte_angaben",
                                  side_effect=lambda pfad: ganz_gelesen.append(pfad) or {}), \
                mock.patch.object(self.app, "_bibliothek_programm_sdk", return_value={"eboot_sdk": "12.00"}) as lesen:
            zustand["ansicht"]["erweitert"].pop(ordner, None)
            zustand["details"](_eintrag(ordner, required_firmware="13.60.00.00"))
            feld = zustand["zeilen"]["firmware"]
            self.assertEqual(self.app._t("library.fw_backport", fw="13.60", konsole="12.00"), feld.cget("text"),
                             "bis das SDK gelesen ist, urteilt die param.json")
            erwartet = self.app._t("library.fw_param_hoeher", fw="13.60", sdk="12.00", konsole="12.00")
            self.assertTrue(_schleife_bis(lambda: feld.cget("text") == erwartet), feld.cget("text"))
            lesen.assert_called_once_with(ordner)
            self.assertNotIn(ordner, ganz_gelesen, "ein Ordner mit allen Angaben wird nicht ganz gelesen")
            self.assertEqual(bibliothek_app.PALETTE["fg_success"], str(feld.cget("fg")))

    def test_das_sdk_der_programme_aus_einem_echten_ordner(self) -> None:
        """``_bibliothek_programm_sdk`` liest eboot.bin und sce_module mit ``programm_sdk`` - ein leerer Ordner ergibt nichts."""
        with tempfile.TemporaryDirectory() as ordner:
            self.assertEqual({}, self.app._bibliothek_programm_sdk(ordner))
            self.assertEqual({}, self.app._bibliothek_programm_sdk(os.path.join(ordner, "gibt_es_nicht")))
            with mock.patch.object(APP.programm_sdk, "eboot_sdk", return_value="12.00") as eboot, \
                    mock.patch.object(APP.programm_sdk, "module_sdk_im_ordner", return_value="11.00") as module:
                self.assertEqual({"eboot_sdk": "12.00", "module_sdk": "11.00"}, self.app._bibliothek_programm_sdk(ordner))
            eboot.assert_called_once_with(ordner)
            module.assert_called_once_with(ordner)

    def test_die_gemerkten_angaben_eines_abbilds_tragen_das_sdk_der_programme(self) -> None:
        """Neu gelesen kommt das SDK der Programme mit; gemerkt ohne (vor dem 05.12.2026) wird nur es nachgelesen - einmal."""
        speicher = mock.Mock()
        speicher.angaben_lesen.return_value = None
        with mock.patch.object(self.app, "_bibliothek_bildspeicher", return_value=speicher), \
                mock.patch.object(self.app, "_bibliothek_programm_sdk", return_value={"eboot_sdk": "12.00"}) as sdk, \
                mock.patch.object(self.app, "_read_game_meta", return_value={"required_firmware": "13.60.00.00",
                                                                             "content_id": "UP0000-PPSA34356_00-X"}):
            neu = self.app._bibliothek_erweiterte_angaben("gibt_es_nicht.exfat")
        self.assertEqual({"required_firmware": "13.60.00.00", "content_id": "UP0000-PPSA34356_00-X", "eboot_sdk": "12.00",
                          "gelesen": "2", "sdk_gelesen": "1"}, neu)
        sdk.assert_called_once_with("gibt_es_nicht.exfat")

        speicher.reset_mock()
        speicher.angaben_lesen.return_value = {"required_firmware": "13.60.00.00", "gelesen": "2"}
        with mock.patch.object(self.app, "_bibliothek_bildspeicher", return_value=speicher), \
                mock.patch.object(self.app, "_bibliothek_programm_sdk", return_value={"eboot_sdk": "12.00"}) as sdk, \
                mock.patch.object(self.app, "_read_game_meta", side_effect=AssertionError("nicht das ganze Abbild")):
            alt = self.app._bibliothek_erweiterte_angaben("alt.exfat")
        self.assertEqual({"required_firmware": "13.60.00.00", "gelesen": "2", "eboot_sdk": "12.00", "sdk_gelesen": "1"}, alt)
        speicher.angaben_schreiben.assert_called_once_with("alt.exfat", alt)

        speicher.reset_mock()
        speicher.angaben_lesen.return_value = alt
        with mock.patch.object(self.app, "_bibliothek_bildspeicher", return_value=speicher), \
                mock.patch.object(self.app, "_bibliothek_programm_sdk", side_effect=AssertionError("schon gelesen")), \
                mock.patch.object(self.app, "_read_game_meta", side_effect=AssertionError("nicht das ganze Abbild")):
            self.assertEqual(alt, self.app._bibliothek_erweiterte_angaben("alt.exfat"))
        speicher.angaben_schreiben.assert_not_called()

    def test_die_update_zeile_aus_dem_zwischenspeicher(self) -> None:
        zustand = self._seite()
        zustand["ansicht"]["updates"].clear()
        self.app._patch_cache["PPSA04610"] = (time.time(), [
            ("PS5", "01.018.000", "1 GB", "10.00", "2026-03-12 10:00:00", True, "")])
        self.addCleanup(self.app._patch_cache.pop, "PPSA04610", None)
        with tempfile.TemporaryDirectory() as ordner, \
                mock.patch.object(self.app, "_metadaten_online_erlaubt", return_value=False), \
                mock.patch.object(self.app, "_konsole_firmware", return_value="12000020"):
            zustand["details"](_eintrag(ordner, required_firmware="10.00.00.00"))
            feld = zustand["zeilen"]["update"]
            self.assertTrue(_schleife_bis(lambda: "01.018.000" in feld.cget("text")),
                            "Keine Update-Zeile: %r" % feld.cget("text"))
            self.assertIn("2026-03-12", feld.cget("text"))
            self.assertEqual(bibliothek_app.PALETTE["fg_warning"], str(feld.cget("fg")))

    def test_ohne_freigabe_und_speicher_steht_update_aus(self) -> None:
        zustand = self._seite()
        zustand["ansicht"]["updates"].clear()
        with tempfile.TemporaryDirectory() as ordner, \
                mock.patch.object(self.app, "_metadaten_online_erlaubt", return_value=False), \
                mock.patch.object(APP.urllib.request, "urlopen",
                                  side_effect=AssertionError("ins Netz")) as netz:
            zustand["details"](_eintrag(ordner, title_id="PPSA09999",
                                        required_firmware="10.00.00.00"))
            self.assertEqual(self.app._t("library.update_aus"),
                             zustand["zeilen"]["update"].cget("text"))
            netz.assert_not_called()

    def test_als_quelle_uebernehmen(self) -> None:
        zustand = self._seite()
        with tempfile.TemporaryDirectory() as ordner:
            eintrag = _eintrag(ordner)
            zustand["eintraege"].append(eintrag)
            self.addCleanup(zustand["eintraege"].remove, eintrag)
            # "Konvertieren" auf der Karte ist das fruehere "Als Quelle uebernehmen".
            with mock.patch.object(self.app, "_validate_source_path", return_value=""):
                zustand["aktion"]("konvertieren", eintrag)
            _WURZEL.update()
            self.assertEqual(ordner, self.app.source_path.get())
            self.assertFalse(self.app._ansicht_ist_konsole(),
                             "Nach der Uebernahme geht es zurueck zur Umwandlung.")

    def test_umbenennen_und_rueckgaengig_ziehen_alles_nach(self) -> None:
        with tempfile.TemporaryDirectory() as ordner:
            alt = os.path.join(ordner, "elden.ffpfsc")
            Path(alt).write_bytes(b"abbild")
            speicher = self.app._bibliothek_bildspeicher()
            speicher.schreiben(alt, b"\x89PNG")
            self.app.source_path.set(alt)
            gemeldet: list = []
            plan = bib.umbenennen_planen([_eintrag(alt)], "kennung_titel")
            self.app._bibliothek_umbenennen_anwenden(
                plan, lambda ergebnis, zurueck: gemeldet.append((ergebnis, zurueck)))
            neu = os.path.join(ordner, "PPSA04610 Elden Ring.ffpfsc")
            self.assertTrue(os.path.exists(neu))
            self.assertEqual(neu, self.app.source_path.get(), "Das Quellfeld folgt dem Namen.")
            self.assertTrue(speicher.lesen(neu), "Das Titelbild zog nicht mit um.")
            self.assertFalse(gemeldet[0][1])
            with mock.patch.object(APP.messagebox, "askyesno", return_value=True):
                self.app._bibliothek_rueckgaengig(
                    lambda ergebnis, zurueck: gemeldet.append((ergebnis, zurueck)))
            self.assertTrue(os.path.exists(alt))
            self.assertEqual(alt, self.app.source_path.get())
            self.assertTrue(gemeldet[1][1])
            self.app.source_path.set("")

    def test_das_umbenennen_fenster_einzeln(self) -> None:
        with tempfile.TemporaryDirectory() as ordner:
            alt = os.path.join(ordner, "elden.ffpfsc")
            Path(alt).write_bytes(b"abbild")
            vorher = set(_WURZEL.winfo_children())
            gemeldet: list = []
            self.app._bibliothek_umbenennen_fenster(
                [_eintrag(alt)], einzeln=True,
                fertig=lambda ergebnis, zurueck: gemeldet.append(ergebnis))
            _WURZEL.update()
            fenster = next(w for w in _WURZEL.winfo_children() if w not in vorher)
            try:
                # Das Namensfeld ist ein ``Entry`` der runden Ersatzteile; die Klappliste der Namensform ist
                # seit dem 05.10.2026 keins mehr (in ttk war sie ein Entry).
                felder = [w for w in self._alle(fenster) if w.__class__.__name__ == "Entry"]
                self.assertEqual(1, len(felder))
                self.assertEqual("Elden Ring - PPSA04610 - v1.17.0 - EU.ffpfsc",
                                 felder[0].get())
                self._knopf_mit(fenster, self.app._t("library.btn_umbenennen")).invoke()
                _WURZEL.update()
            finally:
                if fenster.winfo_exists():
                    fenster.destroy()
            self.assertTrue(os.path.exists(
                os.path.join(ordner, "Elden Ring - PPSA04610 - v1.17.0 - EU.ffpfsc")))
            self.assertEqual(1, len(gemeldet))

    def test_das_umbenennen_fenster_fuer_alle_ohne_auswahl(self) -> None:
        with tempfile.TemporaryDirectory() as ordner:
            dateien = []
            for name in ("a.ffpfsc", "b.ffpfsc"):
                pfad = os.path.join(ordner, name)
                Path(pfad).write_bytes(b"x")
                dateien.append(pfad)
            eintraege = [_eintrag(dateien[0]),
                         _eintrag(dateien[1], title="Stray", title_id="PPSA02100")]
            vorher = set(_WURZEL.winfo_children())
            self.app._bibliothek_umbenennen_fenster(eintraege, einzeln=False,
                                                    fertig=lambda *_a: None)
            _WURZEL.update()
            fenster = next(w for w in _WURZEL.winfo_children() if w not in vorher)
            try:
                tabelle = next(w for w in self._alle(fenster) if isinstance(w, tk.ttk.Treeview))
                self.assertEqual(2, len(tabelle.get_children()))
                self._knopf_mit(fenster, self.app._t("library.btn_keine")).invoke()
                with mock.patch.object(APP.messagebox, "showinfo") as hinweis:
                    self._knopf_mit(fenster, self.app._t("library.btn_umbenennen")).invoke()
                hinweis.assert_called_once()
            finally:
                if fenster.winfo_exists():
                    fenster.destroy()
            self.assertTrue(all(os.path.exists(p) for p in dateien),
                            "Ohne Auswahl wurde trotzdem umbenannt.")

    def test_die_seite_folgt_dem_sprachwechsel(self) -> None:
        zustand = self._seite()
        pc = zustand["knoepfe"]
        gruppen = zustand["kopf_gruppen"]
        eintrag = _eintrag("x")
        self.app._current_language = "en"
        try:
            self.app._apply_language()
            _WURZEL.update()
            self.assertEqual("Rename all", pc[0].cget("text"))
            self.assertEqual("Undo", pc[1].cget("text"))
            self.assertEqual(STRINGS["library.no_entry_selected"]["en"],
                             zustand["zeilen"]["titel"].cget("text"))
            # Die Kopfkarte und die Karten sprechen mit: Chips, Platzhalter, Zaehlzeile, Knoepfe.
            self.assertEqual(["This PC", "PS5"], [c.cget("text") for c in gruppen["quelle"].chips])
            self.assertEqual(["All", "PS5", "PS4", "Backport · AMPR · PlayGo"],
                             [c.cget("text") for c in gruppen["filter"].chips])
            self.assertEqual("Title, title ID, content ID or path",
                             zustand["such_feld"]._platz.cget("text"))
            self.assertEqual(["Info & metadata", "Copy", "Move", "Convert", "Open path"],
                             [s.text for s in zustand["inhalt"](eintrag)["knoepfe"]])
            self.assertEqual(["Connect", "Find PS5"],
                             [str(k.cget("text")) for k in zustand["adresse"]["knoepfe"].values()])
            self.assertIn("Title", zustand["sortier_knopf"].cget("text"))
            self.assertEqual("Tiles", zustand["ansicht_knopf"].cget("text"))
            self.assertEqual("Refresh", zustand["aktualisieren_knopf"].cget("text"))
        finally:
            self.app._current_language = "de"
            self.app._apply_language()
            _WURZEL.update()
        self.assertEqual("Alle umbenennen", pc[0].cget("text"))
        self.assertEqual(["Infos & Metadaten", "Kopieren", "Verschieben", "Konvertieren", "Pfad öffnen"],
                         [s.text for s in zustand["inhalt"](eintrag)["knoepfe"]])
        self.assertEqual("Kacheln", zustand["ansicht_knopf"].cget("text"))

    @staticmethod
    def _alle(widget):
        offen = list(widget.winfo_children())
        while offen:
            kind = offen.pop()
            offen.extend(kind.winfo_children())
            yield kind

    def _knopf_mit(self, fenster, text: str):
        for w in self._alle(fenster):
            try:
                if str(w.cget("text")) == text:
                    return w
            except Exception:  # noqa: BLE001
                continue
        self.fail("Kein Knopf %r" % text)


if __name__ == "__main__":
    unittest.main(verbosity=2)
