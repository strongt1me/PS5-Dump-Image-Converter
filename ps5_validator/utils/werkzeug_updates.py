# -*- coding: utf-8 -*-
"""Updates fuer alle mitgelieferten Werkzeuge: pruefen, anbieten, holen (seit v1.9.72).

Der Knopf **Updates** auf der Seite „Konsole & Payloads“ oeffnet ein Fenster, das jedes mitgelieferte Werkzeug beim
Projekt seines Autors nachschlaegt - die ELF-Payloads in ``helloworld/``, den WebKit Autoloader, AMPR EMU und die
Engines (MkPFS, UFS2Tool, LibProsperoPkg, OrbisPkgTool, PS5-PKG-Tool, PS5 Wee Tools, 7-Zip ...). Was neuer ist, wird
zur Auswahl angeboten und auf Wunsch geholt.

**Zwei Teile, bewusst getrennt** - wie in ``ampr_updates``:

* **Das Urteil** - reine Funktionen: Fassungen lesen und vergleichen, Freigaben deuten, Angebote und Zielnamen
  berechnen. Sie holen nichts. Damit laesst sich jede Regel ohne Netz pruefen (``test_werkzeug_updates.py`` gegen eine
  gespeicherte Antwort der Schnittstellen, die auch belegt, dass die Zielnamen mit den heutigen Dateinamen
  uebereinstimmen).
* **Das Holen** - die Abfrage und das Laden stecken in :class:`Netz`, das der Aufrufer mitbringt. Tests geben eine
  Nachbildung mit. Nichts in diesem Modul faengt von selbst an: **Netzzugriff nur auf Knopfdruck** (Regel seit
  v1.8.74); seit 30.12.2026 zaehlt dazu auch das Oeffnen der Seite "WebKit Autoloader" (:func:`webkit_neueste_holen`).
  :class:`Netz` ist die einzige Stelle, die hier ins Netz geht.

**Was geholt wird, landet nie im mitgelieferten Bestand.** Neue Dateien kommen in den Ordner
``<Einstellungsordner>/Werkzeug-Updates/<Ort>/`` (immer beschreibbar, ueberlebt neue Programmfassungen); das Programm
nimmt dort bei jedem Muster die **hoechste Fassung** aus Bestand und Update-Ordner (:func:`beste_datei`). Es wird
nichts geloescht oder ueberschrieben, was mitgeliefert ist; eine geholte Datei ersetzt hoechstens eine fruehere geholte
gleichen Namens.

**Jede Datei wird geprueft, bevor sie an ihren Platz kommt:** Groesse gegen die Angabe der Freigabe und SHA-256 gegen
die Pruefsumme, die GitHub zu jedem Anhang fuehrt (bei Codeberg: die danebenliegende ``.sha256``-Datei). Mehrteilige
Werkzeuge (WebKit Autoloader: drei Dateien) kommen ganz oder gar nicht.

**Wo sich ein Austausch nicht von selbst verbietet, wird er nur gemeldet.** Engines mit eigenen Anpassungen
(UFS2Tool, LibProsperoPkg, PS5-PKG-Tool), Werkzeuge, deren Freigabe nur ein Archiv ist (OffAct, Dump Installer,
ActRemoteLink), und Dateien ohne Fassung im Namen (unjail) zeigen das Urteil und den Link zur Freigabe-Seite -
herunterladen laesst sich dort nichts, weil das Einbauen Handarbeit mit Gegenprobe ist
(``references/werkzeug-updates.md`` des Projekt-Skills).

**Anfragegrenze:** GitHub erlaubt ohne Anmeldung 60 Anfragen je Stunde und Adresse; eine vollstaendige Pruefung
braucht eine je GitHub-Quelle (``test_werkzeug_updates`` haelt die Zahl unter 60). Jede Antwort wird mit ihrem ETag und
dem Zeitpunkt der Abfrage (``zeit``) zwischengespeichert. Eine Antwort 304 auf eine bedingte Anfrage (``If-None-Match``)
zaehlt **ohne Anmeldung sehr wohl mit** (gemessen 01.12.2026: ``X-RateLimit-Remaining`` 41 -> 40 -> 39 bei zwei 304) -
der ETag spart nur die Daten, nicht die Anfrage. Deshalb fragt :func:`pruefen` eine Quelle, deren gespeicherte Antwort
juenger als :data:`FRISCH_SEKUNDEN` ist, gar nicht erst; es gilt ihr gespeicherter Stand, und der Aufrufer erfaehrt das
ueber ``melden("frisch", ...)``. Scheitert eine Quelle (Netz weg, Grenze erreicht), gilt ihr letzter gespeicherter Stand
- mit dem Datum dazu.

**Spiegel-Quellen** (``spiegel:<Name>@<owner/repo>``, seit 03.12.2026): Payloads, deren Fassung aus der Liste des itsPLK-Spiegels
(``payloads.json``) gelesen wird - eine Datei fuer alle, keine Anfrage an die GitHub-Schnittstelle (:data:`SPIEGEL_PRAEFIX`).
"""
from __future__ import annotations

import contextlib
import datetime
import errno
import fnmatch
import hashlib
import html
import http.client
import json
import logging
import os
import re
import shutil
import ssl
import threading
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from dataclasses import dataclass, field
from typing import Any, Callable, Iterator, NamedTuple, Sequence

from ps5_validator.utils import ampr_updates
from ps5_validator.utils import konsole_ftp
from ps5_validator.utils import netz_abbruch
from ps5_validator.utils.werkzeugstaende import SPIEGEL_ADRESSE

logger = logging.getLogger("PS5Converter.utils.werkzeug_updates")

#: Unterordner des Einstellungsordners fuer geholte Dateien; darin ein Ordner je Bestandsordner.
UNTERORDNER = "Werkzeug-Updates"
#: Zwischenspeicher der Freigaben (im Ordner :data:`UNTERORDNER`, nicht in einem Ort).
SPEICHER_DATEI = "freigaben.json"
#: Die Bestandsordner, in denen Dateien ersetzt werden koennen.
ORT_PAYLOADS = "helloworld"
ORT_WEBKIT = "PS5 WebKit Autoloader"
ORTE = (ORT_PAYLOADS, ORT_WEBKIT)

#: Gruppen, in der Reihenfolge der Anzeige.
GRUPPE_PAYLOAD = "payload"
GRUPPE_WEBKIT = "webkit"
GRUPPE_EMU = "emu"
GRUPPE_WERKZEUG = "werkzeug"
GRUPPE_EIGEN = "eigen"
GRUPPEN = (GRUPPE_PAYLOAD, GRUPPE_WEBKIT, GRUPPE_EMU, GRUPPE_WERKZEUG, GRUPPE_EIGEN)

#: Wie ein Werkzeug behandelt wird.
ART_DATEI = "datei"        # eine oder mehrere Dateien, die sich 1:1 ablegen lassen
ART_HINWEIS = "hinweis"    # nur melden (Anpassungen, Archiv, keine Fassung im Namen)
ART_EMU = "emu"            # AMPR EMU - eigener Weg ueber ``ampr_updates``
ART_KEINE = "keine"        # Eigenbestand, nicht vergleichbar oder keine oeffentliche Quelle

#: Urteile ueber ein Werkzeug.
STATUS_NICHT_GEPRUEFT = "nicht_geprueft"
STATUS_NEU = "neu"                  # neuer und ladbar
STATUS_NEU_HINWEIS = "neu_hinweis"  # neuer, aber nur von Hand einzubauen
STATUS_AKTUELL = "aktuell"
STATUS_NEUER = "neuer"              # die mitgelieferte Fassung ist neuer als jede Freigabe
STATUS_UNKLAR = "unklar"            # Fassungen nicht eindeutig vergleichbar
STATUS_FEHLER = "fehler"            # Quelle nicht erreichbar
STATUS_OHNE_QUELLE = "ohne_quelle"

#: Meldungen eines Befunds (die Oberflaeche uebersetzt sie).
MELDUNG_NETZ = "netz"
MELDUNG_LIMIT = "limit"
MELDUNG_NICHT_GEFUNDEN = "nicht_gefunden"
MELDUNG_ANTWORT = "antwort"
MELDUNG_ABGEBROCHEN = "abgebrochen"
MELDUNG_KEINE_FREIGABE = "keine_freigabe"
MELDUNG_KEINE_DATEI = "keine_datei"
MELDUNG_LOKAL_UNLESBAR = "lokal_unlesbar"
MELDUNG_FASSUNG_UNKLAR = "fassung_unklar"
#: Eine neuere Freigabe als die verglichene ist nicht lesbar (Marke ohne Fassung im gewohnten Schema, Zusatz hinter der Zahl, oder ihr
#: fehlt der erwartete Anhang) - ``detail`` nennt ihre Marke. Ohne diese Meldung hiess das still "aktuell" (PoorDS4 v0.2.0 lag so einen
#: Monat lang unbemerkt vor; Gesamtpruefung 27.11.2026).
MELDUNG_NEUERE_UNLESBAR = "neuere_unlesbar"
#: Die Meldungen, die von der Abfrage der Quelle stammen (nicht vom Urteil ueber die Fassungen).
ABFRAGE_MELDUNGEN = frozenset((MELDUNG_NETZ, MELDUNG_LIMIT, MELDUNG_NICHT_GEFUNDEN, MELDUNG_ANTWORT,
                               MELDUNG_ABGEBROCHEN))

#: Hoechstens so viele Freigaben werden je Quelle gelesen (eine Anfrage, egal wie viele - gross genug, dass bei
#: AMPR EMU auch die Fassungen einer aelteren Variante noch darin stehen).
FREIGABEN_JE_QUELLE = 12
#: So viele Freigaben sieht das Nachschlagen eines WebKit-Hosts durch (:func:`webkit_host_holen`).
WEBKIT_HOST_FREIGABEN = 100
#: Mehr als das wird nie geladen (die groesste mitgelieferte Datei hat 19 MB).
GRENZE_BYTES = 200 * 1024 * 1024
#: Frist je Anfrage und je Block beim Laden, in Sekunden.
FRIST = 20
#: So lange gilt eine gespeicherte Antwort als frisch und wird nicht erneut gefragt (Sekunden). GitHub zaehlt ohne Anmeldung
#: auch eine 304 gegen die 60 Anfragen je Stunde (gemessen 01.12.2026) - eine Stunde passt zu dieser Grenze.
FRISCH_SEKUNDEN = 3600

_ADRESSEN = {
    "github": "https://api.github.com/repos/%s/releases?per_page=%d",
    "codeberg": "https://codeberg.org/api/v1/repos/%s/releases?limit=%d",
}
_SEITEN = {
    "github": "https://github.com/%s/releases",
    "codeberg": "https://codeberg.org/%s/releases",
}
#: Dahin darf eine Datei-Adresse aus einer Antwort zeigen (Umleitungen der beiden Anbieter folgt urllib selbst).
_ERLAUBTE_ADRESSEN = ("https://github.com/", "https://codeberg.org/")
#: Nur diese Dateiarten werden abgelegt.
_ERLAUBTE_ENDUNGEN = (".elf", ".exe", ".py")
#: Eine Fassung, die in einen Dateinamen eingesetzt wird, darf nur das enthalten.
_SICHER = re.compile(r"[A-Za-z0-9][A-Za-z0-9._+-]{0,40}")

#: Payloads, deren Fassung das Programm aus der Liste des itsPLK-Spiegels liest (``payloads.json``), statt beim Autor nachzufragen:
#: ``spiegel:<Name in der Liste>@<Besitzer/Repo des Autors>`` (seit 03.12.2026). Eine einzige Datei fuer alle diese Quellen, nicht
#: ueber die GitHub-Schnittstelle - sie zaehlt nicht gegen die 60 Anfragen je Stunde. Geladen wird die Datei des Autors
#: (``source_direct``), geprueft gegen die SHA-256 der Liste (``checksum``). Der Spiegel kann dem Autor hinterherhinken (03.12.2026:
#: Disk Space Analyzer 1.5.0 im Spiegel, 1.6.1 beim Autor) - dann heisst es "neuer", nie "neu".
SPIEGEL_PRAEFIX = "spiegel:"
#: So lange haelt ein :class:`Netz` die gelesene Liste (Sekunden): Eine Pruefung fragt sie einmal, nicht je Quelle.
SPIEGEL_MERKEN = 300
#: So lange gilt ein Fehler beim Lesen der Liste (Sekunden) - die gleichzeitig gefragten Spiegel-Quellen warten nicht je einmal auf
#: dieselbe Zeitgrenze, und ein neuer Versuch wenig spaeter fragt wieder.
SPIEGEL_FEHLER_MERKEN = 30
#: Groesser ist die Liste nie (03.12.2026: 29 KB fuer 41 Eintraege).
SPIEGEL_GRENZE = 4 * 1024 * 1024
_SPIEGEL_NAME = re.compile(r"[A-Za-z0-9_.-]{1,80}")
_REPO = re.compile(r"[A-Za-z0-9_.-]{1,100}/[A-Za-z0-9_.-]{1,100}")
_HEX64 = re.compile(r"[0-9a-fA-F]{64}")


# ---------------------------------------------------------------------------
# Fassungen
# ---------------------------------------------------------------------------
_STUFEN = {"alpha": 0, "beta": 1, "rc": 2}
#: Nach der Zahl: Stufe (``beta4``, ``-beta2``, ``alpha13fix1``, ``beta14a``) oder Bauzahl (``-3``). Ein einzelner Buchstabe gleich
#: hinter der Stufennummer gehoert zur Fassung (ShadowMountPlus ``1.7beta13a``, ``1.7beta13b``, ``1.7beta14a``, gemessen 24.12.2026:
#: Ohne ihn blieb der Buchstabe als Zusatz uebrig, die Freigabe wurde uebergangen und der Knopf meldete "unklar"). Folgt dem
#: Buchstaben noch ein Buchstabe oder eine Ziffer, ist es keiner (``alpha13fix1`` bleibt Stufe 13 mit fix 1). Ein Buchstabe gleich
#: hinter der Zahl gehoert ebenso dazu (nanoDNS ``0.4a``, gemessen 26.12.2026: Ohne ihn galt 0.4 als aktuell). Ob er eine spaetere
#: Fassung oder eine Vorabfassung meint, sagt er nicht - :func:`vergleichen` meldet bei gleicher Zahl "unklar", nicht "neu".
_NACHSILBE = r"(?:[-_.]?(?:alpha|beta|rc)(?:\d+(?:[a-z](?![a-z0-9]))?)?(?:[-_.]?fix\d+)?|-\d+(?![\w])|[a-z](?![a-z0-9]))"
_DATEI_FASSUNG = re.compile(r"[-_]v?(\d+(?:\.\d+)+%s?)" % _NACHSILBE, re.IGNORECASE)
_TAG_FASSUNG = re.compile(r"^[vV]?(\d+(?:\.\d+)*%s?)" % _NACHSILBE, re.IGNORECASE)
# Die Zahlen, die ``_zerlegen`` und ``_schluessel`` mit ``int`` wandeln, haben hoechstens 18 ASCII-Ziffern: ``int`` wirft ab 4300 Ziffern
# ``ValueError``, und die Marken kommen aus dem Netz (Pruefrunde 03.12.2026, Runde 6, B3). Geht eine Zahl hinter 18 Ziffern weiter
# (``_ZIFFER``), ist die Fassung unlesbar: abgeschnitten wurde sie zu einer anderen Zahl, und der Rest zaehlte als Anhang (Runde 8, R8-1).
_ZAHLEN = re.compile(r"([0-9]{1,18}(?:\.[0-9]{1,18})*)")
_STUFE = re.compile(r"[-_.]?(alpha|beta|rc)(?:([0-9]{1,18})([a-z](?![a-z0-9]))?)?(?:[-_.]?fix([0-9]{1,18}))?", re.IGNORECASE)
_BAU = re.compile(r"-([0-9]{1,18})$")
_RC = re.compile(r"rc([0-9]{1,18})(?![0-9])", re.IGNORECASE)
_ZIFFER = re.compile(r"[0-9]")
_ACHT_ZIFFERN = re.compile(r"(?<!\d)(\d{8})(?!\d)")
_DATUM = re.compile(r"(\d{4}-\d{2}-\d{2})")
_ORDNER_FASSUNG = re.compile(r"-(\d+(?:\.\d+)+)$")
#: Ein Rest, der nur eine Bau-Kennung ist (Commit-Kuerzel ``915a65e``) - im Modus ``tag`` kein Fassungsunterschied.
_BAUKENNUNG = re.compile(r"[0-9a-f]{7,40}")
_STELLEN = 6


def _zerlegen(fassung: str) -> tuple[tuple, str]:
    """``(Schluessel, Rest)``: der Schluessel zum Vergleichen, der Rest ist, was keine Zahl und keine Stufe ist."""
    text = str(fassung or "").strip().lstrip("vV")
    treffer = _ZAHLEN.match(text)
    if not treffer:
        return (), ""
    rest = text[treffer.end():]
    if _ZIFFER.match(rest):
        return (), ""                                                # eine Stelle mit mehr als 18 Ziffern
    zahlen = [int(z) for z in treffer.group(1).split(".")]
    zahlen += [0] * (_STELLEN - len(zahlen))
    stufe, nummer, buchstabe, fix, bau = 3, 0, 0, 0, 0
    stufentreffer = _STUFE.match(rest)
    if stufentreffer:
        if _ZIFFER.match(rest, stufentreffer.end()):
            return (), ""                                            # eine Stufen- oder fix-Nummer mit mehr als 18 Ziffern
        stufe = _STUFEN[stufentreffer.group(1).lower()]
        nummer = int(stufentreffer.group(2) or 0)
        buchstabe = ord(stufentreffer.group(3).lower()) - 96 if stufentreffer.group(3) else 0      # a = 1, b = 2 ...
        fix = int(stufentreffer.group(4) or 0)
        rest = rest[stufentreffer.end():]
    else:
        bautreffer = _BAU.match(rest)
        if bautreffer:
            bau = int(bautreffer.group(1))
            rest = rest[bautreffer.end():]
    return (tuple(zahlen), stufe, nummer, buchstabe, fix, bau), rest.strip().lstrip("-_.+").lower()


def fassungsschluessel(fassung: str) -> tuple[Any, ...]:
    """Vergleichsschluessel einer Fassung: ``(Zahlen, Stufe, Stufennummer, Buchstabe, fix, Bauzahl)``.

    Zahlenweise und aufgefuellt (``0.4`` gegen ``0.4.1``), eine Vorabstufe liegt unter der fertigen Fassung
    (``1.7beta4`` < ``1.7``), ein Buchstabe hinter der Stufennummer zaehlt hoch (``1.7beta13`` < ``1.7beta13a`` <
    ``1.7beta13b`` < ``1.7beta14``), eine Bauzahl ebenso (``1.37.0-3`` > ``1.37.0-2``). Ein Anhang, der weder Stufe
    noch Zahl ist (``-915a65e`` hinter ``0.1.5``), zaehlt nicht mit - :func:`vergleichen` meldet dann "unklar",
    wenn die Zahlen gleich und die Reste verschieden sind.

    Returns:
        ``()``, wenn gar keine Zahl zu lesen ist.
    """
    return _zerlegen(fassung)[0]


def fassung_aus_ordnername(name: str) -> str:
    """``MkPFS-1.1.0`` -> ``1.1.0``; ohne Fassung am Ende leer."""
    treffer = _ORDNER_FASSUNG.search(os.path.basename(str(name or "").rstrip("/\\")))
    return treffer.group(1) if treffer else ""


def fassung_aus_datei(name: str, modus: str = "zahl", vorlage: str = "") -> str:
    """Die Fassung aus einem Dateinamen.

    ``zahl`` (und ``nur_zahl``): die erste Fassungszahl hinter ``_``/``-`` (mit Stufe oder Bauzahl). ``tag``: der
    Teil, den ``vorlage`` (``prefix{f}suffix``) offen laesst. ``rc``, ``datum8`` und ``datum``: die Marke ``rc51``,
    ``20260930`` bzw. ``2026-04-09`` im Namen.
    """
    stamm = os.path.splitext(os.path.basename(name))[0]
    if modus == "tag" and vorlage:
        vorn, _, hinten = os.path.splitext(vorlage)[0].partition("{f}")
        if stamm.startswith(vorn) and stamm.endswith(hinten):
            rest = stamm[len(vorn):len(stamm) - len(hinten)]
            return rest
        return ""
    if modus == "rc":
        treffer = _RC.search(stamm)
        return "rc" + treffer.group(1) if treffer else ""
    if modus == "datum8":
        treffer = _ACHT_ZIFFERN.search(stamm)
        return treffer.group(1) if treffer else ""
    if modus == "datum":
        treffer = _DATUM.search(stamm)
        return treffer.group(1) if treffer else ""
    treffer = _DATEI_FASSUNG.search(stamm)
    return treffer.group(1) if treffer else ""


def fassung_aus_tag(tag: str, modus: str = "zahl", datum: str = "") -> str:
    """Die Fassung aus der Marke einer Freigabe (``datum``: ``2026-04-09`` ... fuer Modus ``datum``)."""
    tag = str(tag or "").strip()
    if modus == "tag":
        return tag[1:] if tag[:1] in "vV" and tag[1:2].isdigit() else tag
    if modus == "rc":
        treffer = _RC.search(tag)
        return "rc" + treffer.group(1) if treffer else ""
    if modus == "datum8":
        treffer = _ACHT_ZIFFERN.search(tag)
        return treffer.group(1) if treffer else ""
    if modus == "datum":
        return str(datum or "")[:10]
    treffer = _TAG_FASSUNG.match(tag)
    return treffer.group(1) if treffer else ""


def _schluessel(fassung: str, modus: str) -> tuple[Any, ...]:
    if modus in ("rc", "datum8"):
        zahl = re.sub(r"[^0-9]", "", fassung or "")
        return (int(zahl),) if 0 < len(zahl) <= 18 else ()          # mehr als 18 Ziffern: unlesbar, nicht abgeschnitten (Runde 8, R8-1)
    if modus == "datum":
        return (fassung,) if _DATUM.fullmatch(fassung or "") else ()
    schluessel = fassungsschluessel(fassung)
    if modus == "nur_zahl":
        return schluessel[:1]
    return schluessel


def vergleichen(lokal: str, neu: str, modus: str = "zahl") -> str:
    """``"neu"``, ``"aktuell"``, ``"neuer"`` (lokal ist neuer als die Freigabe) oder ``"unklar"``."""
    a, b = _schluessel(lokal, modus), _schluessel(neu, modus)
    if not a or not b:
        return "unklar"
    if b > a:
        return "neu"
    if b < a:
        return "neuer"
    if modus == "tag":
        # Die ganze Marke ist die Fassung: Was hinter der Zahl steht, unterscheidet Fassungen (etaHEN "2.5B" -> "2.5C", "v0.1b"), es sei
        # denn, beide Reste sind Bau-Kennungen (Commit-Kuerzel wie bei "0.1.5-915a65e") - die sagen nichts ueber neuer oder aelter.
        rest_a, rest_b = _zerlegen(lokal)[1], _zerlegen(neu)[1]
        if rest_a == rest_b or (_BAUKENNUNG.fullmatch(rest_a) and _BAUKENNUNG.fullmatch(rest_b)):
            return "aktuell"
        return "unklar"
    if modus != "zahl":
        return "aktuell"
    return "aktuell" if _zerlegen(lokal)[1] == _zerlegen(neu)[1] else "unklar"


def datei_schluessel(dateiname: str) -> tuple[Any, ...]:
    """Sortierschluessel fuer Dateien desselben Musters - die neueste liegt am Ende.

    Ersetzt die Sortierung nach ``_v<Zahl>``: Auch ``ps5upload-6.7.3.elf`` (kein ``_v``), ``1.7beta4`` und
    ``0.9.0-beta2`` ordnen sich richtig (``6.10.0`` hinter ``6.9.0``, Vorabfassung unter der fertigen). Ohne lesbare
    Fassung entscheidet der Name.
    """
    stamm = os.path.basename(dateiname)
    schluessel = fassungsschluessel(fassung_aus_datei(stamm))
    if schluessel:
        return (1, schluessel, stamm.lower())
    return (0, ((0,) * _STELLEN, 0, 0, 0, 0, 0), stamm.lower())


# ---------------------------------------------------------------------------
# Freigaben deuten
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class Anhang:
    name: str
    groesse: int = 0
    digest: str = ""
    adresse: str = ""


@dataclass(frozen=True)
class Freigabe:
    tag: str
    name: str = ""
    vorab: bool = False
    entwurf: bool = False
    datum: str = ""
    seite: str = ""
    anhaenge: tuple[Anhang, ...] = ()


def _ist_liste(roh: "str | bytes | list") -> bool:
    if isinstance(roh, list):
        return True
    try:
        return isinstance(json.loads(roh), list)
    except (ValueError, TypeError, RecursionError):
        # RecursionError: "[[[[..." tiefer als der Stapel (Gesamtpruefung 22.12.2026: flog aus ``pruefen`` bis in den Aufrufer;
        # jetzt ist es eine Antwort, die sich nicht lesen laesst - MELDUNG_ANTWORT).
        return False


def freigaben_lesen(roh: "str | bytes | list") -> list[Freigabe]:
    """Liest die Antwort von GitHub oder Forgejo (Codeberg) - oder den gekuerzten Zwischenspeicher.

    Beide Schnittstellen nennen die Felder gleich. Unbrauchbares wird uebersprungen, nie geworfen.
    """
    if isinstance(roh, (str, bytes, bytearray)):
        try:
            daten = json.loads(roh)
        except (ValueError, TypeError, RecursionError):
            return []
    else:
        daten = roh
    if not isinstance(daten, list):
        return []
    erg: list[Freigabe] = []
    for eintrag in daten:
        if not isinstance(eintrag, dict):
            continue
        tag = eintrag.get("tag_name") or eintrag.get("tag")
        if not tag:
            continue
        anhaenge = []
        roh_anhaenge = eintrag.get("assets") or eintrag.get("anhaenge") or []
        if not isinstance(roh_anhaenge, (list, tuple)):
            # (Gesamtpruefung 22.12.2026: ``"assets": 5`` oder ``true`` warf TypeError - aus der Antwort der Schnittstelle
            # wie aus dem eigenen Zwischenspeicher mit ``"anhaenge": 5``, und ``pruefen`` reichte ihn an den Aufrufer weiter.)
            # Die Freigabe bleibt, nur ohne Anhaenge - wie schon bisher bei einem Text oder Objekt an dieser Stelle.
            roh_anhaenge = []
        for a in roh_anhaenge:
            if isinstance(a, dict) and a.get("name"):
                try:
                    groesse = int(a.get("size") or a.get("groesse") or 0)
                except (TypeError, ValueError, OverflowError):       # ``Infinity`` im JSON: ``int`` wirft ``OverflowError`` (Runde 7, N1)
                    groesse = 0
                anhaenge.append(Anhang(
                    name=str(a["name"]), groesse=groesse, digest=str(a.get("digest") or ""),
                    adresse=str(a.get("browser_download_url") or a.get("adresse") or "")))
        erg.append(Freigabe(
            tag=str(tag), name=str(eintrag.get("name") or ""),
            vorab=bool(eintrag.get("prerelease") or eintrag.get("vorab")),
            entwurf=bool(eintrag.get("draft") or eintrag.get("entwurf")),
            datum=str(eintrag.get("published_at") or eintrag.get("datum") or "")[:10],
            seite=str(eintrag.get("html_url") or eintrag.get("seite") or ""),
            anhaenge=tuple(anhaenge)))
    return erg


def freigaben_als_daten(freigaben: list[Freigabe]) -> list[dict]:
    """Die gekuerzte Form fuer den Zwischenspeicher (nur, was gebraucht wird)."""
    return [{"tag": f.tag, "name": f.name, "vorab": f.vorab, "entwurf": f.entwurf, "datum": f.datum, "seite": f.seite,
             "anhaenge": [{"name": a.name, "groesse": a.groesse, "digest": a.digest, "adresse": a.adresse}
                          for a in f.anhaenge]} for f in freigaben]


def freigaben_als_roh(freigaben: list[Freigabe]) -> list[dict]:
    """Die Form der Releases-Schnittstelle - fuer ``ampr_updates.angebote_lesen``."""
    return [{"tag_name": f.tag, "name": f.name, "prerelease": f.vorab, "draft": f.entwurf, "published_at": f.datum,
             "html_url": f.seite,
             "assets": [{"name": a.name, "size": a.groesse, "digest": a.digest, "browser_download_url": a.adresse}
                        for a in f.anhaenge]} for f in freigaben]


#: Die Freigaben-Seite eines GitHub-Projekts und die Dateiliste einer Freigabe darin - die Webseite, nicht die Schnittstelle. Sie zaehlt
#: nicht gegen die 60 Anfragen je Stunde (gemessen 26.12.2026: beide antworteten mit 200, waehrend die Schnittstelle 60 von 60
#: verbraucht meldete).
_WEBSEITE_FREIGABEN = "https://github.com/%s/releases"
_WEBSEITE_DATEIEN = "https://github.com/%s/releases/expanded_assets/%s"
#: Mehr liest niemand von einer dieser Seiten (gemessen 26.12.2026: 440 KB bzw. 15 KB).
_WEBSEITE_GRENZE = 8 * 1024 * 1024
_WEBSEITE_ABSCHNITT = re.compile(r'<section\b[^>]*\bid="release-([^"]+)"[^>]*>')
_WEBSEITE_DATUM = re.compile(r'<relative-time\b[^>]*\bdatetime="(\d{4}-\d{2}-\d{2}[^"]*)"')
_WEBSEITE_VORAB = re.compile(r">\s*Pre-release\s*<")
_WEBSEITE_SUMME = re.compile(r"\bsha256:[0-9a-f]{64}\b")


def webseite_freigaben_lesen(seite: str, repo: str) -> list[dict]:
    """Die Freigaben aus der Webseite ``github.com/<repo>/releases`` - Form der Releases-Schnittstelle, noch ohne Anhaenge; rein, ohne Netz.

    Reihenfolge, Datum und Vorabkennzeichen stimmen mit der Schnittstelle ueberein (verglichen am 26.12.2026). Das Kennzeichen zaehlt nur
    im Kopf der Freigabe, also vor dem Datum: Dahinter steht der frei geschriebene Text des Autors.
    """
    treffer = list(_WEBSEITE_ABSCHNITT.finditer(seite))
    erg: list[dict] = []
    for nr, anfang in enumerate(treffer):
        ende = treffer[nr + 1].start() if nr + 1 < len(treffer) else len(seite)
        abschnitt = seite[anfang.end():ende]
        datum = _WEBSEITE_DATUM.search(abschnitt)
        kopf = abschnitt[:datum.start()] if datum else ""
        marke = html.unescape(anfang.group(1))
        erg.append({"tag_name": marke, "name": marke, "draft": False, "prerelease": bool(_WEBSEITE_VORAB.search(kopf)),
                    "published_at": datum.group(1) if datum else "",
                    "html_url": "https://github.com/%s/releases/tag/%s" % (repo, urllib.parse.quote(marke)), "assets": []})
    return erg


def webseite_dateien_lesen(seite: str, repo: str, marke: str) -> list[dict]:
    """Die Anhaenge einer Freigabe aus ihrer Dateiliste auf der Webseite - Form der Releases-Schnittstelle; rein, ohne Netz.

    Nur Dateien genau dieser Freigabe und nur mit SHA-256: Ohne Pruefsumme liesse sich die geladene Datei nicht pruefen. Die Groesse
    steht dort gerundet ("321 MB") und bleibt deshalb weg.
    """
    vorn = "/%s/releases/download/%s/" % (repo, urllib.parse.quote(marke))
    verweis = re.compile(r'\bhref="%s([^"/?#]+)"' % re.escape(html.escape(vorn)), re.IGNORECASE)
    erg: list[dict] = []
    for zeile in re.split(r"<li\b", seite)[1:]:
        datei, summe = verweis.search(zeile), _WEBSEITE_SUMME.search(zeile)
        if datei is None or summe is None:
            continue
        teil = html.unescape(datei.group(1))
        erg.append({"name": urllib.parse.unquote(teil), "size": 0, "digest": summe.group(0),
                    "browser_download_url": "https://github.com" + vorn + teil})
    return erg


def quelle_zerlegen(quelle: str) -> tuple[str, str]:
    """``("github", "owner/repo")``, ``("codeberg", "owner/repo")`` bzw. ``("spiegel", "Name@owner/repo")``; ``("", "")`` ohne
    Quelle."""
    quelle = str(quelle or "").strip()
    if not quelle:
        return "", ""
    if quelle.startswith("codeberg:"):
        return "codeberg", quelle[len("codeberg:"):]
    if quelle.startswith(SPIEGEL_PRAEFIX):
        return "spiegel", quelle[len(SPIEGEL_PRAEFIX):]
    return "github", quelle


def _spiegel_teile(quelle: str) -> tuple[str, str]:
    """``("Name", "owner/repo")`` einer Spiegel-Quelle; ``("", "")``, wenn es keine ist oder ein Teil nicht passt."""
    art, rest = quelle_zerlegen(quelle)
    name, _, repo = rest.partition("@")
    if art != "spiegel" or not _SPIEGEL_NAME.fullmatch(name) or not _REPO.fullmatch(repo):
        return "", ""
    return name, repo


def seite_der_quelle(quelle: str) -> str:
    """Die Freigaben-Seite im Browser (``""`` ohne Quelle) - beim Spiegel die des Autors."""
    art, repo = quelle_zerlegen(quelle)
    if art == "spiegel":
        repo = _spiegel_teile(quelle)[1]
        return _SEITEN["github"] % repo if repo else ""
    return _SEITEN[art] % repo if art else ""


def adresse_der_quelle(quelle: str, anzahl: int = FREIGABEN_JE_QUELLE) -> str:
    """Die Adresse der Schnittstelle (``""`` ohne Quelle); ``anzahl`` Freigaben je Antwort (GitHub hoechstens 100). Beim Spiegel die
    Liste ``payloads.json`` - fuer alle Spiegel-Quellen dieselbe."""
    art, repo = quelle_zerlegen(quelle)
    if art == "spiegel":
        return SPIEGEL_ADRESSE if _spiegel_teile(quelle)[1] else ""
    return _ADRESSEN[art] % (repo, max(1, min(int(anzahl), 100))) if art else ""


def spiegel_als_freigaben(liste: Any, quelle: str) -> "list[dict] | None":
    """Der Eintrag einer Spiegel-Quelle aus ``payloads.json`` in der Form der Releases-Schnittstelle (eine Freigabe, ein Anhang) - rein,
    ohne Netz. ``None``, wenn die Liste keinen Eintrag dieses Namens hat; ``[]``, wenn der Eintrag nicht brauchbar ist.

    Brauchbar ist nur ein Eintrag, dessen ``source_direct`` eine Freigabe-Datei genau des Repos der Quelle ist
    (``https://github.com/<owner>/<repo>/releases/download/<Marke>/<Anhang>``), mit einer SHA-256 als ``checksum`` und ohne
    ``extract_file`` (dann ist die Freigabe ein Archiv). Marke und Anhang kommen aus dieser Adresse, nicht aus ``version`` oder
    ``filename`` des Spiegels: Verglichen und geladen wird, was der Autor veroeffentlicht hat.
    """
    name, repo = _spiegel_teile(quelle)
    if not name or not isinstance(liste, list):
        return None
    eintrag = next((e for e in liste if isinstance(e, dict) and e.get("name") == name), None)
    if eintrag is None:
        return None
    adresse = str(eintrag.get("source_direct") or "")
    vorn = "https://github.com/%s/releases/download/" % repo
    if not adresse.startswith(vorn) or eintrag.get("extract_file"):
        return []
    marke, _, anhang = adresse[len(vorn):].partition("/")
    marke, anhang = urllib.parse.unquote(marke), urllib.parse.unquote(anhang)
    pruefsumme = str(eintrag.get("checksum") or "")
    if not marke or not anhang or "/" in anhang or "\\" in anhang or not _HEX64.fullmatch(pruefsumme):
        return []
    return [{"tag_name": marke, "name": marke, "prerelease": False, "draft": False,
             "published_at": str(eintrag.get("last_update") or "")[:10],
             "html_url": "https://github.com/%s/releases/tag/%s" % (repo, urllib.parse.quote(marke)),
             "assets": [{"name": anhang, "size": 0, "digest": "sha256:" + pruefsumme.lower(), "browser_download_url": adresse}]}]


# ---------------------------------------------------------------------------
# Die Tabelle
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class Datei:
    """Ein Anhang der Freigabe und der Name, unter dem er abgelegt wird (``{f}`` = die Fassung)."""
    anhang: str
    ziel: str
    orte: tuple[str, ...] = (ORT_PAYLOADS,)


@dataclass(frozen=True)
class Werkzeug:
    schluessel: str
    name: str
    gruppe: str
    quelle: str = ""
    #: Wo die mitgelieferte Fassung liegt: ``ordner`` (bei Dateien der Bestandsordner, bei Werkzeugordnern ein Glob
    #: unter der Programmwurzel) und ``muster`` (Glob der Dateien darin).
    ordner: str = ORT_PAYLOADS
    muster: str = ""
    ausschluss: str = ""
    dateien: tuple[Datei, ...] = ()
    #: Auch als Vorabfassung gekennzeichnete Freigaben gelten.
    vorab: bool = False
    #: Wie Fassungen gelesen und verglichen werden: ``zahl``, ``nur_zahl`` (Stufe im Dateinamen ist Namensbestandteil),
    #: ``tag`` (die ganze Marke), ``rc``, ``datum8``, ``datum``.
    modus: str = "zahl"
    art: str = ART_DATEI
    #: Schluessel eines Hinweistextes (``updates.hinweis_*``).
    hinweis: str = ""
    #: Wie die mitgelieferte Fassung gelesen wird, wenn nicht aus Dateinamen: ``fest:<Fassung>``, ``ordnername`` oder
    #: ``ordnername:<Glob>``, ``json:<Datei>:<Feld>``, ``text:<Datei>:<Regex>``.
    lokal: str = ""
    #: Vorlage ``praefix{f}suffix`` zum Lesen der Fassung im Modus ``tag`` (sonst die erste Datei der Tabelle).
    vorlage: str = ""
    #: Link, wenn die Quelle nicht die Freigaben-Seite ist.
    seite: str = ""
    #: Das Programm bleibt bei der mitgelieferten, geprueften Datei - in seinen festen Abläufen (Namen in
    #: ``payload_versand``/``_FTPSRV_PAYLOAD_NAME``/``_KLOG_PAYLOAD``), in der Dienstetabelle und bei "Ausgewaehltes
    #: starten". Eine geholte neuere Fassung liegt nur in der Schnellauswahl zum Senden bereit (:func:`ist_fest`).
    #: Gilt fuer ftpsrv und klogsrv. elfldr gehoert seit dem 19.12.2026 nicht mehr dazu (Nutzer: "Es soll bitte immer
    #: die aktuellste version genutzt werden"): Tabelle, Start und Nachladen nehmen die neueste vorhandene Datei,
    #: mitgeliefert oder geholt (``_elfldr_payload_path`` im Hauptmodul) - weiter alle dieselbe.
    fest: bool = False
    #: Text, der vor dem Lesen der Fassung aus der Marke gestrichen wird (seit 20.12.2026 fuer kstuff-ng-p2k: Marke
    #: ``v1.05-p2k.2``, Anhang ``kstuff-ng-p2k-1.05.2.elf`` - ohne ``-p2k`` liest der Modus ``zahl`` ``1.05.2``).
    marke_ohne: str = ""
    #: Marken, die der Autor falsch gesetzt hat, und wie sie zu lesen sind: ``((falsch, richtig), ...)``. Seit 24.12.2026 fuer
    #: ShadowMountPlus: Die Freigabe "ShadowMountPlus 1.7beta13b" traegt die Marke ``1.17beta13b`` - als Zahl gelesen laege sie
    #: ueber jeder 1.7 und wuerde fuer immer als "neu" angeboten.
    marke_statt: tuple[tuple[str, str], ...] = ()


def _marke(w: Werkzeug, freigabe: "Freigabe") -> str:
    """Die Marke einer Freigabe, wie sie fuer dieses Werkzeug gelesen wird (:attr:`Werkzeug.marke_statt`,
    :attr:`Werkzeug.marke_ohne`)."""
    marke = dict(w.marke_statt).get(freigabe.tag, freigabe.tag)
    return marke.replace(w.marke_ohne, "") if w.marke_ohne else marke


def _d(anhang: str, ziel: str = "", *orte: str) -> Datei:
    return Datei(anhang, ziel or anhang, tuple(orte) if orte else (ORT_PAYLOADS,))


def _p(schluessel: str, name: str, quelle: str, muster: str, *dateien: Datei, **opt: Any) -> Werkzeug:
    return Werkzeug(schluessel, name, opt.pop("gruppe", GRUPPE_PAYLOAD), quelle, muster=muster,
                    dateien=tuple(dateien), **opt)


def _hinweis(schluessel: str, name: str, quelle: str, muster: str, hinweis: str, **opt: Any) -> Werkzeug:
    return Werkzeug(schluessel, name, opt.pop("gruppe", GRUPPE_PAYLOAD), quelle, muster=muster, art=ART_HINWEIS,
                    hinweis=hinweis, **opt)


def _ohne(schluessel: str, name: str, muster: str, hinweis: str, **opt: Any) -> Werkzeug:
    return Werkzeug(schluessel, name, opt.pop("gruppe", GRUPPE_PAYLOAD), "", muster=muster, art=ART_KEINE,
                    hinweis=hinweis, **opt)


WERKZEUGE: tuple[Werkzeug, ...] = (
    # --- Payloads: je Eintrag eine Quelle, der Anhang ersetzt sich 1:1 -----------------------------------------
    _p("elfldr", "elfldr", "ps5-payload-dev/elfldr", "elfldr-ps5_v*.elf",
       _d("elfldr-ps5.elf", "elfldr-ps5_v{f}.elf")),
    _p("ftpsrv", "ftpsrv", "ps5-payload-dev/ftpsrv", "ftpsrv-ps5_v*.elf",
       _d("ftpsrv-ps5.elf", "ftpsrv-ps5_v{f}.elf"), ausschluss="-ng", hinweis="updates.hinweis_fest", fest=True),
    _p("klogsrv", "klogsrv", "ps5-payload-dev/klogsrv", "klogsrv-ps5_v*.elf",
       _d("klogsrv-ps5.elf", "klogsrv-ps5_v{f}.elf"), hinweis="updates.hinweis_fest", fest=True),
    _p("websrv", "websrv", "ps5-payload-dev/websrv", "websrv-ps5_v*.elf", _d("websrv-ps5.elf", "websrv-ps5_v{f}.elf")),
    _p("shsrv", "shsrv", "ps5-payload-dev/shsrv", "shsrv-ps5_v*.elf", _d("shsrv-ps5.elf", "shsrv-ps5_v{f}.elf")),
    _p("gdbsrv", "gdbsrv", "ps5-payload-dev/gdbsrv", "gdbsrv-ps5_v*.elf", _d("gdbsrv-ps5.elf", "gdbsrv-ps5_v{f}.elf")),
    _hinweis("offact", "OffAct", "ps5-payload-dev/offact", "OffAct_v*.elf", "updates.hinweis_archiv"),
    _p("pkgmgr", "PKG Manager", "itsPLK/ps5-pkg-manager", "pkgmgr_v*.elf",
       _d("pkg-manager_v{f}.elf", "pkgmgr_v{f}.elf")),
    _p("pldmgr", "Payload Manager", "itsPLK/ps5-payload-manager", "pldmgr_v*.elf", _d("pldmgr_v{f}.elf")),
    _p("lapy", "Lapy JB Daemon", "itsPLK/PS5-Lapy-JB-Daemon", "lapy_jb_daemon-v*.elf",
       _d("lapy_jb_daemon-v{f}.elf")),
    _p("unified-autoloader", "Unified Autoloader", "itsPLK/ps5-unified-autoloader", "ps5-unified-autoloader-v*.elf",
       _d("ps5-unified-autoloader-v{f}.elf"), modus="tag"),
    _p("ps5upload", "PS5Upload", "phantomptr/ps5upload", "ps5upload-*.elf", _d("ps5upload-{f}.elf")),
    _p("app-dumper", "PS5 App Dumper", "EchoStretch/ps5-app-dumper", "ps5-app-dumper_v*.elf",
       _d("ps5-app-dumper_v{f}.elf")),
    _hinweis("dump-installer", "Dump Installer", "EchoStretch/dump_installer", "dump_installer_v*.elf",
             "updates.hinweis_archiv"),
    _p("kstuff-lite", "kstuff-lite (EchoStretch)", "EchoStretch/kstuff-lite", "kstuff_lite_v*_EchoStretch.elf",
       _d("kstuff.elf", "kstuff_lite_v{f}_Beta_EchoStretch.elf"), modus="nur_zahl"),
    _p("shadowmountplus", "ShadowMount+", "drakmor/ShadowMountPlus", "shadowmountplus_v*.elf",
       _d("shadowmountplus.elf", "shadowmountplus_v{f}.elf"), vorab=True, hinweis="updates.hinweis_vorab",
       marke_statt=(("1.17beta13b", "1.7beta13b"),)),
    _p("nanodns", "nanoDNS", "drakmor/nanoDNS", "nanodns_v*.elf", _d("nanodns.elf", "nanodns_v{f}.elf")),
    _p("hwinfo", "ps5-hwinfo", "drakmor/ps5-hwinfo", "ps5-hwinfo-*_v*.elf",
       _d("hwinfo_sysinfo.elf", "ps5-hwinfo-sysinfo_v{f}.elf"), _d("hwinfo_bench.elf", "ps5-hwinfo-bench_v{f}.elf")),
    _p("zftpd", "zftpd", "seregonwar/zftpd", "zftpd-ps5-v*.elf",
       _d("zftpd-ps5-v{f}.elf"), _d("zftpd-ps5-zhttp-v{f}.elf")),
    _p("ps5debug", "ps5debug-NG", "Pharaoh2k/ps5debug-NG", "ps5debug-NG_v*.elf", _d("ps5debug-NG_v{f}.elf")),
    # Seit 1.06 (26.12.2026) zwei Dateien je Freigabe: ``kstuff.elf`` bis Firmware 13.60, ``kstuff-14xx.elf`` nur fuer 14.00 bis 14.42.
    # Deshalb die Freigaben-Seite des Autors statt des Spiegels von itsPLK - der nennt je Eintrag nur eine Datei.
    _p("kstuff-ng", "kstuff-ng", "EchoStretch/kstuff-ng", "kstuff-ng_v*.elf",
       _d("kstuff.elf", "kstuff-ng_v{f}.elf"), _d("kstuff-14xx.elf", "kstuff-ng_v{f}_14xx.elf"), hinweis="updates.hinweis_kstuff_ng"),
    # Seit 20.12.2026 (Nutzer): gehaerteter Fork von EchoStretch/kstuff-ng. Marke ``v1.05-p2k.2``, Anhang ``kstuff-ng-p2k-1.05.2.elf``.
    _p("kstuff-ng-p2k", "kstuff-ng-p2k", "Pharaoh2k/kstuff-ng-p2k", "kstuff-ng-p2k_v*.elf",
       _d("kstuff-ng-p2k-{f}.elf", "kstuff-ng-p2k_v{f}.elf"), marke_ohne="-p2k"),
    _p("prosperomgr", "Prospero Manager", "notmaj0r/ProsperoMgr", "ProsperoMgr_v*.elf",
       _d("ProsperoMgr.elf", "ProsperoMgr_v{f}.elf")),
    _p("cheatrunner", "CheatRunner", "notmaj0r/CheatRunner", "CheatRunner_v*.elf",
       _d("CheatRunner.elf", "CheatRunner_v{f}.elf")),
    _p("smplusgui", "SMPlusGui", "KarnerF/SMPlusGui", "SMPlusGui_v*.elf", _d("SMPlusGui_v{f}.elf")),
    _p("backpork", "BackPork", "BestPig/BackPork", "ps5-backpork_v*.elf",
       _d("ps5-backpork.elf", "ps5-backpork_v{f}.elf")),
    _p("aria2", "aria2 (PS5)", "owendswang/ps5-aria2", "aria2-v*.elf", _d("aria2-v{f}.elf")),
    _p("web-file-mgr", "Web File Manager", "owendswang/ps5-web-file-manager", "web-file-mgr-v*.elf",
       _d("web-file-mgr-v{f}.elf")),
    # Seit v0.3 heissen die Anhaenge beim Autor "syslang-<Sprache>-v<Fassung>.elf" (bis v0.2.1 mit "ps5-" davor); hier bleibt der Name
    # des Ordners. Ohne die Umbenennung galt v0.3 als unlesbar (Gesamtpruefung 27.11.2026).
    _p("syslang", "ps5-syslang (Deutsch)", "owendswang/ps5-syslang", "ps5-syslang-de-v*.elf",
       _d("syslang-de-v{f}.elf", "ps5-syslang-de-v{f}.elf")),
    _p("self-pager", "ps5-self-pager", "idlesauce/ps5-self-pager", "ps5-self-pager-*_v*.elf",
       *[_d("ps5-self-pager-%s.elf" % teil, "ps5-self-pager-%s_v{f}.elf" % teil)
         for teil in ("full-system", "game", "shellcore", "system-common-lib")]),
    _p("game-compressor", "Game Compressor", "juma-sayeh/PS5-Game-Compressor", "game-compressor_v*.elf",
       _d("game-compressor.elf", "game-compressor_v{f}.elf")),
    _p("ps4mount", "PS4Mount", "gasb07/ps4mount", "ps4mount_v*.elf", _d("ps4mount.elf", "ps4mount_v{f}.elf")),
    _p("neo-manager", "NeoEnabler", "gasb07/NeoEnabler", "neo-manager_v*.elf",
       _d("neo-manager.elf", "neo-manager_v{f}.elf")),
    _p("kraken-mount", "Kraken Mount", "quer3q/kraken-mount", "kraken-mount_v*.elf",
       _d("kraken-mount.elf", "kraken-mount_v{f}.elf")),
    # Dump Forge (quer3q, GPL-3.0-or-later): beim Autor ``ps5-dump-forge-<Fassung>-ps5.elf`` (neben den PC-Fassungen
    # und ``SHA256SUMS``); hier auf das Namensschema des Ordners umbenannt.
    _p("dump-forge", "Dump Forge", "quer3q/ps5-dump-forge", "ps5-dump-forge_v*.elf",
       _d("ps5-dump-forge-{f}-ps5.elf", "ps5-dump-forge_v{f}.elf")),
    # Seit 23.11.2026 (Nutzerwunsch): NTFS Browser, NoUpdate, Linux Flasher, PS5 Cleanup - je ein Anhang, beim Autor ohne Fassung
    # im Namen (ausser PS5 Cleanup); hier auf das Namensschema des Ordners umbenannt.
    _p("ntfs-browser", "NTFS Browser", "abcde6543/PS5-NTFS-BROWSER", "ntfs-browser_v*.elf",
       _d("ntfs-browser.elf", "ntfs-browser_v{f}.elf")),
    # Projekt und Konto des Autors gibt es auf GitHub nicht mehr (geprueft 30.12.2026) - jede Suche meldete bis dahin einen Fehler.
    _ohne("noupdate", "NoUpdate", "NoUpdate_v*.elf", "updates.hinweis_projekt_weg"),
    _p("linux-flasher", "Linux Flasher", "abrocoma/PS5-Linux-Flasher", "Linux_Flasher_v*.elf",
       _d("Linux_Flasher.elf", "Linux_Flasher_v{f}.elf")),
    _p("ps5cleanup", "PS5 Cleanup", "xXBneutzerNameXx/PS5-Cleanup", "ps5cleanup_v*.elf", _d("ps5cleanup_v{f}.elf")),
    _p("anypad", "AnyPad PS5", "codeberg:elmonomalva0/Any-Pad-ps5", "AnyPad-PS5-*.elf", _d("AnyPad-PS5-{f}.elf"),
       vorab=True, hinweis="updates.hinweis_vorab"),
    # Bleibt auf 0.9.0 (Nutzer 10.12.2026): Die neueren Freigaben 1.0.0-beta* sind nicht quelloffen und nennen keine Lizenz.
    _ohne("onionhen", "OnionHEN", "OnionHEN_v*.elf", "updates.hinweis_bleibt", seite=_SEITEN["github"] % "aydencharles/onionHEN"),
    # --- Seit 03.12.2026 aus dem itsPLK-Spiegel (``spiegel:<Name>@<Repo des Autors>``): Die Fassung steht in dessen Liste, geladen wird
    # die Datei des Autors. Keine Anfrage an die GitHub-Schnittstelle - die Tabelle bliebe sonst nicht unter 60 je Stunde. Die Zielnamen
    # folgen den Dateinamen des Spiegels (``werkzeugstaende`` gleicht so ohne Sonderfall ab). Modus "tag", wo die Marke keine Punktzahl traegt oder einen Buchstaben
    # hinter der Zahl ("v4", "v0.1b", "2.5B", die Lauf-Nummer "38108724867").
    _p("disk-space-analyzer", "PS5 Disk Space Analyzer", "spiegel:ps5-disk-space-analyzer@igorwojda/ps5-disk-space-analyzer",
       "ps5-disk-space-analyzer_v*.elf", _d("disk-space-analyzer-v{f}.elf", "ps5-disk-space-analyzer_v{f}.elf"),
       hinweis="updates.hinweis_spiegel"),
    _p("ps5save", "PS5Save", "spiegel:PS5Save@heni0xyz/PS5Save", "PS5Save_v*.elf", _d("backup.elf", "PS5Save_v{f}.elf"),
       modus="tag", hinweis="updates.hinweis_spiegel"),
    _p("prefbar", "PrefBar", "spiegel:PrefBar@X1NONs/PrefBar", "PrefBar_v*.elf", _d("Prefbar_V{f}.elf", "PrefBar_v{f}.elf"),
       hinweis="updates.hinweis_spiegel"),
    _p("orbit-play", "Orbit Play (PS5-Helfer)", "spiegel:orbit-play-ps5@saawant12/orbit-play-ps5", "orbit-play-ps5_v*.elf",
       _d("orbit-play-{f}-ps5.elf", "orbit-play-ps5_v{f}.elf"), hinweis="updates.hinweis_spiegel"),
    _p("liveshell", "LiveShell", "spiegel:LiveShell@ZiZc3/LiveShell", "LiveShell_v*.elf", _d("liveshell.elf", "LiveShell_v{f}.elf"),
       hinweis="updates.hinweis_spiegel"),
    _p("browser-fullscreen", "PS5 Web Browser Fullscreen",
       "spiegel:ps5-web-browser-fullscreen@owendswang/ps5-web-browser-fullscreen", "ps5-web-browser-fullscreen_v*.elf",
       _d("web-browser-fullscreen-v{f}.elf", "ps5-web-browser-fullscreen_v{f}.elf"), modus="tag", hinweis="updates.hinweis_spiegel"),
    _p("smbd", "ps5-smbd", "spiegel:ps5-smbd@Marice/ps5-smbd", "ps5-smbd_v*.elf", _d("ps5-smbd.elf", "ps5-smbd_v{f}.elf"),
       hinweis="updates.hinweis_spiegel"),
    _p("welcomehub", "WelcomeHub Activator", "spiegel:WelcomeHubActivator@ghost1372/WelcomeHubActivator",
       "WelcomeHubActivator_v*.elf", _d("WelcomeHubActivator-v{f}.elf", "WelcomeHubActivator_v{f}.elf"),
       hinweis="updates.hinweis_spiegel"),
    _p("homeassistant", "ps5-homeassistant", "spiegel:ps5-homeassistant@Marice/ps5-homeassistant", "ps5-homeassistant_v*.elf",
       _d("ps5-homeassistant.elf", "ps5-homeassistant_v{f}.elf"), hinweis="updates.hinweis_spiegel"),
    _p("exporter", "ps5-exporter", "spiegel:ps5-exporter@Marice/ps5-exporter", "ps5-exporter_v*.elf",
       _d("ps5-exporter.elf", "ps5-exporter_v{f}.elf"), hinweis="updates.hinweis_spiegel"),
    _p("ps-patch-system", "PS Patch System (Loader)", "spiegel:ps-patch-system@illusionyy/ps-patch-system",
       "ps-patch-system_*.elf", _d("patch-bundle-loader-prospero.elf", "ps-patch-system_{f}.elf"), modus="tag",
       hinweis="updates.hinweis_spiegel"),
    # Bleibt auf 2.5B (01.01.2027): 3.0B ist laut Autor eine Beta, ihr kstuff gilt nur fuer Firmware 14.00 bis 14.42, und sie warnt vor
    # Abstuerzen und Datenverlust im Ruhemodus. Bis 13.60 raet er selbst zu 2.5B - ein Austausch naehme den meisten die passende Datei.
    _ohne("etahen", "etaHEN", "etaHEN-*.elf", "updates.hinweis_etahen", modus="tag", seite=_SEITEN["github"] % "etaHEN/etaHEN"),
    # Bleibt auf 1.4 (Nutzer 25.12.2026): Die v1.5 auf GitHub ist aus dem oeffentlichen Quelltext gebaut, in dem der HMAC-Schluessel nur
    # aus Nullen besteht (nachgerechnet: Die Signatur ihrer auth.dat passt zum Nullschluessel, die der 1.4 nicht). Das Projekt liegt
    # laut README jetzt auf git.etawen.dev; diese Seite fragt das Programm nicht ab.
    _ohne("np-fake-signin", "NP Fake Signin", "np-fake-signin-v*.elf", "updates.hinweis_bleibt",
          seite="https://git.etawen.dev/earthonion/np-fake-signin/releases"),
    _p("garlic-savemgr", "garlic-savemgr", "earthonion/garlic-savemgr", "garlic-savemgr_v*.elf",
       _d("garlic-savemgr.elf", "garlic-savemgr_v{f}.elf")),
    _p("garlic-worker", "garlic-worker", "earthonion/garlic-worker", "garlic-worker-ps5_*.elf",
       _d("garlic-worker-ps5.elf", "garlic-worker-ps5_{f}.elf"), modus="datum", hinweis="updates.hinweis_datum"),
    # Seit v0.2.0 (21.10.2026) traegt die Marke eine Punktzahl und der Hauptanhang heisst "PoorDS4.elf"; bis rc51 hiess er
    # "PoorDS4rc51.elf" und die Marke "v0.1.0-rc51" (Modus "rc" - der sah die 0.2.0 nicht, die Datei blieb einen Monat liegen).
    _p("poords4", "PoorDS4", "ItsBlurf/PoorDS4", "PoorDS4_v*.elf",
       _d("PoorDS4.elf", "PoorDS4_v{f}.elf"), _d("PoorDS4-status.elf", "PoorDS4-status_v{f}.elf"),
       _d("PoorDS4-stop.elf", "PoorDS4-stop_v{f}.elf")),
    _p("memdbg", "MemDBG", "seregonwar/MemDBG", "MemDBG-ps5_nightly-*.elf",
       _d("MemDBG-ps5.elf", "MemDBG-ps5_nightly-{f}.elf"), modus="datum8", hinweis="updates.hinweis_datum"),
    # Agent und PIN-Anzeige kommen aus demselben Archiv ("actremotelink_agent_v2.0.elf", "..._pin_notify_v2.0.elf").
    _hinweis("actremotelink", "ActRemoteLink", "francoataffarel/ActRemoteLink", "actremotelink_*_v*.elf",
             "updates.hinweis_archiv"),
    _hinweis("unjail", "unjail-ps5app-payload", "SvenGDK/unjail-ps5app-payload", "unjail-ps5app-payload.elf",
             "updates.hinweis_ordner_fassung", lokal="ordnername:helloworld/unjail-ps5app-payload-*"),
    # Die Zahlen im Dateinamen (13.60-1.00) sind Firmware und Plugin-Fassung, keine Fassung der Freigabe. Das Repo hat weder
    # Freigaben noch Tags (geprueft 23.11.2026): Seit dem 23.11.2026 nur der Link, keine Anfrage - jede Abfrage kostete eine der 60
    # Anfragen je Stunde, die GitHub ohne Anmeldung erlaubt, und brachte nie ein Ergebnis.
    _ohne("dpiv2", "DPI v2 (OnionHEN-Plugin)", "dpiv2-*.elf", "updates.hinweis_ohne_freigabe", lokal="fest:",
          seite=_SEITEN["github"] % "OnionBuddies/onionHEN-dpiv2-plugin"),
    _ohne("byepervisor", "Byepervisor Reborn", "byepervisor_reborn.elf",
          "updates.hinweis_ohne_freigabe", seite=_SEITEN["github"] % "drakmor/Byepervisor-Reborn"),
    _ohne("kstuff-drakmor", "kstuff-lite (drakmor, Testfassung)", "kstuff_v*-fpkg-dr-test*.elf",
          "updates.hinweis_testfassung", seite=_SEITEN["github"] % "drakmor/kstuff-lite"),
    _ohne("bdj-unpatch", "Y2JB-P2JB bdj_unpatch", "bdj_unpatch_*.elf", "updates.hinweis_paket",
          seite=_SEITEN["github"] % "owendswang/Y2JB-P2JB-bdj_unpatch"),
    # Quelle seit 26.11.2026 belegt: drakmor/ftpsrv (Fork von ps5-payload-dev/ftpsrv), seit 26.12.2026 "1.16.2-ng" (beim Autor als
    # Vorabfassung gekennzeichnet) - der Digest des Anhangs "ftpsrv-ps5.elf" ist die SHA-256 der mitgelieferten Datei. Ohne Anfrage (nur
    # Link): Das Programm sendet genau diese Datei (``_FTPSRV_PAYLOAD_NAME``), ein Austausch ist Handarbeit.
    _ohne("ftpsrv-ng", "ftpsrv (-ng-Fork)", "ftpsrv-ps5_v*-ng*.elf", "updates.hinweis_festgelegt",
          seite=_SEITEN["github"] % "drakmor/ftpsrv"),
    _ohne("pizza-hen", "PIZZA-HEN", "PIZZA-HEN-v*.elf", "updates.hinweis_ohne_quelle"),
    # Quelle seit 28.11.2026 belegt: ItsBlurf/BFpilot. Seit 23.12.2026 liegt die unveraenderte Freigabe bei (heute 0.5.2): Sie bringt
    # Deutsch, Franzoesisch und Italienisch jetzt selbst mit (1471 Texte je Sprache); bis dahin war es eine eigene
    # Mehrsprachfassung, weil der Anhang der Freigabe nur englisch war. Nur der Link, keine Anfrage:
    # Die Tabelle bleibt unter der Grenze von 60 GitHub-Anfragen je Stunde (test_die_quellen_sind_je_einmal_zu_fragen).
    _ohne("bfpilot", "BFpilot", "bfpilot_v*.elf", "updates.hinweis_nur_link", seite=_SEITEN["github"] % "ItsBlurf/BFpilot"),
    _ohne("yt-blocker", "YT-Blocker", "YT-Blocker_v*.elf", "updates.hinweis_paket",
          seite=_SEITEN["github"] % "MasterPS0/PS5HostPayloads"),
    # Keine Versionsnummer im Dateinamen; Fassung nur zur Laufzeit per GET /api/state -> "version".
    _hinweis("exfat2ampr", "exFAT2AMPR", "exFAT2AMPR/exfat2ampr", "exfat2ampr.elf",
             "updates.hinweis_laufzeit_fassung", lokal="fest:1.104"),
    # Der Tag der Freigabe heisst "RELEASE-V2.1" (Titel "HomeHider v2.1", davor "RELEASE-V2"; Anhang "HomeHider.elf" ohne Nummer):
    # keine vergleichbare Fassung. Die Nummer steht im ELF ("HOMEHIDER-ELF-VERSION=2.1.0") und zur Laufzeit in GET /api/status.
    _ohne("homehider", "Home Hider", "HomeHider_v*.elf", "updates.hinweis_tag_ohne_nummer",
          seite=_SEITEN["github"] % "Euphoric-Dev/HomeHider"),
    # Keine Versionsnummer im Dateinamen; Fassung nur zur Laufzeit per GET /api/status -> "version".
    _p("patchdl", "PatchDL", "knutwurst/ps5-patchdl",
       "patchdl_*.elf", _d("patchdl_{f}.elf")),
    _p("cooling", "PS5 Cooling & System Center - Pro", "strongt1me/ps5-cooling-system-center-pro",
       "PS5_Cooling_System_Center_v*.elf", _d("PS5_Cooling_System_Center_v{f}.elf"), hinweis="updates.hinweis_eigen"),
    # --- WebKit Autoloader: drei Dateien, der Installer zusaetzlich in helloworld/ ------------------------------
    Werkzeug("webkit", "WebKit Autoloader", GRUPPE_WEBKIT, "itsPLK/ps5-webkit-autoloader",
             ordner=ORT_WEBKIT, muster="webkit-autoloader-installer_v*.elf",
             dateien=(Datei("webkit-autoloader-host_v{f}.exe", "webkit-autoloader-host_v{f}.exe", (ORT_WEBKIT,)),
                      Datei("webkit-autoloader-host_v{f}.py", "webkit-autoloader-host_v{f}.py", (ORT_WEBKIT,)),
                      Datei("webkit-autoloader-installer_v{f}.elf", "webkit-autoloader-installer_v{f}.elf",
                            (ORT_WEBKIT, ORT_PAYLOADS))),
             hinweis="updates.hinweis_webkit"),
    # --- AMPR EMU: eigener Weg ueber ampr_updates ----------------------------------------------------------------
    Werkzeug("ampr-emu", "AMPR EMU", GRUPPE_EMU, "drakmor/ampr_emu", art=ART_EMU, hinweis="updates.hinweis_ampr"),
    # --- Engines und Werkzeuge: nur melden -----------------------------------------------------------------------
    Werkzeug("mkpfs", "MkPFS", GRUPPE_WERKZEUG, "PSBrew/MkPFS", ordner="MkPFS-*", art=ART_HINWEIS,
             hinweis="updates.hinweis_festgelegt", lokal="ordnername"),
    Werkzeug("ufs2tool", "UFS2Tool", GRUPPE_WERKZEUG, "SvenGDK/UFS2Tool", ordner="UFS2Tool-*", art=ART_HINWEIS,
             hinweis="updates.hinweis_angepasst", lokal="ordnername"),
    Werkzeug("prosperopkg", "LibProsperoPkg", GRUPPE_WERKZEUG, "SvenGDK/LibProsperoPkg", ordner="ProsperoPkg-*",
             art=ART_HINWEIS, hinweis="updates.hinweis_festgelegt", lokal="json:fassung.json:fassung"),
    Werkzeug("orbispkgtool", "OrbisPkgTool", GRUPPE_WERKZEUG, "pearlxcore/OrbisPkgTool", ordner="OrbisPkgTool-*",
             art=ART_HINWEIS, hinweis="updates.hinweis_festgelegt", lokal="ordnername"),
    Werkzeug("ps5-pkg-tool", "PS5-PKG-Tool (ps5-fpkg-converter)", GRUPPE_WERKZEUG, "sub0x00001/ps5-fpkg-converter",
             ordner="PS5-PKG-Tool", art=ART_HINWEIS, hinweis="updates.hinweis_angepasst", lokal="fest:0.0.3"),
    # Ohne Quelle und ohne Vergleich (Nutzer 19.11.2026: "nicht mehr fragen, ob ps5-ultrapack aktualisiert werden soll"): Das Programm nutzt vom
    # PKG-Tool nur inspect, validate, list-inner und extract-inner; die Neufassungen ab 2.6.0 aendern den Paketbau und bringen Quelltext, den die
    # Lizenzentscheidung vom 16.11.2026 ausschliesst (nichts ab 2.4.2). Die Zahl bleibt als Konstante des Werkzeugs stehen
    # (``AbdeckungTests.test_ps5_pkg_tool_stimmt_mit_der_tabelle``), die Ansicht "Updates" und der Tagescheck melden sie nie als neu.
    Werkzeug("ps5-ultrapack", "ps5-ultrapack (Engine im PS5-PKG-Tool)", GRUPPE_WERKZEUG, "", ordner="PS5-PKG-Tool", art=ART_KEINE,
             hinweis="updates.hinweis_bleibt", lokal="fest:2.5.1"),
    # Befehlszeile von Dump Forge (seit 16.11.2026): baut im Bereich "PKG / FPKG" Pakete aus Spielordnern und Abbildern.
    # Dieselbe Freigabe wie die ELF "dump-forge" oben (die Konsolenfassung); hier die Fassung der mitgelieferten Befehlszeile,
    # Dump-Forge-CLI/README.md haelt sie samt Pruefsummen fest.
    Werkzeug("dump-forge-cli", "Dump Forge (Befehlszeile, baut Pakete)", GRUPPE_WERKZEUG, "quer3q/ps5-dump-forge",
             ordner="Dump-Forge-CLI", art=ART_HINWEIS, hinweis="updates.hinweis_buendel", lokal="fest:0.7.3"),
    Werkzeug("wee-tools", "PS5 Wee Tools", GRUPPE_WERKZEUG, "andy-man/ps5-wee-tools", ordner="PS5-Wee-Tools-*",
             art=ART_HINWEIS, hinweis="updates.hinweis_festgelegt", lokal="ordnername"),
    Werkzeug("7zip", "7-Zip", GRUPPE_WERKZEUG, "ip7z/7zip", ordner="7-Zip-*", art=ART_HINWEIS,
             hinweis="updates.hinweis_buendel", lokal="ordnername"),
    Werkzeug("ampr-packtools", "AMPR PackTools", GRUPPE_WERKZEUG, "", ordner="AMPR_PackTools-*", art=ART_KEINE,
             hinweis="updates.hinweis_mit_ampr", lokal="ordnername"),
    Werkzeug("ps4ffpfsc", "PS4 FFPFSC", GRUPPE_WERKZEUG, "", ordner="PS4FFPFSC-*", art=ART_KEINE,
             hinweis="updates.hinweis_ohne_quelle", lokal="ordnername"),
    # PlayGo-Stub (drakmor/pgo_stub): Ordner heissen PlayGo_v0.6, nicht <Name>-<Fassung> - deshalb fest;
    # AbdeckungTests.test_playgo_stimmt_mit_dem_ordner haelt die Zahl gegen den hoechsten PlayGo_v*-Ordner.
    Werkzeug("playgo", "PlayGo-Stub (pgo_stub)", GRUPPE_WERKZEUG, "drakmor/pgo_stub", ordner="PlayGo & AMPR_EMU",
             art=ART_HINWEIS, hinweis="updates.hinweis_festgelegt", lokal="fest:0.6"),
    # --- Eigenbestand ---------------------------------------------------------------------------------------------
    Werkzeug("appinst", "PS5-AppInstall (appinst.elf)", GRUPPE_EIGEN, "", ordner="PS5-AppInstall", art=ART_KEINE,
             hinweis="updates.hinweis_selbst_gebaut"),
    Werkzeug("fakelibs", "Backport-Fakelibs", GRUPPE_EIGEN, "", ordner="Backport_Fakelibs", art=ART_KEINE,
             hinweis="updates.hinweis_eigenbestand"),
)

_NACH_SCHLUESSEL = {w.schluessel: w for w in WERKZEUGE}


def werkzeug(schluessel: str) -> "Werkzeug | None":
    return _NACH_SCHLUESSEL.get(schluessel)


def _passt(w: Werkzeug, name: str) -> bool:
    if not w.muster:
        return False
    return fnmatch.fnmatchcase(name.lower(), w.muster.lower()) and not (w.ausschluss and w.ausschluss in name)


def _gehoert_zu(w: Werkzeug, name: str, ort: str) -> bool:
    """Gehoert die Datei im Bestandsordner ``ort`` zu diesem Eintrag - als Hauptdatei oder als eine seiner Dateien?"""
    if w.ausschluss and w.ausschluss in name:
        return False
    if w.ordner == ort and _passt(w, name):
        return True
    return any(ort in d.orte and fnmatch.fnmatchcase(name.lower(), d.ziel.replace("{f}", "*").lower())
               for d in w.dateien)


def abgedeckte_dateien(dateinamen: Sequence[str], ort: str = ORT_PAYLOADS) -> dict[str, list[str]]:
    """Ordnet Dateinamen eines Bestandsordners den Eintraegen der Tabelle zu.

    Zu einem Eintrag gehoeren seine Hauptdatei (``muster``) und alle Dateien, die ``dateien`` ablegt - das
    Schluesselwort ``{f}`` steht dabei fuer beliebiges (``PoorDS4-status_rc51.elf``, die zweite zftpd-Datei, die
    WebKit-Host-Dateien); ``ausschluss`` nimmt Namen heraus.

    Returns:
        ``{schluessel: [Namen]}``; Namen ohne Eintrag stehen unter ``""``. Ein Name gehoert dem ersten Eintrag,
        der passt.
    """
    erg: dict[str, list[str]] = {}
    for name in dateinamen:
        gefunden = ""
        for w in WERKZEUGE:
            if _gehoert_zu(w, name, ort):
                gefunden = w.schluessel
                break
        erg.setdefault(gefunden, []).append(name)
    return erg


def _vorlage(w: Werkzeug) -> str:
    return w.vorlage or (w.dateien[0].ziel if w.dateien else "")


def ist_fest(muster: str) -> bool:
    """Gehoert dieses Dateimuster (z. B. aus dem Katalog der Konsolenseite) zu einem Werkzeug, bei dem das Programm
    bei der mitgelieferten Datei bleibt (:attr:`Werkzeug.fest`)?

    Geprueft wird, ob das Muster einen Dateinamen aus der Vorlage eines solchen Eintrags trifft (``{f}`` = ``0``)
    und keinen eines anderen Eintrags: ``ftpsrv-ps5*.elf`` trifft ``ftpsrv-ps5_v0.elf``, ``klogsrv*.elf`` trifft
    ``klogsrv-ps5_v0.elf``; ein Fangnetz wie ``*.elf`` trifft auch Anderes und gilt deshalb nicht als fest.
    """
    if not muster:
        return False
    muster = muster.lower()
    fest = andere = False
    for w in WERKZEUGE:
        for d in w.dateien:
            if fnmatch.fnmatchcase(d.ziel.replace("{f}", "0").lower(), muster):
                if w.fest:
                    fest = True
                else:
                    andere = True
    return fest and not andere


# ---------------------------------------------------------------------------
# Was lokal vorliegt
# ---------------------------------------------------------------------------
@dataclass
class Bestand:
    """Was an Dateien vorliegt - mitgeliefert und geholt."""
    #: Ort -> Dateinamen im mitgelieferten Ordner.
    mitgeliefert: dict[str, list[str]] = field(default_factory=dict)
    #: Ort -> Dateinamen im Update-Ordner.
    geholt: dict[str, list[str]] = field(default_factory=dict)
    #: Die Programmwurzel(n): Dort liegen die Werkzeugordner.
    wurzeln: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class Lokal:
    fassung: str = ""
    geholt: bool = False
    dateien: tuple[str, ...] = ()


def update_ordner(basis: str) -> str:
    """``<basis>/Werkzeug-Updates`` (``basis`` ist der Einstellungsordner). Legt nichts an."""
    return os.path.join(str(basis), UNTERORDNER)


def _dateien_in(pfad: str) -> list[str]:
    try:
        return sorted(n for n in os.listdir(pfad)
                      if os.path.isfile(os.path.join(pfad, n)) and not n.lower().endswith(".teil"))
    except OSError:
        return []


def geholte_dateien(basis: str, ort: str) -> list[str]:
    """Die Dateinamen, die im Update-Ordner zu einem Ort liegen (leer, wenn es ihn nicht gibt)."""
    if not basis:
        return []
    return _dateien_in(os.path.join(update_ordner(basis), ort))


def bestand_lesen(ort_finden: Callable[[str], str], basis: str) -> Bestand:
    """Liest, was mitgeliefert und was geholt ist.

    Args:
        ort_finden: ``(name) -> Pfad`` des mitgelieferten Ordners (leer, wenn es ihn nicht gibt) - im Programm
            ``_mitgeliefert_finden``, das auch die macOS-Regel kennt.
        basis: Der Einstellungsordner.
    """
    bestand = Bestand()
    for ort in ORTE:
        pfad = ""
        try:
            pfad = ort_finden(ort) or ""
        except Exception as exc:  # noqa: BLE001
            logger.debug("Ordner %s nicht gefunden: %s", ort, exc)
        if pfad and os.path.isdir(pfad):
            bestand.mitgeliefert[ort] = _dateien_in(pfad)
            wurzel = os.path.dirname(os.path.abspath(pfad))
            if wurzel not in bestand.wurzeln:
                bestand.wurzeln.append(wurzel)
        bestand.geholt[ort] = geholte_dateien(basis, ort)
    return bestand


def _unter(wurzel: str, muster: str) -> list[str]:
    """Alle Pfade unter ``wurzel``, die ``muster`` (Teile mit ``/`` getrennt, jeder ein Glob) trifft.

    Ohne ``glob``: Ein Programmordner mit ``[`` im Namen waere dort ein Zeichenvorrat.
    """
    pfade = [wurzel]
    for teil in str(muster).split("/"):
        weiter: list[str] = []
        for pfad in pfade:
            try:
                namen = sorted(os.listdir(pfad))
            except OSError:
                continue
            weiter.extend(os.path.join(pfad, n) for n in namen if fnmatch.fnmatchcase(n.lower(), teil.lower()))
        pfade = weiter
    return pfade


def _fassung_aus_ordner(w: Werkzeug, wurzeln: Sequence[str]) -> str:
    art, _, rest = w.lokal.partition(":")
    if art == "fest":
        return rest
    if art == "ordnername":
        beste = ""
        for wurzel in wurzeln:
            for pfad in _unter(wurzel, rest or w.ordner):
                fassung = fassung_aus_ordnername(pfad)
                if fassung and (not beste or fassungsschluessel(fassung) > fassungsschluessel(beste)):
                    beste = fassung
        return beste
    if art in ("json", "text"):
        datei, _, ausdruck = rest.partition(":")
        for wurzel in wurzeln:
            for ordner in _unter(wurzel, w.ordner):
                pfad = os.path.join(ordner, *datei.split("/"))
                try:
                    with open(pfad, "r", encoding="utf-8-sig", errors="replace") as handle:
                        text = handle.read()
                except OSError:
                    continue
                if art == "json":
                    try:
                        wert = json.loads(text).get(ausdruck, "")
                    except (ValueError, AttributeError):
                        continue
                    if wert:
                        return str(wert)
                else:
                    treffer = re.search(ausdruck, text)
                    if treffer:
                        return treffer.group(1)
    return ""


def lokale_fassung(w: Werkzeug, bestand: Bestand) -> Lokal:
    """Die hoechste Fassung, die von diesem Werkzeug vorliegt (mitgeliefert oder geholt)."""
    if w.lokal:
        return Lokal(fassung=_fassung_aus_ordner(w, bestand.wurzeln))
    if not w.muster:
        return Lokal()
    kandidaten: list[tuple[tuple, int, str, str]] = []
    passend: list[str] = []
    for rang, quelle in ((1, bestand.mitgeliefert), (0, bestand.geholt)):
        for name in quelle.get(w.ordner, ()):
            if not _passt(w, name):
                continue
            passend.append(name)
            fassung = fassung_aus_datei(name, w.modus, _vorlage(w))
            if fassung:
                kandidaten.append((_schluessel(fassung, w.modus), rang, fassung, name))
    if not kandidaten:
        return Lokal(dateien=tuple(passend))
    # Bei gleicher Fassung gewinnt die mitgelieferte (Rang 1): Dann gilt sie nicht als "geholt".
    beste = max(kandidaten, key=lambda k: (k[0], k[1]))
    return Lokal(fassung=beste[2], geholt=beste[1] == 0, dateien=tuple(passend))


# ---------------------------------------------------------------------------
# Das Urteil
# ---------------------------------------------------------------------------
@dataclass(frozen=True)
class Teil:
    """Eine Datei, die geholt wird - einmal geladen, in jeden ihrer Orte gelegt."""
    anhang: str
    ziel: str
    orte: tuple[str, ...]
    adresse: str
    groesse: int = 0
    #: ``sha256:<hex>`` aus der Freigabe, oder leer.
    digest: str = ""
    #: Adresse einer danebenliegenden ``.sha256``-Datei (wenn die Freigabe keinen Digest fuehrt).
    pruefsumme_adresse: str = ""


@dataclass(frozen=True)
class Befund:
    werkzeug: Werkzeug
    status: str
    lokal: str = ""
    neu: str = ""
    datum: str = ""
    seite: str = ""
    teile: tuple[Teil, ...] = ()
    #: AMPR EMU: die holbaren ``ampr_updates.Angebot``e.
    ampr: tuple = ()
    #: Was bei der Abfrage schieflief (:data:`MELDUNG_NETZ` ...), oder leer.
    meldung: str = ""
    #: Zusatz zur Meldung (z. B. der Fehlertext).
    detail: str = ""
    #: Die neue Fassung ist als Vorabfassung gekennzeichnet.
    vorab: bool = False
    #: Der Stand ist aus dem Zwischenspeicher (Datum), weil die Abfrage nicht gelang.
    stand: str = ""
    #: Die lokale Fassung liegt im Update-Ordner.
    geholt: bool = False

    @property
    def ladbar(self) -> bool:
        return self.status == STATUS_NEU and bool(self.teile or self.ampr)

    @property
    def groesse(self) -> int:
        return sum(t.groesse for t in self.teile) + sum(int(getattr(a, "groesse", 0) or 0) for a in self.ampr)


def _kandidat(w: Werkzeug, freigaben: Sequence[Freigabe]) -> "tuple[Freigabe, str, tuple[Teil, ...]] | None":
    """Die Freigabe, gegen die verglichen wird: ``(Freigabe, Fassung, Teile)`` oder ``None``.

    Die oberste ohne Entwurf; ohne ``vorab`` zuerst eine fertige - gibt es nur Vorabfassungen (``latest`` bei
    garlic-worker), gilt die oberste. Eine Freigabe, deren Marke keine lesbare Fassung traegt oder der ein
    benoetigter Anhang fehlt, wird uebergangen.
    """
    for freigabe in _reihenfolge(w, freigaben):
        fassung = fassung_aus_tag(_marke(w, freigabe), w.modus, freigabe.datum)
        if not fassung or not _SICHER.fullmatch(fassung) or _marken_rest(_marke(w, freigabe), fassung, w.modus):
            continue
        teile: tuple[Teil, ...] = ()
        if w.art == ART_DATEI:
            gebaut = _teile(w, freigabe, fassung)
            if gebaut is None:
                continue
            teile = gebaut
        return freigabe, fassung, teile
    return None


def _reihenfolge(w: Werkzeug, freigaben: Sequence[Freigabe]) -> list[Freigabe]:
    """Die Freigaben in der Reihenfolge, in der :func:`_kandidat` sie prueft (neueste zuerst, ohne Entwuerfe)."""
    sichtbar = [f for f in freigaben if not f.entwurf]
    fertig = [f for f in sichtbar if not f.vorab]
    return sichtbar if w.vorab else (fertig or sichtbar)


def _marken_rest(tag: str, fassung: str, modus: str) -> str:
    """Was im Modus ``zahl`` hinter der gelesenen Fassung in der Marke uebrig bleibt (``v0.7.1-experimental`` -> ``experimental``,
    ``1.8-test1`` -> ``test1``; ``nur_zahl`` vergleicht ohnehin nur die erste Zahl und bekommt nie einen Rest).

    Eine solche Marke wird nicht als Fassung genommen: Der Zielname verloere den Zusatz (``..._v1.8.elf`` fuer einen Testbau), und die
    spaetere echte 1.8 hiesse dann "aktuell" (Gesamtpruefung 27.11.2026). Stufen und Bauzahlen (``beta4``, ``-3``) gehoeren zur
    Fassung und bleiben nicht uebrig.
    """
    if modus not in ("zahl", "nur_zahl"):
        return ""
    marke = str(tag or "").strip()
    if marke[:1] in "vV" and marke[1:2].isdigit():
        marke = marke[1:]
    if modus == "nur_zahl" or not marke.lower().startswith(fassung.lower()):
        return ""
    return marke[len(fassung):].strip("-_. ")


def _uebergangen(w: Werkzeug, freigaben: Sequence[Freigabe], gewaehlt: Freigabe) -> "Freigabe | None":
    """Die neueste Freigabe vor ``gewaehlt``, die :func:`_kandidat` uebergangen hat - nur eine mit einer Zahl in der Marke
    (ein reiner ``nightly`` ist kein Fassungsstand)."""
    for freigabe in _reihenfolge(w, freigaben):
        if freigabe is gewaehlt:
            return None
        if any(z.isdigit() for z in freigabe.tag):
            return freigabe
    return None


def _uebergangen_ist_neuer(w: Werkzeug, freigabe: Freigabe, lokal: str) -> bool:
    """Ist die uebergangene Freigabe womoeglich neuer als das, was vorliegt? Nein, wenn ihre Fassung lesbar ist (ohne Rest) und nicht
    ueber der lokalen liegt - etwa, wenn jemand sie schon von Hand geholt hat (ps5-syslang 0.3, Gesamtpruefung 27.11.2026)."""
    fassung = fassung_aus_tag(_marke(w, freigabe), w.modus, freigabe.datum)
    if not fassung or _marken_rest(_marke(w, freigabe), fassung, w.modus):
        return True
    return vergleichen(lokal, fassung, w.modus) not in ("aktuell", "neuer")


def _teile(w: Werkzeug, freigabe: Freigabe, fassung: str) -> "tuple[Teil, ...] | None":
    nach_name = {a.name: a for a in freigabe.anhaenge}
    teile: list[Teil] = []
    for datei in w.dateien:
        name = datei.anhang.replace("{f}", fassung)
        anhang = nach_name.get(name)
        if anhang is None or not anhang.adresse:
            return None
        pruefsumme = ""
        if not anhang.digest.lower().startswith("sha256:"):
            for endung in (".sha256", ".sha256sum"):
                danebenliegend = nach_name.get(name + endung)
                if danebenliegend is not None and danebenliegend.adresse:
                    pruefsumme = danebenliegend.adresse
                    break
        teile.append(Teil(anhang=name, ziel=datei.ziel.replace("{f}", fassung), orte=datei.orte,
                          adresse=anhang.adresse, groesse=anhang.groesse,
                          digest=anhang.digest if anhang.digest.lower().startswith("sha256:") else "",
                          pruefsumme_adresse=pruefsumme))
    return tuple(teile)


def beurteilen(w: Werkzeug, lokal: Lokal, freigaben: "Sequence[Freigabe] | None", fehler: str = "",
               stand: str = "") -> Befund:
    """Das Urteil ueber ein Werkzeug - rein, ohne Netz und ohne Dateizugriff.

    Args:
        lokal: Was vorliegt (:func:`lokale_fassung`).
        freigaben: Die Freigaben der Quelle, ``None`` wenn sie nicht zu bekommen waren.
        fehler: Der Grund dafuer (:data:`MELDUNG_NETZ` ...), ggf. mit Zusatz nach ``:``.
        stand: Das Datum des Zwischenspeichers, wenn die Freigaben nicht frisch sind.
    """
    meldung, _, detail = str(fehler or "").partition(":")
    basis: dict[str, Any] = dict(werkzeug=w, lokal=lokal.fassung, geholt=lokal.geholt,
                                 seite=w.seite or seite_der_quelle(w.quelle), stand=stand, meldung=meldung,
                                 detail=detail.strip())
    if w.art == ART_KEINE or not w.quelle:
        return Befund(status=STATUS_OHNE_QUELLE, **basis)
    if freigaben is None:
        return Befund(status=STATUS_FEHLER, **{**basis, "meldung": meldung or MELDUNG_NETZ})
    treffer = _kandidat(w, freigaben)
    if treffer is None:
        grund = MELDUNG_KEINE_FREIGABE if not [f for f in freigaben if not f.entwurf] else MELDUNG_KEINE_DATEI
        return Befund(status=STATUS_UNKLAR, **{**basis, "meldung": meldung or grund})
    freigabe, fassung, teile = treffer
    basis.update(neu=fassung, datum=freigabe.datum, seite=freigabe.seite or basis["seite"], vorab=freigabe.vorab)
    if not lokal.fassung:
        return Befund(status=STATUS_UNKLAR, **{**basis, "meldung": meldung or MELDUNG_LOKAL_UNLESBAR})
    urteil = vergleichen(lokal.fassung, fassung, w.modus)
    uebergangen = _uebergangen(w, freigaben, freigabe)
    if (uebergangen is not None and urteil in ("aktuell", "neuer")
            and _uebergangen_ist_neuer(w, uebergangen, lokal.fassung)):
        if meldung:
            # Freigaben aus dem Zwischenspeicher (Netz, Limit ...): Die Meldung der Abfrage bleibt, der Status sagt trotzdem "unklar" -
            # sonst hiess es dann wieder still "aktuell (Stand ...)" (Gesamtpruefung 27.11.2026, Runde 4).
            return Befund(status=STATUS_UNKLAR, **basis)
        return Befund(status=STATUS_UNKLAR, **{**basis, "meldung": MELDUNG_NEUERE_UNLESBAR,
                                                  "detail": uebergangen.tag})
    if urteil == "neu":
        status = STATUS_NEU if w.art == ART_DATEI else STATUS_NEU_HINWEIS
        return Befund(status=status, teile=teile, **basis)
    if urteil == "aktuell":
        return Befund(status=STATUS_AKTUELL, **basis)
    if urteil == "neuer":
        return Befund(status=STATUS_NEUER, **basis)
    return Befund(status=STATUS_UNKLAR, **{**basis, "meldung": meldung or MELDUNG_FASSUNG_UNKLAR})


def beurteilen_emu(w: Werkzeug, freigaben: "Sequence[Freigabe] | None", fehler: str = "", stand: str = "",
                   vorhanden: Sequence[tuple[str, str]] = (), ordner: str = "") -> Befund:
    """Das Urteil ueber AMPR EMU - mit den Regeln von ``ampr_updates`` (je Variante gerechnet).

    Args:
        vorhanden: Paare ``(Fassung, Variante)`` im Bestand, mitgeliefert oder geholt.
        ordner: Der Ordner "AMPR EMU updates" (``ampr_updates.schon_da`` schaut dort nach).
    """
    meldung, _, detail = str(fehler or "").partition(":")
    hoechste = ""
    for fassung, _variante in vorhanden:
        if ampr_updates.fassung_teile(fassung) > ampr_updates.fassung_teile(hoechste):
            hoechste = fassung
    basis: dict[str, Any] = dict(werkzeug=w, lokal=hoechste, seite=seite_der_quelle(w.quelle), stand=stand,
                                 meldung=meldung, detail=detail.strip())
    if freigaben is None:
        return Befund(status=STATUS_FEHLER, **{**basis, "meldung": meldung or MELDUNG_NETZ})
    angebote = ampr_updates.angebote_lesen(json.dumps(freigaben_als_roh(list(freigaben))))
    if not angebote:
        return Befund(status=STATUS_UNKLAR, **{**basis, "meldung": meldung or MELDUNG_KEINE_DATEI})
    neu = tuple(a for a in ampr_updates.neuere(angebote, list(vorhanden))
                if not (ordner and ampr_updates.schon_da(ordner, a)))
    # Angezeigt wird immer die neueste Fassung der Freigaben; die ladbaren Dateien (je Variante gerechnet, auch
    # aeltere Fassungen, die dem Bestand in einer Variante fehlen) stehen in ``ampr``.
    if neu:
        return Befund(status=STATUS_NEU, neu=angebote[0].fassung, ampr=neu, **basis)
    return Befund(status=STATUS_AKTUELL, neu=angebote[0].fassung, **basis)


def zusammenfassung(befunde: Sequence[Befund]) -> dict[str, int]:
    """Wie viele Befunde je Status."""
    zaehler: dict[str, int] = {}
    for befund in befunde:
        zaehler[befund.status] = zaehler.get(befund.status, 0) + 1
    return zaehler


# ---------------------------------------------------------------------------
# Zwischenspeicher
# ---------------------------------------------------------------------------
def speicher_lesen(basis: str) -> dict[str, Any]:
    """Der Zwischenspeicher ``{quelle: {etag, stand, zeit, freigaben}}``; leer, wenn es ihn nicht gibt oder er kaputt ist.

    ``zeit`` ist der Zeitpunkt der letzten beantworteten Abfrage (Unix-Sekunden, bei 200 und 304); Eintraege frueherer
    Fassungen haben keinen und werden beim naechsten Mal gefragt (:func:`_frisch`).
    """
    pfad = os.path.join(update_ordner(basis), SPEICHER_DATEI)
    try:
        with open(pfad, "r", encoding="utf-8") as handle:
            daten = json.load(handle)
    except (OSError, ValueError):
        return {}
    quellen = daten.get("quellen") if isinstance(daten, dict) else None
    return {k: v for k, v in quellen.items() if isinstance(v, dict)} if isinstance(quellen, dict) else {}


def speicher_schreiben(basis: str, speicher: dict) -> bool:
    """Schreibt den Zwischenspeicher (erst daneben, dann umbenennen). ``False``, wenn es nicht ging."""
    ordner = update_ordner(basis)
    pfad = os.path.join(ordner, SPEICHER_DATEI)
    vorlaeufig = pfad + ".teil"
    try:
        os.makedirs(ordner, exist_ok=True)
        with open(vorlaeufig, "w", encoding="utf-8") as handle:
            json.dump({"fassung": 1, "quellen": speicher}, handle, ensure_ascii=False, indent=1)
        os.replace(vorlaeufig, pfad)
        return True
    except OSError as exc:
        logger.debug("Zwischenspeicher nicht geschrieben: %s", exc)
        return False


# ---------------------------------------------------------------------------
# Das Netz - die einzige Stelle, die hier ins Netz geht
# ---------------------------------------------------------------------------
class Antwort(NamedTuple):
    status: int
    text: str = ""
    etag: str = ""
    #: Unix-Zeit, zu der die Anfragegrenze zurueckgesetzt wird (0 = unbekannt).
    zuruecksetzen: int = 0


class Abgebrochen(Exception):
    """Der Nutzer hat abgebrochen."""


#: Die Ablehnungen beim Laden: Kennung -> deutscher Satz fuer ``str(exc)`` (Protokoll). Die Oberflaeche bildet den Satz
#: ueber ``konsole_ftp.fehler_text`` aus ``ftp.fehler.<kennung>`` (gp5 R4S-2/V4S-1, 08.12.2026).
SAETZE = {
    "wu_zu_gross": "Datei zu gross: {ist} Bytes",
    "wu_zu_gross_ueber": "Datei zu gross: ueber {soll} Bytes",
    "wu_adresse": "Adresse nicht erlaubt: {adresse}",
    "wu_ziel": "Zielname nicht erlaubt: {ziel}",
    "wu_groesse": "{ziel}: {ist} statt {soll} Bytes",
    "wu_sha": "{ziel}: SHA-256 stimmt nicht",
    "wu_ohne_sha": "{ziel}: keine SHA-256 in der Freigabe - ein Programm, das auf dem PC startet, wird nicht ungeprueft "
                   "abgelegt",
}


class LadeFehler(ValueError):
    """Eine abgelehnte Datei: ``art`` (Kennung aus :data:`SAETZE`) und ``werte`` fuer die Uebersetzung."""

    #: ``konsole_ftp.fehler_text`` uebersetzt Fehler dieser Klasse ueber ``ftp.fehler.<art>``.
    KENNUNG_UEBERSETZBAR = True

    def __init__(self, art: str, **werte: object) -> None:
        super().__init__(SAETZE[art].format(**werte))
        self.art = art
        self.werte = dict(werte)


class Netz:
    """Fragt Freigaben ab und laedt Dateien. Tests geben eine Nachbildung mit denselben drei Methoden."""

    AGENT = "PS5DumpImageConverter"

    def __init__(self) -> None:
        # Die Liste des Spiegels: einmal gelesen fuer alle Spiegel-Quellen einer Pruefung (die Faeden von :func:`pruefen` fragen
        # gleichzeitig - die Sperre laesst nur einen lesen, die anderen nehmen seine Antwort).
        self._spiegel_sperre = threading.Lock()
        self._spiegel: "tuple[float, Any, int, str] | None" = None      # (Zeitpunkt, Liste, Status, Fehlertext)
        self._abbruch: "threading.Event | None" = None

    def abbruch_setzen(self, abbruch: "threading.Event | None") -> None:
        """Das Ereignis, das alle folgenden Zugriffe beendet (:func:`pruefen`, :func:`holen` und die WebKit-Wege reichen ihres herein)."""
        self._abbruch = abbruch

    @contextlib.contextmanager
    def _offen(self, anfrage: "urllib.request.Request", abbruch: "threading.Event | None" = None) -> Iterator[Any]:
        """Eine geoeffnete Antwort, die auf den Abbruch sofort endet - auch wenn der Server schweigt.

        Bis zum 30.12.2026 sah nur :meth:`laden` zwischen zwei Bloecken nach dem Abbruch; ein Server, der nicht antwortete, hielt
        "Abbrechen" bis zur Zeitgrenze (:data:`FRIST`) fest. Jetzt wie bei den uebrigen Downloads (``netz_abbruch``).

        Raises:
            Abgebrochen: Das Ereignis ist gesetzt - auch wenn der getrennte Leser dabei einen Netzfehler wirft.
        """
        ereignis = abbruch if abbruch is not None else self._abbruch
        frage = ereignis.is_set if ereignis is not None else None
        if frage is not None and frage():
            raise Abgebrochen()
        antwort = netz_abbruch.oeffnen(lambda: urllib.request.urlopen(anfrage, timeout=FRIST), frage, Abgebrochen)
        with antwort as offen, netz_abbruch.wache(offen, frage):
            try:
                yield offen
            except Exception:
                if frage is not None and frage():
                    raise Abgebrochen() from None
                raise
        if frage is not None and frage():
            raise Abgebrochen()                   # die Antwort kann mitten im Lesen getrennt worden sein

    def abfragen(self, quelle: str, etag: str = "", anzahl: int = FREIGABEN_JE_QUELLE) -> Antwort:
        """Die Freigaben einer Quelle. Mit ``etag`` fragt es bedingt nach (Antwort 304 = unveraendert).

        Auch die bedingte Anfrage zaehlt bei GitHub ohne Anmeldung gegen die Grenze (gemessen 01.12.2026) - wie oft gefragt
        wird, regelt :func:`pruefen` ueber :data:`FRISCH_SEKUNDEN`, nicht der ETag. Eine Spiegel-Quelle antwortet aus der Liste des
        Spiegels (:meth:`_spiegel_abfragen`), ohne ETag.
        """
        if quelle_zerlegen(quelle)[0] == "spiegel":
            return self._spiegel_abfragen(quelle)
        adresse = adresse_der_quelle(quelle, anzahl)
        if not adresse:
            raise ValueError("Quelle ohne Adresse: %r" % quelle)
        kopf = {"User-Agent": self.AGENT,
                "Accept": "application/vnd.github+json" if quelle_zerlegen(quelle)[0] == "github"
                else "application/json"}
        if etag:
            kopf["If-None-Match"] = etag
        anfrage = urllib.request.Request(adresse, headers=kopf)
        try:
            with self._offen(anfrage) as antwort:
                return Antwort(int(getattr(antwort, "status", 200) or 200), antwort.read().decode("utf-8", "replace"),
                               antwort.headers.get("ETag", "") or "")
        except urllib.error.HTTPError as fehler:
            try:
                if fehler.code == 304:
                    return Antwort(304, "", etag)
                # Die Anfragegrenze meldet GitHub als 403 mit leerem Kontingent (``X-RateLimit-Remaining: 0``, Ende
                # in ``X-RateLimit-Reset``) oder als 429/403 mit ``Retry-After`` (zweite Grenze) - beides ist hier
                # 429. Ein anderes 403 (gesperrtes Projekt, ...) bleibt 403.
                kopf = fehler.headers
                try:
                    zurueck = int(kopf.get("X-RateLimit-Reset", "0") or 0)
                except (TypeError, ValueError):
                    zurueck = 0
                try:
                    warten = int(kopf.get("Retry-After", "") or 0)
                except (TypeError, ValueError):
                    warten = 0
                if warten > 0 and not zurueck:
                    zurueck = int(time.time()) + warten
                grenze = (kopf.get("X-RateLimit-Remaining", "") or "") == "0" or warten > 0
                return Antwort(429 if (fehler.code in (403, 429) and grenze) else fehler.code, "", "", zurueck)
            finally:
                fehler.close()

    def _webseite(self, adresse: str) -> str:
        anfrage = urllib.request.Request(adresse, headers={"User-Agent": self.AGENT, "Accept": "text/html"})
        with self._offen(anfrage) as antwort:
            return begrenzt_lesen(antwort, _WEBSEITE_GRENZE).decode("utf-8", "replace")

    def webseite_abfragen(self, quelle: str) -> Antwort:
        """Die (hoechstens zehn) neuesten Freigaben von der GitHub-Webseite - fuer den Fall, dass die Schnittstelle nichts mehr annimmt.

        Ohne Anmeldung nimmt die Schnittstelle 60 Anfragen je Stunde und Anschluss an, und eine volle Pruefung im Fenster "Updates"
        braucht fast alle davon. Die Webseite zaehlt nicht mit, braucht aber eine Anfrage je Freigabe - deshalb nur fuer eine einzelne
        Quelle, nie fuer :func:`pruefen`. Die Antwort hat die Form der Schnittstelle (Status 200, Text fuer :func:`freigaben_lesen`).

        Raises:
            ValueError: ``quelle`` liegt nicht bei GitHub, oder die Seite liess sich nicht lesen (umgebaut).
            OSError, http.client.HTTPException: Die Seite war nicht zu holen. Fehlt nur eine Dateiliste, gilt das fuer alles: Eine
                Liste, in der still eine Fassung fehlt, waere falsch.
        """
        art, repo = quelle_zerlegen(quelle)
        if art != "github" or not repo:
            raise ValueError("keine GitHub-Quelle: %r" % quelle)
        freigaben = webseite_freigaben_lesen(self._webseite(_WEBSEITE_FREIGABEN % repo), repo)

        def _dateien(freigabe: dict) -> list[dict]:
            marke = freigabe["tag_name"]
            return webseite_dateien_lesen(self._webseite(_WEBSEITE_DATEIEN % (repo, urllib.parse.quote(marke))), repo, marke)

        if freigaben:
            with ThreadPoolExecutor(max_workers=min(5, len(freigaben))) as pool:
                for freigabe, dateien in zip(freigaben, pool.map(_dateien, freigaben)):
                    freigabe["assets"] = dateien
        if not any(f["assets"] for f in freigaben):
            raise ValueError("Webseite ohne lesbare Freigaben: %s" % repo)
        return Antwort(200, json.dumps(freigaben))

    def _spiegel_liste(self) -> "tuple[Any, int, str]":
        """``(Liste, Status, Fehlertext)`` der Spiegel-Liste - je :class:`Netz` hoechstens alle :data:`SPIEGEL_MERKEN` Sekunden einmal
        gelesen (ein Fehler gilt :data:`SPIEGEL_FEHLER_MERKEN` Sekunden). Status 200 mit ``None`` als Liste: unlesbar oder zu gross -
        das zaehlt als Fehler und gilt ebenfalls nur kurz (Pruefrunde 16, H-4).

        Gemerkt wird jeder Netz-, HTTP- und Lesefehler, auch die, die keine ``OSError`` sind: ``http.client.HTTPException`` (abgebrochene
        Uebertragung ``IncompleteRead``, ``BadStatusLine``) und ``RecursionError`` aus ``json.loads`` bei tief verschachtelter Liste. Sonst
        flog er am Merken vorbei, und jede Spiegel-Quelle einer Pruefung las die Liste erneut (Pruefrunde 16, B-1). Programm- und
        Speicherfehler (``MemoryError``, ``TypeError`` ...) werden bewusst nicht gemerkt, sondern fliegen weiter.
        """
        with self._spiegel_sperre:
            jetzt = time.monotonic()
            gemerkt = self._spiegel
            if gemerkt is not None:
                fehler = gemerkt[3] or gemerkt[2] != 200 or not isinstance(gemerkt[1], list)
                frist = SPIEGEL_FEHLER_MERKEN if fehler else SPIEGEL_MERKEN
                if 0 <= jetzt - gemerkt[0] < frist:
                    return gemerkt[1], gemerkt[2], gemerkt[3]
            liste: Any = None
            status, fehlertext = 0, ""
            anfrage = urllib.request.Request(SPIEGEL_ADRESSE, headers={"User-Agent": self.AGENT, "Accept": "application/json"})
            try:
                with self._offen(anfrage) as antwort:
                    status = int(getattr(antwort, "status", 200) or 200)
                    daten = antwort.read(SPIEGEL_GRENZE + 1)
                if status == 200 and len(daten) <= SPIEGEL_GRENZE:
                    try:
                        liste = json.loads(daten.decode("utf-8", "replace"))
                    except (ValueError, RecursionError):        # RecursionError: "[[[[...]]]]" tiefer als der Stapel
                        liste = None
            except urllib.error.HTTPError as fehler:
                status = fehler.code
                fehler.close()
            except (OSError, ValueError, http.client.HTTPException) as fehler:
                # URLError, Zeitgrenze, Verbindung, abgebrochene oder kaputte HTTP-Antwort - wie bei GitHub eine Ausnahme
                fehlertext = str(fehler).strip() or type(fehler).__name__
            self._spiegel = (time.monotonic(), liste, status, fehlertext)
            return liste, status, fehlertext

    def _spiegel_abfragen(self, quelle: str) -> Antwort:
        """Die Antwort fuer eine Spiegel-Quelle in der Form der Releases-Schnittstelle (:func:`spiegel_als_freigaben`).

        Ein Netzfehler wird geworfen wie bei :meth:`abfragen` (``pruefen`` macht daraus "netz: ..."); ein anderer Status als 200 bleibt
        der Status; eine unlesbare Liste ist 200 ohne Liste ("antwort"); ein Name, den die Liste nicht kennt, ist 404.
        """
        if not _spiegel_teile(quelle)[0]:
            raise ValueError("Quelle ohne Adresse: %r" % quelle)
        liste, status, fehlertext = self._spiegel_liste()
        if fehlertext:
            raise urllib.error.URLError(fehlertext)
        if status != 200:
            return Antwort(status)
        if not isinstance(liste, list):
            return Antwort(200, "")
        freigaben = spiegel_als_freigaben(liste, quelle)
        if freigaben is None:
            return Antwort(404)
        return Antwort(200, json.dumps(freigaben))

    def laden(self, adresse: str, pfad: str, fortschritt: "Callable[[int, int], None] | None" = None,
              abbruch: "threading.Event | None" = None, grenze: "int | None" = None) -> tuple[int, str]:
        """Laedt eine Datei nach ``pfad`` und liefert ``(Groesse, SHA-256)``. Bricht ab, wenn ``abbruch`` gesetzt ist.

        Args:
            grenze: eigene Obergrenze statt :data:`GRENZE_BYTES` - fuer Anhaenge, die das uebliche Mass
                bewusst ueberschreiten (z. B. ``download0.dat`` des Y2JB-Updaters, ~321 MiB). ``None``
                liest :data:`GRENZE_BYTES` zum Zeitpunkt des Aufrufs, nicht beim Import (Tests setzen den
                Modulwert versuchsweise herauf/herunter).

        Raises:
            Abgebrochen: ``abbruch`` wurde gesetzt.
            ValueError: Die Datei ist groesser als ``grenze``.
        """
        if grenze is None:
            grenze = GRENZE_BYTES
        anfrage = urllib.request.Request(adresse, headers={"User-Agent": self.AGENT,
                                                            "Accept": "application/octet-stream"})
        summe = hashlib.sha256()
        gelesen = 0
        with self._offen(anfrage, abbruch) as antwort, open(pfad, "wb") as ziel:
            try:
                gesamt = int(antwort.headers.get("Content-Length") or 0)
            except (TypeError, ValueError):
                gesamt = 0
            if gesamt > grenze:
                raise LadeFehler("wu_zu_gross", ist=gesamt)
            frage = abbruch.is_set if abbruch is not None else None
            while True:
                # Ohne Abbruch volle Bloecke: ``read1`` liefert bei TLS hoechstens 16 KiB, der Fortschritt meldete sich achtmal so oft.
                block = (netz_abbruch.stueck_lesen(antwort, frage, Abgebrochen, 1 << 17) if frage is not None
                         else antwort.read(1 << 17))
                if not block:
                    break
                gelesen += len(block)
                if gelesen > grenze:
                    raise LadeFehler("wu_zu_gross_ueber", soll=grenze)
                ziel.write(block)
                summe.update(block)
                if fortschritt is not None:
                    fortschritt(gelesen, gesamt)
        return gelesen, summe.hexdigest()

    def bytes(self, adresse: str, grenze: int = 64 * 1024 * 1024) -> bytes:
        """Eine kleine Datei im Speicher (Pruefsummen, AMPR-Bibliotheken)."""
        anfrage = urllib.request.Request(adresse, headers={"User-Agent": self.AGENT,
                                                            "Accept": "application/octet-stream"})
        with self._offen(anfrage) as antwort:
            return begrenzt_lesen(antwort, grenze)


def _grund(fehler: BaseException) -> str:
    """Der Text einer Ausnahme, einzeilig und gekuerzt."""
    return str(fehler).strip().replace("\n", " ")[:160] or type(fehler).__name__


def _kurz(fehler: BaseException) -> str:
    return "%s: %s" % (MELDUNG_NETZ, _grund(fehler))


def begrenzt_lesen(antwort, grenze: int) -> "bytes":
    """Den ganzen Inhalt, aber nie mehr als ``grenze`` Bytes in den Speicher - sonst :class:`LadeFehler`."""
    daten = antwort.read(grenze + 1)
    if len(daten) > grenze:
        raise LadeFehler("wu_zu_gross_ueber", soll=grenze)
    return daten


def adresse_pruefen(adresse: str, erlaubt: "tuple[str, ...]") -> str:
    """``adresse``, wenn sie mit einem der ``erlaubt``-Anfaenge beginnt - sonst :class:`LadeFehler`."""
    if not str(adresse or "").startswith(erlaubt):
        raise LadeFehler("wu_adresse", adresse=str(adresse or "")[:80])
    return str(adresse)


def adresse_erlaubt(adresse: str) -> bool:
    """Nur Adressen bei GitHub und Codeberg (die Antwort einer Schnittstelle bestimmt nie den Zielort allein)."""
    return str(adresse or "").startswith(_ERLAUBTE_ADRESSEN)


def ziel_erlaubt(name: str) -> bool:
    """Ein Dateiname, der nur ein Name ist - kein Pfad, keine versteckte Datei, eine erlaubte Endung."""
    return bool(name) and name == os.path.basename(name) and "\\" not in name and not name.startswith(".") \
        and name.lower().endswith(_ERLAUBTE_ENDUNGEN)


# ---------------------------------------------------------------------------
# Pruefen
# ---------------------------------------------------------------------------
Melder = Callable[..., None]


def _abbruch_melden(netz: Any, abbruch: "threading.Event | None") -> None:
    """Reicht das Ereignis an ``netz`` weiter (eine Nachbildung in den Tests kennt :meth:`Netz.abbruch_setzen` nicht)."""
    setzen = getattr(netz, "abbruch_setzen", None)
    if callable(setzen):
        setzen(abbruch)


def quellen(werkzeuge: Sequence[Werkzeug]) -> list[str]:
    """Die Quellen, die zu fragen sind - jede einmal, in Tabellenreihenfolge."""
    erg: list[str] = []
    for w in werkzeuge:
        if w.art != ART_KEINE and w.quelle and w.quelle not in erg:
            erg.append(w.quelle)
    return erg


def _aus_speicher(speicher: dict, quelle: str) -> tuple["list[Freigabe] | None", str]:
    eintrag = speicher.get(quelle)
    if isinstance(eintrag, dict) and isinstance(eintrag.get("freigaben"), list):
        return freigaben_lesen(eintrag["freigaben"]), str(eintrag.get("stand") or "")
    return None, ""


def _frisch(eintrag: Any, jetzt: float, grenze: float = FRISCH_SEKUNDEN) -> "int | None":
    """Die Zeit der gespeicherten Antwort, wenn sie juenger als ``grenze`` Sekunden ist und Freigaben traegt; sonst ``None``.

    Ohne ``zeit`` (Zwischenspeicher frueherer Fassungen), mit einer Zeit in der Zukunft (Uhr verstellt) oder ohne
    Freigabenliste wird die Quelle gefragt. Mit ``grenze`` 0 ist nichts frisch.
    """
    if not isinstance(eintrag, dict) or not isinstance(eintrag.get("freigaben"), list):
        return None
    zeit = eintrag.get("zeit")
    if isinstance(zeit, bool) or not isinstance(zeit, (int, float)):
        return None
    alter = jetzt - zeit
    return int(zeit) if 0 <= alter < grenze else None


def pruefen(werkzeuge: Sequence[Werkzeug], bestand: Bestand, netz: Any, speicher: "dict | None" = None,
            melden: "Melder | None" = None, abbruch: "threading.Event | None" = None,
            ampr_vorhanden: "Callable[[], list[tuple[str, str]]] | None" = None, ampr_ordner: str = "",
            parallel: int = 6, heute: str = "", jetzt: "float | None" = None,
            frisch_sekunden: "float | None" = None) -> tuple[list[Befund], dict]:
    """Fragt jede Quelle einmal ab und urteilt ueber jedes Werkzeug.

    Eine Quelle, deren gespeicherte Antwort juenger als :data:`FRISCH_SEKUNDEN` ist, wird nicht gefragt: GitHub zaehlt
    ohne Anmeldung auch die bedingte Anfrage (304) gegen die 60 je Stunde. Fuer sie gilt der gespeicherte Stand - ohne
    Meldung und ohne "Stand vom" (der ist fuer nicht erreichbare Quellen). Gesagt wird es trotzdem: einmal
    ``melden("frisch", anzahl=n, gesamt=m, zuletzt=unixzeit)`` vor den Anfragen, und der Fortschritt zaehlt diese Quellen
    mit.

    Args:
        netz: Ein :class:`Netz` (oder eine Nachbildung mit ``abfragen(quelle, etag)``).
        speicher: Der Zwischenspeicher (:func:`speicher_lesen`); er wird nicht veraendert.
        melden: Rueckruf ``melden("pruefe", name=quelle, fertig=n, gesamt=m)`` nach jeder Quelle (auch jeder nicht
            gefragten) und ``melden("frisch", anzahl=n, gesamt=m, zuletzt=unixzeit)`` - aus einem Arbeitsfaden, die
            Oberflaeche darf dort kein Widget anfassen.
        frisch_sekunden: Eigene Frist statt :data:`FRISCH_SEKUNDEN`; 0 fragt jede Quelle. Fuer Aufrufer, die angemeldet
            fragen (der Tagescheck des Projekts mit Token: 5000 Anfragen je Stunde) und ohne ``melden`` sonst still den
            gespeicherten Stand berichteten (Gesamtpruefung 01.12.2026, Runde 3).
        abbruch: Wird sie gesetzt, enden die laufenden Anfragen, und es werden keine weiteren Quellen gefragt; fuer beide gilt der
            Zwischenspeicher.
        ampr_vorhanden: Rueckruf fuer die Paare ``(Fassung, Variante)`` im AMPR-Bestand.
        ampr_ordner: Der Ordner "AMPR EMU updates".
        heute: Nur fuer Tests - das Datum, das als Stand gespeichert wird.
        jetzt: Nur fuer Tests - die Unix-Zeit, gegen die das Alter der gespeicherten Antworten gemessen und die als
            ``zeit`` gespeichert wird.

    Returns:
        ``(Befunde in Tabellenreihenfolge, neuer Zwischenspeicher)``.
    """
    _abbruch_melden(netz, abbruch)
    heute = heute or datetime.date.today().isoformat()
    jetzt = time.time() if jetzt is None else jetzt
    alle = quellen(werkzeuge)
    # Nur, was heute in der Tabelle steht: Eine Quelle, die aus der Tabelle verschwunden ist, bleibt nicht im Speicher liegen.
    neuer = {q: v for q, v in (speicher or {}).items() if q in alle}
    antworten: dict[str, tuple["list[Freigabe] | None", str, str]] = {}

    # Was in der letzten Stunde schon beantwortet wurde, wird nicht noch einmal gefragt (siehe oben).
    grenze = FRISCH_SEKUNDEN if frisch_sekunden is None else frisch_sekunden
    frisch: dict[str, int] = {}
    for quelle in alle:
        zeit = _frisch(neuer.get(quelle), jetzt, grenze)
        if zeit is not None:
            frisch[quelle] = zeit
            antworten[quelle] = (_aus_speicher(neuer, quelle)[0], "", "")
    zu_fragen = [q for q in alle if q not in frisch]
    fertig = 0
    if frisch and melden is not None:
        melden("frisch", anzahl=len(frisch), gesamt=len(alle), zuletzt=max(frisch.values()))
    for quelle in frisch:
        fertig += 1
        if melden is not None:
            melden("pruefe", name=quelle, fertig=fertig, gesamt=len(alle))

    # Vorher gelesen: Die Faeden fassen den Zwischenspeicher nicht an, nur der Sammler unten schreibt hinein.
    etags = {q: str((neuer.get(q) or {}).get("etag") or "") for q in zu_fragen}

    def _fragen(quelle: str) -> tuple[str, "Antwort | None", str]:
        if abbruch is not None and abbruch.is_set():
            return quelle, None, MELDUNG_ABGEBROCHEN
        try:
            return quelle, netz.abfragen(quelle, etags[quelle]), ""
        except Abgebrochen:
            return quelle, None, MELDUNG_ABGEBROCHEN
        except Exception as exc:  # noqa: BLE001
            return quelle, None, _kurz(exc)

    if zu_fragen:
        with ThreadPoolExecutor(max_workers=max(1, min(parallel, len(zu_fragen)))) as pool:
            laufend = [pool.submit(_fragen, q) for q in zu_fragen]
            for zukunft in as_completed(laufend):
                quelle, antwort, fehler = zukunft.result()
                freigaben: "list[Freigabe] | None" = None
                meldung = fehler
                if antwort is not None:
                    if antwort.status == 200:
                        if _ist_liste(antwort.text):
                            freigaben = freigaben_lesen(antwort.text)
                            neuer[quelle] = {"etag": antwort.etag, "stand": heute, "zeit": int(jetzt),
                                             "freigaben": freigaben_als_daten(freigaben)}
                        else:
                            meldung = MELDUNG_ANTWORT
                    elif antwort.status == 304:
                        freigaben, _stand = _aus_speicher(neuer, quelle)
                        if freigaben is None:
                            meldung = MELDUNG_ANTWORT
                        else:
                            neuer[quelle] = {**neuer[quelle], "stand": heute, "zeit": int(jetzt)}
                    elif antwort.status == 429:
                        meldung = MELDUNG_LIMIT + (":%d" % antwort.zuruecksetzen if antwort.zuruecksetzen else "")
                    elif antwort.status == 404:
                        meldung = MELDUNG_NICHT_GEFUNDEN
                    else:
                        meldung = "%s:%d" % (MELDUNG_NETZ, antwort.status)
                stand = ""
                if freigaben is None:
                    freigaben, stand = _aus_speicher(neuer, quelle)
                antworten[quelle] = (freigaben, meldung, stand if meldung else "")
                fertig += 1
                if melden is not None:
                    melden("pruefe", name=quelle, fertig=fertig, gesamt=len(alle))

    amprs = list(ampr_vorhanden() if ampr_vorhanden is not None else [])
    befunde: list[Befund] = []
    for w in werkzeuge:
        freigaben, meldung, stand = antworten.get(w.quelle, (None, "", ""))
        befunde.append(_urteil(w, bestand, freigaben, meldung, stand, amprs, ampr_ordner))
    return befunde, neuer


def _urteil(w: Werkzeug, bestand: Bestand, freigaben: "Sequence[Freigabe] | None", fehler: str, stand: str,
            ampr_vorhanden: Sequence[tuple[str, str]], ampr_ordner: str) -> Befund:
    if w.art == ART_EMU:
        return beurteilen_emu(w, freigaben, fehler, stand, list(ampr_vorhanden), ampr_ordner)
    return beurteilen(w, lokale_fassung(w, bestand), freigaben, fehler, stand)


def neu_beurteilen(befund: Befund, bestand: Bestand, speicher: dict,
                   ampr_vorhanden: Sequence[tuple[str, str]] = (), ampr_ordner: str = "") -> Befund:
    """Urteilt noch einmal ueber ein Werkzeug - ohne Netz, aus dem Zwischenspeicher.

    Nach dem Holen: Der Bestand hat sich geaendert, die Freigaben nicht. Ein Fehler der Abfrage und der Stand des
    alten Befunds bleiben erhalten (eine Quelle, die vorhin nicht antwortete, ist es jetzt auch nicht). Meldungen des
    Urteils selbst (:data:`MELDUNG_NEUERE_UNLESBAR`, :data:`MELDUNG_LOKAL_UNLESBAR` ...) werden neu gerechnet - als
    Fehler weitergereicht, hielten sie das neue Urteil fest (vorher sprang "neuere Freigabe unlesbar" nach dem Holen
    still auf "aktuell"; Gesamtpruefung 27.11.2026).
    """
    freigaben, _stand = _aus_speicher(speicher, befund.werkzeug.quelle)
    fehler = ""
    if befund.meldung in ABFRAGE_MELDUNGEN:
        fehler = befund.meldung + (":" + befund.detail if befund.detail else "")
    return _urteil(befund.werkzeug, bestand, freigaben, fehler, befund.stand, ampr_vorhanden, ampr_ordner)


# ---------------------------------------------------------------------------
# Holen
# ---------------------------------------------------------------------------
@dataclass
class Ergebnis:
    #: Pfade der abgelegten Dateien.
    abgelegt: list[str] = field(default_factory=list)
    #: ``Name: Grund`` je Werkzeug, das nicht geholt werden konnte.
    fehler: list[str] = field(default_factory=list)
    #: Dateien, deren Freigabe keine Pruefsumme fuehrt (nur die Groesse wurde geprueft).
    ohne_summe: list[str] = field(default_factory=list)
    #: Werkzeuge, die vollstaendig geholt wurden.
    fertig: list[str] = field(default_factory=list)
    abgebrochen: bool = False


def _soll_summe(teil: Teil, netz: Any) -> str:
    """Die erwartete SHA-256 (klein geschrieben) - aus der Freigabe oder der danebenliegenden Datei; sonst leer."""
    if teil.digest.lower().startswith("sha256:"):
        return teil.digest.split(":", 1)[1].strip().lower()
    if teil.pruefsumme_adresse:
        text = netz.bytes(teil.pruefsumme_adresse, 4096).decode("utf-8", "replace")
        treffer = re.search(r"\b([0-9a-fA-F]{64})\b", text)
        if treffer:
            return treffer.group(1).lower()
    return ""


#: Endungen von Dateien, die das Programm auf dem PC startet (der Host des WebKit Autoloaders). Ohne Pruefsumme in der
#: Freigabe werden sie nie abgelegt - wie bei :func:`webkit_host_holen` (Gesamtpruefung 23.11.2026).
PC_PROGRAMM_ENDUNGEN = (".exe", ".py")


def _ablegen_alle(geladen: "Sequence[tuple[Teil, str]]", basis: str) -> list[str]:
    """Legt alle Teile eines Werkzeugs ab - ganz oder gar nicht.

    Erst kommt jedes Teil als ``<Ziel>.teil`` neben sein Ziel (Kopieren kann scheitern: Platte voll, Virenscanner); erst wenn
    alle Kopien stehen, werden sie per ``os.replace`` umbenannt. Bis zum 23.11.2026 lag nach einem Fehler beim zweiten Teil
    das erste schon an seinem Platz - beim WebKit Autoloader ein Host ohne passenden Installer (Gesamtpruefung).
    """
    vorbereitet: list[tuple[str, str]] = []
    try:
        for teil, vorlaeufig in geladen:
            for ort in teil.orte:
                ordner = os.path.join(update_ordner(basis), ort)
                os.makedirs(ordner, exist_ok=True)
                ziel = os.path.join(ordner, teil.ziel)
                # Eigener Name je Lauf: Die Seite "WebKit Autoloader" und das Fenster "Updates" (oder zwei Programmfenster)
                # koennen dieselbe Datei zugleich holen (Gesamtpruefung 30.12.2026).
                zwischen = "%s.%s.teil" % (ziel, uuid.uuid4().hex[:8])
                vorbereitet.append((zwischen, ziel))
                shutil.copyfile(vorlaeufig, zwischen)
    except BaseException:
        for zwischen, _ziel in vorbereitet:
            try:
                os.remove(zwischen)
            except OSError:
                pass
        raise
    # Auch das Umbenennen ganz oder gar nicht: Eine vorhandene Datei kommt erst beiseite (``.alt``); scheitert ein spaeteres Teil
    # (Ziel gesperrt, schreibgeschuetzt), gehen die schon gesetzten zurueck (Gesamtpruefung 23.11.2026, Gegenlese).
    beiseite: list[tuple[str, str]] = []
    gesetzt: list[str] = []
    try:
        for zwischen, ziel in vorbereitet:
            if os.path.exists(ziel):
                alt = ziel + ".alt"
                os.replace(ziel, alt)
                beiseite.append((alt, ziel))
            os.replace(zwischen, ziel)
            gesetzt.append(ziel)
    except BaseException:
        for ziel in gesetzt:
            try:
                os.remove(ziel)
            except OSError:
                pass
        for alt, ziel in beiseite:
            try:
                os.replace(alt, ziel)
            except OSError:
                logger.warning("Werkzeug-Update: %s liess sich nicht zuruecklegen (liegt als %s)", ziel, alt)
        for zwischen, _ziel in vorbereitet:
            try:
                os.remove(zwischen)
            except OSError:
                pass
        raise
    for alt, _ziel in beiseite:
        try:
            os.remove(alt)
        except OSError:
            pass
    return gesetzt


def holen(befunde: Sequence[Befund], basis: str, netz: Any, melden: "Melder | None" = None,
          abbruch: "threading.Event | None" = None) -> Ergebnis:
    """Holt die Dateien der gewaehlten Befunde nach ``<basis>/Werkzeug-Updates/<Ort>/``.

    Je Werkzeug alles oder nichts: Erst werden alle Teile geladen und geprueft (Groesse, SHA-256), dann erst
    kommen sie an ihren Platz. Ein Fehler bei einem Werkzeug haelt die uebrigen nicht auf.

    Args:
        melden: ``melden("hole", name=Werkzeug, text=Datei, fertig=Bytes, gesamt=Bytes)``,
            ``melden("abgelegt", name=..., text=Pfad)``, ``melden("fehler", name=..., text=Grund)`` und
            ``melden("ohne_summe", name=..., text=Datei)``.
    """
    _abbruch_melden(netz, abbruch)
    ergebnis = Ergebnis()
    ordner = update_ordner(basis)
    for befund in befunde:
        if not befund.ladbar or not befund.teile:
            continue
        if abbruch is not None and abbruch.is_set():
            ergebnis.abgebrochen = True
            break
        name = befund.werkzeug.name
        geladen: list[tuple[Teil, str]] = []
        ohne_summe: list[str] = []
        try:
            os.makedirs(ordner, exist_ok=True)
            for teil in befund.teile:
                if abbruch is not None and abbruch.is_set():
                    raise Abgebrochen()               # keine neue Verbindung mehr aufmachen
                if not adresse_erlaubt(teil.adresse):
                    raise LadeFehler("wu_adresse", adresse=teil.adresse[:80])
                if not ziel_erlaubt(teil.ziel) or any(o not in ORTE for o in teil.orte):
                    raise LadeFehler("wu_ziel", ziel=teil.ziel)
                vorlaeufig = os.path.join(ordner, ".%s.teil" % uuid.uuid4().hex)
                geladen.append((teil, vorlaeufig))
                groesse, summe = netz.laden(
                    teil.adresse, vorlaeufig,
                    (lambda f, g, t=teil: melden("hole", name=name, text=t.ziel, fertig=f, gesamt=g)) if melden else None,
                    abbruch)
                if teil.groesse and groesse != teil.groesse:
                    raise LadeFehler("wu_groesse", ziel=teil.ziel, ist=groesse, soll=teil.groesse)
                soll = _soll_summe(teil, netz)
                if soll and soll != summe:
                    raise LadeFehler("wu_sha", ziel=teil.ziel)
                if not soll:
                    if teil.ziel.lower().endswith(PC_PROGRAMM_ENDUNGEN):
                        raise LadeFehler("wu_ohne_sha", ziel=teil.ziel)
                    ohne_summe.append(teil.ziel)
            pfade = _ablegen_alle(geladen, basis)
            ergebnis.abgelegt.extend(pfade)
            ergebnis.ohne_summe.extend(ohne_summe)
            ergebnis.fertig.append(name)
            if melden is not None:
                for pfad in pfade:
                    melden("abgelegt", name=name, text=pfad)
                for datei in ohne_summe:
                    melden("ohne_summe", name=name, text=datei)
        except Abgebrochen:
            ergebnis.abgebrochen = True
            break
        except Exception as exc:  # noqa: BLE001
            grund = konsole_ftp.Meldung(str(exc).strip() or type(exc).__name__, exc)
            ergebnis.fehler.append(konsole_ftp.Meldung("%s: %s" % (name, grund), exc, "%s: " % name))
            if melden is not None:
                melden("fehler", name=name, text=grund)
        finally:
            for _teil, vorlaeufig in geladen:
                try:
                    os.remove(vorlaeufig)
                except OSError:
                    pass
    return ergebnis


# ---------------------------------------------------------------------------
# Der Host des WebKit Autoloaders - erst beim Klick, nicht mit dem Programm
# ---------------------------------------------------------------------------
#: Anhang-Namen der beiden Hosts (``{f}`` = die Fassung, z. B. ``0.6.2``); der Installer liegt weiter bei.
WEBKIT_HOST_ANHANG = {"exe": "webkit-autoloader-host_v{f}.exe", "py": "webkit-autoloader-host_v{f}.py"}

#: Warum ein Host nicht zu bekommen war (die Oberflaeche uebersetzt es).
HOST_NETZ = "netz"
HOST_LIMIT = "limit"
HOST_KEINE_FREIGABE = "keine_freigabe"
HOST_KEINE_DATEI = "keine_datei"
HOST_OHNE_SUMME = "ohne_summe"
HOST_PRUEFSUMME = "pruefsumme"
HOST_ABLAGE = "ablage"
HOST_ABGEBROCHEN = "abgebrochen"
HOST_SONST = "sonst"
HOST_GRUENDE = (HOST_NETZ, HOST_LIMIT, HOST_KEINE_FREIGABE, HOST_KEINE_DATEI, HOST_OHNE_SUMME, HOST_PRUEFSUMME,
                HOST_ABLAGE, HOST_ABGEBROCHEN, HOST_SONST)

#: Fehlernummern, die von der eigenen Platte kommen (voll, gesperrt, schreibgeschuetzt, Ordner weg) - nicht aus dem Netz.
_ABLAGE_ERRNO = frozenset(getattr(errno, n) for n in ("ENOSPC", "EACCES", "EPERM", "EROFS", "ENOENT", "ENOTDIR", "EISDIR",
                                                      "EIO", "EDQUOT", "EFBIG", "EMFILE", "ENAMETOOLONG") if hasattr(errno, n))


def _lade_grund(ergebnis: Ergebnis) -> tuple[str, str]:
    """``(HOST_*-Grund, Rohtext)`` eines gescheiterten :func:`holen` mit einem Werkzeug.

    Bis zum 30.12.2026 hiess alles, was keine Pruefsumme nannte, "Keine Verbindung zu GitHub" - auch eine volle Platte oder ein
    gesperrter Ordner (Gesamtpruefung, W4). Der Rohtext behaelt seine Ausnahme: Die Oberflaeche uebersetzt ihn
    (``konsole_ftp.meldung_text``).
    """
    ursache = getattr(ergebnis.fehler[0], "ursache", None) if ergebnis.fehler else None
    if ursache is None:
        return HOST_SONST, "; ".join(ergebnis.fehler) or "nichts abgelegt"
    text = konsole_ftp.Meldung(_grund(ursache), ursache)
    if isinstance(ursache, LadeFehler):
        return HOST_PRUEFSUMME if ursache.art in ("wu_sha", "wu_groesse") else HOST_SONST, text
    # ``ssl.SSLError`` ist auch ein ``OSError``, zaehlt aber nach eigenen Nummern (1 = Protokollfehler, sonst EPERM).
    if isinstance(ursache, OSError) and not isinstance(ursache, (urllib.error.URLError, ConnectionError, TimeoutError, ssl.SSLError)) \
            and ursache.errno in _ABLAGE_ERRNO:
        return HOST_ABLAGE, text
    return HOST_NETZ, text


class HostErgebnis(NamedTuple):
    #: Pfad der abgelegten Datei; leer, wenn nichts geholt wurde.
    pfad: str = ""
    #: Einer der ``HOST_*``-Werte, leer bei Erfolg.
    fehler: str = ""
    #: Rohtext des Grundes (fuer das Protokoll).
    detail: str = ""


def webkit_host_holen(art: str, fassung: str, basis: str, netz: Any, melden: "Melder | None" = None,
                      abbruch: "threading.Event | None" = None) -> HostErgebnis:
    """Holt den Host (``exe`` oder ``py``) genau dieser Fassung nach ``<basis>/Werkzeug-Updates/PS5 WebKit Autoloader/``.

    Seit v1.9.90 liegen die Hosts nicht mehr im Programm: Die Freigabe ``v<fassung>`` des Autors wird nachgeschlagen,
    die Datei geladen und gegen den SHA-256 der Freigabe geprueft, erst dann kommt sie an ihren Platz. **Ohne Pruefsumme
    in der Freigabe wird nichts geladen** - ein Programm, das gleich gestartet wird, nimmt man nicht ungeprueft.
    Netzzugriff nur, wenn der Aufrufer diese Funktion ruft (Knopfdruck).

    Args:
        art: ``"exe"`` oder ``"py"``.
        fassung: Eine Nummer wie ``"0.6.2"``; die Freigabe muss genau ``v0.6.2`` heissen (Vorabmarken zaehlen nicht).
        melden: wie bei :func:`holen` (``melden("hole", name=..., text=Datei, fertig=Bytes, gesamt=Bytes)``).
    """
    vorlage = WEBKIT_HOST_ANHANG.get(art)
    if not vorlage or not _SICHER.fullmatch(fassung or ""):
        return HostErgebnis("", HOST_SONST, "Angabe unbrauchbar: %s %s" % (art, fassung))
    w = werkzeug("webkit")
    if w is None or not w.quelle:
        return HostErgebnis("", HOST_SONST, "keine Quelle")
    try:
        # Die gewaehlte Fassung kann weit hinten liegen (0.4.0 ist laengst nicht mehr unter den 12 neuesten): eine Seite mit
        # 100 Freigaben statt der ueblichen 12 (Gesamtpruefung 27.11.2026 - sonst hiess es "keine Freigabe", obwohl es sie gibt).
        antwort = netz.abfragen(w.quelle, anzahl=WEBKIT_HOST_FREIGABEN)
    except Exception as exc:  # noqa: BLE001
        return HostErgebnis("", HOST_NETZ, _grund(exc))
    if antwort.status == 429:
        return HostErgebnis("", HOST_LIMIT, "HTTP 429")
    if antwort.status != 200:
        return HostErgebnis("", HOST_NETZ, "HTTP %s" % antwort.status)
    marke = "v%s" % fassung
    freigabe = next((f for f in freigaben_lesen(antwort.text) if not f.entwurf and f.tag.lower() == marke.lower()),
                    None)
    if freigabe is None:
        return HostErgebnis("", HOST_KEINE_FREIGABE, marke)
    einzeln = Werkzeug(w.schluessel, w.name, w.gruppe, w.quelle, ordner=w.ordner, muster=w.muster,
                       dateien=(Datei(vorlage, vorlage, (ORT_WEBKIT,)),))
    teile = _teile(einzeln, freigabe, fassung)
    if not teile:
        return HostErgebnis("", HOST_KEINE_DATEI, vorlage.replace("{f}", fassung))
    teil = teile[0]
    if not teil.digest and not teil.pruefsumme_adresse:
        return HostErgebnis("", HOST_OHNE_SUMME, teil.ziel)
    befund = Befund(werkzeug=einzeln, status=STATUS_NEU, neu=fassung, teile=teile)
    ergebnis = holen([befund], basis, netz, melden, abbruch)
    if ergebnis.abgebrochen:
        return HostErgebnis("", HOST_ABGEBROCHEN, "")
    if ergebnis.fehler or not ergebnis.abgelegt:
        return HostErgebnis("", *_lade_grund(ergebnis))
    if ergebnis.ohne_summe:                      # nicht vorgesehen (oben ausgeschlossen) - trotzdem nie behalten
        for pfad in ergebnis.abgelegt:
            try:
                os.remove(pfad)
            except OSError:
                pass
        return HostErgebnis("", HOST_OHNE_SUMME, teil.ziel)
    return HostErgebnis(ergebnis.abgelegt[0], "", "")


#: Der Installer - das Teil, das :func:`webkit_neueste_holen` von selbst holt (in den WebKit-Ordner und zu den Payloads).
WEBKIT_INSTALLER_ANHANG = "webkit-autoloader-installer_v{f}.elf"
_WEBKIT_FASSUNG = re.compile(r"\d+(?:\.\d+)*")


class WebkitStand(NamedTuple):
    #: Die neueste fertige Fassung des Autors; leer, wenn sie nicht zu erfahren war.
    neueste: str = ""
    #: Pfad des eben geholten Installers; leer, wenn nichts zu holen war.
    pfad: str = ""
    #: Einer der ``HOST_*``-Werte, leer ohne Fehler (auch dann kann ``neueste`` bekannt sein: Das Laden schlug fehl).
    fehler: str = ""
    #: Rohtext des Grundes (fuer das Protokoll).
    detail: str = ""


def _webkit_freigaben(quelle: str, basis: str, netz: Any, jetzt: float) -> "tuple[list[Freigabe] | None, str, str]":
    """Die Freigaben des WebKit Autoloaders: ``(Freigaben, HOST_*-Grund, Rohtext)``.

    Aus dem gemeinsamen Zwischenspeicher, solange er frisch ist (:data:`FRISCH_SEKUNDEN`) - die Seite darf beliebig oft
    aufgehen, ohne GitHubs 60 Anfragen je Stunde zu verbrauchen. Nimmt die Schnittstelle nichts mehr an, antwortet die
    Webseite; sie zaehlt nicht mit (wie beim Y2JB Updater). Auch ihre Antwort gilt eine Stunde - ohne ETag, danach wird die
    Schnittstelle wieder ganz gefragt.
    """
    speicher = speicher_lesen(basis)
    if _frisch(speicher.get(quelle), jetzt) is not None:
        return _aus_speicher(speicher, quelle)[0], "", ""
    try:
        antwort = netz.abfragen(quelle, str((speicher.get(quelle) or {}).get("etag") or ""))
    except Exception as exc:  # noqa: BLE001
        return None, HOST_NETZ, _grund(exc)
    freigaben: "list[Freigabe] | None" = None
    eintrag: dict[str, Any] = {}
    if antwort.status == 200 and _ist_liste(antwort.text):
        freigaben = freigaben_lesen(antwort.text)
        eintrag = {"etag": antwort.etag, "freigaben": freigaben_als_daten(freigaben)}
    elif antwort.status == 304:
        freigaben = _aus_speicher(speicher, quelle)[0]
        eintrag = dict(speicher.get(quelle) or {})
    if freigaben is None:
        try:
            freigaben = freigaben_lesen(netz.webseite_abfragen(quelle).text)
            eintrag = {"etag": "", "freigaben": freigaben_als_daten(freigaben)}
        except Exception as exc:  # noqa: BLE001
            logger.info("WebKit Autoloader: auch die GitHub-Webseite war nicht lesbar: %s", exc)
    if freigaben is not None:
        # Neu lesen: Waehrend der Anfrage kann das Fenster "Updates" seine Antworten geschrieben haben.
        speicher = speicher_lesen(basis)
        speicher[quelle] = {**eintrag, "stand": datetime.date.today().isoformat(), "zeit": int(jetzt)}
        speicher_schreiben(basis, speicher)
        return freigaben, "", ""
    return None, HOST_LIMIT if antwort.status == 429 else HOST_NETZ, "HTTP %s" % antwort.status


def webkit_neueste_holen(basis: str, vorhanden: Sequence[str], netz: Any, melden: "Melder | None" = None,
                         abbruch: "threading.Event | None" = None, jetzt: "float | None" = None) -> WebkitStand:
    """Sieht nach der neuesten Fassung des WebKit Autoloaders und holt ihren Installer, wenn er noch fehlt.

    Nutzerwunsch 30.12.2026: Auf der Seite "WebKit Autoloader" soll immer die aktuelle Fassung stehen. Bis dahin las sie nur die
    Ordner, und "(neueste)" hiess: die neueste, die zufaellig vorliegt (v0.9.0, als es v0.9.1 schon gab). Geholt wird nur der
    Installer (2 MB); die Hosts kommen weiter beim ersten Start (:func:`webkit_host_holen`). Vorabfassungen zaehlen nicht, und
    es gilt die hoechste Nummer, nicht die oberste Freigabe. **Ohne Pruefsumme in der Freigabe wird nichts geladen.**

    Args:
        vorhanden: Die Fassungen, deren Installer vorliegt.
        jetzt: Nur fuer Tests - die Unix-Zeit, gegen die das Alter der gespeicherten Antwort gemessen wird.
    """
    w = werkzeug("webkit")
    if w is None or not w.quelle:
        return WebkitStand(fehler=HOST_SONST, detail="keine Quelle")
    freigaben, fehler, detail = _webkit_freigaben(w.quelle, basis, netz, time.time() if jetzt is None else jetzt)
    if freigaben is None:
        return WebkitStand(fehler=fehler, detail=detail)
    einzeln = Werkzeug(w.schluessel, w.name, w.gruppe, w.quelle, ordner=w.ordner, muster=w.muster,
                       dateien=(Datei(WEBKIT_INSTALLER_ANHANG, WEBKIT_INSTALLER_ANHANG, (ORT_WEBKIT, ORT_PAYLOADS)),))
    fertige = [f for f in freigaben if not f.entwurf and not f.vorab]
    treffer = [k for k in (_kandidat(einzeln, [f]) for f in fertige)
               if k is not None and _WEBKIT_FASSUNG.fullmatch(k[1])]
    if not treffer:
        return WebkitStand(fehler=HOST_KEINE_DATEI if fertige else HOST_KEINE_FREIGABE,
                           detail=WEBKIT_INSTALLER_ANHANG.replace("{f}", "...") if fertige else w.name)
    _freigabe, neueste, teile = max(treffer, key=lambda k: fassungsschluessel(k[1]))
    if any(vergleichen(f, neueste) in ("aktuell", "neuer") for f in vorhanden):
        return WebkitStand(neueste)
    if not teile[0].digest and not teile[0].pruefsumme_adresse:
        return WebkitStand(neueste, "", HOST_OHNE_SUMME, teile[0].ziel)
    ergebnis = holen([Befund(werkzeug=einzeln, status=STATUS_NEU, neu=neueste, teile=teile)], basis, netz, melden, abbruch)
    if ergebnis.abgebrochen:
        return WebkitStand(neueste, "", HOST_ABGEBROCHEN, "")
    if ergebnis.fehler or not ergebnis.abgelegt:
        return WebkitStand(neueste, "", *_lade_grund(ergebnis))
    return WebkitStand(neueste, ergebnis.abgelegt[0], "", "")


#: Ergebnisse von :func:`webkit_host_pruefen`.
HOST_GLEICH = "gleich"
HOST_ANDERS = "anders"
HOST_UNBEKANNT = "unbekannt"


def webkit_host_pruefen(art: str, fassung: str, pfad: str, netz: Any) -> "tuple[str, str, str]":
    """Vergleicht eine vorhandene Host-Datei mit dem SHA-256 der Freigabe ``v<fassung>`` - vor jedem Start.

    Gesamtpruefung 28.11.2026 (Sicherheit): Der Host liegt im Update-Ordner unter ``%APPDATA%``, den jedes Programm des
    Anwenders ohne Adminrechte aendern kann, und er wird mit Adminrechten gestartet. Geprueft wurde nur beim Laden - ein
    ausgetauschter Host (oder eine hoehere Fassungsnummer daneben) lief danach als Administrator. Die Pruefsumme kommt deshalb
    nicht aus einer Datei auf dem Rechner (die waere ebenso aenderbar), sondern wieder aus der Freigabe.

    Antwortet GitHub, aber es fehlen Freigabe, Datei oder Pruefsumme, kann die Datei nicht von :func:`webkit_host_holen` stammen
    (das legt nie ohne Pruefsumme ab): ``HOST_ANDERS``, nicht "unbekannt" (Runde 2 - sonst liess eine hingelegte
    ``..._v9.9.9.exe`` nur noch die Rueckfrage zwischen sich und dem Start).

    Returns:
        ``(urteil, code, detail)``: ``urteil`` ist ``HOST_GLEICH``, ``HOST_ANDERS`` oder ``HOST_UNBEKANNT`` (Netz weg,
        Anfragegrenze); ``code`` einer der ``HOST_*``-Gruende (die Oberflaeche uebersetzt ``webkit.dl_grund_<code>``),
        ``detail`` der Rohtext fuer das Protokoll.
    """
    vorlage = WEBKIT_HOST_ANHANG.get(art)
    if not vorlage or not _SICHER.fullmatch(fassung or ""):
        return HOST_ANDERS, HOST_SONST, "Angabe unbrauchbar: %s %s" % (art, fassung)
    w = werkzeug("webkit")
    if w is None or not w.quelle:
        return HOST_UNBEKANNT, HOST_SONST, "keine Quelle"
    try:
        antwort = netz.abfragen(w.quelle, anzahl=WEBKIT_HOST_FREIGABEN)
    except Exception as exc:  # noqa: BLE001
        return HOST_UNBEKANNT, HOST_NETZ, _grund(exc)
    if antwort.status == 429:
        return HOST_UNBEKANNT, HOST_LIMIT, "HTTP 429"
    if antwort.status != 200:
        return HOST_UNBEKANNT, HOST_NETZ, "HTTP %s" % antwort.status
    marke = "v%s" % fassung
    freigabe = next((f for f in freigaben_lesen(antwort.text) if not f.entwurf and f.tag.lower() == marke.lower()),
                    None)
    if freigabe is None:
        return HOST_ANDERS, HOST_KEINE_FREIGABE, marke
    einzeln = Werkzeug(w.schluessel, w.name, w.gruppe, w.quelle, ordner=w.ordner, muster=w.muster,
                       dateien=(Datei(vorlage, vorlage, (ORT_WEBKIT,)),))
    teile = _teile(einzeln, freigabe, fassung)
    if not teile:
        return HOST_ANDERS, HOST_KEINE_DATEI, vorlage.replace("{f}", fassung)
    try:
        soll = _soll_summe(teile[0], netz)
    except Exception as exc:  # noqa: BLE001 - die danebenliegende .sha256 war nicht zu holen
        return HOST_UNBEKANNT, HOST_NETZ, _grund(exc)
    if not soll:
        return HOST_ANDERS, HOST_OHNE_SUMME, teile[0].ziel
    summe = hashlib.sha256()
    try:
        with open(pfad, "rb") as fh:
            for block in iter(lambda: fh.read(1 << 20), b""):
                summe.update(block)
    except OSError as exc:
        return HOST_UNBEKANNT, HOST_SONST, str(exc)
    if summe.hexdigest().lower() != soll:
        return HOST_ANDERS, HOST_PRUEFSUMME, "SHA-256 %s statt %s" % (summe.hexdigest()[:16], soll[:16])
    return HOST_GLEICH, "", ""


def holen_emu(befund: Befund, ordner: str, netz: Any) -> tuple[list[str], list[str]]:
    """Legt die AMPR-Angebote eines Befunds ab (``ampr_updates.holen``): ``(abgelegt, Fehler)``."""
    for angebot in befund.ampr:
        if not adresse_erlaubt(angebot.adresse):
            ursache = LadeFehler("wu_adresse", adresse=angebot.adresse[:80])
            return [], [konsole_ftp.Meldung(str(ursache), ursache)]
    return ampr_updates.holen(ordner, list(befund.ampr), lambda adresse: netz.bytes(adresse))


# ---------------------------------------------------------------------------
# Der Update-Ordner im Programm
# ---------------------------------------------------------------------------
def beste_datei(muster: str, ordner_liste: Sequence[str]) -> str:
    """Die Datei mit der hoechsten Fassung, die ``muster`` ueber mehrere Ordner trifft ("" ohne Treffer).

    Bei gleichem Namen gewinnt der Ordner weiter vorn (der mitgelieferte), bei gleicher Fassung und verschiedenem
    Namen der Name. Die Ordner muessen nicht existieren.

    Gehoert das Muster zu genau einem Eintrag der Tabelle mit eigenem Modus (``tag``, ``rc``, ``datum8``, ``datum``), wird nach
    dessen Fassung sortiert wie in :func:`lokale_fassung` - sonst gewaenne ``PS5Save_v4.elf`` gegen ``PS5Save_v10.elf`` und eine
    elfstellige Lauf-Nummer gegen eine zwoelfstellige (Name statt Zahl; Pruefrunde 16, H-5).
    """
    if not muster:
        return ""
    gesehen: dict[str, str] = {}
    for ordner in ordner_liste:
        if not ordner:
            continue
        for name in _dateien_in(ordner):
            if fnmatch.fnmatchcase(name.lower(), muster.lower()) and name.lower() not in gesehen:
                gesehen[name.lower()] = os.path.join(ordner, name)
    if not gesehen:
        return ""
    return gesehen[max(gesehen, key=_sortierung_fuer(muster))]


def _sortierung_fuer(muster: str) -> "Callable[[str], tuple[Any, ...]]":
    """Sortierschluessel fuer die Dateien eines Musters: :func:`datei_schluessel`, ausser das Muster gehoert zu genau einem Eintrag
    mit eigenem Modus - dann dessen Fassung (unlesbare Namen zuunterst, bei Gleichstand der Name).

    Verglichen wird ohne Gross-/Kleinschreibung wie in :func:`beste_datei`, das die Namen klein uebergibt (``ps5save_v10.elf``
    gegen die Vorlage ``PS5Save_v{f}.elf``)."""
    eintraege = [w for w in WERKZEUGE if not w.lokal and w.muster and w.muster.lower() == muster.lower()]
    if len(eintraege) != 1 or eintraege[0].modus in ("zahl", "nur_zahl"):
        return datei_schluessel
    w = eintraege[0]
    vorlage = _vorlage(w).lower()

    def schluessel(name: str) -> tuple[Any, ...]:
        stamm = os.path.basename(name).lower()
        fassung = fassung_aus_datei(stamm, w.modus, vorlage)
        wert = _schluessel(fassung, w.modus) if fassung else ()
        return (1, wert, stamm.lower()) if wert else (0, (), stamm.lower())
    return schluessel
