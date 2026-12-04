# -*- coding: utf-8 -*-
"""Gesamtpruefung 03.12.2026 (gp4), Hinweis 6: ``str.isdigit`` ist auch fuer ``²`` wahr, ``int`` wirft dort ``ValueError`` - ebenso ab 4300 Ziffern.

Gemessen mit ``"²".isdigit() == True`` und ``int("²")`` -> ``ValueError``; ``int("9" * 5000)`` -> ``ValueError`` (Grenze 4300 Stellen).
Jede Stelle, an der Text aus einer Datei, einem Server oder einer Seite so in eine Zahl gewandelt wurde, bekommt hier ihre Gegenprobe.
"""
from __future__ import annotations

import ftplib
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

PROJEKT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJEKT))
sys.path.insert(0, str(PROJEKT / "tests"))

import pruefumgebung                                            # noqa: E402,F401
import PS5ImageConverter_Pro_FINAL_revised as APP               # noqa: E402
from ps5_validator.utils import bibliothek                      # noqa: E402
from ps5_validator.utils import konsole_ftp as kf               # noqa: E402
from ps5_validator.utils import ps5_backport                    # noqa: E402
from ps5_validator.utils import werkzeugstaende as ws           # noqa: E402

LANG = "9" * 5000


class BibliothekFassungTests(unittest.TestCase):
    def test_fassung_kurz_laesst_hochgestellte_ziffern_stehen(self) -> None:
        self.assertEqual("01.²", bibliothek.fassung_kurz("01.²"))
        self.assertEqual("²", bibliothek.fassung_kurz("²"))

    def test_fassung_kurz_laesst_eine_ueberlange_stelle_stehen(self) -> None:
        self.assertEqual("01." + LANG, bibliothek.fassung_kurz("01." + LANG))

    def test_fassung_kurz_kuerzt_wie_bisher(self) -> None:
        self.assertEqual("1.8.0", bibliothek.fassung_kurz("01.008.000"))
        self.assertEqual("", bibliothek.fassung_kurz(None))

    def test_fassung_teile_wirft_bei_langer_ziffernfolge_nicht(self) -> None:
        teile = bibliothek.fassung_teile("1." + LANG)
        self.assertIsNotNone(teile)
        self.assertEqual(1, teile[0])

    def test_fassung_teile_ignoriert_hochgestellte_ziffern(self) -> None:
        self.assertEqual((1,), bibliothek.fassung_teile("1.²"))
        self.assertIsNone(bibliothek.fassung_teile("²"))

    def test_fassung_vergleichen_bleibt_bei_ungewoehnlichem_text_ohne_ausnahme(self) -> None:
        self.assertIsNone(bibliothek.fassung_vergleichen("²", "1.0"))
        self.assertIn(bibliothek.fassung_vergleichen("1." + LANG, "1.0"), (-1, 0, 1))


class _Verbindung:
    """Ein FTP-Ersatz: ``mlsd`` liefert vorgegebene Zeilen oder lehnt ab, ``LIST`` liefert Textzeilen."""

    def __init__(self, mlsd=None, liste=()):
        self._mlsd, self._liste = mlsd, list(liste)

    def cwd(self, _pfad):
        return "250 ok"

    def mlsd(self):
        if self._mlsd is None:
            raise ftplib.error_perm("500 MLSD nicht bekannt")
        return iter(self._mlsd)

    def retrlines(self, _befehl, rueckruf):
        for zeile in self._liste:
            rueckruf(zeile)


class KonsoleAuflistungTests(unittest.TestCase):
    def test_list_zeile_mit_hochgestellter_groesse_zaehlt_als_null(self) -> None:
        zeile = "-rw-r--r--   1 ps5  ps5  ²  Dec 03 12:00 datei.bin"
        eintraege = kf.auflisten(_Verbindung(liste=[zeile, "-rw-r--r--   1 ps5  ps5  1234  Dec 03 12:00 gut.bin"]), "/")
        self.assertEqual({"datei.bin": 0, "gut.bin": 1234}, {e.name: e.groesse for e in eintraege})

    def test_list_zeile_mit_ueberlanger_groesse_zaehlt_als_null(self) -> None:
        zeile = "-rw-r--r--   1 ps5  ps5  %s  Dec 03 12:00 datei.bin" % LANG
        eintraege = kf.auflisten(_Verbindung(liste=[zeile]), "/")
        self.assertEqual([("datei.bin", 0)], [(e.name, e.groesse) for e in eintraege])

    def test_mlsd_mit_unleserlicher_groesse_laesst_die_auflistung_nicht_scheitern(self) -> None:
        mlsd = [("a.bin", {"type": "file", "size": "²"}), ("b.bin", {"type": "file", "size": "42"}),
                ("c.bin", {"type": "file", "size": LANG}), ("u", {"type": "dir"})]
        eintraege = kf.auflisten(_Verbindung(mlsd=mlsd), "/")
        self.assertEqual({"a.bin": 0, "b.bin": 42, "c.bin": 0, "u": 0}, {e.name: e.groesse for e in eintraege})
        self.assertEqual(["u"], [e.name for e in eintraege if e.ordner])

    def test_mlsd_ohne_groesse_wie_bisher(self) -> None:
        eintraege = kf.auflisten(_Verbindung(mlsd=[("x", {"type": "file", "size": 7})]), "/")
        self.assertEqual(7, eintraege[0].groesse)


class WerkzeugstaendeTests(unittest.TestCase):
    def test_ueberlange_ziffernfolge_in_einer_fassung_wirft_nicht(self) -> None:
        self.assertEqual("unklar", ws.vergleiche("1.2", "1." + LANG))

    def test_gewohnte_fassungen_vergleichen_wie_bisher(self) -> None:
        self.assertEqual("aelter", ws.vergleiche("1.6", "1.7"))
        self.assertEqual("neuer", ws.vergleiche("1.10", "1.9"))
        self.assertEqual("gleich", ws.vergleiche("1.7", "1.7"))

    def test_hochgestellte_ziffer_wirft_nicht(self) -> None:
        self.assertIn(ws.vergleiche("1.²", "1.2"), ("aelter", "neuer", "gleich", "unklar"))


class FirmwareOrdnerTests(unittest.TestCase):
    def test_ein_ordner_namens_hochgestellte_zwei_bricht_die_suche_nicht_ab(self) -> None:
        tmp = tempfile.mkdtemp(prefix="gp4_ziff_")
        self.addCleanup(shutil.rmtree, tmp, ignore_errors=True)
        os.makedirs(os.path.join(tmp, "²"))
        os.makedirs(os.path.join(tmp, "7.61"))
        self.assertEqual("", ps5_backport.firmware_ordner_fuer(tmp, 7))


class HauptmodulTests(unittest.TestCase):
    def test_patchzeilen_mit_unleserlicher_version_werfen_nicht(self) -> None:
        sony = ("Sony", "09.00", "", "", "", "", "sony-update:u")
        seite_hoch = ("Seite", "²", "", "", "", "", "seite")
        seite_lang = ("Seite", LANG, "", "", "", "", "seite")
        seite_gleich = ("Seite", "9.00", "", "", "", "", "seite")
        ergebnis = APP.PS5ConverterGUI._patchzeilen_zusammenfuehren([sony, seite_hoch, seite_lang, seite_gleich])
        self.assertIn(sony, ergebnis)
        self.assertNotIn(seite_gleich, ergebnis, "gleiche Fassung bei Sony: die Seitenzeile entfaellt wie bisher")
        self.assertIn(seite_hoch, ergebnis)
        self.assertIn(seite_lang, ergebnis)

    def _gui(self, angabe: str):
        gui = APP.PS5ConverterGUI.__new__(APP.PS5ConverterGUI)
        gui._load_setting = lambda _k, _d="": angabe
        gui._konsole_firmware = lambda: ""
        return gui

    def test_die_firmware_angabe_aus_den_einstellungen_wirft_bei_zeichen_wie_hochgestellter_ziffer_nicht(self) -> None:
        for angabe in ("²", LANG, "٣", "0", "100"):
            self.assertEqual("", self._gui(angabe)._konsole_fw_bekannt(), angabe[:10])

    def test_die_firmware_angabe_gueltig_wie_bisher(self) -> None:
        self.assertEqual("7.99", self._gui("7")._konsole_fw_bekannt())
        self.assertEqual("99.99", self._gui("99")._konsole_fw_bekannt())
        self.assertIsNone(self._gui("")._konsole_fw_bekannt())


class Ps4FassungTests(unittest.TestCase):
    """Runde 5: ``APP_VER``/``VERSION`` einer fremden ``param.sfo`` mit 5000 Ziffern warf ``ValueError`` bis in die Bibliothek (``re.findall(r"\\d+")`` + ``int``)."""

    def test_fassung_zahlen_wirft_bei_langer_ziffernfolge_nicht(self) -> None:
        from ps5_validator.utils import ps4pkg_bibliothek as pb
        self.assertEqual((1, 9), pb.fassung_zahlen("01.09"))
        self.assertEqual((-1,), pb.fassung_zahlen("ohne Zahl"))
        zahlen = pb.fassung_zahlen("1." + LANG)
        self.assertEqual(1, zahlen[0])
        self.assertTrue(all(isinstance(z, int) for z in zahlen))

    def test_ist_neuer_wirft_bei_langer_ziffernfolge_nicht(self) -> None:
        from ps5_validator.utils import ps4pkg_updates as pu
        self.assertTrue(pu.ist_neuer("01.10", "01.09"))
        self.assertFalse(pu.ist_neuer("01.09", "01.09"))
        self.assertIn(pu.ist_neuer("1." + LANG, "1.0"), (True, False))
        self.assertIn(pu.ist_neuer("1.0", "1." + LANG), (True, False))

    def test_ps4_fassung_aus_der_sfo_wirft_bei_langer_ziffernfolge_nicht(self) -> None:
        from ps5_validator.utils import abbild_metadaten as am
        self.assertEqual("01.00", am.ps4_fassung({"APP_VER": "01.00", "VERSION": "01.00"}))
        self.assertEqual("01.63", am.ps4_fassung({"APP_VER": "01.00", "VERSION": "01.63"}))
        self.assertIn(am.ps4_fassung({"APP_VER": "1." + LANG, "VERSION": "01.00"}), ("1." + LANG, "01.00"))


class NetzMarkenTests(unittest.TestCase):
    """Runde 6, B3: Marken und Kopfzeilen aus dem Netz wandelten ``\\d+`` mit ``int`` - ab 4300 Ziffern ``ValueError``."""

    def test_aktualisierungen_fassung_teile(self) -> None:
        from ps5_validator.utils import aktualisierungen as ak
        self.assertEqual((1, 8, 70, 0), ak.fassung_teile("v1.8.70"))
        self.assertEqual(4, len(ak.fassung_teile("1." + LANG)))
        self.assertEqual(4, len(ak.fassung_teile(LANG)))

    def test_werkzeug_updates_vergleichen_und_schluessel(self) -> None:
        from ps5_validator.utils import werkzeug_updates as wu
        self.assertEqual("neu", wu.vergleichen("1.6", "1.7"))
        self.assertEqual("aktuell", wu.vergleichen("1.7", "v1.7"))
        for text in ("1." + LANG, LANG, "0.4.1-beta" + LANG, "0.4.1-beta1fix" + LANG, "1.0-" + LANG, "v" + LANG + ".1"):
            with self.subTest(text=text[:24]):
                self.assertIn(wu.vergleichen("1.2", text), ("neu", "aktuell", "neuer", "unklar"))
                self.assertIn(wu.vergleichen(text, "1.2"), ("neu", "aktuell", "neuer", "unklar"))
                self.assertIsInstance(wu.fassungsschluessel(text), tuple)
        for modus in ("rc", "datum8"):
            self.assertIn(wu.vergleichen(LANG, "5", modus), ("neu", "aktuell", "neuer", "unklar"))

    def test_ampr_updates_fassung_teile(self) -> None:
        from ps5_validator.utils import ampr_updates as au
        self.assertEqual((0, 3, 6, 10), au.fassung_teile("0.3.6.10"))
        self.assertEqual((), au.fassung_teile("ohne"))
        self.assertTrue(all(isinstance(z, int) for z in au.fassung_teile("v1." + LANG)))

    def test_ng_modell_fuer(self) -> None:
        from ps5_validator.utils import ng_indexspeicher as ng
        self.assertEqual(ng.MODELL_050, ng.modell_fuer("0.5.1"))
        self.assertIsInstance(ng.modell_fuer("1.%s.0" % LANG), str)
        self.assertIsInstance(ng.modell_fuer("%s.1.0" % LANG), str)

    def test_ps5_updates_inhaltsbereich(self) -> None:
        from types import SimpleNamespace
        from ps5_validator.utils import ps5_updates as pu
        fehler = lambda wert: SimpleNamespace(headers={"Content-Range": wert})            # noqa: E731
        self.assertEqual(1234, pu._gesamt_aus_inhaltsbereich(fehler("bytes */1234")))
        self.assertEqual(0, pu._gesamt_aus_inhaltsbereich(fehler("bytes */" + LANG)))
        self.assertEqual(0, pu._gesamt_aus_inhaltsbereich(fehler("")))


class JsonUnendlichTests(unittest.TestCase):
    """Runde 7, N1: ``Infinity``/``1e999`` im JSON ist ``float('inf')`` - ``int`` wirft ``OverflowError``, die Handler fingen nur ``ValueError``."""

    RELEASE = ('[{"tag_name":"v0.4.2","assets":[{"name":"libSceAmpr.sprx_0.4.2","size":SIZE,'
               '"browser_download_url":"https://github.com/x/y/releases/download/v/libSceAmpr.sprx_0.4.2"}]}]')

    def test_ampr_angebote_mit_unendlicher_groesse(self) -> None:
        from ps5_validator.utils import ampr_updates as au
        self.assertEqual(123, au.angebote_lesen(self.RELEASE.replace("SIZE", "123"))[0].groesse)
        for wert in ("Infinity", "-Infinity", "1e999", "NaN"):
            with self.subTest(wert=wert):
                angebote = au.angebote_lesen(self.RELEASE.replace("SIZE", wert))
                self.assertEqual(1, len(angebote))
                self.assertEqual(0, angebote[0].groesse)

    def test_werkzeug_freigaben_mit_unendlicher_groesse(self) -> None:
        from ps5_validator.utils import werkzeug_updates as wu
        roh = '[{"tag_name":"v1","assets":[{"name":"a","size":%s}]}]'
        self.assertEqual(77, wu.freigaben_lesen(roh % "77")[0].anhaenge[0].groesse)
        for wert in ("Infinity", "1e999", "NaN"):
            with self.subTest(wert=wert):
                self.assertEqual(0, wu.freigaben_lesen(roh % wert)[0].anhaenge[0].groesse)

    def test_ps5_manifest_mit_unendlichen_zahlen_ist_ein_updatefehler(self) -> None:
        from ps5_validator.utils import ps5_updates as pu
        stueck = '{"fileOffset":0,"fileSize":%s,"hashValue":"%s","url":"https://example.invalid/a"}' % ("%s", "0" * 64)
        for gesamt, groesse in (("Infinity", "10"), ("10", "Infinity"), ("1e999", "1e999")):
            with self.subTest(gesamt=gesamt, groesse=groesse):
                roh = '{"originalFileSize":%s,"pieces":[%s]}' % (gesamt, stueck % groesse)
                with self.assertRaises(pu.UpdateFehler):
                    pu.manifest_lesen(roh)


class ParamZiffernTests(unittest.TestCase):
    """Runde 7, N2: ``param_check.repariere`` mit 5000 Ziffern oder ``NaN``/``Infinity`` in einer ``param.json`` aus einem Dump."""

    BASIS = {"titleId": "PPSA01234", "contentId": "EP0000-PPSA01234_00-TESTTESTTESTTEST", "titleName": "x", "contentVersion": "01.000.000",
             "masterVersion": "01.00", "applicationCategoryType": 0, "contentBadgeType": 0, "attribute": 0}

    def test_repariere_wirft_bei_ueberlangen_ziffern_und_unendlich_nicht(self) -> None:
        from ps5_validator.utils import param_check as pc
        faelle = {"masterVersion": ["9" * 5000, float("nan"), float("inf"), "²", "1²"],
                  "contentVersion": ["9" * 5000 + ".000.000", float("inf")],
                  "applicationCategoryType": ["9" * 5000, "²"],
                  "attribute": ["9" * 5000, float("inf"), 1e308]}
        for feld, werte in faelle.items():
            for wert in werte:
                with self.subTest(feld=feld, wert=str(wert)[:12]):
                    daten = dict(self.BASIS)
                    daten[feld] = wert
                    pc.repariere(daten, title_id="PPSA01234")
                    pc.pruefe_daten(daten)

    def test_gewohnte_werte_wie_vorher(self) -> None:
        from ps5_validator.utils import param_check as pc
        self.assertEqual("01.05", pc._als_version(1.05, pc.RE_VERSION_KURZ))
        self.assertEqual("02.000.000", pc._als_version(2, pc.RE_VERSION_LANG))
        self.assertEqual("01.005.000", pc._als_version("1.005.000", pc.RE_VERSION_LANG))
        self.assertEqual("", pc._als_version("9" * 5000, pc.RE_VERSION_KURZ))
        self.assertEqual("", pc._als_version(float("nan"), pc.RE_VERSION_KURZ))
        self.assertEqual(7, pc._als_ganzzahl("7"))
        self.assertEqual(255, pc._als_ganzzahl("0xFF"))
        self.assertIsNone(pc._als_ganzzahl("9" * 5000))


class EntpacktMusterTests(unittest.TestCase):
    """Runde 7, N3: ``Extracted N/M files`` aus der Ausgabe von ``extract --verbose`` - eine Zeile mit 5000 Ziffern warf in ``int``."""

    def test_zeile_mit_ueberlangen_zahlen_trifft_nicht(self) -> None:
        from ps5_validator.utils import orbispkg as op
        treffer = op._ENTPACKT.search("Extracted 12/34 files in 1.5s")
        self.assertEqual(("12", "34"), (treffer.group(1), treffer.group(2)))
        self.assertIsNone(op._ENTPACKT.search("Extracted %s/1 files in 1s" % LANG))
        self.assertIsNone(op._ENTPACKT.search("Extracted 1/%s files in 1s" % LANG))


class Runde8AbgeschnitteneZahlenTests(unittest.TestCase):
    """Runde 8, R8-1/R8-2: ``[0-9]{1,18}`` ohne Grenze davor und dahinter las aus 19 Ziffern ein Stueck - eine andere Zahl, ohne Ausnahme."""

    NEUNZEHN = "1" * 19

    def test_werkzeug_updates_liest_eine_ueberlange_stelle_nicht_als_andere_zahl(self) -> None:
        from ps5_validator.utils import werkzeug_updates as wu
        for text in ("1." + self.NEUNZEHN, self.NEUNZEHN, "1.0-beta" + self.NEUNZEHN, "1.0beta2fix" + self.NEUNZEHN, "v" + self.NEUNZEHN + ".1"):
            with self.subTest(text=text):
                self.assertEqual((), wu.fassungsschluessel(text))
                self.assertEqual("unklar", wu.vergleichen("1.2", text))
        self.assertEqual("", wu.fassung_aus_tag("rc" + self.NEUNZEHN, "rc"))
        self.assertEqual("", wu.fassung_aus_datei("paket_rc%s.zip" % self.NEUNZEHN, "rc"))
        self.assertEqual("unklar", wu.vergleichen(self.NEUNZEHN, "20260101", "datum8"))

    def test_werkzeug_updates_gewohnte_fassungen_wie_bisher(self) -> None:
        from ps5_validator.utils import werkzeug_updates as wu
        for lokal, freigabe, modus, erwartet in (("1.7beta4", "1.7", "zahl", "neu"), ("1.37.0-2", "1.37.0-3", "zahl", "neu"),
                                                 ("v1.7", "1.7", "zahl", "aktuell"), ("rc50", "rc51", "rc", "neu"),
                                                 ("20260101", "20260930", "datum8", "neu"), ("0.4.1", "0.4.1-beta2", "zahl", "neuer")):
            with self.subTest(lokal=lokal, freigabe=freigabe):
                self.assertEqual(erwartet, wu.vergleichen(lokal, freigabe, modus))
        self.assertEqual("rc51", wu.fassung_aus_tag("rc51", "rc"))
        self.assertEqual(int("1" * 18), wu.fassungsschluessel("1." + "1" * 18)[0][1], "18 Ziffern liest es weiter")

    def test_aktualisierungen_ueberlange_zahl_ist_unbekannt_statt_veraltet_oder_voraus(self) -> None:
        from ps5_validator.utils import aktualisierungen as ak
        teil = lambda fassung: ak.Bestandteil("X", fassung, ak.GITHUB, "a/b")             # noqa: E731
        self.assertEqual(ak.FEHLER, ak.beurteile(teil("1.0"), "1." + "9" * 19).zustand)
        self.assertEqual(ak.UNBEKANNT, ak.beurteile(teil("1." + "9" * 19), "1.0").zustand)
        self.assertEqual(ak.FEHLER, ak.beurteile(teil("1.0"), "latest").zustand, "eine Antwort ohne Zahl ist nicht 0.0.0.0")
        self.assertEqual((0, 0, 0, 0), ak.fassung_teile("1." + "9" * 19))
        self.assertEqual(ak.VERALTET, ak.beurteile(teil("1.0"), "1." + "9" * 18).zustand)
        self.assertEqual(ak.AKTUELL, ak.beurteile(teil("4.4.5 (liblz4 1.9.4)"), "4.4.5").zustand)
        self.assertEqual(ak.VORAUS, ak.beurteile(teil("1.0.0"), "0.0.9").zustand)

    def test_ampr_updates_liest_kein_stueck_einer_langen_folge(self) -> None:
        from ps5_validator.utils import ampr_updates as au
        self.assertEqual((), au.fassung_teile("0.3.6." + self.NEUNZEHN))
        self.assertEqual((), au.fassung_teile(self.NEUNZEHN + ".5.6"))
        self.assertEqual("", au.fassung_aus_anhang("libSceAmpr.sprx_" + self.NEUNZEHN + ".4.2"))
        self.assertEqual((0, 3, 6, 10), au.fassung_teile("v0.3.6.10"))
        self.assertEqual("0.4.2.1", au.fassung_aus_anhang("libSceAmpr.sprx_0.4.2.1-test-pack"))
        self.assertEqual("0.3.6", au.fassung_aus_anhang("AMPR Emu 0.3.6 / 0.3.6.1"))
        self.assertEqual((1, 2), au.fassung_teile("datei.1.2"))

    def test_ng_modell_liest_kein_stueck_einer_langen_folge(self) -> None:
        from ps5_validator.utils import ng_indexspeicher as ng
        self.assertEqual("", ng.modell_fuer("0.5." + self.NEUNZEHN))
        self.assertEqual("", ng.modell_fuer(self.NEUNZEHN + ".4.1"))
        self.assertEqual(ng.MODELL_050, ng.modell_fuer("v0.5.1"))
        self.assertEqual(ng.MODELL_041, ng.modell_fuer("0.4.1"))

    def test_param_hexwert_hoechstens_64_bit(self) -> None:
        from ps5_validator.utils import param_check as pc
        self.assertEqual(0xFFFFFFFFFFFFFFFF, pc._als_ganzzahl("0xFFFFFFFFFFFFFFFF"))
        self.assertIsNone(pc._als_ganzzahl("0x1" + "0" * 16))
        self.assertIsNone(pc._als_ganzzahl("0x" + "F" * 4000))
        neu, _ = pc.repariere(dict(ParamZiffernTests.BASIS, attribute="0x" + "F" * 4000), title_id="PPSA01234")
        self.assertIsInstance(neu["attribute"], int)
        self.assertLess(neu["attribute"], 2 ** 64)

    def test_param_muster_ohne_zeilenende_und_fremde_ziffern(self) -> None:
        from ps5_validator.utils import param_check as pc
        for muster, gut in ((pc.RE_TITLE_ID, "PPSA01234"), (pc.RE_CONTENT_ID, "EP0000-PPSA01234_00-TESTTESTTESTTEST"),
                            (pc.RE_VERSION_LANG, "01.000.000"), (pc.RE_VERSION_KURZ, "01.00"), (pc.RE_HEX64, "0x0000000000000000"),
                            (pc.RE_DATUM, "2026-12-03"), (pc.RE_DATUM, "2026-12-03 11:22:33")):
            with self.subTest(gut=gut):
                self.assertIsNotNone(muster.match(gut))
                self.assertIsNone(muster.match(gut + "\n"))
        self.assertIsNone(pc.RE_TITLE_ID.match("PPSA0123\u0664"))
        neu, _ = pc.repariere(dict(ParamZiffernTests.BASIS, titleId="PPSA01234\n"), title_id="PPSA01234")
        self.assertEqual("PPSA01234", neu["titleId"])


class Runde9Tests(unittest.TestCase):
    """Pruefrunde 03.12.2026, Runde 9: was die Korrekturen aus Runde 8 falsch beschrifteten oder zu eng fassten."""

    def test_unlesbare_antwort_heisst_nicht_abfragbar_statt_ohne_quelle(self) -> None:
        """B2: "latest" war seit Runde 8 richtig kein Vergleichswert, stand aber als "keine abfragbare Quelle" da - die Quelle hatte geantwortet."""
        from ps5_validator.utils import aktualisierungen as ak
        teil = ak.Bestandteil("UFS2Tool", "1.0", ak.GITHUB, "SvenGDK/UFS2Tool")
        for antwort in ("latest", "nightly", "1." + "9" * 19):
            with self.subTest(antwort=antwort[:12]):
                befund = ak.beurteile(teil, antwort)
                self.assertEqual(ak.FEHLER, befund.zustand)
                self.assertIn("nicht abfragbar", befund.text())
                self.assertNotIn("keine abfragbare Quelle", befund.text())
                kopf = ak.zusammenfassung([befund, ak.beurteile(ak.Bestandteil("lz4", "4.4.5", ak.PYPI, "lz4"), "4.4.5")])
                self.assertIn("1 nicht abfragbar", kopf)
                self.assertNotIn("ohne abfragbare Quelle", kopf)
        roh = '{"tag_name": "latest", "name": "Nightly build"}'
        self.assertEqual(("latest", ""), ak.hole_fassung(teil, lambda _u: roh))
        self.assertEqual(ak.FEHLER, ak.pruefe([teil], lambda _u: roh)[0].zustand)

    def test_github_antwort_mit_langer_ziffernfolge_rechnet_linear_und_liest_kein_stueck(self) -> None:
        """N2: ``\\d+(?:\\.\\d+)+`` brauchte fuer 20000 Ziffern 2,7 s (quadratisch); ``(`` ohne ``)`` ebenso. Gewohnte Antworten bleiben gleich."""
        import json
        import time
        from ps5_validator.utils import aktualisierungen as ak
        lies = lambda tag, name="": ak._lies_github(json.dumps({"tag_name": tag, "name": name}))   # noqa: E731
        self.assertEqual("0.3.6.1", lies("0.3.6", "AMPR Emu 0.3.6 / 0.3.6.1"))
        self.assertEqual("1.8.70", lies("v1.8.70"))
        self.assertEqual("2026", lies("2026"), "eine blosse Jahreszahl ist keine Nummer mit Punkt")
        self.assertEqual("1.2", lies("1.2." + "9" * 19 + " 1.2"), "kein Stueck aus einer 19-stelligen Folge")
        self.assertEqual("v\u0661.\u0662", lies("v\u0661.\u0662"), "fremde Ziffern zaehlen nicht als Nummer")
        anfang = time.perf_counter()
        lies("9" * 40_000)                                              # vorher etwa 11 s
        lies("1." * 40_000)
        ak.fassung_teile("(" * 60_000)
        ak.beurteile(ak.Bestandteil("X", "1.0", ak.GITHUB, "a/b"), "(" * 60_000 + "1.2")
        self.assertLess(time.perf_counter() - anfang, 2.0, "linear, nicht quadratisch")

    def test_klammern_fallen_wie_bisher_weg(self) -> None:
        import re
        from ps5_validator.utils import aktualisierungen as ak
        for text in ("4.4.5 (liblz4 1.9.4)", "1.2 (a) 3 (b) 4", "(x) 1.2", "1.2 (offen", "a (b (c) d) 5", ")(1)(", "", "()", "((1))2"):
            with self.subTest(text=text):
                self.assertEqual(re.sub(r"\([^)]*\)", " ", text), ak._ohne_klammern(text))
        self.assertEqual((4, 4, 5, 0), ak.fassung_teile("4.4.5 (liblz4 1.9.4)"))

    def test_hexwert_mit_fuehrenden_nullen_bleibt_erhalten(self) -> None:
        """B3: ``{1,16}`` zaehlte die Stellen, nicht den Wert - ``0x00000000000000010`` (16) wurde bei der Reparatur zur Vorgabe 0."""
        from ps5_validator.utils import param_check as pc
        for text, erwartet in (("0x00000000000000010", 16), ("0x000000000000000001", 1), ("0x0FFFFFFFFFFFFFFFF", 2 ** 64 - 1),
                               ("0x" + "0" * 5000 + "7", 7), ("0x0", 0), ("0000000000000000000000042", 42),
                               ("18446744073709551615", 2 ** 64 - 1), (" 0x10 ", 16), (65536.0, 65536)):
            with self.subTest(text=str(text)[:24]):
                self.assertEqual(erwartet, pc._als_ganzzahl(text))
        for text in ("0x10000000000000000", "18446744073709551616", "0x", "0x-1", "-5", "1e3", 1e300, float("inf"), True):
            with self.subTest(text=str(text)[:24]):
                self.assertIsNone(pc._als_ganzzahl(text))
        neu, aenderungen = pc.repariere(dict(ParamZiffernTests.BASIS, attribute="0x00000000000000010"), title_id="PPSA01234")
        self.assertEqual(16, neu["attribute"])
        self.assertIn("attribute von '0x00000000000000010' auf 16 umgeschrieben", aenderungen)

    def test_titleid_mit_zeilenende_verdirbt_ohne_vorgabe_die_contentid_nicht(self) -> None:
        """B4: Der alte Fehler zeigte sich nur OHNE uebergebene Title-ID - ``PPSA01234\\n`` galt als gueltig und wurde in die contentId
        eingesetzt (``EP0000-PPSA01234\\n_00-...``)."""
        from ps5_validator.utils import param_check as pc
        neu, _ = pc.repariere(dict(ParamZiffernTests.BASIS, titleId="PPSA01234\n"), title_id="")
        self.assertEqual("PPSA01234", neu["titleId"])
        self.assertEqual(ParamZiffernTests.BASIS["contentId"], neu["contentId"])
        self.assertNotIn("\n", neu["contentId"])


class Runde10Tests(unittest.TestCase):
    """Pruefrunde 03.12.2026, Runde 10."""

    def test_gruende_der_aktualisierungspruefung_werden_uebersetzt(self) -> None:
        """B: "(not queryable: Antwort ohne lesbare Fassungsangabe)" stand im englischen Bericht - die Gruende des Moduls waren nur deutsch."""
        from ps5_validator.utils import aktualisierungen as ak
        from ps5_validator.utils.i18n import STRINGS
        teil = ak.Bestandteil("UFS2Tool", "1.0", ak.GITHUB, "SvenGDK/UFS2Tool")
        befunde = (ak.beurteile(teil, "latest"),
                   ak.pruefe([teil], lambda _u: '{"tag_name": "", "name": ""}')[0],
                   ak.Befund("X", "1.0", "", ak.FEHLER, "", ak.KEINE_ANTWORT))
        for sprache in ("en", "es", "it", "fr"):
            texte = {k: STRINGS["aktualisierung." + k][sprache] for k in ak.MELDUNGEN}
            for befund, kennung in zip(befunde, ("grund_unlesbar", "grund_leer", "grund_keine_antwort")):
                with self.subTest(sprache=sprache, kennung=kennung):
                    zeile = befund.text(texte=texte)
                    self.assertIn(STRINGS["aktualisierung." + kennung][sprache], zeile)
                    self.assertNotIn("Antwort", zeile)
        self.assertIn("(nicht abfragbar: Antwort ohne lesbare Fassungsangabe)", befunde[0].text(), "ohne texte bleibt es deutsch")
        self.assertIn("(nicht abfragbar: Antwort ohne Fassungsangabe)", befunde[1].text())
        englisch = {k: STRINGS["aktualisierung." + k]["en"] for k in ak.MELDUNGEN}
        self.assertIn("(not queryable: timeout)", ak.Befund("X", "1.0", "", ak.FEHLER, "", "timeout").text(texte=englisch),
                      "ein fremder Grund (Text der Verbindung) bleibt, wie er ist")


class Runde11Tests(unittest.TestCase):
    """Pruefrunde 03.12.2026, Runde 11."""

    def test_kopf_sagt_nicht_keine_antwort_wenn_eine_quelle_unlesbar_antwortete(self) -> None:
        from ps5_validator.utils import aktualisierungen as ak
        from ps5_validator.utils.i18n import STRINGS
        unlesbar = ak.Befund("UFS2Tool", "1.0", "", ak.FEHLER, "a/b", ak.ANTWORT_UNLESBAR)
        leer = ak.Befund("Kraken", "0.4.4", "", ak.FEHLER, "c/d", ak.ANTWORT_LEER)
        abbruch = ak.Befund("lz4", "4.4.5", "", ak.FEHLER, "lz4", "timeout")
        for befunde in ([unlesbar, abbruch], [leer, abbruch], [unlesbar]):
            with self.subTest(befunde=[b.hinweis for b in befunde]):
                kopf = ak.zusammenfassung(befunde)
                self.assertIn("keine Quelle hat eine lesbare Fassung gemeldet", kopf)
                self.assertNotIn("keine Quelle hat geantwortet", kopf)
                englisch = ak.zusammenfassung(befunde, texte={k: STRINGS["aktualisierung." + k]["en"] for k in ak.MELDUNGEN})
                self.assertIn("no source reported a readable version", englisch)
        self.assertIn("keine Quelle hat geantwortet", ak.zusammenfassung([abbruch]), "ohne jede Antwort bleibt es dabei")
        self.assertIn("nichts abfragbar", ak.zusammenfassung([ak.Befund("X", "1.0", "", ak.UNBEKANNT)]))


class Runde12Tests(unittest.TestCase):
    """Pruefrunde 03.12.2026, Runde 12."""

    def test_eine_unlesbare_antwort_verdeckt_keine_verfuegbare_aktualisierung(self) -> None:
        """C: Die Pruefung "eine Quelle antwortete unlesbar" steht hinter ``veraltet`` und ``beantwortet`` - davor verschwaende
        "1 Aktualisierung verfuegbar" aus der Kopfzeile."""
        from ps5_validator.utils import aktualisierungen as ak
        unlesbar = ak.Befund("UFS2Tool", "1.0", "", ak.FEHLER, "a/b", ak.ANTWORT_UNLESBAR)
        for zweiter, erwartet in ((ak.Befund("lz4", "4.4.4", "4.4.5", ak.VERALTET, "lz4"), "1 Aktualisierung verfügbar"),
                                  (ak.Befund("lz4", "4.4.5", "4.4.5", ak.AKTUELL, "lz4"), "alles auf dem Stand der abgefragten Quellen")):
            for befunde in ([unlesbar, zweiter], [zweiter, unlesbar]):
                with self.subTest(befunde=[b.zustand for b in befunde]):
                    kopf = ak.zusammenfassung(befunde)
                    self.assertIn(erwartet, kopf)
                    self.assertIn("1 nicht abfragbar", kopf)
                    self.assertNotIn("keine Quelle hat eine lesbare Fassung gemeldet", kopf)

    def test_eine_nicht_auslesbare_eigene_fassung_ist_keine_quelle_ohne_antwort(self) -> None:
        """D: tkinterdnd2 hat kein ``__version__``; PyPI meldete lesbar 0.4.2. Der Kopf sagte trotzdem "keine Quelle hat eine lesbare
        Fassung gemeldet" (und zaehlte es als "ohne abfragbare Quelle") - direkt ueber "verfuegbar: 0.4.2"."""
        from ps5_validator.utils import aktualisierungen as ak
        from ps5_validator.utils.i18n import STRINGS
        dnd = ak.beurteile(ak.Bestandteil("tkinterdnd2", "vorhanden", ak.PYPI, "tkinterdnd2"), "0.4.2")
        self.assertEqual((ak.UNBEKANNT, "0.4.2"), (dnd.zustand, dnd.neueste))
        unlesbar = ak.Befund("UFS2Tool", "1.0", "", ak.FEHLER, "a/b", ak.ANTWORT_UNLESBAR)
        self.assertEqual("Aktualisierungen: 1 ohne auslesbare eigene Fassung, 1 nicht abfragbar", ak.zusammenfassung([dnd, unlesbar]))
        self.assertEqual("Aktualisierungen: 1 ohne auslesbare eigene Fassung", ak.zusammenfassung([dnd]))
        englisch = ak.zusammenfassung([dnd, unlesbar], texte={k: STRINGS["aktualisierung." + k]["en"] for k in ak.MELDUNGEN})
        self.assertEqual("Updates: 1 without a readable own version, 1 not queryable", englisch)
        veraltet = ak.Befund("lz4", "4.4.4", "4.4.5", ak.VERALTET, "lz4")
        self.assertIn("1 Aktualisierung verfügbar, 1 ohne auslesbare eigene Fassung", ak.zusammenfassung([veraltet, dnd]))
        # Gegenprobe: Ohne Antwort einer Quelle bleibt es "ohne abfragbare Quelle".
        ohne = ak.Befund("X", "1.0", "", ak.UNBEKANNT)
        self.assertEqual("Aktualisierungen: nichts abfragbar, 1 ohne abfragbare Quelle", ak.zusammenfassung([ohne]))
        for sprache in ("de", "en", "es", "it", "fr"):
            with self.subTest(sprache=sprache):
                self.assertIn("{anzahl}", STRINGS["aktualisierung.eigene_unlesbar_anzahl"][sprache])


if __name__ == "__main__":
    unittest.main()
