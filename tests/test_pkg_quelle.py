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
import threading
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
              magie=b"\x7fFIH", param_roh: bytes | None = None) -> Path:
    """Ein PS5-Paket: FIH-Kopf, bei 0x10000 ein CNT mit ``param.json`` (ein Spiel traegt ``applicationCategoryType``).

    ``param_roh`` ersetzt die ``param.json`` durch genau diese Bytes (kaputte Dateien).
    """
    param = {"titleId": title_id, "contentVersion": "01.000.000", "contentId": "UP0000-%s_00-0000000000000000" % title_id,
             "localizedParameters": {"defaultLanguage": "en-US", "en-US": {"titleName": titel}},
             "requiredSystemSoftwareVersion": "0x0700000000000000"}
    if spiel:
        param["applicationCategoryType"] = 0
        param["applicationDrmType"] = "standard"
    roh = json.dumps(param).encode("utf-8") if param_roh is None else param_roh
    cnt = _cnt([(0x2000, roh)], "UP0000-%s_00-0000000000000000" % title_id)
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
                with mock.patch("ps5_validator.utils.orbispkg.verfuegbar", return_value=True):
                    self.assertEqual(pkg_quelle.ZIELE_PS4, p.ziele)

    def test_ps4_ohne_orbispkgtool_kein_dump_ordner(self) -> None:
        """Gesamtpruefung 28.11.2026: OrbisPkgTool liegt nur fuer Windows bei - unter Linux/macOS bot Aufgabe 6 den Dump-Ordner
        trotzdem an, und der Lauf scheiterte erst am fehlenden Werkzeug."""
        p = pkg_quelle.lesen(str(ps4_paket(self.t / "gd.pkg", kategorie="gd")))
        with mock.patch("ps5_validator.utils.orbispkg.verfuegbar", return_value=False):
            self.assertNotIn("folder", p.ziele)
            self.assertEqual(("ffpfsc", "exfat"), p.ziele)
        # Runde 2: Die Ablehnung nennt den richtigen Grund (OrbisPkgTool nur unter Windows), nicht "PS4 FFPFSC baut kein ..."
        import PS5ImageConverter_Pro_FINAL_revised as haupt
        g = haupt.PS5ConverterGUI.__new__(haupt.PS5ConverterGUI)
        g._t = lambda k, **w: k
        g._pkg_quelle_lesen = lambda pfad: p
        with mock.patch("ps5_validator.utils.orbispkg.verfuegbar", return_value=False):
            self.assertEqual("pkgquelle.ps4_ordner_ohne_orbis", g._pkg_quelle_grund(p.pfad, "folder"))
            self.assertEqual("pkgquelle.ps4_ziel", g._pkg_quelle_grund(p.pfad, "ffpkg"))
        with mock.patch("ps5_validator.utils.orbispkg.verfuegbar", return_value=True):
            self.assertEqual("", g._pkg_quelle_grund(p.pfad, "folder"))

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
        # Der Pfad in der Schreibweise dieser Plattform: ``C:\\x\\datei.pkg`` ist unter Linux ein einziger Dateiname.
        self.assertEqual("datei [PPSA00001]", pkg_quelle.anzeigename("", "PPSA00001", os.path.join("ordner", "datei.pkg")))

    def test_einzelne_surrogate_im_namen(self) -> None:
        """Gesamtpruefung 28.11.2026: ``"\\udc80"`` aus einer kaputten param.json warf UnicodeEncodeError."""
        self.assertEqual("Spiel [PPSA01234]", pkg_quelle.anzeigename("Spiel \udc80", "PPSA01234"))
        for stamm in ("Spiel \udc80 [PPSA01234]", "Spiel \udc80" * 30 + " [PPSA01234]"):
            with self.subTest(laenge=len(stamm)):
                name = pkg_quelle.stamm_kuerzen(stamm, "ffpfsc")
                self.assertLessEqual(len(name.encode("utf-8")), 58)
                self.assertTrue(name.endswith("[PPSA01234]"))

    def test_eine_verschachtelte_param_json_wirft_nicht(self) -> None:
        """Gesamtpruefung 28.11.2026: Tausende geschachtelte Klammern gaben RecursionError bis in die Infobox."""
        pfad = str(ps5_paket(self.t / "tief.pkg", param_roh=b"[" * 200000 + b"]" * 200000))
        p = pkg_quelle.lesen(pfad)
        self.assertEqual((pkg_quelle.PS5, pkg_quelle.ART_SPIEL), (p.plattform, p.art))
        angaben, _bild = pkg_quelle.vorschau(pfad)
        self.assertEqual("", angaben["title"])

    def test_eine_kennung_mit_pfadzeichen_kommt_nicht_in_den_namen(self) -> None:
        """Gesamtpruefung 28.11.2026: ``"titleId": "PPSA0123/4:x"`` ergab einen Unterordner im Ziel."""
        p = pkg_quelle.lesen(str(ps5_paket(self.t / "k.pkg", title_id="PPSA0123/4:x", titel="Spiel")))
        self.assertEqual("", p.title_id)
        self.assertEqual("Spiel", p.anzeigename)
        self.assertEqual("Spiel [PPSA0123 4 x]", pkg_quelle.anzeigename("Spiel", "PPSA0123/4:x"))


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

    def test_ein_verkaufspaket_ist_nur_die_letzte_wahl(self) -> None:
        """Gesamtpruefung 28.11.2026: die neuere Retail-Basis verdraengte die baubare Fake-Basis samt Update."""
        retail = ps4_paket(self.t / "retail.pkg", app_ver="01.02")
        fake = ps4_paket(self.t / "fake.pkg", app_ver="01.00")
        upd = ps4_paket(self.t / "upd.pkg", kategorie="gp", app_ver="01.10")

        def _lesen(pfad):
            paket = pkg_quelle.lesen(pfad)
            paket.vermutlich_retail = os.path.basename(pfad) == "retail.pkg"
            return paket

        b = pkg_quelle.buendeln([str(retail), str(fake), str(upd)], lesen_fn=_lesen)
        schl = os.path.normcase(os.path.abspath(str(fake)))
        self.assertEqual([str(fake)], b.quellen)
        self.assertEqual([str(upd)], b.updates[schl])
        self.assertEqual([str(retail)], b.weitere_basen[schl])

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

    def test_titelname_ohne_kennung(self) -> None:
        self.assertEqual("Crazy Chicken", pkg_quelle.titelname("Crazy  Chicken", "x.pkg"))
        self.assertEqual("datei", pkg_quelle.titelname("", "C:/a/datei.pkg"))
        self.assertEqual("Paket", pkg_quelle.titelname("", ""))
        self.assertEqual("Crazy Chicken [PPSA01234]", pkg_quelle.anzeigename("Crazy Chicken", "PPSA01234"),
                         "der Ordner von Extrahieren heisst weiter mit Kennung")

    def test_einstellung_nennt_den_paketnamen(self) -> None:
        for sprache in SUPPORTED_LANGUAGES:
            with self.subTest(sprache=sprache):
                self.assertIn(".pkg", STRINGS["settings_dialog.ausgabe_hint"][sprache])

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
        # Den Dump-Ordner eines PS4-Pakets entpackt OrbisPkgTool, und das gibt es nur fuer Windows (x64): Beide Faelle gelten
        # auf jeder Plattform (bis zum 28.12.2026 pruefte der Test nur den des Rechners und scheiterte unter Linux).
        with mock.patch("ps5_validator.utils.orbispkg.verfuegbar", return_value=True):
            self.assertEqual(("folder", "ffpfsc", "exfat"), self.app._get_target_options("universal_convert", ps4))
        with mock.patch("ps5_validator.utils.orbispkg.verfuegbar", return_value=False):
            self.assertEqual(("ffpfsc", "exfat"), self.app._get_target_options("universal_convert", ps4))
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
        self.assertEqual("Crazy Chicken", self.app._batch_zielname(ps5, "ffpfsc"))
        lang = self.t / ("Ein sehr langer Name eines Spielordners mit viel Text dahinter und davor" * 2)
        lang.mkdir()
        self.assertLessEqual(len(self.app._batch_zielname(str(lang), "pkg").encode("utf-8")), 63)
        with mock.patch.object(self.app, "_get_selected_target_type", return_value="ffpkg"):
            erwartet = self.app._get_expected_output_path("universal_convert", ps5, str(self.t))
        self.assertEqual(os.path.join(str(self.t), "Crazy Chicken.ffpkg"), erwartet)

    def test_name_folgt_der_vorlage_ohne_kennung(self) -> None:
        """Forum 13.12.2026: Mit der Vorlage ``{name}`` hing die Title-ID trotzdem immer am Paketnamen.

        Gegenprobe: Mit ``{title} [{title_id}]`` steht sie darin - genau einmal.
        """
        ps5 = str(ps5_paket(self.t / "irgendwas.pkg", titel="Crazy Chicken"))
        ps4 = str(ps4_paket(self.t / "ps4.pkg", titel="Mini Spiel", title_id="CUSA00001"))
        for vorlage, erwartet5, erwartet4 in (("{name}", "Crazy Chicken", "Mini Spiel"),
                                              ("{title} [{title_id}]", "Crazy Chicken [PPSA01234]", "Mini Spiel [CUSA00001]")):
            with self.subTest(vorlage=vorlage), mock.patch.object(self.app, "_ausgabe_vorlage", return_value=vorlage):
                self.assertEqual(erwartet5, self.app._paket_quelle_stamm(ps5, "exfat"))
                self.assertEqual(erwartet4, self.app._paket_quelle_stamm(ps4, "ffpfsc"))

    def test_namensgleiche_pakete_behalten_die_kennung(self) -> None:
        """Zwei Spiele gleichen Titels (EU/US) in einer Sammelkonvertierung: ohne Kennung uebersprang der Lauf das zweite."""
        app = self.app
        self.addCleanup(setattr, app, "_pkg_namen_mit_kennung", frozenset())
        eu = str(ps5_paket(self.t / "eu.pkg", titel="Crazy Chicken", title_id="PPSA01234"))
        us = str(ps5_paket(self.t / "us.pkg", titel="Crazy Chicken", title_id="PPSA05678"))
        anders = str(ps5_paket(self.t / "anders.pkg", titel="Anderes Spiel", title_id="PPSA09999"))
        ordner = self.t / "anderes spiel"                       # gleicher Name wie ``anders`` bis auf die Schreibung
        ordner.mkdir()
        app._pkg_namen_mit_kennung = app._pkg_namensgleiche([eu, us, anders, str(ordner)], "exfat")
        self.assertEqual("Crazy Chicken [PPSA01234]", app._batch_zielname(eu, "exfat"))
        self.assertEqual("Crazy Chicken [PPSA05678]", app._batch_zielname(us, "exfat"))
        self.assertEqual("Anderes Spiel [PPSA09999]", app._batch_zielname(anders, "exfat"), "exFAT und Windows falten die Schreibung")
        self.assertEqual("anderes spiel", app._batch_zielname(str(ordner), "exfat"), "ein Ordner behaelt seinen Namen")
        # Gegenprobe: ohne Namensgleichheit keine Kennung, und ein neuer Lauf rechnet von vorn
        app._pkg_namen_mit_kennung = app._pkg_namensgleiche([eu, str(ordner)], "exfat")
        self.assertEqual(frozenset(), app._pkg_namen_mit_kennung)
        self.assertEqual("Crazy Chicken", app._batch_zielname(eu, "exfat"))
        self.assertEqual(frozenset(), app._pkg_namensgleiche([eu], "exfat"), "eine Quelle allein kollidiert nie")
        app._pkg_namen_mit_kennung = app._pkg_namensgleiche([eu, us], "exfat")
        with mock.patch.object(app, "_ausgabe_vorlage", return_value="{title} [{title_id}]"):
            self.assertEqual("Crazy Chicken [PPSA05678]", app._paket_quelle_stamm(us, "exfat"),
                             "steht die Kennung schon im Namen, kommt sie nicht ein zweites Mal dazu")

    def test_nicht_gebaute_pakete_nehmen_keinen_namen(self) -> None:
        """Vor-Release-Pruefung 14.12.2026: Ein Retail- oder DLC-Paket gleichen Titels wird nicht gebaut - das FPKG hiess trotzdem
        "Titel [PPSA…]". Gegenprobe: zwei FPKG gleichen Titels behalten die Kennung weiter."""
        app = self.app
        self.addCleanup(setattr, app, "_pkg_namen_mit_kennung", frozenset())
        fake = str(ps5_paket(self.t / "a" / "fake.pkg", titel="Crazy Chicken", title_id="PPSA01234"))
        retail = str(ps5_paket(self.t / "b" / "retail.pkg", titel="Crazy Chicken", title_id="PPSA01234", signiert=0x80))
        dlc = str(ps5_paket(self.t / "c" / "dlc.pkg", titel="Crazy Chicken", title_id="PPSA01234", spiel=False))
        zweites = str(ps5_paket(self.t / "d" / "us.pkg", titel="Crazy Chicken", title_id="PPSA05678"))
        with mock.patch.object(app, "_ausgabe_vorlage", return_value="{name}"):
            for andere in (retail, dlc):
                with self.subTest(andere=os.path.basename(andere)):
                    app._pkg_namen_mit_kennung = app._pkg_namensgleiche([fake, andere], "exfat")
                    self.assertEqual("Crazy Chicken", app._batch_zielname(fake, "exfat"))
            app._pkg_namen_mit_kennung = app._pkg_namensgleiche([fake, retail, zweites], "exfat")
            self.assertEqual("Crazy Chicken [PPSA01234]", app._batch_zielname(fake, "exfat"))
            self.assertEqual("Crazy Chicken [PPSA05678]", app._batch_zielname(zweites, "exfat"))

    def test_exfat_mit_einbau_heisst_wie_gefragt(self) -> None:
        """Vor-Release-Pruefung 14.12.2026: PS5-Paket -> .exfat mit Einbau geht ueber einen Ordner "Titel [PPSA…]" im Arbeitsordner.

        ``_mode_folder_to_exfat`` nahm dort ``_ausgabe_stamm`` (Name des Ordners): Gebaut wurde "Crazy Chicken [PPSA01234].exfat",
        die Ueberschreibfrage pruefte "Crazy Chicken.exfat" - lag die gebaute Datei schon da, ersetzte der Bau sie ungefragt. Die Wege
        zu .ffpfsc/.ffpfs und .ffpkg nahmen schon ``_ergebnis_stamm``. Gegenprobe: ohne Lauf-Quelle bleibt der Ordnername.
        """
        app = self.app
        pkg = str(ps5_paket(self.t / "eu.pkg", titel="Crazy Chicken", title_id="PPSA01234"))
        ziel = self.t / "ziel"
        ziel.mkdir()
        arbeit = app._mkdtemp(prefix="ps5conv_pkg_", dir_path=str(self.t))
        ordner = os.path.join(arbeit, pkg_quelle.stamm_kuerzen(pkg_quelle.lesen(pkg).anzeigename, "exfat"))
        os.makedirs(os.path.join(ordner, "sce_sys"))
        Path(ordner, "sce_sys", "param.json").write_text('{"titleId": "PPSA01234"}', encoding="utf-8")
        self.assertTrue(app._is_managed_temp_path(ordner))
        self.addCleanup(setattr, app, "_lauf_quelle", app._lauf_quelle)

        def _bauen(lauf_quelle: str) -> tuple:
            app._lauf_quelle = lauf_quelle
            gebaut: list = []
            with mock.patch.object(app, "_ausgabe_vorlage", return_value="{name}"), \
                    mock.patch.object(app, "_strom_fuer_ordner_gewaehlt", return_value=False), \
                    mock.patch.object(app, "_integration_anwenden", side_effect=lambda s, **k: s), \
                    mock.patch.object(app, "_quellgroesse_mit_meldung", return_value=1), \
                    mock.patch.object(app, "_create_exfat_from_folder",
                                      side_effect=lambda s, out, **k: gebaut.append(out) and False), \
                    mock.patch.object(app, "_get_selected_target_type", return_value="exfat"):
                erwartet = app._get_expected_output_path("universal_convert", pkg, str(ziel))
                app._mode_folder_to_exfat(ordner, str(ziel))
            return os.path.basename(erwartet or ""), [os.path.basename(g) for g in gebaut]

        erwartet, gebaut = _bauen(pkg)
        self.assertEqual("Crazy Chicken.exfat", erwartet)
        self.assertEqual(["Crazy Chicken.exfat"], gebaut, "gebaut wird, was die Ueberschreibfrage geprueft hat")
        _erwartet, gebaut = _bauen("")
        self.assertEqual([os.path.basename(ordner) + ".exfat"], gebaut, "ohne Lauf-Quelle zaehlt der Ordner")

    def test_der_lauf_setzt_die_namensgleichen_zurueck(self) -> None:
        """Ein Einzellauf nach einer Sammelkonvertierung darf deren Kennungen nicht erben (Ueberschreibfrage und Bau).

        Seit der Vor-Release-Pruefung 14.12.2026 am Verhalten gemessen (vorher nur im Quelltext gesucht): Wenn die
        Ueberschreibfrage rechnet, ist die Menge schon leer. Die Sammelkonvertierung bleibt eine Quelltextpruefung - ihr Lauf
        braucht Quellen, Ziel und Fenster.
        """
        app = self.app
        # Der angehaltene Lauf setzt vorher Dutzende Attribute (Laufzustand, Ziel, Zaehler) am Fenster der ganzen Klasse - danach
        # gilt wieder der Stand von vorher, auch fuer die naechsten Tests (Pruefung 15.12.2026: bisher blieb er stehen).
        vorher = dict(vars(app))

        def _zurueck() -> None:
            for name in set(vars(app)) - set(vorher):
                delattr(app, name)
            for name, wert in vorher.items():
                if vars(app).get(name, _zurueck) is not wert:
                    setattr(app, name, wert)

        self.addCleanup(_zurueck)
        pkg = str(ps5_paket(self.t / "eu.pkg", titel="Crazy Chicken"))
        app._pkg_namen_mit_kennung = frozenset({os.path.normcase(os.path.abspath(pkg))})
        gesehen: list = []

        class _Halt(Exception):
            pass

        def _erwartet(*_a, **_k):
            gesehen.append(app._pkg_namen_mit_kennung)
            raise _Halt

        with mock.patch.object(app, "_checkpoint_reste_raeumen"), \
                mock.patch.object(app, "_save_paths"), \
                mock.patch.object(app, "_save_runtime_checkpoint"), \
                mock.patch.object(app, "_archiv_schatten_vorbereiten", return_value=True), \
                mock.patch.object(app, "_get_expected_output_path", side_effect=_erwartet), \
                self.assertRaises(_Halt):
            app._run_engine_thread("universal_convert", pkg, str(self.t))
        self.assertEqual([frozenset()], gesehen)
        quelle = (PROJEKT / "PS5ImageConverter_Pro_FINAL_revised.py").read_text(encoding="utf-8")
        sammel = quelle.index("sources = self._pkg_buendeln_und_melden(sources)")
        self.assertIn("self._pkg_namen_mit_kennung = self._pkg_namensgleiche(sources, target_type)", quelle[sammel:sammel + 400])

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

    def test_platz_nur_fuer_was_gebaut_wird(self) -> None:
        """Gesamtpruefung 28.11.2026: DLC, PS5-Updates und Verkaufspakete zaehlten als ganze Spiele (unnoetige Platzfrage)."""
        for name, pfad in (("dlc5", ps5_paket(self.t / "dlc5.pkg", spiel=False)),
                           ("lih", ps5_paket(self.t / "lih.pkg", magie=b"\x7fLIH")),
                           ("retail", ps5_paket(self.t / "retail.pkg", signiert=0x80)),
                           ("dlc4", ps4_paket(self.t / "dlc4.pkg", kategorie="ac"))):
            with self.subTest(name=name):
                self.assertEqual((0, 0, 0), self.app._platzbedarf_je_quelle(str(pfad), "ffpfsc"))
        upd = str(ps4_paket(self.t / "upd.pkg", kategorie="gp"))
        self.assertGreater(self.app._platzbedarf_je_quelle(upd, "ffpfsc")[1], 0, "ein PS4-Update geht in sein Spiel ein")

    @unittest.skipUnless(sys.platform == "win32", "Pfadgrenze von PS4 FFPFSC gilt unter Windows")
    def test_ps4_entpackt_auf_dem_ziel_wenn_der_arbeitspfad_zu_lang_ist(self) -> None:
        ps4 = str(ps4_paket(self.t / "ps4.pkg"))
        kurz, _z, _d = self.app._platzbedarf_je_quelle(ps4, "ffpfsc")
        with mock.patch.object(self.app, "_get_runtime_temp_dir", return_value="C:\\" + "x" * 60):
            temp, ziel, _dump = self.app._platzbedarf_je_quelle(ps4, "ffpfsc")
        self.assertEqual(0, temp, "der entpackte Stand liegt dann im kurzen Ordner auf dem Ziellaufwerk")
        self.assertGreater(ziel, kurz)

    def test_das_packverfahren_steht_im_erwarteten_namen_wie_im_gebauten(self) -> None:
        """Mit Asset-Pack laeuft ein PS5-Paket ueber den Dump-Ordner, der {pack} einsetzt - der erwartete Name muss es auch."""
        ps5 = str(ps5_paket(self.t / "Spiel.pkg", titel="Crazy Chicken"))
        with mock.patch.object(self.app, "_ausgabe_vorlage", return_value="{name} {pack}"), \
                mock.patch.object(self.app, "_assetpack_gewaehlt", return_value=True), \
                mock.patch.object(self.app, "_ampr_pack_verfahren", return_value="LZ4"):
            self.assertIn("LZ4", self.app._paket_quelle_stamm(ps5, "ffpfsc"))

    def test_der_umweg_ueber_den_ordner_nimmt_die_vorlage_nur_einmal(self) -> None:
        """Gesamtpruefung 28.11.2026: Mit {version} in der Vorlage entstand "… v1.0 v1.0.ffpfsc"."""
        paket = pkg_quelle.lesen(str(ps5_paket(self.t / "Spiel.pkg", titel="Crazy Chicken")))
        gesehen: list[str] = []
        with mock.patch.object(self.haupt.ps5_pkg_werkzeug, "werkzeug_suchen", return_value="werkzeug"), \
                mock.patch.object(self.haupt.ps5_pkg_werkzeug, "dotnet_ordner", return_value="dotnet"), \
                mock.patch.object(self.app, "_dump_ordner_basis", return_value=str(self.t)), \
                mock.patch.object(self.app, "_paket_entpacken", side_effect=lambda _w, _p, ordner: gesehen.append(ordner) and False):
            self.assertFalse(self.app._paket_ps5_ueber_ordner(paket, str(self.t), "Crazy Chicken [PPSA01234] v1.0", "ffpfsc"))
        self.assertEqual("Crazy Chicken [PPSA01234]", os.path.basename(gesehen[0]))

    def test_ein_fertiger_ordner_ersetzt_den_alten_erst_vollstaendig(self) -> None:
        """Gesamtpruefung 28.11.2026: Der alte Ordner wurde zuerst geloescht, die Kopie lief stumm und ohne Abbruch."""
        app = self.app
        ziel = self.t / "ziel"
        alt = ziel / "Spiel [PPSA01234]"
        alt.mkdir(parents=True)
        (alt / "alt.txt").write_text("alt")

        def _neu() -> Path:
            quelle = self.t / "arbeit" / "Spiel"
            quelle.mkdir(parents=True, exist_ok=True)
            for name in ("a.txt", "b.txt"):
                (quelle / name).write_text(name)
            return quelle

        vorher = app.is_running
        self.addCleanup(setattr, app, "is_running", vorher)
        with mock.patch.object(app, "_gleicher_datentraeger", return_value=False), \
                mock.patch.object(app, "_verschiebemelder", return_value=None), \
                mock.patch.object(app, "_append_to_log"):
            app.is_running = False                       # Abbrechen waehrend der Kopie auf ein anderes Laufwerk
            self.assertFalse(app._paket_ordner_ablegen(str(_neu()), str(ziel), alt.name))
            self.assertEqual(["alt.txt"], os.listdir(alt), "der vorhandene Ordner bleibt unberuehrt")
            self.assertEqual([alt.name], os.listdir(ziel), "keine halbe Kopie neben dem Ziel")
            app.is_running = True
            self.assertTrue(app._paket_ordner_ablegen(str(_neu()), str(ziel), alt.name))
        self.assertEqual(["a.txt", "b.txt"], sorted(os.listdir(alt)))

    def test_scheitert_das_umbenennen_wird_kopiert(self) -> None:
        """Runde 2: Gleicher Laufwerksbuchstabe, aber ein Bereitstellungspunkt dazwischen - os.rename scheitert (WinError 17)."""
        app = self.app
        quelle = self.t / "arbeit" / "Spiel"
        (quelle / "sce_sys").mkdir(parents=True)
        (quelle / "sce_sys" / "param.json").write_text("{}")
        (quelle / "eboot.bin").write_text("x")
        echt = os.rename

        def _rename(von, nach):
            if os.path.normcase(str(von)) == os.path.normcase(str(quelle)):
                raise OSError(17, "Das System kann die Datei nicht auf ein anderes Laufwerk verschieben")
            return echt(von, nach)

        vorher = app.is_running
        self.addCleanup(setattr, app, "is_running", vorher)
        app.is_running = True
        with mock.patch.object(app, "_gleicher_datentraeger", return_value=True), \
                mock.patch.object(app, "_verschiebemelder", return_value=None) as melder, \
                mock.patch.object(self.haupt.os, "rename", side_effect=_rename), \
                mock.patch.object(app, "_append_to_log"):
            self.assertTrue(app._paket_ordner_ablegen(str(quelle), str(self.t / "ziel"), "Spiel [PPSA01234]"))
        self.assertTrue(melder.call_args.kwargs.get("immer"), "trotz gleichem Laufwerksbuchstaben ist es eine Kopie: Anzeige")
        ergebnis = self.t / "ziel" / "Spiel [PPSA01234]"
        self.assertTrue((ergebnis / "eboot.bin").is_file())
        self.assertTrue((ergebnis / "sce_sys" / "param.json").is_file())

    def test_scheitert_das_letzte_umbenennen_bleibt_alles_erhalten(self) -> None:
        """Runde 3: Ein Virenscanner haelt eine frische Datei offen - vorher ging dabei das fertige Ergebnis verloren."""
        app = self.app
        ziel = self.t / "ziel"
        alt = ziel / "Spiel [PPSA01234]"
        alt.mkdir(parents=True)
        (alt / "alt.txt").write_text("alt")
        quelle = self.t / "arbeit" / "Spiel"
        quelle.mkdir(parents=True)
        (quelle / "eboot.bin").write_text("neu")
        echt = os.rename
        zeilen: list[str] = []

        def _rename(von, nach):
            if os.path.basename(str(von)).startswith("~ps5neu_"):
                raise PermissionError(32, "Die Datei wird von einem anderen Prozess verwendet")
            return echt(von, nach)

        vorher = app.is_running
        self.addCleanup(setattr, app, "is_running", vorher)
        app.is_running = True
        with mock.patch.object(app, "_gleicher_datentraeger", return_value=True), \
                mock.patch.object(self.haupt.os, "rename", side_effect=_rename), \
                mock.patch.object(self.haupt.time, "sleep"), \
                mock.patch.object(app, "_append_to_log", side_effect=zeilen.append):
            self.assertFalse(app._paket_ordner_ablegen(str(quelle), str(ziel), alt.name))
        self.assertEqual(["alt.txt"], os.listdir(alt), "der alte Ordner ist zurueck")
        liegen = [n for n in os.listdir(ziel) if n.startswith("~ps5neu_")]
        self.assertEqual(1, len(liegen), "das fertige Ergebnis bleibt liegen - nicht unter ps5conv_, das raeumt das Programm")
        self.assertTrue((ziel / liegen[0] / "eboot.bin").is_file())
        self.assertIn(liegen[0], "".join(zeilen), "das Protokoll nennt den Ort")

    def test_ein_rest_der_nicht_weggeht_wird_genannt(self) -> None:
        app = self.app
        quelle = self.t / "arbeit" / "Spiel"
        quelle.mkdir(parents=True)
        (quelle / "a.bin").write_text("x")
        zeilen: list[str] = []
        vorher = app.is_running
        self.addCleanup(setattr, app, "is_running", vorher)
        app.is_running = False
        with mock.patch.object(app, "_gleicher_datentraeger", return_value=False), \
                mock.patch.object(app, "_verschiebemelder", return_value=None), \
                mock.patch.object(self.haupt, "_rmtree_force", return_value=False), \
                mock.patch.object(app, "_append_to_log", side_effect=zeilen.append):
            self.assertFalse(app._paket_ordner_ablegen(str(quelle), str(self.t / "ziel"), "Spiel"))
        self.assertIn("~ps5neu_", "".join(zeilen))

    def test_scheitert_auch_das_zurueckbenennen_heisst_der_alte_anders(self) -> None:
        """Runde 4: Beide Ordner bekamen dieselbe Meldung - man sah nicht, welcher das neue Ergebnis ist."""
        app = self.app
        ziel = self.t / "ziel"
        alt = ziel / "Spiel"
        alt.mkdir(parents=True)
        neu = ziel / "~ps5neu_test"
        neu.mkdir()
        echt = os.rename
        zeilen: list[str] = []

        def _rename(von, nach):
            if os.path.basename(str(von)).startswith(("~ps5neu_", "~ps5alt_")):
                raise PermissionError(32, "gesperrt")
            return echt(von, nach)

        with mock.patch.object(self.haupt.os, "rename", side_effect=_rename), mock.patch.object(self.haupt.time, "sleep"), \
                mock.patch.object(app, "_append_to_log", side_effect=zeilen.append):
            with self.assertRaises(OSError):
                app._ordner_ersetzen(str(neu), str(alt))
        beiseite = [n for n in os.listdir(ziel) if n.startswith("~ps5alt_")]
        self.assertEqual(1, len(beiseite))
        self.assertIn(app._t("pkgquelle.alter_ordner_liegt_unter", name="Spiel", ordner=str(ziel / beiseite[0]),
                             grund="[Errno 32] gesperrt"), "".join(zeilen))

    @unittest.skipUnless(sys.platform == "win32", "Junctions gibt es nur unter Windows")
    def test_eine_junction_als_altes_ziel_geht_weg_und_ihr_inhalt_bleibt(self) -> None:
        """Runde 5: ``_rmtree_force`` liess eine Junction stehen - und ihr Ziel (das ausgelagerte Spiel) darf nie mit weg."""
        import subprocess as sp

        ziel = self.t / "ziel"
        ziel.mkdir()
        ausgelagert = self.t / "anderswo"
        ausgelagert.mkdir()
        (ausgelagert / "spiel.bin").write_text("bleibt")
        alt = ziel / "Spiel"
        sp.run(["cmd", "/c", "mklink", "/J", str(alt), str(ausgelagert)], capture_output=True, check=True)
        neu = ziel / "~ps5neu_test"
        neu.mkdir()
        (neu / "eboot.bin").write_text("neu")
        with mock.patch.object(self.app, "_append_to_log") as protokoll:
            self.app._ordner_ersetzen(str(neu), str(alt))
        self.assertTrue((alt / "eboot.bin").is_file(), "das neue Ergebnis steht unter dem Namen")
        self.assertEqual([], [n for n in os.listdir(ziel) if n.startswith("~ps5alt_")], "die Junction ist weg")
        self.assertEqual(["spiel.bin"], os.listdir(ausgelagert), "ihr Ziel ist unberuehrt")
        protokoll.assert_not_called()

    def test_die_anzeige_kennt_die_groesse_und_raeumt_danach_auf(self) -> None:
        """Runde 4: Ohne Messung stand "1 B" im Groessenfeld, und die Kopierzahlen blieben nach dem Kopieren stehen."""
        app = self.app
        quelle = self.t / "arbeit" / "Spiel"
        (quelle / "sce_sys").mkdir(parents=True)
        (quelle / "sce_sys" / "param.json").write_text("x" * 100)
        (quelle / "eboot.bin").write_text("y" * 50)
        gesehen: list[tuple] = []
        echt = app._verschiebemelder

        def _mitschreiben(*args, **kwargs):
            gesehen.append(app._dump_inhalt_gemessen)
            return echt(*args, **kwargs)                 # der echte Melder setzt die Kopierzaehler

        vorher = app.is_running
        self.addCleanup(setattr, app, "is_running", vorher)
        app.is_running = True
        with mock.patch.object(app, "_gleicher_datentraeger", return_value=False), \
                mock.patch.object(app, "_verschiebemelder", side_effect=_mitschreiben), \
                mock.patch.object(app, "_set_status"), \
                mock.patch.object(app, "_append_to_log"):
            self.assertTrue(app._paket_ordner_ablegen(str(quelle), str(self.t / "ziel"), "Spiel"))
        self.assertEqual((2, 150), gesehen[0][1:], "Dateien und Bytes fuer die Anzeige")
        self.assertEqual((0, 0), (app._copy_total_bytes, app._copy_done_bytes), "die Kopierzahlen sind wieder weg")

    def test_abbrechen_greift_auch_in_einem_unterordner(self) -> None:
        """Runde 2: _move_tree_into steigt nur in vorhandene Zielordner ab - ohne angelegte Ordner ging ein ganzer Unterordner
        am Stueck ueber das Laufwerk, ohne Abbruch."""
        app = self.app
        quelle = self.t / "arbeit" / "Spiel"
        (quelle / "gross").mkdir(parents=True)
        for n in range(4):
            (quelle / "gross" / ("teil%d.bin" % n)).write_text("x" * 10)
        gemeldet: list[int] = []

        def _melder(groesse: int) -> None:
            gemeldet.append(groesse)
            app.is_running = False                         # nach der ersten Datei abbrechen

        vorher = app.is_running
        self.addCleanup(setattr, app, "is_running", vorher)
        app.is_running = True
        with mock.patch.object(app, "_gleicher_datentraeger", return_value=False), \
                mock.patch.object(app, "_verschiebemelder", return_value=_melder), \
                mock.patch.object(app, "_append_to_log"):
            self.assertFalse(app._paket_ordner_ablegen(str(quelle), str(self.t / "ziel"), "Spiel"))
        self.assertEqual(1, len(gemeldet), "eine Datei, dann Schluss")
        self.assertEqual(3, len(os.listdir(quelle / "gross")), "der Rest des Unterordners wurde nicht mehr kopiert")
        self.assertEqual([], os.listdir(self.t / "ziel"), "die halbe Kopie ist weg")

    def test_ein_ps4_paket_bekommt_kein_packverfahren_im_namen(self) -> None:
        ps4 = str(ps4_paket(self.t / "ps4.pkg", titel="Tetris"))
        with mock.patch.object(self.app, "_ausgabe_vorlage", return_value="{name} {pack}"), \
                mock.patch.object(self.app, "_assetpack_gewaehlt", return_value=True), \
                mock.patch.object(self.app, "_ampr_pack_verfahren", return_value="LZ4"):
            self.assertNotIn("LZ4", self.app._paket_quelle_stamm(ps4, "ffpfsc"))

    def test_abbrechen_beendet_das_laufende_ps4_werkzeug(self) -> None:
        """Gesamtpruefung 28.11.2026: PS4 FFPFSC prueft das Abbruchzeichen nur vor dem Start - der Bau lief weiter."""
        app = self.app
        paket = pkg_quelle.lesen(str(ps4_paket(self.t / "ps4.pkg")))
        (self.t / "ziel").mkdir()
        beendet = threading.Event()

        def _abbild(a, *_args, **_kwargs):
            a.prozess_ablage["prozess"] = "prozess-attrappe"
            app.is_running = False
            if not beendet.wait(10):
                raise AssertionError("das Werkzeug wurde nicht beendet")
            raise self.haupt.ps4pkg_aufgaben.AufgabeAbgebrochen()

        vorher = app.is_running
        self.addCleanup(setattr, app, "is_running", vorher)
        app.is_running = True
        with mock.patch.object(self.haupt, "_ps4ffpsc_wurzel", return_value="ps4ffpsc"), \
                mock.patch.object(self.haupt.ps4_abbild, "arbeit_abbild", side_effect=_abbild), \
                mock.patch.object(self.haupt.prozess_beenden, "baum_beenden",
                                  side_effect=lambda *_a, **_k: beendet.set()) as baum, \
                mock.patch.object(app, "_append_to_log"):
            self.assertFalse(app._paket_ps4_umwandeln(paket, str(self.t / "ziel"), "ffpfsc"))
        baum.assert_called_once_with("prozess-attrappe")
        self.assertEqual([], os.listdir(self.t / "ziel"), "der Arbeitsordner ist wieder weg")

    def test_ein_verlorenes_update_baut_nicht_still_ohne(self) -> None:
        """Gesamtpruefung 28.11.2026: Ein beim Buendeln zugeordnetes, jetzt unlesbares Update fiel still heraus."""
        paket = pkg_quelle.lesen(str(ps4_paket(self.t / "ps4.pkg")))
        zeilen: list[str] = []
        with mock.patch.object(self.app, "_paket_updates_zu", return_value=[str(self.t / "weg.pkg")]), \
                mock.patch.object(self.app, "_append_to_log", side_effect=zeilen.append), \
                mock.patch.object(self.haupt, "_ps4ffpsc_wurzel", return_value="ps4ffpsc"):
            self.assertFalse(self.app._paket_ps4_umwandeln(paket, str(self.t), "ffpfsc"))
        self.assertIn("weg.pkg", "".join(zeilen))

    def test_fehler_der_paketwege_nennen_nicht_das_loeschen(self) -> None:
        """``log.auto.0078`` sagt "Ausgabe konnte nicht geloescht werden" - die Paketwege meldeten damit jeden Dateifehler."""
        import inspect

        for methode in ("_forge_umwandeln", "_paket_ps4_umwandeln", "_paket_ordner_ablegen"):
            with self.subTest(methode=methode):
                self.assertNotIn("log.auto.0078", inspect.getsource(getattr(self.haupt.PS5ConverterGUI, methode)))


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

    def test_ein_update_im_zielordner_wird_nicht_mitgeloescht(self) -> None:
        """Gesamtpruefung 28.11.2026: Lag ein gebuendeltes Update im Ordner, der Ziel wird, ging es beim Leeren mit."""
        basis = ps4_paket(self.t / "b.pkg")
        zielordner = self.t / "ziel" / self.app._batch_zielname(str(basis), "folder")
        upd = ps4_paket(zielordner / "u.pkg", kategorie="gp", app_ver="01.02")
        # Mit OrbisPkgTool: Ohne es wird das Ziel "Dump-Ordner" schon vorher abgelehnt (Linux, macOS) - mit einem anderen Grund.
        with mock.patch.object(self.app, "_get_selected_target_type", return_value="folder"), \
                mock.patch("ps5_validator.utils.orbispkg.verfuegbar", return_value=True):
            ok, ergebnisse = self._lauf([basis, upd])
        self.assertFalse(ok)
        self.assertEqual([], self.gesehen, "nichts gebaut")
        self.assertTrue(upd.is_file(), "das Update bleibt")
        self.assertIn("u.pkg", ergebnisse[0]["detail"])

    def test_eine_weitere_basis_im_zielordner_wird_nicht_mitgeloescht(self) -> None:
        """Runde 2: geschuetzt waren nur Basis und Updates, nicht die zweite, nicht gebaute Basis."""
        neu = ps4_paket(self.t / "neu.pkg", app_ver="01.01")
        zielordner = self.t / "ziel" / self.app._batch_zielname(str(neu), "folder")
        alt = ps4_paket(zielordner / "alt.pkg", app_ver="01.00")
        with mock.patch.object(self.app, "_get_selected_target_type", return_value="folder"), \
                mock.patch("ps5_validator.utils.orbispkg.verfuegbar", return_value=True):
            ok, _ergebnisse = self._lauf([neu, alt])
        self.assertFalse(ok)
        self.assertEqual([], self.gesehen)
        self.assertTrue(alt.is_file())

    def test_eine_beiseite_gelegte_retail_basis_heisst_nicht_aeltere_fassung(self) -> None:
        retail = ps4_paket(self.t / "retail.pkg", app_ver="01.02")
        fake = ps4_paket(self.t / "fake.pkg", app_ver="01.00")
        echt = self.app._pkg_quelle_lesen

        def _lesen(pfad):
            paket = echt(pfad)
            paket.vermutlich_retail = os.path.basename(str(pfad)) == "retail.pkg"
            return paket

        with mock.patch.object(self.app, "_pkg_quelle_lesen", side_effect=_lesen):
            self.app._pkg_buendeln_und_melden([str(retail), str(fake)])
        protokoll = "".join(str(c.args[0]) for c in self.app._append_to_log.call_args_list)
        self.assertIn(self.app._t("pkgquelle.log_weitere_basis_retail", datei="retail.pkg", basis="fake.pkg"), protokoll)
        self.assertNotIn(self.app._t("pkgquelle.log_weitere_basis", datei="retail.pkg", basis="fake.pkg"), protokoll)

    def test_sind_alle_basen_retail_entscheidet_die_fassung(self) -> None:
        """Runde 3: Dann ist auch die gewaehlte Basis Retail - die Retail-Meldung waere irrefuehrend."""
        neu = ps4_paket(self.t / "neu.pkg", app_ver="01.02")
        alt = ps4_paket(self.t / "alt.pkg", app_ver="01.00")
        echt = self.app._pkg_quelle_lesen

        def _lesen(pfad):
            paket = echt(pfad)
            paket.vermutlich_retail = True
            return paket

        with mock.patch.object(self.app, "_pkg_quelle_lesen", side_effect=_lesen):
            self.app._pkg_buendeln_und_melden([str(neu), str(alt)])
        protokoll = "".join(str(c.args[0]) for c in self.app._append_to_log.call_args_list)
        self.assertIn(self.app._t("pkgquelle.log_weitere_basis", datei="alt.pkg", basis="neu.pkg"), protokoll)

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
