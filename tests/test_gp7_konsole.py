# -*- coding: utf-8 -*-
"""Behobene Befunde der Gesamtpruefung vom 28.12.2026 - Konsole, FTP und Y2JB Updater.

* B1  Eine halb angekommene Datei ersetzt nicht die Sicherung am PC und gilt nicht als "Fertig"
* B2  Y2JB Updater: Nach einem Abriss bleibt die gute Datei, die halbe laesst sich nicht hochladen
* B3  Ein verlorenes Paket bei der Abfrage schickt kein zweites Payload an einen laufenden Dienst (Knoepfe 4-8, Orbit Play)
* B4  Reisst die Verbindung ab, steht der Verbindungsfehler da - nicht "OnionHEN fehlt", "kein USB" oder "kein Ablageort"
* B5  Y2JB Updater: "Fassungen laden" startet keinen zweiten Download derselben Datei
* E3  Y2JB Updater: Eine Datei mit falscher Pruefsumme kommt nie unter ihren endgueltigen Namen

Kein Test spricht mit einer Konsole oder dem Internet: FTP, Dienste und Freigaben sind Attrappen.
"""
from __future__ import annotations

import contextlib
import ftplib
import hashlib
import json
import os
import re
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

PROJEKT = Path(__file__).resolve().parent.parent
TESTS = Path(__file__).resolve().parent
for _ordner in (str(TESTS), str(PROJEKT)):
    if _ordner not in sys.path:
        sys.path.insert(0, _ordner)

import pruefumgebung                                        # noqa: E402
pruefumgebung.umlenken("gp7_konsole")

import PS5ImageConverter_Pro_FINAL_revised as APP           # noqa: E402
from ps5_validator.utils import konsole_dienste as kd        # noqa: E402
from ps5_validator.utils import orbit_play                   # noqa: E402
from ps5_validator.utils import werkzeug_updates as wu       # noqa: E402
from ps5_validator.utils import y2jb_updater as yu           # noqa: E402
from test_werkzeug_updates import FakeNetz, inhalt          # noqa: E402

try:
    import tkinter as tk
    from tkinter import ttk
    _WURZEL = tk._default_root or tk.Tk()
    _WURZEL.withdraw()
    _TK_DA = True
except Exception:  # noqa: BLE001
    _WURZEL = None
    _TK_DA = False

HOST = "192.0.2.7"
KLASSE = APP.PS5ConverterGUI


def _schleife_bis(bedingung, grenze: float = 10.0) -> bool:
    """Eine echte Hauptschleife, bis ``bedingung`` gilt - nur so kommen die Rueckrufe der Faeden an."""
    ende = time.monotonic() + grenze

    def _takt() -> None:
        if bedingung() or time.monotonic() > ende:
            _WURZEL.quit()
        else:
            _WURZEL.after(10, _takt)

    _WURZEL.after(0, _takt)
    _WURZEL.mainloop()
    return bool(bedingung())


def _suchen(widget, klasse) -> list:
    gefunden = [widget] if isinstance(widget, klasse) else []
    for kind in widget.winfo_children():
        gefunden += _suchen(kind, klasse)
    return gefunden


class _Ftp:
    """Ein FTP-Server der Konsole. ``stoerung``: Befehl (oder "BEFEHL pfad") -> Ausnahme.

    Wie ``ftplib``: Eine Absage ist ``error_perm`` (550), eine abgerissene Leitung ``EOFError`` oder ``OSError``.
    """

    def __init__(self, ordner=(), dateien=None, stoerung=None, liefert=None) -> None:
        self.ordner = {"/", *ordner}
        self.dateien = dict(dateien or {})
        self.stoerung = dict(stoerung or {})
        self.liefert = liefert                              # so viele Bytes kommen bei RETR an (None = alle)
        self.gesendet: list[str] = []
        self.wo = "/"

    def _befehl(self, name: str, pfad: str = "") -> None:
        panne = self.stoerung.get("%s %s" % (name, pfad)) or self.stoerung.get(name)
        if panne is not None:
            raise panne

    def pwd(self) -> str:
        self._befehl("PWD")
        return self.wo

    def cwd(self, pfad: str) -> str:
        self._befehl("CWD", pfad)
        if pfad not in self.ordner:
            raise ftplib.error_perm("550 No such file or directory")
        self.wo = pfad
        return "250 ok"

    def mkd(self, pfad: str) -> str:
        self.ordner.add(pfad)
        return pfad

    def size(self, pfad: str) -> int:
        self._befehl("SIZE", pfad)
        if pfad not in self.dateien:
            raise ftplib.error_perm("550 No such file")
        return len(self.dateien[pfad])

    def voidcmd(self, _befehl: str) -> str:
        return "200 ok"

    def retrlines(self, befehl: str, rueckruf) -> str:
        self._befehl(befehl.split(" ", 1)[0])
        for name in sorted(o.rsplit("/", 1)[1] for o in self.ordner if o != "/" and (o.rsplit("/", 1)[0] or "/") == self.wo):
            rueckruf("drwxrwxrwx 1 0 0 32768 Jan  1  2000 " + name)
        return "226 ok"

    def retrbinary(self, befehl: str, rueckruf, blocksize: int = 8192) -> str:
        roh = self.dateien[befehl.split(" ", 1)[1]][:self.liefert]
        for anfang in range(0, len(roh), blocksize):
            rueckruf(roh[anfang:anfang + blocksize])
        return "226 Transfer complete"                       # auch dann, wenn die Haelfte fehlt

    def storbinary(self, befehl: str, datei, blocksize: int = 8192, **_kw) -> str:
        pfad = befehl.split(" ", 1)[1]
        self.gesendet.append(pfad)
        self.dateien[pfad] = datei.read()
        return "226 ok"

    def rename(self, alt: str, neu: str) -> str:
        self.dateien[neu] = self.dateien.pop(alt)
        return "250 ok"

    def delete(self, pfad: str) -> str:
        self.dateien.pop(pfad, None)
        return "250 ok"

    def quit(self) -> str:
        return "221 bye"

    def close(self) -> None:
        pass


#: Was ``ftplib`` wirft, wenn die Leitung weg ist: Gegenseite zu, Netz weg, Dienst beendet sich.
def _abrisse() -> list:
    return [EOFError(), ConnectionResetError(10054, "Verbindung zurueckgesetzt"), ftplib.error_temp("421 Service not available")]


@unittest.skipUnless(_TK_DA, "ohne Anzeige kein Fenster")
class _MitProgramm(unittest.TestCase):

    @classmethod
    def setUpClass(cls) -> None:
        cls.app = KLASSE(_WURZEL)
        cls.app._current_language = "de"

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory(prefix="gp7_kon_", ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.ordner = tmp.name
        self.meldungen: list[tuple[str, str]] = []
        for name in ("showinfo", "showwarning", "showerror"):
            self._ersetzen(APP.messagebox, name, lambda _titel, text="", _n=name, **_k: self.meldungen.append((_n, str(text))))
        self.protokoll: list[str] = []
        self._ersetzen(self.app, "_append_to_log", lambda text, *_a, **_k: self.protokoll.append(str(text)))
        self._ersetzen(self.app, "_bibliothek_ps5_adresse", lambda: HOST)

    def _ersetzen(self, ziel, name: str, ersatz) -> None:
        flicken = mock.patch.object(ziel, name, ersatz)
        flicken.start()
        self.addCleanup(flicken.stop)

    def _verbindung(self, ftp: "_Ftp") -> None:
        self._ersetzen(self.app, "_ampr_ftp_connect", lambda *_a, **_k: ftp)

    def _datei(self, name: str, daten: bytes) -> str:
        pfad = os.path.join(self.ordner, name)
        Path(pfad).write_bytes(daten)
        return pfad


# ---------------------------------------------------------------------------
# B1: Einzeldatei von der PS5 holen
# ---------------------------------------------------------------------------
class EinzeldateiHolenTests(_MitProgramm):
    FERN = "/mnt/usb0/Spiel.ffpfsc"
    GUT = bytes(range(256)) * 64

    def _holen(self, liefert) -> str:
        """Laesst die Bibliothek ``FERN`` ueber eine vorhandene Sicherung holen; der Server quittiert immer mit 226."""
        self._verbindung(_Ftp(dateien={self.FERN: self.GUT}, liefert=liefert))
        ziel = self._datei("Spiel.ffpfsc", b"ALTE SICHERUNG")
        self.app._bibliothek_uebertragen(_WURZEL, richtung="runter", oertlich=ziel, entfernt=self.FERN, groesse=len(self.GUT))
        self.assertTrue(_schleife_bis(lambda: bool(self.meldungen)), "Es kam kein Ergebnis.")
        return ziel

    def test_eine_halbe_datei_ersetzt_die_sicherung_nicht(self) -> None:
        ziel = self._holen(liefert=len(self.GUT) // 2)
        self.assertEqual(["showwarning"], [art for art, _text in self.meldungen], self.meldungen)
        self.assertEqual(b"ALTE SICHERUNG", Path(ziel).read_bytes(), "Die halbe Datei liegt an der Stelle der Sicherung.")
        self.assertEqual(["Spiel.ffpfsc"], os.listdir(self.ordner), "ein halber Rest blieb liegen")
        self.assertIn(str(len(self.GUT)), re.sub(r"[ .,]", "", self.meldungen[0][1]), "Die Meldung nennt die erwartete Groesse nicht.")

    def test_eine_vollstaendige_datei_ersetzt_sie(self) -> None:
        ziel = self._holen(liefert=None)
        self.assertEqual(["showinfo"], [art for art, _text in self.meldungen], self.meldungen)
        self.assertEqual(self.GUT, Path(ziel).read_bytes())


# ---------------------------------------------------------------------------
# B4: "gibt es nicht" oder "Leitung weg"?
# ---------------------------------------------------------------------------
class PluginTests(_MitProgramm):
    """"Plugin auf die PS5 legen" (OnionHEN)."""

    def setUp(self) -> None:
        super().setUp()
        if getattr(self.app, "_konsole_tafel", None) is None:
            self.app._konsole_tafel_bauen()
        self.eintrag = next(d for d in kd.KATALOG if d.ist_plugin)
        self.app._konsole_tafel_laeuft = {"aktiv": False}
        self.zeilen: list[tuple[str, dict]] = []
        self._ersetzen(self.app, "_konsole_tafel_plugin", lambda: self.eintrag)
        self._ersetzen(self.app, "_konsole_tafel_adresse", lambda *_a, **_k: HOST)
        self._ersetzen(self.app, "_konsole_payload_datei", lambda _muster: self._datei("plugin.elf", b"\x7fELF" * 50))
        self._ersetzen(self.app, "_ps5_port_open", lambda *_a, **_k: True)
        self._ersetzen(self.app, "_konsole_tafel_melden", lambda schluessel, **w: self.zeilen.append((schluessel, w)))
        ordner = self.eintrag.plugin_pfad.rsplit("/", 1)[0]
        self.wirt = ordner.rsplit("/", 1)[0]
        self.da = ("/data", self.wirt, ordner)

    def _ablegen(self, ftp: "_Ftp") -> list[str]:
        self.zeilen.clear()
        self._verbindung(ftp)
        self.app._konsole_tafel_plugin_ablegen()
        self.assertTrue(_schleife_bis(lambda: not self.app._konsole_tafel_laeuft["aktiv"]))
        return [schluessel for schluessel, _werte in self.zeilen]

    def test_ein_abriss_heisst_nicht_onionhen_fehlt(self) -> None:
        for panne in _abrisse():
            with self.subTest(panne=type(panne).__name__):
                ftp = _Ftp(self.da, stoerung={"CWD " + self.wirt: panne})
                schluessel = self._ablegen(ftp)
                self.assertNotIn("dienste.log_plugin_kein_wirt", schluessel)
                self.assertIn("log.fehler_zeile", schluessel, "Der Grund steht nirgends.")
                self.assertEqual([], ftp.gesendet)

    def test_eine_absage_heisst_weiter_onionhen_fehlt(self) -> None:
        ftp = _Ftp(("/data",))
        self.assertIn("dienste.log_plugin_kein_wirt", self._ablegen(ftp))
        self.assertEqual([], ftp.gesendet)

    def test_ohne_stoerung_wird_abgelegt(self) -> None:
        ftp = _Ftp(self.da[:2])                              # der Ordner fuer Plugins fehlt noch und wird angelegt
        self.assertIn("dienste.log_plugin_fertig", self._ablegen(ftp))
        self.assertEqual(200, len(ftp.dateien[self.eintrag.plugin_pfad]))


class UsbAblageTests(_MitProgramm):
    """klogsrv auf einen USB-Datentraeger der Konsole legen."""

    def _ablegen(self, ftp: "_Ftp") -> None:
        self.meldungen.clear()
        self._verbindung(ftp)
        with mock.patch.object(self.app, "_im_hauptfaden", lambda funktion, *a, **k: funktion(*a, **k)), \
                mock.patch.object(APP.messagebox, "askyesno", return_value=True):
            self.app._klog_auf_usb_ablegen(HOST, self._datei("klogsrv.elf", b"\x7fELF"))

    def test_ein_abriss_heisst_nicht_kein_datentraeger(self) -> None:
        kein_usb = self.app._t("klog.usb.none_found", pfad=self.app._PS5_USB_WURZEL)
        for panne in _abrisse():
            with self.subTest(panne=type(panne).__name__):
                self._ablegen(_Ftp(("/mnt", "/mnt/usb0"), stoerung={"LIST": panne}))
                self.assertNotIn(kein_usb, [text for _art, text in self.meldungen])
                self.assertEqual(["showerror"], [art for art, _text in self.meldungen])

    def test_kein_datentraeger_heisst_weiter_so(self) -> None:
        self._ablegen(_Ftp(("/mnt",)))
        self.assertEqual([("showwarning", self.app._t("klog.usb.none_found", pfad=self.app._PS5_USB_WURZEL))], self.meldungen)

    def test_steckt_einer_wird_abgelegt(self) -> None:
        ftp = _Ftp(("/mnt", "/mnt/usb0"))
        ftp.nlst = lambda _ordner: []                       # kein Autoloader auf dem Stick
        self._ablegen(ftp)
        self.assertIn("/mnt/usb0/klogsrv.elf", ftp.dateien)

    AUTOLOAD = "/mnt/usb0/ps5_autoloader/autoload.txt"

    def _mit_autoloader(self, inhalt: bytes, liefert=None) -> "_Ftp":
        ftp = _Ftp(("/mnt", "/mnt/usb0", "/mnt/usb0/ps5_autoloader"), dateien={self.AUTOLOAD: inhalt}, liefert=liefert)
        ftp.nlst = lambda ordner: [ordner + "/autoload.txt"]
        self._ablegen(ftp)
        return ftp

    def test_zeilen_mit_ansi_umlauten_bleiben_byte_fuer_byte(self) -> None:
        ftp = self._mit_autoloader(b"L\xfcfter.elf\n")
        self.assertEqual(b"L\xfcfter.elf\n!2000\nklogsrv.elf\n", ftp.dateien[self.AUTOLOAD])

    def test_eine_halb_gelieferte_liste_wird_nicht_gekuerzt_zurueckgeschrieben(self) -> None:
        voll = b"etaHEN.bin\n!2000\nkstuff.elf\n!2000\nftpsrv.elf\n"
        ftp = self._mit_autoloader(voll, liefert=len(voll) // 2)
        self.assertEqual(voll, ftp.dateien[self.AUTOLOAD])
        self.assertEqual(["showerror"], [art for art, _text in self.meldungen])

    def test_eine_halbe_config_ini_gilt_nicht_als_gelesen(self) -> None:
        pfad, voll = "/data/shadowmount/config.ini", b"debug=1\nscanpath=/data/homebrew\nscanpath=/mnt/usb0\n"
        self.assertEqual(voll.decode(), self.app._sm_datei_lesen(_Ftp(dateien={pfad: voll}), pfad))
        with self.assertRaises(APP.konsole_ftp.FtpFehler) as ctx:
            self.app._sm_datei_lesen(_Ftp(dateien={pfad: voll}, liefert=20), pfad)
        self.assertEqual("unvollstaendig", ctx.exception.art)
        ohne_size = _Ftp(dateien={pfad: voll}, stoerung={"SIZE": ftplib.error_perm("502 nicht eingebaut")})
        self.assertEqual(voll.decode(), self.app._sm_datei_lesen(ohne_size, pfad), "Ohne SIZE gilt das Gelesene wie bisher.")


class AblageorteTests(_MitProgramm):
    """"Kopieren" der Bibliothek sucht erst die Ablageorte der Konsole."""

    def _hochladen(self, ftp: "_Ftp") -> list:
        self.meldungen.clear()
        self._verbindung(ftp)
        gewaehlt: list = []
        eintrag = {"path": self._datei("Neu.ffpfsc", b"x" * 100)}
        with mock.patch.object(self.app, "_bibliothek_ziel_waehlen", side_effect=lambda _f, ziele: gewaehlt.append(ziele) or ""):
            self.app._bibliothek_hochladen(_WURZEL, eintrag)
            self.assertTrue(_schleife_bis(lambda: bool(self.meldungen or gewaehlt)), "Es kam keine Antwort.")
        return gewaehlt

    def test_ein_abriss_heisst_nicht_kein_ablageort(self) -> None:
        orte = ("/mnt", "/mnt/usb0", "/mnt/usb0/homebrew", "/data", "/data/homebrew")
        for befehl in ("PWD", "CWD"):
            for panne in _abrisse():
                with self.subTest(befehl=befehl, panne=type(panne).__name__):
                    self.assertEqual([], self._hochladen(_Ftp(orte, stoerung={befehl: panne})))
                    self.assertEqual(["showerror"], [art for art, _text in self.meldungen])
                    self.assertNotEqual(self.app._t("library.upload_kein_ziel"), self.meldungen[0][1])
                    self.assertIn(HOST, self.meldungen[0][1], "Die Meldung nennt die Verbindung nicht.")

    def test_ohne_ablageort_bleibt_die_bisherige_meldung(self) -> None:
        self._hochladen(_Ftp(("/mnt",)))
        self.assertEqual([("showerror", self.app._t("library.upload_kein_ziel"))], self.meldungen)

    def test_vorhandene_ablageorte_stehen_zur_wahl(self) -> None:
        self.assertEqual([["/data/homebrew"]], self._hochladen(_Ftp(("/data", "/data/homebrew"))))


# ---------------------------------------------------------------------------
# B3: kein zweites Payload an einen laufenden Dienst
# ---------------------------------------------------------------------------
class NurWennAusTests(_MitProgramm):

    def setUp(self) -> None:
        super().setUp()
        if getattr(self.app, "_konsole_tafel", None) is None:
            self.app._konsole_tafel_bauen()
        self.app._konsole_tafel_laeuft = {"aktiv": False}
        self.app._konsole_webdienst_aktiv = ""
        self.addCleanup(setattr, self.app, "_konsole_webdienst_aktiv", "")
        self.gesendet: list = []
        self.geoeffnet: list = []
        self._ersetzen(self.app, "_konsole_tafel_adresse", lambda *_a, **_k: HOST)
        self._ersetzen(self.app, "_konsole_payload_datei", lambda _muster: self._datei("dienst.elf", b"\x7fELF"))
        self._ersetzen(self.app, "_send_payload_to_ps5", self._senden)
        self._ersetzen(self.app, "_webansicht_oeffnen", lambda adresse, *_a, **_k: self.geoeffnet.append(adresse))
        self._ersetzen(self.app, "_konsole_webdienst_hinweis_zeigen", lambda *_a: None)
        self._ersetzen(kd, "port_gehoert_fremdem", lambda *_a, **_k: False)
        self._ersetzen(kd, "warten_bis_bereit", lambda *_a, **_k: True)

    def _senden(self, _ip, pfad, *_a, **_k):
        self.gesendet.append(os.path.basename(pfad))
        return True, "1 KB"

    @contextlib.contextmanager
    def _konsole(self, dienst: str, laeuft: bool):
        """Die Uebersicht verliert das Paket des Dienstes ("laeuft nicht"); wer ihn gezielt fragt, bekommt die Wahrheit."""
        uebersicht = mock.Mock()
        uebersicht.laeuft.side_effect = lambda schluessel: schluessel != dienst
        with mock.patch.object(kd, "pruefen", return_value=uebersicht), \
                mock.patch.object(kd, "dienst_pruefen", side_effect=lambda _ip, eintrag, *_a, **_k: (
                    laeuft or eintrag.schluessel != dienst, False)):
            yield

    def _knopf(self, kennung: str, laeuft: bool) -> None:
        self.gesendet.clear()
        self.geoeffnet.clear()
        with self._konsole(KLASSE._KONSOLE_WEBDIENSTE[kennung][0], laeuft):
            self.app._konsole_webdienst_oeffnen(kennung)
            self.assertTrue(_schleife_bis(lambda: not self.app._konsole_webdienst_aktiv))
            _schleife_bis(lambda: False, 0.05)

    def test_an_einen_laufenden_dienst_geht_kein_zweites_payload(self) -> None:
        for kennung in KLASSE._KONSOLE_WEBDIENSTE:
            with self.subTest(kennung=kennung):
                self._knopf(kennung, laeuft=True)
                self.assertEqual([], self.gesendet, "Der laufende Dienst bekam sein Payload noch einmal.")
                self.assertEqual(1, len(self.geoeffnet), "Die Weboberflaeche geht trotzdem auf.")

    def test_ein_dienst_der_nicht_laeuft_wird_gestartet(self) -> None:
        self._knopf("shadowmount", laeuft=False)
        self.assertEqual(["dienst.elf"], self.gesendet)
        self.assertEqual(1, len(self.geoeffnet))

    def _orbit(self, laeuft: bool) -> list:
        """Druckt "Senden" auf der Seite Orbit Play; liefert die Texte der Seite danach."""
        self.gesendet.clear()
        self.app._ansicht_setzen("konsole")
        self.app._konsole_seite_setzen("orbitplay")
        self.addCleanup(self.app._konsole_seite_setzen, "uebersicht")
        self.app._konsole_ip_var().set(HOST)
        _WURZEL.update()
        seite = self.app._konsole_orbit
        knopf = next(k for k in _suchen(seite, APP.RoundedButton) if str(k.cget("text")) == self.app._t("orbitplay.btn_senden"))
        with self._konsole(orbit_play.DIENST, laeuft), mock.patch.object(self.app, "_konsole_ftp_bereit", return_value=False):
            knopf._command()
            self.assertTrue(_schleife_bis(lambda: not self.app._konsole_webdienst_aktiv))
            _schleife_bis(lambda: False, 0.05)
        return [str(k.cget("text")) for k in _suchen(seite, tk.Label)]

    def test_orbit_play_schickt_dem_laufenden_helfer_nichts(self) -> None:
        texte = self._orbit(laeuft=True)
        self.assertEqual([], self.gesendet)
        self.assertIn(self.app._t("orbitplay.status_lief_schon"), texte)
        self.assertEqual([], self.meldungen, "Der Hinweis nach dem Senden gilt nur, wenn gesendet wurde.")

    def test_orbit_play_sendet_wenn_der_helfer_fehlt(self) -> None:
        texte = self._orbit(laeuft=False)
        self.assertEqual(["dienst.elf"], self.gesendet)
        self.assertIn(self.app._t("orbitplay.status_gesendet"), texte)
        self.assertEqual(["showinfo"], [art for art, _text in self.meldungen])


# ---------------------------------------------------------------------------
# B2, B5, E3: der Y2JB Updater
# ---------------------------------------------------------------------------
class _Netz(FakeNetz):
    """Freigaben wie am echten Repo; ``panne`` bestimmt, was beim Herunterladen schiefgeht."""

    def __init__(self, panne: str = "", ohne_summe: bool = False) -> None:
        super().__init__(releases={yu.QUELLE: [("v1.0.2-254c85f", False, "2026-10-14", ["download0.dat", "y2jb_update.zip"])]})
        self.panne, self.ohne_summe = panne, ohne_summe
        self.halt = threading.Event()
        self.halt.set()

    def abfragen(self, quelle, etag="", anzahl=wu.FREIGABEN_JE_QUELLE):
        antwort = super().abfragen(quelle, etag, anzahl)
        if self.ohne_summe:
            daten = json.loads(antwort.text)
            for freigabe in daten:
                for anhang in freigabe["assets"]:
                    anhang["digest"] = ""
            antwort = antwort._replace(text=json.dumps(daten))
        return antwort

    def laden(self, adresse, pfad, fortschritt=None, abbruch=None, grenze=None):
        self.geladen.append(adresse)
        self.halt.wait(10)
        daten = inhalt(adresse.rsplit("/", 1)[-1])
        if self.panne == "falscher_inhalt":
            daten = daten[:-1] + b"X"
        elif self.panne:
            daten = daten[:len(daten) // 2]
        Path(pfad).write_bytes(daten)
        if self.panne == "abriss":
            raise ConnectionResetError(10054, "Verbindung zurueckgesetzt")
        return len(daten), hashlib.sha256(daten).hexdigest()


class Y2jbTests(_MitProgramm):
    #: Karte -> (Datei auf GitHub, Knopf zum Hochladen)
    KARTEN = {0: ("download0.dat", "y2jbupdater.btn_upload"), 1: ("y2jb_update.zip", "y2jbupdater.btn_upload_autoloader")}

    def setUp(self) -> None:
        super().setUp()
        # Die Seite neu bauen: Sie merkt sich Datei und Fassungsliste des vorigen Tests.
        alt = getattr(self.app, "_konsole_y2jb", None)
        if alt is not None:
            self.app._konsole_seite_setzen("uebersicht")
            alt.destroy()
            self.app._konsole_y2jb = None
        self.app._ansicht_setzen("konsole")
        self.app._konsole_seite_setzen("y2jbupdater")
        self.addCleanup(self.app._konsole_seite_setzen, "uebersicht")
        _WURZEL.update()
        self.seite = self.app._konsole_y2jb
        self._ersetzen(self.app, "_updates_payload_ordner", lambda *_a, **_k: self.ordner)
        self._ersetzen(self.app, "_get_runtime_temp_dir", lambda *_a, **_k: self.ordner)

    def _knopf(self, text: str, index: int = 0):
        return [k for k in _suchen(self.seite, APP.RoundedButton) if str(k.cget("text")) == text][index]

    def _druecken(self, knopf, netz) -> None:
        with mock.patch.object(wu, "Netz", lambda: netz):
            knopf._command()
            self.assertTrue(_schleife_bis(lambda: self._frei(knopf)), "Der Knopf blieb gesperrt.")

    @staticmethod
    def _frei(knopf) -> bool:
        return str(knopf.cget("state")) == "normal"

    def _feld(self, karte: int) -> str:
        """Was die Karte als Datei zum Hochladen fuehrt."""
        felder = [e for e in _suchen(self.seite, ttk.Entry)
                  if type(e) is ttk.Entry and str(e.cget("state")) == "readonly" and str(e.cget("textvariable"))]
        self.assertEqual(2, len(felder))
        return str(_WURZEL.getvar(str(felder[karte].cget("textvariable"))))

    def _laden(self, karte: int, panne: str = "", ohne_summe: bool = False) -> None:
        """Druckt "Herunterladen" und vergewissert sich, dass wirklich geladen wurde."""
        netz = _Netz(panne, ohne_summe)
        self._druecken(self._knopf("Herunterladen", karte), netz)
        self.assertEqual(1, len(netz.geladen), "Der Knopf hat nichts geladen.")

    def _dateien(self) -> dict:
        return {p.name: p.read_bytes() for p in Path(self.ordner).rglob("*") if p.is_file()}

    def test_nach_einem_fehlschlag_bleibt_die_gute_datei(self) -> None:
        for karte, (name, _hochladen) in self.KARTEN.items():
            for panne, ohne_summe in (("abriss", False), ("halb", True), ("falscher_inhalt", False)):
                with self.subTest(datei=name, panne=panne):
                    self._druecken(self._knopf("Fassungen laden", karte), _Netz(ohne_summe=ohne_summe))
                    self._laden(karte, ohne_summe=ohne_summe)
                    vorher, feld = self._dateien(), self._feld(karte)
                    self.assertEqual(inhalt(name), Path(feld).read_bytes(), "Vorbedingung: eine gute Datei liegt bereit.")
                    self._laden(karte, panne, ohne_summe)
                    self.assertEqual(vorher, self._dateien(), "Die gute Datei wurde ersetzt, oder ein Rest blieb liegen.")
                    if self._feld(karte):
                        self.assertEqual(inhalt(name), Path(self._feld(karte)).read_bytes(),
                                         "Die Karte fuehrt eine unbrauchbare Datei zum Hochladen.")

    def test_eine_falsche_pruefsumme_kommt_nie_unter_den_endnamen(self) -> None:
        """Ohne fruehere Datei: Es darf auch keine kaputte Datei neu entstehen."""
        for karte, (name, _hochladen) in self.KARTEN.items():
            for panne, ohne_summe in (("falscher_inhalt", False), ("abriss", False), ("halb", True)):
                with self.subTest(datei=name, panne=panne):
                    self._druecken(self._knopf("Fassungen laden", karte), _Netz(ohne_summe=ohne_summe))
                    self._laden(karte, panne, ohne_summe)
                    self.assertEqual({}, self._dateien())

    def test_nach_einem_fehlschlag_wird_nichts_halbes_hochgeladen(self) -> None:
        """Der Weg des Anwenders bis zum Ende: Abriss, danach trotzdem "Hochladen"."""
        for karte, (name, hochladen) in self.KARTEN.items():
            with self.subTest(datei=name):
                self._druecken(self._knopf("Fassungen laden", karte), _Netz())
                self._laden(karte)
                self._laden(karte, "abriss")
                gesendet: list = []
                self.app._konsole_ip_var().set(HOST)
                self._verbindung(_Ftp())
                with mock.patch.object(self.app, "_konsole_ftp_bereit", return_value=True), \
                        mock.patch.object(self.app, "_ampr_ftp_ensure_dir"), \
                        mock.patch.object(APP.messagebox, "askyesno", return_value=True), \
                        mock.patch.object(APP.konsole_ftp, "datei_ablegen",
                                          side_effect=lambda _ftp, datei, _ziel, *_a, **_k: gesendet.append(datei.read())):
                    knopf = self._knopf(self.app._t(hochladen))
                    knopf._command()
                    self.assertTrue(_schleife_bis(lambda: self._frei(knopf)))
                self.assertEqual([], [len(daten) for daten in gesendet if daten != inhalt(name)],
                                 "Eine halbe Datei ging an die PS5.")

    def test_waehrend_eines_downloads_beginnt_kein_zweiter(self) -> None:
        for karte in self.KARTEN:
            with self.subTest(karte=karte):
                laden, herunter = self._knopf("Fassungen laden", karte), self._knopf("Herunterladen", karte)
                netz = _Netz()
                self._druecken(laden, netz)
                netz.halt.clear()
                self.addCleanup(netz.halt.set)
                with mock.patch.object(wu, "Netz", lambda netz=netz: netz):
                    herunter._command()
                    self.assertTrue(_schleife_bis(lambda netz=netz: bool(netz.geladen)))
                    if self._frei(laden):                   # so kam der zweite Download zustande
                        laden._command()
                        _schleife_bis(lambda laden=laden: self._frei(laden), 3.0)
                    if self._frei(herunter):
                        herunter._command()
                        _schleife_bis(lambda netz=netz: len(netz.geladen) > 1, 2.0)
                    self.assertEqual(1, len(netz.geladen), "Dieselbe Datei wurde zweimal zugleich geladen.")
                    netz.halt.set()
                    self.assertTrue(_schleife_bis(lambda h=herunter, k=laden: self._frei(h) and self._frei(k)),
                                    "Nach dem Download bleibt ein Knopf gesperrt.")


if __name__ == "__main__":
    unittest.main()
