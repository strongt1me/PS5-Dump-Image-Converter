# -*- coding: utf-8 -*-
"""PlayGo-Dateien aus dem Paketbau zaehlen nicht als PlayGo-Inhalt des Spiels (``utils/playgo_paketbau.py``).

Anlass (17.12.2026): Beim Umwandeln eines ``.pkg`` sagte Aufgabe 7 "PlayGo nicht noetig", und Aufgabe 1 fragte danach "PlayGo
einschalten?". Jedes Paket traegt erzeugte PlayGo-Dateien; nur nach dem Vorhandensein geurteilt, war die Frage bei einem Spiel ohne PlayGo
ueberfluessig - und die Meldung bei einem Spiel mit eigener ``playgo-scenario.json`` falsch. Die Ende-zu-Ende-Pruefungen bauen echte Pakete
mit dem mitgelieferten Dump Forge: Aendert eine neue Fassung das erzeugte Muster, faellt es hier auf.
"""
from __future__ import annotations

import json
import shutil
import struct
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

PROJEKT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJEKT))

import pruefumgebung                                        # noqa: E402
pruefumgebung.umlenken("playgo_paketbau")

import PS5ImageConverter_Pro_FINAL_revised as APP           # noqa: E402
from ps5_validator.utils import forge_cli as fc             # noqa: E402
from ps5_validator.utils import playgo_paketbau as pp       # noqa: E402
from ps5_validator.utils import ps5_pkg_werkzeug as wz      # noqa: E402

GUI = APP.PS5ConverterGUI
MERKMAL = "sce_sys/playgo-scenario.json"
_EXE = fc.werkzeug_suchen([str(PROJEKT)])


def _tabelle(chunks: int = 1, name: "str | None" = None) -> bytes:
    """``name``: der Name des Chunks; Ort und Laenge des Namensblocks stehen bei 0xD0 (gemessen an Sonys und beiden gebauten Tabellen)."""
    daten = bytearray(400)
    daten[:4] = b"plgx"
    struct.pack_into("<H", daten, 0x0A, chunks)
    if name is not None:
        roh = name.encode("ascii") + b"\0"
        struct.pack_into("<II", daten, 0xD0, 0x130, len(roh))
        daten[0x130:0x130 + len(roh)] = roh
    return bytes(daten)


def _szenario(sprachen=None, *, anzahl: int = 1, text: str = "Scenario #0") -> bytes:
    """So schreiben beide Paketbauer die Datei (gemessen 17.12.2026)."""
    sprachen = sorted(pp.ALLE_SPRACHEN) if sprachen is None else list(sprachen)
    szenarien = [{"id": i, "type": "playmode", **{s: {"title": text, "description": text} for s in sprachen}} for i in range(anzahl)]
    return json.dumps({"scenarioCount": anzahl, "scenarioDefaultId": 0, "scenarioDefaultLanguage": sprachen[0], "scenarios": szenarien,
                       "chunkDefaultLanguage": sprachen[0], "chunkSupportedLanguages": sprachen}).encode("utf-8")


def _dateien(szenario: "bytes | None" = None, tabelle: "bytes | None" = None) -> "dict[str, bytes]":
    return {pp.SZENARIO: _szenario() if szenario is None else szenario, pp.TABELLE: _tabelle() if tabelle is None else tabelle}


class MusterTests(unittest.TestCase):
    def test_das_muster_des_paketbaus(self) -> None:
        self.assertEqual(31, len(pp.ALLE_SPRACHEN))
        self.assertTrue(pp.nur_vom_paketbau(_dateien()))

    def test_alles_andere_bleibt_eine_angabe_des_spiels(self) -> None:
        faelle = {
            "eigene Sprachen": _dateien(_szenario(["en-US", "de-DE", "fr-FR"])),
            "nur eine Sprache": _dateien(_szenario(["en-US"])),
            "eine Sprache doppelt statt einer anderen": _dateien(_szenario(sorted(pp.ALLE_SPRACHEN)[:-1] + ["en-US"])),
            "eine fremde Sprache mehr": _dateien(_szenario(sorted(pp.ALLE_SPRACHEN) + ["xx-XX"])),
            "zwei Szenarien": _dateien(_szenario(anzahl=2)),
            "Szenario mit eigenem Namen": _dateien(_szenario(text="Kampagne")),
            "mehrere Chunks": _dateien(tabelle=_tabelle(6)),
            "keine Tabelle": {pp.SZENARIO: _szenario()},
            "fremde Tabelle": _dateien(tabelle=b"x" * 400),
            "abgeschnittene Tabelle": _dateien(tabelle=b"plgx"),
            "keine Szenariodatei": {pp.TABELLE: _tabelle()},
            "leer": {},
        }
        for roh in (b"", b"{}", b"[]", b"null", b"\xff\xfe", b"{", b"[" * 100000,
                    b'{"scenarioCount":1,"scenarios":[1],"chunkSupportedLanguages":[[1]]}',
                    b'{"scenarioCount":1,"scenarios":{"a":1},"chunkSupportedLanguages":null}'):
            faelle["unbrauchbar %r" % roh[:30]] = _dateien(roh)
        for name, dateien in faelle.items():
            with self.subTest(fall=name):
                self.assertFalse(pp.nur_vom_paketbau(dateien))


class TabelleTests(unittest.TestCase):
    def test_nur_der_namenlose_einzige_chunk_heisst_ohne_chunk_ids(self) -> None:
        ragt_hinaus = bytearray(_tabelle(name=""))
        struct.pack_into("<II", ragt_hinaus, 0xD0, 0x130, 0x10000)
        faelle = {"Dump Forge ohne Chunk-IDs": (_tabelle(name=""), True), "Sony": (_tabelle(name="default"), False),
                  "LibProsperoPkg": (_tabelle(name="Chunk #0"), False), "zwei Chunks": (_tabelle(2, name=""), False),
                  "kein Namensblock": (_tabelle(), False), "Block ragt hinaus": (bytes(ragt_hinaus), False),
                  "abgeschnitten": (_tabelle(name="")[:0xD4], False), "leer": (b"", False), "fremd": (b"x" * 400, False)}
        for name, (daten, erwartet) in faelle.items():
            with self.subTest(fall=name):
                self.assertIs(erwartet, pp.tabelle_ohne_chunk_ids(daten))


class _Ordner(unittest.TestCase):
    def setUp(self) -> None:
        self.basis = Path(tempfile.mkdtemp(prefix="playgo_paketbau_"))
        self.addCleanup(shutil.rmtree, self.basis, True)

    def _spiel(self, name: str, dateien: "dict[str, bytes]") -> Path:
        spiel = self.basis / name
        (spiel / "sce_sys").mkdir(parents=True)
        (spiel / "eboot.bin").write_bytes(b"x")
        for datei, daten in dateien.items():
            (spiel / "sce_sys" / datei).write_bytes(daten)
        return spiel


class OrdnerTests(_Ordner):
    def test_aufgabe_1_und_die_paketseite_urteilen_nach_dem_inhalt(self) -> None:
        for name, dateien, erwartet in (("erzeugt", _dateien(), ""),
                                        ("eigene", _dateien(_szenario(["en-US", "de-DE"])), MERKMAL),
                                        ("nur_szenario", {pp.SZENARIO: b"{}"}, MERKMAL),
                                        ("ohne", {}, "")):
            spiel = str(self._spiel(name, dateien))
            with self.subTest(spiel=name):
                self.assertEqual(erwartet, GUI._titel_nutzt_playgo(spiel))
                self.assertEqual(erwartet, wz.playgo_erklaert_ordner(spiel))
                pfade = [{"path": p.relative_to(spiel).as_posix()} for p in Path(spiel).rglob("*") if p.is_file()]
                fakten = fc.quellfakten({"files": pfade}, spiel)
                self.assertEqual(erwartet, fakten.playgo_merkmal)
                self.assertEqual(not erwartet or name == "nur_szenario", fakten.paket_ein_chunk,
                                 "die Tabelle des Paketbaus nennt nur einen Chunk - das ist keine Tabelle des Spiels")
                self.assertEqual(name == "erzeugt", fakten.playgo_nur_paketbau, "nur dort liegen Dateien, die nichts sagen")
                self.assertEqual(name == "erzeugt", GUI._playgo_befund_im_ordner(spiel).nur_paketbau)

    def test_eigenes_szenario_mit_der_tabelle_eines_paketbaus_ohne_chunk_ids(self) -> None:
        """Gegenpruefung 17.12.2026: Das Spiel nennt seine Sprachen, aber keine Chunks; Forge gibt dem Paket einen. Entpackt lag diese
        Tabelle im Ordner, galt als die des Spiels - und vor dem naechsten Paketbau entfiel die Frage nach Sonys Tabelle."""
        for name, erwartet in (("", True), ("default", False), ("Chunk #0", False)):
            spiel = str(self._spiel("eigene_" + (name or "ohne").replace(" ", ""),
                                    _dateien(_szenario(["en-US", "de-DE"]), _tabelle(name=name))))
            with self.subTest(chunk=name):
                fakten = fc.quellfakten({"files": [{"path": "sce_sys/" + pp.SZENARIO}, {"path": "sce_sys/" + pp.TABELLE}]}, spiel)
                self.assertEqual((MERKMAL, False, erwartet), (fakten.playgo_merkmal, fakten.playgo_nur_paketbau, fakten.paket_ein_chunk))


class AprErkennungTests(_Ordner):
    """``_detect_apr_title``: Eine ``playgo-chunk.dat`` aus dem Paketbau macht aus einem Spiel ohne libSceAmpr keinen APR-Titel."""

    def test_die_tabelle_des_paketbaus_zaehlt_nur_mit_libsceampr(self) -> None:
        erzeugt, eigene = self._spiel("erzeugt", _dateien()), self._spiel("eigene", _dateien(_szenario(["en-US"])))
        for spiel, ohne_import, erwartet in ((erzeugt, True, False), (erzeugt, False, True), (eigene, True, True)):
            with self.subTest(spiel=spiel.name, ohne_import=ohne_import), \
                    mock.patch.object(GUI, "_ampr_mitschnitt_ohne_ampr_import", staticmethod(lambda _d, o=ohne_import: o)):
                self.assertIs(erwartet, GUI._detect_apr_title(str(spiel)))

    def test_ohne_lesbare_eboot_bin_bleibt_es_bei_der_datei(self) -> None:
        spiel = self._spiel("ohne_eboot", _dateien())
        (spiel / "eboot.bin").unlink()
        self.assertTrue(GUI._detect_apr_title(str(spiel)))
        self.assertFalse(GUI._detect_apr_title(str(self._spiel("ohne_playgo", {}))))


class PaketLesenTests(_Ordner):
    def _paket(self, eintraege: "list[tuple[int, int, bytes]]", *, groesse: "int | None" = None) -> str:
        """Ein kleinstes ``\\x7fFIH`` mit CNT: Kopf, Eintragstabelle, Inhalte (Aufbau wie ``pkg_reader`` ihn liest)."""
        cnt = bytearray(0x4000)
        cnt[:4] = b"\x7fCNT"
        struct.pack_into(">I", cnt, 0x10, len(eintraege))
        struct.pack_into(">I", cnt, 0x18, 0x1000)
        stelle = 0x2000
        for i, (nummer, marken, daten) in enumerate(eintraege):
            laenge = len(daten) if groesse is None else groesse
            struct.pack_into(">IIIIII", cnt, 0x1000 + 32 * i, nummer, 0, marken, 0, stelle, laenge)
            cnt[stelle:stelle + len(daten)] = daten
            stelle += len(daten) + 16
        fih = bytearray(0x10000)
        fih[:8] = b"\x7fFIH\x01\x00\x03\x00"
        struct.pack_into("<Q", fih, 0x58, len(fih))
        pfad = self.basis / "spiel.pkg"
        pfad.write_bytes(bytes(fih) + bytes(cnt))
        return str(pfad)

    def test_die_metadaten_des_pakets(self) -> None:
        paket = self._paket([(0x1001, 0, _tabelle()), (0x3000, 0, _szenario())])
        self.assertEqual({pp.SZENARIO, pp.TABELLE}, set(pp.lesen(paket)))
        self.assertEqual("", pp.merkmal_des_spiels(paket, ""))
        self.assertTrue(pp.befund(paket, "").nur_paketbau)
        paket = self._paket([(0x1001, 0, _tabelle()), (0x3000, 0, _szenario(["en-US", "de-DE"]))])
        self.assertEqual(pp.Befund(MERKMAL), pp.befund(paket, ""))

    def test_traegt_das_paket_die_datei_im_spiel_selbst_bleibt_es_dabei(self) -> None:
        paket = self._paket([(0x1001, 0, _tabelle()), (0x3000, 0, _szenario())])
        self.assertEqual(MERKMAL, pp.merkmal_des_spiels(paket, MERKMAL))

    def test_was_sich_nicht_lesen_laesst_ergibt_nichts(self) -> None:
        verschluesselt = self._paket([(0x3000, 0x80000000, _szenario(["en-US"]))])
        self.assertEqual({}, pp.lesen(verschluesselt))
        self.assertEqual("", pp.merkmal_des_spiels(verschluesselt, ""))
        self.assertEqual({}, pp.lesen(self._paket([(0x3000, 0, b"{}")], groesse=0xFFFFFFF0)), "keine 4 GB auf Zuruf")
        for roh in (b"", b"\x7fFIH", b"\x7fCNT" + bytes(5000), b"PK\x03\x04" + bytes(5000)):
            pfad = self.basis / "kaputt.pkg"
            pfad.write_bytes(roh)
            self.assertEqual({}, pp.lesen(str(pfad)))
        self.assertEqual({}, pp.lesen(str(self.basis / "fehlt.pkg")))
        self.assertEqual({}, pp.lesen(""))


_PARAM = {"contentId": "EP9999-PPSA99999_00-TESTSPIEL0000001", "titleId": "PPSA99999", "contentVersion": "01.000.000",
          "masterVersion": "01.00", "applicationCategoryType": 0, "applicationDrmType": "standard", "conceptId": "100000",
          "requiredSystemSoftwareVersion": "0x0200000000000000", "sdkVersion": "0x0200000000000000",
          "localizedParameters": {"defaultLanguage": "en-US", "en-US": {"titleName": "Testspiel"}}}


@unittest.skipUnless(_EXE, "fuer diese Plattform liegt keine Dump-Forge-Befehlszeile bei")
class EchtePaketeTests(_Ordner):
    """Vom Spiel zum ``.pkg`` zum Ordner zum Abbild: Jede Stufe sagt dasselbe ueber PlayGo."""

    def _gui(self) -> GUI:
        gui = GUI.__new__(GUI)
        gui.mkpfs_dir = str(PROJEKT / "MkPFS-1.1.0")
        gui._forge_befehlszeile = lambda: _EXE
        gui.is_running = False
        return gui

    def _kette(self, name: str, eigenes: "bytes | None") -> "tuple[dict[str, str], dict[str, bool], dict[str, bool]]":
        spiel = self._spiel(name, {} if eigenes is None else {pp.SZENARIO: eigenes})
        (spiel / "sce_sys" / "param.json").write_text(json.dumps(_PARAM), encoding="utf-8")
        (spiel / "daten.bin").write_bytes(b"abc" * 4000)
        paket = str(self.basis / (name + ".pkg"))
        fc.bauen(_EXE, str(spiel), paket)
        # Entpacken legt die Metadaten des Pakets nach sce_sys - hier ohne ffpfsc-pkg-tool (braucht .NET), mit denselben Dateien.
        entpackt = self.basis / (name + "_entpackt")
        shutil.copytree(spiel, entpackt)
        for datei, daten in pp.lesen(paket).items():
            (entpackt / "sce_sys" / datei).write_bytes(daten)
        self.assertTrue((entpackt / "sce_sys" / pp.SZENARIO).is_file() and (entpackt / "sce_sys" / pp.TABELLE).is_file(),
                        "jedes Paket traegt beide Dateien")
        quellen = {"pkg": paket, "ordner": str(entpackt)}
        for art in ("ffpkg", "exfat", "ffpfs", "ffpfsc"):
            quellen[art] = str(self.basis / (name + "." + art))
            lauf = subprocess.run([_EXE, "convert", str(entpackt), "--to", art, "-o", quellen[art]], capture_output=True)
            self.assertEqual(0, lauf.returncode, lauf.stderr[-400:])
        gui, merkmale, ein_chunk, nur_paketbau = self._gui(), {}, {}, {}
        for art, pfad in quellen.items():
            fakten = fc.quellfakten_lesen(_EXE, pfad)
            self.assertIsNotNone(fakten, art)
            merkmale[art] = gui._playgo_merkmal_der_quelle(pfad)
            self.assertEqual(merkmale[art], fakten.playgo_merkmal, "%s: Aufgabe 1 und Aufgabe 7 urteilen gleich" % art)
            ein_chunk[art] = fakten.paket_ein_chunk
            nur_paketbau[art] = fakten.playgo_nur_paketbau
            self.assertEqual(nur_paketbau[art], gui._playgo_befund_der_quelle(pfad).nur_paketbau, art)
        return merkmale, ein_chunk, nur_paketbau

    def test_ein_spiel_ohne_playgo_bleibt_auf_jeder_stufe_ohne(self) -> None:
        merkmale, ein_chunk, nur_paketbau = self._kette("ohne", None)
        self.assertEqual({art: "" for art in merkmale}, merkmale)
        self.assertEqual({art: True for art in ein_chunk}, ein_chunk)
        self.assertEqual({art: True for art in nur_paketbau}, nur_paketbau, "das Programm sagt, woher die Dateien stammen")

    def test_ein_spiel_mit_eigenen_sprachen_behaelt_den_hinweis_auf_jeder_stufe(self) -> None:
        merkmale, ein_chunk, nur_paketbau = self._kette("mit", _szenario(["en-US", "de-DE", "fr-FR"]))
        self.assertEqual({art: MERKMAL for art in merkmale}, merkmale)
        self.assertEqual({art: False for art in nur_paketbau}, nur_paketbau)
        self.assertEqual({art: True for art in ein_chunk}, ein_chunk, "keine Chunk-IDs im Spiel: auch das naechste Paket bekommt nur einen")

    def test_das_echte_entpacken_schreibt_dieselben_dateien(self) -> None:
        werkzeug = wz.werkzeug_suchen([str(PROJEKT)])
        if not werkzeug:
            self.skipTest("ffpfsc-pkg-tool liegt fuer diese Plattform nicht bei")
        spiel = self._spiel("echt", {})
        (spiel / "sce_sys" / "param.json").write_text(json.dumps(_PARAM), encoding="utf-8")
        paket, ziel = str(self.basis / "echt.pkg"), self.basis / "echt_entpackt"
        fc.bauen(_EXE, str(spiel), paket)
        try:
            wz.extrahieren(werkzeug, paket, str(ziel))
        except wz.Fehler as exc:
            self.skipTest("ffpfsc-pkg-tool laeuft hier nicht: %s" % exc)
        self.assertEqual(pp.lesen(paket), pp.lesen(str(ziel)))
        self.assertTrue(pp.nur_vom_paketbau(pp.lesen(str(ziel))))
        self.assertEqual("", GUI._titel_nutzt_playgo(str(ziel)))


if __name__ == "__main__":
    unittest.main()
