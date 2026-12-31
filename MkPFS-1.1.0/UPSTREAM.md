# MkPFS 1.1.0 – eingebetteter Quellauszug

Grundlage ist **MkPFS 1.1.0** von PSBrew (<https://github.com/PSBrew/MkPFS>),
lizenziert unter GPL-3.0. Sie ersetzt seit dem 03.10.2026 die vorher hier
liegende Fassung 1.0.0 (Stand vom 03.09.2026), die ihrerseits am 01.09.2026
die 0.0.9 abgelöst hatte.

## Was 1.1.0 gegenüber 1.0.0 ändert

Gemessen am 03.10.2026 durch Dateivergleich der beiden Quellarchive
`mkpfs-1.0.0.tar.gz` und `mkpfs-1.1.0.tar.gz`. `MkPFS-1.1.0.zip` und
`MkPFS-main.zip` gleichen dem Quellarchiv 1.1.0 in `mkpfs/` und `tests/`
byteweise.

| Datei | Änderung |
| --- | --- |
| `compression.py` | `auto` wählt **nie mehr ISA-L**: Die Kette heißt jetzt zlib-ng > zlib (vorher isal > zlib-ng > zlib), ebenso in `init_worker()`. Grund laut Autor (Issue #132, Pull Request #135): ISA-L erzeugt bei manchen Spielen PFSC-Blöcke, die der Hardware-Entpacker der PS5 ablehnt – die Konsole stürzt kurz nach dem Start ab. Von Hand bleibt ISA-L wählbar. |
| `cli.py` | Warnung, sobald ISA-L ausdrücklich gewählt wird; Hilfetexte der Rechenwerk-Wahl; eine Typangabe (`Generator` statt `Iterator`). |
| `__init__.py` | `__version__ = "1.1.0"` |
| `gui/…` | PS4/PS5-Wahl (#136), Metadaten-Ansicht und Sammelvorschau (#124) – hier nicht eingebettet, siehe „Was bewusst fehlt“. |
| alle übrigen | unverändert, darunter `pfs.py`, `exfat.py`, `exfat_writer.py`, `ampr.py`, `game_metadata.py`. `pyproject.toml` ändert nur die Nummer; die „Dependency updates“ betreffen allein die Entwicklungsumgebung (`uv.lock`). |

**Für dieses Programm ändert sich am Ergebnis nichts.** Es übergibt bei jedem
Packaufruf ausdrücklich `--compression-backend zlib-ng` (`MKPFS_BACKEND` im
Hauptmodul, seit 03.09.2026). ISA-L steht nicht in `requirements.txt`, liegt
nicht in der `.venv` und steckt in keinem der hier geprüften Bauten (Windows-EXE
und Linux v1.9.59).

**Gemessen am 04.10.2026:** Mit angehaltener Uhr – MkPFS schreibt
`int(time.time())` ins Abbild, sonst unterscheiden sich schon zwei Läufe
derselben Fassung – bauen die bisherige Fassung (1.0.0 mit unseren Zutaten)
und diese (1.1.0 mit unseren Zutaten) mit den Schaltern des Programms
**byteweise dieselben Abbilder**: an einer künstlichen Quelle (73 Dateien,
16 MB) in beiden Bauformen (exFAT-in-PFS und PFS-in-PFS) und an einem echten
Dump (262 MB Quelle, 157 MB Abbild). Gegenprobe: Stufe 8 statt 9 ergibt andere
Bytes – der Vergleich ist nicht blind. `verify` meldet 0 Fehler, der Rundlauf
liefert 73 von 73 Dateien gleich zurück. Mit einem nachgebauten ISA-L wählte
die bisherige Fassung bei `auto` **isal**, diese **zlib-ng**.

Das PS4-Werkzeug behält seine eigene Kopie (siehe unten). Es übergibt unter
Windows ausdrücklich `--compression-backend zlib`; unter Linux und macOS gilt
die `auto`-Kette seiner 1.0.0, die ISA-L nur nähme, wenn es installiert wäre.

## Was hier liegt

Das Python-Paket `mkpfs/` – 16 Dateien, byte-gleich zur Vorlage bis auf die
vier unten genannten. Das Programm legt beim Start das **übergeordnete**
Verzeichnis auf `sys.path`; `import mkpfs` findet die Engine dann von selbst.

Dazu `LICENSE` – der GPL-3.0-Text der Vorlage, unverändert (in 1.0.0 und 1.1.0
gleich). Er bleibt beim Quellcode, den er deckt; die Nennung in
`THIRD_PARTY_LICENSES.md` sagt, wozu die Engine im Programm dient, ersetzt den
Lizenztext aber nicht.

## Der Testbestand der Vorlage liegt daneben

Unter `tests/` liegen **vierzehn** der siebzehn Testdateien des Autors samt
`fixtures/tiny.exfat.gz` – seit dem 03.10.2026 im Stand 1.1.0 (`test_cli.py`
hat zwei Prüfungen mehr). Sie laufen im Vollauf mit; die Brücke dazu ist
`test_mkpfs_vorlage.py` im Wurzelverzeichnis.

**Wozu.** Beim Umstieg auf eine neuere Vorlage zeigen diese Tests sofort, ob
eine Zutat dieses Projekts etwas bricht, das der Autor absichtlich so gebaut
hat.

**Messung am 04.10.2026 (Stand 1.1.0):** 460 Prüfungen gelaufen,
0 Fehlschläge, 0 Fehler, 2 ausgelassen (ISA-L nicht installiert;
`MKPFS_EXFAT_SAMPLE` nicht gesetzt). Erste Messung am 06.09.2026 (1.0.0):
459 Prüfungen, eine ausgelassen, ein bekannter Fehlschlag.

Eine weitere lässt die Brücke selbst aus:
`test_cli.TestCliBatchRun.test_batch_nonexistent_source_gives_clean_error`.
Sie vergleicht einen selbst erzeugten Temp-Pfad mit dem Pfad in einer
Fehlermeldung; unter Windows steht in dem einen der 8.3-Kurzname
(`JBUSER~1`), im anderen der ausgeschriebene. **Gemessen: Sie fällt genauso
mit der unveränderten Vorlage** – es ist die Umgebung, nicht unsere Fassung.

Eine der neuen Prüfungen (`test_pack_folder_warns_when_isal_backend_is_selected`)
ruft `pytest.skip`, wenn ISA-L fehlt. Unter dem `unittest`-Läufer der Brücke
wäre das ein Fehler; die Brücke zählt es deshalb als Auslassung.

**Drei Dateien fehlen** (`test_compression_backends.py`,
`test_compression_integration.py`, `test_gather.py`): Sie sind im Stil von
`pytest` geschrieben, die Brücke fährt `unittest`. Die neue Prüfung aus
`test_compression_backends.py` („auto wählt nie ISA-L, auch wenn es da ist“)
steht als eigene in `test_mkpfs_fassung.py`.

## Was bewusst fehlt

- `mkpfs/gui/` – die mitgelieferte Oberfläche (18 Dateien, in 1.0.0 wie in
  1.1.0). Sie verlangt `customtkinter` und `Pillow`; der PS5 Dump & Image
  Converter bringt sein eigenes Fenster mit. Dieselbe Entscheidung wie bei
  PS4 FFPFSC, siehe `PS4FFPFSC-0.2.9/UPSTREAM.md`.
- `tests/integration.sh`, `.github/`, `assets/`, `scripts/` und die Baudateien
  der Vorlage. Sie gehören zum Entwicklungsstand des Werkzeugs, nicht zu seiner
  Ausführung.

## Nicht zu verwechseln mit `PS4FFPFSC-0.2.9/mkpfs_1_0_0/`

Daneben liegt eine **zweite** MkPFS – die 1.0.0, welche PS4 FFPFSC 0.2.8
mitliefert, samt dessen Patch. Sie wird beim Wechsel der Programmfassung
bewusst **nicht** mitgezogen: Das PS4-Werkzeug ruft die Kopie auf, die es
selbst geprüft hat.

| | `MkPFS-1.1.0/` (hier) | `PS4FFPFSC-0.2.9/mkpfs_1_0_0/` |
| --- | --- | --- |
| Herkunft | PSBrew 1.1.0, eingebettet am 03.10.2026 | Beilage von PS4 FFPFSC 0.2.8 (1.0.0) |
| `auto` nimmt ISA-L | nein | ja, wenn installiert – unter Windows übergibt das Werkzeug `zlib` |
| `fold_inner_name_to_ascii` | ja | nein |
| `game_metadata.py` | ja | nein |
| `_pfs_wraps_single_exfat` | ja | nein |
| Fortschritt `PS4FFPSC_PROGRESS` | nein | ja (`pbar.py`) |
| wird benutzt von | dem Programm selbst | nur dem PS4-Weg (`--ps4-mkpfs`) |

Die PS4-Fassung heißt deshalb `mkpfs_1_0_0` mit Unterstrichen: Das Programm
und sein Validator suchen ihre Engine über das Muster `MkPFS-*` und würden
sonst die falsche erwischen.

## Geänderte Zeilen

**Dreizehn Stellen**, jede in einem eigenen Abschnitt unten. Alle dreizehn sind
Zutaten dieses Projekts und **müssen bei jedem Fassungswechsel erneut
nachgetragen werden**.

**Wechsel auf 1.1.0 (03.10.2026):** dreiwegig zusammengeführt – Basis das
Quellarchiv 1.0.0, dazu unsere Fassung und die Vorlage 1.1.0. `pfs.py` und
`exfat_writer.py` hat die Vorlage nicht angefasst; unsere Fassungen gelten
unverändert weiter. `compression.py` ging ohne Konflikt zusammen. In `cli.py`
gab es **einen** Konflikt, die Signatur von `_stage_single_file_source_root`:
Unsere Zeilen mit `allow_copy` bleiben, die Rückgabe-Angabe folgt der Vorlage
(`Generator[Path | None, None, None]`). Gegenprobe danach: Der Unterschied
unserer Fassung zur Vorlage 1.1.0 besteht aus genau denselben Zeilen wie der
zur Vorlage 1.0.0 – bis auf diese eine Typangabe.

Wer die Fassung wechselt, prüft die Liste hier **und** lässt die genannten
Tests laufen; keins von beidem ersetzt das andere.

| Datei | Zutat | Wächter |
| --- | --- | --- |
| `mkpfs/compression.py` | `_ensure_backend_with_fallback()` | `test_mkpfs_fassung.py` |
| `mkpfs/pfs.py` | `fold_inner_name_to_ascii()` | `test_mkpfs_fassung.py`, `test_inner_image_name.py` |
| `mkpfs/exfat_writer.py` | `ExfatBuildError`, Abweisung von Symlinks und Nicht-ASCII-Namen | `test_mac_befunde.py` |
| `mkpfs/cli.py` | `--verify-structure` wirkt auch im exFAT-Zweig | `test_mac_befunde.py` |
| `mkpfs/pfs.py` | Aufräumen fängt `OSError` statt nur `FileNotFoundError` | `test_mkpfs_aufraeumen.py` |
| `mkpfs/pfs.py` | `progress` für `inspect_pfs_image()` und `verify_pfs_image()` | `test_mkpfs_pruefung_exfat.py` |
| `mkpfs/cli.py` | Strukturprüfung nach `pack file` ohne Kopie der Quelle, wo kein Link geht | `test_mkpfs_pruefung_exfat.py` |
| `mkpfs/exfat.py` | FAT einmal laden, Cluster-Läufe in einem Lesen holen (`ExfatReader.read_file`) | `test_exfat_leser_tempo.py` |
| `mkpfs/exfat_writer.py` | `iter_exfat_image_liste` und `dateireihenfolge_liste`: Abbild aus einer Dateiliste statt aus einem Ordner | `test_abbild_strom.py` |
| `mkpfs/pfs.py` | `build_pfs_stream_from_blocks`: der Schreibteil von `build_pfs_stream_from_exfat` für einen fertigen Byte-Strom | `test_ffpfsc_strom.py` |
| `mkpfs/pfs.py` | `build_pfs(eintraege=, reihenfolge=, progress=)`, `scan_liste`, `write_stream_to_offset`, `FileNode.opener`: flaches PFS aus einer Dateiliste | `test_ffpfs_strom.py` |
| `mkpfs/exfat.py`, `mkpfs/pfs.py` | `unsafe_entry_name`, `_extract_target`: kein Schreiben außerhalb des Ausgabeordners, kein `RecursionError` bei Ordnern im Kreis | `test_mkpfs_pfadausbruch.py` |
| `mkpfs/exfat.py` | Namen nach UTF-16-Einheiten kürzen; Cluster gegen `cluster_count`, leeres Lesen und kurzer FAT-Eintrag als `ExfatError` | `test_mkpfs_pfadausbruch.py` |
| `mkpfs/exfat.py` | Schleifenerkennung in `_iter_clusters` (Brent, dazu die ersten 4096 Cluster exakt): `ExfatError` statt falschem Inhalt | `test_gp4_fuzz.py` (`ExfatFatSchleifeTests`) |

Nicht abweichend, sondern **weggelassen**: der ganze Ordner `mkpfs/gui/`
(18 Dateien). Dieses Projekt bringt seine eigene Oberfläche mit; siehe
„Was bewusst fehlt“.

### Aufräumen fängt `OSError` in `mkpfs/pfs.py`

Die Vorlage räumt ihre Zwischendateien in `except`-Blöcken weg und reicht die
ursprüngliche Ausnahme danach weiter. Ihr eigener Kommentar sagt, worum es
geht:

> Re-raise the original exception after removing the temp file so callers
> observe the original traceback.

Abgesichert war das Aufräumen mit `suppress(FileNotFoundError)`. Unter Windows
ist aber nicht „Datei weg“ der Normalfall, sondern **„Datei noch belegt“**:
`PermissionError: [WinError 32]`, ausgelöst von einem Virenscanner, dem
Indexdienst oder einem Handle, das das Betriebssystem noch nicht freigegeben
hat. Der wird von `suppress(FileNotFoundError)` nicht gefangen – er ersetzt
die Ausnahme, die eigentlich weitergereicht werden sollte.

Am 10.09.2026 in Aufgabe 3 gemessen. Der Anwender sah:

    PermissionError: [WinError 32] Der Prozess kann nicht auf die Datei
    zugreifen, da sie von einem anderen Prozess verwendet wird

Die tatsächliche Ursache – ein `RuntimeError` aus `multiprocessing` – stand
nur noch als „During handling of the above exception“ im Stapel und ging in
der Ausgabe unter. Genau der Fall, für den der Kommentar der Vorlage steht.

Betroffen sind **sieben** Stellen, `FileNotFoundError` überall durch `OSError`
ersetzt – es ist dessen Oberklasse, der bisherige Fall bleibt also gedeckt.
Eine misslungene Aufräumung hinterlässt jetzt höchstens eine Datei im
Temp-Ordner; sie bestimmt nicht mehr, was der Anwender als Fehler zu sehen
bekommt.

### `_ensure_backend_with_fallback()` in `mkpfs/compression.py`

Die Vorlage lädt in `compress_block()` und `decompress_block()` das
voreingestellte Backend über `set_backend(_backend_name)` – und bricht mit
`ImportError` ab, wenn `zlib_ng` auf dem Rechner fehlt. MkPFS 0.0.9 hatte an
dieser Stelle (oben in `pfs.py`) noch einen Rückfall auf das Standard-`zlib`
der Python-Auslieferung; der ist beim Umbau auf das neue `compression`-Modul
weggefallen.

Die neue Hilfsfunktion stellt ihn wieder her: `zlib` schreibt denselben
Datenstrom, nur langsamer. Bewusst **nicht** über das vorhandene
`init_worker()` – dessen Kette begann in 1.0.0 bei `isal`, das mit einer
eigenen Stufenskala arbeitet (1–9 wird auf 0–3 abgebildet) und damit andere
Bytes erzeugen würde. Seit 1.1.0 beginnt sie bei `zlib-ng`; gebraucht wird
die Hilfsfunktion trotzdem: `compress_block()` und `decompress_block()`
laden das Backend weiterhin ohne Rückfall.

Bewacht von `test_mkpfs_fassung.py`.

### `fold_inner_name_to_ascii()` in `mkpfs/pfs.py`

PFS-Verzeichniseinträge speichern Namen als ASCII. Die Vorlage gibt bei
abgeschaltetem Umbenennen (`rename_inner_image=False`) den Namen unverändert
zurück – ein Titel mit „™“ oder Gedankenstrich ergibt dann ein Abbild, das sich
gar nicht bauen lässt. Die Funktion ersetzt nur die Zeichen, die ASCII nicht
darstellen kann, und lässt den Rest stehen.

Sie stand schon in der hier eingebetteten 0.0.9 und fehlt in der Vorlage
weiterhin. Dazu gehört `import unicodedata`, das die Vorlage nicht mitbringt.

Bewacht von `test_inner_image_name.py`.

### `ExfatBuildError` und die Abweisung in `mkpfs/exfat_writer.py`

Die Vorlage laeuft in `_scan_tree()` wortlos an zwei Arten von Eintraegen
vorbei, und das Abbild hat die Datei dann einfach nicht:

* **Symlinks.** `is_dir`/`is_file` werden mit `follow_symlinks=False`
  gefragt, ein Link beantwortet also beides mit Nein und faellt durch die
  Schleife. Ein mit `rsync -a` kopierter, aus Time Machine geholter oder von
  einer SMB-Freigabe gelesener Dump kann welche tragen; auf NTFS kommen sie
  praktisch nie vor - deshalb hat es nur Mac-Anwender getroffen.
* **Namen ausserhalb von ASCII.** `_upcase_ascii` ist genau das, was der Name
  sagt, und `_name_hash` rechnet ueber dessen Ergebnis. Fuer alles andere
  weicht der Hash von der Umschalttabelle des exFAT-Treibers der Konsole ab,
  und die Datei ist dort nicht auffindbar. macOS reicht Namen zerlegt (NFD)
  weiter, ein auf Windows unauffaelliger Name kommt hier also als ASCII plus
  kombinierendem Zeichen an.

Beides wird jetzt abgewiesen statt uebergangen. `ExfatBuildError` ist von
`pfs.BuildError` getrennt, weil `pfs` dieses Modul einbindet und der
umgekehrte Weg den Kreis schliessen wuerde; wie jene erbt sie von
`RuntimeError`, breit fangende Aufrufer bleiben also heil.

Bewacht von `test_mac_befunde.py`.

### `--verify-structure` im exFAT-Zweig von `mkpfs/cli.py`

Der Zweig fragte allein `args.verify` - und `--verify-structure`, das
argparse auf True vorbelegt, wirkte dort deshalb nie. Die exFAT-Bauform ist
die uebliche, und die voreingestellte Pruefstufe der aufrufenden Oberflaeche
gibt gar keinen Schalter mit: **Jeder gewoehnliche Lauf endete, ohne ein
einziges Mal nachzusehen, was gerade geschrieben worden war.** Der
PFS-Rohzweig darueber ging immer schon ueber
`_resolve_pack_verification_mode`; dieser jetzt auch.

Bewacht von `test_mac_befunde.py`.

### `progress` für `inspect_pfs_image()` und `verify_pfs_image()` in `mkpfs/pfs.py`

`verify_file_payload_hashes()` und `validate_source_match()` können Fortschritt
melden, `inspect_pfs_image()` gab ihnen aber keinen mit – und
`verify_pfs_image()` hatte gar keinen Parameter dafür. Das Programm prüft jedes
fertige `.ffpfsc` über `verify_pfs_image()`, und diese Prüfung dekodiert jeden
Block. Bei einem 51-GB-Titel dauert das eine Viertelstunde und mehr, ohne jede
Meldung: Die Statuszeile stand still, und die Aufhänger-Erkennung schrieb am
12.09.2026 mitten in einem normalen Lauf einen Fehler ins Protokoll.

Beide Funktionen nehmen jetzt `progress` und reichen es durch. Ohne Angabe
bleibt alles wie in der Vorlage.

Bewacht von `test_mkpfs_pruefung_exfat.py`.

### Keine Kopie der Quelle für die Strukturprüfung in `mkpfs/cli.py`

`_run_stream_pack_file()` packt eine Einzeldatei direkt, ohne Zwischenkopie.
Für die Prüfung danach stellt es die Quelle aber über
`_stage_single_file_source_root()` in einem Temp-Ordner bereit: Hardlink,
sonst Symlink, sonst **vollständige Kopie**. exFAT kennt weder Hardlinks noch
Symlinks – und exFAT ist das Dateisystem, das PS5-Anwender auf ihren externen
Platten haben. Gemessen am 14.09.2026: 64 MB auf exFAT als Kopie in 2,3 s, auf
NTFS als Hardlink in 0,003 s. Bei einer 57-GB-`.ffpkg` hieß das: nach dem
Packen noch einmal 57 GB auf das Laufwerk der Quelle schreiben – für die
voreingestellte Strukturprüfung, die den Inhalt gar nicht vergleicht
(`compare_source_contents=False`). Ein am 12.09.2026 abgebrochener Lauf ließ
davon 24,8 GB neben der Quelle liegen.

`_stage_single_file_source_root()` kennt jetzt `allow_copy`. Ist es aus und
geht kein Link, liefert es `None`, und die Strukturprüfung läuft ohne den
Namens- und Größenabgleich mit der Quelle. Nur die vollständige Prüfung
(`--verify`) kopiert weiter – sie liest den Inhalt der Quelle wirklich.
`_run_post_pack_verify()` nimmt dafür `source: Path | None`;
`run_image_check()` kannte `None` schon. Der Test der Vorlage
`test_stage_single_file_source_root_falls_back_to_copyfile_when_links_unavailable`
bleibt gültig, weil ohne den neuen Schalter weiter kopiert wird.

Bewacht von `test_mkpfs_pruefung_exfat.py`.

### FAT einmal laden und Cluster-Läufe lesen in `mkpfs/exfat.py`

Die Vorlage liest in `ExfatReader.read_file` je Cluster mit `seek` und `read`
und fragt bei Dateien mit FAT-Kette vor jedem Cluster die FAT mit `seek` und
`read(4)`. Durch den 128-KiB-Puffer, den Python für `open(..., "rb")` anlegt,
holt jedes dieser Lesen 128 KiB vom Datenträger: Für ein 64-KiB-Cluster sind das
zwei Zugriffe zu 128 KiB, also das **Vierfache** der Nutzdaten (gemessen am
12.11.2026 an einem 153,76-GB-Abbild mit 84.219 Dateien, alle mit FAT-Kette:
315 MB Ausgabe kosteten 1258 MB Lesen; im echten Lauf 596 GB gelesen für 151 GB
geschrieben).

Hier wird die FAT beim ersten Zugriff ganz in den Speicher geladen (bis 64 MiB;
darüber bleibt es beim Lesen je Eintrag), und aufeinanderfolgende Cluster einer
Datei werden zu einem Lauf von höchstens `chunk_size` (4 MiB) Bytes
zusammengefasst und mit **einem** Lesen geholt. Die ausgegebenen Bytes und die
Fehlermeldung bei einer abgeschnittenen Datei sind dieselben wie vorher.

Beim Fassungswechsel prüfen: Hat die Vorlage `read_file` oder `_fat_next`
geändert, die Zutat erneut einbringen und `test_exfat_leser_tempo.py` laufen
lassen.

### Abbild aus einer Dateiliste in `mkpfs/exfat_writer.py`

Die Vorlage baut ein exFAT-Abbild nur aus einem **Ordner** (`iter_exfat_image(source_root)`): `_scan_tree` liest den
Ordner, der Schreiber öffnet jede Datei mit `abs_path.open`. Wer ein Spiel aus einer `.exfat` umpackt, musste es deshalb
erst in einen Ordner entpacken (151 GB geschrieben für ein 153-GB-Spiel, vor dem eigentlichen Bauen).

Hier gibt es daneben `iter_exfat_image_liste(eintraege)` mit `eintraege = [(Pfad, Größe, Öffner), ...]`: Der Öffner liefert
die Bytes einer Datei, die nicht auf der Platte liegen muss (Lesebaum über eine `.exfat`, zstd-Strom). `_Node` hat dafür das
Feld `opener`; `_baum_aus_liste` baut denselben Baum wie `_scan_tree` (sortiert nach `name.lower()`) und lehnt ab statt
auszulassen: Nicht-ASCII-Namen, leere, `.`/`..`-Namen, Namen mit Rückstrich oder Steuerzeichen, Namen, die sich nur in
der Schreibung unterscheiden, und einen Namen als Datei und als Ordner. Betriebssystem-Dateien (`is_ignored_name`) fallen
weg wie im Ordnerweg. `dateireihenfolge_liste(eintraege)` nennt vorab die Reihenfolge, in der die Öffner gerufen werden -
ein Strom, der nur vorwärts lesbar ist, prüft damit vor dem ersten Byte, ob seine Reihenfolge stimmt.
`iter_exfat_image` selbst ist unverändert (nur der Rumpf steht jetzt in `_iter_exfat_image_node`); ein Ordner und die
gleiche Dateiliste ergeben **byteweise dasselbe** Abbild. Leere Verzeichnisse kennt eine Dateiliste nicht; dafür gibt es den
Parameter `ordner` (Pfade, die es auch ohne Datei darin geben soll) bei `iter_exfat_image_liste`, `dateireihenfolge_liste` und
`_baum_aus_liste` - so entsteht auch mit leeren Verzeichnissen dasselbe Abbild wie aus dem Ordner.

Beim Fassungswechsel prüfen: Hat die Vorlage `iter_exfat_image` oder `_Node` geändert, die Zutat erneut einbringen und
`test_abbild_strom.py` laufen lassen (`ListeSchreiberTests` vergleicht gegen den Ordnerweg).

### Byte-Strom als `.ffpfsc` in `mkpfs/pfs.py`

Die Vorlage schreibt eine `.ffpfsc` in der exFAT-Bauform (`mkpfs pack folder --compress`) nur aus einem **Ordner**:
`build_pfs_stream_from_exfat(source_root)` plant das exFAT-Abbild, schreibt es als Strom in den PFSC-Kompressor und baut darum
das PFS mit einer einzigen Datei. Wer den exFAT-Strom schon hat (aus einer Dateiliste, siehe oben), musste ihn erst als `.exfat`
auf die Platte legen.

Hier steht der Schreibteil in `build_pfs_stream_from_blocks(payload_stream, raw_size, inner_name, source_label, ...)`;
`build_pfs_stream_from_exfat` plant nur noch und ruft ihn auf. Dazu zwei Zugaben: `start_time` (die Dauer in den Kennzahlen
zählt ab dem Aufruf des Aufrufers) und `progress` (ein eigener `Progress` - wer kein Terminal hat, übergibt
`Progress(enabled=False, listener=...)`; ohne Angabe bleibt es bei der Ausgabe auf `stderr`). Aus einem Ordner entsteht
**byteweise dieselbe Datei** wie vorher (`MkpfsKernTests.test_gleiche_datei_wie_der_ordnerweg`, mit festem `time.time`).
Dazu prüft der Kern die Länge des Stroms **bytegenau** gegen `raw_size` (der Kompressor vergleicht nur ganze 64-KiB-Blöcke; ein
Strom, der um ein paar Bytes abweicht, würde sonst mit Nullen aufgefüllt und mit falscher Länge im Inode abgeliefert).

Beim Fassungswechsel prüfen: Hat die Vorlage `build_pfs_stream_from_exfat` geändert, die Zutat erneut einbringen und
`test_ffpfsc_strom.py` laufen lassen.

### Flaches PFS aus einer Dateiliste in `mkpfs/pfs.py`

Die Vorlage baut ein flaches, unkomprimiertes PFS (`pack folder --raw --no-compress`, die Bauform der `.ffpfs`) nur aus einem
**Ordner**: `build_pfs(source_root)` liest ihn mit `scan_source_tree` und kopiert jede Datei mit `write_source_to_offset` an ihren
Platz. Wer das Spiel schon als Lesebaum hat (Abbild als Quelle, zstd-Strom), musste es erst in einen Ordner entpacken.

Hier nimmt `build_pfs` daneben `eintraege=[(Pfad, Größe, Öffner), ...]`: `scan_liste` baut dieselben `DirNode`/`FileNode` wie
`scan_source_tree` (sortiert nach `lower()`, Betriebssystem-Dateien fallen weg, Nicht-ASCII-Namen, leere und `.`/`..`-Pfade, doppelte
Pfade und ein Name als Datei und als Ordner sind Fehler), `FileNode.opener` trägt den Öffner, und die Schreibschleife ruft
`write_stream_to_offset`, die die Summe der gelieferten Bytes bytegenau gegen die Größe hält. Das geht nur ohne Kompression,
Signatur und Verschlüsselung (sonst `BuildError`): Dann hängt der Platz einer Datei nur an ihrer Größe, nicht an der
Schreibreihenfolge. `reihenfolge=` nennt die Pfade, deren Öffner zuerst gerufen werden - ein Strom, der nur vorwärts lesbar ist
(die zstd-Packdateien), braucht seine Reihenfolge. `progress=` ersetzt die Ausgabe auf `stderr`
(`Progress(enabled=False, listener=...)`). Aus einem Ordner entsteht **byteweise dieselbe Datei** wie aus der gleichen Liste
(`MkpfsListeTests.test_gleiche_datei_wie_der_ordnerweg`, mit festem `time.time`); der Ordnerweg selbst ist unverändert
(`schreib_daten` ist ohne `reihenfolge` dieselbe Liste wie `all_nodes_data`).

Beim Fassungswechsel prüfen: Hat die Vorlage `build_pfs` oder `scan_source_tree` geändert, die Zutat erneut einbringen und
`test_ffpfs_strom.py` laufen lassen.

### Kein Schreiben außerhalb des Ausgabeordners in `mkpfs/exfat.py` und `mkpfs/pfs.py`

Die Vorlage übernimmt die Namen eines exFAT-Abbilds ungeprüft (`ExfatReader._walk_directory`) und baut das Ziel beim Entpacken
mit `output_path / rel_path` (`extract_exfat_image`, `_extract_inner_exfat`, `extract_pfs_image`). Unter Windows ergibt
`Path(r"D:\out") / r"C:\Windows\x.dll"` aber `C:\Windows\x.dll`, und `..\..\x` löst Windows beim Öffnen nach oben auf; der
PFS-Weg wies nur `/` im Namen ab. Dieses Programm entpackt unter Windows erhöht – ein als Spiel verteiltes Abbild hätte als
Administrator eine beliebige Datei schreiben können (Gesamtprüfung 28.11.2026). Dazu lief ein Ordner, der auf sich selbst
zeigt, in einen `RecursionError`, den kein Aufrufer fängt.

Hier: `exfat.unsafe_entry_name` (leer, `.`, `..`, `/`, `\`, `:`, Steuerzeichen – die exFAT-Spezifikation verbietet sie
ohnehin) lässt den Leser mit `ExfatError` abbrechen; die Ordner auf dem Weg stehen in `_walk_ancestors` am Leser (nicht als
Parameter, das Programm überschreibt `_walk_directory` mit vier Argumenten). Vor dem ersten Schreiben prüft
`_extract_targets_or_error` jedes Ziel mit `_extract_target` (gültige Namen und unterhalb des Ausgabeordners); ist eins
unsicher, wird gar nichts geschrieben.

Seit der Gesamtprüfung 01.12.2026 (R7) gelten `\` und `:` nur unter Windows (`os.name == "nt"`) als unsicher; unter Linux
und macOS sind beide gewöhnliche Zeichen eines Dateinamens, und ein solcher Name brach dort das Entpacken grundlos ab.
`/`, leere Teile, `.`, `..` und Steuerzeichen (samt `\x00`) bleiben überall unzulässig; die Windows-Fälle prüft der Test
mit umgestelltem `os.name` auf jedem System.

Seit der Gesamtprüfung 30.12.2026 weist `_extract_target` unter Windows auch Namen ab, die mit einem Punkt oder Leerzeichen
enden: Windows lässt das Zeichen beim Anlegen still fallen, die Datei kam umbenannt an und der Lauf meldete Erfolg.

Beim Fassungswechsel prüfen: Hat die Vorlage die Entpacker oder `_walk_directory` geändert, die Zutat erneut einbringen und
`test_mkpfs_pfadausbruch.py` laufen lassen.

### Beschädigte exFAT-Abbilder in `mkpfs/exfat.py`

Gesamtprüfung 01.12.2026 (L3, L6). Die Vorlage kürzte den Namen erst nach dem Dekodieren auf `name_length` Zeichen
(`name_units.decode(...)[:name_length]`); `name_length` zählt aber UTF-16-Einheiten. Ein Zeichen außerhalb der BMP (Emoji)
belegt zwei – es blieb eine Null am Namen stehen, `unsafe_entry_name` schlug an und das ganze Abbild war unlesbar. Hier
werden zuerst die Bytes auf `2 * name_length` gekürzt, dann dekodiert.

Dazu drei Grenzen, alle als `ExfatError` (die Aufrufer im Programm fangen nur diesen): `_iter_clusters` prüft jeden Cluster
gegen `cluster_count` (ein beschädigtes `DataLength` bei NoFatChain ließ `read_file` sonst hinter dem Dateiende mit leeren
Lesungen praktisch endlos weiterdrehen); `read_file` bricht beim ersten leeren Lesen ab; `_fat_next` meldet einen
FAT-Eintrag hinter dem Dateiende, statt mit `struct.error` auszusteigen.

Runde 2 (D2-1): `_parse_boot_sector` weist wie `exfat_bearbeiten` eine Clustergröße über 32 MiB ab (Summe aus
Sektor-Shift und Cluster-Shift höchstens 25, so erlaubt es die exFAT-Spezifikation). Ein beschädigtes Byte 0x6D ergab sonst
eine Clustergröße von bis zu 2^255 Byte und beim ersten Lesen einen `MemoryError` oder `OverflowError` statt `ExfatError`.
Die Abbilder des Programms (64 KiB je Cluster) und `--cluster-size` (höchstens 33554432) liegen darunter.

Gesamtprüfung 03.12.2026 (F-6): `_iter_clusters` erkennt jetzt eine **Schleife** in der FAT-Kette (Verfahren nach Brent: eine Marke auf
Zweierpotenz-Schritten, kein Speicher je Cluster) und wirft `ExfatError("cluster chain loops back to cluster N")`. Vorher prüfte es nur
`seen > cluster_count + 2` und stieg bei erreichter Restlänge früh aus: Bei gelöschtem NoFatChain-Flag und `FAT[erster] = erster` lieferte
der Leser denselben Cluster, bis die Länge erreicht war – `data/a.bin` mit 70 000 Byte las als falscher Inhalt ohne Fehler, und Aufgabe 1/5
baute daraus still ein Abbild. Eine gültige Kette wiederholt nie einen Cluster, die Prüfung ändert sie also nicht (Test: 20 000 wild
verteilte Cluster). Brent allein sieht eine Schleife erst nach bis zu doppelt so vielen Schritten wie die Kette lang ist; eine kurze Datei
auf einer Kette `A → B → A` (3 Cluster) war damit schon fertig gelesen. Darum merkt sich `_iter_clusters` die **ersten 4096** Cluster
zusätzlich genau (`gesehen`, höchstens 4096 Einträge je Aufruf) und wirft `ExfatError("cluster chain visits cluster N twice")` beim ersten
doppelten. Hinter dem 4096. Cluster kommt eine **Bitmap** über alle Cluster des Volumes dazu (Runde 4, F3: Brent allein erkannte eine Schleife
bei endlicher Dateilänge nicht immer – 63 von 455 Rasterfällen, ein 1-GiB-Beispiel mit 32-KiB-Clustern lieferte 12 768 doppelte Cluster ohne
Fehler); sie wird erst dort angelegt (Verzeichnisse und kleine Dateien brauchen sie nie) und nur bis `_SCHLEIFEN_BITMAP_MAX` = 16 Mio. Cluster
(2 MiB), darüber bleibt Brent zuständig. `cluster_count` steht im Bootsektor und ist nicht verbürgt: Die Bitmap (`_bitmap_cluster`) reicht deshalb
höchstens so weit, wie das Abbild FAT-Einträge enthält (`(Dateigröße − FAT-Offset) // 4`) – ein erfundener Wert über 16 Mio. in einem kleinen
Abbild schaltet sie nicht mehr ab (Runde 6, B2) – und seit Runde 8 (R8-3) auch nur so weit, wie Cluster-Daten im Abbild liegen
(`(Dateigröße − Heap-Offset) / Clustergröße`, aufgerundet): Die FAT allein reichte ab 64 MiB über die Grenze. Ein Cluster dahinter wird nicht
geprüft: `read_file` wirft beim Lesen seiner Daten, ein Verzeichnis ebenso (seit Runde 11), und hinter der FAT wirft `_fat_next`. Ohne ermittelbare
Dateigröße bleibt es bei Brent und den ersten 4096. Auch ohne Bitmap bleibt die Menge der ersten 4096 weiter im Gebrauch (Runde 5).

Runde 9 (N1): `read_file` wirft `ExfatError("… truncated: N bytes short")` jetzt bei **jedem zu kurzen Lesen** eines Laufs, nicht erst bei einem
leeren. Endete das Abbild mitten in einem Cluster, zog der kurze Lauf nur die gelesenen Bytes von der Restlänge ab, und der nächste Lauf las mehr
als seinen Anteil: Eine Datei auf der Kette 11 → 5 mit 600 Byte kam als 100 Byte aus Cluster 11 und 500 aus Cluster 5 heraus – verschoben und
ohne Fehler, richtig ist „truncated“.

Runde 11: Auch `_read_directory_entries` wirft jetzt `ExfatError("directory cluster N truncated: …")`, wenn das Abbild in einem
Verzeichnis-Cluster endet, bevor dessen Ende-Eintrag (Typ 0x00) kam. Vorher endete das Lesen still: Die Einträge dahinter fehlten ohne
Meldung, und Aufgabe 1/5 hätte ein Abbild ohne diese Dateien gebaut. Steht der Ende-Eintrag noch vor dem Schnitt, bleibt das Verzeichnis gültig.

Beim Fassungswechsel prüfen: Hat die Vorlage `_parse_boot_sector`, `_walk_directory_entries`, `_iter_clusters`, `_fat_next`
oder `read_file` geändert, die Zutat erneut einbringen und `test_mkpfs_pfadausbruch.py` sowie `test_gp4_fuzz.py` (Schleifenerkennung)
laufen lassen.

### Unlesbare Ordner in `mkpfs/gather.py`

Gesamtprüfung 30.12.2026. Die Vorlage überspringt beim Einsammeln der Quelldateien jeden Ordner und jeden Eintrag, den das
Betriebssystem nicht lesen lässt (`except OSError: continue`). Gemessen: Ein Spielordner mit einem gesperrten Unterordner ergab ein
`.ffpfs` ohne dessen Dateien, mit Rückgabewert 0 und ohne ein Wort. Hier dringt der Fehler nach außen, und `scan_source_tree` macht
daraus einen `BuildError` („Source tree cannot be read completely: …“) mit Pfad und Grund. Was `is_ignored_name` nennt
(`System Volume Information`, `$RECYCLE.BIN` …), wird weiterhin vorher ausgelassen, ein ganzes Laufwerk als Quelle geht also noch.

### Blockgröße beim Lesen einer inneren Datei in `mkpfs/pfs.py`

Gesamtprüfung 30.12.2026. `_LogicalFileView._decode_block` entpackte einen Block ohne Prüfung seiner Größe: 0,4 MB in einem
präparierten Abbild wurden zu 400 MB im Speicher, schon beim Anzeigen der Metadaten. Jetzt gilt dort dieselbe Prüfung wie in den
anderen Lesern (`_decode_pfsc_block`), und die Länge aus der Blocktabelle wird vor dem Lesen gegen die Blockgröße gehalten.

Beide Zutaten stehen auch in der Fassung 1.0.0 des PS4-Werkzeugs (`PS4FFPFSC-0.2.9/mkpfs_1_0_0`). Test: `test_mkpfs_quelle_unlesbar.py`.
