# -*- coding: utf-8 -*-
"""Entpackt das Paketwerkzeug des GEBAUTEN Programms mit mehreren Faeden dasselbe wie mit einem?

Aufruf (aus dem Projektordner):

    python scripts/entpackwerkzeug_im_buendel.py [<Ordner des gebauten Programms>]

Seit dem 22.12.2026 entpackt ``ffpfsc-pkg-tool`` (Seite "PKG / FPKG") die Bloecke eines Stuecks auf mehreren Faeden. Gemessen
war das nur unter Windows. Dieses Skript laesst ``tests/test_pkg_werkzeug_faeden.py`` mit den Dateien laufen, die im fertigen
Programm liegen - auf dem Mac sind das die signierten Fassungen im Buendel, unter Linux die im Bauordner. Unter dem genannten
Ordner wird nach ``PS5-PKG-Tool`` und ``Dump-Forge-CLI`` gesucht; ohne Angabe gelten die des Projektordners.

Der Test baut mit Dump Forge ein Paket (rund 70 MB: verdichtet, roh, Nullen, gleiche Bloecke an mehreren Stellen), entpackt
es mit 1, 2 und 8 Faeden und vergleicht jede Datei per SHA-256; ein beschaedigtes Paket muss mit einem wie mit vielen Faeden
gleich scheitern. Bei einem genannten Ordner muss auch die .NET-Laufzeit aus ihm kommen; eine installierte zaehlt nicht.

Rueckgabe: 0 = alles bestanden und nichts uebersprungen, 1 = Fehlschlag oder uebersprungener Test, 2 = eine Voraussetzung
fehlt (Dump Forge, das Entpackwerkzeug oder die .NET-Laufzeit dieser Plattform).
"""
from __future__ import annotations

import os
import sys
import unittest
from pathlib import Path

PROJEKT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJEKT / "tests"))
sys.path.insert(0, str(PROJEKT))


def wurzel_mit(ordner: Path, name: str) -> "Path | None":
    """Der Ordner unter ``ordner`` (oder er selbst), in dem ein Unterordner ``name`` liegt - der flachste Treffer."""
    if (ordner / name).is_dir():
        return ordner
    treffer = sorted((p.parent for p in ordner.rglob(name) if p.is_dir()), key=lambda p: len(p.parts))
    return treffer[0] if treffer else None


def main(argumente: "list[str]") -> int:
    from ps5_validator.utils import forge_cli as fc
    from ps5_validator.utils import ps5_pkg_werkzeug as wz

    ordner = Path(argumente[0]).resolve() if argumente else PROJEKT
    if not ordner.is_dir():
        print("Kein Ordner: %s" % ordner)
        return 2
    stellen = {name: wurzel_mit(ordner, name) for name in (wz.ORDNER, "Dump-Forge-CLI")}
    werkzeug = wz.werkzeug_suchen([str(stellen[wz.ORDNER])]) if stellen[wz.ORDNER] else ""
    forge = fc.werkzeug_suchen([str(stellen["Dump-Forge-CLI"])]) if stellen["Dump-Forge-CLI"] else ""
    # Zu einem gebauten Programm gehoert die Laufzeit seit v2.0.17 dazu: Eine installierte verdeckte sonst, dass sie fehlt.
    dotnet = wz.mitgelieferte_laufzeit(werkzeug) if argumente else wz.dotnet_ordner(werkzeug)
    print("Plattform:       %s (%s)" % (sys.platform, wz.unterordner()))
    print("Entpackwerkzeug: %s" % (werkzeug or "FEHLT"))
    print("Dump Forge:      %s" % (forge or "FEHLT"))
    print(".NET-Laufzeit:   %s" % (dotnet or "FEHLT"))
    print("Kerne:           %s" % os.cpu_count())
    if not (werkzeug and forge and dotnet):
        print("Eine Voraussetzung fehlt - nichts geprueft.")
        return 2

    import test_pkg_eboot as vorlage
    import test_pkg_werkzeug_faeden as pruefung

    # Die Tests lesen beide Pfade erst beim Lauf: Hier bekommen sie die Dateien aus dem gebauten Programm.
    vorlage._EXE = forge
    pruefung._WERKZEUG = werkzeug
    ergebnis = unittest.TextTestRunner(verbosity=2).run(unittest.defaultTestLoader.loadTestsFromModule(pruefung))
    if ergebnis.skipped:
        print("Uebersprungen (zaehlt als Fehlschlag): %s" % [grund for _test, grund in ergebnis.skipped])
    gut = ergebnis.wasSuccessful() and not ergebnis.skipped and ergebnis.testsRun > 0
    print("ERGEBNIS: %s - %d Tests, %d Fehlschlaege, %d Fehler, %d uebersprungen"
          % ("bestanden" if gut else "NICHT bestanden", ergebnis.testsRun, len(ergebnis.failures), len(ergebnis.errors),
             len(ergebnis.skipped)))
    return 0 if gut else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
