# -*- coding: utf-8 -*-
"""Gesamtpruefung 28.12.2026: Seite "PKG / FPKG" (K3), App installieren (K4), Einstellungen (K5), Ansicht KONSOLE (K6), Bibliothek (K7),
Sprachwechsel zusammengesetzter Zeilen (K8)."""
from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from unittest import mock

PROJEKT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJEKT))
sys.path.insert(0, str(PROJEKT / "tests"))

import pruefumgebung                                        # noqa: E402
pruefumgebung.umlenken("gp7_seite7")
import PS5ImageConverter_Pro_FINAL_revised as APP           # noqa: E402
from ps5_validator.ui import pkg_fpkg_seite, ps4_dump_image  # noqa: E402
from ps5_validator.ui import ps5_pkg_fenster as fz          # noqa: E402
from ps5_validator.utils import bibliothek_raster as raster  # noqa: E402
from ps5_validator.utils import i18n                        # noqa: E402
from ps5_validator.utils import ps5_pkg_werkzeug as wz      # noqa: E402
from ps5_validator.utils import umbeschriften               # noqa: E402
from test_pkg_plattform import cnt_paket, fih_paket         # noqa: E402

try:
    import tkinter as tk
    _WURZEL = tk._default_root or tk.Tk()
    _WURZEL.withdraw()
    _TK_DA = True
except Exception:  # noqa: BLE001
    _WURZEL = None
    _TK_DA = False


def _alle(widget) -> list:
    erg, stapel = [], [widget]
    while stapel:
        w = stapel.pop()
        erg.append(w)
        stapel.extend(w.winfo_children())
    return erg


def _warten(bedingung, grenze: float = 10.0) -> bool:
    ende = time.time() + grenze
    while not bedingung() and time.time() < ende:
        _WURZEL.update()
        time.sleep(0.02)
    return bool(bedingung())


def _text(widget) -> str:
    try:
        return str(widget.cget("text"))
    except tk.TclError:
        return ""


#: Das echte Einlesen des PS4-Bereichs; ``QuellfeldTests`` ersetzt es sonst.
_PS4_EINLESEN = ps4_dump_image.Ps4DumpImageFenster._einlesen


class _MitApp(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        if not _TK_DA:
            raise unittest.SkipTest("Keine Anzeige verfuegbar")
        cls.app = APP.PS5ConverterGUI(_WURZEL)
        if sys.platform != "win32":
            _WURZEL.deiconify()
            _WURZEL.update()

    def setUp(self) -> None:
        self.app._current_language = "de"
        self.addCleanup(setattr, self.app, "_current_language", "de")
        self.t = tempfile.mkdtemp(prefix="gp7_seite7_")
        self.addCleanup(shutil.rmtree, self.t, ignore_errors=True)

    def _wechseln(self, wurzel, sprache: str) -> None:
        """Wie ``_seiten_umbeschriften`` nach der Wahl einer anderen Sprache."""
        alt, self.app._current_language = self.app._current_language, sprache
        umbeschriften.nachziehen(wurzel, umbeschriften.Uebersetzer(i18n.STRINGS, alt, sprache))


class QuellfeldTests(_MitApp):
    """K3: STARTEN wandelte das vorige Paket um, waehrend im Quellfeld schon ein anderes stand."""

    def setUp(self) -> None:
        super().setUp()
        self.app._ansicht_setzen("umwandeln")
        self.app._pkg_fpkg_seite_verbergen()
        seite = getattr(self.app, pkg_fpkg_seite.SEITE_ATTRIBUT, None)
        if seite is not None:
            seite.rahmen.destroy()
            delattr(self.app, pkg_fpkg_seite.SEITE_ATTRIBUT)
        for schluessel, wert in ((pkg_fpkg_seite.EINST_BEREICH, ""), (fz.EINST_BIBLIOTHEK, []), (fz.EINST_ZIEL, "")):
            self.app._save_setting(schluessel, wert)
        self.unlesbar: set = set()
        self.dialoge: list = []

        def lesen(_werkzeug, pfad, _arbeit=None, **_k):
            if pfad in self.unlesbar:
                raise wz.Fehler("kaputt")
            return wz.PaketInfo(pfad=pfad, groesse=1 << 20, typ="FullDebug", content_id="EP0000-PPSA00001_00-TESTTESTTESTTEST",
                                title_id="PPSA00001", titel=os.path.basename(pfad), param={"contentVersion": "01.000.000"})
        for p in (mock.patch.object(pkg_fpkg_seite.PkgFpkgSeite, "_VORBAU_NACH_MS", 600000),
                  mock.patch.object(fz.Ps5PkgFenster, "_werkzeug", return_value="werkzeug"),
                  mock.patch.object(fz.Ps5PkgFenster, "_werkzeug_forge", return_value=""),
                  mock.patch.object(wz, "dotnet_ordner", return_value="dotnet"),
                  mock.patch.object(wz, "lesen", side_effect=lesen),
                  mock.patch.object(ps4_dump_image.Ps4DumpImageFenster, "_einlesen"),
                  *(mock.patch.object(m.messagebox, art, side_effect=lambda *a, **_k: self.dialoge.append(a[1]))
                    for m in (fz, ps4_dump_image) for art in ("showinfo", "showerror", "showwarning"))):
            p.start()
            self.addCleanup(p.stop)
        self.app._show_pkg_fpkg_seite()
        _WURZEL.update()
        self.seite = getattr(self.app, pkg_fpkg_seite.SEITE_ATTRIBUT)

    def _paket(self, name: str, bauer=fih_paket) -> str:
        return os.path.normpath(bauer(os.path.join(self.t, name)))

    def _ps5(self, *pfade):
        """Waehlt die Pakete nacheinander und liefert das Fenster mit einem Merkzettel statt des Auftrags."""
        for pfad in pfade:
            self.seite.quelle_waehlen([pfad])
            f = getattr(self.app, fz.FENSTER_ATTRIBUT)
            self.assertTrue(_warten(lambda: f._z["lesen_laeuft"] == 0 and not f._z["gelesen"]))
        f.aktion_var.set(fz.AKTION_PRUEFEN)
        self.auftraege: list = []
        f._job_starten = lambda art, _ziel, info, *_r, **_k: self.auftraege.append((art, info.pfad))
        f._pruefung_laeuft = lambda _info: False
        return f

    def test_ein_gewaehltes_paket_startet_wie_bisher(self) -> None:
        a = self._paket("a.pkg")
        f = self._ps5(a)
        f._starten()
        self.assertEqual([("pruefen", a)], self.auftraege)

    def test_getippter_pfad_ohne_eingabetaste_startet_nicht_das_vorige_paket(self) -> None:
        a, b = self._paket("a.pkg"), self._paket("b.pkg")
        f = self._ps5(a)
        self.seite.quelle_var.set(b)
        f._starten()
        self.assertEqual([], self.auftraege, "gestartet wuerde das vorige Paket")
        self.assertTrue(_warten(lambda: f.aktuell is not None and f.aktuell.pfad == b), "die neue Quelle ist jetzt eingelesen")
        f._starten()
        self.assertEqual([("pruefen", b)], self.auftraege, "der zweite Druck nimmt, was im Feld steht")

    def test_leeres_feld_startet_nichts_und_sagt_warum(self) -> None:
        f = self._ps5(self._paket("a.pkg"))
        self.seite.quelle_var.set("")
        f._starten()
        self.assertEqual([], self.auftraege)
        self.assertEqual(self.app._t("pkg_fpkg_seite.feld_leer"), self.seite._hinweis_text)

    def test_waehrend_des_einlesens_startet_nichts(self) -> None:
        a, b = self._paket("a.pkg"), self._paket("b.pkg")
        f = self._ps5(a)
        with mock.patch.object(f, "_lesen_starten"):
            self.seite.quelle_waehlen([b])
        f._z["lesen_laeuft"] += 1
        try:
            f._starten()
        finally:
            f._z["lesen_laeuft"] -= 1
        self.assertEqual([], self.auftraege)
        self.assertEqual([], self.dialoge, "nur die Statuszeile, kein Fenster")

    def test_unlesbares_paket_startet_nicht_das_vorige(self) -> None:
        a, b = self._paket("a.pkg"), self._paket("b.pkg")
        self.unlesbar.add(b)
        f = self._ps5(a, b)
        self.dialoge.clear()
        f._starten()
        self.assertEqual([], self.auftraege)
        self.assertEqual([self.app._t("ps5pkg.wahl_unlesbar", name="b.pkg")], self.dialoge)

    def test_nach_aktualisieren_gilt_das_jetzt_lesbare_paket_im_feld(self) -> None:
        a, b = self._paket("a.pkg"), self._paket("b.pkg")
        self.unlesbar.add(b)
        f = self._ps5(a, b)
        self.unlesbar.discard(b)
        self.dialoge.clear()
        f._lesen_starten([a, b], waehlen=a)                  # wie AKTUALISIEREN: a ist noch das gewaehlte
        self.assertTrue(_warten(lambda: f.aktuell is not None and f.aktuell.pfad == b))
        f._starten()
        self.assertEqual([("pruefen", b)], self.auftraege)
        self.assertEqual([], self.dialoge)

    def test_klick_in_der_liste_gilt_und_steht_im_feld(self) -> None:
        a, b = self._paket("a.pkg"), self._paket("b.pkg")
        self.unlesbar.add(b)
        f = self._ps5(a, b)
        f.liste.selection_set(a)
        f._liste_bedient()
        self.assertEqual(a, self.seite.quelle_var.get())
        f._starten()
        self.assertEqual([("pruefen", a)], self.auftraege)

    def _langsam(self, pfad: str) -> threading.Event:
        """Das Paket ``pfad`` ist erst gelesen, wenn das Ereignis gesetzt ist."""
        frei, wie_bisher = threading.Event(), wz.lesen.side_effect

        def lesen(werkzeug, p, *a, **k):
            if p == pfad:
                frei.wait(20)
            return wie_bisher(werkzeug, p, *a, **k)
        wz.lesen.side_effect = lesen
        self.addCleanup(frei.set)
        return frei

    def test_das_zuletzt_gewaehlte_gilt_auch_wenn_ein_frueheres_spaeter_gelesen_ist(self) -> None:
        a, b, c = (self._paket(n) for n in ("a.pkg", "b.pkg", "c.pkg"))
        for name, wahl in (("Feld", c), ("Liste", a)):
            with self.subTest(weg=name):
                f = self._ps5(a)
                frei = self._langsam(b)
                self.seite.quelle_waehlen([b])
                if name == "Feld":
                    self.seite.quelle_waehlen([c])
                    self.assertTrue(_warten(lambda: f.aktuell is not None and f.aktuell.pfad == c))
                else:
                    f.liste.selection_set(a)
                    f._liste_bedient()
                    _WURZEL.update()
                frei.set()
                self.assertTrue(_warten(lambda: f._z["lesen_laeuft"] == 0 and not f._z["gelesen"]))
                _WURZEL.update()
                self.assertIn(b, [i.pfad for i in f.pakete], "gelesen und in der Liste ist es trotzdem")
                self.assertEqual(wahl, self.seite.quelle_var.get())
                self.assertEqual(wahl, f.aktuell.pfad)
                self.assertEqual((wahl,), f.liste.selection())
                f._starten()
                self.assertEqual([("pruefen", wahl)], self.auftraege)

    def _entfernen(self, f, *pfade) -> None:
        opt = fz.opt
        werte = {schluessel: f._einstellung(schluessel, vorgabe) for schluessel, vorgabe in opt.STANDARD.items()}
        werte[opt.ORDNER] = []
        f.optionen_anwenden(werte, dict(werte), list(pfade), [])

    def test_in_den_optionen_entfernt_zieht_das_feld_nach(self) -> None:
        a, b = self._paket("a.pkg"), self._paket("b.pkg")
        f = self._ps5(a, b)
        self._entfernen(f, b)
        self.assertEqual(a, f.aktuell.pfad)
        self.assertEqual(a, self.seite.quelle_var.get(), "Das Feld zeigt das entfernte Paket, gestartet wuerde das andere.")
        f._starten()
        self.assertEqual([("pruefen", a)], self.auftraege)
        self.auftraege.clear()
        self._entfernen(f, a)
        self.assertIsNone(f.aktuell)
        self.assertEqual("", self.seite.quelle_var.get())
        f._starten()
        self.assertEqual([], self.auftraege)

    def test_ein_anderes_entferntes_paket_laesst_das_feld_stehen(self) -> None:
        a, b = self._paket("a.pkg"), self._paket("b.pkg")
        f = self._ps5(a, b)
        self._entfernen(f, a)
        self.assertEqual(b, self.seite.quelle_var.get())
        self.assertEqual(b, f.aktuell.pfad)

    def test_ps4_waehrend_eines_auftrags_gewaehlt_wird_danach_eingelesen(self) -> None:
        a, b = self._paket("a4.pkg", cnt_paket), self._paket("b4.pkg", cnt_paket)
        self.seite.quelle_waehlen([a])
        _WURZEL.update()
        f = getattr(self.app, ps4_dump_image.FENSTER_ATTRIBUT)
        gelesen, belegt, zeilen = [], [True], []
        with mock.patch.object(f, "_einlesen", lambda: _PS4_EINLESEN(f)), mock.patch.object(f, "_frei", lambda: not belegt[0]), \
                mock.patch.object(f, "_quellen", lambda: gelesen.append(f.quelle_var.get())), \
                mock.patch.object(f, "_protokoll", lambda text: zeilen.append(text)), \
                mock.patch.object(f, "_gewaehlt") as alte_liste:
            self.seite.quelle_waehlen([b])
            self.seite.quelle_waehlen([b])
            self.assertEqual([], gelesen)
            self.assertEqual(1, zeilen.count(self.app._t("ps4dib.quelle_wartet")), "einmal sagen, nicht bei jeder Wahl")
            belegt[0] = False
            f._starten()                                       # noch vor dem naechsten Takt
            alte_liste.assert_not_called()
            self.assertEqual([b], gelesen)
            belegt[0] = True
            self.seite.quelle_waehlen([a])
            belegt[0] = False
            self.assertTrue(_warten(lambda: gelesen == [b, a], 5.0), "Der Takt holt das Einlesen nach.")
            self.assertFalse(f._einlesen_offen)

    def test_ps4_bereich_startet_nicht_die_vorige_quelle(self) -> None:
        a, b = self._paket("a4.pkg", cnt_paket), self._paket("b4.pkg", cnt_paket)
        self.seite.quelle_waehlen([a])
        _WURZEL.update()
        f = getattr(self.app, ps4_dump_image.FENSTER_ATTRIBUT)
        self.assertEqual(a, f.quelle_var.get())
        self.seite.quelle_var.set(b)
        with mock.patch.object(f, "_frei", return_value=True), mock.patch.object(f, "_quelle_gewaehlt", create=True) as weiter:
            f._starten()
        weiter.assert_not_called()
        self.assertEqual(b, f.quelle_var.get(), "die neue Quelle ist uebernommen, gestartet wird beim naechsten Druck")

    def test_die_zeile_erkannt_folgt_der_sprache(self) -> None:
        """K8: Sie ist zusammengesetzt - nach dem Wechsel stand sie weiter in der alten Sprache da."""
        self.seite.quelle_waehlen([self._paket("a.pkg")])
        _WURZEL.update()
        self.assertTrue(self.seite._hinweis_text)
        vorher = self.seite._hinweis_text
        for sprache in ("en", "es", "it", "fr"):
            self._wechseln(self.seite.rahmen, sprache)
            with self.subTest(sprache=sprache):
                texte = [_text(w) for w in _alle(self.seite.rahmen)]
                self.assertNotIn(vorher, texte)
                anfang = i18n.STRINGS["pkg_fpkg_seite.detected"][sprache].split("{")[0]
                self.assertTrue([t for t in texte if t.startswith(anfang)], texte)


class AppInstallierenTests(_MitApp):
    """K4: Nach "Pruefen" geaenderte Felder galten nicht - installiert wurde die alte Adresse."""

    def _fenster(self):
        vorher = set(_WURZEL.winfo_children())
        self.app._show_app_install()
        win = next(w for w in _WURZEL.winfo_children() if w not in vorher and isinstance(w, tk.Toplevel))
        self.addCleanup(lambda: win.winfo_exists() and win.destroy())
        win.update_idletasks()
        zeilen = {}
        for w in _alle(win):
            if isinstance(w, tk.Label) and _text(w):
                feld = next((k for k in _alle(w.master) if isinstance(k, tk.Entry)), None)
                if feld is not None:
                    zeilen.setdefault(_text(w), feld)
        knopf = {_text(w): w for w in _alle(win) if callable(getattr(w, "invoke", None)) or hasattr(w, "_command")}
        return win, zeilen, knopf

    @staticmethod
    def _druecken(knopf) -> None:
        (knopf._command if hasattr(knopf, "_command") else knopf.invoke)()

    def test_die_adresse_im_feld_wird_installiert(self) -> None:
        t = self.app._t
        _win, zeilen, knopf = self._fenster()
        for art in _alle(_win):
            if isinstance(art, tk.Radiobutton) and str(art.cget("value")) == APP.app_install.ART_DEEPLINK:
                art.invoke()

        def setzen(schluessel, wert):
            feld = zeilen[t(schluessel)]
            feld.delete(0, "end")
            feld.insert(0, wert)
        setzen("appinstall.titleid_label", "FAKE00001")
        setzen("appinstall.name_label", "Probe")
        setzen("appinstall.uri_label", "http://alt.test/")
        setzen("appinstall.ip_label", "konsole.test")
        gesendet: list = []
        fertig = []
        with mock.patch.object(APP.messagebox, "askyesno", return_value=True), \
                mock.patch.object(APP.messagebox, "showwarning") as warnung, \
                mock.patch.object(APP.app_install, "payload_finden", return_value=__file__), \
                mock.patch.object(self.app, "_ampr_ftp_connect", return_value=mock.Mock()), \
                mock.patch.object(self.app, "_appinstall_uebertragen",
                                  side_effect=lambda _ftp, angaben, *_a: (gesendet.append(angaben), fertig.append(1))):
            self._druecken(knopf[t("appinstall.action_check")])
            setzen("appinstall.uri_label", "http://neu.test/")
            self._druecken(knopf[t("appinstall.action_install")])
            self.assertTrue(_warten(lambda: bool(fertig)), warnung.call_args)
        self.assertIn("http://neu.test/", json.dumps(vars(gesendet[0]), default=str))
        self.assertNotIn("alt.test", json.dumps(vars(gesendet[0]), default=str))

    def test_ungueltig_geaendertes_feld_wird_nicht_installiert(self) -> None:
        t = self.app._t
        win, zeilen, knopf = self._fenster()
        for art in _alle(win):
            if isinstance(art, tk.Radiobutton) and str(art.cget("value")) == APP.app_install.ART_DEEPLINK:
                art.invoke()
        for schluessel, wert in (("titleid", "FAKE00001"), ("name", "Probe"), ("uri", "http://alt.test/")):
            zeilen[t("appinstall.%s_label" % schluessel)].insert(0, wert)
        with mock.patch.object(APP.messagebox, "askyesno", return_value=True) as frage, \
                mock.patch.object(APP.messagebox, "showwarning") as warnung:
            self._druecken(knopf[t("appinstall.action_check")])
            zeilen[t("appinstall.titleid_label")].delete(0, "end")
            self._druecken(knopf[t("appinstall.action_install")])
        frage.assert_not_called()
        warnung.assert_called_once()


class KonsoleUndBibliothekTests(_MitApp):
    def test_der_knopf_der_offenen_seite_bleibt_nach_dem_designwechsel_hervorgehoben(self) -> None:
        """K6: ``_apply_theme`` faerbte alle Knoepfe der Ansicht KONSOLE als "nicht gewaehlt"."""
        self.app._ansicht_setzen("konsole")
        self.addCleanup(self.app._ansicht_setzen, "umwandeln")
        self.app._konsole_seite_setzen("webkit")
        self.app._apply_theme(self.app._current_theme)
        c = self.app._COLORS
        gewaehlt = [s for k, s in self.app._konsole_knoepfe if str(k._bg) == c["fg_accent"]]
        self.assertEqual([self.app._KONSOLE_SEITENBAU["webkit"][2]], gewaehlt)

    def test_die_liste_nennt_ein_spiel_ohne_titel_wie_die_karte(self) -> None:
        """K7: Die Karte zeigte den Ordnernamen, die Liste nur "–"."""
        quelle = (PROJEKT / "PS5ImageConverter_Pro_FINAL_revised.py").read_text(encoding="utf-8")
        anfang = quelle.index("def _apply_filter(*, fortschritt=None)")
        self.assertIn("_karten_titel(item, meta), meta.get(\"title_id\"", quelle[anfang:anfang + 3500])


class SuchfeldTests(_MitApp):
    """K2: Der Hinweis im Suchfeld der Bibliothek war bei schmalem Fenster mitten im Buchstaben abgeschnitten."""

    def test_der_hinweis_wird_nach_ganzen_woertern_gekuerzt(self) -> None:
        eltern = tk.Frame(_WURZEL)
        self.addCleanup(eltern.destroy)
        zeichner = raster.Zeichner(_WURZEL, lambda: self.app._COLORS, APP.UI_SCHRIFT, APP.pt)
        feld = raster.SuchFeld(eltern, zeichner, tk.StringVar(master=_WURZEL), "Titel, Title-ID, Content-ID oder Pfad")
        ganz = zeichner.messen("eingabe", "Titel, Title-ID, Content-ID oder Pfad")
        for breite, voll in ((ganz + 5, True), (ganz - 5, False), (ganz // 2, False), (ganz + 5, True)):
            with self.subTest(breite=breite), mock.patch.object(feld.eingabe, "winfo_width", return_value=breite):
                feld._platzhalter_einpassen()
                text = str(feld._platz.cget("text"))
                self.assertLessEqual(zeichner.messen("eingabe", text), breite)
                self.assertEqual(voll, text == "Titel, Title-ID, Content-ID oder Pfad", text)
                self.assertTrue(voll or text.endswith("…"), text)
        self.assertTrue(feld.eingabe.bind("<Configure>"), "beim Aendern der Breite neu einpassen")


class SpracheTests(_MitApp):
    """K8: zusammengesetzte Zeilen beim Sprachwechsel."""

    def test_die_zeile_unter_downloads(self) -> None:
        vorher = set(_WURZEL.winfo_children())
        self.app._show_downloads_manager()
        win = next(w for w in _WURZEL.winfo_children() if w not in vorher and isinstance(w, tk.Toplevel))
        self.addCleanup(lambda: win.winfo_exists() and win.destroy())
        from ps5_validator.utils import ps5_downloads
        namen = {"update": ps5_downloads.ORDNER_UPDATE, "patch": ps5_downloads.ORDNER_PATCH}
        for sprache in ("en", "es", "it", "fr", "de"):
            self._wechseln(win, sprache)
            with self.subTest(sprache=sprache):
                self.assertIn(self.app._t("downloads.subtitle", **namen), [_text(w) for w in _alle(win)])

    def test_die_zeile_aenderungen_im_fenster_abbild_bearbeiten(self) -> None:
        win = APP.abbild_bearbeiten_fenster.oeffnen(self.app, APP.UI_SCHRIFT, APP.MONO_SCHRIFT, APP.pt)
        self.addCleanup(lambda: win.winfo_exists() and win.destroy())
        for sprache in ("en", "es", "it", "fr", "de"):
            self._wechseln(win, sprache)
            with self.subTest(sprache=sprache):
                self.assertEqual(self.app._t("bearbeiten.zaehler", n=0, offen=0), win._bearbeiten.zaehler_var.get())


if __name__ == "__main__":
    unittest.main()
