# -*- coding: utf-8 -*-
"""Einfache ELF in einem PS4-Paket von Dump Forge nachtraeglich signieren.

**Seit v0.7.3 signiert Dump Forge auch PS4-Programme selbst** (gemessen 28.12.2026: byte-gleich zu :func:`ps5_backport.elf_signieren`, die
Kopien unter ``decrypted/`` fehlen im Paket). Dieser Schritt findet dann nichts zu tun und schreibt nichts; er bleibt als Kontrolle - nur
er merkt, wenn ein Programm im fertigen PS4-Paket doch eine einfache ELF ist.

Dump Forge schreibt unsignierte Programme seit v0.5.4 bei jeder Umwandlung als fake-signierte SELF - bis einschliesslich v0.7.2 aber
nur bei PS5-Spielen. Bei einem PS4-Spiel nannte ``inspect`` sie nicht, und ``convert --to pkg`` legte sie als einfache ELF ins Paket:
gemessen am 25.12.2026 aus Ordner, ``.exfat``, ``.ffpkg`` und ``.ffpfsc``. Das Spiel meldet an der Konsole dann CE-100008-9
(quer3q/ps5-dump-forge, Issue 131). Die eigene Signierung der Aufgaben 1 bis 6 hilft hier nicht: Forge liest beim Ziel ``.pkg`` die
Quelle selbst, und die bleibt unveraendert.

``convert`` kann keine Datei ersetzen oder auslassen, ``edit`` am fertigen Paket schon. Deshalb laeuft dieser Schritt danach, noch im
Arbeitsordner: Er sucht die einfachen ELF in der **Quelle** (:mod:`spielbaum`, ohne Entpacken), signiert sie in einen kleinen Ordner
und setzt sie mit ``edit --add`` ein; die Kopien eines Dumpers (:func:`fake_signieren.dumper_kopien`) nimmt ``--delete`` heraus. Das
nachgebesserte Paket gleicht dem aus einem vorab signierten Ordner bis auf die Paketgroesse in ``playgo-chunk.dat`` (gemessen).

Hat Forge selbst signiert, hat das Programm im Paket eine andere Groesse als in der Quelle: Dann gibt es hier nichts zu tun, ohne dass
eine Fassung abgefragt werden muesste.

Dazu die Pruefung davor (:func:`falsche_kennungen`): Mit kaputten Kennungen in der ``param.sfo`` entsteht kein PS4-Paket.
"""
from __future__ import annotations

import json
import os
import shutil
from dataclasses import dataclass, field
from typing import Any, Callable, Iterable

from ps5_validator.utils import (
    fake_signieren, forge_cli, konsole_ftp, param_check, plattform, ps4pkg_bibliothek, ps5_backport, spielbaum,
    werkzeuge_bereitstellen)
from ps5_validator.utils import ps5_pkg_werkzeug as wz

#: Womit ein PS4-Paket beginnt (ein PS5-Paket: ``\\x7fFIH`` oder ``\\x7fLIH``).
KENNUNG_PS4 = b"\x7fCNT"
#: Was neben dem zweiten Paket auf dem Laufwerk frei bleiben soll.
PLATZ_RESERVE = 64 * 1024 * 1024
_ARBEIT = "ps5conv_ps4sign_"
#: Groesser ist keine echte ``param.sfo`` oder ``param.json``.
_SFO_MAX = 1024 * 1024


@dataclass
class Nachtrag:
    """Was :func:`nachtragen` am Paket getan hat - und was nicht."""

    #: Im Paket signierte Programme und daraus entfernte Kopien eines Dumpers (Pfade im Spiel).
    signiert: list[str] = field(default_factory=list)
    weggelassen: list[str] = field(default_factory=list)
    #: Programme, die im Paket einfache ELF bleiben, und Kopien, die darin bleiben; ``grund`` oder ``platz`` sagt, warum.
    offen: list[str] = field(default_factory=list)
    kopien_bleiben: list[str] = field(default_factory=list)
    #: Fehlertext oder :class:`konsole_ftp.Meldung` (mit Kennung zum Uebersetzen), ``""`` ohne Fehler.
    grund: str = ""
    #: ``True``: Die Quelle liess sich nicht lesen (``grund``) oder zeigt kein Spiel in der Wurzel (``grund`` leer) - ob etwas zu
    #: signieren ist, blieb offen.
    ungeprueft: bool = False
    #: Zu wenig Platz fuer das zweite Paket: (noetig, frei) in Bytes.
    platz: "tuple[int, int] | None" = None


def ist_ps4_datei(paket: str) -> bool:
    """Beginnt die Datei wie ein PS4-Paket?"""
    try:
        with open(paket, "rb") as fh:
            return fh.read(4) == KENNUNG_PS4
    except OSError:
        return False


def _quellbaum(quelle: str) -> Any:
    """Der Lesebaum zur Quelle; ``None`` fuer etwas anderes als Ordner oder Abbild (die Programme eines Pakets sind signiert)."""
    if os.path.isdir(quelle):
        return spielbaum.OrdnerBaum(quelle)
    art = forge_cli.abbild_art(quelle)
    if art == "ffpkg":
        return spielbaum.Ufs2Baum(quelle)
    if not art:
        return None
    mkpfs = werkzeuge_bereitstellen.mkpfs_ordner_vorhanden()
    if art == "exfat":
        return spielbaum.ExfatBaum(quelle, mkpfs_ordner=mkpfs)
    baum = spielbaum.PfsBaum(quelle, mkpfs_ordner=mkpfs)
    try:
        # Dump Forge legt in eine .ffpfsc als Vorgabe eine .ffpkg: Dann zeigt das PFS nur diese eine Datei.
        return spielbaum.Ufs2Baum(quelle, huelle=baum) if len(baum.dateien()) == 1 and baum.art == "pfs" else baum
    except BaseException:
        baum.schliessen()
        raise


def _wird_ps5_paket(param_json: "bytes | None") -> bool:
    """Baut Dump Forge trotz ``param.sfo`` ein **PS5**-Paket? Nur, wenn die ``param.json`` eine PPSA-Kennung nennt.

    Gemessen mit 0.7.2 (25.12.2026): ``titleId`` zaehlt, ohne sie die Kennung in ``contentId``; bei CUSA, einer anderen Kennung, einer
    kaputten oder keiner ``param.json`` wird es ein PS4-Paket.
    """
    try:
        daten = json.loads((param_json or b"").decode("utf-8"))
    except ValueError:
        return False
    if not isinstance(daten, dict):
        return False
    return str(daten["titleId"] if "titleId" in daten else str(daten.get("contentId") or "")[7:]).startswith("PPSA")


def falsche_kennungen(quelle: str) -> "list[tuple[str, str | None, str]]":
    """Was in der ``param.sfo`` gegen ein PS4-Paket aus ``quelle`` spricht (:func:`param_check.sfo_paketmaengel`), ``[]`` ohne Befund.

    ``quelle`` ist ein Spielordner, ein Abbild oder ein fertiges PS4-Paket. Ein PS5-Spiel hat keinen Befund.

    Raises:
        spielbaum.BaumFehler, OSError, ValueError, struct.error: Die Quelle liess sich nicht lesen.
    """
    if os.path.isdir(quelle):
        inhalt = {}
        for name in ("param.sfo", "param.json"):
            pfad = os.path.join(quelle, "sce_sys", name)
            if os.path.isfile(pfad):
                with open(pfad, "rb") as fh:
                    inhalt[name] = fh.read(_SFO_MAX)
    elif ist_ps4_datei(quelle):
        inhalt = {"param.sfo": ps4pkg_bibliothek.param_sfo_roh(quelle)}
    else:
        baum = _quellbaum(quelle)
        if baum is None:
            return []
        with baum:
            inhalt = {d.rel.lower()[8:]: b"".join(d.lesen()) for d in baum.dateien()
                      if d.rel.lower() in ("sce_sys/param.sfo", "sce_sys/param.json") and d.groesse <= _SFO_MAX}
    if "param.sfo" not in inhalt or _wird_ps5_paket(inhalt.get("param.json")):
        return []
    return param_check.sfo_paketmaengel(inhalt["param.sfo"])


def _kopf(datei: "spielbaum.BaumDatei") -> bytes:
    daten = b""
    for stueck in datei.lesen(0x12):
        daten += stueck
        if len(daten) >= 0x12:
            break
    return daten


def unsignierte_im_baum(dateien: "Iterable[spielbaum.BaumDatei]", abbruch: "Callable[[], bool]" = lambda: False
                        ) -> "tuple[dict[str, spielbaum.BaumDatei], set[str]]":
    """(einfache ELF nach Pfad, Kopien eines Dumpers) - dieselben Regeln wie :func:`fake_signieren.unsignierte_finden`."""
    liste = list(dateien)
    kopien = fake_signieren.dumper_kopien(d.rel for d in liste)
    gefunden: "dict[str, spielbaum.BaumDatei]" = {}
    for datei in liste:
        if abbruch() or len(gefunden) >= fake_signieren.MAX_PROGRAMME:
            break
        if datei.rel in kopien or datei.groesse < fake_signieren.GROESSE_MIN or not fake_signieren.ist_ausfuehrbar(
                datei.rel.rsplit("/", 1)[-1]):
            continue
        if fake_signieren.ist_unsigniert(_kopf(datei)):
            gefunden[datei.rel] = datei
    return gefunden, kopien


def _paketdateien(werkzeug: str, paket: str, **laufargs: Any) -> "dict[str, int]":
    """Pfad -> Groesse nach Forges ``inspect``.

    Raises:
        wz.Fehler: nicht lesbar, kein PS4-Paket oder eine Antwort ohne Dateiliste.
    """
    daten = forge_cli.inspect_daten(werkzeug, paket, **laufargs)
    dateien = daten.get("files") if forge_cli.ist_ps4_paket(daten) else None
    if not isinstance(dateien, list):
        raise wz.Fehler(forge_cli.EIGENE_SAETZE["kein_ergebnis"].format(grund="inspect"))
    return {str(d["path"]): int(d.get("size") or 0) for d in dateien if isinstance(d, dict) and d.get("path")}


def loeschliste(weg: "Iterable[str]", vorhanden: "Iterable[str]") -> "list[str]":
    """Die Pfade fuer ``--delete``: ein ganzer Ordner, wenn darin nichts bleibt - das haelt die Befehlszeile kurz."""
    weg = set(weg)
    bleibt: set[str] = set()
    for rel in vorhanden:
        if rel not in weg:
            teile = rel.split("/")
            bleibt.update("/".join(teile[:n]) for n in range(1, len(teile)))
    liste: set[str] = set()
    for rel in weg:
        teile = rel.split("/")
        ganze = ("/".join(teile[:n]) for n in range(1, len(teile)))
        liste.add(next((o for o in ganze if o not in bleibt), rel))
    return sorted(liste)


def _signiert_ablegen(programme: "dict[str, spielbaum.BaumDatei]", ordner: str, erg: Nachtrag,
                      abbruch: "Callable[[], bool]") -> "dict[str, int]":
    """Schreibt die signierten Fassungen in ``ordner`` (gleiche Unterordner wie im Spiel); Pfad -> neue Groesse."""
    neu: dict[str, int] = {}
    for rel, datei in programme.items():
        if abbruch():
            raise wz.Fehler("abgebrochen")
        try:
            if datei.groesse > fake_signieren.GROESSE_MAX:
                raise ps5_backport.BackportFehler("zu gross zum Signieren (%d Byte)" % datei.groesse)
            daten = ps5_backport.elf_signieren(b"".join(datei.lesen()))
            if daten[:4] not in fake_signieren.SELF_KENNUNGEN:
                raise ps5_backport.BackportFehler("Ergebnis hat keine SELF-Kennung.")
            ziel = os.path.normpath(os.path.join(ordner, *rel.split("/")))
            if os.path.commonpath([ordner, ziel]) != ordner:
                raise ps5_backport.BackportFehler("Pfad liegt ausserhalb des Ordners")
            os.makedirs(os.path.dirname(ziel), exist_ok=True)
            with open(ziel, "wb") as fh:
                fh.write(daten)
            neu[rel] = len(daten)
        except (OSError, ps5_backport.BackportFehler, spielbaum.BaumFehler, MemoryError) as exc:
            erg.offen.append(rel)
            erg.grund = erg.grund or "%s: %s" % (rel, str(exc) or type(exc).__name__)
    return neu


def nachtragen(werkzeug: str, paket: str, quelle: str, *, kraken: str = "",
               melden: "Callable[[int, int], None] | None" = None, zeile: "Callable[[str], None] | None" = None,
               fortschritt: "Callable[[int, str], None] | None" = None, abbruch: "Callable[[], bool] | None" = None,
               popen_extra: "dict | None" = None) -> Nachtrag:
    """Signiert die einfachen ELF in ``paket`` (von Dump Forge aus ``quelle`` gebaut) und nimmt die Kopien eines Dumpers heraus.

    Nur ein PS4-Paket wird angefasst. ``quelle`` wird nur gelesen. Das neue Paket entsteht neben dem alten und ersetzt es erst, wenn
    ``inspect`` jedes Programm in der signierten Groesse zeigt; scheitert etwas, bleibt das Paket, wie Forge es gebaut hat, und
    :class:`Nachtrag` sagt, was offen ist.

    Args:
        kraken: Kompressionsstufe des Baus - ohne Angabe nimmt ``edit`` die staerkste und braucht dafuer laenger.
        melden: ``(Programme, Kopien)``, unmittelbar bevor das Paket neu geschrieben wird.

    Raises:
        wz.Fehler: ``abgebrochen``.
    """
    halt = abbruch or (lambda: False)
    laufargs: "dict[str, Any]" = {"abbruch": abbruch, "popen_extra": popen_extra}
    erg = Nachtrag()
    if not ist_ps4_datei(paket):
        return erg
    arbeit = ""
    baum = None
    programme: "dict[str, spielbaum.BaumDatei]" = {}
    weg: "list[str]" = []
    try:
        try:
            baum = _quellbaum(quelle)
            if baum is None:
                return erg
            dateien = baum.dateien()
            if not any(d.rel.lower() == "eboot.bin" or d.rel.lower().startswith("sce_sys/") for d in dateien):
                return Nachtrag(ungeprueft=True)          # nie still "nichts zu tun", wenn der Leser das Spiel gar nicht sieht
            programme, kopien = unsignierte_im_baum(dateien, halt)
        except (spielbaum.BaumFehler, OSError) as exc:
            return Nachtrag(grund=str(exc) or type(exc).__name__, ungeprueft=True)
        if halt():
            raise wz.Fehler("abgebrochen")
        if not programme and not kopien:
            return erg
        try:
            drin = _paketdateien(werkzeug, paket, **laufargs)
        except wz.Fehler as exc:
            if str(exc) == "abgebrochen":
                raise
            return Nachtrag(offen=sorted(programme), kopien_bleiben=sorted(kopien), grund=konsole_ftp.Meldung(str(exc), exc))
        programme = {rel: d for rel, d in sorted(programme.items()) if drin.get(rel) == d.groesse}
        weg = sorted(rel for rel in kopien if rel in drin)
        if not programme and not weg:
            return erg
        ordner = os.path.dirname(os.path.abspath(paket))
        noetig = os.path.getsize(paket) + sum(d.groesse for d in programme.values()) + PLATZ_RESERVE
        frei = shutil.disk_usage(ordner).free
        if frei < noetig:
            return Nachtrag(offen=list(programme), kopien_bleiben=weg, platz=(noetig, frei))
        arbeit = plattform.temp_ordner_anlegen(_ARBEIT, ordner)
        spiel = os.path.join(arbeit, "spiel")
        os.makedirs(spiel)
        signiert = _signiert_ablegen(programme, spiel, erg, halt)
        if not signiert and not weg:
            return erg
        if melden is not None:
            melden(len(signiert), len(weg))
        neu = os.path.join(arbeit, os.path.basename(paket))
        # Je Eintrag der obersten Ebene ein ``--add``: Ein Ordner kommt zum gleichnamigen im Paket dazu, er ersetzt ihn nicht (gemessen).
        argumente = forge_cli.edit_argumente(
            paket, [(os.path.join(spiel, name), name) for name in sorted(os.listdir(spiel))], loeschen=loeschliste(weg, drin),
            kraken=kraken, ausgabe=neu, neu_schreiben=True)
        try:
            forge_cli.aendern(werkzeug, argumente, neu, zeile=zeile, fortschritt=fortschritt, **laufargs)
            nachher = _paketdateien(werkzeug, neu, **laufargs)
            falsch = [rel for rel, groesse in signiert.items() if nachher.get(rel) != groesse] + [r for r in weg if r in nachher]
            if falsch:
                raise wz.Fehler(forge_cli.EIGENE_SAETZE["ps4_nicht_drin"].format(datei=falsch[0]))
        except wz.Fehler as exc:
            if str(exc) == "abgebrochen":
                raise
            return Nachtrag(offen=list(programme), kopien_bleiben=weg, grund=konsole_ftp.Meldung(str(exc), exc))
        os.replace(neu, paket)
        erg.signiert, erg.weggelassen = sorted(signiert), weg
        return erg
    except OSError as exc:
        return Nachtrag(offen=list(programme), kopien_bleiben=weg, grund=str(exc) or type(exc).__name__)
    finally:
        if baum is not None:
            baum.schliessen()
        if arbeit:
            shutil.rmtree(arbeit, ignore_errors=True)
