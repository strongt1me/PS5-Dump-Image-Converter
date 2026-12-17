# -*- coding: utf-8 -*-
"""PlayGo-Dateien, die erst der Paketbau erzeugt hat - und woran sie sich von denen des Spiels unterscheiden.

Jedes PS5-Paket traegt ``playgo-scenario.json`` und ``playgo-chunk.dat`` in seinen Metadaten (CNT-Eintraege 0x3000 und 0x1001), auch wenn
das Spiel selbst keine PlayGo-Dateien hat: Das Bauwerkzeug legt sie an. In der Dateiliste des Pakets stehen sie nicht, beim Entpacken
landen sie aber in ``sce_sys``. Nur nach dem Vorhandensein geurteilt, sagte das Programm deshalb zu demselben Spiel zweierlei (gemeldet
17.12.2026): Aufgabe 7 las das ``.pkg`` ("PlayGo nicht noetig"), Aufgabe 1 danach den entpackten Ordner ("PlayGo einschalten?").

Keine der beiden Antworten stimmte immer. Gemessen am 17.12.2026 mit Dump Forge 0.6.4 und LibProsperoPkg (``ffpfsc-pkg-tool build``) an
zwei Spielen, beide Werkzeuge mit demselben Ergebnis:

* Spiel **ohne** eigene PlayGo-Datei: ein Chunk, ein Szenario namens "Scenario #0" und alle 31 Sprachen ("the game declares no PlayGo
  languages, so all of them"). Darin steht nichts ueber das Spiel.
* Spiel **mit** eigener ``playgo-scenario.json``: Forge laesst die Datei weg ("a stale copy") und baut eine neue, uebernimmt aber die 16
  Sprachen des Spiels. LibProsperoPkg behaelt den PlayGo-Satz nur, wenn er noch zu den Dateien passt ("prepared set matches"). Kam seither
  auch nur eine Datei dazu (ein Backport in ``fakelib``), verwirft es ihn und schreibt einen neuen mit allen 31 Sprachen; nur die Zahl der
  Chunks bleibt. Bei einem Spiel mit einem Chunk ist seine Angabe danach verloren (Gegenpruefung 17.12.2026).

Das Muster beweist also nicht, dass das Spiel ohne PlayGo auskommt. Das Programm setzt dort keinen Haken und fragt nicht, sagt aber, dass
die Dateien vom Paketbau stammen (:attr:`Befund.nur_paketbau`) - "nicht noetig" heisst es nur, wo gar keine liegen.

Hier entscheidet darum der Inhalt. Als "nur vom Paketbau" gilt allein das gemessene Muster; alles andere - mehr Chunks, mehr Szenarien,
eine eigene Auswahl von Sprachen, eine unlesbare Datei - zaehlt weiter als Angabe des Spiels. Im Zweifel fragt das Programm einmal zu viel:
Der PlayGo-Stub schadet nicht, sein Fehlen schon. Das gilt bewusst auch fuer ein Unreal-Spiel ohne eigene PlayGo-Datei, dem Forge nach
seinen ``pakchunk<N>``-Dateien mehrere Chunks gibt: Dasselbe Bild hinterlaesst LibProsperoPkg bei einem Spiel mit wirklich mehreren Chunks.

Grenze: Traegt ein Spiel selbst genau alle 31 Sprachen, ein Szenario "Scenario #0" und einen Chunk ein, ist das nicht zu unterscheiden.

Das Modul liest nur, kennt keine Oberflaeche und wirft nie.
"""
from __future__ import annotations

import json
import os
import struct
from dataclasses import dataclass

from . import pkg_reader, programm_sdk

#: Die beiden Dateien, aus denen sich die Frage beantworten laesst, mit ihrer Nummer in den Metadaten eines Pakets.
SZENARIO, TABELLE = "playgo-scenario.json", "playgo-chunk.dat"
_EINTRAEGE = {0x3000: SZENARIO, 0x1001: TABELLE}

#: Alle Sprachen, die beide Paketbauer eintragen, wenn das Spiel keine nennt (gemessen 17.12.2026). Nennt eine spaetere Fassung andere,
#: gilt die Datei wieder als Angabe des Spiels - dann fragt das Programm, statt still zu schweigen.
ALLE_SPRACHEN = frozenset((
    "ja-JP", "en-US", "fr-FR", "es-ES", "de-DE", "it-IT", "nl-NL", "pt-PT", "ru-RU", "ko-KR", "zh-Hant", "zh-Hans", "fi-FI", "sv-SE",
    "da-DK", "no-NO", "pl-PL", "pt-BR", "en-GB", "tr-TR", "es-419", "ar-AE", "fr-CA", "cs-CZ", "hu-HU", "el-GR", "ro-RO", "th-TH",
    "vi-VN", "id-ID", "uk-UA"))
_NAME_DES_SZENARIOS = "Scenario #0"

#: Groesser sind beide nie (gemessen: 400 Bytes und 2,3 KB); schuetzt vor einer gebauten Laengenangabe.
_HOECHSTENS = 4 * 1024 * 1024
_TABELLE_KENNUNG = b"plgx"
_ABBILDER = (".ffpkg", ".exfat", ".ffpfs", ".ffpfsc")


def chunks_der_tabelle(daten: bytes) -> "int | None":
    """Die Zahl der Chunks einer ``playgo-chunk.dat`` (``plgx``, u16 bei 0x0A); ``None``, wenn es keine solche Tabelle ist."""
    if len(daten) < 0x0C or daten[:4] != _TABELLE_KENNUNG:
        return None
    return int(struct.unpack_from("<H", daten, 0x0A)[0])


def tabelle_ohne_chunk_ids(daten: bytes) -> bool:
    """Hat Dump Forge diese Tabelle geschrieben, weil es keine Chunk-IDs kannte?

    Dann traegt ihr einziger Chunk keinen Namen (gemessen 17.12.2026, Forge 0.6.4). Sonys Tabelle nennt ihn "default" (ASTRO's PLAYROOM),
    LibProsperoPkg "Chunk #0" - so heisst er auch in Sonys eigenen Werkzeugen, das beweist nichts. Die Namen stehen hintereinander, jeder
    mit einer Null am Ende; Ort und Laenge des Blocks nennen zwei u32 bei 0xD0.
    """
    if chunks_der_tabelle(daten) != 1 or len(daten) < 0xD8:
        return False
    stelle, laenge = struct.unpack_from("<II", daten, 0xD0)
    namen = daten[stelle:stelle + laenge]
    return 0 < laenge == len(namen) and not namen.strip(b"\0")


def nur_vom_paketbau(dateien: "dict[str, bytes]") -> bool:
    """Sagen diese PlayGo-Dateien nichts ueber das Spiel, weil der Paketbau sie ohne Angabe des Spiels erzeugt hat?

    ``dateien``: Name klein -> Inhalt (:func:`lesen`). ``True`` nur beim gemessenen Muster (Modulkopf), sonst ``False``.
    """
    if chunks_der_tabelle(dateien.get(TABELLE, b"")) != 1:
        return False
    try:
        angaben = json.loads(dateien[SZENARIO].decode("utf-8-sig").rstrip("\0"))
        szenarien = angaben["scenarios"]
        sprachen = angaben["chunkSupportedLanguages"]
        if angaben["scenarioCount"] != 1 or len(szenarien) != 1 or len(sprachen) != len(ALLE_SPRACHEN):
            return False
        if frozenset(sprachen) != ALLE_SPRACHEN:
            return False
        texte = [wert for schluessel, wert in szenarien[0].items() if schluessel not in ("id", "type")]
        return bool(texte) and all(t["title"] == t["description"] == _NAME_DES_SZENARIOS for t in texte)
    except (KeyError, IndexError, TypeError, AttributeError, ValueError, RecursionError):      # UnicodeDecodeError ist ein ValueError
        return False


def _aus_ordner(ordner: str) -> "dict[str, bytes]":
    ergebnis: "dict[str, bytes]" = {}
    for name in (SZENARIO, TABELLE):
        try:
            with open(os.path.join(ordner, "sce_sys", name), "rb") as datei:
                ergebnis[name] = datei.read(_HOECHSTENS)
        except OSError:
            continue
    return ergebnis


def _aus_paket(paket: str) -> "dict[str, bytes]":
    """Aus den Metadaten eines PS5-Pakets, ohne es zu entpacken. Ein PS4-Paket (nackter CNT) und ein Update-Paket ergeben nichts."""
    try:
        info = pkg_reader.read_pkg(paket)
        if info.fih is None:
            return {}
        ergebnis: "dict[str, bytes]" = {}
        for nummer, name in _EINTRAEGE.items():
            eintrag = info.find_entry(nummer)
            if eintrag is not None and 0 < eintrag.data_size <= _HOECHSTENS:
                daten = pkg_reader.read_entry_payload(paket, info, eintrag)
                if daten:
                    ergebnis[name] = daten
        return ergebnis
    except (OSError, ValueError, struct.error, OverflowError, pkg_reader.PkgParseError):
        return {}


def lesen(quelle: str) -> "dict[str, bytes]":
    """Die PlayGo-Dateien einer Quelle - Spielordner, ``.ffpkg``, ``.exfat``, ``.ffpfs``, ``.ffpfsc`` oder ``.pkg`` - als
    ``{Name klein: Inhalt}``. Entpackt nichts; was sich nicht lesen laesst, fehlt. Wirft nie."""
    quelle = str(quelle or "")
    if os.path.isdir(quelle):
        return _aus_ordner(quelle)
    endung = os.path.splitext(quelle)[1].lower()
    if endung == ".pkg":
        return _aus_paket(quelle)
    if endung in _ABBILDER:
        return programm_sdk.sce_sys_dateien_in_abbild(quelle, (SZENARIO, TABELLE))
    return {}


@dataclass(frozen=True)
class Befund:
    """Was die PlayGo-Dateien einer Quelle ueber das Spiel sagen (:func:`befund`)."""

    #: Das Merkmal, das wirklich vom Spiel kommt (``"sce_sys/playgo-scenario.json"``), oder ``""``.
    merkmal: str = ""
    #: PlayGo-Dateien liegen da, stammen aber nur vom Paketbau: Ob das Spiel PlayGo nutzt, sagen sie nicht. ``merkmal`` ist dann leer.
    nur_paketbau: bool = False
    #: Die Tabelle in der Quelle ist die eines Paketbaus, der keine Chunk-IDs kannte - fuer den naechsten ist das dasselbe wie gar keine.
    tabelle_zaehlt_nicht: bool = False


def befund(quelle: str, merkmal: str) -> Befund:
    """Das Urteil ueber die PlayGo-Dateien einer Quelle.

    ``merkmal`` ist, was die Dateiliste der Quelle ergab. Bei einem Ordner oder Abbild faellt es weg, wenn die Dateien nur vom Paketbau
    stammen. Bei einem ``.pkg`` stehen sie nicht in der Dateiliste (``merkmal`` ist dann leer); dort kommt es dazu, wenn die Metadaten des
    Pakets eine Angabe des Spiels tragen. So urteilen Aufgabe 7 ueber das Paket und Aufgabe 1 ueber den daraus entpackten Ordner gleich.
    """
    ist_paket = str(quelle or "").lower().endswith(".pkg") and not os.path.isdir(quelle)
    if bool(merkmal) == ist_paket:
        return Befund(merkmal)               # Ordner/Abbild ohne Merkmal - oder ein Paket, das die Datei selbst im Spiel traegt
    dateien = lesen(quelle)
    if nur_vom_paketbau(dateien):
        return Befund(nur_paketbau=True, tabelle_zaehlt_nicht=True)
    if ist_paket:
        merkmal = "sce_sys/" + SZENARIO if SZENARIO in dateien else ""
    return Befund(merkmal, tabelle_zaehlt_nicht=tabelle_ohne_chunk_ids(dateien.get(TABELLE, b"")))


def merkmal_des_spiels(quelle: str, merkmal: str) -> str:
    """Nur das Merkmal aus :func:`befund`."""
    return befund(quelle, merkmal).merkmal
