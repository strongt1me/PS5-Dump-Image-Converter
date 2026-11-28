# -*- coding: utf-8 -*-
"""PS4-/PS5-Pakete als Quelle der Aufgaben 5 und 6 und das PS5-Paket als Ziel (Nutzerwunsch 28.11.2026).

Geprueft wird ``ps5_validator/utils/pkg_quelle.py`` an synthetischen Paketen (Kopf, Eintragstabelle, ``param.sfo`` bzw.
``param.json`` - so gebaut wie in ``test_ps4pkg_bibliothek`` und ``test_bibliothek_paket``) und, wo ``PS5CONV_ECHTE_PAKETE``
sie nennt, an echten Paketen. Dazu die Einbindung im Hauptmodul: Quelltyp, Zielliste, Sperrgruende, Weiche, Namen, die Schleife der
Sammelkonvertierung (Basis + Updates zu einem Spiel, DLC als Ueberspringer) und die Ergebnispruefung eines ``.pkg``.
"""
from __future__ import annotations

import json
import os
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

PROJEKT = Path(__file__).resolve().parent.parent
if str(PROJEKT) not in sys.path:
    sys.path.insert(0, str(PROJEKT))

from ps5_validator.utils import pkg_quelle   # noqa: E402
from ps5_validator.utils.i18n import STRINGS, SUPPORTED_LANGUAGES   # noqa: E402

try:
    import tkinter as tk
    _WURZEL = tk._default_root or tk.Tk()
    _WURZEL.withdraw()
    TK_DA = True
except Exception:   # noqa: BLE001 - keine Anzeige
    TK_DA = False
    _WURZEL = None


# ---------------------------------------------------------------------------------------------------------------------
# Synthetische Pakete
# ---------------------------------------------------------------------------------------------------------------------
def _sfo(werte: dict) -> bytes:
    """Eine ``param.sfo`` (wie ``test_ps4pkg_bibliothek.sfo_bauen``)."""
    schluessel = sorted(werte)
    keys, daten, index = b"", b"", b""
    for name in schluessel:
        wert = werte[name]
        roh, fmt = (struct.pack("<I", wert), 0x0404) if isinstance(wert, int) else (wert.encode("utf-8") + b"\x00", 0x0204)
        index += struct.pack("<HHIII", len(keys), fmt, len(roh), len(roh), len(daten))
        keys += name.encode("ascii") + b"\x00"
        daten += roh
    keys += b"\x00" * ((-len(keys)) % 4)
    key_start = 0x14 + len(index)
    return b"\x00PSF" + struct.pack("<IIII", 0x101, key_start, key_start + len(keys), len(schluessel)) + index + keys + daten


def _cnt(eintraege: "list[tuple[int, bytes]]", content_id: str) -> bytes:
    """Ein CNT-Paket: Kopf 0x5A0, Tabelle bei 0x2000, Eintraege je 0x1000 ab 0x3000 (wie ``test_ps4pkg_bibliothek``)."""
    tabelle, ablage = 0x2000, 0x3000
    zeilen, daten = [], bytearray()
    for kennung, inhalt in eintraege:
        zeilen.append(struct.pack(">IIIIII8x", kennung, 0, 0, 0, ablage, len(inhalt)))
        daten.extend(inhalt.ljust(0x1000, b"\x00"))
        ablage += 0x1000
    kopf = bytearray(0x5A0)
    kopf[0:4] = b"\x7fCNT"
    struct.pack_into(">I", kopf, 0x04, 0x40000001)
    struct.pack_into(">I", kopf, 0x10, len(zeilen))
    struct.pack_into(">I", kopf, 0x18, tabelle)
    kopf[0x40:0x40 + len(content_id)] = content_id.encode("ascii")
    struct.pack_into(">I", kopf, 0x74, 0x1A)
    struct.pack_into(">I", kopf, 0x78, 0x0A000000)
    inhalt = bytearray(0x3000)
    inhalt[:0x5A0] = kopf
    tab = b"".join(zeilen)
    inhalt[tabelle:tabelle + len(tab)] = tab
    return bytes(inhalt) + bytes(daten)


def ps4_paket(pfad: Path, *, title_id="CUSA00001", titel="Mini Spiel", kategorie="gd", app_ver="01.00") -> Path:
    sfo = _sfo({"TITLE": titel, "TITLE_ID": title_id, "CATEGORY": kategorie, "APP_VER": app_ver, "VERSION": "01.00",
                "CONTENT_ID": "UP0000-%s_00-0000000000000000" % title_id, "SYSTEM_VER": 0x05050000})
    pfad.parent.mkdir(parents=True, exist_ok=True)
    pfad.write_bytes(_cnt([(0x1000, sfo), (0x1200, b"\x89PNG\r\n\x1a\nICON")], "UP0000-%s_00-0000000000000000" % title_id))
    return pfad


def ps5_paket(pfad: Path, *, title_id="PPSA01234", titel="Kleines Spiel", spiel=True, signiert=0x00,
              magie=b"\x7fFIH") -> Path:
    """Ein PS5-Paket: FIH-Kopf, bei 0x10000 ein CNT mit ``param.json`` (ein Spiel traegt ``applicationCategoryType``)."""
    param = {"titleId": title_id, "contentVersion": "01.000.000", "contentId": "UP0000-%s_00-0000000000000000" % title_id,
             "localizedParameters": {"defaultLanguage": "en-US", "en-US": {"titleName": titel}},
             "requiredSystemSoftwareVersion": "0x0700000000000000"}
    if spiel:
        param["applicationCategoryType"] = 0
        param["applicationDrmType"] = "standard"
    cnt = _cnt([(0x2000, json.dumps(param).encode("utf-8"))], "UP0000-%s_00-0000000000000000" % title_id)
    kopf = bytearray(0x100)
    kopf[0:4] = magie
    kopf[5] = signiert
    struct.pack_into("<Q", kopf, 0x58, 0x10000)
    pfad.parent.mkdir(parents=True, exist_ok=True)
    pfad.write_bytes(bytes(kopf) + b"\x00" * (0x10000 - len(kopf)) + cnt)
    return pfad


class _Tmp(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory(prefix="pkgquelle_")
        self.addCleanup(tmp.cleanup)
        self.t = Path(tmp.name)


# ---------------------------------------------------------------------------------------------------------------------
# Das Modul
# ---------------------------------------------------------------------------------------------------------------------
class LesenTests(_Tmp):

    def test_ps5_spiel(self) -> None:
        p = pkg_quelle.lesen(str(ps5_paket(self.t / "a.pkg", titel="Crazy: Chicken")))
        self.assertEqual((pkg_quelle.PS5, pkg_quelle.ART_SPIEL, ""), (p.plattform, p.art, p.grund))
        self.assertEqual(("PPSA01234", "Crazy: Chicken", "01.000.000"), (p.title_id, p.titel, p.fassung))
        self.assertEqual(pkg_quelle.ZIELE_PS5, p.ziele)
        self.assertEqual("Crazy Chicken [PPSA01234]", p.anzeigename, "Doppelpunkt raus, Kennung dran")

    def test_ps5_verkaufspaket_ist_gesperrt(self) -> None:
        p = pkg_quelle.lesen(str(ps5_paket(self.t / "r.pkg", signiert=0x80)))
        self.assertEqual(pkg_quelle.GRUND_RETAIL, p.grund)
        self.assertFalse(p.brauchbar)

    def test_ps5_dlc_ohne_spielangaben(self) -> None:
        p = pkg_quelle.lesen(str(ps5_paket(self.t / "d.pkg", spiel=False)))
        self.assertEqual((pkg_quelle.ART_ZUSATZ, pkg_quelle.GRUND_PS5_ZUSATZ), (p.art, p.grund))
        self.assertIn(p.grund, pkg_quelle.GRUENDE_UEBERSPRINGEN)

    def test_ps5_update_lih(self) -> None:
        p = pkg_quelle.lesen(str(ps5_paket(self.t / "u.pkg", magie=b"\x7fLIH")))
        self.assertEqual((pkg_quelle.PS5, pkg_quelle.GRUND_PS5_UPDATE), (p.plattform, p.grund))

    def test_ps4_basis_update_dlc(self) -> None:
        for kategorie, art, grund in (("gd", pkg_quelle.ART_SPIEL, ""),
                                      ("gp", pkg_quelle.ART_UPDATE, pkg_quelle.GRUND_UPDATE_OHNE_BASIS),
                                      ("ac", pkg_quelle.ART_ZUSATZ, pkg_quelle.GRUND_ZUSATZ)):
            with self.subTest(kategorie=kategorie):
                p = pkg_quelle.lesen(str(ps4_paket(self.t / (kategorie + ".pkg"), kategorie=kategorie)))
                self.assertEqual((pkg_quelle.PS4, art, grund), (p.plattform, p.art, p.grund))
                self.assertEqual(pkg_quelle.ZIELE_PS4, p.ziele)

    def test_kein_paket(self) -> None:
        for name, inhalt in (("leer.pkg", b""), ("text.pkg", b"das ist kein paket" * 40)):
            with self.subTest(name=name):
                pfad = self.t / name
                pfad.write_bytes(inhalt)
                self.assertEqual(pkg_quelle.GRUND_KEIN_PAKET, pkg_quelle.lesen(str(pfad)).grund)
                self.assertEqual(pkg_quelle.GRUND_KEIN_PAKET, pkg_quelle.kopf_problem(str(pfad)))
        self.assertEqual("", pkg_quelle.kopf_problem(str(ps5_paket(self.t / "ok.pkg"))))

    def test_vorschau_liest_angaben_und_bild(self) -> None:
        angaben, bild = pkg_quelle.vorschau(str(ps4_paket(self.t / "v.pkg", titel="Tetris")))
        self.assertEqual(("Tetris", "CUSA00001", "01.00"), (angaben["title"], angaben["title_id"], angaben["version"]))
        self.assertTrue(bild.startswith(b"\x89PNG"))
        angaben5, _bild5 = pkg_quelle.vorschau(str(ps5_paket(self.t / "v5.pkg")))
        self.assertEqual("7.00", angaben5["required_firmware"])

    def test_namen_kuerzen(self) -> None:
        lang = "Ein sehr langer Spieltitel mit Umlauten äöü und noch viel mehr Text"
        for ziel, grenze in (("ffpfsc", 58), ("ffpkg", 63), ("pkg", 63)):
            with self.subTest(ziel=ziel):
                name = pkg_quelle.stamm_kuerzen(lang + " [PPSA01234]", ziel)
                self.assertLessEqual(len(name.encode("utf-8")), grenze)
                self.assertTrue(name.endswith(" [PPSA01234]"), "die Kennung bleibt ganz")
        self.assertEqual("Kurz", pkg_quelle.stamm_kuerzen("Kurz", "ffpfsc"))
        self.assertEqual("Paket", pkg_quelle.anzeigename("", "", ""))
        self.assertEqual("datei [PPSA00001]", pkg_quelle.anzeigename("", "PPSA00001", r"C:\x\datei.pkg"))


class BuendelnTests(_Tmp):

    def test_basis_und_updates_werden_ein_spiel(self) -> None:
        upd2 = ps4_paket(self.t / "u102.pkg", kategorie="gp", app_ver="01.02")
        basis = ps4_paket(self.t / "basis.pkg", app_ver="01.00")
        upd5 = ps4_paket(self.t / "u105.pkg", kategorie="gp", app_ver="01.05")
        anderes = ps4_paket(self.t / "anderes.pkg", title_id="CUSA00002")
        dlc = ps4_paket(self.t / "dlc.pkg", kategorie="ac")
        b = pkg_quelle.buendeln([str(upd2), str(basis), str(anderes), str(upd5), str(dlc)])
        # Die Basis nimmt die Stelle des ersten Pakets ihres Titels ein; Updates fallen heraus, DLC bleibt (meldet sich selbst).
        self.assertEqual([str(basis), str(anderes), str(dlc)], b.quellen)
        schl = os.path.normcase(os.path.abspath(str(basis)))
        self.assertEqual([str(upd2), str(upd5)], b.updates[schl], "aufsteigend nach Fassung")

    def test_update_ohne_basis_bleibt_stehen(self) -> None:
        upd = ps4_paket(self.t / "u.pkg", kategorie="gp", app_ver="01.02")
        b = pkg_quelle.buendeln([str(upd)])
        self.assertEqual([str(upd)], b.quellen)
        self.assertEqual({}, {k: v for k, v in b.updates.items() if v})

    def test_zwei_basen_die_neuere_gewinnt(self) -> None:
        alt = ps4_paket(self.t / "alt.pkg", app_ver="01.00")
        neu = ps4_paket(self.t / "neu.pkg", app_ver="01.01")
        b = pkg_quelle.buendeln([str(alt), str(neu)])
        self.assertEqual([str(neu)], b.quellen)
        self.assertEqual([str(alt)], b.weitere_basen[os.path.normcase(os.path.abspath(str(neu)))])

    def test_andere_quellen_bleiben_unberuehrt(self) -> None:
        ordner = self.t / "Spiel"
        ordner.mkdir()
        ps5 = ps5_paket(self.t / "ps5.pkg")
        b = pkg_quelle.buendeln([str(ordner), str(ps5), str(self.t / "x.ffpfsc")])
        self.assertEqual([str(ordner), str(ps5), str(self.t / "x.ffpfsc")], b.quellen)

    def test_ps4_spiel_traegt_die_updates(self) -> None:
        basis = pkg_quelle.lesen(str(ps4_paket(self.t / "b.pkg")))
        upd = pkg_quelle.lesen(str(ps4_paket(self.t / "u.pkg", kategorie="gp", app_ver="01.03")))
        spiel = pkg_quelle.ps4_spiel(basis, [upd])
        self.assertEqual("CUSA00001", spiel.title_id)
        self.assertEqual(["01.03"], [u.app_ver for u in spiel.updates_wirksam])

    def test_ps4_aufgabe_reicht_weiter(self) -> None:
        gemeldet, geschrieben = [], []
        a = pkg_quelle.ps4_aufgabe("T", "q", "z", melden=lambda t, p: gemeldet.append((t, p)),
                                   schreiben=geschrieben.append)
        a.melden("x", 42)
        a.melden("y")
        a.schreiben("zeile")
        self.assertEqual([("x", 42.0), ("y", None)], gemeldet)
        self.assertEqual(["zeile"], geschrieben)
        self.assertFalse(a.abbruch_verlangt)


class TexteTests(unittest.TestCase):
    """Jeder Grund und jede Zeile in allen fuenf Sprachen, mit denselben Platzhaltern."""

    def test_jeder_grund_hat_seinen_text(self) -> None:
        for grund in pkg_quelle.GRUNDE:
            schluessel = "pkgquelle.grund_" + grund
            with self.subTest(grund=grund):
                self.assertIn(schluessel, STRINGS)
                self.assertEqual(set(SUPPORTED_LANGUAGES), set(STRINGS[schluessel]))
                for sprache in SUPPORTED_LANGUAGES:
                    self.assertIn("{name}", STRINGS[schluessel][sprache])

    def test_plattform_und_format_texte(self) -> None:
        for schluessel in ("pkgquelle.plattform_ps4", "pkgquelle.plattform_ps5", "format.pkg", "filetype.pkg_paket",
                           "filetype.alle_quellen", "srccheck.kein_paket", "verify.pkg_ok", "verify.pkg_kein_kopf",
                           "pkgquelle.ziel_hint", "dialog.msg.choose_source_type_task6"):
            with self.subTest(schluessel=schluessel):
                self.assertEqual(set(SUPPORTED_LANGUAGES), set(STRINGS[schluessel]))

    def test_aufgabe_6_nennt_pkg_der_validator_nicht(self) -> None:
        self.assertIn(".pkg", STRINGS["dialog.msg.choose_source_type_task6"]["de"])
        self.assertNotIn(".pkg", STRINGS["dialog.msg.choose_source_type_select"]["de"], "Aufgabe 8 nimmt keine Pakete")
        for sprache in SUPPORTED_LANGUAGES:
            self.assertIn(".pkg", STRINGS["srccheck.what.batch_files"][sprache])
            self.assertIn(".pkg", STRINGS["srccheck.what.universal_convert"][sprache])


# ---------------------------------------------------------------------------------------------------------------------
# Das Hauptmodul
# ---------------------------------------------------------------------------------------------------------------------
@unittest.skipUnless(TK_DA, "Keine Anzeige verfuegbar")
class EinbindungTests(_Tmp):

    @classmethod
    def setUpClass(cls) -> None:
        import PS5ImageConverter_Pro_FINAL_revised as haupt
        cls.haupt = haupt
        cls.app = haupt.PS5ConverterGUI(_WURZEL)
        cls.app._current_language = "de"

    def test_tabellen(self) -> None:
        G = self.haupt.PS5ConverterGUI
        for modus in ("batch_convert", "universal_convert"):
            with self.subTest(modus=modus):
                self.assertIn("pkg", G._MODE_SOURCE_TYPES[modus])
                self.assertEqual("pkg", G._MODE_TARGET_OPTIONS[modus][-1], "hinten angehaengt, die Reihenfolge davor bleibt")
        for modus in ("pack_folder", "unpack_to_exfat", "pack_file", "ffpkg_to_ffpfsc", "ampr_manager", "dump_validator"):
            self.assertNotIn("pkg", G._MODE_SOURCE_TYPES.get(modus, ()), modus)
            self.assertNotIn("pkg", G._MODE_TARGET_OPTIONS.get(modus, ()), modus)
        self.assertIn(".pkg", G._SAMMEL_ENDUNGEN)
        self.assertIn("pkg", G._FORMAT_LABELS, "die Kommandozeile nimmt --format pkg")

    def test_quelltyp_und_annahme(self) -> None:
        ps5 = str(ps5_paket(self.t / "a.pkg"))
        self.assertEqual("pkg", self.app._detect_source_type(ps5))
        for modus in ("batch_convert", "universal_convert"):
            self.assertEqual("", self.app._validate_source_path(ps5, modus), modus)
        for modus in ("pack_file", "ffpkg_to_ffpfsc", "dump_validator", "ampr_manager", "unpack_to_exfat"):
            self.assertNotEqual("", self.app._validate_source_path(ps5, modus), modus)
        kaputt = self.t / "kaputt.pkg"
        kaputt.write_bytes(b"x" * 400)
        self.assertIn("kaputt.pkg", self.app._validate_source_path(str(kaputt), "universal_convert"))

    def test_ein_ordner_voller_pakete_ist_eine_sammelquelle(self) -> None:
        ps4_paket(self.t / "pakete" / "a.pkg")
        ps5_paket(self.t / "pakete" / "b.pkg")
        gefunden = self.app._sammelquellen_aufloesen([str(self.t / "pakete")])
        self.assertEqual(["a.pkg", "b.pkg"], [os.path.basename(p) for p in gefunden])

    def test_zielliste_nach_plattform(self) -> None:
        ps4 = str(ps4_paket(self.t / "ps4.pkg"))
        ps5 = str(ps5_paket(self.t / "ps5.pkg"))
        self.assertEqual(("folder", "ffpfsc", "exfat"), self.app._get_target_options("universal_convert", ps4))
        self.assertEqual(("folder", "ffpfsc", "ffpfs", "exfat", "ffpkg"),
                         self.app._get_target_options("universal_convert", ps5))
        ordner = self.t / "Spiel"
        (ordner / "sce_sys").mkdir(parents=True)
        (ordner / "sce_sys" / "param.json").write_text("{}")
        self.assertIn("pkg", self.app._get_target_options("universal_convert", str(ordner)), "Ordner -> .pkg")

    def test_sperrgruende(self) -> None:
        ps4 = str(ps4_paket(self.t / "Tetris.pkg"))
        ps5 = str(ps5_paket(self.t / "Spiel.pkg"))
        dlc = str(ps5_paket(self.t / "DLC.pkg", spiel=False))
        retail = str(ps5_paket(self.t / "Retail.pkg", signiert=0x80))
        G = self.app
        self.assertEqual("", G._conversion_block_reason("pkg", "ffpfsc", "universal_convert", ps4))
        self.assertIn("PS4", G._conversion_block_reason("pkg", "ffpkg", "universal_convert", ps4))
        self.assertIn("schon ein Paket", G._conversion_block_reason("pkg", "pkg", "universal_convert", ps5))
        self.assertIn("DLC", G._conversion_block_reason("pkg", "ffpfsc", "universal_convert", dlc))
        self.assertIn("Retail", G._conversion_block_reason("pkg", "exfat", "universal_convert", retail))
        self.assertEqual("", G._conversion_block_reason("pkg", "ffpkg", "universal_convert", ps5))

    def test_weiche(self) -> None:
        with mock.patch.object(self.app, "_mode_paket_quelle", return_value=True) as quelle, \
                mock.patch.object(self.app, "_mode_zu_paket", return_value=True) as ziel:
            for z in ("folder", "ffpfsc", "ffpfs", "exfat", "ffpkg"):
                self.assertTrue(self.app._execute_conversion_by_type("pkg", z, "q.pkg", "d"))
            for q in ("folder", "ffpfsc", "exfat", "ffpkg"):
                self.assertTrue(self.app._execute_conversion_by_type(q, "pkg", "q", "d"))
        self.assertEqual(["folder", "ffpfsc", "ffpfs", "exfat", "ffpkg"], [c.args[2] for c in quelle.call_args_list])
        self.assertEqual(4, ziel.call_count)

    def test_ps5_direkt_oder_ueber_den_ordner(self) -> None:
        ps5 = pkg_quelle.lesen(str(ps5_paket(self.t / "Spiel.pkg")))
        app = self.app
        faelle = (
            # (Einbau, Bauform, Ziel) -> erwarteter Weg
            ((False, "exfat", "ffpkg"), "forge"),
            ((False, "exfat", "ffpfsc"), "forge"),
            ((False, "pfs", "ffpfsc"), "ordner"),
            ((True, "exfat", "exfat"), "ordner"),
            ((False, "exfat", "folder"), "ordner"),
        )
        for (einbau, bauform, ziel), weg in faelle:
            with self.subTest(einbau=einbau, bauform=bauform, ziel=ziel), \
                    mock.patch.object(app, "_integration_gewaehlt", return_value=einbau), \
                    mock.patch.object(app, "_einbau_liste", return_value=["PlayGo"] if einbau else []), \
                    mock.patch.object(app, "bauform", bauform, create=True), \
                    mock.patch.object(app, "_append_to_log"), \
                    mock.patch.object(app, "_forge_umwandeln", return_value=True) as forge, \
                    mock.patch.object(app, "_paket_ps5_ueber_ordner", return_value=True) as ordner:
                self.assertTrue(app._paket_ps5_umwandeln(ps5, str(self.t), ziel))
                self.assertEqual(weg == "forge", forge.called)
                self.assertEqual(weg == "ordner", ordner.called)

    def test_namen(self) -> None:
        ps5 = str(ps5_paket(self.t / "irgendwas.pkg", titel="Crazy Chicken"))
        self.assertEqual("Crazy Chicken [PPSA01234]", self.app._batch_zielname(ps5, "ffpfsc"))
        lang = self.t / ("Ein sehr langer Name eines Spielordners mit viel Text dahinter und davor" * 2)
        lang.mkdir()
        self.assertLessEqual(len(self.app._batch_zielname(str(lang), "pkg").encode("utf-8")), 63)
        with mock.patch.object(self.app, "_get_selected_target_type", return_value="ffpkg"):
            erwartet = self.app._get_expected_output_path("universal_convert", ps5, str(self.t))
        self.assertEqual(os.path.join(str(self.t), "Crazy Chicken [PPSA01234].ffpkg"), erwartet)

    def test_einbau_wirkt_beim_paket_ziel_und_bei_ps4_nicht(self) -> None:
        ps4 = str(ps4_paket(self.t / "ps4.pkg"))
        ps5 = str(ps5_paket(self.t / "ps5.pkg"))
        app = self.app
        alt = app._lauf_zielformat
        self.addCleanup(setattr, app, "_lauf_zielformat", alt)
        app._lauf_zielformat = "pkg"
        self.assertTrue(app._einbau_wirkungslos("universal_convert", str(self.t)))
        app._lauf_zielformat = "ffpfsc"
        self.assertTrue(app._einbau_wirkungslos("universal_convert", ps4))
        self.assertFalse(app._einbau_wirkungslos("universal_convert", ps5))
        self.assertFalse(app._einbau_wirkungslos("universal_convert", str(self.t)))

    def test_ergebnispruefung_eines_pakets(self) -> None:
        gut = self.t / "gut.pkg"
        gut.write_bytes(b"\x7fFIH" + bytes(1000))
        schlecht = self.t / "schlecht.pkg"
        schlecht.write_bytes(b"\x7fCNT" + bytes(1000))
        self.assertTrue(self.app._verify_output_artifact("universal_convert", str(gut))["ok"])
        erg = self.app._verify_output_artifact("universal_convert", str(schlecht))
        self.assertFalse(erg["ok"])
        self.assertEqual("pkg-kopf", erg["method"])

    def test_ps4_arbeitsordner_wird_nur_ohne_fremden_lauf_geraeumt(self) -> None:
        """Messlauf T70: PS4 FFPFSC liess logs/output/pkg in ps4dib_arbeit liegen - die Betriebspruefung zaehlt das als Rest."""
        basis = self.t / "ps4dib_arbeit"
        (basis / "logs").mkdir(parents=True)
        (basis / "logs" / "ps4ffpsc.log").write_text("x")
        (basis / "lauf_42").mkdir()
        self.app._ps4_arbeitsbasis_raeumen(str(basis))
        self.assertTrue(basis.is_dir(), "ein anderer Lauf steckt darin - bleibt")
        (basis / "lauf_42").rmdir()
        self.app._ps4_arbeitsbasis_raeumen(str(basis))
        self.assertFalse(basis.exists())
        self.app._ps4_arbeitsbasis_raeumen(str(basis))          # schon weg: kein Fehler

    def test_platz_fuer_ein_paket(self) -> None:
        ps5 = str(ps5_paket(self.t / "ps5.pkg"))
        groesse = os.path.getsize(ps5)
        with mock.patch.object(self.app, "_integration_gewaehlt", return_value=False), \
                mock.patch.object(self.app, "bauform", "exfat", create=True):
            temp, ziel, dump = self.app._platzbedarf_je_quelle(ps5, "ffpkg")
        self.assertEqual((0, 0), (temp, dump), "Dump Forge braucht keinen Zwischenordner")
        self.assertGreaterEqual(ziel, groesse * 2, "entpackt ist ein Paket rund doppelt so gross")


@unittest.skipUnless(TK_DA, "Keine Anzeige verfuegbar")
class SchleifenTests(_Tmp):
    """Die Schleife der Sammelkonvertierung mit Paketen - Umwandlung und Pruefung ersetzt (wie test_archiv_quelle_sammel)."""

    @classmethod
    def setUpClass(cls) -> None:
        import PS5ImageConverter_Pro_FINAL_revised as haupt
        cls.haupt = haupt
        cls.app = haupt.PS5ConverterGUI(_WURZEL)
        cls.app._current_language = "de"

    def setUp(self) -> None:
        super().setUp()
        (self.t / "ziel").mkdir()
        self.gesehen: list[tuple[str, str, list]] = []
        app = self.app
        app.is_running = True
        app.root = None
        patches = [
            mock.patch.object(app, "_get_selected_target_type", return_value="ffpfsc"),
            mock.patch.object(app, "_batch_spiel_zeigen"),
            mock.patch.object(app, "_batch_cover_vorladen"),
            mock.patch.object(app, "_append_to_log"),
            mock.patch.object(app, "_batch_ueberschreiben_klaeren", return_value=True),
            mock.patch.object(app, "_batch_arbeitskopien_raeumen"),
            mock.patch.object(app, "_batch_emulatoren_klaeren"),
            mock.patch.object(app, "_verify_output_artifact", return_value={"ok": True, "detail": "ok"}),
            mock.patch.object(app, "_execute_conversion_by_type", side_effect=self._umwandeln),
        ]
        for patcher in patches:
            patcher.start()
            self.addCleanup(patcher.stop)

    def _umwandeln(self, source_type, target_type, src, dst):
        self.gesehen.append((source_type, os.path.basename(src),
                             [os.path.basename(u) for u in self.app._paket_updates_zu(src)]))
        self.app.task_final_output_path = os.path.join(dst, os.path.basename(src) + ".ffpfsc")
        return True

    def _lauf(self, quellen):
        self.app._batch_sources = [str(q) for q in quellen]
        ok = self.app._run_flexible_conversion("batch_convert", str(quellen[0]), str(self.t / "ziel"))
        return ok, self.app.task_batch_results

    def test_basis_mit_updates_dlc_und_ps5_update(self) -> None:
        upd = ps4_paket(self.t / "u.pkg", kategorie="gp", app_ver="01.02")
        basis = ps4_paket(self.t / "b.pkg")
        dlc4 = ps4_paket(self.t / "dlc4.pkg", kategorie="ac")
        dlc5 = ps5_paket(self.t / "dlc5.pkg", spiel=False)
        lih = ps5_paket(self.t / "lih.pkg", magie=b"\x7fLIH")
        ps5 = ps5_paket(self.t / "ps5.pkg")
        ok, ergebnisse = self._lauf([upd, basis, dlc4, dlc5, lih, ps5])
        self.assertTrue(ok, "DLC und Updates ohne Spiel sind Ueberspringer, kein Fehlschlag")
        self.assertEqual([("pkg", "b.pkg", ["u.pkg"]), ("pkg", "ps5.pkg", [])], self.gesehen)
        uebersprungen = [os.path.basename(e["source"]) for e in ergebnisse if e.get("skipped")]
        self.assertEqual(["dlc4.pkg", "dlc5.pkg", "lih.pkg"], uebersprungen)
        self.assertEqual(2, sum(1 for e in ergebnisse if e["ok"]))
        # Die Schlusszeile nennt den richtigen Grund (Messlauf T70: sie sagte "bereits im Zielformat").
        protokoll = "".join(str(c.args[0]) for c in self.app._append_to_log.call_args_list)
        self.assertIn(self.app._t("pkgquelle.uebersprungen_summe", count=3), protokoll)
        self.assertNotIn(self.app._t("batch.skipped_summary", count=3), protokoll)

    def test_ein_einzellauf_nimmt_keine_alte_zuordnung_mit(self) -> None:
        upd = ps4_paket(self.t / "u.pkg", kategorie="gp", app_ver="01.02")
        basis = ps4_paket(self.t / "b.pkg")
        self._lauf([basis, upd])
        self.assertIsNotNone(self.app._pkg_buendel)
        with mock.patch.object(self.app, "_get_selected_target_type", return_value="ffpfsc"):
            self.app._run_flexible_conversion("universal_convert", str(basis), str(self.t / "ziel"))
        self.assertEqual([], self.gesehen[-1][2], "Aufgabe 6 nimmt genau das gewaehlte Paket")

    def test_nur_dlc_ist_nichts_zu_tun(self) -> None:
        dlc = ps4_paket(self.t / "dlc.pkg", kategorie="ac")
        ok, ergebnisse = self._lauf([dlc])
        self.assertFalse(ok)
        self.assertEqual([], self.gesehen)
        self.assertTrue(ergebnisse[0]["skipped"])
        protokoll = "".join(str(c.args[0]) for c in self.app._append_to_log.call_args_list)
        self.assertIn(self.app._t("pkgquelle.nichts_zu_tun"), protokoll)

    def test_die_zeile_naechstes_spiel_nennt_titel_und_groesse(self) -> None:
        """Messlauf T70: Beim PS4-Paket stand der Dateiname und "?" da - jetzt Titel, Kennung und Groesse aus dem Kopf."""
        paket = ps4_paket(self.t / "Tetris.Ultimate_CUSA00001_v1.00.pkg", titel="Tetris Ultimate")
        titel, _cover, meta = self.app._batch_spiel_angaben(str(paket))
        self.assertEqual(("Tetris Ultimate", "CUSA00001"), (titel, meta.get("title_id")))
        zeilen = []
        with mock.patch.object(self.app, "_append_to_log", side_effect=zeilen.append), \
                mock.patch.object(self.app, "_hauptfaden_planen"):
            self.haupt.PS5ConverterGUI._batch_spiel_zeigen(self.app, str(paket), 1, 1, "pkg", "ffpfsc")
        self.assertNotIn(" · ? · ", zeilen[0])
        self.assertIn("Tetris Ultimate", zeilen[0])


# ---------------------------------------------------------------------------------------------------------------------
# Echte Pakete - nur, wenn ``PS5CONV_ECHTE_PAKETE`` eine JSON-Datei ausserhalb des Repos nennt:
# {"ps5_spiel": {"pfad": "...", "title_id": "PPSA....."}, "ps4_spiel": {...}, "ps4_update": {...}, "ps5_dlc": {...},
#  "ps5_lih": {...}}. Die Pfade der eigenen Sammlung gehoeren nicht in das oeffentliche Repo.
# ---------------------------------------------------------------------------------------------------------------------
_ERWARTET = {
    "ps5_spiel": (pkg_quelle.PS5, pkg_quelle.ART_SPIEL, ""),
    "ps4_spiel": (pkg_quelle.PS4, pkg_quelle.ART_SPIEL, ""),
    "ps4_update": (pkg_quelle.PS4, pkg_quelle.ART_UPDATE, pkg_quelle.GRUND_UPDATE_OHNE_BASIS),
    "ps5_dlc": (pkg_quelle.PS5, pkg_quelle.ART_ZUSATZ, pkg_quelle.GRUND_PS5_ZUSATZ),
    "ps5_lih": (pkg_quelle.PS5, pkg_quelle.ART_UPDATE, pkg_quelle.GRUND_PS5_UPDATE),
}


def _echte_pakete() -> dict:
    datei = os.environ.get("PS5CONV_ECHTE_PAKETE", "")
    if not datei or not os.path.isfile(datei):
        return {}
    with open(datei, encoding="utf-8") as f:
        return json.load(f)


ECHT = _echte_pakete()


@unittest.skipUnless(ECHT and all(os.path.isfile(e.get("pfad", "")) for e in ECHT.values()),
                     "Echte Pakete nicht genannt (PS5CONV_ECHTE_PAKETE) oder nicht da")
class EchtePaketeTests(unittest.TestCase):
    """Gemessen am 28.11.2026: 34 echte Pakete in 2,6 s gelesen, jedes richtig eingeordnet."""

    def test_einordnung(self) -> None:
        for name, eintrag in ECHT.items():
            with self.subTest(name=name):
                self.assertIn(name, _ERWARTET, "unbekannte Art in der Liste der echten Pakete")
                p = pkg_quelle.lesen(eintrag["pfad"])
                self.assertEqual(_ERWARTET[name] + (eintrag.get("title_id", ""),),
                                 (p.plattform, p.art, p.grund, p.title_id))


if __name__ == "__main__":
    unittest.main()
