# -*- coding: utf-8 -*-
"""Unsignierte PS5- und PS4-Programme (einfache ELF) in fake-signierte SELF verwandeln.

Der Lader der PS5 lehnt ein einfaches ELF ab: Ein Spiel, dessen ``eboot.bin`` und Module als blosse ELF-Dateien
vorliegen (``e_type`` ``0xFE00``, ``0xFE10`` oder ``0xFE18``), startet nie - ein PS4-Spiel meldet dann CE-100008-9
(quer3q/ps5-dump-forge, Issue 131; ``0xFE00`` traegt die ``eboot.bin`` aelterer PS4-Spiele). ps5-dump-forge schreibt solche
Programme seit v0.5.4 bei jeder Umwandlung als fake-signierte SELF, bis einschliesslich v0.7.2 aber nur bei PS5-Spielen (seit v0.7.3 auch bei PS4; fuer
PS4-Pakete: :mod:`ps4_paket_signieren`); hier ist dieselbe Arbeit, mit dem vorhandenen Nachbau von
``make_fself`` (:func:`ps5_validator.utils.ps5_backport.elf_signieren`: Programm-Autoritaet ``0x3100000000000002``,
Typ 1 = fake, keine echte Signatur).

Welche Dateien gepruft werden, entscheidet nur der Name - wie bei Forge: ``.elf``, ``.self``, ``.prx``, ``.sprx`` und
eine ``.bin`` nur, wenn sie ``eboot…`` heisst (ein Spiel hat tausende Datendateien ``*.bin``). ``fakelib/`` und
``fakelib2/`` zaehlen mit, der Lader laedt sie ebenfalls. Nicht mit zaehlen die Kopien eines Dumpers (:func:`dumper_kopien`).

Nichts hier entschluesselt etwas oder ersetzt eine echte Signatur; ein bereits signiertes SELF bleibt unberuehrt.
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Callable, Iterable

from ps5_validator.utils import file_io, ps5_backport
from ps5_validator.utils.sicherung import sicherung_anlegen

ENDUNGEN = (".elf", ".self", ".prx", ".sprx")
#: ``e_type`` der Programme: ausfuehrbar ohne ASLR (``eboot.bin`` aelterer PS4-Spiele), ausfuehrbar mit ASLR und dynamisches Modul.
ET_SCE_EXEC = 0xFE00
ET_SCE_EXEC_ASLR = 0xFE10
ET_SCE_DYNAMIC = 0xFE18
#: Hier legt ps5-app-dumper das unsignierte Original jeder Datei ab, die er an Ort und Stelle signiert (Wurzel des Spiels).
DUMPER_ORDNER = "decrypted"
ELF_KENNUNG = b"\x7fELF"
#: Wie bei Forge: nicht mehr als so viele Programme je Durchgang (ein Spiel hat einige Dutzend).
MAX_PROGRAMME = 4096
#: Kleinste Datei, die ein ELF-Kopf sein kann, und groesste, die wir im Speicher signieren.
GROESSE_MIN = 0x40
GROESSE_MAX = 3 << 30
#: Name der Zwischendatei beim Schreiben (liegt neben dem Ziel, damit ``os.replace`` auf demselben Laufwerk bleibt).
_ZWISCHEN = ".ps5conv_fself"
#: SELF-Kennungen: ``4F 15 3D 1D`` schreibt make_fself (und damit der Nachbau), ``54 14 F5 EE`` ist die PS5-Schreibweise.
SELF_KENNUNGEN = (b"\x4f\x15\x3d\x1d", b"\x54\x14\xf5\xee")


@dataclass
class Ergebnis:
    """Was ein Signierdurchgang getan hat."""

    signiert: list[str] = field(default_factory=list)
    fehler: list[tuple[str, str]] = field(default_factory=list)
    gesichert: list[str] = field(default_factory=list)


def ist_ausfuehrbar(rel: str) -> bool:
    """Ob die Datei nach ihrem Pfad im Spiel ein Programm sein kann; ob sie eines ist, sagt erst der Kopf (:func:`ist_unsigniert`).

    ``.bin`` zaehlt als ``eboot*`` ueberall und im Spielstamm mit jedem Namen: Uncharted Legacy of Thieves startet ``tllr-boot.bin``
    neben der ``eboot.bin``. Sie blieb unsigniert, und das Protokoll meldete "0 Fehler" (Gesamtpruefung 28.12.2026; dieselbe Regel wie
    ps5-dump-forge, ``core/src/fself.rs``). Im Unterordner sind ``.bin`` Datendateien.
    """
    pfad = rel.replace("\\", "/").lower()
    ordner, _trenner, klein = pfad.rpartition("/")
    if klein.endswith(ENDUNGEN):
        return True
    return klein.endswith(".bin") and (not ordner or klein.startswith("eboot"))


def ist_unsigniert(kopf: bytes) -> bool:
    """Ob die ersten Bytes ein einfaches PS5- oder PS4-ELF sind (ELF-Kennung und ``e_type`` ``0xFE00``/``0xFE10``/``0xFE18``)."""
    if len(kopf) < 0x12 or kopf[:4] != ELF_KENNUNG:
        return False
    return int.from_bytes(kopf[0x10:0x12], "little") in (ET_SCE_EXEC, ET_SCE_EXEC_ASLR, ET_SCE_DYNAMIC)


def _pfad_unter_dumper_ordner(rel: str) -> str:
    """``x/y.prx`` zu ``decrypted/x/y.prx`` (Ordnername ohne Gross- und Kleinschreibung), sonst ``""``."""
    oben, trenner, rest = rel.partition("/")
    return rest if trenner and oben.lower() == DUMPER_ORDNER else ""


def dumper_kopien(pfade: "Iterable[str]") -> "set[str]":
    """Die Kopien eines Dumpers in einer Dateiliste: ``decrypted/<Pfad>``, wenn das Spiel selbst eine Datei ``<Pfad>`` hat.

    ps5-app-dumper legt von jeder Datei, die er signiert, das unsignierte Original unter ``decrypted/`` ab. Nichts laedt es; bis
    25.12.2026 zaehlte es hier als unsigniertes Programm - gefragt wurde auch bei einem Spiel, dessen Programme alle signiert sind.
    Eine Datei dort **ohne** Gegenstueck gehoert zum Spiel (dieselbe Regel wie ps5-dump-forge, Aenderung f75106cb).
    """
    alle = set(pfade)
    return {rel for rel in alle if _pfad_unter_dumper_ordner(rel) in alle}


def _ist_dumper_kopie(wurzel: str, rel: str) -> bool:
    """Wie :func:`dumper_kopien`, fuer eine Datei auf der Platte: Das Gegenstueck muss eine gewoehnliche Datei sein, kein Verweis."""
    rest = _pfad_unter_dumper_ordner(rel)
    if not rest:
        return False
    eigene = os.path.join(wurzel, *rest.split("/"))
    return os.path.isfile(eigene) and not os.path.islink(eigene)


def unsignierte_finden(ordner: str, abbruch: Callable[[], bool] = lambda: False,
                       melden: Callable[[str], None] | None = None) -> list[str]:
    """Die unsignierten Programme im Ordner als relative Pfade (``/``), sortiert.

    Liest je Kandidat nur die ersten 18 Bytes. Verknuepfungen, Dateien unter 64 Byte und die Kopien eines Dumpers
    (:func:`dumper_kopien`) werden uebergangen.
    ``melden(ordner)`` wird vor dem Durchgang gerufen (ein grosser Spielordner braucht zum Auflisten Sekunden).
    """
    gefunden: list[str] = []
    wurzel = os.path.abspath(ordner)
    if melden is not None:
        melden(wurzel)
    for pfad, unter, dateien in os.walk(wurzel):
        if abbruch():
            break
        unter.sort()
        for name in sorted(dateien):
            if len(gefunden) >= MAX_PROGRAMME:
                return gefunden
            voll = os.path.join(pfad, name)
            if not ist_ausfuehrbar(os.path.relpath(voll, wurzel)):
                continue
            try:
                if os.path.islink(voll) or os.path.getsize(voll) < GROESSE_MIN:
                    continue
                with open(voll, "rb") as fh:
                    kopf = fh.read(0x12)
            except OSError:
                continue
            if ist_unsigniert(kopf):
                rel = os.path.relpath(voll, wurzel).replace(os.sep, "/")
                if not _ist_dumper_kopie(wurzel, rel):
                    gefunden.append(rel)
    return gefunden


def signieren(ordner: str, pfade: list[str], *, sicherung: bool = False,
              abbruch: Callable[[], bool] = lambda: False,
              fortschritt: Callable[[int, int, str], None] | None = None) -> Ergebnis:
    """Schreibt die genannten Programme als fake-signierte SELF an Ort und Stelle.

    Jede Datei entsteht erst neben dem Ziel unter einem Zwischennamen und ersetzt es erst, wenn sie fertig ist und
    mit der SELF-Kennung beginnt - ein Fehler mitten drin laesst das Original stehen. Ein Fehler bei einer Datei
    haelt die uebrigen nicht auf; er steht in :attr:`Ergebnis.fehler`.

    Args:
        ordner:   Wurzel, relativ zu der ``pfade`` gelten.
        pfade:    Relative Pfade aus :func:`unsignierte_finden`.
        sicherung: ``True`` legt vorher ``<Datei>.orig`` an (wenn der Ordner das Original des Anwenders ist).
        abbruch:  Wird vor jeder Datei gefragt.
        fortschritt: ``(Nummer, Gesamt, Pfad)`` vor jeder Datei.
    """
    ergebnis = Ergebnis()
    wurzel = os.path.abspath(ordner)
    gesamt = len(pfade)
    for nummer, rel in enumerate(pfade, 1):
        if abbruch():
            break
        if fortschritt is not None:
            fortschritt(nummer, gesamt, rel)
        voll = os.path.normpath(os.path.join(wurzel, *rel.split("/")))
        if os.path.commonpath([wurzel, voll]) != wurzel:
            ergebnis.fehler.append((rel, ps5_backport.fehler_meldung(ps5_backport.BackportFehler.aus("pfad_ausserhalb"))))
            continue
        zwischen = voll + _ZWISCHEN
        try:
            groesse = os.path.getsize(voll)
            if groesse > GROESSE_MAX:
                raise ps5_backport.BackportFehler.aus("signieren_zu_gross", ist=groesse)
            with open(voll, "rb") as fh:
                daten = fh.read()
            if not ist_unsigniert(daten[:0x12]):
                continue          # inzwischen schon ein SELF (oder kein ELF mehr): nichts zu tun
            signiert = ps5_backport.elf_signieren(daten)
            if signiert[:4] not in SELF_KENNUNGEN:
                raise ps5_backport.BackportFehler.aus("ergebnis_ohne_kennung")
            with open(zwischen, "wb") as aus:
                aus.write(signiert)
                aus.flush()
                os.fsync(aus.fileno())               # auf dem Datentraeger, bevor es den Platz der eboot.bin einnimmt
            if sicherung:
                alt = voll + ".orig"
                if not os.path.exists(alt):
                    # kopieren, nicht verschieben: Faellt der naechste Schritt aus, steht das Original noch da. Ganz
                    # oder gar nicht: eine halbe .orig galt beim naechsten Lauf sonst als gueltige Sicherung.
                    sicherung_anlegen(voll, alt)
                    ergebnis.gesichert.append(rel)
            file_io.datei_ersetzen(zwischen, voll)       # auch auf eine schreibgeschuetzte eboot.bin (stille-2, 03.12.2026)
            ergebnis.signiert.append(rel)
        except (OSError, ps5_backport.BackportFehler, MemoryError) as exc:
            ergebnis.fehler.append((rel, ps5_backport.fehler_meldung(exc)))
            try:
                if os.path.exists(zwischen):
                    os.remove(zwischen)
            except OSError:
                pass
    return ergebnis
