# -*- coding: utf-8 -*-
"""Behobene Befunde der Gesamtpruefung vom 30.12.2026 - Hilfsmodule (ohne Programmfenster).

* M1  Ein Programmfenster sagt den anderen, dass es arbeitet (``temp_instanzen.arbeit_melden``)
* M2  Zwei Programmfenster schreiben denselben Bildspeicher, ohne sich Eintraege wegzunehmen
* M3  Die Protokolldatei schreibt weiter, wenn ein zweites Fenster sie offen haelt
* M4  Stirbt Dump Forge ohne Fehlersatz, steht das da - nicht die letzte gewoehnliche Zeile als Fehler
* M5  BACKPORT: ein nicht lesbarer Unterordner und eine nicht kopierte Bibliothek fallen nicht mehr still weg
* M6  Umbenennen in der Bibliothek: Ein Packprofil, das nicht mitzieht, wird genannt
* M7  Asset-Pack zurueckbauen: Eine leere Datei, die sich nicht anlegen laesst, wird genannt
* M8  Namen mit Punkt oder Leerzeichen am Ende: abgelehnt oder gemeldet, nie still umbenannt
* M9  Leere Ordner, die eine flache ``.ffpfs`` weglaesst, werden genannt
* M10 Die Breite eines Textes wird je Schrift nur einmal gemessen (Bibliothek)
"""
from __future__ import annotations

import json
import logging
import os
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest import mock

PROJEKT = Path(__file__).resolve().parent.parent
for _pfad in (PROJEKT, PROJEKT / "MkPFS-1.1.0"):
    if str(_pfad) not in sys.path:
        sys.path.insert(0, str(_pfad))

import pruefumgebung                                        # noqa: E402,F401
from ps5_validator.utils import ampr_assetpakete as aap      # noqa: E402
from ps5_validator.utils import bibliothek as bib            # noqa: E402
from ps5_validator.utils import bibliothek_raster as raster  # noqa: E402
from ps5_validator.utils import exfat_werkzeuge as ew        # noqa: E402
from ps5_validator.utils import forge_cli                    # noqa: E402
from ps5_validator.utils import ps5_backport as bp           # noqa: E402
from ps5_validator.utils import ps5_pkg_werkzeug as wz       # noqa: E402
from ps5_validator.utils import temp_instanzen as ti         # noqa: E402
from ps5_validator.utils import ufs2_dateisystem as ufs2     # noqa: E402
from ps5_validator.utils import vorabpruefung as vp          # noqa: E402
from ps5_validator.utils.protokolldatei import Protokolldatei  # noqa: E402

WINDOWS = sys.platform == "win32"


class _MitOrdner(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory(prefix="gp9_mod_", ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.t = Path(tmp.name)


# ------------------------------------------------------------------------------------------------------------- M1
class ArbeitsmarkeTests(_MitOrdner):

    _KIND = ("import os, sys\nsys.path.insert(0, sys.argv[1])\n"
             "from ps5_validator.utils import temp_instanzen as ti\n"
             "print(ti.arbeit_melden(sys.argv[2], True), flush=True)\n"
             "for zeile in sys.stdin:\n"
             "    if zeile.strip() == 'fertig':\n"
             "        print(ti.arbeit_melden(sys.argv[2], False), flush=True)\n"
             "    else:\n        os._exit(3)\n")

    def _zweites_fenster(self) -> subprocess.Popen:
        kind = subprocess.Popen([sys.executable, "-c", self._KIND, str(PROJEKT), str(self.t)], stdin=subprocess.PIPE,
                                stdout=subprocess.PIPE, text=True, **({"creationflags": 0x08000000} if WINDOWS else {}))
        self.addCleanup(kind.stdout.close)
        self.addCleanup(kind.wait, 20)
        self.addCleanup(kind.stdin.close)
        self.assertEqual("True", kind.stdout.readline().strip())
        return kind

    def test_die_arbeit_eines_zweiten_fensters_ist_zu_sehen_bis_es_fertig_ist(self) -> None:
        kind = self._zweites_fenster()
        self.assertTrue(ti.fremde_arbeit(str(self.t)))
        kind.stdin.write("fertig\n")
        kind.stdin.flush()
        self.assertEqual("True", kind.stdout.readline().strip())
        self.assertFalse(ti.fremde_arbeit(str(self.t)))
        self.assertEqual([], os.listdir(self.t))

    def test_nach_einem_absturz_bleibt_keine_arbeit_stehen(self) -> None:
        kind = self._zweites_fenster()
        kind.stdin.write("absturz\n")                      # os._exit: ohne abmelden
        kind.stdin.flush()
        kind.wait(20)
        self.assertEqual(1, len(os.listdir(self.t)), "Der Eintrag des toten Fensters liegt noch da.")
        self.assertFalse(ti.fremde_arbeit(str(self.t)), "Der Rechner ginge nie mehr aus.")
        self.assertEqual([], os.listdir(self.t))

    def test_die_eigene_arbeit_zaehlt_nicht_und_verschwindet_beim_beenden(self) -> None:
        self.assertTrue(ti.arbeit_melden(str(self.t), True))
        self.assertEqual(1, len(os.listdir(self.t)))
        self.assertFalse(ti.fremde_arbeit(str(self.t)))
        ti.abmelden()
        self.assertEqual([], os.listdir(self.t))

    def test_ohne_ordner_oder_schreibrecht_kommt_kein_fehler(self) -> None:
        self.assertFalse(ti.arbeit_melden("", True))
        self.assertFalse(ti.arbeit_melden(str(self.t / "gibt es nicht"), True))
        self.assertFalse(ti.fremde_arbeit(str(self.t / "gibt es nicht")))


# ------------------------------------------------------------------------------------------------------------- M2
class BildspeicherTests(_MitOrdner):

    def _spiel(self, name: str) -> str:
        pfad = self.t / name
        pfad.write_bytes(name.encode())
        return str(pfad)

    def _index(self) -> dict:
        return json.loads((self.t / "speicher" / "index.json").read_text(encoding="utf-8"))

    def test_zwei_fenster_behalten_die_eintraege_des_anderen(self) -> None:
        a, b, c = (self._spiel(n) for n in ("a.ffpfsc", "b.ffpfsc", "c.ffpfsc"))
        eins, zwei = bib.Bildspeicher(str(self.t / "speicher")), bib.Bildspeicher(str(self.t / "speicher"))
        self.assertEqual("", eins.lesen(a))                 # beide haben die (leere) Datei gelesen
        self.assertEqual("", zwei.lesen(b))
        eins.scan_schreiben(a, {"title": "Alpha", "title_id": "PPSA00001"})
        zwei.scan_schreiben(b, {"title": "Beta", "title_id": "PPSA00002"})
        eins.scan_schreiben(c, {"title": "Gamma", "title_id": "PPSA00003"})
        frisch = bib.Bildspeicher(str(self.t / "speicher"))
        self.assertEqual(["Alpha", "Beta", "Gamma"], [(frisch.scan_lesen(p) or {}).get("title") for p in (a, b, c)])

    def test_was_hier_wegkam_holt_die_datei_des_anderen_nicht_zurueck(self) -> None:
        a, b = self._spiel("a.ffpfsc"), self._spiel("b.ffpfsc")
        eins, zwei = bib.Bildspeicher(str(self.t / "speicher")), bib.Bildspeicher(str(self.t / "speicher"))
        eins.scan_schreiben(a, {"title": "Alpha", "title_id": "PPSA00001"})
        zwei.scan_schreiben(b, {"title": "Beta", "title_id": "PPSA00002"})       # zwei kennt auch a
        alt = eins.schluessel(a)
        os.replace(a, self.t / "neu.ffpfsc")
        self.assertTrue(eins.umziehen(alt, str(self.t / "neu.ffpfsc")))
        self.assertNotIn(alt, self._index())
        self.assertEqual(2, len(self._index()))


# ------------------------------------------------------------------------------------------------------------- M3
class ProtokolldateiTests(_MitOrdner):

    def _schreiber(self, klasse=Protokolldatei) -> "tuple[logging.Logger, logging.Handler]":
        h = klasse(str(self.t / "p.log"), maxBytes=2000, backupCount=2, encoding="utf-8")
        h.setFormatter(logging.Formatter("%(message)s"))
        h.handleError = lambda _satz: self.fehler.append(1)         # sonst druckt logging in die Testausgabe
        self.addCleanup(h.close)
        log = logging.Logger("gp9")
        log.addHandler(h)
        return log, h

    def setUp(self) -> None:
        super().setUp()
        self.fehler: list = []

    def _zeilen(self) -> list[str]:
        return [z for p in self.t.glob("p.log*") for z in p.read_text(encoding="utf-8").splitlines()]

    def test_haelt_ein_anderes_fenster_die_datei_offen_geht_keine_zeile_verloren(self) -> None:
        log, _h = self._schreiber()
        log.info("erste")
        with open(self.t / "p.log", encoding="utf-8"):              # unter Windows laesst sie sich so nicht umbenennen
            for i in range(200):
                log.info("zeile %04d %s", i, "x" * 30)
        self.assertEqual([], self.fehler)
        if WINDOWS:
            self.assertEqual(201, len(self._zeilen()))
            self.assertEqual(["p.log"], sorted(p.name for p in self.t.iterdir()))

    def test_danach_wird_wieder_umgerollt(self) -> None:
        log, _h = self._schreiber()
        with open(self.t / "p.log", encoding="utf-8"):
            for i in range(100):
                log.info("zeile %04d %s", i, "x" * 30)
        for i in range(100, 160):
            log.info("zeile %04d %s", i, "x" * 30)
        self.assertEqual(["p.log", "p.log.1", "p.log.2"], sorted(p.name for p in self.t.iterdir()))
        self.assertLessEqual(os.path.getsize(self.t / "p.log"), 2000)
        self.assertIn("zeile 0159 " + "x" * 30, self._zeilen())
        self.assertEqual([], self.fehler)


# ------------------------------------------------------------------------------------------------------------- M4
class ForgeBeendetTests(_MitOrdner):

    def _fehler(self, rc: int, ausgabe: str) -> str:
        def laufen(_werkzeug, _argumente, zeile=None, **_k):
            for z in ausgabe.splitlines():
                if zeile:
                    zeile(z)
            return rc, ausgabe
        with mock.patch.object(forge_cli.wz, "laufen", side_effect=laufen), self.assertRaises(wz.Fehler) as gefangen:
            forge_cli._ausfuehren("forge", ["convert"], str(self.t / "x"), zeile=None, fortschritt=None, abbruch=None, popen_extra=None)
        return str(gefangen.exception)

    def test_ohne_fehlersatz_steht_da_dass_forge_beendet_wurde(self) -> None:
        text = self._fehler(3221225477, "reading source\nwriting block 12\n")
        self.assertIn("unerwartet beendet", text)
        self.assertIn("3221225477", text)
        self.assertIn("writing block 12", text)

    def test_ganz_ohne_ausgabe_ebenso(self) -> None:
        text = self._fehler(1, "")
        self.assertIn("unerwartet beendet", text)
        self.assertNotIn(forge_cli.EIGENE_SAETZE["ohne_text"], text)

    def test_ein_fehlersatz_von_forge_bleibt_wie_er_ist(self) -> None:
        text = self._fehler(1, "reading source\nps5-dump-forge: no space left on device\n")
        self.assertNotIn("unerwartet beendet", text)
        self.assertIn("no space left on device", text)

    def test_der_satz_wird_uebersetzt(self) -> None:
        from ps5_validator.utils import i18n                                                     # noqa: PLC0415
        text = forge_cli.EIGENE_SAETZE["beendet"].format(rc=5, zeilen="abc")
        eintrag = i18n.STRINGS["ps5pkg.forge_beendet"]
        for sprache in ("de", "en", "es", "it", "fr"):
            with self.subTest(sprache=sprache):
                def t(schluessel, _s=sprache, **w):
                    return i18n.STRINGS[schluessel][_s].format(**w)
                self.assertEqual(eintrag[sprache].format(rc=5, zeilen="abc"), forge_cli._eigener_satz(text, t))


# ------------------------------------------------------------------------------------------------------------- M5
class BackportTests(_MitOrdner):

    def test_ein_nicht_lesbarer_unterordner_wirft_wenn_danach_herabgesetzt_wird(self) -> None:
        (self.t / "zu").mkdir()
        (self.t / "eboot.bin").write_bytes(b"\x7fELF" + b"\0" * 60)
        echt = os.scandir
        gesperrt = {"name": "zu"}

        def scandir(pfad="."):
            if os.path.basename(str(pfad)) == gesperrt["name"]:
                raise PermissionError(13, "Zugriff verweigert", str(pfad))
            return echt(pfad)

        with mock.patch.object(os, "scandir", scandir):
            self.assertEqual(["eboot.bin"], [os.path.basename(p) for p in bp.kandidaten(str(self.t))])
            with self.assertRaises(PermissionError):
                bp.kandidaten(str(self.t), streng=True)
            # Der Backport-Ordner setzt dieselben Programme herab: Bis zur Gegenpruefung fehlten sie dort still.
            ziel = str(self.t.parent / (self.t.name + "_neu"))
            with mock.patch.object(bp, "backport_plattform", lambda _o: types.SimpleNamespace(erlaubt=True)), \
                    self.assertRaises(PermissionError):
                bp.backport_ordner_bauen(str(self.t), "", "PPSA01234", 7, "", ziel_ordner=ziel)
            self.assertFalse(os.path.exists(ziel))
        with mock.patch.object(os, "scandir", scandir):
            (self.t / "zu").rename(self.t / "System Volume Information")
            gesperrt["name"] = "System Volume Information"
            self.assertEqual(["eboot.bin"], [os.path.basename(p) for p in bp.kandidaten(str(self.t), streng=True)],
                             "Ein Spiel in der Wurzel eines NTFS-Laufwerks: der Systemordner gehoert nicht dazu.")
        (self.t / "$RECYCLE.BIN" / "S-1-5-21").mkdir(parents=True)
        (self.t / "$RECYCLE.BIN" / "S-1-5-21" / "alt.prx").write_bytes(b"\x7fELF" + b"\0" * 60)
        self.assertEqual(["eboot.bin"], [os.path.basename(p) for p in bp.kandidaten(str(self.t))], "Geloeschtes im Papierkorb bleibt liegen.")

    def test_eine_halb_kopierte_bibliothek_bleibt_nicht_liegen_und_wird_genannt(self) -> None:
        (self.t / "fw").mkdir()
        quelle = self.t / "fw" / "libSceX.sprx"
        quelle.write_bytes(b"x" * 100_000)
        ziel = self.t / "fakelib"
        echt = shutil.copy2

        def voll(von, nach, *_a, **_k):
            Path(nach).write_bytes(Path(von).read_bytes()[:1000])
            raise OSError(28, "No space left on device")

        def lauf(kopieren) -> dict:
            with mock.patch.object(bp, "fehlende_libs_ermitteln", return_value=[("libSceX", str(quelle))]), \
                    mock.patch.object(shutil, "copy2", side_effect=kopieren):
                return bp.fakelibs_aus_firmware_kopieren([], [], str(self.t / "fw"), str(ziel))

        erg = lauf(voll)
        self.assertEqual((0, 0, []), (erg["kopiert"], erg["uebersprungen"], erg["dateien"]))
        self.assertEqual(["libSceX.sprx"], [name for name, _grund in erg["fehler"]])
        self.assertEqual([], os.listdir(ziel))
        erg = lauf(echt)
        self.assertEqual((1, []), (erg["kopiert"], erg["fehler"]), "Der naechste Lauf liesse die halbe Datei stehen.")
        self.assertEqual(quelle.read_bytes(), (ziel / "libSceX.sprx").read_bytes())


# ------------------------------------------------------------------------------------------------------------- M7
class LeereDateiTests(_MitOrdner):

    def test_was_sich_nicht_anlegen_laesst_steht_im_protokoll(self) -> None:
        (self.t / "zu").write_bytes(b"eine Datei, wo ein Ordner stehen muesste")
        gemeldet: list = []
        zeilen = [{"packed": True, "logical_size": 0, "path": "zu/leer.txt"}, {"packed": True, "logical_size": 0, "path": "da/leer.txt"}]
        n = aap.leere_dateien_zurueckschreiben(zeilen, str(self.t), gemeldet.append, lambda s, **w: s + "|" + str(w.get("name", "")))
        self.assertEqual(1, n)
        self.assertTrue((self.t / "da" / "leer.txt").is_file())
        self.assertIn("ampr_pack.leere_fehlt|zu/leer.txt", [z.replace("\\", "/") for z in gemeldet])


# ------------------------------------------------------------------------------------------------------------- M6
class PackprofilTests(_MitOrdner):

    def _umbenennen(self) -> dict:
        alt = self.t / "alt.ffpfsc"
        alt.write_bytes(b"x")
        Path(str(alt) + bib.PROFIL_ANHANG).write_text("alt", encoding="utf-8")
        plan = bib.umbenennen_planen([{"path": str(alt), "kind": "ffpfsc", "size": 1,
                                       "meta": {"title": "Elden Ring", "title_id": "PPSA04610"}}], "kennung")
        self.neu = plan[0]["neu"]
        if self.vorhanden:
            Path(self.neu + bib.PROFIL_ANHANG).write_text("fremd", encoding="utf-8")
        return bib.umbenennen_ausfuehren(plan, str(self.t / "protokolle"))

    def test_liegt_am_ziel_schon_eins_bleibt_es_zurueck_und_wird_genannt(self) -> None:
        self.vorhanden = True
        erg = self._umbenennen()
        self.assertEqual(1, len(erg["erledigt"]))
        self.assertEqual([(str(self.t / "alt.ffpfsc") + bib.PROFIL_ANHANG, bib.ZIEL_VORHANDEN)], erg["profile_bleiben"])
        self.assertEqual("fremd", Path(self.neu + bib.PROFIL_ANHANG).read_text(encoding="utf-8"))

    def test_sonst_zieht_es_still_mit_um(self) -> None:
        self.vorhanden = False
        erg = self._umbenennen()
        self.assertEqual([], erg["profile_bleiben"])
        self.assertEqual("alt", Path(self.neu + bib.PROFIL_ANHANG).read_text(encoding="utf-8"))


# ------------------------------------------------------------------------------------------------------------- M8
class NamenTests(_MitOrdner):

    NAMEN = ["eboot.bin", "data./a.bin", "sound /b.bin", "readme.", "ok/.hidden", "a b/c d.txt"]

    def test_welche_namen_windows_kuerzt(self) -> None:
        self.assertEqual(["data./a.bin", "sound /b.bin", "readme."], ufs2.namen_die_windows_kuerzt(self.NAMEN, windows=True))
        self.assertEqual([], ufs2.namen_die_windows_kuerzt(self.NAMEN, windows=False))

    def test_ein_exfat_abbild_mit_solchen_namen_wird_vorher_abgelehnt(self) -> None:
        with mock.patch.object(ew, "mkpfs_eltern_suchen", return_value="x"), mock.patch.object(ew, "abbild_pfade", return_value=self.NAMEN), \
                mock.patch.object(ufs2, "unter_windows", return_value=True), \
                mock.patch.object(ew, "_mkpfs_ausfuehren") as entpackt:
            ok, text = ew.exfat_entpacken([], "a.exfat", str(self.t / "z"), lambda _z: None, None)
        entpackt.assert_not_called()
        self.assertFalse(ok)
        self.assertIn("readme.", text)
        self.assertIn("3", text)

    @unittest.skipUnless(WINDOWS, "nur Windows laesst das Zeichen fallen")
    def test_mkpfs_schreibt_eine_solche_datei_nicht_umbenannt(self) -> None:
        from mkpfs import pfs                                                                  # noqa: PLC0415
        for name in ("readme.", "data./a.bin", "a "):
            with self.subTest(name=name), self.assertRaises(ValueError):
                pfs._extract_target(self.t, name)
        self.assertEqual(self.t / "a" / ".hidden", pfs._extract_target(self.t, "a/.hidden"))


# ------------------------------------------------------------------------------------------------------------- M9
class LeereOrdnerTests(unittest.TestCase):

    def test_nur_ordner_in_denen_auch_tiefer_nichts_liegt(self) -> None:
        dateien = ["eboot.bin", "data/a/b/c.bin", "sce_sys/param.json"]
        ordner = ["data", "data/a", "data/a/b", "sce_sys", "leer", "tief", "tief/leer", ""]
        self.assertEqual(["leer", "tief", "tief/leer"], vp.leere_ordner(dateien, ordner))
        self.assertEqual([], vp.leere_ordner(dateien, ["data", "data/a", "sce_sys"]))


# ------------------------------------------------------------------------------------------------------------- M10
class MessenTests(unittest.TestCase):

    def test_je_schrift_und_text_nur_einmal(self) -> None:
        z = raster.Zeichner.__new__(raster.Zeichner)
        z._breiten = {}
        gemessen: list = []

        def schrift(rolle):
            s = mock.Mock()
            s.measure = lambda text: gemessen.append((rolle, text)) or len(text) * 7
            return s
        z.schrift = schrift
        for _ in range(3):
            self.assertEqual(35, z.messen("titel", "Alpha"))
            self.assertEqual(35, z.messen("klein", "Alpha"))
        self.assertEqual([("titel", "Alpha"), ("klein", "Alpha")], gemessen)

    def test_nach_einem_wechsel_der_anzeige_wird_neu_gemessen(self) -> None:
        z = raster.Zeichner.__new__(raster.Zeichner)
        z._breiten = {("titel", "Alpha"): 35}
        z.leeren = z.poster_leeren = lambda: None
        z.neu_messen()
        self.assertEqual({}, z._breiten)


if __name__ == "__main__":
    unittest.main()
