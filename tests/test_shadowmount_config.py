# -*- coding: utf-8 -*-
"""ShadowMount+ ab 1.7beta12: config.ini in Abschnitten + profiles.ini (Format 2).

Der Anlass (Nutzerwunsch 09.11.2026): "In der neuen Version von ShadowMount+ 1.7beta12 wird auch etwas an der
config.ini geaendert - das Programm soll fragen, welche Version laeuft, damit die config.ini korrekt behandelt
wird." Das Programm denkt in den Schluesseln der alten Fassungen; ``shadowmount_config`` uebersetzt an der
Dateigrenze: ``ansicht`` (Format 2 -> flacher Text in alten Schluesseln) und ``zurueckschreiben`` (nur die
Unterschiede zurueck ins Format 2, Kommentare und Unbekanntes bleiben).
"""
from __future__ import annotations

import sys
import unittest
from pathlib import Path

PROJEKT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJEKT))

from ps5_validator.utils import shadowmount_config as sc    # noqa: E402
from ps5_validator.utils.ini_config import parse_flat_ini, parse_flat_ini_multi   # noqa: E402

#: Verkuerzte Vorlage im Aufbau der config.ini.example von 1.7beta12 (alles ausser [config] auskommentiert).
VORLAGE = """\
# ShadowMountPlus main configuration: /data/shadowmount/config.ini
# Keep [config] version. Uncomment only settings you want to override.

[config]
version = 2

[general]
# Debug output to console and /data/shadowmount/debug.log.
# debug = on
# language = auto

[scan]
# depth = 1
# path = /data/homebrew
# path = /data/etaHEN/games

[mount]
# mode = ro

[emulators]
# Replace matching cached game fakelib files from path; excludes fakelib2 and PKGs.
# update_enabled = on
# path = /data/shadowmount/emus
"""

#: Eine benutzte Datei: einige Schluessel aktiv, zwei Suchpfade, ein Kommentar am Zeilenende, eine SMB-Verbindung.
BENUTZT = """\
[config]
version = 2

[general]
debug = on   # fuer die Fehlersuche
language = "de-DE"

[scan]
depth = 2
path = /data/homebrew
path = /mnt/usb0

[mount]
mode = ro

[fakelib]
enabled = on
global_priority = game

[emulators]
update_enabled = on
path = /data/shadowmount/emus

[smb:NAS]
path = smb://192.168.1.10/games
username = "user"
active = on
"""

PROFILE = """\
[config]
version = 2

[game:PPSA13197]
fakelib = emulators
ignore_global_fakelib = on

[image:Spiel [v1].exfat]
mount_mode = rw
sector_size = 4096
"""


class ErkennenTests(unittest.TestCase):
    def test_vorlage_und_benutzte_datei_sind_format_2(self) -> None:
        self.assertEqual(sc.FORMAT_V2, sc.format_erkennen(VORLAGE))
        self.assertEqual(sc.FORMAT_V2, sc.format_erkennen(BENUTZT))

    def test_flache_schluessel_sind_format_1(self) -> None:
        self.assertEqual(sc.FORMAT_V1, sc.format_erkennen("debug=1\nscanpath=/data/homebrew\n"))
        self.assertEqual(sc.FORMAT_V1, sc.format_erkennen("# Kommentar\n\nupdate_emulators = 0\n"))

    def test_leer_oder_nur_kommentare_beweist_nichts(self) -> None:
        for text in ("", "   \n", "# debug=1\n# scanpath=/data/homebrew\n", "; nur ein Kommentar\n"):
            with self.subTest(text=text):
                self.assertEqual("", sc.format_erkennen(text))

    def test_ein_auskommentierter_kopf_zaehlt_nicht(self) -> None:
        self.assertEqual("", sc.format_erkennen("# [smb:NAS]\n# path = smb://x\n"))


class AnsichtTests(unittest.TestCase):
    def test_die_benutzte_datei_in_alten_schluesseln(self) -> None:
        erwartet = "\n".join([
            sc.ANSICHT_MARKE,
            "debug=on",
            "language=de-DE",
            "scan_depth=2",
            "scanpath=/data/homebrew",
            "scanpath=/mnt/usb0",
            "mount_read_only=1",
            "backport_fakelib=on",
            "global_fakelib_priority=game",
            "update_emulators=on",
            "emulators_path=/data/shadowmount/emus",
            "",
        ])
        self.assertEqual(erwartet, sc.ansicht(BENUTZT))

    def test_profile_werden_zu_den_alten_zeilen(self) -> None:
        zeilen = sc.ansicht("", PROFILE).splitlines()
        self.assertIn("fakelib_mode=PPSA13197:emulators", zeilen)
        self.assertIn("global_fakelib_exclude=PPSA13197", zeilen)
        self.assertIn("image_rw=Spiel [v1].exfat", zeilen)
        self.assertIn("image_sector=Spiel [v1].exfat:4096", zeilen)

    def test_die_vorlage_zeigt_nichts_aktives(self) -> None:
        self.assertEqual(sc.ANSICHT_MARKE + "\n", sc.ansicht(VORLAGE))

    def test_smb_und_kommentare_kommen_nicht_vor(self) -> None:
        text = sc.ansicht(BENUTZT)
        self.assertNotIn("smb", text)
        self.assertNotIn("fuer die Fehlersuche", text)

    def test_die_ansicht_laesst_sich_wie_die_alte_datei_lesen(self) -> None:
        werte = parse_flat_ini(sc.ansicht(BENUTZT))
        self.assertEqual("on", werte["update_emulators"])
        self.assertEqual(["/data/homebrew", "/mnt/usb0"], parse_flat_ini_multi(sc.ansicht(BENUTZT))["scanpath"])


class RundlaufTests(unittest.TestCase):
    def test_unveraenderte_ansicht_aendert_nichts(self) -> None:
        config, profile, uebergangen = sc.zurueckschreiben(sc.ansicht(BENUTZT, PROFILE), BENUTZT, PROFILE)
        self.assertEqual((BENUTZT, PROFILE, []), (config, profile, uebergangen))

    def test_ein_wert_aendern_laesst_den_rest_wortgleich(self) -> None:
        neu = sc.ansicht(BENUTZT).replace("update_emulators=on", "update_emulators=0")
        config, _profile, uebergangen = sc.zurueckschreiben(neu, BENUTZT)
        self.assertEqual([], uebergangen)
        self.assertEqual(BENUTZT.replace("update_enabled = on", "update_enabled = off"), config)

    def test_auskommentierte_vorlage_wird_scharf_geschaltet(self) -> None:
        neu = sc.ansicht(VORLAGE) + "update_emulators=0\n"
        config, _p, _u = sc.zurueckschreiben(neu, VORLAGE)
        zeilen = config.splitlines()
        self.assertIn("update_enabled = off", zeilen)
        self.assertIn("# update_enabled = on", zeilen, "die Vorlage bleibt als Erklaerung stehen")
        self.assertEqual(zeilen.index("# update_enabled = on") + 1, zeilen.index("update_enabled = off"))
        self.assertEqual(sc.FORMAT_V2, sc.format_erkennen(config))
        self.assertEqual("off", parse_flat_ini(sc.ansicht(config))["update_emulators"])

    def test_schluessel_ohne_vorlage_landet_am_ende_seines_abschnitts(self) -> None:
        neu = sc.ansicht(BENUTZT) + "api_port=10102\n"
        config, _p, _u = sc.zurueckschreiben(neu, BENUTZT)
        self.assertIn("[api]\nport = 10102", config, "fehlender Abschnitt wird angelegt")
        self.assertTrue(config.index("[api]") > config.index("path = /data/shadowmount/emus"))

    def test_scanpfade_hinzufuegen_und_entfernen(self) -> None:
        mehr = sc.ansicht(BENUTZT) + "scanpath=/mnt/usb1\n"
        config, _p, _u = sc.zurueckschreiben(mehr, BENUTZT)
        self.assertEqual(["/data/homebrew", "/mnt/usb0", "/mnt/usb1"],
                         parse_flat_ini_multi(sc.ansicht(config))["scanpath"])
        weniger = sc.ansicht(BENUTZT).replace("scanpath=/data/homebrew\n", "")
        config2, _p, _u = sc.zurueckschreiben(weniger, BENUTZT)
        self.assertEqual(["/mnt/usb0"], parse_flat_ini_multi(sc.ansicht(config2))["scanpath"])
        self.assertIn("# path = /mnt/usb0", config2, "die uebrig gebliebene Zeile ist auskommentiert, nicht geloescht")

    def test_nur_lesen_und_schreibend_beim_einhaengen(self) -> None:
        neu = sc.ansicht(BENUTZT).replace("mount_read_only=1", "mount_read_only=0")
        config, _p, _u = sc.zurueckschreiben(neu, BENUTZT)
        self.assertIn("mode = rw", config)
        self.assertEqual("0", parse_flat_ini(sc.ansicht(config))["mount_read_only"])

    def test_werte_mit_raute_werden_in_anfuehrungszeichen_geschrieben(self) -> None:
        neu = sc.ansicht(BENUTZT).replace("language=de-DE", "language=a # b")
        config, _p, _u = sc.zurueckschreiben(neu, BENUTZT)
        self.assertIn('language = "a # b"', config)
        self.assertEqual("a # b", parse_flat_ini(sc.ansicht(config))["language"])

    def test_alles_andere_bleibt_stehen_smb_und_kommentar(self) -> None:
        neu = sc.ansicht(BENUTZT).replace("scan_depth=2", "scan_depth=1")
        config, _p, _u = sc.zurueckschreiben(neu, BENUTZT)
        self.assertIn("[smb:NAS]\npath = smb://192.168.1.10/games", config)
        self.assertIn("debug = on   # fuer die Fehlersuche", config)

    def test_neue_datei_bekommt_kopf_und_abschnitte(self) -> None:
        config, profile, _u = sc.zurueckschreiben("update_emulators=0\nscanpath=/data/homebrew\n", "", "")
        self.assertTrue(config.startswith("[config]\nversion = 2\n"))
        self.assertIn("[emulators]\nupdate_enabled = off", config)
        self.assertEqual("", profile, "ohne Profil-Aenderung wird profiles.ini nicht angelegt")

    def test_zeilenenden_der_datei_bleiben(self) -> None:
        crlf = BENUTZT.replace("\n", "\r\n")
        neu = sc.ansicht(crlf).replace("update_emulators=on", "update_emulators=0")
        config, _p, _u = sc.zurueckschreiben(neu, crlf)
        self.assertNotIn("\n\n", config.replace("\r\n", "\x00"))
        self.assertEqual(config.count("\r\n"), config.count("\n"))

    def test_schluessel_die_es_nicht_mehr_gibt_werden_gemeldet_nicht_geschrieben(self) -> None:
        neu = sc.ansicht(BENUTZT) + "kstuff_delay=5\n"
        config, _p, uebergangen = sc.zurueckschreiben(neu, BENUTZT)
        self.assertEqual(["kstuff_delay"], uebergangen)
        self.assertNotIn("kstuff", config)


class ProfilTests(unittest.TestCase):
    def test_modus_fuer_ein_spiel_anlegen_aendern_entfernen(self) -> None:
        neu = sc.ansicht("", PROFILE) + "fakelib_mode=PPSA00001:disabled\n"
        _c, profile, _u = sc.zurueckschreiben(neu, "", PROFILE)
        self.assertIn("[game:PPSA00001]\nfakelib = disabled", profile)
        geaendert = sc.ansicht("", profile).replace("PPSA13197:emulators", "PPSA13197:full")
        _c, profile2, _u = sc.zurueckschreiben(geaendert, "", profile)
        self.assertIn("fakelib = full", profile2)
        weg = sc.ansicht("", profile2).replace("fakelib_mode=PPSA00001:disabled\n", "")
        _c, profile3, _u = sc.zurueckschreiben(weg, "", profile2)
        self.assertIn("# fakelib = disabled", profile3)
        self.assertNotIn("PPSA00001:disabled", sc.ansicht("", profile3))

    def test_globale_fakelib_je_spiel_abschalten(self) -> None:
        neu = sc.ansicht("", "") + "global_fakelib_exclude=PPSA12345\n"
        _c, profile, _u = sc.zurueckschreiben(neu, "", "")
        self.assertIn("[game:PPSA12345]\nignore_global_fakelib = on", profile)
        self.assertTrue(profile.startswith("[config]\nversion = 2\n"))

    def test_alter_name_fakelib_exclude_wird_zu_disabled(self) -> None:
        neu = sc.ansicht("", "") + "fakelib_exclude=PPSA99999\n"
        _c, profile, _u = sc.zurueckschreiben(neu, "", "")
        self.assertIn("[game:PPSA99999]\nfakelib = disabled", profile)

    def test_abbilder_modus_und_sektorgroesse(self) -> None:
        neu = sc.ansicht("", "") + "image_ro=Test.exfat\nimage_sector=Test.exfat:512\n"
        _c, profile, _u = sc.zurueckschreiben(neu, "", "")
        self.assertIn("[image:Test.exfat]\nmount_mode = ro\nsector_size = 512", profile)

    def test_abbild_wechsel_rw_nach_ro_behaelt_den_aktiven_modus(self) -> None:
        """Gesamtpruefung 11.11.2026 (R2): ``image_ro`` und ``image_rw`` sind ein Schluessel in ``profiles.ini``.

        Frueher kommentierte die Abarbeitung von ``image_rw`` (Name weg) die Zeile wieder aus, die ``image_ro``
        (Name neu) eben geschrieben hatte; nach dem Wechsel stand kein aktiver ``mount_mode`` mehr da.
        """
        ansicht = sc.ansicht("", PROFILE)
        self.assertIn("image_rw=Spiel [v1].exfat", ansicht.splitlines())
        neu = ansicht.replace("image_rw=Spiel [v1].exfat", "image_ro=Spiel [v1].exfat")
        _c, profile, _u = sc.zurueckschreiben(neu, "", PROFILE)
        self.assertIn("mount_mode = ro", profile.splitlines())
        self.assertNotIn("mount_mode = rw", profile.splitlines())
        zeilen = sc.ansicht("", profile).splitlines()
        self.assertIn("image_ro=Spiel [v1].exfat", zeilen)
        self.assertNotIn("image_rw=Spiel [v1].exfat", zeilen)
        # und zurueck, ro -> rw
        zurueck = sc.ansicht("", profile).replace("image_ro=Spiel [v1].exfat", "image_rw=Spiel [v1].exfat")
        _c, profile2, _u = sc.zurueckschreiben(zurueck, "", profile)
        self.assertIn("image_rw=Spiel [v1].exfat", sc.ansicht("", profile2).splitlines())

    def test_abbild_modus_ganz_entfernen_und_unveraendert_lassen(self) -> None:
        ansicht = sc.ansicht("", PROFILE)
        weg = ansicht.replace("image_rw=Spiel [v1].exfat\n", "")
        _c, profile, _u = sc.zurueckschreiben(weg, "", PROFILE)
        self.assertNotIn("Spiel [v1].exfat", [z for z in sc.ansicht("", profile).splitlines() if z.startswith("image_r")])
        self.assertIn("# mount_mode = rw", profile)
        _c, gleich, _u = sc.zurueckschreiben(ansicht, "", PROFILE)
        self.assertEqual(PROFILE, gleich)

    def test_gross_klein_beim_titel_wird_nicht_doppelt_angelegt(self) -> None:
        neu = sc.ansicht("", PROFILE) + "fakelib_mode=ppsa13197:disabled\n"
        _c, profile, _u = sc.zurueckschreiben(neu, "", PROFILE)
        self.assertEqual(1, profile.lower().count("[game:ppsa13197]"))


class BomTests(unittest.TestCase):
    """config.ini und profiles.ini in "UTF-8 mit BOM" (Pruefung 04.12.2026).

    Gelesen mit ``decode("utf-8")`` steht U+FEFF vor der ersten Zeile, und ``\\s`` uebergeht es nicht. Bis dahin war
    ``\\ufeff[config]`` keine Kopfzeile: Jede Aenderung stellte ein zweites ``[config]`` davor, ein anderer erster
    Abschnitt fehlte in der Ansicht und bekam beim Schreiben einen zweiten Kopf am Ende (auch in profiles.ini), und eine
    Datei mit ``[config]`` als einzigem Abschnitt galt als Format 1 (gemessen). Die Marke bleibt, wo sie war: vorn.
    """

    BOM = chr(0xFEFF)
    #: Dieselbe Datei, aber ``[general]`` steht oben.
    OHNE_CONFIG = BENUTZT.split("\n\n", 1)[1]

    def _texte(self):
        for text in (BENUTZT, self.OHNE_CONFIG, VORLAGE):
            for eol in ("\n", "\r\n"):
                yield text.replace("\n", eol)

    def test_erkennen_wie_ohne_marke(self) -> None:
        self.assertEqual(sc.FORMAT_V2, sc.format_erkennen(self.BOM + "[config]\nversion = 2\n"))
        self.assertEqual(sc.FORMAT_V1, sc.format_erkennen(self.BOM + "debug=1\n"))
        self.assertEqual("", sc.format_erkennen(self.BOM + "# debug=1\n"))
        for text in self._texte():
            with self.subTest(text=text[:30]):
                self.assertEqual(sc.format_erkennen(text), sc.format_erkennen(self.BOM + text))

    def test_eintraege_und_ansicht_wie_ohne_marke(self) -> None:
        for text in self._texte():
            with self.subTest(text=text[:30]):
                self.assertEqual(sc.eintraege(text), sc.eintraege(self.BOM + text))
                self.assertEqual(sc.ansicht(text), sc.ansicht(self.BOM + text))
        self.assertIn("debug=on", sc.ansicht(self.BOM + self.OHNE_CONFIG).splitlines())
        self.assertEqual(sc.ansicht("", PROFILE), sc.ansicht("", self.BOM + PROFILE))

    def test_geschrieben_wird_wie_ohne_marke_und_die_marke_bleibt_vorn(self) -> None:
        for text in self._texte():
            if text.startswith("#"):
                continue                        # die Vorlage hat kein aktives debug
            neu = sc.ansicht(text).replace("debug=on", "debug=off")
            with self.subTest(text=text[:30]):
                ohne, _p, _u = sc.zurueckschreiben(neu, text)
                mit, _p, _u = sc.zurueckschreiben(neu, self.BOM + text)
                self.assertEqual(self.BOM + ohne, mit)
                self.assertEqual(1, mit.count(self.BOM))
                self.assertEqual(1, mit.count("[config]"), mit)
                self.assertEqual(1, mit.count("[general]"), mit)
        neu = sc.ansicht("", PROFILE).replace("PPSA13197:emulators", "PPSA13197:disabled")
        _c, ohne, _u = sc.zurueckschreiben(neu, "", PROFILE)
        _c, mit, _u = sc.zurueckschreiben(neu, "", self.BOM + PROFILE)
        self.assertEqual(self.BOM + ohne, mit)
        self.assertEqual(1, mit.count("[game:PPSA13197]"), mit)

    def test_ohne_aenderung_byte_gleich_und_ohne_marke_kommt_keine(self) -> None:
        config, profile = self.BOM + BENUTZT, self.BOM + PROFILE
        self.assertEqual((config, profile, []), sc.zurueckschreiben(sc.ansicht(config, profile), config, profile))
        neu, _p, _u = sc.zurueckschreiben("update_emulators=0\n", self.BOM)
        self.assertTrue(neu.startswith(self.BOM + "[config]\nversion = 2\n"), repr(neu))
        neu, _p, _u = sc.zurueckschreiben(sc.ansicht(BENUTZT).replace("debug=on", "debug=off"), BENUTZT)
        self.assertNotIn(self.BOM, neu)


class WerteGleichTests(unittest.TestCase):
    """R1: Das Format 2 schreibt ``on``/``off``, das Soll der Einrichtung steht als ``1``/``0``."""

    def test_gleiche_bedeutung_ist_gleich(self) -> None:
        for ist, soll in (("on", "1"), ("ON ", "1"), ("true", "1"), ("yes", "1"), ("1", "1"),
                          ("off", "0"), ("false", "0"), ("No", "0"), ("0", "0")):
            self.assertTrue(sc.werte_gleich(ist, soll), (ist, soll))

    def test_verschiedene_bedeutung_ist_ungleich(self) -> None:
        for ist, soll in (("off", "1"), ("0", "1"), ("on", "0"), ("true", "0"), ("2", "1"), ("", "1")):
            self.assertFalse(sc.werte_gleich(ist, soll), (ist, soll))

    def test_texte_ohne_wahrheitswert_zaehlen_wortgleich(self) -> None:
        self.assertTrue(sc.werte_gleich("/data/fakelib", "/data/fakelib"))
        self.assertTrue(sc.werte_gleich(" full ", "full"))
        self.assertFalse(sc.werte_gleich("full", "emulators"))
        self.assertFalse(sc.werte_gleich("maybe", "1"))

    def test_die_ansicht_des_formats_2_hat_keine_scheinabweichung(self) -> None:
        """Ein v2-Wert ``on`` kommt als ``backport_fakelib=on`` in der Ansicht an und muss zum Soll ``1`` passen."""
        config = "[fakelib]\nenabled = on\n"
        werte = dict(z.split("=", 1) for z in sc.ansicht(config, "").splitlines() if "=" in z)
        self.assertEqual("on", werte["backport_fakelib"])
        self.assertTrue(sc.werte_gleich(werte["backport_fakelib"], "1"))


class WertImFormat2Tests(unittest.TestCase):
    """Pruefung 04.12.2026: Der Mitschnitt-Assistent meldete "[emulators] update_enabled: on -> 0" - in der Datei steht danach
    ``off``. ``wert_im_format_2`` nennt den Wert, wie ``zurueckschreiben`` ihn schreibt."""

    WERTE = ("1", "0", "on", "OFF", " true ", "no", "yes", "false", "ro", "rw", "game", "global", "/data/x", "2048", "maybe")

    def test_beispiele(self) -> None:
        for schluessel, wert, erwartet in (("update_emulators", "0", "off"), ("backport_fakelib", "1", "on"),
                                           ("mount_read_only", "1", "ro"), ("mount_read_only", "off", "rw"),
                                           ("global_fakelib_priority", "game", "game"),
                                           ("api_port", "1", "1"), ("scan_depth", "0", "0"),
                                           ("kstuff_delay", "1", "1"), ("update_emulators", "vielleicht", "vielleicht")):
            with self.subTest(schluessel=schluessel, wert=wert):
                self.assertEqual(erwartet, sc.wert_im_format_2(schluessel, wert))

    def test_genau_der_wert_den_zurueckschreiben_schreibt(self) -> None:
        for alt, abschnitt, neu in sc.SCHLUESSEL:
            for wert in self.WERTE:
                with self.subTest(schluessel=alt, wert=wert):
                    config, _profile, _uebergangen = sc.zurueckschreiben("%s=%s\n" % (alt, wert), "", "")
                    geschrieben = [w for a, k, w in sc.eintraege(config) if (a, k) == (abschnitt, neu)]
                    self.assertEqual([sc.wert_im_format_2(alt, wert.strip())], geschrieben)


class TextTests(unittest.TestCase):
    def test_meldungstexte_bekommen_die_neuen_namen(self) -> None:
        self.assertEqual("Stelle in der config.ini [emulators] update_enabled=off ein.",
                         sc.uebersetzen("Stelle in der config.ini update_emulators=0 ein."))

    def test_ja_nein_werte_bekommen_die_schreibweise_des_formats_2(self) -> None:
        """Pruefung 04.12.2026: Sieben feste Texte nannten im Format 2 ``[emulators] update_enabled=0``,
        ``[emulators] auto_update_ampr=0``, ``[emulators] update_enabled=1`` oder ``[fakelib] enabled=1`` - die Datei schreibt
        ``off``/``on`` (``wert_im_format_2``). Umgeschrieben wird nur der Wert nach ``=`` hinter einem Ja/Nein-Schluessel oder
        ``[mount] mode``, und nur, wenn er allein steht."""
        for alt, neu in (("update_emulators=0", "[emulators] update_enabled=off"),
                         ("(update_emulators = 1).", "([emulators] update_enabled = on)."),
                         ("update_emulators=0 und auto_update_ampr=0.", "[emulators] update_enabled=off und "
                                                                         "[emulators] auto_update_ampr=off."),
                         ("config.ini: backport_fakelib=1, so", "config.ini: [fakelib] enabled=on, so"),
                         ("mount_read_only=1", "[mount] mode=ro"), ("mount_read_only=0", "[mount] mode=rw"),
                         ("quiet_mode=yes", "[general] quiet_mode=on"), ("global_fakelib=FALSE", "[fakelib] global_enabled=off"),
                         ("update_emulators\t=\ttrue", "[emulators] update_enabled\t=\ton"),
                         # schon im neuen Namen (ein eingesetzter Wert, ``debug`` als Wort bleibt sonst stehen)
                         ("[general] debug=1", "[general] debug=on"), ("[mount] mode = 0", "[mount] mode = rw"),
                         # links zaehlt wie beim Namen nur ASCII: wird der Name umgeschrieben, dann auch sein Wert (Runde 5)
                         ("äupdate_emulators=0", "ä[emulators] update_enabled=off"), ("ä[general] debug=1", "ä[general] debug=on"),
                         # bleibt: kein Ja/Nein-Wert, schon neu, kein Ja/Nein-Schluessel
                         ("update_emulators = an", "[emulators] update_enabled = an"),
                         ("auto_update_ampr = attivo", "[emulators] auto_update_ampr = attivo"),
                         ("update_emulators = activé", "[emulators] update_enabled = activé"),
                         ("update_emulators=on", "[emulators] update_enabled=on"),
                         ("[mount] mode=ro", "[mount] mode=ro"), ("mount_read_only=ro", "[mount] mode=ro"),
                         ("api_port=1", "[api] port=1"), ("lvd_ufs_sector_size=0", "[sectors] lvd_ufs=0"),
                         ("[SHADOWMOUNT] exfat_backend=1", "[SHADOWMOUNT] [mount] exfat_backend=1"),
                         ("debug=1", "debug=1")):
            with self.subTest(alt=alt):
                self.assertEqual(neu, sc.uebersetzen(alt))

    def test_ein_wert_der_nicht_allein_steht_bleibt(self) -> None:
        """Ein Wert mit Wortzeichen (anders als beim Namen auch ausserhalb von ASCII und nach einem Punkt), ``/``, ``\\``, ``-``
        oder Endung daran ist kein Ja/Nein-Wert; die Form mit Doppelpunkt nennt links, was in der Datei steht (fehlt es, die
        Vorgabe), rechts den Wert, den das Programm schreibt (Rueckfragen von Aufgabe 7 und vom Mitschnitt); ein Name an einem
        Pfad oder einem ASCII-Wortzeichen bleibt samt Wert - ein alter wie ein schon neuer (Pruefung 04.12.2026, Runden 3 bis 6)."""
        for alt, neu in (("update_emulators=0ä", "[emulators] update_enabled=0ä"),
                         ("update_emulators=1\\x", "[emulators] update_enabled=1\\x"),
                         ("_[general] debug=1", "_[general] debug=1"),
                         ("1[general] debug=1", "1[general] debug=1"),
                         ("update_emulators = 1é", "[emulators] update_enabled = 1é"),
                         ("update_emulators=0.ä", "[emulators] update_enabled=0.ä"),
                         ("update_emulators=0._x", "[emulators] update_enabled=0._x"),
                         ("/[emulators] update_enabled=0", "/[emulators] update_enabled=0"),
                         (r"D:\Sicherung\[general] debug=1", r"D:\Sicherung\[general] debug=1"),
                         ("x-[general] debug=1", "x-[general] debug=1"),
                         ("Datei.[mount] mode=1", "Datei.[mount] mode=1"),
                         ("x[fakelib] enabled=1", "x[fakelib] enabled=1"),
                         ("update_emulators=0_alt", "[emulators] update_enabled=0_alt"),
                         ("update_emulators=1.5", "[emulators] update_enabled=1.5"),
                         ("update_emulators=1.txt", "[emulators] update_enabled=1.txt"),
                         ("update_emulators=1/0", "[emulators] update_enabled=1/0"),
                         ("update_emulators=0-Schalter", "[emulators] update_enabled=0-Schalter"),
                         ("update_emulators=0x1", "[emulators] update_enabled=0x1"),
                         ('update_emulators="1"', '[emulators] update_enabled="1"'),
                         ("update_emulators=\n1", "[emulators] update_enabled=\n1"),
                         ("   update_emulators: 1 -> 0", "   [emulators] update_enabled: 1 -> 0"),
                         ("/data/update_emulators=1", "/data/update_emulators=1"),
                         ("update_emulators.ini=1", "update_emulators.ini=1")):
            with self.subTest(alt=alt):
                self.assertEqual(neu, sc.uebersetzen(alt))

    def test_jeder_ja_nein_schluessel_mit_jedem_wert(self) -> None:
        """Alle 14 Ja/Nein-Schluessel und ``mount_read_only``, jeder Wert, den das Format 2 annimmt (auch gross geschrieben) -
        so, wie ``zurueckschreiben`` ihn schreibt."""
        schluessel = sorted(sc._WAHRHEITSWERTE | {"mount_read_only"})
        self.assertEqual(15, len(schluessel))
        for alt in schluessel:
            for wert in sc._AN + sc._AUS + tuple(w.upper() for w in sc._AN + sc._AUS):
                with self.subTest(schluessel=alt, wert=wert):
                    soll = sc.wert_im_format_2(alt, wert)
                    self.assertIn(soll, ("on", "off", "ro", "rw"))
                    self.assertEqual("x %s=%s y" % (sc._ANZEIGE[alt], soll),
                                     sc.uebersetzen("x %s=%s y" % (sc._ANZEIGE[alt], wert)))
                    if alt in sc._UEBERSETZBAR:
                        self.assertEqual("x %s=%s y" % (sc._ANZEIGE[alt], soll), sc.uebersetzen("x %s=%s y" % (alt, wert)))

    def test_in_den_vorlagen_bleibt_kein_alter_wert(self) -> None:
        """Pruefung 04.12.2026: Nach ``uebersetzen`` steht in keinem Programmtext ein Ja/Nein-Schluessel des Formats 2 mit
        ``0``/``1``/``true``/``no`` ... - auch in keinem neuen."""
        import re
        from ps5_validator.utils.i18n import STRINGS
        alt_von = {sc._ANZEIGE[k]: k for k in sc._WAHRHEITSWERTE | {"mount_read_only"}}
        muster = re.compile(r"(\[[a-z_]+\] [a-z_]+)[ \t]*=[ \t]*([A-Za-z0-9]+)")

        def reste(text: str) -> "list[str]":
            return [t.group(0) for t in muster.finditer(text)
                    if t.group(1) in alt_von and sc.wert_im_format_2(alt_von[t.group(1)], t.group(2)) != t.group(2)]

        self.assertTrue(reste("[emulators] update_enabled=0"), "die Pruefung selbst muss diese Form sehen")
        gefunden = ["%s/%s: %r" % (schluessel, sprache, rest) for schluessel, sprachen in STRINGS.items()
                    for sprache, text in sprachen.items() if isinstance(text, str) for rest in reste(sc.uebersetzen(text))]
        self.assertEqual([], gefunden, "Ja/Nein-Wert in alter Schreibweise nach uebersetzen")

    def test_gewoehnliche_woerter_bleiben(self) -> None:
        text = "Das debug.log zeigt die language und den Debug-Bau."
        self.assertEqual(text, sc.uebersetzen(text))

    def test_laengere_namen_werden_nicht_zerrissen(self) -> None:
        self.assertEqual("profiles.ini [game:ID] ignore_global_fakelib", sc.uebersetzen("global_fakelib_exclude"))
        self.assertEqual("[fakelib] global_enabled", sc.uebersetzen("global_fakelib"))
        # Pruefung 03.12.2026, Runde 5, H2: ein Name mit ``_``-Anhang ist ein anderes Wort (Einstellung ``backport_fakelib_ordner``)
        for anders in ("global_fakelib_foo", "backport_fakelib_ordner", "image_sector_size"):
            with self.subTest(anders=anders):
                self.assertEqual(anders, sc.uebersetzen(anders))

    def test_ein_zweiter_durchgang_aendert_nichts(self) -> None:
        """Pruefung 03.12.2026: Zehn Schluessel behalten im Format 2 ihren Namen, acht davon schreibt ``uebersetzen`` um
        (``quiet_mode`` -> ``[general] quiet_mode``); ein zweiter Durchgang (ein schon uebersetzter Satz als Wert in ``GUI._t``)
        machte ``[general] [general] quiet_mode`` daraus."""
        from ps5_validator.utils.i18n import STRINGS
        gemischt = ["[x] quiet_mode und ampr_update_url", "[SHADOWMOUNT] exfat_backend=1, ufs_backend=0",
                    "quiet_mode quiet_mode", "[general] quiet_mode und quiet_mode",
                    "update_emulators=0, mount_read_only=1 und [mount] mode = 0, quiet_mode=yes"]
        for text in list(sc._ANZEIGE) + gemischt + [t for s in STRINGS.values() for t in s.values() if isinstance(t, str)]:
            einmal = sc.uebersetzen(text)
            if einmal != sc.uebersetzen(einmal):
                self.fail("zweimal umgeschrieben: %r -> %r" % (text[:80], sc.uebersetzen(einmal)[:80]))
        self.assertEqual("[general] quiet_mode", sc.uebersetzen(sc.uebersetzen("quiet_mode")))
        self.assertEqual("[general] quiet_mode und [general] quiet_mode",
                         sc.uebersetzen(sc.uebersetzen("[general] quiet_mode und quiet_mode")))

    def test_pfade_und_dateinamen_bleiben(self) -> None:
        """Pruefung 03.12.2026: ``GUI._t`` schreibt den fertigen Satz samt Werten um - ein Pfad ist kein Schluessel."""
        for pfad in ("data/quiet_mode.txt", "quiet_mode.txt", r"C:\Spiele\scanpath\x.exfat", "/mnt/usb0/scanpath/",
                     "/data/shadowmount/exfat_backend", r"D:\scanpath", "scanpath/Spiel", r"scanpath\Spiel",
                     "/data/ufs_backend.log", "api_port.cfg", r"\\NAS\freigabe\global_fakelib\a", "quiet_mode-Sicherung.txt",
                     "Sicherung-quiet_mode", "x.scanpath", "/data/.scanpath", "scanpath.1", "api_port.CFG",
                     "scanpath.exfat", "quiet_mode.ffpfsc", "quiet_mode2.txt",
                     # keine Pfade, aber ebenso unveraendert: schon in der neuen Schreibweise
                     "[emulators] auto_update_ampr", "[general] quiet_mode"):
            with self.subTest(pfad=pfad):
                self.assertEqual(pfad, sc.uebersetzen(pfad))

    def test_satzzeichen_um_den_namen_stoeren_nicht(self) -> None:
        for alt, neu in (("(update_emulators)", "([emulators] update_enabled)"),
                         ("„update_emulators“", "„[emulators] update_enabled“"),
                         ("Stelle update_emulators.", "Stelle [emulators] update_enabled."),
                         ("(Schalter update_emulators.)", "(Schalter [emulators] update_enabled.)"),
                         ("update_emulators.\nweiter", "[emulators] update_enabled.\nweiter"),
                         ("update_emulators, scanpath", "[emulators] update_enabled, [scan] path"),
                         ("global_fakelib_priority;", "[fakelib] global_priority;"),
                         ("scanpath=/mnt/usb0/", "[scan] path=/mnt/usb0/"),
                         ("Pfad /data/x und scanpath", "Pfad /data/x und [scan] path"),
                         # Die Zeilen der Frage "amprgen.q_config_why" ("   %s: %s -> %s") und ein Name mitten im Satz:
                         ("   update_emulators: 1 -> 0", "   [emulators] update_enabled: 1 -> 0"),
                         ("quiet_mode steht auf aus", "[general] quiet_mode steht auf aus"),
                         # Nur der eigene Abschnitt davor zaehlt als "schon umgeschrieben" (Pruefung 03.12.2026, Runde 1, B2):
                         ("[SHADOWMOUNT] update_emulators=1", "[SHADOWMOUNT] [emulators] update_enabled=on"),
                         ("[x] quiet_mode", "[x] [general] quiet_mode"),
                         ("[scan] quiet_mode", "[scan] [general] quiet_mode"),
                         ("[PS5] [12:00:01] scanpath=/mnt/usb0 update_emulators=1",
                          "[PS5] [12:00:01] [scan] path=/mnt/usb0 [emulators] update_enabled=on")):
            with self.subTest(alt=alt):
                self.assertEqual(neu, sc.uebersetzen(alt))

    def test_jeder_name_wird_umgeschrieben(self) -> None:
        """Pruefung 03.12.2026, Runde 4, B1: ``_ersetzen`` laesst einen Namen nur stehen, wenn sein eigener Abschnitt davor steht.
        Ohne die Bedingung ``neu.endswith(" " + alt)`` waere der Abschnitt bei neun Namen leer (``mount_read_only`` ->
        ``[mount] mode``) - ``endswith("")`` ist immer wahr, und sie blieben alt, ohne dass eine Vorlage es zeigt."""
        for name in sc._UEBERSETZBAR:
            with self.subTest(name=name):
                self.assertEqual(sc._ANZEIGE[name], sc.uebersetzen(name))
                self.assertEqual("x %s y" % sc._ANZEIGE[name], sc.uebersetzen("x %s y" % name))

    def test_in_den_vorlagen_bleibt_kein_alter_name(self) -> None:
        """Pruefung 03.12.2026, Runde 2, B2: Ein Name an ``/``, ``\\``, ``-`` oder einer Endung bleibt stehen (Pfade). Ein neuer
        Meldungstext wie "der update_emulators-Schalter" bliebe deshalb still beim alten Namen - hier faellt er auf."""
        import re
        from ps5_validator.utils.i18n import STRINGS
        wort = re.compile(r"(?<![A-Za-z0-9_])(" + "|".join(re.escape(k) for k in sc._UEBERSETZBAR) + r")(?![A-Za-z0-9_])")

        def reste(neu: str) -> "list[str]":
            """Alte Namen in einem schon umgeschriebenen Text (ohne die, vor denen ihr Abschnitt steht)."""
            gefunden = []
            for treffer in wort.finditer(neu):
                name, anzeige = treffer.group(1), sc._ANZEIGE[treffer.group(1)]
                if anzeige.endswith(" " + name) and neu.endswith(anzeige[:-len(name)], 0, treffer.start()):
                    continue                                      # schon in der neuen Schreibweise
                gefunden.append(neu[max(0, treffer.start() - 30):treffer.end() + 20])
            return gefunden

        self.assertTrue(reste("der update_emulators-Schalter"), "die Pruefung selbst muss diese Form sehen")
        self.assertFalse(reste("[general] quiet_mode und [emulators] update_enabled"))
        gefunden = ["%s/%s: %r" % (schluessel, sprache, rest) for schluessel, sprachen in STRINGS.items()
                    for sprache, text in sprachen.items() if isinstance(text, str) for rest in reste(sc.uebersetzen(text))]
        self.assertEqual([], gefunden, "alter Schluesselname nach uebersetzen")

    def test_anzeigename_und_tabelle(self) -> None:
        self.assertEqual("[scan] path", sc.anzeigename("scanpath"))
        self.assertEqual("unbekannt", sc.anzeigename("unbekannt"))
        alt = [a for a, _s, _n in sc.SCHLUESSEL]
        self.assertEqual(len(alt), len(set(alt)), "jeder alte Schluessel nur einmal")
        neu = [(s, n) for _a, s, n in sc.SCHLUESSEL]
        self.assertEqual(len(neu), len(set(neu)), "jedes Paar Abschnitt/Schluessel nur einmal")
        self.assertEqual(36, len(sc.SCHLUESSEL), "sm_config_keys[] von 1.7beta12 hat 36 Eintraege")


class EintragAnzeigeTests(unittest.TestCase):
    """Ein Eintrag der Ansicht als Wert einer Meldung (Pruefung 04.12.2026).

    ``GUI._t`` schreibt den fertigen Satz samt eingesetzter Werte um. Ein roh eingesetztes ``fakelib_exclude=PPSA01234``
    wurde dabei zu ``profiles.ini [game:ID] fakelib = disabled=PPSA01234``, ``fakelib_mode=PPSA01234:disabled`` zu
    ``profiles.ini [game:ID] fakelib=PPSA01234:disabled``. ``eintrag_anzeige`` nennt Abschnitt und Zeile so, wie
    ``zurueckschreiben`` sie in die Datei schriebe.
    """

    FAELLE = {
        "fakelib_exclude=PPSA01234": "[game:PPSA01234] fakelib = disabled",
        "fakelib_mode=PPSA01234:disabled": "[game:PPSA01234] fakelib = disabled",
        "fakelib_mode=PPSA01234:Full": "[game:PPSA01234] fakelib = full",
        "global_fakelib_exclude=PPSA01234": "[game:PPSA01234] ignore_global_fakelib = on",
        "image_ro=Spiel [v1].exfat": "[image:Spiel [v1].exfat] mount_mode = ro",
        "image_rw=Spiel.ffpfs": "[image:Spiel.ffpfs] mount_mode = rw",
        "image_sector=Spiel.exfat:4096": "[image:Spiel.exfat] sector_size = 4096",
        "fakelib_default_mode=disabled": "[fakelib] default_mode = disabled",
        "mount_read_only=1": "[mount] mode = ro",
        "mount_read_only=0": "[mount] mode = rw",
        "update_emulators=1": "[emulators] update_enabled = on",
        "quiet_mode=no": "[general] quiet_mode = off",
        "global_fakelib_priority=global": "[fakelib] global_priority = global",
        "scanpath=/data/homebrew": "[scan] path = /data/homebrew",
        "global_fakelib_path=/data/a #b": '[fakelib] global_path = "/data/a #b"',
        " fakelib_exclude = PPSA01234 ": "[game:PPSA01234] fakelib = disabled",
    }

    def test_jede_art_von_eintrag(self) -> None:
        for eintrag, zeile in self.FAELLE.items():
            with self.subTest(eintrag=eintrag):
                self.assertEqual(zeile, sc.eintrag_anzeige(eintrag))

    def test_genau_die_zeile_die_zurueckschreiben_schreibt(self) -> None:
        """Die Meldung nennt wortgleich Kopf- und Schluesselzeile, die das Programm selbst in ``config.ini`` oder ``profiles.ini``
        schriebe (in eine leere Datei: ``[config]``/``version = 2``, dann der Abschnitt mit genau dieser einen Zeile)."""
        for eintrag in self.FAELLE:
            with self.subTest(eintrag=eintrag):
                config, profile, uebergangen = sc.zurueckschreiben(eintrag + "\n", "", "")
                self.assertEqual([], uebergangen)
                zeilen = [z for z in (config + profile).splitlines() if z.strip() and z not in ("[config]", "version = 2")]
                self.assertEqual(2, len(zeilen), zeilen)
                self.assertEqual(sc.eintrag_anzeige(eintrag), "%s %s" % tuple(zeilen))

    def test_jeder_schluessel_bekommt_abschnitt_und_neuen_namen(self) -> None:
        """Alle 36 Schluessel - auch die zehn, die im Format 2 gleich heissen (``[general] quiet_mode``)."""
        for alt, abschnitt, neu in sc.SCHLUESSEL:
            with self.subTest(schluessel=alt):
                self.assertTrue(sc.eintrag_anzeige("%s=1" % alt).startswith("[%s] %s = " % (abschnitt, neu)))

    def test_der_satz_bleibt_auch_nach_uebersetzen_so(self) -> None:
        """``_t`` schickt den fertigen Satz noch durch ``uebersetzen`` - die eingesetzte Zeile darf sich nicht mehr aendern."""
        eintraege = list(self.FAELLE) + ["%s=1" % alt for alt, _abschnitt, _neu in sc.SCHLUESSEL]
        for eintrag in eintraege:
            with self.subTest(eintrag=eintrag):
                satz = "In der profiles.ini steht „%s“ – dadurch keine fakelib." % sc.eintrag_anzeige(eintrag)
                self.assertEqual(satz, sc.uebersetzen(satz))

    def test_was_sich_nicht_lesen_laesst_geht_durch_uebersetzen(self) -> None:
        for eintrag, erwartet in (("", ""), ("   ", ""), ("kstuff_delay=3", "kstuff_delay=3"),
                                  ("update_emulators", "[emulators] update_enabled")):
            with self.subTest(eintrag=eintrag):
                self.assertEqual(erwartet, sc.eintrag_anzeige(eintrag))


if __name__ == "__main__":
    unittest.main()
