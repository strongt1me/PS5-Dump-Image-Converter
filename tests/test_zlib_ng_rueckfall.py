# -*- coding: utf-8 -*-
"""Das Packwerk muss laden - und darf nicht verdeckt werden koennen.

Fehlerbericht 15.09.2026 (v1.9.22): Kein Packlauf kam mehr zustande.

    Unable to select compression backend 'zlib-ng': zlib-ng backend is not
    available (cannot import name 'zlib_ng' from 'zlib_ng'
    (...\\AppData\\Roaming\\PS5ImageConverterPro\\runtime_site_packages\\
     zlib_ng\\__init__.py))
    [WARNUNG] mkpfs beendet mit Exit-Code 2

Drei unabhaengige Defekte, jeder haette es allein verhindert:

* Der Rueckfall-Paketordner lag mit einem ``zlib_ng`` fuer Python 3.11 auf
  ``sys.path[0]`` und verdeckte die mitgelieferte Fassung - die
  Programmdatei laeuft auf 3.14.
* Die Festlegung auf ``zlib-ng`` kannte keinen Rueckfall: MkPFS nimmt
  ``--compression-backend`` woertlich und gibt Rueckgabewert 2 zurueck.
* Die Pruefung, die das haette melden koennen, stand hinter einem
  ``return True`` und lief nie mit.
"""
from __future__ import annotations

import importlib
import importlib.util as _ilu
import os
import shutil
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

os.environ.setdefault(
    "PS5CONV_KONFIGORDNER", tempfile.mkdtemp(prefix="zlibng_kfg_"))

from ps5_validator.utils import werkzeuge_bereitstellen as wb  # noqa: E402

HAUPTDATEI = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                          "PS5ImageConverter_Pro_FINAL_revised.py")


def _lauf(praefix: str, *, erhoeht: bool = False, **zusatz):
    """Ruft laufzeitpakete_sicherstellen mit einem frischen Konfigordner.

    ``erhoeht`` stellt nach, ob der Prozess Adminrechte hat - sonst hinge das Ergebnis davon ab, ob die Testreihe gerade
    erhoeht laeuft (der Volllauf vor einem Release tut das).
    """
    kfg = _ordner(praefix)
    with mock.patch.object(wb, "ist_administrator", return_value=erhoeht):
        ok = wb.laufzeitpakete_sicherstellen(
            kfg,
            pip_kommando=lambda *a, **k: ["pip"],
            prozess_starten=lambda *a, **k: (0, ""),
            **zusatz)
    return kfg, ok


#: Jeder Einstellungsordner dieser Datei. ``tearDownModule`` nimmt ihre Lager wieder aus ``sys.path`` und raeumt sie weg -
#: bis zum 01.12.2026 blieb beides fuer den Rest der Testreihe stehen (Gesamtpruefung, B-3).
_ANGELEGT: list[str] = []


def _ordner(praefix: str) -> str:
    kfg = tempfile.mkdtemp(prefix=praefix)
    _ANGELEGT.append(kfg)
    return kfg


def tearDownModule() -> None:
    for kfg in _ANGELEGT:
        sys.path[:] = [p for p in sys.path
                       if not (isinstance(p, str) and os.path.normcase(kfg) in os.path.normcase(p))]
        shutil.rmtree(kfg, ignore_errors=True)
    _ANGELEGT.clear()


def _lager(kfg: str) -> str:
    return os.path.join(kfg, "runtime_site_packages_%s" % (sys.implementation.cache_tag or "py"))


def _im_suchpfad(kfg: str) -> list[int]:
    return [i for i, p in enumerate(sys.path)
            if isinstance(p, str) and os.path.normcase(kfg) in os.path.normcase(p)]


class LagerMitAdminrechtenTests(unittest.TestCase):
    """Mit Adminrechten wird aus dem Paketlager im Einstellungsordner nichts geladen (Gesamtpruefung 01.12.2026).

    Der Ordner ist ohne Adminrechte beschreibbar. Stuende er im Suchpfad eines erhoehten Prozesses, liefe dort abgelegter
    Code mit Adminrechten.
    """

    def test_der_ordner_kommt_nicht_in_den_suchpfad(self) -> None:
        kfg, ok = _lauf("lager_admin_", erhoeht=True)
        self.assertTrue(ok)
        self.assertEqual([], _im_suchpfad(kfg), "Das Paketlager steht trotz Adminrechten im Suchpfad.")
        self.assertFalse(os.path.isdir(_lager(kfg)), "Mit Adminrechten braucht es den Ordner nicht - er wird nicht angelegt.")

    def test_ein_frueherer_eintrag_wird_entfernt_auch_in_anderer_schreibweise(self) -> None:
        kfg = _ordner("lager_alt_")
        lager = _lager(kfg)
        os.makedirs(lager)
        andere = lager.replace("\\", "/").upper() if os.name == "nt" else lager + os.sep
        sys.path.extend([lager, andere])
        try:
            with mock.patch.object(wb, "ist_administrator", return_value=True):
                wb.laufzeitpakete_sicherstellen(
                    kfg, pip_kommando=lambda *a, **k: ["pip"], prozess_starten=lambda *a, **k: (0, ""))
            self.assertEqual([], _im_suchpfad(kfg), "Ein frueherer Eintrag des Lagers blieb im Suchpfad stehen.")
        finally:
            sys.path[:] = [p for p in sys.path if p not in (lager, andere)]

    def test_ein_gefuelltes_lager_wird_gemeldet_ein_leeres_nicht(self) -> None:
        for gefuellt in (True, False):
            with self.subTest(gefuellt=gefuellt):
                kfg = _ordner("lager_meld_")
                os.makedirs(_lager(kfg))
                if gefuellt:
                    with open(os.path.join(_lager(kfg), "zlib_ng.py"), "w", encoding="utf-8") as datei:
                        datei.write("raise SystemExit('darf nie geladen werden')\n")
                gemeldet: list[str] = []
                with mock.patch.object(wb, "ist_administrator", return_value=True):
                    wb.laufzeitpakete_sicherstellen(
                        kfg, pip_kommando=lambda *a, **k: ["pip"], prozess_starten=lambda *a, **k: (0, ""),
                        melden=gemeldet.append, text=lambda schluessel, **werte: schluessel)
                self.assertEqual(gefuellt, "log.laufzeitlager_gesperrt" in gemeldet, gemeldet)

    def test_ein_modul_aus_dem_lager_ist_erhoeht_nicht_ladbar(self) -> None:
        """Der Beweis am Import selbst - mit einem Namen, den es sonst nirgends gibt (``zlib_ng`` kann die Umgebung haben)."""
        name = "ps5conv_lagerprobe_%s" % os.urandom(4).hex()
        for erhoeht in (True, False):
            with self.subTest(erhoeht=erhoeht):
                kfg = _ordner("lager_probe_")
                os.makedirs(_lager(kfg))
                with open(os.path.join(_lager(kfg), name + ".py"), "w", encoding="utf-8") as datei:
                    datei.write("WERT = 1\n")
                with mock.patch.object(wb, "ist_administrator", return_value=erhoeht):
                    wb.laufzeitpakete_sicherstellen(
                        kfg, pip_kommando=lambda *a, **k: ["pip"], prozess_starten=lambda *a, **k: (0, ""))
                importlib.invalidate_caches()
                try:
                    gefunden = _ilu.find_spec(name) is not None
                finally:
                    sys.path[:] = [p for p in sys.path if p != _lager(kfg)]
                self.assertEqual(not erhoeht, gefunden,
                                 "Mit Adminrechten darf ein Modul aus dem Lager nicht auffindbar sein; ohne sie ist das "
                                 "Lager wie bisher im Suchpfad (sonst misst die Probe nichts).")

    def test_in_der_programmdatei_startet_erhoeht_kein_pip(self) -> None:
        """B-1: Dort traefe pip nur ein fremdes Python - mit Adminrechten und ohne Aussicht, dass das Paket ankommt."""
        import builtins
        echt = builtins.__import__

        def _ohne_zstandard(name, *args, **kwargs):
            if name == "zstandard":
                raise ImportError("nachgestellt: nicht vorhanden")
            return echt(name, *args, **kwargs)

        for eingefroren, erhoeht, pip_erwartet in ((True, True, False), (True, False, True), (False, True, True)):
            with self.subTest(eingefroren=eingefroren, erhoeht=erhoeht):
                kfg = _ordner("lager_exe_")
                befehle: list[list[str]] = []
                gemeldet: list[str] = []
                builtins.__import__ = _ohne_zstandard
                try:
                    with mock.patch.object(wb, "ist_administrator", return_value=erhoeht), \
                            mock.patch.object(sys, "frozen", eingefroren, create=True):
                        ok = wb.laufzeitpakete_sicherstellen(
                            kfg, pip_kommando=lambda argumente: ["pip"] + list(argumente),
                            prozess_starten=lambda befehl, **k: befehle.append(list(befehl)) or 0,
                            melden=gemeldet.append, text=lambda schluessel, **werte: schluessel)
                finally:
                    builtins.__import__ = echt
                self.assertFalse(ok)
                self.assertEqual(pip_erwartet, bool(befehle), befehle)
                self.assertEqual(not pip_erwartet, "log.laufzeitpakete_fehlen_erhoeht" in gemeldet, gemeldet)

    def test_kein_rueckfall_in_das_lager(self) -> None:
        """Fehlt ein Paket auch nach der Installation, wird erhoeht nicht mit ``--target`` in das Lager installiert."""
        import builtins
        echt = builtins.__import__

        def _ohne_zstandard(name, *args, **kwargs):
            if name == "zstandard":
                raise ImportError("nachgestellt: nicht vorhanden")
            return echt(name, *args, **kwargs)

        for erhoeht in (True, False):
            with self.subTest(erhoeht=erhoeht):
                kfg = _ordner("lager_ziel_")
                befehle: list[list[str]] = []
                gemeldet: list[str] = []
                builtins.__import__ = _ohne_zstandard
                try:
                    with mock.patch.object(wb, "ist_administrator", return_value=erhoeht):
                        ok = wb.laufzeitpakete_sicherstellen(
                            kfg, pip_kommando=lambda argumente: ["pip"] + list(argumente),
                            prozess_starten=lambda befehl, **k: befehle.append(list(befehl)) or 0,
                            melden=gemeldet.append, text=lambda schluessel, **werte: schluessel)
                finally:
                    builtins.__import__ = echt
                mit_ziel = [b for b in befehle if "--target" in b]
                self.assertFalse(ok)
                if erhoeht:
                    self.assertEqual([], mit_ziel, "Mit Adminrechten wurde in das Lager installiert.")
                    self.assertIn("log.laufzeitlager_kein_rueckfall", gemeldet)
                    self.assertEqual([], _im_suchpfad(kfg))
                else:
                    self.assertEqual(1, len(mit_ziel), "Ohne Adminrechte bleibt der Rueckfall in das Lager.")
                    self.assertEqual(_lager(kfg), mit_ziel[0][mit_ziel[0].index("--target") + 1])


class LaufzeitordnerTests(unittest.TestCase):
    """Der Rueckfall-Paketordner darf nie die mitgelieferten Module verdecken."""

    def test_der_ordner_traegt_die_python_kennung(self) -> None:
        kfg, ok = _lauf("zlibng_kennung_")
        self.assertTrue(ok)
        eintraege = os.listdir(kfg)
        kennung = sys.implementation.cache_tag or "py"
        self.assertIn(
            "runtime_site_packages_%s" % kennung, eintraege,
            "Ohne Python-Kennung im Namen bleibt ein Ordner aus einer "
            "frueheren Fassung liegen und verdeckt die mitgelieferten "
            "Module: %r" % (eintraege,))

    def test_der_ordner_steht_hinten_im_suchpfad(self) -> None:
        """Angehaengt, nicht vorangestellt - sonst gewinnt er gegen die EXE."""
        kfg, _ = _lauf("zlibng_pfad_")
        treffer = [i for i, p in enumerate(sys.path)
                   if os.path.normcase(kfg) in os.path.normcase(p)]
        self.assertTrue(treffer, "Der Ordner steht gar nicht im Suchpfad.")
        self.assertNotIn(
            0, treffer,
            "Der Rueckfallordner steht auf Platz 0 und verdeckt damit die "
            "Module der Programmdatei - genau der Fehler vom 15.09.2026.")

    def test_die_zlib_ng_pruefung_ist_erreichbar(self) -> None:
        """Sie stand hinter einem ``return True`` und lief nie mit."""
        gemeldet: list[str] = []
        _lauf("zlibng_melde_", melden=gemeldet.append)
        self.assertTrue(
            gemeldet,
            "Die zlib_ng-Pruefung meldet nichts - sie ist wieder toter Code.")


class BackendRueckfallTests(unittest.TestCase):
    """Die Festlegung auf zlib-ng darf keinen Lauf mehr zum Absturz bringen."""

    @classmethod
    def setUpClass(cls) -> None:
        import PS5ImageConverter_Pro_FINAL_revised as haupt
        cls.haupt = haupt

    def _backend_aus(self, args: list[str]) -> str:
        self.assertIn("--compression-backend", args)
        return args[args.index("--compression-backend") + 1]

    def _mit_ladbar(self, antwort: bool) -> list[str]:
        echt = self.haupt._backend_ladbar
        self.haupt._backend_ladbar = lambda _b: antwort
        try:
            return self.haupt.mkpfs_argumente_mit_backend(
                ["pack", "folder", "quelle", "ziel"])
        finally:
            self.haupt._backend_ladbar = echt

    def test_ohne_ladbares_zlib_ng_wird_auf_zlib_zurueckgefallen(self) -> None:
        self.assertEqual(
            "zlib", self._backend_aus(self._mit_ladbar(False)),
            "Ohne ladbares zlib-ng muss auf zlib zurueckgefallen werden - "
            "sonst bricht mkpfs mit Rueckgabewert 2 ab.")

    def test_mit_ladbarem_zlib_ng_bleibt_es_dabei(self) -> None:
        self.assertEqual("zlib-ng", self._backend_aus(self._mit_ladbar(True)))

    def test_andere_aufrufe_bleiben_unberuehrt(self) -> None:
        """Nur ``pack folder``/``pack file`` kennen den Schalter."""
        for args in (["unpack", "datei"], ["pack", "raw", "q", "z"]):
            self.assertEqual(
                args, self.haupt.mkpfs_argumente_mit_backend(list(args)))

    def test_ein_mitgebrachter_schalter_gewinnt(self) -> None:
        args = ["pack", "folder", "--compression-backend", "isal", "q", "z"]
        self.assertEqual(args,
                         self.haupt.mkpfs_argumente_mit_backend(list(args)))

    @unittest.skipUnless(_ilu.find_spec("zlib_ng"),
                         "zlib_ng liegt auf diesem Rechner nicht")
    def test_die_pruefung_misst_wirklich_den_import(self) -> None:
        """Gegenprobe: hier liegt ein passendes zlib_ng, also muss es laden."""
        self.assertTrue(self.haupt._backend_ladbar("zlib-ng"))

    def test_andere_rechenwerke_werden_durchgelassen(self) -> None:
        self.assertTrue(self.haupt._backend_ladbar("zlib"))

    def test_der_doktor_prueft_das_packwerk_wirklich(self) -> None:
        """Er meldete "Pflichtmodule vollstaendig", waehrend nichts ging."""
        quelle = open(HAUPTDATEI, encoding="utf-8").read()
        self.assertIn(
            "Packwerk zlib-ng", quelle,
            "Der Doktor sieht nur nach, ob Module da sind - nicht, ob das "
            "Packwerk wirklich laedt.")


if __name__ == "__main__":
    unittest.main(verbosity=2)
