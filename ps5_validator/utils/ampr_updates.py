"""Neuere AMPR-EMU-Fassungen von GitHub holen und in den Bestand legen.

Der mitgelieferte Versionsspeicher altert: Er wird beim Bauen eingefroren,
waehrend das Projekt ``drakmor/ampr_emu`` weiter veroeffentlicht. Am
04.09.2026 lagen hier hoechstens 0.3.6.2, auf GitHub standen bereits 0.3.6.4
und 0.3.6.6.

**Zwei Teile, bewusst getrennt** - dieselbe Aufteilung wie in
``aktualisierungen``:

* **Das Urteil** - reine Funktionen auf Zeichenketten und Listen. Sie lesen
  die Antwort der Schnittstelle, ordnen Fassungen ein und rechnen Zielpfade
  aus, ohne irgendetwas zu holen. Damit laesst sich jede Regel ohne
  Netzverbindung pruefen.
* **Das Holen** - wird als Rueckruf hereingereicht (``lade``), nicht fest
  eingebaut. Tests geben eine Nachbildung mit, das Programm die echte
  Abfrage.

**Netzzugriff nur auf Knopfdruck.** Nichts in diesem Modul faengt von selbst
an zu laden; jede Funktion, die ins Netz geht, braucht einen Rueckruf, den
der Aufrufer mitbringt. Das Programm hat sich das seit v1.8.74 zur Regel
gemacht, nachdem es an sechs Stellen ungefragt Anfragen verschickt hatte.
Die eine Ausnahme ist die automatische Suche nach neuen NG-Fassungen beim
Start (:data:`AUTO_EINSTELLUNG`, ab Werk an, abschaltbar); auch sie loest das
Hauptprogramm aus, nicht dieses Modul.

Aufbau der Veroeffentlichungen (04.09.2026 nachgesehen)::

    tag 0.3.6.6  "AMPR Emu 0.3.6.6"
        libSceAmpr.sprx-0.3.6.6-test           255.126 B
        libSceAmpr.sprx-0.3.6.6-test-debug     414.614 B

Die Fassung steht im Dateinamen, nicht in der Marke: Die Marke ``0.3.6``
traegt Anhaenge bis ``0.3.6.4``. Gelesen wird deshalb der **Anhangsname**.

Ab 0.4.2.1 drei Bauarten je Fassung (17.09.2026 nachgesehen)::

    tag 0.4.2.1  "AMPR Emu 0.4.2.1"
        libSceAmpr.sprx-0.4.2.1-test-debug-pack   633.094 B
        libSceAmpr.sprx-0.4.2.1-test-nopack       303.878 B
        libSceAmpr.sprx-0.4.2.1-test-pack         423.350 B

Sie unterscheiden sich darin, ob sie gepackte Asset-Baender lesen - und
heissen im mitgelieferten Bestand genau so (``0.4.2.1 test-pack``).
"""
from __future__ import annotations

import hashlib
import json
import os
import re
from dataclasses import dataclass
from datetime import datetime

from ps5_validator.utils import konsole_ftp

#: Ordner neben dem Programm, in dem geholte Fassungen landen.
ORDNERNAME = "AMPR EMU updates"

#: Unterordner darin - damit derselbe Scanner greift wie beim mitgelieferten
#: Bestand, der ``PlayGo & AMPR_EMU/AMPR_EMU/<Fassung> <Variante>/`` benutzt.
UNTERORDNER = "AMPR_EMU"

#: So heisst die Datei im Bestand, unabhaengig vom Namen des Anhangs.
DATEINAME = "libSceAmpr.sprx"

#: Die Schnittstelle. Alle Veroeffentlichungen, nicht nur die neueste - die
#: Marke 0.3.6 traegt Anhaenge, die neuer sind als sie selbst.
ADRESSE = "https://api.github.com/repos/%s/releases"

#: Das Projekt, das AMPR EMU veroeffentlicht.
PROJEKT = "drakmor/ampr_emu"

#: Wie die Varianten im Bestand heissen. Der Anhang ``...-test-debug`` ist
#: die Debug-Fassung, ``...-test`` die stille.
DEBUG = "debug"
OHNE_DEBUG = "no debug"

#: Bauarten mit eigenem Namen (ab 0.4.2.1). Sie bleiben eigene Varianten:
#: ``test-pack`` und ``test-nopack`` sind beide ohne Debug-Ausgabe, aber
#: nur eine liest gepackte Baender - zusammengefasst waeren sie verloren.
BAUARTEN = ("test-debug-pack", "test-nopack", "test-pack")

#: Die eigenstaendige Weiterentwicklung ampr-emu-ng (seit 02.11.2026 im Bestand). Eine **eigene Fassungsreihe**:
#: NG 0.3.5 ist neuer als 0.4.2.1 von drakmor, die Nummern gehoeren nie in denselben Vergleich.
#:
#: Aufbau der Veroeffentlichungen (03.11.2026 nachgesehen, 11.11.2026 an v0.3.5 gegengeprueft)::
#:
#:     tag v0.3.5
#:         libSceAmpr.sprx         751.504 B   (stille Fassung)
#:         libSceAmpr-debug.sprx   869.168 B   (Debug-Fassung, Messwerte auf Port 9090, ab 0.3.0 Absturzspur, ab 0.3.4 Seite /queues)
#:         SHA256SUMS
#:
#: Anders als bei drakmor steht die Fassung **nur in der Marke**, nicht im Anhangsnamen.
#:
#: Seit 14.11.2026 gibt es dazu die Vorabfassung mit der Marke ``beta`` (bei jedem Push auf main neu gebaut, gleiche
#: Anhaenge). Sie wird hier uebergangen (``prerelease``); von Hand liegt sie als ``0.4.0-beta ng`` im Bestand (Stand 54d6ac2). Deren
#: Fassung liest :func:`fassung_teile` als ``0.4.0`` - neben ihr gilt die Freigabe v0.4.0 also nicht als neuer.
NG_PROJEKT = "quer3q/ampr-emu-ng"
NG = "ng"
NG_DEBUG = "ng-debug"
#: Anhangsname (klein geschrieben) -> Variante im Bestand (``0.3.5 ng``, ``0.3.5 ng-debug``).
NG_ANHAENGE = {"libsceampr.sprx": NG, "libsceampr-debug.sprx": NG_DEBUG}

#: Automatische Suche nach neuen NG-Fassungen beim Programmstart (Nutzerwunsch 15.11.2026). Ab Werk **an** (der Nutzer hat die
#: Vorgabe "aus" am selben Tag auf "an" gedreht): Das ist die **einzige** Abfrage, die das Programm ungefragt macht - sonst gilt seit
#: v1.8.74 "Netz nur auf Knopfdruck". Sie fragt hoechstens einmal je Kalendertag (:func:`auto_faellig`) und nur bei
#: :data:`NG_PROJEKT`, jeder Schritt steht im Protokoll, und in den Einstellungen laesst sie sich abschalten.
AUTO_EINSTELLUNG = "ng_auto_pruefen"
#: Vorgabe der Einstellung (ohne gespeicherten Wert) - an einer Stelle, damit Dialog und Start nie auseinanderlaufen.
AUTO_VORGABE = True
#: Wann die letzte Abfrage geantwortet hat (ISO-Zeit, Ortszeit); eine Abfrage ohne Antwort zaehlt nicht und wird beim naechsten
#: Start wiederholt.
AUTO_ZULETZT = "ng_auto_zuletzt"

#: Hoechstens 18 ASCII-Ziffern je Zahl: ``int`` wirft ab 4300 Ziffern ``ValueError`` (Pruefrunde 03.12.2026, Runde 6, B3 - eine Marke aus dem Netz).
#: Davor und dahinter keine weitere Ziffer und keine weitere Stelle: sonst wurde aus einer laengeren Folge ein Stueck davon gelesen, etwa
#: ``1.5.6`` aus dem Ende einer Folge von 19 Ziffern (Runde 8, R8-1).
_FASSUNG = re.compile(r"(?<![0-9])(?<![0-9]\.)([0-9]{1,18}(?:\.[0-9]{1,18})+)(?!\.?[0-9])")
_DIGEST = re.compile(r"^sha256:([0-9a-f]{64})$")


def auto_faellig(zuletzt: str, jetzt: "datetime") -> bool:
    """Ist die automatische Suche wieder dran?

    Ja, wenn noch nie gefragt wurde, die gespeicherte Zeit unbrauchbar ist, **in der Zukunft** liegt (verstellte Uhr: sonst
    bliebe die Suche auf Tage stehen) oder an einem **frueheren Kalendertag** liegt.

    Bis zum 12.12.2026 hiess "einmal am Tag" hier "24 Stunden seit der letzten Antwort". Eine Freigabe, die nach einer Suche am
    Abend erschien, fand der Start dann erst nach dem gleichen Uhrzeitpunkt des naechsten Tages; wer morgens startete, sah sie
    oft erst zwei Tage spaeter, der Knopf dagegen sofort (Anwendermeldung; gemessen: letzte Suche vor 21 Stunden -> keine
    Abfrage). Jetzt fragt der erste Start jedes neuen Tages.
    """
    try:
        damals = datetime.fromisoformat(str(zuletzt or "").strip())
    except (ValueError, TypeError):
        return True
    if damals.tzinfo is not None and jetzt.tzinfo is None:
        damals = damals.replace(tzinfo=None)
    if damals > jetzt:
        return True
    return damals.date() < jetzt.date()


@dataclass(frozen=True)
class Angebot:
    """Eine holbare Fassung aus einer Veroeffentlichung."""

    fassung: str
    variante: str
    anhang: str
    adresse: str
    groesse: int = 0
    #: SHA-256 laut GitHub (``digest`` des Anhangs) - leer, wenn die Schnittstelle keinen nennt.
    sha256: str = ""

    @property
    def beschriftung(self) -> str:
        """So heisst sie in der Auswahlliste - wie beim mitgelieferten Bestand."""
        return ("%s %s" % (self.fassung, self.variante)).strip()


def fassung_teile(text: str) -> tuple[int, ...]:
    """``"0.3.6.10"`` -> ``(0, 3, 6, 10)``; unbrauchbares wird zu ``()``.

    Zahlenweise, nicht als Zeichenkette: ``0.3.6.10`` ist neuer als
    ``0.3.6.9``, obwohl es alphabetisch davor stuende.
    """
    treffer = _FASSUNG.search(str(text or ""))
    if not treffer:
        return ()
    return tuple(int(t) for t in treffer.group(1).split("."))


def variante_aus_anhang(name: str) -> str:
    """Die Variante - abgelesen am Namen des Anhangs.

    Eine der :data:`BAUARTEN`, sonst Debug-Fassung oder nicht.

    Ohne Ruecksicht auf Gross- und Kleinschreibung: Der Name kommt aus
    einer fremden Veroeffentlichung, und ein ``-DEBUG`` galt hier bis zum
    05.09.2026 als ``no debug``. Zwei Anhaenge derselben Fassung, die sich
    nur in der Schreibweise unterschieden, wurden dann in
    :func:`angebote_lesen` als dasselbe Angebot entdoppelt - einer von
    beiden verschwand stillschweigend.

    Dasselbe traf bis zum 17.09.2026 die Bauarten von 0.4.2.1: Keiner der
    drei Namen endet auf ``-debug``, alle galten als ``no debug``, und
    uebrig blieb ein einziges Angebot - der Debug-Bau ``test-debug-pack``
    unter dem Namen ``no debug`` (gemessen an der Releases-Liste).
    """
    text = str(name or "").rstrip().lower()
    for bauart in BAUARTEN:
        if text.endswith("-" + bauart):
            return bauart
    return DEBUG if text.endswith("-debug") else OHNE_DEBUG


def fassung_aus_anhang(name: str) -> str:
    """Die Fassungsnummer aus dem Namen des Anhangs.

    Der Name traegt sie, die Marke nicht zuverlaessig: Unter der Marke
    ``0.3.6`` haengen Anhaenge bis ``0.3.6.4``.
    """
    treffer = _FASSUNG.search(str(name or ""))
    return treffer.group(1) if treffer else ""


def angebote_lesen(rohtext: str) -> list[Angebot]:
    """Liest die Antwort der Releases-Schnittstelle.

    Beruecksichtigt werden nur Anhaenge, deren Name mit ``libSceAmpr.sprx``
    beginnt und eine Fassungsnummer traegt. Alles andere - Quelltextarchive,
    Lesetexte - wird uebergangen.

    Doppelte (dieselbe Fassung und Variante in mehreren Veroeffentlichungen)
    kommen nur einmal vor; es gewinnt der erste Fund, und die Schnittstelle
    liefert die neueste Veroeffentlichung zuerst.
    """
    try:
        daten = json.loads(rohtext)
    except (ValueError, TypeError, RecursionError):                  # RecursionError: "[[[[..." tiefer als der Stapel
        return []
    if isinstance(daten, dict):        # eine einzelne Veroeffentlichung
        daten = [daten]
    if not isinstance(daten, list):
        return []

    raus: list[Angebot] = []
    gesehen: set[tuple[str, str]] = set()
    for veroeffentlichung in daten:
        if not isinstance(veroeffentlichung, dict):
            continue
        for anhang in _anhaenge(veroeffentlichung):
            if not isinstance(anhang, dict):
                continue
            name = str(anhang.get("name") or "")
            if not name.startswith(DATEINAME):
                continue
            fassung = fassung_aus_anhang(name)
            if not fassung:
                continue
            variante = variante_aus_anhang(name)
            schluessel = (fassung, variante)
            if schluessel in gesehen:
                continue
            adresse = str(anhang.get("browser_download_url") or "")
            if not adresse:
                continue
            gesehen.add(schluessel)
            raus.append(Angebot(fassung, variante, name, adresse, _groesse(anhang), _digest(anhang)))

    _sortieren(raus)
    return raus


def _anhaenge(veroeffentlichung: dict) -> list:
    """Die Anhaenge einer Veroeffentlichung - leer, wenn ``assets`` fehlt oder keine Liste ist.

    (Gesamtpruefung 22.12.2026: ``"assets": 5`` oder ``true`` warf TypeError. ``_ampr_updates_arbeiten`` im Hauptmodul liest
    die Antwort ausserhalb seines ``try``; der Suchfaden endete damit ohne Meldung, die zweite Quelle wurde nicht mehr
    gefragt.)
    """
    anhaenge = veroeffentlichung.get("assets") or []
    return list(anhaenge) if isinstance(anhaenge, (list, tuple)) else []


def _groesse(anhang: dict) -> int:
    try:
        return int(anhang.get("size") or 0)
    except (TypeError, ValueError, OverflowError):                   # ``Infinity`` im JSON ist ``float('inf')``: ``int`` wirft ``OverflowError`` (Runde 7, N1)
        return 0


def _digest(anhang: dict) -> str:
    """Der SHA-256 aus ``digest`` (``"sha256:<hex>"``); alles andere zaehlt als "keiner"."""
    treffer = _DIGEST.match(str(anhang.get("digest") or "").strip().lower())
    return treffer.group(1) if treffer else ""


def ng_angebote_lesen(rohtext: str) -> list[Angebot]:
    """Liest die Antwort der Releases-Schnittstelle von :data:`NG_PROJEKT`.

    Die Fassung kommt aus der Marke (``v0.2.0`` -> ``0.2.0``), die Variante aus dem genauen Anhangsnamen
    (:data:`NG_ANHAENGE`); ``SHA256SUMS`` und Quelltextarchive bleiben draussen. Vorabfassungen werden
    uebergangen - der Knopf bietet nur an, was der Autor als fertig freigegeben hat.
    """
    try:
        daten = json.loads(rohtext)
    except (ValueError, TypeError, RecursionError):
        return []
    if isinstance(daten, dict):
        daten = [daten]
    if not isinstance(daten, list):
        return []

    raus: list[Angebot] = []
    gesehen: set[tuple[str, str]] = set()
    for veroeffentlichung in daten:
        if not isinstance(veroeffentlichung, dict):
            continue
        if veroeffentlichung.get("draft") or veroeffentlichung.get("prerelease"):
            continue
        fassung = fassung_aus_anhang(str(veroeffentlichung.get("tag_name") or ""))
        if not fassung:
            continue
        for anhang in _anhaenge(veroeffentlichung):
            if not isinstance(anhang, dict):
                continue
            name = str(anhang.get("name") or "")
            variante = NG_ANHAENGE.get(name.strip().lower())
            adresse = str(anhang.get("browser_download_url") or "")
            if not variante or not adresse or (fassung, variante) in gesehen:
                continue
            gesehen.add((fassung, variante))
            raus.append(Angebot(fassung, variante, name, adresse, _groesse(anhang), _digest(anhang)))

    _sortieren(raus)
    return raus


def _sortieren(raus: list[Angebot]) -> None:
    """Neueste zuerst, je Fassung nach Variante - an Ort und Stelle."""
    # Zwei Durchgaenge statt eines negierten Schluessels. Das Negieren
    # jeder Komponente - tuple(-t for t in ...) - geht bei verschieden
    # langen Fassungen schief: "0.3.6" wird zu (0,-3,-6), "0.3.6.6" zu
    # (0,-3,-6,-6). Das kuerzere Tupel ist ein Praefix des laengeren und
    # gilt damit als kleiner, also stuende 0.3.6 VOR 0.3.6.6. Beim
    # Schreiben genau so passiert; die Pruefung hat es gemeldet.
    raus.sort(key=lambda a: a.variante)
    raus.sort(key=lambda a: fassung_teile(a.fassung), reverse=True)


def neuere(angebote: list[Angebot],
           vorhanden: list[tuple[str, str]]) -> list[Angebot]:
    """Was von den Angeboten neuer ist als das, was schon dasteht.

    ``vorhanden`` sind Paare aus (Fassung, Variante) im Bestand - egal aus
    welchem Speicher, mitgeliefert, geholt oder selbst hingelegt.

    **Je Variante gerechnet.** Bis v1.9.5 stand hier eine einzige hoechste
    Nummer ueber alle Varianten. Damit bekam niemand ``0.3.6.6 debug``
    angeboten, solange ``0.3.6.6 no debug`` dalag - obwohl das zwei
    verschiedene Dateien sind und ``schon_da`` sie auch als zwei behandelt.
    Gemessen am 05.09.2026 an der Beilage, die ``debug`` nur bis 0.3.6.2
    fuehrt: Die fehlenden debug-Fassungen wurden nie angeboten.

    **Eine Variante, die im Bestand gar nicht vorkommt**, wird gegen die
    hoechste Nummer ueber den ganzen Bestand gemessen. Wer nur
    ``no debug`` hat, bekommt also nicht rueckwirkend jede jemals
    veroeffentlichte ``debug``-Fassung angeboten - wohl aber jede, die
    neuer ist als alles bei ihm. Das ist Absicht: Er hat sich fuer eine
    Variante entschieden, und die andere soll ihm nicht nachgeschoben
    werden; was ohnehin neuer ist als sein ganzer Bestand, ist dagegen
    ein ehrliches Angebot.

    Der Aufrufer muss die Varianten vorher auf die hier bekannten Namen
    abbilden (:data:`DEBUG`, :data:`OHNE_DEBUG` und die :data:`BAUARTEN`,
    die unveraendert bleiben). Der Scanner der Oberflaeche liest sie aus
    Ordnernamen ab und kennt mehr Schreibweisen (``nolog``, ``release``,
    ``log``); ohne die Abbildung faende hier jede davon als "unbekannt"
    statt als ihre Klasse.

    Gibt es gar nichts im Bestand, gilt alles als neu.

    Raises:
        TypeError: ``vorhanden`` enthaelt blosse Fassungsnummern. Frueher
            war das die Signatur; ein durchgereichter String wuerde hier
            zeichenweise entpackt und still das Falsche vergleichen.
    """
    je_variante: dict[str, tuple[int, ...]] = {}
    ueberhaupt: tuple[int, ...] = ()
    for eintrag in vorhanden:
        if isinstance(eintrag, str):
            raise TypeError(
                "neuere() erwartet Paare (Fassung, Variante), nicht %r" % eintrag)
        fassung, variante = eintrag
        teile = fassung_teile(fassung)
        if not teile:
            continue
        marke = str(variante or "").strip().lower()
        if teile > je_variante.get(marke, ()):
            je_variante[marke] = teile
        if teile > ueberhaupt:
            ueberhaupt = teile

    if not ueberhaupt:
        return list(angebote)

    raus = []
    for a in angebote:
        teile = fassung_teile(a.fassung)
        marke = str(a.variante or "").strip().lower()
        latte = je_variante.get(marke, ueberhaupt)
        if teile > latte:
            raus.append(a)
    return raus


def zielordner(wurzel: str, fassung: str, variante: str) -> str:
    """Wohin eine geholte Fassung gehoert.

    Derselbe Aufbau wie im mitgelieferten Bestand
    (``<Fassung> <Variante>/libSceAmpr.sprx``), damit der vorhandene Scanner
    sie ohne Aenderung findet.
    """
    return os.path.join(str(wurzel), UNTERORDNER,
                        ("%s %s" % (fassung, variante)).strip())


def zielpfad(wurzel: str, fassung: str, variante: str) -> str:
    """Der volle Pfad der Zieldatei."""
    return os.path.join(zielordner(wurzel, fassung, variante), DATEINAME)


def schon_da(wurzel: str, angebot: Angebot) -> bool:
    """Liegt diese Fassung in dieser Variante bereits im Zielordner?"""
    return os.path.isfile(zielpfad(wurzel, angebot.fassung, angebot.variante))


#: Die Ablehnungen beim Ablegen: Kennung -> deutscher Satz fuer ``str(exc)``; uebersetzt wie ``werkzeug_updates.SAETZE``.
SAETZE = {
    "ampr_leer": "Leerer Inhalt fuer {name}",
    "ampr_unvollstaendig": "Unvollstaendig: {ist} von {soll} Bytes fuer {name}",
    "ampr_pruefsumme": "Pruefsumme stimmt nicht fuer {name}",
}


class AblageFehler(ValueError):
    """Ein geholter Anhang wird nicht abgelegt: ``art`` (Kennung aus :data:`SAETZE`) und ``werte``."""

    #: ``konsole_ftp.fehler_text`` uebersetzt Fehler dieser Klasse ueber ``ftp.fehler.<art>``.
    KENNUNG_UEBERSETZBAR = True

    def __init__(self, art: str, **werte: object) -> None:
        super().__init__(SAETZE[art].format(**werte))
        self.art = art
        self.werte = dict(werte)


def ablegen(wurzel: str, angebot: Angebot, inhalt: bytes) -> str:
    """Schreibt einen geholten Anhang an seinen Platz.

    Erst neben die Zieldatei, dann umbenennen: Ein Abbruch mitten im
    Schreiben liesse sonst eine halbe Datei zurueck, die der Scanner als
    gueltige Fassung anboete.

    Raises:
        ValueError: Der Inhalt ist leer oder deutlich kleiner als angekuendigt.
    """
    if not inhalt:
        raise AblageFehler("ampr_leer", name=angebot.beschriftung)
    if angebot.groesse and len(inhalt) < angebot.groesse:
        raise AblageFehler("ampr_unvollstaendig", ist=len(inhalt), soll=angebot.groesse, name=angebot.beschriftung)
    if angebot.sha256 and hashlib.sha256(inhalt).hexdigest() != angebot.sha256:
        # GitHub nennt den Digest jedes Anhangs - eine abweichende Datei kommt nicht in den Bestand.
        raise AblageFehler("ampr_pruefsumme", name=angebot.beschriftung)

    ordner = zielordner(wurzel, angebot.fassung, angebot.variante)
    os.makedirs(ordner, exist_ok=True)
    ziel = os.path.join(ordner, DATEINAME)
    vorlaeufig = ziel + ".teil"
    with open(vorlaeufig, "wb") as datei:
        datei.write(inhalt)
    os.replace(vorlaeufig, ziel)
    return ziel


def holen(wurzel: str, angebote: list[Angebot], lade) -> tuple[list[str], list[str]]:
    """Holt mehrere Angebote und legt sie ab.

    Args:
        wurzel: Der Ordner ``AMPR EMU updates``.
        angebote: Was geholt werden soll.
        lade: Rueckruf ``(adresse) -> bytes``. Das Netz steckt allein hier.

    Returns:
        ``(abgelegte Pfade, Fehlermeldungen)``. Ein Fehlschlag bei einem
        Angebot haelt die uebrigen nicht auf - wer drei Fassungen holt und
        bei der zweiten scheitert, behaelt die erste und die dritte.
    """
    abgelegt: list[str] = []
    fehler: list[str] = []
    for angebot in angebote:
        try:
            abgelegt.append(ablegen(wurzel, angebot, lade(angebot.adresse)))
        except Exception as exc:  # noqa: BLE001
            fehler.append(konsole_ftp.Meldung("%s: %s" % (angebot.beschriftung, exc), exc,
                                              vorsilbe="%s: " % angebot.beschriftung))
    return abgelegt, fehler
