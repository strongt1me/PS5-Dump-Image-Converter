# Dump-Forge-CLI

Die Befehlszeile **`ps5-dump-forge`** von **Dump Forge** ([quer3q/ps5-dump-forge](https://github.com/quer3q/ps5-dump-forge),
GPL-3.0-or-later). Das Programm ruft sie im Bereich „PKG / FPKG“ auf, um aus Spielordnern und Abbildern (`.ffpkg`,
`.ffpfsc`, `.ffpfs`, `.exFAT`) ein Debug-Paket (FPKG, die Datei endet auf `.pkg`) zu bauen - so, wie es die aktuelle
Fassung von Dump Forge selbst tut: Forge liest die Quelle ohne Zwischenordner (auch das Abbild in einer `.ffpfsc`),
baut das Paket, liest es zurück und prüft es. Das Programm baut Forges Weg nicht nach, es führt Forge selbst aus
(`ps5_validator/utils/forge_cli.py`).

```
ps5-dump-forge inspect <Quelle> --json
ps5-dump-forge convert <Quelle> --to pkg -o <Datei.pkg> [--kraken fast|balanced|smallest|stored]
                       [--threads N] [--full-verify] [--remove-backport]
```

Der Fortschritt kommt als eine JSON-Zeile je Ereignis auf stdout (`stages`, `progress`, `log`, `done`).

## Fassung und Herkunft

**Dump Forge v0.7.4**, Freigabe vom 01.01.2027 (Quelltext: <https://github.com/quer3q/ps5-dump-forge/tree/v0.7.4>).
Seit 0.6.0 liefert der Autor keine Archive mehr, sondern je Betriebssystem und Architektur eine blanke Datei
(`ps5-dump-forge-cli-<Fassung>-…`). Die Dateien hier sind diese Anhänge, unverändert und nur umbenannt. Bei allen sechs stimmt
die SHA-256 mit `SHA256SUMS` der Freigabe und mit dem Digest überein, den GitHub für den Anhang meldet (01.01.2027).

| Ordner | Datei | SHA-256 der Datei | Anhang der Freigabe |
|---|---|---|---|
| `win-x64/` | `ps5-dump-forge.exe` | `99b2900c1f9e892c6beceb4eeee538f0db13dc54c73b1fa809439df62542f988` | `ps5-dump-forge-cli-0.7.4-windows-x86-64.exe` |
| `macos-arm64/` | `ps5-dump-forge` (Apple Silicon) | `a21782b3216c8286f47a19c5218547869f9afc21b1800fba77f7fb52c65cace2` | `ps5-dump-forge-cli-0.7.4-macos-arm64` |
| `macos-x64/` | `ps5-dump-forge` (Intel) | `309e459efd0edbd652a47968eb540c0ad9d52364876f01c374fc10603222693a` | `ps5-dump-forge-cli-0.7.4-macos-x86-64` |
| `linux-x64/` | `ps5-dump-forge` (statisch) | `e948979bef68eb50fea172678528bda7560bc5d8972489789539ef11a31cefd6` | `ps5-dump-forge-cli-0.7.4-linux-x86-64` |
| `win-arm64/` | `ps5-dump-forge.exe` (nativ arm64) | `8feacdc1884bf1169e4aa7aa0943b84e31e68d02425afa219e1046642310445c` | `ps5-dump-forge-cli-0.7.4-windows-arm64.exe` |
| `linux-arm64/` | `ps5-dump-forge` (statisch) | `2f36fa06568dc72edd7b221a781cb62c2dac4e08e4d77c07c6e48cb2a4f06800` | `ps5-dump-forge-cli-0.7.4-linux-arm64` |

`LICENSE` (GPL-3.0) und `THIRD-PARTY-NOTICES.md` (die Hinweise zu den in Forge enthaltenen Fremdteilen: ps5upload-Engine,
ampr-emu-ng, LZ4 und andere) liegen der Freigabe nicht mehr als Anhang bei; sie stammen aus dem Quelltext der Marke `v0.7.4` (in den Hinweisen
ist gegenüber `v0.7.3` nur die Zeile zu Tauri anders: rfd statt des Dialog-Zusatzes).
Die Lizenz ist seit `v0.6.0` unverändert; die Hinweise nennen ps5upload v12.6.30 und seit `v0.7.1` ampr-emu-ng v0.5.4 (vorher v0.5.1; das bis 0.5.7
beiliegende ampr_emu 0.4.2.1 ist entfallen). Mit 0.6.2 gemessen (05.12.2026): Beim Umwandeln in
einen Ordner setzt Forge eine `libSceAmpr.sprx` ein, die byte-gleich mit `PlayGo & AMPR_EMU/AMPR_EMU/0.5.1 ng/` ist. 0.6.3,
0.6.4 und 0.7.0 brachten laut Quelltext dieselbe mit; 0.7.1 bis 0.7.4 bringen die 0.5.4 mit. Das Programm tauscht nach jedem Abbild nur noch, wenn im
Versionsspeicher eine neuere NG liegt.

**Was 0.7.4 ändert** (01.01.2027): In den Hilfetexten ändert sich nur die Beschreibung von `--entitlement-key`; kein Schalter kommt hinzu, keiner entfällt.
**PS5 gemessen alt gegen neu (01.01.2027):** Ein Testspiel wird als `.exfat`, `.ffpkg`, `.ffpfs`, `.ffpfsc` und `.pkg` gleich groß, mit denselben
Protokollzeilen; `.ffpfs` und `.pkg` sind byte-gleich. `inspect --json` ist Feld für Feld gleich (42 Felder).
**PS4 gemessen alt gegen neu (01.01.2027):** Bringt der Dump eine `sce_sys/playgo-chunk.dat` mit, behält das `.pkg` deren Chunks (Testspiel mit 5
Chunks: 0.7.3 schrieb 1, 0.7.4 schreibt 5). Die Trophäen liegen jetzt auch als Einträge im Behälter des Pakets, mit 0.7.3 fehlten sie dort. Eine
überzählige `trophy00.trp`, die ein Dumper als Kopie danebenlegt, lässt Forge weg und nennt sie.
**DLC nur mit Schlüssel, gemessen (01.01.2027):** Ein Zusatzinhalt mit Schlüssel und ohne eigene Daten wird ein Paket ohne Abbild (`\x7fCNT`, Inhaltstyp
0x22); es braucht eine `sce_sys/icon0.png`. Mit 0.7.3 entstand ein Paket mit leerem Abbild. So beginnt sonst nur ein PS4-Paket: Das Programm unterscheidet
beide am Inhaltstyp (`pkg_plattform.ist_schluesselpaket`). Den Schalter `--entitlement-key` setzt es nicht; den Schlüssel findet Forge selbst in einer
`entitlement_key.dat` oder in der Lizenz des Quellpakets.
An der Konsole ist 0.7.4 nicht geprüft.

**Was 0.7.3 ändert** (27.12.2026): In den Hilfetexten kommt nur `--whole-game` hinzu („ein PS4-Ordner oder -Abbild, dessen `param.sfo` ein
Update nennt, ist das ganze Spiel mit eingespieltem Update“). Das Programm setzt den Schalter nicht; Forges Absage an ein solches Update
zeigt es übersetzt.
**PS4 gemessen alt gegen neu (28.12.2026):** Unsignierte Programme eines PS4-Spiels signiert Forge jetzt selbst – im Ordner, in `.exfat`,
`.ffpkg`, `.ffpfsc` und im `.pkg`, byte-gleich zu dem, was das Programm bisher nachträglich eintrug. Kopien unter `decrypted/` lässt es im
`.pkg` weg. Mit 0.7.2 lagen sie in allen fünf Zielen unsigniert. Der eigene Schritt (`ps4_paket_signieren`) findet danach nichts mehr und
lässt das Paket, wie es ist; er bleibt als Kontrolle.
**PlayGo gemessen alt gegen neu (28.12.2026):** Bringt der Dump `playgo-chunk.dat`, `playgo-hash-table.dat` und `playgo-ficm.dat` mit,
behält ein `.pkg` die Chunks, Sprachen und Szenarien des Spiels samt der Zuordnung jeder Datei; fehlt eine der drei oder ordnet die
Dateiliste weniger als 90 % der Daten zu, legt Forge wie bisher eine eigene Aufteilung an und nennt den Grund. Das Programm zeigt beide
Zeilen in seiner Sprache.
`inspect --json` ist am Testspiel Feld für Feld gleich (42 Felder). An der Konsole ist 0.7.3 nicht geprüft.

**Was 0.7.2 ändert** (23.12.2026): In den Hilfetexten ändert sich eine Zeile - `convert --patch-base` nimmt ein PS4-Update jetzt auch als Ordner (vorher nur als `.pkg`; Forges Meldung 126). Das Programm ruft den Schalter nicht auf. Die übrigen Neuerungen betreffen Forges eigene Oberfläche und die PS5-Fassung (laut Autor Firmware bis 14.42).
**Gemessen alt gegen neu:** `inspect --json` ist am Testspiel (42 Felder) und an zwei PS4-Paketen (36 und 46 Felder) Feld für Feld gleich. Am Testspiel baut 0.7.2 `.exfat` und `.ffpfsc`, die Abbilder nennen `forge_version` 0.7.2, und der Tausch der NG (0.5.3 → 0.5.4) arbeitet wie zuvor. Ein PS4-Paket aus derselben Quelle (`--kraken fast`, 76 Dateien) ist mit 0.7.2 byte-gleich dem der 0.7.1 (1.942.355.968 Byte, gleiche SHA-256; 92 s).
**An der Konsole (23.12.2026, Firmware 12.00):** Dieses Paket ließ sich über den Installer der PS5 über ein schon installiertes Spiel installieren (Rückgabe 0, installierte Datei danach 1.942.355.968 Byte). Ob das Spiel damit startet, ist nicht gemessen.

**Was 0.7.1 ändert** (22.12.2026): In den Hilfetexten kommt nur `edit --rebuild -o <Datei>` hinzu (neues Abbild schreiben, das Original
behalten); nichts entfällt. Das Programm ruft den Schalter nicht auf.
**PS5 gemessen alt gegen neu:** `inspect --json` ist an sechs echten Quellen Feld für Feld gleich (`.ffpfsc` und `.exfat` je 229, `.ffpkg` 195,
`.pkg` 251, zwei Spielordner 194 und 225 Felder). Am kleinen Testspiel sind Ordner → `.exfat`, `.ffpkg`, `.ffpfs`, `.ffpfsc` und `.pkg` gleich
groß wie mit 0.7.0, mit denselben Ereignissen und Protokollzeilen; `edit --add` arbeitet unverändert, und 0.7.0 liest die Abbilder der 0.7.1.
**PS4:** Ein PS4-Paket aus einem Spielordner oder Abbild ist jetzt zlib-komprimiert. Gemessen an einem Spiel mit 6,5 GB (77 Dateien):

| `--kraken` | 0.7.0 | 0.7.1 | Dauer 0.7.1 |
|---|---|---|---|
| `fast` (Vorgabe des Programms) | 6.477.971.456 Byte | 1.942.355.968 Byte | 59 s (0.7.0: 54 s) |
| `balanced` | – | 1.743.585.280 Byte | 72 s |
| `smallest` | – | 1.737.162.752 Byte | 89 s |
| `stored` | – | 6.477.971.456 Byte | 65 s |

Wieder entpackt sind 74 von 77 Dateien byte-gleich mit der Quelle; `param.sfo`, `playgo-chunk.dat` und `playgo-chunk.sha` schreibt Forge für das
Paket neu. Unbrauchbare `SERVICE_ID_ADDCONT_ADD_n` in der `param.sfo` (nur Leerraum statt einer Kennung) übernahm 0.7.0 ungeprüft ins Paket
(gemessen mit den Bytes aus Forges Meldung 124: 7 von 7); laut dieser Meldung kann ein solches Paket die Konsole ausschalten. 0.7.1 leert sie
(0 von 7) und nennt sie im Protokoll („blanked malformed …“). `inspect` nennt für einen PS4-Ordner oder ein PS4-Abbild jetzt die Content-ID.
An der Konsole war davon am 22.12.2026 nichts gemessen (Installation am 23.12.2026: siehe oben).

**Was 0.7.0 ändert** (19.12.2026): In den Hilfetexten kommt nur hinzu: `convert … --patch-base <Basis.pkg> [--patch-rebuild]`
und `--entitlement-key <32 Hex-Ziffern>`; nichts entfällt. Mit einem Ordner als Quelle und `--to pkg` baut `--patch-base` jetzt
ein Update-Paket (LIH), das nur die geänderten und neuen Dateien trägt; mit einem PS4-Update als Quelle arbeitet es das Update
in das PS4-Spiel ein. `--entitlement-key` schreibt den Schlüssel eines Zusatzinhalts in dessen Paket (sonst aus
`entitlement_key.dat` oder `entitlements.txt`). Das Programm ruft keinen der neuen Schalter auf.
Gemessen alt gegen neu: `inspect --json` nennt zwei Felder mehr (`ps4_kind`, `entitlement_key`), alle übrigen Werte sind an vier
echten Quellen gleich (Spielordner 236, `.exfat` 248, `.pkg` 227, `.ffpfsc` 135 Felder). Am kleinen Testspiel sind Ordner →
`.exfat`, `.ffpkg`, `.ffpfs`, `.ffpfsc` und `.pkg` byte-gleich groß wie mit 0.6.4, mit denselben JSON-Ereignissen und
Protokollzeilen; `edit --add <Datei>:fakelib/libSceAmpr.sprx` (bei `.ffpfs`/`.ffpfsc` mit `--rebuild`) arbeitet unverändert, und
0.6.4 liest die Abbilder der 0.7.0.
**PS4:** Forge liest jetzt auch PS4-Pakete (`\x7fCNT`); mit 0.6.4 scheiterte `inspect` daran („not a PS5 package“). Einen
PS4-Ordner und ein PS4-Abbild mit `param.json` las schon 0.6.4. Das Programm führt PS4-Pakete weiter über OrbisPkgTool und
PS4 FFPFSC (`pkg_quelle.py`); `forge_cli.quellfakten_lesen` gibt für ein PS4-Paket wie bisher nichts zurück
(`forge_cli.ist_ps4_paket`) – sonst meldete der Quellbericht dort „PlayGo fehlt“ (gemessen an einem echten PS4-Paket).
Laut Release-Notizen außerdem, alles in Forges eigener Oberfläche: ein Reiter „Install“ für mehrere Pakete, die Desktop-App
aktualisiert sich selbst, eine anhaltbare Warteschlange, und auf der PS5 kommen gelöschte Aufträge nach dem Neuladen nicht
zurück.

**Was 0.6.4 ändert** (12.12.2026): Die Hilfetexte unterscheiden sich nur bei `edit … --metadata-url`, das jetzt auch eine Datei
auf dem Rechner annimmt; `inspect --json` liefert an zwei echten Paketen (243 und 669 Felder) dieselben Werte wie 0.6.3. Ein Paket
behält den PlayGo-Stub weiter (gemessen am kleinen Spiel mit `--kraken fast`: „fpkg: keeping fakelib/libScePlayGo.sprx (pgo_stub)“,
gleiche Größe wie mit 0.6.3). Bereitschaftswarnungen lauten jetzt „readiness [warning] not met: …“; das Programm wertet sie nicht
aus, sondern zeigt sie nur im Protokoll. Laut Release-Notizen baut ein Spiel mit vielen leeren Dateien jetzt ein Paket, ein Paket
behält `versionFileUri` in der `param.json`, Metadaten-Stücke dürfen bis 256 MiB groß sein, `.bin`-Programme im Hauptordner des
Spiels werden nie in zstd- oder LZ4-Packs gepackt, und das PS5-Payload heißt als Prozess `ps5-dump-forge.elf` statt `payload.elf`
(das Programm sucht nicht nach dem Prozessnamen). `--restore-metadata` ruft das Programm nur nach einer Rückfrage auf: beim Paketbau eines Spiels ohne eigene PlayGo-Tabelle (Seite „PKG / FPKG“, Aufgaben 5 und 6; vorbelegt ist „Nein“, ohne Fenster nie). `--metadata-url` nutzt es nicht.

**Die neueste NG-Fassung statt der mitgebrachten** (seit 05.12.2026): Schreibt Forge ein Abbild (`.exfat`, `.ffpkg`, `.ffpfs`,
`.ffpfsc`), sieht das Programm danach mit `inspect` nach, welche ampr-emu-ng darin liegt. Ist sie älter als die neueste normale
NG-Fassung im Versionsspeicher (`PlayGo & AMPR_EMU/AMPR_EMU/<Fassung> ng/`, auch von GitHub nachgeholte), setzt es diese mit
`edit <Abbild> --add "<Datei>:fakelib/libSceAmpr.sprx"` ein – bei `.ffpfs`/`.ffpfsc` mit `--rebuild` – und prüft mit einem
zweiten `inspect`, dass sie angekommen ist; das Protokoll nennt beide Fassungen. Noch im Arbeitsordner, vor dem Ablegen am Ziel.
Gemessen 05.12.2026 mit 0.6.2 an allen vier Abbildformaten und an einem Ordner, auch mit zstd- und LZ4-Packs: Forge setzt 0.5.1
ein, nach dem Tausch trägt das Abbild 0.5.2, und `ampr_emu.index` ist in Ordnung (gepackt unverändert, ungepackt neu
geschrieben). Ein `.pkg` trägt keine AMPR-Laufzeit; dort geschieht nichts.

**Was 0.6.3 ändert** (09.12.2026): Die Hilfetexte (`--help`, `convert`, `inspect`, `edit`, `update`) sind byte-gleich mit
0.6.2, ebenso `LICENSE` und `THIRD-PARTY-NOTICES.md`; `inspect --json` liefert an zwei echten Paketen (243 und 669 Felder) dieselben
Werte. **Ein Paket behält den PlayGo-Stub wieder** (`fakelib/libScePlayGo.sprx`, wie bis 0.6.1): Gemessen an einem kleinen Spiel
mit dem Stub aus `PlayGo & AMPR_EMU/PlayGo_v0.6/`, `--kraken fast`: 0.6.2 schreibt „leaving out fakelib/libScePlayGo.sprx“ und das
Paket hat keinen, 0.6.3 schreibt „fpkg: keeping fakelib/libScePlayGo.sprx (pgo_stub)“ und das Paket hat ihn (auch mit dem
`log`-Stub und dem der Backport-Fakelibs); fehlt er im Spiel, legt auch 0.6.3 keinen dazu. `ampr_emu.index` eines ungepackten
Spiels bleibt draußen. Der Quellbericht zählt einen fehlenden PlayGo-Stub beim Paketbau darum wieder als Mangel, und das Fenster
fragt wie bis 0.6.1. Weiter laut Release-Notizen: `.bin`-Programme im Hauptordner des Spiels (etwa `tllr-boot.bin`) werden wie die
`eboot.bin` signiert, und Sony-Metadaten eines DLC kommen aus dessen eigener Content-ID; laut Quelltext lässt ein Paket außerdem
die `Saved`-Ordner weg, die ein Unreal-Spiel beim Laufen anlegt. An der Konsole nicht gemessen.

**Was 0.6.2 ändert** (05.12.2026): Neu in der Befehlszeile sind `convert … --patch-base <Basis.pkg>` (ein Patch-`.pkg` wird
zusammen mit dem Basis-Paket, aus dem es entstand, zum aktualisierten Spiel), `--strip-dlc-emu` (lässt `dlc_emu.ini`, die
Module des DLC-Emulators und die DLC-Ordner aus dem Paket; in der Befehlszeile nur auf Wunsch, in Forges Oberfläche ab Werk an)
und `edit --kraken`. `--kraken` hat am Rechner jetzt `smallest` als Vorgabe (auf der PS5 `fast`); das Programm übergibt die Stufe
immer selbst (Vorgabe `fast`), daran ändert sich nichts. Ein Paket folgt laut Release-Notizen den Regeln von sdk-fpkg279-fix15:
Es lässt `fakelib/libScePlayGo.sprx`, `sce_sys/lem_notification.dat` und bei einem ungepackten Spiel `ampr_emu.index` weg und
trägt so viele PlayGo-Chunks, wie das Spiel nutzt. Gemessen an einem Testspiel (262 MB, AMPR EMU und PlayGo-Stub, `--kraken fast`):
`inspect --json` der Quelle liefert dieselben 144 Felder mit denselben Werten wie 0.6.1; das Paket wird 164'215'321 statt
164'281'404 Byte groß, Forges eigene Prüfung endet mit Rückgabe 0, und es enthält weder `libScePlayGo.sprx` noch `ampr_emu.index`
(0.6.1: beide; im Protokoll „leaving out fakelib/libScePlayGo.sprx (PlayGo emulator: a package has the console's own PlayGo)“).
Der Quellbericht im Bereich PKG / FPKG meldete einen fehlenden PlayGo-Stub beim Paketbau deshalb nur noch als Hinweis und fragte
nicht mehr danach (mit 0.6.3 zurückgenommen). Das Programm ruft `--patch-base` und `--strip-dlc-emu` nicht auf.

**Was 0.6.1 ändert** (29.11.2026): Die Hilfetexte von 0.6.0 und 0.6.1 unterscheiden sich nur durch die neue Option
`convert … --to pkg --dlc <Content-ID>…` (je Zusatzinhalt aus der `dlc_emu.ini` ein eigenes Paket); `inspect --json` liefert am
Testspiel (AMPR EMU 0.3.6.6) dieselben 144 Felder mit denselben Werten. Das Programm ruft `--dlc` nicht auf.

**macOS** (26.11.2026): Bis 0.5.7 gab es eine gemeinsame Datei für beide Macs (`macos-universal/`). Seit 0.6.0 gibt es je
Architektur eine; das Programm wählt nach `platform.machine()` (`forge_cli.unterordner()`), und ins Bündel kommt nur die
Datei seiner Architektur. Beide wurden hier **nicht ausgeführt** (kein Mac zur Hand): geprüft sind Herkunft, Prüfsumme,
Dateikopf (64-Bit-Mach-O, cputype arm64 bzw. x86_64) und die Fassung in der Datei; ausgeführt werden sie im Mac-Lauf der CI
(Schritt „Dump-Forge-Befehlszeile im fertigen Buendel“).

**arm64** (17.11.2026, berichtigt 27.11.2026): `win-arm64/` ist die native Befehlszeile. Auf einem ARM-Rechner meldet auch ein
x64-Python bzw. die x64-EXE `ARM64` (Python 3.14 liest die Architektur über WMI); gebündelt ist in der Windows-EXE nur `win-x64/`,
und jede Suche fällt darauf zurück (`forge_cli.unterordner_reihe`). `linux-arm64/` ist seit 0.6.0 wie `linux-x64/` statisch
gebunden und lief am 26.11.2026 unter arm64-Emulation (Docker: `inspect` und Paketbau mit Rückgabe 0). `win-arm64/` wurde
**nicht ausgeführt** (kein arm64-Rechner zur Hand): geprüft sind Herkunft, Prüfsumme, Dateikopf (PE Machine `0xAA64`) und die
Fassung in der Datei (`tests/test_forge_cli.py`, `MitgelieferteBefehlszeilenTests`).

**Was 0.6.0 am Paketbau ändert** (gemessen 26.11.2026 an einem Spiel mit AMPR EMU): Ein `.pkg` trägt keine AMPR-Laufzeit
mehr; Forge lässt `fakelib/libSceAmpr.sprx` weg („a .pkg carries no AMPR runtime, the console's loader provides it“). Bis
0.5.7 setzte es dort ampr_emu 0.4.2.1 ein. Bei jeder anderen Umwandlung setzt 0.6.0 das mitgelieferte ampr-emu-ng 0.5.1 ein.
`inspect --json` nennt den Paketbau eigens (`lz4.pkg_runtime_action`); das Programm richtet seine Rückfrage danach.

Auf einer Plattform ohne Ordner (zum Beispiel Linux auf RISC-V) fehlt die Befehlszeile; das Fenster baut dann kein Paket und sagt
es. Gebaut wird seit 17.11.2026 nur noch mit Dump Forge.

## Neue Fassung einspielen

1. Die Anhänge `ps5-dump-forge-cli-<Fassung>-…` der Freigabe laden und gegen `SHA256SUMS` und den GitHub-Digest prüfen.
2. Je Plattform als `ps5-dump-forge[.exe]` in den Ordner legen, `LICENSE` und `THIRD-PARTY-NOTICES.md` aus dem Quelltext der Marke ersetzen; die Dateien
   für Linux und macOS brauchen das Ausführungsrecht (`git update-index --chmod=+x`; das gilt auch für `linux-arm64/`).
3. Diese Tabelle, die Zeile in `THIRD_PARTY_LICENSES.md` und `werkzeug_updates.py` (`dump-forge-cli`) nachziehen;
   `tests/test_forge_cli.py` baut mit der mitgelieferten Befehlszeile ein echtes Paket.
