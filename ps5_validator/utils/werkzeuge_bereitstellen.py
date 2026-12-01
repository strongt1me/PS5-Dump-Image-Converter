# -*- coding: utf-8 -*-
"""Stellt die mitgelieferten Werkzeuge bereit: die MkPFS-Engine und UFS2Tool.

Sechster Schnitt der Trennung. Diese Funktionen lagen als
``_extract_embedded_mkpfs`` und ``_extract_ufs2tool`` samt zwei statischen
Helfern im Tk-Monolithen. Sie sind der meistgerufene Block, der bisher
herausgeloest wurde: **18 Aufrufstellen** - elf fuer die Engine, sieben
fuer UFS2Tool.

**Warum gerade dieser Schnitt.** Beide Nachbarbloecke zeigten auf ihn.
Die Ablauflogik (``_execute_mkpfs``) braucht die Engine als Vorbedingung,
und die Metadatenleser brauchen UFS2Tool - solange beides an einer
Tk-Klasse hing, hing es auch dort.

**Die Programmwurzel - der Fallstrick dieses Umzugs.** Im Monolithen bildete
der Quelltext seine Suchwurzel mit ``os.path.dirname(os.path.abspath(
__file__))``. Aus ``ps5_validator/utils/`` heraus zeigt ``__file__`` nicht
mehr auf das Projektverzeichnis. Der Fehler waere fast sicher **nicht**
aufgefallen: ``os.getcwd()`` steht in derselben Kandidatenliste, also
findet ein Start aus dem Projektordner alles weiterhin. Erst ein Start von
woanders liefert einen leeren Pfad zurueck - ohne Ausnahme, ohne
Protokollzeile. Deshalb :func:`suchwurzeln`, das ``__file__`` drei Ebenen
hochklappt; dieselbe Bauart wie in
:func:`ps5_validator.utils.prosperopkg._suchwurzeln` und
:func:`ps5_validator.utils.app_install.payload_finden`.

**Was bewusst draussen bleibt.** ``_mitgeliefert_finden`` wandert **nicht**
mit: Die Methode kennt eine macOS-Regel, die hier niemand nachbaut - ein
signiertes ``.app``-Buendel versiegelt ``Contents/MacOS`` nicht, Datenordner
gehoeren nach ``Contents/Resources``, und genau das hat am 25.08.2026 einen
CI-Lauf zu Fall gebracht. Sie wird als ``wurzel_finden`` hereingereicht.
Ebenso bleibt ``_get_runtime_temp_dir`` im Monolithen - es liest eine
Tk-Variable; hier kommt der fertige Ordner als Parameter herein.
"""
from __future__ import annotations

import hashlib
import importlib
import io
import json
import logging
import os
import platform
import re
import sys
from typing import Any, Callable
from zipfile import ZipFile

from ps5_validator.utils.nahtstellen import (Melder, Textquelle,
                                             schluessel_zeigen, stumm)
from ps5_validator.utils.plattform import (IST_LINUX, IST_MACOS, IST_WINDOWS,
                                           ist_administrator, systemname)

logger = logging.getLogger("PS5Converter.utils.werkzeuge_bereitstellen")

#: Die MkPFS-Fassung, die dieses Programm voraussetzt.
MKPFS_ERFORDERLICHE_FASSUNG = "1.1.0"

#: Der Ordner der mitgelieferten UFS2Tool-Baeume. Stand bis zum 30.08.2026
#: zweimal wortgleich im Monolithen (Zeilen 39787 und 39795).
UFS2TOOL_ORDNER = "UFS2Tool-4.1"


def suchwurzeln() -> list[str]:
    """Die Stellen, an denen mitgelieferte Dateien liegen koennen.

    Reihenfolge wie in ``PS5ConverterGUI._mitgeliefert_finden``: im
    entpackten Buendel, neben der Programmdatei, im Arbeitsverzeichnis -
    und zuletzt drei Ebenen ueber dieser Datei, also im Projektstamm.

    Der letzte Eintrag ist der, den der Umzug noetig gemacht hat: Ohne ihn
    faende ein Start ausserhalb des Projektordners nichts mehr.
    """
    wurzeln: list[str] = []
    gebuendelt = getattr(sys, "_MEIPASS", "")
    if gebuendelt:
        wurzeln.append(str(gebuendelt))
    if getattr(sys, "frozen", False):
        wurzeln.append(os.path.dirname(os.path.abspath(sys.executable)))
    try:
        wurzeln.append(os.path.dirname(os.path.abspath(sys.argv[0])))
    except Exception:  # noqa: BLE001
        pass
    wurzeln.append(os.getcwd())
    wurzeln.append(os.path.dirname(os.path.dirname(
        os.path.dirname(os.path.abspath(__file__)))))

    # Doppelte entfernen, Reihenfolge behalten.
    gesehen: set[str] = set()
    eindeutig: list[str] = []
    for wurzel in wurzeln:
        if not wurzel:
            continue
        fest = os.path.abspath(wurzel)
        if fest in gesehen:
            continue
        gesehen.add(fest)
        eindeutig.append(fest)
    return eindeutig


# -- UFS2Tool -----------------------------------------------------------
def ufs2tool_kennung() -> str:
    """Der Ordnername des mitgelieferten Baus fuer diese Plattform.

    Returns:
        ``win-x64``, ``linux-x64``, ``osx-arm64``, ``osx-x64`` - oder leer,
        wenn nichts passt.
    """
    maschine = (platform.machine() or "").lower()
    arm = maschine in ("arm64", "aarch64")
    if IST_WINDOWS:
        return "win-x64"
    if IST_MACOS:
        return "osx-arm64" if arm else "osx-x64"
    if IST_LINUX and not arm:
        return "linux-x64"
    return ""


def _ufs2tool_dateiname(kennung: str) -> str:
    """Der Dateiname des Baus: ``UFS2Tool.exe`` unter Windows, sonst ``UFS2Tool``."""
    return "UFS2Tool.exe" if kennung.startswith("win") else "UFS2Tool"


def _hexsumme(wert: Any) -> str:
    """Ein 64-stelliger SHA-256-Wert in Kleinschrift - sonst leer."""
    text = str(wert or "").strip().lower()
    return text if re.fullmatch(r"[0-9a-f]{64}", text) else ""


def _datei_sha256(pfad: str) -> str:
    """SHA-256 einer Datei, blockweise gelesen."""
    summe = hashlib.sha256()
    # Mit with: Ohne den blieb die Datei offen, bis der Sammler kam - der
    # Testlauf meldete das als ResourceWarning, und unter Windows blockiert
    # eine offene Datei das Aufraeumen des Temp-Ordners.
    with open(pfad, "rb") as datei:
        for block in iter(lambda: datei.read(1 << 20), b""):
            summe.update(block)
    return summe.hexdigest()


def ufs2tool_pruefsumme(wurzel: str, kennung: str, pfad: str, *,
                        text: Callable[..., str] | None = None) -> None:
    """Prueft die mitgelieferte Datei gegen ``pruefsummen.json``.

    Fehlt die Liste, wird nicht geprueft - aber auch nicht abgebrochen: Ein
    fehlender Pruefwert ist kein Grund, ein vorhandenes Werkzeug
    abzulehnen. Ein *falscher* dagegen schon.

    Neben ``sha256`` (die Datei, wie sie im Quellordner liegt) gilt auch
    ``sha256_im_buendel``. Den traegt nur der macOS-Bau ein, siehe
    :func:`ufs2tool_buendel_nachtragen`: PyInstaller signiert dort jede
    Mach-O-Datei neu, und die Signatur steht in der Datei selbst. Ohne diesen
    Wert haette eine geaenderte Signatur jede .ffpkg-Aufgabe der Mac-App an
    genau dieser Pruefung scheitern lassen.

    Args:
        text: Uebersetzer fuer die Fehlermeldung - die Oberflaeche zeigt sie
            beim Start einer .ffpkg-Aufgabe (Durchsicht, Runde 16). Ohne ihn,
            etwa im Bauskript ueber :func:`ufs2tool_buendel_pruefen`, bleibt
            es bei der deutschen Vorgabe.
    """
    liste = os.path.join(wurzel, "pruefsummen.json")
    if not os.path.isfile(liste):
        return
    try:
        with io.open(liste, encoding="utf-8") as datei:
            daten = json.load(datei)
        eintrag = (daten.get("plattformen") or {}).get(kennung) or {}
        erwartet = _hexsumme(eintrag.get("sha256"))
        im_buendel = _hexsumme(eintrag.get("sha256_im_buendel"))
    except Exception as fehler:  # noqa: BLE001
        logger.debug("UFS2Tool-Pruefsummen nicht lesbar: %s", fehler)
        return
    if not erwartet:
        return
    gemessen = _datei_sha256(pfad)
    if gemessen not in (erwartet, im_buendel):
        if text is not None:
            raise RuntimeError(text("werkzeuge.ufs2tool_pruefsumme", kennung=kennung,
                                    erwartet=erwartet, gemessen=gemessen))
        raise RuntimeError(
            f"UFS2Tool-v4.1-Integritaetspruefung fuer {kennung} fehlgeschlagen "
            f"(erwartet {erwartet}, erhalten {gemessen})."
        )


def ufs2tool_quelle_pruefen(wurzel: str, kennungen: tuple[str, ...]) -> list[str]:
    """Haelt die Bauten im Quellordner streng gegen ``sha256``.

    Fuer das Bauskript, **vor** dem Einbetten - nur dort ist sicher, dass die
    Dateien unveraendert sind. ``sha256_im_buendel`` zaehlt hier nicht.

    Returns:
        Eine Zeile je Abweichung; leer, wenn alles passt.
    """
    liste = os.path.join(wurzel, "pruefsummen.json")
    try:
        with io.open(liste, encoding="utf-8") as datei:
            plattformen = json.load(datei).get("plattformen") or {}
    except (OSError, ValueError, AttributeError) as fehler:
        return [f"{liste}: nicht lesbar ({fehler})"]
    probleme = []
    for kennung in kennungen:
        eintrag = plattformen.get(kennung) or {}
        erwartet = _hexsumme(eintrag.get("sha256"))
        name = str(eintrag.get("datei") or "")
        pfad = os.path.join(wurzel, kennung, name)
        if not erwartet or not name:
            probleme.append(f"{kennung}: kein Pruefwert in {liste}")
        elif not os.path.isfile(pfad):
            probleme.append(f"{kennung}: {pfad} fehlt")
        elif _datei_sha256(pfad) != erwartet:
            probleme.append(f"{kennung}: {pfad} passt nicht zu {liste}")
    return probleme


def ufs2tool_buendel_pruefen(wurzel: str, kennungen: tuple[str, ...]) -> list[str]:
    """Prueft die Bauten im fertigen Buendel so, wie das Programm beim Start.

    Kennungen ohne Datei im Buendel werden uebergangen - ein Intel-Buendel
    muss keinen arm64-Bau enthalten.

    Returns:
        Eine Zeile je Datei, die das Programm ablehnen wuerde; leer, wenn
        alles passt.
    """
    probleme = []
    for kennung in kennungen:
        pfad = os.path.join(wurzel, kennung, _ufs2tool_dateiname(kennung))
        if not os.path.isfile(pfad):
            continue
        try:
            ufs2tool_pruefsumme(wurzel, kennung, pfad)
        except RuntimeError as fehler:
            probleme.append(str(fehler))
    return probleme


def ufs2tool_buendel_nachtragen(wurzel: str) -> dict[str, str]:
    """Traegt ein, was der macOS-Bau an den eingebetteten Bauten veraendert hat.

    PyInstaller 6 stuft Mach-O-Dateien aus ``datas`` als Programmdateien ein
    und signiert sie beim Bau neu (``codesign --force``); Build_macOS.sh
    signiert danach das ganze Buendel. Die Signatur steht in der Datei, also
    kann sich ihre Pruefsumme aendern. Ob sie es tut, war ohne Mac nicht zu
    messen (17.09.2026): Die mitgelieferten Bauten sind bereits ad hoc
    signiert, laden nur Systembibliotheken und tragen keine rpaths - bleibt
    als Unterschied allein die neue Signatur.

    Weicht eine Datei ab, landet ihr Wert als ``sha256_im_buendel`` in der
    Liste des Buendels; ``sha256`` bleibt unberuehrt. Nur nach
    :func:`ufs2tool_quelle_pruefen` aufrufen - sonst segnet das eine falsche
    Datei ab.

    Returns:
        Je Kennung der Liste ``"unveraendert"``, ``"nachgetragen"`` oder
        ``"fehlt"``.
    """
    liste = os.path.realpath(os.path.join(wurzel, "pruefsummen.json"))
    with io.open(liste, encoding="utf-8") as datei:
        daten = json.load(datei)
    ergebnis: dict[str, str] = {}
    geaendert = False
    for kennung, eintrag in sorted((daten.get("plattformen") or {}).items()):
        name = str(eintrag.get("datei") or "")
        pfad = os.path.join(wurzel, kennung, name)
        if not name or not os.path.isfile(pfad):
            ergebnis[kennung] = "fehlt"
            continue
        gemessen = _datei_sha256(pfad)
        if gemessen == _hexsumme(eintrag.get("sha256")):
            ergebnis[kennung] = "unveraendert"
            if "sha256_im_buendel" in eintrag:
                del eintrag["sha256_im_buendel"]
                geaendert = True
        else:
            ergebnis[kennung] = "nachgetragen"
            if eintrag.get("sha256_im_buendel") != gemessen:
                eintrag["sha256_im_buendel"] = gemessen
                geaendert = True
    if geaendert:
        # In die echte Datei schreiben: Im Buendel ist die Liste unter
        # Contents/Frameworks ein Verweis nach Contents/Resources, und ein
        # os.replace setzte an die Stelle des Verweises eine zweite Datei.
        with io.open(liste, "w", encoding="utf-8", newline="\n") as datei:
            json.dump(daten, datei, ensure_ascii=False, indent=2)
            datei.write("\n")
    return ergebnis


def ufs2tool_bereitstellen(wurzel_finden: Callable[[str], str],
                           gemerkt: str = "",
                           text: Callable[..., str] | None = None) -> str:
    """Stellt die mitgelieferte UFS2Tool-v4.1-Fassung dieser Plattform bereit.

    v4.1 liest Zylindergruppen zuverlaessig vollstaendig ein. Das ist fuer
    die schreibgeschuetzte FFPKG-Pruefung wichtig, da aeltere v4.0-Buendel
    bei Teilreads faelschlich ``BAD MAGIC NUMBER`` fuer gueltige Cylinder
    Groups melden konnten.

    **Seit v1.8.72 fuer alle vier Ziele, und eigenstaendig.** Bis dahin lag
    nur der Windows-Bau bei, und der war framework-abhaengig: Seine
    ``runtimeconfig.json`` verlangt ``Microsoft.NETCore.App 8.0.0``. Auf
    einem Rechner ohne installiertes .NET 8 scheiterte ``.ffpkg`` deshalb,
    ohne dass irgendetwas den Grund nannte. Die mitgelieferten Bauten
    bringen jetzt alles mit (``--self-contained``, getrimmt, ohne
    Globalisierung - sonst verlangt der Start unter Linux ``libicu``).

    Args:
        wurzel_finden: Findet den mitgelieferten Ordner. Ueblicherweise
            ``PS5ConverterGUI._mitgeliefert_finden`` - die Methode kennt die
            macOS-Regel zu ``Contents/Resources`` und bleibt deshalb dort.
        gemerkt: Ein frueher gefundener Pfad. Ist er noch da, wird er
            zurueckgegeben, ohne erneut zu suchen.

    Returns:
        Pfad zur ausfuehrbaren Datei.

    Raises:
        RuntimeError: Wenn fuer die Plattform nichts mitgeliefert ist oder
            die Pruefsumme nicht stimmt.
    """
    if gemerkt and os.path.isfile(gemerkt):
        return gemerkt

    wurzel = wurzel_finden(UFS2TOOL_ORDNER)
    kennung = ufs2tool_kennung()
    # Die Saetze landen in einem Fehlerdialog, nicht nur im Protokoll -
    # deshalb gehen sie durch den uebergebenen Uebersetzer. Ohne einen
    # (etwa im Pruefstand) nennt schluessel_zeigen den Schluessel, statt
    # eine deutsche Vorgabe in eine englische Oberflaeche zu tragen. Bis zur
    # Durchsicht (Runde 16) galt das nur fuer den ersten der drei Saetze.
    uebersetzen = text or schluessel_zeigen
    if not kennung:
        raise RuntimeError(uebersetzen("werkzeuge.ufs2tool_missing",
                                       system=systemname(),
                                       maschine=platform.machine()))
    pfad = os.path.join(wurzel, kennung, _ufs2tool_dateiname(kennung))
    if not os.path.isfile(pfad):
        raise RuntimeError(uebersetzen("werkzeuge.ufs2tool_datei_fehlt", pfad=pfad))

    ufs2tool_pruefsumme(wurzel, kennung, pfad, text=uebersetzen)

    if not IST_WINDOWS:
        # Aus dem Buendel kommt die Datei ohne Ausfuehrungsrecht.
        try:
            os.chmod(pfad, os.stat(pfad).st_mode | 0o111)
        except OSError as fehler:
            logger.debug("UFS2Tool nicht ausfuehrbar zu machen: %s", fehler)

    return pfad


# -- Die MkPFS-Engine ---------------------------------------------------
def _mkpfs_eltern_finden(basis: str) -> str:
    """Sucht rekursiv das Verzeichnis, das das ``mkpfs``-Paket enthaelt.

    Args:
        basis: Wurzelverzeichnis der Suche.

    Returns:
        Uebergeordnetes Verzeichnis des Pakets, oder ``basis`` als Rueckfall.
    """
    for ordner, _unter, dateien in os.walk(basis):
        if os.path.basename(ordner) == "mkpfs" and "__init__.py" in dateien:
            return os.path.dirname(ordner)
    return basis


def _entpacken(ziel: str, zip_pfad: str) -> str:
    """Entpackt das ZIP und gibt den ``sys.path``-Eintrag zurueck."""
    os.makedirs(ziel, exist_ok=True)
    with ZipFile(zip_pfad) as archiv:
        archiv.extractall(ziel)
    return _mkpfs_eltern_finden(ziel)


def _quellordner_finden(fassung: str) -> str | None:
    """Findet einen bereits bereitgestellten MkPFS-Quellordner."""
    for wurzel in suchwurzeln():
        # Variante A: entpackter Ordner "MkPFS-<Fassung>/mkpfs"
        kandidat = os.path.join(wurzel, f"MkPFS-{fassung}")
        if os.path.isfile(os.path.join(kandidat, "mkpfs", "__init__.py")):
            return kandidat
        # Variante B: direktes Paket "mkpfs" in der Wurzel
        if os.path.isfile(os.path.join(wurzel, "mkpfs", "__init__.py")):
            return wurzel
    return None


def _zip_finden(fassung: str) -> str | None:
    """Findet die verbindliche MkPFS-ZIP."""
    name = f"MkPFS-{fassung}.zip"
    for wurzel in suchwurzeln():
        kandidat = os.path.join(wurzel, name)
        if os.path.isfile(kandidat):
            return kandidat
    return None


def mkpfs_ordner_vorhanden(fassung: str = MKPFS_ERFORDERLICHE_FASSUNG) -> str:
    """Der ``sys.path``-Eintrag fuer ``mkpfs``, wenn die Engine **ohne Entpacken** da ist - sonst ``""``.

    Dasselbe wie Schritt 1 von :func:`mkpfs_bereitstellen` (ein mitgelieferter, schon entpackter Ordner: im Projekt, im Buendel, neben der
    Programmdatei), aber ohne ein ZIP in den Arbeitsordner zu entpacken und ohne Protokollzeile. Fuer Leser, die nur einmal kurz
    in ein Abbild sehen (``programm_sdk``) und nicht auf das Vorwaermen des Hauptfensters warten sollen.
    """
    quelle = _quellordner_finden(fassung)
    if not quelle:
        return ""
    eltern = _mkpfs_eltern_finden(quelle)
    return eltern if os.path.isdir(os.path.join(eltern, "mkpfs")) else ""


def mkpfs_bereitstellen(temp_ordner: str,
                        fassung: str = MKPFS_ERFORDERLICHE_FASSUNG,
                        melden: Melder | None = None,
                        text: Textquelle | None = None) -> str:
    """Stellt die eingebettete mkpfs-Engine bereit.

    Sucht nach dem Entpacken rekursiv nach dem ``mkpfs``-Python-Paket
    (Verzeichnis mit einer ``__init__.py``) und gibt dessen
    **uebergeordnetes** Verzeichnis zurueck, damit ``import mkpfs``
    funktioniert.

    Windows 10/11: Beruecksichtigt Berechtigungsprobleme in ``%TEMP%`` und
    faellt auf ein Verzeichnis neben der Programmdatei zurueck.

    Args:
        temp_ordner: Der fertige Arbeitsordner. Er wird hereingereicht, weil
            seine Herkunft an einer Tk-Variable haengt - siehe Modulkopf.
        fassung: Die verlangte MkPFS-Fassung.
        melden: Nimmt die Protokollzeilen entgegen.
        text: Uebersetzt die Meldungsschluessel.

    Returns:
        Pfad, der als ``sys.path``-Eintrag taugt - oder ``""``, wenn nichts
        gefunden wurde.
    """
    sag = text or schluessel_zeigen
    melde = melden or stumm

    # 1) Bevorzugt: bereitgestellter Quellordner (bereits entpackt)
    quelle = _quellordner_finden(fassung)
    if quelle:
        eltern = _mkpfs_eltern_finden(quelle)
        if os.path.isdir(os.path.join(eltern, "mkpfs")):
            melde(sag("log.auto.0009", v0=fassung, v1=quelle))
            return eltern

    # 2) ZIP-Variante (auch aus dem PyInstaller-Buendel)
    zip_pfad = _zip_finden(fassung)
    marke = fassung.replace(".", "_")
    if not zip_pfad:
        melde(sag("log.auto.0010", v0=fassung))
        return ""

    ziel = os.path.join(temp_ordner, f"ps5converter_engine_v{marke}")

    # Bereits entpackt und Paket vorhanden?
    vorhanden = _mkpfs_eltern_finden(ziel)
    if os.path.isdir(os.path.join(vorhanden, "mkpfs")):
        melde(sag("log.auto.0011", v0=fassung, v1=vorhanden))
        return vorhanden

    try:
        ergebnis = _entpacken(ziel, zip_pfad)
        melde(sag("log.auto.0012", v0=fassung, v1=zip_pfad))
        melde(sag("log.auto.0013", v0=ergebnis))
        return ergebnis
    except PermissionError as fehler:
        melde(sag("log.auto.0014", v0=fehler))
    except Exception as fehler:  # noqa: BLE001
        melde(sag("log.auto.0015", v0=fehler))

    # Rueckfall: Verzeichnis neben der Programmdatei. Die erste Suchwurzel
    # ist dort das Buendel bzw. der Ordner der Programmdatei selbst.
    daneben = os.path.join(suchwurzeln()[0], f"engine_temp_v{marke}")
    try:
        ergebnis = _entpacken(daneben, zip_pfad)
        melde(sag("log.auto.0016", v0=ergebnis))
        return ergebnis
    except Exception as fehler:  # noqa: BLE001
        melde(sag("log.auto.0017", v0=fehler))
        return daneben


# -- Die Laufzeitpakete der Engine --------------------------------------
def _zlib_ng_melden(melden: Melder, text: Textquelle) -> bool:
    """Meldet, ob das schnelle ``zlib_ng``-Rechenwerk hier wirklich laedt.

    Der Unterschied zu einer Vorhandensein-Pruefung ist der Punkt: Ein
    Paket kann vollstaendig dastehen und sein **kompiliertes** Untermodul
    trotzdem zu einer anderen Python-Fassung gehoeren. Deshalb wird
    geladen, nicht nachgesehen.

    Dieser Block stand bis zum 15.09.2026 am Ende von
    ``laufzeitpakete_sicherstellen`` - **hinter** einem ``return True`` und
    damit unerreichbar. Ausgerechnet die Pruefung, die den Fehlschlag haette
    melden koennen, lief nie mit.

    Returns:
        Immer True - ``zlib_ng`` ist optional, MkPFS packt sonst mit dem
        Standard-``zlib`` weiter (nur langsamer, bei gleichen Bytes).
    """
    try:
        # Importform muss zu MkPFS passen (from zlib_ng import zlib_ng as zlib).
        from zlib_ng import zlib_ng as _zlib_ng_impl  # pyright: ignore[reportMissingImports]  # noqa: F401
    except Exception as exc:  # noqa: BLE001
        melden(text('log.auto.0048', v0=exc))
    melden(text('log.auto.0049'))
    return True


def _pfad_gleich(a: str, b: str) -> bool:
    """Meinen zwei Suchpfad-Eintraege denselben Ordner (Gross/Klein und Schraegstriche wie das System sie liest)?"""
    try:
        return os.path.normcase(os.path.abspath(a)) == os.path.normcase(os.path.abspath(b))
    except (OSError, ValueError, TypeError):
        return False


def _lager_aus_suchpfad_nehmen(lager: str) -> None:
    """Nimmt das Paketlager aus ``sys.path`` - jede Schreibweise, jeden Eintrag.

    Verglichen wird der aufgeloeste Pfad, nicht die Zeichenkette: ``C:\\Users\\x`` und ``c:/users/x`` sind derselbe Ordner,
    und ein Eintrag, der nur an der Schreibweise vorbeikommt, liesse das Lager im Suchpfad.
    """
    sys.path[:] = [eintrag for eintrag in sys.path
                   if not (isinstance(eintrag, str) and eintrag and _pfad_gleich(eintrag, lager))]


def _lager_hat_inhalt(lager: str) -> bool:
    """Liegt im Paketlager etwas? Nur dann lohnt die Protokollzeile, dass es erhoeht nicht geladen wird."""
    try:
        with os.scandir(lager) as eintraege:
            return any(True for _ in eintraege)
    except OSError:
        return False


def laufzeitpakete_sicherstellen(
        konfigordner: str, *,
        pip_kommando: Callable[..., Any],
        prozess_starten: Callable[..., Any],
        melden: Melder = stumm,
        text: Textquelle = schluessel_zeigen,
) -> bool:
    """Prüft kritische MkPFS-Laufzeitmodule und installiert fehlende Pakete.

    Wird vor dem Start der Engine ausgeführt, damit typische Laufzeitabbrüche
    wie ``ModuleNotFoundError: zlib_ng`` gar nicht erst auftreten.

    Returns:

        True wenn alle benötigten Module verfügbar sind, sonst False.
    """

    # Lokaler Fallback-Pfad für Runtime-Module (wichtig für Umgebungen,
    # in denen pip zwar installiert, die Pakete danach aber nicht im
    # aktuellen Import-Pfad landen).
    # Der Ordnername traegt die Python-Kennung (z. B.
    # "runtime_site_packages_cpython-314"). Ohne sie blieb ein Ordner aus
    # einer frueheren Python-Fassung liegen und verdeckte die mitgelieferten
    # Module: Am 15.09.2026 lag dort ein zlib_ng fuer 3.11, waehrend die
    # Programmdatei auf 3.14 lief. ``find_spec`` fand das Paket, der Import
    # seines kompilierten Untermoduls scheiterte, und MkPFS brach mit
    # Rueckgabewert 2 ab ("Unable to select compression backend").
    kennung = getattr(sys.implementation, "cache_tag", None) or "py"
    runtime_site_dir = os.path.join(
        konfigordner,
        "runtime_site_packages_%s" % kennung,
    )
    # **Mit erhoehten Rechten wird aus diesem Ordner nichts geladen.** Er liegt
    # im Einstellungsordner, und den kann jedes Programm des Anwenders ohne
    # Adminrechte beschreiben. Steht er im Suchpfad eines erhoehten Prozesses,
    # fuehrt der jedes Modul aus, das dort jemand ablegt und das weiter vorn
    # im Suchpfad fehlt - Code ohne Adminrechte liefe mit Adminrechten
    # (Gesamtpruefung 01.12.2026, dieselbe Klasse wie der WebKit-Host vom
    # 28.11.2026). Unter Windows laeuft das Programm immer erhoeht; die
    # Programmdatei bringt alle Pakete selbst mit und braucht das Lager nicht.
    # Ohne erhoehte Rechte bleibt alles wie bisher: Dort gehoert der Ordner
    # demselben Anwender mit denselben Rechten wie der Prozess.
    lager_erlaubt = not ist_administrator()
    if lager_erlaubt:
        try:
            os.makedirs(runtime_site_dir, exist_ok=True)
            # **Angehaengt, nicht vorangestellt.** Dieser Ordner ist ein
            # Rueckfall-Lager fuer nachinstallierte Pakete; was die
            # Programmdatei selbst mitbringt, muss Vorrang behalten. Bis zum
            # 15.09.2026 stand er auf Platz 0 und verdeckte genau das.
            if runtime_site_dir not in sys.path:
                sys.path.append(runtime_site_dir)
        except Exception:
            pass
    else:
        _lager_aus_suchpfad_nehmen(runtime_site_dir)
        if _lager_hat_inhalt(runtime_site_dir):
            melden(text("log.laufzeitlager_gesperrt", v0=runtime_site_dir))

    # Harte Pflichtmodule (zlib_ng ist optional, MkPFS hat Fallback auf stdlib zlib).
    required = {
        "zstandard": "zstandard",
        "cryptography": "cryptography",
    }

    missing: list[tuple[str, str]] = []
    for module_name, package_name in required.items():
        try:
            __import__(module_name)
        except Exception:
            missing.append((module_name, package_name))

    if not missing:
        return _zlib_ng_melden(melden, text)

    melden(
        text("log.manual.missing_mkpfs_deps", v0=", ".join(m for m, _ in missing))
    )

    # In der fertigen Programmdatei kann pip nur ein **fremdes** Python treffen (eines neben der Programmdatei oder aus
    # dem Suchpfad, ``_build_pip_command``) - und was dort landet, erreicht die Programmdatei nur ueber das Lager, das
    # mit erhoehten Rechten gesperrt ist. Der Lauf startete also ein Programm, das ohne Adminrechte austauschbar sein
    # kann, mit Adminrechten und ohne Aussicht auf Erfolg (Gesamtpruefung 01.12.2026, B-1). Die Programmdatei bringt
    # ihre Pakete mit; fehlt eines, ist sie unvollstaendig.
    if not lager_erlaubt and getattr(sys, "frozen", False):
        melden(text("log.laufzeitpakete_fehlen_erhoeht", v0=", ".join(m for m, _ in missing)))
        return False

    for module_name, package_name in missing:
        melden(text('log.auto.0041', v0=module_name, v1=package_name))
        pip_cmd = pip_kommando(
            [
                "install",
                "--upgrade",
                "--disable-pip-version-check",
                package_name,
            ]
        )
        if not pip_cmd:
            melden(text('log.auto.0042', v0=package_name))
            return False
        rc = prozess_starten(
            pip_cmd,
            timeout=15 * 60,
        )
        if rc != 0:
            melden(text('log.auto.0043', v0=package_name))
            return False
        try:
            importlib.invalidate_caches()
            __import__(module_name)
        except Exception as exc:
            if not lager_erlaubt:
                # Der Rueckfall installierte in das Lager und liesse es danach
                # in den Suchpfad - genau das ist erhoeht gesperrt (siehe oben).
                melden(text("log.laufzeitlager_kein_rueckfall", v0=module_name, v1=exc))
                return False
            melden(text('log.auto.0044', v0=module_name, v1=exc, v2=runtime_site_dir))
            pip_cmd_fallback = pip_kommando(
                [
                    "install",
                    "--upgrade",
                    "--disable-pip-version-check",
                    "--target",
                    runtime_site_dir,
                    package_name,
                ]
            )
            if not pip_cmd_fallback:
                melden(text('log.auto.0045'))
                return False
            rc_fallback = prozess_starten(
                pip_cmd_fallback,
                timeout=15 * 60,
            )
            if rc_fallback != 0:
                melden(text('log.auto.0046', v0=package_name))
                return False
            try:
                importlib.invalidate_caches()
                if runtime_site_dir not in sys.path:
                    sys.path.append(runtime_site_dir)
                __import__(module_name)
            except Exception as exc2:
                melden(text('log.auto.0047', v0=module_name, v1=exc2))
                return False

    return _zlib_ng_melden(melden, text)
