# -*- coding: utf-8 -*-
"""Gesamtpruefung 28.12.2026: Autoloader-Fenster (B6-B9), Ansicht KONSOLE (K1), Aufgabe nach dem AMPR EMU Manager (J0)."""
from __future__ import annotations

import ftplib
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

PROJEKT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJEKT))

import pruefumgebung                                        # noqa: E402
pruefumgebung.umlenken("gp7_autoloader")
import PS5ImageConverter_Pro_FINAL_revised as APP           # noqa: E402
from ps5_validator.ui import abbild_bearbeiten_fenster as abf  # noqa: E402
from ps5_validator.utils import i18n                        # noqa: E402

try:
    import tkinter as tk
    _WURZEL = tk._default_root or tk.Tk()
    _WURZEL.withdraw()
    _TK_DA = True
except Exception:  # noqa: BLE001
    _WURZEL = None
    _TK_DA = False

GUI = APP.PS5ConverterGUI
ORDNER = GUI._AUTOLOADER_ORDNER
A, B = "konsole-a.test", "konsole-b.test"


class _Ftp:
    """Eine Konsole mit einem Autoloader-Ordner; ``halb``: liefert nur die Haelfte und quittiert trotzdem."""

    def __init__(self, dateien: "dict[str, bytes]", *, halb: bool = False, mit_size: bool = True) -> None:
        self.dateien = dict(dateien)
        self.halb = halb
        self.mit_size = mit_size

    def cwd(self, _pfad):
        return "250 ok"

    def nlst(self, pfad):
        return [pfad + "/" + n for n in sorted(self.dateien)]

    def size(self, pfad):
        if not self.mit_size:
            raise ftplib.error_perm("502 SIZE")
        name = pfad.rsplit("/", 1)[-1]
        if name not in self.dateien:
            raise ftplib.error_perm("550 fehlt")
        return len(self.dateien[name])

    def retrbinary(self, befehl, schreiber, *_a, **_k):
        name = befehl.rsplit("/", 1)[-1]
        if name not in self.dateien:
            raise ftplib.error_perm("550 fehlt")
        daten = self.dateien[name]
        schreiber(daten[:len(daten) // 2] if self.halb else daten)
        return "226 fertig"

    def storbinary(self, befehl, strom, *_a, **_k):
        self.dateien[befehl.rsplit("/", 1)[-1]] = strom.read()
        return "226 fertig"

    def rename(self, alt, neu):
        self.dateien[neu.rsplit("/", 1)[-1]] = self.dateien.pop(alt.rsplit("/", 1)[-1])

    def delete(self, pfad):
        self.dateien.pop(pfad.rsplit("/", 1)[-1], None)

    def quit(self):
        return "221"

    close = quit


def _gui() -> "GUI":
    g = GUI.__new__(GUI)
    g._t = lambda k, **w: i18n.translate("de", k, **w)
    g._log = []
    g._append_to_log = g._log.append
    return g


class LesenTests(unittest.TestCase):
    INHALT = b"!1000\netaHEN.bin\nkstuff.elf\n"

    def test_halbe_autoload_gilt_als_nicht_gelesen(self) -> None:
        stand = _gui()._autoloader_lesen(_Ftp({"autoload.txt": self.INHALT, "etaHEN.bin": b"x"}, halb=True))
        self.assertTrue(stand["fehler"], "Eine halbe Liste stand als gelesen im Feld.")
        self.assertEqual("", stand["inhalt"])

    def test_ganze_autoload_ist_ohne_fehler(self) -> None:
        for mit_size in (True, False):
            with self.subTest(mit_size=mit_size):
                stand = _gui()._autoloader_lesen(_Ftp({"autoload.txt": self.INHALT}, mit_size=mit_size))
                self.assertEqual(("", self.INHALT.decode()), (stand["fehler"], stand["inhalt"]))

    def test_schnappschuss_zaehlt_halbe_dateien_nicht(self) -> None:
        with tempfile.TemporaryDirectory() as t:
            ftp = _Ftp({"autoload.txt": self.INHALT, "etaHEN.bin": b"e" * 900}, halb=True)
            anzahl, ziel, misslungen, _fehler = _gui()._autoloader_schnappschuss(ftp, t)
            self.assertEqual((0, ["autoload.txt", "etaHEN.bin"]), (anzahl, sorted(misslungen)))
            self.assertEqual([], sorted(p.name for p in Path(ziel).iterdir()), "Eine halbe Datei liegt im Schnappschuss.")

    def test_schnappschuss_ganz(self) -> None:
        with tempfile.TemporaryDirectory() as t:
            anzahl, ziel, misslungen, _f = _gui()._autoloader_schnappschuss(
                _Ftp({"autoload.txt": self.INHALT, "etaHEN.bin": b"e" * 900}), t)
            self.assertEqual((2, []), (anzahl, misslungen))
            self.assertEqual(b"e" * 900, (Path(ziel) / "etaHEN.bin").read_bytes())


class SchreibbytesTests(unittest.TestCase):
    ANSI = "# für die Küche\r\netaHEN.bin\r\n".encode("cp1252")

    def test_unveraendert_byte_gleich(self) -> None:
        gelesen = APP.datei_text(self.ANSI)
        self.assertEqual(self.ANSI, GUI._autoloader_schreibbytes(APP.anzeigbar(gelesen), gelesen))

    def test_eine_neue_zeile_laesst_die_anderen_wie_sie_waren(self) -> None:
        gelesen = APP.datei_text(b"# K\xfcche\nalt.bin\n")
        self.assertEqual("# K\udcfcche\nneu ü.bin\n".encode("utf-8", "surrogateescape"),
                         GUI._autoloader_schreibbytes("# K\ufffdche\nneu ü.bin\n", gelesen))

    def test_gueltiges_utf8_bleibt(self) -> None:
        self.assertEqual("ä\n".encode(), GUI._autoloader_schreibbytes("ä\n", "x\n"))


@unittest.skipUnless(_TK_DA, "keine Anzeige verfuegbar")
class FensterTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls) -> None:
        cls.app = GUI(_WURZEL)
        cls.app._current_language = "de"

    def setUp(self) -> None:
        self.konsolen = {A: _Ftp({"autoload.txt": b"etaHEN_A.bin\n", "etaHEN_A.bin": b"a"}),
                         B: _Ftp({"autoload.txt": b"etaHEN_B.bin\n", "etaHEN_B.bin": b"b"})}
        self.stand = {"ip": A}
        self.verbunden: "list[str]" = []
        self.meldungen: "list[str]" = []
        self.fragen: "list[str]" = []

        def _merken(name, wert, *_a, **_k):
            if name == "ps5_ip":
                self.stand["ip"] = wert

        def _verbinden(host, *_a, **_k):
            self.verbunden.append(host)
            return self.konsolen[host]

        self.antworten: "list[bool]" = []

        def _frage(_titel, text, **_k):
            self.fragen.append(text)
            return self.antworten.pop(0) if self.antworten else False

        for ziel, name, wert in ((self.app, "_ps5_ip", lambda default="": self.stand["ip"]),
                                 (self.app, "_save_setting", _merken),
                                 (self.app, "_ampr_ftp_connect", _verbinden),
                                 (APP.messagebox, "showwarning", lambda _t, text, **_k: self.meldungen.append(text)),
                                 (APP.messagebox, "askyesno", _frage)):
            flicken = mock.patch.object(ziel, name, wert)
            flicken.start()
            self.addCleanup(flicken.stop)
        vorher = set(_WURZEL.winfo_children())
        self.app._show_autoloader()
        self.fenster = [w for w in _WURZEL.winfo_children() if w not in vorher and isinstance(w, tk.Toplevel)][-1]
        self.addCleanup(self.fenster.destroy)
        alle = list(self._alle(self.fenster))
        self.feld = next(w for w in alle if isinstance(w, tk.Text))
        self.adresse = next(w for w in alle if isinstance(w, tk.Entry))
        self._warten(lambda: "etaHEN_A" in self.feld.get("1.0", "end"))

    def _alle(self, widget):
        for kind in widget.winfo_children():
            yield kind
            yield from self._alle(kind)

    def _warten(self, bedingung, sekunden: float = 8.0) -> None:
        """Mit ``mainloop``: Rueckrufe aus Arbeitsfaeden kommen nur an, solange sie laeuft."""
        ende = time.monotonic() + sekunden

        def _schauen() -> None:
            if bedingung() or time.monotonic() > ende:
                _WURZEL.quit()
            else:
                _WURZEL.after(20, _schauen)

        _WURZEL.after(1, _schauen)
        _WURZEL.mainloop()
        if bedingung():
            return
        self.fail("Zeit abgelaufen; verbunden: %s, Feld: %r" % (self.verbunden, self.feld.get("1.0", "end")))

    def _druecken(self, schluessel: str) -> None:
        text = self.app._t(schluessel)
        for w in self._alle(self.fenster):
            try:
                if str(w.cget("text")) == text:
                    w.invoke()
                    return
            except tk.TclError:
                continue
        self.fail("Knopf fehlt: " + text)

    def _tippen(self, wert: str) -> None:
        """Adresse eintippen, ohne das Feld zu verlassen - wie beim Klick auf einen gezeichneten Knopf."""
        self.adresse.delete(0, "end")
        self.adresse.insert(0, wert)

    def test_holen_nimmt_die_adresse_im_feld(self) -> None:
        self._tippen(B)
        self._druecken("autoloader.action_load")
        self._warten(lambda: "etaHEN_B" in self.feld.get("1.0", "end"))
        self.assertEqual([A, B], self.verbunden)

    def test_schreiben_an_eine_andere_konsole_fragt_erst(self) -> None:
        self._tippen(B)
        self._druecken("autoloader.action_save")
        _WURZEL.update()
        self.assertEqual(1, len(self.fragen), self.fragen)
        self.assertIn(A, self.fragen[0])
        self.assertIn(B, self.fragen[0])
        self.assertEqual(b"etaHEN_B.bin\n", self.konsolen[B].dateien["autoload.txt"], "Trotz Nein ersetzt.")
        self.assertEqual(b"etaHEN_A.bin\n", self.konsolen[A].dateien["autoload.txt"])

    def _liste(self) -> "tk.Listbox":
        return next(w for w in self._alle(self.fenster) if isinstance(w, tk.Listbox))

    def _loeschen(self) -> None:
        self._liste().selection_set(0)
        self._druecken("autoloader.action_delete")

    def test_loeschen_trifft_nie_die_gleichnamige_datei_einer_anderen_konsole(self) -> None:
        self.konsolen[B].dateien["etaHEN_A.bin"] = b"gleicher Name"
        self.antworten = [True, True]
        self._tippen(B)
        self._loeschen()
        self._warten(lambda: "etaHEN_B.bin" in self._liste().get(0, "end"))
        self.assertEqual([], self.fragen, "Gefragt wurde mit den Namen der anderen Konsole.")
        self.assertIn("etaHEN_A.bin", self.konsolen[B].dateien)
        self.assertIn("etaHEN_A.bin", self.konsolen[A].dateien)
        self.assertEqual("etaHEN_A.bin\n", self.feld.get("1.0", "end-1c"), "Das Textfeld bleibt, wie es ist.")
        self._loeschen()                                     # jetzt ist es ihre eigene Liste
        self._warten(lambda: "etaHEN_A.bin" not in self.konsolen[B].dateien)
        self.assertEqual(1, len(self.fragen))
        self.assertIn("etaHEN_A.bin", self.konsolen[A].dateien)

    def test_die_frage_vor_dem_loeschen_nennt_die_konsole(self) -> None:
        self._loeschen()
        self.assertEqual(1, len(self.fragen), self.fragen)
        self.assertIn(A, self.fragen[0])
        self.assertIn("etaHEN_A.bin", self.konsolen[A].dateien, "Nein heisst nein")

    def test_die_frage_vor_dem_zurueckspielen_nennt_die_konsole_im_feld(self) -> None:
        """Bis zum 28.12.2026 stand in der Frage nur die Zahl der Dateien - nicht, auf welche Konsole sie gehen."""
        with tempfile.TemporaryDirectory(prefix="gp7_schnappschuss_") as ordner:
            Path(ordner, "autoload.txt").write_bytes(b"neu.bin\n")
            Path(ordner, "neu.bin").write_bytes(b"n")
            self._tippen(B)                                  # eingetippt, das Feld nicht verlassen
            with mock.patch.object(APP.filedialog, "askdirectory", return_value=ordner):
                self._druecken("autoloader.action_restore")
            _WURZEL.update()
        self.assertEqual(1, len(self.fragen), self.fragen)
        self.assertIn(B, self.fragen[0])
        self.assertNotIn(A, self.fragen[0])
        self.assertIn("2", self.fragen[0])
        for konsole in (A, B):
            self.assertNotIn("neu.bin", self.konsolen[konsole].dateien, "Nein heisst nein")

    def test_schreiben_an_eine_andere_konsole_vergleicht_mit_deren_dateien(self) -> None:
        self.antworten = [True, False]                       # trotzdem schreiben: ja - eine genannte Datei fehlt: nein
        self._tippen(B)
        self._druecken("autoloader.action_save")
        self._warten(lambda: len(self.fragen) == 2)
        self.assertIn("etaHEN_A.bin", self.fragen[1], "Auf B fehlt die Datei; verglichen wurde mit der Liste von A.")
        self.assertEqual(b"etaHEN_B.bin\n", self.konsolen[B].dateien["autoload.txt"])
        self.konsolen[B].dateien["etaHEN_A.bin"] = b"a"
        self._druecken("autoloader.action_load")             # verwirft nichts: das Feld ist unveraendert
        self._warten(lambda: "etaHEN_B" in self.feld.get("1.0", "end"))

    def _status(self) -> str:
        """Die Statuszeile: das einzige Label mit einer Variablen in der Akzentfarbe."""
        name = next(str(w.cget("textvariable")) for w in self._alle(self.fenster)
                    if isinstance(w, tk.Label) and str(w.cget("textvariable")) and w.cget("fg") == self.app._COLORS["fg_accent"])
        return str(_WURZEL.getvar(name))

    def test_ein_lesefehler_der_neuen_konsole_steht_in_der_statuszeile(self) -> None:
        """Bis zur Abschlusspruefung ging es mit einer leeren Liste weiter, und der Grund stand nirgends."""
        def _gesperrt(*_a, **_k):
            raise ftplib.error_perm("550 gesperrt")

        for name in ("nlst", "mlsd", "retrlines", "retrbinary"):
            setattr(self.konsolen[B], name, _gesperrt)
        for knopf, fragen in (("loeschen", 0), ("schreiben", 1)):
            with self.subTest(knopf=knopf):
                self._tippen(A)
                self._druecken("autoloader.action_load")
                # Bis die Antwort da ist - die Liste von vorhin steht noch, und unter Last ueberholte sie sonst den naechsten Schritt.
                self._warten(lambda: self._status() == self.app._t("autoloader.state_loaded", count=self._liste().size()))
                self.fragen.clear()
                self.antworten = [True]                      # "auf der anderen Konsole ersetzen?" - ja
                self._tippen(B)
                if knopf == "loeschen":
                    self._loeschen()
                else:
                    self._druecken("autoloader.action_save")
                self._warten(lambda: "550 gesperrt" in self._status())
                self.assertEqual(fragen, len(self.fragen), self.fragen)
                self.assertEqual({"autoload.txt", "etaHEN_B.bin"}, set(self.konsolen[B].dateien))
                self.assertEqual(b"etaHEN_B.bin\n", self.konsolen[B].dateien["autoload.txt"])

    def test_nach_einem_nein_steht_nicht_mehr_verbinde_mit(self) -> None:
        self.antworten = [True, False]
        self._tippen(B)
        vorher = self._status()
        self._druecken("autoloader.action_save")
        self._warten(lambda: len(self.fragen) == 2)
        _WURZEL.update()
        self.assertEqual(vorher, self._status())

    def test_schreiben_an_dieselbe_konsole_fragt_nicht(self) -> None:
        self.feld.insert("1.0", "# neu\n")
        self._druecken("autoloader.action_save")
        self._warten(lambda: self.konsolen[A].dateien["autoload.txt"].startswith(b"# neu"))
        self.assertEqual([], self.fragen)

    def test_unvollstaendige_adresse_meldet_sich_und_uebertraegt_nichts(self) -> None:
        for wert in ("127.0.0.300", "127.0.", ""):
            for knopf in ("autoloader.action_load", "autoloader.action_save", "autoloader.action_upload",
                          "autoloader.action_snapshot", "autoloader.action_restore"):
                with self.subTest(wert=wert, knopf=knopf):
                    self.meldungen.clear()
                    self._tippen(wert)
                    self._druecken(knopf)
                    _WURZEL.update()
                    self.assertEqual(1, len(self.meldungen))
        self.assertEqual([A], self.verbunden, "Es wurde doch verbunden - mit der alten Adresse.")

    def test_zwei_schreibwege_laufen_nicht_zugleich(self) -> None:
        self.app._autoloader_schreibt = True
        self.addCleanup(setattr, self.app, "_autoloader_schreibt", False)
        self._druecken("autoloader.action_save")
        _WURZEL.update()
        self.assertEqual([A], self.verbunden)

    def test_nach_einem_fehler_geht_schreiben_wieder(self) -> None:
        with mock.patch.object(self.app, "_ampr_ftp_connect", side_effect=OSError("weg")):
            self._druecken("autoloader.action_save")
            self._warten(lambda: bool(self.meldungen))
        self.assertFalse(self.app._autoloader_schreibt)


@unittest.skipUnless(_TK_DA, "keine Anzeige verfuegbar")
class AnsichtTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls) -> None:
        cls.root = tk.Toplevel(_WURZEL)
        try:
            cls.root.attributes("-alpha", 0.0)
        except tk.TclError:
            pass
        cls.app = GUI(cls.root)
        cls.app._current_language = "de"
        cls.app._online_nachschlag_erlaubt = lambda: False

    @classmethod
    def tearDownClass(cls) -> None:
        cls.root.destroy()

    def setUp(self) -> None:
        self.app._ansicht_setzen("umwandeln")
        self._ruhen(0.2)

    def _ruhen(self, sekunden: float) -> None:
        ende = time.monotonic() + sekunden
        while time.monotonic() < ende:
            self.root.update()
            time.sleep(0.01)

    def test_im_kleinen_fenster_ist_jeder_knopf_der_konsole_zu_sehen(self) -> None:
        self.root.state("normal")                            # maximiert wirkt ``geometry`` nicht
        self.root.geometry("%dx%d" % (APP.WINDOW_MIN_WIDTH, APP.WINDOW_MIN_HEIGHT))
        self._ruhen(1.0)
        self.assertLess(self.root.winfo_height(), self.root.winfo_screenheight() * 0.85, "Vorbedingung: ein kleines Fenster")
        self.app._ansicht_setzen("konsole")
        self._ruhen(0.6)
        mindest = APP.knopfmass(GUI._KONSOLE_KNOPF_MINDESTHOEHE, self.root)
        hoehen = [knopf.winfo_height() for knopf, _s in self.app._konsole_knoepfe]
        self.assertGreaterEqual(min(hoehen), mindest, hoehen)

    def test_nach_dem_ampr_manager_gilt_wieder_die_aufgabe(self) -> None:
        for aufgabe in ("pack_folder", "dump_validator"):
            with self.subTest(aufgabe=aufgabe):
                self.app._set_mode_from_sidebar(aufgabe)
                titel = str(self.app.header_label.cget("text"))
                self.app._ansicht_setzen("konsole")
                self.app._konsole_amprmgr_zeigen()
                self.assertEqual("ampr_manager", self.app.current_mode.get())
                self.app._ansicht_setzen("umwandeln")
                self.assertEqual(aufgabe, self.app.current_mode.get(), "STARTEN riefe den AMPR EMU Manager auf.")
                self.assertEqual(titel, str(self.app.header_label.cget("text")))

    def _abbild_bearbeiten(self, waehrend=lambda: None) -> None:
        """"Abbild bearbeiten" entpackt; ``waehrend`` ist, was der Anwender unterdessen tut."""
        halt = threading.Event()

        def _starten() -> None:
            self.app._task_thread = threading.Thread(target=halt.wait, args=(20,), daemon=True)
            self.app._task_thread.start()

        fertig: list = []
        with mock.patch.object(self.app, "_launch_task", _starten), mock.patch.object(abf, "TAKT_MS", 20), \
                mock.patch.object(self.app, "_vorgang_laeuft_noch", return_value=False):
            self.assertTrue(abf.aufgabe_starten(self.app, "Q", "Z", "folder", lambda *_a: fertig.append(1)))
            try:
                waehrend()
            finally:
                halt.set()
            ende = time.monotonic() + 5
            while not fertig and time.monotonic() < ende:
                self._ruhen(0.05)
        self.assertTrue(fertig)

    def test_nach_abbild_bearbeiten_steht_aufgabe_7_wieder_da(self) -> None:
        for umweg in (False, True):
            with self.subTest(umweg_ueber_konsole=umweg):
                self.app._ansicht_setzen("umwandeln")
                self.app._show_pkg_fpkg_seite()
                rahmen = getattr(self.app, APP.pkg_fpkg_seite.SEITE_ATTRIBUT).rahmen
                self._abbild_bearbeiten(lambda: umweg and self.app._ansicht_setzen("konsole"))
                self.assertEqual("konsole" if umweg else "umwandeln", self.app._ansicht, "Die Ansicht springt nicht um.")
                self.assertEqual("" if umweg else "grid", rahmen.winfo_manager())
                self.app._ansicht_setzen("umwandeln")
                self.assertEqual(("pkg_fpkg", "grid"), (self.app.current_mode.get(), rahmen.winfo_manager()))

    def test_abbild_bearbeiten_laesst_nie_den_ampr_manager_in_umwandeln_zurueck(self) -> None:
        def _manager() -> None:
            self.app._ansicht_setzen("konsole")
            self.app._konsole_amprmgr_zeigen()

        def _umwandeln() -> None:
            self.app._ansicht_setzen("umwandeln")
        for name, davor, waehrend in (("davor offen, dann zurueck", _manager, _umwandeln), ("bleibt offen", _manager, lambda: None),
                                      ("waehrenddessen geoeffnet", lambda: None, _manager)):
            with self.subTest(fall=name):
                self.app._ansicht_setzen("umwandeln")
                self.app._set_mode_from_sidebar("dump_validator")
                davor()
                self._abbild_bearbeiten(waehrend)
                if self.app._ansicht == "konsole":
                    self.assertEqual("ampr_manager", self.app.current_mode.get(), "Die offene Seite braucht ihn.")
                self.app._ansicht_setzen("umwandeln")
                self.assertEqual("dump_validator", self.app.current_mode.get())

    def test_aufgabe_7_steht_nach_dem_umweg_ueber_konsole_wieder_da(self) -> None:
        for ueber_amprmgr in (False, True):
            with self.subTest(ueber_amprmgr=ueber_amprmgr):
                self.app._show_pkg_fpkg_seite()
                self._ruhen(0.2)
                rahmen = getattr(self.app, APP.pkg_fpkg_seite.SEITE_ATTRIBUT).rahmen
                self.assertEqual("grid", rahmen.winfo_manager())
                self.app._ansicht_setzen("konsole")
                self.assertEqual("", rahmen.winfo_manager())
                if ueber_amprmgr:
                    self.app._konsole_amprmgr_zeigen()
                self.app._ansicht_setzen("umwandeln")
                self.assertEqual("pkg_fpkg", self.app.current_mode.get())
                self.assertEqual(("grid", ""), (rahmen.winfo_manager(), self.app.content_scroll.winfo_manager()))
        self.app._set_mode_from_sidebar("pack_folder")
        self.assertEqual(("", "grid"), (rahmen.winfo_manager(), self.app.content_scroll.winfo_manager()))

    def test_auch_nach_einem_sprachwechsel_in_der_ansicht_konsole(self) -> None:
        self.app._set_mode_from_sidebar("pack_folder")
        titel = str(self.app.header_label.cget("text"))
        self.app._ansicht_setzen("konsole")
        self.app._konsole_amprmgr_zeigen()
        self.app._apply_language()
        self.app._ansicht_setzen("umwandeln")
        self.assertEqual("pack_folder", self.app.current_mode.get())
        self.assertEqual(titel, str(self.app.header_label.cget("text")))


if __name__ == "__main__":
    unittest.main()
