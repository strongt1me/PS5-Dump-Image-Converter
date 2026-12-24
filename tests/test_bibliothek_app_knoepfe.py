# -*- coding: utf-8 -*-
"""Die Bibliothek mit den Knoepfen der App "PS5 Cooling & System Center" (seit v2.0.10).

Die Karten der Bibliothek tragen dieselben Knoepfe wie die Karten im Bereich "Spiele" der App. Fuer ein Spiel auf der
Konsole erledigt die App die Arbeit (Port 8086); antwortet sie nicht oder geht etwas fuer einen Titel nicht, ist der
Knopf gesperrt und sagt, warum.

* ``KartenKnoepfeTests`` - was greift, was gesperrt ist und was ein Druck ausloest (Beenden, Einhaengen, Auftraege,
  Kopiermenue, Pfad, AMPR), und wie der Zustand der App geholt wird.
* ``AuftragsfensterTests`` - das Fenster fuer Kopieren, Verschieben, Konvertieren und Loeschen: Plan, Zielwahl, Start,
  Fortschritt, Ende, Ablehnung, verlorene Rueckmeldung, Abbrechen.

Keine Konsole, kein Netz: Die Antworten der App sind nachgestellt (``cooling_center`` ist an seinen Funktionen ersetzt;
die Leitung selbst prueft ``test_cooling_center.py`` gegen einen kleinen HTTP-Dienst).
"""
from __future__ import annotations

import sys
import time
import unittest
from pathlib import Path
from unittest import mock

PROJEKT = Path(__file__).resolve().parent.parent
if str(PROJEKT) not in sys.path:
    sys.path.insert(0, str(PROJEKT))

import PS5ImageConverter_Pro_FINAL_revised as APP           # noqa: E402
from ps5_validator.utils import bibliothek_app              # noqa: E402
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
#: Ein Spielordner, den ShadowMountPlus verwaltet und der eingehaengt ist - damit kann die App alles.
SPIEL = {"title_id": KENNUNG, "format": "folder", "path": PFAD, "smp": True, "mounted": True, "can_launch": True,
         "can_copy": True, "can_move": True, "can_convert": True, "can_unpack": False, "can_remount": True}
ALLE = ("info", "start", "kopieren", "verschieben", "konvertieren", "ampr", "loeschen", "pfad", "einhaengen",
        "aushaengen")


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
        return str(self.zustand["ansicht"]["status"][1].get("text", ""))

    def _knoepfe(self, eintrag: dict) -> dict:
        return {spec.name: spec.aktiv for spec in self.zustand["inhalt"](eintrag)["knoepfe"]}


class KartenKnoepfeTests(_MitSeite):
    # --- was greift, was nicht --------------------------------------------------------------------------
    def test_eine_karte_traegt_die_knoepfe_der_app_in_deren_reihenfolge(self) -> None:
        for eintrag in (_ps5(), self._rechner("C:\\Spiele\\Testspiel.ffpfsc")):
            with self.subTest(ps5=bool(eintrag.get("ps5"))):
                self.assertEqual(list(ALLE), [s.name for s in self.zustand["inhalt"](eintrag)["knoepfe"]])
                self.assertFalse(self.zustand["inhalt"](eintrag)["laeuft"])

    def test_ohne_app_bleibt_was_das_programm_selbst_kann(self) -> None:
        """Starten und "auf den Rechner holen" brauchen die App nicht - alles andere ist gesperrt und sagt, warum."""
        eintrag = _ps5()
        for zustand, grund in (("fehlt", "app_fehlt"), ("unbekannt", "app_prueft"), ("laedt", "app_prueft")):
            with self.subTest(zustand=zustand):
                self._app_setzen(zustand)
                knoepfe = self._knoepfe(eintrag)
                self.assertEqual({"info", "start", "kopieren"}, {n for n, an in knoepfe.items() if an})
                for name in ("verschieben", "konvertieren", "ampr", "loeschen", "pfad", "einhaengen", "aushaengen"):
                    self.zustand["gesperrt"](name, eintrag)
                    self.assertEqual(self.app._t("library.app." + grund), self._status(), name)

    def test_die_app_kennt_den_titel_nicht(self) -> None:
        self._app_setzen("da", [dict(SPIEL, title_id="PPSA09999", path="/mnt/usb0/homebrew/PPSA09999")])
        eintrag = _ps5()
        self.assertEqual({"info", "start", "kopieren"}, {n for n, an in self._knoepfe(eintrag).items() if an})
        self.zustand["gesperrt"]("loeschen", eintrag)
        self.assertEqual(self.app._t("library.app.app_kennt_nicht"), self._status())

    def test_mit_app_greift_was_die_app_anbietet(self) -> None:
        self._app_setzen("da", [SPIEL])
        self.assertEqual(set(ALLE), {n for n, an in self._knoepfe(_ps5()).items() if an})
        # Nicht eingehaengt: Aushaengen ist gesperrt, und der Knopf daneben heisst "Einhaengen" statt "Neu einhaengen".
        self._app_setzen("da", [dict(SPIEL, mounted=False)])
        inhalt = self.zustand["inhalt"](_ps5())
        texte = {s.name: s.text for s in inhalt["knoepfe"]}
        self.assertEqual(self.app._t("library.karte_einhaengen"), texte["einhaengen"])
        self.assertFalse(self._knoepfe(_ps5())["aushaengen"])
        self.zustand["gesperrt"]("aushaengen", _ps5())
        self.assertEqual(self.app._t("library.app.nicht_eingehaengt"), self._status())
        self._app_setzen("da", [SPIEL])
        texte = {s.name: s.text for s in self.zustand["inhalt"](_ps5())["knoepfe"]}
        self.assertEqual(self.app._t("library.karte_neu_einhaengen"), texte["einhaengen"])

    def test_ein_installiertes_paket_laesst_sich_nicht_holen_oder_verschieben(self) -> None:
        paket = {"title_id": "CUSA00001", "format": "pkg", "path": "/user/app/CUSA00001", "smp": False,
                 "can_launch": True, "can_copy": False, "can_move": False, "can_convert": False,
                 "can_unpack": False, "can_remount": False}
        self._app_setzen("da", [paket])
        eintrag = dict(_ps5("/user/appmeta/CUSA00001", "CUSA00001", "installiert"), installiert=True)
        knoepfe = self._knoepfe(eintrag)
        for name in ("kopieren", "verschieben", "konvertieren", "einhaengen", "aushaengen"):
            self.assertFalse(knoepfe[name], name)
        self.assertTrue(knoepfe["start"])
        self.zustand["gesperrt"]("verschieben", eintrag)
        self.assertEqual(self.app._t("library.app.verschieben_pkg"), self._status())

    def test_das_laufende_spiel_traegt_spiel_beenden_und_startet_nicht_noch_einmal(self) -> None:
        anderes = _ps5("/mnt/usb0/homebrew/PPSA05555", "PPSA05555")
        self._app_setzen("da", [SPIEL, dict(SPIEL, title_id="PPSA05555", path=anderes["path"])], laeuft=KENNUNG)
        inhalt = self.zustand["inhalt"](_ps5())
        self.assertTrue(inhalt["laeuft"])
        self.assertEqual(self.app._t("library.karte_laeuft"), inhalt["laeuft_text"])
        self.assertEqual(list(ALLE) + ["beenden"], [s.name for s in inhalt["knoepfe"]])
        knoepfe = self._knoepfe(_ps5())
        self.assertTrue(knoepfe["beenden"])
        for name in ("start", "einhaengen", "aushaengen"):
            self.assertFalse(knoepfe[name], name)
        self.zustand["gesperrt"]("start", _ps5())
        self.assertEqual(self.app._t("library.app.start_laeuft"), self._status())
        # Das andere Spiel: kein "Spiel beenden" auf der Karte; im Streifen der Liste nennt der Knopf den Grund.
        self.assertNotIn("beenden", self._knoepfe(anderes))
        self.assertFalse(self.zustand["inhalt"](anderes)["laeuft"])
        self.zustand["gesperrt"]("beenden", anderes)
        self.assertEqual(self.app._t("library.app.beenden_laeuft_nicht"), self._status())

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

    def test_am_rechner_sagen_die_konsolenknoepfe_dass_es_sie_nur_dort_gibt(self) -> None:
        eintrag = self._rechner("C:\\Spiele\\Testspiel.ffpfsc")
        knoepfe = self._knoepfe(eintrag)
        self.assertEqual({"info", "start", "kopieren", "konvertieren", "ampr", "pfad"},
                         {n for n, an in knoepfe.items() if an})
        for name, grund in (("verschieben", "nur_konsole"), ("einhaengen", "nur_konsole"),
                            ("aushaengen", "nur_konsole"), ("loeschen", "loeschen_rechner")):
            self.zustand["gesperrt"](name, eintrag)
            self.assertEqual(self.app._t("library.app." + grund), self._status(), name)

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

    def test_einhaengen_waehlt_die_aktion_nach_dem_zustand(self) -> None:
        eintrag = _ps5()
        faelle = ((True, "einhaengen", "remount"), (False, "einhaengen", "mount"), (True, "aushaengen", "unmount"))
        for eingehaengt, knopf, aktion in faelle:
            with self.subTest(knopf=knopf, eingehaengt=eingehaengt), \
                    mock.patch.object(APP.cooling_center, "einhaengen",
                                      return_value={"ok": True, "message": "Erledigt."}) as einhaengen, \
                    mock.patch.object(APP.cooling_center, "stand", return_value={"spiele": [SPIEL]}):
                self._app_setzen("da", [dict(SPIEL, mounted=eingehaengt)])
                self.zustand["aktion"](knopf, eintrag)
                self.assertEqual(self.app._t("library.app_einhaengen_laeuft_" + aktion, name="Testspiel"),
                                 self._status())
                self.rueckrufe.abarbeiten()
                self.assertEqual((KENNUNG, aktion), einhaengen.call_args[0][1:])
                self.assertEqual("Erledigt.", self._status(), "Der Satz der App steht in der Statuszeile.")

    def test_verschieben_loeschen_und_konvertieren_oeffnen_das_auftragsfenster(self) -> None:
        self._app_setzen("da", [SPIEL])
        for art in ("verschieben", "loeschen", "konvertieren"):
            with self.subTest(art=art), mock.patch.object(self.app, "_bibliothek_app_auftrag") as fenster:
                self.zustand["aktion"](art, _ps5())
                fenster.assert_called_once()
                self.assertEqual((art, KENNUNG, "Testspiel", HOST), fenster.call_args[0][1:5])
                self.assertTrue(callable(fenster.call_args[1]["danach"]), "Danach liest die Seite die Konsole neu.")

    def test_konvertieren_oeffnet_fuer_ein_nur_entpackbares_abbild_das_entpackfenster(self) -> None:
        # Wie die Karte der App: can_unpack ohne can_convert -> Entpack-Dialog. Geht beides, bietet das
        # Konvertierfenster den Wechsel an.
        faelle = ((dict(SPIEL, can_convert=False, can_unpack=True), "entpacken", False),
                  (dict(SPIEL, can_convert=True, can_unpack=True), "konvertieren", True),
                  (dict(SPIEL, can_convert=True, can_unpack=False), "konvertieren", False))
        for spiel, art, entpackbar in faelle:
            with self.subTest(art=art, entpackbar=entpackbar), \
                    mock.patch.object(self.app, "_bibliothek_app_auftrag") as fenster:
                self._app_setzen("da", [spiel])
                self.assertTrue(self._knoepfe(_ps5())["konvertieren"], "Der Knopf der Karte greift.")
                self.zustand["aktion"]("konvertieren", _ps5())
                self.assertEqual(art, fenster.call_args[0][1])
                self.assertEqual(entpackbar, fenster.call_args[1]["entpackbar"])
        self._app_setzen("da", [dict(SPIEL, can_unpack=True)])
        with mock.patch.object(self.app, "_bibliothek_app_auftrag") as fenster:
            self.zustand["aktion"]("verschieben", _ps5())
        self.assertFalse(fenster.call_args[1]["entpackbar"], "Den Wechsel gibt es nur im Konvertierfenster.")

    def test_das_auftragsfenster_bekommt_die_plattform_des_spiels(self) -> None:
        self._app_setzen("da", [dict(SPIEL, platform="PS4")])
        with mock.patch.object(self.app, "_bibliothek_app_auftrag") as fenster:
            self.zustand["aktion"]("verschieben", _ps5())
        self.assertEqual("PS4", fenster.call_args[1]["plattform"],
                         "Fuer ein PS4-Spiel sperrt das Fenster die Ziele im Speicher der Konsole.")

    def test_kopieren_fragt_wohin_wenn_beides_geht(self) -> None:
        self._app_setzen("da", [SPIEL])
        menue = self.zustand["kopier_menue"]
        with mock.patch.object(tk.Menu, "tk_popup") as zeigen, \
                mock.patch.object(self.app, "_bibliothek_app_auftrag") as fenster:      # ein echtes Menue haelt Windows an
            self.zustand["aktion"]("kopieren", _ps5())
            zeigen.assert_called_once()
            self.assertEqual([self.app._t("library.kopieren_auf_konsole"), self.app._t("library.kopieren_holen")],
                             [menue.entrycget(i, "label") for i in range(menue.index("end") + 1)])
            fenster.assert_not_called()
            menue.invoke(0)
            self.assertEqual("kopieren", fenster.call_args[0][1])

    def test_kopieren_eines_installierten_titels_geht_gleich_an_die_app(self) -> None:
        paket = dict(SPIEL, title_id="CUSA00001", path="/user/app/CUSA00001", format="pkg")
        self._app_setzen("da", [paket])
        eintrag = dict(_ps5("/user/appmeta/CUSA00001", "CUSA00001", "installiert"), installiert=True)
        with mock.patch.object(tk.Menu, "tk_popup") as zeigen, \
                mock.patch.object(self.app, "_bibliothek_app_auftrag") as fenster:
            self.zustand["aktion"]("kopieren", eintrag)
        zeigen.assert_not_called()
        self.assertEqual(("kopieren", "CUSA00001"), fenster.call_args[0][1:3])

    def test_pfad_oeffnen_auf_der_konsole_kopiert_den_pfad_und_zeigt_den_dateimanager_der_app(self) -> None:
        self._app_setzen("da", [SPIEL])
        with mock.patch.object(self.app.root, "clipboard_clear"), \
                mock.patch.object(self.app.root, "clipboard_append") as ablage, \
                mock.patch.object(self.app, "_webansicht_oeffnen") as web:
            self.zustand["aktion"]("pfad", _ps5())
        ablage.assert_called_once_with(PFAD)
        web.assert_called_once_with("http://%s:8086/?seite=files" % HOST, "dienst.coolsyscent", "bibliothek")
        self.assertEqual(self.app._t("library.app_pfad_kopiert", pfad=PFAD), self._status())

    def test_der_ampr_knopf_verstellt_die_quelle_der_umwandlung_nicht(self) -> None:
        self._app_setzen("da", [SPIEL])
        vorher = self.app.source_path.get()
        with mock.patch.object(self.app, "_webansicht_oeffnen") as web, \
                mock.patch.object(self.app, "_show_asset_pack_werkzeug") as packfenster, \
                mock.patch.object(self.app, "_konsole_amprmgr_zeigen") as manager:
            self.zustand["aktion"]("ampr", _ps5())
            web.assert_called_once_with("http://%s:8086/?seite=games" % HOST, "dienst.coolsyscent", "bibliothek")
            self.zustand["aktion"]("ampr", self._rechner("C:\\Spiele\\Testspiel", "folder"))
            packfenster.assert_called_once_with("C:\\Spiele\\Testspiel")
            manager.assert_not_called()
            self.zustand["aktion"]("ampr", self._rechner("C:\\Spiele\\Testspiel.ffpfsc"))
            manager.assert_called_once_with()
        self.assertEqual(vorher, self.app.source_path.get())

    def test_ein_spielordner_nennt_den_knopf_asset_packs(self) -> None:
        texte = {s.name: s.text for s in self.zustand["inhalt"](self._rechner("C:\\Spiele\\Testspiel", "folder"))["knoepfe"]}
        self.assertEqual(self.app._t("library.karte_assetpacks"), texte["ampr"])
        texte = {s.name: s.text for s in self.zustand["inhalt"](self._rechner("C:\\Spiele\\T.ffpfsc"))["knoepfe"]}
        self.assertEqual(self.app._t("library.karte_ampr"), texte["ampr"])


class AuftragsfensterTests(_MitSeite):
    KOPIERPLAN = {"targets": [
        {"mount": "/mnt/usb0", "label": "USB 0", "free_bytes": 5 * 2 ** 30, "source_here": True,
         "homebrew": {"path": "/mnt/usb0/homebrew/Testspiel", "exists": True}},
        {"mount": "/mnt/ext1", "label": "M.2", "free_bytes": 900 * 2 ** 30,
         "homebrew": {"path": "/mnt/ext1/homebrew/Testspiel"}},
    ]}

    def setUp(self) -> None:
        super().setUp()
        self.danach = mock.Mock()
        self.takte: list = []

    def _fenster(self, art: str, **mehr):
        win = self.app._bibliothek_app_auftrag(_WURZEL, art, KENNUNG, "Testspiel", HOST, danach=self.danach, **mehr)
        self.addCleanup(lambda: win.winfo_exists() and win.destroy())
        win.after = lambda _ms, rueckruf=None, *a: self.takte.append(rueckruf)        # der Sekundentakt wartet im Test nicht
        self.rueckrufe.abarbeiten()                 # der Plan ist da
        return win, win.auftrag

    def _takt(self) -> None:
        """Ein Sekundentakt: Stand fragen, Antwort ins Fenster."""
        self.assertTrue(self.takte, "Das Fenster fragt nicht mehr nach.")
        self.takte.pop(0)()
        self.rueckrufe.abarbeiten()

    def _hinweis(self, a: dict) -> tuple:
        return str(a["hinweis"].cget("text")), str(a["hinweis"].cget("fg"))

    def test_ein_ps4_spiel_sperrt_das_ziel_im_speicher_der_konsole(self) -> None:
        # Wie an der Konsole gelesen (23.12.2026): Der Plan fuehrt das Ziel im Speicher der Konsole auch fuer ein
        # PS4-Spiel, und auf dem Laufwerk des Originals dessen eigenen Pfad.
        plan = {"source": "/mnt/usb0/homebrew/Testspiel", "targets": [
            {"mount": "/user", "label": "Interne SSD", "homebrew": {"path": "/data/homebrew/Testspiel"},
             "kraken": {"path": "/data/Kraken-Games/Testspiel"}},
            {"mount": "/mnt/usb0", "label": "USB 0", "source_here": True,
             "homebrew": {"path": "/mnt/usb0/homebrew/Testspiel", "exists": True}}]}
        with mock.patch.object(APP.cooling_center, "kopierplan", return_value=plan):
            _win, a = self._fenster("kopieren", plattform="PS4")
        wahlknoepfe = a["lage"]["knoepfe"]
        self.assertEqual(["disabled", "normal", "disabled"], [str(k.cget("state")) for k in wahlknoepfe])
        self.assertIn(self.app._t("library.app.ziel_ps4"), wahlknoepfe[0].cget("text"))
        self.assertIn(self.app._t("library.app.ziel_hier"), wahlknoepfe[2].cget("text"))
        self.assertEqual(1, a["wahl"].get(), "Vorgewaehlt ist das Ziel fuer Kraken Mount - dort darf ein PS4-Spiel hin.")

    @staticmethod
    def _plan_vier_laufwerke() -> dict:
        """Zwoelf Ziele, wie die Konsole sie am 23.12.2026 nannte: vier Laufwerke, je drei Arten."""
        return {"source": "/mnt/usb0/homebrew/Testspiel", "targets": [
            {"mount": mount, "label": name, "free_bytes": 400 * 2 ** 30,
             "homebrew": {"path": basis + "/homebrew/Testspiel"}, "kraken": {"path": basis + "/Kraken-Games/Testspiel"},
             "backup": {"path": basis + "/PS5-Sicherung/Spiele/Testspiel"}}
            for mount, name, basis in (("/user", "Interne SSD", "/data"), ("/mnt/ext1", "M.2-Erweiterung 2", "/mnt/ext1"),
                                       ("/mnt/usb0", "usb0", "/mnt/usb0"), ("/mnt/usb1", "usb1", "/mnt/usb1"))]}

    def _fenster_auf_schirm(self, breite: int, hoehe: int):
        """Das Kopierfenster mit zwoelf Zielen auf einem Bildschirm dieser Groesse - der Plan kommt nach dem Bau."""
        with mock.patch.object(APP.cooling_center, "kopierplan", return_value=self._plan_vier_laufwerke()), \
                mock.patch.object(self.app, "_arbeitsbereich_fenster", return_value=(0, 0, breite, hoehe)), \
                mock.patch.object(self.app, "_bildschirm_fuer_fenster", return_value=(breite, hoehe)):
            win, a = self._fenster("kopieren")
            win.update()                        # Tk ordnet die Kinder erst nach dem Groessenereignis des Fensters an
        return win, a

    def test_das_fenster_waechst_wenn_der_plan_der_konsole_da_ist(self) -> None:
        # Der Plan kommt von der Konsole - nach den Wachstumsanlaeufen des Fensterbaus. Bis 23.12.2026 blieb das
        # Fenster dann bei 680x440 und zeigte von zwoelf Zielen nur die ersten.
        win, a = self._fenster_auf_schirm(1920, 3000)
        self.assertEqual(12, len(a["lage"]["knoepfe"]))
        _breite, hoehe, _x, _y = self.app._fenster_geometrie(win)
        self.assertGreater(hoehe, 440, "Das Fenster ist mit dem Inhalt gewachsen.")
        self.assertGreaterEqual(hoehe, win.winfo_reqheight())
        self.assertFalse(a["lage"]["rollt"], "Passt alles hinein, rollt nichts.")
        self.assertFalse(a["flaeche"].master.grid_slaves(row=0, column=1), "... und der Rollbalken steht nicht da.")
        letzte = a["lage"]["knoepfe"][-1]
        self.assertLessEqual(letzte.winfo_y() + letzte.winfo_height(), a["flaeche"].winfo_height() + 1,
                             "Auch das letzte Ziel ist ganz zu sehen.")

    def test_die_zielliste_rollt_wenn_der_bildschirm_nicht_reicht(self) -> None:
        import types
        win, a = self._fenster_auf_schirm(1280, 620)
        _breite, hoehe, _x, _y = self.app._fenster_geometrie(win)
        self.assertLessEqual(hoehe, 620 - 80, "Das Fenster bleibt im Arbeitsbereich.")
        self.assertTrue(a["lage"]["rollt"], "Zwoelf Ziele passen nicht - die Liste rollt.")
        flaeche = a["flaeche"]
        self.assertTrue(flaeche.master.grid_slaves(row=0, column=1), "Der Rollbalken steht da.")
        letzte = a["lage"]["knoepfe"][-1]
        self.assertGreater(letzte.winfo_y() + letzte.winfo_height(), flaeche.winfo_height(),
                           "Das letzte Ziel liegt unter dem sichtbaren Teil ...")
        self.assertEqual(0, int(flaeche.canvasy(0)))
        a["in_sicht"](types.SimpleNamespace(widget=letzte))                 # ... mit der Tastatur erreicht
        win.update_idletasks()
        self.assertGreaterEqual(int(flaeche.canvasy(0)) + flaeche.winfo_height() + 1,
                                letzte.winfo_y() + letzte.winfo_height(), "... und rollt dann in Sicht.")
        los = a["los"]
        self.assertLessEqual(los.winfo_rooty() + los.winfo_height(), win.winfo_rooty() + win.winfo_height(),
                             "Der Startknopf bleibt im Fenster.")

    def test_kopieren_vom_plan_bis_fertig(self) -> None:
        p = bibliothek_app.PALETTE
        stand = mock.Mock(side_effect=[
            {"state": "copying", "total_bytes": 1000, "done_bytes": 500, "checked_bytes": 0, "bytes_per_s": 2048},
            {"state": "done"}])
        with mock.patch.object(APP.cooling_center, "kopierplan", return_value=self.KOPIERPLAN) as plan, \
                mock.patch.object(APP.cooling_center, "kopieren", return_value={"ok": True}) as start, \
                mock.patch.dict(APP.cooling_center.AUFTRAEGE["kopieren"], {"stand": stand}):
            win, a = self._fenster("kopieren")
            self.assertEqual((HOST, KENNUNG), (plan.call_args[0][0].host, plan.call_args[0][1]))
            wahlknoepfe = a["lage"]["knoepfe"]
            self.assertEqual(["disabled", "normal"], [str(k.cget("state")) for k in wahlknoepfe],
                             "Was nicht geht, ist gesperrt.")
            self.assertIn(self.app._t("library.app.ziel_gibt_es"), wahlknoepfe[0].cget("text"), "... und sagt, warum.")
            self.assertEqual(1, a["wahl"].get(), "Vorgewaehlt ist das erste Ziel, das geht.")
            self.assertEqual("normal", str(a["los"].cget("state")))
            self.assertEqual("", a["balken"].winfo_manager())
            a["starten"]()
            self.assertEqual("disabled", str(a["los"].cget("state")), "Kein zweiter Start.")
            self.rueckrufe.abarbeiten()
            self.assertEqual((KENNUNG, "/mnt/ext1", "homebrew"), start.call_args[0][1:])
            self.assertEqual("pack", a["balken"].winfo_manager())
            self.assertEqual("pack", a["stopp"].winfo_manager(), "Kopieren laesst sich abbrechen.")
            self.assertEqual(self.app._t("library.auftrag_schliessen"), a["zu"].cget("text"))
            self._takt()
            self.assertEqual(25.0, float(a["balken"].cget("value")), "Schreiben und Pruefen zaehlen je zur Haelfte.")
            self.assertIn("25", self._hinweis(a)[0])
            self.danach.assert_not_called()
            self._takt()
            text, farbe = self._hinweis(a)
            self.assertTrue(text.startswith(self.app._t("library.auftrag_fertig_kopieren")), text)
            self.assertEqual(p["fg_success"], farbe)
            self.assertEqual(100.0, float(a["balken"].cget("value")))
            self.danach.assert_called_once_with()
            self.assertEqual([], self.takte, "Nach dem Ende fragt das Fenster nicht weiter.")
            a["starten"]()
            self.assertEqual(1, start.call_count, "Ein beendeter Auftrag startet nicht noch einmal.")

    def test_kein_ziel_geht(self) -> None:
        plan = {"targets": [self.KOPIERPLAN["targets"][0]]}
        with mock.patch.object(APP.cooling_center, "kopierplan", return_value=plan), \
                mock.patch.object(APP.cooling_center, "kopieren") as start:
            _win, a = self._fenster("kopieren")
            self.assertEqual("disabled", str(a["los"].cget("state")))
            self.assertEqual(self.app._t("library.auftrag_kein_ziel_geht"), self._hinweis(a)[0])
            a["starten"]()
            start.assert_not_called()

    def test_der_plan_laesst_sich_nicht_holen(self) -> None:
        with mock.patch.object(APP.cooling_center, "kopierplan",
                               side_effect=cc.Fehler("nicht_erreichbar", grund="Zeit abgelaufen")):
            _win, a = self._fenster("kopieren")
        text, farbe = self._hinweis(a)
        self.assertEqual(self.app._t("library.app.nicht_erreichbar", grund="Zeit abgelaufen"), text)
        self.assertEqual(bibliothek_app.PALETTE["fg_error"], farbe)
        self.assertEqual("disabled", str(a["los"].cget("state")))

    def test_eine_ablehnung_beim_start_laesst_einen_neuen_versuch_zu(self) -> None:
        with mock.patch.object(APP.cooling_center, "kopierplan", return_value=self.KOPIERPLAN), \
                mock.patch.object(APP.cooling_center, "kopieren",
                                  side_effect=cc.Fehler("abgelehnt", code="busy", text="Es läuft schon ein Auftrag.")):
            _win, a = self._fenster("kopieren")
            a["starten"]()
            self.rueckrufe.abarbeiten()
        self.assertEqual("Die Konsole meldet: Es läuft schon ein Auftrag.", self._hinweis(a)[0])
        self.assertFalse(a["lage"]["laeuft"])
        self.assertEqual("normal", str(a["los"].cget("state")))
        self.assertEqual(["disabled", "normal"], [str(k.cget("state")) for k in a["lage"]["knoepfe"]])
        self.assertEqual("", a["balken"].winfo_manager())
        self.danach.assert_not_called()

    def test_loeschen_geht_nur_mit_der_marke_des_plans(self) -> None:
        plan = {"kind": "smp", "name": "Testspiel", "path": PFAD, "size_bytes": 3 * 2 ** 30, "items": [PFAD],
                "can_delete": True, "confirm": "m" * 32}
        stand = mock.Mock(return_value={"state": "done"})
        with mock.patch.object(APP.cooling_center, "loeschplan", return_value=plan), \
                mock.patch.object(APP.cooling_center, "loeschen", return_value={"state": "deleting"}) as start, \
                mock.patch.dict(APP.cooling_center.AUFTRAEGE["loeschen"], {"stand": stand}):
            _win, a = self._fenster("loeschen")
            self.assertEqual("normal", str(a["los"].cget("state")))
            self.assertEqual(self.app._t("library.auftrag_loeschen_warnung"), self._hinweis(a)[0])
            start.assert_not_called()               # das Oeffnen des Fensters loescht nichts
            a["starten"]()
            self.rueckrufe.abarbeiten()
            self.assertEqual((KENNUNG, "m" * 32), start.call_args[0][1:])
            self.assertEqual("", a["stopp"].winfo_manager(), "Ein Loeschen kann die App nicht abbrechen.")
            self._takt()
            self.assertTrue(self._hinweis(a)[0].startswith(self.app._t("library.auftrag_fertig_loeschen")))
            self.danach.assert_called_once_with()

    def test_was_der_plan_nicht_freigibt_wird_nicht_geloescht(self) -> None:
        for plan, erwartet in (({"can_delete": False, "why": "Das Spiel läuft gerade."}, "Das Spiel läuft gerade."),
                               ({"can_delete": True}, self.app._t("library.auftrag_loeschen_nicht"))):
            with self.subTest(plan=plan), mock.patch.object(APP.cooling_center, "loeschplan", return_value=plan), \
                    mock.patch.object(APP.cooling_center, "loeschen") as start:
                win, a = self._fenster("loeschen")
                self.assertEqual("disabled", str(a["los"].cget("state")))
                self.assertEqual(erwartet, self._hinweis(a)[0])
                a["starten"]()
                self.assertEqual([], self.rueckrufe.liste)
                start.assert_not_called()
                win.destroy()

    def test_konvertieren_prueft_vor_dem_start(self) -> None:
        plan = {"ops": ["exfat", "ffpfsc"], "targets": [
            {"mount": "/mnt/ext1", "label": "M.2",
             "homebrew": {"ffpfsc": {"path": "/mnt/ext1/homebrew/T.ffpfsc"}, "exfat": {"path": "/mnt/ext1/homebrew/T.exfat"}}}]}
        with mock.patch.object(APP.cooling_center, "konvertierplan", return_value=plan), \
                mock.patch.object(APP.cooling_center, "konvertieren", return_value={"ok": True}) as start, \
                mock.patch.object(APP.cooling_center, "konvertieren_pruefen") as pruefen:
            _win, a = self._fenster("konvertieren")
            self.assertEqual(cc.KONVERTIER_FORMATE[0], a["format"].get(), "Vorgewaehlt ist das erste Format der App.")
            self.assertEqual(0, a["wahl"].get())
            pruefen.return_value = {"can_start": False, "checks": [{"level": "error", "text": "Zu wenig Platz."}]}
            a["starten"]()
            self.rueckrufe.abarbeiten()
            start.assert_not_called()
            self.assertEqual("Die Konsole meldet: Zu wenig Platz.", self._hinweis(a)[0])
            self.assertEqual("normal", str(a["los"].cget("state")))
            pruefen.return_value = {"can_start": True, "checks": [{"level": "ok", "text": "Platz reicht."}]}
            a["starten"]()
            self.rueckrufe.abarbeiten()
            self.assertEqual((KENNUNG, cc.KONVERTIER_FORMATE[0], "/mnt/ext1", "homebrew"), start.call_args[0][1:])
            self.assertEqual(start.call_args[0][1:], pruefen.call_args[0][1:], "Geprueft wird, was gestartet wird.")

    def test_entpacken_vom_plan_bis_fertig(self) -> None:
        p = bibliothek_app.PALETTE
        plan = {"ok": True, "op": "unpack", "title_id": KENNUNG, "image_type": "pfsc", "destinations": [
            {"path": "/mnt/usb0/homebrew", "drive": "USB 0", "free_bytes": 5 * 2 ** 30, "here": True, "exists": True,
             "target": "/mnt/usb0/homebrew/" + KENNUNG},
            {"path": "/mnt/ext1/etaHEN/games", "drive": "M.2", "free_bytes": 900 * 2 ** 30, "exists": False,
             "target": "/mnt/ext1/etaHEN/games/" + KENNUNG},
            {"path": "/data/homebrew", "drive": "Intern", "exists": True, "target_exists": True,
             "target": "/data/homebrew/" + KENNUNG}]}
        stand = mock.Mock(side_effect=[
            {"state": "transferring", "operation": "unpack", "progress_percent": 40, "total_bytes": 1000,
             "processed_bytes": 400},
            {"state": "completed", "operation": "unpack"}])
        with mock.patch.object(APP.cooling_center, "entpackplan", return_value=plan) as holen, \
                mock.patch.object(APP.cooling_center, "entpacken", return_value={"state": "preparing"}) as start, \
                mock.patch.object(APP.cooling_center, "verschieben") as verschieben, \
                mock.patch.dict(APP.cooling_center.AUFTRAEGE["entpacken"], {"stand": stand}):
            _win, a = self._fenster("entpacken")
            self.assertEqual((HOST, KENNUNG), (holen.call_args[0][0].host, holen.call_args[0][1]))
            self.assertEqual(self.app._t("library.auftrag_los_entpacken"), a["los"].cget("text"))
            knoepfe = a["lage"]["knoepfe"]
            self.assertEqual(["normal", "normal", "disabled"], [str(k.cget("state")) for k in knoepfe],
                             "Der Ordner des Abbilds ist ein Ziel: Der Dump-Ordner entsteht daneben.")
            self.assertIn("/mnt/usb0/homebrew/" + KENNUNG, knoepfe[0].cget("text"),
                          "Die Zeile nennt den Ordner, der entsteht.")
            self.assertIn(self.app._t("library.auftrag_ordner_neu"), knoepfe[1].cget("text"))
            self.assertNotIn(self.app._t("library.auftrag_ordner_neu"), knoepfe[0].cget("text"))
            self.assertIn(self.app._t("library.app.ziel_gibt_es"), knoepfe[2].cget("text"))
            text = self._hinweis(a)[0]
            self.assertIn(self.app._t("library.auftrag_entpacken_hinweis"), text,
                          "Das Abbild bleibt - ShadowMountPlus kann das Spiel danach zweimal sehen.")
            self.assertIn(self.app._t("library.auftrag_entpacken_groesser"), text, "Ein .ffpfsc wird entpackt groesser.")
            self.assertIsNone(a["lage"]["umsteiger"])
            knoepfe[1].invoke()
            a["starten"]()
            self.rueckrufe.abarbeiten()
            self.assertEqual((KENNUNG, "/mnt/ext1/etaHEN/games"), start.call_args[0][1:],
                             "Gesendet wird der Ordner des Plans, nicht der Ordner, der entsteht.")
            verschieben.assert_not_called()
            self.assertEqual("pack", a["stopp"].winfo_manager(), "Entpacken laesst sich abbrechen.")
            self._takt()
            self.assertEqual(40.0, float(a["balken"].cget("value")))
            self._takt()
            text, farbe = self._hinweis(a)
            self.assertTrue(text.startswith(self.app._t("library.auftrag_fertig_entpacken")), text)
            self.assertEqual(p["fg_success"], farbe)
            self.danach.assert_called_once_with()

    def test_ein_unkomprimiertes_abbild_bekommt_den_satz_zur_groesse_nicht(self) -> None:
        plan = {"ok": True, "op": "unpack", "title_id": KENNUNG, "image_type": "exfatfs", "destinations": [
            {"path": "/mnt/ext1/homebrew", "drive": "M.2", "exists": True, "target": "/mnt/ext1/homebrew/" + KENNUNG}]}
        with mock.patch.object(APP.cooling_center, "entpackplan", return_value=plan):
            _win, a = self._fenster("entpacken")
            text = self._hinweis(a)[0]
            self.assertIn(self.app._t("library.auftrag_entpacken_hinweis"), text)
            self.assertNotIn(self.app._t("library.auftrag_entpacken_groesser"), text)

    def test_das_konvertierfenster_bietet_den_wechsel_zum_entpacken_nur_wenn_die_app_es_kann(self) -> None:
        plan = {"ops": ["ffpfsc"], "targets": [
            {"mount": "/mnt/ext1", "label": "M.2", "homebrew": {"ffpfsc": {"path": "/mnt/ext1/homebrew/T.ffpfsc"}}}]}
        with mock.patch.object(APP.cooling_center, "konvertierplan", return_value=plan), \
                mock.patch.object(APP.cooling_center, "konvertieren", return_value={"ok": True}), \
                mock.patch.object(APP.cooling_center, "konvertieren_pruefen") as pruefen:
            _ohne, ohne = self._fenster("konvertieren")
            self.assertIsNone(ohne["lage"]["umsteiger"], "Ohne can_unpack gibt es den Wechsel nicht.")
            win, a = self._fenster("konvertieren", entpackbar=True, plattform="PS5")
            umsteiger = a["lage"]["umsteiger"]
            self.assertEqual(self.app._t("library.auftrag_zu_entpacken"), umsteiger.cget("text"))
            # Waehrend eines Starts ist der Wechsel gesperrt; lehnt die Konsole ab, geht er wieder.
            pruefen.return_value = {"can_start": False, "checks": [{"level": "error", "text": "Zu wenig Platz."}]}
            a["starten"]()
            self.assertEqual("disabled", umsteiger.cget("state"))
            with mock.patch.object(self.app, "_bibliothek_app_auftrag") as neu:
                umsteiger.invoke()
                neu.assert_not_called()
            self.rueckrufe.abarbeiten()
            self.assertEqual("normal", umsteiger.cget("state"))
            with mock.patch.object(self.app, "_bibliothek_app_auftrag") as neu:
                umsteiger.invoke()
            self.assertFalse(win.winfo_exists(), "Das Konvertierfenster geht zu ...")
            self.assertEqual(("entpacken", KENNUNG, "Testspiel", HOST), neu.call_args[0][1:5],
                             "... und das Entpackfenster auf.")
            self.assertEqual((self.danach, "PS5"), (neu.call_args[1]["danach"], neu.call_args[1]["plattform"]))

    def test_beim_nachpruefen_nennt_das_fenster_das_zurueckgelesene(self) -> None:
        # An der Konsole gelesen (23.12.2026): Nach dem Kopieren stand dort "51 % - 323.0 MiB von 323.0 MiB".
        stand = mock.Mock(side_effect=[
            {"state": "copying", "total_bytes": 2 ** 20, "done_bytes": 2 ** 20, "checked_bytes": 2 ** 19}])
        with mock.patch.object(APP.cooling_center, "kopierplan", return_value=self.KOPIERPLAN), \
                mock.patch.object(APP.cooling_center, "kopieren", return_value={"ok": True}), \
                mock.patch.dict(APP.cooling_center.AUFTRAEGE["kopieren"], {"stand": stand}):
            _win, a = self._fenster("kopieren")
            a["starten"]()
            self.rueckrufe.abarbeiten()
            self._takt()
            erste = self._hinweis(a)[0].split("\n")[0]
            self.assertEqual(self.app._t("library.auftrag_prueft", prozent=75, erledigt="512.0 KiB", gesamt="1.0 MiB"),
                             erste)

    def test_dreimal_kein_auftrag_heisst_die_rueckmeldung_ist_weg(self) -> None:
        stand = mock.Mock(return_value={"state": "idle"})
        with mock.patch.object(APP.cooling_center, "kopierplan", return_value=self.KOPIERPLAN), \
                mock.patch.object(APP.cooling_center, "kopieren", return_value={"ok": True}), \
                mock.patch.dict(APP.cooling_center.AUFTRAEGE["kopieren"], {"stand": stand}):
            _win, a = self._fenster("kopieren")
            a["starten"]()
            self.rueckrufe.abarbeiten()
            for _ in range(2):
                self._takt()
                self.assertFalse(a["lage"]["ende"])
            self._takt()
        self.assertTrue(a["lage"]["ende"])
        text, farbe = self._hinweis(a)
        self.assertEqual(self.app._t("library.auftrag_verloren"), text)
        self.assertEqual(bibliothek_app.PALETTE["fg_warning"], farbe)
        self.danach.assert_called_once_with()

    def test_fuenf_fehlgeschlagene_nachfragen_in_folge(self) -> None:
        panne = cc.Fehler("nicht_erreichbar", grund="aus")
        stand = mock.Mock(side_effect=[panne] * 2 + [{"state": "copying", "total_bytes": 10, "done_bytes": 5}]
                          + [panne] * 5)
        with mock.patch.object(APP.cooling_center, "kopierplan", return_value=self.KOPIERPLAN), \
                mock.patch.object(APP.cooling_center, "kopieren", return_value={"ok": True}), \
                mock.patch.dict(APP.cooling_center.AUFTRAEGE["kopieren"], {"stand": stand}):
            _win, a = self._fenster("kopieren")
            a["starten"]()
            self.rueckrufe.abarbeiten()
            for _ in range(7):
                self._takt()
                self.assertFalse(a["lage"]["ende"], "Eine Antwort dazwischen setzt die Zaehlung zurueck.")
            self._takt()
        self.assertTrue(a["lage"]["ende"])
        self.assertIn(self.app._t("library.app.nicht_erreichbar", grund="aus"), self._hinweis(a)[0])

    def test_abbrechen_fragt_die_app_und_schliessen_beendet_nur_das_fenster(self) -> None:
        stand = mock.Mock(side_effect=[{"state": "copying", "total_bytes": 10, "done_bytes": 5},
                                       {"state": "cancelled"}])
        abbrechen = mock.Mock(return_value={"ok": True})
        with mock.patch.object(APP.cooling_center, "kopierplan", return_value=self.KOPIERPLAN), \
                mock.patch.object(APP.cooling_center, "kopieren", return_value={"ok": True}), \
                mock.patch.dict(APP.cooling_center.AUFTRAEGE["kopieren"], {"stand": stand, "abbrechen": abbrechen}):
            win, a = self._fenster("kopieren")
            a["starten"]()
            self.rueckrufe.abarbeiten()
            self._takt()
            a["stoppen"]()
            self.assertEqual("disabled", str(a["stopp"].cget("state")))
            self.rueckrufe.abarbeiten()
            self.assertEqual(HOST, abbrechen.call_args[0][0].host)
            self._takt()
            self.assertTrue(self._hinweis(a)[0].startswith(self.app._t("library.auftrag_abgebrochen")))
            # Ein zweites Fenster: Schliessen mitten im Auftrag fragt die App nicht - der Auftrag laeuft dort weiter.
            abbrechen.reset_mock()
            stand.side_effect = [{"state": "copying", "total_bytes": 10, "done_bytes": 5}]
            win2, b = self._fenster("kopieren")
            b["starten"]()
            self.rueckrufe.abarbeiten()
            b["schliessen"]()
            self.assertTrue(b["lage"]["ende"])
            self.assertFalse(win2.winfo_exists())
            abbrechen.assert_not_called()
        win.destroy()


if __name__ == "__main__":
    unittest.main(verbosity=2)
