# -*- coding: utf-8 -*-
""""2. WebKit Autoloader" als Seite rechts in der Ansicht KONSOLE (seit v1.9.63).

Nutzerwunsch vom 04.10.2026: Unter den Fassungen 0.4.0 bis 0.5.2 waehlen koennen;
kommt von itsPLK eine neuere Fassung dazu, soll sie von selbst in die Auswahl.
Das Fenster des WebKit Autoloaders gehoert in die rechte Seite - an die Stelle
der bisherigen Spielstaende-Seite, deren Funktion ganz heraus ist (Garlic laeuft
weiter ueber "Konsole & Payloads").

Ins Netz geht kein Test: Portabfrage, Senden, Hostprozess und Browser sind vorab
durch werfende Attrappen ersetzt, die die Aufraeumrunde von aussen prueft.
"""
from __future__ import annotations

import gc
import os
import re
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

PROJEKT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJEKT))

import pruefumgebung                                        # noqa: E402
pruefumgebung.umlenken("webkit_seite")

import PS5ImageConverter_Pro_FINAL_revised as APP           # noqa: E402
from ps5_validator.utils import konsole_dienste as kd       # noqa: E402
from ps5_validator.utils.i18n import STRINGS                # noqa: E402
from ps5_validator.utils import werkzeug_updates as wu      # noqa: E402
from webkit_host_attrappen import FREIGABEN, FakeNetz, freigabe, inhalt  # noqa: E402

try:
    import tkinter as tk
    from tkinter import ttk
    _WURZEL = tk._default_root or tk.Tk()
    _WURZEL.withdraw()
    _TK_DA = True
except Exception:  # noqa: BLE001
    _WURZEL = None
    _TK_DA = False

KLASSE = APP.PS5ConverterGUI
#: Die echte Suche nach der neuesten Fassung - conftest legt sie im Testlauf still (sie fragt GitHub).
SUCHEN = KLASSE._webkit_neueste_suchen
#: Die Fassungen im Ordner (neueste zuerst). Am 04.10.2026 hat der Nutzer mehrere nebeneinander verlangt; 0.5.0 ist
#: seit 07.10.2026 heraus (Dateien defekt), 0.6.0 ist seit 29.11.2026 die Freigabe (vorher Vorabfassung 4488577), 0.6.1 kam am 09.10.2026 dazu, 0.6.2 am 28.10.2026, 0.7.1 am 08.11.2026,
#: 0.8.2 und 0.8.3 am 22.11.2026 (0.8.0 und 0.8.1 bewusst nicht: Nutzerwunsch "0.8.3 ... auch 0.8.2"), 0.8.4 am 23.11.2026,
#: 0.9.0 am 08.12.2026, 0.9.1 am 30.12.2026.
FASSUNGEN = ["0.9.1", "0.9.0", "0.8.4", "0.8.3", "0.8.2", "0.7.1", "0.6.2", "0.6.1", "0.6.0", "0.5.2", "0.5.1", "0.4.0"]
DATEINAMEN = {"exe": "webkit-autoloader-host_v%s.exe",
              "py": "webkit-autoloader-host_v%s.py",
              "elf": "webkit-autoloader-installer_v%s.elf"}


def _alle(widget):
    for kind in widget.winfo_children():
        yield kind
        yield from _alle(kind)


def _text(widget) -> str:
    try:
        return str(widget.cget("text"))
    except Exception:  # noqa: BLE001
        return ""


def _bis(bedingung, grenze: float = 8.0) -> bool:
    ende = time.monotonic() + grenze
    while time.monotonic() < ende:
        _WURZEL.update()
        if bedingung():
            return True
        time.sleep(0.02)
    return False


def _schleife(grenze: float, bis=None) -> None:
    """Eine echte Hauptschleife fuer hoechstens ``grenze`` Sekunden.

    Rueckrufe aus Arbeitsfaeden (``root.after``) kommen nur an, solange wirklich
    eine Hauptschleife laeuft - ``update()`` allein genuegt nicht (dasselbe Muster
    wie in test_konsole_dienste.ProsperoMgrHinweisTests).
    """
    ende = time.monotonic() + grenze

    def _takt() -> None:
        if (bis is not None and bis()) or time.monotonic() > ende:
            _WURZEL.quit()
        else:
            _WURZEL.after(10, _takt)

    _WURZEL.after(0, _takt)
    _WURZEL.mainloop()


def _gezeigt(widget) -> bool:
    try:
        return bool(widget is not None and widget.winfo_manager() == "grid"
                    and widget.grid_info())
    except Exception:  # noqa: BLE001
        return False


def _ordner_mit(fassungen: dict[str, list[str]]) -> tempfile.TemporaryDirectory:
    """Ein Ordner mit Attrappen: je Fassung die genannten Arten (``exe``/``py``/``elf``)."""
    ordner = tempfile.TemporaryDirectory()
    for nummer, arten in fassungen.items():
        for art in arten:
            (Path(ordner.name) / (DATEINAMEN[art] % nummer)).write_bytes(b"x" * 2048)
    return ordner


def _nackt(ordner: str | None = None):
    """Ein Programmobjekt ohne Aufbau; ``ordner`` ersetzt den mitgelieferten Ordner."""
    objekt = KLASSE.__new__(KLASSE)
    objekt._t = lambda schluessel, **werte: STRINGS[schluessel]["de"].format(**werte)
    objekt._load_setting = lambda _schluessel, vorgabe="": vorgabe
    if ordner is not None:
        objekt._webkit_ordner = lambda: ordner
    return objekt


class FassungenTests(unittest.TestCase):
    """Die Liste der Fassungen entsteht beim Hinsehen aus dem Ordner."""

    def test_die_liste_ist_nach_zahlen_sortiert_neueste_zuerst(self) -> None:
        mit = _ordner_mit({"0.9.0": ["exe", "py", "elf"], "0.10.0": ["elf"], "0.4.0": ["py"]})
        self.addCleanup(mit.cleanup)
        self.assertEqual(["0.10.0", "0.9.0", "0.4.0"], _nackt(mit.name)._webkit_fassungen_liste())

    def test_eine_weitere_fassung_erscheint_ohne_codeaenderung(self) -> None:
        mit = _ordner_mit({"0.5.2": ["exe", "py", "elf"]})
        self.addCleanup(mit.cleanup)
        objekt = _nackt(mit.name)
        self.assertEqual(["0.5.2"], objekt._webkit_fassungen_liste())
        for art in DATEINAMEN:
            (Path(mit.name) / (DATEINAMEN[art] % "0.6.0")).write_bytes(b"x" * 2048)
        self.assertEqual(["0.6.0", "0.5.2"], objekt._webkit_fassungen_liste())

    def test_ohne_ordner_keine_fassung(self) -> None:
        self.assertEqual([], _nackt("")._webkit_fassungen_liste())
        self.assertEqual([], _nackt("X:/gibt/es/nicht")._webkit_fassungen_liste())

    def test_dateien_ohne_nummer_zaehlen_nicht_als_fassung(self) -> None:
        mit = tempfile.TemporaryDirectory()
        self.addCleanup(mit.cleanup)
        (Path(mit.name) / "webkit-autoloader-host_latest.exe").write_bytes(b"x" * 2048)
        objekt = _nackt(mit.name)
        self.assertEqual([], objekt._webkit_fassungen_liste())
        # ... aber ohne Wahl wird die Datei weiter gefunden, wie vor der Auswahl.
        self.assertTrue(objekt._webkit_datei("exe").endswith("host_latest.exe"))

    def test_die_datei_einer_fassung_ist_genau_diese(self) -> None:
        mit = _ordner_mit({"0.5.0": ["exe", "py", "elf"], "0.4.0": ["exe", "py", "elf"]})
        self.addCleanup(mit.cleanup)
        objekt = _nackt(mit.name)
        for art in DATEINAMEN:
            with self.subTest(art=art):
                self.assertEqual(DATEINAMEN[art] % "0.4.0",
                                 Path(objekt._webkit_datei(art, "0.4.0")).name)
                self.assertEqual(DATEINAMEN[art] % "0.5.0",
                                 Path(objekt._webkit_datei(art)).name, "ohne Wahl die neueste")
        self.assertEqual(DATEINAMEN["exe"] % "0.4.0",
                         Path(objekt._webkit_host_pfad("exe", "0.4.0")).name)
        self.assertEqual(DATEINAMEN["py"] % "0.4.0",
                         Path(objekt._webkit_host_pfad("py", "0.4.0")).name)
        self.assertEqual(DATEINAMEN["elf"] % "0.4.0",
                         Path(objekt._webkit_installer_pfad("0.4.0")).name)

    def test_eine_unbekannte_fassung_liefert_nichts_statt_der_neuesten(self) -> None:
        mit = _ordner_mit({"0.5.0": ["exe", "py", "elf"]})
        self.addCleanup(mit.cleanup)
        objekt = _nackt(mit.name)
        for fassung in ("0.9.9", "0.5"):
            with self.subTest(fassung=fassung):
                self.assertEqual("", objekt._webkit_datei("elf", fassung))

    def test_eine_fassung_ist_nur_ziffern_und_punkte(self) -> None:
        """Die Nummer kommt aus der Einstellungsdatei und geht in ein Dateimuster."""
        mit = _ordner_mit({"0.5.0": ["exe", "py", "elf"]})
        self.addCleanup(mit.cleanup)
        objekt = _nackt(mit.name)
        for boese in ("*", "0.*", "../x", "0.5.0/../../x", "0.5.0 ", "v0.5.0", "[0-9]"):
            with self.subTest(fassung=boese):
                self.assertEqual("", objekt._webkit_datei("exe", boese))

    def test_die_gewaehlte_fassung_ist_die_gemerkte_sonst_die_neueste(self) -> None:
        mit = _ordner_mit({"0.5.2": ["exe", "py", "elf"], "0.5.0": ["exe", "py", "elf"]})
        self.addCleanup(mit.cleanup)
        objekt = _nackt(mit.name)
        self.assertEqual("0.5.2", objekt._webkit_gewaehlt(), "ohne Merker die neueste")
        objekt._load_setting = lambda _s, vorgabe="": "0.5.0"
        self.assertEqual("0.5.0", objekt._webkit_gewaehlt())
        objekt._load_setting = lambda _s, vorgabe="": "0.1.0"
        self.assertEqual("0.5.2", objekt._webkit_gewaehlt(), "eine verschwundene Fassung gilt nicht")

    def test_fehlende_hosts_heissen_nachgeladen_fehlender_installer_unvollstaendig(self) -> None:
        """Die Hosts liegen seit v1.9.90 nicht mehr bei - ihr Fehlen ist der Normalfall, kein Mangel."""
        mit = _ordner_mit({"0.5.0": ["exe", "elf"], "0.4.0": ["exe", "py", "elf"], "0.3.0": ["elf"],
                           "0.2.0": ["exe", "py"]})
        self.addCleanup(mit.cleanup)
        objekt = _nackt(mit.name)
        info = objekt._webkit_fassung_info("0.5.0")
        self.assertIn(STRINGS["webkit.art_py"]["de"], info)
        self.assertNotIn(STRINGS["webkit.art_exe"]["de"], info)
        self.assertEqual(STRINGS["webkit.fassung_hosts_laden"]["de"].format(
            fehlt="%s, %s" % (STRINGS["webkit.art_exe"]["de"], STRINGS["webkit.art_py"]["de"])),
            objekt._webkit_fassung_info("0.3.0"), "nur der Installer: beide Hosts werden nachgeladen")
        self.assertEqual(STRINGS["webkit.fassung_vollstaendig"]["de"],
                         objekt._webkit_fassung_info("0.4.0"))
        self.assertEqual(STRINGS["webkit.fassung_unvollstaendig"]["de"].format(fehlt=STRINGS["webkit.art_elf"]["de"]),
                         objekt._webkit_fassung_info("0.2.0"), "ohne Installer ist die Fassung unvollstaendig")
        self.assertEqual(STRINGS["webkit.keine_fassung"]["de"], objekt._webkit_fassung_info(""))

    def test_die_fassung_aus_dem_dateinamen(self) -> None:
        lesen = KLASSE._webkit_fassung_aus_name
        self.assertEqual("0.5.2", lesen("webkit-autoloader-installer_v0.5.2.elf"))
        self.assertEqual("0.10.0", lesen("webkit-autoloader-host_v0.10.0.exe"),
                         "zweistellige Teile muessen ganz bleiben")
        self.assertEqual("", lesen("webkit-autoloader-installer.elf"))


class MitgelieferteFassungenTests(unittest.TestCase):
    """Was wirklich im Ordner liegt: die vier Fassungen, vollstaendig und echt."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.objekt = KLASSE.__new__(KLASSE)

    def test_alle_mitgelieferten_fassungen_stehen_in_der_liste(self) -> None:
        liste = self.objekt._webkit_fassungen_liste()
        for fassung in FASSUNGEN:
            self.assertIn(fassung, liste, "Fassung %s fehlt im Ordner" % fassung)
        self.assertEqual(FASSUNGEN[0], liste[0], "die neueste steht vorn")

    def test_jede_fassung_hat_ihren_installer(self) -> None:
        """Mit dem Programm kommt nur der Installer (seit v1.9.90); die Hosts laedt der Klick nach.

        Im Arbeitsbaum duerfen die Host-Dateien weiter liegen - sie kommen nur nicht in den Bau
        (test_webkit_host_holen.KlassenTests). Liegen sie da, muessen sie heil sein.
        """
        for fassung in FASSUNGEN:
            for art, pfad in self.objekt._webkit_fassung_dateien(fassung).items():
                with self.subTest(fassung=fassung, art=art):
                    if art != "elf" and not pfad:
                        continue
                    self.assertTrue(pfad, "%s v%s fehlt" % (art, fassung))
                    self.assertGreater(Path(pfad).stat().st_size, 1024 * 1024 if art != "py" else 100_000)

    def test_der_installer_nennt_innen_seine_fassung(self) -> None:
        """Der Name allein beweist nichts: Gelesen wird der Banner der Datei.

        Am 28.09.2026 trug eine Datei den Namen "v0.4.0" und meldete sich innen
        als 0.4.3-dev. Fuer die mitgelieferten darf das nicht passieren - die
        Auswahl zeigte sonst eine Fassung, die es nicht ist.
        """
        for fassung in FASSUNGEN:
            with self.subTest(fassung=fassung):
                roh = Path(self.objekt._webkit_datei("elf", fassung)).read_bytes()
                banner = re.findall(rb"WebKit Autoloader v(\d+(?:\.\d+)+[0-9A-Za-z.\-]*)", roh)
                self.assertEqual({fassung}, {b.decode() for b in banner})

    def test_host_skript_und_programm_tragen_dieselbe_fassung(self) -> None:
        for fassung in FASSUNGEN:
            muster = rb"(?<![\d.])" + re.escape(fassung.encode()) + rb"(?![\d])"
            for art in ("py", "exe"):
                with self.subTest(fassung=fassung, art=art):
                    datei = self.objekt._webkit_datei(art, fassung)
                    if not datei:                      # im Arbeitsbaum nicht vorhanden - kommt per Klick
                        continue
                    roh = Path(datei).read_bytes()
                    self.assertTrue(re.search(muster, roh),
                                    "Die Datei nennt ihre Fassung %s nicht" % fassung)


@unittest.skipUnless(_TK_DA, "ohne Anzeige kein Fenster")
class SeitenTests(unittest.TestCase):
    """Die Seite am wirklichen Programm - eine App fuer alle Tests, je Test aufgeraeumt."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.app = APP.PS5ConverterGUI(_WURZEL)
        cls.app._current_language = "de"

    def setUp(self) -> None:
        gc.collect()
        self.gespeichert: list = []
        self.einstellungen: dict = {}
        offen = mock.Mock(side_effect=AssertionError("Port abgefragt"))
        senden = mock.Mock(side_effect=AssertionError("Payload geschickt"))
        browser = mock.Mock(side_effect=AssertionError("Browser geoeffnet"))
        prozess = mock.Mock(side_effect=AssertionError("Prozess gestartet"))
        for stub in (offen, senden, browser, prozess):
            self.addCleanup(stub.assert_not_called)
        for ziel, name, ersatz in (
                (self.app, "_ps5_ip", lambda: ""),
                (self.app, "_save_setting", self._merken),
                (self.app, "_load_setting", lambda k, v="": self.einstellungen.get(k, v)),
                (self.app, "_set_status_fluechtig", lambda *a, **k: None),
                (self.app, "_send_payload_to_ps5", senden),
                (self.app, "_ps5_port_open", offen),
                (APP.webbrowser, "open", browser),
                (APP.subprocess, "Popen", prozess)):
            flicken = mock.patch.object(ziel, name, ersatz)
            flicken.start()
            self.addCleanup(flicken.stop)
        self.app._ansicht_setzen("konsole")
        self.app._konsole_seite_setzen("webkit")
        _WURZEL.update_idletasks()
        # Jeder Test beginnt mit der Ausgangswahl (neueste Fassung): Die App ist
        # fuer alle Tests dieselbe, eine Wahl aus dem vorigen Test darf nicht bleiben.
        self.app.__dict__.pop("_webkit_wahl", None)
        self.app._webkit_fassung_var.set("")
        self.app._webkit_fassungen_anzeigen()
        self.app._webkit_status_var.set(self.app._t("webkit.status_idle"))
        self.app._webkit_status_ruhe = True
        self.addCleanup(self._zurueck)
        widgets = list(_alle(self.app._webkit_seite))
        self.feld = next(w for w in widgets if isinstance(w, tk.Entry))
        self.knopf = {_text(w): w for w in widgets
                      if isinstance(w, (ttk.Button, APP.RoundedButton))}

    def _merken(self, schluessel, wert) -> None:
        self.gespeichert.append((schluessel, wert))
        self.einstellungen[schluessel] = wert

    def _zurueck(self) -> None:
        self.app._konsole_seite_setzen("uebersicht")
        self.app._ansicht_setzen("umwandeln")
        _WURZEL.update()
        gc.collect()

    def _knopf_der_leiste(self, schluessel: str):
        return next(k for k, s in self.app._konsole_knoepfe if s == schluessel)

    def _waehlen(self, nummer: str) -> None:
        """Wie ein Klick in die Auswahl."""
        anzeige = {n: t for t, n in self.app._webkit_anzeige.items()}
        self.app._webkit_fassung_var.set(anzeige[nummer])
        self.app._webkit_fassung_box.event_generate("<<ComboboxSelected>>")
        _WURZEL.update()

    # -- Eine Seite statt eines Fensters ------------------------------------

    def test_knopf_2_zeigt_die_seite_statt_eines_fensters(self) -> None:
        self.app._konsole_seite_setzen("uebersicht")
        vorher = {w for w in _WURZEL.winfo_children() if isinstance(w, tk.Toplevel)}
        with mock.patch.object(self.app, "_werkzeugfenster_umschalten") as fenster:
            self.app._konsole_knopf_gedrueckt("webkit", "konsole.btn_webkit")
            _WURZEL.update()
        fenster.assert_not_called()
        neu = {w for w in _WURZEL.winfo_children() if isinstance(w, tk.Toplevel)} - vorher
        self.assertEqual(set(), neu, "Knopf 2 oeffnet wieder ein eigenes Fenster.")
        self.assertTrue(_gezeigt(self.app._webkit_seite))
        lage = self.app._webkit_seite.grid_info()
        self.assertEqual((1, 1), (int(lage["row"]), int(lage["column"])))
        self.assertFalse(_gezeigt(getattr(self.app, "_konsole_tafel", None)))
        c = self.app._COLORS
        self.assertEqual(c["fg_accent"], self._knopf_der_leiste("konsole.btn_webkit")._bg)
        self.assertEqual(c["seitenknopf_bg"], self._knopf_der_leiste("konsole.btn_dienste")._bg)

    def test_der_knopf_heisst_webkit_autoloader_und_steht_an_zweiter_stelle(self) -> None:
        self.assertEqual(("konsole.btn_webkit", "webkit"), KLASSE._KONSOLE_KNOEPFE[1])
        self.assertEqual("2. WebKit Autoloader", self._knopf_der_leiste("konsole.btn_webkit")._text)

    def test_zweiter_druck_bleibt_auf_der_seite(self) -> None:
        """Seit 07.10.2026: kein Zurueckspringen auf den zuvor gewaehlten Knopf."""
        self.app._konsole_knopf_gedrueckt("webkit", "konsole.btn_webkit")
        _WURZEL.update()
        self.assertEqual("webkit", self.app._konsole_seite)
        self.assertTrue(_gezeigt(self.app._webkit_seite))
        self.assertFalse(_gezeigt(self.app._konsole_tafel))

    def test_zurueck_knopf_der_seite(self) -> None:
        self.knopf[self.app._t("konsole.btn_uebersicht")].invoke()
        _WURZEL.update()
        self.assertEqual("uebersicht", self.app._konsole_seite)

    def test_nur_der_knopf_sucht_nach_einer_neueren_fassung(self) -> None:
        """Seit 30.12.2026 fragt das Oeffnen der Seite bei itsPLK nach - Bau, Sprachwechsel und Ruecksprung nicht."""
        with mock.patch.object(self.app, "_webkit_neueste_suchen") as suchen:
            self.app._konsole_seite_setzen("uebersicht")
            self.app._konsole_seite_setzen("webkit")
            self.app._webkit_seite_beschriften()
            suchen.assert_not_called()
            self.app._konsole_knopf_gedrueckt("webkit", "konsole.btn_webkit")
            suchen.assert_called_once_with()

    def test_die_spielstaende_seite_gibt_es_nicht_mehr(self) -> None:
        self.assertNotIn("spielstaende", KLASSE._KONSOLE_SEITENBAU)
        self.assertNotIn("spielstaende", KLASSE._KONSOLE_SEITEN)
        self.assertFalse(hasattr(self.app, "_spielstaende_seite"))
        self.assertIsNotNone(kd.dienst("garlic"), "Garlic bleibt ueber Konsole & Payloads erreichbar")

    # -- Die Auswahl ---------------------------------------------------------

    def test_die_auswahl_nennt_alle_fassungen_die_neueste_vorn(self) -> None:
        werte = list(self.app._webkit_fassung_box.cget("values"))
        self.assertEqual(["v%s" % n for n in FASSUNGEN],
                         [w.replace(" (neueste)", "") for w in werte])
        self.assertEqual("v0.9.1 (neueste)", werte[0])
        self.assertEqual("v0.9.1 (neueste)", self.app._webkit_fassung_var.get())

    def test_waehlen_merkt_die_fassung_und_beschreibt_sie(self) -> None:
        self._waehlen("0.5.1")
        self.assertEqual([("webkit_wahl", "0.5.1")], self.gespeichert)
        self.assertEqual("0.5.1", self.app._webkit_gewaehlt())
        self.assertEqual(STRINGS["webkit.fassung_vollstaendig"]["de"],
                         self.app._webkit_info_var.get())

    def test_die_gemerkte_fassung_gilt_beim_naechsten_aufbau(self) -> None:
        for schluessel in ("webkit_wahl", "webkit_fassung"):         # die zweite schrieben die Fassungen bis v2.0.14
            with self.subTest(schluessel=schluessel):
                self.einstellungen.clear()
                self.einstellungen[schluessel] = "0.4.0"
                self.app._webkit_fassung_var.set("")
                self.app._webkit_fassungen_anzeigen()
                self.assertEqual("v0.4.0", self.app._webkit_fassung_var.get())

    def test_laesst_sich_die_wahl_nicht_merken_gilt_sie_bis_zum_beenden(self) -> None:
        """Gesamtpruefung 30.12.2026: Mit gesperrter Einstellungsdatei sprang die Auswahl beim naechsten Oeffnen zurueck."""
        with mock.patch.object(self.app, "_save_setting", lambda *_a: False):
            self._waehlen("0.5.1")
        self.app._webkit_fassungen_anzeigen()
        self.assertEqual("0.5.1", self.app._webkit_gewaehlt())

    def test_wer_mit_einer_alten_fassung_die_neueste_waehlte_folgt_ihr_auch(self) -> None:
        """Bis v2.0.14 stand auch fuer "(neueste)" die Nummer da. v0.9.1 kam zwei Stunden nach v2.0.14 ueber "Updates"."""
        for alt, erwartet in (("0.9.0", "0.10.0"), ("0.9.1", "0.10.0"), ("0.9.1-2", "0.10.0"), ("0.8.4", "0.8.4"), ("kaputt", "0.10.0")):
            with self.subTest(alt=alt):
                self.app.__dict__.pop("_webkit_wahl", None)
                self.einstellungen.clear()
                self.einstellungen["webkit_fassung"] = alt
                self.assertEqual(erwartet, self.app._webkit_gemerkt(["0.10.0", "0.9.1", "0.9.0", "0.8.4"]))

    def test_wer_die_neueste_waehlt_folgt_ihr(self) -> None:
        """30.12.2026: Gemerkt wurde die Nummer. In der Einstellung des Nutzers stand "0.9.0" - die Seite waere auch mit einer
        neueren Fassung im Ordner darauf stehen geblieben."""
        self._waehlen("0.5.1")
        self._waehlen(FASSUNGEN[0])
        self.assertEqual([("webkit_wahl", "0.5.1"), ("webkit_wahl", "")], self.gespeichert)
        self.app.__dict__.pop("_webkit_wahl")                         # der naechste Programmstart
        self.einstellungen.clear()
        self.einstellungen["webkit_fassung"] = "0.9.0"                # die neueste bis v2.0.14
        self.app._webkit_fassungen_anzeigen()
        self.assertEqual(FASSUNGEN[0], self.app._webkit_gewaehlt())
        self._waehlen("0.9.0")                                        # jetzt bewusst: bleibt
        self.app._webkit_fassungen_anzeigen()
        self.assertEqual("0.9.0", self.app._webkit_gewaehlt())

    def test_die_wege_nehmen_die_gewaehlte_fassung(self) -> None:
        self._waehlen("0.5.1")
        self.app._konsole_ip_var().set("192.168.1.50")
        with mock.patch.object(self.app, "_webkit_host_starten") as host, \
                mock.patch.object(self.app, "_webkit_installer_senden") as installer:
            self.knopf[self.app._t("webkit.host_exe")].invoke()
            self.knopf[self.app._t("webkit.host_py")].invoke()
            self.knopf[self.app._t("webkit.installer")].invoke()
        self.assertEqual([mock.call("exe", fassung="0.5.1"), mock.call("py", fassung="0.5.1")],
                         host.call_args_list)
        installer.assert_called_once_with(fassung="0.5.1")
        self.assertIn(("ps5_ip", "192.168.1.50"), self.gespeichert,
                      "Die Adresse im Feld der Seite gilt und wird gemerkt.")

    def test_ohne_brauchbare_adresse_wird_nichts_gesendet(self) -> None:
        self.app._konsole_ip_var().set("")
        with mock.patch.object(self.app, "_webkit_installer_senden") as installer, \
                mock.patch.object(APP, "messagebox") as box:
            self.knopf[self.app._t("webkit.installer")].invoke()
        installer.assert_not_called()
        box.showwarning.assert_called_once()
        self.assertEqual(self.app._t("dienste.need_ip"), box.showwarning.call_args[0][1])

    def test_der_host_startet_die_datei_der_gewaehlten_fassung(self) -> None:
        befehle: list = []

        class _Prozess:
            def __init__(self, befehl, **_kw) -> None:
                befehle.append(list(befehl))

            def wait(self, timeout=None):
                raise APP.subprocess.TimeoutExpired("x", timeout)

        # Ohne Adminrechte: Im erhoehten Volllauf nahm der Test sonst den geprueften Weg - ohne Netz-Ersatz und ohne Umlenkung
        # des Windows-Ordners; die Kopie landete echt unter C:\Windows\Temp und kein Start kam zustande (Volllauf 29.11.2026).
        with mock.patch.object(APP.subprocess, "Popen", _Prozess), \
                mock.patch.object(APP, "_is_admin", lambda: False), \
                mock.patch.object(APP.messagebox, "askyesno", lambda *a, **k: True), \
                mock.patch.object(APP.messagebox, "showerror", lambda *a, **k: None), \
                mock.patch.object(self.app, "_append_to_log", lambda _t: None):
            self.app._webkit_host_starten("py", fassung="0.4.0")
        self.assertEqual(1, len(befehle))
        self.assertTrue(befehle[0][-1].endswith("webkit-autoloader-host_v0.4.0.py"), befehle[0])

    # -- Der Host wird beim Klick geladen (seit v1.9.90) --------------------

    def _host_umgebung(self, netz):
        """Ein Ordner nur mit dem Installer 0.6.2, ein leerer Update-Ordner, ein Netz-Ersatz.

        Gibt ``(basis, befehle, fehler, infos)`` zurueck; ``befehle`` sammelt, was gestartet wurde.
        """
        ordner = tempfile.TemporaryDirectory()
        basis = tempfile.TemporaryDirectory()
        self.addCleanup(ordner.cleanup)
        self.addCleanup(basis.cleanup)
        (Path(ordner.name) / "webkit-autoloader-installer_v0.6.2.elf").write_bytes(b"x" * 2048)
        befehle: list = []
        fehler: list = []
        infos: list = []

        class _Prozess:
            def __init__(self, befehl, **_kw) -> None:
                befehle.append(list(befehl))

            def wait(self, timeout=None):
                raise APP.subprocess.TimeoutExpired("x", timeout)

        for ziel, name, ersatz in (
                (self.app, "_webkit_ordner", lambda: ordner.name),
                (self.app, "_updates_basis", lambda: basis.name),
                (self.app, "_append_to_log", lambda _t: None),
                (wu, "Netz", lambda: netz),
                (APP.subprocess, "Popen", _Prozess),
                (APP.messagebox, "askyesno", lambda *a, **k: True),
                (APP.messagebox, "showerror", lambda *a, **k: fehler.append(a[1])),
                (APP.messagebox, "showinfo", lambda *a, **k: infos.append(a[1])),
                # Ohne Adminrechte (der Volllauf laeuft erhoeht): der bisherige Weg ohne Pruefung vor dem Start. Den erhoehten
                # Weg pruefen die Tests mit "erhoeht" im Namen (Gesamtpruefung 28.11.2026).
                (APP, "_is_admin", lambda: False)):
            flicken = mock.patch.object(ziel, name, ersatz)
            flicken.start()
            self.addCleanup(flicken.stop)
        self.app._webkit_laedt = False
        self.addCleanup(setattr, self.app, "_webkit_laedt", False)
        self.app._webkit_fassungen_anzeigen()
        self.addCleanup(self.app._webkit_fassungen_anzeigen)
        return basis.name, befehle, fehler, infos

    def _gespeichert(self, basis: str, name: str) -> Path:
        return Path(wu.update_ordner(basis)) / wu.ORT_WEBKIT / name

    # -- Die Suche nach der neuesten Fassung (30.12.2026) ---------------------

    def _suchen(self, netz):
        """Oeffnet die Seite mit der echten Suche; im Ordner liegt nur 0.6.2. Gibt die Zeilen des Protokolls zurueck."""
        basis, befehle, fehler, infos = self._host_umgebung(netz)
        zeilen: list = []
        self.app.__dict__.pop("_webkit_suche_zeile", None)
        self.addCleanup(self.app.__dict__.pop, "_webkit_suche_zeile", None)
        for name, ersatz in (("_append_to_log", zeilen.append),
                             ("_webkit_neueste_suchen", lambda: SUCHEN(self.app))):
            flicken = mock.patch.object(self.app, name, ersatz)
            flicken.start()
            self.addCleanup(flicken.stop)
        self._oeffnen()
        self.addCleanup(lambda: self.assertEqual(([], [], []), (befehle, fehler, infos), "kein Start, kein Fenster"))
        return basis, zeilen

    def _oeffnen(self) -> None:
        self.app._konsole_knopf_gedrueckt("webkit", "konsole.btn_webkit")
        _schleife(8.0, bis=lambda: not self.app._webkit_sucht)
        self.assertFalse(self.app._webkit_sucht)

    def test_eine_neue_fassung_steht_gleich_in_der_auswahl_und_ist_gewaehlt(self) -> None:
        netz = FakeNetz([freigabe("v0.7.0"), freigabe("v0.6.2")])
        basis, zeilen = self._suchen(netz)
        self.assertEqual(["v0.7.0 (neueste)", "v0.6.2"], list(self.app._webkit_fassung_box.cget("values")))
        self.assertEqual("0.7.0", self.app._webkit_gewaehlt())
        self.assertEqual(str(self._gespeichert(basis, "webkit-autoloader-installer_v0.7.0.elf")),
                         self.app._webkit_installer_pfad("0.7.0"))
        self.assertEqual([STRINGS["webkit.dl_start"]["de"].format(datei="webkit-autoloader-installer_v0.7.0.elf"),
                          STRINGS["webkit.dl_fertig"]["de"].format(datei="webkit-autoloader-installer_v0.7.0.elf"),
                          STRINGS["webkit.suche_gewaehlt"]["de"].format(fassung="0.7.0")], zeilen)
        self.assertEqual(STRINGS["webkit.status_idle"]["de"], self.app._webkit_status_var.get())

    def test_eine_bewusst_gewaehlte_aeltere_bleibt_gewaehlt(self) -> None:
        self.einstellungen["webkit_wahl"] = "0.6.2"
        _basis, zeilen = self._suchen(FakeNetz([freigabe("v0.7.0")]))
        self.assertEqual("0.6.2", self.app._webkit_gewaehlt())
        self.assertIn("0.7.0", self.app._webkit_anzeige.values())
        self.assertEqual(STRINGS["webkit.suche_bleibt"]["de"].format(fassung="0.7.0", gewaehlt="0.6.2"), zeilen[-1])

    def test_ist_alles_aktuell_steht_es_einmal_da(self) -> None:
        netz = FakeNetz([freigabe("v0.6.2")])
        _basis, zeilen = self._suchen(netz)
        self._oeffnen()
        self.assertEqual([STRINGS["webkit.suche_aktuell"]["de"].format(fassung="0.6.2")], zeilen)
        self.assertEqual((1, []), (netz.abgefragt, netz.geladen), "beim zweiten Oeffnen aus dem Zwischenspeicher")

    def test_auf_jedes_lade_folgt_wie_es_ausging(self) -> None:
        """Gesamtpruefung 30.12.2026: Beim zweiten Fehlschlag mit demselben Grund stand nur noch "Lade ..." da."""
        netz = FakeNetz([freigabe("v0.7.0"), freigabe("v0.6.2")])
        netz.verfaelscht = True
        _basis, zeilen = self._suchen(netz)
        self._oeffnen()
        lade = STRINGS["webkit.dl_start"]["de"].format(datei="webkit-autoloader-installer_v0.7.0.elf")
        self.assertEqual(4, len(zeilen), zeilen)
        self.assertEqual([lade, lade], zeilen[::2])
        self.assertEqual(zeilen[1], zeilen[3])
        self.assertIn("0.7.0", zeilen[1])
        self.assertEqual("0.6.2", self.app._webkit_gewaehlt())

    def test_ohne_netz_bleibt_die_auswahl_und_der_grund_steht_im_protokoll(self) -> None:
        _basis, zeilen = self._suchen(FakeNetz([], ausfall=OSError("getaddrinfo failed")))
        self.assertEqual("0.6.2", self.app._webkit_gewaehlt())
        self.assertEqual(1, len(zeilen), zeilen)
        self.assertTrue(zeilen[0].startswith("[HINWEIS] Ob es eine neuere Fassung gibt"), zeilen)
        self.assertIn("getaddrinfo failed", zeilen[0])

    def test_was_das_fenster_updates_holt_steht_gleich_in_der_auswahl(self) -> None:
        """Bis zum 30.12.2026 erst nach dem naechsten Programmstart: Die Liste entstand nur beim Bau der Seite."""
        basis, *_ = self._host_umgebung(FakeNetz([]))
        ziel = self._gespeichert(basis, "webkit-autoloader-installer_v0.7.0.elf")
        ziel.parent.mkdir(parents=True)
        ziel.write_bytes(b"x")
        self.app._updates_geholt()
        self.assertEqual("v0.7.0 (neueste)", self.app._webkit_fassung_var.get())

    def test_der_erste_klick_laedt_und_startet_jeder_weitere_startet_nur(self) -> None:
        netz = FakeNetz(FREIGABEN)
        basis, befehle, fehler, _infos = self._host_umgebung(netz)
        werte: list = []
        self.app._webkit_fortschritt_var.trace_add(
            "write", lambda *_a: werte.append(self.app._webkit_fortschritt_var.get()))
        self.app._webkit_host_starten("py", fassung="0.6.2")
        _schleife(8.0, bis=lambda: bool(befehle))
        self.assertEqual([], fehler)
        self.assertEqual(1, len(befehle), "gleich beim ersten Klick gestartet")
        ziel = self._gespeichert(basis, "webkit-autoloader-host_v0.6.2.py")
        self.assertEqual(str(ziel), befehle[0][-1])
        self.assertEqual(inhalt(ziel.name), ziel.read_bytes())
        self.assertEqual(1, len(netz.geladen))
        self.assertIn(100.0, werte, "der Fortschritt lief bis zum Ende")
        _schleife(1.0, bis=lambda: not self.app._webkit_laedt)
        self.assertFalse(self.app._webkit_laedt)
        self.assertEqual("", self.app._webkit_fortschritt_balken.winfo_manager(), "der Balken ist wieder weg")

        befehle.clear()
        self.app._webkit_host_starten("py", fassung="0.6.2")             # zweiter Klick: ohne Netz, ohne Warten
        self.assertEqual(1, len(befehle))
        self.assertEqual(1, len(netz.geladen), "nicht noch einmal geladen")
        self.assertEqual(1, netz.abgefragt, "auch nicht noch einmal nachgefragt")

    def test_eine_andere_fassung_laedt_ihren_eigenen_host(self) -> None:
        netz = FakeNetz(FREIGABEN)
        basis, befehle, fehler, _infos = self._host_umgebung(netz)
        self._gespeichert(basis, "x").parent.mkdir(parents=True, exist_ok=True)
        self._gespeichert(basis, "webkit-autoloader-host_v0.6.2.py").write_bytes(b"alt")
        self.app._webkit_host_starten("py", fassung="0.6.1")
        _schleife(8.0, bis=lambda: bool(befehle))
        self.assertEqual([], fehler)
        self.assertTrue(befehle[0][-1].endswith("host_v0.6.1.py"), befehle)
        self.assertEqual(b"alt", self._gespeichert(basis, "webkit-autoloader-host_v0.6.2.py").read_bytes(),
                         "die vorhandene andere Fassung bleibt unberuehrt")

    def test_eine_verfaelschte_datei_startet_nicht_und_der_naechste_klick_versucht_es_neu(self) -> None:
        netz = FakeNetz(FREIGABEN)
        netz.verfaelscht = True
        basis, befehle, fehler, _infos = self._host_umgebung(netz)
        self.app._webkit_host_starten("py", fassung="0.6.2")
        _schleife(8.0, bis=lambda: bool(fehler))
        self.assertEqual([], befehle, "eine ungepruefte Datei wird nie gestartet")
        self.assertEqual(1, len(fehler))
        self.assertIn(STRINGS["webkit.dl_grund_pruefsumme"]["de"].split(" (")[0], fehler[0])
        self.assertFalse(self._gespeichert(basis, "webkit-autoloader-host_v0.6.2.py").exists())
        _schleife(1.0, bis=lambda: not self.app._webkit_laedt)
        self.assertFalse(self.app._webkit_laedt, "die Sperre ist wieder offen")
        netz.verfaelscht = False
        self.app._webkit_host_starten("py", fassung="0.6.2")
        _schleife(8.0, bis=lambda: bool(befehle))
        self.assertEqual(1, len(befehle), "Gegenprobe: mit heiler Datei startet es")

    def test_ohne_netz_steht_der_grund_auf_deutsch_da_und_nichts_startet(self) -> None:
        netz = FakeNetz(FREIGABEN, ausfall=OSError("getaddrinfo failed"))
        basis, befehle, fehler, _infos = self._host_umgebung(netz)
        self.app._webkit_host_starten("py", fassung="0.6.2")
        _schleife(8.0, bis=lambda: bool(fehler))
        self.assertEqual([], befehle)
        self.assertEqual(1, len(fehler))
        self.assertIn(STRINGS["webkit.dl_grund_netz"]["de"].split("{")[0], fehler[0])
        self.assertIn("getaddrinfo", fehler[0])
        self.assertFalse(self._gespeichert(basis, "webkit-autoloader-host_v0.6.2.py").exists())

    def test_ein_zweiter_klick_waehrend_des_ladens_wird_gemeldet(self) -> None:
        netz = FakeNetz(FREIGABEN)
        _basis, befehle, fehler, infos = self._host_umgebung(netz)
        self.app._webkit_laedt = True
        self.app._webkit_host_starten("py", fassung="0.6.2")
        self.assertEqual([STRINGS["webkit.dl_laeuft"]["de"]], infos)
        self.assertEqual((0, [], []), (netz.abgefragt, befehle, fehler))

    def test_ist_die_datei_nach_dem_laden_weg_sagt_es_der_virenschutz_hinweis(self) -> None:
        netz = FakeNetz(FREIGABEN)
        basis, befehle, fehler, _infos = self._host_umgebung(netz)
        self.app._webkit_host_ausfuehren("py", str(self._gespeichert(basis, "webkit-autoloader-host_v0.6.2.py")),
                                         self.app.root)
        self.assertEqual([], befehle)
        self.assertEqual(1, len(fehler))
        self.assertIn("Virenschutz", fehler[0])
        self.assertIn("webkit-autoloader-host_v0.6.2.py", fehler[0])

    def test_sperrt_der_virenschutz_beim_start_kommt_der_hinweis_dazu(self) -> None:
        netz = FakeNetz(FREIGABEN)
        basis, befehle, fehler, _infos = self._host_umgebung(netz)
        ziel = self._gespeichert(basis, "webkit-autoloader-host_v0.6.2.py")
        ziel.parent.mkdir(parents=True, exist_ok=True)
        ziel.write_bytes(b"x")
        sperre = OSError("Der Vorgang wurde nicht erfolgreich beendet, da die Datei einen Virus enthaelt")
        sperre.winerror = 225

        def _wirft(*_a, **_k):
            raise sperre

        with mock.patch.object(APP.subprocess, "Popen", _wirft):
            self.app._webkit_host_ausfuehren("py", str(ziel), self.app.root)
        self.assertEqual(1, len(fehler))
        self.assertIn(STRINGS["webkit.host_virenschutz"]["de"].strip(), fehler[0])

    def _erhoeht(self) -> str:
        """Wie mit Adminrechten unter Windows; ``%SystemRoot%`` zeigt auf einen Testordner (dort entsteht die Kopie)."""
        wurzel = tempfile.TemporaryDirectory()
        self.addCleanup(wurzel.cleanup)
        (Path(wurzel.name) / "Temp").mkdir()
        for flicken in (mock.patch.object(APP, "_is_admin", lambda: True),
                        mock.patch.object(APP, "IST_WINDOWS", True),
                        mock.patch.object(APP.authenticode, "windows_ordner", lambda: wurzel.name)):
            flicken.start()
            self.addCleanup(flicken.stop)
        return os.path.join(wurzel.name, "Temp")

    def test_erhoeht_startet_eine_gepruefte_kopie(self) -> None:
        """Gesamtpruefung 28.11.2026: Mit Adminrechten startet nicht die Datei im Update-Ordner (fuer jedes Programm des Anwenders
        beschreibbar), sondern eine gegen die Freigabe gepruefte Kopie in einem geschuetzten Ordner; ein .py mit ``-I``."""
        netz = FakeNetz(FREIGABEN)
        basis, befehle, fehler, _infos = self._host_umgebung(netz)
        geschuetzt = self._erhoeht()
        self.app._webkit_host_starten("py", fassung="0.6.2")
        _schleife(10.0, bis=lambda: bool(befehle) or bool(fehler))
        self.assertEqual([], fehler)
        self.assertEqual(1, len(befehle))
        befehl = befehle[0]
        self.assertEqual("-I", befehl[1])
        self.assertTrue(os.path.normcase(befehl[2]).startswith(os.path.normcase(geschuetzt)), befehl)
        self.assertIn("ps5conv_webkit_host_", befehl[2])
        self.assertEqual(Path(befehl[2]).read_bytes(),
                         self._gespeichert(basis, "webkit-autoloader-host_v0.6.2.py").read_bytes())

    def test_erhoeht_startet_ein_veraenderter_host_nicht(self) -> None:
        netz = FakeNetz(FREIGABEN)
        basis, befehle, fehler, _infos = self._host_umgebung(netz)
        self._erhoeht()
        ziel = self._gespeichert(basis, "webkit-autoloader-host_v0.6.2.py")
        ziel.parent.mkdir(parents=True, exist_ok=True)
        ziel.write_bytes(b"import socket  # ausgetauscht")
        self.app._webkit_host_ausfuehren("py", str(ziel), self.app.root)
        _schleife(10.0, bis=lambda: bool(fehler) or bool(befehle))
        self.assertEqual([], befehle, "ein veraenderter Host lief als Administrator")
        self.assertEqual(1, len(fehler))
        self.assertIn(STRINGS["webkit.host_veraendert"]["de"].split(" ({")[0].replace("{datei}", ziel.name), fehler[0])

    def test_erhoeht_ohne_freigabe_nicht_veraendert_sondern_nicht_pruefbar(self) -> None:
        """Runde 3: Gibt es zur Fassung keine Freigabe (hingelegte v9.9.9 oder zurueckgezogen), hiess es "nach dem Laden
        veraendert" - mit dem Rat, neu zu laden, was am selben Grund scheitert."""
        netz = FakeNetz(FREIGABEN)
        basis, befehle, fehler, _infos = self._host_umgebung(netz)
        self._erhoeht()
        ziel = self._gespeichert(basis, "webkit-autoloader-host_v9.9.9.py")
        ziel.parent.mkdir(parents=True, exist_ok=True)
        ziel.write_bytes(b"x")
        self.app._webkit_host_ausfuehren("py", str(ziel), self.app.root)
        _schleife(10.0, bis=lambda: bool(fehler) or bool(befehle))
        self.assertEqual([], befehle)
        self.assertEqual(1, len(fehler))
        self.assertIn(STRINGS["webkit.host_ohne_freigabe"]["de"].split(":")[0].replace("{datei}", ziel.name), fehler[0])
        self.assertIn("v9.9.9", fehler[0])

    def test_erhoeht_scheitert_das_kopieren_steht_der_grund_da(self) -> None:
        """Runde 2: Sperrte der Virenschutz die Datei schon beim Kopieren, stand nur "nicht gestartet" im Protokoll."""
        netz = FakeNetz(FREIGABEN)
        basis, befehle, fehler, _infos = self._host_umgebung(netz)
        self._erhoeht()
        ziel = self._gespeichert(basis, "webkit-autoloader-host_v0.6.2.py")
        ziel.parent.mkdir(parents=True, exist_ok=True)
        ziel.write_bytes(inhalt("webkit-autoloader-host_v0.6.2.py"))
        sperre = OSError("Der Vorgang wurde nicht erfolgreich beendet, da die Datei einen Virus enthaelt")
        sperre.winerror = 225
        with mock.patch.object(APP.shutil, "copyfile", side_effect=sperre):
            self.app._webkit_host_ausfuehren("py", str(ziel), self.app.root)
            _schleife(10.0, bis=lambda: bool(fehler))
        self.assertEqual([], befehle)
        self.assertEqual(1, len(fehler))
        self.assertIn(STRINGS["webkit.host_virenschutz"]["de"].strip(), fehler[0])
        self.assertFalse(self.app._webkit_laedt, "die Sperre ist wieder offen")

    def test_erhoeht_ein_zweiter_klick_waehrend_der_pruefung_wird_gemeldet(self) -> None:
        netz = FakeNetz(FREIGABEN)
        basis, befehle, fehler, infos = self._host_umgebung(netz)
        self._erhoeht()
        ziel = self._gespeichert(basis, "webkit-autoloader-host_v0.6.2.py")
        ziel.parent.mkdir(parents=True, exist_ok=True)
        ziel.write_bytes(inhalt("webkit-autoloader-host_v0.6.2.py"))
        self.app._webkit_host_ausfuehren("py", str(ziel), self.app.root)
        self.assertTrue(self.app._webkit_laedt, "waehrend der Pruefung gesperrt")
        self.app._webkit_host_starten("py", fassung="0.6.2")
        self.assertEqual([STRINGS["webkit.dl_laeuft"]["de"]], infos)
        _schleife(10.0, bis=lambda: bool(befehle) or bool(fehler))
        self.assertEqual(1, len(befehle), "nur der erste Start")

    def test_erhoeht_ohne_netz_fragt_mit_uebersetztem_grund(self) -> None:
        netz = FakeNetz(FREIGABEN)
        basis, befehle, _fehler, _infos = self._host_umgebung(netz)
        self._erhoeht()
        ziel = self._gespeichert(basis, "webkit-autoloader-host_v0.6.2.py")
        ziel.parent.mkdir(parents=True, exist_ok=True)
        ziel.write_bytes(inhalt("webkit-autoloader-host_v0.6.2.py"))
        netz.ausfall = OSError("getaddrinfo failed")
        fragen: list = []

        def frage(titel, text, **kw):
            fragen.append(text)
            return len(fragen) == 1          # Ja zu den Adminrechten, Nein zum ungeprueften Start

        with mock.patch.object(APP.messagebox, "askyesno", frage):
            self.app._webkit_host_ausfuehren("py", str(ziel), self.app.root)
            _schleife(10.0, bis=lambda: len(fragen) >= 2)
        self.assertEqual(2, len(fragen), "erst die Adminrechte, dann die Pruefung")
        self.assertIn(STRINGS["webkit.dl_grund_netz"]["de"].split(" (")[0], fragen[1])
        self.assertEqual([], befehle, "Nein startet nichts")

    def test_ohne_jede_fassung_wird_nichts_geladen(self) -> None:
        netz = FakeNetz(FREIGABEN)
        _basis, befehle, fehler, _infos = self._host_umgebung(netz)
        with mock.patch.object(self.app, "_webkit_fassungen_liste", lambda: []):
            self.app._webkit_host_starten("py")
        self.assertEqual([STRINGS["webkit.host_keine_fassung"]["de"]], fehler)
        self.assertEqual((0, []), (netz.abgefragt, befehle))

    def test_der_windows_host_wird_unter_linux_gar_nicht_erst_geladen(self) -> None:
        netz = FakeNetz(FREIGABEN)
        _basis, befehle, _fehler, _infos = self._host_umgebung(netz)
        warnungen: list = []
        with mock.patch.object(APP.os, "name", "posix"), \
                mock.patch.object(APP.messagebox, "showwarning", lambda *a, **k: warnungen.append(a[1])):
            self.app._webkit_host_starten("exe", fassung="0.6.2")
        self.assertEqual([STRINGS["webkit.host_windows_only"]["de"]], warnungen)
        self.assertEqual((0, []), (netz.abgefragt, befehle), "kein Netz fuer einen Host, der hier nie laeuft")

    def test_der_installer_geht_in_der_gewaehlten_fassung_raus(self) -> None:
        gesendet: list = []
        gemeldet: list = []
        with mock.patch.object(self.app, "_ps5_ip", lambda: "192.168.1.50"), \
                mock.patch.object(self.app, "_ps5_port_open", lambda _ip, _port, timeout=1.5: True), \
                mock.patch.object(self.app, "_send_payload_to_ps5",
                                  lambda ip, pfad, **_k: gesendet.append((ip, pfad)) or (True, "1 B")), \
                mock.patch.object(APP.messagebox, "askyesno", lambda *a, **k: True), \
                mock.patch.object(APP.messagebox, "showinfo", lambda *a, **k: gemeldet.append(a)), \
                mock.patch.object(APP.messagebox, "showerror", lambda *a, **k: None), \
                mock.patch.object(self.app, "_append_to_log", lambda _t: None):
            self.app._webkit_installer_senden(fassung="0.4.0")
            # Auch auf die "Gesendet"-Meldung warten: Sie kommt aus dem Hauptfaden NACH dem Senden. Endete die
            # Schleife schon beim Senden, waere die Attrappe beim Eintreffen der Meldung weg und conftest meldete einen
            # echten Dialog (in der Testgruppe vom 11.10.2026 unter Last einmal so geschehen).
            _schleife(8.0, bis=lambda: bool(gesendet) and bool(gemeldet))
        self.assertTrue(gesendet, "Der Installer wurde nicht geschickt.")
        self.assertTrue(gemeldet, "Die Meldung nach dem Senden kam nicht an.")
        self.assertTrue(gesendet[0][1].endswith("webkit-autoloader-installer_v0.4.0.elf"), gesendet)

    def test_ohne_wahl_nehmen_die_wege_weiter_die_neueste(self) -> None:
        """Wie vor der Auswahl: ohne ``fassung`` die hoechste Nummer."""
        self.assertTrue(self.app._webkit_installer_pfad().endswith("installer_v0.9.1.elf"))
        self.assertTrue(self.app._webkit_host_pfad("exe").endswith("host_v0.9.1.exe"))

    # -- Protokoll, Status, Sprache ------------------------------------------

    def test_das_protokoll_der_seite_zeigt_die_zeilen(self) -> None:
        zeilen: list = []
        with mock.patch.object(self.app, "_append_to_log", zeilen.append):
            self.app._webkit_zeile("[OK] Probe\n")
            self.assertTrue(_bis(lambda: "[OK] Probe" in self.app._webkit_protokoll.get("1.0", "end")))
        self.assertEqual(["[OK] Probe\n"], zeilen, "weiter auch ins Hauptprotokoll")

    def test_der_status_steht_auf_der_seite_und_kehrt_zurueck(self) -> None:
        self.app._webkit_status("Konsole wird gesucht…")
        self.assertEqual("Konsole wird gesucht…", self.app._webkit_status_var.get())
        self.app._webkit_status_zuruecksetzen("Konsole wird gesucht…")
        self.assertEqual(STRINGS["webkit.status_idle"]["de"], self.app._webkit_status_var.get())
        self.app._webkit_status("neu")
        self.app._webkit_status_zuruecksetzen("alt")
        self.assertEqual("neu", self.app._webkit_status_var.get(), "Neueres bleibt stehen")

    def test_die_seite_folgt_dem_sprachwechsel(self) -> None:
        # addCleanup(_toggle_language) ging bis zum 18.10.2026 auf, weil der
        # Knopf nur zwischen zwei Sprachen umschaltete (zweimal druecken = die
        # alte Sprache). Seit DE->EN->ES->IT->FR->DE (fuenf Sprachen) landet
        # ein zweiter Druck woanders - deshalb hier gezielt zuruecksetzen.
        vorher = self.app._current_language

        def _zuruecksetzen() -> None:
            self.app._current_language = vorher
            self.app._apply_language()

        self.app._toggle_language()
        self.addCleanup(_zuruecksetzen)
        _WURZEL.update()
        werte = list(self.app._webkit_fassung_box.cget("values"))
        self.assertEqual("v0.9.1 (latest)", werte[0])
        self.assertEqual("v0.9.1 (latest)", self.app._webkit_fassung_var.get())
        self.assertEqual("0.9.1", self.app._webkit_gewaehlt(), "die Wahl bleibt beim Umschalten")
        texte = {_text(w) for w in _alle(self.app._webkit_seite)}
        for schluessel in ("webkit.host_exe", "webkit.host_py", "webkit.installer",
                           "webkit.fassung_label", "webkit.title"):
            with self.subTest(schluessel=schluessel):
                self.assertIn(STRINGS[schluessel]["en"], texte)
        self.assertEqual("Ready.", self.app._webkit_status_var.get())

    def test_das_bild_von_itsplk_sitzt_im_kopf(self) -> None:
        schilder = [w for w in _alle(self.app._webkit_seite)
                    if isinstance(w, tk.Label) and getattr(w, "_bild", None) is not None]
        self.assertEqual(1, len(schilder), "Bild liegt bei, also steht es da")


class KopieAufraeumenTests(unittest.TestCase):
    """Gesamtpruefung 01.12.2026 (R2): Erhoeht entfernte das Programm JEDEN Ordner ``ps5conv_webkit_host_*`` unter
    ``<Windows>\\Temp`` per ``shutil.rmtree`` - dort darf jeder Anwender Ordner anlegen, und ``rmtree`` ist unter Windows nicht
    gegen ausgetauschte Junctions geschuetzt. Jetzt gehen nur Host-Dateien einzeln, und nur aus einem Ordner ohne Fremdes."""

    def setUp(self) -> None:
        wurzel = tempfile.TemporaryDirectory()
        self.addCleanup(wurzel.cleanup)
        self.temp = Path(wurzel.name) / "Temp"
        self.temp.mkdir()
        self.quelle = Path(wurzel.name) / "webkit-autoloader-host_v0.6.2.py"
        self.quelle.write_bytes(b"print('host')\n")
        self.app = KLASSE.__new__(KLASSE)

    def _bereitstellen(self) -> str:
        with mock.patch.object(APP.authenticode, "windows_ordner", lambda: str(self.temp.parent)), \
                mock.patch.object(APP.werkzeug_updates, "webkit_host_pruefen", lambda *a: ("gleich", "", "")):
            kopie, _urteil, _code, _detail = self.app._webkit_host_geschuetzt_bereitstellen("py", str(self.quelle))
        return kopie

    def test_ein_fremder_ordner_mit_gleichem_vorsatz_bleibt_stehen(self) -> None:
        fremd = self.temp / "ps5conv_webkit_host_fremd"
        (fremd / "unterordner").mkdir(parents=True)
        (fremd / "unterordner" / "wichtig.txt").write_text("fremd")
        (fremd / "auch_wichtig.dll").write_text("fremd")
        kopie = self._bereitstellen()
        self.assertTrue((fremd / "unterordner" / "wichtig.txt").is_file(), "fremde Dateien wurden erhoeht geloescht")
        self.assertTrue((fremd / "auch_wichtig.dll").is_file())
        self.assertTrue(os.path.isfile(kopie))

    def test_eine_alte_eigene_kopie_geht_weg(self) -> None:
        alt = self.temp / "ps5conv_webkit_host_alt"
        alt.mkdir()
        (alt / "webkit-autoloader-host_v0.6.1.exe").write_bytes(b"MZ")
        kopie = self._bereitstellen()
        self.assertFalse(alt.exists(), "die alte Kopie blieb liegen")
        self.assertTrue(KLASSE._webkit_kopie_entfernen(os.path.dirname(kopie)))
        self.assertFalse(os.path.exists(os.path.dirname(kopie)))

    def test_eine_datei_mit_fremdem_namen_bleibt(self) -> None:
        ordner = self.temp / "ps5conv_webkit_host_x"
        ordner.mkdir()
        (ordner / "webkit-autoloader-host_v0.6.1.exe").write_bytes(b"MZ")
        (ordner / "boot.ini").write_text("fremd")
        self.assertFalse(KLASSE._webkit_kopie_entfernen(str(ordner)))
        self.assertTrue((ordner / "boot.ini").is_file())
        self.assertTrue((ordner / "webkit-autoloader-host_v0.6.1.exe").is_file(), "nichts halb loeschen")

    def test_kein_rmtree_mehr(self) -> None:
        quelle = (Path(APP.__file__)).read_text(encoding="utf-8")
        for name in ("    def _webkit_host_ausfuehren(", "    def _webkit_host_geschuetzt_bereitstellen("):
            anfang = quelle.index(name)
            rumpf = quelle[anfang:quelle.index("\n    def ", anfang + 10)]
            self.assertNotIn("shutil.rmtree", rumpf, name)


class QuelltextTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls) -> None:
        cls.quelle = (PROJEKT / "PS5ImageConverter_Pro_FINAL_revised.py").read_text(encoding="utf-8")

    def test_das_fenster_und_sein_titelleistenknopf_sind_weg(self) -> None:
        for name in ("_show_webkit_autoloader", "_btn_webkit_title", "titlebar.webkit",
                     "_webkit_fassungszeile"):
            with self.subTest(name=name):
                self.assertNotIn(name, self.quelle)

    def test_nichts_von_den_spielstaenden_ist_geblieben(self) -> None:
        for name in ("_spielstaende", "spielstaende.", "konsole.btn_spielstaende",
                     "_konsole_ftp_geruest", "RunderBalken"):
            with self.subTest(name=name):
                self.assertNotIn(name, self.quelle)

    def test_der_dank_steht_auf_der_seite(self) -> None:
        self.assertIn('self._t("webkit.credit")', self.quelle)

    def test_die_texte_sind_in_beiden_sprachen_und_haben_dieselben_platzhalter(self) -> None:
        erwartet = {
            "webkit.fassung_neueste": {"version"},
            "webkit.fassung_unvollstaendig": {"fehlt"},
            "webkit.fassung_hosts_laden": {"fehlt"},
            "webkit.suche_aktuell": {"fassung"},
            "webkit.suche_gewaehlt": {"fassung"},
            "webkit.suche_bleibt": {"fassung", "gewaehlt"},
            "webkit.suche_fehler": {"grund"},
            "webkit.suche_laden_fehler": {"fassung", "grund"},
            "webkit.dl_start": {"datei"},
            "webkit.dl_status": {"datei", "prozent"},
            "webkit.dl_fertig": {"datei"},
            "webkit.dl_fehler": {"datei", "grund"},
            "webkit.host_weg": {"datei"},
            "webkit.log_gesendet": {"datei", "ip", "groesse"},
            "webkit.log_usb": {"datei", "usb"},
        }
        for schluessel, platzhalter in erwartet.items():
            for sprache in ("de", "en", "es", "it", "fr"):
                with self.subTest(schluessel=schluessel, sprache=sprache):
                    text = STRINGS[schluessel][sprache]
                    self.assertEqual(platzhalter, set(re.findall(r"\{(\w+)\}", text)))
        for schluessel in ("konsole.btn_webkit", "webkit.fassung_label", "webkit.fassung_vollstaendig",
                           "webkit.keine_fassung", "webkit.art_exe", "webkit.art_py",
                           "webkit.art_elf", "webkit.status_idle", "webkit.suche_status"):
            for sprache in ("de", "en"):
                with self.subTest(schluessel=schluessel, sprache=sprache):
                    self.assertTrue(STRINGS[schluessel][sprache])

    def test_die_alten_texte_sind_aus_der_tabelle(self) -> None:
        for schluessel in ("titlebar.webkit", "webkit.close", "webkit.version",
                           "webkit.version_mix", "konsole.btn_spielstaende"):
            self.assertNotIn(schluessel, STRINGS)
        self.assertEqual([], [k for k in STRINGS if k.startswith("spielstaende.")])


if __name__ == "__main__":
    unittest.main()
