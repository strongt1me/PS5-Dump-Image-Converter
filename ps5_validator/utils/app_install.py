# -*- coding: utf-8 -*-
"""Installiert eine Anwendung direkt auf der PS5 - ohne Paketdatei.

Warum es diesen Weg gibt: Ein selbst gebautes Paket laesst sich zwar
installieren, aber die Kachel startet nicht. Am 29.08.2026 auf einer
echten Konsole nachgemessen - einmal mit einem Spiel-Backup, einmal mit
einem reinen Homebrew-Paket. Beide Male derselbe CE-100096-6, und im
Kernel-Protokoll derselbe Grund:

    verify_ppr_sblock_100()  error(-1) ekey[0xffffffff] skey[0xffffffff]
    verify_ppr_sblock_100()  verify error=0xffffffff -> EICV!

Die Konsole kann fuer solche Abbilder keine Schluessel ableiten und weist
deshalb den Integritaetswert des Superblocks zurueck. Das liegt nicht am
Paket, sondern am Schluesselplan - der ist ausserhalb der Konsole nicht
nachzubilden.

Der Weg hier umgeht das Paketformat vollstaendig. Die Dateien werden im
Klartext ins Dateisystem gelegt und ueber die Systemschnittstelle
sceAppInstUtilAppInstallAll registriert - warum nicht die
genauere Funktion, steht weiter unten. Ein verschluesseltes
Abbild entsteht dabei nie, also gibt es auch nichts aufzuschliessen -
dasselbe Prinzip, aus dem auch ShadowMount+ funktioniert.

Vorbild ist samples/install_app aus dem PS5-Payload-SDK von John
Toernblom (GPL-3). Das dortige Payload traegt die Title-ID fest
einkompiliert; das mitgelieferte appinst.elf liest sie stattdessen aus
/data/appinst.txt, damit ein Payload fuer alle Faelle genuegt.

Voraussetzung auf der Konsole: ftpsrv (Port 2121), dazu ein Weg, ein
Payload zu starten. Das ist ueblicherweise elfldr auf Port 9021; ist der
zu, weckt payload_versand ihn ueber den Payload Manager. Nur dort kommt
die Ausgabe des Payloads zurueck - sonst bleibt /data/appinst.log.

Ein Hinweis zur Firmware: Das SDK-Beispiel ruft
sceAppInstUtilAppInstallTitleDir. Diese Funktion ist nicht ueberall
vorhanden - am 29.08.2026 auf einer echten Konsole war sie es nicht, und
zwar auch unter elfldr nicht ("Unable to resolve"). Das mitgelieferte
Payload nimmt deshalb sceAppInstUtilAppInstallAll. Der Unterschied ist
nicht kosmetisch: Diese Funktion registriert alles Anstehende, nicht
gezielt eine Kennung.

Dieses Modul kennt keine Oberflaeche und keine Zustandsvariablen - es
laesst sich damit ohne laufendes Programm pruefen.
"""
from __future__ import annotations

import json
import logging
import os
import re
import sys
from dataclasses import dataclass, field
from typing import Any

logger = logging.getLogger("PS5Converter.utils.app_install")

from . import payload_versand, self_reader

#: Port, auf dem elfldr Payloads entgegennimmt (prospero-deploy nutzt denselben).
ELFLDR_PORT = 9021

#: applicationCategoryType beim Registrieren. Die Anwendung liegt zu diesem
#: Zeitpunkt unter /user/app und gilt als gewoehnliche Anwendung.
KATEGORIE_INSTALL = 0

#: applicationCategoryType, das hinterher nachgereicht wird (0x02000000).
#: Erst damit startet die Kachel aus /system_ex.
KATEGORIE_SYSTEM = 33554432

#: Dort erwartet das Payload die Title-ID.
KENNUNGSDATEI = "/data/appinst.txt"

#: Dorthin schreibt das Payload seinen Verlauf - die einzige
#: Rueckmeldung, wenn es nicht ueber elfldr lief.
PROTOKOLLDATEI = "/data/appinst.log"

#: Dateiname und Ablage des mitgelieferten Payloads.
PAYLOAD_NAME = "appinst.elf"
PAYLOAD_ORDNER = "PS5-AppInstall"

#: applicationCategoryType einer Deeplink-Kachel (0x10000). Abgelesen an
#: den Kacheln, die auf der Konsole tatsaechlich laufen.
KATEGORIE_DEEPLINK = 65536

#: Wo die Kachel auf dem Startbildschirm erscheint - die Wahl im Fenster
#: (seit v1.9.62). Die Konsole liest applicationCategoryType beim Anmelden:
#: 0 legt die Kachel unter "Spiele", 0x10000 unter "Medien" - dort liegen die
#: Kacheln, die auf der Konsole laufen (Payload Manager, Homebrew Launcher,
#: WebKit Autoload). Umstellen laesst es sich nur mit einer neuen Installation.
BEREICH_MEDIEN = "medien"
BEREICH_SPIELE = "spiele"
BEREICHE: dict[str, int] = {BEREICH_MEDIEN: KATEGORIE_DEEPLINK,
                            BEREICH_SPIELE: KATEGORIE_INSTALL}


def bereich_kategorie(bereich: str) -> int:
    """applicationCategoryType fuer die Wahl im Fenster; Unbekanntes wird "Medien"."""
    return BEREICHE.get(str(bereich or "").strip().lower(), KATEGORIE_DEEPLINK)

#: Die beiden Betriebsarten.
ART_PROGRAMM = "programm"    # eigenes eboot.bin, Vorbild samples/install_app
ART_DEEPLINK = "deeplink"    # nur Metadaten, oeffnet eine Weboberflaeche

SYSTEM_EX = "/system_ex/app"
USER_APP = "/user/app"

#: Ohne dieses Kommando ist /system_ex nur lesbar, und das Anlegen der
#: Ordner scheitert mit einem wenig sprechenden Fehler.
BESCHREIBBAR = "MTRW"


class AppInstallFehler(Exception):
    """Fehler, der dem Anwender wortwoertlich gezeigt werden kann."""


@dataclass
class AppAngaben:
    """Was ueber die zu installierende Anwendung bekannt ist."""

    ordner: str
    kennung: str
    name: str
    eboot: str
    param: str
    icon: str = ""
    param_system: str = ""
    huelle: str = ""
    autoritaet: str = ""
    art: str = ART_PROGRAMM
    uri: str = ""
    param_daten: dict = field(default_factory=dict)


def payload_finden(basis: str | None = None,
                   texte: "dict[str, str] | None" = None) -> str:
    """Sucht appinst.elf neben dem Programm.

    Im gebauten EXE liegt der Ordner im entpackten Verzeichnis, in der
    Quellfassung im Projektverzeichnis. Beide Faelle werden abgeklappert,
    statt sich auf einen zu verlassen.
    """
    kandidaten = []
    if basis:
        kandidaten.append(basis)
    for wurzel in (getattr(sys, "_MEIPASS", None),
                   os.path.dirname(os.path.abspath(sys.argv[0])),
                   os.path.dirname(os.path.dirname(os.path.dirname(
                       os.path.abspath(__file__))))):
        if wurzel:
            kandidaten.append(os.path.join(wurzel, PAYLOAD_ORDNER))
    for ordner in kandidaten:
        pfad = os.path.join(ordner, PAYLOAD_NAME)
        if os.path.isfile(pfad):
            return pfad
    raise AppInstallFehler(_satz(texte, "payload_fehlt", datei=PAYLOAD_NAME))


_KENNUNG_FORM = re.compile(r"[A-Z]{4}[0-9]{5}")

#: Vorsilbe der Systemanwendungen. Das Programm legt unter ``/system_ex/app/<ID>`` Dateien ab und darf dort nie in eine Anwendung der
#: Konsole schreiben (Gesamtpruefung 03.12.2026, KON-5).
SYSTEM_VORSILBE = "NPXS"


def kennung_system(kennung: str) -> bool:
    """Ist das die Kennung einer Systemanwendung (``NPXS12345``)?"""
    return isinstance(kennung, str) and kennung.startswith(SYSTEM_VORSILBE)


def kennung_gueltig(kennung: str) -> bool:
    """Prueft die Form einer Title-ID: vier Grossbuchstaben, fuenf Ziffern - nur ASCII, und keine Systemanwendung.

    Bis zur Gesamtpruefung vom 03.12.2026 galten ``str.isalpha`` und ``str.isdigit``: Damit kamen auch Umlaute, griechische Buchstaben
    und arabisch-indische Ziffern durch und landeten im Pfad ``/system_ex/app/<ID>`` auf der Konsole.
    """
    if not isinstance(kennung, str) or _KENNUNG_FORM.fullmatch(kennung) is None:
        return False
    return not kennung_system(kennung)


#: Die Sätze, die im Bericht und bei einer abgelehnten Kachel im Fenster stehen - als
#: Vorgabe. Die Oberfläche reicht über ``texte`` die übersetzte Fassung
#: herein; dieses Modul darf ``i18n`` nicht einbinden. Dasselbe Muster wie
#: in ``pkg_merger.MELDUNGEN``.
MELDUNGEN: dict[str, str] = {
    "param_unlesbar": "param.json nicht lesbar: {grund}",
    "param_kein_json": "param.json ist kein gültiges JSON: {grund}",
    "param_kein_objekt": "param.json enthält kein Objekt.",
    "kein_ordner": "Kein Ordner: {pfad}",
    "eboot_fehlt": "eboot.bin fehlt im Ordner.{zusatz}",
    "eboot_umbenennen":
        " Gefunden: {dateien} - diese Datei müsste eboot.bin heißen.",
    "param_sfo_statt_json":
        "Der Ordner gehört zu einem PS4-Spiel (sce_sys/param.sfo). "
        "Dieser Weg braucht die PS5-Fassung.",
    "param_json_fehlt": "sce_sys/param.json fehlt.",
    # Seit 28.12.2026: Alles Weitere stand fest im Quelltext - in jeder Sprache deutsch und mit ae/oe/ue.
    "titelid_fehlt": "param.json nennt keine titleId.",
    "titelid_leer": "Es ist keine Title-ID angegeben.",
    "titelid_system":
        "titleId {title_id} gehört zu einer Systemanwendung (NPXS...) - die wird nicht angefasst.",
    "titelid_form": "titleId {title_id} hat nicht die Form ABCD12345.",
    "eboot_rohes_elf":
        "eboot.bin ist ein rohes ELF. Die Konsole startet nur ein SELF mit Fake-Autorität - "
        "erst mit make_fself.py signieren (--ptype fake).",
    "eboot_unbekannt": "eboot.bin ist weder ELF noch SELF.",
    "eboot_unlesbar": "eboot.bin nicht lesbar: {grund}",
    "eboot_sony":
        "eboot.bin trägt eine echte Sony-Autorität. Ein solches Modul lässt sich auf diesem Weg nicht starten.",
    "eboot_sdk":
        "eboot.bin trägt die Autorität des Payload-SDK (Kategorie 0x38). Damit entschlüsselt die Konsole die "
        "SELF-Blöcke nicht, und die Anwendung stürzt beim Start ab (CE-108262-9). Neu signieren mit "
        "--paid 0x3100000000000002 --app-version 0x0 --fw-version 0x0.",
    "eboot_verschluesselt":
        "eboot.bin hat {anzahl} verschlüsselte Segmente. Die Konsole bräuchte dafür Schlüssel, die sich hier "
        "nicht ableiten lassen.",
    "icon_fehlt": "icon0.png fehlt - die Kachel bleibt dann ohne Bild.",
    "param_system_fehlt":
        "param.json.system fehlt und wird aus param.json erzeugt (applicationCategoryType {kategorie}).",
    "adresse_schema": "Die Adresse muss mit http:// oder https:// beginnen.",
    "adresse_fremd":
        "Die Adresse zeigt nicht auf die Konsole selbst. Das geht, ist aber ungewöhnlich - die üblichen Kacheln "
        "öffnen eine Oberfläche, die ein Payload auf der Konsole bereitstellt.",
    "symbolbild_fehlt": "Das Symbolbild gibt es nicht: {pfad}",
    "payload_fehlt": "{datei} nicht gefunden",
    "antwort_leer": "Das Payload hat nichts zurückgemeldet. Läuft elfldr auf Port {port}?",
}


def _satz(texte: "dict[str, str] | None", kennung: str, **werte) -> str:
    """Eine Vorlage, übersetzt wenn möglich."""
    vorlage = (texte or {}).get(kennung) or MELDUNGEN[kennung]
    try:
        return vorlage.format(**werte)
    except (KeyError, IndexError, ValueError):
        return MELDUNGEN[kennung].format(**werte)


def param_lesen(pfad: str,
                texte: "dict[str, str] | None" = None) -> dict[str, Any]:
    """Liest param.json; wirft mit klarem Text, wenn das misslingt."""
    try:
        with open(pfad, "rb") as fh:
            roh = fh.read()
    except OSError as exc:
        raise AppInstallFehler(_satz(texte, "param_unlesbar",
                                    grund=exc)) from exc
    try:
        daten = json.loads(roh.decode("utf-8-sig"))
    except (UnicodeDecodeError, ValueError) as exc:
        raise AppInstallFehler(_satz(texte, "param_kein_json",
                                    grund=exc)) from exc
    if not isinstance(daten, dict):
        raise AppInstallFehler(_satz(texte, "param_kein_objekt"))
    return daten


def titelname(param: dict[str, Any], ersatz: str = "") -> str:
    """Holt den angezeigten Namen aus den localizedParameters."""
    lokal = param.get("localizedParameters")
    if isinstance(lokal, dict):
        sprache = lokal.get("defaultLanguage")
        reihe = []
        if isinstance(sprache, str):
            reihe.append(sprache)
        reihe.extend(k for k in lokal if k != "defaultLanguage")
        for schluessel in reihe:
            eintrag = lokal.get(schluessel)
            if isinstance(eintrag, dict):
                name = eintrag.get("titleName")
                if isinstance(name, str) and name.strip():
                    return name.strip()
    return ersatz


def _mit_kategorie(param: dict[str, Any], kategorie: int) -> dict[str, Any]:
    kopie = dict(param)
    kopie["applicationCategoryType"] = kategorie
    return kopie


def installfassung(param: dict[str, Any], kategorie: int = KATEGORIE_INSTALL) -> dict[str, Any]:
    """param.json fuer den Registrierungsschritt.

    Die Kategorie wird bewusst gesetzt statt uebernommen: Steht in der
    Vorlage schon die Systemkategorie, laeuft die Registrierung ins Leere
    und niemand sieht, woran es lag. ``kategorie`` ist die Wahl im Fenster
    (0 = Spiele, 65536 = Medien; seit v1.9.62) - die Systemkategorie kommt
    erst nach dem Registrieren (:func:`systemfassung`) und ist hier verboten.
    """
    if kategorie == KATEGORIE_SYSTEM:
        raise ValueError("Die Systemkategorie wird erst nach dem Registrieren nachgereicht.")
    return _mit_kategorie(param, kategorie)


def deeplink_fassung(param: dict[str, Any], kategorie: int = KATEGORIE_DEEPLINK) -> dict[str, Any]:
    """param.json einer Deeplink-Kachel mit der Kategorie aus dem Fenster (seit v1.9.62)."""
    if kategorie == KATEGORIE_SYSTEM:
        raise ValueError("Eine Deeplink-Kachel traegt nie die Systemkategorie.")
    return _mit_kategorie(param, kategorie)


def systemfassung(param: dict[str, Any]) -> dict[str, Any]:
    """param.json, das hinterher nach /system_ex nachgereicht wird."""
    return _mit_kategorie(param, KATEGORIE_SYSTEM)


def als_json(param: dict[str, Any]) -> bytes:
    """Formt die Vorlage so, wie die Konsole sie erwartet (UTF-8, ohne BOM)."""
    text = json.dumps(param, indent=4, ensure_ascii=False, sort_keys=True)
    return (text + "\n").encode("utf-8")


def _eboot_beurteilen(pfad: str, texte: "dict[str, str] | None" = None,
                      self_texte: "dict[str, str] | None" = None) -> tuple[str, str, list[str]]:
    """Bestimmt Huelle und Autoritaet von eboot.bin."""
    fehler: list[str] = []
    if self_reader.detect_elf(pfad):
        fehler.append(_satz(texte, "eboot_rohes_elf"))
        return "ELF", "", fehler
    if not self_reader.detect_self(pfad):
        fehler.append(_satz(texte, "eboot_unbekannt"))
        return "", "", fehler
    try:
        auskunft = self_reader.read_self(pfad, texte=self_texte)
    except Exception as exc:  # eine defekte Datei soll nicht das Fenster reissen
        return "SELF", "", [_satz(texte, "eboot_unlesbar", grund=exc)]

    autoritaet = ""
    if auskunft.ext_info is not None:
        kategorie = auskunft.ext_info.authority_category
        autoritaet = "0x%016X (%s)" % (auskunft.ext_info.authority_id,
                                       auskunft.ext_info.authority_category_name)
        if kategorie == self_reader.AUTHORITY_CATEGORY_GENUINE:
            fehler.append(_satz(texte, "eboot_sony"))
        elif kategorie == self_reader.AUTHORITY_CATEGORY_SDK_FAKE:
            # Am 29.08.2026 auf einer echten Konsole gemessen: Mit 0x38 kommt
            # der Start bis zum Prozess und scheitert dann am Entschluesseln
            # der SELF-Bloecke (CE-108262-9). Mit 0x31 - derselben Kategorie,
            # die auch libSceAmpr traegt - laeuft dieselbe Anwendung durch.
            fehler.append(_satz(texte, "eboot_sdk"))
    verschluesselt = [s for s in auskunft.segments if s.encrypted]
    if verschluesselt:
        fehler.append(_satz(texte, "eboot_verschluesselt", anzahl=len(verschluesselt)))
    return auskunft.magic_name, autoritaet, fehler


def _kennung_fehler(kennung: str, texte: "dict[str, str] | None") -> list[str]:
    """Was an der Form der Title-ID nicht stimmt (hoechstens ein Satz)."""
    if kennung_system(kennung):
        return [_satz(texte, "titelid_system", title_id=repr(kennung))]
    if not kennung_gueltig(kennung):
        return [_satz(texte, "titelid_form", title_id=repr(kennung))]
    return []


def pruefen(ordner: str, texte: "dict[str, str] | None" = None,
            self_texte: "dict[str, str] | None" = None) -> tuple[AppAngaben | None, list[str], list[str]]:
    """Sieht nach, ob aus dem Ordner eine startfaehige Kachel werden kann.

    ``self_texte`` sind die Vorlagen von ``self_reader`` (der Grund, wenn eboot.bin sich nicht lesen laesst).

    Rueckgabe: (Angaben oder None, Fehler, Hinweise). Fehler verhindern die
    Installation, Hinweise nicht.
    """
    fehler: list[str] = []
    hinweise: list[str] = []

    if not os.path.isdir(ordner):
        return None, [_satz(texte, "kein_ordner", pfad=ordner)], hinweise

    eboot = os.path.join(ordner, "eboot.bin")
    if not os.path.isfile(eboot):
        try:
            lose = [n for n in sorted(os.listdir(ordner))
                    if n.lower().endswith((".elf", ".bin"))]
        except OSError:
            lose = []
        zusatz = _satz(texte, "eboot_umbenennen",
                       dateien=", ".join(lose)) if lose else ""
        return None, [_satz(texte, "eboot_fehlt", zusatz=zusatz)], hinweise

    param_pfad = os.path.join(ordner, "sce_sys", "param.json")
    # Ein PS4-Spiel traegt neben der param.sfo inzwischen auch eine param.json (sie braucht es zum Starten unter
    # ShadowMount+) - die Abweisung haengt deshalb nicht mehr an ihrem Fehlen, sondern an der Erkennung als PS4-Spiel
    # (Gegenpruefung 01.12.2026, B-1).
    if os.path.isfile(os.path.join(ordner, "sce_sys", "param.sfo")):
        from ps5_validator.utils import ps5_backport
        if ps5_backport.ps4_titel(ordner):
            return None, [_satz(texte, "param_sfo_statt_json")], hinweise
    if not os.path.isfile(param_pfad):
        return None, [_satz(texte, "param_json_fehlt")], hinweise

    param = param_lesen(param_pfad, texte)
    kennung = param.get("titleId")
    if not isinstance(kennung, str) or not kennung.strip():
        return None, [_satz(texte, "titelid_fehlt")], hinweise
    kennung = kennung.strip()
    fehler.extend(_kennung_fehler(kennung, texte))

    huelle, autoritaet, eboot_fehler = _eboot_beurteilen(eboot, texte, self_texte)
    fehler.extend(eboot_fehler)

    icon = ""
    for kandidat in (os.path.join(ordner, "sce_sys", "icon0.png"),
                     os.path.join(ordner, "icon0.png")):
        if os.path.isfile(kandidat):
            icon = kandidat
            break
    if not icon:
        hinweise.append(_satz(texte, "icon_fehlt"))

    param_system = os.path.join(ordner, "sce_sys", "param.json.system")
    if not os.path.isfile(param_system):
        param_system = ""
        hinweise.append(_satz(texte, "param_system_fehlt", kategorie=KATEGORIE_SYSTEM))

    angaben = AppAngaben(
        ordner=ordner, kennung=kennung, name=titelname(param, kennung),
        eboot=eboot, param=param_pfad, icon=icon, param_system=param_system,
        huelle=huelle, autoritaet=autoritaet, param_daten=param)
    return angaben, fehler, hinweise


def deeplink_param(kennung: str, name: str, uri: str) -> dict[str, Any]:
    """Baut die param.json einer Deeplink-Kachel.

    Der Aufbau ist keiner Vorlage entnommen, sondern den Kacheln
    abgelesen, die auf einer echten Konsole laufen (Payload Manager,
    Homebrew Launcher, WebKit Autoload).
    """
    return {
        "applicationCategoryType": KATEGORIE_DEEPLINK,
        "deeplinkUri": uri,
        "localizedParameters": {
            "defaultLanguage": "en-US",
            "en-US": {"titleName": name or kennung},
        },
        "titleId": kennung,
    }


def uri_gueltig(uri: str) -> bool:
    """Prueft die Adresse grob: http/https und ein Rumpf dahinter."""
    text = (uri or "").strip()
    for schema in ("http://", "https://"):
        if text.lower().startswith(schema) and len(text) > len(schema):
            return True
    return False


def deeplink_pruefen(kennung: str, name: str, uri: str, icon: str = "",
                     texte: "dict[str, str] | None" = None) -> tuple[AppAngaben | None, list[str], list[str]]:
    """Sieht nach, ob aus den Angaben eine Deeplink-Kachel werden kann."""
    fehler: list[str] = []
    hinweise: list[str] = []

    kennung = (kennung or "").strip()
    if not kennung:
        return None, [_satz(texte, "titelid_leer")], hinweise
    fehler.extend(_kennung_fehler(kennung, texte))

    if not uri_gueltig(uri):
        fehler.append(_satz(texte, "adresse_schema"))

    if icon and not os.path.isfile(icon):
        fehler.append(_satz(texte, "symbolbild_fehlt", pfad=icon))
        icon = ""
    if not icon:
        hinweise.append(_satz(texte, "icon_fehlt"))

    uri = (uri or "").strip()
    if "127.0.0.1" not in uri and "localhost" not in uri:
        hinweise.append(_satz(texte, "adresse_fremd"))

    angaben = AppAngaben(
        ordner="", kennung=kennung, name=(name or "").strip() or kennung,
        eboot="", param="", icon=icon, art=ART_DEEPLINK, uri=uri,
        param_daten=deeplink_param(kennung, name, uri))
    return angaben, fehler, hinweise


def deeplink_zielordner(kennung: str) -> tuple[str, ...]:
    """Die zwei Ordner einer Deeplink-Kachel - /system_ex bleibt unberuehrt."""
    return (USER_APP + "/" + kennung,
            USER_APP + "/" + kennung + "/sce_sys")


def zielordner(kennung: str) -> tuple[str, ...]:
    """Die vier Ordner, die auf der Konsole angelegt werden muessen."""
    return (SYSTEM_EX + "/" + kennung,
            SYSTEM_EX + "/" + kennung + "/sce_sys",
            USER_APP + "/" + kennung,
            USER_APP + "/" + kennung + "/sce_sys")


def payload_senden(host: str, daten: bytes, port: int = ELFLDR_PORT,
                   timeout: float = 30.0, elfldr_pfad: str = "",
                   texte: "dict[str, str] | None" = None) -> str:
    """Schickt das Payload und liefert zurueck, was es ausgegeben hat.

    ``texte`` sind die Vorlagen von ``payload_versand`` (Fehler beim Senden).

    Der Weg wird nicht hier entschieden, sondern in payload_versand:
    elfldr, wenn er lauscht; sonst wird er ueber den Payload Manager
    gestartet. Nur der letzte Ausweg - direkt ueber den Payload
    Manager - liefert nichts zurueck; dann bleibt die Protokolldatei
    auf der Konsole.
    """
    # timeout ging bis zum 24.09.2026 hier verloren (Durchsicht, U3-14).
    _weg, ausgabe, _bemerkung = payload_versand.senden(
        host, daten, PAYLOAD_NAME, elfldr_port=port,
        elfldr_pfad=elfldr_pfad, timeout=timeout, texte=texte)
    return ausgabe


def protokoll_lesen(ftp) -> str:
    """Holt /data/appinst.log von der Konsole.

    Gebraucht, wenn das Payload ueber den Payload Manager lief: Der
    reicht die Ausgabe nicht zurueck, und ohne diese Datei waere ein
    Fehlschlag von einem Erfolg nicht zu unterscheiden.
    """
    import io as _io

    puffer = _io.BytesIO()
    try:
        ftp.retrbinary("RETR " + PROTOKOLLDATEI, puffer.write)
    except Exception as _exc:  # noqa: BLE001 - Protokolldatei fehlt oft noch
        logger.debug("protokoll_lesen: RETR fehlgeschlagen: %s", _exc)
        return ""
    return puffer.getvalue().decode("utf-8", "replace").strip()


#: Letzte Zeile des Erfolgswegs im Payload (appinst.c).
PROTOKOLL_ERFOLG = "registriert"

#: Letzte Zeile jedes Fehlwegs im Payload (Sprungmarke "ende:").
PROTOKOLL_FEHLSCHLAG = "Lauf endet ohne Erfolg"

#: So lange wird auf das Protokoll gewartet: 20 Blicke im Sekundenabstand.
#: Das Registrieren selbst dauert auf der Konsole ein paar Sekunden, der
#: Payload Manager braucht vorher noch Zeit fuer den Start.
PROTOKOLL_VERSUCHE = 20
PROTOKOLL_PAUSE = 1.0

#: Damit wird ein altes Protokoll erkennbar gemacht, bevor das Payload laeuft.
PROTOKOLL_MARKE = "wartet-auf-appinst"


def protokoll_marke_setzen(ftp) -> str:
    """Ueberschreibt /data/appinst.log mit einer einmaligen Marke.

    Das Payload oeffnet die Datei mit "w", schreibt also immer ein
    frisches Protokoll. Lief es aber gar nicht los, liegt dort noch das
    Protokoll des letzten Laufs - und das sieht bei derselben Anwendung
    Wort fuer Wort gleich aus. Die Marke macht den Unterschied sichtbar:
    Steht sie noch drin, hat das Payload die Datei nicht angefasst.

    Rueckgabe: die gesetzte Marke, oder "" wenn das Schreiben scheiterte.
    Scheitert es, bleibt nur das Protokoll selbst als Urteil - in diesem
    Ablauf ist das unwahrscheinlich, denn bis hierher wurden schon
    mehrere Dateien auf dieselbe Weise abgelegt.
    """
    import io as _io

    marke = "%s %s" % (PROTOKOLL_MARKE, os.urandom(8).hex())
    try:
        ftp.storbinary("STOR " + PROTOKOLLDATEI,
                       _io.BytesIO((marke + "\n").encode("ascii")))
    except Exception as _exc:  # noqa: BLE001 - STOR kann scheitern wenn ftpsrv noch startet
        logger.debug("protokoll_marke_setzen: STOR fehlgeschlagen: %s", _exc)
        return ""
    return marke


def protokoll_vollstaendig(text: str) -> bool:
    """Steht im Protokoll schon das Urteil des Payloads?

    Jeder Weg durch appinst.c endet mit einer dieser beiden Zeilen, und
    jede Zeile wird sofort ausgeschrieben (fflush). Alles davor ist ein
    halbes Protokoll - wer das beurteilt, meldet einen Fehlschlag,
    waehrend die Konsole noch arbeitet.
    """
    for zeile in text.splitlines():
        wort = zeile.strip()
        if wort.endswith(PROTOKOLL_ERFOLG) or PROTOKOLL_FEHLSCHLAG in wort:
            return True
    return False


def protokoll_abwarten(ftp, marke: str = "", *,
                       versuche: int = PROTOKOLL_VERSUCHE,
                       pause: float = PROTOKOLL_PAUSE,
                       schlafen=None) -> str:
    """Holt das Protokoll, bis das Payload damit fertig ist.

    Gebraucht nach dem Weg ueber den Payload Manager: Der startet das
    Payload nebenher und reicht keine Ausgabe zurueck. Ohne diese Datei
    waere jede solche Installation ein Fehlschlag - auch die geglueckte.

    Rueckgabe: das Protokoll; "" wenn dort nur die Marke steht (dann lief
    das Payload nicht und es gibt nichts zu beurteilen). Kommt das Urteil
    nicht in der Wartezeit, wird das halbe Protokoll zurueckgegeben - die
    letzte Zeile sagt immerhin, wie weit es kam.
    """
    if schlafen is None:
        import time as _time
        schlafen = _time.sleep

    text = ""
    for nummer in range(max(1, versuche)):
        if nummer:
            schlafen(pause)
        text = protokoll_lesen(ftp)
        if marke and marke in text:
            text = ""  # noch unberuehrt - das Payload war nicht dran
            continue
        if protokoll_vollstaendig(text):
            return text
    return text


def antwort_beurteilen(antwort: str,
                       texte: "dict[str, str] | None" = None) -> tuple[bool, str]:
    """Liest aus der Payload-Ausgabe, ob das Registrieren geklappt hat."""
    if not antwort:
        return False, _satz(texte, "antwort_leer", port=ELFLDR_PORT)
    for zeile in antwort.splitlines():
        text = zeile.strip()
        if text.endswith("registriert"):
            return True, text
    return False, antwort.strip().splitlines()[-1]
