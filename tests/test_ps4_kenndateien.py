# -*- coding: utf-8 -*-
"""Waechter: Ein PS4-Spiel wird an seiner ``param.sfo`` gemessen - und ein Fehler in der ``param.json`` laesst Aufgabe 8 scheitern.

Anlass (Gesamtpruefung 01.12.2026, zwei Auftraege des Nutzers: "so loesen, wie es zu 100 % richtig ist"):

* **PS4-Spiele.** Fuer einen PS4-Dump (``sce_sys/param.sfo``, keine ``param.json``) bot das Programm an, eine
  PS5-``param.json`` anzulegen, und schrieb sie in den Quellordner; Aufgabe 8 meldete "Kritische Datei fehlt:
  sce_sys/param.json". Das stammte aus der Zeit, als ShadowMount+ ein Spiel nur an der ``param.json`` erkannte (bis
  1.7beta7). Am Quelltext von 1.7beta12 gelesen (``sm_gameinfo.c``): ``param.json``, **sonst** ``param.sfo``; liegt eine
  ``param.json`` da, gilt nur sie - ist sie unbrauchbar, erkennt der Loader das Spiel nicht.
* **Aufgabe 8.** Ein Fehler in der ``param.json`` stand als Hinweis unter einer bestandenen Pruefung, obwohl die Aufgaben
  1 bis 6 denselben Dump mit genau diesem Befund nicht bauen.

Kein Test oeffnet ein Fenster oder geht ins Netz.
"""
from __future__ import annotations

import json
import os
import shutil
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

PROJEKT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJEKT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import pruefumgebung                                        # noqa: E402
pruefumgebung.umlenken("ps4_kenndateien")

from ps5_validator.modules import dump_validator as dv      # noqa: E402
from ps5_validator.utils import param_check as pc           # noqa: E402
from ps5_validator.utils import ps5_backport as bp          # noqa: E402
from ps5_validator.utils.i18n import STRINGS                # noqa: E402
from test_backport import baue_elf                          # noqa: E402

PS4_ID = "CUSA17678"

#: Eine PS5-param.json ohne Beanstandung (alle harten Pflichtfelder).
PS5_PARAM = {
    "titleId": "PPSA01234",
    "contentId": "UP0000-PPSA01234_00-TESTSPIEL0000000",
    "applicationCategoryType": 0,
    "localizedParameters": {"defaultLanguage": "en-US", "en-US": {"titleName": "Testspiel"}},
}


def sfo_eintraege(eintraege: list) -> bytes:
    """Eine ``param.sfo`` aus ``(Name, Format, Rohbytes, Laenge oder None)`` - auch mit Angaben, die nicht zusammenpassen."""
    key_tabelle = daten_tabelle = index = b""
    for name, fmt, roh, laenge in eintraege:
        index += struct.pack("<HHIII", len(key_tabelle), fmt, len(roh) if laenge is None else laenge, len(roh),
                             len(daten_tabelle))
        key_tabelle += name.encode("ascii") + b"\x00"
        daten_tabelle += roh
    key_tabelle += b"\x00" * ((-len(key_tabelle)) % 4)
    key_start = 0x14 + len(index)
    kopf = b"\x00PSF" + struct.pack("<IIII", 0x101, key_start, key_start + len(key_tabelle), len(eintraege))
    return kopf + index + key_tabelle + daten_tabelle


def sfo_bauen(werte: dict) -> bytes:
    """Eine ``param.sfo``: Text als 0x0204, Zahlen als 0x0404 (wie ``test_ps4pkg_bibliothek.sfo_bauen``)."""
    return sfo_eintraege([
        (name, 0x0404, struct.pack("<I", wert), None) if isinstance(wert, int)
        else (name, 0x0204, wert.encode("utf-8") + b"\x00", None)
        for name, wert in sorted(werte.items())])


class _Spielordner(unittest.TestCase):
    """Ein PS4-Dump: ``eboot.bin`` mit PS4-SDK (PS5-SDK 0), ``sce_sys/param.sfo`` - keine ``param.json``."""

    def setUp(self) -> None:
        self.wurzel = tempfile.mkdtemp(prefix="ps4_kenn_")
        self.addCleanup(shutil.rmtree, self.wurzel, True)
        self.spiel = os.path.join(self.wurzel, PS4_ID)
        self.sce = os.path.join(self.spiel, "sce_sys")
        os.makedirs(self.sce)
        self.sfo = os.path.join(self.sce, "param.sfo")
        self.json = os.path.join(self.sce, "param.json")
        self._schreiben(self.sfo, sfo_bauen({"TITLE": "Kartenspiel", "TITLE_ID": PS4_ID, "APP_VER": "01.00",
                                             "CATEGORY": "gd", "SYSTEM_VER": 0x07008000}))
        self._schreiben(os.path.join(self.spiel, "eboot.bin"), baue_elf(ps5_sdk=0, ps4_sdk=0x07008001))
        self._schreiben(os.path.join(self.sce, "icon0.png"), b"\x89PNG\r\n\x1a\n" + b"x" * 32)
        self._schreiben(os.path.join(self.spiel, "data", "spiel.dat"), b"inhalt" * 64)

    @staticmethod
    def _schreiben(pfad: str, daten: bytes) -> None:
        os.makedirs(os.path.dirname(pfad), exist_ok=True)
        with open(pfad, "wb") as datei:
            datei.write(daten)

    def _json(self, inhalt) -> None:
        roh = inhalt if isinstance(inhalt, bytes) else json.dumps(inhalt).encode("utf-8")
        self._schreiben(self.json, roh)


class Ps4PruefungTests(_Spielordner):
    """``param_check.pruefe_ps4``: was der Loader mit ``param.sfo`` und einer ``param.json`` daneben tut."""

    def test_nur_param_sfo_ist_in_ordnung(self) -> None:
        self.assertTrue(bp.ps4_titel(self.spiel))
        befund = pc.pruefe_ps4(self.spiel)
        self.assertTrue(befund.ok, befund.als_text())
        self.assertEqual("ps4", befund.art)
        self.assertEqual(PS4_ID, befund.info["titleId"])
        self.assertEqual([], befund.hinweise)
        self.assertFalse(befund.json_stoert or befund.sfo_fehlerhaft)
        self.assertIn(PS4_ID, befund.zusammenfassung())

    def test_kaputte_param_sfo_ist_ein_fehler_an_der_sfo(self) -> None:
        faelle = {
            "ps4_sfo_kein_sfo": b"kein sfo",
            "ps4_sfo_ohne_title_id": sfo_bauen({"TITLE": "Ohne Kennung"}),
            "ps4_sfo_title_id_form": sfo_bauen({"TITLE_ID": "cusa1"}),
        }
        for kennung, inhalt in faelle.items():
            with self.subTest(kennung=kennung):
                self._schreiben(self.sfo, inhalt)
                befund = pc.pruefe_ps4(self.spiel)
                self.assertFalse(befund.ok)
                self.assertTrue(befund.sfo_fehlerhaft)
                self.assertFalse(befund.json_stoert)
                self.assertEqual(1, len(befund.fehler), befund.fehler)
                erwartet = pc.MELDUNGEN[kennung].split("{")[0].rstrip(" '")
                self.assertIn(erwartet, befund.fehler[0])
        os.remove(self.sfo)
        befund = pc.pruefe_ps4(self.spiel)
        self.assertEqual([pc.MELDUNGEN["ps4_sfo_fehlt"]], befund.fehler)
        self.assertTrue(befund.sfo_fehlerhaft)

    def test_systemkennung_npxs_nimmt_der_loader_nicht(self) -> None:
        for kennung, erwartet in (("CUSA12345", True), ("PPSA00001", True), ("FAKE00001", True), ("NPXS12345", False),
                                  ("cusa12345", False), ("CUSA1234", False), ("CUSA123456", False), ("", False),
                                  (None, False), (12345, False)):
            with self.subTest(kennung=kennung):
                self.assertEqual(erwartet, pc.title_id_vom_loader_angenommen(kennung))

    def test_param_json_mit_derselben_kennung_ist_nur_ein_hinweis(self) -> None:
        """Auch die knappe Fassung aus der Zeit vor 1.7beta8 (drei Felder) - die PS5-Pflichtfelder gelten hier nicht."""
        for inhalt in ({"titleId": PS4_ID, "titleName": "Kartenspiel"},
                       {"title_id": PS4_ID},
                       {"titleId": "", "title_id": PS4_ID},
                       dict(PS5_PARAM, titleId=PS4_ID, contentId="UP0000-%s_00-TESTSPIEL0000000" % PS4_ID)):
            with self.subTest(inhalt=sorted(inhalt)):
                self._json(inhalt)
                befund = pc.pruefe_ps4(self.spiel)
                self.assertTrue(befund.ok, befund.als_text())
                self.assertEqual([pc.MELDUNGEN["ps4_json_hinweis"]], befund.hinweise)
                self.assertFalse(befund.json_stoert)

    def test_unbrauchbare_param_json_ist_ein_fehler_an_der_json(self) -> None:
        """Der Loader liest die param.json zuerst und faellt nicht auf die param.sfo zurueck."""
        faelle = {
            "kein JSON": (b"{ das ist kein json", "ps4_json_unlesbar"),
            "BOM": (b"\xef\xbb\xbf" + json.dumps({"titleId": PS4_ID}).encode(), "ps4_json_unlesbar"),
            "Liste": (b"[1, 2]", "ps4_json_unlesbar"),
            "ohne Kennung": ({"titleName": "Kartenspiel"}, "ps4_json_title_id"),
            "Kennung als Zahl": ({"titleId": 17678}, "ps4_json_title_id"),
            "Kennung klein": ({"titleId": "cusa17678"}, "ps4_json_title_id"),
            "andere Kennung": ({"titleId": "CUSA00001"}, "ps4_json_andere_id"),
        }
        for name, (inhalt, kennung) in faelle.items():
            with self.subTest(fall=name):
                self._json(inhalt)
                self.assertTrue(bp.ps4_titel(self.spiel), "Das PS4-Programm entscheidet, nicht die param.json.")
                befund = pc.pruefe_ps4(self.spiel)
                self.assertFalse(befund.ok)
                self.assertTrue(befund.json_stoert)
                self.assertFalse(befund.sfo_fehlerhaft)
                self.assertEqual(1, len(befund.fehler), befund.fehler)
                self.assertIn(pc.MELDUNGEN[kennung].split("{")[0].rstrip(" ('"), befund.fehler[0])

    def test_title_id_nur_ascii_und_ohne_anhang(self) -> None:
        """A3: In Python passt ``$`` auch vor einem Zeilenende am Schluss und ``\\d`` auf jede Ziffer - der Loader nimmt
        nur ``A``-``Z``, ``0``-``9`` und genau neun Zeichen."""
        for kennung in ("CUSA17678\n", "CUSA\uff11\uff17\uff16\uff17\uff18", "CUSA1767\u0668", " CUSA17678",
                        "CUSA17678 "):
            with self.subTest(kennung=kennung):
                self.assertFalse(pc.title_id_vom_loader_angenommen(kennung))
                self._json({"titleId": kennung})
                befund = pc.pruefe_ps4(self.spiel)
                self.assertTrue(befund.json_stoert, befund.als_text())

    def test_sfo_wird_gelesen_wie_vom_loader(self) -> None:
        """A4: Nachbau von ``parse_game_sfo`` - nicht der nachsichtige Leser der Anzeige."""
        gut = ("TITLE_ID", 0x0204, PS4_ID.encode() + b"\x00", None)
        faelle = {
            "Text 0204": ([("TITLE", 0x0204, b"Spiel\x00", None), gut], ""),
            "Text 0004 ohne Abschluss": ([("TITLE_ID", 0x0004, PS4_ID.encode(), None)], ""),
            "0204 ohne Abschluss": ([("TITLE_ID", 0x0204, PS4_ID.encode(), None)], pc.SFO_OHNE_TITLE_ID),
            "Format Zahl wird uebergangen": ([("TITLE_ID", 0x0404, PS4_ID.encode() + b"\x00", None)], pc.SFO_OHNE_TITLE_ID),
            "Zeilenende": ([("TITLE_ID", 0x0204, PS4_ID.encode() + b"\n\x00", None)], pc.SFO_TITLE_ID_FORM),
            "leere Kennung": ([("TITLE_ID", 0x0204, b"\x00", 0)], pc.SFO_OHNE_TITLE_ID),
            "zu lang fuer den Puffer": ([("TITLE_ID", 0x0204, b"C" * 40 + b"\x00", None)], pc.SFO_OHNE_TITLE_ID),
            "ein Eintrag faellt aus der Datei": ([("TITLE", 0x0204, b"X\x00", 99), gut], pc.SFO_TABELLE),
            "letzter Eintrag gilt": ([("TITLE_ID", 0x0204, b"CUSA00001\x00", None), gut], ""),
            "letzter Eintrag gilt, auch wenn er falsch ist": ([gut, ("TITLE_ID", 0x0204, b"cusa1\x00", None)],
                                                             pc.SFO_TITLE_ID_FORM),
        }
        for name, (eintraege, erwartet) in faelle.items():
            with self.subTest(fall=name):
                roh = sfo_eintraege(eintraege)
                grund, kennung, _titel = pc.sfo_wie_der_loader(roh)
                self.assertEqual(erwartet, grund)
                if not erwartet:
                    self.assertEqual(PS4_ID, kennung)
                self._schreiben(self.sfo, roh)
                befund = pc.pruefe_ps4(self.spiel)
                self.assertEqual(not erwartet, befund.ok, befund.als_text())
                self.assertEqual(bool(erwartet), befund.sfo_fehlerhaft)
        self.assertEqual((pc.SFO_KEIN_SFO, "", ""), pc.sfo_wie_der_loader(b"\x00PSF"))
        kopf = b"\x00PSF" + struct.pack("<IIII", 0x101, 0x24, 0x30, 9999) + b"\x00" * 64
        self.assertEqual(pc.SFO_TABELLE, pc.sfo_wie_der_loader(kopf)[0])

    def test_der_titel_kommt_aus_der_param_sfo(self) -> None:
        self.assertEqual("Kartenspiel", pc.pruefe_ps4(self.spiel).info.get("Titel"))

    def test_groessengrenze_des_loaders(self) -> None:
        """A5: Eine leere Kenndatei oder eine ueber 1 MiB liest der Loader nicht (``MAX_PARAM_JSON_SIZE``)."""
        gut = Path(self.sfo).read_bytes()
        self.assertEqual(1024 * 1024, pc.LOADER_MAX_KENNDATEI)
        for name, sfo_roh, json_roh, an_sfo in (
                ("param.sfo leer", b"", None, True),
                ("param.sfo zu gross", gut + b"\x00" * pc.LOADER_MAX_KENNDATEI, None, True),
                ("param.json leer", gut, b"", False),
                ("param.json zu gross", gut, b'{"titleId": "%s", "x": "' % PS4_ID.encode()
                 + b"a" * pc.LOADER_MAX_KENNDATEI + b'"}', False)):
            with self.subTest(fall=name):
                self._schreiben(self.sfo, sfo_roh)
                if json_roh is None:
                    if os.path.exists(self.json):
                        os.remove(self.json)
                else:
                    self._schreiben(self.json, json_roh)
                befund = pc.pruefe_ps4(self.spiel)
                self.assertFalse(befund.ok)
                self.assertEqual((an_sfo, not an_sfo), (befund.sfo_fehlerhaft, befund.json_stoert))
                self.assertIn("1 MiB", befund.fehler[0])

    def test_titleid_die_der_loader_uebergeht_weicht_title_id(self) -> None:
        """A5: ``extract_json_string`` nimmt keine leere und keine Zeichenkette, die nicht in den Puffer passt - dann gilt
        ``title_id``. Nimmt es ``titleId`` an, gibt es keinen zweiten Versuch."""
        self._json({"titleId": "C" * 40, "title_id": PS4_ID})
        self.assertTrue(pc.pruefe_ps4(self.spiel).ok)
        self._json({"titleId": "cusa", "title_id": PS4_ID})
        befund = pc.pruefe_ps4(self.spiel)
        self.assertTrue(befund.json_stoert, "Eine angenommene, aber ungueltige titleId gilt - title_id hilft dann nicht.")

    def test_kein_hinweis_auf_dieselbe_kennung_wenn_die_param_sfo_abgewiesen_ist(self) -> None:
        """A-R2-1: Ohne gelesene Kennung der param.sfo wurde nichts verglichen - der Hinweis waere erfunden."""
        self._json({"titleId": PS4_ID})
        for name, roh in (("Tabelle", b"\x00PSF" + b"\xff" * 16),
                          ("Form", sfo_bauen({"TITLE_ID": PS4_ID + "\n"})),
                          ("ohne", sfo_bauen({"TITLE": "Ohne Kennung"}))):
            with self.subTest(fall=name):
                self._schreiben(self.sfo, roh)
                befund = pc.pruefe_ps4(self.spiel)
                self.assertTrue(befund.sfo_fehlerhaft)
                self.assertFalse(befund.json_stoert)
                self.assertEqual([], befund.hinweise)
                self.assertEqual("-", befund.info["titleId"])

    def test_steuerzeichen_und_lange_werte_bleiben_in_der_meldung_lesbar(self) -> None:
        """A-R2-2/3: Ein Zeilenende in der Kennung zerriss die Protokollzeile; eine riesige titleId fuellte Protokoll und Dialog."""
        self._schreiben(self.sfo, sfo_bauen({"TITLE_ID": PS4_ID + "\n"}))
        zeile = pc.pruefe_ps4(self.spiel).fehler[0]
        self.assertNotIn("\n", zeile)
        self.assertIn("\\n", zeile)
        self._schreiben(self.sfo, sfo_bauen({"TITLE_ID": PS4_ID}))
        self._json({"titleId": "x" * 200000})
        zeile = pc.pruefe_ps4(self.spiel).fehler[0]
        self.assertLess(len(zeile), 400)
        self.assertIn("x" * 64 + "…", zeile)
        self._json({"titleId": {"a": "b" * 5000}})
        self.assertLess(len(pc.pruefe_ps4(self.spiel).fehler[0]), 400)
        # R3-1: auch eine Zahl mit tausenden Stellen bleibt kurz
        self._schreiben(self.json, b'{"titleId": ' + b"9" * 4000 + b"}")
        zeile = pc.pruefe_ps4(self.spiel).fehler[0]
        self.assertLess(len(zeile), 400)
        self.assertIn("9" * 64 + "…", zeile)
        # R3-2: Objekt und Liste sind von einer gleichnamigen Zeichenkette zu unterscheiden
        zeilen = {}
        for name, wert in (("Objekt", {"a": 1}), ("Liste", [1, 2]), ("Text Objekt", "OrderedDict"), ("Text Klammer", "{…}")):
            self._json({"titleId": wert})
            zeilen[name] = pc.pruefe_ps4(self.spiel).fehler[0]
        self.assertEqual(4, len(set(zeilen.values())), zeilen)
        self.assertIn("({…})", zeilen["Objekt"])
        self.assertIn("([…])", zeilen["Liste"])
        self.assertIn("('{…}')", zeilen["Text Klammer"])
        self.assertNotIn("OrderedDict", zeilen["Objekt"])
        # B4-2: gemessen wird an der Darstellung - nicht druckbare Zeichen schreibt ``!r`` mit bis zu zehn Zeichen aus
        for name, wert in (("Sonderzeichen", "\U000e0001" * 300), ("Steuerzeichen", "\x01" * 300)):
            self._json({"titleId": wert})
            zeile = pc.pruefe_ps4(self.spiel).fehler[0]
            self.assertLess(len(zeile), 300, name)
            self.assertNotIn("\n", zeile)
            self.assertIn("('\\", zeile, "Auch gekuerzt beginnt eine Zeichenkette mit dem Anfuehrungszeichen.")
        for sprache in ("de", "en", "es", "it", "fr"):
            self.assertIn("{title_id!r}", STRINGS["paramcheck.ps4_sfo_title_id_form"][sprache])

    def test_auch_die_ps5_pruefung_kuerzt_den_wert_und_nennt_die_art(self) -> None:
        """B4-1: ``pruefe_datei`` schrieb ein Objekt als titleId mit 100 000 Zeichen aus und nannte es "OrderedDict"."""
        faelle = {"Objekt": ({"a": "b" * 100000}, pc.MELDUNGEN["typname_dict"], "({…})"),
                  "Liste": (["x"] * 20000, pc.MELDUNGEN["typname_list"], "([…])"),
                  "Zahl": (int("9" * 4000), pc.MELDUNGEN["typname_int"], "9" * 64 + "…"),
                  "kurze Zahl": (17678, pc.MELDUNGEN["typname_int"], "(17678)"),
                  # N5-1: ein JSON-null hiess "NoneType (None)"
                  "null": (None, pc.MELDUNGEN["typname_null"], "(null)")}
        for name, (wert, art, gezeigt) in faelle.items():
            with self.subTest(fall=name):
                self._json(dict(PS5_PARAM, titleId=wert))
                zeilen = [z for z in pc.pruefe_datei(self.json).fehler if z.startswith("titleId:")]
                self.assertEqual(1, len(zeilen), zeilen)
                self.assertLess(len(zeilen[0]), 300)
                self.assertIn(art, zeilen[0])
                self.assertIn(gezeigt, zeilen[0])
                self.assertNotIn("OrderedDict", zeilen[0])
                self.assertNotIn("NoneType", zeilen[0])

    def test_nicht_verarbeitbares_json_ist_ein_befund_keine_ausnahme(self) -> None:
        """R3-3: Eine Zahl mit mehr Stellen, als Python einliest, und eine uebertiefe Schachtelung kamen als Ausnahme
        heraus - fuer PS4 wie fuer PS5."""
        faelle = {"Zahl mit 5000 Stellen": b'{"titleId": ' + b"9" * 5000 + b"}",
                  "100000 Ebenen": b"[" * 100000}
        for name, roh in faelle.items():
            with self.subTest(fall=name):
                self._schreiben(self.json, roh)
                ps4 = pc.pruefe_ps4(self.spiel)
                self.assertTrue(ps4.json_stoert, ps4.als_text())
                self.assertEqual(1, len(ps4.fehler))
                ps5 = pc.pruefe_datei(self.json)
                self.assertTrue(ps5.unlesbar)
                self.assertFalse(ps5.fehlt)
                self.assertTrue(ps5.fehler)
                self.assertLess(len(ps5.fehler[0]), 400)
                urteil = dv.DumpValidator(threads=1).validate(self.spiel)
                self.assertEqual("FAILED", urteil.status)

    def test_sfo_leser_gegen_eine_woertliche_uebertragung_des_loaders(self) -> None:
        """Zweitmeinung: ``parse_game_sfo`` hier noch einmal woertlich aus dem C-Quelltext uebertragen (ShadowMount+
        1.7beta12) und gegen :func:`pc.sfo_wie_der_loader` gehalten - an gueltigen und an verstuemmelten Dateien."""
        import random

        def woertlich(data: bytes) -> bool:
            size = len(data)
            if size < 20 or data[:4] != b"\x00PSF":
                return False
            u32 = lambda o: int.from_bytes(data[o:o + 4], "little")       # noqa: E731
            keys, values, count = u32(8), u32(12), u32(16)
            if count > (size - 20) // 16 or keys < 20 + count * 16 or keys >= values or values >= size:
                return False
            out_id = b""
            for i in range(count):
                entry = 20 + i * 16
                key = data[entry] | (data[entry + 1] << 8)
                length, capacity, value = u32(entry + 4), u32(entry + 8), u32(entry + 12)
                if key >= values - keys or value > size - values or length > capacity or capacity > size - values - value:
                    return False
                if (data[entry + 3] != 0 and data[entry + 3] != 2) or data[entry + 2] != 4:
                    continue
                key_space = values - keys - key
                name = data[keys + key:keys + key + key_space]
                if key_space >= 9 and name[:9] == b"TITLE_ID\x00":
                    ist_id, out_size = True, 32
                elif key_space >= 6 and name[:6] == b"TITLE\x00":
                    ist_id, out_size = False, 256
                else:
                    continue
                scan_length = length if length < out_size else out_size
                text = data[values + value:values + value + scan_length]
                end = text.find(b"\x00")
                if (end < 0 and (data[entry + 3] == 2 or length >= out_size)) or length == 0:
                    if ist_id:
                        return False
                    continue
                text_length = end if end >= 0 else length
                if ist_id:
                    out_id = data[values + value:values + value + text_length]
            if len(out_id) != 9:
                return False
            if any(not (65 <= b <= 90) for b in out_id[:4]) or any(not (48 <= b <= 57) for b in out_id[4:]):
                return False
            return out_id[:4] != b"NPXS"

        zufall = random.Random(20261201)
        kennungen = [b"CUSA17678", b"PPSA00001", b"NPXS12345", b"cusa17678", b"CUSA1767", b"CUSA176789", b"", b"CUSA17678\n"]
        angenommen = abgewiesen = 0
        for _ in range(12000):
            eintraege = []
            for _n in range(zufall.randint(0, 4)):
                name = zufall.choice(["TITLE_ID", "TITLE", "APP_VER", "TITLE_I", "CATEGORY"])
                fmt = zufall.choice([0x0204, 0x0204, 0x0004, 0x0404])
                roh = zufall.choice(kennungen) + (b"\x00" if zufall.random() < 0.8 else b"")
                laenge = None if zufall.random() < 0.8 else zufall.randint(0, len(roh) + 3)
                eintraege.append((name, fmt, roh, laenge))
            daten = bytearray(sfo_eintraege(eintraege))
            for _v in range(zufall.choice([0, 0, 0, 1, 2, 5])):       # verstuemmeln
                if daten:
                    daten[zufall.randrange(len(daten))] = zufall.randrange(256)
            if zufall.random() < 0.1:
                daten = daten[:zufall.randrange(len(daten) + 1)]
            roh = bytes(daten)
            soll = woertlich(roh)
            self.assertEqual(soll, pc.sfo_wie_der_loader(roh)[0] == "", roh.hex())
            angenommen += soll
            abgewiesen += not soll
        self.assertGreater(angenommen, 100, "Die Probe soll auch gueltige Dateien enthalten.")
        self.assertGreater(abgewiesen, 100)

    def test_ein_ordner_namens_param_json_zaehlt_nicht(self) -> None:
        """``resolve_game_param`` nimmt nur eine regulaere Datei - sonst die param.sfo."""
        os.makedirs(self.json)
        self.assertTrue(pc.pruefe_ps4(self.spiel).ok)

    def test_die_saetze_gibt_es_in_allen_fuenf_sprachen(self) -> None:
        for kennung in (k for k in pc.MELDUNGEN if k.startswith("ps4_")):
            with self.subTest(kennung=kennung):
                eintrag = STRINGS["paramcheck." + kennung]
                self.assertEqual({"de", "en", "es", "it", "fr"}, set(eintrag))
                self.assertEqual(pc.MELDUNGEN[kennung], eintrag["de"])
        befund = pc.pruefe_ps4(self.spiel, texte={k: STRINGS["paramcheck." + k]["en"] for k in pc.MELDUNGEN})
        self.assertEqual("param.sfo OK (PS4 game %s)" % PS4_ID, befund.zusammenfassung())


class ValidatorTests(_Spielordner):
    """Aufgabe 8 (``DumpValidator``): PS4 an der param.sfo, und ein Fehler in den Kenndateien heisst FAILED."""

    def _urteil(self, ordner: str | None = None):
        return dv.DumpValidator(threads=1).validate(ordner or self.spiel)

    def _ps5_dump(self, param) -> str:
        ordner = os.path.join(self.wurzel, "PPSA01234")
        self._schreiben(os.path.join(ordner, "eboot.bin"), baue_elf(ps5_sdk=0x09000040))
        self._schreiben(os.path.join(ordner, "sce_sys", "icon0.png"), b"\x89PNG\r\n\x1a\n" + b"x" * 32)
        self._schreiben(os.path.join(ordner, "sce_sys", "pfs-version.dat"), b"1\n")
        roh = param if isinstance(param, bytes) else json.dumps(param).encode("utf-8")
        self._schreiben(os.path.join(ordner, "sce_sys", "param.json"), roh)
        return ordner

    def test_ps4_dump_ohne_param_json_besteht(self) -> None:
        """Bis zum 01.12.2026: "Kritische Datei fehlt: sce_sys/param.json" und FAILED."""
        urteil = self._urteil()
        self.assertEqual("OK", urteil.status, urteil.errors)
        self.assertEqual([], urteil.errors, "Auch pfs-version.dat (Marker der PS5-Dumper) wird nicht vermisst.")
        self.assertEqual("PS4", urteil.summary["plattform"])
        self.assertEqual(PS4_ID, urteil.summary["param_sfo"]["titleId"])
        self.assertNotIn("critical_missing", urteil.summary)

    def test_ps4_dump_mit_kaputter_param_sfo_scheitert(self) -> None:
        self._schreiben(self.sfo, sfo_bauen({"TITLE": "Ohne Kennung"}))
        urteil = self._urteil()
        self.assertEqual("FAILED", urteil.status)
        self.assertEqual(1, len(urteil.errors), urteil.errors)
        self.assertTrue(urteil.errors[0].startswith("PS4-Spiel: "), urteil.errors)

    def test_ps4_dump_mit_stoerender_param_json_scheitert(self) -> None:
        self._json({"titleId": "CUSA00001"})
        urteil = self._urteil()
        self.assertEqual("FAILED", urteil.status)
        self.assertIn("CUSA00001", urteil.errors[0])
        self._json({"titleId": PS4_ID})
        urteil = self._urteil()
        self.assertEqual("OK", urteil.status, urteil.errors)
        self.assertTrue(urteil.summary["param_sfo"]["hinweise"])

    def test_ps4_dump_ohne_param_sfo_wird_nicht_als_ps4_erkannt(self) -> None:
        """Ohne param.sfo gibt es kein Merkmal fuer PS4 - dann gelten die PS5-Regeln (param.json fehlt)."""
        os.remove(self.sfo)
        urteil = self._urteil()
        self.assertEqual("FAILED", urteil.status)
        self.assertIn("sce_sys/param.json", urteil.summary["critical_missing"])
        self.assertNotIn("plattform", urteil.summary)

    def test_ps5_dump_mit_fehler_in_der_param_json_scheitert(self) -> None:
        """G3: Bis zum 01.12.2026 war das eine bestandene Pruefung mit Hinweis."""
        faelle = {
            "Version als Zahl": dict(PS5_PARAM, contentVersion=1.0),
            "contentId mit anderer Kennung": dict(PS5_PARAM, contentId="UP0000-PPSA99999_00-TESTSPIEL0000000"),
            "Pflichtfeld fehlt": {k: v for k, v in PS5_PARAM.items() if k != "localizedParameters"},
            "kein JSON": b"{ kaputt",
            "BOM": b"\xef\xbb\xbf" + json.dumps(PS5_PARAM).encode(),
        }
        for name, param in faelle.items():
            with self.subTest(fall=name):
                ordner = self._ps5_dump(param)
                befund = pc.pruefe_datei(os.path.join(ordner, "sce_sys", "param.json"))
                self.assertTrue(befund.fehler, "Der Fall soll einen Fehler der param.json-Pruefung tragen.")
                urteil = self._urteil(ordner)
                self.assertEqual("FAILED", urteil.status, urteil.errors)
                self.assertTrue(any(e.startswith("param.json: ") for e in urteil.errors), urteil.errors)
                self.assertEqual([], urteil.summary["missing"], "Die Datei ist da - nur ihr Inhalt ist falsch.")

    def test_ps5_dump_mit_warnungen_besteht_weiter(self) -> None:
        """Nur der Schweregrad Fehler ("bricht auf der Konsole") laesst die Pruefung scheitern."""
        ordner = self._ps5_dump(PS5_PARAM)
        befund = pc.pruefe_datei(os.path.join(ordner, "sce_sys", "param.json"))
        self.assertEqual([], befund.fehler, befund.fehler)
        self.assertTrue(befund.warnungen, "Die knappe Datei soll Warnungen tragen (weiche Pflichtfelder).")
        urteil = self._urteil(ordner)
        self.assertEqual("OK", urteil.status, urteil.errors)
        self.assertTrue(urteil.summary["param_json"]["warnungen"])

    def test_container_eines_ps4_spiels_besteht(self) -> None:
        """A1: Der Ordner bestand, der daraus gebaute Container nicht ("Pflichtdateien fehlen: sce_sys/param.json")."""
        from ps5_validator.core.validator_base import ValidationResult
        from ps5_validator.modules.ffpfs_validator import FfpfsValidator

        def urteil(namen):
            ergebnis = ValidationResult(mode="ffpfs")
            FfpfsValidator()._check_critical_files(dict.fromkeys(namen, 1), ergebnis)
            return ergebnis

        ps4 = urteil(["eboot.bin", "sce_sys/param.sfo", "sce_sys/icon0.png"])
        self.assertEqual("OK", ps4.status, ps4.errors)
        self.assertEqual([], ps4.errors, "Auch der PFS-Marker der PS5-Dumper wird nicht vermisst.")
        self.assertEqual("PS4", ps4.summary["plattform"])
        self.assertNotIn("critical_missing", ps4.summary)
        gross = urteil(["EBOOT.BIN", "SCE_SYS\\PARAM.SFO"])
        self.assertEqual("OK", gross.status, "Vergleich ohne Ruecksicht auf Gross/Klein und Schraegstriche.")
        ohne_programm = urteil(["sce_sys/param.sfo"])
        self.assertEqual("FAILED", ohne_programm.status)
        self.assertEqual(["eboot.bin"], ohne_programm.summary["critical_missing"])
        ps5 = urteil(["eboot.bin", "sce_sys/icon0.png"])
        self.assertEqual("FAILED", ps5.status, "Gegenprobe: Ohne param.sfo gelten die PS5-Regeln.")
        self.assertEqual(["sce_sys/param.json"], ps5.summary["critical_missing"])
        self.assertNotIn("plattform", ps5.summary)

    def test_echter_container_eines_ps4_spiels_besteht_aufgabe8(self) -> None:
        """A1 am echten Abbild: der Ordner als .ffpfsc gepackt (MkPFS) und durch den Pruefer der Aufgabe 8 geschickt."""
        import subprocess
        from ps5_validator.core.dispatcher import validate
        from ps5_validator.modules.ffpfs_validator import _ensure_mkpfs_importable
        mkpfs = next((p for p in sorted(PROJEKT.glob("MkPFS-*"), reverse=True) if (p / "mkpfs" / "__init__.py").is_file()),
                     None)
        if mkpfs is None or not _ensure_mkpfs_importable():
            self.skipTest("mkpfs nicht verfuegbar")
        ziel = os.path.join(self.wurzel, "ps4.ffpfsc")
        lauf = subprocess.run(
            [sys.executable, "-m", "mkpfs", "pack", "folder", "--no-compress", "--no-verify-structure",
             "--no-adjust-output-file-extension", "--version", "PS5", self.spiel, ziel],
            cwd=str(PROJEKT), env=dict(os.environ, PYTHONPATH=str(mkpfs)), capture_output=True, timeout=300)
        self.assertEqual(0, lauf.returncode, lauf.stderr[-600:])
        urteil = validate(path=ziel, mode="ffpfs", threads=1, resume=False, verbose=False)
        self.assertEqual("OK", urteil.status, urteil.errors)
        self.assertEqual("PS4", urteil.summary.get("plattform"))
        self.assertEqual("vollstaendig", urteil.summary.get("critical_files"))
        self.assertNotIn("critical_missing", urteil.summary)
        self.assertEqual("OK", self._urteil().status, "Ordner und Container kommen zum selben Urteil.")

    def test_diagnosebericht_nennt_fuer_ps4_keine_param_json(self) -> None:
        """A2: Der Bericht zu fehlenden Pflichtdateien nannte auch bei einem PS4-Dump die param.json."""
        from ps5_validator import diagnose_incomplete as di
        self.assertEqual(di.KRITISCHE_DATEIEN_PS4, tuple(dv.CRITICAL_FILES_PS4))
        os.remove(os.path.join(self.spiel, "eboot.bin"))
        urteil = self._urteil()
        self.assertEqual(("FAILED", ["eboot.bin"], "PS4"),
                         (urteil.status, urteil.summary["critical_missing"], urteil.summary["plattform"]))
        bericht = di.diagnose_incomplete_extraction(self.spiel, ps4=True)
        self.assertIn(di.MELDUNGEN["kopfzeile_ps4"], bericht)
        self.assertIn("eboot.bin", bericht)
        self.assertNotIn("param.json", bericht)
        self.assertNotIn("PS5-Dump", bericht,
                         "Auch die Loesungsschritte duerfen bei einem PS4-Spiel nicht vom PS5-Dump sprechen (der Name "
                         "des Werkzeugs PS5-exfat-builder in der Linkliste bleibt).")
        self.assertIn("sce_sys/param.json", di.diagnose_incomplete_extraction(self.spiel),
                      "Gegenprobe: Ohne die Angabe gelten die PS5-Dateien.")
        haupt = (PROJEKT / "PS5ImageConverter_Pro_FINAL_revised.py").read_text(encoding="utf-8")
        self.assertIn('ps4=(result.summary.get("plattform") == "PS4")', haupt,
                      "Aufgabe 8 muss dem Bericht sagen, dass es ein PS4-Spiel ist.")
        self.assertEqual({"de", "en", "es", "it", "fr"}, set(STRINGS["diagnose.incomplete_kopfzeile_ps4"]))

    def test_beim_zuruecklesen_wird_die_param_sfo_immer_verglichen(self) -> None:
        from ps5_validator.utils import abbild_pruefen
        self.assertIn("sce_sys/param.sfo", abbild_pruefen.EXFAT_RUECKLESEN_PFLICHT)
        self.assertIn("sce_sys/param.json", abbild_pruefen.EXFAT_RUECKLESEN_PFLICHT)

    def test_der_satz_ist_uebersetzt(self) -> None:
        self.assertEqual({"de", "en", "es", "it", "fr"}, set(STRINGS["validator.dump_ps4_kenndatei"]))
        self.assertEqual(dv.MELDUNGEN["dump_ps4_kenndatei"], STRINGS["validator.dump_ps4_kenndatei"]["de"])


def _gui(*, antwort: bool = True):
    """Ein Programmobjekt ohne Fenster - Rueckfrage, Netz und Fehlerfenster attrappiert."""
    from PS5ImageConverter_Pro_FINAL_revised import PS5ConverterGUI

    gui = PS5ConverterGUI.__new__(PS5ConverterGUI)
    gui._current_language = "de"
    gui.protokoll = []
    gui._append_to_log = gui.protokoll.append
    gui.fragen = []

    def _frage(titel, nachricht, *, online=False, default_yes=True):
        gui.fragen.append((titel, nachricht))
        return antwort

    gui._param_frage = _frage
    gui._online_nachschlag_erlaubt = lambda: True
    gui._lookup_param_meta_online = mock.Mock(return_value={})    # darf fuer ein PS4-Spiel nie gerufen werden
    gui.root = mock.Mock()
    _ERZEUGT.append(gui)
    return gui


#: Jedes Programmobjekt eines Tests - ``BauwegTests.tearDown`` prueft an allen, dass fuer ein PS4-Spiel nie online
#: nachgeschlagen wurde (bis zur Gegenpruefung warf die Attrappe selbst; das beanstandete ein Waechter, und mit einer
#: stillen Attrappe fiele ein Aufruf sonst nur in einem einzigen Test auf).
_ERZEUGT: list = []


class BauwegTests(_Spielordner):
    """``_ensure_param_json`` und Aufgabe 8 vor dem Lauf: fuer ein PS4-Spiel entsteht keine param.json."""

    #: Tests, in denen der Ordner bewusst als PS5-Spiel behandelt wird - dort darf nachgeschlagen werden.
    _MIT_NACHSCHLAG = ("test_ps5_spiel_wird_weiter_gefragt",)

    def setUp(self) -> None:
        super().setUp()
        _ERZEUGT.clear()

    def tearDown(self) -> None:
        erzeugt, _ERZEUGT[:] = list(_ERZEUGT), []
        if self._testMethodName not in self._MIT_NACHSCHLAG:
            for gui in erzeugt:
                gui._lookup_param_meta_online.assert_not_called()
        super().tearDown()

    def _dateien(self) -> list[str]:
        return sorted(os.listdir(self.sce))

    def test_kein_angebot_und_keine_datei(self) -> None:
        """Bis zum 01.12.2026: Frage "param.json fehlt - anlegen?" (Vorgabe Ja) und eine PS5-Datei im Quellordner."""
        vorher = self._dateien()
        gui = _gui(antwort=True)
        self.assertTrue(gui._ensure_param_json(self.spiel))
        self.assertEqual([], gui.fragen)
        self.assertEqual(vorher, self._dateien())
        self.assertFalse(os.path.exists(self.json))
        text = "".join(gui.protokoll)
        self.assertIn(PS4_ID, text)
        self.assertIn("param.sfo", text)
        gui.root.after.assert_not_called()
        gui._lookup_param_meta_online.assert_not_called()

    def test_aufgabe8_bietet_nichts_an(self) -> None:
        vorher = self._dateien()
        gui = _gui(antwort=True)
        gui._offer_create_param_json = mock.Mock(return_value=True)
        gui._validator_param_json_anbieten(self.spiel)
        gui._offer_create_param_json.assert_not_called()
        self.assertEqual([], gui.fragen)
        self.assertEqual(vorher, self._dateien())
        self.assertIn(STRINGS["validator.ps4_kenndateien_heading"]["de"], gui.protokoll)

    def test_kaputte_param_sfo_beendet_den_bau_ohne_frage(self) -> None:
        self._schreiben(self.sfo, sfo_bauen({"TITLE": "Ohne Kennung"}))
        self._json({"titleId": PS4_ID})
        gui = _gui(antwort=True)
        self.assertFalse(gui._ensure_param_json(self.spiel))
        self.assertEqual([], gui.fragen, "An der param.sfo laesst sich nichts beheben - also keine Frage.")
        self.assertTrue(os.path.isfile(self.json))
        gui.root.after.assert_called_once()

    def test_kaputte_param_sfo_und_kaputte_param_json_keine_frage(self) -> None:
        """Beiseitelegen hilft nur, wenn danach die param.sfo traegt."""
        self._schreiben(self.sfo, b"kein sfo")
        self._json(b"{ kaputt")
        gui = _gui(antwort=True)
        self.assertFalse(gui._ensure_param_json(self.spiel))
        self.assertEqual([], gui.fragen)
        self.assertTrue(os.path.isfile(self.json))

    def test_die_vorabwarnung_vermisst_keine_param_json(self) -> None:
        """Bis zum 01.12.2026 warnte der Start bei jedem PS4-Dump "sce_sys/param.json fehlt"."""
        gui = _gui()
        self.assertEqual([], gui._missing_critical_dump_files("pack_folder", self.spiel))
        self.assertEqual(("eboot.bin", "sce_sys/param.sfo"), type(gui)._critical_dump_files(ps4=True))
        os.remove(os.path.join(self.spiel, "eboot.bin"))
        self.assertEqual(["eboot.bin"], gui._missing_critical_dump_files("pack_folder", self.spiel))
        os.remove(self.sfo)
        self.assertEqual(["eboot.bin", "sce_sys/param.json"],
                         gui._missing_critical_dump_files("pack_folder", self.spiel),
                         "Gegenprobe: Ohne param.sfo gelten die PS5-Dateien.")

    def test_auf_der_kommandozeile_entscheidet_der_schalter(self) -> None:
        """Ohne ``--param-json-reparieren`` wird nichts beiseitegelegt und der Lauf endet; mit ihm ohne Rueckfrage."""
        for schalter in (False, True):
            with self.subTest(schalter=schalter):
                self._json({"titleId": "CUSA00001"})
                if os.path.exists(self.json + ".alt"):
                    os.remove(self.json + ".alt")
                gui = _gui()
                del gui._param_frage                         # die echte Rueckfrage, nicht die Attrappe
                gui._cli_mode = True
                gui._cli_param_repair = schalter
                self.assertEqual(schalter, gui._ensure_param_json(self.spiel))
                self.assertEqual(schalter, os.path.isfile(self.json + ".alt"))
                self.assertEqual(not schalter, os.path.isfile(self.json))

    def test_fuer_alle_gilt_nicht_ueber_die_ps5_frage_hinweg(self) -> None:
        """Im Stapellauf merkt sich "fuer alle" die Antwort je Fenstertitel - die PS4-Frage hat ihren eigenen."""
        import PS5ImageConverter_Pro_FINAL_revised as haupt
        self._json({"titleId": "CUSA00001"})
        gui = _gui()
        del gui._param_frage
        gui._cli_mode = False
        gui._param_batch_aktiv = True
        gui._param_antworten = {STRINGS["dialog.title.param_json_findings"]["de"]: True}
        with mock.patch.object(haupt.meldungen, "frage_fuer_alle", return_value="no") as frage:
            self.assertFalse(gui._ensure_param_json(self.spiel))
        frage.assert_called_once()
        self.assertEqual(STRINGS["dialog.title.ps4_param_json"]["de"], frage.call_args.args[1])
        self.assertTrue(os.path.isfile(self.json), "Ein frueheres Ja zur PS5-Reparatur darf hier nichts umbenennen.")

    def test_im_weg_ohne_zwischenordner_fehlt_die_datei_im_ergebnis(self) -> None:
        """Dort ist der Ordner der Ueberlagerungsordner: Die umbenannte Datei gilt als entfernt, die Quelle bleibt."""
        from ps5_validator.utils import abbild_strom
        from ps5_validator.utils import spielbaum as sb
        self._json({"titleId": "CUSA00001"})
        quelle = sb.OrdnerBaum(self.spiel)
        schatten = os.path.join(self.wurzel, "ueberlagerung", PS4_ID)
        abgelegt, _groesse = abbild_strom.schatten_fuellen(quelle, schatten)
        self.assertIn("sce_sys/param.json", abgelegt)
        self.assertTrue(bp.ps4_titel(schatten), "Auch im Ueberlagerungsordner muss das PS4-Spiel erkannt werden.")
        gui = _gui(antwort=True)
        self.assertTrue(gui._ensure_param_json(schatten))
        namen = {d.rel for d in abbild_strom.Ansicht(quelle, schatten, abgelegt).baum().dateien()}
        self.assertNotIn("sce_sys/param.json", namen)
        self.assertIn("sce_sys/param.json.alt", namen)
        self.assertIn("sce_sys/param.sfo", namen)
        self.assertTrue(os.path.isfile(self.json), "Die Quelle bleibt unberuehrt.")
        self.assertFalse(os.path.exists(self.json + ".alt"))

    def test_stoerende_param_json_wird_auf_ja_beiseitegelegt(self) -> None:
        self._json({"titleId": "CUSA00001"})
        gui = _gui(antwort=True)
        self.assertTrue(gui._ensure_param_json(self.spiel))
        self.assertEqual(1, len(gui.fragen))
        self.assertEqual(STRINGS["dialog.title.ps4_param_json"]["de"], gui.fragen[0][0])
        self.assertIn("CUSA00001", gui.fragen[0][1])
        self.assertIn("param.json.alt", gui.fragen[0][1])
        self.assertFalse(os.path.exists(self.json))
        with open(self.json + ".alt", encoding="utf-8") as datei:
            self.assertEqual({"titleId": "CUSA00001"}, json.load(datei), "Die Datei ist nur umbenannt, nicht veraendert.")
        self.assertTrue(pc.pruefe_ps4(self.spiel).ok)
        gui.root.after.assert_not_called()

    def test_eine_vorhandene_alt_datei_bleibt_stehen(self) -> None:
        self._json({"titleId": "CUSA00001"})
        self._schreiben(self.json + ".alt", b"frueher")
        self._schreiben(self.json + ".alt2", b"noch frueher")
        gui = _gui(antwort=True)
        self.assertTrue(gui._ensure_param_json(self.spiel))
        self.assertIn("param.json.alt3", gui.fragen[0][1])
        self.assertEqual(b"frueher", Path(self.json + ".alt").read_bytes())
        self.assertEqual(b"noch frueher", Path(self.json + ".alt2").read_bytes())
        self.assertTrue(os.path.isfile(self.json + ".alt3"))

    def test_nein_laesst_alles_stehen_und_beendet_den_bau(self) -> None:
        self._json({"titleId": "CUSA00001"})
        vorher = Path(self.json).read_bytes()
        gui = _gui(antwort=False)
        self.assertFalse(gui._ensure_param_json(self.spiel))
        self.assertEqual(vorher, Path(self.json).read_bytes())
        self.assertFalse(os.path.exists(self.json + ".alt"))
        gui.root.after.assert_called_once()

    def test_aufgabe8_zeigt_kein_fehlerfenster(self) -> None:
        """Dort berichtet danach der Validator - ein Fenster vorab waere das zweite zur selben Sache."""
        self._json({"titleId": "CUSA00001"})
        gui = _gui(antwort=False)
        gui._validator_param_json_anbieten(self.spiel)
        self.assertEqual(1, len(gui.fragen))
        gui.root.after.assert_not_called()

    def test_stimmige_param_json_bleibt_ohne_frage(self) -> None:
        """Wer fuer einen aelteren Loader eine param.json dabeihat, behaelt sie - auch die knappe mit drei Feldern."""
        self._json({"titleId": PS4_ID, "titleName": "Kartenspiel", "localizedParameters": {}})
        vorher = Path(self.json).read_bytes()
        gui = _gui(antwort=True)
        self.assertTrue(gui._ensure_param_json(self.spiel))
        self.assertEqual([], gui.fragen, "Die PS5-Pflichtfelder gelten fuer ein PS4-Spiel nicht - keine Reparatur.")
        self.assertEqual(vorher, Path(self.json).read_bytes())

    def test_ps5_spiel_wird_weiter_gefragt(self) -> None:
        """Gegenprobe: Ohne param.sfo bleibt der bisherige Weg (param.json anlegen anbieten)."""
        os.remove(self.sfo)
        gui = _gui(antwort=False)
        gui._notify_param_json_problem = mock.Mock()
        self.assertFalse(gui._ensure_param_json(self.spiel))
        self.assertEqual(1, len(gui.fragen))
        gui._notify_param_json_problem.assert_called_once_with(missing=True)

    def test_die_texte_gibt_es_in_allen_fuenf_sprachen(self) -> None:
        for schluessel in ("log.ps4_kenndatei", "log.ps4_kenndatei_befund", "log.ps4_kenndatei_zeile",
                           "log.ps4_param_json_bleibt", "log.ps4_param_json_beiseite", "log.ps4_param_json_beiseite_fehler",
                           "dialog.title.ps4_param_json", "dialog.msg.ps4_param_json_beiseite",
                           "dialog.msg.ps4_kenndatei_fehlerhaft", "validator.ps4_kenndateien_heading",
                           "paramcheck.ps4_sfo_tabelle", "paramcheck.ps4_groesse"):
            with self.subTest(schluessel=schluessel):
                self.assertEqual({"de", "en", "es", "it", "fr"}, set(STRINGS[schluessel]))
                self.assertTrue(all(STRINGS[schluessel].values()))


if __name__ == "__main__":
    unittest.main()
