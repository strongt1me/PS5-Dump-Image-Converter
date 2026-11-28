# -*- coding: utf-8 -*-
"""Ein Programm aus dem erhoehten Konverter heraus ohne Adminrechte starten (nur Windows).

Das Programm startet sich unter Windows mit Adminrechten neu (``_request_elevation``). Was es danach mit
``subprocess.Popen`` startet, erbt diese Rechte - Integritaetsstufe "high". Windows laesst aus einem Fenster niedrigerer
Stufe nichts in ein hoeheres ziehen (UIPI): Aus dem Explorer (Stufe "medium") zeigte das vom Programm gestartete FileZilla
beim Hineinziehen nur den durchgestrichenen Kreis. Ein im Explorer gestartetes FileZilla laeuft auf "medium" (gemessen
28.11.2026) und nimmt Dateien an.

Abhilfe nach dem Muster von Microsoft: das Zugriffstoken der Shell (des Explorers, dem das Desktopfenster gehoert)
kopieren und das Programm mit ``CreateProcessWithTokenW`` damit starten. Es laeuft dann so, als waere es im Explorer
doppelgeklickt worden. Dafuer braucht der Aufrufer das Recht ``SeImpersonatePrivilege`` (erhoehte Administratoren haben
es) und den Dienst "Sekundaere Anmeldung" (seclogon). Fehlt etwas, kommt ``OSError`` - der Aufrufer startet dann wie
bisher.
"""
from __future__ import annotations

import os
import subprocess
import sys
from typing import Sequence

__all__ = ["Kindprozess", "starten", "integritaetsstufe"]

_WAIT_OBJECT_0 = 0x0
_PROCESS_QUERY_INFORMATION = 0x0400
_PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
_TOKEN_ASSIGN_PRIMARY = 0x0001
_TOKEN_DUPLICATE = 0x0002
_TOKEN_QUERY = 0x0008
_TOKEN_ADJUST_DEFAULT = 0x0080
_TOKEN_ADJUST_SESSIONID = 0x0100
_SECURITY_IMPERSONATION = 2
_TOKEN_PRIMARY = 1
_TOKEN_INTEGRITY_LEVEL = 25
_STARTF_USESHOWWINDOW = 0x00000001
_SW_HIDE = 0

#: Integritaetsstufen (letzte Unterkennung der SID) - wie sie ``integritaetsstufe`` meldet.
STUFE_MEDIUM = 0x2000
STUFE_HIGH = 0x3000


def _kernel32():
    import ctypes
    from ctypes import wintypes as wt

    k32 = ctypes.WinDLL("kernel32", use_last_error=True)
    k32.OpenProcess.restype = wt.HANDLE
    k32.OpenProcess.argtypes = [wt.DWORD, wt.BOOL, wt.DWORD]
    k32.CloseHandle.argtypes = [wt.HANDLE]
    k32.WaitForSingleObject.restype = wt.DWORD
    k32.WaitForSingleObject.argtypes = [wt.HANDLE, wt.DWORD]
    k32.GetExitCodeProcess.argtypes = [wt.HANDLE, ctypes.POINTER(wt.DWORD)]
    k32.ProcessIdToSessionId.argtypes = [wt.DWORD, ctypes.POINTER(wt.DWORD)]
    k32.GetCurrentProcessId.restype = wt.DWORD
    return k32


class Kindprozess:
    """Das gestartete Programm - mit ``pid`` und ``poll()`` wie ``subprocess.Popen``, soweit das Programm es braucht."""

    def __init__(self, griff: int, pid: int) -> None:
        self._griff = griff
        self.pid = pid
        self.returncode: int | None = None

    def poll(self) -> int | None:
        if self.returncode is not None or not self._griff:
            return self.returncode
        import ctypes
        from ctypes import wintypes as wt

        k32 = _kernel32()
        if k32.WaitForSingleObject(self._griff, 0) != _WAIT_OBJECT_0:
            return None
        code = wt.DWORD()
        k32.GetExitCodeProcess(self._griff, ctypes.byref(code))
        self.returncode = int(code.value)
        self._schliessen()
        return self.returncode

    def _schliessen(self) -> None:
        if self._griff:
            griff, self._griff = self._griff, 0
            _kernel32().CloseHandle(griff)

    def __del__(self) -> None:
        try:
            self._schliessen()
        except Exception:   # noqa: BLE001 - beim Aufraeumen nichts mehr melden
            pass


def _shell_pid() -> int:
    """Kennung des Shell-Prozesses: der Besitzer des Desktopfensters, sonst ein Explorer derselben Sitzung.

    Den zweiten Weg braucht ein Prozess auf einem Desktop ohne Shell (die Testlaeufe auf dem versteckten Desktop von
    ``scripts/testlauf_versteckt.py``); auf dem Desktop des Anwenders liefert ``GetShellWindow`` den Explorer.
    """
    import ctypes
    from ctypes import wintypes as wt

    u32 = ctypes.WinDLL("user32", use_last_error=True)
    u32.GetShellWindow.restype = wt.HWND
    u32.GetShellWindow.argtypes = []
    u32.GetWindowThreadProcessId.restype = wt.DWORD
    u32.GetWindowThreadProcessId.argtypes = [wt.HWND, ctypes.POINTER(wt.DWORD)]
    fenster = u32.GetShellWindow()
    if fenster:
        pid = wt.DWORD()
        u32.GetWindowThreadProcessId(fenster, ctypes.byref(pid))
        if pid.value:
            return int(pid.value)
    k32 = _kernel32()
    eigene, fremde = wt.DWORD(), wt.DWORD()
    k32.ProcessIdToSessionId(k32.GetCurrentProcessId(), ctypes.byref(eigene))
    try:
        import psutil
    except ImportError as exc:   # aus dem Quelltext ohne psutil: der Aufrufer faengt nur OSError
        raise OSError("keine Shell gefunden und psutil fehlt") from exc

    kandidaten = []
    for prozess in psutil.process_iter(["name", "create_time"]):
        if (prozess.info.get("name") or "").lower() != "explorer.exe":
            continue
        if k32.ProcessIdToSessionId(prozess.pid, ctypes.byref(fremde)) and fremde.value == eigene.value:
            kandidaten.append((prozess.info.get("create_time") or 0.0, prozess.pid))
    if not kandidaten:
        raise OSError("keine Shell (Explorer) in dieser Sitzung gefunden")
    return min(kandidaten)[1]


def starten(befehl: Sequence[str], *, arbeitsordner: str | None = None, ohne_fenster: bool = False) -> Kindprozess:
    """Startet ``befehl`` mit den Rechten der Shell statt mit denen dieses Prozesses.

    ``OSError`` (mit ``winerror``), wenn es nicht geht - etwa ohne Erhoehung (dann fehlt ``SeImpersonatePrivilege``,
    Fehler 1314), ohne den Dienst seclogon (1058) oder ohne Explorer.
    """
    if sys.platform != "win32":
        raise OSError("ohne_erhoehung.starten gibt es nur unter Windows")
    if not befehl:
        raise ValueError("leerer Befehl")
    import ctypes
    from ctypes import wintypes as wt

    class _StartupInfo(ctypes.Structure):
        _fields_ = [("cb", wt.DWORD), ("lpReserved", wt.LPWSTR), ("lpDesktop", wt.LPWSTR), ("lpTitle", wt.LPWSTR),
                    ("dwX", wt.DWORD), ("dwY", wt.DWORD), ("dwXSize", wt.DWORD), ("dwYSize", wt.DWORD),
                    ("dwXCountChars", wt.DWORD), ("dwYCountChars", wt.DWORD), ("dwFillAttribute", wt.DWORD),
                    ("dwFlags", wt.DWORD), ("wShowWindow", wt.WORD), ("cbReserved2", wt.WORD),
                    ("lpReserved2", ctypes.POINTER(ctypes.c_byte)), ("hStdInput", wt.HANDLE),
                    ("hStdOutput", wt.HANDLE), ("hStdError", wt.HANDLE)]

    class _ProzessInfo(ctypes.Structure):
        _fields_ = [("hProcess", wt.HANDLE), ("hThread", wt.HANDLE), ("dwProcessId", wt.DWORD),
                    ("dwThreadId", wt.DWORD)]

    k32 = _kernel32()
    adv = ctypes.WinDLL("advapi32", use_last_error=True)
    adv.OpenProcessToken.argtypes = [wt.HANDLE, wt.DWORD, ctypes.POINTER(wt.HANDLE)]
    adv.DuplicateTokenEx.argtypes = [wt.HANDLE, wt.DWORD, ctypes.c_void_p, ctypes.c_int, ctypes.c_int,
                                     ctypes.POINTER(wt.HANDLE)]
    adv.CreateProcessWithTokenW.argtypes = [wt.HANDLE, wt.DWORD, wt.LPCWSTR, wt.LPWSTR, wt.DWORD, ctypes.c_void_p,
                                            wt.LPCWSTR, ctypes.POINTER(_StartupInfo), ctypes.POINTER(_ProzessInfo)]

    def _fehler(schritt: str) -> OSError:
        code = ctypes.get_last_error()
        return ctypes.WinError(code, "%s: %s" % (schritt, ctypes.FormatError(code).strip()))

    shell = k32.OpenProcess(_PROCESS_QUERY_INFORMATION, False, _shell_pid())
    if not shell:
        raise _fehler("OpenProcess (Shell)")
    shell_token, token = wt.HANDLE(), wt.HANDLE()
    try:
        if not adv.OpenProcessToken(shell, _TOKEN_DUPLICATE, ctypes.byref(shell_token)):
            raise _fehler("OpenProcessToken (Shell)")
        recht = (_TOKEN_QUERY | _TOKEN_ASSIGN_PRIMARY | _TOKEN_DUPLICATE | _TOKEN_ADJUST_DEFAULT
                 | _TOKEN_ADJUST_SESSIONID)
        if not adv.DuplicateTokenEx(shell_token, recht, None, _SECURITY_IMPERSONATION, _TOKEN_PRIMARY,
                                    ctypes.byref(token)):
            raise _fehler("DuplicateTokenEx")
        info = _StartupInfo()
        info.cb = ctypes.sizeof(info)
        if ohne_fenster:
            # Nicht CREATE_NO_WINDOW: CreateProcessWithTokenW setzt laut Microsoft immer CREATE_NEW_CONSOLE, und dann
            # wird CREATE_NO_WINDOW uebergangen. Das versteckte erste Fenster gilt auch fuer die neue Konsole.
            info.dwFlags = _STARTF_USESHOWWINDOW
            info.wShowWindow = _SW_HIDE
        ergebnis = _ProzessInfo()
        zeile = ctypes.create_unicode_buffer(subprocess.list2cmdline(list(befehl)))
        programm = befehl[0] if os.path.isabs(befehl[0]) else None
        if not adv.CreateProcessWithTokenW(token, 0, programm, zeile, 0, None, arbeitsordner or None,
                                           ctypes.byref(info), ctypes.byref(ergebnis)):
            raise _fehler("CreateProcessWithTokenW")
        k32.CloseHandle(ergebnis.hThread)
        return Kindprozess(ergebnis.hProcess, int(ergebnis.dwProcessId))
    finally:
        for griff in (token, shell_token):
            if griff.value:
                k32.CloseHandle(griff)
        k32.CloseHandle(shell)


def integritaetsstufe(pid: int | None = None) -> int:
    """Integritaetsstufe eines Prozesses (``STUFE_MEDIUM``, ``STUFE_HIGH`` ...); ohne ``pid`` die eigene."""
    if sys.platform != "win32":
        raise OSError("nur unter Windows")
    import ctypes
    from ctypes import wintypes as wt

    k32 = _kernel32()
    adv = ctypes.WinDLL("advapi32", use_last_error=True)
    adv.OpenProcessToken.argtypes = [wt.HANDLE, wt.DWORD, ctypes.POINTER(wt.HANDLE)]
    adv.GetTokenInformation.argtypes = [wt.HANDLE, ctypes.c_int, ctypes.c_void_p, wt.DWORD, ctypes.POINTER(wt.DWORD)]
    adv.GetSidSubAuthorityCount.restype = ctypes.POINTER(ctypes.c_ubyte)
    adv.GetSidSubAuthorityCount.argtypes = [ctypes.c_void_p]
    adv.GetSidSubAuthority.restype = ctypes.POINTER(wt.DWORD)
    adv.GetSidSubAuthority.argtypes = [ctypes.c_void_p, wt.DWORD]
    prozess = k32.OpenProcess(_PROCESS_QUERY_LIMITED_INFORMATION, False,
                              k32.GetCurrentProcessId() if pid is None else pid)
    if not prozess:
        raise ctypes.WinError(ctypes.get_last_error())
    token = wt.HANDLE()
    try:
        if not adv.OpenProcessToken(prozess, _TOKEN_QUERY, ctypes.byref(token)):
            raise ctypes.WinError(ctypes.get_last_error())
        puffer = ctypes.create_string_buffer(64)
        laenge = wt.DWORD()
        if not adv.GetTokenInformation(token, _TOKEN_INTEGRITY_LEVEL, puffer, len(puffer), ctypes.byref(laenge)):
            raise ctypes.WinError(ctypes.get_last_error())
        sid = ctypes.cast(puffer, ctypes.POINTER(ctypes.c_void_p))[0]
        return int(adv.GetSidSubAuthority(sid, adv.GetSidSubAuthorityCount(sid)[0] - 1)[0])
    finally:
        if token.value:
            k32.CloseHandle(token)
        k32.CloseHandle(prozess)
