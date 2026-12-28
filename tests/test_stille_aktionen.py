# -*- coding: utf-8 -*-
"""Kein langer Vorgang ohne Anzeige.

Auftrag des Nutzers (20.09.2026): *"es sollten überhaupt keine stille
aktionen durchgeführt werden die nicht angezeigt werden."*

Anlass waren zwei Stellen am selben Tag, beide beim Abliefern eines
Dump-Ordners:

* Das Vermessen der Quelle schrieb seinen Text einmal je Sekunde, und der
  Anzeige-Takt löschte ihn 100 ms später wieder – am Widget gemessen war er
  **5 % der Zeit** zu sehen.
* Das Verschieben ins Ziel war über Laufwerksgrenzen eine echte Kopie über
  zig Gigabyte – mit **null** Meldungen.

Diese Datei hält die Klasse fest, statt nur die zwei Fälle. Gesucht wird im
Syntaxbaum nach Aufrufen, die über einen ganzen Ordnerbaum laufen können;
für jeden wird geprüft, ob seine Funktion überhaupt irgendetwas meldet.

**Was der Test NICHT behauptet:** dass jeder Treffer ein Fehler ist. Ein
Durchlauf über ``sce_sys`` dauert Millisekunden und darf stumm bleiben.
Gemessen am größten echten Dump (Ghost of Yotei, 84.218 Dateien, 96,7 GB):
ein blanker ``os.walk`` 19,8 s kalt, die drei Durchläufe im Packweg
zusammen 2,0 s warm. Deshalb ist die Liste unten eine **Bestandsaufnahme**:
Was darin steht, ist bekannt und beurteilt. Kommt etwas Neues dazu, fällt
dieser Test – dann ist zu entscheiden, ob es melden muss oder in die Liste
gehört.
"""
from __future__ import annotations

import ast
import os
import sys
import unittest
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

PROJEKT = Path(__file__).resolve().parent.parent
HAUPTDATEI = PROJEKT / "PS5ImageConverter_Pro_FINAL_revised.py"
UTILS = PROJEKT / "ps5_validator" / "utils"

#: Aufrufe, die über beliebig viele Dateien laufen können.
LANGE_VORGAENGE = {
    "copytree": "shutil.copytree",
    "rmtree": "shutil.rmtree",
    "move": "shutil.move",
    "unpack_archive": "shutil.unpack_archive",
    "make_archive": "shutil.make_archive",
    "walk": "os.walk",
    "extractall": "ZipFile.extractall",
    "_get_path_size": "_get_path_size",
    "_move_tree_into": "_move_tree_into",
}

#: Woran erkennbar ist, dass eine Funktion sich meldet. Bewusst breit: Der
#: Test soll neue stumme Stellen finden, nicht über die Form streiten.
#: "melde(" mit Klammer (nicht bloß "melde"): der bloße Parametername des
#: Mitschnitt-Assistenten (29.09.2026, Vorbild _ampr_gen_automatik) wäre
#: sonst zu unspezifisch - viele deutsche Bezeichner enthalten "meld"
#: (angemeldet, abgemeldet); der Aufruf selbst hat immer die Klammer.
MELDER = (
    "_set_status", "_set_progress", "_append_to_log", "_teilschritt_melden",
    "progress_cb", "melden", "melde(", "_melde", "fortschritt", "copy_function",
    "_copy_done_bytes", "_copy_total_bytes", "progress_callback",
    "_mess_infotext", "_pack_infotext", "status_label",
    "_update_info_box", "_groessenfeld_setzen_wenn_aktuell",
)

#: Funktionen, die nicht über Nutzdaten laufen oder selbst der Melder sind.
AUSGENOMMEN = {
    "_baumgroesse_still",
    "_sweep_stale_temp_dirs",
    "_snapshot_exit_cleanup_paths",
    "_temp_reste_nach_aufgabe_abraeumen",
    "_cleanup_stale_osfmounts",
    "_run_startup_temp_cleanup_scan",
    # Seit v1.9.71: Faden fuer das Loeschen eines Arbeitsordners nach einem Abbruch. Der Aufrufer meldet es im
    # Protokoll ("wird im Hintergrund entfernt"), bevor der Faden startet; Reste raeumt der naechste Lauf weg.
    "_loesch_arbeit",
}

#: Bestandsaufnahme vom 20.09.2026 (v1.9.33). Jeder Eintrag ist angesehen:
#: Er läuft über kleine, feste Ordner (Werkzeuge, sce_sys, Vorschaubilder)
#: oder räumt auf. Wer einen davon erledigt, nimmt ihn hier heraus.
BEKANNT_STUMM: set[tuple[str, str, str]] = {
    # Gemessen am 22.09.2026: Der Werkzeugordner ProsperoPkg-2.5/win-x64 hat
    # 7 Dateien und 1,4 MB; copytree braucht dafuer 13-17 ms (drei Laeufe).
    # Dazu geschieht es nur, wenn sich die eigene Bibliothek in libs geaendert
    # hat - danach folgt ein Bau von Minuten bis Stunden. Eine Meldung waere
    # hier Laerm, keine Auskunft. Welche Bibliothek gilt, sagt stattdessen der
    # Diagnosebericht (_diagnose_eigene_bibliotheken).
    ("eigene_bibliotheken.py", "einsatzordner", "shutil.copytree"),
    ("eigene_bibliotheken.py", "einsatzordner", "shutil.rmtree"),
    # Die Betriebspruefung der Diagnose (03.11.2026) vermisst liegen gebliebene Arbeitsordner. Der Lauf ist durch
    # RESTE_ZEITBUDGET_S hart auf 3 s begrenzt (danach "mind. X" im Bericht), geschieht nur, wenn der Anwender den
    # Bericht erzeugt, und das Ergebnis ist der Bericht selbst - eine eigene Meldung waere Laerm.
    ("betriebsdiagnose.py", "_groesse", "os.walk"),
    # "Verschieben" der Bibliothek (25.12.2026): Die Anzeige macht der Aufrufer, nicht diese Hilfsfunktion - ``durch_kopie``
    # meldet den Abschnitt LOESCHEN, bevor das Original geht (Lauffenster: "Original wird geloescht"), und nach "Abbrechen"
    # steht dort "wird abgebrochen", solange die halbe Kopie weggeraeumt wird.
    ("bibliothek_verschieben.py", "_ordner", "shutil.rmtree"),
    # zstd-Packweg (06.11.2026): ``lose_bytes`` zaehlt die Groesse der loesen Dateien fuer den Platzbedarf und laeuft
    # einmal, unmittelbar nach ``dateien_auswaehlen`` - das den Durchgang meldet ("Spielordner wird durchgesehen").
    # Gemessen am Spiel Teardown (5.103 Dateien): 0,65 s warm, 7 s kalt; ein zweiter Durchgang laeuft dann aus dem Cache.
    ("ampr_zstdpack.py", "lose_bytes", "os.walk"),
    # Gesamtpruefung 03.12.2026: beide sind der zweite Durchgang ueber einen Ordner, den der Aufrufer eben schon durchlaufen hat
    # (``exfat_aufbauen``: ``baum_befunde``/``vorabpruefung.scan`` davor; ``ordner_senden``: der Aufrufer ``_senden`` zaehlt die Dateien
    # fuer die Rueckfrage mit Menge und Dauer) und laeuft damit aus dem Zwischenspeicher. Warm gemessen (je drei Laeufe): 6.853 Dateien
    # 0,07-0,13 s, 216.014 Dateien (PS5 SDK) 2,7-4,7 s. ``_ordner_groesse`` bemisst nur die Zeitgrenze des MkPFS-Laufs, der danach
    # Minuten bis Stunden meldet; ``_lokale_dateien`` ersetzt das fruehere ``rglob`` in ``ordner_senden`` (auch das ohne eigene Anzeige).
    ("exfat_werkzeuge.py", "_ordner_groesse", "os.walk"),
    ("konsole_ftp.py", "_lokale_dateien", "os.walk"),
    ("PS5ImageConverter_Pro_FINAL_revised.py", "_art_wechseln", "shutil.move"),
    ("PS5ImageConverter_Pro_FINAL_revised.py", "_do_build", "os.walk"),
    ("PS5ImageConverter_Pro_FINAL_revised.py", "_doktor_werkzeuge_starten", "os.walk"),
    ("PS5ImageConverter_Pro_FINAL_revised.py", "_estimate_compression_ratio", "os.walk"),
    ("PS5ImageConverter_Pro_FINAL_revised.py", "_exfat_erwartete_dateizahl", "os.walk"),
    ("PS5ImageConverter_Pro_FINAL_revised.py", "_rmtree_force", "shutil.rmtree"),
    ("abbild_metadaten.py", "_load_cover_image", "os.walk"),
    ("abbild_metadaten.py", "_load_fallback_art_image", "os.walk"),
    # Der Teil mit dem Laufwerk heisst seit 04.11.2026 "..._eingehaengt" (die aeussere Methode haelt nur die Sperre).
    ("abbild_pruefen.py", "_verify_ffpkg_file_count_eingehaengt", "os.walk"),
    # Gemessen am 06.10.2026 an Dirt 5 (67 226 Dateien, HDD, warmer Zwischenspeicher):
    # 0,32-0,34 s je Durchlauf (drei Laeufe). _dateien_zaehlen laeuft nur, wenn die
    # Dateizahl-Pruefung eines .ffpkg schon durchgefallen ist; der Aufrufer meldet den
    # Teilschritt vorher.
    ("PS5ImageConverter_Pro_FINAL_revised.py", "_dateien_zaehlen", "os.walk"),
    # Gemessen am 08.10.2026: spielwurzel sucht den Spielordner im entpackten Archiv, hoechstens drei
    # Ebenen tief und erst, nachdem das Entpacken (mit Fortschritt) fertig ist; an 6690 Dateien
    # 0,15-0,18 s (drei Laeufe), auch wenn sich nichts findet.
    ("archiv_quelle.py", "spielwurzel", "os.walk"),
    # Gemessen am 14.10.2026: _ziel_leeren raeumt nach einem falschen Archiv-Passwort weg, was 7-Zip bis dahin
    # entpackt hat - das sind nur die unverschluesselten Dateien. Am echten 10,9-GB-RAR (alle Dateien verschluesselt)
    # dauerte der ganze Fehlversuch 2-4 s und hinterliess 0 MB (drei Laeufe). Danach fragt das Programm sichtbar nach
    # dem Passwort und schreibt es ins Protokoll.
    ("archiv_quelle.py", "_ziel_leeren", "shutil.rmtree"),
    ("ampr_assetpakete.py", "bestand_aufraeumen", "shutil.rmtree"),
    ("ampr_assetpakete.py", "direktleser_merkmale", "os.walk"),
    ("ampr_assetpakete.py", "filmordner_muster", "os.walk"),
    ("ampr_assetpakete.py", "systemdateien_muster", "os.walk"),
    ("diagnose_befund.py", "_ordnergroesse", "os.walk"),
    ("ffpkg_support.py", "validate_source_folder", "os.walk"),
    ("file_io.py", "get_all_files", "os.walk"),
    ("ps5_backport.py", "kandidaten", "os.walk"),
    ("wee_tools.py", "kopie_anlegen", "shutil.copytree"),
    ("werkzeuge_bereitstellen.py", "_entpacken", "ZipFile.extractall"),
    ("werkzeuge_bereitstellen.py", "_mkpfs_eltern_finden", "os.walk"),
    # Gemessen am 13.11.2026: Auflisten mit einem stat je Datei, an 6850 Dateien 0,08-0,09 s (drei Laeufe, warm, SSD).
    # reste_karte._groesse laeuft nur nach einem gescheiterten Lauf und hat ein Zeitbudget (5 s, danach "mindestens").
    ("reste_karte.py", "_groesse", "os.walk"),
    # exfat_ruecklesen listet die Quelle einmal, ehe die Rueckleseprobe laeuft - im Abschnitt "Pruefen" der Stufenzeile.
    ("abbild_pruefen.py", "exfat_ruecklesen", "os.walk"),
    # spielbaum.OrdnerBaum.dateien ist die Dateiliste des Lesebaums (Stufe 3); der Aufrufer meldet seine Abschnitte.
    ("spielbaum.py", "dateien", "os.walk"),
    # profil_schreiben.dateien (14.11.2026) listet den Spielordner fuer die Schreibweisen des Blocks "immer lose" - derselbe Durchgang
    # wie filmordner_muster/systemdateien_muster oben, einmal beim Ablegen des Profils; der Aufrufer (_ampr_assetpakete_bauen) hat
    # davor "ampr_pack.start" ins Protokoll und die Statuszeile geschrieben.
    ("ampr_assetpakete.py", "dateien", "os.walk"),
    # quelle_loeschen.loeschen: shutil.rmtree ist nur der Rueckfall ohne Rueckruf - das Programm reicht immer _rmtree_force herein
    # und schreibt vorher "Quelle wird geloescht" ins Protokoll und die Statuszeile (_quelle_nach_erfolg_loeschen).
    ("quelle_loeschen.py", "loeschen", "shutil.rmtree"),
    # Gemessen am 13.12.2026 an Orbit Play 0.8.1 (2.210 Dateien, 626 MB, warm): 0,05-0,07 s (drei Laeufe). orbit_play._exe_suchen
    # laeuft nur nach dem Entpacken, das seinen Fortschritt meldet (zip_entpacken, "Geprueft - richte Orbit Play ein ... %").
    ("orbit_play.py", "_exe_suchen", "os.walk"),
    # Vor-Release-Pruefung 14.12.2026, gemessen je drei Laeufe (orbit_play.tauschen, 0,7-5,5 s fuer die alte Kopie, meldet sich
    # seit der Gesamtpruefung 15.12.2026 selbst ueber ``melde`` - "Entferne die bisherige Kopie ..."):
    # - ps5_pkg_werkzeug.lesen raeumt nur bei einer Ausnahme den eigenen, eben angelegten Cover-Ordner (teile.txt, hoechstens
    #   param.json und icon0.png) weg: 1,5-1,6 ms. Das Fenster meldet den Lesefehler selbst ("ps5pkg.log_read_failed").
    # - _ampr_mitschnitt_ohne_ampr_import liest Spielordner und Module: kalt bis 5,8 s (Forza Horizon 5, 15 Module), warm
    #   0,05-0,64 s (5 Dumps bis 84.218 Dateien). Der Aufrufer meldet davor "amprmitschnitt.vorabpruefung" im Assistenten.
    ("ps5_pkg_werkzeug.py", "lesen", "shutil.rmtree"),
    ("PS5ImageConverter_Pro_FINAL_revised.py", "_ampr_mitschnitt_ohne_ampr_import", "os.walk"),
    # Gemessen am 28.12.2026, je drei Laeufe (warm, SSD): 6.933 Dateien 0,06-0,13 s, 44.686 Dateien 2,4-2,7 s. Alle drei laufen
    # unmittelbar nach einem Durchgang, der sich meldet: _namen_ausserhalb_ascii nach dem Zaehlen und Bemessen der .ffpkg,
    # namen_richtigstellen nach dem Entpacken des Pakets (und nur, wenn das Werkzeug keine Dateiliste lieferte), neben_dem_spiel
    # nach dem Entpacken des Archivs - ohne den Ordner des Spiels, also meist nur eine Handvoll Dateien.
    ("PS5ImageConverter_Pro_FINAL_revised.py", "_namen_ausserhalb_ascii", "os.walk"),
    ("ps5_pkg_werkzeug.py", "namen_richtigstellen", "os.walk"),
    ("archiv_quelle.py", "neben_dem_spiel", "os.walk"),
    # Die beiden shutil.rmtree-Stellen des WebKit-Hosts (_fertig, _webkit_host_geschuetzt_bereitstellen) sind seit dem
    # 01.12.2026 weg: Sie loeschen ohne Rekursion ueber _webkit_kopie_entfernen (Gesamtpruefung 01.12.2026, R2).
}


def _name_von(knoten: ast.AST) -> str:
    if isinstance(knoten, ast.Attribute):
        return knoten.attr
    if isinstance(knoten, ast.Name):
        return knoten.id
    return ""


def _stumme_stellen(pfad: Path) -> set[tuple[str, str, str]]:
    """(Datei, Funktion, Vorgang) für jede Stelle ohne jede Meldung."""
    baum = ast.parse(pfad.read_text(encoding="utf-8"))
    eltern: dict[ast.AST, ast.AST] = {}
    for knoten in ast.walk(baum):
        for kind in ast.iter_child_nodes(knoten):
            eltern[kind] = knoten

    def funktion_um(knoten: ast.AST):
        k = knoten
        while k in eltern:
            k = eltern[k]
            if isinstance(k, (ast.FunctionDef, ast.AsyncFunctionDef)):
                return k
        return None

    gefunden: set[tuple[str, str, str]] = set()
    for knoten in ast.walk(baum):
        if not isinstance(knoten, ast.Call):
            continue
        name = _name_von(knoten.func)
        if name not in LANGE_VORGAENGE:
            continue
        funktion = funktion_um(knoten)
        if funktion is None or funktion.name in AUSGENOMMEN:
            continue
        if any(m in ast.unparse(funktion) for m in MELDER):
            continue
        gefunden.add((pfad.name, funktion.name, LANGE_VORGAENGE[name]))
    return gefunden


def _alle_stummen() -> set[tuple[str, str, str]]:
    gefunden: set[tuple[str, str, str]] = set()
    for pfad in [HAUPTDATEI, *sorted(UTILS.glob("*.py"))]:
        gefunden |= _stumme_stellen(pfad)
    return gefunden


class StilleAktionenTests(unittest.TestCase):
    """Die Klasse darf nicht wachsen."""

    def test_keine_neue_stumme_stelle(self):
        neu = _alle_stummen() - BEKANNT_STUMM
        self.assertFalse(
            neu,
            "Neue lange Vorgaenge ohne jede Anzeige:\n" + "\n".join(
                "  %s / %s / %s" % eintrag for eintrag in sorted(neu))
            + "\n\nEntweder melden lassen (Statuszeile, Balken oder Protokoll) "
              "oder - wenn der Vorgang wirklich Millisekunden dauert - in "
              "BEKANNT_STUMM aufnehmen, mit gemessener Begruendung.")

    def test_die_liste_enthaelt_nichts_erledigtes(self):
        """Wer eine Stelle repariert, nimmt sie hier heraus.

        Sonst wüchse die Liste zu einer Sammlung von Behauptungen über
        Code, den es so nicht mehr gibt.
        """
        veraltet = BEKANNT_STUMM - _alle_stummen()
        self.assertFalse(
            veraltet,
            "Diese Stellen melden sich inzwischen - Eintrag entfernen:\n"
            + "\n".join("  %s / %s / %s" % e for e in sorted(veraltet)))

    def test_das_vermessen_meldet_sich(self):
        """Der erste der beiden Fälle vom 20.09.2026."""
        quelle = HAUPTDATEI.read_text(encoding="utf-8")
        anfang = quelle.index("def _quellgroesse_mit_meldung")
        ende = quelle.index("def _get_path_size", anfang)
        self.assertIn("_mess_infotext", quelle[anfang:ende])

    def test_das_verschieben_meldet_sich(self):
        """Der zweite: über Laufwerksgrenzen ist es eine echte Kopie."""
        baum = ast.parse(HAUPTDATEI.read_text(encoding="utf-8"))
        rufe = [k for k in ast.walk(baum)
                if isinstance(k, ast.Call)
                and isinstance(k.func, ast.Attribute)
                and k.func.attr == "_move_tree_into"
                and any(s.arg == "melden" for s in k.keywords)]
        self.assertTrue(rufe, "Keine Aufrufstelle reicht einen Melder durch.")


if __name__ == "__main__":
    unittest.main(verbosity=2)
