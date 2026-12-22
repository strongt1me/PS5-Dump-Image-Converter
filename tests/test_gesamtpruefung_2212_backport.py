# -*- coding: utf-8 -*-
"""Behobene Befunde der Gesamtpruefung vom 22.12.2026 - Bereich BACKPORT, param.json, DLC EMU, eigene Bibliotheken.

Zu jedem Befund gehoert eine Gegenprobe: ohne die Korrektur schlaegt der Test an.

BACKPORT (``ps5_backport``, ``backport_korrektur``, ``abbild_strom``)
* B1  Sicherungen (``.orig``) und Zwischendateien (``.neu``, ``.teil``, ``.ps5conv_fself`` ...) sind keine Programme: Der Lauf
      laesst ``eboot.bin.orig`` Byte fuer Byte stehen, und kein echtes Programm faellt aus der Liste
* B2  ``self_zu_elf``: ein abgeschnittener ELF-Kopf ist ein ``BackportFehler`` (kein ``struct.error``), und eine kleine Datei
      kann keinen Puffer von mehreren GiB anfordern
* B3  Backport-Ordner: schreibgeschuetzte Dateien aus einem kopierten Dump halten weder den ersten noch den zweiten Lauf auf
* B4  ``backport_korrektur._atomar_schreiben`` laesst nach einem gescheiterten Ersetzen keine ``.neu`` liegen

Dateien (``file_io``, ``param_manifest``)
* D1  ``file_io.datei_kopieren``: ganz oder gar nicht, auch auf ein schreibgeschuetztes Ziel
* D2  ``save_param_json`` / ``save_manifest_json``: schreibgeschuetzte Datei, und nach einem Fehler steht die alte Fassung ganz da

DLC EMU (``dlc_emu``)
* E1  Einbau der drei Bibliotheken ueber eine schreibgeschuetzte Datei im ``fakelib``-Ordner
* E2  DLC-Ordner neben dem Spiel: nach einem Kopierfehler bleibt kein halber ``addcont<N>`` und kein fertiger desselben Aufrufs

Eigene Bibliotheken (``eigene_bibliotheken``)
* L1  Nach dem Tausch gegen eine taugliche Bibliothek gilt sofort die Arbeitskopie
* L2  ``letzter_befund`` vertraegt einen Merkzettel, der kein JSON-Objekt ist
"""
from __future__ import annotations

import json
import os
import shutil
import stat
import struct
import sys
import tempfile
import unittest
from collections import OrderedDict
from pathlib import Path
from unittest import mock

PROJEKT = Path(__file__).resolve().parent.parent
if str(PROJEKT) not in sys.path:
    sys.path.insert(0, str(PROJEKT))

from ps5_validator.utils import abbild_strom                  # noqa: E402
from ps5_validator.utils import backport_korrektur as bk      # noqa: E402
from ps5_validator.utils import dlc_emu                       # noqa: E402
from ps5_validator.utils import eigene_bibliotheken as eb     # noqa: E402
from ps5_validator.utils import fake_signieren                # noqa: E402
from ps5_validator.utils import file_io                       # noqa: E402
from ps5_validator.utils import konsole_ftp                   # noqa: E402
from ps5_validator.utils import param_manifest as pm          # noqa: E402
from ps5_validator.utils import ps5_backport as bp            # noqa: E402
from ps5_validator.utils import sicherung                     # noqa: E402
from ps5_validator.utils import spielbaum                     # noqa: E402

SELF_KENNUNG = b"\x4f\x15\x3d\x1d"


def _elf(ps5_sdk: int = 0x09000040, ps4_sdk: int = 0x11590001, modul: bool = False) -> bytes:
    """Ein kleines PS5-Programm: Code (0x4000), Daten mit dem SDK-Kopf (0x8000), PT_GNU_RELRO, letztes Segment (0xC000)."""
    kopf = bytearray(0x40)
    kopf[0:4] = b"\x7fELF"
    kopf[4:9] = bytes((2, 1, 1, 9, 2))
    struct.pack_into("<2HI3QI6H", kopf, 0x10, 0xFE18 if modul else 0xFE10, 0x3E, 1, 0x4000, 0x40, 0, 0, 0x40, 0x38, 5, 0x40, 0, 0)
    param = bytearray(0x40)
    struct.pack_into("<I", param, 0, 0x40)
    struct.pack_into("<I", param, bp.PARAM_MAGIC_OFFSET, bp.SCE_MODULE_PARAM_MAGIC if modul else bp.SCE_PROCESS_PARAM_MAGIC)
    struct.pack_into("<I", param, bp.PARAM_PS4_SDK_OFFSET, ps4_sdk)
    struct.pack_into("<I", param, bp.PARAM_PS5_SDK_OFFSET, ps5_sdk)
    code, daten, ende = b"\x90" * 0x1000, bytes(param) + b"\xAA" * 0xC0, b"\x55" * 0x80
    ph = struct.pack("<2I6Q", bp.PT_LOAD, 5, 0x4000, 0x4000, 0x4000, len(code), len(code), 0x4000)
    ph += struct.pack("<2I6Q", bp.PT_LOAD, 4, 0x8000, 0x8000, 0x8000, len(daten), len(daten), 0x4000)
    ph += struct.pack("<2I6Q", bp.PT_SCE_MODULE_PARAM if modul else bp.PT_SCE_PROCPARAM, 4, 0x8000, 0x8000, 0x8000, 0x40, 0x40, 8)
    ph += struct.pack("<2I6Q", bp.PT_GNU_RELRO, 4, 0x8000, 0x8000, 0x8000, len(daten), len(daten), 0x10)
    ph += struct.pack("<2I6Q", bp.PT_LOAD, 6, 0xC000, 0xC000, 0xC000, len(ende), len(ende), 0x4000)
    elf = bytearray(0xC000 + len(ende))
    elf[0:0x40] = kopf
    elf[0x40:0x40 + len(ph)] = ph
    elf[0x4000:0x4000 + len(code)] = code
    elf[0x8000:0x8000 + len(daten)] = daten
    elf[0xC000:] = ende
    return bytes(elf)


def _schreibe(pfad: str, daten: bytes, nur_lesen: bool = False) -> str:
    os.makedirs(os.path.dirname(pfad), exist_ok=True)
    with open(pfad, "wb") as fh:
        fh.write(daten)
    if nur_lesen:
        os.chmod(pfad, stat.S_IREAD)
    return pfad


def _lies(pfad: str) -> bytes:
    with open(pfad, "rb") as fh:
        return fh.read()


def _baum(wurzel: str) -> "list[str]":
    return sorted(os.path.relpath(os.path.join(w, n), wurzel).replace(os.sep, "/") for w, _d, ns in os.walk(wurzel) for n in ns)


def _schreibbar(pfad: str) -> bool:
    return bool(os.stat(pfad).st_mode & stat.S_IWRITE)


def _sdk(pfad: str) -> int:
    roh = _lies(pfad)
    return bp.sdk_lesen(bp.self_zu_elf(roh) if bp.dateityp(roh) == bp.TYP_SELF else roh)[0]


class _Ordner(unittest.TestCase):
    """Ein eigener Arbeitsordner je Test; schreibgeschuetzte Reste halten das Aufraeumen nicht auf."""

    def setUp(self) -> None:
        self.tmp = tempfile.mkdtemp(prefix="gp22_backport_")
        self.addCleanup(self._weg)

    def _weg(self) -> None:
        for ordner, _unter, namen in os.walk(self.tmp):
            for name in namen:
                try:
                    os.chmod(os.path.join(ordner, name), stat.S_IWRITE | stat.S_IREAD)
                except OSError:
                    pass
        shutil.rmtree(self.tmp, ignore_errors=True)

    def pfad(self, *teile: str) -> str:
        return os.path.join(self.tmp, *teile)


def _backport_wie_im_programm(ordner: str, firmware: int) -> "dict[str, str]":
    """Der Lauf des Programms ohne Fenster: jede Datei aus ``kandidaten`` durch ``datei_verarbeiten``, Ergebnis ueber die Datei."""
    ziel_ps5, ziel_ps4 = bp.sdk_paar(firmware)
    ergebnis: dict[str, str] = {}
    for pfad in bp.kandidaten(ordner):
        kennung, neu, _grund = bp.datei_verarbeiten(_lies(pfad), ziel_ps5=ziel_ps5, ziel_ps4=ziel_ps4, libc_zusatz=True,
                                                    ist_libc_datei=bp.ist_libc(pfad))
        if kennung in (bp.ERG_GEPATCHT, bp.ERG_NACHKORRIGIERT):
            zwischen = pfad + ".neu"
            with open(zwischen, "wb") as fh:
                fh.write(neu)
            file_io.datei_ersetzen(zwischen, pfad)
        ergebnis[os.path.relpath(pfad, ordner).replace(os.sep, "/")] = kennung
    return ergebnis


# ---------------------------------------------------------------------------------------------------------------------
# B1  Sicherungen und Zwischendateien sind keine Programme
# ---------------------------------------------------------------------------------------------------------------------
class SicherungenSindKeineProgrammeTests(_Ordner):
    def _dump_mit_fake_signatur(self) -> str:
        spiel = self.pfad("PPSA00001-app")
        _schreibe(os.path.join(spiel, "eboot.bin"), _elf())
        _schreibe(os.path.join(spiel, "sce_module", "libc.prx"), _elf(modul=True))
        _schreibe(os.path.join(spiel, "sce_sys", "param.json"), b'{"titleId": "PPSA00001"}')
        ergebnis = fake_signieren.signieren(spiel, fake_signieren.unsignierte_finden(spiel), sicherung=True)
        self.assertEqual(["eboot.bin", "sce_module/libc.prx"], ergebnis.gesichert)
        return spiel

    def test_die_sicherung_der_fake_signatur_ist_kein_kandidat(self) -> None:
        spiel = self._dump_mit_fake_signatur()
        self.assertEqual(["eboot.bin", "sce_module/libc.prx"],
                         [os.path.relpath(p, spiel).replace(os.sep, "/") for p in bp.kandidaten(spiel)])

    def test_rundlauf_laesst_das_original_bytegleich(self) -> None:
        """Das gemessene Schadensbild: Der BACKPORT setzte auch ``eboot.bin.orig`` herab und ersetzte sie - das Original war weg."""
        spiel = self._dump_mit_fake_signatur()
        vorher = {rel: _lies(os.path.join(spiel, rel)) for rel in ("eboot.bin.orig", "sce_module/libc.prx.orig")}
        self.assertEqual(_elf(), vorher["eboot.bin.orig"])
        ergebnis = _backport_wie_im_programm(spiel, 7)
        self.assertEqual({"eboot.bin": bp.ERG_GEPATCHT, "sce_module/libc.prx": bp.ERG_GEPATCHT}, ergebnis)
        for rel, inhalt in vorher.items():
            self.assertEqual(inhalt, _lies(os.path.join(spiel, rel)), rel)
        # ... und die echten Programme sind herabgesetzt, die Sicherung traegt weiter das hohe SDK.
        self.assertEqual(bp.sdk_paar(7)[0], _sdk(os.path.join(spiel, "eboot.bin")))
        self.assertEqual(bp.sdk_paar(7)[0], _sdk(os.path.join(spiel, "sce_module", "libc.prx")))
        self.assertEqual(0x09000040, _sdk(os.path.join(spiel, "eboot.bin.orig")))
        # Ein zweiter Lauf findet nichts mehr zu tun und fasst weiter nichts an.
        self.assertEqual({"eboot.bin": bp.ERG_UEBERSPRUNGEN, "sce_module/libc.prx": bp.ERG_UEBERSPRUNGEN},
                         _backport_wie_im_programm(spiel, 7))
        self.assertEqual(sorted(["eboot.bin", "eboot.bin.orig", "sce_module/libc.prx", "sce_module/libc.prx.orig",
                                 "sce_sys/param.json"]), _baum(spiel))

    def test_zwischendateien_zaehlen_nicht_und_kein_programm_geht_verloren(self) -> None:
        ordner = self.pfad("reste")
        selb = bp.elf_signieren(_elf())
        keine = ("eboot.bin.orig", "EBOOT.BIN.ORIG", "eboot.bin.orig.teil", "eboot.bin.teil", "eboot.bin.neu", "libc.prx.NEU",
                 "eboot.bin.ps5conv_fself", "eboot.bin.bp_neu", "eboot.bin.alt", "right.sprx.orig", "eboot.bin.bak",
                 "eboot.bin.esbak")
        echte = ("eboot.bin", "modul.prx", "modul.sprx", "data.elf", "spiel.self", "zweite-start.bin", "ohne_endung",
                 "neu", "orig", "x.original", "unter/tief/plugin.prx")
        for name in keine + echte:
            _schreibe(os.path.join(ordner, *name.split("/")), selb)
        gefunden = [os.path.relpath(p, ordner).replace(os.sep, "/") for p in bp.kandidaten(ordner)]
        self.assertEqual(sorted(echte), sorted(gefunden))

    def test_die_liste_haelt_mit_den_modulen_gleich(self) -> None:
        """Die Endungen stehen in ``ps5_backport`` ausgeschrieben (``fake_signieren`` bindet das Modul ein) - hier der Abgleich."""
        for endung in (".bak", ".esbak", ".orig", ".neu", ".bp_neu", fake_signieren._ZWISCHEN, sicherung.TEIL, dlc_emu.SICHERUNG,
                       konsole_ftp.BEISEITE_ENDUNG):
            self.assertIn(endung, bp.SICHERUNGS_ENDUNGEN)
        for endung in bp.SICHERUNGS_ENDUNGEN:
            self.assertTrue(endung.startswith(".") and endung == endung.lower(), endung)
        # Keine Endung, unter der ein Spiel Programme fuehrt (kandidaten() prueft die Liste vor dem Namen).
        for endung in (".bin", ".prx", ".sprx", ".elf", ".self"):
            self.assertFalse(endung.endswith(bp.SICHERUNGS_ENDUNGEN), endung)

    def test_backport_ordner_nimmt_die_sicherung_nicht_mit(self) -> None:
        spiel = self.pfad("PPSA00002-app")
        _schreibe(os.path.join(spiel, "eboot.bin"), bp.elf_signieren(_elf()))
        _schreibe(os.path.join(spiel, "eboot.bin.orig"), _elf())
        _schreibe(os.path.join(spiel, "fakelib", "libSceEigen.sprx"), SELF_KENNUNG + b"eigen")
        _schreibe(os.path.join(spiel, "fakelib", "libSceEigen.sprx.orig"), SELF_KENNUNG + b"original")
        _schreibe(os.path.join(spiel, "fakelib", "libSceEigen.sprx.teil"), SELF_KENNUNG + b"halb")
        _schreibe(os.path.join(spiel, "sce_sys", "param.json"), b'{"titleId": "PPSA00002"}')
        basis = self.pfad("fakelibs")
        _schreibe(os.path.join(basis, "7", "fakelib", "libSceFw7.sprx"), SELF_KENNUNG + b"FW7")
        ergebnis = bp.backport_ordner_bauen(spiel, self.pfad("aus"), "PPSA00002", 7, basis)
        self.assertIsNone(ergebnis["gesperrt"])
        self.assertEqual((1, 0), (ergebnis["gepatcht"], ergebnis["fehler"]), ergebnis["fehlermeldungen"])
        self.assertEqual(sorted(["eboot.bin", "fakelib/libSceEigen.sprx", "fakelib/libSceFw7.sprx", "sce_sys/param.json"]),
                         _baum(ergebnis["ziel"]))
        self.assertEqual(_elf(), _lies(os.path.join(spiel, "eboot.bin.orig")))

    def test_der_ordner_fuer_den_stromweg_holt_die_sicherung_nicht(self) -> None:
        """``schatten_fuellen`` legt Programme nach ihrer Kennung in den kleinen Ordner, den der BACKPORT dann bearbeitet."""
        spiel = self.pfad("spiel")
        elf = _elf()
        for rel in ("eboot.bin", "eboot.bin.orig", "data/prog.bin", "data/prog.bin.orig", "data/prog.bin.neu"):
            _schreibe(os.path.join(spiel, *rel.split("/")), elf)
        _schreibe(os.path.join(spiel, "data", "a.pak"), b"kein Programm")
        with spielbaum.OrdnerBaum(spiel) as baum:
            abgelegt, _n = abbild_strom.schatten_fuellen(baum, self.pfad("schatten"), programmdateien=True)
        self.assertEqual(["data/prog.bin", "eboot.bin"], sorted(abgelegt))


# ---------------------------------------------------------------------------------------------------------------------
# B2  self_zu_elf: abgeschnittener Kopf, Puffergrenze
# ---------------------------------------------------------------------------------------------------------------------
class _ZuGross(Exception):
    """Der Waechter in den Tests: Ein Puffer dieser Groesse waere angelegt worden."""


class SelfZuElfTests(unittest.TestCase):
    def setUp(self) -> None:
        self.elf = _elf()
        self.selb = bp.elf_signieren(self.elf)
        self.ab = self.selb.find(b"\x7fELF")
        self.assertGreater(self.ab, 0)

    def test_abgeschnittener_elf_kopf_ist_ein_backportfehler(self) -> None:
        ziel_ps5, ziel_ps4 = bp.sdk_paar(7)
        arten = set()
        for laenge in range(self.ab, self.ab + 0x48):
            stueck = self.selb[:laenge]
            try:
                bp.self_zu_elf(stueck)
                arten.add("ohne Fehler")
            except bp.BackportFehler:
                arten.add("BackportFehler")
            # Die Aufrufer: ein Ergebnis statt einer Ausnahme.
            self.assertEqual(bp.ERG_FEHLER, bp.datei_verarbeiten(stueck, ziel_ps5=ziel_ps5, ziel_ps4=ziel_ps4)[0], laenge)
            self.assertEqual("", bk.elf_sha256(stueck), laenge)
            self.assertIsNone(bk.elf_aus_bytes(stueck), laenge)
        self.assertEqual({"BackportFehler"}, arten)
        # Die unbeschaedigte Datei geht weiter durch.
        self.assertEqual(self.elf[0x4000:], bp.self_zu_elf(self.selb)[0x4000:])

    def _mit_letztem_offset(self, offset: int) -> bytes:
        verbogen = bytearray(self.selb)
        ph = self.ab + struct.unpack_from("<Q", self.selb, self.ab + 0x20)[0]
        struct.pack_into("<Q", verbogen, ph + 4 * 0x38 + 8, offset)             # Offset des letzten Programmkopfs
        return bytes(verbogen)

    def test_kleine_datei_fordert_keinen_riesenpuffer_an(self) -> None:
        angefordert: list[int] = []

        def waechter(*args):
            if args and isinstance(args[0], int):
                angefordert.append(args[0])
                if args[0] > (1 << 30):
                    raise _ZuGross(args[0])              # nicht wirklich anlegen - der Test soll den Rechner nicht belasten
            return bytearray(*args)

        with mock.patch.object(bp, "bytearray", waechter, create=True):
            for offset in (12 << 30, 2 << 30, (1 << 34) - 0x80):
                with self.assertRaises(bp.BackportFehler, msg=hex(offset)):
                    bp.self_zu_elf(self._mit_letztem_offset(offset))
            self.assertEqual([], [n for n in angefordert if n > bp.SELF_ELF_FAKTOR * len(self.selb) + bp.SELF_ELF_ZUSCHLAG])
            # Ein Programm mit grossen Luecken zwischen den Segmenten bleibt lesbar: 8 MiB sind das 16-fache dessen, was an
            # 620 echten Dateien als groesster Ueberhang gemessen wurde.
            gross = bp.self_zu_elf(self._mit_letztem_offset(8 << 20))
        self.assertEqual((8 << 20) + 0x80, len(gross))
        self.assertEqual(b"\x55" * 0x80, gross[8 << 20:])
        ziel_ps5, ziel_ps4 = bp.sdk_paar(7)
        self.assertEqual(bp.ERG_FEHLER, bp.datei_verarbeiten(self._mit_letztem_offset(12 << 30), ziel_ps5=ziel_ps5, ziel_ps4=ziel_ps4)[0])


# ---------------------------------------------------------------------------------------------------------------------
# B3  Backport-Ordner aus einem schreibgeschuetzten Dump
# ---------------------------------------------------------------------------------------------------------------------
class BackportOrdnerSchreibschutzTests(_Ordner):
    def test_zwei_laeufe_aus_einem_schreibgeschuetzten_dump(self) -> None:
        spiel = self.pfad("PPSA00002-app")
        _schreibe(os.path.join(spiel, "eboot.bin"), bp.elf_signieren(_elf()), nur_lesen=True)
        _schreibe(os.path.join(spiel, "sce_sys", "param.json"), json.dumps({
            "titleId": "PPSA00002", "requiredSystemSoftwareVersion": "0x0400000000000000",
            "sdkVersion": "0x0400000000000000"}).encode("utf-8"), nur_lesen=True)
        _schreibe(os.path.join(spiel, "fakelib", "libSceEigen.sprx"), SELF_KENNUNG + b"eigene Bibliothek des Spiels", nur_lesen=True)
        # Dieselbe Bibliothek bringt auch der Satz der Firmware mit: Er gewinnt (siehe backport_ordner_bauen).
        _schreibe(os.path.join(spiel, "fakelib", "libSceFw7.sprx"), SELF_KENNUNG + b"alter Ersatz im Spiel", nur_lesen=True)
        basis = self.pfad("fakelibs")
        _schreibe(os.path.join(basis, "7", "fakelib", "libSceFw7.sprx"), SELF_KENNUNG + b"FW7")
        for lauf in (1, 2):
            ergebnis = bp.backport_ordner_bauen(spiel, self.pfad("aus"), "PPSA00002", 7, basis)
            self.assertEqual([], ergebnis["fehlermeldungen"], "Lauf %d" % lauf)
            self.assertEqual((1, 0, 1), (ergebnis["gepatcht"], ergebnis["fehler"], ergebnis["bibliotheken"]), "Lauf %d" % lauf)
            ziel = ergebnis["ziel"]
            self.assertEqual(sorted(["eboot.bin", "fakelib/libSceEigen.sprx", "fakelib/libSceFw7.sprx", "sce_sys/param.json"]),
                             _baum(ziel), "Lauf %d" % lauf)
            self.assertEqual(SELF_KENNUNG + b"FW7", _lies(os.path.join(ziel, "fakelib", "libSceFw7.sprx")))
            self.assertEqual(SELF_KENNUNG + b"eigene Bibliothek des Spiels", _lies(os.path.join(ziel, "fakelib", "libSceEigen.sprx")))
            self.assertEqual(bp.sdk_paar(7)[0], _sdk(os.path.join(ziel, "eboot.bin")))
        # Der Dump selbst bleibt, wie er war - auch sein Schreibschutz.
        self.assertFalse(_schreibbar(os.path.join(spiel, "eboot.bin")))
        self.assertEqual(SELF_KENNUNG + b"alter Ersatz im Spiel", _lies(os.path.join(spiel, "fakelib", "libSceFw7.sprx")))


# ---------------------------------------------------------------------------------------------------------------------
# B4  backport_korrektur._atomar_schreiben
# ---------------------------------------------------------------------------------------------------------------------
class AtomarSchreibenTests(_Ordner):
    def test_nach_gescheitertem_ersetzen_bleibt_keine_neu_liegen(self) -> None:
        ziel = _schreibe(self.pfad("spiel", "eboot.bin"), b"ALT", nur_lesen=True)
        with mock.patch("os.replace", side_effect=PermissionError(13, "gesperrt")):
            with self.assertRaises(OSError):
                bk._atomar_schreiben(ziel, b"NEU")
        self.assertEqual(["eboot.bin"], _baum(self.pfad("spiel")))
        self.assertEqual(b"ALT", _lies(ziel))
        self.assertFalse(_schreibbar(ziel), "der Schreibschutz gehoert nach einem Fehlschlag wieder an die Datei")
        # Ohne Stoerung: auch die schreibgeschuetzte Datei wird ersetzt (wie bisher).
        bk._atomar_schreiben(ziel, b"NEU")
        self.assertEqual(b"NEU", _lies(ziel))
        self.assertEqual(["eboot.bin"], _baum(self.pfad("spiel")))


# ---------------------------------------------------------------------------------------------------------------------
# D1  file_io.datei_kopieren
# ---------------------------------------------------------------------------------------------------------------------
class DateiKopierenTests(_Ordner):
    def test_auf_ein_schreibgeschuetztes_ziel_und_aus_einer_schreibgeschuetzten_quelle(self) -> None:
        quelle = _schreibe(self.pfad("q", "lib.sprx"), b"NEU", nur_lesen=True)
        ziel = _schreibe(self.pfad("z", "lib.sprx"), b"ALT", nur_lesen=True)
        file_io.datei_kopieren(quelle, ziel)
        self.assertEqual(b"NEU", _lies(ziel))
        self.assertEqual(["lib.sprx"], _baum(self.pfad("z")))
        self.assertEqual(int(os.stat(quelle).st_mtime), int(os.stat(ziel).st_mtime))      # wie shutil.copy2
        # Noch einmal: Die Kopie traegt jetzt den Schreibschutz der Quelle - der zweite Lauf darf daran nicht scheitern.
        file_io.datei_kopieren(quelle, ziel)
        self.assertEqual(b"NEU", _lies(ziel))
        # Ein neues Ziel gibt es auch.
        file_io.datei_kopieren(quelle, self.pfad("z", "neu.sprx"))
        self.assertEqual(b"NEU", _lies(self.pfad("z", "neu.sprx")))

    def test_ein_offenes_ziel_wird_ueberschrieben_wie_bisher(self) -> None:
        """Gegenlesen 22.12.2026: Haelt ein anderes Programm das Ziel offen, scheitert ``os.replace``, Hineinschreiben geht."""
        quelle = _schreibe(self.pfad("q", "lib.sprx"), b"NEU")
        ziel = _schreibe(self.pfad("z", "lib.sprx"), b"ALT")
        with mock.patch("os.replace", side_effect=PermissionError(13, "offen")):
            file_io.datei_kopieren(Path(quelle), Path(ziel))
            self.assertEqual((["lib.sprx"], b"NEU"), (_baum(self.pfad("z")), _lies(ziel)))
            param = _schreibe(self.pfad("sce_sys", "param.json"), b"{}")
            pm.save_param_json({"titleId": "PPSA00001"}, param)
        self.assertEqual({"titleId": "PPSA00001"}, json.loads(_lies(param)))
        self.assertEqual(["param.json"], _baum(self.pfad("sce_sys")))

    def test_eine_teil_datei_des_anwenders_bleibt(self) -> None:
        quelle = _schreibe(self.pfad("q", "lib.sprx"), b"NEU")
        ziel = _schreibe(self.pfad("z", "lib.sprx"), b"ALT")
        eigene = _schreibe(ziel + ".teil", b"von mir")
        file_io.datei_kopieren(quelle, ziel)
        self.assertEqual((b"NEU", b"von mir"), (_lies(ziel), _lies(eigene)))
        self.assertTrue(file_io.ZWISCHEN_ENDUNG.endswith(bp.SICHERUNGS_ENDUNGEN), "nie ein Programm fuer den BACKPORT")

    def test_ganz_oder_gar_nicht(self) -> None:
        quelle = _schreibe(self.pfad("q", "lib.sprx"), b"NEU")
        ziel = _schreibe(self.pfad("z", "lib.sprx"), b"ALT", nur_lesen=True)
        _schreibe(ziel + file_io.ZWISCHEN_ENDUNG, b"Rest eines abgebrochenen Laufs", nur_lesen=True)
        with mock.patch("os.replace", side_effect=PermissionError(13, "gesperrt")):
            with self.assertRaises(OSError):
                file_io.datei_kopieren(quelle, ziel)
        self.assertEqual(["lib.sprx"], _baum(self.pfad("z")))
        self.assertEqual(b"ALT", _lies(ziel))
        self.assertFalse(_schreibbar(ziel))
        with self.assertRaises(OSError):
            file_io.datei_kopieren(self.pfad("q", "gibt_es_nicht.sprx"), ziel)
        self.assertEqual((["lib.sprx"], b"ALT"), (_baum(self.pfad("z")), _lies(ziel)))


# ---------------------------------------------------------------------------------------------------------------------
# D2  save_param_json / save_manifest_json
# ---------------------------------------------------------------------------------------------------------------------
class ParamJsonSchreibenTests(_Ordner):
    def test_schreibgeschuetzte_param_json_wird_ersetzt(self) -> None:
        pfad = _schreibe(self.pfad("sce_sys", "param.json"), b'{"titleId": "PPSA00001"}\n', nur_lesen=True)
        daten = OrderedDict([("titleId", "PPSA00001"), ("titel", "Sp\u00e4\u00dfe \u65e5\u672c"), ("liste", [1, 2])])
        pm.save_param_json(daten, pfad)
        roh = _lies(pfad)
        self.assertEqual(daten, pm.load_json(pfad))
        # Das Format bleibt: UTF-8 ohne BOM, echte Umlaute, zwei Leerzeichen, nur LF, Zeilenende am Schluss.
        self.assertTrue(roh.startswith(b'{\n  "titleId": "PPSA00001",\n  "titel": "Sp\xc3\xa4\xc3\x9fe'), roh[:60])
        self.assertTrue(roh.endswith(b"\n}\n"))
        self.assertNotIn(b"\r", roh)
        self.assertEqual(["param.json"], _baum(self.pfad("sce_sys")))
        manifest = self.pfad("sce_sys", "manifest.json")
        pm.save_manifest_json({"applicationName": "x"}, manifest)
        self.assertEqual(b'{\n    "applicationName": "x"\n}\n', _lies(manifest))

    def test_nach_einem_fehler_steht_die_alte_fassung_ganz_da(self) -> None:
        alt = b'{"titleId": "PPSA00001", "contentId": "UP0000-PPSA00001_00-0000000000000000"}\n'
        pfad = _schreibe(self.pfad("sce_sys", "param.json"), alt)
        with self.assertRaises(TypeError):
            pm.save_param_json(OrderedDict([("titleId", "PPSA00001"), ("kaputt", object())]), pfad)
        self.assertEqual(alt, _lies(pfad))
        self.assertEqual(["param.json"], _baum(self.pfad("sce_sys")))
        # Platte voll mitten im Schreiben: dasselbe.

        def halb(_daten, datei, **_kw):
            datei.write('{"titleId": "PPS')
            raise OSError(28, "No space left on device")

        with mock.patch.object(pm.json, "dump", side_effect=halb):
            with self.assertRaises(OSError):
                pm.save_param_json({"titleId": "PPSA00001"}, pfad)
        self.assertEqual(alt, _lies(pfad))
        self.assertEqual(["param.json"], _baum(self.pfad("sce_sys")))


# ---------------------------------------------------------------------------------------------------------------------
# E1  DLC EMU: Bibliotheken ueber eine schreibgeschuetzte Datei
# ---------------------------------------------------------------------------------------------------------------------
class DlcEmuTests(_Ordner):
    def test_einbau_ueber_eine_schreibgeschuetzte_bibliothek(self) -> None:
        quelle = self.pfad("speicher", dlc_emu.ORDNER, "0.3", "nolog")
        for name in dlc_emu.BIBLIOTHEKEN:
            _schreibe(os.path.join(quelle, name), SELF_KENNUNG + b"NEU-" + name.encode("ascii"))
        fakelib = Path(self.pfad("spiel", "fakelib"))
        original = SELF_KENNUNG + b"SPIELORIGINAL"
        _schreibe(str(fakelib / dlc_emu.BIBLIOTHEKEN[1]), original, nur_lesen=True)
        gesichert: list[str] = []
        self.assertEqual(list(dlc_emu.BIBLIOTHEKEN), dlc_emu.bibliotheken_einbauen(quelle, fakelib, gesichert.append))
        self.assertEqual([dlc_emu.BIBLIOTHEKEN[1] + dlc_emu.SICHERUNG], gesichert)
        self.assertEqual(sorted(list(dlc_emu.BIBLIOTHEKEN) + gesichert), _baum(str(fakelib)))
        for name in dlc_emu.BIBLIOTHEKEN:
            self.assertEqual(SELF_KENNUNG + b"NEU-" + name.encode("ascii"), _lies(str(fakelib / name)), name)
        self.assertEqual(original, _lies(str(fakelib / gesichert[0])))
        # Zweiter Lauf: nichts Neues zu sichern, dieselben Dateien.
        gesichert.clear()
        self.assertEqual(list(dlc_emu.BIBLIOTHEKEN), dlc_emu.bibliotheken_einbauen(quelle, fakelib, gesichert.append))
        self.assertEqual([], gesichert)
        self.assertEqual(original, _lies(str(fakelib / (dlc_emu.BIBLIOTHEKEN[1] + dlc_emu.SICHERUNG))))

    # ---- E2 ----
    def _spiel_mit_dlc(self) -> "tuple[str, list[tuple[str, str]]]":
        spiel = self.pfad("dlc", "PPSA00003-app")
        _schreibe(os.path.join(spiel, "sce_sys", "param.json"), b'{"titleId": "PPSA00003"}')
        dlc = self.pfad("dlc", "UP0000-PPSA00003_00-DLCEINS000000000-ac")
        _schreibe(os.path.join(dlc, "a.pak"), b"A" * 4096, nur_lesen=True)
        _schreibe(os.path.join(dlc, "unter", "b.pak"), b"B" * 4096)
        _schreibe(os.path.join(dlc, "c.pak"), b"C" * 4096)
        nachbarn = dlc_emu.nachbar_dlc(spiel)
        self.assertEqual(["UP0000-PPSA00003_00-DLCEINS000000000"], [cid for cid, _p in nachbarn])
        return spiel, nachbarn

    def test_nach_einem_kopierfehler_bleibt_kein_halber_ordner(self) -> None:
        spiel, nachbarn = self._spiel_mit_dlc()
        echt = shutil.copytree

        def halb(quelle, ziel, *a, **kw):
            # wie copytree nach einem Lesefehler: der Rest ist kopiert (samt Schreibschutz), gemeldet wird am Ende
            echt(quelle, ziel, ignore=shutil.ignore_patterns("unter"))
            raise shutil.Error([(os.path.join(quelle, "unter", "b.pak"), os.path.join(ziel, "unter", "b.pak"), "gesperrt")])

        gemeldet: list[tuple] = []
        with mock.patch.object(dlc_emu.shutil, "copytree", side_effect=halb):
            with self.assertRaises(OSError):
                dlc_emu.nachbarn_einbauen(spiel, nachbarn, lambda *a: gemeldet.append(a))
        self.assertEqual([], gemeldet)
        self.assertEqual(["sce_sys/param.json"], _baum(spiel))
        self.assertFalse(os.path.exists(os.path.join(spiel, "addcont0")))
        # Der naechste Lauf bekommt wieder die Nummer 0 - und der Einhaengepunkt in der dlc_emu.ini stimmt.
        fertig = dlc_emu.nachbarn_einbauen(spiel, nachbarn, lambda *a: gemeldet.append(a))
        self.assertEqual([("UP0000-PPSA00003_00-DLCEINS000000000", 0)], fertig)
        self.assertEqual(sorted(["addcont0/a.pak", "addcont0/c.pak", "addcont0/unter/b.pak", "sce_sys/param.json"]), _baum(spiel))
        self.assertEqual(("angelegt", 1), dlc_emu.ini_anlegen(spiel, fertig))
        self.assertIn("mount_point=/app0/addcont0", _lies(os.path.join(spiel, dlc_emu.INI_NAME)).decode("utf-8"))

    def test_scheitert_der_zweite_dlc_ordner_bleibt_auch_der_erste_nicht(self) -> None:
        """Gemessen: zwei DLC, der zweite scheitert - der fertige erste blieb, und der naechste Lauf kopierte ihn noch einmal
        (nach zwei Laeufen ``addcont0`` bis ``addcont3``, die ersten beiden ohne Eintrag in der ``dlc_emu.ini``)."""
        spiel, _eins = self._spiel_mit_dlc()
        zwei = self.pfad("dlc", "UP0000-PPSA00003_00-DLCZWEI000000000-ac")
        _schreibe(os.path.join(zwei, "z.pak"), b"Z" * 4096)
        nachbarn = dlc_emu.nachbar_dlc(spiel)
        self.assertEqual(2, len(nachbarn))
        echt = shutil.copytree

        def zweiter_scheitert(quelle, ziel, *a, **kw):
            if os.path.normcase(quelle) == os.path.normcase(zwei):
                os.makedirs(ziel)
                raise shutil.Error([(quelle, ziel, "gesperrt")])
            return echt(quelle, ziel, *a, **kw)

        with mock.patch.object(dlc_emu.shutil, "copytree", side_effect=zweiter_scheitert):
            with self.assertRaises(OSError):
                dlc_emu.nachbarn_einbauen(spiel, nachbarn, lambda *a: None)
        self.assertEqual(["sce_sys/param.json"], _baum(spiel))
        self.assertEqual([], [n for n in os.listdir(spiel) if n.startswith("addcont")])
        fertig = dlc_emu.nachbarn_einbauen(spiel, nachbarn, lambda *a: None)
        self.assertEqual([("UP0000-PPSA00003_00-DLCEINS000000000", 0), ("UP0000-PPSA00003_00-DLCZWEI000000000", 1)], fertig)
        self.assertEqual(sorted(["addcont0", "addcont1"]), sorted(n for n in os.listdir(spiel) if n.startswith("addcont")))

    @unittest.skipUnless(sys.platform == "win32", "Lesesperre mit msvcrt gibt es nur unter Windows")
    def test_gesperrte_datei_im_dlc_ordner_wie_gemessen(self) -> None:
        import msvcrt
        spiel, nachbarn = self._spiel_mit_dlc()
        # Ein schon vorhandener Ordner des Anwenders bleibt unberuehrt; die Kopie bekaeme die Nummer 1.
        _schreibe(os.path.join(spiel, "addcont0", "eigen.pak"), b"vom Anwender")
        gesperrt = os.path.join(nachbarn[0][1], "unter", "b.pak")
        with open(gesperrt, "rb+") as sperre:
            msvcrt.locking(sperre.fileno(), msvcrt.LK_NBLCK, 4096)
            try:
                with self.assertRaises(OSError):
                    dlc_emu.nachbarn_einbauen(spiel, nachbarn, lambda *a: None)
            finally:
                sperre.seek(0)
                msvcrt.locking(sperre.fileno(), msvcrt.LK_UNLCK, 4096)
        self.assertEqual(sorted(["addcont0/eigen.pak", "sce_sys/param.json"]), _baum(spiel))
        self.assertEqual([("UP0000-PPSA00003_00-DLCEINS000000000", 1)], dlc_emu.nachbarn_einbauen(spiel, nachbarn, lambda *a: None))
        self.assertEqual(b"vom Anwender", _lies(os.path.join(spiel, "addcont0", "eigen.pak")))


# ---------------------------------------------------------------------------------------------------------------------
# L1, L2  Eigene Bibliotheken
# ---------------------------------------------------------------------------------------------------------------------
class EigeneBibliothekenTests(_Ordner):
    def setUp(self) -> None:
        super().setUp()
        self.werkzeug = self.pfad("werkzeug")
        _schreibe(os.path.join(self.werkzeug, "prosperopkg.exe"), b"MZ-huelle")
        _schreibe(os.path.join(self.werkzeug, "LibProsperoPkg.dll"), b"mitgeliefert")
        self.libs = self.pfad("libs")
        self.arbeit = self.pfad("arbeit")
        os.makedirs(self.arbeit)
        self.kopie = os.path.join(self.arbeit, eb.KOPIE_NAME)

    def test_nach_dem_tausch_gilt_sofort_die_arbeitskopie(self) -> None:
        urteil = {"taugt": False, "rufe": 0}

        def taugt(_ordner, programm="", **_kw):
            urteil["rufe"] += 1
            return (True, "") if urteil["taugt"] else (False, "Could not load file or assembly")

        with mock.patch.object(eb, "kopie_taugt", side_effect=taugt), self.assertLogs(eb.logger, level="WARNING"):
            _schreibe(os.path.join(self.libs, "LibProsperoPkg.dll"), b"eigene, passt nicht")
            self.assertEqual(self.werkzeug, eb.einsatzordner(self.werkzeug, self.arbeit, self.libs))
            self.assertEqual("Could not load file or assembly", eb.letzter_befund(self.arbeit))
            # Unveraendert noch einmal: weiter das mitgelieferte Werkzeug, und kein zweiter Selbsttest.
            self.assertEqual(self.werkzeug, eb.einsatzordner(self.werkzeug, self.arbeit, self.libs))
            self.assertEqual(1, urteil["rufe"])
            # Getauscht gegen eine taugliche: der Befund ist weg - und dieser Aufruf nimmt schon die Kopie.
            _schreibe(os.path.join(self.libs, "LibProsperoPkg.dll"), b"eigene, passt jetzt")
            urteil["taugt"] = True
            self.assertEqual(self.kopie, eb.einsatzordner(self.werkzeug, self.arbeit, self.libs))
            self.assertEqual("", eb.letzter_befund(self.arbeit))
            self.assertEqual(b"eigene, passt jetzt", _lies(os.path.join(self.kopie, "LibProsperoPkg.dll")))
            self.assertEqual(self.kopie, eb.einsatzordner(self.werkzeug, self.arbeit, self.libs))
            self.assertEqual(2, urteil["rufe"])

    def test_letzter_befund_bei_einem_merkzettel_der_kein_objekt_ist(self) -> None:
        os.makedirs(self.kopie)
        zettel = os.path.join(self.kopie, eb.MERKZETTEL)
        for inhalt in ("[]", "null", "7", '"text"', '[{"_untauglich": "x"}]'):
            with open(zettel, "w", encoding="utf-8") as fh:
                fh.write(inhalt)
            self.assertEqual("", eb.letzter_befund(self.arbeit), inhalt)
        with open(zettel, "w", encoding="utf-8") as fh:
            json.dump({"_fassung": eb.MERKZETTEL_FASSUNG, "_untauglich": "FileLoadException"}, fh)
        self.assertEqual("FileLoadException", eb.letzter_befund(self.arbeit))
        with open(zettel, "w", encoding="utf-8") as fh:
            fh.write("{kaputt")
        self.assertEqual("", eb.letzter_befund(self.arbeit))


if __name__ == "__main__":
    unittest.main()
