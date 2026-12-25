# -*- coding: utf-8 -*-
"""Die zwei Ablage-Mechaniken von ShadowMountPlus.

Zwischen 1.7 alpha6 und 1.7 alpha8 wurde umgebaut, und zwar so, dass eine
Ablage, die vorher richtig war, danach stillschweigend nicht mehr wirkt.
Das ist die teuerste Sorte Aenderung: Es gibt keine Fehlermeldung, das Spiel
startet einfach ohne die Ersatzbibliotheken.

**bis 1.7 alpha6** - die Ordner werden aus der laufenden Sandbox gelesen.
Alles, was in ``app0`` landet, zaehlt; ``fakelib2`` hat Vorrang vor
``fakelib``, und es wird immer nur *einer* von beiden eingehaengt. Globale
und spiel-eigene Bibliotheken werden als zwei unionfs-Schichten gestapelt.
Cache, Emulator-Dateien und AMPR-Download gibt es nicht.

**ab 1.7 alpha8** - feste Suchreihenfolge, erster Treffer gewinnt:

1. ``<scanpath>/backports/<TITLE_ID>/fakelib2/``
2. ``<scanpath>/backports/<TITLE_ID>/fakelib/``
3. ``<Spielquelle>/fakelib2/`` - erst wieder ab 1.7beta1, siehe unten
4. ``<Spielquelle>/fakelib/``

Statt zweier Schichten wird vorab ein Cache unter
``/data/shadowmount/cache/<TITLE_ID>/fakelib/`` zusammenkopiert. Ein
``fakelib2`` wird nie zusammengesetzt: Es wird allein eingehaengt - ohne
Cache, ohne globale fakelib, ohne Emulator-Dateien.

**Welcher Backport-Ordner** - der Suchpfad des Spiels zuerst, dann die
Reihenfolge der Suchpfade. Ab 1.7beta3 zuletzt immer noch
:data:`BACKPORT_RUECKFALL`, auch wenn eigene ``scanpath``-Eintraege ihn
nicht nennen (``get_backport_scan_path`` in ``sm_config_mount.c``; gemessen
am 01.10.2026, Commit f0d15ffc). Zum Spielesuchen kommt er damit nicht
hinzu. ``sm_fakelib.c`` aenderte sich in 1.7beta3 nur in der
Fehlerbehandlung - Reihenfolge, Cache und Emulator-Dateien wie in 1.7beta2.

**1.7beta4** (Diff zu beta3 gelesen am 04.10.2026): Reihenfolge und
Aufloesung (``resolve_game_fakelib_source_for_path``,
``resolve_backport_path_for_title``) unveraendert. Neu sind zwei Dinge, die
dieses Modell (noch) nicht abbildet: ``fakelib_exclude=<Title-ID>``
(wiederholbar, ``sm_config_mount.c``) schaltet fuer den Titel **jede**
fakelib ab - spiel-eigene, globale und Cache; und vor dem Start eines
installierten Pakets (``ppr_pfs``) loescht ``cleanup_ppr_backport_fakelib``
``libSceAmpr.sprx``, ``libScePlayGo.sprx`` und ``libkernel.sprx`` aus
``/data/homebrew/backports/<ID>/fakelib``. Abbilder sind davon nicht
betroffen.

**Der Spielordner je Fassung** - am Quelltext gemessen am 27.09.2026
(``sm_fakelib.c``, ``resolve_game_fakelib_source_for_path``): 1.7 alpha8
bis alpha13fix1 lasen dort **nur** ``fakelib``; ein ``fakelib2`` wurde ohne
Meldung uebergangen, der haeufigste Fehler beim Umstieg. Ab 1.7beta1 (das
Archiv "1.7" ist derselbe Commit) und in 1.7beta2 wird dort wieder **erst
``fakelib2``, dann ``fakelib``** gelesen - wie bis alpha6. Bis zum
28.09.2026 beschrieb dieses Modell noch den alpha8-Stand, und die Warnungen
beim Einbau nannten ein ``fakelib2`` im Spielordner "ignoriert", obwohl es
in der beiliegenden Fassung gewinnt. Den Namen ``fakelib`` lesen alle
Fassungen; deshalb wird dorthin abgelegt (``spiel_ablage``), obwohl
``spiel_ordner`` mit ``fakelib2`` beginnt. :data:`SPIELORDNER_JE_FASSUNG`
haelt die drei Stufen fest.

Die Angaben bis alpha8 stammen aus den beiden Anleitungen vom 22.08.2026,
die am Quellcode von alpha6 bzw. alpha8 geprueft wurden
(``src/sm_fakelib.c``, ``src/sm_config_mount.c``, ``src/sm_scan.c``,
``include/sm_paths.h``, ``config.ini.example``).
"""
from __future__ import annotations

import posixpath
from typing import Any, Iterable

from ps5_validator.utils.ini_config import ohne_bom
from ps5_validator.utils.shadowmount_config import werte_gleich

#: Die beiden Generationen.
ALT = "alt"
NEU = "neu"

#: Ordnernamen. Bewusst hier gespiegelt statt aus ps5_backport importiert:
#: Dieses Modul beschreibt fremdes Verhalten und soll sich nicht mit
#: aendern, wenn unser eigener Backport-Teil seine Namen anpasst.
FAKELIB = "fakelib"
FAKELIB2 = "fakelib2"

#: Was ShadowMount+ im **Spielordner** liest - je Fassung, in der Reihenfolge,
#: die entscheidet: Der erste vorhandene Ordner gilt, auch ein leerer
#: (``stat`` + ``S_ISDIR``, der Inhalt wird nicht angesehen).
#:
#: Die mittlere Stufe ist keine eigene Generation. Cache, Emulator-Dateien
#: und Backport-Ordner teilt sie mit ``NEU``; anders ist nur der Spielordner.
#: Gemessen: alpha6 ueber die Anleitung vom 22.08.2026, alpha8, alpha13fix1,
#: 1.7beta1 und 1.7beta2 am Quelltext (27.09.2026).
SPIELORDNER_JE_FASSUNG: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    (ALT, "bis 1.7 alpha6", (FAKELIB2, FAKELIB)),
    (NEU, "1.7 alpha8 bis alpha13fix1", (FAKELIB,)),
    (NEU, "ab 1.7beta1", (FAKELIB2, FAKELIB)),
)

#: Wo die Ablage stattfinden kann.
#:
#: ``ORT_SPIEL`` und ``ORT_BACKPORT`` betreffen ein einzelnes Spiel und
#: arbeiten mit einem ``fakelib``-Unterordner. ``ORT_GLOBAL`` und
#: ``ORT_EMUS`` sind feste Ordner auf der Konsole, in denen die Dateien
#: **direkt** liegen - dort gibt es keinen Unterordner.
ORT_SPIEL = "spiel"
ORT_BACKPORT = "backport"
ORT_GLOBAL = "global"
ORT_EMUS = "emus"

#: Feste Pfade auf der Konsole.
GLOBAL_STANDARD = "/data/shadowmount/fakelib"
EMUS_STANDARD = "/data/shadowmount/emus"
CACHE_ORDNER = "/data/shadowmount/cache"
CONFIG_PFAD = "/data/shadowmount/config.ini"
#: Ab 1.7beta3 der letzte Ort, an dem ein Backport-Ordner gesucht wird -
#: auch mit eigenen ``scanpath``-Eintraegen (``DEFAULT_BACKPORT_SCAN_PATH``).
BACKPORT_RUECKFALL = "/data/homebrew"

#: Ab hier legt ShadowMount+ das ``fakelib`` eines Backport-Ordners UEBER das ``fakelib`` des Spiels, statt nur den
#: Backport-Ordner zu lesen (Commit 1454763d vom 23.12.2026; ``init_cache_context`` und ``rebuild_fakelib_cache`` in
#: ``sm_fakelib.c``). Am Quelltext nachgesehen am 24.12.2026: 1.7beta13a und 1.7beta13b haben es noch nicht, 1.7beta14a ist
#: die erste veroeffentlichte Fassung damit.
BACKPORT_ZUSAMMEN_AB = "1.7beta14"

#: Dasselbe bei Kraken Mount: bis 0.6.2 zaehlte nur der Backport-Ordner, ab 0.6.3 liegt er ueber dem ``fakelib`` des Spiels
#: (``merges_game_lib`` in ``cache.rs``, Quelltext v0.6.3 gelesen am 25.12.2026). Es bindet Spiele nur ein, wenn ShadowMount+ nicht laeuft.
KRAKEN_ZUSAMMEN_AB = "0.6.3"


def backport_legt_zusammen(fassung: str = "", kraken: str = "") -> bool:
    """Zaehlen das ``fakelib`` des Backport-Ordners und das des Spiels zusammen - bei dem Einbinder, der auf der Konsole laeuft?

    Args:
        fassung: Was die Konsole als ``shadowmount_version`` nennt. Leer oder unlesbar heisst: unbekannt - dann gilt die
            Regel der Fassung, die dem Programm beiliegt (1.7beta14a, also ja).
        kraken: Die Fassung von Kraken Mount (``kraken_api.stand``). Zaehlt nur, wenn ShadowMount+ keine nennt.
    """
    from ps5_validator.utils import werkzeug_updates
    if not str(fassung or "").strip():
        schluessel = werkzeug_updates.fassungsschluessel(str(kraken or "").strip())
        return not schluessel or schluessel >= werkzeug_updates.fassungsschluessel(KRAKEN_ZUSAMMEN_AB)
    text = str(fassung or "").strip()
    eintrag = werkzeug_updates.werkzeug("shadowmountplus")
    if eintrag is not None:
        # Die Fassung 1.7beta13b traegt die vertippte Marke 1.17beta13b - als Zahl laege sie ueber jeder 1.7.
        text = dict(eintrag.marke_statt).get(text, text)
    schluessel = werkzeug_updates.fassungsschluessel(text)
    return not schluessel or schluessel >= werkzeug_updates.fassungsschluessel(BACKPORT_ZUSAMMEN_AB)


def backport_ordner_waehlen(title_id: str, namen: Iterable[str]) -> str:
    """Welchen Ordner unter ``<scanpath>/backports`` ShadowMount+ nimmt.

    Ab 1.7beta6 darf der Ordner hinter der Title-ID einen Zusatz tragen
    (``PPSA12345 Spielname``). Im selben Suchpfad gewinnt der Ordner, der
    genau ``<TITLE_ID>`` heisst; sonst der erste Name in Byte-Reihenfolge, der
    mit der ganzen Title-ID beginnt (``backport_name_matches_title``:
    ``strncmp``, also gross/klein beachtet). Dateien zaehlen nicht - der
    Aufrufer reicht nur Ordnernamen herein.

    Returns:
        Der Ordnername, oder ein leerer String ohne Treffer.
    """
    kennung = str(title_id or "").strip()
    if not kennung:
        return ""
    liste = [str(n) for n in namen if "/" not in str(n)]
    if kennung in liste:
        return kennung
    treffer = sorted((n for n in liste if n.startswith(kennung)),
                     key=lambda n: n.encode("utf-8"))
    return treffer[0] if treffer else ""
DEBUG_LOG = "/data/shadowmount/debug.log"

#: Schluessel, die es **nur** ab alpha8 gibt. Steht einer davon in der
#: config.ini.example der Konsole, laeuft dort die neue Fassung.
NUR_NEU_SCHLUESSEL = ("update_emulators", "emulators_path",
                      "auto_update_ampr", "ampr_update_url")

#: Erste Zeile der Ansicht, die ``shadowmount_config.ansicht`` aus einer config.ini im Format 2 baut (1.7beta12).
ANSICHT_FORMAT_2 = "# shadowmount-config-format: v2"

#: Log-Zeile, die es nur in der neuen Fassung gibt.
NUR_NEU_LOGZEILE = "using cache for"

#: Schluessel, die einen Ordner nennen. Ihr Standard ist eine Vorgabe, kein
#: Soll: Wer die Bibliotheken bewusst woanders ablegt, hat nichts falsch
#: gemacht. Bis zum 24.09.2026 galt ein eigener Pfad als Abweichung, und die
#: Automatik bot an, ihn auf den Standard "zu berichtigen" - abgelegt wurde
#: danach trotzdem am eigenen Ort, den ShadowMount+ nicht mehr ansah
#: (Durchsicht, U2-3).
PFAD_SCHLUESSEL = ("global_fakelib_path", "emulators_path")


GENERATIONEN: dict[str, dict[str, Any]] = {
    ALT: {
        "kennung": ALT,
        "gilt_fuer": "ShadowMountPlus bis einschließlich 1.7 alpha6",
        "nicht_fuer": "1.7 alpha8 und neuer",
        # Im Spielordner wirken beide, fakelib2 hat Vorrang.
        "spiel_ordner": (FAKELIB2, FAKELIB),
        # Abgelegt wird, was hier zuerst gelesen wird.
        "spiel_ablage": FAKELIB2,
        "spiel_fakelib2_wirkt": True,
        "backport_ordner": (FAKELIB2,),
        "backport_erlaubt": True,
        "orte": (ORT_BACKPORT, ORT_SPIEL, ORT_GLOBAL),
        "hat_cache": False,
        "hat_emus": False,
        "stapelt_schichten": True,
        "config_schluessel": (
            ("backport_fakelib", "1"),
            ("global_fakelib", "1"),
            ("global_fakelib_path", GLOBAL_STANDARD),
            ("global_fakelib_priority", "game"),
            ("global_fakelib_exclude", ""),
        ),
        "log_marken": (
            ("game libraries mounted for", "Spiel-fakelib aktiv"),
            ("global libraries mounted for", "Globale fakelib aktiv"),
            ("mount failed for", "Einhängen fehlgeschlagen, Stapel zurückgerollt"),
            ("global path unavailable for", "Globaler Pfad fehlt oder nicht lesbar"),
            ("global path is not a directory for", "Pfad zeigt auf eine Datei"),
            ("handoff active mount", "Spielwechsel, alter Mount wird abgeräumt"),
            ("unmount deferred for", "Ziel noch belegt (EBUSY)"),
        ),
    },
    NEU: {
        "kennung": NEU,
        "gilt_fuer": "ShadowMountPlus ab 1.7 alpha8",
        "nicht_fuer": "1.7 alpha6 und älter",
        # Im Spielordner seit 1.7beta1 wieder beide, fakelib2 zuerst. 1.7
        # alpha8 bis alpha13fix1 lasen dort nur fakelib (siehe
        # SPIELORDNER_JE_FASSUNG) - bis zum 28.09.2026 stand hier dieser
        # Zwischenstand, und fakelib2 galt als wirkungslos.
        "spiel_ordner": (FAKELIB2, FAKELIB),
        # Abgelegt wird trotzdem nach fakelib: Den Namen lesen alle
        # Fassungen, fakelib2 im Spielordner die Zwischenstufe nicht.
        "spiel_ablage": FAKELIB,
        "spiel_fakelib2_wirkt": True,
        "backport_ordner": (FAKELIB2, FAKELIB),
        "backport_erlaubt": True,
        "orte": (ORT_BACKPORT, ORT_SPIEL, ORT_GLOBAL, ORT_EMUS),
        "hat_cache": True,
        "hat_emus": True,
        "stapelt_schichten": False,
        "config_schluessel": (
            ("backport_fakelib", "1"),
            ("update_emulators", "1"),
            ("emulators_path", EMUS_STANDARD),
            ("auto_update_ampr", "0"),
            ("ampr_update_url", ""),
            ("global_fakelib", "1"),
            ("global_fakelib_path", GLOBAL_STANDARD),
            ("global_fakelib_priority", "game"),
            ("global_fakelib_exclude", ""),
        ),
        "log_marken": (
            ("using cache for", "Zusammengeführter Cache wird eingehängt"),
            ("cache updated for", "Cache neu gebaut"),
            ("cache current for", "Cache ist aktuell, kein Neubau"),
            ("combined cache unavailable", "Globale fakelib für diesen Start ausgelassen"),
            ("libraries mounted for", "Mount aktiv"),
            ("cache build failed", "Speicherplatz und Rechte prüfen"),
            ("cache publish failed", "Speicherplatz und Rechte prüfen"),
            ("global path unavailable", "Globaler Pfad fehlt"),
            ("global path is not a directory", "Globaler Pfad ist eine Datei"),
            ("handoff active mount", "Spielwechsel, alter Mount wird abgeräumt"),
            ("unmount deferred for", "Ziel noch belegt (EBUSY)"),
        ),
    },
}


def profil(generation: str,
           texte: "dict[str, str] | None" = None) -> dict[str, Any]:
    """Gibt das Profil einer Generation.

    Args:
        generation: ``ALT`` oder ``NEU``.
        texte: Vorlagen je Kennung. Mit ihnen kommen ``gilt_fuer`` und
            ``nicht_fuer`` übersetzt zurück - die beiden Felder stehen im
            Fenster von Aufgabe 7 als Geltungsbereich. Alles Übrige im
            Profil sind Pfade, Schlüsselnamen und Schalter und bleibt
            unangetastet.

    Raises:
        KeyError: Bei einer unbekannten Kennung - lieber laut scheitern als
            still die falsche Mechanik anwenden.
    """
    p = GENERATIONEN[generation]
    if not texte:
        return p
    # Eine Kopie: Das Modul-dict darf nicht sprachabhängig werden, sonst
    # trägt ein Fensteraufruf seine Sprache in den nächsten.
    uebersetzt = dict(p)
    uebersetzt["gilt_fuer"] = _satz(texte, "gen_%s_gilt_fuer" % generation)
    uebersetzt["nicht_fuer"] = _satz(texte, "gen_%s_nicht_fuer" % generation)
    return uebersetzt


def suchreihenfolge(generation: str) -> tuple[str, ...]:
    """Wonach ShadowMountPlus sucht - in der Reihenfolge, die entscheidet.

    Die beiden Generationen suchen grundverschieden, und das laesst sich
    nicht in dieselbe Form pressen:

    * **alt** kennt gar keine Pfadreihenfolge. Gelesen wird die laufende
      Sandbox, also ``app0`` - und dort liegen Spieldateien und
      Backport-Dateien laengst uebereinander, weil der Backport ueber das
      Spiel gelegt wird. Entschieden wird allein am Ordnernamen:
      ``fakelib2`` vor ``fakelib``.
    * **neu** geht eine feste Liste von Pfaden durch; der erste Treffer
      gewinnt, und der Spielordner steht darin ganz hinten - seit 1.7beta1
      wieder mit ``fakelib2`` vor ``fakelib`` (die Stufe alpha8 bis
      alpha13fix1 steht in :data:`SPIELORDNER_JE_FASSUNG`).
    """
    p = profil(generation)
    if generation == ALT:
        return tuple("app0/%s/  (aus dem Spiel oder aus dem Backport)" % name
                     for name in p["spiel_ordner"])
    wege = ["<scanpath>/backports/<TITLE_ID>/%s/" % name
            for name in p["backport_ordner"]]
    wege += ["<Spielquelle>/%s/" % name for name in p["spiel_ordner"]]
    return tuple(wege)


def ablageordner(generation: str, ort: str) -> str:
    """Der Ordnername, der an diesem Ort tatsaechlich wirkt.

    Args:
        generation: ``ALT`` oder ``NEU``.
        ort: ``ORT_SPIEL`` oder ``ORT_BACKPORT``.

    Returns:
        Der Ordnername, den man nehmen muss - nicht der, den man nehmen
        koennte. Im Backport-Ordner gewinnt der bevorzugte. Im Spielordner
        gilt ``spiel_ablage``, nicht der erste gelesene: Seit 1.7beta1 liest
        ``NEU`` dort zuerst ``fakelib2``, die Stufe alpha8 bis alpha13fix1
        uebergeht ihn aber - wer den ersten naehme, schriebe genau fuer diese
        Fassungen in einen Ordner, den sie nie ansehen.
    """
    p = profil(generation)
    if ort == ORT_BACKPORT:
        return p["backport_ordner"][0]
    if ort == ORT_SPIEL:
        return p["spiel_ablage"]
    if ort in (ORT_GLOBAL, ORT_EMUS):
        # Bewusst ein Fehler statt einer leeren Zeichenkette: Dort liegen
        # die Dateien direkt im konfigurierten Ordner. Wer hier einen Namen
        # bekaeme und ihn anhaengte, legte sie eine Ebene zu tief ab - und
        # ShadowMountPlus sieht nur die oberste.
        raise ValueError(
            "%r hat keinen Unterordner - die Dateien liegen direkt im "
            "konfigurierten Pfad (siehe ablageziel)." % (ort,))
    raise ValueError("unbekannter Ort: %r" % (ort,))


def _ablageziel_fest(generation: str, ort: str, *,
                     pfad: str = "",
                     texte: "dict[str, str] | None" = None) -> dict[str, Any]:
    """Die beiden festen Ordner auf der Konsole - global und Emulatoren.

    Beide sind in der ``config.ini`` verstellbar; steht dort ein anderer
    Pfad, gilt der. Deshalb nimmt diese Funktion ihn entgegen, statt den
    Standard zu erzwingen.
    """
    p = profil(generation)
    if ort == ORT_EMUS and not p["hat_emus"]:
        return {"pfad": "", "ordner": "", "wirkt": False, "empfohlen": False,
                "hinweis": _satz(texte, "ziel_emus_zu_alt",
                                 pfad=EMUS_STANDARD)}
    standard = GLOBAL_STANDARD if ort == ORT_GLOBAL else EMUS_STANDARD
    ziel = (str(pfad).strip() or standard).rstrip("/")

    if ort == ORT_GLOBAL:
        kennung = "ziel_global_alt" if generation == ALT else "ziel_global_neu"
        return {"pfad": ziel, "ordner": "", "wirkt": True, "empfohlen": True,
                "hinweis": _satz(texte, kennung)}

    # Emulator-Dateien. Die entscheidende Einschraenkung steht in
    # sm_fakelib.c (copy_emulator_files_to_cache): Bevor eine Datei aus
    # emulators_path in den Cache kommt, wird geprueft, ob es sie im
    # Spiel-fakelib ueberhaupt gibt - sonst wird sie uebersprungen.
    return {"pfad": ziel, "ordner": "", "wirkt": True, "empfohlen": True,
            "hinweis": _satz(texte, "ziel_emus")}


def ablageziel(generation: str, ort: str, *, wurzel: str = "",
               title_id: str = "", scanpath: str = "",
               pfad: str = "",
               texte: "dict[str, str] | None" = None) -> dict[str, Any]:
    """Rechnet aus, wohin die Bibliotheken gehoeren.

    Args:
        generation: ``ALT`` oder ``NEU``.
        ort: ``ORT_SPIEL``, ``ORT_BACKPORT``, ``ORT_GLOBAL`` oder
            ``ORT_EMUS``.
        wurzel: Spielordner - lokaler Pfad oder Pfad auf der Konsole.
        title_id: Nur fuer ``ORT_BACKPORT`` noetig.
        scanpath: Nur fuer ``ORT_BACKPORT`` noetig, z. B. ``/data/homebrew``.
        pfad: Nur fuer ``ORT_GLOBAL`` und ``ORT_EMUS`` - der in der
            ``config.ini`` eingetragene Ordner. Leer heisst: der Standard.

    Returns:
        ``{"pfad": str, "ordner": str, "wirkt": bool, "empfohlen": bool,
        "hinweis": str}`` - ``hinweis`` ist leer, wenn nichts zu sagen ist.
        ``ordner`` ist bei den festen Orten leer, weil es dort keinen
        Unterordner gibt.
    """
    if ort in (ORT_GLOBAL, ORT_EMUS):
        return _ablageziel_fest(generation, ort, pfad=pfad, texte=texte)

    ordner = ablageordner(generation, ort)

    if ort == ORT_BACKPORT:
        if not (title_id and scanpath):
            # Ein Programmierfehler, kein Anwenderfall - dieser Satz landet
            # nirgends im Fenster und bleibt deshalb deutsch.
            raise ValueError("Backport-Ablage braucht title_id und scanpath")
        pfad = posixpath.join(scanpath.rstrip("/"), "backports", title_id, ordner)
        kennung = ("ziel_backport_neu" if generation == NEU
                   else "ziel_backport_alt")
        return {"pfad": pfad, "ordner": ordner, "wirkt": True,
                "empfohlen": True, "hinweis": _satz(texte, kennung)}

    # Ablage im Spielordner.
    trenner = "/" if "/" in str(wurzel) or not wurzel else "\\"
    pfad = "%s%s%s" % (str(wurzel).rstrip("/\\"), trenner, ordner)
    empfohlen = generation != NEU
    kennung = "ziel_spiel_neu" if generation == NEU else "ziel_spiel_alt"
    return {"pfad": pfad, "ordner": ordner, "wirkt": True,
            "empfohlen": empfohlen,
            "hinweis": _satz(texte, kennung, fakelib=FAKELIB,
                             fakelib2=FAKELIB2)}


#: Die Beanstandungen als Vorlagen, damit die Oberfläche sie übersetzen kann.
#:
#: Dieses Modul darf ``i18n`` nicht importieren – es soll ohne die Oberfläche
#: benutzbar bleiben. Bis zum 05.09.2026 gab :func:`beanstandungen` deshalb
#: **fest deutsche Sätze** zurück, und die landeten unübersetzt im Protokoll
#: und in der Kollisionswarnung: Auf Englisch stand dort deutscher Text.
#:
#: Wer eigene Formulierungen will, reicht sie als ``texte`` herein – dasselbe
#: Muster wie in ``pkg_merger.MELDUNGEN``.
MELDUNGEN: dict[str, str] = {
    # Bis zum 28.09.2026 hiessen die beiden ersten "spiel_fakelib2_wirkungslos"
    # ("ab 1.7 alpha8 ignoriert") und "spiel_beide_alt" - der alpha8-Stand.
    "spiel_nur_fakelib2":
        "Im Spielordner liegt {fakelib2!r}. Er gewinnt bis 1.7 alpha6 und "
        "wieder ab 1.7beta1 - ein {fakelib!r} daneben bliebe dann ungenutzt; "
        "ab 1.7beta1 kommen zudem weder globale fakelib noch "
        "Emulator-Dateien dazu. 1.7 alpha8 bis alpha13fix1 übergehen ihn "
        "ganz. In jeder Fassung wirksam: umbenennen nach {fakelib!r}.",
    "spiel_beide":
        "Beide Ordner vorhanden: {fakelib2!r} gewinnt, der Inhalt von "
        "{fakelib!r} bleibt ungenutzt - auch wenn {fakelib2!r} leer ist. So "
        "liest ShadowMount+ bis 1.7 alpha6 und wieder ab 1.7beta1; nur 1.7 "
        "alpha8 bis alpha13fix1 nehmen umgekehrt {fakelib!r}.",
    "spiel_keiner_wirkt":
        "Keiner der gefundenen Ordner wirkt an dieser Stelle. "
        "Wirksam wäre: {wirksam}.",
    "backport_nur":
        "Im Backport-Ordner wirkt nur: {wirksam}.",
    "backport_beide_neu":
        "Beide Ordner vorhanden: {fakelib2!r} steht in der Suchreihenfolge "
        "vor {fakelib!r} und gewinnt.",
    "global_unterordner":
        "Im globalen Ordner liegt ein Unterordner {ordner!r}. Dort gehören "
        "die Bibliotheken direkt hinein - ein Unterordner wird mitkopiert, "
        "aber nicht eingehängt.",
    "emus_nicht_gelesen":
        "Diese Fassung liest {pfad} nicht - der Ordner bleibt wirkungslos.",
    "emus_unterordner":
        "Im Emulator-Ordner liegt ein Unterordner {ordner!r}. Verglichen "
        "werden nur Dateien direkt darin.",
    # ---- Ab hier: nachgetragen am 06.09.2026 ----
    # Bis dahin deckte das Muster nur beanstandungen(). Alles Übrige gab
    # feste deutsche Sätze zurück, und für jeden dieser Sätze wurde die
    # Kette bis zum Bildschirm nachverfolgt: Sie stehen im Fenster von
    # Aufgabe 7 (Geltungsbereich, Ablageziel, erkannte Fassung,
    # Stolperfallen) – auch dann, wenn das Programm auf Englisch läuft.
    #
    # Nicht aufgenommen sind die Prosa in ``log_marken``,
    # ``schichtreihenfolge`` und ``suchreihenfolge``: Die Oberfläche ruft
    # sie nirgends auf, ihr Text erreicht den Bildschirm also nie.
    "gen_alt_gilt_fuer": "ShadowMountPlus bis einschließlich 1.7 alpha6",
    "gen_alt_nicht_fuer": "1.7 alpha8 und neuer",
    "gen_neu_gilt_fuer": "ShadowMountPlus ab 1.7 alpha8",
    "gen_neu_nicht_fuer": "1.7 alpha6 und älter",
    "ziel_emus_zu_alt":
        "Emulator-Dateien gibt es erst ab 1.7 alpha8. Die ältere Fassung "
        "liest {pfad} gar nicht.",
    "ziel_global_alt":
        "Wird als zweite Schicht über das Spiel gelegt und gilt für jedes "
        "erfasste Spiel. Bei gleichem Dateinamen entscheidet "
        "global_fakelib_priority - voreingestellt gewinnt die Datei des "
        "Spiels.",
    "ziel_global_neu":
        "Wird vollständig in den Cache kopiert und gilt für jedes erfasste "
        "Spiel. Bei gleichem Dateinamen entscheidet global_fakelib_priority "
        "- voreingestellt gewinnt die Datei des Spiels.",
    "ziel_emus":
        "Ersetzt nur Dateien, die im fakelib des Spiels schon liegen - neue "
        "Namen werden übersprungen. Für ein Spiel ohne libSceAmpr.sprx "
        "bringt dieser Weg allein nichts.",
    "ziel_backport_neu":
        "Erster Treffer der Suchreihenfolge - das Spiel bleibt unberührt.",
    "ziel_backport_alt":
        "Der Backport wird über das Spiel gelegt und erscheint dadurch "
        "ebenfalls in app0.",
    "ziel_spiel_neu":
        "Abgelegt wird nach {fakelib!r} - diesen Namen lesen alle Fassungen. "
        "Ein {fakelib2!r} daneben gewinnt ab 1.7beta1 und lässt {fakelib!r} "
        "ungenutzt; 1.7 alpha8 bis alpha13fix1 übergehen ihn. Empfohlen ist "
        "die Ablage als Backport.",
    "ziel_spiel_alt":
        "{fakelib2!r} hat Vorrang vor {fakelib!r}; es wird immer nur einer "
        "von beiden eingehängt.",
    "beleg_config_nennt": "config.ini nennt {schluessel}",
    "beleg_config_format2": "config.ini hat Abschnitte (Format ab 1.7beta12)",
    "beleg_config_keine_neuen":
        "config.ini nennt keinen der neuen Schlüssel – nur ein Hinweis: Nach "
        "einem Update bleibt die alte Datei stehen",
    "beleg_cache_da": "{ordner}/ existiert",
    "beleg_log_zeile": "debug.log enthält {zeile!r}",
    "falle_ein_spiel":
        "Nur ein Spiel gleichzeitig - beim Wechsel wird der alte Mount "
        "zuerst abgeräumt; scheitert das, bekommt das neue Spiel keine "
        "fakelib.",
    "falle_config_nicht_aendern":
        "Die config.ini nicht während des Spiels ändern - bis ShadowMount+ 1.7 "
        "alpha13fix1 entfernt jede Änderung an einem fakelib-Schlüssel sofort "
        "alle Overlays; ab 1.7beta1 greifen die neuen Werte erst beim nächsten "
        "Spielstart.",
    "falle_common_lib":
        "Ohne common/lib in der Sandbox passiert nichts - stiller Abbruch "
        "ohne Meldung.",
    "falle_backpork":
        "Das BackPork-Payload muss aus sein; Parallelbetrieb kollidiert.",
    "falle_sandbox_nummer":
        "Bei mehreren Sandboxen <TITLE_ID>_NNN gewinnt die höchste Nummer; "
        "alte Reste stören nicht.",
    "falle_cache_als_global":
        "Der Cache-Ordner darf nicht als global_fakelib_path gesetzt werden "
        "- das wird abgelehnt.",
    "falle_kommentar_veraltet":
        "Der Kommentar über backport_fakelib in der mitgelieferten "
        "config.ini.example beschreibt noch das alte app0-Verhalten und ist "
        "stehengeblieben.",
}


def _satz(texte: "dict[str, str] | None", kennung: str, **werte) -> str:
    """Eine Vorlage, übersetzt wenn möglich.

    Fehlt die Kennung in ``texte`` oder ist ihre Vorlage unbrauchbar, gilt
    die eingebaute aus :data:`MELDUNGEN`. Eine kaputte Übersetzung darf die
    Auskunft nicht sprengen.
    """
    vorlage = (texte or {}).get(kennung) or MELDUNGEN[kennung]
    try:
        return vorlage.format(**werte)
    except (KeyError, IndexError, ValueError):
        return MELDUNGEN[kennung].format(**werte)


def beanstandungen(generation: str, ort: str,
                   vorhandene_ordner: "list[str] | tuple[str, ...]",
                   texte: "dict[str, str] | None" = None) -> list[str]:
    """Prueft eine bestehende Ablage und meldet, was nicht wirkt.

    Args:
        generation: ``ALT`` oder ``NEU``.
        ort: Wo die Ordner liegen.
        vorhandene_ordner: Die dort gefundenen Ordnernamen.
        texte: Vorlagen je Kennung; fehlt eine, gilt die aus
            :data:`MELDUNGEN`. So kann die Oberfläche übersetzen, ohne dass
            dieses Modul ``i18n`` kennt.

    Returns:
        Fertige Beanstandungen; leere Liste, wenn alles wirkt.
    """
    vorlagen = dict(MELDUNGEN)
    if texte:
        vorlagen.update({k: v for k, v in texte.items() if v})

    def _satz(kennung: str, **werte) -> str:
        try:
            return vorlagen[kennung].format(**werte)
        except (KeyError, IndexError, ValueError):
            # Eine unbrauchbare Vorlage darf die Prüfung nicht sprengen -
            # dann lieber der eingebaute Satz.
            return MELDUNGEN[kennung].format(**werte)

    da = {str(n).strip().lower() for n in vorhandene_ordner if str(n).strip()}
    p = profil(generation)
    meldungen: list[str] = []

    if ort == ORT_SPIEL:
        wirksam = set(p["spiel_ordner"])
        if FAKELIB2 in da and FAKELIB in da:
            # Fuer beide Generationen derselbe Satz, Wort fuer Wort:
            # fakelib2 gewinnt bis alpha6 und wieder ab 1.7beta1, nur die
            # Zwischenstufe nimmt fakelib. _ampr_ablage_pruefen fragt beide
            # ab und zeigt ihn so nur einmal.
            meldungen.append(_satz("spiel_beide",
                                   fakelib2=FAKELIB2, fakelib=FAKELIB))
        elif FAKELIB2 in da and generation == NEU:
            # Allein wirkt es in beiden Generationen - nur nicht in der
            # Zwischenstufe alpha8 bis alpha13fix1. Und wer danach nach
            # fakelib ablegt, legt neben einen Ordner, der gewinnt.
            meldungen.append(_satz("spiel_nur_fakelib2",
                                   fakelib2=FAKELIB2, fakelib=FAKELIB))
        if da and not (da & wirksam):
            meldungen.append(_satz("spiel_keiner_wirkt",
                                   wirksam=", ".join(sorted(wirksam))))
    elif ort == ORT_BACKPORT:
        wirksam = set(p["backport_ordner"])
        if da and not (da & wirksam):
            meldungen.append(_satz("backport_nur",
                                   wirksam=", ".join(sorted(wirksam))))
        if generation == NEU and FAKELIB in da and FAKELIB2 in da:
            meldungen.append(_satz("backport_beide_neu",
                                   fakelib2=FAKELIB2, fakelib=FAKELIB))
    elif ort == ORT_GLOBAL:
        if FAKELIB in da or FAKELIB2 in da:
            meldungen.append(_satz(
                "global_unterordner",
                ordner=FAKELIB if FAKELIB in da else FAKELIB2))
    elif ort == ORT_EMUS:
        if not p["hat_emus"]:
            meldungen.append(_satz("emus_nicht_gelesen", pfad=EMUS_STANDARD))
        if FAKELIB in da or FAKELIB2 in da:
            meldungen.append(_satz(
                "emus_unterordner",
                ordner=FAKELIB if FAKELIB in da else FAKELIB2))
    else:
        raise ValueError("unbekannter Ort: %r" % (ort,))
    return meldungen


def orte(generation: str) -> tuple[dict[str, Any], ...]:
    """Die Ablagewege dieser Fassung - in der Reihenfolge der Anleitung.

    Args:
        generation: ``ALT`` oder ``NEU``.

    Returns:
        Je Weg ``{"kennung", "standardpfad", "nur_konsole", "pro_spiel",
        "ersetzt_nur"}``:

        * ``nur_konsole`` - der Pfad liegt auf der Konsole und laesst sich
          nicht durch einen Ordner am Rechner ersetzen.
        * ``pro_spiel`` - der Weg betrifft ein einzelnes Spiel.
        * ``ersetzt_nur`` - es werden nur Dateien ersetzt, die im fakelib
          des Spiels schon liegen (gilt allein fuer die Emulator-Dateien).
    """
    p = profil(generation)
    beschreibung = {
        ORT_BACKPORT: dict(standardpfad="<scanpath>/backports/<TITLE_ID>/",
                           nur_konsole=False, pro_spiel=True,
                           ersetzt_nur=False),
        ORT_SPIEL: dict(standardpfad="<Spielordner>/",
                        nur_konsole=False, pro_spiel=True, ersetzt_nur=False),
        ORT_GLOBAL: dict(standardpfad=GLOBAL_STANDARD,
                         nur_konsole=True, pro_spiel=False, ersetzt_nur=False),
        ORT_EMUS: dict(standardpfad=EMUS_STANDARD,
                       nur_konsole=True, pro_spiel=False, ersetzt_nur=True),
    }
    ergebnis = []
    for kennung in p["orte"]:
        eintrag = dict(beschreibung[kennung])
        eintrag["kennung"] = kennung
        ergebnis.append(eintrag)
    return tuple(ergebnis)


def config_schluessel_fuer(generation: str, ort: str) -> tuple[str, ...]:
    """Welche config.ini-Schluessel dieser Weg braucht, um ueberhaupt zu wirken.

    Ohne sie legt man Dateien richtig ab und es passiert trotzdem nichts -
    genau die Sorte Fehler, die keine Meldung erzeugt.
    """
    if ort == ORT_GLOBAL:
        return ("global_fakelib", "global_fakelib_path")
    if ort == ORT_EMUS:
        if not profil(generation)["hat_emus"]:
            return ()
        return ("update_emulators", "emulators_path")
    return ("backport_fakelib",)


#: Was ShadowMount+ **ohne Eintrag** tut (``config.ini.example`` 1.7beta12: ``update_enabled = on``, ``auto_update_ampr = off``).
NG_VORGABE = {"update_emulators": "1", "auto_update_ampr": "0"}
#: Zusatz an ``ist``, wenn ein fehlender Eintrag auf der Vorgabe laeuft (:func:`ng_abweichungen`). Die Oberflaeche erkennt ihn
#: daran und zeigt ihn uebersetzt (``amprgen.zustand_vorgabe``).
NG_VORGABE_ZUSATZ = " (Vorgabe)"


def ng_config_soll(ort: str) -> dict[str, str]:
    """Wie ``update_emulators`` und ``auto_update_ampr`` stehen muessen, damit ShadowMount+ ``ampr-emu-ng`` nicht ueberschreibt.

    Nutzerwunsch 16.11.2026 (``config.ini.example``, README und ``src/sm_ampr_updater.c`` der Fassung 1.7beta12 gelesen: der
    Updater legt die geladene Datei als ``libSceAmpr.sprx`` im ``emulators_path`` ab):

    * ``update_emulators=1`` - die **Vorgabe** - ersetzt beim Spielstart die gleichnamige Datei im fakelib durch die aus dem
      Emulator-Ordner, also auch eine NG-Datei. Deshalb ``0``. Liegt die NG-Datei selbst im Emulator-Ordner (``ORT_EMUS``),
      ist ``1`` dagegen der Weg, auf dem sie ins Spiel kommt.
    * ``auto_update_ampr=1`` holt nach dem Start und danach alle vier Stunden drakmors ``libSceAmpr.sprx`` von GitHub und legt
      sie in den Emulator-Ordner - dort ueberschriebe sie die NG-Datei. Immer ``0``.

    Args:
        ort: Wohin die NG-Datei abgelegt wird (``ORT_*``).
    """
    return {"update_emulators": "1" if ort == ORT_EMUS else "0", "auto_update_ampr": "0"}


def ng_abweichungen(werte: "dict[str, Any]", ort: str) -> list[tuple[str, str, str]]:
    """Was in der config.ini fuer ``ampr-emu-ng`` umzustellen ist: ``(Schluessel, ist, soll)``.

    Anders als bei den uebrigen Schluesseln der Einrichtung zaehlt hier auch ein **fehlender** (oder leerer) Eintrag: Er laeuft
    auf der eingebauten Vorgabe, und die ist bei ``update_emulators`` genau die falsche. ``ist`` lautet dann ``1 (Vorgabe)``.

    Args:
        werte: Die Schluessel der config.ini in den Namen bis 1.7beta11 (bei Format 2 die Ansicht, siehe ``shadowmount_config``).
        ort: Wohin die NG-Datei abgelegt wird (``ORT_*``).
    """
    ergebnis: list[tuple[str, str, str]] = []
    for schluessel, soll in ng_config_soll(ort).items():
        roh = str(werte.get(schluessel, "") or "").strip()
        ist = roh or NG_VORGABE[schluessel]
        if not werte_gleich(ist, soll):
            ergebnis.append((schluessel, ist if roh else ist + NG_VORGABE_ZUSATZ, soll))
    return ergebnis


def generation_erkennen(*, config_text: str = "", cache_ordner_da: bool | None = None,
                        log_text: str = "",
                        texte: "dict[str, str] | None" = None) -> dict[str, Any]:
    """Bestimmt aus drei Anzeichen, welche Fassung auf der Konsole laeuft.

    Jedes Anzeichen allein genuegt laut beiden Anleitungen. Widersprechen
    sie sich, wird das gemeldet statt stillschweigend eines zu waehlen.

    Args:
        config_text: Inhalt der config.ini oder config.ini.example.
        cache_ordner_da: Ob ``/data/shadowmount/cache/`` existiert. ``None``
            heisst "nicht nachgesehen" - fehlender Cache beweist nichts,
            er entsteht erst bei Bedarf.
        log_text: Inhalt von debug.log.

    Returns:
        ``{"generation": ALT|NEU|"", "belege": [...], "widerspruch": bool}``.
        Ein Beleg mit leerer Kennung ist nur ein Hinweis - er wird gezeigt,
        entscheidet aber nichts.
    """
    belege: list[tuple[str, str]] = []

    format_2 = ANSICHT_FORMAT_2 in (config_text or "")
    if format_2:
        # Ab 1.7beta12 (config.ini mit Abschnitten, vom Programm als Ansicht in den alten Schluesseln gelesen).
        belege.append((NEU, _satz(texte, "beleg_config_format2")))

    gefunden = [s for s in NUR_NEU_SCHLUESSEL if s in (config_text or "")]
    if gefunden:
        belege.append((NEU, _satz(texte, "beleg_config_nennt",
                                  schluessel=", ".join(gefunden))))
    elif config_text and not format_2:
        # Nicht bei der Ansicht im Format 2 (Marke oben): Die entsteht nur aus
        # einer Datei mit Abschnitten oder - bei gemerktem Format 2 - aus einer
        # ohne aktive Zeile bzw. ohne config.ini. Eine stehengebliebene flache
        # Datei liest das Programm als Format 1, ohne Marke. Der Hinweis auf
        # sie widersprach dort dem Beleg darueber (Pruefung 04.12.2026).
        # Nur ein Hinweis, kein Beleg fuer ALT: ShadowMount+ legt seine
        # config.ini nur an, wenn keine da ist. Nach dem Umstieg auf alpha8
        # bleibt die alte stehen - bis zum 24.09.2026 hiess das "ALT", und
        # die Automatik riet zum Abbruch oder zur alten Ablage, die die neue
        # Fassung ohne Meldung ignoriert (Durchsicht, U2-2).
        belege.append(("", _satz(texte, "beleg_config_keine_neuen")))

    if cache_ordner_da is True:
        belege.append((NEU, _satz(texte, "beleg_cache_da",
                                  ordner=CACHE_ORDNER)))
    # cache_ordner_da is False beweist nichts - der Cache entsteht erst,
    # wenn er gebraucht wird. Deshalb kein Beleg fuer ALT.

    if log_text and NUR_NEU_LOGZEILE in log_text:
        belege.append((NEU, _satz(texte, "beleg_log_zeile",
                                  zeile=NUR_NEU_LOGZEILE)))

    kennungen = {k for k, _ in belege if k}
    if not kennungen:
        return {"generation": "", "belege": belege, "widerspruch": False}
    if len(kennungen) > 1:
        return {"generation": "", "belege": belege, "widerspruch": True}
    return {"generation": kennungen.pop(), "belege": belege,
            "widerspruch": False}


def rangfolge(generation: str, prioritaet: str = "game") -> tuple[str, ...]:
    """In welcher Reihenfolge gleiche Dateinamen gewinnen.

    Args:
        generation: ``ALT`` oder ``NEU``.
        prioritaet: Wert von ``global_fakelib_priority`` - ``game`` oder
            ``global``.

    Returns:
        Von "verliert" nach "gewinnt" gelesen ist es die Einhaengereihenfolge;
        die Liste hier steht in der Reihenfolge, in der die Anleitungen sie
        nennen: was zuerst steht, setzt sich durch.
    """
    global_gewinnt = str(prioritaet).strip().lower() == "global"
    if generation == ALT:
        # Zwei Schichten: zuletzt eingehaengt liegt oben.
        return (("globale fakelib", "Spiel-fakelib") if global_gewinnt
                else ("Spiel-fakelib", "globale fakelib"))
    # Neue Fassung: alles wird in einen Cache kopiert.
    if global_gewinnt:
        return ("globale fakelib", "Emulator-Dateien", "Spiel-fakelib")
    return ("Emulator-Dateien", "Spiel-fakelib", "globale fakelib")


def cache_pfad(title_id: str) -> str:
    """Wohin die neue Fassung den zusammengefuehrten Cache legt."""
    return posixpath.join(CACHE_ORDNER, title_id, FAKELIB)


#: Der Dateiname der AMPR-EMU-Bibliothek. An genau diesem Namen haengen
#: der Mitschnitt, die Emulator-Dateien und der Vergleich mit der globalen
#: fakelib.
AMPR_BIBLIOTHEK = "libSceAmpr.sprx"

#: Was ShadowMount+ als "aus" liest. Die Anleitung nennt als Werte 1/0,
#: true/false, yes/no, on/off.
AUS_WERTE = ("0", "false", "no", "off")

#: Wodurch eine Bibliothek im eingehaengten Ordner verdraengt werden kann.
VERDRAENGT_EMUS = "emus"
VERDRAENGT_GLOBAL = "global"

#: Ab 1.7beta4: ``fakelib_exclude=<TITLE_ID>`` (wiederholbar, bis 128 Zeilen)
#: schaltet fuer den Titel **jede** fakelib ab - die des Spiels, fakelib2,
#: Backport, globale und den Cache (Diff 1.7beta3...1.7beta4, 04.10.2026).
#: Nicht zu verwechseln mit ``global_fakelib_exclude``, das den Titel nur von
#: der globalen fakelib ausnimmt. Die alte Fassung kennt den Schluessel nicht.
FAKELIB_AUSSCHLUSS = "fakelib_exclude"

#: Ab 1.7beta5: ``fakelib_mode=<ID>:default|full|emulators|disabled`` je Titel
#: und ``fakelib_default_mode=full|emulators|disabled`` fuer alle ohne eigenen
#: Eintrag (Vorgabe ``full``). ``fakelib_exclude`` gilt dort als alter Name fuer
#: ``disabled``; der zuletzt gueltige Eintrag eines Titels gewinnt, gleich
#: welcher der beiden Schluessel (README 1.7beta5fix1, 12.10.2026).
FAKELIB_MODUS = "fakelib_mode"
FAKELIB_STANDARD_MODUS = "fakelib_default_mode"
FAKELIB_MODI = ("full", "emulators", "disabled")


def _kennungen(wert: str) -> "list[str]":
    return [t.strip().upper() for t in
            wert.replace(";", " ").replace(",", " ").split() if t.strip()]


def fakelib_aus_eintrag(config_text: str, title_id: str) -> str:
    """Schaltet die config.ini fuer den Titel jede fakelib ab?

    Gibt den wirksamen Eintrag als Text zurueck (z. B. ``fakelib_exclude=ID``,
    ``fakelib_mode=ID:disabled`` oder ``fakelib_default_mode=disabled``),
    sonst einen leeren Text. Auskommentierte Zeilen zaehlen nicht, eine Byte-Order-Mark am Anfang auch nicht
    (``ini_config.ohne_bom``, seit 04.12.2026 - vorher galt ein Eintrag in der ersten Zeile einer solchen Datei nicht).
    """
    kennung = (title_id or "").strip().upper()
    if not (config_text and kennung):
        return ""
    eigener = ""         # wirksamer Eintrag nur dieses Titels ("" = keiner / default)
    eigener_modus = False  # gibt es einen eigenen Eintrag mit full/emulators?
    standard = ""
    for rohzeile in ohne_bom(config_text).splitlines():
        zeile = rohzeile.strip()
        if not zeile or zeile.startswith(("#", ";")) or "=" not in zeile:
            continue
        schluessel, _, wert = zeile.partition("=")
        schluessel, wert = schluessel.strip(), wert.strip()
        if schluessel == FAKELIB_AUSSCHLUSS:
            if kennung in _kennungen(wert):
                eigener = "%s=%s" % (FAKELIB_AUSSCHLUSS, kennung)
                eigener_modus = False
        elif schluessel == FAKELIB_MODUS:
            ziel, _, modus = wert.partition(":")
            if ziel.strip().upper() != kennung:
                continue
            modus = modus.strip().lower()
            if modus == "disabled":
                eigener = "%s=%s:disabled" % (FAKELIB_MODUS, kennung)
                eigener_modus = False
            elif modus in FAKELIB_MODI:
                eigener, eigener_modus = "", True
            elif modus == "default":
                eigener, eigener_modus = "", False
        elif schluessel == FAKELIB_STANDARD_MODUS:
            modus = wert.lower()
            if modus in FAKELIB_MODI:
                standard = ("%s=disabled" % FAKELIB_STANDARD_MODUS
                            if modus == "disabled" else "")
    if eigener:
        return eigener
    return "" if eigener_modus else standard


def schalter_an(werte: "dict[str, str]", schluessel: str,
                vorgabe: bool = True) -> bool:
    """Steht ein Schalter der config.ini wirksam auf "an"?

    Ein fehlender oder leerer Schluessel ist keine Abweichung: ShadowMount+
    liefert seine config.ini auskommentiert aus und laeuft dann auf seinen
    eingebauten Vorgaben (siehe ``config_schluessel`` der Profile).
    """
    roh = str(werte.get(schluessel, "") or "").strip().lower()
    if not roh:
        return vorgabe
    return roh not in AUS_WERTE


def aufnahme_ablage(generation: str, *, backport=(), spiel=()) -> dict[str, Any]:
    """Wohin eine Aufnahme-Bibliothek muss, damit ShadowMount+ sie wirklich laedt.

    Anders als :func:`ablageziel` (die *eine* Ablage, die in jeder Fassung
    wirkt) geht es hier um einen Ordner, den es **schon gibt**: Liegt dort
    bereits ein eingehaengter fakelib-Ordner, muss die Bibliothek genau in
    diesen - eine zweite Ablage daneben bliebe ungenutzt. Der erste vorhandene
    Ordner gewinnt, auch ein leerer (Abschnitt 02 der Anleitung).

    Weil sich 1.7 alpha8 bis alpha13fix1 und 1.7beta1+ im Spielordner
    unterscheiden (:data:`SPIELORDNER_JE_FASSUNG`) und die Fassung sich nur in
    ihrer Generation erkennen laesst, nennt das Ergebnis bei ``fakelib2`` UND
    ``fakelib`` im Spielordner **beide** - so liegt die Bibliothek in dem, den
    die laufende Fassung nimmt.

    Args:
        generation: ``ALT``, ``NEU`` oder ``""`` (nicht erkannt - dann gilt
            ``NEU``, die Fassung aller aktuellen Veroeffentlichungen).
        backport: Die Unterordner (``fakelib2``/``fakelib``) im
            Backport-Ordner ``<scanpath>/backports/<TITLE_ID>/``, den
            ShadowMount+ fuer diesen Titel nimmt; leer, wenn es keinen gibt.
        spiel: Die Unterordner im Spielordner.

    Returns:
        ``{"ort": ORT_BACKPORT|ORT_SPIEL, "ordner": (namen, ...),
        "anlegen": name|"", "verdraengbar": (VERDRAENGT_..., ...)}`` -
        ``anlegen`` nennt einen Ordner, den es noch nicht gibt;
        ``verdraengbar`` sagt, ob Emulator-Dateien oder die globale fakelib
        die Bibliothek im eingehaengten Ordner ersetzen koennen (ein
        ``fakelib2`` wird in der neuen Fassung allein eingehaengt, dort
        nicht).
    """
    gen = generation if generation in GENERATIONEN else NEU
    bp = {str(n).strip().lower() for n in backport if str(n).strip()}
    sp = {str(n).strip().lower() for n in spiel if str(n).strip()}
    zusammengesetzt = ((VERDRAENGT_EMUS, VERDRAENGT_GLOBAL) if gen == NEU
                       else (VERDRAENGT_GLOBAL,))
    # In der alten Fassung liegt die globale fakelib als zweite Schicht auch
    # ueber einem fakelib2 - allein eingehaengt wird es erst ab alpha8.
    allein = () if gen == NEU else (VERDRAENGT_GLOBAL,)

    if FAKELIB2 in bp:
        return {"ort": ORT_BACKPORT, "ordner": (FAKELIB2,), "anlegen": "",
                "verdraengbar": allein}
    if FAKELIB in bp and gen == NEU:
        # Die alte Fassung liest im Backport-Ordner nur fakelib2.
        return {"ort": ORT_BACKPORT, "ordner": (FAKELIB,), "anlegen": "",
                "verdraengbar": zusammengesetzt}
    if FAKELIB2 in sp and FAKELIB in sp:
        if gen == NEU:
            # 1.7beta1+ nimmt fakelib2 (allein), alpha8 bis alpha13fix1
            # nehmen fakelib (zusammengesetzt) - beide bedienen.
            return {"ort": ORT_SPIEL, "ordner": (FAKELIB2, FAKELIB),
                    "anlegen": "", "verdraengbar": zusammengesetzt}
        return {"ort": ORT_SPIEL, "ordner": (FAKELIB2,), "anlegen": "",
                "verdraengbar": allein}
    if FAKELIB2 in sp:
        return {"ort": ORT_SPIEL, "ordner": (FAKELIB2,), "anlegen": "",
                "verdraengbar": allein}
    if FAKELIB in sp:
        return {"ort": ORT_SPIEL, "ordner": (FAKELIB,), "anlegen": "",
                "verdraengbar": zusammengesetzt}
    neu = ablageordner(gen, ORT_SPIEL)
    return {"ort": ORT_SPIEL, "ordner": (neu,), "anlegen": neu,
            "verdraengbar": zusammengesetzt if neu == FAKELIB else allein}


def aufnahme_gefahren(generation: str, werte: "dict[str, str]", *,
                      verdraengbar=(), emus_hat_ampr: bool = False,
                      global_hat_ampr: bool = False,
                      titel_ausgeschlossen: bool = False) -> list[dict[str, str]]:
    """Was eine Aufnahme-Bibliothek trotz richtiger Ablage unwirksam macht.

    Drei Faelle, je mit der Einstellung, die fuer die Dauer der Aufnahme
    hilft:

    * ``backport_fakelib`` aus - der Hauptschalter: Dann wird gar keine
      fakelib eingehaengt.
    * Emulator-Dateien (nur neue Fassung): Mit ``update_emulators`` an
      ersetzt eine ``libSceAmpr.sprx`` aus ``emulators_path`` die
      gleichnamige im Cache - sie steht in :func:`rangfolge` vor der des
      Spiels. ``update_emulators=0`` haelt sie heraus; die Datei
      wegzunehmen genuegt nicht, ``auto_update_ampr`` holt sie sofort
      wieder.
    * Globale fakelib mit ``global_fakelib_priority=global`` und einer
      ``libSceAmpr.sprx`` darin, solange der Titel nicht ausgenommen ist.

    Args:
        werte: Die config.ini als ``parse_flat_ini``-Woerterbuch.
        verdraengbar: Aus :func:`aufnahme_ablage`.
        emus_hat_ampr: Liegt im Emulator-Ordner eine ``libSceAmpr.sprx``?
        global_hat_ampr: Liegt im globalen Ordner eine?
        titel_ausgeschlossen: Steht der Titel in ``global_fakelib_exclude``?

    Returns:
        Je Fall ``{"art", "schluessel", "vorlaeufig"}`` - leer, wenn die
        Aufnahme-Bibliothek ungestoert geladen wird.
    """
    gen = generation if generation in GENERATIONEN else NEU
    gefahren: list[dict[str, str]] = []
    if not schalter_an(werte, "backport_fakelib"):
        gefahren.append({"art": "aus", "schluessel": "backport_fakelib",
                         "vorlaeufig": "1"})
    if (VERDRAENGT_EMUS in verdraengbar and profil(gen)["hat_emus"]
            and emus_hat_ampr and schalter_an(werte, "update_emulators")):
        gefahren.append({"art": VERDRAENGT_EMUS, "schluessel": "update_emulators",
                         "vorlaeufig": "0"})
    prioritaet = str(werte.get("global_fakelib_priority", "") or "game").strip().lower()
    if (VERDRAENGT_GLOBAL in verdraengbar and global_hat_ampr
            and not titel_ausgeschlossen and prioritaet == "global"
            and schalter_an(werte, "global_fakelib")):
        gefahren.append({"art": VERDRAENGT_GLOBAL,
                         "schluessel": "global_fakelib_priority",
                         "vorlaeufig": "game"})
    return gefahren


def stolperfallen(generation: str,
                  texte: "dict[str, str] | None" = None) -> tuple[str, ...]:
    """Die Punkte, an denen es in der Praxis haengt.

    Args:
        generation: ``ALT`` oder ``NEU``.
        texte: Vorlagen je Kennung; fehlt eine, gilt die aus
            :data:`MELDUNGEN`. Diese Sätze stehen im Fenster von Aufgabe 7.
    """
    gemeinsam = tuple(_satz(texte, k) for k in (
        "falle_ein_spiel",
        "falle_config_nicht_aendern",
        "falle_common_lib",
        "falle_backpork",
    ))
    if generation == ALT:
        return gemeinsam + (_satz(texte, "falle_sandbox_nummer"),)
    return gemeinsam + (_satz(texte, "falle_cache_als_global"),
                        _satz(texte, "falle_kommentar_veraltet"))
