"""Inhaltliche Pruefung und Reparatur von ``sce_sys/param.json``.

Bis v1.8.50 pruefte das Programm die Datei nur mit ``json.loads``: Sie musste
lesbar sein, mehr nicht. Damit rutschte alles durch, was syntaktisch stimmt und
trotzdem dazu fuehrt, dass die Konsole beim Einhaengen "Missing/invalid
param.json" meldet - eine Versionsnummer als Zahl statt als Zeichenkette, eine
``contentId``, die eine andere Title-ID nennt als das Feld ``titleId``, ein
fehlender Sprachblock, ein UTF-8-BOM am Dateianfang.

Dieses Modul schliesst die Luecke. Es ist bewusst als Bibliothek geschrieben
und nicht als eigenstaendiges Programm: Aufrufer sind der Bau (Aufgaben 1 und
4), der Validator (Aufgabe 8) und die Reparatur - alle drei brauchen dieselben
Befunde in derselben Form.

Drei Schweregrade, weil nicht jeder Verstoss gleich schwer wiegt:

``fehler``
    Bricht auf der Konsole. Beispiel: ``contentVersion`` als Zahl - dabei geht
    die fuehrende Null verloren, aus "01.000.000" wird 1.0.
``warnungen``
    Faellt auf, muss aber nicht scheitern. Beispiel: eine Sprache, die in
    keiner bekannten Liste steht.
``hinweise``
    Auffaellig, aber vermutlich in Ordnung. Beispiel: ein ``attribute``-Wert,
    der in keiner Dokumentation steht - es ist ein Bitfeld, da sind ungewohnte
    Kombinationen normal.

**Woher die Wertelisten stammen.** Nicht aus dem Bauch, sondern aus den
Referenzwerkzeugen unter ``PS5 SDK usw/``:

- ``LibProsperoPKG-2.5`` (``ProsperoParamEnums.cs``, ``ProsperoApplicationType.cs``)
  liefert die Schluesselnamen, die Sprach- und Laendercodes sowie die drei
  gueltigen ``applicationDrmType``-Tokens.
- ``src/HomebrewTest/sce_sys/param.json`` derselben Quelle ist eine
  vollstaendige, gueltige Datei und dient als Vorlage fuer die Reparatur.
- ``ps5-payload-sdk`` zeigt mit ``samples/install_app/FAKE02932`` das andere
  Extrem: eine Datei mit drei Feldern, die auf der Konsole laeuft. Deshalb sind
  hier nur wenige Felder harte Pflicht - der Rest ist Warnung.

Eine Falle, die diese Gegenueberstellung aufgedeckt hat: ``upgradable`` und
``demo`` sind **keine** ``applicationDrmType``-Werte, auch wenn sie oft so
notiert werden. Es sind Anwendungstypen; ``ProsperoApplicationTypes`` bildet
sie auf ``standard`` bzw. ``free`` ab. Wer sie in das Feld schreibt, bekommt
eine Datei, die kein Werkzeug der Kette akzeptiert.
"""
from __future__ import annotations

import json
import os
import re
import stat
from collections import OrderedDict
from typing import Any, Iterator

from ps5_validator.utils.param_manifest import APPLICATION_DRM_TYPES
from ps5_validator.utils.sicherung import sicherung_anlegen

# ---------------------------------------------------------------------------
# Wertelisten (Quelle: LibProsperoPKG 2.5)
# ---------------------------------------------------------------------------
#: ``applicationDrmType``. Genau diese drei Tokens kennt die Referenz - und
#: dieselben drei fuehrt der Manifest-Editor des Programms schon laenger. Die
#: Liste wird deshalb von dort uebernommen statt hier ein zweites Mal
#: geschrieben: Zwei Wahrheiten im selben Programm waeren eine zu viel.
DRM_TYPEN = frozenset(APPLICATION_DRM_TYPES)

#: Haeufige Verwechslung: Anwendungstyp statt DRM-Token. Der Wert nennt das
#: Token, auf das die Referenz den Typ abbildet - damit kann die Reparatur den
#: Eintrag geradeziehen, statt ihn nur zu bemaengeln.
#: Verwechslungen, die in echten Dumps vorkommen (gemessen am 22.10.2026: ``upgradable`` bei Dirt 5 und Terminator
#: Resistance, 2 von 35). Dort ist es ein Hinweis, kein Fehler; nur ein Paketbau braucht den Ersatzwert.
#: Nachgemessen am 24.10.2026 an 43 echten Dateien (35 Dump-Ordner, 3 weitere aus exFAT-Abbildern, LEGO Batman aus
#: dem PKG, 4 Pakete ohne param.json): 41 x standard, 2 x upgradable - ``demo``, ``paid``, ``standalone``, ``free`` und
#: ``freemium`` kommen in keiner vor. Ohne Messwert bleiben die uebrigen Verwechslungen Fehler.
DRM_AUS_ECHTEN_DUMPS = frozenset({"upgradable"})

DRM_VERWECHSLUNGEN = {
    "upgradable": "standard",
    "demo": "free",
    "paid": "standard",
    "standalone": "standard",
}

#: ``applicationCategoryType``. 0 ist das native Spiel; die uebrigen Werte
#: gehoeren zu System- und Medienanwendungen.
APP_KATEGORIEN = {
    0: "Natives Spiel",
    65536: "Prospero Native Media App",
    65792: "RNPS Media App",
    66048: "Web Based Media App",
    131328: "System Built-in App",
    131584: "Big Daemon",
    16777216: "ShellUI",
    33554432: "Daemon",
    50331648: "CommonDialog",
    67108864: "ShellApp",
}

CONTENT_BADGE_TYPEN = {0: "keiner", 1: "Spiel", 2: "sonstiges"}

# Bitfelder. Dokumentiert sind nur einzelne Kombinationen; alles andere ist ein
# Hinweis, kein Fehler.
BEKANNTE_ATTRIBUTE = frozenset({0, 1, 536870912, 1073741824, 1107296256, 1644167168})
BEKANNTE_ATTRIBUTE2 = frozenset({0, 4})
BEKANNTE_ATTRIBUTE3 = frozenset({0, 4, 68, 80, 132, 4160, 262148})

#: ``gameIntent.permittedIntents[].intentType``. Die Referenz nennt zwei; die
#: uebrigen beiden tauchen in freier Wildbahn auf und gelten hier als bekannt.
INTENT_TYPEN = frozenset({
    "launchActivity",
    "joinSession",
    "launchMultiplayerActivity",
    "launchByCustomParameters",
})

#: Sprachcodes fuer ``localizedParameters``.
SPRACHEN = frozenset({
    "ja-JP", "en-US", "fr-FR", "es-ES", "de-DE", "it-IT", "nl-NL", "pt-PT",
    "ru-RU", "ko-KR", "zh-Hant", "zh-Hans", "fi-FI", "sv-SE", "da-DK", "no-NO",
    "pl-PL", "pt-BR", "es-419", "tr-TR", "en-GB", "ar-AE", "fr-CA", "cs-CZ",
    "hu-HU", "el-GR", "ro-RO", "th-TH", "vi-VN", "id-ID",
    # Gemessen am 22.10.2026: Mafia The Old Country (Handelsspiel) traegt einen Block fuer Ukrainisch. Das Laendercodes-
    # Verzeichnis unten kennt UA schon; nur die Referenzliste von LibProsperoPKG 2.5 ist aelter.
    "uk-UA",
})

#: Laendercodes fuer ``ageLevel`` (ohne den Sonderschluessel ``default``).
LAENDER = (
    "AE", "AR", "AT", "AU", "BE", "BG", "BH", "BO", "BR", "CA", "CH", "CL",
    "CN", "CO", "CR", "CY", "CZ", "DE", "DK", "EC", "ES", "FI", "FR", "GB",
    "GR", "GT", "HK", "HN", "HR", "HU", "ID", "IE", "IL", "IN", "IS", "IT",
    "JP", "KR", "KW", "LB", "LU", "MT", "MX", "MY", "NI", "NL", "NO", "NZ",
    "OM", "PA", "PE", "PL", "PT", "PY", "QA", "RO", "RU", "SA", "SE", "SG",
    "SI", "SK", "SV", "TH", "TR", "TW", "UA", "US", "UY", "ZA",
)

DISC_INHALTSTYPEN = frozenset({"PS5GD", "PS5AC", "PS5GP", "PS4GD", "PS4AC", "PS4GP"})

# ---------------------------------------------------------------------------
# Pflichtfelder
# ---------------------------------------------------------------------------
# Zwei Stufen, und der Unterschied ist gemessen, nicht geraten: Die
# Beispieldatei des ps5-payload-sdk kommt mit drei Feldern aus und laeuft. Ein
# Retail-Backup traegt dagegen den vollen Satz. Wer die volle Liste als Pflicht
# erklaert, meldet jedes Homebrew faelschlich als kaputt.

#: Ohne diese Felder erkennt die Konsole gar keinen Titel.
HARTE_PFLICHTFELDER: dict[str, type] = {
    "titleId": str,
    "applicationCategoryType": int,
    "localizedParameters": dict,
}

#: Gehoert in jedes vollstaendige Paket, fehlt aber bei Homebrew regelmaessig.
WEICHE_PFLICHTFELDER: dict[str, type] = {
    "contentId": str,
    "contentVersion": str,
    "masterVersion": str,
    "conceptId": str,
    "applicationDrmType": str,
    "contentBadgeType": int,
    "attribute": int,
    "attribute2": int,
    "attribute3": int,
    "ageLevel": dict,
}

#: Weiche Pflichtfelder, deren Fehlen nur ein Hinweis ist: Gemessen am 22.10.2026 fehlt ``conceptId`` bei einem
#: veroeffentlichten Spiel (Arkanoid Eternal Battle, 2 von 39 Dumps). Der Wert ist eine Kennung des PlayStation-
#: Katalogs und laesst sich nicht aus der Datei ableiten - repariert wird er nie.
OHNE_WARNUNG = frozenset({"conceptId"})

# ---------------------------------------------------------------------------
# Muster
# ---------------------------------------------------------------------------
#: Diese Felder prueft ``_versionen_pruefen`` mit eigener, genauerer Meldung.
_VERSIONSFELDER = frozenset({"contentVersion", "masterVersion",
                             "originContentVersion", "targetContentVersion"})

# ``[0-9]`` statt ``\d`` (das auch andere Ziffern als 0-9 annimmt) und ``\Z`` statt ``$`` (das auch vor einem Zeilenende am Schluss passt):
# ``"PPSA01234\n"`` galt sonst als gueltige titleId, und die Reparatur liess sie stehen (Pruefrunde 03.12.2026, Runde 8).
RE_TITLE_ID = re.compile(r"^[A-Z]{4}[0-9]{5}\Z")
RE_CONTENT_ID = re.compile(r"^[A-Z]{2}[0-9]{4}-[A-Z]{4}[0-9]{5}_00-[A-Za-z0-9_\-]{16}\Z")
RE_VERSION_LANG = re.compile(r"^[0-9]{2}\.[0-9]{3}\.[0-9]{3}\Z")
RE_VERSION_KURZ = re.compile(r"^[0-9]{2}\.[0-9]{2}\Z")
RE_HEX64 = re.compile(r"^0x[0-9A-Fa-f]{16}\Z")
RE_DATUM = re.compile(r"^[0-9]{4}-[0-9]{2}-[0-9]{2}( [0-9]{2}:[0-9]{2}:[0-9]{2})?\Z")


#: Der Einzeiler, der nach der param.json-Prüfung im sichtbaren
#: Protokollfeld steht - als Vorgabe. Die Oberfläche reicht über ``texte``
#: die übersetzte Fassung herein; dieses Modul darf ``i18n`` nicht
#: einbinden. Dasselbe Muster wie in ``pkg_merger.MELDUNGEN``.
MELDUNGEN: dict[str, str] = {
    "param_fehlt": "param.json fehlt",
    "param_unlesbar": "param.json nicht lesbar: {grund}",
    "param_in_ordnung": "param.json in Ordnung",
    "param_befunde": "param.json: {teile}",
    "grund_unbekannt": "unbekannt",
    "anzahl_fehler": "{anzahl} Fehler",
    "anzahl_warnungen": "{anzahl} Warnung(en)",
    "anzahl_hinweise": "{anzahl} Hinweis(e)",
    # Zeilen fuer das Protokoll (als_text) und die Typnamen in den Befunden.
    "zeile_fehler": "[FEHLER] {text}",
    "zeile_warnung": "[WARNUNG] {text}",
    "zeile_hinweis": "[HINWEIS] {text}",
    "typname_str": "Zeichenkette",
    "typname_int": "Ganzzahl",
    "typname_dict": "Objekt",
    "typname_list": "Liste",
    "typname_bool": "Wahrheitswert",
    "typname_float": "Kommazahl",
    "typname_null": "leerer Wert",
    # Die Einzelbefunde und die Reparaturschritte (Durchsicht, Runde 18,
    # 25.09.2026) - bis dahin fest deutsch in den Pruefungen. Die Kennung
    # nennt Pruefung, Schweregrad und laufende Nummer.
    "typ_fehler_1": "{umfeld}{name}: Wahrheitswert statt Ganzzahl",
    "typ_fehler_2": "{umfeld}{name}: erwartet {typ}, gefunden {typ2} ({wert!r})",
    "ids_fehler_1": "titleId '{title_id}' passt nicht auf das Muster AAAA99999 (z. B. PPSA12345)",
    "ids_hinweis_1": "titleId beginnt mit '{wert}' - Retail-PS5-Titel nutzen PPSA",
    "ids_fehler_2": "contentId hat {anzahl} Zeichen, erwartet sind 36",
    "ids_fehler_3": "contentId '{content_id}' passt nicht auf das Muster XX9999-AAAA99999_00-<16 Zeichen>",
    "ids_fehler_4": "contentId nennt die Title-ID '{eingebettet}', das Feld titleId aber '{title_id}' - beide müssen gleich sein",
    "ids_warnung_1": "contentId-Kennung '{kennung}' enthält Kleinbuchstaben - üblich sind Großbuchstaben und Ziffern",
    "ids_warnung_2": "Ordnername '{spielordner}' passt nicht zu titleId '{title_id}' - Loader finden die Installation sonst nicht",
    "ids_hinweis_2": "Der übergeordnete Ordner heißt '{spielordner}', erwartet wäre '{title_id}' oder '{title_id}-app'",
    "versionen_fehler_1": "{name} ist eine Zahl ({wert}) und muss eine Zeichenkette sein (\"{form}\") - sonst geht die führende Null verloren",
    "versionen_fehler_2": "{name}: erwartet Zeichenkette, gefunden {typ}",
    "versionen_fehler_3": "{name} '{wert}' passt nicht auf das Format {form}",
    "versionen_fehler_4": "originContentVersion ({originContentVersion}) ist neuer als contentVersion ({contentVersion})",
    "versionen_warnung_1": "targetContentVersion ({targetContentVersion}) liegt über contentVersion ({contentVersion}) - bei echten Dumps liegt sie darunter",
    "versionen_warnung_2": "originContentVersion weicht bei einem Basisspiel von contentVersion ab - ist das in Wahrheit ein Patch?",
    "wertelisten_warnung_1": "applicationCategoryType {kategorie} ist kein dokumentierter Wert (0 = natives Spiel)",
    "wertelisten_fehler_1": "applicationDrmType '{drm}' ist ein Anwendungstyp, kein DRM-Wert - gemeint ist '{ersatz}'",
    "wertelisten_fehler_2": "applicationDrmType '{drm}' ist unbekannt - erlaubt sind {wert}",
    "wertelisten_warnung_2": "contentBadgeType {abzeichen} ist unbekannt - erlaubt: 0, 1, 2",
    "wertelisten_hinweis_2": "applicationDrmType '{drm}' steht in echten Dumps (Dirt 5, Terminator Resistance) - die Paket-Werkzeuge kennen nur standard und free, ein Dump wird deshalb nicht verändert",
    "wertelisten_hinweis_1": "{name} = {wert} steht in keiner Dokumentation - es ist ein Bitfeld und kann trotzdem stimmen",
    "sprachen_fehler_1": "localizedParameters.defaultLanguage fehlt",
    "sprachen_fehler_2": "localizedParameters.defaultLanguage muss ein Sprachcode als Zeichenkette sein (z. B. \"en-US\")",
    "sprachen_warnung_1": "defaultLanguage '{standard}' ist kein bekannter Sprachcode",
    "sprachen_fehler_3": "localizedParameters hat keinen Block für die Standardsprache '{standard}'",
    "sprachen_warnung_2": "localizedParameters['{name}'] ist kein bekannter Sprachcode",
    "sprachen_fehler_4": "localizedParameters['{name}'] muss ein Objekt sein",
    "sprachen_fehler_5": "localizedParameters['{name}'].titleName fehlt oder ist leer",
    "sprachen_fehler_6": "localizedParameters enthält keinen einzigen Sprachblock",
    "altersfreigaben_fehler_1": "ageLevel enthält keinen Eintrag 'default'",
    "altersfreigaben_warnung_1": "ageLevel['{name}'] ist kein bekannter Ländercode",
    "altersfreigaben_fehler_2": "ageLevel['{name}'] muss eine Ganzzahl sein, ist {wert!r}",
    "altersfreigaben_warnung_2": "ageLevel['{name}'] = {wert} liegt außerhalb von 0 bis 21",
    "absichten_hinweis_1": "gameIntent fehlt - gesehen bei veröffentlichten Spielen ohne Aktivitäten, nichts zu tun",
    "absichten_fehler_1": "gameIntent muss ein Objekt sein",
    "absichten_fehler_2": "gameIntent.permittedIntents fehlt oder ist leer",
    "absichten_fehler_3": "permittedIntents[{nummer}] muss ein Objekt sein",
    "absichten_fehler_4": "permittedIntents[{nummer}].intentType fehlt",
    "absichten_warnung_2": "permittedIntents[{nummer}].intentType '{typ}' ist unbekannt",
    "hexfelder_fehler_1": "{name} muss eine Hex-Zeichenkette sein (z. B. \"0x0114000000000000\"), ist {typ}",
    "hexfelder_fehler_2": "{name} '{wert}' passt nicht auf 0x gefolgt von 16 Hex-Ziffern",
    "hexfelder_warnung_1": "Firmware-Grenze '{hoechste_firmware}' nicht lesbar, erwartet z. B. 5.50",
    "hexfelder_fehler_3": "requiredSystemSoftwareVersion verlangt Firmware {firmware}, die Zielkonsole hat höchstens {hoechste_firmware} - das Spiel wird ein Systemupdate fordern",
    "werkzeugblock_fehler_1": "pubtools muss ein Objekt sein",
    "werkzeugblock_warnung_1": "pubtools.creationDate '{datum}' - erwartet 'jjjj-mm-tt hh:mm:ss'",
    "werkzeugblock_fehler_2": "pubtools.submission muss ein Wahrheitswert sein",
    "disc_fehler_1": "disc muss eine Liste sein",
    "disc_fehler_2": "{name} fehlt (bei Disc-Abzügen Pflicht)",
    "disc_fehler_3": "{name} muss eine Ganzzahl sein",
    "disc_fehler_4": "discNumber {nummer} liegt außerhalb von 1 bis {gesamt}",
    "disc_warnung_1": "discTotal = {gesamt}, die Liste disc hat aber {anzahl} Einträge",
    "disc_fehler_5": "disc[{nummer}] muss ein Objekt sein",
    "disc_fehler_6": "{umfeld}{name} fehlt (bei Disc-Abzügen Pflicht)",
    "disc_hinweis_1": "{umfeld}masterDataId '{kennung}' weicht von titleId '{title_id}' ab",
    "disc_hinweis_2": "{umfeld}role = '{rolle}' (dokumentiert ist 'Play Disc')",
    "disc_fehler_7": "{umfeld}contents[{lfd}] muss ein Objekt sein",
    "disc_fehler_8": "{umfeld2}contentId fehlt",
    "disc_fehler_9": "{umfeld2}contentId hat {anzahl} statt 36 Zeichen",
    "disc_fehler_10": "{umfeld2}contentType fehlt",
    "disc_warnung_2": "{umfeld2}contentType '{typ}' ist unbekannt (z. B. PS5GD)",
    "disc_warnung_3": "{umfeld}files ist leer - Disc-Abzüge führen dort die Dateien",
    "disc_fehler_11": "{umfeld}files[{lfd}] muss ein Objekt sein",
    "disc_fehler_12": "{umfeld2}fileName fehlt",
    "disc_fehler_13": "{umfeld2}digests fehlt",
    "disc_warnung_4": "{umfeld2}digests ist keine Hex-Zeichenkette",
    "disc_fehler_14": "{umfeld2}digests enthält Nicht-Zeichenketten",
    "disc_fehler_15": "{umfeld2}digests hat einen unerwarteten Typ",
    "disc_fehler_16": "{umfeld}localizedParameters.defaultLanguage fehlt",
    "disc_fehler_17": "{umfeld}localizedParameters hat keinen Block für '{standard}'",
    "nachbarn_warnung_1": "sce_sys/icon0.png fehlt - ohne Symbol taucht der Titel unter Umständen nicht auf dem Startbildschirm auf",
    "nachbarn_hinweis_1": "eboot.bin liegt nicht neben dem Ordner sce_sys",
    "laden_fehler_1": "Datei nicht vorhanden",
    "laden_fehler_2": "nicht lesbar: {exc}",
    "laden_fehler_3": "Die Datei beginnt mit einem UTF-8-BOM - das allein genügt für 'invalid param.json'. Sie muss ohne BOM gespeichert werden.",
    "laden_fehler_4": "Die Datei ist UTF-16 kodiert und muss UTF-8 sein",
    "laden_fehler_5": "kein gültiges UTF-8: {exc}",
    "laden_fehler_6": "JSON-Syntaxfehler in Zeile {lineno}, Spalte {colno}: {msg}",
    "laden_fehler_7": "  -> {wert}",
    "laden_fehler_8": "  -> es steht mindestens ein Komma vor einer schließenden Klammer",
    "laden_fehler_9": "Das Wurzelelement ist kein Objekt",
    "inhalt_fehler_1": "Pflichtfeld '{name}' fehlt",
    "inhalt_warnung_1": "Feld '{name}' fehlt - vollständige Pakete führen es, Homebrew kommt ohne aus",
    "inhalt_hinweis_1": "versionFileUri fehlt - laut Dokumentation Pflicht, bei einfachen Anwendungen darf es aber leer bleiben",
    "inhalt_hinweis_4": "originContentVersion fehlt bei einem Patch - gesehen bei einem veröffentlichten Spiel, nichts zu tun",
    "inhalt_hinweis_2": "Der Schlüssel disc ist vorhanden, aber leer",
    "inhalt_hinweis_3": "Feld '{name}' fehlt - gesehen bei veröffentlichten Spielen, nichts zu tun",
    "rep_aenderung_1": "titleId auf '{title_id}' gesetzt",
    "rep_aenderung_2": "titleId von '{vorhandene_id}' auf '{title_id}' berichtigt",
    "rep_aenderung_3": "titleId von {kennung!r} auf '{aus_inhalt}' berichtigt (aus der contentId)",
    "rep_aenderung_4": "contentId auf '{content_id}' gesetzt",
    "rep_aenderung_5": "contentId auf die Title-ID '{kennung}' abgeglichen",
    "rep_aenderung_6": "contentVersion von {wert!r} auf {inhaltsversion!r} berichtigt (aus sce_sys/pfs-version.dat)",
    "rep_aenderung_7": "{name} von {wert!r} auf '{umgewandelt}' umgeschrieben",
    "rep_aenderung_8": "{name} von {wert!r} auf '{vorgabe}' gesetzt",
    "rep_aenderung_9": "applicationDrmType '{drm}' auf '{ersatz}' berichtigt",
    "rep_aenderung_10": "localizedParameters neu angelegt",
    "rep_aenderung_11": "localizedParameters.defaultLanguage auf 'en-US' gesetzt",
    "rep_aenderung_12": "Sprachblock '{standard}' angelegt",
    "rep_aenderung_13": "titleName in '{standard}' ergänzt",
    "rep_aenderung_14": "ageLevel mit allen Ländern angelegt (Stufe 0)",
    "rep_aenderung_15": "ageLevel.default ergänzt (Stufe 0)",
    "rep_aenderung_16": "{name} ergänzt ({vorgabe!r})",
    "rep_aenderung_17": "{name} von {wert!r} auf {zahl!r} umgeschrieben",
    "rep_aenderung_18": "{name} von {wert!r} auf {ersatz!r} gesetzt",
    "rep_aenderung_19": "{name} von {wert!r} auf '0x0000000000000000' gesetzt",
    # PS4-Spiele (pruefe_ps4, 01.12.2026): Die Kenndatei ist sce_sys/param.sfo; dazu braucht es fuer den Start eine
    # param.json mit derselben Title-ID (an der Konsole gemessen, siehe pruefe_ps4).
    "ps4_in_ordnung": "param.sfo und param.json in Ordnung (PS4-Spiel {title_id})",
    "ps4_befunde": "Kenndateien (PS4-Spiel): {teile}",
    "ps4_json_fehlt": "sce_sys/param.json fehlt - ShadowMount+ erkennt das PS4-Spiel zwar an der param.sfo, das System bricht den Start ohne sie aber ab (Fehler 0x80551618)",
    "ps4_sfo_fehlt": "sce_sys/param.sfo fehlt",
    "ps4_sfo_unlesbar": "sce_sys/param.sfo nicht lesbar: {exc}",
    "ps4_sfo_kein_sfo": "sce_sys/param.sfo ist keine SFO-Datei (die Kennung PSF am Anfang fehlt)",
    "ps4_sfo_tabelle": "sce_sys/param.sfo ist beschädigt (die Tabelle der Einträge passt nicht zur Datei)",
    "ps4_groesse": "{datei} hat {groesse} Bytes - ShadowMount+ liest eine Kenndatei nur, wenn sie nicht leer und höchstens 1 MiB groß ist",
    "ps4_sfo_ohne_title_id": "sce_sys/param.sfo enthält keine TITLE_ID",
    "ps4_sfo_title_id_form": "TITLE_ID {title_id!r} der param.sfo passt nicht auf das Muster AAAA99999 (z. B. CUSA12345)",
    "ps4_json_unlesbar": "sce_sys/param.json neben der param.sfo ist nicht lesbar ({grund}) - ShadowMount+ liest sie vor der param.sfo und erkennt das Spiel dann nicht",
    "ps4_json_title_id": "sce_sys/param.json neben der param.sfo nennt keine gültige titleId ({wert!r}) - ShadowMount+ liest sie vor der param.sfo und erkennt das Spiel dann nicht",
    "ps4_json_ohne_title_id": "sce_sys/param.json neben der param.sfo nennt keine titleId - ShadowMount+ liest sie vor der param.sfo und erkennt das Spiel dann nicht",
    "ps4_json_andere_id": "sce_sys/param.json nennt die Title-ID '{json_id}', die param.sfo aber '{sfo_id}' - ShadowMount+ liest die param.json zuerst und meldet das Spiel unter der falschen Kennung an",
}


def _satz(texte: "dict[str, str] | None", kennung: str, /, **werte) -> str:
    """Eine Vorlage, übersetzt wenn möglich.

    ``texte`` und ``kennung`` sind nur-positionell (``/``): Die Befunde
    tragen Platzhalter wie ``{kennung}`` - als Schluesselwort uebergeben,
    stiess das bis zur Durchsicht (Runde 18) mit dem Parameternamen zusammen
    ("got multiple values for argument 'kennung'").
    """
    vorlage = (texte or {}).get(kennung) or MELDUNGEN[kennung]
    try:
        return vorlage.format(**werte)
    except (KeyError, IndexError, ValueError):
        return MELDUNGEN[kennung].format(**werte)


# ---------------------------------------------------------------------------
# Befund
# ---------------------------------------------------------------------------
class Befund:
    """Ergebnis einer Pruefung: Fehler, Warnungen, Hinweise und Eckdaten.

    Args:
        texte: Uebersetzte Vorlagen je Kennung aus :data:`MELDUNGEN`. Die
            Pruefungen bauen ihre Saetze damit (:meth:`satz`), und
            :meth:`zusammenfassung` sowie :meth:`als_text` nehmen sie, wenn
            ihnen keine eigenen mitgegeben werden (Durchsicht, Runde 18).
    """

    def __init__(self, pfad: str = "", texte: "dict[str, str] | None" = None) -> None:
        self.pfad = pfad
        self.texte = texte
        self.fehler: list[str] = []
        self.warnungen: list[str] = []
        self.hinweise: list[str] = []
        self.info: "OrderedDict[str, str]" = OrderedDict()
        #: True, wenn die Datei gar nicht erst gelesen werden konnte (fehlt,
        #: kein UTF-8, kein gueltiges JSON). Dann ist Reparatur nicht moeglich,
        #: nur Neuanlage.
        self.unlesbar = False
        #: True, wenn die Datei ueberhaupt nicht existiert.
        self.fehlt = False
        #: Erkannter Typ: "base", "patch" oder "disc"; "ps4" bei :func:`pruefe_ps4`.
        self.art = ""
        #: Nur :func:`pruefe_ps4`: True, wenn eine **vorhandene** ``param.json`` neben der ``param.sfo`` beanstandet ist
        #: (unlesbar, ohne gueltige oder mit anderer Title-ID).
        self.json_stoert = False
        #: Nur :func:`pruefe_ps4`: True, wenn die ``param.json`` fehlt - das Spiel wird dann erkannt, startet aber nicht.
        self.json_fehlt = False
        #: Nur :func:`pruefe_ps4`: Was die ``param.json`` in Ordnung bringt - :data:`ABHILFE_ANLEGEN` (sie fehlt),
        #: :data:`ABHILFE_ERGAENZEN` (lesbar, nur ohne gueltige ``titleId`` - so sehen die eigenen ``param.json`` neuerer
        #: PS4-Spiele aus) oder :data:`ABHILFE_ERSETZEN` (unlesbar oder andere Title-ID). Leer, wenn nichts zu tun ist
        #: oder die ``param.sfo`` nicht traegt, aus der die Angaben kaemen (:func:`ps4_param_json_richten`).
        self.json_abhilfe = ""
        #: Nur :func:`pruefe_ps4`: True, wenn die ``param.sfo`` selbst beanstandet ist - das laesst sich hier nicht beheben.
        self.sfo_fehlerhaft = False

    # -- Erfassen ----------------------------------------------------------
    def satz(self, kennung: str, /, **werte: Any) -> str:
        """Ein Befundsatz aus :data:`MELDUNGEN` - in der Sprache der Vorlagen."""
        return _satz(self.texte, kennung, **werte)

    def fehler_melden(self, text: str) -> None:
        self.fehler.append(text)

    def warnen(self, text: str) -> None:
        self.warnungen.append(text)

    def hinweis(self, text: str) -> None:
        self.hinweise.append(text)

    # -- Auswerten ---------------------------------------------------------
    @property
    def ok(self) -> bool:
        """True, wenn kein Fehler vorliegt. Warnungen zaehlen nicht dagegen."""
        return not self.fehler

    @property
    def reparierbar(self) -> bool:
        """True, wenn sich die Datei lesen liess und Beanstandungen hat.

        Eine fehlende oder unlesbare Datei ist nicht reparierbar - sie muss neu
        angelegt werden.
        """
        return not self.fehlt and not self.unlesbar and bool(self.fehler or self.warnungen)

    def zusammenfassung(self, texte: "dict[str, str] | None" = None) -> str:
        """Einzeiler fuer das Protokoll.

        Args:
            texte: Vorlagen je Kennung; fehlt eine, gilt die aus
                :data:`MELDUNGEN`. Der Satz steht im sichtbaren
                Protokollfeld des Hauptfensters, nicht nur in der Datei.
                Ohne Angabe gelten die Vorlagen des Befunds.
        """
        if texte is None:
            texte = self.texte
        if self.art == "ps4":
            if self.ok and not self.warnungen:
                return _satz(texte, "ps4_in_ordnung", title_id=self.info.get("titleId", "-"))
            teile = []
            if self.fehler:
                teile.append(_satz(texte, "anzahl_fehler", anzahl=len(self.fehler)))
            if self.warnungen:
                teile.append(_satz(texte, "anzahl_warnungen", anzahl=len(self.warnungen)))
            if self.hinweise:
                teile.append(_satz(texte, "anzahl_hinweise", anzahl=len(self.hinweise)))
            return _satz(texte, "ps4_befunde", teile=", ".join(teile))
        if self.fehlt:
            return _satz(texte, "param_fehlt")
        if self.unlesbar:
            return _satz(texte, "param_unlesbar",
                         grund=(self.fehler[0] if self.fehler
                                else _satz(texte, "grund_unbekannt")))
        if self.ok and not self.warnungen:
            return _satz(texte, "param_in_ordnung")
        teile = []
        if self.fehler:
            teile.append(_satz(texte, "anzahl_fehler", anzahl=len(self.fehler)))
        if self.warnungen:
            teile.append(_satz(texte, "anzahl_warnungen",
                               anzahl=len(self.warnungen)))
        if self.hinweise:
            teile.append(_satz(texte, "anzahl_hinweise",
                               anzahl=len(self.hinweise)))
        return _satz(texte, "param_befunde", teile=", ".join(teile))

    def als_text(self, mit_hinweisen: bool = True) -> list[str]:
        """Alle Befunde als Zeilenliste, jede mit vorangestelltem Schweregrad.

        Die Vorsaetze ("[FEHLER]" usw.) kommen aus den Vorlagen des Befunds -
        bis zur Durchsicht (Runde 18) standen sie fest deutsch hier.
        """
        zeilen = [self.satz("zeile_fehler", text=t) for t in self.fehler]
        zeilen += [self.satz("zeile_warnung", text=t) for t in self.warnungen]
        if mit_hinweisen:
            zeilen += [self.satz("zeile_hinweis", text=t) for t in self.hinweise]
        return zeilen


# ---------------------------------------------------------------------------
# Hilfsfunktionen
# ---------------------------------------------------------------------------
def firmware_aus_text(wert: str) -> int | None:
    """``"5.50"`` -> ``0x0550000000000000``.

    Die Nibbles sind BCD, nicht binaer: Aus der 50 wird 0x50, nicht 0x32.
    """
    treffer = re.match(r"^(\d{1,2})\.(\d{2})$", (wert or "").strip())
    if not treffer:
        return None
    try:
        haupt = int(treffer.group(1).zfill(2), 16)
        neben = int(treffer.group(2), 16)
    except ValueError:
        return None
    return (haupt << 56) | (neben << 48)


def firmware_als_text(roh: int) -> str:
    """``0x0550000000000000`` -> ``"05.50"``."""
    return f"{(roh >> 56) & 0xFF:02X}.{(roh >> 48) & 0xFF:02X}"


def _versionstupel(wert: object) -> tuple[int, ...] | None:
    if not isinstance(wert, str):
        return None
    try:
        return tuple(int(teil) for teil in wert.split("."))
    except ValueError:
        return None


#: Kennungen der Typnamen in :data:`MELDUNGEN` (bis Runde 18 der Text selbst).
_TYPNAMEN = {str: "typname_str", int: "typname_int", dict: "typname_dict",
             list: "typname_list", bool: "typname_bool", float: "typname_float",
             # JSON-null: bis zum 01.12.2026 stand der Python-Name "NoneType" in der Meldung (Gesamtpruefung, N5-1).
             type(None): "typname_null"}


def _typname(typ: type, texte: "dict[str, str] | None" = None) -> str:
    kennung = _TYPNAMEN.get(typ)
    if kennung is None and isinstance(typ, type):
        # Auch Unterklassen: :func:`laden` liest ein JSON-Objekt als ``OrderedDict`` - bis zum 01.12.2026 stand dann der
        # Python-Name "OrderedDict" in der Meldung statt "Objekt" (Gesamtpruefung, B4-1).
        kennung = next((k for basis, k in _TYPNAMEN.items() if issubclass(typ, basis)), None)
    return _satz(texte, kennung) if kennung else typ.__name__


def _typ_pruefen(befund: Befund, daten: dict, name: str, erwartet: type,
                 umfeld: str = "") -> bool:
    """True, wenn ``name`` vorhanden ist und den erwarteten Typ hat."""
    if name not in daten:
        return False
    wert = daten[name]
    # bool ist in Python eine int-Unterklasse - hier nie gewollt.
    if erwartet is int and isinstance(wert, bool):
        befund.fehler_melden(befund.satz("typ_fehler_1", umfeld=umfeld, name=name))
        return False
    if not isinstance(wert, erwartet):
        befund.fehler_melden(befund.satz(
            "typ_fehler_2", umfeld=umfeld, name=name,
            typ=_typname(erwartet, befund.texte),
            # Gekuerzt: Der Wert kann ein Objekt mit hunderttausend Zeichen sein, und die Zeile steht im Protokoll und in
            # der Rueckfrage (wie beim PS4-Zweig, B4-1).
            # Ein JSON-null in seiner Schreibweise der Datei, nicht als Pythons "None".
            typ2=_typname(type(wert), befund.texte),
            wert=_Gezeigt("null") if wert is None else _gekuerzt(wert)))
        return False
    return True


def art_erkennen(daten: dict) -> str:
    """Unterscheidet Basisspiel, Patch und Disc-Abzug."""
    if isinstance(daten.get("disc"), list) and daten["disc"]:
        return "disc"
    if "targetContentVersion" in daten:
        return "patch"
    herkunft = daten.get("originContentVersion")
    inhalt = daten.get("contentVersion")
    if isinstance(herkunft, str) and isinstance(inhalt, str) and herkunft != inhalt:
        return "patch"
    return "base"


# ---------------------------------------------------------------------------
# Einzelpruefungen
# ---------------------------------------------------------------------------
def _ids_pruefen(befund: Befund, daten: dict, pfad: str) -> None:
    title_id = daten.get("titleId")
    content_id = daten.get("contentId")

    if isinstance(title_id, str):
        if not RE_TITLE_ID.match(title_id):
            befund.fehler_melden(
                befund.satz("ids_fehler_1", title_id=title_id)
            )
        elif not title_id.startswith(("PPSA", "PPSF")):
            befund.hinweis(
                befund.satz("ids_hinweis_1", wert=title_id[:4])
            )

    if isinstance(content_id, str):
        if len(content_id) != 36:
            befund.fehler_melden(
                befund.satz("ids_fehler_2", anzahl=len(content_id))
            )
        if not RE_CONTENT_ID.match(content_id):
            befund.fehler_melden(
                befund.satz("ids_fehler_3", content_id=content_id)
            )
        elif isinstance(title_id, str):
            eingebettet = content_id[7:16]
            if eingebettet != title_id:
                befund.fehler_melden(
                    befund.satz("ids_fehler_4", eingebettet=eingebettet, title_id=title_id)
                )
            kennung = content_id[20:]
            if kennung != kennung.upper():
                befund.warnen(
                    befund.satz("ids_warnung_1", kennung=kennung)
                )

    # Ordnername gegen titleId halten: Loader suchen die Installation dort.
    if isinstance(title_id, str) and pfad:
        sce_sys = os.path.dirname(os.path.abspath(pfad))
        spielordner = os.path.basename(os.path.dirname(sce_sys))
        if spielordner:
            normalisiert = spielordner[:-4] if spielordner.endswith("-app") else spielordner
            if RE_TITLE_ID.match(normalisiert) and normalisiert != title_id:
                # Eine Warnung, kein Fehler: In der Datei selbst ist nichts
                # falsch, und keine Reparatur der param.json kann einen
                # Ordnernamen aendern. Als Fehler stiess der Befund bis
                # v1.9.24 die Reparaturkette an - die Nachpruefung scheiterte
                # am selben Namen, und am Ende wurde angeboten, die komplette
                # param.json (Sprachbloecke, Altersfreigabe, Attribute) durch
                # ein Geruest zu ersetzen. In einem Abbild spielt der Name des
                # Dump-Ordners ohnehin keine Rolle.
                befund.warnen(
                    befund.satz("ids_warnung_2", spielordner=spielordner, title_id=title_id)
                )
            elif not RE_TITLE_ID.match(normalisiert):
                befund.hinweis(
                    befund.satz("ids_hinweis_2", spielordner=spielordner, title_id=title_id)
                )


def _versionen_pruefen(befund: Befund, daten: dict, art: str) -> None:
    for name, muster, form in (
        ("contentVersion", RE_VERSION_LANG, "01.000.000"),
        ("originContentVersion", RE_VERSION_LANG, "01.000.000"),
        ("targetContentVersion", RE_VERSION_LANG, "01.000.000"),
        ("masterVersion", RE_VERSION_KURZ, "01.00"),
    ):
        if name not in daten:
            continue
        wert = daten[name]
        if isinstance(wert, (int, float)) and not isinstance(wert, bool):
            befund.fehler_melden(
                befund.satz("versionen_fehler_1", name=name, wert=wert, form=form)
            )
            continue
        if not isinstance(wert, str):
            befund.fehler_melden(
                befund.satz("versionen_fehler_2", name=name, typ=_typname(type(wert), befund.texte))
            )
            continue
        if not muster.match(wert):
            befund.fehler_melden(befund.satz("versionen_fehler_3", name=name, wert=wert, form=form))

    inhalt = _versionstupel(daten.get("contentVersion"))
    herkunft = _versionstupel(daten.get("originContentVersion"))
    ziel = _versionstupel(daten.get("targetContentVersion"))

    if art == "patch":
        if herkunft and inhalt and herkunft > inhalt:
            befund.fehler_melden(
                befund.satz("versionen_fehler_4", originContentVersion=daten['originContentVersion'], contentVersion=daten['contentVersion'])
            )
        # Gemessen am 22.10.2026 an 35 Dumps: Alle 26 mit targetContentVersion haben sie UNTER contentVersion (die Version, auf
        # die der Patch aufsetzt) - das ist der Normalfall eines gepatchten Spiels. Bis dahin meldete die Pruefung genau
        # das als Warnung. Auffaellig ist nur das Gegenteil, das in echten Dumps nie vorkommt.
        if ziel and inhalt and ziel > inhalt:
            befund.warnen(
                befund.satz("versionen_warnung_1", targetContentVersion=daten['targetContentVersion'], contentVersion=daten['contentVersion'])
            )
    elif art == "base" and herkunft and inhalt and herkunft != inhalt:
        befund.warnen(
            befund.satz("versionen_warnung_2")
        )


def _wertelisten_pruefen(befund: Befund, daten: dict, paketbau: bool = False) -> None:
    kategorie = daten.get("applicationCategoryType")
    if isinstance(kategorie, int) and not isinstance(kategorie, bool):
        if kategorie not in APP_KATEGORIEN:
            befund.warnen(
                befund.satz("wertelisten_warnung_1", kategorie=kategorie)
            )

    drm = daten.get("applicationDrmType")
    if isinstance(drm, str) and drm not in DRM_TYPEN:
        ersatz = DRM_VERWECHSLUNGEN.get(drm.lower())
        if ersatz and drm.lower() in DRM_AUS_ECHTEN_DUMPS and not paketbau:
            befund.hinweis(befund.satz("wertelisten_hinweis_2", drm=drm))
        elif ersatz:
            befund.fehler_melden(
                befund.satz("wertelisten_fehler_1", drm=drm, ersatz=ersatz)
            )
        else:
            befund.fehler_melden(
                befund.satz("wertelisten_fehler_2", drm=drm, wert=', '.join(sorted(DRM_TYPEN)))
            )

    abzeichen = daten.get("contentBadgeType")
    if isinstance(abzeichen, int) and not isinstance(abzeichen, bool):
        if abzeichen not in CONTENT_BADGE_TYPEN:
            befund.warnen(befund.satz("wertelisten_warnung_2", abzeichen=abzeichen))

    for name, bekannt in (
        ("attribute", BEKANNTE_ATTRIBUTE),
        ("attribute2", BEKANNTE_ATTRIBUTE2),
        ("attribute3", BEKANNTE_ATTRIBUTE3),
    ):
        wert = daten.get(name)
        if isinstance(wert, int) and not isinstance(wert, bool) and wert not in bekannt:
            befund.hinweis(
                befund.satz("wertelisten_hinweis_1", name=name, wert=wert)
            )


def _sprachen_pruefen(befund: Befund, daten: dict) -> None:
    lokal = daten.get("localizedParameters")
    if not isinstance(lokal, dict):
        return

    standard = lokal.get("defaultLanguage")
    if standard is None:
        befund.fehler_melden(befund.satz("sprachen_fehler_1"))
    elif not isinstance(standard, str):
        befund.fehler_melden(
            befund.satz("sprachen_fehler_2")
        )
    else:
        if standard not in SPRACHEN:
            befund.warnen(befund.satz("sprachen_warnung_1", standard=standard))
        if standard not in lokal:
            befund.fehler_melden(
                befund.satz("sprachen_fehler_3", standard=standard)
            )

    bloecke = 0
    for name, wert in lokal.items():
        if name == "defaultLanguage":
            continue
        bloecke += 1
        if name not in SPRACHEN:
            befund.warnen(befund.satz("sprachen_warnung_2", name=name))
        if not isinstance(wert, dict):
            befund.fehler_melden(befund.satz("sprachen_fehler_4", name=name))
            continue
        titel = wert.get("titleName")
        if not isinstance(titel, str) or not titel.strip():
            befund.fehler_melden(
                befund.satz("sprachen_fehler_5", name=name)
            )

    if bloecke == 0:
        befund.fehler_melden(befund.satz("sprachen_fehler_6"))


def _altersfreigaben_pruefen(befund: Befund, daten: dict) -> None:
    alter = daten.get("ageLevel")
    if not isinstance(alter, dict):
        return
    if "default" not in alter:
        befund.fehler_melden(befund.satz("altersfreigaben_fehler_1"))
    bekannte_laender = frozenset(LAENDER)
    for name, wert in alter.items():
        if name != "default" and name not in bekannte_laender:
            befund.warnen(befund.satz("altersfreigaben_warnung_1", name=name))
        if not isinstance(wert, int) or isinstance(wert, bool):
            befund.fehler_melden(befund.satz("altersfreigaben_fehler_2", name=name, wert=wert))
        elif not 0 <= wert <= 21:
            befund.warnen(befund.satz("altersfreigaben_warnung_2", name=name, wert=wert))


def _absichten_pruefen(befund: Befund, daten: dict, art: str) -> None:
    absicht = daten.get("gameIntent")
    if absicht is None:
        if art in ("base", "disc") and daten.get("applicationCategoryType") == 0:
            # Nur ein Hinweis: 10 von 39 gemessenen Dumps (22.10.2026) haben kein gameIntent, darunter lauffaehige
            # Handelsspiele (Mafia The Old Country, Mortal Kombat Legacy Kollection, Tetris Forever). Ein erfundener
            # Eintrag wuerde die Aktivitaeten des Spiels veraendern - repariert wird hier nichts.
            befund.hinweis(
                befund.satz("absichten_hinweis_1")
            )
        return
    if not isinstance(absicht, dict):
        befund.fehler_melden(befund.satz("absichten_fehler_1"))
        return
    eintraege = absicht.get("permittedIntents")
    if not isinstance(eintraege, list) or not eintraege:
        befund.fehler_melden(befund.satz("absichten_fehler_2"))
        return
    for nummer, eintrag in enumerate(eintraege):
        if not isinstance(eintrag, dict):
            befund.fehler_melden(befund.satz("absichten_fehler_3", nummer=nummer))
            continue
        typ = eintrag.get("intentType")
        if not isinstance(typ, str):
            befund.fehler_melden(befund.satz("absichten_fehler_4", nummer=nummer))
        elif typ not in INTENT_TYPEN:
            befund.warnen(befund.satz("absichten_warnung_2", nummer=nummer, typ=typ))


def _hexfelder_pruefen(befund: Befund, daten: dict, hoechste_firmware: str | None) -> None:
    for name in ("requiredSystemSoftwareVersion", "sdkVersion"):
        if name not in daten:
            continue
        wert = daten[name]
        if not isinstance(wert, str):
            befund.fehler_melden(
                befund.satz("hexfelder_fehler_1", name=name, typ=_typname(type(wert), befund.texte))
            )
            continue
        if not RE_HEX64.match(wert):
            befund.fehler_melden(
                befund.satz("hexfelder_fehler_2", name=name, wert=wert)
            )
            continue
        roh = int(wert, 16)
        beschriftung = "Firmware-Bedarf" if name.startswith("required") else "SDK"
        befund.info[beschriftung] = f"{wert} (FW {firmware_als_text(roh)})"

    if not hoechste_firmware:
        return
    grenze = firmware_aus_text(hoechste_firmware)
    if grenze is None:
        befund.warnen(
            befund.satz("hexfelder_warnung_1", hoechste_firmware=hoechste_firmware)
        )
        return
    verlangt = daten.get("requiredSystemSoftwareVersion")
    if isinstance(verlangt, str) and RE_HEX64.match(verlangt):
        roh = int(verlangt, 16)
        if roh > grenze:
            befund.fehler_melden(
                befund.satz("hexfelder_fehler_3", firmware=firmware_als_text(roh), hoechste_firmware=hoechste_firmware)
            )


def _werkzeugblock_pruefen(befund: Befund, daten: dict) -> None:
    block = daten.get("pubtools")
    if block is None:
        return
    if not isinstance(block, dict):
        befund.fehler_melden(befund.satz("werkzeugblock_fehler_1"))
        return
    datum = block.get("creationDate")
    if isinstance(datum, str) and not RE_DATUM.match(datum):
        befund.warnen(
            befund.satz("werkzeugblock_warnung_1", datum=datum)
        )
    einreichung = block.get("submission")
    if einreichung is not None and not isinstance(einreichung, bool):
        befund.fehler_melden(befund.satz("werkzeugblock_fehler_2"))


def _disc_pruefen(befund: Befund, daten: dict) -> None:
    scheiben = daten.get("disc")
    if not isinstance(scheiben, list):
        befund.fehler_melden(befund.satz("disc_fehler_1"))
        return

    for name in ("discNumber", "discTotal"):
        if name not in daten:
            befund.fehler_melden(befund.satz("disc_fehler_2", name=name))
        elif not isinstance(daten[name], int) or isinstance(daten[name], bool):
            befund.fehler_melden(befund.satz("disc_fehler_3", name=name))

    nummer = daten.get("discNumber")
    gesamt = daten.get("discTotal")
    if isinstance(nummer, int) and isinstance(gesamt, int) and not isinstance(nummer, bool):
        if nummer < 1 or nummer > gesamt:
            befund.fehler_melden(befund.satz("disc_fehler_4", nummer=nummer, gesamt=gesamt))
    if isinstance(gesamt, int) and not isinstance(gesamt, bool) and gesamt != len(scheiben):
        befund.warnen(
            befund.satz("disc_warnung_1", gesamt=gesamt, anzahl=len(scheiben))
        )

    title_id = daten.get("titleId")

    for nummer, eintrag in enumerate(scheiben):
        umfeld = f"disc[{nummer}]."
        if not isinstance(eintrag, dict):
            befund.fehler_melden(befund.satz("disc_fehler_5", nummer=nummer))
            continue

        for name, erwartet in (
            ("contents", list), ("files", list), ("localizedParameters", dict),
            ("masterDataId", str), ("role", str),
        ):
            if name not in eintrag:
                befund.fehler_melden(befund.satz("disc_fehler_6", umfeld=umfeld, name=name))
            else:
                _typ_pruefen(befund, eintrag, name, erwartet, umfeld)

        kennung = eintrag.get("masterDataId")
        if isinstance(kennung, str) and isinstance(title_id, str) and kennung != title_id:
            befund.hinweis(
                befund.satz("disc_hinweis_1", umfeld=umfeld, kennung=kennung, title_id=title_id)
            )

        rolle = eintrag.get("role")
        if isinstance(rolle, str) and rolle != "Play Disc":
            befund.hinweis(befund.satz("disc_hinweis_2", umfeld=umfeld, rolle=rolle))

        for lfd, inhalt in enumerate(eintrag.get("contents") or []):
            umfeld2 = f"{umfeld}contents[{lfd}]."
            if not isinstance(inhalt, dict):
                befund.fehler_melden(befund.satz("disc_fehler_7", umfeld=umfeld, lfd=lfd))
                continue
            kennung = inhalt.get("contentId")
            if not isinstance(kennung, str):
                befund.fehler_melden(befund.satz("disc_fehler_8", umfeld2=umfeld2))
            elif len(kennung) != 36:
                befund.fehler_melden(befund.satz("disc_fehler_9", umfeld2=umfeld2, anzahl=len(kennung)))
            typ = inhalt.get("contentType")
            if not isinstance(typ, str):
                befund.fehler_melden(befund.satz("disc_fehler_10", umfeld2=umfeld2))
            elif typ not in DISC_INHALTSTYPEN:
                befund.warnen(befund.satz("disc_warnung_2", umfeld2=umfeld2, typ=typ))

        dateien = eintrag.get("files")
        if isinstance(dateien, list) and not dateien:
            befund.warnen(befund.satz("disc_warnung_3", umfeld=umfeld))
        for lfd, datei in enumerate(dateien or []):
            umfeld2 = f"{umfeld}files[{lfd}]."
            if not isinstance(datei, dict):
                befund.fehler_melden(befund.satz("disc_fehler_11", umfeld=umfeld, lfd=lfd))
                continue
            if not isinstance(datei.get("fileName"), str):
                befund.fehler_melden(befund.satz("disc_fehler_12", umfeld2=umfeld2))
            pruefwerte = datei.get("digests")
            if pruefwerte is None:
                befund.fehler_melden(befund.satz("disc_fehler_13", umfeld2=umfeld2))
            elif isinstance(pruefwerte, str):
                if not re.fullmatch(r"[0-9A-Fa-f]+", pruefwerte):
                    befund.warnen(befund.satz("disc_warnung_4", umfeld2=umfeld2))
            elif isinstance(pruefwerte, list):
                if any(not isinstance(einzel, str) for einzel in pruefwerte):
                    befund.fehler_melden(befund.satz("disc_fehler_14", umfeld2=umfeld2))
            else:
                befund.fehler_melden(befund.satz("disc_fehler_15", umfeld2=umfeld2))

        lokal = eintrag.get("localizedParameters")
        if isinstance(lokal, dict):
            standard = lokal.get("defaultLanguage")
            if not isinstance(standard, str):
                befund.fehler_melden(befund.satz("disc_fehler_16", umfeld=umfeld))
            elif standard not in lokal:
                befund.fehler_melden(
                    befund.satz("disc_fehler_17", umfeld=umfeld, standard=standard)
                )


def _nachbarn_pruefen(befund: Befund, pfad: str) -> None:
    """Dateien neben der param.json, die zum selben Bild gehoeren."""
    sce_sys = os.path.dirname(os.path.abspath(pfad))
    if not os.path.isfile(os.path.join(sce_sys, "icon0.png")):
        befund.warnen(
            befund.satz("nachbarn_warnung_1")
        )
    if not os.path.isfile(os.path.join(os.path.dirname(sce_sys), "eboot.bin")):
        befund.hinweis(befund.satz("nachbarn_hinweis_1"))


# ---------------------------------------------------------------------------
# Laden
# ---------------------------------------------------------------------------
def laden(pfad: str, befund: Befund) -> dict | None:
    """Liest die Datei streng und traegt jeden Lesefehler in ``befund`` ein.

    Streng heisst: Ein UTF-8-BOM ist ein Fehler, kein Schoenheitsfehler. Genau
    daran scheitert die Konsole mit "invalid param.json", waehrend jeder
    Texteditor die Datei anstandslos anzeigt.
    """
    try:
        with open(pfad, "rb") as datei:
            roh = datei.read()
    except FileNotFoundError:
        befund.fehlt = True
        befund.unlesbar = True
        befund.fehler_melden(befund.satz("laden_fehler_1"))
        return None
    except OSError as exc:
        befund.unlesbar = True
        befund.fehler_melden(befund.satz("laden_fehler_2", exc=exc))
        return None

    if roh.startswith(b"\xef\xbb\xbf"):
        befund.fehler_melden(
            befund.satz("laden_fehler_3")
        )
        roh = roh[3:]
    if roh.startswith((b"\xff\xfe", b"\xfe\xff")):
        befund.unlesbar = True
        befund.fehler_melden(befund.satz("laden_fehler_4"))
        return None

    try:
        text = roh.decode("utf-8")
    except UnicodeDecodeError as exc:
        befund.unlesbar = True
        befund.fehler_melden(befund.satz("laden_fehler_5", exc=exc))
        return None

    try:
        daten = json.loads(text, object_pairs_hook=OrderedDict)
    except json.JSONDecodeError as exc:
        befund.unlesbar = True
        befund.fehler_melden(
            befund.satz("laden_fehler_6", lineno=exc.lineno, colno=exc.colno, msg=exc.msg)
        )
        zeilen = text.splitlines()
        if 0 < exc.lineno <= len(zeilen):
            befund.fehler_melden(befund.satz("laden_fehler_7", wert=zeilen[exc.lineno - 1].strip()))
        if re.search(r",\s*[}\]]", text):
            befund.fehler_melden(befund.satz("laden_fehler_8"))
        return None
    except (ValueError, RecursionError) as exc:
        # Kein Syntaxfehler, aber fuer den JSON-Leser nicht verarbeitbar: eine Zahl mit mehr Stellen, als Python einliest
        # (ValueError), oder eine Schachtelung, die den Stapel sprengt (RecursionError). Bis zum 01.12.2026 kamen beide
        # als Ausnahme heraus statt als Befund - Aufgabe 8 meldete dann einen Programmfehler (Gesamtpruefung, R3-3).
        befund.unlesbar = True
        befund.fehler_melden(befund.satz("laden_fehler_2", exc="%s: %s" % (type(exc).__name__, str(exc)[:120])))
        return None

    if not isinstance(daten, dict):
        befund.unlesbar = True
        befund.fehler_melden(befund.satz("laden_fehler_9"))
        return None
    return daten


# ---------------------------------------------------------------------------
# Oeffentliche Pruefung
# ---------------------------------------------------------------------------
def pruefe_datei(pfad: str, hoechste_firmware: str | None = None,
                 nachbarn_pruefen: bool = True,
                 texte: "dict[str, str] | None" = None,
                 paketbau: bool = False) -> Befund:
    """Prueft eine ``param.json`` auf dem Datentraeger.

    Args:
        pfad: Vollstaendiger Pfad zur ``param.json``.
        hoechste_firmware: Firmware der Zielkonsole als ``"5.50"``. Ist sie
            angegeben, wird ``requiredSystemSoftwareVersion`` dagegen gehalten.
        nachbarn_pruefen: Auch ``icon0.png`` und ``eboot.bin`` ansehen.
        texte: Uebersetzte Vorlagen (:data:`MELDUNGEN`) fuer die Befunde.
        paketbau: ``True`` vor dem Bau eines PKG: Dort gilt ``applicationDrmType`` streng (nur ``standard``/``free``).

    Returns:
        Befund mit Fehlern, Warnungen, Hinweisen und Eckdaten.
    """
    befund = Befund(pfad, texte=texte)
    daten = laden(pfad, befund)
    if daten is None:
        return befund
    _inhalt_pruefen(befund, daten, pfad, hoechste_firmware, paketbau)
    if nachbarn_pruefen:
        _nachbarn_pruefen(befund, pfad)
    return befund


def pruefe_daten(daten: dict, pfad: str = "",
                 hoechste_firmware: str | None = None,
                 texte: "dict[str, str] | None" = None,
                 paketbau: bool = False) -> Befund:
    """Prueft ein bereits geladenes Dokument.

    Fuer Quellen, die keine Datei sind - etwa eine ``param.json`` aus einem
    ``.ffpfsc``, die ueber die mkpfs-Schnittstelle gelesen wurde.
    """
    befund = Befund(pfad, texte=texte)
    _inhalt_pruefen(befund, daten, pfad, hoechste_firmware, paketbau)
    return befund


#: Grenzen des Loaders (ShadowMount+ 1.7beta12, ``include/sm_limits.h``, gelesen am 01.12.2026): Eine Kenndatei wird nur
#: gelesen, wenn sie nicht leer und hoechstens so gross ist (``MAX_PARAM_JSON_SIZE``, gilt fuer ``param.json`` wie fuer
#: ``param.sfo``); Title-ID und Titel muessen samt Abschluss in diese Puffer passen (``MAX_TITLE_ID``, ``MAX_TITLE_NAME``).
LOADER_MAX_KENNDATEI = 1024 * 1024
LOADER_MAX_TITLE_ID = 32
LOADER_MAX_TITLE_NAME = 256

#: Eine Title-ID, wie der Loader sie verlangt: genau vier Grossbuchstaben A-Z und fuenf Ziffern 0-9, nichts davor oder
#: danach. Ohne ``$`` (das in Python auch vor einem Zeilenende am Schluss passt) und ohne ``\d`` (das auch andere Ziffern
#: als 0-9 annimmt) - ``'CUSA17678\n'`` galt sonst als gueltig (Gesamtpruefung, A3). Seit Runde 8 (03.12.2026) ist :data:`RE_TITLE_ID` ebenso streng.
_RE_LOADER_TITLE_ID = re.compile(r"[A-Z]{4}[0-9]{5}")

#: Was die ``param.json`` eines PS4-Spiels in Ordnung bringt (``Befund.json_abhilfe``, :func:`ps4_param_json_richten`).
ABHILFE_ANLEGEN = "anlegen"
ABHILFE_ERGAENZEN = "ergaenzen"
ABHILFE_ERSETZEN = "ersetzen"

#: Warum :func:`sfo_wie_der_loader` eine ``param.sfo`` abweist - die Kennungen der Saetze ``ps4_sfo_<grund>``.
SFO_KEIN_SFO = "kein_sfo"
SFO_TABELLE = "tabelle"
SFO_OHNE_TITLE_ID = "ohne_title_id"
SFO_TITLE_ID_FORM = "title_id_form"


def title_id_vom_loader_angenommen(title_id: object) -> bool:
    """Nimmt der Loader diese Title-ID an? Vier Grossbuchstaben, fuenf Ziffern, nicht ``NPXS`` (Systemanwendungen).

    So prueft es ShadowMount+ (1.7beta12, ``sm_gameinfo.c``: ``is_supported_game_title_id``) fuer ``param.json`` und
    ``param.sfo`` gleichermassen.
    """
    return (isinstance(title_id, str) and _RE_LOADER_TITLE_ID.fullmatch(title_id) is not None
            and not title_id.startswith("NPXS"))


def sfo_wie_der_loader(roh: bytes) -> "tuple[str, str, str]":
    """Liest ``TITLE_ID`` und ``TITLE`` einer ``param.sfo`` so, wie der Loader es tut: ``(grund, title_id, titel)``.

    Nachbau von ``parse_game_sfo`` (ShadowMount+ 1.7beta12, ``sm_gameinfo.c``), Schritt fuer Schritt - nicht der
    nachsichtige Leser der Anzeige (``ampr_assetpakete.title_id_aus_sfo_bytes``), der die erste ``TITLE_ID`` nimmt und
    weder das Format des Eintrags noch die Grenzen der Tabelle prueft (Gesamtpruefung, A4). Der Loader

    * verlangt die Kennung ``\\0PSF`` und eine Tabelle, die in die Datei passt - faellt **irgendein** Eintrag aus der
      Datei, weist er die ganze Datei ab;
    * uebergeht Eintraege, deren Format nicht Text ist (``0x0004``, ``0x0204``);
    * weist eine leere ``TITLE_ID`` ab und eine, die im Format ``0x0204`` ihren Abschluss (ein Nullbyte) nicht innerhalb
      der Laenge hat oder nicht in den Puffer passt;
    * nimmt bei mehreren Eintraegen den **letzten**.

    Returns:
        ``grund`` ist leer, wenn der Loader die Datei annimmt, sonst eine der Kennungen ``SFO_*``. ``title_id`` und
        ``titel`` tragen, was gelesen wurde (auch bei ``SFO_TITLE_ID_FORM``, fuer die Meldung).
    """
    groesse = len(roh)
    if groesse < 20 or roh[:4] != b"\x00PSF":
        return SFO_KEIN_SFO, "", ""

    def u32(stelle: int) -> int:
        return int.from_bytes(roh[stelle:stelle + 4], "little")

    schluessel, werte, anzahl = u32(8), u32(12), u32(16)
    if (anzahl > (groesse - 20) // 16 or schluessel < 20 + anzahl * 16
            or schluessel >= werte or werte >= groesse):
        return SFO_TABELLE, "", ""

    title_id = b""
    titel = b""
    for nummer in range(anzahl):
        eintrag = 20 + nummer * 16
        name_ab = int.from_bytes(roh[eintrag:eintrag + 2], "little")
        format_niedrig, format_hoch = roh[eintrag + 2], roh[eintrag + 3]
        laenge, platz, wert_ab = u32(eintrag + 4), u32(eintrag + 8), u32(eintrag + 12)
        if (name_ab >= werte - schluessel or wert_ab > groesse - werte
                or laenge > platz or platz > groesse - werte - wert_ab):
            return SFO_TABELLE, "", ""
        if format_hoch not in (0, 2) or format_niedrig != 4:
            continue
        name = roh[schluessel + name_ab:werte]
        if name.startswith(b"TITLE_ID\x00"):
            ist_kennung, puffer = True, LOADER_MAX_TITLE_ID
        elif name.startswith(b"TITLE\x00"):
            ist_kennung, puffer = False, LOADER_MAX_TITLE_NAME
        else:
            continue
        # Nur so weit suchen, wie in den Puffer passt - auch bei uebergrossen Feldern.
        text = roh[werte + wert_ab:werte + wert_ab + min(laenge, puffer)]
        ende = text.find(b"\x00")
        if (ende < 0 and (format_hoch == 2 or laenge >= puffer)) or laenge == 0:
            if ist_kennung:
                return SFO_OHNE_TITLE_ID, "", ""
            continue
        gelesen = roh[werte + wert_ab:werte + wert_ab + (ende if ende >= 0 else laenge)]
        if ist_kennung:
            title_id = gelesen
        else:
            titel = gelesen
    kennung = title_id.decode("utf-8", "replace")
    name_text = titel.decode("utf-8", "replace")
    if not title_id:
        return SFO_OHNE_TITLE_ID, "", name_text
    # An den Bytes pruefen, nicht am dekodierten Text: Der Loader vergleicht Bytes.
    if re.fullmatch(rb"[A-Z]{4}[0-9]{5}", title_id) is None or title_id.startswith(b"NPXS"):
        return SFO_TITLE_ID_FORM, kennung, name_text
    return "", kennung, name_text


def _json_text_wie_der_loader(daten: dict, schluessel: str, puffer: int) -> "str | None":
    """Ein Textfeld der ``param.json``, wie ``extract_json_string`` es liest - oder ``None``.

    Der Loader nimmt den Wert nur, wenn er eine Zeichenkette ist, nicht leer, kein Nullbyte traegt und (in UTF-8) samt
    Abschluss in den Puffer passt. Sonst gilt das Feld als nicht vorhanden - bei ``titleId`` greift dann ``title_id``.
    """
    wert = daten.get(schluessel)
    if not isinstance(wert, str) or "\x00" in wert:
        return None
    laenge = len(wert.encode("utf-8", "surrogatepass"))
    if laenge == 0 or laenge >= puffer:
        return None
    return wert


class _Gezeigt(str):
    """Ein fertiger Text fuer eine Vorlage mit ``!r``: ``repr`` gibt ihn unveraendert zurueck, ohne Anfuehrungszeichen.

    So steht ein JSON-Objekt als ``{…}`` in der Meldung und laesst sich von einer Zeichenkette ``'{…}'`` unterscheiden.
    """

    def __repr__(self) -> str:
        return str.__str__(self)


def _gekuerzt(wert: object, hoechstens: int = 64) -> object:
    """Ein Wert fuer die Meldung - lang gekuerzt, Objekt und Liste nur angedeutet.

    Eine ``titleId`` kann bis knapp 1 MiB lang sein, und der Befund steht im Protokoll und in der Rueckfrage
    (Gesamtpruefung 01.12.2026, A-R2-3). Gekuerzt wird jeder Typ, auch eine Zahl mit tausenden Stellen (R3-1). Ein Objekt
    oder eine Liste erscheint als ``{…}`` bzw. ``[…]`` - bis dahin stand dort der Name des Python-Typs in
    Anfuehrungszeichen, wortgleich mit einer ``titleId``, die wirklich so heisst (R3-2).
    """
    if isinstance(wert, str):
        # An der Darstellung messen, nicht an der Zahl der Zeichen: ``!r`` schreibt ein nicht druckbares Zeichen mit bis
        # zu zehn Zeichen aus - 64 davon ergaben eine Meldung von fast 800 Zeichen (B4-2). Das oeffnende
        # Anfuehrungszeichen bleibt stehen, so ist auch eine gekuerzte Zeichenkette als solche zu erkennen.
        text = repr(wert)
        return _Gezeigt(text[:hoechstens + 1] + "…") if len(text) > hoechstens + 2 else wert
    if isinstance(wert, dict):
        return _Gezeigt("{…}")
    if isinstance(wert, (list, tuple)):
        return _Gezeigt("[…]")
    text = repr(wert)
    return _Gezeigt(text[:hoechstens] + "…") if len(text) > hoechstens else wert


def _kenndatei_groesse(pfad: str) -> "int | None":
    """Die Groesse der Datei - oder ``None``, wenn sie sich nicht erfragen laesst."""
    try:
        return os.path.getsize(pfad)
    except OSError:
        return None


def pruefe_ps4(spielordner: str, texte: "dict[str, str] | None" = None) -> Befund:
    """Prueft die Kenndateien eines **PS4**-Spiels: ``sce_sys/param.sfo`` und die ``param.json``, die es zum Starten braucht.

    Ein PS4-Spiel traegt seine Angaben in der ``param.sfo``; die ``param.json`` ist das Format der PS5. Bis zum 01.12.2026
    bot das Programm fuer ein PS4-Spiel ohne ``param.json`` an, eine **PS5**-``param.json`` anzulegen (mit Platzhalter fuer
    die Content-ID und ``applicationCategoryType``) - das war die falsche Datei. Am 01.12.2026 mittags galt hier dann kurz
    "ein PS4-Spiel braucht keine ``param.json``", weil ShadowMount+ es seit 1.7beta8 an der ``param.sfo`` erkennt (an den
    Freigaben nachgezaehlt: 1.7beta7 nennt ``param.sfo`` in ``sm_gameinfo.c`` nicht, 1.7beta8 schon). Das stimmt fuer das
    **Erkennen**, nicht fuer den **Start**:

    **An der Konsole gemessen (01.12.2026, FW 12.00, ShadowMount+ 1.7beta12, CUSA46987, je frisch angemeldet):**

    * Abbild nur mit ``param.sfo``: erkannt und installiert; beim Start meldet das System
      ``PS::sceNpTrophyVshPromote() error ret = [80551618]`` -> ``trophyInstall()`` -> ``prepareBigMiniAppLaunch()`` ->
      ``launchApp: 0x80551618`` - kein Spielprozess (zweimal, Kernel-Protokoll).
    * Dasselbe Abbild mit ``param.json`` (Title-ID und Titel aus der ``param.sfo``, sonst bytegleich): ``EXEC
      /app0/eboot.bin ... abi=ps4``, ``libSceSaveData init`` - das Spiel laeuft. (Die Trophaeenmeldung kommt dann zur
      Laufzeit und ist nicht toedlich.)

    Ohne ``param.json`` meldet ShadowMount+ den Titel aus ``/user/app/<ID>/sce_sys`` als reinen PS4-Titel an, und das
    System geht beim Start den PS4-Weg der Trophaeeninstallation, der fuer ein Abbild scheitert. Darum gilt: **Die
    ``param.json`` fehlt = Fehler** (``json_fehlt``), und das Programm legt sie an - nicht als PS5-Datei, sondern im
    Zuschnitt von PS4 FFPFSC aus der ``param.sfo`` (:func:`ps4_param_json_ergaenzt`). Nicht gemessen ist ein PS4-Titel
    ohne Trophaeendaten.

    Was der Loader tut (ShadowMount+ 1.7beta12, ``sm_gameinfo.c`` und ``include/sm_limits.h``, gelesen am 01.12.2026):

    * ``resolve_game_param`` nimmt ``sce_sys/param.json``, **sonst** ``sce_sys/param.sfo`` - jeweils nur eine regulaere
      Datei, die nicht leer und hoechstens 1 MiB gross ist. Ein PS4-Spiel nur mit ``param.sfo`` wird also erkannt
      (``parse_game_sfo``, hier :func:`sfo_wie_der_loader`).
    * Liegt eine ``param.json`` daneben, gilt **nur sie**: Sie muss strenges JSON sein (kein BOM), ein Objekt, mit einer
      ``titleId`` (ersatzweise ``title_id``), die auf das Muster passt. Scheitert das, ist das Spiel "missing/invalid" -
      einen Rueckfall auf die ``param.sfo`` gibt es dann nicht.
    * Fuer ``CUSA``-Titel kopiert ``update_trophy_metadata`` die ``param.sfo`` in die Systemablage, nicht die ``param.json``.

    Deshalb gilt hier: Die ``param.sfo`` muss der Loader annehmen - auch dann, wenn eine brauchbare ``param.json`` daneben
    liegt und er selbst die ``param.sfo`` gar nicht laese (strenger als der Loader, aber die Konsole braucht die
    ``param.sfo`` eines PS4-Spiels). Die ``param.json`` daneben muss da sein, der Loader muss sie annehmen, und sie muss
    dieselbe Title-ID nennen - sonst startet das Spiel nicht, der Loader erkennt es nicht oder meldet es unter einer
    anderen Kennung an, als die ``param.sfo`` sagt. Die PS5-Pflichtfelder (:data:`HARTE_PFLICHTFELDER`) gelten fuer sie
    **nicht**: Der Loader liest daraus nur Kennung und Titel.

    **Nicht nachgebildet** sind drei Feinheiten des JSON-Lesers im Loader (json-c), die fuer echte Dateien ohne Belang
    sind: die Grenze von 32 Schachtelungsebenen; Seitenvorschub und Vertikaltabulator nach dem Objekt (der Loader
    uebergeht sie, :func:`laden` meldet sie als Fehler); ``NaN``/``Infinity`` als Werte.

    Args:
        spielordner: Der Ordner mit ``sce_sys``.
        texte: Uebersetzte Vorlagen (:data:`MELDUNGEN`).

    Returns:
        Befund mit ``art == "ps4"``; ``sfo_fehlerhaft``, ``json_fehlt`` und ``json_stoert`` sagen, woran es liegt, und
        ``json_abhilfe``, was die ``param.json`` in Ordnung bringt (:func:`ps4_param_json_richten`).
    """
    sce_sys = os.path.join(str(spielordner or ""), "sce_sys")
    sfo_pfad = os.path.join(sce_sys, "param.sfo")
    befund = Befund(sfo_pfad, texte=texte)
    befund.art = "ps4"
    befund.info["Art"] = "PS4"
    sfo_id = ""
    roh = b""
    try:
        with open(sfo_pfad, "rb") as datei:
            roh = datei.read(LOADER_MAX_KENNDATEI + 1)
    except FileNotFoundError:
        befund.sfo_fehlerhaft = True
        befund.fehler_melden(befund.satz("ps4_sfo_fehlt"))
    except OSError as exc:
        befund.sfo_fehlerhaft = True
        befund.fehler_melden(befund.satz("ps4_sfo_unlesbar", exc=exc))
    else:
        if not roh or len(roh) > LOADER_MAX_KENNDATEI:
            befund.sfo_fehlerhaft = True
            groesse = _kenndatei_groesse(sfo_pfad)
            befund.fehler_melden(befund.satz(
                "ps4_groesse", datei="sce_sys/param.sfo", groesse=len(roh) if groesse is None else groesse))
        else:
            grund, sfo_id, titel = sfo_wie_der_loader(roh)
            if grund:
                befund.sfo_fehlerhaft = True
                befund.fehler_melden(befund.satz("ps4_sfo_" + grund, title_id=_gekuerzt(sfo_id)))
                sfo_id = ""
            elif titel:
                befund.info["Titel"] = titel
    befund.info["titleId"] = sfo_id or "-"

    # Die param.json daneben - nur eine regulaere Datei zaehlt (resolve_game_param: S_ISREG). Abhilfe gibt es nur, wenn
    # die param.sfo traegt: Aus ihr kommen Kennung und Titel.
    json_pfad = os.path.join(sce_sys, "param.json")
    if not os.path.isfile(json_pfad):
        # Erkannt wuerde das Spiel an der param.sfo - gestartet wird es ohne param.json nicht (siehe oben, gemessen).
        befund.json_fehlt = True
        # Anlegen geht nur, wo kein anderer Eintrag den Namen belegt: Unter ``param.json`` ein Ordner (oder ein Verweis
        # ins Leere) zaehlt fuer den Loader zwar als fehlend (``S_ISREG``), laesst sich aber nicht ueberschreiben - dort
        # bleibt es beim Befund (Gegenpruefung 01.12.2026, A-2).
        befund.json_abhilfe = ABHILFE_ANLEGEN if sfo_id and not os.path.lexists(json_pfad) else ""
        befund.fehler_melden(befund.satz("ps4_json_fehlt"))
        return befund
    groesse = _kenndatei_groesse(json_pfad)
    if groesse is not None and (groesse == 0 or groesse > LOADER_MAX_KENNDATEI):
        befund.json_stoert = True
        befund.json_abhilfe = ABHILFE_ERSETZEN if sfo_id else ""
        befund.fehler_melden(befund.satz("ps4_groesse", datei="sce_sys/param.json", groesse=groesse))
        return befund
    neben = Befund(json_pfad, texte=texte)
    daten = laden(json_pfad, neben)
    if daten is None or neben.fehler:
        # Auch ein BOM allein: ``laden`` liest dann weiter, der Loader (strenges JSON) nicht.
        befund.json_stoert = True
        befund.json_abhilfe = ABHILFE_ERSETZEN if sfo_id else ""
        befund.fehler_melden(befund.satz(
            "ps4_json_unlesbar", grund=(neben.fehler[0] if neben.fehler else befund.satz("grund_unbekannt"))))
        return befund
    # Wie im Loader: titleId, wenn extract_json_string es annimmt - sonst title_id. Nimmt er titleId an, gilt es auch
    # dann, wenn es keine gueltige Kennung ist (kein zweiter Versuch mit title_id).
    json_id = _json_text_wie_der_loader(daten, "titleId", LOADER_MAX_TITLE_ID)
    if json_id is None:
        json_id = _json_text_wie_der_loader(daten, "title_id", LOADER_MAX_TITLE_ID)
    if not title_id_vom_loader_angenommen(json_id):
        # Lesbar, nur ohne brauchbare Kennung: Das laesst sich ergaenzen, alle uebrigen Angaben bleiben - wenn es
        # wirklich geht. ``laden`` nimmt mehr an, als sich als strenges JSON wieder schreiben laesst (``NaN``), und der
        # Einzug blaeht eine tief geschachtelte Datei ueber die Grenze des Loaders auf; dann hilft nur Ersetzen. Darum
        # wird das Ergaenzen hier probehalber gerechnet (rein und billig) - sonst frage das Programm "ergaenzen?", und
        # auf "Ja" folgte eine Fehlerzeile (Gegenpruefung 01.12.2026, A-1).
        befund.json_stoert = True
        befund.json_abhilfe = ""
        if sfo_id:
            befund.json_abhilfe = ABHILFE_ERGAENZEN
            try:
                ps4_param_json_ergaenzt(_kenndatei_lesen(sce_sys, "param.json"), roh)
            except (OSError, ValueError, RecursionError):
                befund.json_abhilfe = ABHILFE_ERSETZEN
        if "titleId" not in daten and "title_id" not in daten:
            # Der haeufige Fall: die eigene param.json eines neueren PS4-Spiels, die nur ``gameIntent`` traegt.
            befund.fehler_melden(befund.satz("ps4_json_ohne_title_id"))
        else:
            gezeigt = json_id if json_id is not None else daten.get("titleId", daten.get("title_id"))
            befund.fehler_melden(befund.satz(
                "ps4_json_title_id", wert=_Gezeigt("null") if gezeigt is None else _gekuerzt(gezeigt)))
    elif sfo_id and json_id != sfo_id:
        # Eine gueltige, aber andere Kennung: Die Datei gehoert womoeglich zu einem anderen Spiel - dann stimmen auch
        # ihre uebrigen Angaben nicht. Sie wird nicht ueberschrieben, sondern beiseitegelegt und neu angelegt.
        befund.json_stoert = True
        befund.json_abhilfe = ABHILFE_ERSETZEN
        befund.fehler_melden(befund.satz("ps4_json_andere_id", json_id=json_id, sfo_id=sfo_id))
    return befund


#: Die Sprachen der Felder ``TITLE_00`` bis ``TITLE_29`` einer ``param.sfo`` in der Schreibung der ``param.json``
#: (Reihenfolge der Systemsprachen; aus PS4 FFPFSC 0.2.9, ``ps4ffpsc/sfo.py``: ``SFO_TITLE_LOCALES``, GPL-3.0-or-later).
SFO_TITEL_SPRACHEN = (
    "ja-JP", "en-US", "fr-FR", "es-ES", "de-DE", "it-IT", "nl-NL", "pt-PT", "ru-RU", "ko-KR", "zh-Hant", "zh-Hans",
    "fi-FI", "sv-SE", "da-DK", "no-NO", "pl-PL", "pt-BR", "en-GB", "tr-TR", "es-419", "ar-AE", "fr-CA", "cs-CZ",
    "hu-HU", "el-GR", "ro-RO", "th-TH", "vi-VN", "id-ID",
)


def _sfo_eintraege(roh: bytes) -> "Iterator[tuple[str, int, bytes] | None]":
    """Die Eintraege einer ``param.sfo`` der Reihe nach: (Name, Format, Rohwert); ``None`` fuer einen, der nicht in die Datei passt."""
    groesse = len(roh)
    if groesse < 20 or roh[:4] != b"\x00PSF":
        return

    def zahl(stelle: int, breite: int = 4) -> int:
        return int.from_bytes(roh[stelle:stelle + breite], "little")

    schluessel, daten, anzahl = zahl(8), zahl(12), zahl(16)
    if anzahl > (groesse - 20) // 16 or not 20 + anzahl * 16 <= schluessel <= daten <= groesse:
        return
    for nummer in range(anzahl):
        eintrag = 20 + nummer * 16
        name_ab, fmt, laenge, wert_ab = zahl(eintrag, 2), zahl(eintrag + 2, 2), zahl(eintrag + 4), zahl(eintrag + 12)
        name_start, wert_start = schluessel + name_ab, daten + wert_ab
        name_ende = roh.find(b"\x00", name_start, daten)
        if name_start >= daten or name_ende < 0 or wert_start + laenge > groesse:
            yield None
            continue
        yield roh[name_start:name_ende].decode("utf-8", "replace"), fmt, roh[wert_start:wert_start + laenge]


#: Was ein PS4-Paket in seiner ``param.sfo`` tragen muss: Feld, Form, Pflicht, Beispiel. Dieselben Regeln wie ``sfo_check`` in Kraken Mount
#: (``ps4fake.rs``, gelesen am 25.12.2026; von ps4mount uebernommen) - es nimmt ein Paket mit anderen Angaben nicht an.
SFO_PAKETFELDER: "tuple[tuple[str, re.Pattern[str], bool, str], ...]" = (
    ("TITLE_ID", re.compile(r"[A-Z]{4}[0-9]{5}"), True, "CUSA00000"),
    ("CONTENT_ID", re.compile(r"[A-Z]{2}[0-9]{4}-[A-Z]{4}[0-9]{5}_[0-9]{2}-[A-Z0-9]{16}"), True, "UP0000-CUSA00000_00-0000000000000000"),
    ("APP_VER", re.compile(r"[0-9]{2}\.[0-9]{2}"), False, "01.00"),
    ("VERSION", re.compile(r"[0-9]{2}\.[0-9]{2}"), False, "01.00"),
)


def sfo_paketmaengel(roh: bytes) -> "list[tuple[str, str | None, str]]":
    """Die Kennungen und Fassungen, mit denen diese ``param.sfo`` nicht in ein PS4-Paket darf - ``[]``, wenn alles stimmt.

    ps4mount meldet, dass eine ``param.sfo`` mit kaputten Feldern eine Konsole ausgeschaltet hat (dort die Kennungen von Zusatzinhalten;
    die leert Dump Forge seit 0.7.1 selbst). Diese vier uebernimmt Dump Forge ungeprueft: Mit ``APP_VER`` "1.14" oder "abc" baut 0.7.2
    ohne Meldung (gemessen 25.12.2026). Dass eine falsch geschriebene Fassung allein der Konsole schadet, ist nicht belegt: Itemzflow 1.14
    wird mit ``APP_VER`` "1.14" verteilt.

    Returns:
        Je Mangel (Feld, Wert, Beispiel der richtigen Form); Wert ``None``: Das Feld fehlt. Passen Title-ID und Content-ID nicht zusammen,
        steht die Content-ID mit der Form da, die zur Title-ID gehoerte. Eine unlesbare Datei: ``[("", None, "")]``.
    """
    eintraege = list(_sfo_eintraege(roh))
    if not eintraege or None in eintraege:
        return [("", None, "")]
    werte: "dict[str, str]" = {}
    for name, fmt, wert in (e for e in eintraege if e is not None):
        # Der erste gilt, wie bei Kraken Mount; eine Zahl ist hier nie richtig.
        werte.setdefault(name, "#%d" % int.from_bytes(wert[:4], "little") if fmt == 0x0404
                         else wert.split(b"\x00", 1)[0].decode("utf-8", "replace"))
    maengel: "list[tuple[str, str | None, str]]" = []
    for feld, form, pflicht, beispiel in SFO_PAKETFELDER:
        wert_text = werte.get(feld)
        if (wert_text is None and pflicht) or (wert_text is not None and not form.fullmatch(wert_text)):
            maengel.append((feld, wert_text, beispiel))
    if not any(feld in ("TITLE_ID", "CONTENT_ID") for feld, _wert, _beispiel in maengel):
        kennung, inhalt = werte["TITLE_ID"], werte["CONTENT_ID"]
        if inhalt[7:16] != kennung:
            maengel.append(("CONTENT_ID", inhalt, inhalt[:7] + kennung + inhalt[16:]))
    return maengel


def sfo_werte(roh: bytes) -> "dict[str, Any]":
    """Die Text- und Zahlenfelder einer ``param.sfo``: Text als ``str``, Zahlen als ``int`` mit Vorzeichen.

    Fuer :func:`ps4_param_json_ergaenzt`. Gelesen wird wie in PS4 FFPFSC (``parse_sfo_bytes``): Text (``0x0204``) ohne
    das abschliessende Nullbyte, Zahlen (``0x0404``) als 32 Bit mit Vorzeichen; bei doppelten Namen gilt der letzte -
    auch ein binaerer (``0x0004``), der einen frueheren Text desselben Namens verdraengt. Zwei Abweichungen:

    * Dieser Leser wirft nicht - ein Eintrag, der nicht in die Datei passt, fehlt im Ergebnis. Ob der Loader die Datei
      annimmt, entscheidet :func:`sfo_wie_der_loader`, nicht diese Funktion.
    * Ein Text endet am **ersten** Nullbyte. Das Werkzeug nimmt nur das letzte Byte weg und liesse weitere Nullbytes
      im Titel stehen (``"Spiel\\0\\0\\0\\0"``) - einen solchen ``titleName`` weist der Loader ab
      (``extract_json_string``). Echte ``param.sfo`` tragen genau ein abschliessendes Nullbyte; dort gibt es keinen
      Unterschied (Gegenpruefung 01.12.2026, A-3).
    """
    werte: "dict[str, Any]" = {}
    for eintrag in _sfo_eintraege(roh):
        if eintrag is None:
            continue
        name, fmt, wert = eintrag
        if fmt == 0x0204:
            werte[name] = wert.split(b"\x00", 1)[0].decode("utf-8", "replace")
        elif fmt == 0x0404 and len(wert) == 4:
            werte[name] = int.from_bytes(wert, "little", signed=True)
        else:
            # Auch hier gilt der letzte: Ein Eintrag anderer Art (binaer) verdraengt einen frueheren Text desselben
            # Namens - im Werkzeug steht dann kein ``str`` mehr unter dem Namen, und der Titel entfaellt (A-4).
            werte.pop(name, None)
    return werte


def _ps4_titel_waehlen(werte: "dict[str, Any]") -> str:
    """Der Titel fuer ``titleName`` - gewaehlt wie in PS4 FFPFSC (``choose_title``): ``TITLE``, sonst der englische."""
    for name in ("TITLE", "TITLE_01", *("TITLE_%02d" % nummer for nummer in range(30) if nummer != 1),
                 "CONTENT_ID", "TITLE_ID"):
        wert = werte.get(name)
        if isinstance(wert, str) and wert.strip():
            return wert.strip()
    return "Unknown Game"


def ps4_param_json_ergaenzt(roh_json: "bytes | None", roh_sfo: bytes) -> bytes:
    """Die ``param.json`` eines PS4-Spiels, ergaenzt um das, was der Loader darin sucht - der neue Inhalt der Datei.

    ``roh_json=None`` legt sie neu an (aus der ``param.sfo`` allein): Ohne ``param.json`` wird ein PS4-Spiel erkannt,
    startet aber nicht (:func:`pruefe_ps4`, an der Konsole gemessen). Auch PS4 FFPFSC legt dann eine an - dieselbe.

    Neuere PS4-Spiele bringen eine eigene ``sce_sys/param.json`` mit, die nur ``gameIntent`` traegt (gemessen am
    01.12.2026 an einem Paket mit SDK 11.00: 117 Bytes, keine ``titleId``). ShadowMount+ liest eine ``param.json`` vor
    der ``param.sfo`` und verlangt darin die ``titleId`` (:func:`pruefe_ps4`) - mit der Datei des Spiels, wie sie ist,
    erkennt er es nicht. PS4 FFPFSC ergaenzt sie deshalb beim Abbildbau (``build_param_json`` in ``ps4ffpsc/sfo.py``,
    Betriebsart ``current-smp``, GPL-3.0-or-later). Diese Funktion tut dasselbe fuer einen Dump-Ordner und liefert fuer
    dieselben Eingaben dieselben Bytes - ``tests/test_ps4_kenndateien.py`` haelt beide gegeneinander (Ausnahmen: ein
    Titel mit eingebetteten Nullbytes, siehe :func:`sfo_werte`, und ein Ergebnis ueber der Groessengrenze des Loaders):

    * alle vorhandenen Angaben bleiben (``gameIntent`` und was das Spiel sonst mitbringt);
    * ``titleId`` und ``titleName`` kommen aus der ``param.sfo``;
    * ``localizedParameters`` erhaelt je Sprache den Titel aus ``TITLE_00`` bis ``TITLE_29``, immer ``en-US`` (dort
      sucht der Loader den Titel zuerst, ``extract_title_name``) und ``defaultLanguage``, wenn keine gueltige dasteht;
    * ``userDefinedParam1`` bis ``4`` werden gespiegelt, wenn die ``param.sfo`` dort eine Zahl ungleich 0 traegt.

    Geschrieben wird wie dort: UTF-8 ohne BOM, Schluessel sortiert, zwei Leerzeichen Einzug, Zeilenende am Schluss.

    Raises:
        ValueError: Die ``param.sfo`` nimmt der Loader nicht an; oder die ``param.json`` ist kein JSON-Objekt in UTF-8
            ohne BOM; oder sie traegt Werte, die sich nicht als strenges JSON schreiben lassen (``NaN``); oder das
            Ergebnis waere groesser, als der Loader eine Kenndatei liest (:data:`LOADER_MAX_KENNDATEI`).
    """
    grund, title_id, _titel = sfo_wie_der_loader(roh_sfo)
    if grund:
        raise ValueError("param.sfo: %s" % grund)
    if roh_json is None:
        daten = {}
    else:
        if roh_json.startswith(b"\xef\xbb\xbf"):
            # json.loads wiese den BOM ohnehin ab - so steht der Grund im Klartext in der Meldung.
            raise ValueError("param.json: BOM")
        daten = json.loads(roh_json.decode("utf-8"))    # UnicodeDecodeError und JSONDecodeError sind ValueError
        if not isinstance(daten, dict):
            raise ValueError("param.json: no JSON object")
    werte = sfo_werte(roh_sfo)
    titel = _ps4_titel_waehlen(werte)

    sprachen = daten.get("localizedParameters")
    if not isinstance(sprachen, dict):
        sprachen = {}
    for nummer, sprache in enumerate(SFO_TITEL_SPRACHEN):
        wert = werte.get("TITLE_%02d" % nummer)
        if not isinstance(wert, str) or not wert.strip():
            continue
        eintrag = sprachen.get(sprache)
        if not isinstance(eintrag, dict):
            eintrag = {}
        eintrag["titleName"] = wert.strip()
        sprachen[sprache] = eintrag
    englisch = sprachen.get("en-US")
    if not isinstance(englisch, dict):
        englisch = {}
    titel_englisch = werte.get("TITLE_01")
    englisch["titleName"] = (titel_englisch.strip() if isinstance(titel_englisch, str) and titel_englisch.strip()
                             else titel)
    sprachen["en-US"] = englisch
    vorgabe = sprachen.get("defaultLanguage")
    if not (isinstance(vorgabe, str) and isinstance(sprachen.get(vorgabe), dict)):
        sprachen["defaultLanguage"] = "en-US"

    daten["localizedParameters"] = sprachen
    daten["titleId"] = title_id
    daten["titleName"] = titel
    for nummer in range(1, 5):
        wert = werte.get("USER_DEFINED_PARAM_%d" % nummer)
        if isinstance(wert, int) and wert != 0:
            daten["userDefinedParam%d" % nummer] = wert
    neu = (json.dumps(daten, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n").encode("utf-8")
    if len(neu) > LOADER_MAX_KENNDATEI:
        # Der Einzug blaeht eine dicht geschriebene Datei auf: 300 KB wurden in der Gegenpruefung zu 1,05 MiB - die
        # der Loader ihrer Groesse wegen nicht mehr liest (A-2). Dann lieber gar nicht ergaenzen.
        raise ValueError("param.json: > %d bytes" % LOADER_MAX_KENNDATEI)
    return neu


def _rest_entfernen(pfad: str) -> None:
    """Entfernt eine Datei, die nicht liegen bleiben soll - auch eine mit mitkopiertem Schreibschutz (A-1)."""
    try:
        os.remove(pfad)
    except OSError:
        try:
            os.chmod(pfad, stat.S_IREAD | stat.S_IWRITE)
            os.remove(pfad)
        except OSError:
            pass


def ps4_param_json_sicherungspfad(spielordner: str) -> str:
    """Der naechste freie Name fuer die bisherige ``param.json``: ``param.json.alt``, sonst ``.alt2``, ``.alt3`` ..."""
    pfad = os.path.join(str(spielordner or ""), "sce_sys", "param.json")
    ziel, nummer = pfad + ".alt", 2
    while os.path.lexists(ziel):
        ziel = "%s.alt%d" % (pfad, nummer)
        nummer += 1
    return ziel


def _kenndatei_lesen(sce_sys: str, name: str) -> bytes:
    """Eine Kenndatei ganz - oder ``ValueError``, wenn sie groesser ist, als der Loader sie liest."""
    with open(os.path.join(sce_sys, name), "rb") as datei:
        inhalt = datei.read(LOADER_MAX_KENNDATEI + 1)
    if len(inhalt) > LOADER_MAX_KENNDATEI:
        raise ValueError("%s: > %d bytes" % (name, LOADER_MAX_KENNDATEI))
    return inhalt


def ps4_param_json_ergaenzen(spielordner: str, *, sicherung: bool = True) -> str:
    """Ergaenzt die ``param.json`` im Ordner eines PS4-Spiels oder legt sie an, wenn sie fehlt, und schreibt sie.

    Der Inhalt kommt aus :func:`ps4_param_json_ergaenzt`. Die neue Fassung entsteht unter einem Zwischennamen und
    erhaelt ihren Namen erst, wenn sie vollstaendig auf dem Datentraeger steht - eine halbe ``param.json`` liesse den
    Loader das Spiel nicht mehr erkennen.

    Args:
        sicherung: ``True`` legt die bisherige Fassung vorher daneben (:func:`ps4_param_json_sicherungspfad`): Der
            Eingriff geht in den Ordner des Nutzers. ``False`` fuer einen Ordner, den das Programm gerade selbst aus
            einem Paket entpackt hat - dort steckt das Original im Paket. Ohne bisherige Datei gibt es nichts zu sichern.

    Returns:
        Der Dateiname der Sicherung (ohne Pfad); leer ohne Sicherung.

    Raises:
        ValueError: siehe :func:`ps4_param_json_ergaenzt`; auch bei einer Kenndatei ueber der Groessengrenze des Loaders.
        OSError: Lesen, Sichern oder Schreiben scheiterte. Die bisherige ``param.json`` steht dann unveraendert da -
            Inhalt wie Schreibschutz -, und weder Zwischendatei noch Sicherung bleiben liegen.
    """
    sce_sys = os.path.join(str(spielordner or ""), "sce_sys")
    pfad = os.path.join(sce_sys, "param.json")
    vorhanden = os.path.lexists(pfad)
    roh_json = _kenndatei_lesen(sce_sys, "param.json") if vorhanden else None
    neu = ps4_param_json_ergaenzt(roh_json, _kenndatei_lesen(sce_sys, "param.sfo"))

    ablage = ps4_param_json_sicherungspfad(spielordner) if sicherung and vorhanden else ""
    if ablage:
        sicherung_anlegen(pfad, ablage)                 # ganz oder gar nicht
    teil = pfad + ".teil"
    try:
        with open(teil, "wb") as datei:
            datei.write(neu)
            datei.flush()
            os.fsync(datei.fileno())
        try:
            os.replace(teil, pfad)
        except PermissionError:
            # Eine schreibgeschuetzte param.json (etwa die Kopie von einem Datentraeger) laesst sich unter Windows nicht
            # ersetzen. Dem Ersetzen ist zugestimmt - den Schreibschutz nehmen und noch einmal. Liegt es an etwas
            # anderem (Datei geoeffnet, Ordner gesperrt), bleibt es beim Fehler.
            if os.access(pfad, os.W_OK):
                raise
            rechte = os.stat(pfad).st_mode
            os.chmod(pfad, stat.S_IREAD | stat.S_IWRITE)
            try:
                os.replace(teil, pfad)
            except BaseException:
                # Auch der zweite Versuch scheiterte (die Datei ist zusaetzlich geoeffnet): Dann soll sie auch ihren
                # Schreibschutz behalten - sonst waere sie veraendert, ohne ergaenzt zu sein (Gegenpruefung, R2-1).
                try:
                    os.chmod(pfad, rechte)
                except OSError:
                    pass
                raise
    except BaseException:
        # Nichts liegen lassen, was im Abbild landen wuerde: weder die halbe Datei noch eine Sicherung ohne Anlass.
        # Die Sicherung traegt den Schreibschutz ihres Originals mit (``copystat``) - ein blosses ``os.remove`` liesse
        # sie dann liegen (Gegenpruefung 01.12.2026, A-1).
        for rest in (teil, ablage):
            if rest and os.path.lexists(rest):
                _rest_entfernen(rest)
        raise
    return os.path.basename(ablage)


def ps4_param_json_ersetzen(spielordner: str) -> str:
    """Legt die bisherige ``param.json`` eines PS4-Spiels beiseite und eine neue aus der ``param.sfo`` an.

    Fuer eine Datei, die sich nicht lesen laesst oder eine andere gueltige Title-ID nennt - dort gibt es nichts, was
    sich uebernehmen liesse (:data:`ABHILFE_ERSETZEN`). Die bisherige Datei wird **umbenannt** (nichts geht verloren,
    :func:`ps4_param_json_sicherungspfad`); nur beiseitelegen genuegte nicht, denn ohne ``param.json`` startet das Spiel
    nicht (:func:`pruefe_ps4`).

    Returns:
        Der Dateiname, unter dem die bisherige Datei jetzt liegt (ohne Pfad).

    Raises:
        ValueError: Die ``param.sfo`` nimmt der Loader nicht an (dann wurde nichts angefasst).
        OSError: Umbenennen oder Schreiben scheiterte. Die bisherige ``param.json`` liegt dann wieder unter ihrem Namen.
    """
    sce_sys = os.path.join(str(spielordner or ""), "sce_sys")
    pfad = os.path.join(sce_sys, "param.json")
    neu = ps4_param_json_ergaenzt(None, _kenndatei_lesen(sce_sys, "param.sfo"))      # erst rechnen, dann anfassen
    ablage = ps4_param_json_sicherungspfad(spielordner)
    os.rename(pfad, ablage)
    teil = pfad + ".teil"
    try:
        with open(teil, "wb") as datei:
            datei.write(neu)
            datei.flush()
            os.fsync(datei.fileno())
        os.replace(teil, pfad)
    except BaseException:
        if os.path.lexists(teil):
            _rest_entfernen(teil)
        if not os.path.lexists(pfad):
            try:
                os.rename(ablage, pfad)                 # zurueck an ihren Platz - lieber die alte als gar keine
            except OSError:
                pass
        raise
    return os.path.basename(ablage)


def ps4_param_json_richten(spielordner: str, abhilfe: str, *, sicherung: bool = True) -> str:
    """Bringt die ``param.json`` eines PS4-Spiels in Ordnung - so, wie ``Befund.json_abhilfe`` es nennt.

    :data:`ABHILFE_ANLEGEN` und :data:`ABHILFE_ERGAENZEN` -> :func:`ps4_param_json_ergaenzen`,
    :data:`ABHILFE_ERSETZEN` -> :func:`ps4_param_json_ersetzen`.

    Returns:
        Der Dateiname der Sicherung bzw. der beiseitegelegten Datei; leer, wenn es keine gibt (neu angelegt).

    Raises:
        ValueError: unbekannte Abhilfe - oder siehe die beiden Funktionen.
        OSError: siehe die beiden Funktionen.
    """
    if abhilfe in (ABHILFE_ANLEGEN, ABHILFE_ERGAENZEN):
        return ps4_param_json_ergaenzen(spielordner, sicherung=sicherung)
    if abhilfe == ABHILFE_ERSETZEN:
        return ps4_param_json_ersetzen(spielordner)
    raise ValueError("unknown remedy: %r" % (abhilfe,))


def _inhalt_pruefen(befund: Befund, daten: dict, pfad: str,
                    hoechste_firmware: str | None, paketbau: bool = False) -> None:
    art = art_erkennen(daten)
    befund.art = art
    befund.info["Art"] = {
        "base": "Basisspiel", "patch": "Patch/Update", "disc": "Disc-Abzug",
    }[art]
    befund.info["titleId"] = str(daten.get("titleId", "-"))
    befund.info["contentId"] = str(daten.get("contentId", "-"))
    befund.info["Version"] = str(daten.get("contentVersion", "-"))
    befund.info["Titel"] = titel_aus_daten(daten) or "-"

    for name, typ in HARTE_PFLICHTFELDER.items():
        if name not in daten:
            befund.fehler_melden(befund.satz("inhalt_fehler_1", name=name))
        else:
            _typ_pruefen(befund, daten, name, typ)

    for name, typ in WEICHE_PFLICHTFELDER.items():
        if name not in daten and name in OHNE_WARNUNG:
            befund.hinweis(befund.satz("inhalt_hinweis_3", name=name))
        elif name not in daten:
            befund.warnen(
                befund.satz("inhalt_warnung_1", name=name)
            )
        elif name not in _VERSIONSFELDER:
            # Die Versionsfelder laesst _versionen_pruefen aus - dort steht
            # nicht nur der Typ, sondern auch, warum er zaehlt. Zweimal
            # dasselbe zu melden macht den Befund nur laenger.
            _typ_pruefen(befund, daten, name, typ)

    if "versionFileUri" not in daten:
        befund.hinweis(
            befund.satz("inhalt_hinweis_1")
        )

    if art == "patch" and "originContentVersion" not in daten:
        # Nur ein Hinweis: Crash Bandicoot 4 (veroeffentlicht, laeuft) hat targetContentVersion, aber keine
        # originContentVersion - 1 von 26 gemessenen Patch-Dumps (22.10.2026).
        befund.hinweis(befund.satz("inhalt_hinweis_4"))

    _ids_pruefen(befund, daten, pfad)
    _versionen_pruefen(befund, daten, art)
    _wertelisten_pruefen(befund, daten, paketbau)
    _sprachen_pruefen(befund, daten)
    _altersfreigaben_pruefen(befund, daten)
    _absichten_pruefen(befund, daten, art)
    _hexfelder_pruefen(befund, daten, hoechste_firmware)
    _werkzeugblock_pruefen(befund, daten)
    if art == "disc":
        _disc_pruefen(befund, daten)
    elif "disc" in daten:
        befund.hinweis(befund.satz("inhalt_hinweis_2"))


def titel_aus_daten(daten: dict) -> str:
    """Anzeigename aus ``localizedParameters``, sonst leer."""
    lokal = daten.get("localizedParameters")
    if not isinstance(lokal, dict):
        return ""
    standard = lokal.get("defaultLanguage")
    if isinstance(standard, str) and isinstance(lokal.get(standard), dict):
        name = lokal[standard].get("titleName")
        if isinstance(name, str):
            return name
    # Kein Standardblock: den ersten brauchbaren nehmen.
    for name, wert in lokal.items():
        if name == "defaultLanguage" or not isinstance(wert, dict):
            continue
        titel = wert.get("titleName")
        if isinstance(titel, str) and titel.strip():
            return titel
    return ""


#: Vorsatz einer Ersatz-Content-ID. Die echte Kennung steht in keiner Datei
#: eines Backups - gemessen am 16.08.2026, auch nicht in der eboot.bin
#: (Vollscan) und nicht in npbind.dat -, sondern nur online. "UP0000" ist
#: derselbe neutrale Vorsatz wie im Beispiel des Param-Editors: Region und
#: Herausgeber sind damit ausdruecklich unbekannt.
CONTENT_ID_ERSATZ_VORSATZ = "UP0000"


def content_id_ersatz(title_id: str, titel: str = "") -> str:
    """Eine formal gueltige Content-ID fuer den Fall, dass die echte fehlt.

    PKG-Werkzeuge brechen ohne ``contentId`` ab ("param.json has no Content
    ID" - Rueckmeldung eines Anwenders am 23.09.2026, der aus Abbildern dieses
    Programms Pakete bauen wollte). Die Konsole selbst startet Titel auch ohne
    sie. Fuer Updates und DLC zaehlt dagegen die echte Kennung - deshalb ist
    das hier ausdruecklich ein Platzhalter, und die Aufrufer sagen das so.

    Aufbau ``UP0000-<Title-ID>_00-<16 Zeichen>``; die 16 Zeichen kommen aus dem
    Titel (Grossbuchstaben und Ziffern) und werden mit ``0`` aufgefuellt.

    Returns:
        Die Kennung, oder ``""`` ohne gueltige Title-ID - eine erfundene
        Title-ID waere schlimmer als gar keine Content-ID.
    """
    tid = str(title_id or "").strip().upper()
    if not RE_TITLE_ID.match(tid):
        return ""
    kennung = re.sub(r"[^A-Z0-9]", "", str(titel or "").upper())[:16].ljust(16, "0")
    return f"{CONTENT_ID_ERSATZ_VORSATZ}-{tid}_00-{kennung}"


def content_id_fehlt(daten: object) -> bool:
    """Fehlt in einem geladenen Dokument die ``contentId`` (oder ist sie leer)?"""
    if not isinstance(daten, dict):
        return False
    wert = daten.get("contentId")
    return not (isinstance(wert, str) and wert.strip())


def content_id_einsetzen(daten: dict, content_id: str) -> "OrderedDict[str, Any]":
    """Setzt ``contentId`` an ihre Stelle und laesst alles andere, wie es ist.

    Die Felder einer echten param.json stehen alphabetisch; die Kennung kommt
    deshalb vor das erste Feld, das danach einsortiert gehoert (in der Regel
    ``contentVersion``), statt ans Ende.
    """
    neu: "OrderedDict[str, Any]" = OrderedDict()
    gesetzt = False
    for name, wert in daten.items():
        if name == "contentId":
            continue
        if not gesetzt and name > "contentId":
            neu["contentId"] = content_id
            gesetzt = True
        neu[name] = wert
    if not gesetzt:
        neu["contentId"] = content_id
    return neu


# ---------------------------------------------------------------------------
# Reparatur
# ---------------------------------------------------------------------------
#: Werte, mit denen fehlende Felder aufgefuellt werden. Sie stammen aus der
#: vollstaendigen Beispieldatei von LibProsperoPKG (HomebrewTest) - also aus
#: einem Paket, das nachweislich gebaut und geladen wird.
_VORGABEN: "OrderedDict[str, Any]" = OrderedDict([
    ("applicationCategoryType", 0),
    ("applicationDrmType", "standard"),
    ("attribute", 0),
    ("attribute2", 0),
    ("attribute3", 0),
    ("contentBadgeType", 2),
    ("contentVersion", "01.000.000"),
    ("masterVersion", "01.00"),
])


def vollstaendiger_altersblock(stufe: int = 0) -> "OrderedDict[str, int]":
    """``ageLevel`` mit allen bekannten Laendern und dem Eintrag ``default``.

    Die Reihenfolge folgt der Beispieldatei: Laender alphabetisch, ``default``
    zum Schluss.
    """
    block: "OrderedDict[str, int]" = OrderedDict()
    for land in LAENDER:
        block[land] = stufe
    block["default"] = stufe
    return block


def _als_ganzzahl(wert: object) -> "int | None":
    """Die Ganzzahl in einem nur formal falschen Wert - oder None.

    ``"1073741824"``, ``"0x10"`` oder ``65536.0`` lassen sich verlustfrei
    umwandeln. Bis zum 24.09.2026 setzte die Reparatur an ihre Stelle die
    Vorgabe - aus einer Kategorie 65536 wurde 0, ein natives Spiel
    (Durchsicht, U1-2). Wahrheitswerte bleiben aussen vor: ``true`` hat
    niemand als Zahl gemeint.
    """
    if isinstance(wert, bool):
        return None
    zahl: "int | None" = None
    if isinstance(wert, float):
        if wert.is_integer() and wert >= 0:
            zahl = int(wert)
    elif isinstance(wert, str):
        # Hoechstens 64 Bit, fuehrende Nullen zaehlen nicht mit: ``int`` wirft ab 4300 Ziffern ``ValueError`` (Pruefrunde 03.12.2026, Runde 7,
        # N2), aus 3600 Hexziffern wurde eine Zahl, die ``str`` nicht schreibt (Runde 8, R8-2) - und ``0x00000000000000010`` (16) wurde zur
        # Vorgabe 0, weil die Grenze die Stellen zaehlte statt den Wert (Runde 9, B3).
        text = wert.strip()
        dezimal = re.fullmatch(r"0*([0-9]{1,20})", text)
        sechzehn = None if dezimal else re.fullmatch(r"0[xX]0*([0-9A-Fa-f]{1,16})", text)
        if dezimal:
            zahl = int(dezimal.group(1))
        elif sechzehn:
            zahl = int(sechzehn.group(1), 16)
    return zahl if zahl is not None and zahl < 1 << 64 else None


def _als_version(wert: object, muster: "re.Pattern[str]") -> str:
    """Eine Version im verlangten Format - oder "", wenn sie nicht eindeutig ist.

    Umgewandelt wird nur, was sich auf genau eine Weise lesen laesst
    (Durchsicht, U1-2):

    * Die erste Stelle hat nicht zwei Ziffern: ``"1.005.000"`` wird
      ``"01.005.000"``, ``"1.00"`` wird ``"01.00"``. Die hinteren Stellen
      muessen schon stimmen - ob ``"1.5.0"`` 005 oder 500 meint, weiss niemand.
    * Eine ganze Zahl: ``2`` oder ``2.0`` wird ``"02.000.000"`` bzw. ``"02.00"``.
    * Bei der kurzen Form auch eine Kommazahl mit hoechstens zwei
      Nachkommastellen: ``1.05`` wird ``"01.05"``.
    """
    lang = muster is RE_VERSION_LANG
    if isinstance(wert, bool):
        return ""
    if isinstance(wert, (int, float)):
        if isinstance(wert, float) and not wert.is_integer():
            if wert != wert or wert in (float("inf"), float("-inf")):   # NaN/Infinity (JSON kennt sie als Wert): ``round`` wirft (Runde 7, N2)
                return ""
            if lang:
                return ""
            hundertstel = round(wert * 100)
            if abs(wert * 100 - hundertstel) > 1e-6 or not 0 <= hundertstel < 10000:
                return ""
            text = f"{hundertstel // 100:02d}.{hundertstel % 100:02d}"
            return text if muster.match(text) else ""
        ganz = int(wert)
        if not 0 <= ganz <= 99:
            return ""
        return f"{ganz:02d}.000.000" if lang else f"{ganz:02d}.00"
    if isinstance(wert, str):
        teile = wert.strip().split(".")
        if not re.fullmatch(r"[0-9]{1,18}", teile[0]) or int(teile[0]) > 99:
            return ""
        text = ".".join([f"{int(teile[0]):02d}"] + teile[1:])
        return text if muster.match(text) else ""
    return ""


def _als_hex64(wert: object) -> str:
    """Ein Hexwert mit 16 Stellen - oder "", wenn keiner darin steckt.

    ``"0x114000000000000"`` (eine Stelle zu wenig) wird
    ``"0x0114000000000000"``: Fuehrende Nullen aendern den Wert nicht. Bis
    zum 24.09.2026 wurde daraus ``0x0000000000000000`` - und der
    Firmware-Bedarf war weg (Durchsicht, U1-2). Eine ganze Zahl wird
    hexadezimal geschrieben.
    """
    if isinstance(wert, bool):
        return ""
    if isinstance(wert, int):
        return f"0x{wert:016X}" if 0 <= wert < 1 << 64 else ""
    if isinstance(wert, str):
        treffer = re.fullmatch(r"0[xX]([0-9A-Fa-f]{1,16})", wert.strip())
        if treffer:
            return "0x" + treffer.group(1).rjust(16, "0")
    return ""


def repariere(daten: dict, *, title_id: str = "", content_id: str = "",
              titel: str = "",
              inhaltsversion: str = "",
              texte: "dict[str, str] | None" = None,
              paketbau: bool = False) -> tuple["OrderedDict[str, Any]", list[str]]:
    """Zieht ein geladenes Dokument gerade, ohne vorhandene Angaben zu verwerfen.

    Der Unterschied zum Neuanlegen ist der Punkt der ganzen Uebung: Eine
    vorhandene ``param.json`` enthaelt fast immer brauchbare Angaben - Titel,
    Versionen, Altersfreigaben. Sie zu ueberschreiben wirft weg, was noch
    stimmt. Repariert wird deshalb nur, was nachweislich falsch ist.

    Args:
        daten: Geladenes Dokument.
        title_id: Falls bekannt, wird eine fehlende oder unpassende ``titleId``
            damit gesetzt.
        content_id: Ergaenzt eine fehlende ``contentId``.
        titel: Ergaenzt einen fehlenden Anzeigenamen.
        paketbau: ``True`` vor dem Bau eines PKG: Dann wird auch ``upgradable`` zu ``standard``; ein Dump behaelt den Wert.
        texte: Uebersetzte Vorlagen fuer die Aenderungsliste - sie steht im
            Protokoll (Durchsicht, Runde 18). Ein fehlender Titel wird
            weiterhin als "Unbekannt" in die Datei geschrieben: Das ist
            Inhalt der param.json, keine Oberflaeche.

    Returns:
        (repariertes Dokument, Liste der vorgenommenen Aenderungen in Klartext).
    """
    neu: "OrderedDict[str, Any]" = OrderedDict(daten)
    aenderungen: list[str] = []

    # -- Kennungen ---------------------------------------------------------
    vorhandene_id = neu.get("titleId")
    if title_id:
        if not isinstance(vorhandene_id, str) or not RE_TITLE_ID.match(vorhandene_id):
            neu["titleId"] = title_id
            aenderungen.append(_satz(texte, "rep_aenderung_1", title_id=title_id))
        elif vorhandene_id != title_id:
            # Der Dump weiss es besser als der Dateiname - nptitle.dat und
            # Ordnername sind die Quellen, aus denen title_id stammt.
            neu["titleId"] = title_id
            aenderungen.append(
                _satz(texte, "rep_aenderung_2", vorhandene_id=vorhandene_id, title_id=title_id)
            )

    kennung = neu.get("titleId")
    inhalt_id = neu.get("contentId")
    if (not (isinstance(kennung, str) and RE_TITLE_ID.match(kennung))
            and isinstance(inhalt_id, str) and RE_CONTENT_ID.match(inhalt_id)):
        # Die titleId ist ungueltig ("ppsa01234", "PPSA1234") und keine
        # bessere wurde uebergeben - die gueltige contentId traegt sie an
        # Stelle 7-15. Bis zum 24.09.2026 lief es umgekehrt: Die ungueltige
        # titleId wurde in die contentId geschrieben und verdarb sie
        # (Durchsicht, U1-3).
        aus_inhalt = inhalt_id[7:16]
        neu["titleId"] = aus_inhalt
        aenderungen.append(
            _satz(texte, "rep_aenderung_3", kennung=kennung, aus_inhalt=aus_inhalt)
        )
        kennung = aus_inhalt
    if content_id and content_id_fehlt(neu):
        # Auch ein leerer Text zaehlt als fehlend - "contentId": "" laesst
        # jedes PKG-Werkzeug genauso abbrechen wie ein fehlendes Feld.
        neu = content_id_einsetzen(neu, content_id)
        aenderungen.append(_satz(texte, "rep_aenderung_4", content_id=content_id))
    elif (isinstance(inhalt_id, str) and isinstance(kennung, str)
            and RE_TITLE_ID.match(kennung)
            and RE_CONTENT_ID.match(inhalt_id) and inhalt_id[7:16] != kennung):
        berichtigt = inhalt_id[:7] + kennung + inhalt_id[16:]
        neu["contentId"] = berichtigt
        aenderungen.append(
            _satz(texte, "rep_aenderung_5", kennung=kennung)
        )

    # -- Versionen ---------------------------------------------------------
    # Zahlen statt Zeichenketten sind der haeufigste Fehler: Wer die Datei in
    # einem Editor "aufraeumt", macht aus "01.000.000" schnell 1.0.
    # Steht die Inhaltsversion im Dump (sce_sys/pfs-version.dat), gilt sie.
    # Sonst bliebe bei einem gepatchten Spiel die Vorgabe stehen, und die
    # Datei behauptete einen Stand, den sie nicht hat.
    inhalt_vorgabe = inhaltsversion or "01.000.000"
    for name, muster, vorgabe in (
        ("contentVersion", RE_VERSION_LANG, inhalt_vorgabe),
        ("originContentVersion", RE_VERSION_LANG, "01.000.000"),
        ("targetContentVersion", RE_VERSION_LANG, "01.000.000"),
        ("masterVersion", RE_VERSION_KURZ, "01.00"),
    ):
        if name not in neu:
            continue
        wert = neu[name]
        if isinstance(wert, str) and muster.match(wert):
            # Format stimmt - aber wenn der Dump eine andere Inhaltsversion
            # nennt, ist seine Angabe die richtige.
            if (name == "contentVersion" and inhaltsversion
                    and wert != inhaltsversion):
                neu[name] = inhaltsversion
                aenderungen.append(
                    _satz(texte, "rep_aenderung_6", wert=wert, inhaltsversion=inhaltsversion))
            continue
        # Die Angabe aus pfs-version.dat geht vor; sonst wird umgewandelt,
        # was eindeutig ist, und erst dann die Vorgabe gesetzt (U1-2).
        umgewandelt = "" if (name == "contentVersion" and inhaltsversion) \
            else _als_version(wert, muster)
        if umgewandelt:
            neu[name] = umgewandelt
            aenderungen.append(_satz(texte, "rep_aenderung_7", name=name, wert=wert, umgewandelt=umgewandelt))
            continue
        neu[name] = vorgabe
        aenderungen.append(_satz(texte, "rep_aenderung_8", name=name, wert=wert, vorgabe=vorgabe))

    # -- conceptId und null -------------------------------------------------
    # Eine Zahl statt Text und ``null`` beanstandet die Pruefung; bis zum 22.12.2026 behob sie die Reparatur nicht, und danach blieb nur
    # das Angebot, die ganze Datei durch ein Geruest zu ersetzen - samt Verlust der Sprachtitel (Gesamtpruefung). ``null`` heisst
    # "fehlt": Das Feld geht, der DRM-Wert bekommt seine Vorgabe.
    konzept = neu.get("conceptId")
    if "conceptId" in neu and not isinstance(konzept, str):
        if isinstance(konzept, int) and not isinstance(konzept, bool):
            neu["conceptId"] = str(konzept)
            aenderungen.append(_satz(texte, "rep_aenderung_7", name="conceptId", wert=konzept, umgewandelt=neu["conceptId"]))
        else:
            del neu["conceptId"]
            aenderungen.append(_satz(texte, "rep_aenderung_8", name="conceptId", wert=konzept, vorgabe="-"))
    if "applicationDrmType" in neu and not isinstance(neu["applicationDrmType"], str):
        aenderungen.append(_satz(texte, "rep_aenderung_8", name="applicationDrmType", wert=neu["applicationDrmType"], vorgabe="standard"))
        neu["applicationDrmType"] = "standard"

    # -- DRM-Wert ----------------------------------------------------------
    drm = neu.get("applicationDrmType")
    if (isinstance(drm, str) and drm not in DRM_TYPEN
            and not (drm.lower() in DRM_AUS_ECHTEN_DUMPS and not paketbau)):
        ersatz = DRM_VERWECHSLUNGEN.get(drm.lower(), "standard")
        neu["applicationDrmType"] = ersatz
        aenderungen.append(_satz(texte, "rep_aenderung_9", drm=drm, ersatz=ersatz))

    # -- Sprachblock -------------------------------------------------------
    lokal = neu.get("localizedParameters")
    if not isinstance(lokal, dict):
        lokal = OrderedDict()
        aenderungen.append(_satz(texte, "rep_aenderung_10"))
    else:
        lokal = OrderedDict(lokal)

    standard = lokal.get("defaultLanguage")
    if not isinstance(standard, str) or not standard:
        standard = "en-US"
        lokal["defaultLanguage"] = standard
        aenderungen.append(_satz(texte, "rep_aenderung_11"))

    blockname = titel or titel_aus_daten(daten) or (kennung if isinstance(kennung, str) else "")
    if not isinstance(lokal.get(standard), dict):
        lokal[standard] = OrderedDict([("titleName", blockname or "Unbekannt")])
        aenderungen.append(_satz(texte, "rep_aenderung_12", standard=standard))
    else:
        block = OrderedDict(lokal[standard])
        name = block.get("titleName")
        if not isinstance(name, str) or not name.strip():
            block["titleName"] = blockname or "Unbekannt"
            aenderungen.append(_satz(texte, "rep_aenderung_13", standard=standard))
        lokal[standard] = block

    # defaultLanguage gehoert nach oben - so steht es in jeder Vorlage.
    geordnet: "OrderedDict[str, Any]" = OrderedDict()
    geordnet["defaultLanguage"] = lokal.pop("defaultLanguage")
    for name, wert in lokal.items():
        geordnet[name] = wert
    neu["localizedParameters"] = geordnet

    # -- Altersfreigaben ---------------------------------------------------
    alter = neu.get("ageLevel")
    if not isinstance(alter, dict) or not alter:
        neu["ageLevel"] = vollstaendiger_altersblock()
        aenderungen.append(_satz(texte, "rep_aenderung_14"))
    elif "default" not in alter:
        ergaenzt = OrderedDict(alter)
        ergaenzt["default"] = 0
        neu["ageLevel"] = ergaenzt
        aenderungen.append(_satz(texte, "rep_aenderung_15"))

    # -- Fehlende Standardfelder ------------------------------------------
    for name, vorgabe in _VORGABEN.items():
        if name not in neu:
            # Die Inhaltsversion aus pfs-version.dat geht vor - sonst stand
            # ein gepatchter Dump ohne contentVersion danach als Basisversion
            # 01.000.000 da, obwohl der Aufrufer die richtige mitgab.
            if name == "contentVersion":
                vorgabe = inhalt_vorgabe
            neu[name] = vorgabe
            aenderungen.append(_satz(texte, "rep_aenderung_16", name=name, vorgabe=vorgabe))

    # -- Typfehler in Ganzzahlfeldern -------------------------------------
    for name in ("applicationCategoryType", "contentBadgeType",
                 "attribute", "attribute2", "attribute3"):
        if name not in neu:
            continue
        wert = neu[name]
        if isinstance(wert, bool) or not isinstance(wert, int):
            zahl = _als_ganzzahl(wert)
            if zahl is not None:
                neu[name] = zahl
                aenderungen.append(_satz(texte, "rep_aenderung_17", name=name, wert=wert, zahl=zahl))
                continue
            ersatz = _VORGABEN.get(name, 0)
            neu[name] = ersatz
            aenderungen.append(_satz(texte, "rep_aenderung_18", name=name, wert=wert, ersatz=ersatz))

    # -- Hexfelder ---------------------------------------------------------
    for name in ("requiredSystemSoftwareVersion", "sdkVersion"):
        if name not in neu:
            continue
        wert = neu[name]
        if isinstance(wert, str) and RE_HEX64.match(wert):
            continue
        umgewandelt = _als_hex64(wert)
        if umgewandelt:
            neu[name] = umgewandelt
            aenderungen.append(_satz(texte, "rep_aenderung_7", name=name, wert=wert, umgewandelt=umgewandelt))
            continue
        neu[name] = "0x0000000000000000"
        aenderungen.append(_satz(texte, "rep_aenderung_19", name=name, wert=wert))

    return neu, aenderungen


def neu_anlegen(title_id: str = "", content_id: str = "", titel: str = "",
                inhaltsversion: str = "",
                vollstaendig: bool = True) -> "OrderedDict[str, Any]":
    """Erzeugt eine vollstaendige ``param.json`` von Grund auf.

    Für den Fall, dass gar keine Datei da ist oder sie sich nicht mehr lesen
    laesst. Der Aufbau folgt der Beispieldatei aus LibProsperoPKG.

    Args:
        vollstaendig: Mit allen Feldern und dem kompletten Altersblock. Auf
            ``False`` entsteht das knappe Grundgeruest, das dem Beispiel des
            ps5-payload-sdk entspricht.
    """
    doc: "OrderedDict[str, Any]" = OrderedDict()
    if vollstaendig:
        doc["ageLevel"] = vollstaendiger_altersblock()
    doc["applicationCategoryType"] = 0
    if vollstaendig:
        doc["applicationDrmType"] = "standard"
        doc["attribute"] = 0
        doc["attribute2"] = 0
        doc["attribute3"] = 0
        doc["contentBadgeType"] = 2
    if content_id:
        doc["contentId"] = content_id
    if vollstaendig:
        # Steht die Inhaltsversion im Dump (sce_sys/pfs-version.dat), gilt
        # sie: Bei einem gepatchten Spiel ist die Vorgabe 01.000.000 schlicht
        # falsch, und niemand merkt es der Datei an.
        doc["contentVersion"] = inhaltsversion or "01.000.000"
    lokal: "OrderedDict[str, Any]" = OrderedDict()
    lokal["defaultLanguage"] = "en-US"
    lokal["en-US"] = OrderedDict([("titleName", titel or title_id or "Unbekannt")])
    doc["localizedParameters"] = lokal
    if vollstaendig:
        doc["masterVersion"] = "01.00"
    if title_id:
        doc["titleId"] = title_id
    return doc
