## Changed

- Source and target may be in the same format with every integration, also AMPR EMU in the Normal method; with administrator rights the program no longer loads or fills packages installed afterwards from the settings folder.

## Updated

- PS5Upload 13.0.13 → 13.0.16 and PS5 Cooling & System Center – Pro 2.3.0 → 2.3.2.

## Fixed

- A PS4 game in an image did not start on the console without a param.json next to its param.sfo; the program now checks for it, and on build and in task 8 offers to create, complete or replace it (command line: --param-json-reparieren).
- Direct downloads no longer mix two versions of one package under the same file name, and “Updates” no longer asks a source again within the hour (GitHub counts even answers of “unchanged” against its limit).
- Batch conversion from folder to folder could delete the wrong target folder, and closing the program could delete a finished result when a parent folder of the target started with “ps5conv_”.
- Resuming task 2 after “dump incomplete” built a half game; the saved state now carries the source and the result of the completeness check.
- The readers for PFS, UFS2 and exFAT images are hardened against implausible sizes and names, and task 8 reports an error in the param.json as FAILED instead of a warning.

## Downloads

- **Windows:** `PS5_Dump_Image_Converter_v2.0.4.exe` (needs administrator rights at startup).
- **Linux (x86-64):** `PS5_Dump_Image_Converter_v2.0.4_linux_x86_64` – make it executable with `chmod +x` after downloading.
- **macOS:** `PS5_Dump_Image_Converter_v2.0.4_macos_arm64.dmg` (Apple Silicon) and `PS5_Dump_Image_Converter_v2.0.4_macos_x86_64.dmg` (Intel). If macOS says “The developer cannot be verified” at the first start, section 20.3 of the user manual helps.

**Full Changelog**: https://github.com/strongt1me/PS5-Dump-Image-Converter/compare/v2.0.3...v2.0.4

<details>
<summary>Deutsch (German)</summary>

## Geändert

- Quelle und Ziel dürfen mit jedem Einbau im selben Format sein, auch AMPR EMU in der Methode Normal; mit Adminrechten lädt und füllt das Programm nachinstallierte Pakete aus dem Einstellungsordner nicht mehr.

## Aktualisiert

- PS5Upload 13.0.13 → 13.0.16 und PS5 Cooling & System Center – Pro 2.3.0 → 2.3.2.

## Behoben

- Ein PS4-Spiel in einem Abbild startete an der Konsole nicht ohne eine param.json neben der param.sfo; das Programm prüft sie jetzt und bietet beim Bauen und in Aufgabe 8 an, sie anzulegen, zu ergänzen oder zu ersetzen (Befehlszeile: --param-json-reparieren).
- Direkt-Downloads mischen nicht mehr zwei Fassungen eines Pakets unter demselben Dateinamen, und „Updates“ fragt eine Quelle innerhalb der Stunde nicht erneut (GitHub zählt auch Antworten „unverändert“ gegen sein Limit).
- Die Sammelkonvertierung von Ordner zu Ordner konnte einen falschen Zielordner löschen, und das Beenden des Programms konnte ein fertiges Ergebnis löschen, wenn ein Elternordner des Ziels mit „ps5conv_“ begann.
- Das Fortsetzen von Aufgabe 2 nach „Dump unvollständig“ baute ein halbes Spiel; der Zwischenstand trägt jetzt die Quelle und das Ergebnis der Vollständigkeitsprüfung.
- Die Leser für PFS-, UFS2- und exFAT-Abbilder sind gegen unplausible Größen und Namen gehärtet, und Aufgabe 8 meldet einen Fehler in der param.json als FAILED statt als Warnung.

## Downloads

- **Windows:** `PS5_Dump_Image_Converter_v2.0.4.exe` (benötigt Administratorrechte beim Start).
- **Linux (x86-64):** `PS5_Dump_Image_Converter_v2.0.4_linux_x86_64` – nach dem Download mit `chmod +x` ausführbar machen.
- **macOS:** `PS5_Dump_Image_Converter_v2.0.4_macos_arm64.dmg` (Apple Silicon) und `PS5_Dump_Image_Converter_v2.0.4_macos_x86_64.dmg` (Intel). Meldet macOS beim ersten Start „Der Entwickler kann nicht überprüft werden“, hilft Abschnitt 20.3 im Benutzerhandbuch.

**Vollständiges Changelog**: https://github.com/strongt1me/PS5-Dump-Image-Converter/compare/v2.0.3...v2.0.4

</details>
