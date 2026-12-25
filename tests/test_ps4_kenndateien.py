# -*- coding: utf-8 -*-
"""Waechter: Ein PS4-Spiel wird an seiner ``param.sfo`` gemessen - und ein Fehler in der ``param.json`` laesst Aufgabe 8 scheitern.

Anlass (Gesamtpruefung 01.12.2026, zwei Auftraege des Nutzers: "so loesen, wie es zu 100 % richtig ist"):

* **PS4-Spiele.** Fuer einen PS4-Dump (``sce_sys/param.sfo``, keine ``param.json``) bot das Programm an, eine
  **PS5**-``param.json`` anzulegen (Platzhalter fuer die Content-ID, ``applicationCategoryType``), und schrieb sie in den
  Quellordner. Am Quelltext von ShadowMount+ 1.7beta12 gelesen (``sm_gameinfo.c``): ``param.json``, **sonst**
  ``param.sfo``; liegt eine ``param.json`` da, gilt nur sie - ist sie unbrauchbar, erkennt der Loader das Spiel nicht.
  Daraus folgte am Mittag "ein PS4-Spiel braucht keine param.json" - **an der Konsole widerlegt** (01.12.2026 abends,
  FW 12.00, CUSA46987, je frisch angemeldet): Das Abbild nur mit ``param.sfo`` wird erkannt, der Start bricht aber mit
  ``sceNpTrophyVshPromote ... 0x80551618`` ab; dasselbe Abbild mit ``param.json`` startet. Die Regel hier: Die
  ``param.json`` muss da sein und dieselbe Title-ID nennen; das Programm legt sie aus der ``param.sfo`` an (im Zuschnitt
  von PS4 FFPFSC), ergaenzt die eigene des Spiels oder ersetzt eine unbrauchbare.
* **Aufgabe 8.** Ein Fehler in der ``param.json`` stand als Hinweis unter einer bestandenen Pruefung, obwohl die Aufgaben
  1 bis 6 denselben Dump mit genau diesem Befund nicht bauen.

Kein Test oeffnet ein Fenster oder geht ins Netz.
"""
from __future__ import annotations

import json
import os
import shutil
import stat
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


#: Die ``param.json``, die ein PS4-Spiel zum Starten braucht - hier die knappe Fassung mit der Kennung der ``param.sfo``.
PS4_PARAM = {"titleId": PS4_ID, "titleName": "Kartenspiel"}


class _Spielordner(unittest.TestCase):
    """Ein PS4-Dump, wie er startet: ``eboot.bin`` mit PS4-SDK (PS5-SDK 0), ``sce_sys/param.sfo`` und ``param.json``.

    ``_ohne_json()`` nimmt die ``param.json`` weg - so kommt ein Dump vom Dumper, und so wird er erkannt, aber nicht
    gestartet (an der Konsole gemessen am 01.12.2026).
    """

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
        self._json(PS4_PARAM)

    @staticmethod
    def _schreiben(pfad: str, daten: bytes) -> None:
        os.makedirs(os.path.dirname(pfad), exist_ok=True)
        with open(pfad, "wb") as datei:
            datei.write(daten)

    def _json(self, inhalt) -> None:
        roh = inhalt if isinstance(inhalt, bytes) else json.dumps(inhalt).encode("utf-8")
        self._schreiben(self.json, roh)

    def _ohne_json(self) -> None:
        if os.path.lexists(self.json):
            os.remove(self.json)


class Ps4PruefungTests(_Spielordner):
    """``param_check.pruefe_ps4``: was der Loader mit ``param.sfo`` und einer ``param.json`` daneben tut."""

    def test_param_sfo_mit_passender_param_json_ist_in_ordnung(self) -> None:
        self.assertTrue(bp.ps4_titel(self.spiel))
        befund = pc.pruefe_ps4(self.spiel)
        self.assertTrue(befund.ok, befund.als_text())
        self.assertEqual("ps4", befund.art)
        self.assertEqual(PS4_ID, befund.info["titleId"])
        self.assertEqual([], befund.hinweise)
        self.assertFalse(befund.json_stoert or befund.json_fehlt or befund.sfo_fehlerhaft)
        self.assertEqual("", befund.json_abhilfe)
        self.assertIn(PS4_ID, befund.zusammenfassung())

    def test_ohne_param_json_ist_es_ein_fehler(self) -> None:
        """An der Konsole gemessen (01.12.2026): nur ``param.sfo`` - erkannt, aber der Start bricht mit 0x80551618 ab.

        Am Mittag desselben Tages galt hier "ein PS4-Spiel braucht keine param.json" (weil ShadowMount+ es seit
        1.7beta8 an der ``param.sfo`` erkennt). Das Abbild ohne sie startete nicht, dasselbe mit ihr schon.
        """
        self._ohne_json()
        self.assertTrue(bp.ps4_titel(self.spiel), "PS4 bleibt PS4 - die Erkennung haengt nicht an der param.json.")
        befund = pc.pruefe_ps4(self.spiel)
        self.assertFalse(befund.ok)
        self.assertTrue(befund.json_fehlt)
        self.assertFalse(befund.json_stoert, "Es gibt keine Datei, die stoeren koennte.")
        self.assertFalse(befund.sfo_fehlerhaft)
        self.assertEqual(pc.ABHILFE_ANLEGEN, befund.json_abhilfe)
        self.assertEqual([pc.MELDUNGEN["ps4_json_fehlt"]], befund.fehler)
        self.assertIn("0x80551618", befund.fehler[0])
        self.assertEqual(PS4_ID, befund.info["titleId"])
        # Traegt die param.sfo nicht, gibt es nichts, woraus sich die Datei anlegen liesse.
        self._schreiben(self.sfo, sfo_bauen({"TITLE": "Ohne Kennung"}))
        befund = pc.pruefe_ps4(self.spiel)
        self.assertTrue(befund.sfo_fehlerhaft and befund.json_fehlt)
        self.assertEqual("", befund.json_abhilfe)
        self.assertEqual(2, len(befund.fehler), befund.fehler)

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

    def test_param_json_mit_derselben_kennung_ist_in_ordnung(self) -> None:
        """Auch die knappe Fassung (zwei, drei Felder) - die PS5-Pflichtfelder gelten hier nicht. Kein Hinweis mehr: Die
        Datei ist nicht "unnoetig", sie wird zum Starten gebraucht."""
        for inhalt in ({"titleId": PS4_ID, "titleName": "Kartenspiel"},
                       {"title_id": PS4_ID},
                       {"titleId": "", "title_id": PS4_ID},
                       dict(PS5_PARAM, titleId=PS4_ID, contentId="UP0000-%s_00-TESTSPIEL0000000" % PS4_ID)):
            with self.subTest(inhalt=sorted(inhalt)):
                self._json(inhalt)
                befund = pc.pruefe_ps4(self.spiel)
                self.assertTrue(befund.ok, befund.als_text())
                self.assertEqual([], befund.hinweise)
                self.assertFalse(befund.json_stoert)
                self.assertEqual("", befund.json_abhilfe)
        self.assertNotIn("ps4_json_hinweis", pc.MELDUNGEN)

    def test_unbrauchbare_param_json_ist_ein_fehler_an_der_json(self) -> None:
        """Der Loader liest die param.json zuerst und faellt nicht auf die param.sfo zurueck."""
        faelle = {
            "kein JSON": (b"{ das ist kein json", "ps4_json_unlesbar"),
            "BOM": (b"\xef\xbb\xbf" + json.dumps({"titleId": PS4_ID}).encode(), "ps4_json_unlesbar"),
            "Liste": (b"[1, 2]", "ps4_json_unlesbar"),
            "ohne Kennung": ({"titleName": "Kartenspiel"}, "ps4_json_ohne_title_id"),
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
        """``resolve_game_param`` nimmt nur eine regulaere Datei - sonst die param.sfo. Das Spiel gilt dann als eines
        ohne ``param.json``: erkannt, aber nicht startbar."""
        self._ohne_json()
        os.makedirs(self.json)
        befund = pc.pruefe_ps4(self.spiel)
        self.assertTrue(befund.json_fehlt)
        self.assertEqual([pc.MELDUNGEN["ps4_json_fehlt"]], befund.fehler)
        # Anlegen scheitert an dem Ordner - dann bietet der Befund es gar nicht erst an (Gegenpruefung, A-2).
        self.assertEqual("", befund.json_abhilfe)
        with self.assertRaises(OSError):
            pc.ps4_param_json_ergaenzen(self.spiel)
        self.assertTrue(os.path.isdir(self.json), "Der Ordner bleibt, wie er war.")
        os.rmdir(self.json)
        self.assertEqual(pc.ABHILFE_ANLEGEN, pc.pruefe_ps4(self.spiel).json_abhilfe, "Gegenprobe: ohne ihn geht es.")

    def test_die_saetze_gibt_es_in_allen_fuenf_sprachen(self) -> None:
        for kennung in (k for k in pc.MELDUNGEN if k.startswith("ps4_")):
            with self.subTest(kennung=kennung):
                eintrag = STRINGS["paramcheck." + kennung]
                self.assertEqual({"de", "en", "es", "it", "fr"}, set(eintrag))
                self.assertEqual(pc.MELDUNGEN[kennung], eintrag["de"])
        befund = pc.pruefe_ps4(self.spiel, texte={k: STRINGS["paramcheck." + k]["en"] for k in pc.MELDUNGEN})
        self.assertEqual("param.sfo and param.json OK (PS4 game %s)" % PS4_ID, befund.zusammenfassung())
        self._ohne_json()
        befund = pc.pruefe_ps4(self.spiel, texte={k: STRINGS["paramcheck." + k]["en"] for k in pc.MELDUNGEN})
        self.assertTrue(befund.zusammenfassung().startswith("Metadata files (PS4 game): "), befund.zusammenfassung())
        for sprache in ("de", "en", "es", "it", "fr"):
            self.assertIn("0x80551618", STRINGS["paramcheck.ps4_json_fehlt"][sprache])


#: Die eigene ``param.json`` eines neueren PS4-Spiels, wie sie im Paket steckt: nur ``gameIntent``, keine ``titleId``
#: (so gemessen am 01.12.2026 an einem Paket mit SDK 11.00).
SPIEL_PARAM = b'{"gameIntent": {"permittedIntents": [{"intentType": "joinSession"}]}}'


class ErgaenzenTests(_Spielordner):
    """``param_check.ps4_param_json_ergaenzt``: die eigene param.json eines PS4-Spiels bekommt, was der Loader darin sucht.

    Anlass (01.12.2026): Aus einem PS4-Paket entpackt, trug der Dump-Ordner die ``param.json`` des Spiels - nur
    ``gameIntent``. Der Loader liest sie vor der ``param.sfo`` und findet keine ``titleId``; Aufgabe 8 liess den Ordner
    durchfallen, den Aufgabe 6 eben erzeugt hatte, und der Bau bot nur an, die Datei beiseitezulegen. PS4 FFPFSC ergaenzt
    sie beim Abbildbau - das Programm tut jetzt dasselbe, mit denselben Bytes.
    """

    def test_die_eigene_datei_des_spiels_ist_ergaenzbar_und_danach_in_ordnung(self) -> None:
        self._json(SPIEL_PARAM)
        vorher = pc.pruefe_ps4(self.spiel)
        self.assertFalse(vorher.ok)
        self.assertTrue(vorher.json_stoert)
        self.assertEqual(pc.ABHILFE_ERGAENZEN, vorher.json_abhilfe)
        self.assertEqual([pc.MELDUNGEN["ps4_json_ohne_title_id"]], vorher.fehler)
        self.assertNotIn("None", vorher.fehler[0], "Eine fehlende Kennung ist kein Wert, den man zeigen koennte.")

        self.assertEqual("param.json.alt", pc.ps4_param_json_ergaenzen(self.spiel))
        self.assertEqual(SPIEL_PARAM, Path(self.json + ".alt").read_bytes())
        self.assertEqual(["icon0.png", "param.json", "param.json.alt", "param.sfo"], sorted(os.listdir(self.sce)))
        neu = json.loads(Path(self.json).read_text(encoding="utf-8"))
        self.assertEqual({"permittedIntents": [{"intentType": "joinSession"}]}, neu["gameIntent"])
        self.assertEqual(PS4_ID, neu["titleId"])
        self.assertEqual("Kartenspiel", neu["titleName"])
        self.assertEqual({"defaultLanguage": "en-US", "en-US": {"titleName": "Kartenspiel"}}, neu["localizedParameters"])
        nachher = pc.pruefe_ps4(self.spiel)
        self.assertTrue(nachher.ok, nachher.als_text())
        self.assertFalse(nachher.json_stoert)
        self.assertEqual("", nachher.json_abhilfe, "Ein zweites Mal gibt es nichts zu tun.")

    #: Inhalt der param.json (``None`` = sie fehlt) -> die Abhilfe, die der Befund nennt.
    _ABHILFEN = {
        "fehlt": (None, pc.ABHILFE_ANLEGEN),
        "nur gameIntent": (SPIEL_PARAM, pc.ABHILFE_ERGAENZEN),
        "Kennung als Zahl": ({"titleId": 17678}, pc.ABHILFE_ERGAENZEN),
        "Kennung klein": ({"titleId": "cusa17678"}, pc.ABHILFE_ERGAENZEN),
        "Kennung null": ({"titleId": None}, pc.ABHILFE_ERGAENZEN),
        "andere Kennung": ({"titleId": "CUSA00001"}, pc.ABHILFE_ERSETZEN),
        "kein JSON": (b"{ kaputt", pc.ABHILFE_ERSETZEN),
        "BOM": (b"\xef\xbb\xbf" + SPIEL_PARAM, pc.ABHILFE_ERSETZEN),
        "Liste": (b"[1, 2]", pc.ABHILFE_ERSETZEN),
        "leer": (b"", pc.ABHILFE_ERSETZEN),
        "dieselbe Kennung": ({"titleId": PS4_ID}, ""),
    }

    def test_der_befund_nennt_die_abhilfe(self) -> None:
        for name, (inhalt, erwartet) in self._ABHILFEN.items():
            with self.subTest(fall=name):
                self._ohne_json() if inhalt is None else self._json(inhalt)
                befund = pc.pruefe_ps4(self.spiel)
                self.assertEqual(erwartet, befund.json_abhilfe)
                self.assertEqual(not erwartet, befund.ok)
                self.assertEqual(inhalt is None, befund.json_fehlt)
                self.assertEqual(bool(erwartet) and inhalt is not None, befund.json_stoert)
        # Ohne tragende param.sfo gibt es nichts, woraus die Datei entstehen koennte - dann auch keine Abhilfe.
        self._schreiben(self.sfo, sfo_bauen({"TITLE": "Ohne Kennung"}))
        for name, (inhalt, _erwartet) in self._ABHILFEN.items():
            with self.subTest(fall=name, sfo="abgewiesen"):
                self._ohne_json() if inhalt is None else self._json(inhalt)
                befund = pc.pruefe_ps4(self.spiel)
                self.assertTrue(befund.sfo_fehlerhaft)
                self.assertEqual("", befund.json_abhilfe)

    def test_ergaenzen_wird_nur_genannt_wenn_es_auch_geht(self) -> None:
        """Gegenpruefung, A-1: ``laden`` nimmt ``NaN`` und tiefe Schachtelung an; wieder geschrieben wird als strenges JSON
        und hoechstens 1 MiB gross - sonst frage das Programm "ergaenzen?" und melde auf "Ja" einen Fehler."""
        faelle = {
            "NaN": b'{"gameIntent": 1, "x": NaN}',
            "tief": b'{"gameIntent": ' + b"[" * 1500 + b"]" * 1500 + b"}",
        }
        for name, roh in faelle.items():
            with self.subTest(fall=name):
                self._json(roh)
                befund = pc.pruefe_ps4(self.spiel)
                self.assertEqual(pc.ABHILFE_ERSETZEN, befund.json_abhilfe)
                sicherung = pc.ps4_param_json_richten(self.spiel, befund.json_abhilfe)
                self.assertEqual("param.json.alt", sicherung)
                self.assertTrue(pc.pruefe_ps4(self.spiel).ok)
                self.assertEqual(roh, Path(self.json + ".alt").read_bytes())
                os.remove(self.json + ".alt")
        self._json(SPIEL_PARAM)
        self.assertEqual(pc.ABHILFE_ERGAENZEN, pc.pruefe_ps4(self.spiel).json_abhilfe, "Gegenprobe: die normale Datei.")

    def test_jede_abhilfe_bringt_die_datei_in_ordnung(self) -> None:
        """``ps4_param_json_richten`` tut, was der Befund nennt - danach ist der Befund ohne Fehler."""
        sfo = Path(self.sfo).read_bytes()
        frisch = pc.ps4_param_json_ergaenzt(None, sfo)
        for name, (inhalt, abhilfe) in self._ABHILFEN.items():
            if not abhilfe:
                continue
            with self.subTest(fall=name):
                for rest in os.listdir(self.sce):
                    if rest.startswith("param.json"):
                        os.remove(os.path.join(self.sce, rest))
                if inhalt is not None:
                    self._json(inhalt)
                vorher = None if inhalt is None else Path(self.json).read_bytes()
                sicherung = pc.ps4_param_json_richten(self.spiel, abhilfe)
                nachher = pc.pruefe_ps4(self.spiel)
                self.assertTrue(nachher.ok, nachher.als_text())
                if abhilfe == pc.ABHILFE_ANLEGEN:
                    self.assertEqual("", sicherung, "Wo nichts war, gibt es nichts zu sichern.")
                    self.assertEqual(["icon0.png", "param.json", "param.sfo"], sorted(os.listdir(self.sce)))
                    self.assertEqual(frisch, Path(self.json).read_bytes())
                else:
                    self.assertEqual("param.json.alt", sicherung)
                    self.assertEqual(vorher, Path(self.json + ".alt").read_bytes(), "Die bisherige Datei bleibt.")
                    self.assertEqual(["icon0.png", "param.json", "param.json.alt", "param.sfo"],
                                     sorted(os.listdir(self.sce)))
                if abhilfe == pc.ABHILFE_ERSETZEN:
                    self.assertEqual(frisch, Path(self.json).read_bytes(), "Ersetzt heisst: neu aus der param.sfo.")
        with self.assertRaises(ValueError):
            pc.ps4_param_json_richten(self.spiel, "wegwerfen")

    def test_angelegt_wird_im_zuschnitt_des_ps4_werkzeugs_nicht_als_ps5_datei(self) -> None:
        """Bis zum 01.12.2026 legte das Programm fuer ein PS4-Spiel eine PS5-``param.json`` an - mit Platzhalter fuer
        die Content-ID und ``applicationCategoryType``. Die neue traegt nur, was aus der ``param.sfo`` kommt."""
        self._ohne_json()
        self.assertEqual("", pc.ps4_param_json_ergaenzen(self.spiel))
        neu = json.loads(Path(self.json).read_text(encoding="utf-8"))
        self.assertEqual({"localizedParameters": {"defaultLanguage": "en-US", "en-US": {"titleName": "Kartenspiel"}},
                          "titleId": PS4_ID, "titleName": "Kartenspiel"}, neu)
        self.assertFalse({"contentId", "applicationCategoryType", "contentVersion"} & set(neu))

    def test_scheitert_das_ersetzen_liegt_die_bisherige_datei_wieder_an_ihrem_platz(self) -> None:
        self._json(b"{ kaputt")
        vorher = sorted(os.listdir(self.sce))
        echt = os.replace

        def kein_schreiben(quelle, ziel, *weitere, **benannt):
            if str(ziel).endswith("param.json"):
                raise OSError("Datentraeger voll")
            return echt(quelle, ziel, *weitere, **benannt)

        with mock.patch.object(pc.os, "replace", side_effect=kein_schreiben):
            with self.assertRaises(OSError):
                pc.ps4_param_json_ersetzen(self.spiel)
        self.assertEqual(vorher, sorted(os.listdir(self.sce)), "weder .teil noch .alt - die alte Datei liegt wieder da")
        self.assertEqual(b"{ kaputt", Path(self.json).read_bytes())
        # Traegt die param.sfo nicht, wird gar nichts angefasst.
        self._schreiben(self.sfo, b"kein sfo")
        with self.assertRaises(ValueError):
            pc.ps4_param_json_ersetzen(self.spiel)
        self.assertEqual(b"{ kaputt", Path(self.json).read_bytes())
        self.assertEqual(vorher, sorted(os.listdir(self.sce)))

    def test_null_steht_als_null_in_der_meldung(self) -> None:
        self._json({"titleId": None})
        zeile = pc.pruefe_ps4(self.spiel).fehler[0]
        self.assertIn("(null)", zeile)
        self.assertNotIn("None", zeile)

    def test_dieselben_bytes_wie_ps4_ffpfsc(self) -> None:
        """Ordner und Abbild desselben Spiels sollen dieselbe param.json tragen - gehalten gegen ``build_param_json``."""
        import importlib.util
        pfade = sorted(PROJEKT.glob("PS4FFPFSC-*/ps4ffpsc/sfo.py"))
        self.assertTrue(pfade, "PS4 FFPFSC liegt nicht mehr im Projekt - dieser Vergleich maesse sonst nichts.")
        spec = importlib.util.spec_from_file_location("ps4ffpsc_sfo_im_test", pfade[-1])
        werkzeug = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(werkzeug)
        self.assertEqual(werkzeug.SFO_TITLE_LOCALES, pc.SFO_TITEL_SPRACHEN)
        sfos = [
            {"TITLE": "Kartenspiel", "TITLE_ID": PS4_ID},
            {"TITLE": "  Spiel mit Rand  ", "TITLE_ID": PS4_ID, "TITLE_00": "ゲーム", "TITLE_04": "Kartenspiel™",
             "TITLE_29": " Permainan "},
            {"TITLE_01": "English Only", "TITLE_ID": PS4_ID, "TITLE_04": "   "},
            {"TITLE_00": "ゲーム", "TITLE_01": "Game", "TITLE_02": "Jeu", "TITLE_ID": PS4_ID},   # ohne TITLE: der englische
            {"TITLE_07": "Só português", "TITLE_ID": PS4_ID, "CONTENT_ID": "EP0000-CUSA17678_00-KARTENSPIEL00000"},
            {"TITLE_ID": PS4_ID, "CONTENT_ID": "EP0000-CUSA17678_00-KARTENSPIEL00000"},
            {"TITLE_ID": PS4_ID},
            {"TITLE": "Mit Schaltern", "TITLE_ID": PS4_ID, "USER_DEFINED_PARAM_1": 3, "USER_DEFINED_PARAM_2": 0,
             "USER_DEFINED_PARAM_3": 0xFFFFFFFF, "USER_DEFINED_PARAM_4": 0x7FFFFFFF, "USER_DEFINED_PARAM_5": 9},
        ]
        jsons = [
            None,                                   # keine param.json: das Werkzeug legt eine an - dieselbe
            SPIEL_PARAM,
            {},
            {"titleId": "cusa17678", "title_id": "CUSA00001", "titleName": "Alt"},
            {"localizedParameters": "kein Objekt", "z": 1, "a": [3, 1, 2]},
            {"localizedParameters": {"defaultLanguage": "de-DE", "de-DE": {"titleName": "Alt", "x": 1}}},
            {"localizedParameters": {"defaultLanguage": "de-DE", "en-US": "kein Objekt", "ja-JP": 5}},
            {"localizedParameters": {"defaultLanguage": 7, "fr-FR": {"titleName": "Jeu"}}, "userDefinedParam1": 99,
             "userDefinedParam2": 5},
            {"gameIntent": {"permittedIntents": []}, "Umlaut": "äöü ß €", "tief": {"b": {"a": None, "c": True}}},
        ]
        verglichen = 0
        for werte in sfos:
            roh_sfo = sfo_bauen(werte)
            gelesen = werkzeug.parse_sfo_bytes(roh_sfo)
            for inhalt in jsons:
                roh_json = (inhalt if inhalt is None or isinstance(inhalt, bytes)
                            else json.dumps(inhalt, ensure_ascii=False).encode("utf-8"))
                with self.subTest(sfo=sorted(werte), json=(roh_json or b"<keine>")[:60]):
                    erwartet = werkzeug.build_param_json(gelesen["TITLE_ID"], werkzeug.choose_title(gelesen), roh_json,
                                                         gelesen)
                    self.assertEqual(erwartet, pc.ps4_param_json_ergaenzt(roh_json, roh_sfo))
                    werkzeug.validate_shadowmount_param_json(erwartet, PS4_ID)
                    verglichen += 1
        self.assertEqual(len(sfos) * len(jsons), verglichen)

    def test_sprachen_spiegelwerte_und_vorhandene_angaben(self) -> None:
        """Dasselbe ohne das Werkzeug, an festen Erwartungen - damit der Vergleich oben nicht der einzige Zeuge ist."""
        roh_sfo = sfo_bauen({"TITLE": "Kartenspiel", "TITLE_ID": PS4_ID, "TITLE_01": "Card Game",
                             "TITLE_04": "Kartenspiel DE", "USER_DEFINED_PARAM_1": 3, "USER_DEFINED_PARAM_2": 0,
                             "USER_DEFINED_PARAM_3": 0xFFFFFFFF})
        roh_json = json.dumps({"gameIntent": {"x": 1}, "titleId": "cusa", "localizedParameters": {
            "defaultLanguage": "de-DE", "de-DE": {"titleName": "Alt", "sonst": 1},
            "fr-FR": {"titleName": "Jeu"}}}).encode("utf-8")
        roh_neu = pc.ps4_param_json_ergaenzt(roh_json, roh_sfo)
        neu = json.loads(roh_neu)
        self.assertEqual({"x": 1}, neu["gameIntent"])
        self.assertEqual(PS4_ID, neu["titleId"])
        self.assertEqual("Kartenspiel", neu["titleName"])
        self.assertEqual({"defaultLanguage": "de-DE", "de-DE": {"titleName": "Kartenspiel DE", "sonst": 1},
                          "en-US": {"titleName": "Card Game"}, "fr-FR": {"titleName": "Jeu"}},
                         neu["localizedParameters"])
        self.assertEqual(3, neu["userDefinedParam1"])
        self.assertNotIn("userDefinedParam2", neu, "Eine 0 wird nicht gespiegelt.")
        self.assertEqual(-1, neu["userDefinedParam3"], "Zahlen der param.sfo tragen ein Vorzeichen.")
        self.assertEqual(sorted(neu), list(neu), "Die Schluessel stehen sortiert in der Datei.")
        self.assertTrue(roh_neu.startswith(b'{\n  "gameIntent"'), "zwei Leerzeichen Einzug, kein BOM")
        self.assertTrue(roh_neu.endswith(b"}\n"))
        # Ohne TITLE: der englische Titel - auch wenn eine fruehere Sprache einen traegt (Gegenpruefung, T-1); ohne
        # jeden Titel: die Content-ID.
        ohne = json.loads(pc.ps4_param_json_ergaenzt(b"{}", sfo_bauen({"TITLE_ID": PS4_ID, "TITLE_01": " Card Game "})))
        self.assertEqual("Card Game", ohne["titleName"])
        ohne = json.loads(pc.ps4_param_json_ergaenzt(
            b"{}", sfo_bauen({"TITLE_ID": PS4_ID, "TITLE_00": "ゲーム", "TITLE_01": "Game", "TITLE_02": "Jeu"})))
        self.assertEqual("Game", ohne["titleName"])
        self.assertEqual({"titleName": "ゲーム"}, ohne["localizedParameters"]["ja-JP"])
        ohne = json.loads(pc.ps4_param_json_ergaenzt(b"{}", sfo_bauen({"TITLE_ID": PS4_ID, "TITLE_00": "ゲーム",
                                                                       "TITLE_02": "Jeu"})))
        self.assertEqual("ゲーム", ohne["titleName"], "Ohne englischen Titel: die erste Sprache, die einen traegt.")
        self.assertEqual({"titleName": "ゲーム"}, ohne["localizedParameters"]["en-US"])
        ohne = json.loads(pc.ps4_param_json_ergaenzt(b"{}", sfo_bauen({"TITLE_ID": PS4_ID, "CONTENT_ID": "EP0000-X"})))
        self.assertEqual("EP0000-X", ohne["titleName"])
        self.assertEqual({"defaultLanguage": "en-US", "en-US": {"titleName": "EP0000-X"}}, ohne["localizedParameters"])

    def test_was_sich_nicht_ergaenzen_laesst_wird_abgewiesen(self) -> None:
        sfo = Path(self.sfo).read_bytes()
        faelle = {
            "BOM": (b"\xef\xbb\xbf" + SPIEL_PARAM, sfo),
            "Liste": (b"[1]", sfo),
            "kein JSON": (b"{ kaputt", sfo),
            "kein UTF-8": (b'{"a": "\xff"}', sfo),
            "NaN": (b'{"a": NaN}', sfo),
            "param.sfo ohne Kennung": (SPIEL_PARAM, sfo_bauen({"TITLE": "x"})),
            "keine param.sfo": (SPIEL_PARAM, b"kein sfo"),
        }
        for name, (roh_json, roh_sfo) in faelle.items():
            with self.subTest(fall=name):
                with self.assertRaises(ValueError):
                    pc.ps4_param_json_ergaenzt(roh_json, roh_sfo)
        self.assertTrue(pc.ps4_param_json_ergaenzt(SPIEL_PARAM, sfo), "Gegenprobe: Dieselben Eingaben ohne Makel gehen.")

    def test_ein_ergebnis_ueber_der_grenze_des_loaders_wird_nicht_geschrieben(self) -> None:
        """Gegenpruefung, A-2: Der Einzug blaeht eine dicht geschriebene Datei auf - 300 KB wurden zu ueber 1 MiB."""
        dicht = b'{"gameIntent":[' + b",".join([b"0"] * 150000) + b"]}"
        self.assertLess(len(dicht), pc.LOADER_MAX_KENNDATEI // 3)
        self._json(dicht)
        self.assertEqual(pc.ABHILFE_ERSETZEN, pc.pruefe_ps4(self.spiel).json_abhilfe,
                         "Der Befund rechnet das Ergaenzen probehalber - und nennt dann gleich die Abhilfe, die geht.")
        with self.assertRaises(ValueError):
            pc.ps4_param_json_ergaenzt(dicht, Path(self.sfo).read_bytes())
        with self.assertRaises(ValueError):
            pc.ps4_param_json_ergaenzen(self.spiel)
        self.assertEqual(dicht, Path(self.json).read_bytes())
        self.assertEqual(["icon0.png", "param.json", "param.sfo"], sorted(os.listdir(self.sce)))
        # Gegenprobe: knapp darunter geht es, und das Ergebnis liest der Loader.
        klein = b'{"gameIntent":[' + b",".join([b"0"] * 1000) + b"]}"
        self.assertLessEqual(len(pc.ps4_param_json_ergaenzt(klein, Path(self.sfo).read_bytes())), pc.LOADER_MAX_KENNDATEI)

    def test_eine_kenndatei_ueber_der_grenze_des_loaders_wird_nicht_angefasst(self) -> None:
        # Gueltiges JSON, nur zu gross (Leerraum am Ende): Bis zur Grenze gelesen, waere es noch immer lesbar - der Loader
        # nimmt die Datei aber ihrer Groesse wegen nicht, und eine ergaenzte Fassung waere noch groesser.
        gross = SPIEL_PARAM + b" " * pc.LOADER_MAX_KENNDATEI
        self._json(gross)
        self.assertEqual(pc.ABHILFE_ERSETZEN, pc.pruefe_ps4(self.spiel).json_abhilfe,
                         "Aus einer Datei, die der Loader nicht liest, wird nichts uebernommen.")
        with self.assertRaises(ValueError):
            pc.ps4_param_json_ergaenzen(self.spiel)
        self.assertEqual(len(gross), os.path.getsize(self.json))
        self.assertEqual(["icon0.png", "param.json", "param.sfo"], sorted(os.listdir(self.sce)))

    def test_scheitert_das_schreiben_bleibt_alles_wie_es_war(self) -> None:
        """Weder eine halbe Datei noch eine Sicherung ohne Anlass darf liegen bleiben - beides landete im Abbild."""
        self._json(SPIEL_PARAM)
        vorher = sorted(os.listdir(self.sce))
        echt = os.replace

        def nur_die_sicherung(quelle, ziel, *weitere, **benannt):
            if str(ziel).endswith("param.json"):
                raise OSError("Datentraeger voll")
            return echt(quelle, ziel, *weitere, **benannt)

        with mock.patch.object(pc.os, "replace", side_effect=nur_die_sicherung) as ersetzen:
            with self.assertRaises(OSError):
                pc.ps4_param_json_ergaenzen(self.spiel)
        self.assertEqual(2, ersetzen.call_count, "Sicherung angelegt, dann am Schreiben gescheitert.")
        self.assertEqual(vorher, sorted(os.listdir(self.sce)))
        self.assertEqual(SPIEL_PARAM, Path(self.json).read_bytes())

        # Gegenpruefung, A-1: Die Sicherung einer schreibgeschuetzten param.json traegt deren Schreibschutz mit - ein
        # blosses Loeschen liess sie liegen, und sie waere im Abbild gelandet.
        os.chmod(self.json, stat.S_IREAD)
        self.addCleanup(lambda: os.path.exists(self.json) and os.chmod(self.json, stat.S_IREAD | stat.S_IWRITE))
        with mock.patch.object(pc.os, "replace", side_effect=nur_die_sicherung):
            with self.assertRaises(OSError):
                pc.ps4_param_json_ergaenzen(self.spiel)
        self.assertEqual(vorher, sorted(os.listdir(self.sce)))
        self.assertEqual(SPIEL_PARAM, Path(self.json).read_bytes())

    def test_eine_schreibgeschuetzte_param_json_wird_trotzdem_ergaenzt(self) -> None:
        """Etwa die Kopie von einem Datentraeger: Unter Windows laesst sich eine solche Datei nicht einfach ersetzen."""
        self._json(SPIEL_PARAM)
        os.chmod(self.json, stat.S_IREAD)

        def schreibbar_machen() -> None:
            for name in os.listdir(self.sce):
                os.chmod(os.path.join(self.sce, name), stat.S_IREAD | stat.S_IWRITE)

        self.addCleanup(schreibbar_machen)
        self.assertEqual("param.json.alt", pc.ps4_param_json_ergaenzen(self.spiel))
        self.assertEqual(PS4_ID, json.loads(Path(self.json).read_bytes())["titleId"])
        self.assertEqual(SPIEL_PARAM, Path(self.json + ".alt").read_bytes())
        self.assertTrue(pc.pruefe_ps4(self.spiel).ok)

    def test_scheitert_auch_der_zweite_versuch_bleibt_der_schreibschutz(self) -> None:
        """Gegenpruefung, R2-1: schreibgeschuetzt UND geoeffnet - dann blieb die Datei unergaenzt, aber ohne Schreibschutz."""
        self._json(SPIEL_PARAM)
        os.chmod(self.json, stat.S_IREAD)
        self.addCleanup(lambda: os.path.exists(self.json) and os.chmod(self.json, stat.S_IREAD | stat.S_IWRITE))
        vorher = sorted(os.listdir(self.sce))
        echt = os.replace

        def gesperrt(quelle, ziel, *weitere, **benannt):
            if str(ziel).endswith("param.json"):
                raise PermissionError("von einem anderen Prozess verwendet")
            return echt(quelle, ziel, *weitere, **benannt)

        with mock.patch.object(pc.os, "replace", side_effect=gesperrt) as ersetzen:
            with self.assertRaises(PermissionError):
                pc.ps4_param_json_ergaenzen(self.spiel)
        self.assertEqual(3, ersetzen.call_count, "Sicherung, erster Versuch, zweiter Versuch ohne Schreibschutz.")
        self.assertFalse(os.access(self.json, os.W_OK), "Die Datei ist nicht ergaenzt - dann bleibt sie, wie sie war.")
        self.assertEqual(vorher, sorted(os.listdir(self.sce)))
        self.assertEqual(SPIEL_PARAM, Path(self.json).read_bytes())

    def test_ist_die_datei_nicht_schreibgeschuetzt_bleibt_ein_zugriffsfehler_ein_fehler(self) -> None:
        """Gegenprobe: Der Schreibschutz wird nur genommen, wo er der Grund ist - sonst bleibt alles, wie es war."""
        self._json(SPIEL_PARAM)
        vorher = sorted(os.listdir(self.sce))
        echt = os.replace

        def gesperrt(quelle, ziel, *weitere, **benannt):
            if str(ziel).endswith("param.json"):
                raise PermissionError("von einem anderen Prozess verwendet")
            return echt(quelle, ziel, *weitere, **benannt)

        with mock.patch.object(pc.os, "replace", side_effect=gesperrt) as ersetzen:
            with self.assertRaises(PermissionError):
                pc.ps4_param_json_ergaenzen(self.spiel)
        self.assertEqual(2, ersetzen.call_count,
                         "Sicherung, ein Versuch - kein zweiter, wenn die Datei gar nicht schreibgeschuetzt ist.")
        self.assertEqual(vorher, sorted(os.listdir(self.sce)))
        self.assertEqual(SPIEL_PARAM, Path(self.json).read_bytes())

    def test_eine_vorhandene_sicherung_wird_nie_ueberschrieben(self) -> None:
        self._json(SPIEL_PARAM)
        self._schreiben(self.json + ".alt", b"frueher")
        self._schreiben(self.json + ".alt2", b"noch frueher")
        self.assertEqual(self.json + ".alt3", pc.ps4_param_json_sicherungspfad(self.spiel))
        self.assertEqual("param.json.alt3", pc.ps4_param_json_ergaenzen(self.spiel))
        self.assertEqual(b"frueher", Path(self.json + ".alt").read_bytes())
        self.assertEqual(b"noch frueher", Path(self.json + ".alt2").read_bytes())
        self.assertEqual(SPIEL_PARAM, Path(self.json + ".alt3").read_bytes())

    def test_ohne_sicherung_fuer_den_frisch_entpackten_ordner(self) -> None:
        self._json(SPIEL_PARAM)
        self.assertEqual("", pc.ps4_param_json_ergaenzen(self.spiel, sicherung=False))
        self.assertEqual(["icon0.png", "param.json", "param.sfo"], sorted(os.listdir(self.sce)))
        self.assertTrue(pc.pruefe_ps4(self.spiel).ok)

    def test_der_sfo_leser_wirft_nicht(self) -> None:
        for roh in (b"", b"kein sfo", b"\x00PSF" + b"\xff" * 16, sfo_bauen({"TITLE_ID": PS4_ID})[:-3],
                    sfo_eintraege([("TITLE", 0x0204, b"x\x00", 4000)])):
            with self.subTest(roh=roh[:24]):
                self.assertEqual({}, pc.sfo_werte(roh))
        self.assertEqual({"A": "x", "B": -1, "C": 7}, pc.sfo_werte(sfo_bauen({"A": "x", "B": 0xFFFFFFFF, "C": 7})))
        doppelt = sfo_eintraege([("TITLE", 0x0204, b"erst\x00", None), ("BIN", 0x0004, b"\x01\x02", None),
                                 ("TITLE", 0x0204, b"zuletzt\x00", None)])
        self.assertEqual({"TITLE": "zuletzt"}, pc.sfo_werte(doppelt), "Der letzte gilt; Binaerfelder bleiben aussen vor.")
        # Gegenpruefung, A-4: Auch ein binaerer Eintrag ist "der letzte" - er verdraengt den frueheren Text.
        verdraengt = sfo_eintraege([("TITLE_00", 0x0204, b"Rand\x00", None), ("TITLE_ID", 0x0204, PS4_ID.encode() + b"\x00", None),
                                    ("TITLE_00", 0x0004, b"\x01\x02", None)])
        self.assertEqual({"TITLE_ID": PS4_ID}, pc.sfo_werte(verdraengt))
        self.assertNotIn("ja-JP", json.loads(pc.ps4_param_json_ergaenzt(b"{}", verdraengt))["localizedParameters"])
        # Gegenpruefung, A-3: Ein Text endet am ersten Nullbyte - kein Nullbyte im Titel, den der Loader abwiese.
        gefuellt = sfo_eintraege([("TITLE", 0x0204, b"Spiel\x00\x00\x00\x00\x00", None),
                                  ("TITLE_ID", 0x0204, PS4_ID.encode() + b"\x00", None)])
        self.assertEqual("Spiel", pc.sfo_werte(gefuellt)["TITLE"])
        self.assertEqual("Spiel", json.loads(pc.ps4_param_json_ergaenzt(b"{}", gefuellt))["titleName"])
        zu_viele = bytearray(sfo_bauen({"A": "x"}))
        zu_viele[16:20] = struct.pack("<I", 0x10000000)
        self.assertEqual({}, pc.sfo_werte(bytes(zu_viele)), "Eine Tabelle, die nicht in die Datei passt, gilt nicht.")
        self.assertEqual([("", None, "")], pc.sfo_paketmaengel(bytes(zu_viele)))

    PAKET = {"TITLE_ID": "CUSA12345", "CONTENT_ID": "UP0000-CUSA12345_00-ABCDEFGH00000000", "APP_VER": "01.14", "VERSION": "01.00"}

    def _maengel(self, **anders) -> "list[tuple]":
        return pc.sfo_paketmaengel(sfo_bauen({k: v for k, v in {**self.PAKET, **anders}.items() if v is not None}))

    def test_was_nicht_in_ein_ps4_paket_darf(self) -> None:
        """Dieselben Regeln wie ``sfo_check`` in Kraken Mount; Dump Forge 0.7.2 baut mit "1.14" ohne Meldung (25.12.2026)."""
        self.assertEqual([], self._maengel())
        for wert in ("1.14", "1.1", "abc", "", "01.140", "01,14", " 01.14", "01.14\n", "٠١.١٤", 114):
            for feld in ("APP_VER", "VERSION"):
                with self.subTest(feld=feld, wert=wert):
                    self.assertEqual([(feld, "01.00")], [(m[0], m[2]) for m in self._maengel(**{feld: wert})])
        for wert in ("cusa12345", "CUSA1234", "CUSA123456", "", 5):
            with self.subTest(title_id=wert):
                self.assertEqual(["TITLE_ID"], [m[0] for m in self._maengel(TITLE_ID=wert)])
        for wert in ("UP0000-CUSA12345_00-abcdefgh00000000", "UP0000-CUSA12345_00-0", "UP0000-CUSA12345-00-ABCDEFGH00000000"):
            with self.subTest(content_id=wert):
                self.assertEqual([("CONTENT_ID", wert)], [m[:2] for m in self._maengel(CONTENT_ID=wert)])

    def test_die_versionen_duerfen_fehlen_die_kennungen_nicht(self) -> None:
        self.assertEqual([], self._maengel(APP_VER=None, VERSION=None))
        self.assertEqual([("TITLE_ID", None), ("CONTENT_ID", None)], [m[:2] for m in self._maengel(TITLE_ID=None, CONTENT_ID=None)])

    def test_title_id_und_content_id_gehoeren_zusammen(self) -> None:
        fremd = "UP0000-CUSA99999_00-ABCDEFGH00000000"
        self.assertEqual([("CONTENT_ID", fremd, self.PAKET["CONTENT_ID"])], self._maengel(CONTENT_ID=fremd))

    def test_mehrere_maengel_stehen_alle_da_und_eine_kaputte_datei_ist_einer(self) -> None:
        self.assertEqual(["APP_VER", "VERSION"], [m[0] for m in self._maengel(APP_VER="1.0", VERSION="1.0")])
        for roh in (b"", b"\x00PSF", b"kein sfo" * 20):
            self.assertEqual([("", None, "")], pc.sfo_paketmaengel(roh))
        daten = bytearray(sfo_bauen(self.PAKET))
        daten[20 + 4:20 + 8] = (1 << 20).to_bytes(4, "little")          # der erste Wert reicht ueber das Dateiende hinaus
        self.assertEqual([("", None, "")], pc.sfo_paketmaengel(bytes(daten)))


class NachbarstellenTests(_Spielordner):
    """Andere Stellen des Programms, die einen Spielordner anfassen, seit ein PS4-Spiel eine ``param.json`` traegt.

    Gegenpruefung 01.12.2026 (B-1, B-2): Das Programm legt fuer ein PS4-Spiel eine ``param.json`` an - sie braucht es
    zum Starten. Stellen, die "``param.json`` da" als "PS5-Spiel" lasen oder die ``param.sfo`` dann gar nicht mehr
    ansahen, mussten nachgezogen werden.
    """

    def test_seite_7_haelt_einen_ps4_ordner_mit_param_json_fuer_ps4(self) -> None:
        from ps5_validator.utils import pkg_plattform as pp
        erg = pp.erkennen([self.spiel])
        self.assertEqual((pp.PS4, pp.ART_DUMP), (erg.plattform, erg.art), "mit param.sfo UND param.json")
        self._ohne_json()
        self.assertEqual(pp.PS4, pp.erkennen([self.spiel]).plattform, "nur mit param.sfo wie bisher")
        # Gegenprobe: Ein PS5-Spiel (PS5-SDK in der eboot.bin) bleibt PS5, auch wenn eine param.sfo daneben liegt.
        self._schreiben(os.path.join(self.spiel, "eboot.bin"), baue_elf(ps5_sdk=0x09000040))
        self._json({"titleId": "PPSA01234"})
        self.assertEqual(pp.PS5, pp.erkennen([self.spiel]).plattform)
        # Und ohne eboot.bin entscheidet die Title-ID, im Zweifel PS5.
        os.remove(os.path.join(self.spiel, "eboot.bin"))
        self._json({"titleId": "PPSA01234"})
        self.assertEqual(pp.PS5, pp.erkennen([self.spiel]).plattform)
        self._json(PS4_PARAM)
        self.assertEqual(pp.PS4, pp.erkennen([self.spiel]).plattform)

    def test_das_ps5_pkg_fenster_nimmt_keinen_ps4_ordner(self) -> None:
        """Dort gilt ``sce_sys/param.json`` als Merkmal eines PS5-Spielordners - ein PS4-Spiel traegt sie jetzt auch."""
        from ps5_validator.utils import ps5_pkg_werkzeug as wz
        self.assertFalse(wz.ordner_ist_spiel(self.spiel), "PS4-Spiel mit param.sfo und param.json")
        ps5 = os.path.join(self.wurzel, "PPSA01234")
        self._schreiben(os.path.join(ps5, "sce_sys", "param.json"), json.dumps(PS5_PARAM).encode("utf-8"))
        self.assertTrue(wz.ordner_ist_spiel(ps5), "PS5-Spiel wie bisher")
        self._schreiben(os.path.join(ps5, "eboot.bin"), baue_elf(ps5_sdk=0x09000040))
        self._schreiben(os.path.join(ps5, "sce_sys", "param.sfo"), sfo_bauen({"TITLE_ID": "PPSA01234"}))
        self.assertTrue(wz.ordner_ist_spiel(ps5), "auch mit einer param.sfo daneben, wenn das SDK PS5 sagt")
        self.assertFalse(wz.ordner_ist_spiel(os.path.join(self.wurzel, "gibt-es-nicht")))

    def test_app_install_weist_einen_ps4_ordner_auch_mit_param_json_ab(self) -> None:
        from ps5_validator.utils import app_install
        angaben, fehler, _hinweise = app_install.pruefen(self.spiel)
        self.assertIsNone(angaben)
        self.assertEqual([app_install.MELDUNGEN["param_sfo_statt_json"]], fehler)
        self._ohne_json()
        angaben, fehler, _hinweise = app_install.pruefen(self.spiel)
        self.assertIsNone(angaben, "wie bisher: nur param.sfo")
        self.assertEqual([app_install.MELDUNGEN["param_sfo_statt_json"]], fehler)
        for sprache in ("de", "en", "es", "it", "fr"):
            self.assertIn("param.sfo", STRINGS["appinstallmod.param_sfo_statt_json"][sprache])
        self.assertEqual(app_install.MELDUNGEN["param_sfo_statt_json"],
                         STRINGS["appinstallmod.param_sfo_statt_json"]["de"])

    def test_die_anzeige_nimmt_bei_einem_ps4_spiel_die_param_sfo(self) -> None:
        """B-2: Mit einer param.json daneben las die Anzeige die param.sfo gar nicht mehr - Fassung, Firmware, Kategorie und
        Content-ID blieben leer, die Region wurde aus der Title-ID geraten."""
        self._schreiben(self.sfo, sfo_bauen({
            "TITLE": "Kartenspiel", "TITLE_ID": PS4_ID, "APP_VER": "01.05", "CATEGORY": "gd",
            "CONTENT_ID": "EP0000-%s_00-KARTENSPIEL00000" % PS4_ID, "SYSTEM_VER": 0x07008000}))
        self._ohne_json()
        nur_sfo = _gui()._read_game_meta(self.spiel, deep_scan=False)
        self.assertEqual("01.05", nur_sfo["version"])
        self.assertEqual("Europa", nur_sfo["region"])
        pc.ps4_param_json_ergaenzen(self.spiel)
        mit_json = _gui()._read_game_meta(self.spiel, deep_scan=False)
        for schluessel in ("title", "title_id", "version", "required_firmware", "region", "category"):
            self.assertEqual(nur_sfo[schluessel], mit_json[schluessel], schluessel)
        # Auch die knappe Datei von PS4 FFPFSC (ohne contentId) aendert nichts.
        self._json({"titleId": PS4_ID, "titleName": "Kartenspiel"})
        knapp = _gui()._read_game_meta(self.spiel, deep_scan=False)
        self.assertEqual((nur_sfo["version"], nur_sfo["region"]), (knapp["version"], knapp["region"]))

    def test_eine_kaputte_param_sfo_neben_der_param_json_kippt_die_anzeige_nicht(self) -> None:
        """Gegenpruefung, P-3: Ein Fehler beim Lesen der param.sfo darf die Angaben der param.json nicht kosten."""
        self._json({"titleId": PS4_ID, "titleName": "Aus der JSON"})
        leser = _gui()._metadatenleser()
        # Eine nicht lesbare param.sfo gibt der Leser leer zurueck - dann gilt die param.json ohnehin. Den abgesicherten
        # Block erreicht erst ein Fehler in der Auswertung selbst.
        leser._meta_aus_sfo = mock.Mock(side_effect=ValueError("Auswertung gescheitert"))
        meta = leser._read_game_meta(self.spiel, deep_scan=False)
        self.assertEqual("Aus der JSON", meta["title"])
        self.assertEqual(PS4_ID, meta["title_id"])
        leser._meta_aus_sfo.assert_called_once()
        self._schreiben(self.sfo, b"kein sfo")
        meta = _gui()._read_game_meta(self.spiel, deep_scan=False)
        self.assertEqual("Aus der JSON", meta["title"])

    def test_ein_ps5_spiel_mit_zufaelliger_ps4_param_sfo_bleibt_bei_der_param_json(self) -> None:
        """Gegenpruefung, P-1: Die param.sfo sagt CUSA, die param.json PPSA - dann gilt die param.json."""
        ordner = os.path.join(self.wurzel, "PPSA01234")
        self._schreiben(os.path.join(ordner, "sce_sys", "param.json"), json.dumps(
            dict(PS5_PARAM, contentVersion="01.20", localizedParameters={
                "defaultLanguage": "en-US", "en-US": {"titleName": "Testspiel"}})).encode("utf-8"))
        self._schreiben(os.path.join(ordner, "sce_sys", "param.sfo"), sfo_bauen({
            "TITLE": "Fremder Titel", "TITLE_ID": PS4_ID, "APP_VER": "09.99"}))
        meta = _gui()._read_game_meta(ordner, deep_scan=False)
        self.assertEqual(("Testspiel", "PPSA01234", "01.20"), (meta["title"], meta["title_id"], meta["version"]))

    def test_die_anzeige_aus_dem_abbild_nimmt_bei_einem_ps4_spiel_die_param_sfo(self) -> None:
        """Gegenpruefung, P-3: derselbe Fall wie im Ordner, ueber den Leser eines exFAT-Abbilds."""
        import types
        sfo = sfo_bauen({"TITLE": "Kartenspiel", "TITLE_ID": PS4_ID, "APP_VER": "01.05", "CATEGORY": "gd",
                         "CONTENT_ID": "EP0000-%s_00-KARTENSPIEL00000" % PS4_ID, "SYSTEM_VER": 0x07008000})
        inhalt = {"sce_sys/param.json": json.dumps({"titleId": PS4_ID, "titleName": "Kartenspiel"}).encode("utf-8"),
                  "sce_sys/param.sfo": sfo}

        class Leser:
            def iter_files(self):
                for pfad in inhalt:
                    yield types.SimpleNamespace(rel_path=pfad, length=len(inhalt[pfad]))

            def read_file(self, eintrag):
                yield inhalt[eintrag.rel_path]

        leser = _gui()._metadatenleser()                 # der Leser, den das Programm sonst auch benutzt
        meta, _bild = leser._extract_meta_from_exfat_reader(Leser())
        self.assertEqual(("01.05", "Europa", "gd"), (meta["version"], meta["region"], meta["category"]))
        self.assertEqual("EP0000-%s_00-KARTENSPIEL00000" % PS4_ID, meta.get("content_id"))
        # Gegenprobe: Ein PS5-Spiel (param.json mit PPSA) behaelt seine Angaben.
        inhalt["sce_sys/param.json"] = json.dumps(dict(PS5_PARAM, contentVersion="01.20")).encode("utf-8")
        meta, _bild = leser._extract_meta_from_exfat_reader(Leser())
        self.assertEqual("PPSA01234", meta["title_id"])
        self.assertEqual("01.20", meta["version"])

    def test_ein_ps5_spiel_bleibt_bei_der_param_json(self) -> None:
        """Gegenprobe: Ein PS5-Spiel hat keine param.sfo; liegt doch eine, gilt dort weiter die param.json."""
        ordner = os.path.join(self.wurzel, "PPSA01234")
        self._schreiben(os.path.join(ordner, "sce_sys", "param.json"), json.dumps(
            dict(PS5_PARAM, contentVersion="01.20", localizedParameters={
                "defaultLanguage": "en-US", "en-US": {"titleName": "Testspiel"}})).encode("utf-8"))
        self._schreiben(os.path.join(ordner, "sce_sys", "param.sfo"), sfo_bauen({
            "TITLE": "Anderer Titel", "TITLE_ID": "PPSA01234", "APP_VER": "09.99"}))
        meta = _gui()._read_game_meta(ordner, deep_scan=False)
        self.assertEqual("Testspiel", meta["title"], "Die param.json gilt, die param.sfo fuellt nur Luecken.")
        self.assertEqual("01.20", meta["version"])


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

    def test_ps4_dump_mit_passender_param_json_besteht(self) -> None:
        """Gemessen wird an der param.sfo und der knappen param.json - nicht an den Pflichtfeldern der PS5."""
        urteil = self._urteil()
        self.assertEqual("OK", urteil.status, urteil.errors)
        self.assertEqual([], urteil.errors, "Auch pfs-version.dat (Marker der PS5-Dumper) wird nicht vermisst.")
        self.assertEqual("PS4", urteil.summary["plattform"])
        self.assertEqual(PS4_ID, urteil.summary["param_sfo"]["titleId"])
        self.assertNotIn("critical_missing", urteil.summary)
        self.assertNotIn("param_json", urteil.summary, "Die PS5-Pruefung der param.json laeuft fuer ein PS4-Spiel nicht.")

    def test_ps4_dump_ohne_param_json_scheitert(self) -> None:
        """An der Konsole gemessen (01.12.2026): Ohne param.json wird das Spiel erkannt, aber nicht gestartet."""
        self._ohne_json()
        urteil = self._urteil()
        self.assertEqual("FAILED", urteil.status)
        self.assertEqual("PS4", urteil.summary["plattform"])
        self.assertEqual(["sce_sys/param.json"], urteil.summary["critical_missing"])
        self.assertEqual(["PS4-Spiel: " + pc.MELDUNGEN["ps4_json_fehlt"]], urteil.errors,
                         "Eine Zeile mit dem Grund - nicht zusaetzlich 'Kritische Datei fehlt'.")
        # Angelegt, wie es der Bau anbietet: danach besteht derselbe Ordner.
        pc.ps4_param_json_ergaenzen(self.spiel)
        self.assertEqual("OK", self._urteil().status)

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
        self.assertEqual([], urteil.summary["param_sfo"]["hinweise"])

    def test_ps4_dump_mit_der_eigenen_param_json_des_spiels(self) -> None:
        """Gemessen am 01.12.2026: So kommt der Ordner aus dem Paket - erst ergaenzt erkennt ihn der Loader."""
        self._json(SPIEL_PARAM)
        urteil = self._urteil()
        self.assertEqual("FAILED", urteil.status)
        self.assertIn("titleId", urteil.errors[0])
        pc.ps4_param_json_ergaenzen(self.spiel, sicherung=False)
        urteil = self._urteil()
        self.assertEqual("OK", urteil.status, urteil.errors)
        self.assertEqual(PS4_ID, urteil.summary["param_sfo"]["titleId"])

    def test_ps4_dump_ohne_param_sfo_wird_nicht_als_ps4_erkannt(self) -> None:
        """Ohne param.sfo gibt es kein Merkmal fuer PS4 - dann gelten die PS5-Regeln (param.json fehlt)."""
        os.remove(self.sfo)
        self._ohne_json()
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

    def test_container_eines_ps4_spiels_wird_wie_der_ordner_gemessen(self) -> None:
        """Ordner und Container kommen zum selben Urteil: mit param.json bestanden, ohne sie nicht (kein Start)."""
        from ps5_validator.core.validator_base import ValidationResult
        from ps5_validator.modules.ffpfs_validator import FfpfsValidator

        def urteil(namen):
            ergebnis = ValidationResult(mode="ffpfs")
            FfpfsValidator()._check_critical_files(dict.fromkeys(namen, 1), ergebnis)
            return ergebnis

        ps4 = urteil(["eboot.bin", "sce_sys/param.sfo", "sce_sys/param.json", "sce_sys/icon0.png"])
        self.assertEqual("OK", ps4.status, ps4.errors)
        self.assertEqual([], ps4.errors, "Auch der PFS-Marker der PS5-Dumper wird nicht vermisst.")
        self.assertEqual("PS4", ps4.summary["plattform"])
        self.assertNotIn("critical_missing", ps4.summary)
        gross = urteil(["EBOOT.BIN", "SCE_SYS\\PARAM.SFO", "SCE_SYS\\PARAM.JSON"])
        self.assertEqual("OK", gross.status, "Vergleich ohne Ruecksicht auf Gross/Klein und Schraegstriche.")
        ohne_json = urteil(["eboot.bin", "sce_sys/param.sfo", "sce_sys/icon0.png"])
        self.assertEqual("FAILED", ohne_json.status, "So erkennt ShadowMount+ das Spiel, startet es aber nicht.")
        self.assertEqual(("PS4", ["sce_sys/param.json"]),
                         (ohne_json.summary["plattform"], ohne_json.summary["critical_missing"]))
        ohne_programm = urteil(["sce_sys/param.sfo", "sce_sys/param.json"])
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
        # Gegenprobe am echten Abbild: derselbe Ordner ohne param.json - beide Pruefer lehnen ab.
        self._ohne_json()
        ohne = os.path.join(self.wurzel, "ps4_ohne.ffpfsc")
        lauf = subprocess.run(
            [sys.executable, "-m", "mkpfs", "pack", "folder", "--no-compress", "--no-verify-structure",
             "--no-adjust-output-file-extension", "--version", "PS5", self.spiel, ohne],
            cwd=str(PROJEKT), env=dict(os.environ, PYTHONPATH=str(mkpfs)), capture_output=True, timeout=300)
        self.assertEqual(0, lauf.returncode, lauf.stderr[-600:])
        urteil = validate(path=ohne, mode="ffpfs", threads=1, resume=False, verbose=False)
        self.assertEqual(("FAILED", "PS4", ["sce_sys/param.json"]),
                         (urteil.status, urteil.summary.get("plattform"), urteil.summary.get("critical_missing")))
        self.assertEqual("FAILED", self._urteil().status)

    def test_diagnosebericht_nennt_fuer_ps4_die_dateien_des_ps4_spiels(self) -> None:
        """A2: Der Bericht zu fehlenden Pflichtdateien spricht bei einem PS4-Dump nicht vom PS5-Dump."""
        from ps5_validator import diagnose_incomplete as di
        self.assertEqual(di.KRITISCHE_DATEIEN_PS4, tuple(dv.CRITICAL_FILES_PS4))
        self.assertEqual(("eboot.bin", "sce_sys/param.sfo", "sce_sys/param.json"), di.KRITISCHE_DATEIEN_PS4)
        os.remove(os.path.join(self.spiel, "eboot.bin"))
        urteil = self._urteil()
        self.assertEqual(("FAILED", ["eboot.bin"], "PS4"),
                         (urteil.status, urteil.summary["critical_missing"], urteil.summary["plattform"]))
        bericht = di.diagnose_incomplete_extraction(self.spiel, ps4=True)
        self.assertIn(di.MELDUNGEN["kopfzeile_ps4"], bericht)
        self.assertIn("eboot.bin", bericht)
        self.assertNotIn("param.json", bericht, "Die param.json ist da - dann wird sie nicht als fehlend genannt.")
        self._ohne_json()
        self.assertIn("eboot.bin, sce_sys/param.json", di.diagnose_incomplete_extraction(self.spiel, ps4=True))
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
    """``_ensure_param_json`` und Aufgabe 8 vor dem Lauf: Ein PS4-Spiel bekommt die param.json, die es zum Starten braucht
    - angelegt, ergaenzt oder ersetzt, immer aus der param.sfo und nie als PS5-Datei."""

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

    def _param_json_weg(self) -> None:
        """Raeumt param.json und ihre Sicherungen weg - fuer Tests, die mehrere Faelle im selben Ordner durchgehen."""
        for name in os.listdir(self.sce):
            if name.startswith("param.json"):
                os.remove(os.path.join(self.sce, name))

    def test_stimmiges_ps4_spiel_ohne_frage(self) -> None:
        """Ein PS4-Dump mit passender param.json: keine Frage, nichts geaendert, kein Nachschlag im Netz."""
        vorher = self._dateien()
        inhalt = Path(self.json).read_bytes()
        gui = _gui(antwort=True)
        self.assertTrue(gui._ensure_param_json(self.spiel))
        self.assertEqual([], gui.fragen)
        self.assertEqual(vorher, self._dateien())
        self.assertEqual(inhalt, Path(self.json).read_bytes())
        text = "".join(gui.protokoll)
        self.assertIn(PS4_ID, text)
        self.assertIn("param.sfo", text)
        gui.root.after.assert_not_called()
        gui._lookup_param_meta_online.assert_not_called()

    def test_fehlende_param_json_wird_auf_ja_angelegt(self) -> None:
        """An der Konsole gemessen (01.12.2026): ohne param.json kein Start.

        Angelegt wird die Datei im Zuschnitt des PS4-Werkzeugs - nicht die PS5-Datei mit Platzhaltern, die das Programm
        bis zum 01.12.2026 fuer ein PS4-Spiel in den Quellordner schrieb, und nicht "gar keine", wie am Mittag desselben
        Tages.
        """
        self._ohne_json()
        gui = _gui(antwort=True)
        gui._offer_create_param_json = mock.Mock(return_value=True)        # der PS5-Weg - darf hier nie laufen
        self.assertTrue(gui._ensure_param_json(self.spiel))
        gui._offer_create_param_json.assert_not_called()
        self.assertEqual([STRINGS["dialog.title.ps4_param_json_anlegen"]["de"]], [f[0] for f in gui.fragen])
        self.assertIn(pc.MELDUNGEN["ps4_json_fehlt"], gui.fragen[0][1])
        neu = json.loads(Path(self.json).read_text(encoding="utf-8"))
        self.assertEqual(PS4_ID, neu["titleId"])
        self.assertEqual("Kartenspiel", neu["titleName"])
        self.assertFalse({"contentId", "applicationCategoryType"} & set(neu))
        self.assertEqual(["icon0.png", "param.json", "param.sfo"], self._dateien(), "Nichts zu sichern - keine .alt.")
        self.assertIn(STRINGS["log.ps4_param_json_angelegt"]["de"], gui.protokoll)
        self.assertTrue(pc.pruefe_ps4(self.spiel).ok)
        gui.root.after.assert_not_called()

    def test_nein_zum_anlegen_beendet_den_bau(self) -> None:
        self._ohne_json()
        vorher = self._dateien()
        gui = _gui(antwort=False)
        self.assertFalse(gui._ensure_param_json(self.spiel))
        self.assertEqual(1, len(gui.fragen))
        self.assertEqual(vorher, self._dateien())
        self.assertIn(STRINGS["log.ps4_param_json_bleibt"]["de"], gui.protokoll)
        gui.root.after.assert_called_once()

    def test_aufgabe8_bietet_das_anlegen_an_und_zeigt_kein_fehlerfenster(self) -> None:
        """Vor dem Lauf des Validators - wird die Datei erst hinterher angelegt, ist sein Urteil schon gefaellt."""
        self._ohne_json()
        gui = _gui(antwort=True)
        gui._offer_create_param_json = mock.Mock(return_value=True)
        gui._validator_param_json_anbieten(self.spiel)
        gui._offer_create_param_json.assert_not_called()
        self.assertEqual([STRINGS["dialog.title.ps4_param_json_anlegen"]["de"]], [f[0] for f in gui.fragen])
        self.assertIn(STRINGS["validator.ps4_kenndateien_heading"]["de"], gui.protokoll)
        self.assertTrue(pc.pruefe_ps4(self.spiel).ok)
        gui.root.after.assert_not_called()
        # Abgelehnt: kein Fenster - das meldet danach der Validator.
        self._ohne_json()
        gui = _gui(antwort=False)
        gui._validator_param_json_anbieten(self.spiel)
        self.assertEqual(1, len(gui.fragen))
        self.assertFalse(os.path.exists(self.json))
        gui.root.after.assert_not_called()

    def test_kaputte_param_sfo_beendet_den_bau_ohne_frage(self) -> None:
        self._schreiben(self.sfo, sfo_bauen({"TITLE": "Ohne Kennung"}))
        for name, inhalt in (("stimmige param.json", {"titleId": PS4_ID}), ("kaputte param.json", b"{ kaputt"),
                             ("keine param.json", None)):
            with self.subTest(fall=name):
                self._ohne_json() if inhalt is None else self._json(inhalt)
                vorher = self._dateien()
                gui = _gui(antwort=True)
                self.assertFalse(gui._ensure_param_json(self.spiel))
                self.assertEqual([], gui.fragen, "An der param.sfo laesst sich nichts beheben, und ohne sie gibt es "
                                                 "nichts, woraus die param.json entstehen koennte - also keine Frage.")
                self.assertEqual(vorher, self._dateien())
                gui.root.after.assert_called_once()

    def test_die_vorabwarnung_nennt_die_dateien_des_ps4_spiels(self) -> None:
        """Bis zum 01.12.2026 galt fuer einen PS4-Dump die PS5-Liste (ohne param.sfo, mit dem PFS-Marker)."""
        gui = _gui()
        self.assertEqual([], gui._missing_critical_dump_files("pack_folder", self.spiel))
        self.assertEqual(("eboot.bin", "sce_sys/param.sfo", "sce_sys/param.json"), type(gui)._critical_dump_files(ps4=True))
        self.assertEqual(type(gui)._CRITICAL_DUMP_FILES_PS4, tuple(dv.CRITICAL_FILES_PS4))
        self._ohne_json()
        self.assertEqual(["sce_sys/param.json"], gui._missing_critical_dump_files("pack_folder", self.spiel))
        os.remove(os.path.join(self.spiel, "eboot.bin"))
        self.assertEqual(["eboot.bin", "sce_sys/param.json"], gui._missing_critical_dump_files("pack_folder", self.spiel))
        self.assertEqual([], gui._missing_critical_dump_files("dump_validator", self.spiel),
                         "Aufgabe 8 bleibt aussen vor - der Validator meldet es selbst.")

    def test_auf_der_kommandozeile_entscheidet_der_schalter(self) -> None:
        """Ohne ``--param-json-reparieren`` wird nichts angefasst und der Lauf endet; mit ihm ohne Rueckfrage."""
        faelle = {"fehlt": None, "ohne Kennung": SPIEL_PARAM, "andere Kennung": {"titleId": "CUSA00001"},
                  "unlesbar": b"{ kaputt"}
        for name, inhalt in faelle.items():
            for schalter in (False, True):
                with self.subTest(fall=name, schalter=schalter):
                    self._param_json_weg()
                    if inhalt is not None:
                        self._json(inhalt)
                    vorher = self._dateien()
                    roh = None if inhalt is None else Path(self.json).read_bytes()
                    gui = _gui()
                    del gui._param_frage                         # die echte Rueckfrage, nicht die Attrappe
                    gui._cli_mode = True
                    gui._cli_param_repair = schalter
                    self.assertEqual(schalter, gui._ensure_param_json(self.spiel))
                    if schalter:
                        self.assertTrue(pc.pruefe_ps4(self.spiel).ok)
                        self.assertEqual(inhalt is not None, os.path.isfile(self.json + ".alt"))
                        if roh is not None:
                            self.assertEqual(roh, Path(self.json + ".alt").read_bytes())
                    else:
                        self.assertEqual(vorher, self._dateien())
                        if roh is not None:
                            self.assertEqual(roh, Path(self.json).read_bytes())

    def test_fuer_alle_gilt_je_abhilfe_und_nicht_ueber_die_ps5_frage_hinweg(self) -> None:
        """Im Stapellauf merkt sich "fuer alle" die Antwort je Fenstertitel - jede Abhilfe hat ihren eigenen."""
        import PS5ImageConverter_Pro_FINAL_revised as haupt
        titel = {abhilfe: STRINGS[texte[0]]["de"]
                 for abhilfe, texte in haupt.PS5ConverterGUI._PS4_PARAM_JSON_TEXTE.items()}
        self.assertEqual({pc.ABHILFE_ANLEGEN, pc.ABHILFE_ERGAENZEN, pc.ABHILFE_ERSETZEN}, set(titel))
        self.assertEqual(3, len(set(titel.values())), titel)
        ps5 = STRINGS["dialog.title.param_json_findings"]["de"]
        self.assertNotIn(ps5, titel.values())
        faelle = {pc.ABHILFE_ANLEGEN: None, pc.ABHILFE_ERGAENZEN: SPIEL_PARAM,
                  pc.ABHILFE_ERSETZEN: {"titleId": "CUSA00001"}}
        for abhilfe, inhalt in faelle.items():
            with self.subTest(abhilfe=abhilfe):
                self._param_json_weg()
                if inhalt is not None:
                    self._json(inhalt)
                vorher = self._dateien()
                gui = _gui()
                del gui._param_frage
                gui._cli_mode = False
                gui._param_batch_aktiv = True
                # "Ja, fuer alle" zu allem anderen - fuer diese Abhilfe muss trotzdem gefragt werden.
                gui._param_antworten = {t: True for a, t in titel.items() if a != abhilfe}
                gui._param_antworten[ps5] = True
                with mock.patch.object(haupt.meldungen, "frage_fuer_alle", return_value="no") as frage:
                    self.assertFalse(gui._ensure_param_json(self.spiel))
                frage.assert_called_once()
                self.assertEqual(titel[abhilfe], frage.call_args.args[1])
                self.assertEqual(vorher, self._dateien(), "Ein frueheres Ja zu etwas anderem darf hier nichts anfassen.")

    def test_im_weg_ohne_zwischenordner_bekommt_das_ergebnis_die_gerichtete_datei(self) -> None:
        """Dort ist der Ordner der Ueberlagerungsordner: Das Ergebnis bekommt die neue Datei, die Quelle bleibt."""
        from ps5_validator.utils import abbild_strom
        from ps5_validator.utils import spielbaum as sb
        faelle = {"fehlt": None, "ohne Kennung": SPIEL_PARAM, "andere Kennung": {"titleId": "CUSA00001"}}
        for nummer, (name, inhalt) in enumerate(faelle.items()):
            with self.subTest(fall=name):
                self._param_json_weg()
                if inhalt is not None:
                    self._json(inhalt)
                roh = None if inhalt is None else Path(self.json).read_bytes()
                quelle = sb.OrdnerBaum(self.spiel)
                schatten = os.path.join(self.wurzel, "ueberlagerung%d" % nummer, PS4_ID)
                abgelegt, _groesse = abbild_strom.schatten_fuellen(quelle, schatten)
                self.assertEqual(inhalt is not None, "sce_sys/param.json" in abgelegt)
                self.assertTrue(bp.ps4_titel(schatten), "Auch im Ueberlagerungsordner muss das PS4-Spiel erkannt werden.")
                gui = _gui(antwort=True)
                self.assertTrue(gui._ensure_param_json(schatten))
                dateien = {d.rel: d for d in abbild_strom.Ansicht(quelle, schatten, abgelegt).baum().dateien()}
                ergebnis = json.loads(b"".join(dateien["sce_sys/param.json"].lesen()))
                self.assertEqual(PS4_ID, ergebnis["titleId"])
                self.assertEqual(inhalt is SPIEL_PARAM, "gameIntent" in ergebnis)
                self.assertIn("sce_sys/param.sfo", dateien)
                if roh is None:
                    self.assertNotIn("sce_sys/param.json.alt", dateien)
                    self.assertFalse(os.path.exists(self.json), "Die Quelle bleibt unberuehrt.")
                else:
                    self.assertEqual(roh, b"".join(dateien["sce_sys/param.json.alt"].lesen()))
                    self.assertEqual(roh, Path(self.json).read_bytes(), "Die Quelle bleibt unberuehrt.")
                self.assertFalse(os.path.exists(self.json + ".alt"))

    def test_unbrauchbare_param_json_wird_auf_ja_ersetzt(self) -> None:
        """Unlesbar oder mit anderer Title-ID: beiseitegelegt (nichts geht verloren) und aus der param.sfo neu angelegt.

        Nur beiseitelegen - der Stand vom Mittag des 01.12.2026 - genuegt nicht: Ohne param.json startet das Spiel nicht.
        """
        for name, inhalt in (("unlesbar", b"{ kaputt"), ("andere Kennung", {"titleId": "CUSA00001", "gameIntent": {}})):
            with self.subTest(fall=name):
                self._param_json_weg()
                self._json(inhalt)
                roh = Path(self.json).read_bytes()
                gui = _gui(antwort=True)
                self.assertTrue(gui._ensure_param_json(self.spiel))
                self.assertEqual([STRINGS["dialog.title.ps4_param_json_ersetzen"]["de"]], [f[0] for f in gui.fragen])
                self.assertIn("param.json.alt", gui.fragen[0][1])
                self.assertEqual(roh, Path(self.json + ".alt").read_bytes(), "Die bisherige Datei ist nur umbenannt.")
                neu = json.loads(Path(self.json).read_text(encoding="utf-8"))
                self.assertEqual(PS4_ID, neu["titleId"])
                self.assertNotIn("gameIntent", neu, "Aus einer Datei, die zu einem anderen Spiel gehoeren kann, wird "
                                                    "nichts uebernommen.")
                self.assertIn(STRINGS["log.ps4_param_json_ersetzt"]["de"].format(v0="param.json.alt"), gui.protokoll)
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
        self.assertEqual({"titleId": "CUSA00001"}, json.loads(Path(self.json + ".alt3").read_bytes()))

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
        """Die knappe Datei mit drei Feldern genuegt - die PS5-Pflichtfelder gelten fuer ein PS4-Spiel nicht."""
        self._json({"titleId": PS4_ID, "titleName": "Kartenspiel", "localizedParameters": {}})
        vorher = Path(self.json).read_bytes()
        gui = _gui(antwort=True)
        self.assertTrue(gui._ensure_param_json(self.spiel))
        self.assertEqual([], gui.fragen, "Die PS5-Pflichtfelder gelten fuer ein PS4-Spiel nicht - keine Reparatur.")
        self.assertEqual(vorher, Path(self.json).read_bytes())

    def test_ps5_spiel_wird_weiter_gefragt(self) -> None:
        """Gegenprobe: Ohne param.sfo bleibt der bisherige Weg (PS5-param.json anlegen anbieten)."""
        os.remove(self.sfo)
        self._ohne_json()
        gui = _gui(antwort=False)
        gui._notify_param_json_problem = mock.Mock()
        self.assertFalse(gui._ensure_param_json(self.spiel))
        self.assertEqual(1, len(gui.fragen))
        gui._notify_param_json_problem.assert_called_once_with(missing=True)

    # -- Die eigene param.json des Spiels (nur gameIntent): ergaenzen --------------------------------------------

    def test_eigene_param_json_des_spiels_wird_auf_ja_ergaenzt(self) -> None:
        self._json(SPIEL_PARAM)
        gui = _gui(antwort=True)
        self.assertTrue(gui._ensure_param_json(self.spiel))
        self.assertEqual(1, len(gui.fragen))
        self.assertEqual(STRINGS["dialog.title.ps4_param_json_ergaenzen"]["de"], gui.fragen[0][0])
        self.assertIn(pc.MELDUNGEN["ps4_json_ohne_title_id"], gui.fragen[0][1])
        self.assertIn("param.json.alt", gui.fragen[0][1])
        neu = json.loads(Path(self.json).read_text(encoding="utf-8"))
        self.assertEqual(PS4_ID, neu["titleId"])
        self.assertIn("gameIntent", neu, "Die Angaben des Spiels bleiben - darum ergaenzen statt ersetzen.")
        self.assertEqual(SPIEL_PARAM, Path(self.json + ".alt").read_bytes())
        self.assertIn(STRINGS["log.ps4_param_json_ergaenzt"]["de"].format(v0="param.json.alt"), gui.protokoll)
        self.assertTrue(pc.pruefe_ps4(self.spiel).ok)
        gui.root.after.assert_not_called()

    def test_nein_zum_ergaenzen_fragt_kein_zweites_mal(self) -> None:
        """Wer das Ergaenzen ablehnt, bekommt nicht gleich die naechste Frage zur selben Datei."""
        self._json(SPIEL_PARAM)
        gui = _gui(antwort=False)
        self.assertFalse(gui._ensure_param_json(self.spiel))
        self.assertEqual([STRINGS["dialog.title.ps4_param_json_ergaenzen"]["de"]], [f[0] for f in gui.fragen])
        self.assertEqual(SPIEL_PARAM, Path(self.json).read_bytes())
        self.assertFalse(os.path.exists(self.json + ".alt"))
        self.assertIn(STRINGS["log.ps4_param_json_bleibt"]["de"], gui.protokoll)
        gui.root.after.assert_called_once()

    def test_scheitert_das_richten_endet_der_bau_mit_der_meldung(self) -> None:
        import PS5ImageConverter_Pro_FINAL_revised as haupt
        for name, inhalt in (("fehlt", None), ("ohne Kennung", SPIEL_PARAM), ("unlesbar", b"{ kaputt")):
            with self.subTest(fall=name):
                self._param_json_weg()
                if inhalt is not None:
                    self._json(inhalt)
                vorher = self._dateien()
                gui = _gui(antwort=True)
                with mock.patch.object(haupt.param_check, "ps4_param_json_richten",
                                       side_effect=OSError("schreibgeschuetzt")) as richten:
                    self.assertFalse(gui._ensure_param_json(self.spiel))
                richten.assert_called_once_with(self.spiel, pc.pruefe_ps4(self.spiel).json_abhilfe)
                self.assertEqual(1, len(gui.fragen), "Eine Frage - keine zweite zu einer anderen Abhilfe.")
                self.assertIn(STRINGS["log.ps4_param_json_fehler"]["de"].format(v0="schreibgeschuetzt"), gui.protokoll)
                self.assertEqual(vorher, self._dateien())
                gui.root.after.assert_called_once()
                befundzeilen = [z for z in gui.protokoll
                                if z.startswith("[PS4] ") and not z.startswith("[PS4]   ")]
                self.assertEqual(1, len(befundzeilen), "Nach dem Scheitern wird nicht noch einmal geprueft und gemeldet - "
                                                       "es hat sich ja nichts geaendert.")

    def test_aufgabe8_bietet_das_ergaenzen_an_und_zeigt_kein_fehlerfenster(self) -> None:
        self._json(SPIEL_PARAM)
        gui = _gui(antwort=True)
        gui._validator_param_json_anbieten(self.spiel)
        self.assertEqual([STRINGS["dialog.title.ps4_param_json_ergaenzen"]["de"]], [f[0] for f in gui.fragen])
        self.assertTrue(pc.pruefe_ps4(self.spiel).ok)
        gui.root.after.assert_not_called()

    def test_die_texte_gibt_es_in_allen_fuenf_sprachen(self) -> None:
        for schluessel in ("log.ps4_kenndatei", "log.ps4_kenndatei_befund", "log.ps4_kenndatei_zeile",
                           "log.ps4_param_json_bleibt", "log.ps4_param_json_fehler",
                           "log.ps4_param_json_angelegt", "log.ps4_param_json_ergaenzt", "log.ps4_param_json_ersetzt",
                           "dialog.title.ps4_param_json_anlegen", "dialog.msg.ps4_param_json_anlegen",
                           "dialog.title.ps4_param_json_ergaenzen", "dialog.msg.ps4_param_json_ergaenzen",
                           "dialog.title.ps4_param_json_ersetzen", "dialog.msg.ps4_param_json_ersetzen",
                           "ps4dib.log_param_json_angelegt", "ps4dib.log_param_json_ergaenzt",
                           "ps4dib.log_param_json_nicht_ergaenzt",
                           "dialog.msg.ps4_kenndatei_fehlerhaft", "validator.ps4_kenndateien_heading",
                           "paramcheck.ps4_sfo_tabelle", "paramcheck.ps4_groesse", "paramcheck.ps4_json_fehlt"):
            with self.subTest(schluessel=schluessel):
                self.assertEqual({"de", "en", "es", "it", "fr"}, set(STRINGS[schluessel]))
                self.assertTrue(all(STRINGS[schluessel].values()))
        # Was es nicht mehr gibt, soll auch nicht als Leiche in der Tabelle stehen (Stand vom Mittag des 01.12.2026).
        for schluessel in ("log.ps4_param_json_beiseite", "log.ps4_param_json_beiseite_fehler",
                           "log.ps4_param_json_ergaenzen_fehler", "dialog.title.ps4_param_json",
                           "dialog.msg.ps4_param_json_beiseite", "paramcheck.ps4_json_hinweis"):
            self.assertNotIn(schluessel, STRINGS)
        # Die falsche Aussage vom Mittag darf in keiner Sprache mehr stehen.
        for sprache in ("de", "en", "es", "it", "fr"):
            self.assertNotIn("1.7beta8", STRINGS["log.ps4_kenndatei"][sprache])
            self.assertIn("param.json", STRINGS["log.ps4_kenndatei"][sprache])


if __name__ == "__main__":
    unittest.main()
