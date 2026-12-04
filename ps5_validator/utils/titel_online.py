"""Titel und Content-ID zu einer Title-ID von der Patch-Seite lesen.

Reine Auswertung eines bereits geladenen HTML-Dokuments - ohne Netzzugriff,
damit sie fuer sich pruefbar bleibt. Das Laden selbst liegt in der Oberflaeche,
wo auch die Rueckfrage an den Nutzer sitzt.

Wozu: Fehlt ``sce_sys/param.json`` oder ist sie beschaedigt, legt das Programm
eine Ersatzdatei an. Die Title-ID kommt dabei aus ``sce_sys/nptitle.dat``, der
Titel (sofern das Backup Trophaeendaten hat) aus ``sce_sys/trophy2``. Die
Content-ID steht dagegen in keiner lokalen Datei des Dumps - weder in der
``eboot.bin`` (33 MB vollstaendig durchsucht) noch in ``npbind.dat``. Bleibt der
Nachschlag auf der Patch-Seite, die dieselbe Adresse nutzt wie die Update-Liste
im Spiel-Info-Fenster.

Am 16.08.2026 an acht echten Backups nachgemessen: Content-ID **8/8 exakt**,
Titel **7/8**. Die eine Abweichung ist eine Umbenennung zwischen Regionen
(``PPSA04319``: lokal "Instant Sports Plus", online "Instant Sports Paradise") -
die Content-ID stimmte auch dort.

Seit der ersten Messung im August stellt die Seite dem Titel die Title-ID voran
(``PPSA19015: Arcade Game Zone``); dieses Praefix wird hier abgetrennt.
"""
from __future__ import annotations

import html as _html
import re

#: Praefixe der Title-IDs je Plattform und die zugehoerige Seite.
SEITE_PS5 = "https://prosperopatches.com"
SEITE_PS4 = "https://orbispatches.com"

PRAEFIXE_PS5 = ("PPSA", "PPSS", "PPUS", "PPJP", "PCJS", "PCAS", "ECAS")
PRAEFIXE_PS4 = ("CUSA", "PUSA")

_TITLE_ID_RE = re.compile(r"^[A-Z]{4}\d{5}$")

#: UP8016-PPSA19015_00-0489895718491618
_CONTENT_ID_RE = re.compile(
    r"[A-Z]{2}\d{4}-(?:PPSA|PPSS|PPUS|PPJP|PCJS|PCAS|ECAS|CUSA|PUSA)\d{5}_\d{2}-[A-Z0-9]{16}")

#: Soviel vom Dokument wird ausgewertet. Eine Patch-Seite ist weit kleiner; die Grenze (statt der 8 MB, die das Laden zulaesst) haelt
#: eine feindliche oder kaputte Antwort davon ab, den Arbeitsfaden minutenlang rechnen zu lassen (Gesamtpruefung 03.12.2026, F-4).
HTML_HOECHSTENS = 1024 * 1024

#: Laenge, bis zu der ein ``<meta ...>``-Tag gelesen wird; laenger ist keiner einer echten Seite.
_META_HOECHSTENS = 2000

#: Die Muster, nach denen ein ``<meta>``-Tag den Titel traegt: (Attribut, Wert).
_META_TITEL = (("property", "og:title"), ("name", "twitter:title"))

_META_ANFANG = re.compile(r"<meta", re.IGNORECASE)

#: Ein ``<meta``-Tag MIT Attributzuweisung (``<meta property=``): nur der zeigt in einem Wert ein vergessenes Schlusszeichen an. ``<metadata>``,
#: ``<meta>`` oder ``<meta charset>`` in einem Wert (``content="Use the <meta> tag"``) ist gueltiger Text (Pruefrunde 03.12.2026, Runde 6, B1;
#: Runde 8, R8-4). Gilt unabhaengig davon, welches Zeichen den "Wert" schliesst: ein Apostroph im Titel, ein ``"`` in JSON-LD (Runde 9, B1).
#: Die Zuweisung darf hinter Attributen ohne Wert stehen (``<meta itemprop property=``, ``<meta data-rh property=``): nur das erste Attribut
#: zu pruefen, liess so einen og:title-Tag mitverschlucken (Runde 10, A). Zwischen ``<meta`` und ``=`` steht kein ``<>"'=``, also endet die
#: Suche je Anfang am naechsten Tag oder Wert.
_META_MIT_ZUWEISUNG = re.compile(r"""<meta\s[^<>"'=]*=""", re.IGNORECASE)

#: Der Name faengt nie mitten in einem Wort an (``(?<![-A-Za-z0-9_:.])``): Ohne das probierte das Muster in einem langen Wort ohne ``=`` jeden
#: Anfang einzeln und rechnete je Tag quadratisch (Wort aus 1900 Zeichen, 500 Tags = 9,5 s; gemessen, Pruefrunde 03.12.2026).
_ATTRIBUT = re.compile(r"""(?<![-A-Za-z0-9_:.])([A-Za-z_:][-A-Za-z0-9_:.]*)\s*=\s*(?:"([^"]*)"|'([^']*)')""")

_H1_ANFANG = re.compile(r"<h1", re.IGNORECASE)
_H1_ENDE = re.compile(r"</h1>", re.IGNORECASE)

#: Obergrenzen der Ueberschrift: Laenge der Attribute im Anfangs-Tag, Laenge des Textes (ohne Randleerraum) und was dazwischen an Leerraum
#: und Tags hoechstens liegen darf.
_H1_TAG_HOECHSTENS = 500
_H1_TEXT_HOECHSTENS = 300
_H1_INNEN_HOECHSTENS = 2000


def _h1_text(doc: str) -> str:
    """Der Text der ersten ``<h1>``-Ueberschrift, die nur aus Text besteht (keine Tags darin); sonst leer.

    Ohne ein Muster mit ``\\s*([^<]{1,300}?)\\s*</h1>``: Das rechnete quadratisch in der Zahl der Leerzeichen hinter ``<h1>`` (4000 Leerzeichen
    = 4 s, gemessen; bei 1 MiB Stunden) und hielt dabei die GIL. Hier kostet jeder ``<h1`` hoechstens eine feste Zahl von Zeichen.
    """
    for anfang in _H1_ANFANG.finditer(doc):
        nach = anfang.end()
        tag_ende = doc.find(">", nach, nach + _H1_TAG_HOECHSTENS + 1)
        if tag_ende == -1:
            continue
        innen_von = tag_ende + 1
        ende = _H1_ENDE.search(doc, innen_von, innen_von + _H1_INNEN_HOECHSTENS + len("</h1>"))
        if ende is None:
            continue
        innen = doc[innen_von:ende.start()]
        text = innen.strip()
        if "<" in innen or not text or len(text) > _H1_TEXT_HOECHSTENS:
            continue
        return text
    return ""


#: Hoechstens so viele Attribute mit Wert je ``<meta>``-Tag (ein echter hat eine Handvoll); ohne die Grenze las jeder ``<meta``-Anfang im selben
#: Fenster dieselben bis zu 500 Paare neu (1 MiB = 18 s, gemessen in der Pruefrunde 03.12.2026, Runde 4, F1).
_META_WERTE = 32

#: Hoechstens so viele ``<meta``-Anfaenge je Dokument werden gelesen (eine echte Seite hat unter hundert).
_META_TAGS_HOECHSTENS = 2000

#: Ein Wert in Anfuehrungszeichen beginnt hinter ``=`` (und Leerraum) - ein Anfuehrungszeichen an anderer Stelle (``content="x""``) ist keins.
_WERT_ANFANG = re.compile(r"\s*([\"'])")


def _verschluckt_meta_tag(doc: str, von: int, zu: int) -> bool:
    """Ob der "Wert" ``doc[von:zu]`` einen ``<meta``-Tag mit Attributzuweisung verschluckt hat: dann wurde sein Schlusszeichen vergessen.
    Ein Wert, der nur von einem Tag erzaehlt (``content="How to use <meta charset> tags"``), bleibt ganz (Runde 8, R8-4). Bis Runde 9 hiess
    "vergessen" nur, dass das naechste gleiche Anfuehrungszeichen hinter einem ``=`` stand - ein Apostroph im Titel (``Marvel's``) oder ein
    ``"`` in JSON-LD schloss den "Wert" dann, und der kaputte Tag nahm og:title mit: der Titel war leer oder bestand aus Markup (B1)."""
    return _META_MIT_ZUWEISUNG.search(doc, von, zu) is not None


def _tag_ende(doc: str, von: int) -> int:
    """Der Index des ``>``, das den Tag ab ``von`` beendet - ein ``>`` in einem Wert in Anfuehrungszeichen zaehlt nicht; ``-1``, wenn keins da ist.

    ``<meta property="og:title" content="A > B">`` endet am letzten ``>``, nicht am ersten (Pruefrunde 03.12.2026, B2: sonst blieb der Wert
    ohne Schlussanfuehrungszeichen und der Titel ging verloren). Wie in HTML5 beginnt ein Wert in Anfuehrungszeichen nur hinter ``=``: ein
    doppeltes Schlusszeichen (``content="x""``) macht keinen neuen Wert auf, der die Tags dahinter mitnimmt (Runde 4, F2: der Titel wurde sonst
    ``width=device-width, ...``). Ein Wert ohne Gegenstueck im Fenster gilt nicht (dann endet der Tag am ersten ``>``); ebenso keiner, dessen
    "Wert" einen ``<meta``-Tag mit Attributen verschluckte (:func:`_verschluckt_meta_tag`, Runde 8 und 9) - ein vergessenes
    Schlusszeichen darf die Tags dahinter nicht mitnehmen. Ein ``<`` samt Buchstabe in
    einem Wert (``content="Rainbow Six <Siege>"``) ist gueltig und bleibt Teil des Werts (Runde 5). Hoechstens ``_META_WERTE`` Attribute je Tag,
    jeder Schritt kostet nur ``str.find`` ueber das Stueck, das er hinter sich laesst.
    """
    grenze = von + _META_HOECHSTENS
    pos = von
    for _ in range(_META_WERTE + 1):
        ende = doc.find(">", pos, grenze)
        if ende == -1:
            return -1
        gleich = doc.find("=", pos, ende)
        if gleich == -1:
            return ende                                              # kein Wert mehr vor dem ``>``
        anfang = _WERT_ANFANG.match(doc, gleich + 1, grenze)
        if anfang is None:
            pos = gleich + 1                                         # Wert ohne Anfuehrungszeichen: endet an Leerraum oder ``>``
            continue
        zu = doc.find(anfang.group(1), anfang.end(), grenze)
        if zu == -1:
            return ende                                              # ohne Gegenstueck: das ``>`` gilt
        if _verschluckt_meta_tag(doc, anfang.end(), zu):
            pos = anfang.end()                                       # vergessenes Schlusszeichen: der "Wert" waere der naechste meta-Tag
            continue
        pos = zu + 1
    return -1                                                        # mehr Attribute als je ein echter Tag hat


def _meta_tags(doc: str) -> "list[dict[str, str]]":
    """Die Attribute aller ``<meta>``-Tags des Dokuments (Namen klein geschrieben).

    Mit ``str.find`` statt eines Musters mit ``[^>]+`` je Attribut: Das alte Muster ``<meta[^>]+property=...[^>]+content=...`` rechnete
    kubisch, wenn ``<meta property='og:title' `` oft ohne ``>`` hintereinander stand (500 Wiederholungen = 3,4 s, 1000 = 20,6 s; gemessen).
    Hier kostet jeder Tag hoechstens ``_META_HOECHSTENS`` Zeichen und ``_META_WERTE`` Schritte, das Dokument hoechstens ``_META_TAGS_HOECHSTENS`` Tags.
    """
    tags: "list[dict[str, str]]" = []
    bis = 0                                                          # hinter dem zuletzt gelesenen Tag weitersuchen
    versuche = 0
    for anfang in _META_ANFANG.finditer(doc):
        if anfang.start() < bis:
            continue
        nach = anfang.end()
        if nach < len(doc) and not (doc[nach].isspace() or doc[nach] in "/>"):
            continue                                                 # z. B. "<metadata>"
        versuche += 1
        if versuche > _META_TAGS_HOECHSTENS:
            break
        ende = _tag_ende(doc, nach)
        if ende == -1:
            continue
        attribute: "dict[str, str]" = {}
        for name, wert_zwei, wert_ein in _ATTRIBUT.findall(doc[nach:ende]):
            attribute.setdefault(name.lower(), wert_zwei or wert_ein)
        tags.append(attribute)
        bis = ende
    return tags

#: Was die Seite an den Titel haengt und was hier nicht hineingehoert.
_ZU_ENTFERNEN = (
    r"\s*[-–|]\s*Prospero\s*Patches\s*$",
    r"\s*[-–|]\s*Orbis\s*Patches\s*$",
)


def ist_title_id(wert: str) -> bool:
    """True fuer eine Zeichenfolge der Form ``PPSA19015``."""
    return bool(_TITLE_ID_RE.match(str(wert or "").strip().upper()))


def seiten_url(title_id: str) -> str:
    """Adresse der Patch-Seite; leer, wenn die Title-ID nicht zuzuordnen ist."""
    tid = str(title_id or "").strip().upper()
    if not ist_title_id(tid):
        return ""
    if tid.startswith(PRAEFIXE_PS5):
        return f"{SEITE_PS5}/{tid}"
    if tid.startswith(PRAEFIXE_PS4):
        return f"{SEITE_PS4}/{tid}"
    return ""


def titel_aus_html(doc: str, title_id: str = "") -> str:
    """Zieht den Spieltitel aus dem Seitenkopf.

    Die Seite schreibt inzwischen ``PPSA19015: Arcade Game Zone``; die Title-ID
    davor wird abgetrennt, ebenso ein angehaengter Seitenname.
    """
    tid = str(title_id or "").strip().upper()
    doc = str(doc or "")[:HTML_HOECHSTENS]
    tags = _meta_tags(doc)
    kandidaten: "list[str]" = []
    for art, name in _META_TITEL:
        kandidaten.append(next((t["content"] for t in tags if t.get(art, "").lower() == name and t.get("content")), ""))
    kandidaten.append(_h1_text(doc))
    for kandidat in kandidaten:
        if not kandidat:
            continue
        titel = _html.unescape(kandidat).strip()
        if tid:
            titel = re.sub(r"^\s*" + re.escape(tid) + r"\s*[:–-]\s*", "",
                           titel, flags=re.IGNORECASE).strip()
        for weg in _ZU_ENTFERNEN:
            titel = re.sub(weg, "", titel, flags=re.IGNORECASE).strip()
        if titel:
            return titel
    return ""


#: Die Cover-Adresse auf dem CDN der Seite; die Teile sind nach oben begrenzt (``{1,300}``), damit ein langes Wort ohne Trenner nicht je
#: Anfang bis zum Ende gelesen und wieder zurueckgegangen wird (gemessen: ``https://cdn.prosperopatches.com/titles/`` 1 MiB lang = 63 s).
_CDN_ICON = re.compile(r"(https://cdn\.prosperopatches\.com/titles/[^\s'\">;]{1,300}/icon0\.(?:webp|png|jpg|jpeg))", re.IGNORECASE)
_CDN_ANY = re.compile(r"(https://cdn\.prosperopatches\.com/titles/[^\s'\">;]{1,300})", re.IGNORECASE)

#: Die ``<meta>``-Tags, die ein Titelbild nennen, in der Reihenfolge ihres Vorrangs: (Attribut, Wert).
_META_COVER = (("name", "twitter:image"), ("property", "og:image"), ("name", "image"))


def cover_url_aus_html(doc: str) -> str:
    """Die Adresse des Titelbilds: ``twitter:image``, dann ``og:image``, dann ``image``, dann ein Bild vom CDN der Seite; sonst leer.

    Fuer die Oberflaeche (``_fetch_patch_page_meta``), die dafuer bis zum 03.12.2026 eigene Muster mit ``[^>]+`` auf dem ganzen Dokument
    (bis 8 MiB) hatte - kubisch bei einem ``<meta name='twitter:image' `` ohne ``>`` (32 KiB = 32 s, gemessen, Pruefrunde B1).
    """
    doc = str(doc or "")[:HTML_HOECHSTENS]
    tags = _meta_tags(doc)
    for art, name in _META_COVER:
        gefunden = next((t["content"].strip() for t in tags if t.get(art, "").lower() == name and t.get("content", "").strip()), "")
        if gefunden:
            return gefunden
    for muster in (_CDN_ICON, _CDN_ANY):
        treffer = muster.search(doc)
        if treffer:
            return treffer.group(1).strip()
    return ""


_LEERRAUM = re.compile(r"\s+")
_PUBLISHER_ANFANG = re.compile(r"Publisher\s+(?:View\s+)?", re.IGNORECASE)
_PUBLISHER_ENDE = re.compile(r"\s+Publisher ID", re.IGNORECASE)


def publisher_aus_text(text: str) -> str:
    """Der Herausgeber aus dem Seitentext ohne Tags: das, was zwischen ``Publisher`` (``Publisher View``) und ``Publisher ID`` steht.

    Das Muster ``Publisher\\s+(?:View\\s+)?(.+?)\\s+Publisher ID`` rechnete quadratisch, wenn ``Publisher `` oft ohne ``Publisher ID`` danach
    vorkam (128 KiB = 13,5 s, gemessen): Jeder Anfang suchte bis zum Ende. Hier sucht nur der erste Anfang nach dem Ende; findet er keins,
    findet es kein spaeterer. Jede Leerraumkette wird vorher zu einem Zeichen: ``Publisher`` und 100000 Leerzeichen rechneten sonst quadratisch
    (25 s, gemessen, Runde 4, F6) - der Aufrufer faltet zwar selbst, die Funktion ist aber oeffentlich und verspricht die Begrenzung.
    """
    text = _LEERRAUM.sub(" ", str(text or "")[:HTML_HOECHSTENS])
    anfang = _PUBLISHER_ANFANG.search(text)
    if anfang is None:
        return ""
    ende = _PUBLISHER_ENDE.search(text, anfang.end() + 1)
    if ende is None:
        return ""
    return text[anfang.end():ende.start()].strip(" -:\t")


def content_id_aus_html(doc: str, title_id: str = "") -> str:
    """Zieht die Content-ID aus dem Seitentext.

    Eine Seite kann mehrere Content-IDs nennen (andere Regionen oder Ausgaben).
    Bevorzugt wird darum die, die die gesuchte Title-ID enthaelt; nur wenn keine
    passt, wird die erste genommen.
    """
    tid = str(title_id or "").strip().upper()
    treffer = _CONTENT_ID_RE.findall(str(doc or "")[:HTML_HOECHSTENS])
    if not treffer:
        return ""
    if tid:
        for kandidat in treffer:
            if tid in kandidat:
                return kandidat
    return treffer[0]


def metadaten_aus_html(doc: str, title_id: str = "") -> dict[str, str]:
    """Beides auf einmal.

    Returns:
        Dict mit ``title`` und/oder ``content_id``; fehlende Werte fehlen ganz.
    """
    ergebnis: dict[str, str] = {}
    titel = titel_aus_html(doc, title_id)
    if titel:
        ergebnis["title"] = titel
    content_id = content_id_aus_html(doc, title_id)
    if content_id:
        ergebnis["content_id"] = content_id
    return ergebnis
