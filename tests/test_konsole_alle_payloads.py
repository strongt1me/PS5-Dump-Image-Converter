# -*- coding: utf-8 -*-
"""Jede Zeile von "Konsole & Payloads" und jeder Knopf 4 bis 8 gegen eine nachgebaute Konsole.

Nutzer 26.12.2026: "Ausgewaehltes starten" meldete bei ShadowMount+, es liege keine Datei im Ordner "helloworld" - sie lag bei.
Und: "ueberpruefe bitte alle Payloads in Konsole & Payload. Es muessen alle funktionieren. [...] der Knopf 1-13 ebenfalls".

Kein Test ging bis dahin den ganzen Weg fuer **alle** Zeilen: Die Attrappen ersetzten das Senden, und dass eine Zeile gar nichts
zu senden hatte, fiel nicht auf. Hier horcht auf 127.0.0.77 ein kleiner ELF-Loader (Port 9021): Er nimmt die Datei wirklich an,
haelt ihre SHA-256 gegen die mitgelieferte und oeffnet danach den Port des Dienstes, zu dem sie gehoert - wie an der PS5. Ins Netz
geht nichts.
"""
from __future__ import annotations

import fnmatch
import hashlib
import re
import socket
import sys
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

PROJEKT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJEKT))

import pruefumgebung                                        # noqa: E402
pruefumgebung.umlenken("konsole_alle_payloads")

import PS5ImageConverter_Pro_FINAL_revised as APP           # noqa: E402
from ps5_validator.utils import konsole_dienste as kd       # noqa: E402
from ps5_validator.utils.i18n import STRINGS, SUPPORTED_LANGUAGES  # noqa: E402

try:
    import tkinter as tk
    _WURZEL = tk._default_root or tk.Tk()
    _WURZEL.withdraw()
    _TK_DA = True
except Exception:  # noqa: BLE001
    _WURZEL = None
    _TK_DA = False

KLASSE = APP.PS5ConverterGUI
ADRESSE = "127.0.0.77"
ORDNER = PROJEKT / "helloworld"
#: Was "Ausgewaehltes starten" sendet: alles ausser dem Plugin (eigener Knopf) und dem zweiten Port des ELF-Loaders.
STARTBAR = [d for d in kd.KATALOG if not d.ist_plugin and kd.startzeile(d) is d]


def _schleife(grenze: float, bis) -> bool:
    """Eine echte Hauptschleife, bis ``bis`` zutrifft - hoechstens ``grenze`` Sekunden."""
    ende = time.monotonic() + grenze
    erreicht = [False]

    def _takt() -> None:
        erreicht[0] = bool(bis())
        if erreicht[0] or time.monotonic() > ende:
            _WURZEL.quit()
        else:
            _WURZEL.after(10, _takt)

    _WURZEL.after(0, _takt)
    _WURZEL.mainloop()
    return erreicht[0]


class Konsole:
    """ELF-Loader auf 9021 und die Ports der Dienste, die er startet."""

    def __init__(self) -> None:
        self.empfangen: "list[tuple[str, int]]" = []      # (SHA-256, Bytes)
        self.offen: "dict[int, socket.socket]" = {}
        self.dateien = {hashlib.sha256(p.read_bytes()).hexdigest(): p.name for p in ORDNER.glob("*.elf")}
        self._horchen(9021, self._laden)

    def _horchen(self, port: int, bedienen) -> None:
        horcher = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        horcher.bind((ADRESSE, port))
        horcher.listen(64)
        self.offen[port] = horcher

        def _annehmen() -> None:
            while True:
                try:
                    verbindung, _ = horcher.accept()
                except OSError:
                    return
                threading.Thread(target=bedienen, args=(verbindung,), daemon=True).start()

        threading.Thread(target=_annehmen, daemon=True).start()

    def _laden(self, verbindung: socket.socket) -> None:
        summe, menge = hashlib.sha256(), 0
        with verbindung:
            verbindung.settimeout(20)
            while True:
                try:
                    stueck = verbindung.recv(1 << 20)
                except OSError:
                    return
                if not stueck:
                    break
                summe.update(stueck)
                menge += len(stueck)
            if not menge:
                return                                     # nur die Frage, ob der Port offen ist
            self.empfangen.append((summe.hexdigest(), menge))
            name = self.dateien.get(summe.hexdigest(), "")
            for eintrag in kd.KATALOG:
                if name and eintrag.port != 9020 and eintrag.port not in self.offen and any(
                        m and fnmatch.fnmatchcase(name, m) for m in (eintrag.payload_muster, eintrag.datei_muster)):
                    self._horchen(eintrag.port, self._dienst)

    @staticmethod
    def _dienst(verbindung: socket.socket) -> None:
        with verbindung:
            verbindung.settimeout(1)
            try:
                if verbindung.getsockname()[1] == 2121:
                    verbindung.sendall(b"220-Version: 1.0 (attrappe)\r\n220 bereit\r\n")
                    verbindung.recv(256)
                    return
                if verbindung.recv(4096):
                    verbindung.sendall(b"HTTP/1.0 200 OK\r\nContent-Type: text/html\r\nContent-Length: 2\r\n\r\nok")
            except OSError:
                pass

    def dienste_beenden(self) -> None:
        for port in [p for p in self.offen if p != 9021]:
            self.offen.pop(port).close()

    def schliessen(self) -> None:
        for horcher in self.offen.values():
            horcher.close()
        self.offen.clear()


class StartzeileTests(unittest.TestCase):
    """Ohne Fenster: Keine Zeile der Tabelle steht ohne Startweg da."""

    def test_jede_zeile_hat_einen_weg(self) -> None:
        for eintrag in kd.KATALOG:
            with self.subTest(dienst=eintrag.schluessel):
                haupt = kd.startzeile(eintrag)
                muster = haupt.payload_muster or haupt.datei_muster
                self.assertTrue(muster, "keine Datei zum Senden und keine andere Zeile, die es tut")
                self.assertTrue(list(ORDNER.glob(muster)), "zu %s liegt nichts bei" % muster)

    def test_nur_der_zweite_loaderport_verweist_auf_eine_andere_zeile(self) -> None:
        self.assertEqual([("elfldr9020", "elfldr9021")],
                         [(d.schluessel, kd.startzeile(d).schluessel) for d in kd.KATALOG if kd.startzeile(d) is not d])
        self.assertIsNone(kd.startzeile(None))

    def test_shadowmount_bleibt_ohne_favorit(self) -> None:
        """Auf Klick ja, von selbst nie - ohne ``payload_muster`` gibt es keinen Stern."""
        eintrag = kd.dienst("shadowmount")
        self.assertEqual("", eintrag.payload_muster)
        self.assertFalse(kd.favorit_moeglich(eintrag))

    def test_der_neue_text_nennt_beide_zeilen(self) -> None:
        for sprache in SUPPORTED_LANGUAGES:
            with self.subTest(sprache=sprache):
                text = STRINGS["dienste.log_andere_zeile"][sprache]
                self.assertIn("{name}", text)
                self.assertIn("{andere}", text)


@unittest.skipUnless(_TK_DA and sys.platform == "win32",
                     "braucht ein Fenster und 127.0.0.77 samt Ports unter 1024 (Windows)")
class AlleZeilenTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls) -> None:
        cls.app = APP.PS5ConverterGUI(_WURZEL)
        cls.app._current_language = "de"
        if getattr(cls.app, "_konsole_tafel", None) is None:
            cls.app._konsole_tafel_bauen()
        cls.konsole = Konsole()
        cls.addClassCleanup(cls.konsole.schliessen)

    def setUp(self) -> None:
        app = self.app
        app._konsole_tafel_ip.set(ADRESSE)
        app._konsole_webdienst_aktiv = ""
        app._konsole_tafel_laeuft = {"aktiv": False}
        self.konsole.dienste_beenden()
        self.konsole.empfangen.clear()
        self.haupt: "list[str]" = []
        self.web = mock.Mock()
        echt = kd.pruefen

        def nur_offene(ip: str, *_a, **_k):
            offen = {s.dienst.schluessel: s for s in echt(
                ip, dienste=tuple(d for d in kd.KATALOG if d.port in self.konsole.offen), mit_version=False)}
            return kd.Uebersicht(ip, [offen.get(d.schluessel) or kd.Stand(d) for d in kd.KATALOG])

        app._konsole_tafel_fuellen(echt(""))
        browser = mock.Mock(side_effect=AssertionError("Browser geoeffnet"))
        self.addCleanup(browser.assert_not_called)
        for ziel, name, ersatz in (
                (app, "_append_to_log", self.haupt.append),
                (app, "_save_setting", lambda k, v: None),
                (app, "_webansicht_oeffnen", self.web),
                (APP.webbrowser, "open", browser),
                # Die Uebersicht danach fragt sonst jedes Mal alle Ports; geschlossene kosten hier wie an der PS5 die volle Zeit.
                (kd, "pruefen", nur_offene)):
            flicken = mock.patch.object(ziel, name, ersatz)
            flicken.start()
            self.addCleanup(flicken.stop)

    def _tafel(self) -> str:
        return "\n".join(self.app._konsole_tafel_zeile(e) for e in self.app._konsole_tafel_puffer)

    def _starten(self, schluessel: str) -> str:
        """Zeile waehlen, "Ausgewaehltes starten" druecken, das Ende abwarten; liefert das Protokoll der Seite."""
        app = self.app
        app._konsole_tafel_puffer.clear()
        app._konsole_tafel_gezeigt = 0
        app._konsole_tafel_tabelle.selection_set(schluessel)
        app._konsole_tafel_auswahl_pruefen()
        with mock.patch.object(APP, "messagebox") as box:
            app._konsole_tafel_start_knopf.invoke()
            self.assertTrue(_schleife(25, lambda: not app._konsole_tafel_laeuft["aktiv"]), "%s: kein Ende" % schluessel)
        self.assertEqual([], box.mock_calls, schluessel)
        # Der Takt der Seite gibt die Knoepfe erst nach dem Ende wieder frei - vorher waere der naechste Druck wirkungslos.
        self.assertTrue(_schleife(5, lambda: str(app._konsole_tafel_start_knopf.cget("state")) == "normal"), schluessel)
        return self._tafel()

    def test_jede_zeile_sendet_ihre_datei_und_meldet_den_dienst(self) -> None:
        """Der Fehler vom 26.12.2026: ShadowMount+ endete mit "keine Datei im Ordner helloworld"."""
        self.assertGreaterEqual(len(STARTBAR), 36)
        for eintrag in STARTBAR:
            with self.subTest(dienst=eintrag.schluessel):
                self.konsole.dienste_beenden()
                self.konsole.empfangen.clear()
                text = self._starten(eintrag.schluessel)
                datei = Path(self.app._konsole_payload_datei(eintrag.payload_muster or eintrag.datei_muster))
                self.assertEqual([(hashlib.sha256(datei.read_bytes()).hexdigest(), datei.stat().st_size)],
                                 self.konsole.empfangen, text)
                self.assertIn(datei.name, text)
                self.assertIn("[OK]", text)
                self.assertIn("Port %d" % eintrag.port, text)
                self.assertNotIn("[FEHLER]", text)
                self.assertNotIn("[WARNUNG]", text)

    def test_laufendes_shadowmount_wird_nicht_noch_einmal_gesendet(self) -> None:
        """Eine zweite Instanz beendet die laufende - und die haelt die Abbilder laufender Spiele."""
        self.konsole._horchen(10101, self.konsole._dienst)
        text = self._starten("shadowmount")
        self.assertEqual([], self.konsole.empfangen)
        self.assertIn("läuft bereits", text)
        self.assertNotIn("[FEHLER]", text)

    def test_bleibt_der_port_von_shadowmount_zu_steht_der_grund_dabei(self) -> None:
        with mock.patch.object(kd, "warten_bis_bereit", return_value=False):
            text = self._starten("shadowmount")
        self.assertEqual(1, len(self.konsole.empfangen))
        self.assertIn("api_bind_address", text)

    def test_der_zweite_loaderport_nennt_die_richtige_zeile(self) -> None:
        text = self._starten("elfldr9020")
        self.assertEqual([], self.konsole.empfangen)
        self.assertIn("ELF-Loader (9021)", text)
        self.assertNotIn("[FEHLER]", text)

    def test_knoepfe_4_bis_8_senden_und_oeffnen_ihre_seite(self) -> None:
        app = self.app
        kennungen = [k for _s, k in KLASSE._KONSOLE_KNOEPFE if k in KLASSE._KONSOLE_AKTIONEN]
        self.assertEqual(["prosperomgr", "coolsyscent", "shadowmount", "smplusgui", "bfpilot"], kennungen)
        for kennung in kennungen:
            for lief in (False, True):                     # erst senden, dann nur noch oeffnen
                with self.subTest(kennung=kennung, lief=lief):
                    if not lief:
                        self.konsole.dienste_beenden()
                    self.konsole.empfangen.clear()
                    self.web.reset_mock()
                    eintrag = kd.dienst(KLASSE._KONSOLE_WEBDIENSTE[kennung][0])
                    getattr(app, KLASSE._KONSOLE_AKTIONEN[kennung])()
                    self.assertTrue(_schleife(25, lambda: self.web.called and not app._konsole_webdienst_aktiv),
                                    "".join(self.haupt))
                    self.web.assert_called_once_with("http://%s:%d/" % (ADRESSE, eintrag.port), eintrag.name_schluessel,
                                                     "uebersicht")
                    self.assertEqual(0 if lief else 1, len(self.konsole.empfangen))
                    self.assertNotIn("[FEHLER]", "".join(self.haupt))

    def test_seite_mit_freigabe_im_payload_nennt_den_schalter(self) -> None:
        """An der Konsole gemessen (26.12.2026): ps5upload lief, seine Seite blieb am PC leer - ohne ein Wort warum."""
        app = self.app
        mit = {d.schluessel for d in kd.KATALOG if d.web_freigabe}
        self.assertEqual({"upload", "diskspace"}, mit)
        for schluessel in ("upload", "diskspace", "webfm"):
            with self.subTest(dienst=schluessel):
                app._konsole_tafel_puffer.clear()
                app._konsole_tafel_gezeigt = 0
                app._konsole_tafel_tabelle.selection_set(schluessel)
                app._konsole_tafel_web()
                schalter = kd.dienst(schluessel).web_freigabe
                self.assertEqual(bool(schalter), "Bleibt die Seite am PC leer" in self._tafel())
                self.assertIn(schalter, self._tafel())

    def test_fremd_belegter_port_nennt_nicht_immer_zftpd(self) -> None:
        """Bis zum 26.12.2026 stand dort bei Home Hider, SMPlusGui und PS5 Cleanup "zftpd"."""
        app = self.app
        betroffen = [d.schluessel for d in kd.KATALOG if d.fremde_seite and d.payload_muster]
        self.assertIn("homehider", betroffen)
        self.assertIn("webfm", betroffen)
        for schluessel in betroffen:
            with self.subTest(dienst=schluessel):
                gemeldet: list = []
                with mock.patch.object(APP.konsole_dienste, "port_gehoert_fremdem", return_value=True), \
                        mock.patch.object(app, "_konsole_dienst_antwortet", return_value=False), \
                        mock.patch.object(app, "_send_payload_to_ps5", side_effect=AssertionError("gesendet")) as senden:
                    self.assertFalse(app._konsole_dienst_starten(
                        schluessel, ADRESSE, melden=lambda k, **w: gemeldet.append((k, w))))
                senden.assert_not_called()
                self.assertEqual(1, len(gemeldet))
                text = app._t(gemeldet[0][0], **{k: str(v) for k, v in gemeldet[0][1].items()})
                self.assertEqual(schluessel == "webfm", "zftpd" in text)
                self.assertIn(str(kd.dienst(schluessel).port), text)

    def test_langsame_payloads_bekommen_genug_zeit(self) -> None:
        """An der Konsole gemessen (26.12.2026), jeweils der erste Start mit Anmelden der Kachel; pspatch: nach 16 s noch zu."""
        for schluessel, gemessen in (("websrv", 13.2), ("pspatch", 16.0), ("ps4mount", 14.5), ("patchdl", 13.2),
                                      ("diskspace", 12.7), ("ps5cleanup", 15.1)):
            self.assertGreaterEqual(4 * kd.dienst(schluessel).anlaufzeit, 2 * gemessen, schluessel)

    def test_weboberflaeche_oeffnen_kennt_jede_seite(self) -> None:
        app = self.app
        for eintrag in kd.KATALOG:
            with self.subTest(dienst=eintrag.schluessel):
                self.web.reset_mock()
                app._konsole_tafel_tabelle.selection_set(eintrag.schluessel)
                with mock.patch.object(APP, "messagebox") as box:
                    app._konsole_tafel_web()
                if eintrag.web:
                    self.web.assert_called_once_with("http://%s:%d%s" % (ADRESSE, eintrag.web_port or eintrag.port, eintrag.web),
                                                     eintrag.name_schluessel, "uebersicht")
                    box.showinfo.assert_not_called()
                else:
                    self.web.assert_not_called()
                    box.showinfo.assert_called_once()


@unittest.skipUnless(_TK_DA, "braucht ein Fenster")
class ZeitgeberTests(unittest.TestCase):
    """Ein geschlossenes Fenster hinterlaesst keinen Zeitgeber - er traefe sonst spaeter eine fremde Funktion."""

    @staticmethod
    def _offen() -> "set[str]":
        return set(_WURZEL.tk.splitlist(_WURZEL.tk.call("after", "info")))

    def test_vor_der_zeit_geschlossen(self) -> None:
        app = APP.PS5ConverterGUI(_WURZEL)
        vorher = self._offen()
        fenster = app._build_modern_toplevel("Pruefung", 460, 210, resizable=False)      # wie das Hinweisfenster der Knoepfe 4 bis 8
        self.assertGreaterEqual(len(self._offen() - vorher), 2, "die zwei Anlaeufe fehlen - der Test misst nichts")
        fenster.destroy()
        self.assertEqual(set(), self._offen() - vorher)

    def test_ein_geschlossenes_kind_bricht_nichts_ab(self) -> None:
        gerufen: "list[int]" = []
        fenster = tk.Toplevel(_WURZEL)
        fenster.withdraw()
        kind = tk.Frame(fenster)
        KLASSE._fenster_spaeter(fenster, 30, lambda: gerufen.append(1))
        kind.destroy()
        self.assertTrue(_schleife(5, lambda: bool(gerufen)))
        fenster.destroy()

    def test_kein_fenster_nutzt_after_mit_lambda_direkt(self) -> None:
        """Waechter: kurze Zeitgeber auf ``win``/``popup`` gehen ueber ``_fenster_spaeter``."""
        quelle = (PROJEKT / "PS5ImageConverter_Pro_FINAL_revised.py").read_text(encoding="utf-8")
        treffer = [z.strip() for z in quelle.splitlines()
                   if re.search(r"\b(win|popup|_popup)\.after\((\d{1,3}|verzoegerung), lambda", z)]
        self.assertEqual([], treffer)


if __name__ == "__main__":
    unittest.main()
