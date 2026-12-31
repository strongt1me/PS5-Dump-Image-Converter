# -*- coding: utf-8 -*-
"""Nebenbefunde aus dem Gegenlesen der Gesamtpruefung vom 28.12.2026 - gemessen an Dump Forge 0.7.3.

* **Fehlertext beim Lesen einer Quelle:** ``forge_cli._fehlertext`` behielt von Forges Fehler nur eine Zeile. Beim Lesen eines
  Spielordners mit Junction (``inspect``) stand "enthaelt Eintraege, die sich nicht umwandeln lassen:" im Fenster - ohne die Liste.
* **Unterbrochenes Aendern:** Wird Forges ``edit`` an einem Abbild hart beendet, bleibt ``<Abbild>.forge-undo`` daneben liegen, und
  Forge wandelt das Abbild nicht mehr um. Das Programm verwies nur auf Dump Forge selbst. Jetzt fragen das Fenster "7. PKG / FPKG"
  und die Aufgaben 5/6 und lassen Forge wiederherstellen (``edit --check`` schliesst das Protokoll ab: 14 hart beendete Aenderungen
  an ``.exfat`` und ``.ffpkg`` gemessen, danach Inhalt Datei fuer Datei wie im unberuehrten Abbild).
* **Teilreste (``.part``) nach einem abgebrochenen Neuschreiben** stoeren weder das Umwandeln noch ein zweites Aendern (gemessen);
  die Betriebspruefung kennt sie als Rest - hier nur festgehalten.
* **Nachpruefung am echten Fenster (28.12.2026):** In der Sammelkonvertierung nach ``.pkg`` kam die Frage erst, wenn das Abbild
  drankam - mitten im Lauf, nach dem Bericht je Spiel, und ein "Nein" endete als "Konvertierung fehlgeschlagen". Jetzt fragt die
  Vorpruefung vor dem Lauf und stellt gleich wieder her; "Nein" ist ein Ueberspringer mit eigenem Grund (``SammelTests``).
* **Was das halb geaenderte Abbild von sich sagt, gilt nicht (gemessen 28.12.2026, fuenf hart beendete Aenderungen):** ``inspect``
  nannte dort eine Datei und 48 MB mehr, die es nach dem Wiederherstellen nicht gibt. Die Seite "7. PKG / FPKG" fragte aber erst nach
  ihren uebrigen Rueckfragen und stellte im Bau wieder her. Jetzt ist das Wiederherstellen dort ein eigener Auftrag vor allem anderen:
  danach wird die Quelle neu gelesen, und der Bau beginnt mit dem neuen Stand (``PaketFensterTests``).
* **Die Wege ohne Dump Forge fragten nie (Nachpruefung 28.12.2026):** Abbild -> Abbild und Abbild -> Ordner gehen ueber die eigenen
  Wege des Programms; sie lasen das halb geaenderte Abbild ohne ein Wort. Jetzt klaert der Einzellauf vor allen Rueckfragen
  (``_unterbrochenes_vor_dem_lauf_klaeren``), die Sammelkonvertierung vor der gesammelten Frage nach AMPR EMU, DLC EMU und PlayGo
  und in der Schleife bei jedem Zielformat (``SammelTests``).
* **Nachtrag 28.12.2026, was bis dahin belassen war:** Vor der Frage sieht das Programm nach, ob ein anderes Programm die Datei
  gerade offen hat (``forge_cli.gebrauch_fehler``, eigene Tests in ``test_forge_sperre.py``) - dann fragt niemand. Ohne die
  Befehlszeile von Dump Forge steht der Grund da, statt dass die eigenen Wege das halb geaenderte Abbild verwenden. Ohne Fenster
  stellt der Schalter ``--wiederherstellen`` wieder her. Die Sammelkonvertierung fragt nicht mehr fuer ein Abbild, das sie nur
  ueberspringt, weil es schon im Zielformat vorliegt. Der Start im Fenster klaert zuerst (``test_forge_unterbrochen_start.py``).
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
import threading
import time
import types
import unittest
from pathlib import Path
from unittest import mock

import pytest  # noqa: F401  (Dialogsperre aus conftest)

PROJEKT = Path(__file__).resolve().parent.parent
if str(PROJEKT) not in sys.path:
    sys.path.insert(0, str(PROJEKT))

import pruefumgebung                                        # noqa: E402
pruefumgebung.umlenken("forge_wiederherstellen")

import PS5ImageConverter_Pro_FINAL_revised as APP           # noqa: E402
from ps5_validator.ui import ps5_pkg_fenster as pf          # noqa: E402
from ps5_validator.utils import betriebsdiagnose            # noqa: E402
from ps5_validator.utils import forge_cli as fc             # noqa: E402
from ps5_validator.utils import ps5_pkg_werkzeug as wz      # noqa: E402
from ps5_validator.utils.i18n import STRINGS, translate                # noqa: E402

SPRACHEN = ("de", "en", "es", "it", "fr")
ORDNER = "D:\\Spiele\\Spiel"
LISTE = "ps5-dump-forge: " + ORDNER + " holds entries that cannot be converted:\n  symlink (not followed): Verbindung\n"
#: Forges Meldungen, wenn es das Protokoll nicht abschliessen kann - gemessen am 28.12.2026 (Pfade gekuerzt).
BILD = "D:\\Spiele\\n5\\basis.exfat"
NICHT = BILD + ": an earlier edit's undo journal could not be settled: "
KEINS = NICHT + BILD + ".forge-undo: not an undo journal; it is kept"
ANDERE = NICHT + BILD + ".forge-undo: it was written for an image of another length; it is kept"
KAPUTT = NICHT + "the undo journal " + BILD + ".forge-undo is damaged; the image may be part-edited: keep both files"
NEUE_TEXTE = ("ps5pkg.forge_edit_nicht_abschliessbar", "ps5pkg.forge_journal_grund_keins", "ps5pkg.forge_journal_grund_andere_laenge",
              "ps5pkg.forge_journal_grund_beschaedigt", "ps5pkg.forge_journal_grund_unstimmig", "ps5pkg.forge_protokoll_bleibt",
              "ps5pkg.forge_unterbrochen_titel", "ps5pkg.forge_unterbrochen_frage", "ps5pkg.forge_unterbrochen_log_nein",
              "ps5pkg.forge_unterbrochen_cli", "ps5pkg.forge_wiederherstellen_log", "ps5pkg.forge_wiederhergestellt_log",
              "ps5pkg.job_wiederherstellen", "ps5pkg.forge_in_gebrauch", "ps5pkg.forge_wird_geaendert",
              "ps5pkg.forge_unterbrochen_ohne_forge", "einbau_pruefung.unterbrochen", "batch.skipped_same_format_unterbrochen")


def _t(sprache: str = "de"):
    def t(schluessel: str, **werte) -> str:
        return translate(sprache, schluessel, **werte)
    return t


class FehlertextTests(unittest.TestCase):
    """Forges Fehler ueber mehrere Zeilen kommt ganz an - auch beim Lesen einer Quelle (``inspect``)."""

    def test_die_eingerueckten_folgezeilen_gehoeren_zum_fehler(self) -> None:
        self.assertEqual(ORDNER + " holds entries that cannot be converted:\n  symlink (not followed): Verbindung",
                         fc._fehlertext(LISTE))
        vorab = 'ps5-dump-forge: quelle\n{"kind":"log","line":"x"}\nps5-dump-forge: failed: preflight failed:\n  sce_sys/param.json is missing\n'
        self.assertEqual("preflight failed:\n  sce_sys/param.json is missing", fc._fehlertext(vorab))

    def test_was_nicht_eingerueckt_folgt_gehoert_nicht_dazu(self) -> None:
        self.assertEqual("boom", fc._fehlertext("ps5-dump-forge: failed: boom\nsonst etwas\n  eingerueckt danach\n"))
        self.assertEqual("kaputte Quelle", fc._fehlertext("ps5-dump-forge: kaputte Quelle\n{\n  \"in_place\": []\n}\n"),
                         "ein Bericht auf stdout ist kein Teil des Fehlers")

    def test_ohne_forges_zeile_bleiben_die_letzten_drei(self) -> None:
        self.assertEqual("b | c | d", fc._fehlertext("a\nb\n  c\nd\n"))
        self.assertEqual(fc.EIGENE_SAETZE["ohne_text"], fc._fehlertext('{"kind":"log","line":"x"}\n'))

    def test_beim_lesen_einer_quelle_kommt_die_liste_mit_an(self) -> None:
        with mock.patch.object(wz, "laufen", return_value=(1, LISTE)) as lauf, self.assertRaises(wz.Fehler) as ctx:
            fc.inspect_daten("forge", ORDNER)
        self.assertIs(True, lauf.call_args.kwargs["einzug"], "ohne den Einzug sind die Folgezeilen nicht zu erkennen")
        self.assertIn("symlink (not followed): Verbindung", str(ctx.exception))
        for sprache in SPRACHEN:
            with self.subTest(sprache=sprache):
                zeilen = fc.fehler_verstaendlich(str(ctx.exception), _t(sprache)).splitlines()
                self.assertEqual(2, len(zeilen), zeilen)
                self.assertIn(ORDNER, zeilen[0])
                self.assertTrue(zeilen[1].endswith("Verbindung"), zeilen[1])
                self.assertNotIn("symlink (not followed)", zeilen[1])


class EinzugTests(unittest.TestCase):
    """Der Werkzeuglauf selbst: Mit ``einzug`` behaelt die gesammelte Ausgabe die Einrueckung - sonst schneidet er sie ab."""

    SKRIPT = ("import sys\n"
              "sys.stderr.write('ps5-dump-forge: D:/Spiele/Spiel holds entries that cannot be converted:\\n"
              "  symlink (not followed): Verbindung\\n')\n"
              "sys.exit(1)\n")
    SCHALTER = ("import sys\n"
                "sys.stderr.write('ps5-dump-forge: unknown option --nix\\nusage: ps5-dump-forge inspect <path> [--json]\\n"
                "       ps5-dump-forge convert <source>\\n')\n"
                "sys.exit(2)\n")

    def _skript(self, inhalt: str) -> str:
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        pfad = os.path.join(temp.name, "forge_attrappe.py")
        Path(pfad).write_text(inhalt, encoding="utf-8")
        return pfad

    def test_der_lauf_behaelt_den_einzug_nur_auf_wunsch(self) -> None:
        skript = self._skript(self.SKRIPT)
        zeilen: list = []
        rc, aus = wz.laufen(sys.executable, [skript], zeile=zeilen.append, einzug=True)
        self.assertEqual(1, rc)
        self.assertEqual(["ps5-dump-forge: D:/Spiele/Spiel holds entries that cannot be converted:",
                          "  symlink (not followed): Verbindung"], aus.splitlines())
        self.assertEqual("symlink (not followed): Verbindung", zeilen[1], "der Rueckruf bekommt die Zeile weiter ohne Einzug")
        _rc, ohne = wz.laufen(sys.executable, [skript])
        self.assertEqual("symlink (not followed): Verbindung", ohne.splitlines()[1], "die Vorgabe bleibt, wie sie war")

    def test_beim_lesen_kommt_die_liste_durch_den_echten_lauf(self) -> None:
        with self.assertRaises(wz.Fehler) as ctx:
            fc.inspect_daten(sys.executable, "D:/Spiele/Spiel", vorspann=(self._skript(self.SKRIPT),))
        self.assertEqual("D:/Spiele/Spiel holds entries that cannot be converted:\n  symlink (not followed): Verbindung",
                         str(ctx.exception))
        self.assertTrue(fc.fehler_verstaendlich(str(ctx.exception), _t("de")).endswith("(wird nicht verfolgt): Verbindung"))

    def test_forges_hilfetext_nach_einem_falschen_schalter_gehoert_nicht_zum_fehler(self) -> None:
        with self.assertRaises(wz.Fehler) as ctx:
            fc.inspect_daten(sys.executable, "D:/Spiele/Spiel", vorspann=(self._skript(self.SCHALTER),))
        self.assertEqual("unknown option --nix", str(ctx.exception))

    def test_auch_der_bau_liest_mit_einzug(self) -> None:
        ausgabe = "ps5-dump-forge: failed: preflight failed:\n  sce_sys/param.json is missing\n"
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(wz, "laufen", return_value=(1, ausgabe)) as lauf, \
                self.assertRaises(wz.Fehler) as ctx:
            fc.bauen("forge", os.path.join(tmp, "Spiel"), os.path.join(tmp, "aus", "Spiel.pkg"))
        self.assertIs(True, lauf.call_args.kwargs["einzug"])
        self.assertEqual("preflight failed:\n  sce_sys/param.json is missing", str(ctx.exception))


class UnterbrochenTests(unittest.TestCase):
    """``forge_cli``: das Merkmal neben dem Abbild und der Aufruf, mit dem Forge wiederherstellt."""

    def setUp(self) -> None:
        self._temp = tempfile.TemporaryDirectory()
        self.addCleanup(self._temp.cleanup)
        self.bild = os.path.join(self._temp.name, "Spiel.exfat")
        Path(self.bild).write_bytes(b"abbild")
        self.journal = self.bild + fc.JOURNAL_ENDUNG

    def test_das_merkmal_ist_forges_datei_neben_dem_abbild(self) -> None:
        self.assertEqual(".forge-undo", fc.JOURNAL_ENDUNG)
        self.assertFalse(fc.aendern_unterbrochen(self.bild))
        Path(self.journal).write_bytes(b"")
        self.assertTrue(fc.aendern_unterbrochen(self.bild))
        ordner = os.path.join(self._temp.name, "Spielordner")
        os.mkdir(ordner)
        Path(ordner + fc.JOURNAL_ENDUNG).write_bytes(b"")
        self.assertFalse(fc.aendern_unterbrochen(ordner), "ein Spielordner wird nicht an Ort und Stelle geaendert")
        for name, erwartet in (("Spiel.zip", False), ("Spiel.rar", False), ("Spiel.bin", False), ("Spiel.PKG", True),
                               ("Spiel.ffpkg", True), ("Spiel.ufs2", True), ("Spiel.ffpfs", True), ("Spiel.ffpfsc", True)):
            datei = os.path.join(self._temp.name, name)
            Path(datei).write_bytes(b"x")
            Path(datei + fc.JOURNAL_ENDUNG).write_bytes(b"")
            self.assertIs(erwartet, fc.aendern_unterbrochen(datei), name + ": Forge sperrt nur Abbilder und Pakete")
        self.assertFalse(fc.aendern_unterbrochen(os.path.join(self._temp.name, "gibt_es_nicht.exfat")))
        self.assertFalse(fc.aendern_unterbrochen("a\0b"))

    def _lauf(self, rc: int, ausgabe: str, weg: bool):
        aufrufe: list = []

        def laufen(werkzeug, argumente, **kw):
            aufrufe.append((werkzeug, list(argumente), kw))
            if weg:
                os.remove(self.journal)
            return rc, ausgabe
        return aufrufe, mock.patch.object(wz, "laufen", side_effect=laufen)

    def test_forge_schliesst_das_protokoll_mit_einem_pruefaufruf_ab(self) -> None:
        Path(self.journal).write_bytes(b"x")
        aufrufe, ersatz = self._lauf(0, '{\n  "in_place": []\n}\n', weg=True)
        with ersatz:
            self.assertIsNone(fc.wiederherstellen("forge", self.bild, popen_extra={"a": 1}))
        werkzeug, argumente, kw = aufrufe[0]
        self.assertEqual("forge", werkzeug)
        self.assertEqual(["edit", self.bild, "--mkdir"], argumente[:3])
        self.assertEqual("--check", argumente[-1], "ohne --check wuerde Forge das Abbild aendern")
        self.assertEqual(5, len(argumente))
        self.assertNotIn("--rebuild", argumente)
        self.assertEqual({"a": 1}, kw["popen_extra"])

    def test_der_rueckgabewert_zaehlt_nicht_nur_das_protokoll(self) -> None:
        """``--check`` meldet eigene Befunde mit 1 (etwa an einer ``.ffpfsc``) - abgeschlossen ist das Protokoll trotzdem."""
        Path(self.journal).write_bytes(b"x")
        _aufrufe, ersatz = self._lauf(1, "ps5-dump-forge: needs a rebuild\n", weg=True)
        with ersatz:
            fc.wiederherstellen("forge", self.bild)

    def test_bleibt_das_protokoll_liegen_kommt_forges_grund_und_nur_der(self) -> None:
        Path(self.journal).write_bytes(b"x")
        ausgabe = '{\n  "in_place": [\n    "' + KEINS.replace("\\", "\\\\") + '"\n  ]\n}\nps5-dump-forge: ' + KEINS + "\n"
        _aufrufe, ersatz = self._lauf(1, ausgabe, weg=False)
        with ersatz, self.assertRaises(wz.Fehler) as ctx:
            fc.wiederherstellen("forge", self.bild)
        self.assertEqual(KEINS, str(ctx.exception), "der Bericht von --check auf stdout gehoert nicht in die Meldung")

    def test_bleibt_es_ohne_meldung_liegen_sagt_es_das_programm(self) -> None:
        Path(self.journal).write_bytes(b"x")
        _aufrufe, ersatz = self._lauf(0, "{}\n", weg=False)
        with ersatz, self.assertRaises(wz.Fehler) as ctx:
            fc.wiederherstellen("forge", self.bild)
        self.assertEqual(fc.EIGENE_SAETZE["protokoll_bleibt"].format(pfad=self.journal), str(ctx.exception))
        for sprache in SPRACHEN:
            with self.subTest(sprache=sprache):
                satz = fc.fehler_verstaendlich(str(ctx.exception), _t(sprache))
                self.assertIn(self.journal, satz)
                if sprache != "de":
                    self.assertNotIn("liegt noch neben", satz)

    def test_abbrechen_ist_ein_abbruch(self) -> None:
        Path(self.journal).write_bytes(b"x")
        _aufrufe, ersatz = self._lauf(-1, "", weg=False)
        with ersatz, self.assertRaises(wz.Fehler) as ctx:
            fc.wiederherstellen("forge", self.bild)
        self.assertEqual("abgebrochen", str(ctx.exception))

    def test_kam_der_abbruch_erst_nach_forges_abschluss_ist_das_abbild_wiederhergestellt(self) -> None:
        """Gegenlesen 28.12.2026: ABBRECHEN, waehrend Forge nach dem Abschliessen des Protokolls noch pruefte, hiess "abgebrochen" -
        der Start schrieb keine Zeile "wiederhergestellt", pruefte die Quelle nicht neu und rechnete mit dem alten Stand weiter."""
        Path(self.journal).write_bytes(b"x")
        _aufrufe, ersatz = self._lauf(-1, "", weg=True)
        with ersatz:
            self.assertIsNone(fc.wiederherstellen("forge", self.bild))
        self.assertFalse(os.path.exists(self.journal))

    def test_forges_gruende_stehen_in_der_sprache_des_programms(self) -> None:
        erwartet = {KEINS: "kein Protokoll zum Rückgängigmachen", ANDERE: "Abbild anderer Länge", KAPUTT: "ist beschädigt"}
        for roh, wort in erwartet.items():
            with self.subTest(roh=roh[-60:]):
                deutsch = fc.fehler_verstaendlich(roh, _t("de"))
                self.assertIn(wort, deutsch)
                self.assertTrue(deutsch.startswith(BILD + ": Das unterbrochene Ändern lässt sich nicht rückgängig machen: "), deutsch)
                for englisch in ("could not be settled", "it is kept", "keep both", "undo journal"):
                    self.assertNotIn(englisch, deutsch)
                for sprache in SPRACHEN:
                    satz = fc.fehler_verstaendlich(roh, _t(sprache))
                    self.assertNotEqual(roh, satz, sprache)
                    self.assertNotIn("{", satz, sprache)
        unbekannt = NICHT + "something new; it is kept"
        self.assertEqual(BILD + ": Das unterbrochene Ändern lässt sich nicht rückgängig machen: something new; it is kept",
                         fc.fehler_verstaendlich(unbekannt, _t("de")), "ein unbekannter Grund bleibt, wie Forge ihn schreibt")

    def test_die_absage_sagt_wie_es_im_programm_weitergeht(self) -> None:
        roh = BILD + ": an earlier edit of this image was interrupted: open it in Edit to restore it first"
        deutsch = fc.fehler_verstaendlich(roh, _t("de"))
        self.assertIn("als Quelle wählen und starten", deutsch)
        self.assertIn("das Programm fragt dann danach", deutsch)
        for sprache in SPRACHEN:
            self.assertIn(BILD, fc.fehler_verstaendlich(roh, _t(sprache)))

    def test_alle_neuen_texte_in_allen_sprachen(self) -> None:
        for schluessel in NEUE_TEXTE:
            with self.subTest(schluessel=schluessel):
                texte = STRINGS[schluessel]
                self.assertEqual(set(SPRACHEN), set(texte))
                felder = {s: sorted(set(__import__("re").findall(r"\{(\w+)\}", texte[s]))) for s in SPRACHEN}
                self.assertEqual(1, len({tuple(f) for f in felder.values()}), felder)
                self.assertEqual(len(SPRACHEN), len(set(texte.values())), "keine Sprache gleicht einer anderen")


class RestTests(unittest.TestCase):
    """Was nach einem hart beendeten Lauf neben einem Abbild liegen kann (gemessen 28.12.2026)."""

    def test_forges_teildatei_ist_ein_rest_das_protokoll_ist_keiner(self) -> None:
        self.assertEqual(betriebsdiagnose.ART_TEIL, betriebsdiagnose.rest_art("Spiel.ffpfsc.1-23196.part"))
        self.assertEqual(betriebsdiagnose.ART_TEIL, betriebsdiagnose.rest_art("Spiel [PPSA01557].pkg.1-8084.part"))
        self.assertEqual("", betriebsdiagnose.rest_art("Spiel.exfat" + fc.JOURNAL_ENDUNG),
                         "das Protokoll braucht Forge zum Wiederherstellen - es darf nie als Rest zum Loeschen angeboten werden")


class PaketFensterTests(unittest.TestCase):
    """Fenster "7. PKG / FPKG": vor allem anderen fragen; bei Ja stellt ein eigener Auftrag wieder her, liest neu und ruft den Bau."""

    def setUp(self) -> None:
        self._temp = tempfile.TemporaryDirectory()
        self.addCleanup(self._temp.cleanup)
        self.ordner = self._temp.name
        self.bild = os.path.join(self.ordner, "Spiel.exfat")
        Path(self.bild).write_bytes(b"abbild")
        self.info = types.SimpleNamespace(titel="Spiel", title_id="PPSA01557", pfad=self.bild, groesse=1000, ist_ordner=False)

    def _fenster(self):
        reihe = mock.Mock()
        fenster = types.SimpleNamespace(t=_t("de"), win=None, _staging=[], _bau=None, _beim_start=[], protokoll=[],
                                        ueberschreiben_var=types.SimpleNamespace(get=lambda: False))
        fenster._protokoll = fenster.protokoll.append
        fenster._werkzeug_forge = lambda: "forge.exe"
        fenster._gepackt_verfahren = reihe.gepackt
        reihe.gepackt.return_value = ""
        fenster._arbeitsordner = lambda: self.ordner
        fenster._lauf_wiederherstellen = reihe.lauf
        fenster._forge_dateiname = lambda info: "Spiel.pkg"
        fenster._forge_abbild_name = lambda info, abbild: "Spiel." + abbild
        fenster._platz_reicht = lambda *a, **k: True
        fenster._emulatoren_fragen = reihe.emulatoren
        reihe.emulatoren.return_value = True
        fenster._laufzeit_fragen = lambda info, gepackt=False: True
        fenster._sony_metadaten_fragen = lambda info: False
        fenster._job_starten = reihe.job
        fenster._lauf_bauen = object()
        fenster._protokoll_beim_start = lambda zeile: pf.Ps5PkgFenster._protokoll_beim_start(fenster, zeile)
        fenster._wiederherstellen_fragen = lambda info: pf.Ps5PkgFenster._wiederherstellen_fragen(fenster, info)
        return fenster, reihe

    def _starten(self, antwort, abbild: str = ""):
        ziel = os.path.join(self.ordner, "ziel")
        os.makedirs(ziel, exist_ok=True)
        fenster, reihe = self._fenster()
        with mock.patch.object(pf.messagebox, "askyesno", return_value=antwort) as frage, \
                mock.patch.object(pf.plattform, "temp_ordner_anlegen", side_effect=lambda p, z: tempfile.mkdtemp(prefix=p, dir=z)):
            pf.Ps5PkgFenster._forge_bauen_starten(fenster, self.info, ziel, abbild)
        return fenster, reihe, frage, ziel

    def test_ohne_protokoll_keine_frage(self) -> None:
        fenster, reihe, frage, _ziel = self._starten(True)
        frage.assert_not_called()
        reihe.job.assert_called_once()
        self.assertEqual("bauen", reihe.job.call_args.args[0])
        self.assertNotIn("wiederherstellen", fenster._bau, "der Bau selbst stellt nichts mehr wieder her")

    def test_ja_startet_zuerst_den_auftrag_wiederherstellen(self) -> None:
        Path(self.bild + fc.JOURNAL_ENDUNG).write_bytes(b"x")
        fenster, reihe, frage, ziel = self._starten(True)
        titel, text = frage.call_args.args[:2]
        self.assertEqual(_t()("ps5pkg.forge_unterbrochen_titel"), titel)
        self.assertIn("„Spiel.exfat“", text)
        self.assertIn("„Spiel.exfat.forge-undo“", text)
        self.assertIn("Bei Nein bleibt alles, wie es ist", text)
        self.assertIn("Ändert Dump Forge die Datei gerade noch in einem anderen Fenster", text)
        reihe.job.assert_called_once()
        art, lauf, info, ziel_des_auftrags = reihe.job.call_args.args
        self.assertEqual(("wiederherstellen", self.info, ziel), (art, info, ziel_des_auftrags))
        # Nichts, was die Quelle liest oder den Bau vorbereitet, steht vor dem Wiederherstellen: Forges Angaben zum halb geaenderten
        # Abbild nennen Dateien, die es danach nicht mehr gibt (gemessen 28.12.2026).
        self.assertEqual(["job"], [name for name, _a, _k in reihe.mock_calls], "weder Packs noch Emulatoren noch Laufzeit vorher")
        self.assertIsNone(fenster._bau)
        self.assertEqual([], os.listdir(ziel), "kein Arbeitsordner, solange nicht gebaut wird")
        self.assertEqual([], fenster.protokoll)
        lauf(self.info, ziel, "wiederherstellen")
        reihe.lauf.assert_called_once_with(self.info, "", self.ordner)

    def test_auch_der_weg_vom_paket_zum_abbild_behaelt_sein_ziel(self) -> None:
        Path(self.bild + fc.JOURNAL_ENDUNG).write_bytes(b"x")
        _fenster, reihe, _frage, ziel = self._starten(True, abbild="ffpkg")
        reihe.job.call_args.args[1](self.info, ziel, "wiederherstellen")
        reihe.lauf.assert_called_once_with(self.info, "ffpkg", self.ordner)

    def test_nein_startet_nichts_und_sagt_warum(self) -> None:
        Path(self.bild + fc.JOURNAL_ENDUNG).write_bytes(b"x")
        fenster, reihe, _frage, ziel = self._starten(False)
        reihe.job.assert_not_called()
        reihe.emulatoren.assert_not_called()
        self.assertIsNone(fenster._bau)
        self.assertEqual([], os.listdir(ziel), "bei Nein entsteht kein Arbeitsordner")
        self.assertEqual([_t()("ps5pkg.forge_unterbrochen_log_nein", name="Spiel.exfat")], fenster.protokoll)
        self.assertTrue(os.path.exists(self.bild + fc.JOURNAL_ENDUNG), "die Quelle und das Protokoll bleiben, wie sie sind")

    def _bau_fenster(self):
        fenster = mock.Mock()
        fenster.t = _t("de")
        fenster._sperre = threading.Lock()
        fenster._z = {}
        fenster._abbruch = False
        fenster._einstellung = lambda schluessel, vorgabe=None: vorgabe
        fenster._fmt = lambda n: "%d B" % n
        fenster._werkzeug_forge = lambda: "forge.exe"
        fenster._popen_extra = lambda: {}
        fenster.g._ps4_paket_nachsignieren.return_value = ""
        fenster.g._ps4_kennung_grund.return_value = ""
        fenster.zeilen = []
        fenster._melden = fenster.zeilen.append
        fenster._ende_bei_fehler = lambda exc: {"ok": False, "text": str(exc)}
        fenster._paket_behalten = lambda ende, paket, temp: ende
        return fenster

    def test_der_auftrag_stellt_wieder_her_und_liest_die_quelle_neu(self) -> None:
        reihenfolge: list = []
        fenster = self._bau_fenster()
        neu = types.SimpleNamespace(pfad=self.bild)
        wiederhergestellt = _t()("ps5pkg.forge_wiederhergestellt_log", name="Spiel.exfat")

        def wiederherstellen(exe, abbild, **kw):
            reihenfolge.append(("wiederherstellen", exe, abbild, sorted(kw)))
            self.assertEqual([], fenster.zeilen, "vor dem Erfolg steht nicht da, das Abbild sei wiederhergestellt")

        def lesen(exe, pfad, arbeit, **kw):
            reihenfolge.append(("lesen", exe, pfad, arbeit, sorted(kw)))
            self.assertEqual([wiederhergestellt], fenster.zeilen, "gelesen wird erst das wiederhergestellte Abbild")
            return neu

        with mock.patch.object(pf.forge, "wiederherstellen", side_effect=wiederherstellen), \
                mock.patch.object(pf.forge, "lesen", side_effect=lesen):
            pf.Ps5PkgFenster._lauf_wiederherstellen(fenster, self.info, "ffpkg", "D:\\arbeit")
        self.assertEqual([("wiederherstellen", "forge.exe", self.bild, ["abbruch", "popen_extra"]),
                          ("lesen", "forge.exe", self.bild, "D:\\arbeit", ["abbruch", "popen_extra"])], reihenfolge)
        self.assertEqual({"ok": True, "neu": neu, "abbild": "ffpkg"}, fenster._z["fertig"])

    def test_scheitert_das_wiederherstellen_wird_nicht_neu_gelesen(self) -> None:
        Path(self.bild + fc.JOURNAL_ENDUNG).write_bytes(b"x")          # bleibt liegen: Forge konnte es nicht auswerten
        fenster = self._bau_fenster()
        with mock.patch.object(pf.forge, "lesen") as gelesen, \
                mock.patch.object(pf.forge, "wiederherstellen", side_effect=wz.Fehler(KEINS)):
            pf.Ps5PkgFenster._lauf_wiederherstellen(fenster, self.info, "", self.ordner)
        gelesen.assert_not_called()
        ende = fenster._z["fertig"]
        self.assertFalse(ende["ok"])
        self.assertNotIn("neu_lesen", ende, "die Quelle ist unveraendert - was das Fenster ueber sie weiss, gilt weiter")
        self.assertIn("kein Protokoll zum Rückgängigmachen", fc.fehler_verstaendlich(ende["text"], _t("de")))
        self.assertEqual([], fenster.zeilen, "ohne Erfolg steht nicht da, das Abbild sei wiederhergestellt")

    def test_laesst_sich_die_quelle_danach_nicht_lesen_ist_es_ein_fehlschlag(self) -> None:
        fenster = self._bau_fenster()
        with mock.patch.object(pf.forge, "wiederherstellen"), \
                mock.patch.object(pf.forge, "lesen", side_effect=wz.Fehler("unlesbar")):
            pf.Ps5PkgFenster._lauf_wiederherstellen(fenster, self.info, "", self.ordner)
        self.assertEqual({"ok": False, "text": "unlesbar", "neu_lesen": True}, fenster._z["fertig"],
                         "das Protokoll ist weg: Das Fenster liest die Quelle neu, statt den alten Stand zu behalten")
        self.assertEqual([_t()("ps5pkg.forge_wiederhergestellt_log", name="Spiel.exfat")], fenster.zeilen,
                         "wiederhergestellt ist das Abbild trotzdem - das steht da")

    def test_war_forge_beim_abbrechen_schon_fertig_wird_die_quelle_neu_gelesen(self) -> None:
        """Abgebrochen, und das Protokoll ist weg (Forge war fertig): Die Quelle wird neu gelesen. ``forge.wiederherstellen`` selbst
        meldet das seit dem Gegenlesen am 28.12.2026 nicht mehr als Abbruch; der Zweig bleibt fuer den Abbruch beim Neu-Lesen danach."""
        for fertig in (True, False):
            with self.subTest(forge_war_fertig=fertig):
                journal = Path(self.bild + fc.JOURNAL_ENDUNG)
                journal.write_bytes(b"x")
                fenster = self._bau_fenster()
                fenster._ende_bei_fehler = lambda exc: {"ok": True, "abgebrochen": True, "text": "abgebrochen"}

                def wiederherstellen(_exe, _abbild, **_kw):
                    if fertig:
                        journal.unlink()
                    raise wz.Fehler("abgebrochen")

                with mock.patch.object(pf.forge, "wiederherstellen", side_effect=wiederherstellen), \
                        mock.patch.object(pf.forge, "lesen") as gelesen:
                    pf.Ps5PkgFenster._lauf_wiederherstellen(fenster, self.info, "", self.ordner)
                gelesen.assert_not_called()
                self.assertEqual(fertig, bool(fenster._z["fertig"].get("neu_lesen")))
                self.assertTrue(fenster._z["fertig"]["abgebrochen"])

    def test_ein_paket_wird_danach_als_paket_gelesen(self) -> None:
        """Weg Paket -> Abbild: Forge lehnt ein Paket mit Protokoll daneben ab (gemessen 28.12.2026). Neu gelesen wird es wie beim Waehlen
        der Quelle - mit ffpfsc-pkg-tool; von Dump Forge gelesen stand es danach als Abbild in der Liste."""
        paket = os.path.join(self.ordner, "Spiel.pkg")
        Path(paket).write_bytes(b"paket")
        info = types.SimpleNamespace(titel="Spiel", title_id="PPSA01557", pfad=paket, groesse=1000, ist_ordner=False)
        fenster = self._bau_fenster()
        fenster._werkzeug = lambda: "pkgtool.exe"
        fenster._passcode = lambda: "PASS"
        neu = types.SimpleNamespace(pfad=paket)
        with mock.patch.object(pf.forge, "wiederherstellen") as wieder, mock.patch.object(pf.forge, "lesen") as forge_liest, \
                mock.patch.object(pf.wz, "lesen", return_value=neu) as paket_liest:
            pf.Ps5PkgFenster._lauf_wiederherstellen(fenster, info, "exfat", "D:\\arbeit")
        wieder.assert_called_once()
        forge_liest.assert_not_called()
        paket_liest.assert_called_once_with("pkgtool.exe", paket, "D:\\arbeit", passcode="PASS", popen_extra={})
        self.assertEqual({"ok": True, "neu": neu, "abbild": "exfat"}, fenster._z["fertig"])

    def test_der_bau_selbst_fasst_die_quelle_nicht_an(self) -> None:
        fenster = self._bau_fenster()
        temp, ziel = tempfile.mkdtemp(dir=self.ordner), tempfile.mkdtemp(dir=self.ordner)

        def bauen(exe, quelle, ziel_datei, **kw):
            Path(ziel_datei).write_bytes(b"\x7fFIH")
            return fc.ForgeBau(pfad=ziel_datei)

        with mock.patch.object(pf.forge, "bauen", side_effect=bauen), mock.patch.object(pf.forge, "wiederherstellen") as wieder:
            ende = pf.Ps5PkgFenster._lauf_bauen_forge(fenster, self.info, ziel, {"temp": temp, "format": "pkg", "name": "Spiel.pkg",
                                                                               "wiederherstellen": True})
        self.assertTrue(ende["ok"], ende)
        wieder.assert_not_called()
        self.assertEqual([], [z for z in fenster.zeilen if "wiederher" in z])

    def _ende_fenster(self, ziel: str):
        fenster = mock.Mock()
        fenster.t = _t("de")
        fenster._job = {"art": "wiederherstellen", "info": self.info, "ziel": ziel}
        fenster._staging = []
        fenster.zeilen = []
        fenster._protokoll = fenster.zeilen.append
        fenster._abbruch = False
        fenster._wahl_offen = ""
        fenster.aktuell = self.info
        fenster.pakete = [self.info]
        fenster._ergebnis_namen = {}
        fenster._sperre = threading.Lock()
        fenster._z = {"verworfen": set(), "lesen_laeuft": 0}
        fenster._wiederhergestelltes_uebernehmen = (
            lambda alt, ende: pf.Ps5PkgFenster._wiederhergestelltes_uebernehmen(fenster, alt, ende))
        return fenster

    def test_nach_dem_auftrag_gilt_die_neu_gelesene_quelle_und_der_bau_beginnt(self) -> None:
        fenster = self._ende_fenster("D:\\ziel")
        neu = types.SimpleNamespace(pfad=self.bild)
        reihe = mock.Mock()
        fenster._gelesen_uebernehmen = reihe.uebernehmen
        reihe.uebernehmen.side_effect = lambda fertig, waehlen: setattr(fenster, "aktuell", fertig[0])
        fenster._forge_bauen_starten = reihe.bauen
        pf.Ps5PkgFenster._job_beendet(fenster, {"ok": True, "neu": neu, "abbild": "ffpkg"})
        self.assertEqual([mock.call.uebernehmen([neu], self.bild), mock.call.bauen(neu, "D:\\ziel", "ffpkg")], reihe.mock_calls,
                         "erst die neu gelesene Quelle, dann der Bau mit ihr")
        self.assertIsNone(fenster._job)
        fenster._nach_erfolg.assert_not_called()
        self.assertEqual([], fenster.zeilen)

    def test_ist_inzwischen_eine_andere_quelle_gewaehlt_baut_der_auftrag_nicht(self) -> None:
        fenster = self._ende_fenster("D:\\ziel")
        fenster.aktuell = types.SimpleNamespace(pfad="D:\\andere.exfat")
        neu = types.SimpleNamespace(pfad=self.bild)
        pf.Ps5PkgFenster._job_beendet(fenster, {"ok": True, "neu": neu, "abbild": ""})
        fenster._gelesen_uebernehmen.assert_called_once_with([neu], self.bild)
        fenster._forge_bauen_starten.assert_not_called()

    def test_nach_einem_gescheiterten_auftrag_wird_nicht_gebaut(self) -> None:
        fenster = self._ende_fenster("D:\\ziel")
        pf.Ps5PkgFenster._job_beendet(fenster, {"ok": False, "text": KEINS})
        fenster._forge_bauen_starten.assert_not_called()
        fenster._gelesen_uebernehmen.assert_not_called()
        fenster._lesen_starten.assert_not_called()
        self.assertEqual(1, len(fenster.zeilen))
        self.assertIn("kein Protokoll zum Rückgängigmachen", fenster.zeilen[0])

    def test_nennt_das_quellfeld_schon_eine_andere_quelle_baut_der_auftrag_nicht(self) -> None:
        """Im Feld steht schon eine neue Quelle, die noch gelesen wird (``_wahl_offen``): STARTEN wiese das ab - der Auftrag auch."""
        fenster = self._ende_fenster("D:\\ziel")
        fenster._wahl_offen = "D:\\neu.exfat"
        neu = types.SimpleNamespace(pfad=self.bild)
        fenster._gelesen_uebernehmen.side_effect = lambda fertig, waehlen: setattr(fenster, "aktuell", fertig[0])
        pf.Ps5PkgFenster._job_beendet(fenster, {"ok": True, "neu": neu, "abbild": ""})
        fenster._gelesen_uebernehmen.assert_called_once_with([neu], self.bild)
        fenster._forge_bauen_starten.assert_not_called()

    def test_nach_abbrechen_folgt_kein_bau_die_neue_quelle_gilt_trotzdem(self) -> None:
        """ABBRECHEN kam, als der Auftrag gerade noch fertig wurde: Die Quelle ist wiederhergestellt und neu gelesen - gebaut wird nicht."""
        fenster = self._ende_fenster("D:\\ziel")
        fenster._abbruch = True
        neu = types.SimpleNamespace(pfad=self.bild)
        fenster._gelesen_uebernehmen.side_effect = lambda fertig, waehlen: setattr(fenster, "aktuell", fertig[0])
        pf.Ps5PkgFenster._job_beendet(fenster, {"ok": True, "neu": neu, "abbild": ""})
        fenster._gelesen_uebernehmen.assert_called_once_with([neu], self.bild)
        fenster._forge_bauen_starten.assert_not_called()
        self.assertEqual([_t()("ps4pkg.status_cancelled")], fenster.zeilen)

    def test_ohne_neu_gelesene_quelle_liest_das_fenster_die_wiederhergestellte_selbst(self) -> None:
        """Abbruch oder Lesefehler nach dem Wiederherstellen: Bliebe das alte Objekt, baute der naechste STARTEN ohne Frage mit dem
        Stand des halb geaenderten Abbilds."""
        for name, ende in (("abgebrochen", {"ok": True, "abgebrochen": True, "text": "Vorgang abgebrochen.", "neu_lesen": True}),
                           ("lesefehler", {"ok": False, "text": "unlesbar", "neu_lesen": True})):
            with self.subTest(name):
                fenster = self._ende_fenster("D:\\ziel")
                pf.Ps5PkgFenster._job_beendet(fenster, ende)
                fenster._lesen_starten.assert_called_once_with([self.bild])
                fenster._forge_bauen_starten.assert_not_called()
                self.assertEqual(1, len(fenster.zeilen))
                self.assertEqual(self.bild, fenster._wahl_offen, "bis sie neu gelesen ist, gilt die Quelle als noch nicht eingelesen")
                self.assertGreater(fenster._z["wiederhergestellt"][self.bild], 0.0)
        fenster = self._ende_fenster("D:\\ziel")
        fenster._z["verworfen"].add(self.bild)    # inzwischen in den Optionen aus der Liste genommen: nicht wieder einblenden
        fenster.pakete = []
        pf.Ps5PkgFenster._job_beendet(fenster, {"ok": False, "text": "unlesbar", "neu_lesen": True})
        fenster._lesen_starten.assert_not_called()
        self.assertEqual("", fenster._wahl_offen)

    def test_nach_aktualisieren_waehrend_des_auftrags_wird_die_quelle_trotzdem_neu_gelesen(self) -> None:
        """AKTUALISIEREN leert die Liste und liest alles neu - womoeglich mitten im Wiederherstellen. Das alte Objekt steht dann nicht
        mehr in der Liste; die Quelle ist aber nicht entfernt, und ihr Stand von eben gilt nicht (zweites Gegenlesen 28.12.2026)."""
        for name, pakete in (("liste noch leer", []), ("schon neu eingetragen", [types.SimpleNamespace(pfad=self.bild)])):
            with self.subTest(name):
                fenster = self._ende_fenster("D:\\ziel")
                fenster.pakete = pakete
                pf.Ps5PkgFenster._job_beendet(
                    fenster, {"ok": True, "abgebrochen": True, "text": "Vorgang abgebrochen.", "neu_lesen": True})
                fenster._lesen_starten.assert_called_once_with([self.bild])

    def test_was_der_anwender_inzwischen_gewaehlt_hat_bleibt_gewaehlt(self) -> None:
        for name, aktuell, offen in (("andere Quelle in der Liste", types.SimpleNamespace(pfad="D:\\andere.exfat"), ""),
                                     ("das Quellfeld nennt schon eine neue", None, "D:\\neu.exfat")):
            with self.subTest(name):
                fenster = self._ende_fenster("D:\\ziel")
                if aktuell is not None:
                    fenster.aktuell = aktuell
                fenster._wahl_offen = offen
                pf.Ps5PkgFenster._job_beendet(fenster, {"ok": False, "text": "unlesbar", "neu_lesen": True})
                fenster._lesen_starten.assert_called_once_with([self.bild])
                self.assertEqual(offen, fenster._wahl_offen)

    def test_starten_baut_nicht_mit_dem_alten_objekt_solange_die_quelle_nicht_neu_gelesen_ist(self) -> None:
        """Wiederhergestellt, aber das Neu-Lesen laeuft noch oder scheiterte wieder: STARTEN nahm das alte Objekt - und baute ohne
        Frage mit Name, Platz und Empfehlungen des halb geaenderten Abbilds (zweites Gegenlesen 28.12.2026)."""
        self.info.groesse_offen = False
        for name, liest in (("liest noch", 1), ("wieder unlesbar", 0)):
            with self.subTest(name):
                fenster = self._ende_fenster("D:\\ziel")
                fenster._uebergabe = None
                fenster.vor_start = None
                pf.Ps5PkgFenster._job_beendet(fenster, {"ok": False, "text": "unlesbar", "neu_lesen": True})
                fenster._z["lesen_laeuft"] = liest
                fenster._status.reset_mock()
                pf.Ps5PkgFenster._starten(fenster)
                fenster._pruefung_laeuft.assert_not_called()         # so weit kommt STARTEN nicht: Es nimmt ``aktuell`` gar nicht
                fenster._forge_bauen_starten.assert_not_called()
                if liest:
                    fenster._status.assert_called_once_with(_t()("ps5pkg.wahl_liest"))
                else:
                    fenster._fehler.assert_called_once_with(_t()("ps5pkg.wahl_unlesbar", name=os.path.basename(self.bild)))

    def test_am_ende_des_auftrags_wird_die_neu_gelesene_quelle_wirklich_gewaehlt(self) -> None:
        """Mit der echten Uebernahme (``_gelesen_uebernehmen``): Das neu gelesene Objekt ersetzt das alte in der Liste und wird
        ``aktuell`` - nur dann beginnt der Bau. Haengt daran, dass das Lesen den Pfad der Quelle woertlich uebernimmt."""
        fenster = self._ende_fenster("D:\\ziel")
        fenster._cover_ordner = []
        fenster._gelesen_uebernehmen = lambda fertig, waehlen: pf.Ps5PkgFenster._gelesen_uebernehmen(fenster, fertig, waehlen)
        fenster._paket_waehlen = lambda gewaehlen_info, aus_liste=False: setattr(fenster, "aktuell", gewaehlen_info)
        neu = types.SimpleNamespace(pfad=self.bild, arbeit="")
        pf.Ps5PkgFenster._job_beendet(fenster, {"ok": True, "neu": neu, "abbild": "exfat"})
        self.assertEqual([neu], fenster.pakete)
        self.assertIs(neu, fenster.aktuell)
        fenster._forge_bauen_starten.assert_called_once_with(neu, "D:\\ziel", "exfat")

    def _lese_fenster(self):
        fenster = mock.Mock()
        fenster.t = _t("de")
        fenster._sperre = threading.Lock()
        fenster._schliesst = False
        fenster._z = {"lesen_laeuft": 0, "verworfen": set(), "gelesen": [], "lesefehler": "", "wiederhergestellt": {}}
        fenster._arbeitsordner.return_value = self.ordner
        fenster._popen_extra.return_value = {}
        return fenster

    def _lesen(self, fenster, pfade: "list[str]", waehrenddessen=None) -> list:
        """Das echte ``_lesen_starten`` samt Arbeitsfaden (hier im Aufrufer); zurueck kommt, was das Fenster uebernehmen wuerde."""
        def lesen(_exe, pfad, _arbeit, popen_extra=None):
            if waehrenddessen is not None:
                waehrenddessen(pfad)
            return types.SimpleNamespace(pfad=pfad, arbeit=pfad + ".cover")

        with mock.patch.object(pf.threading, "Thread") as faden, mock.patch.object(pf.forge, "abbild_art", return_value="exfat"), \
                mock.patch.object(pf.forge, "lesen", side_effect=lesen):
            pf.Ps5PkgFenster._lesen_starten(fenster, pfade)
            faden.call_args.kwargs["target"]()
        (fertig, _waehlen), = fenster._z["gelesen"]
        self.assertEqual(0, fenster._z["lesen_laeuft"])
        return fertig

    def test_ein_lesen_das_vor_dem_ende_des_wiederherstellens_begann_gilt_nicht(self) -> None:
        """AKTUALISIEREN (oder dieselbe Quelle noch einmal gewaehlt), waehrend Dump Forge wiederherstellt: Dieses Lesen kann den halb
        geaenderten Stand zeigen. Kam es nach dem Auftrag an, ersetzte es die eben neu gelesene Quelle (zweites Gegenlesen)."""
        andere = os.path.join(self.ordner, "Anderes.exfat")
        fenster = self._lese_fenster()

        def auftrag_endet(pfad: str) -> None:      # waehrend dieses Lesens holt der Takt das Ende des Auftrags ab
            if pfad == self.bild:
                fenster._z["wiederhergestellt"][self.bild] = time.monotonic() + 60.0

        fertig = self._lesen(fenster, [self.bild, andere], auftrag_endet)
        self.assertEqual([andere], [i.pfad for i in fertig], "nur das Abbild, das nicht gerade wiederhergestellt wurde")
        fenster._cover_ordner_entfernen.assert_called_once_with([self.bild + ".cover"])

    def test_ein_lesen_nach_dem_wiederherstellen_gilt(self) -> None:
        """Das Neu-Lesen, das das Fenster am Ende des Auftrags selbst beginnt - auch im selben Augenblick wie die Marke."""
        fenster = self._lese_fenster()
        fenster._z["wiederhergestellt"][self.bild] = time.monotonic()
        fertig = self._lesen(fenster, [self.bild])
        self.assertEqual([self.bild], [i.pfad for i in fertig])
        fenster._cover_ordner_entfernen.assert_called_once_with([])
        # ein Fenster ohne den Eintrag (aeltere Vorrichtungen in anderen Tests) liest wie bisher
        fenster = self._lese_fenster()
        del fenster._z["wiederhergestellt"]
        self.assertEqual([self.bild], [i.pfad for i in self._lesen(fenster, [self.bild])])

    def test_ein_gemerkter_ergebnisname_gilt_nach_dem_wiederherstellen_nicht_mehr(self) -> None:
        fenster = self._ende_fenster("D:\\ziel")
        eigener = (os.path.normcase(os.path.abspath(self.bild)), "pkg", "{title}")
        fremder = (os.path.normcase(os.path.abspath("D:\\andere.exfat")), "pkg", "{title}")
        fenster._ergebnis_namen = {eigener: "Name vom halb geaenderten Abbild", fremder: "bleibt"}
        pf.Ps5PkgFenster._job_beendet(fenster, {"ok": True, "neu": types.SimpleNamespace(pfad=self.bild), "abbild": ""})
        self.assertEqual({fremder: "bleibt"}, fenster._ergebnis_namen)
        # nach einem gescheiterten Wiederherstellen (die Quelle ist unveraendert) bleibt der Name
        fenster = self._ende_fenster("D:\\ziel")
        fenster._ergebnis_namen = {eigener: "bleibt"}
        pf.Ps5PkgFenster._job_beendet(fenster, {"ok": False, "text": KEINS})
        self.assertEqual({eigener: "bleibt"}, fenster._ergebnis_namen)

    def test_beim_schliessen_wird_auch_der_cover_ordner_eines_fertigen_auftrags_geraeumt(self) -> None:
        """Der Auftrag war fertig, der Takt hatte sein Ende noch nicht abgeholt: Der Cover-Ordner der neu gelesenen Quelle blieb liegen."""
        fenster = mock.Mock()
        fenster._sperre = threading.Lock()
        fenster._job = None
        fenster._takt_id = None
        fenster._cover_ordner = ["D:\\a"]
        fenster._z = {"gelesen": [([types.SimpleNamespace(arbeit="D:\\b")], "")],
                      "fertig": {"ok": True, "neu": types.SimpleNamespace(pfad=self.bild, arbeit="D:\\cover"), "abbild": ""}}
        pf.Ps5PkgFenster._bei_zerstoerung(fenster, types.SimpleNamespace(widget=fenster.win))
        fenster._cover_ordner_entfernen.assert_called_once_with(["D:\\a", "D:\\b", "D:\\cover"])
        # das Ende eines anderen Auftrags traegt keine Quelle
        fenster = mock.Mock()
        fenster._sperre = threading.Lock()
        fenster._job = None
        fenster._takt_id = None
        fenster._cover_ordner = []
        fenster._z = {"gelesen": [], "fertig": {"ok": True, "pkg": "D:\\x.pkg"}}
        pf.Ps5PkgFenster._bei_zerstoerung(fenster, types.SimpleNamespace(widget=fenster.win))
        fenster._cover_ordner_entfernen.assert_called_once_with([])

    def test_ist_das_fenster_schon_zu_raeumt_der_auftrag_den_cover_ordner_selbst(self) -> None:
        for zu in (True, False):
            with self.subTest(zu=zu):
                fenster = self._bau_fenster()
                fenster._schliesst = zu
                neu = types.SimpleNamespace(pfad=self.bild, arbeit="D:\\cover")
                with mock.patch.object(pf.forge, "wiederherstellen"), mock.patch.object(pf.forge, "lesen", return_value=neu):
                    pf.Ps5PkgFenster._lauf_wiederherstellen(fenster, self.info, "", self.ordner)
                fenster._cover_ordner_entfernen.assert_called_once_with(["D:\\cover"] if zu else [])

    def test_waehrend_des_wiederherstellens_nennt_die_seite_dump_forge(self) -> None:
        self.assertEqual("Dump Forge", pf.Ps5PkgFenster._werkzeug_name(mock.Mock(), "wiederherstellen", self.info))
        self.assertEqual("LibProsperoPkg", pf.Ps5PkgFenster._werkzeug_name(mock.Mock(), "pruefen", self.info))

    def test_der_auftrag_zeigt_was_er_tut_und_fragt_nicht_nach_dem_loeschen(self) -> None:
        fenster = mock.Mock()
        fenster.t = _t("de")
        fenster._sperre = threading.Lock()
        fenster._z = {}
        fenster._beim_start = ["Zeile eines Baus"]
        fenster.zeilen = []
        fenster._protokoll = fenster.zeilen.append
        fenster.ERGEBNIS_ARTEN = pf.Ps5PkgFenster.ERGEBNIS_ARTEN
        fenster._loeschen_vorbereiten = lambda art, info: pf.Ps5PkgFenster._loeschen_vorbereiten(fenster, art, info)
        lauf = mock.Mock()
        with mock.patch.object(pf.threading, "Thread") as faden:
            pf.Ps5PkgFenster._job_starten(fenster, "wiederherstellen", lauf, self.info, "D:\\ziel")
        fenster.g._quelle_loeschen_bestaetigen.assert_not_called()       # auch mit dem Haken "Quelle nach Erfolg loeschen"
        self.assertNotIn("wiederherstellen", pf.Ps5PkgFenster.MELDUNG_ARTEN)
        self.assertEqual("wiederherstellen", fenster._job["art"])
        fenster.auftrag_var.set.assert_called_once_with(_t()("ps5pkg.job_wiederherstellen", name="Spiel [PPSA01557]"))
        fenster._balken_wandern.assert_called_once_with(True)
        self.assertEqual([_t()("ps5pkg.forge_wiederherstellen_log", name="Spiel.exfat")], fenster.zeilen,
                         "die Datei und was mit ihr geschieht; die Zeilen eines Baus gehoeren nicht dazu")
        self.assertIs(lauf, faden.call_args.kwargs["target"])
        self.assertEqual((self.info, "D:\\ziel", "wiederherstellen"), faden.call_args.kwargs["args"])


class AufgabenTests(unittest.TestCase):
    """Aufgaben 5/6 (``_forge_umwandeln``): fragen, bei Ja wiederherstellen, ohne Fenster nichts aendern."""

    def setUp(self) -> None:
        self._temp = tempfile.TemporaryDirectory()
        self.addCleanup(self._temp.cleanup)
        self.bild = os.path.join(self._temp.name, "Spiel.ffpkg")
        Path(self.bild).write_bytes(b"abbild")
        Path(self.bild + fc.JOURNAL_ENDUNG).write_bytes(b"x")

    def _gui(self, antwort: bool, cli: bool = False):
        gui = mock.Mock()
        gui._t = _t("de")
        gui.protokoll = []
        gui._append_to_log = gui.protokoll.append
        # Die echte Statuszeile: Waehrend eines Laufs schreibt sie eine neue Taetigkeit selbst ins Protokoll ("[…] ...").
        gui.root = mock.Mock()
        gui._taetigkeit_zuletzt = ""
        gui._taetigkeit_kern = APP.PS5ConverterGUI._taetigkeit_kern
        gui._taetigkeit_protokollieren = lambda text: APP.PS5ConverterGUI._taetigkeit_protokollieren(gui, text)
        gui._set_status = lambda text: APP.PS5ConverterGUI._set_status(gui, text)
        gui._ask_yesno_threadsafe = mock.Mock(return_value=antwort)
        gui._cli_mode = cli
        gui.is_running = True
        gui._werkzeug_popen_extra = lambda: {"p": 1}
        return gui

    def _klaeren(self, gui):
        return APP.PS5ConverterGUI._forge_wiederherstellen_klaeren(gui, "forge.exe", self.bild)

    def test_ja_stellt_wieder_her_und_zeigt_beide_schritte(self) -> None:
        gui = self._gui(True)
        start = _t()("progress.log_taetigkeit", text=_t()("ps5pkg.forge_wiederherstellen_log", name="Spiel.ffpkg"))

        def vorher(*_a, **_k) -> None:
            self.assertEqual([start], gui.protokoll, "die Zeile steht im Protokoll, bevor Forge die Quelle anfasst")

        with mock.patch.object(fc, "wiederherstellen", side_effect=vorher) as wieder:
            self.assertIs(True, self._klaeren(gui))
        titel, frage = gui._ask_yesno_threadsafe.call_args.args[:2]
        self.assertEqual(_t()("ps5pkg.forge_unterbrochen_titel"), titel)
        self.assertIn("„Spiel.ffpkg“", frage)
        self.assertIn("„Spiel.ffpkg.forge-undo“", frage)
        self.assertEqual(("forge.exe", self.bild), wieder.call_args.args)
        self.assertEqual({"p": 1}, wieder.call_args.kwargs["popen_extra"])
        self.assertEqual([start, _t()("ps5pkg.forge_wiederhergestellt_log", name="Spiel.ffpkg") + "\n"], gui.protokoll,
                         "beide Schritte stehen im Protokoll, jeder einmal")
        self.assertEqual(_t()("ps5pkg.forge_wiederherstellen_log", name="Spiel.ffpkg"), gui._status_text_zuletzt,
                         "auch die Statuszeile sagt es")

    def test_nein_aendert_nichts_und_sagt_warum(self) -> None:
        gui = self._gui(False)
        with mock.patch.object(fc, "wiederherstellen") as wieder:
            self.assertIs(False, self._klaeren(gui))
        wieder.assert_not_called()
        self.assertEqual([_t()("log.auto.0088", v0=_t()("ps5pkg.forge_unterbrochen_log_nein", name="Spiel.ffpkg"))], gui.protokoll)

    def test_ohne_fenster_wird_die_quelle_nicht_geaendert(self) -> None:
        gui = self._gui(True, cli=True)
        with mock.patch.object(fc, "wiederherstellen") as wieder:
            self.assertIs(False, self._klaeren(gui))
        wieder.assert_not_called()
        gui._ask_yesno_threadsafe.assert_not_called()
        self.assertEqual(1, len(gui.protokoll))
        self.assertIn("Ohne Fenster ändert das Programm die Quelle nicht", gui.protokoll[0])
        self.assertIn("Spiel.ffpkg.forge-undo", gui.protokoll[0])
        self.assertIn("--wiederherstellen", gui.protokoll[0], "die Absage nennt den Schalter")

    def test_ohne_fenster_stellt_der_schalter_wieder_her(self) -> None:
        """``--wiederherstellen`` ist auf der Kommandozeile die Bestaetigung (Nachtrag 28.12.2026): keine Frage, Forge stellt wieder her."""
        gui = self._gui(True, cli=True)
        gui._cli_wiederherstellen = True
        with mock.patch.object(fc, "wiederherstellen",
                               side_effect=lambda _exe, bild, **_k: os.remove(bild + fc.JOURNAL_ENDUNG)) as wieder:
            self.assertIs(True, self._klaeren(gui))
        gui._ask_yesno_threadsafe.assert_not_called()
        self.assertEqual([("forge.exe", self.bild)], [k.args for k in wieder.call_args_list])
        self.assertEqual(_t()("ps5pkg.forge_wiederhergestellt_log", name="Spiel.ffpkg") + "\n", gui.protokoll[-1])

    def test_ohne_dump_forge_steht_der_grund_da_und_niemand_fragt(self) -> None:
        """Bis zum Nachtrag am 28.12.2026 riefen die eigenen Wege des Programms die Klaerung ohne Befehlszeile gar nicht erst - und
        verwendeten das halb geaenderte Abbild."""
        grund = _t()("ps5pkg.forge_unterbrochen_ohne_forge", name="Spiel.ffpkg", journal="Spiel.ffpkg.forge-undo")
        self.assertIn("Dump-Forge-CLI", grund)
        for cli in (False, True):
            with self.subTest(cli=cli):
                gui = self._gui(True, cli=cli)
                gui._cli_wiederherstellen = True                # auch der Schalter hilft ohne Dump Forge nicht
                with mock.patch.object(fc, "wiederherstellen") as wieder:
                    self.assertIs(False, APP.PS5ConverterGUI._forge_wiederherstellen_klaeren(gui, "", self.bild))
                    self.assertIs(False, APP.PS5ConverterGUI._forge_wiederherstellen_klaeren(gui, "", self.bild, protokoll=False))
                wieder.assert_not_called()
                gui._ask_yesno_threadsafe.assert_not_called()
                self.assertEqual([_t()("log.auto.0088", v0=grund)] * 2, gui.protokoll)

    def test_ist_die_datei_in_gebrauch_wird_nicht_gefragt_und_nichts_gemerkt(self) -> None:
        """Dump Forge aendert sie vielleicht gerade noch in einem anderen Fenster: Bis zum Nachtrag am 28.12.2026 warnte davor nur ein
        Satz in der Frage. Gilt nur fuer den Augenblick - ist die Datei wieder frei, fragt das Programm."""
        gui = self._gui(True)
        gui._forge_unterbrochen_stand = {}
        satz = fc.EIGENE_SAETZE["in_gebrauch"].format(pfad=self.bild, wer="ps5-dump-forge")
        with mock.patch.object(fc, "gebrauch_fehler", return_value=satz) as sperre, \
                mock.patch.object(fc, "wiederherstellen") as wieder:
            self.assertIs(False, self._klaeren(gui))
        sperre.assert_called_once_with(self.bild)
        wieder.assert_not_called()
        gui._ask_yesno_threadsafe.assert_not_called()
        text = _t()("ps5pkg.forge_in_gebrauch", pfad=self.bild, wer="ps5-dump-forge")
        self.assertEqual([_t()("log.auto.0088", v0=text)], gui.protokoll)
        self.assertEqual(text, gui._forge_unterbrochen_zuletzt)
        self.assertEqual({}, gui._forge_unterbrochen_stand)
        with mock.patch.object(fc, "wiederherstellen", side_effect=lambda _exe, bild, **_k: os.remove(bild + fc.JOURNAL_ENDUNG)):
            self.assertIs(True, self._klaeren(gui))
        gui._ask_yesno_threadsafe.assert_called_once()
        self.assertEqual("", gui._forge_unterbrochen_zuletzt)

    def test_oeffnet_ein_anderes_programm_die_datei_nach_der_frage_ist_es_kein_fehler_von_forge(self) -> None:
        gui = self._gui(True)
        gui._forge_unterbrochen_stand = {}
        satz = fc.EIGENE_SAETZE["wird_geaendert"].format(pfad=self.bild)
        with mock.patch.object(fc, "wiederherstellen", side_effect=wz.Fehler(satz)):
            self.assertIs(False, self._klaeren(gui))
        text = _t()("ps5pkg.forge_wird_geaendert", pfad=self.bild)
        self.assertEqual(_t()("log.auto.0088", v0=text), gui.protokoll[-1], "ohne 'Dump Forge meldet einen Fehler' davor")
        self.assertEqual({}, gui._forge_unterbrochen_stand, "nichts, was fuer den ganzen Lauf gilt")

    def test_forges_grund_steht_uebersetzt_im_protokoll(self) -> None:
        gui = self._gui(True)
        with mock.patch.object(fc, "wiederherstellen", side_effect=wz.Fehler(KEINS)):
            self.assertIs(False, self._klaeren(gui))
        self.assertEqual(2, len(gui.protokoll), gui.protokoll)
        self.assertIn("kein Protokoll zum Rückgängigmachen", gui.protokoll[1])
        self.assertNotIn("could not be settled", gui.protokoll[1])
        self.assertNotIn(_t()("ps5pkg.forge_wiederhergestellt_log", name="Spiel.ffpkg") + "\n", gui.protokoll)

    def test_abbrechen_waehrend_der_frage_aendert_nichts(self) -> None:
        gui = self._gui(True)
        gui._ask_yesno_threadsafe.side_effect = lambda *a, **k: setattr(gui, "is_running", False) or True
        with mock.patch.object(fc, "wiederherstellen") as wieder:
            self.assertIs(False, self._klaeren(gui))
        wieder.assert_not_called()

    def test_der_forge_weg_fragt_vor_dem_arbeitsordner(self) -> None:
        for antwort in (False, True):
            with self.subTest(antwort=antwort):
                gui = self._gui(antwort)
                gui._forge_befehlszeile = lambda: "forge.exe"
                gui._forge_wiederherstellen_klaeren = mock.Mock(return_value=antwort)
                gui._temp_ordner_anlegen = mock.Mock(side_effect=OSError("kein Arbeitsordner im Test"))
                with mock.patch.object(fc, "bauen") as gebaut:
                    self.assertIs(False, APP.PS5ConverterGUI._forge_umwandeln(gui, self.bild, self._temp.name, "Spiel", "pkg"))
                gui._forge_wiederherstellen_klaeren.assert_called_once_with("forge.exe", self.bild)
                gebaut.assert_not_called()
                self.assertEqual(1 if antwort else 0, gui._temp_ordner_anlegen.call_count, "bei Nein entsteht kein Arbeitsordner")

    def test_eine_quelle_ohne_protokoll_loest_keine_frage_aus(self) -> None:
        os.remove(self.bild + fc.JOURNAL_ENDUNG)
        gui = self._gui(True)
        gui._forge_befehlszeile = lambda: "forge.exe"
        gui._temp_ordner_anlegen = mock.Mock(side_effect=OSError("kein Arbeitsordner im Test"))
        APP.PS5ConverterGUI._forge_umwandeln(gui, self.bild, self._temp.name, "Spiel", "pkg")
        gui._forge_wiederherstellen_klaeren.assert_not_called()
        gui._temp_ordner_anlegen.assert_called_once()


class SammelTests(unittest.TestCase):
    """Sammelkonvertierung nach ``.pkg``: Die Frage kommt vor dem Lauf, je Abbild hoechstens einmal; "Nein" ist ein Ueberspringer."""

    def setUp(self) -> None:
        self._temp = tempfile.TemporaryDirectory()
        self.addCleanup(self._temp.cleanup)
        self.ordner = Path(self._temp.name)
        self.ziel = self.ordner / "Ziel"
        self.ziel.mkdir()

    def _bild(self, name: str, unterbrochen: bool = True) -> str:
        pfad = self.ordner / name
        pfad.write_bytes(b"abbild")
        if unterbrochen:
            Path(str(pfad) + fc.JOURNAL_ENDUNG).write_bytes(b"x")
        return str(pfad)

    def _gui(self, antworten, cli: bool = False):
        gui = AufgabenTests._gui(self, True, cli)
        gui._ask_yesno_threadsafe = mock.Mock(side_effect=list(antworten))
        gui._forge_befehlszeile = lambda: "forge.exe"
        gui._forge_unterbrochen_stand = {}
        gui._quellfakten_zwischen = {}
        gui._forge_wiederherstellen_klaeren = (
            lambda exe, quelle, **k: APP.PS5ConverterGUI._forge_wiederherstellen_klaeren(gui, exe, quelle, **k))
        gui._batch_ueberschreiben = None
        gui._batch_arbeitskopie_vorab = True          # Punkt 2 der Vorpruefung fragt dann nicht
        gui._sony_metadaten_antwort = False           # Punkt 4 ebenso
        gui._batch_zielname = lambda src, _fmt: Path(src).stem
        gui._batch_unterbrochene_vorab_klaeren = (
            lambda quellen, ziel, fmt: APP.PS5ConverterGUI._batch_unterbrochene_vorab_klaeren(gui, quellen, ziel, fmt))
        return gui

    @staticmethod
    def _stellt_wieder_her(_exe, abbild, **_k) -> None:
        os.remove(abbild + fc.JOURNAL_ENDUNG)

    @staticmethod
    def _schluessel(pfad: str) -> str:
        return os.path.normcase(os.path.abspath(pfad))

    def test_die_vorpruefung_fragt_vor_dem_lauf_und_stellt_gleich_wieder_her(self) -> None:
        a, b, c = self._bild("A.exfat"), self._bild("B.ffpkg"), self._bild("C.exfat", unterbrochen=False)
        gui = self._gui([True, False])
        with mock.patch.object(fc, "wiederherstellen", side_effect=self._stellt_wieder_her) as wieder:
            self.assertTrue(APP.PS5ConverterGUI._batch_vorpruefung(gui, [a, b, c], str(self.ziel), "pkg"))
        fragen = [k.args[1] for k in gui._ask_yesno_threadsafe.call_args_list]
        self.assertEqual(2, len(fragen), "je unterbrochenem Abbild eine Frage - vor dem Lauf, nicht erst beim Abbild")
        self.assertIn("„A.exfat“", fragen[0])
        self.assertIn("„B.ffpkg“", fragen[1])
        self.assertEqual([("forge.exe", a)], [k.args for k in wieder.call_args_list], "nach Ja sofort, nach Nein nicht")
        self.assertEqual({self._schluessel(b): None}, gui._forge_unterbrochen_stand)
        self.assertEqual([_t()("progress.log_taetigkeit", text=_t()("ps5pkg.forge_wiederherstellen_log", name="A.exfat")),
                          _t()("ps5pkg.forge_wiederhergestellt_log", name="A.exfat") + "\n"], gui.protokoll,
                         "die Zeile zu Nein schreibt erst die Schleife, beim Abbild")

    def test_im_lauf_fragt_das_abbild_nicht_noch_einmal(self) -> None:
        b = self._bild("B.ffpkg")
        gui = self._gui([False])
        with mock.patch.object(fc, "wiederherstellen") as wieder:
            APP.PS5ConverterGUI._batch_vorpruefung(gui, [b, self._bild("C.exfat", unterbrochen=False)], str(self.ziel), "pkg")
            eintrag = APP.PS5ConverterGUI._batch_unterbrochenes_klaeren(gui, b, b)
            self.assertIs(False, APP.PS5ConverterGUI._forge_wiederherstellen_klaeren(gui, "forge.exe", b))
        wieder.assert_not_called()
        self.assertEqual(1, gui._ask_yesno_threadsafe.call_count, "eine Frage, vor dem Lauf")
        grund = _t()("ps5pkg.forge_unterbrochen_log_nein", name="B.ffpkg")
        self.assertEqual({"source": b, "output": "", "ok": False, "skipped": True, "skipped_unterbrochen": True, "detail": grund},
                         eintrag, "nach Nein ein Ueberspringer mit eigenem Grund")
        self.assertEqual([_t()("pkgquelle.log_uebersprungen", grund=grund) + "\n", _t()("log.auto.0088", v0=grund)], gui.protokoll)

    def test_ein_gescheitertes_wiederherstellen_wird_im_lauf_nicht_wiederholt(self) -> None:
        a = self._bild("A.exfat")
        gui = self._gui([True])
        with mock.patch.object(fc, "wiederherstellen", side_effect=wz.Fehler(KEINS)) as wieder:
            APP.PS5ConverterGUI._batch_vorpruefung(gui, [a, self._bild("C.exfat", unterbrochen=False)], str(self.ziel), "pkg")
            eintrag = APP.PS5ConverterGUI._batch_unterbrochenes_klaeren(gui, a, a)
        self.assertEqual(1, wieder.call_count)
        self.assertEqual(1, gui._ask_yesno_threadsafe.call_count)
        self.assertIs(False, eintrag["ok"])
        self.assertIs(False, eintrag["skipped"], "ein Fehlschlag, kein Ueberspringer")
        self.assertIn("kein Protokoll zum Rückgängigmachen", eintrag["detail"])
        self.assertNotIn("could not be settled", eintrag["detail"])
        self.assertEqual(2, sum("kein Protokoll zum Rückgängigmachen" in z for z in gui.protokoll), "vor dem Lauf und beim Abbild")

    def test_nach_dem_wiederherstellen_gilt_nichts_vorher_gelesenes_mehr(self) -> None:
        a = self._bild("A.exfat")
        gui = self._gui([True])
        gui._quellfakten_zwischen = {self._schluessel(a): "halb geaendert", "anderes": "bleibt"}
        with mock.patch.object(fc, "wiederherstellen", side_effect=self._stellt_wieder_her):
            self.assertIs(True, APP.PS5ConverterGUI._forge_wiederherstellen_klaeren(gui, "forge.exe", a))
        self.assertEqual({"anderes": "bleibt"}, gui._quellfakten_zwischen)
        self.assertEqual({}, gui._forge_unterbrochen_stand, "nach dem Wiederherstellen ist nichts zu merken")

    def test_nach_dem_wiederherstellen_wird_der_ergebnisname_neu_gebildet(self) -> None:
        """Mit einer Namensvorlage hat die Vorpruefung den Namen schon aus den Angaben des halb geaenderten Abbilds gebildet: Bliebe er
        gemerkt, hiesse das Ergebnis danach (zweites Gegenlesen 28.12.2026). Fremde Quellen und ein "Nein" aendern nichts."""
        a, b = self._bild("A.exfat"), self._bild("B.exfat")
        eigene = [(self._schluessel(a), fmt, "{title} [{title_id}]", "A") for fmt in ("pkg", "ffpfsc")]
        fremde = (self._schluessel(b), "pkg", "{title} [{title_id}]", "B")
        gui = self._gui([True])
        gui._ausgabe_cache = dict.fromkeys(eigene, "Halb [PPSA00001]") | {fremde: "Bleibt [PPSA00002]"}
        with mock.patch.object(fc, "wiederherstellen", side_effect=self._stellt_wieder_her):
            self.assertIs(True, APP.PS5ConverterGUI._forge_wiederherstellen_klaeren(gui, "forge.exe", a))
        self.assertEqual({fremde: "Bleibt [PPSA00002]"}, gui._ausgabe_cache)
        gui = self._gui([False])
        gui._ausgabe_cache = {fremde: "Bleibt [PPSA00002]"}
        with mock.patch.object(fc, "wiederherstellen") as wieder:
            self.assertIs(False, APP.PS5ConverterGUI._forge_wiederherstellen_klaeren(gui, "forge.exe", b))
        wieder.assert_not_called()
        self.assertEqual({fremde: "Bleibt [PPSA00002]"}, gui._ausgabe_cache)

    def test_keine_frage_fuer_pakete_uebersprungene_ziele_andere_formate_und_ohne_fenster(self) -> None:
        a, paket = self._bild("A.exfat"), self._bild("P.pkg")
        (self.ziel / "A.pkg").write_bytes(b"alt")
        faelle = {"ein Paket wird nicht neu gepackt": ([paket], "pkg", {}),
                  "das Ziel wird uebersprungen": ([a], "pkg", {"_batch_ueberschreiben": False}),
                  "anderes Zielformat": ([a], "ffpkg", {"_batch_ueberschreiben": True}),
                  "ohne Fenster": ([a], "pkg", {"_cli_mode": True, "_batch_ueberschreiben": True})}
        for name, (quellen, zielformat, werte) in faelle.items():
            with self.subTest(name):
                gui = self._gui([])
                for attribut, wert in werte.items():
                    setattr(gui, attribut, wert)
                with mock.patch.object(fc, "wiederherstellen") as wieder:
                    self.assertTrue(APP.PS5ConverterGUI._batch_vorpruefung(gui, quellen, str(self.ziel), zielformat))
                gui._ask_yesno_threadsafe.assert_not_called()
                wieder.assert_not_called()
                self.assertEqual([], gui.protokoll)
        # Gegenprobe: dieselbe Quelle, das Ziel wird ersetzt - dann wird gefragt
        gui = self._gui([False])
        gui._batch_ueberschreiben = True
        APP.PS5ConverterGUI._batch_vorpruefung(gui, [a], str(self.ziel), "pkg")
        self.assertEqual(1, gui._ask_yesno_threadsafe.call_count)

    def test_ein_ausgelassenes_abbild_loest_keine_sony_frage_aus(self) -> None:
        """Fenstermessung 28.12.2026: Die Vorpruefung las nach "Nein" trotzdem das halb geaenderte Abbild ("Pruefe Spiel 1 von 3")."""
        b, c = self._bild("B.ffpkg"), self._bild("C.exfat", unterbrochen=False)
        gui = self._gui([False])
        gui._sony_metadaten_antwort = None            # Punkt 4 der Vorpruefung ist an
        gui._quellfakten_der_quelle = mock.Mock(return_value=None)
        gui._sony_metadaten_klaeren = mock.Mock(return_value=False)
        with mock.patch.object(fc, "wiederherstellen"):
            self.assertTrue(APP.PS5ConverterGUI._batch_vorpruefung(gui, [b, c], str(self.ziel), "pkg"))
        self.assertEqual([c], [k.args[0] for k in gui._quellfakten_der_quelle.call_args_list],
                         "gelesen wird nur, was auch umgewandelt wird")
        self.assertEqual([_t()("progress.log_taetigkeit", text=_t()("status.batch_playgo_pruefen", nummer=2, gesamt=2))],
                         gui.protokoll)

    def test_ein_abbild_in_gebrauch_loest_keine_sony_frage_aus(self) -> None:
        """Gegenlesen 28.12.2026: "In Gebrauch" merkt sich Punkt 3 nicht (es gilt nur fuer den Augenblick) - Punkt 4 las das Abbild
        dann doch mit Forges ``inspect``, waehrend Dump Forge es in einem anderen Fenster noch aenderte."""
        b, c = self._bild("B.exfat"), self._bild("C.exfat", unterbrochen=False)
        gui = self._gui([])
        gui._sony_metadaten_antwort = None            # Punkt 4 der Vorpruefung ist an
        gui._quellfakten_der_quelle = mock.Mock(return_value=None)
        gui._sony_metadaten_klaeren = mock.Mock(return_value=False)
        satz = fc.EIGENE_SAETZE["in_gebrauch"].format(pfad=b, wer="ps5-dump-forge")
        with mock.patch.object(fc, "gebrauch_fehler", return_value=satz), mock.patch.object(fc, "wiederherstellen") as wieder:
            self.assertTrue(APP.PS5ConverterGUI._batch_vorpruefung(gui, [b, c], str(self.ziel), "pkg"))
        wieder.assert_not_called()
        gui._ask_yesno_threadsafe.assert_not_called()
        self.assertEqual({}, gui._forge_unterbrochen_stand, "gilt nur fuer den Augenblick")
        self.assertEqual([c], [k.args[0] for k in gui._quellfakten_der_quelle.call_args_list],
                         "gelesen wird nur, was auch umgewandelt wird")

    def test_abbrechen_in_der_frage_beendet_die_vorpruefung(self) -> None:
        a, b = self._bild("A.exfat"), self._bild("B.exfat")
        gui = self._gui([])
        gui._ask_yesno_threadsafe = mock.Mock(side_effect=lambda *_a, **_k: setattr(gui, "is_running", False) or True)
        with mock.patch.object(fc, "wiederherstellen") as wieder:
            self.assertFalse(APP.PS5ConverterGUI._batch_vorpruefung(gui, [a, b], str(self.ziel), "pkg"))
        wieder.assert_not_called()
        self.assertEqual(1, gui._ask_yesno_threadsafe.call_count, "nach dem Abbruch keine weitere Frage")
        self.assertEqual({}, gui._forge_unterbrochen_stand)

    def test_ohne_fenster_ist_es_ein_fehlschlag_mit_grund(self) -> None:
        a = self._bild("A.exfat")
        gui = self._gui([], cli=True)
        with mock.patch.object(fc, "wiederherstellen") as wieder:
            eintrag = APP.PS5ConverterGUI._batch_unterbrochenes_klaeren(gui, a, a)
        wieder.assert_not_called()
        self.assertIs(False, eintrag["skipped"])
        self.assertIn("Ohne Fenster ändert das Programm die Quelle nicht", eintrag["detail"])
        self.assertEqual(1, len(gui.protokoll), gui.protokoll)

    def test_der_weg_nach_pkg_klaert_bevor_er_die_quelle_liest(self) -> None:
        """Aufgabe 6 und jeder andere Weg nach ``.pkg``: erst wiederherstellen, dann Forges Angaben lesen und nach Sonys Tabelle fragen."""
        a = self._bild("A.exfat")
        for antwort in (False, True):
            with self.subTest(antwort=antwort):
                ereignisse: list = []
                gui = mock.Mock()
                gui._t = _t("de")
                gui.is_running = True
                gui._ps4_kennung_grund = lambda _q: ""
                gui._integration_gewaehlt = lambda: False
                gui._forge_befehlszeile = lambda: "forge.exe"
                gui._forge_wiederherstellen_klaeren = lambda exe, q: ereignisse.append(("klaeren", exe, q)) or antwort
                gui._quellfakten_der_quelle = lambda q: ereignisse.append(("lesen", q))
                gui._sony_metadaten_klaeren = lambda q, _f: bool(ereignisse.append(("sony", q)))
                gui._quellgroesse_ermitteln = lambda _q: 0
                gui._paket_ziel_stamm = lambda _q: "A"
                gui._forge_umwandeln = mock.Mock(return_value=True)
                self.assertIs(antwort, APP.PS5ConverterGUI._mode_zu_paket(gui, a, str(self.ziel)))
                self.assertEqual([("klaeren", "forge.exe", a)] + ([("lesen", a), ("sony", a)] if antwort else []), ereignisse)
                self.assertEqual(1 if antwort else 0, gui._forge_umwandeln.call_count)

    def _schleife(self, quellen: "list[str]", antwort: bool, zielformat: str = "pkg", fenster: bool = False,
                  ueberschreiben_echt: bool = False, wieder_effekt=None, quelle_loeschen: bool = False,
                  sperrgrund_echt: bool = False):
        """Die echte Schleife der Sammelkonvertierung, der Bau selbst ersetzt. Mit ``fenster`` laufen auch die Fragen vor dem Lauf.

        ``ueberschreiben_echt``: die echte Ueberschreib-Klaerung (sie raeumt ein altes Ergebnis weg). ``quelle_loeschen``: der Haken
        "Quelle nach Erfolg loeschen" - was dem Loeschen uebergeben wuerde, steht in ``app.test_loeschen``.
        """
        import tkinter as tk
        try:
            wurzel = tk._default_root or tk.Tk()
        except tk.TclError:
            self.skipTest("Keine Anzeige verfuegbar")
        wurzel.withdraw()
        app = APP.PS5ConverterGUI(wurzel)
        app._current_language = "de"
        app.is_running, app.root = True, (mock.Mock() if fenster else None)
        app._batch_sources = list(quellen)
        app._lauf_quelle_loeschen = quelle_loeschen
        app.test_loeschen = []
        log: list = []
        ereignisse: list = []

        def umwandeln(_art, _fmt, src, dst):
            ereignisse.append(("bau", os.path.basename(src)))
            app.task_final_output_path = os.path.join(dst, Path(src).stem + "." + zielformat)
            return True

        def lesen(quelle):
            """Forges Angaben zur Quelle (``inspect``) - "halb", solange das Protokoll der unterbrochenen Aenderung daneben liegt."""
            ereignisse.append(("lesen halb" if os.path.exists(str(quelle) + fc.JOURNAL_ENDUNG) else "lesen", os.path.basename(quelle)))

        def fragen(_titel, frage, *_a, **_k):
            ereignisse.append(("frage", frage.split("“")[0].split("„")[-1]))
            return antwort

        with mock.patch.multiple(app, _get_runtime_temp_dir=lambda anlegen=True: str(self.ordner),
                                 _get_selected_target_type=lambda *_a: zielformat, _batch_spiel_zeigen=mock.DEFAULT,
                                 _quellfakten_der_quelle=lesen, _ps4_haken_abschalten=lambda *_a: False,
                                 _batch_cover_vorladen=mock.DEFAULT, _append_to_log=lambda text, *a, **k: log.append(str(text)),
                                 _set_status=lambda text, *a, **k: None,
                                 _quellbericht_schreiben=lambda q: ereignisse.append(("bericht", os.path.basename(q))),
                                 _abbild_kennung_problem=lambda *_a: "",
                                 **({} if sperrgrund_echt else {"_conversion_block_reason": lambda *a, **k: ""}),
                                 _batch_arbeitskopien_raeumen=mock.DEFAULT,
                                 _verify_output_artifact=lambda *a, **k: {"ok": True, "detail": "ok"},
                                 _quelle_nach_erfolg_loeschen=lambda quelle, ergebnis, stempel: app.test_loeschen.append(
                                     (os.path.basename(quelle), stempel)),
                                 _execute_conversion_by_type=umwandeln, _forge_befehlszeile=lambda: "forge.exe",
                                 _ask_yesno_threadsafe=fragen,
                                 **({} if ueberschreiben_echt else {"_batch_ueberschreiben_klaeren": lambda *a, **k: True})), \
                mock.patch.object(fc, "wiederherstellen", side_effect=wieder_effekt or self._stellt_wieder_her) as wieder:
            ok = app._run_flexible_conversion("batch_convert", quellen[0], str(self.ziel))
        return app, ok, log, ereignisse, wieder

    def test_die_schleife_ueberspringt_nach_nein_und_baut_die_anderen(self) -> None:
        a, c = self._bild("A.exfat"), self._bild("C.exfat", unterbrochen=False)
        app, ok, log, ereignisse, wieder = self._schleife([a, c], antwort=False)
        wieder.assert_not_called()
        self.assertTrue(ok, "ein bewusst ausgelassenes Abbild macht den Lauf nicht zum Fehlschlag")
        self.assertEqual([("frage", "A.exfat"), ("bericht", "C.exfat"), ("bau", "C.exfat")], ereignisse,
                         "kein Bericht und kein Bau fuer das ausgelassene Abbild")
        erstes, zweites = app.task_batch_results
        self.assertEqual((False, True, True), (erstes["ok"], erstes["skipped"], erstes["skipped_unterbrochen"]))
        self.assertTrue(zweites["ok"])
        grund = _t()("ps5pkg.forge_unterbrochen_log_nein", name="A.exfat")
        self.assertEqual(grund, erstes["detail"])
        self.assertIn(_t()("pkgquelle.log_uebersprungen", grund=grund) + "\n", log)
        self.assertIn(_t()("batch.skipped_summary_unterbrochen", count=1), log)
        self.assertNotIn(_t()("batch.skipped_summary", count=1), log, "nicht der Grund 'lag schon im Zielformat vor'")
        self.assertTrue(os.path.exists(a + fc.JOURNAL_ENDUNG), "nach Nein bleibt alles, wie es ist")

    def test_eine_namensgleiche_quelle_hat_einen_eigenen_grund(self) -> None:
        """Bis zum 30.12.2026 hiess es "im Zielordner liegt schon ein Ergebnis dieses Namens" - die Quelle war aber nie umgewandelt."""
        a, gleich = self._bild("A.exfat", unterbrochen=False), self._bild("A.ffpkg", unterbrochen=False)
        app, ok, log, ereignisse, _wieder = self._schleife([a, gleich], antwort=True, ueberschreiben_echt=True)
        self.assertTrue(ok)
        self.assertEqual([("bau", "A.exfat")], [e for e in ereignisse if e[0] == "bau"])
        zweites = app.task_batch_results[1]
        self.assertEqual((False, True, True), (zweites["ok"], zweites["skipped"], zweites["skipped_namensgleich"]))
        self.assertNotIn("skipped_vorhanden", zweites)
        self.assertIn(_t()("batch.skipped_summary_namensgleich", count=1), log)
        self.assertNotIn(_t()("batch.skipped_summary_vorhanden", count=1), log)
        self.assertNotIn(_t()("batch.skipped_summary", count=1), log)

    def test_nach_nein_bleibt_das_alte_ergebnis_liegen(self) -> None:
        """Bis zum Gegenlesen am 28.12.2026 raeumte die Ueberschreib-Klaerung das alte Ergebnis weg, bevor das Abbild nach "Nein"
        uebersprungen wurde - das alte war geloescht, und nichts Neues entstand."""
        a, c = self._bild("A.exfat"), self._bild("C.exfat", unterbrochen=False)
        # Zielformat Dump-Ordner: Nur dort raeumt die Klaerung sofort (ein Ordner wird ersetzt, nicht aufgefuellt); eine Datei
        # ersetzen die Wege erst am Schluss.
        for name in ("A", "C"):
            (self.ziel / name).mkdir()
            (self.ziel / name / "alt.txt").write_bytes(b"altes Ergebnis " + name.encode())
        app, ok, _log, ereignisse, wieder = self._schleife([a, c], antwort=False, zielformat="folder", ueberschreiben_echt=True)
        wieder.assert_not_called()
        self.assertTrue(ok)
        self.assertEqual([("frage", "A.exfat"), ("bericht", "C.exfat"), ("bau", "C.exfat")], ereignisse)
        self.assertEqual(b"altes Ergebnis A", (self.ziel / "A" / "alt.txt").read_bytes(),
                         "aus dem ausgelassenen Abbild entsteht nichts - sein altes Ergebnis bleibt")
        self.assertFalse((self.ziel / "C").exists(), "der Ordner, der neu gebaut wird, ist wie bisher weggeraeumt (ohne Fenster ohne Frage)")
        self.assertTrue(app.task_batch_results[0]["skipped_unterbrochen"])

    def test_ein_ziel_das_stehen_bleibt_loest_keine_frage_aus(self) -> None:
        """Die beiden Faelle, in denen die Ueberschreib-Klaerung ohne Frage ueberspringt - dort fragt auch niemand nach dem Protokoll.
        Waechter: Sagt ``_batch_ziel_bleibt_ohne_frage`` Ja, muss ``_batch_ueberschreiben_klaeren`` ueberspringen (sonst wuerde ein
        halb geaendertes Abbild ohne Frage gebaut)."""
        klasse = APP.PS5ConverterGUI
        a = self._bild("A.exfat")
        ziel = self.ziel / "A.ffpfsc"

        def gui(gemerkt, erzeugt=()):
            g = mock.Mock()
            g._t = _t("de")
            g._batch_ueberschreiben = gemerkt
            g._batch_erzeugte_ziele = set(erzeugt)
            g._batch_zielname = lambda src, _fmt: Path(src).stem
            return g

        self.assertFalse(klasse._batch_ziel_bleibt_ohne_frage(gui(False), a, str(self.ziel), "ffpfsc"), "es liegt kein Ziel da")
        ziel.write_bytes(b"alt")
        for name, g, bleibt in (("Nein zum Ueberschreiben gilt schon", gui(False), True),
                                ("noch nicht gefragt", gui(None), False), ("Ja zum Ueberschreiben", gui(True), False),
                                ("dieser Lauf hat das Ziel geschrieben", gui(True, [os.path.normcase(os.path.abspath(ziel))]), True),
                                ("unbekanntes Zielformat", gui(False), None)):
            with self.subTest(name):
                fmt = "ffpfsc" if bleibt is not None else "unbekannt"
                self.assertIs(bool(bleibt), klasse._batch_ziel_bleibt_ohne_frage(g, a, str(self.ziel), fmt))
                if bleibt:
                    self.assertFalse(klasse._batch_ueberschreiben_klaeren(g, a, str(self.ziel), fmt))
                    self.assertEqual(b"alt", ziel.read_bytes())
        self.assertFalse(klasse._batch_ziel_bleibt_ohne_frage(gui(False), str(ziel), str(self.ziel), "ffpfsc"),
                         "Ziel und Quelle sind dieselbe Datei")

    def test_nach_nein_zum_ueberschreiben_fragt_die_schleife_nicht_nach_dem_protokoll(self) -> None:
        a, c = self._bild("A.exfat"), self._bild("C.exfat", unterbrochen=False)
        (self.ziel / "A.pkg").write_bytes(b"altes Ergebnis")
        app, _ok, _log, ereignisse, wieder = self._schleife([a, c], antwort=False, fenster=True, ueberschreiben_echt=True)
        wieder.assert_not_called()
        self.assertEqual(1, len([e for e in ereignisse if e[0] == "frage"]), "nur die Frage nach dem Ueberschreiben")
        self.assertEqual([("bericht", "C.exfat"), ("bau", "C.exfat")], [e for e in ereignisse if e[0] in ("bericht", "bau")])
        self.assertTrue(app.task_batch_results[0]["skipped_vorhanden"])
        self.assertEqual(b"altes Ergebnis", (self.ziel / "A.pkg").read_bytes())

    def test_nach_dem_wiederherstellen_in_der_schleife_gilt_ein_neuer_stempel_fuers_loeschen(self) -> None:
        """"Quelle nach Erfolg loeschen": Der Stempel vom Anfang der Datei galt dem Abbild vor dem Wiederherstellen - mit ihm bliebe die
        Quelle als "waehrend des Laufs geaendert" liegen."""
        a = self._bild("A.exfat")

        def stellt_wieder_her(_exe, abbild, **_k) -> None:
            with open(abbild, "ab") as datei:
                datei.write(b" und wieder wie vorher")
            os.remove(abbild + fc.JOURNAL_ENDUNG)

        app, ok, _log, _ereignisse, wieder = self._schleife([a], antwort=True, wieder_effekt=stellt_wieder_her, quelle_loeschen=True)
        self.assertTrue(ok)
        self.assertEqual(1, wieder.call_count)
        self.assertEqual([("A.exfat", APP.quelle_loeschen.stempel_nehmen(a))], app.test_loeschen)

    def test_abbrechen_vor_dem_lauf_beendet_ihn_ohne_weitere_frage(self) -> None:
        """ABBRECHEN waehrend der Frage vor dem Lauf: Bis zum Gegenlesen am 28.12.2026 fragte die Vorpruefung danach noch nach dem
        Ueberschreiben."""
        a, c = self._bild("A.exfat"), self._bild("C.exfat", unterbrochen=False)
        (self.ziel / "C.ffpfsc").write_bytes(b"altes Ergebnis")
        import tkinter as tk
        try:
            wurzel = tk._default_root or tk.Tk()
        except tk.TclError:
            self.skipTest("Keine Anzeige verfuegbar")
        wurzel.withdraw()
        app = APP.PS5ConverterGUI(wurzel)
        app._current_language = "de"
        app.is_running, app.root = True, mock.Mock()
        app._batch_sources = [a, c]
        fragen: list = []

        def frage(_titel, text, *_a, **_k):
            fragen.append(text)
            app.is_running = False                  # ABBRECHEN, waehrend die Frage offen ist
            return True

        with mock.patch.multiple(app, _get_runtime_temp_dir=lambda anlegen=True: str(self.ordner),
                                 _get_selected_target_type=lambda *_a: "ffpfsc", _batch_spiel_zeigen=mock.DEFAULT,
                                 _quellfakten_der_quelle=mock.DEFAULT, _ps4_haken_abschalten=lambda *_a: False,
                                 _batch_cover_vorladen=mock.DEFAULT, _append_to_log=lambda *a, **k: None,
                                 _set_status=lambda *a, **k: None, _execute_conversion_by_type=mock.DEFAULT,
                                 _forge_befehlszeile=lambda: "forge.exe", _ask_yesno_threadsafe=frage) as ersetzt, \
                mock.patch.object(fc, "wiederherstellen") as wieder:
            ok = app._run_flexible_conversion("batch_convert", a, str(self.ziel))
        self.assertFalse(ok)
        self.assertEqual(1, len(fragen), "nach ABBRECHEN kommt keine Frage mehr")
        wieder.assert_not_called()
        ersetzt["_quellfakten_der_quelle"].assert_not_called()
        ersetzt["_execute_conversion_by_type"].assert_not_called()
        self.assertEqual(b"altes Ergebnis", (self.ziel / "C.ffpfsc").read_bytes())

    def test_die_schleife_stellt_vor_dem_bericht_wieder_her(self) -> None:
        a = self._bild("A.exfat")
        _app, ok, log, ereignisse, wieder = self._schleife([a], antwort=True)
        self.assertTrue(ok)
        self.assertEqual(1, wieder.call_count)
        self.assertEqual([("frage", "A.exfat"), ("bericht", "A.exfat"), ("bau", "A.exfat")], ereignisse,
                         "der Bericht je Spiel beschreibt das wiederhergestellte Abbild")
        self.assertIn(_t()("ps5pkg.forge_wiederhergestellt_log", name="A.exfat") + "\n", log)

    def test_nur_ausgelassene_abbilder_ergeben_keinen_erfolg(self) -> None:
        a = self._bild("A.exfat")
        _app, ok, log, ereignisse, _wieder = self._schleife([a], antwort=False)
        self.assertFalse(ok)
        self.assertEqual([("frage", "A.exfat")], ereignisse)
        self.assertIn(_t()("batch.nothing_to_do_vorhanden"), log)
        self.assertNotIn(_t()("batch.nothing_to_do"), log)

    def test_was_nur_uebersprungen_wird_weil_es_schon_im_zielformat_vorliegt_loest_keine_frage_aus(self) -> None:
        """Nachtrag 28.12.2026: Bis dahin fragte der Lauf vor der gesammelten Frage auch fuer dieses Abbild - und nach "Ja" stellte
        Forge eine Datei wieder her, die danach nur uebersprungen wurde. Jetzt: keine Frage, die gesammelte Frage liest das Abbild
        nicht, und ein Hinweis beim Ueberspringen sagt, was daneben liegt."""
        a, c = self._bild("A.ffpfsc"), self._bild("C.exfat", unterbrochen=False)
        app, ok, log, ereignisse, wieder = self._schleife([a, c], antwort=True, zielformat="ffpfsc", fenster=True,
                                                          sperrgrund_echt=True)
        wieder.assert_not_called()
        self.assertTrue(ok)
        self.assertEqual([("lesen", "C.exfat"), ("bericht", "C.exfat"), ("bau", "C.exfat")], ereignisse,
                         "keine Frage, und ueber das halb geaenderte Abbild wird nichts gelesen")
        erstes, zweites = app.task_batch_results
        self.assertEqual((False, True), (erstes["ok"], erstes["skipped"]))
        self.assertFalse(erstes.get("skipped_unterbrochen"), "der Grund ist 'lag schon im Zielformat vor'")
        self.assertTrue(zweites["ok"])
        stelle = log.index(_t()("batch.skipped_same_format", name="A.ffpfsc"))
        self.assertEqual(_t()("batch.skipped_same_format_unterbrochen", name="A.ffpfsc", journal="A.ffpfsc.forge-undo"),
                         log[stelle + 1])
        self.assertTrue(os.path.exists(a + fc.JOURNAL_ENDUNG), "die Datei bleibt, wie sie ist")

    def test_ohne_protokoll_daneben_kommt_beim_ueberspringen_kein_hinweis(self) -> None:
        a, c = self._bild("A.ffpfsc", unterbrochen=False), self._bild("C.exfat", unterbrochen=False)
        _app, _ok, log, _ereignisse, _wieder = self._schleife([a, c], antwort=True, zielformat="ffpfsc", fenster=True,
                                                             sperrgrund_echt=True)
        self.assertIn(_t()("batch.skipped_same_format", name="A.ffpfsc"), log)
        self.assertEqual([], [zeile for zeile in log if "forge-undo" in zeile])

    def test_sicher_uebersprungen_wird_nur_das_gleiche_format_ohne_einbau(self) -> None:
        a = self._bild("A.ffpfsc")

        def gui(selbstziel: bool = False, erlaubt: tuple = ()):
            g = mock.Mock()
            g._detect_source_format = lambda quelle: os.path.splitext(quelle)[1].lstrip(".")
            g._SAME_FORMAT_ALLOWED = {"batch_convert": erlaubt}
            g._MODE_TARGET_OPTIONS = {"batch_convert": ("ffpfsc", "exfat")}
            g._selbstziel_erlaubt = lambda: selbstziel
            return g

        klasse = APP.PS5ConverterGUI
        self.assertIs(True, klasse._batch_bleibt_im_zielformat(gui(), a, "ffpfsc"))
        self.assertIs(False, klasse._batch_bleibt_im_zielformat(gui(), a, "exfat"), "anderes Zielformat: wird gebaut")
        self.assertIs(False, klasse._batch_bleibt_im_zielformat(gui(selbstziel=True), a, "ffpfsc"), "mit einem Einbau wird neu gepackt")
        self.assertIs(False, klasse._batch_bleibt_im_zielformat(gui(erlaubt=("ffpfsc",)), a, "ffpfsc"))
        unlesbar = gui()
        unlesbar._detect_source_format = mock.Mock(side_effect=OSError("weg"))
        self.assertIs(False, klasse._batch_bleibt_im_zielformat(unlesbar, a, "ffpfsc"), "im Zweifel wird gefragt")

    def test_die_fragen_vor_dem_lauf_lassen_den_sicheren_ueberspringer_aus(self) -> None:
        a, b = self._bild("A.ffpfsc"), self._bild("B.exfat")
        gui = self._gui([False])
        gui._batch_bleibt_im_zielformat = lambda quelle, _fmt: quelle == a
        with mock.patch.object(fc, "wiederherstellen") as wieder:
            self.assertTrue(APP.PS5ConverterGUI._batch_unterbrochene_vorab_klaeren(gui, [a, b], str(self.ziel), "ffpfsc"))
        wieder.assert_not_called()
        fragen = [k.args[1] for k in gui._ask_yesno_threadsafe.call_args_list]
        self.assertEqual(1, len(fragen))
        self.assertIn("„B.exfat“", fragen[0])
        self.assertEqual({self._schluessel(b): None}, gui._forge_unterbrochen_stand)

    def test_ohne_fenster_stellt_die_sammelkonvertierung_nur_mit_dem_schalter_wieder_her(self) -> None:
        a = self._bild("A.exfat")
        gui = self._gui([], cli=True)
        gui._cli_wiederherstellen = True
        with mock.patch.object(fc, "wiederherstellen", side_effect=self._stellt_wieder_her) as wieder:
            self.assertTrue(APP.PS5ConverterGUI._batch_unterbrochene_vorab_klaeren(gui, [a], str(self.ziel), "ffpfsc"))
        gui._ask_yesno_threadsafe.assert_not_called()
        self.assertEqual([("forge.exe", a)], [k.args for k in wieder.call_args_list])
        self.assertFalse(os.path.exists(a + fc.JOURNAL_ENDUNG), "in der Schleife ist dann nichts mehr im Weg")

    def test_ohne_dump_forge_ist_es_in_der_schleife_ein_fehlschlag_mit_grund(self) -> None:
        """Bis zum Nachtrag am 28.12.2026 gab die Klaerung ohne Befehlszeile "nichts im Weg" zurueck - Abbild -> Abbild baute dann aus
        dem halb geaenderten Abbild."""
        a = self._bild("A.exfat")
        gui = self._gui([])
        gui._forge_befehlszeile = lambda: None
        self.assertTrue(APP.PS5ConverterGUI._batch_unterbrochene_vorab_klaeren(gui, [a], str(self.ziel), "ffpfsc"))
        eintrag = APP.PS5ConverterGUI._batch_unterbrochenes_klaeren(gui, a, a)
        gui._ask_yesno_threadsafe.assert_not_called()
        grund = _t()("ps5pkg.forge_unterbrochen_ohne_forge", name="A.exfat", journal="A.exfat.forge-undo")
        self.assertEqual((False, False, False, grund),
                         (eintrag["ok"], eintrag["skipped"], eintrag["skipped_unterbrochen"], eintrag["detail"]))

    def test_ist_das_abbild_in_gebrauch_ist_es_in_der_schleife_ein_fehlschlag_mit_grund(self) -> None:
        a = self._bild("A.exfat")
        gui = self._gui([])
        satz = fc.EIGENE_SAETZE["in_gebrauch"].format(pfad=a, wer="ps5-dump-forge")
        with mock.patch.object(fc, "gebrauch_fehler", return_value=satz), mock.patch.object(fc, "wiederherstellen") as wieder:
            eintrag = APP.PS5ConverterGUI._batch_unterbrochenes_klaeren(gui, a, a)
        wieder.assert_not_called()
        gui._ask_yesno_threadsafe.assert_not_called()
        self.assertEqual((False, False, _t()("ps5pkg.forge_in_gebrauch", pfad=a, wer="ps5-dump-forge")),
                         (eintrag["ok"], eintrag["skipped"], eintrag["detail"]))
        self.assertEqual({}, gui._forge_unterbrochen_stand, "gilt nur fuer den Augenblick")

    def test_auch_ohne_dump_forge_im_weg_ueberspringt_die_schleife_nach_nein(self) -> None:
        """Abbild -> Abbild geht ueber die eigenen Wege des Programms: Bis 28.12.2026 fragte dort niemand, und das Abbild wurde gebaut."""
        a, c = self._bild("A.exfat"), self._bild("C.exfat", unterbrochen=False)
        app, ok, log, ereignisse, wieder = self._schleife([a, c], antwort=False, zielformat="ffpfsc")
        wieder.assert_not_called()
        self.assertTrue(ok)
        self.assertEqual([("frage", "A.exfat"), ("bericht", "C.exfat"), ("bau", "C.exfat")], ereignisse)
        erstes, zweites = app.task_batch_results
        self.assertEqual((False, True, True), (erstes["ok"], erstes["skipped"], erstes["skipped_unterbrochen"]))
        self.assertTrue(zweites["ok"])
        self.assertIn(_t()("batch.skipped_summary_unterbrochen", count=1), log)
        self.assertTrue(os.path.exists(a + fc.JOURNAL_ENDUNG), "nach Nein bleibt alles, wie es ist")

    def test_andere_zielformate_stellen_wieder_her_bevor_die_gesammelte_frage_liest(self) -> None:
        """Mit Fenster: erst fragen und wiederherstellen, dann liest die gesammelte Frage nach AMPR EMU, DLC EMU und PlayGo jede Quelle."""
        a, c = self._bild("A.exfat"), self._bild("C.exfat", unterbrochen=False)
        _app, ok, log, ereignisse, wieder = self._schleife([a, c], antwort=True, zielformat="ffpfsc", fenster=True)
        self.assertTrue(ok)
        self.assertEqual(1, wieder.call_count)
        self.assertEqual([("frage", "A.exfat"), ("lesen", "A.exfat"), ("lesen", "C.exfat"), ("bericht", "A.exfat"), ("bau", "A.exfat"),
                          ("bericht", "C.exfat"), ("bau", "C.exfat")], ereignisse, "nichts wird am halb geaenderten Abbild gelesen")
        self.assertIn(_t()("ps5pkg.forge_wiederhergestellt_log", name="A.exfat") + "\n", log)

    def test_ein_ausgelassenes_abbild_liest_die_gesammelte_frage_nicht(self) -> None:
        a, c = self._bild("A.exfat"), self._bild("C.exfat", unterbrochen=False)
        _app, ok, _log, ereignisse, wieder = self._schleife([a, c], antwort=False, zielformat="ffpfsc", fenster=True)
        wieder.assert_not_called()
        self.assertTrue(ok)
        self.assertEqual([("frage", "A.exfat"), ("lesen", "C.exfat"), ("bericht", "C.exfat"), ("bau", "C.exfat")], ereignisse,
                         "eine Frage, vor dem Lauf - und ueber das ausgelassene Abbild wird nichts gelesen")

    def test_andere_zielformate_fragen_fuer_jedes_abbild_auch_fuer_ein_paket(self) -> None:
        a, paket, heil = self._bild("A.exfat"), self._bild("P.pkg"), self._bild("H.ffpkg", unterbrochen=False)
        gui = self._gui([True, False])
        with mock.patch.object(fc, "wiederherstellen", side_effect=self._stellt_wieder_her) as wieder:
            self.assertTrue(APP.PS5ConverterGUI._batch_unterbrochene_vorab_klaeren(gui, [a, heil, paket], str(self.ziel), "ffpfsc"))
        fragen = [k.args[1] for k in gui._ask_yesno_threadsafe.call_args_list]
        self.assertEqual(2, len(fragen))
        self.assertIn("„A.exfat“", fragen[0])
        self.assertIn("„P.pkg“", fragen[1])       # ein Paket als Quelle wandelt Forge um - mit Protokoll daneben lehnt es ab
        self.assertEqual([("forge.exe", a)], [k.args for k in wieder.call_args_list])
        self.assertEqual({self._schluessel(paket): None}, gui._forge_unterbrochen_stand)
        # ohne Fenster fragt niemand - die Schleife sagt beim Abbild, warum es scheitert
        gui = self._gui([], cli=True)
        self.assertTrue(APP.PS5ConverterGUI._batch_unterbrochene_vorab_klaeren(gui, [paket], str(self.ziel), "ffpfsc"))
        gui._ask_yesno_threadsafe.assert_not_called()

    def test_der_einzellauf_fragt_auf_jedem_weg_der_aus_der_quelle_baut(self) -> None:
        a, heil = self._bild("A.exfat"), self._bild("H.exfat", unterbrochen=False)
        klasse = APP.PS5ConverterGUI
        for antwort in (True, False):
            for aufgabe in ("unpack_to_exfat", "pack_file", "ffpkg_to_ffpfsc", "universal_convert", "ampr_manager",
                            "unpack_to_game_folder", "exfat_to_folder"):
                with self.subTest(aufgabe=aufgabe, antwort=antwort):
                    gui = mock.Mock()
                    gui._UNTERBROCHEN_NUR_LESEND = klasse._UNTERBROCHEN_NUR_LESEND
                    gui._forge_befehlszeile = lambda: "forge.exe"
                    gui._forge_wiederherstellen_klaeren = mock.Mock(return_value=antwort)
                    self.assertIs(antwort, klasse._unterbrochenes_vor_dem_lauf_klaeren(gui, aufgabe, a))
                    gui._forge_wiederherstellen_klaeren.assert_called_once_with("forge.exe", a, protokoll=False)
        faelle = {"die Sammelkonvertierung klaert je Quelle selbst": ("batch_convert", a, "forge.exe"),
                  "nur ansehen": ("inspect", a, "forge.exe"), "nur pruefen": ("dump_validator", a, "forge.exe"),
                  "kein Protokoll daneben": ("universal_convert", heil, "forge.exe"),
                  "ein Ordner": ("pack_folder", str(self.ordner), "forge.exe")}
        for name, (aufgabe, quelle, exe) in faelle.items():
            with self.subTest(name):
                gui = mock.Mock()
                gui._UNTERBROCHEN_NUR_LESEND = klasse._UNTERBROCHEN_NUR_LESEND
                gui._forge_befehlszeile = lambda exe=exe: exe
                self.assertIs(True, klasse._unterbrochenes_vor_dem_lauf_klaeren(gui, aufgabe, quelle))
                gui._forge_wiederherstellen_klaeren.assert_not_called()
        # Ohne die Befehlszeile von Dump Forge lief der Weg bis zum Nachtrag am 28.12.2026 wie bisher - am halb geaenderten Abbild.
        # Jetzt entscheidet auch dann die Klaerung: Sie nennt den Grund, und der Lauf beginnt nicht.
        gui = mock.Mock()
        gui._UNTERBROCHEN_NUR_LESEND = klasse._UNTERBROCHEN_NUR_LESEND
        gui._forge_befehlszeile = lambda: None
        gui._forge_wiederherstellen_klaeren = mock.Mock(return_value=False)
        self.assertIs(False, klasse._unterbrochenes_vor_dem_lauf_klaeren(gui, "universal_convert", a))
        gui._forge_wiederherstellen_klaeren.assert_called_once_with("", a, protokoll=False)

    def _einzel_gui(self, antworten, cli: bool = False):
        gui = self._gui(antworten, cli)
        gui._UNTERBROCHEN_NUR_LESEND = APP.PS5ConverterGUI._UNTERBROCHEN_NUR_LESEND
        return gui

    def test_nein_im_einzellauf_ist_ein_abbruch_kein_fehlschlag(self) -> None:
        """Wie die uebrigen Rueckfragen vor der Arbeit: kein Fehlerfenster, kein gescheiterter Lauf - die Zeile sagt, warum nichts entsteht."""
        a = self._bild("A.exfat")
        gui = self._einzel_gui([False])
        self.assertIs(False, APP.PS5ConverterGUI._unterbrochenes_vor_dem_lauf_klaeren(gui, "exfat_to_folder", a))
        self.assertIs(False, gui.is_running, "der Lauf endet als Abbruch")
        self.assertEqual([_t()("ps5pkg.forge_unterbrochen_log_nein", name="A.exfat") + "\n"], gui.protokoll, "ohne [FEHLER] davor")
        self.assertTrue(os.path.exists(a + fc.JOURNAL_ENDUNG))

    def test_ein_gescheitertes_wiederherstellen_bleibt_im_einzellauf_ein_fehlschlag(self) -> None:
        a = self._bild("A.exfat")
        gui = self._einzel_gui([True])
        with mock.patch.object(fc, "wiederherstellen", side_effect=wz.Fehler(KEINS)):
            self.assertIs(False, APP.PS5ConverterGUI._unterbrochenes_vor_dem_lauf_klaeren(gui, "exfat_to_folder", a))
        self.assertIs(True, gui.is_running)
        self.assertEqual(1, len([z for z in gui.protokoll if z.startswith("[FEHLER]")]), gui.protokoll)
        # ohne Fenster aendert das Programm die Quelle nicht: ein Fehlschlag mit Grund, kein Abbruch
        gui = self._einzel_gui([], cli=True)
        self.assertIs(False, APP.PS5ConverterGUI._unterbrochenes_vor_dem_lauf_klaeren(gui, "exfat_to_folder", a))
        self.assertIs(True, gui.is_running)
        self.assertEqual(["[FEHLER] " + _t()("ps5pkg.forge_unterbrochen_cli", name="A.exfat", journal="A.exfat.forge-undo") + "\n"],
                         gui.protokoll)

    def _einzellauf(self, antwort, *, quelle_loeschen: bool = False, wieder_effekt=None, cli: bool = False):
        """Der echte Arbeitsfaden (``_run_engine_thread``), Aufgabe Abbild -> Spielordner; ersetzt sind nur Umgebung und Bau.

        Im Ziel liegt schon ein Ordner ``Spiel`` - das alte Ergebnis. Die Frage nach dem Ueberschreiben wird mit Ja beantwortet,
        die nach dem Wiederherstellen mit ``antwort``. Der Bau merkt sich, was er vorfindet (``gui.gesehen``), und scheitert.
        """
        a = self._bild("Spiel.exfat")
        alt = self.ziel / "Spiel"
        alt.mkdir()
        (alt / "alt.txt").write_bytes(b"altes Ergebnis")
        klasse = APP.PS5ConverterGUI
        gui = klasse.__new__(klasse)
        gui._current_language = "de"
        gui.is_running = True
        gui._cli_mode = cli
        gui.protokoll, gui.status, gui.fragen, gui.gesehen = [], [], [], {}
        gui._append_to_log = lambda text, *_a, **_k: gui.protokoll.append(str(text))
        gui._set_status = lambda text, *_a, **_k: gui.status.append(str(text))
        for name in ("_checkpoint_reste_raeumen", "_save_paths", "_save_runtime_checkpoint", "_reset_ui_after_task",
                     "_speicher_beobachtung_starten", "_speicher_beobachtung_beenden", "_selbstziel_reste_entfernen",
                     "_reste_nach_lauf", "_temp_reste_nach_aufgabe_abraeumen", "_hauptfaden_planen"):
            setattr(gui, name, lambda *_a, **_k: None)
        gui._snapshot_exit_cleanup_paths = lambda: set()
        gui._archiv_schatten_vorbereiten = lambda *_a, **_k: True
        gui._lauf_quelle_loeschen = quelle_loeschen
        gui._ausgabe_stamm = lambda _src, standard, _fmt: standard
        gui._abschlusspruefung = lambda *_a, **_k: {}
        gui._write_task_report = lambda **_k: ""
        gui._fehlergrund_ermitteln = lambda *_a: ""
        gui._forge_befehlszeile = lambda: "forge.exe"
        gui._werkzeug_popen_extra = lambda: {}
        titel_wieder = _t()("ps5pkg.forge_unterbrochen_titel")

        def frage(titel, _text, *_a, **_k):
            gui.fragen.append(titel)
            return antwort if titel == titel_wieder else True

        def bau(src, _dst):
            gui.gesehen.update(stempel=gui._lauf_quelle_stempel, altes_ergebnis=alt.exists(),
                               protokoll=os.path.exists(src + fc.JOURNAL_ENDUNG))
            return False                    # der Lauf endet hier als Fehlschlag - seine Erfolgspruefung gehoert nicht hierher

        gui._ask_yesno_threadsafe = frage
        gui._mode_exfat_to_folder = bau
        with mock.patch.object(fc, "wiederherstellen", side_effect=wieder_effekt or self._stellt_wieder_her) as wieder:
            gui._run_engine_thread("exfat_to_folder", a, str(self.ziel))
        return gui, a, alt, wieder

    def test_nach_nein_bleibt_im_einzellauf_das_alte_ergebnis_und_niemand_fragt_nach_dem_ueberschreiben(self) -> None:
        """Abbild -> Spielordner raeumt das alte Ergebnis gleich nach dem Ja zum Ueberschreiben weg - bis zum Gegenlesen am 28.12.2026
        noch vor der Frage nach dem Wiederherstellen: Nach "Nein" dort war es geloescht, und nichts Neues entstand."""
        gui, a, alt, wieder = self._einzellauf(False)
        wieder.assert_not_called()
        self.assertTrue((alt / "alt.txt").exists(), "das alte Ergebnis ist geloescht, obwohl nichts Neues entsteht")
        self.assertEqual([_t()("ps5pkg.forge_unterbrochen_titel")], gui.fragen, "eine Frage - die nach dem Wiederherstellen")
        self.assertEqual({}, gui.gesehen, "gebaut wird nicht")
        self.assertTrue(os.path.exists(a + fc.JOURNAL_ENDUNG))
        self.assertIn(_t()("status.cancelled"), gui.status, "der Lauf endet als Abbruch")
        self.assertEqual([_t()("ps5pkg.forge_unterbrochen_log_nein", name="Spiel.exfat") + "\n"],
                         [z for z in gui.protokoll if "Spiel.exfat" in z])
        self.assertFalse([z for z in gui.protokoll if z.startswith("[FEHLER]")], gui.protokoll)

    def test_nach_ja_gilt_im_einzellauf_die_wiederhergestellte_quelle(self) -> None:
        """Erst wiederherstellen, dann die Frage nach dem Ueberschreiben, dann der Stempel fuer "Quelle nach Erfolg loeschen": Mit dem
        Stempel des halb geaenderten Abbilds galt die Quelle als waehrend des Laufs geaendert und blieb liegen."""
        def stellt_wieder_her(_exe, abbild, **_k) -> None:
            with open(abbild, "ab") as datei:
                datei.write(b" und wieder wie vorher")
            os.remove(abbild + fc.JOURNAL_ENDUNG)

        gui, a, _alt, wieder = self._einzellauf(True, quelle_loeschen=True, wieder_effekt=stellt_wieder_her)
        self.assertEqual(1, wieder.call_count)
        self.assertEqual([_t()("ps5pkg.forge_unterbrochen_titel"), _t()("dialog.title.file_already_exists")], gui.fragen)
        self.assertEqual({"stempel": APP.quelle_loeschen.stempel_nehmen(a), "altes_ergebnis": False, "protokoll": False}, gui.gesehen)
        self.assertNotIn(_t()("status.cancelled"), gui.status)

    def test_scheitert_das_wiederherstellen_bleibt_im_einzellauf_das_alte_ergebnis(self) -> None:
        gui, a, alt, wieder = self._einzellauf(True, wieder_effekt=wz.Fehler(KEINS))
        self.assertEqual(1, wieder.call_count)
        self.assertEqual([_t()("ps5pkg.forge_unterbrochen_titel")], gui.fragen, "nach dem Ueberschreiben fragt dann niemand")
        self.assertEqual(b"altes Ergebnis", (alt / "alt.txt").read_bytes())
        self.assertEqual({}, gui.gesehen, "gebaut wird nicht")
        self.assertNotIn(_t()("status.cancelled"), gui.status, "ein Fehlschlag, kein Abbruch")
        self.assertEqual(1, len([z for z in gui.protokoll if z.startswith("[FEHLER]") and "Dump Forge" in z]), gui.protokoll)

    def test_ohne_fenster_bleibt_im_einzellauf_das_alte_ergebnis(self) -> None:
        """Kommandozeile: Das Programm aendert die Quelle nicht ungefragt - und loescht dann auch kein altes Ergebnis (``--yes``)."""
        gui, a, alt, wieder = self._einzellauf(True, cli=True)
        wieder.assert_not_called()
        self.assertEqual([], gui.fragen)
        self.assertEqual(b"altes Ergebnis", (alt / "alt.txt").read_bytes())
        self.assertEqual({}, gui.gesehen, "gebaut wird nicht")
        self.assertNotIn(_t()("status.cancelled"), gui.status, "ein Fehlschlag, kein Abbruch")
        self.assertIn("[FEHLER] " + _t()("ps5pkg.forge_unterbrochen_cli", name="Spiel.exfat", journal="Spiel.exfat.forge-undo") + "\n",
                      gui.protokoll)

    def test_der_einzellauf_klaert_vor_allen_rueckfragen_und_vor_jeder_aufgabe(self) -> None:
        """Quelltextpruefung der Reihenfolge im Arbeitsfaden - sein Verhalten messen die Tests mit ``_einzellauf`` und das echte Fenster."""
        import inspect
        text = inspect.getsource(APP.PS5ConverterGUI._run_engine_thread).replace("\r\n", "\n")
        self.assertEqual(1, text.count("_unterbrochenes_vor_dem_lauf_klaeren("))
        klaeren = text.index("unterbrochen_geklaert = self._unterbrochenes_vor_dem_lauf_klaeren(mode, src)")
        for danach in ("self._lauf_quelle_stempel = (", "self._get_expected_output_path(mode, src, dst)",
                       "dialog.title.file_already_exists", "self._altes_ergebnis_entfernen(output_exists_path)",
                       "self._einbau_wirkungslos(mode, src)", "self._ampr_vor_dem_lauf_klaeren(mode, src)",
                       "self._backport_vor_dem_lauf_klaeren(mode, src)", "self._playgo_vor_dem_lauf_klaeren(mode, src)",
                       "self._quellbericht_ins_protokoll(mode, src)", "self._run_flexible_conversion(mode, src, dst)",
                       "self._mode_ampr_manager(src, dst)", "self._mode_unpack_to_game_folder(src, dst)",
                       "self._mode_exfat_to_folder(src, dst)"):
            with self.subTest(danach):
                self.assertLess(klaeren, text.index(danach))
        # Die Aufgaben haengen an der Antwort: Nach "Nein" beginnt keine - und niemand fragt nach dem Ueberschreiben.
        self.assertIn("self._get_expected_output_path(mode, src, dst) if unterbrochen_geklaert else None", text)
        self.assertIn("            if not unterbrochen_geklaert:\n                success = False\n            elif mode in (", text)

    def test_der_text_der_schlusszeile_steht_in_allen_sprachen(self) -> None:
        for sprache in SPRACHEN:
            with self.subTest(sprache=sprache):
                text = STRINGS["batch.skipped_summary_unterbrochen"][sprache]
                self.assertTrue(text.startswith("[INFO] {count} ") and text.endswith(").\n"), text)
                self.assertIn("Dump Forge", text)


_EXE = fc.werkzeug_suchen([str(PROJEKT)])
_PARAM = {"contentId": "EP9999-PPSA99999_00-TESTSPIEL0000001", "titleId": "PPSA99999", "contentVersion": "01.000.000",
          "masterVersion": "01.00", "applicationCategoryType": 0, "applicationDrmType": "standard",
          "conceptId": "100000", "requiredSystemSoftwareVersion": "0x0200000000000000",
          "sdkVersion": "0x0200000000000000",
          "localizedParameters": {"defaultLanguage": "en-US", "en-US": {"titleName": "Testspiel"}}}
_OHNE_FENSTER = {"creationflags": getattr(subprocess, "CREATE_NO_WINDOW", 0)}


def _feste_bytes(anzahl: int, saat: str) -> bytes:
    return hashlib.shake_256(saat.encode("ascii")).digest(anzahl)


def _summe(pfad: str) -> str:
    h = hashlib.sha256()
    with open(pfad, "rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


@unittest.skipUnless(_EXE, "fuer diese Plattform liegt keine Dump-Forge-Befehlszeile bei")
class EchteBefehlszeileTests(unittest.TestCase):
    """Das mitgelieferte ``ps5-dump-forge`` selbst: ein hart beendetes Aendern, die Absage, das Wiederherstellen."""

    @classmethod
    def setUpClass(cls) -> None:
        cls._temp = tempfile.TemporaryDirectory()
        cls.addClassCleanup(cls._temp.cleanup)
        cls.ordner = Path(cls._temp.name)
        spiel = cls.ordner / "Spiel"
        (spiel / "sce_sys").mkdir(parents=True)
        (spiel / "sce_sys" / "param.json").write_text(json.dumps(_PARAM), encoding="utf-8")
        (spiel / "eboot.bin").write_bytes(_feste_bytes(4096, "eboot"))
        (spiel / "daten.bin").write_bytes(_feste_bytes(12_000_000, "daten"))
        cls.spiel = str(spiel)
        cls.gross = str(cls.ordner / "gross.bin")
        Path(cls.gross).write_bytes(_feste_bytes(48_000_000, "gross"))
        cls.basis = str(cls.ordner / "basis.exfat")
        lauf = subprocess.run([_EXE, "convert", cls.spiel, "--to", "exfat", "-o", cls.basis], capture_output=True,
                              stdin=subprocess.DEVNULL, **_OHNE_FENSTER)
        if lauf.returncode != 0:
            raise unittest.SkipTest("Forge baut hier kein .exfat: %s" % lauf.stderr.decode("utf-8", "replace")[-200:])

    def _kopie(self, name: str) -> str:
        ordner = self.ordner / name
        ordner.mkdir()
        ziel = str(ordner / "Spiel.exfat")
        with open(self.basis, "rb") as quelle, open(ziel, "wb") as aus:
            for block in iter(lambda: quelle.read(1 << 20), b""):
                aus.write(block)
        return ziel

    def test_ein_hart_beendetes_aendern_sperrt_das_abbild_und_forge_stellt_es_wieder_her(self) -> None:
        bild = self._kopie("unterbrochen")
        journal = bild + fc.JOURNAL_ENDUNG
        lauf = subprocess.Popen([_EXE, *fc.edit_argumente(bild, [(self.gross, "neu/gross.bin")])], stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL, stdin=subprocess.DEVNULL, **_OHNE_FENSTER)
        frist = time.monotonic() + 60
        while lauf.poll() is None and not os.path.lexists(journal) and time.monotonic() < frist:
            pass
        lauf.kill()
        lauf.wait()
        if not os.path.lexists(journal):
            self.skipTest("Forge war fertig, bevor es sich beenden liess - kein Protokoll zum Pruefen")
        self.assertTrue(fc.aendern_unterbrochen(bild))
        with self.assertRaises(wz.Fehler) as ctx:
            fc.bauen(_EXE, bild, str(self.ordner / "unterbrochen" / "vorher.pkg"))
        self.assertIn("an earlier edit of this image was interrupted", str(ctx.exception))
        self.assertIn("als Quelle wählen und starten", fc.fehler_verstaendlich(str(ctx.exception), _t("de")))

        fc.wiederherstellen(_EXE, bild)
        self.assertFalse(os.path.lexists(journal), "Forge hat sein Protokoll abgeschlossen")
        self.assertFalse(fc.aendern_unterbrochen(bild))
        self.assertEqual(["Spiel.exfat"], sorted(n for n in os.listdir(os.path.dirname(bild)) if not n.endswith(".pkg")),
                         "--check legt nichts an")
        erg = fc.bauen(_EXE, bild, str(self.ordner / "unterbrochen" / "nachher.pkg"))
        self.assertEqual(4, erg.dateien, "param.json, eboot.bin, Daten und die erzeugten Metadaten - die halbe Aenderung ist weg")

    def test_ein_abbild_ohne_protokoll_bleibt_byte_fuer_byte_gleich(self) -> None:
        bild = self._kopie("sauber")
        vorher = _summe(bild)
        fc.wiederherstellen(_EXE, bild)
        self.assertEqual(vorher, _summe(bild))
        self.assertEqual(["Spiel.exfat"], os.listdir(os.path.dirname(bild)))

    def test_eine_fremde_datei_dieses_namens_bleibt_liegen_und_forge_sagt_warum(self) -> None:
        bild = self._kopie("fremd")
        journal = bild + fc.JOURNAL_ENDUNG
        Path(journal).write_bytes(_feste_bytes(5000, "fremd"))
        vorher = _summe(bild)
        with self.assertRaises(wz.Fehler) as ctx:
            fc.wiederherstellen(_EXE, bild)
        self.assertIn("not an undo journal; it is kept", str(ctx.exception))
        self.assertEqual(1, len(str(ctx.exception).splitlines()), "nur Forges Meldung, nicht der Bericht von --check")
        self.assertTrue(os.path.exists(journal))
        self.assertEqual(vorher, _summe(bild), "das Abbild bleibt unberuehrt")
        deutsch = fc.fehler_verstaendlich(str(ctx.exception), _t("de"))
        self.assertIn("ist kein Protokoll zum Rückgängigmachen; die Datei bleibt liegen", deutsch)
        self.assertNotIn("could not be settled", deutsch)

    def test_beim_lesen_eines_ordners_mit_junction_nennt_der_fehler_den_eintrag(self) -> None:
        if sys.platform != "win32":
            self.skipTest("NTFS-Verbindungen gibt es nur unter Windows")
        import _winapi
        import shutil
        spiel = self.ordner / "SpielMitVerbindung"
        shutil.copytree(self.spiel, spiel)
        ziel = self.ordner / "verbindungsziel"
        ziel.mkdir()
        _winapi.CreateJunction(str(ziel), str(spiel / "Verbindung"))
        self.addCleanup(os.rmdir, str(spiel / "Verbindung"))                    # die Verbindung zuerst loesen
        with self.assertRaises(wz.Fehler) as ctx:
            fc.inspect_daten(_EXE, str(spiel))
        self.assertIn("symlink (not followed): Verbindung", str(ctx.exception))
        self.assertIn("(wird nicht verfolgt): Verbindung", fc.fehler_verstaendlich(str(ctx.exception), _t("de")))


if __name__ == "__main__":
    unittest.main()
