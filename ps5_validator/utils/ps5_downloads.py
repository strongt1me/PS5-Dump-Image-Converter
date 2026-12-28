"""Adressen, Einordnung und Zielpfade fuer heruntergeladene PS5-Update-Pakete.

Reine Logik ohne GUI- und Netzbezug, damit sie fuer sich pruefbar bleibt; das
Herunterladen selbst liegt in der Oberflaeche.

Hintergrund: Die Update-Pakete liegen auf Sonys Auslieferungsnetz unter einer
Adresse dieser Form (am 16.08.2026 an einer echten Datei nachgemessen)::

    http://gst.prod.dl.playstation.net/gst/prod/00/PPSA19015_00/app/pkg/5/
        f_2f6a8429bc090a765d66f5d3d46b0db710967ef4b40c57005ba8e5ce4b6abff4/
        UP8016-PPSA19015_00-0489895718491618.pkg

Der Abruf laeuft ueber einfaches HTTP, ohne Anmeldung, und der Server
beantwortet Bereichsanfragen (``Accept-Ranges: bytes``) - Downloads lassen sich
also fortsetzen. Der Abschnitt ``f_<64 Hex>`` ist undurchsichtig und entsteht
erst beim Aufloesen der Adresse; dieser Schritt bleibt bewusst beim Nutzer.
"""
from __future__ import annotations

import json
import os
import re
from urllib.parse import urlparse

#: Hosts, von denen Pakete angenommen werden.
ERLAUBTE_HOSTS: tuple[str, ...] = (
    "gst.prod.dl.playstation.net",
    "gst.prod.dl.playstation.com",
)

#: Zielordner unterhalb des gewaehlten Speicherorts.
ORDNER_UPDATE = "PS5 Spiele Updates"
ORDNER_PATCH = "Patches"

ART_UPDATE = "update"
ART_PATCH = "patch"

# UP8016-PPSA19015_00-0489895718491618
_CONTENT_ID_RE = re.compile(r"([A-Z]{2}\d{4})-((?:PPSA|CUSA|PLAS)\d{5})_(\d{2})-([A-Z0-9]{16})")

#: Ein Dateiname, der sich gefahrlos an den Zielordner haengen laesst (keine Trenner, kein "..", keine Sonderzeichen).
_SICHERER_NAME = re.compile(r"[A-Za-z0-9][A-Za-z0-9._-]*")

#: Der Pfadabschnitt ``f_<Hex>``, der eine Fassung eines Pakets kennzeichnet - der Dateiname allein tut das nicht:
#: Verschiedene Fassungen eines Titels tragen denselben Namen (``.../app/pkg/<n>/f_<hash>/<NAME>.pkg``).
_FASSUNG_RE = re.compile(r"/(f_[0-9A-Fa-f]{16,})/")


#: Warum eine Adresse abgelehnt wird: Kennung -> deutscher Satz fuer ``str(exc)``. Das Downloads-Fenster bildet den Satz ueber
#: ``konsole_ftp.fehler_text`` aus ``ftp.fehler.<kennung>`` (bis 28.12.2026 stand er in jeder Sprache deutsch da).
SAETZE = {
    "dl_keine_adresse": "Das ist keine http(s)-Adresse.",
    "dl_host": "Unerwarteter Host: {host}. Erwartet wird {richtig}.",
    "dl_keine_pkg": "Die Adresse endet nicht auf eine .pkg-Datei.",
    "dl_dateiname": "Der Dateiname in der Adresse enthält unzulässige Zeichen.",
    "dl_content_id": "Im Dateinamen steckt keine auswertbare Content-ID.",
}


class DownloadAdresseUngueltig(ValueError):
    """Die Adresse gehoert nicht zu einem PS5-Update-Paket (``art``/``werte`` wie bei ``konsole_ftp.FtpFehler``)."""

    #: ``konsole_ftp.fehler_text`` uebersetzt Fehler dieser Klasse ueber ``ftp.fehler.<art>``.
    KENNUNG_UEBERSETZBAR = True

    def __init__(self, text: str = "", *, art: str = "", werte: "dict | None" = None) -> None:
        super().__init__(text)
        self.art = art
        self.werte = dict(werte or {})

    @classmethod
    def aus(cls, art: str, **werte: object) -> "DownloadAdresseUngueltig":
        """Der Fehler der Art ``art`` mit dem deutschen Satz aus :data:`SAETZE` als Text."""
        return cls(SAETZE[art].format(**werte), art=art, werte=werte)


def parse_pkg_url(url: str) -> dict[str, str]:
    """Zerlegt eine Paketadresse in ihre verwertbaren Bestandteile.

    Args:
        url: Vollstaendige Adresse aus dem Browser.

    Returns:
        Dict mit ``url``, ``host``, ``dateiname``, ``content_id``, ``title_id``,
        ``region_code`` und ``label``.

    Raises:
        DownloadAdresseUngueltig: Kein bekannter Host oder kein .pkg mit
            auswertbarer Content-ID im Namen.
    """
    text = str(url or "").strip().strip('"').strip("'")
    zerlegt = urlparse(text)
    if zerlegt.scheme.lower() not in ("http", "https") or not zerlegt.netloc:
        raise DownloadAdresseUngueltig.aus("dl_keine_adresse")
    # Jede Pruefung mit eigener Meldung, damit beim Einfuegen klar wird, woran
    # es lag - "endet nicht auf .pkg" bei einer fremden Domain waere irrefuehrend.
    host = zerlegt.netloc.split("@")[-1].split(":")[0].lower()
    if host not in ERLAUBTE_HOSTS:
        raise DownloadAdresseUngueltig.aus("dl_host", host=host, richtig=ERLAUBTE_HOSTS[0])
    dateiname = zerlegt.path.rsplit("/", 1)[-1]
    if not dateiname.lower().endswith(".pkg"):
        raise DownloadAdresseUngueltig.aus("dl_keine_pkg")
    # Der Name wird spaeter Teil des Zielpfads (zielpfad): Ein Rueckstrich oder ".." darin fuehrte unter Windows aus dem
    # Ordner "PS5 Spiele Updates" heraus (Gesamtpruefung 23.11.2026). Sonys Namen bestehen nur aus Buchstaben, Ziffern, - und _.
    if (not _SICHERER_NAME.fullmatch(dateiname)) or dateiname.startswith("."):
        raise DownloadAdresseUngueltig.aus("dl_dateiname")
    inhalt = _CONTENT_ID_RE.search(dateiname)
    if not inhalt:
        raise DownloadAdresseUngueltig.aus("dl_content_id")
    return {
        "url": text,
        "host": host,
        "dateiname": dateiname,
        "content_id": inhalt.group(0),
        "region_code": inhalt.group(1),
        "title_id": inhalt.group(2),
        "label": inhalt.group(4),
        "fassung": fassung(text),
    }


def fassung(url: str) -> str:
    """Woran sich die Fassung hinter einer Adresse erkennen laesst: der Abschnitt ``f_<hash>`` (klein geschrieben).

    Fehlt er, der ganze Pfad ohne Host und Abfrage - der Host wechselt zwischen ``.net`` und ``.com``, die Datei nicht.
    """
    pfad = urlparse(str(url or "").strip().strip('"').strip("'")).path
    treffer = _FASSUNG_RE.search(pfad)
    return treffer.group(1).lower() if treffer else pfad


def ist_pkg_url(url: str) -> bool:
    """True, wenn :func:`parse_pkg_url` die Adresse annehmen wuerde."""
    try:
        parse_pkg_url(url)
    except DownloadAdresseUngueltig:
        return False
    return True


def art_bestimmen(ist_neueste: bool | None) -> str:
    """Ordnet ein Paket als Update oder Patch ein.

    Die neueste Version eines Titels gilt als Update, jede aeltere als Patch.
    Ist die Lage unbekannt (kein Abgleich moeglich), wird als Update behandelt -
    lieber im Hauptordner als in einer falschen Ablage.
    """
    return ART_PATCH if ist_neueste is False else ART_UPDATE


def zielordner(basis: str, art: str) -> str:
    """Vollstaendiger Zielordner fuer eine Art unterhalb des Speicherorts.

    **Ohne Speicherort ist das Ergebnis ein relativer Pfad** - bei leerer
    ``basis`` kommt schlicht ``"PS5 Spiele Updates"`` heraus. Wer damit
    schreibt, legt den Ordner unter dem Arbeitsverzeichnis an; die Datei ist
    fuer den Anwender dann verschwunden. Aufrufer, die schreiben, muessen den
    Speicherort vorher pruefen - siehe ``_download_aufnehmen``, das genau das
    tut und sonst nach dem Ordner fragt.
    """
    unter = ORDNER_PATCH if art == ART_PATCH else ORDNER_UPDATE
    return os.path.join(str(basis or ""), unter)


def zielpfad(basis: str, art: str, dateiname: str) -> str:
    """Vollstaendiger Zielpfad einer Datei."""
    return os.path.join(zielordner(basis, art), dateiname)


def teildatei(zielpfad_: str) -> str:
    """Pfad der Teildatei, in die waehrend des Ladens geschrieben wird."""
    return zielpfad_ + ".teil"


def merkdatei(zielpfad_: str) -> str:
    """Pfad der Merkdatei neben der Teildatei: Stand je Teil (``ps5_updates``) oder Fassung und Groesse (:func:`quelle_merken`)."""
    return zielpfad_ + ".teil.json"


def teil_anhaenge(zielpfad_: str) -> list[str]:
    """Alles, was ein fortsetzbarer Download neben der fertigen Datei anlegt (Teildatei, Merkdatei und deren Zwischenstand)."""
    return [teildatei(zielpfad_), merkdatei(zielpfad_), merkdatei(zielpfad_) + ".neu"]


def quelle_merken(zielpfad_: str, url: str, gesamt: int) -> None:
    """Haelt in der Merkdatei fest, zu welcher Fassung (siehe :func:`fassung`) und Gesamtgroesse die Teildatei gehoert.

    Erst in eine Zwischendatei, dann per ``os.replace`` - ein Abbruch mitten im Schreiben hinterlaesst keine halbe Merkdatei.
    """
    merk = merkdatei(zielpfad_)
    zwischen = merk + ".neu"
    try:
        with open(zwischen, "w", encoding="utf-8") as datei:
            json.dump({"quelle": fassung(url), "gesamt": max(0, int(gesamt or 0))}, datei)
        os.replace(zwischen, merk)
    except OSError:
        pass                                          # ohne Merkdatei beginnt der naechste Lauf von vorn - nie falsch


def fortsetzen_ab(zielpfad_: str, url: str) -> tuple[int, int]:
    """Ab welchem Byte ein Download fortgesetzt werden darf, und die gemerkte Gesamtgroesse (0 = unbekannt).

    Nur wenn die Merkdatei neben der Teildatei dieselbe Fassung nennt wie ``url``. Fehlt sie, ist sie unlesbar oder
    nennt sie eine andere Fassung, ist das Ergebnis ``(0, 0)``: von vorn laden. Vorher haengte eine Bereichsanfrage die
    Bytes einer anderen Fassung an die Teildatei - heraus kam ein Mischpaket, das als fertig galt (Gesamtpruefung
    01.12.2026, W1). Ist die Teildatei groesser als die gemerkte Gesamtgroesse, gilt sie ebenfalls als unbrauchbar.
    """
    schon = teil_bytes(zielpfad_)
    if not schon:
        return 0, 0
    try:
        with open(merkdatei(zielpfad_), "r", encoding="utf-8") as datei:
            daten = json.load(datei)
        quelle = str(daten["quelle"])
        gesamt = max(0, int(daten.get("gesamt") or 0))
    except (OSError, ValueError, TypeError, KeyError, AttributeError):
        return 0, 0
    if quelle != fassung(url) or (gesamt and schon > gesamt):
        return 0, 0
    return schon, gesamt


def teil_bytes(zielpfad_: str) -> int:
    """Groesse der Teildatei; 0, wenn es keine gibt."""
    try:
        return os.path.getsize(teildatei(zielpfad_))
    except OSError:
        return 0


def teil_loeschen(zielpfad_: str) -> tuple[int, str]:
    """Loescht die Teildaten eines unvollstaendigen Downloads - **nie die fertige Datei**.

    Entfernt ``<ziel>.teil``, ``<ziel>.teil.json`` und ``<ziel>.teil.json.neu``. Der Pfad muss auf ``.pkg`` enden;
    ein anderer Name wird nicht angefasst, damit ein falsch uebergebener Pfad nie eine fremde Datei trifft.

    Returns:
        ``(freigegebene Bytes, Fehlertext)``; der Text ist leer, wenn alles geklappt hat (auch wenn nichts da war).
    """
    if not str(zielpfad_ or "").lower().endswith(".pkg"):
        return 0, "kein Paketpfad"
    frei = 0
    fehler = ""
    for pfad in teil_anhaenge(zielpfad_):
        try:
            groesse = os.path.getsize(pfad)
        except OSError:
            continue                                  # gibt es nicht - nichts zu loeschen
        try:
            os.remove(pfad)
            frei += groesse
        except OSError as exc:
            fehler = str(exc)
    return frei, fehler


def teildateien(basis: str) -> list[dict[str, str]]:
    """Listet die unvollstaendigen Downloads (``<name>.pkg.teil``) beider Zielordner.

    Sie bleiben nach einem Abbruch oder Neustart liegen und werden von :func:`vorhandene_dateien` nicht gezeigt.
    Ohne Speicherort gibt es nichts zu listen - siehe ``zielordner``.
    """
    gefunden: list[dict[str, str]] = []
    if not str(basis or "").strip():
        return gefunden
    for art in (ART_UPDATE, ART_PATCH):
        ordner = zielordner(basis, art)
        try:
            eintraege = sorted(os.listdir(ordner))
        except OSError:
            continue
        for name in eintraege:
            if not name.lower().endswith(".pkg.teil"):
                continue
            teil = os.path.join(ordner, name)
            if not os.path.isfile(teil):
                continue
            dateiname = name[:-len(".teil")]
            inhalt = _CONTENT_ID_RE.search(dateiname)
            if not inhalt:
                continue
            gefunden.append({
                "dateiname": dateiname,
                "pfad": os.path.join(ordner, dateiname),
                "art": art,
                "content_id": inhalt.group(0),
                "title_id": inhalt.group(2),
                "teil_bytes": str(teil_bytes(os.path.join(ordner, dateiname))),
            })
    return gefunden


def bereits_vorhanden(basis: str, dateiname: str) -> str:
    """Sucht eine fertige Datei in beiden Zielordnern.

    Returns:
        Der gefundene Pfad oder ein leerer String.
    """
    # Ohne Speicherort gaebe es sonst relative Pfade, und die Suche liefe
    # durch das Arbeitsverzeichnis - siehe zielordner().
    if not str(basis or "").strip():
        return ""
    for art in (ART_UPDATE, ART_PATCH):
        pfad = zielpfad(basis, art, dateiname)
        if os.path.isfile(pfad):
            return pfad
    return ""


def vorhandene_dateien(basis: str) -> list[dict[str, str]]:
    """Listet die bereits abgelegten Pakete beider Ordner.

    Ueberspringt Teildateien und alles, was keine auswertbare Content-ID traegt.
    Ohne Speicherort gibt es nichts zu listen - siehe ``zielordner``.
    """
    gefunden: list[dict[str, str]] = []
    if not str(basis or "").strip():
        return gefunden
    for art in (ART_UPDATE, ART_PATCH):
        ordner = zielordner(basis, art)
        try:
            eintraege = sorted(os.listdir(ordner))
        except OSError:
            continue
        for name in eintraege:
            if not name.lower().endswith(".pkg"):
                continue
            pfad = os.path.join(ordner, name)
            if not os.path.isfile(pfad):
                continue
            inhalt = _CONTENT_ID_RE.search(name)
            if not inhalt:
                continue
            try:
                groesse = os.path.getsize(pfad)
            except OSError:
                groesse = 0
            gefunden.append({
                "dateiname": name,
                "pfad": pfad,
                "art": art,
                "content_id": inhalt.group(0),
                "title_id": inhalt.group(2),
                "bytes": str(groesse),
            })
    return gefunden


def eingehende_urls(text: str) -> list[str]:
    """Zieht alle brauchbaren Paketadressen aus einem Textblock.

    Erlaubt das Einfuegen mehrerer Zeilen auf einmal; Reihenfolge bleibt
    erhalten, Doppelte fallen weg.
    """
    gesehen: set[str] = set()
    ergebnis: list[str] = []
    for stueck in re.split(r"[\s,;]+", str(text or "")):
        stueck = stueck.strip().strip('"').strip("'")
        if not stueck or stueck in gesehen:
            continue
        if ist_pkg_url(stueck):
            gesehen.add(stueck)
            ergebnis.append(stueck)
    return ergebnis
