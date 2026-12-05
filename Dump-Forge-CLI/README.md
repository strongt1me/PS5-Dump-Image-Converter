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

**Dump Forge v0.6.2**, Freigabe vom 05.12.2026 (Quelltext: <https://github.com/quer3q/ps5-dump-forge/tree/v0.6.2>).
Seit 0.6.0 liefert der Autor keine Archive mehr, sondern je Betriebssystem und Architektur eine blanke Datei
(`ps5-dump-forge-cli-<Fassung>-…`). Die Dateien hier sind diese Anhänge, unverändert und nur umbenannt. Bei allen sechs stimmt
die SHA-256 mit `SHA256SUMS` der Freigabe und mit dem Digest überein, den GitHub für den Anhang meldet (05.12.2026).

| Ordner | Datei | SHA-256 der Datei | Anhang der Freigabe |
|---|---|---|---|
| `win-x64/` | `ps5-dump-forge.exe` | `8d818cf747455669cd956ffec34535dff3678fa09ffb107fc7e76b9686059da8` | `ps5-dump-forge-cli-0.6.2-windows-x86-64.exe` |
| `macos-arm64/` | `ps5-dump-forge` (Apple Silicon) | `6a8fc198decf44dd9766d8aa37db29345ffd8803f811c80679be18b1fb028e79` | `ps5-dump-forge-cli-0.6.2-macos-arm64` |
| `macos-x64/` | `ps5-dump-forge` (Intel) | `ce93a07ffd4ba53a6db7da965ec7e91fdd614ad486056ac96b50f531dbc48490` | `ps5-dump-forge-cli-0.6.2-macos-x86-64` |
| `linux-x64/` | `ps5-dump-forge` (statisch) | `9cefe5524ffd7393c478e220493c0fa17bd6571b77e392e412bad1dc1d5e3051` | `ps5-dump-forge-cli-0.6.2-linux-x86-64` |
| `win-arm64/` | `ps5-dump-forge.exe` (nativ arm64) | `a21d72382f97ed6d0422d6b19ec4dba68f8a250d7f93a884fbee11db71268547` | `ps5-dump-forge-cli-0.6.2-windows-arm64.exe` |
| `linux-arm64/` | `ps5-dump-forge` (statisch) | `bf83db4574fadd2adf55d98c1009db69264e45625b98119d866cca28eddd9d21` | `ps5-dump-forge-cli-0.6.2-linux-arm64` |

`LICENSE` (GPL-3.0) und `THIRD-PARTY-NOTICES.md` (die Hinweise zu den in Forge enthaltenen Fremdteilen: ps5upload-Engine,
ampr-emu-ng, LZ4 und andere) liegen der Freigabe nicht mehr als Anhang bei; sie stammen aus dem Quelltext der Marke `v0.6.2`
und sind byte-gleich mit denen der Marken `v0.6.1` und `v0.6.0`. Gegenüber 0.5.7 nennen die Hinweise ps5upload v12.6.30 und nur noch
ampr-emu-ng v0.5.1 (das früher beiliegende ampr_emu 0.4.2.1 ist entfallen). Mit 0.6.2 gemessen (05.12.2026): Beim Umwandeln in
einen Ordner setzt Forge eine `libSceAmpr.sprx` ein, die byte-gleich mit `PlayGo & AMPR_EMU/AMPR_EMU/0.5.1 ng/` ist.

**Die neueste NG-Fassung statt der mitgebrachten** (seit 05.12.2026): Schreibt Forge ein Abbild (`.exfat`, `.ffpkg`, `.ffpfs`,
`.ffpfsc`), sieht das Programm danach mit `inspect` nach, welche ampr-emu-ng darin liegt. Ist sie älter als die neueste normale
NG-Fassung im Versionsspeicher (`PlayGo & AMPR_EMU/AMPR_EMU/<Fassung> ng/`, auch von GitHub nachgeholte), setzt es diese mit
`edit <Abbild> --add "<Datei>:fakelib/libSceAmpr.sprx"` ein – bei `.ffpfs`/`.ffpfsc` mit `--rebuild` – und prüft mit einem
zweiten `inspect`, dass sie angekommen ist; das Protokoll nennt beide Fassungen. Noch im Arbeitsordner, vor dem Ablegen am Ziel.
Gemessen 05.12.2026 mit 0.6.2 an allen vier Abbildformaten und an einem Ordner, auch mit zstd- und LZ4-Packs: Forge setzt 0.5.1
ein, nach dem Tausch trägt das Abbild 0.5.2, und `ampr_emu.index` ist in Ordnung (gepackt unverändert, ungepackt neu
geschrieben). Ein `.pkg` trägt keine AMPR-Laufzeit; dort geschieht nichts.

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
Der Quellbericht im Bereich PKG / FPKG meldet einen fehlenden PlayGo-Stub beim Paketbau deshalb nur noch als Hinweis und fragt
nicht mehr danach. Das Programm ruft `--patch-base` und `--strip-dlc-emu` nicht auf.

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
