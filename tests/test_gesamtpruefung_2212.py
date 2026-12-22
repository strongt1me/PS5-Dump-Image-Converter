# -*- coding: utf-8 -*-
"""Behobene Befunde der Gesamtpruefung vom 22.12.2026.

Hier stehen die Pruefungen, die in keiner der bestehenden Testdateien zu Hause sind. Zu jedem Befund gehoert eine
Gegenprobe: ohne die Korrektur schlaegt der Test an.

zstd-Asset-Packs (``ampr_zstdpack``)
* Z1  PRUEFEN ohne Quelle zaehlt roh gespeicherte Chunks als ungeprueft (sie tragen keine Pruefsumme)
* Z2  Zwischenname beim Entpacken bleibt auch bei 255 Zeichen langen Dateinamen gueltig
* Z3  Packdateien in anderer Schreibung sind Packdateien (kein Neu-Packen mit Verlust)
* Z4  Kopie in neuen Ordner: kein halber Ordner nach Fehler, Originale nicht doppelt, leere Verzeichnisse
* Z5  Platzbedarf zaehlt danebenliegende Originale nur einmal
* Z6  Uebernahme: Abbruch laesst keine Baender ohne Index zurueck
* Z7  Originale entfernen: Abbruch nur vor dem Loeschen, leere Ordner auch im zweiten Lauf
* Z8  Regeldatei mit BOM, Musterdatei auf anderem Laufwerk
* Z9  Zwei Dateien, die auf diesem Rechner denselben Namen truegen, werden nicht still uebereinander entpackt

FTP zur Konsole (``konsole_ftp``)
* F1  Die Wartezeit einer Uebertragung gilt auch fuer die Steuerverbindung (150/226 duerfen laenger als 10 s brauchen)
* F2  Ordner holen: eine kuerzer angekommene Datei ist ein Fehler, keine geholte Datei
* F3  Ordner holen: ``Data.bin`` neben ``data.bin`` ueberschreibt sich nicht still
* F4  Ordner holen: ein Geraetename (``NUL``) endet mit einer Meldung statt mit einem rohen ValueError

LZ4-Asset-Packs, Profil des Anwenders (``ampr_assetpakete.startdateien_lose_halten``)
* P1  Die Regel fuer eine zweite Startdatei kommt auch an eine schreibgeschuetzte Profilkopie
* P2  Ein Profil in der Schreibweise ``rule = [...]`` wird nicht ungueltig gemacht - die Rueckgabe sagt es
* P3  Namen mit Zeichen ausserhalb der Grundebene (Emoji) ergeben gueltiges TOML
"""
from __future__ import annotations

import os
import random
import shutil
import socket
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

PROJEKT = Path(__file__).resolve().parent.parent
if str(PROJEKT) not in sys.path:
    sys.path.insert(0, str(PROJEKT))

from ps5_validator.utils import abbild_strom as ast           # noqa: E402
from ps5_validator.utils import ampr_assetpakete as ap        # noqa: E402
from ps5_validator.utils import ampr_zstdpack as z            # noqa: E402
from ps5_validator.utils import i18n                          # noqa: E402
from ps5_validator.utils import konsole_ftp as kf             # noqa: E402

SPRACHEN = ("de", "en", "es", "it", "fr")


def _schreiben(wurzel: str, inhalt: "dict[str, bytes]") -> None:
    for rel, daten in inhalt.items():
        voll = os.path.join(wurzel, *rel.split("/"))
        os.makedirs(os.path.dirname(voll), exist_ok=True)
        with open(voll, "wb") as fh:
            fh.write(daten)


def _baum(wurzel: str) -> "dict[str, bytes]":
    aus: dict[str, bytes] = {}
    for ordner, _unter, dateien in os.walk(wurzel):
        for name in dateien:
            voll = os.path.join(ordner, name)
            with open(voll, "rb") as fh:
                aus[os.path.relpath(voll, wurzel).replace(os.sep, "/")] = fh.read()
    return aus


ZUFALL = random.Random(2212).randbytes(300_000)             # unverdichtbar: zwei rohe Chunks


class _ZstdOrdner(unittest.TestCase):
    INHALT = {
        "eboot.bin": b"\x7fELF" + bytes(500),
        "sce_sys/param.json": b'{"titleId":"PPSA99999"}',
        "Media/text.txt": b"Hallo Welt\n" * 60_000,          # verdichtbar
        "Media/zufall.bin": ZUFALL,
        "data/tief/klein.cfg": b"a=1\n" * 50,
    }

    def setUp(self) -> None:
        self._tmp = tempfile.mkdtemp(prefix="gp2212_")
        self.addCleanup(shutil.rmtree, self._tmp, True)
        self.spiel = os.path.join(self._tmp, "spiel")
        self.packs = os.path.join(self._tmp, "packs")
        _schreiben(self.spiel, self.INHALT)

    def packen(self, weglassen: bool = False) -> "z.Index":
        """Packen, pruefen, uebernehmen - wie das Programm; mit ``weglassen`` fallen die Originale weg."""
        auswahl = z.dateien_auswaehlen(self.spiel)
        z.packen(self.spiel, self.packs, auswahl)
        index = z.pruefen(self.packs, self.spiel)
        z.uebernehmen(self.packs, self.spiel, index)
        if weglassen:
            z.originale_entfernen(self.spiel, index)
        return index


# ----------------------------------------------------------------------------------------------------------- Z1
class RohchunksTests(_ZstdOrdner):
    def test_ohne_quelle_zaehlen_rohe_chunks_als_ungeprueft(self) -> None:
        index = self.packen(weglassen=True)
        bericht: dict = {}
        z.pruefen(self.spiel, "", bericht=bericht)
        roh = [chunk for chunk in index.chunks if chunk[3] == z.CODEC_ROH]
        self.assertGreaterEqual(len(roh), 2, "die zwei Chunks der Zufallsdatei sind roh gespeichert")
        self.assertEqual(len(roh), bericht["roh_ungeprueft"])
        self.assertEqual(sum(chunk[2] for chunk in roh), bericht["roh_ungeprueft_bytes"], "roh: gespeichert = entpackt")
        self.assertGreaterEqual(bericht["roh_ungeprueft_bytes"], len(ZUFALL))
        self.assertEqual("keiner", bericht["vergleich"])

    def test_mit_quelle_bleibt_nichts_ungeprueft(self) -> None:
        self.packen()
        bericht: dict = {}
        z.pruefen(self.spiel, self.spiel, bericht=bericht)
        self.assertEqual(0, bericht["roh_ungeprueft"])
        self.assertEqual(0, bericht["roh_ungeprueft_bytes"])

    def test_die_meldung_verspricht_keine_pruefsummen_fuer_alles(self) -> None:
        for sprache in SPRACHEN:
            ok = i18n.translate(sprache, "assetpack_tool.zstd_check_ok", files=1, chunks=2, size="3 MB")
            roh = i18n.translate(sprache, "assetpack_tool.zstd_check_roh", roh=1, chunks=2, size="3 MB")
            self.assertNotEqual("assetpack_tool.zstd_check_roh", roh, sprache)
            self.assertIn("3 MB", roh, sprache)
            self.assertNotIn("checksums match", ok)
            self.assertNotIn("Prüfsummen stimmen.", ok)


# ----------------------------------------------------------------------------------------------------------- Z2
class ZwischennameTests(unittest.TestCase):
    def test_kurzer_name_behaelt_die_gewohnte_endung(self) -> None:
        voll = os.path.join("ordner", "datei.bin")
        self.assertEqual(voll + ".zstd-teil", z._teilname(voll))

    def test_langer_name_bekommt_einen_kurzen_zwischennamen_im_selben_ordner(self) -> None:
        for laenge in (246, 250, 255):
            voll = os.path.join("ordner", "a" * laenge)
            teil = z._teilname(voll)
            self.assertEqual("ordner", os.path.dirname(teil), laenge)
            self.assertLessEqual(len(os.path.basename(teil)), 255, laenge)
            self.assertTrue(teil.endswith(z.TEIL_ENDUNG), laenge)
        # 245 Zeichen + 10 Zeichen Anhang = 255: geht noch mit dem gewohnten Namen
        self.assertEqual(os.path.join("o", "a" * 245) + ".zstd-teil", z._teilname(os.path.join("o", "a" * 245)))

    def test_umlaute_zaehlen_nach_bytes(self) -> None:
        # Linux begrenzt auf 255 Bytes: 130 "ä" sind 260 Bytes
        teil = z._teilname(os.path.join("o", "ä" * 125))
        self.assertLessEqual(len(os.path.basename(teil).encode("utf-8")), 255)


class RohchunksImFensterTests(unittest.TestCase):
    """Z1 im Hauptprogramm: Das Fenster "Asset-Packs" nennt, was sich nicht pruefen liess."""

    def test_die_pruefung_im_fenster_wertet_den_bericht_aus(self) -> None:
        quelle = (PROJEKT / "PS5ImageConverter_Pro_FINAL_revised.py").read_text(encoding="utf-8")
        stelle = quelle.index("def _zstd_pruefen(ordner: str) -> None:")
        rumpf = quelle[stelle:quelle.index("def _pruefen() -> None:", stelle)]
        self.assertIn("bericht=bericht", rumpf)
        self.assertRegex(rumpf, r'roh = int\(bericht\.get\("roh_ungeprueft"\) or 0\)\s+if roh:\s+_melden\(self\._t\("assetpack_tool\.zstd_check_roh"')
        self.assertIn('"assetpack_tool.log_check_hinweise", count=1) if roh else', rumpf,
                      "mit ungeprueften Rohchunks endet die Pruefung nicht mit dem Satz fuer \"alles gut\"")


# ----------------------------------------------------------------------------------------------------------- Z3
class PacknameSchreibungTests(_ZstdOrdner):
    def test_ist_packname_ohne_beachtung_der_schreibung(self) -> None:
        for name in ("ampr_zstd.index", "AMPR_ZSTD.INDEX", "Ampr_Zstd-000.Pak", "AMPR_ZSTD-0123.PAK"):
            self.assertTrue(z.ist_packname(name), name)
            self.assertTrue(z.bleibt_lose(name), name)
        for name in ("ampr_zstd-00.pak", "sub/ampr_zstd.index", "ampr_zstd-abc.pak", "ampr_zstd-\u0660\u0660\u0660.pak",
                     "ampr_zstd.index.bak", "x.pak"):
            self.assertFalse(z.ist_packname(name), name)

    def _gross_umbenennen(self) -> "list[str]":
        namen = [n for n in os.listdir(self.spiel) if z.ist_packname(n)]
        for name in namen:
            os.rename(os.path.join(self.spiel, name), os.path.join(self.spiel, name + ".x"))
            os.rename(os.path.join(self.spiel, name + ".x"), os.path.join(self.spiel, name.upper()))
        return [n.upper() for n in namen]

    def test_gepackter_ordner_in_grosser_schreibung_wird_nicht_neu_gepackt(self) -> None:
        self.packen(weglassen=True)
        gross = self._gross_umbenennen()
        auswahl = z.dateien_auswaehlen(self.spiel)
        gepackt = {rel for rel, _g in auswahl.gepackt}
        self.assertFalse(gepackt & set(gross), "Packdateien gehen nie in ein neues Pack")

        def _index() -> bytes:
            with open(os.path.join(self.spiel, gross[-1] if gross[-1].endswith(".INDEX") else "AMPR_ZSTD.INDEX"), "rb") as fh:
                return fh.read()

        self.assertEqual("ampr_zstd.schon_gepackt", z.pack_bestand_pruefen(auswahl, _index))

    def test_uebernahme_loescht_das_neue_band_nicht_als_altes(self) -> None:
        # Ein frueherer Satz in grosser Schreibung, die Originale liegen noch daneben: neu packen ist erlaubt.
        self.packen()
        self._gross_umbenennen()
        shutil.rmtree(self.packs)
        auswahl = z.dateien_auswaehlen(self.spiel)
        z.packen(self.spiel, self.packs, auswahl)
        index = z.pruefen(self.packs, self.spiel)
        z.uebernehmen(self.packs, self.spiel, index)
        z.originale_entfernen(self.spiel, index)
        self.assertTrue(z.ist_gepackt(self.spiel))
        z.pruefen(self.spiel, "")                                  # Index und alle Baender sind da
        ziel = os.path.join(self._tmp, "entpackt")
        z.entpacken_in_neuen_ordner(self.spiel, ziel)
        self.assertEqual(self.INHALT, _baum(ziel))


# ------------------------------------------------------------------------------------------------------ Z4, Z5
class KopieInNeuenOrdnerTests(_ZstdOrdner):
    def test_originale_neben_dem_pack_werden_nicht_erst_kopiert(self) -> None:
        self.packen()                                              # Originale bleiben liegen
        ziel = os.path.join(self._tmp, "kopie")
        kopiert: list[str] = []
        echt = shutil.copy2

        def merken(quelle, ziel_datei, *a, **kw):
            kopiert.append(os.path.relpath(quelle, self.spiel).replace(os.sep, "/"))
            return echt(quelle, ziel_datei, *a, **kw)

        with mock.patch.object(shutil, "copy2", side_effect=merken):
            ergebnis = z.entpacken_in_neuen_ordner(self.spiel, ziel)
        self.assertEqual(["eboot.bin", "sce_sys/param.json"], sorted(kopiert))
        self.assertEqual(2, ergebnis["kopiert"])
        self.assertEqual(self.INHALT, _baum(ziel))

    def test_platzbedarf_zaehlt_die_originale_nur_einmal(self) -> None:
        index = self.packen()
        lose = len(self.INHALT["eboot.bin"]) + len(self.INHALT["sce_sys/param.json"])
        self.assertEqual(index.logische_bytes + lose, z.platzbedarf(self.spiel, in_ordner=False))
        self.assertEqual(index.logische_bytes, z.platzbedarf(self.spiel, in_ordner=True))
        self.assertEqual(lose, z.lose_bytes(self.spiel, (d.pfad for d in index.dateien)))

    def test_leere_verzeichnisse_kommen_mit(self) -> None:
        os.makedirs(os.path.join(self.spiel, "leer", "tiefer"))
        self.packen(weglassen=True)
        ziel = os.path.join(self._tmp, "kopie")
        z.entpacken_in_neuen_ordner(self.spiel, ziel)
        self.assertTrue(os.path.isdir(os.path.join(ziel, "leer", "tiefer")))

    def test_nach_abbruch_bleibt_kein_halber_ordner(self) -> None:
        self.packen(weglassen=True)
        rufe = {"n": 0}

        def abbruch() -> bool:
            rufe["n"] += 1
            return rufe["n"] > 3                                   # nach den losen Dateien, mitten im Entpacken

        neu = os.path.join(self._tmp, "neu")
        with self.assertRaises(z.ZstdPackFehler):
            z.entpacken_in_neuen_ordner(self.spiel, neu, abbruch=abbruch)
        self.assertFalse(os.path.exists(neu), "ein von diesem Aufruf angelegter Ordner geht ganz")

        leer = os.path.join(self._tmp, "leer")
        os.makedirs(leer)
        rufe["n"] = 0
        with self.assertRaises(z.ZstdPackFehler):
            z.entpacken_in_neuen_ordner(self.spiel, leer, abbruch=abbruch)
        self.assertEqual([], os.listdir(leer), "ein vorher leerer Ordner ist wieder leer")
        self.assertTrue(z.ist_gepackt(self.spiel), "die Quelle bleibt unberuehrt")

    def test_nach_fehler_beim_entpacken_bleibt_kein_halber_ordner(self) -> None:
        self.packen(weglassen=True)
        band = os.path.join(self.spiel, z.bandname(0))
        with open(band, "r+b") as fh:                              # verdichteten Chunk beschaedigen
            fh.seek(z.VOLUME_HEADER_SIZE + 20)
            fh.write(b"\xff" * 16)
        neu = os.path.join(self._tmp, "neu")
        with self.assertRaises(z.ZstdPackFehler):
            z.entpacken_in_neuen_ordner(self.spiel, neu)
        self.assertFalse(os.path.exists(neu))


# ----------------------------------------------------------------------------------------------------------- Z6
class UebernahmeAbbruchTests(_ZstdOrdner):
    def test_abbruch_vor_dem_index_nimmt_die_baender_wieder_weg(self) -> None:
        auswahl = z.dateien_auswaehlen(self.spiel)
        z.packen(self.spiel, self.packs, auswahl)
        index = z.pruefen(self.packs, self.spiel)
        rufe = {"n": 0}

        def abbruch() -> bool:
            rufe["n"] += 1
            return rufe["n"] > 1                                   # das erste Band geht noch hinueber

        with self.assertRaises(z.ZstdPackFehler) as fehler:
            z.uebernehmen(self.packs, self.spiel, index, abbruch=abbruch)
        self.assertIn("abgebrochen", str(fehler.exception))
        self.assertEqual([], [n for n in os.listdir(self.spiel) if z.ist_packname(n)],
                         "kein Band ohne Index im Spielordner")
        self.assertEqual(self.INHALT, _baum(self.spiel), "die Originale sind unveraendert da")

    def test_ohne_abbruch_liegt_der_ganze_satz_da(self) -> None:
        self.packen()
        self.assertTrue(z.ist_gepackt(self.spiel))
        self.assertIn(z.bandname(0), os.listdir(self.spiel))


# ----------------------------------------------------------------------------------------------------------- Z7
class OriginaleEntfernenTests(_ZstdOrdner):
    def test_abbruch_gilt_nur_vor_der_ersten_datei(self) -> None:
        index = self.packen()
        with self.assertRaises(z.ZstdPackFehler):
            z.originale_entfernen(self.spiel, index, abbruch=lambda: True)
        self.assertEqual(self.INHALT, {k: v for k, v in _baum(self.spiel).items() if not z.ist_packname(k)},
                         "vor der ersten Datei abgebrochen: nichts geloescht")

        rufe = {"n": 0}

        def spaeter() -> bool:
            rufe["n"] += 1
            return rufe["n"] > 1

        ergebnis = z.originale_entfernen(self.spiel, index, abbruch=spaeter)
        self.assertEqual(len(index.dateien), ergebnis["files"], "einmal begonnen, laeuft das Loeschen zu Ende")
        for datei in index.dateien:
            self.assertFalse(os.path.exists(os.path.join(self.spiel, *datei.pfad.split("/"))), datei.pfad)

    def test_leere_ordner_gehen_auch_wenn_die_dateien_schon_fehlen(self) -> None:
        index = self.packen()
        for datei in index.dateien:                                # Dateien von Hand geloescht, Ordner stehen noch
            os.remove(os.path.join(self.spiel, *datei.pfad.split("/")))
        self.assertTrue(os.path.isdir(os.path.join(self.spiel, "Media")))
        ergebnis = z.originale_entfernen(self.spiel, index)
        self.assertEqual(0, ergebnis["files"])
        self.assertFalse(os.path.exists(os.path.join(self.spiel, "Media")))
        self.assertFalse(os.path.exists(os.path.join(self.spiel, "data")))
        self.assertTrue(os.path.isdir(os.path.join(self.spiel, "sce_sys")), "Ordner mit losen Dateien bleiben")

    def test_systemdatei_im_index_loescht_gar_nichts(self) -> None:
        index = self.packen()
        # ganz hinten: frueher waren die vorderen Dateien dann schon geloescht
        index.dateien.append(z.Datei(pfad="eboot.bin", hash=0, groesse=1, erster_chunk=0, chunk_zahl=1))
        with self.assertRaises(z.ZstdPackFehler):
            z.originale_entfernen(self.spiel, index)
        self.assertEqual(self.INHALT, {k: v for k, v in _baum(self.spiel).items() if not z.ist_packname(k)})


# ----------------------------------------------------------------------------------------------------------- Z8
class AlteBaenderTests(_ZstdOrdner):
    """Z3, Nachbesserung: Welche Packdatei im Spielordner "alt" ist, entscheidet die Regel dieses Rechners fuer gleiche Namen."""

    def _uebernehmen(self, schluessel, zusatz: "list[str]") -> "list[str]":
        auswahl = z.dateien_auswaehlen(self.spiel)
        z.packen(self.spiel, self.packs, auswahl)
        index = z.pruefen(self.packs, self.spiel)
        echt_listdir, echt_entfernen = os.listdir, z.file_io.datei_entfernen
        entfernt: "list[str]" = []

        def listdir(pfad):
            namen = echt_listdir(pfad)
            return namen + zusatz if os.path.abspath(pfad) == os.path.abspath(self.spiel) else namen

        def entfernen(pfad):
            if os.path.basename(pfad) in zusatz:
                entfernt.append(os.path.basename(pfad))                # nur merken: unter Windows waere es das neue Band
                return
            echt_entfernen(pfad)

        with mock.patch.object(z.pfadvergleich, "zielschluessel", schluessel), mock.patch.object(z.os, "listdir", listdir), \
                mock.patch.object(z.file_io, "datei_entfernen", entfernen):
            z.uebernehmen(self.packs, self.spiel, index)
        return entfernt

    def test_wo_das_dateisystem_unterscheidet_faellt_ein_band_in_anderer_schreibung(self) -> None:
        # wie unter Linux: AMPR_ZSTD-000.PAK ist dort eine EIGENE Datei eines frueheren Satzes
        self.assertEqual(["AMPR_ZSTD-000.PAK"], self._uebernehmen(lambda rel: rel, ["AMPR_ZSTD-000.PAK"]))

    def test_wo_es_dieselbe_datei_ist_bleibt_das_neue_band(self) -> None:
        # wie unter Windows: nennt das Dateisystem das eben abgelegte Band in anderer Schreibung, ist es trotzdem das neue
        self.assertEqual([], self._uebernehmen(lambda rel: rel.lower(), ["AMPR_ZSTD-000.PAK", "AMPR_ZSTD.INDEX"]))

    def test_ein_band_ueber_den_neuen_satz_hinaus_faellt_ueberall(self) -> None:
        for schluessel in (lambda rel: rel, lambda rel: rel.lower()):
            with self.subTest(wie="linux" if schluessel("A") == "A" else "windows"):
                shutil.rmtree(self.packs, ignore_errors=True)
                self.assertEqual(["AMPR_ZSTD-777.PAK"], self._uebernehmen(schluessel, ["AMPR_ZSTD-777.PAK"]))


class RegeldateiTests(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.mkdtemp(prefix="gp2212_regeln_")
        self.addCleanup(shutil.rmtree, self._tmp, True)

    def test_regeldatei_mit_bom_wird_gelesen(self) -> None:
        pfad = os.path.join(self._tmp, "regeln.toml")
        with open(pfad, "wb") as fh:
            fh.write(b"\xef\xbb\xbf" + b'[pack]\ndefault_action = "loose"\n[[rule]]\ninclude = ["Media/**"]\n')
        regeln = z.regeln_laden(pfad)
        self.assertEqual("compress", regeln.aktion("Media/a.bin"))
        self.assertEqual("loose", regeln.aktion("x.bin"))

    def test_musterdatei_auf_anderem_laufwerk_ist_ein_packfehler(self) -> None:
        with open(os.path.join(self._tmp, "liste.txt"), "w", encoding="utf-8") as fh:
            fh.write("Media/a.bin\n")
        pfad = os.path.join(self._tmp, "regeln.toml")
        with open(pfad, "w", encoding="utf-8") as fh:
            fh.write('[[rule]]\ninclude_from = "liste.txt"\n')
        z.regeln_laden(pfad)                                       # ohne Stoerung in Ordnung
        with mock.patch.object(z.os.path, "commonpath", side_effect=ValueError("Paths don't have the same drive")):
            with self.assertRaises(z.ZstdPackFehler):
                z.regeln_laden(pfad)


# ----------------------------------------------------------------------------------------------------------- Z9
class NamensgleicheTests(_ZstdOrdner):
    def test_schluessel_je_system(self) -> None:
        self.assertIsNone(z.namensgleiche(["a/b.dat", "a/c.dat", "b/b.dat"]))
        if os.name == "nt":
            self.assertEqual(("x/ä.dat", "x/Ä.dat"), z.namensgleiche(["x/ä.dat", "y", "x/Ä.dat"]))
            self.assertEqual(("x/punkt", "x/punkt."), z.namensgleiche(["x/punkt", "x/punkt."]))
            self.assertEqual(("A/b", "a/B"), z.namensgleiche(["A/b", "a/B"]))
        elif sys.platform != "darwin":
            self.assertIsNone(z.namensgleiche(["x/ä.dat", "x/Ä.dat"]), "Linux fuehrt beide Namen")

    def test_entpacken_bricht_vor_dem_ersten_schreiben_ab(self) -> None:
        self.packen(weglassen=True)
        ziel = os.path.join(self._tmp, "ziel")
        os.makedirs(ziel)
        with mock.patch.object(z, "_ziel_schluessel", side_effect=lambda rel: rel.split("/")[0]):
            with self.assertRaises(z.ZstdPackFehler) as fehler:
                z.entpacken(self.spiel, ziel)
        self.assertTrue(str(fehler.exception).startswith("ampr_zstd.namensgleich: "))
        self.assertEqual([], os.listdir(ziel), "nichts geschrieben")
        z.entpacken(self.spiel, ziel)                              # ohne Namensgleiche geht es
        self.assertEqual({k: v for k, v in self.INHALT.items() if k.startswith(("Media/", "data/"))}, _baum(ziel))

    def test_meldung_in_allen_sprachen(self) -> None:
        for sprache in SPRACHEN:
            text = i18n.translate(sprache, "ampr_zstd.namensgleich_detail", detail="a | b")
            self.assertIn("a | b", text, sprache)


# ------------------------------------------------------------------------------------------------------ F1 - F4
class _FtpAttrappe:
    """Ein kleiner FTP-Server auf 127.0.0.1: MLSD, SIZE, RETR, STOR, RNFR/RNTO - mit einstellbarem Verzug und Kuerzung."""

    def __init__(self, dateien: "dict[str, bytes]", *, verzug_150: float = 0.0, kuerzen: "dict[str, int] | None" = None,
                 gelistet: "dict[str, int] | None" = None) -> None:
        self.dateien = dict(dateien)
        self.verzug_150 = verzug_150
        self.kuerzen = dict(kuerzen or {})          # Pfad -> so viele Bytes gehen wirklich hinaus
        self.gelistet = dict(gelistet or {})        # Pfad -> Groesse, die die Auflistung nennt
        self.retr: list[str] = []
        self.horcher = socket.socket()
        self.horcher.bind(("127.0.0.1", 0))
        self.horcher.listen(4)
        self.port = self.horcher.getsockname()[1]
        threading.Thread(target=self._annehmen, daemon=True).start()

    def zu(self) -> None:
        try:
            self.horcher.close()
        except OSError:
            pass

    def _annehmen(self) -> None:
        while True:
            try:
                steuer, _ = self.horcher.accept()
            except OSError:
                return
            threading.Thread(target=self._sitzung, args=(steuer,), daemon=True).start()

    def _ordner(self, cwd: str) -> "dict[str, tuple[str, int]]":
        cwd = cwd.rstrip("/") + "/"
        namen: dict[str, tuple[str, int]] = {}
        for pfad, inhalt in self.dateien.items():
            if pfad.startswith(cwd):
                kopf, _, schwanz = pfad[len(cwd):].partition("/")
                namen[kopf] = ("dir", 0) if schwanz else ("file", self.gelistet.get(pfad, len(inhalt)))
        return namen

    def _sitzung(self, steuer: socket.socket) -> None:
        def sag(text: str) -> None:
            try:
                steuer.sendall((text + "\r\n").encode("utf-8"))
            except OSError:
                pass

        cwd, pasv, von, puffer = "/", None, "", b""
        sag("220 Attrappe")
        try:
            while True:
                while b"\r\n" not in puffer:
                    stueck = steuer.recv(4096)
                    if not stueck:
                        return
                    puffer += stueck
                zeile, puffer = puffer.split(b"\r\n", 1)
                befehl, _, arg = zeile.decode("utf-8", "replace").partition(" ")
                befehl = befehl.upper()
                voll = arg if arg.startswith("/") else cwd.rstrip("/") + "/" + arg
                if befehl in ("USER", "PASS"):
                    sag("230 ok")
                elif befehl == "TYPE":
                    sag("200 ok")
                elif befehl == "CWD":
                    cwd = voll or "/"
                    sag("250 ok")
                elif befehl == "PASV":
                    pasv = socket.socket()
                    pasv.bind(("127.0.0.1", 0))
                    pasv.listen(1)
                    p = pasv.getsockname()[1]
                    sag("227 Entering Passive Mode (127,0,0,1,%d,%d)" % (p >> 8, p & 255))
                elif befehl == "SIZE":
                    sag("213 %d" % len(self.dateien[voll]) if voll in self.dateien else "550 nicht da")
                elif befehl == "MLSD":
                    sag("150 kommt")
                    daten, _ = pasv.accept()
                    zeilen = ["type=%s;size=%d; %s" % (art, gr, name) for name, (art, gr) in sorted(self._ordner(cwd).items())]
                    daten.sendall(("\r\n".join(zeilen) + ("\r\n" if zeilen else "")).encode("utf-8"))
                    daten.close()
                    pasv.close()
                    sag("226 fertig")
                elif befehl == "RETR":
                    if voll not in self.dateien:
                        sag("550 nicht da")
                        continue
                    self.retr.append(voll)
                    if self.verzug_150:
                        time.sleep(self.verzug_150)
                    sag("150 kommt")
                    daten, _ = pasv.accept()
                    inhalt = self.dateien[voll]
                    daten.sendall(inhalt[:self.kuerzen.get(voll, len(inhalt))])
                    daten.close()
                    pasv.close()
                    sag("226 fertig")
                elif befehl == "STOR":
                    if self.verzug_150:
                        time.sleep(self.verzug_150)
                    sag("150 her damit")
                    daten, _ = pasv.accept()
                    inhalt = b""
                    while True:
                        stueck = daten.recv(65536)
                        if not stueck:
                            break
                        inhalt += stueck
                    daten.close()
                    pasv.close()
                    self.dateien[voll] = inhalt
                    sag("226 fertig")
                elif befehl == "RNFR":
                    von = voll
                    sag("350 ok" if voll in self.dateien else "550 nicht da")
                elif befehl == "RNTO":
                    self.dateien[voll] = self.dateien.pop(von)
                    sag("250 ok")
                elif befehl == "DELE":
                    sag("250 ok" if self.dateien.pop(voll, None) is not None else "550 nicht da")
                elif befehl == "QUIT":
                    sag("221 bye")
                    return
                else:
                    sag("500 unbekannt")
        except OSError:
            pass
        finally:
            steuer.close()


class _FtpTest(unittest.TestCase):
    DATEIEN: "dict[str, bytes]" = {}
    OPTIONEN: dict = {}

    def setUp(self) -> None:
        self._tmp = tempfile.mkdtemp(prefix="gp2212_ftp_")
        self.addCleanup(shutil.rmtree, self._tmp, True)
        self.server = _FtpAttrappe(self.DATEIEN, **self.OPTIONEN)
        self.addCleanup(self.server.zu)
        self.lokal = os.path.join(self._tmp, "ziel")

    def holen(self) -> "kf.Fortschritt":
        return kf.ordner_holen("127.0.0.1", "/dump", self.lokal, port=self.server.port)


class SteuerverbindungWartezeitTests(_FtpTest):
    DATEIEN = {"/dump/a.bin": b"A" * 3000, "/data/klein.txt": b"hallo"}
    OPTIONEN = {"verzug_150": 0.9}

    def _kurz_verbinden(self):
        echt = kf.verbinden
        return mock.patch.object(kf, "verbinden", lambda adresse, port=kf.FTP_PORT, zeit=0.3: echt(adresse, port, zeit))

    def test_datenzeit_gilt_fuer_beide_verbindungen_und_geht_wieder_zurueck(self) -> None:
        verbindung = kf.verbinden("127.0.0.1", self.server.port, zeit=2.0)
        self.addCleanup(kf.schliessen, verbindung)
        self.assertEqual(2.0, verbindung.sock.gettimeout())
        with kf._datenzeit(verbindung):
            self.assertEqual(kf.DATEN_ZEIT, verbindung.sock.gettimeout(), "Steuerverbindung")
            self.assertEqual(kf.DATEN_ZEIT, verbindung.timeout, "kuenftige Datenverbindungen")
        self.assertEqual(2.0, verbindung.sock.gettimeout())
        self.assertEqual(2.0, verbindung.timeout)
        kf.datenzeit_setzen(verbindung)
        self.assertEqual(kf.DATEN_ZEIT, verbindung.sock.gettimeout())

    def test_ordner_holen_wartet_auf_ein_spaetes_150(self) -> None:
        # Verbindungsaufbau 0,3 s, die Konsole braucht 0,9 s bis zum "150": Ohne die Korrektur reisst der RETR ab.
        with self._kurz_verbinden(), mock.patch.object(kf, "DATEN_ZEIT", 8.0):
            stand = self.holen()
        self.assertEqual(1, stand.dateien)
        with open(os.path.join(self.lokal, "a.bin"), "rb") as fh:
            self.assertEqual(self.DATEIEN["/dump/a.bin"], fh.read())

    def test_einzeldatei_holen_und_ablegen_warten_ebenso(self) -> None:
        with mock.patch.object(kf, "DATEN_ZEIT", 8.0):
            verbindung = kf.verbinden("127.0.0.1", self.server.port, zeit=0.3)
            self.addCleanup(kf.schliessen, verbindung)
            ziel = os.path.join(self._tmp, "klein.txt")
            self.assertTrue(kf.datei_holen(verbindung, "/data/klein.txt", ziel))
            with open(ziel, "rb") as fh:
                self.assertEqual(b"hallo", fh.read())
            self.assertEqual(0.3, verbindung.sock.gettimeout(), "nach der Uebertragung gilt wieder die kurze Zeit")
            import io
            kf.datei_ablegen(verbindung, io.BytesIO(b"neu" * 100), "/data/neu.bin")
        self.assertEqual(b"neu" * 100, self.server.dateien["/data/neu.bin"])


class OrdnerHolenGroesseTests(_FtpTest):
    DATEIEN = {"/dump/a.bin": b"A" * 5000, "/dump/b.bin": b"B" * 10}
    OPTIONEN = {"kuerzen": {"/dump/a.bin": 100}}

    def test_gekuerzte_datei_ist_ein_fehler_und_bleibt_nicht_liegen(self) -> None:
        with self.assertRaises(kf.FtpFehler) as fehler:
            self.holen()
        self.assertEqual("unvollstaendig", fehler.exception.art)
        self.assertEqual({"pfad": "a.bin", "ist": 100, "soll": 5000}, fehler.exception.werte)
        self.assertFalse(os.path.exists(os.path.join(self.lokal, "a.bin")), "keine gekuerzte Datei unter dem Endnamen")
        self.assertEqual(["/dump/a.bin"], self.server.retr, "danach wird nichts mehr geholt")


class OrdnerHolenGeaenderteDateiTests(_FtpTest):
    # Die Auflistung nennt 5000 Byte, die Datei hat inzwischen 100 (ein Protokoll wurde neu begonnen): kein Fehler.
    DATEIEN = {"/dump/log.txt": b"L" * 100, "/dump/z.bin": b"Z" * 10, "/dump/lang.bin": b"X" * 50}
    OPTIONEN = {"gelistet": {"/dump/log.txt": 5000, "/dump/lang.bin": 20}}

    def test_seit_dem_auflisten_geaenderte_datei_gilt(self) -> None:
        stand = self.holen()
        self.assertEqual(3, stand.dateien)
        self.assertEqual(100, os.path.getsize(os.path.join(self.lokal, "log.txt")))
        self.assertEqual(50, os.path.getsize(os.path.join(self.lokal, "lang.bin")), "laenger als gelistet gilt immer")

    def test_helfer_grenzfaelle(self) -> None:
        class _OhneSize:
            def size(self, _pfad):
                raise kf.ftplib.error_temp("421")

        self.assertIsNone(kf._zu_kurz_geholt(_OhneSize(), "/x", 0, 0), "ohne Groessenangabe keine Pruefung")
        self.assertIsNone(kf._zu_kurz_geholt(_OhneSize(), "/x", 10, 10))
        self.assertIsNone(kf._zu_kurz_geholt(_OhneSize(), "/x", 10, 11))
        self.assertEqual(10, kf._zu_kurz_geholt(_OhneSize(), "/x", 10, 9), "SIZE scheitert: es zaehlt die Auflistung")


class OrdnerHolenNamensgleichTests(_FtpTest):
    DATEIEN = {"/dump/Data.bin": b"gross", "/dump/data.bin": b"klein", "/dump/a/x.bin": b"1"}

    def test_zweite_datei_gleichen_namens_endet_vor_dem_retr(self) -> None:
        with mock.patch.object(kf.pfadvergleich, "zielschluessel", str.lower):
            with self.assertRaises(kf.FtpFehler) as fehler:
                self.holen()
        self.assertEqual("namensgleich", fehler.exception.art)
        self.assertEqual({"Data.bin", "data.bin"}, {fehler.exception.werte["pfad"], fehler.exception.werte["anderer"]})
        self.assertEqual(1, sum(1 for pfad in self.server.retr if pfad.lower() == "/dump/data.bin"),
                         "die zweite wird gar nicht erst geholt")

    def test_wo_das_dateisystem_unterscheidet_kommen_beide(self) -> None:
        with mock.patch.object(kf.pfadvergleich, "zielschluessel", lambda rel: rel):
            if os.path.normcase("A") == os.path.normcase("a"):
                self.skipTest("dieses Dateisystem faltet die Schreibung")
            self.assertEqual(3, self.holen().dateien)

    def test_schluessel_der_plattform(self) -> None:
        from ps5_validator.utils import pfadvergleich
        self.assertEqual(pfadvergleich.zielschluessel("a/b.bin"), pfadvergleich.zielschluessel("a/b.bin"))
        if os.name == "nt":
            self.assertEqual(pfadvergleich.zielschluessel("Ordner/DATEI.bin"), pfadvergleich.zielschluessel("ordner/datei.BIN"))
            self.assertEqual(pfadvergleich.zielschluessel("x/Ä"), pfadvergleich.zielschluessel("x/ä"))
        elif sys.platform != "darwin":
            self.assertNotEqual(pfadvergleich.zielschluessel("A"), pfadvergleich.zielschluessel("a"))

    def test_meldungen_in_allen_sprachen(self) -> None:
        for sprache in SPRACHEN:
            text = i18n.translate(sprache, "ftp.fehler.namensgleich", pfad="data.bin", anderer="Data.bin")
            self.assertIn("data.bin", text, sprache)
            self.assertIn("Data.bin", text, sprache)
            self.assertIn("NUL", i18n.translate(sprache, "ftp.fehler.windows_name", pfad="x"), sprache)
        self.assertEqual(set(kf.SAETZE), {k for k in kf.SAETZE if i18n.translate("en", "ftp.fehler." + k) != "ftp.fehler." + k})


class OrdnerHolenGeraetenameTests(_FtpTest):
    DATEIEN = {"/dump/a.bin": b"A", "/dump/NUL": b"geraet"}

    def test_commonpath_fehler_wird_zur_meldung(self) -> None:
        echt = os.path.commonpath

        def stoeren(pfade):
            if any(os.path.basename(str(p)).upper() == "NUL" for p in pfade):
                raise ValueError("Paths don't have the same drive")
            return echt(pfade)

        with mock.patch.object(kf.os.path, "commonpath", side_effect=stoeren):
            with self.assertRaises(kf.FtpFehler) as fehler:
                self.holen()
        self.assertEqual("windows_name", fehler.exception.art)
        self.assertNotIn("/dump/NUL", self.server.retr, "vor dem RETR beendet")

    @unittest.skipUnless(os.name == "nt", "Geraetenamen gibt es nur unter Windows")
    def test_unter_windows_ohne_nachhilfe(self) -> None:
        with self.assertRaises(kf.FtpFehler) as fehler:
            self.holen()
        self.assertEqual("windows_name", fehler.exception.art)
        self.assertNotIn("/dump/NUL", self.server.retr)


class _StromDatei:
    def __init__(self, rel: str, inhalt: bytes) -> None:
        self.rel, self.inhalt, self.groesse = rel, inhalt, len(inhalt)

    def lesen(self):
        yield self.inhalt


class _StromBaum:
    def __init__(self, dateien: "list[_StromDatei]") -> None:
        self._dateien = dateien

    def dateien(self) -> "list[_StromDatei]":
        return list(self._dateien)


class StromNamensgleichTests(unittest.TestCase):
    """Strom-Weg: zwei Systemdateien, die im Ueberlagerungsordner dieses Rechners EINE Datei waeren."""

    def setUp(self) -> None:
        self._tmp = tempfile.mkdtemp(prefix="gp2212_strom_")
        self.addCleanup(shutil.rmtree, self._tmp, True)
        self.baum = _StromBaum([_StromDatei("eboot.bin", b"E" * 8), _StromDatei("sce_sys/Icon0.png", b"erste"),
                                _StromDatei("data/x.pak", b"spiel"), _StromDatei("sce_sys/icon0.png", b"zweite!")])

    def test_die_zweite_ueberschreibt_die_erste_nicht_still(self) -> None:
        ziel = os.path.join(self._tmp, "schatten")
        with mock.patch.object(z.pfadvergleich, "zielschluessel", lambda rel: rel.lower()):          # wie Windows und macOS
            with self.assertRaises(ast.NamensgleichFehler) as fehler:
                ast.schatten_fuellen(self.baum, ziel)
        self.assertEqual(("sce_sys/Icon0.png", "sce_sys/icon0.png"), (fehler.exception.erster, fehler.exception.zweiter))
        self.assertIsInstance(fehler.exception, z.ZstdPackFehler, "vorhandene Aufrufer fangen sie weiter")
        self.assertEqual(b"erste", Path(ziel, "sce_sys", "Icon0.png").read_bytes(), "vor dem Schreiben der zweiten")

    def test_wo_das_dateisystem_unterscheidet_gehen_beide_mit(self) -> None:
        with mock.patch.object(z.pfadvergleich, "zielschluessel", lambda rel: rel):                  # wie Linux
            abgelegt, _menge = ast.schatten_fuellen(self.baum, os.path.join(self._tmp, "schatten"))
        self.assertEqual(["eboot.bin", "sce_sys/Icon0.png", "sce_sys/icon0.png"], abgelegt)

    def test_dateien_ausserhalb_der_systemschicht_zaehlen_nicht(self) -> None:
        baum = _StromBaum([_StromDatei("eboot.bin", b"E" * 8), _StromDatei("data/A.pak", b"1"), _StromDatei("data/a.pak", b"2")])
        with mock.patch.object(z.pfadvergleich, "zielschluessel", lambda rel: rel.lower()):
            abgelegt, _menge = ast.schatten_fuellen(baum, os.path.join(self._tmp, "schatten"))
        self.assertEqual(["eboot.bin"], abgelegt, "sie bleiben in der Quelle und kommen nie in den Ordner")

    def test_die_meldung_gibt_es_in_allen_sprachen(self) -> None:
        for sprache in SPRACHEN:
            with self.subTest(sprache=sprache):
                text = i18n.translate(sprache, "log.exfat_strom_namensgleich", first="a/B.png", second="a/b.png")
                self.assertIn("a/B.png", text)
                self.assertIn("a/b.png", text)
                self.assertNotIn("AMPR", text)


class StartdateiRegelTests(unittest.TestCase):
    """A2-1 bis A2-3: die an ein Profil des Anwenders angehaengte Regel fuer weitere Startdateien."""

    BLOCKPROFIL = 'workers = 2\n\n[[rule]]\naction = "pack"\ninclude = ["**"]\n'
    ZEILENPROFIL = 'workers = 2\nrule = [ { action = "pack", include = ["**"] } ]\n'

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self._tmp.cleanup)
        self.profil = os.path.join(self._tmp.name, "ampr_pack.toml")

    def _regeln(self) -> list:
        import tomllib
        return tomllib.loads(Path(self.profil).read_text(encoding="utf-8"))["rule"]

    def test_schreibgeschuetzte_kopie_bekommt_die_regel(self) -> None:
        import stat
        Path(self.profil).write_text(self.BLOCKPROFIL, encoding="utf-8", newline="\n")
        os.chmod(self.profil, stat.S_IREAD)
        self.addCleanup(os.chmod, self.profil, stat.S_IWRITE | stat.S_IREAD)
        self.assertTrue(ap.startdateien_lose_halten(self.profil, ["tllr-boot.bin"]))
        self.assertEqual({"action": "loose", "include": ["tllr-boot.bin"]}, self._regeln()[-1])

    def test_profil_in_einer_zeile_bleibt_gueltig_und_unveraendert(self) -> None:
        Path(self.profil).write_text(self.ZEILENPROFIL, encoding="utf-8", newline="\n")
        self.assertFalse(ap.startdateien_lose_halten(self.profil, ["tllr-boot.bin"]),
                         "die Regel steht nicht im Profil - das muss der Aufrufer erfahren")
        self.assertEqual(self.ZEILENPROFIL, Path(self.profil).read_text(encoding="utf-8"))
        self.assertEqual(1, len(self._regeln()))

    def test_ein_schon_unlesbares_profil_wird_nicht_beurteilt(self) -> None:
        # Unlesbares meldet das Packwerkzeug - die Regel wird wie bisher angehaengt, nichts wird verschwiegen.
        Path(self.profil).write_text("das ist kein TOML [[[\n", encoding="utf-8", newline="\n")
        self.assertTrue(ap.startdateien_lose_halten(self.profil, ["tllr-boot.bin"]))
        self.assertIn(ap.STARTDATEI_KENNZEILE, Path(self.profil).read_text(encoding="utf-8"))

    def test_namen_ausserhalb_der_grundebene_ergeben_gueltiges_toml(self) -> None:
        name = "Ärger \U0001F600 [1].bin"
        Path(self.profil).write_text(self.BLOCKPROFIL, encoding="utf-8", newline="\n")
        self.assertTrue(ap.startdateien_lose_halten(self.profil, [name]))
        import glob
        self.assertEqual([glob.escape(name)], self._regeln()[-1]["include"])
        einmal = Path(self.profil).read_bytes()
        self.assertTrue(ap.startdateien_lose_halten(self.profil, [name]))
        self.assertEqual(einmal, Path(self.profil).read_bytes(), "ein zweiter Lauf haengt nichts mehr an")

    def test_der_schlussblock_der_eigenen_profile_ebenso(self) -> None:
        import tomllib
        name = "Film \U0001F3AC.bk2"
        daten = tomllib.loads(ap.sicherheitsregel_text([name, 'a"b\\c.bin', "x\x7fy.bin"]))
        self.assertEqual([name, 'a"b\\c.bin', "x\x7fy.bin"], daten["rule"][-1]["include"][-3:])

    def test_am_fertigen_manifest_faellt_eine_gepackte_startdatei_auf(self) -> None:
        """Gegenlesen 22.12.2026: Ohne angehaengte Regel kann das Profil des Anwenders die Datei doch packen."""
        zeilen = [{"path": "/app0/tllr-boot.bin", "packed": True}, {"path": "/app0/data/x.bin", "packed": True},
                  {"path": "/app0/eboot.bin", "packed": False}, "kein Eintrag", {"packed": True}]
        self.assertEqual(["tllr-boot.bin"], ap.startdateien_im_pack(zeilen, {"TLLR-Boot.bin"}))
        self.assertEqual([], ap.startdateien_im_pack(zeilen, ()))
        zeilen[0]["packed"] = False
        self.assertEqual([], ap.startdateien_im_pack(zeilen, {"tllr-boot.bin"}))
        quelle = (PROJEKT / "PS5ImageConverter_Pro_FINAL_revised.py").read_text(encoding="utf-8")
        riegel = quelle.index("ampr_assetpakete.startdateien_im_pack(zeilen, startdateien)")
        self.assertLess(riegel, quelle.index("ampr_assetpakete.bestand_uebernehmen(", riegel - 6000), "vor der Uebernahme in den Spielordner")
        self.assertIn("return False", quelle[riegel:riegel + 400])
        for sprache in SPRACHEN:
            self.assertIn("x.bin", i18n.translate(sprache, "ampr_pack.startdatei_gepackt", path="x.bin"))

    def test_die_meldung_fuer_den_anwender_gibt_es_in_allen_sprachen(self) -> None:
        for sprache in SPRACHEN:
            with self.subTest(sprache=sprache):
                text = i18n.translate(sprache, "ampr_pack.startdatei_regel_fehlt", path="tllr-boot.bin")
                self.assertIn("tllr-boot.bin", text)
                self.assertIn("rule = [...]", text)
        quelle = (PROJEKT / "PS5ImageConverter_Pro_FINAL_revised.py").read_text(encoding="utf-8")
        stelle = quelle.index("ampr_assetpakete.startdateien_lose_halten(profil, startdateien)")
        self.assertIn('"ampr_pack.startdatei_regel_fehlt"', quelle[stelle:stelle + 500],
                      "der Aufrufer muss die Rueckgabe auswerten")


if __name__ == "__main__":
    unittest.main()
