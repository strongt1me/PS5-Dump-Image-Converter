# -*- coding: utf-8 -*-
"""``fakelib_dateien_fuer_ziel`` / ``luecken_ohne_ersatz``: Auswahl nach der
tatsaechlichen Deckungsluecke der Zielfirmware statt nach den Importen des
Spiels.

**Warum es diese Auswahl gibt.** An Anno 117 (PPSA23559) und zuvor an Mordhau
legten sowohl der volle FW4-Satz als auch "Nur benötigte Bibliotheken" die
FW4-Audio-Ersatzdateien (libSceAjm, libSceAudioOut, ...) ins Spiel, weil es
sie importiert - obwohl die Zielfirmware diese Funktionen vollstaendig selbst
mitbringt. Die ueberfluessigen Dateien brachen den Start mit ``0xa0020104``
ab; erst ohne sie (nur Agc/AgcDriver/Ampr/PlayGo) startete das Spiel, siehe
Memory ``project-anno117-backport-fw4-2026-11-02``.
"""
from __future__ import annotations

import gzip
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

PROJEKT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJEKT))

from ps5_validator.utils import ps5_backport as b  # noqa: E402


def _exporttabelle_schreiben(basis: Path, firmware: int, exporte: dict) -> None:
    ordner = basis / str(firmware)
    ordner.mkdir(parents=True, exist_ok=True)
    daten = {"firmware": firmware, "staende": ["x.xx"], "exporte": exporte}
    with gzip.open(ordner / b.FIRMWARE_EXPORTE_DATEI, "wb") as datei:
        datei.write(json.dumps(daten).encode("utf-8"))


def _fakelib_satz(basis: Path, firmware: int, *namen: str) -> None:
    ordner = basis / str(firmware) / "fakelib"
    ordner.mkdir(parents=True, exist_ok=True)
    for name in namen:
        (ordner / name).write_bytes(b"\x7fELF" + b"\x00" * 60)
    (ordner / ("FW%d" % firmware)).write_bytes(b"")


class FakelibDateienFuerZiel(unittest.TestCase):
    """Nur Bibliotheken, die eine Luecke der Zielfirmware schliessen, bleiben."""

    def test_von_der_firmware_bereits_gedeckte_bibliothek_entfaellt(self):
        """Fall Anno 117: Spiel importiert libSceAudioOut, die Zielfirmware
        fuehrt die verlangte Funktion aber schon selbst."""
        with tempfile.TemporaryDirectory() as t:
            basis = Path(t)
            _fakelib_satz(basis, 4, "libSceAgc.sprx", "libSceAudioOut.sprx")
            _exporttabelle_schreiben(basis, 4, {
                "libSceAudioOut": ["AAAAAAAAAAA"],   # die Konsole hat die Funktion schon
                # libSceAgc fehlt in der Tabelle -> echte Luecke
            })

            def _mock(pfad):
                name = os.path.basename(pfad)
                if name == "spiel":
                    return {"importe": {"libSceAgc": {"GGGGGGGGGGG"},
                                        "libSceAudioOut": {"AAAAAAAAAAA"}},
                            "exporte": {}, "import_bibliotheken": {}, "export_bibliotheken": {}}
                if name == "libSceAgc.sprx":
                    return {"importe": {}, "exporte": {"libSceAgc": {"GGGGGGGGGGG"}},
                            "import_bibliotheken": {}, "export_bibliotheken": {}}
                return {"importe": {}, "exporte": {"libSceAudioOut": {"AAAAAAAAAAA"}},
                        "import_bibliotheken": {}, "export_bibliotheken": {}}

            alt = b.symbole_aus_datei
            b.symbole_aus_datei = _mock
            try:
                ergebnis = b.fakelib_dateien_fuer_ziel(str(basis), 4, ["spiel"])
            finally:
                b.symbole_aus_datei = alt

            self.assertIsNotNone(ergebnis)
            namen = {os.path.basename(p) for p in ergebnis}
            self.assertIn("libSceAgc.sprx", namen)
            self.assertNotIn("libSceAudioOut.sprx", namen)
            self.assertIn("FW4", namen)

    def test_audioout_wird_auch_bei_echter_luecke_nie_gewaehlt(self):
        """Test H (Anno 117, 02.11.2026): libSceAudioOut.sprx allein loest 0xa0020104 aus."""
        with tempfile.TemporaryDirectory() as t:
            basis = Path(t)
            _fakelib_satz(basis, 4, "libSceAudioOut.sprx")
            _exporttabelle_schreiben(basis, 4, {"libSceAudioOut2": ["Z1Z1Z1Z1Z1Z"]})

            def _mock(pfad):
                if os.path.basename(pfad) == "spiel":
                    return {"importe": {"libSceAudioOut2": {"Z1Z1Z1Z1Z1Z", "Z2Z2Z2Z2Z2Z"}},
                            "exporte": {}, "import_bibliotheken": {}, "export_bibliotheken": {}}
                return {"importe": {}, "exporte": {"libSceAudioOut2": {"Z2Z2Z2Z2Z2Z"}},
                        "import_bibliotheken": {}, "export_bibliotheken": {}}

            alt = b.symbole_aus_datei
            b.symbole_aus_datei = _mock
            try:
                ergebnis = b.fakelib_dateien_fuer_ziel(str(basis), 4, ["spiel"])
                rest = b.luecken_ohne_ersatz(str(basis), 4, ["spiel"], ergebnis)
            finally:
                b.symbole_aus_datei = alt
            self.assertNotIn("libSceAudioOut.sprx", {os.path.basename(p) for p in ergebnis})
            self.assertEqual(rest, {"libSceAudioOut2": ["Z2Z2Z2Z2Z2Z"]})

    def test_datei_mit_mehreren_bibliotheksnamen_nur_bei_echter_nid_deckung(self):
        """Eine Datei kann mehrere Bibliotheksnamen exportieren (gemessen an
        Assassin's Creed Black Flag, 02.11.2026: ``libSceAudioOut.sprx``
        exportiert nebenbei auch ``libSceAudioOut2`` und drei weitere Namen).
        Ein Abgleich nur auf Namensebene wuerde die ganze Datei schon nehmen,
        wenn IRGENDEIN mitgefuehrter Name irgendeine Luecke hat - auch wenn
        die Datei die konkret fehlende Funktion unter diesem Namen gar nicht
        liefert."""
        with tempfile.TemporaryDirectory() as t:
            basis = Path(t)
            _fakelib_satz(basis, 4, "libSceFoo.sprx")
            _exporttabelle_schreiben(basis, 4, {
                "libSceFoo": ["F1F1F1F1F1F"],   # vollstaendig gedeckt
                "libSceBar": ["B1B1B1B1B1B"],   # B2 fehlt - aber nicht von dieser Datei geliefert
            })

            def _mock(pfad):
                name = os.path.basename(pfad)
                if name == "spiel":
                    return {"importe": {"libSceFoo": {"F1F1F1F1F1F"},
                                        "libSceBar": {"B1B1B1B1B1B", "B2B2B2B2B2B"}},
                            "exporte": {}, "import_bibliotheken": {}, "export_bibliotheken": {}}
                # libSceFoo.sprx fuehrt zwei Namen; "libSceBar" exportiert hier nur B1, nicht das
                # fehlende B2 - die Datei hilft also nicht gegen die echte Luecke.
                return {"importe": {},
                        "exporte": {"libSceFoo": {"F1F1F1F1F1F"}, "libSceBar": {"B1B1B1B1B1B"}},
                        "import_bibliotheken": {}, "export_bibliotheken": {}}

            alt = b.symbole_aus_datei
            b.symbole_aus_datei = _mock
            try:
                ergebnis = b.fakelib_dateien_fuer_ziel(str(basis), 4, ["spiel"])
            finally:
                b.symbole_aus_datei = alt

            namen = {os.path.basename(p) for p in ergebnis}
            self.assertNotIn("libSceFoo.sprx", namen)

    def test_ampr_und_playgo_bleiben_immer(self):
        """An Mordhau bestaetigt: ohne AMPR/PlayGo stuerzt ein PlayGo-Titel
        trotz vollstaendiger Firmware-Deckung ab."""
        with tempfile.TemporaryDirectory() as t:
            basis = Path(t)
            _fakelib_satz(basis, 4, "libSceAmpr.sprx", "libScePlayGo.sprx")
            _exporttabelle_schreiben(basis, 4, {
                "libSceAmpr": ["MMMMMMMMMMM"], "libScePlayGo": ["PPPPPPPPPPP"],
            })

            def _mock(pfad):
                if os.path.basename(pfad) == "spiel":
                    return {"importe": {"libkernel": {"KKKKKKKKKKK"}},
                            "exporte": {}, "import_bibliotheken": {}, "export_bibliotheken": {}}
                return {"importe": {}, "exporte": {}, "import_bibliotheken": {},
                        "export_bibliotheken": {}}

            alt = b.symbole_aus_datei
            b.symbole_aus_datei = _mock
            try:
                ergebnis = b.fakelib_dateien_fuer_ziel(str(basis), 4, ["spiel"])
            finally:
                b.symbole_aus_datei = alt

            namen = {os.path.basename(p) for p in ergebnis}
            self.assertIn("libSceAmpr.sprx", namen)
            self.assertIn("libScePlayGo.sprx", namen)

    def test_ohne_exporttabelle_gibt_none_zurueck(self):
        """Kein mitgelieferter Stand (z.B. selbst ergaenzte Firmware 8-10) ->
        der Aufrufer faellt auf das bisherige Verhalten zurueck."""
        with tempfile.TemporaryDirectory() as t:
            basis = Path(t)
            _fakelib_satz(basis, 8, "libSceAgc.sprx")
            self.assertIsNone(b.fakelib_dateien_fuer_ziel(str(basis), 8, ["spiel"]))

    def test_ohne_lesbare_importe_gibt_none_zurueck(self):
        with tempfile.TemporaryDirectory() as t:
            basis = Path(t)
            _fakelib_satz(basis, 4, "libSceAgc.sprx")
            _exporttabelle_schreiben(basis, 4, {"libSceAgc": ["GGGGGGGGGGG"]})

            def _mock(_pfad):
                return {"importe": {}, "exporte": {}, "import_bibliotheken": {},
                        "export_bibliotheken": {}}

            alt = b.symbole_aus_datei
            b.symbole_aus_datei = _mock
            try:
                self.assertIsNone(b.fakelib_dateien_fuer_ziel(str(basis), 4, ["spiel"]))
            finally:
                b.symbole_aus_datei = alt


def _symbole(importe=None, exporte=None) -> dict:
    return {"importe": importe or {}, "exporte": exporte or {}, "import_bibliotheken": {},
            "export_bibliotheken": {}}


class FakelibAuswahlTransitiv(unittest.TestCase):
    """Auch die Importe der gewaehlten Ersatzbibliotheken muessen auf der Zielfirmware gedeckt sein.

    Gemessen an Valheim (PPSA28824, FW 4.03, 25.11.2026): Die eboot.bin verlangt aus ``libSceAgcDriver`` nur
    Funktionen, die 4.03 hat - gewaehlt wurde deshalb nur ``libSceAgc.sprx``. Die braucht aber vier
    ``libSceAgcDriver``-Funktionen, die 4.03 fehlen; die Konsole lud den System-AgcDriver und das Spiel brach in
    ``libSceAgc`` mit ``0xa0020101`` ab.
    """

    def _auswahl(self, basis: Path, tabelle: dict) -> set:
        alt = b.symbole_aus_datei
        b.symbole_aus_datei = lambda pfad: tabelle.get(os.path.basename(pfad), _symbole())
        try:
            ergebnis = b.fakelib_dateien_fuer_ziel(str(basis), 4, ["spiel"])
        finally:
            b.symbole_aus_datei = alt
        self.assertIsNotNone(ergebnis)
        return {os.path.basename(p) for p in ergebnis}

    def test_ersatzdatei_zieht_die_bibliothek_nach_die_sie_braucht(self):
        with tempfile.TemporaryDirectory() as t:
            basis = Path(t)
            _fakelib_satz(basis, 4, "libSceAgc.sprx", "libSceAgcDriver.sprx")
            _exporttabelle_schreiben(basis, 4, {"libSceAgcDriver": ["D1D1D1D1D1D"]})
            namen = self._auswahl(basis, {
                "spiel": _symbole(importe={"libSceAgc": {"G1G1G1G1G1G"}, "libSceAgcDriver": {"D1D1D1D1D1D"}}),
                "libSceAgc.sprx": _symbole(importe={"libSceAgcDriver": {"D1D1D1D1D1D", "SFB48L57OKQ"}},
                                           exporte={"libSceAgc": {"G1G1G1G1G1G"}}),
                "libSceAgcDriver.sprx": _symbole(exporte={"libSceAgcDriver": {"D1D1D1D1D1D", "SFB48L57OKQ"}}),
            })
            self.assertEqual(namen, {"FW4", "libSceAgc.sprx", "libSceAgcDriver.sprx"})

    def test_was_die_firmware_hat_zieht_nichts_nach(self):
        """Gegenprobe: Braucht die Ersatzdatei nur Funktionen, die die Zielfirmware hat, bleibt es bei ihr allein."""
        with tempfile.TemporaryDirectory() as t:
            basis = Path(t)
            _fakelib_satz(basis, 4, "libSceAgc.sprx", "libSceAgcDriver.sprx")
            _exporttabelle_schreiben(basis, 4, {"libSceAgcDriver": ["D1D1D1D1D1D"]})
            namen = self._auswahl(basis, {
                "spiel": _symbole(importe={"libSceAgc": {"G1G1G1G1G1G"}}),
                "libSceAgc.sprx": _symbole(importe={"libSceAgcDriver": {"D1D1D1D1D1D"}},
                                           exporte={"libSceAgc": {"G1G1G1G1G1G"}}),
                "libSceAgcDriver.sprx": _symbole(exporte={"libSceAgcDriver": {"D1D1D1D1D1D"}}),
            })
            self.assertEqual(namen, {"FW4", "libSceAgc.sprx"})

    def test_abschluss_ueber_mehrere_stufen(self):
        with tempfile.TemporaryDirectory() as t:
            basis = Path(t)
            _fakelib_satz(basis, 4, "libSceA.sprx", "libSceB.sprx", "libSceC.sprx", "libSceD.sprx")
            _exporttabelle_schreiben(basis, 4, {"unbeteiligt": ["ZZZZZZZZZZZ"]})
            namen = self._auswahl(basis, {
                "spiel": _symbole(importe={"libSceA": {"A1A1A1A1A1A"}}),
                "libSceA.sprx": _symbole(importe={"libSceB": {"B1B1B1B1B1B"}}, exporte={"libSceA": {"A1A1A1A1A1A"}}),
                "libSceB.sprx": _symbole(importe={"libSceC": {"C1C1C1C1C1C"}}, exporte={"libSceB": {"B1B1B1B1B1B"}}),
                "libSceC.sprx": _symbole(exporte={"libSceC": {"C1C1C1C1C1C"}}),
                "libSceD.sprx": _symbole(exporte={"libSceD": {"D1D1D1D1D1D"}}),
            })
            self.assertEqual(namen, {"FW4", "libSceA.sprx", "libSceB.sprx", "libSceC.sprx"})

    def test_was_eine_schon_gewaehlte_datei_liefert_zieht_keine_weitere_nach(self):
        """Gesamtpruefung 27.11.2026 (Testluecke): Liefert eine schon gewaehlte Ersatzdatei die verlangte Funktion selbst mit,
        kommt keine zweite Datei fuer dieselbe Bibliothek dazu."""
        with tempfile.TemporaryDirectory() as t:
            basis = Path(t)
            _fakelib_satz(basis, 4, "libSceA.sprx", "libSceY.sprx", "libSceZ.sprx")
            _exporttabelle_schreiben(basis, 4, {"unbeteiligt": ["ZZZZZZZZZZZ"]})
            namen = self._auswahl(basis, {
                "spiel": _symbole(importe={"libSceA": {"A1A1A1A1A1A"}, "libSceY": {"Y1Y1Y1Y1Y1Y"}}),
                "libSceA.sprx": _symbole(importe={"libSceL": {"L1L1L1L1L1L"}}, exporte={"libSceA": {"A1A1A1A1A1A"}}),
                "libSceY.sprx": _symbole(exporte={"libSceY": {"Y1Y1Y1Y1Y1Y"}, "libSceL": {"L1L1L1L1L1L"}}),
                "libSceZ.sprx": _symbole(exporte={"libSceL": {"L1L1L1L1L1L"}}),
            })
            self.assertEqual(namen, {"FW4", "libSceA.sprx", "libSceY.sprx"})

    def test_ausgenommene_datei_bleibt_auch_transitiv_draussen(self):
        """``AUTOMATIK_AUSGENOMMEN`` (libSceAudioOut.sprx, Anno 117 Test H) gilt auch fuer den Abschluss."""
        with tempfile.TemporaryDirectory() as t:
            basis = Path(t)
            _fakelib_satz(basis, 4, "libSceAgc.sprx", "libSceAudioOut.sprx")
            _exporttabelle_schreiben(basis, 4, {"libSceAudioOut2": ["Z1Z1Z1Z1Z1Z"]})
            namen = self._auswahl(basis, {
                "spiel": _symbole(importe={"libSceAgc": {"G1G1G1G1G1G"}}),
                "libSceAgc.sprx": _symbole(importe={"libSceAudioOut2": {"Z2Z2Z2Z2Z2Z"}},
                                           exporte={"libSceAgc": {"G1G1G1G1G1G"}}),
                "libSceAudioOut.sprx": _symbole(exporte={"libSceAudioOut2": {"Z2Z2Z2Z2Z2Z"}}),
            })
            self.assertEqual(namen, {"FW4", "libSceAgc.sprx"})

    def test_kernluecke_einer_ersatzdatei_zieht_nichts_nach_und_endet(self):
        """Valheim/GTA: Die Agc-Ersatzdatei importiert libkernel ``qSleeVC6lwI``, das 4.03 fehlt und keine Datei des
        Satzes liefert - die Auswahl endet trotzdem und bleibt, wie sie ist."""
        with tempfile.TemporaryDirectory() as t:
            basis = Path(t)
            _fakelib_satz(basis, 4, "libSceAgc.sprx", "libSceFoo.sprx")
            _exporttabelle_schreiben(basis, 4, {"libkernel": ["KKKKKKKKKKK"]})
            namen = self._auswahl(basis, {
                "spiel": _symbole(importe={"libSceAgc": {"G1G1G1G1G1G"}}),
                "libSceAgc.sprx": _symbole(importe={"libkernel": {"KKKKKKKKKKK", "qSleeVC6lwI"}},
                                           exporte={"libSceAgc": {"G1G1G1G1G1G"}}),
                "libSceFoo.sprx": _symbole(exporte={"libSceFoo": {"F1F1F1F1F1F"}}),
            })
            self.assertEqual(namen, {"FW4", "libSceAgc.sprx"})

    def test_ampr_zieht_seine_abhaengigkeit_ebenfalls_nach(self):
        """Auch die immer gewaehlten Dateien (AMPR EMU, PlayGo) zaehlen: Was sie brauchen und der Firmware fehlt, kommt
        mit."""
        with tempfile.TemporaryDirectory() as t:
            basis = Path(t)
            _fakelib_satz(basis, 4, "libSceAmpr.sprx", "libSceBar.sprx")
            _exporttabelle_schreiben(basis, 4, {"libkernel": ["KKKKKKKKKKK"]})
            namen = self._auswahl(basis, {
                "spiel": _symbole(importe={"libkernel": {"KKKKKKKKKKK"}}),
                "libSceAmpr.sprx": _symbole(importe={"libSceBar": {"B1B1B1B1B1B"}}),
                "libSceBar.sprx": _symbole(exporte={"libSceBar": {"B1B1B1B1B1B"}}),
            })
            self.assertEqual(namen, {"FW4", "libSceAmpr.sprx", "libSceBar.sprx"})


class FirmwareExporteLaden(unittest.TestCase):
    """``firmware_exporte_laden`` -- eine kaputte Tabelle heisst ``None`` (Gesamtpruefung 01.12.2026, B4)."""

    def test_abgeschnittene_oder_verfaelschte_tabelle_gibt_none(self):
        with tempfile.TemporaryDirectory() as t:
            basis = Path(t)
            pfad = basis / "4" / b.FIRMWARE_EXPORTE_DATEI
            pfad.parent.mkdir(parents=True)
            # Kopf genau 10 Bytes (ohne Dateinamen), damit Byte 10 der erste Block des Datenstroms ist.
            heil = gzip.compress(json.dumps({"exporte": {"libkernel": ["KKKKKKKKKKK"]}}).encode("utf-8"), mtime=0)
            pfad.write_bytes(heil)
            self.assertIsNotNone(b.firmware_exporte_laden(str(basis), 4))
            # Abgeschnitten -> EOFError; Blocktyp 11 (reserviert) im Datenstrom -> zlib.error.
            verfaelscht = heil[:10] + bytes([0x07]) + heil[11:]
            for name, roh in (("abgeschnitten", heil[: len(heil) // 2]), ("verfaelscht", verfaelscht)):
                with self.subTest(name):
                    pfad.write_bytes(roh)
                    self.assertIsNone(b.firmware_exporte_laden(str(basis), 4))


class LueckenOhneErsatz(unittest.TestCase):
    """``luecken_ohne_ersatz`` -- was nach dem Einbau noch fehlt."""

    def test_gedeckte_luecke_fehlt_nicht_mehr(self):
        with tempfile.TemporaryDirectory() as t:
            basis = Path(t)
            # Eine leere Tabelle zaehlt in firmware_exporte_laden als "nicht lesbar" (wie bei
            # firmware_exporttabelle) - darum hier eine fremde Bibliothek, die nichts beitraegt.
            _exporttabelle_schreiben(basis, 4, {"unbeteiligt": ["ZZZZZZZZZZZ"]})

            def _mock(pfad):
                name = os.path.basename(pfad)
                if name == "spiel":
                    return {"importe": {"libSceAgc": {"GGGGGGGGGGG"}},
                            "exporte": {}, "import_bibliotheken": {}, "export_bibliotheken": {}}
                return {"importe": {}, "exporte": {"libSceAgc": {"GGGGGGGGGGG"}},
                        "import_bibliotheken": {}, "export_bibliotheken": {}}

            alt = b.symbole_aus_datei
            b.symbole_aus_datei = _mock
            try:
                ergebnis = b.luecken_ohne_ersatz(str(basis), 4, ["spiel"], ["fakelib/libSceAgc.sprx"])
            finally:
                b.symbole_aus_datei = alt

            self.assertEqual(ergebnis, {})

    def test_ungedeckte_kernbibliothek_bleibt_als_luecke(self):
        """Fall Anno 117: libkernel fehlt auf der Zielfirmware und keine
        Ersatzbibliothek deckt es - genau das, was ``KERNBIBLIOTHEKEN``
        benennt."""
        with tempfile.TemporaryDirectory() as t:
            basis = Path(t)
            _exporttabelle_schreiben(basis, 4, {"libkernel": ["AAAAAAAAAAA"]})

            def _mock(pfad):
                if os.path.basename(pfad) == "spiel":
                    return {"importe": {"libkernel": {"AAAAAAAAAAA", "BBBBBBBBBBB"}},
                            "exporte": {}, "import_bibliotheken": {}, "export_bibliotheken": {}}
                return {"importe": {}, "exporte": {}, "import_bibliotheken": {},
                        "export_bibliotheken": {}}

            alt = b.symbole_aus_datei
            b.symbole_aus_datei = _mock
            try:
                ergebnis = b.luecken_ohne_ersatz(str(basis), 4, ["spiel"], [])
            finally:
                b.symbole_aus_datei = alt

            self.assertEqual(ergebnis, {"libkernel": ["BBBBBBBBBBB"]})
            self.assertIn("libkernel", b.KERNBIBLIOTHEKEN)

    def test_ohne_exporttabelle_gibt_none_zurueck(self):
        with tempfile.TemporaryDirectory() as t:
            self.assertIsNone(b.luecken_ohne_ersatz(str(t), 9, ["spiel"], []))

    def test_bibliothek_ohne_lib_vorsatz_ist_keine_luecke(self):
        """Anno 117 (04.11.2026): libSceJobManager.prx importiert zwei Funktionen aus ``ulobjmgr``. Die Exporttabelle
        fuehrt nur Bibliotheken mit "lib"-Vorsatz (scripts/firmware_exporte_bauen.py) - ueber ``ulobjmgr`` kann sie
        nichts sagen. Gemeldet wurde es trotzdem als fehlend, und ein Stub haette eine echte Funktion ersetzt."""
        with tempfile.TemporaryDirectory() as t:
            basis = Path(t)
            _exporttabelle_schreiben(basis, 4, {"libkernel": ["KKKKKKKKKKK"]})

            def _mock(_pfad):
                return {"importe": {"ulobjmgr": {"UUUUUUUUUUU"}, "libkernel": {"BBBBBBBBBBB"}},
                        "exporte": {}, "import_bibliotheken": {}, "export_bibliotheken": {}}

            alt = b.symbole_aus_datei
            b.symbole_aus_datei = _mock
            try:
                ergebnis = b.luecken_ohne_ersatz(str(basis), 4, ["spiel"], [])
            finally:
                b.symbole_aus_datei = alt

            self.assertEqual(ergebnis, {"libkernel": ["BBBBBBBBBBB"]})


class KandidatenOhneSicherungen(unittest.TestCase):
    """``kandidaten`` -- ``.esbak``-Sicherungen (im Anno-117-Dump gefunden,
    Urheber unbekannt) zaehlen nicht als patchbare Datei (sonst wird die
    Sicherung selbst ueberschrieben und signiert, siehe Memory
    ``project-anno117-backport-fw4-2026-11-02``)."""

    def test_esbak_wird_uebersprungen(self):
        with tempfile.TemporaryDirectory() as t:
            ordner = Path(t)
            (ordner / "libc.prx").write_bytes(b"\x7fELF" + b"\x00" * 60)
            (ordner / "libc.prx.esbak").write_bytes(b"\x7fELF" + b"\x00" * 60)
            ergebnis = {os.path.basename(p) for p in b.kandidaten(str(ordner))}
            self.assertIn("libc.prx", ergebnis)
            self.assertNotIn("libc.prx.esbak", ergebnis)

    def test_bak_bleibt_wie_bisher_aussen_vor(self):
        with tempfile.TemporaryDirectory() as t:
            ordner = Path(t)
            (ordner / "eboot.bin.bak").write_bytes(b"\x7fELF" + b"\x00" * 60)
            self.assertEqual(b.kandidaten(str(ordner)), [])


if __name__ == "__main__":
    unittest.main()
