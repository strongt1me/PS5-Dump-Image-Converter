#!/usr/bin/env python3
"""Sichert den Riegel gegen das Zerschiessen gepackter AMPR-Asset-Packs ab.

Seit Fassung 0.4.2.1 (06.09.2026) kann der AMPR EMU Spieldaten in ``.pak``
Baender packen. Ausgeliefert wird dann ein Buendel aus ``ampr_emu.index``,
``ampr_assets.index``, dessen ``.runtime`` und den Baendern - alle mit **einer
gemeinsamen Build-ID**. Die fileIds im Pack-Manifest sind die Satznummern aus
den AMPRIDX3-Saetzen, also aus genau dem Index, den dieses Programm nach jedem
Einbau des AMPR EMU neu baut.

Ein Neubau vergibt diese Nummern neu. Danach zeigt das Manifest ins Leere und
der AMPR EMU meldet "fileId and path disagree". Wurden die Quelldateien beim
Packen entfernt (``remove-packed-sources``), kennt der neue Index sie
ueberhaupt nicht mehr - dann ist nichts mehr zu retten.

Geprueft werden drei Dinge:

1. **Die Erkennung unterscheidet drei Zustaende**, nicht zwei: gefunden, nicht
   gefunden, und *nicht nachsehbar*. Der dritte ist der wichtige. Ein Leser,
   der einen Fehler zu "nicht gefunden" macht, meldet dem Anwender guten
   Gewissens, es sei alles in Ordnung, obwohl er nie hingesehen hat. Dieselbe
   Falle steckte in der AMPR-Anzeige (siehe test_ampr_anzeige).
2. **Ohne Asset-Schicht wird nicht gefragt.** Ein Riegel, der bei jedem
   normalen Spiel ein Fenster aufmacht, wird weggeklickt und schuetzt dann
   niemanden mehr.
3. **Jede Stelle, die einen Index baut, geht durch den Riegel.** Das prueft
   ein Waechter ueber den Syntaxbaum: Er sucht die Aufrufe selbst, statt sich
   auf eine gepflegte Liste zu verlassen. Eine sechste Baustelle faellt damit
   auf, sobald sie entsteht.
"""

from __future__ import annotations

import ast
import os
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import pruefumgebung  # noqa: E402

pruefumgebung.umlenken()

import PS5ImageConverter_Pro_FINAL_revised as hauptprogramm  # noqa: E402

GUI = hauptprogramm.PS5ConverterGUI
QUELLE = ROOT / "PS5ImageConverter_Pro_FINAL_revised.py"


class _Attrappe:
    """Das Noetigste einer GUI, ohne Tk.

    Die geprueften Methoden fassen nur Klassenkonstanten, ``_t`` und die
    beiden CLI-Merker an - eine echte Oberflaeche waere hier nur Ballast und
    wuerde den Lauf an eine Anzeige binden.
    """

    _AMPR_ASSET_DATEIEN = GUI._AMPR_ASSET_DATEIEN
    _AMPR_ASSET_ENDUNG = GUI._AMPR_ASSET_ENDUNG
    _AMPR_ASSET_VORSILBE = GUI._AMPR_ASSET_VORSILBE

    # Als classmethod uebernehmen, nicht als Funktion: Sie liest die beiden
    # Konstanten ueber cls, und die stehen hier daneben.
    _ist_ampr_asset_datei = GUI.__dict__["_ist_ampr_asset_datei"]
    _ampr_asset_pack_vorhanden = GUI._ampr_asset_pack_vorhanden
    _ampr_index_neubau_erlaubt = GUI._ampr_index_neubau_erlaubt
    _ampr_index_neubau_erlaubt_roh = GUI._ampr_index_neubau_erlaubt_roh

    def __init__(self, *, cli: bool = False, trotzdem: bool = False):
        self._cli_mode = cli
        self._cli_ampr_assets = trotzdem
        self.protokoll: list[str] = []
        self.gefragt = 0

    def _t(self, schluessel, **werte):
        return schluessel

    def _append_to_log(self, text):
        self.protokoll.append(str(text))

    def _ask_yesno_threadsafe(self, titel, text, default_yes=True):
        self.gefragt += 1
        return False


class ErkennungTests(unittest.TestCase):
    """Was zaehlt als Asset-Schicht - und was heisst "nicht nachsehbar"?"""

    def test_namen_werden_erkannt(self):
        for name in ("ampr_assets.index", "AMPR_ASSETS.INDEX",
                     "ampr_assets.index.runtime", "ampr_pack_0000.pak",
                     "AMPR_ZSTD-000.PAK", "/app0/ampr_assets.index",
                     r"C:\spiel\ampr_pack_0001.pak"):
            with self.subTest(name=name):
                self.assertTrue(GUI._ist_ampr_asset_datei(name), name)

    def test_gegenprobe_normale_namen(self):
        """Sonst pruefte der Test oben nur, dass irgendetwas True liefert."""
        # Eine .pak des Spiels (Capcom, Unreal) ist keine Schicht: Bis zum 30.12.2026 galt so ein Spiel als schon gepackt.
        for name in ("re_chunk_000.pak", "pakchunk0-ps5.pak", "data.PAK", "ampr_emu.index", "eboot.bin", "libSceAmpr.sprx",
                     "param.json", "paket.pkg", "", "ampr_assets.index.crc"):
            with self.subTest(name=name):
                self.assertFalse(GUI._ist_ampr_asset_datei(name), name)

    def test_ordner_ohne_schicht(self):
        with tempfile.TemporaryDirectory() as ordner:
            Path(ordner, "eboot.bin").write_bytes(b"x")
            Path(ordner, "ampr_emu.index").write_bytes(b"x")
            self.assertIs(_Attrappe()._ampr_asset_pack_vorhanden(ordner), False)

    def test_ordner_mit_schicht(self):
        with tempfile.TemporaryDirectory() as ordner:
            Path(ordner, "ampr_assets.index").write_bytes(b"x")
            self.assertIs(_Attrappe()._ampr_asset_pack_vorhanden(ordner), True)

    def test_ordner_mit_band(self):
        with tempfile.TemporaryDirectory() as ordner:
            Path(ordner, "ampr_pack_0000.pak").write_bytes(b"x")
            self.assertIs(_Attrappe()._ampr_asset_pack_vorhanden(ordner), True)

    def test_nicht_nachsehbar_ist_nicht_nein(self):
        """Der Kern der Sache.

        Ein Pfad, der kein Ordner ist, muss ``None`` liefern - nicht ``False``.
        Mit ``glob`` oder ``is_file`` waere hier stillschweigend "nichts
        gefunden" herausgekommen, und der Riegel haette nie gegriffen.
        """
        with tempfile.TemporaryDirectory() as ordner:
            datei = Path(ordner, "keine_ordner.txt")
            datei.write_bytes(b"x")
            self.assertIsNone(_Attrappe()._ampr_asset_pack_vorhanden(str(datei)))
            self.assertIsNone(_Attrappe()._ampr_asset_pack_vorhanden(
                os.path.join(ordner, "gibt-es-nicht")))
            self.assertIsNone(_Attrappe()._ampr_asset_pack_vorhanden(""))

    def test_glob_haette_den_fehler_verschluckt(self):
        """Gegenprobe zur Bauart, nicht zum Ergebnis.

        Belegt, dass die Wahl von ``os.scandir`` kein Geschmacksurteil ist:
        Dieselbe Frage mit ``glob`` beantwortet, verschluckt den Fehler.
        """
        import glob as glob_modul
        with tempfile.TemporaryDirectory() as ordner:
            datei = Path(ordner, "keine_ordner.txt")
            datei.write_bytes(b"x")
            self.assertEqual(glob_modul.glob(str(datei / "*.pak")), [],
                             "glob meldet hier eine leere Liste statt eines "
                             "Fehlers - deshalb scandir")


class RiegelTests(unittest.TestCase):
    """Wann wird gefragt, wann nicht, und was passiert ohne Fenster?"""

    def test_ohne_schicht_wird_nicht_gefragt(self):
        with tempfile.TemporaryDirectory() as ordner:
            Path(ordner, "eboot.bin").write_bytes(b"x")
            app = _Attrappe()
            self.assertTrue(app._ampr_index_neubau_erlaubt(ordner))
            self.assertEqual(app.gefragt, 0,
                             "Ein Riegel, der bei jedem normalen Spiel fragt, "
                             "wird weggeklickt und schuetzt dann nichts mehr.")

    def test_mit_schicht_wird_gefragt(self):
        with tempfile.TemporaryDirectory() as ordner:
            Path(ordner, "ampr_assets.index").write_bytes(b"x")
            app = _Attrappe()
            self.assertFalse(app._ampr_index_neubau_erlaubt(ordner))
            self.assertEqual(app.gefragt, 1)

    def test_unlesbar_wird_auch_gefragt(self):
        """"Konnte nicht nachsehen" fuehrt zur Frage, nicht zum Durchwinken."""
        with tempfile.TemporaryDirectory() as ordner:
            datei = Path(ordner, "keine_ordner.txt")
            datei.write_bytes(b"x")
            app = _Attrappe()
            self.assertFalse(app._ampr_index_neubau_erlaubt(str(datei)))
            self.assertEqual(app.gefragt, 1)

    def test_cli_baut_ohne_schalter_nicht(self):
        with tempfile.TemporaryDirectory() as ordner:
            Path(ordner, "ampr_pack_0000.pak").write_bytes(b"x")
            app = _Attrappe(cli=True)
            self.assertFalse(app._ampr_index_neubau_erlaubt(ordner))
            self.assertEqual(app.gefragt, 0, "im CLI gibt es kein Fenster")
            self.assertIn("ampr.assets_cli_skipped", app.protokoll)

    def test_cli_mit_schalter_baut(self):
        with tempfile.TemporaryDirectory() as ordner:
            Path(ordner, "ampr_pack_0000.pak").write_bytes(b"x")
            app = _Attrappe(cli=True, trotzdem=True)
            self.assertTrue(app._ampr_index_neubau_erlaubt(ordner))
            self.assertIn("ampr.assets_cli_allowed", app.protokoll)

    def test_ja_schalter_entscheidet_das_nicht_mit(self):
        """``--ja`` darf den Riegel nicht mitentscheiden.

        Im CLI-Betrieb ersetzt ``_run_cli`` ``messagebox.askyesno`` durch eine
        Funktion, die stets ``--ja`` zurueckgibt. Genau deshalb liest der
        Riegel einen **eigenen** Merker - sonst wuerde ein Schalter fuer
        Ueberschreib-Rueckfragen nebenbei ein Spiel unbrauchbar machen.
        """
        quelle = QUELLE.read_text(encoding="utf-8")
        self.assertIn("_cli_ampr_assets", quelle)
        baum = ast.parse(quelle)
        gefunden = False
        for knoten in ast.walk(baum):
            if (isinstance(knoten, ast.FunctionDef)
                    and knoten.name == "_ampr_index_neubau_erlaubt_roh"):
                text = ast.unparse(knoten)
                gefunden = True
                self.assertIn("_cli_ampr_assets", text)
                for verboten in ("_cli_yes", "cli_ja", "args.ja"):
                    self.assertNotIn(verboten, text)
        self.assertTrue(gefunden, "Die Rueckfrage-Methode heisst nicht mehr so "
                                  "- dieser Test misst dann nichts.")


class IndexWieBeimEntwicklerTests(unittest.TestCase):
    """Unser ``ampr_emu.index`` muss byteweise dem Skript des Entwicklers gleichen.

    Vorlage ist ``AMPR_PackTools-4.0/build_ampr_index.py`` - das Werkzeug, mit
    dem die Anleitung des AMPR-EMU-Entwicklers den Index baut. Bis zum
    07.09.2026 hielt dieser Test unseren Schreiber gegen den aus MkPFS, und
    die beiden waren sich einig - beide aber nicht mit der Vorlage: Sie
    falteten mit ``str.lower()`` und hashten Codepunkte statt UTF-8-Bytes.
    Bei reinen ASCII-Pfaden faellt das nicht auf (gemessen an Ghost of Yotei,
    84.217 Dateien, byte-gleich); jeder Pfad mit Umlaut, Makron oder
    japanischen Zeichen bekam aber einen Hash, den die Laufzeit nicht findet.
    Den Schreiber aus MkPFS benutzt das Programm seit dem 17.09.2026 nicht
    mehr (``--no-ampr-index``).

    Der Baum enthaelt deshalb genau die Faelle, in denen die Verfahren
    auseinanderliefen: Nicht-ASCII-Namen, Grossbuchstaben und die beiden
    Dateien, die die Vorlage in der Wurzel auslaesst.
    """

    NAMEN = (
        ("eboot.bin", b"E" * 100),
        ("sce_sys/param.json", b"{}"),
        ("fakelib/libSceAmpr.sprx", b"A" * 50),
        ("daten.bin", b"D" * 1000),
        ("Ghost_of_Yōtei.dat", b"Y" * 70),
        ("ÄRGER/ÜBER.bin", b"U" * 30),
        ("sprache/日本語.txt", b"J" * 20),
        ("Movies/INTRO.BK2", b"M" * 40),
        ("ampr_commands.bin", b"C" * 10),
        ("apr_emu.log", b"L" * 10),
        ("unter/apr_emu.log", b"L" * 11),
    )

    @classmethod
    def _spielordner(cls, basis: Path) -> Path:
        spiel = basis / "spiel"
        for name, inhalt in cls.NAMEN:
            ziel = spiel / name
            ziel.parent.mkdir(parents=True, exist_ok=True)
            ziel.write_bytes(inhalt)
        return spiel

    def test_gleich_dem_skript_des_entwicklers(self):
        werkzeug = ROOT / "AMPR_PackTools-4.0"
        if not (werkzeug / "build_ampr_index.py").is_file():
            self.skipTest("Werkzeugordner nicht mitgeliefert")
        sys.path.insert(0, str(werkzeug))
        try:
            import build_ampr_index
        finally:
            sys.path.remove(str(werkzeug))

        app = GUI.__new__(GUI)
        with tempfile.TemporaryDirectory() as ordner:
            basis = Path(ordner)
            spiel = self._spielordner(basis)
            unser, vorlage = basis / "unser.index", basis / "vorlage.index"
            app._build_ampr_index_local(spiel, unser)
            self.assertEqual(0, build_ampr_index.build_index_local(spiel, vorlage, False))
            self.assertEqual(
                unser.read_bytes(), vorlage.read_bytes(),
                "Unser ampr_emu.index weicht vom Skript des Entwicklers ab. "
                "Die Laufzeit findet dann Dateien nicht, und ein Asset-Pack "
                "bekommt andere fileIds.")
            # Die Gegenprobe gegen einen stumm leeren Vergleich: Die Sonderfaelle
            # muessen wirklich im Index stehen bzw. fehlen.
            daten = unser.read_bytes()
            self.assertIn("Ghost_of_Yōtei.dat".encode(), daten)
            self.assertIn(b"/app0/unter/apr_emu.log", daten)
            self.assertNotIn(b"/app0/ampr_commands.bin", daten)

    def test_hash_rechnet_ueber_bytes(self):
        """Der Hash eines Nicht-ASCII-Pfads folgt dem Byte-Schluessel.

        Ohne Werkzeugordner messbar: Grossbuchstaben ausserhalb von A..Z
        bleiben stehen, und gerechnet wird ueber die UTF-8-Bytes.
        """
        pfad = "/app0/ÄRGER/ÜBER.bin"
        erwartet = 1469598103934665603
        for byte in "/app0/Ärger/Über.bin".encode():
            erwartet = ((erwartet ^ byte) * 1099511628211) & 0xFFFFFFFFFFFFFFFF
        self.assertEqual(GUI._ampr_fnv1a64_path_hash(pfad), erwartet or 1)


class SchalterWirktTests(unittest.TestCase):
    """``--ampr-no-index`` muss auch bei einem APR-Titel greifen.

    Der Schalter setzt ``spec["ampr_rebuild_index"] = False``. Eine der beiden
    Baustellen im selben Ablauf las das, die andere nicht:
    ``_prepare_ampr_support`` rief ``_auto_generate_ampr_index`` unbedingt auf
    und baute den Index doch neu. Bei einem erkannten APR-Titel - also genau
    dort, wo der AMPR EMU ueberhaupt eine Rolle spielt - war der Schalter
    damit wirkungslos.
    """

    def _funktion(self, name):
        baum = ast.parse(QUELLE.read_text(encoding="utf-8"))
        for knoten in ast.walk(baum):
            if (isinstance(knoten, ast.FunctionDef) and knoten.name == name):
                return knoten
        return None

    def test_prepare_ampr_support_liest_den_schalter(self):
        funktion = self._funktion("_prepare_ampr_support")
        self.assertIsNotNone(
            funktion,
            "_prepare_ampr_support heisst nicht mehr so - dieser Test misst "
            "dann nichts mehr.")
        text = ast.unparse(funktion)
        self.assertIn("_auto_generate_ampr_index", text,
                      "Der Bauaufruf ist weg - dann passt dieser Test nicht "
                      "mehr zum Quelltext.")
        self.assertIn(
            "ampr_rebuild_index", text,
            "_prepare_ampr_support baut den Index, ohne --ampr-no-index zu "
            "beachten.")

    def test_schalter_ist_verdrahtet(self):
        """Gegenprobe: Der Schalter fuellt den Wert ueberhaupt."""
        parser = hauptprogramm._build_cli_parser()
        self.assertFalse(parser.parse_args([]).ampr_no_index)
        self.assertTrue(parser.parse_args(["--ampr-no-index"]).ampr_no_index)


class AlleBaustellenTests(unittest.TestCase):
    """Waechter: Geht jede Stelle, die einen Index baut, durch den Riegel?

    Gesucht wird ueber den Syntaxbaum, nicht ueber eine gepflegte Liste von
    Zeilennummern: Eine Liste veraltet beim ersten Umbau, und dieser Test
    meldete dann "alles gut" ueber einen Stand, den es nicht mehr gibt.
    """

    #: Aufrufe, die einen ampr_emu.index entstehen lassen.
    BAUAUFRUFE = ("ensure_ampr_index", "_build_ampr_index_local",
                  "_ampr_write_index")

    #: Die Weiterleitungen selbst - dort gehoert kein Riegel hin, sie bauen
    #: nur, was ihre Aufrufer entschieden haben.
    #: ``_ampr_index_aus_ansicht`` ist die Fassung von ``_build_ampr_index_local`` fuer den Strom ohne Zwischenordner (Stufe 3):
    #: Sie wird nur von dort gerufen; ob eine gepackte Asset-Schicht in der Quelle liegt, entscheidet vorher
    #: ``_mode_exfat_umpacken_strom`` ("log.exfat_strom_assets_da") und lässt dann den bisherigen Weg laufen.
    WEITERLEITUNGEN = frozenset({"_build_ampr_index_local", "_ampr_write_index", "_ampr_index_aus_ansicht"})

    RIEGEL = ("_ampr_index_neubau_erlaubt", "_ampr_index_neubau_erlaubt_roh")

    @staticmethod
    def _aufrufname(knoten: ast.Call) -> str:
        ziel = knoten.func
        if isinstance(ziel, ast.Attribute):
            return ziel.attr
        if isinstance(ziel, ast.Name):
            return ziel.id
        return ""

    @classmethod
    def _aeusserste_funktionen(cls, knoten):
        """Nur die aeussersten Funktionen - ohne in sie hineinzusteigen.

        Der Riegel steht in der Methode, der Bauaufruf oft in einer darin
        verschachtelten worker-Funktion. Wer beide getrennt betrachtet,
        meldet die innere faelschlich als ungesichert - genau das tat dieser
        Test in seiner ersten Fassung.
        """
        for kind in ast.iter_child_nodes(knoten):
            if isinstance(kind, (ast.FunctionDef, ast.AsyncFunctionDef)):
                yield kind          # und bewusst nicht weiter hinein
            else:
                yield from cls._aeusserste_funktionen(kind)

    def _funktionen(self):
        baum = ast.parse(QUELLE.read_text(encoding="utf-8"))
        yield from self._aeusserste_funktionen(baum)

    def test_waechter_findet_ueberhaupt_baustellen(self):
        """Ankerpruefung.

        Ohne sie waere der Test unten stumm richtig, sobald sich einer der
        Aufrufnamen aendert: Er haette dann null Stellen zu pruefen und
        meldete Erfolg.
        """
        anzahl = sum(
            1 for f in self._funktionen()
            if f.name not in self.WEITERLEITUNGEN
            for k in ast.walk(f)
            if isinstance(k, ast.Call) and self._aufrufname(k) in self.BAUAUFRUFE
        )
        self.assertGreaterEqual(
            anzahl, 4,
            "Es wurden weniger Bauaufrufe gefunden als bekannt (fuenf am "
            "07.09.2026). Entweder wurde umgebaut - dann gehoert dieser Test "
            "nachgezogen - oder die Auswertung passt nicht mehr zum Quelltext.")

    def test_jede_baustelle_hat_ihren_riegel(self):
        ungesichert = []
        for funktion in self._funktionen():
            if funktion.name in self.WEITERLEITUNGEN:
                continue
            text = ast.unparse(funktion)
            baut = any(
                isinstance(k, ast.Call)
                and self._aufrufname(k) in self.BAUAUFRUFE
                for k in ast.walk(funktion))
            if not baut:
                continue
            if not any(riegel in text for riegel in self.RIEGEL):
                ungesichert.append("%s (Zeile %d)"
                                   % (funktion.name, funktion.lineno))
        self.assertEqual(
            ungesichert, [],
            "Diese Stellen bauen einen ampr_emu.index, ohne vorher zu "
            "pruefen, ob eine gepackte Asset-Schicht danebenliegt. Ein "
            "Neubau macht deren Manifest unbrauchbar.")


class FtpIndexNurWurzelTests(unittest.TestCase):
    """Gesamtpruefung 28.11.2026: ``_ampr_build_index_ftp`` zaehlte jede ``.pak`` in jeder Tiefe als Asset-Schicht.

    Jedes Unreal-Spiel (``Content/Paks/pakchunk0-ps5.pak``) loeste die Frage aus; mit dem empfohlenen "Nein" entstand kein Index.
    Lokal und im Strom wird nur die Wurzel durchsucht - jetzt auch hier.
    """

    def _lauf(self, zeilen: list) -> tuple:
        from unittest import mock
        g = GUI.__new__(GUI)
        g._t = lambda k, **kw: k
        g._append_to_log = lambda *a: None
        g._set_status = lambda *a: None
        g.is_running = True

        class _Ftp:
            def quit(self):
                return None

        fragen: list = []
        tmp = tempfile.mkdtemp(prefix="ftpindex_")
        self.addCleanup(__import__("shutil").rmtree, tmp, True)
        with mock.patch.object(g, "_ampr_ftp_connect", return_value=_Ftp(), create=True), \
                mock.patch.object(g, "_ampr_ftp_validate_app0", return_value=(True, ""), create=True), \
                mock.patch.object(g, "_ampr_collect_ftp_rows", return_value=(1, zeilen), create=True), \
                mock.patch.object(g, "_ampr_index_neubau_erlaubt_roh", side_effect=lambda r: fragen.append(r) or False,
                                  create=True), \
                mock.patch.object(g, "_ampr_write_index", return_value=(len(zeilen), 0), create=True):
            ergebnis = g._ampr_build_index_ftp("h", 2121, "", "", "/mnt/usb0/Spiel", os.path.join(tmp, "x.index"),
                                               upload=False)
        return ergebnis, fragen

    def test_pak_eines_unreal_spiels_loest_keine_frage_aus(self) -> None:
        ergebnis, fragen = self._lauf([(1, 0, "/app0/eboot.bin"),
                                       (5, 0, "/app0/Game/Content/Paks/pakchunk0-ps5.pak")])
        self.assertEqual([], fragen)
        self.assertEqual((True, 2), ergebnis)

    def test_band_in_der_wurzel_wird_gefragt(self) -> None:
        ergebnis, fragen = self._lauf([(1, 0, "/app0/eboot.bin"),
                                       (5, 0, "/app0/ampr_assets-main-lane00-vol00-000.pak")])
        self.assertEqual(1, len(fragen))
        self.assertEqual((False, 0), ergebnis)


if __name__ == "__main__":
    unittest.main()
