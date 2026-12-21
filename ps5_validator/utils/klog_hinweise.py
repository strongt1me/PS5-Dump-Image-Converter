"""Erkennt in Zeilen des Kernel-Protokolls (KLOG) Meldungen, bei denen ein Hinweis weiterhilft.

Nur reine Erkennung, ohne Oberflaeche und ohne Texte (utils-Module binden ``i18n`` nicht ein): Die Funktion nennt eine
Kennung, die Oberflaeche macht daraus ihren Hinweis (``klog.hinweis.<kennung>``).

Belegt sind zwei Meldungen:

* ``Call to unpatched function is detected!!!`` steht im Kernel-Protokoll, wenn ein Programm eine Funktion aufruft, zu der der Lader
  keine Bibliothek gefunden hat. Gemessen von ps5upload 12.6.16 an Red Dead Redemption: ein Spiel ohne jede Ersatzbibliothek schrieb
  genau diese Zeile, eines mit einem falschen Satz schrieb keine. Die Zeile ist also ein **positives** Zeichen fuer fehlende
  Bibliotheken - ihr Fehlen beweist nichts.
* ``0x80B21104`` (am Bildschirm CE-107872-5): Der Installationsdienst lehnt ein Paket ab, weil auf dem Ziellaufwerk zu wenig frei ist.
  Gemessen von ps5-dump-forge (PR #115) an einem Paket mit 31,7 GB: Verlangt wird die Paketgroesse, ein Fuenftel davon obendrauf und
  2 GB (40,05 GB), gezaehlt gegen den freien Platz des Speicherdienstes - der nannte 30,8 GB, wo das Dateisystem 116,6 GB zeigte.
"""
from __future__ import annotations

import re

#: Kennung -> Muster (ohne Beachtung der Gross-/Kleinschreibung). Neue, gemessene Meldungen hier ergaenzen und in
#: ``i18n`` einen Text ``klog.hinweis.<kennung>`` anlegen.
MELDUNGEN: dict[str, "re.Pattern[str]"] = {
    "fehlende_funktion": re.compile(r"call to unpatched function", re.IGNORECASE),
    "paket_kein_platz": re.compile(r"\b(?:0x)?80b21104\b|\bCE-107872-5\b", re.IGNORECASE),
}


def hinweis_kennung(zeile: str) -> "str | None":
    """Die Kennung des Hinweises, den ``zeile`` ausloest - ``None``, wenn die Zeile nichts Besonderes meldet."""
    text = str(zeile or "")
    for kennung, muster in MELDUNGEN.items():
        if muster.search(text):
            return kennung
    return None
