# -*- coding: utf-8 -*-
"""ampr-emu-ng im Bestand (02.11.2026): waehlbar und als "NG" erkennbar.

Der Nutzer: "Koennen wir diesen AMPR EMU ebenfalls in die Auswahl nehmen [...]? So das man erkennt, dass es
sich um die NG Version handelt" (quer3q/ampr-emu-ng v0.2.0, eigenstaendige Weiterentwicklung von drakmor/ampr_emu).

Bewacht wird hier:

* Die beiden Dateien liegen byte-gleich mit der Freigabe im Bestand (``0.2.0 ng``, ``0.2.0 ng-debug``).
* NG gilt als Ersatzbibliothek, nicht als Sony-Original - im Hauptmodul und in ``ps5_backport``. NG traegt das
  Kennzeichen ``[AMPR_EMU]`` nicht; ohne Anpassung waere es beim naechsten Einbau als ``.orig`` gesichert worden.
* NG steht in beiden Listen als "NG 0.3.0" / "NG 0.2.0", als eigene Reihe direkt unter der neuesten Fassung von
  drakmor (Nutzerwunsch 05.11.2026) - die Vorgabe bleibt 0.4.2.1.
* Der Aktualisierungsvergleich fuer drakmor wird durch NG nicht verschoben.
"""
from __future__ import annotations

import hashlib
import os
import sys
import unittest
from pathlib import Path
from unittest import mock

PROJEKT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJEKT))

import pruefumgebung                                        # noqa: E402
pruefumgebung.umlenken("ampr_ng")

import PS5ImageConverter_Pro_FINAL_revised as APP           # noqa: E402
from ps5_validator.utils import ampr_assetpakete as ap      # noqa: E402
from ps5_validator.utils import ampr_updates as au          # noqa: E402
from ps5_validator.utils import ps5_backport as bp          # noqa: E402
from ps5_validator.utils.i18n import STRINGS                # noqa: E402

G = APP.PS5ConverterGUI
BESTAND = PROJEKT / "PlayGo & AMPR_EMU"
NG_DATEIEN = {
    # Ordner im Bestand -> SHA-256 laut GitHub-Digest der Freigabe (Anhang libSceAmpr.sprx / -debug.sprx)
    "0.2.0 ng": "7acb2173d9691b5dfb94ea4007660920b7250111c5fd7a86c6eb91b763ad3d76",          # v0.2.0, 02.11.2026
    "0.2.0 ng-debug": "15fd9e82561f1dcd181126672164aabc8a8954db0d5d79d13641706bfdb31881",
    "0.3.0 ng": "5f39ca8ebe169aa15d8a8ba8ec2f9cd4195f509d55daaf4b4edbfa80b145035c",          # v0.3.0, 04.11.2026
    "0.3.0 ng-debug": "d6655263b85ecf27fc12736a9a290088be34f1d184164747160b1d14768dcb6a",
    "0.3.1 ng": "bdd93ce2fbcc2d0986b16d77604cc0770d994ccc124b9051ba9f53aeac39f56f",          # v0.3.1, 05.11.2026
    "0.3.1 ng-debug": "b767fdf25b341e0fb52c5c758f58d2d1ac71251312d5eda43d61ec6ae0d57ce9",
    "0.3.2 ng": "9a8f553a68d4e6e6be11bd9f8d5519b5faa68560761881966abff1dd65bf19f7",          # v0.3.2, 06.11.2026
    "0.3.2 ng-debug": "5e4f1fcbfb83c9beb06d892dcd807a7f077bd54aa57cefa1d712b6f067ddae5d",
    "0.3.3 ng": "1c1051f91bc7cba19b15362b2b832114b53a4c3d6193f50c90fdf1ae5d78d268",          # v0.3.3, 07.11.2026
    "0.3.3 ng-debug": "1ae61d604fd2da60728175a37f700a1283a8ceb0c36e6f28770ab663215ab364",
    "0.3.4 ng": "7d1bb260f954b755ed687733e52ccfa38c31440a9b88a6fbba5b3b75e08bfa26",          # v0.3.4, 09.11.2026
    "0.3.4 ng-debug": "717299ddd8122716ba11c89e03cc56d05207d0cae2ef898da8a9a65536640997",
    "0.3.5 ng": "998f2029b250d954725f864b57f2eee72aefbfb88054a3f1c3df550d4d6c8261",          # v0.3.5, 11.11.2026
    "0.3.5 ng-debug": "a76c0336d667b486ba1a30b43a23281563dc323a20589cb28bc2454a70af581b",
    # Vorabfassung "beta" (Nutzerwahl 14.11.2026): gebaut aus 54d6ac2 (seitenweiser ampr_emu.index neben dem Pack-Manifest, dazu
    # der Spielstand-Fix 340b6c5 aus PR #66); die Datei nennt sich innen "ampr-emu-ng 0.4.0". Die beta wird bei jedem Push neu
    # gebaut - die Digests gelten fuer die Anhaenge vom 14.11.2026 17:36 UTC. Die vorige (37d7f47, 15:46 UTC) liegt in
    # ..\Backups\abgelegt\ampr-emu-ng_beta_37d7f47.
    "0.4.0-beta ng": "64bbbfdc6359d53948c6e76643e89b422c1865038a17dad41d9625fe60071cb0",
    "0.4.0-beta ng-debug": "9764c01cd2348274e23ae22089e5d681a886bd8fd987a34f60e30e4771532dda",
    # v0.4.1 (15.11.2026 16:03 UTC, Marke auf 8b61a06): enthaelt den Spielstand-Fix der beta und den neuen Dateiindex ohne feste
    # 48-MiB-Grenze (kompilierte Ansicht, 80-MiB-Block); innen "ampr-emu-ng 0.4.1". Digest = SHA256SUMS des Autors.
    "0.4.1 ng": "9c7c41b3216bc4f877d67e3c2e5c9c8f9ffabdd5065f4f3fe0dd98fa7228386f",
    "0.4.1 ng-debug": "f82e26aa9306f142a4120eb1ab70c52403a840b8441f136ec88ce19f2c7f97a2",
    # v0.5.0 (20.11.2026 09:58 UTC, Marke auf d20210e): bis zu 20 % schnellere Lesezugriffe, 150,89 statt 184,44 MiB Modul (Cache ab 32 MiB,
    # waechst in den freien Indexspeicher), Index 30-40 % schneller geladen, Zeilen der Ansicht je 32 B, mehrere Spielfehler (FF XVI, GTA V,
    # Marvel's Avengers, Demon Slayer, Spielstaende auf FW 4.xx); innen "ampr-emu-ng 0.5.0". Digest = GitHub-Digest = SHA256SUMS des Autors;
    # dieselbe libSceAmpr.sprx steckte byte-gleich in Kraken Mount 0.3.1 (die 0.5.1 steckt in Kraken Mount 0.3.2).
    "0.5.0 ng": "7379e49953d8f14f26b45ff06a863ecea56aa90a60ba3d5a375f61c52618a174",
    "0.5.0 ng-debug": "3b8c5c6fc6c168d75298231fb8a0a5ff7c26d582ba9f80e1e45bdab0d9f3306c",
    # v0.5.1 (23.11.2026 19:36 UTC, Marke auf main, "Latest"): Spielstand-Fixes im pkg-Modus (Marvel's Wolverine, Hades), schnellere Lese-
    # stapel (Lese-Ueberlappung je Lane, Lesepool 6 -> 8 Threads), DIRT 5, MARVEL Cosmic Invasion, Scott Pilgrim EX; Dateiformate und Index-
    # speicher unveraendert; innen "ampr-emu-ng 0.5.1". Digest = GitHub-Digest = SHA256SUMS des Autors. Kraken Mount 0.3.2, 0.4.0 und 0.4.2 bringen sie byte-gleich mit.
    "0.5.1 ng": "7ca61afc444f0b44d2f005506dde16cb43e74dae4b1e045323b291b8db1c3d5d",
    "0.5.1 ng-debug": "b7b269f5f6ac0f60e414a7057087f077a73e6e7bbede89f6923d54301d277d30",
    # v0.5.2 (05.12.2026 11:10 UTC, Marke auf ae5e1d1, "Latest"): ohne Packs haelt NG hoechstens 12 Dateien offen und schliesst bei
    # "too many open files" ungenutzte, dann ein zweiter Versuch (Marvel's Wolverine, Issue #116); Dateiformate und Indexspeicher
    # unveraendert; innen "ampr-emu-ng 0.5.2". Digest = GitHub-Digest = SHA256SUMS des Autors.
    "0.5.2 ng": "149c46321d93d24cda4833c9892228bc1c3ae94cc623390a55360ce4d524d1d4",
    "0.5.2 ng-debug": "502391ff689e599622c3973a2f1f76f6112a520c01e9defd9ccd4263e0f58364",
    # v0.5.3 (10.12.2026 13:44 UTC, "Latest"): ein nur lesbar gemeldetes /app0 laesst die im Index stehenden losen Dateien
    # unveraenderbar, wie im Handel (Abstuerze bei jedem zweiten Start von Ordner-Spielen, Issue #130); Debug nennt die Datei eines
    # gescheiterten Lesezugriffs. Dateiformate und Indexspeicher unveraendert; innen "ampr-emu-ng 0.5.3". Digest = SHA256SUMS.
    "0.5.3 ng": "742f22b7c9993d7ab2462c45aeccb12a8b511ed29d169793cf6b0414e31cd428",
    "0.5.3 ng-debug": "23ef076ffd7654c91da27dcee7fee3ae24bd1757b27522daa51cfab0fcf8bafc",
    # v0.5.4 (17.12.2026 19:51 UTC, "Latest", Marke auf 3c06e1d): ein stat auf eine Datei im Index des Spiels meldet nie die
    # Aenderungszeit 0, sondern 1 s (Ghost of Tsushima Director's Cut blieb als FPKG schwarz, Issue #134). Dateiformate und
    # Indexspeicher unveraendert; innen "ampr-emu-ng 0.5.4". Digest = GitHub-Digest = SHA256SUMS des Autors.
    "0.5.4 ng": "61ad78cf0bcb8baa5f64d356139b501e696818dcf58dcd64828d0b1b2c753e15",
    "0.5.4 ng-debug": "ca8ff854ee06f8d856933ea81a35793bb6d0da397a3c3e730a16c6595a017b0a",
}


def _eintrag(version: str, variante: str, lib: str = "libSceAmpr.sprx") -> dict:
    return {"lib": lib, "version": version, "variant": variante, "size": 1000,
            "path": "/x/%s %s/%s" % (version, variante, lib), "sha256": "", "quelle": "beilage"}


class BestandTests(unittest.TestCase):
    def test_die_dateien_sind_die_der_freigabe(self) -> None:
        for ordner, soll in NG_DATEIEN.items():
            with self.subTest(ordner=ordner):
                datei = BESTAND / "AMPR_EMU" / ordner / "libSceAmpr.sprx"
                self.assertTrue(datei.is_file(), datei)
                self.assertEqual(soll, hashlib.sha256(datei.read_bytes()).hexdigest())

    def test_ng_ist_ersatz_und_kein_original(self) -> None:
        for ordner in NG_DATEIEN:
            datei = BESTAND / "AMPR_EMU" / ordner / "libSceAmpr.sprx"
            with self.subTest(ordner=ordner):
                daten = datei.read_bytes()
                self.assertNotIn(b"[AMPR_EMU]", daten, "Messgrundlage: NG traegt das alte Kennzeichen nicht")
                self.assertIn(("ampr-emu-ng " + ordner.split()[0].removesuffix(G._AMPR_BETA)).encode(), daten,
                              "die Fassung im Ordnernamen ist die, die die Datei innen nennt (ohne die beta-Marke)")
                self.assertTrue(G._ist_ersatzbibliothek(datei))
                self.assertTrue(bp._ist_emu_datei(str(datei)))

    def test_die_ersten_kennzeichen_bleiben_an_ihrem_platz(self) -> None:
        """test_backport greift per Index auf [0] (AMPR EMU) und [1] (PlayGo-Stub) zu."""
        self.assertEqual((b"[AMPR_EMU]", b"playgo_stub.dat"), bp.EMU_KENNZEICHEN[:2])
        self.assertEqual(bp.EMU_KENNZEICHEN, G._ERSATZ_KENNZEICHEN)

    def test_der_scanner_liest_ng_und_die_vorgabe_bleibt_0_4_2_1(self) -> None:
        gui = G.__new__(G)
        eintraege = [e for e in gui._ampr_scan_einen_speicher(str(BESTAND)) if e["lib"] == "libSceAmpr.sprx"]
        paare = [(e["version"], e["variant"]) for e in eintraege]
        for fassung in ("0.2.0", "0.3.0", "0.3.1", "0.3.2", "0.3.3", "0.3.4", "0.3.5", "0.4.0-beta", "0.4.1", "0.5.0", "0.5.1", "0.5.2", "0.5.3",
                        "0.5.4"):
            self.assertIn((fassung, "ng"), paare)
            self.assertIn((fassung, "ng-debug"), paare)
        # 0.4.2.2 (24.11.2026, nur als Pack-Bau, vom Nutzer gebracht) steht als neueste Nummer ganz oben, ist aber ein reiner
        # Pack-Bau: Die Vorgabe des normalen Wegs bleibt die neueste Fassung mit normalem Bau, drakmor 0.4.2.1.
        self.assertEqual(("0.4.2.2", "test-pack"), paare[0], "die neueste Nummer von drakmor steht oben")
        self.assertEqual(("0.4.2.1", "test-nopack"), paare[1], "die oberste normale Fassung (= Vorgabe) bleibt drakmor 0.4.2.1")
        # Nutzerwunsch 05.11.2026: die NG-Fassungen stehen unterhalb von 0.4.2.1 (mit seinen drei Bauarten),
        # neueste zuerst, und vor den aelteren Fassungen von drakmor.
        self.assertEqual({"0.4.2.1"}, {v for v, _ in paare[1:4]})
        self.assertEqual([("0.5.4", "ng"), ("0.5.4", "ng-debug"),
                          ("0.5.3", "ng"), ("0.5.3", "ng-debug"), ("0.5.2", "ng"), ("0.5.2", "ng-debug"),
                          ("0.5.1", "ng"), ("0.5.1", "ng-debug"), ("0.5.0", "ng"), ("0.5.0", "ng-debug"),
                          ("0.4.1", "ng"), ("0.4.1", "ng-debug"),
                          ("0.4.0-beta", "ng"), ("0.4.0-beta", "ng-debug"),
                          ("0.3.5", "ng"), ("0.3.5", "ng-debug"), ("0.3.4", "ng"), ("0.3.4", "ng-debug"),
                          ("0.3.3", "ng"), ("0.3.3", "ng-debug"),
                          ("0.3.2", "ng"), ("0.3.2", "ng-debug"),
                          ("0.3.1", "ng"), ("0.3.1", "ng-debug"), ("0.3.0", "ng"), ("0.3.0", "ng-debug"),
                          ("0.2.0", "ng"), ("0.2.0", "ng-debug")], paare[4:32])
        self.assertFalse(any(G._ampr_ist_ng(e) for e in eintraege[32:]), "danach nur noch Fassungen von drakmor")
        self.assertEqual("0.3.6.6", paare[32][0])


class BetaTests(unittest.TestCase):
    """Die Vorabfassung "beta" von ampr-emu-ng (Nutzerwahl 14.11.2026: Vorgabe fuer zstd, wegen des Spielstand-Fixes aus PR #66)."""

    def test_ordnername_mit_beta_marke(self) -> None:
        self.assertEqual(("0.4.0-beta", "ng"), G._ampr_parse_version_folder(Path("x/0.4.0-beta ng"), "libSceAmpr.sprx"))
        self.assertEqual(("0.4.0-beta", "ng-debug"),
                         G._ampr_parse_version_folder(Path("x/0.4.0-Beta ng-debug"), "libSceAmpr.sprx"))
        self.assertEqual(("0.3.5", "ng"), G._ampr_parse_version_folder(Path("x/0.3.5 ng"), "libSceAmpr.sprx"),
                         "Gegenprobe: ohne Marke wie bisher")
        self.assertEqual(("0.3.6.4", "debug"), G._ampr_parse_version_folder(Path("x/0.3.6.4 debug"), "libSceAmpr.sprx"))

    def test_die_beta_steht_ueber_ihrer_grundfassung_und_unter_jeder_hoeheren(self) -> None:
        schluessel = G._ampr_version_sort_key
        self.assertGreater(schluessel("0.4.0-beta"), schluessel("0.4.0"))
        self.assertGreater(schluessel("0.4.0-beta"), schluessel("0.3.5"))
        self.assertLess(schluessel("0.4.0-beta"), schluessel("0.4.1"))
        self.assertLess(schluessel("0.4.0-beta"), schluessel("0.4.0.1"))
        self.assertEqual(schluessel("0.3.5"), schluessel("0.3.5.0"), "Gegenprobe: Auffuellen wie bisher")

    def test_beschriftung(self) -> None:
        self.assertEqual("NG 0.4.0-beta", G._ampr_beschriftung(_eintrag("0.4.0-beta", "ng")))
        self.assertEqual("NG 0.4.0-beta debug", G._ampr_beschriftung(_eintrag("0.4.0-beta", "ng-debug")))

    def test_updates_bieten_0_4_0_nicht_an_wohl_aber_0_4_1(self) -> None:
        """v0.4.0 hat den BUSY-Retry noch (Issue #60) - neben der beta waere sie kein Fortschritt."""
        angebote = [au.Angebot(f, au.NG, "libSceAmpr.sprx", "https://x/%s" % f) for f in ("0.4.0", "0.4.1")]
        neu = au.neuere(angebote, [("0.4.0-beta", au.NG), ("0.3.5", au.NG)])
        self.assertEqual(["0.4.1"], [a.fassung for a in neu])

    def test_zstd_waehlt_die_neueste_normale_ng_fassung(self) -> None:
        """Seit 17.12.2026 ist das 0.5.4 (0.5.3 vom 10.12., 0.5.2 vom 05.12., 0.5.1 vom 23.11., 0.5.0 vom 20.11., 0.4.1 hatte den Spielstand-Fix der beta); die aelteren
        liegen darunter und bleiben waehlbar."""
        gui = G.__new__(G)
        eintraege = [e for e in gui._ampr_scan_einen_speicher(str(BESTAND))
                     if e["lib"] == "libSceAmpr.sprx" and e["variant"] == "ng"]
        self.assertEqual("0.5.4", eintraege[0]["version"], "die neueste normale NG-Fassung = die zstd-Vorgabe")
        self.assertEqual("0.5.3", eintraege[1]["version"], "die vorige Freigabe steht direkt darunter")
        self.assertEqual("0.5.2", eintraege[2]["version"], "die davor liegende steht weiter darunter")
        self.assertEqual("0.5.1", eintraege[3]["version"])
        self.assertEqual("0.5.0", eintraege[4]["version"])
        self.assertEqual("0.4.1", eintraege[5]["version"])
        self.assertEqual("0.4.0-beta", eintraege[6]["version"], "die beta steht darunter, nicht mehr oben")


class BeschriftungTests(unittest.TestCase):
    def test_klappliste_aufgabe_1(self) -> None:
        self.assertEqual("NG 0.2.0", G._ampr_beschriftung(_eintrag("0.2.0", "ng")))
        self.assertEqual("NG 0.2.0 debug", G._ampr_beschriftung(_eintrag("0.2.0", "ng-debug")))
        self.assertEqual("0.4.2.1", G._ampr_beschriftung(_eintrag("0.4.2.1", "test-nopack")))

    def test_ng_liest_packs_ist_aber_kein_reiner_packbau(self) -> None:
        for variante in ("ng", "ng-debug", "NG"):
            with self.subTest(variante=variante):
                self.assertTrue(ap.variante_kann_packen(variante))
                self.assertFalse(ap.variante_nur_packbau(variante))
        self.assertTrue(ap.variante_nur_packbau("test-pack"))
        self.assertTrue(ap.variante_nur_packbau("test-debug-pack"))
        self.assertFalse(ap.variante_nur_packbau("test-nopack"))

    def test_aufgabe_7_behaelt_ng_und_laesst_die_packbauten_weg(self) -> None:
        gui = G.__new__(G)
        vorrat = [_eintrag("0.4.2.1", "test-nopack"), _eintrag("0.4.2.1", "test-pack"),
                  _eintrag("0.4.2.1", "test-debug-pack"), _eintrag("0.2.0", "ng"), _eintrag("0.2.0", "ng-debug")]
        self.assertEqual([("0.4.2.1", "test-nopack"), ("0.2.0", "ng"), ("0.2.0", "ng-debug")],
                         [(e["version"], e["variant"]) for e in gui._ampr_gen_fassungen_ohne_pack(vorrat)])

    def test_ng_steht_in_beiden_listen(self) -> None:
        vorrat = G.__new__(G)._ampr_ordnen([
            _eintrag("0.4.2.1", "test-nopack"), _eintrag("0.4.2.1", "test-pack"),
            _eintrag("0.2.0", "ng"), _eintrag("0.2.0", "ng-debug"), _eintrag("0.3.6.6", "no debug"),
            _eintrag("0.3.0", "ng"), _eintrag("0.3.0", "ng-debug")])
        for methode, erwartet in ((APP.AMPR_METHODE_NORMAL, ["0.4.2.1", "NG 0.3.0", "NG 0.3.0 debug", "NG 0.2.0",
                                                             "NG 0.2.0 debug", "0.3.6.6 no debug"]),
                                  (APP.AMPR_METHODE_ASSETPACK, ["0.4.2.1 test-pack", "NG 0.3.0", "NG 0.3.0 debug",
                                                                "NG 0.2.0", "NG 0.2.0 debug"])):
            with self.subTest(methode=methode):
                app = G.__new__(G)
                app.ampr_version_combo = mock.Mock()
                app.ampr_version_var = mock.Mock()
                app._ampr_methode = lambda m=methode: m
                app._load_setting = lambda schluessel, vorgabe=None: vorgabe
                app._append_to_log = lambda text: None
                app._t = lambda schluessel, **w: schluessel
                app._ampr_versionsliste_fuellen(eintraege=list(vorrat))
                self.assertEqual(erwartet, list(app.ampr_version_combo.configure.call_args.kwargs["values"]))
                app.ampr_version_var.set.assert_called_with(erwartet[0])

    def test_fassungswahl_aufgabe_7(self) -> None:
        class _Text:
            _AMPR_VARIANTEN_TEXTE = G._AMPR_VARIANTEN_TEXTE
            _AMPR_QUELLEN_TEXTE = G._AMPR_QUELLEN_TEXTE
            _AMPR_NG_VARIANTEN = G._AMPR_NG_VARIANTEN
            _AMPR_NG_ZEILENVARIANTE = G._AMPR_NG_ZEILENVARIANTE
            _ampr_ist_ng = G._ampr_ist_ng
            _ampr_anzeige_fassung = G._ampr_anzeige_fassung
            _fmt_bytes = staticmethod(G._fmt_bytes)
            _ampr_fassung_zeile = G._ampr_fassung_zeile
            _ampr_fassung_hinweis = G._ampr_fassung_hinweis

            def _t(self, schluessel, **werte):
                return STRINGS[schluessel]["de"].format(**werte)

        t = _Text()
        zeile = t._ampr_fassung_zeile(_eintrag("0.2.0", "ng"))
        self.assertTrue(zeile.startswith("NG 0.2.0"), zeile)
        self.assertIn("release", zeile)
        self.assertNotIn("· ng ", zeile, "die Variante steht nicht doppelt da")
        self.assertIn("debug", t._ampr_fassung_zeile(_eintrag("0.2.0", "ng-debug")))
        self.assertIn("ampr-emu-ng", t._ampr_fassung_hinweis(_eintrag("0.2.0", "ng")))
        self.assertIn("9090", t._ampr_fassung_hinweis(_eintrag("0.2.0", "ng-debug")))

    def test_die_texte_gibt_es_in_allen_sprachen(self) -> None:
        for schluessel in ("amprgen.variante_ng", "amprgen.variante_ng_debug"):
            for sprache in ("de", "en", "es", "it", "fr"):
                with self.subTest(schluessel=schluessel, sprache=sprache):
                    self.assertTrue(STRINGS[schluessel][sprache].strip())

    def test_der_debug_text_nennt_port_und_absturzspur_in_jeder_sprache(self) -> None:
        """NG 0.3.0: Der Debug-Bau schreibt zusaetzlich /data/ampr_emu_trace.txt (Notizen der Freigabe v0.3.0)."""
        for sprache in ("de", "en", "es", "it", "fr"):
            with self.subTest(sprache=sprache):
                text = STRINGS["amprgen.variante_ng_debug"][sprache]
                self.assertIn("9090", text)
                self.assertIn("/data/ampr_emu_trace.txt", text)


class OrdnungTests(unittest.TestCase):
    """Die NG-Fassungen stehen unterhalb der neuesten Fassung von drakmor (Nutzerwunsch 05.11.2026).

    "Kannst du bitte die NG Versionen unterhalb von der 0.4.2.1 Version anzeigen lassen." Bis dahin stand die NG-Reihe
    hinter *allen* Fassungen von drakmor - in der Klappliste erst nach dem Blaettern.
    """

    def setUp(self) -> None:
        self.gui = G.__new__(G)

    @staticmethod
    def _namen(eintraege: list[dict]) -> list[str]:
        return ["%s %s" % (e["version"], e["variant"]) for e in eintraege]

    def _vorrat(self) -> list[dict]:
        return [_eintrag("0.3.4", "no debug"), _eintrag("0.4.2.1", "test-debug-pack"),
                _eintrag("0.2.0", "ng-debug"), _eintrag("0.3.6.6", "no debug"), _eintrag("0.4.2.1", "test-nopack"),
                _eintrag("0.3.0", "ng"), _eintrag("0.2.0", "ng"), _eintrag("0.4.2.1", "test-pack"),
                _eintrag("0.3.0", "ng-debug"), _eintrag("0.3.6.2", "debug")]

    def test_ng_steht_gleich_unter_dem_block_der_neuesten_fassung(self) -> None:
        self.assertEqual(
            ["0.4.2.1 test-nopack", "0.4.2.1 test-pack", "0.4.2.1 test-debug-pack",
             "0.3.0 ng", "0.3.0 ng-debug", "0.2.0 ng", "0.2.0 ng-debug",
             "0.3.6.6 no debug", "0.3.6.2 debug", "0.3.4 no debug"],
            self._namen(self.gui._ampr_ordnen(self._vorrat())))

    def test_ohne_gewuenschte_variante_richtet_sich_die_vorgabe_nach_den_packs(self) -> None:
        """Gesamtpruefung 27.11.2026: Seit a58923c steht ``0.4.2.2 test-pack`` an der Spitze. Die Vorbelegung im AMPR EMU Manager,
        ``ampr_apply`` ohne gewuenschte Variante und "Set tauschen" an der Konsole nahmen den ersten Eintrag - also den Pack-Bau, der zu
        einem Spiel ohne Packs nicht gehoert. Ohne Packs nehmen sie jetzt die erste Fassung, die keiner ist; mit Packs die, die sie
        liest (LZ4: packfaehig, zstd: NG)."""
        geordnet = self.gui._ampr_ordnen(self._vorrat() + [_eintrag("0.4.2.2", "test-pack")])
        self.assertEqual("0.4.2.2 test-pack", self._namen(geordnet)[0])
        self.assertEqual("0.4.2.1 test-nopack", self._namen([G._ampr_normale_zuerst(geordnet)])[0])
        nur_pack = [_eintrag("0.4.2.2", "test-pack"), _eintrag("0.4.2.1", "test-debug-pack")]
        self.assertIs(nur_pack[0], G._ampr_normale_zuerst(nur_pack), "nur Pack-Bauten: dann eben der erste")
        self.assertIsNone(G._ampr_normale_zuerst([]))
        # Korrektur-Pruefung 27.11.2026: Ein Spiel mit LZ4-Packs braucht umgekehrt eine Fassung, die Baender liest.
        self.assertEqual("0.4.2.2 test-pack", self._namen([G._ampr_normale_zuerst(geordnet, packs="lz4")])[0])
        playgo = [_eintrag("0.6", "log", lib="libScePlayGo.sprx"), _eintrag("0.6", "nolog", lib="libScePlayGo.sprx")]
        for packs in ("lz4", "zstd"):
            self.assertIs(playgo[0], G._ampr_normale_zuerst(playgo, packs=packs), "PlayGo hat keine Pack-Fassung")
        # Runde 3: Ein zstd-Pack liest nur NG - ohne Wunsch kommt die erste NG-Fassung, nicht eine, die danach in die Sperre laeuft.
        self.assertEqual("0.3.0 ng", self._namen([G._ampr_normale_zuerst(geordnet, packs="zstd")])[0])
        ohne_ng = [e for e in geordnet if not str(e["variant"]).startswith("ng")]
        self.assertEqual("0.4.2.1 test-nopack", self._namen([G._ampr_normale_zuerst(ohne_ng, packs="zstd")])[0],
                         "ohne NG im Bestand bleibt es bei der Vorgabe ohne Packs (die Sperre meldet es dann)")
        gui = G.__new__(G)
        faelle = ((["eboot.bin", "ampr_assets.index", "sce_sys"], "lz4"), (["eboot.bin", "AMPR_ZSTD.INDEX"], "zstd"),
                  (["ampr_assets.index", "ampr_zstd.index"], "zstd"), (["eboot.bin", "ampr_emu.index"], ""))
        for namen, soll in faelle:
            with mock.patch.object(G, "_ampr_ftp_list_entries", return_value=[(n, {}) for n in namen]):
                self.assertEqual(soll, gui._ampr_ftp_packart(object(), "/data/homebrew/Spiel"), namen)
                self.assertIs(soll == "zstd", gui._ampr_ftp_zstd_pack_da(object(), "/data/homebrew/Spiel"), namen)
        with mock.patch.object(G, "_ampr_ftp_list_entries", side_effect=OSError("weg")):
            self.assertEqual("", gui._ampr_ftp_packart(object(), "/data/homebrew/Spiel"), "nicht lesbar = keine Packs")
        quelle = (PROJEKT / "PS5ImageConverter_Pro_FINAL_revised.py").read_text(encoding="utf-8")
        self.assertGreaterEqual(quelle.count("self._ampr_normale_zuerst("), 3, "Vorbelegung, ampr_apply, Set tauschen")
        # Alle drei sagen, was das Spiel traegt (Runde 4: gezaehlt allein haette ein Aufruf ohne packs= nicht auffallen koennen).
        self.assertEqual(2, quelle.count("packs=forge_cli.gepackt_im_ordner(search_root)"), "Vorbelegung und ampr_apply")
        self.assertEqual(1, quelle.count("self._ampr_normale_zuerst(matches, packs=_packs())"), "Set tauschen")
        self.assertNotIn("chosen = matches[0]\n", quelle.replace("\r\n", "\n"), "kein Weg nimmt mehr blind den ersten Eintrag")

    def test_die_vorgabe_bleibt_die_gleiche_wie_nach_dem_sortierschluessel(self) -> None:
        """Alle Stellen, die den ersten Eintrag nehmen, sehen weiter dieselbe Fassung - NG wandert nur nach vorn."""
        vorrat = self._vorrat()
        alt = sorted(vorrat, key=self.gui._ampr_sortierschluessel)
        neu = self.gui._ampr_ordnen(vorrat)
        self.assertEqual(alt[0], neu[0])
        self.assertEqual([e for e in alt if not G._ampr_ist_ng(e)], [e for e in neu if not G._ampr_ist_ng(e)],
                         "die Reihenfolge der Fassungen von drakmor aendert sich nicht")
        self.assertEqual([e for e in alt if G._ampr_ist_ng(e)], [e for e in neu if G._ampr_ist_ng(e)],
                         "die Reihenfolge der NG-Fassungen ebenso nicht")

    def test_unabhaengig_von_der_eingangsreihenfolge_und_wiederholbar(self) -> None:
        import random
        vorrat = self._vorrat()
        soll = self._namen(self.gui._ampr_ordnen(vorrat))
        zufall = random.Random(5)
        for _ in range(20):
            gemischt = list(vorrat)
            zufall.shuffle(gemischt)
            self.assertEqual(soll, self._namen(self.gui._ampr_ordnen(gemischt)))
        self.assertEqual(soll, self._namen(self.gui._ampr_ordnen(self.gui._ampr_ordnen(vorrat))), "idempotent")

    def test_eine_neuere_fassung_von_drakmor_schiebt_ng_nach_unten_und_bleibt_oben(self) -> None:
        """Die Regel gilt der *neuesten* Fassung von drakmor, nicht dem festen Namen 0.4.2.1."""
        vorrat = self._vorrat() + [_eintrag("0.4.2.2", "test-nopack")]
        namen = self._namen(self.gui._ampr_ordnen(vorrat))
        self.assertEqual("0.4.2.2 test-nopack", namen[0], "die Vorgabe ist die neueste Fassung von drakmor")
        self.assertEqual(["0.3.0 ng", "0.3.0 ng-debug", "0.2.0 ng", "0.2.0 ng-debug"], namen[1:5])
        self.assertEqual("0.4.2.1 test-nopack", namen[5])

    def test_eine_neuere_pack_fassung_schiebt_ng_nicht_vor_die_normale_vorgabe(self) -> None:
        """0.4.2.2 kam am 24.11.2026 nur als Pack-Bau. In der Liste "Normal" fehlt er; NG darf dort nicht ganz oben stehen."""
        vorrat = self._vorrat() + [_eintrag("0.4.2.2", "test-pack")]
        namen = self._namen(self.gui._ampr_ordnen(vorrat))
        self.assertEqual(["0.4.2.2 test-pack", "0.4.2.1 test-nopack", "0.4.2.1 test-pack", "0.4.2.1 test-debug-pack",
                          "0.3.0 ng", "0.3.0 ng-debug", "0.2.0 ng", "0.2.0 ng-debug"], namen[:8])
        ohne_pack = [n for n in namen if "test-pack" not in n and "test-debug-pack" not in n]
        self.assertEqual("0.4.2.1 test-nopack", ohne_pack[0], "ohne die Pack-Bauten bleibt die normale Vorgabe oben")
        self.assertEqual("0.3.0 ng", ohne_pack[1], "NG gleich darunter")

    def test_ohne_ng_oder_ohne_drakmor_aendert_sich_nichts(self) -> None:
        nur_drakmor = [e for e in self._vorrat() if not G._ampr_ist_ng(e)]
        nur_ng = [e for e in self._vorrat() if G._ampr_ist_ng(e)]
        for vorrat in (nur_drakmor, nur_ng, []):
            with self.subTest(anzahl=len(vorrat)):
                self.assertEqual(sorted(vorrat, key=self.gui._ampr_sortierschluessel), self.gui._ampr_ordnen(vorrat))

    def test_bibliotheken_bleiben_getrennt_und_playgo_unberuehrt(self) -> None:
        playgo = [_eintrag("0.5", "nolog", "libScePlayGo.sprx"), _eintrag("0.5", "log", "libScePlayGo.sprx")]
        geordnet = self.gui._ampr_ordnen(playgo + self._vorrat())
        libs = [e["lib"] for e in geordnet]
        self.assertEqual(sorted(libs), libs, "die Bibliotheken stehen weiter am Stueck")
        self.assertEqual(self._namen(sorted(playgo, key=self.gui._ampr_sortierschluessel)),
                         self._namen([e for e in geordnet if e["lib"] == "libScePlayGo.sprx"]))
        ampr = [e for e in geordnet if e["lib"] == "libSceAmpr.sprx"]
        self.assertEqual("0.3.0 ng", self._namen(ampr)[3])

    def test_der_mitschnitt_nimmt_ng_debug_erst_nach_den_debug_bauten_von_drakmor(self) -> None:
        """NG steht jetzt vorn in der Ordnung; die Wahl der Aufnahme-Bibliothek darf davon nichts merken."""
        vorrat = [_eintrag("0.4.2.1", "test-nopack"), _eintrag("0.3.0", "ng"), _eintrag("0.3.0", "ng-debug"),
                  _eintrag("0.3.6.2", "debug")]
        self.gui._ampr_alle_fassungen = lambda *a, **k: self.gui._ampr_ordnen(vorrat)
        self.gui._t = lambda schluessel, **w: schluessel
        gewaehlt = self.gui._ampr_mitschnitt_debug_bibliothek_waehlen(lambda text: None)
        self.assertEqual(("0.3.6.2", "debug"), (gewaehlt["version"], gewaehlt["variant"]))
        # ohne Debug-Bau von drakmor bleibt NG-debug wie bisher die letzte Moeglichkeit
        self.gui._ampr_alle_fassungen = lambda *a, **k: self.gui._ampr_ordnen(vorrat[:3])
        gewaehlt = self.gui._ampr_mitschnitt_debug_bibliothek_waehlen(lambda text: None)
        self.assertEqual(("0.3.0", "ng-debug"), (gewaehlt["version"], gewaehlt["variant"]))

    def test_das_updates_fenster_rechnet_ng_nicht_mit(self) -> None:
        """Das Fenster "Updates" prueft drakmor/ampr_emu; die Nummern von ampr-emu-ng sind eine andere Reihe."""
        bestand = [_eintrag("0.4.2.1", "test-nopack"), _eintrag("9.9.9", "ng"), _eintrag("9.9.9", "ng-debug"),
                   _eintrag("0.5", "nolog", "libScePlayGo.sprx")]
        self.gui._ampr_alle_fassungen = lambda *a, **k: list(bestand)
        self.assertEqual([("0.4.2.1", "test-nopack")], self.gui._updates_ampr_vorhanden())

    def test_der_versionsvorrat_liefert_die_neue_ordnung(self) -> None:
        """Dieselbe Ordnung kommt aus dem Scanner des Bestands - dort liest sie die Klappliste, Aufgabe 7 und der Rest."""
        eintraege = [e for e in self.gui._ampr_scan_einen_speicher(str(BESTAND)) if e["lib"] == "libSceAmpr.sprx"]
        namen = self._namen(eintraege)
        self.assertEqual(["0.4.2.2 test-pack", "0.4.2.1 test-nopack"], namen[:2],
                         "ganz oben die neueste Nummer (ein Pack-Bau), darunter die normale Vorgabe")
        self.assertLess(namen.index("0.4.2.1 test-debug-pack"), namen.index("0.5.1 ng"), "NG steht unter dem Block 0.4.2.1")
        self.assertLess(namen.index("0.3.0 ng"), namen.index("0.3.6.6 no debug"))
        self.assertGreater(namen.index("0.3.0 ng"), namen.index("0.4.2.1 test-debug-pack"))


class PackformatTests(unittest.TestCase):
    """Warum NG in der Liste Asset-Pack stehen darf: Das Packwerkzeug schreibt, was NG liest.

    Die Zahlen stammen aus ``crates/ampr-lz4/src/lib.rs`` und ``manifest.rs`` von ampr-emu-ng 0.2.0 (gelesen am
    02.11.2026): Kopf 128 Byte mit Pruefsumme bei 116, Dateieintrag 48, Chunk 12, Pack 32, Datenkopf 64 mit
    Pruefsumme bei 56, Manifest Version 4, Daten Version 3. Aendert das Werkzeug sein Format, muss NG neu
    geprueft werden, bevor es in der Liste bleibt.

    Am 05.11.2026 gegen v0.3.0 gehalten (``gh api repos/quer3q/ampr-emu-ng/compare/v0.2.0...v0.3.0``): In
    ``crates/ampr-lz4`` aendert sich nur die Fassung in der ``Cargo.toml``, ``crates/ampr-format/src`` und
    ``ampr-lz4/src`` bleiben gleich; die Laufzeit (``ampr-sys``) bekam nur Stabilitaets- und Speicheraenderungen.
    """

    def test_das_werkzeug_schreibt_das_format_das_ng_liest(self) -> None:
        sys.path.insert(0, str(PROJEKT / ap.PACKWERKZEUG_ORDNER))
        try:
            import ampr_pack_format as fmt                  # noqa: PLC0415
        finally:
            sys.path.remove(str(PROJEKT / ap.PACKWERKZEUG_ORDNER))
        self.assertEqual((b"AMPRPAK4", 4, b"AMPRDAT3", 3),
                         (fmt.INDEX_MAGIC, fmt.INDEX_VERSION, fmt.DATA_MAGIC, fmt.DATA_VERSION))
        self.assertEqual((128, 48, 12, 32, 64),
                         (fmt.INDEX_HEADER.size, fmt.FILE_RECORD.size, fmt.CHUNK_RECORD.size,
                          fmt.PACK_RECORD.size, fmt.DATA_HEADER.size))
        self.assertEqual("ampr_assets.index", ap.MANIFEST_NAME)


class HinweisTests(unittest.TestCase):
    """Nach dem Einbau von NG kommt die Meldung "update_emulators=0" (Nutzerwunsch 03.11.2026)."""

    NG = BESTAND / "AMPR_EMU" / "0.2.0 ng" / "libSceAmpr.sprx"
    DRAKMOR = BESTAND / "AMPR_EMU" / "0.4.2.1 test-nopack" / "libSceAmpr.sprx"

    def setUp(self) -> None:
        import tempfile
        self.tmp = tempfile.TemporaryDirectory(prefix="ampr_ng_hinweis_")
        self.addCleanup(self.tmp.cleanup)
        self.log: list[str] = []
        gui = G.__new__(G)
        gui._t = lambda schluessel, **w: STRINGS[schluessel]["de"].format(**w)
        gui._append_to_log = self.log.append
        gui._fakelib_pfad = lambda root: Path(root) / "fakelib"
        gui._ampr_ablage_pruefen = lambda root: []
        gui.root = None
        self.gui = gui
        zeigen = mock.patch.object(APP.messagebox, "showinfo")
        self.showinfo = zeigen.start()
        self.addCleanup(zeigen.stop)

    def _einbauen(self, quelle: Path) -> bool:
        return self.gui._ampr_apply_library(self.tmp.name, str(quelle), "libSceAmpr.sprx")

    def test_ng_bringt_die_meldung(self) -> None:
        self.assertTrue(self._einbauen(self.NG))
        self.assertEqual(1, self.showinfo.call_count)
        titel, text = self.showinfo.call_args.args
        self.assertIn("NG", titel)
        self.assertIn("update_emulators=0", text)
        self.assertTrue(any("update_emulators=0" in z for z in self.log), "auch im Protokoll")

    def test_drakmor_bringt_keine_meldung(self) -> None:
        self.assertTrue(self._einbauen(self.DRAKMOR))
        self.showinfo.assert_not_called()
        self.assertFalse(any("update_emulators" in z for z in self.log))

    def test_playgo_aus_einem_ng_ordner_zaehlt_nicht(self) -> None:
        """Nur libSceAmpr.sprx ist NG - der Name der Zieldatei entscheidet mit."""
        stub = next(BESTAND.rglob("libScePlayGo.sprx"))
        self.assertTrue(self.gui._ampr_apply_library(self.tmp.name, str(stub), "libScePlayGo.sprx"))
        self.showinfo.assert_not_called()

    def test_in_einem_lauf_nur_einmal_im_naechsten_wieder(self) -> None:
        self.gui._lauf_variablen = {}
        self._einbauen(self.NG)
        self._einbauen(self.NG)                          # Sammelkonvertierung: zweites Spiel im selben Lauf
        self.assertEqual(1, self.showinfo.call_count)
        self.assertEqual(2, sum("update_emulators=0" in z for z in self.log), "das Protokoll nennt es je Spiel")
        self.gui._lauf_variablen = {}                    # der naechste Lauf legt einen neuen Stand an
        self._einbauen(self.NG)
        self.assertEqual(2, self.showinfo.call_count)

    def test_im_cli_betrieb_nur_das_protokoll(self) -> None:
        self.gui._cli_mode = True
        self._einbauen(self.NG)
        self.showinfo.assert_not_called()
        self.assertTrue(any("update_emulators=0" in z for z in self.log))

    def test_ftp_picker_bringt_die_meldung(self) -> None:
        eintrag = {"lib": "libSceAmpr.sprx", "version": "0.2.0", "variant": "ng", "path": str(self.NG)}
        self.gui._ampr_scan_version_store = lambda store: [eintrag]
        self.gui._ampr_ftp_upload_file = lambda *a: True
        self.gui._fakelib_ordnername = lambda: "fakelib"
        self.assertEqual((1, 0), self.gui._ampr_ftp_apply_set(object(), "/data/ps5/PPSA00000", "x",
                                                                libs=("libSceAmpr.sprx",)))
        self.assertEqual(1, self.showinfo.call_count)

    def test_die_automatik_von_aufgabe_7_meldet_es_auch(self) -> None:
        import ast
        import inspect
        quelle = ast.unparse(ast.parse(inspect.getsource(G._ampr_gen_automatik).strip()))
        self.assertIn("_ampr_ist_ng_datei", quelle)
        self.assertIn("_ampr_ng_hinweis(eltern=fenster)", quelle)

    def test_die_texte_nennen_den_schalter_in_jeder_sprache(self) -> None:
        for sprache in ("de", "en", "es", "it", "fr"):
            with self.subTest(sprache=sprache):
                self.assertIn("update_emulators=0", STRINGS["ampr.ng_update_emulators"][sprache])
                self.assertIn("ShadowMount+", STRINGS["ampr.ng_update_emulators"][sprache])
                self.assertTrue(STRINGS["ampr.ng_update_emulators_titel"][sprache].strip())

    def test_die_texte_passen_vor_und_nach_dem_einbau(self) -> None:
        """Der Hinweis steht jetzt vor der Arbeit (``hat jetzt`` / ``now has`` waere dort falsch)."""
        for sprache, falsch in (("de", "hat jetzt"), ("en", "now has"), ("es", "tiene ahora"),
                                ("it", "ora ha"), ("fr", "a maintenant")):
            with self.subTest(sprache=sprache):
                self.assertNotIn(falsch, STRINGS["ampr.ng_update_emulators"][sprache])


class HinweisVorDemLaufTests(unittest.TestCase):
    """Der NG-Hinweis kommt VOR der Arbeit, nicht mittendrin (gemeldet 09.11.2026).

    Gemeldet: Crimson Desert Enhanced mit zstd und NG 0.3.3 ueber Nacht gepackt, "danach herunterfahren" - am
    Morgen wartete der Rechner auf das OK der Meldung zu ``update_emulators=0``; sie kam beim Einbau der
    Bibliothek mitten im Lauf. Jetzt fragt der Lauf sie als Erstes, wie PlayGo, DLC EMU und Fake-Signatur.
    """

    NG = BESTAND / "AMPR_EMU" / "0.3.3 ng" / "libSceAmpr.sprx"
    DRAKMOR = BESTAND / "AMPR_EMU" / "0.4.2.1 test-nopack" / "libSceAmpr.sprx"

    def setUp(self) -> None:
        import tempfile
        self.tmp = tempfile.TemporaryDirectory(prefix="ampr_ng_vorab_")
        self.addCleanup(self.tmp.cleanup)
        self.log: list[str] = []
        self.stand = {"ampr_integrate_var": True, "ampr_version_var": "NG 0.3.3"}
        self.auswahl = {"NG 0.3.3": {"path": str(self.NG)}, "0.4.2.1": {"path": str(self.DRAKMOR)}}
        gui = G.__new__(G)
        gui._t = lambda schluessel, **w: STRINGS[schluessel]["de"].format(**w)
        gui._append_to_log = self.log.append
        gui._fakelib_pfad = lambda root: Path(root) / "fakelib"
        gui._ampr_ablage_pruefen = lambda root: []
        gui._tk_wert = lambda name, vorgabe=None: self.stand.get(name, vorgabe)
        gui._ampr_auswahl_beim_start = lambda: self.auswahl
        gui._lauf_variablen = {}
        gui.root = None
        self.gui = gui
        zeigen = mock.patch.object(APP.messagebox, "showinfo")
        self.showinfo = zeigen.start()
        self.addCleanup(zeigen.stop)

    def test_ng_gewaehlt_zeigt_den_hinweis_vor_dem_einbau(self) -> None:
        self.gui._ampr_ng_vor_dem_lauf_hinweisen()
        self.assertEqual(1, self.showinfo.call_count)
        self.assertIn("update_emulators=0", self.showinfo.call_args.args[1])
        self.assertFalse((Path(self.tmp.name) / "fakelib").exists(), "noch nichts eingebaut")

    def test_der_einbau_im_selben_lauf_zeigt_kein_zweites_fenster(self) -> None:
        self.gui._ampr_ng_vor_dem_lauf_hinweisen()
        self.assertTrue(self.gui._ampr_apply_library(self.tmp.name, str(self.NG), "libSceAmpr.sprx"))
        self.assertEqual(1, self.showinfo.call_count, "mitten im Lauf darf kein Fenster mehr warten")
        self.assertEqual(2, sum("update_emulators=0" in z for z in self.log), "das Protokoll nennt es beim Einbau noch")

    def test_der_naechste_lauf_bekommt_ihn_wieder(self) -> None:
        self.gui._ampr_ng_vor_dem_lauf_hinweisen()
        self.gui._lauf_variablen = {}
        self.gui._ampr_ng_vor_dem_lauf_hinweisen()
        self.assertEqual(2, self.showinfo.call_count)

    def test_drakmor_ohne_haken_und_im_cli_kein_fenster(self) -> None:
        self.stand["ampr_version_var"] = "0.4.2.1"
        self.gui._ampr_ng_vor_dem_lauf_hinweisen()
        self.stand["ampr_version_var"] = "NG 0.3.3"
        self.stand["ampr_integrate_var"] = False
        self.gui._ampr_ng_vor_dem_lauf_hinweisen()
        self.stand["ampr_integrate_var"] = True
        self.gui._cli_mode = True
        self.gui._ampr_ng_vor_dem_lauf_hinweisen()
        self.showinfo.assert_not_called()

    def test_unbekannte_fassung_bleibt_still(self) -> None:
        self.stand["ampr_version_var"] = "gibt es nicht"
        self.gui._ampr_ng_vor_dem_lauf_hinweisen()
        self.showinfo.assert_not_called()

    def test_im_lauf_steht_der_hinweis_vor_den_anderen_rueckfragen(self) -> None:
        """Quelltextprobe: im Aufgabenfaden als Erstes, vor PlayGo, DLC EMU und Fake-Signatur."""
        import inspect
        treffer = [quelle for _n, f in inspect.getmembers(G, inspect.isfunction)
                   if "self._playgo_vor_dem_lauf_klaeren(mode, src)" in (quelle := inspect.getsource(f))]
        self.assertEqual(1, len(treffer), "genau eine Stelle ruft die Rueckfragen vor dem Lauf")
        quelle = treffer[0]
        ng = quelle.index("self._ampr_ng_vor_dem_lauf_hinweisen()")
        self.assertLess(ng, quelle.index("self._playgo_vor_dem_lauf_klaeren(mode, src)"))
        self.assertLess(ng, quelle.index("self._run_flexible_conversion(mode, src, dst)"))


def _ng_antwort(*fassungen: str, vorab: str = "") -> bytes:
    """Eine Releases-Antwort von quer3q/ampr-emu-ng im Aufbau vom 03.11.2026 (gh api .../releases)."""
    import json
    freigaben = []
    for fassung in list(fassungen) + ([vorab] if vorab else []):
        freigaben.append({
            "tag_name": "v" + fassung, "draft": False, "prerelease": fassung == vorab,
            "assets": [{"name": name, "size": 4, "digest": "sha256:" + hashlib.sha256(name.encode()).hexdigest(),
                        "browser_download_url": "http://beispiel.invalid/%s/%s" % (fassung, name)}
                       for name in ("libSceAmpr-debug.sprx", "libSceAmpr.sprx", "SHA256SUMS")]})
    return json.dumps(freigaben).encode("utf-8")


def _drakmor_antwort(fassung: str) -> bytes:
    import json
    return json.dumps([{"tag_name": fassung, "assets": [{
        "name": "libSceAmpr.sprx-%s-test-nopack" % fassung, "size": 4,
        "browser_download_url": "http://beispiel.invalid/d/%s" % fassung}]}]).encode("utf-8")


class NgQuelleTests(unittest.TestCase):
    """Der Updates-Knopf holt auch ampr-emu-ng (Nutzerwunsch 03.11.2026)."""

    def test_leser_nimmt_marke_und_genaue_anhangsnamen(self) -> None:
        angebote = au.ng_angebote_lesen(_ng_antwort("0.2.0", "0.1.0", vorab="0.3.0").decode())
        self.assertEqual([("0.2.0", "ng"), ("0.2.0", "ng-debug"), ("0.1.0", "ng"), ("0.1.0", "ng-debug")],
                         [(a.fassung, a.variante) for a in angebote], "Vorabfassung und SHA256SUMS bleiben draussen")
        a = angebote[0]
        self.assertEqual("libSceAmpr.sprx", a.anhang)
        self.assertEqual(hashlib.sha256(b"libSceAmpr.sprx").hexdigest(), a.sha256)

    def test_die_leser_kreuzen_sich_nicht(self) -> None:
        self.assertEqual([], au.angebote_lesen(_ng_antwort("0.2.0").decode()),
                         "NG-Anhaenge tragen keine Nummer - der drakmor-Leser darf sie nicht nehmen")
        self.assertEqual([], au.ng_angebote_lesen(_drakmor_antwort("0.4.2.2").decode()))

    def test_ablage_heisst_wie_im_mitgelieferten_bestand(self) -> None:
        for angebot in au.ng_angebote_lesen(_ng_antwort("0.3.0", "0.2.0").decode()):
            with self.subTest(fassung=angebot.fassung, variante=angebot.variante):
                ordner = Path(au.zielordner("x", angebot.fassung, angebot.variante)).name
                self.assertTrue((BESTAND / "AMPR_EMU" / ordner).is_dir(), ordner)

    def test_ablegen_prueft_den_digest(self) -> None:
        import tempfile
        with tempfile.TemporaryDirectory(prefix="ampr_ng_digest_") as wurzel:
            gut = au.Angebot("0.9.0", "ng", "libSceAmpr.sprx", "x", 4, hashlib.sha256(b"abcd").hexdigest())
            self.assertTrue(os.path.isfile(au.ablegen(wurzel, gut, b"abcd")))
            falsch = au.Angebot("0.9.1", "ng", "libSceAmpr.sprx", "x", 4, gut.sha256)
            with self.assertRaises(ValueError):
                au.ablegen(wurzel, falsch, b"abce")          # gleich lang, anderer Inhalt
            self.assertFalse(os.path.exists(au.zielpfad(wurzel, "0.9.1", "ng")), "keine falsche Datei im Bestand")

    def _lauf(self, bestand: list[dict], antworten: dict[str, bytes]):
        gui = G.__new__(G)
        protokoll: list[str] = []
        gui._ampr_alle_fassungen = lambda *a, **k: list(bestand)
        gui._melde_im_hauptstrang = protokoll.append
        gui._t = lambda schluessel, **w: schluessel + (" " + w["neueste"] if "neueste" in w else "")

        def _lade(adresse: str) -> bytes:
            for projekt, antwort in antworten.items():
                if projekt in adresse:
                    if isinstance(antwort, Exception):
                        raise antwort
                    return antwort
            raise AssertionError("unerwartete Adresse " + adresse)

        gui._ampr_lade_adresse = _lade
        gui._ampr_updates_ordner = lambda: os.path.join(os.environ.get("TEMP", "/tmp"),
                                                        "ampr_ng_gibt_es_nicht_%d" % os.getpid())
        geholt: list = []
        with mock.patch.object(au, "holen", lambda _w, a, _l: (geholt.extend(a) or ([], []))):
            gui._ampr_updates_arbeiten()
        return [(a.fassung, a.variante) for a in geholt], protokoll

    DRAKMOR_DA = [_eintrag("0.4.2.1", "test-nopack")]
    NG_DA = [_eintrag("0.2.0", "ng"), _eintrag("0.2.0", "ng-debug")]

    def test_neues_ng_wird_geholt(self) -> None:
        geholt, _p = self._lauf(self.DRAKMOR_DA + self.NG_DA, {
            au.PROJEKT: _drakmor_antwort("0.4.2.1"), au.NG_PROJEKT: _ng_antwort("0.3.0", "0.2.0")})
        self.assertEqual([("0.3.0", "ng"), ("0.3.0", "ng-debug")], geholt)

    def test_vorhandenes_ng_gilt_als_aktuell(self) -> None:
        geholt, protokoll = self._lauf(self.DRAKMOR_DA + self.NG_DA, {
            au.PROJEKT: _drakmor_antwort("0.4.2.1"), au.NG_PROJEKT: _ng_antwort("0.2.0")})
        self.assertEqual([], geholt)
        self.assertIn("ampr.update_aktuell NG 0.2.0", protokoll)

    def test_drakmor_macht_ng_nicht_alt(self) -> None:
        """Gegenprobe: Ohne NG im Bestand ist NG 0.2.0 neu, obwohl 0.4.2.1 dasteht."""
        geholt, _p = self._lauf(self.DRAKMOR_DA, {
            au.PROJEKT: _drakmor_antwort("0.4.2.1"), au.NG_PROJEKT: _ng_antwort("0.2.0")})
        self.assertEqual([("0.2.0", "ng"), ("0.2.0", "ng-debug")], geholt)

    def test_ng_macht_drakmor_nicht_alt(self) -> None:
        """Gegenprobe andersherum: Ein hoeheres NG haelt drakmor 0.4.2.2 nicht zurueck."""
        geholt, _p = self._lauf(self.DRAKMOR_DA + [_eintrag("0.9.0", "ng")], {
            au.PROJEKT: _drakmor_antwort("0.4.2.2"), au.NG_PROJEKT: _ng_antwort("0.9.0")})
        self.assertIn(("0.4.2.2", "test-nopack"), geholt)
        self.assertNotIn(("0.9.0", "ng"), geholt)

    def test_eine_ausgefallene_quelle_haelt_die_andere_nicht_auf(self) -> None:
        geholt, protokoll = self._lauf(self.DRAKMOR_DA, {
            au.PROJEKT: OSError("kein Netz"), au.NG_PROJEKT: _ng_antwort("0.2.0")})
        self.assertIn("ampr.update_fehler", protokoll)
        self.assertEqual([("0.2.0", "ng"), ("0.2.0", "ng-debug")], geholt)


class AktualisierungTests(unittest.TestCase):
    def test_ng_ist_keine_klasse_von_drakmor(self) -> None:
        self.assertEqual("ng", G._ampr_variantenklasse("ng"))
        self.assertEqual("ng-debug", G._ampr_variantenklasse("ng-debug"))

    def test_ng_im_bestand_verschiebt_den_vergleich_nicht(self) -> None:
        angebot = au.Angebot(fassung="0.4.2.2", variante="test-nopack", anhang="libSceAmpr.sprx-0.4.2.2-test-nopack",
                             adresse="http://beispiel.invalid/x", groesse=1)
        ohne = au.neuere([angebot], [("0.4.2.1", "test-nopack")])
        mit = au.neuere([angebot], [("0.4.2.1", "test-nopack"), ("0.2.0", "ng"), ("0.2.0", "ng-debug")])
        self.assertEqual(ohne, mit)
        self.assertEqual([angebot], mit)


if __name__ == "__main__":
    unittest.main()
