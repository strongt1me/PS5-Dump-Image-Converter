# -*- coding: utf-8 -*-
"""Die Bibliothek spricht mit dem "PS5 Cooling & System Center" auf der Konsole (Port 8086).

Seit v2.0.10 sehen die Karten der Bibliothek aus wie im Bereich "Spiele" dieser App und tragen dieselben Knoepfe. Fuer
Spiele auf der Konsole erledigt die App die Arbeit: Sie kennt den Startbildschirm, haengt ueber ShadowMountPlus ein und
aus, kopiert, verschiebt und loescht. Dieses Modul ist die Leitung dorthin - nichts hier fasst Tk an, alles laesst sich
ohne Konsole pruefen (``tests/test_cooling_center.py`` mit einem kleinen HTTP-Dienst).

Was man ueber den Dienst wissen muss (aus seinem Quelltext, Stand 2.16.0):

* Keine Anmeldung. Er nimmt nur Anfragen an, deren ``Host`` eine IP-Adresse ist, und bei ``POST`` darf kein fremder
  ``Origin`` mitkommen - hier wird nie einer gesendet.
* Kein ``chunked``: Jeder ``POST`` traegt ``Content-Length``, auch ohne Koerper.
* Fehler stehen als ``{"ok": false, "code": ..., "message": <deutscher Satz>}`` im Koerper - auch bei HTTP 200.
* Es laeuft immer nur ein Dateiauftrag (kopieren, verschieben, loeschen, konvertieren) gleichzeitig.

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
#: Sekunden fuer eine gewoehnliche Anfrage; Einhaengen und Plaene brauchen laenger (die App wartet auf ShadowMountPlus).
ZEIT_KURZ = 8.0
ZEIT_START = 35.0
ZEIT_EINHAENGEN = 75.0
ZEIT_PLAN = 125.0
#: Mehr nimmt der Dienst als Koerper nicht an.
KOERPER_GRENZE = 65536

#: Eigene Saetze dieses Moduls (deutsch); die Oberflaeche uebersetzt sie ueber ``library.app.<Kennung>``.
MELDUNGEN: dict[str, str] = {
    # --- warum ein Knopf gesperrt ist (wie die Hinweise der App) ---
    "start_laeuft": "Das Spiel läuft schon.",
    "start_ohne_link": "Für diese Kachel gibt es keinen Startlink.",
    "kopieren_pkg": "Installierte Spiele (PKG) lassen sich nicht kopieren: Es gibt weder einen Ordner noch eine "
                    "Abbilddatei.",
    "ohne_pfad": "Wo die Spieldaten dieses Titels liegen, ist nicht bekannt.",
    "kopieren_nicht": "Dieses Spiel lässt sich nicht kopieren.",
    "verschieben_pkg": "Installierte Spiele (PKG) lassen sich nicht verschieben.",
    "nur_smp": "Nur für Spiele, die ShadowMountPlus verwaltet.",
    "verschieben_nicht": "ShadowMountPlus kann dieses Spiel gerade nicht verschieben (Laufwerk nicht erreichbar, oder "
                         "es bietet die Funktion nicht an).",
    "konvertieren_pkg": "Installierte Spiele (PKG) lassen sich nicht konvertieren.",
    "konvertieren_nicht": "Konvertieren geht nur bei Dump-Ordnern und bei Abbildern (exFAT, ffpkg, ffpfs, ffpfsc).",
    "ampr_pkg": "Installierte Spiele (PKG) haben keinen Spielordner.",
    "pfad_pkg": "Ein installiertes Spiel (PKG) liegt nicht als Ordner oder Abbild vor.",
    "einhaengen_pkg": "Installierte Spiele (PKG) hängt ShadowMountPlus nicht ein.",
    "einhaengen_laeuft": "Das Spiel läuft gerade. Erst beenden, dann aus- oder einhängen.",
    "einhaengen_alt": "Aus- und Einhängen braucht ShadowMountPlus ab 1.7beta10.",
    "nicht_eingehaengt": "Das Spiel ist nicht eingehängt.",
    "beenden_laeuft_nicht": "Dieses Spiel läuft gerade nicht.",
    # --- die App selbst ---
    "app_fehlt": "Dafür muss das PS5 Cooling & System Center auf der Konsole laufen (Port 8086). Sende es über "
                 "„Konsole & Payloads“ und drücke danach „Aktualisieren“.",
    "app_prueft": "Die Bibliothek fragt die Konsole noch ab – bitte gleich noch einmal.",
    "app_kennt_nicht": "Das PS5 Cooling & System Center führt diesen Titel nicht in seiner Spieleliste.",
    "nur_konsole": "Das gibt es nur für Spiele auf der Konsole (Quelle „PS5“).",
    "loeschen_rechner": "Die Bibliothek löscht nur Spiele auf der Konsole. Dateien auf dem Rechner löschst du im "
                        "Dateimanager deines Rechners – „Pfad öffnen“ zeigt sie dir.",
    # --- warum ein Ziel nicht geht (Kopieren, Verschieben, Konvertieren) ---
    "ziel_fat32": "FAT32 nimmt keine Datei über 4 GB auf.",
    "ziel_platz": "Zu wenig Platz auf diesem Laufwerk.",
    "ziel_pfad_lang": "Ein Pfad im Spiel würde dort zu lang.",
    "ziel_gibt_es": "Dort gibt es das Spiel schon.",
    "ziel_hier": "Hier liegt das Spiel schon.",
    "ziel_ps4": "Ein PS4-Spiel für ShadowMountPlus geht nur auf USB oder M.2.",
    "ziel_ps4_abbild": "Das Abbild eines PS4-Spiels darf nur auf ein USB- oder M.2-Laufwerk.",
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
    "pruefung_verbietet": "Die Vorprüfung der Konsole erlaubt den Start nicht.",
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
    bekaeme sonst Knoepfe, die auf die erste wirken (verschieben, loeschen).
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


#: Die Knoepfe, die fuer ein Spiel auf der Konsole ueber die App laufen.
APP_KNOEPFE = ("kopieren", "verschieben", "konvertieren", "ampr", "loeschen", "pfad", "einhaengen", "aushaengen")


def knopf_lage(spiel: Mapping[str, Any], *, laeuft: bool) -> dict[str, tuple[bool, str]]:
    """Welche Knoepfe der Karte fuer dieses Spiel der App greifen: ``name -> (greift, Kennung des Grundes)``.

    Dieselben Regeln und Gruende wie die Karten der App (``gmButtons``). ``einhaengen`` steht fuer "Einhaengen" und,
    bei eingehaengtem Spiel, fuer "Neu einhaengen" - ``eingehaengt`` sagt, welches von beiden.

    "Konvertieren" greift wie in der App auch dann, wenn sie fuer ein Abbild nur das Entpacken anbietet
    (``can_unpack`` ohne ``can_convert``): Ihre Karte oeffnet dann den Entpack-Dialog, hier das Auftragsfenster
    ``entpacken`` (``konvertier_art``). An der Konsole gelesen am 23.12.2026 (App 2.16.0): Das traf 3 von 43 Spielen,
    alle ``.ffpfsc``; ihr Konvertierplan nannte keines der Abbildformate, die das Auftragsfenster anbietet.
    """
    pkg = spiel.get("format") == "pkg"
    pfad = bool(spiel.get("path"))
    ohne = "kopieren_pkg" if pkg else ("ohne_pfad" if not pfad else "kopieren_nicht")
    einhaengen_ok = bool(spiel.get("can_remount")) and not laeuft
    einhaengen_grund = ("einhaengen_pkg" if pkg else "nur_smp" if not spiel.get("smp")
                        else "einhaengen_laeuft" if laeuft else "einhaengen_alt")
    eingehaengt = bool(spiel.get("mounted"))
    return {
        "start": (bool(spiel.get("can_launch")) and not laeuft, "start_laeuft" if laeuft else "start_ohne_link"),
        "kopieren": (bool(spiel.get("can_copy")), ohne),
        "verschieben": (bool(spiel.get("can_move")),
                        "verschieben_pkg" if pkg else "nur_smp" if not spiel.get("smp") else "verschieben_nicht"),
        "konvertieren": (bool(spiel.get("can_convert") or spiel.get("can_unpack")),
                         "konvertieren_pkg" if pkg else "ohne_pfad" if not pfad else "konvertieren_nicht"),
        "ampr": (not pkg and pfad, "ampr_pkg" if pkg else ohne),
        "loeschen": (True, ""),
        "pfad": (pfad and not pkg, "pfad_pkg" if pkg else ohne),
        "einhaengen": (einhaengen_ok, einhaengen_grund),
        "aushaengen": (einhaengen_ok and eingehaengt, "nicht_eingehaengt" if einhaengen_ok else einhaengen_grund),
    }


def konvertier_art(spiel: Mapping[str, Any]) -> str:
    """Welches Auftragsfenster "Konvertieren" fuer dieses Spiel oeffnet: ``konvertieren`` oder ``entpacken``.

    ``entpacken``, wenn die App fuer das Abbild nur das Entpacken anbietet (``can_unpack`` ohne ``can_convert``).
    """
    return "entpacken" if spiel.get("can_unpack") and not spiel.get("can_convert") else "konvertieren"


def ordner_von(spiel: Mapping[str, Any]) -> str:
    """Der Ordner, den "Pfad oeffnen" zeigt: der Spielordner, bei einer Abbilddatei der Ordner darueber."""
    pfad = str(spiel.get("path") or "").rstrip("/")
    if not pfad:
        return ""
    if spiel.get("format") in ("exfat", "ffpkg", "ffpfs", "ffpfsc", "image"):
        return pfad.rsplit("/", 1)[0] or "/"
    return pfad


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


# --- Spiel starten und beenden --------------------------------------------------------------------------------------

def beenden(leitung: Leitung, kennung: str) -> dict:
    """Beendet das laufende Spiel (ohne Rueckfrage der Konsole - die Oberflaeche fragt vorher)."""
    return leitung.senden("/api/v1/library/close", {"id": kennung}, zeit=ZEIT_START)


def beenden_stand(leitung: Leitung) -> dict:
    """``{"state": idle|closing|starting|done|failed, "message": ...}``."""
    return leitung.holen("/api/v1/library/close")


# --- Ein- und Aushaengen ueber ShadowMountPlus --------------------------------------------------------------------

EINHAENGE_AKTIONEN = ("mount", "unmount", "remount")


def einhaengen(leitung: Leitung, kennung: str, aktion: str) -> dict:
    """``aktion``: ``mount``, ``unmount`` oder ``remount``. Die App wartet, bis ShadowMountPlus fertig ist (bis 70 s)."""
    if aktion not in EINHAENGE_AKTIONEN:
        raise ValueError("aktion: %r" % (aktion,))
    return leitung.senden("/api/v1/library/remount", {"id": kennung, "action": aktion}, zeit=ZEIT_EINHAENGEN)


# --- Kopieren, Verschieben, Loeschen: Plan, Start, Stand, Abbruch ---------------------------------------------------

KOPIER_ARTEN = ("homebrew", "kraken", "backup")


def kopierplan(leitung: Leitung, kennung: str) -> dict:
    return leitung.holen("/api/v1/library/copy/plan", {"id": kennung}, zeit=ZEIT_PLAN)


def plan_ist_ps4(plan: Mapping[str, Any], plattform: str = "") -> bool:
    """Gehoert der Plan zu einem PS4-Spiel? Wie die Seite der App (``planIsPs4``).

    Das Feld ``ps4`` nennt nur der Konvertierplan; sonst zaehlt eine Title-ID ``CUSA...`` oder die Plattform aus der
    Spieleliste (``plattform``, das Feld ``platform`` des Spiels).
    """
    return (bool(plan.get("ps4")) or str(plan.get("title_id") or "").upper().startswith("CUSA")
            or str(plattform or "").upper() == "PS4")


def _usb_oder_m2(mount: str) -> bool:
    """Ein USB- oder M.2-Laufwerk (``/mnt/usb...``, ``/mnt/ext...``) - so unterscheidet auch die App."""
    return str(mount).startswith(("/mnt/usb", "/mnt/ext"))


def kopierziele(plan: Mapping[str, Any], plattform: str = "") -> list[dict]:
    """Die Ziele eines Kopierplans, flach: je Laufwerk und Art eine Zeile.

    ``{"mount", "art", "pfad", "laufwerk", "frei", "geht", "grund"}`` - ``grund`` ist eine der Kennungen
    ``ziel_fat32``, ``ziel_platz``, ``ziel_pfad_lang``, ``ziel_hier``, ``ziel_gibt_es``, ``ziel_ps4`` oder ``""``.
    Das Laufwerk, auf dem das Original liegt, bleibt in der Liste (eine Sicherung daneben ist erlaubt, wenn die App
    sie anbietet).

    Zwei Gruende stehen nicht als Feld im Plan; die Seite der App leitet sie selbst ab (``cpBlocked``), und so auch
    hier. An der Konsole gelesen am 23.12.2026 (App 2.16.0): Der Plan nennt auf dem Laufwerk des Originals auch dessen
    eigenen Pfad als Ziel (``source``) - das ist "hier", nicht "gibt es schon". Und ein PS4-Spiel nimmt der Start fuer
    ShadowMountPlus nur auf USB oder M.2 an (aus dem Speicher der Konsole eingehaengt, bringt es sie zum Absturz); der
    Plan fuehrt das Ziel im Speicher der Konsole trotzdem.
    """
    ps4 = plan_ist_ps4(plan, plattform)
    quelle = str(plan.get("source") or "").rstrip("/")
    zeilen: list[dict] = []
    for ziel in plan.get("targets") or []:
        if not isinstance(ziel, dict) or not ziel.get("mount"):
            continue
        for art in KOPIER_ARTEN:
            weg = ziel.get(art)
            if not isinstance(weg, dict) or not weg.get("path"):
                continue
            grund = ""
            if ziel.get("fat32_too_big"):
                grund = "ziel_fat32"
            elif weg.get("path_too_long"):
                grund = "ziel_pfad_lang"
            elif quelle and str(weg["path"]).rstrip("/") == quelle:
                grund = "ziel_hier"
            elif weg.get("exists") and not weg.get("unfinished"):
                grund = "ziel_gibt_es"
            elif weg.get("enough_space") is False or ziel.get("enough_space") is False:
                grund = "ziel_platz"
            elif art == "homebrew" and ps4 and not _usb_oder_m2(ziel["mount"]):
                grund = "ziel_ps4"
            zeilen.append({"mount": str(ziel["mount"]), "art": art, "pfad": str(weg["path"]),
                           "laufwerk": str(ziel.get("label") or ziel["mount"]), "fs": str(ziel.get("fs") or ""),
                           "frei": int(ziel.get("free_bytes") or 0), "geht": not grund, "grund": grund,
                           "fortsetzen": bool(weg.get("unfinished")), "hier": bool(ziel.get("source_here"))})
    return zeilen


def kopieren(leitung: Leitung, kennung: str, mount: str, art: str) -> dict:
    if art not in KOPIER_ARTEN:
        raise ValueError("art: %r" % (art,))
    return leitung.senden("/api/v1/library/copy", {"id": kennung, "target": mount, "mode": art}, zeit=ZEIT_START)


def kopierstand(leitung: Leitung) -> dict:
    return leitung.holen("/api/v1/library/copy")


def kopieren_abbrechen(leitung: Leitung) -> dict:
    return leitung.senden("/api/v1/library/copy/cancel")


def verschiebeplan(leitung: Leitung, kennung: str) -> dict:
    return leitung.holen("/api/v1/library/storage/plan", {"id": kennung, "op": "move"}, zeit=ZEIT_PLAN)


def _lagerziele(plan: Mapping[str, Any], *, hier_sperrt: bool) -> list[dict]:
    """Die Ziele eines Plans von ``storage/plan`` (Verschieben und Entpacken teilen sich die Form)."""
    zeilen: list[dict] = []
    for ziel in plan.get("destinations") or []:
        if not isinstance(ziel, dict) or not ziel.get("path"):
            continue
        grund = ""
        if hier_sperrt and ziel.get("here"):
            grund = "ziel_hier"
        elif ziel.get("fat32_too_big"):
            grund = "ziel_fat32"
        elif ziel.get("target_exists"):
            grund = "ziel_gibt_es"
        elif ziel.get("enough_space") is False:
            grund = "ziel_platz"
        zeilen.append({"pfad": str(ziel["path"]), "laufwerk": str(ziel.get("drive") or ziel["path"]),
                       "fs": str(ziel.get("fs") or ""), "frei": int(ziel.get("free_bytes") or 0),
                       "ziel": str(ziel.get("target") or ""), "neu": ziel.get("exists") is False,
                       "geht": not grund, "grund": grund})
    return zeilen


def verschiebeziele(plan: Mapping[str, Any]) -> list[dict]:
    """Die Ziele eines Verschiebeplans: ``{"pfad", "laufwerk", "fs", "frei", "ziel", "neu", "geht", "grund"}``.

    ``pfad`` ist, was der Start als ``target`` bekommt (``destinations[].path``, nicht das Laufwerk). ``neu`` heisst:
    Den Ordner gibt es noch nicht, ShadowMountPlus legt ihn an.
    """
    return _lagerziele(plan, hier_sperrt=True)


def verschieben(leitung: Leitung, kennung: str, zielpfad: str) -> dict:
    return leitung.senden("/api/v1/library/storage", {"id": kennung, "op": "move", "target": zielpfad},
                          zeit=ZEIT_START)


def verschiebestand(leitung: Leitung) -> dict:
    return leitung.holen("/api/v1/library/storage")


def verschieben_abbrechen(leitung: Leitung) -> dict:
    return leitung.senden("/api/v1/library/storage/cancel")


# --- Entpacken auf der Konsole (ShadowMountPlus, derselbe Auftrag wie das Verschieben) --------------------------------

def entpackplan(leitung: Leitung, kennung: str) -> dict:
    """Wohin sich das Abbild entpacken laesst. Die App lehnt ab (409), wenn das Spiel schon als Ordner vorliegt."""
    return leitung.holen("/api/v1/library/storage/plan", {"id": kennung, "op": "unpack"}, zeit=ZEIT_PLAN)


def entpackziele(plan: Mapping[str, Any]) -> list[dict]:
    """Die Ziele eines Entpackplans - Form wie ``verschiebeziele``.

    ``ziel`` ist der Ordner, der entsteht (``<Ziel>/<Title-ID>``). Anders als beim Verschieben sperrt der Ordner, in
    dem das Abbild liegt, nicht: Der Dump-Ordner entsteht daneben.
    """
    return _lagerziele(plan, hier_sperrt=False)


def entpacken(leitung: Leitung, kennung: str, zielpfad: str) -> dict:
    """Startet das Entpacken nach ``zielpfad`` (ein ``pfad`` aus ``entpackziele``).

    Das Abbild bleibt liegen: ``orig_after`` wird nie gesendet (Vorgabe der App: behalten). Loeschen kann der Anwender
    es danach selbst - mit dem Knopf "Loeschen", der vorher zeigt, was verschwindet.
    """
    return leitung.senden("/api/v1/library/storage", {"id": kennung, "op": "unpack", "target": zielpfad},
                          zeit=ZEIT_START)


def loeschplan(leitung: Leitung, kennung: str) -> dict:
    """Was geloescht wuerde - samt der einmaligen Marke ``confirm`` (10 Minuten gueltig)."""
    return leitung.senden("/api/v1/library/delete/plan", {"kind": "game", "id": kennung}, zeit=ZEIT_PLAN)


def loeschen(leitung: Leitung, kennung: str, marke: str) -> dict:
    """Loescht, was der Plan genannt hat. Ohne die Marke des Plans lehnt die App ab."""
    return leitung.senden("/api/v1/library/delete", {"kind": "game", "id": kennung, "confirm": marke},
                          zeit=ZEIT_START)


def loeschstand(leitung: Leitung) -> dict:
    return leitung.holen("/api/v1/library/delete")


# --- Konvertieren auf der Konsole -------------------------------------------------------------------------------------

#: Die Abbildformate, die die Bibliothek selbst anbietet. Pakete (``fpkg``, ``ps4pkg``) haben in der App eigene
#: Einstellungen (Kompression, DLC, NP-Bindung) - dafuer bleibt deren Seite zustaendig.
KONVERTIER_FORMATE = ("ffpfsc", "exfat", "ffpkg")


def konvertierplan(leitung: Leitung, kennung: str) -> dict:
    return leitung.holen("/api/v1/library/convert/plan", {"id": kennung}, zeit=ZEIT_PLAN)


def konvertierformate(plan: Mapping[str, Any]) -> list[tuple[str, str]]:
    """Die Formate, in die sich dieses Spiel wandeln laesst: ``[(Format, Hinderungsgrund der App oder ""), ...]``."""
    angebot = [str(op) for op in plan.get("ops") or []]
    return [(op, str(plan.get(op + "_error") or "")) for op in KONVERTIER_FORMATE if op in angebot]


def konvertierziele(plan: Mapping[str, Any], op: str, plattform: str = "") -> list[dict]:
    """Die Ziele eines Konvertierplans fuer ein Format - Zeilen wie bei ``kopierziele``.

    Wie die Seite der App (``cvBlocked``): Das Abbild eines PS4-Spiels darf fuer ShadowMountPlus und als Sicherung nur
    auf USB oder M.2, fuer Kraken Mount auf jedes Laufwerk (``ziel_ps4_abbild``). Der Plan sagt das nicht je Ziel; an
    der Konsole gelesen am 23.12.2026: Die Vorpruefung lehnt ein solches Ziel im Speicher der Konsole ab.
    """
    ps4 = plan_ist_ps4(plan, plattform)
    zeilen: list[dict] = []
    for ziel in plan.get("targets") or []:
        if not isinstance(ziel, dict) or not ziel.get("mount"):
            continue
        fat32 = ziel.get("fat32_too_big_ffpkg") if op == "ffpkg" else ziel.get("fat32_too_big")
        for art in KOPIER_ARTEN:
            weg = ziel.get(art)
            datei = weg.get(op) if isinstance(weg, dict) else None
            if not isinstance(datei, dict) or not datei.get("path"):
                continue
            grund = ""
            if fat32:
                grund = "ziel_fat32"
            elif datei.get("exists") and not datei.get("unfinished"):
                grund = "ziel_gibt_es"
            elif datei.get("enough_space") is False or ziel.get("enough_space") is False:
                grund = "ziel_platz"
            elif art != "kraken" and ps4 and not _usb_oder_m2(ziel["mount"]):
                grund = "ziel_ps4_abbild"
            zeilen.append({"mount": str(ziel["mount"]), "art": art, "pfad": str(datei["path"]),
                           "laufwerk": str(ziel.get("label") or ziel["mount"]), "fs": str(ziel.get("fs") or ""),
                           "frei": int(ziel.get("free_bytes") or 0), "geht": not grund, "grund": grund,
                           "fortsetzen": bool(datei.get("unfinished")), "hier": bool(ziel.get("source_here"))})
    return zeilen


def konvertieren_pruefen(leitung: Leitung, kennung: str, op: str, mount: str, art: str) -> dict:
    """Die Vorpruefung der App: ``{"checks": [{"level": ok|warn|error, "text", "hint"?}], "can_start": bool, ...}``.

    Der Start selbst prueft Platz und FAT32 nicht, bevor er antwortet - deshalb vorher fragen.
    """
    return leitung.senden("/api/v1/library/convert/check",
                          {"id": kennung, "op": op, "target": mount, "mode": art}, zeit=ZEIT_PLAN)


def pruefung_einwand(pruefung: Mapping[str, Any]) -> "Fehler | None":
    """Was eine Vorpruefung (``konvertieren_pruefen``) gegen den Start hat - ``None``, wenn nichts.

    Die Saetze der Maengel schreibt die App (``checks`` mit ``level == "error"``). Verbietet sie den Start, ohne einen
    Satz zu nennen, steht der eigene da (``pruefung_verbietet``).
    """
    harte = [c for c in pruefung.get("checks") or [] if isinstance(c, dict) and c.get("level") == "error"]
    saetze = [str(c.get("text") or "").strip() for c in harte]
    saetze = [s for s in saetze if s]
    if saetze:
        return Fehler("abgelehnt", code="convert_check", antwort=dict(pruefung), text=" ".join(saetze))
    if harte or pruefung.get("can_start") is False:
        return Fehler("pruefung_verbietet", code="convert_check", antwort=dict(pruefung))
    return None


def konvertieren(leitung: Leitung, kennung: str, op: str, mount: str, art: str) -> dict:
    """Startet die Umwandlung mit den Vorgaben der App (volle Nachpruefung, Name der Quelle, Original bleibt)."""
    if op not in KONVERTIER_FORMATE:
        raise ValueError("op: %r" % (op,))
    if art not in KOPIER_ARTEN:
        raise ValueError("art: %r" % (art,))
    return leitung.senden("/api/v1/library/convert", {"id": kennung, "op": op, "target": mount, "mode": art},
                          zeit=ZEIT_START)


def konvertierstand(leitung: Leitung) -> dict:
    return leitung.holen("/api/v1/library/convert")


def konvertieren_abbrechen(leitung: Leitung) -> dict:
    return leitung.senden("/api/v1/library/convert/cancel")


# --- Stand eines laufenden Auftrags, einheitlich ----------------------------------------------------------------------

#: Zustaende, mit denen ein Auftrag der App zu Ende ist - und wie.
_ENDE = {"done": "fertig", "completed": "fertig", "failed": "fehler", "cancelled": "abgebrochen"}


def auftragsstand(art: str, antwort: Mapping[str, Any]) -> dict:
    """Macht aus dem Stand eines Auftrags der App eine Form fuer die Anzeige.

    Args:
        art: ``kopieren``, ``verschieben``, ``entpacken``, ``konvertieren`` oder ``loeschen``.
        antwort: die Antwort von ``kopierstand``, ``verschiebestand``, ``konvertierstand`` oder ``loeschstand``.

    Returns:
        ``{"ende": ""|"fertig"|"fehler"|"abgebrochen", "ruht": bool, "prozent": 0..100|None, "erledigt": int,
        "gesamt": int, "prueft": bool, "tempo": int, "rest": int|None, "zustand": <state der App>, "fehler": str,
        "datei": str}``.
        ``ruht`` heisst: Die App kennt gerade keinen solchen Auftrag (``idle``). ``prueft`` heisst: Geschrieben ist
        alles, die App liest gerade zurueck - ``erledigt`` und ``gesamt`` zaehlen dann das Nachgepruefte.
    """
    zustand = str(antwort.get("state") or "")
    ende = _ENDE.get(zustand, "")
    fehler = str(antwort.get("error") or antwort.get("result_error") or "")
    if ende == "abgebrochen":
        # ShadowMountPlus nennt den Abbruch selbst als Fehler ("Operation canceled", an der Konsole gelesen am
        # 23.12.2026) - unter "Der Auftrag wurde abgebrochen." sagt das nichts Neues, und es ist englisch.
        fehler = ""
    prueft = False
    prozent: float | None = None
    erledigt = gesamt = tempo = 0
    rest: int | None = None
    if art == "kopieren":
        gesamt = int(antwort.get("total_bytes") or 0)
        erledigt = int(antwort.get("done_bytes") or 0)
        geprueft = int(antwort.get("checked_bytes") or 0)
        if gesamt > 0:
            # Kopieren und Nachpruefen zaehlen je zur Haelfte - wie der Balken der App.
            prozent = (erledigt + geprueft) * 100.0 / (2 * gesamt)
            # Alles kopiert, noch nicht alles zurueckgelesen: Sonst stuende dort "51 % - 323 MiB von 323 MiB" (so an
            # der Konsole gelesen am 23.12.2026).
            if erledigt >= gesamt > geprueft and not ende:
                prueft, erledigt = True, geprueft
        tempo = int(antwort.get("bytes_per_s") or 0)
        if antwort.get("eta_s") is not None:
            rest = int(antwort.get("eta_s") or 0)
    elif art in ("verschieben", "entpacken"):
        gesamt = int(antwort.get("total_bytes") or 0)
        erledigt = int(antwort.get("processed_bytes") or 0)
        if antwort.get("progress_percent") is not None:
            prozent = float(antwort.get("progress_percent") or 0)
        elif gesamt > 0:
            prozent = erledigt * 100.0 / gesamt
        tempo = int(antwort.get("speed_bytes_per_second") or 0)
    elif art == "konvertieren":
        # Kein Prozentfeld: beim Schreiben zaehlen die geschriebenen Bytes, beim Nachpruefen die geprueften - je zur
        # Haelfte, damit der Balken nicht zweimal von vorn laeuft.
        gesamt = int(antwort.get("total_bytes") or 0)
        erledigt = int(antwort.get("done_bytes") or 0)
        pruef_gesamt = int(antwort.get("check_total_bytes") or 0)
        geprueft = int(antwort.get("check_done_bytes") or 0)
        if zustand == "verifying" and pruef_gesamt > 0:
            prozent = 50.0 + geprueft * 50.0 / pruef_gesamt
            prueft, erledigt, gesamt = True, geprueft, pruef_gesamt
        elif zustand == "writing" and gesamt > 0:
            prozent = erledigt * 50.0 / gesamt
        tempo = int(antwort.get("bytes_per_s") or 0)
        if antwort.get("eta_s") is not None:
            rest = int(antwort.get("eta_s") or 0)
    else:
        gesamt = int(antwort.get("bytes_total") or 0)
        erledigt = int(antwort.get("bytes_done") or 0)
        if antwort.get("percent") is not None:
            prozent = float(antwort.get("percent") or 0)
        elif gesamt > 0:
            prozent = erledigt * 100.0 / gesamt
    if ende == "fertig":
        prozent = 100.0
    if prozent is not None:
        prozent = max(0.0, min(100.0, prozent))
    return {"ende": ende, "ruht": zustand in ("", "idle"), "prozent": prozent, "erledigt": erledigt,
            "gesamt": gesamt, "prueft": prueft, "tempo": tempo, "rest": rest, "zustand": zustand, "fehler": fehler,
            "datei": str(antwort.get("current") or ""), "ziel": str(antwort.get("target") or ""),
            "hinweis": str(antwort.get("note") or "")}


#: Je Auftragsart: Plan holen, Stand holen, abbrechen (``None`` = die App bietet keinen Abbruch).
AUFTRAEGE: dict[str, dict[str, Any]] = {
    "kopieren": {"stand": kopierstand, "abbrechen": kopieren_abbrechen},
    "verschieben": {"stand": verschiebestand, "abbrechen": verschieben_abbrechen},
    # Entpacken ist bei ShadowMountPlus derselbe Auftrag wie Verschieben - Stand und Abbruch gehen denselben Weg.
    "entpacken": {"stand": verschiebestand, "abbrechen": verschieben_abbrechen},
    "konvertieren": {"stand": konvertierstand, "abbrechen": konvertieren_abbrechen},
    "loeschen": {"stand": loeschstand, "abbrechen": None},
}


def groesse_text(zahl: Any) -> str:
    """Eine Bytezahl lesbar: ``734 B``, ``12.4 MiB``, ``61.8 GiB``."""
    try:
        wert = float(max(0, int(zahl or 0)))
    except (TypeError, ValueError):
        wert = 0.0
    einheit = "B"
    for einheit in ("B", "KiB", "MiB", "GiB", "TiB"):
        if wert < 1024.0 or einheit == "TiB":
            break
        wert /= 1024.0
    return "%d B" % wert if einheit == "B" else "%.1f %s" % (wert, einheit)


def seitenadresse(host: str, seite: str = "games", port: int = PORT) -> str:
    """Die Adresse einer Seite der App fuer Browser oder Webansicht: ``games`` (Spiele) oder ``files`` (Dateien)."""
    return Leitung(host, port).adresse("/", {"seite": seite})
