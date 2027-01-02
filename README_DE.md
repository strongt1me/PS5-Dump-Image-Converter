<div align="center">

<img src="splash_image.png" alt="PS5 Dump &amp; Image Converter" width="720">

# PS5 Dump & Image Converter

**PS5-Dumps und Abbilder umwandeln, entpacken und prüfen, PS4- und PS5-Pakete bauen
und die Konsole gleich mit bedienen – unter Windows, Linux und macOS.**

![Version](https://img.shields.io/badge/Version-v2.0.16-blue)
![Tests](https://img.shields.io/badge/Tests-13328%20gr%C3%BCn-brightgreen)
![Lizenz](https://img.shields.io/badge/Lizenz-GPL--3.0--or--later-blue)
![Plattform](https://img.shields.io/badge/Plattform-Windows%20%7C%20Linux%20%7C%20macOS-0078D6)
![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB)
![Sprachen](https://img.shields.io/badge/Sprachen-DE%20%C2%B7%20EN%20%C2%B7%20ES%20%C2%B7%20IT%20%C2%B7%20FR-lightgrey)

[Funktionen](#funktionen) ·
[Ansichten](#ansichten) ·
[Download](#download) ·
[Voraussetzungen](#voraussetzungen) ·
[Bedienung](#bedienung) ·
[Dokumentation](#dokumentation) ·
[Rechtliches](#rechtliches) ·
[Credits](#credits)

<img src="docs/bilder/umwandeln.png" alt="Die Aufgabe „Dump-Ordner konvertieren“" width="860">

</div>

**English: [README.md](README.md) · Deutsch: [README_DE.md](README_DE.md) · Español: [README_ES.md](README_ES.md) · Italiano: [README_IT.md](README_IT.md) · Français: [README_FR.md](README_FR.md)**

Das Programm wandelt Dump-Ordner, `.ffpfsc`, `.exfat` und echte UFS2-basierte `.ffpkg`-Dateien
ineinander um, liest und baut PS4- und PS5-Pakete, baut AMPR EMU und BACKPORT ein und bringt
Werkzeuge für die Konsole mit: Payloads senden, Weboberflächen im Programm öffnen, die Spielbibliothek
der PS5 verwalten. Alles läuft über eine grafische Oberfläche mit zwei Bereichen – **UMWANDELN** und
**KONSOLE**; die Aufgaben 1 bis 6 und 8 gibt es auch ohne Fenster per Kommandozeile.

> [!IMPORTANT]
> Nur für **eigene, rechtmäßig erworbene** Inhalte. Piraterie und das Umgehen von Kopierschutz sind
> ausdrücklich nicht Zweck dieses Projekts – siehe [Haftungsausschluss](#haftungsausschluss).

## Funktionen

<table>
<tr>
<td width="33%" valign="top">

🔄 **Umwandeln**<br>
Dump-Ordner, `.ffpfsc`, `.exfat` und echte UFS2-`.ffpkg` in jede Richtung, auch direkt aus
`.zip`, `.7z` und `.rar`. Die Umwandlung läuft in der Regel in einem Zug ohne Zwischenordner – auch mit
AMPR EMU und BACKPORT –, ein `.ffpkg` entsteht ohne UFS2Tool. Angeboten werden nur Zielformate, die zur
erkannten Quelle passen; auf Wunsch wird die Quelle nach einem geprüften Lauf gelöscht.

</td>
<td width="33%" valign="top">

🗃 **Sammeln & Exportieren**<br>
Sammelkonvertierung mehrerer Container und AIO-Konvertierung für Ordner oder Container in ein
passendes Zielformat.

</td>
<td width="33%" valign="top">

✅ **Validator**<br>
Integritätsbericht für Dump-Ordner und Container – bevor etwas auf die Konsole wandert.

</td>
</tr>
<tr>
<td valign="top">

📦 **PKG / FPKG**<br>
PS4- und PS5-Pakete lesen, entpacken, zu Abbildern bauen, Updates laden und an die Konsole senden.

</td>
<td valign="top">

🧩 **AMPR EMU & BACKPORT**<br>
Beim Erstellen einbauen, mit [Asset-Packs](#asset-packs-lz4-oder-zstd) (LZ4, für AMPR EMU NG auch zstd mit eigenen TOML-Regeln). Für ASTRO BOT, EA Sports UFC 6 sowie Unity- und
Insomniac-Spiele liegen getestete Packprofile bei.

</td>
<td valign="top">

🎯 **AMPR-Mitschnitt**<br>
Der Assistent erzeugt aus echten Spieldurchläufen auf der PS5 ein maßgeschneidertes Packprofil.

</td>
</tr>
<tr>
<td valign="top">

🎮 **Konsole & Payloads**<br>
PS5 im Netz finden, Dienste prüfen, Payloads senden; Favoriten gehen auf Wunsch beim Programmstart
automatisch hinaus.

</td>
<td valign="top">

🌐 **Weboberflächen & Autoloader**<br>
Weboberflächen der Konsole im Programm (unter Windows) oder im Browser öffnen; WebKit Autoloader von itsPLK mit Versionswahl.

</td>
<td valign="top">

📚 **Bibliothek & Spiel-Info**<br>
Spielbibliothek von Rechner und PS5 mit Cover; Spiel-Info mit Updates & Patches zu jedem Titel.

</td>
</tr>
<tr>
<td valign="top">

🛠 **Werkzeuge**<br>
ShadowMount+, SMPlusGui, Prospero Manager, Cooling & System Center - Pro, BFpilot, Asset-Pack (prüfen und entpacken),
der Y2JB Updater und Orbit Play (Remote Play ohne PSN) erreichen Sie aus der
Seitenleiste. Unter WEITERE TOOLS ändert ABBILD BEARBEITEN einzelne Dateien eines Abbilds
(entpacken, ersetzen, umbenennen, löschen, neu packen); „Direkt ändern“ schreibt in `.exfat`, `.ffpkg` und
`.ffpfs` ohne Entpacken, und ein Journal macht einen Abbruch rückgängig. „Geräte im Netz“ findet NAS und
Rechner im Netz und setzt eine Windows-Freigabe als Quelle oder Ziel.

</td>
<td valign="top">

⌨ **Kommandozeile**<br>
Die Aufgaben 1 bis 6 und 8 auch ohne Fenster (`--cli`), dazu Umgebungsprüfung (`--doktor`) und Werkzeugpflege.

</td>
<td valign="top">

🖥 **Windows, Linux, macOS**<br>
Dieselbe Oberfläche und dieselben Aufgaben auf allen drei Systemen; Deutsch, Englisch, Spanisch, Italienisch und Französisch.

</td>
</tr>
</table>

## Ansichten

<table>
<tr>
<td width="50%"><img src="docs/bilder/konsole.png" alt="Konsole und Payloads"></td>
<td width="50%"><img src="docs/bilder/webkit.png" alt="WebKit Autoloader"></td>
</tr>
<tr>
<td align="center">Konsole & Payloads: Dienste prüfen, Payloads und Favoriten senden</td>
<td align="center">WebKit Autoloader: Installer senden, Host starten</td>
</tr>
<tr>
<td width="50%"><img src="docs/bilder/pkg.png" alt="PKG und FPKG"></td>
<td width="50%"><img src="docs/bilder/mitschnitt.png" alt="AMPR-Mitschnitt-Assistent"></td>
</tr>
<tr>
<td align="center">PKG / FPKG: Pakete lesen, bauen, Updates laden</td>
<td align="center">AMPR-Mitschnitt: Packprofil aus echten Spieldurchläufen</td>
</tr>
</table>

## Download

Die fertigen Programme liegen unter
**[Releases](https://github.com/strongt1me/PS5-Dump-Image-Converter/releases/latest)**:

| System | Datei | Start |
| --- | --- | --- |
| 🪟 Windows 10/11 | `PS5_Dump_Image_Converter_vX.Y.Z.exe` | Doppelklick |
| 🐧 Linux | `PS5_Dump_Image_Converter_vX.Y.Z_linux_x86_64` | einmal `chmod +x`, dann starten |
| 🍎 macOS (Apple Silicon) | `…_macos_arm64.dmg` | `Erste Installation.command` im Abbild |
| 🍎 macOS (Intel) | `…_macos_x86_64.dmg` | `Erste Installation.command` im Abbild |

Unter macOS legt `Erste Installation.command` die App ab und entfernt die Quarantäne-Markierung.

## Voraussetzungen

- **Windows 10/11**, eine aktuelle Linux-Distribution oder **macOS** (getestet unter macOS 15; ältere Versionen sind ungetestet)
- Genug freier Speicherplatz für Quelle, Zwischenstand und Ausgabe
- **Windows:** Die fertige EXE fragt beim Start nach Administratorrechten (UAC). Auch beim Start des Fensters aus dem Quelltext
  fragt das Programm danach (nicht bei `--help`, `--version`, `--doktor` und `--werkzeuge-pruefen`). Ohne sie startet das Fenster nicht: Wird die
  UAC-Abfrage abgelehnt, meldet das Programm das und endet; `--cli` ohne Adminrechte endet mit dem Rückgabewert 3
- **Kein OSFMount nötig:** `.exFAT`-Abbilder liest das Programm mit seinem eingebetteten exFAT-Leser, ohne
  etwas einzuhängen – auf jedem System. [OSFMount](https://www.osforensics.com/tools/mount-disk-images.html)
  ist nur der Rückfall für ungewöhnliche Abbilder unter Windows; wird er gebraucht, sagt das Programm es
  und kann ihn selbst installieren
- **Aus dem Quelltext:** Python 3.11+ und `pip`; für PS5-Pakete (`.pkg`) dazu die .NET-Laufzeit 10, die in den fertigen Programmen schon enthalten ist.
  `python scripts/dotnet_laufzeit_holen.py` holt sie, oder du installierst sie selbst ([Microsoft](https://dotnet.microsoft.com/download/dotnet/10.0))

## Bedienung

Die Seitenleiste hat zwei Bereiche, zwischen denen der Knopf **BEREICH WECHSELN** umschaltet.

<table>
<tr>
<th width="50%">UMWANDELN</th>
<th width="50%">KONSOLE</th>
</tr>
<tr>
<td valign="top">

| Nr. | Aufgabe |
| ---: | --- |
| 1 | Dump-Ordner konvertieren |
| 2 | ffpfsc konvertieren |
| 3 | exFAT konvertieren |
| 4 | ffpkg konvertieren |
| 5 | Sammelkonvertierung |
| 6 | AIO Konvertierung |
| 7 | PKG / FPKG |
| 8 | Validator |

</td>
<td valign="top">

| Nr. | Werkzeug |
| ---: | --- |
| 1 | Konsole & Payloads |
| 2 | WebKit Autoloader |
| 3 | Bibliothek |
| 4 | Prospero Manager |
| 5 | Cooling & System Center - Pro |
| 6 | ShadowMount+ |
| 7 | SMPlusGui |
| 8 | BFpilot |
| 9 | AMPR EMU Manager |
| 10 | AMPR-Mitschnitt |
| 11 | Asset-Pack |
| 12 | Y2JB Updater |
| 13 | Orbit-Play-PS5 |

</td>
</tr>
</table>

Was jeder Knopf genau macht, erklärt das **[Benutzerhandbuch](BENUTZERHANDBUCH.html)**; kurze Antworten
stehen in der **[FAQ](FAQ.html)**. Im Programm öffnen beides die Knöpfe **BENUTZERHANDBUCH** und **FAQ**
oben in der Titelleiste, in der Sprache der Oberfläche.

## Asset-Packs: LZ4 oder zstd

Ein **Asset-Pack** legt die Dateien eines Spiels in wenige große Bänder (`.pak`) und teilt sie in Blöcke, die einzeln
verdichtet werden. Ein Verzeichnis (`.index`) sagt dem AMPR EMU auf der Konsole, welche Datei in welchem Block liegt; beim Spielen
liest und entpackt er nur die Blöcke, die gerade gebraucht werden. Das spart Platz auf dem Datenträger und Dateideskriptoren auf
der Konsole. Das Programm baut die Bänder beim Erstellen des Abbilds und prüft sie gegen die Quelle (Aufbau ganz, Inhalt als Stichprobe; mit „Vollständige Prüfung“ jedes Byte); die Quelle selbst
bleibt unverändert.

Zur Wahl stehen zwei Packverfahren:

| | **LZ4** (Vorgabe) | **zstd** |
| --- | --- | --- |
| Ergebnis | `ampr_assets-*.pak` + `ampr_assets.index` | `ampr_zstd-NNN.pak` + `ampr_zstd.index` |
| Gelesen von | jeder AMPR-EMU-Fassung, die Packs liest (drakmor ab 0.4.2.1 und NG) | nur **AMPR EMU NG** (ampr-emu-ng) |
| Platzbedarf | kleiner als lose Dateien | meist noch kleiner |
| Stufen | 1–12, Vorgabe 9 | 1–22, Vorgabe 5 |
| Was gepackt wird | nach Packprofil (Standard, mitgeliefert oder eigenes) | alles außer den Systemdateien; eigene Regeln als TOML-Datei |

**So geht's** (Aufgaben 1–6; Aufgabe 7 beim Umwandeln in ein Abbild):

1. Quelle wählen (je nach Aufgabe ein Dump-Ordner, ein Abbild oder ein Archiv).
2. In der Gruppe **BEIM ERSTELLEN EINBAUEN** **AMPR EMU** anhaken und als Methode **Asset-Pack** wählen. Bei „Normal“ wird nichts gepackt.
3. In der zweiten Zeile das **Packverfahren** (LZ4 oder zstd) und rechts daneben die **Packstufe** wählen. Bei zstd zeigt die Versionsliste nur NG.
4. Erstellen. Das Protokoll nennt, wie viele Dateien gepackt werden und wie viele lose bleiben.

Dieselbe Wahl gibt es unter **EINSTELLUNGEN** und auf der Kommandozeile (`--ampr-pack-verfahren zstd --ampr-zstd-stufe 9`).

Gut zu wissen:

- Mit NG fehlen die gepackten Originale im Ergebnis (bei zstd immer, bei LZ4, solange ohne Zwischenordner gepackt wird) – den Quell-Dump aufheben, bis das Spiel an der Konsole läuft.
- Das Pack entsteht nicht nur aus einem Dump-Ordner: Wird ein Abbild umgewandelt (zum Beispiel ein `.ffpfsc` zu einem Dump-Ordner), entpackt das Programm es zuerst in einen Arbeitsordner und packt dort; die gepackten Originale fallen nur in dieser Arbeitskopie weg, die Quelle bleibt unverändert.
- Ein fertiger Dump-Ordner lässt sich auch direkt packen, ohne Abbild: KONSOLE → **11. Asset-Pack** → **PACKEN …** baut zstd-Packs in den gewählten Spielordner (der mit `eboot.bin`; nur für AMPR EMU NG – deren `libSceAmpr.sprx` gehört in `fakelib/` des Ordners; fehlt sie, packt das Programm nur nach Rückfrage, weil NG auch über ShadowMount+ laufen kann – dort muss dann das automatische Aktualisieren aus sein – bis 1.7beta11 `update_emulators=0` und `auto_update_ampr=0`, ab 1.7beta12 `[emulators] update_enabled` und `auto_update_ampr` –, sonst ersetzt ShadowMount+ NG wieder durch drakmors AMPR). Gepackt wird erst in einen Nachbarordner, geprüft, dann übernommen; fehlt der `ampr_emu.index`, wird er angelegt. Die Originale bleiben liegen, außer du bestätigst das Entfernen – dann wird jedes Byte geprüft, und **ENTPACKEN …** stellt die Dateien wieder her.
- Ob ein bestimmtes Spiel mit zstd läuft, zeigt nur ein Test an der Konsole. Zwei Spiele mit zstd-Packs aus diesem Programm liefen bisher ohne Fehler (FW 12.00).
- Systemdateien (`eboot.bin`, Module, `sce_sys`) bleiben immer lose.

Mehr dazu in der **[LZ4 & Asset Pack Anleitung](Anleitungen/AMPR_Asset_Packs_Mitschnitt_Assistent.html)** (im Programm: Knopf **LZ4 & Asset Pack Anleitung** oben in der Titelleiste) und im [Benutzerhandbuch](BENUTZERHANDBUCH.html).

## Dokumentation

| Dokument | Inhalt | Formate |
| --- | --- | --- |
| **Benutzerhandbuch** | Bedienung in einfacher Sprache: alle Aufgaben, die Werkzeugleiste, typische Fehler, Besonderheiten unter Linux und macOS | [HTML](BENUTZERHANDBUCH.html) · [PDF](BENUTZERHANDBUCH.pdf) |
| **FAQ** | die häufigsten Fragen kurz beantwortet | [HTML](FAQ.html) · [PDF](FAQ.pdf) |
| **FAQ (English)** | the most common questions, answered briefly | [HTML](FAQ_EN.html) · [PDF](FAQ_EN.pdf) |
| **Benutzerhandbuch (EN · ES · IT · FR)** | das Handbuch in vier weiteren Sprachen | [English](BENUTZERHANDBUCH_EN.html) · [Español](BENUTZERHANDBUCH_ES.html) · [Italiano](BENUTZERHANDBUCH_IT.html) · [Français](BENUTZERHANDBUCH_FR.html) |
| **README (EN · ES · IT · FR)** | diese Seite in vier weiteren Sprachen | [English](README.md) · [Español](README_ES.md) · [Italiano](README_IT.md) · [Français](README_FR.md) |
| **FAQ (Español)** | las preguntas más frecuentes, con respuestas breves | [HTML](FAQ_ES.html) · [PDF](FAQ_ES.pdf) |
| **FAQ (Italiano)** | le domande più frequenti, con risposte brevi | [HTML](FAQ_IT.html) · [PDF](FAQ_IT.pdf) |
| **FAQ (Français)** | les questions les plus fréquentes, avec des réponses brèves | [HTML](FAQ_FR.html) · [PDF](FAQ_FR.pdf) |
| **Changelog** | was sich je Version geändert hat | [CHANGELOG.md](CHANGELOG.md) |
| **Anleitungen** | AMPR Asset Packs mit Mitschnitt-Assistent (auch LZ4 und zstd), ShadowMount+ `fakelib` | [Anleitungen/](Anleitungen) |

## Für Fortgeschrittene

<details>
<summary><b>Kommandozeile</b> – die Aufgaben 1 bis 6 und 8 ohne Fenster</summary>

<br>

Über dieselbe geprüfte Ablauflogik wie die Oberfläche:

```bash
python PS5ImageConverter_Pro_FINAL_revised.py --cli --task 1 \
  --source "D:\Dumps\Spiel" --dest "D:\Ausgabe" --format ffpkg --yes
```

| Option | Bedeutung |
| --- | --- |
| `--cli` | aktiviert den Kommandozeilenmodus (erforderlich) |
| `--task N` | Aufgabe 1–6 oder 8 (Aufgabe 7, PKG / FPKG, hat keine Kommandozeile) |
| `--source PFAD` | Quellpfad; mehrere nur bei Aufgabe 5; ein PS4- oder PS5-Paket (`.pkg`) nur bei Aufgabe 5 und 6 |
| `--dest PFAD` | Zielordner (entfällt bei Aufgabe 8) |
| `--format …` | `folder`, `ffpfsc`, `ffpfs`, `exfat`, `ffpkg`, `pkg` (PS5-Paket, aus einem PS4-Spiel ein PS4-Paket; nur Aufgabe 5 und 6, nicht aus einem Paket) |
| `--temp PFAD` | Arbeitsordner überschreiben |
| `--yes` | Rückfragen automatisch bestätigen |
| `--quiet` | Protokoll nicht auf stdout spiegeln |
| `--shutdown-on-success` | nach Erfolg herunterfahren |
| `--archiv-passwort PASSWORT` | Passwort für ein verschlüsseltes Archiv als Quelle (Aufgabe 1 und 5); ohne Angabe probiert das Programm die üblichen Passwörter |
| `--ampr-pack-verfahren` | Packverfahren des Asset-Packs: `lz4` (Vorgabe) oder `zstd` (nur für AMPR EMU NG) |
| `--ampr-lz4-stufe N` | LZ4-Stufe des Asset-Packs, 1–12 (Vorgabe 9) |
| `--ampr-zstd-stufe N` | zstd-Stufe des Asset-Packs, 1–22 (Vorgabe 5) |
| `--dump-im-arbeitsordner` | den vorübergehenden Dump-Ordner der Umpack-Wege im Arbeitsordner statt beim Ziel anlegen |
| `--ausgabename VORLAGE` | Vorlage für den Namen des Ergebnisses, z. B. `"{title} [{title_id}]"`; Teile: `{name}` `{title}` `{title_id}` `{version}` `{region}` `{fw}` `{pack}`, Vorgabe `{name}` |
| `--umhuellt-neu-packen` | `.exFAT`/`.ffpkg` → `.ffpfsc` mit AMPR EMU/BACKPORT: entpacken, einbauen, wieder zu `.ffpfsc` packen |
| `--umhuellt-als-ordner` | auf demselben Weg stattdessen nur den Dump-Ordner bauen |
| `--ampr-index-trotz-assets` | `ampr_emu.index` auch bei vorhandenem Asset-Pack neu bauen |
| `--ampr-originale-weglassen` | beim Asset-Pack die gepackten Originale aus der Arbeitskopie entfernen (nur nach bestandenem Konsolentest sinnvoll; bei AMPR EMU NG mit zstd immer, ohne Rückfrage; ebenso mit LZ4, solange ohne Zwischenordner gepackt wird) |
| `--param-json-reparieren` | fehlerhafte `param.json` ohne Rückfrage reparieren (PS4-Spiel: die `param.json` entsteht aus der `param.sfo` – eine fehlende anlegen, die eigene des Spiels ohne gültige Title-ID ergänzen, eine unlesbare oder eine mit anderer Title-ID ersetzen) |
| `--param-json-online` | Titel und Content-ID dafür im Netz nachschlagen |
| `--quelle-loeschen` | die Quelle nach einem erfolgreich geprüften Lauf endgültig löschen (kein Papierkorb, keine Rückfrage); sie bleibt, wenn das Ergebnis fehlt, die Quelle sich während des Laufs geändert hat oder das Ergebnis sie ersetzt hat |
| `--wiederherstellen` | ein Abbild, dessen früheres Ändern mit Dump Forge unterbrochen wurde (daneben liegt `<Abbild>.forge-undo`), vor dem Lauf von Dump Forge wiederherstellen lassen (keine Rückfrage); ohne den Schalter wird es mit Grund abgewiesen und nicht verändert |

Die letzten acht entscheiden Rückfragen, die `--yes` bewusst **nicht** beantwortet: Ein Schalter für
Überschreib-Rückfragen soll nicht nebenbei den Weg wechseln, ein Asset-Pack unbrauchbar machen,
Spieldateien entfernen, die Quelle verändern oder löschen oder Daten ins Netz schicken.

Rückgabewerte: `0` Erfolg · `1` Fehler oder Abbruch · `2` ungültige Argumente · `3` fehlende
Administratorrechte · `4` nicht geprüft (Aufgabe 8 ohne die nötigen Rechte – kein Urteil über die Datei) ·
`5` Aufgabe 5: nicht alle Quellen umgewandelt – das Ergebnis hieße wie ein anderes aus demselben Lauf, oder
ein früheres Ändern mit Dump Forge ist unterbrochen (die Ausgabe nennt jede ausgelassene Quelle mit Grund).

> Unter Windows fordert `--cli` **keine** Rechte an – ein neu gestarteter Prozess wäre abgekoppelt, seine
> Ausgabe erreichte den Aufrufer nie. Starten Sie die Eingabeaufforderung deshalb selbst als Administrator.

</details>

<details>
<summary><b>Umgebungsprüfung</b> – <code>--doktor</code></summary>

<br>

Läuft etwas nicht, obwohl es anderswo läuft, klappert `--doktor` die häufigen Ursachen ab und liefert ein
Ergebnis, das sich in eine Fehlermeldung kopieren lässt – ohne Netzzugriff und ohne Zugangsdaten:

```bash
python PS5ImageConverter_Pro_FINAL_revised.py --doktor "E:\Temp" "E:\Ziel"
```

Beide Ordnerangaben sind freiwillig. Geprüft werden unter anderem abgeschaltete lange Pfade, das
Dateisystem der Ordner (auf FAT32 endet jede Datei bei 4 GB), Schreibrecht und freier Platz,
widersprüchliche Paketstände, ob sich die mitgelieferten Programme überhaupt starten lassen, und ob die
Einstellungsdatei lesbar ist.

Rückgabewerte: `0` nichts zu beanstanden · `1` mindestens ein echter Fehler. Dieselben Angaben stehen im
Fenster **DIAGNOSE** im Abschnitt *Doktor*.

> Die **fertige EXE** verlangt grundsätzlich Administratorrechte – das steht in ihrem Manifest und gilt für
> jeden Aufruf, auch für `--doktor`. Öffnen Sie die Eingabeaufforderung deshalb selbst als Administrator.
> Aus dem Quelltext heraus (`python …`) läuft die Prüfung ohne erhöhte Rechte.

</details>

<details>
<summary><b>Werkzeugpflege</b> – <code>--werkzeuge-pruefen</code></summary>

<br>

`--werkzeuge-pruefen` hält die mitgelieferten Payloads gegen ihre Veröffentlichungen:

```bash
python PS5ImageConverter_Pro_FINAL_revised.py --werkzeuge-pruefen
```

Der erste Teil läuft **ohne Netz** und vergleicht nur den Ordner `helloworld/` mit der Tabelle in
`THIRD_PARTY_LICENSES.md`; er steckt auch im Diagnosebericht im Abschnitt *Werkzeugpflege*. Der zweite Teil
liest eine öffentliche Fassungsliste – das ist der **einzige** Netzzugriff dieses Laufs, und er geschieht
nur, weil Sie den Befehl gegeben haben. Mit `--offline` bleibt er weg. Rückgabewerte: `0` nichts zu tun ·
`1` Abweichung, Rückstand oder Liste nicht erreichbar.

</details>

<details>
<summary><b>Selbst bauen und testen</b></summary>

<br>

```powershell
# Windows
.\Build_EXE.ps1
```

```bash
# Linux
chmod +x Build_Linux.sh && ./Build_Linux.sh

# macOS (--dmg erzeugt zusätzlich das Abbild)
chmod +x Build_macOS.sh && ./Build_macOS.sh --dmg
```

Die Testreihe läuft mit einem **eigenen Einstellungsordner** – viele Tests drücken echte Knöpfe und
speichern dabei, und ohne Umlenkung landen diese Änderungen in den Einstellungen des Programms:

```powershell
# Windows (PowerShell)
$env:PS5CONV_KONFIGORDNER = "$env:TEMP\ps5conv_pruefung\konfig"
python -m pytest -q
```

```bash
# Linux und macOS
PS5CONV_KONFIGORDNER="${TMPDIR:-/tmp}/ps5conv_pruefung/konfig" python -m pytest -q
```

Die Tests liegen im Ordner [`tests/`](tests), die Release Notes in [`release_notes/`](release_notes).

</details>

## Plattformunterschiede

Oberfläche, die Aufgaben 1–6 und 8, Kommandozeile und die Übertragung zur PS5 arbeiten überall gleich.
Unterschiede gibt es hier:

| Bereich | Linux und macOS |
| --- | --- |
| `.ffpkg` lesen und bauen | Verfügbar – das Programm liest und schreibt `.ffpkg` mit eigenem UFS2-Leser und -Schreiber, ohne UFS2Tool. Wo die Umwandlung ohne Zwischenordner nicht greift, geht es über UFS2Tool: Es liegt für Windows, Linux und macOS (Intel und Apple Silicon) bei; gelesen wird über `UFS2Tool extract`, gebaut über `newfs`/`makefs`. Nur das Einhängen über den Dokan-Treiber gibt es ausschließlich unter Windows. |
| PS4 PKG (Aufgabe 7 – PKG / FPKG) | OrbisPkgTool gibt es nur als Windows-Programm. Dort entpackt es PS4-Pakete zum Dump-Ordner und führt Basis, Update und DLC zusammen; ohne das Werkzeug bleiben ffpfsc und exFAT, die über PS4 FFPFSC direkt aus den Paketen gebaut werden – auch in Aufgabe 5 und 6, wo ein PS4-Paket deshalb nur unter Windows zum Dump-Ordner wird. Sammlung, Einzelheiten, Update-Abfrage und Senden gehen überall. |
| OSFMount-Ersatzwege | Nicht verfügbar; die nativen MkPFS-/exFAT-Wege sind vollständig vorhanden. |
| Erhöhte Rechte | Nicht nötig. |
| Einstellungen | `~/.config/PS5ImageConverterPro/` bzw. `~/Library/Application Support/PS5ImageConverterPro/` |
| Automatische Installation von Fremdwerkzeugen | Nur Windows; FileZilla wird sonst im `PATH` gefunden. |
| Weboberflächen der Konsole | Öffnen sich im Browser; die Anzeige im Programm (WebView2) gibt es nur unter Windows. |

## Rechtliches

### Haftungsausschluss

Dieses Projekt dient dem **Sichern und Verwalten von Inhalten, die Sie rechtmäßig erworben haben**, sowie
Bildungs- und Forschungszwecken.

- Verwenden Sie es **ausschließlich** mit Software, die Ihnen gehört.
- Das Umgehen technischer Schutzmaßnahmen, das Beschaffen, Verbreiten oder Öffentlich-Zugänglichmachen
  urheberrechtlich geschützter Inhalte ist **nicht** Zweck dieses Projekts und wird nicht unterstützt.
- In vielen Ländern ist bereits das Umgehen eines Kopierschutzes verboten – auch bei eigenen Datenträgern.
  **Prüfen Sie die Rechtslage in Ihrem Land.**
- Die Nutzung erfolgt auf **eigene Verantwortung und eigenes Risiko**. Die Autoren übernehmen keine Haftung
  für Schäden, Datenverlust, defekte Geräte oder rechtliche Folgen.
- Veränderungen an einer Spielkonsole können deren Garantie erlöschen lassen und sie unbrauchbar machen.

Dieses Projekt steht in **keiner Verbindung zu Sony Interactive Entertainment** und wird von dort weder
unterstützt noch geprüft. Alle Marken gehören ihren jeweiligen Inhabern.

Sichern Sie Originaldateien vor jeder Bearbeitung separat.

### Lizenz

Das Programm selbst steht seit dem 07.10.2026 unter der
[GNU General Public License, Version 3 oder neuer (GPL-3.0-or-later)](LICENSE).
Fassungen bis einschließlich v1.9.64 wurden unter der MIT-Lizenz veröffentlicht und bleiben für ihre
Empfänger unter MIT.

```
PS5 Dump & Image Converter
Copyright (C) 2026 strongt1me

This program is free software: you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation, either version 3 of the License, or
(at your option) any later version.

This program is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE.  See the
GNU General Public License for more details.
```

Für die mitgelieferten Fremdkomponenten gelten deren eigene Lizenzen, manche mit eigenen Bedingungen. Sie
stehen in [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md) und sind im Fenster **CREDITS** direkt
aufrufbar – vor einer Weiterverteilung bitte prüfen.

## Credits

- **PSBrew / Renan Barreto** ([@RenanGBarreto](https://github.com/RenanGBarreto)) – [MkPFS](https://github.com/PSBrew/MkPFS), die PFS-Engine dieses Programms
- **SvenGDK und Mitwirkende** – [UFS2Tool](https://github.com/SvenGDK/UFS2Tool) und **LibProsperoPkg**, das Werkzeug hinter „Paketkopf lesen“ in „PS4 PKG (Aufgabe 7 – PKG / FPKG)“
- **pearlxcore** – [OrbisPkgTool](https://github.com/pearlxcore/OrbisPkgTool) (MIT), die Engine hinter „PS4 PKG (Aufgabe 7 – PKG / FPKG)“; die Anregung zum Fenster gab das PS4 PKG Tool, aus dessen Code nichts übernommen ist
- **PS4 FFPFSC** – PS4-Pakete nach `.ffpfsc` (GPL-3.0-or-later)
- **andy-man** – [PS5 Wee Tools](https://github.com/andy-man/ps5-wee-tools), Werkzeug für den NOR-Flash der Konsole (GPL-3.0), unter WEITERE TOOLS
- **kerrdec97** – [ps5-exfat-builder](https://github.com/kerrdec97/ps5-exfat-builder), Vorarbeit und Orientierung
- **drakmor / Roman Tarasov** – [AMPR EMU](https://github.com/drakmor/ampr_emu) und die **AMPR PackTools** (GPL-3.0), Grundlage der Asset-Packs
- **danthespal** – [MkPFS.CSharp](https://github.com/danthespal/MkPFS.CSharp) (GPL-3.0), die getesteten Packprofile für ASTRO BOT, EA Sports UFC 6, Unity- und Insomniac-Spiele
- **libScePlayGo-Stub** – PS5-Homebrew-Community, meldet PlayGo-Inhalte als installiert
- **John Törnblom** – [PS5 Payload SDK](https://github.com/ps5-payload-dev/sdk); `appinst.elf` hinter „App direkt installieren“ ist von dessen Beispiel abgeleitet (GPL-3.0)
- **PS5 BackPork Kitchen**, **BestPig**, **idlesauce**, **John Törnblom**, **CyB1K** – Verfahren und Vorlagen für BACKPORT
- **PassMark Software** – OSFMount
- **Dokan-Projekt** – Windows-Dateisystemtreiber
- **PyInstaller-Projekt** – Programmbündelung

Die vollständige Danksagung – mit Bild, Werken und GitHub-Links der Entwicklerinnen und Entwickler, auch der
mitgelieferten Payloads und vieler bekannter Köpfe der Community – steht im Fenster **CREDITS** und in
[THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md).

Die Funktion **BACKPORT** setzt auf Verfahren auf, die in der Szene entwickelt und veröffentlicht wurden.
