# -*- coding: utf-8 -*-
"""Behobene Befunde der Gesamtpruefung vom 28.12.2026 - Bibliothek.

* A1  Ein Paket, das einmal gesperrt war, bleibt nicht fuer immer "nicht lesbar"
* A2  "Aktualisieren" liest Firmware und SDK neu, auch bei unveraendertem Pfad
* A3  "Rueckgaengig" nimmt der laufenden Aufgabe die Quelle nicht weg
* A4  "Aktualisieren", waehrend die Firmware gelesen wird: Alle Karten bekommen sie trotzdem
* A5  Suche auf der PS5 abgebrochen: Die Verbindungszeile bleibt nicht auf "sucht" stehen
* A6  Nach dem Wechsel der Quelle stehen keine Spiele der anderen Quelle mehr da
* A7  "Spiel beenden" meldet nur dann "beendet", wenn die Konsole das sagt
* A8  Zwei Kopien desselben Titels: "laeuft" steht nur an der, die laeuft
* A9  "Verschieben" legt kein Spiel in den Ordner eines anderen Spiels
* D5  Womit die Seite "PKG / FPKG" arbeitet, laesst sich weder verschieben noch umbenennen

Alles laeuft gegen Attrappen: keine Konsole, kein Netz, keine Rueckfrage an den Anwender.
"""
from __future__ import annotations

import json
import os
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
pruefumgebung.umlenken("gp7_bibliothek")

import PS5ImageConverter_Pro_FINAL_revised as APP           # noqa: E402
from ps5_validator.ui import ps4_dump_image as ps4_seite     # noqa: E402
from ps5_validator.ui import ps5_pkg_fenster as fz           # noqa: E402
from ps5_validator.utils import bibliothek as bib            # noqa: E402
from ps5_validator.utils import bibliothek_verschieben as bv  # noqa: E402
from ps5_validator.utils import ps4_abbild as ab             # noqa: E402
from ps5_validator.utils import ps4pkg_bibliothek as pb      # noqa: E402
from ps5_validator.utils import ps5_pkg_werkzeug as wz       # noqa: E402
from test_ps4pkg_bibliothek import paket_bauen              # noqa: E402

try:
    import tkinter as tk
    _WURZEL = tk._default_root or tk.Tk()
    _WURZEL.withdraw()
    _TK_DA = True
except Exception:  # noqa: BLE001
    _WURZEL = None
    _TK_DA = False

GUI = APP.PS5ConverterGUI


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


class _MitOrdner(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory(prefix="gp7_bib_", ignore_cleanup_errors=True)
        self.addCleanup(tmp.cleanup)
        self.t = Path(tmp.name)


# ---------------------------------------------------------------------------
# A1: der Zwischenspeicher der PS4-Pakete
# ---------------------------------------------------------------------------
class PaketspeicherTests(_MitOrdner):

    def setUp(self) -> None:
        super().setUp()
        self.paket = paket_bauen(self.t / "pakete" / "spiel.pkg")
        self.speicher = str(self.t / "speicher.json")

    def _einlesen(self) -> "pb.PkgEintrag":
        """Ein Einlesen wie beim Oeffnen des Fensters: der Speicher kommt frisch von der Platte."""
        speicher = pb.Zwischenspeicher(self.speicher)
        eintraege = pb.einlesen([str(self.paket.parent)], zwischenspeicher=speicher)
        speicher.speichern()
        self.assertEqual(1, len(eintraege))
        return eintraege[0]

    def test_ein_gesperrtes_paket_ist_nach_dem_freigeben_wieder_lesbar(self) -> None:
        with mock.patch.object(pb, "open", side_effect=PermissionError(13, "von einem anderen Programm benutzt"), create=True):
            gesperrt = pb.lese_paket(str(self.paket))
        self.assertFalse(gesperrt.lesbar)
        with mock.patch.object(pb, "lese_paket", return_value=gesperrt):
            self.assertFalse(self._einlesen().lesbar)
        danach = self._einlesen()
        self.assertTrue(danach.lesbar, "Der Lesefehler wurde gemerkt: %s" % danach.fehler)
        self.assertEqual("Mini Spiel", danach.titel)

    def test_ein_frueher_gemerkter_lesefehler_gilt_nicht_mehr(self) -> None:
        """Wer den Fehler schon in seinem Speicher hat, soll nicht von Hand aufraeumen muessen."""
        self._einlesen()
        daten = json.loads(Path(self.speicher).read_text(encoding="utf-8"))
        daten["fassung"] = 1
        for gemerkt in daten["pakete"].values():
            gemerkt["eintrag"].update(lesbar=False, titel="", fehler="[Errno 13] Permission denied")
            gemerkt["eintrag"].pop("voruebergehend", None)       # das Feld gab es damals nicht
        Path(self.speicher).write_text(json.dumps(daten), encoding="utf-8")
        self.assertTrue(self._einlesen().lesbar, "Der alte Speicher verdeckt das lesbare Paket.")

    def test_eine_kaputte_datei_bleibt_gemerkt(self) -> None:
        """Gegenprobe: Der Speicher soll weiter sparen - was am Inhalt liegt, aendert sich ohne neue Datei nicht."""
        self.paket.write_bytes(b"kein Paket" * 200)
        self.assertFalse(self._einlesen().lesbar)
        with mock.patch.object(pb, "lese_paket", side_effect=AssertionError("noch einmal gelesen")) as gelesen:
            self.assertFalse(self._einlesen().lesbar)
        gelesen.assert_not_called()


# ---------------------------------------------------------------------------
# A3: Rueckgaengig waehrend einer Aufgabe
# ---------------------------------------------------------------------------
class RueckgaengigTests(_MitOrdner):

    def setUp(self) -> None:
        super().setUp()
        self.alt = self.t / "alt.ffpfsc"
        self.alt.write_bytes(b"x")
        plan = bib.umbenennen_planen([{"path": str(self.alt), "kind": "ffpfsc", "size": 1,
                                       "meta": {"title": "Elden Ring", "title_id": "PPSA04610"}}], "kennung")
        self.protokolle = str(self.t / "protokolle")
        self.assertEqual(1, len(bib.umbenennen_ausfuehren(plan, self.protokolle)["erledigt"]))
        self.neu = next(p for p in self.t.glob("*.ffpfsc"))
        self.assertNotEqual(self.alt, self.neu)
        self.gui = GUI.__new__(GUI)
        self.gui._t = lambda schluessel, **_w: schluessel
        self.gui.root = None
        self.gui.is_running = False
        self.gui._bibliothek_protokollordner = lambda: self.protokolle
        self.gui._bibliothek_bildspeicher = mock.Mock
        self.gui._bibliothek_umbenannt = mock.Mock()

    def _klick(self) -> dict:
        ergebnisse: list = []
        with mock.patch.object(APP.messagebox, "askyesno", return_value=True), \
                mock.patch.object(APP.messagebox, "showinfo", side_effect=AssertionError("nichts zum Zuruecknehmen")) as leer:
            self.gui._bibliothek_rueckgaengig(lambda ergebnis, _zurueck: ergebnisse.append(ergebnis))
        leer.assert_not_called()
        self.assertEqual(1, len(ergebnisse))
        return ergebnisse[0]

    def test_die_quelle_der_laufenden_aufgabe_bleibt_liegen(self) -> None:
        self.gui.is_running, self.gui._lauf_quelle = True, str(self.neu)
        # Oefter als es Versuche gibt: "in Gebrauch" ist kein Fehlversuch und darf das Protokoll nicht verbrauchen.
        for _ in range(6):
            ergebnis = self._klick()
            self.assertEqual([], ergebnis["erledigt"])
            self.assertTrue(self.neu.exists(), "Der laufenden Aufgabe wurde die Quelle weggenommen.")
            self.assertEqual([(str(self.neu), bib.IN_GEBRAUCH)], ergebnis["fehler"])
        self.gui.is_running = False
        self.assertEqual(1, len(self._klick()["erledigt"]), "Nach der Aufgabe geht es doch.")
        self.assertTrue(self.alt.exists())

    def test_ohne_laufende_aufgabe_geht_es_sofort(self) -> None:
        self.assertEqual(1, len(self._klick()["erledigt"]))
        self.assertTrue(self.alt.exists())


# ---------------------------------------------------------------------------
# A9: Verschieben in den Ordner eines anderen Spiels
# ---------------------------------------------------------------------------
class ZielPruefenTests(_MitOrdner):

    def _dump(self, *teile: str) -> str:
        ordner = self.t.joinpath(*teile)
        (ordner / "sce_sys").mkdir(parents=True)
        (ordner / "eboot.bin").write_bytes(b"\x7fELF")
        (ordner / "sce_sys" / "param.json").write_text("{}", encoding="utf-8")
        return str(ordner)

    def _grund(self, quelle: str, ziel: str) -> str:
        with self.assertRaises(bv.Fehler) as gefangen:
            bv.ziel_pruefen(quelle, ziel)
        return gefangen.exception.kennung

    def test_der_ordner_eines_spiels_ist_kein_ziel(self) -> None:
        a, b = self._dump("Sammlung", "Spiel A"), self._dump("Sammlung", "Spiel B")
        self.assertEqual("ziel_ist_spiel", self._grund(a, b))
        self.assertEqual("ziel_ist_spiel", self._grund(a, os.path.join(b, "sce_sys")), "auch nicht tiefer darin")
        self.assertTrue(os.path.isfile(os.path.join(a, "eboot.bin")))

    def test_ein_gewoehnlicher_ordner_bleibt_ein_ziel(self) -> None:
        a = self._dump("Sammlung", "Spiel A")
        self._dump("Archiv", "Spiel B")
        ziel = str(self.t / "Archiv")                          # darin liegt ein Spiel, er ist aber keines
        self.assertEqual(os.path.join(ziel, "Spiel A"), bv.ziel_pruefen(a, ziel))

    def test_der_grund_steht_in_allen_sprachen(self) -> None:
        from ps5_validator.utils.i18n import STRINGS
        schluessel = [s for s in STRINGS if s.endswith("ziel_ist_spiel")]
        self.assertTrue(schluessel, "Fuer den Grund gibt es keinen Text.")
        for sprache in ("de", "en", "es", "it", "fr"):
            for s in schluessel:
                self.assertIn("{pfad}", STRINGS[s][sprache], (s, sprache))


# ---------------------------------------------------------------------------
# Die Seite "Bibliothek"
# ---------------------------------------------------------------------------
@unittest.skipUnless(_TK_DA, "ohne Anzeige kein Fenster")
class _MitSeite(_MitOrdner):

    @classmethod
    def setUpClass(cls) -> None:
        cls.app = APP.PS5ConverterGUI(_WURZEL)
        cls.app._current_language = "de"
        cls.einstellungen: dict = {"library_scan_folders": [], "library_quelle": "pc", "library_ansicht": "kacheln"}
        cls._flicken = [
            mock.patch.object(cls.app, "_load_setting",
                              side_effect=lambda k, v=None, _alt=cls.app._load_setting: cls.einstellungen.get(k, _alt(k, v))),
            mock.patch.object(cls.app, "_save_setting", lambda k, v: cls.einstellungen.__setitem__(k, v)),
            mock.patch.object(cls.app, "_metadaten_online_erlaubt", return_value=False),
            mock.patch.object(cls.app, "_bibliothek_ps5_adresse", return_value="127.0.0.1"),
            mock.patch.object(cls.app, "_ampr_ftp_connect", side_effect=OSError("in diesem Test gibt es keine Konsole")),
            mock.patch.object(APP.cooling_center, "stand",
                              side_effect=APP.cooling_center.Fehler("nicht_erreichbar", grund="Test"))]
        for flicken in cls._flicken:
            flicken.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls.app._konsole_seite_setzen("uebersicht")
        cls.app._ansicht_setzen("umwandeln")
        _WURZEL.update()
        for flicken in reversed(cls._flicken):
            flicken.stop()

    def setUp(self) -> None:
        super().setUp()
        self.sammlung = self.t / "sammlung"
        self.sammlung.mkdir()
        self.app._ansicht_setzen("konsole")
        self.app._konsole_seite_setzen("bibliothek")
        _WURZEL.update()
        self.seite = self.app._bibliothek
        self.ansicht = self.seite["ansicht"]
        self._ordner_setzen(str(self.sammlung))
        self.addCleanup(self._leeren)

    def _ordner_setzen(self, *ordner: str) -> None:
        self.einstellungen["library_scan_folders"] = list(ordner)
        liste = self.seite["ordnerliste"]
        liste.delete(0, "end")
        for pfad in ordner:
            liste.insert("end", pfad)

    def _leeren(self) -> None:
        """Faeden auslaufen lassen und die Seite fuer den naechsten Test leeren."""
        self.ansicht["suchlauf"] += 1
        self._ruhe()
        self._ordner_setzen()
        self.seite["suche"].set("")
        self.seite["quelle"].set("pc")
        self.seite["eintraege"].clear()
        self.ansicht["app"] = {"zustand": "unbekannt", "spiele": [], "laeuft": "", "fw": ""}
        self.seite["filtern"]()
        self._ruhe()

    def _ruhe(self) -> None:
        self.assertTrue(_schleife_bis(lambda: not any(f.name.startswith("bibliothek") for f in threading.enumerate())),
                        "Ein Faden der Bibliothek wurde nicht fertig.")
        _schleife_bis(lambda: False, 0.05)                      # die letzten Rueckrufe

    def _abbild(self, name: str, inhalt: bytes = b"x") -> str:
        pfad = self.sammlung / name
        pfad.write_bytes(inhalt)
        return str(pfad)

    def _karte(self, pfad: str) -> dict:
        for karte in self.seite["raster"].karten:
            if os.path.normcase(karte.eintrag["path"]) == os.path.normcase(pfad):
                return karte.inhalt
        self.fail("Keine Karte zu %s" % pfad)

    def _chips(self, pfad: str) -> list:
        return [text for text, _art in self._karte(pfad)["chips"]]

    def _firmware_steht(self, pfad: str, firmware: str) -> bool:
        """Zeigt die Karte zu ``pfad`` diese Firmware schon? Ohne Karte (sie wird gerade neu gebaut): nein."""
        for karte in self.seite["raster"].karten:
            if os.path.normcase(karte.eintrag["path"]) == os.path.normcase(pfad):
                return any(firmware in text for text, _art in karte.inhalt["chips"])
        return False

    def _status(self) -> str:
        schluessel, werte = self.ansicht["status"]
        return self.app._t(schluessel, **werte) if schluessel else str(werte.get("text", ""))


class FirmwareTests(_MitSeite):
    """A2 und A4: die verlangte Firmware auf den Karten."""

    def test_aktualisieren_liest_ein_ersetztes_abbild_neu(self) -> None:
        pfad = self._abbild("Spiel - PPSA01234.ffpfsc", b"ALT" * 100)

        def _lesen(datei: str) -> dict:
            neu = Path(datei).read_bytes().startswith(b"NEU")
            return {"required_firmware": "04.00.00.00" if neu else "13.60.00.00", "content_id": "EP0001-PPSA01234_00-A"}

        with mock.patch.object(self.app, "_bibliothek_erweiterte_angaben", side_effect=_lesen):
            self.seite["neu_suchen"]()
            self.assertTrue(_schleife_bis(lambda: pfad in self.ansicht["erweitert"]))
            self._ruhe()
            self.assertTrue(any("13.60" in chip for chip in self._chips(pfad)), self._chips(pfad))
            # Das ist ein BACKPORT im selben Pfad: neuer Inhalt, neuer Stand der Datei.
            Path(pfad).write_bytes(b"NEU" * 200)
            self.seite["neu_suchen"]()
            # Auf das Ergebnis warten, nicht nur auf Ruhe: Zwischen dem Ende des Suchfadens und dem Start des Lesefadens laeuft kurz kein
            # Faden der Bibliothek - ``_ruhe`` allein sah dann die Karte noch ohne Firmware (breiter Lauf 28.12.2026 unter Last: nur
            # ['ffpfsc']). Bleibt die alte Firmware wirklich stehen, laeuft die Grenze ab, und die Pruefung darunter schlaegt weiter an.
            _schleife_bis(lambda: self._firmware_steht(pfad, "4.00"))
            self._ruhe()
        chips = self._chips(pfad)
        self.assertTrue(any("4.00" in chip for chip in chips), "Aktualisieren zeigt weiter die alte Firmware: %s" % chips)
        self.assertFalse(any("13.60" in chip for chip in chips), chips)

    def test_was_vor_dem_aktualisieren_gelesen_wurde_gilt_nicht_mehr(self) -> None:
        """Der Faden liest noch die alte Datei, waehrend "Aktualisieren" schon laeuft - sein Ergebnis kommt zu spaet."""
        pfad = self._abbild("Spiel - PPSA01234.ffpfsc")
        drin, weiter, stand = threading.Event(), threading.Event(), {"fw": "13.60.00.00"}

        def _lesen(_datei: str) -> dict:
            fw = stand["fw"]
            drin.set()
            weiter.wait(10)
            return {"required_firmware": fw, "content_id": "EP0001-PPSA01234_00-A"}

        with mock.patch.object(self.app, "_bibliothek_erweiterte_angaben", side_effect=_lesen):
            self.seite["neu_suchen"]()
            self.assertTrue(_schleife_bis(drin.is_set))
            stand["fw"] = "04.00.00.00"
            self.seite["neu_suchen"]()
            _schleife_bis(lambda: False, 0.2)
            weiter.set()
            self._ruhe()
        self.assertTrue(any("4.00" in chip for chip in self._chips(pfad)), self._chips(pfad))

    def test_aktualisieren_waehrend_des_lesens_laesst_keine_karte_ohne_firmware(self) -> None:
        pfade = [self._abbild("Spiel %d - PPSA0200%d.ffpfsc" % (n, n), b"x" * (n + 1)) for n in range(4)]
        drin, weiter = threading.Event(), threading.Event()

        def _lesen(_datei: str) -> dict:
            drin.set()
            weiter.wait(10)
            return {"required_firmware": "09.00.00.00"}

        with mock.patch.object(self.app, "_bibliothek_erweiterte_angaben", side_effect=_lesen):
            self.seite["neu_suchen"]()
            self.assertTrue(_schleife_bis(drin.is_set))
            self.seite["neu_suchen"]()                          # der erste Faden steckt noch im ersten Abbild
            _schleife_bis(lambda: False, 0.3)
            weiter.set()
            _schleife_bis(lambda: len(self.ansicht["erweitert"]) >= len(pfade), 4.0)
            self._ruhe()
        ohne = [os.path.basename(p) for p in pfade if not any("9.00" in chip for chip in self._chips(p))]
        self.assertEqual([], ohne, "Diese Karten blieben ohne Firmware.")
        self.assertFalse(self.ansicht["fw_laeuft"])


class QuelleWechselnTests(_MitSeite):
    """A5 und A6: von "Am PC" auf "PS5" und dann abbrechen."""

    def setUp(self) -> None:
        super().setUp()
        self.pfad = self._abbild("Spiel - PPSA01234.ffpfsc")
        with mock.patch.object(self.app, "_bibliothek_erweiterte_angaben", return_value={"required_firmware": "09.00.00.00"}):
            self.seite["neu_suchen"]()
            self.assertTrue(_schleife_bis(lambda: len(self.seite["eintraege"]) == 1))
            self._ruhe()
        self.halt = threading.Event()
        self.addCleanup(self.halt.set)
        self.an_die_ps5: list = []
        echt = self.app._bibliothek_ps5_bilder_nachladen

        def _scannen(**_kw):
            self.halt.wait(10)
            return [], ""

        def _nachladen(seite, eintraege, **kw):
            self.an_die_ps5.extend(e["path"] for e in eintraege)
            return echt(seite, eintraege, **kw)

        for name, ersatz in (("_bibliothek_ps5_scannen", _scannen), ("_bibliothek_ps5_bilder_nachladen", _nachladen)):
            flicken = mock.patch.object(self.app, name, side_effect=ersatz)
            flicken.start()
            self.addCleanup(flicken.stop)

    def _verbindung(self) -> str:
        return str(self.seite["adresse"]["stand"].cget("text"))

    def _auf_ps5_und_abbrechen(self) -> str:
        """Wechselt die Quelle, bricht die Suche ab und liefert, was waehrend der Suche in der Verbindungszeile stand."""
        self.seite["quelle"].set("ps5")
        self.seite["quelle_gewechselt"]()
        _schleife_bis(lambda: False, 0.1)
        waehrend = self._verbindung()
        self.ansicht["fortschritt"]._abbrechen()
        _WURZEL.update()
        return waehrend

    def test_nach_dem_abbrechen_steht_nicht_mehr_sucht_da(self) -> None:
        waehrend = self._auf_ps5_und_abbrechen()
        self.assertTrue(waehrend, "Vorbedingung: Waehrend der Suche steht ein Zustand da.")
        self.assertEqual(self.app._t("library.scan_abgebrochen"), self._status())
        self.assertNotEqual(waehrend, self._verbindung(), "Die Zeile sagt weiter, dass gesucht wird.")
        self.halt.set()
        self._ruhe()
        self.assertNotEqual(waehrend, self._verbindung())

    def test_die_spiele_des_rechners_stehen_nicht_unter_ps5(self) -> None:
        self.assertEqual([self.pfad], [k.eintrag["path"] for k in self.seite["raster"].karten])
        self._auf_ps5_und_abbrechen()
        self.assertEqual([], [k.eintrag["path"] for k in self.seite["raster"].karten],
                         "Unter \"PS5\" stehen Karten vom Rechner.")
        self.seite["suche"].set("Spiel")
        _schleife_bis(lambda: False, 0.5)
        self.assertEqual([], [k.eintrag["path"] for k in self.seite["raster"].karten])
        self.assertEqual([], self.an_die_ps5, "Pfade des Rechners wurden auf der Konsole gesucht.")


class KonvertierenTests(_MitSeite):
    """Nachtrag: "Konvertieren" traegt die Quelle ein und zeigt sie auch - egal, was vorher zu sehen war."""

    def setUp(self) -> None:
        super().setUp()
        self.app._ansicht_setzen("umwandeln")
        self.addCleanup(self.app._ansicht_setzen, "umwandeln")
        self.addCleanup(self.app._set_mode_from_sidebar, "pack_folder")
        self.addCleanup(self.app.source_path.set, "")
        self.bild = self._abbild("Spiel - PPSA01234.ffpfsc")
        self.spiel = str(self.t / "PPSA01235")
        os.makedirs(self.spiel)

    def _konvertieren(self, pfad: str) -> list:
        self.app._ansicht_setzen("konsole")
        self.app._konsole_seite_setzen("bibliothek")
        eintrag = {"path": pfad, "name": "Spiel", "meta": {"title": "Spiel"}, "size": 1,
                   "kind": "folder" if os.path.isdir(pfad) else "ffpfsc"}
        self.seite["eintraege"][:] = [eintrag]
        with mock.patch.object(self.app, "_bibliothek_erweiterte_angaben", return_value={}):
            self.seite["filtern"]()
            self._ruhe()
        hinweise: list = []
        with mock.patch.object(APP.messagebox, "showwarning", side_effect=lambda _t, text="", **_k: hinweise.append(text)):
            self.seite["aktion"]("konvertieren", eintrag)
        _WURZEL.update()
        self.assertEqual("umwandeln", self.app._ansicht)
        self.assertEqual(pfad, self.app.source_path.get(), "Die gewaehlte Quelle ist weg.")
        self.assertTrue(self.app.content_scroll.winfo_manager())
        self.assertFalse(getattr(self.app, "_pkg_fpkg_seite_sichtbar", False), "Die Quelle ist nirgends zu sehen.")
        return hinweise

    def test_nach_einem_blick_auf_den_ampr_manager(self) -> None:
        for vorher_manager in (False, True):
            with self.subTest(vorher_manager=vorher_manager):
                self.app._set_mode_from_sidebar("pack_folder")
                if vorher_manager:
                    self.app._ansicht_setzen("konsole")
                    self.app._konsole_amprmgr_zeigen()
                self.assertEqual(1, len(self._konvertieren(self.bild)), "Aufgabe 1 nimmt kein Abbild - das muss dastehen.")
                self.assertEqual("pack_folder", self.app.current_mode.get())

    def test_aus_aufgabe_7(self) -> None:
        for pfad, aufgabe in ((self.bild, "universal_convert"), (self.spiel, "pack_folder")):
            with self.subTest(aufgabe=aufgabe):
                self.app._show_pkg_fpkg_seite()
                self._konvertieren(pfad)
                self.assertEqual(aufgabe, self.app.current_mode.get())

    def test_ein_archiv_bleibt_in_aufgabe_1_stehen(self) -> None:
        """Waehrend es entpackt wird: Sprachwechsel und Rueckkehr vom AMPR EMU Manager stellen dieselbe Aufgabe noch einmal ein."""
        archiv = str(self.t / "Spiel.zip")
        Path(archiv).write_bytes(b"PK")
        self.app._set_mode_from_sidebar("pack_folder")
        self.app.source_path.set(archiv)
        with mock.patch.object(self.app, "_archiv_laeuft", True, create=True):
            self.app._set_mode_from_sidebar("pack_folder")
        self.assertEqual(archiv, self.app.source_path.get())

    def test_ein_archiv_aus_aufgabe_5_geht_nicht_mit_nach_aufgabe_1(self) -> None:
        """STARTEN wiese es dort ab: Aufgabe 1 braucht einen Ordner, ein Archiv kommt ueber "Archiv ..."."""
        archiv = str(self.t / "Spiel.zip")
        Path(archiv).write_bytes(b"PK")
        self.app._set_mode_from_sidebar("batch_convert")
        self.app.source_path.set(archiv)
        self.app._set_mode_from_sidebar("pack_folder")
        self.assertEqual("", self.app.source_path.get())


class SpielDerKonsoleTests(_MitSeite):
    """A7 und A8: was das Cooling Center ueber laufende Spiele sagt."""

    @staticmethod
    def _kopie(pfad: str) -> dict:
        return {"path": pfad, "kind": "folder", "meta": {"title": "Testspiel", "title_id": "PPSA01234"}, "ps5": True,
                "title_id": "PPSA01234", "size": None}

    def _app_setzen(self, *spiele: dict, laeuft: str = "") -> None:
        self.ansicht["app"] = {"zustand": "da", "spiele": list(spiele), "laeuft": laeuft, "fw": ""}

    def _beenden(self, zustand: str) -> str:
        """Druckt "Spiel beenden"; die Konsole meldet bei jeder Nachfrage ``zustand``. Liefert die Statuszeile danach."""
        eintrag = self._kopie("/mnt/usb0/homebrew/PPSA01234")
        self.seite["quelle"].set("ps5")
        waehrend = self.app._t("library.app_beenden_laeuft", name="Testspiel")
        with mock.patch.object(APP.messagebox, "askyesno", return_value=True), \
                mock.patch.object(APP.cooling_center, "beenden", return_value={"ok": True}), \
                mock.patch.object(APP.cooling_center, "beenden_stand", return_value={"state": zustand}), \
                mock.patch.object(APP.time, "sleep", lambda _s: None):
            self.seite["aktion"]("beenden", eintrag)
            self.assertEqual(waehrend, self._status())
            self.assertTrue(_schleife_bis(lambda: self._status() != waehrend), "Es kam keine Antwort an.")
            self._ruhe()
        return self._status()

    def test_ein_spiel_das_noch_schliesst_gilt_nicht_als_beendet(self) -> None:
        self._app_setzen(laeuft="PPSA01234")
        self.assertNotEqual(self.app._t("library.app_beenden_fertig", name="Testspiel"), self._beenden("closing"))
        self.assertEqual("PPSA01234", self.ansicht["app"]["laeuft"], "Die Karte zeigt das Spiel schon als beendet.")

    def test_ein_beendetes_spiel_wird_weiter_so_gemeldet(self) -> None:
        for zustand in ("done", "idle"):
            with self.subTest(zustand=zustand):
                self._app_setzen(laeuft="PPSA01234")
                self.assertEqual(self.app._t("library.app_beenden_fertig", name="Testspiel"), self._beenden(zustand))
                self.assertEqual("", self.ansicht["app"]["laeuft"])

    def _laeuft_je_karte(self, *eintraege: dict) -> list:
        self.seite["eintraege"][:] = eintraege
        return [bool(self.seite["inhalt"](e)["laeuft"]) for e in eintraege]

    def test_nur_die_laufende_kopie_traegt_die_marke_und_den_knopf(self) -> None:
        usb, platte = self._kopie("/mnt/usb0/homebrew/PPSA01234"), self._kopie("/data/homebrew/PPSA01234")
        self._app_setzen({"title_id": "PPSA01234", "format": "folder", "path": usb["path"], "disc": "in"}, laeuft="PPSA01234")
        self.assertEqual([True, False], self._laeuft_je_karte(usb, platte))
        self.assertEqual([True, False], ["beenden" in [k.name for k in self.seite["inhalt"](e)["knoepfe"]]
                                         for e in (usb, platte)])

    def test_kennt_die_app_den_ort_nicht_bleibt_es_bei_der_title_id(self) -> None:
        """Gegenprobe: Lieber beide Kopien als "laufend" zeigen als gar keine - sonst fehlte "Spiel beenden"."""
        usb, platte = self._kopie("/mnt/usb0/homebrew/PPSA01234"), self._kopie("/data/homebrew/PPSA01234")
        self._app_setzen(laeuft="PPSA01234")
        self.assertEqual([True, True], self._laeuft_je_karte(usb, platte))


# ---------------------------------------------------------------------------
# D5: die Seite "PKG / FPKG" und die Bibliothek
# ---------------------------------------------------------------------------
@unittest.skipUnless(_TK_DA, "ohne Anzeige kein Fenster")
class PkgSeiteTests(_MitOrdner):

    @classmethod
    def setUpClass(cls) -> None:
        cls.app = APP.PS5ConverterGUI(_WURZEL)
        cls.app._current_language = "de"
        cls._netz = mock.patch.object(cls.app, "_metadaten_online_erlaubt", return_value=False)
        cls._netz.start()

    @classmethod
    def tearDownClass(cls) -> None:
        cls._netz.stop()

    def setUp(self) -> None:
        super().setUp()
        self.halt = threading.Event()
        self.addCleanup(self.halt.set)
        self.spiel = self.t / "Sammlung" / "PPSA00001"
        self.spiel.mkdir(parents=True)
        self.anderes = self.t / "Sammlung" / "PPSA00002"
        self.anderes.mkdir()
        self.ziel = self.t / "Ziel"
        self.ziel.mkdir()

    def _im_gebrauch(self, pfad) -> bool:
        return self.app._bibliothek_pfad_in_gebrauch(str(pfad))

    def _alles_pruefen(self, quelle, ergebnis) -> None:
        self.assertTrue(self._im_gebrauch(quelle), "Die Quelle des laufenden Auftrags liesse sich verschieben.")
        self.assertTrue(self._im_gebrauch(Path(quelle).parent), "ebenso der Ordner, in dem sie liegt")
        self.assertTrue(self._im_gebrauch(ergebnis), "Das halbe Ergebnis liesse sich verschieben.")
        self.assertFalse(self._im_gebrauch(self.anderes / "daneben"), "Ein anderes Spiel bleibt frei.")

    def test_ein_auftrag_der_ps5_seite_haelt_quelle_und_ziel(self) -> None:
        seite = fz.oeffnen(self.app, APP.UI_SCHRIFT, APP.MONO_SCHRIFT, APP.pt)
        self.addCleanup(lambda: seite.win.winfo_exists() and seite.win.destroy())
        drin = threading.Event()

        def _lauf(*_a) -> None:
            drin.set()
            self.halt.wait(15)
            with seite._sperre:
                seite._z["fertig"] = {"ok": True, "abgebrochen": True, "text": ""}

        info = wz.PaketInfo(pfad=str(self.spiel), groesse=10, typ="Ordner", content_id="", title_id="PPSA00001", titel="Alpha",
                            param={})
        ergebnis = self.ziel / "Alpha"
        self.assertFalse(self._im_gebrauch(self.spiel))
        seite._job_starten("extrahieren", _lauf, info, str(ergebnis))
        self.assertTrue(drin.wait(10))
        self._alles_pruefen(self.spiel, ergebnis)
        with self.assertRaises(bv.Fehler) as gefangen:
            bv.ziel_pruefen(str(self.spiel), str(self.ziel),
                            in_gebrauch=lambda p: self.app._bibliothek_pfad_in_gebrauch(p, verschieben=False))
        self.assertEqual("in_gebrauch", gefangen.exception.kennung)
        self.halt.set()
        self.assertTrue(_schleife_bis(lambda: not seite.beschaeftigt()))
        self.assertFalse(self._im_gebrauch(self.spiel), "Nach dem Auftrag ist das Spiel wieder frei.")

    def _ps4_seite(self) -> "ps4_seite.Ps4DumpImageFenster":
        seite = ps4_seite.oeffnen(self.app, APP.UI_SCHRIFT, APP.MONO_SCHRIFT, APP.pt)
        self.addCleanup(lambda: seite.win.winfo_exists() and seite.win.destroy())
        _WURZEL.update()
        return seite

    def test_eine_aufgabe_der_ps4_seite_haelt_quelle_und_ziel(self) -> None:
        seite = self._ps4_seite()
        drin = threading.Event()
        paket = paket_bauen(self.spiel / "spiel.pkg", title_id="CUSA00001")
        s = ab.Spiel(title_id="CUSA00001", titel="Mini Spiel", basis=pb.lese_paket(str(paket)))

        def _arbeit(*_a, **_kw):
            drin.set()
            self.halt.wait(15)
            return ""

        seite.ziel_var.set(str(self.ziel))
        seite.format_var.set(seite._formate[ab.FORMAT_DUMP])
        with mock.patch.object(seite, "_gewaehlt", return_value=[s]), mock.patch.object(seite, "_basen_klaeren", return_value=True), \
                mock.patch.object(seite, "_pruefe_spiel", return_value=""), \
                mock.patch.object(ps4_seite.messagebox, "showwarning", side_effect=AssertionError("Warnung statt Start")) as warnung, \
                mock.patch.object(ps4_seite.messagebox, "askyesno", return_value=True), \
                mock.patch.object(ps4_seite.ab, "arbeit_dump", side_effect=_arbeit):
            seite._starten()
            self.assertTrue(drin.wait(10), "Die Aufgabe hat nicht begonnen.")
            self._alles_pruefen(paket, self.ziel / "CUSA00001")
            self.halt.set()
            self.assertTrue(_schleife_bis(lambda: not seite.beschaeftigt()))
        warnung.assert_not_called()
        self.assertFalse(self._im_gebrauch(paket))

    def test_die_ps4_seite_liest_weiter_ein(self) -> None:
        """Beim Einbau von D5 ueberdeckte ein Merker ``_quellen`` die gleichnamige Methode - Einlesen warf TypeError."""
        seite = self._ps4_seite()
        paket_bauen(self.spiel / "spiel.pkg", title_id="CUSA00001")
        seite.art_var.set(ps4_seite.QUELLE_ORDNER)
        seite.quelle_var.set(str(self.spiel))
        seite._einlesen()
        self.assertTrue(_schleife_bis(lambda: bool(seite.spiele)), "Der Ordner wurde nicht eingelesen.")


if __name__ == "__main__":
    unittest.main()
