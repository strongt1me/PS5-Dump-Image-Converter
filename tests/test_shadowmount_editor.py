# -*- coding: utf-8 -*-
"""Der config.ini-Editor darf die Datei der Konsole nie blind ersetzen.

Am 04.09.2026 gefunden: „Auf PS5 schreiben" liess sich druecken, ohne dass je
geladen worden war. Der Rohtext ist bis dahin leer, und der leere Text fuehrte
in den Zweig ``render_flat_ini`` - der baut die Datei aus dem Woerterbuch neu
auf. Wer das Fenster oeffnete, einen Wert aenderte und schrieb, ersetzte damit
die gepflegte ``config.ini`` der Konsole durch die eingebauten Vorgaben: alle
fremden Schluessel weg (``api_port``, ``language``, ``persistent_image_mounts``
…), alle erklaerenden Kommentarzeilen weg.

**Warum kein Test das gemerkt hat:** ``test_ini_config.py`` prueft die reinen
Funktionen ``merge_flat_ini`` und ``render_flat_ini`` - beide taten immer, was
sie sollten. Falsch war die *Zweigwahl* in der Oberflaeche, und die lief in
keiner Pruefung. Hier wird deshalb das echte Fenster geoeffnet und der echte
Knopf gedrueckt; nur die FTP-Gegenstelle ist gestellt.

Drei Wege, alle am 04.09.2026 vorher/nachher gemessen:

===========================  =========================  ======================
Ablauf                       vorher                     nachher
===========================  =========================  ======================
schreiben ohne zu laden      geschrieben, Datei weg     nichts, Warnung
laden, dann schreiben        Kommentare erhalten        unveraendert gut
Ziel gewechselt (550)        geschrieben                nichts, Warnung
===========================  =========================  ======================

Der mittlere Weg stand nie in Frage - er wird mitgeprueft, damit die Behebung
ihn nicht nebenbei zunagelt.
"""
from __future__ import annotations

import os
import sys
import tempfile
import time
import unittest

PROJEKT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJEKT not in sys.path:
    sys.path.insert(0, PROJEKT)

import pruefumgebung

pruefumgebung.umlenken("shadowmount_editor")

import ftplib

try:
    import tkinter as tk
    from tkinter import filedialog, messagebox

    # Vorhandene Wurzel weiterbenutzen und niemals zerstoeren - siehe die
    # Regeln in test_fensterlayout.py und test_handbuch_knopf.py.
    _WURZEL = tk._default_root or tk.Tk()
    _WURZEL.withdraw()
    TK_DA = True
except Exception:                                    # pragma: no cover
    TK_DA = False
    _WURZEL = None

import PS5ImageConverter_Pro_FINAL_revised as hauptprogramm

#: Eine gepflegte Datei, wie sie auf der Konsole liegt: viel Erklaerung,
#: dazu Schluessel, die der Editor gar nicht fuehrt.
GEPFLEGT = "\r\n".join(
    ["# ShadowMount+ Konfiguration"]
    + ["# erklaerende Zeile %d" % i for i in range(40)]
    + ["api_port=9021", "scanpath=/mnt/usb0", "recursive_scan=1",
       "language=de", "lvd_ufs_sector_size=4096"]
).encode("utf-8")

#: Was der Editor selbst fuehrt - deutlich weniger als oben.
VORGABEN = {"api_port": "9021", "scanpath": "/mnt/usb0",
            "lvd_ufs_sector_size": "4096"}


def _sammle(widget, art):
    """Alle Nachfahren, deren Tk-Klasse auf ``art`` endet - oder deren Python-Klasse so heisst.

    Die runden Ersatzteile (``fenster_pillen``) heissen wie ihre Vorbilder (``Button``, ``Combobox``), sind
    aber gezeichnete Canvas-Widgets: Ihre Tk-Klasse ist ``Canvas``.
    """
    raus = []
    for kind in widget.winfo_children():
        if kind.winfo_class().endswith(art) or kind.__class__.__name__ == art:
            raus.append(kind)
        raus += _sammle(kind, art)
    return raus


@unittest.skipUnless(TK_DA, "Ohne Anzeige laesst sich kein Fenster oeffnen")
class EditorSchreibwegTests(unittest.TestCase):
    """Oeffnet das echte Fenster; nur die Gegenstelle ist gestellt."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.app = hauptprogramm.PS5ConverterGUI(_WURZEL)
        # Die Portsuche wuerde wirklich ins Netz greifen.
        cls.app._ps5_port_finden = lambda ip, port, art: port
        # Sonst schreibt der Lauf Verbindungsdaten in die Einstellungen.
        cls.app._save_setting = lambda *a, **k: None
        # Die Knoepfe werden ueber ihre **Beschriftung** gedrueckt. Steht in
        # der Einstellungsdatei "en", baut das Fenster englische Knoepfe, und
        # "LADEN"/"SCHREIBEN" finden nichts mehr - ``_druecken`` scheitert
        # dann mitten in einer Tk-Rueckmeldung, der Ausnahmehaken des
        # Programms schluckt es ins Protokoll, und der Test faellt erst an
        # der Folgezusicherung um ("Der Anwender erfuhr nicht ...").
        #
        # Genau das geschah im Verbund: ``pruefumgebung.umlenken`` setzt
        # ``PS5CONV_KONFIGORDNER`` prozessweit und laeuft beim *Import*; es
        # gewinnt der Ordner des zuletzt geladenen Pruefmoduls. Einzeln lief
        # das Trio deshalb immer gruen, im Volllauf immer rot. Dieselbe
        # Zeile steht aus demselben Grund in test_fensterlayout.py.
        cls.app._current_language = "de"

    def setUp(self) -> None:
        self.lage = {"datei": GEPFLEGT, "stor": [], "fehlt": False, "zwischen": {}, "umbenannt": []}
        lage = self.lage

        class _FTP:
            def connect(self, *a, **k): pass
            def login(self, *a, **k): pass
            def quit(self): pass
            def mkd(self, pfad): pass

            def retrbinary(self, befehl, schreiber):
                if lage["fehlt"]:
                    raise ftplib.error_perm(
                        "550 %s: No such file or directory" % befehl)
                schreiber(lage["datei"])

            def storbinary(self, befehl, strom):
                daten = strom.read()
                lage["stor"].append(daten)
                lage["zwischen"][befehl.split(" ", 1)[1]] = daten

            # Seit 03.12.2026 fragt datei_ablegen nach dem STOR die Groesse der Zwischendatei (SIZE).
            def size(self, pfad):
                if pfad not in lage["zwischen"]:
                    raise ftplib.error_perm("550 %s: No such file or directory" % pfad)
                return len(lage["zwischen"][pfad])

            # Seit 23.11.2026 schreibt der Editor ueber <ziel>.tmp + Umbenennen (konsole_ftp.datei_ablegen); erst das Umbenennen
            # macht die neue Fassung zur Datei. Ohne rename scheiterte der gute Weg mit AttributeError, ohne dass ein Test es sah.
            def rename(self, alt, neu):
                lage["datei"] = lage["zwischen"].pop(alt)
                lage["umbenannt"].append(neu)

            def delete(self, pfad):
                lage["zwischen"].pop(pfad, None)

        # Zurueck ueber addCleanup, nicht erst in tearDown: Scheitert schon das Oeffnen des Fensters unten, laeuft
        # tearDown nicht. Attrappe und bejahende Rueckfragen blieben dann fuer den ganzen Prozess stehen, und der
        # naechste Test merkte sich die Attrappe als "echt" (Gegenprobe 04.12.2026: ein einzelner Ausfall hier liess
        # danach jeden Test mit echtem ftplib scheitern, etwa die FTP-Stube in test_ampr_mitschnitt_shadowmount).
        self._echtes_ftp = ftplib.FTP
        self.addCleanup(setattr, ftplib, "FTP", self._echtes_ftp)
        ftplib.FTP = _FTP

        # Rueckfragen werden bejaht: Die Pruefung soll zeigen, dass selbst ein
        # zustimmender Anwender nichts zerstoeren kann.
        self.warnungen: list[str] = []
        self._echte = (messagebox.askyesno, messagebox.showwarning,
                       messagebox.showinfo)
        for name, echt in zip(("askyesno", "showwarning", "showinfo"), self._echte):
            self.addCleanup(setattr, messagebox, name, echt)
        messagebox.askyesno = lambda *a, **k: True
        messagebox.showwarning = lambda *a, **k: self.warnungen.append(
            k.get("message") or (a[1] if len(a) > 1 else ""))
        messagebox.showinfo = lambda *a, **k: None

        self.fenster = self._fenster_oeffnen()

    def tearDown(self) -> None:
        # FTP und Rueckfragen stellt addCleanup zurueck (siehe setUp).
        if self.fenster is not None and self.fenster.winfo_exists():
            self.fenster.destroy()

    def _fenster_oeffnen(self):
        vorher = {str(w) for w in _WURZEL.winfo_children()}
        self.app._show_remote_ini_editor(
            "Pruefung", "/data/shadowmount/config.ini",
            "/data/shadowmount/debug.log", dict(VORGABEN), "pruefung")
        self._ruhen(0.4)
        neu = [w for w in _WURZEL.winfo_children()
               if str(w) not in vorher and isinstance(w, tk.Toplevel)
               and w.winfo_exists()]
        self.assertTrue(neu, "Es wurde kein Editorfenster geoeffnet")
        fenster = neu[-1]
        _sammle(fenster, "Entry")[0].insert(0, "127.0.0.1")
        self.knoepfe = {str(b.cget("text")).upper(): b
                        for b in _sammle(fenster, "Button")}
        return fenster

    @staticmethod
    def _ruhen(sekunden: float) -> None:
        """Kurz Ereignisse abarbeiten - reicht nur fuer den Fensteraufbau."""
        ende = time.perf_counter() + sekunden
        while time.perf_counter() < ende:
            _WURZEL.update()
            time.sleep(0.01)

    def _druecken(self, teil: str) -> None:
        """Drueckt den Knopf, dessen Beschriftung ``teil`` enthaelt."""
        for name, knopf in self.knoepfe.items():
            if teil in name:
                knopf.invoke()
                return
        self.fail("Kein Knopf enthaelt %r - vorhanden: %s"
                  % (teil, sorted(self.knoepfe)))

    def _ablauf(self, *schritte, schrittzeit: float = 1.6) -> None:
        """Faehrt die Schritte in einer **echten** Ereignisschleife ab.

        ``update()`` in einer Warteschleife genuegt hier nicht: Der Editor
        liest Adresse und Port erst im Arbeitsfaden
        (``_ftp_connect_blocking``), und ein Tk-Variablenzugriff aus einem
        Faden wirft ohne laufende ``mainloop`` sofort
        ``RuntimeError: main thread is not in main loop``. Der Ladevorgang
        kaeme dann nie zustande, und die Pruefung saehe einen Fehler, den es
        im Betrieb nicht gibt (beim Schreiben dieser Datei genau so
        passiert).
        """
        rest = list(schritte)
        # Notbremse: Bleibt ein Schritt haengen, endet der Lauf trotzdem -
        # eine mainloop ohne quit() haelt sonst die ganze Pruefreihe an.
        notaus = _WURZEL.after(int((len(rest) + 2) * schrittzeit * 1000) + 5000,
                               _WURZEL.quit)

        def _weiter() -> None:
            if rest:
                rest.pop(0)()
                _WURZEL.after(int(schrittzeit * 1000), _weiter)
            else:
                _WURZEL.quit()

        _WURZEL.after(200, _weiter)
        _WURZEL.mainloop()
        try:
            _WURZEL.after_cancel(notaus)
        except Exception:
            pass

    def test_ohne_laden_wird_nichts_geschrieben(self) -> None:
        """Der gemeldete Mangel: der Knopf war ab der ersten Sekunde scharf."""
        self._ablauf(lambda: self._druecken("SCHREIBEN"))
        self.assertEqual([], self.lage["stor"],
                         "Ohne geladenen Stand wurde auf die Konsole geschrieben.")
        self.assertEqual(GEPFLEGT, self.lage["datei"],
                         "Die gepflegte config.ini wurde veraendert.")
        self.assertTrue(self.warnungen,
                        "Der Anwender bekam keinen Hinweis, warum nichts geschah.")

    def test_nach_dem_laden_bleibt_alles_erhalten(self) -> None:
        """Der gute Weg darf durch die Behebung nicht zunageln."""
        self._ablauf(lambda: self._druecken("LADEN"),
                     lambda: self._druecken("SCHREIBEN"))
        self.assertEqual(1, len(self.lage["stor"]),
                         "Nach dem Laden muss sich schreiben lassen.")
        self.assertEqual(["/data/shadowmount/config.ini"], self.lage["umbenannt"],
                         "Die Zwischendatei wurde nicht an ihren Platz gebracht - der Schreibweg scheiterte.")
        self.assertEqual(self.lage["stor"][-1], self.lage["datei"])
        geschrieben = self.lage["stor"][-1].decode("utf-8")
        kommentare = [z for z in geschrieben.splitlines() if z.startswith("#")]
        self.assertGreaterEqual(
            len(kommentare), 40,
            "Die erklaerenden Zeilen der Vorlage geben verloren (nur %d)."
            % len(kommentare))
        self.assertIn("language=de", geschrieben,
                      "Ein Schluessel, den der Editor nicht fuehrt, ging verloren.")

    def test_liegt_am_ziel_nichts_wird_nicht_geschrieben(self) -> None:
        """Geladen von Konsole A, geschrieben nach B - der Stand passt nicht.

        Vor dem Ruecklesen in derselben Sitzung wurde hier geschrieben, obwohl
        der geladene Stand zu einer ganz anderen Datei gehoerte.
        """
        def _ziel_wechseln() -> None:
            self.lage["fehlt"] = True      # am neuen Ziel liegt nichts
            self.warnungen.clear()

        self._ablauf(lambda: self._druecken("LADEN"),
                     _ziel_wechseln,
                     lambda: self._druecken("SCHREIBEN"))
        self.assertEqual([], self.lage["stor"],
                         "Es wurde geschrieben, obwohl der Stand nicht passt.")
        self.assertTrue(self.warnungen,
                        "Der Anwender erfuhr nicht, dass nichts geschrieben wurde.")


@unittest.skipUnless(TK_DA, "Ohne Anzeige laesst sich kein Fenster oeffnen")
class DebugLogAbholenTests(EditorSchreibwegTests):
    """Ein misslungener Abruf darf die gewaehlte Datei nicht leeren.

    ShadowMount+ legt die ``debug.log`` nur bei ``debug=1`` an. Fehlt sie auf
    der Konsole, ging der Abruf trotzdem ueber ``open(pfad, "wb")`` - das legt
    die Zieldatei an bzw. leert sie, noch bevor das ``RETR`` laeuft. Der
    Anwender fand danach eine 0-Byte-Datei; hatte er im Dialog eine vorhandene
    aeltere Protokolldatei zum Ueberschreiben ausgewaehlt, war deren Inhalt
    weg, obwohl nichts angekommen war.
    """

    ALT = b"aeltere Protokolldatei, die es zu erhalten gilt\n"

    def setUp(self) -> None:
        super().setUp()
        self.ziel = os.path.join(
            tempfile.mkdtemp(prefix="ps5_debuglog_"), "debug.log")
        with open(self.ziel, "wb") as datei:
            datei.write(self.ALT)
        self._echter_dialog = filedialog.asksaveasfilename
        filedialog.asksaveasfilename = lambda *a, **k: self.ziel

    def tearDown(self) -> None:
        filedialog.asksaveasfilename = self._echter_dialog
        super().tearDown()

    # Die geerbten Wege pruefen den Schreibweg, hier geht es um den Abruf.
    def test_ohne_laden_wird_nichts_geschrieben(self) -> None:
        self.skipTest("in dieser Klasse geht es um das Abholen")

    def test_nach_dem_laden_bleibt_alles_erhalten(self) -> None:
        self.skipTest("in dieser Klasse geht es um das Abholen")

    def test_liegt_am_ziel_nichts_wird_nicht_geschrieben(self) -> None:
        self.skipTest("in dieser Klasse geht es um das Abholen")

    def test_misslungener_abruf_laesst_die_datei_unberuehrt(self) -> None:
        self.lage["fehlt"] = True          # auf der Konsole liegt keine
        self._ablauf(lambda: self._druecken("DEBUG"))
        with open(self.ziel, "rb") as datei:
            self.assertEqual(
                self.ALT, datei.read(),
                "Die vorhandene Protokolldatei wurde geleert, obwohl der "
                "Abruf fehlschlug.")
        self.assertFalse(
            os.path.exists(self.ziel + ".teil"),
            "Die Zwischendatei blieb liegen und sieht wie ein Ergebnis aus.")

    def test_geglueckter_abruf_schreibt_die_datei(self) -> None:
        """Die Gegenrichtung - sonst hiesse 'nichts kaputt' auch 'nichts tut'."""
        self.lage["datei"] = b"frisches Protokoll von der Konsole\n"
        self._ablauf(lambda: self._druecken("DEBUG"))
        with open(self.ziel, "rb") as datei:
            self.assertEqual(b"frisches Protokoll von der Konsole\n",
                             datei.read())


@unittest.skipUnless(TK_DA, "Ohne Anzeige laesst sich kein Fenster oeffnen")
class FehlercodeTests(EditorSchreibwegTests):
    """Nur ``550`` heisst „da liegt nichts" - jede andere 5xx-Antwort nicht.

    Der zweite Entwurf fragte den Anwender bei **jedem** ``error_perm``, ob er
    die Datei als leer behandeln wolle. ``ftplib`` wirft das aber auch auf
    ``TYPE I``, ``PASV`` und die Quittung nach dem Datenstrom. Ein bejahtes
    „502 PASV command not implemented" setzte den Rohtext auf ``""`` - und weil
    das Ruecklesen vor dem Schreiben an derselben Ursache scheiterte, fiel auch
    die zweite Schranke aus. Gemessen: 1141 Bytes wurden zu 116.
    """

    def setUp(self) -> None:
        super().setUp()
        # Dieselbe Gegenstelle, aber mit einer Antwort, die ueber die Datei
        # nichts aussagt.
        echtes = ftplib.FTP

        class _FTP502(echtes):
            def retrbinary(self, befehl, schreiber):
                raise ftplib.error_perm("502 PASV command not implemented")

        ftplib.FTP = _FTP502

    def test_ohne_laden_wird_nichts_geschrieben(self) -> None:
        """Erbt nichts Neues - der Fall steckt in den beiden Wegen unten."""
        self.skipTest("in test_502_beim_laden_zerstoert_nichts enthalten")

    def test_nach_dem_laden_bleibt_alles_erhalten(self) -> None:
        self.skipTest("mit 502 kommt kein Ladevorgang zustande")

    def test_liegt_am_ziel_nichts_wird_nicht_geschrieben(self) -> None:
        self.skipTest("mit 502 kommt kein Ladevorgang zustande")

    def test_502_beim_laden_zerstoert_nichts(self) -> None:
        self._ablauf(lambda: self._druecken("LADEN"),
                     lambda: self._druecken("SCHREIBEN"))
        self.assertEqual(
            [], self.lage["stor"],
            "Nach einem 502 wurde geschrieben - die Datei der Konsole ist weg.")
        self.assertEqual(
            GEPFLEGT, self.lage["datei"],
            "Die gepflegte config.ini wurde durch die Vorgaben ersetzt.")


#: Die gepflegte Datei mit Zeilen, die ein Windows-Editor als "ANSI" gespeichert hat: ``FC`` (ue) und ``E4`` (ae)
#: in cp1252 sind kein gueltiges UTF-8. Dazu ein zweiter Suchpfad und ein Schluessel mit einem solchen Byte.
ANSI = GEPFLEGT + b"\r\n# Spiele f\xfcr mich (ANSI)\r\nscanpath=/data/f\xfcr\r\nk\xe4se=1\r\n"


@unittest.skipUnless(TK_DA, "Ohne Anzeige laesst sich kein Fenster oeffnen")
class AnsiDateiTests(EditorSchreibwegTests):
    """Eine config.ini, die nicht in UTF-8 vorliegt, behaelt jedes Byte (Pruefung 04.12.2026).

    Bis dahin las der Editor mit Ersatzzeichen (``decode("utf-8", "replace")``): Jedes Schreiben legte ``EF BF BD``
    an die Stelle eines solchen Bytes, auch in Kommentarzeilen, die niemand angefasst hatte. Seitdem liest er
    verlustfrei (``ini_config.datei_text``) und zeigt das Byte als U+FFFD. Ein Schluessel mit einem solchen Byte
    taugte als Tabellenkennung nicht: Tk gab ihn veraendert zurueck, und schon das Markieren der Zeile scheiterte.
    """

    def setUp(self) -> None:
        super().setUp()
        self.lage["datei"] = ANSI

    # Die geerbten Wege pruefen den Schreibweg mit einer Datei in UTF-8.
    def test_ohne_laden_wird_nichts_geschrieben(self) -> None:
        self.skipTest("in dieser Klasse geht es um eine Datei in ANSI")

    def test_nach_dem_laden_bleibt_alles_erhalten(self) -> None:
        self.skipTest("in dieser Klasse geht es um eine Datei in ANSI")

    def test_liegt_am_ziel_nichts_wird_nicht_geschrieben(self) -> None:
        self.skipTest("in dieser Klasse geht es um eine Datei in ANSI")

    def _baum(self):
        return _sammle(self.fenster, "Treeview")[0]

    def _zeile(self, schluessel: str) -> str:
        baum = self._baum()
        for zeile in baum.get_children():
            if baum.item(zeile, "values")[0] == schluessel:
                return zeile
        self.fail("Keine Zeile %r in der Tabelle" % schluessel)

    def _geschrieben(self) -> bytes:
        self.assertEqual(1, len(self.lage["stor"]), "Nach dem Laden muss sich schreiben lassen.")
        return self.lage["datei"]

    def test_laden_und_schreiben_behaelt_jedes_byte(self) -> None:
        self._ablauf(lambda: self._druecken("LADEN"),
                     lambda: self._druecken("SCHREIBEN"))
        geschrieben = self._geschrieben()
        for zeile in (b"# Spiele f\xfcr mich (ANSI)", b"scanpath=/data/f\xfcr", b"k\xe4se=1"):
            self.assertIn(zeile, geschrieben.split(b"\n"))
        self.assertNotIn(b"\xef\xbf\xbd", geschrieben, "Ein Byte wurde durch das Ersatzzeichen ersetzt.")
        # Angezeigt wird ein solches Byte als U+FFFD, wie bisher - nie als Surrogat.
        baum = self._baum()
        werte = [str(w) for zeile in baum.get_children() for w in baum.item(zeile, "values")]
        self.assertIn("k" + chr(0xFFFD) + "se", werte)
        self.assertTrue(any(("/data/f" + chr(0xFFFD) + "r") in w for w in werte), werte)
        self.assertFalse([w for w in werte if any(0xD800 <= ord(z) <= 0xDFFF for z in w)], werte)

    def test_zeile_mit_einem_solchen_schluessel_laesst_sich_entfernen(self) -> None:
        def _entfernen() -> None:
            self._baum().selection_set(self._zeile("k" + chr(0xFFFD) + "se"))
            self._druecken("ENTFERNEN")

        self._ablauf(lambda: self._druecken("LADEN"), _entfernen,
                     lambda: self._druecken("SCHREIBEN"))
        geschrieben = self._geschrieben().split(b"\n")
        self.assertIn(b"# k\xe4se=1", geschrieben, "Die entfernte Zeile ist nicht auskommentiert.")
        self.assertNotIn(b"k\xe4se=1", geschrieben)

    def test_unveraendert_bestaetigt_bleibt_der_wert_samt_byte(self) -> None:
        """Der Dialog zeigt U+FFFD; wer ihn ohne Aenderung bestaetigt, schreibt trotzdem das gelesene Byte zurueck."""
        titel = self.app._t("remote_ini.title_edit_key_value")
        bestaetigt: list[str] = []

        def _bestaetigen() -> None:
            dialoge = [d for d in _WURZEL.winfo_children()
                       if isinstance(d, tk.Toplevel) and d.winfo_exists() and d.title() == titel]
            try:
                bestaetigt.append(_sammle(dialoge[0], "Entry")[-1].get())
                for knopf in _sammle(dialoge[0], "Button"):
                    if str(knopf.cget("text")) == self.app._t("action.apply"):
                        knopf.invoke()
                        break
            finally:
                # Nie haengen bleiben: Der Editor wartet mit wait_window auf den Dialog, und das beendet auch die
                # Notbremse von _ablauf nicht.
                for dialog in dialoge:
                    if dialog.winfo_exists():
                        dialog.destroy()

        def _bearbeiten() -> None:
            self._baum().selection_set(self._zeile("scanpath"))
            _WURZEL.after(500, _bestaetigen)
            self._druecken("BEARBEITEN")

        self._ablauf(lambda: self._druecken("LADEN"), _bearbeiten,
                     lambda: self._druecken("SCHREIBEN"))
        self.assertEqual(["/mnt/usb0 | /data/f" + chr(0xFFFD) + "r"], bestaetigt)
        geschrieben = self._geschrieben().split(b"\n")
        self.assertIn(b"scanpath=/data/f\xfcr", geschrieben)
        self.assertIn(b"scanpath=/mnt/usb0", geschrieben)

    def test_teil_geaendert_behaelt_der_andere_suchpfad_sein_byte(self) -> None:
        """Nur ``/mnt/usb0`` wird geaendert; ``/data/f`` + Byte FC daneben bleibt Byte fuer Byte (Pruefrunde 04.12.2026)."""
        titel = self.app._t("remote_ini.title_edit_key_value")

        def _aendern_und_bestaetigen() -> None:
            dialoge = [d for d in _WURZEL.winfo_children()
                       if isinstance(d, tk.Toplevel) and d.winfo_exists() and d.title() == titel]
            try:
                feld = _sammle(dialoge[0], "Entry")[-1]
                feld.delete(0, "end")
                feld.insert(0, "/mnt/usb1 | /data/f" + chr(0xFFFD) + "r")
                for knopf in _sammle(dialoge[0], "Button"):
                    if str(knopf.cget("text")) == self.app._t("action.apply"):
                        knopf.invoke()
                        break
            finally:
                # Nie haengen bleiben (wait_window), siehe oben.
                for dialog in dialoge:
                    if dialog.winfo_exists():
                        dialog.destroy()

        def _bearbeiten() -> None:
            self._baum().selection_set(self._zeile("scanpath"))
            _WURZEL.after(500, _aendern_und_bestaetigen)
            self._druecken("BEARBEITEN")

        self._ablauf(lambda: self._druecken("LADEN"), _bearbeiten,
                     lambda: self._druecken("SCHREIBEN"))
        geschrieben = self._geschrieben().split(b"\n")
        self.assertIn(b"scanpath=/mnt/usb1", geschrieben)
        self.assertIn(b"scanpath=/data/f\xfcr", geschrieben)
        self.assertNotIn(b"\xef\xbf\xbd", self._geschrieben(), "Der unberuehrte Suchpfad verlor sein Byte.")


@unittest.skipUnless(TK_DA, "Ohne Anzeige laesst sich kein Fenster oeffnen")
class AufraeumenTests(unittest.TestCase):
    """Scheitert schon das Oeffnen des Fensters, bleibt nichts von den Attrappen stehen (Gegenprobe 04.12.2026).

    Bis dahin stellte erst tearDown ``ftplib.FTP`` und die Rueckfragen zurueck - tearDown laeuft aber nicht, wenn setUp
    scheitert. Ein einzelner Ausfall beim Fensteraufbau liess so fuer den Rest des Prozesses die Attrappe stehen und
    jede Rueckfrage bejahen; jeder spaetere Test mit echtem ftplib sprach mit ihr.
    """

    def test_gescheitertes_oeffnen_hinterlaesst_keine_attrappe(self) -> None:
        echt = (ftplib.FTP, messagebox.askyesno, messagebox.showwarning, messagebox.showinfo)

        def _zurueck() -> None:
            ftplib.FTP, messagebox.askyesno, messagebox.showwarning, messagebox.showinfo = echt

        # Sonst risse ein roter Waechter alle Folgetests mit.
        self.addCleanup(_zurueck)

        class _OhneFenster(EditorSchreibwegTests):
            def _fenster_oeffnen(self):
                raise AssertionError("erzwungen: Es wurde kein Editorfenster geoeffnet")

        ergebnis = unittest.TestResult()
        _OhneFenster("test_ohne_laden_wird_nichts_geschrieben").run(ergebnis)
        self.assertEqual(1, len(ergebnis.failures), "Der erzwungene Ausfall in setUp kam nicht an.")
        jetzt = (ftplib.FTP, messagebox.askyesno, messagebox.showwarning, messagebox.showinfo)
        for name, vorher, nachher in zip(("ftplib.FTP", "askyesno", "showwarning", "showinfo"), echt, jetzt):
            self.assertIs(vorher, nachher, "%s blieb nach dem gescheiterten setUp als Attrappe stehen." % name)


class FremdeSchluesselUeberlebenTests(unittest.TestCase):
    """Eine neuere Payload-Fassung bringt Schluessel mit, die wir nicht kennen.

    Am 21.09.2026 an ShadowMountPlus 1.7 gemessen (Release 4102fa7a): Die
    ``config.ini.example`` fuehrt 39 Schluessel, sechs davon kannte das
    Programm nicht - ``api_enabled``, ``nested_pfs_index_cache``,
    ``fan_target_temperature`` und die drei ``auto_remove_*``. Sie sind
    inzwischen in ``_SHADOWMOUNT_DEFAULTS`` nachgetragen.

    Darauf darf man sich aber nicht verlassen: Die naechste Fassung bringt
    wieder neue. Entscheidend ist, dass der Editor sie **durchreicht** -
    ``merge_flat_ini`` laesst Zeilen stehen, die es nicht kennt, und
    kommentiert nur aus, was im Editor-Woerterbuch fehlt.

    Genau das prueft diese Klasse am Verhalten, mit frei erfundenen
    Schluesselnamen. Ein Test gegen die sechs echten haette nach dem
    Nachtragen nichts mehr gemessen.
    """

    #: Namen, die es in keiner Fassung gibt - so misst der Test die
    #: Durchreiche, nicht die Vorgabenliste.
    ERFUNDEN = {
        "zukunft_eine_zahl": "42",
        "zukunft_ein_pfad": "/data/shadowmount/irgendwas",
        "zukunft_ein_wort": "system",
    }

    def _vorlage(self) -> str:
        from PS5ImageConverter_Pro_FINAL_revised import PS5ConverterGUI
        zeilen = ["# Kommentar, der stehen bleiben muss", ""]
        for schluessel, wert in PS5ConverterGUI._SHADOWMOUNT_DEFAULTS.items():
            zeilen.append("%s=%s" % (schluessel, wert))
        zeilen.append("")
        zeilen.append("# Von einer neueren Fassung mitgebracht:")
        for schluessel, wert in self.ERFUNDEN.items():
            zeilen.append("%s=%s" % (schluessel, wert))
        return "\n".join(zeilen) + "\n"

    def test_unbekannte_schluessel_bleiben_aktiv(self):
        """Der Fall, der auf der Konsole Einstellungen kosten wuerde."""
        from ps5_validator.utils.ini_config import (
            fuer_anzeige, fuer_datei, merge_flat_ini, parse_flat_ini_multi)
        from PS5ImageConverter_Pro_FINAL_revised import PS5ConverterGUI

        vorlage = self._vorlage()
        geladen = parse_flat_ini_multi(vorlage)
        for schluessel in self.ERFUNDEN:
            self.assertIn(schluessel, geladen,
                          "Aufbau: %s wurde nicht einmal gelesen" % schluessel)

        # So baut das Fenster seine Tabelle: geladen, Vorgaben fuer Fehlende.
        tabelle = dict(PS5ConverterGUI._SHADOWMOUNT_DEFAULTS)
        tabelle.update(fuer_anzeige(geladen))
        danach = parse_flat_ini_multi(merge_flat_ini(vorlage, fuer_datei(tabelle)))

        verloren = sorted(k for k in geladen if k not in danach)
        self.assertEqual(
            [], verloren,
            "Diese Schluessel sind beim Speichern verschwunden: %s" % verloren)
        for schluessel, wert in self.ERFUNDEN.items():
            self.assertEqual([wert], danach.get(schluessel),
                             "%s hat seinen Wert verloren" % schluessel)

    def test_kommentare_bleiben_stehen(self):
        """Die config.ini der Konsole ist zugleich ihre Dokumentation."""
        from ps5_validator.utils.ini_config import (
            fuer_anzeige, fuer_datei, merge_flat_ini, parse_flat_ini_multi)
        from PS5ImageConverter_Pro_FINAL_revised import PS5ConverterGUI

        vorlage = self._vorlage()
        tabelle = dict(PS5ConverterGUI._SHADOWMOUNT_DEFAULTS)
        tabelle.update(fuer_anzeige(parse_flat_ini_multi(vorlage)))
        neu = merge_flat_ini(vorlage, fuer_datei(tabelle))
        self.assertIn("# Kommentar, der stehen bleiben muss", neu)
        self.assertIn("# Von einer neueren Fassung mitgebracht:", neu)

    def test_die_sechs_aus_1_7_sind_nachgetragen(self):
        """Damit eine fehlende Datei sie auch anbietet.

        Der Editor haette sie ohnehin durchgereicht - aber beim Anlegen einer
        neuen Datei greift allein diese Liste.
        """
        from PS5ImageConverter_Pro_FINAL_revised import PS5ConverterGUI
        vorgaben = PS5ConverterGUI._SHADOWMOUNT_DEFAULTS
        erwartet = {
            "api_enabled": "1",
            "auto_remove_missing_games": "0",
            "auto_remove_games_with_dlc": "0",
            "auto_remove_missing_delay_seconds": "300",
            "nested_pfs_index_cache": "0",
            "fan_target_temperature": "system",
        }
        for schluessel, wert in erwartet.items():
            self.assertEqual(wert, vorgaben.get(schluessel), schluessel)

    def test_api_bind_address_und_port_sind_da(self):
        """Vorher stand ``api_bind_address`` nur im Kommentar, nicht im
        Woerterbuch - der Editor konnte sie also gar nicht anbieten, obwohl
        genau sie die Weboberflaeche von diesem PC aus erreichbar macht.
        """
        from PS5ImageConverter_Pro_FINAL_revised import PS5ConverterGUI
        vorgaben = PS5ConverterGUI._SHADOWMOUNT_DEFAULTS
        self.assertEqual("0.0.0.0", vorgaben.get("api_bind_address"))
        self.assertEqual("10101", vorgaben.get("api_port"))

    def test_web_port_stimmt_mit_dem_katalog_ueberein(self):
        """Zwei unabhaengige Stellen kennen 10101 - sie duerfen nicht
        auseinanderlaufen, sonst zeigt "Weboberflaeche oeffnen" auf den
        falschen Port.
        """
        from PS5ImageConverter_Pro_FINAL_revised import PS5ConverterGUI
        from ps5_validator.utils import konsole_dienste as kd
        self.assertEqual(
            str(kd.dienst("shadowmount").port),
            PS5ConverterGUI._SHADOWMOUNT_DEFAULTS.get("api_port"))

    def test_das_fenster_baut_seine_tabelle_wirklich_so(self):
        """Der Nachbau oben muss dem Fenster entsprechen.

        Geprueft wird der Syntaxbaum von ``_show_remote_ini_editor``: Die
        Tabelle beginnt bei den Vorgaben (``dict(defaults)``) und bekommt
        danach das Geladene darueber (``data.update(loaded)``). Faellt das
        zweite weg, landen Schluessel einer neueren Fassung nicht mehr in der
        Tabelle - und ``merge_flat_ini`` wuerde sie folgerichtig
        auskommentieren, weil sie im Woerterbuch fehlen.
        """
        import ast
        pfad = os.path.join(PROJEKT, "PS5ImageConverter_Pro_FINAL_revised.py")
        with open(pfad, encoding="utf-8") as fh:
            quelle = fh.read()
        methode = next(
            (k for k in ast.walk(ast.parse(quelle))
             if isinstance(k, ast.FunctionDef)
             and k.name == "_show_remote_ini_editor"), None)
        self.assertIsNotNone(methode, "_show_remote_ini_editor heisst anders")

        aus_vorgaben = []
        mit_geladen = []
        for knoten in ast.walk(methode):
            if not isinstance(knoten, ast.Call):
                continue
            # dict(defaults)
            if (isinstance(knoten.func, ast.Name) and knoten.func.id == "dict"
                    and len(knoten.args) == 1
                    and isinstance(knoten.args[0], ast.Name)
                    and knoten.args[0].id == "defaults"):
                aus_vorgaben.append(knoten.lineno)
            # data.update(loaded)
            if (isinstance(knoten.func, ast.Attribute)
                    and knoten.func.attr == "update"
                    and isinstance(knoten.func.value, ast.Name)
                    and knoten.func.value.id == "data"
                    and knoten.args
                    and isinstance(knoten.args[0], ast.Name)
                    and knoten.args[0].id == "loaded"):
                mit_geladen.append(knoten.lineno)

        self.assertTrue(aus_vorgaben,
                        "Die Tabelle beginnt nicht mehr bei dict(defaults)")
        self.assertTrue(
            mit_geladen,
            "Kein data.update(loaded) - dann stehen Schluessel einer neueren "
            "Payload-Fassung nicht in der Tabelle und werden beim Speichern "
            "auskommentiert.")
        self.assertLess(min(aus_vorgaben), min(mit_geladen),
                        "Die Vorgaben ueberschreiben das Geladene")

    def test_fehlende_spiele_werden_nicht_von_selbst_ausgetragen(self):
        """Ein abgezogener USB-Stick ist kein Loeschauftrag.

        1.7 kann fehlende Spiele aus der Systembibliothek entfernen. Ab Werk
        ist das aus, und dabei bleibt es hier: Das Programm legt keine
        Konfiguration an, die auf der Konsole von selbst etwas austraegt.
        """
        from PS5ImageConverter_Pro_FINAL_revised import PS5ConverterGUI
        vorgaben = PS5ConverterGUI._SHADOWMOUNT_DEFAULTS
        self.assertEqual("0", vorgaben.get("auto_remove_missing_games"))
        self.assertEqual("0", vorgaben.get("auto_remove_games_with_dlc"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
