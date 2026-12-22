# -*- coding: utf-8 -*-
"""ShadowMount+ ab 1.7beta12: die ``config.ini`` in Abschnitten (Format 2) samt ``profiles.ini``.

**Was sich mit 1.7beta12 aendert** (Quelltext ``src/sm_config_file.c``, ``config.ini.example`` und
``profiles.ini.example`` der Vorabfassung vom 08.11.2026 gelesen, Diff gegen beta11):

* Die ``config.ini`` hat Abschnitte (``[general]``, ``[api]``, ``[scan]``, ``[mount]``, ``[library]``,
  ``[fakelib]``, ``[emulators]``, ``[fan]``, ``[sectors]``, ``[smb:NAME]``) und beginnt mit ``[config]``
  ``version = 2``. Die Schluessel heissen anders (``update_emulators`` wird ``[emulators] update_enabled``,
  ``scanpath`` wird ``[scan] path``, ``mount_read_only=1`` wird ``[mount] mode = ro``).
* Einstellungen je Spiel und je Abbild stehen nicht mehr in der ``config.ini``, sondern in ``profiles.ini``
  (``[game:PPSA…] fakelib = …``, ``ignore_global_fakelib``; ``[image:Name.exfat] mount_mode``, ``sector_size``).
* Beim ersten Start der neuen Fassung wandelt ShadowMount+ eine alte Datei selbst um (Sicherung in
  ``config-v1-backup/``). ``autotune.ini`` und ``smb.json`` entfallen.

**Wie das Programm damit umgeht.** Es denkt in den Schluesselnamen der alten Fassung (``update_emulators``,
``backport_fakelib`` …). Dieses Modul legt die Uebersetzung an die Dateigrenze:

* :func:`ansicht` macht aus ``config.ini`` + ``profiles.ini`` (Format 2) einen **flachen Text in den alten
  Schluesseln** - die Ansicht. Alles, was bisher ``parse_flat_ini`` auf dem Text der Konsole tat, geht
  unveraendert weiter.
* :func:`zurueckschreiben` nimmt die geaenderte Ansicht und baut aus ihr die beiden Dateien im Format 2 -
  **nur die Unterschiede** zur Ansicht des Ausgangsstands werden eingetragen; Kommentare, Reihenfolge und
  alles, was die Ansicht nicht kennt (z. B. ``[smb:…]``), bleiben stehen.

Reine Logik, kein Netz, keine Oberflaeche.
"""
from __future__ import annotations

import re

from ps5_validator.utils.ini_config import BOM, ohne_bom, parse_flat_ini_multi

FORMAT_V1 = "v1"
FORMAT_V2 = "v2"

CONFIG_PFAD = "/data/shadowmount/config.ini"
PROFILES_PFAD = "/data/shadowmount/profiles.ini"


class GrundlageVeraendert(RuntimeError):
    """Die Einstellungen auf der Konsole ergeben nicht mehr dieselbe Ansicht wie beim Lesen - geschrieben wird dann nichts.

    Die Ansicht kommt aus config.ini, im Format 2 auch aus profiles.ini. Bei einer config.ini ohne aktive Zeilen aendert sie
    sich auch, wenn inzwischen ein anderes Format gewaehlt wurde - ausser wenn config.ini und profiles.ini beide leer sind
    oder fehlen, dann ist sie in beiden Formaten leer; eine Datei mit aktiven Zeilen bestimmt ihr Format selbst. Zwischen
    Lesen und Schreiben liegen in Aufgabe 7 und im Mitschnitt-Assistenten Rueckfragen. Wer die config.ini in der Zeit
    aenderte (Editor, FTP-Programm, ein zweites Fenster), verlor die Aenderung bis zum 04.12.2026 beim Schreiben; hatte eine
    andere Stelle zwischendurch gelesen, wurde eine fremde Zeile im Format 2 sogar auskommentiert, dann auch in
    profiles.ini (gemessen, Pruefung 04.12.2026).
    """

#: Erste Zeile der Ansicht - ``shadowmount_generation.generation_erkennen`` wertet sie als Beleg fuer die neue Fassung.
ANSICHT_MARKE = "# shadowmount-config-format: v2 (Ansicht in den Schluesseln der Fassungen vor 1.7beta12)"

#: (Schluessel bis 1.7beta11, Abschnitt, Schluessel ab 1.7beta12) - abgeschrieben aus ``sm_config_keys[]``.
SCHLUESSEL: tuple[tuple[str, str, str], ...] = (
    ("debug", "general", "debug"),
    ("quiet_mode", "general", "quiet_mode"),
    ("library_sync_notification", "general", "library_sync_notification"),
    ("language", "general", "language"),
    ("api_enabled", "api", "enabled"),
    ("api_bind_address", "api", "bind_address"),
    ("api_port", "api", "port"),
    ("scan_depth", "scan", "depth"),
    ("scanpath", "scan", "path"),
    ("scan_interval_seconds", "scan", "interval_seconds"),
    ("stability_wait_seconds", "scan", "stability_wait_seconds"),
    ("mount_read_only", "mount", "mode"),
    ("force_mount", "mount", "force"),
    ("persistent_image_mounts", "mount", "persistent_images"),
    ("exfat_backend", "mount", "exfat_backend"),
    ("ufs_backend", "mount", "ufs_backend"),
    ("nested_pfs_index_cache", "mount", "nested_pfs_index_cache"),
    ("app_install_all", "library", "install_all"),
    ("auto_remove_missing_games", "library", "remove_missing"),
    ("auto_remove_games_with_dlc", "library", "remove_with_dlc"),
    ("auto_remove_missing_delay_seconds", "library", "remove_delay_seconds"),
    ("backport_fakelib", "fakelib", "enabled"),
    ("fakelib_default_mode", "fakelib", "default_mode"),
    ("global_fakelib", "fakelib", "global_enabled"),
    ("global_fakelib_path", "fakelib", "global_path"),
    ("global_fakelib_priority", "fakelib", "global_priority"),
    ("update_emulators", "emulators", "update_enabled"),
    ("emulators_path", "emulators", "path"),
    ("auto_update_ampr", "emulators", "auto_update_ampr"),
    ("ampr_update_url", "emulators", "ampr_update_url"),
    ("fan_target_temperature", "fan", "target_temperature"),
    ("lvd_exfat_sector_size", "sectors", "lvd_exfat"),
    ("lvd_ufs_sector_size", "sectors", "lvd_ufs"),
    ("lvd_pfs_sector_size", "sectors", "lvd_pfs"),
    ("md_exfat_sector_size", "sectors", "md_exfat"),
    ("md_ufs_sector_size", "sectors", "md_ufs"),
)

_NACH_V2 = {alt: (abschnitt, neu) for alt, abschnitt, neu in SCHLUESSEL}
_NACH_V1 = {(abschnitt, neu): alt for alt, abschnitt, neu in SCHLUESSEL}

#: Schluessel mit Ja/Nein-Wert. Geschrieben wird ``on``/``off`` (das Format 2 nimmt auch 1/0, true/false, yes/no).
_WAHRHEITSWERTE = frozenset({
    "debug", "quiet_mode", "library_sync_notification", "api_enabled", "force_mount", "persistent_image_mounts",
    "nested_pfs_index_cache", "app_install_all", "auto_remove_missing_games", "auto_remove_games_with_dlc",
    "backport_fakelib", "global_fakelib", "update_emulators", "auto_update_ampr",
})
_AN = ("1", "true", "yes", "on")
_AUS = ("0", "false", "no", "off")

#: Schluessel, die in ``profiles.ini`` stehen (Format 2) und in der Ansicht so heissen wie bisher.
PROFIL_SCHLUESSEL = ("fakelib_mode", "fakelib_exclude", "global_fakelib_exclude", "image_ro", "image_rw", "image_sector")

#: Alle Schluessel, die das Format 2 kennt - die Ansicht enthaelt nur diese.
BEKANNT = frozenset(_NACH_V2) | frozenset(PROFIL_SCHLUESSEL)

_FAKELIB_MODI = ("default", "full", "emulators", "disabled")
#: Kopfzeile ``[Name]``. Gierig bis zur letzten ``]``: Abbildnamen duerfen Klammern tragen (``[image:Spiel [v1].exfat]``).
_KOPF = re.compile(r"^\s*\[(.+)\]\s*(?:[#;].*)?$")
_SCHLUESSELZEILE = re.compile(r"^\s*([A-Za-z0-9_.-]+)\s*=(.*)$")


# --------------------------------------------------------------------------------------------------- erkennen
def format_erkennen(text: str) -> str:
    """``FORMAT_V2``, wenn die Datei Abschnitte hat, ``FORMAT_V1`` bei flachen Schluesseln, sonst ``""``.

    ``""`` heisst: nichts Aktives drin (leer oder nur Kommentare, so liefert ShadowMount+ seine Vorlage aus).
    Dann beweist die Datei nichts, und die Wahl des Anwenders gilt.

    Eine Byte-Order-Mark am Anfang zaehlt nicht mit (``ini_config.BOM``, hier wie in ``eintraege`` und ``_Datei``):
    Bis zum 04.12.2026 war ``\\ufeff[config]`` keine Kopfzeile - ``\\s`` uebergeht U+FEFF nicht -, und eine Datei,
    deren einziger Abschnitt oben stand, galt als Format 1.
    """
    flach = False
    for zeile in ohne_bom(text).splitlines():
        s = zeile.strip()
        if not s or s[0] in "#;":
            continue
        if _KOPF.match(zeile):
            return FORMAT_V2
        if "=" in s:
            flach = True
    return FORMAT_V1 if flach else ""


# --------------------------------------------------------------------------------------------------- lesen
def _wert_lesen(roh: str) -> str:
    roh = roh.strip()
    if roh.startswith('"'):
        aus: list[str] = []
        i = 1
        while i < len(roh):
            zeichen = roh[i]
            if zeichen == "\\" and i + 1 < len(roh):
                aus.append(roh[i + 1])
                i += 2
                continue
            if zeichen == '"':
                break
            aus.append(zeichen)
            i += 1
        return "".join(aus)
    treffer = re.search(r"[#;]", roh)
    return (roh[:treffer.start()] if treffer else roh).strip()


def _wert_schreiben(wert: str) -> str:
    """Wert fuer die Datei: in Anfuehrungszeichen, wenn ``#``, ``;``, ``"`` oder Randleerzeichen vorkommen."""
    if wert != wert.strip() or any(z in wert for z in '#;"') or wert == "":
        return '"' + wert.replace("\\", "\\\\").replace('"', '\\"') + '"'
    return wert


def eintraege(text: str) -> list[tuple[str, str, str]]:
    """Alle aktiven ``(Abschnitt, Schluessel, Wert)`` einer Datei im Format 2, in Dateireihenfolge.

    Ohne eine Byte-Order-Mark am Anfang (siehe ``format_erkennen``): Bis zum 04.12.2026 fehlte der erste Abschnitt einer
    solchen Datei, seine Schluessel standen im Abschnitt ``""`` und fehlten in der Ansicht.
    """
    abschnitt = ""
    ergebnis: list[tuple[str, str, str]] = []
    for zeile in ohne_bom(text).splitlines():
        s = zeile.strip()
        if not s or s[0] in "#;":
            continue
        kopf = _KOPF.match(zeile)
        if kopf:
            abschnitt = kopf.group(1).strip()
            continue
        treffer = _SCHLUESSELZEILE.match(zeile)
        if treffer:
            ergebnis.append((abschnitt, treffer.group(1), _wert_lesen(treffer.group(2))))
    return ergebnis


def _wahrheit(wert: str) -> "bool | None":
    klein = wert.strip().lower()
    if klein in _AN:
        return True
    if klein in _AUS:
        return False
    return None


def werte_gleich(ist: str, soll: str) -> bool:
    """Gleicher Wert? Bei Ja/Nein-Werten zaehlt die Bedeutung: ``on`` = ``1`` = ``true`` = ``yes``.

    Das Format 2 schreibt ``on``/``off``, die Sollwerte der Einrichtung stehen als ``1``/``0``. Ein reiner
    Textvergleich meldete deshalb bei jedem Lauf eine Abweichung, die sich nicht beheben liess.
    """
    a, b = str(ist).strip(), str(soll).strip()
    if a == b:
        return True
    wahr_a, wahr_b = _wahrheit(a), _wahrheit(b)
    return wahr_a is not None and wahr_a == wahr_b


def ansicht(config_text: str, profiles_text: str = "") -> str:
    """Der Zustand der Konsole als flacher Text in den **alten** Schluesseln.

    Nur Aktives kommt hinein. ``[mount] mode`` wird zu ``mount_read_only`` (1/0), ``[scan] path`` zu einer
    ``scanpath``-Zeile je Pfad, die Profile zu ``fakelib_mode=<ID>:<Modus>``, ``global_fakelib_exclude=<ID>``,
    ``image_ro``/``image_rw=<Name>`` und ``image_sector=<Name>:<Groesse>``. ``[smb:…]`` und ``[config]`` fehlen.
    """
    zeilen = [ANSICHT_MARKE]
    werte: dict[tuple[str, str], list[str]] = {}
    for abschnitt, schluessel, wert in eintraege(config_text):
        werte.setdefault((abschnitt.lower(), schluessel.lower()), []).append(wert)
    for alt, abschnitt, neu in SCHLUESSEL:
        for wert in werte.get((abschnitt, neu), []):
            if alt == "mount_read_only":
                wert = "1" if wert.strip().lower() == "ro" else "0" if wert.strip().lower() == "rw" else wert
            zeilen.append("%s=%s" % (alt, wert))
    spiele: list[str] = []
    abbilder: list[str] = []
    for abschnitt, schluessel, wert in eintraege(profiles_text):
        art, _, name = abschnitt.partition(":")
        art = art.strip().lower()
        name = name.strip()
        schluessel = schluessel.lower()
        if art == "game" and name:
            if schluessel == "fakelib" and wert.strip().lower() in _FAKELIB_MODI:
                spiele.append("fakelib_mode=%s:%s" % (name, wert.strip().lower()))
            elif schluessel == "ignore_global_fakelib" and _wahrheit(wert) is True:
                spiele.append("global_fakelib_exclude=%s" % name)
        elif art == "image" and name:
            if schluessel == "mount_mode" and wert.strip().lower() in ("ro", "rw"):
                abbilder.append("image_%s=%s" % (wert.strip().lower(), name))
            elif schluessel == "sector_size" and wert.strip() and wert.strip().lower() != "default":
                abbilder.append("image_sector=%s:%s" % (name, wert.strip()))
    return "\n".join(zeilen + spiele + abbilder) + "\n"


# --------------------------------------------------------------------------------------------------- schreiben
class _Datei:
    """Eine Datei im Format 2 als Zeilenliste - bearbeitet wird gezielt, der Rest bleibt wortgleich.

    Eine Byte-Order-Mark am Anfang wird abgenommen und von ``text()`` wieder vorangestellt. Bis zum 04.12.2026 blieb sie
    an der ersten Zeile: ``\\ufeff[config]`` galt nicht als Kopf, jede Aenderung stellte ein zweites ``[config]`` davor
    (die Marke stand danach mitten in der Datei), und stand oben ein anderer Abschnitt, bekam er einen zweiten Kopf am
    Ende - auch in profiles.ini (gemessen).
    """

    def __init__(self, text: str) -> None:
        self.bom = BOM if (text or "").startswith(BOM) else ""
        text = ohne_bom(text)
        self.eol = "\r\n" if "\r\n" in text else "\n"
        self.geaendert = False
        self.zeilen = text.splitlines()
        if not any(_KOPF.match(z) and _KOPF.match(z).group(1).strip().lower() == "config" for z in self.zeilen):
            # Neue oder fremde Datei: Versionsmarke voranstellen, wie ShadowMount+ sie schreibt.
            self.zeilen = ["[config]", "version = 2", ""] + self.zeilen

    def text(self) -> str:
        return self.bom + self.eol.join(self.zeilen) + self.eol

    def _abschnitte(self, name: str) -> "list[tuple[int, int]]":
        """``(Kopfzeile, Ende)`` jedes aktiven Abschnitts ``name`` in Dateireihenfolge (ohne Beachtung der Gross-/Kleinschreibung).

        Meist genau einer. Steht derselbe Kopf mehrfach in der Datei, liest ``eintraege`` die Schluessel aller dieser
        Abschnitte in die Ansicht; geschrieben wurde bis zum 22.12.2026 nur im ersten (Gesamtpruefung, gemessen an
        ``[scan]`` / ``[mount]`` / ``[scan]``: Ein Suchpfad aus dem zweiten ``[scan]`` liess sich in der Ansicht nicht
        entfernen und nicht aendern - er stand nach dem Schreiben weiter in der Datei, ein geaenderter zusaetzlich).
        """
        bereiche: "list[tuple[int, int]]" = []
        start = None
        for i, zeile in enumerate(self.zeilen):
            kopf = _KOPF.match(zeile)
            if not kopf or zeile.lstrip()[:1] in "#;":
                continue
            if start is not None:
                bereiche.append((start, i))
                start = None
            if kopf.group(1).strip().lower() == name.lower():
                start = i
        if start is not None:
            bereiche.append((start, len(self.zeilen)))
        return bereiche

    def _zeilen_des(self, name: str, schluessel: str) -> "tuple[list[int], int | None, tuple[int, int] | None]":
        """Aktive Zeilen des Schluessels (aus allen Abschnitten dieses Namens), eine auskommentierte Mustervorlage und der
        Bereich des ersten Abschnitts - dort wird eingefuegt, wenn es noch keine aktive Zeile gibt."""
        bereiche = self._abschnitte(name)
        if not bereiche:
            return [], None, None
        aktiv: list[int] = []
        muster: "int | None" = None
        for nummer, bereich in enumerate(bereiche):
            for i in range(bereich[0] + 1, bereich[1]):
                zeile = self.zeilen[i]
                s = zeile.strip()
                if s[:1] in "#;":
                    m = re.match(r"^\s*[#;]\s*([A-Za-z0-9_.-]+)\s*=", zeile)
                    if nummer == 0 and m and m.group(1).lower() == schluessel.lower():
                        muster = i
                    continue
                m = _SCHLUESSELZEILE.match(zeile)
                if m and m.group(1).lower() == schluessel.lower():
                    aktiv.append(i)
        return aktiv, muster, bereiche[0]

    def setzen(self, abschnitt: str, schluessel: str, werte: list[str]) -> None:
        """Setzt die aktiven Zeilen des Schluessels auf ``werte``; leer heisst auskommentieren."""
        aktiv, muster, bereich = self._zeilen_des(abschnitt, schluessel)
        self.geaendert = True
        if not werte:
            for i in aktiv:
                self.zeilen[i] = "# " + self.zeilen[i].lstrip()
            return
        neu = ["%s = %s" % (schluessel, _wert_schreiben(w)) for w in werte]
        for i, wert, zeile in zip(aktiv, werte, neu):
            # Eine Zeile, die an ihrer Stelle genau diesen Wert schon traegt, bleibt Byte fuer Byte stehen
            # (Gesamtpruefung 22.12.2026: Wer von drei ``[scan] path``-Zeilen eine aenderte, verlor an den beiden anderen
            # Anfuehrungszeichen, Abstaende und den Kommentar am Zeilenende - sie wurden mit demselben Wert neu geschrieben).
            vorhanden = _SCHLUESSELZEILE.match(self.zeilen[i])
            if vorhanden and _wert_lesen(vorhanden.group(2)) == wert:
                continue
            self.zeilen[i] = zeile
        for i in aktiv[len(neu):]:
            self.zeilen[i] = "# " + self.zeilen[i].lstrip()
        rest = neu[len(aktiv):]
        if not rest:
            return
        if aktiv:
            stelle = aktiv[min(len(aktiv), len(neu)) - 1] + 1
        elif muster is not None:
            stelle = muster + 1
        elif bereich is not None:
            stelle = bereich[1]
            while stelle > bereich[0] + 1 and not self.zeilen[stelle - 1].strip():
                stelle -= 1
        else:
            if self.zeilen and self.zeilen[-1].strip():
                self.zeilen.append("")
            self.zeilen.append("[%s]" % abschnitt)
            self.zeilen.extend(rest)
            return
        self.zeilen[stelle:stelle] = rest


def _mehrfach(text: str) -> dict[str, list[str]]:
    return parse_flat_ini_multi(text or "")


def _bool_wert(neu: str) -> str:
    wahr = _wahrheit(neu)
    return neu if wahr is None else ("on" if wahr else "off")


def _profil_schluessel(wert: str) -> "tuple[str, str]":
    name, _, rest = wert.partition(":")
    return name.strip(), rest.strip()


def zurueckschreiben(neue_ansicht: str, alte_config: str, alte_profile: str = "") -> "tuple[str, str, list[str]]":
    """Baut aus einer geaenderten Ansicht die beiden Dateien im Format 2.

    Verglichen wird mit ``ansicht(alte_config, alte_profile)``; nur Unterschiede werden eingetragen. Was die
    Ansicht nicht kennt, bleibt wortgleich.

    Returns:
        ``(config_text, profiles_text, nicht_uebernommen)`` - ``nicht_uebernommen`` nennt die Schluessel der Ansicht,
        die es im Format 2 nicht gibt (z. B. ``kstuff_delay``): Sie wurden nicht geschrieben.
    """
    alte_ansicht = ansicht(alte_config, alte_profile)
    alt = _mehrfach(alte_ansicht)
    neu = _mehrfach(neue_ansicht)
    config = _Datei(alte_config)
    profile = _Datei(alte_profile)
    uebergangen: list[str] = []
    abbild_modi = False
    fakelib_modi = False
    for schluessel in sorted(set(alt) | set(neu)):
        vorher, nachher = alt.get(schluessel, []), neu.get(schluessel, [])
        if vorher == nachher:
            continue
        if schluessel in ("fakelib_mode", "fakelib_exclude"):
            if not fakelib_modi:          # beide Schluessel teilen ``[game:ID] fakelib``: einmal gemeinsam abarbeiten
                fakelib_modi = True
                _fakelib_modi_anwenden(profile, alte_ansicht, neue_ansicht)
            continue
        if schluessel in ("image_ro", "image_rw"):
            if not abbild_modi:           # beide Schluessel teilen ``mount_mode``: einmal gemeinsam abarbeiten
                abbild_modi = True
                _abbild_modi_anwenden(profile, alt, neu)
            continue
        if schluessel in _NACH_V2:
            abschnitt, v2 = _NACH_V2[schluessel]
            if schluessel == "mount_read_only":
                werte = [("ro" if _wahrheit(w) else "rw") if _wahrheit(w) is not None else w for w in nachher]
            elif schluessel in _WAHRHEITSWERTE:
                werte = [_bool_wert(w) for w in nachher]
            else:
                werte = list(nachher)
            config.setzen(abschnitt, v2, werte)
        elif schluessel in PROFIL_SCHLUESSEL:
            _profil_anwenden(profile, schluessel, vorher, nachher)
        else:
            uebergangen.append(schluessel)
    return (config.text() if config.geaendert else alte_config,
            profile.text() if profile.geaendert else alte_profile, uebergangen)


def _fakelib_modi_anwenden(profile: _Datei, alte_ansicht: str, neue_ansicht: str) -> None:
    """Uebertraegt ``fakelib_mode``/``fakelib_exclude`` der Ansicht auf ``[game:ID] fakelib``.

    Beide Schluessel der Ansicht sind ein und derselbe Schluessel in ``profiles.ini``; ``fakelib_exclude=<ID>`` ist der
    alte Name fuer ``fakelib_mode=<ID>:disabled``, und der letzte Eintrag eines Titels gilt, gleich welcher der beiden
    Schluessel (``shadowmount_generation.FAKELIB_MODUS``). Getrennt abgearbeitet, kommentierte ``fakelib_mode`` (Eintrag
    verschwindet) die Zeile wieder aus, die ``fakelib_exclude`` (Eintrag kommt hinzu) gerade geschrieben hatte - derselbe
    Fehler wie bei ``image_ro``/``image_rw`` (Gesamtpruefung 22.12.2026, gemessen: Wer in der Ansicht
    ``fakelib_mode=PPSA01234:disabled`` oder ``:full`` durch ``fakelib_exclude=PPSA01234`` ersetzte, bekam
    ``# fakelib = disabled`` - der Titel hatte danach gar keinen Eintrag mehr). Darum wie dort: erst die Karte
    Titel -> Modus vor und nach der Aenderung bilden, dann nur den Unterschied schreiben.

    Die Karte entsteht aus dem Text der Ansicht, nicht aus ``_mehrfach``: Dort stehen die beiden Schluessel getrennt, und
    welche Zeile eines Titels die letzte war, ist nicht mehr zu sehen. Gelesen wird wie in ``parse_flat_ini_multi``.
    """
    def karte(ansicht_text: str) -> "dict[str, tuple[str, str]]":
        # Schluessel gross geschrieben: ``[game:ID]`` findet die Datei ohne Beachtung der Schreibung, ``ppsa00001`` und ``PPSA00001``
        # sind also derselbe Titel, und der letzte Eintrag gilt auch dann (Gegenlesen 22.12.2026). Geschrieben wird, was dasteht.
        ergebnis: "dict[str, tuple[str, str]]" = {}
        for rohzeile in ohne_bom(ansicht_text or "").splitlines():
            zeile = rohzeile.strip()
            if not zeile or zeile.startswith(("#", ";")) or "=" not in zeile:
                continue
            schluessel, _, wert = zeile.partition("=")
            schluessel = schluessel.strip()
            if schluessel == "fakelib_mode":
                titel, modus = _profil_schluessel(wert)
                ergebnis[titel.upper()] = (titel, modus.lower())
            elif schluessel == "fakelib_exclude":
                ergebnis[wert.strip().upper()] = (wert.strip(), "disabled")
        return ergebnis

    vorher, nachher = karte(alte_ansicht), karte(neue_ansicht)
    for kennung, (titel, _modus) in vorher.items():
        if kennung not in nachher:
            profile.setzen("game:%s" % titel, "fakelib", [])
    for kennung, (titel, modus) in nachher.items():
        if kennung and (kennung not in vorher or vorher[kennung][1] != modus):
            profile.setzen("game:%s" % titel, "fakelib", [modus])


def _abbild_modi_anwenden(profile: _Datei, alt: "dict[str, list[str]]", neu: "dict[str, list[str]]") -> None:
    """Uebertraegt ``image_ro``/``image_rw`` der Ansicht auf ``[image:Name] mount_mode``.

    Beide Schluessel der Ansicht sind ein und derselbe Schluessel in ``profiles.ini``. Wuerden sie getrennt
    abgearbeitet, loeschte ``image_rw`` (Name verschwindet) die Zeile wieder, die ``image_ro`` (Name kommt hinzu)
    gerade geschrieben hat: Ein Wechsel rw -> ro endete ohne aktiven ``mount_mode``. Darum erst die Karte
    Name -> Modus vor und nach der Aenderung bilden, dann nur den Unterschied schreiben.
    """
    def karte(ansicht_werte: "dict[str, list[str]]") -> dict[str, str]:
        ergebnis: dict[str, str] = {}
        for modus in ("ro", "rw"):
            for name in ansicht_werte.get("image_" + modus, []):
                if name.strip():
                    ergebnis[name.strip()] = modus
        return ergebnis

    vorher, nachher = karte(alt), karte(neu)
    for name in vorher:
        if name not in nachher:
            profile.setzen("image:%s" % name, "mount_mode", [])
    for name, modus in nachher.items():
        if vorher.get(name) != modus:
            profile.setzen("image:%s" % name, "mount_mode", [modus])


def _profil_anwenden(profile: _Datei, schluessel: str, vorher: list[str], nachher: list[str]) -> None:
    """Uebertraegt einen Profil-Schluessel der Ansicht auf ``profiles.ini``."""
    if schluessel in ("fakelib_mode", "fakelib_exclude", "global_fakelib_exclude"):
        feld = "ignore_global_fakelib" if schluessel == "global_fakelib_exclude" else "fakelib"
        def wert_zu(eintrag: str) -> "tuple[str, str]":
            if schluessel == "fakelib_mode":
                titel, modus = _profil_schluessel(eintrag)
                return titel, modus.lower()
            return eintrag.strip(), "on" if feld == "ignore_global_fakelib" else "disabled"
        alt_map = dict(wert_zu(e) for e in vorher)
        neu_map = dict(wert_zu(e) for e in nachher)
        for titel in alt_map:
            if titel not in neu_map:
                profile.setzen("game:%s" % titel, feld, [])
        for titel, wert in neu_map.items():
            if alt_map.get(titel) != wert and titel:
                profile.setzen("game:%s" % titel, feld, [wert])
        return
    # Abbilder: image_sector = <Name>:<Groesse> (image_ro/image_rw: siehe ``_abbild_modi_anwenden``)
    alt_map = dict(_profil_schluessel(e) for e in vorher)
    neu_map = dict(_profil_schluessel(e) for e in nachher)
    for name in alt_map:
        if name not in neu_map:
            profile.setzen("image:%s" % name, "sector_size", [])
    for name, groesse in neu_map.items():
        if alt_map.get(name) != groesse and name:
            profile.setzen("image:%s" % name, "sector_size", [groesse])


# --------------------------------------------------------------------------------------------------- Anzeige
#: Wie ein Schluessel der alten Fassung im Format 2 geschrieben wird (Meldungen, Editor).
_ANZEIGE: dict[str, str] = {alt: "[%s] %s" % (abschnitt, neu) for alt, abschnitt, neu in SCHLUESSEL}
_ANZEIGE.update({
    "fakelib_mode": "profiles.ini [game:ID] fakelib",
    "fakelib_exclude": "profiles.ini [game:ID] fakelib = disabled",
    "global_fakelib_exclude": "profiles.ini [game:ID] ignore_global_fakelib",
    "image_ro": "profiles.ini [image:Name] mount_mode = ro",
    "image_rw": "profiles.ini [image:Name] mount_mode = rw",
    "image_sector": "profiles.ini [image:Name] sector_size",
})
#: In Meldungstexten nur die unverwechselbaren Namen ersetzen: ``debug`` und ``language`` kommen als gewoehnliche
#: Woerter vor (debug.log, Debug-Bau), die duerfen nicht zu ``[general] debug`` werden.
_UEBERSETZBAR = tuple(sorted((k for k in _ANZEIGE if "_" in k or k == "scanpath"), key=len, reverse=True))
#: Stehen bleibt ausserdem (Pruefung 03.12.2026):
#:
#: * ein Name, der im Format 2 gleich heisst, wenn genau sein Abschnitt mit einem Leerzeichen unmittelbar davor steht
#:   (``[general] quiet_mode``) - das prueft :func:`_ersetzen`. Zehn Schluessel behalten im Format 2 ihren Namen, acht davon
#:   schreibt :func:`uebersetzen` um; ein zweiter Durchgang machte ``[general] [general] quiet_mode``. Nicht jedes ``] `` davor
#:   zaehlt: ``[SHADOWMOUNT] quiet_mode`` wird ``[SHADOWMOUNT] [general] quiet_mode``. Rohe Zeilen der Datei
#:   (``[general]`` und darunter ``quiet_mode = on``) sind keine Meldungstexte und werden nicht erkannt.
#: * ein Name, der an einem Pfad- oder Dateinamenzeichen haengt: direkt davor ``/``, ``\``, ``-`` oder ``.``, direkt dahinter
#:   ``/``, ``\``, ``-`` oder eine Endung (Punkt mit ASCII-Buchstabe oder -Ziffer, ``.txt``). ``GUI._t`` schreibt den fertigen
#:   Satz samt eingesetzter Werte um; aus ``C:\Spiele\scanpath\x.exfat`` wurde ``C:\Spiele\[scan] path\x.exfat``. Ein Punkt am
#:   Satzende (``update_emulators.``) ist keine Endung. (ASCII-Buchstabe, -Ziffer oder ``_`` daneben: ein anderes Wort.)
#:
#: Jedes andere Zeichen neben dem Namen (Leerzeichen, Klammer, Doppelpunkt, ``=``, Anfang oder Ende des Textes ...) gilt als
#: Satz. Ein Ordner ``C:\Kopie von scanpath`` oder eine Datei ``scanpath (2).exfat`` wird deshalb weiter umgeschrieben - von
#: einer Erwaehnung nicht zu unterscheiden. Umgekehrt bliebe ein neuer Satz mit ``update_emulators-Schalter`` alt; das meldet
#: ``test_in_den_vorlagen_bleibt_kein_alter_name`` (tests/test_shadowmount_config.py).
_MUSTER_ANZEIGE = re.compile(
    r"(?<![A-Za-z0-9_./\\-])(" + "|".join(re.escape(k) for k in _UEBERSETZBAR) + r")"
    r"(?![A-Za-z0-9_/\\-])(?!\.[A-Za-z0-9])")


def anzeigename(schluessel: str) -> str:
    """Name eines Schluessels im Format 2 (``update_emulators`` -> ``[emulators] update_enabled``); unbekannte bleiben."""
    return _ANZEIGE.get(schluessel, schluessel)


def wert_im_format_2(schluessel: str, wert: str) -> str:
    """Der Wert eines Schluessels der Ansicht so, wie :func:`zurueckschreiben` ihn in die ``config.ini`` schreibt (ohne
    Anfuehrungszeichen): Ja/Nein als ``on``/``off``, ``mount_read_only`` als ``ro``/``rw``, alles andere unveraendert.

    Fuer Meldungen: Der Mitschnitt-Assistent setzt ``update_emulators`` auf ``0``, in der Datei steht danach ``off``
    (Pruefung 04.12.2026)."""
    wahr = _wahrheit(wert)
    if schluessel == "mount_read_only":
        return wert if wahr is None else ("ro" if wahr else "rw")
    if schluessel in _WAHRHEITSWERTE:
        return _bool_wert(wert)
    return wert


def eintrag_anzeige(eintrag: str) -> str:
    """Eine Zeile der Ansicht (``schluessel=wert``) als Zeile des Formats 2 samt Abschnitt - so, wie
    :func:`zurueckschreiben` sie in ``config.ini`` oder ``profiles.ini`` schreibt.

    ``fakelib_exclude=PPSA01234`` und ``fakelib_mode=PPSA01234:disabled`` -> ``[game:PPSA01234] fakelib = disabled``,
    ``global_fakelib_exclude=PPSA01234`` -> ``[game:PPSA01234] ignore_global_fakelib = on``, ``image_ro=Name`` ->
    ``[image:Name] mount_mode = ro``, ``image_sector=Name:4096`` -> ``[image:Name] sector_size = 4096``,
    ``mount_read_only=1`` -> ``[mount] mode = ro``, ``fakelib_default_mode=disabled`` -> ``[fakelib] default_mode = disabled``
    (Ja/Nein als ``on``/``off``). Was sich so nicht lesen laesst (kein ``=``, unbekannter Schluessel, leerer Teil eines
    Profil-Eintrags: Titel, Abbildname, Modus oder Groesse), geht durch :func:`uebersetzen`. Die Titel-ID bleibt, wie der
    Eintrag sie bringt - aus ``sm_gen.fakelib_aus_eintrag`` gross, ein ``[game:ppsa01234]`` der Datei erscheint deshalb als
    ``[game:PPSA01234]``; den Modus schreibt die Funktion klein, wie :func:`zurueckschreiben`.

    Gedacht fuer Werte in Meldungen: ``GUI._t`` schreibt den fertigen Satz samt eingesetzter Werte um, und aus
    ``fakelib_mode=PPSA01234:disabled`` wurde ``profiles.ini [game:ID] fakelib=PPSA01234:disabled`` (Pruefung 04.12.2026).
    Grenzen: Der Rueckfall auf :func:`uebersetzen` ist so schief wie vorher (``fakelib_aus_eintrag`` liefert nie leere Teile),
    und ein Abbildname ohne Endung, der wie ein alter Schluessel heisst (``image_ro=scanpath``), wird von ``_t`` danach noch
    umgeschrieben.
    """
    text = (eintrag or "").strip()
    schluessel, gleich, wert = text.partition("=")
    schluessel, wert = schluessel.strip(), wert.strip()
    zeile: "tuple[str, str, str] | None" = None
    if not gleich:
        pass
    elif schluessel == "fakelib_mode":
        titel, modus = _profil_schluessel(wert)
        if titel and modus:
            zeile = ("game:" + titel, "fakelib", modus.lower())
    elif schluessel in ("fakelib_exclude", "global_fakelib_exclude"):
        if wert:
            zeile = (("game:" + wert, "ignore_global_fakelib", "on") if schluessel == "global_fakelib_exclude"
                     else ("game:" + wert, "fakelib", "disabled"))
    elif schluessel in ("image_ro", "image_rw"):
        if wert:
            zeile = ("image:" + wert, "mount_mode", schluessel[-2:])
    elif schluessel == "image_sector":
        name, groesse = _profil_schluessel(wert)
        if name and groesse:
            zeile = ("image:" + name, "sector_size", groesse)
    elif schluessel in _NACH_V2:
        abschnitt, neu = _NACH_V2[schluessel]
        zeile = (abschnitt, neu, wert_im_format_2(schluessel, wert))
    if zeile is None:
        return uebersetzen(text)
    return "[%s] %s = %s" % (zeile[0], zeile[1], _wert_schreiben(zeile[2]))


def _ersetzen(treffer: "re.Match[str]") -> str:
    """Die neue Schreibweise eines Treffers - oder der Name selbst, wenn er im Format 2 gleich heisst und genau
    ``[abschnitt] `` (ein Leerzeichen) unmittelbar davor steht, er also schon umgeschrieben ist."""
    alt = treffer.group(1)
    neu = _ANZEIGE[alt]
    if neu.endswith(" " + alt) and treffer.string.endswith(neu[:-len(alt)], 0, treffer.start()):
        return alt
    return neu


#: Die Ja/Nein-Schluessel und ``mount_read_only`` in der Schreibweise des Formats 2 (``[emulators] update_enabled``) - zu
#: jedem der alte Name, nach dem :func:`wert_im_format_2` den Wert schreibt.
_WERT_NACH_V2 = {_ANZEIGE[alt]: alt for alt in _WAHRHEITSWERTE | {"mount_read_only"}}
#: Ein solcher Name mit ``=`` und einem Wert aus ASCII-Buchstaben und -Ziffern dahinter (``[emulators] update_enabled=0``,
#: auch mit Leerzeichen oder Tab um das ``=``, nicht ueber das Zeilenende). Wie bei den Namen zaehlt nur, was allein steht:
#: Haengt der Name links an einem ASCII-Buchstaben, einer -Ziffer, ``_``, ``.``, ``/``, ``\`` oder ``-``
#: (``D:\Sicherung\[general] debug=1``) oder der Wert rechts an einem Wortzeichen, ``/``, ``\``, ``-`` oder einer Endung
#: (``.txt``), bleibt der Wert stehen; ein Punkt am Satzende stoert nicht. Links zaehlt wie beim Namen nur ASCII
#: (``ä[general] debug=1`` wird ``=on``); rechts zaehlt anders als beim Namen jedes Wortzeichen, auch ausserhalb von ASCII
#: und auch nach einem Punkt: ``=0ä``, ``=0.ä`` und ``=0._x`` bleiben (Pruefung 04.12.2026, Runden 3 und 4).
#:
#: Die Form mit Doppelpunkt (``update_enabled: 1 -> off``, Rueckfragen von Aufgabe 7 und vom Mitschnitt) wird nicht erkannt:
#: Dort steht links der Wert der Datei, wie er dasteht (fehlt er, die Vorgabe: ``on (Vorgabe)`` bzw. ``(Vorgabe)``), rechts
#: schon der Wert, den das Programm schreibt (``_sm_wert_anzeige``). Ein Ja/Nein-Wert in Dateischreibweise nach ``=``
#: (``0``/``1``, ``true``/``false``, ``yes``/``no``, auch gross) erscheint im Format 2 dagegen so, wie das Programm ihn
#: schreibt - auch in den Rueckstellmeldungen des Mitschnitts (``amprmitschnitt.restore_config``, ``restore_todo_wert``):
#: Steht in der Datei ``update_enabled = 1``, ``true`` oder ``yes``, meldet sie ``=on``. Gleiche Bedeutung fuer
#: ShadowMount+; die Datei selbst kommt byte-gleich zurueck (gemessen, Pruefung 04.12.2026). Uebersetzte Woerter bleiben,
#: wie sie sind: ``amprgen.auto_update_emulators`` zeigt ``update_enabled = an`` (de) oder ``= activé`` (fr) - nur englisch
#: ``on``/``off``.
_MUSTER_WERT = re.compile(
    r"(?<![A-Za-z0-9_./\\-])(" + "|".join(re.escape(n) for n in sorted(_WERT_NACH_V2, key=len, reverse=True)) + r")"
    r"([ \t]*=[ \t]*)([A-Za-z0-9]+)(?![\w/\\-])(?!\.\w)")


def _wert_ersetzen(treffer: "re.Match[str]") -> str:
    """Name und ``=`` wie gefunden, der Wert so, wie :func:`zurueckschreiben` ihn schreibt (``0`` -> ``off``)."""
    return treffer.group(1) + treffer.group(2) + wert_im_format_2(_WERT_NACH_V2[treffer.group(1)], treffer.group(3))


def uebersetzen(text: str) -> str:
    """Ersetzt in einem Meldungstext die alten Schluesselnamen durch ihre Schreibweise im Format 2 - und bei Ja/Nein-
    Schluesseln und ``[mount] mode`` den Wert nach ``=`` mit: ``update_emulators=0`` -> ``[emulators] update_enabled=off``,
    ``mount_read_only=1`` -> ``[mount] mode=ro``. Andere Werte (``an``, ``aus``, ``activé``, ``4096``) bleiben.

    Bis zum 04.12.2026 behielt der Wert seine alte Schreibweise; sieben feste Texte nannten im Format 2
    ``[emulators] update_enabled=0`` (fuenf, vier davon auch ``[emulators] auto_update_ampr=0``),
    ``[emulators] update_enabled=1`` oder ``[fakelib] enabled=1`` (je einer) (Pruefung 04.12.2026). Ein achter
    (``smcfg.frage``, "flache Zeilen wie update_emulators=0") aendert sich hier mit, erscheint aber nur, solange kein Format
    gewaehlt ist - dann schreibt ``GUI._t`` nichts um. Die Texte selbst bleiben bei ``0``/``1``: Im Format 1 gilt das weiter.

    Ein zweiter Durchgang aendert nichts mehr. Haengt ein Name an ``/``, ``\\`` oder ``-``, an einem Punkt davor oder an einer
    Endung dahinter (Pfad, Dateiname), bleibt er stehen und mit ihm sein Wert (Einzelheiten und Grenzen bei
    ``_MUSTER_ANZEIGE`` und ``_MUSTER_WERT``)."""
    return _MUSTER_WERT.sub(_wert_ersetzen, _MUSTER_ANZEIGE.sub(_ersetzen, text or ""))


def schluessel_bekannt(schluessel: str) -> bool:
    """Gibt es den Schluessel im Format 2 (config.ini oder profiles.ini)?"""
    return schluessel in BEKANNT
