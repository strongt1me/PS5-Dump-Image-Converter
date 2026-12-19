# -*- coding: utf-8 -*-
"""Gibt es auf GitHub eine neuere Fassung dieses Programms? Wenn ja: die passende Datei laden und gegen GitHub pruefen.

Nutzerwunsch 05.12.2026: "eine Info anzeigen lassen, wenn es eine neuere Version auf github bei den releases gegeben hat und diese
Version, nach einer Bestaetigung, zum Downloaden anbieten". Mit dem Nutzer entschieden: gemeint sind die Freigaben dieses Programms
(:data:`PROJEKT`), gefragt wird bei jedem Programmstart (in den Einstellungen abschaltbar), geladen erst nach "Ja".

**Bei jedem Start, ohne Tagesgrenze** (seit 19.12.2026). Bis v2.0.7 hiess "einmal am Tag" 24 Stunden seit der letzten Antwort, in
v2.0.8 "erster Start des Kalendertags". Beides liess dieselbe Luecke: Eine Freigabe, die nach der letzten Suche erschien, meldete
der Start erst am naechsten Tag (v2.0.7: bis zu zwei Tage spaeter), der Knopf in den Einstellungen dagegen sofort - zwei
Anwendermeldungen (12.12. und 19.12.2026: "v2.0.7 hat v2.0.8 nicht automatisch gefunden, ueber Manuell suchen schon"). Gemessen am
19.12.2026: letzte Suche vor 13 Stunden -> v2.0.7 fragt nicht; letzte Suche am selben Tag vor 2 Stunden -> v2.0.8 fragt nicht.
Eine Anfrage je Start ist wenig (GitHub erlaubt ohne Anmeldung 60 je Stunde und Anschluss); eine Zeit merkt sich das Programm
dafuer nicht mehr.

Rein: keine Oberflaeche, keine Sprachtexte und nie von selbst ins Netz - die Antwort von GitHub kommt als Text herein, das Laden bekommt
seine Netzfunktion uebergeben (wie :mod:`ampr_updates`). Das laufende Programm wird nie ersetzt: Die Datei kommt unter ihrem eigenen
Namen (mit der Fassung darin) in den Download-Ordner, erst als ``.part``, und erst nach bestandener Pruefung (Groesse und SHA-256 laut
GitHub) unter ihren Namen.
"""
from __future__ import annotations

import hashlib
import json
import os
import platform
import re
import sys
from dataclasses import dataclass
from typing import Callable

#: Das Repository dieses Programms (oeffentlich, Freigaben mit vier Anhaengen: Windows, Linux, macOS arm64 und x86_64).
PROJEKT = "strongt1me/PS5-Dump-Image-Converter"
#: Die neueste Freigabe (GitHub laesst Entwuerfe und Vorabfassungen hier aus).
ADRESSE = "https://api.github.com/repos/%s/releases/latest" % PROJEKT
#: Nur Anhaenge dieses Repositorys werden geladen - eine verbogene Antwort kann nicht auf einen fremden Server zeigen.
ANHANG_ANFANG = "https://github.com/%s/releases/download/" % PROJEKT

#: Einstellungen: die Suche beim Start (ab Werk an) und die Fassung, bei der der Anwender "Nein" gesagt hat - bei ihr fragt die
#: Suche beim Start nicht noch einmal (der Knopf in den Einstellungen schon). Aeltere Fassungen schrieben dazu
#: ``programm_update_zuletzt`` (Zeit der letzten Antwort); der Wert wird nicht mehr gelesen und nicht mehr geschrieben.
EINSTELLUNG = "programm_update_pruefen"
VORGABE = True
ABGELEHNT = "programm_update_abgelehnt"
#: Die Fassung, zu der beim Start schon einmal gefragt wurde, ob der Ordner mit der bereits geladenen Datei aufgehen soll -
#: danach fragt nur noch der Knopf in den Einstellungen (Gesamtpruefung 08.12.2026: sonst jeden Tag dieselbe Frage).
SCHON_DA_GEFRAGT = "programm_update_schon_da_gefragt"

#: Die Endung des Anhangs je System (so heissen die Anhaenge seit v2.0.0: ``PS5_Dump_Image_Converter_v2.0.5.exe``,
#: ``..._v2.0.5_linux_x86_64``, ``..._v2.0.5_macos_arm64.dmg``, ``..._v2.0.5_macos_x86_64.dmg``).
ENDUNGEN = {
    "windows": ".exe",
    "linux_x86_64": "_linux_x86_64",
    "macos_arm64": "_macos_arm64.dmg",
    "macos_x86_64": "_macos_x86_64.dmg",
}
NAME_ANFANG = "PS5_Dump_Image_Converter_"

#: Groesser darf ein Anhang nicht sein (Schutz vor einer kaputten Angabe; v2.0.5: 343 bis 358 MiB).
GROESSE_GRENZE = 4 << 30
#: So viel wird je Lesen geholt.
BLOCK = 1 << 20

#: Hoechstens 18 Ziffern je Zahl (wie ``ampr_updates._FASSUNG``): ``int`` wirft bei sehr langen Ziffernfolgen ``ValueError``.
_FASSUNG = re.compile(r"(?<![0-9])([0-9]{1,18}(?:\.[0-9]{1,18})+)(?![0-9])")
_DIGEST = re.compile(r"^sha256:([0-9a-f]{64})$")
_NAME = re.compile(r"^[A-Za-z0-9._-]{1,200}$")


class LadeFehler(Exception):
    """Die Datei kam nicht vollstaendig oder nicht unversehrt an (der Text nennt den Grund).

    ``art`` und ``werte`` gibt es fuer die Oberflaeche: Sie zeigt den Grund in ihrer Sprache (der Text hier ist nur fuer das
    Protokoll). Arten: :data:`ARTEN`.
    """

    def __init__(self, art: str, text: str, **werte) -> None:
        super().__init__(text)
        self.art = art
        self.werte = werte


#: Alle Arten von :class:`LadeFehler` - die Oberflaeche braucht fuer jede einen Text.
ARTEN = ("adresse", "ohne_summe", "zu_gross", "laufend", "zu_viel", "unvollstaendig", "summe")


class Abgebrochen(Exception):
    """Der Anwender hat das Laden abgebrochen."""


@dataclass(frozen=True)
class Anhang:
    name: str
    adresse: str
    groesse: int = 0
    #: SHA-256 laut GitHub (``digest`` des Anhangs), klein geschrieben; ``""``, wenn GitHub keinen nennt.
    sha256: str = ""


@dataclass(frozen=True)
class Freigabe:
    #: Die Marke der Freigabe, wie sie auf GitHub steht (``v2.0.6``).
    fassung: str
    titel: str = ""
    seite: str = ""
    #: Tag der Veroeffentlichung (``2026-12-04``), ``""`` ohne Angabe.
    datum: str = ""
    anhaenge: tuple = ()


def fassung_teile(text) -> "tuple[int, ...]":
    """``"v2.0.5"`` -> ``(2, 0, 5)``; ohne Fassung ``()``."""
    treffer = _FASSUNG.search(str(text or ""))
    return tuple(int(t) for t in treffer.group(1).split(".")) if treffer else ()


def ist_neuer(fassung: str, eigene: str) -> bool:
    """Ist ``fassung`` neuer als ``eigene``? Zahlenweise (``v2.0.10`` ist neuer als ``v2.0.9``); ohne lesbare Fassung: nein."""
    neu, alt = fassung_teile(fassung), fassung_teile(eigene)
    return bool(neu and alt and neu > alt)


def _anhang(roh) -> "Anhang | None":
    if not isinstance(roh, dict):
        return None
    name = str(roh.get("name") or "")
    adresse = str(roh.get("browser_download_url") or "")
    if not _NAME.match(name) or name in (".", "..") or not adresse.startswith(ANHANG_ANFANG):
        return None
    try:
        groesse = int(roh.get("size") or 0)
    except (TypeError, ValueError):
        groesse = 0
    digest = _DIGEST.match(str(roh.get("digest") or "").strip().lower())
    return Anhang(name=name, adresse=adresse, groesse=max(0, groesse), sha256=digest.group(1) if digest else "")


def freigabe_lesen(rohtext) -> "Freigabe | None":
    """Die Antwort von :data:`ADRESSE` als :class:`Freigabe`; ``None`` bei einem Entwurf, einer Vorabfassung oder unbrauchbarem Text."""
    try:
        daten = json.loads(rohtext.decode("utf-8", "replace") if isinstance(rohtext, (bytes, bytearray)) else str(rohtext))
    except (ValueError, RecursionError):
        # RecursionError: tief verschachteltes JSON (Gesamtpruefung 08.12.2026) - ebenso unbrauchbar wie kaputtes.
        return None
    if not isinstance(daten, dict) or daten.get("draft") or daten.get("prerelease"):
        return None
    fassung = str(daten.get("tag_name") or "").strip()
    if not fassung_teile(fassung):
        return None
    seite = str(daten.get("html_url") or "")
    if not seite.startswith("https://github.com/%s/" % PROJEKT):
        seite = "https://github.com/%s/releases" % PROJEKT
    # ``assets`` keine Liste (Zahl, Wahrheitswert, Objekt): keine Anhaenge statt TypeError (Gesamtpruefung 08.12.2026).
    roh_anhaenge = daten.get("assets")
    roh_anhaenge = roh_anhaenge if isinstance(roh_anhaenge, list) else []
    anhaenge = tuple(a for a in (_anhang(r) for r in roh_anhaenge) if a is not None)
    return Freigabe(fassung=fassung, titel=str(daten.get("name") or ""), seite=seite,
                    datum=str(daten.get("published_at") or "")[:10], anhaenge=anhaenge)


def plattform(system: "str | None" = None, maschine: "str | None" = None) -> str:
    """Der Schluessel aus :data:`ENDUNGEN` fuer dieses System, ``""`` wenn es fuer es keinen Anhang gibt (etwa Linux auf ARM)."""
    system = sys.platform if system is None else system
    maschine = (platform.machine() if maschine is None else maschine).strip().lower()
    if system.startswith("win"):
        return "windows"
    if system.startswith("linux"):
        return "linux_x86_64" if maschine in ("x86_64", "amd64") else ""
    if system == "darwin":
        if maschine in ("arm64", "aarch64"):
            return "macos_arm64"
        return "macos_x86_64" if maschine in ("x86_64", "amd64") else ""
    return ""


def anhang_fuer(freigabe: Freigabe, schluessel: str) -> "Anhang | None":
    """Der Anhang der Freigabe fuer ``schluessel`` (:func:`plattform`), sonst ``None``."""
    endung = ENDUNGEN.get(schluessel)
    if not endung:
        return None
    for anhang in freigabe.anhaenge:
        if anhang.name.startswith(NAME_ANFANG) and anhang.name.endswith(endung):
            return anhang
    return None


def download_ordner(heim: "str | None" = None) -> str:
    """Der Download-Ordner des Anwenders (``~/Downloads``), ohne ihn das Heimverzeichnis."""
    heim = os.path.expanduser("~") if heim is None else heim
    ordner = os.path.join(heim, "Downloads")
    return ordner if os.path.isdir(ordner) else heim


def zielpfad(ordner: str, anhang: Anhang) -> str:
    return os.path.join(ordner, os.path.basename(anhang.name))


def adresse_pruefen(adresse: str) -> str:
    """``adresse``, wenn sie auf einen Anhang dieses Repositorys zeigt (:data:`ANHANG_ANFANG`); sonst :class:`LadeFehler`."""
    if not str(adresse or "").startswith(ANHANG_ANFANG):
        raise LadeFehler("adresse", "Keine Adresse der eigenen Freigaben: %s" % adresse, adresse=str(adresse or ""))
    return str(adresse)


def datei_pruefen(pfad: str, anhang: Anhang) -> str:
    """``""``, wenn ``pfad`` genau der Anhang ist (Groesse und SHA-256 laut GitHub), sonst der Grund."""
    try:
        groesse = os.path.getsize(pfad)
    except OSError as exc:
        return str(exc)
    if anhang.groesse and groesse != anhang.groesse:
        return "Groesse %d statt %d Byte" % (groesse, anhang.groesse)
    if not anhang.sha256:
        return "GitHub nennt keine Pruefsumme"
    summe = hashlib.sha256()
    try:
        with open(pfad, "rb") as datei:
            for stueck in iter(lambda: datei.read(BLOCK), b""):
                summe.update(stueck)
    except OSError as exc:
        return str(exc)
    return "" if summe.hexdigest() == anhang.sha256 else "SHA-256 %s statt %s" % (summe.hexdigest(), anhang.sha256)


def laden(anhang: Anhang, ziel: str, oeffnen: Callable, *, fortschritt: "Callable[[int, int], None] | None" = None,
          abbruch: "Callable[[], bool] | None" = None, laufend: str = "") -> str:
    """Laedt ``anhang`` nach ``ziel`` - ueber ``ziel + ".part"``, geprueft gegen Groesse und SHA-256 laut GitHub.

    Args:
        oeffnen: ``oeffnen(adresse)`` gibt die Antwort zurueck (mit ``read(n)``, als Kontextmanager) - im Programm
            ``_programm_update_oeffnen``.
        fortschritt: ``(geladen, gesamt)`` nach jedem Block.
        abbruch: Wird vor jedem Block gefragt; ``True`` bricht ab (die Teildatei geht weg).
        laufend: Der Pfad des laufenden Programms - ``ziel`` darf nie er sein.

    Returns:
        ``ziel``.

    Raises:
        Abgebrochen: auf Wunsch des Anwenders.
        LadeFehler: ohne Pruefsumme, zu gross, unvollstaendig oder mit anderer Summe - eine Teildatei bleibt nie liegen.
        OSError: vom Netz oder beim Schreiben (die Teildatei geht auch dann weg).
    """
    if not anhang.sha256:
        raise LadeFehler("ohne_summe", "GitHub nennt fuer %s keine Pruefsumme" % anhang.name, name=anhang.name)
    if anhang.groesse > GROESSE_GRENZE:
        raise LadeFehler("zu_gross", "%s ist mit %d Byte zu gross" % (anhang.name, anhang.groesse),
                         name=anhang.name, groesse=anhang.groesse)
    if laufend and os.path.normcase(os.path.abspath(ziel)) == os.path.normcase(os.path.abspath(laufend)):
        raise LadeFehler("laufend", "Das laufende Programm wird nicht ueberschrieben: %s" % ziel, pfad=ziel)
    teil = ziel + ".part"
    summe = hashlib.sha256()
    geladen = 0
    try:
        with oeffnen(anhang.adresse) as antwort, open(teil, "wb") as datei:
            while True:
                if abbruch is not None and abbruch():
                    raise Abgebrochen()
                stueck = antwort.read(BLOCK)
                if not stueck:
                    break
                geladen += len(stueck)
                if geladen > (anhang.groesse or GROESSE_GRENZE):
                    raise LadeFehler("zu_viel", "mehr Daten als angekuendigt (%d Byte)" % anhang.groesse,
                                     groesse=anhang.groesse or GROESSE_GRENZE)
                summe.update(stueck)
                datei.write(stueck)
                if fortschritt is not None:
                    fortschritt(geladen, anhang.groesse)
        if anhang.groesse and geladen != anhang.groesse:
            raise LadeFehler("unvollstaendig", "unvollstaendig: %d von %d Byte" % (geladen, anhang.groesse),
                             geladen=geladen, groesse=anhang.groesse)
        if summe.hexdigest() != anhang.sha256:
            raise LadeFehler("summe", "SHA-256 %s statt %s" % (summe.hexdigest(), anhang.sha256),
                             ist=summe.hexdigest(), soll=anhang.sha256)
        os.replace(teil, ziel)
    except BaseException:
        try:
            os.remove(teil)
        except OSError:
            pass
        raise
    if anhang.name.endswith(ENDUNGEN["linux_x86_64"]) and os.name == "posix":
        os.chmod(ziel, 0o755)                        # die Linux-Fassung ist eine ausfuehrbare Datei ohne Endung
    return ziel
