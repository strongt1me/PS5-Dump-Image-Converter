# -*- coding: utf-8 -*-
"""Behobene Befunde der Gesamtpruefung vom 22.12.2026, Runde 2 - Bibliothek, Einstellungen, Kommandozeile, kleine Module.

* L1  "Alle umbenennen" zerreisst kein geteiltes Paket, und das Zusammenfuegen sagt, wenn der Teil ``_sc`` fehlt
* L2  Ein Titel mit Nullzeichen oder halbem Emoji bricht das Umbenennen nicht ab - es gibt immer ein Protokoll
* L3  Ein halbes Emoji legt den Suchlauf nicht lahm; scheitert er doch, sagt es das Programm
* L4  Die Content-ID eines fremden Titels kommt nicht in eine neue ``param.json``
* L5  Kommandozeile: leere Quelle, unbrauchbare Vorlage und wirkungsloser Port enden mit 2; ``--temp`` gilt nur fuer den Lauf
* L6  Umbenennen: Packprofil zieht mit, Suchordner folgt, was gerade laeuft bleibt, andere Schreibung geht auf jedem System
* L7  Titelbild: Ein Lesefehler ist kein "hat keins"; ein spaeter ergaenztes ``icon0.png`` wird gefunden
* L8  Suchlauf: ein eigener Ordner ``Media`` wird durchsucht, verschachtelte Suchordner zaehlen ein Spiel nur einmal
* L9  Quelle loeschen: Benutzerordner in OneDrive und anderen Sprachen sind geschuetzt, der Grund eines Fehlschlags steht da
* L10 ``param.json``: ``conceptId`` als Zahl und ``null`` werden repariert statt die Datei zu ersetzen
* L11 Nicht speicherbare Einstellungen stehen einmal im Protokoll
"""
from __future__ import annotations

import contextlib
import io
import json
import os
import struct
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

PROJEKT = Path(__file__).resolve().parent.parent
if str(PROJEKT) not in sys.path:
    sys.path.insert(0, str(PROJEKT))

import pruefumgebung                                        # noqa: E402,F401
import PS5ImageConverter_Pro_FINAL_revised as APP           # noqa: E402
from ps5_validator.utils import bibliothek as bib            # noqa: E402
from ps5_validator.utils import i18n                         # noqa: E402
from ps5_validator.utils import param_check as pc            # noqa: E402
from ps5_validator.utils import pkg_merger                   # noqa: E402
from ps5_validator.utils import quelle_loeschen as ql        # noqa: E402

GUI = APP.PS5ConverterGUI
QUELLE = Path(APP.__file__).read_text(encoding="utf-8")
SPRACHEN = ("de", "en", "es", "it", "fr")


def _t(schluessel: str, **w) -> str:
    return schluessel + ("|" + ",".join("%s=%s" % kv for kv in sorted(w.items())) if w else "")


def _gui() -> "APP.PS5ConverterGUI":
    g = GUI.__new__(GUI)
    g._t = _t
    g._log = []
    g._append_to_log = g._log.append
    g.is_running = False
    return g


def _eintrag(pfad, **meta) -> dict:
    angaben = {"title": "Elden Ring", "title_id": "PPSA04610", "version": "01.017.000"}
    angaben.update(meta)
    return {"path": str(pfad), "kind": "pkg", "meta": angaben, "size": None}


class _Ablage(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory(prefix="gp2212_bib_")
        self.addCleanup(tmp.cleanup)
        self.t = Path(tmp.name)
        self.protokolle = str(self.t / "protokolle")

    def datei(self, name: str, inhalt: bytes = b"x") -> Path:
        pfad = self.t / name
        pfad.parent.mkdir(parents=True, exist_ok=True)
        pfad.write_bytes(inhalt)
        return pfad


# ------------------------------------------------------------------------------------------------------------- L1
class TeilpaketTests(_Ablage):
    def test_teile_bleiben_zusammen(self) -> None:
        teile = [self.datei("d/Spiel" + e) for e in ("_0.pkg", "_1.pkg", "_SC.pkg")]
        einzeln = self.datei("d/Anderes_2.pkg")                     # endet nur zufaellig so
        plan = bib.umbenennen_planen([_eintrag(p) for p in (*teile, einzeln)], "kennung")
        self.assertEqual([bib.TEILPAKET] * 3 + [bib.BEREIT], [z["zustand"] for z in plan])
        ergebnis = bib.umbenennen_ausfuehren(plan, self.protokolle)
        self.assertEqual(1, len(ergebnis["erledigt"]))
        self.assertTrue(all(p.exists() for p in teile))
        for sprache in SPRACHEN:
            for zustand in (bib.TEILPAKET, bib.IN_GEBRAUCH):
                self.assertNotIn("library.zustand", i18n.translate(sprache, "library.zustand." + zustand))

    def _satz(self) -> Path:
        kopf = bytearray(0x60)
        kopf[0:4] = pkg_merger.FIH_MAGIC
        kopf[0x05] = 0x00
        struct.pack_into("<H", kopf, 0x06, pkg_merger.FIH_REQUIRED_FORMAT_VERSION)
        struct.pack_into("<Q", kopf, 0x10, 0x10)
        struct.pack_into("<Q", kopf, 0x18, 0x50)
        struct.pack_into("<Q", kopf, 0x58, 0x60)
        return self.datei("d/Spiel_0.pkg", bytes(kopf))

    def test_das_zusammenfuegen_nennt_den_fehlenden_kopfteil(self) -> None:
        wurzel = self._satz()
        zeilen: list = []
        pkg_merger.merge_split_set([str(wurzel)], None, str(self.t / "aus.pkg"), log=zeilen.append)
        self.assertTrue(any("_sc" in z for z in zeilen), zeilen)
        meta = self.datei("d/Spiel_sc.pkg", pkg_merger.CNT_MAGIC + b"\0" * 12)
        zeilen.clear()
        pkg_merger.merge_split_set([str(wurzel)], str(meta), str(self.t / "aus2.pkg"), log=zeilen.append)
        self.assertFalse(any("unvollstaendig" in z for z in zeilen), zeilen)


# ------------------------------------------------------------------------------------------------------------- L2 / L6
class UmbenennenTests(_Ablage):
    def test_nullzeichen_und_halbes_emoji_brechen_nichts_ab(self) -> None:
        a, b, c = (self.datei("%d.ffpkg" % i) for i in range(3))
        plan = [{"zustand": bib.BEREIT, "alt": str(a), "neu": str(self.t / "neu a.ffpkg")},
                {"zustand": bib.BEREIT, "alt": str(b), "neu": str(self.t / "neu\0b.ffpkg")},
                {"zustand": bib.BEREIT, "alt": str(c), "neu": str(self.t / "neu \ud83d.ffpkg")}]
        umbenannt: list = []

        def tun(alt: str, neu: str) -> None:
            if "\0" in neu:
                raise ValueError("embedded null character")
            umbenannt.append((alt, neu))

        ergebnis = bib.umbenennen_ausfuehren(plan, self.protokolle, umbenennen=tun)
        self.assertEqual([str(a), str(c)], [alt for alt, _neu in ergebnis["erledigt"]])
        self.assertEqual([str(b)], [alt for alt, _grund in ergebnis["fehler"]])
        self.assertEqual("", ergebnis["protokoll_fehler"])
        with open(ergebnis["protokoll"], encoding="utf-8") as fh:
            self.assertEqual([[alt, neu] for alt, neu in umbenannt], json.load(fh)["paare"])

    def test_das_packprofil_zieht_mit_um_und_wieder_zurueck(self) -> None:
        dump = self.t / "alt"
        dump.mkdir()
        profil = self.datei("alt_ampr_pack.toml", b"workers = 2\n")
        ergebnis = bib.umbenennen_ausfuehren(bib.umbenennen_planen([_eintrag(dump)], "kennung"), self.protokolle)
        self.assertEqual([(str(dump), str(self.t / "PPSA04610"))], ergebnis["erledigt"], "gezaehlt wird nur das Spiel")
        self.assertTrue((self.t / "PPSA04610_ampr_pack.toml").is_file())
        self.assertFalse(profil.exists())
        bib.rueckgaengig(ergebnis["protokoll"])
        self.assertTrue(dump.is_dir())
        self.assertTrue(profil.is_file())

    def test_was_die_laufende_aufgabe_benutzt_bleibt(self) -> None:
        dump, anderes = self.t / "Quelle", self.t / "Anderes"
        dump.mkdir()
        anderes.mkdir()
        g = _gui()
        g._lauf_quelle, g._batch_sources, g.task_final_output_path = str(dump), [], str(self.t / "aus" / "x.ffpfsc")
        self.assertFalse(g._bibliothek_pfad_in_gebrauch(str(dump)), "kein Lauf")
        g.is_running = True
        plan = bib.umbenennen_planen([_eintrag(dump), _eintrag(anderes, title_id="PPSA00002")], "kennung")
        ergebnis = bib.umbenennen_ausfuehren(plan, self.protokolle, gesperrt=g._bibliothek_pfad_in_gebrauch)
        self.assertEqual([(str(dump), bib.IN_GEBRAUCH)], ergebnis["fehler"])
        self.assertEqual([str(anderes)], [alt for alt, _neu in ergebnis["erledigt"]])
        self.assertTrue(g._bibliothek_pfad_in_gebrauch(str(self.t)), "der Ordner, in dem die Quelle liegt")
        self.assertTrue(g._bibliothek_pfad_in_gebrauch(str(self.t / "aus" / "x.ffpfsc")))

    def test_nur_andere_schreibung_geht_auch_ohne_normcase(self) -> None:
        """macOS: Das Dateisystem faltet, ``normcase`` nicht."""
        alt = self.datei("elden ring.pkg")
        with mock.patch.object(bib.os.path, "normcase", lambda p: p), \
                mock.patch.object(bib.os.path, "samefile", lambda a, b: a.lower() == b.lower()), \
                mock.patch.object(bib, "neuer_name", lambda *_a: "Elden Ring"), \
                mock.patch.object(bib.os.path, "exists", lambda p: Path(p).name.lower() == "elden ring.pkg"):
            self.assertEqual(bib.BEREIT, bib.umbenennen_planen([_eintrag(alt)], "kennung")[0]["zustand"])

    def test_ein_umbenannter_suchordner_bleibt_eingetragen(self) -> None:
        g = _gui()
        stand = {"library_scan_folders": [str(self.t / "Spiele"), str(self.t / "Spiele" / "PS5"), str(self.t / "Spiele2")]}
        g._load_setting = lambda name, vorgabe=None: stand.get(name, vorgabe)
        g._save_setting = stand.__setitem__
        g._bibliothek_suchordner_nachziehen([(str(self.t / "Spiele"), str(self.t / "Neu"))])
        self.assertEqual([str(self.t / "Neu"), str(self.t / "Neu" / "PS5"), str(self.t / "Spiele2")], stand["library_scan_folders"])


# ------------------------------------------------------------------------------------------------------------- L3 / L7 / L8
class SuchlaufTests(_Ablage):
    def test_ein_halbes_emoji_im_titel_wird_gemerkt(self) -> None:
        speicher = bib.Bildspeicher(str(self.t / "bilder"))
        gut, kaputt = self.datei("gut.ffpkg"), self.datei("kaputt.ffpkg")
        speicher.scan_schreiben(str(kaputt), {"title": "Halb \ud83d"})
        speicher.scan_schreiben(str(gut), {"title": "Ganz"})
        neu = bib.Bildspeicher(str(self.t / "bilder"))
        self.assertEqual("Ganz", neu.scan_lesen(str(gut))["title"])
        self.assertEqual("Halb \ud83d", neu.scan_lesen(str(kaputt))["title"])

    def test_ein_gescheiterter_suchlauf_meldet_sich(self) -> None:
        stelle = QUELLE.index('logger.exception("Bibliothek: Suchlauf")')
        self.assertIn('self._t("library.scan_fehler", fehler=exc)', QUELLE[stelle:stelle + 300])
        for sprache in SPRACHEN:
            self.assertIn("Grund", i18n.translate(sprache, "library.scan_fehler", fehler="Grund"))

    def test_ein_ordner_media_ausserhalb_eines_spiels_wird_durchsucht(self) -> None:
        eigen = self.datei("Media/PS5/a.ffpkg")
        self.datei("halbes Spiel/sce_module/libc.prx")
        self.datei("halbes Spiel/Media/b.ffpkg")
        funde = [f["pfad"] for f in bib.ordner_durchsuchen(str(self.t))]
        self.assertIn(str(eigen), funde)
        self.assertFalse([f for f in funde if f.endswith("b.ffpkg")], "im Spiel bleibt Media aussen vor")

    def test_verschachtelte_suchordner_zaehlen_ein_spiel_einmal(self) -> None:
        stelle = QUELLE.index("funde = list(einmal.values())")
        self.assertIn('einmal.setdefault(os.path.normcase(os.path.abspath(str(fund.get("pfad") or ""))), fund)', QUELLE[stelle - 300:stelle])
        self.assertLess(stelle, QUELLE.index("collected = self._library_eintraege(", stelle - 10))

    def test_ein_lesefehler_ist_kein_hat_keins(self) -> None:
        g = _gui()
        g._bibliothek_bilder = bib.Bildspeicher(str(self.t / "bilder"))
        g._bibliothek_bildspeicher = lambda: g._bibliothek_bilder
        abbild = self.datei("Spiel.ffpfsc")
        g._bibliothek_abbild_angaben = mock.Mock(side_effect=OSError("gesperrt"))
        g._read_game_meta_and_cover = mock.Mock(return_value=({}, None))
        self.assertEqual("", g._bibliothek_cover_datei(str(abbild)))
        self.assertFalse(g._bibliothek_bilder.kennt_ohne_bild(str(abbild)))
        self.assertEqual("", g._bibliothek_cover_datei(str(abbild)))
        self.assertEqual(1, g._bibliothek_abbild_angaben.call_count, "bis zur naechsten Suche nicht noch einmal oeffnen")
        g.__dict__.pop("_cover_lesefehler")                         # neue Suche, die Datei ist wieder frei
        g._bibliothek_abbild_angaben = mock.Mock(return_value=({}, b"\x89PNG\r\n\x1a\n" + b"0" * 64))
        self.assertTrue(g._bibliothek_cover_datei(str(abbild)))

    def test_ein_ergaenztes_icon_wird_gefunden(self) -> None:
        from PIL import Image
        g = _gui()
        g._bibliothek_bilder = bib.Bildspeicher(str(self.t / "bilder"))
        g._bibliothek_bildspeicher = lambda: g._bibliothek_bilder
        dump = self.t / "Dump"
        (dump / "sce_sys").mkdir(parents=True)
        g._read_game_meta_and_cover = lambda pfad: ({}, None)
        self.assertEqual("", g._bibliothek_cover_datei(str(dump)))
        self.assertTrue(g._bibliothek_bilder.kennt_ohne_bild(str(dump)), "wirklich ohne Bild: gemerkt")
        (dump / "sce_sys" / "icon0.png").write_bytes(b"png")
        g._read_game_meta_and_cover = lambda pfad: ({}, Image.new("RGB", (8, 8)))
        self.assertTrue(g._bibliothek_cover_datei(str(dump)))


# ------------------------------------------------------------------------------------------------------------- L4
class ContentIdTests(unittest.TestCase):
    def test_die_kennung_eines_anderen_titels_wird_nicht_uebernommen(self) -> None:
        from test_content_id import _gui as cid_gui
        for online, erwartet in (("EP1234-PPSA99999_00-ANDERESSPIEL0000", "UP0000-PPSA19015_00-SPIEL00000000000"),
                                 ("UP8016-PPSA19015_00-0489895718491618", "UP8016-PPSA19015_00-0489895718491618")):
            with self.subTest(online=online), tempfile.TemporaryDirectory() as tmp:
                ordner = os.path.join(tmp, "PPSA19015-app0")
                os.makedirs(os.path.join(ordner, "sce_sys"))
                self.assertTrue(cid_gui(online={"title": "Spiel", "content_id": online})._offer_create_param_json(ordner, missing=True))
                with open(os.path.join(ordner, "sce_sys", "param.json"), encoding="utf-8") as fh:
                    daten = json.load(fh)
                self.assertEqual(erwartet, daten["contentId"])
                self.assertTrue(pc.pruefe_daten(daten).ok)


# ------------------------------------------------------------------------------------------------------------- L5
class KommandozeileTests(unittest.TestCase):
    def _lauf(self, *argumente: str) -> "tuple[int, str]":
        """Bis zur Eingabepruefung - kaeme der Aufruf weiter, baute er das Fenster auf (hier ein Fehler)."""
        args = APP._build_cli_parser().parse_args(["--cli", *argumente])
        fehler = io.StringIO()
        with contextlib.redirect_stderr(fehler), mock.patch.object(APP, "_prepare_cli_streams", lambda: None), \
                mock.patch.object(APP.tk, "Tk", side_effect=AssertionError("die Eingabe wurde angenommen")) as fenster:
            rc = APP._run_cli(args)
        fenster.assert_not_called()
        return rc, fehler.getvalue()

    def test_leere_quelle(self) -> None:
        for quelle in ("", "   "):
            rc, text = self._lauf("--task", "5", "--source", quelle, "--dest", tempfile.gettempdir(), "--quelle-loeschen", "--yes")
            self.assertEqual(2, rc)
            self.assertIn("--source", text)

    def test_unbrauchbare_vorlage(self) -> None:
        rc, text = self._lauf("--task", "1", "--source", tempfile.gettempdir(), "--dest", tempfile.gettempdir(), "--ausgabename", "{titel}")
        self.assertEqual(2, rc)
        self.assertIn("--ausgabename", text)
        self.assertNotIn("settings_dialog.", text, "uebersetzt")

    def test_port_ohne_wirkung(self) -> None:
        args = APP._build_cli_parser().parse_args(["--cli", "--mode", "ampr_manager", "--ampr-action", "ampr_index", "--ampr-port", "2121"])
        self.assertIn("--ampr-port", APP._validate_ampr_args(args) or "")

    def test_die_hilfe_nennt_nur_schalter_die_es_gibt(self) -> None:
        hilfe = APP._build_cli_parser().format_help()
        self.assertNotIn("--ja", hilfe)
        self.assertIn("--yes", hilfe)

    def test_temp_gilt_nur_fuer_den_lauf(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            for cli in (False, True):
                g = _gui()
                g.temp_path = mock.Mock(get=lambda: tmp, set=lambda _w: None)
                g._cli_temp = cli
                g._load_setting = lambda _name, vorgabe=None: "D:\\eigener" if _name == "temp_dir" else vorgabe
                gespeichert: dict = {}
                g._save_setting = gespeichert.__setitem__
                self.assertEqual(os.path.normpath(tmp), g._get_runtime_temp_dir())
                self.assertEqual({} if cli else {"temp_dir": os.path.normpath(tmp)}, gespeichert)
        self.assertIn("app._cli_temp = True", QUELLE)


# ------------------------------------------------------------------------------------------------------------- L9
class QuelleLoeschenTests(_Ablage):
    def test_benutzerordner_in_onedrive_und_anderen_sprachen(self) -> None:
        heim = self.t / "users" / "anna"
        with mock.patch.object(ql.os.path, "expanduser", lambda _p: str(heim)):
            for rel in ("OneDrive", "OneDrive - Firma", "OneDrive/Desktop", "OneDrive/Dokumente", "OneDrive - Firma/Documents", "Musik",
                        "Schreibtisch", "Descargas", "Movies", "Desktop"):
                (heim / rel).mkdir(parents=True, exist_ok=True)
                self.assertTrue(ql._gefaehrlich(str(heim / rel)), rel)
            for rel in ("OneDrive/Desktop/Mein Dump", "Spiele/Musik", "Dumps"):
                (heim / rel).mkdir(parents=True, exist_ok=True)
                self.assertFalse(ql._gefaehrlich(str(heim / rel)), rel)

    def test_der_grund_steht_da(self) -> None:
        ordner = self.t / "Dump"
        ordner.mkdir()
        self.datei("Dump/a.bin")
        with mock.patch.object(APP.shutil, "rmtree", side_effect=PermissionError(13, "wird benutzt")):
            fehler = ql.loeschen(str(ordner), ordner_loeschen=lambda p: APP._rmtree_force(p, ignore_errors=False))
        self.assertIn("wird benutzt", fehler)
        self.assertEqual(1, QUELLE.count("quelle_loeschen.loeschen("))
        for text in (QUELLE, (PROJEKT / "ps5_validator" / "ui" / "ps5_pkg_fenster.py").read_text(encoding="utf-8")):
            stelle = text.index("quelle_loeschen.loeschen(")
            self.assertIn("_rmtree_force(p, ignore_errors=False)", text[stelle:stelle + 200])
            self.assertIn('"quelle_loeschen.grund.bleibt"', text[stelle:stelle + 500])


# ------------------------------------------------------------------------------------------------------------- L10
class ParamReparaturTests(unittest.TestCase):
    def test_zahl_und_null(self) -> None:
        for feld, wert, erwartet in (("conceptId", 10001234, "10001234"), ("conceptId", None, None), ("applicationDrmType", None, "standard")):
            with self.subTest(feld=feld, wert=wert):
                daten = pc.neu_anlegen(title_id="PPSA12345", content_id=pc.content_id_ersatz("PPSA12345", "Spiel"))
                daten["localizedParameters"]["de-DE"] = {"titleName": "Mein Spiel"}
                daten[feld] = wert
                self.assertFalse(pc.pruefe_daten(daten).ok, "die Pruefung beanstandet es")
                neu, aenderungen = pc.repariere(daten)[:2]
                self.assertTrue(pc.pruefe_daten(neu).ok, pc.pruefe_daten(neu).als_text())
                self.assertEqual(erwartet, neu.get(feld))
                self.assertTrue(aenderungen)
                self.assertEqual("Mein Spiel", neu["localizedParameters"]["de-DE"]["titleName"], "die Sprachtitel bleiben")


# ------------------------------------------------------------------------------------------------------------- L11
class EinstellungenTests(_Ablage):
    def test_nicht_speicherbar_steht_einmal_im_protokoll(self) -> None:
        g = _gui()
        g._settings_lock = threading.RLock()
        ziel = str(self.t / "paths.json")
        g._get_config_path = lambda: ziel
        with mock.patch.object(APP.os, "replace", side_effect=OSError(13, "gesperrt")):
            g._konfiguration_schreiben({"a": 1})
            g._konfiguration_schreiben({"a": 2})
        zeilen = [z for z in g._log if "einstellungen.nicht_gespeichert" in z]
        self.assertEqual(1, len(zeilen), g._log)
        self.assertIn("gesperrt", zeilen[0])
        self.assertEqual(["paths.json.sperre"], os.listdir(self.t), "kein Rest ausser der Sperrdatei (dateisperre)")
        g._konfiguration_schreiben({"a": 3})
        self.assertEqual({"a": 3}, json.loads(Path(ziel).read_text(encoding="utf-8")))
        for sprache in SPRACHEN:
            text = i18n.translate(sprache, "einstellungen.nicht_gespeichert", pfad="P", fehler="F")
            self.assertIn("P", text)
            self.assertIn("F", text)


if __name__ == "__main__":
    unittest.main()
