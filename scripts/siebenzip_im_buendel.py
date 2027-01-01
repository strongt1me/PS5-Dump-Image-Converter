# -*- coding: utf-8 -*-
"""Startet das 7-Zip des GEBAUTEN Programms und entpackt es Archive?

Aufruf (aus dem Projektordner):

    python scripts/siebenzip_im_buendel.py [<Ordner des gebauten Programms>]

7-Zip entpackt ``.7z`` und ``.rar``, die als Quelle dienen. Bis zum 01.01.2027 kam es auf dem Mac nur ins Buendel, gestartet
hat es dort niemand: Ein falscher Bau fuer die Architektur, ein fehlendes Ausfuehrrecht oder eine Signatur, die macOS ablehnt,
waere erst beim Anwender aufgefallen.

Geprueft wird der Weg des Programms (``archiv_quelle.entpacken``) mit der Datei aus dem gebauten Programm: Sie nennt die Fassung
aus ihrem Ordnernamen, entpackt ein ``.7z``, ein ``.7z`` mit Passwort und ein ``.rar`` (ohne Verdichtung, hier selbst gebaut, denn
7-Zip kann RAR nur lesen) mit gleichem Inhalt, und lehnt ein falsches Passwort und ein beschaedigtes Archiv ab.

Rueckgabe: 0 = alles bestanden, 1 = Fehlschlag, 2 = kein 7-Zip im genannten Ordner.
"""
from __future__ import annotations

import os
import random
import struct
import subprocess
import sys
import tempfile
import zlib
from pathlib import Path

PROJEKT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJEKT))

from ps5_validator.utils import archiv_quelle  # noqa: E402

PASSWORT = "Prüfung 7z"


def wurzel_mit(ordner: Path, name: str) -> "Path | None":
    """Der Ordner unter ``ordner`` (oder er selbst), in dem ``name`` liegt - der flachste Treffer, bei Gleichstand ``Frameworks``."""
    if (ordner / name).is_dir():
        return ordner
    treffer = sorted((p.parent for p in ordner.rglob(name) if p.is_dir()), key=lambda p: (len(p.parts), str(p)))
    return treffer[0] if treffer else None


def rar_bauen(dateien: "dict[str, bytes]") -> bytes:
    """Ein RAR5-Archiv ohne Verdichtung (Methode 0), nach der veroeffentlichten Beschreibung des Formats."""
    def zahl(wert: int) -> bytes:
        raus = bytearray()
        while wert > 0x7F:
            raus.append(wert & 0x7F | 0x80)
            wert >>= 7
        return bytes(raus) + bytes([wert])

    def kopf(*felder: bytes) -> bytes:
        inhalt = b"".join(felder)
        mit_laenge = zahl(len(inhalt)) + inhalt
        return struct.pack("<I", zlib.crc32(mit_laenge)) + mit_laenge

    raus = b"Rar!\x1a\x07\x01\x00" + kopf(zahl(1), zahl(0), zahl(0))
    for name, daten in dateien.items():
        roh = name.encode("utf-8")
        raus += kopf(zahl(2), zahl(2), zahl(len(daten)), zahl(4), zahl(len(daten)), zahl(0o100644),
                     struct.pack("<I", zlib.crc32(daten)), zahl(0), zahl(1), zahl(len(roh)), roh) + daten
    return raus + kopf(zahl(5), zahl(0), zahl(0))


def inhalt(ordner: Path) -> "dict[str, bytes]":
    return {p.relative_to(ordner).as_posix(): p.read_bytes() for p in ordner.rglob("*") if p.is_file()}


def main(argumente: "list[str]") -> int:
    ordner = Path(argumente[0]).resolve() if argumente else PROJEKT
    wurzel = wurzel_mit(ordner, archiv_quelle.ORDNER) if ordner.is_dir() else None
    programm = archiv_quelle.siebenzip_suchen([str(wurzel)]) if wurzel else ""
    print("Plattform: %s" % sys.platform)
    print("7-Zip:     %s" % (programm or "FEHLT"))
    # ``siebenzip_suchen`` nimmt sonst ein 7-Zip des Systems - dann waere das mitgelieferte ungeprueft und der Schritt trotzdem gruen.
    if not wurzel or not programm or wurzel not in Path(programm).parents:
        print("Im Ordner %s liegt kein passendes %s - nichts geprueft." % (ordner, archiv_quelle.ORDNER))
        return 2

    fehler: "list[str]" = []

    def pruefen(gut: bool, text: str) -> None:
        print("  %s %s" % ("ok    " if gut else "FEHLER", text))
        if not gut:
            fehler.append(text)

    dateien = {"Spiel/sce_sys/param.json": b'{"titleId": "PPSA99999"}', "Spiel/eboot.bin": random.Random(7).randbytes(300_000),
               "Spiel/daten/Größe.bin": b"gleich" * 400_000}
    with tempfile.TemporaryDirectory(prefix="siebenzip_probe_") as tmp:
        t = Path(tmp)
        for name, daten in dateien.items():
            pfad = t / "quelle" / name
            pfad.parent.mkdir(parents=True, exist_ok=True)
            pfad.write_bytes(daten)
        # Der erste Lauf geht ueber den Weg des Programms, er setzt auch das Ausfuehrrecht.
        (t / "spiel.rar").write_bytes(rar_bauen(dateien))

        def entpacken(archiv: str, passwort: str = "") -> None:
            ziel = t / ("aus_" + archiv)
            spiel = archiv_quelle.entpacken(str(t / archiv), str(ziel), wurzeln=[str(wurzel)], passwort=passwort, platz_reserve=0)
            # macOS zerlegt Umlaute in Dateinamen je nach Dateisystem: verglichen wird ueber den Inhalt, die Zahl und den Spielordner.
            gleich = sorted(inhalt(ziel).values()) == sorted(dateien.values())
            pruefen(gleich and os.path.basename(spiel) == "Spiel", "%s: %d Dateien mit gleichem Inhalt" % (archiv, len(dateien)))

        def scheitert(archiv: str, art: type, passwort: str = "") -> None:
            try:
                archiv_quelle.entpacken(str(t / archiv), str(t / "aus_fehler"), wurzeln=[str(wurzel)], passwort=passwort, platz_reserve=0)
            except archiv_quelle.ArchivFehler as exc:
                pruefen(isinstance(exc, art), "%s wird abgelehnt (%s)" % (archiv, type(exc).__name__))
            else:
                pruefen(False, "%s haette abgelehnt werden muessen" % archiv)

        try:
            entpacken("spiel.rar")
            kopf = subprocess.run([programm], capture_output=True, stdin=subprocess.DEVNULL, timeout=60).stdout.decode("utf-8", "replace")
            fassung = archiv_quelle.ORDNER.rsplit("-", 1)[1]
            pruefen(" %s " % fassung in kopf, "nennt die Fassung %s: %s" % (fassung, " ".join(kopf.split())[:70]))
            for archiv, schalter in (("spiel.7z", []), ("geheim.7z", ["-p" + PASSWORT, "-mhe=on"])):
                subprocess.run([programm, "a", "-y", *schalter, str(t / archiv), "Spiel"], cwd=str(t / "quelle"), check=True,
                               stdout=subprocess.DEVNULL, stdin=subprocess.DEVNULL, timeout=120)
            entpacken("spiel.7z")
            entpacken("geheim.7z", PASSWORT)
            scheitert("geheim.7z", archiv_quelle.PasswortFehler, "falsch")
            daten = bytearray((t / "spiel.7z").read_bytes())
            daten[1000:1200] = bytes(200)
            (t / "kaputt.7z").write_bytes(daten)
            scheitert("kaputt.7z", archiv_quelle.ArchivFehler)
        except (archiv_quelle.ArchivFehler, OSError, subprocess.SubprocessError) as exc:
            pruefen(False, "%s: %s" % (type(exc).__name__, exc))
    print("ERGEBNIS: %s" % ("NICHT bestanden - %d Fehler" % len(fehler) if fehler else "bestanden"))
    return 1 if fehler else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
