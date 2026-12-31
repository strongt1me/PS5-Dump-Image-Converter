"""Der Stand der Oberflaeche UMWANDELN (Aufgabe, QUELLE, ZIEL, Zielformat, Sammelliste) um einen Lauf herum, den ein anderer
Bereich startet.

"Abbild bearbeiten" und die Seite "7. PKG / FPKG" lassen eine Aufgabe des Hauptfensters fuer sich arbeiten und tragen dazu Quelle,
Ziel und Format dort ein. Danach gilt wieder, was der Anwender eingestellt hatte. Bis zum 30.12.2026 hatte nur "Abbild bearbeiten"
eine Rueckgabe; nach der Uebergabe von Seite 7 stand in QUELLE der schon entfernte Arbeitsordner und in ZIEL der Ordner der Seite 7.
"""
from __future__ import annotations

import logging

logger = logging.getLogger(__name__)


def merken(gui) -> dict:
    """Der Stand der Oberflaeche vor dem Lauf, fuer :func:`herstellen`."""
    # Knopf "9. AMPR EMU Manager" stellt ``current_mode`` um: Gemeint ist dann die Aufgabe, die in UMWANDELN gilt.
    im_manager = str(gui.current_mode.get()) == "ampr_manager"
    return {
        "modus": (str(getattr(gui, "_aufgabe_vor_amprmgr", "") or "pack_folder") if im_manager
                  else str(gui.current_mode.get())),
        "im_manager": im_manager,
        "quelle": gui.source_path.get(),
        "ziel": gui.dest_path.get(),
        "format": gui.target_format.get(),
        # Der Schluessel, nicht nur die Beschriftung: Wechselt waehrend des Laufs die Sprache, passt die gemerkte
        # Beschriftung zu keinem Eintrag mehr, und der naechste Start lehnte mit "Bitte ein Zielformat waehlen" ab
        # (Gesamtpruefung 08.12.2026).
        "format_schluessel": gui._get_selected_target_type(),
        "sammel": list(getattr(gui, "_batch_sources", []) or []),
    }


def _seite_wieder_zeigen(gui, vorher: dict, manager_offen: bool) -> None:
    """Aufgabe 7 hat eine eigene Seite, der AMPR EMU Manager eine der Ansicht KONSOLE - beide verlor das Bearbeiten bis zur
    Gesamtpruefung vom 28.12.2026: Gewaehlt war Aufgabe 7, zu sehen der Hauptbereich; STARTEN rief den AMPR EMU Manager auf."""
    konsole = getattr(gui, "_ansicht", "umwandeln") == "konsole"
    if vorher["modus"] == "pkg_fpkg":
        if konsole:
            gui._pkg_seite_vor_konsole = True     # ``_ansicht_setzen`` zeigt sie bei der Rueckkehr
        else:
            gui._show_pkg_fpkg_seite()
    if konsole and manager_offen:
        gui._aufgabe_vor_amprmgr = vorher["modus"]
        gui.current_mode.set("ampr_manager")


def herstellen(gui, vorher: dict, gesetzt: "dict | None", eigene_aufgabe: str, *, aufgabe_lassen: bool = False) -> None:
    """Stellt den Stand aus :func:`merken` wieder her - ausser dem, was der Anwender waehrend des Laufs selbst gewaehlt hat.

    Hat er schon Aufgabe, Quelle oder Ziel fuer den naechsten Lauf gewaehlt, gilt seine Wahl. Bis zum 30.12.2026 stellte das Ende des
    internen Laufs sie still auf den alten Stand zurueck (Gesamtpruefung). Entschieden wird Feld fuer Feld: Was noch vom internen
    Lauf dasteht, bekommt seinen alten Wert wieder - auch ein leeres Feld QUELLE, das nur ein Aufgabenwechsel geleert hat.

    ``gesetzt``: ``quelle`` und ``ziel``, die der interne Lauf eingetragen hat; leer, wenn er gar nicht anlief (dann gilt alles Alte).
    ``eigene_aufgabe``: die Aufgabe des internen Laufs (``universal_convert``, ``pack_folder``).
    ``aufgabe_lassen``: Die Aufgabe des internen Laufs bleibt gewaehlt (nach einem Fehlschlag steht dort ihr Protokoll); QUELLE, ZIEL
    und Sammelliste gehen trotzdem zurueck.
    """
    gesetzt = gesetzt or {}
    try:
        modus = str(gui.current_mode.get())
        neue_quelle = bool(gesetzt) and (bool(getattr(gui, "_batch_sources", None))
                                         or str(gui.source_path.get()) not in ("", gesetzt["quelle"]))
        format_gewaehlt = str(getattr(gui, "_format_gewaehlt", "") or "") if gesetzt else ""
        neue_aufgabe = bool(gesetzt) and (aufgabe_lassen or modus not in (eigene_aufgabe, "ampr_manager"))
        if not gesetzt or str(gui.dest_path.get()) == gesetzt["ziel"]:
            gui.dest_path.set(vorher["ziel"])
        if neue_quelle:
            return                                # samt der Aufgabe und dem Format, fuer die sie gewaehlt ist
        if neue_aufgabe:
            gui._batch_sources = vorher["sammel"]
            gui.source_path.set(vorher["quelle"])
            if modus != "pkg_fpkg":
                gui._set_mode_from_sidebar(modus)  # leert QUELLE wieder, wenn sie nicht zur neuen Aufgabe passt
        else:
            gui._set_mode_from_sidebar(vorher["modus"])
            gui.source_path.set(vorher["quelle"])
            gui._batch_sources = vorher["sammel"]
        # Auch das Zielformat - zuletzt, nach Aufgabe und Quelle, deren Wechsel die Liste der Formate neu fuellt. Bis zum
        # 23.11.2026 blieb das Format des Bearbeitens stehen, und die naechste Umwandlung erzeugte es (Gesamtpruefung).
        # Ein waehrend des Laufs selbst gewaehltes gilt weiter; eine andere Aufgabe ohne eigene Wahl behaelt ihre Vorgabe.
        jetzt = modus if neue_aufgabe else vorher["modus"]
        quelle_jetzt = str(gui.source_path.get())
        if format_gewaehlt and format_gewaehlt in gui._get_target_options(jetzt, quelle_jetzt):
            gui.target_format.set(gui._zielformat_label(format_gewaehlt, jetzt, quelle_jetzt))
        elif aufgabe_lassen and vorher["format_schluessel"] in gui._get_target_options(jetzt, quelle_jetzt):
            gui.target_format.set(gui._zielformat_label(vorher["format_schluessel"], jetzt, quelle_jetzt))
        elif jetzt == vorher["modus"]:
            if vorher["format_schluessel"]:
                gui.target_format.set(gui._zielformat_label(vorher["format_schluessel"], vorher["modus"],
                                                            vorher["quelle"]))
            else:
                gui.target_format.set(vorher["format"])
        gui._format_hinweis_setzen(jetzt)         # Hinweis, BAUFORM und KOMPRESSION gehoeren zum Format
        if not neue_aufgabe:
            _seite_wieder_zeigen(gui, vorher, vorher["im_manager"] or modus == "ampr_manager")
    except Exception as exc:  # noqa: BLE001 - die Oberflaeche darf an einer Wiederherstellung nicht scheitern
        logger.debug("Oberflaeche nicht wiederhergestellt: %s", exc)
