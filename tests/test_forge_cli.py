# -*- coding: utf-8 -*-
"""Die Huelle um die Befehlszeile von Dump Forge (``utils/forge_cli.py``, seit 16.11.2026).

Zwei Arten von Pruefung:

* **Mit einer Attrappe** (ein Python-Skript, das Forges Ausgabe nachmacht: je Ereignis eine JSON-Zeile auf stdout, die
  Kurzfassung auf stderr): Fortschritt, gekuerzte Protokollzeilen, Fehlerwege, Abbruch.
* **Mit der echten, mitgelieferten Befehlszeile** (``Dump-Forge-CLI/<Plattform>/``), wo es sie fuer diese Plattform gibt:
  ein kleines, selbst gebautes Spiel (eigene ``param.json``, Zufallsbytes als ``eboot.bin``) wird zum Paket gebaut, und
  aus ihm entstehen alle vier Abbildformate, die dann ebenfalls zum Paket gebaut werden.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import textwrap
import time
import unittest
from pathlib import Path
from unittest import mock

PROJEKT = Path(__file__).resolve().parent.parent
if str(PROJEKT) not in sys.path:
    sys.path.insert(0, str(PROJEKT))

import pruefumgebung                                        # noqa: E402
pruefumgebung.umlenken("forgecli")

from ps5_validator.utils import forge_cli as fc              # noqa: E402
from ps5_validator.utils import ps5_pkg_werkzeug as wz       # noqa: E402

#: Ein PNG mit einem Pixel (fuer das Cover in Forges ``inspect``).
_PNG = ("iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAYAAAAfFcSJAAAADUlEQVR42mNkYPhfDwAChwGA60e6kgAAAABJRU5ErkJggg==")

_ATTRAPPE = textwrap.dedent('''
    import json, os, sys, time
    modus = os.environ.get("FAKE_MODUS", "ok")
    args = sys.argv[1:]
    def ev(**k):
        print(json.dumps(k), flush=True)
    if args[0] == "inspect":
        if modus == "inspect_fehler":
            print("ps5-dump-forge: kaputte Quelle", file=sys.stderr)
            sys.exit(1)
        print(json.dumps(json.loads(os.environ["FAKE_INSPECT"])))
        sys.exit(0)
    ziel = args[args.index("-o") + 1]
    ev(kind="stages", job=1, stages=["scan", "preflight", "write", "verify", "finalize"])
    ev(kind="progress", job=1, stage="scan", done=0, total=0)
    for i in range(8):
        ev(kind="log", job=1, line="fpkg: leaving out Media/x%d.esbak (build-project file)" % i)
    ev(kind="log", job=1, line="package: content id UP0000-PPSA00001_00-AAAA, about 1 MiB")
    if os.environ.get("FAKE_PLAYGO"):
        ev(kind="log", job=1, line=os.environ["FAKE_PLAYGO"])
    ev(kind="progress", job=1, stage="write", done=50, total=100)
    if modus == "lang":
        time.sleep(60)
    if modus == "ok":
        open(ziel, "wb").write(b"\\x7fFIH" + b"x" * 60)
        ev(kind="progress", job=1, stage="finalize", done=100, total=100)
        ev(kind="done", job=1, result={"Ok": {"output": ziel, "bytes": 64, "files": 3,
            "checks": ["fpkg verify: a", "fpkg verify: b", "check: c"],
            "verify": {"mode": os.environ.get("FAKE_VERIFY", "fast"), "checked_bytes": 4, "total_bytes": 8,
                       "samples": 2, "seed": 7}}})
        print("ps5-dump-forge: wrote " + ziel, file=sys.stderr)
        sys.exit(0)
    if modus == "err":
        ev(kind="done", job=1, result={"Err": "the output already exists"})
        print("ps5-dump-forge: failed: the output already exists", file=sys.stderr)
        sys.exit(1)
    if modus == "absturz":
        print("ps5-dump-forge: failed: boom", file=sys.stderr)
        sys.exit(1)
    if modus == "ohne_ergebnis":
        sys.exit(0)
    if modus == "ohne_datei":
        ev(kind="done", job=1, result={"Ok": {"output": ziel + ".gibtsnicht", "bytes": 1, "files": 1,
                                              "checks": [], "verify": {"mode": "fast"}}})
        sys.exit(0)
''')


class _MitAttrappe(unittest.TestCase):
    """Legt die Attrappe an und ruft ``forge_cli`` mit ``werkzeug=python``, ``vorspann=(skript,)`` auf."""

    def setUp(self) -> None:
        self._temp = tempfile.TemporaryDirectory()
        self.addCleanup(self._temp.cleanup)
        self.ordner = Path(self._temp.name)
        self.skript = self.ordner / "forge_attrappe.py"
        self.skript.write_text(_ATTRAPPE, encoding="utf-8")
        self.ziel = str(self.ordner / "aus" / "Spiel [PPSA00001].pkg")

    def _bauen(self, modus: str = "ok", **kw):
        zeilen: list[str] = []
        fortschritt: list[tuple[int, str]] = []
        with mock.patch.dict(os.environ, {"FAKE_MODUS": modus}):
            erg = fc.bauen(sys.executable, str(self.ordner / "quelle"), self.ziel, zeile=zeilen.append,
                           fortschritt=lambda p, s: fortschritt.append((p, s)), vorspann=(str(self.skript),), **kw)
        return erg, zeilen, fortschritt


class BauenMitAttrappeTests(_MitAttrappe):
    def test_ein_erfolgreicher_bau_liefert_ergebnis_fortschritt_und_zeilen(self) -> None:
        erg, zeilen, fortschritt = self._bauen()
        self.assertTrue(os.path.isfile(erg.pfad))
        self.assertEqual((64, 3), (erg.bytes, erg.dateien))
        self.assertEqual(3, len(erg.pruefungen))
        self.assertEqual(("fast", 4, 8, 2), (erg.modus, erg.geprueft_bytes, erg.gesamt_bytes, erg.proben))
        self.assertIn((0, "scan"), fortschritt)
        self.assertIn((50, "write"), fortschritt)
        # 100 % meldet das Fenster selbst nach dem Ablegen; aus dem Strom kommt hoechstens 99
        self.assertTrue(all(0 <= p <= 99 for p, _s in fortschritt))
        self.assertEqual([p for p, _s in fortschritt], sorted(p for p, _s in fortschritt))
        self.assertTrue(os.path.isdir(os.path.dirname(self.ziel)), "der Zielordner wird angelegt")

    def test_gleichartige_protokollzeilen_werden_gekuerzt_die_uebrigen_kommen_durch(self) -> None:
        _erg, zeilen, _f = self._bauen()
        weg = [z for z in zeilen if z.startswith("fpkg: leaving out ")]
        self.assertEqual(5, len(weg), "nur die ersten fuenf je Gruppe")
        self.assertIn("... und 3 weitere Zeilen dieser Art", zeilen)
        self.assertIn("package: content id UP0000-PPSA00001_00-AAAA, about 1 MiB", zeilen)
        self.assertFalse([z for z in zeilen if z.startswith("{")], "kein JSON im Protokoll")

    def test_forges_warnung_zu_wenige_playgo_chunks_kommt_ins_ergebnis(self) -> None:
        """Forum 14.12.2026: Ein Paket mit weniger PlayGo-Chunks, als das Spiel nutzt, wartet an der Konsole auf einen "Download"."""
        zeile = "fpkg: warning: the game uses 6 PlayGo chunks; the package gets 1"
        with mock.patch.dict(os.environ, {"FAKE_PLAYGO": zeile}):
            erg, zeilen, _f = self._bauen()
        self.assertEqual((6, 1), erg.playgo_zu_wenig)
        self.assertIn(zeile, zeilen, "die Zeile selbst kommt unveraendert an; uebersetzt wird im Fenster")

    def test_ohne_warnung_bleibt_der_merker_leer(self) -> None:
        with mock.patch.dict(os.environ, {"FAKE_PLAYGO": "fpkg: PlayGo: 6 chunks, from the chunk ids the game's files name"}):
            erg, _z, _f = self._bauen()
        self.assertIsNone(erg.playgo_zu_wenig)

    def test_der_modus_full_kommt_aus_dem_ergebnis(self) -> None:
        with mock.patch.dict(os.environ, {"FAKE_VERIFY": "full"}):
            erg, _z, _f = self._bauen()
        self.assertEqual("full", erg.modus)

    def test_ein_fehler_forges_kommt_mit_seinem_text(self) -> None:
        with self.assertRaises(wz.Fehler) as ctx:
            self._bauen("err")
        self.assertEqual("the output already exists", str(ctx.exception))

    def test_ein_absturz_ohne_ereignis_nimmt_den_text_aus_stderr(self) -> None:
        with self.assertRaises(wz.Fehler) as ctx:
            self._bauen("absturz")
        self.assertEqual("boom", str(ctx.exception))

    def test_ein_ende_ohne_ergebnis_ist_ein_fehler(self) -> None:
        with self.assertRaises(wz.Fehler) as ctx:
            self._bauen("ohne_ergebnis")
        self.assertIn("kein Ergebnis", str(ctx.exception))

    def test_meldet_forge_erfolg_aber_die_datei_fehlt_ist_das_ein_fehler(self) -> None:
        with self.assertRaises(wz.Fehler) as ctx:
            self._bauen("ohne_datei")
        self.assertIn("fehlt", str(ctx.exception))

    def test_der_abbruch_beendet_den_lauf_schnell_und_meldet_abgebrochen(self) -> None:
        start = time.monotonic()
        with self.assertRaises(wz.Fehler) as ctx:
            self._bauen("lang", abbruch=lambda: time.monotonic() - start > 1.0)
        self.assertEqual("abgebrochen", str(ctx.exception))
        self.assertLess(time.monotonic() - start, 30, "der Prozess ist beendet worden, nicht abgewartet")

    def test_ohne_abbruch_wird_ein_schon_verlangter_abbruch_vor_dem_start_erkannt(self) -> None:
        with self.assertRaises(wz.Fehler) as ctx:
            self._bauen("ok", abbruch=lambda: True)
        self.assertEqual("abgebrochen", str(ctx.exception))
        self.assertFalse(os.path.exists(self.ziel))


class PlaygoZeilenTests(unittest.TestCase):
    """Forges Zeilen zu den PlayGo-Chunks eines Pakets kommen in der Sprache des Programms an (Forum 14.12.2026)."""

    @staticmethod
    def _t(sprache: str):
        from ps5_validator.utils.i18n import STRINGS
        return lambda s, **w: STRINGS[s][sprache].format(**w)

    def test_beide_zeilen_werden_in_jeder_sprache_uebersetzt(self) -> None:
        zu_wenig = "fpkg: warning: the game uses 140 PlayGo chunks; the package gets 3"
        genannt = "fpkg: PlayGo: 6 chunks, from the chunk ids the game's files name"
        for sprache in ("de", "en", "es", "it", "fr"):
            with self.subTest(sprache=sprache):
                warnung = fc.zeile_verstaendlich(zu_wenig, self._t(sprache))
                self.assertTrue(warnung.startswith("⚠ PlayGo"), "Warnfarbe im Protokoll: " + warnung)
                self.assertIn("140", warnung)
                self.assertIn("3", warnung)
                self.assertIn(".ffpkg", warnung, "der Rat: ein Abbild")
                self.assertNotIn("the package gets", warnung)
                zeile = fc.zeile_verstaendlich(genannt, self._t(sprache))
                self.assertIn("6", zeile)
                self.assertNotIn("from the chunk ids", zeile)

    def test_ohne_vorsilbe_und_mit_leerraum_ebenso(self) -> None:
        self.assertEqual(self._t("de")("ps5pkg.forge_playgo_zu_wenig", spiel="9", paket="2"),
                         fc.zeile_verstaendlich("  warning: the game uses 9 PlayGo chunks; the package gets 2 ", self._t("de")))

    def test_andere_zeilen_forges_bleiben(self) -> None:
        for zeile in ("fpkg: warning: content id is off the PS5 pattern", "fpkg: PlayGo: languages as the game declares them: en",
                      "fpkg verify: si playgo-chunk.crc 4220 bytes"):
            with self.subTest(zeile=zeile):
                self.assertEqual(zeile, fc.zeile_verstaendlich(zeile, self._t("de")))

    #: Forges Wortlaut (0.7.3, gemessen 28.12.2026 bzw. aus ``build.rs`` und ``convert.rs``) -> was davon in jeder Sprache stehen muss.
    ZEILEN_073 = (
        ("fpkg: PlayGo: keeping the game's own layout: 4 chunks, 1 scenarios; 5 of 6 files placed from playgo-ficm.dat", ("4", "1", "5", "6")),
        ("fpkg: PlayGo: the game's own layout is not kept (one of its three playgo .dat tables is missing); building the generated layout",
         ("playgo-chunk.dat", "playgo-hash-table.dat", "playgo-ficm.dat")),
        ("fpkg: PlayGo: the game's own layout is not kept (its file map places 37% of the game's bytes, not 90%); building the generated layout",
         ("37", "90")),
        ("fpkg: PlayGo: the game's own layout is not kept (every file is in chunk 0); building the generated layout", ("chunk 0",)),
        ("fpkg: PlayGo: 2 file(s) not in the game's file map went to chunk 0: a.bin, b/c.bin", ("2", "a.bin, b/c.bin", "chunk 0")),
        ("fpkg: PlayGo: 3 chunk(s) hold no data in this dump and stay empty: 1, 7, 9", ("3", "1, 7, 9")),
        ("fself: signing 2 unsigned executables: eboot.bin, sce_module/libc.prx", ("2", "eboot.bin, sce_module/libc.prx")),
        ("fself: signing 12 unsigned executables: a.prx, b.prx and 2 more", ("12", "a.prx, b.prx, …")),
        ("PS4: leaving out decrypted/: 1 files, a dumper's unsigned copies", ("1", "decrypted/")),
    )

    def test_die_zeilen_der_0_7_3_werden_in_jeder_sprache_uebersetzt(self) -> None:
        englisch = ("own layout:", "is not kept", "building the", "file map", "went to", "hold no", "signing", "unsigned executables",
                    "leaving out", "tables is missing", "every file")
        for sprache in ("de", "en", "es", "it", "fr"):
            for zeile, drin in self.ZEILEN_073:
                with self.subTest(sprache=sprache, zeile=zeile):
                    satz = fc.zeile_verstaendlich(zeile, self._t(sprache))
                    self.assertNotEqual(zeile, satz)
                    self.assertFalse([w for w in englisch if w in satz], satz)
                    for teil in drin:
                        self.assertIn(teil.lower(), satz.lower())

    def test_ein_unbekannter_grund_bleibt_wie_forge_ihn_schreibt(self) -> None:
        zeile = "fpkg: PlayGo: the game's own layout is not kept (%s); building the generated layout"
        self.assertEqual(self._t("de")("ps5pkg.forge_playgo_eigen_nicht", grund="a reason Forge added later"),
                         fc.zeile_verstaendlich(zeile % "a reason Forge added later", self._t("de")))
        # Bis 28.12.2026 stand hier "scenario 1 names chunk 9 of 4" als unbekannter Grund - er steht in Forges playgo.rs und ist uebersetzt.
        self.assertEqual(self._t("de")("ps5pkg.forge_playgo_eigen_nicht", grund="Szenario 1 nennt Chunk 9 von 4"),
                         fc.zeile_verstaendlich(zeile % "scenario 1 names chunk 9 of 4", self._t("de")))

    def test_die_warnung_nach_dem_bau(self) -> None:
        self.assertEqual("", fc.playgo_warnung(fc.ForgeBau(pfad="x.pkg"), self._t("de")))
        warnung = fc.playgo_warnung(fc.ForgeBau(pfad="x.pkg", playgo_zu_wenig=(6, 1)), self._t("de"))
        self.assertEqual(self._t("de")("ps5pkg.forge_playgo_zu_wenig", spiel=6, paket=1), warnung)


class ArgumenteTests(unittest.TestCase):
    def test_die_vorgabe_ist_forges_schnelle_stufe_ohne_weitere_schalter(self) -> None:
        self.assertEqual(["convert", "Q", "--to", "pkg", "-o", "Z.pkg", "--kraken", "fast"],
                         fc.convert_argumente("Q", "Z.pkg"))

    def test_alle_schalter_kommen_an(self) -> None:
        a = fc.convert_argumente("Q", "Z.pkg", kraken="smallest", voll_pruefen=True, backport_entfernen=True, kerne=6)
        self.assertEqual(["--kraken", "smallest"], a[a.index("--kraken"):a.index("--kraken") + 2])
        self.assertEqual(["--threads", "6"], a[a.index("--threads"):a.index("--threads") + 2])
        self.assertIn("--full-verify", a)
        self.assertIn("--remove-backport", a)

    def test_null_kerne_heisst_alle_und_laesst_den_schalter_weg(self) -> None:
        self.assertNotIn("--threads", fc.convert_argumente("Q", "Z.pkg", kerne=0))

    def test_eine_unbekannte_stufe_wird_abgelehnt_statt_durchgereicht(self) -> None:
        with self.assertRaises(wz.Fehler):
            fc.convert_argumente("Q", "Z.pkg", kraken="langsam")
        self.assertEqual(("fast", "balanced", "smallest", "stored"), fc.KRAKEN_STUFEN)

    def test_der_pfad_steht_als_ein_argument_auch_mit_leerzeichen_und_sonderzeichen(self) -> None:
        a = fc.convert_argumente("C:/Spiele/Ein Spiel [PPSA1]/x.exfat", "D:/Aus Ordner/Ä ö.pkg")
        self.assertIn("C:/Spiele/Ein Spiel [PPSA1]/x.exfat", a)
        self.assertIn("D:/Aus Ordner/Ä ö.pkg", a)

    # ---------------- ein gepacktes Spiel beim Bauen entpacken (wie Dump Forge, 18.11.2026) ----------------
    def test_ohne_verfahren_wird_nicht_entpackt(self) -> None:
        a = fc.convert_argumente("Q", "Z.pkg")
        self.assertNotIn("--lz4-unpack", a)
        self.assertNotIn("--zstd-unpack", a)
        self.assertNotIn("--lz4-unpack", fc.convert_argumente("Q", "Z.pkg", entpacken=""))

    def test_die_packverfahren_haben_je_ihren_schalter(self) -> None:
        """Forges Schalter (``convert --help``): ``--lz4-unpack`` und ``--zstd-unpack``, beide fuer jedes Ziel ausser ``lz4``."""
        self.assertEqual(("lz4", "zstd"), fc.ENTPACK_VERFAHREN)
        for verfahren in fc.ENTPACK_VERFAHREN:
            with self.subTest(verfahren=verfahren):
                a = fc.convert_argumente("Q", "Z.pkg", entpacken=verfahren)
                self.assertIn("--%s-unpack" % verfahren, a)
                andere = [v for v in fc.ENTPACK_VERFAHREN if v != verfahren]
                self.assertTrue(all("--%s-unpack" % v not in a for v in andere), "nur der eine Schalter")
                self.assertEqual(["convert", "Q", "--to", "pkg", "-o", "Z.pkg"], a[:6], "vor den uebrigen Schaltern, hinter dem Ziel")

    def test_das_entpacken_gilt_zusammen_mit_kraken_und_backport(self) -> None:
        a = fc.convert_argumente("Q", "Z.pkg", kraken="balanced", backport_entfernen=True, entpacken="zstd")
        for schalter in ("--zstd-unpack", "--kraken", "--remove-backport"):
            self.assertIn(schalter, a)

    def test_ein_unbekanntes_verfahren_wird_abgelehnt_statt_durchgereicht(self) -> None:
        for falsch in ("zip", "LZ4", "lz4-unpack", "--zstd-unpack"):
            with self.subTest(falsch=falsch), self.assertRaises(wz.Fehler):
                fc.convert_argumente("Q", "Z.pkg", entpacken=falsch)

    def test_bauen_reicht_das_verfahren_an_den_prozess_weiter(self) -> None:
        """``bauen`` ruft Forge mit genau diesen Argumenten (``wz.laufen``) - nichts geht auf dem Weg verloren."""
        gesehen: list = []

        def laufen(exe, argumente, **kw):
            gesehen.append(list(argumente))
            raise wz.Fehler("nur die Argumente ansehen")

        with mock.patch.object(wz, "laufen", side_effect=laufen), self.assertRaises(wz.Fehler):
            fc.bauen("forge", "Q", os.path.join(tempfile.mkdtemp(), "Z.pkg"), entpacken="lz4")
        self.assertIn("--lz4-unpack", gesehen[0])


class FehlerVerstaendlichTests(unittest.TestCase):
    """Dump Forge lehnt einen Spielordner mit Verknuepfung, Junction oder Reparsepunkt englisch ab (gemessen 19.11.2026 an der echten
    Befehlszeile); das Protokoll zeigte den Text bisher so. ``fehler_verstaendlich`` uebersetzt die bekannte Liste, alles andere bleibt."""

    ORDNER = "C:\\Spiele\\Spiel"
    ECHT = ORDNER + " holds entries that cannot be converted:\n  symlink (not followed): Verbindung"

    @staticmethod
    def _t(sprache: str):
        from ps5_validator.utils.i18n import STRINGS
        return lambda schluessel, **werte: STRINGS[schluessel][sprache].format(**werte)

    def test_der_echte_text_wird_uebersetzt_und_nennt_ordner_und_eintrag(self) -> None:
        text = fc.fehler_verstaendlich(self.ECHT, self._t("de"))
        zeilen = text.splitlines()
        self.assertEqual(2, len(zeilen), text)
        self.assertIn(self.ORDNER, zeilen[0])
        self.assertIn("wandelt", zeilen[0])
        self.assertEqual("  symbolische Verknüpfung, Junction oder Reparsepunkt (wird nicht verfolgt): Verbindung", zeilen[1])
        self.assertNotIn("holds entries", text)

    def test_jede_art_hat_einen_text_in_jeder_sprache(self) -> None:
        from ps5_validator.utils.i18n import STRINGS
        schluessel = [*fc.SCAN_ARTEN.values(), "ps5pkg.forge_scan_kopf", "ps5pkg.forge_scan_mehr", "ps5pkg.forge_scan_mehr_eins",
                      "ps5pkg.forge_scan_zeile"]
        self.assertEqual(6, len(fc.SCAN_ARTEN))
        for s in schluessel:
            for sprache in ("de", "en", "es", "it", "fr"):
                with self.subTest(schluessel=s, sprache=sprache):
                    self.assertTrue(STRINGS[s][sprache].strip())
        text = "\n".join([self.ORDNER + " holds entries that cannot be converted:"]
                         + ["  %s: eintrag_%d" % (art, n) for n, art in enumerate(fc.SCAN_ARTEN)])
        for sprache in ("de", "en", "es", "it", "fr"):
            with self.subTest(sprache=sprache):
                uebersetzt = fc.fehler_verstaendlich(text, self._t(sprache))
                self.assertEqual(7, len(uebersetzt.splitlines()))
                self.assertNotIn(self.ORDNER + " holds entries", uebersetzt, "Forges Kopfzeile ist ersetzt")
                if sprache == "de":
                    self.assertNotIn("not followed", uebersetzt)

    def test_eine_gekuerzte_liste_sagt_wie_viele_es_noch_sind(self) -> None:
        text = self.ECHT + "\n  symlink (not followed): ... and 4 more"
        self.assertEqual("  symbolische Verknüpfung, Junction oder Reparsepunkt (wird nicht verfolgt): … und 4 weitere",
                         fc.fehler_verstaendlich(text, self._t("de")).splitlines()[-1])
        self.assertTrue(fc.fehler_verstaendlich(text, self._t("en")).splitlines()[-1].endswith("… and 4 more"))

    def test_bei_genau_einem_weiteren_eintrag_steht_die_einzahl(self) -> None:
        """Gegenlese 19.11.2026: "und 1 weitere" und "e altri 1" waeren falsch. Ab zwei Eintraegen bleibt es bei der Mehrzahl."""
        text = self.ECHT + "\n  symlink (not followed): ... and 1 more"
        erwartet = {"de": "… und ein weiterer", "en": "… and one more", "es": "… y uno más", "it": "… e un altro", "fr": "… et un de plus"}
        for sprache, ende in erwartet.items():
            with self.subTest(sprache=sprache):
                letzte = fc.fehler_verstaendlich(text, self._t(sprache)).splitlines()[-1]
                self.assertTrue(letzte.endswith(ende), letzte)
                self.assertNotIn("1 weitere", letzte)
        zwei = fc.fehler_verstaendlich(self.ECHT + "\n  symlink (not followed): ... and 2 more", self._t("it")).splitlines()[-1]
        self.assertTrue(zwei.endswith("… e altri 2"), zwei)

    def test_die_deutschen_und_der_italienische_text_nach_der_gegenlese(self) -> None:
        erwartet_de = {"symlink (not followed)": "symbolische Verknüpfung, Junction oder Reparsepunkt (wird nicht verfolgt)",
                       "name is not valid UTF-8": "Name ist kein gültiges UTF-8",
                       "name contains a backslash": "Name enthält einen umgekehrten Schrägstrich",
                       "hard link (more than one name)": "Hardlink (mehr als ein Name)",
                       "special file": "Spezialdatei", "unreadable": "nicht lesbar"}
        t_de = self._t("de")
        self.assertEqual(set(erwartet_de), set(fc.SCAN_ARTEN))
        for art, text in erwartet_de.items():
            with self.subTest(art=art):
                self.assertEqual(text, t_de(fc.SCAN_ARTEN[art]))
        self.assertEqual("il nome non è un UTF-8 valido", self._t("it")(fc.SCAN_ARTEN["name is not valid UTF-8"]))

    def test_franzoesisch_setzt_ein_leerzeichen_vor_den_doppelpunkt_die_anderen_nicht(self) -> None:
        """Gegenlese 19.11.2026: Die Zeile "<Art>: <Pfad>" kommt aus dem Text der Sprache (``ps5pkg.forge_scan_zeile``)."""
        fr = fc.fehler_verstaendlich(self.ECHT, self._t("fr")).splitlines()
        self.assertEqual("  lien symbolique, jonction ou point d’analyse (non suivi) : Verbindung", fr[1])
        self.assertIn("{ordner}".format(ordner=self.ORDNER) + " : ", fr[0], "auch die Kopfzeile hat das Leerzeichen")
        for sprache in ("de", "en", "es", "it"):
            with self.subTest(sprache=sprache):
                zeile = fc.fehler_verstaendlich(self.ECHT, self._t(sprache)).splitlines()[1]
                self.assertTrue(zeile.endswith("): Verbindung"), zeile)

    def test_ein_dateiname_mit_geschweiften_klammern_bleibt_wie_er_ist(self) -> None:
        text = self.ORDNER + " holds entries that cannot be converted:\n  symlink (not followed): {n} und {ordner}.bin"
        self.assertTrue(fc.fehler_verstaendlich(text, self._t("de")).endswith(": {n} und {ordner}.bin"))

    def test_ein_praefix_der_ausnahme_stoert_nicht_und_gehoert_nicht_zum_ordnernamen(self) -> None:
        zeilen = fc.fehler_verstaendlich("OSError: " + self.ECHT, self._t("de")).splitlines()
        self.assertEqual(2, len(zeilen))
        self.assertIn(self.ORDNER, zeilen[0])
        self.assertNotIn("OSError", zeilen[0], "der Ordnername beginnt mit dem Laufwerk, nicht mit dem Namen der Ausnahme")

    def test_jeder_andere_text_bleibt_unveraendert(self) -> None:
        for text in ("", "Dump Forge meldet einen Fehler ohne Text.", "Das Ziel gibt es schon: x.pkg",
                     "ist ein Ordner und enthaelt keine param.json", "holds entries that cannot be converted:"):
            with self.subTest(text=text):
                self.assertEqual(text, fc.fehler_verstaendlich(text, self._t("de")))

    def test_eine_neue_art_bleibt_wie_sie_ist(self) -> None:
        text = self.ECHT + "\n  sparse file (new in Forge): grosse.bin\n  weitere Zeile ohne Doppelpunkt"
        zeilen = fc.fehler_verstaendlich(text, self._t("de")).splitlines()
        self.assertEqual("  sparse file (new in Forge): grosse.bin", zeilen[2])
        self.assertEqual("  weitere Zeile ohne Doppelpunkt", zeilen[3])


class ErkennungTests(unittest.TestCase):
    def test_abbildarten_nach_der_endung_gleich_gross_oder_klein(self) -> None:
        for name, art in (("a.ffpkg", "ffpkg"), ("a.FFPFSC", "ffpfsc"), ("a.ffpfs", "ffpfs"), ("a.ExFAT", "exfat")):
            with self.subTest(name=name):
                self.assertEqual(art, fc.abbild_art(name))
        for name in ("a.pkg", "a.zip", "a", "a.exfat.txt"):
            with self.subTest(name=name):
                self.assertEqual("", fc.abbild_art(name))

    def test_ist_abbild_braucht_eine_vorhandene_datei(self) -> None:
        with tempfile.TemporaryDirectory() as t:
            vorhanden = os.path.join(t, "a.exfat")
            Path(vorhanden).write_bytes(b"x")
            self.assertTrue(fc.ist_abbild(vorhanden))
            self.assertFalse(fc.ist_abbild(os.path.join(t, "fehlt.exfat")))

    def test_werkzeug_suchen_findet_den_mitgelieferten_ordner_und_sonst_nichts(self) -> None:
        self.assertEqual("", fc.werkzeug_suchen([]))
        self.assertEqual("", fc.werkzeug_suchen(None))
        unter = fc.unterordner()
        if not unter:
            self.skipTest("fuer diese Plattform liefert das Programm keine Befehlszeile mit")
        with tempfile.TemporaryDirectory() as wurzel:
            ordner = Path(wurzel, fc.ORDNER, unter)
            ordner.mkdir(parents=True)
            (ordner / fc.dateiname()).write_bytes(b"x")
            self.assertEqual(str(ordner / fc.dateiname()), fc.werkzeug_suchen([wurzel]))

    def test_die_plattformordner_heissen_wie_im_projekt(self) -> None:
        for maschine, soll in (("AMD64", "win-x64"), ("ARM64", "win-arm64"), ("arm64", "win-arm64")):
            with self.subTest(windows=maschine), mock.patch.object(sys, "platform", "win32"), \
                    mock.patch.object(fc.platform, "machine", return_value=maschine):
                self.assertEqual((soll, "ps5-dump-forge.exe"), (fc.unterordner(), fc.dateiname()))
        # Seit Dump Forge 0.6.0 je Architektur eine Datei (vorher eine gemeinsame "macos-universal").
        for maschine, soll in (("arm64", "macos-arm64"), ("aarch64", "macos-arm64"), ("x86_64", "macos-x64")):
            with self.subTest(mac=maschine), mock.patch.object(sys, "platform", "darwin"), \
                    mock.patch.object(fc.platform, "machine", return_value=maschine):
                self.assertEqual((soll, "ps5-dump-forge"), (fc.unterordner(), fc.dateiname()))
        for maschine, soll in (("x86_64", "linux-x64"), ("AMD64", "linux-x64"), ("aarch64", "linux-arm64"), ("arm64", "linux-arm64"),
                               ("riscv64", ""), ("armv7l", "")):
            with self.subTest(linux=maschine), mock.patch.object(sys, "platform", "linux"), \
                    mock.patch.object(fc.platform, "machine", return_value=maschine):
                self.assertEqual(soll, fc.unterordner())

    def test_windows_arm64_faellt_auf_die_x64_fassung_zurueck_wenn_die_native_fehlt(self) -> None:
        with tempfile.TemporaryDirectory() as wurzel, mock.patch.object(sys, "platform", "win32"), \
                mock.patch.object(fc.platform, "machine", return_value="ARM64"):
            x64 = Path(wurzel, fc.ORDNER, "win-x64")
            x64.mkdir(parents=True)
            (x64 / "ps5-dump-forge.exe").write_bytes(b"x")
            self.assertEqual(str(x64 / "ps5-dump-forge.exe"), fc.werkzeug_suchen([wurzel]), "nur x64 da: die Emulation fuehrt sie aus")
            arm = Path(wurzel, fc.ORDNER, "win-arm64")
            arm.mkdir()
            (arm / "ps5-dump-forge.exe").write_bytes(b"x")
            self.assertEqual(str(arm / "ps5-dump-forge.exe"), fc.werkzeug_suchen([wurzel]), "die native geht vor")
        with tempfile.TemporaryDirectory() as wurzel, mock.patch.object(sys, "platform", "win32"), \
                mock.patch.object(fc.platform, "machine", return_value="AMD64"):
            arm = Path(wurzel, fc.ORDNER, "win-arm64")
            arm.mkdir(parents=True)
            (arm / "ps5-dump-forge.exe").write_bytes(b"x")
            self.assertEqual("", fc.werkzeug_suchen([wurzel]), "auf x64 gibt es keinen Ausweg auf die arm64-Datei")

    def test_das_hauptprogramm_sucht_ebenso_mit_rueckfall(self) -> None:
        """Gesamtpruefung 27.11.2026: ``_forge_befehlszeile`` (Aufgaben 1 bis 6, Seitenleiste) suchte nur im Ordner der Plattform. Die
        x64-EXE meldet auf einem ARM-Rechner ``ARM64`` (WMI), gebuendelt ist aber nur ``win-x64`` - dort fehlten dann alle Angaben."""
        import PS5ImageConverter_Pro_FINAL_revised as app
        with tempfile.TemporaryDirectory() as wurzel, mock.patch.object(sys, "platform", "win32"), \
                mock.patch.object(fc.platform, "machine", return_value="ARM64"), \
                mock.patch.object(app, "_bundled_resource",
                                  side_effect=lambda *teile: os.path.join(wurzel, *teile)
                                  if os.path.isfile(os.path.join(wurzel, *teile)) else ""):
            x64 = Path(wurzel, fc.ORDNER, "win-x64")
            x64.mkdir(parents=True)
            (x64 / "ps5-dump-forge.exe").write_bytes(b"x")
            self.assertEqual(("win-arm64", "win-x64"), fc.unterordner_reihe())
            self.assertEqual(str(x64 / "ps5-dump-forge.exe"), app.PS5ConverterGUI._forge_befehlszeile())


class MitgelieferteBefehlszeilenTests(unittest.TestCase):
    """``Dump-Forge-CLI/`` haelt je Plattform eine unveraenderte Datei der Freigabe: Herkunft laut README, Pruefsumme, Dateikopf."""

    ORDNER = Path(__file__).resolve().parent.parent / "Dump-Forge-CLI"
    #: Ordner -> (Dateiname, Kennzeichen am Dateianfang: ELF e_machine, PE Machine, Mach-O cputype). Seit Dump Forge 0.6.0 liefert
    #: der Autor fuer macOS je Architektur eine Datei (64-Bit-Mach-O), keine gemeinsame mehr.
    ERWARTET = {"win-x64": ("ps5-dump-forge.exe", ("pe", 0x8664)), "win-arm64": ("ps5-dump-forge.exe", ("pe", 0xAA64)),
                "linux-x64": ("ps5-dump-forge", ("elf", 0x3E)), "linux-arm64": ("ps5-dump-forge", ("elf", 0xB7)),
                "macos-arm64": ("ps5-dump-forge", ("macho", 0x0100000C)), "macos-x64": ("ps5-dump-forge", ("macho", 0x01000007))}
    #: Die Fassung der Freigabe, wie sie in jeder Datei steht.
    FASSUNG = b"0.7.4"

    def _tabelle(self) -> dict:
        text = (self.ORDNER / "README.md").read_text(encoding="utf-8")
        return {m.group(1): (m.group(2), m.group(3)) for m in re.finditer(
            r"\|\s*`([\w-]+)/`\s*\|\s*`(ps5-dump-forge(?:\.exe)?)`[^|]*\|\s*`([0-9a-f]{64})`", text)}

    def test_die_readme_nennt_jede_mitgelieferte_datei_mit_ihrer_pruefsumme(self) -> None:
        tabelle = self._tabelle()
        self.assertEqual(set(self.ERWARTET), set(tabelle), "ein Ordner fehlt in der Tabelle oder die Tabelle kennt einen zu viel")
        for ordner, (name, summe) in tabelle.items():
            with self.subTest(ordner=ordner):
                self.assertEqual(self.ERWARTET[ordner][0], name)
                datei = self.ORDNER / ordner / name
                self.assertTrue(datei.is_file(), str(datei))
                self.assertEqual(summe, hashlib.sha256(datei.read_bytes()).hexdigest(), "die Datei ist nicht mehr die der Freigabe")

    def test_jede_datei_ist_fuer_ihre_plattform_gebaut(self) -> None:
        import struct
        for ordner, (name, (art, kennzahl)) in self.ERWARTET.items():
            with self.subTest(ordner=ordner):
                d = (self.ORDNER / ordner / name).read_bytes()
                if art == "elf":
                    self.assertEqual(b"\x7fELF", d[:4])
                    self.assertEqual(kennzahl, struct.unpack_from("<H", d, 18)[0], "ELF e_machine")
                elif art == "pe":
                    self.assertEqual(b"MZ", d[:2])
                    pe = struct.unpack_from("<I", d, 0x3C)[0]
                    self.assertEqual(b"PE\0\0", d[pe:pe + 4])
                    self.assertEqual(kennzahl, struct.unpack_from("<H", d, pe + 4)[0], "PE Machine")
                else:
                    self.assertEqual(b"\xcf\xfa\xed\xfe", d[:4], "Mach-O, 64 Bit, eine Architektur (kein universal mehr)")
                    self.assertEqual(kennzahl, struct.unpack_from("<I", d, 4)[0], "Mach-O cputype")
                self.assertIn(self.FASSUNG, d, "die Fassung der Freigabe steht in der Datei")

    def test_die_plattformordner_stimmen_mit_der_auswahl_des_programms_ueberein(self) -> None:
        gewaehlt = set()
        for sp, maschine in (("win32", "AMD64"), ("win32", "ARM64"), ("darwin", "arm64"), ("darwin", "x86_64"), ("linux", "x86_64"),
                             ("linux", "aarch64")):
            with mock.patch.object(sys, "platform", sp), mock.patch.object(fc.platform, "machine", return_value=maschine):
                gewaehlt.add(fc.unterordner())
        self.assertEqual(set(self.ERWARTET), gewaehlt, "jeder gelieferte Ordner wird auch gewaehlt und umgekehrt")


class LesenMitAttrappeTests(_MitAttrappe):
    def _lesen(self, inspect: dict, pfad: str = "", modus: str = "ok"):
        pfad = pfad or str(self.ordner / "Spiel.exfat")
        if pfad.endswith(".exfat"):
            Path(pfad).write_bytes(b"x" * 2048)
        with mock.patch.dict(os.environ, {"FAKE_MODUS": modus, "FAKE_INSPECT": json.dumps(inspect)}):
            return fc.lesen(sys.executable, pfad, str(self.ordner), vorspann=(str(self.skript),))

    def _fakten(self, inspect: dict, name: str = "Spiel.pkg"):
        pfad = self.ordner / name
        pfad.write_bytes(b"x" * 64)
        with mock.patch.dict(os.environ, {"FAKE_MODUS": "ok", "FAKE_INSPECT": json.dumps(inspect)}):
            return fc.quellfakten_lesen(sys.executable, str(pfad), vorspann=(str(self.skript),))

    def test_ein_ps4_paket_liefert_keine_fakten(self) -> None:
        """Seit Dump Forge 0.7.0 liest ``inspect`` auch PS4-Pakete (``ps4_kind``); bis 0.6.4 scheiterte es und es gab ``None``.

        Gemessen 19.12.2026 mit 0.7.0 an einem echten PS4-Paket: ``kind`` = ``pkg``, ``ps4_kind`` = ``game``, ``lz4`` = ``null``, unter
        den Dateien ``sce_sys/playgo-chunk.dat`` - ohne die Sperre folgte daraus "PlayGo fehlt" fuer ein Spiel, das keinen Stub braucht.
        """
        antwort = {"kind": "pkg", "title_id": "CUSA00001", "content_id": "EP0000-CUSA00001_00-TESTSPIEL0000001", "lz4": None,
                   "ps4_kind": "game", "files": [{"path": "eboot.bin", "size": 1}, {"path": "sce_sys/playgo-chunk.dat", "size": 1}]}
        self.assertTrue(fc.ist_ps4_paket(antwort))
        self.assertIsNone(self._fakten(antwort))
        ps5 = dict(antwort, ps4_kind=None)
        self.assertFalse(fc.ist_ps4_paket(ps5))
        fakten = self._fakten(ps5)
        self.assertIsNotNone(fakten, "dieselbe Antwort ohne ps4_kind ist ein PS5-Paket und behaelt ihre Fakten")
        self.assertEqual("sce_sys/playgo-chunk.dat", fakten.playgo_merkmal)

    def test_ps4_ordner_und_abbild_bleiben_wie_bisher(self) -> None:
        """Einen PS4-Ordner und ein PS4-Abbild las schon 0.6.4 (mit ``param.json``); daran aendert die Sperre nichts
        (gemessen 19.12.2026: alte und neue Fassung liefern an beiden dieselben Fakten)."""
        for art in ("folder", "exfat", "ffpkg", "ffpfs", "ffpfsc"):
            with self.subTest(art=art):
                antwort = {"kind": art, "title_id": "CUSA00001", "ps4_kind": "game", "files": [{"path": "eboot.bin", "size": 1}]}
                self.assertFalse(fc.ist_ps4_paket(antwort))
        for kein_paket in (None, [], "pkg", {}, {"kind": "pkg"}, {"kind": "pkg", "ps4_kind": ""}, {"ps4_kind": "game"}):
            with self.subTest(antwort=kein_paket):
                self.assertFalse(fc.ist_ps4_paket(kein_paket))

    def test_ps4_ordner_bekommt_die_content_id_aus_der_param_sfo(self) -> None:
        """Dump Forge #122/#123: ``inspect`` nennt bis 0.7.0 fuer einen PS4-Ordner keine Content ID, das gebaute Paket traegt sie aber
        (gemessen 22.12.2026). Die Karte und ``{region}`` im Ausgabenamen brauchen sie auch."""
        from test_ps4_kenndateien import sfo_bauen
        cid = "UP0001-CUSA00001_00-KARTENSPIEL00001"
        spiel = self.ordner / "CUSA00001"
        (spiel / "sce_sys").mkdir(parents=True)
        antwort = {"kind": "folder", "title_id": "CUSA00001", "ps4_kind": "game", "content_id": None, "files": []}
        self.assertEqual("", self._lesen(antwort, str(spiel)).content_id, "ohne param.sfo bleibt sie leer")
        sfo = spiel / "sce_sys" / "param.sfo"
        for roh in (b"", b"kein SFO", sfo_bauen({"TITLE_ID": "CUSA00001"}), sfo_bauen({"CONTENT_ID": 7})):
            sfo.write_bytes(roh)
            self.assertEqual("", self._lesen(antwort, str(spiel)).content_id)
        sfo.write_bytes(sfo_bauen({"TITLE_ID": "CUSA00001", "CONTENT_ID": cid}))
        self.assertEqual(cid, self._lesen(antwort, str(spiel)).content_id)
        eigene = "EP0002-CUSA00001_00-AUSDERPARAMJSON0"
        self.assertEqual(eigene, self._lesen(dict(antwort, content_id=eigene), str(spiel)).content_id,
                         "nennt Dump Forge selbst eine, gilt die")

    def test_ein_abbild_wird_mit_titel_kennungen_cover_und_befunden_gelesen(self) -> None:
        info = self._lesen({"kind": "exfat", "title_id": "PPSA00001", "content_id": "UP0000-PPSA00001_00-AAAA",
                            "title_name": "Mein Spiel", "total_bytes": 999, "cover": "data:image/png;base64," + _PNG,
                            "param_json": {"contentVersion": "01.002.000"}, "findings": ["eine Warnung"],
                            "additional_content": False, "patch": False})
        self.assertTrue(info.ist_abbild)
        self.assertTrue(info.ist_quelle)
        self.assertFalse(info.ist_ordner)
        self.assertEqual(wz.TYP_ABBILD, info.typ)
        self.assertEqual("exfat", info.abbild)
        self.assertEqual(("PPSA00001", "UP0000-PPSA00001_00-AAAA", "Mein Spiel"), (info.title_id, info.content_id, info.titel))
        self.assertEqual(2048, info.groesse, "die Groesse der Datei, nicht der Inhalt")
        self.assertEqual(["eine Warnung"], info.befunde)
        self.assertEqual("01.002.000", info.version)
        self.assertTrue(os.path.isfile(info.icon))
        self.assertTrue(Path(info.icon).read_bytes().startswith(b"\x89PNG"))
        self.assertEqual(os.path.dirname(info.icon), info.arbeit)

    def test_der_titel_faellt_auf_die_param_json_zurueck(self) -> None:
        info = self._lesen({"kind": "ffpkg", "title_id": "PPSA00001", "param_json": {
            "localizedParameters": {"defaultLanguage": "en-US", "en-US": {"titleName": "Aus der Param"}}}})
        self.assertEqual("Aus der Param", info.titel)

    def test_ein_ordner_bleibt_ein_ordner_und_nimmt_den_inhalt_als_groesse(self) -> None:
        ordner = self.ordner / "Spielordner"
        ordner.mkdir()
        info = self._lesen({"kind": "folder", "title_id": "PPSA00001", "total_bytes": 4242}, pfad=str(ordner))
        self.assertTrue(info.ist_ordner)
        self.assertFalse(info.ist_abbild)
        self.assertEqual(4242, info.groesse)

    def test_ein_ungueltiges_cover_wird_ignoriert(self) -> None:
        for cover in (None, "", "kein-data-url", "data:image/png;base64,@@@@", "data:image/png;base64,aGFsbG8="):
            with self.subTest(cover=cover):
                info = self._lesen({"kind": "exfat", "title_id": "PPSA00001", "cover": cover})
                self.assertEqual("", info.icon)

    def test_ein_fehler_beim_lesen_kommt_als_fehler_mit_text(self) -> None:
        with self.assertRaises(wz.Fehler) as ctx:
            self._lesen({}, modus="inspect_fehler")
        self.assertIn("kaputte Quelle", str(ctx.exception))

    def test_die_paketinfo_kennt_abbild_und_quelle_nur_fuer_ihre_typen(self) -> None:
        paket = wz.PaketInfo(pfad="a.pkg", typ="FullDebug")
        ordner = wz.PaketInfo(pfad="d", typ=wz.TYP_ORDNER)
        abbild = wz.PaketInfo(pfad="a.exfat", typ=wz.TYP_ABBILD)
        self.assertEqual((False, False, False), (paket.ist_ordner, paket.ist_abbild, paket.ist_quelle))
        self.assertEqual((True, False, True), (ordner.ist_ordner, ordner.ist_abbild, ordner.ist_quelle))
        self.assertEqual((False, True, True), (abbild.ist_ordner, abbild.ist_abbild, abbild.ist_quelle))


# ------------------------------------------------------------------------------------------ die echte Befehlszeile
_EXE = fc.werkzeug_suchen([str(PROJEKT)])
_PARAM = {"contentId": "EP9999-PPSA99999_00-TESTSPIEL0000001", "titleId": "PPSA99999", "contentVersion": "01.000.000",
          "masterVersion": "01.00", "applicationCategoryType": 0, "applicationDrmType": "standard",
          "conceptId": "100000", "requiredSystemSoftwareVersion": "0x0200000000000000",
          "sdkVersion": "0x0200000000000000",
          "localizedParameters": {"defaultLanguage": "en-US", "en-US": {"titleName": "Testspiel"}}}


def _feste_bytes(anzahl: int, saat: str) -> bytes:
    """Nicht packbare, aber bei jedem Lauf gleiche Testdaten (SHA-256 im Zaehlermodus) - ohne die Kennung ``plgx``.

    Bis zum 15.12.2026 ``os.urandom`` (Pruefung): :meth:`EchteBefehlszeileTests._chunks_im_paket` sucht ``plgx`` im ganzen Paket, und
    ein zufaelliger Treffer in den Daten haette den Test selten und nicht nachstellbar kippen lassen.
    """
    teile, zaehler = [], 0
    while sum(map(len, teile)) < anzahl:
        teile.append(hashlib.sha256(("%s:%d" % (saat, zaehler)).encode("ascii")).digest())
        zaehler += 1
    return b"".join(teile)[:anzahl].replace(b"plgx", b"plgy")


#: Ein toter Proxy: Ginge ein echter Lauf mit ``--restore-metadata`` doch ins Netz, liefe er hier ins Leere statt zu Sony.
_KEIN_NETZ = {"HTTPS_PROXY": "http://127.0.0.1:9", "HTTP_PROXY": "http://127.0.0.1:9", "ALL_PROXY": "http://127.0.0.1:9",
              "https_proxy": "http://127.0.0.1:9", "http_proxy": "http://127.0.0.1:9", "all_proxy": "http://127.0.0.1:9",
              "NO_PROXY": "", "no_proxy": ""}


@unittest.skipUnless(_EXE, "fuer diese Plattform liegt keine Dump-Forge-Befehlszeile bei")
class EchteBefehlszeileTests(unittest.TestCase):
    """Das mitgelieferte ``ps5-dump-forge`` selbst - Ende zu Ende, mit einem kleinen eigenen Testspiel."""

    @classmethod
    def setUpClass(cls) -> None:
        cls._temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls._temp.cleanup)
        cls.ordner = Path(cls._temp.name)
        spiel = cls.ordner / "Spiel"
        (spiel / "sce_sys").mkdir(parents=True)
        (spiel / "sce_sys" / "param.json").write_text(json.dumps(_PARAM), encoding="utf-8")
        (spiel / "eboot.bin").write_bytes(_feste_bytes(4096, "eboot"))
        (spiel / "daten.bin").write_bytes(b"abc" * 4000)
        cls.spiel = str(spiel)
        cls.aus = cls.ordner / "aus"
        cls.aus.mkdir()

    def _paket_pruefen(self, erg: "fc.ForgeBau") -> None:
        self.assertTrue(os.path.isfile(erg.pfad))
        self.assertTrue(erg.pfad.lower().endswith(".pkg"))
        with open(erg.pfad, "rb") as f:
            self.assertEqual(b"\x7fFIH", f.read(4), "ein fertiges PS5-Paket beginnt mit \\x7fFIH")
        self.assertGreater(len(erg.pruefungen), 10, "Forge prueft Struktur und Digests des Pakets")
        self.assertTrue(any("fpkg verify" in z for z in erg.pruefungen))
        self.assertEqual("fast", erg.modus)
        self.assertEqual(4, erg.dateien, "param.json, eboot.bin, Daten und die erzeugten Metadaten")

    def test_ein_spielordner_wird_zum_paket(self) -> None:
        stufen: list[str] = []
        erg = fc.bauen(_EXE, self.spiel, str(self.aus / "aus_ordner.pkg"), fortschritt=lambda p, s: stufen.append(s))
        self._paket_pruefen(erg)
        for stufe in ("scan", "preflight", "compress", "write", "verify", "finalize"):
            self.assertIn(stufe, stufen)

    def test_jedes_abbildformat_wird_gelesen_und_zum_paket(self) -> None:
        for art in ("ffpkg", "ffpfsc", "ffpfs", "exfat"):
            with self.subTest(abbild=art):
                bild = str(self.ordner / ("Testspiel." + art))
                rc = subprocess.run([_EXE, "convert", self.spiel, "--to", art, "-o", bild], capture_output=True).returncode
                self.assertEqual(0, rc, "Forge baut das Abbild %s selbst" % art)
                info = fc.lesen(_EXE, bild, str(self.ordner))
                self.addCleanup(lambda i=info: i.arbeit and shutil.rmtree(i.arbeit, ignore_errors=True))
                self.assertTrue(info.ist_abbild)
                self.assertEqual(art, info.abbild)
                self.assertEqual(("PPSA99999", "EP9999-PPSA99999_00-TESTSPIEL0000001", "Testspiel"),
                                 (info.title_id, info.content_id, info.titel))
                erg = fc.bauen(_EXE, bild, str(self.aus / ("aus_%s.pkg" % art)))
                self._paket_pruefen(erg)

    def test_die_schnelle_und_die_vollstaendige_pruefung_unterscheiden_sich_im_modus(self) -> None:
        erg = fc.bauen(_EXE, self.spiel, str(self.aus / "voll.pkg"), voll_pruefen=True, kraken="stored")
        self.assertEqual("full", erg.modus)
        self.assertEqual(erg.gesamt_bytes, erg.geprueft_bytes, "jedes Byte")

    def test_ein_vorhandenes_ziel_wird_nicht_ersetzt_und_forges_text_kommt_an(self) -> None:
        ziel = str(self.aus / "doppelt.pkg")
        fc.bauen(_EXE, self.spiel, ziel)
        with self.assertRaises(wz.Fehler):
            fc.bauen(_EXE, self.spiel, ziel)
        self.assertEqual(0, len([n for n in os.listdir(self.aus) if n.endswith(".part") or ".part" in n]),
                         "Forge raeumt seine .part weg")

    def _spiel_mit_chunk_ids(self, name: str, daten: int) -> str:
        """Ein Testspiel, dessen ``sce_sys/playgo-chunkdefs.xml`` die Chunk-IDs 0 und 5 nennt (es nutzt also 6 Chunks)."""
        spiel = self.ordner / name
        (spiel / "sce_sys").mkdir(parents=True)
        (spiel / "sce_sys" / "param.json").write_text(json.dumps(_PARAM), encoding="utf-8")
        (spiel / "sce_sys" / "playgo-chunkdefs.xml").write_text('<chunks><chunk id="0"/><chunk id="5" label="x"/></chunks>',
                                                                encoding="utf-8")
        (spiel / "eboot.bin").write_bytes(_feste_bytes(4096, name + ":eboot"))
        (spiel / "daten.bin").write_bytes(_feste_bytes(daten, name + ":daten"))
        return str(spiel)

    @staticmethod
    def _chunks_im_paket(pfad: str) -> set:
        """Die Chunk-Zahl jeder PS5-Chunk-Tabelle (``plgx``, u16 bei +0x0A - wie Forges ``source_chunk_count``) im Paket."""
        daten = Path(pfad).read_bytes()
        zahlen, stelle = set(), daten.find(b"plgx")
        while stelle != -1:
            zahlen.add(int.from_bytes(daten[stelle + 0x0A:stelle + 0x0C], "little"))
            stelle = daten.find(b"plgx", stelle + 1)
        return zahlen

    def test_ein_spiel_bekommt_so_viele_playgo_chunks_wie_es_nennt(self) -> None:
        """Forum 14.12.2026 (Paket wartet auf "Download"): bis Forge 0.6.1 hatte jedes Paket einen Chunk. Gemessen 14.12.2026:
        0.6.0 schreibt hier 1 Chunk, 0.6.4 sechs."""
        zeilen: list[str] = []
        erg = fc.bauen(_EXE, self._spiel_mit_chunk_ids("SpielMitChunks", 1024 * 1024), str(self.aus / "chunks.pkg"),
                       zeile=zeilen.append)
        self.assertEqual({6}, self._chunks_im_paket(erg.pfad))
        self.assertTrue([z for z in zeilen if fc.PLAYGO_CHUNKS.match(z.strip())], "Forge nennt die Chunk-Zahl: %s" % zeilen)
        self.assertIsNone(erg.playgo_zu_wenig)

    @staticmethod
    def _playgo_tabellen(paket: str) -> "dict[str, bytes]":
        """Die vier PlayGo-Dateien aus dem Behaelter (``\\x7fCNT``) eines Debug-Pakets: Eintraege zu 32 Byte, Zahlen big-endian."""
        import struct
        namen = {0x1001: "playgo-chunk.dat", 0x2010: "playgo-hash-table.dat", 0x2011: "playgo-ficm.dat", 0x3000: "playgo-scenario.json"}
        roh = Path(paket).read_bytes()
        ab = roh.index(b"\x7fCNT")
        anzahl, _, tabelle = struct.unpack_from(">III", roh, ab + 0x10)
        aus = {}
        for i in range(anzahl):
            kennung, _n, _a, _b, wo, groesse = struct.unpack_from(">6I", roh, ab + tabelle + i * 0x20)
            if kennung in namen:
                aus[namen[kennung]] = roh[ab + wo:ab + wo + groesse]
        return aus

    @staticmethod
    def _playgo_zuordnung(tabellen: "dict[str, bytes]") -> "dict[bytes, int]":
        """Pfad-Hash -> Chunk: die Hashes ab 0x38 der Hash-Tabelle (Anzahl bei 0x24), dazu je ein Chunk (16 Bit) ab 0x10 der Dateiliste."""
        hashes, ficm = tabellen["playgo-hash-table.dat"], tabellen["playgo-ficm.dat"]
        anzahl = int.from_bytes(hashes[0x24:0x28], "little")
        return {hashes[0x38 + i * 8:0x40 + i * 8]: int.from_bytes(ficm[0x10 + i * 2:0x12 + i * 2], "little") for i in range(anzahl)}

    def test_ein_paket_behaelt_die_playgo_aufteilung_des_spiels(self) -> None:
        """Seit 0.7.3 (gemessen 28.12.2026): Mit allen drei Tabellen des Spiels traegt das Paket dieselbe Zuordnung Datei -> Chunk; fehlt
        eine, legt Forge eine eigene an und sagt es. Die Tabellen liefert ein Paket aus einem Testspiel mit Unreal-Paks (4 Chunks); in
        der Dateiliste sind die Chunks 1 und 3 vertauscht - aus den Dateinamen ergaebe sich das nicht, nur aus der Tabelle des Spiels."""
        vorlage = Path(self._spiel_mit_chunk_ids("SpielEigeneAufteilung", 1000))
        (vorlage / "sce_sys" / "playgo-chunkdefs.xml").unlink()
        paks = vorlage / "Game" / "Content" / "Paks"
        paks.mkdir(parents=True)
        for name, kib in (("pakchunk0-ps5.pak", 700), ("pakchunk1-ps5.pak", 400), ("pakchunk3-ps5.ucas", 600)):
            (paks / name).write_bytes(_feste_bytes(kib * 1024, name))
        erst = fc.bauen(_EXE, str(vorlage), str(self.aus / "aufteilung_vorlage.pkg"))
        tabellen = self._playgo_tabellen(erst.pfad)
        self.assertEqual(4, len(tabellen))
        ficm = bytearray(tabellen["playgo-ficm.dat"])
        for ab in range(0x10, len(ficm), 2):
            ficm[ab] = {1: 3, 3: 1}.get(ficm[ab], ficm[ab])
        self.assertNotEqual(tabellen["playgo-ficm.dat"], bytes(ficm))
        tabellen["playgo-ficm.dat"] = bytes(ficm)
        soll = self._playgo_zuordnung(tabellen)
        for fehlt, muster in (("", fc.PLAYGO_EIGEN), ("playgo-ficm.dat", fc.PLAYGO_EIGEN_NICHT)):
            with self.subTest(fehlt=fehlt):
                spiel = self.ordner / ("SpielAufteilung_" + (fehlt or "alle"))
                shutil.copytree(vorlage, spiel)
                for name, daten in tabellen.items():
                    if name != fehlt:
                        (spiel / "sce_sys" / name).write_bytes(daten)
                zeilen: list[str] = []
                erg = fc.bauen(_EXE, str(spiel), str(self.aus / ("aufteilung_%s.pkg" % (fehlt or "alle"))), zeile=zeilen.append)
                self.assertTrue([z for z in zeilen if muster.match(z.strip())], zeilen)
                self.assertEqual({4}, self._chunks_im_paket(erg.pfad))
                self.assertIsNone(erg.playgo_zu_wenig)
                neu = self._playgo_zuordnung(self._playgo_tabellen(erg.pfad))
                self.assertGreaterEqual(len(neu), 5, "jede Datei des Spiels ist zugeordnet")
                abweichend = {h: (soll.get(h), k) for h, k in neu.items() if soll.get(h) != k}
                self.assertEqual(not fehlt, not abweichend, abweichend)
                if not fehlt:
                    self.assertFalse(fc.quellfakten_lesen(_EXE, erg.pfad).paket_ein_chunk, "das Paket als Quelle")

    def test_mit_der_chunk_tabelle_allein_bekommt_das_paket_die_chunk_zahl_des_spiels(self) -> None:
        """Gesamtpruefung 28.12.2026 (belassener Punkt "PlayGo-Datei ohne Hash-Tabelle"): Forge 0.7.3 legt dann eine eigene Aufteilung
        an, und die Frage nach Sonys Tabelle kommt nicht. Gemessen: Das Paket traegt die Chunk-Zahl aus der ``playgo-chunk.dat`` des
        Spiels (4), obwohl kein Dateiname einen Chunk nennt - der Mangel, den Sonys Tabelle behebt (ein Chunk statt mehrerer), tritt
        hier nicht auf. Die Tabellen liefert ein Paket aus einem Testspiel mit Unreal-Paks."""
        vorlage = Path(self._spiel_mit_chunk_ids("SpielNurChunkTabelleVorlage", 1000))
        (vorlage / "sce_sys" / "playgo-chunkdefs.xml").unlink()
        paks = vorlage / "Game" / "Content" / "Paks"
        paks.mkdir(parents=True)
        for name, kib in (("pakchunk0-ps5.pak", 300), ("pakchunk1-ps5.pak", 200), ("pakchunk3-ps5.ucas", 200)):
            (paks / name).write_bytes(_feste_bytes(kib * 1024, name))
        tabellen = self._playgo_tabellen(fc.bauen(_EXE, str(vorlage), str(self.aus / "nur_chunk_vorlage.pkg")).pfad)
        self.assertEqual(4, int.from_bytes(tabellen["playgo-chunk.dat"][0x0A:0x0C], "little"), "die Tabelle des Spiels nennt 4 Chunks")
        for kurz, dabei in (("c", ("playgo-chunk.dat",)), ("cf", ("playgo-chunk.dat", "playgo-ficm.dat"))):
            with self.subTest(tabellen=dabei):
                spiel = Path(self._spiel_mit_chunk_ids("SpielNurChunkTabelle_" + kurz, 1000))
                (spiel / "sce_sys" / "playgo-chunkdefs.xml").unlink()
                for nr in range(4):
                    (spiel / ("teil%d.bin" % nr)).write_bytes(_feste_bytes(200 * 1024, "%s:teil%d" % (kurz, nr)))
                for name in dabei:
                    (spiel / "sce_sys" / name).write_bytes(tabellen[name])
                self.assertFalse(fc.quellfakten_lesen(_EXE, str(spiel)).paket_ein_chunk, "keine Frage nach Sonys Tabelle")
                zeilen: list[str] = []
                erg = fc.bauen(_EXE, str(spiel), str(self.aus / ("nur_chunk_%s.pkg" % kurz)), zeile=zeilen.append)
                gruende = [t.group("grund") for t in (fc.PLAYGO_EIGEN_NICHT.match(z.strip()) for z in zeilen) if t]
                self.assertEqual(["one of its three playgo .dat tables is missing"], gruende, zeilen)
                self.assertEqual({4}, self._chunks_im_paket(erg.pfad), "die Zahl aus der Tabelle des Spiels, nicht 1")
                self.assertIsNone(erg.playgo_zu_wenig)

    def test_sieht_forge_nur_die_huelle_gilt_nur_das_selbst_gelesene_sdk(self) -> None:
        """Gegenpruefung 17.12.2026: Ein ``.ffpfs`` mit eingepacktem exFAT zeigt Forge nur als eine Datei. Der Bericht sagte dann zu AMPR
        EMU, PlayGo und DLC "nichts noetig", obwohl niemand ins Spiel gesehen hatte. Das SDK liest das Programm selbst durch die Huelle:
        Ginge es mit verloren, fiele die Frage nach BACKPORT aus (Schlusspruefung am selben Tag)."""
        for pfade, huelle in ((["PPSA99999.exfat"], True), (["pfs_image.dat"], True), (["eboot.bin"], False), ([], False),
                              (["sce_sys/playgo-chunk.dat"], False),
                              (["eboot.bin", "daten/a.dat"], False)):
            with self.subTest(dateien=pfade), \
                    mock.patch.object(fc.programm_sdk, "eboot_sdk", return_value="10.00"), \
                    mock.patch.object(fc, "temp_ordner_anlegen", side_effect=OSError("kein Cover-Ordner")), \
                    mock.patch.object(fc, "inspect_daten", return_value={"lz4": None, "files": [{"path": p} for p in pfade]}):
                fakten = fc.quellfakten_lesen("forge", "spiel.ffpfs")
                self.assertIs(huelle, fakten.nur_huelle)
                self.assertEqual((None if huelle else False, "10.00"), (fakten.ampr_fehlt, fakten.eboot_sdk))
                self.assertTrue(fakten.backport_noetig("4.03"))
                self.assertIs(huelle, fc.lesen("forge", "spiel.ffpfs").fakten.nur_huelle, "auch die Anzeige von Seite 7")

    def test_ohne_playgo_tabelle_bekommt_das_paket_einen_chunk_und_die_fakten_sagen_es(self) -> None:
        """Forum 14.12.2026 (Resident Evil Village mit 2.0.7): Ein Dump ohne jede PlayGo-Tabelle ergibt ein Paket mit genau einem
        Chunk - Forge schreibt dazu weder eine Zeile noch eine Warnung (gemessen 14.12.2026 mit 0.6.4). Die Fakten aus ``inspect``
        erkennen den Fall vor dem Bau; ein Spiel, das Chunk-IDs nennt, faellt nicht darunter."""
        ohne = fc.quellfakten_lesen(_EXE, self.spiel)
        self.assertIsNotNone(ohne)
        self.assertTrue(ohne.paket_ein_chunk, "das Testspiel hat keine PlayGo-Tabelle")
        zeilen: list[str] = []
        erg = fc.bauen(_EXE, self.spiel, str(self.aus / "ein_chunk.pkg"), zeile=zeilen.append)
        self.assertEqual({1}, self._chunks_im_paket(erg.pfad))
        self.assertFalse([z for z in zeilen if fc.PLAYGO_CHUNKS.match(z.strip()) or fc.PLAYGO_ZU_WENIG.match(z.strip())],
                         "Forge schweigt dazu - darum sagt es der Bericht vor dem Bau")
        mit = fc.quellfakten_lesen(_EXE, self._spiel_mit_chunk_ids("SpielMitChunkIds", 1000))
        self.assertIsNotNone(mit)
        self.assertFalse(mit.paket_ein_chunk)

    def test_sonys_metadaten_ohne_adresse_baut_wie_bisher_und_sagt_warum(self) -> None:
        """Forum 14.12.2026, Weg 1: ``--restore-metadata`` an einem Spiel ohne ``versionFileUri`` laedt nichts herunter, warnt und baut
        trotzdem - mit einem Chunk (gemessen 14.12.2026 mit 0.6.4 an PPSA99004: "warning: metadata not restored, building the game as
        it is: param.json names no versionFileUri: ..."). Das Programm liest die Zeile und sagt es nach dem Bau auf Deutsch."""
        self.assertNotIn("versionFileUri", _PARAM, "sonst ginge der Test ins Netz")
        with mock.patch.dict(os.environ, _KEIN_NETZ):
            erg = fc.bauen(_EXE, self.spiel, str(self.aus / "sony_ohne_adresse.pkg"), sony_metadaten=True)
        self._paket_pruefen(erg)
        self.assertEqual("nicht", erg.metadaten)
        self.assertIn("versionFileUri", erg.metadaten_grund)
        self.assertFalse(erg.metadaten_playgo)
        self.assertEqual({1}, self._chunks_im_paket(erg.pfad))
        satz = fc.metadaten_satz(erg, lambda k, **w: k + "|" + w.get("grund", ""))
        # Seit 15.12.2026 in der Sprache der Oberflaeche statt Forges englischem Satz
        self.assertEqual("ps5pkg.sony_metadaten_nicht|ps5pkg.sony_grund_ohne_adresse|", satz)

    def test_ein_spiel_mit_weniger_daten_als_chunks_meldet_die_warnung(self) -> None:
        """Weniger als 6 x 64 KiB Daten: Forge gibt dem Paket nur so viele Chunks, wie es 64-KiB-Einheiten hat, und warnt.

        Gemessen 14.12.2026 (0.6.4): Die Warnung nennt "the package gets 1" (aus den Dateigroessen geschaetzt), im Paket stehen 2 -
        beides weniger als die 6, die das Spiel nutzt; nur darauf kommt es an.
        """
        erg = fc.bauen(_EXE, self._spiel_mit_chunk_ids("KleinesSpielMitChunks", 1000), str(self.aus / "chunks_klein.pkg"))
        self.assertIsNotNone(erg.playgo_zu_wenig, "Forge warnt")
        spiel, paket = erg.playgo_zu_wenig
        self.assertEqual(6, spiel)
        self.assertLess(paket, spiel)
        im_paket = self._chunks_im_paket(erg.pfad)
        self.assertTrue(im_paket and max(im_paket) < spiel, "im Paket: %s" % im_paket)

    def test_eine_fehlende_quelle_gibt_forges_meldung(self) -> None:
        with self.assertRaises(wz.Fehler) as ctx:
            fc.bauen(_EXE, str(self.ordner / "gibt_es_nicht.exfat"), str(self.aus / "x.pkg"))
        self.assertTrue(str(ctx.exception).strip())
        self.assertFalse(os.path.exists(self.aus / "x.pkg"))

    def test_lesen_einer_fehlenden_quelle_ist_ein_fehler(self) -> None:
        with self.assertRaises(wz.Fehler):
            fc.lesen(_EXE, str(self.ordner / "gibt_es_nicht.exfat"), str(self.ordner))

    def test_ein_spielordner_mit_junction_wird_abgelehnt_und_der_text_laesst_sich_uebersetzen(self) -> None:
        """Gemessen 19.11.2026: Forge lehnt jeden Reparsepunkt ab. Hier an der echten Befehlszeile - samt der Uebersetzung des Texts."""
        if sys.platform != "win32":
            self.skipTest("NTFS-Verbindungen gibt es nur unter Windows")
        import _winapi
        spiel = self.ordner / "SpielMitVerbindung"
        shutil.copytree(self.spiel, spiel)
        ziel = self.ordner / "verbindungsziel"
        ziel.mkdir()
        verbindung = spiel / "Verbindung"
        _winapi.CreateJunction(str(ziel), str(verbindung))
        self.addCleanup(os.rmdir, str(verbindung))                                  # die Verbindung zuerst loesen
        with self.assertRaises(wz.Fehler) as ctx:
            fc.bauen(_EXE, str(spiel), str(self.aus / "mit_verbindung.pkg"))
        text = str(ctx.exception)
        self.assertIn("symlink (not followed): Verbindung", text, "Forge nennt eine Junction wie einen Symlink")
        from ps5_validator.utils.i18n import STRINGS
        auf_deutsch = fc.fehler_verstaendlich(text, lambda s, **w: STRINGS[s]["de"].format(**w))
        self.assertIn("(wird nicht verfolgt): Verbindung", auf_deutsch)
        self.assertNotIn("holds entries", auf_deutsch)
        self.assertFalse(os.path.exists(self.aus / "mit_verbindung.pkg"))


if __name__ == "__main__":
    unittest.main()
