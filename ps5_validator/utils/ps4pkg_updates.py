# -*- coding: utf-8 -*-
"""Offizielle Updates eines PS4-Titels: nachsehen, was es gibt, und laden.

Sony veroeffentlicht zu jedem Titel eine kleine XML-Datei (``<TitleID>-ver.xml``),
die die neueste Update-Fassung nennt und - wenn es eine gibt - auf ein
JSON-Verzeichnis (``manifest_url``) mit den einzelnen Teilen des Pakets
verweist. Die Adresse der XML ist durch einen HMAC-SHA256 ueber ``np_<TitleID>``
gesichert; der Schluessel ist der oeffentlich bekannte der ShellCore-Firmware.

Das Verfahren steht in OrbisPkgTool (``Psn/UpdateCheck.cs``, MIT-Lizenz) und
im PS4 PKG Tool; hier steht eine eigene Fassung davon.

**Zwei Teile, bewusst getrennt** (wie ``aktualisierungen``):

* **Das Urteil** - reine Funktionen auf Texten. Sie bauen die Adresse und
  lesen XML und JSON, ohne etwas zu holen.
* **Das Holen** - kommt als Rueckruf herein (``holen``). Tests reichen eine
  Nachbildung mit, das Programm :func:`standard_holen`.

Das Modul bleibt sprachfrei; Fehler tragen einen festen Schluessel in
``UpdateFehler.schluessel``.
"""
from __future__ import annotations

import hashlib
import hmac
import http.client
import json
import logging
import os
import re
import urllib.error
import urllib.parse
import urllib.request
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from typing import Callable

from ps5_validator.utils import netz_abbruch

logger = logging.getLogger("PS5Converter.ps4pkg_updates")

#: Der ShellCore-Schluessel fuer die Update-Adressen (oeffentlich bekannt).
HMAC_SCHLUESSEL = bytes([
    173, 98, 227, 127, 144, 94, 6, 188, 25, 89, 49, 66, 40, 28, 17, 44,
    236, 14, 126, 195, 233, 126, 253, 202, 239, 205, 186, 175, 166, 55, 141, 132,
])

SERVER = "http://gs-sec.ww.np.dl.playstation.net/plo/np"

#: Sonys Auslieferungsdomaene. Die Update-Antwort (XML, JSON) nennt weitere Adressen (``manifest_url``, ``pieces[].url``);
#: gefolgt wird nur solchen, die auf diese Domaene zeigen (Gesamtpruefung 11.11.2026, SEC2). Das Netz kennt dort
#: mehrere Auslieferungsrechner, darum gilt die ganze Domaene statt einer festen Hostliste.
SONY_DOMAENE = "playstation.net"


def url_erlaubt(adresse: str) -> bool:
    """Nur ``http``/``https`` und nur Hosts unter ``playstation.net`` - kein ``file://``, kein fremder Rechner."""
    try:
        zerlegt = urllib.parse.urlparse(str(adresse or "").strip())
    except ValueError:
        return False
    if zerlegt.scheme.lower() not in ("http", "https") or not zerlegt.hostname:
        return False
    # Sonys Adressen tragen weder Zugangsdaten noch Rueckwaertsstriche; beides sind Verwechslungstricks.
    if zerlegt.username is not None or "\\" in str(adresse):
        return False
    host = zerlegt.hostname.lower()
    return host == SONY_DOMAENE or host.endswith("." + SONY_DOMAENE)


def _antwort_pruefen(antwort: object, adresse: str) -> None:
    """Nach einer Umleitung muss die Endadresse noch bei Sony liegen; sonst wird nichts gelesen."""
    endadresse = getattr(antwort, "url", None) or (antwort.geturl() if hasattr(antwort, "geturl") else None)
    if isinstance(endadresse, str) and endadresse and not url_erlaubt(endadresse):
        close = getattr(antwort, "close", None)
        if callable(close):
            close()
        raise UpdateFehler("host_fremd", adresse)

#: Wie sich das Programm beim Server meldet.
BENUTZERAGENT = "PS5-Image-Converter-PS4-Updates"

_TITLE_ID = re.compile(r"^[A-Z]{4}\d{5}$")


class UpdateFehler(Exception):
    """Die Abfrage oder der Download ist gescheitert; ``schluessel`` nennt den Grund.

    ``text`` ist der deutsche Klartext (Protokolldatei, Ausnahme); ``grund`` und ``werte`` fuellen den uebersetzten Satz
    ``ps4ota.fehler_update_<schluessel>`` und tragen nur sprachneutrale Angaben (08.12.2026, wie ``OtaFehler``).
    """

    def __init__(self, schluessel: str, text: str = "", grund: "str | None" = None, **werte: object) -> None:
        super().__init__(text or schluessel)
        self.schluessel = schluessel
        self.text = text
        self.grund = text if grund is None else grund
        self.werte = werte


@dataclass
class UpdateTeil:
    """Ein Stueck des Update-Pakets (``pieces`` im JSON-Verzeichnis)."""
    url: str
    versatz: int
    groesse: int
    hash: str


@dataclass
class UpdateVerzeichnis:
    """Das JSON hinter ``manifest_url``: Gesamtgroesse und die Teile."""
    gesamtgroesse: int = 0
    digest: str = ""
    anzahl: int = 0
    teile: list[UpdateTeil] = field(default_factory=list)


@dataclass
class UpdateInfo:
    """Was die Update-XML eines Titels sagt."""
    title_id: str = ""
    tag: str = ""
    pflicht: bool = False
    version: str = ""
    groesse: int = 0
    digest: str = ""
    verzeichnis_url: str = ""
    content_id: str = ""
    system_ver: str = ""
    typ: str = ""
    remaster: bool = False
    patchgo: bool = False
    verzeichnis: "UpdateVerzeichnis | None" = None

    @property
    def firmware_text(self) -> str:
        """Die verlangte Firmware lesbar: ``74645504`` oder ``0x04730000`` -> ``4.73``; sonst der Rohwert."""
        return system_ver_text(self.system_ver)


def system_ver_text(roh: "str | int") -> str:
    """Die Firmware aus ``system_ver``: Sony nennt sie als Zahl (dezimal oder ``0x``), ``0x04730000`` heisst 4.73.

    Die Fassung steht als BCD in den oberen zwei Byte; die unteren tragen Kennzeichen. Ein Wert, der keine
    Zahl ist oder keine gueltige Fassung ergibt, bleibt unveraendert (leer -> leer).
    """
    text = str(roh or "").strip()
    if not text:
        return ""
    try:
        wert = int(text, 0)
    except ValueError:
        return text
    haupt, neben = (wert >> 24) & 0xFF, (wert >> 16) & 0xFF
    if wert <= 0 or not ("%02X%02X" % (haupt, neben)).isdigit():
        return text
    return "%d.%02d" % (int("%02X" % haupt), int("%02X" % neben))


def title_id_gueltig(title_id: str) -> bool:
    """Vier Grossbuchstaben und fuenf Ziffern (``CUSA00001``)."""
    return bool(_TITLE_ID.match(title_id or ""))


_PS5_KENNUNG = re.compile(r"^PP[A-Z]{2}\d{5}$")


def ist_ps5(title_id: str) -> bool:
    """Eine PS5-Title-ID (``PPSA01234``, ``PPSS…``). Fuer sie gibt es hier **keine** Online-Updates.

    Gemessen am 07.10.2026: Sonys Update-Adresse mit dem PS4-Verfahren liefert fuer 16 PPSA-Titel
    durchgehend 404 (die Gegenprobe mit einem PS4-Titel antwortet), und der PS5-Verfahren-Schluessel
    steht in keiner oeffentlichen Quelle. Deshalb fragt das Programm bei PS5-Titeln gar nicht erst.
    """
    return bool(_PS5_KENNUNG.match(title_id or ""))


def update_url(title_id: str) -> str:
    """Die Adresse der Update-XML eines Titels.

    ``http://gs-sec.ww.np.dl.playstation.net/plo/np/<id>/<hmac>/<id>-ver.xml``,
    ``hmac`` = kleingeschriebenes Hex von HMAC-SHA256(Schluessel, ``np_<id>``).

    Raises:
        ValueError: ``title_id`` hat nicht die Form ``CUSA00001``.
    """
    if not title_id_gueltig(title_id):
        raise ValueError("keine PS4-Title-ID: %r" % (title_id,))
    mac = hmac.new(HMAC_SCHLUESSEL, ("np_" + title_id).encode("ascii"), hashlib.sha256).hexdigest()
    return "%s/%s/%s/%s-ver.xml" % (SERVER, title_id, mac, title_id)


def _bool(text: str) -> bool:
    return (text or "").strip().lower() in ("true", "1", "yes")


def _zahl(text: str) -> int:
    try:
        return int((text or "0").strip())
    except ValueError:
        return 0


def xml_auswerten(text: "str | bytes") -> "UpdateInfo | None":
    """Liest ``<titlepatch><tag><package .../></tag></titlepatch>``.

    Returns:
        Die Angaben - oder ``None``, wenn das Dokument keine Update-Angabe
        enthaelt (der Server antwortet fuer Titel ohne Update mit leerem oder
        andersartigem Inhalt).
    """
    roh = text if isinstance(text, bytes) else text.encode("utf-8")
    # Sonys Antwort ist ein flaches Dokument ohne Typdeklaration. Eine DOCTYPE- oder ENTITY-Angabe
    # (Entity-Aufblaehung "Billion Laughs") hat darin nichts zu suchen - gar nicht erst parsen.
    # Ein NUL-Byte verraet UTF-16/32, in dem die Suche unten nichts faende - Sony liefert UTF-8.
    if b"\x00" in roh or b"<!DOCTYPE" in roh.upper() or b"<!ENTITY" in roh.upper():
        return None
    try:
        wurzel = ET.fromstring(roh)
    except (ET.ParseError, ValueError):
        return None
    patch = wurzel if wurzel.tag == "titlepatch" else wurzel.find(".//titlepatch")
    if patch is None:
        return None
    tag = patch.find(".//tag")
    paket = tag.find(".//package") if tag is not None else None
    if tag is None or paket is None:
        return None
    # Die Title-ID aus der Antwort geht in den Dateinamen des Downloads: nur die erwartete Form zaehlt, sonst gilt die
    # angefragte (siehe ``nachsehen``). Ein ``..\..\x`` als titleid schrieb sonst ausserhalb des Zielordners.
    titel = patch.get("titleid", "")
    return UpdateInfo(
        title_id=titel if title_id_gueltig(titel) else "",
        tag=tag.get("name", ""),
        pflicht=_bool(tag.get("mandatory", "")),
        version=paket.get("version", ""),
        groesse=_zahl(paket.get("size", "")),
        digest=paket.get("digest", ""),
        verzeichnis_url=paket.get("manifest_url", ""),
        content_id=paket.get("content_id", ""),
        system_ver=paket.get("system_ver", ""),
        typ=paket.get("type", ""),
        remaster=_bool(paket.get("remaster", "")),
        patchgo=_bool(paket.get("patchgo", "")),
    )


def verzeichnis_auswerten(text: "str | bytes") -> "UpdateVerzeichnis | None":
    """Liest das JSON hinter ``manifest_url``; ``None`` bei unlesbarem Inhalt."""
    try:
        roh = json.loads(text if isinstance(text, str) else text.decode("utf-8", "replace"))
    except ValueError:
        return None
    if not isinstance(roh, dict):
        return None
    stuecke = roh.get("pieces") or []
    # Unlesbar heisst ``None`` (Gesamtpruefung 22.12.2026: ``"pieces": 5`` warf TypeError; ein Stueck mit negativer Groesse oder
    # negativem Versatz wurde uebernommen - ``herunterladen`` setzt den Versatz ungeprueft in ``seek`` und vergleicht die Groesse erst
    # nach dem Laden). Ein Verzeichnis mit einem solchen Stueck gilt als ganzes nicht: Einzelne Stuecke wegzulassen ergaebe ein Paket
    # mit Loch.
    if not isinstance(stuecke, list):
        return None
    teile = []
    for stueck in stuecke:
        if not isinstance(stueck, dict) or not stueck.get("url"):
            continue
        teil = UpdateTeil(url=str(stueck["url"]), versatz=_zahl(str(stueck.get("fileOffset", 0))),
                          groesse=_zahl(str(stueck.get("fileSize", 0))),
                          hash=str(stueck.get("hashValue", "")).lower())
        if teil.versatz < 0 or teil.groesse < 0:
            return None
        teile.append(teil)
    teile.sort(key=lambda t: t.versatz)
    return UpdateVerzeichnis(gesamtgroesse=_zahl(str(roh.get("originalFileSize", 0))),
                             digest=str(roh.get("packageDigest", "")),
                             anzahl=_zahl(str(roh.get("numberOfSplitFiles", len(teile)))), teile=teile)


def standard_holen(adresse: str, zeit: float = 20.0) -> bytes:
    """Holt eine kleine Adresse (die XML oder das JSON).

    Raises:
        UpdateFehler: ``netz`` (keine Verbindung), ``nicht_gefunden`` (404 - bei
            Sony: kein Update bekannt), ``http``, ``host_fremd`` (die Adresse liegt nicht bei Sony).
    """
    if not url_erlaubt(adresse):
        raise UpdateFehler("host_fremd", adresse)
    anfrage = urllib.request.Request(adresse, headers={"User-Agent": BENUTZERAGENT})
    try:
        with urllib.request.urlopen(anfrage, timeout=zeit) as antwort:
            _antwort_pruefen(antwort, adresse)
            return antwort.read(8 * 1024 * 1024)
    except urllib.error.HTTPError as fehler:
        if fehler.code == 404:
            raise UpdateFehler("nicht_gefunden", adresse) from fehler
        raise UpdateFehler("http", "HTTP %d: %s" % (fehler.code, adresse)) from fehler
    except (urllib.error.URLError, OSError, TimeoutError, http.client.HTTPException) as fehler:
        # HTTPException (BadStatusLine, IncompleteRead) ist kein OSError: urllib reicht sie roh durch.
        raise UpdateFehler("netz", str(fehler) or type(fehler).__name__) from fehler


def nachsehen(title_id: str, holen: "Callable[[str], bytes | str]" = standard_holen) -> "UpdateInfo | None":
    """Fragt Sony nach der neuesten Update-Fassung eines Titels.

    Returns:
        Die Angaben samt Teileverzeichnis (wenn es sich holen liess) - oder
        ``None``, wenn es zu dem Titel kein Update gibt.

    Raises:
        UpdateFehler: ``netz`` und ``http``; ein 404 gilt als „kein Update“.
        ValueError: Ungueltige Title-ID.
    """
    try:
        text = holen(update_url(title_id))
    except UpdateFehler as fehler:
        if fehler.schluessel == "nicht_gefunden":
            return None
        raise
    info = xml_auswerten(text)
    if info is None:
        return None
    if not info.title_id:
        info.title_id = title_id
    if info.verzeichnis_url:
        try:
            info.verzeichnis = verzeichnis_auswerten(holen(info.verzeichnis_url))
        except UpdateFehler:
            # Das Verzeichnis ist Beiwerk: Die Fassung ist auch ohne bekannt.
            info.verzeichnis = None
    return info


def ist_neuer(online: str, lokal: str) -> bool:
    """Ist die Online-Fassung hoeher als die lokale? Verglichen Stelle fuer Stelle als Zahl."""
    def zahlen(text: str) -> tuple[int, ...]:
        teile = re.findall(r"[0-9]{1,18}", text or "")                  # ``int`` wirft ab 4300 Ziffern (fremde Datei, Pruefrunde 5)
        return tuple(int(t) for t in teile) if teile else (0,)
    return zahlen(online) > zahlen(lokal)


def dateiname_vorschlag(info: UpdateInfo) -> str:
    """Ein Dateiname fuer das geladene Update: ``CUSA00001-patch-v01.05.pkg``."""
    sauber = re.sub(r"[^A-Za-z0-9._-]+", "_", info.version or "0").strip(".") or "0"
    titel = info.title_id if title_id_gueltig(info.title_id) else "TITLE"
    return "%s-patch-v%s.pkg" % (titel, sauber)


def _pruefsumme_fuer(wert: str):
    """Das Pruefsummenobjekt zu einem ``hashValue``: 40 Hexstellen = SHA-1, 64 = SHA-256; sonst ``None``.

    Sony nennt je Teil eine **SHA-1** (am 07.10.2026 an CUSA03877 gemessen: 40 Stellen). Bis dahin wurde
    immer SHA-256 gerechnet - jedes echte Update galt deshalb als "beschaedigt", obwohl es vollstaendig war.
    Ein unbekanntes Format prueft nur die Groesse, statt ein gutes Teil zu verwerfen.
    """
    if re.fullmatch(r"[0-9a-fA-F]{40}", wert or ""):
        return hashlib.sha1()
    if re.fullmatch(r"[0-9a-fA-F]{64}", wert or ""):
        return hashlib.sha256()
    return None


def _fertige_teile_pruefen(teildatei: str, teile: "list[UpdateTeil]", *,
                           fortschritt: "Callable[[int, int], None] | None" = None,
                           abbruch: "Callable[[], bool] | None" = None,
                           gesamt: int = 0) -> int:
    """Wie viele der als fertig vermerkten Teile in der Teildatei noch stimmen, von vorn gezaehlt.

    Bis 05.12.2026 galt beim Fortsetzen allein die Marke ``.teil.fertig``: Ein Teil, das nach dem Laden auf der
    Platte veraendert oder abgeschnitten wurde, ging ungeprueft in die fertige Datei. Jetzt wird jedes vermerkte
    Teil noch einmal gelesen - Groesse und, wo Sony eine nennt, Pruefsumme. Ab dem ersten Teil, das nicht mehr
    stimmt, wird neu geladen. Ein Teil ohne bekannte Groesse laesst sich nicht nachrechnen und wird neu geladen.
    """
    try:
        dateigroesse = os.path.getsize(teildatei)
    except OSError:
        return 0
    bestaetigt = 0
    try:
        with open(teildatei, "rb") as quelle:
            for nummer, teil in enumerate(teile):
                if teil.groesse <= 0 or teil.versatz + teil.groesse > dateigroesse:
                    logger.warning("PS4-Update: Teil %d liegt beim Fortsetzen nicht vollstaendig vor - "
                                   "wird neu geladen", nummer + 1)
                    return nummer
                pruefsumme = _pruefsumme_fuer(teil.hash)
                if pruefsumme is not None:
                    quelle.seek(teil.versatz)
                    rest = teil.groesse
                    while rest > 0:
                        if abbruch is not None and abbruch():
                            raise UpdateFehler("abgebrochen")
                        block = quelle.read(min(rest, 1 << 20))
                        if not block:
                            break
                        pruefsumme.update(block)
                        rest -= len(block)
                        if fortschritt is not None:
                            fortschritt(bestaetigt + teil.groesse - rest, gesamt)
                    if rest or pruefsumme.hexdigest() != teil.hash:
                        logger.warning("PS4-Update: Teil %d stimmt beim Fortsetzen nicht mehr mit seiner "
                                       "Pruefsumme ueberein - wird neu geladen", nummer + 1)
                        return nummer
                bestaetigt += teil.groesse
    except OSError as fehler:
        logger.warning("PS4-Update: Teildatei beim Fortsetzen nicht lesbar (%s) - wird neu geladen", fehler)
        return 0
    return len(teile)


def herunterladen(info: UpdateInfo, ziel_ordner: str, *,
                  fortschritt: "Callable[[int, int], None] | None" = None,
                  abbruch: "Callable[[], bool] | None" = None,
                  oeffnen: "Callable[[str], object] | None" = None,
                  zeit: float = 30.0) -> str:
    """Laedt die Teile des Updates und setzt sie zu einer ``.pkg`` zusammen.

    Jedes Teil wird mit seiner Pruefsumme geprueft (``hashValue`` im
    Verzeichnis, SHA-1 oder SHA-256). Geschrieben wird in eine ``.teil``-Datei; erst eine
    vollstaendige und geprueft Datei bekommt ihren Namen. Ein Abbruch oder
    Fehler loescht die Teildatei **nicht** - sie bleibt zum Fortsetzen liegen.
    Bereits fertige Teile werden dann nicht neu geladen, aber nachgerechnet
    (:func:`_fertige_teile_pruefen`); ab dem ersten, das nicht mehr stimmt,
    wird neu geladen.

    Args:
        fortschritt: ``(geladen, gesamt)`` in Bytes.
        oeffnen: Nur fuer Tests - ersetzt ``urllib.request.urlopen``.

    Returns:
        Der Pfad der fertigen Datei.

    Raises:
        UpdateFehler: ``ohne_teile`` (kein Verzeichnis), ``hash`` (ein Teil ist
            beschaedigt), ``groesse`` (ein Teil hat die falsche Laenge), ``netz``, ``http``, ``abgebrochen``,
            ``schreiben``.
    """
    verz = info.verzeichnis
    if verz is None or not verz.teile:
        raise UpdateFehler("ohne_teile", info.title_id)
    def _sony_oeffnen(adresse: str):
        # Die Adressen stammen aus der Antwort des Servers (``pieces[].url``): nur Sony, auch nach Umleitungen.
        if not url_erlaubt(adresse):
            raise UpdateFehler("host_fremd", adresse)
        antwort = urllib.request.urlopen(
            urllib.request.Request(adresse, headers={"User-Agent": BENUTZERAGENT}), timeout=zeit)
        _antwort_pruefen(antwort, adresse)
        return antwort

    opener = oeffnen or _sony_oeffnen
    os.makedirs(ziel_ordner, exist_ok=True)
    ziel = os.path.join(ziel_ordner, dateiname_vorschlag(info))
    teildatei = ziel + ".teil"
    markierung = teildatei + ".fertig"   # Zahl der fertig geschriebenen Teile
    gesamt = verz.gesamtgroesse or sum(t.groesse for t in verz.teile)
    fertig_teile = 0
    try:
        with open(markierung, "r", encoding="utf-8") as m:
            fertig_teile = max(0, int(m.read().strip() or 0))
    except (OSError, ValueError):
        fertig_teile = 0
    if fertig_teile and not os.path.isfile(teildatei):
        fertig_teile = 0
    if fertig_teile:
        fertig_teile = _fertige_teile_pruefen(teildatei, verz.teile[:fertig_teile], fortschritt=fortschritt,
                                              abbruch=abbruch, gesamt=gesamt)
    geladen = sum(t.groesse for t in verz.teile[:fertig_teile])
    try:
        modus = "r+b" if fertig_teile and os.path.isfile(teildatei) else "wb"
        with open(teildatei, modus) as ausgabe:
            for nummer, teil in enumerate(verz.teile):
                if nummer < fertig_teile:
                    continue
                ausgabe.seek(teil.versatz)
                pruefsumme = _pruefsumme_fuer(teil.hash)
                geschrieben = 0
                try:
                    # Oeffnen und Lesen reagieren auf ABBRECHEN sofort (netz_abbruch): Bis 08.11.2026 blockierte
                    # ``read(1 MiB)`` bei langsamer Leitung ueber 20 s, ``urlopen`` liess sich gar nicht unterbrechen.
                    antwort = netz_abbruch.oeffnen(lambda adresse=teil.url: opener(adresse), abbruch,
                                                   lambda: UpdateFehler("abgebrochen"))
                    with antwort, netz_abbruch.wache(antwort, abbruch):
                        while True:
                            block = netz_abbruch.stueck_lesen(antwort, abbruch, lambda: UpdateFehler("abgebrochen"))
                            if not block:
                                break
                            try:
                                ausgabe.write(block)
                            except OSError as fehler:
                                raise UpdateFehler("schreiben", str(fehler)) from fehler
                            if pruefsumme is not None:
                                pruefsumme.update(block)
                            geschrieben += len(block)
                            if fortschritt is not None:
                                fortschritt(geladen + geschrieben, gesamt)
                except urllib.error.HTTPError as fehler:
                    raise UpdateFehler("http", "HTTP %d: %s" % (fehler.code, teil.url)) from fehler
                except (urllib.error.URLError, OSError, TimeoutError, http.client.HTTPException) as fehler:
                    raise UpdateFehler("netz", str(fehler) or type(fehler).__name__) from fehler
                if teil.hash and pruefsumme is not None and pruefsumme.hexdigest() != teil.hash:
                    raise UpdateFehler("hash", "Teil %d: %s" % (nummer + 1, teil.url), grund=teil.url, teil=nummer + 1)
                if teil.groesse and geschrieben != teil.groesse:
                    # Eigene Aussage, eigener Schluessel (08.12.2026): ps4ota.fehler_update_groesse.
                    raise UpdateFehler("groesse", "Teil %d hat %d statt %d Bytes" % (nummer + 1, geschrieben, teil.groesse),
                                       grund="", teil=nummer + 1, ist=geschrieben, soll=teil.groesse)
                geladen += geschrieben
                ausgabe.flush()
                with open(markierung, "w", encoding="utf-8") as m:
                    m.write(str(nummer + 1))
    except UpdateFehler:
        raise
    except OSError as fehler:
        raise UpdateFehler("schreiben", str(fehler)) from fehler
    os.replace(teildatei, ziel)
    try:
        os.remove(markierung)
    except OSError:
        pass
    return ziel
