# -*- coding: utf-8 -*-
"""exFAT-Schreiber aus einer Dateiliste und das Abbild aus Lesebaum + zstd-Strom, ohne Zwischenordner (Stufe 3, Etappe 3).

Massstab ist der bisherige Weg: Dasselbe Spiel als Ordner (lose Dateien + von ``packen`` geschriebene Packdateien) durch
``iter_exfat_image`` ergibt dieselben Bytes wie ``abbild_strom`` - auch aus einer ``.exfat`` als Quelle und mit mehreren Baendern.
"""
from __future__ import annotations

import hashlib
import os
import shutil
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

PROJEKT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJEKT))
sys.path.insert(0, str(PROJEKT / "MkPFS-1.1.0"))

import pruefumgebung                                        # noqa: E402
pruefumgebung.umlenken("abbild_strom")

from mkpfs import exfat_writer as w                          # noqa: E402

from ps5_validator.utils import abbild_strom as ast          # noqa: E402
from ps5_validator.utils import ampr_zstdpack as z           # noqa: E402
from ps5_validator.utils import spielbaum as sb              # noqa: E402


def _zufall(n: int, startwert: int = 1) -> bytes:
    aus = bytearray()
    zaehler = startwert
    while len(aus) < n:
        aus += hashlib.sha256(str(zaehler).encode()).digest()
        zaehler += 1
    return bytes(aus[:n])


SPIEL = {
    "eboot.bin": b"ELF" + bytes(1000),
    "sce_sys/param.json": b'{"titleId":"PPSA99999"}',
    "fakelib/libSceAmpr.sprx": b"x" * 100,
    "dlc_emu.ini": b"[dlc]\n",
    "Media/text.txt": b"Hallo Welt\n" * 100_000,
    "Media/zufall.bin": _zufall(300_000),
    "data/genau.bin": b"A" * z.CHUNK_SIZE,
    "data/plus_eins.bin": b"B" * (z.CHUNK_SIZE + 1),
    "data/klein.cfg": b"a=1\n",
    "data/leer.bin": b"",
    "data/gross.bin": _zufall(1_500_000, 7),
}


def _schreiben(wurzel: str, inhalte: dict[str, bytes]) -> None:
    for rel, daten in inhalte.items():
        voll = os.path.join(wurzel, *rel.split("/"))
        os.makedirs(os.path.dirname(voll), exist_ok=True)
        with open(voll, "wb") as fh:
            fh.write(daten)


def _bytes(erzeuger) -> bytes:
    return b"".join(erzeuger)


def _liste(inhalte: dict[str, bytes]) -> list:
    return [(rel, len(d), (lambda d=d: iter([d[i:i + 100_000] for i in range(0, len(d), 100_000)] or [])))
            for rel, d in inhalte.items()]


class ListeSchreiberTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.mkdtemp(prefix="exfatliste_")
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def test_wie_der_ordner(self) -> None:
        ordner = os.path.join(self.tmp, "o")
        _schreiben(ordner, SPIEL)
        aus_ordner = _bytes(w.iter_exfat_image(Path(ordner)))
        aus_liste = _bytes(w.iter_exfat_image_liste(_liste(SPIEL)))
        self.assertEqual(hashlib.sha256(aus_ordner).hexdigest(), hashlib.sha256(aus_liste).hexdigest())

    def test_reihenfolge_der_eintraege_ist_gleich(self) -> None:
        eintraege = list(reversed(_liste(SPIEL)))
        a = _bytes(w.iter_exfat_image_liste(_liste(SPIEL)))
        b = _bytes(w.iter_exfat_image_liste(eintraege))
        self.assertEqual(a, b)

    def test_leere_dateien_werden_nie_geoeffnet(self) -> None:
        def nie() -> "iter":
            raise AssertionError("geoeffnet")
        _bytes(w.iter_exfat_image_liste([("a.bin", 3, lambda: iter([b"abc"])), ("leer.bin", 0, nie)]))

    def test_dateireihenfolge(self) -> None:
        eintraege = [("z.bin", 1, None), ("b/x.bin", 1, None), ("B2/y.bin", 1, None), ("a.bin", 1, None), ("leer", 0, None),
                     ("b/a/q.bin", 1, None)]
        # Preorder, je Ordner nach name.lower(): a.bin, b (-> a (-> q.bin), x.bin), B2 (-> y.bin), leer(0 Bytes), z.bin
        self.assertEqual(["a.bin", "b/a/q.bin", "b/x.bin", "B2/y.bin", "z.bin"], w.dateireihenfolge_liste(eintraege))

    def test_abgelehnt(self) -> None:
        offen = lambda: iter([b"x"])                              # noqa: E731
        for eintraege, text in [
            ([("ü.bin", 1, offen)], "non-ASCII"),
            ([("a/../b.bin", 1, offen)], "unusable"),
            ([("a//b.bin", 1, offen)], "unusable"),
            ([("a\\b.bin", 1, offen)], "unusable"),
            ([("a.bin", 1, offen), ("A.BIN", 1, offen)], "collide"),
            ([("d/x.bin", 1, offen), ("D/y.bin", 1, offen)], "collide"),
            ([("a", 1, offen), ("a/b.bin", 1, offen)], "collide"),
        ]:
            with self.assertRaises(w.ExfatBuildError, msg=str(eintraege)) as ctx:
                list(w.iter_exfat_image_liste(eintraege))
            self.assertIn(text, str(ctx.exception))

    def test_systemdateien_des_betriebssystems_fallen_weg(self) -> None:
        offen = lambda: iter([b"x"])                              # noqa: E731
        mit = _bytes(w.iter_exfat_image_liste([("a.bin", 1, offen), (".DS_Store", 1, offen), ("d/._x", 1, offen)]))
        ohne = _bytes(w.iter_exfat_image_liste([("a.bin", 1, offen)]))
        self.assertEqual(mit, ohne)

    def test_zu_kurz_und_zu_lang(self) -> None:
        with self.assertRaises(w.ExfatBuildError):
            _bytes(w.iter_exfat_image_liste([("a.bin", 10, lambda: iter([b"abc"]))]))
        with self.assertRaises(w.ExfatBuildError):
            _bytes(w.iter_exfat_image_liste([("a.bin", 2, lambda: iter([b"abc"]))]))


@unittest.skipUnless(z.verfuegbar(), "zstandard fehlt")
class AbbildStromTests(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.mkdtemp(prefix="abbildstrom_")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.spiel = os.path.join(self.tmp, "spiel")
        _schreiben(self.spiel, SPIEL)
        self.auswahl = z.dateien_auswaehlen(self.spiel)
        self.archiv = z.archiv_id_ableiten(self.auswahl, 3)

    def abbild(self, baum, *, behalten: bool = False, **kw) -> bytes:
        messung = z.messen(baum, self.auswahl, stufe=3, archiv_id=self.archiv)
        return _bytes(ast.abbild_strom(
            baum, self.auswahl, messung, iter_liste=w.iter_exfat_image_liste, reihenfolge_liste=w.dateireihenfolge_liste,
            originale_behalten=behalten, arbeiter=2, **kw))

    def ordnerabbild(self, behalten: bool = False) -> bytes:
        """Der bisherige Weg: Ordner mit losen Dateien (+ Originalen) und den Packdateien, durch den Ordnerschreiber."""
        ziel = os.path.join(self.tmp, "ordnerweg")
        os.makedirs(ziel, exist_ok=True)
        gepackt = {r for r, _g in self.auswahl.gepackt}
        for rel, daten in SPIEL.items():
            if behalten or rel not in gepackt:
                _schreiben(ziel, {rel: daten})
        packs = os.path.join(self.tmp, "ordnerpacks")
        z.packen(self.spiel, packs, self.auswahl, stufe=3, arbeiter=2, archiv_id=self.archiv)
        for name in os.listdir(packs):
            shutil.copy2(os.path.join(packs, name), os.path.join(ziel, name))
        return _bytes(w.iter_exfat_image(Path(ziel)))

    def test_wie_der_ordnerweg(self) -> None:
        self.assertEqual(self.ordnerabbild(), self.abbild(sb.OrdnerBaum(self.spiel)))

    def test_mit_originalen(self) -> None:
        self.assertEqual(self.ordnerabbild(behalten=True), self.abbild(sb.OrdnerBaum(self.spiel), behalten=True))

    def test_mehrere_baender(self) -> None:
        with mock.patch.object(z, "VOLUME_LIMIT", 400_000):
            ordner = self.ordnerabbild()
            strom = self.abbild(sb.OrdnerBaum(self.spiel))
        self.assertEqual(ordner, strom)

    def test_aus_exfat_quelle_und_wieder_lesbar(self) -> None:
        quelle = os.path.join(self.tmp, "quelle.exfat")
        with open(quelle, "wb") as fh:
            fh.write(_bytes(w.iter_exfat_image(Path(self.spiel))))
        ziel = os.path.join(self.tmp, "ziel.exfat")
        with sb.ExfatBaum(quelle) as baum:
            with open(ziel, "wb") as fh:
                fh.write(self.abbild(baum))
        self.assertEqual(self.ordnerabbild(), Path(ziel).read_bytes())
        # Das neue Abbild ist ein gueltiges Spiel: lose Dateien da, Originale weg, Packs vollstaendig und gleich der Quelle.
        with sb.ExfatBaum(ziel) as neu:
            dateien = neu.suchen()
            self.assertIn("eboot.bin", dateien)
            self.assertNotIn("Media/zufall.bin", dateien)
            self.assertIn("ampr_zstd.index", dateien)
            packs = os.path.join(self.tmp, "gelesene_packs")
            os.makedirs(packs)
            for rel, d in dateien.items():
                if z.ist_packname(rel):
                    Path(packs, rel).write_bytes(b"".join(d.lesen()))
            z.pruefen(packs, self.spiel)

    def test_fortschritt_und_layout(self) -> None:
        layout: list[int] = []
        werte: list[float] = []
        daten = self.abbild(sb.OrdnerBaum(self.spiel), on_layout=layout.append, fortschritt=werte.append)
        self.assertEqual([len(daten)], layout)
        self.assertAlmostEqual(1.0, werte[-1])

    def test_falsche_reihenfolge_vor_dem_ersten_byte(self) -> None:
        with self.assertRaises(z.ZstdPackFehler) as ctx:
            ast.reihenfolge_pruefen(["ampr_zstd.index", "ampr_zstd-000.pak"], ["ampr_zstd-000.pak", "ampr_zstd.index"])
        self.assertIn("Reihenfolge", str(ctx.exception))
        ast.reihenfolge_pruefen(["x", "ampr_zstd-000.pak", "y", "ampr_zstd.index"],
                                ["ampr_zstd-000.pak", "ampr_zstd.index"])           # andere Dateien dazwischen: in Ordnung

    def test_bestehende_packnamen_in_der_quelle(self) -> None:
        _schreiben(self.spiel, {"ampr_zstd.index": b"alt"})
        with self.assertRaises(z.ZstdPackFehler) as ctx:
            self.abbild(sb.OrdnerBaum(self.spiel))
        self.assertEqual("ampr_zstd.ausgabe_belegt", str(ctx.exception))

    def test_quelle_geaendert_bricht_ab(self) -> None:
        baum = sb.OrdnerBaum(self.spiel)
        messung = z.messen(baum, self.auswahl, stufe=3, archiv_id=self.archiv)
        voll = os.path.join(self.spiel, "Media", "zufall.bin")
        daten = bytearray(Path(voll).read_bytes())
        daten[1000] ^= 1
        Path(voll).write_bytes(bytes(daten))
        with self.assertRaises(z.ZstdPackFehler):
            _bytes(ast.abbild_strom(baum, self.auswahl, messung, iter_liste=w.iter_exfat_image_liste,
                                    reihenfolge_liste=w.dateireihenfolge_liste))

    def test_abbruch_schliesst_den_strom(self) -> None:
        """Abgebrochen wird **nach** dem ersten Stueck einer Packdatei - erst dann laeuft ``z.strom`` samt seinen Faeden."""
        import threading
        baum = sb.OrdnerBaum(self.spiel)
        messung = z.messen(baum, self.auswahl, stufe=3, archiv_id=self.archiv)
        gestartet: list[bool] = []
        echt = z.strom

        def beobachtet(*a, **k):
            gestartet.append(True)
            yield from echt(*a, **k)
        vorher = threading.active_count()
        with mock.patch.object(z, "strom", beobachtet):
            erzeuger = ast.abbild_strom(baum, self.auswahl, messung, iter_liste=w.iter_exfat_image_liste,
                                        reihenfolge_liste=w.dateireihenfolge_liste, arbeiter=2)
            anzahl = 0
            for stueck in erzeuger:
                anzahl += 1
                if gestartet and stueck and anzahl > 8:
                    break
            erzeuger.close()
        self.assertTrue(gestartet, "der Strom der Packdateien ist nie angelaufen - der Test prueft nichts")
        for _ in range(50):                                       # Faeden brauchen einen Augenblick zum Beenden
            if threading.active_count() <= vorher:
                break
            time.sleep(0.05)
        self.assertLessEqual(threading.active_count(), vorher)


@unittest.skipUnless(z.verfuegbar(), "zstandard fehlt")
class LeereOrdnerTests(unittest.TestCase):
    """Leere Verzeichnisse: Der Ordnerweg kannte sie, eine Dateiliste allein nicht - das Abbild aus dem Strom muss dasselbe sein."""

    def setUp(self) -> None:
        self.tmp = tempfile.mkdtemp(prefix="leereordner_")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.spiel = os.path.join(self.tmp, "spiel")
        _schreiben(self.spiel, SPIEL)
        for leer in ("savedata_leer", "data/cache", "data/cache/tief/leer", "Media/leer_neben_dateien"):
            os.makedirs(os.path.join(self.spiel, *leer.split("/")), exist_ok=True)
        self.auswahl = z.dateien_auswaehlen(self.spiel)
        self.archiv = z.archiv_id_ableiten(self.auswahl, 3)

    def ordnerweg(self, *, originale_weg: bool) -> bytes:
        """Der bisherige Weg Schritt fuer Schritt: Ordner kopieren, packen, uebernehmen, Originale und leer gewordene Ordner entfernen."""
        ziel = os.path.join(self.tmp, "ordnerweg")
        shutil.copytree(self.spiel, ziel)
        packs = os.path.join(self.tmp, "ordnerpacks")
        z.packen(ziel, packs, self.auswahl, stufe=3, arbeiter=2, archiv_id=self.archiv)
        index = z.pruefen(packs, ziel)
        z.uebernehmen(packs, ziel, index)
        if originale_weg:
            z.originale_entfernen(ziel, index)
        return _bytes(w.iter_exfat_image(Path(ziel)))

    def strom(self, baum, *, behalten: bool) -> bytes:
        messung = z.messen(baum, self.auswahl, stufe=3, archiv_id=self.archiv)
        return _bytes(ast.abbild_strom(baum, self.auswahl, messung, iter_liste=w.iter_exfat_image_liste,
                                       reihenfolge_liste=w.dateireihenfolge_liste, originale_behalten=behalten, arbeiter=2))

    def exfat_quelle(self) -> str:
        pfad = os.path.join(self.tmp, "quelle.exfat")
        Path(pfad).write_bytes(_bytes(w.iter_exfat_image(Path(self.spiel))))
        return pfad

    def test_aus_ordner_gleicht_dem_ordnerweg(self) -> None:
        self.assertEqual(self.ordnerweg(originale_weg=True), self.strom(sb.OrdnerBaum(self.spiel), behalten=False))

    def test_mit_originalen_gleicht_dem_ordnerweg(self) -> None:
        self.assertEqual(self.ordnerweg(originale_weg=False), self.strom(sb.OrdnerBaum(self.spiel), behalten=True))

    def test_aus_exfat_gleicht_dem_ordnerweg(self) -> None:
        with sb.ExfatBaum(self.exfat_quelle()) as baum:
            self.assertEqual(self.ordnerweg(originale_weg=True), self.strom(baum, behalten=False))

    def test_das_ergebnis_hat_die_leeren_verzeichnisse(self) -> None:
        ziel = os.path.join(self.tmp, "ziel.exfat")
        Path(ziel).write_bytes(self.strom(sb.OrdnerBaum(self.spiel), behalten=False))
        with sb.ExfatBaum(ziel) as neu:
            neu.dateien()
            ordner = set(neu.ordner())
        for erwartet in ("savedata_leer", "data/cache", "data/cache/tief", "data/cache/tief/leer", "Media/leer_neben_dateien"):
            self.assertIn(erwartet, ordner, erwartet)

    def test_ein_durch_das_packen_leer_gewordener_ordner_faellt_weg(self) -> None:
        """``Media`` enthielt nur gepackte Dateien und einen leeren Unterordner: Der leere Unterordner haelt ``Media`` am Leben."""
        _schreiben(self.spiel, {"nur_gepackt/a.bin": b"A" * z.CHUNK_SIZE})
        self.auswahl = z.dateien_auswaehlen(self.spiel)
        self.archiv = z.archiv_id_ableiten(self.auswahl, 3)
        ordner = ast.abbild_ordner(sb.OrdnerBaum(self.spiel), self.auswahl, False)
        self.assertNotIn("nur_gepackt", ordner)
        self.assertIn("Media", ordner)
        self.assertIn("Media/leer_neben_dateien", ordner)
        self.assertEqual(self.ordnerweg(originale_weg=True), self.strom(sb.OrdnerBaum(self.spiel), behalten=False))

    def test_abbild_ordner_ohne_entfernen(self) -> None:
        ordner = ast.abbild_ordner(sb.OrdnerBaum(self.spiel), self.auswahl, True)
        for erwartet in ("Media", "data", "sce_sys", "savedata_leer", "data/cache/tief/leer"):
            self.assertIn(erwartet, ordner, erwartet)
        self.assertEqual(sorted(set(ordner)), ordner)


class EntfallendeTests(unittest.TestCase):
    """``entfallende``: gepackte Dateien, die ohne "Originale behalten" nicht ins Abbild kommen (Pruefbericht 14.11.2026)."""

    def test_nur_gepackte_mit_inhalt(self) -> None:
        auswahl = z.Auswahl(gepackt=[("data/a.pak", 100), ("data/leer.bin", 0), ("data/b.pak", 5)],
                            lose=[("data/lose.bin", 9)])
        self.assertEqual({"data/a.pak", "data/b.pak"}, ast.entfallende(auswahl))

    def test_programme_und_systemdateien_bleiben_auch_wenn_das_profil_sie_packt(self) -> None:
        """Ein Profil unterscheidet Gross- und Kleinschreibung (``FOO.SPRX``), ``bleibt_lose`` nicht: Ein Programm steht nie nur im Band."""
        auswahl = z.Auswahl(gepackt=[("FOO.SPRX", 100), ("Game.INI", 50), ("sce_sys/param.json", 10), ("eboot.bin", 99),
                                     ("data/ok.pak", 7)])
        self.assertEqual({"data/ok.pak"}, ast.entfallende(auswahl))

    def test_ohne_gepackte_ist_die_menge_leer(self) -> None:
        self.assertEqual(set(), ast.entfallende(z.Auswahl()))


class SchattenTests(unittest.TestCase):
    """Der kleine Ueberlagerungsordner und die Ansicht darueber."""

    INHALT = {
        "eboot.bin": b"\x7fELF" + bytes(200),
        "sce_sys/param.json": b'{"x":1}',
        "sce_module/libc.prx": b"prx" * 50,
        "fakelib/libSceAmpr.sprx": b"orig" * 10,
        "dlc_emu.ini": b"[x]\n",
        "data/a.pak": _zufall(70_000, 3),
        "data/prog.bin": b"\x7fELF" + bytes(100),                     # Programm mit anderem Namen
        "data/prog2.bin": b"\x54\x14\xf5\xee" + bytes(100),            # SELF
        "data/kein.bin": b"ABCD" + bytes(100),
        "data/tiny.bin": b"ab",
        "data/alt.bak": b"\x7fELF" + bytes(100),                        # Sicherung zaehlt nicht
        "data/b/leer.bin": b"",
    }

    def setUp(self) -> None:
        self.tmp = tempfile.mkdtemp(prefix="schatten_")
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.spiel = os.path.join(self.tmp, "spiel")
        _schreiben(self.spiel, self.INHALT)
        self.abbild = os.path.join(self.tmp, "spiel.exfat")
        with open(self.abbild, "wb") as fh:
            fh.write(_bytes(w.iter_exfat_image(Path(self.spiel))))

    def test_nur_die_systemschicht(self) -> None:
        with sb.ExfatBaum(self.abbild) as baum:
            ziel = os.path.join(self.tmp, "schatten")
            abgelegt, anzahl = ast.schatten_fuellen(baum, ziel)
        self.assertEqual(sorted(["eboot.bin", "sce_sys/param.json", "sce_module/libc.prx", "fakelib/libSceAmpr.sprx",
                                 "dlc_emu.ini"]), sorted(abgelegt))
        self.assertEqual(sorted(abgelegt), sorted(
            os.path.relpath(os.path.join(w_, n), ziel).replace(os.sep, "/")
            for w_, _d, ns in os.walk(ziel) for n in ns))
        self.assertEqual(sum(len(self.INHALT[r]) for r in abgelegt), anzahl)
        self.assertEqual(self.INHALT["sce_sys/param.json"], Path(ziel, "sce_sys", "param.json").read_bytes())

    def test_mit_programmdateien(self) -> None:
        with sb.ExfatBaum(self.abbild) as baum:
            abgelegt, _n = ast.schatten_fuellen(baum, os.path.join(self.tmp, "schatten"), programmdateien=True)
        self.assertIn("data/prog.bin", abgelegt)
        self.assertIn("data/prog2.bin", abgelegt)
        for nein in ("data/kein.bin", "data/tiny.bin", "data/alt.bak", "data/a.pak", "data/b/leer.bin"):
            self.assertNotIn(nein, abgelegt)

    def test_programme_nach_dem_namen_auch_ohne_backport(self) -> None:
        """Die Fake-Signatur sucht nach dem Namen (``eboot*.bin``, ``.elf`` ...): Was sie finden wuerde, muss im Ordner liegen,
        auch wenn kein Backport nach der ELF-Kennung fragt - sonst bliebe ``eboot2.bin`` unsigniert."""
        from ps5_validator.utils import fake_signieren
        inhalt = {"eboot.bin": b"\x7fELF" + bytes(100), "eboot2.bin": b"\x7fELF" + bytes(100),
                  "sub/ebootmenu.bin": b"\x7fELF" + bytes(100), "tools/lauf.elf": b"\x7fELF" + bytes(100),
                  "data/kein.bin": b"\x7fELF" + bytes(100), "data/a.pak": _zufall(2000, 4)}
        spiel = os.path.join(self.tmp, "spiel2")
        _schreiben(spiel, inhalt)
        abbild = os.path.join(self.tmp, "spiel2.exfat")
        with open(abbild, "wb") as fh:
            fh.write(_bytes(w.iter_exfat_image(Path(spiel))))
        with sb.ExfatBaum(abbild) as baum:
            abgelegt, _n = ast.schatten_fuellen(baum, os.path.join(self.tmp, "schatten2"))
        for rel in inhalt:
            if fake_signieren.ist_ausfuehrbar(rel):
                self.assertIn(rel, abgelegt, rel)
        self.assertIn("eboot2.bin", abgelegt)
        self.assertIn("sub/ebootmenu.bin", abgelegt)
        # ``data/kein.bin`` ist ein ELF nach dem Inhalt, aber kein Programm nach dem Namen: ohne Backport bleibt es draussen.
        self.assertNotIn("data/kein.bin", abgelegt)
        self.assertNotIn("data/a.pak", abgelegt)

    def test_packdateien_gehen_nie_in_den_ueberlagerungsordner(self) -> None:
        """``bleibt_lose`` zaehlt Baender und Index zur Systemschicht; in den kleinen Ordner gehoeren sie trotzdem nicht (viele GB)."""
        inhalt = {"eboot.bin": b"\x7fELF" + bytes(100), "sce_sys/param.json": b"{}", "ampr_emu.index": b"idx" * 10,
                  "ampr_zstd-000.pak": b"P" * 5000, "ampr_zstd-001.pak": b"Q" * 5000, "ampr_zstd.index": b"i" * 100,
                  "ampr_assets-000.pak": b"R" * 5000, "ampr_assets.index": b"j" * 100, "data/a.pak": _zufall(3000, 4)}
        for name in ("ampr_zstd-000.pak", "ampr_zstd.index", "ampr_assets-000.pak", "ampr_assets.index"):
            self.assertTrue(ast.ist_packname(name), name)
        spiel = os.path.join(self.tmp, "spiel_packs")
        _schreiben(spiel, inhalt)
        abbild = os.path.join(self.tmp, "spiel_packs.exfat")
        with open(abbild, "wb") as fh:
            fh.write(_bytes(w.iter_exfat_image(Path(spiel))))
        with sb.ExfatBaum(abbild) as baum:
            abgelegt, _n = ast.schatten_fuellen(baum, os.path.join(self.tmp, "schatten_packs"))
        self.assertEqual(sorted(["eboot.bin", "sce_sys/param.json", "ampr_emu.index"]), sorted(abgelegt))

    def test_packdateien_mit_programmkennung_bleiben_auch_mit_backport_in_der_quelle(self) -> None:
        """Ein Band, dessen erster Block roh gespeichert ist, kann mit ``7F 45 4C 46`` beginnen: Die ELF-Kennung darf ihn nicht in den kleinen Ordner holen."""
        elf = b"\x7fELF" + bytes(2000)
        inhalt = {"eboot.bin": elf, "sce_sys/param.json": b"{}", "data/prog.bin": elf, "ampr_assets-000.pak": elf, "ampr_zstd-001.pak": elf}
        spiel = os.path.join(self.tmp, "spiel_elf")
        _schreiben(spiel, inhalt)
        abbild = os.path.join(self.tmp, "spiel_elf.exfat")
        with open(abbild, "wb") as fh:
            fh.write(_bytes(w.iter_exfat_image(Path(spiel))))
        with sb.ExfatBaum(abbild) as baum:
            abgelegt, _n = ast.schatten_fuellen(baum, os.path.join(self.tmp, "schatten_elf"), programmdateien=True)
        self.assertEqual(sorted(["eboot.bin", "sce_sys/param.json", "data/prog.bin"]), sorted(abgelegt))

    def test_die_dlc_karte_kommt_mit(self) -> None:
        """``dlcmap.json`` in der Spielwurzel liest DLC EMU beim Anlegen der ``dlc_emu.ini``; ohne sie im Ordner fehlen die Eintraege."""
        from ps5_validator.utils import dlc_emu
        inhalt = {"eboot.bin": b"\x7fELF" + bytes(100), "sce_sys/param.json": b'{"x":1}',
                  "dlcmap.json": b'{"dlcmap": {"EP0000-PPSA00000_00-DLC0000000000001": "Zusatz"}}',
                  "data/dlcmap.json": b"{}", "data/a.pak": _zufall(5000, 9)}
        spiel = os.path.join(self.tmp, "spiel_dlc")
        _schreiben(spiel, inhalt)
        abbild = os.path.join(self.tmp, "dlc.exfat")
        with open(abbild, "wb") as fh:
            fh.write(_bytes(w.iter_exfat_image(Path(spiel))))
        with sb.ExfatBaum(abbild) as baum:
            ziel = os.path.join(self.tmp, "schatten_dlc")
            abgelegt, _n = ast.schatten_fuellen(baum, ziel)
        self.assertIn("dlcmap.json", abgelegt)
        self.assertNotIn("data/dlcmap.json", abgelegt, "nur die Datei in der Spielwurzel zaehlt")
        # Wirkung: Mit der Karte entsteht die ini mit dem Eintrag, ohne sie nicht.
        stand, anzahl = dlc_emu.ini_anlegen(ziel)
        self.assertEqual(("angelegt", 1), (stand, anzahl))

    def test_abbruch(self) -> None:
        with sb.ExfatBaum(self.abbild) as baum:
            with self.assertRaises(z.ZstdPackFehler):
                ast.schatten_fuellen(baum, os.path.join(self.tmp, "schatten"), abbruch=lambda: True)

    def test_pfad_ausserhalb(self) -> None:
        with self.assertRaises(z.ZstdPackFehler):
            ast._ziel_pfad(os.path.join(self.tmp, "s"), "../x.ini")

    @unittest.skipUnless(os.name == "nt", "ein Doppelpunkt im Pfadteil ist nur unter Windows ein Datenstrom")
    def test_pfad_mit_doppelpunkt_unter_windows(self) -> None:
        for rel in ("data/a:b.bin", "a:strom"):
            with self.subTest(rel), self.assertRaises(z.ZstdPackFehler):
                ast._ziel_pfad(os.path.join(self.tmp, "s"), rel)

    def test_ziel_pfad_im_ordner(self) -> None:
        ziel = os.path.join(self.tmp, "s")
        self.assertEqual(os.path.join(ziel, "data", "a.bin"), ast._ziel_pfad(ziel, "data/a.bin"))

    def test_ansicht_zeigt_aenderungen(self) -> None:
        with sb.ExfatBaum(self.abbild) as baum:
            ziel = os.path.join(self.tmp, "schatten")
            abgelegt, _n = ast.schatten_fuellen(baum, ziel)
            ansicht = ast.Ansicht(baum, ziel, abgelegt)
            vorher = {d.rel: d.groesse for d in ansicht.baum().dateien()}
            self.assertEqual({r: len(d) for r, d in self.INHALT.items()}, vorher)
            Path(ziel, "eboot.bin").write_bytes(b"gepatcht")                       # ersetzt
            Path(ziel, "fakelib", "neu.sprx").write_bytes(b"neu")                  # ergaenzt
            os.remove(os.path.join(ziel, "dlc_emu.ini"))                           # entfernt
            nachher = {d.rel: d for d in ansicht.baum().dateien()}
            self.assertEqual(8, nachher["eboot.bin"].groesse)
            self.assertEqual(b"gepatcht", b"".join(nachher["eboot.bin"].lesen()))
            self.assertIn("fakelib/neu.sprx", nachher)
            self.assertNotIn("dlc_emu.ini", nachher)
            self.assertEqual(_zufall(70_000, 3), b"".join(nachher["data/a.pak"].lesen()))    # aus der Quelle

    def test_abbild_eintraege_und_pruefung(self) -> None:
        with sb.ExfatBaum(self.abbild) as baum:
            auswahl = z.auswahl_aus_liste(sb.einordnen(baum), starter=z.startdateien_im_baum(baum))
            messung = z.messen(baum, auswahl, stufe=1, archiv_id=z.archiv_id_ableiten(auswahl, 1))
            erwartet = ast.abbild_eintraege(baum, auswahl, messung)
            ziel = os.path.join(self.tmp, "neu.exfat")
            with open(ziel, "wb") as fh:
                for stueck in ast.abbild_strom(baum, auswahl, messung, iter_liste=w.iter_exfat_image_liste,
                                               reihenfolge_liste=w.dateireihenfolge_liste):
                    fh.write(stueck)
        befund = ast.liste_pruefen(ziel, erwartet)
        self.assertEqual(([], [], []), (befund["fehlen"], befund["zuviel"], befund["groesse"]))
        self.assertEqual(len(erwartet), befund["dateien"])                          # auch die leere Datei steht im Abbild
        self.assertNotIn("data/a.pak", [r for r, _g in erwartet])                   # gepackt und weggelassen
        self.assertIn("ampr_zstd.index", [r for r, _g in erwartet])
        # Abweichungen werden benannt
        falsch = list(erwartet) + [("fehlt.bin", 3)]
        falsch = [(r, g + 1 if r == "eboot.bin" else g) for r, g in falsch]
        befund = ast.liste_pruefen(ziel, falsch)
        self.assertEqual(["fehlt.bin"], befund["fehlen"])
        self.assertEqual(["eboot.bin"], befund["groesse"])
        befund = ast.liste_pruefen(ziel, erwartet[1:])
        self.assertEqual([erwartet[0][0]], befund["zuviel"])


if __name__ == "__main__":
    unittest.main()
