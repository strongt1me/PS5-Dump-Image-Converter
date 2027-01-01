# -*- coding: utf-8 -*-
"""PS4- und PS5-Pakete (``.pkg``) als Quelle der Aufgaben 5 und 6 - und das PS5-Paket als Ziel.

Nutzerwunsch 28.11.2026: "die PS4 PKG und PS5 FPKG in die AIO Konvertierung (Aufgabe 6) & Sammelkonvertierung (Aufgabe 5)
aufnehmen, damit man sie dort ebenfalls konvertieren kann" - und noch am selben Tag: "Auch ffpkg, ffpfsc, ffpfs, exFAT, Dump
Ordner sollen zu einem .pkg gebaut werden koennen in Aufgabe 5 & 6 (also beide Wege)".

Dieses Modul entscheidet nur, **was** ein Paket ist und was daraus werden kann; die Arbeit machen die Werkzeuge, die es
schon gibt (Seite "7. PKG / FPKG"):

* **PS5-FPKG** (``\\x7fFIH``, Debug - signiertes Byte bei 0x05 = ``0x00``): Dump Forge schreibt es im Strom in ein Abbild
  (``forge_cli.bauen(format=...)``); fuer einen Dump-Ordner oder einen Einbau (AMPR EMU, PlayGo, BACKPORT ...) entpackt
  ``ffpfsc-pkg-tool`` es erst (``ps5_pkg_werkzeug.extrahieren``). Ziele: Dump-Ordner, ``.ffpfsc``, ``.ffpfs``, ``.exfat``,
  ``.ffpkg``.
* **PS4-Paket** (``\\x7fCNT``): OrbisPkgTool entpackt, PS4 FFPFSC baut das Abbild (``ps4_abbild``). Ziele: Dump-Ordner,
  ``.ffpfsc``, ``.exfat`` - mehr baut PS4 FFPFSC nicht. Basis und Updates desselben Titels werden in der Sammelkonvertierung
  zu **einem** Spiel (:func:`buendeln`).

Grenzen, die hier entschieden werden (der Grund steht in :attr:`Paket.grund`, die Oberflaeche uebersetzt ihn mit
``pkgquelle.grund_<grund>``):

* Ein PS5-Verkaufspaket (signiertes Byte ``0x80``) ist an die Konsole gebunden und laesst sich nicht lesen.
* Ein PS5-Update (``\\x7fLIH``, "Delta") und ein PS5-Metadatenpaket (``\\x7fCNT`` mit ``param.json``) sind kein Spiel.
* Ein PS4-DLC und ein PS4-Update ohne sein Basisspiel ergeben allein kein Spiel.

Ein PS4-Verkaufspaket wird **nicht** vorab abgewiesen: Die Erkennung am Kopf ist nur eine Faustregel
(``ps4pkg_bibliothek.echtheit_aus_kopf``); der Entpacker sagt es selbst ("Invalid PKG magic"), und :attr:`Paket.vermutlich_retail`
laesst die Oberflaeche den Grund dazuschreiben.

Reine Funktionen, kein Tk, keine Sprachtexte; gelesen wird nur der Paketkopf (einige hundert Kilobyte).
"""
from __future__ import annotations

import os
import re
import struct
import time
from dataclasses import dataclass, field
from typing import Any

from . import bibliothek_paket
from . import pkg_plattform
from . import ps4pkg_bibliothek as bib

ENDUNG = ".pkg"

PS4 = pkg_plattform.PS4
PS5 = pkg_plattform.PS5

#: Was aus einem Paket werden kann (Schluessel wie ``PS5ConverterGUI._FORMAT_LABELS``). PS4 FFPFSC baut nur ``.ffpfsc`` und
#: ``.exfat``; ``.ffpkg`` und ``.ffpfs`` gibt es fuer PS4-Spiele nicht.
ZIELE_PS4 = ("folder", "ffpfsc", "exfat")
ZIELE_PS5 = ("folder", "ffpfsc", "ffpfs", "exfat", "ffpkg")

#: Das Zielformat "PS5-Paket" der Aufgaben 5 und 6 (Dump Forge, ``convert --to pkg``).
ZIEL_PAKET = "pkg"

ART_SPIEL = "spiel"
ART_UPDATE = "update"
ART_ZUSATZ = "zusatz"
ART_UNBEKANNT = "unbekannt"

#: Gruende, aus denen ein Paket keine Quelle ist (``pkgquelle.grund_<grund>``).
GRUND_KEIN_PAKET = "kein_paket"
GRUND_UNLESBAR = "unlesbar"
GRUND_RETAIL = "retail"
GRUND_PS5_UPDATE = "ps5_update"
GRUND_PS5_META = "ps5_meta"
GRUND_ZUSATZ = "zusatz"
GRUND_PS5_ZUSATZ = "ps5_zusatz"
GRUND_UPDATE_OHNE_BASIS = "update_ohne_basis"
GRUND_ART_UNBEKANNT = "art_unbekannt"
GRUNDE = (GRUND_KEIN_PAKET, GRUND_UNLESBAR, GRUND_RETAIL, GRUND_PS5_UPDATE, GRUND_PS5_META, GRUND_ZUSATZ, GRUND_PS5_ZUSATZ,
          GRUND_UPDATE_OHNE_BASIS, GRUND_ART_UNBEKANNT)

#: Gruende, die in der Sammelkonvertierung kein Fehlschlag sind, sondern ein Ueberspringer: In einem Ordner voller Pakete
#: liegen DLC und Updates ganz normal neben den Spielen.
GRUENDE_UEBERSPRINGEN = (GRUND_ZUSATZ, GRUND_PS5_ZUSATZ, GRUND_UPDATE_OHNE_BASIS, GRUND_PS5_UPDATE)

#: Ein Schluessel, den die ``param.json`` jedes PS5-Spiels traegt und die eines DLC nicht (gemessen 28.11.2026 an 8 DLC-Paketen
#: (u. a. Mafia, Indiana Jones) gegen Crazy Chicken Shooter, Arkanoid, LEGO Batman, Alan Wake: DLC haben nur ``conceptId``,
#: ``contentId``, ``contentVersion``, ``masterVersion``, ``requiredSystemSoftwareVersion``, ``titleId`` und die Titelnamen).
_SPIEL_MERKMAL = "applicationCategoryType"

#: So viele Bytes darf der Name eines Ergebnisses ohne Endung haben (ShadowMount+ und Dump Forge: 63, ``.ffpfsc`` 58).
STAMM_GRENZE = 63
STAMM_GRENZE_FFPFSC = 58

_UNZULAESSIG = re.compile(r'[<>:"/\\|?*\x00-\x1f]')
_TITEL_ID = re.compile(r"^[A-Z]{4}\d{5}$")
#: Einzelne Surrogate (``"\udc80"`` aus einer kaputten param.json oder einem Dateinamen) lassen sich nicht als UTF-8
#: schreiben - ``stamm_kuerzen`` warf sonst ``UnicodeEncodeError`` (Gesamtpruefung 28.11.2026).
_EINZELNE_SURROGATE = re.compile("[\ud800-\udfff]")


@dataclass
class Paket:
    """Was ein Paket ist - so weit es der Kopf verraet."""

    pfad: str
    plattform: str = ""
    art: str = ART_UNBEKANNT
    title_id: str = ""
    titel: str = ""
    fassung: str = ""
    content_id: str = ""
    groesse: int = 0
    #: Leer: brauchbar als Quelle. Sonst einer der ``GRUND_*``.
    grund: str = ""
    #: Der Fehlertext des Lesers, wenn das Paket unlesbar ist (englisch/deutsch gemischt, nur fuers Protokoll).
    fehler: str = ""
    #: PS4: der Kopf sieht nach einem Verkaufspaket aus (Faustregel, kein Ausschluss).
    vermutlich_retail: bool = False
    #: PS4: der gelesene Eintrag fuer ``ps4_abbild`` (``ps4pkg_bibliothek.PkgEintrag``).
    eintrag: Any = field(default=None, repr=False)

    @property
    def brauchbar(self) -> bool:
        return not self.grund

    @property
    def ziele(self) -> "tuple[str, ...]":
        if self.plattform == PS4:
            # Den Dump-Ordner entpackt OrbisPkgTool - mitgeliefert nur fuer Windows. Bis zum 28.11.2026 bot Aufgabe 6 ihn
            # unter Linux/macOS trotzdem an, und der Lauf scheiterte erst am fehlenden Werkzeug (Gesamtpruefung).
            from . import orbispkg  # noqa: PLC0415 - nur hier gebraucht
            return ZIELE_PS4 if orbispkg.verfuegbar() else tuple(z for z in ZIELE_PS4 if z != "folder")
        if self.plattform == PS5:
            return ZIELE_PS5
        return ()

    @property
    def anzeigename(self) -> str:
        return anzeigename(self.titel, self.title_id, self.pfad)

    @property
    def titelname(self) -> str:
        return titelname(self.titel, self.pfad)


def ist_paket(pfad: str) -> bool:
    """Ein ``.pkg`` nach der Endung (die Datei muss existieren)."""
    pfad = str(pfad or "")
    return pfad.lower().endswith(ENDUNG) and os.path.isfile(pfad)


def sauberer_name(text: str) -> str:
    """Ein Dateiname fuer Windows, Linux und macOS (wie ``ps5_pkg_fenster.sauberer_name``)."""
    name = _UNZULAESSIG.sub(" ", _EINZELNE_SURROGATE.sub("", str(text or ""))).strip(" .")
    return re.sub(r"\s+", " ", name)


def titelname(titel: str, pfad: str = "") -> str:
    """``{name}`` eines Pakets in der Namensvorlage: der Spieltitel ohne Title-ID (Nutzerwahl 13.12.2026).

    Ohne Titel der Dateiname des Pakets ohne Endung, ohne beides ``Paket``. Bis zum 13.12.2026 galt hier ``Titel [PPSA00000]``
    (:func:`anzeigename`), auch mit der Vorgabe ``{name}`` - ein Anwender meldete, die Kennung haenge trotzdem immer am Namen.
    """
    return sauberer_name(titel) or sauberer_name(os.path.splitext(os.path.basename(str(pfad or "")))[0]) or "Paket"


def anzeigename(titel: str, title_id: str, pfad: str = "") -> str:
    """``Titel [PPSA00000]`` - so heissen Entpackordner (wie "Extrahieren" auf der Seite "PKG / FPKG").

    Ohne Titel der Dateiname des Pakets ohne Endung, ohne beides ``Paket``.
    """
    name = titelname(titel, pfad)
    kennung = sauberer_name(title_id)
    return "%s [%s]" % (name, kennung) if kennung and kennung not in name else name


def stamm_kuerzen(stamm: str, zielformat: str) -> str:
    """Kuerzt einen Namen ohne Endung auf die Grenze des Zielformats (UTF-8, an einer Zeichengrenze).

    Eine Kennung in eckigen Klammern am Ende bleibt ganz stehen; gekuerzt wird der Teil davor.
    """
    grenze = STAMM_GRENZE_FFPFSC if zielformat == "ffpfsc" else STAMM_GRENZE
    stamm = _EINZELNE_SURROGATE.sub("", str(stamm or "")).strip()
    if len(stamm.encode("utf-8")) <= grenze:
        return stamm or "Spiel"
    treffer = re.match(r"^(.*?)(\s*\[[A-Z]{4}\d{5}\])$", stamm)
    vorne, anhang = (treffer.group(1), treffer.group(2)) if treffer else (stamm, "")
    platz = max(1, grenze - len(anhang.encode("utf-8")))
    kurz = vorne.encode("utf-8")[:platz].decode("utf-8", errors="ignore").rstrip(" .")
    return (kurz + anhang) if kurz else (anhang.strip() or "Spiel")


def _kopf(pfad: str) -> bytes:
    with open(pfad, "rb") as datei:
        return datei.read(6)


def lesen(pfad: str) -> Paket:
    """Liest den Kopf eines Pakets und sagt, was es ist und ob es eine Quelle sein kann. Wirft nie."""
    paket = Paket(pfad=os.path.normpath(str(pfad or "")))
    try:
        paket.groesse = int(os.path.getsize(paket.pfad))
        kopf = _kopf(paket.pfad)
    except OSError as exc:
        paket.grund, paket.fehler = GRUND_UNLESBAR, str(exc)
        return paket
    magie = kopf[:4]
    if magie == pkg_plattform.LIH_MAGIC:
        paket.plattform, paket.art, paket.grund = PS5, ART_UPDATE, GRUND_PS5_UPDATE
        _ps5_angaben(paket)
        return paket
    if magie == pkg_plattform.FIH_MAGIC:
        paket.plattform, paket.art = PS5, ART_SPIEL
        daten = _ps5_angaben(paket)
        if len(kopf) < 6:
            paket.grund = GRUND_UNLESBAR
        elif kopf[5] == 0x80:
            paket.grund = GRUND_RETAIL
        elif kopf[5] != 0x00:
            paket.grund, paket.fehler = GRUND_UNLESBAR, "signed byte 0x%02X" % kopf[5]
        elif daten and _SPIEL_MERKMAL not in daten:
            # Eine gelesene param.json ohne die Angaben eines Spiels: ein DLC (Zusatzinhalt) - allein kein Spiel.
            paket.art, paket.grund = ART_ZUSATZ, GRUND_PS5_ZUSATZ
        return paket
    if magie != pkg_plattform.CNT_MAGIC:
        paket.grund = GRUND_KEIN_PAKET
        return paket
    plattform, _grund = pkg_plattform.paket_plattform(paket.pfad)
    if plattform == PS5:
        # Ein CNT-Paket nur mit Metadaten fuer die PS5 (param.json, kein param.sfo): kein Spiel.
        paket.plattform, paket.grund = PS5, GRUND_PS5_META
        if pkg_plattform.ist_schluesselpaket(paket.pfad):
            # Ein DLC, der nur aus seinem Schluessel besteht (so baut ihn Dump Forge seit 0.7.4).
            paket.art, paket.grund = ART_ZUSATZ, GRUND_PS5_ZUSATZ
        _ps5_angaben(paket)
        return paket
    paket.plattform = PS4
    eintrag = bib.lese_paket(paket.pfad)
    paket.eintrag = eintrag
    paket.title_id, paket.titel = eintrag.title_id, eintrag.titel
    paket.fassung = eintrag.app_ver or eintrag.version
    paket.content_id = eintrag.content_id
    paket.vermutlich_retail = eintrag.echtheit in (bib.ECHT_OFFIZIELL, bib.ECHT_OFFIZIELL_DP)
    if not eintrag.lesbar:
        paket.grund, paket.fehler = GRUND_UNLESBAR, eintrag.fehler
        return paket
    if eintrag.typ in (bib.TYP_BASIS, bib.TYP_APP):
        paket.art = ART_SPIEL
    elif eintrag.typ == bib.TYP_UPDATE:
        paket.art, paket.grund = ART_UPDATE, GRUND_UPDATE_OHNE_BASIS
    elif eintrag.typ == bib.TYP_ZUSATZ:
        paket.art, paket.grund = ART_ZUSATZ, GRUND_ZUSATZ
    else:
        paket.grund = GRUND_ART_UNBEKANNT
    return paket


def _ps5_angaben(paket: Paket) -> dict:
    """Titel, Kennung, Fassung und Content-ID eines PS5-Pakets aus seiner ``param.json`` (nur der Kopf wird gelesen).

    Returns:
        Die gelesene ``param.json`` (leer, wenn sie nicht zu lesen war).
    """
    roh = bibliothek_paket.paket_lesen(paket.pfad)
    if not roh:
        return {}
    paket.content_id = str(roh.get("content_id") or "")
    daten = roh.get("json") if isinstance(roh.get("json"), dict) else {}
    # Die Kennung geht in Datei- und Ordnernamen ein: nur in der Form PPSA01234, sonst aus der Content-ID
    # (``"titleId": "PPSA0123/4:x"`` ergab sonst einen Unterordner im Ziel - Gesamtpruefung 28.11.2026).
    kennung = str(daten.get("titleId") or "").strip()
    paket.title_id = kennung if _TITEL_ID.match(kennung) else _kennung_aus_content_id(paket.content_id)
    paket.titel = titel_aus_param(daten)
    paket.fassung = str(daten.get("contentVersion") or "").strip()
    return daten


def _kennung_aus_content_id(content_id: str) -> str:
    """``UP9000-PPSA01234_00-...`` -> ``PPSA01234``."""
    teil = str(content_id or "").split("-")
    if len(teil) > 1:
        kennung = teil[1].split("_")[0]
        if _TITEL_ID.match(kennung):
            return kennung
    return ""


def titel_aus_param(daten: dict) -> str:
    """Der Titel aus ``localizedParameters`` (Standardsprache zuerst, dann en-US, dann irgendeiner)."""
    lokal = daten.get("localizedParameters") if isinstance(daten, dict) else None
    if not isinstance(lokal, dict):
        return ""
    reihe = [str(lokal.get("defaultLanguage", "") or ""), "en-US"] + [k for k in lokal if isinstance(lokal[k], dict)]
    for sprache in reihe:
        eintrag = lokal.get(sprache)
        if isinstance(eintrag, dict) and str(eintrag.get("titleName", "") or "").strip():
            return str(eintrag["titleName"]).strip()
    return ""


def vorschau(pfad: str) -> "tuple[dict[str, str], bytes | None]":
    """Angaben und Titelbild fuer die Infobox: ``({"title", "title_id", "version", "required_firmware", "region"}, icon0)``.

    Nur der Kopf wird gelesen. Fehlt etwas, bleibt der Wert leer; nie eine Ausnahme.
    """
    angaben = {"title": "", "title_id": "", "version": "", "required_firmware": "", "region": ""}
    try:
        paket = lesen(pfad)
        angaben.update(title=paket.titel, title_id=paket.title_id, version=paket.fassung)
        if paket.plattform == PS4 and paket.eintrag is not None:
            angaben["required_firmware"] = str(paket.eintrag.system_ver or "")
            angaben["region"] = str(paket.eintrag.region or "")
            return angaben, bib.lese_bild(paket.pfad)
        roh = bibliothek_paket.paket_lesen(paket.pfad) or {}
        daten = roh.get("json") if isinstance(roh.get("json"), dict) else {}
        firmware = str(daten.get("requiredSystemSoftwareVersion") or "")
        if firmware.lower().startswith("0x") and len(firmware) >= 6:
            try:
                wert = int(firmware, 16)
                firmware = "%X.%02X" % ((wert >> 56) & 0xFF, (wert >> 48) & 0xFF)
            except ValueError:
                pass
        angaben["required_firmware"] = firmware
        angaben["region"] = bib.region_aus_content_id(paket.content_id) if paket.content_id else ""
        return angaben, roh.get("icon")
    except (OSError, ValueError, struct.error, RecursionError):
        return angaben, None


def kennung_gueltig(paket: Paket) -> bool:
    return bool(_TITEL_ID.match(str(paket.title_id or "")))


@dataclass
class Buendel:
    """Die Quellen der Sammelkonvertierung nach dem Zusammenfassen der PS4-Pakete.

    ``quellen``: die Liste in der Reihenfolge der Auswahl, ohne die Updates, die einem Basisspiel der Liste zugeordnet sind.
    ``updates``: je Basispaket (normalisierter Pfad) die zugeordneten Updates (Pfade, aufsteigend nach Fassung).
    ``weitere_basen``: je Basispaket die anderen Basispakete desselben Titels, die nicht gebaut werden (aeltere Fassung).
    """

    quellen: list = field(default_factory=list)
    updates: dict = field(default_factory=dict)
    weitere_basen: dict = field(default_factory=dict)


def _schluessel(pfad: str) -> str:
    return os.path.normcase(os.path.abspath(str(pfad)))


def buendeln(pfade, lesen_fn=None) -> Buendel:
    """Fasst PS4-Basis und -Updates desselben Titels zu einem Spiel zusammen (Sammelkonvertierung).

    Je Titel bleibt **ein** Basispaket in der Liste - das mit der hoechsten Fassung (wie ``ps4_abbild.spiele_gruppieren``), ein
    vermutliches Verkaufspaket aber nur, wenn es keine andere Basis gibt (OrbisPkgTool scheitert daran) -,
    an der Stelle des ersten Pakets dieses Titels. Seine Updates und die uebrigen Basispakete fallen aus der Liste und
    stehen in :attr:`Buendel.updates` bzw. :attr:`Buendel.weitere_basen`. Ein Update ohne Basis in der Auswahl, DLC und alle
    anderen Quellen bleiben, wie sie sind (sie melden ihren Grund, wenn sie drankommen).
    """
    lesen_fn = lesen_fn or lesen
    pfade = [str(p) for p in (pfade or [])]
    pakete: dict[str, Paket] = {}
    for pfad in pfade:
        if str(pfad).lower().endswith(ENDUNG) and os.path.isfile(pfad):
            paket = lesen_fn(pfad)
            if paket.plattform == PS4 and paket.eintrag is not None and kennung_gueltig(paket):
                pakete[_schluessel(pfad)] = paket
    gruppen: dict[str, list[Paket]] = {}
    for paket in pakete.values():
        gruppen.setdefault(paket.title_id, []).append(paket)
    erg = Buendel()
    vertreter: dict[str, str] = {}             # Title-ID -> Pfad des gewaehlten Basispakets
    for kennung, gruppe in gruppen.items():
        basen = [p for p in gruppe if p.art == ART_SPIEL]
        if not basen:
            continue
        # Ein vermutliches Verkaufspaket nur, wenn es keine andere Basis gibt: OrbisPkgTool scheitert daran, und die
        # baubare Fake-Basis samt Updates fiel sonst still heraus (Gesamtpruefung 28.11.2026).
        basis = max(basen, key=lambda p: (not p.vermutlich_retail, bib.fassung_zahlen(p.eintrag.app_ver), p.groesse))
        vertreter[kennung] = basis.pfad
        updates = sorted((p for p in gruppe if p.art == ART_UPDATE), key=lambda p: bib.fassung_zahlen(p.eintrag.app_ver))
        erg.updates[_schluessel(basis.pfad)] = [p.pfad for p in updates]
        erg.weitere_basen[_schluessel(basis.pfad)] = [p.pfad for p in basen if p is not basis]
    gesetzt: set = set()
    for pfad in pfade:
        paket = pakete.get(_schluessel(pfad))
        if paket is not None and paket.title_id in vertreter and paket.art in (ART_SPIEL, ART_UPDATE):
            # Die Stelle des ersten Pakets des Titels nimmt das gewaehlte Basispaket ein; seine Updates und die uebrigen
            # Basispakete fallen heraus (sie stehen in ``updates`` bzw. ``weitere_basen``).
            if paket.title_id not in gesetzt:
                gesetzt.add(paket.title_id)
                erg.quellen.append(vertreter[paket.title_id])
            continue
        erg.quellen.append(pfad)
    return erg


def ps4_spiel(basis: Paket, updates: "list[Paket] | None" = None):
    """Ein ``ps4_abbild.Spiel`` aus einem Basispaket und seinen Updates (fuer ``arbeit_dump``/``arbeit_abbild``)."""
    from . import ps4_abbild  # noqa: PLC0415 - zieht OrbisPkgTool/PS4 FFPFSC nur, wenn wirklich gebaut wird

    eintraege = [basis.eintrag] + [u.eintrag for u in (updates or []) if u.eintrag is not None]
    spiele = [s for s in ps4_abbild.spiele_gruppieren(eintraege) if s.title_id == basis.title_id]
    if not spiele:
        return None
    spiel = spiele[0]
    if spiel.basis is not None and os.path.normcase(spiel.basis.pfad) != os.path.normcase(basis.eintrag.pfad):
        spiel.basis_setzen(basis.eintrag)
    return spiel


def ps4_aufgabe(titel: str, quelle: str, ziel: str, *, melden, schreiben):
    """Eine ``ps4pkg_aufgaben.Aufgabe`` fuer die Arbeiten aus ``ps4_abbild``, die Fortschritt und Protokoll weiterreicht.

    Die Seite "PKG / FPKG" fuehrt ihre Aufgaben in einer Warteschlange mit eigenem Fenster; die Aufgaben 5 und 6 rufen dieselben
    Arbeiten direkt im Aufgabenfaden. ``melden(text, prozent_oder_None)`` und ``schreiben(zeile)`` bekommen alles, was die Arbeit
    meldet; der Abbruch geht ueber ``aufgabe.abbruch`` (ein ``threading.Event``).
    """
    from . import ps4pkg_aufgaben as au  # noqa: PLC0415

    class _Weitergereicht(au.Aufgabe):
        def melden(self, text: str, prozent: "float | None" = None) -> None:
            super().melden(text, prozent)
            melden(text, self.prozent if prozent is not None else None)

        def schreiben(self, zeile: str) -> None:
            super().schreiben(zeile)
            schreiben(zeile)

    kennung = int(time.time() * 1000) % 1_000_000_000
    return _Weitergereicht(kennung=kennung, art="paket", titel=str(titel), quelle=str(quelle), ziel=str(ziel))


def kopf_problem(pfad: str) -> str:
    """Kann diese Datei nach ihrem Kopf ein Paket sein? ``""`` wenn ja, sonst ``GRUND_KEIN_PAKET``/``GRUND_UNLESBAR``.

    Fuer die Quellpruefung vor dem Start: Eine leere oder umbenannte Datei faellt hier auf, nicht erst im Werkzeug.
    """
    try:
        if os.path.getsize(pfad) < 0x100:
            return GRUND_KEIN_PAKET
        kopf = _kopf(pfad)
    except OSError:
        return GRUND_UNLESBAR
    return "" if kopf[:4] in (pkg_plattform.CNT_MAGIC, pkg_plattform.FIH_MAGIC, pkg_plattform.LIH_MAGIC) else GRUND_KEIN_PAKET
