# LibProsperoPkg 3.0.0 — Herkunft und Neubau

## Was hier liegt

`prosperopkg` ist eine schmale Kommandozeilen-Hülle um **LibProsperoPkg
3.0.0**. Das Programm nutzt davon `read` („PS4 & PS5 PKG lesen“) und ruft
das Werkzeug als **eigenen Prozess** auf, genauso wie `mkpfs` und
`UFS2Tool`.

Der Ordner heißt weiter `ProsperoPkg-2.5`: Der Name ist in den `.spec`-Dateien,
in `prosperopkg.py` und in Tests verdrahtet. Die Zahl darin ist **nicht** die
Fassung der Bibliothek; die steht in `fassung.json`.

| | |
|---|---|
| Bibliothek | LibProsperoPkg 3.0.0, Freigabe `v3.0`, Commit `3da91e0cbd7dfb37c6dcdf676409cc85c04f1265` |
| Quelle | <https://github.com/SvenGDK/LibProsperoPKG> |
| Lizenz | GPL-3.0-or-later (siehe `LICENSE`, `NOTICE`) |
| Änderungen an der Bibliothek | keine |
| Zielplattform | `net10.0`, framework-abhängig (verlangt ein installiertes .NET 10) |
| Hülle | `src/ProsperoPkgCli/`, gehört zu diesem Projekt |

**GPL-Pflicht:** Wer die gebaute `LibProsperoPkg.dll` weitergibt, muss ihren
Quellcode mitgeben oder anbieten – er liegt unverändert unter der Marke `v3.0`
der genannten Quelle.

## Neu bauen

Gebraucht werden das **.NET-10-SDK** und der Quelltext der Freigabe. Je
Plattform (`win-x64`, `linux-x64`, `osx-x64`, `osx-arm64`):

```
dotnet publish ProsperoPkg-2.5/src/ProsperoPkgCli/ProsperoPkgCli.csproj ^
  -c Release -r win-x64 --self-contained false ^
  -o ProsperoPkg-2.5/win-x64 -p:DebugType=none ^
  -p:LibProsperoPkgProject="<Quelle>/src/LibProsperoPkg/LibProsperoPkg.csproj"
```

`-p:DebugType=none`, weil sonst `.pdb`-Dateien mit dem absoluten Baupfad des
Rechners in den Auslieferungsordner geraten. Danach die Ordner `bin` und `obj`
unter `src/ProsperoPkgCli` entfernen.

Das Ausführungsrecht unter Linux und macOS setzt
`prosperopkg.werkzeug_finden()` selbst; NTFS und ZIP tragen es nicht weiter.

## Aufruf

```
prosperopkg read    --source <Datei>
prosperopkg inspect --source <Backup-Ordner>
```

`read` liest den **äußeren Container** einer PS5-PKG: `Feld : Wert` je Zeile,
Einträge als `ENTRY<TAB>Name<TAB>Id<TAB>Offset<TAB>Größe<TAB>plain|encrypted<TAB>Schlüsselindex`,
Schlusszeile `RESULT: <Typ>`.

| Fall | RESULT | Rückgabewert |
| --- | --- | --- |
| Metadaten-Container | `Meta` | 0 |
| finalisiertes Abbild | `FullDebug` / `FullRetail` | 0 |
| keine PS5-PKG | `NOT_A_PS5_PKG` | 3 |

Der dritte Fall ist eine Feststellung, kein Fehler: `paket_lesen` gibt ihn als
`ist_pkg: False` zurück. Die Einträge sind die des Pakets, nicht die Dateien
des Spiels; die `HINWEIS:`-Zeile der Ausgabe sagt das.

`inspect` prüft, ob ein Backup als Paket starten würde, und liest nur. Das
Programm benutzt es nicht.

## Wechsel von 2.6.0 auf 3.0.0 (28.12.2026)

* `read` brauchte keine Änderung am Quelltext der Hülle.
* Gemessen an 29 echten Paketen (`Meta`, `FullDebug`, `FullRetail`): Ausgabe
  und Rückgabewert Zeile für Zeile gleich. Von 147 absichtlich beschädigten
  oder falschen Dateien unterscheiden sich 21, nur im Wortlaut des Fehlers
  („The package is damaged or not complete.“); der Rückgabewert ist derselbe.
* Die Befehle `build` und `homebrew` der Hülle sind entfallen: 3.0.0 hat die
  Klassen dahinter ersetzt, und das Programm nutzt sie seit dem 02.10.2026
  nicht mehr. Pakete baut Dump Forge.
* Damit entfällt auch der eigene Patch am Paketbau der 2.6.0 (Ordner `patch/`).

Bewacht von `test_prosperopkg.py` und `test_prosperopkg_lesen.py`.
