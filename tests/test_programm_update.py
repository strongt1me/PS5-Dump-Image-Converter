# -*- coding: utf-8 -*-
"""Hinweis auf eine neuere Fassung dieses Programms auf GitHub, Download erst nach "Ja" (Nutzerwunsch 05.12.2026).

Mit dem Nutzer entschieden: gemeint sind die Freigaben dieses Programms, gefragt wird bei jedem Programmstart (in den
Einstellungen abschaltbar; bis v2.0.8 hoechstens einmal am Tag - siehe ``test_keine_tagesgrenze_mehr``). Bewacht wird hier:

* das reine Modul ``programm_update`` (Fassungen vergleichen, Antwort von GitHub lesen, passenden Anhang waehlen, laden ueber
  ``.part`` mit Groesse und SHA-256 laut GitHub, nie das laufende Programm, nie eine fremde Adresse),
* der Ablauf im Hauptmodul mit Attrappen statt Netz: ohne Netz beim Start still, Zeile im Protokoll bei einer neueren Fassung,
  Rueckfrage, "Nein" wird gemerkt, geladen wird nur nach "Ja",
* der Aufruf steht in ``main()`` und nie im Konstruktor, der Abschnitt in den Einstellungen und das Ladefenster (Tk).
"""
from __future__ import annotations

import datetime
import hashlib
import io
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

import pruefumgebung                                        # noqa: E402
pruefumgebung.umlenken("progupd")

import PS5ImageConverter_Pro_FINAL_revised as APP           # noqa: E402
from ps5_validator.utils import programm_update as pu       # noqa: E402
from ps5_validator.utils.i18n import STRINGS                # noqa: E402

G = APP.PS5ConverterGUI
QUELLE = (PROJEKT / "PS5ImageConverter_Pro_FINAL_revised.py").read_text(encoding="utf-8")
SPRACHEN = ("de", "en", "es", "it", "fr")


def _naechste(fassung: str, schritt: int = 1) -> str:
    """``v2.0.5`` -> ``v2.0.6``: eine Fassung, die sicher neuer ist als die des Programms."""
    teile = list(pu.fassung_teile(fassung))
    teile[-1] += schritt
    return "v" + ".".join(str(t) for t in teile)


NEU = _naechste(APP.APP_VERSION)
INHALT = b"neue Fassung " * 1000
#: Bis v2.0.8 schrieb der Start hierhin die Zeit der letzten Antwort ("einmal am Tag") - heute weder gelesen noch geschrieben.
ALT_ZULETZT = "programm_update_zuletzt"


def _freigabe_json(fassung: str = NEU, *, inhalt: bytes = INHALT, digest: bool = True, draft: bool = False,
                   prerelease: bool = False, extra: tuple = ()) -> bytes:
    """Eine Antwort wie die von ``releases/latest``: vier Anhaenge (Windows, Linux, macOS arm64/x86_64) mit Digest."""
    summe = hashlib.sha256(inhalt).hexdigest()
    anhaenge = []
    for endung in pu.ENDUNGEN.values():
        name = "%s%s%s" % (pu.NAME_ANFANG, fassung, endung)
        eintrag = {"name": name, "size": len(inhalt), "browser_download_url": pu.ANHANG_ANFANG + fassung + "/" + name}
        if digest:
            eintrag["digest"] = "sha256:" + summe
        anhaenge.append(eintrag)
    return json.dumps({"tag_name": fassung, "name": "PS5 Dump & Image Converter " + fassung, "draft": draft,
                       "prerelease": prerelease, "html_url": "https://github.com/%s/releases/tag/%s" % (pu.PROJEKT, fassung),
                       "published_at": "2026-12-06T10:00:00Z", "assets": anhaenge + list(extra)}).encode("utf-8")


class _Antwort:
    """Vertritt die Antwort von ``urlopen``: liest in Bloecken, ist ein Kontextmanager."""

    def __init__(self, daten: bytes, pause: float = 0.0, halt: "threading.Event | None" = None) -> None:
        self._io = io.BytesIO(daten)
        self._pause = pause
        # ``halt``: nach dem ersten Block warten, bis der Test es setzt - ein Abbruch-Klick kommt so sicher mitten im
        # Download an. Mit Pausen allein war der Download (40 x 0,02 s) oft schon fertig, bevor der erste Takt der
        # Oberflaeche lief (Gesamtpruefung 08.12.2026: 2 von 3 Laeufen rot).
        self._halt = halt
        self._bloecke = 0

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def read(self, n: int = -1) -> bytes:
        if self._pause:
            time.sleep(self._pause)
        if self._halt is not None and self._bloecke == 1:
            self._halt.wait(10)
        self._bloecke += 1
        return self._io.read(n)


def _anhang(inhalt: bytes = INHALT, *, name: str = "", sha: "str | None" = None, groesse: "int | None" = None) -> pu.Anhang:
    name = name or "%s%s.exe" % (pu.NAME_ANFANG, NEU)
    return pu.Anhang(name=name, adresse=pu.ANHANG_ANFANG + NEU + "/" + name,
                     groesse=len(inhalt) if groesse is None else groesse,
                     sha256=hashlib.sha256(inhalt).hexdigest() if sha is None else sha)


# --------------------------------------------------------------------------------------------------------------------------------
# Das reine Modul
# --------------------------------------------------------------------------------------------------------------------------------

class FassungTests(unittest.TestCase):
    def test_zahlenweise_verglichen(self) -> None:
        self.assertEqual((2, 0, 5), pu.fassung_teile("v2.0.5"))
        self.assertTrue(pu.ist_neuer("v2.0.10", "v2.0.9"), "nicht als Text: 10 ist mehr als 9")
        self.assertTrue(pu.ist_neuer("v2.1.0", "v2.0.99"))
        self.assertFalse(pu.ist_neuer("v2.0.5", "v2.0.5"))
        self.assertFalse(pu.ist_neuer("v2.0.4", "v2.0.5"))

    def test_ohne_lesbare_fassung_nie_neuer(self) -> None:
        for fassung, eigene in (("", "v2.0.5"), ("v2.0.6", ""), ("latest", "v2.0.5"), ("v9" * 3, "kaputt")):
            with self.subTest(fassung=fassung, eigene=eigene):
                self.assertFalse(pu.ist_neuer(fassung, eigene))

    def test_sehr_lange_ziffernfolgen_werfen_nicht(self) -> None:
        self.assertEqual((), pu.fassung_teile("v" + "9" * 400 + ".1"))

    def test_die_eigene_fassung_ist_lesbar(self) -> None:
        self.assertTrue(pu.fassung_teile(APP.APP_VERSION), "sonst gaebe es nie einen Hinweis")
        self.assertTrue(pu.ist_neuer(NEU, APP.APP_VERSION))

    def test_keine_tagesgrenze_mehr(self) -> None:
        # Anwendermeldungen 12.12. und 19.12.2026 ("v2.0.7 hat v2.0.8 nicht automatisch gefunden, ueber Manuell suchen schon"):
        # Mit "einmal am Tag" - erst 24 Stunden seit der letzten Antwort, dann erster Start des Kalendertags - meldete der Start
        # eine Freigabe, die nach der letzten Suche erschien, erst am naechsten Tag. Jetzt fragt jeder Start; die Regel und ihr
        # Zeitstempel sind weg, damit sie niemand still wieder einbaut.
        self.assertFalse(hasattr(pu, "faellig"))
        self.assertFalse(hasattr(pu, "ZULETZT"))
        self.assertNotIn("auto_faellig", Path(pu.__file__).read_text(encoding="utf-8"))


class FreigabeLesenTests(unittest.TestCase):
    def test_eine_freigabe_mit_vier_anhaengen(self) -> None:
        freigabe = pu.freigabe_lesen(_freigabe_json())
        self.assertEqual(NEU, freigabe.fassung)
        self.assertEqual("2026-12-06", freigabe.datum)
        self.assertTrue(freigabe.seite.startswith("https://github.com/%s/" % pu.PROJEKT))
        self.assertEqual(4, len(freigabe.anhaenge))
        self.assertTrue(all(a.sha256 == hashlib.sha256(INHALT).hexdigest() for a in freigabe.anhaenge))

    def test_entwurf_vorabfassung_und_unbrauchbares_gelten_nicht(self) -> None:
        for roh in (_freigabe_json(draft=True), _freigabe_json(prerelease=True), b"", b"[]", b"{kaputt",
                    json.dumps({"tag_name": "latest"}).encode(), "ÿ".encode("latin-1")):
            with self.subTest(roh=roh[:40]):
                self.assertIsNone(pu.freigabe_lesen(roh))

    def test_fremde_adressen_und_unsichere_namen_fallen_weg(self) -> None:
        fremd = ({"name": pu.NAME_ANFANG + NEU + ".exe", "size": 5, "digest": "sha256:" + "a" * 64,
                  "browser_download_url": "https://boese.invalid/" + NEU + ".exe"},
                 {"name": "../" + pu.NAME_ANFANG + NEU + ".exe", "size": 5, "digest": "sha256:" + "a" * 64,
                  "browser_download_url": pu.ANHANG_ANFANG + NEU + "/x.exe"},
                 {"name": "..", "browser_download_url": pu.ANHANG_ANFANG + NEU + "/.."}, "kein dict", None)
        freigabe = pu.freigabe_lesen(_freigabe_json(extra=fremd))
        self.assertEqual(4, len(freigabe.anhaenge), [a.name for a in freigabe.anhaenge])
        self.assertTrue(all(a.adresse.startswith(pu.ANHANG_ANFANG) for a in freigabe.anhaenge))

    def test_eine_fremde_seite_wird_durch_die_eigene_ersetzt(self) -> None:
        daten = json.loads(_freigabe_json())
        daten["html_url"] = "https://boese.invalid/phish"
        self.assertEqual("https://github.com/%s/releases" % pu.PROJEKT, pu.freigabe_lesen(json.dumps(daten)).seite)

    def test_ein_kaputter_digest_zaehlt_als_keiner(self) -> None:
        daten = json.loads(_freigabe_json())
        daten["assets"][0]["digest"] = "sha256:zzz"
        daten["assets"][1]["digest"] = "md5:" + "a" * 32
        freigabe = pu.freigabe_lesen(json.dumps(daten))
        self.assertEqual("", freigabe.anhaenge[0].sha256)
        self.assertEqual("", freigabe.anhaenge[1].sha256)

    def test_assets_ohne_liste_und_tiefe_verschachtelung(self) -> None:
        """Gesamtpruefung 08.12.2026: ``assets`` als Zahl/Wahrheitswert warf TypeError, tiefes JSON RecursionError."""
        for anhaenge in (5, True, {"name": "x"}, "text"):
            with self.subTest(assets=anhaenge):
                daten = json.loads(_freigabe_json())
                daten["assets"] = anhaenge
                freigabe = pu.freigabe_lesen(json.dumps(daten))
                self.assertIsNotNone(freigabe)
                self.assertEqual((), freigabe.anhaenge)
        self.assertIsNone(pu.freigabe_lesen(b"[" * 100000 + b"]" * 100000))


class PlattformTests(unittest.TestCase):
    def test_systeme(self) -> None:
        for system, maschine, erwartet in (("win32", "AMD64", "windows"), ("win32", "ARM64", "windows"),
                                           ("linux", "x86_64", "linux_x86_64"), ("linux", "aarch64", ""),
                                           ("darwin", "arm64", "macos_arm64"), ("darwin", "x86_64", "macos_x86_64"),
                                           ("freebsd13", "amd64", "")):
            with self.subTest(system=system, maschine=maschine):
                self.assertEqual(erwartet, pu.plattform(system, maschine))

    def test_der_anhang_je_system(self) -> None:
        freigabe = pu.freigabe_lesen(_freigabe_json())
        for schluessel, endung in pu.ENDUNGEN.items():
            with self.subTest(schluessel=schluessel):
                self.assertTrue(pu.anhang_fuer(freigabe, schluessel).name.endswith(endung))
        self.assertIsNone(pu.anhang_fuer(freigabe, ""))
        self.assertIsNone(pu.anhang_fuer(pu.Freigabe(fassung=NEU), "windows"))

    def test_der_download_ordner(self) -> None:
        heim = tempfile.mkdtemp(prefix="progupd_heim_")
        self.addCleanup(shutil.rmtree, heim, True)
        self.assertEqual(heim, pu.download_ordner(heim), "ohne Downloads das Heimverzeichnis")
        os.mkdir(os.path.join(heim, "Downloads"))
        self.assertEqual(os.path.join(heim, "Downloads"), pu.download_ordner(heim))


class LadenTests(unittest.TestCase):
    def setUp(self) -> None:
        self.ordner = tempfile.mkdtemp(prefix="progupd_laden_")
        self.addCleanup(shutil.rmtree, self.ordner, True)
        self.ziel = os.path.join(self.ordner, "PS5_Dump_Image_Converter_%s.exe" % NEU)

    def _reste(self) -> list:
        return sorted(os.listdir(self.ordner))

    def test_geladen_und_geprueft(self) -> None:
        stand: list = []
        self.assertEqual(self.ziel, pu.laden(_anhang(), self.ziel, lambda a: _Antwort(INHALT),
                                             fortschritt=lambda g, s: stand.append((g, s))))
        self.assertEqual(INHALT, Path(self.ziel).read_bytes())
        self.assertEqual([os.path.basename(self.ziel)], self._reste(), "keine Teildatei bleibt liegen")
        self.assertEqual((len(INHALT), len(INHALT)), stand[-1])
        self.assertEqual("", pu.datei_pruefen(self.ziel, _anhang()))

    def test_eine_falsche_summe_hinterlaesst_nichts(self) -> None:
        with self.assertRaises(pu.LadeFehler) as fehler:
            pu.laden(_anhang(), self.ziel, lambda a: _Antwort(b"x" * len(INHALT)))
        self.assertIn("SHA-256", str(fehler.exception))
        self.assertEqual([], self._reste())

    def test_unvollstaendig_oder_zu_viel(self) -> None:
        for daten in (INHALT[:-1], INHALT + b"!"):
            with self.subTest(laenge=len(daten)):
                with self.assertRaises(pu.LadeFehler):
                    pu.laden(_anhang(), self.ziel, lambda a, d=daten: _Antwort(d))
                self.assertEqual([], self._reste())

    def test_ohne_pruefsumme_oder_zu_gross_wird_gar_nicht_gefragt(self) -> None:
        geoeffnet: list = []
        for anhang in (_anhang(sha=""), _anhang(groesse=pu.GROESSE_GRENZE + 1)):
            with self.subTest(anhang=anhang):
                with self.assertRaises(pu.LadeFehler):
                    pu.laden(anhang, self.ziel, lambda a: geoeffnet.append(a) or _Antwort(INHALT))
        self.assertEqual([], geoeffnet)
        self.assertEqual([], self._reste())

    def test_das_laufende_programm_wird_nie_ueberschrieben(self) -> None:
        Path(self.ziel).write_bytes(b"altes Programm")
        with self.assertRaises(pu.LadeFehler):
            pu.laden(_anhang(), self.ziel, lambda a: _Antwort(INHALT), laufend=self.ziel)
        self.assertEqual(b"altes Programm", Path(self.ziel).read_bytes())

    def test_abbruch_nimmt_die_teildatei_weg(self) -> None:
        bloecke: list = []
        with self.assertRaises(pu.Abgebrochen):
            pu.laden(_anhang(b"y" * (3 * pu.BLOCK)), self.ziel, lambda a: _Antwort(b"y" * (3 * pu.BLOCK)),
                     fortschritt=lambda g, s: bloecke.append(g), abbruch=lambda: len(bloecke) >= 1)
        self.assertEqual([pu.BLOCK], bloecke, "nach dem ersten Block war Schluss")
        self.assertEqual([], self._reste())

    def test_ein_netzfehler_nimmt_die_teildatei_weg(self) -> None:
        class _Reisst(_Antwort):
            def read(self, n=-1):
                raise OSError("Verbindung weg")

        with self.assertRaises(OSError):
            pu.laden(_anhang(), self.ziel, lambda a: _Reisst(b""))
        self.assertEqual([], self._reste())

    def test_eine_httpexception_nimmt_die_teildatei_weg(self) -> None:
        """``http.client.HTTPException`` ist kein ``OSError`` (Waechter ``test_netz_kaputte_antworten``): auch sie raeumt auf."""
        import http.client

        class _Kaputt(_Antwort):
            def read(self, n=-1):
                raise http.client.IncompleteRead(b"halb", 10)

        with self.assertRaises(http.client.HTTPException):
            pu.laden(_anhang(), self.ziel, lambda a: _Kaputt(b""))
        self.assertEqual([], self._reste())

    def test_eine_vorhandene_datei_wird_geprueft(self) -> None:
        Path(self.ziel).write_bytes(INHALT)
        self.assertEqual("", pu.datei_pruefen(self.ziel, _anhang()))
        self.assertIn("Groesse", pu.datei_pruefen(self.ziel, _anhang(groesse=len(INHALT) + 1)))
        self.assertIn("SHA-256", pu.datei_pruefen(self.ziel, _anhang(sha="0" * 64)))
        self.assertTrue(pu.datei_pruefen(os.path.join(self.ordner, "fehlt"), _anhang()))

    def test_das_modul_bleibt_ohne_netzcode_und_ohne_oberflaeche(self) -> None:
        quelle = Path(pu.__file__).read_text(encoding="utf-8")
        for verboten in ("urlopen", "urllib", "requests.", "socket.", "http.client", "tkinter", "i18n"):
            self.assertNotIn(verboten, quelle)


# --------------------------------------------------------------------------------------------------------------------------------
# Der Ablauf im Hauptmodul (Attrappen statt Netz und Fenster)
# --------------------------------------------------------------------------------------------------------------------------------

class AblaufTests(unittest.TestCase):
    def setUp(self) -> None:
        self.downloads = tempfile.mkdtemp(prefix="progupd_dl_")
        self.addCleanup(shutil.rmtree, self.downloads, True)
        for p in (mock.patch.object(pu, "download_ordner", return_value=self.downloads),
                  mock.patch.object(pu, "plattform", return_value="windows")):
            p.start()
            self.addCleanup(p.stop)

    def _gui(self, antwort, einstellungen: "dict | None" = None):
        gui = G.__new__(G)
        self.protokoll: list[str] = []
        self.anfragen: list[str] = []
        self.einstellungen = dict(einstellungen or {})
        gui._t = lambda schluessel, **w: schluessel + ("|" + "|".join("%s=%s" % kv for kv in sorted(w.items())) if w else "")
        gui._append_to_log = self.protokoll.append
        gui._load_setting = lambda k, d=None: self.einstellungen.get(k, d)
        gui._save_setting = lambda k, v: self.einstellungen.__setitem__(k, v)
        gui._hauptfaden_planen = lambda f, *a, **k: f(*a)
        gui._fmt_bytes = lambda n: "%d B" % n
        gui._oeffnen_oder_melden = mock.Mock(return_value=True)
        gui._programm_update_ladefenster = mock.Mock()
        gui.root = None

        def _lade(adresse: str) -> bytes:
            self.anfragen.append(adresse)
            if isinstance(antwort, BaseException):
                raise antwort
            return antwort

        gui._ampr_lade_adresse = _lade
        return gui

    def _suchen(self, gui, *, ja: bool = True, **kw) -> mock.Mock:
        """Die echte Suche mit Strang; wartet auf ``fertig``. Gibt die Attrappe von ``askyesno`` zurueck."""
        ende = threading.Event()
        with mock.patch.object(APP.messagebox, "askyesno", return_value=ja) as frage, \
                mock.patch.object(APP.webbrowser, "open") as self.browser:
            self.assertTrue(gui._programm_update_suchen(fertig=ende.set, **kw))
            self.assertTrue(ende.wait(15), "die Suche kam nicht zu Ende")
        return frage

    # --- Beim Start ---

    def test_ab_werk_an_startet_die_suche(self) -> None:
        gui = self._gui(_freigabe_json())
        gui._programm_update_suchen = mock.Mock()
        gui._programm_update_automatisch_pruefen()
        gui._programm_update_suchen.assert_called_once_with(auto=True)

    def test_abgeschaltet_geht_nichts_ins_netz(self) -> None:
        gui = self._gui(_freigabe_json(), {pu.EINSTELLUNG: False})
        gui._programm_update_suchen = mock.Mock()
        gui._programm_update_automatisch_pruefen()
        gui._programm_update_suchen.assert_not_called()

    def test_jeder_start_sucht_auch_wenn_heute_schon_gesucht_wurde(self) -> None:
        # Der gemeldete Fall: morgens gesucht (nichts Neues), abends erscheint die Freigabe, der naechste Start am selben Tag
        # muss sie finden. Der alte Zeitstempel aus v2.0.8 und frueher darf nichts mehr bremsen.
        for alt in ((datetime.datetime.now() - datetime.timedelta(minutes=2)).isoformat(timespec="seconds"),
                    (datetime.datetime.now() - datetime.timedelta(hours=13)).isoformat(timespec="seconds"),
                    (datetime.datetime.now() + datetime.timedelta(days=3)).isoformat(timespec="seconds"), "kaputt"):
            with self.subTest(zuletzt=alt):
                gui = self._gui(_freigabe_json(), {pu.EINSTELLUNG: True, ALT_ZULETZT: alt})
                gui._programm_update_suchen = mock.Mock()
                gui._programm_update_automatisch_pruefen()
                gui._programm_update_suchen.assert_called_once_with(auto=True)

    def test_zwei_starts_hintereinander_fragen_zweimal_und_finden_die_neue_freigabe(self) -> None:
        gui = self._gui(_freigabe_json(APP.APP_VERSION))
        frage = self._suchen(gui, auto=True)                    # erster Start: aktuell
        frage.assert_not_called()
        self.assertEqual({}, self.einstellungen, "der Start merkt sich nichts, was den naechsten bremsen koennte")
        gui._ampr_lade_adresse = lambda adresse: (self.anfragen.append(adresse), _freigabe_json())[1]
        echt, gui._programm_update_suchen = gui._programm_update_suchen, mock.Mock()
        gui._programm_update_automatisch_pruefen()              # zweiter Start, Minuten spaeter
        gui._programm_update_suchen.assert_called_once_with(auto=True)
        gui._programm_update_suchen = echt
        frage = self._suchen(gui, auto=True)
        self.assertEqual([pu.ADRESSE, pu.ADRESSE], self.anfragen)
        frage.assert_called_once()
        self.assertTrue(self.protokoll and self.protokoll[0].startswith("progupd.log_neu|"), self.protokoll)

    def test_eine_kaputte_einstellung_stoert_den_start_nicht(self) -> None:
        gui = self._gui(_freigabe_json())
        gui._load_setting = mock.Mock(side_effect=RuntimeError("kaputt"))
        gui._programm_update_suchen = mock.Mock()
        gui._programm_update_automatisch_pruefen()          # wirft nicht
        gui._programm_update_suchen.assert_not_called()

    def test_ohne_netz_bleibt_der_start_still(self) -> None:
        import socket
        import urllib.error
        for fehler in (OSError("kein Netz"), socket.gaierror(11001, "getaddrinfo failed"), TimeoutError("timed out"),
                       urllib.error.HTTPError(pu.ADRESSE, 403, "rate limit exceeded", {}, None)):
            with self.subTest(fehler=type(fehler).__name__):
                gui = self._gui(fehler)
                frage = self._suchen(gui, auto=True)
                self.assertEqual([pu.ADRESSE], self.anfragen)
                self.assertEqual([], self.protokoll, "keine Zeile, keine Meldung")
                frage.assert_not_called()
                self.assertNotIn(ALT_ZULETZT, self.einstellungen)
                self.assertFalse(gui._programm_update_laeuft)

    def test_aktuell_beim_start_ohne_zeile_und_ohne_frage(self) -> None:
        for fassung in (APP.APP_VERSION, "v1.0.0"):
            with self.subTest(fassung=fassung):
                gui = self._gui(_freigabe_json(fassung))
                frage = self._suchen(gui, auto=True)
                frage.assert_not_called()
                self.assertEqual([], self.protokoll)
                self.assertNotIn(ALT_ZULETZT, self.einstellungen, "keine Zeit mehr, die den naechsten Start bremst")

    def test_eine_neuere_fassung_steht_im_protokoll_und_wird_angeboten(self) -> None:
        gui = self._gui(_freigabe_json())
        frage = self._suchen(gui, auto=True)
        self.assertTrue(self.protokoll[0].startswith("progupd.log_neu|"), self.protokoll)
        self.assertIn("neu=" + NEU, self.protokoll[0])
        self.assertIn("alt=" + APP.APP_VERSION, self.protokoll[0])
        frage.assert_called_once()
        self.assertTrue(frage.call_args.args[1].startswith("progupd.frage|"), frage.call_args.args[1])
        gui._programm_update_ladefenster.assert_called_once()
        freigabe, anhang, ziel = gui._programm_update_ladefenster.call_args.args
        self.assertEqual(NEU, freigabe.fassung)
        self.assertTrue(anhang.name.endswith(".exe"))
        self.assertEqual(os.path.join(self.downloads, anhang.name), ziel)
        self.assertNotIn(ALT_ZULETZT, self.einstellungen)

    def test_nein_wird_gemerkt_und_der_start_fragt_nicht_wieder(self) -> None:
        gui = self._gui(_freigabe_json())
        self._suchen(gui, auto=True, ja=False)
        gui._programm_update_ladefenster.assert_not_called()
        self.assertEqual(NEU, self.einstellungen[pu.ABGELEHNT])
        self.assertTrue(any(z.startswith("progupd.log_abgelehnt") for z in self.protokoll))
        # Beim naechsten Start: die Zeile im Protokoll steht wieder da, gefragt wird nicht.
        self.protokoll.clear()
        frage = self._suchen(gui, auto=True)
        frage.assert_not_called()
        self.assertTrue(self.protokoll and self.protokoll[0].startswith("progupd.log_neu|"), self.protokoll)
        gui._programm_update_ladefenster.assert_not_called()

    def test_eine_noch_neuere_fassung_fragt_wieder(self) -> None:
        gui = self._gui(_freigabe_json(_naechste(NEU)), {pu.ABGELEHNT: NEU})
        frage = self._suchen(gui, auto=True)
        frage.assert_called_once()
        gui._programm_update_ladefenster.assert_called_once()

    def test_ohne_ja_wird_nichts_geladen(self) -> None:
        gui = self._gui(_freigabe_json())
        self._suchen(gui, auto=True, ja=False)
        gui._programm_update_ladefenster.assert_not_called()
        self.assertEqual([], os.listdir(self.downloads))

    # --- Von Hand (Knopf in den Einstellungen) ---

    def test_von_hand_ohne_netz_wird_der_fehler_gemeldet(self) -> None:
        gui = self._gui(OSError("kein Netz"))
        zeilen: list[str] = []
        self._suchen(gui, rueckmeldung=zeilen.append)
        self.assertEqual(["progupd.log_fehler|fehler=kein Netz"], self.protokoll)
        self.assertEqual(self.protokoll, zeilen)
        self.assertNotIn(ALT_ZULETZT, self.einstellungen)

    def test_von_hand_aktuell_wird_gesagt(self) -> None:
        gui = self._gui(_freigabe_json(APP.APP_VERSION))
        zeilen: list[str] = []
        self._suchen(gui, rueckmeldung=zeilen.append)
        self.assertEqual(["progupd.log_aktuell|fassung=" + APP.APP_VERSION], zeilen)
        self.assertNotIn(ALT_ZULETZT, self.einstellungen)

    def test_von_hand_unlesbare_antwort(self) -> None:
        gui = self._gui(b"{kaputt")
        zeilen: list[str] = []
        self._suchen(gui, rueckmeldung=zeilen.append)
        self.assertEqual(["progupd.log_fehler|fehler=progupd.unlesbar"], zeilen)

    def test_von_hand_fragt_auch_nach_einem_nein(self) -> None:
        gui = self._gui(_freigabe_json(), {pu.ABGELEHNT: NEU})
        frage = self._suchen(gui)
        frage.assert_called_once()

    def test_die_rueckmeldung_ohne_kuerzel(self) -> None:
        gui = self._gui(_freigabe_json())
        gui._t = lambda schluessel, **w: "[UPDATE] Neu: %s\n" % w.get("neu", "") if schluessel == "progupd.log_neu" else schluessel
        zeilen: list[str] = []
        self._suchen(gui, rueckmeldung=zeilen.append, ja=False)
        self.assertEqual("Neu: " + NEU, zeilen[0])

    # --- Was angeboten wird ---

    def test_ohne_passende_datei_wird_die_seite_angeboten(self) -> None:
        for name, antwort, plattform in (("kein Anhang fuer das System", _freigabe_json(), ""),
                                         ("ohne Pruefsumme", _freigabe_json(digest=False), "windows")):
            with self.subTest(name):
                pu.plattform.return_value = plattform
                gui = self._gui(antwort)
                frage = self._suchen(gui)
                self.assertTrue(frage.call_args.args[1].startswith("progupd.frage_ohne_datei|"))
                self.browser.assert_called_once_with("https://github.com/%s/releases/tag/%s" % (pu.PROJEKT, NEU))
                gui._programm_update_ladefenster.assert_not_called()

    def test_ohne_passende_datei_und_nein_wird_gemerkt(self) -> None:
        pu.plattform.return_value = ""
        gui = self._gui(_freigabe_json())
        self._suchen(gui, ja=False)
        self.browser.assert_not_called()
        self.assertEqual(NEU, self.einstellungen[pu.ABGELEHNT])

    def test_schon_geladen_wird_nicht_noch_einmal_geladen(self) -> None:
        name = "%s%s.exe" % (pu.NAME_ANFANG, NEU)
        Path(self.downloads, name).write_bytes(INHALT)
        gui = self._gui(_freigabe_json())
        frage = self._suchen(gui)
        self.assertTrue(frage.call_args.args[1].startswith("progupd.frage_schon_da|"))
        gui._programm_update_ladefenster.assert_not_called()
        gui._oeffnen_oder_melden.assert_called_once()
        self.assertEqual(self.downloads, gui._oeffnen_oder_melden.call_args.args[0])
        self.assertTrue(any(z.startswith("progupd.log_schon_da") for z in self.protokoll))

    def test_schon_geladen_fragt_beim_start_nur_einmal(self) -> None:
        """Gesamtpruefung 08.12.2026: Die Ordner-Frage kam beim Start jeden Tag wieder - auch nach "Nein"."""
        Path(self.downloads, "%s%s.exe" % (pu.NAME_ANFANG, NEU)).write_bytes(INHALT)
        gui = self._gui(_freigabe_json())
        frage = self._suchen(gui, ja=False, auto=True)
        self.assertEqual(1, frage.call_count)
        self.assertEqual(NEU, self.einstellungen[pu.SCHON_DA_GEFRAGT])
        self.assertNotIn(pu.ABGELEHNT, self.einstellungen, "Nein heisst hier: Ordner nicht oeffnen - kein Ablehnen")
        frage = self._suchen(gui, ja=False, auto=True)
        self.assertEqual(0, frage.call_count, "am naechsten Tag beim Start keine zweite Frage")
        self.assertTrue(any(z.startswith("progupd.log_neu") for z in self.protokoll))
        frage = self._suchen(gui, ja=False)
        self.assertEqual(1, frage.call_count, "der Knopf in den Einstellungen fragt weiter")

    def test_eine_kaputte_vorhandene_datei_wird_neu_angeboten(self) -> None:
        Path(self.downloads, "%s%s.exe" % (pu.NAME_ANFANG, NEU)).write_bytes(b"halb")
        gui = self._gui(_freigabe_json())
        frage = self._suchen(gui)
        self.assertTrue(frage.call_args.args[1].startswith("progupd.frage|"))
        gui._programm_update_ladefenster.assert_called_once()

    # --- Strang ---

    def test_laeuft_schon_eine_suche_startet_keine_zweite(self) -> None:
        gui = self._gui(_freigabe_json())
        gui._programm_update_laeuft = True
        self.assertFalse(gui._programm_update_suchen(fertig=mock.Mock()))
        time.sleep(0.1)
        self.assertEqual([], self.anfragen)
        self.assertTrue(gui._programm_update_laeuft, "die laufende Suche bleibt unangetastet")

    def test_fertig_kommt_auch_nach_einem_unerwarteten_fehler(self) -> None:
        gui = self._gui(RuntimeError("kaputt"))
        zeilen: list[str] = []
        self._suchen(gui, rueckmeldung=zeilen.append)
        self.assertEqual(["progupd.log_fehler|fehler=kaputt"], zeilen)
        self.assertFalse(gui._programm_update_laeuft, "danach darf wieder gesucht werden")


class OeffnenTests(unittest.TestCase):
    def test_nur_anhaenge_des_eigenen_repositorys(self) -> None:
        gui = G.__new__(G)
        with mock.patch.object(APP.urllib.request, "urlopen") as oeffnen:
            for adresse in ("https://boese.invalid/x.exe", "https://github.com/anderer/projekt/releases/download/v1/x.exe",
                            pu.ADRESSE, "", None):
                with self.subTest(adresse=adresse):
                    with self.assertRaises(pu.LadeFehler) as fehler:
                        gui._programm_update_oeffnen(adresse)
                    self.assertEqual("adresse", fehler.exception.art)
            oeffnen.assert_not_called()

    def test_ein_eigener_anhang_wird_als_datei_geholt(self) -> None:
        gui = G.__new__(G)
        adresse = pu.ANHANG_ANFANG + NEU + "/x.exe"
        with mock.patch.object(APP.urllib.request, "urlopen", return_value="antwort") as oeffnen:
            self.assertEqual("antwort", gui._programm_update_oeffnen(adresse))
        anfrage = oeffnen.call_args.args[0]
        self.assertEqual(adresse, anfrage.full_url)
        self.assertEqual("application/octet-stream", anfrage.get_header("Accept"))
        self.assertTrue(anfrage.get_header("User-agent"))
        self.assertTrue(oeffnen.call_args.kwargs.get("timeout"))


class FehlertextTests(unittest.TestCase):
    """Der Grund eines Ladefehlers erscheint im Fenster in der Sprache der Oberflaeche (Waechter ``test_sprachlecks``)."""

    def test_jede_art_im_modul_ist_bekannt_und_hat_einen_text(self) -> None:
        import re
        quelle = Path(pu.__file__).read_text(encoding="utf-8")
        geworfen = set(re.findall(r'LadeFehler\(\s*"([a-z_]+)"', quelle))
        self.assertEqual(set(pu.ARTEN), geworfen, "ARTEN nennt genau die Arten, die das Modul wirft")
        self.assertEqual(set(pu.ARTEN), set(G._PROGUPD_FEHLER))
        for art, schluessel in G._PROGUPD_FEHLER.items():
            for sprache in SPRACHEN:
                with self.subTest(art=art, sprache=sprache):
                    self.assertTrue(STRINGS[schluessel][sprache].strip())

    def _text(self, exc, sprache: str = "en") -> str:
        gui = G.__new__(G)
        gui._t = lambda schluessel, **w: STRINGS[schluessel][sprache].format(**w)
        return gui._programm_update_fehlertext(exc)

    def test_die_werte_kommen_in_den_text(self) -> None:
        ziel = os.path.join(tempfile.gettempdir(), "progupd_nie_angelegt.exe")
        faelle = (
            (lambda: pu.laden(_anhang(), ziel, lambda a: _Antwort(INHALT[:-3])), ("%d" % (len(INHALT) - 3), "%d" % len(INHALT))),
            (lambda: pu.laden(_anhang(sha="0" * 64), ziel, lambda a: _Antwort(INHALT)), ("0" * 64, "SHA-256")),
            (lambda: pu.laden(_anhang(sha=""), ziel, lambda a: _Antwort(INHALT)), ("%s%s.exe" % (pu.NAME_ANFANG, NEU),)),
            (lambda: pu.adresse_pruefen("https://boese.invalid/x"), ("https://boese.invalid/x",)),
        )
        for werfen, erwartet in faelle:
            with self.assertRaises(pu.LadeFehler) as fehler:
                werfen()
            for sprache in SPRACHEN:
                text = self._text(fehler.exception, sprache)
                with self.subTest(art=fehler.exception.art, sprache=sprache):
                    for teil in erwartet:
                        self.assertIn(teil, text)
                    if sprache != "de":
                        self.assertNotIn(str(fehler.exception), text, "nicht der deutsche Text des Moduls")
        self.assertFalse(os.path.exists(ziel))

    def test_ohne_bekannte_art_der_text_der_ausnahme(self) -> None:
        self.assertEqual("kaputt", self._text(OSError("kaputt")))
        self.assertEqual("RuntimeError", self._text(RuntimeError()))


class QuelltextTests(unittest.TestCase):
    def test_der_aufruf_steht_in_main_und_nicht_im_konstruktor(self) -> None:
        self.assertEqual(1, QUELLE.count(
            "root.after(app._PROGRAMM_UPDATE_VERZOEGERUNG_MS, app._programm_update_automatisch_pruefen)"))
        self.assertEqual(1, QUELLE.count("app._programm_update_automatisch_pruefen"))
        anfang = QUELLE.index("def __init__(self, root: tk.Tk, start_leer")
        ende = QUELLE.index("\n    def ", anfang + 10)
        self.assertNotIn("_programm_update", QUELLE[anfang:ende], "der Konstruktor darf nie ins Netz")
        # Der Programmstart steht im ``if __name__ == "__main__":``-Block am Ende der Datei.
        haupt = QUELLE[QUELLE.index('\nif __name__ == "__main__":'):]
        self.assertIn("app._programm_update_automatisch_pruefen", haupt)
        self.assertLess(haupt.index("app._programm_update_automatisch_pruefen"), haupt.index("root.mainloop()"))

    def test_nach_der_ng_suche(self) -> None:
        self.assertGreater(G._PROGRAMM_UPDATE_VERZOEGERUNG_MS, G._NG_AUTO_VERZOEGERUNG_MS)

    def test_ab_werk_an_mit_derselben_vorgabe(self) -> None:
        self.assertEqual("programm_update_pruefen", pu.EINSTELLUNG)
        self.assertIs(pu.VORGABE, True, "ab Werk an (Nutzerwunsch 05.12.2026)")
        self.assertEqual(2, QUELLE.count("self._load_setting(programm_update.EINSTELLUNG, programm_update.VORGABE)"),
                         "Dialog und Start lesen die Einstellung mit derselben Vorgabe")
        self.assertNotIn("programm_update.EINSTELLUNG, False)", QUELLE)

    def test_ins_netz_nur_ueber_die_beiden_stellen(self) -> None:
        anfang = QUELLE.index("    def _programm_update_automatisch_pruefen(")
        ende = QUELLE.index("    #: Wohin Sicherungen der ``config.ini``", anfang)
        teil = QUELLE[anfang:ende]
        self.assertEqual(1, teil.count("urlopen("), "nur _programm_update_oeffnen oeffnet selbst")
        self.assertIn("self._ampr_lade_adresse(programm_update.ADRESSE)", teil)

    def test_die_texte_gibt_es_in_allen_sprachen_mit_denselben_platzhaltern(self) -> None:
        import string
        schluessel = [k for k in STRINGS if k.startswith(("progupd.", "settings_dialog.progupd_"))]
        self.assertGreaterEqual(len(schluessel), 24)
        benutzt = set()
        for s in ("progupd.", "settings_dialog.progupd_"):
            benutzt.update(k for k in STRINGS if k.startswith(s) and ('"%s"' % k) in QUELLE)
        self.assertEqual(set(schluessel), benutzt, "jeder Text wird benutzt, jeder benutzte Text ist da")
        for k in schluessel:
            felder = {f for _, f, _, _ in string.Formatter().parse(STRINGS[k]["de"]) if f}
            for sprache in SPRACHEN:
                with self.subTest(schluessel=k, sprache=sprache):
                    text = STRINGS[k][sprache]
                    self.assertTrue(text.strip())
                    self.assertEqual(felder, {f for _, f, _, _ in string.Formatter().parse(text) if f})
        for k in ("progupd.log_neu", "progupd.log_aktuell", "progupd.log_fehler", "progupd.log_abgelehnt",
                  "progupd.log_schon_da", "progupd.log_fertig", "progupd.log_ladefehler"):
            for sprache in SPRACHEN:
                self.assertTrue(STRINGS[k][sprache].startswith("[") and STRINGS[k][sprache].endswith("\n"), (k, sprache))


# --------------------------------------------------------------------------------------------------------------------------------
# Mit Oberflaeche: Einstellungen und Ladefenster
# --------------------------------------------------------------------------------------------------------------------------------

try:
    import tkinter as tk
    _WURZEL = tk._default_root or tk.Tk()
    _WURZEL.withdraw()
    TK_DA = True
except Exception:   # noqa: BLE001 - ohne Anzeige entfallen die Fenstertests
    tk = None
    _WURZEL = None
    TK_DA = False


@unittest.skipUnless(TK_DA, "Keine Anzeige verfuegbar")
class FensterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.app = APP.PS5ConverterGUI(_WURZEL)
        cls.app._current_language = "de"

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = tmp.name
        self.konfig = os.path.join(tmp.name, "paths.json")
        Path(self.konfig).write_text("{}", encoding="utf-8")
        self.protokoll: list[str] = []
        for p in (mock.patch.object(self.app, "_get_config_path", return_value=self.konfig),
                  mock.patch.object(self.app, "_append_to_log", side_effect=self.protokoll.append)):
            p.start()
            self.addCleanup(p.stop)
        self.app.__dict__["_settings_cache"] = None
        self.addCleanup(lambda: self.app.__dict__.__setitem__("_settings_cache", None))
        self.app.__dict__.pop("_programm_update_lauf", None)

    @staticmethod
    def _alle(widget, treffer=None):
        treffer = [] if treffer is None else treffer
        for kind in widget.winfo_children():
            treffer.append(kind)
            FensterTests._alle(kind, treffer)
        return treffer

    @staticmethod
    def _mit_text(widgets, text):
        gefunden = []
        for w in widgets:
            try:
                if str(w.cget("text")) == text:
                    gefunden.append(w)
            except (tk.TclError, AttributeError, ValueError):
                continue
        return gefunden

    def _texte(self, fenster) -> list[str]:
        texte: list[str] = []
        for w in self._alle(fenster):
            try:
                variable = str(w.cget("textvariable"))
                texte.append(str(fenster.getvar(variable)) if variable else str(w.cget("text")))
            except (tk.TclError, AttributeError, ValueError):
                continue
        return texte

    # --- Einstellungen ---

    def _dialog(self):
        self.app._show_settings_dialog()
        dlg = [k for k in _WURZEL.winfo_children() if isinstance(k, tk.Toplevel) and k.winfo_exists()][-1]
        self.addCleanup(lambda: dlg.winfo_exists() and dlg.destroy())
        dlg.update_idletasks()
        return dlg

    def test_der_haken_ist_ab_werk_an_und_speichert_beim_umschalten(self) -> None:
        dlg = self._dialog()
        alle = self._alle(dlg)
        self.assertTrue(self._mit_text(alle, STRINGS["settings_dialog.progupd_section"]["de"]))
        haken = self._mit_text(alle, STRINGS["settings_dialog.progupd_checkbox"]["de"])
        self.assertEqual(1, len(haken))
        self.assertEqual(1, int(dlg.getvar(str(haken[0].cget("variable")))), "ab Werk an")
        haken[0].invoke()
        self.assertIs(False, json.loads(Path(self.konfig).read_text(encoding="utf-8")).get(pu.EINSTELLUNG))
        haken[0].invoke()
        self.assertIs(True, json.loads(Path(self.konfig).read_text(encoding="utf-8")).get(pu.EINSTELLUNG))

    def test_der_knopf_sucht_von_hand_und_zeigt_es(self) -> None:
        dlg = self._dialog()
        knopf = self._mit_text(self._alle(dlg), STRINGS["settings_dialog.progupd_jetzt"]["de"])
        self.assertEqual(1, len(knopf))
        with mock.patch.object(self.app, "_programm_update_suchen", return_value=True) as suchen:
            knopf[0].invoke()
        suchen.assert_called_once()
        self.assertFalse(suchen.call_args.kwargs["auto"], "von Hand: keine Zeit vermerken, auch nach einem Nein fragen")
        self.assertIs(dlg, suchen.call_args.kwargs["parent"], "die Rueckfrage erscheint ueber den Einstellungen")
        self.assertIn(STRINGS["ampr.update_anzeige_laeuft"]["de"], self._texte(dlg))
        self.assertEqual("disabled", str(knopf[0].cget("state")))
        suchen.call_args.kwargs["rueckmeldung"]("Sie haben die neueste Fassung (v2.0.5).")
        suchen.call_args.kwargs["fertig"]()
        self.assertEqual("normal", str(knopf[0].cget("state")))
        self.assertIn("Sie haben die neueste Fassung (v2.0.5).", self._texte(dlg))

    def test_laeuft_schon_eine_suche_bleibt_der_knopf_frei(self) -> None:
        dlg = self._dialog()
        knopf = self._mit_text(self._alle(dlg), STRINGS["settings_dialog.progupd_jetzt"]["de"])[0]
        self.app.__dict__["_programm_update_laeuft"] = True
        self.addCleanup(lambda: self.app.__dict__.__setitem__("_programm_update_laeuft", False))
        with mock.patch.object(self.app, "_programm_update_suchen") as suchen:
            knopf.invoke()
        suchen.assert_not_called()
        self.assertIn(STRINGS["ampr.update_anzeige_schon"]["de"], self._texte(dlg))
        self.assertEqual("normal", str(knopf.cget("state")))

    # --- Ladefenster ---

    def _laden(self, inhalt: bytes, anhang: pu.Anhang, *, pause: float = 0.0, waehrenddessen=None,
               halt: "threading.Event | None" = None):
        ziel = os.path.join(self.tmp, anhang.name)
        freigabe = pu.Freigabe(fassung=NEU, seite="https://github.com/%s/releases/tag/%s" % (pu.PROJEKT, NEU))
        with mock.patch.object(self.app, "_programm_update_oeffnen", lambda a: _Antwort(inhalt, pause, halt)), \
                mock.patch.object(self.app, "_oeffnen_oder_melden", return_value=True) as oeffnen, \
                mock.patch.object(APP.messagebox, "askyesno", return_value=True):
            self.app._programm_update_ladefenster(freigabe, anhang, ziel)
            lauf = self.app._programm_update_lauf
            win = lauf["win"]
            self.addCleanup(lambda: win.winfo_exists() and win.destroy())
            if waehrenddessen is not None:
                waehrenddessen(win)
            frist = time.monotonic() + 20
            while time.monotonic() < frist and (lauf["aktiv"] or not any("progupd" in z or "[UPDATE]" in z
                                                                          for z in self.protokoll)):
                _WURZEL.update()
                time.sleep(0.02)
                if not lauf["aktiv"] and pause:
                    break
            for _ in range(20):                 # der letzte Takt
                _WURZEL.update()
                time.sleep(0.02)
            texte = self._texte(win) if win.winfo_exists() else []
        return ziel, oeffnen, texte

    def test_geladen_geprueft_und_der_ordner_geht_auf(self) -> None:
        inhalt = b"z" * (2 * pu.BLOCK + 17)
        ziel, oeffnen, texte = self._laden(inhalt, _anhang(inhalt))
        self.assertEqual(inhalt, Path(ziel).read_bytes())
        self.assertEqual([os.path.basename(ziel)], sorted(f for f in os.listdir(self.tmp) if f != "paths.json"))
        oeffnen.assert_called_once()
        self.assertEqual(self.tmp, oeffnen.call_args.args[0])
        self.assertTrue(any(z.startswith("[UPDATE]") and ziel in z for z in self.protokoll), self.protokoll)
        self.assertIn(STRINGS["progupd.status_fertig"]["de"].format(pfad=ziel), texte)

    def test_eine_falsche_summe_bleibt_ohne_datei_und_ohne_ordner(self) -> None:
        inhalt = b"z" * (pu.BLOCK + 3)
        ziel, oeffnen, texte = self._laden(inhalt, _anhang(inhalt, sha="0" * 64))
        self.assertFalse(os.path.exists(ziel))
        self.assertFalse(os.path.exists(ziel + ".part"))
        oeffnen.assert_not_called()
        self.assertTrue(any("SHA-256" in t for t in texte), texte)
        self.assertTrue(any("SHA-256" in z for z in self.protokoll), self.protokoll)

    def test_abbrechen_nimmt_die_teildatei_weg(self) -> None:
        inhalt = b"z" * (40 * pu.BLOCK)

        halt = threading.Event()

        def _abbrechen(win) -> None:
            for _ in range(10):
                _WURZEL.update()
                time.sleep(0.03)
            knopf = self._mit_text(self._alle(win), STRINGS["ps5upd.knopf_abbrechen"]["de"])
            self.assertEqual(1, len(knopf))
            knopf[0].invoke()
            halt.set()

        ziel, oeffnen, texte = self._laden(inhalt, _anhang(inhalt), pause=0.02, waehrenddessen=_abbrechen, halt=halt)
        self.assertFalse(os.path.exists(ziel))
        self.assertFalse(os.path.exists(ziel + ".part"))
        oeffnen.assert_not_called()
        self.assertIn(STRINGS["progupd.abgebrochen"]["de"], texte)
        self.assertFalse(any("[UPDATE]" in z for z in self.protokoll), "ein Abbruch ist keine Fehlerzeile")

    def test_beim_programmende_wird_abgebrochen_und_die_teildatei_weggeraeumt(self) -> None:
        """Gesamtpruefung 08.12.2026: Der Download-Faden war ein Daemon - beim Beenden blieb die ``.part`` liegen."""
        inhalt = b"z" * (40 * pu.BLOCK)
        halt = threading.Event()
        gesehen: list = []

        def _beenden(win) -> None:
            ziel = self.app._programm_update_lauf["ziel"]
            frist = time.monotonic() + 10
            while not os.path.exists(ziel + ".part") and time.monotonic() < frist:
                time.sleep(0.02)
            gesehen.append(os.path.exists(ziel + ".part"))
            threading.Timer(0.3, halt.set).start()     # der Faden haengt im Block; erst danach bemerkt er den Abbruch
            self.app._programm_update_beim_beenden(warten=10.0)
            gesehen.append(self.app._programm_update_lauf["faden"].is_alive())

        ziel, oeffnen, _texte = self._laden(inhalt, _anhang(inhalt), pause=0.02, waehrenddessen=_beenden, halt=halt)
        self.assertEqual([True, False], gesehen, "Anker: die Teildatei lag schon da; danach ist der Faden zu Ende")
        self.assertFalse(os.path.exists(ziel + ".part"))
        self.assertFalse(os.path.exists(ziel))
        oeffnen.assert_not_called()

    def test_ein_zweites_angebot_holt_das_offene_fenster_nach_vorn(self) -> None:
        inhalt = b"z" * (40 * pu.BLOCK)
        zweite: list = []

        def _noch_einmal(win) -> None:
            vorher = [k for k in _WURZEL.winfo_children() if isinstance(k, tk.Toplevel) and k.winfo_exists()]
            self.app._programm_update_ladefenster(pu.Freigabe(fassung=NEU), _anhang(inhalt), os.path.join(self.tmp, "x"))
            nachher = [k for k in _WURZEL.winfo_children() if isinstance(k, tk.Toplevel) and k.winfo_exists()]
            zweite.append(len(nachher) - len(vorher))
            self._mit_text(self._alle(win), STRINGS["ps5upd.knopf_abbrechen"]["de"])[0].invoke()

        self._laden(inhalt, _anhang(inhalt), pause=0.02, waehrenddessen=_noch_einmal)
        self.assertEqual([0], zweite, "kein zweites Fenster, kein zweiter Download in dieselbe Datei")


if __name__ == "__main__":
    unittest.main()
