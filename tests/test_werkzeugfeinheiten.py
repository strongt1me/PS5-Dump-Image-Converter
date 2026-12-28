# -*- coding: utf-8 -*-
"""Sechs Befunde aus der Werkzeugpruefung, die sich am Aufbau festmachen lassen.

Alle vom 04.09.2026, alle am Quelltext nachgewiesen:

* Der Autoloader-Schnappschuss legte jede Zieldatei mit ``open(..., "wb")``
  an, **bevor** das ``RETR`` lief - dieselbe Klasse wie beim ``debug.log``.
  Brach die Uebertragung ab, blieb eine 0-Byte- oder halbe Datei im
  Schnappschussordner liegen; gezaehlt wurde sie nicht, zu sehen war sie
  trotzdem, und beim Zurueckspielen ginge sie mit auf die Konsole.
* Fehler einzelner Dateien vermerkte er nur mit ``logger.debug``. Der Logger
  schreibt im Auslieferungsstand nichts - der Anwender erfuhr also nie, dass
  etwas fehlt.
* Bei FileZilla stand der ganze Auswahlblock eine Ebene zu weit links und lief
  auch dann, wenn die automatische Installation geglueckt war.
* Schlug sie fehl, blieb "FileZilla wird installiert..." dauerhaft in der
  Statuszeile stehen.
* Der JS Loader trug einen deutschen Knopftext fest im Quelltext, obwohl er
  seit jeher zweisprachig in ``i18n.py`` liegt.
* Sein Sendefaden meldete ueber ``win.after`` statt ueber
  ``_spaeter_im_fenster`` - schliesst der Anwender das Fenster waehrend des
  Sendens, wirft Tk im Faden.

Dazu die Credits-Bildlaufleiste: Sie wurde nach der Flaeche gepackt und war
deshalb ein Stummel in der Ecke.
"""
from __future__ import annotations

import ast
import os
import sys
import unittest

PROJEKT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJEKT not in sys.path:
    sys.path.insert(0, PROJEKT)

import pruefumgebung

pruefumgebung.umlenken("werkzeugfeinheiten")

from ps5_validator.utils.i18n import STRINGS

import PS5ImageConverter_Pro_FINAL_revised as hauptprogramm

HAUPTDATEI = os.path.join(PROJEKT, "PS5ImageConverter_Pro_FINAL_revised.py")


class _Quelltext(unittest.TestCase):
    """Gemeinsamer Zugriff auf den Syntaxbaum des Hauptmoduls."""

    @classmethod
    def setUpClass(cls) -> None:
        with open(HAUPTDATEI, encoding="utf-8", errors="replace") as datei:
            cls.quelle = datei.read()
        cls.baum = ast.parse(cls.quelle)

    def _methode(self, name: str):
        klasse = next(k for k in self.baum.body
                      if isinstance(k, ast.ClassDef) and k.name == "PS5ConverterGUI")
        for k in klasse.body:
            if isinstance(k, ast.FunctionDef) and k.name == name:
                return k
        self.fail("Methode %s nicht gefunden" % name)


class AutoloaderSchnappschussTests(_Quelltext):
    """Kein RETR darf direkt in die Zieldatei gehen."""

    def test_es_wird_daneben_geschrieben(self) -> None:
        # Seit 28.11.2026 steht der Schnappschuss in einer eigenen Methode (testbar, Pfadpruefung der Namen)
        # und seit 28.12.2026 holt er ueber konsole_ftp.datei_holen: daneben schreiben, Groesse vergleichen, umbenennen.
        fenster = self._methode("_autoloader_schnappschuss")
        aufrufe = [k for k in ast.walk(fenster) if isinstance(k, ast.Call)]
        self.assertEqual(1, sum(getattr(k.func, "attr", "") == "datei_holen"
                                and getattr(getattr(k.func, "value", None), "id", "") == "konsole_ftp" for k in aufrufe))
        self.assertEqual([], [k.lineno for k in aufrufe if getattr(k.func, "id", "") == "open"],
                         "Hier schreibt wieder jemand selbst - bricht die Uebertragung ab, bleibt eine halbe Datei liegen.")

    def test_ein_abbruch_laesst_nichts_liegen(self) -> None:
        import tempfile
        from pathlib import Path

        from ps5_validator.utils import konsole_ftp

        class _Abbruch:
            def retrbinary(self, _befehl, schreiber, *_a, **_k):
                schreiber(b"halb")
                raise OSError("Verbindung weg")

            def size(self, _pfad):
                return 9

        with tempfile.TemporaryDirectory() as t:
            ziel = Path(t) / "etaHEN.bin"
            ziel.write_bytes(b"voriger Stand")
            with self.assertRaises(konsole_ftp.FtpFehler):
                konsole_ftp.datei_holen(_Abbruch(), "/data/etaHEN.bin", str(ziel))
            self.assertEqual(["etaHEN.bin"], [p.name for p in Path(t).iterdir()])
            self.assertEqual(b"voriger Stand", ziel.read_bytes())

    def test_misslungene_dateien_werden_gemeldet(self) -> None:
        """Frueher nur logger.debug - und der schreibt ausgeliefert nichts."""
        self.assertIn("autoloader.snapshot_incomplete", self.quelle)
        for sprache in ("de", "en"):
            with self.subTest(sprache=sprache):
                text = STRINGS["autoloader.snapshot_incomplete"][sprache]
                self.assertIn("{count}", text)
                self.assertIn("{names}", text)


class FileZillaAuswahlTests(_Quelltext):
    """Der Auswahldialog gehoert in das "wenn nichts gefunden"."""

    def test_der_dialogblock_liegt_im_richtigen_zweig(self) -> None:
        """Jeder Auswahldialog liegt unter einem ``if not exe``.

        Bis zum 17.09.2026 sah der Test nur Ausdruecke und Zuweisungen auf der
        obersten Ebene der Methode. Die Dialoge stehen aber in
        ``if IST_MACOS: ... elif IST_WINDOWS: ... else:`` - also in einem
        ``If``, das nie betrachtet wurde. Rueckte der Block wieder eine Ebene
        nach links (der urspruengliche Fehler), bliebe die Liste leer.
        """
        weiter = self._methode("_filezilla_weiter")
        eltern = {}
        for knoten in ast.walk(weiter):
            for kind in ast.iter_child_nodes(knoten):
                eltern[kind] = knoten
        dialoge = [k for k in ast.walk(weiter)
                   if isinstance(k, ast.Call) and getattr(k.func, "attr", "") in (
                       "askdirectory", "askopenfilename")]
        self.assertGreaterEqual(len(dialoge), 2, "Die Auswahldialoge sind nicht mehr zu finden.")
        ohne = []
        for dialog in dialoge:
            kind, oben, geschuetzt = dialog, eltern.get(dialog), False
            while oben is not None:
                if (isinstance(oben, ast.If) and kind in oben.body
                        and ast.unparse(oben.test).replace(" ", "") == "notexe"):
                    geschuetzt = True
                    break
                kind, oben = oben, eltern.get(oben)
            if not geschuetzt:
                ohne.append(dialog.lineno)
        self.assertEqual(
            [], ohne,
            "In Zeile(n) %s steht ein Auswahldialog ausserhalb von 'if not exe' - "
            "er erscheint dann auch nach einer geglueckten Installation." % ohne)

    def test_die_statuszeile_wird_zurueckgenommen(self) -> None:
        """Sonst steht dort dauerhaft 'FileZilla wird installiert...'."""
        weiter = self._methode("_filezilla_weiter")
        bereit = [k for k in ast.walk(weiter)
                  if isinstance(k, ast.Constant) and k.value == "main.status_ready"]
        self.assertTrue(
            bereit,
            "Auf dem Fehlschlagweg bleibt die Installationsmeldung stehen.")


class JsLoaderTests(_Quelltext):
    """Fester Text und ein ungesicherter Rueckweg."""

    def test_der_knopftext_kommt_aus_i18n(self) -> None:
        self.assertNotIn('text="Log-Server starten', self.quelle)
        self.assertIn("jsloader.start_logserver_button", self.quelle)

    def test_der_sendefaden_meldet_ueber_spaeter_im_fenster(self) -> None:
        fenster = self._methode("_show_js_loader")
        senden = [f for f in ast.walk(fenster)
                  if isinstance(f, ast.FunctionDef) and f.name == "_do_send"]
        self.assertEqual(1, len(senden), "Der Sendefaden wurde umbenannt.")
        ueber_after = [k.lineno for k in ast.walk(senden[0])
                       if isinstance(k, ast.Call)
                       and getattr(k.func, "attr", "") == "after"]
        self.assertEqual(
            [], ueber_after,
            "Zeile(n) %s melden ueber win.after. Schliesst der Anwender das "
            "Fenster waehrend des Sendens, wirft Tk im Faden." % ueber_after)
        abgesichert = [k for k in ast.walk(senden[0])
                       if isinstance(k, ast.Call)
                       and getattr(k.func, "attr", "") == "_spaeter_im_fenster"]
        self.assertGreaterEqual(len(abgesichert), 2,
                                "Erfolgs- und Fehlerzweig brauchen beide den "
                                "abgesicherten Rueckweg.")

    def test_die_elf_sendung_laeuft_unter_der_versandsperre(self) -> None:
        """K2-5 (Runde 2): Die Rohsendung an den ELF-Port ging an ``_ELF_VERSAND_SPERRE`` vorbei - und damit
        zugleich mit einer anderen ELF-Sendung an den Loader. Nur die ELF, nicht die JS-Sendung; nur im Faden."""
        fenster = self._methode("_show_js_loader")
        pfad = next(f for f in ast.walk(fenster) if isinstance(f, ast.FunctionDef) and f.name == "_send_path")
        senden = next(f for f in ast.walk(pfad) if isinstance(f, ast.FunctionDef) and f.name == "_do_send")
        wahl = [ast.unparse(k.value) for k in pfad.body
                if isinstance(k, ast.Assign) and getattr(k.targets[0], "id", "") == "sperre"]
        self.assertEqual(1, len(wahl), "keine Sperre gewaehlt")
        self.assertIn("self._ELF_VERSAND_SPERRE if port_var is elf_port_var", wahl[0])
        gesperrt = [w for w in ast.walk(senden) if isinstance(w, ast.With)
                    and any(ast.unparse(i.context_expr) == "sperre" for i in w.items)]
        self.assertEqual(1, len(gesperrt), "der Sendefaden nimmt die Sperre nicht")
        self.assertIn("s.connect((ip, port))", ast.unparse(gesperrt[0]))
        # Genommen wird sie im Faden, nicht im Klick (der Hauptfaden fror sonst ein).
        self.assertNotIn("sperre", "".join(ast.unparse(k) for k in pfad.body if k is not senden
                                           and not (isinstance(k, ast.Assign)
                                                    and getattr(k.targets[0], "id", "") == "sperre")))


class CreditsLeisteTests(_Quelltext):
    """Die Bildlaufleiste muss vor der Flaeche gepackt werden."""

    def test_die_leiste_kommt_zuerst(self) -> None:
        fenster = self._methode("_show_credits")
        reihenfolge = []
        for k in ast.walk(fenster):
            if not (isinstance(k, ast.Call) and getattr(k.func, "attr", "") == "pack"):
                continue
            ziel = getattr(getattr(k.func, "value", None), "id", "")
            if ziel in ("vsb", "scroll_canvas"):
                reihenfolge.append((k.lineno, ziel))
        reihenfolge.sort()
        namen = [n for _z, n in reihenfolge]
        self.assertEqual(
            ["vsb", "scroll_canvas"], namen[:2],
            "Der Canvas wird vor der Leiste gepackt und nimmt den Hohlraum "
            "zuerst - die Leiste bleibt ein Stummel in der Ecke. Gefunden: %s"
            % namen)


class ParamEditorTests(_Quelltext):
    """Zwei Wege, auf denen der Editor Arbeit verlor."""

    def test_entfernen_leert_auch_das_schnellfeld(self) -> None:
        """Sonst schreibt _save den alten Wert wieder zurueck.

        Die Zeile verschwand aus der Tabelle, stand in der gespeicherten Datei
        aber weiterhin drin - und zwar bei genau den Schluesseln, die man am
        ehesten von Hand entfernt: titleId, contentId, applicationDrmType,
        contentVersion.
        """
        editor = self._methode("_render_param_manifest_editor")
        entfernen = [f for f in ast.walk(editor)
                     if isinstance(f, ast.FunctionDef) and f.name == "_remove_row"]
        self.assertEqual(1, len(entfernen), "_remove_row wurde umbenannt.")
        fasst_an = [k for k in ast.walk(entfernen[0])
                    if isinstance(k, ast.Name) and k.id == "quick_keys"]
        self.assertTrue(
            fasst_an,
            "_remove_row laesst die Schnellfelder unberuehrt - _save schreibt "
            "den alten Wert dann wieder nach data zurueck.")

    def test_schliessen_fragt_bei_ungespeicherten_aenderungen(self) -> None:
        """Vorher rief der Knopf blank win.destroy."""
        editor = self._methode("_render_param_manifest_editor")
        namen = {f.name for f in ast.walk(editor)
                 if isinstance(f, ast.FunctionDef)}
        self.assertIn("_beim_schliessen", namen,
                      "Es gibt keinen eigenen Schliessweg mehr.")
        self.assertIn("_etwas_geaendert", namen,
                      "Ohne Vergleich weiss das Fenster nicht, ob es fragen muss.")

        # Vorhanden zu sein genuegt nicht - der Weg muss auch benutzt werden.
        # Beim Schreiben dieser Pruefung gemessen: Setzt man den Knopf wieder
        # auf win.destroy und nimmt das protocol heraus, blieb die Fassung,
        # die nur die Funktionsnamen abfragte, gruen.
        knopf_faellt_darauf = [
            k for k in ast.walk(editor)
            if isinstance(k, ast.Call)
            and getattr(k.func, "attr", "") == "Button"
            and any(w.arg == "command"
                    and getattr(w.value, "id", "") == "_beim_schliessen"
                    for w in k.keywords)]
        self.assertTrue(
            knopf_faellt_darauf,
            "Kein Knopf ruft _beim_schliessen - der Schliessknopf geht wieder "
            "an der Rueckfrage vorbei.")

        # Und das Fensterkreuz muss denselben Weg nehmen; der Umschalter in
        # der Titelleiste geht ueber dieses Protokoll.
        protokoll = [
            k for k in ast.walk(editor)
            if isinstance(k, ast.Call)
            and getattr(k.func, "attr", "") == "protocol"
            and any(isinstance(a, ast.Constant) and a.value == "WM_DELETE_WINDOW"
                    for a in k.args)
            and any(getattr(a, "id", "") == "_beim_schliessen" for a in k.args)]
        self.assertTrue(protokoll,
                        "WM_DELETE_WINDOW zeigt nicht auf _beim_schliessen - "
                        "ueber das Kreuz geht die Arbeit kommentarlos verloren.")

    def test_die_rueckfrage_gibt_es_zweisprachig(self) -> None:
        for name in ("param_manifest.discard_title",
                     "param_manifest.discard_message"):
            with self.subTest(schluessel=name):
                self.assertIn(name, STRINGS)
                for sprache in ("de", "en"):
                    self.assertTrue(STRINGS[name].get(sprache, "").strip())


class PkgMergerKennungTests(_Quelltext):
    """Ein leerer Basisname zerlegte den Fensteraufbau.

    ``_try_parse_name`` liefert fuer eine Datei namens ``_0.pkg`` das Paar
    ``("", "0")``. Ein leeres ``iid`` ist in Tk die Wurzel des Baums;
    ``insert()`` quittiert das mit ``TclError: Item  already exists``, und der
    Aufbau brach mitten in der Schleife ab - Kopfzeile ohne Liste, ohne
    Knopfreihe.
    """

    def test_ein_leerer_basisname_kommt_wirklich_vor(self) -> None:
        """Ohne das waere die Behebung unten grundlos."""
        from ps5_validator.utils.pkg_merger import _try_parse_name

        self.assertEqual(("", "0"), _try_parse_name("_0.pkg"))

    def test_tk_lehnt_ein_leeres_iid_ab(self) -> None:
        """Die Gegenprobe zur Behebung - gemessen, nicht angenommen."""
        try:
            import tkinter as tk
            from tkinter import ttk
        except Exception:                        # pragma: no cover
            self.skipTest("Ohne Tk nicht pruefbar")
        wurzel = tk._default_root or tk.Tk()
        wurzel.withdraw()
        baum = ttk.Treeview(wurzel, columns=("a",), show="headings")
        try:
            with self.assertRaises(tk.TclError):
                baum.insert("", "end", iid="", values=("x",))
        finally:
            baum.destroy()

    def test_die_kennung_kommt_nicht_mehr_aus_dem_namen(self) -> None:
        # Die Tabelle wird in _render_pkg_merger_window gefuellt, nicht
        # in _show_pkg_merger_dialog - jenes sucht nur die Saetze.
        fenster = self._methode("_render_pkg_merger_window")
        gesehen = 0
        for aufruf in ast.walk(fenster):
            if not (isinstance(aufruf, ast.Call)
                    and getattr(aufruf.func, "attr", "") == "insert"):
                continue
            for wort in aufruf.keywords:
                if wort.arg != "iid":
                    continue
                with self.subTest(zeile=aufruf.lineno):
                    self.assertFalse(
                        isinstance(wort.value, ast.Attribute)
                        and wort.value.attr == "base_name",
                        "Zeile %d nimmt wieder den Basisnamen als Kennung - "
                        "ist er leer, bricht der Fensteraufbau ab."
                        % aufruf.lineno)
                    gesehen += 1
        self.assertTrue(gesehen, "Kein insert mit iid gefunden - die Pruefung "
                                 "greift nicht mehr.")


class KlogZeitstempelTests(_Quelltext):
    """Die Empfangszeit muss beim Empfang festgehalten werden.

    Der Zeitstempel entstand erst beim Zeichnen (``datetime.now()`` in
    ``_formatted``), gespeichert wurde nur die nackte Zeile. ``_reapply_filter``
    haengt an ``filter_var.trace_add`` und zeichnet bei **jedem Tastendruck**
    im Filterfeld alles neu - danach trugen alle laengst empfangenen Zeilen die
    aktuelle Uhrzeit. In einem Kernel-Protokoll ist gerade der zeitliche
    Zusammenhang das, weswegen man hineinsieht.
    """

    def test_die_zeit_wird_nicht_beim_zeichnen_gebildet(self) -> None:
        fenster = self._methode("_show_klog_window")
        formatiert = [f for f in ast.walk(fenster)
                      if isinstance(f, ast.FunctionDef) and f.name == "_formatted"]
        self.assertEqual(1, len(formatiert), "_formatted wurde umbenannt.")
        jetzt = [k.lineno for k in ast.walk(formatiert[0])
                 if isinstance(k, ast.Call)
                 and getattr(k.func, "attr", "") == "now"]
        self.assertEqual(
            [], jetzt,
            "Zeile(n) %s bilden die Zeit erst beim Zeichnen - beim Filtern "
            "bekommt dann jede alte Zeile die aktuelle Uhrzeit." % jetzt)

    def test_die_zeit_kommt_als_wert_herein(self) -> None:
        fenster = self._methode("_show_klog_window")
        formatiert = next(f for f in ast.walk(fenster)
                          if isinstance(f, ast.FunctionDef) and f.name == "_formatted")
        namen = [a.arg for a in formatiert.args.args]
        self.assertIn("zeit", namen,
                      "_formatted bekommt die Empfangszeit nicht uebergeben.")

    def test_gespeichert_wird_zeile_und_zeit(self) -> None:
        fenster = self._methode("_show_klog_window")
        gerendert = next(f for f in ast.walk(fenster)
                         if isinstance(f, ast.FunctionDef) and f.name == "_render_line")
        angehaengt = [k for k in ast.walk(gerendert)
                      if isinstance(k, ast.Call)
                      and getattr(k.func, "attr", "") == "append"]
        self.assertTrue(angehaengt, "Es wird nichts mehr gespeichert.")
        for k in angehaengt:
            with self.subTest(zeile=k.lineno):
                self.assertTrue(
                    k.args and isinstance(k.args[0], ast.Tuple),
                    "Zeile %d speichert wieder nur die nackte Zeile - die "
                    "Empfangszeit ist damit verloren." % k.lineno)


class BibliothekQuelleTests(_Quelltext):
    """Die Sammelauswahl muss mit zurueckgesetzt werden.

    Aufgabe 5 arbeitet nicht mit ``source_path``, sondern mit
    ``_batch_sources``. Wer dort mehrere Dateien gewaehlt hatte und danach aus
    der Bibliothek einen Eintrag als Quelle uebernahm, sah im Quellfeld die
    neue Datei - konvertiert wurden beim Start aber weiter die alten. Das Feld
    log damit ueber das, was wirklich geschieht.
    """

    def test_die_uebernahme_raeumt_die_sammelauswahl(self) -> None:
        fenster = self._methode("_render_library_window")
        nehmen = [f for f in ast.walk(fenster)
                  if isinstance(f, ast.FunctionDef) and f.name == "_use_as_source"]
        self.assertEqual(1, len(nehmen), "_use_as_source wurde umbenannt.")
        raeumt = [k for k in ast.walk(nehmen[0])
                  if isinstance(k, ast.Attribute) and k.attr == "_batch_sources"]
        self.assertTrue(
            raeumt,
            "_use_as_source laesst _batch_sources stehen - Aufgabe 5 "
            "konvertiert danach die alten Dateien weiter.")


class AutoloaderSchreibenTests(_Quelltext):
    """Ein leeres Feld darf die Liste auf der Konsole nicht loeschen.

    Gefragt wurde bisher nur, wenn die autoload.txt Dateien nennt, die nicht
    im Ordner liegen. Bei leerem Feld entfiel die Rueckfrage, und es gingen
    0 Bytes ueber die vorhandene Datei. Leer ist das Feld nicht nur, wenn der
    Anwender alles geloescht hat: Das Fenster holt beim Oeffnen selbsttaetig,
    und schlaegt das fehl - Konsole aus, falscher Port -, bleibt es leer.
    """

    def test_leeres_feld_fragt_nach(self) -> None:
        fenster = self._methode("_show_autoloader")
        schreiben = [f for f in ast.walk(fenster)
                     if isinstance(f, ast.FunctionDef) and f.name == "_schreiben"]
        self.assertEqual(1, len(schreiben), "_schreiben wurde umbenannt.")
        gefragt = [k for k in ast.walk(schreiben[0])
                   if isinstance(k, ast.Constant)
                   and k.value == "autoloader.empty_message"]
        self.assertTrue(
            gefragt,
            "Bei leerem Feld wird nicht nachgefragt - ein Klick loescht dann "
            "die Liste auf der Konsole.")

    def test_die_rueckfrage_gibt_es_zweisprachig(self) -> None:
        for name in ("autoloader.empty_title", "autoloader.empty_message"):
            with self.subTest(schluessel=name):
                self.assertIn(name, STRINGS)
                for sprache in ("de", "en"):
                    self.assertTrue(STRINGS[name].get(sprache, "").strip())


class AdresseMerkenTests(_Quelltext):
    """Die zentrale Adresse darf nicht bei jedem Tastendruck wandern.

    ``_ip_merken`` hing an ``ip_var.trace_add("write", ...)``: Waehrend
    "192.168.1.77" entstand, gingen elf Zwischenstaende in die zentrale
    Einstellung ``ps5_ip``, die alle anderen Fenster lesen. Wer mittendrin
    abbrach, hinterliess dort einen Torso.
    """

    def test_nicht_mehr_an_jedem_zeichen(self) -> None:
        fenster = self._methode("_show_autoloader")
        spuren = [k.lineno for k in ast.walk(fenster)
                  if isinstance(k, ast.Call)
                  and getattr(k.func, "attr", "") == "trace_add"
                  and any(isinstance(a, ast.Name) and a.id == "_ip_merken"
                          for a in k.args)]
        self.assertEqual(
            [], spuren,
            "Zeile(n) %s haengen das Merken wieder an jeden Tastendruck." % spuren)

    def test_gemerkt_wird_beim_verlassen(self) -> None:
        fenster = self._methode("_show_autoloader")
        gebunden = [k for k in ast.walk(fenster)
                    if isinstance(k, ast.Call)
                    and getattr(k.func, "attr", "") == "bind"
                    and any(isinstance(a, ast.Name) and a.id == "_ip_merken"
                            for a in k.args)]
        self.assertTrue(gebunden,
                        "Die Adresse wird gar nicht mehr gemerkt.")

    def test_zwischenstaende_werden_abgewiesen(self) -> None:
        """Die Pruefung selbst - an zehn Faellen gemessen."""
        pruefe = hauptprogramm.PS5ConverterGUI._ist_plausible_ps5_adresse
        for wert in ("192.168.1.77", "10.0.0.1", "ps5.local", "konsole"):
            with self.subTest(gut=wert):
                self.assertTrue(pruefe(wert))
        for wert in ("192.168.1.", "19", "192.168.1.77.", "", "256.1.1.1", "1.2.3"):
            with self.subTest(schlecht=wert):
                self.assertFalse(pruefe(wert))


class DiagnoseZwischenablageTests(_Quelltext):
    """Kopiert werden muss, was im Fenster steht.

    ``_copy_to_clipboard`` legte den Parameter ``report_text`` in die
    Zwischenablage. Was "Aktualisierungen pruefen" unten anhaengt, landet aber
    nur im Textfeld und in der Datei - wer den Abschnitt sah, kopierte und
    weitergab, verschickte einen Bericht ohne genau den Teil, dessentwegen er
    kopiert hatte.
    """

    def test_kopiert_wird_aus_dem_textfeld(self) -> None:
        fenster = self._methode("_render_diagnostic_report_window")
        kopieren = [f for f in ast.walk(fenster)
                    if isinstance(f, ast.FunctionDef)
                    and f.name == "_copy_to_clipboard"]
        self.assertEqual(1, len(kopieren), "_copy_to_clipboard wurde umbenannt.")
        liest = [k for k in ast.walk(kopieren[0])
                 if isinstance(k, ast.Call)
                 and getattr(k.func, "attr", "") == "get"
                 and getattr(getattr(k.func, "value", None), "id", "") == "text_widget"]
        self.assertTrue(
            liest,
            "Es wird wieder der Parameter kopiert statt des Fensterinhalts - "
            "der Nachtrag aus 'Aktualisierungen pruefen' fehlt dann.")


class AusfuehrungsrechtTests(_Quelltext):
    """Nicht feststellbar ist nicht dasselbe wie nicht gesetzt.

    Nach dem Upload stand ``bool(self._ps5_datei_modus(ftp, ziel) & 0o111)``.
    ``_ps5_datei_modus`` faengt seine Fehler selbst ab und liefert **0**, wenn
    weder MLST noch LIST die Rechte hergeben - und ``0 & 0o111`` ist falsch.
    An einem FTP-Dienst, der die Rechte nicht ausliefert, kam deshalb nach
    JEDEM Upload die Warnung "ohne Ausfuehrungsrecht abgelegt", obwohl nichts
    fehlte. Wer sich das abgewoehnt, uebersieht den echten Fall.

    Der vorhandene Helfer ``_warnen_wenn_nicht_ausfuehrbar`` macht es richtig:
    "nicht feststellbar - nicht warnen".
    """

    def test_der_helfer_wird_benutzt(self) -> None:
        fenster = self._methode("_show_autoloader")
        direkt = [k.lineno for k in ast.walk(fenster)
                  if isinstance(k, ast.Call)
                  and getattr(k.func, "attr", "") == "_ps5_datei_modus"]
        self.assertEqual(
            [], direkt,
            "Zeile(n) %s fragen die Bitmaske wieder direkt ab - 0 gilt dann "
            "als 'nicht ausfuehrbar'." % direkt)
        ueber_helfer = [k for k in ast.walk(fenster)
                        if isinstance(k, ast.Call)
                        and getattr(k.func, "attr", "") == "_warnen_wenn_nicht_ausfuehrbar"]
        self.assertTrue(ueber_helfer, "Es wird gar nicht mehr geprueft.")

    def test_der_helfer_unterscheidet_die_beiden_faelle(self) -> None:
        """Die Eigenschaft selbst - gemessen, nicht am Quelltext gelesen."""
        gui = hauptprogramm.PS5ConverterGUI.__new__(hauptprogramm.PS5ConverterGUI)
        gui._log_lines = []
        gui._append_to_log = gui._log_lines.append
        gui._t = lambda schluessel, **k: schluessel

        gui._ps5_datei_modus = lambda _ftp, _pfad: 0          # nicht feststellbar
        self.assertTrue(gui._warnen_wenn_nicht_ausfuehrbar(None, "/x.elf"),
                        "Unbekannte Rechte duerfen keine Warnung ausloesen.")
        gui._ps5_datei_modus = lambda _ftp, _pfad: 0o755      # ausfuehrbar
        self.assertTrue(gui._warnen_wenn_nicht_ausfuehrbar(None, "/x.elf"))
        gui._ps5_datei_modus = lambda _ftp, _pfad: 0o644      # wirklich nicht
        self.assertFalse(gui._warnen_wenn_nicht_ausfuehrbar(None, "/x.elf"))


class WebkitSendewegTests(_Quelltext):
    """Sondierung und Upload gehoeren nicht in den Hauptstrang.

    Portsondierung (1,5 s), Verbindungsaufbau und ein 2,1-MB-Upload liefen
    dort. Waehrenddessen fror das Fenster ein und liess sich nicht abbrechen;
    ist die Konsole aus oder falsch adressiert, stand das Programm bis zum
    Zeitablauf.
    """

    def test_der_sendeweg_laeuft_in_faeden(self) -> None:
        senden = self._methode("_webkit_installer_senden")
        faeden = [k for k in ast.walk(senden)
                  if isinstance(k, ast.Call)
                  and getattr(k.func, "attr", "") == "Thread"]
        self.assertGreaterEqual(
            len(faeden), 2,
            "Sondierung und Upload brauchen beide einen eigenen Faden.")

    def test_die_dialoge_bleiben_im_hauptstrang(self) -> None:
        """Tk gehoert dem Hauptstrang - ein Dialog im Faden wirft."""
        senden = self._methode("_webkit_installer_senden")
        for name in ("_sondieren", "_senden"):
            arbeit = [f for f in ast.walk(senden)
                      if isinstance(f, ast.FunctionDef) and f.name == name]
            self.assertEqual(1, len(arbeit), "%s fehlt" % name)
            dialoge = [k.lineno for k in ast.walk(arbeit[0])
                       if isinstance(k, ast.Call)
                       and getattr(getattr(k.func, "value", None), "id", "") == "messagebox"]
            with self.subTest(faden=name):
                self.assertEqual(dialoge, [],
                                 "Zeile(n) %s zeigen einen Dialog aus dem "
                                 "Arbeitsfaden." % dialoge)

    def test_das_ergebnis_kommt_ueber_spaeter_im_fenster(self) -> None:
        senden = self._methode("_webkit_installer_senden")
        zurueck = [k for k in ast.walk(senden)
                   if isinstance(k, ast.Call)
                   and getattr(k.func, "attr", "") == "_spaeter_im_fenster"]
        self.assertGreaterEqual(len(zurueck), 2,
                                "Beide Faeden brauchen den abgesicherten Rueckweg.")


class StatuszeileReisstNichtsTests(unittest.TestCase):
    """Eine Statusmeldung darf den Vorgang nie reissen, den sie begleitet."""

    def test_ohne_oberflaeche_wird_still_geschwiegen(self) -> None:
        """root ist None bei halb aufgebauten Instanzen - und in Pruefungen.

        Der neue Aufruf im WebKit-Weg haette sonst den ganzen Versand
        verhindert (AttributeError, 05.09.2026).
        """
        gui = hauptprogramm.PS5ConverterGUI.__new__(hauptprogramm.PS5ConverterGUI)
        gui.root = None
        gui._set_status("irgendwas")      # darf nicht werfen


if __name__ == "__main__":
    unittest.main(verbosity=2)
