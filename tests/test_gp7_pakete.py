# -*- coding: utf-8 -*-
"""Gesamtpruefung 28.12.2026, Paketbau: mehrere Spiele im Archiv, Warnung zum Ergebnis, PS4-Quellen, zweite Startdatei (C1-C9)."""
from __future__ import annotations

import ast
import inspect
import json
import shutil
import struct
import subprocess
import sys
import tempfile
import textwrap
import unittest
import zipfile
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

PROJEKT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJEKT))
sys.path.insert(0, str(PROJEKT / "tests"))
sys.path.insert(0, str(PROJEKT / "MkPFS-1.1.0"))

import pruefumgebung                                        # noqa: E402,F401
import PS5ImageConverter_Pro_FINAL_revised as APP           # noqa: E402
from ps5_validator.utils import (abbild_strom, archiv_quelle, fake_signieren, forge_cli, i18n, pkg_plattform,  # noqa: E402
                                 pkg_quelle, ps4_paket_signieren, quellbericht, quelle_loeschen, spielbaum)
from mkpfs.exfat_writer import iter_exfat_image             # noqa: E402
from test_backport import baue_elf                          # noqa: E402
from test_ps4pkg_bibliothek import sfo_bauen                # noqa: E402

GUI = APP.PS5ConverterGUI
SIEBENZIP = archiv_quelle.siebenzip_suchen([str(PROJEKT)])
SPRACHEN = ("de", "en", "es", "it", "fr")
PS4_SFO = sfo_bauen({"TITLE_ID": "CUSA00001", "CATEGORY": "gd", "TITLE": "Probe", "APP_VER": "01.00", "VERSION": "01.00",
                     "CONTENT_ID": "UP0000-CUSA00001_00-PROBE00000000000"})
PS5_JSON = json.dumps({"titleId": "PPSA99999", "contentId": "EP9999-PPSA99999_00-TESTSPIEL0000001"}).encode()


def _elf4() -> bytes:
    daten = bytearray(baue_elf(ps5_sdk=0, ps4_sdk=0x07008001, plattform="ps4"))
    struct.pack_into("<H", daten, 0x10, 0xFE00)
    return bytes(daten)


def _schreiben(ordner: Path, dateien: "dict[str, bytes]") -> Path:
    for rel, daten in dateien.items():
        ziel = ordner.joinpath(*rel.split("/"))
        ziel.parent.mkdir(parents=True, exist_ok=True)
        ziel.write_bytes(daten)
    return ordner


def _ps4(ordner: Path, **mehr: bytes) -> Path:
    return _schreiben(ordner, {"sce_sys/param.sfo": PS4_SFO, "eboot.bin": _elf4(), "sce_sys/playgo-chunk.dat": b"plgo" * 40,
                               "data/a.dat": b"a" * 3000, **mehr})


def _ps5(ordner: Path, **mehr: bytes) -> Path:
    return _schreiben(ordner, {"sce_sys/param.json": PS5_JSON, "eboot.bin": baue_elf(), "data/a.dat": b"a" * 3000, **mehr})


def _abbild(ordner: Path, ziel: Path) -> Path:
    with open(ziel, "wb") as fh:
        fh.write(b"".join(iter_exfat_image(ordner)))
    return ziel


def _gui() -> "GUI":
    g = GUI.__new__(GUI)
    g._log = []
    g._append_to_log = g._log.append
    g._t = lambda schluessel, **w: i18n.translate("de", schluessel, **w)
    return g


class _Ablage(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.w = Path(tmp.name) / "arbeit" / "tief"
        self.w.mkdir(parents=True)


# ---------------------------------------------------------------- C1
class NebenDemSpielTests(_Ablage):
    def test_zweites_spiel_wird_genannt(self) -> None:
        namen = ["A/", "A/eboot.bin", "A/sce_sys/param.json", "B/eboot.bin", "B/sce_sys/param.sfo", "B/data/x.dat"]
        self.assertEqual((["B"], 0), archiv_quelle.neben_dem_spiel_namen(namen, "A"))

    def test_tief_und_mit_rueckstrich(self) -> None:
        namen = ["x\\A\\eboot.bin", "x\\A\\sce_sys\\param.json", "x\\y\\B\\sce_sys\\param.json"]
        self.assertEqual((["x/y/B"], 0), archiv_quelle.neben_dem_spiel_namen(namen, "x/A"))

    def test_beiwerk_zaehlt_nicht(self) -> None:
        namen = ["A/eboot.bin", "gruppe.nfo", "gruppe.sfv", "Thumbs.db", "__MACOSX/A/._eboot.bin", "liesmich.TXT", ".DS_Store"]
        self.assertEqual(([], 0), archiv_quelle.neben_dem_spiel_namen(namen, "A"))

    def test_andere_dateien_werden_gezaehlt(self) -> None:
        namen = ["A/eboot.bin", "update.pkg", "Fix/eboot.bin", "Fix/lib.prx"]
        self.assertEqual(([], 3), archiv_quelle.neben_dem_spiel_namen(namen, "A"))

    def test_spiel_an_der_wurzel_hat_nichts_daneben(self) -> None:
        self.assertEqual(([], 0), archiv_quelle.neben_dem_spiel_namen(["eboot.bin", "x/sce_sys/param.json"], ""))
        self.assertEqual(([], 0), archiv_quelle.neben_dem_spiel(str(self.w), str(self.w)))

    def test_namensanfang_ist_kein_ordner(self) -> None:
        self.assertEqual((["Spiel2"], 0), archiv_quelle.neben_dem_spiel_namen(
            ["Spiel/eboot.bin", "Spiel2/sce_sys/param.json", "Spiel2/eboot.bin"], "Spiel"))

    def test_entpackt_wie_aus_der_liste(self) -> None:
        _ps5(self.w / "aus" / "A")
        _ps4(self.w / "aus" / "B")
        (self.w / "aus" / "mehr.pkg").write_bytes(b"p" * 10)
        self.assertEqual((["B"], 1), archiv_quelle.neben_dem_spiel(str(self.w / "aus"), str(self.w / "aus" / "A")))


class _LoeschLage(_Ablage):
    def setUp(self) -> None:
        super().setUp()
        self.archiv = self.w / "Sammlung.zip"
        self.archiv.write_bytes(b"PK" * 50)
        self.ergebnis = self.w / "aus" / "A.pkg"
        self.ergebnis.parent.mkdir()
        self.ergebnis.write_bytes(b"e" * 50)
        self.g = _gui()
        self.g._lauf_quelle_loeschen = True

    def _loeschen(self) -> bool:
        return self.g._quelle_nach_erfolg_loeschen(str(self.archiv), str(self.ergebnis),
                                                   quelle_loeschen.stempel_nehmen(str(self.archiv)))


class QuelleBleibtTests(_LoeschLage):
    def test_archiv_mit_zweitem_spiel_bleibt(self) -> None:
        self.g._archiv_rest_merken(str(self.archiv), "C:/tmp/A", (["B"], 0))
        self.assertTrue(any("mehrere Spiele" in z and "„A“" in z and "B" in z for z in self.g._log), self.g._log)
        self.assertFalse(self._loeschen())
        self.assertTrue(self.archiv.exists(), "Das zweite Spiel ist mit dem Archiv weg.")
        self.assertTrue(any("mehr als dieses Spiel" in z for z in self.g._log), self.g._log)

    def test_archiv_mit_anderen_dateien_bleibt_ohne_hinweis_auf_spiele(self) -> None:
        self.g._archiv_rest_merken(str(self.archiv), "C:/tmp/A", ([], 3))
        self.assertEqual([], self.g._log)
        self.assertFalse(self._loeschen())
        self.assertTrue(self.archiv.exists())

    def test_archiv_nur_mit_dem_spiel_wird_geloescht(self) -> None:
        self.g._archiv_rest_merken(str(self.archiv), "C:/tmp/A", ([], 0))
        self.assertTrue(self._loeschen())
        self.assertFalse(self.archiv.exists())

    def test_ergebnis_mit_warnung_laesst_die_quelle_stehen(self) -> None:
        self.g._ergebnis_warnung_merken(str(self.ergebnis), True)
        self.assertFalse(self._loeschen())
        self.assertTrue(self.archiv.exists())
        self.assertTrue(any("Warnung" in z for z in self.g._log), self.g._log)

    def test_ein_neuer_lauf_ohne_warnung_hebt_die_sperre_auf(self) -> None:
        self.g._ergebnis_warnung_merken(str(self.ergebnis), True)
        self.g._ergebnis_warnung_merken(str(self.ergebnis), False)
        self.assertTrue(self._loeschen())

    def test_die_texte_stehen_in_fuenf_sprachen(self) -> None:
        for schluessel in ("quelle_loeschen.grund.archiv_mehr", "quelle_loeschen.grund.ergebnis_warnung",
                           "quelle.archiv_weitere_spiele", "bericht.ps4", "bericht.playgo_chunk_angaben"):
            texte = {s: i18n.translate(s, schluessel, spiel="A", liste="B", datei="c") for s in SPRACHEN}
            with self.subTest(schluessel=schluessel):
                self.assertEqual(5, len(set(texte.values())), texte)
                self.assertNotIn(schluessel, texte.values())


# ---------------------------------------------------------------- C3, C4, C6, C9
class ZweiSpieleImArchivTests(_Ablage):
    """Der ganze Weg: wirklich entpacken (oder als Schattenordner anlegen), dann "Quelle nach Erfolg loeschen"."""

    def _archiv(self, endung: str, *spiele: str) -> Path:
        quelle = self.w / "q"
        for name in spiele:
            _ps5(quelle / name)
        archiv = self.w / ("Sammlung" + endung)
        if endung == ".zip":
            with zipfile.ZipFile(archiv, "w") as z:
                for datei in sorted(p for p in quelle.rglob("*") if p.is_file()):
                    z.write(datei, datei.relative_to(quelle).as_posix())
        else:
            subprocess.run([SIEBENZIP, "a", str(archiv), str(quelle) + "/*", "-bso0", "-bsp0"], check=True, stdin=subprocess.DEVNULL,
                           creationflags=0x08000000 if sys.platform == "win32" else 0)
        shutil.rmtree(quelle)
        return archiv

    def _lauf(self, archiv: Path, schatten: bool) -> "tuple[GUI, str]":
        g = _gui()
        g._lauf_quelle_loeschen, g.is_running = True, True
        g._archiv_herkunft, g._archiv_schatten = {}, {}
        (self.w / "temp").mkdir(exist_ok=True)
        g._get_runtime_temp_dir = lambda anlegen=True: str(self.w / "temp")
        g._load_setting = lambda _k, vorgabe=None: vorgabe
        g._set_status = lambda _t: None
        spiel, _ordner, fehler = g._archiv_blockierend_entpacken(str(archiv), schatten=schatten)
        self.assertEqual("", fehler)
        self.assertEqual(schatten, bool(g._archiv_schatten_info(spiel)), "der andere Entpackweg")
        ergebnis = self.w / "fertig.exfat"
        ergebnis.write_bytes(b"e" * 50)
        quelle = g._quelle_zum_loeschen(spiel)
        self.assertEqual(str(archiv), quelle)
        g._quelle_nach_erfolg_loeschen(quelle, str(ergebnis), quelle_loeschen.stempel_nehmen(quelle))
        return g, spiel

    def test_das_archiv_bleibt_auf_jedem_weg(self) -> None:
        for endung, schatten in ((".zip", True), (".zip", False), (".7z", False)):
            if endung == ".7z" and not SIEBENZIP:
                continue
            with self.subTest(endung=endung, schatten=schatten):
                archiv = self._archiv(endung, "A_PPSA00001", "B_PPSA00002")
                g, _spiel = self._lauf(archiv, schatten)
                self.assertTrue(archiv.exists(), "Das zweite Spiel ist mit dem Archiv weg.")
                self.assertTrue(any("mehrere Spiele" in z for z in g._log), g._log)
                archiv.unlink()

    def test_ein_archiv_mit_einem_spiel_geht_wie_gewollt(self) -> None:
        for schatten in (True, False):
            with self.subTest(schatten=schatten):
                archiv = self._archiv(".zip", "A_PPSA00001")
                self._lauf(archiv, schatten)
                self.assertFalse(archiv.exists())


class AufrufstellenTests(unittest.TestCase):
    """Die Haken eines PS4-Spiels schaltet der Lauf ab, bevor er etwas fragt oder baut - Einzellauf und Sammelkonvertierung."""

    def test_beide_laeufe_fragen_nach_ps4(self) -> None:
        for name in ("_run_engine_thread", "_run_flexible_conversion"):
            aufrufe = [k for k in ast.walk(ast.parse(textwrap.dedent(inspect.getsource(getattr(GUI, name)))))
                       if isinstance(k, ast.Call) and getattr(k.func, "attr", "") == "_ps4_haken_abschalten"]
            with self.subTest(lauf=name):
                self.assertEqual(1, len(aufrufe))


class QuelleIstPs4Tests(_Ablage):
    def test_ordner(self) -> None:
        self.assertTrue(pkg_plattform.quelle_ist_ps4(str(_ps4(self.w / "p4"))))
        self.assertFalse(pkg_plattform.quelle_ist_ps4(str(_ps5(self.w / "p5"))))

    def test_abbild(self) -> None:
        a4 = _abbild(_ps4(self.w / "p4"), self.w / "p4.exfat")
        a5 = _abbild(_ps5(self.w / "p5"), self.w / "p5.exfat")
        self.assertTrue(pkg_plattform.quelle_ist_ps4(str(a4)))
        self.assertFalse(pkg_plattform.quelle_ist_ps4(str(a5)))

    def test_abbild_mit_ergaenzter_param_json(self) -> None:
        """Das Programm ergaenzt PS4-Abbildern eine ``param.json``, sonst starten sie nicht - sie bleiben PS4."""
        spiel = _ps4(self.w / "p4")
        (spiel / "sce_sys" / "param.json").write_text(json.dumps({"titleId": "CUSA00001"}), encoding="utf-8")
        self.assertTrue(pkg_plattform.quelle_ist_ps4(str(_abbild(spiel, self.w / "p4.exfat"))))

    def test_ps5_mit_param_sfo_bleibt_ps5(self) -> None:
        spiel = _ps5(self.w / "p5", **{"sce_sys/param.sfo": sfo_bauen({"TITLE_ID": "PPSA99999", "CATEGORY": "gd"})})
        self.assertFalse(pkg_plattform.quelle_ist_ps4(str(_abbild(spiel, self.w / "p5.exfat"))))

    def test_im_zweifel_nein_und_nie_eine_ausnahme(self) -> None:
        kaputt = self.w / "kaputt.exfat"
        kaputt.write_bytes(b"\0" * 5000)
        for pfad in ("", str(self.w / "gibt es nicht"), str(kaputt), str(self.w)):
            with self.subTest(pfad=pfad):
                self.assertFalse(pkg_plattform.quelle_ist_ps4(pfad))


class QuellFaktenTests(unittest.TestCase):
    def test_ps4_verlangt_keinen_einbau(self) -> None:
        fakten = forge_cli.QuellFakten(ps4=True, dlc_vorhanden=True, playgo_merkmal="sce_sys/playgo-chunk.dat", firmware="99.00")
        self.assertFalse(fakten.dlc_fehlt)
        self.assertFalse(fakten.playgo_fehlt)
        self.assertFalse(fakten.backport_noetig("12.00"))
        gleich = forge_cli.QuellFakten(dlc_vorhanden=True, playgo_merkmal="sce_sys/playgo-chunk.dat")
        self.assertTrue(gleich.dlc_fehlt)
        self.assertTrue(gleich.playgo_fehlt)

    def test_bericht_zu_ps4_ist_eine_zeile(self) -> None:
        t = lambda k, **w: i18n.translate("de", k, **w)           # noqa: E731
        zeilen = quellbericht.zeilen(forge_cli.QuellFakten(ps4=True, playgo_merkmal="sce_sys/playgo-chunk.dat"), t)
        self.assertEqual(1, len(zeilen), zeilen)
        self.assertIn("PS4-Spiel", zeilen[0].text)
        self.assertEqual(quellbericht.STUFE_HINWEIS, zeilen[0].stufe)

    def test_chunk_angaben_ohne_tabelle(self) -> None:
        self.assertEqual("", forge_cli._chunk_angaben_in(["sce_sys/playgo-chunk.dat"]))
        angaben = [p for p in forge_cli.PLAYGO_TABELLEN if p != "sce_sys/playgo-chunk.dat"]
        self.assertTrue(angaben, "Es gibt keine Angaben ohne Tabelle mehr - der Test misst nichts.")
        self.assertEqual(angaben[0], forge_cli._chunk_angaben_in(["./" + angaben[0].replace("/", "\\")]))
        self.assertEqual("", forge_cli._chunk_angaben_in([angaben[0], "sce_sys/playgo-chunk.dat"]), "Die eigene Tabelle zaehlt.")

    def test_bericht_nennt_die_chunk_angaben_statt_nichts_noetig(self) -> None:
        t = lambda k, **w: i18n.translate("de", k, **w)           # noqa: E731
        fakten = forge_cli.QuellFakten(chunk_angaben="titlechunks.json")
        text = "\n".join(z.text for z in quellbericht.zeilen(fakten, t, paket=True) if z.schluessel == "playgo")
        self.assertIn("titlechunks.json", text)
        self.assertNotIn("nichts nötig", text)


class ForgeSchalterTests(_Ablage):
    def _argumente(self, quelle: Path) -> "list[str]":
        gesehen: "list[list[str]]" = []

        def _halt(argumente, *_a, **_k):
            gesehen.append([str(a) for a in argumente])
            raise RuntimeError("genug gesehen")

        with mock.patch.object(forge_cli, "convert_argumente", side_effect=lambda q, z, **k: _halt([repr(sorted(k.items()))])):
            with self.assertRaises(RuntimeError):
                forge_cli.bauen(sys.executable, str(quelle), str(self.w / "aus.pkg"), backport_entfernen=True, sony_metadaten=True)
        return gesehen[0]

    def test_ps4_bekommt_weder_backport_noch_sony_schalter(self) -> None:
        text = self._argumente(_ps4(self.w / "p4"))[0]
        self.assertNotIn("True", text.split("backport_entfernen")[1][:12], text)
        self.assertNotIn("True", text.split("sony_metadaten")[1][:12], text)

    def test_ps5_behaelt_sie(self) -> None:
        text = self._argumente(_ps5(self.w / "p5"))[0]
        self.assertIn("('backport_entfernen', True)", text)


class HakenTests(_Ablage):
    def _g(self):
        g = _gui()
        g._lauf_variablen = None
        for name, _a, _z in GUI._BATCH_EMULATOREN:
            setattr(g, name, SimpleNamespace(get=lambda: True))
        return g

    def test_ps4_schaltet_nur_den_stand_des_laufs_ab(self) -> None:
        g = self._g()
        self.assertTrue(g._ps4_haken_abschalten(str(_ps4(self.w / "p4"))))
        self.assertEqual({name: False for name, _a, _z in GUI._BATCH_EMULATOREN}, g._lauf_variablen)
        self.assertTrue(g.ampr_integrate_var.get(), "Das Kaestchen im Fenster bleibt, wie der Nutzer es gesetzt hat.")
        self.assertEqual(1, sum("PS4-Spiel" in z for z in g._log), g._log)

    def test_ps5_bleibt_unberuehrt(self) -> None:
        g = self._g()
        self.assertFalse(g._ps4_haken_abschalten(str(_ps5(self.w / "p5"))))
        self.assertIsNone(g._lauf_variablen)
        self.assertEqual([], g._log)

    def test_playgo_und_dlc_sind_bei_ps4_kein_befund(self) -> None:
        g = _gui()
        spiel = _ps4(self.w / "p4", **{"dlc00/eboot.bin": b"x" * 100})
        self.assertEqual("", g._playgo_befund_der_quelle(str(spiel)).merkmal)
        self.assertEqual("", g._dlc_merkmal_der_quelle(str(spiel)))


# ---------------------------------------------------------------- C5
class ZweiteStartdateiTests(_Ablage):
    def test_regel(self) -> None:
        for rel in ("tllr-boot.bin", "eboot.bin", "sub/eboot2.bin", "sub/x.prx", "SUB\\EBOOT.BIN"):
            with self.subTest(rel=rel):
                self.assertTrue(fake_signieren.ist_ausfuehrbar(rel))
        for rel in ("data/level.bin", "sub/tllr-boot.bin", "data\\x.bin", "a.dat"):
            with self.subTest(rel=rel):
                self.assertFalse(fake_signieren.ist_ausfuehrbar(rel))

    def test_im_ordner_gefunden_und_eine_datendatei_nicht(self) -> None:
        elf = bytearray(baue_elf())
        struct.pack_into("<H", elf, 0x10, fake_signieren.ET_SCE_EXEC_ASLR)
        spiel = _ps5(self.w / "p5", **{"tllr-boot.bin": bytes(elf), "daten.bin": b"\0" * 9000, "data/x.bin": bytes(elf)})
        (spiel / "eboot.bin").write_bytes(bytes(elf))
        self.assertEqual(["eboot.bin", "tllr-boot.bin"], fake_signieren.unsignierte_finden(str(spiel)))

    def test_im_ueberlagerungsordner_liegt_nur_das_programm(self) -> None:
        """``daten.bin`` im Stamm kann viele GB gross sein - in den kleinen Ordner gehoert nur, was ein Programm ist."""
        spiel = _ps5(self.w / "p5", **{"tllr-boot.bin": b"\x7fELF" + bytes(200), "daten.bin": b"\0" * 9000})
        abbild = _abbild(spiel, self.w / "p5.exfat")
        with spielbaum.ExfatBaum(str(abbild)) as baum:
            abgelegt, _n = abbild_strom.schatten_fuellen(baum, str(self.w / "schatten"))
        self.assertIn("tllr-boot.bin", abgelegt)
        self.assertNotIn("daten.bin", abgelegt)

    def test_ps4_paketweg_fragt_mit_dem_ganzen_pfad(self) -> None:
        gefragt: "list[str]" = []
        eintrag = SimpleNamespace(rel="data/groß.bin", groesse=10_000)
        with mock.patch.object(fake_signieren, "ist_ausfuehrbar", side_effect=lambda r: gefragt.append(r) or False):
            ps4_paket_signieren.unsignierte_im_baum([eintrag])
        self.assertEqual(["data/groß.bin"], gefragt)


# ---------------------------------------------------------------- C7, C8
class VorpruefungTests(_Ablage):
    def test_sammlung_vollstaendiger_spiele_warnt_nicht(self) -> None:
        g = _gui()
        _ps5(self.w / "S" / "A")
        _ps5(self.w / "S" / "B")
        g._batch_sources = [str(self.w / "S" / "A"), str(self.w / "S" / "B")]
        self.assertEqual([], g._missing_critical_dump_files("batch_convert", str(self.w / "S")))

    def test_sammlung_nennt_das_unvollstaendige_spiel(self) -> None:
        g = _gui()
        _ps5(self.w / "S" / "A")
        _ps5(self.w / "S" / "B")
        (self.w / "S" / "B" / "eboot.bin").unlink()
        g._batch_sources = [str(self.w / "S" / "A"), str(self.w / "S" / "B")]
        self.assertEqual(["B (eboot.bin)"], g._missing_critical_dump_files("batch_convert", str(self.w / "S")))

    def test_ps4_ohne_param_json_ist_beim_ziel_paket_vollstaendig(self) -> None:
        g = _gui()
        _ps4(self.w / "S" / "P")
        g._batch_sources = [str(self.w / "S" / "P")]
        g._preflight_zielformat = pkg_quelle.ZIEL_PAKET
        self.assertEqual([], g._missing_critical_dump_files("batch_convert", str(self.w / "S")))
        g._preflight_zielformat = "exfat"
        self.assertEqual(["P (sce_sys/param.json)"], g._missing_critical_dump_files("batch_convert", str(self.w / "S")))

    def test_platz_fuer_ein_paket_ohne_arbeitskopie(self) -> None:
        """Mit einem Haken (PlayGo) verlangte die Pruefung beim Ziel ``.pkg`` Platz fuer eine Kopie, die nie entsteht."""
        werte = {}
        for haken in (False, True):
            g = _gui()
            g._integration_gewuenscht = lambda haken=haken: haken
            g._integration_gewaehlt = g._integration_gewuenscht
            g._quellgroesse_ermitteln = lambda _src: 5 * 1024 ** 3
            quelle = _ps5(self.w / "p5")
            werte[haken] = g._platzbedarf_je_quelle(str(quelle), pkg_quelle.ZIEL_PAKET)
        self.assertGreater(werte[False][1], 0, "Ohne Zahl misst der Vergleich nichts.")
        self.assertEqual(werte[False], werte[True])


if __name__ == "__main__":
    unittest.main()
