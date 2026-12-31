"""Zaehltexte in der Einzahl: "1 Datei geprueft" statt "1 Dateien geprueft" (``ps5_validator.utils.einzahl``).

Zwei Waechter gehen ueber alle Texte aus ``STRINGS``. Wird einer nach einem neuen Text rot, fehlt meist nur das Wort in
``NOMEN`` (Hauptwort) oder ``FOLGE`` (Verb, Mittel- oder Beiwort dahinter); steht das Verb weiter hinten im Satz, gehoert
der Text in ``AUSNAHMEN``.
"""
from __future__ import annotations

import re
import string
import subprocess
import sys
import unittest
from collections.abc import Iterator
from pathlib import Path

from ps5_validator.utils import einzahl
from ps5_validator.utils.einzahl import AUSNAHMEN, FOLGE, KEINE_ZAEHLER, KLAMMERN, NOMEN, VORHER, anpassen, zaehler
from ps5_validator.utils.i18n import STRINGS, SUPPORTED_LANGUAGES, translate

PROJEKT = Path(__file__).resolve().parent.parent

#: Klammerformen, die in einem fertigen Zaehltext nichts zu suchen haben: "Datei(en)", "entr(y/ies)", "gioco/i".
KLAMMERREST = re.compile(r"\w\((?:en|e|n|es|se|s|x|r|er|ies|y/ies)\)|\w/(?:en|e|i|ies|che|chi)\b")

#: Was hinter "{anzahl}" und "{count}" stehen darf, ohne sich mit der Zahl zu aendern.
BLEIBT_GLEICH = {
    "de": {"dieser", "gefunden", "mit", "nicht", "ohne", "PS4", "PS5", "statt", "umbenannt", "von", "weitere", "x", "über"},
    "en": {"found", "instead", "missing", "more", "not", "of", "over", "PS4", "PS5", "renamed", "with", "without", "x"},
    "es": {"con", "de", "en", "más", "PS4", "PS5", "sin", "x"},
    "it": {"con", "di", "in", "PS4", "PS5", "senza", "x"},
    "fr": {"avec", "de", "PS4", "PS5", "sans", "sur", "x"},
}


def platzhalter(vorlage: str) -> list[str]:
    """Alle Platzhalter einer Vorlage samt Format, sortiert: ``["n:,", "pfad"]``."""
    return sorted(f"{name}!{umwandlung or ''}:{form}"
                  for _text, name, form, umwandlung in string.Formatter().parse(vorlage) if name is not None)


def namen(vorlage: str) -> set[str]:
    """Die Namen der Platzhalter einer Vorlage."""
    return {name for _text, name, _form, _umwandlung in string.Formatter().parse(vorlage) if name}


def alle_texte() -> Iterator[tuple[str, str, str]]:
    """(Schluessel, Sprache, Vorlage) aller Texte mit Platzhaltern."""
    for schluessel, eintrag in STRINGS.items():
        for sprache, vorlage in eintrag.items():
            if "{" in vorlage:
                yield schluessel, sprache, vorlage


def mit_eins(sprache: str, vorlage: str, schluessel: str) -> str:
    """Die angepasste Vorlage mit einer 1 an der Stelle jedes Zaehlers; alles andere bleibt als ``{name}`` stehen."""
    neu = anpassen(sprache, vorlage, dict.fromkeys(namen(vorlage), 1), schluessel)
    return re.sub(r"\{([A-Za-z_]\w*)(?::[,dn]*)?\}", lambda m: m.group() if m.group(1) in KEINE_ZAEHLER else "1", neu)


class BeispielTests(unittest.TestCase):
    """Fertige Saetze ueber ``translate``, je Sprache."""

    def _pruefe(self, sprache: str, schluessel: str, erwartet: str, **werte: object) -> None:
        with self.subTest(sprache=sprache, schluessel=schluessel):
            self.assertEqual(translate(sprache, schluessel, **werte), erwartet)

    def test_deutsch(self) -> None:
        self._pruefe("de", "aktualisierung.anzahl_mehr", "1 Aktualisierung verfügbar", anzahl=1)
        self._pruefe("de", "aktualisierung.anzahl_mehr", "2 Aktualisierungen verfügbar", anzahl=2)
        self._pruefe("de", "library.kopf_treffer", "1 von 1 Spiel", sichtbar=1, gesamt=1)
        self._pruefe("de", "geraete.status_fertig", "1 Gerät gefunden.", n=1)
        self._pruefe("de", "dienste.status_result", "1 von 5 Diensten läuft – gut", laufend=1, gesamt=5, urteil="gut")

    def test_englisch(self) -> None:
        self._pruefe("en", "main.fake_eingeschaltet",
                     "[FAKE-SIGN] 1 unsigned program found – it is fake-signed in this run.\n", count=1)
        self._pruefe("en", "library.alle_umbenennen_titel", "Rename all (1 entry)", anzahl=1)

    def test_spanisch(self) -> None:
        self._pruefe("es", "autoloader.delete_incomplete", "[WARN] No se pudo eliminar 1 archivo: a", count=1, names="a")
        self._pruefe("es", "y2jbupdater.status_releases_ok", "1 versión con download0.dat encontrada.", anzahl=1)

    def test_italienisch(self) -> None:
        self._pruefe("it", "ps5upd.log_liste", "[AGGIORNAMENTO PS5] È presente 1 versione per PPSA1.\n",
                     count=1, title_id="PPSA1")
        self._pruefe("it", "batch.auswahl_weitere", " … e 1 altro", count=1)

    def test_franzoesisch(self) -> None:
        self._pruefe("fr", "autoloader.restore_incomplete", "[WARN] 1 fichier n'a pas pu être restauré : a", count=1, names="a")
        self._pruefe("fr", "backport.coverage_line", "  a.prx : 1 requise, 1 manquante.", lib="a.prx", verlangt=1, fehlend=1)

    def test_klammerform_wird_bei_eins_einzahl_und_sonst_mehrzahl(self) -> None:
        for wert, erwartet in ((1, "1 Quelle nicht"), ("1", "1 Quelle nicht"), (0, "0 Quellen nicht"), (2, "2 Quellen nicht"),
                               ("1.234", "1.234 Quellen nicht")):
            with self.subTest(wert=wert):
                self.assertIn(erwartet, translate("de", "batch.skipped_summary_namensgleich", count=wert))

    def test_deutscher_ersatztext_wird_nach_deutschen_regeln_angepasst(self) -> None:
        """Fehlt die Sprache im Eintrag, steht der deutsche Text da - und dann gelten auch die deutschen Woerter."""
        STRINGS["test.einzahl_nur_deutsch"] = {"de": "{n} Dateien fehlen"}
        self.addCleanup(STRINGS.pop, "test.einzahl_nur_deutsch")
        for sprache in ("en", "fr", "xx"):
            self.assertEqual(translate(sprache, "test.einzahl_nur_deutsch", n=1), "1 Datei fehlt")

    def test_unpassende_platzhalter_liefern_den_urspruenglichen_text(self) -> None:
        self.assertEqual(translate("de", "aktualisierung.anzahl_mehr", falsch=1), STRINGS["aktualisierung.anzahl_mehr"]["de"])


class RegelTests(unittest.TestCase):
    """Die Regel an kleinen Vorlagen, ohne ``STRINGS``."""

    def test_nur_der_zaehler_vor_dem_wort_bestimmt_die_zahl(self) -> None:
        vorlage = "{fertig} von {gesamt} Dateien"
        self.assertEqual(anpassen("de", vorlage, {"fertig": 1, "gesamt": 1}), "{fertig} von {gesamt} Datei")
        self.assertEqual(anpassen("de", vorlage, {"fertig": 0, "gesamt": 1}), "{fertig} von {gesamt} Datei")
        self.assertIs(anpassen("de", vorlage, {"fertig": 1, "gesamt": 5}), vorlage)
        self.assertEqual(anpassen("de", "{v0}/{v1} Dateien", {"v0": 1, "v1": 1}), "{v0}/{v1} Datei")
        self.assertEqual(anpassen("de", "{v0}/{v1} Dateien", {"v0": 1, "v1": 2}), "{v0}/{v1} Dateien")

    def test_verb_davor_und_dahinter(self) -> None:
        self.assertEqual(anpassen("de", "Es fehlen {n} Dateien", {"n": 1}), "Es fehlt {n} Datei")
        self.assertEqual(anpassen("de", "{n:,} Dateien wurden kopiert", {"n": 1}), "{n:,} Datei wurde kopiert")
        self.assertEqual(anpassen("en", "{n} files are missing", {"n": 1}), "{n} file is missing")
        self.assertEqual(anpassen("es", "{n} archivos sueltos copiados", {"n": 1}), "{n} archivo suelto copiado")
        self.assertEqual(anpassen("it", "{n} pacchetto/i trovato/i", {"n": 2}), "{n} pacchetti trovati")
        self.assertEqual(anpassen("fr", "{n} fichiers sont vides", {"n": 1}), "{n} fichier est vide")

    def test_bytes_werden_gezaehlt_einheiten_nicht(self) -> None:
        self.assertEqual(anpassen("de", "{n} Bytes", {"n": 1}), "{n} Byte")
        for vorlage in ("{n} GB", "{n} MiB", "{n} KiB", "{n} s", "{n} %", "{n}-Byte-Sektoren", "{n:.2f} Dateien", "{n!r} Dateien",
                        "{{n}} Dateien", "FW{n} Dateien"):
            with self.subTest(vorlage=vorlage):
                self.assertIs(anpassen("de", vorlage, {"n": 1}), vorlage)

    def test_werte_ohne_ganze_zahl_aendern_nichts(self) -> None:
        for vorlage in ("{n} Dateien fehlen", "{n} Datei(en) fehlen"):
            for wert in (None, True, False, 1.0, 1.5, "", "eins", "1.0", "1,5", "01.02", "1 GB", "C:/1", b"1", [1]):
                with self.subTest(vorlage=vorlage, wert=wert):
                    self.assertIs(anpassen("de", vorlage, {"n": wert}), vorlage)
            self.assertIs(anpassen("de", vorlage, {}), vorlage)

    def test_unbekannte_sprache_aendert_nichts(self) -> None:
        self.assertEqual(anpassen("xx", "{n} Dateien", {"n": 1}), "{n} Dateien")

    def test_pfad_name_und_fassung_mit_wert_eins_aendern_nichts(self) -> None:
        for vorlage in ("Bei {fassung} bleiben", "{pfad} liegen im Ordner", "Fassung {fassung}: Dateien fehlen",
                        "{name} – {n} Dateien", "scenario {nr} names chunk {chunk}"):
            werte = {name: "1" for name in namen(vorlage) if name != "n"}
            sprache = "en" if "scenario" in vorlage else "de"
            with self.subTest(vorlage=vorlage):
                self.assertEqual(anpassen(sprache, vorlage, {**werte, "n": 2}), vorlage)


class WaechterTests(unittest.TestCase):
    """Ueber alle Texte aller Sprachen."""

    def test_bei_eins_bleibt_keine_mehrzahl_und_keine_klammerform(self) -> None:
        mehrzahl = {sprache: re.compile(r"(?<![\w.,])1[ \u00a0\u202f](" + "|".join(
            re.escape(wort) for wort in sorted((w for w, e in NOMEN[sprache].items() if w != e), key=len, reverse=True)
        ) + r")(?![\w-])") for sprache in NOMEN}
        funde = []
        for schluessel, sprache, vorlage in alle_texte():
            text = mit_eins(sprache, vorlage, schluessel)
            # ("points", "points"): dort ist das Wort als Verb gemeint und bleibt mit Absicht.
            gewollt = {alt for paare in AUSNAHMEN.get(schluessel, {}).get(sprache, {}).values() for alt, neu in paare if alt == neu}
            treffer = mehrzahl[sprache].search(text)
            if (treffer and treffer.group(1) not in gewollt) or KLAMMERREST.search(text):
                funde.append(f"{schluessel} [{sprache}]: {text.strip()[:160]}")
        self.assertEqual(funde, [], "Mehrzahl oder Klammerform hinter einer 1:\n" + "\n".join(funde))

    def test_hinter_eindeutigen_zaehlern_steht_ein_bekanntes_wort(self) -> None:
        """Ein neues Wort hinter "{anzahl}" oder "{count}" fehlt sonst still in den Tabellen: "1 Kekse"."""
        funde = []
        for schluessel, sprache, vorlage in alle_texte():
            bekannt = zaehler(sprache, vorlage, schluessel)
            for treffer in re.finditer(r"\{(anzahl|count)(?::,)?\}[ \u00a0\u202f]([^\W\d_][\w'’-]*)", vorlage):
                if treffer.group(1) not in bekannt and treffer.group(2) not in BLEIBT_GLEICH[sprache]:
                    funde.append(f"{schluessel} [{sprache}]: {treffer.group()}")
        self.assertEqual(funde, [], "Wort fehlt in einzahl.NOMEN oder einzahl.FOLGE:\n" + "\n".join(funde))

    def test_platzhalter_bleiben_dieselben(self) -> None:
        for schluessel, sprache, vorlage in alle_texte():
            for wert in (0, 1, 2):
                neu = anpassen(sprache, vorlage, dict.fromkeys(namen(vorlage), wert), schluessel)
                self.assertEqual(platzhalter(neu), platzhalter(vorlage), f"{schluessel} [{sprache}] bei {wert}")

    def test_bei_null_und_zwei_aendern_sich_nur_klammerformen(self) -> None:
        for schluessel, sprache, vorlage in alle_texte():
            formen = {alt: mehr for alt, (_eins, mehr) in KLAMMERN[sprache].items()}
            erwartet = vorlage
            for alt in sorted(formen, key=len, reverse=True):
                erwartet = re.sub(rf"(?<![\w'’-]){re.escape(alt)}(?![\w(/'’-])", lambda _m, neu=formen[alt]: neu, erwartet)
            erwartet = re.sub(r"(?<=\w)\((en|e|n|es|se|s|x)\)", r"\1", erwartet)
            if sprache == "it":
                erwartet = re.sub(r"(?<=[^\W\d_]{2})[aeo]/([ie])(?!\w)", r"\1", erwartet)
            for wert in (0, 2, "17", 1234):
                neu = anpassen(sprache, vorlage, dict.fromkeys(namen(vorlage), wert), schluessel)
                self.assertIn(neu, (vorlage, erwartet), f"{schluessel} [{sprache}] bei {wert}")

    def test_werte_ohne_ganze_zahl_aendern_keinen_text(self) -> None:
        for schluessel, sprache, vorlage in alle_texte():
            for wert in (None, True, 1.0, "Name"):
                self.assertIs(anpassen(sprache, vorlage, dict.fromkeys(namen(vorlage), wert), schluessel), vorlage,
                              f"{schluessel} [{sprache}] bei {wert!r}")


class TabellenTests(unittest.TestCase):
    """Die Tabellen selbst: vollstaendig, ohne tote Eintraege."""

    def test_jede_sprache_hat_alle_tabellen(self) -> None:
        for tabelle in (NOMEN, FOLGE, VORHER, KLAMMERN):
            self.assertEqual(set(tabelle), set(SUPPORTED_LANGUAGES))

    def test_jede_ausnahme_passt_zu_ihrem_text(self) -> None:
        for schluessel, sprachen in AUSNAHMEN.items():
            self.assertIn(schluessel, STRINGS)
            for sprache, je_platzhalter in sprachen.items():
                vorlage = STRINGS[schluessel][sprache]
                for name, ersetzungen in je_platzhalter.items():
                    with self.subTest(schluessel=schluessel, sprache=sprache, name=name):
                        self.assertIn(name, namen(vorlage))
                        for alt, neu in ersetzungen:
                            self.assertEqual(vorlage.count(alt), 1, f"{alt!r} steht nicht genau einmal im Text")
                            self.assertEqual(platzhalter(neu), platzhalter(alt))

    def test_jede_ausnahme_wirkt_bei_eins(self) -> None:
        for schluessel, sprachen in AUSNAHMEN.items():
            for sprache, je_platzhalter in sprachen.items():
                vorlage = STRINGS[schluessel][sprache]
                for name, ersetzungen in je_platzhalter.items():
                    text = anpassen(sprache, vorlage, {name: 1}, schluessel)
                    for alt, neu in ersetzungen:
                        self.assertIn(neu, text, f"{schluessel} [{sprache}] {name}: {alt!r}")

    def test_das_modul_braucht_keine_uebersetzungstabelle(self) -> None:
        """``i18n`` laedt ``einzahl`` - umgekehrt entstuende ein Kreis. Geprueft in einem frischen Interpreter."""
        code = "import sys, ps5_validator.utils.einzahl; sys.exit('ps5_validator.utils.i18n' in sys.modules)"
        lauf = subprocess.run([sys.executable, "-c", code], cwd=PROJEKT, stdin=subprocess.DEVNULL, capture_output=True,
                              timeout=60, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0), check=False)
        self.assertEqual(lauf.returncode, 0, lauf.stderr.decode("utf-8", "replace"))

    def test_zwischenspeicher_liefert_dieselbe_vorlage(self) -> None:
        einzahl.zaehler.cache_clear()
        einzahl._angepasst.cache_clear()
        erste = anpassen("de", "{n} Dateien", {"n": 1})
        self.assertIs(anpassen("de", "{n} Dateien", {"n": "1"}), erste)
        self.assertEqual(einzahl._angepasst.cache_info().hits, 1)


if __name__ == "__main__":
    unittest.main()
