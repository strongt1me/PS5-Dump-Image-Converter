# -*- coding: utf-8 -*-
"""Gesamtpruefung 28.12.2026, Aufgaben zweiter Teil: DLC-Ordner im Bericht (F11), Asset-Pack mit Leser (F12), Hilfe zu --ampr-lib (F13),
Ausgabename bei Abbildern (F14), Vorabpruefung (F15), lange Titel beim Ziel .pkg (F16)."""
from __future__ import annotations

import json
import re
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

PROJEKT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJEKT))
sys.path.insert(0, str(PROJEKT / "MkPFS-1.1.0"))

from mkpfs import exfat_writer                              # noqa: E402

import pruefumgebung                                        # noqa: E402
pruefumgebung.umlenken("gp7_ausgabename")
import PS5ImageConverter_Pro_FINAL_revised as APP           # noqa: E402
from ps5_validator.utils import ausgabename as an            # noqa: E402
from ps5_validator.utils import forge_cli, i18n              # noqa: E402
from ps5_validator.utils import param_manifest               # noqa: E402
from ps5_validator.utils import pkg_quelle, quellbericht     # noqa: E402
from ps5_validator.utils import spielbaum as sb              # noqa: E402
from ps5_validator.utils import ufs2_schreiber as us         # noqa: E402
from test_ps4pkg_bibliothek import sfo_bauen                 # noqa: E402

GUI = APP.PS5ConverterGUI
SPRACHEN = ("de", "en", "es", "it", "fr")
VORLAGE = "{title} [{title_id}]"


def _t(schluessel: str, **w) -> str:
    return schluessel + ("|" + ",".join("%s=%s" % kv for kv in sorted(w.items())) if w else "")


class _MitOrdner(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory(prefix="gp7_name_")
        self.addCleanup(tmp.cleanup)
        self.t = Path(tmp.name)

    def gui(self, vorlage: str = VORLAGE) -> "APP.PS5ConverterGUI":
        g = GUI.__new__(GUI)
        g._t = _t
        g.log = []
        g._append_to_log = g.log.append
        g._load_setting = lambda k, d=None: vorlage if k == GUI._AUSGABE_VORLAGE_SETTING else d
        g._cli_ausgabe_vorlage = None
        g._assetpack_gewaehlt = lambda: False
        g.mkpfs_dir = str(PROJEKT / "MkPFS-1.1.0")
        g.is_running = True
        g._cli_mode = True
        g.root = None
        return g

    def spiel(self, ordner: str = "Dump_Nr_1", titel: str = "Mein Spiel", kennung: str = "PPSA00001") -> Path:
        q = self.t / ordner
        (q / "sce_sys").mkdir(parents=True)
        param = param_manifest.create_default_param(title_id=kennung, content_id="UP0000-%s_00-0000000000000000" % kennung)
        param["localizedParameters"] = {"defaultLanguage": "en-US", "en-US": {"titleName": titel}}
        (q / "sce_sys" / "param.json").write_text(json.dumps(param), encoding="utf-8")
        (q / "eboot.bin").write_bytes(b"ELF" * 999)
        return q

    def exfat(self, quelle: Path, name: str) -> Path:
        ziel = self.t / name
        exfat_writer.write_exfat_image(quelle, ziel)
        return ziel

    def ffpkg(self, quelle: Path, name: str) -> Path:
        ziel = self.t / name
        with sb.OrdnerBaum(str(quelle)) as baum:
            dateien = [(d.rel, d.groesse, d.lesen) for d in baum.dateien()]
            us.planen(dateien, (), profil=us.Ufs2Profil(32768, 4096, 4096, 8, 0)).schreiben(str(ziel))
        return ziel


class AbbildNameTests(_MitOrdner):
    """F14: Aus einem Abbild kamen keine Angaben - trotz Vorlage blieb der Name der Quelle."""

    def test_die_vorlage_gilt_fuer_exfat_und_ffpkg(self) -> None:
        q = self.spiel()
        for bauen, name in ((self.exfat, "Quelle_A.exfat"), (self.ffpkg, "Quelle_B.ffpkg")):
            with self.subTest(format=name):
                pfad = str(bauen(q, name))
                g = self.gui()
                self.assertEqual("Mein Spiel [PPSA00001]", g._ausgabe_stamm(pfad, Path(name).stem, "ffpfsc"), g.log)
                self.assertFalse([z for z in g.log if "ohne_angaben" in z], g.log)

    def test_ffpfsc_und_ffpfs_lesen_den_virtuellen_leser(self) -> None:
        for endung in (".ffpfsc", ".ffpfs"):
            pfad = self.t / ("Quelle" + endung)
            pfad.write_bytes(b"x")
            g = self.gui()
            with self.subTest(endung=endung), mock.patch.object(
                    g, "_extract_meta_from_ffpfsc_virtual", return_value=({"title": "Aus dem PFS", "title_id": "PPSA00002"}, None)):
                self.assertEqual("Aus dem PFS [PPSA00002]", g._ausgabe_stamm(str(pfad), "Quelle", "exfat"))

    def test_die_datei_ist_danach_wieder_zu(self) -> None:
        pfad = self.exfat(self.spiel(), "Zu.exfat")
        self.gui()._angaben_der_quelle(str(pfad))
        pfad.unlink()                                # unter Windows nur moeglich, wenn niemand sie offen haelt
        self.assertFalse(pfad.exists())

    def test_unlesbares_abbild_behaelt_den_namen_der_quelle(self) -> None:
        for endung in (".exfat", ".ffpfsc", ".ffpfs", ".ffpkg"):
            pfad = self.t / ("Kaputt" + endung)
            pfad.write_bytes(b"\0" * 4096)
            with self.subTest(endung=endung):
                self.assertEqual("Kaputt", self.gui()._ausgabe_stamm(str(pfad), "Kaputt", "exfat"))

    def test_ordner_und_vorgabe_wie_bisher(self) -> None:
        q = self.spiel()
        self.assertEqual("Mein Spiel [PPSA00001]", self.gui()._ausgabe_stamm(str(q), q.name, "exfat"))
        g = self.gui(an.STANDARD)
        g._angaben_der_quelle = mock.Mock(side_effect=AssertionError("ohne Vorlage wird nichts gelesen"))
        self.assertEqual("x", g._ausgabe_stamm(str(q), "x", "exfat"))
        g._angaben_der_quelle.assert_not_called()


class Ps4AbbildTests(_MitOrdner):
    """Nachtrag: Bei einer .ffpkg wirkte die param.sfo nie - der Aufruf ging ins Leere, und die Ausnahme verschwand."""

    def _ps4(self) -> Path:
        q = self.spiel("PS4_Dump", titel="Knappe Datei", kennung="CUSA00001")
        param = {"titleId": "CUSA00001", "localizedParameters": {"defaultLanguage": "en-US", "en-US": {"titleName": "Probe"}}}
        (q / "sce_sys" / "param.json").write_text(json.dumps(param), encoding="utf-8")
        (q / "sce_sys" / "param.sfo").write_bytes(sfo_bauen({
            "TITLE_ID": "CUSA00001", "CATEGORY": "gd", "TITLE": "Probe", "APP_VER": "01.04", "VERSION": "01.00",
            "CONTENT_ID": "UP0000-CUSA00001_00-PROBE00000000000"}))
        return q

    def test_fassung_und_kategorie_kommen_aus_der_param_sfo(self) -> None:
        q = self._ps4()
        soll = {"version": "01.04", "category": "gd", "content_id": "UP0000-CUSA00001_00-PROBE00000000000", "title_id": "CUSA00001"}
        for pfad in (q, self.exfat(q, "A.exfat"), self.ffpkg(q, "B.ffpkg")):
            with self.subTest(quelle=pfad.name):
                angaben = self.gui()._angaben_der_quelle(str(pfad))
                self.assertEqual(soll, {k: angaben.get(k) for k in soll})

    def test_eine_kaputte_param_sfo_laesst_die_param_json_gelten(self) -> None:
        q = self._ps4()
        for kaputt in (b"", b"\0PSF", b"\0PSF" + b"\xff" * 40, b"x" * 400):
            (q / "sce_sys" / "param.sfo").write_bytes(kaputt)
            with self.subTest(laenge=len(kaputt)):
                self.assertEqual("CUSA00001", self.gui()._angaben_der_quelle(str(self.ffpkg(q, "C%d.ffpkg" % len(kaputt)))).get("title_id"))

    def test_das_packverfahren_steht_nur_im_namen_wenn_gepackt_wird(self) -> None:
        ps5, ps4 = self.spiel(), self._ps4()
        for quelle, zielformat, soll in ((ps5, "exfat", "PPSA00001 lz4"), (ps5, "pkg", "PPSA00001"), (ps4, "exfat", "CUSA00001"),
                                         (self.exfat(ps4, "D.exfat"), "ffpfsc", "CUSA00001")):
            with self.subTest(quelle=quelle.name, ziel=zielformat):
                g = self.gui("{title_id} {pack}")
                g._assetpack_gewaehlt, g._ampr_pack_verfahren = (lambda: True), (lambda: "lz4")
                self.assertEqual(soll, g._ausgabe_stamm(str(quelle), "x", zielformat), g.log)


class VorabpruefungTests(_MitOrdner):
    """F15: Bei einem Paket und in der Sammelkonvertierung zaehlte der Dateiname der Quelle."""

    LANG = "UP0000-PPSA00001_00-0000000000000000-A0100-V0100-und-noch-ein-sehr-langer-Zusatz"

    def _warnungen(self, g, mode: str, quelle: str, ziel: str) -> list:
        _fehler, warnungen = g._vorab_befunde(mode, quelle, str(self.t), ziel)
        return [w for w in warnungen if "vorab_name_lang" in w]

    def test_paket_mit_langem_dateinamen_warnt_nicht(self) -> None:
        pfad = self.t / (self.LANG + ".pkg")
        pfad.write_bytes(b"x")
        g = self.gui(an.STANDARD)
        paket = types.SimpleNamespace(titelname="Kurzer Titel", title_id="PPSA00001", plattform=pkg_quelle.PS5)
        with mock.patch.object(g, "_pkg_quelle_lesen", return_value=paket):
            self.assertEqual([], self._warnungen(g, "universal_convert", str(pfad), "exfat"))
            g._batch_sources = [str(pfad)]
            self.assertEqual([], self._warnungen(g, "batch_convert", "", "exfat"))

    def test_ordner_mit_langem_namen_warnt_weiter_und_die_vorlage_hilft(self) -> None:
        q = self.spiel(self.LANG)
        g = self.gui(an.STANDARD)
        g._batch_sources = [str(q)]
        self.assertEqual(1, len(self._warnungen(g, "batch_convert", "", "exfat")))
        g = self.gui()
        g._batch_sources = [str(q)]
        self.assertEqual([], self._warnungen(g, "batch_convert", "", "exfat"))

    def test_ordner_nach_ordner_rechnet_keinen_namen(self) -> None:
        """Dort gilt die Vorlage nicht - im Protokoll stand ein Name, den es nie gab."""
        q = self.spiel()
        g = self.gui()
        self._warnungen(g, "pack_folder", str(q), "folder")
        self.assertFalse([z for z in g.log if "nach_vorlage" in z], g.log)


class LangerTitelTests(_MitOrdner):
    """F16: Beim Ziel .pkg fiel die Title-ID weg - zwei Fassungen eines Spiels ergaben denselben Namen."""

    TITEL = "The Extremely Long Adventure of the Brave Little Converter Directors Cut"

    def test_die_grenze_ist_die_von_dump_forge(self) -> None:
        self.assertEqual(pkg_quelle.STAMM_GRENZE, an.grenze_fuer(pkg_quelle.ZIEL_PAKET))
        self.assertIsNone(an.grenze_fuer("folder"))

    def test_zwei_fassungen_behalten_ihre_kennung(self) -> None:
        namen = set()
        for kennung in ("PPSA00001", "PPSA00002"):
            q = self.spiel("D" + kennung, self.TITEL, kennung)
            name = self.gui("{title} [{title_id}] v{version}")._paket_ziel_stamm(str(q))
            self.assertLessEqual(len(name.encode("utf-8")), 63)
            self.assertIn(kennung, name)
            namen.add(name)
        self.assertEqual(2, len(namen))

    def test_auch_von_paket_nach_ordner(self) -> None:
        pfad = self.t / "a.pkg"
        pfad.write_bytes(b"x")
        g = self.gui("{title} [{title_id}] v{version}")
        paket = types.SimpleNamespace(titelname=self.TITEL, title_id="PPSA00001", plattform=pkg_quelle.PS5)
        angaben = {"title": self.TITEL, "title_id": "PPSA00001", "version": "01.000.000"}
        with mock.patch.object(g, "_pkg_quelle_lesen", return_value=paket), \
                mock.patch.object(APP.pkg_quelle, "vorschau", return_value=(angaben, None)):
            for ziel in ("folder", "exfat", "ffpfsc"):
                with self.subTest(ziel=ziel):
                    self.assertIn("PPSA00001", g._paket_quelle_stamm(str(pfad), ziel))


class DlcBerichtTests(_MitOrdner):
    """F11: "keine Zusatzinhalte" stand direkt unter der Meldung, dass DLC-Ordner danebenliegen."""

    def _zeilen(self, **k) -> dict:
        return {z.schluessel: z for z in quellbericht.zeilen(forge_cli.QuellFakten(), _t, **k)}

    def test_die_zeile(self) -> None:
        self.assertEqual("bericht.dlc_nicht_noetig", self._zeilen()["dlc"].text)
        z = self._zeilen(dlc_daneben="EP-X-ac")["dlc"]
        self.assertEqual((quellbericht.STUFE_HINWEIS, "bericht.dlc_daneben|ordner=EP-X-ac"), (z.stufe, z.text))
        self.assertEqual("bericht.dlc_nicht_noetig", self._zeilen(dlc_daneben="EP-X-ac", paket=True)["dlc"].text,
                         "ein .pkg nimmt keinen Einbau auf")

    def test_der_bericht_sieht_den_ordner_neben_dem_spiel(self) -> None:
        q = self.spiel()
        (self.t / "EP9999-PPSA00001_00-ABCDEFGHIJKLMNOP-ac").mkdir()
        g = self.gui(an.STANDARD)
        g._lauf_zielformat = "exfat"
        with mock.patch.object(g, "_quellfakten_der_quelle", return_value=forge_cli.QuellFakten()), \
                mock.patch.object(g, "_konsole_fw_bekannt", return_value=""), \
                mock.patch.object(g, "_einbau_liste", return_value=[]):
            g._quellbericht_schreiben(str(q))
        self.assertTrue([z for z in g.log if "dlc_daneben" in z and "ABCDEFGHIJKLMNOP-ac" in z], g.log)
        self.assertFalse([z for z in g.log if "dlc_nicht_noetig" in z], g.log)


class PackleserTests(_MitOrdner):
    """F12: ``ampr_assetpack`` baute die Baender ein, die Bibliothek dazu nicht - und meldete Erfolg."""

    def setUp(self) -> None:
        super().setUp()
        self.spielordner = self.spiel()
        speicher = self.t / "speicher"
        speicher.mkdir()
        self.bestand = []
        for fassung, variante, inhalt in (("0.4.2.2", "test-pack", b"[AMPR_EMU] pack"), ("0.4.2.2", "test-nopack", b"[AMPR_EMU] normal"),
                                          ("0.5.4", "ng", b"ampr-emu-ng 0.5.4")):
            p = speicher / ("%s-%s.sprx" % (fassung, variante))
            p.write_bytes(inhalt)
            self.bestand.append({"lib": GUI._AMPR_SPRX_NAME, "version": fassung, "variant": variante, "path": str(p),
                                 "sha256": GUI._ampr_file_sha256(str(p))})
        self.lib = self.spielordner / "fakelib" / GUI._AMPR_SPRX_NAME

    def _einsetzen(self, *, liegt: bytes = b"", version: str = "", variante: str = "test-pack", verfahren: str = "lz4"):
        if liegt:
            self.lib.parent.mkdir(exist_ok=True)
            self.lib.write_bytes(liegt)
        g = self.gui(an.STANDARD)
        g._ampr_pack_verfahren = lambda: verfahren
        g._ampr_ablage_pruefen = lambda _root: []
        installiert = g._ampr_identify_installed(str(self.spielordner), self.bestand)
        return g._ampr_packleser_einsetzen(str(self.spielordner), installiert, self.bestand,
                                           {"version": version, "variant": variante}, True), g

    def test_ohne_bibliothek_kommt_die_gewaehlte_hinein(self) -> None:
        ok, g = self._einsetzen()
        self.assertTrue(ok, g.log)
        self.assertEqual(b"[AMPR_EMU] pack", self.lib.read_bytes())

    def test_eine_die_keine_baender_liest_wird_ersetzt(self) -> None:
        ok, g = self._einsetzen(liegt=b"[AMPR_EMU] normal")
        self.assertTrue(ok, g.log)
        self.assertEqual(b"[AMPR_EMU] pack", self.lib.read_bytes())

    def test_eine_die_baender_liest_bleibt(self) -> None:
        for inhalt in (b"[AMPR_EMU] pack", b"ampr-emu-ng 0.5.4", b"ampr-emu-ng 9.9.9 nicht im Speicher"):
            with self.subTest(inhalt=inhalt):
                ok, g = self._einsetzen(liegt=inhalt)
                self.assertTrue(ok, g.log)
                self.assertEqual(inhalt, self.lib.read_bytes())

    def test_original_des_spiels_wird_gesichert(self) -> None:
        ok, g = self._einsetzen(liegt=b"original von Sony")
        self.assertTrue(ok, g.log)
        self.assertEqual(b"original von Sony", Path(str(self.lib) + GUI._AMPR_BACKUP_SUFFIX).read_bytes())

    def test_fehlt_die_fassung_wird_nichts_gepackt(self) -> None:
        ok, g = self._einsetzen(version="9.9.9")
        self.assertFalse(ok)
        self.assertTrue([z for z in g.log if "assetpack_ohne_leser" in z], g.log)
        self.assertFalse(self.lib.exists())

    def test_zstd_verlangt_ng(self) -> None:
        ok, g = self._einsetzen(verfahren="zstd")
        self.assertFalse(ok)
        self.assertTrue([z for z in g.log if "nur_ng" in z], g.log)
        self.assertFalse(self.lib.exists(), "nichts eingesetzt, was der Packlauf danach ablehnt")
        ok, g = self._einsetzen(verfahren="zstd", variante="ng", liegt=b"[AMPR_EMU] pack")
        self.assertTrue(ok, g.log)
        self.assertEqual(b"ampr-emu-ng 0.5.4", self.lib.read_bytes())

    def test_der_manager_ruft_es_vor_dem_index(self) -> None:
        quelle = (PROJEKT / "PS5ImageConverter_Pro_FINAL_revised.py").read_text(encoding="utf-8")
        lauf = quelle[quelle.index("    def _mode_ampr_manager("):]
        self.assertLess(lauf.index("self._ampr_packleser_einsetzen("), lauf.index("self._build_ampr_index_local("))


class HilfeUndTexteTests(unittest.TestCase):
    def test_die_hilfe_zu_ampr_lib_nennt_den_wirklichen_standard(self) -> None:
        """F13: Beim Einsetzen gilt ohne den Schalter nur ``_AMPR_DEFAULT_APPLY_LIBS``."""
        hilfe = next(a.help for a in APP._build_cli_parser()._actions if "--ampr-lib" in a.option_strings)
        einsetzen = hilfe.split("beim Einsetzen", 1)[1].split(",", 1)[0]
        for lib in GUI._AMPR_LIB_NAMES:
            self.assertIn(lib, hilfe)
            self.assertEqual(lib in GUI._AMPR_DEFAULT_APPLY_LIBS, lib in einsetzen, lib)

    def test_neue_texte_in_allen_sprachen(self) -> None:
        for schluessel in ("bericht.dlc_daneben", "ampr.assetpack_ohne_leser", "pkg_fpkg_seite.feld_leer", "pkg_fpkg_seite.neue_quelle",
                           "ps5pkg.wahl_liest", "ps5pkg.wahl_unlesbar"):
            eintrag = i18n.STRINGS[schluessel]
            platzhalter = {s: set(re.findall(r"\{(\w+)\}", eintrag[s])) for s in SPRACHEN}
            for sprache in SPRACHEN:
                with self.subTest(schluessel=schluessel, sprache=sprache):
                    self.assertTrue(eintrag[sprache].strip())
                    self.assertEqual(platzhalter["de"], platzhalter[sprache])


if __name__ == "__main__":
    unittest.main()
