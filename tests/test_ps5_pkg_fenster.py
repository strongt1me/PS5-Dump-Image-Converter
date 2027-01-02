# -*- coding: utf-8 -*-
"""Das Fenster „PS5 PKG Dump & Image Converter“ (``ui/ps5_pkg_fenster.py``, seit v1.9.71) - am wirklichen Programm.

Das Werkzeug ``ffpfsc-pkg-tool`` wird durch Attrappen ersetzt (Paket lesen, pruefen, entpacken); der echte Ablauf
wurde am 09.10.2026 mit einem 528-MB-PS5-Paket von Hand gemessen: Pruefen 0,8 s, Extrahieren 193 Dateien,
Umwandeln zu .ffpfsc ueber Aufgabe 1 in 52 s (416,8 MB, Aufgabe 1 meldet Erfolg).
"""
from __future__ import annotations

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
if str(PROJEKT) not in sys.path:
    sys.path.insert(0, str(PROJEKT))

import pruefumgebung                                        # noqa: E402
pruefumgebung.umlenken("ps5pkgfenster")

import PS5ImageConverter_Pro_FINAL_revised as APP           # noqa: E402
from ps5_validator.ui import ps5_pkg_fenster as fz          # noqa: E402
from ps5_validator.utils import ps5_pkg_optionen as opt     # noqa: E402
from ps5_validator.utils import ps5_pkg_werkzeug as wz      # noqa: E402
from ps5_validator.utils.i18n import STRINGS                # noqa: E402

try:
    import tkinter as tk
    _WURZEL = tk._default_root or tk.Tk()
    _WURZEL.withdraw()
    _TK_DA = True
except Exception:  # noqa: BLE001
    _WURZEL = None
    _TK_DA = False


def _pumpen(sekunden: float) -> None:
    ende = time.time() + sekunden
    while time.time() < ende:
        _WURZEL.update()
        time.sleep(0.02)


def _alle_kinder(widget):
    """Alle Nachkommen eines Widgets, rekursiv."""
    for kind in widget.winfo_children():
        yield kind
        yield from _alle_kinder(kind)


def _warten(bedingung, grenze: float = 15.0) -> bool:
    ende = time.time() + grenze
    while not bedingung() and time.time() < ende:
        _WURZEL.update()
        time.sleep(0.02)
    return bool(bedingung())


def _rollbares_canvas(widget) -> "tk.Canvas | None":
    """Sucht rekursiv das Canvas aus ``_build_scrollable_body`` (erkennbar an ``yscrollcommand``).

    Eine runde Karte (``pw.Karte``) zeichnet ihre Ecken selbst oft ueber ein eigenes,
    viel kleineres Canvas - ohne den Filter auf ``yscrollcommand`` faende eine
    Tiefensuche zuerst eines von denen.
    """
    if isinstance(widget, tk.Canvas) and str(widget.cget("yscrollcommand")):
        return widget
    for kind in widget.winfo_children():
        treffer = _rollbares_canvas(kind)
        if treffer is not None:
            return treffer
    return None


def _schleife(grenze: float, bis=None) -> None:
    """Eine echte Hauptschleife fuer hoechstens ``grenze`` Sekunden.

    Rueckrufe aus Arbeitsfaeden (``root.after``, etwa ``_im_hauptfaden`` fuer Rueckfragen) kommen nur an, solange
    wirklich eine Hauptschleife laeuft - ``update()`` allein genuegt nicht (siehe test_webkit_seite).
    """
    ende = time.monotonic() + grenze

    def _takt() -> None:
        if (bis is not None and bis()) or time.monotonic() > ende:
            _WURZEL.quit()
        else:
            _WURZEL.after(10, _takt)

    _WURZEL.after(0, _takt)
    _WURZEL.mainloop()


def _ende(f, grenze: float = 20.0) -> bool:
    """Wartet in einer echten Hauptschleife, bis der Auftrag des Fensters zu Ende ist."""
    _schleife(grenze, bis=lambda: f._job is None)
    return f._job is None


def _info(name: str, titel: str, title_id: str, groesse: int = 2 * 1024 ** 3, pfad: str = "") -> "wz.PaketInfo":
    return wz.PaketInfo(pfad=pfad or name, groesse=groesse, typ="FullDebug", content_id="EP0000-%s_00-TESTTESTTESTTEST" % title_id,
                        title_id=title_id, titel=titel,
                        param={"contentVersion": "01.000.000", "conceptId": "1", "applicationCategoryType": 0})


@unittest.skipUnless(_TK_DA, "ohne Anzeige kein Fenster")
class FensterTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls) -> None:
        cls.app = APP.PS5ConverterGUI(_WURZEL)
        cls.app._current_language = "de"
        # Unter Windows holt das Maximieren beim Start das versteckte Fenster hervor; Linux kennt den Zustand nicht, dort blieb
        # es unsichtbar und die Pruefungen massen nichts.
        if sys.platform != "win32":
            _WURZEL.deiconify()
            _WURZEL.update()

    def setUp(self) -> None:
        # Volllauf 01.11.2026: Das Programm maximiert die Wurzel; minimiert sie Windows waehrend des Laufs (Desktop
        # anzeigen), liegt die Seite bei -32000 und die Knopfleiste wird nie gesetzt (Startknopf bei 0).
        if _WURZEL.state() == "iconic":
            _WURZEL.deiconify()
            _pumpen(0.2)
        self.app._current_language = "de"
        self.ordner = tempfile.mkdtemp(prefix="ps5pkg_test_")
        self.addCleanup(lambda: APP._rmtree_force(self.ordner, ignore_errors=True))
        self.pakete = {}
        for name, titel, tid, groesse in (("alpha.pkg", "Alpha Spiel", "PPSA00001", 2 * 1024 ** 3),
                                          ("beta.pkg", "Beta Rennen", "PPSA00002", 700 * 1024 ** 2)):
            pfad = os.path.join(self.ordner, name)
            Path(pfad).write_bytes(b"pkg")
            self.pakete[pfad] = _info(name, titel, tid, groesse, pfad)
        stuetzen = (
            mock.patch.object(fz.Ps5PkgFenster, "_werkzeug", return_value="werkzeug"),
            mock.patch.object(wz, "dotnet_ordner", return_value="dotnet"),
            mock.patch.object(wz, "lesen", side_effect=lambda w, p, a=None, **k: self.pakete[p]),
        )
        for s in stuetzen:
            s.start()
            self.addCleanup(s.stop)
        self.dialoge: dict[str, list] = {"info": [], "fehler": [], "frage": []}
        for name, ziel, antwort in (("showinfo", "info", None), ("showerror", "fehler", None), ("askyesno", "frage", True)):
            m = mock.patch.object(fz.messagebox, name, side_effect=lambda *a, _z=ziel, _r=antwort, **k: (
                self.dialoge[_z].append(a), _r)[1])
            m.start()
            self.addCleanup(m.stop)
        # Die Einstellungen des Fensters stehen im umgelenkten Ordner - frueher gespeichertes soll nichts vorgeben.
        # Die Tests dieser Klasse pruefen Lesen, Pruefen, Entpacken und den Weg ueber Aufgabe 1 (LibProsperoPkg). Gebaut wird seit
        # 17.11.2026 nur noch mit Dump Forge (die Forge-Tests stehen in ``test_ps5_pkg_forge.py``).
        for schluessel, wert in ((fz.EINST_AKTION, fz.AKTION_UMWANDELN), (fz.EINST_FORMAT, "ffpfsc"),
                                 (fz.EINST_BIBLIOTHEK, []), (fz.EINST_ZIEL, "")):
            self.app._save_setting(schluessel, wert)
        # Ein Paket schreibt Dump Forge seit 17.11.2026 im Strom in ein Abbild (``_abbild_direkt_moeglich``); die Tests dieser
        # Klasse pruefen das Entpacken in den Arbeitsordner und die Uebergabe an Aufgabe 1 - das gilt weiter, wenn der Einbau
        # angehakt ist oder Dump Forge fehlt (der Strom hat seine Tests in ``test_ps5_pkg_forge.py``).
        m = mock.patch.object(fz.Ps5PkgFenster, "_abbild_direkt_moeglich", return_value=False)
        m.start()
        self.addCleanup(m.stop)
        # Keine echte Befehlszeile von Dump Forge: Die Pruefung der Quelle (Karte der Seite) startete sonst bei jeder Wahl einen
        # Prozess, der beim Schliessen des Fensters mitten im Lesen beendet wird (Fehler im Lesefaden des Prozesses).
        m = mock.patch.object(fz.Ps5PkgFenster, "_werkzeug_forge", return_value="")
        m.start()
        self.addCleanup(m.stop)
        self.f = fz.oeffnen(self.app, APP.UI_SCHRIFT, APP.MONO_SCHRIFT, APP.pt)
        self.addCleanup(self._schliessen)

    def _schliessen(self) -> None:
        try:
            if self.f.win.winfo_exists():
                self.f._job = None
                self.f._uebergabe = None
                self.f.win.destroy()
        except tk.TclError:
            pass
        _pumpen(0.05)

    def _laden(self, *namen: str) -> None:
        pfade = [p for p in self.pakete if os.path.basename(p) in namen] or list(self.pakete)
        self.f._pakete_hinzufuegen(pfade, waehlen=True)
        self.assertTrue(_warten(lambda: len(self.f.pakete) == len(pfade) and self.f.aktuell is not None))
        # STARTEN ist gesperrt, solange die Pruefung der Karte im Hintergrund liest (``_pruefung_laeuft``, 19.11.2026): abwarten.
        self.assertTrue(_warten(lambda: not self.f._pruefung_laeuft(self.f.aktuell) and not self.f._pruefung_war),
                        "die Pruefung der Karte wurde nicht fertig (und der Takt hat STARTEN noch nicht freigegeben)")

    # ---------------- Aufbau ----------------
    def test_das_fenster_hat_alle_seiten_und_das_auswahlfeld_mit_formaten_und_aktionen(self) -> None:
        f = self.f
        self.assertEqual({"umwandeln", "bibliothek", "extras"}, set(f.seiten))
        self.assertEqual([".ffpkg", ".ffpfsc", ".ffpfs",
                          ".exFAT", ".pkg", "Extrahieren", "Prüfen",
                          "Auf die PS5 entpacken"], list(f.format_box.values))
        self.assertEqual(".ffpfsc", f.format_var.get())
        self.assertFalse(hasattr(f, "_aktion_knoepfe"), "Die Zeile AKTION ist entfallen.")
        self.assertEqual("ffpfsc", f.format_schluessel)
        self.assertEqual("umwandeln", f.aktion_var.get())

    def test_die_seite_extras_rollt_statt_abzuschneiden(self) -> None:
        """Nutzerbefund 18.10.2026: vier Karten stapeln sich auf "Extras" - bei

        kleineren Fenstern reichten sie ueber den sichtbaren Bereich hinaus,
        ohne jede Moeglichkeit zu rollen (der Entpacken-Knopf, der ganze
        Aufbauen-Bereich der dritten Karte und die vierte Karte waren nicht
        erreichbar). Seitdem baut ``_seite_extras`` den Inhalt in ein Canvas
        aus ``_build_scrollable_body``.
        """
        f = self.f
        f._seite_zeigen("extras")
        _pumpen(0.05)
        seite = f.seiten["extras"]
        canvas = _rollbares_canvas(seite)
        self.assertIsNotNone(canvas, "Die Seite Extras hat kein rollbares Canvas.")
        seite.update_idletasks()
        region = canvas.bbox("all")
        self.assertIsNotNone(region)
        self.assertGreater(region[3] - region[1], canvas.winfo_height(),
                           "Vier Karten sollten den sichtbaren Bereich im Testfenster ueberragen.")

    def test_die_seite_umwandeln_rollt_nicht_das_protokoll_nimmt_die_restliche_hoehe(self) -> None:
        """Nutzerwunsch 31.10.2026: Die Seite PS5 PKG rollt nicht mehr; das Protokoll wird kuerzer, damit alles Platz hat."""
        f = self.f
        f._seite_zeigen("umwandeln")
        _pumpen(0.05)
        seite = f.seiten["umwandeln"]
        seite.update_idletasks()
        self.assertIsNone(_rollbares_canvas(seite), "Die Seite Umwandeln hat kein rollbares Canvas mehr.")
        self.assertTrue(str(f.spalte_rechts).startswith(str(seite) + "."))
        self.assertTrue(f.protokoll.winfo_ismapped())
        self.assertEqual(f.protokoll.pack_info().get("expand"), True, "Das Protokoll nimmt die uebrige Hoehe.")

    def test_die_seite_bibliothek_rollt_statt_abzuschneiden(self) -> None:
        """Nutzerbefund 18.10.2026, erweiterte Suche: COVER+TECH in der schmalen rechten

        Spalte (420 px) reichten ebenso ueber den sichtbaren Bereich hinaus.
        """
        f = self.f
        f._seite_zeigen("bibliothek")
        _pumpen(0.3)
        seite = f.seiten["bibliothek"]
        seite.update_idletasks()
        canvas = _rollbares_canvas(seite)
        self.assertIsNotNone(canvas, "Die Seite Bibliothek hat kein rollbares Canvas.")
        # Feste, niedrige Hoehe der Rollflaeche: Auf einem hohen Schirm passte sonst alles hinein, und es gaebe nichts zu rollen.
        canvas.configure(height=300)
        canvas.pack_configure(expand=False, fill="x")
        _pumpen(0.2)
        region = canvas.bbox("all")
        self.assertIsNotNone(region)
        self.assertGreater(region[3] - region[1], canvas.winfo_height(),
                           "COVER+TECH sollten den sichtbaren Bereich im Testfenster ueberragen.")

    def test_ein_zweites_oeffnen_holt_das_offene_fenster(self) -> None:
        zweites = fz.oeffnen(self.app, APP.UI_SCHRIFT, APP.MONO_SCHRIFT, APP.pt)
        self.assertIs(self.f, zweites)

    def test_arbeitsordner_ohne_eigene_einstellung_bleibt_wie_bisher(self) -> None:
        """Nutzerwunsch: der Temp-Ordner der Optionen wirkt nur bei Bedarf - leer aendert nichts."""
        self.app._save_setting(opt.TEMP_ORDNER, "")
        with mock.patch.object(self.app, "_get_runtime_temp_dir", return_value=self.ordner):
            self.assertEqual(self.ordner, self.f._arbeitsordner())

    def test_arbeitsordner_nimmt_den_eigenen_temp_ordner_wenn_er_da_ist(self) -> None:
        eigener = tempfile.mkdtemp(prefix="ps5pkg_eigenertemp_", dir=self.ordner)
        self.app._save_setting(opt.TEMP_ORDNER, eigener)
        with mock.patch.object(self.app, "_get_runtime_temp_dir", return_value=self.ordner):
            self.assertEqual(eigener, self.f._arbeitsordner())

    def test_arbeitsordner_faellt_zurueck_wenn_der_eigene_temp_ordner_fehlt(self) -> None:
        """Z. B. ein abgezogener USB-Stick - der Temp-Ordner der Optionen darf nie einen Absturz ausloesen."""
        self.app._save_setting(opt.TEMP_ORDNER, os.path.join(self.ordner, "gibt-es-nicht"))
        with mock.patch.object(self.app, "_get_runtime_temp_dir", return_value=self.ordner):
            self.assertEqual(self.ordner, self.f._arbeitsordner())

    def test_kein_menueeintrag_mehr_unter_weitere_tools(self) -> None:
        """Bis zum 12.10.2026 abends stand hier ein eigener Knopf; seitdem ist "FPKG" eine Unterseite von
        Aufgabe 7 "PKG / FPKG" in der Seitenleiste UMWANDELN (``ui/pkg_fpkg_seite.py``, Nutzerwunsch)."""
        paare = dict(self.app._MORE_TOOLS_ENTRIES)
        self.assertNotIn("titlebar.ps5pkg", paare)
        self.assertNotIn("titlebar.ps5pkg", STRINGS)
        self.assertTrue(callable(getattr(self.app, "_show_ps5_pkg_converter")))
        with mock.patch.object(fz, "oeffnen") as oeffnen:
            self.app._show_ps5_pkg_converter()
        oeffnen.assert_called_once()

    def test_knopfleiste_steht_buendig_mit_den_karten(self) -> None:
        """13.10.2026 (Bild des Nutzers): "Umwandlung starten" und "Abbrechen" ragten links ueber die Karten hinaus."""
        f = self.f
        f.win.update_idletasks()
        _pumpen(0.3)
        seite_x = f.seiten["umwandeln"].winfo_rootx()
        # Seit 30.10.2026 gibt es keine Leiste links mehr (Reiter stehen oben): Die Knoepfe stehen an der linken Kante
        # der Karten und nicht links davon.
        for knopf in (f.start_knopf, f.abbrechen_knopf):
            self.assertGreaterEqual(knopf.winfo_rootx(), seite_x - 4, "Der Knopf ragt links ueber die Karten hinaus.")
        self.assertLessEqual(abs(f.start_knopf.winfo_rootx() - seite_x), 4,
                             "Der Startknopf steht nicht an der linken Kante der Karten.")
        self.assertGreater(f.abbrechen_knopf.winfo_rootx(), f.start_knopf.winfo_rootx())

    def test_die_reiter_zeigen_nur_umwandeln_und_optionen(self) -> None:
        """Nutzerwunsch 30.10.2026: Bibliothek und Extras erscheinen nicht mehr - nur der Reiter fehlt, die Seiten
        und ihr Code bleiben (``SICHTBARE_REITER``), damit sich beides leicht zurueckholen laesst."""
        f = self.f
        self.assertEqual((), fz.SICHTBARE_REITER, "Keine Reiterzeile mehr: Die Seite ist eine Spalte wie Aufgabe 1 bis 6.")
        self.assertEqual({}, f._nav)
        with mock.patch.object(fz.optionen_ui, "oeffnen") as oeffnen:
            f.protokoll_menue.invoke(f._menue_eintraege["optionen"])
        oeffnen.assert_called_once_with(f)
        self.assertEqual({"umwandeln", "bibliothek", "extras"}, set(f.seiten), "Die Seiten werden weiter gebaut.")
        for name in ("_seite_bibliothek", "_seite_extras", "_dds_konvertieren", "_exfat_reparieren",
                     "_exfat_entpacken", "_exfat_aufbauen", "_ffpkg_befehl_kopieren", "_bibliothek_aktualisieren",
                     "_alles_kopieren"):
            self.assertTrue(callable(getattr(f, name)), name)

    def test_das_protokoll_liegt_unter_dem_auftrag_und_ist_sichtbar(self) -> None:
        """13.10.2026: In der Karte AUFTRAG bekam das Protokoll keine Hoehe - der Text war nicht zu sehen.

        Seit 31.10.2026 ohne Chipzeile (Ausgabe, Titel-ID, ...): Die Werte stehen weiter in ``ergebnis_var``.
        """
        f = self.f
        f._protokoll("Probezeile im Protokoll")
        f.win.update_idletasks()
        _pumpen(0.3)
        self.assertTrue(str(f.protokoll).startswith(str(f.spalte_rechts) + "."), "Das Protokoll liegt in der Spalte.")
        self.assertFalse(hasattr(f, "ergebnis_karte"), "Die Chipzeile ist entfallen.")
        self.assertEqual({"output", "title_id", "content", "size", "free"}, set(f.ergebnis_var))
        self.assertGreaterEqual(f.protokoll.winfo_height(), 60, "Das Protokoll ist zu niedrig, um gelesen zu werden.")
        self.assertGreaterEqual(f.protokoll.winfo_width(), 200)
        self.assertIn("Probezeile im Protokoll", f.protokoll.get("1.0", "end"))

    def test_kein_cover_und_kein_vorschauknopf_mehr_in_der_rechten_spalte(self) -> None:
        """13.10.2026 (Nutzerwunsch): Das Cover steht in der Seitenleiste, "Vorschau oeffnen" ist entfallen."""
        for name in ("cover_vorschau", "vorschau_knopf", "_vorschau_oeffnen"):
            self.assertFalse(hasattr(self.f, name), name)
        self.assertNotIn("ps5pkg.preview_open", STRINGS)

    def test_die_paketwahl_zeigt_cover_und_angaben_in_seitenleiste_und_info_box(self) -> None:
        """Wie bei den Aufgaben 1 bis 6 (``_update_info_box``): Cover, Titel, Title-ID, Groesse und Format."""
        from PIL import Image
        pfad = next(p for p in self.pakete if p.endswith("alpha.pkg"))
        png = Path(self.ordner) / "icon0.png"
        Image.new("RGB", (64, 64), (200, 40, 40)).save(png)
        self.pakete[pfad].icon = str(png)
        self._laden("alpha.pkg")
        app = self.app
        self.assertEqual("Alpha Spiel", app._meta_labels["title"].get())
        self.assertEqual("PPSA00001", app._meta_labels["title_id"].get())
        self.assertNotIn(app._info_src_size_var.get(), ("", "–"))
        self.assertEqual(STRINGS["ps5pkg.meta_method"]["de"], app._info_method_var.get())
        self.assertIsNotNone(app._sidebar_cover_source, "Das Cover muss in der Seitenleiste stehen.")
        self.assertEqual("Alpha Spiel", app._sidebar_preview_title_label.cget("text"))
        # Was aus der Quelle der Aufgaben 1 bis 6 stammt, gehoert nicht zu diesem Paket
        self.assertEqual("–", app._meta_labels["sdk_stand"].get())
        self.assertEqual("–", app._meta_labels["ampr_emu"].get())

    def test_ohne_cover_bleibt_der_titel_in_der_seitenleiste(self) -> None:
        self._laden("beta.pkg")
        self.assertEqual("Beta Rennen", self.app._meta_labels["title"].get())
        self.assertIsNone(self.app._sidebar_cover_source)

    def test_zuruecksetzen_nimmt_die_angaben_wieder_heraus(self) -> None:
        from PIL import Image
        pfad = next(p for p in self.pakete if p.endswith("alpha.pkg"))
        png = Path(self.ordner) / "icon1.png"
        Image.new("RGB", (64, 64), (40, 200, 40)).save(png)
        self.pakete[pfad].icon = str(png)
        self._laden("alpha.pkg")
        self.assertIsNotNone(self.app._sidebar_cover_source)
        fz.spielinfo_zuruecksetzen(self.app)
        _pumpen(0.3)
        self.assertIsNone(self.app._sidebar_cover_source)
        self.assertNotEqual("Alpha Spiel", self.app._meta_labels["title"].get())

    # ---------------- der Knopf "Spiel Info - Updates & Patches" (Nutzerwunsch 17.11.2026) ----------------
    def _knopf_zustand(self) -> str:
        return str(self.app.info_toggle_btn.cget("state"))

    def _knopf_sperren(self) -> None:
        """Wie vor der Paketwahl: gesperrt, und die Seite hat noch kein Spiel gemeldet."""
        app = self.app
        alt = (app.info_toggle_btn.cget("state"), getattr(app, "_pkg_spielinfo_da", False), app.current_mode.get())
        self.addCleanup(lambda: (setattr(app, "_pkg_spielinfo_da", alt[1]), app.current_mode.set(alt[2]),
                                 app.info_toggle_btn.config(state=alt[0])))
        app._pkg_spielinfo_da = False
        app.info_toggle_btn.config(state=tk.DISABLED)

    def test_der_knopf_spiel_info_ist_nach_der_paketwahl_frei(self) -> None:
        """Gemeldet am 17.11.2026: Mit einem PS5-Spiel als Quelle blieb der Knopf ausgegraut, die Updates waren nicht erreichbar -
        bei Aufgabe 1 bis 6 schaltet ihn das Programm nach der Quellwahl frei."""
        self._knopf_sperren()
        self.assertEqual("disabled", self._knopf_zustand())
        self._laden("alpha.pkg")
        self.assertEqual("normal", self._knopf_zustand())

    def test_eine_neuberechnung_der_quelle_sperrt_den_knopf_auf_dieser_seite_nicht(self) -> None:
        """Der Wechsel zu Aufgabe 7, der Sprache usw. loest ``_on_source_path_changed`` aus: Das Quellfeld ist hier leer, das
        sperrte den Knopf bisher jedes Mal wieder."""
        app = self.app
        self._knopf_sperren()
        self._laden("alpha.pkg")
        app.current_mode.set("pkg_fpkg")
        app._last_preview_ctx = None
        app._on_source_path_changed()
        _pumpen(0.5)
        self.assertEqual("normal", self._knopf_zustand())

    def test_in_anderen_aufgaben_sperrt_ein_leeres_quellfeld_den_knopf_weiterhin(self) -> None:
        """Gegenprobe: Die Ausnahme gilt nur fuer Aufgabe 7 - bei den Aufgaben 1 bis 6 entscheidet weiter das Quellfeld."""
        app = self.app
        self._knopf_sperren()
        self._laden("alpha.pkg")
        alte_quelle = app.source_path.get()
        self.addCleanup(app.source_path.set, alte_quelle)
        app.source_path.set("")
        app.current_mode.set("inspect")
        app._last_preview_ctx = None
        app._on_source_path_changed()
        _pumpen(0.5)
        self.assertEqual("disabled", self._knopf_zustand())

    def test_zuruecksetzen_sperrt_den_knopf_wieder(self) -> None:
        self._knopf_sperren()
        self._laden("alpha.pkg")
        self.assertEqual("normal", self._knopf_zustand())
        fz.spielinfo_zuruecksetzen(self.app)
        self.assertFalse(self.app._pkg_spielinfo_da)
        self.assertEqual("disabled", self._knopf_zustand())
        _pumpen(0.4)
        self.assertEqual("disabled", self._knopf_zustand(), "auch nach der Neuberechnung")

    def test_die_updatesuche_bekommt_sonys_adresse_aus_der_param_json(self) -> None:
        """Wie ``_updates_online`` aus dem Menue: Sonys eigene Updateliste statt Raten und prosperopatches.com. Die Adresse liefert
        schon der Leser der param.json (``version_file_uri``); der Knopf der Seitenleiste liest sie aus denselben Angaben."""
        pfad = next(p for p in self.pakete if p.endswith("alpha.pkg"))
        self.pakete[pfad].param["versionFileUri"] = "https://gs2.ww.prod.dl.playstation.net/gs2/ppkgo/prod/x/y/z.json"
        self._laden("alpha.pkg")
        self.assertTrue(_warten(lambda: self.app._letzte_meta.get("title") == "Alpha Spiel"))
        self.assertEqual(self.pakete[pfad].param["versionFileUri"], self.app._letzte_meta.get("version_file_uri"))
        self.assertEqual("PPSA00001", self.app._cached_title_id, "die Title-ID fuer die Suche steht bereit")

    def test_ohne_adresse_in_der_param_json_bleibt_es_bei_der_title_id(self) -> None:
        self._laden("alpha.pkg")
        self.assertTrue(_warten(lambda: self.app._letzte_meta.get("title") == "Alpha Spiel"))
        self.assertNotIn("version_file_uri", self.app._letzte_meta)
        self.assertEqual("PPSA00001", self.app._cached_title_id)

    def test_die_zeilen_ueber_dem_cover_lesen_auf_dieser_seite_den_pfad_des_pakets(self) -> None:
        """Nutzerwunsch 17.11.2026 (Kacheln FW / Backport / LZ4 / zstd): Das Quellfeld der Aufgaben 1 bis 6 ist hier leer oder veraltet -
        ``_update_info_box`` fragt ``_anzeige_quelle``, und die liefert auf Seite 7 den Pfad des gewaehlten Pakets."""
        app = self.app
        self._knopf_sperren()
        alte_quelle = app.source_path.get()
        self.addCleanup(app.source_path.set, alte_quelle)
        app.source_path.set(os.path.join(self.ordner, "veraltet"))
        app.current_mode.set("pkg_fpkg")
        with mock.patch.object(app, "_sidebar_firmware_aktualisieren") as zeilen:
            self._laden("alpha.pkg")
        pfad = self.f.aktuell.pfad
        self.assertEqual(pfad, app._pkg_spielinfo_pfad)
        self.assertEqual(pfad, app._anzeige_quelle())
        self.assertIn(mock.call(mock.ANY, pfad), zeilen.call_args_list, "die Seitenleiste bekommt den Pfad des Pakets, nicht das Quellfeld")

    def test_in_den_aufgaben_1_bis_6_bleibt_das_quellfeld_die_quelle(self) -> None:
        app = self.app
        self._knopf_sperren()
        alte_quelle = app.source_path.get()
        self.addCleanup(app.source_path.set, alte_quelle)
        self._laden("alpha.pkg")
        app.source_path.set(os.path.join(self.ordner, "quellfeld"))
        app.current_mode.set("inspect")
        self.assertEqual(os.path.join(self.ordner, "quellfeld"), app._anzeige_quelle())
        app.current_mode.set("pkg_fpkg")
        self.assertEqual(self.f.aktuell.pfad, app._anzeige_quelle(), "nur Seite 7 nimmt den Pfad des Pakets")

    def test_zuruecksetzen_vergisst_den_pfad_des_pakets(self) -> None:
        app = self.app
        self._knopf_sperren()
        self._laden("alpha.pkg")
        self.assertTrue(app._pkg_spielinfo_pfad)
        fz.spielinfo_zuruecksetzen(app)
        self.assertEqual("", app._pkg_spielinfo_pfad)

    def test_die_seitenwahl(self) -> None:
        self.f._seite_zeigen("bibliothek")
        self.assertEqual("bibliothek", self.f.aktuelle_seite)
        self.f._seite_zeigen("umwandeln")
        self.assertEqual("umwandeln", self.f.aktuelle_seite)

    # ---------------- Pakete lesen, Bibliothek ----------------
    def test_pakete_werden_gelesen_und_angezeigt(self) -> None:
        self._laden()
        f = self.f
        self.assertEqual(2, len(f.liste.get_children()))
        self.assertEqual("2 von 2 Spielen", f.zaehler_var.get())
        self.assertTrue(f.aktuell.pfad.endswith("alpha.pkg"))
        self.assertEqual("PPSA00001 — Alpha Spiel", f.paket_titel.cget("text"))
        self.assertEqual("PPSA00001", f.ergebnis_var["title_id"].get())
        self.assertEqual(14, len(f.tech.get_children()))
        spalten = [f.liste.item(i, "values") for i in f.liste.get_children()]
        self.assertEqual(["Alpha Spiel", "Beta Rennen"], [s[0] for s in spalten])
        self.assertTrue(all(s[2] == "Debug PKG" for s in spalten))

    def test_die_bibliothek_wird_gemerkt(self) -> None:
        self._laden()
        gemerkt = self.app._load_setting(fz.EINST_BIBLIOTHEK, [])
        self.assertEqual(sorted(self.pakete), sorted(gemerkt))

    def test_oeffnen_scannt_die_gemerkte_bibliothek_nicht_von_selbst(self) -> None:
        """Nutzerwunsch 18.10.2026: "Beim Oeffnen ... soll bitte nicht ... bereits etwas

        gescannt werden. Man soll bitte zuerst manuell waehlen muessen, erst dann soll
        gescannt werden." Ein frisches Fenster mit gemerkter Bibliothek las die Pakete
        bis dahin ungefragt neu ein.
        """
        self.app._save_setting(fz.EINST_BIBLIOTHEK, list(self.pakete))
        neu = fz.Ps5PkgFenster(self.app, APP.UI_SCHRIFT, APP.MONO_SCHRIFT, APP.pt)
        try:
            _pumpen(0.3)
            self.assertEqual([], neu.pakete, "Das blosse Oeffnen hat von selbst gelesen.")
            self.assertEqual(0, len(neu.liste.get_children()))
            # Der Knopf AKTUALISIEREN ist die manuelle Wahl - er holt die gemerkte Bibliothek nach.
            neu._bibliothek_aktualisieren()
            self.assertTrue(_warten(lambda: len(neu.pakete) == len(self.pakete)))
            self.assertEqual(2, len(neu.liste.get_children()))
        finally:
            neu._job = None
            neu._uebergabe = None
            neu.win.destroy()
            _pumpen(0.05)

    def test_die_suche_filtert_und_zeigt_einen_hinweis(self) -> None:
        self._laden()
        f = self.f
        self.assertEqual("", f._suche_text())
        self.assertEqual(STRINGS["ps5pkg.search_hint"]["de"], f.suche_var.get())
        for suche, anzahl in (("titel:alpha", 1), ("-alpha", 1), ("größe:>1GB", 1), ("id:ppsa", 2), ("zzz", 0)):
            with self.subTest(suche=suche):
                f._suche_hinweis_setzen(False)
                f.suche_var.set(suche)
                self.assertEqual(anzahl, len(f.liste.get_children()))
        f.suche_var.set("")
        f._suche_hinweis_setzen(True)
        self.assertEqual(2, len(f.liste.get_children()))

    def test_ein_ordner_wird_eine_ebene_tief_durchsucht(self) -> None:
        unter = os.path.join(self.ordner, "sub")
        os.makedirs(os.path.join(unter, "tief"))
        for pfad in (os.path.join(unter, "c.pkg"), os.path.join(unter, "d.txt"), os.path.join(unter, "tief", "e.pkg")):
            Path(pfad).write_bytes(b"x")
        gefunden = [os.path.basename(p) for p in self.f._pkg_in(self.ordner)]
        self.assertEqual(["alpha.pkg", "beta.pkg", "c.pkg"], gefunden)

    def test_ohne_pkg_kommt_ein_hinweis(self) -> None:
        text = os.path.join(self.ordner, "nur.txt")
        Path(text).write_text("x")
        self.f._pakete_hinzufuegen([text])
        self.assertEqual(1, len(self.dialoge["info"]))
        self.assertEqual([], self.f.pakete)

    def test_ein_nicht_lesbares_paket_steht_im_protokoll(self) -> None:
        kaputt = os.path.join(self.ordner, "kaputt.pkg")
        Path(kaputt).write_bytes(b"x")
        with mock.patch.object(wz, "lesen", side_effect=wz.Fehler("nicht lesbar")):
            self.f._pakete_hinzufuegen([kaputt])
            _warten(lambda: "nicht lesbar" in self.f.protokoll.get("1.0", "end"), 10)
        self.assertIn("kaputt.pkg", self.f.protokoll.get("1.0", "end"))
        self.assertEqual([], self.f.pakete)

    # ---------------- Format und Aktion ----------------
    def test_die_formatwahl_wird_gemerkt_und_angezeigt(self) -> None:
        self._laden("alpha.pkg")
        f = self.f
        f._format_waehlen("exfat")
        self.assertEqual("exfat", self.app._load_setting(fz.EINST_FORMAT, ""))
        self.assertEqual(".exFAT", f.format_var.get(), "Das Auswahlfeld zeigt die Wahl.")
        self.assertEqual("Alpha Spiel.exfat", f.ergebnis_var["output"].get())

    def test_die_aktionen_stehen_im_auswahlfeld_und_wirken_wie_die_alte_zeile(self) -> None:
        self._laden("alpha.pkg")
        f = self.f
        for aktion, text in (("extrahieren", "Extrahieren"), ("pruefen", "Prüfen"), ("konsole", "Auf die PS5 entpacken")):
            with self.subTest(aktion=aktion):
                f.format_var.set(text)
                f.format_box.event_generate("<<ComboboxSelected>>")
                self.assertEqual(aktion, f.aktion_var.get())
                self.assertEqual(aktion, self.app._load_setting(fz.EINST_AKTION, ""), "gemerkt wie zuvor")
                self.assertEqual(text, f.format_var.get())
        self.assertEqual("pack", f.fern_reihe.winfo_manager(), "Auf die PS5 entpacken: Adresse statt Zielordner.")
        f.format_var.set(".ffpkg")
        f.format_box.event_generate("<<ComboboxSelected>>")
        self.assertEqual("umwandeln", f.aktion_var.get())
        self.assertEqual("ffpkg", f.format_schluessel)
        self.assertEqual("", f.fern_reihe.winfo_manager())

    def test_die_gemerkte_aktion_steht_beim_start_im_auswahlfeld(self) -> None:
        f = self.f
        for aktion, text in (("pruefen", "Prüfen"), ("konsole", "Auf die PS5 entpacken"),
                             ("umwandeln", ".ffpfsc")):
            with self.subTest(aktion=aktion):
                f.aktion_var.set(aktion)
                f._aktion_anwenden()
                self.assertEqual(text, f.format_var.get())

    def test_ein_spielordner_kennt_extrahieren_nicht_und_das_feld_springt_zurueck(self) -> None:
        self._laden("alpha.pkg")
        f = self.f
        f.aktuell.pfad = self.ordner
        f.aktuell.typ = wz.TYP_ORDNER
        f.format_var.set("Auf die PS5 entpacken")
        f.format_box.event_generate("<<ComboboxSelected>>")
        self.assertEqual("umwandeln", f.aktion_var.get())
        self.assertEqual(".ffpfsc", f.format_var.get())
        self.assertIn(STRINGS["ps5pkg.action_only_package"]["de"], f.status_var.get())

    def test_ausgabe_oeffnen_und_verlauf_leeren_liegen_im_rechtsklickmenue_des_protokolls(self) -> None:
        f = self.f
        menue = f.protokoll_menue
        eintraege = [menue.entrycget(i, "label") for i in range(menue.index("end") + 1) if menue.type(i) == "command"]
        self.assertIn(STRINGS["ps5pkg.open_output"]["de"], eintraege)
        self.assertIn(STRINGS["ps5pkg.clear_log"]["de"], eintraege)
        self.assertFalse(hasattr(f, "ausgabe_knopf"), "Die Knopfreihe unter dem Auftrag ist entfallen.")
        f._protokoll("eine Zeile")
        self.assertIn("eine Zeile", f.protokoll.get("1.0", "end"))
        menue.invoke(menue.index(STRINGS["ps5pkg.clear_log"]["de"]))
        self.assertEqual("", f.protokoll.get("1.0", "end").strip(), "Verlauf leeren wirkt wie der alte Knopf.")

    def test_die_chipzeile_ist_weg_die_werte_werden_weiter_gefuellt(self) -> None:
        self._laden("alpha.pkg")
        f = self.f
        self.assertEqual("PPSA00001", f.ergebnis_var["title_id"].get())
        self.assertTrue(f.ergebnis_var["size"].get().startswith("ca. "))
        beschriftet = [w.cget("text") for w in _alle_kinder(f.win) if isinstance(w, tk.Label)]
        # "Titel-ID" war die Beschriftung des Chips (ps5pkg.res_title_id, am 28.12.2026 mit den uebrigen res_* entfernt).
        self.assertFalse([t for t in beschriftet if t.startswith("Titel-ID")],
                         "Keine Chips mit Titel-ID, Inhalt, Groesse, Freier Platz mehr.")

    def test_die_zeile_zielformat_steht_direkt_unter_der_quelle_vor_dem_zielordner(self) -> None:
        f = self.f
        f.win.update_idletasks()
        self.assertLess(f.format_box.winfo_rooty(), f.ziel_reihe.winfo_rooty(), "ZIELFORMAT steht vor ZIELORDNER.")
        self.assertFalse(f.paket_titel.winfo_ismapped(), "Der Block AUSGEWAEHLTES PAKET steht nicht mehr da.")
        self.assertFalse(f.paket_kopf.winfo_ismapped())
        self.assertFalse(f.paket_pfad.winfo_ismapped())

    def test_die_auswahl_im_feld_wirkt_wie_der_klick_auf_die_alte_kachel(self) -> None:
        self._laden("alpha.pkg")
        f = self.f
        f.aktion_var.set("pruefen")
        f._aktion_geaendert()
        f.format_var.set(".exFAT")
        f.format_box.event_generate("<<ComboboxSelected>>")
        self.assertEqual("exfat", f.format_schluessel)
        self.assertEqual("umwandeln", f.aktion_var.get(), "Ein Format waehlen stellt die Aktion auf Umwandeln.")
        self.assertEqual("exfat", self.app._load_setting(fz.EINST_FORMAT, ""))

    def test_paket_im_feld_gibt_es_nur_fuer_einen_spielordner_und_das_feld_springt_zurueck(self) -> None:
        self._laden("alpha.pkg")
        f = self.f
        f.format_var.set(".pkg")
        f.format_box.event_generate("<<ComboboxSelected>>")
        self.assertEqual("ffpfsc", f.format_schluessel, "fuer ein Paket nicht moeglich")
        self.assertEqual(".ffpfsc", f.format_var.get(), "Das Feld springt zurueck.")
        self.assertIn("Spielordner", f.status_var.get())

    def test_die_ausgabe_je_aktion(self) -> None:
        self._laden("alpha.pkg")
        f = self.f
        f.format_schluessel = "ffpfsc"
        for aktion, soll in (("umwandeln", "Alpha Spiel.ffpfsc"), ("extrahieren", "Alpha Spiel [PPSA00001]"),
                             ("pruefen", "-")):
            with self.subTest(aktion=aktion):
                f.aktion_var.set(aktion)
                f._aktion_geaendert()
                self.assertEqual(soll, f.ergebnis_var["output"].get())
        f.aktion_var.set("extrahieren")
        f._aktion_geaendert()
        self.assertNotEqual("disabled", str(f.format_box.cget("state")))

    # ---------------- Pruefen ----------------
    def test_pruefen_zeigt_das_ergebnis_und_die_befunde(self) -> None:
        self._laden("alpha.pkg")
        f = self.f
        f.aktion_var.set("pruefen")
        f._aktion_geaendert()
        antwort = {"pass": 30, "warn": 0, "fail": 1, "results": [
            {"Check": "ok", "Level": "pass", "Message": "gut"},
            {"Check": "license.license.dat", "Level": "fail", "Message": "missing"}]}
        with mock.patch.object(wz, "pruefen", return_value=antwort):
            f._starten()
            self.assertTrue(_warten(lambda: f._job is None))
        self.assertIn("30 bestanden", f.auftrag_var.get())
        self.assertIn("1 Fehler", f.auftrag_var.get())
        log = f.protokoll.get("1.0", "end")
        self.assertIn("[FAIL] license.license.dat: missing", log)
        self.assertNotIn("[PASS]", log)
        self.assertIn("[BEFUND]", log)
        self.assertNotIn("Fehlgeschlagen", f.auftrag_var.get())

    def test_pruefen_ohne_befund_ist_ok(self) -> None:
        self._laden("alpha.pkg")
        f = self.f
        f.aktion_var.set("pruefen")
        with mock.patch.object(wz, "pruefen", return_value={"pass": 33, "warn": 0, "fail": 0, "results": []}):
            f._starten()
            self.assertTrue(_warten(lambda: f._job is None))
        self.assertIn("[OK]", f.protokoll.get("1.0", "end"))

    # ---------------- Extrahieren ----------------
    def _entpacken_attrappe(self, inhalt=("eboot.bin", "sce_sys/param.json")):
        def extrahieren(werkzeug, paket, ziel, *, zeile=None, fortschritt=None, abbruch=None, **_kw):
            for i, name in enumerate(inhalt, 1):
                datei = Path(ziel) / name
                datei.parent.mkdir(parents=True, exist_ok=True)
                datei.write_bytes(b"x")
                if fortschritt:
                    fortschritt(i * 100 // len(inhalt), name)
            return "OK - extracted %d file(s) to %s" % (len(inhalt), ziel)
        return extrahieren

    def test_extrahieren_schreibt_den_dump_ordner(self) -> None:
        self._laden("alpha.pkg")
        f = self.f
        ziel = os.path.join(self.ordner, "ziel")
        os.makedirs(ziel)
        f.ziel_var.set(ziel)
        f.aktion_var.set("extrahieren")
        f._aktion_geaendert()
        with mock.patch.object(wz, "extrahieren", side_effect=self._entpacken_attrappe()):
            f._starten()
            self.assertTrue(_warten(lambda: f._job is None))
        dump = os.path.join(ziel, "Alpha Spiel [PPSA00001]")
        self.assertTrue(os.path.isfile(os.path.join(dump, "eboot.bin")))
        self.assertTrue(os.path.isfile(os.path.join(dump, "sce_sys", "param.json")))
        self.assertTrue(f.auftrag_var.get().startswith("Fertig"))
        self.assertEqual(100.0, float(f.balken["value"]))
        self.assertEqual(dump, f._z.get("ausgabe"))

    def test_ohne_zielordner_wird_nicht_gestartet(self) -> None:
        self._laden("alpha.pkg")
        f = self.f
        f.ziel_var.set("")
        f.aktion_var.set("extrahieren")
        with mock.patch.object(wz, "extrahieren") as lauf:
            f._starten()
        lauf.assert_not_called()
        self.assertEqual(1, len(self.dialoge["fehler"]))
        self.assertIsNone(f._job)

    def test_ein_vorhandener_ordner_wird_nur_mit_haken_ersetzt(self) -> None:
        self._laden("alpha.pkg")
        f = self.f
        ziel = os.path.join(self.ordner, "ziel")
        dump = os.path.join(ziel, "Alpha Spiel [PPSA00001]")
        os.makedirs(dump)
        Path(dump, "alt.txt").write_text("alt")
        f.ziel_var.set(ziel)
        f.aktion_var.set("extrahieren")
        with mock.patch.object(wz, "extrahieren", side_effect=self._entpacken_attrappe()) as lauf:
            f._starten()
            lauf.assert_not_called()
            self.assertEqual(1, len(self.dialoge["info"]))
            self.assertTrue(os.path.isfile(os.path.join(dump, "alt.txt")), "ohne Haken bleibt alles")
            f.ueberschreiben_var.set(True)
            f._starten()
            self.assertTrue(_warten(lambda: f._job is None))
        self.assertFalse(os.path.exists(os.path.join(dump, "alt.txt")))
        self.assertTrue(os.path.isfile(os.path.join(dump, "eboot.bin")))

    def test_ein_fehler_beim_entpacken_wird_gemeldet(self) -> None:
        self._laden("alpha.pkg")
        f = self.f
        f.ziel_var.set(self.ordner)
        f.aktion_var.set("extrahieren")
        with mock.patch.object(wz, "extrahieren", side_effect=wz.Fehler("[error] kaputt")):
            f._starten()
            self.assertTrue(_warten(lambda: f._job is None))
        self.assertIn("Fehlgeschlagen", f.auftrag_var.get())
        self.assertIn("kaputt", f.protokoll.get("1.0", "end"))
        self.assertTrue(f.start_knopf.winfo_exists())

    def test_abbrechen_beendet_den_auftrag(self) -> None:
        self._laden("alpha.pkg")
        f = self.f
        f.ziel_var.set(self.ordner)
        f.aktion_var.set("umwandeln")

        def langsam(werkzeug, paket, ziel, *, abbruch=None, **_kw):
            Path(ziel).mkdir(parents=True, exist_ok=True)
            Path(ziel, "halb.bin").write_bytes(b"x")
            ende = time.time() + 20
            while time.time() < ende:
                if abbruch and abbruch():
                    raise wz.Fehler("abgebrochen")
                time.sleep(0.02)
            return "OK"

        with mock.patch.object(wz, "extrahieren", side_effect=langsam):
            f._starten()
            _pumpen(0.5)
            self.assertIsNotNone(f._job)
            f._abbrechen()
            self.assertTrue(_warten(lambda: f._job is None, 10))
        # Seit 03.11.2026: ein Abbruch ist kein Fehlschlag (vorher "Fehlgeschlagen" und "[FEHLER] abgebrochen").
        self.assertEqual(STRINGS["ps4pkg.status_cancelled"]["de"], f.auftrag_var.get())
        self.assertNotIn("[FEHLER]", f.protokoll.get("1.0", "end"))
        self.assertEqual(0.0, float(f.balken.cget("value")))
        self.assertEqual("0 %", f.schritt_var.get())
        self.assertEqual([], [o for o in f._staging if os.path.isdir(o)], "der halbe Entpackordner ist weg")

    # ---------------- Anzeige und Abbruch (Meldung 03.11.2026) ----------------
    @staticmethod
    def _langsam_mit_ordner(werkzeug, paket, ziel, *, abbruch=None, **_kw):
        """Ein Entpacken, das einen halben Ordner anlegt und bis zum Abbruch laeuft."""
        Path(ziel).mkdir(parents=True, exist_ok=True)
        Path(ziel, "halb.bin").write_bytes(b"x")
        ende = time.time() + 20
        while time.time() < ende:
            if abbruch and abbruch():
                raise wz.Fehler("abgebrochen")
            time.sleep(0.02)
        return "OK"

    def test_ein_neu_gewaehltes_paket_beginnt_bei_null(self) -> None:
        """Nach einem fertigen Lauf standen beide Balken auf 100 % - auch fuer das naechste, noch unbearbeitete Spiel."""
        self._laden("alpha.pkg")
        f = self.f
        f._anzeige_setzen(100, 100)
        f.auftrag_var.set("Fertig. irgendwas")
        f._paket_waehlen(f.aktuell)
        self.assertEqual(0.0, float(f.balken.cget("value")))
        self.assertEqual(0.0, float(f.balken_gesamt.cget("value")))
        self.assertEqual("0 %", f.schritt_var.get())
        self.assertEqual(STRINGS["ps5pkg.job_ready"]["de"], f.auftrag_var.get())

    def test_ein_abgebrochenes_entpacken_hinterlaesst_keinen_halben_ordner(self) -> None:
        self._laden("alpha.pkg")
        f = self.f
        ziel = os.path.join(self.ordner, "ziel_abbruch")
        os.makedirs(ziel)
        f.ziel_var.set(ziel)
        f.aktion_var.set("extrahieren")
        dump = os.path.join(ziel, "Alpha Spiel [PPSA00001]")
        with mock.patch.object(wz, "extrahieren", side_effect=self._langsam_mit_ordner):
            f._starten()
            self.assertTrue(_warten(lambda: os.path.isfile(os.path.join(dump, "halb.bin")), 5), "Gegenprobe: halb da")
            f._abbrechen()
            self.assertTrue(_warten(lambda: f._job is None, 10))
        self.assertFalse(os.path.exists(dump))
        self.assertEqual(STRINGS["ps4pkg.status_cancelled"]["de"], f.auftrag_var.get())
        self.assertEqual(STRINGS["ps5pkg.status_idle"]["de"], f.status_var.get())

    def test_pruefen_zeigt_einen_wandernden_balken_und_endet_bei_100(self) -> None:
        self._laden("alpha.pkg")
        f = self.f
        f.aktion_var.set("pruefen")
        # Die Pruefung endet erst, wenn der Balken angesehen ist: Unter Last brauchte das erste Zeichnen 2 s - laenger als die feste
        # Zeit von 0,6 s, die hier bis zum 25.12.2026 stand.
        angesehen = threading.Event()

        def pruefen(*_a, **_k):
            angesehen.wait(20)
            return {"pass": 3, "warn": 0, "fail": 0, "results": []}

        with mock.patch.object(wz, "pruefen", side_effect=pruefen):
            f._starten()
            try:
                self.assertTrue(_warten(lambda: f._wandert, 10))
                self.assertEqual("…", f.schritt_var.get())
                self.assertNotEqual(STRINGS["ps5pkg.status_idle"]["de"], f.status_var.get(), "die Statuszeile nennt den Lauf")
            finally:
                angesehen.set()
            self.assertTrue(_warten(lambda: f._job is None, 10))
        self.assertFalse(f._wandert)
        self.assertEqual("100 %", f.schritt_var.get())
        self.assertEqual(100.0, float(f.balken.cget("value")))

    def test_programmende_bricht_ab_und_raeumt_auf(self) -> None:
        """Beim Schliessen des Programms lief das Werkzeug weiter und hielt den halben Ordner offen (03.11.2026)."""
        self._laden("alpha.pkg")
        f = self.f
        ziel = os.path.join(self.ordner, "ziel_ende")
        os.makedirs(ziel)
        f.ziel_var.set(ziel)
        f.aktion_var.set("extrahieren")
        dump = os.path.join(ziel, "Alpha Spiel [PPSA00001]")
        with mock.patch.object(wz, "extrahieren", side_effect=self._langsam_mit_ordner):
            f._starten()
            self.assertTrue(_warten(lambda: os.path.isdir(dump), 5))
            self.assertTrue(f.beschaeftigt())
            self.assertTrue(self.app._arbeit_laeuft(), "das Beenden fragt nach")
            f.programmende(warten=10)
            self.assertFalse(os.path.exists(dump))
            self.assertTrue(_warten(lambda: f._job is None, 10))
        f._abbruch = False
        self.assertFalse(f.beschaeftigt())

    def test_programmende_laesst_fremde_dateien_im_ziel(self) -> None:
        """Gesamtpruefung 28.11.2026: Beim Programmende loeschte Seite 7 jede Datei, die seit Baubeginn neu im Zielordner lag.

        Dump Forge schreibt dort nie direkt hin - getroffen wurden nur fremde, etwa das Ergebnis einer parallelen Aufgabe 1.
        Weg muss nur die eigene Kopie neben dem Ziel.
        """
        ziel = os.path.join(self.ordner, "ziel_fremd")
        os.makedirs(ziel)
        fremd = os.path.join(ziel, "X.ffpkg")
        rest = os.path.join(ziel, "Spiel.pkg.ps5conv_neu")
        for pfad in (fremd, rest):
            with open(pfad, "wb") as fh:
                fh.write(b"x")
        fz.Ps5PkgFenster._unfertiges_wegraeumen(ziel, {"name": "Spiel.pkg", "temp": ""})
        self.assertTrue(os.path.exists(fremd), "eine fremde Datei wurde geloescht")
        self.assertFalse(os.path.exists(rest))

    def test_programmende_laesst_ein_fertiges_ergebnis_liegen(self) -> None:
        """Kam das Ende des Laufs (ok) noch vor dem Takt an, ist der Spielordner fertig - nicht wegraeumen."""
        f = self.f
        dump = os.path.join(self.ordner, "fertig_dump")
        os.makedirs(dump)
        with open(os.path.join(dump, "eboot.bin"), "wb") as fh:
            fh.write(b"x")
        f._job = {"art": "extrahieren", "ziel": dump, "info": None, "start": 0, "letzte": 0, "zeichen": None, "loeschen": False}
        with f._sperre:
            f._z["fertig"] = {"ok": True, "text": dump}
        try:
            f.programmende(warten=0)
        finally:
            f._job = None
            f._abbruch = False
            with f._sperre:
                f._z["fertig"] = None
        self.assertTrue(os.path.isfile(os.path.join(dump, "eboot.bin")))

    def test_programmende_sieht_auch_ein_schon_abgeholtes_ende(self) -> None:
        """Runde 2: Holt der Takt das Ende ab, waehrend das Programm schliesst, stand "fertig" schon wieder leer - programmende
        raeumte den fertigen Spielordner trotzdem weg. Jetzt merkt der Takt das letzte Ende."""
        f = self.f
        dump = os.path.join(self.ordner, "fertig_dump2")
        os.makedirs(dump)
        with open(os.path.join(dump, "eboot.bin"), "wb") as fh:
            fh.write(b"x")
        f._job = {"art": "extrahieren", "ziel": dump, "info": None, "start": 0, "letzte": 0, "zeichen": None, "loeschen": False}
        with f._sperre:
            f._z["fertig"] = None
            f._z["letztes_ende"] = {"ok": True, "text": dump}
        try:
            f.programmende(warten=0)
        finally:
            f._job = None
            f._abbruch = False
            with f._sperre:
                f._z["letztes_ende"] = None
        self.assertTrue(os.path.isfile(os.path.join(dump, "eboot.bin")))
        quelle = Path(fz.__file__).read_text(encoding="utf-8")
        self.assertIn('self._z["letztes_ende"] = fertig', quelle)
        self.assertIn('"letztes_ende": None', quelle, "beim Start eines Auftrags zurueckgesetzt")

    def test_anzeigename_ist_nie_leer(self) -> None:
        """Leer waere ``os.path.join(ziel, "")`` = der Zielordner selbst, und "Ueberschreiben" leerte ihn ganz."""
        for pfad in (". .pkg", " .pkg", "..pkg"):
            with self.subTest(pfad=pfad):
                info = wz.PaketInfo(pfad=os.path.join(self.ordner, pfad), titel="", title_id="")
                self.assertTrue(fz.anzeigename(info).strip())
        info = wz.PaketInfo(pfad=os.path.join(self.ordner, ". .pkg"), titel="", title_id="PPSA00001")
        self.assertEqual("PPSA00001", fz.anzeigename(info))

    def test_ein_spielordner_heisst_im_protokoll_wie_ihn_aufgabe_1_benennt(self) -> None:
        """Aufgabe 1 nennt das Ergebnis nach dem Ordner ("PPSA19015 Arcade Game Zone.exfat"), nicht nach Titel und ID."""
        self._laden("alpha.pkg")
        f = self.f
        f.aktion_var.set("umwandeln")
        f._format_waehlen("exfat")
        alt = f.aktuell
        self.addCleanup(setattr, f, "aktuell", alt)
        f.aktuell = wz.PaketInfo(pfad=os.path.join(self.ordner, "PPSA19015 Arcade Game Zone"), typ=wz.TYP_ORDNER,
                                 titel="Arcade Game Zone", title_id="PPSA19015")
        self.assertTrue(f.aktuell.ist_ordner)
        self.assertEqual("PPSA19015 Arcade Game Zone.exfat", f._ziel_name())
        # Gegenprobe: ein Paket heisst nach seinem Titel, ohne Title-ID (Vorgabe {name}, 13.12.2026).
        f.aktuell = alt
        self.assertEqual(fz.quellname(alt) + ".exfat", f._ziel_name())
        self.assertNotIn(alt.title_id, f._ziel_name())

    def test_die_dateizeile_zerschneidet_keine_meldung(self) -> None:
        self.assertTrue(fz._PFADARTIG.match("Media/StreamingAssets/a.bundle"))
        self.assertFalse(fz._PFADARTIG.match("[finalize] NAPS plaintext integrity tables (SHA3/ihsh/rhsh): started"))

    # ---------------- Umwandeln = entpacken + Aufgabe 1 ----------------
    def _neuer_faden(self) -> threading.Thread:
        """Wie ``_launch_task``: Ein begonnener Lauf hat einen neuen Aufgabenfaden - daran erkennt Seite 7 ihren eigenen."""
        faden = self.app._task_thread = threading.Thread(target=lambda: None, daemon=True)
        faden.start()
        return faden

    def _aufgabe_1_attrappe(self, ok: bool = True, laeuft: bool = True, dauer: "float | None" = 0.8):
        """``dauer=None``: Die Aufgabe laeuft, bis der Test ``gesehen["fertig"]()`` ruft - so haengt nichts an der Uhr."""
        gesehen: dict = {}

        def starten() -> None:
            app = self.app
            gesehen["modus"] = app.current_mode.get()
            gesehen["quelle"] = app.source_path.get()
            gesehen["quelle_da"] = os.path.isfile(os.path.join(app.source_path.get(), "eboot.bin"))
            gesehen["ziel"] = app.dest_path.get()
            gesehen["format"] = app.target_format.get()
            if laeuft:
                app.is_running = True
                app._last_task_ok = False
                self._neuer_faden()

                def fertig() -> None:
                    app.is_running = False
                    app._last_task_ok = ok
                gesehen["fertig"] = fertig
                if dauer is not None:
                    _WURZEL.after(int(dauer * 1000), fertig)

        return starten, gesehen

    def _zustand_sichern(self) -> None:
        app = self.app
        alt = (app.current_mode.get(), app.source_path.get(), app.dest_path.get(), app.target_format.get(),
               getattr(app, "is_running", False), getattr(app, "_last_task_ok", False))

        def zurueck() -> None:
            app.is_running = alt[4]
            app._last_task_ok = alt[5]
            app._set_mode_from_sidebar(alt[0])
            app.source_path.set(alt[1])
            app.dest_path.set(alt[2])
            app.target_format.set(alt[3])
        self.addCleanup(zurueck)

    def test_umwandeln_entpackt_und_uebergibt_an_aufgabe_1(self) -> None:
        self._zustand_sichern()
        self._laden("alpha.pkg")
        f = self.f
        ziel = os.path.join(self.ordner, "ziel")
        os.makedirs(ziel)
        f.ziel_var.set(ziel)
        f.aktion_var.set("umwandeln")
        f._format_waehlen("ffpfsc")
        starten, gesehen = self._aufgabe_1_attrappe()
        with mock.patch.object(wz, "extrahieren", side_effect=self._entpacken_attrappe()), \
                mock.patch.object(self.app, "_launch_task", side_effect=starten):
            f._starten()
            self.assertTrue(_warten(lambda: f._job is None and f._uebergabe is None, 20))
        self.assertEqual("pack_folder", gesehen["modus"])
        self.assertTrue(gesehen["quelle"].endswith("Alpha Spiel"), "Aufgabe 1 benennt das Ergebnis nach diesem Ordner")
        self.assertTrue(gesehen["quelle_da"], "beim Start von Aufgabe 1 liegt der entpackte Ordner da")
        self.assertEqual(ziel, gesehen["ziel"])
        self.assertEqual(self.app._zielformat_label("ffpfsc", "pack_folder", gesehen["quelle"]), gesehen["format"])
        self.assertTrue(f.auftrag_var.get().startswith("Fertig"))
        self.assertEqual([], [o for o in f._staging if os.path.isdir(o)], "der Entpackordner wird abgeraeumt")
        self.assertFalse(os.path.isdir(os.path.dirname(gesehen["quelle"])))

    def _uebergabe_durchlaufen(self, starten, waehrend=None) -> "tuple[str, str]":
        """Seite 7 uebergibt an Aufgabe 1, waehrend in UMWANDELN eigene Angaben stehen; gibt deren QUELLE und ZIEL zurueck."""
        self._zustand_sichern()
        self._laden("alpha.pkg")
        app, f = self.app, self.f
        quelle, eigenes_ziel, ziel7 = (os.path.join(self.ordner, n) for n in ("eigenes_spiel", "eigenes_ziel", "ziel7"))
        for ordner in (quelle, eigenes_ziel, ziel7):
            os.makedirs(ordner)
        app._set_mode_from_sidebar("pack_folder")
        app.source_path.set(quelle)
        app.dest_path.set(eigenes_ziel)
        app.target_format.set(app._zielformat_label("exfat", "pack_folder", quelle))
        app._set_mode_from_sidebar("pkg_fpkg")
        app.source_path.set(quelle)
        self.assertNotEqual(ziel7, app.dest_path.get())
        f.ziel_var.set(ziel7)
        f.aktion_var.set("umwandeln")
        f._format_waehlen("ffpfsc")
        with mock.patch.object(wz, "extrahieren", side_effect=self._entpacken_attrappe()), \
                mock.patch.object(app, "_launch_task", side_effect=starten), \
                mock.patch.object(app, "_show_pkg_fpkg_seite") as self.seite_gezeigt:
            f._starten()
            if waehrend is not None:
                self.assertTrue(_warten(lambda: f._uebergabe is not None and f._uebergabe.get("gesehen"), 20))
                waehrend(app)
            self.assertTrue(_warten(lambda: f._job is None and f._uebergabe is None, 20))
        return quelle, eigenes_ziel

    def test_nach_der_uebergabe_steht_in_umwandeln_wieder_der_eigene_stand(self) -> None:
        """Bis zum 30.12.2026 blieben der entfernte Arbeitsordner als QUELLE und der Zielordner der Seite 7 als ZIEL stehen."""
        starten, gesehen = self._aufgabe_1_attrappe()
        quelle, ziel = self._uebergabe_durchlaufen(starten)
        app = self.app
        self.assertEqual("pack_folder", gesehen["modus"])
        self.assertNotEqual(ziel, gesehen["ziel"])
        self.assertEqual((quelle, ziel, "pkg_fpkg"), (app.source_path.get(), app.dest_path.get(), app.current_mode.get()))
        self.seite_gezeigt.assert_called_once_with()

    def test_nach_einem_fehlschlag_bleibt_aufgabe_1_gewaehlt_mit_den_eigenen_feldern(self) -> None:
        starten, _gesehen = self._aufgabe_1_attrappe(ok=False)
        quelle, ziel = self._uebergabe_durchlaufen(starten)
        app = self.app
        self.assertEqual((quelle, ziel, "pack_folder"), (app.source_path.get(), app.dest_path.get(), app.current_mode.get()))
        self.seite_gezeigt.assert_not_called()

    def test_faengt_aufgabe_1_nicht_an_geht_alles_zurueck(self) -> None:
        starten, _gesehen = self._aufgabe_1_attrappe(laeuft=False)
        quelle, ziel = self._uebergabe_durchlaufen(starten)
        app = self.app
        self.assertEqual((quelle, ziel, "pkg_fpkg"), (app.source_path.get(), app.dest_path.get(), app.current_mode.get()))

    def test_was_waehrend_der_uebergabe_gewaehlt_wurde_gilt_weiter(self) -> None:
        neu = os.path.join(self.ordner, "naechstes_spiel")
        os.makedirs(neu)
        starten, gesehen = self._aufgabe_1_attrappe(dauer=None)

        def waehrend(app) -> None:
            app.source_path.set(neu)
            app.dest_path.set(self.ordner)
            gesehen["fertig"]()

        self._uebergabe_durchlaufen(starten, waehrend)
        app = self.app
        self.assertEqual((neu, self.ordner, "pack_folder"), (app.source_path.get(), app.dest_path.get(), app.current_mode.get()))

    def test_waehrend_aufgabe_1_zeigt_die_seite_deren_fortschritt(self) -> None:
        """Nach dem Entpacken stand die Seite minutenlang auf 100 % / 50 % still (03.11.2026)."""
        self._zustand_sichern()
        self._laden("alpha.pkg")
        f = self.f
        ziel = os.path.join(self.ordner, "ziel_stand")
        os.makedirs(ziel)
        f.ziel_var.set(ziel)
        f.aktion_var.set("umwandeln")
        f._format_waehlen("ffpfsc")
        starten, gesehen = self._aufgabe_1_attrappe(dauer=None)    # mit fester Dauer war sie unter Last vor der Messung fertig
        alt = self.app.progress_var.get()
        self.addCleanup(self.app.progress_var.set, alt)
        with mock.patch.object(wz, "extrahieren", side_effect=self._entpacken_attrappe()), \
                mock.patch.object(self.app, "_launch_task", side_effect=starten):
            f._starten()
            self.assertTrue(_warten(lambda: f._uebergabe is not None and f._uebergabe.get("gesehen"), 10))
            self.app.progress_var.set(40.0)
            _pumpen(0.6)
            self.assertTrue(_warten(lambda: float(f.balken.cget("value")) == 40.0, 10), f.balken.cget("value"))
            self.assertEqual(70.0, float(f.balken_gesamt.cget("value")))
            self.assertEqual("40 %", f.schritt_var.get())
            gesehen["fertig"]()
            self.assertTrue(_warten(lambda: f._uebergabe is None, 15))
        self.assertEqual(100.0, float(f.balken_gesamt.cget("value")))

    def test_abbruch_waehrend_aufgabe_1_wartet_auf_mkpfs_und_raeumt_das_ziel(self) -> None:
        """mkpfs laeuft nach dem Abbruch im Programm weiter: ohne Warten FileNotFoundError und eine halbe ".tmp", mit
        Warten auf den Faden allein eine fertige ".ffpfsc" trotz Abbruch (gemessen 03.11.2026)."""
        self._zustand_sichern()
        self._laden("alpha.pkg")
        f = self.f
        app = self.app
        ziel = os.path.join(self.ordner, "ziel_mkpfs")
        os.makedirs(ziel)
        Path(ziel, "fremd.txt").write_text("bleibt")
        f.ziel_var.set(ziel)
        f.aktion_var.set("umwandeln")
        f._format_waehlen("ffpfsc")
        mkpfs = threading.Event()
        alt_pending = getattr(app, "_pending_mkpfs_engine_done", None)
        self.addCleanup(setattr, app, "_pending_mkpfs_engine_done", alt_pending)
        def starten() -> None:                               # laeuft bis zum Abbruch (kein spaeter Rueckruf)
            app.is_running = True
            app._last_task_ok = False
            self._neuer_faden()

        def abbrechen() -> None:
            app.is_running = False
            app._pending_mkpfs_engine_done = mkpfs           # mkpfs schreibt noch
            Path(ziel, "Alpha Spiel [PPSA00001].ffpfsc.tmp").write_bytes(b"halb")

        with mock.patch.object(wz, "extrahieren", side_effect=self._entpacken_attrappe()), \
                mock.patch.object(app, "_launch_task", side_effect=starten), \
                mock.patch.object(app, "_kill_task", side_effect=abbrechen):
            f._starten()
            self.assertTrue(_warten(lambda: f._uebergabe is not None and f._uebergabe.get("gesehen"), 10))
            staging = list(f._staging)
            f._abbrechen()
            _pumpen(1.0)
            self.assertIsNotNone(f._uebergabe, "solange mkpfs schreibt, wartet die Seite")
            self.assertTrue(any(os.path.isdir(o) for o in staging), "der Arbeitsordner bleibt so lange")
            Path(ziel, "Alpha Spiel [PPSA00001].ffpfsc").write_bytes(b"fertig nach dem Abbruch")
            mkpfs.set()
            self.assertTrue(_warten(lambda: f._uebergabe is None, 10))
        self.assertEqual(["fremd.txt"], sorted(os.listdir(ziel)), "nur das Ergebnis dieses Laufs ist weg")
        self.assertEqual([], [o for o in staging if os.path.isdir(o)])
        self.assertEqual(STRINGS["ps4pkg.status_cancelled"]["de"], f.auftrag_var.get())
        self.assertEqual(0.0, float(f.balken_gesamt.cget("value")))

    def test_hat_aufgabe_1_nichts_gebaut_wird_es_nicht_als_fertig_gemeldet(self) -> None:
        self._zustand_sichern()
        self._laden("alpha.pkg")
        f = self.f
        f.ziel_var.set(self.ordner)
        f.aktion_var.set("umwandeln")
        starten, _gesehen = self._aufgabe_1_attrappe(laeuft=False)
        with mock.patch.object(wz, "extrahieren", side_effect=self._entpacken_attrappe()), \
                mock.patch.object(self.app, "_launch_task", side_effect=starten):
            f._starten()
            self.assertTrue(_warten(lambda: f._job is None and f._uebergabe is None, 20))
        self.assertIn("Fehlgeschlagen", f.auftrag_var.get())
        self.assertIn(STRINGS["ps5pkg.log_convert_not_done"]["de"], f.protokoll.get("1.0", "end"))

    def test_scheitert_aufgabe_1_steht_nicht_fertig_da(self) -> None:
        self._zustand_sichern()
        self._laden("alpha.pkg")
        f = self.f
        f.ziel_var.set(self.ordner)
        f.aktion_var.set("umwandeln")
        starten, _gesehen = self._aufgabe_1_attrappe(ok=False)
        with mock.patch.object(wz, "extrahieren", side_effect=self._entpacken_attrappe()), \
                mock.patch.object(self.app, "_launch_task", side_effect=starten):
            f._starten()
            self.assertTrue(_warten(lambda: f._job is None and f._uebergabe is None, 20))
        self.assertIn("Fehlgeschlagen", f.auftrag_var.get())

    def _entpacken_starten(self, loeschen: "dict | None" = None) -> threading.Event:
        """Seite 7 entpackt fuer Aufgabe 1 und wartet dabei auf das gelieferte Ereignis."""
        self._zustand_sichern()
        self._laden("alpha.pkg")
        f, frei, echt = self.f, threading.Event(), self._entpacken_attrappe()
        ziel = os.path.join(self.ordner, "ziel")
        os.makedirs(ziel)
        f.ziel_var.set(ziel)
        f.aktion_var.set("umwandeln")
        f._format_waehlen("ffpfsc")
        for m in (mock.patch.object(wz, "extrahieren", side_effect=lambda *a, **k: (frei.wait(20), echt(*a, **k))[1]),
                  mock.patch.object(fz.Ps5PkgFenster, "_loeschen_vorbereiten", return_value=(True, loeschen))):
            m.start()
            self.addCleanup(m.stop)
        self.addCleanup(frei.set)
        f._starten()
        self.assertIsNotNone(f._job)
        return frei

    def test_solange_seite_7_fuer_aufgabe_1_entpackt_startet_keine_andere_aufgabe(self) -> None:
        """Gesamtpruefung 17.12.2026: Sonst hielt Seite 7 den Lauf der anderen Aufgabe fuer ihren eigenen."""
        app, f = self.app, self.f
        self.assertFalse(app._seite7_braucht_aufgabe_1())
        frei = self._entpacken_starten()
        self.assertTrue(app._seite7_braucht_aufgabe_1())
        faden = getattr(app, "_task_thread", None)
        app._set_mode_from_sidebar("unpack_to_exfat")
        with mock.patch.object(app, "_validate_source_path", side_effect=AssertionError("kam an der Sperre vorbei")) as pruefung:
            app._launch_task()
        pruefung.assert_not_called()
        self.assertIs(faden, getattr(app, "_task_thread", None))
        self.assertEqual([app._t("dialog.msg.seite7_braucht_aufgabe")], [a[1] for a in self.dialoge["info"]])
        starten, gesehen = self._aufgabe_1_attrappe()
        with mock.patch.object(app, "_launch_task", side_effect=lambda: (gesehen.update(frei=app._seite7_uebergibt), starten())):
            frei.set()
            self.assertTrue(_warten(lambda: f._job is None and f._uebergabe is None, 20))
        self.assertTrue(gesehen["frei"], "die eigene Uebergabe ist nicht gesperrt")
        self.assertFalse(app._seite7_uebergibt or app._seite7_braucht_aufgabe_1())
        self.assertTrue(f.auftrag_var.get().startswith("Fertig"))

    def test_archiv_und_seite_7_kommen_sich_nicht_in_die_quere(self) -> None:
        """Schlusspruefung 17.12.2026: Wurde bei der Uebergabe noch ein Archiv entpackt, wies Aufgabe 1 sie ab - die Arbeit von Seite 7 war weg."""
        app, f = self.app, self.f
        frei = self._entpacken_starten()
        meldungen = self.dialoge["info"]
        with mock.patch.object(app, "_get_runtime_temp_dir", side_effect=AssertionError("kam an der Sperre vorbei")) as weiter:
            app._archiv_als_quelle(os.path.join(self.ordner, "anderes.zip"))
        weiter.assert_not_called()
        self.assertFalse(getattr(app, "_archiv_laeuft", False))
        self.assertEqual([app._t("dialog.msg.seite7_braucht_aufgabe")], [a[1] for a in meldungen])
        # Umgekehrt: Solange ein Archiv entpackt wird, beginnt Seite 7 nichts, was danach Aufgabe 1 braucht.
        starten, _gesehen = self._aufgabe_1_attrappe()
        with mock.patch.object(app, "_launch_task", side_effect=starten):
            frei.set()
            self.assertTrue(_warten(lambda: f._job is None and f._uebergabe is None, 20))
        meldungen.clear()
        self.addCleanup(setattr, app, "_archiv_laeuft", False)
        app._archiv_laeuft = True
        f._starten()
        self.assertIsNone(f._job)
        self.assertEqual([app._t("quelle.archiv_noch_aktiv")], [a[1] for a in meldungen])

    def test_nur_ein_lauf_fuer_aufgabe_1_sperrt_die_anderen_aufgaben(self) -> None:
        f = self.f
        self.addCleanup(setattr, f, "_job", None)
        for art, gesperrt in (("umwandeln", True), ("pruefen", False), ("extrahieren", False), ("bauen", False), ("abbild", False)):
            with self.subTest(art=art):
                f._job = {"art": art}
                self.assertEqual(gesperrt, f.braucht_aufgabe_1())
        f._job = {"art": "umwandeln"}
        self.addCleanup(setattr, f, "_schliesst", False)
        f._schliesst = True
        self.assertFalse(f.braucht_aufgabe_1(), "eine geschlossene Seite sperrt nichts mehr")

    def test_der_erfolg_einer_fremden_aufgabe_loescht_die_quelle_nicht(self) -> None:
        """Gemessen am 17.12.2026 (echte Aufgabe 2): "Fertig. Die Umwandlung ist abgeschlossen." - und das nie umgewandelte Paket war weg."""
        app, f = self.app, self.f
        paket = os.path.join(self.ordner, "alpha.pkg")
        frei = self._entpacken_starten({"quelle": paket, "stempel": None})

        def abgewiesen() -> None:                            # dort arbeitet schon etwas anderes, und es wird gelingen
            app.is_running = True
            _WURZEL.after(600, lambda: (setattr(app, "is_running", False), setattr(app, "_last_task_ok", True)))

        with mock.patch.object(app, "_launch_task", side_effect=abgewiesen), \
                mock.patch.object(fz.Ps5PkgFenster, "_nach_erfolg") as nach_erfolg:
            frei.set()
            self.assertTrue(_warten(lambda: f._job is None and f._uebergabe is None, 20))
            _pumpen(1.0)
        nach_erfolg.assert_not_called()
        self.assertTrue(os.path.isfile(paket))
        self.assertIn("Fehlgeschlagen", f.auftrag_var.get())
        self.assertIn(STRINGS["ps5pkg.log_convert_not_done"]["de"], f.protokoll.get("1.0", "end"))
        self.assertEqual([], [o for o in f._staging if os.path.isdir(o)])

    def test_ein_anderer_aufgabenfaden_zaehlt_nicht_als_eigener_lauf(self) -> None:
        self._zustand_sichern()
        app, f = self.app, self.f
        for eigener in (True, False):
            with self.subTest(eigener=eigener), mock.patch.object(fz.Ps5PkgFenster, "_nach_erfolg") as nach_erfolg:
                faden = self._neuer_faden()
                if not eigener:
                    self._neuer_faden()
                f._uebergabe = {"staging": "", "gesehen": True, "faden": faden, "info": None, "ziel": self.ordner,
                                "ziel_vorher": None, "name": "x", "loeschen": {"quelle": "q", "stempel": None}}
                app.is_running, app._last_task_ok = False, True
                faden.join()
                app._task_thread.join()
                f._uebergabe_beobachten()
                self.assertIsNone(f._uebergabe)
                self.assertEqual(eigener, nach_erfolg.called)

    def test_waehrend_aufgabe_1_nachfragt_wartet_seite_7_und_abbrechen_trifft_nur_ihren_lauf(self) -> None:
        """Bis zum 17.12.2026 galt eine Rueckfrage, die laenger als 4 Sekunden offen stand, als "nicht begonnen"."""
        self._zustand_sichern()
        self._laden("alpha.pkg")
        app, f = self.app, self.f
        f.ziel_var.set(self.ordner)
        for begonnen in (True, False):
            with self.subTest(begonnen=begonnen), mock.patch.object(app, "_kill_task") as abbruch:
                f._uebergabe = f._uebergabe_neu("", f.aktuell, "")

                def fragt(begonnen=begonnen) -> None:
                    for _ in range(60):                      # ueber 4 s im Takt der Seite
                        f._uebergabe_beobachten()
                    self.assertIsNotNone(f._uebergabe, "die Rueckfrage steht noch offen")
                    f._abbrechen()
                    abbruch.assert_not_called()
                    if begonnen:
                        self._neuer_faden()

                with mock.patch.object(app, "_launch_task", side_effect=fragt):
                    self.assertEqual(begonnen, f._uebergeben(self.ordner))
                self.assertEqual(begonnen, abbruch.called)
                f._uebergabe = None

    def test_laeuft_im_hauptfenster_eine_aufgabe_wird_nicht_umgewandelt(self) -> None:
        self._zustand_sichern()
        self._laden("alpha.pkg")
        f = self.f
        f.ziel_var.set(self.ordner)
        f.aktion_var.set("umwandeln")
        self.app.is_running = True
        with mock.patch.object(wz, "extrahieren") as lauf:
            f._starten()
        lauf.assert_not_called()
        self.assertEqual(1, len(self.dialoge["info"]))
        self.assertIsNone(f._job)

    def test_ohne_dotnet_wird_nicht_gestartet(self) -> None:
        self._laden("alpha.pkg")
        f = self.f
        f.ziel_var.set(self.ordner)
        with mock.patch.object(wz, "dotnet_ordner", return_value=""), mock.patch.object(wz, "extrahieren") as lauf:
            f._starten()
        lauf.assert_not_called()
        self.assertEqual(1, len(self.dialoge["fehler"]))
        self.assertIn(wz.DOTNET_ADRESSE, str(self.dialoge["fehler"][0]))

    def test_ohne_werkzeug_wird_nicht_gestartet(self) -> None:
        self._laden("alpha.pkg")
        f = self.f
        f.ziel_var.set(self.ordner)
        with mock.patch.object(fz.Ps5PkgFenster, "_werkzeug", return_value=""), mock.patch.object(wz, "extrahieren") as lauf:
            f._starten()
        lauf.assert_not_called()
        self.assertEqual(1, len(self.dialoge["fehler"]))

    # ---------------- Spielordner als Quelle, Bau eines Pakets ----------------
    def _spielordner(self, name: str = "Spiel", titel: str = "Gamma Spiel", tid: str = "PPSA00003",
                     cid: str = "UP0000-PPSA00003_00-GAMMAGAMMAGAMMA0") -> str:
        ordner = os.path.join(self.ordner, name)
        os.makedirs(os.path.join(ordner, "sce_sys"))
        Path(ordner, "eboot.bin").write_bytes(b"\x7fELF" + bytes(100))
        Path(ordner, "sce_sys", "param.json").write_text(__import__("json").dumps({
            "titleId": tid, "contentId": cid, "contentVersion": "01.002.000", "applicationCategoryType": 0,
            "localizedParameters": {"defaultLanguage": "en-US", "en-US": {"titleName": titel}}}), encoding="utf-8")
        from PIL import Image
        Image.new("RGB", (8, 8), "red").save(os.path.join(ordner, "sce_sys", "icon0.png"))
        return ordner

    def _spielordner_laden(self, **kw) -> str:
        ordner = self._spielordner(**kw)
        self.f._pakete_hinzufuegen([ordner], waehlen=True)
        self.assertTrue(_warten(lambda: self.f.aktuell is not None and self.f.aktuell.pfad == ordner))
        # Das Spiel erscheint seit 18.11.2026 sofort; die Groesse wird danach gezaehlt und nachgetragen (``_groesse_nachtragen``).
        self.assertTrue(_warten(lambda: not self.f.aktuell.groesse_offen), "die Groesse wird nachgetragen")
        self.assertTrue(_warten(lambda: not self.f._pruefung_laeuft(self.f.aktuell) and not self.f._pruefung_war),
                        "die Pruefung der Karte wurde nicht fertig (und der Takt hat STARTEN noch nicht freigegeben)")
        return ordner

    def test_ein_spielordner_wird_gelesen_und_angezeigt(self) -> None:
        ordner = self._spielordner_laden()
        f = self.f
        info = f.aktuell
        self.assertTrue(info.ist_ordner)
        self.assertEqual(("Gamma Spiel", "PPSA00003", "UP0000-PPSA00003_00-GAMMAGAMMAGAMMA0"),
                         (info.titel, info.title_id, info.content_id))
        self.assertGreater(info.groesse, 100)
        self.assertTrue(os.path.isfile(info.icon) and not info.icon.startswith(ordner), "das Cover ist eine Kopie")
        self.assertEqual("Dump-Ordner", f.liste.item(ordner, "values")[2])
        self.assertEqual("Spielordner", f.paket_typ.cget("text"))
        self.assertEqual("Spielordner (Dump)", dict(f.tech.item(i, "values") for i in f.tech.get_children())["Quelle"])

    # ---------------- ein grosses Spiel erscheint sofort, die Groesse kommt nach (Meldung des Nutzers 18.11.2026) ----------------
    # Gemessen: Der Ordner von Ghost of Yotei (84.218 Dateien, 150,75 GB) brauchte 348 s, bis seine Groesse gezaehlt war - so lange
    # erschien das Spiel auf Seite 7 gar nicht, das vorige blieb stehen, und unten rechts stand nur "Lese 1 Paket(e) ...".
    def _langsame_groesse(self, summe: int = 123456, zwischenstand: int = 0):
        """Ersatz fuer ``wz.ordner_groesse``, der erst fertig wird, wenn der Test es erlaubt."""
        frei = threading.Event()
        self.addCleanup(frei.set)

        def groesse(ordner, melden=None, fortschritt=None, abbruch=None):
            if zwischenstand and fortschritt:
                fortschritt(zwischenstand)
            frei.wait(30)
            if melden:
                melden("[info] %s: 7 Dateien, 0.00 GB" % os.path.basename(ordner))
            return summe
        return frei, mock.patch.object(wz, "ordner_groesse", side_effect=groesse)

    def test_ein_grosses_spiel_erscheint_sofort_und_die_groesse_kommt_nach(self) -> None:
        frei, ersatz = self._langsame_groesse(summe=5 * 1024 ** 3)
        f = self.f
        with ersatz:
            ordner = self._spielordner()
            f._pakete_hinzufuegen([ordner], waehlen=True)
            self.assertTrue(_warten(lambda: f.aktuell is not None and f.aktuell.pfad == ordner),
                            "das Spiel erscheint, obwohl seine Groesse noch gezaehlt wird")
            info = f.aktuell
            self.assertTrue(info.groesse_offen)
            self.assertEqual("Gamma Spiel", info.titel)
            pending = self.f.t("ps5pkg.size_pending")
            self.assertIn(pending, f.paket_pfad.cget("text"))
            self.assertEqual(pending, f.liste.item(ordner, "values")[3])
            self.assertEqual(pending, f._groesse_text())
            self.assertEqual("disabled", str(f.start_knopf.cget("state")), "die Platzpruefung braucht die Groesse")
            f._starten()                                                    # ein Klick ginge dennoch nicht durch
            self.assertIsNone(f._job)
            self.assertEqual(f.t("ps5pkg.size_wait"), f.status_var.get())
            frei.set()
            self.assertTrue(_warten(lambda: not info.groesse_offen), "die Groesse wird nachgetragen")
        self.assertEqual(5 * 1024 ** 3, info.groesse)
        size_text = f._fmt(info.groesse)
        self.assertIn(size_text, f.paket_pfad.cget("text"))
        self.assertEqual(size_text, f.liste.item(ordner, "values")[3])
        self.assertTrue(_warten(lambda: str(f.start_knopf.cget("state")) == "normal"), "STARTEN ist danach frei")
        self.assertEqual(size_text, dict(f.tech.item(i, "values") for i in f.tech.get_children())[f.t("ps5pkg.prop_size")])

    def test_waehrend_die_groesse_gezaehlt_wird_steht_der_zwischenstand_in_der_statuszeile(self) -> None:
        frei, ersatz = self._langsame_groesse(zwischenstand=12000)
        with ersatz:
            ordner = self._spielordner()
            self.f._pakete_hinzufuegen([ordner], waehlen=True)
            self.assertTrue(_warten(lambda: "12000" in self.f.status_var.get()), self.f.status_var.get())
            self.assertEqual(self.f.t("ps5pkg.size_progress", name=os.path.basename(ordner), count=12000), self.f.status_var.get())
            frei.set()
            self.assertTrue(_warten(lambda: not self.f.aktuell.groesse_offen))
        self.assertTrue(_warten(lambda: "12000" not in self.f.status_var.get()), "danach steht wieder der Ruhetext da")

    def test_kommen_spiel_und_groesse_im_selben_takt_an_geht_die_groesse_nicht_verloren(self) -> None:
        """Bei einem kleinen Spiel zaehlt der Lesefaden die Groesse, noch bevor der Takt das Paket eingetragen hat: Beide Antworten
        liegen dann im selben Takt bereit, und das Paket muss zuerst in die Liste (sonst ginge die Groesse verloren)."""
        ordner = self._spielordner()
        info = wz.ordner_lesen(ordner, self.ordner, groesse=False)
        f = self.f
        with f._sperre:
            f._z["gelesen"].append(([info], ordner))
            f._z["groesse_zaehler"][ordner] = 1000
            f._z["groesse"].append((ordner, 4242))
        f._takt_arbeiten()
        self.assertIs(info, f.aktuell)
        self.assertEqual((4242, False), (info.groesse, info.groesse_offen))
        self.assertEqual(f._fmt(4242), f.liste.item(ordner, "values")[3])

    def test_scheitert_das_zaehlen_bleibt_das_spiel_anzeigbar_und_startbar_die_groesse_ist_unbekannt(self) -> None:
        with mock.patch.object(wz, "ordner_groesse", side_effect=OSError("Laufwerk weg")):
            ordner = self._spielordner()
            self.f._pakete_hinzufuegen([ordner], waehlen=True)
            self.assertTrue(_warten(lambda: self.f.aktuell is not None and not self.f.aktuell.groesse_offen))
        self.assertTrue(_warten(lambda: str(self.f.start_knopf.cget("state")) == "normal"), "das Spiel bleibt startbar")
        self.assertEqual(0, self.f.aktuell.groesse)
        self.assertTrue(self.f.aktuell.groesse_unbekannt, "keine Teilsumme als echte Groesse")
        unbekannt = self.f.t("ps5pkg.size_unknown")
        self.assertIn(unbekannt, self.f.paket_pfad.cget("text"))
        self.assertEqual(unbekannt, self.f.liste.item(ordner, "values")[3])
        self.assertEqual(unbekannt, self.f._groesse_text())
        self.assertEqual("normal", str(self.f.start_knopf.cget("state")))
        self.assertIn(self.f.t("ps5pkg.size_failed", name=os.path.basename(ordner)), self.f.protokoll.get("1.0", "end"))

    # ---------------- der Zaehler: ein Zaehler je Pfad, abbrechbar, das gewaehlte Spiel zuerst (Pruefung 19.11.2026) ----------------
    def _zaehler_attrappe(self, summe: int = 777):
        """Ersatz fuer ``wz.ordner_groesse``: zaehlt, bis ``frei`` gesetzt wird, und fragt dabei ``abbruch`` wie das Original."""
        frei = threading.Event()
        self.addCleanup(frei.set)
        ereignisse: list = []

        def groesse(ordner, melden=None, fortschritt=None, abbruch=None):
            ereignisse.append(("start", ordner))
            ende = time.monotonic() + 20
            while not frei.is_set() and time.monotonic() < ende:
                if abbruch is not None and abbruch():
                    ereignisse.append(("abgebrochen", ordner))
                    raise wz.GroesseAbgebrochen(ordner)
                time.sleep(0.01)
            ereignisse.append(("fertig", ordner))
            return summe
        return frei, ereignisse, mock.patch.object(wz, "ordner_groesse", side_effect=groesse)

    def test_dasselbe_spiel_noch_einmal_waehrend_des_zaehlens_ersetzt_den_zaehler(self) -> None:
        """Vorher zaehlte ein zweites Lesen dasselbe Spiel noch einmal, waehrend das erste noch lief: zwei ``scandir`` ueber dasselbe
        Laufwerk, und die schon gezaehlte Groesse ging verloren."""
        frei, ereignisse, ersatz = self._zaehler_attrappe(summe=4711)
        with ersatz:
            ordner = self._spielordner()
            self.f._pakete_hinzufuegen([ordner], waehlen=True)
            self.assertTrue(_warten(lambda: ("start", ordner) in ereignisse))
            self.f._pakete_hinzufuegen([ordner], waehlen=True)                 # noch einmal gewaehlt
            self.assertTrue(_warten(lambda: ("abgebrochen", ordner) in ereignisse), "der alte Zaehler endet von selbst")
            self.assertTrue(_warten(lambda: [e[0] for e in ereignisse].count("start") == 2), "ein neuer Zaehler beginnt")
            frei.set()
            self.assertTrue(_warten(lambda: self.f.aktuell is not None and not self.f.aktuell.groesse_offen))
            self.assertTrue(_warten(lambda: not self.f._pruefung_laeuft(self.f.aktuell)))
        arten = [e[0] for e in ereignisse]
        self.assertEqual((2, 1, 1), (arten.count("start"), arten.count("abgebrochen"), arten.count("fertig")), ereignisse)
        self.assertEqual(4711, self.f.aktuell.groesse)
        self.assertTrue(_warten(lambda: str(self.f.start_knopf.cget("state")) == "normal"), "STARTEN ist danach frei")

    def test_starten_wird_frei_auch_wenn_die_pruefung_vor_dem_naechsten_takt_endet(self) -> None:
        """Die meisten Spiele sind in unter einer Sekunde geprueft: Der Faden endet, bevor der Takt ihn je laufen sah. STARTEN wurde beim
        Beginn der Pruefung gesperrt und muss dann trotzdem freigegeben werden (``_pruefung_war`` steht schon beim Start)."""
        self._spielordner_laden()
        f = self.f
        f._einbauten_gemeldet = None                         # dieselbe Quelle noch einmal pruefen (ein neues Objekt gaebe dasselbe)
        f._bericht_faden = None
        gehalten = threading.Event()
        self.addCleanup(gehalten.set)
        with mock.patch.object(f.g, "_quelle_einbauten_zeilen", side_effect=lambda *a, **k: gehalten.wait(10) and None):
            f._bericht_aktualisieren()                       # der Faden laeuft: STARTEN ist jetzt gesperrt
            self.assertTrue(f._pruefung_laeuft(f.aktuell))
            self.assertEqual("disabled", str(f.start_knopf.cget("state")))
            gehalten.set()
            f._bericht_faden[1].join(10)                     # der Faden endet, bevor ein Takt ihn je laufen sah
        self.assertFalse(f._bericht_faden[1].is_alive())
        f._takt_arbeiten()                                   # der erste Takt danach merkt das Ende und gibt STARTEN frei
        self.assertEqual("normal", str(f.start_knopf.cget("state")), "STARTEN bleibt nach einer kurzen Pruefung nicht gesperrt")

    def test_nur_aufgabe_7_darf_die_gemeinsamen_haken_setzen(self) -> None:
        """Ein spaetes Ergebnis der Pruefung dieser Seite haette PlayGo/DLC EMU von Aufgabe 1 umgelegt, waehrend der Anwender dort ist."""
        modus = self.app.current_mode.get()
        self.addCleanup(self.app.current_mode.set, modus)
        for aufgabe, erwartet in (("pack_folder", False), ("pkg_fpkg", True)):
            with self.subTest(aufgabe=aufgabe):
                self.app.current_mode.set(aufgabe)
                self.assertEqual(erwartet, self.f._ist_aktive_aufgabe())

    def test_ein_aus_der_liste_genommener_eintrag_beendet_das_zaehlen(self) -> None:
        frei, ereignisse, ersatz = self._zaehler_attrappe()
        with ersatz:
            ordner = self._spielordner()
            self.f._pakete_hinzufuegen([ordner], waehlen=True)
            self.assertTrue(_warten(lambda: ("start", ordner) in ereignisse))
            werte = {opt.ORDNER: [], **opt.STANDARD}
            self.f.optionen_anwenden(werte, dict(werte), [ordner], [])          # "Entfernen" in den Optionen
            self.assertTrue(_warten(lambda: ("abgebrochen", ordner) in ereignisse), "Zaehlen fuer ein entferntes Spiel ist verschwendet")
        self.assertNotIn(("fertig", ordner), ereignisse)
        self.assertTrue(_warten(lambda: not self.f._z["groesse_zaehler"] and not self.f._z["zaehlt"]), "nichts bleibt haengen")

    def test_das_schliessen_des_fensters_beendet_das_zaehlen(self) -> None:
        frei, ereignisse, ersatz = self._zaehler_attrappe()
        with ersatz:
            ordner = self._spielordner()
            self.f._pakete_hinzufuegen([ordner], waehlen=True)
            self.assertTrue(_warten(lambda: ("start", ordner) in ereignisse))
            self.f._schliesst = True
            self.assertTrue(_warten(lambda: ("abgebrochen", ordner) in ereignisse), "Schliessen beendet das Zaehlen")
            self.f._schliesst = False                                              # das Fenster soll fuer den Abbau heil bleiben

    def test_das_gewaehlte_spiel_wird_zuerst_gezaehlt(self) -> None:
        """Bei einem Ordner mit mehreren Spielen wartete STARTEN sonst auf die Zaehlung aller voranstehenden."""
        frei, ereignisse, ersatz = self._zaehler_attrappe()
        with ersatz:
            a = self._spielordner(name="a", titel="Eins", tid="PPSA00021", cid="UP0000-PPSA00021_00-AAAAAAAAAAAAAAAA")
            b = self._spielordner(name="b", titel="Zwei", tid="PPSA00022", cid="UP0000-PPSA00022_00-BBBBBBBBBBBBBBBB")
            self.f._lesen_starten([a, b], waehlen=b)
            self.assertTrue(_warten(lambda: ("start", b) in ereignisse))
            _pumpen(0.2)
            self.assertEqual([("start", b)], ereignisse, "a wartet, bis b gezaehlt ist")
            frei.set()
            self.assertTrue(_warten(lambda: ("fertig", a) in ereignisse))
        self.assertEqual([("start", b), ("fertig", b), ("start", a), ("fertig", a)], ereignisse)

    def test_aktualisieren_zaehlt_das_gewaehlte_spiel_zuerst(self) -> None:
        """AKTUALISIEREN las alle Spiele ohne ``waehlen``: STARTEN wartete auf die Zaehlung aller voranstehenden."""
        a = self._spielordner(name="a", titel="Eins", tid="PPSA00041", cid="UP0000-PPSA00041_00-AAAAAAAAAAAAAAAA")
        b = self._spielordner(name="b", titel="Zwei", tid="PPSA00042", cid="UP0000-PPSA00042_00-BBBBBBBBBBBBBBBB")
        self.f._lesen_starten([a, b], waehlen=b)
        self.assertTrue(_warten(lambda: self.f.aktuell is not None and self.f.aktuell.pfad == b and not self.f.aktuell.groesse_offen
                                and all(not i.groesse_offen for i in self.f.pakete) and len(self.f.pakete) == 2))
        frei, ereignisse, ersatz = self._zaehler_attrappe()
        with ersatz:
            self.f._bibliothek_aktualisieren()
            self.assertTrue(_warten(lambda: ("start", b) in ereignisse))
            _pumpen(0.2)
            self.assertEqual([("start", b)], ereignisse, "das gewaehlte Spiel b zuerst, a wartet")
            frei.set()
            self.assertTrue(_warten(lambda: ("fertig", a) in ereignisse))

    def test_ein_zaehler_ohne_nachtrag_laesst_den_zwischenstand_nicht_in_der_statuszeile_stehen(self) -> None:
        """AKTUALISIEREN, waehrend gezaehlt wird, und der Ordner ist inzwischen weg: Es wird nichts neu gelesen, der Zaehler endet ohne
        Ergebnis, und nichts setzte die Statuszeile zurueck (Korrektur-Pruefung 19.11.2026)."""
        import shutil
        frei, ereignisse, ersatz = self._zaehler_attrappe()
        with ersatz:
            ordner = self._spielordner()
            self.f._pakete_hinzufuegen([ordner], waehlen=True)
            fortschritt = self.f.t("ps5pkg.size_progress", name=os.path.basename(ordner), count=0)
            self.assertTrue(_warten(lambda: self.f.status_var.get() == fortschritt), self.f.status_var.get())
            shutil.rmtree(ordner)                                                  # das Laufwerk ist weg
            self.f._bibliothek_aktualisieren()                                     # pfade ist leer: nichts wird neu gelesen
            self.assertTrue(_warten(lambda: ("abgebrochen", ordner) in ereignisse), "der Zaehler endet")
            self.assertTrue(_warten(lambda: self.f.status_var.get() == self.f.t("ps5pkg.status_idle")),
                            "der Zwischenstand bleibt nicht stehen: " + self.f.status_var.get())

    def test_eine_andere_meldung_bleibt_waehrend_des_zaehlens_stehen(self) -> None:
        """Der Zwischenstand ueberschrieb jede Meldung nach hoechstens 250 ms (Lesefehler, "Groesse wird noch berechnet")."""
        frei, ereignisse, ersatz = self._zaehler_attrappe()
        with ersatz:
            ordner = self._spielordner()
            self.f._pakete_hinzufuegen([ordner], waehlen=True)
            fortschritt = self.f.t("ps5pkg.size_progress", name=os.path.basename(ordner), count=0)
            self.assertTrue(_warten(lambda: self.f.status_var.get() == fortschritt), self.f.status_var.get())
            self.f._status("Eine andere Meldung")
            _pumpen(0.7)                                                          # mehrere Takte
            self.assertEqual("Eine andere Meldung", self.f.status_var.get())
            frei.set()
            self.assertTrue(_warten(lambda: not self.f.aktuell.groesse_offen))
        self.assertTrue(_warten(lambda: self.f.status_var.get() == self.f.t("ps5pkg.status_idle")), "danach steht der Ruhetext da")

    def test_ein_nachtrag_fuer_ein_entferntes_spiel_raeumt_die_statuszeile_auf(self) -> None:
        f = self.f
        pfad = os.path.join(self.ordner, "weg")
        with f._sperre:
            f._z["groesse_zaehler"][pfad] = 5
        f._status(f.t("ps5pkg.size_progress", name="weg", count=5))
        f._groesse_nachtragen(pfad, 123)
        self.assertEqual(f.t("ps5pkg.status_idle"), f.status_var.get(), "die Zeile bleibt nicht auf einem Spiel stehen, das es nicht mehr gibt")
        self.assertEqual({}, f._z["groesse_zaehler"])

    def test_der_nachtrag_fasst_die_seitenleiste_nur_an_wenn_die_seite_zu_sehen_ist(self) -> None:
        """Das Zaehlen dauert; der Anwender kann inzwischen bei einer anderen Aufgabe sein, deren Quelle die Seitenleiste zeigt."""
        ordner = self._spielordner_laden()
        info = self.f.aktuell
        for sichtbar in (False, True):
            with self.subTest(sichtbar=sichtbar), mock.patch.object(self.f.win, "winfo_ismapped", return_value=sichtbar), \
                    mock.patch.object(self.f, "_spielinfo_zeigen") as zeigen:
                info.groesse_offen = True
                with self.f._sperre:
                    self.f._z["groesse_zaehler"][ordner] = 1
                self.f._groesse_nachtragen(ordner, 9)
                self.assertEqual(1 if sichtbar else 0, zeigen.call_count)

    def test_ein_fehler_bei_einem_nachtrag_verliert_die_uebrigen_nicht(self) -> None:
        a = self._spielordner_laden(name="a", titel="Eins", tid="PPSA00031", cid="UP0000-PPSA00031_00-AAAAAAAAAAAAAAAA")
        b = self._spielordner_laden(name="b", titel="Zwei", tid="PPSA00032", cid="UP0000-PPSA00032_00-BBBBBBBBBBBBBBBB")
        gerufen: list = []
        echt = self.f._groesse_nachtragen

        def nachtragen(pfad, summe):
            gerufen.append(pfad)
            if pfad == a:
                raise RuntimeError("Fehler im Nachtrag")
            echt(pfad, summe)
        with self.f._sperre:
            self.f._z["groesse"].extend([(a, 1), (b, 2)])
        with mock.patch.object(self.f, "_groesse_nachtragen", side_effect=nachtragen):
            self.f._takt_arbeiten()                                                # wirft nicht
        self.assertEqual([a, b], gerufen)

    # ---------------- Gegenlese 19.11.2026: Teilsumme, Ergebnis des alten Pakets, entferntes Spiel, Takt ----------------
    def test_ein_teilweise_gezaehltes_spiel_zeigt_mind_und_rechnet_mit_der_untergrenze(self) -> None:
        """Ein nicht lesbarer Ordner (``System Volume Information`` in der Laufwerkswurzel) machte die ganze Groesse "unbekannt" - und
        die Platzpruefung rechnete mit 0 (frueher, mit ``os.walk``, galt die Teilsumme still). Jetzt: untere Schranke, ehrlich angezeigt."""
        ausnahme = wz.GroesseUnvollstaendig("2 Eintraege nicht lesbar", 5000, 3)
        with mock.patch.object(wz, "ordner_groesse", side_effect=ausnahme):
            ordner = self._spielordner()
            self.f._pakete_hinzufuegen([ordner], waehlen=True)
            self.assertTrue(_warten(lambda: self.f.aktuell is not None and not self.f.aktuell.groesse_offen))
        info = self.f.aktuell
        self.assertEqual((5000, True, False), (info.groesse, info.groesse_unvollstaendig, info.groesse_unbekannt))
        text = self.f.t("ps5pkg.size_partial", groesse=self.f._fmt(5000))
        self.assertIn(text, self.f.paket_pfad.cget("text"))
        self.assertEqual(text, self.f.liste.item(ordner, "values")[3])
        self.assertEqual(text, self.f._groesse_text())
        self.assertEqual(text, dict(self.f.tech.item(i, "values") for i in self.f.tech.get_children())[self.f.t("ps5pkg.prop_size")])
        self.assertTrue(_warten(lambda: str(self.f.start_knopf.cget("state")) == "normal"), "das Spiel bleibt startbar")

    def test_ein_nachtrag_ohne_unvollstaendig_nimmt_die_marke_zurueck(self) -> None:
        ordner = self._spielordner_laden()
        info = self.f.aktuell
        info.groesse_unvollstaendig = True
        self.f._groesse_nachtragen(ordner, 77, info, False)
        self.assertEqual((77, False), (info.groesse, info.groesse_unvollstaendig))

    def test_das_ergebnis_eines_alten_zaehlers_gilt_nicht_fuer_das_neu_gelesene_spiel(self) -> None:
        """AKTUALISIEREN, kurz nachdem der erste Zaehler fertig wurde: Beide Antworten liegen im selben Takt bereit. Die Summe des alten
        Pakets trug sonst am neuen ``groesse_offen`` ab - STARTEN frei, obwohl das neue noch zaehlt."""
        import copy
        ordner = self._spielordner_laden()
        neu = self.f.aktuell
        alt = copy.copy(neu)                                                       # dasselbe Spiel, ein anderes Objekt
        neu.groesse_offen = True
        with self.f._sperre:
            self.f._z["groesse_zaehler"][ordner] = 3
        self.f._groesse_nachtragen(ordner, 111, alt)
        self.assertTrue(neu.groesse_offen, "das Ergebnis des alten Pakets trifft das neue nicht")
        self.assertEqual({ordner: 3}, self.f._z["groesse_zaehler"], "der Zwischenstand des neuen Zaehlers bleibt")
        self.f._groesse_nachtragen(ordner, 222, neu)
        self.assertEqual((222, False), (neu.groesse, neu.groesse_offen))
        self.assertEqual({}, self.f._z["groesse_zaehler"])

    def test_der_zaehler_legt_sein_paket_und_die_marke_unvollstaendig_ins_ergebnis(self) -> None:
        ordner = self._spielordner_laden()
        info = self.f.aktuell
        for ausnahme, erwartet in ((None, (ordner, 5, info, False)),
                                   (wz.GroesseUnvollstaendig("x", 9, 2), (ordner, 9, info, True))):
            with self.subTest(unvollstaendig=ausnahme is not None):
                with self.f._sperre:
                    self.f._z["groesse"].clear()
                if ausnahme is None:
                    ersatz = mock.patch.object(wz, "ordner_groesse", return_value=5)
                else:
                    ersatz = mock.patch.object(wz, "ordner_groesse", side_effect=ausnahme)
                with ersatz:
                    self.f._groesse_zaehlen(ordner, info)
                self.assertEqual([erwartet], self.f._z["groesse"])

    def test_eine_verbindung_im_spielordner_steht_vor_dem_start_im_protokoll(self) -> None:
        """Dump Forge lehnt einen Spielordner mit Verknuepfung oder Junction ab (``symlink (not followed)``, gemessen 19.11.2026), der Fehler
        kam erst nach STARTEN und englisch. Der Zaehler meldet es beim Lesen: auf Deutsch, mit dem Namen der Verbindung."""
        import subprocess
        if sys.platform != "win32":
            self.skipTest("NTFS-Verbindungen gibt es nur unter Windows")
        ordner = self._spielordner()
        ziel = os.path.join(self.ordner, "verbindungsziel")
        os.makedirs(ziel)
        pfad = os.path.join(ordner, "Verbindung")
        lauf = subprocess.run(["cmd", "/c", "mklink", "/J", pfad, ziel], capture_output=True)
        if lauf.returncode != 0:
            self.skipTest("keine NTFS-Verbindung moeglich")
        self.addCleanup(os.rmdir, pfad)                                            # die Verbindung zuerst loesen, nie das Ziel mitnehmen
        info = wz.ordner_lesen(ordner, self.ordner, groesse=False)
        zeilen: list = []
        with mock.patch.object(self.f, "_melden", side_effect=zeilen.append):
            self.f._groesse_zaehlen(ordner, info)
        warnungen = [z for z in zeilen if "[WARNUNG]" in z and "Verbindung" in z and "Dump Forge" in z]
        self.assertEqual(1, len(warnungen), zeilen)

    def test_ein_waehrend_des_lesens_entferntes_spiel_kommt_nicht_wieder_in_die_liste(self) -> None:
        """Das Lesen lief schon, als der Anwender das Spiel in den Optionen entfernte: Es wurde danach doch eingetragen, sein Zaehler
        endete sofort (``verworfen``), und es stand fuer immer auf "Groesse wird berechnet" - STARTEN gesperrt."""
        ordner = self._spielordner()
        info = wz.ordner_lesen(ordner, self.ordner, groesse=False)
        with self.f._sperre:
            self.f._z["verworfen"].add(ordner)
        self.f._gelesen_uebernehmen([info], ordner)
        self.assertEqual([], [i.pfad for i in self.f.pakete if i.pfad == ordner])
        self.assertFalse(self.f.liste.exists(ordner))
        self.assertIsNone(self.f.aktuell)
        with self.f._sperre:                                                       # wieder hinzugefuegt: ``_lesen_starten`` raeumt es aus
            self.f._z["verworfen"].difference_update([ordner])
        self.f._gelesen_uebernehmen([info], ordner)
        self.assertEqual([ordner], [i.pfad for i in self.f.pakete])

    def test_ein_fehler_im_takt_vor_den_groessen_verliert_die_abgeholten_ergebnisse_nicht(self) -> None:
        ordner = self._spielordner_laden()
        info = self.f.aktuell
        info.groesse_offen = True
        with self.f._sperre:
            self.f._z["groesse"].append((ordner, 5, info, False))
            self.f._z["gelesen"].append(([], ""))
        with mock.patch.object(self.f, "_gelesen_uebernehmen", side_effect=RuntimeError("kaputt")), self.assertRaises(RuntimeError):
            self.f._takt_arbeiten()
        self.assertEqual((5, False), (info.groesse, info.groesse_offen), "die Groesse wurde trotzdem eingetragen")

    def test_nach_den_groessen_werden_die_knoepfe_auch_bei_einem_fehler_im_nachtrag_neu_beurteilt(self) -> None:
        ordner = self._spielordner_laden()
        with mock.patch.object(self.f, "_groesse_nachtragen", side_effect=RuntimeError("x")), \
                mock.patch.object(self.f, "_knoepfe_pruefen") as pruefen:
            self.f._groessen_nachtragen([(ordner, 1)], {})
        pruefen.assert_called()

    def test_wird_das_gewaehlte_spiel_neu_gelesen_zeigt_aktuell_auf_das_neue_objekt(self) -> None:
        """AKTUALISIEREN und dasselbe Spiel noch einmal: Das neue Objekt ersetzt das alte in der Liste. Blieb ``aktuell`` das alte, behielt
        es "Groesse wird berechnet" fuer immer (der Nachtrag trifft nur das neue) - STARTEN dauerhaft grau."""
        ordner = self._spielordner_laden()
        alt = self.f.aktuell
        self.f._pakete_hinzufuegen([ordner])                                      # ohne waehlen: die Liste meldet es so
        self.assertTrue(_warten(lambda: self.f.aktuell is not alt), "das neue Objekt ist das gewaehlte")
        self.assertIn(self.f.aktuell, self.f.pakete)
        self.assertTrue(_warten(lambda: not self.f.aktuell.groesse_offen))
        self.assertTrue(_warten(lambda: str(self.f.start_knopf.cget("state")) == "normal"), "STARTEN ist danach frei")
        self.assertIs(self.f._bericht_faden[0], self.f.aktuell, "das neu gelesene Spiel wird neu geprueft")

    def test_ein_zweites_spiel_erscheint_auch_dann_sofort_wenn_das_erste_noch_zaehlt(self) -> None:
        """Der Fall des Nutzers: Ein Spiel mit langer Groessenberechnung blockiert nicht die Anzeige des naechsten."""
        frei, ersatz = self._langsame_groesse()
        with ersatz:
            gross = self._spielordner(name="gross", titel="Gross", tid="PPSA00011", cid="UP0000-PPSA00011_00-GROSSGROSSGROSS00")
            klein = self._spielordner(name="klein", titel="Klein", tid="PPSA00012", cid="UP0000-PPSA00012_00-KLEINKLEINKLEIN00")
            self.f._pakete_hinzufuegen([gross], waehlen=True)
            self.assertTrue(_warten(lambda: self.f.aktuell is not None and self.f.aktuell.pfad == gross))
            self.f._pakete_hinzufuegen([klein], waehlen=True)
            self.assertTrue(_warten(lambda: self.f.aktuell.pfad == klein), "das zweite Spiel wird gezeigt")
            self.assertEqual("Klein", self.f.aktuell.titel)
            frei.set()
            self.assertTrue(_warten(lambda: all(not i.groesse_offen for i in self.f.pakete)))

    def test_ein_ordner_mit_spielordnern_und_paketen_liefert_alles(self) -> None:
        self._spielordner(name="a_spiel")
        self._spielordner(name="b_spiel", titel="Delta", tid="PPSA00004", cid="UP0000-PPSA00004_00-DELTADELTADELTA00")
        gefunden = [os.path.basename(p) for p in self.f._quellen_in(self.ordner)]
        self.assertEqual(["alpha.pkg", "beta.pkg", "a_spiel", "b_spiel"], gefunden)
        self.assertEqual([os.path.join(self.ordner, "a_spiel")], self.f._quellen_in(os.path.join(self.ordner, "a_spiel")))

    def test_fuer_einen_spielordner_gibt_es_nur_erstellen_und_umwandeln(self) -> None:
        self._spielordner_laden()
        f = self.f
        self.assertTrue(f._aktion_moeglich("umwandeln"))
        self.assertFalse(f._aktion_moeglich("extrahieren"))
        self.assertFalse(f._aktion_moeglich("pruefen"))
        self.assertTrue(f._format_moeglich("pkg"))
        f.aktion_var.set("pruefen")
        f._paket_waehlen(f.aktuell)
        self.assertEqual("umwandeln", f.aktion_var.get(), "eine Aktion, die es hier nicht gibt, springt zurueck")

    def test_die_kachel_paket_gibt_es_nur_fuer_einen_spielordner(self) -> None:
        self._laden("alpha.pkg")
        f = self.f
        self.assertFalse(f._format_moeglich("pkg"))
        f._format_waehlen("pkg")
        self.assertEqual("ffpfsc", f.format_schluessel)
        self.assertIn("Spielordner", f.status_var.get())
        ordner = self._spielordner_laden()
        f._format_waehlen("pkg")
        self.assertEqual("pkg", f.format_schluessel)
        self.assertEqual(".pkg", f.format_var.get())
        ausgabe = f.ergebnis_var["output"].get()
        self.assertEqual(os.path.basename(os.path.normpath(ordner)) + ".pkg", ausgabe,
                         "wie Aufgabe 6: der Name des Spielordners (Vorgabe {name}), Dump Forge bekommt ihn mit --output")
        self.assertFalse(ausgabe.startswith("UP0000-"), "nicht die Content-ID von LibProsperoPkg")
        self.assertTrue(ordner)
        self.f._pakete_hinzufuegen([os.path.join(self.ordner, "alpha.pkg")], waehlen=True)
        self.assertTrue(_warten(lambda: f.aktuell is not None and not f.aktuell.ist_ordner))
        # Seit 18.11.2026 springt die Wahl auf die Vorgabe (.ffpkg), nicht mehr fest auf .ffpfsc.
        self.assertEqual("ffpkg", f.format_schluessel, "fuer ein Paket springt die Wahl zurueck")

    def test_beim_schliessen_bleibt_der_spielordner_unberuehrt(self) -> None:
        ordner = self._spielordner_laden()
        kopie = os.path.dirname(self.f.aktuell.icon)
        self.assertTrue(os.path.isdir(kopie))
        self.f.win.destroy()
        _pumpen(0.1)
        self.assertTrue(os.path.isfile(os.path.join(ordner, "sce_sys", "icon0.png")))
        self.assertTrue(os.path.isfile(os.path.join(ordner, "sce_sys", "param.json")))
        self.assertTrue(os.path.isfile(os.path.join(ordner, "eboot.bin")))
        self.assertFalse(os.path.exists(kopie), "nur die Kopie des Covers wird entfernt")

    def test_ein_paket_wird_nicht_entpackt_wenn_der_arbeitsplatz_fehlt(self) -> None:
        self._laden("alpha.pkg")
        f = self.f
        f.ziel_var.set(self.ordner)
        f.aktion_var.set("umwandeln")
        with mock.patch.object(fz.shutil, "disk_usage", return_value=mock.Mock(free=1000)), \
                mock.patch.object(wz, "extrahieren") as lauf:
            f._starten()
        lauf.assert_not_called()
        self.assertEqual(1, len(self.dialoge["fehler"]))

    def test_ein_spielordner_geht_ohne_entpacken_an_aufgabe_1(self) -> None:
        self._zustand_sichern()
        ordner = self._spielordner_laden()
        f = self.f
        ziel = os.path.join(self.ordner, "ziel")
        os.makedirs(ziel)
        f.ziel_var.set(ziel)
        f._format_waehlen("exfat")
        gesehen = {}

        def starten() -> None:
            gesehen["quelle"] = self.app.source_path.get()
            gesehen["format"] = self.app.target_format.get()
            self.app.is_running = True
            self.app._last_task_ok = False
            self._neuer_faden()

            def fertig() -> None:
                self.app.is_running = False
                self.app._last_task_ok = True
            _WURZEL.after(500, fertig)

        with mock.patch.object(wz, "extrahieren") as entpacken, mock.patch.object(self.app, "_launch_task", side_effect=starten):
            f._starten()
            self.assertTrue(_warten(lambda: f._uebergabe is None, 20))
        entpacken.assert_not_called()
        self.assertEqual(ordner, gesehen["quelle"])
        self.assertEqual(self.app._zielformat_label("exfat", "pack_folder", ordner), gesehen["format"])
        self.assertTrue(f.auftrag_var.get().startswith("Fertig"))
        self.assertTrue(os.path.isfile(os.path.join(ordner, "eboot.bin")), "der Spielordner wird nicht aufgeraeumt")

    # ---------------- Schliessen ----------------
    def test_beim_schliessen_wird_aufgeraeumt(self) -> None:
        cover = tempfile.mkdtemp(prefix="ps5conv_pkgcover_")
        staging = tempfile.mkdtemp(prefix="ps5conv_ps5pkg_")
        self.f._cover_ordner.append(cover)
        self.f._staging.append(staging)
        self.f.win.destroy()
        _pumpen(0.1)
        self.assertFalse(os.path.exists(cover))
        self.assertFalse(os.path.exists(staging))
        self.assertIsNone(getattr(self.app, fz.FENSTER_ATTRIBUT, None))

    def test_beim_schliessen_wird_auch_ein_noch_nicht_uebernommenes_cover_geraeumt(self) -> None:
        """Vor-Release-Pruefung 14.12.2026: Ein gelesenes Paket, das der Takt noch nicht abgeholt hatte, liess beim Schliessen
        seinen ``ps5conv_pkgcover_*`` liegen (bis zur Startpflege). Gegenprobe: das schon uebernommene Cover geht wie bisher."""
        uebernommen = tempfile.mkdtemp(prefix="ps5conv_pkgcover_")
        offen = tempfile.mkdtemp(prefix="ps5conv_pkgcover_")
        self.addCleanup(APP._rmtree_force, uebernommen, True)
        self.addCleanup(APP._rmtree_force, offen, True)
        info = _info("gamma.pkg", "Gamma", "PPSA00003")
        info.arbeit = offen
        self.f._cover_ordner.append(uebernommen)
        with self.f._sperre:
            self.f._z["gelesen"].append(([info], ""))
        self.f.win.destroy()                                     # ohne Pumpen dazwischen: der Takt kommt nicht mehr dran
        _pumpen(0.1)
        self.assertFalse(os.path.exists(uebernommen))
        self.assertFalse(os.path.exists(offen), "das noch nicht uebernommene Cover bleibt nicht liegen")
        self.assertEqual([], self.f._z["gelesen"])

    def test_ein_lesen_das_erst_nach_dem_schliessen_endet_raeumt_sein_cover(self) -> None:
        """Das Fenster schliesst, waehrend ein Paket gelesen wird: Der Lesefaden legt sein Ergebnis nicht mehr ab, sondern raeumt
        den Cover-Ordner selbst weg."""
        cover = tempfile.mkdtemp(prefix="ps5conv_pkgcover_")
        self.addCleanup(APP._rmtree_force, cover, True)
        begonnen, weiter = threading.Event(), threading.Event()

        def lesen(_w, pfad, _a=None, **_k):
            begonnen.set()
            weiter.wait(10)
            info = _info("gamma.pkg", "Gamma", "PPSA00003", pfad=pfad)
            info.arbeit = cover
            return info

        with mock.patch.object(wz, "lesen", side_effect=lesen):
            self.f._lesen_starten([next(iter(self.pakete))])
            self.assertTrue(begonnen.wait(10))
            self.f.win.destroy()
            weiter.set()
            self.assertTrue(_warten(lambda: not os.path.exists(cover)), "der Lesefaden raeumt sein Cover nach dem Schliessen")
            self.assertTrue(_warten(lambda: self.f._z["lesen_laeuft"] == 0))
        self.assertEqual([], self.f._z["gelesen"], "nichts wartet mehr auf einen Takt, den es nicht mehr gibt")

    def test_laeuft_ein_auftrag_fragt_das_schliessen_nach(self) -> None:
        self.f._job = {"art": "extrahieren", "info": None, "ziel": ""}
        self.dialoge["frage"].clear()
        with mock.patch.object(fz.messagebox, "askyesno", return_value=False) as frage:
            self.f._schliessen()
        frage.assert_called_once()
        self.assertTrue(self.f.win.winfo_exists())
        self.f._job = None

    # ---------------- Auf die PS5 entpacken (seit v1.9.72) ----------------
    def _konsole(self, **einstellung):
        """Fenster mit geladenem Paket, Aktion "Auf die PS5 entpacken" und eingetragener Adresse samt Ordner."""
        self._laden("alpha.pkg")
        f = self.f
        alt = f.adresse_var.get()
        self.addCleanup(f.adresse_var.set, alt)               # dieselbe Variable wie in der Ansicht KONSOLE
        f.adresse_var.set(einstellung.get("adresse", "10.0.0.5"))
        f.fern_var.set(einstellung.get("fern", "/mnt/usb0/Alpha"))
        f.aktion_var.set(fz.AKTION_KONSOLE)
        f._aktion_geaendert()
        return f

    def _direkt(self, ergebnis=None, fehler=None, vorhanden=False, ja_nein_abbrechen=None, bestaetigt=True):
        """Ersetzt FTP und pkg_direkt: gibt die Aufrufe zurueck. ``ja_nein_abbrechen`` ist die Antwort der Dreifachfrage."""
        aufrufe: list = []
        fragen: list = []

        def direkt(werkzeug, paket, adresse, fern, **kw):
            aufrufe.append({"werkzeug": werkzeug, "paket": paket, "adresse": adresse, "fern": fern,
                            "fortsetzen": kw.get("fortsetzen")})
            if fehler is not None:
                raise fehler
            stand = ergebnis or fz.ftp.Fortschritt(dateien=3, dateien_gesamt=3, bytes=3 * 1024 ** 2, bytes_gesamt=3 * 1024 ** 2)
            kw["auf_fortschritt"](stand)
            return stand

        stuetzen = (
            mock.patch.object(fz.pkg_direkt, "direkt_entpacken", side_effect=direkt),
            mock.patch.object(fz.ftp, "vorhanden", return_value=vorhanden),
            mock.patch.object(fz.messagebox, "askyesnocancel",
                              side_effect=lambda *a, **k: (fragen.append(a), ja_nein_abbrechen)[1]),
            mock.patch.object(fz.messagebox, "askyesno",
                              side_effect=lambda *a, **k: (fragen.append(a), bestaetigt)[1]),
        )
        for s in stuetzen:
            s.start()
            self.addCleanup(s.stop)
        return aufrufe, fragen

    def test_die_aktion_zeigt_adresse_und_ordner_statt_des_zielordners(self) -> None:
        f = self._konsole()
        self.assertEqual("pack", f.fern_reihe.winfo_manager())
        self.assertEqual("", f.ziel_reihe.winfo_manager(), "der Zielordner auf dem PC passt hier nicht")
        self.assertEqual("", f.ueberschreiben.winfo_manager(), "ohne Zielordner auf dem PC kein Haken dafuer")
        self.assertEqual("10.0.0.5:/mnt/usb0/Alpha", f.ergebnis_var["output"].get())
        self.assertNotEqual("disabled", str(f.format_box.cget("state")))
        f.aktion_var.set("extrahieren")
        f._aktion_geaendert()
        self.assertEqual("", f.fern_reihe.winfo_manager())
        self.assertEqual("pack", f.ziel_reihe.winfo_manager())
        f._haken_anordnen(3000)
        self.assertEqual("grid", f.ueberschreiben.winfo_manager(), "der Haken steht im Raster der Haken unter dem Zielordner")

    def test_ein_spielordner_kennt_die_aktion_nicht(self) -> None:
        self._laden("alpha.pkg")
        self.f.aktuell.pfad = self.ordner
        self.f.aktuell.typ = wz.TYP_ORDNER
        self.assertFalse(self.f._aktion_moeglich(fz.AKTION_KONSOLE))
        self.assertTrue(self.f._aktion_moeglich(fz.AKTION_UMWANDELN))

    def test_ohne_adresse_wird_nicht_gestartet(self) -> None:
        f = self._konsole(adresse="  ")
        aufrufe, _fragen = self._direkt()
        f._starten()
        self.assertIsNone(f._job)
        self.assertEqual([], aufrufe)
        self.assertIn(STRINGS["ps5pkg.err_no_address"]["de"], [d[1] for d in self.dialoge["fehler"]])

    def test_die_wurzel_der_konsole_ist_kein_ziel(self) -> None:
        f = self._konsole(fern=" / ")
        aufrufe, _fragen = self._direkt()
        f._starten()
        self.assertIsNone(f._job)
        self.assertEqual([], aufrufe)
        self.assertIn(STRINGS["ps5pkg.err_no_remote"]["de"], [d[1] for d in self.dialoge["fehler"]])

    def test_entpacken_auf_die_ps5_ruft_pkg_direkt_und_meldet_fertig(self) -> None:
        f = self._konsole(fern="mnt/usb0/Alpha/")
        aufrufe, fragen = self._direkt()
        f._starten()
        self.assertTrue(_ende(f))
        self.assertEqual(1, len(aufrufe))
        self.assertEqual(("10.0.0.5", "/mnt/usb0/Alpha", False), (aufrufe[0]["adresse"], aufrufe[0]["fern"], aufrufe[0]["fortsetzen"]))
        self.assertEqual(next(iter(self.pakete)), aufrufe[0]["paket"])
        self.assertEqual(1, len(fragen), "eine Bestaetigung mit Groesse und Dauer")
        self.assertIn("/mnt/usb0/Alpha", fragen[0][1])
        self.assertTrue(f.auftrag_var.get().startswith("Fertig. Auf die PS5 entpackt: /mnt/usb0/Alpha"), f.auftrag_var.get())
        self.assertEqual(100.0, float(f.balken["value"]))
        log = f.protokoll.get("1.0", "end")
        self.assertIn("Fertig: 3 Dateien", log)
        self.assertEqual("/mnt/usb0/Alpha", f.fern_var.get(), "der Ordner steht danach normalisiert da")
        self.assertEqual("/mnt/usb0/Alpha", self.app._load_setting(fz.EINST_FERN, ""), "und ist gemerkt")

    def test_ein_vorhandenes_ziel_fragt_dreifach_und_gibt_fortsetzen_weiter(self) -> None:
        f = self._konsole()
        for antwort, fortsetzen in ((True, True), (False, False)):
            with self.subTest(antwort=antwort):
                aufrufe, fragen = self._direkt(vorhanden=True, ja_nein_abbrechen=antwort)
                f._starten()
                self.assertTrue(_ende(f))
                self.assertEqual(1, len(fragen), "nur die Dreifachfrage, keine zweite Bestaetigung")
                self.assertEqual([fortsetzen], [a["fortsetzen"] for a in aufrufe])

    def test_abbrechen_bei_der_dreifachfrage_sendet_nichts(self) -> None:
        f = self._konsole()
        aufrufe, fragen = self._direkt(vorhanden=True, ja_nein_abbrechen=None)
        f._starten()
        self.assertTrue(_ende(f))
        self.assertEqual([], aufrufe)
        self.assertEqual(STRINGS["ps5pkg.console_nothing"]["de"], f.auftrag_var.get())
        self.assertNotIn("Fehlgeschlagen", f.auftrag_var.get())
        self.assertEqual(0.0, float(f.balken_gesamt["value"]))

    def test_ohne_bestaetigung_wird_nichts_gesendet(self) -> None:
        f = self._konsole()
        aufrufe, _fragen = self._direkt(bestaetigt=False)
        f._starten()
        self.assertTrue(_ende(f))
        self.assertEqual([], aufrufe)
        self.assertEqual(STRINGS["ps5pkg.console_nothing"]["de"], f.auftrag_var.get())

    def test_ein_abbruch_nach_einer_datei_ist_kein_fehlschlag(self) -> None:
        f = self._konsole()
        stand = fz.ftp.Fortschritt(dateien=2, dateien_gesamt=9, bytes=1024, bytes_gesamt=9 * 1024, abgebrochen=True)
        self._direkt(ergebnis=stand)
        f._starten()
        self.assertTrue(_ende(f))
        self.assertIn("Abgebrochen nach 2 Dateien", f.auftrag_var.get())
        self.assertIn("/mnt/usb0/Alpha", f.auftrag_var.get())
        self.assertNotIn("Fehlgeschlagen", f.auftrag_var.get())

    def test_ein_fehler_beim_entpacken_auf_die_ps5_wird_gemeldet(self) -> None:
        f = self._konsole()
        self._direkt(fehler=fz.ftp.FtpFehler("10.0.0.5:2121 nicht erreichbar"))
        f._starten()
        self.assertTrue(_ende(f))
        self.assertIn("Fehlgeschlagen", f.auftrag_var.get())
        self.assertIn("[FEHLER] 10.0.0.5:2121 nicht erreichbar", f.protokoll.get("1.0", "end"))

    def test_der_fortschritt_zeigt_datei_und_menge(self) -> None:
        f = self._konsole()
        stand = fz.ftp.Fortschritt(dateien=1, dateien_gesamt=4, bytes=5 * 1024 ** 2, bytes_gesamt=20 * 1024 ** 2,
                                   aktuell="Media/big.dat")
        self._direkt(ergebnis=stand)
        f._starten()
        self.assertTrue(_ende(f))
        self.assertEqual(25.0, f._z["prozent"])
        for stueck in ("Media/big.dat", "2 von 4", "5.0 MB"):
            self.assertIn(stueck, f._z["schritt_text"])


class TexteTests(unittest.TestCase):

    def test_alle_schluessel_gibt_es_in_beiden_sprachen(self) -> None:
        quelle = (PROJEKT / "ps5_validator" / "ui" / "ps5_pkg_fenster.py").read_text(encoding="utf-8")
        # Vorsaetze mit Unterstrich am Ende (``ps5pkg.col_`` ...) werden unten mit ihren Endungen eingesetzt.
        schluessel = {s for s in re.findall(r'"(ps5pkg\.[a-z_0-9]+)"', quelle) if not s.endswith("_")}
        schluessel |= {"ps5pkg.col_" + s for s in ("titel", "title_id", "quelle", "groesse", "version")}
        schluessel |= {"ps5pkg.prop_" + s for s in ("title", "source", "size", "title_id", "content_id", "concept", "version",
                                                      "master", "firmware", "sdk", "category", "drm", "badge", "language")}
        schluessel |= {"ps5pkg.log_start_" + s for s in ("pruefen", "extrahieren", "umwandeln", "bauen", "konsole")}
        fehlend = sorted(s for s in schluessel if s not in STRINGS)
        self.assertEqual([], fehlend)
        gleich_erlaubt = {"ps5pkg.window_title", "ps5pkg.src_debug_short", "ps5pkg.lib_title",
                          "ps5pkg.card_cover", "ps5pkg.col_version", "ps5pkg.prop_title_id",
                          "ps5pkg.meta_method", "ps5pkg.btn_update"}
        for s in sorted(schluessel):
            with self.subTest(schluessel=s):
                self.assertTrue(STRINGS[s]["de"].strip() and STRINGS[s]["en"].strip())
                if s not in gleich_erlaubt:
                    self.assertNotEqual(STRINGS[s]["de"], STRINGS[s]["en"])

    def test_die_platzhalter_stimmen_in_beiden_sprachen(self) -> None:
        for s, werte in STRINGS.items():
            if not s.startswith("ps5pkg."):
                continue
            with self.subTest(schluessel=s):
                self.assertEqual(sorted(re.findall(r"\{(\w+)\}", werte["de"])), sorted(re.findall(r"\{(\w+)\}", werte["en"])))


if __name__ == "__main__":
    unittest.main()
