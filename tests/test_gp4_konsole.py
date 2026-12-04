# -*- coding: utf-8 -*-
"""Gesamtpruefung 03.12.2026 (gp4), Konsole: Dinge, die beim Ablegen und Senden still falsch liefen.

* **KON-1** - ``datei_ablegen`` loeschte ``<ziel>.tmp`` auch dann, wenn der Server das ``STOR`` schon im Vorfeld ablehnte (550, 425,
  421). Dort lag dann, wenn ueberhaupt etwas, eine Datei, die dieser Lauf nie angelegt hat.
* **KON-2** - ``datei_ablegen`` setzte eine gekuerzte Datei an den Platz der alten, wenn der Server mit ``226`` quittierte, aber
  weniger gespeichert hatte (gemessen mit einer Attrappe: 5000 gesendet, 300 gespeichert, keine Ausnahme).
* **stille-5** - ``ordner_senden`` zaehlte mit ``Path.rglob`` und uebersah so einen Unterordner, der sich nicht auflisten liess: Der
  Ordner ging unvollstaendig an die Konsole, die Zaehler stimmten mit dem Gesendeten ueberein, der Lauf meldete "fertig".
"""
from __future__ import annotations

import ftplib
import io
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

PROJEKT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJEKT))
sys.path.insert(0, str(PROJEKT / "tests"))

import pruefumgebung                                        # noqa: E402
pruefumgebung.umlenken("gp4_konsole")

from ps5_validator.utils import konsole_ftp as kf           # noqa: E402

ZIEL = "/data/ps5_autoloader/etaHEN.bin"
TMP = ZIEL + kf.ZWISCHEN_ENDUNG


class _Attrappe:
    """Ein FTP-Dienst im Speicher; ``lehnt_stor_ab``: Der Server weist STOR ab, ohne ein Byte zu lesen.
    ``speichert``: Zahl der Byte, die er tatsaechlich ablegt (``None`` = alle)."""

    def __init__(self, dateien=None, *, lehnt_stor_ab: "Exception | None" = None, speichert: "int | None" = None,
                 ohne_size: bool = False) -> None:
        self.dateien = dict(dateien or {})
        self.lehnt_stor_ab = lehnt_stor_ab
        self.speichert = speichert
        self.ohne_size = ohne_size
        self.befehle: list = []

    def storbinary(self, befehl, strom, blocksize=8192, callback=None):
        pfad = befehl.split(" ", 1)[1]
        self.befehle.append(("STOR", pfad))
        if self.lehnt_stor_ab is not None:
            raise self.lehnt_stor_ab            # wie ftplib: vor dem ersten strom.read()
        daten = strom.read()
        self.dateien[pfad] = daten if self.speichert is None else daten[: self.speichert]
        return "226 fertig"

    def rename(self, alt, neu):
        self.befehle.append(("RENAME", alt, neu))
        if alt not in self.dateien:
            raise ftplib.error_perm("550 %s: No such file" % alt)
        self.dateien[neu] = self.dateien.pop(alt)
        return "250 umbenannt"

    def delete(self, pfad):
        self.befehle.append(("DELE", pfad))
        if pfad not in self.dateien:
            raise ftplib.error_perm("550 %s: No such file" % pfad)
        del self.dateien[pfad]
        return "250 geloescht"

    def size(self, pfad):
        if self.ohne_size:
            raise ftplib.error_perm("502 SIZE nicht implementiert")
        if pfad not in self.dateien:
            raise ftplib.error_perm("550 %s: No such file" % pfad)
        return len(self.dateien[pfad])


class AblegenAbgelehntTests(unittest.TestCase):
    """KON-1: Eine fremde ``.tmp`` bleibt, wenn der Server das STOR schon im Vorfeld ablehnt."""

    FEHLER = (ftplib.error_perm("550 Zugriff verweigert"), ftplib.error_temp("425 Keine Datenverbindung"),
              ftplib.error_temp("421 Zeitueberschreitung"))

    def test_abgelehntes_stor_laesst_eine_fremde_zwischendatei_stehen(self) -> None:
        for fehler in self.FEHLER:
            with self.subTest(fehler=str(fehler)):
                ftp = _Attrappe({ZIEL: b"ALT", TMP: b"FREMD"}, lehnt_stor_ab=fehler)
                with self.assertRaises(kf.FtpFehler):
                    kf.datei_ablegen(ftp, io.BytesIO(b"NEU"), ZIEL)
                self.assertEqual({ZIEL: b"ALT", TMP: b"FREMD"}, ftp.dateien)
                self.assertNotIn(("DELE", TMP), ftp.befehle, "Eine Datei, die dieser Lauf nicht angelegt hat, wurde geloescht.")

    def test_gegenprobe_nach_angenommenem_stor_wird_die_eigene_zwischendatei_aufgeraeumt(self) -> None:
        """Wo das STOR angenommen wurde und danach etwas schiefgeht, gehoert die Zwischendatei diesem Lauf - sie wird weggeraeumt."""
        ftp = _Attrappe({ZIEL: b"ALT"})
        with mock.patch.object(kf, "umbenennen", side_effect=kf.FtpFehler("abgewiesen")):
            with self.assertRaises(kf.FtpFehler):
                kf.datei_ablegen(ftp, io.BytesIO(b"NEU"), ZIEL)
        self.assertEqual({ZIEL: b"ALT"}, ftp.dateien)
        self.assertIn(("DELE", TMP), ftp.befehle)

    def test_ein_leeres_stueck_zaehlt_als_angenommen(self) -> None:
        """Gegenprobe: Auch eine leere Datei wird gelesen (ein Lesen liefert ``b''``) - das STOR war also angenommen."""
        ftp = _Attrappe({ZIEL: b"ALT"})
        kf.datei_ablegen(ftp, io.BytesIO(b""), ZIEL)
        self.assertEqual({ZIEL: b""}, ftp.dateien)


class AblegenGroesseTests(unittest.TestCase):
    """KON-2: Weniger gespeichert als gesendet ist ein Fehler - die alte Datei bleibt."""

    def test_gekuerzte_datei_ersetzt_die_alte_nicht(self) -> None:
        ftp = _Attrappe({ZIEL: b"ALTE-FASSUNG"}, speichert=300)
        daten = b"x" * 5000
        with self.assertRaises(kf.FtpFehler) as fehler:
            kf.datei_ablegen(ftp, io.BytesIO(daten), ZIEL)
        self.assertIsInstance(fehler.exception.__cause__, kf.GroesseFalsch)
        self.assertEqual((5000, 300), (fehler.exception.__cause__.erwartet, fehler.exception.__cause__.ist))
        self.assertEqual({ZIEL: b"ALTE-FASSUNG"}, ftp.dateien, "Die gekuerzte Zwischendatei muss weg sein, das Ziel unveraendert.")
        self.assertIn("300", str(fehler.exception))
        self.assertIn("5000", str(fehler.exception))

    def test_stimmt_die_groesse_wird_ersetzt(self) -> None:
        ftp = _Attrappe({ZIEL: b"ALT"})
        kf.datei_ablegen(ftp, io.BytesIO(b"x" * 5000), ZIEL)
        self.assertEqual({ZIEL: b"x" * 5000}, ftp.dateien)

    def test_ein_server_ohne_size_wird_nicht_blockiert(self) -> None:
        """Gegenprobe: Manche Server kennen SIZE nicht - dann entfaellt die Pruefung, wie bei ``datei_holen``."""
        ftp = _Attrappe({ZIEL: b"ALT"}, ohne_size=True)
        kf.datei_ablegen(ftp, io.BytesIO(b"NEU"), ZIEL)
        self.assertEqual({ZIEL: b"NEU"}, ftp.dateien)

    def test_der_rueckruf_bekommt_weiterhin_jeden_block(self) -> None:
        """Gegenprobe: Die Einwickelung der Eingabe darf den ``callback`` nicht verschlucken."""
        ftp = _Attrappe()
        aufrufe: list = []
        orig = ftp.storbinary

        def mit_callback(befehl, strom, blocksize=8192, callback=None):
            erg = orig(befehl, strom, blocksize)
            if callback is not None:
                callback(b"block")
            return erg

        ftp.storbinary = mit_callback
        kf.datei_ablegen(ftp, io.BytesIO(b"abc"), ZIEL, callback=aufrufe.append)
        self.assertEqual([b"block"], aufrufe)


class OrdnerSendenListeTests(unittest.TestCase):
    """stille-5: Ein nicht lesbarer Unterordner ist ein Fehler - es wird nichts gesendet."""

    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp(prefix="gp4_kon_"))
        self.addCleanup(shutil.rmtree, str(self.tmp), True)
        (self.tmp / "a").mkdir()
        (self.tmp / "a" / "x.bin").write_bytes(b"x")
        (self.tmp / "b").mkdir()
        (self.tmp / "b" / "y.bin").write_bytes(b"yy")
        (self.tmp / "z.bin").write_bytes(b"z")

    def test_alle_dateien_werden_sortiert_gefunden(self) -> None:
        namen = [p.relative_to(self.tmp).as_posix() for p in kf._lokale_dateien(self.tmp)]
        self.assertEqual(["a/x.bin", "b/y.bin", "z.bin"], namen)

    def test_ein_nicht_lesbarer_unterordner_ist_ein_fehler(self) -> None:
        echt = os.walk

        def walk_mit_fehler(wurzel, topdown=True, onerror=None, followlinks=False):
            for eintrag in echt(wurzel, topdown, onerror, followlinks):
                if Path(eintrag[0]).name == "a" and onerror is not None:
                    onerror(PermissionError(13, "Zugriff verweigert", str(self.tmp / "b")))
                yield eintrag

        with mock.patch.object(kf.os, "walk", walk_mit_fehler):
            with self.assertRaises(kf.FtpFehler) as fehler:
                kf._lokale_dateien(self.tmp)
        self.assertIn("nichts gesendet", str(fehler.exception))

    def test_ordner_senden_verbindet_dann_gar_nicht_erst(self) -> None:
        """Der Fehler kommt vor ``verbinden``: Es geht nichts an die Konsole."""
        with mock.patch.object(kf, "_lokale_dateien", side_effect=kf.FtpFehler("Ordner nicht lesbar, es wurde nichts gesendet: x")):
            with mock.patch.object(kf, "verbinden") as verbinden:
                with self.assertRaises(kf.FtpFehler):
                    kf.ordner_senden("127.0.0.1", self.tmp, "/ziel")
        verbinden.assert_not_called()

    @unittest.skipUnless(os.name == "nt", "Sperre per icacls nur unter Windows")
    def test_echt_gesperrter_unterordner(self) -> None:
        """Messung am echten Dateisystem: Lesen des Ordners ``b`` fuer den eigenen Benutzer sperren."""
        import subprocess
        benutzer = os.environ.get("USERNAME", "")
        sperre = subprocess.run(["icacls", str(self.tmp / "b"), "/deny", "%s:(RD,X)" % benutzer], capture_output=True, text=True)
        if sperre.returncode != 0:
            self.skipTest("icacls konnte den Ordner nicht sperren: %s" % sperre.stdout)
        self.addCleanup(subprocess.run, ["icacls", str(self.tmp / "b"), "/remove:d", benutzer], capture_output=True)
        try:
            os.listdir(self.tmp / "b")
        except OSError:
            pass
        else:
            self.skipTest("Die Sperre greift hier nicht (Ordner ist trotzdem lesbar).")
        with self.assertRaises(kf.FtpFehler):
            kf._lokale_dateien(self.tmp)


class KennungTests(unittest.TestCase):
    """KON-5: Eine Systemanwendung (NPXS...) wird nie angefasst; die Kennung ist reines ASCII."""

    def test_npxs_ist_keine_gueltige_kennung(self) -> None:
        from ps5_validator.utils import app_install
        self.assertFalse(app_install.kennung_gueltig("NPXS40000"))
        self.assertTrue(app_install.kennung_system("NPXS40000"))

    def test_gegenprobe_homebrew_und_spielekennungen_bleiben_gueltig(self) -> None:
        from ps5_validator.utils import app_install
        for kennung in ("FAKE02932", "BREW00001", "ITEM00001", "PPSA01234", "CUSA12345"):
            with self.subTest(kennung=kennung):
                self.assertTrue(app_install.kennung_gueltig(kennung))
                self.assertFalse(app_install.kennung_system(kennung))

    def test_nicht_ascii_ziffern_und_buchstaben_sind_abgewiesen(self) -> None:
        from ps5_validator.utils import app_install
        for kennung in ("ÄÄÄÄ12345", "ABCD١٢٣٤٥", "ΑΒΓΔ12345", "ABCD12345\n", "abcd12345", "ABCD1234", " ABCD12345"):
            with self.subTest(kennung=kennung):
                self.assertFalse(app_install.kennung_gueltig(kennung))

    def test_deeplink_pruefen_nennt_die_systemanwendung(self) -> None:
        from ps5_validator.utils import app_install
        angaben, fehler, _hinweise = app_install.deeplink_pruefen("NPXS40000", "Test", "http://127.0.0.1:8080/")
        self.assertTrue(any("Systemanwendung" in f for f in fehler), fehler)

    def test_ordner_pruefen_nennt_die_systemanwendung(self) -> None:
        from ps5_validator.utils import app_install
        tmp = tempfile.mkdtemp(prefix="gp4_npxs_")
        self.addCleanup(shutil.rmtree, tmp, True)
        (Path(tmp) / "sce_sys").mkdir()
        (Path(tmp) / "sce_sys" / "param.json").write_text('{"titleId": "NPXS40000"}', encoding="utf-8")
        (Path(tmp) / "eboot.bin").write_bytes(b"\x7fELF" + bytes(60))
        angaben, fehler, _hinweise = app_install.pruefen(tmp)
        self.assertTrue(any("Systemanwendung" in f for f in fehler), fehler)


class PortBereichTests(unittest.TestCase):
    """KON-7: Ein Port ausserhalb 1-65535 wird nicht mehr still zu ``port % 65536`` (70000 -> 4464).

    Die Fenster sind Schliessungen im Hauptmodul und ohne Tk nicht zu fahren; die Messung der Ursache steht unten (der Socket), die
    Wächter halten fest, dass jede der vier Eingabestellen den Bereich prüft.
    """

    QUELLE = (PROJEKT / "PS5ImageConverter_Pro_FINAL_revised.py").read_text(encoding="utf-8")

    def test_jede_eingabestelle_prueft_den_bereich(self) -> None:
        for anker in ('port = int(port_var.get().strip() or "3232")', 'port = int(zugang["port"] or "21")',
                      "port = int(port_var.get().strip())", "port = int(port_var.get().strip() or 0)"):
            with self.subTest(stelle=anker):
                start = self.QUELLE.index(anker)
                self.assertEqual(1, self.QUELLE.count(anker), "Anker nicht eindeutig")
                self.assertIn("65535", self.QUELLE[start:start + 900], "Hinter %r fehlt die Bereichspruefung." % anker)

    def test_der_klog_faden_faengt_auch_overflow_und_value_error(self) -> None:
        self.assertIn("except (OSError, OverflowError, ValueError) as exc:", self.QUELLE)

    def test_der_text_gibt_es_in_allen_fuenf_sprachen(self) -> None:
        from ps5_validator.utils import i18n
        for sprache in ("de", "en", "es", "it", "fr"):
            with self.subTest(sprache=sprache):
                text = i18n.translate(sprache, "dialog.msg.port_range")
                self.assertIn("65535", text)

    def test_ursache_ein_socket_nimmt_70000_nicht_an_oder_wird_zu_einem_anderen_port(self) -> None:
        """Die Messung hinter dem Befund: ``socket.connect`` wirft ``OverflowError`` - kein ``OSError``."""
        import socket
        sock = socket.socket()
        self.addCleanup(sock.close)
        with self.assertRaises(OverflowError):
            sock.connect(("127.0.0.1", 70000))


class NetzsucheTests(unittest.TestCase):
    """KON-9: Abgesucht werden nur private Netze; CGNAT (Tailscale) nur, wenn dort die eingestellte Konsole steht."""

    def _netze(self, *, route: str, profile: "list[str]", eigene: "list[str]", eingestellt: str = "") -> "list[str]":
        import PS5ImageConverter_Pro_FINAL_revised as haupt

        class Stub:
            def _ps5_ip(self, default: str = "") -> str:
                return eingestellt or default

            def _ampr_gen_profil_adressen(self) -> "list[str]":
                return list(profile)

        class Socket:
            def __init__(self, *_a, **_k) -> None:
                pass

            def connect(self, _ziel) -> None:
                pass

            def getsockname(self):
                return (route, 0)

            def close(self) -> None:
                pass

        with mock.patch.object(haupt.socket, "socket", Socket), \
                mock.patch.object(haupt.socket, "gethostbyname_ex", lambda _n: ("rechner", [], list(eigene))):
            return haupt.PS5ConverterGUI._ampr_gen_eigene_netze(Stub())

    def test_oeffentliche_und_fremde_netze_werden_nicht_abgesucht(self) -> None:
        netze = self._netze(route="8.8.4.4", profile=["1.1.1.1", "169.254.7.7", "224.0.0.9", "0.0.0.0"],
                            eigene=["100.64.1.2", "192.168.7.9"])
        self.assertEqual(["192.168.7"], netze)

    def test_die_privaten_bereiche_bleiben_drin(self) -> None:
        netze = self._netze(route="10.1.2.3", profile=["172.16.4.4"], eigene=["192.168.1.5", "127.0.0.1"])
        self.assertEqual(["10.1.2", "172.16.4", "192.168.1"], netze)

    def test_cgnat_gilt_nur_fuer_die_eingestellte_konsole(self) -> None:
        netze = self._netze(route="100.64.1.2", profile=[], eigene=["192.168.7.9"], eingestellt="100.64.1.2")
        self.assertEqual(["100.64.1", "192.168.7"], netze)
        ohne = self._netze(route="100.64.1.2", profile=[], eigene=["192.168.7.9"], eingestellt="")
        self.assertEqual(["192.168.7"], ohne)
        # Pruefrunde 03.12.2026: nicht "irgendeine CGNAT-Adresse, sobald eine Konsole eingestellt ist", sondern genau deren Adresse
        andere = self._netze(route="100.64.1.2", profile=["100.100.5.5"], eigene=["192.168.7.9"], eingestellt="100.64.9.9")
        self.assertEqual(["192.168.7"], andere)
        profil = self._netze(route="192.168.7.9", profile=["100.64.9.9"], eigene=[], eingestellt="100.64.9.9")
        self.assertEqual(["192.168.7", "100.64.9"], profil)


class KlogDekodierungTests(unittest.TestCase):
    """KON-8: Ein Mehrbyte-Zeichen an der Grenze zweier ``recv``-Stuecke bleibt heil."""

    QUELLE = (PROJEKT / "PS5ImageConverter_Pro_FINAL_revised.py").read_text(encoding="utf-8")

    def test_der_klog_faden_dekodiert_schrittweise(self) -> None:
        self.assertIn('dekoder = codecs.getincrementaldecoder("utf-8")(errors="replace")', self.QUELLE)
        self.assertIn("buf += dekoder.decode(data)", self.QUELLE)
        self.assertNotIn('buf += data.decode("utf-8", errors="replace")', self.QUELLE)

    def test_ursache_stueckweises_dekodieren_zerstoert_das_zeichen_schrittweises_nicht(self) -> None:
        import codecs
        daten = "Grüße ✓ \U0001F3AE".encode("utf-8")
        for schnitt in range(1, len(daten)):
            with self.subTest(schnitt=schnitt):
                dekoder = codecs.getincrementaldecoder("utf-8")(errors="replace")
                heil = dekoder.decode(daten[:schnitt]) + dekoder.decode(daten[schnitt:])
                self.assertEqual("Grüße ✓ \U0001F3AE", heil)
        # Gegenprobe der Ursache: Das alte Verfahren verdirbt mindestens einen Schnitt.
        kaputt = [daten[:s].decode("utf-8", errors="replace") + daten[s:].decode("utf-8", errors="replace") for s in range(1, len(daten))]
        self.assertTrue(any("�" in k for k in kaputt))


class KonsolensucheTests(unittest.TestCase):
    """KON-6: Nur eine Antwort im Ton der PS5 gilt als Konsole."""

    def test_unsinn_und_fremde_antworten_sind_keine_konsole(self) -> None:
        from ps5_validator.utils import remoteplay
        for daten in (b"", b"\n\n", b"ERROR unbekannter Befehl", b"HTTP/1.1 404 Not Found\n", b"HTTP/1.1 500 Fehler\nserver:Drucker\n",
                      b"\x00\x01\x02\xff"):
            with self.subTest(daten=daten):
                self.assertIsNone(remoteplay._antwort_lesen(daten, "10.0.0.9"))

    def test_gegenprobe_echte_antworten_der_ps5_gelten(self) -> None:
        from ps5_validator.utils import remoteplay
        an = remoteplay._antwort_lesen(b"HTTP/1.1 200 Ok\nhost-id:AABBCCDDEEFF\nhost-type:PS5\nhost-name:PS5-TEST\nsystem-version:12000043\n",
                                       "10.0.0.5")
        self.assertEqual((200, "PS5-TEST", "PS5"), (an.status, an.name, an.art))
        ruhe = remoteplay._antwort_lesen(b"HTTP/1.1 620 Server Standby\nhost-id:AABBCCDDEEFF\nhost-type:PS5\n", "10.0.0.5")
        self.assertEqual(620, ruhe.status)

    def test_eine_fremde_antwort_mit_unicode_oder_riesiger_zahl_bricht_die_suche_nicht_ab(self) -> None:
        """Pruefrunde 03.12.2026, K3-2: ``"²".isdigit()`` ist wahr, ``int("²")`` wirft; ``int`` wirft auch ab 4300 Ziffern."""
        from ps5_validator.utils import remoteplay
        for daten in ("HTTP/1.1 ² x\n".encode("utf-8"), "HTTP/1.1 ①\n".encode("utf-8"), ("HTTP/1.1 " + "9" * 5000 + "\n").encode("ascii")):
            with self.subTest(daten=daten[:20]):
                self.assertIsNone(remoteplay._antwort_lesen(daten, "10.0.0.9"))
        # die Ziffer danach zaehlt weiter: Status 200 hinter einem unbrauchbaren Wort
        self.assertEqual(200, remoteplay._antwort_lesen("HTTP/1.1 ² 200 Ok\n".encode("utf-8"), "10.0.0.5").status)

    def test_status_allein_oder_felder_allein_genuegen(self) -> None:
        from ps5_validator.utils import remoteplay
        self.assertEqual(620, remoteplay._antwort_lesen(b"HTTP/1.1 620 Server Standby\n", "10.0.0.5").status)
        self.assertEqual("PS5", remoteplay._antwort_lesen(b"Irgendwas\nhost-type:PS5\n", "10.0.0.5").art)


if __name__ == "__main__":
    unittest.main()
