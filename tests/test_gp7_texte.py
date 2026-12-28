# -*- coding: utf-8 -*-
"""Gesamtpruefung 28.12.2026 (gp7) - Texte, die in jeder Sprache deutsch oder gar nicht ankamen.

* H1 Orbit Play, Knopf "Anleitung": Der Platzhalter ``name`` stiess mit dem ersten Parameter von ``_setzen`` zusammen (TypeError).
* H2 Downloads: Der Grund einer abgelehnten Adresse stand in jeder Sprache deutsch im Hinweisfenster.
* H3 App direkt installieren: Fehler und Hinweise im Bericht deutsch, dazu mit ae/oe/ue.
* H4 Archiv als Quelle: Der Grund eines Fehlers deutsch, auch bei vollem Laufwerk; ebenso die Saetze des Lesebaums (``spielbaum``).
* H5 BACKPORT und Signieren: Der Grund nach "Entpacken fehlgeschlagen:" und in den Fehlerlisten deutsch.
* H6 Die Vorabpruefung schrieb ihre internen Kennungen ("nicht_ascii") ins Protokoll.
* H7 Hinweise zitierten Knoepfe und Abschnitte, die im Fenster anders heissen (en/es/it).
"""
from __future__ import annotations

import ast
import importlib
import os
import re
import shutil
import struct
import sys
import tempfile
import textwrap
import unittest
import zipfile
from pathlib import Path
from types import SimpleNamespace
from unittest import mock

PROJEKT = Path(__file__).resolve().parent.parent
TESTS = Path(__file__).resolve().parent
for _pfad in (str(PROJEKT), str(TESTS)):
    if _pfad not in sys.path:
        sys.path.insert(0, _pfad)

import pruefumgebung                                             # noqa: E402
pruefumgebung.umlenken("gp7_texte")

import PS5ImageConverter_Pro_FINAL_revised as APP                # noqa: E402
from ps5_validator.utils import ampr_lz4pack                     # noqa: E402
from ps5_validator.utils import app_install                      # noqa: E402
from ps5_validator.utils import archiv_quelle                    # noqa: E402
from ps5_validator.utils import fake_signieren                   # noqa: E402
from ps5_validator.utils import i18n                             # noqa: E402
from ps5_validator.utils import konsole_ftp                      # noqa: E402
from ps5_validator.utils import prosperopkg                      # noqa: E402
from ps5_validator.utils import ps5_backport                     # noqa: E402
from ps5_validator.utils import spielbaum                        # noqa: E402
from ps5_validator.utils import ufs2_schreiber                   # noqa: E402
from ps5_validator.utils import vorabpruefung                    # noqa: E402
from ps5_validator.utils.i18n import STRINGS                     # noqa: E402
from test_app_install import _app_ordner, _fake_self             # noqa: E402

FREMD = ("en", "es", "it", "fr")
SPRACHEN = ("de",) + FREMD
QUELLE = PROJEKT / "PS5ImageConverter_Pro_FINAL_revised.py"

#: Woerter der deutschen Saetze dieser Module - keines darf in einer fremden Sprache stehen.
DEUTSCH = re.compile(
    r"(?i)\b(das|der|dem|den|ist|sind|hat|ein|eine|einer|einem|kein|keine|keinen|nicht|nichts|weder|noch|und|oder|auf|aus|mit|ohne|"
    r"für|fuer|zu|zum|über|ueber|wird|muss|muessten|müssten|lässt|laesst|trägt|traegt|gehört|gehoert|fehlt|gefunden|erwartet|Adresse|"
    r"Datei|Dateien|Dateiname|Dateinamen|Dateiende|Ordner|Spiel|Spielordner|Konsole|Kachel|Bild|Pfad|Platz|Abbild|Abbilder|Baum|Archiv|"
    r"lesbar|entpackbar|abgebrochen|verschlüsselt\w*|verschluesselt\w*|Kennung|Größe|Groesse|Blockgröße|Unbekannte|Ungültige|"
    r"Programmkopftabelle|Segmente|beschädigt|kürzer|kuerzer|endete|Zeitgrenze|Läuft)\b")
#: Umschrift statt Umlaut in einem deutschen Text des Fensters.
UMSCHRIFT = re.compile(r"(?i)traegt|laesst|gehoert|muesste|heissen|schluessel|schluesselt|oeffnen|ungewoehnlich|zurueck|gemeldet\?|"
                       r"autoritaet|gueltig|enthaelt|braeuchte|bloecke|stuerzt|oberflaeche|ueblichen|laeuft|zulaessig|groesse|beschaedigt")

#: Die Tabellen, deren Saetze ins Fenster kommen: Modul, Name der Tabelle, Praefix der Schluessel.
TABELLEN = (
    ("ps5_validator.utils.ps5_downloads", "SAETZE", "ftp.fehler."),
    ("ps5_validator.utils.archiv_quelle", "SAETZE", "ftp.fehler."),
    ("ps5_validator.utils.spielbaum", "SAETZE", "ftp.fehler."),
    ("ps5_validator.utils.ufs2_schreiber", "SAETZE", "ftp.fehler."),
    ("ps5_validator.utils.ps5_backport", "MELDUNGEN", "backportmod."),
    ("ps5_validator.utils.app_install", "MELDUNGEN", "appinstallmod."),
    ("ps5_validator.utils.prosperopkg", "MELDUNGEN", "prosperopkg."),
)


def _t(sprache: str):
    return lambda schluessel, **werte: i18n.translate(sprache, schluessel, **werte)


def _texte(sprache: str, meldungen: dict, praefix: str) -> "dict[str, str]":
    return {kennung: i18n.translate(sprache, praefix + kennung) for kennung in meldungen}


def _gui(sprache: str):
    """Programmobjekt ohne Fenster: nur Sprache und Protokoll."""
    gui = APP.PS5ConverterGUI.__new__(APP.PS5ConverterGUI)
    gui._current_language = sprache
    gui.protokoll = []
    gui._append_to_log = gui.protokoll.append
    gui._load_setting = lambda schluessel, vorgabe=None: vorgabe
    gui.root = None
    return gui



class _Fall(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = tempfile.mkdtemp(prefix="gp7_texte_")
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def fremd(self, sprache: str, text: str, *ohne: str) -> None:
        """``text`` ist uebersetzt: kein deutsches Wort, keine rohe Kennung, kein offener Platzhalter. ``ohne`` = Pfade darin."""
        for teil in ohne:
            text = text.replace(teil, "")
        self.assertTrue(text.strip(), sprache)
        if sprache == "fr":
            text = re.sub(r"(?i)\badresse\b", "", text)             # heisst auch franzoesisch so
        self.assertIsNone(DEUTSCH.search(text), "%s: %s" % (sprache, text))
        self.assertNotRegex(text, r"\{\w*\}|ftp\.fehler\.|backportmod\.|appinstallmod\.", sprache)


class H1StatuszeileTests(_Fall):
    baum = None

    @classmethod
    def setUpClass(cls) -> None:
        cls.baum = ast.parse(QUELLE.read_text(encoding="utf-8"))

    def _setzen(self):
        """``_setzen`` der Orbit-Play-Seite, aus dem Quelltext herausgeloest."""
        for knoten in ast.walk(self.baum):
            if isinstance(knoten, ast.FunctionDef) and knoten.name == "_setzen" \
                    and any(isinstance(k, ast.Name) and k.id == "zustand" for k in ast.walk(knoten)):
                umgebung = {"zustand": {}, "variablen": {}, "self": None, "tk": APP.tk}
                exec(compile(textwrap.dedent(ast.unparse(knoten)), "_setzen", "exec"), umgebung)   # noqa: S102 - eigener Quelltext
                return umgebung["_setzen"], umgebung["zustand"]
        self.fail("_setzen der Orbit-Play-Seite nicht gefunden")

    def test_die_fehlende_anleitung_ergibt_eine_meldung(self) -> None:
        setzen, zustand = self._setzen()
        setzen("app_status", "orbitplay.err_anleitung_fehlt", name="Orbit_Play.html")
        self.assertEqual({"app_status": ("orbitplay.err_anleitung_fehlt", {"name": "Orbit_Play.html"})}, zustand)
        for sprache in SPRACHEN:
            schluessel, werte = zustand["app_status"]
            self.assertIn("Orbit_Play.html", i18n.translate(sprache, schluessel, **werte))

    def test_kein_platzhalter_stoesst_mit_einem_parameter_zusammen(self) -> None:
        """Jeder Aufruf einer geschachtelten Funktion mit ``**werte``: Ein benannter Wert darf kein schon belegter Parameter sein."""
        gefunden = set()
        art = (ast.FunctionDef, ast.AsyncFunctionDef)
        for aussen in ast.walk(self.baum):
            if not isinstance(aussen, art):
                continue
            innen = {k.name: k for k in ast.walk(aussen) if k is not aussen and isinstance(k, art) and k.args.kwarg}
            for ruf in ast.walk(aussen) if innen else ():
                if not (isinstance(ruf, ast.Call) and isinstance(ruf.func, ast.Name) and ruf.func.id in innen):
                    continue
                a = innen[ruf.func.id].args
                belegt = {p.arg for p in a.args[:max(0, len(ruf.args) - len(a.posonlyargs))]}
                gefunden |= {(ruf.lineno, ruf.func.id, k.arg) for k in ruf.keywords if k.arg in belegt}
        self.assertEqual(set(), gefunden)


class H2DownloadTests(_Fall):
    FAELLE = (
        ("hallo", "http(s)"),
        ("https://example.com/x.pkg", "example.com"),
        ("http://gst.prod.dl.playstation.net/a/b.zip", ".pkg"),
        ("http://gst.prod.dl.playstation.net/a/b%20c.pkg", ""),
        ("http://gst.prod.dl.playstation.net/a/spiel.pkg", "Content"),
    )

    def _fenstertext(self, sprache: str, adresse: str) -> str:
        gui = _gui(sprache)
        with mock.patch.object(APP.messagebox, "showwarning") as fenster:
            self.assertEqual("ungueltig", gui._download_aufnehmen(adresse))
        return fenster.call_args.args[1]

    def test_jede_ablehnung_in_jeder_sprache(self) -> None:
        for adresse, merkmal in self.FAELLE:
            for sprache in FREMD:
                with self.subTest(adresse=adresse, sprache=sprache):
                    text = self._fenstertext(sprache, adresse).split("\n")[0]
                    self.fremd(sprache, text)
                    self.assertIn(merkmal.lower(), text.lower())


class H3AppInstallTests(_Fall):
    def _saetze(self, sprache: str) -> "list[str]":
        """Alle Saetze beider Berichte und des Sendens, wie das Fenster sie bekommt."""
        texte = _texte(sprache, app_install.MELDUNGEN, "appinstallmod.")
        saetze: "list[str]" = []

        def sammeln(ergebnis) -> None:
            saetze.extend(ergebnis[1] + ergebnis[2])

        def ordner(name: str, **wie) -> str:
            basis = os.path.join(self.tmp, sprache, name)
            os.makedirs(basis, exist_ok=True)
            return _app_ordner(basis, **wie)

        def eboot(pfad: str, daten: bytes) -> str:
            Path(pfad, "eboot.bin").write_bytes(daten)
            return pfad

        def param(pfad: str, text: str) -> str:
            Path(pfad, "sce_sys", "param.json").write_text(text, encoding="utf-8")
            return pfad

        sammeln(app_install.pruefen(eboot(ordner("roh", kennung="NPXS40000", icon=False), b"\x7fELF" + bytes(60)), texte=texte))
        sammeln(app_install.pruefen(eboot(ordner("nichts", kennung="kurz"), b"nichts"), texte=texte))
        for name, wie in (("sony", {"authority_id": 0x4500000000000001}), ("sdk", {"authority_id": 0x3800000000000022}),
                          ("zu", {"verschluesselt": True})):
            pfad = ordner(name)
            _fake_self(os.path.join(pfad, "eboot.bin"), **wie)
            sammeln(app_install.pruefen(pfad, texte=texte))
        with mock.patch.object(app_install.self_reader, "read_self", side_effect=ValueError("read error")):
            sammeln(app_install.pruefen(ordner("defekt"), texte=texte))
        sammeln(app_install.pruefen(param(ordner("ohne"), "{}"), texte=texte))
        with self.assertRaises(app_install.AppInstallFehler) as liste:
            app_install.pruefen(param(ordner("liste"), "[]"), texte=texte)
        saetze.append(str(liste.exception))
        sammeln(app_install.deeplink_pruefen("", "Test", "http://127.0.0.1/", texte=texte))
        sammeln(app_install.deeplink_pruefen("abc", "Test", "ftp://x", "C:/x/icon.png", texte=texte))
        sammeln(app_install.deeplink_pruefen("NPXS40000", "Test", "https://example.com/", texte=texte))
        saetze.append(app_install.antwort_beurteilen("", texte=texte)[1])
        with mock.patch.object(app_install.os.path, "isfile", return_value=False), \
                self.assertRaises(app_install.AppInstallFehler) as fehlt:
            app_install.payload_finden(texte=texte)
        saetze.append(str(fehlt.exception))
        return saetze

    def test_beide_berichte_in_jeder_sprache(self) -> None:
        for sprache in FREMD:
            saetze = self._saetze(sprache)
            self.assertGreaterEqual(len(saetze), 22, saetze)
            for satz in saetze:
                with self.subTest(sprache=sprache, satz=satz):
                    self.fremd(sprache, satz)

    def test_auf_deutsch_mit_umlauten(self) -> None:
        for satz in self._saetze("de") + list(app_install.MELDUNGEN.values()):
            with self.subTest(satz=satz):
                self.assertIsNone(UMSCHRIFT.search(satz), satz)


class H4ArchivTests(_Fall):
    def _app(self, sprache: str):
        gui = _gui(sprache)
        gui._archiv_wurzeln = lambda: []
        gui._get_runtime_temp_dir = lambda: self.tmp
        gui._temp_ordner_anlegen = lambda vorsatz, basis: tempfile.mkdtemp(prefix=vorsatz, dir=basis)
        gui._archiv_weitere_passwoerter = lambda: []
        gui._archiv_strom_gewaehlt = lambda: True
        gui._archiv_schatten = {}
        return gui

    def _entpacken(self, sprache: str, archiv: Path, schatten: bool = False) -> "tuple[str, list[str]]":
        gui = self._app(sprache)
        with mock.patch.object(APP.temp_instanzen, "anmelden"):
            _wurzel, _ordner, fehler = gui._archiv_blockierend_entpacken(str(archiv), schatten=schatten)
        return fehler, gui.protokoll

    def test_ein_kaputtes_zip(self) -> None:
        archiv = Path(self.tmp, "x.zip")
        archiv.write_bytes(b"kaputt" * 50)
        for sprache in FREMD:
            with self.subTest(sprache=sprache):
                fehler, _protokoll = self._entpacken(sprache, archiv)
                self.assertIn("ZIP", fehler)
                self.fremd(sprache, fehler)

    def test_zu_wenig_platz_nennt_die_groessen_wie_im_fenster(self) -> None:
        archiv = Path(self.tmp, "x.zip")
        with zipfile.ZipFile(archiv, "w", zipfile.ZIP_DEFLATED) as z:
            z.writestr("sce_sys/param.json", "{}")
            z.writestr("gross.bin", bytes(5 << 20))
        with mock.patch.object(archiv_quelle.shutil, "disk_usage", return_value=SimpleNamespace(free=3 << 20)):
            for sprache in SPRACHEN:
                with self.subTest(sprache=sprache):
                    fehler, _protokoll = self._entpacken(sprache, archiv)
                    self.assertIn(APP.PS5ConverterGUI._fmt_bytes(3 << 20), fehler)
                    self.assertIn(APP.PS5ConverterGUI._fmt_bytes(archiv_quelle.PLATZ_RESERVE), fehler)
                    self.assertNotIn(str(3 << 20), fehler)
                    if sprache != "de":
                        self.fremd(sprache, fehler)

    def test_7zip_meldet_einen_fehler_oder_startet_nicht(self) -> None:
        archiv = Path(self.tmp, "x.7z")
        archiv.write_bytes(b"7z")
        for sprache in FREMD:
            with self.subTest(sprache=sprache), mock.patch.object(archiv_quelle, "siebenzip_suchen", return_value="7z"), \
                    mock.patch.object(archiv_quelle.subprocess, "Popen", side_effect=OSError("exec format error")):
                fehler, _protokoll = self._entpacken(sprache, archiv)
                self.assertIn("7-Zip", fehler)
                self.assertIn("exec format error", fehler)
                self.fremd(sprache, fehler)
            exc = archiv_quelle.ArchivFehler.aus("archiv_7zip_meldet", code=2, ausgabe="Can't open as archive")
            text = konsole_ftp.fehler_text(exc, _t(sprache))
            self.assertIn("Can't open as archive", text)
            self.fremd(sprache, text)

    def test_ein_archiv_ohne_spiel_im_direkten_lesen(self) -> None:
        archiv = Path(self.tmp, "x.zip")
        with zipfile.ZipFile(archiv, "w") as z:
            z.writestr("liesmich.txt", "x")
        for sprache in FREMD:
            with self.subTest(sprache=sprache):
                _fehler, protokoll = self._entpacken(sprache, archiv, schatten=True)
                zeile = [z for z in protokoll if "param.json" in z]
                self.assertEqual(1, len(zeile), protokoll)
                self.fremd(sprache, zeile[0])

    def test_der_lesebaum_eines_abbilds(self) -> None:
        pfad = Path(self.tmp, "x.exfat")
        pfad.write_bytes(bytes(4096))
        baum = spielbaum.ExfatBaum(str(pfad), mkpfs_ordner=str(PROJEKT / "MkPFS-1.1.0"))
        self.addCleanup(baum.schliessen)
        with self.assertRaises(spielbaum.BaumFehler) as ctx:
            baum.dateien()
        self.assertIn("exFAT-Abbild nicht lesbar", str(ctx.exception))
        speicher = spielbaum.BaumFehler.aus("baum_datei", datei="a/b.bin", grund=spielbaum._fehlertext(MemoryError()))
        for sprache in FREMD:
            with self.subTest(sprache=sprache):
                gui = _gui(sprache)
                self.fremd(sprache, gui._ftp_fehler_text(ctx.exception))
                text = gui._ftp_fehler_text(speicher)
                self.assertTrue(text.startswith("a/b.bin"), text)
                self.fremd(sprache, text)

    def test_ein_lesefehler_durch_den_packer_hindurch(self) -> None:
        """``ampr_lz4pack`` und ``ampr_zstdpack`` reichen den Lesefehler mit gleichem Text weiter (``raise ... from``)."""
        ursache = spielbaum.BaumFehler("x.bin ist kuerzer als gemeldet (3 von 5 Bytes)", art="baum_kuerzer",
                                       werte={"datei": "x.bin", "ist": 3, "soll": 5})
        exc = ampr_lz4pack.Lz4PackFehler(str(ursache))
        exc.__cause__ = ursache
        for sprache in FREMD:
            with self.subTest(sprache=sprache):
                text = _gui(sprache)._zstd_fehler_text(exc)
                self.assertIn("x.bin", text)
                self.fremd(sprache, text)


class RoheAusnahmeTests(_Fall):
    """Nachtrag zu H4: ``self._t(schluessel, v0=exc)`` setzte an vielen Stellen den deutschen Satz der Ausnahme in jede Sprache ein."""

    FAELLE = (lambda: spielbaum.BaumFehler.aus("baum_kuerzer", datei="eboot.bin", ist=40, soll=100),
              lambda: ufs2_schreiber.Ufs2SchreibFehler.aus("ufs2_kuerzer", datei="eboot.bin", ist=40, soll=100))

    def test_der_grund_steht_in_der_sprache_des_fensters(self) -> None:
        for bauen in self.FAELLE:
            for sprache in SPRACHEN:
                if sprache == "de":
                    continue
                gui = _gui(sprache)
                for text in (gui._t("log.ffpkg_strom_fehler", v0=bauen()), gui._t("log.auto.0239", v0=bauen()),
                             gui._fehlertext_der_ausnahme(bauen())):
                    with self.subTest(sprache=sprache, text=text):
                        self.assertIn("eboot.bin", text)
                        self.assertNotRegex(text, "ist (kuerzer|kürzer)|gemeldet")

    def test_eine_ausnahme_ohne_text_laesst_den_satz_nicht_leer(self) -> None:
        gui = _gui("de")
        self.assertIn("EOFError", gui._t("log.auto.0239", v0=EOFError()))
        self.assertIn("kein Platz", gui._t("log.auto.0239", v0=OSError("kein Platz")))

    def test_ein_echter_bau_mit_zu_kurzer_datei(self) -> None:
        with tempfile.TemporaryDirectory() as ordner:
            plan = ufs2_schreiber.planen([("eboot.bin", 100, lambda: iter([b"x" * 40]))])
            with self.assertRaises(ufs2_schreiber.Ufs2SchreibFehler) as ctx:
                plan.schreiben(os.path.join(ordner, "x.ffpkg"))
        self.assertIn("shorter than reported", _gui("en")._t("log.ffpkg_strom_fehler", v0=ctx.exception))


class H5BackportTests(_Fall):
    @staticmethod
    def _self_ohne_elf() -> bytes:
        daten = bytearray(0x400)
        struct.pack_into("<I", daten, 0, ps5_backport.MAGIC_SELF_A)
        return bytes(daten)

    def test_die_ergebnisspalte(self) -> None:
        for sprache in FREMD:
            with self.subTest(sprache=sprache):
                texte = _texte(sprache, ps5_backport.MELDUNGEN, "backportmod.")
                kennung, _neu, grund = ps5_backport.datei_verarbeiten(
                    self._self_ohne_elf(), ziel_ps5=0x04000031, ziel_ps4=0x09040001, texte=texte)
                self.assertEqual(ps5_backport.ERG_FEHLER, kennung)
                self.fremd(sprache, grund)

    def test_elf_zu_eboot_und_die_auswahl(self) -> None:
        def fehler(rufe) -> ps5_backport.BackportFehler:
            with self.assertRaises(ps5_backport.BackportFehler) as ctx:
                rufe()
            return ctx.exception

        faelle = (fehler(lambda: ps5_backport.elf_signieren(b"\x7fELF")),
                  fehler(lambda: ps5_backport.elf_signieren(b"\x7fELF" + bytes(80))),
                  fehler(lambda: ps5_backport.self_zu_elf(b"x")),
                  fehler(lambda: ps5_backport.self_zu_elf(bytes(64))),
                  fehler(lambda: ps5_backport.sdk_paar(99)),
                  fehler(lambda: ps5_backport.sdk_lesen(bytes(80))),
                  fehler(lambda: ps5_backport.einfuegen_ordner_pfad(self.tmp, "x", 4)))
        self.assertIsInstance(faelle[5], ps5_backport.SdkNichtGefunden)
        for exc in faelle:
            for sprache in FREMD:
                with self.subTest(sprache=sprache, satz=str(exc)):
                    self.fremd(sprache, _gui(sprache)._kennung_fehler_text(exc))

    def test_eigene_zielwerte(self) -> None:
        werte = {"backport_sdk_ps5": "0x4", "backport_verlangte_fw": "4.5"}
        for sprache in FREMD:
            with self.subTest(sprache=sprache):
                gui = _gui(sprache)
                gui._load_setting = lambda schluessel, vorgabe=None: werte.get(schluessel, vorgabe)
                text = gui._backport_eigene_fehler()
                self.assertIn("0x4", text)
                self.assertIn("4.5", text)
                self.fremd(sprache, text)

    def test_die_liste_beim_signieren(self) -> None:
        kopf = bytearray(b"\x7fELF" + bytes(80))
        struct.pack_into("<H", kopf, 0x10, fake_signieren.ET_SCE_EXEC_ASLR)
        Path(self.tmp, "eboot.bin").write_bytes(kopf)
        ergebnis = fake_signieren.signieren(self.tmp, ["eboot.bin", "../raus.bin"])
        with mock.patch.object(fake_signieren, "GROESSE_MAX", 10):
            zu_gross = fake_signieren.signieren(self.tmp, ["eboot.bin"])
        gruende = [grund for _rel, grund in ergebnis.fehler + zu_gross.fehler]
        self.assertEqual(3, len(gruende), gruende)
        for sprache in FREMD:
            for grund in gruende:
                with self.subTest(sprache=sprache, satz=str(grund)):
                    self.fremd(sprache, konsole_ftp.meldung_text(grund, _t(sprache), APP.PS5ConverterGUI._fmt_bytes))
        self.assertTrue(konsole_ftp.meldung_text(gruende[2], _t("de"), APP.PS5ConverterGUI._fmt_bytes).endswith("(84 B)"))


class H6VorabTests(_Fall):
    def test_jede_kennung_hat_einen_namen(self) -> None:
        baum = ast.parse(Path(vorabpruefung.__file__).read_text(encoding="utf-8"))
        arten = set()
        for ruf in ast.walk(baum):
            if isinstance(ruf, ast.Call) and getattr(ruf.func, "id", "") in ("_befund", "Befund"):
                for wert in ruf.args[:1] + [k.value for k in ruf.keywords if k.arg == "art"]:
                    if isinstance(wert, ast.Constant):
                        arten.add(wert.value)
        self.assertGreaterEqual(len(arten), 7, arten)
        for art in sorted(arten):
            eintrag = STRINGS.get("preflight.vorab_art_" + art, {})
            for sprache in SPRACHEN:
                with self.subTest(art=art, sprache=sprache):
                    self.assertTrue(eintrag.get(sprache))
                    self.assertNotIn("_", eintrag[sprache])

    def test_das_protokoll_nennt_den_namen(self) -> None:
        quelle = Path(self.tmp, "Spiel")
        (quelle / "sce_sys").mkdir(parents=True)
        (quelle / "sce_sys" / "param.json").write_bytes(b"{}")
        (quelle / "Caf\u00e9.bin").write_bytes(b"c")
        for sprache in SPRACHEN:
            with self.subTest(sprache=sprache):
                gui = _gui(sprache)
                gui._extract_embedded_mkpfs = lambda: str(PROJEKT / "MkPFS-1.1.0")
                gui._vorab_befunde("pack_folder", str(quelle), self.tmp, "exfat")
                gui._vorab_log_ausgeben()
                kopf = [z for z in gui.protokoll if z.startswith("[")]
                self.assertEqual(1, len(kopf), gui.protokoll)
                self.assertNotIn("_", kopf[0])
                self.assertIn(STRINGS["preflight.vorab_art_nicht_ascii"][sprache], kopf[0])


class H7ZitatTests(unittest.TestCase):
    ZITAT = re.compile(r"„([^“”\"]{2,70})[“”\"]|“([^”]{2,70})”|«\s?([^»]{2,70}?)\s?»|\"([^\"]{2,70})\"")
    #: Zitate, die keine Beschriftung meinen.
    AUSNAHMEN = {
        "ps5pkg.forge_punkt_drm": "Zitiert die Werte des Felds applicationDrmType (standard, free, upgradable), keine Beschriftung.",
        "ps5pkg.log_console_cancelled": "Zitiert die Rueckfrage ps5pkg.ask_console_exists, nicht den Knopf action.resume.",
    }

    @staticmethod
    def _form(text: str) -> str:
        text = re.sub(r"\s+", " ", text.replace("\u00a0", " ").strip().rstrip(".… :"))
        return re.sub(r"^\W+", "", text).strip().lower()

    def _zitate(self, text: str) -> "list[str]":
        return [self._form(next(teil for teil in treffer if teil)) for treffer in self.ZITAT.findall(text)]

    def test_zitierte_beschriftungen_heissen_wie_im_fenster(self) -> None:
        """Ist ein deutsches Zitat gleich einer Beschriftung, zitiert jede Sprache deren Uebersetzung."""
        beschriftung: "dict[str, list[str]]" = {}
        for schluessel, eintrag in STRINGS.items():
            if len(eintrag["de"]) <= 70:
                beschriftung.setdefault(self._form(eintrag["de"]), []).append(schluessel)
        falsch = []
        for schluessel, eintrag in STRINGS.items():
            for zitat in self._zitate(eintrag["de"]) if schluessel not in self.AUSNAHMEN else ():
                if not zitat or zitat not in beschriftung:
                    continue
                for sprache in FREMD:
                    soll = {self._form(STRINGS[k][sprache]) for k in beschriftung[zitat]}
                    ist = self._form(eintrag[sprache])
                    # auch ohne Anfuehrungszeichen; "Stored" genuegt fuer "Stored (uncompressed)"
                    if not any(s in ist or s.split(" (")[0] in self._zitate(eintrag[sprache]) for s in soll):
                        falsch.append((schluessel, sprache, zitat, sorted(soll)))
        self.assertEqual([], falsch)


class ProsperopkgTests(_Fall):
    def test_beide_abbrueche_in_jeder_sprache(self) -> None:
        for sprache in FREMD:
            texte = _texte(sprache, prosperopkg.MELDUNGEN, "prosperopkg.")
            with self.subTest(sprache=sprache), mock.patch.object(prosperopkg, "werkzeug_finden", return_value=sys.executable):
                with self.assertRaises(prosperopkg.ProsperoFehler) as ctx:
                    prosperopkg._laufen_lassen(["-c", "import time; time.sleep(30)"], zeitgrenze=0.6, texte=texte)
                self.fremd(sprache, str(ctx.exception))
                with mock.patch.object(prosperopkg, "_laufen_lassen", return_value=(5, ["crash"])), \
                        self.assertRaises(prosperopkg.ProsperoFehler) as ctx:
                    prosperopkg.paket_lesen("x.pkg", texte=texte)
                self.assertIn("crash", str(ctx.exception))
                self.fremd(sprache, str(ctx.exception))


class TabellenTests(_Fall):
    """Alle Saetze der Tabellen, auch die, die hier kein Fall ausloest."""

    def test_gleiche_platzhalter_und_keine_deutschen_reste(self) -> None:
        platz = re.compile(r"\{(\w+)\}")
        for modulname, name, praefix in TABELLEN:
            tabelle = getattr(importlib.import_module(modulname), name)
            for kennung, satz in tabelle.items():
                eintrag = STRINGS.get(praefix + kennung, {})
                felder = set(platz.findall(satz))
                self.assertFalse(felder & {"self", "key", "language", "art", "texte", "kennung"}, (modulname, kennung))
                for sprache in SPRACHEN:
                    with self.subTest(modul=modulname, kennung=kennung, sprache=sprache):
                        self.assertEqual(felder, set(platz.findall(eintrag.get(sprache, "-"))))
                        text = i18n.translate(sprache, praefix + kennung, **{f: "7" for f in felder})
                        if sprache == "de":
                            self.assertIsNone(UMSCHRIFT.search(text), text)
                        else:
                            self.fremd(sprache, text)

    def test_jede_ausnahme_traegt_ihre_kennung(self) -> None:
        """Kein ``raise`` mit festem Satz mehr in den vier Modulen - nur ``Klasse.aus(...)`` (erlaubt: ein Text aus einer Variablen)."""
        erlaubt = {"Lesebaum ist geschlossen", "MkPFS nicht gefunden: %s"}      # nur nach einem Abbruch / ohne MkPFS gibt es kein Programm
        gefunden = []
        for datei in ("ps5_downloads", "archiv_quelle", "spielbaum", "archiv_baum", "ps5_backport", "fake_signieren", "ps4_paket_signieren"):
            baum = ast.parse((PROJEKT / "ps5_validator" / "utils" / (datei + ".py")).read_text(encoding="utf-8"))
            for ruf in ast.walk(baum):
                if not (isinstance(ruf, ast.Call) and ruf.args):
                    continue
                klasse = getattr(ruf.func, "attr", "") or getattr(ruf.func, "id", "")
                if klasse not in ("BaumFehler", "ArchivFehler", "PasswortFehler", "BackportFehler", "SdkNichtGefunden",
                                  "DownloadAdresseUngueltig"):
                    continue
                texte = {k.value for k in ast.walk(ruf.args[0]) if isinstance(k, ast.Constant) and isinstance(k.value, str)}
                if texte - erlaubt - {"Bad password for file %s", " | "}:       # so meldet es ``zipfile``; Ausgabe von 7-Zip
                    gefunden.append((datei, ruf.lineno, sorted(texte)))
        self.assertEqual([], gefunden)

    def test_die_anzeigestellen_uebersetzen_den_grund(self) -> None:
        """An diesen Stellen stand ``error=exc`` bzw. ``str(exc)``: Der Grund muss durch einen Uebersetzer gehen."""
        stellen = {"downloads.invalid_message": "error", "quelle.archiv_strom_nicht": "grund", "log.exfat_strom_alter_weg": "error",
                   "log.exfat_strom_lesefehler": "error", "main.integrate_backport_bad_fw": "error", "main.fake_fehler": "error",
                   "elf_eboot.sign_failed": "error", "backport.korr_fehler": "fehler", "backport.row_unreadable": "error"}
        gesehen = set()
        for ruf in ast.walk(ast.parse(QUELLE.read_text(encoding="utf-8"))):
            if not (isinstance(ruf, ast.Call) and getattr(ruf.func, "attr", "") == "_t" and ruf.args
                    and isinstance(ruf.args[0], ast.Constant) and ruf.args[0].value in stellen):
                continue
            schluessel = ruf.args[0].value
            wert = next(ast.unparse(k.value) for k in ruf.keywords if k.arg == stellen[schluessel])
            with self.subTest(schluessel=schluessel, zeile=ruf.lineno):
                if schluessel == "backport.korr_fehler" and any(
                        k.arg == "datei" and isinstance(k.value, ast.Constant) for k in ruf.keywords):
                    continue                                    # jede andere Ausnahme des ganzen Laufs, Systemtext
                self.assertRegex(wert, r"_fehler_text\(|meldung_text\(|self\._t\(")
            gesehen.add(schluessel)
        self.assertEqual(set(stellen), gesehen)


if __name__ == "__main__":
    unittest.main()
