# -*- coding: utf-8 -*-
"""Die Protokolldatei des Programms (``ps5converter.log``), auch mit mehreren Programmfenstern zugleich.

``RotatingFileHandler`` benennt die volle Datei um. Unter Windows geht das nicht, solange ein anderer Prozess sie offen hat: Ab der
Groessengrenze warf dann JEDE Zeile einen Fehler und ging verloren, und jeder Versuch schob vorher die alten Fassungen eine Stelle
weiter, bis keine mehr da war (Gesamtpruefung 30.12.2026, gemessen: von 1000 Zeilen kamen 273 an). Hier wird zuerst geprueft, ob sich
die Datei umbenennen laesst; wenn nicht, geht es in der bestehenden weiter, bis das andere Fenster zu ist.
"""

from __future__ import annotations

import os
from logging.handlers import RotatingFileHandler

#: So heisst die Datei fuer den Augenblick der Probe.
PROBE_ENDUNG = ".umrollen"


class Protokolldatei(RotatingFileHandler):
    """``RotatingFileHandler``, der weiterschreibt, wenn sich die volle Datei gerade nicht umbenennen laesst."""

    def doRollover(self) -> None:  # noqa: N802 - Name der Standardbibliothek
        if self.stream:
            self.stream.close()
            self.stream = None  # type: ignore[assignment]  # wie in der Standardbibliothek: "zu", emit oeffnet neu
        probe = self.baseFilename + PROBE_ENDUNG
        try:
            os.replace(self.baseFilename, probe)
            os.replace(probe, self.baseFilename)
            super().doRollover()
        except OSError:
            if not os.path.exists(self.baseFilename) and os.path.exists(probe):
                try:
                    os.replace(probe, self.baseFilename)
                except OSError:
                    pass                    # die Zeilen bis hierher stehen unter dem Namen der Probe
            if self.stream is None:
                self.stream = self._open()
