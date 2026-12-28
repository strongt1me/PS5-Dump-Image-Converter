# -*- coding: utf-8 -*-
"""Dokan-Laufwerke (UFS2Tool ``mount_udf``) sauber ein- und aushaengen.

Drei Stellen haengen eine ``.ffpkg`` als Laufwerk ein: das Entpacken (Aufgabe 4), die Vorschau der Metadaten und die
Pruefung (Aufgabe 8). Gemessen am 04.11.2026 (Fenstermessung, zweimal wiederholt) gingen dabei zwei Dinge schief:

* **Wettlauf auf demselben Buchstaben.** Waehlt man die Datei und startet sofort, haengt die Vorschau sie auf dem
  hoechsten freien Buchstaben ein - und das Entpacken auf demselben. ``os.path.exists`` meldete "bereit", weil das
  Laufwerk der Vorschau dort stand; das las 13 Dateien statt 1166 und verschwand unter den Fuessen von robocopy
  ("Zugriff auf Quellverzeichnis W:\\ ... Pfad nicht gefunden"). Ein andermal blieb robocopy 54 Minuten haengen.
* **Harter Abschuss statt Aushaengen.** ``mount_udf`` wurde mit ``terminate()`` beendet, ohne das Laufwerk
  auszuhaengen. Das Laufwerk blieb stehen (der Nutzer fand ``W:`` im Explorer), und ein haengender robocopy liess sich
  nicht mehr beenden. ``dokanctl /u`` gibt die wartenden Anfragen frei - danach geht alles weiter.

Dieses Modul bindet kein Fenster und kein ``i18n`` ein.
"""
from __future__ import annotations

import atexit
import glob
import os
import subprocess
import sys
import threading
import time
from typing import Callable

from .authenticode import im_suchpfad, systembefehl

IST_WINDOWS = sys.platform == "win32"

#: Gemeinsame Sperre fuer alle ``mount_udf``-Einhaengungen dieses Prozesses. Wer ein Laufwerk braucht, haelt sie vom
#: Einhaengen bis zum Aushaengen - sonst wuerden zwei Einhaengungen denselben Buchstaben nehmen.
SPERRE = threading.RLock()

#: Was dieser Prozess gerade eingehaengt hat (Buchstabe -> Einhaengeprozess), fuer das Aushaengen am Programmende.
_OFFEN: "dict[str, subprocess.Popen]" = {}
_OFFEN_SCHLOSS = threading.Lock()
_programmende = threading.Event()


def merken(laufwerk: str, mount_proc: "subprocess.Popen") -> None:
    """Vermerkt eine Einhaengung. Gleich nach dem Start von ``mount_udf`` aufrufen; :func:`aushaengen` streicht sie wieder.

    Die Vorschau haengt in einem Hintergrundfaden ein. Endet das Programm in diesem Augenblick (Fenster zu, Befehlszeile mit
    Eingabefehler), laeuft dessen ``finally`` nicht mehr: Am 17.12.2026 blieb so ein ``UFS2Tool.exe`` mit dem Laufwerk ``Z:``
    stehen und hielt die ``.ffpkg`` bis zum Neustart fest.
    """
    with _OFFEN_SCHLOSS:
        _OFFEN[str(laufwerk or "")[:1].upper()] = mount_proc


def alle_aushaengen(warte_s: float = 5.0, frist_s: float = 15.0) -> int:
    """Haengt alles aus, was noch vermerkt ist; Rueckgabe = Anzahl. Wartet nicht auf :data:`SPERRE` - die haelt der Faden, der gerade endet.

    Nur, wo der eigene Einhaengeprozess noch lebt: Ist er schon von selbst beendet (Buchstabe abgelehnt, zweiter Versuch auf einem
    anderen), kann unter dem alten Buchstaben inzwischen ein USB-Stick stecken - den fasst hier nichts an.

    Ein Laufwerk geht wie bisher ueber :func:`aushaengen`. Mehrere gehen gleichzeitig (:func:`_gemeinsam_aushaengen`) und
    zusammen hoechstens ``frist_s`` Sekunden: Nacheinander konnte das bis zum 19.12.2026 je Laufwerk bis 35 s dauern (dokanctl 15 s,
    Prozess 5 s, Buchstabe 5 s, mountvol 10 s), waehrend das Programm am Ende stand.
    """
    with _OFFEN_SCHLOSS:
        offen = [(b, p) for b, p in _OFFEN.items() if p.poll() is None]
        _OFFEN.clear()
    if len(offen) == 1:
        aushaengen(offen[0][0], offen[0][1], warte_s=warte_s)
    elif offen:
        _gemeinsam_aushaengen(offen, frist_s)
    return len(offen)


def _gemeinsam_aushaengen(offen: "list[tuple[str, subprocess.Popen]]", frist_s: float) -> None:
    """Wie :func:`aushaengen`, aber fuer alle Laufwerke zugleich: erst jedes ``dokanctl /u``, dann jeden Prozess, dann warten.

    Nur ``Popen`` ohne gesammelte Ausgabe und ``wait`` - beides startet keinen Faden, das geht auch am Programmende. Was die Frist
    ueberschreitet, wird beendet (``kill``); ein Buchstabe, der danach noch steht, bekommt wie bisher ``mountvol /D``.
    """
    ende = time.monotonic() + max(1.0, frist_s)

    def rest() -> float:
        return max(0.0, ende - time.monotonic())

    def starten(befehl: "list[str]") -> "subprocess.Popen | None":
        try:
            return subprocess.Popen(befehl, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=_kein_fenster())
        except OSError:
            return None

    def abwarten(prozesse) -> None:
        for prozess in prozesse:
            if prozess is None:
                continue
            try:
                prozess.wait(timeout=rest())
            except Exception:  # noqa: BLE001 - ein nicht beendbarer Prozess darf das Aufraeumen nicht aufhalten
                try:
                    prozess.kill()
                except Exception:  # noqa: BLE001
                    pass

    ctl = dokanctl_pfad() if IST_WINDOWS else ""
    if ctl:
        abwarten([starten([ctl, "/u", b]) for b, _p in offen])
    for _b, prozess in offen:
        try:
            if prozess.poll() is None:
                prozess.terminate()
        except Exception:  # noqa: BLE001
            pass
    abwarten([p for _b, p in offen])
    if not IST_WINDOWS:
        return
    belegt = [b for b, _p in offen]
    while belegt and rest() > 0:
        belegt = [b for b in belegt if laufwerk_belegt(b)]
        if belegt:
            time.sleep(0.25)
    if belegt:
        ende = time.monotonic() + 10.0
        abwarten([starten([systembefehl("mountvol"), b + ":\\", "/D"]) for b in belegt])


def _am_programmende() -> None:
    _programmende.set()                 # ab jetzt bekommt kein Faden mehr einen Buchstaben
    alle_aushaengen()


atexit.register(_am_programmende)


def _kein_fenster() -> int:
    return getattr(subprocess, "CREATE_NO_WINDOW", 0) if IST_WINDOWS else 0


def laufwerk_belegt(buchstabe: str) -> bool:
    """True, wenn Windows den Buchstaben kennt - als Laufwerk **oder** als liegengebliebene Zuordnung.

    ``GetLogicalDrives`` zeigt nur fertige Laufwerke. Eine Zuordnung, die ein beendetes Einhaengewerkzeug
    zurueckgelassen hat, fehlt dort, steht aber noch in der Geraeteliste (``QueryDosDevice``).
    """
    if not IST_WINDOWS:
        return False
    import ctypes
    buchstabe = str(buchstabe or "")[:1].upper()
    if not buchstabe.isalpha():
        return True
    maske = ctypes.windll.kernel32.GetLogicalDrives()
    if maske & (1 << (ord(buchstabe) - 65)):
        return True
    puffer = ctypes.create_unicode_buffer(1024)
    return bool(ctypes.windll.kernel32.QueryDosDeviceW(buchstabe + ":", puffer, 1024))


def freier_buchstabe(ausser: "tuple[str, ...]" = ()) -> "str | None":
    """Der hoechste freie Laufwerksbuchstabe (``Z`` abwaerts bis ``E``) als ``"W:"``; ``None`` ohne einen freien.

    Wie bisher von hinten, damit die Einhaengung nicht die Buchstaben der echten Laufwerke belegt.
    """
    if _programmende.is_set():
        return None
    gesperrt = {str(a)[:1].upper() for a in ausser}
    for index in range(25, 3, -1):
        buchstabe = chr(65 + index)
        if buchstabe in gesperrt or laufwerk_belegt(buchstabe):
            continue
        return buchstabe + ":"
    return None


def dokanctl_pfad() -> str:
    """Pfad zu ``dokanctl.exe`` (Dokan-Installation, sonst neben UFS2Tool/im PATH); leer, wenn nicht gefunden."""
    kandidaten: list[str] = []
    for wurzel in (os.environ.get("ProgramFiles", r"C:\Program Files"),
                   os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")):
        kandidaten += sorted(glob.glob(os.path.join(wurzel, "Dokan", "DokanLibrary-*", "dokanctl.exe")), reverse=True)
        kandidaten.append(os.path.join(wurzel, "Dokan", "dokanctl.exe"))
    for pfad in kandidaten:
        if os.path.isfile(pfad):
            return pfad
    return im_suchpfad("dokanctl")


def bereit_warten(mount_proc: "subprocess.Popen", laufwerk: str, *, versuche: int = 30, pause: float = 0.5,
                  abbruch: "Callable[[], bool] | None" = None) -> bool:
    """Wartet, bis das Laufwerk **unser** ist und stabil Dateien zeigt.

    Bereit heisst: Der Einhaengeprozess lebt noch, und das Wurzelverzeichnis liefert zweimal hintereinander dieselbe,
    nicht leere Liste. ``os.path.exists`` allein genuegte nicht (siehe Modulkopf): Es sagt nur, dass unter dem
    Buchstaben irgendetwas steht, nicht, dass es das eigene, fertige Laufwerk ist.

    Returns:
        ``True`` bereit; ``False`` bei Prozessende, Abbruch oder Zeitablauf.
    """
    wurzel = laufwerk + "\\"
    letzte: "list[str] | None" = None
    for _ in range(max(1, versuche)):
        if abbruch is not None and abbruch():
            return False
        if mount_proc.poll() is not None:
            return False
        try:
            eintraege = sorted(os.listdir(wurzel)) if os.path.exists(wurzel) else []
        except OSError:
            eintraege = []
        if eintraege and eintraege == letzte and mount_proc.poll() is None:
            return True
        letzte = eintraege or None
        time.sleep(pause)
    return False


def aushaengen(laufwerk: str, mount_proc: "subprocess.Popen | None" = None, warte_s: float = 10.0) -> bool:
    """Haengt ein Dokan-Laufwerk sauber aus und beendet danach den Einhaengeprozess.

    Reihenfolge: ``dokanctl /u`` (gibt auch eine haengende Anfrage frei, etwa die eines wartenden robocopy), dann der
    Prozess, dann Warten, bis der Buchstabe frei ist; zuletzt - wie bisher - ``mountvol /D``. Ruft man es fuer ein
    schon ausgehaengtes Laufwerk auf, schadet es nicht.

    Returns:
        ``True``, wenn der Buchstabe danach frei ist (``False`` auch ausserhalb von Windows).
    """
    if not IST_WINDOWS:
        return False
    buchstabe = str(laufwerk or "")[:1].upper()
    if not buchstabe.isalpha():
        return False
    ctl = dokanctl_pfad()
    if ctl:
        try:
            # Ohne Ausgabe einzusammeln: Dafuer startet ``subprocess`` Faeden, und am Programmende geht das nicht mehr.
            subprocess.run([ctl, "/u", buchstabe], timeout=15, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                           creationflags=_kein_fenster())
        except (OSError, subprocess.SubprocessError):
            pass
    if mount_proc is not None:
        try:
            if mount_proc.poll() is None:
                mount_proc.terminate()
            mount_proc.wait(timeout=warte_s)
        except Exception:  # noqa: BLE001 - ein nicht beendbarer Prozess darf das Aufraeumen nicht aufhalten
            try:
                mount_proc.kill()
            except Exception:  # noqa: BLE001
                pass
    with _OFFEN_SCHLOSS:
        if mount_proc is None or _OFFEN.get(buchstabe) is mount_proc:
            _OFFEN.pop(buchstabe, None)
    ende = time.monotonic() + max(0.5, warte_s)
    while time.monotonic() < ende:
        if not laufwerk_belegt(buchstabe):
            return True
        time.sleep(0.25)
    try:
        subprocess.run([systembefehl("mountvol"), buchstabe + ":\\", "/D"], timeout=10, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                       creationflags=_kein_fenster())
    except (OSError, subprocess.SubprocessError):
        pass
    return not laufwerk_belegt(buchstabe)
