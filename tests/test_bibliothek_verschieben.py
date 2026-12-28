# -*- coding: utf-8 -*-
"""bibliothek_verschieben: ein Spiel am Rechner in einen anderen Ordner verschieben - mit echten Dateien.

Zugesagt ist: Ueberschrieben wird nie; auf ein anderes Laufwerk wird kopiert, die Kopie geprueft und erst danach das
Original geloescht; bei Abbruch, Fehler oder veraenderter Quelle bleibt das Original, wie es ist, und am Ziel nichts liegen.
Das Fenster dazu prueft ``test_bibliothek_app_knoepfe.py``.
"""
from __future__ import annotations

import errno
import os
import shutil
import stat
import string
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

PROJEKT = Path(__file__).resolve().parent.parent
if str(PROJEKT) not in sys.path:
    sys.path.insert(0, str(PROJEKT))

from ps5_validator.utils import betriebsdiagnose, bibliothek            # noqa: E402
from ps5_validator.utils import bibliothek_verschieben as bv            # noqa: E402

DATEIEN = {"eboot.bin": b"\x7fELF" + b"E" * 3000, "sce_sys/param.json": b'{"titleId": "PPSA01234"}',
           "data/tief/x.bin": bytes(range(256)) * 40, "leer.bin": b""}


class _Ordner(unittest.TestCase):
    def setUp(self) -> None:
        self.wurzel = os.path.realpath(tempfile.mkdtemp(prefix="ps5conv_bv_"))
        self.addCleanup(shutil.rmtree, self.wurzel, True)
        self.von, self.nach = os.path.join(self.wurzel, "von"), os.path.join(self.wurzel, "nach")
        self.spiel, self.ziel = os.path.join(self.von, "PPSA01234"), os.path.join(self.nach, "PPSA01234")
        os.makedirs(self.nach)
        os.makedirs(os.path.join(self.spiel, "leerer_ordner"))
        for name, inhalt in DATEIEN.items():
            pfad = os.path.join(self.spiel, *name.split("/"))
            os.makedirs(os.path.dirname(pfad), exist_ok=True)
            with open(pfad, "wb") as f:
                f.write(inhalt)
            os.utime(pfad, ns=(1_700_000_000_000_000_000, 1_700_000_000_000_000_000))

    def _inhalt(self, wurzel: str) -> dict:
        gefunden = {}
        for ordner, _u, namen in os.walk(wurzel):
            for name in namen:
                pfad = os.path.join(ordner, name)
                with open(pfad, "rb") as f:
                    gefunden[os.path.relpath(pfad, wurzel).replace(os.sep, "/")] = f.read()
        return gefunden

    def _ablehnung(self, tun, *a, **k) -> str:
        with self.assertRaises(bv.Fehler) as lage:
            tun(*a, **k)
        self.assertNotIn("{", str(lage.exception))
        return lage.exception.kennung

    def _original_ist_ganz(self) -> None:
        self.assertEqual(DATEIEN, self._inhalt(self.spiel))
        self.assertTrue(os.path.isdir(os.path.join(self.spiel, "leerer_ordner")))
        self.assertEqual([], os.listdir(self.nach), "Am Ziel blieb etwas liegen.")
        self.assertEqual(["PPSA01234"], os.listdir(self.von))


class ZielTests(_Ordner):
    def test_das_ziel_traegt_den_namen_des_spiels(self) -> None:
        self.assertEqual(self.ziel, bv.ziel_pruefen(self.spiel, self.nach))

    def test_was_nicht_geht(self) -> None:
        os.makedirs(self.ziel)
        drin = os.path.join(self.spiel, "data")
        for quelle, ziel, kennung in ((os.path.join(self.von, "weg"), self.nach, "quelle_fehlt"),
                                      (self.spiel, os.path.join(self.wurzel, "gibt_es_nicht"), "ziel_fehlt"),
                                      (self.spiel, self.von, "schon_dort"),
                                      (self.spiel, self.spiel, "ziel_in_quelle"),
                                      (self.spiel, drin, "ziel_in_quelle"),
                                      (self.spiel, self.nach, "ziel_gibt_es"),
                                      (os.path.expanduser("~"), self.nach, "geschuetzt"),
                                      (os.path.splitdrive(self.wurzel)[0] + os.sep, self.nach, "geschuetzt")):
            with self.subTest(kennung=kennung, quelle=quelle):
                self.assertEqual(kennung, self._ablehnung(bv.ziel_pruefen, quelle, ziel))
        self.assertEqual("in_gebrauch", self._ablehnung(
            bv.ziel_pruefen, self.spiel, self.von, in_gebrauch=lambda p: p == self.spiel))

    def test_ein_teil_eines_pakets_bleibt_liegen(self) -> None:
        teil = os.path.join(self.von, "Spiel_1.pkg")
        for name in ("Spiel_0.pkg", "Spiel_1.pkg"):
            with open(os.path.join(self.von, name), "wb") as f:
                f.write(b"x")
        if not bibliothek.ist_teilpaket(teil):
            self.skipTest("Diese Benennung gilt nicht als Teilpaket.")
        self.assertEqual("teilpaket", self._ablehnung(bv.ziel_pruefen, teil, self.nach))

    def test_eine_verknuepfung_wird_nicht_verschoben(self) -> None:
        verweis = os.path.join(self.von, "verweis")
        try:
            os.symlink(self.spiel, verweis, target_is_directory=True)
        except OSError:
            self.skipTest("Verknuepfungen anlegen ist hier nicht erlaubt.")
        self.assertEqual("verknuepfung", self._ablehnung(bv.ziel_pruefen, verweis, self.nach))
        drin = os.path.join(self.spiel, "verweis")
        os.symlink(self.nach, drin, target_is_directory=True)
        self.assertEqual("verknuepfung_drin", self._ablehnung(bv.messen, self.spiel))


class MessenTests(_Ordner):
    def test_zaehlt_dateien_ordner_und_bytes(self) -> None:
        gemeldet: list = []
        b = bv.messen(self.spiel, melden=lambda *a: gemeldet.append(a))
        self.assertEqual(sorted(n.replace("/", os.sep) for n in DATEIEN), sorted(n for n, _g, _z in b.dateien))
        self.assertEqual(sum(map(len, DATEIEN.values())), b.bytes)
        self.assertIn("leerer_ordner", b.ordner)
        self.assertEqual((len(DATEIEN), b.bytes), gemeldet[-1])
        eins = bv.messen(os.path.join(self.spiel, "eboot.bin"))
        self.assertEqual(([""], 3004), ([n for n, _g, _z in eins.dateien], eins.bytes))
        with self.assertRaises(bv.Abgebrochen):
            bv.messen(self.spiel, abbruch=lambda: True)

    def test_platz_und_fat32(self) -> None:
        klein = bv.Bestand([("a.bin", 10, 0)], [], 10)
        gross = bv.Bestand([("spiel/gross.bin", bv.FAT32_GRENZE + 1, 0)], [], bv.FAT32_GRENZE + 1)
        with mock.patch.object(bv.shutil, "disk_usage", return_value=mock.Mock(free=2 ** 40)):
            for system in ("NTFS", "exFAT", ""):
                bv.platz_pruefen(gross, self.nach, dateisystem=system)
            bv.platz_pruefen(klein, self.nach, dateisystem="FAT32")
            self.assertEqual("fat32", self._ablehnung(bv.platz_pruefen, gross, self.nach, dateisystem="fat32"))
        with mock.patch.object(bv.shutil, "disk_usage", return_value=mock.Mock(free=4000)):
            self.assertEqual("platz", self._ablehnung(bv.platz_pruefen, klein, self.nach))
        with mock.patch.object(bv.shutil, "disk_usage", side_effect=OSError("weg")):
            bv.platz_pruefen(gross, self.nach)              # nicht lesbar ist kein "zu wenig"


class UmbenennenTests(_Ordner):
    def test_derselbe_datentraeger(self) -> None:
        self.assertTrue(bv.gleicher_datentraeger(self.spiel, self.nach))
        self.assertFalse(bv.gleicher_datentraeger(self.spiel, os.path.join(self.wurzel, "fehlt")))
        self.assertTrue(bv.umbenennen(self.spiel, self.ziel))
        self.assertEqual(DATEIEN, self._inhalt(self.ziel))
        self.assertFalse(os.path.exists(self.spiel))

    def test_doch_ein_anderer_datentraeger(self) -> None:
        with mock.patch.object(bv.os, "rename", side_effect=OSError(errno.EXDEV, "anderes Laufwerk")):
            self.assertFalse(bv.umbenennen(self.spiel, self.ziel))
        with mock.patch.object(bv.os, "rename", side_effect=OSError(errno.EACCES, "gesperrt")), \
                self.assertRaises(OSError):
            bv.umbenennen(self.spiel, self.ziel)
        self._original_ist_ganz()

    def test_ueberschreibt_nicht(self) -> None:
        os.makedirs(self.ziel)
        self.assertEqual("ziel_gibt_es", self._ablehnung(bv.umbenennen, self.spiel, self.ziel))
        self.assertEqual([], os.listdir(self.ziel))


class KopieTests(_Ordner):
    def _los(self, **k) -> "bv.Ergebnis":
        return bv.durch_kopie(self.spiel, self.ziel, bv.messen(self.spiel), **k)

    def test_ein_ordner_zieht_ganz_um(self) -> None:
        gesehen: list = []
        ergebnis = self._los(fortschritt=lambda *a: gesehen.append(a))
        self.assertEqual(bv.Ergebnis(self.ziel), ergebnis)
        self.assertEqual(DATEIEN, self._inhalt(self.ziel))
        self.assertTrue(os.path.isdir(os.path.join(self.ziel, "leerer_ordner")))
        self.assertEqual(1_700_000_000, int(os.stat(os.path.join(self.ziel, "eboot.bin")).st_mtime))
        self.assertEqual(([], ["PPSA01234"]), (os.listdir(self.von), os.listdir(self.nach)))
        alles = sum(map(len, DATEIEN.values()))
        self.assertEqual([bv.KOPIEREN, bv.PRUEFEN, bv.LOESCHEN], list(dict.fromkeys(a[0] for a in gesehen)))
        for abschnitt in (bv.KOPIEREN, bv.PRUEFEN):
            letzter = [a for a in gesehen if a[0] == abschnitt][-1]
            self.assertEqual((alles, len(DATEIEN)), letzter[1:3], abschnitt)

    def test_eine_einzelne_datei_zieht_um(self) -> None:
        abbild = os.path.join(self.von, "Spiel.ffpfsc")
        with open(abbild, "wb") as f:
            f.write(b"A" * 9000)
        ziel = os.path.join(self.nach, "Spiel.ffpfsc")
        with mock.patch.object(bv, "BLOCK", 1000):
            self.assertEqual(bv.Ergebnis(ziel), bv.durch_kopie(abbild, ziel, bv.messen(abbild)))
        self.assertEqual({"Spiel.ffpfsc": b"A" * 9000}, self._inhalt(self.nach))
        self.assertFalse(os.path.exists(abbild))

    def test_abbruch_beim_kopieren_und_beim_pruefen(self) -> None:
        for abschnitt in (bv.KOPIEREN, bv.PRUEFEN):
            with self.subTest(abschnitt=abschnitt):
                lage = {"stop": False}

                def _stand(wo, _bytes, dateien, _name, _soll=abschnitt, _lage=lage):
                    _lage["stop"] = _lage["stop"] or (wo == _soll and dateien >= 1)

                with self.assertRaises(bv.Abgebrochen):
                    self._los(abbruch=lambda _l=lage: _l["stop"], fortschritt=_stand)
                self._original_ist_ganz()

    def test_eine_fehlerhafte_kopie_faellt_auf(self) -> None:
        """Was am Ziel ankommt, wird zurueckgelesen - ein umgekipptes Byte darf das Original nicht kosten."""
        def _stoeren(wo, _bytes, dateien, _name):
            if wo == bv.KOPIEREN and dateien == len(DATEIEN):
                zwischen = os.path.join(self.nach, os.listdir(self.nach)[0], "eboot.bin")
                with open(zwischen, "r+b") as f:
                    f.seek(100)
                    f.write(b"\x00")

        self.assertEqual("abweichung", self._ablehnung(self._los, fortschritt=_stoeren))
        self._original_ist_ganz()

    def test_eine_veraenderte_quelle_bleibt_liegen(self) -> None:
        neu = os.path.join(self.spiel, "dazu.bin")

        def _dazu(wo, _bytes, dateien, _name):
            if wo == bv.PRUEFEN and dateien == 1 and not os.path.exists(neu):
                with open(neu, "wb") as f:
                    f.write(b"kam waehrend des Kopierens")

        self.assertEqual("geaendert", self._ablehnung(self._los, fortschritt=_dazu))
        self.assertTrue(os.path.isfile(neu))
        self.assertEqual([], os.listdir(self.nach))
        # Eine Datei, die seit dem Zaehlen kuerzer wurde.
        bestand = bv.messen(self.spiel)
        with open(neu, "wb") as f:
            f.write(b"x")
        self.assertEqual("geaendert", self._ablehnung(bv.durch_kopie, self.spiel, self.ziel, bestand))
        self.assertEqual([], os.listdir(self.nach))

    def test_was_waehrend_der_rueckfrage_dazukam_geht_nicht_verloren(self) -> None:
        """Gezaehlt wird vor der Rueckfrage, und die steht beliebig lange offen (Gegenpruefung 25.12.2026: Die Datei war weg)."""
        bestand = bv.messen(self.spiel)
        neu = os.path.join(self.spiel, "spielstand.bin")
        with open(neu, "wb") as f:
            f.write(b"inzwischen gekommen")
        self.assertEqual("geaendert", self._ablehnung(bv.durch_kopie, self.spiel, self.ziel, bestand))
        self.assertTrue(os.path.isfile(neu))
        self.assertEqual([], os.listdir(self.nach))

    def test_eine_gleich_grosse_aeltere_datei_faellt_auf(self) -> None:
        """Anzahl, Bytesumme und juengste Zeit bleiben gleich - nur der Vergleich Datei fuer Datei bemerkt den Tausch."""
        eboot = os.path.join(self.spiel, "eboot.bin")
        gepatcht = b"\x7fELF" + b"P" * 3000

        def _tauschen(wo, _bytes, dateien, _name):
            if wo == bv.PRUEFEN and dateien == len(DATEIEN):
                with open(eboot, "wb") as f:
                    f.write(gepatcht)
                os.utime(eboot, ns=(1_600_000_000_000_000_000, 1_600_000_000_000_000_000))

        self.assertEqual("geaendert", self._ablehnung(self._los, fortschritt=_tauschen))
        self.assertEqual(gepatcht, self._inhalt(self.spiel)["eboot.bin"])
        self.assertEqual([], os.listdir(self.nach))

    def test_aendert_sich_das_original_im_letzten_augenblick_bleibt_es(self) -> None:
        """Nach dem Umbenennen der Kopie, vor dem Loeschen: Der letzte Blick gilt dem beiseite gelegten Original."""
        echt = os.rename

        def _dazwischen(a, b):
            if bibliothek.ZWISCHENNAME_ALT in b:
                with open(os.path.join(a, "dazu.bin"), "wb") as f:
                    f.write(b"x")
            return echt(a, b)

        with mock.patch.object(bv.os, "rename", _dazwischen):
            ergebnis = self._los()
        self.assertEqual((self.ziel, self.spiel, "geaendert"), (ergebnis.ziel, ergebnis.rest, ergebnis.kennung))
        self.assertEqual({**DATEIEN, "dazu.bin": b"x"}, self._inhalt(self.spiel))
        self.assertEqual(["PPSA01234"], os.listdir(self.von), "Das Original hat seinen Namen wieder.")
        self.assertEqual(DATEIEN, self._inhalt(self.ziel))

    def _alte_ablage_unlesbar(self, *, auch_festgehalten: bool = False):
        """Nach dem Umbenennen ist das Original nicht mehr lesbar (Laufwerk weg) - auf Wunsch auch nicht mehr zurueckzubenennen."""
        echt_messen, echt_rename = bv.messen, os.rename

        def _messen(pfad, **k):
            if bibliothek.ZWISCHENNAME_ALT in pfad:
                raise OSError("Laufwerk weg")
            return echt_messen(pfad, **k)

        def _rename(a, b):
            if auch_festgehalten and bibliothek.ZWISCHENNAME_ALT in a:
                raise PermissionError(13, "gesperrt")
            return echt_rename(a, b)

        with mock.patch.object(bv, "messen", _messen), mock.patch.object(bv.os, "rename", _rename):
            return self._los()

    def test_laesst_sich_das_original_nicht_nachpruefen_bleibt_es(self) -> None:
        ergebnis = self._alte_ablage_unlesbar()
        self.assertEqual((self.ziel, self.spiel, "geaendert"), (ergebnis.ziel, ergebnis.rest, ergebnis.kennung))
        self.assertEqual(DATEIEN, self._inhalt(self.spiel))

    def test_bekommt_das_original_seinen_namen_nicht_zurueck_wird_sein_ort_genannt(self) -> None:
        ergebnis = self._alte_ablage_unlesbar(auch_festgehalten=True)
        self.assertIn(bibliothek.ZWISCHENNAME_ALT, ergebnis.rest)
        self.assertEqual(DATEIEN, self._inhalt(ergebnis.rest))

    def test_ein_packprofil_das_nicht_mitkommt_wird_genannt_und_liegt_nicht_halb_am_ziel(self) -> None:
        profil = self.spiel + bibliothek.PROFIL_ANHANG
        Path(profil).write_text("x = 1\n", encoding="utf-8")

        def _voll(_quelle, neu):
            Path(neu).write_text("x", encoding="utf-8")
            raise OSError(errno.ENOSPC, "No space left on device")

        with mock.patch.object(bv, "umbenennen", return_value=False), mock.patch.object(bv.shutil, "copy2", side_effect=_voll):
            self.assertEqual(profil, bv.beigabe_mitnehmen(self.spiel, self.ziel))
        self.assertEqual("x = 1\n", Path(profil).read_text(encoding="utf-8"))
        self.assertFalse(os.path.lexists(self.ziel + bibliothek.PROFIL_ANHANG))

    def test_abbrechen_nach_der_letzten_datei_gilt_noch(self) -> None:
        lage = {"stop": False}

        def _stand(wo, _bytes, dateien, _name):
            lage["stop"] = lage["stop"] or (wo == bv.PRUEFEN and dateien == len(DATEIEN))

        with self.assertRaises(bv.Abgebrochen):
            self._los(abbruch=lambda: lage["stop"], fortschritt=_stand)
        self._original_ist_ganz()

    def test_geprueft_wird_vom_laufwerk(self) -> None:
        """Vor dem Zuruecklesen geht der Zwischenspeicher jeder Datei weg - sonst pruefte sich der Arbeitsspeicher selbst."""
        verworfen: list = []
        echt = bv._speicher_verwerfen

        def _merken(pfad):
            verworfen.append(os.path.relpath(pfad, bv._lang(self.nach)).split(os.sep, 1)[1].replace(os.sep, "/"))
            echt(pfad)

        with mock.patch.object(bv, "_speicher_verwerfen", _merken):
            self.assertEqual("", self._los().rest)
        self.assertEqual(sorted(DATEIEN), sorted(verworfen))
        self.assertEqual(DATEIEN, self._inhalt(self.ziel))

    def test_den_zwischenspeicher_nicht_verwerfen_zu_koennen_ist_kein_fehler(self) -> None:
        bv._speicher_verwerfen(os.path.join(self.nach, "gibt es nicht"))

    @unittest.skipUnless(sys.platform == "win32", "Nur Windows verweigert das Umbenennen, solange jemand liest.")
    def test_ein_kurzer_fremder_griff_kostet_die_kopie_nicht(self) -> None:
        """Der Virenscanner sieht die frische Kopie an - bis zum 25.12.2026 war sie damit verloren."""
        echt, versuche = os.rename, []

        def _belegt(a, b):
            versuche.append(b)
            if len(versuche) in (1, 2, 4):                         # zweimal bei der Kopie, einmal beim Original
                raise PermissionError(errno.EACCES, "Wird benutzt")
            return echt(a, b)

        with mock.patch.object(bv.os, "rename", _belegt), mock.patch.object(bv.time, "sleep"):
            self.assertEqual(bv.Ergebnis(self.ziel), self._los())
        self.assertEqual(5, len(versuche))
        self.assertEqual(([], ["PPSA01234"]), (os.listdir(self.von), os.listdir(self.nach)))

    def test_eine_dauernd_festgehaltene_kopie_bleibt_und_wird_genannt(self) -> None:
        with mock.patch.object(bv.os, "rename", side_effect=PermissionError(errno.EACCES, "Wird benutzt")), \
                mock.patch.object(bv, "GEDULD_S", 0.0), self.assertRaises(bv.Fehler) as lage:
            self._los()
        self.assertEqual("kopie_fertig", lage.exception.kennung)
        kopie = lage.exception.werte["pfad"]
        self.assertEqual(DATEIEN, self._inhalt(kopie), "Fertig geprueft - das wirft niemand weg.")
        self.assertEqual(DATEIEN, self._inhalt(self.spiel))

    def test_bleibt_die_halbe_kopie_liegen_steht_ihr_ort_in_der_ausnahme(self) -> None:
        with mock.patch.object(bv, "_wegraeumen", return_value="Wird benutzt"), self.assertLogs(bv.log, "WARNING"), \
                self.assertRaises(bv.Abgebrochen) as lage:
            zaehler = iter([False] * 12)
            self._los(abbruch=lambda: next(zaehler, True))
        self.assertEqual([os.path.basename(lage.exception.rest)], os.listdir(self.nach))

    def test_die_eboot_kommt_zuletzt(self) -> None:
        """Reisst der Lauf ab, fehlt der halben Kopie die eboot.bin - so raet es auch die Betriebsdiagnose."""
        for name in ("zz.bin", "sce_module/libc.prx"):
            pfad = os.path.join(self.spiel, *name.split("/"))
            os.makedirs(os.path.dirname(pfad), exist_ok=True)
            with open(pfad, "wb"):
                pass
        namen = [d[0].replace(os.sep, "/") for d in bv.messen(self.spiel).dateien]
        self.assertEqual(["data/tief/x.bin", "leer.bin", "sce_module/libc.prx", "zz.bin", "sce_sys/param.json", "eboot.bin"], namen)

    def test_eine_unmoegliche_aenderungszeit_haelt_nichts_auf(self) -> None:
        """exFAT und FAT kennen keine Zeit vor 1980."""
        with mock.patch.object(bv.os, "utime", side_effect=OSError(errno.EINVAL, "Ungueltig")):
            self.assertEqual("", self._los().rest)
        self.assertEqual(DATEIEN, self._inhalt(self.ziel))

    def test_taucht_am_ziel_etwas_auf_wird_es_nicht_ueberschrieben(self) -> None:
        def _dazwischen(wo, _bytes, _dateien, _name):
            if wo == bv.PRUEFEN:
                os.makedirs(self.ziel, exist_ok=True)

        self.assertEqual("ziel_gibt_es", self._ablehnung(self._los, fortschritt=_dazwischen))
        self.assertEqual({}, self._inhalt(self.ziel))
        self.assertEqual(["PPSA01234"], os.listdir(self.nach), "Nur, was schon da war.")
        self.assertEqual(DATEIEN, self._inhalt(self.spiel))

    def test_ein_schreibfehler_raeumt_die_kopie_weg(self) -> None:
        echt = bv._datei_kopieren
        aufrufe: list = []

        def _voll(*a):
            aufrufe.append(a)
            if len(aufrufe) == 3:
                raise OSError(errno.ENOSPC, "Kein Platz mehr")
            return echt(*a)

        with mock.patch.object(bv, "_datei_kopieren", _voll), self.assertRaises(OSError):
            self._los()
        self._original_ist_ganz()

    def test_schreibgeschuetzte_dateien_ziehen_mit(self) -> None:
        os.chmod(os.path.join(self.spiel, "eboot.bin"), stat.S_IREAD)
        self.assertEqual("", self._los().rest)
        self.assertEqual(DATEIEN, self._inhalt(self.ziel))
        self.assertEqual([], os.listdir(self.von))

    def test_ein_festgehaltenes_original_bleibt_und_wird_genannt(self) -> None:
        echt = os.rename

        def _fest(a, b):
            if bibliothek.ZWISCHENNAME_ALT in b:
                raise OSError(errno.EACCES, "Wird benutzt")
            return echt(a, b)

        with mock.patch.object(bv.os, "rename", _fest), mock.patch.object(bv, "GEDULD_S", 0.3):
            ergebnis = self._los()
        self.assertEqual((self.ziel, self.spiel, ""), (ergebnis.ziel, ergebnis.rest, ergebnis.kennung))
        self.assertTrue(ergebnis.grund)
        self.assertEqual((DATEIEN, DATEIEN), (self._inhalt(self.spiel), self._inhalt(self.ziel)))

    def test_benutzt_inzwischen_eine_aufgabe_das_original_bleibt_es(self) -> None:
        ergebnis = self._los(in_gebrauch=lambda p: p == self.spiel)
        self.assertEqual((self.spiel, "in_gebrauch"), (ergebnis.rest, ergebnis.kennung))
        self.assertEqual((DATEIEN, DATEIEN), (self._inhalt(self.spiel), self._inhalt(self.ziel)))

    def test_lange_pfade(self) -> None:
        tief = os.path.join(self.spiel, *(["ein_recht_langer_ordnername_" + str(i) for i in range(9)]))
        os.makedirs(bv._lang(tief))
        with open(bv._lang(os.path.join(tief, "ende.bin")), "wb") as f:
            f.write(b"tief")
        relativ = os.path.relpath(tief, self.spiel)
        self.assertGreater(len(tief), 260)
        self.addCleanup(shutil.rmtree, bv._lang(self.wurzel), True)
        self.assertEqual("", self._los().rest)
        with open(bv._lang(os.path.join(self.ziel, relativ, "ende.bin")), "rb") as f:
            self.assertEqual(b"tief", f.read())
        self.assertFalse(os.path.exists(self.spiel))


class BeigabeTests(_Ordner):
    def test_das_packprofil_zieht_mit(self) -> None:
        self.assertEqual("", bv.beigabe_mitnehmen(self.spiel, self.ziel), "Ohne Profil gibt es nichts zu tun.")
        alt, neu = self.spiel + bibliothek.PROFIL_ANHANG, self.ziel + bibliothek.PROFIL_ANHANG
        for anderer in (False, True):
            with self.subTest(anderer_datentraeger=anderer):
                with open(alt, "w", encoding="utf-8") as f:
                    f.write("profil")
                with mock.patch.object(bv, "umbenennen", side_effect=(lambda *_a: False) if anderer else bv.umbenennen):
                    self.assertEqual("", bv.beigabe_mitnehmen(self.spiel, self.ziel))
                self.assertEqual((False, True), (os.path.exists(alt), os.path.exists(neu)))
                os.remove(neu)

    def test_ein_vorhandenes_profil_bleibt(self) -> None:
        for pfad, inhalt in ((self.spiel, "neu"), (self.ziel, "alt")):
            with open(pfad + bibliothek.PROFIL_ANHANG, "w", encoding="utf-8") as f:
                f.write(inhalt)
        self.assertEqual(self.spiel + bibliothek.PROFIL_ANHANG, bv.beigabe_mitnehmen(self.spiel, self.ziel))
        with open(self.ziel + bibliothek.PROFIL_ANHANG, encoding="utf-8") as f:
            self.assertEqual("alt", f.read())


class ZwischennamenTests(_Ordner):
    def test_die_bibliothek_zeigt_keine_halben_kopien(self) -> None:
        for vorsilbe in (bibliothek.ZWISCHENNAME_NEU, bibliothek.ZWISCHENNAME_ALT):
            shutil.copytree(self.spiel, os.path.join(self.von, vorsilbe + "ab12cd34"))
        gefunden = [fund["name"] for fund in bibliothek.ordner_durchsuchen(self.von)]
        self.assertEqual(["PPSA01234"], gefunden)

    def test_die_betriebsdiagnose_kennt_die_namen(self) -> None:
        quelle = Path(betriebsdiagnose.__file__).read_text(encoding="utf-8")
        for vorsilbe in (bibliothek.ZWISCHENNAME_NEU, bibliothek.ZWISCHENNAME_ALT):
            self.assertIn(vorsilbe, quelle)

    def test_jede_kennung_hat_einen_satz_mit_bekannten_platzhaltern(self) -> None:
        for kennung, satz in bv.MELDUNGEN.items():
            felder = {f for _t, f, _s, _c in string.Formatter().parse(satz) if f}
            self.assertLessEqual(felder, {"pfad", "name", "noetig", "frei"}, kennung)


if __name__ == "__main__":
    unittest.main(verbosity=2)
