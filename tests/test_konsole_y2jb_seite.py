# -*- coding: utf-8 -*-
""""12. Y2JB Updater" als Seite rechts in der Ansicht KONSOLE (18.10.2026, Nutzerwunsch).

Ins Netz geht kein Test: ``werkzeug_updates.Netz`` ist durch ``FakeNetz`` aus
``test_werkzeug_updates`` ersetzt - die echte Freigaben-Liste wurde von Hand am
laufenden Programm gegen GitHub geprueft (18.10.2026, beide Dateien je Freigabe
gefunden, Pruefsumme der kleinen ``y2jb_update.zip`` byte-genau bestaetigt).

Bewacht wird hier vor allem der Fund vom selben Tag: ``_releases_laden`` rief
``werkzeug_updates.adresse_der_quelle()`` auf, baute daraus schon die fertige
Adresse - und reichte **die** an ``Netz.abfragen()`` weiter, das intern
nochmals ``adresse_der_quelle()`` aufruft (es erwartet die rohe
"Besitzer/Repo"-Kennung). Das Ergebnis war eine doppelt verschachtelte Adresse
und immer 404 - nur am echten GitHub bemerkt, keine Ausnahme, kein Testfehler
(``FakeNetz`` haette dasselbe gezeigt, waere es benutzt worden - seitdem ist es
das).
"""
from __future__ import annotations

import http.client
import json
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

PROJEKT = Path(__file__).resolve().parent.parent
if str(PROJEKT) not in sys.path:
    sys.path.insert(0, str(PROJEKT))

import pruefumgebung                                        # noqa: E402
pruefumgebung.umlenken("konsole_y2jb_seite")

import PS5ImageConverter_Pro_FINAL_revised as APP           # noqa: E402
from ps5_validator.utils import werkzeug_updates as wu      # noqa: E402
from ps5_validator.utils import y2jb_updater as yu          # noqa: E402
from test_werkzeug_updates import FakeNetz, github_roh      # noqa: E402

try:
    import tkinter as tk
    from tkinter import ttk
    _WURZEL = tk._default_root or tk.Tk()
    _WURZEL.withdraw()
    _TK_DA = True
except Exception:  # noqa: BLE001
    _WURZEL = None
    _TK_DA = False

KLASSE = APP.PS5ConverterGUI
#: Zwei Freigaben, je mit download0.dat UND y2jb_update.zip - wie am echten Repo (18.10.2026).
_FREIGABEN = [
    ("v1.0.2-254c85f", False, "2026-10-14", ["download0.dat", "y2jb_update.zip"]),
    ("v1.0.1-0866fb4", False, "2026-10-13", ["download0.dat", "y2jb_update.zip"]),
    ("v1.0.0-dev-fb17d16", True, "2026-10-08", ["download0.dat", "y2jb_update.zip"]),
]


class _NetzOhneKontingent(FakeNetz):
    """Die Schnittstelle antwortet mit ``status``, die Webseite mit ``webseite`` (Antwort oder Ausnahme)."""

    def __init__(self, webseite, status: int = 429, zuruecksetzen: int = 0, text: str = "") -> None:
        super().__init__(releases={}, ausfaelle={yu.QUELLE: wu.Antwort(status, text, "", zuruecksetzen)})
        self.webseite = webseite
        self.webseite_gefragt: list[str] = []

    def webseite_abfragen(self, quelle: str) -> "wu.Antwort":
        self.webseite_gefragt.append(quelle)
        if isinstance(self.webseite, BaseException):
            raise self.webseite
        return self.webseite


def _rollbares_canvas(widget):
    if isinstance(widget, tk.Canvas) and str(widget.cget("yscrollcommand")):
        return widget
    for kind in widget.winfo_children():
        treffer = _rollbares_canvas(kind)
        if treffer is not None:
            return treffer
    return None


def _suchen(widget, art):
    treffer = []
    for kind in widget.winfo_children():
        if isinstance(kind, art):
            treffer.append(kind)
        treffer.extend(_suchen(kind, art))
    return treffer


def _warten(bedingung, grenze: float = 20.0) -> bool:
    """Eine echte Hauptschleife - ``update()`` allein liefert .after()-Rueckrufe aus
    Arbeitsfaeden nicht zuverlaessig aus (siehe test_webkit_seite.py)."""
    ende = time.monotonic() + grenze

    def _takt() -> None:
        if bedingung() or time.monotonic() > ende:
            _WURZEL.quit()
        else:
            _WURZEL.after(20, _takt)

    _WURZEL.after(0, _takt)
    _WURZEL.mainloop()
    # Verbleibende _takt-Rueckrufe aus der Queue abarbeiten, damit ihr
    # quit() nicht die mainloop() des naechsten Tests sofort beendet.
    try:
        _WURZEL.update()
    except Exception:
        pass
    return bool(bedingung())


@unittest.skipUnless(_TK_DA, "ohne Anzeige keine Seite")
class SeiteTests(unittest.TestCase):

    @classmethod
    def setUpClass(cls) -> None:
        cls.app = KLASSE(_WURZEL)
        cls.app._current_language = "de"
        cls.app._ansicht_beschriften()

    def setUp(self) -> None:
        self.app._ansicht_setzen("konsole")
        self.app._konsole_seite_setzen("y2jbupdater")
        _WURZEL.update()
        self.seite = self.app._konsole_y2jb
        self.ordner = tempfile.mkdtemp(prefix="y2jb_seite_")
        self.addCleanup(lambda: APP._rmtree_force(self.ordner, ignore_errors=True))
        self.addCleanup(lambda: self.app._konsole_seite_setzen("uebersicht"))

    def _knopf(self, text: str, index: int = 0):
        treffer = [k for k in _suchen(self.seite, APP.RoundedButton) if str(k.cget("text")) == text]
        return treffer[index]

    def test_die_seite_hat_vier_comboboxen_und_keinen_rollbereich(self) -> None:
        """Seit 12.11.2026 (Nutzerwunsch): alles auf einer Seite, ohne Rollbalken."""
        self.assertIsNone(_rollbares_canvas(self.seite), "Die Seite soll nicht mehr rollen muessen.")
        # Fassung (download0.dat), Titel-ID, Fassung (y2jb_update.zip), USB-Ziel.
        boxen = _suchen(self.seite, ttk.Combobox)
        self.assertEqual(4, len(boxen))

    def test_zwei_karten_nebeneinander_und_alles_im_sichtbaren_bereich(self) -> None:
        _WURZEL.update_idletasks()
        karten = [k for k in _suchen(self.seite, tk.Frame) if k.winfo_manager() == "grid"
                  and k.winfo_parent() == str(self.seite.winfo_children()[-1])]
        self.assertEqual(2, len(karten), "links download0.dat, rechts der Autoloader")
        self.assertEqual(karten[0].winfo_y(), karten[1].winfo_y(), "beide Karten stehen nebeneinander")
        self.assertEqual(karten[0].winfo_height(), karten[1].winfo_height(), "beide Karten gleich hoch")
        self.assertLessEqual(self.seite.winfo_reqheight(), self.seite.winfo_height() + 2,
                             "die Seite fordert nicht mehr Hoehe an, als sie hat")

    def test_hinweise_in_den_karten_haben_die_farbe_der_karte(self) -> None:
        """Kein dunkler Streifen im Kasten: Hinweise und Beschriftungen nehmen den Grund der Karte."""
        karte = self.app._COLORS["bg_card"]
        falsch = []
        for etikett in _suchen(self.seite, tk.Label):
            text = str(etikett.cget("text"))
            if text.startswith(("Die Titel-ID der YouTube-App", "y2jb_update.zip aktualisiert", "1  Datei", "2  Ziel")):
                if str(etikett.cget("bg")) != karte:
                    falsch.append(text[:30])
        self.assertEqual([], falsch)

    def test_die_adresse_der_ps5_steht_nur_einmal_auf_der_seite(self) -> None:
        felder = [k for k in _suchen(self.seite, ttk.Entry)
                  if not isinstance(k, ttk.Combobox) and str(k.cget("state")) != "readonly"]
        self.assertEqual(1, len(felder), "ein Adressfeld fuer beide Karten")

    def test_die_statuszeilen_beginnen_mit_noch_keine_datei(self) -> None:
        text = self.app._t("y2jbupdater.status_keine_datei")
        zeilen = [k for k in _suchen(self.seite, tk.Label) if str(k.cget("text")) == text]
        self.assertEqual(2, len(zeilen))

    def test_texte_in_allen_sprachen(self) -> None:
        from ps5_validator.utils.i18n import STRINGS
        for schluessel in ("y2jbupdater.card_download0", "y2jbupdater.step_datei",
                           "y2jbupdater.step_ziel", "y2jbupdater.status_keine_datei"):
            for sprache in ("de", "en", "es", "it", "fr"):
                self.assertTrue(STRINGS[schluessel][sprache], (schluessel, sprache))

    def test_knoepfe_elf_und_zwoelf_fuehren_zur_seite_bzw_zum_fenster(self) -> None:
        self.assertIn(("konsole.btn_y2jbupdater", "y2jbupdater"), KLASSE._KONSOLE_KNOEPFE)
        self.assertIn(("konsole.btn_assetpack", "assetpack"), KLASSE._KONSOLE_KNOEPFE)
        self.assertEqual("_show_asset_pack_werkzeug", KLASSE._KONSOLE_FENSTER.get("assetpack"))
        self.assertEqual("_konsole_y2jb_zeigen", KLASSE._KONSOLE_SEITEN.get("y2jbupdater"))

    def _fassungsboxen(self) -> list:
        """Die Klapplisten mit gefuellter Fassungsliste (3 Eintraege), in Reihenfolge der Karten."""
        return [b for b in _suchen(self.seite, ttk.Combobox)
                if str(b.cget("state")) == "readonly" and len(b.cget("values")) == 3]

    def test_jede_karte_hat_ihren_eigenen_fassungen_laden_knopf(self) -> None:
        """Seit 12.11.2026 (Nutzerwunsch): kein gemeinsamer Knopf in der Leiste mehr, je Karte einer."""
        knoepfe = [k for k in _suchen(self.seite, APP.RoundedButton) if str(k.cget("text")) == "Fassungen laden"]
        self.assertEqual(2, len(knoepfe))
        karten = {self.app.root.nametowidget(k.winfo_parent()).winfo_parent() for k in knoepfe}
        self.assertEqual(2, len(karten), "die beiden Knoepfe stehen in verschiedenen Karten")

    def test_fassungen_laden_fuellt_nur_die_liste_der_eigenen_karte(self) -> None:
        """Regressionstest: adresse_der_quelle() darf hier nicht zweimal angewandt werden."""
        netz = FakeNetz(releases={yu.QUELLE: _FREIGABEN})
        with mock.patch.object(wu, "Netz", lambda: netz), \
                mock.patch.object(self.app, "_updates_payload_ordner", return_value=self.ordner):
            links = self._knopf("Fassungen laden", 0)
            links._command()
            self.assertTrue(_warten(lambda: str(links.cget("state")) == "normal"),
                            "Der Knopf blieb gesperrt - der Hintergrundfaden ist nie fertig geworden.")
            self.assertEqual(1, len(self._fassungsboxen()), "nur die Liste der linken Karte ist gefuellt")
            self.assertEqual([(yu.QUELLE, "")], netz.gefragt, "Netz.abfragen() bekam nicht die rohe Quelle.")
            rechts = self._knopf("Fassungen laden", 1)
            rechts._command()
            self.assertTrue(_warten(lambda: str(rechts.cget("state")) == "normal"))
        # Alle 3 Freigaben haben beide Dateien, Vorabfassungen zaehlen mit (y2jb_updater.angebote laesst
        # nur Entwuerfe heraus) - also 3 Eintraege in beiden Fassungslisten.
        self.assertEqual(2, len(self._fassungsboxen()), "Beide Fassungslisten (download0.dat, y2jb_update.zip) "
                                                         "sollten 3 Eintraege haben.")
        melde = {k.cget("text") for k in _suchen(self.seite, tk.Label)}
        self.assertIn(self.app._t("y2jbupdater.status_releases_ok", anzahl=3), melde)
        self.assertIn(self.app._t("y2jbupdater.status_releases_ok_zip", anzahl=3), melde)

    def _laden_mit(self, netz, index: int = 0) -> set:
        with mock.patch.object(wu, "Netz", lambda: netz), \
                mock.patch.object(self.app, "_updates_payload_ordner", return_value=self.ordner):
            knopf = self._knopf("Fassungen laden", index)
            knopf._command()
            self.assertTrue(_warten(lambda: str(knopf.cget("state")) == "normal"))
        return {k.cget("text") for k in _suchen(self.seite, tk.Label)}

    def test_leeres_kontingent_die_liste_kommt_von_der_webseite(self) -> None:
        """26.12.2026 (Nutzermeldung): Nach einer Pruefung im Fenster "Updates" stand hier nur "Netzfehler (429)"."""
        netz = _NetzOhneKontingent(webseite=wu.Antwort(200, json.dumps(github_roh(yu.QUELLE, _FREIGABEN))))
        for index, schluessel in ((0, "y2jbupdater.status_releases_ok"), (1, "y2jbupdater.status_releases_ok_zip")):
            self.assertIn(self.app._t(schluessel, anzahl=3), self._laden_mit(netz, index))
        self.assertEqual([yu.QUELLE] * 2, netz.webseite_gefragt)

    def test_scheitert_auch_die_webseite_nennt_die_zeile_die_uhrzeit(self) -> None:
        texte = self._laden_mit(_NetzOhneKontingent(webseite=OSError("weg"), zuruecksetzen=1798315000))
        erwartet = self.app._t("updates.meldung_limit_bis", zeit=time.strftime("%H:%M", time.localtime(1798315000)))
        self.assertTrue(any(erwartet in str(t) for t in texte), texte)
        self.assertFalse(any("(429)" in str(t) for t in texte), "Eine nackte Fehlernummer hilft niemandem")
        for fehler in (OSError("weg"), ValueError("umgebaut"), http.client.IncompleteRead(b"")):    # letzteres ist kein OSError
            texte = self._laden_mit(_NetzOhneKontingent(webseite=fehler))
            self.assertTrue(any(self.app._t("updates.meldung_limit") in str(t) for t in texte), (fehler, texte))

    def test_ein_anderer_fehler_nennt_weiter_seine_nummer(self) -> None:
        texte = self._laden_mit(_NetzOhneKontingent(status=503, webseite=OSError("weg")))
        self.assertTrue(any(self.app._t("y2jbupdater.status_netzfehler", code=503) in str(t) for t in texte), texte)

    def test_ohne_ablehnung_wird_die_webseite_nicht_gefragt(self) -> None:
        netz = _NetzOhneKontingent(webseite=OSError("weg"), status=200, text=json.dumps(github_roh(yu.QUELLE, _FREIGABEN)))
        self.assertIn(self.app._t("y2jbupdater.status_releases_ok", anzahl=3), self._laden_mit(netz))
        self.assertEqual([], netz.webseite_gefragt)

    def test_texte_der_statuszeilen_in_allen_sprachen(self) -> None:
        from ps5_validator.utils.i18n import STRINGS
        for schluessel in ("y2jbupdater.status_releases_ok_zip", "y2jbupdater.status_releases_none_zip"):
            for sprache in ("de", "en", "es", "it", "fr"):
                self.assertTrue(STRINGS[schluessel][sprache], (schluessel, sprache))

    def test_herunterladen_legt_die_echte_datei_mit_passender_pruefsumme_ab(self) -> None:
        netz = FakeNetz(releases={yu.QUELLE: _FREIGABEN})
        with mock.patch.object(wu, "Netz", lambda: netz), \
                mock.patch.object(self.app, "_updates_payload_ordner", return_value=self.ordner), \
                mock.patch.object(self.app, "_get_runtime_temp_dir", return_value=self.ordner):
            laden_knopf = self._knopf("Fassungen laden", 0)    # linke Karte: download0.dat
            laden_knopf._command()
            self.assertTrue(_warten(lambda: str(laden_knopf.cget("state")) == "normal"))

            dl_knopf = self._knopf("Herunterladen", 0)         # Karte 1: download0.dat
            dl_knopf._command()
            self.assertTrue(_warten(lambda: str(dl_knopf.cget("state")) == "normal"))
            # Regressionstest (19.10.2026): Der Download-Hintergrundfaden rief am Ende
            # ``release_laden_knopf.configure({"state": "normal"})`` auf - ein Diktat als
            # erstes Argument statt eines Schluesselworts. RoundedButton.configure() nimmt
            # aber nur Schluesselworte, nicht einen einzelnen positionsgebundenen Diktat-Wert
            # (anders als ttk-Widgets). Das flog nur als unbehandelte Ausnahme im Tk-Ereignis
            # auf - "Fassungen laden" blieb gesperrt, ohne dass ein Test das bisher bemerkte.
            self.assertTrue(_warten(lambda: str(laden_knopf.cget("state")) == "normal"),
                            "„Fassungen laden“ blieb nach dem Download gesperrt.")

        eintraege = [p for p in Path(self.ordner).rglob("download0_*.dat")]
        self.assertEqual(1, len(eintraege), "Es sollte genau eine heruntergeladene download0.dat liegen.")
        self.assertTrue(eintraege[0].stat().st_size > 0)

    def test_update_zip_herunterladen_nutzt_den_anderen_anhang(self) -> None:
        netz = FakeNetz(releases={yu.QUELLE: _FREIGABEN})
        with mock.patch.object(wu, "Netz", lambda: netz), \
                mock.patch.object(self.app, "_updates_payload_ordner", return_value=self.ordner), \
                mock.patch.object(self.app, "_get_runtime_temp_dir", return_value=self.ordner):
            laden_knopf = self._knopf("Fassungen laden", 1)    # rechte Karte: y2jb_update.zip
            laden_knopf._command()
            self.assertTrue(_warten(lambda: str(laden_knopf.cget("state")) == "normal"))

            dl_knopf = self._knopf("Herunterladen", 1)         # Karte 3: y2jb_update.zip
            dl_knopf._command()
            self.assertTrue(_warten(lambda: str(dl_knopf.cget("state")) == "normal"))

        eintraege = [p for p in Path(self.ordner).rglob("y2jb_update_*.zip")]
        self.assertEqual(1, len(eintraege), "Es sollte genau eine heruntergeladene y2jb_update.zip liegen.")


    def test_hochladen_verbindet_ueber_den_eben_geprueften_port(self) -> None:
        """Vor-Release-Pruefung 14.12.2026, Test seit 15.12.2026: ``_konsole_ftp_bereit`` prueft den Port aus den Einstellungen,
        danach verbanden beide Karten ohne Port - ``_ampr_ftp_connect`` probierte die uebliche Portliste und haette ftpsrv dabei
        womoeglich erst gestartet. Gemessen am Aufruf, ohne Netz: Die Verbindung scheitert absichtlich."""
        datei = Path(self.ordner, "download0.dat")
        datei.write_bytes(b"x" * 16)
        felder = [e for e in _suchen(self.seite, ttk.Entry)
                  if type(e) is ttk.Entry and str(e.cget("state")) == "readonly" and str(e.cget("textvariable"))]
        self.assertEqual(2, len(felder), "je Karte ein Feld fuer die Datei")
        ip_var = self.app._konsole_ip_var()
        alte_ip = ip_var.get()
        self.addCleanup(ip_var.set, alte_ip)
        ip_var.set("192.0.2.7")
        for index, (feld, knopf) in enumerate(zip(felder, ("y2jbupdater.btn_upload", "y2jbupdater.btn_upload_autoloader"))):
            with self.subTest(karte=index), \
                    mock.patch.object(self.app, "_konsole_ftp_bereit", return_value=True), \
                    mock.patch.object(self.app, "_ps5_ftp_port", return_value=2999), \
                    mock.patch.object(self.app, "_ampr_ftp_connect", side_effect=OSError("absichtlich keine Verbindung")) as verbinden:
                _WURZEL.setvar(str(feld.cget("textvariable")), str(datei))
                self._knopf(self.app._t(knopf))._command()
                self.assertTrue(_warten(lambda: verbinden.called), "das Hochladen verbindet")
                self.assertEqual(("192.0.2.7", 2999), verbinden.call_args.args)
                fehler = self.app._t("y2jbupdater.status_upload_failed", fehler="").strip()
                self.assertTrue(_warten(lambda: any(fehler in str(l.cget("text")) for l in _suchen(self.seite, tk.Label))),
                                "der Lauf ist zu Ende, bevor die Attrappen gehen")


if __name__ == "__main__":
    unittest.main()
