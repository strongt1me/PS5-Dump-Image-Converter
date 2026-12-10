# -*- coding: utf-8 -*-
"""Wache: Was ``THIRD_PARTY_LICENSES.md`` als "im ELF" zitiert, steht auch in der mitgelieferten Datei.

Gesamtpruefung 08.12.2026 (R1-2): Die Zeile zu ``garlic-savemgr_v2.0.2.elf`` behauptete im Praesens, die Weboberflaeche
zeige "v1.15-beta23" (im ELF gelesen) - das galt fuer v2.0; in der ausgelieferten 2.0.2 steht es nicht mehr. Beim Tausch
einer Payload werden solche Saetze leicht mitgeschleppt.

Bewusst nicht geprueft: Zitate mit "…" (abgekuerzt) und Zitate in einer Klammer "(bis …)" (frueherer Stand). Verglichen
wird der Text so, wie ihn eine Weboberflaeche im ELF ablegt - roh oder mit HTML-Entitaeten, und ohne das Markdown-Escape
"\\|" der Tabelle.
"""
from __future__ import annotations

import html
import re
import unittest
from pathlib import Path

PROJEKT = Path(__file__).resolve().parent.parent
LIZENZEN = PROJEKT / "THIRD_PARTY_LICENSES.md"
ORDNER = PROJEKT / "helloworld"

_ENTITAETEN = {"·": "&middot;", "&": "&amp;", "<": "&lt;", ">": "&gt;", "\"": "&quot;"}


def _formen(zitat: str) -> list[bytes]:
    text = zitat.replace("\\|", "|")
    als_html = "".join(_ENTITAETEN.get(z, z) for z in text)
    return [text.encode("utf-8"), als_html.encode("utf-8"), html.escape(text, quote=False).encode("utf-8")]


def zitate() -> list[tuple[str, str, str]]:
    """``(datei, zitat, teilsatz)`` fuer jedes „…“-Zitat in einem Teilsatz mit "im ELF"."""
    raus = []
    for zeile in LIZENZEN.read_text(encoding="utf-8").splitlines():
        treffer = re.match(r"\|\s*`([^`]+\.elf)`", zeile)
        if not treffer:
            continue
        for teil in re.split(r"(?<=[;)])\s|(?<=\.)\s(?=[A-ZÄÖÜ])", zeile):
            if "im ELF" not in teil:
                continue
            ohne_frueher = re.sub(r"\(bis [^)]*\)", "", teil)
            for zitat in re.findall(r"„([^“]+)“", ohne_frueher):
                if "…" not in zitat:
                    raus.append((treffer.group(1), zitat, teil))
    return raus


class LizenzZitatTests(unittest.TestCase):
    def test_es_gibt_zitate(self) -> None:
        """Anker: Faende der Leser nichts, waere die Wache klaglos gruen."""
        self.assertGreaterEqual(len(zitate()), 30)

    def test_jedes_zitat_steht_in_der_datei(self) -> None:
        if not ORDNER.is_dir():
            self.skipTest("Payload-Ordner nicht da (%s)" % ORDNER.name)
        fehlend = []
        for datei, zitat, teil in zitate():
            pfad = ORDNER / datei
            if not pfad.is_file():
                # Runde 2 (R2T-4): still uebersprungen war die Wache gruen, ohne zu pruefen - etwa wenn die Datei beim Tausch
                # umbenannt wurde und die Tabellenzeile nicht.
                fehlend.append("%s: Datei fehlt, Zitat %r nicht pruefbar" % (datei, zitat))
                continue
            roh = pfad.read_bytes()
            if not any(form in roh for form in _formen(zitat)):
                fehlend.append("%s: %r (%s)" % (datei, zitat, teil[:100]))
        self.assertEqual([], fehlend)


if __name__ == "__main__":
    unittest.main()
