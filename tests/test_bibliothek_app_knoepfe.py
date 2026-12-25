# -*- coding: utf-8 -*-
"""Die Knoepfe der Bibliothek je Quelle, die PS5-Adresse von Hand und das Verschieben am Rechner.

Seit dem 25.12.2026 traegt eine Karte nur noch, was die Bibliothek selbst tut: am Rechner Kopieren, Verschieben,
Konvertieren und Pfad oeffnen, auf der Konsole "Am PC herunterladen" und beim laufenden Spiel "Spiel beenden". Starten,
Loeschen, Ein- und Aushaengen macht man im "PS5 Cooling & System Center" (Port 8086); von ihm kommen Marken und die
Angabe, welches Spiel laeuft.

* ``KartenKnoepfeTests`` - was greift, was gesperrt ist, was ein Druck ausloest, und wie der Zustand der App geholt wird.
* ``AdresszeileTests`` - eine PS5 von Hand waehlen ("Verbinden") oder suchen lassen ("PS5 suchen").
* ``VerschiebenTests`` - "Verschieben" am Rechner mit echten Dateien (das Modul selbst: ``test_bibliothek_verschieben.py``).

Keine Konsole, kein Netz: Die Antworten der App sind nachgestellt (``cooling_center`` ist an seinen Funktionen ersetzt;
die Leitung selbst prueft ``test_cooling_center.py`` gegen einen kleinen HTTP-Dienst).
"""
from __future__ import annotations

import inspect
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
if str(PROJEKT) not in sys.path:
    sys.path.insert(0, str(PROJEKT))

import PS5ImageConverter_Pro_FINAL_revised as APP           # noqa: E402
from ps5_validator.utils import bibliothek_verschieben      # noqa: E402
from ps5_validator.utils import cooling_center as cc        # noqa: E402

try:
    import tkinter as tk
    _WURZEL = tk._default_root or tk.Tk()
    _WURZEL.withdraw()
    _TK_DA = True
except Exception:  # noqa: BLE001
    _WURZEL = None
    _TK_DA = False

HOST = "10.0.0.5"
KENNUNG = "PPSA01234"
PFAD = "/mnt/usb0/homebrew/PPSA01234"
#: Ein Spiel, wie es die Spieleliste der App nennt.
SPIEL = {"title_id": KENNUNG, "format": "folder", "path": PFAD, "smp": True, "mounted": True, "can_launch": True,
         "can_copy": True, "can_move": True, "can_convert": True, "can_unpack": False, "can_remount": True}
RECHNER = ["info", "kopieren", "verschieben", "konvertieren", "pfad"]
KONSOLE = ["info", "holen"]


def _ps5(pfad: str = PFAD, kennung: str = KENNUNG, art: str = "folder", **meta) -> dict:
    angaben = {"title": "Testspiel", "title_id": kennung}
    angaben.update(meta)
    return {"path": pfad, "kind": art, "meta": angaben, "size": None, "ps5": True, "ablage": "/mnt/usb0/homebrew",
            "title_id": kennung}


def _pc(pfad: str, art: str = "ffpfsc", kennung: str = KENNUNG) -> dict:
    return {"path": pfad, "kind": art, "meta": {"title": "Testspiel", "title_id": kennung}, "size": None}


class _Rueckrufe:
    """Sammelt, was Faeden ins Fenster zurueckgeben - der Test fuehrt es im Hauptfaden aus (wie die Hauptschleife)."""

    #: Rueckrufe der Bild- und Einbautenlader der Seite. Sie gehoeren zu einer Karte, die ein frueherer Test gewaehlt hat,
    #: und melden sich, wann ihr Faden fertig ist - fuer diese Tests ohne Belang, in der Warteschlange nur Stoerung.
    LADER = ("_cover_setzen", "_einbauten_da", "_erweitert_da", "_fw_ende")

    def __init__(self) -> None:
        self.liste: list = []

    def einplanen(self, _fenster, rueckruf, *argumente) -> bool:
        if getattr(rueckruf, "__name__", "") not in self.LADER:
            self.liste.append((rueckruf, argumente))
        return True

    def abarbeiten(self, mindestens: int = 1, grenze: float = 8.0) -> list:
        """Wartet auf den ersten Rueckruf und fuehrt aus, was da ist - gibt die Namen der Rueckrufe zurueck."""
        ende = time.monotonic() + grenze
        while len(self.liste) < mindestens and time.monotonic() < ende:
            time.sleep(0.01)
        namen = []
        while self.liste:
            rueckruf, argumente = self.liste.pop(0)
            rueckruf(*argumente)
            namen.append(getattr(rueckruf, "__name__", repr(rueckruf)))
        return namen


class _MitSeite(unittest.TestCase):
    """Ein Programm mit gebauter Bibliotheksseite; Einstellungen und Adresse der Konsole sind nachgestellt."""

    @classmethod
    def setUpClass(cls) -> None:
        if not _TK_DA:
            raise unittest.SkipTest("kein Tk")
        cls.app = APP.PS5ConverterGUI(_WURZEL)
        cls.app._current_language = "de"
        cls._einstellungen: dict = {"library_scan_folders": [], "library_quelle": "pc", "library_ansicht": "kacheln"}
        cls._flicken = [
            mock.patch.object(cls.app, "_load_setting",
                              side_effect=lambda k, v=None, _alt=cls.app._load_setting:
                              cls._einstellungen.get(k, _alt(k, v))),
            mock.patch.object(cls.app, "_save_setting", lambda k, v: cls._einstellungen.__setitem__(k, v)),
            mock.patch.object(cls.app, "_metadaten_online_erlaubt", return_value=False),
            mock.patch.object(cls.app, "_bibliothek_ps5_adresse", return_value=HOST),
        ]
        for flicken in cls._flicken:
            flicken.start()
        cls.app._ansicht_setzen("konsole")
        cls.app._konsole_seite_setzen("bibliothek")
        _WURZEL.update()
        cls.zustand = cls.app._bibliothek

    @classmethod
    def tearDownClass(cls) -> None:
        cls.app._konsole_seite_setzen("uebersicht")
        cls.app._ansicht_setzen("umwandeln")
        _WURZEL.update()
        for flicken in reversed(cls._flicken):
            flicken.stop()

    def setUp(self) -> None:
        self.rueckrufe = _Rueckrufe()
        flicken = mock.patch.object(self.app, "_spaeter_im_fenster", self.rueckrufe.einplanen)
        flicken.start()
        self.addCleanup(flicken.stop)
        self._app_setzen("unbekannt")
        self.addCleanup(self._app_setzen, "unbekannt")

    def _abwarten(self, bedingung, grenze: float = 20.0) -> bool:
        """Laesst Tk und die eingeplanten Rueckrufe laufen, bis ``bedingung`` gilt."""
        ende = time.monotonic() + grenze
        while time.monotonic() < ende:
            _WURZEL.update()
            self.rueckrufe.abarbeiten(mindestens=0)
            if bedingung():
                return True
            time.sleep(0.01)
        return False

    def _app_setzen(self, zustand: str, spiele=(), laeuft: str = "", fw: str = "") -> None:
        ansicht = self.zustand["ansicht"]
        ansicht["app_lauf"] += 1                    # eine Antwort, die noch unterwegs ist, gilt nicht mehr
        ansicht["app"] = {"zustand": zustand, "spiele": list(spiele), "laeuft": laeuft, "fw": fw}

    def _rechner(self, pfad: str, art: str = "ffpfsc") -> dict:
        """Ein Eintrag des Rechners, dessen Einbauten schon als gelesen gelten.

        Sonst liest sie ein Faden nach, sobald die Karte gewaehlt wird, und meldet sich irgendwann - auch mitten in einem
        anderen Test, der gerade auf seinen eigenen Rueckruf wartet.
        """
        bekannt = self.zustand["ansicht"]["einbauten"]
        bekannt[pfad] = {"zustand": "unbekannt", "grund": "unlesbar"}
        self.addCleanup(bekannt.pop, pfad, None)
        return _pc(pfad, art)

    def _status(self) -> str:
        """Der Satz der Statuszeile - als Schluessel gemerkt oder als fertiger Text."""
        schluessel, werte = self.zustand["ansicht"]["status"]
        return self.app._t(schluessel, **werte) if schluessel else str(werte.get("text", ""))

    def _knoepfe(self, eintrag: dict) -> dict:
        return {spec.name: spec.aktiv for spec in self.zustand["inhalt"](eintrag)["knoepfe"]}


class KartenKnoepfeTests(_MitSeite):
    # --- was greift, was nicht --------------------------------------------------------------------------
    def test_jede_quelle_hat_ihre_knoepfe(self) -> None:
        for eintrag, namen in ((_ps5(), KONSOLE), (self._rechner("C:\\Spiele\\Testspiel.ffpfsc"), RECHNER)):
            with self.subTest(ps5=bool(eintrag.get("ps5"))):
                inhalt = self.zustand["inhalt"](eintrag)
                self.assertEqual(namen, [s.name for s in inhalt["knoepfe"]])
                self.assertTrue(all(s.aktiv for s in inhalt["knoepfe"]))
                self.assertFalse(inhalt["laeuft"])
                # Jeder Knopf hat seinen Platz auf der Karte - und keine Zeile bleibt leer.
                self.assertEqual(namen[1:], [n for zeile in inhalt["knopfzeilen"] for n in zeile])

    def test_die_knoepfe_heissen_wie_abgesprochen(self) -> None:
        texte = lambda e: [s.text for s in self.zustand["inhalt"](e)["knoepfe"]]        # noqa: E731
        self.assertEqual(["Infos & Metadaten", "Am PC herunterladen"], texte(_ps5()))
        self.assertEqual(["Infos & Metadaten", "Kopieren", "Verschieben", "Konvertieren", "Pfad öffnen"],
                         texte(self._rechner("C:\\Spiele\\Testspiel.ffpfsc")))

    def test_die_knoepfe_der_konsole_brauchen_die_app_nicht(self) -> None:
        for zustand, spiele in (("fehlt", ()), ("unbekannt", ()), ("laedt", ()), ("da", ()), ("da", [SPIEL])):
            with self.subTest(zustand=zustand, spiele=len(spiele)):
                self._app_setzen(zustand, spiele)
                self.assertEqual({"info": True, "holen": True}, self._knoepfe(_ps5()))

    def test_ein_installiertes_spiel_laesst_sich_nicht_herunterladen(self) -> None:
        eintrag = dict(_ps5("/user/appmeta/CUSA00001", "CUSA00001", "installiert"), installiert=True)
        self.assertEqual({"info": True, "holen": False}, self._knoepfe(eintrag))
        self.zustand["gesperrt"]("holen", eintrag)
        self.assertEqual(self.app._t("library.gesperrt_holen_installiert"), self._status())

    def test_nur_das_laufende_spiel_traegt_spiel_beenden(self) -> None:
        anderes = _ps5("/mnt/usb0/homebrew/PPSA05555", "PPSA05555")
        self._app_setzen("da", [SPIEL, dict(SPIEL, title_id="PPSA05555", path=anderes["path"])], laeuft=KENNUNG)
        inhalt = self.zustand["inhalt"](_ps5())
        self.assertTrue(inhalt["laeuft"])
        self.assertEqual(self.app._t("library.karte_laeuft"), inhalt["laeuft_text"])
        self.assertEqual({"info": True, "holen": True, "beenden": True}, self._knoepfe(_ps5()))
        self.assertEqual({"info": True, "holen": True}, self._knoepfe(anderes))
        self.assertFalse(self.zustand["inhalt"](anderes)["laeuft"])

    def test_marken_der_app_und_firmware_ueber_der_der_konsole(self) -> None:
        self._app_setzen("da", [dict(SPIEL, disc="in", dlc=[{"id": "a"}, {"id": "b"}])], fw="12.00")
        neuer = self.zustand["inhalt"](_ps5(required_firmware="13.00.00.00"))["chips"]
        self.assertIn((self.app._t("library.marke_fw", fw="13.00"), "backport"), neuer,
                      "Verlangt das Spiel mehr, als die Konsole hat, steht die Firmware in der Warnfarbe.")
        passt = self.zustand["inhalt"](_ps5(required_firmware="09.00.00.00"))["chips"]
        self.assertIn((self.app._t("library.marke_fw", fw="9.00"), "neutral"), passt)
        texte = [text for text, _art in passt]
        self.assertIn(self.app._t("library.app.marke_disc"), texte)
        self.assertIn(self.app._t("library.app.marke_dlc", zahl=2), texte)
        # Ohne App weiss die Bibliothek die Firmware der Konsole nicht - dann urteilt die Marke nicht.
        self._app_setzen("fehlt")
        ohne = self.zustand["inhalt"](_ps5(required_firmware="13.00.00.00"))["chips"]
        self.assertIn((self.app._t("library.marke_fw", fw="13.00"), "neutral"), ohne)

    # --- der Zustand der App ------------------------------------------------------------------------------
    def test_der_zustand_der_app_kommt_aus_dem_faden(self) -> None:
        quelle = self.zustand["quelle"]
        antwort = {"spiele": [SPIEL], "laeuft": "ppsa01234", "fw": "12.00"}
        quelle.set("ps5")
        try:
            with mock.patch.object(APP.cooling_center, "stand", return_value=antwort) as stand:
                self.zustand["app_laden"]()
                self.assertEqual("laedt", self.zustand["ansicht"]["app"]["zustand"])
                self.assertIn("_app_stand_da", self.rueckrufe.abarbeiten())
            self.assertEqual(HOST, stand.call_args[0][0].host)
            app = self.zustand["ansicht"]["app"]
            self.assertEqual(("da", [SPIEL], KENNUNG, "12.00"),
                             (app["zustand"], app["spiele"], app["laeuft"], app["fw"]))
            for panne in (cc.Fehler("nicht_erreichbar", grund="aus"), KeyError("games")):
                with self.subTest(panne=type(panne).__name__), \
                        mock.patch.object(APP.cooling_center, "stand", side_effect=panne):
                    self.zustand["app_laden"]()
                    self.rueckrufe.abarbeiten()
                    self.assertEqual("fehlt", self.zustand["ansicht"]["app"]["zustand"])
                    self.assertEqual([], self.zustand["ansicht"]["app"]["spiele"])
        finally:
            quelle.set("pc")

    def test_eine_ueberholte_antwort_gilt_nicht(self) -> None:
        nummer = self.zustand["ansicht"]["app_lauf"]
        self.zustand["app_da"](nummer - 1, "da", {"spiele": [SPIEL]})
        self.assertEqual("unbekannt", self.zustand["ansicht"]["app"]["zustand"])
        self.zustand["app_da"](nummer, "da", {"spiele": [SPIEL]})
        self.assertEqual("da", self.zustand["ansicht"]["app"]["zustand"])

    def test_fuer_die_quelle_rechner_wird_die_konsole_nicht_gefragt(self) -> None:
        with mock.patch.object(APP.cooling_center, "stand", side_effect=AssertionError("ins Netz")) as stand:
            self.zustand["app_laden"]()
        stand.assert_not_called()
        self.assertEqual("unbekannt", self.zustand["ansicht"]["app"]["zustand"])
        self.assertEqual([], self.rueckrufe.liste)

    # --- was ein Druck ausloest ---------------------------------------------------------------------------
    def test_spiel_beenden_fragt_vorher_und_meldet_das_ende(self) -> None:
        self._app_setzen("da", [SPIEL], laeuft=KENNUNG)
        eintrag = _ps5()
        seite = self.app._bibliothek_seite
        with mock.patch.object(APP.cooling_center, "beenden") as beenden, \
                mock.patch.object(APP.cooling_center, "beenden_stand", return_value={"state": "done"}), \
                mock.patch.object(seite, "after") as spaeter:
            with mock.patch.object(APP.messagebox, "askyesno", return_value=False) as frage:
                self.zustand["aktion"]("beenden", eintrag)
            frage.assert_called_once()
            self.assertIn("Testspiel", frage.call_args[0][1])
            beenden.assert_not_called()
            with mock.patch.object(APP.messagebox, "askyesno", return_value=True):
                self.zustand["aktion"]("beenden", eintrag)
            self.assertEqual(self.app._t("library.app_beenden_laeuft", name="Testspiel"), self._status())
            self.assertIn("_beenden_fertig", self.rueckrufe.abarbeiten())
            self.assertEqual((HOST, KENNUNG), (beenden.call_args[0][0].host, beenden.call_args[0][1]))
            self.assertEqual(self.app._t("library.app_beenden_fertig", name="Testspiel"), self._status())
            self.assertEqual("", self.zustand["ansicht"]["app"]["laeuft"], "Die Karte verliert die Marke sofort.")
            spaeter.assert_called_once()            # und kurz darauf fragt die Seite die Konsole neu

    def test_spiel_beenden_meldet_eine_ablehnung(self) -> None:
        self._app_setzen("da", [SPIEL], laeuft=KENNUNG)
        with mock.patch.object(APP.cooling_center, "beenden",
                               side_effect=cc.Fehler("abgelehnt", text="Kein Spiel läuft.")), \
                mock.patch.object(APP.messagebox, "askyesno", return_value=True), \
                mock.patch.object(self.app._bibliothek_seite, "after"):
            self.zustand["aktion"]("beenden", _ps5())
            self.rueckrufe.abarbeiten()
        self.assertEqual("Die Konsole meldet: Kein Spiel läuft.", self._status())
        self.assertEqual(KENNUNG, self.zustand["ansicht"]["app"]["laeuft"])

    def test_am_pc_herunterladen_holt_das_spiel(self) -> None:
        self.zustand["eintraege"][:] = [_ps5()]
        self.addCleanup(self.zustand["eintraege"].clear)
        with mock.patch.object(APP.filedialog, "askdirectory", return_value="C:\\Ziel"), \
                mock.patch.object(self.app, "_bibliothek_ordner_uebertragen") as ordner:
            self.zustand["aktion"]("holen", _ps5())
        ordner.assert_called_once()
        self.assertEqual("runter", ordner.call_args[1]["richtung"])
        self.assertEqual(PFAD, ordner.call_args[1]["entfernt"])

    def test_die_uebrigen_knoepfe_des_rechners(self) -> None:
        eintrag = self._rechner("C:\\Spiele\\Testspiel.ffpfsc")
        with mock.patch.object(self.app, "_bibliothek_hochladen") as hoch, \
                mock.patch.object(self.app, "_bibliothek_verschieben") as schieben, \
                mock.patch.object(APP, "_system_im_dateimanager_zeigen", return_value=True) as ordner:
            self.zustand["eintraege"][:] = [eintrag]
            self.addCleanup(self.zustand["eintraege"].clear)
            for name, ziel in (("kopieren", hoch), ("verschieben", schieben), ("pfad", ordner)):
                with self.subTest(knopf=name):
                    self.zustand["aktion"](name, eintrag)
                    ziel.assert_called_once()
        self.assertEqual(eintrag, schieben.call_args[0][1])

    def test_ein_spiel_das_gerade_umzieht_wird_weder_gesendet_noch_umgewandelt(self) -> None:
        eintrag = self._rechner("C:\\Spiele\\Testspiel.ffpfsc")
        self.app._bibliothek_verschiebt = eintrag["path"]
        self.addCleanup(setattr, self.app, "_bibliothek_verschiebt", "")
        vorher = self.app.source_path.get()
        with mock.patch.object(self.app, "_bibliothek_hochladen") as hoch:
            self.zustand["eintraege"][:] = [eintrag]
            self.addCleanup(self.zustand["eintraege"].clear)
            for name in ("kopieren", "konvertieren"):
                self.zustand["aktion"](name, eintrag)
                self.assertEqual(self.app._t("library.verschieben_laeuft_schon"), self._status(), name)
        hoch.assert_not_called()
        self.assertEqual(vorher, self.app.source_path.get())
        self.assertTrue(self.app._ansicht_ist_konsole(), "Die Seite bleibt stehen.")
        self.assertTrue(self.app._bibliothek_pfad_in_gebrauch(eintrag["path"]), "Loeschen und Umbenennen sperrt es auch.")
        self.assertFalse(self.app._bibliothek_pfad_in_gebrauch(eintrag["path"], verschieben=False))


class AdresszeileTests(_MitSeite):
    """Die Zeile "PS5-ADRESSE" unter der Suche - nur bei der Quelle "PS5"."""

    def setUp(self) -> None:
        super().setUp()
        self.zeile = self.zustand["adresse"]
        self.aufrufe: list = []
        self.antwort: tuple = ([], "")
        self.host = [HOST]
        for ziel, ersatz in (("_bibliothek_ps5_scannen", self._scannen),
                             ("_bibliothek_ps5_adresse", lambda: self.host[0]),
                             ("_bibliothek_ps5_bilder_nachladen", lambda *_a, **_k: None)):
            flicken = mock.patch.object(self.app, ziel, ersatz)
            flicken.start()
            self.addCleanup(flicken.stop)
        flicken = mock.patch.object(APP.cooling_center, "stand", side_effect=cc.Fehler("nicht_erreichbar", grund="aus"))
        flicken.start()
        self.addCleanup(flicken.stop)
        self.zeile["text"].set(self.zustand["ansicht"]["adresse_gesetzt"])       # was ein Test davor eintrug, gilt nicht
        self.zustand["quelle"].set("ps5")
        self.zustand["quelle_gewechselt"]()
        self._fertig(1)
        self.addCleanup(self._zurueck)

    def _zurueck(self) -> None:
        self.zustand["quelle"].set("pc")
        self.zustand["quelle_gewechselt"]()
        self._abwarten(lambda: not any(t.name == "bibliothek-ps5" for t in threading.enumerate()))
        self.zustand["eintraege"].clear()

    def _scannen(self, **wie):
        self.aufrufe.append(wie)
        eintraege, fehler = self.antwort
        if not fehler and wie.get("adresse"):
            self.host[0] = wie["adresse"]
        return list(eintraege), fehler

    def _fertig(self, laeufe: int) -> None:
        self.assertTrue(self._abwarten(lambda: len(self.aufrufe) == laeufe and "Verbinde" not in self._stand()),
                        "Der Suchlauf wurde nicht fertig: " + self._stand())

    def _stand(self) -> str:
        return str(self.zeile["stand"].cget("text"))

    def test_die_zeile_zeigt_adresse_und_verbindung(self) -> None:
        self.assertEqual(HOST, self.zeile["text"].get())
        self.assertIn(self.app._t("library.verbunden_mit", adresse=HOST), self._stand())
        self.assertEqual(("", False), (self.aufrufe[0]["adresse"], self.aufrufe[0]["suchen"]))
        self.assertEqual(["Verbinden", "PS5 suchen"], [str(k.cget("text")) for k in self.zeile["knoepfe"].values()])

    def test_verbinden_fragt_nur_die_eingetragene_konsole(self) -> None:
        self.antwort = ([_ps5()], "")
        self.zeile["text"].set("  10.0.0.9 ")
        self.zeile["knoepfe"]["verbinden"].invoke()
        self._fertig(2)
        self.assertEqual(("10.0.0.9", False), (self.aufrufe[1]["adresse"], self.aufrufe[1]["suchen"]))
        self.assertIn(self.app._t("library.verbunden_mit", adresse="10.0.0.9"), self._stand())
        self.assertEqual("10.0.0.9", self.zeile["text"].get())
        self.assertEqual([PFAD], [e["path"] for e in self.zustand["eintraege"]])
        self.assertNotIn("ps5_ip", self._einstellungen, "Ungefragt wird nichts gespeichert.")

    def test_antwortet_die_konsole_nicht_bleibt_alles_stehen(self) -> None:
        self.zustand["eintraege"][:] = [_ps5()]
        self.antwort = ([], "Dort antwortet keine PS5.")
        self.zeile["text"].set("10.0.0.9")
        self.zeile["verbinden"]()
        self._fertig(2)
        self.assertEqual("Dort antwortet keine PS5.", self._status())
        self.assertEqual([PFAD], [e["path"] for e in self.zustand["eintraege"]], "Die Spiele der anderen bleiben da.")
        self.assertIn(self.app._t("library.verbunden_mit", adresse=HOST), self._stand())
        self.assertEqual("10.0.0.9", self.zeile["text"].get(), "Die Eingabe bleibt zum Verbessern stehen.")

    def test_eine_unsinnige_adresse_wird_nicht_angefragt(self) -> None:
        for text in ("", "10.0.0", "10.0.0.", "10.0.0.999", "ps5."):
            with self.subTest(text=text):
                self.zeile["text"].set(text)
                self.zeile["verbinden"]()
                self.assertEqual(self.app._t("library.ps5_adresse_ungueltig"), self._status())
        self.assertEqual(1, len(self.aufrufe))

    def test_ps5_suchen_sucht_im_netz(self) -> None:
        self.zeile["knoepfe"]["suchen"].invoke()
        self._fertig(2)
        self.assertEqual(("", True), (self.aufrufe[1]["adresse"], self.aufrufe[1]["suchen"]))

    def test_ohne_konsole_steht_nicht_verbunden(self) -> None:
        self.antwort = ([], "Keine PS5 gefunden.")
        self.zustand["neu_suchen"]()
        self._fertig(2)
        self.assertIn(self.app._t("library.verbindung_keine"), self._stand())
        self.assertEqual([], self.zustand["eintraege"])

    def test_die_zeile_folgt_dem_sprachwechsel(self) -> None:
        self.app._current_language = "en"
        try:
            self.app._apply_language()
            _WURZEL.update()
            self.assertIn("Connected to " + HOST, self._stand())
        finally:
            self.app._current_language = "de"
            self.app._apply_language()
            _WURZEL.update()


class VerschiebenTests(_MitSeite):
    """"Verschieben" am Rechner: Fenster, Fragen, Nachziehen - mit echten Dateien im Temp-Ordner."""

    def setUp(self) -> None:
        super().setUp()
        self.wurzel = tempfile.mkdtemp(prefix="ps5conv_verschieben_")
        self.addCleanup(shutil.rmtree, self.wurzel, True)
        self.von, self.nach = os.path.join(self.wurzel, "von"), os.path.join(self.wurzel, "nach")
        self.spiel = os.path.join(self.von, "PPSA01234")
        os.makedirs(os.path.join(self.spiel, "sce_sys"))
        os.makedirs(self.nach)
        for name, inhalt in (("eboot.bin", b"E" * 5000), ("sce_sys/param.json", b"{}")):
            with open(os.path.join(self.spiel, name), "wb") as f:
                f.write(inhalt)
        self._einstellungen["library_scan_folders"] = [self.von, self.nach]
        self.addCleanup(self._einstellungen.__setitem__, "library_scan_folders", [])
        self.fertig = mock.Mock()
        self.fragen: list = []
        self.antworten: dict = {}
        self.meldungen: list = []

    def _frage(self, _titel, text, **_k):
        self.fragen.append(text)
        return next((a for teil, a in self.antworten.items() if teil in text), True)

    def _schieben(self, ziel: str | None = None, *, gleich: bool = True, pfad: str | None = None, **ersatz) -> None:
        """Ein ganzer Durchgang. ``gleich=False`` tut so, als laege das Ziel auf einem anderen Laufwerk."""
        flicken = [mock.patch.object(APP.filedialog, "askdirectory", return_value=self.nach if ziel is None else ziel),
                   mock.patch.object(APP.messagebox, "askyesno", self._frage),
                   mock.patch.object(APP.messagebox, "showinfo", lambda _t, text, **_k: self.meldungen.append(("info", text))),
                   mock.patch.object(APP.messagebox, "showwarning", lambda _t, text, **_k: self.meldungen.append(("warnung", text))),
                   mock.patch.object(self.app, "_im_hauptfaden", lambda was, *a, **k: was(*a, **k)),
                   # Das Lauffenster haelt seinen Takt ueber _spaeter_nach_ms - hier echt, ueber update().
                   mock.patch.object(bibliothek_verschieben, "gleicher_datentraeger", return_value=gleich)]
        flicken += [mock.patch.object(bibliothek_verschieben, name, wert) for name, wert in ersatz.items()]
        for f in flicken:
            f.start()
        try:
            self.app._bibliothek_verschieben(_WURZEL, _pc(pfad or self.spiel, "folder"), self.fertig)
            self.assertTrue(self._abwarten(lambda: self.app._bibliothek_uebertragungen == 0 and not any(
                w.winfo_class() == "Toplevel" and w.title() == self.app._t("library.verschieben_titel")
                for w in _WURZEL.winfo_children())), "Das Fenster blieb offen.")
        finally:
            for f in reversed(flicken):
                f.stop()
        self.assertEqual("", self.app._bibliothek_verschiebt)

    def _ist_umgezogen(self) -> bool:
        neu = os.path.join(self.nach, "PPSA01234")
        return (not os.path.exists(self.spiel) and os.path.getsize(os.path.join(neu, "eboot.bin")) == 5000
                and os.path.isfile(os.path.join(neu, "sce_sys", "param.json")) and os.listdir(self.von) == [])

    def test_auf_demselben_laufwerk_wird_umbenannt(self) -> None:
        self.app.source_path.set(self.spiel)
        self.addCleanup(self.app.source_path.set, "")
        kopie = mock.Mock(side_effect=AssertionError("kopiert"))
        self._schieben(durch_kopie=kopie)
        kopie.assert_not_called()
        neu = os.path.join(self.nach, "PPSA01234")
        self.assertTrue(self._ist_umgezogen())
        self.assertEqual([self.app._t("library.verschieben_frage_gleich", name="PPSA01234", quelle=self.spiel, ziel=neu)],
                         self.fragen, "Quelle und Ziel stehen vorher da - und das Ziel ist schon ein Scan-Ordner.")
        self.assertEqual([("info", self.app._t("library.verschieben_fertig", name="PPSA01234", ziel=neu))], self.meldungen)
        self.fertig.assert_called_once_with()
        self.assertEqual(neu, self.app.source_path.get(), "Stand das Spiel als Quelle da, zieht das Feld mit.")

    def test_auf_ein_anderes_laufwerk_wird_kopiert_und_geprueft(self) -> None:
        self._schieben(gleich=False)
        self.assertTrue(self._ist_umgezogen())
        self.assertIn("2 Datei(en)", self.fragen[0])
        self.assertEqual(1, len(self.fragen))
        self.assertEqual("info", self.meldungen[0][0])

    def test_nein_laesst_alles_liegen(self) -> None:
        for gleich in (True, False):
            with self.subTest(gleich=gleich):
                self.antworten = {"verschieben?": False}
                self._schieben(gleich=gleich)
                self.assertTrue(os.path.isdir(self.spiel))
                self.assertEqual([], os.listdir(self.nach))
        self.assertEqual([], self.meldungen)
        self.fertig.assert_not_called()

    def test_ohne_ziel_geschieht_nichts(self) -> None:
        self._schieben("")
        self.assertEqual(([], []), (self.fragen, self.meldungen))
        self.assertTrue(os.path.isdir(self.spiel))

    def test_am_ziel_wird_nichts_ueberschrieben(self) -> None:
        belegt = os.path.join(self.nach, "PPSA01234")
        os.makedirs(belegt)
        self._schieben()
        self.assertEqual([], self.fragen, "Was nicht geht, wird nicht erst gefragt.")
        self.assertEqual("warnung", self.meldungen[0][0])
        self.assertIn(self.app._t("library.verschieben.ziel_gibt_es", pfad=belegt), self.meldungen[0][1])
        self.assertTrue(os.path.isfile(os.path.join(self.spiel, "eboot.bin")))
        self.assertEqual([], os.listdir(belegt))

    def test_abbrechen_beim_kopieren(self) -> None:
        def _kopie(quelle, ziel, bestand, *, abbruch, fortschritt, in_gebrauch):
            fortschritt(bibliothek_verschieben.KOPIEREN, 100, 0, "eboot.bin")
            ende = time.monotonic() + 15
            while not abbruch() and time.monotonic() < ende:
                time.sleep(0.01)
            self.assertTrue(abbruch(), "Der Knopf kam im Faden nicht an.")
            raise bibliothek_verschieben.Abgebrochen()

        echt = self.app._build_modern_toplevel
        titel = self.app._t("library.verschieben_titel")

        def _fenster(text, *a, **k):
            fenster = echt(text, *a, **k)
            if text == titel:
                fenster.after(400, lambda: self._druecken(fenster, self.app._t("action.cancel")))
            return fenster

        with mock.patch.object(self.app, "_build_modern_toplevel", _fenster):
            self._schieben(gleich=False, durch_kopie=_kopie)
        self.assertEqual("warnung", self.meldungen[0][0])
        self.assertIn(self.app._t("library.verschieben_abgebrochen"), self.meldungen[0][1])
        self.fertig.assert_not_called()

    def test_eine_liegen_gebliebene_halbe_kopie_steht_in_der_meldung(self) -> None:
        def _kopie(*_a, **_k):
            fehler = bibliothek_verschieben.Abgebrochen()
            fehler.rest = r"D:\Ziel\~ps5neu_ab12cd34"
            raise fehler

        self._schieben(gleich=False, durch_kopie=_kopie)
        self.assertIn(self.app._t("library.verschieben_rest_bleibt", pfad=r"D:\Ziel\~ps5neu_ab12cd34"), self.meldungen[0][1])

    def test_beim_beenden_wird_abgebrochen_und_gewartet(self) -> None:
        """Sonst bliebe die halbe Kopie im Zielordner - unter einem Namen, den die Bibliothek nicht zeigt."""
        self.assertIsNone(self.app._bibliothek_verschieben_anhalten(), "Es laeuft nichts.")
        lage: dict = {}

        def _kopie(quelle, ziel, bestand, *, abbruch, fortschritt, in_gebrauch):
            ende = time.monotonic() + 15
            while not abbruch() and time.monotonic() < ende:
                time.sleep(0.01)
            lage["abgebrochen"] = abbruch()
            raise bibliothek_verschieben.Abgebrochen()

        echt = self.app._build_modern_toplevel

        def _fenster(*a, **k):
            fenster = echt(*a, **k)
            if a[0] == self.app._t("library.verschieben_titel"):
                fenster.after(400, _zugehen)
            return fenster

        def _zugehen():
            # Daneben wird gerade ein anderes Spiel gesendet: Angehalten wird trotzdem das Verschieben.
            self.app._bibliothek_lauf(_WURZEL, "Senden", "a", "b", lambda lauf, *_a: lauf.update(nichts=True),
                                      faden="bibliothek-ordner", fehler="library.uebertragung_fehler",
                                      abbruch="library.ordner_abbruch_vorgemerkt")
            lage.update(faden=self.app._bibliothek_verschieben_anhalten())

        with mock.patch.object(self.app, "_build_modern_toplevel", _fenster):
            self._schieben(gleich=False, durch_kopie=_kopie)
        self.assertTrue(lage["abgebrochen"])
        self.assertEqual("bibliothek-verschieben", lage["faden"].name)
        lage["faden"].join(5)
        self.assertFalse(lage["faden"].is_alive())
        self.assertEqual([], self.meldungen, "Kein Dialog mehr ueber einem Fenster, das zugeht.")
        quelltext = inspect.getsource(APP.PS5ConverterGUI.on_closing)
        self.assertLess(quelltext.index("_bibliothek_verschieben_anhalten()"), quelltext.index("verschiebt.join("))
        self.assertLess(quelltext.index("verschiebt.join("), quelltext.index("self.root.destroy"))

    def test_die_diagnose_sucht_reste_auch_in_den_scan_ordnern(self) -> None:
        datei = os.path.join(self.wurzel, "paths.json")              # nie die wirkliche Einstellungsdatei
        with open(datei, "w", encoding="utf-8") as f:
            json.dump({"library_scan_folders": [self.nach, 7, os.path.join(self.wurzel, "fehlt")]}, f)
        with mock.patch.object(self.app, "_get_config_path", return_value=datei):
            ordner = self.app._betrieb_ordner_sammeln()
        self.assertIn(self.nach, ordner)
        self.assertNotIn(os.path.join(self.wurzel, "fehlt"), ordner)

    @staticmethod
    def _druecken(fenster, text: str) -> None:
        offen = [fenster]
        while offen:
            w = offen.pop()
            offen += w.winfo_children()
            if hasattr(w, "invoke") and str(w.cget("text")) == text:
                w.invoke()
                return
        raise AssertionError("Kein Knopf " + text)

    def test_was_vom_original_bleibt_steht_in_der_meldung(self) -> None:
        def _kopie(quelle, ziel, bestand, **_k):
            shutil.copytree(quelle, ziel)
            return bibliothek_verschieben.Ergebnis(ziel, quelle, "egal", "in_gebrauch")

        self.app.source_path.set(self.spiel)
        self.addCleanup(self.app.source_path.set, "")
        self._schieben(gleich=False, durch_kopie=_kopie)
        self.assertIn(self.app._t("library.verschieben_original_bleibt", pfad=self.spiel,
                                  grund=self.app._t("library.verschieben.in_gebrauch")), self.meldungen[0][1])
        self.assertEqual(self.spiel, self.app.source_path.get(), "Das Original ist noch da - das Quellfeld bleibt.")
        self.fertig.assert_called_once_with()

    def test_ein_ziel_ausserhalb_der_scan_ordner_wird_angeboten(self) -> None:
        self._einstellungen["library_scan_folders"] = [self.von]
        self.antworten = {"Scan-Ordner": False}
        self._schieben()
        self.assertEqual(self.app._t("library.verschieben_suchordner", ordner=self.nach, name="PPSA01234"), self.fragen[1])
        self.assertEqual([self.von], self._einstellungen["library_scan_folders"], "Nein: Die Liste bleibt.")
        zurueck = os.path.join(self.nach, "PPSA01234")
        self.antworten, self.fragen = {}, []
        aussen = os.path.join(self.wurzel, "aussen")
        os.makedirs(aussen)
        self._schieben(aussen, pfad=zurueck)
        self.assertEqual([self.von, aussen], self._einstellungen["library_scan_folders"])

    def test_waehrend_einer_uebertragung_gibt_es_kein_zweites_fenster(self) -> None:
        self.app._bibliothek_uebertragungen = 1
        try:
            with mock.patch.object(APP.messagebox, "showinfo") as hinweis, \
                    mock.patch.object(APP.filedialog, "askdirectory") as waehlen:
                self.app._bibliothek_verschieben(_WURZEL, _pc(self.spiel, "folder"), self.fertig)
            waehlen.assert_not_called()
            self.assertEqual(self.app._t("library.verschieben_laeuft_schon"), hinweis.call_args[0][1])
        finally:
            self.app._bibliothek_uebertragungen = 0

    def test_die_laufende_aufgabe_haelt_ihr_spiel_fest(self) -> None:
        with mock.patch.object(self.app, "_bibliothek_pfad_in_gebrauch",
                               side_effect=lambda _p, *, verschieben=True: not verschieben) as gefragt:
            self._schieben()
        self.assertTrue(all(a[1] == {"verschieben": False} for a in gefragt.call_args_list))
        self.assertIn(self.app._t("library.verschieben.in_gebrauch"), self.meldungen[0][1])
        self.assertTrue(os.path.isdir(self.spiel))


if __name__ == "__main__":
    unittest.main(verbosity=2)
