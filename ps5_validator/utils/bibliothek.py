# -*- coding: utf-8 -*-
"""Der Bestand: Was liegt wo, und wie sieht es aus.

Dieses Modul beschafft die Daten für die Bibliothek - **ohne Oberfläche**,
damit sich jeder Teil einzeln nachmessen lässt. Drei Dinge stehen hier:

* **Der Suchlauf über den Rechner** (:func:`ordner_durchsuchen`) - rekursiv,
  über alle fünf Bauformen. Der bisherige Scan der Bibliothek ging nur eine
  Ebene tief; wer seine Sicherungen in ``Downloads/PS5/Spiele/...`` abgelegt
  hatte, sah eine leere Liste.

* **Der Suchlauf über die Konsole** (:func:`konsole_durchsuchen`) - über die
  bekannten Ablageorte. Die FTP-Verbindung kommt von außen herein: Sie
  gehört dem Fenster, das sie aufgebaut hat, und dieses Modul soll keine
  eigene aufmachen.

* **Der Bildspeicher** (:class:`Bildspeicher`) - einmal geöffnete Titelbilder
  bleiben auf der Platte liegen. Ohne das öffnet jeder Blick in die
  Bibliothek jeden Container neu; bei fünfzig Titeln sind das Minuten, und
  beim nächsten Öffnen wieder.

Was hier **nicht** steht: Tk, Bilder zeichnen, Fortschrittsbalken. Das Modul
kennt Pfade, Bytes und Wörterbücher.
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import re
import threading
import time
from typing import Any, Callable, Iterable

from . import shadowmount_generation as _smgen
from .logger import get_logger

log = get_logger(__name__)

#: Die Endungen, die als fertige Sicherung gelten.
CONTAINER_ENDUNGEN: tuple[str, ...] = ("ffpfsc", "ffpfs", "exfat", "ffpkg")

#: Pakete: Sonys ``.pkg`` und das ``.fpkg`` der Konsolen mit Jailbreak. Sie liegen auf dem Rechner als Dateien
#: herum und gehören in die Bibliothek (Wunsch des Nutzers, 03.10.2026); eine Ablage der Konsole sucht der
#: Suchlauf dort nicht danach ab - ShadowMount+ liest keine Pakete.
PAKET_ENDUNGEN: tuple[str, ...] = ("pkg", "fpkg")

#: Was der Suchlauf über den Rechner findet: Sicherungen und Pakete.
RECHNER_ENDUNGEN: tuple[str, ...] = CONTAINER_ENDUNGEN + PAKET_ENDUNGEN

#: Woran ein Dump-Ordner zu erkennen ist. Eines von beiden genügt: Manche
#: Dumps tragen kein ``eboot.bin`` im Wurzelverzeichnis, aber immer ein
#: ``sce_sys`` - und darin ihre :data:`PARAM_DATEIEN`.
DUMP_MERKMALE: tuple[str, ...] = ("eboot.bin", "sce_sys")

#: Ohne ``eboot.bin`` zählt ``sce_sys`` nur mit einer dieser Dateien darin (PS5 ``param.json``, PS4 ``param.sfo``).
#: Gemessen an der Konsole am 05.12.2026: Der Datenordner von PS5 Medic (``/data/homebrew/PS5MEDIC``) trägt ein
#: ``sce_sys`` mit nur ``icon0.png`` und stand als Spiel ohne Title-ID in der Bibliothek.
PARAM_DATEIEN: tuple[str, ...] = ("param.json", "param.sfo")

#: Ordner, die ein Suchlauf nie betritt - nach vollem Namen.
UEBERSPRINGEN: frozenset = frozenset({
    "__pycache__", ".git", "$RECYCLE.BIN", "System Volume Information",
    "sce_sys", "sce_module", "Media", "backports",
})

#: Dasselbe nach Namensende. ``<Spiel>_ampr_pack`` ist die Ablage der
#: gepackten Asset-Bänder: Sie liegt **neben** dem Spiel, trägt dessen Namen
#: mit einem Anhängsel und würde sonst als zweiter Titel in der Liste stehen.
#: Ein fester Name reicht dafür nicht - der Präfix ist bei jedem Spiel anders.
UEBERSPRINGEN_ENDET_AUF: tuple[str, ...] = ("_ampr_pack",)

#: Zwischenstaende des Programms neben den Spielen: eine Kopie, die noch entsteht, und ein Original, das gerade geloescht wird
#: (:mod:`bibliothek_verschieben`, ``_paket_ordner_ablegen``). Kein Titel - der Suchlauf uebergeht sie.
ZWISCHENNAME_NEU = "~ps5neu_"
ZWISCHENNAME_ALT = "~ps5alt_"

#: So tief geht der Suchlauf höchstens. Ein Dump-Ordner liegt selten mehr
#: als eine Handvoll Ebenen unter dem gewählten Ort, und ein versehentlich
#: gewähltes Laufwerkswurzelverzeichnis soll das Fenster nicht minutenlang
#: blockieren.
MAX_TIEFE: int = 8


def _ist_dump_ordner(pfad: str) -> bool:
    """Trägt dieser Ordner ein Spiel? ``eboot.bin`` oder ``sce_sys`` mit einer :data:`PARAM_DATEIEN`."""
    try:
        if os.path.exists(os.path.join(pfad, "eboot.bin")):
            return True
        sce_sys = os.path.join(pfad, "sce_sys")
        return any(os.path.isfile(os.path.join(sce_sys, name)) for name in PARAM_DATEIEN)
    except OSError:
        return False


def _endung(name: str) -> str:
    return os.path.splitext(name)[1].lower().lstrip(".")


def ordner_durchsuchen(
    wurzel: str,
    *,
    max_tiefe: int = MAX_TIEFE,
    abbruch: Callable[[], bool] | None = None,
    melden: Callable[[str], None] | None = None,
    fortschritt: Callable[[int, int, str], None] | None = None,
    endungen: tuple[str, ...] = RECHNER_ENDUNGEN,
) -> list[dict[str, Any]]:
    """Sucht ab ``wurzel`` nach Sicherungen - rekursiv, alle Bauformen.

    Ein gefundener Dump-Ordner wird **nicht weiter durchsucht**: Was darin
    liegt, gehört zu ihm und ist kein eigener Titel. Das gilt auch für
    ``wurzel`` selbst: Ist der gewählte Ort ein Dump-Ordner, ist er der eine
    Fund. Bis zum 03.10.2026 prüfte der Suchlauf nur die Unterordner - wer
    einen Dump-Ordner selbst als Scan-Ordner eintrug, ließ ihn durch sein
    ganzes Innere laufen (``Dirt 5``: 4297 Verzeichnisse, 36 s) und bekam
    keinen Treffer.

    Args:
        wurzel: Der gewählte Ort.
        max_tiefe: Wie viele Ebenen tief, von ``wurzel`` aus gezählt.
        abbruch: Wird zwischen den Ebenen gefragt; ``True`` beendet die Suche.
        melden: Bekommt jede Stelle, die sich nicht lesen ließ. Eine leere
            Liste sieht sonst aus wie "da ist nichts" und nicht wie "durfte
            nicht nachsehen" - derselbe Fehler steckte bis v1.9.11 im alten
            Scan.
        fortschritt: ``(Ordner gesehen, Funde, aktueller Ordner)`` - nach
            jedem gelesenen Verzeichnis. Für die Anzeige; wer ihn braucht,
            drosselt selbst (``bibliothek_fortschritt.Drossel``).
        endungen: Welche Dateiendungen als Fund zählen; ohne Angabe
            :data:`RECHNER_ENDUNGEN` (Sicherungen und Pakete).

    Returns:
        Je Fund ``{"pfad", "art", "groesse", "name"}``. ``art`` ist
        ``"folder"`` oder eine der ``endungen``.
    """
    funde: list[dict[str, Any]] = []
    wurzel = os.path.abspath(wurzel)
    if not os.path.isdir(wurzel):
        if melden:
            melden(wurzel)
        return funde
    if _ist_dump_ordner(wurzel):
        name = os.path.basename(wurzel.rstrip("\\/")) or wurzel
        if fortschritt is not None:
            fortschritt(1, 1, wurzel)
        return [{"pfad": wurzel, "art": "folder", "groesse": None, "name": name}]
    gesehen = [0]

    def _gehe(ordner: str, tiefe: int) -> None:
        if abbruch is not None and abbruch():
            return
        if tiefe > max_tiefe:
            return
        try:
            eintraege = sorted(os.scandir(ordner), key=lambda e: e.name.lower())
        except OSError as exc:
            log.debug("Bibliothek: %s nicht lesbar (%s)", ordner, exc)
            if melden:
                melden(ordner)
            return
        gesehen[0] += 1
        # "Media" ist nur als Teil eines Spiels uninteressant (Unity). Ein eigener Ordner dieses Namens (D:\\Media\\PS5) wurde bis zum
        # 22.12.2026 ohne ein Wort uebergangen (Gesamtpruefung).
        im_spiel = any(e.name in ("sce_sys", "sce_module", "eboot.bin") for e in eintraege)
        if fortschritt is not None:
            fortschritt(gesehen[0], len(funde), ordner)

        for eintrag in eintraege:
            if abbruch is not None and abbruch():
                return
            try:
                ist_ordner = eintrag.is_dir(follow_symlinks=False)
            except OSError:
                continue

            if ist_ordner:
                if eintrag.name in UEBERSPRINGEN and (eintrag.name != "Media" or im_spiel):
                    continue
                if (eintrag.name.endswith(UEBERSPRINGEN_ENDET_AUF)
                        or eintrag.name.startswith((ZWISCHENNAME_NEU, ZWISCHENNAME_ALT))):
                    continue
                if _ist_dump_ordner(eintrag.path):
                    funde.append({
                        "pfad": eintrag.path,
                        "art": "folder",
                        "groesse": None,
                        "name": eintrag.name,
                    })
                    if fortschritt is not None:
                        fortschritt(gesehen[0], len(funde), eintrag.path)
                    continue          # nicht hineinsteigen - das ist EIN Titel
                _gehe(eintrag.path, tiefe + 1)
                continue

            art = _endung(eintrag.name)
            if art not in endungen:
                continue
            try:
                groesse = eintrag.stat().st_size
            except OSError:
                groesse = None
            funde.append({
                "pfad": eintrag.path,
                "art": art,
                "groesse": groesse,
                "name": os.path.splitext(eintrag.name)[0],
            })
            if fortschritt is not None:
                fortschritt(gesehen[0], len(funde), eintrag.path)

    _gehe(wurzel, 0)
    return funde


# ---------------------------------------------------------------------------
# Die Konsole
# ---------------------------------------------------------------------------

def _ist_dump_ordner_auf_konsole(
        ftp: Any, pfad: str,
        auflisten: Callable[[Any, str], dict[str, list[str]]]) -> bool:
    """Traegt der Ordner auf der Konsole die Merkmale eines Spiels?

    Das Gegenstueck zu :func:`_ist_dump_ordner`, nur ueber FTP statt ueber
    das Dateisystem. Die beiden duerfen **nicht** denselben Namen tragen:
    Python nimmt in einem Modul die letzte Definition, und die zweite
    verdeckte am 12.09.2026 die erste - der ganze Suchlauf ueber den
    Rechner fiel mit einem TypeError aus.

    Gesucht wird nach :data:`DUMP_MERKMALE` - ``eboot.bin`` als Datei oder
    ``sce_sys`` als Unterordner, dann aber mit einer :data:`PARAM_DATEIEN`
    darin (ein Umlauf mehr, nur fuer Ordner ohne ``eboot.bin``). Ein
    Papierkorb oder ein leerer Sammelordner hat weder das eine noch das
    andere, der Datenordner einer App (PS5 Medic, 05.12.2026) ein
    ``sce_sys`` nur mit dem Symbolbild.

    Ein Fehler beim Auflisten gilt als Nein: Was sich nicht lesen laesst,
    gehoert nicht als Spiel in die Liste.
    """
    def _namen(eintraege: list) -> set[str]:
        return {str(e[0] if isinstance(e, (tuple, list)) else e).lower() for e in eintraege}

    try:
        inhalt = auflisten(ftp, pfad)
    except Exception as exc:  # noqa: BLE001
        log.debug("Bibliothek: %s nicht lesbar (%s)", pfad, exc)
        return False
    if "eboot.bin" in _namen(inhalt.get("files", [])):
        return True
    sce_sys = next((str(n) for n in inhalt.get("dirs", []) if str(n).lower() == "sce_sys"), "")
    if not sce_sys:
        return False
    try:
        darin = auflisten(ftp, "%s/%s" % (pfad.rstrip("/"), sce_sys))
    except Exception as exc:  # noqa: BLE001
        log.debug("Bibliothek: %s/%s nicht lesbar (%s)", pfad, sce_sys, exc)
        return False
    return any(name in _namen(darin.get("files", [])) for name in PARAM_DATEIEN)


def konsole_durchsuchen(
    ftp: Any,
    scanpfade: Iterable[str],
    *,
    ist_ordner: Callable[[Any, str], bool],
    auflisten: Callable[[Any, str], dict[str, list[str]]],
    abbruch: Callable[[], bool] | None = None,
    fortschritt: Callable[[int, int, str], None] | None = None,
) -> list[dict[str, Any]]:
    """Sucht auf der Konsole nach Sicherungen.

    Die FTP-Verbindung und die beiden Helfer kommen von außen: Das Fenster
    hat sie aufgebaut, kennt Zeitüberschreitungen und Anmeldung, und dieses
    Modul soll daneben keine zweite Verbindung aufmachen.

    Gesucht wird **eine Ebene** je Ablageort - so liegen die Spiele dort:
    ``/data/homebrew/<Spiel>`` oder ``/data/homebrew/<Spiel>.ffpkg``. Tiefer
    zu gehen kostet bei FTP jedesmal einen Umlauf und bringt nichts.

    Args:
        ftp: Die offene Verbindung.
        scanpfade: Die Ablageorte, die geprüft werden sollen.
        ist_ordner: ``(ftp, pfad) -> bool``.
        auflisten: ``(ftp, pfad) -> {"dirs": [...], "files": [...]}``.
        abbruch: Wird zwischen den Orten gefragt.
        fortschritt: ``(Nummer des Ortes, Zahl der Orte, Ort)`` - vor jedem
            Ort, auch vor einem, den es nicht gibt. Für die Anzeige: Die
            Zahl der Orte steht von Anfang an fest, anders als die der Funde.

    Returns:
        Je Fund ``{"pfad", "art", "groesse", "name", "ablage"}``.
    """
    funde: list[dict[str, Any]] = []
    gesehen: set[str] = set()
    orte = [str(p).rstrip("/") for p in scanpfade]
    # ``/mnt/usb0`` steht selbst in der Liste - dort liegen Abbilder, die
    # ShadowMount+ sonst nie indiziert. Dadurch taucht ``/mnt/usb0/homebrew``
    # zweimal auf: einmal als Ablageort, einmal als vermeintliches Spiel
    # darin. Ein Ablageort ist kein Fund.
    ist_ablageort = set(orte)

    for nummer, ort in enumerate(orte, start=1):
        if abbruch is not None and abbruch():
            break
        if fortschritt is not None:
            fortschritt(nummer, len(orte), ort)
        try:
            if not ist_ordner(ftp, ort):
                continue
            inhalt = auflisten(ftp, ort)
        except Exception as exc:  # noqa: BLE001
            log.debug("Bibliothek: %s auf der Konsole nicht lesbar (%s)", ort, exc)
            continue

        for name in inhalt.get("dirs", []):
            pfad = "%s/%s" % (ort.rstrip("/"), name)
            if pfad in gesehen or pfad in ist_ablageort:
                continue
            if name in UEBERSPRINGEN or name.endswith(UEBERSPRINGEN_ENDET_AUF):
                continue
            # Nicht jeder Ordner ist ein Spiel. Auf einem USB-Datentraeger
            # der Konsole liegen ``GAMES``, ``GAMEI`` und der Papierkorb
            # gleich neben den Dumps; ohne diese Pruefung standen sie als
            # Titel in der Bibliothek. Ein Umlauf je Ordner kostet bei einer
            # Handvoll Ordnern nichts - der ganze Suchlauf braucht unter
            # einer Sekunde.
            if not _ist_dump_ordner_auf_konsole(ftp, pfad, auflisten):
                continue
            gesehen.add(pfad)
            funde.append({"pfad": pfad, "art": "folder", "groesse": None,
                          "name": name, "ablage": ort})

        for eintrag in inhalt.get("files", []):
            # ``auflisten`` darf Namen liefern oder ``(name, groesse)``.
            # Der Browser des Programms gibt Tupel zurueck - so steht die
            # Groesse gleich in der Liste, ohne dass jemand die Datei dafuer
            # noch einmal ueber FTP nachschlagen muss.
            if isinstance(eintrag, (tuple, list)):
                name = str(eintrag[0])
                try:
                    groesse = int(eintrag[1]) if len(eintrag) > 1 else None
                except (TypeError, ValueError):
                    groesse = None
            else:
                name, groesse = str(eintrag), None
            art = _endung(name)
            if art not in CONTAINER_ENDUNGEN:
                continue
            pfad = "%s/%s" % (ort.rstrip("/"), name)
            if pfad in gesehen:
                continue
            gesehen.add(pfad)
            funde.append({"pfad": pfad, "art": art, "groesse": groesse,
                          "name": os.path.splitext(name)[0], "ablage": ort})

    return funde


#: Kuerzer als das gilt ein Name als zu allgemein fuer einen Abgleich.
#: "Demo" oder "Game" wuerden sonst auf irgendetwas passen.
MINDESTLAENGE_ABGLEICH = 8


def namen_vergleichbar(links: str) -> str:
    """Bringt einen Titel auf eine Form, die sich vergleichen laesst.

    Derselbe Titel heisst an drei Stellen drei Mal anders: Die Konsole
    fuehrt "Crazy Chicken Shooter Bundle", die Datei heisst
    "Crazy Chicken Shooter.ffpfsc", und auf dem USB-Datentraeger steht
    "Arcade_Game_Zone". Interpunktion, Unterstriche, Gross- und
    Kleinschreibung und Versionsanhaengsel fallen deshalb weg.
    """
    return "".join(z for z in links.lower() if z.isalnum())


def name_zuordnen(name: str, verzeichnis: dict[str, str]) -> str:
    """Sucht zu einem Titel die Kennung aus einem Namensverzeichnis.

    Verglichen wird ueber den Anfang: Der kuerzere der beiden Namen muss
    den laengeren beginnen. Anders geht es nicht - der Dateiname traegt
    oft einen Versionszusatz ("... (01.000.000)"), die Konsole dafuer ein
    "Bundle" am Ende.

    Mehrdeutigkeit gilt als Fehlschlag: Passen zwei Titel, ist keiner
    gemeint. Ein falsches Titelbild ist schlimmer als gar keines - es
    sieht richtig aus.

    Args:
        name: Der Titel, wie er am Fund steht.
        verzeichnis: ``{vergleichbarer Name: Kennung}``.

    Returns:
        Die Kennung, oder ``""``.
    """
    gesucht = namen_vergleichbar(name)
    if len(gesucht) < MINDESTLAENGE_ABGLEICH:
        return ""
    treffer = {kennung for bekannt, kennung in verzeichnis.items()
               if len(bekannt) >= MINDESTLAENGE_ABGLEICH
               and (gesucht.startswith(bekannt) or bekannt.startswith(gesucht))}
    return treffer.pop() if len(treffer) == 1 else ""


# ---------------------------------------------------------------------------
# Namen, Fassungen, Firmware
#
# Seit dem 25.09.2026 zeigt die Bibliothek mehr als Titel und Fassung: die
# Mindest-Firmware gegen die der Konsole, die neueste Fassung laut
# PROSPEROPatches und einheitliche Namen zum Umbenennen. Die Anregung kam aus
# dem "PKG Viewer" von Loopayeh (MIT-Lizenz); uebernommen sind Ideen, kein
# Code. Hier steht nur Rechnerei ueber Zeichenketten - ohne Dateisystem,
# Netz oder Tk.
# ---------------------------------------------------------------------------

#: Leere Angaben, wie sie die Metadatenleser liefern ("–" ist ein Gedankenstrich).
_LEER: frozenset = frozenset({"", "-", "–", "?", "unbekannt", "unknown"})

#: Eine Title-ID steht allein - "PPSA01234", "CUSA12345".
_KENNUNG_RE = re.compile(r"[A-Z]{4}\d{5}")

#: Die Region als Kuerzel nach den ersten beiden Zeichen der Content-ID.
REGION_KURZ: dict[str, str] = {"EP": "EU", "UP": "US", "JP": "JP",
                               "HP": "AS", "AP": "AS", "KP": "KR"}

#: Dasselbe aus den Regionsnamen, die die Metadatenleser schreiben - der
#: aus MkPFS ("EUR", "JPN") und der eigene ("Europa", "Japan").
_REGION_AUS_NAMEN: dict[str, str] = {
    "eur": "EU", "europa": "EU", "europe": "EU",
    "usa": "US", "americas": "US",
    "jpn": "JP", "japan": "JP",
    "asia": "AS", "asien": "AS",
    "kor": "KR", "korea": "KR",
}


def _wert(angaben: dict[str, Any], schluessel: str) -> str:
    """Ein Feld der Angaben - Platzhalter wie "–" gelten als leer."""
    wert = str((angaben or {}).get(schluessel) or "").strip()
    return "" if wert.lower() in _LEER else wert


def region_kurz(angaben: dict[str, Any]) -> str:
    """Die Region als Kuerzel ("EU", "US", ...), oder "" wenn unbekannt.

    Zuerst aus der Content-ID ("EP0001-PPSA01234_00-..." -> "EU"): Sie traegt
    die Region verlaesslich. Das Feld ``region`` ist je nach Leser anders
    beschriftet und kommt deshalb erst danach.
    """
    kennung = _wert(angaben, "content_id").upper()
    if kennung[:2] in REGION_KURZ:
        return REGION_KURZ[kennung[:2]]
    return _REGION_AUS_NAMEN.get(_wert(angaben, "region").lower(), "")


def fassung_kurz(fassung: str) -> str:
    """"01.008.000" -> "1.8.0" - fuehrende Nullen je Stelle fallen weg.

    Was nicht nur aus (ASCII-)Ziffern und Punkten besteht, bleibt, wie es ist - auch eine Stelle mit mehr als 18 Ziffern. Pruefrunde 03.12.2026:
    ``str.isdigit`` ist auch fuer ``²`` wahr, und ``int`` wirft dort ``ValueError`` (ebenso ab 4300 Ziffern); beides kam aus einer kaputten
    ``param.json`` bis in die Namensbildung.
    """
    text = str(fassung or "").strip()
    teile = text.split(".")
    if not text or not all(teil.isascii() and teil.isdigit() and len(teil) <= 18 for teil in teile):
        return text
    return ".".join(str(int(teil)) for teil in teile)


def fassung_teile(fassung: str) -> tuple[int, ...] | None:
    """Die Zahlen einer Fassung zum Vergleichen, oder None (je Zahl hoechstens 18 ASCII-Ziffern, ``int`` wirft sonst ab 4300 Ziffern)."""
    zahlen = re.findall(r"[0-9]{1,18}", str(fassung or ""))
    return tuple(int(z) for z in zahlen) if zahlen else None


def fassung_vergleichen(eigene: str, andere: str) -> int | None:
    """-1, 0 oder 1 wie ``eigene`` gegen ``andere`` - None, wenn eine fehlt.

    Stelle fuer Stelle als Zahl: "01.010.000" ist neuer als "01.008.000",
    auch wenn die Zeichenkette kleiner aussieht. Fehlende Stellen zaehlen als
    0 ("1.8" == "01.008.000").
    """
    links, rechts = fassung_teile(eigene), fassung_teile(andere)
    if links is None or rechts is None:
        return None
    laenge = max(len(links), len(rechts))
    links += (0,) * (laenge - len(links))
    rechts += (0,) * (laenge - len(rechts))
    return (links > rechts) - (links < rechts)


def firmware_teile(firmware: str) -> tuple[int, int] | None:
    """Haupt- und Nebenstand einer Firmware-Angabe, oder None.

    Zwei Schreibweisen kommen vor: die der param.json nach der
    Aufbereitung ("09.00.00.00", "9.00") und die der Konsolensuche
    ("system-version: 12000020" - Hauptstand, Nebenstand, Rest).
    """
    text = str(firmware or "").strip().lower()
    if text.startswith("0x"):
        text = text[2:]
    if not text or text in _LEER:
        return None
    treffer = re.match(r"(\d{1,2})\.(\d{1,2})", text)
    if treffer:
        return int(treffer.group(1)), int(treffer.group(2))
    treffer = re.fullmatch(r"(\d{2})(\d{2})\d{4}(?:\d{8})?", text)
    if treffer:
        return int(treffer.group(1)), int(treffer.group(2))
    return None


def firmware_kurz(firmware: str) -> str:
    """"09.00.00.00" -> "9.00", "12000020" -> "12.00"; unbekannt -> ""."""
    teile = firmware_teile(firmware)
    return "%d.%02d" % teile if teile else ""


def firmware_vergleichen(verlangt: str, konsole: str) -> int | None:
    """-1, 0 oder 1 wie die verlangte Firmware gegen die der Konsole.

    ``1`` heisst: Das Spiel verlangt mehr, als die Konsole hat - ohne
    BACKPORT startet es dort nicht. ``None``, wenn eine Seite unbekannt ist.
    """
    links, rechts = firmware_teile(verlangt), firmware_teile(konsole)
    if links is None or rechts is None:
        return None
    return (links > rechts) - (links < rechts)


# ---------------------------------------------------------------------------
# Umbenennen
# ---------------------------------------------------------------------------

#: Die Namensformen - Kennung und Beispiel. Die ersten drei sind dieselben
#: wie im Fenster "Dump umbenennen" (``dump_rename.build_presets``), damit
#: beide Stellen gleich benennen; die vierte ist die Form des PKG Viewers.
NAMENSFORMEN: tuple[str, ...] = (
    "titel_kennung_fassung_region",     # Elden Ring - PPSA04610 - v1.17.0 - EU
    "kennung_titel_fassung",            # PPSA04610 Elden Ring (01.017.000)
    "kennung_titel",                    # PPSA04610 Elden Ring
    "kennung",                          # PPSA04610
)

#: So lang darf der Titel im neuen Namen hoechstens werden. Windows kennt
#: 260 Zeichen fuer den ganzen Pfad; ein Titel mit Untertitel und Edition
#: kommt leicht auf 120.
TITEL_HOECHSTENS: int = 120

#: Die Zustaende eines Plans. Nur "bereit" wird umbenannt.
BEREIT = "bereit"
GLEICH = "gleich"
OHNE_KENNUNG = "ohne_kennung"
ZIEL_VORHANDEN = "ziel_vorhanden"
DOPPELT = "doppelt"
AUF_KONSOLE = "konsole"
FEHLT = "fehlt"
#: Teil eines geteilten Pakets (``<Name>_0.pkg``, ``_1`` ..., ``_sc``): Die Teile gehoeren ueber ihren gemeinsamen Namen zusammen.
TEILPAKET = "teilpaket"
#: Quelle oder Ergebnis der laufenden Aufgabe.
IN_GEBRAUCH = "in_gebrauch"

_TEILPAKET_RE = re.compile(r"(.+)_(\d+|sc)\.pkg", re.IGNORECASE)


def ist_teilpaket(pfad: str) -> bool:
    """Gehoert ``pfad`` zu einem geteilten Paket - liegt also ein weiterer Teil desselben Namens daneben?

    Umbenannt wurde bis zum 22.12.2026 jeder Teil mit lesbarem Kopf fuer sich: ``Spiel_sc.pkg`` hiess danach ``Spiel - PPSA...pkg``,
    die uebrigen Teile blieben, und das Zusammenfuegen baute ohne ihn ein unvollstaendiges Paket (Gesamtpruefung). Ein einzelnes
    Paket, dessen Name nur zufaellig so endet, laesst sich weiter umbenennen.
    """
    ordner, name = os.path.split(pfad)
    treffer = _TEILPAKET_RE.fullmatch(name)
    if not treffer:
        return False
    try:
        nachbarn = os.listdir(ordner or os.curdir)
    except OSError:
        return True                             # nicht feststellbar: lieber nicht zerreissen
    stamm = treffer.group(1).lower()
    for anderer in nachbarn:
        teil = _TEILPAKET_RE.fullmatch(anderer)
        if teil and teil.group(1).lower() == stamm and anderer.lower() != name.lower():
            return True
    return False


def _dieselbe(alt: str, neu: str) -> bool:
    """Zeigen beide Namen auf denselben Eintrag (nur die Schreibung ist anders)? ``normcase`` faltet unter macOS nicht."""
    if _vergleichsform(alt) == _vergleichsform(neu):
        return True
    try:
        return os.path.samefile(alt, neu) and os.path.basename(alt).lower() == os.path.basename(neu).lower()
    except OSError:
        return False


def neuer_name(angaben: dict[str, Any], form: str) -> str:
    """Der neue Name **ohne Endung** - oder "", wenn die Angaben nicht reichen.

    Ohne Title-ID gibt es keinen Namen: Sie ist das Einzige, was jede Form
    traegt, und ohne sie saehe das Ergebnis richtig aus und waere es nicht.
    """
    from .dump_rename import (PRESET_PPSA_ONLY, PRESET_PPSA_TITLE,
                              PRESET_PPSA_TITLE_VERSION, build_presets,
                              sanitize_name)

    kennung = _wert(angaben, "title_id").upper()
    if not _KENNUNG_RE.fullmatch(kennung):
        return ""
    titel = sanitize_name(_wert(angaben, "title"))[:TITEL_HOECHSTENS].strip()
    fassung = _wert(angaben, "version")
    if form == "titel_kennung_fassung_region":
        teile = [titel] if titel else []
        teile.append(kennung)
        if fassung:
            teile.append("v" + fassung_kurz(fassung))
        region = region_kurz(angaben)
        if region:
            teile.append(region)
        return sanitize_name(" - ".join(teile))
    vorlagen = build_presets(kennung, titel, fassung, True, bool(fassung))
    name = {"kennung_titel_fassung": vorlagen[PRESET_PPSA_TITLE_VERSION],
            "kennung_titel": vorlagen[PRESET_PPSA_TITLE],
            "kennung": vorlagen[PRESET_PPSA_ONLY]}.get(form, "")
    return sanitize_name(name)


def _vergleichsform(pfad: str) -> str:
    return os.path.normcase(os.path.abspath(pfad))


def umbenennen_planen(eintraege: Iterable[dict], form: str) -> list[dict[str, Any]]:
    """Plant das Umbenennen - **ohne etwas anzufassen**.

    Args:
        eintraege: Eintraege der Bibliothek (``path``, ``kind``, ``meta``,
            ``ps5``).
        form: Eine der :data:`NAMENSFORMEN`.

    Returns:
        Je Eintrag ``{"eintrag", "alt", "neu", "zustand"}``. ``neu`` ist der
        volle neue Pfad; Endungen bleiben, wie sie waren. Auf der Konsole
        wird nichts umbenannt: Dort liest ShadowMount+ die Namen, und ein
        Fehlgriff liesse ein Spiel verschwinden.
    """
    plan: list[dict[str, Any]] = []
    vergeben: set[str] = set()
    for eintrag in eintraege:
        alt = str(eintrag.get("path") or "")
        zeile: dict[str, Any] = {"eintrag": eintrag, "alt": alt, "neu": "",
                                 "zustand": BEREIT}
        plan.append(zeile)
        if eintrag.get("ps5"):
            zeile["zustand"] = AUF_KONSOLE
            continue
        if not alt or not os.path.exists(alt):
            zeile["zustand"] = FEHLT
            continue
        if ist_teilpaket(alt):
            zeile["zustand"] = TEILPAKET
            continue
        name = neuer_name(eintrag.get("meta") or {}, form)
        if not name:
            zeile["zustand"] = OHNE_KENNUNG
            continue
        endung = "" if os.path.isdir(alt) else os.path.splitext(alt)[1]
        neu = os.path.join(os.path.dirname(alt), name + endung)
        zeile["neu"] = neu
        if neu == alt:
            zeile["zustand"] = GLEICH
            continue
        ziel = _vergleichsform(neu)
        # Nur die Schreibweise anders ("elden ring" -> "Elden Ring"): Auf
        # Windows und macOS "gibt" es das Ziel schon - es ist die Datei
        # selbst. Das ist kein Hindernis, os.rename kann das.
        if os.path.exists(neu) and not _dieselbe(alt, neu):
            zeile["zustand"] = ZIEL_VORHANDEN
        elif ziel in vergeben:
            zeile["zustand"] = DOPPELT
        else:
            vergeben.add(ziel)
    return plan


#: Wo die Protokolle zum Rueckgaengigmachen liegen - im Einstellungsordner.
PROTOKOLL_MUSTER = "umbenannt_%s.json"
#: So oft bietet "Rueckgaengig" den gescheiterten Rest eines Laufs an; danach gilt das Protokoll als erledigt.
RUECKGAENGIG_VERSUCHE = 3


def _protokoll_schreiben(ordner: str, paare: list[tuple[str, str]]) -> str:
    """Legt das Protokoll eines Laufs ab - ohne es kann niemand zurueck."""
    os.makedirs(ordner, exist_ok=True)
    marke = time.strftime("%Y%m%d-%H%M%S")
    pfad = os.path.join(ordner, PROTOKOLL_MUSTER % marke)
    nummer = 1
    while os.path.exists(pfad):
        nummer += 1
        pfad = os.path.join(ordner, PROTOKOLL_MUSTER % ("%s-%d" % (marke, nummer)))
    zwischen = pfad + ".tmp"
    with io.open(zwischen, "w", encoding="utf-8") as datei:
        json.dump({"zeit": time.strftime("%Y-%m-%d %H:%M:%S"),
                   "paare": [[alt, neu] for alt, neu in paare]},
                  datei, ensure_ascii=True, indent=1)       # ein halbes Emoji im Titel laesst sich als UTF-8 nicht schreiben
    os.replace(zwischen, pfad)
    return pfad


#: Das eigene Packprofil neben einem Dump-Ordner (``<Ordner>_ampr_pack.toml``) - es gehoert ueber den Namen zum Spiel.
PROFIL_ANHANG = "_ampr_pack.toml"


def umbenennen_ausfuehren(plan: Iterable[dict], protokoll_ordner: str,
                          umbenennen: Callable[[str, str], None] | None = None,
                          gesperrt: "Callable[[str], bool] | None" = None
                          ) -> dict[str, Any]:
    """Benennt um, was im Plan bereit und gewaehlt ist.

    Direkt davor wird noch einmal nachgesehen: Zwischen Plan und Ausfuehren
    kann jemand eine Datei gleichen Namens angelegt haben, und
    ``os.rename`` ueberschreibt unter Linux ohne Frage.

    Args:
        plan: Aus :func:`umbenennen_planen`; ``gewaehlt`` (Vorgabe True)
            nimmt einzelne Zeilen heraus.
        protokoll_ordner: Ablage fuer das Protokoll zum Rueckgaengigmachen.
        umbenennen: Fuer Tests; Vorgabe ``os.rename``.
        gesperrt: Sagt, ob die laufende Aufgabe diesen Pfad gerade benutzt - dann bleibt er (:data:`IN_GEBRAUCH`).

    Ein eigenes Packprofil neben dem Ordner zieht mit um: Unter dem alten Namen fand es der naechste Lauf nicht mehr und packte
    still mit dem Standardprofil (Gesamtpruefung 22.12.2026).

    Returns:
        ``{"erledigt": [(alt, neu)], "fehler": [(alt, text)], "protokoll": pfad, "protokoll_fehler": text,
        "profile_bleiben": [(pfad, grund)]}``. ``profile_bleiben``: Packprofile, die nicht mit umzogen (:data:`ZIEL_VORHANDEN`
        oder der Fehlertext).
        Laesst sich das Protokoll nicht schreiben, ist ``protokoll`` leer und ``protokoll_fehler`` nennt den Grund:
        Der Lauf ist dann nicht mehr ueber "Rueckgaengig" zurueckzunehmen (Gesamtpruefung 11.11.2026, S8).
    """
    tun = umbenennen or os.rename
    erledigt: list[tuple[str, str]] = []
    beigaben: list[tuple[str, str]] = []
    profile_bleiben: list[tuple[str, str]] = []
    fehler: list[tuple[str, str]] = []
    for zeile in plan:
        if zeile.get("zustand") != BEREIT or not zeile.get("gewaehlt", True):
            continue
        alt, neu = str(zeile["alt"]), str(zeile["neu"])
        if gesperrt is not None and gesperrt(alt):
            fehler.append((alt, IN_GEBRAUCH))
            continue
        # ``ValueError``: ein Titel mit einem Nullzeichen. Bis zum 22.12.2026 brach er den ganzen Lauf ab - was davor schon umbenannt
        # war, stand in keinem Protokoll und liess sich nicht zuruecknehmen (Gesamtpruefung).
        try:
            if os.path.exists(neu) and not _dieselbe(alt, neu):
                fehler.append((alt, ZIEL_VORHANDEN))
                continue
            tun(alt, neu)
        except (OSError, ValueError) as exc:
            fehler.append((alt, str(exc)))
            continue
        erledigt.append((alt, neu))
        if os.path.isfile(alt + PROFIL_ANHANG):
            try:
                if os.path.exists(neu + PROFIL_ANHANG) and not _dieselbe(alt + PROFIL_ANHANG, neu + PROFIL_ANHANG):
                    profile_bleiben.append((alt + PROFIL_ANHANG, ZIEL_VORHANDEN))
                    continue
                tun(alt + PROFIL_ANHANG, neu + PROFIL_ANHANG)
                beigaben.append((alt + PROFIL_ANHANG, neu + PROFIL_ANHANG))
            except (OSError, ValueError) as exc:
                log.warning("Umbenennen: Packprofil %s bleibt zurueck (%s)", alt + PROFIL_ANHANG, exc)
                profile_bleiben.append((alt + PROFIL_ANHANG, str(exc) or exc.__class__.__name__))
    protokoll = ""
    protokoll_fehler = ""
    if erledigt:
        try:
            protokoll = _protokoll_schreiben(protokoll_ordner, erledigt + beigaben)
        except (OSError, ValueError) as exc:
            log.warning("Umbenennen: Protokoll nicht schreibbar (%s)", exc)
            protokoll_fehler = str(exc) or exc.__class__.__name__
    return {"erledigt": erledigt, "fehler": fehler, "protokoll": protokoll, "protokoll_fehler": protokoll_fehler,
            "profile_bleiben": profile_bleiben}


def protokolle(ordner: str) -> list[str]:
    """Die Protokolle, die sich noch rueckgaengig machen lassen - neueste zuerst."""
    try:
        namen = [n for n in os.listdir(ordner)
                 if n.startswith("umbenannt_") and n.endswith(".json")]
    except OSError:
        return []
    return [os.path.join(ordner, n) for n in sorted(namen, reverse=True)]


def rueckgaengig(protokoll: str,
                 umbenennen: Callable[[str, str], None] | None = None,
                 gesperrt: "Callable[[str], bool] | None" = None
                 ) -> dict[str, Any]:
    """Macht einen Lauf rueckgaengig - in umgekehrter Reihenfolge.

    Zurueck geht nur, was noch unter dem neuen Namen liegt und dessen alter
    Name frei ist; alles andere steht danach in ``fehler``. Das Protokoll
    bekommt die Endung ``.erledigt``, damit es nicht ein zweites Mal
    angeboten wird.

    ``gesperrt`` sagt wie bei :func:`umbenennen_ausfuehren`, ob ein Pfad gerade benutzt wird. Ein solches Paar bleibt im Protokoll
    und zaehlt nicht als Fehlversuch (Gesamtpruefung 28.12.2026: "Rueckgaengig" nahm der laufenden Aufgabe die Quelle weg).
    """
    tun = umbenennen or os.rename
    with io.open(protokoll, encoding="utf-8") as datei:
        daten = json.load(datei)
    paare = [(str(a), str(n)) for a, n in (daten.get("paare") or [])]
    erledigt: list[tuple[str, str]] = []
    fehler: list[tuple[str, str]] = []
    # Paare, die nur voruebergehend scheiterten (``OSError``, etwa WinError 32 bei einer geoeffneten Datei): Sie bleiben im
    # Protokoll und werden beim naechsten Klick wieder angeboten. Bis zum 28.11.2026 wurde das Protokoll auch dann als erledigt
    # abgelegt - der Rest liess sich nie mehr zurueckbenennen, und der naechste Klick bot den aelteren Lauf an (Gesamtpruefung).
    nochmal: list[tuple[str, str]] = []
    benutzt: set[tuple[str, str]] = set()
    for alt, neu in reversed(paare):
        if not os.path.exists(neu):
            fehler.append((neu, FEHLT))
            continue
        if os.path.exists(alt) and not _dieselbe(alt, neu):
            fehler.append((alt, ZIEL_VORHANDEN))
            continue
        if gesperrt is not None and gesperrt(neu):
            fehler.append((neu, IN_GEBRAUCH))
            nochmal.append((alt, neu))
            benutzt.add((alt, neu))
            continue
        try:
            tun(neu, alt)
        except OSError as exc:
            fehler.append((neu, str(exc)))
            nochmal.append((alt, neu))
            continue
        erledigt.append((neu, alt))
    # Hoechstens RUECKGAENGIG_VERSUCHE Anlaeufe: Ein dauerhaft scheiterndes Paar (schreibgeschuetzte Freigabe) hielte das Protokoll
    # sonst fuer immer offen, und der Knopf boete nie mehr die aelteren Laeufe an (Runde 2, 28.11.2026).
    versuche = int(daten.get("versuche") or 0) + (0 if nochmal and len(nochmal) == len(benutzt) else 1)
    if nochmal and versuche >= RUECKGAENGIG_VERSUCHE:
        nochmal = [paar for paar in nochmal if paar in benutzt]
    try:
        if nochmal:
            daten["versuche"] = versuche
            daten["paare"] = [[alt, neu] for alt, neu in reversed(nochmal)]
            zwischen = protokoll + ".tmp"
            with io.open(zwischen, "w", encoding="utf-8") as datei:
                json.dump(daten, datei, ensure_ascii=True, indent=1)
            os.replace(zwischen, protokoll)
        else:
            os.replace(protokoll, protokoll + ".erledigt")
    except OSError as exc:
        log.debug("Umbenennen: Protokoll %s nicht abgelegt (%s)", protokoll, exc)
    return {"erledigt": erledigt, "fehler": fehler}


# ---------------------------------------------------------------------------
# Einbauten: AMPR EMU, PlayGo, BACKPORT, Asset-Pack
# ---------------------------------------------------------------------------

#: Wo ShadowMount+ die Ersatzbibliotheken eines Spiels sucht - der erste
#: vorhandene Ordner gilt. Gemessen am Quelltext (``sm_fakelib.c``,
#: ``resolve_game_fakelib_source_for_path``) von 1.7beta1 (Archiv "1.7") und
#: 1.7beta2: erst ``backports/<ID>/fakelib2`` und ``backports/<ID>/fakelib``,
#: dann dieselben beiden im Spiel. ``fakelib2`` wird dort exklusiv
#: eingehaengt - liegt es neben ``fakelib``, wird ``fakelib`` gar nicht
#: gelesen. 1.7alpha8 bis alpha13fix1 lasen im Spielordner nur ``fakelib``;
#: zwischen 1.7beta3 und 1.7beta4 unveraendert (am Diff nachgesehen, 04.10.2026);
#: Seit dem 24.12.2026 liegt 1.7beta14a bei; Diff 1.7beta13 bis 1.7beta14a gelesen (94 Dateien): ``resolve_game_fakelib_source_for_path``
#: und ``resolve_backport_path_for_title`` stehen nicht im Diff, ``config.ini.example`` auch nicht - die Reihenfolge hier gilt weiter.
#: NEU in ``sm_fakelib.c`` (``init_cache_context``, ``rebuild_fakelib_cache``): Gewinnt das ``fakelib`` eines Backport-Ordners, kopiert
#: der Cache zuerst das ``fakelib`` des SPIELS hinein und den Backport-Ordner darueber (gleicher Dateiname: der Backport gewinnt); ein
#: ``fakelib2`` bleibt allein. Bis 1.7beta13b blieb das ``fakelib`` des Spiels in dem Fall ungelesen. Die Anzeige der Einbauten
#: rechnet seit dem 24.12.2026 beide zusammen (:func:`einbauten_zusammenlegen`, je nach laufender Fassung).
#: Ausserdem merkt sich ``sm_scan.c`` ein gescheitertes Backport-Overlay nicht mehr (der naechste Start versucht es neu).
#: Seit dem 23.12.2026 lag 1.7beta13 bei; Diff 1.7beta12 bis 1.7beta13 gelesen: ``sm_fakelib.c``, ``sm_scan.c``,
#: ``sm_pkg_backport.c``, ``config.ini.example`` und ``docs/`` unveraendert, neu nur ShellCore-Adressen (Firmware 14.00
#: bis 14.42, DevKits) und Uebersetzungen. Seit dem 09.11.2026 lag 1.7beta12 bei; Diff 1.7beta11 bis 1.7beta12 gelesen: ``resolve_game_fakelib_source_for_path``
#: und ``resolve_backport_path_for_title`` unveraendert, in ``sm_fakelib.c`` nur die Konfiguration als Parameter und das
#: Aufraeumen jeder Sandbox-Schicht bei entferntem Datentraeger; neu ist das Format der config.ini (Abschnitte plus
#: profiles.ini, siehe ``shadowmount_config``). Davor galt:
#: die Fassung, die dem Programm beiliegt, ist seit dem 30.10.2026 1.7beta11 -
#: am Diff 1.7beta10 bis 1.7beta11 nachgesehen (``sm_fakelib.c``, ``sm_pkg_backport.c``,
#: ``sm_path_utils.c`` bekommen je eine Hilfsfunktion fuer den USB-Auswerfen-Schutz;
#: ``sm_scan.c`` benennt ``directory_has_param_json`` in ``directory_has_game_param``
#: um (intern); ``config.ini.example`` enthaelt keine neuen Schluessel): Reihenfolge unveraendert
#: (``backport_source`` kam nur als Kennzeichen dazu). Neu: der Backport-Ordner
#: darf einen Zusatz hinter der Title-ID tragen, siehe ``backport_ordner_waehlen``.
#:
#: Seit 28.09.2026 aus ``shadowmount_generation`` statt als eigene Zeile:
#: Anzeige und Warnungen beim Einbau lesen dieselbe Regel und koennen nicht
#: mehr auseinanderlaufen - bis dahin zeigte die Bibliothek schon 1.7, die
#: Warnungen noch alpha8.
FAKELIB_REIHENFOLGE: tuple[str, ...] = tuple(
    _smgen.GENERATIONEN[_smgen.NEU]["spiel_ordner"])

#: Stand der Regel in :func:`einbauten_bewerten`. Der Bildspeicher merkt sich
#: Ergebnisse je Abbild; aendert sich die Regel, gelten gemerkte Ergebnisse
#: mit einer anderen Nummer nicht mehr. 2: seit 27.09.2026 mit
#: ``ampr_verdeckt``. 3: seit 17.11.2026 mit ``packverfahren`` (LZ4 oder zstd). 4: seit 18.11.2026 ist ``packverfahren``
#: bei einer fremden ``.pak`` ohne AMPR-Namen leer (vorher "lz4"). 5: seit 24.12.2026 mit ``fakelib`` (die Marken dieses
#: Ordners fuer sich, auch wenn ein ``fakelib2`` daneben liegt). Aendert sich
#: ``FAKELIB_REIHENFOLGE``, muss die Nummer mit - ``test_einbau_warnungen`` haelt beide zusammen fest.
#: 6: seit 30.12.2026 ist eine fremde ``.pak`` in der Wurzel gar keine Asset-Schicht mehr (vorher zaehlte sie, ohne Verfahren).
EINBAU_REGEL = 6

#: Womit die Wurzeldateien eines zstd-Packs beginnen (``ampr_zstd.index``, ``ampr_zstd-000.pak``) und die eines LZ4-Packs
#: (``ampr_assets.index``, ``ampr_assets-000.pak``). Ein Band mit anderem AMPR-Namen traegt kein Verfahren; eine ``.pak`` ohne
#: AMPR-Namen gehoert dem Spiel. Ein Test haelt beide Namen gleich dem Packmodul.
ZSTD_PACK_PRAEFIX = "ampr_zstd"
LZ4_PACK_PRAEFIX = "ampr_assets"

#: Die Marken der Einbauten dieses Programms (siehe ``_fruehere_einbauten``).
AMPR_DATEI = "libSceAmpr.sprx"
PLAYGO_DATEI = "libScePlayGo.sprx"
#: BACKPORT legt die Bibliotheken je Firmware in ``fakelib/fw<NN>`` ab.
BACKPORT_ORDNER = re.compile(r"fw\d+", re.IGNORECASE)
#: Der Ordner neben den Spielen, den ShadowMount+ ab 1.7beta2 ueber das
#: Spiel legt - auch ueber installierte Pakete: ``<Suchpfad>/backports/<ID>``.
BACKPORTS_ORDNER = "backports"
#: Die Title-ID am Anfang eines Ordnernamens in ``backports`` (Zusatz erlaubt).
_TITEL_ID_ANFANG = re.compile(r"([A-Za-z]{4}\d{5})")

#: Huellen vor der Spielwurzel, wie sie manche Abbilder tragen
#: (``app0/fakelib/...`` - diese Form kannte schon die fruehere AMPR-Regel
#: der Infobox, bis 27.09.2026 ``_ist_aktive_ampr_bibliothek``).
_HUELLEN: tuple[str, ...] = ("app0", "uroot")


def _relativ(pfad: str) -> str:
    """Relativer Pfad mit Schraegstrich, ohne fuehrendes ``./``, ``/`` oder Huelle."""
    teil = str(pfad or "").replace("\\", "/").strip()
    while teil.startswith("./"):
        teil = teil[2:]
    teil = teil.strip("/")
    kopf, _, rest = teil.partition("/")
    if rest and kopf.lower() in _HUELLEN:
        teil = rest
    return teil


def einbauten_bewerten(dateien: Iterable[str], *, ordner: Iterable[str] = (),
                       assetpack_datei: Callable[[str], bool] | None = None
                       ) -> dict[str, Any]:
    """Welche Einbauten ein Spiel traegt - aus den Pfaden seiner Dateien.

    Gleich fuer Dump-Ordner, Abbilder und die Konsole: Die Aufrufer liefern
    nur Pfade, relativ zur Spielwurzel. Gross- und Kleinschreibung zaehlt
    nicht (exFAT unterscheidet sie auch nicht).

    Args:
        dateien: Dateipfade, etwa ``fakelib/libSceAmpr.sprx``. Ein Ordner
            zaehlt als vorhanden, sobald eine Datei darin liegt.
        ordner: Ordnerpfade, die ohne Datei bekannt sind (FTP-Listen).
        assetpack_datei: ``(name) -> bool`` - gehoert eine Datei in der
            Wurzel zur gepackten Asset-Schicht? (``_ist_ampr_asset_datei``;
            dieselbe Regel wie beim Einbau.)

    Returns:
        ``{"ordner", "verdeckt", "ampr", "playgo", "backport", "assetpack",
        "packverfahren", "ampr_verdeckt", "fakelib", "regel"}``: der Bibliotheksordner,
        der nach :data:`FAKELIB_REIHENFOLGE` gilt (``""`` ohne), ob er einen
        zweiten verdeckt, die Marken darin, die BACKPORT-Firmwareordner
        (sortiert), ob ein Asset-Pack da ist und womit es gepackt ist
        (``"lz4"``, ``"zstd"``, ohne Pack ``""``; ein Spiel mit beiden gilt
        als zstd), ob ein AMPR EMU nur im **verdeckten** Ordner liegt (dort
        wirkt er nicht), die Marken des Ordners ``fakelib`` fuer sich
        (``None`` ohne ihn, siehe :func:`einbauten_zusammenlegen`) und
        :data:`EINBAU_REGEL`.
    """
    inhalt: dict[str, set[str]] = {name: set() for name in FAKELIB_REIHENFOLGE}
    unterordner: dict[str, set[str]] = {name: set() for name in FAKELIB_REIHENFOLGE}
    vorhanden: set[str] = set()
    assetpack = False
    zstd = False
    lz4 = False

    def _merken(teile: list[str], ist_datei: bool) -> None:
        if not teile or teile[0] not in inhalt:
            return
        wurzel = teile[0]
        vorhanden.add(wurzel)
        if len(teile) == 2 and ist_datei:
            inhalt[wurzel].add(teile[1])
        elif len(teile) >= 2 and (len(teile) > 2 or not ist_datei):
            unterordner[wurzel].add(teile[1])

    for datei in dateien:
        rel = _relativ(datei).lower()
        if not rel:
            continue
        if assetpack_datei is not None and "/" not in rel and assetpack_datei(rel):
            assetpack = True
            zstd = zstd or rel.startswith(ZSTD_PACK_PRAEFIX)
            lz4 = lz4 or rel.startswith(LZ4_PACK_PRAEFIX)
        _merken(rel.split("/"), True)
    for eintrag in ordner:
        rel = _relativ(eintrag).lower()
        if rel:
            _merken(rel.split("/"), False)

    def _marken(name: str) -> dict[str, Any]:
        marken = inhalt.get(name, set())
        return {
            "ampr": AMPR_DATEI.lower() in marken,
            "playgo": PLAYGO_DATEI.lower() in marken,
            # Zwei Schreibweisen: ein Ordner ``fw10`` (BackPork Kitchen) und die leere Markierungsdatei ``FW4`` in
            # fakelib selbst - so legt dieses Programm seinen Satz ab (``ps5_backport.fakelib_dateien``). Bis zum
            # 29.10.2026 kannte die Bibliothek nur die Ordnerform; ein hier gebauter Backport blieb ohne Marke.
            "backport": sorted((n for n in unterordner.get(name, set()) | marken
                                if BACKPORT_ORDNER.fullmatch(n)),
                               key=lambda n: (len(n), n)),
        }

    gilt = next((name for name in FAKELIB_REIHENFOLGE if name in vorhanden), "")
    geltend = _marken(gilt)
    ampr = geltend["ampr"]
    return {
        "ordner": gilt,
        "verdeckt": len(vorhanden) > 1,
        **geltend,
        "assetpack": assetpack,
        "packverfahren": ("zstd" if zstd else ("lz4" if lz4 else "")) if assetpack else "",
        "ampr_verdeckt": not ampr and any(
            AMPR_DATEI.lower() in inhalt[name] for name in vorhanden if name != gilt),
        "fakelib": _marken(_smgen.FAKELIB) if _smgen.FAKELIB in vorhanden else None,
        "regel": EINBAU_REGEL,
    }


def einbauten_zusammenlegen(backport: dict[str, Any], spiel: dict[str, Any] | None) -> dict[str, Any]:
    """Backport-Ordner und Spiel zusammen - so lesen sie ShadowMount+ ab 1.7beta14a und Kraken Mount ab 0.6.3.

    Nur ``fakelib`` und ``fakelib`` zaehlen zusammen: Ein ``fakelib2`` im Backport-Ordner bleibt allein, und ein
    ``fakelib2`` im Spiel liest keiner von beiden, sobald der Backport-Ordner ein ``fakelib`` hat. Bei der Zielfirmware
    geht der Backport-Ordner vor (gleicher Dateiname: seine Datei gewinnt); nennt er keine, gilt die des Spiels.

    Args:
        backport: :func:`einbauten_bewerten` des Backport-Ordners.
        spiel: Dasselbe fuer das Spiel - ``None``, wenn niemand hineinsehen kann (Abbild oder Paket auf der Konsole,
            unlesbarer Ordner).

    Returns:
        Eine Kopie von ``backport``; dazu ``"mit_spiel": True``, wenn ein ``fakelib`` des Spiels eingerechnet ist, oder
        ``"spiel_offen": True``, wenn offen bleibt, ob das Spiel eines hat.
    """
    ergebnis = dict(backport)
    if ergebnis.get("ordner") != _smgen.FAKELIB:
        return ergebnis
    if spiel is None:
        ergebnis["spiel_offen"] = True
        return ergebnis
    dazu = spiel.get("fakelib")
    if not dazu:
        return ergebnis
    ergebnis["mit_spiel"] = True
    for merkmal in ("ampr", "playgo"):
        ergebnis[merkmal] = bool(ergebnis.get(merkmal) or dazu.get(merkmal))
    ergebnis["backport"] = list(ergebnis.get("backport") or dazu.get("backport") or ())
    return ergebnis


def einbauten_auf_konsole(ftp: Any, pfad: str, *,
                          auflisten: Callable[[Any, str], dict[str, list]],
                          assetpack_datei: Callable[[str], bool] | None = None
                          ) -> dict[str, Any] | None:
    """:func:`einbauten_bewerten` fuer einen Ordner auf der Konsole.

    Hoechstens drei Auflistungen: die Wurzel (welche Bibliotheksordner, liegt
    das Asset-Pack-Verzeichnis dort) und die Bibliotheksordner selbst. Nur
    Verzeichnislisten - keine Datei wird uebertragen, also kann auch keine
    Uebertragung abbrechen (siehe ``konsole_ftp``: ein abgebrochener RETR
    legt ftpsrv lahm).

    Returns:
        Das Ergebnis, oder ``None``, wenn die Wurzel oder ein Bibliotheksordner nicht lesbar ist - leer heisst nicht "keine
        Einbauten". Bis zum 28.11.2026 zaehlte ein unlesbarer ``fakelib`` als leerer, und die Zeile zeigte "keine Einbauten"
        statt "nicht ermittelbar" (Gesamtpruefung).
    """
    def _namen(eintraege: list[Any]) -> list[str]:
        return [str(e[0] if isinstance(e, (tuple, list)) else e) for e in eintraege]

    try:
        wurzel = auflisten(ftp, pfad)
    except Exception as exc:  # noqa: BLE001
        log.debug("Einbauten: %s auf der Konsole nicht lesbar (%s)", pfad, exc)
        return None
    dateien = _namen(wurzel.get("files", []))
    ordner: list[str] = []
    for name in wurzel.get("dirs", []):
        if str(name).lower() not in FAKELIB_REIHENFOLGE:
            continue
        ordner.append(str(name))
        try:
            inhalt = auflisten(ftp, "%s/%s" % (pfad.rstrip("/"), name))
        except Exception as exc:  # noqa: BLE001
            log.debug("Einbauten: %s/%s nicht lesbar (%s)", pfad, name, exc)
            return None
        dateien.extend("%s/%s" % (name, d) for d in _namen(inhalt.get("files", [])))
        ordner.extend("%s/%s" % (name, d) for d in inhalt.get("dirs", []))
    return einbauten_bewerten(dateien, ordner=ordner, assetpack_datei=assetpack_datei)


def backports_auf_konsole(ftp: Any, scanpfade: Iterable[str], *,
                          ist_ordner: Callable[[Any, str], bool],
                          auflisten: Callable[[Any, str], dict[str, list]]
                          ) -> dict[str, list[str]]:
    """Welche Title-IDs einen ``backports``-Ordner haben - und wo.

    ShadowMount+ legt ab 1.7beta2 ``<Suchpfad>/backports/<ID>`` ueber das
    Spiel mit dieser Kennung, auch ueber ein installiertes Paket. Liefern
    mehrere Suchpfade dieselbe Kennung, gewinnt der des Spiels, sonst die
    Reihenfolge der Suchpfade - deshalb je Kennung alle Fundorte in dieser
    Reihenfolge.

    Returns:
        ``{"PPSA01234": ["/data/homebrew/backports/PPSA01234", ...]}``.
    """
    funde: dict[str, list[str]] = {}
    for ort in dict.fromkeys(str(p).rstrip("/") for p in scanpfade):
        wurzel = "%s/%s" % (ort, BACKPORTS_ORDNER)
        try:
            if not ist_ordner(ftp, wurzel):
                continue
            inhalt = auflisten(ftp, wurzel)
        except Exception as exc:  # noqa: BLE001
            log.debug("Einbauten: %s nicht lesbar (%s)", wurzel, exc)
            continue
        namen = [str(n) for n in inhalt.get("dirs", [])]
        # Ab 1.7beta6 darf ein Zusatz hinter der Title-ID stehen; je Suchpfad
        # gilt nur der Ordner, den ShadowMount+ waehlt.
        kennungen = dict.fromkeys(
            m.group(1).upper() for m in (_TITEL_ID_ANFANG.match(n.strip()) for n in namen) if m)
        for kennung in kennungen:
            name = _smgen.backport_ordner_waehlen(kennung, namen)
            if not name:
                # Ordner in anderer Schreibung (frueher gross geschrieben gelesen)
                name = next((n for n in namen if n.strip().upper() == kennung), "")
            if name:
                funde.setdefault(kennung, []).append("%s/%s" % (wurzel, name))
    return funde


def backport_ordner_auf_rechner(wurzeln: Iterable[str], kennung: str) -> str:
    """Der ``backports/<ID>``-Ordner eines Titels auf dem Rechner - oder ``""``.

    Wie auf der Konsole (:func:`backports_auf_konsole`): je Suchpfad gilt der Ordner, den ShadowMount+ waehlt
    (``backport_ordner_waehlen``); der erste Suchpfad der Reihe mit Treffer gewinnt. Gedacht fuer den Ordner, den
    das Fenster BACKPORT mit "Nur Backport-Ordner erstellen" anlegt, wenn er neben den Spielen liegt.
    """
    kennung = str(kennung or "").strip()
    if not kennung:
        return ""
    for ort in dict.fromkeys(os.path.normpath(str(w)) for w in wurzeln if w):
        basis = os.path.join(ort, BACKPORTS_ORDNER)
        try:
            with os.scandir(basis) as eintraege:
                namen = [e.name for e in eintraege if e.is_dir()]
        except OSError:
            continue
        name = _smgen.backport_ordner_waehlen(kennung, namen)
        if name:
            return os.path.join(basis, name)
    return ""


# ---------------------------------------------------------------------------
# Der Bildspeicher
# ---------------------------------------------------------------------------

class Bildspeicher:
    """Hält einmal geöffnete Titelbilder auf der Platte fest.

    **Warum das sein muss:** Ein Titelbild aus einer ``.ffpfsc`` zu holen
    heißt, den Container zu öffnen. Bei fünfzig Titeln dauert das Minuten -
    und ohne Speicher beim nächsten Öffnen der Bibliothek wieder. Der
    vorhandene ``_preview_cache`` des Hauptfensters liegt nur im
    Arbeitsspeicher und ist mit dem Programm weg.

    Der Schlüssel ist Pfad **plus** Änderungszeit und Größe: Wird eine Datei
    ersetzt, gilt das alte Bild nicht mehr. Ein Schlüssel allein aus dem Pfad
    hätte nach jedem Neubau das Bild des Vorgängers gezeigt.
    """

    #: Ältere Einträge werden beim Aufräumen weggeworfen.
    MAX_ALTER_TAGE: int = 90

    def __init__(self, ordner: str) -> None:
        self._ordner = ordner
        self._verzeichnis = os.path.join(ordner, "index.json")
        self._index: dict[str, dict[str, Any]] = {}
        self._geladen = False
        #: Stand der ``index.json``, wie dieses Fenster sie zuletzt las oder schrieb - ist er anders, schrieb ein zweites Fenster.
        self._stand: "tuple[int, int] | None" = None
        #: Hier entfernte Schluessel: Sie kommen aus der Datei eines anderen Fensters nicht zurueck.
        self._entfernt: set[str] = set()
        self._aufgeschoben = False
        self._aufgeschoben_schmutzig = False
        # Die Bildlader der Bibliothek laufen in Faeden. Bis v1.9.24 schrieben
        # zeitweise zwei zugleich (Rechner und Konsole) ohne Sperre in dasselbe
        # Verzeichnis und ueber dieselbe .tmp-Datei.
        self._sperre = threading.RLock()

    # -- innen ---------------------------------------------------------
    def _laden(self) -> None:
        if self._geladen:
            return
        self._geladen = True
        self._index = self._datei_lesen()

    def _datei_stand(self) -> "tuple[int, int] | None":
        try:
            zustand = os.stat(self._verzeichnis)
        except OSError:
            return None
        return (int(zustand.st_mtime_ns), int(zustand.st_size))

    def _datei_lesen(self) -> dict[str, dict[str, Any]]:
        self._stand = self._datei_stand()
        try:
            with io.open(self._verzeichnis, encoding="utf-8") as f:
                daten = json.load(f)
        except (OSError, ValueError) as exc:
            log.debug("Bildspeicher: Verzeichnis nicht lesbar (%s)", exc)
            return {}
        return {k: v for k, v in daten.items() if isinstance(v, dict)} if isinstance(daten, dict) else {}

    def _schreiben(self) -> None:
        if self._aufgeschoben:
            self._aufgeschoben_schmutzig = True
            return
        # Ein zweites Programmfenster hat inzwischen geschrieben: seine Eintraege uebernehmen. Bis zum 30.12.2026 schrieb jedes
        # Fenster nur seinen eigenen Stand, und die Titel des anderen wurden beim naechsten Mal neu eingelesen (Gesamtpruefung).
        if self._datei_stand() != self._stand:
            for schluessel, eintrag in self._datei_lesen().items():
                if schluessel not in self._entfernt:
                    self._index.setdefault(schluessel, eintrag)
        zwischen = "%s.%d.tmp" % (self._verzeichnis, os.getpid())
        try:
            os.makedirs(self._ordner, exist_ok=True)
            with io.open(zwischen, "w", encoding="utf-8") as f:
                # ``ensure_ascii``: Ein halbes Emoji im Titel laesst sich als UTF-8 nicht schreiben. Der Fehler flog bis zum
                # 22.12.2026 bis in den Suchlauf - die Liste blieb leer, bei jedem Aufruf neu (Gesamtpruefung).
                json.dump(self._index, f, ensure_ascii=True)
            os.replace(zwischen, self._verzeichnis)
            self._stand = self._datei_stand()
        except (OSError, ValueError) as exc:
            log.debug("Bildspeicher: Verzeichnis nicht schreibbar (%s)", exc)
            # Ein zweites Fenster las die Datei gerade: Die Zwischendatei traegt die Prozessnummer, niemand sonst raeumt sie weg.
            try:
                os.remove(zwischen)
            except OSError:
                pass

    def puffern(self, an: bool = True) -> None:
        """Schaltet den Schreib-Puffer ein oder aus.

        Beim Ausschalten wird einmal geschrieben, falls sich der Index
        geaendert hat. Damit reicht bei einem Suchlauf ueber N Spiele ein
        einziger Schreibvorgang statt N einzelner JSON-Uebertraege.
        """
        with self._sperre:
            self._aufgeschoben = an
            if not an and self._aufgeschoben_schmutzig:
                self._aufgeschoben_schmutzig = False
                self._schreiben()

    @staticmethod
    def schluessel(pfad: str) -> str:
        """Pfad **und** Stand der Datei - sonst zeigt der Speicher Altes.

        Ein Container, der neu gebaut wurde, liegt unter demselben Pfad. Ohne
        Änderungszeit und Größe im Schlüssel bekäme er das Titelbild seines
        Vorgängers.
        """
        try:
            zustand = os.stat(pfad)
            marke = "%d:%d" % (int(zustand.st_mtime), int(zustand.st_size))
        except OSError:
            marke = "?"
        roh = "%s|%s" % (os.path.abspath(pfad), marke)
        return hashlib.sha1(roh.encode("utf-8", "replace")).hexdigest()

    # -- außen ---------------------------------------------------------
    def lesen(self, pfad: str) -> str:
        """Liefert den Dateipfad des gespeicherten Bildes, oder ""."""
        with self._sperre:
            self._laden()
            eintrag = self._index.get(self.schluessel(pfad))
            if not eintrag:
                return ""
            bild = os.path.join(self._ordner, str(eintrag.get("datei", "")))
            if not os.path.isfile(bild):
                return ""
            return bild

    def kennt_ohne_bild(self, pfad: str) -> bool:
        """True, wenn schon nachgesehen wurde und es kein Bild gab.

        Ohne diese Auskunft öffnet die Bibliothek bei jedem Aufschlagen
        wieder jeden Container, der gar kein Titelbild trägt - und das sind
        die teuersten Fälle, weil dabei alles durchsucht wird.

        Gefragt wird nach dem **Feld** ``datei``: Seit dem 25.09.2026 kann
        ein Eintrag auch nur Angaben tragen (:meth:`angaben_schreiben`), und
        der hat gar nicht nach einem Bild gesucht.
        """
        with self._sperre:
            self._laden()
            eintrag = self._index.get(self.schluessel(pfad))
            return bool(eintrag) and "datei" in eintrag and not eintrag["datei"]

    def schreiben(self, pfad: str, bilddaten: bytes | None,
                  endung: str = "png") -> str:
        """Legt ein Titelbild ab. ``None`` merkt sich "hat keines"."""
        with self._sperre:
            self._laden()
            kennung = self.schluessel(pfad)
            # Was schon zum Eintrag gehoert (die Angaben), bleibt stehen.
            vorher = dict(self._index.get(kennung) or {})
            if bilddaten is None:
                vorher.update(datei="", zeit=time.time())
                self._index[kennung] = vorher
                self._schreiben()
                return ""
            name = "%s.%s" % (kennung, endung.lstrip("."))
            ziel = os.path.join(self._ordner, name)
            try:
                os.makedirs(self._ordner, exist_ok=True)
                with io.open(ziel, "wb") as f:
                    f.write(bilddaten)
            except OSError as exc:
                log.debug("Bildspeicher: %s nicht schreibbar (%s)", ziel, exc)
                return ""
            vorher.update(datei=name, zeit=time.time())
            self._index[kennung] = vorher
            self._schreiben()
            return ziel

    def angaben_lesen(self, pfad: str) -> dict[str, Any]:
        """Die gemerkten erweiterten Angaben zu einer Datei, oder ``{}``.

        Mindest-Firmware, SDK, Kategorie und Content-ID liegen im Abbild;
        bei einer ``.ffpfsc`` heisst sie lesen, den Container zu oeffnen.
        Gemerkt werden sie unter demselben Schluessel wie das Titelbild -
        wird die Datei ersetzt, gelten sie nicht mehr.
        """
        with self._sperre:
            self._laden()
            eintrag = self._index.get(self.schluessel(pfad)) or {}
            angaben = eintrag.get("angaben")
            return dict(angaben) if isinstance(angaben, dict) else {}

    def angaben_schreiben(self, pfad: str, angaben: dict[str, Any]) -> None:
        """Merkt die erweiterten Angaben zu einer Datei."""
        with self._sperre:
            self._laden()
            kennung = self.schluessel(pfad)
            eintrag = dict(self._index.get(kennung) or {})
            eintrag["angaben"] = {str(k): str(v) for k, v in dict(angaben).items()}
            eintrag.setdefault("zeit", time.time())
            self._index[kennung] = eintrag
            self._schreiben()

    #: Fassung der gemerkten Suchlauf-Angaben. Ändert sich, welche Felder der Suchlauf liest, hier hochzählen:
    #: Ältere Einträge gelten dann als nicht vorhanden und werden neu gelesen.
    SCAN_FASSUNG: int = 1

    def scan_lesen(self, pfad: str) -> dict[str, str] | None:
        """Die Angaben, die der Suchlauf zu dieser Datei schon einmal gelesen hat, oder ``None``.

        Ein Abbild oder Paket zu öffnen kostet auf einer kalten Platte Sekunden (an einer 8,7-GB-``.ffpfsc`` auf
        ``D:`` am 03.10.2026 gemessen: 11 s beim ersten Mal, 0,02 s danach), und der Suchlauf tat es bei jedem
        Lauf neu. Der Schlüssel ist wie beim Bild Pfad, Änderungszeit und Größe: Ein ersetztes Abbild wird
        neu gelesen. **Nur für Dateien** - bei einem Dump-Ordner sagt die Änderungszeit des Ordners nichts über
        die ``param.json`` darin, und das Lesen dort ist ohnehin billig.
        """
        with self._sperre:
            self._laden()
            scan = (self._index.get(self.schluessel(pfad)) or {}).get("scan")
            if not isinstance(scan, dict) or scan.get("fassung") != self.SCAN_FASSUNG:
                return None
            angaben = scan.get("angaben")
            return dict(angaben) if isinstance(angaben, dict) and angaben else None

    def scan_schreiben(self, pfad: str, angaben: dict[str, Any]) -> None:
        """Merkt die Angaben des Suchlaufs zu einer Datei (siehe :meth:`scan_lesen`)."""
        with self._sperre:
            self._laden()
            kennung = self.schluessel(pfad)
            eintrag = dict(self._index.get(kennung) or {})
            eintrag["scan"] = {"fassung": self.SCAN_FASSUNG,
                               "angaben": {str(k): str(v) for k, v in dict(angaben).items()}}
            eintrag.setdefault("zeit", time.time())
            self._index[kennung] = eintrag
            self._schreiben()

    def einbauten_lesen(self, pfad: str) -> dict[str, Any] | None:
        """Die gemerkten Einbauten eines Abbilds (:func:`einbauten_bewerten`), oder ``None``.

        Ein eigenes Feld, nicht Teil der Angaben: ``_bibliothek_erweiterte_angaben``
        haelt jeden nicht leeren Angaben-Eintrag fuer "schon gelesen" - Einbauten
        dort hineinzulegen, haette die Firmware-Abfrage uebersprungen.
        """
        with self._sperre:
            self._laden()
            eintrag = self._index.get(self.schluessel(pfad)) or {}
            gemerkt = eintrag.get("einbauten")
            return dict(gemerkt) if isinstance(gemerkt, dict) else None

    def einbauten_schreiben(self, pfad: str, ergebnis: dict[str, Any]) -> None:
        """Merkt die Einbauten eines Abbilds - unter dem Schluessel der Datei.

        Wird das Abbild ersetzt, aendern sich Groesse oder Zeit und damit der
        Schluessel: Ein Neubau mit anderen Kaestchen zeigt dann nicht die
        Einbauten seines Vorgaengers.
        """
        with self._sperre:
            self._laden()
            kennung = self.schluessel(pfad)
            eintrag = dict(self._index.get(kennung) or {})
            eintrag["einbauten"] = json.loads(json.dumps(dict(ergebnis)))
            eintrag.setdefault("zeit", time.time())
            self._index[kennung] = eintrag
            self._schreiben()

    def umziehen(self, alter_schluessel: str, neuer_pfad: str) -> bool:
        """Nach dem Umbenennen: Bild und Angaben gehoeren zum neuen Namen.

        Der Schluessel haengt am Pfad. Ohne Umzug oeffnete die Bibliothek
        nach dem Umbenennen jeden Container noch einmal, nur um dasselbe
        Titelbild wieder zu holen. Den alten Schluessel muss der Aufrufer
        **vor** dem Umbenennen bilden - danach gibt es die Datei unter dem
        alten Namen nicht mehr, und :meth:`schluessel` kaeme auf etwas
        anderes.
        """
        with self._sperre:
            self._laden()
            eintrag = self._index.pop(alter_schluessel, None)
            if eintrag is None:
                return False
            self._entfernt.add(alter_schluessel)
            self._index[self.schluessel(neuer_pfad)] = eintrag
            self._schreiben()
            return True

    def aufraeumen(self) -> int:
        """Wirft weg, was lange niemand gebraucht hat. Liefert die Anzahl."""
        with self._sperre:
            self._laden()
            grenze = time.time() - self.MAX_ALTER_TAGE * 86400
            weg = [k for k, v in self._index.items()
                   if float(v.get("zeit", 0) or 0) < grenze]
            for k in weg:
                datei = str(self._index[k].get("datei", ""))
                if datei:
                    try:
                        os.remove(os.path.join(self._ordner, datei))
                    except OSError:
                        pass
                del self._index[k]
                self._entfernt.add(k)
            if weg:
                self._schreiben()
            return len(weg)
