"""Tests fuer ps5_validator.utils.ini_config (flaches key=value-INI-Format)."""
import unittest

from ps5_validator.utils.ini_config import (
    BOM,
    ERSATZZEICHEN,
    anzeigbar,
    datei_bytes,
    datei_text,
    mehrfach_schluessel,
    merge_flat_ini,
    ohne_bom,
    parse_flat_ini,
    parse_flat_ini_multi,
    render_flat_ini,
    wert_nach_bearbeitung,
)


class IniConfigTests(unittest.TestCase):
    def test_parse_ignores_comments_and_blank_lines(self) -> None:
        text = "\n".join([
            "# comment", "; also a comment", "", "debug=1", "scan_depth=2",
        ])
        parsed = parse_flat_ini(text)
        self.assertEqual(parsed, {"debug": "1", "scan_depth": "2"})

    def test_parse_strips_whitespace_around_key_and_value(self) -> None:
        parsed = parse_flat_ini("  key  =  value with spaces  ")
        self.assertEqual(parsed, {"key": "value with spaces"})

    def test_parse_last_duplicate_key_wins(self) -> None:
        parsed = parse_flat_ini("debug=0\ndebug=1")
        self.assertEqual(parsed["debug"], "1")

    def test_render_skips_empty_values(self) -> None:
        text = render_flat_ini({"debug": "1", "empty": "", "none_value": None})
        self.assertIn("debug=1", text)
        self.assertNotIn("empty=", text)
        self.assertNotIn("none_value=", text)

    def test_render_with_header_comment(self) -> None:
        text = render_flat_ini({"debug": "1"}, header_comment="Generated\nDo not edit by hand")
        lines = text.splitlines()
        self.assertEqual(lines[0], "# Generated")
        self.assertEqual(lines[1], "# Do not edit by hand")
        self.assertIn("debug=1", lines)

    def test_roundtrip(self) -> None:
        data = {"a": "1", "b": "two words", "c": "3"}
        text = render_flat_ini(data)
        self.assertEqual(parse_flat_ini(text), data)


class MergeFlatIniTests(unittest.TestCase):
    """Zurückschreiben darf den Aufbau der Datei nicht zerstören.

    Die Konfigurationen auf der Konsole sind Vorlagen, in denen fast alles als
    Kommentar erklärt ist – `/data/shadowmount/config.ini` hat 146 Zeilen und
    keinen einzigen aktiven Eintrag. Ein Neuaufbau aus dem Wörterbuch hätte
    daraus drei Zeilen gemacht.
    """

    VORLAGE = (
        "# ShadowMount runtime config example\n"
        "#\n"
        "# 1. Uncomment only the parameters you really want to override.\n"
        "\n"
        "## scanpath=/data/homebrew\n"
        "# mount_timeout=15\n"
        "debug=1\n"
        "verbose=0\n"
    )

    def test_kommentare_und_leerzeilen_bleiben(self) -> None:
        ergebnis = merge_flat_ini(self.VORLAGE, {"debug": "1", "verbose": "0"})
        self.assertIn("# ShadowMount runtime config example", ergebnis)
        self.assertIn("## scanpath=/data/homebrew", ergebnis)
        self.assertIn("# mount_timeout=15", ergebnis)
        self.assertIn("", ergebnis.splitlines())

    def test_bestehender_wert_wird_geaendert(self) -> None:
        ergebnis = merge_flat_ini(self.VORLAGE, {"debug": "0", "verbose": "0"})
        self.assertIn("debug=0", ergebnis)
        self.assertNotIn("debug=1", ergebnis)

    def test_neuer_eintrag_wird_angehaengt(self) -> None:
        ergebnis = merge_flat_ini(self.VORLAGE, {"debug": "1", "verbose": "0", "mount_timeout": "30"},
                                  header_comment="Testlauf")
        self.assertIn("mount_timeout=30", ergebnis)
        self.assertIn("# Testlauf", ergebnis)
        # Die auskommentierte Vorlagenzeile bleibt daneben bestehen.
        self.assertIn("# mount_timeout=15", ergebnis)

    def test_entfernter_eintrag_wird_auskommentiert_nicht_geloescht(self) -> None:
        ergebnis = merge_flat_ini(self.VORLAGE, {"debug": "1"})
        self.assertIn("# verbose=0", ergebnis)
        self.assertNotIn("\nverbose=0", ergebnis)

    def test_geleerter_wert_wird_auskommentiert(self) -> None:
        ergebnis = merge_flat_ini(self.VORLAGE, {"debug": "", "verbose": "0"})
        self.assertIn("# debug=1", ergebnis)

    def test_ohne_aenderung_bleibt_die_datei_gleich(self) -> None:
        daten = parse_flat_ini(self.VORLAGE)
        ergebnis = merge_flat_ini(self.VORLAGE, daten)
        self.assertEqual(ergebnis.strip(), self.VORLAGE.strip())

    def test_reine_kommentardatei_verliert_nichts(self) -> None:
        """Der Fall der Konsole: Vorlage ohne einen einzigen aktiven Eintrag."""
        vorlage = "\n".join(f"# Zeile {i}" for i in range(1, 41)) + "\n"
        ergebnis = merge_flat_ini(vorlage, {"neuer_schluessel": "1"}, header_comment="Kopf")
        self.assertGreaterEqual(len(ergebnis.splitlines()), 41)
        self.assertIn("# Zeile 40", ergebnis)
        self.assertIn("neuer_schluessel=1", ergebnis)


class WiederholbareSchluesselTests(unittest.TestCase):
    """Ein Schluessel darf auf mehreren Zeilen stehen - und muss es bleiben.

    Die Anleitung von ShadowMount+ fuehrt sieben solche Schluessel, darunter
    ``scanpath``: "can be repeated on multiple lines". Ein Woerterbuch kann das
    nicht abbilden - :func:`parse_flat_ini` behaelt nur den letzten Wert.

    Bis zum 05.09.2026 schrieb :func:`merge_flat_ini` diesen einen Wert
    daraufhin in **jede** Zeile des Schluessels. Aus drei Suchpfaden wurde
    dreimal derselbe; die uebrigen waren nicht nur geloescht, sondern durch
    Dubletten ersetzt. Das wiegt schwer, weil dieselbe Anleitung sagt: "If at
    least one scanpath=... is present, only those custom paths are used" - an
    den verlorenen Orten sucht die Konsole also nie wieder.
    """

    VORLAGE = "\n".join([
        "# ShadowMount+",
        "scanpath=/mnt/usb0",
        "scanpath=/mnt/usb1",
        "scanpath=/data/spiele",
        "image_ro=Spiel.ffpkg",
        "image_ro=Anderes.ffpkg",
        "api_port=9021",
    ])

    def test_mehrfache_werden_erkannt(self) -> None:
        self.assertEqual({"scanpath", "image_ro"},
                         mehrfach_schluessel(self.VORLAGE))

    def test_einfache_gelten_nicht_als_mehrfach(self) -> None:
        """Sonst waere gleich die halbe Datei unveraenderlich."""
        self.assertNotIn("api_port", mehrfach_schluessel(self.VORLAGE))

    def test_auskommentierte_zaehlen_nicht(self) -> None:
        """Die Vorlage der Konsole fuehrt Beispiele als Kommentar - dreimal
        ``## scanpath=...`` macht den Schluessel nicht wiederholt."""
        text = "scanpath=/mnt/usb0\n# scanpath=/data/homebrew\n; scanpath=/x"
        self.assertEqual(set(), mehrfach_schluessel(text))

    def test_alle_zeilen_ueberleben_das_zurueckschreiben(self) -> None:
        daten = parse_flat_ini(self.VORLAGE)
        daten["api_port"] = "9099"          # eine echte Aenderung daneben
        ergebnis = merge_flat_ini(self.VORLAGE, daten)
        self.assertEqual(
            ["scanpath=/mnt/usb0", "scanpath=/mnt/usb1", "scanpath=/data/spiele"],
            [z for z in ergebnis.splitlines() if z.startswith("scanpath=")],
            "Die Suchpfade wurden veraendert - an den verlorenen Orten sucht "
            "die Konsole nie wieder.")
        self.assertEqual(
            ["image_ro=Spiel.ffpkg", "image_ro=Anderes.ffpkg"],
            [z for z in ergebnis.splitlines() if z.startswith("image_ro=")])
        # Was einfach dasteht, muss weiterhin aenderbar sein.
        self.assertIn("api_port=9099", ergebnis)

    def test_auch_ein_geaenderter_wert_richtet_keinen_schaden_an(self) -> None:
        """Der Editor zeigt nur einen Wert - was der Anwender damit tut, darf
        die uebrigen Zeilen nicht treffen."""
        daten = parse_flat_ini(self.VORLAGE)
        daten["scanpath"] = "/etwas/ganz/anderes"
        ergebnis = merge_flat_ini(self.VORLAGE, daten)
        self.assertNotIn("/etwas/ganz/anderes", ergebnis)
        self.assertEqual(
            3, len([z for z in ergebnis.splitlines() if z.startswith("scanpath=")]))


class BomTests(unittest.TestCase):
    """Eine Datei in "UTF-8 mit BOM" (Pruefung 04.12.2026).

    Gelesen mit ``decode("utf-8")`` steht U+FEFF als erstes Zeichen im Text; ``str.strip`` nimmt es nicht weg. Bis
    dahin hiess der erste Schluessel ``\\ufeffbackport_fakelib``: Der Mitschnitt-Assistent sah ``backport_fakelib=0``
    nicht, und eine Aenderung liess die erste Zeile stehen und haengte den Schluessel ein zweites Mal an (gemessen).
    """

    AKTIV = "backport_fakelib=0\r\n# update_emulators=1\r\nscanpath=/data/homebrew\r\nscanpath=/mnt/usb0\r\n"
    KOMMENTAR = "# ShadowMountPlus configuration, a=b\r\nbackport_fakelib=0\r\n"

    def test_gelesen_wird_wie_ohne_bom(self) -> None:
        for text in (self.AKTIV, self.KOMMENTAR, "scanpath=/a\nscanpath=/b\n"):
            with self.subTest(text=text):
                self.assertEqual(parse_flat_ini(text), parse_flat_ini(BOM + text))
                self.assertEqual(parse_flat_ini_multi(text), parse_flat_ini_multi(BOM + text))
                self.assertEqual(mehrfach_schluessel(text), mehrfach_schluessel(BOM + text))
        self.assertEqual("0", parse_flat_ini(BOM + self.AKTIV)["backport_fakelib"])
        self.assertEqual({"scanpath"}, mehrfach_schluessel(BOM + "scanpath=/a\nscanpath=/b\n"))

    def test_die_marke_bleibt_vorn_und_der_wert_in_seiner_zeile(self) -> None:
        for text in (self.AKTIV, self.KOMMENTAR):
            daten = {**parse_flat_ini_multi(text), "backport_fakelib": "1"}
            with self.subTest(text=text):
                ohne = merge_flat_ini(text, daten)
                mit = merge_flat_ini(BOM + text, daten)
                self.assertEqual(BOM + ohne, mit)
                self.assertEqual(1, mit.count("backport_fakelib="), mit)
                self.assertEqual(1, mit.count(BOM), "Die Marke steht genau einmal da, und zwar vorn.")

    def test_ohne_aenderung_bleibt_die_datei_samt_marke(self) -> None:
        text = BOM + self.AKTIV.replace("\r\n", "\n")
        self.assertEqual(text, merge_flat_ini(text, parse_flat_ini_multi(text)))

    def test_nur_die_marke_am_anfang_zaehlt(self) -> None:
        """Ein U+FEFF mitten in der Datei ist ein Zeichen wie jedes andere; eine zweite Marke vorn ebenso."""
        self.assertEqual("a=1\n", ohne_bom(BOM + "a=1\n"))
        self.assertEqual(BOM + "a=1\n", ohne_bom(BOM + BOM + "a=1\n"))
        self.assertEqual("a=" + BOM + "\n", ohne_bom("a=" + BOM + "\n"))
        self.assertEqual("", ohne_bom(None))
        self.assertEqual(BOM + "x=1\n", merge_flat_ini(BOM + "x=0\n", {"x": "1"}))
        self.assertEqual("x=1\n", merge_flat_ini("x=0\n", {"x": "1"}), "Ohne Marke kommt keine hinzu.")
        self.assertEqual(BOM + "\n", merge_flat_ini(BOM, {}))


class DateiTextTests(unittest.TestCase):
    """Eine Datei, die nicht in UTF-8 vorliegt, kommt Byte fuer Byte zurueck (Pruefung 04.12.2026).

    Ein Windows-Editor speichert "ANSI" (cp1252): ``ue`` ist dort ``FC`` und kein gueltiges UTF-8. Bis dahin lasen
    alle Wege mit ``decode("utf-8", "replace")``, und jedes Zurueckschreiben legte ``EF BF BD`` an seine Stelle - auch
    in Zeilen, die niemand angefasst hatte (gemessen am Mitschnitt-Assistenten und am Editor).
    """

    ANSI = b"# Spiele f\xfcr mich (ANSI)\r\nscanpath=/mnt/k\xe4se\r\nk\xe4se=1\r\nlose=\x80\xff\r\n"

    def test_jedes_byte_kommt_zurueck(self) -> None:
        for roh in (self.ANSI, b"", b"\xef\xbb\xbfa=1\n", "für".encode("utf-8") + b" \xfc", bytes(range(256))):
            with self.subTest(roh=roh):
                self.assertEqual(roh, datei_bytes(datei_text(roh)))

    def test_gueltiges_utf8_liest_sich_wie_bisher(self) -> None:
        roh = "# für → mich\nscanpath=/mnt/käse\n".encode("utf-8")
        self.assertEqual(roh.decode("utf-8"), datei_text(roh))
        self.assertEqual(roh.decode("utf-8"), anzeigbar(datei_text(roh)))

    def test_angezeigt_wird_wie_bisher_gelesen(self) -> None:
        """U+FFFD je ungueltiger Folge - genau der Text, den ``"replace"`` ergab; nie ein Surrogat."""
        self.assertEqual(self.ANSI.decode("utf-8", "replace"), anzeigbar(datei_text(self.ANSI)))
        self.assertFalse([z for z in anzeigbar(datei_text(self.ANSI)) if 0xD800 <= ord(z) <= 0xDFFF])
        self.assertEqual("abc", anzeigbar("abc"))
        self.assertEqual("", anzeigbar(None))

    def test_aendern_laesst_die_uebrigen_bytes_stehen(self) -> None:
        text = datei_text(self.ANSI)
        neu = datei_bytes(merge_flat_ini(text, {**parse_flat_ini_multi(text), "lose": "1"}))
        zeilen = neu.split(b"\n")
        for zeile in (b"# Spiele f\xfcr mich (ANSI)", b"scanpath=/mnt/k\xe4se", b"k\xe4se=1", b"lose=1"):
            self.assertIn(zeile, zeilen)
        self.assertNotIn(b"\xef\xbf\xbd", neu)
        self.assertEqual({"scanpath": "/mnt/k" + ERSATZZEICHEN + "se", "k" + ERSATZZEICHEN + "se": "1"},
                         {anzeigbar(k): anzeigbar(v) for k, v in parse_flat_ini(text).items() if k != "lose"})

    def test_ein_fremdes_surrogat_bricht_das_schreiben_nicht_ab(self) -> None:
        """Nur U+DC80..U+DCFF stammen aus dem Lesen; jedes andere wird zum Ersatzzeichen statt zum Abbruch."""
        self.assertEqual(b"a\xef\xbf\xbdb\xfc", datei_bytes("a" + chr(0xD800) + "b" + chr(0xDCFC)))
        self.assertEqual("a" + ERSATZZEICHEN + "b" + ERSATZZEICHEN, anzeigbar("a" + chr(0xDFFF) + "b" + chr(0xDCFC)))


class WertNachBearbeitungTests(unittest.TestCase):
    """Was der Anwender im Editor nicht geaendert hat, behaelt seine gelesenen Bytes (Pruefrunde 04.12.2026)."""

    FUER = "/data/f" + chr(0xDCFC) + "r"          # gelesen aus /data/f + Byte FC + r
    FUER_ANZEIGE = "/data/f" + ERSATZZEICHEN + "r"

    def test_unveraendert_bleibt_der_alte_wert(self) -> None:
        self.assertEqual(self.FUER, wert_nach_bearbeitung(self.FUER_ANZEIGE, self.FUER))
        self.assertEqual(self.FUER, wert_nach_bearbeitung(self.FUER_ANZEIGE, self.FUER, mehrfach=True))

    def test_im_mehrfachwert_behaelt_der_unberuehrte_teil_sein_byte(self) -> None:
        alt = "/mnt/usb0 | " + self.FUER
        neu = wert_nach_bearbeitung("/mnt/usb1 | " + self.FUER_ANZEIGE, alt, mehrfach=True)
        self.assertEqual("/mnt/usb1 | " + self.FUER, neu)
        self.assertEqual(b"/mnt/usb1 | /data/f\xfcr", datei_bytes(neu))

    def test_auch_umgestellt_und_mit_neuem_teil(self) -> None:
        alt = "/mnt/usb0 | " + self.FUER
        neu = wert_nach_bearbeitung(self.FUER_ANZEIGE + " | /mnt/usb0 | /mnt/ext0", alt, mehrfach=True)
        self.assertEqual(self.FUER + " | /mnt/usb0 | /mnt/ext0", neu)

    def test_ein_selbst_geaenderter_teil_wird_geschrieben_wie_er_dasteht(self) -> None:
        alt = "/mnt/usb0 | " + self.FUER
        neu = wert_nach_bearbeitung("/mnt/usb0 | /data/f" + ERSATZZEICHEN + "r2", alt, mehrfach=True)
        self.assertEqual("/mnt/usb0 | /data/f" + ERSATZZEICHEN + "r2", neu)

    def test_ohne_ersatz_bleibt_die_eingabe_wie_getippt(self) -> None:
        """Nichts zu retten: Die Eingabe kommt unveraendert zurueck (auch ihre Abstaende)."""
        self.assertEqual("/a|/b", wert_nach_bearbeitung("/a|/b", "/a | /c", mehrfach=True))

    def test_ohne_mehrfach_wird_nicht_zerlegt(self) -> None:
        """Ausserhalb der wiederholbaren Schluessel gehoert ein | zum Wert."""
        alt = "x | " + self.FUER
        self.assertEqual("y | " + self.FUER_ANZEIGE, wert_nach_bearbeitung("y | " + self.FUER_ANZEIGE, alt))


if __name__ == "__main__":
    unittest.main()
