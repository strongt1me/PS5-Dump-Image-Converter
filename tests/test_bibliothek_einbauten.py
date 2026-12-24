# -*- coding: utf-8 -*-
"""Einbauten je Titel in der Bibliothek - und der Start auf der PS5 (27.09.2026).

Wuensche des Nutzers:

* "Leider wird nicht angezeigt, wenn sich ein AMPR EMU, PlayGo oder Backport
  bereits im Spiel befindet. Ist es moeglich dieses anzeigen zu lassen in der
  Bibliothek?"
* "Kannst du bitte noch einen Knopf einbauen, damit man von der Bibliothek aus
  die Spiele starten kann auf der PS5."

Bewacht wird:

* Die Bewertung folgt der Reihenfolge von ShadowMount+ 1.7beta2, gemessen am
  Quelltext (``sm_fakelib.c``): erst ``backports/<ID>/fakelib2`` und
  ``.../fakelib``, dann dieselben im Spiel; ``fakelib2`` verdeckt ``fakelib``.
* Rechner: Dump-Ordner direkt, Abbilder ueber die innere Ebene (ein echtes
  exFAT-Abbild, im Test gebaut), ``.ffpkg`` heisst "nicht ermittelbar" -
  nie "keine". Das Ergebnis eines Abbilds merkt sich der Bildspeicher in einem
  eigenen Feld (in den Angaben haette es die Firmware-Abfrage uebersprungen).
* Konsole: ``backports``-Ordner zuerst, dann der Dump-Ordner; nur Listen.
* Anzeige: Detailzeile, Marken auf der Kachel (ueber das Bild gelegt, sie
  verschieben nichts), Spalte der Liste.
* Starten: Rueckfrage vorher, websrv ueber ``titelstart``, bei "nicht
  erreichbar" websrv nur auf Zuruf starten; das Kernel-Protokoll liest mit
  (Port aus den Einstellungen), ein offenes Ergebnis warnt nicht.
"""
from __future__ import annotations

import ast
import os
import shutil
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
pruefumgebung.umlenken("bibliothek_einbauten")

import PS5ImageConverter_Pro_FINAL_revised as APP           # noqa: E402
from ps5_validator.utils import bibliothek as bib           # noqa: E402
from ps5_validator.utils import bibliothek_app              # noqa: E402
from ps5_validator.utils import shadowmount_api             # noqa: E402
from ps5_validator.utils import shadowmount_generation as sm_gen  # noqa: E402
from ps5_validator.utils import titelstart                  # noqa: E402
from ps5_validator.utils.i18n import STRINGS                # noqa: E402

try:
    import tkinter as tk
    _WURZEL = tk._default_root or tk.Tk()
    _WURZEL.withdraw()
    _TK_DA = True
except Exception:  # noqa: BLE001
    _WURZEL = None
    _TK_DA = False

HAUPTDATEI = PROJEKT / "PS5ImageConverter_Pro_FINAL_revised.py"
MKPFS_ORDNER = PROJEKT / "MkPFS-1.1.0"
GUI = APP.PS5ConverterGUI
ASSET = GUI._ist_ampr_asset_datei


def _bewerten(dateien, **k):
    return bib.einbauten_bewerten(dateien, assetpack_datei=ASSET, **k)


def _schleife_bis(bedingung, grenze: float = 15.0) -> bool:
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


def _dump(basis: Path, name: str, dateien: dict[str, bytes]) -> str:
    ordner = basis / name
    (ordner / "sce_sys").mkdir(parents=True)
    (ordner / "eboot.bin").write_bytes(b"\0" * 16)
    for rel, inhalt in dateien.items():
        ziel = ordner / rel
        ziel.parent.mkdir(parents=True, exist_ok=True)
        ziel.write_bytes(inhalt)
    return str(ordner)


def _bare_gui():
    gui = GUI.__new__(GUI)
    gui._current_language = "de"
    gui._COLORS = dict(GUI._THEMES["dunkel"])
    return gui


# ---------------------------------------------------------------------------
# Die Bewertung - ohne Tk
# ---------------------------------------------------------------------------

class BewertungTests(unittest.TestCase):

    def test_ohne_bibliotheksordner(self) -> None:
        erg = _bewerten(["eboot.bin", "sce_sys/param.json"])
        self.assertEqual("", erg["ordner"])
        self.assertFalse(any(erg[k] for k in ("ampr", "playgo", "backport", "assetpack")))

    def test_backport_ordner_auf_dem_rechner_waehlt_wie_shadowmount(self) -> None:
        wurzel = tempfile.mkdtemp(prefix="bp_rechner_")
        self.addCleanup(shutil.rmtree, wurzel, True)
        for name in ("PPSA01234 Zweiter", "PPSA01234 Erster", "PPSA09999"):
            os.makedirs(os.path.join(wurzel, "backports", name))
        self.assertEqual(os.path.join(wurzel, "backports", "PPSA01234 Erster"),
                         bib.backport_ordner_auf_rechner([wurzel], "PPSA01234"), "Erster in Byte-Reihenfolge.")
        os.makedirs(os.path.join(wurzel, "backports", "PPSA01234"))
        self.assertEqual(os.path.join(wurzel, "backports", "PPSA01234"),
                         bib.backport_ordner_auf_rechner([wurzel], "PPSA01234"), "Der blanke Name gewinnt.")
        self.assertEqual("", bib.backport_ordner_auf_rechner([wurzel], "PPSA00000"))
        self.assertEqual("", bib.backport_ordner_auf_rechner([wurzel], ""))
        self.assertEqual("", bib.backport_ordner_auf_rechner([os.path.join(wurzel, "gibt-es-nicht")], "PPSA01234"))

    def test_die_markierungsdatei_des_programms_zaehlt_als_backport(self) -> None:
        """Dieses Programm legt seinen Satz flach in fakelib und setzt die leere Datei ``FW4`` dazu (29.10.2026)."""
        erg = _bewerten(["fakelib/libSceAgc.sprx", "fakelib/FW4", "fakelib/fw10/libSceRtc.sprx"])
        self.assertEqual(["fw4", "fw10"], erg["backport"])
        self.assertEqual(["fw4"], _bewerten(["fakelib/libSceAgc.sprx", "fakelib/FW4"])["backport"])
        self.assertEqual([], _bewerten(["fakelib/libSceAgc.sprx", "fakelib/fwtest.txt"])["backport"])

    def test_alle_drei_in_fakelib(self) -> None:
        erg = _bewerten(["fakelib/libSceAmpr.sprx", "fakelib/libScePlayGo.sprx",
                         "fakelib/fw10/libSceRtc.sprx", "fakelib/fw9/libSceRtc.sprx",
                         "fakelib/notizen.txt"])
        self.assertEqual("fakelib", erg["ordner"])
        self.assertTrue(erg["ampr"])
        self.assertTrue(erg["playgo"])
        self.assertEqual(["fw9", "fw10"], erg["backport"], "Zahlenfolge, nicht Textfolge")
        self.assertFalse(erg["verdeckt"])

    def test_fakelib2_hat_vorrang_und_verdeckt(self) -> None:
        """ShadowMount+ 1.7beta2: der erste vorhandene Ordner gilt, fakelib2 zuerst."""
        erg = _bewerten(["fakelib/libSceAmpr.sprx", "fakelib2/libScePlayGo.sprx"])
        self.assertEqual("fakelib2", erg["ordner"])
        self.assertTrue(erg["verdeckt"])
        self.assertFalse(erg["ampr"], "AMPR liegt im verdeckten fakelib - wirkt nicht")
        self.assertTrue(erg["playgo"])

    def test_sicherung_und_fremde_ordner_zaehlen_nicht(self) -> None:
        for pfad in ("fakelib/libSceAmpr.sprx.orig", "meinfakelibordner/libSceAmpr.sprx",
                     "libSceAmpr.sprx", "sce_module/libSceAmpr.sprx",
                     "fakelib/sub/libSceAmpr.sprx"):
            with self.subTest(pfad=pfad):
                self.assertFalse(_bewerten([pfad])["ampr"])

    def test_huelle_rueckstrich_und_schreibweise(self) -> None:
        for pfad in ("app0/fakelib/libSceAmpr.sprx", "app0\\fakelib\\libSceAmpr.sprx",
                     "./Fakelib/LIBSCEAMPR.SPRX", "/fakelib/libSceAmpr.sprx"):
            with self.subTest(pfad=pfad):
                self.assertTrue(_bewerten([pfad])["ampr"])

    def test_asset_pack_nur_in_der_wurzel(self) -> None:
        self.assertTrue(_bewerten(["ampr_assets.index"])["assetpack"])
        self.assertTrue(_bewerten(["band_00.pak"])["assetpack"])
        self.assertFalse(_bewerten(["Media/ampr_assets.index"])["assetpack"])

    def test_ordner_ohne_dateien_aus_ftp_listen(self) -> None:
        erg = _bewerten([], ordner=["fakelib", "fakelib/fw12"])
        self.assertEqual("fakelib", erg["ordner"])
        self.assertEqual(["fw12"], erg["backport"])


class KonsoleTests(unittest.TestCase):
    """Die Konsole ueber eine nachgebaute Verzeichnisliste - nur Listen."""

    FS = {
        "/data/homebrew": {"dirs": ["backports", "PPSA00002-app"], "files": []},
        "/data/homebrew/backports": {"dirs": ["PPSA00001"], "files": []},
        "/data/homebrew/backports/PPSA00001": {"dirs": ["fakelib"], "files": []},
        "/data/homebrew/backports/PPSA00001/fakelib": {
            "dirs": [], "files": [("libSceAmpr.sprx", 10)]},
        "/data/homebrew/PPSA00002-app": {
            "dirs": ["fakelib2", "sce_sys"], "files": [("eboot.bin", 1), ("x.pak", 5)]},
        "/data/homebrew/PPSA00002-app/fakelib2": {
            "dirs": ["fw10"], "files": [("libScePlayGo.sprx", 3)]},
    }

    def setUp(self) -> None:
        self.gelistet: list = []

    def _auflisten(self, _ftp, pfad: str) -> dict:
        self.gelistet.append(pfad)
        if pfad not in self.FS:
            raise OSError("550 %s" % pfad)
        return self.FS[pfad]

    def _ist_ordner(self, _ftp, pfad: str) -> bool:
        return pfad in self.FS

    def test_ein_dump_ordner(self) -> None:
        erg = bib.einbauten_auf_konsole(None, "/data/homebrew/PPSA00002-app",
                                         auflisten=self._auflisten, assetpack_datei=ASSET)
        self.assertEqual("fakelib2", erg["ordner"])
        self.assertTrue(erg["playgo"])
        self.assertEqual(["fw10"], erg["backport"])
        self.assertTrue(erg["assetpack"])
        self.assertNotIn("/data/homebrew/PPSA00002-app/sce_sys", self.gelistet,
                         "Nur die Bibliotheksordner werden aufgelistet.")

    def test_unlesbar_ist_keine_antwort(self) -> None:
        self.assertIsNone(bib.einbauten_auf_konsole(None, "/weg", auflisten=self._auflisten))

    def test_backports_je_kennung(self) -> None:
        funde = bib.backports_auf_konsole(None, ["/data/homebrew", "/mnt/usb0/homebrew"],
                                          ist_ordner=self._ist_ordner,
                                          auflisten=self._auflisten)
        self.assertEqual({"PPSA00001": ["/data/homebrew/backports/PPSA00001"]}, funde)

    def test_backports_mit_namenszusatz_ab_1_7beta6(self) -> None:
        fs = {
            "/data/homebrew/backports": {
                "dirs": ["PPSA00001 Zweiter", "PPSA00001 Erster", "PPSA00002", "PPSA00002 Name"],
                "files": []},
        }

        def auflisten(_ftp, pfad):
            if pfad not in fs:
                raise OSError("550")
            return fs[pfad]

        funde = bib.backports_auf_konsole(None, ["/data/homebrew"],
                                          ist_ordner=lambda _f, p: p in fs,
                                          auflisten=auflisten)
        # Kein genauer Name: erster in Byte-Reihenfolge; genauer Name gewinnt.
        self.assertEqual({
            "PPSA00001": ["/data/homebrew/backports/PPSA00001 Erster"],
            "PPSA00002": ["/data/homebrew/backports/PPSA00002"]}, funde)

    def test_die_seite_nimmt_backports_vor_dem_spiel(self) -> None:
        gui = _bare_gui()
        eintraege = [
            {"path": "/user/app/PPSA00001", "kind": "installiert", "title_id": "PPSA00001",
             "ps5": True, "meta": {}},
            {"path": "/data/homebrew/PPSA00002-app", "kind": "folder",
             "title_id": "PPSA00002", "ps5": True, "meta": {}},
            {"path": "/mnt/usb0/spiel.ffpkg", "kind": "ffpkg", "title_id": "PPSA00003",
             "ps5": True, "meta": {}},
            {"path": "/user/app/PPSA00004", "kind": "installiert", "title_id": "PPSA00004",
             "ps5": True, "meta": {}},
        ]
        with mock.patch.object(GUI, "_AMPR_GEN_SCANPFADE", ("/data/homebrew",)), \
                mock.patch.object(gui, "_ampr_ftp_is_dir", self._ist_ordner), \
                mock.patch.object(gui, "_ampr_ftp_browse", self._auflisten):
            erg = gui._bibliothek_ps5_einbauten(None, eintraege)
        self.assertTrue(erg["/user/app/PPSA00001"]["ampr"])
        self.assertEqual("/data/homebrew/backports/PPSA00001",
                         erg["/user/app/PPSA00001"]["ueber"])
        self.assertTrue(erg["/data/homebrew/PPSA00002-app"]["playgo"])
        self.assertEqual({"zustand": "unbekannt", "grund": "konsole_abbild"},
                         erg["/mnt/usb0/spiel.ffpkg"])
        self.assertEqual({"zustand": "unbekannt", "grund": "installiert"},
                         erg["/user/app/PPSA00004"])

    def test_asset_pack_im_spiel_trotz_backports(self) -> None:
        """Gesamtpruefung 28.11.2026: Mit ``backports/<ID>`` kam das Ergebnis nur von dort - das Asset-Pack der Spielwurzel fehlte."""
        fs = dict(self.FS)
        fs["/data/homebrew/backports/PPSA00002"] = {"dirs": ["fakelib"], "files": []}
        fs["/data/homebrew/backports/PPSA00002/fakelib"] = {"dirs": [], "files": [("libSceAmpr.sprx", 10)]}
        fs["/data/homebrew/backports"] = {"dirs": ["PPSA00001", "PPSA00002"], "files": []}
        gui = _bare_gui()
        eintrag = {"path": "/data/homebrew/PPSA00002-app", "kind": "folder", "title_id": "PPSA00002", "ps5": True,
                   "meta": {}}

        def auflisten(_ftp, pfad: str) -> dict:
            if pfad not in fs:
                raise OSError("550 %s" % pfad)
            return fs[pfad]

        with mock.patch.object(GUI, "_AMPR_GEN_SCANPFADE", ("/data/homebrew",)), \
                mock.patch.object(gui, "_ampr_ftp_is_dir", lambda _f, p: p in fs), \
                mock.patch.object(gui, "_ampr_ftp_browse", auflisten):
            erg = gui._bibliothek_ps5_einbauten(None, [eintrag])["/data/homebrew/PPSA00002-app"]
        self.assertEqual("/data/homebrew/backports/PPSA00002", erg.get("ueber"))
        self.assertTrue(erg["ampr"])
        self.assertTrue(erg["assetpack"], "das Asset-Pack in der Spielwurzel fehlt")

    def test_unlesbare_fakelib_ist_nicht_keine(self) -> None:
        """Gesamtpruefung 28.11.2026: Ein unlesbarer Bibliotheksordner zaehlte als leerer - "keine Einbauten" statt unbekannt."""
        fs = {"/x": {"dirs": ["fakelib"], "files": [("eboot.bin", 1)]}}

        def auflisten(_ftp, pfad: str) -> dict:
            if pfad not in fs:
                raise OSError("550 %s" % pfad)
            return fs[pfad]

        self.assertIsNone(bib.einbauten_auf_konsole(None, "/x", auflisten=auflisten))


class ZusammenlegenTests(unittest.TestCase):
    """Ab ShadowMount+ 1.7beta14a liegt das fakelib des Backport-Ordners UEBER dem des Spiels (Quelltext, 24.12.2026)."""

    SPIEL = "/data/homebrew/PPSA00002-app"
    UEBER = "/data/homebrew/backports/PPSA00002"

    def _fs(self, *, im_backport: str = "fakelib", im_spiel: tuple = ("fakelib",)) -> dict:
        fs = {
            "/data/homebrew": {"dirs": ["backports", "PPSA00002-app"], "files": []},
            "/data/homebrew/backports": {"dirs": ["PPSA00002"], "files": []},
            self.UEBER: {"dirs": [im_backport], "files": []},
            self.UEBER + "/" + im_backport: {"dirs": [], "files": [("libScePlayGo.sprx", 3), ("FW4", 0)]},
            self.SPIEL: {"dirs": list(im_spiel), "files": [("eboot.bin", 1)]},
        }
        for name in im_spiel:
            fs[self.SPIEL + "/" + name] = {"dirs": ["fw10"], "files": [("libSceAmpr.sprx", 10)]}
        return fs

    def _lesen(self, fs: dict, fassung: "str | None", kind: str = "folder") -> tuple:
        gui = _bare_gui()
        gefragt: list = []

        def auflisten(_ftp, pfad: str) -> dict:
            if pfad not in fs:
                raise OSError("550 %s" % pfad)
            return fs[pfad]

        def fragen() -> str:
            gefragt.append(1)
            return fassung or ""

        eintraege = [{"path": self.SPIEL, "kind": kind, "title_id": "PPSA00002", "ps5": True, "meta": {}},
                     {"path": self.SPIEL + "2", "kind": kind, "title_id": "PPSA00002", "ps5": True, "meta": {}}]
        with mock.patch.object(GUI, "_AMPR_GEN_SCANPFADE", ("/data/homebrew",)), \
                mock.patch.object(gui, "_ampr_ftp_is_dir", lambda _f, p: p in fs), \
                mock.patch.object(gui, "_ampr_ftp_browse", auflisten):
            erg = gui._bibliothek_ps5_einbauten(None, eintraege, sm_fassung=fragen)
        return erg[self.SPIEL], len(gefragt)

    def test_die_schwelle_liegt_bei_1_7beta14(self) -> None:
        for fassung, soll in (("1.7beta12", False), ("1.7beta13", False), ("1.7beta13a", False), ("1.7beta13b", False),
                              ("1.17beta13b", False), ("1.7beta14", True), ("1.7beta14a", True), ("1.7beta15", True),
                              ("1.8", True), ("", True), ("unbekannt", True)):
            with self.subTest(fassung=fassung):
                self.assertIs(soll, sm_gen.backport_legt_zusammen(fassung))

    def test_die_beiliegende_fassung_legt_zusammen(self) -> None:
        """Ohne Antwort der Konsole gilt die Regel der beiliegenden Datei - faellt sie darunter, stimmt die Vorgabe nicht mehr."""
        dateien = list((PROJEKT / "helloworld").glob("shadowmountplus_v*.elf"))
        self.assertEqual(1, len(dateien))
        fassung = dateien[0].stem.partition("_v")[2]
        self.assertTrue(sm_gen.backport_legt_zusammen(fassung), fassung)

    def test_neue_fassung_zaehlt_das_fakelib_des_spiels_mit(self) -> None:
        erg, gefragt = self._lesen(self._fs(), "1.7beta14a")
        self.assertTrue(erg["playgo"], "aus dem Backport-Ordner")
        self.assertTrue(erg["ampr"], "aus dem fakelib des Spiels")
        self.assertEqual(["fw4"], erg["backport"], "die Zielfirmware des Backport-Ordners geht vor")
        self.assertTrue(erg["mit_spiel"])
        self.assertEqual(self.UEBER, erg["ueber"])
        self.assertEqual(1, gefragt, "Die Fassung wird einmal gefragt, nicht je Spiel.")

    def test_alte_fassung_zaehlt_nur_den_backport_ordner(self) -> None:
        erg, _ = self._lesen(self._fs(), "1.7beta13b")
        self.assertTrue(erg["playgo"])
        self.assertFalse(erg["ampr"])
        self.assertNotIn("mit_spiel", erg)
        self.assertNotIn("spiel_offen", erg)

    def test_fakelib2_im_backport_ordner_bleibt_allein(self) -> None:
        erg, gefragt = self._lesen(self._fs(im_backport="fakelib2"), "1.7beta14a")
        self.assertFalse(erg["ampr"])
        self.assertNotIn("mit_spiel", erg)
        self.assertEqual(0, gefragt, "Ohne fakelib im Backport-Ordner ist die Fassung egal.")

    def test_fakelib2_im_spiel_zaehlt_nicht_sein_fakelib_schon(self) -> None:
        erg, _ = self._lesen(self._fs(im_spiel=("fakelib2",)), "1.7beta14a")
        self.assertFalse(erg["ampr"], "ShadowMount+ liest hier nur <Spiel>/fakelib.")
        self.assertNotIn("mit_spiel", erg)
        erg, _ = self._lesen(self._fs(im_spiel=("fakelib", "fakelib2")), "1.7beta14a")
        self.assertTrue(erg["ampr"])
        self.assertTrue(erg["mit_spiel"])

    def test_ein_abbild_bleibt_als_offen_gekennzeichnet(self) -> None:
        erg, _ = self._lesen(self._fs(), "1.7beta14a", kind="ffpkg")
        self.assertTrue(erg["playgo"])
        self.assertFalse(erg["ampr"])
        self.assertTrue(erg["spiel_offen"], "In das Abbild sieht niemand hinein - nicht verschweigen.")

    def test_die_marke_des_spiels_gilt_wenn_der_backport_keine_hat(self) -> None:
        backport = bib.einbauten_bewerten(["fakelib/libSceAmpr.sprx"])
        spiel = bib.einbauten_bewerten(["fakelib/fw10/libSceRtc.sprx"])
        self.assertEqual(["fw10"], bib.einbauten_zusammenlegen(backport, spiel)["backport"])
        self.assertEqual([], backport["backport"], "Das Original bleibt unveraendert.")

    def test_fakelib2_wird_nie_zusammengelegt(self) -> None:
        """Auf dem Rechner prueft nur die Funktion selbst - dort fragt kein Aufrufer vorher nach dem Ordner."""
        backport = bib.einbauten_bewerten(["fakelib2/libScePlayGo.sprx"])
        spiel = bib.einbauten_bewerten(["fakelib/libSceAmpr.sprx"])
        for im_spiel in (spiel, None):
            with self.subTest(spiel=im_spiel is not None):
                self.assertEqual(backport, bib.einbauten_zusammenlegen(backport, im_spiel))

    def test_die_fassung_der_konsole_wird_gefragt(self) -> None:
        gui = _bare_gui()
        antwort = shadowmount_api.Antwort(True, {"status": 0, "shadowmount_version": "1.7beta13"}, "")
        with mock.patch.object(shadowmount_api, "fassung", return_value=antwort) as frage:
            self.assertEqual("1.7beta13", gui._bibliothek_sm_fassung("192.0.2.1"))
            self.assertEqual("", gui._bibliothek_sm_fassung(""))
        frage.assert_called_once_with(host="192.0.2.1")
        with mock.patch.object(shadowmount_api, "fassung",
                               return_value=shadowmount_api.Antwort(False, {}, "nicht erreichbar")):
            self.assertEqual("", gui._bibliothek_sm_fassung("192.0.2.1"))

    def test_auf_dem_rechner_zaehlen_beide(self) -> None:
        with tempfile.TemporaryDirectory() as ordner:
            basis = Path(ordner)
            gui = _bare_gui()
            gui._bibliothek_bildspeicher = lambda: bib.Bildspeicher(str(basis / "cover"))
            pfad = _dump(basis, "PPSA00005-app", {"eboot.bin": b"e", "fakelib/libSceAmpr.sprx": b"a"})
            ueber = _dump(basis, "backports_PPSA00005", {"fakelib/libScePlayGo.sprx": b"p"})
            with mock.patch.object(gui, "_bibliothek_backport_ordner", return_value=ueber):
                erg = gui._bibliothek_einbauten({"path": pfad, "kind": "folder", "title_id": "PPSA00005"})
                offen = gui._bibliothek_einbauten({"path": str(basis / "x.unbekannt"), "kind": "unbekannt",
                                                   "title_id": "PPSA00005"})
        self.assertTrue(erg["ampr"] and erg["playgo"] and erg["mit_spiel"])
        self.assertTrue(offen["playgo"] and offen["spiel_offen"])


class BildspeicherTests(unittest.TestCase):

    def setUp(self) -> None:
        self._ordner = tempfile.TemporaryDirectory()
        self.addCleanup(self._ordner.cleanup)
        self.speicher = bib.Bildspeicher(os.path.join(self._ordner.name, "cover"))
        self.datei = os.path.join(self._ordner.name, "spiel.ffpfsc")
        Path(self.datei).write_bytes(b"x")

    def test_einbauten_stehen_neben_den_angaben(self) -> None:
        self.speicher.einbauten_schreiben(self.datei, {"zustand": "ok", "ampr": True,
                                                       "backport": ["fw10"]})
        self.assertEqual({}, self.speicher.angaben_lesen(self.datei),
                         "In den Angaben haelt die Firmware-Abfrage sie fuer 'gelesen'.")
        self.assertEqual(["fw10"], self.speicher.einbauten_lesen(self.datei)["backport"])
        self.assertFalse(self.speicher.kennt_ohne_bild(self.datei))

    def test_ein_neues_abbild_hat_neue_einbauten(self) -> None:
        self.speicher.einbauten_schreiben(self.datei, {"zustand": "ok", "ampr": True})
        Path(self.datei).write_bytes(b"neu gebaut, anders gross")
        self.assertIsNone(self.speicher.einbauten_lesen(self.datei))


# ---------------------------------------------------------------------------
# Das Hauptprogramm - Rechner
# ---------------------------------------------------------------------------

class RechnerTests(unittest.TestCase):

    def setUp(self) -> None:
        self._ordner = tempfile.TemporaryDirectory()
        self.addCleanup(self._ordner.cleanup)
        self.basis = Path(self._ordner.name)
        self.gui = _bare_gui()
        self.gui.mkpfs_dir = str(MKPFS_ORDNER)
        self.speicher = bib.Bildspeicher(str(self.basis / "cover"))
        self.gui._bibliothek_bildspeicher = lambda: self.speicher

    def test_ein_dump_ordner(self) -> None:
        pfad = _dump(self.basis, "PPSA00001-app", {
            "fakelib/libSceAmpr.sprx": b"a", "fakelib/libScePlayGo.sprx": b"p",
            "fakelib/fw10/libSceRtc.sprx": b"r", "ampr_assets.index": b"i"})
        erg = self.gui._bibliothek_einbauten({"path": pfad, "kind": "folder"})
        self.assertEqual("ok", erg["zustand"])
        self.assertTrue(erg["ampr"] and erg["playgo"] and erg["assetpack"])
        self.assertEqual(["fw10"], erg["backport"])

    def test_asset_pack_im_spiel_trotz_backport_ordner(self) -> None:
        """Gesamtpruefung 28.11.2026: Mit einem backports-Ordner kam das Ergebnis nur von dort - das Asset-Pack fehlte."""
        pfad = _dump(self.basis, "PPSA00003-app", {"eboot.bin": b"e", "ampr_assets.index": b"i"})
        ueber = _dump(self.basis, "backports_PPSA00003", {"fakelib/libSceAmpr.sprx": b"a"})
        with mock.patch.object(self.gui, "_bibliothek_backport_ordner", return_value=ueber):
            erg = self.gui._bibliothek_einbauten({"path": pfad, "kind": "folder", "title_id": "PPSA00003"})
        self.assertEqual(ueber.replace("\\", "/"), erg.get("ueber"))
        self.assertTrue(erg["ampr"])
        self.assertTrue(erg["assetpack"], "das Asset-Pack in der Spielwurzel fehlt")
        # Runde 2: mit Verfahren - sonst fehlten die LZ4/zstd-Kachel und das Verfahren in der Pruefzeile
        self.assertTrue(erg.get("packverfahren"), erg)

    def test_ein_unlesbarer_backport_ordner_ist_unbekannt(self) -> None:
        """Runde 2: Der backports-Ordner geht vor; ist er unlesbar, war bisher die verdeckte fakelib des Spiels zu sehen."""
        pfad = _dump(self.basis, "PPSA00004-app", {"fakelib/libSceAmpr.sprx": b"a"})
        ueber = os.path.join(str(self.basis), "backports_PPSA00004")
        echt = self.gui._bibliothek_ordner_einbauten
        with mock.patch.object(self.gui, "_bibliothek_backport_ordner", return_value=ueber), \
                mock.patch.object(self.gui, "_bibliothek_ordner_einbauten",
                                  side_effect=lambda o, p: None if o == ueber else echt(o, p)):
            erg = self.gui._bibliothek_einbauten({"path": pfad, "kind": "folder", "title_id": "PPSA00004"})
        self.assertEqual({"zustand": "unbekannt", "grund": "unlesbar"}, erg)

    def test_ohne_einbau_heisst_keine(self) -> None:
        pfad = _dump(self.basis, "PPSA00002-app", {})
        erg = self.gui._bibliothek_einbauten({"path": pfad, "kind": "folder"})
        self.assertEqual(("ok", ""), (erg["zustand"], erg["ordner"]))

    def test_ffpkg_ist_nicht_ermittelbar(self) -> None:
        datei = self.basis / "spiel.ffpkg"
        datei.write_bytes(b"\0" * 64)
        self.assertEqual({"zustand": "unbekannt", "grund": "format"},
                         self.gui._bibliothek_einbauten({"path": str(datei), "kind": "ffpkg"}))

    def test_ein_echtes_exfat_abbild_und_der_speicher(self) -> None:
        sys.path.insert(0, str(MKPFS_ORDNER))
        self.addCleanup(lambda: sys.path.remove(str(MKPFS_ORDNER))
                        if str(MKPFS_ORDNER) in sys.path else None)
        from mkpfs import exfat_writer                      # noqa: PLC0415
        quelle = Path(_dump(self.basis, "PPSA00003", {
            "sce_sys/param.json": b'{"titleId":"PPSA00003"}',
            "fakelib/libSceAmpr.sprx": b"a" * 100,
            "fakelib/fw11/libSceRtc.sprx": b"r" * 100}))
        abbild = self.basis / "PPSA00003.exfat"
        abbild.write_bytes(b"".join(exfat_writer.iter_exfat_image(quelle)))
        erg = self.gui._bibliothek_einbauten({"path": str(abbild), "kind": "exfat"})
        self.assertEqual("ok", erg["zustand"])
        self.assertTrue(erg["ampr"])
        self.assertFalse(erg["playgo"])
        self.assertEqual(["fw11"], erg["backport"])
        # Beim zweiten Mal aus dem Speicher - das Abbild wird nicht mehr geoeffnet.
        with mock.patch.object(self.gui, "_container_dateien",
                               side_effect=AssertionError("wieder geoeffnet")) as lesen:
            self.assertTrue(self.gui._bibliothek_einbauten(
                {"path": str(abbild), "kind": "exfat"})["ampr"])
        lesen.assert_not_called()

    def test_unlesbares_abbild_wird_nicht_gemerkt(self) -> None:
        datei = self.basis / "kaputt.ffpfsc"
        datei.write_bytes(b"\0" * 64)
        with mock.patch.object(self.gui, "_container_dateien", return_value=None):
            erg = self.gui._bibliothek_einbauten({"path": str(datei), "kind": "ffpfsc"})
        self.assertEqual({"zustand": "unbekannt", "grund": "unlesbar"}, erg)
        self.assertIsNone(self.speicher.einbauten_lesen(str(datei)))

    def test_der_bildlader_liest_danach_die_einbauten(self) -> None:
        pfad = _dump(self.basis, "PPSA00004-app", {"fakelib/libSceAmpr.sprx": b"a"})
        eintraege = [{"path": pfad, "kind": "folder", "meta": {}}]
        geliefert: list = []
        self.gui._bibliothek_generation = 77
        self.gui._bibliothek_cover_datei = lambda _p: ""
        vorher = set(threading.enumerate())
        self.gui._bibliothek_bilder_nachladen(
            None, eintraege, generation=77,
            einbauten=(eintraege, lambda e, erg: geliefert.append((e["path"], erg))))
        for faden in set(threading.enumerate()) - vorher:
            faden.join(10)
        self.assertEqual(1, len(geliefert))
        self.assertTrue(geliefert[0][1]["ampr"])


class KonsolenladerTests(unittest.TestCase):
    """Der Bildlader der Konsole: eine Sitzung, und ohne Verbindung kein 'keine'."""

    def setUp(self) -> None:
        self._ordner = tempfile.TemporaryDirectory()
        self.addCleanup(self._ordner.cleanup)
        self.gui = _bare_gui()
        self.speicher = bib.Bildspeicher(os.path.join(self._ordner.name, "cover"))
        self.gui._bibliothek_bildspeicher = lambda: self.speicher
        self.gui._bibliothek_ps5_adresse = lambda: "192.0.2.1"
        self.gui._ps5_ftp_port = lambda: 2121
        self.gui._bibliothek_generation = 5

    def _laufen(self, eintraege, einbauten) -> list:
        verbunden: list = []

        def _verbinden(*a, **_k):
            verbunden.append(a)
            raise OSError("keine Konsole")

        vorher = set(threading.enumerate())
        with mock.patch.object(self.gui, "_ampr_ftp_connect", _verbinden):
            self.gui._bibliothek_ps5_bilder_nachladen(None, eintraege, generation=5,
                                                      einbauten=einbauten)
            for faden in set(threading.enumerate()) - vorher:
                faden.join(10)
        return verbunden

    def test_nichts_offen_heisst_keine_verbindung(self) -> None:
        self.assertEqual([], self._laufen([], ([], lambda *_a: None)))

    def test_ohne_verbindung_heisst_nicht_ermittelbar(self) -> None:
        geliefert: list = []
        eintraege = [{"path": "/data/homebrew/PPSA00001-app", "kind": "folder",
                      "title_id": "PPSA00001", "ps5": True, "meta": {}}]
        verbunden = self._laufen(eintraege, (eintraege, lambda e, erg: geliefert.append(erg)))
        self.assertEqual(1, len(verbunden), "Genau ein Verbindungsversuch.")
        self.assertEqual([{"zustand": "unbekannt", "grund": "keine_verbindung"}], geliefert)


# ---------------------------------------------------------------------------
# Texte und Quelltext
# ---------------------------------------------------------------------------

class TexteTests(unittest.TestCase):

    def test_zusammengesetzte_schluessel_gibt_es(self) -> None:
        schluessel = (["library.einbauten_grund." + g for g in (
            "format", "unlesbar", "konsole_abbild", "installiert", "keine_verbindung")]
            + [s for _m, s in GUI._KACHEL_MARKEN])
        for k in schluessel:
            for sprache in ("de", "en"):
                with self.subTest(schluessel=k, sprache=sprache):
                    self.assertTrue(STRINGS[k][sprache])

    def test_der_klick_liest_nicht_selbst(self) -> None:
        """Einbauten eines Abbilds zu lesen heisst, es zu oeffnen - nie im Klick."""
        baum = ast.parse(HAUPTDATEI.read_text(encoding="utf-8"))
        seite = next(k for k in ast.walk(baum)
                     if isinstance(k, ast.FunctionDef) and k.name == "_render_library_window")
        zeigen = next(k for k in ast.walk(seite)
                      if isinstance(k, ast.FunctionDef) and k.name == "_details_zeigen")
        # Nur was der Klick selbst ruft - eingebettete Faden-Funktionen
        # (``_holen``) zaehlen nicht, sie laufen spaeter im Hintergrund.
        direkt = set()
        offen = list(ast.iter_child_nodes(zeigen))
        while offen:
            knoten = offen.pop()
            if isinstance(knoten, (ast.FunctionDef, ast.Lambda)):
                continue
            if isinstance(knoten, ast.Call):
                direkt.add(getattr(knoten.func, "attr", getattr(knoten.func, "id", "")))
            offen.extend(ast.iter_child_nodes(knoten))
        self.assertNotIn("_bibliothek_cover_datei", direkt,
                         "Die Pruefung zaehlt Faden-Funktionen mit.")
        self.assertNotIn("_bibliothek_einbauten", direkt)
        self.assertNotIn("_container_dateien", direkt)
        self.assertIn("_einbauten_anstossen", direkt)

    def test_der_start_fragt_vorher(self) -> None:
        baum = ast.parse(HAUPTDATEI.read_text(encoding="utf-8"))
        starten = next(k for k in ast.walk(baum)
                       if isinstance(k, ast.FunctionDef) and k.name == "_starten")
        text = ast.unparse(starten)
        self.assertLess(text.index("askyesno"), text.index("_start_senden("))


# ---------------------------------------------------------------------------
# Die Seite am wirklichen Programm
# ---------------------------------------------------------------------------

@unittest.skipUnless(_TK_DA, "ohne Anzeige kein Fenster")
class SeitenTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls) -> None:
        cls.app = GUI(_WURZEL)
        cls.app._current_language = "de"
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
        # Die Detailspalte fragt sonst nach Updates - und ginge dafuer ins Netz.
        cls._online = mock.patch.object(cls.app, "_metadaten_online_erlaubt",
                                        return_value=False)
        cls._online.start()
        cls._ordner = tempfile.TemporaryDirectory()
        basis = Path(cls._ordner.name)
        cls.alle = _dump(basis, "PPSA01325-alle", {
            "fakelib/libSceAmpr.sprx": b"a", "fakelib/libScePlayGo.sprx": b"p",
            "fakelib/fw10/libSceRtc.sprx": b"r"})
        cls.verdeckt = _dump(basis, "PPSA01326-verdeckt", {
            "fakelib/libSceAmpr.sprx": b"a", "fakelib2/leer.txt": b""})
        cls.ohne = _dump(basis, "PPSA01327-ohne", {})
        cls.ffpkg = str(basis / "PPSA01328.ffpkg")
        Path(cls.ffpkg).write_bytes(b"\0" * 64)
        cls.eintraege = [
            {"path": cls.alle, "kind": "folder", "size": None,
             "meta": {"title": "Astro Bot", "title_id": "PPSA01325"}},
            {"path": cls.verdeckt, "kind": "folder", "size": None,
             "meta": {"title": "Verdeckt", "title_id": "PPSA01326"}},
            {"path": cls.ohne, "kind": "folder", "size": None,
             "meta": {"title": "Ohne", "title_id": "PPSA01327"}},
            {"path": cls.ffpkg, "kind": "ffpkg", "size": 64,
             "meta": {"title": "Paket", "title_id": "PPSA01328"}},
        ]

    @classmethod
    def tearDownClass(cls) -> None:
        cls.app._konsole_seite_setzen("uebersicht")
        cls.app._ansicht_setzen("umwandeln")
        _WURZEL.update()
        cls._online.stop()
        cls._speichern.stop()
        cls._laden.stop()
        cls._ordner.cleanup()

    def setUp(self) -> None:
        self.app._ansicht_setzen("konsole")
        self.app._konsole_seite_setzen("bibliothek")
        _WURZEL.update()
        self.zustand = self.app._bibliothek
        self.zustand["ansicht"]["einbauten"].clear()
        self.zustand["eintraege"][:] = [dict(e) for e in self.eintraege]
        self.zustand["filtern"]()
        pfade = [e["path"] for e in self.eintraege]
        self.assertTrue(_schleife_bis(
            lambda: all(p in self.zustand["ansicht"]["einbauten"] for p in pfade)),
            "Die Einbauten kamen nicht an.")

    def tearDown(self) -> None:
        self.zustand["ansicht"]["gewaehlt"] = ""
        self.zustand["eintraege"].clear()
        self.zustand["filtern"]()

    def _eintrag(self, pfad: str) -> dict:
        return next(e for e in self.zustand["eintraege"] if e["path"] == pfad)

    def test_die_detailzeile(self) -> None:
        feld = self.zustand["zeilen"]["einbauten"]
        c = bibliothek_app.PALETTE          # die Bibliothek traegt die Farben der App, nicht die des Designs
        erwartet = {
            self.alle: ("AMPR EMU · PlayGo · BACKPORT (fw10)", c["fg_success"]),
            self.verdeckt: ("fakelib2 verdeckt fakelib", c["fg_warning"]),
            self.ohne: (STRINGS["library.einbauten_keine"]["de"], c["fg_secondary"]),
            self.ffpkg: ("nicht ermittelbar", c["fg_secondary"]),
        }
        for pfad, (stueck, farbe) in erwartet.items():
            with self.subTest(pfad=os.path.basename(pfad)):
                self.zustand["details"](self._eintrag(pfad))
                self.assertIn(stueck, feld.cget("text"))
                self.assertEqual(farbe, str(feld.cget("fg")))

    def test_die_detailzeile_sagt_was_mitzaehlt(self) -> None:
        """Ab ShadowMount+ 1.7beta14a: das fakelib des Spiels zaehlt mit - oder es ist nicht einsehbar."""
        feld = self.zustand["zeilen"]["einbauten"]
        grund = {"zustand": "ok", "ordner": "fakelib", "ampr": True, "ueber": "/data/homebrew/backports/PPSA01325"}
        for zusatz in ("mit_spiel", "spiel_offen"):
            with self.subTest(zusatz=zusatz):
                self.zustand["ansicht"]["einbauten"][self.alle] = dict(grund, **{zusatz: True})
                self.zustand["details"](self._eintrag(self.alle))
                self.assertIn(self.app._t("library.einbauten_zusatz." + zusatz), feld.cget("text"))
                self.assertIn("backports/PPSA01325", feld.cget("text"))
        self.zustand["ansicht"]["einbauten"][self.alle] = dict(grund)
        self.zustand["details"](self._eintrag(self.alle))
        self.assertNotIn("1.7beta14a", feld.cget("text"))

    def _chip_texte(self, eintrag: dict) -> list:
        """Die Texte der Chips einer Karte - von links nach rechts, von oben nach unten."""
        flaeche = self.zustand["raster"].flaeche
        return [flaeche.itemcget(i, "text") for i in eintrag["_kachel"].chip_ids
                if flaeche.type(i) == "text"]

    def test_chips_auf_der_karte_verschieben_nichts(self) -> None:
        """Seit v1.9.58 stehen die Einbauten als Chips unter dem Titel (vorher als Marken auf dem Bild).

        Zwei Chipzeilen sind in jeder Karte reserviert - kommt ein Ergebnis nach, springt
        nichts: weder die Karte noch ihre Knoepfe (am 27.09.2026 sprangen die Kacheln,
        als die Marken noch eine Zeile darunter belegten).
        """
        eintrag = self._eintrag(self.alle)
        # Reihenfolge der App (seit v2.0.10): Format, Backport mit Zielfirmware, AMPR EMU, PlayGo.
        self.assertEqual(["Dump-Ordner", self.app._t("library.marke_bp"), self.app._t("library.marke_fw", fw="10.00"),
                          "AMPR EMU", "PlayGo"], self._chip_texte(eintrag))
        self.assertEqual(["Dump-Ordner"], self._chip_texte(self._eintrag(self.ohne)),
                         "Nichts eingebaut: nur das Format.")
        self.assertEqual(["Dump-Ordner", self.app._t("library.chip_ampr_verdeckt")],
                         self._chip_texte(self._eintrag(self.verdeckt)),
                         "fakelib2 verdeckt fakelib: Der Einbau ist da, wirkt aber nicht - das sieht man.")
        self.assertEqual(["ffpkg", self.app._t("library.chip_unbekannt")],
                         self._chip_texte(self._eintrag(self.ffpkg)), "Nicht ermittelbar heisst nicht 'keine'.")
        raster = self.zustand["raster"]
        karte = eintrag["_kachel"]
        _WURZEL.update_idletasks()
        vorher = (karte.x, karte.y, karte.b, karte.h, [(k.x, k.y, k.b, k.h) for k in karte.knoepfe])
        self.zustand["ansicht"]["einbauten"][eintrag["path"]] = {"zustand": "ok", "ampr": True}
        raster.aktualisieren(eintrag)
        self.assertEqual(["Dump-Ordner", "AMPR EMU"], self._chip_texte(eintrag))
        self.assertEqual(vorher, (karte.x, karte.y, karte.b, karte.h, [(k.x, k.y, k.b, k.h) for k in karte.knoepfe]))

    def test_die_einbauten_zaehlen_auch_im_filter(self) -> None:
        zustand = self.zustand
        zustand["filter"].set("einbau")
        zustand["filter_gewaehlt"]()
        try:
            gesehen = {e["path"] for e in zustand["ansicht"]["sichtbar"]}
            self.assertEqual({self.alle, self.verdeckt}, gesehen,
                             "Was AMPR EMU, PlayGo, BACKPORT oder ein Asset-Pack nachweislich traegt - "
                             "auch den verdeckten (eingebaut, aber wirkungslos).")
        finally:
            zustand["filter"].set("alle")
            zustand["filter_gewaehlt"]()

    def _firmware_setzen(self, pfad: str, verlangt: str) -> dict:
        """Gibt dem Eintrag die verlangte Firmware (nur an der Kopie dieses Tests) und zeichnet neu."""
        for i, e in enumerate(self.zustand["eintraege"]):
            if e["path"] == pfad:
                self.zustand["eintraege"][i] = dict(e, meta=dict(e["meta"], required_firmware=verlangt))
        self.zustand["filtern"]()
        _WURZEL.update_idletasks()
        return self._eintrag(pfad)

    def _fw_marken(self, eintrag: dict) -> list:
        """Die Firmware-Marken einer Karte samt Art - aus dem, was die Seite der Karte mitgibt."""
        anfang = self.app._t("library.marke_fw", fw="").strip()
        return [(text, art) for text, art in self.zustand["inhalt"](eintrag)["chips"]
                if text.startswith(anfang) or text.startswith("PS4-")]

    def test_die_karte_nennt_die_verlangte_firmware_als_marke(self) -> None:
        """Was das Spiel verlangt, steht auf der Karte - seit v2.0.10 als Marke hinter dem Format wie in der App.

        (Vom 28.10.2026 bis v2.0.9 stand es als Zeile links ueber dem Titelbild; die App hat dort nichts.)
        """
        ohne = self._firmware_setzen(self.ohne, "09.00.00.00")
        marke = self.app._t("library.marke_fw", fw="9.00")
        self.assertEqual(["Dump-Ordner", marke], self._chip_texte(ohne))
        self.assertEqual([(marke, "neutral")], self._fw_marken(ohne))
        self.assertNotIn("firmware", ohne["_kachel"].ids, "Ueber dem Titelbild steht nichts mehr.")

    def test_mit_backport_steht_die_zielfirmware_dabei(self) -> None:
        alle = self._firmware_setzen(self.alle, "10.01")
        t = self.app._t
        self.assertEqual(["Dump-Ordner", t("library.marke_bp"), t("library.marke_fw", fw="10.00"), "AMPR EMU",
                          "PlayGo"], self._chip_texte(alle))
        marken = dict(self.zustand["inhalt"](alle)["chips"])
        self.assertEqual("backport", marken[t("library.marke_bp")], "Ein Backport steht in der Warnfarbe.")
        self.assertEqual("backport", marken[t("library.marke_fw", fw="10.00")], "Seine Zielfirmware ebenso.")
        self.assertNotIn(t("library.marke_fw", fw="10.01"), marken,
                         "Mit Backport zaehlt das Ziel - was das Spiel urspruenglich verlangt, nennt die Liste.")

    def test_ohne_angabe_keine_marke_und_trotzdem_gleich_hohe_karten(self) -> None:
        raster = self.zustand["raster"]
        self.assertEqual([], self._fw_marken(self._eintrag(self.ffpkg)))
        self.assertEqual([], self._fw_marken(self._eintrag(self.ohne)))
        self.assertEqual(1, len({k.h for k in raster.karten}))

    def test_nur_backport_ohne_bekannte_firmware(self) -> None:
        """Der Backport ist nachgewiesen, die param.json nennt aber nichts: Das Ziel steht trotzdem da."""
        self.assertEqual([(self.app._t("library.marke_fw", fw="10.00"), "backport")],
                         self._fw_marken(self._eintrag(self.alle)))

    def test_ffpkg_liefert_angaben_titelbild_und_einbauten_ohne_mount(self) -> None:
        """UFS2-.ffpkg (29.10.2026): param.json, icon0.png und fakelib kommen aus dem eigenen Leser."""
        sys.path.insert(0, str(PROJEKT / "tests"))
        from test_ufs2_leser import baue_abbild
        abbild = os.path.join(os.path.dirname(self.ffpkg), "mini.ffpkg")
        baue_abbild(abbild)
        angaben, bild = self.app._bibliothek_abbild_angaben(abbild)
        self.assertEqual("PPSA00001", angaben.get("title_id"))
        self.assertEqual("9.60", bib.firmware_kurz(angaben.get("required_firmware", "")))
        self.assertIsNone(bild, "Das Mini-Abbild hat kein icon0.png.")
        ergebnis = self.app._bibliothek_einbauten({"path": abbild, "kind": "ffpkg"})
        self.assertEqual("ok", ergebnis["zustand"])
        self.assertEqual([], ergebnis["backport"])
        # Eine Datei, die kein UFS2 ist, bleibt "nicht ermittelbar" - nie "keine".
        ergebnis = self.app._bibliothek_einbauten({"path": self.ffpkg, "kind": "ffpkg"})
        self.assertEqual(("unbekannt", "format"), (ergebnis["zustand"], ergebnis["grund"]))
        self.assertEqual(({}, None), self.app._bibliothek_ffpkg_angaben(self.ffpkg))

    @unittest.skipUnless(os.path.isfile(r"E:\exFAT Games\Arcade Game Zone (01.003.000).exfat"), "kein echtes .exfat")
    def test_echtes_exfat_liefert_verlangte_firmware_und_sdk(self) -> None:
        """Befund vom 29.10.2026: Bei exFAT-/PFS-Abbildern blieb die verlangte Firmware leer, obwohl sie als gelesen galt."""
        echt = r"E:\exFAT Games\Arcade Game Zone (01.003.000).exfat"
        angaben, bild = self.app._bibliothek_abbild_angaben(echt)
        self.assertEqual("9.60", bib.firmware_kurz(angaben.get("required_firmware", "")))
        self.assertEqual("7.00", bib.firmware_kurz(angaben.get("sdk", "")))
        erweitert = self.app._bibliothek_erweiterte_angaben(echt)
        self.assertEqual("9.60", bib.firmware_kurz(erweitert.get("required_firmware", "")))
        self.assertEqual("2", erweitert.get("gelesen"))

    @unittest.skipUnless(os.path.isdir(r"D:\PS5 TEMP\A1_Ausgabe\Format__ffpkg"), "keine echte .ffpkg")
    def test_echtes_ffpkg_zeigt_cover_und_firmware(self) -> None:
        echt = r"D:\PS5 TEMP\A1_Ausgabe\Format__ffpkg\PPSA19015 Arcade Game Zone.ffpkg"
        if not os.path.isfile(echt):
            self.skipTest("Testdatei fehlt")
        angaben, bild = self.app._bibliothek_abbild_angaben(echt)
        self.assertEqual("PPSA19015", angaben.get("title_id"))
        self.assertEqual("9.60", bib.firmware_kurz(angaben.get("required_firmware", "")))
        self.assertTrue(bild and bild.startswith(b"\x89PNG"))
        ergebnis = self.app._bibliothek_einbauten({"path": echt, "kind": "ffpkg"})
        self.assertEqual("ok", ergebnis["zustand"])

    def test_ein_backport_ordner_neben_dem_spiel_wird_erkannt(self) -> None:
        """``backports/<Title-ID>`` (so legt ihn "Nur Backport-Ordner erstellen" an) zeigt BACKPORT und Ziel-FW."""
        basis = Path(os.path.dirname(self.ohne))
        spiel = _dump(basis, "PPSA01330-ohne-eigene-fakelib", {})
        backport = basis / "backports" / "PPSA01330 Testspiel" / "fakelib"
        backport.mkdir(parents=True)
        (backport / "FW4").write_bytes(b"")
        (backport / "libSceAgc.sprx").write_bytes(b"x")
        self.addCleanup(shutil.rmtree, str(basis / "backports"), True)
        self.zustand["eintraege"].append({"path": spiel, "kind": "folder", "size": None,
                                          "meta": {"title": "Neben", "title_id": "PPSA01330"}})
        self.zustand["filtern"]()
        pfad = spiel
        self.assertTrue(_schleife_bis(lambda: pfad in self.zustand["ansicht"]["einbauten"]))
        ergebnis = self.zustand["ansicht"]["einbauten"][pfad]
        self.assertEqual(["fw4"], ergebnis["backport"])
        self.assertIn("backports/PPSA01330 Testspiel", ergebnis["ueber"])
        self.assertEqual(["Dump-Ordner", self.app._t("library.marke_bp"), self.app._t("library.marke_fw", fw="4.00")],
                         self._chip_texte(self._eintrag(spiel)))
        baum = self.zustand["liste"]
        zellen = {baum.set(iid, "path"): baum.set(iid, "firmware") for iid in baum.get_children()}
        self.assertEqual(self.app._t("library.karte_nur_backport", bp="4.00"), zellen[spiel])

    def test_ein_leerer_backport_ordner_ohne_fakelib_zaehlt_nicht(self) -> None:
        basis = Path(os.path.dirname(self.ohne))
        spiel = _dump(basis, "PPSA01331-leer", {})
        (basis / "backports" / "PPSA01331").mkdir(parents=True)
        self.addCleanup(shutil.rmtree, str(basis / "backports"), True)
        self.zustand["eintraege"].append({"path": spiel, "kind": "folder", "size": None,
                                          "meta": {"title": "Leer", "title_id": "PPSA01331"}})
        self.zustand["filtern"]()
        self.assertTrue(_schleife_bis(lambda: spiel in self.zustand["ansicht"]["einbauten"]))
        self.assertEqual([], self.zustand["ansicht"]["einbauten"][spiel]["backport"])
        self.assertNotIn("ueber", self.zustand["ansicht"]["einbauten"][spiel])

    def test_bei_abbildern_wird_die_firmware_im_hintergrund_nachgelesen(self) -> None:
        """Ohne Anklicken: Ein Abbild bekommt die verlangte Firmware auf Karte und Liste (29.10.2026)."""
        abbild = os.path.join(os.path.dirname(self.ffpkg), "PPSA01329.ffpfsc")
        Path(abbild).write_bytes(b"\0" * 64)
        self.zustand["eintraege"].append({"path": abbild, "kind": "ffpfsc", "size": 64,
                                          "meta": {"title": "Abbild", "title_id": "PPSA01329"}})
        gelesen: list = []

        def _angaben(pfad: str) -> dict:
            gelesen.append(pfad)
            return {"required_firmware": "09.00.00.00", "gelesen": "1"}

        with mock.patch.object(self.app, "_bibliothek_erweiterte_angaben", side_effect=_angaben):
            self.zustand["ansicht"]["erweitert"].pop(abbild, None)
            self.zustand["filtern"]()
            self.assertTrue(_schleife_bis(lambda: bool(self._fw_marken(self._eintrag(abbild)))),
                            "Die Firmware kam nicht auf die Karte.")
        marke = self.app._t("library.marke_fw", fw="9.00")
        self.assertEqual([(marke, "neutral")], self._fw_marken(self._eintrag(abbild)))
        self.assertIn(marke, self._chip_texte(self._eintrag(abbild)), "Gezeichnet ist sie auch.")
        self.assertEqual([abbild], gelesen, "Nur Abbilder werden gelesen - kein Ordner, kein ffpkg.")
        baum = self.zustand["liste"]
        zellen = {baum.set(iid, "path"): baum.set(iid, "firmware") for iid in baum.get_children()}
        self.assertEqual(self.app._t("library.karte_fw", fw="9.00"), zellen[abbild])

    def test_die_liste_hat_eine_firmware_spalte(self) -> None:
        self._firmware_setzen(self.alle, "10.01")
        baum = self.zustand["liste"]
        zellen = {baum.set(iid, "path"): baum.set(iid, "firmware") for iid in baum.get_children()}
        self.assertEqual(self.app._t("library.karte_fw_backport", fw="10.01", bp="10.00"), zellen[self.alle])
        self.assertEqual("–", zellen[self.ohne])

    def test_die_spalte_der_liste(self) -> None:
        baum = self.zustand["liste"]
        zellen = {baum.set(iid, "path"): baum.set(iid, "einbauten")
                  for iid in baum.get_children()}
        self.assertEqual("AMPR · PlayGo · BACKPORT", zellen[self.alle])
        self.assertEqual("–", zellen[self.ohne])
        self.assertEqual("?", zellen[self.ffpkg])


@unittest.skipUnless(_TK_DA, "ohne Anzeige kein Fenster")
class StartTests(unittest.TestCase):
    """Der Knopf "Auf PS5 starten" - ohne Konsole, websrv nachgebaut."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.app = GUI(_WURZEL)
        cls.app._current_language = "de"
        cls._laden = mock.patch.object(
            cls.app, "_load_setting",
            side_effect=lambda k, v=None, _alt=cls.app._load_setting:
            {"library_scan_folders": [], "library_quelle": "pc",
             "library_ansicht": "kacheln"}.get(k, _alt(k, v)))
        cls._laden.start()
        cls._speichern = mock.patch.object(cls.app, "_save_setting", lambda k, v: None)
        cls._speichern.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.app._konsole_seite_setzen("uebersicht")
        cls.app._ansicht_setzen("umwandeln")
        _WURZEL.update()
        cls._speichern.stop()
        cls._laden.stop()

    def setUp(self) -> None:
        self.app._ansicht_setzen("konsole")
        self.app._konsole_seite_setzen("bibliothek")
        _WURZEL.update()
        self.zustand = self.app._bibliothek
        self.eintrag = {"path": "C:/x/PPSA01325-app", "kind": "folder", "size": None,
                        "meta": {"title": "Astro Bot", "title_id": "PPSA01325"}}
        self.zustand["eintraege"][:] = [self.eintrag]
        self.zustand["ansicht"]["gewaehlt"] = self.eintrag["path"]
        adresse = mock.patch.object(self.app, "_bibliothek_ps5_adresse",
                                    return_value="192.0.2.1")
        adresse.start()
        self.addCleanup(adresse.stop)

    def tearDown(self) -> None:
        self.zustand["ansicht"]["gewaehlt"] = ""
        self.zustand["eintraege"].clear()

    def _status(self) -> str:
        return self.zustand["ansicht"]["status"][0]

    def test_nein_heisst_keine_anfrage(self) -> None:
        with mock.patch.object(APP.messagebox, "askyesno", return_value=False), \
                mock.patch.object(APP.titelstart, "titel_starten") as starten:
            self.zustand["starten"]()
        starten.assert_not_called()

    def test_ja_startet_ueber_websrv(self) -> None:
        with mock.patch.object(APP.messagebox, "askyesno", return_value=True) as frage, \
                mock.patch.object(APP.titelstart, "titel_starten",
                                  return_value=(titelstart.GESTARTET, "")) as starten:
            self.zustand["starten"]()
            self.assertTrue(_schleife_bis(lambda: self._status() == "library.start_gesendet"))
        starten.assert_called_once_with("192.0.2.1", "PPSA01325", klog_port=self.app._ps5_klog_port())
        self.assertIn("PPSA01325", frage.call_args[0][1])
        self.assertIn("beendet", frage.call_args[0][1], "Die Rueckfrage warnt nicht.")

    def test_ohne_websrv_wird_er_nur_auf_zuruf_gestartet(self) -> None:
        antworten = iter([(titelstart.NICHT_ERREICHBAR, "refused"),
                          (titelstart.GESTARTET, "")])
        with mock.patch.object(APP.messagebox, "askyesno", return_value=True) as frage, \
                mock.patch.object(APP.titelstart, "titel_starten",
                                  side_effect=lambda *_a, **_k: next(antworten)) as starten, \
                mock.patch.object(self.app, "_konsole_dienst_starten",
                                  return_value=True) as dienst:
            self.zustand["starten"]()
            self.assertTrue(_schleife_bis(lambda: self._status() == "library.start_gesendet"))
        self.assertEqual(2, frage.call_count, "Start und websrv - je eine Frage.")
        dienst.assert_called_once()
        self.assertEqual(("websrv", "192.0.2.1"), dienst.call_args[0][:2])
        self.assertEqual(2, starten.call_count)

    def test_abgelehnt_sagt_es(self) -> None:
        with mock.patch.object(APP.messagebox, "askyesno", return_value=True), \
                mock.patch.object(APP.messagebox, "showwarning") as warnung, \
                mock.patch.object(APP.titelstart, "titel_starten",
                                  return_value=(titelstart.ABGELEHNT, "0x80940033")):
            self.zustand["starten"]()
            self.assertTrue(_schleife_bis(lambda: warnung.called))
        self.assertIn("PPSA01325", warnung.call_args[0][1])
        self.assertIn("0x80940033", warnung.call_args[0][1], "Der Code der Konsole fehlt in der Meldung.")
        self.assertEqual("library.start_gescheitert", self._status())

    def test_offenes_ergebnis_warnt_nicht(self) -> None:
        """websrv sagt 503 auch bei gelungenem Start (05.12.2026) - ohne Aussage des Kernel-Protokolls keine Warnung,
        nur der Stand in der Statuszeile."""
        with mock.patch.object(APP.messagebox, "askyesno", return_value=True), \
                mock.patch.object(APP.messagebox, "showwarning") as warnung, \
                mock.patch.object(APP.titelstart, "titel_starten",
                                  return_value=(titelstart.UNKLAR, "HTTP 503, kein Kernel-Protokoll")):
            self.zustand["starten"]()
            self.assertTrue(_schleife_bis(lambda: self._status() == "library.start_unklar"))
        warnung.assert_not_called()

    def test_der_knopf_steht_auf_der_karte_und_im_streifen(self) -> None:
        """Die Detailspalte gibt es nicht mehr: "Starten" ist der Akzentknopf jeder Karte
        und - fuer die Liste - der des Streifens darunter."""
        specs = {s.name: s for s in self.zustand["inhalt"](self.eintrag)["knoepfe"]}
        self.assertEqual("Starten", specs["start"].text)
        self.assertEqual("akzent", specs["start"].stil)
        self.assertTrue(specs["start"].aktiv)
        knopf = self.zustand["start_knopf"]
        self.assertIs(knopf, self.zustand["streifen_knoepfe"]["start"])
        self.zustand["details"](self.eintrag)
        _WURZEL.update_idletasks()
        self.assertEqual("Starten", knopf.cget("text"))
        self.assertEqual("normal", str(knopf.cget("state")))
        self.assertEqual("akzent", knopf.stil)
        self.assertIs(self.zustand["streifen"].innen, knopf.master.master)

    def test_ohne_title_id_ist_starten_gesperrt_und_sagt_warum(self) -> None:
        ohne = {"path": "C:/x/ohne-kennung", "kind": "folder", "size": None,
                "meta": {"title": "Ohne Kennung"}}
        specs = {s.name: s for s in self.zustand["inhalt"](ohne)["knoepfe"]}
        self.assertFalse(specs["start"].aktiv)
        self.zustand["gesperrt"]("start", ohne)
        self.assertEqual(self.app._t("library.gesperrt_start"), self.zustand["ansicht"]["status"][1]["text"])

    def test_der_knopf_der_karte_startet_ueber_dieselbe_funktion(self) -> None:
        """Eine Karte waehlen und starten: die Rueckfrage kommt, ein Nein schickt nichts."""
        with mock.patch.object(APP.messagebox, "askyesno", return_value=False) as frage, \
                mock.patch.object(APP.titelstart, "titel_starten") as starten:
            self.zustand["aktion"]("start", self.eintrag)
        frage.assert_called_once()
        starten.assert_not_called()
        self.assertEqual(self.eintrag["path"], self.zustand["ansicht"]["gewaehlt"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
