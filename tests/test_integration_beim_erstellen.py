"""Tests für AMPR EMU und BACKPORT als Häkchen beim Erstellen.

In der Pfad-Karte stehen zwei Kästchen, die beim Bauen eines Backups mit
einfließen: der AMPR EMU (Bibliothek in ``fakelib/`` plus neuer
``ampr_emu.index``) und der BACKPORT (SDK-Angaben herabsetzen plus passende
Ersatzbibliotheken). Beide arbeiten immer auf einem **Dump-Ordner** – das ist
der einzige verlässliche Weg, denn jedes Zielformat entsteht aus einem Ordner.

Zwei Fehler, die dabei ans Licht kamen und mitgeprüft werden:

* Die Versionsliste sortierte ``0.3.5`` vor ``0.3.5.1``. Beim absteigenden
  Sortieren gewinnt sonst die *kürzere* Nummer, weil Python bei gleichem
  Anfang das kürzere Tupel als kleiner ansieht – als „neueste Version" wurde
  also die ältere vorausgewählt. Das galt auch für Aufgabe 7.
* ``libScePlayGo.sprx`` stammt aus einem eigenen Projekt und zählt seine
  Versionen getrennt (mitgeliefert ist 0.5). Eine Suche nach derselben
  Versionsnummer wie beim AMPR-Modul hätte nie etwas gefunden.
"""
from __future__ import annotations

import io
import os
import queue
import sys
import threading
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory

PROJEKT = Path(__file__).resolve().parent.parent
if str(PROJEKT) not in sys.path:
    sys.path.insert(0, str(PROJEKT))

from PS5ImageConverter_Pro_FINAL_revised import PS5ConverterGUI
from ps5_validator.utils import ps5_backport
from ps5_validator.utils.i18n import STRINGS


class _Var:
    """Ersatz für eine Tk-Variable."""

    def __init__(self, wert) -> None:
        self._wert = wert

    def get(self):
        return self._wert

    def set(self, wert) -> None:
        self._wert = wert


class _Kaestchen:
    """Ersatz für ein Tk-Widget, das nur ``configure`` können muss."""

    def __init__(self) -> None:
        self.zustand = ""

    def configure(self, **kw) -> None:
        self.zustand = kw.get("state", self.zustand)


def _paar(*, ampr: bool, backport: bool) -> PS5ConverterGUI:
    """Prüfling nur für ``_on_integration_changed`` – ohne Tk."""
    g = PS5ConverterGUI.__new__(PS5ConverterGUI)
    g._log_lines = []
    g._append_to_log = g._log_lines.append
    g._save_setting = lambda *_a, **_k: None
    g.ampr_integrate_var = _Var(ampr)
    g.ampr_playgo_var = _Var(True)
    g.backport_integrate_var = _Var(backport)
    g.dlc_integrate_var = _Var(False)
    g._ampr_versionsauswahl = {"0.3.5 no debug": {}}
    for name in ("ampr_version_combo", "ampr_playgo_check", "dlc_integrate_check",
                 "backport_fw_combo", "ampr_integrate_check"):
        setattr(g, name, _Kaestchen())
    return g


def _dump_anlegen(ziel: Path) -> None:
    """Legt einen kleinen Dump an, wie ihn die Integration erwartet - mit einem PS5-Programm.

    Seit dem 03.12.2026 bearbeitet der BACKPORT nur sicher erkannte PS5-Spiele. Mit der frueheren Zufalls-eboot unter CUSA00001
    blieb er gesperrt, und ``test_backport_legt_ersatzbibliotheken_dazu`` war nur noch gruen, weil der PlayGo-Stub eine .sprx in
    fakelib legte (Pruefrunde 14, gemessen).
    """
    if str(PROJEKT / "tests") not in sys.path:
        sys.path.insert(0, str(PROJEKT / "tests"))
    from test_backport import baue_elf
    (ziel / "sce_sys").mkdir(parents=True, exist_ok=True)
    (ziel / "sce_sys" / "param.json").write_text('{"titleId":"PPSA00001"}', encoding="utf-8")
    (ziel / "eboot.bin").write_bytes(baue_elf())
    (ziel / "sce_module").mkdir(exist_ok=True)
    (ziel / "sce_module" / "libc.prx").write_bytes(os.urandom(1024))


def _gui(*, ampr: bool, backport: bool, arbeitskopie: bool = False, playgo: bool = True) -> PS5ConverterGUI:
    """Baut eine Prüflings-Instanz mit gesetzten Kästchen, ohne Tk."""
    g = PS5ConverterGUI.__new__(PS5ConverterGUI)
    protokoll: list[str] = []
    g._append_to_log = protokoll.append
    g._log_lines = protokoll
    g._set_status = lambda *_a, **_k: None
    g._load_setting = lambda _k, vorgabe: vorgabe
    g._save_setting = lambda *_a, **_k: None
    g._fmt_bytes = lambda n: f"{n} B"
    # Mit **_k, weil das Vermessen der Quelle ``progress_cb``/``cancel_check``
    # mitgibt (siehe _quellgroesse_mit_meldung). Ein einarmiger Stub liess den
    # Weg ueber die Arbeitskopie an einem TypeError scheitern.
    g._get_path_size = lambda p, **_k: 0
    g.is_running = True
    g._ask_yesno_threadsafe = lambda *_a, **_k: arbeitskopie
    g.engine_output_queue = queue.Queue()
    g._embedded_mkpfs_lock = threading.RLock()
    g.ampr_integrate_var = _Var(ampr)
    g.ampr_playgo_var = _Var(playgo)
    g.backport_integrate_var = _Var(backport)
    g.dlc_integrate_var = _Var(False)
    g.backport_fw_var = _Var(str(ps5_backport.FIRMWARE_STANDARD))
    g.ampr_version_var = _Var("")
    g._integration_erledigt = False

    eintraege = g._ampr_scan_version_store(PS5ConverterGUI._ampr_bundled_store())
    g._ampr_versionsauswahl = {}
    for eintrag in eintraege:
        if eintrag["lib"] != "libSceAmpr.sprx":
            continue
        beschriftung = f"{eintrag['version']} {eintrag['variant']}".strip()
        g._ampr_versionsauswahl.setdefault(beschriftung, eintrag)
    if g._ampr_versionsauswahl:
        g.ampr_version_var.set(next(iter(g._ampr_versionsauswahl)))
    return g


class VersionssortierungTests(unittest.TestCase):
    """Die neueste Version muss oben stehen – auch bei vier Stellen."""

    def test_vierstellig_schlaegt_dreistellig(self) -> None:
        schluessel = PS5ConverterGUI._ampr_version_sort_key
        self.assertGreater(schluessel("0.3.5.1"), schluessel("0.3.5"))
        self.assertGreater(schluessel("0.2.7.6"), schluessel("0.2.7"))
        self.assertGreater(schluessel("0.3.0"), schluessel("0.2.7.6"))

    def test_gleich_lange_nummern_unveraendert(self) -> None:
        schluessel = PS5ConverterGUI._ampr_version_sort_key
        self.assertGreater(schluessel("0.3.4"), schluessel("0.3.3"))
        self.assertEqual(schluessel("0.3.4"), schluessel("0.3.4.0"))

    def test_neueste_steht_im_speicher_oben(self) -> None:
        """Oben steht die neueste Fassung von drakmor. AMPR EMU NG ist eine eigene Reihe (``_ampr_ordnen``, Nutzerwunsch 05.11.2026):
        Ihre Nummern werden nie gegen die von drakmor gerechnet - seit NG 0.5.0 (hoeher als 0.4.2.1) verglich der Test sie doch
        und schlug an (Volllauf 22.11.2026)."""
        g = _gui(ampr=True, backport=False)
        if not g._ampr_versionsauswahl:
            self.skipTest("kein AMPR-Versionsspeicher vorhanden")
        erste_beschriftung, erste = next(iter(g._ampr_versionsauswahl.items()))
        drakmor = [b for b, e in g._ampr_versionsauswahl.items() if not g._ampr_ist_ng(e)]
        if not drakmor:
            self.skipTest("keine Fassung von drakmor im Speicher")
        self.assertFalse(g._ampr_ist_ng(erste), "die Vorgabe oben ist eine Fassung von drakmor, nicht NG")
        schluessel = PS5ConverterGUI._ampr_version_sort_key
        hoechste = max(drakmor, key=lambda b: schluessel(b.split()[0]))
        self.assertEqual(schluessel(erste_beschriftung.split()[0]), schluessel(hoechste.split()[0]))
        ng = [b for b, e in g._ampr_versionsauswahl.items() if g._ampr_ist_ng(e)]
        if ng:
            # NG steht direkt unter dem Block der neuesten drakmor-Nummer, die einen normalen Bau hat (ein neuerer reiner Pack-Bau,
            # 0.4.2.2 test-pack seit 24.11.2026, steht darueber und zaehlt hier nicht), vor den aelteren Fassungen von drakmor.
            from ps5_validator.utils import ampr_assetpakete
            reihe = list(g._ampr_versionsauswahl)
            normale = [b for b in drakmor
                       if not ampr_assetpakete.variante_nur_packbau(str(g._ampr_versionsauswahl[b].get("variant") or ""))]
            neueste = schluessel(max(normale or drakmor, key=lambda b: schluessel(b.split()[0])).split()[0])
            erste_aeltere = next((i for i, b in enumerate(reihe) if b in drakmor and schluessel(b.split()[0]) < neueste), len(reihe))
            self.assertTrue(all(reihe.index(b) < erste_aeltere for b in ng), reihe)


class PlayGoZuordnungTests(unittest.TestCase):
    """PlayGo zählt eigene Versionen – gesucht wird nach der Variante."""

    def test_variante_entscheidet(self) -> None:
        g = _gui(ampr=True, backport=False)
        treffer = g._ampr_playgo_zur_version({"version": "0.3.5.1", "variant": "no debug"})
        if not treffer:
            self.skipTest("keine PlayGo-Datei mitgeliefert")
        self.assertIn("nolog", treffer.lower())

    def test_debug_bekommt_log_variante(self) -> None:
        g = _gui(ampr=True, backport=False)
        treffer = g._ampr_playgo_zur_version({"version": "0.3.2", "variant": "debug"})
        if not treffer:
            self.skipTest("keine PlayGo-Datei mitgeliefert")
        self.assertTrue(treffer.lower().endswith("libsceplaygo.sprx"))


class IntegrationsablaufTests(unittest.TestCase):
    """Was bei gesetzten Kästchen tatsächlich im Ordner landet."""

    def setUp(self) -> None:
        self._tmp = TemporaryDirectory(prefix="integration_")
        self.dump = Path(self._tmp.name) / "spiel"
        _dump_anlegen(self.dump)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def test_ohne_haekchen_bleibt_alles_wie_es_war(self) -> None:
        g = _gui(ampr=False, backport=False, playgo=False)
        vorher = sorted(p.name for p in self.dump.rglob("*"))
        self.assertEqual(g._integration_anwenden(str(self.dump)), str(self.dump))
        self.assertEqual(sorted(p.name for p in self.dump.rglob("*")), vorher)

    def test_playgo_allein_wird_eingebaut(self) -> None:
        """23.10.2026: PlayGo zaehlt als Einbau, auch ohne AMPR EMU - sonst waere das Kaestchen wirkungslos."""
        g = _gui(ampr=False, backport=False, playgo=True)
        self.assertTrue(g._integration_gewaehlt())
        if not g._ampr_versionsauswahl:
            self.skipTest("kein AMPR-Versionsspeicher vorhanden")
        self.assertEqual(g._integration_anwenden(str(self.dump)), str(self.dump))
        self.assertTrue(list(self.dump.rglob("libScePlayGo.sprx")), "Der PlayGo-Stub fehlt.")
        self.assertFalse(list(self.dump.rglob("libSceAmpr.sprx")), "AMPR EMU war nicht angehakt.")

    def test_ampr_legt_bibliothek_und_index_an(self) -> None:
        g = _gui(ampr=True, backport=False)
        if not g._ampr_versionsauswahl:
            self.skipTest("kein AMPR-Versionsspeicher vorhanden")
        ergebnis = g._integration_anwenden(str(self.dump))
        self.assertTrue(ergebnis, "".join(g._log_lines[-4:]))
        ordner = Path(ergebnis)
        fakelib = ordner / g._fakelib_ordnername()
        self.assertTrue((fakelib / "libSceAmpr.sprx").is_file(), "AMPR-Bibliothek fehlt")
        self.assertTrue((ordner / PS5ConverterGUI._AMPR_INDEX_NAME).is_file(),
                        "ampr_emu.index fehlt")

    def test_backport_legt_ersatzbibliotheken_dazu(self) -> None:
        # Ohne PlayGo-Stub: Der legte sonst selbst eine .sprx in fakelib, und der Test blieb gruen, auch wenn der BACKPORT nichts tat.
        g = _gui(ampr=False, backport=True, playgo=False)
        if not g._backport_fakelib_basis():
            self.skipTest("keine Ersatzbibliotheken mitgeliefert")
        vorher = (self.dump / "eboot.bin").read_bytes()
        ergebnis = g._integration_anwenden(str(self.dump))
        self.assertTrue(ergebnis, "".join(g._log_lines[-4:]))
        fakelib = Path(ergebnis) / g._fakelib_ordnername()
        self.assertTrue(fakelib.is_dir(), "fakelib-Ordner fehlt")
        self.assertTrue([p for p in fakelib.glob("*.sprx") if p.name != "libScePlayGo.sprx"], "keine Ersatzbibliothek kopiert")
        self.assertNotEqual(vorher, (Path(ergebnis) / "eboot.bin").read_bytes(), "das Programm wurde nicht herabgesetzt")

    def test_beide_zusammen_und_ampr_gewinnt_die_reihenfolge(self) -> None:
        """Der AMPR-Einbau muss NACH dem Backport laufen.

        Beide schreiben in denselben fakelib-Ordner. Liefe der Backport
        zuletzt, könnte er die eben eingebaute AMPR-Bibliothek überschreiben.

        Die Kombination ist ausdrücklich erlaubt: ShadowMount+ hängt genau
        ein fakelib-Verzeichnis in die Sandbox und ersetzt darin vorhandene
        Dateien durch die aus ``emulators_path``. Es ersetzt aber nur, was
        schon da ist – eine reine Backport-fakelib ohne ``libSceAmpr.sprx``
        bekommt sie nicht nachträglich. Genau deshalb gehört beides zusammen
        in den Dump.
        """
        g = _gui(ampr=True, backport=True)
        if not g._ampr_versionsauswahl:
            self.skipTest("kein AMPR-Versionsspeicher vorhanden")
        ergebnis = g._integration_anwenden(str(self.dump))
        self.assertTrue(ergebnis, "".join(g._log_lines[-6:]))

        gewaehlt = g._ampr_versionsauswahl[g.ampr_version_var.get()]
        eingebaut = Path(ergebnis) / g._fakelib_ordnername() / "libSceAmpr.sprx"
        self.assertTrue(eingebaut.is_file())
        self.assertEqual(eingebaut.stat().st_size, int(gewaehlt["size"]),
                         "Die eingebaute Datei ist nicht die gewählte Version")

    def test_der_backport_laeuft_vor_dem_ampr_einbau(self) -> None:
        """Die Reihenfolge selbst, mitgeschrieben.

        Der Test oben vergleicht nur die Groesse der eingebauten
        libSceAmpr.sprx. In Backport_Fakelibs/ liegt aber keine AMPR-Datei:
        Der Backport kann sie in keiner Reihenfolge ueberschreiben, und auch
        "AMPR vor Backport" bliebe dort gruen (Befund T20, 17.09.2026).
        """
        from unittest import mock

        g = _gui(ampr=True, backport=True)
        schritte: list = []
        with mock.patch.object(g, "_integration_backport",
                               lambda _o: schritte.append("backport") or True), \
                mock.patch.object(g, "_integration_ampr",
                                  lambda _o, nur_playgo=False: schritte.append("ampr") or True):
            self.assertTrue(g._integration_anwenden(str(self.dump)))
        self.assertEqual(schritte, ["backport", "ampr"])

    def test_kein_kaestchen_schaltet_das_andere_ab(self) -> None:
        """Beide dürfen gleichzeitig gesetzt sein.

        Eine Zeit lang schlossen sie einander aus - das beruhte auf einer
        Annahme, die die ShadowMount+-Beschreibung nicht trägt: Dort ersetzen
        die Emulator-Dateien Dateien *in* der gewählten fakelib, sie
        konkurrieren nicht mit ihr. Der Test hält fest, dass keines der
        Kästchen das andere anfasst.
        """
        for gesetzt in (True, False):
            for ampr, backport in ((True, True), (True, False),
                                   (False, True), (False, False)):
                with self.subTest(speichern=gesetzt, ampr=ampr,
                                  backport=backport):
                    g = _paar(ampr=ampr, backport=backport)
                    g._on_integration_changed(speichern=gesetzt)
                    self.assertEqual(g.ampr_integrate_var.get(), ampr)
                    self.assertEqual(g.backport_integrate_var.get(), backport)

    def test_arbeitskopie_laesst_die_quelle_unberuehrt(self) -> None:
        g = _gui(ampr=True, backport=False, arbeitskopie=True)
        if not g._ampr_versionsauswahl:
            self.skipTest("kein AMPR-Versionsspeicher vorhanden")
        g._mkdtemp = lambda prefix, dir_path=None: str(
            Path(self._tmp.name, "kopie_" + prefix).resolve())

        def _mkdtemp(prefix, dir_path=None):
            ziel = Path(self._tmp.name) / ("kopie_" + prefix)
            ziel.mkdir(parents=True, exist_ok=True)
            return str(ziel)

        g._mkdtemp = _mkdtemp
        ergebnis = g._integration_anwenden(str(self.dump), ist_quellordner=True)
        self.assertTrue(ergebnis)
        self.assertNotEqual(os.path.normcase(ergebnis), os.path.normcase(str(self.dump)))
        self.assertFalse((self.dump / g._fakelib_ordnername()).exists(),
                         "Der Quellordner wurde trotz Arbeitskopie verändert")
        self.assertTrue((Path(ergebnis) / g._fakelib_ordnername()).is_dir())

    def test_zweiter_aufruf_bleibt_wirkungslos(self) -> None:
        """Mehrstufige Wege rufen einander auf – der Einbau darf nur einmal laufen."""
        g = _gui(ampr=True, backport=False)
        if not g._ampr_versionsauswahl:
            self.skipTest("kein AMPR-Versionsspeicher vorhanden")
        self.assertTrue(g._integration_anwenden(str(self.dump)))
        zeilen_nach_erstem = len(g._log_lines)
        zweiter = g._integration_anwenden(str(self.dump))
        self.assertEqual(zweiter, str(self.dump))
        self.assertEqual(len(g._log_lines), zeilen_nach_erstem,
                         "Der zweite Aufruf hat erneut gearbeitet")


class Ps4SpielBeimErstellenTests(unittest.TestCase):
    """B2 (Gesamtpruefung 01.12.2026): Ein PS4-Spiel bekommt beim Einbau den PS4-Hinweis, nicht "keine Ersatzbibliotheken
    bereit" - und es wird nichts angefasst; der Bau laeuft weiter."""

    def test_ps4_spiel_bekommt_den_ps4_hinweis(self) -> None:
        sys.path.insert(0, str(PROJEKT / "tests"))
        from test_backport import baue_elf
        g = _gui(ampr=False, backport=True)
        g.backport_fw_var = _Var("4")
        with TemporaryDirectory() as tmp:
            spiel = Path(tmp) / "CUSA17678"
            (spiel / "sce_sys").mkdir(parents=True)
            (spiel / "sce_sys" / "param.sfo").write_bytes(b"\0PSF\x01\x01\0\0")
            # Vom Programm selbst angelegt (_ensure_param_json) - darf die Erkennung nicht kippen (B1).
            (spiel / "sce_sys" / "param.json").write_text('{"titleId":"CUSA17678"}', encoding="utf-8")
            eboot = baue_elf(ps5_sdk=0, ps4_sdk=0x07008001, plattform="ps4")
            (spiel / "eboot.bin").write_bytes(eboot)
            vorher = sorted(p.relative_to(spiel) for p in spiel.rglob("*"))
            self.assertTrue(g._integration_backport(str(spiel)))
            self.assertEqual(vorher, sorted(p.relative_to(spiel) for p in spiel.rglob("*")))
            self.assertEqual(eboot, (spiel / "eboot.bin").read_bytes())
        text = "\n".join(g._log_lines)
        # Seit 03.12.2026 nur "nur fuer PS5-Spiele" - kein Urteil "nicht noetig" (ob ein PS4-Spiel auf niedrigerer Firmware
        # startet, ist nicht belegt).
        self.assertIn(STRINGS["backport.nur_ps5_ps4"]["de"].format(titel="CUSA17678"), text)
        self.assertNotIn("nicht nötig", text)
        kein_satz = STRINGS["main.integrate_backport_no_libs"]["de"].split("{")[0].strip()
        self.assertNotIn(kein_satz, text)

    def test_unklares_programm_laeuft_ohne_backport_weiter(self) -> None:
        """Pruefung 03.12.2026, Runde 13 (Testluecke): Ist die eboot.bin nicht lesbar, gibt es keinen BACKPORT, aber den Hinweis
        mit Grund - der Bau laeuft weiter (Rueckgabe True), und nichts im Spielordner wird angefasst."""
        g = _gui(ampr=False, backport=True)
        g.backport_fw_var = _Var("4")
        with TemporaryDirectory() as tmp:
            spiel = Path(tmp) / "PPSA01234"
            (spiel / "sce_sys").mkdir(parents=True)
            (spiel / "sce_sys" / "param.json").write_text('{"titleId":"PPSA01234"}', encoding="utf-8")
            (spiel / "eboot.bin").write_bytes(b"kein Programm " * 10)

            def inhalt() -> dict:
                return {p.relative_to(spiel): p.read_bytes() for p in spiel.rglob("*") if p.is_file()}
            vorher = inhalt()
            befund = ps5_backport.backport_plattform(str(spiel))
            self.assertEqual((ps5_backport.PLATTFORM_UNKLAR, ps5_backport.GRUND_UNLESBAR), befund[:2])
            self.assertTrue(g._integration_backport(str(spiel)))
            self.assertEqual(vorher, inhalt())
            erwartet = g._backport_plattform_text(str(spiel), befund)
        self.assertTrue(erwartet)
        text = "\n".join(g._log_lines)
        self.assertIn(erwartet, text)
        kein_satz = STRINGS["main.integrate_backport_no_libs"]["de"].split("{")[0].strip()
        self.assertNotIn(kein_satz, text)


class OberflaecheTests(unittest.TestCase):
    """Die Kästchen müssen verdrahtet und beschriftet sein."""

    def test_texte_sind_zweisprachig(self) -> None:
        schluessel = [k for k in STRINGS if k.startswith("main.integrate_")]
        self.assertGreaterEqual(len(schluessel), 15)
        for name in schluessel:
            with self.subTest(schluessel=name):
                self.assertTrue(STRINGS[name].get("de"))
                self.assertTrue(STRINGS[name].get("en"))

    def test_alte_beschriftung_ist_weg(self) -> None:
        """An ihrer Stelle stehen jetzt die beiden Kästchen."""
        quelle = Path("PS5ImageConverter_Pro_FINAL_revised.py").read_text(encoding="utf-8")
        self.assertNotIn("verify_inline_title", quelle)

    def test_alle_wege_haengen_am_selben_einbau(self) -> None:
        """Jedes Zielformat muss durch _integration_anwenden gehen.

        Sonst greifen die Kästchen nur für einen Teil der Formate – genau der
        Fehler, der beim Auspacken schon dreimal auftrat.
        """
        quelle = Path("PS5ImageConverter_Pro_FINAL_revised.py").read_text(encoding="utf-8")
        for name in ("_mode_pack_folder", "_mode_folder_to_exfat", "_mode_folder_to_ffpkg",
                     "_mode_ffpfsc_to_ffpkg", "_mode_exfat_to_ffpkg", "_mode_ffpkg_to_ffpkg",
                     "_mode_ffpkg_to_exfat", "_mode_unpack_to_exfat",
                     "_mode_unpack_to_game_folder", "_mode_exfat_to_folder",
                     "_mode_ordner_einbau"):
            with self.subTest(weg=name):
                start = quelle.index(f"    def {name}(")
                naechste = quelle.index("\n    def ", start + 1)
                self.assertIn("_integration_anwenden", quelle[start:naechste],
                              f"{name} baut nichts ein")



class ArbeitskopieFortschrittTests(unittest.TestCase):
    """Beim Anlegen der Arbeitskopie muss der Balken laufen.

    Bis zum 08.09.2026 stand hier ein blankes ``shutil.copytree`` - ein
    einziger blockierender Aufruf, der nichts meldet. Die Statuszeile sagte
    "Arbeitskopie anlegen...", und dann geschah minutenlang sichtbar nichts;
    bei einem Spielordner von zig Gigabyte war nicht zu unterscheiden, ob das
    Programm arbeitet oder haengt. Abbrechen liess sich der Lauf ebenfalls
    nicht.
    """

    @classmethod
    def setUpClass(cls):
        import tkinter as tk
        try:
            cls.wurzel = tk._default_root or tk.Tk()
            cls.wurzel.withdraw()
        except Exception:                       # pragma: no cover
            raise unittest.SkipTest("keine Anzeige verfuegbar")
        cls.app = PS5ConverterGUI(cls.wurzel)

    def setUp(self):
        self.meldungen = []
        self.statuszeilen = []
        self.verlauf = []
        self.merker = self.app._set_progress
        self.app._set_progress = lambda wert, **kw: self.meldungen.append(
            (wert, kw.get("size_text")))
        self.addCleanup(setattr, self.app, "_set_progress", self.merker)

        # Die Statuszeile mitschreiben: Sie traegt seit dem 10.09.2026 die
        # laufenden Zahlen, damit _stillstand_uhr eine lange Kopie nicht
        # fuer einen Aufhaenger haelt.
        self.merker_status = self.app._set_status
        self.app._set_status = lambda t: self.statuszeilen.append(str(t))
        self.addCleanup(setattr, self.app, "_set_status", self.merker_status)

        # Und den Gesamtfortschritt, auf den der Melder jetzt schreibt.
        self.merker_teil = self.app._teilschritt_melden

        def _mit_verlauf(schluessel, anteil, spanne):
            self.merker_teil(schluessel, anteil, spanne)
            self.verlauf.append(self.app.task_progress)

        self.app._teilschritt_melden = _mit_verlauf
        self.addCleanup(setattr, self.app, "_teilschritt_melden", self.merker_teil)

        self.app.task_progress = 0.0
        self.app._teilschritt_merker = None
        # Was ``_integration_arbeitskopie`` vor der Kopie setzt.
        self.app._copy_total_bytes = 0
        self.app._copy_done_bytes = 0
        self.app._copy_total_exact = True
        self.app._copy_rate_bps = 0.0
        self.app.is_running = True

    @staticmethod
    def _baum(wurzel: Path) -> Path:
        quelle = wurzel / "quelle"
        (quelle / "a" / "tief").mkdir(parents=True)
        (quelle / "leer").mkdir()
        for i in range(12):
            (quelle / "a" / ("d%02d.bin" % i)).write_bytes(b"X" * 4096)
        (quelle / "a" / "tief" / "t.bin").write_bytes(b"Y" * 8192)
        return quelle

    def test_kopiert_vollstaendig_und_meldet_dabei(self):
        # Ohne Takt, sonst fasst er die Meldungen eines schnellen Laufs
        # zusammen und der Test saehe die Zwischenstaende nicht.
        merker = self.app._KOPIE_TAKT_SEKUNDEN
        self.app._KOPIE_TAKT_SEKUNDEN = 0.0
        self.addCleanup(setattr, self.app, "_KOPIE_TAKT_SEKUNDEN", merker)

        with TemporaryDirectory() as basis:
            quelle = self._baum(Path(basis))
            ziel = os.path.join(basis, "ziel")
            gesamt = self.app._get_path_size(str(quelle))
            self.app._kopieren_mit_fortschritt(str(quelle), ziel, gesamt)

            def dateien(w):
                return {os.path.relpath(os.path.join(r, n), w)
                        for r, _u, ns in os.walk(w) for n in ns}
            self.assertEqual(dateien(str(quelle)), dateien(ziel))
            self.assertTrue(os.path.isdir(os.path.join(ziel, "leer")),
                            "Ein leerer Unterordner ist verlorengegangen")

        # Gemessen werden die **Byte-Zaehler**, nicht die Aufrufe an
        # ``_set_progress``.
        #
        # Bis zum 10.09.2026 stand hier "werte[0] == 0.0" und
        # "werte[-1] == 100.0" - also die Zusicherung, dass die Kopie ihren
        # eigenen 0-bis-100-Wert direkt auf den Balken schreibt. Genau das war
        # der Fehler: Der Takt aus ``_update_progress_gui`` setzt 80 ms
        # spaeter wieder den Gesamtwert, und der Balken sprang zwischen beiden
        # hin und her - beim Anwender bis zu 567 Mal in einem Lauf.
        #
        # Der erste Anlauf der Behebung meldete ueber einen eigenen Weg. Auch
        # das war zu kurz gesprungen: Das Groessenfeld rechts blieb leer, weil
        # der Takt es bei jedem Durchlauf neu setzt und fuer diese Phase kein
        # Zweig greift. Seit dem 11.09.2026 fuellt die Kopie die Zaehler, die
        # der Takt ohnehin auswertet - damit laeuft der Balken **und** rechts
        # steht "Copy: x/y GB | Rest: ... | ... MB/s".
        self.assertEqual(
            [], self.meldungen,
            "Der Melder hat den Balken angefasst: %r" % (self.meldungen,))
        self.assertEqual(
            gesamt, self.app._copy_done_bytes,
            "Am Ende muss der Zaehler auf der vollen Groesse stehen.")
        self.assertTrue(self.app._copy_total_exact,
                        "Ohne das zeigt das Groessenfeld keine GB-Angabe.")
        self.assertGreater(self.app._copy_rate_bps, 0.0,
                           "Ohne Rate fehlen MB/s und Restzeit.")
        self.assertTrue(
            any("/" in z for z in self.statuszeilen),
            "Die Statuszeile trug keine laufenden Zahlen - ohne sie haelt "
            "_stillstand_uhr eine lange Kopie fuer einen Aufhaenger: %r"
            % (self.statuszeilen,))

    def test_abbruch_wirkt_sofort(self):
        with TemporaryDirectory() as basis:
            quelle = self._baum(Path(basis))
            ziel = os.path.join(basis, "ziel")
            self.app.is_running = False
            with self.assertRaises(Exception) as fehler:
                self.app._kopieren_mit_fortschritt(
                    str(quelle), ziel, self.app._get_path_size(str(quelle)))
            self.assertEqual(type(fehler.exception).__name__,
                             "_KopieAbgebrochen")

    def test_abbruch_ist_kein_schreibfehler(self):
        """Der Aufrufer muss beides unterscheiden koennen.

        Eine Entscheidung des Anwenders und eine volle Platte verlangen
        verschiedene Meldungen - deshalb ist der Abbruch kein ``OSError``.
        """
        import PS5ImageConverter_Pro_FINAL_revised as modul
        self.assertFalse(issubclass(modul._KopieAbgebrochen, OSError))

    def test_kein_blankes_copytree_mehr(self):
        """Gegenprobe zur Bauart.

        Ohne sie koennte jemand den Aufruf "vereinfachen" und dieselbe
        stumme Wartezeit wieder einbauen.
        """
        import ast
        quelle = (Path(__file__).resolve().parent.parent
                  / "PS5ImageConverter_Pro_FINAL_revised.py").read_text(
                      encoding="utf-8")
        for knoten in ast.walk(ast.parse(quelle)):
            if (isinstance(knoten, ast.FunctionDef)
                    and knoten.name == "_integration_arbeitskopie"):
                text = ast.unparse(knoten)
                self.assertNotIn("copytree", text)
                self.assertIn("_kopieren_mit_fortschritt", text)
                return
        self.fail("_integration_arbeitskopie heisst nicht mehr so - dieser "
                  "Test misst dann nichts.")

class IntegrationsLueckenTests(unittest.TestCase):
    """Kein Konvertierungsweg darf die Kaestchen stillschweigend uebergehen.

    Am 08.09.2026 an echten Sicherungen gemessen - je zweimal derselbe Lauf,
    einmal ohne und einmal mit gesetzten Haken, verglichen wurden die
    Protokollmarker und die Dateizahl:

    | Weg                    | ohne | mit                     | greift |
    | ---------------------- | ---- | ----------------------- | ------ |
    | .exFAT  -> .ffpfsc     | -    | -                       | nein   |
    | .ffpkg  -> .ffpfsc     | -    | -                       | nein   |
    | .ffpkg  -> Dump-Ordner | 191  | 191                     | nein   |
    | .exFAT  -> Dump-Ordner | 191  | 200, ampr+backport+index | ja    |
    | .ffpfsc -> .ffpfs      | -    | ampr+backport+index      | ja    |

    Die letzten beiden Zeilen sind die Gegenprobe: Ohne sie wuesste man
    nicht, ob die Messung ueberhaupt etwas sieht.

    Zwei verschiedene Ursachen, deshalb zwei verschiedene Behebungen:

    * ``.ffpkg`` -> Dump-Ordner **kann** einbauen und tat es nur nicht. Das
      Gegenstueck fuer die .exFAT macht es seit jeher. Nachgeholt.
    * Die beiden ``.ffpfsc``-Wege huellen das Abbild als Ganzes ein und
      oeffnen seinen Inhalt nie. Dort *kann* nichts eingebaut werden - der
      Anwender muss es aber erfahren, statt ein Backup ohne AMPR EMU zu
      bekommen und es fuer eines mit zu halten.
    """

    @classmethod
    def setUpClass(cls):
        cls.quelle = (Path(__file__).resolve().parent.parent
                      / "PS5ImageConverter_Pro_FINAL_revised.py"
                      ).read_text(encoding="utf-8")

    def _rumpf(self, name: str) -> str:
        import ast
        baum = ast.parse(self.quelle)
        for knoten in ast.walk(baum):
            if isinstance(knoten, ast.FunctionDef) and knoten.name == name:
                return ast.unparse(knoten)
        self.fail("%s gibt es nicht mehr" % name)

    def test_ffpkg_nach_ordner_baut_ein(self):
        self.assertIn("_integration_anwenden", self._rumpf("_mode_ffpkg_to_folder"),
                      "Aufgabe 4 nach Dump-Ordner laesst AMPR EMU und "
                      "BACKPORT wieder weg.")

    def test_exfat_nach_ordner_baut_weiterhin_ein(self):
        """Anker: das Gegenstueck, an dem der Fehlende gemessen wurde."""
        self.assertIn("_integration_anwenden", self._rumpf("_mode_exfat_to_folder"))

    def test_die_einhuellenden_wege_stehen_in_der_liste(self):
        import PS5ImageConverter_Pro_FINAL_revised as APP
        wege = APP.PS5ConverterGUI._EINHUELLENDE_WEGE
        self.assertIn(("exfat", "ffpfsc"), wege)
        self.assertIn(("ffpkg", "ffpfsc"), wege)

    def test_die_liste_enthaelt_nur_wirklich_einhuellende_wege(self):
        """Wer hier etwas einträgt, unterdrueckt den Einbau nicht - er warnt
        nur. Steht ein Weg faelschlich drin, warnt das Programm, obwohl der
        Einbau laeuft. Geprueft wird deshalb, dass die genannten Modi das
        Abbild wirklich als eine Datei einbetten.
        """
        for name in ("_mode_pack_file", "_mode_ffpkg_to_ffpfsc"):
            with self.subTest(modus=name):
                rumpf = self._rumpf(name)
                self.assertIn("'pack', 'file'", rumpf.replace('"', "'"),
                              "%s bettet nicht mehr als einzelne Datei ein" % name)
                self.assertNotIn("_integration_anwenden", rumpf)

    def test_die_vorpruefung_fragt(self):
        """Seit dem 12.09.2026 ist aus der Warnung eine Rueckfrage geworden.

        Vorher warnte das Programm nur und machte weiter - heraus kam ein
        Abbild ohne die angehakten Bestandteile. Jetzt entscheidet der
        Anwender: Dump-Ordner statt Container, oder Schluss.
        """
        rumpf = self._rumpf("_umhuellenden_weg_klaeren")
        self.assertIn("_EINHUELLENDE_WEGE", rumpf)
        self.assertIn("_integration_gewaehlt", rumpf,
                      "Ohne diese Bedingung fragt das Programm auch den, "
                      "der gar nichts einbauen wollte.")
        self.assertIn("dialog.msg.umhuellt_ordner_frage", rumpf)

    def test_die_rueckfrage_haengt_wirklich_im_ablauf(self):
        """Die Verdrahtung, nicht nur die Methode.

        Eine Pruefung, die ``_umhuellenden_weg_klaeren`` direkt aufruft, bleibt
        auch dann gruen, wenn niemand die Methode mehr benutzt. Genau so ist
        am 12.09.2026 eine Gegenprobe durchgerutscht: Der Aufruf war aus
        ``_launch_task`` entfernt, und neun Pruefungen meldeten weiter alles
        in Ordnung.
        """
        rumpf = self._rumpf("_launch_task")
        self.assertIn("_umhuellenden_weg_klaeren", rumpf,
                      "Die Rueckfrage wird nirgends mehr gestellt.")
        self.assertIn("return", rumpf)

    def test_die_texte_gibt_es_in_beiden_sprachen(self):
        from ps5_validator.utils import i18n
        for schluessel in ("dialog.title.umhuellt_ordner",
                           "dialog.msg.umhuellt_ordner_frage",
                           "log.umhuellt_ordner_gewaehlt",
                           "log.umhuellt_abgebrochen",
                           "log.umhuellt_cli",
                           "log.umhuellt_neu_packen_gewaehlt"):
            eintrag = i18n.STRINGS.get(schluessel)
            self.assertIsNotNone(eintrag, schluessel)
            for sprache in i18n.SUPPORTED_LANGUAGES:
                self.assertTrue(eintrag.get(sprache), "%s/%s" % (schluessel, sprache))


class NeuPackenWeicheTests(unittest.TestCase):
    """Ja in der Rueckfrage fuehrt wirklich ueber den Dump-Ordner zur .ffpfsc.

    Am 13.09.2026 gewuenscht: Wird .exFAT (oder .ffpkg) nach .ffpfsc mit
    AMPR EMU gewaehlt und muss dafuer erst ein Dump-Ordner entstehen, soll er
    danach selbst zu .ffpfsc gepackt werden - ohne dass der Anwender
    Aufgabe 1 hinterherschickt.
    """

    @staticmethod
    def _weiche(neu_packen):
        g = PS5ConverterGUI.__new__(PS5ConverterGUI)
        g._umhuellt_neu_packen = neu_packen
        g._append_to_log = lambda *_a, **_k: None
        g.aufrufe = []

        def _merken(name):
            def _aufruf(src, dst, **kw):
                g.aufrufe.append((name, src, dst, kw))
                return True
            return _aufruf

        g._mode_pack_file = _merken("einhuellen_exfat")
        g._mode_ffpkg_to_ffpfsc = _merken("einhuellen_ffpkg")
        g._mode_abbild_zu_ffpfs = _merken("ueber_dump_ordner")
        return g

    def test_ja_fuehrt_exfat_ueber_den_dump_ordner(self):
        g = self._weiche(True)
        self.assertTrue(g._execute_conversion_by_type("exfat", "ffpfsc", "x.exfat", "Z"))
        self.assertEqual(
            [("ueber_dump_ordner", "x.exfat", "Z",
              {"quelle": "exfat", "uncompressed": False})], g.aufrufe)

    def test_ja_fuehrt_ffpkg_ueber_den_dump_ordner(self):
        g = self._weiche(True)
        self.assertTrue(g._execute_conversion_by_type("ffpkg", "ffpfsc", "x.ffpkg", "Z"))
        self.assertEqual(
            [("ueber_dump_ordner", "x.ffpkg", "Z",
              {"quelle": "ffpkg", "uncompressed": False})], g.aufrufe)

    def test_ohne_ja_bleibt_es_beim_schnellen_einhuellen(self):
        g = self._weiche(False)
        g._execute_conversion_by_type("exfat", "ffpfsc", "x.exfat", "Z")
        g._execute_conversion_by_type("ffpkg", "ffpfsc", "x.ffpkg", "Z")
        self.assertEqual(["einhuellen_exfat", "einhuellen_ffpkg"],
                         [aufruf[0] for aufruf in g.aufrufe])

    def test_sammelfrage_je_spiel_packt_nur_die_quelle_mit_einbau_neu(self):
        """Gesamtpruefung 01.12.2026, R3: Hat die Sammelfrage AMPR EMU nur fuer Spiel A eingeschaltet, wird B eingehuellt."""
        g = self._weiche(True)
        g._batch_je_spiel = {"A.exfat": {"ampr_integrate_var": True}}
        for typ, quelle, mit_einbau in (("exfat", "A.exfat", True), ("exfat", "B.exfat", False), ("ffpkg", "C.ffpkg", False)):
            # Wie _batch_emu_anwenden: der Stand dieses Spiels.
            g._integration_gewaehlt = lambda an=mit_einbau: an
            g._execute_conversion_by_type(typ, "ffpfsc", quelle, "Z")
        self.assertEqual(["ueber_dump_ordner", "einhuellen_exfat", "einhuellen_ffpkg"],
                         [aufruf[0] for aufruf in g.aufrufe])

    def test_ffpfs_bleibt_unveraendert(self):
        """Anker: Der unkomprimierte Weg ging schon immer ueber den Ordner."""
        g = self._weiche(False)
        g._execute_conversion_by_type("exfat", "ffpfs", "x.exfat", "Z")
        self.assertEqual([("ueber_dump_ordner", "x.exfat", "Z", {"quelle": "exfat"})],
                         g.aufrufe)

    def test_die_kette_packt_komprimiert_und_raeumt_den_ordner_weg(self):
        with TemporaryDirectory() as ziel:
            g = PS5ConverterGUI.__new__(PS5ConverterGUI)
            g._append_to_log = lambda *_a, **_k: None
            g._t = lambda s, **_w: s
            temp = {}

            def _mkdtemp(prefix, dir_path):
                pfad = os.path.join(dir_path, prefix + "probe")
                os.makedirs(pfad)
                temp["pfad"] = pfad
                return pfad

            def _entpacken(src, temp_root, progress_task_index=None):
                os.makedirs(os.path.join(temp_root, "Spiel", "sce_sys"))
                return True

            gepackt = []
            g._mkdtemp = _mkdtemp
            g._mode_exfat_to_folder = _entpacken
            g._integration_anwenden = lambda ordner, **_k: ordner
            g._mode_pack_folder = lambda ordner, dst, uncompressed=False: (
                gepackt.append((os.path.basename(ordner), dst, uncompressed)) or True)

            self.assertTrue(g._mode_abbild_zu_ffpfs(
                os.path.join(ziel, "Spiel.exfat"), ziel, quelle="exfat",
                uncompressed=False))
            self.assertEqual([("Spiel", ziel, False)], gepackt,
                             "Nicht komprimiert gepackt - dann entstuende .ffpfs.")
            self.assertIn("ffpfsc", os.path.basename(temp["pfad"]))
            self.assertFalse(os.path.exists(temp["pfad"]),
                             "Der voruebergehende Dump-Ordner blieb liegen.")

    def test_die_befehlszeile_gibt_die_schalter_weiter(self):
        """Bis zum 13.09.2026 kamen vier Schalter nur im FTP-Index-Weg an.

        ``_run_cli`` - der Weg fuer jede Aufgabe - setzte die Merker nie, und
        ``--umhuellt-als-ordner``, ``--param-json-reparieren``,
        ``--param-json-online`` und ``--ampr-index-trotz-assets`` blieben dort
        wirkungslos. Die Pruefung auf verwaiste Attribute sah das nicht, weil
        sie jede Zuweisung irgendwo in der Datei gelten laesst. Beide Wege
        rufen jetzt dieselbe Stelle.
        """
        import argparse
        import ast

        import PS5ImageConverter_Pro_FINAL_revised as APP

        args = argparse.Namespace(
            param_json_reparieren=True, param_json_online=True,
            ampr_index_trotz_assets=True, umhuellt_als_ordner=True,
            umhuellt_neu_packen=True)
        traeger = type("Traeger", (), {})()
        APP._cli_schalter_uebernehmen(traeger, args)
        for name in ("_cli_param_repair", "_cli_param_online", "_cli_ampr_assets",
                     "_cli_umhuellt_ordner", "_cli_umhuellt_neu_packen"):
            self.assertIs(True, getattr(traeger, name, None), name)

        baum = ast.parse((PROJEKT / "PS5ImageConverter_Pro_FINAL_revised.py")
                         .read_text(encoding="utf-8"))
        rufer = {k.name for k in ast.walk(baum)
                 if isinstance(k, ast.FunctionDef)
                 and any(isinstance(a, ast.Call)
                         and getattr(a.func, "id", "") == "_cli_schalter_uebernehmen"
                         for a in ast.walk(k))}
        self.assertIn("_run_cli", rufer, "Der Aufgabenweg gibt die Schalter nicht weiter.")
        self.assertIn("_run_cli_ampr_ftp_index", rufer)


class UmhuellenderWegTests(unittest.TestCase):
    """Wenn die Integration auf einem Weg nicht greifen kann, wird gefragt.

    Auf den Wegen ``.exFAT -> .ffpfsc`` und ``.ffpkg -> .ffpfsc`` wandert das
    Abbild als **eine Datei** in den Container; sein Inhalt wird nie geöffnet.
    Was in der Pfad-Karte angehakt ist, kann dort nicht eingebaut werden.

    Bis zum 12.09.2026 stand darüber nur eine Warnung, und der Lauf ging
    weiter. Heraus kam ein Abbild **ohne** AMPR EMU und BACKPORT, und nichts
    unterschied es von einem mit. Seitdem entscheidet der Anwender - bis zum
    13.09.2026 hiess Ja "Dump-Ordner statt Container", seither "entpacken,
    einbauen und wieder zu .ffpfsc packen"; Nein heisst Schluss.
    """

    def _gui(self, *, ampr=True, backport=False, antwort=True, cli=False,
             cli_schalter=False, cli_neu_packen=False, zielformat="ffpfsc"):
        g = PS5ConverterGUI.__new__(PS5ConverterGUI)
        g._log_lines = []
        g._append_to_log = g._log_lines.append
        g._t = lambda s, **w: (s + " " + " ".join(
            "%s=%s" % (k, v) for k, v in sorted(w.items()))).strip()
        g.ampr_integrate_var = _Var(ampr)
        g.backport_integrate_var = _Var(backport)
        g.dlc_integrate_var = _Var(False)
        g.target_format = _Var("format.%s" % zielformat)
        g._gefragt = []

        def _frage(titel, text, **kw):
            g._gefragt.append((titel, text))
            return antwort

        g._ask_yesno_threadsafe = _frage
        g._cli_mode = cli
        g._cli_umhuellt_ordner = cli_schalter
        g._cli_umhuellt_neu_packen = cli_neu_packen
        return g

    def test_ja_packt_danach_selbst_neu(self):
        """Seit dem 13.09.2026 fuehrt Ja bis zur .ffpfsc, nicht nur zum Ordner.

        Der Anwender wollte Aufgabe 1 nicht mehr selbst hinterherschicken
        muessen. Das Zielformat bleibt deshalb stehen; die Weiche in
        ``_execute_conversion_by_type`` liest den Merker.
        """
        g = self._gui(antwort=True)
        self.assertTrue(g._umhuellenden_weg_klaeren("pack_file", "x.exfat", "ffpfsc"))
        self.assertTrue(g._gefragt, "Es wurde gar nicht gefragt.")
        self.assertTrue(g._umhuellt_neu_packen, "Der Merker fuer die Kette fehlt.")
        self.assertEqual("format.ffpfsc", g.target_format.get(),
                         "Das Zielformat darf nicht mehr auf den Dump-Ordner springen.")
        self.assertTrue(any("umhuellt_neu_packen_gewaehlt" in z for z in g._log_lines),
                        "Der Weg steht nicht im Protokoll.")

    def test_ja_gilt_auch_fuer_ffpkg(self):
        g = self._gui(antwort=True)
        self.assertTrue(g._umhuellenden_weg_klaeren("ffpkg_to_ffpfsc", "x.ffpkg", "ffpfsc"))
        self.assertTrue(g._umhuellt_neu_packen)

    def test_nein_beendet_die_aufgabe(self):
        g = self._gui(antwort=False)
        self.assertFalse(g._umhuellenden_weg_klaeren("pack_file", "x.exfat", "ffpfsc"))
        self.assertEqual("format.ffpfsc", g.target_format.get(),
                         "Bei Nein darf nichts umgestellt werden.")
        self.assertFalse(g._umhuellt_neu_packen)
        self.assertTrue(any("umhuellt_abgebrochen" in z for z in g._log_lines),
                        "Der Abbruch steht nicht im Protokoll.")

    def test_ein_frueheres_ja_wirkt_nicht_nach(self):
        """Ein Ja gilt fuer einen Lauf - nicht fuer den naechsten ohne Haken."""
        g = self._gui(antwort=True)
        g._umhuellenden_weg_klaeren("pack_file", "x.exfat", "ffpfsc")
        g.ampr_integrate_var = _Var(False)
        self.assertTrue(g._umhuellenden_weg_klaeren("pack_file", "x.exfat", "ffpfsc"))
        self.assertFalse(g._umhuellt_neu_packen,
                         "Der Merker vom vorigen Lauf wirkt weiter.")

    def test_ein_ja_zur_empfehlung_im_lauf_fuehrt_ueber_den_dump_ordner(self):
        """Gesamtpruefung 28.11.2026 (E2): Beim Start ohne Haken fragte niemand nach dem Weg. Ein "Ja" zur BACKPORT-Empfehlung im
        Lauf schaltete den Einbau ein, die Weiche nahm aber das Einhuellen - das Abbild kam unveraendert in den Container."""
        g = self._gui(ampr=False, antwort=True)
        self.assertTrue(g._umhuellenden_weg_klaeren("pack_file", "x.exfat", "ffpfsc"))
        self.assertEqual([], g._gefragt, "ohne Haken wird beim Start nicht gefragt")
        g._lauf_zielformat = "ffpfsc"
        g.backport_integrate_var = _Var(True)           # das "Ja" zur Empfehlung im Lauf
        self.assertTrue(g._umhuellung_nach_den_rueckfragen("pack_file", "x.exfat"))
        self.assertEqual(1, len(g._gefragt))
        self.assertTrue(g._umhuellt_neu_packen, "der Einbau kaeme sonst nie ins Abbild")

    def test_die_sammelfrage_zaehlt_als_gewaehlter_einbau(self):
        """Runde 2: In der Sammelkonvertierung schaltet das "Ja" den Einbau nur je Spiel ein (_batch_je_spiel) - die Nachklaerung
        sah es nicht, und das Abbild wurde unveraendert eingehuellt."""
        g = self._gui(ampr=False, antwort=True)
        g._batch_sources = ["x.exfat"]
        g._detect_source_format = lambda p: "exfat"
        g._detect_source_type = lambda p: "exfat"
        g._selbstziel_erlaubt = lambda: False
        g._lauf_zielformat = "ffpfsc"
        g._batch_je_spiel = {}
        self.assertTrue(g._umhuellung_nach_den_rueckfragen("batch_convert", "x.exfat"))
        self.assertEqual([], g._gefragt, "ohne Einbau keine Frage")
        g._batch_je_spiel = {"x.exfat": {"ampr_integrate_var": True}}
        self.assertTrue(g._umhuellung_nach_den_rueckfragen("batch_convert", "x.exfat"))
        self.assertEqual(1, len(g._gefragt))
        self.assertTrue(g._umhuellt_neu_packen)

    def test_die_sammelfrage_zaehlt_nur_fuer_ihr_spiel(self):
        """Runde 3: Ein Ordner-Spiel mit AMPR EMU per Sammelfrage loeste die Frage auch fuer eine .exfat ohne Einbau aus."""
        g = self._gui(ampr=False, antwort=True)
        g._batch_sources = ["A_ordner", "B.exfat"]
        g._detect_source_format = lambda p: "exfat" if p.endswith(".exfat") else "folder"
        g._detect_source_type = lambda p: "exfat" if p.endswith(".exfat") else "folder"
        g._selbstziel_erlaubt = lambda: False
        g._lauf_zielformat = "ffpfsc"
        g._batch_je_spiel = {"A_ordner": {"ampr_integrate_var": True}}
        self.assertTrue(g._umhuellung_nach_den_rueckfragen("batch_convert", "A_ordner"))
        self.assertEqual([], g._gefragt, "B.exfat bekommt nichts eingebaut - keine Frage")
        self.assertFalse(g._umhuellt_neu_packen)

    def test_die_sammelfrage_gilt_auch_fuer_ein_spiel_im_zielformat(self):
        """Gesamtpruefung 01.12.2026, Runde 3: Die Nachklaerung laeuft im Arbeitsfaden. Dort las ``_selbstziel_erlaubt`` nur den
        Merker, den ``_umhuellenden_weg_klaeren`` gerade zurueckgesetzt hatte - ein Spiel, das schon im Zielformat vorlag und
        per Sammelfrage AMPR EMU bekam, wurde als "bereits im Zielformat" uebersprungen."""
        import threading

        def _im_faden(g, quelle):
            ergebnis = []
            faden = threading.Thread(target=lambda: ergebnis.append(g._umhuellung_nach_den_rueckfragen("batch_convert", quelle)))
            faden.start()
            faden.join(10)
            return ergebnis

        g = self._gui(ampr=False, antwort=True)
        g._tk_wert = lambda name, vorgabe=None: False        # kein Kaestchen gesetzt (im Faden ohne Tk)
        g._batch_sources = ["A.ffpfsc", "B.ffpfsc"]
        g._detect_source_format = lambda p: "ffpfsc"
        g._detect_source_type = lambda p: "ffpfsc"
        g._lauf_zielformat = "ffpfsc"
        g._batch_je_spiel = {"A.ffpfsc": {"ampr_integrate_var": True}}
        self.assertEqual([True], _im_faden(g, "A.ffpfsc"))
        self.assertTrue(g._umhuellt_neu_packen, "A bekaeme seinen Einbau nie - es wuerde uebersprungen")
        self.assertEqual([], g._gefragt, "ein Selbst-Ziel ist immer der Neu-Bau-Weg - keine Frage")
        # Ohne Eintrag der Sammelfrage bleibt es im Faden wie bisher: kein Neu-Packen
        g = self._gui(ampr=False, antwort=True)
        g._tk_wert = lambda name, vorgabe=None: False
        g._batch_sources = ["A.ffpfsc"]
        g._detect_source_format = lambda p: "ffpfsc"
        g._detect_source_type = lambda p: "ffpfsc"
        g._lauf_zielformat = "ffpfsc"
        g._batch_je_spiel = {"A.ffpfsc": {"ampr_integrate_var": False}}
        self.assertEqual([True], _im_faden(g, "A.ffpfsc"))
        self.assertFalse(g._umhuellt_neu_packen)

    def test_die_sammelantworten_gelten_je_lauf(self):
        import ast
        quelle = (Path(__file__).resolve().parent.parent / "PS5ImageConverter_Pro_FINAL_revised.py").read_text(encoding="utf-8")
        start = next(k for k in ast.walk(ast.parse(quelle)) if isinstance(k, ast.FunctionDef) and k.name == "_launch_task")
        text = ast.unparse(start)
        self.assertLess(text.index("self._batch_je_spiel = {}"), text.index("_umhuellenden_weg_klaeren"))
        # Runde 4: erst hinter den Sperren - ein abgewiesener Start leerte sonst die Tabelle eines laufenden Laufs
        self.assertLess(text.index("self._vorgang_laeuft_noch()"), text.index("self._batch_je_spiel = {}"))
        self.assertLess(text.index("_archiv_laeuft"), text.index("self._batch_je_spiel = {}"))

    def test_die_sammelergebnisse_gelten_je_lauf(self):
        """Runde 6: task_batch_results blieb nach einer Sammelkonvertierung stehen - "Senden nach Erfolg" bot nach einer einzelnen
        Umwandlung die alten Sammelergebnisse an statt des neuen Ergebnisses."""
        import ast
        from unittest import mock

        import PS5ImageConverter_Pro_FINAL_revised as APP
        quelle = (Path(__file__).resolve().parent.parent / "PS5ImageConverter_Pro_FINAL_revised.py").read_text(encoding="utf-8")
        start = next(k for k in ast.walk(ast.parse(quelle)) if isinstance(k, ast.FunctionDef) and k.name == "_launch_task")
        text = ast.unparse(start)
        self.assertIn("self.task_batch_results = []", text)
        # erst hinter den Sperren - ein abgewiesener Start leerte sonst die Liste eines laufenden Laufs (wie Runde 4)
        self.assertLess(text.index("self._vorgang_laeuft_noch()"), text.index("self.task_batch_results = []"))
        self.assertLess(text.index("_archiv_laeuft"), text.index("self.task_batch_results = []"))
        # Mit geleerter Liste gilt das Ergebnis dieses Laufs, mit gefuellter die Sammlung.
        g = PS5ConverterGUI.__new__(PS5ConverterGUI)
        g._t = lambda schluessel, **werte: "%s %s" % (schluessel, werte)
        g.task_final_output_path = os.path.join("D:" + os.sep, "Neu.ffpfsc")
        g.task_batch_results = []
        with mock.patch.object(APP.messagebox, "askyesno", return_value=False) as frage:
            g._nach_erfolg_senden_fragen()
        self.assertIn("Neu.ffpfsc", frage.call_args[0][1])
        g.task_batch_results = [{"output": os.path.join("D:" + os.sep, "Alt.ffpfsc"), "ok": True}]
        with mock.patch.object(APP.messagebox, "askyesno", return_value=False) as frage:
            g._nach_erfolg_senden_fragen()
        self.assertIn("Alt.ffpfsc", frage.call_args[0][1])

    def test_das_alte_ergebnis_weicht_erst_nach_den_rueckfragen(self):
        """Runde 3: Das vorhandene Ergebnis wurde vor den Rueckfragen geloescht - auf "Nein" war es weg und nichts Neues entstand."""
        import ast
        import re
        quelle = (Path(__file__).resolve().parent.parent / "PS5ImageConverter_Pro_FINAL_revised.py").read_text(encoding="utf-8")
        lauf = next(k for k in ast.walk(ast.parse(quelle)) if isinstance(k, ast.FunctionDef) and k.name == "_run_engine_thread")
        text = ast.unparse(lauf)
        self.assertRegex(text, r"weiter = self\._umhuellung_nach_den_rueckfragen\(mode, src\)[\s\S]*?"
                               r"if weiter and altes_ergebnis and self\.is_running:\s*"
                               r"weiter = self\._altes_ergebnis_entfernen\(altes_ergebnis\)")
        # Runde 5: nach ABBRECHEN in den Rueckfragen keine Umwandlung (sie raeumte das alte Ergebnis sonst anders weg)
        self.assertRegex(text, r"if weiter and self\.is_running:\s*self\._quellbericht_ins_protokoll\(mode, src\)\s*"
                               r"success = self\._run_flexible_conversion\(mode, src, dst\)")
        self.assertTrue(re.search(r"elif mode in \([^)]*'universal_convert'[^)]*\):\s*altes_ergebnis = output_exists_path", text))

    def test_altes_ergebnis_entfernen(self):
        import shutil
        import tempfile
        g = self._gui()
        tmp = tempfile.mkdtemp(prefix="altes_ergebnis_")
        self.addCleanup(shutil.rmtree, tmp, True)
        datei = os.path.join(tmp, "Spiel.ffpfsc")
        ordner = os.path.join(tmp, "Spiel")
        open(datei, "wb").close()
        os.makedirs(os.path.join(ordner, "sce_sys"))
        self.assertTrue(g._altes_ergebnis_entfernen(datei))
        self.assertTrue(g._altes_ergebnis_entfernen(ordner))
        self.assertFalse(os.path.exists(datei) or os.path.exists(ordner))
        self.assertTrue(g._altes_ergebnis_entfernen(os.path.join(tmp, "gibt_es_nicht")))

    def test_nein_im_lauf_ist_ein_abbruch_kein_fehlschlag(self):
        """Runde 2: "Nein" endete im Fehlerzweig ("Konvertierung fehlgeschlagen") - die Frage verspricht ein Ende ohne Schreiben."""
        import ast
        quelle = (Path(__file__).resolve().parent.parent / "PS5ImageConverter_Pro_FINAL_revised.py").read_text(encoding="utf-8")
        baum = ast.parse(quelle)
        muster = {
            "_run_engine_thread": r"weiter = self\._umhuellung_nach_den_rueckfragen\(mode, src\)\s*if not weiter:\s*"
                                  r"self\.is_running = False",
            "_run_flexible_conversion": r"if not self\._umhuellung_nach_den_rueckfragen\(mode, src\):\s*"
                                        r"self\._param_batch_aktiv = False\s*self\.is_running = False",
        }
        for name, regel in muster.items():
            with self.subTest(methode=name):
                methode = next(k for k in ast.walk(baum) if isinstance(k, ast.FunctionDef) and k.name == name)
                self.assertRegex(ast.unparse(methode), regel)

    def test_nein_nach_der_empfehlung_beendet_den_lauf(self):
        g = self._gui(ampr=False, antwort=False)
        g._lauf_zielformat = "ffpfsc"
        g.backport_integrate_var = _Var(True)
        self.assertFalse(g._umhuellung_nach_den_rueckfragen("pack_file", "x.exfat"))
        self.assertFalse(g._umhuellt_neu_packen)

    def test_schon_geklaert_wird_nicht_noch_einmal_gefragt(self):
        g = self._gui(antwort=True)
        self.assertTrue(g._umhuellenden_weg_klaeren("pack_file", "x.exfat", "ffpfsc"))
        g._lauf_zielformat = "ffpfsc"
        self.assertTrue(g._umhuellung_nach_den_rueckfragen("pack_file", "x.exfat"))
        self.assertEqual(1, len(g._gefragt), "die Frage kam doppelt")

    def test_die_klaerung_haengt_im_lauf_nach_den_rueckfragen(self):
        import ast
        quelle = (Path(__file__).resolve().parent.parent / "PS5ImageConverter_Pro_FINAL_revised.py").read_text(encoding="utf-8")
        baum = ast.parse(quelle)
        for name in ("_run_engine_thread", "_run_flexible_conversion"):
            with self.subTest(methode=name):
                methode = next((k for k in ast.walk(baum) if isinstance(k, ast.FunctionDef) and k.name == name), None)
                self.assertIsNotNone(methode)
                aufrufe = [k.func.attr for k in ast.walk(methode)
                           if isinstance(k, ast.Call) and isinstance(k.func, ast.Attribute)]
                self.assertIn("_umhuellung_nach_den_rueckfragen", aufrufe)

    def test_cli_neu_packen_schalter_geht_den_weg_von_ja(self):
        g = self._gui(cli=True, cli_neu_packen=True)
        self.assertTrue(g._umhuellenden_weg_klaeren("pack_file", "x.exfat", "ffpfsc"))
        self.assertEqual([], g._gefragt, "Im CLI darf kein Fenster aufgehen.")
        self.assertTrue(g._umhuellt_neu_packen)
        self.assertEqual("format.ffpfsc", g.target_format.get())

    def test_cli_neu_packen_hat_vorrang_vor_ordner(self):
        g = self._gui(cli=True, cli_schalter=True, cli_neu_packen=True)
        self.assertTrue(g._umhuellenden_weg_klaeren("pack_file", "x.exfat", "ffpfsc"))
        self.assertTrue(g._umhuellt_neu_packen)
        self.assertEqual("format.ffpfsc", g.target_format.get())

    def test_ohne_haekchen_wird_nicht_gefragt(self):
        """Wer nichts einbauen will, soll auch nichts entscheiden muessen."""
        g = self._gui(ampr=False, backport=False)
        self.assertTrue(g._umhuellenden_weg_klaeren("pack_file", "x.exfat", "ffpfsc"))
        self.assertEqual([], g._gefragt)
        self.assertEqual("format.ffpfsc", g.target_format.get())

    def test_unbetroffener_weg_wird_nicht_gefragt(self):
        """Aus einem Dump-Ordner heraus greift die Integration ja."""
        g = self._gui(zielformat="ffpfsc")
        self.assertTrue(g._umhuellenden_weg_klaeren("pack_folder", "ordner", "ffpfsc"))
        self.assertEqual([], g._gefragt)

    def test_backport_allein_reicht_fuer_die_frage(self):
        g = self._gui(ampr=False, backport=True, antwort=False)
        self.assertFalse(g._umhuellenden_weg_klaeren("pack_file", "x.exfat", "ffpfsc"))
        self.assertTrue(g._gefragt)

    def test_cli_ohne_schalter_endet(self):
        """Ohne Fenster entscheidet ein eigener Schalter - nicht --yes."""
        g = self._gui(cli=True, cli_schalter=False)
        self.assertFalse(g._umhuellenden_weg_klaeren("pack_file", "x.exfat", "ffpfsc"))
        self.assertEqual([], g._gefragt, "Im CLI darf kein Fenster aufgehen.")
        self.assertTrue(any("umhuellt_cli" in z for z in g._log_lines),
                        "Der Grund steht nicht im Protokoll.")

    def test_cli_mit_schalter_baut_den_ordner(self):
        g = self._gui(cli=True, cli_schalter=True)
        self.assertTrue(g._umhuellenden_weg_klaeren("pack_file", "x.exfat", "ffpfsc"))
        self.assertEqual("format.folder", g.target_format.get())

    def test_beide_bekannten_wege_sind_erfasst(self):
        """Die Liste selbst - sonst faellt ein Weg still heraus."""
        self.assertIn(("exfat", "ffpfsc"), PS5ConverterGUI._EINHUELLENDE_WEGE)
        self.assertIn(("ffpkg", "ffpfsc"), PS5ConverterGUI._EINHUELLENDE_WEGE)

    def test_preflight_warnt_nicht_mehr_doppelt(self):
        """Aus der Warnung ist eine Entscheidung geworden - nicht beides."""
        import ast
        with io.open(PS5ConverterGUI.__module__ and
                     str(PROJEKT / "PS5ImageConverter_Pro_FINAL_revised.py"),
                     encoding="utf-8", errors="replace") as fh:
            baum = ast.parse(fh.read())
        knoten = next(k for k in ast.walk(baum)
                      if isinstance(k, ast.FunctionDef)
                      and k.name == "_run_preflight_checks")
        text = ast.unparse(knoten)
        self.assertNotIn("preflight.integration_umhuellt", text,
                         "Der Fall steht noch in der Vorabpruefung - der "
                         "Anwender saehe Warnung UND Rueckfrage.")


class RueckfrageAusDemHauptfadenTests(unittest.TestCase):
    """Die Rueckfrage darf den Hauptfaden nicht auf sich selbst warten lassen.

    Am 13.09.2026 beim Anwender: STARTEN in Aufgabe 3, exFAT -> .ffpfsc mit
    AMPR EMU (Asset-Pack). Das Fenster fror ein ("Keine Rueckmeldung"), die
    Rueckfrage "Dump-Ordner statt Container?" erschien nie. ``_launch_task``
    laeuft im Hauptfaden; ``_ask_yesno_threadsafe`` stellte den Dialog per
    ``after(0)`` in dessen Warteschlange und wartete dann auf ihn - also auf
    einen Faden, der selbst wartete.

    ``UmhuellenderWegTests`` ersetzt die Hilfsfunktion durch eine Attrappe;
    genau deshalb blieb der Haenger dort unsichtbar. Hier laeuft die echte
    Hilfsfunktion, ersetzt ist nur der Dialog. Die Warteschlange der Wurzel
    wirft, statt still zu warten: Ein Rueckfall endet als Fehlschlag, nicht
    als haengender Testlauf.
    """

    class _TaktVerboten:
        """Wurzel, deren Warteschlange aus dem Hauptfaden nie benutzt werden darf."""

        def after(self, *_a, **_k):
            raise AssertionError(
                "after() aus dem Hauptfaden - der Dialog wartete in der "
                "Warteschlange des Fadens, der auf ihn wartet (Deadlock).")

        after_idle = after

    class _Takt:
        """Wurzel, deren Warteschlange der Test selbst im Hauptfaden abarbeitet."""

        def __init__(self) -> None:
            self.schlange: queue.Queue = queue.Queue()

        def after(self, _ms, rueckruf, *args):
            self.schlange.put((rueckruf, args))

    def setUp(self) -> None:
        import faulthandler
        from unittest import mock

        import PS5ImageConverter_Pro_FINAL_revised as hauptmodul

        self.haupt = hauptmodul
        self.ersetzen = mock.patch.object
        # Letzte Sicherung, falls ein Rueckfall doch still wartet: Nach 60 s
        # endet der Prozess mit Stapelabzug, statt ewig zu haengen.
        faulthandler.dump_traceback_later(60, exit=True, file=sys.__stderr__)
        self.addCleanup(faulthandler.cancel_dump_traceback_later)

    @staticmethod
    def _gui(wurzel) -> PS5ConverterGUI:
        g = PS5ConverterGUI.__new__(PS5ConverterGUI)
        g.root = wurzel
        return g

    def test_ja_nein_frage_aus_dem_hauptfaden_kehrt_zurueck(self) -> None:
        self.assertIs(threading.current_thread(), threading.main_thread())
        gefragt = []

        def _dialog(titel, text, **kw):
            gefragt.append((titel, text, kw.get("default")))
            return True

        g = self._gui(self._TaktVerboten())
        with self.ersetzen(self.haupt.messagebox, "askyesno", _dialog):
            self.assertTrue(g._ask_yesno_threadsafe("Titel", "Frage"))
            self.assertTrue(g._ask_yesno_threadsafe("Titel", "Frage", default_yes=False))
        self.assertEqual([("Titel", "Frage", "yes"), ("Titel", "Frage", "no")], gefragt,
                         "Die Vorbelegung des Knopfs ging verloren.")

    def test_ordnerwahl_aus_dem_hauptfaden_kehrt_zurueck(self) -> None:
        g = self._gui(self._TaktVerboten())
        with self.ersetzen(self.haupt.filedialog, "askdirectory",
                           lambda **_k: "D:/Spiele"):
            self.assertEqual("D:/Spiele", g._ask_directory_threadsafe("Ordner"))
        with self.ersetzen(self.haupt.filedialog, "askdirectory", lambda **_k: ""):
            self.assertEqual("", g._ask_directory_threadsafe("Ordner"),
                             "Abbrechen im Dialog muss eine leere Zeichenkette ergeben.")

    def test_aus_dem_arbeitsfaden_fragt_der_hauptfaden(self) -> None:
        """Der Weg ueber die Warteschlange bleibt - fuer Arbeitsfaeden."""
        takt = self._Takt()
        g = self._gui(takt)
        ergebnis, im_hauptfaden = [], []

        def _dialog(*_a, **_k):
            im_hauptfaden.append(threading.current_thread() is threading.main_thread())
            return True

        with self.ersetzen(self.haupt.messagebox, "askyesno", _dialog):
            faden = threading.Thread(
                target=lambda: ergebnis.append(g._ask_yesno_threadsafe("T", "F")),
                daemon=True)
            faden.start()
            rueckruf, args = takt.schlange.get(timeout=10)
            rueckruf(*args)
            faden.join(timeout=10)
        self.assertFalse(faden.is_alive(), "Der Arbeitsfaden wartet noch.")
        self.assertEqual([True], ergebnis)
        self.assertEqual([True], im_hauptfaden, "Der Dialog lief nicht im Hauptfaden.")

    def test_ein_werfender_dialog_laesst_den_arbeitsfaden_nicht_haengen(self) -> None:
        takt = self._Takt()
        g = self._gui(takt)
        ergebnis = []

        def _dialog(*_a, **_k):
            raise RuntimeError("Dialog kaputt")

        with self.ersetzen(self.haupt.messagebox, "askyesno", _dialog):
            faden = threading.Thread(
                target=lambda: ergebnis.append(g._ask_yesno_threadsafe("T", "F")),
                daemon=True)
            faden.start()
            rueckruf, args = takt.schlange.get(timeout=10)
            with self.assertRaises(RuntimeError):
                rueckruf(*args)
            faden.join(timeout=10)
        self.assertFalse(faden.is_alive(),
                         "Nach einem Fehler im Dialog wartet der Arbeitsfaden fuer immer.")
        self.assertEqual([False], ergebnis)

    def test_die_rueckfrage_beim_starten_erscheint(self) -> None:
        """Der Weg des Anwenders - mit der echten Hilfsfunktion."""
        g = self._gui(self._TaktVerboten())
        g._log_lines = []
        g._append_to_log = g._log_lines.append
        g._t = lambda s, **_w: s
        g.ampr_integrate_var = _Var(True)
        g.backport_integrate_var = _Var(False)
        g.target_format = _Var("format.ffpfsc")
        g._cli_mode = False
        gefragt = []

        def _dialog(titel, _text, **_k):
            gefragt.append(titel)
            return False

        with self.ersetzen(self.haupt.messagebox, "askyesno", _dialog):
            self.assertFalse(g._umhuellenden_weg_klaeren("pack_file", "Spiel.exfat", "ffpfsc"))
        self.assertEqual(["dialog.title.umhuellt_ordner"], gefragt,
                         "Die Rueckfrage ist nicht erschienen.")
        self.assertIn("log.umhuellt_abgebrochen", g._log_lines)


if __name__ == "__main__":
    unittest.main(verbosity=2)
