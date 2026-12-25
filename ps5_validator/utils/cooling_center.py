# -*- coding: utf-8 -*-
"""Die Bibliothek spricht mit dem "PS5 Cooling & System Center" auf der Konsole (Port 8086).

Die App kennt den Startbildschirm: welche Spiele es gibt, welches gerade laeuft, Disc, DLC und Dumps. Daraus bekommen
die Karten der Quelle "PS5" ihre Marken und das laufende Spiel seinen Knopf "Spiel beenden". Alles Weitere (starten, ein-
und aushaengen, kopieren, verschieben, loeschen) macht man seit dem 25.12.2026 in der App selbst. Dieses Modul ist die
Leitung dorthin - nichts hier fasst Tk an, alles laesst sich ohne Konsole pruefen (``tests/test_cooling_center.py`` mit
einem kleinen HTTP-Dienst).

Was man ueber den Dienst wissen muss (aus seinem Quelltext, Stand 2.16.0):

* Keine Anmeldung. Er nimmt nur Anfragen an, deren ``Host`` eine IP-Adresse ist, und bei ``POST`` darf kein fremder
  ``Origin`` mitkommen - hier wird nie einer gesendet.
* Kein ``chunked``: Jeder ``POST`` traegt ``Content-Length``, auch ohne Koerper.
* Fehler stehen als ``{"ok": false, "code": ..., "message": <deutscher Satz>}`` im Koerper - auch bei HTTP 200.

Texte: Das Modul importiert keine Uebersetzung. Seine eigenen Saetze stehen in ``MELDUNGEN``; die Oberflaeche reicht
uebersetzte Vorlagen mit denselben Kennungen herein (``texte=``, Schluessel ``library.app.<Kennung>``). Die Saetze der
App selbst (``message``) sind deutsch und werden unveraendert weitergegeben.
"""

from __future__ import annotations

import json
import socket
import urllib.error
import urllib.parse
import urllib.request
from typing import Any, Callable, Mapping

PORT = 8086
#: Sekunden fuer eine gewoehnliche Anfrage; die Spieleliste und das Beenden brauchen laenger.
ZEIT_KURZ = 8.0
ZEIT_START = 35.0
#: Mehr nimmt der Dienst als Koerper nicht an.
KOERPER_GRENZE = 65536

#: Eigene Saetze dieses Moduls (deutsch); die Oberflaeche uebersetzt sie ueber ``library.app.<Kennung>``.
MELDUNGEN: dict[str, str] = {
    # --- Marken, die nur die App kennt ---
    "marke_disc": "DISC",
    "marke_disc_raus": "Disc raus",
    "marke_installiert_prozent": "Installiert {prozent} %",
    "marke_dlc": "{zahl} DLC",
    "marke_gedumpt": "GEDUMPT",
    "marke_unfertig": "UNFERTIG",
    # --- Fehler der Leitung ---
    "nicht_erreichbar": "Das PS5 Cooling & System Center antwortet nicht ({grund}).",
    "antwort_unlesbar": "Die Antwort des PS5 Cooling & System Center ließ sich nicht lesen ({grund}).",
    "abgelehnt": "Die Konsole meldet: {text}",
    "abgelehnt_ohne_text": "Die Konsole hat die Anfrage abgelehnt (HTTP {status}, {code}).",
    "zu_gross": "Die Anfrage ist zu groß für das PS5 Cooling & System Center.",
}


def satz(kennung: str, texte: Mapping[str, str] | None = None, **werte: Any) -> str:
    """Der Satz zu einer Kennung - uebersetzt, wenn ``texte`` ihn hat, sonst der deutsche aus ``MELDUNGEN``."""
    vorlage = (texte or {}).get(kennung) or MELDUNGEN.get(kennung) or kennung
    try:
        return vorlage.format(**werte) if werte else vorlage
    except (KeyError, IndexError, ValueError):
        return vorlage


class Fehler(Exception):
    """Die App war nicht erreichbar, hat Unlesbares geantwortet oder abgelehnt.

    Attributes:
        kennung: Kennung aus ``MELDUNGEN`` (``nicht_erreichbar``, ``antwort_unlesbar``, ``abgelehnt`` ...).
        code: der ``code`` der App bei einer Ablehnung (``other_running``, ``busy`` ...), sonst ``""``.
        status: HTTP-Status, 0 ohne Antwort.
        antwort: der gelesene JSON-Koerper (bei einer Ablehnung), sonst ``{}``.
        werte: Platzhalter des Satzes.
    """

    def __init__(self, kennung: str, *, code: str = "", status: int = 0, antwort: dict | None = None,
                 **werte: Any) -> None:
        self.kennung, self.code, self.status = kennung, code, int(status)
        self.antwort: dict = dict(antwort or {})
        # Status und Code stehen als Platzhalter in "abgelehnt_ohne_text" - sie gehoeren deshalb zu den Werten.
        self.werte = dict({"status": self.status, "code": code}, **werte)
        super().__init__(satz(kennung, None, **self.werte))

    def text(self, texte: Mapping[str, str] | None = None) -> str:
        """Der Satz fuer den Anwender in seiner Sprache."""
        return satz(self.kennung, texte, **self.werte)

    @property
    def erreichbar(self) -> bool:
        """``False``, wenn gar keine Antwort kam (die App laeuft nicht, falsche Adresse, Konsole aus)."""
        return self.kennung != "nicht_erreichbar"


def unerwartet(exc: BaseException) -> Fehler:
    """Eine unerwartete Ausnahme als ``Fehler`` (Kennung ``antwort_unlesbar``) - die Oberflaeche zeigt sie wie jeden anderen."""
    return Fehler("antwort_unlesbar", grund=str(exc) or type(exc).__name__)


Oeffner = Callable[..., Any]


class Leitung:
    """Eine Adresse, ein Port, JSON hin und zurueck. Jede Anfrage ist eine eigene Verbindung (der Dienst schliesst sie)."""

    def __init__(self, host: str, port: int = PORT, *, oeffner: Oeffner | None = None) -> None:
        self.host, self.port = str(host or "").strip(), int(port)
        # Ohne Proxy: Die Konsole steht im eigenen Netz, und ein Systemproxy schriebe einen fremden Host in die Anfrage.
        self._oeffner = oeffner or urllib.request.build_opener(urllib.request.ProxyHandler({})).open

    def adresse(self, pfad: str = "/", query: Mapping[str, str] | None = None) -> str:
        """``http://host:port/pfad?…`` - die ID eines Spiels wird nicht kodiert (der Dienst dekodiert sie nicht)."""
        host = "[%s]" % self.host if ":" in self.host and not self.host.startswith("[") else self.host
        ziel = "http://%s:%d%s" % (host, self.port, pfad if pfad.startswith("/") else "/" + pfad)
        if query:
            ziel += "?" + "&".join("%s=%s" % (k, urllib.parse.quote(str(v), safe="/:._-~") if k != "id" else str(v))
                                   for k, v in query.items())
        return ziel

    def _anfrage(self, methode: str, pfad: str, *, query: Mapping[str, str] | None = None,
                 koerper: Mapping[str, Any] | None = None, zeit: float = ZEIT_KURZ) -> dict:
        daten = b""
        kopf = {"Accept": "application/json", "Connection": "close"}
        if methode == "POST":
            if koerper is not None:
                daten = json.dumps(dict(koerper), ensure_ascii=False, separators=(",", ":")).encode("utf-8")
                kopf["Content-Type"] = "application/json"
            if len(daten) > KOERPER_GRENZE:
                raise Fehler("zu_gross")
            kopf["Content-Length"] = str(len(daten))
        anfrage = urllib.request.Request(self.adresse(pfad, query), data=daten if methode == "POST" else None,
                                         headers=kopf, method=methode)
        status, roh = 0, b""
        try:
            with self._oeffner(anfrage, timeout=zeit) as antwort:
                status = int(getattr(antwort, "status", 200) or 200)
                roh = antwort.read(4 * 1024 * 1024)
        except urllib.error.HTTPError as exc:
            # Eine Ablehnung traegt ihren Grund im Koerper - lesen, nicht wegwerfen.
            status = int(exc.code)
            try:
                roh = exc.read(1024 * 1024)
            except (OSError, ValueError):
                roh = b""
        except (urllib.error.URLError, socket.timeout, TimeoutError, ConnectionError, OSError, ValueError) as exc:
            grund = getattr(exc, "reason", None) or exc
            raise Fehler("nicht_erreichbar", grund=str(grund) or type(exc).__name__) from exc
        try:
            wert = json.loads(roh.decode("utf-8", "replace")) if roh else {}
        except ValueError as exc:
            if status >= 400:
                raise Fehler("abgelehnt_ohne_text", status=status, code="-") from exc
            raise Fehler("antwort_unlesbar", status=status, grund=str(exc)) from exc
        if not isinstance(wert, dict):
            raise Fehler("antwort_unlesbar", status=status, grund=type(wert).__name__)
        if wert.get("ok") is False or status >= 400:
            code = str(wert.get("code") or "")
            text = str(wert.get("message") or "").strip()
            if text:
                raise Fehler("abgelehnt", code=code, status=status, antwort=wert, text=text)
            raise Fehler("abgelehnt_ohne_text", code=code, status=status, antwort=wert)
        return wert

    def holen(self, pfad: str, query: Mapping[str, str] | None = None, *, zeit: float = ZEIT_KURZ) -> dict:
        return self._anfrage("GET", pfad, query=query, zeit=zeit)

    def senden(self, pfad: str, koerper: Mapping[str, Any] | None = None, *, zeit: float = ZEIT_KURZ) -> dict:
        return self._anfrage("POST", pfad, koerper=koerper, zeit=zeit)


# --- Liste und Zustand --------------------------------------------------------------------------------------------

def bibliothek(leitung: Leitung) -> dict:
    """Die Spieleliste der App: ``{"games": [...], "console_fw": ..., ...}``."""
    return leitung.holen("/api/v1/library", zeit=ZEIT_START)


#: ``game.state`` der App, wenn ein Spiel geladen ist (im Vordergrund, pausiert oder im Hintergrund).
_SPIEL_DA = ("läuft", "pausiert", "geladen")


def laufendes_spiel(leitung: Leitung) -> str:
    """Die Title-ID des laufenden Spiels - ``""``, wenn keines laeuft oder die App die ID nicht kennt.

    Die App nennt die ID nicht immer (nur der Fokus ist bekannt: ``title_name`` "Unbekannter Titel (0x...)"); dann
    gilt hier "keines bekannt" - eine Karte laesst sich ohne ID nicht als laufend markieren. Der Wert der App ist
    zwischengespeichert und einige Sekunden alt.
    """
    spiel = leitung.holen("/api/v1/status").get("game")
    if not isinstance(spiel, dict):
        return ""
    kennung = str(spiel.get("title_id") or "").strip().upper()
    zustand = str(spiel.get("state") or "")
    return kennung if kennung and (not zustand or zustand in _SPIEL_DA) else ""


def stand(leitung: Leitung) -> dict:
    """Liste und laufendes Spiel in einem: ``{"spiele": [...], "laeuft": <ID>, "fw": <Konsolen-FW>}``.

    Die Liste ist das Wichtige - faellt nur die Zustandsabfrage aus, gilt "kein Spiel laeuft bekannt".
    """
    antwort = bibliothek(leitung)
    spiele = [s for s in antwort.get("games") or [] if isinstance(s, dict)]
    try:
        laeuft = laufendes_spiel(leitung)
    except Fehler:
        laeuft = ""
    return {"spiele": spiele, "laeuft": laeuft, "fw": str(antwort.get("console_fw") or "")}


def _pfad_gleich(a: str, b: str) -> bool:
    return bool(a) and bool(b) and a.rstrip("/").casefold() == b.rstrip("/").casefold()


def zuordnen(pfad: str, kennung: str, spiele: list[dict]) -> dict | None:
    """Das Spiel der App zu einem Eintrag der Bibliothek: erst ueber den Pfad, dann ueber die Title-ID.

    Zwei Kopien desselben Titels (USB und M.2) haben dieselbe ID; die App fuehrt je ID nur eine Kachel. Passt der Pfad
    einer Kachel, ist sie es. Sonst gilt die ID - aber nur, wenn die Kachel keinen anderen Pfad nennt: Die zweite Kopie
    bekaeme sonst die Marken der ersten und deren "Spiel beenden".
    """
    pfad, kennung = str(pfad or ""), str(kennung or "").strip().upper()
    for spiel in spiele:
        if _pfad_gleich(pfad, str(spiel.get("path") or "")):
            return spiel
    if not kennung:
        return None
    for spiel in spiele:
        if str(spiel.get("title_id") or "").strip().upper() != kennung:
            continue
        eigener = str(spiel.get("path") or "")
        if not eigener or not pfad or spiel.get("format") == "pkg":
            return spiel
        # Ein Abbild liegt als Datei in einer Ablage; die App nennt manchmal den Einhaengepunkt statt der Datei.
        if pfad.casefold().startswith(eigener.rstrip("/").casefold() + "/") \
                or eigener.casefold().startswith(pfad.rstrip("/").casefold() + "/"):
            return spiel
    return None


def marken(spiel: Mapping[str, Any]) -> list[tuple[str, dict, str]]:
    """Die Marken, die nur die App kennt: Disc, Installation, DLC, Dump - ``[(Kennung, Werte, Art), ...]``.

    Art wie die Chips der Bibliothek: ``neutral`` (grau), ``backport`` (gelb), ``gedumpt`` (tuerkis). Format, Firmware
    und Einbauten liest die Bibliothek selbst; sie stehen nicht hier.
    """
    ergebnis: list[tuple[str, dict, str]] = []
    disc = str(spiel.get("disc") or "")
    if disc == "in":
        ergebnis.append(("marke_disc", {}, "neutral"))
    elif disc == "out":
        ergebnis.append(("marke_disc_raus", {}, "backport"))
    einbau = spiel.get("install")
    if isinstance(einbau, dict) and einbau.get("pct") is not None:
        try:
            prozent = int(einbau.get("pct"))
        except (TypeError, ValueError):
            prozent = -1
        if 0 <= prozent < 100:
            ergebnis.append(("marke_installiert_prozent", {"prozent": prozent}, "backport"))
    dlc = spiel.get("dlc")
    if isinstance(dlc, list) and dlc:
        ergebnis.append(("marke_dlc", {"zahl": len(dlc)}, "neutral"))
    dump = str(spiel.get("dump") or "")
    if dump == "done":
        ergebnis.append(("marke_gedumpt", {}, "gedumpt"))
    elif dump == "unfinished":
        ergebnis.append(("marke_unfertig", {}, "backport"))
    return ergebnis


# --- Spiel beenden --------------------------------------------------------------------------------------

def beenden(leitung: Leitung, kennung: str) -> dict:
    """Beendet das laufende Spiel (ohne Rueckfrage der Konsole - die Oberflaeche fragt vorher)."""
    return leitung.senden("/api/v1/library/close", {"id": kennung}, zeit=ZEIT_START)


def beenden_stand(leitung: Leitung) -> dict:
    """``{"state": idle|closing|starting|done|failed, "message": ...}``."""
    return leitung.holen("/api/v1/library/close")
