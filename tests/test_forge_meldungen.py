# -*- coding: utf-8 -*-
"""Dump Forges englische Meldungen in der Sprache des Programms (``utils/forge_meldungen.py``, 28.12.2026).

Bis dahin kamen Forges Protokollzeilen, Fehlertexte und Befunde englisch im Fenster an - auch die Absage an ein PS4-Paket mit
Umlauten in Dateinamen. Die Beispiele in ``forge_meldungen_beispiele.json`` sind Forges Wortlaute aus 20 Messreihen an Dump Forge
0.7.3 (Ordner, Abbilder, Pakete, PS5 und PS4, mit Absicht kaputte Quellen); die Pfade darin sind gekuerzt.

Am selben Tag hat ein Gegenleser jeden Text gegen Forges Quelltext gehalten (15 Fehler, 6 Verdachtsfaelle: ein Satz kehrte den
Sinn um, Zusaetze blieben englisch, Zeilen unter den Marken ``zstd:``/``LZ4:`` trafen nicht). Wortlaute, die kein Testspiel
ausloest, stehen seitdem im Abschnitt ``gelesen`` der Beispiele - abgeschrieben aus Forges Quelltext, nicht gemessen.

Eine zweite Messung am 28.12.2026 (12 831 Ausgabezeilen, 539 verschiedene Wortlaute an beschaedigten Abbildern, Paketen, Packs und
``ampr_emu.index``) hat die Gruende gebracht, die bis dahin englisch im Satz standen; seitdem bleibt in keinem Beispiel ein englisches
Fuellwort stehen. Ein Grund, den keine Liste kennt, bleibt weiter, wie Forge ihn schreibt.
"""
from __future__ import annotations

import json
import re
import sys
import unittest
from pathlib import Path

PROJEKT = Path(__file__).resolve().parent.parent
if str(PROJEKT) not in sys.path:
    sys.path.insert(0, str(PROJEKT))

import pruefumgebung                                        # noqa: E402
pruefumgebung.umlenken("forgemeldungen")

from ps5_validator.utils import forge_cli as fc              # noqa: E402
from ps5_validator.utils import forge_meldungen as fm        # noqa: E402
from ps5_validator.utils.i18n import STRINGS                 # noqa: E402

BEISPIELE = json.loads(Path(__file__).with_name("forge_meldungen_beispiele.json").read_text(encoding="utf-8"))
SPRACHEN = ("de", "en", "es", "it", "fr")
TABELLEN = ("ZEILEN", "BEFUNDE", "FEHLER", "FEHLER_KOPF", "FEHLER_FOLGE")
PLATZHALTER = re.compile(r"\{(\w+)\}")
KOPF = "preflight failed:"


def _t(sprache: str):
    return lambda schluessel, **werte: STRINGS[schluessel][sprache].format(**werte)


def _marke(schluessel: str, **werte) -> str:
    """Statt des Texts der Schluessel und seine Werte - so zeigt das Ergebnis, welcher Eintrag getroffen hat."""
    return "<%s>%s" % (schluessel, "".join("[%s=%s]" % (k, v) for k, v in sorted(werte.items())))


def _uebersetzen(art: str, roh: str, t) -> str:
    """``roh`` auf dem Weg, den das Fenster geht; eine Folgezeile unter Forges Kopf, zurueck kommt nur sie."""
    if art == "zeilen":
        return fc.zeile_verstaendlich(roh, t)
    if art == "befunde":
        return fc.befund_verstaendlich(roh, t)
    if art == "fehler":
        return fc.fehler_verstaendlich(roh, t)
    kopf, folge = fc.fehler_verstaendlich(KOPF + "\n  " + roh, t).split("\n")
    assert folge.startswith("  "), folge
    return folge[2:]


class TabellenTests(unittest.TestCase):
    def test_jeder_text_hat_fuenf_sprachen_und_nur_platzhalter_die_sein_muster_liefert(self) -> None:
        gesehen = 0
        for name in TABELLEN:
            for muster, schluessel, gruppe, gruende in getattr(fm, name):
                self.assertEqual(bool(gruende), bool(gruppe), schluessel)
                if gruende:
                    self.assertIn(gruppe, re.compile(muster).groupindex, schluessel)
                for eigenes, eigener in [(muster, schluessel)] + list(gruende):
                    gesehen += 1
                    with self.subTest(schluessel=eigener):
                        gruppen = set(re.compile(eigenes).groupindex)
                        for sprache in SPRACHEN:
                            text = STRINGS[eigener][sprache]
                            self.assertTrue(text.strip())
                            self.assertLessEqual(set(PLATZHALTER.findall(text)), gruppen, sprache)
        self.assertGreater(gesehen, 200)

    def test_was_nur_gelesen_ist_steht_als_grund_in_den_tabellen(self) -> None:
        gruende = {s for name in TABELLEN for _m, _s, _g, liste in getattr(fm, name) for _gm, s in liste}
        self.assertEqual(set(), set(fm.NUR_GELESEN) - gruende)
        self.assertEqual({k for _a, _z, _s, k, gemessen in BEISPIELE["gruende"] if not gemessen}, set(fm.NUR_GELESEN))


class GemesseneWortlauteTests(unittest.TestCase):
    """Jeder gemessene Wortlaut trifft seinen Eintrag und kommt in jeder Sprache uebersetzt an."""

    def _pruefen(self, art: str) -> None:
        self.assertGreater(len(BEISPIELE[art]), 7)
        for roh, schluessel in BEISPIELE[art]:
            with self.subTest(roh=roh[:90]):
                self.assertTrue(_uebersetzen(art, roh, _marke).startswith("<%s>" % schluessel), _uebersetzen(art, roh, _marke)[:160])
                for sprache in SPRACHEN:
                    satz = _uebersetzen(art, roh, _t(sprache))
                    if sprache != "en":                 # englisch darf der Satz Forges Wortlaut sein
                        self.assertNotEqual(roh, satz, sprache)
                    self.assertNotIn("{", satz, sprache)

    def test_protokollzeilen(self) -> None:
        self._pruefen("zeilen")

    def test_befunde_der_seite_pkg_fpkg(self) -> None:
        self._pruefen("befunde")

    def test_fehler_aus_einer_zeile(self) -> None:
        self._pruefen("fehler")

    def test_ursachen_unter_dem_kopf_der_vorabpruefung(self) -> None:
        self._pruefen("folgezeilen")

    def test_zeilen_die_aus_forges_quelltext_gelesen_sind(self) -> None:
        """Was kein Testspiel ausloest: eine aeltere Laufzeit behalten, zu wenig Platz, FAT32, eine gekuerzte Liste ..."""
        self.assertGreater(len(BEISPIELE["gelesen"]), 20)
        for art, roh, schluessel in BEISPIELE["gelesen"]:
            with self.subTest(roh=roh[:90]):
                self.assertTrue(_uebersetzen(art, roh, _marke).startswith("<%s>" % schluessel), _uebersetzen(art, roh, _marke)[:160])
                for sprache in SPRACHEN:
                    satz = _uebersetzen(art, roh, _t(sprache))
                    if sprache != "en":
                        self.assertNotEqual(roh, satz, sprache)
                    self.assertNotIn("{", satz, sprache)

    def test_die_gruende_in_den_saetzen(self) -> None:
        self.assertGreater(len(BEISPIELE["gruende"]), 100)
        for art, roh, satz_schluessel, grund_schluessel, _gemessen in BEISPIELE["gruende"]:
            with self.subTest(grund=grund_schluessel, satz=satz_schluessel):
                ergebnis = _uebersetzen(art, roh, _marke)
                self.assertTrue(ergebnis.startswith("<%s>" % satz_schluessel), ergebnis[:160])
                self.assertIn("<%s>" % grund_schluessel, ergebnis)
                for sprache in SPRACHEN:
                    self.assertNotIn("{", _uebersetzen(art, roh, _t(sprache)), sprache)

    #: Englische Fuellwoerter, die in einem deutschen Satz nichts verloren haben (als ganzes Wort).
    ENGLISCH = re.compile(r"\b(the|is|are|not|with|from|its|has|have|cannot|can't|does|which|only|needs|keeping|leaving)\b")
    #: Bis zur zweiten Messung blieb Forges Lesefehler zu einer ampr_emu.index woertlich stehen ("3 bytes, not a path index: bad
    #: magic"); seitdem gibt es hier keine Ausnahme mehr.

    def test_im_deutschen_satz_steht_kein_englisches_fuellwort(self) -> None:
        de = _t("de")
        faelle = [(art, roh, schluessel) for art in ("zeilen", "befunde", "fehler", "folgezeilen") for roh, schluessel in BEISPIELE[art]]
        faelle += [(art, roh, schluessel) for art, roh, schluessel in BEISPIELE["gelesen"]]
        faelle += [(art, roh, grund) for art, roh, _schluessel, grund, _gemessen in BEISPIELE["gruende"]]
        self.assertGreater(len(faelle), 330)
        for art, roh, schluessel in faelle:
            with self.subTest(roh=roh[:90]):
                satz = _uebersetzen(art, roh, de)
                self.assertEqual([], self.ENGLISCH.findall(satz), satz)


class WortlautTests(unittest.TestCase):
    """Einzelne Saetze im Wortlaut - die beiden Punkte der Liste vom 28.12.2026 und der mehrzeilige Fehler."""

    def test_ps4_paket_mit_umlauten_im_namen(self) -> None:
        de = _t("de")
        self.assertEqual("Dump Forge schreibt das PS4-Paket nicht: Ein PS4-Paket fasst nur Namen aus reinem ASCII, und dieses Spiel "
                         "enthält den Ordner Mädia.",
                         fc.fehler_verstaendlich("writing the PS4 package: a PS4 package can only hold names in plain ASCII, and this "
                                                 "game has the folder Mädia", de))
        self.assertEqual("Dump Forge schreibt das PS4-Paket nicht: Ein PS4-Paket fasst nur Namen aus reinem ASCII, und dieses Spiel "
                         "enthält die Datei Größe.bin.",
                         fc.fehler_verstaendlich("writing the PS4 package: a PS4 package can only hold names in plain ASCII, and this "
                                                 "game has the file Größe.bin", de))
        for sprache in SPRACHEN:
            with self.subTest(sprache=sprache):
                satz = fc.fehler_verstaendlich("a PS4 package can only hold names in plain ASCII, and this game has the file ä.bin",
                                               _t(sprache))
                self.assertIn("ä.bin", satz)
                self.assertNotIn("can only hold" if sprache != "en" else "{", satz)

    def test_ein_programm_das_sich_nicht_signieren_laesst(self) -> None:
        zeile = "fself: can't sign sce_module/defekt.prx: segment 0 runs past the end of the file; left as it is"
        self.assertEqual("[FAKE-SIGNATUR] ⚠ Dump Forge kann sce_module/defekt.prx nicht signieren (Segment 0 reicht über das Dateiende "
                         "hinaus). Die Datei kommt unverändert ins Ergebnis.", fc.zeile_verstaendlich(zeile, _t("de")))
        unbekannt = "fself: can't sign a.prx: something new; left as it is"
        self.assertIn("(something new)", fc.zeile_verstaendlich(unbekannt, _t("de")), "ein unbekannter Grund bleibt, wie Forge ihn schreibt")

    def test_ein_mehrzeiliger_fehler_behaelt_zeilen_und_einrueckung(self) -> None:
        text = "preflight failed:\n  sce_sys/param.json is missing\n  eboot.bin is missing at the game root\n  something Forge added later"
        self.assertEqual(["Dump Forge bricht nach der Vorabprüfung ab:", "  sce_sys/param.json fehlt",
                          "  eboot.bin fehlt im Stammordner des Spiels", "  something Forge added later"],
                         fc.fehler_verstaendlich(text, _t("de")).split("\n"))

    def test_die_pruefschritte_eines_pakets(self) -> None:
        """Gemessen: rund 36 Zeilen je Paketbau ("check: fpkg verify: <Name> <Einzelheit>"). Bis zum Gegenlesen vom 28.12.2026
        blieben ihre Namen englisch. Forge schreibt sie nur nach bestandener Pruefung (build.rs: ein gescheiterter Schritt ist ein Fehler)."""
        de = _t("de")
        for roh, satz in (
                ("cnt body digest", "Container (CNT): Prüfsumme des Rumpfs"),
                ("fih format version 3 3", "Paketkopf (FIH): Formatversion 3 (gelesen: 3)"),
                ("cnt entry 0x0001 digest SelfSlotZero",
                 "Container (CNT): Eintrag 0x0001 ist die Prüfsummentabelle; ihr eigener Platz darin steht auf null, wie bei echten Paketen"),
                ("cnt general digest playgo", "Container (CNT): allgemeine Prüfsumme – PlayGo-Tabellen"),
                ("outer blocks decrypt to their imagedigs entry 0 of 7 failed",
                 "äußeres Abbild: alle Blöcke gegen ihre Einträge in imagedigs geprüft – gescheitert: 0 von 7"),
                ("outer inode 4 block signatures 12 block(s)", "äußeres Abbild: Blocksignaturen von Inode 4 (Blöcke: 12)"),
                ("si playgo-chunk.crc 36 bytes", "Anhang (SI): playgo-chunk.crc stimmt (36 Bytes)")):
            with self.subTest(roh=roh):
                self.assertEqual("Prüfung bestanden – " + satz, fc.zeile_verstaendlich("check: fpkg verify: " + roh, de))

    def test_ein_unbekannter_pruefschritt_bleibt(self) -> None:
        self.assertEqual("Prüfung bestanden – fpkg verify: a step Forge added later",
                         fc.zeile_verstaendlich("check: fpkg verify: a step Forge added later", _t("de")))
        self.assertEqual("Prüfung bestanden – a check Forge added later", fc.zeile_verstaendlich("check: a check Forge added later", _t("de")))

    def test_pruefsummen_nach_dem_schreiben(self) -> None:
        """Gegenlesen 28.12.2026: Der alte Satz kehrte den Sinn um ("werden beim Schreiben erfasst"). Forge liest diese Dateien
        NACH dem Schreiben noch einmal, weil sie dabei nicht im Ganzen von vorn nach hinten gelesen wurden."""
        self.assertEqual("Prüfsummen: 2 Dateien, die beim Schreiben nicht im Ganzen von vorn nach hinten gelesen wurden, werden jetzt "
                         "noch einmal gelesen.",
                         fc.zeile_verstaendlich("hashing 2 files not read whole, front to back, during the write", _t("de")))
        self.assertEqual("Hashes: now hashing 2 files that were not read whole, front to back, during the write.",
                         fc.zeile_verstaendlich("hashing 2 files not read whole, front to back, during the write", _t("en")))

    def test_die_pruefpunkte_eines_abbilds(self) -> None:
        """Gemessen: Nach dem Schreiben eines Abbilds meldet Forge Geometrie, letzte Gruppe, Stammordner und Container - in einer
        .ffpfsc dasselbe noch einmal fuer das Abbild darin ("inner image ..."). Bis zum Gegenlesen blieben diese Zeilen englisch."""
        de = _t("de")
        for roh, satz in (
                ("check: geometry: raw volume at byte 0, 512 B sectors, 64 KiB clusters",
                 "Prüfung bestanden – Geometrie: rohes Volume ab Byte 0, Sektoren zu 512 Bytes, Cluster zu 64 KiB"),
                ("check: geometry: PFS v2 at byte 0, mode 0x8, 64 KiB blocks, 26 blocks = 1703936 bytes, 10 inodes",
                 "Prüfung bestanden – Geometrie: PFS v2 ab Byte 0, Modus 0x8, Blöcke zu 64 KiB, 26 Blöcke = 1703936 Bytes, 10 Inodes"),
                ("check: inner image geometry: UFS2 at byte 0, 64 KiB blocks and fragments, 2048 blocks = file length, 4 groups of 513",
                 "Prüfung bestanden – inneres Abbild, Geometrie: UFS2 ab Byte 0, Blöcke und Fragmente zu 64 KiB, 2048 Blöcke = "
                 "Dateilänge, 4 Gruppen zu je 513"),
                ("check: inner image last group: 509 blocks, more than its 7 metadata blocks",
                 "Prüfung bestanden – inneres Abbild, letzte Gruppe: 509 Blöcke, mehr als ihre 7 Metadaten-Blöcke"),
                ("check: root directory: mode 0777", "Prüfung bestanden – Stammordner: Rechte 0777"),
                ("check: container: PPSA99999.ffpkg, 134217728 bytes in 2048 PFSC blocks (2048 compressed), stored in 621377 bytes (0%)",
                 "Prüfung bestanden – Container: PPSA99999.ffpkg, 134217728 Bytes in 2048 PFSC-Blöcken (komprimiert: 2048), "
                 "gespeichert in 621377 Bytes (0 %)"),
                ("check: inner image something Forge added later", "Prüfung bestanden – inneres Abbild, something Forge added later")):
            with self.subTest(roh=roh[:60]):
                self.assertEqual(satz, fc.zeile_verstaendlich(roh, de))

    def test_die_liste_der_beim_bau_entstandenen_dateien(self) -> None:
        """Forge haengt an jede Datei, was mit ihr geschah, und kuerzt nach zehn mit "and N more" (package.rs) - beides blieb englisch."""
        de = _t("de")
        kopf = "check: source hashes: 2 of 5 packaged files are the source's bytes (0 as container entries); made by the build: "
        self.assertEqual("Prüfung bestanden – 2 von 5 Dateien im Paket sind Byte für Byte die der Quelle (0 als Container-Einträge); "
                         "beim Bau entstanden: eboot.bin (repariert), sce_sys/keystone (erzeugt), sce_sys/param.json (umgeschrieben)",
                         fc.zeile_verstaendlich(kopf + "eboot.bin (repaired), sce_sys/keystone (generated), sce_sys/param.json (rewritten)", de))
        self.assertTrue(fc.zeile_verstaendlich(kopf + "a.prx (repaired), b.prx (repaired) and 3 more", de).endswith(
            "beim Bau entstanden: a.prx (repariert), b.prx (repariert) und 3 weitere"))
        self.assertTrue(fc.zeile_verstaendlich(kopf + "a.prx (repaired), b.prx (something new)", de).endswith(
            "beim Bau entstanden: a.prx (repariert), b.prx (something new)"), "ein unbekannter Teil bleibt, wie Forge ihn schreibt")

    def test_repariert_mit_mehreren_teilen(self) -> None:
        zeile = "fpkg: repairing sce_module/libc.prx: older signature rewritten to the PS5 one, version records realigned (+16 bytes at 0x4000)"
        self.assertEqual("Paket: sce_module/libc.prx repariert – ältere Signatur auf die der PS5 umgeschrieben, Versionseinträge neu "
                         "ausgerichtet (+16 Bytes bei 0x4000)", fc.zeile_verstaendlich(zeile, _t("de")))

    def test_eine_quelle_in_einer_huelle(self) -> None:
        """Forge beschreibt eine Quelle mit entpackten Packs als "<Quelle> with zstd packs unpacked"; der Zusatz stand englisch im Pfad."""
        de = _t("de")
        ordner = "folder D:\\Spiele\\PS5 zstd (8 files, 0 empty dirs)"
        self.assertEqual("Vorabprüfung [OK] Quelle: Ordner D:\\Spiele\\PS5 zstd (Dateien: 8, leere Ordner: 0), zstd-Packs entpackt – "
                         "Dateien: 18, 0.0 GiB",
                         fc.zeile_verstaendlich("readiness [ok] source: " + ordner + " with zstd packs unpacked: 18 files, 0.0 GiB", de))
        self.assertEqual("Paket: Planung für Ordner D:\\Spiele\\PS5 zstd (Dateien: 8, leere Ordner: 0), LZ4-Packs entpackt (gepackte "
                         "Dateien: 13, Bände: 1)",
                         fc.zeile_verstaendlich("fpkg: planning " + ordner + " with LZ4 packs unpacked (13 packed files in 1 volumes)", de))
        self.assertEqual("Quelle: exFAT-Abbild D:\\Spiele\\klein.exfat (1566 Cluster zu 64 KiB), zstd-Packs entpackt, mit 2 Änderungen",
                         fc.zeile_verstaendlich("source: exfat D:\\Spiele\\klein.exfat (64 KiB clusters, 1566 clusters) with zstd packs "
                                                "unpacked with 2 edits", de), "eine Huelle in der Huelle")
        self.assertEqual("Quelle: something new, zstd-Packs entpackt",
                         fc.zeile_verstaendlich("source: something new with zstd packs unpacked", de), "das Unbekannte darin bleibt")

    def test_die_zeilen_zur_laufzeit_unter_allen_drei_marken(self) -> None:
        """Forge schreibt dieselbe Zeile als "AMPR:", "zstd:" oder "LZ4:" - je nachdem, was es mit den Packs tut (lz4.rs, zstd_pack.rs)."""
        de = _t("de")
        for marke in ("AMPR", "zstd", "LZ4"):
            with self.subTest(marke=marke):
                self.assertEqual("AMPR EMU: Dump Forge setzt ampr-emu-ng 0.5.1 unter fakelib/libSceAmpr.sprx ein.",
                                 fc.zeile_verstaendlich(marke + ": installing ampr-emu-ng 0.5.1 at fakelib/libSceAmpr.sprx", de))
                self.assertEqual("AMPR EMU: fakelib/alt.sprx wird weggelassen.",
                                 fc.zeile_verstaendlich(marke + ": leaving out fakelib/alt.sprx", de))
                self.assertEqual("⚠ AMPR EMU: ampr_emu.index lässt sich nicht lesen (beschädigt). Dump Forge meldet: Größe in Bytes: 3; "
                                 "kein Pfadindex (falsche Kennung am Dateianfang)",
                                 fc.zeile_verstaendlich(marke + ": ampr_emu.index does not read (damaged): 3 bytes, not a path index: "
                                                        "bad magic", de))
        self.assertEqual("XYZ: installing ampr-emu-ng 0.5.1 at fakelib/libSceAmpr.sprx",
                         fc.zeile_verstaendlich("XYZ: installing ampr-emu-ng 0.5.1 at fakelib/libSceAmpr.sprx", de))

    def test_weglassen_und_stufen_sagen_nicht_paket(self) -> None:
        """Dieselbe Zeile und dieselben Stufen kommen auch beim Bau eines Abbilds (gemessen: scan, preflight, write, verify, finalize)."""
        for schluessel in ("ps5pkg.forge_ampr_datei_raus", "ps5pkg.forge_stage_write", "ps5pkg.forge_stage_verify"):
            for sprache, wort in zip(SPRACHEN, ("paket", "package", "paquete", "pacchetto", "paquet")):
                self.assertNotIn(wort, STRINGS[schluessel][sprache].lower(), (schluessel, sprache))

    def test_das_urteil_zur_ampr_emu_index(self) -> None:
        """Aus source.rs gelesen: Forge nennt, was an der Datei nicht stimmt, ein Beispiel und was weiter mit ihr geschieht."""
        de = _t("de")
        name = "readiness [warning] not met: ampr_emu.index for a libSceAmpr title "
        folge = "a package, image or folder made from it carries one generated from its files"
        self.assertEqual("⚠ Vorabprüfung, Bedingung nicht erfüllt: ampr_emu.index für einen Titel mit libSceAmpr: Die ampr_emu.index des "
                         "Ordners ist veraltet (aufgeführt, aber nicht vorhanden: 0; nicht aufgeführt: 1; abweichende Größen: 0; "
                         "Beispiel: data/neu.bin ist nicht aufgeführt) – ein Paket, Abbild oder Ordner daraus bekommt eine neue, erzeugt "
                         "aus seinen Dateien",
                         fc.zeile_verstaendlich(name + "(the folder's ampr_emu.index is stale (0 listed missing, 1 unlisted, 0 sizes "
                                                "differ; data/neu.bin is not listed): " + folge + ")", de))
        self.assertIn("Dump Forge beanstandet die ampr_emu.index (Meldung: die AMPR-Laufzeit nimmt die ampr_emu.index so nicht an – ihr "
                      "fehlt der Kopf mit der Kennung AMPRIDX3) – ein Paket,",
                      fc.zeile_verstaendlich(name + "(ampr_emu.index is not one the AMPR runtime accepts: it has no AMPRIDX3 header; "
                                             + folge + ")", de))
        self.assertIn("(Meldung: die AMPR-Laufzeit nimmt die ampr_emu.index so nicht an – a reason Forge added later) – ein Paket,",
                      fc.zeile_verstaendlich(name + "(ampr_emu.index is not one the AMPR runtime accepts: a reason Forge added later; "
                                             + folge + ")", de), "ein unbekannter Grund bleibt, wie Forge ihn schreibt")
        self.assertEqual("⚠ Vorabprüfung, Bedingung nicht erfüllt: ampr_emu.index for a libSceAmpr title (a verdict Forge added later)",
                         fc.zeile_verstaendlich(name + "(a verdict Forge added later)", de), "ein unbekanntes Urteil bleibt stehen")

    def test_der_grund_zu_einer_beschaedigten_ampr_emu_index_ist_geschachtelt(self) -> None:
        """Zweite Messung: "352 bytes, path index: record 3 has no slot" - Groesse, Teil der Datei, Befund; jeder Teil wird uebersetzt."""
        de = _t("de")
        kopf = "AMPR: ampr_emu.index does not read (damaged): "
        self.assertEqual("⚠ AMPR EMU: ampr_emu.index lässt sich nicht lesen (beschädigt). Dump Forge meldet: Größe in Bytes: 352; Pfadindex: "
                         "Eintrag 3 hat keinen Tabellenplatz", fc.zeile_verstaendlich(kopf + "352 bytes, path index: record 3 has no slot", de))
        self.assertTrue(fc.zeile_verstaendlich(kopf + "352 bytes, path index: something Forge added later", de)
                        .endswith("Größe in Bytes: 352; Pfadindex: something Forge added later"), "ein unbekannter Befund bleibt stehen")

    def test_ein_beschaedigtes_abbild_nennt_seinen_grund(self) -> None:
        """Der Rahmen ``<Abbild>: <Grund>`` steht als letzter Eintrag: Er uebersetzt nur den Grund, und nur einen, den er kennt."""
        de = _t("de")
        self.assertEqual("D:\\x\\bild.ffpfs: / (Inode 2) ist kein Verzeichnis",
                         fc.fehler_verstaendlich("D:\\x\\bild.ffpfs: / (inode 2) is not a directory", de))
        self.assertEqual("D:\\x\\spiel.pkg: Das Paket ist beschädigt (an Stelle 0x800ff fehlt der Container mit der Kennung \\x7FCNT).",
                         fc.fehler_verstaendlich("D:\\x\\spiel.pkg: corrupt package: no \\x7FCNT container at 0x800ff", de))
        for text in ("D:\\x\\bild.exfat: something Forge added later", "D:\\x\\bild.ffpkg: Zugriff verweigert. (os error 5)"):
            self.assertEqual(text, fc.fehler_verstaendlich(text, de), "ein unbekannter Grund und ein Text des Betriebssystems bleiben")
        self.assertEqual(fm.FEHLER[-1][1], "ps5pkg.forge_abbild_grund", "der Rahmen muss der letzte Eintrag bleiben")

    def test_der_zweite_mehrzeilige_fehler(self) -> None:
        """Sonderdateien in einem .ffpkg: ein eigener Kopf, je Datei eine Zeile; eine unbekannte Art bleibt stehen."""
        roh = ("D:\\x\\b.ffpkg: ffpkg D:\\x\\b.ffpkg holds 2 special file(s) (symlinks, devices, FIFOs, sockets), which a package cannot "
               "hold:\n  data/a (unknown type)\n  data/b (something new)")
        self.assertEqual("D:\\x\\b.ffpkg: Das Abbild enthält Sonderdateien (Anzahl: 2; Verknüpfungen, Gerätedateien, FIFOs, Sockets), die ein "
                         "Paket nicht aufnehmen kann:\n  data/a (unbekannte Art)\n  data/b (something new)", fc.fehler_verstaendlich(roh, _t("de")))

    def test_gepackt_und_lose_zugleich_mit_beiden_teilen(self) -> None:
        self.assertEqual("LZ4: Dateien, die gepackt und zugleich lose vorliegen: 3 – gleich: 2 (die lose Datei bleibt), verschieden: 1 (die "
                         "gepackte Fassung wird genommen): a.dat, b.dat, c.dat",
                         fc.zeile_verstaendlich("LZ4: 3 files both packed and on disk: 2 identical (plain copy kept), 1 different (packed copy "
                                                "used): a.dat, b.dat, c.dat", _t("de")))

    def test_absagen_beim_direkten_aendern(self) -> None:
        """So antwortet Forge auf den Aufruf des Wiederherstellens (``edit --mkdir ... --check``) bei Abbildern, die es nur neu baut."""
        de = _t("de")
        self.assertEqual("Ein .pkg lässt sich nur neu bauen, nicht direkt ändern.", fc.fehler_verstaendlich("a .pkg can only be rebuilt, not edited in place", de))
        self.assertIn("  Hinzufügen von D:\\neu.bin als ../x.bin: „../x.bin“ ist kein gültiger Pfad im Spiel",
                      fc.fehler_verstaendlich("preflight failed:\n  add D:\\neu.bin as ../x.bin: \"../x.bin\" is not a valid game path", de))

    def test_die_geometrie_in_der_klammer_ist_die_des_schnellen_wegs(self) -> None:
        """Gegenlesen: Im deutschen Satz stand die Klammer hinter "ab" und las sich wie die Geometrie des Abbilds."""
        self.assertEqual("Die Geometrie des Abbilds weicht vom schnellen Weg von ShadowMount+ (Sektoren zu 512 Bytes, Cluster zu 64 KiB) "
                         "ab; eine Umwandlung in .exfat baut es neu auf.",
                         fc.befund_verstaendlich("geometry differs from the SMP fast path (512 B sectors, 64 KiB clusters); converting "
                                                 "to .exfat rebuilds it", _t("de")))

    def test_nur_das_ziel_selbst_gibt_es_schon(self) -> None:
        """"<Ziel> already exists" ist eine Ursache der Vorabpruefung; dieselben Worte am Ende einer anderen Zeile sind es nicht."""
        de = _t("de")

        def folge(roh: str) -> str:
            return fc.fehler_verstaendlich(KOPF + "\n  " + roh, de).split("\n")[1]

        self.assertEqual("  D:\\Spiele\\aus.exfat gibt es schon", folge("D:\\Spiele\\aus.exfat already exists"))
        self.assertEqual("  rename a.bin to b.bin: b.bin already exists", folge("rename a.bin to b.bin: b.bin already exists"))
        self.assertEqual("  Hinzufügen von D:\\Spiele\\neu.bin als data/neu.bin: data/neu.bin gibt es schon",
                         folge("add D:\\Spiele\\neu.bin as data/neu.bin: data/neu.bin already exists"))
        self.assertEqual("  Hinzufügen von D:\\Spiele\\neu.bin als data/neu.bin: a reason Forge added later",
                         folge("add D:\\Spiele\\neu.bin as data/neu.bin: a reason Forge added later"))

    def test_ein_grund_im_grund_endet(self) -> None:
        """Die Tiefe ist begrenzt (:data:`forge_meldungen._TIEFE`) - auch eine unsinnig tief geschachtelte Zeile kommt zurueck."""
        tief = "source: folder D:\\x (1 files, 0 empty dirs)" + " with zstd packs unpacked" * 40
        satz = fc.zeile_verstaendlich(tief, _t("de"))
        self.assertTrue(satz.startswith("Quelle: "), satz[:80])
        self.assertEqual(fm._TIEFE + 1, satz.count("zstd-Packs entpackt"), satz[-200:])

    def test_der_befund_einer_quelle(self) -> None:
        self.assertEqual("eboot.bin fehlt im Stammordner des Spiels", fc.befund_verstaendlich("eboot.bin is missing at the game root", _t("de")))
        self.assertEqual("a finding Forge added later", fc.befund_verstaendlich("a finding Forge added later", _t("de")))
        quelle = (PROJEKT / "ps5_validator" / "ui" / "ps5_pkg_fenster.py").read_text(encoding="utf-8")
        self.assertIn('self._protokoll("[Dump Forge] %s" % forge.befund_verstaendlich(befund, self.t))', quelle)

    def test_die_zeilen_zu_sonys_metadaten(self) -> None:
        """Gefunden am 28.12.2026 vom echten Lauf durchs Fenster: Die Zeile "warning: metadata not restored ..." stand englisch im
        Protokoll. Die drei Wortlaute sind gemessen (14./15.12.2026, ``tests/test_sony_metadaten.py``)."""
        de = _t("de")
        self.assertEqual("⚠ Metadaten: nicht geholt (param.json nennt keine Update-Adresse (versionFileUri)) – Dump Forge baut das "
                         "Spiel, wie es ist.",
                         fc.zeile_verstaendlich("warning: metadata not restored, building the game as it is: param.json names no "
                                                "versionFileUri: give the URL or file of the game's version XML, manifest or _sc.pkg", de))
        self.assertEqual("⚠ Metadaten: nicht geholt (a reason Forge added later) – Dump Forge baut das Spiel, wie es ist.",
                         fc.zeile_verstaendlich("warning: metadata not restored, building the game as it is: a reason Forge added later",
                                                de), "ein unbekannter Grund bleibt, wie Forge ihn schreibt")
        self.assertEqual("Metadaten: Das Ergebnis bekommt Dateien von Sony (Anzahl: 3, neu: 2, ersetzt: 1): sce_sys/param.json, "
                         "sce_sys/playgo-chunk.dat, sce_sys/icon0.png",
                         fc.zeile_verstaendlich("metadata: the output gets Sony's 3 files (2 added, 1 replaced): sce_sys/param.json, "
                                                "sce_sys/playgo-chunk.dat, sce_sys/icon0.png", de))
        self.assertIn("Anzahl: 1,", fc.zeile_verstaendlich("metadata: the output gets Sony's 1 file (1 added, 0 replaced): "
                                                           "sce_sys/playgo-chunk.dat", de))
        self.assertEqual("Metadaten: nichts zu holen – die Dateien des Spiels stimmen mit denen von Sony überein.",
                         fc.zeile_verstaendlich("metadata: nothing to restore: the game's files match Sony's", de))
        for anders in ("metadata: nothing to restore: a wording Forge added later",
                       "metadata: the output gets Sony's 2 files (another count): sce_sys/param.json"):
            self.assertEqual(anders, fc.zeile_verstaendlich(anders, de), "ein anderer Wortlaut bleibt stehen")
        for sprache in SPRACHEN:
            for schluessel in ("ps5pkg.forge_metadaten_geholt", "ps5pkg.forge_metadaten_nicht", "ps5pkg.forge_metadaten_gleich"):
                self.assertTrue(STRINGS[schluessel][sprache].strip(), (schluessel, sprache))

    def test_die_gruende_der_playgo_aufteilung(self) -> None:
        """Gemessen: Forge 0.7.3 schreibt "playgo-ficm.dat puts every file in chunk 0" - das alte Muster kannte nur die kurze Form."""
        rahmen = "fpkg: PlayGo: the game's own layout is not kept (%s); building the generated layout"
        for grund in ("playgo-ficm.dat puts every file in chunk 0", "every file is in chunk 0"):
            self.assertIn("<ps5pkg.playgo_grund_ein_chunk>", fc.zeile_verstaendlich(rahmen % grund, _marke), grund)
        self.assertEqual(_t("de")("ps5pkg.forge_playgo_eigen_nicht", grund="playgo-hash-table.dat ist beschädigt"),
                         fc.zeile_verstaendlich(rahmen % "playgo-hash-table.dat is damaged", _t("de")))


class UnbekanntesBleibtTests(unittest.TestCase):
    def test_nichts_wird_verschluckt_oder_umgedeutet(self) -> None:
        de = _t("de")
        for text in ("fpkg: something Forge added later", "", "530 Login incorrect.", "[WinError 5] Zugriff verweigert: 'D:\\x'",
                     "erste Zeile\n  sce_sys/param.json is missing", "Datei: gibt es nicht", "x already exists\nund mehr"):
            with self.subTest(text=text):
                self.assertEqual(text, fc.zeile_verstaendlich(text, de))
                self.assertEqual(text, fc.fehler_verstaendlich(text, de))
                self.assertEqual(text, fc.befund_verstaendlich(text, de))
        self.assertIsNone(fm.zeile("fpkg: something Forge added later", de))

    def test_eine_folgezeile_ohne_forges_kopf_ist_kein_fehler_der_vorabpruefung(self) -> None:
        self.assertEqual("eboot.bin is missing at the game root", fc.fehler_verstaendlich("eboot.bin is missing at the game root", _t("de")),
                         "allein kommt sie nur als Befund (Seite PKG / FPKG)")


if __name__ == "__main__":
    unittest.main(verbosity=2)
