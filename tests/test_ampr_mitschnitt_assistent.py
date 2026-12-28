# -*- coding: utf-8 -*-
"""Der AMPR-Mitschnitt-Assistent: Packprofil aus echten Konsolen-Laeufen.

Ueberwiegend Quelltextpruefungen, wie test_ampr_generation.py fuer den
aelteren Automatiklauf - keine echte FTP-Verbindung. Anders als dort
verteilt sich die Automatik hier auf mehrere ``_ampr_mitschnitt_*``-Methoden
statt einer einzigen; die Pruefungen scannen deshalb ueber alle diese
Methodenruempfe hinweg, nicht nur ueber einen.

``EchterAufbauTests`` baut das Fenster zusaetzlich **wirklich** auf (echte
PS5ConverterGUI-Instanz, echte Tk-Widgets, Vorbild UmschalterTests in
test_fensterlayout.py) - eine reine Quelltextpruefung haette einen falschen
i18n-Schluessel oder eine falsche Tk-Option nicht gefunden, wie es hier beim
ersten Anlauf tatsaechlich passiert ist (siehe Arbeitsstand).

Fuer ``konsole_ftp.datei_holen`` (den fehlenden Baustein fuer den Download
einzelner Dateien) gibt es eigene Tests in test_konsole_stufe3.py, gegen die
dortige echte FTP-Stube.
"""
from __future__ import annotations

import os
import re
import sys
import threading
import unittest
from pathlib import Path
from unittest import mock

PROJEKT = Path(__file__).resolve().parent.parent
if str(PROJEKT) not in sys.path:
    sys.path.insert(0, str(PROJEKT))

from ps5_validator.utils.i18n import STRINGS
from ps5_validator.utils import ampr_assetpakete as ap

QUELLE = (PROJEKT / "PS5ImageConverter_Pro_FINAL_revised.py").read_text(
    encoding="utf-8")

try:
    import tkinter as tk
    # Vorhandene Wurzel weiterbenutzen (Grund siehe test_fensterlayout.py:
    # eine zweite tk.Tk() sieht die Bilder der ersten nicht).
    _WURZEL = tk._default_root or tk.Tk()
    _WURZEL.withdraw()
    _TK_DA = True
except Exception:                                        # noqa: BLE001
    _WURZEL = None
    _TK_DA = False


def _lade_hauptprogramm():
    import importlib.util
    if "hauptprogramm" in sys.modules:
        return sys.modules["hauptprogramm"]
    pfad = str(PROJEKT / "PS5ImageConverter_Pro_FINAL_revised.py")
    spec = importlib.util.spec_from_file_location("hauptprogramm", pfad)
    modul = importlib.util.module_from_spec(spec)
    sys.modules["hauptprogramm"] = modul
    spec.loader.exec_module(modul)
    return modul

#: Alle neuen Methoden des Assistenten, in der Reihenfolge, in der die
#: Automatik sie aufruft.
_METHODEN = (
    "_show_ampr_mitschnitt_assistent",
    "_ampr_mitschnitt_automatik",
    "_ampr_mitschnitt_ordner_fragen",
    "_ampr_mitschnitt_aufnahme_moeglich",
    "_ampr_mitschnitt_titel_aus_ordner",
    "_ampr_mitschnitt_spiel_zuordnen",
    "_ampr_mitschnitt_shadowmount_pruefen",
    "_ampr_mitschnitt_backport_finden",
    "_ampr_mitschnitt_config_umstellen",
    "_ampr_mitschnitt_index_bauen",
    "_ampr_mitschnitt_debug_bibliothek_waehlen",
    "_ampr_mitschnitt_upload_vorbereiten",
    "_ampr_mitschnitt_sichern",
    "_ampr_mitschnitt_namen",
    "_ampr_mitschnitt_ordner_fehlt",
    "_ampr_mitschnitt_freier_name",
    "_ampr_mitschnitt_segment_warten",
    "_ampr_mitschnitt_lauf_herunterladen",
    "_ampr_mitschnitt_profil_erzeugen",
    "_ampr_mitschnitt_zurueckstellen",
    "_ampr_mitschnitt_ordner_stilllegen",
    "_ampr_mitschnitt_config_zurueck",
)


def _rumpf(name: str) -> str:
    """Der Quelltext einer Methode - von ihrer ``def``-Zeile bis zur naechsten."""
    anfang = QUELLE.index("    def %s(" % name)
    kandidaten = [i for i in (
        QUELLE.find("\n    def ", anfang + 10),
        QUELLE.find("\n    # ==", anfang + 10),
    ) if i != -1]
    ende = min(kandidaten)
    return QUELLE[anfang:ende]


def _ohne_docstring(rumpf: str) -> str:
    """Entfernt den fuehrenden Dreifach-Anfuehrungszeichen-Block.

    Fuer Pruefungen, die tatsaechlichen Code treffen sollen, nicht Prosa,
    die einen Begriff (z. B. "grab_set()") nur erklaerend nennt.
    """
    treffer = re.search(r'""".*?"""', rumpf, re.S)
    return rumpf[treffer.end():] if treffer else rumpf


class WerkzeugAnbindungTests(unittest.TestCase):
    """Die Ergaenzungen in ampr_assetpakete.py - Voraussetzung fuer das Fenster."""

    def test_profil_werkzeug_konstanten_da(self) -> None:
        self.assertEqual("ampr_pack_profile.py", ap.PACKPROFIL_WERKZEUG)
        self.assertEqual("--ampr-pack-profil", ap.PACKPROFIL_SELBSTAUFRUF)
        self.assertNotEqual(ap.PACKPROFIL_SELBSTAUFRUF, ap.SELBSTAUFRUF,
                            "Sonst faengt der falsche Zweig im __main__-Block ab.")

    def test_werkzeug_finden_nimmt_einen_namen(self) -> None:
        """Alte Aufrufer (ampr_pack.py) muessen ohne Angabe weiterlaufen."""
        pfad_alt = ap.werkzeug_finden()
        pfad_neu = ap.werkzeug_finden(ap.PACKPROFIL_WERKZEUG)
        self.assertTrue(pfad_alt.endswith("ampr_pack.py"))
        self.assertTrue(pfad_neu.endswith("ampr_pack_profile.py"))

    def test_profil_generieren_baut_die_richtigen_argumente(self) -> None:
        """Ohne echten Lauf: leere Traces muessen sofort abgelehnt werden."""
        with self.assertRaises(ap.PackFehler):
            ap.profil_generieren([], "irgendwo.toml")

    def test_frozen_exe_dispatch_ist_verdrahtet(self) -> None:
        self.assertIn("def _run_ampr_pack_profil_subcommand(argv", QUELLE)
        self.assertIn("ampr_assetpakete.PACKPROFIL_SELBSTAUFRUF", QUELLE)
        # Beide Selbstaufrufe muessen im __main__-Block VOR der
        # Rechtepruefung stehen - siehe _run_ps4_subcommand als Vorbild.
        haupt_start = QUELLE.index("if __name__ ==")
        ausschnitt = QUELLE[haupt_start:haupt_start + 4000]
        self.assertIn("ampr_assetpakete.SELBSTAUFRUF", ausschnitt)
        self.assertIn("ampr_assetpakete.PACKPROFIL_SELBSTAUFRUF", ausschnitt)


class EinstiegspunktTests(unittest.TestCase):
    """Der Menueeintrag und seine Beschriftung."""

    def test_knopf_zehn_der_ansicht_konsole_statt_weitere_tools(self) -> None:
        """Seit 14.10.2026 (Nutzerwunsch): Knopf "10. AMPR-Mitschnitt" in KONSOLE, Seite rechts - nicht mehr
        unter WEITERE TOOLS."""
        anfang = QUELLE.index("_MORE_TOOLS_ENTRIES: tuple")
        block = QUELLE[anfang:QUELLE.index(")\n", anfang)]
        self.assertNotIn('"_show_ampr_mitschnitt_assistent")', block)
        self.assertIn('("konsole.btn_amprmitschnitt", "amprmitschnitt")', QUELLE)
        self.assertIn('"amprmitschnitt": "_show_ampr_mitschnitt_assistent"', QUELLE)
        self.assertIn('"amprmitschnitt": ("_konsole_mitschnitt", "_konsole_mitschnitt_bauen",', QUELLE)
        self.assertTrue(STRINGS["konsole.btn_amprmitschnitt"]["de"].startswith("10."))

    def test_beschriftung_ist_zweisprachig(self) -> None:
        # Der Eintrag unter WEITERE TOOLS (titlebar.ampr_mitschnitt) ist seit v1.9.77 weg; es zaehlt der Konsole-Knopf.
        self.assertNotIn("titlebar.ampr_mitschnitt", STRINGS)
        for sprache in ("de", "en"):
            with self.subTest(sprache=sprache):
                self.assertTrue(STRINGS["konsole.btn_amprmitschnitt"][sprache])


class AutomatikTests(unittest.TestCase):
    """Die Seite arbeitet nach STARTEN von selbst - Vorbild _show_ampr_generation."""

    def test_der_lauf_startet_erst_mit_starten(self) -> None:
        """Seit 14.10.2026 eine Seite: Wer sie anklickt, soll nicht schon einen Lauf ausloesen."""
        seite = _rumpf("_konsole_mitschnitt_bauen")
        self.assertIn('"amprmitschnitt.btn_run", _starten', seite)
        self.assertNotIn("self._spaeter_im_fenster(win, _starten)", seite)
        self.assertNotIn("_starten", _rumpf("_show_ampr_mitschnitt_assistent"))

    def test_der_lauf_geht_in_einen_eigenen_faden(self) -> None:
        seite = _rumpf("_konsole_mitschnitt_bauen")
        self.assertIn('threading.Thread(target=_lauf, daemon=True,', seite)

    def test_abbrechen_fragt_nach_solange_der_lauf_aktiv_ist(self) -> None:
        """Kein hartes Ende waehrend die Automatik noch laeuft - die Rueckstellung laeuft zu Ende."""
        seite = _rumpf("_konsole_mitschnitt_bauen")
        self.assertIn('"action.cancel", _abbrechen_fragen', seite)
        self.assertIn("if not laeuft[\"aktiv\"]", seite)
        self.assertIn("_ask_yesno_threadsafe", seite)

    def test_die_wartephase_hat_kein_grab_set(self) -> None:
        """Kernstueck des Plans: kein Toplevel, kein grab_set()-AUFRUF beim Warten.

        Ein grab_set() wie in _ampr_gen_dialog wuerde das ganze Programm
        sperren, waehrend der Nutzer moeglicherweise Stunden spielt. Geprueft
        wird der tatsaechliche Aufruf (".grab_set(", "= tk.Toplevel(") - die
        Methode nennt beide Begriffe zu Recht in ihrem eigenen Docstring, um
        genau diesen Unterschied zu erklaeren.
        """
        rumpf = _ohne_docstring(_rumpf("_ampr_mitschnitt_segment_warten"))
        self.assertNotIn(".grab_set(", rumpf)
        self.assertNotIn("tk.Toplevel(", rumpf)

    def test_alle_schluessel_stehen_in_strings_und_im_code(self) -> None:
        gefunden = set(re.findall(r'"(amprmitschnitt\.[a-z_]+)"', QUELLE))
        self.assertTrue(gefunden, "Kein einziger amprmitschnitt.*-Schluessel gefunden.")
        for schluessel in sorted(gefunden):
            with self.subTest(schluessel=schluessel):
                self.assertIn(schluessel, STRINGS)
                self.assertIn("de", STRINGS[schluessel])
                self.assertIn("en", STRINGS[schluessel])

    def test_jede_erklaerte_frage_hat_einen_pruefbaren_ausgang(self) -> None:
        """Keine _ampr_gen_frage, deren Ergebnis ungeprueft durchlaeuft.

        Anders als bei der ShadowMount+-Automatik (eine einzige Funktion)
        verteilen sich die Fragen hier auf mehrere Methoden - jede wird
        einzeln gescannt.
        """
        traf_mindestens_eine = False
        for name in _METHODEN:
            rumpf = _rumpf(name)
            for treffer in re.finditer(r"self\._ampr_gen_frage\(", rumpf):
                traf_mindestens_eine = True
                danach = rumpf[treffer.start():treffer.start() + 900]
                with self.subTest(methode=name, versatz=treffer.start()):
                    self.assertIn("return", danach,
                                  "Nach dieser Frage fehlt ein Ausgang.")
        self.assertTrue(traf_mindestens_eine, "Keine einzige _ampr_gen_frage gefunden.")

    def test_index_geht_in_die_spielwurzel_nicht_nach_fakelib(self) -> None:
        """Regressionsschutz: der Index gehoert NICHT in den fakelib-Ordner.

        shadowmount_generation.ORT_SPIEL: standardpfad="<Spielordner>/" -
        der Debug-Bau schreibt/liest /app0/ampr_emu.index, nicht
        /app0/<fakelib>/ampr_emu.index.
        """
        rumpf = _rumpf("_ampr_mitschnitt_upload_vorbereiten")
        self.assertIn("_ampr_ftp_upload_file(ftp, spielpfad, index_lokal", rumpf)
        self.assertNotIn("_ampr_ftp_upload_file(ftp, ziel_fakelib, index_lokal", rumpf)

    def test_debug_bibliothek_ist_ein_exakter_filter(self) -> None:
        """Keine "neueste Version" ohne Ruecksicht auf die Variante.

        _ampr_gen_auswahl_bibliotheken waere hier falsch: die waehlt nur
        die neueste je Bibliothek, egal ob Release oder Debug-Bau.
        """
        rumpf = _rumpf("_ampr_mitschnitt_debug_bibliothek_waehlen")
        self.assertIn("_AMPR_VARIANT_ORDER.get(", rumpf)
        self.assertNotIn("_ampr_gen_auswahl_bibliotheken", rumpf)

    def test_segmente_sind_fuenf_und_haben_je_einen_text(self) -> None:
        anfang = QUELLE.index("_AMPR_MITSCHNITT_SEGMENTE: tuple")
        block = QUELLE[anfang:QUELLE.index(")\n", anfang)]
        schluessel = re.findall(r'"(amprmitschnitt\.segment_\d)"', block)
        self.assertEqual(5, len(schluessel))
        for s in schluessel:
            with self.subTest(schluessel=s):
                self.assertIn(s, STRINGS)

    def test_wartegrenze_ist_grosszuegiger_als_bei_sekunden_entscheidungen(self) -> None:
        treffer = re.search(
            r"_AMPR_MITSCHNITT_SPIELZEIT_GRENZE = ([\d.]+)\s*\*\s*([\d.]+)", QUELLE)
        self.assertIsNotNone(treffer, "Konstante nicht im erwarteten Format gefunden.")
        wert = float(treffer.group(1)) * float(treffer.group(2))
        # _AMPR_GEN_ANTWORT_GRENZE (600 s) ist fuer Sekunden-Entscheidungen
        # gedacht - "jetzt spielen" braucht eine ganz andere Groessenordnung.
        self.assertGreater(wert, 600.0)

    def test_aufnahmen_je_sitzung_in_eigenen_ordnern(self) -> None:
        """Gesamtpruefung 28.11.2026: "lauf_01_..." in jeder Sitzung - eine zweite ueberschrieb die erste, und "Ueberspringen"
        loeschte deren Ordner. Jetzt traegt der Ordner den Stempel der Sitzung (wie die Sicherung)."""
        self.assertIn('"lauf_%s_%02d_%s" % (sitzung, nummer, slug)', QUELLE)
        self.assertNotIn('"lauf_%02d_%s" % (nummer, slug)', QUELLE)
        self.assertIn('"vorher_" + sitzung', QUELLE)


class SicherungsPfadTests(unittest.TestCase):
    """Gesamtpruefung 01.12.2026: Der Ordnername kommt von der Konsole - ``..``, ``\\`` oder ``:`` darin fuehrten unter
    Windows aus dem Sicherungsordner hinaus, und ``datei_holen`` ersetzt dort per ``os.replace`` (erhoeht)."""

    def setUp(self) -> None:
        import tempfile
        self.modul = _lade_hauptprogramm()
        self.gui = self.modul.PS5ConverterGUI.__new__(self.modul.PS5ConverterGUI)
        self.gui._current_language = "de"
        self.ordner = tempfile.mkdtemp(prefix="sicherung_test_")
        self.addCleanup(__import__("shutil").rmtree, self.ordner, True)

    def _sichern(self, konsolenordner: str):
        meldungen: list = []
        rueckweg = {"sicherung": os.path.join(self.ordner, "vorher"), "dateien": []}
        with mock.patch.object(self.modul.konsole_ftp, "datei_holen", return_value=True) as holen:
            ergebnis = self.gui._ampr_mitschnitt_sichern(object(), konsolenordner, "libSceAmpr.sprx",
                                                         rueckweg, meldungen.append)
        return ergebnis, holen, meldungen

    def test_ein_ordnername_mit_punkten_fuehrt_nicht_hinaus(self) -> None:
        ergebnis, holen, meldungen = self._sichern("/..")
        self.assertIsNone(ergebnis, "kein Sicherungspfad - es wird nicht ueberschrieben")
        holen.assert_not_called()
        self.assertTrue(meldungen and meldungen[0].startswith("!! "), meldungen)

    @unittest.skipUnless(os.name == "nt", "nur unter Windows ist der Rueckstrich ein Trenner")
    def test_ein_rueckstrich_im_ordnernamen_fuehrt_nicht_hinaus(self) -> None:
        for name in ("/data/..\\..\\..\\Windows", "/data/C:\\Windows"):
            with self.subTest(ordner=name):
                ergebnis, holen, _meldungen = self._sichern(name)
                self.assertIsNone(ergebnis)
                holen.assert_not_called()

    def test_ein_gewoehnlicher_ordner_bleibt_wie_bisher(self) -> None:
        ergebnis, holen, _meldungen = self._sichern("/data/homebrew/PPSA01234/fakelib")
        erwartet = os.path.join(self.ordner, "vorher", "data_homebrew_PPSA01234_fakelib", "libSceAmpr.sprx")
        self.assertEqual(os.path.abspath(erwartet), ergebnis)
        holen.assert_called_once()
        self.assertEqual(ergebnis, holen.call_args.args[2])


class AufnahmeMoeglichTests(unittest.TestCase):
    """13.12.2026 an der Konsole (.94): Arcade Game Zone und Asterix & Obelix Heroes - beide Unity - liefen mit der
    Aufnahme-Bibliothek, Asterix vier Minuten und normal beendet; eine ``ampr_commands.bin`` entstand nie. Der Assistent
    liess trotzdem bis zu fuenf Durchlaeufe spielen und sagte am Ende "wahrscheinlich laeuft das Spiel noch"."""

    def setUp(self) -> None:
        import tempfile
        self.modul = _lade_hauptprogramm()
        self.gui = self.modul.PS5ConverterGUI.__new__(self.modul.PS5ConverterGUI)
        self.gui._current_language = "de"
        self.dump = tempfile.mkdtemp(prefix="mitschnitt_pruefung_")
        self.addCleanup(__import__("shutil").rmtree, self.dump, True)
        (Path(self.dump) / "sce_sys").mkdir()
        (Path(self.dump) / "sce_sys" / "param.json").write_text('{"titleId": "PPSA12345"}', encoding="utf-8")
        (Path(self.dump) / "eboot.bin").write_bytes(b"x")
        self.meldungen: list = []

    def _unity(self) -> None:
        # Zwei verschiedene Merkmale wie bei jedem gemessenen Unity-Titel (39 Dumps, 14.12.2026: alle 14 Unity-Titel 2-4).
        (Path(self.dump) / "Media").mkdir()
        (Path(self.dump) / "Media" / "data.unity3d").write_bytes(b"x" * 32)
        (Path(self.dump) / "Media" / "global-metadata.dat").write_bytes(b"x" * 32)

    def test_ein_einzelnes_merkmal_ist_noch_kein_unity(self) -> None:
        """Vor-Release-Pruefung 14.12.2026: Eine einzelne gleichnamige Datei soll keinem Titel den Mitschnitt ausreden."""
        (Path(self.dump) / "Media").mkdir()
        (Path(self.dump) / "Media" / "global-metadata.dat").write_bytes(b"x" * 32)
        ergebnis, frage = self._pruefen({"libSceAmpr": {"a"}})
        self.assertTrue(ergebnis)
        frage.assert_not_called()

    def test_bibliotheksnamen_zaehlen_auch_ohne_symbole(self) -> None:
        """Vor-Release-Pruefung 14.12.2026: libSceAmpr ab Kennzahl 64 fehlte bis dahin in ``importe``. Die Namen aus
        DT_SCE_IMPORT_LIB (``import_bibliotheken``) zaehlen jetzt mit - Gegenprobe: ohne sie wird gefragt."""
        symbole = {"importe": {"libkernel": {"b"}}, "import_bibliotheken": {0: "libkernel", 64: "libSceAmpr"}}
        with mock.patch.object(self.modul.ps5_backport, "symbole_aus_datei", return_value=symbole), \
                mock.patch.object(self.gui, "_ampr_gen_frage", return_value="stop") as frage:
            self.assertTrue(self.gui._ampr_mitschnitt_aufnahme_moeglich(None, self.dump, self.meldungen.append))
        frage.assert_not_called()
        symbole["import_bibliotheken"] = {0: "libkernel"}
        with mock.patch.object(self.modul.ps5_backport, "symbole_aus_datei", return_value=symbole), \
                mock.patch.object(self.gui, "_ampr_gen_frage", return_value="stop") as frage:
            self.assertFalse(self.gui._ampr_mitschnitt_aufnahme_moeglich(None, self.dump, self.meldungen.append))

    def test_ein_modul_mit_ampr_genuegt_die_fakelib_nicht(self) -> None:
        """Ruft nur ein Spielmodul libSceAmpr auf, kann eine Aufnahme entstehen; die fakelib (der Emulator selbst) zaehlt nicht."""
        (Path(self.dump) / "fakelib").mkdir()
        (Path(self.dump) / "fakelib" / "libSceAmpr.sprx").write_bytes(b"x")

        def _symbole(pfad):
            name = os.path.basename(pfad)
            if name == "libSceAmpr.sprx":
                return {"importe": {"libSceAmpr": {"a"}}}
            if name == "spiel.prx":
                return {"importe": {"libSceAmpr": {"a"}}}
            return {"importe": {"libkernel": {"b"}}}

        with mock.patch.object(self.modul.ps5_backport, "symbole_aus_datei", side_effect=_symbole):
            self.assertTrue(self.gui._ampr_mitschnitt_ohne_ampr_import(self.dump), "nur die fakelib traegt Ampr")
            (Path(self.dump) / "spiel.prx").write_bytes(b"x")
            self.assertFalse(self.gui._ampr_mitschnitt_ohne_ampr_import(self.dump), "ein Spielmodul ruft Ampr auf")

    def test_ein_kaputtes_modul_kippt_die_pruefung_nicht(self) -> None:
        """Pruefung 15.12.2026: Warf der SELF-Leser bei einem Modul etwas anderes als ``OSError`` (``struct.error``, ``ValueError``),
        endete die ganze Suche - auch wenn ein spaeteres Modul libSceAmpr aufruft. Jetzt zaehlt nur das kaputte Modul nicht."""
        import struct

        def _symbole(pfad):
            name = os.path.basename(pfad)
            if name == "a_kaputt.prx":
                raise struct.error("unpack requires a buffer of 8 bytes")
            if name == "b_kaputt.sprx":
                raise ValueError("kein SELF")
            if name == "c_spiel.prx":
                return {"importe": {"libSceAmpr": {"a"}}}
            return {"importe": {"libkernel": {"b"}}}

        for name in ("a_kaputt.prx", "b_kaputt.sprx"):
            (Path(self.dump) / name).write_bytes(b"x")
        with mock.patch.object(self.modul.ps5_backport, "symbole_aus_datei", side_effect=_symbole):
            self.assertTrue(self.gui._ampr_mitschnitt_ohne_ampr_import(self.dump), "nur kaputte Module: keines ruft Ampr auf")
            (Path(self.dump) / "c_spiel.prx").write_bytes(b"x")
            self.assertFalse(self.gui._ampr_mitschnitt_ohne_ampr_import(self.dump), "das lesbare Modul danach zaehlt")

    def _pruefen(self, importe, antwort: str = "stop"):
        with mock.patch.object(self.modul.ps5_backport, "symbole_aus_datei",
                               return_value={"importe": importe}), \
                mock.patch.object(self.gui, "_ampr_gen_frage", return_value=antwort) as frage:
            ergebnis = self.gui._ampr_mitschnitt_aufnahme_moeglich(None, self.dump, self.meldungen.append)
        return ergebnis, frage

    def test_unity_wird_vor_dem_ersten_durchlauf_genannt(self) -> None:
        self._unity()
        ergebnis, frage = self._pruefen({"libSceAmpr": {"a"}, "libkernel": {"b"}})
        self.assertFalse(ergebnis, "Empfohlen ist Abbrechen - ohne Ja geht es nicht weiter.")
        frage.assert_called_once()
        self.assertIn("Unity", frage.call_args.args[2])
        self.assertEqual(["stop", "go"], [o[0] for o in frage.call_args.args[3]], "Abbrechen steht vorn (empfohlen).")
        self.assertTrue(self.meldungen[0].startswith("!! "), self.meldungen)

    def test_trotzdem_versuchen_geht_weiter(self) -> None:
        self._unity()
        ergebnis, _frage = self._pruefen({"libSceAmpr": {"a"}}, antwort="go")
        self.assertTrue(ergebnis)

    def test_ohne_ampr_import_wird_gefragt(self) -> None:
        ergebnis, frage = self._pruefen({"libkernel": {"b"}, "libc": {"c"}})
        self.assertFalse(ergebnis)
        self.assertIn("libSceAmpr", frage.call_args.args[2])

    def test_ein_apr_titel_laeuft_ohne_frage_durch(self) -> None:
        ergebnis, frage = self._pruefen({"libSceAmpr": {"a"}, "libkernel": {"b"}})
        self.assertTrue(ergebnis)
        frage.assert_not_called()
        self.assertEqual([], self.meldungen)

    def test_ein_unlesbares_eboot_ist_kein_befund(self) -> None:
        """Keine lesbaren Importe heisst "unbekannt", nicht "ohne AMPR" - dann wird nicht gefragt."""
        ergebnis, frage = self._pruefen({})
        self.assertTrue(ergebnis)
        frage.assert_not_called()
        with mock.patch.object(self.modul.ps5_backport, "symbole_aus_datei", side_effect=ValueError("kaputt")), \
                mock.patch.object(self.gui, "_ampr_gen_frage") as frage2:
            self.assertTrue(self.gui._ampr_mitschnitt_aufnahme_moeglich(None, self.dump, self.meldungen.append))
        frage2.assert_not_called()

    def test_nach_abbruch_wird_die_konsole_nicht_angefasst(self) -> None:
        """Die Pruefung steht vor Schritt 2: kein Verbinden, also auch nichts zurueckzustellen."""
        with mock.patch.object(self.gui, "_ampr_mitschnitt_ordner_fragen", return_value=self.dump), \
                mock.patch.object(self.gui, "_meta_from_param_json_payload", return_value={"title_id": "PPSA12345"}), \
                mock.patch.object(self.gui, "_ampr_mitschnitt_aufnahme_moeglich", return_value=False) as pruefung, \
                mock.patch.object(self.gui, "_ampr_gen_adresse_finden") as adresse, \
                mock.patch.object(self.gui, "_ampr_mitschnitt_zurueckstellen") as zurueck:
            self.gui._ampr_mitschnitt_automatik(None, self.meldungen.append, {}, lambda: False)
        pruefung.assert_called_once()
        adresse.assert_not_called()
        zurueck.assert_not_called()

    def test_die_pruefung_wird_vorher_angekuendigt(self) -> None:
        """Volllauf 14.12.2026 (test_stille_aktionen): Die Pruefung liest Spielordner und Module, kalt bis 5,8 s - der Assistent
        sagt vorher, was er tut, statt still zu stehen."""
        ankuendigung = self.gui._t("amprmitschnitt.vorabpruefung")
        bei_der_pruefung: list = []

        def _pruefen(_win, _dump, _melde):
            bei_der_pruefung.extend(self.meldungen)
            return False

        with mock.patch.object(self.gui, "_ampr_mitschnitt_ordner_fragen", return_value=self.dump), \
                mock.patch.object(self.gui, "_meta_from_param_json_payload", return_value={"title_id": "PPSA12345"}), \
                mock.patch.object(self.gui, "_ampr_mitschnitt_aufnahme_moeglich", side_effect=_pruefen), \
                mock.patch.object(self.gui, "_ampr_gen_adresse_finden"), \
                mock.patch.object(self.gui, "_ampr_mitschnitt_zurueckstellen"):
            self.gui._ampr_mitschnitt_automatik(None, self.meldungen.append, {}, lambda: False)
        self.assertIn(ankuendigung, bei_der_pruefung)


class FehlendeAufnahmeTests(unittest.TestCase):
    """Fehlt nur ``ampr_commands.bin``, das ``ampr_emu.log`` aber liegt da, lief der Emulator - dann sagt die Frage das,
    statt "wahrscheinlich laeuft das Spiel noch" (13.12.2026, Asterix nach normalem Beenden)."""

    def setUp(self) -> None:
        import tempfile
        self.modul = _lade_hauptprogramm()
        self.gui = self.modul.PS5ConverterGUI.__new__(self.modul.PS5ConverterGUI)
        self.gui._current_language = "de"
        self.ordner = tempfile.mkdtemp(prefix="mitschnitt_holen_")
        self.addCleanup(__import__("shutil").rmtree, self.ordner, True)

    def _holen(self, vorhanden: set):
        def _datei_holen(_ftp, fern, _ziel):
            return fern.rsplit("/", 1)[-1] in vorhanden

        class _Ftp:
            def quit(self):
                return None

        with mock.patch.object(self.modul.konsole_ftp, "datei_holen", side_effect=_datei_holen), \
                mock.patch.object(self.gui, "_ampr_gen_frage", return_value="stop") as frage:
            ergebnis = self.gui._ampr_mitschnitt_lauf_herunterladen(
                None, _Ftp, "/data/homebrew/SPIEL", os.path.join(self.ordner, "lauf"), "Lauf", lambda _t: None)
        self.assertEqual("stop", ergebnis)
        return frage.call_args.args[2]

    def test_protokoll_ohne_aufnahme_sagt_dass_der_emulator_lief(self) -> None:
        erklaerung = self._holen({"ampr_emu.log", "ampr_emu.index"})
        self.assertEqual(self.gui._t("amprmitschnitt.segment_no_commands"), erklaerung)
        self.assertNotIn("wahrscheinlich", erklaerung)

    def test_ganz_ohne_daten_bleibt_es_beim_alten_satz(self) -> None:
        erklaerung = self._holen(set())
        self.assertEqual(self.gui._t("amprmitschnitt.segment_not_ready"), erklaerung)

    def test_scheitert_nur_das_protokoll_bleibt_die_erklaerung(self) -> None:
        """Vor-Release-Pruefung 14.12.2026: Waechst ``ampr_emu.log`` waehrend der Uebertragung (Spiel laeuft noch), warf der Abruf -
        und die Frage zeigte den FTP-Fehler statt der Erklaerung. Jetzt gilt "noch nicht fertig"."""
        def _datei_holen(_ftp, fern, _ziel):
            if fern.endswith("ampr_emu.log"):
                raise self.modul.konsole_ftp.FtpFehler("unvollstaendig uebertragen")
            return False

        class _Ftp:
            def quit(self):
                return None

        with mock.patch.object(self.modul.konsole_ftp, "datei_holen", side_effect=_datei_holen), \
                mock.patch.object(self.gui, "_ampr_gen_frage", return_value="stop") as frage:
            self.gui._ampr_mitschnitt_lauf_herunterladen(
                None, _Ftp, "/data/homebrew/SPIEL", os.path.join(self.ordner, "lauf"), "Lauf", lambda _t: None)
        self.assertEqual(self.gui._t("amprmitschnitt.segment_not_ready"), frage.call_args.args[2])

    def test_jede_sprache_hat_die_neuen_texte(self) -> None:
        for schluessel in ("amprmitschnitt.segment_no_commands", "amprmitschnitt.direktleser",
                           "amprmitschnitt.kein_ampr_import", "amprmitschnitt.q_ohne_apr",
                           "amprmitschnitt.q_ohne_apr_stop_why", "amprmitschnitt.q_ohne_apr_go_why",
                           "ampr_pack.direktleser_ohne_ausweg"):
            for sprache in ("de", "en", "es", "it", "fr"):
                with self.subTest(schluessel=schluessel, sprache=sprache):
                    self.assertTrue(STRINGS[schluessel][sprache].strip())
                    if "{engine}" in STRINGS[schluessel]["de"]:
                        self.assertIn("{engine}", STRINGS[schluessel][sprache])


@unittest.skipUnless(_TK_DA, "keine Anzeige verfuegbar")
class EchterAufbauTests(unittest.TestCase):
    """Baut das Fenster wirklich auf - keine reine Quelltextpruefung.

    Vorbild: UmschalterTests in test_fensterlayout.py. Filedialog und
    Meldungsfenster werden abgeklemmt, damit kein echter Dialog aufgeht; die
    PS5-Suche selbst laeuft echt und findet auf diesem Rechner ohne Konsole
    nichts - genau der Abbruchpfad, der hier gemessen wird. Eine reine
    Quelltextpruefung wuerde weder einen falschen i18n-Schluessel noch eine
    ungueltige Tk-Option bemerken, die erst beim echten Aufbau als Ausnahme
    im Arbeitsfaden auftreten.
    """

    @classmethod
    def setUpClass(cls):
        cls.modul = _lade_hauptprogramm()
        # Die Antworten gelten nur fuer diese Klasse: ``filedialog``/``messagebox`` sind die Module von tkinter selbst, geteilt mit
        # allen folgenden Testdateien (Pruefung 15.12.2026 - bisher setzte erst conftest sie nach der Datei zurueck).
        antworten = {(cls.modul.filedialog, name): (lambda *a, **k: "")
                     for name in ("askopenfilename", "askdirectory", "asksaveasfilename")}
        antworten.update({(cls.modul.messagebox, name): (lambda *a, **k: None) for name in ("showinfo", "showwarning", "showerror")})
        antworten[(cls.modul.messagebox, "askyesno")] = lambda *a, **k: False
        for (modul, name), antwort in antworten.items():
            cls.addClassCleanup(setattr, modul, name, getattr(modul, name))
            setattr(modul, name, antwort)
        cls.app = cls.modul.PS5ConverterGUI(_WURZEL)
        cls.app._current_language = "de"

    def setUp(self):
        self.app._werkzeugfenster.clear()
        self._geoeffnet: list = []

    def tearDown(self):
        for fenster in self._geoeffnet:
            try:
                if fenster.winfo_exists():
                    fenster.destroy()
            except tk.TclError:
                pass
        _WURZEL.update()
        self.app._werkzeugfenster.clear()

    def _fenster_oeffnen(self, name: str):
        vorher = set(_WURZEL.winfo_children())
        getattr(self.app, name)()
        _WURZEL.update()
        neu = [w for w in _WURZEL.winfo_children() if w not in vorher]
        self.assertTrue(neu, "%s hat kein Fenster geoeffnet" % name)
        fenster = neu[-1]
        self._geoeffnet.append(fenster)
        return fenster

    @staticmethod
    def _text_inhalte(widget) -> list:
        gefunden: list = []

        def _durch(w) -> None:
            if isinstance(w, tk.Text):
                try:
                    gefunden.append(w.get("1.0", "end"))
                except tk.TclError:
                    pass
            for kind in w.winfo_children():
                _durch(kind)
        _durch(widget)
        return gefunden

    def test_fenster_baut_sich_echt_auf_und_bricht_sauber_ab(self) -> None:
        """Ohne Konsole und ohne gewaehlten Ordner: sauberer, sichtbarer Abbruch.

        **Braucht eine echte laufende ``mainloop()``, kein blosses
        wiederholtes ``update()``**: Tkinter lehnt einen Aufruf aus einem
        Arbeitsfaden (``winfo_exists()``, ``after()`` - genau das, was
        ``_spaeter_im_fenster`` fuer jede Protokollzeile benutzt) mit
        ``RuntimeError: main thread is not in main loop`` ab, wenn der
        Hauptfaden nicht *waehrenddessen* wirklich in ``mainloop()`` steckt -
        ein reines ``update()`` in einer Schleife zaehlt dafuer nicht
        (direkt gemessen: ohne echte ``mainloop()`` blieb das Protokoll bei
        "Lauf gestartet." stehen, ohne jede Fehlermeldung, weil
        ``_spaeter_im_fenster`` genau diese Ausnahme abfaengt und nur
        ``logger.debug`` schreibt). Deshalb hier eine Wache
        (``root.after``-Selbstaufruf), die ``_WURZEL.quit()`` ruft, sobald
        der Arbeitsfaden fertig ist oder eine Notbremse greift - waehrend
        ``mainloop()`` selbst laeuft.

        Eine Ausnahme im Arbeitsfaden wird zusaetzlich direkt am Faden
        abgefangen - im echten Programm landete sie nur im Fehlerbericht,
        nicht im Protokoll, und liesse den Text unten sonst einfach nur
        fehlen, ohne zu sagen, warum.
        """
        fehler: list = []
        fertig = threading.Event()
        echte_automatik = self.app._ampr_mitschnitt_automatik

        def _bewacht(*a, **k):
            try:
                echte_automatik(*a, **k)
            except Exception as exc:                        # noqa: BLE001
                fehler.append(exc)
            finally:
                fertig.set()

        def _wache() -> None:
            if fertig.is_set():
                _WURZEL.quit()
                return
            _WURZEL.after(20, _wache)

        with mock.patch.object(self.app, "_ampr_mitschnitt_automatik", _bewacht):
            # Seit 14.10.2026 eine Seite der Ansicht KONSOLE: sie zeigt sich, der Lauf beginnt mit STARTEN.
            self.app._show_ampr_mitschnitt_assistent()
            _WURZEL.update()
            fenster = self.app._konsole_mitschnitt
            self.addCleanup(self.app._ansicht_setzen, "umwandeln")
            self.assertTrue(fenster.winfo_exists())
            self.assertEqual("grid", fenster.winfo_manager())
            self.assertFalse(fertig.is_set(), "Der Lauf darf erst mit STARTEN beginnen.")
            self.app._mitschnitt_starten()

            _WURZEL.after(20, _wache)
            notbremse = _WURZEL.after(8000, _WURZEL.quit)
            _WURZEL.mainloop()
            try:
                _WURZEL.after_cancel(notbremse)
            except tk.TclError:
                pass

        self.assertTrue(fertig.is_set(), "Der Arbeitsfaden endete nicht innerhalb von 8 s.")
        self.assertEqual([], [str(e) for e in fehler],
                         "Ausnahme im Arbeitsfaden des Assistenten.")
        erwartet = self.app._t("amprmitschnitt.no_dump_chosen")
        gefunden = any(erwartet in text for text in self._text_inhalte(fenster))
        self.assertTrue(gefunden,
                        "Der Abbruchtext fehlt im Protokoll:\n"
                        + "\n".join(self._text_inhalte(fenster)))


if __name__ == "__main__":
    unittest.main()
