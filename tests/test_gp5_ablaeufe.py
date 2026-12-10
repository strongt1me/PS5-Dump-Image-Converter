# -*- coding: utf-8 -*-
"""Gesamtpruefung 08.12.2026 (gp5), Ablaufbefunde - jeder mit Test und Gegenprobe.

* T1-3  Reste-Karte: Waehrend "Entfernen" loeschte, blieb "Behalten" frei. Ein Klick schrieb "Die Reste bleiben
  liegen" ins Protokoll, gleich darauf meldete der Loeschfaden "Rest entfernt".
"""
from __future__ import annotations

import queue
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
pruefumgebung.umlenken("gp5_ablaeufe")

import PS5ImageConverter_Pro_FINAL_revised as APP           # noqa: E402
from ps5_validator.utils import reste_karte as rk            # noqa: E402


def setUpModule() -> None:
    pruefumgebung.umlenken("gp5_ablaeufe")


class _MitApp(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        import tkinter as tk
        cls.tk = tk
        cls.wurzel = tk._default_root or tk.Tk()
        cls.wurzel.withdraw()
        cls.app = APP.PS5ConverterGUI(cls.wurzel)
        cls.app._current_language = "de"
        cls.wurzel.withdraw()

    def _sammle(self, widget, art, treffer=None):
        treffer = [] if treffer is None else treffer
        for kind in widget.winfo_children():
            if kind.__class__.__name__ == art:
                treffer.append(kind)
            self._sammle(kind, art, treffer)
        return treffer

    def _knopf(self, fenster, text):
        for k in self._sammle(fenster, "Button"):
            if str(k.cget("text")) == text:
                return k
        self.fail("kein Knopf %r" % text)


class ResteKarteBehaltenTests(_MitApp):
    """T1-3: Solange geloescht wird, ist "Behalten" gesperrt und schreibt nichts ins Protokoll."""

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.ziel = Path(tmp.name) / "Ziel"
        self.ziel.mkdir()
        self.src = Path(tmp.name) / "Quelle.exfat"
        self.src.write_bytes(b"q")
        self.log: list[str] = []
        alt = self.app._append_to_log
        self.app._append_to_log = self.log.append
        self.addCleanup(lambda: setattr(self.app, "_append_to_log", alt))
        self._geplant: "queue.Queue[tuple]" = queue.Queue()
        self.app._hauptfaden_planen = lambda rueckruf, *args, ms=0: (self._geplant.put((rueckruf, args)), True)[1]
        self.addCleanup(lambda: self.app.__dict__.pop("_hauptfaden_planen", None))

    def _warten(self, fenster, sekunden: float = 15.0) -> None:
        ende = time.monotonic() + sekunden
        while time.monotonic() < ende:
            try:
                rueckruf, args = self._geplant.get(timeout=0.05)
            except queue.Empty:
                if not fenster.winfo_exists():
                    break
                continue
            rueckruf(*args)
            self.wurzel.update()
            if not fenster.winfo_exists():
                break

    def test_behalten_ist_waehrend_des_loeschens_gesperrt(self) -> None:
        halb = self.ziel / "Spiel.ffpfsc"
        halb.write_bytes(b"x" * 10)
        vorher = set(self.wurzel.winfo_children())
        self.app._reste_karte_zeigen(rk.finden(str(halb), str(self.src), zielordner=str(self.ziel)), str(self.src))
        fenster = [k for k in self.wurzel.winfo_children() if k not in vorher and isinstance(k, self.tk.Toplevel)][0]
        self.addCleanup(lambda: fenster.winfo_exists() and fenster.destroy())
        fenster.update_idletasks()
        behalten = self._knopf(fenster, self.app._t("reste.behalten"))
        freigabe = threading.Event()
        echt = rk.entfernen

        def langsam(*args, **kwargs):
            freigabe.wait(10)
            return echt(*args, **kwargs)

        with mock.patch.object(rk, "entfernen", langsam):
            self._knopf(fenster, self.app._t("reste.entfernen")).invoke()
            self.assertEqual(("disabled",), tuple(behalten.state()), "Behalten waehrend des Loeschens gesperrt")
            # Auch ein durchgereichter Klick darf nichts melden: den Rueckruf selbst rufen - invoke() an einem gesperrten
            # Knopf tut nichts und haette die Sperre in _behalten nicht bewacht (Runde 2, R2T-5). Der Pillenknopf
            # (bibliothek_raster.KartenKnopf) haelt seinen Rueckruf in ``_command``.
            behalten._command()
            freigabe.set()
            self._warten(fenster)
        self.assertFalse(halb.exists())
        self.assertFalse(any(self.app._t("log.reste_behalten") in z for z in self.log), self.log)
        self.assertTrue(any("Rest entfernt" in z or "log.reste_entfernt" in z for z in self.log), self.log)


_GEPFLEGT = "\r\n".join(["# Vorlage"] + ["# Zeile %d" % i for i in range(10)]
                        + ["api_port=9021", "scanpath=/mnt/usb0", "language=de"]).encode("utf-8")


class _FtpAttrappe:
    """Konsole mit config.ini: RETR/STOR/RENAME wie ftpsrv, Verbindungsaufbau und STOR-Fehler einstellbar."""

    lage: dict = {}

    def __init__(self, *a, **k) -> None:
        pass

    def connect(self, *a, **k) -> None:
        if self.lage["connect_s"]:
            time.sleep(self.lage["connect_s"])

    def login(self, *a, **k) -> None:
        pass

    def quit(self) -> None:
        pass

    def mkd(self, pfad) -> None:
        pass

    def retrbinary(self, befehl, schreiber) -> None:
        with self.lage["sperre"]:
            daten = self.lage["datei"]
        schreiber(daten)

    def storbinary(self, befehl, strom) -> None:
        import ftplib
        if self.lage["stor_fehler"]:
            raise ftplib.error_perm("553 Could not create file.")
        daten = strom.read()
        with self.lage["sperre"]:
            self.lage["stor"].append(daten)
            self.lage["zwischen"][befehl.split(" ", 1)[1]] = daten

    def size(self, pfad) -> int:
        import ftplib
        if pfad not in self.lage["zwischen"]:
            raise ftplib.error_perm("550 no such file")
        return len(self.lage["zwischen"][pfad])

    def rename(self, alt, neu) -> None:
        with self.lage["sperre"]:
            self.lage["datei"] = self.lage["zwischen"].pop(alt)

    def delete(self, pfad) -> None:
        self.lage["zwischen"].pop(pfad, None)


class IniEditorSchreibenTests(_MitApp):
    """T1-5: Ein Schreibvorgang zur Zeit; Erfolg und Fehlschlag stehen auch im Protokoll (das Fenster kann zu sein)."""

    def setUp(self) -> None:
        import ftplib
        from tkinter import messagebox
        _FtpAttrappe.lage = {"datei": _GEPFLEGT, "zwischen": {}, "stor": [], "connect_s": 0.0,
                             "stor_fehler": False, "sperre": threading.Lock()}
        self.warnungen: list[str] = []
        self.protokoll: list[str] = []
        for ziel, ersatz in ((ftplib, ("FTP", _FtpAttrappe)),
                             (messagebox, ("askyesno", lambda *a, **k: True)),
                             (messagebox, ("showwarning", lambda *a, **k: self.warnungen.append(str(a[1:2])))),
                             (messagebox, ("showinfo", lambda *a, **k: None))):
            p = mock.patch.object(ziel, ersatz[0], ersatz[1])
            p.start()
            self.addCleanup(p.stop)
        for name, wert in (("_ps5_port_finden", lambda ip, port, art: port),
                           ("_save_setting", lambda *a, **k: None),
                           ("_append_to_log", lambda t: self.protokoll.append(str(t)))):
            setattr(self.app, name, wert)
            self.addCleanup(self.app.__dict__.pop, name, None)

    def _oeffnen(self):
        tk = self.tk
        vorher = {str(w) for w in self.wurzel.winfo_children()}
        self.app._show_remote_ini_editor("Pruefung", "/data/shadowmount/config.ini", "/data/shadowmount/debug.log",
                                         {"api_port": "9021", "scanpath": "/mnt/usb0"}, "pruefung")
        fenster = [w for w in self.wurzel.winfo_children()
                   if str(w) not in vorher and isinstance(w, tk.Toplevel)][-1]
        self.addCleanup(lambda: fenster.winfo_exists() and fenster.destroy())
        eingabe = [w for w in self._alle(fenster) if w.winfo_class().endswith("Entry")][0]
        eingabe.insert(0, "127.0.0.1")
        knoepfe = {str(b.cget("text")).upper(): b for b in self._sammle(fenster, "Button")}
        return fenster, knoepfe

    def _alle(self, widget):
        raus = []
        for kind in widget.winfo_children():
            raus.append(kind)
            raus += self._alle(kind)
        return raus

    @staticmethod
    def _druecken(knoepfe, teil) -> None:
        for name, k in knoepfe.items():
            if teil in name:
                k.invoke()
                return
        raise AssertionError("kein Knopf %r in %s" % (teil, sorted(knoepfe)))

    def _ablauf(self, schritte) -> None:
        """Fuehrt ``schritte`` [(warte, funktion)] in einer echten mainloop aus - die Rueckrufe der Faeden brauchen sie.

        ``warte`` ist eine Mindestpause in ms oder eine Bedingung, auf die gewartet wird (Frist 20 s). Runde 2 (R2T-2): Mit
        festen Zeiten war "Laden ist nach 1 s fertig" eine Annahme; auf einem belasteten Rechner sahen beide SCHREIBEN-Klicks
        noch keinen geladenen Stand, und der Test war rot, obwohl der Code stimmte.
        """
        frist = time.monotonic() + 20.0
        offen = list(schritte)
        fehler: list = []

        def planen() -> None:
            warte = offen[0][0] if offen else 0
            self.wurzel.after(warte if isinstance(warte, int) else 0, schritt)

        def schritt() -> None:
            if not offen:
                self.wurzel.after(200, self.wurzel.quit)
                return
            warte, funktion = offen[0]
            if callable(warte) and not warte():
                if time.monotonic() > frist:
                    fehler.append("Bedingung nicht erreicht: %s" % getattr(warte, "__doc__", warte))
                    self.wurzel.quit()
                    return
                self.wurzel.after(50, schritt)
                return
            offen.pop(0)
            try:
                funktion()
            except Exception as exc:  # noqa: BLE001 - im Test melden, nicht in Tk verschlucken
                fehler.append(exc)
                self.wurzel.quit()
                return
            planen()

        planen()
        notbremse = self.wurzel.after(25000, self.wurzel.quit)      # Notbremse
        try:
            self.wurzel.mainloop()
        finally:
            self.wurzel.after_cancel(notbremse)                     # gp5 R4T-2: sonst beendet sie einen spaeteren Test
        self.assertNotIn(notbremse, self.wurzel.tk.splitlist(self.wurzel.tk.call("after", "info")))
        if fehler:
            raise AssertionError(fehler[0])

    def _status(self, fenster) -> str:
        """Die Texte aller Labels mit Variable im Fenster (die Statuszeile ist eins davon)."""
        try:
            return "\n".join(str(fenster.getvar(str(w.cget("textvariable")))) for w in self._alle(fenster)
                             if w.winfo_class() in ("Label", "TLabel") and str(w.cget("textvariable")))
        except Exception:  # noqa: BLE001 - Fenster schon zu
            return ""

    def _geladen(self, f: dict):
        """Bedingung: Das Fenster meldet den geladenen Stand (status_entries_loaded, auch mit "forced")."""
        ende = self.app._t("remote_ini.status_entries_loaded", count=7).split("7", 1)[1].strip().rstrip(".")

        def geladen() -> bool:
            """Laden fertig"""
            return bool(f.get("fenster")) and ende[:12] in self._status(f["fenster"])
        return geladen

    def _fertig(self, f: dict, *texte: str):
        def fertig() -> bool:
            """Schreiben beendet"""
            return any(t and t in z for z in self.protokoll for t in texte)
        return fertig

    def test_zweiter_klick_waehrend_des_schreibens_meldet_keinen_falschen_abweichler(self) -> None:
        f: dict = {}
        lage = _FtpAttrappe.lage

        def oeffnen():
            f["fenster"], f["knoepfe"] = self._oeffnen()

        def langsam():
            lage["connect_s"] = 1.5

        ok = self.app._t("remote_ini.status_write_ok")
        self._ablauf([(50, oeffnen), (100, lambda: self._druecken(f["knoepfe"], "LADEN")), (self._geladen(f), langsam),
                      (10, lambda: self._druecken(f["knoepfe"], "SCHREIBEN")),
                      (300, lambda: self._druecken(f["knoepfe"], "SCHREIBEN")),
                      (self._fertig(f, ok), lambda: None), (500, lambda: None)])
        self.assertEqual(1, len(lage["stor"]), "genau ein Schreibvorgang")
        self.assertNotEqual(_GEPFLEGT, lage["datei"], "die Konsole hat den neuen Text")
        self.assertEqual([], self.warnungen, "keine Meldung 'nichts geschrieben' nach dem eigenen Schreiben")
        self.assertTrue(any(self.app._t("remote_ini.status_write_ok") in z for z in self.protokoll), self.protokoll)

    def test_fehlschlag_bei_geschlossenem_fenster_steht_im_protokoll(self) -> None:
        f: dict = {}
        lage = _FtpAttrappe.lage

        def oeffnen():
            f["fenster"], f["knoepfe"] = self._oeffnen()

        def schreiben_und_schliessen():
            lage["connect_s"] = 1.0
            lage["stor_fehler"] = True
            self._druecken(f["knoepfe"], "SCHREIBEN")
            self._druecken(f["knoepfe"], "SCHLIESSEN")

        fehler = self.app._t("remote_ini.status_write_failed", error="").strip()
        self._ablauf([(50, oeffnen), (100, lambda: self._druecken(f["knoepfe"], "LADEN")),
                      (self._geladen(f), schreiben_und_schliessen), (self._fertig(f, fehler), lambda: None)])
        self.assertFalse(f["fenster"].winfo_exists())
        self.assertTrue(any(fehler in z and "553" in z for z in self.protokoll), self.protokoll)

    def test_ziel_geaendert_bei_geschlossenem_fenster_steht_im_protokoll(self) -> None:
        """R2H-4: Liegt auf der Konsole inzwischen etwas anderes, wird nichts geschrieben - auch das muss ins Protokoll."""
        f: dict = {}
        lage = _FtpAttrappe.lage

        def oeffnen():
            f["fenster"], f["knoepfe"] = self._oeffnen()

        def aendern_schreiben_schliessen():
            lage["connect_s"] = 1.0
            with lage["sperre"]:
                lage["datei"] = _GEPFLEGT + b"\r\n# fremd geaendert"
            self._druecken(f["knoepfe"], "SCHREIBEN")
            self._druecken(f["knoepfe"], "SCHLIESSEN")

        geaendert = self.app._t("remote_ini.status_target_changed")
        self._ablauf([(50, oeffnen), (100, lambda: self._druecken(f["knoepfe"], "LADEN")),
                      (self._geladen(f), aendern_schreiben_schliessen), (self._fertig(f, geaendert), lambda: None)])
        self.assertFalse(f["fenster"].winfo_exists())
        self.assertEqual([], lage["stor"], "nichts geschrieben")
        self.assertTrue(any(geaendert in z for z in self.protokoll), self.protokoll)


# ---------------------------------------------------------------------------------------------------------------------
# Runde 2 (08.12.2026): R2H-1 .. R2H-5
# ---------------------------------------------------------------------------------------------------------------------
class GroesseFalschGenauTests(unittest.TestCase):
    """R2H-2: Gerundet sahen "9.31 GB" und "9.31 GB" bei 4 MiB Abweichung gleich aus - die Bytezahl steht mit da."""

    def test_die_beiden_groessen_unterscheiden_sich_im_text(self) -> None:
        from types import SimpleNamespace
        from ps5_validator.utils import konsole_ftp
        from ps5_validator.utils import i18n
        soll = 10_000_000_000
        ist = soll - 4 * 2 ** 20
        fehler = konsole_ftp.GroesseFalsch("x", erwartet=soll, ist=ist, pfad="/data/x/eboot.bin")
        for sprache in ("de", "en", "es", "it", "fr"):
            with self.subTest(sprache=sprache):
                fenster = SimpleNamespace(_t=lambda k, _s=sprache, **w: i18n.translate(_s, k, **w),
                                          _fmt_bytes=APP.PS5ConverterGUI._fmt_bytes)
                text = APP.PS5ConverterGUI._ftp_fehler_text(fenster, fehler)
                self.assertIn(str(soll), text)
                self.assertIn(str(ist), text)


class ProgrammUpdateNeustartTests(unittest.TestCase):
    """R2H-3: Auch der Neustart (Design, Anzeige) bricht einen laufenden Download ab; gewartet wird laenger als die Lesefrist."""

    def test_neustart_bricht_den_download_ab(self) -> None:
        from types import SimpleNamespace

        class _Halt(BaseException):
            """Haelt den Neustart nach den Vorbereitungsschritten an (die Schleife faengt nur Exception)."""

        def halt() -> None:
            raise _Halt()

        schritte: list = []
        fenster = SimpleNamespace(_fenstergeometrie_merken=lambda: schritte.append("geometrie"),
                                  _programm_update_beim_beenden=lambda: schritte.append("update"),
                                  _force_dismount_all=halt, _cleanup_exit_temp_targets=lambda: None)
        with self.assertRaises(_Halt):
            APP.PS5ConverterGUI._restart_application(fenster)
        self.assertEqual(["geometrie", "update"], schritte)

    def test_ohne_angabe_wird_laenger_als_die_lesefrist_gewartet(self) -> None:
        from types import SimpleNamespace
        gewartet: list = []
        faden = SimpleNamespace(is_alive=lambda: True, join=gewartet.append)
        abbruch = threading.Event()
        fenster = SimpleNamespace(_AMPR_UPDATE_FRIST=APP.PS5ConverterGUI._AMPR_UPDATE_FRIST,
                                  _programm_update_lauf={"aktiv": True, "faden": faden, "abbruch": abbruch})
        APP.PS5ConverterGUI._programm_update_beim_beenden(fenster)
        self.assertTrue(abbruch.is_set())
        self.assertEqual(1, len(gewartet))
        self.assertGreater(gewartet[0], APP.PS5ConverterGUI._AMPR_UPDATE_FRIST)


class ExfatVorabpruefungTests(unittest.TestCase):
    """R2H-1/R2H-5: Die Namenspruefung steht vor JEDEM exFAT-Entpacken, nicht nur im Rueckfallweg."""

    def setUp(self) -> None:
        sys.path.insert(0, str(PROJEKT / "tests"))
        import test_gp5_leser                                       # noqa: PLC0415 - Abbildbauer und Fenster-Stub
        self.leser = test_gp5_leser
        self.basis = tempfile.mkdtemp(prefix="gp5_r2h_")
        import shutil
        self.addCleanup(shutil.rmtree, self.basis, True)
        from ps5_validator.utils import ufs2_dateisystem
        p = mock.patch.object(ufs2_dateisystem, "unter_windows", return_value=True)
        p.start()
        self.addCleanup(p.stop)

    def test_hauptweg_ruft_mkpfs_unpack_gar_nicht_erst(self) -> None:
        import os
        bild = self.leser.exfat_mit_doppelnamen(self.basis, "AAAAA")
        ziel = os.path.join(self.basis, "ziel")
        fenster = self.leser._Fenster()
        aufrufe: list = []
        # Ein mkpfs, das "Erfolg" meldet - so wie das echte, das die zweite Datei still ueber die erste schreibt.
        fenster._execute_mkpfs = lambda *a, **k: aufrufe.append(a) or True
        fenster._scandir_safe = lambda pfad: ["aaaaa"]
        ok = APP.PS5ConverterGUI._extract_inner_image(fenster, bild, ziel, "exfat", status_prefix="Test",
                                                      progress_start=0.0, progress_end=100.0)
        self.assertFalse(ok)
        self.assertEqual([], aufrufe, "mkpfs unpack haette die zweite Datei still ueberschrieben")
        self.assertIn("ufs2_extract.names_collide", fenster.protokoll)
        self.assertTrue(fenster._exfat_namen_abgelehnt)

    def test_eindeutige_namen_gehen_weiter_an_mkpfs(self) -> None:
        import os
        bild = self.leser.exfat_mit_doppelnamen(self.basis, "bbbbb")
        fenster = self.leser._Fenster()
        aufrufe: list = []
        fenster._execute_mkpfs = lambda *a, **k: aufrufe.append(a) or True
        fenster._scandir_safe = lambda pfad: ["x"]
        ok = APP.PS5ConverterGUI._extract_inner_image(fenster, bild, os.path.join(self.basis, "z"), "exfat",
                                                      status_prefix="Test", progress_start=0.0, progress_end=100.0)
        self.assertTrue(ok)
        self.assertEqual(1, len(aufrufe))
        self.assertFalse(fenster._exfat_namen_abgelehnt)

    def test_pkg_fenster_entpackt_nicht(self) -> None:
        import os
        from ps5_validator.utils import exfat_werkzeuge as ew
        from ps5_validator.utils import i18n
        bild = self.leser.exfat_mit_doppelnamen(self.basis, "aaaaa.")
        raus = os.path.join(self.basis, "raus")
        ok, text = ew.exfat_entpacken([str(PROJEKT)], bild, raus,
                                      t=lambda k, **w: i18n.translate("en", k, **w))
        self.assertFalse(ok)
        self.assertIn("aaaaa", text)
        self.assertFalse(os.path.exists(raus), "nichts entpackt")
        ok, text = ew.exfat_entpacken([str(PROJEKT)], self.leser.exfat_mit_doppelnamen(self.basis, "bbbbb"),
                                      os.path.join(self.basis, "raus2"))
        self.assertTrue(ok, text)

    def test_merker_wird_auch_bei_fruehem_ausstieg_zurueckgesetzt(self) -> None:
        fenster = self.leser._Fenster()
        fenster._exfat_namen_abgelehnt = True                       # aus einem frueheren Lauf
        fenster._extract_embedded_mkpfs = lambda: ""
        ok = APP.PS5ConverterGUI._extract_exfat_to_folder_mkpfs(
            fenster, "x.exfat", "ziel", status_prefix="T", log_prefix="T", progress_start=0.0, progress_end=1.0)
        self.assertFalse(ok)
        self.assertFalse(fenster._exfat_namen_abgelehnt)


if __name__ == "__main__":
    unittest.main()
