## New

- Batch conversion and AIO conversion accept PS4 and PS5 packages (.pkg) as a source – base and updates of a PS4 game are bundled into one game – and also build a PS5 package (.pkg) from game folders and images.

## Changed

- When a game wants to open the PlayStation Store after a BACKPORT to firmware 4 to 6, which that firmware does not support in this form, it is now told that this is not possible instead of waiting for a dialog that never appears.
- A package from Dump Forge 0.6.0 no longer carries an AMPR runtime (Kraken Mount brings its own); when converting, Forge inserts ampr-emu-ng, and the question before the build says so.
- Without a chosen version, AMPR EMU follows the packs in the game: without packs the newest regular one, with LZ4 packs the newest pack-capable one, with a zstd pack the newest NG version.
- Button 5 of the CONSOLE bar is now called “Cooling & System Center - Pro”.

## Updated

- BFpilot 0.4.4 → 0.5.0 (multilingual: German, English, French, Italian) with SMB shares and an archive service.
- Kraken Mount 0.3.1 → 0.4.2 (now also mounts images), Dump Forge 0.5.7 → 0.6.0, AMPR EMU NG 0.5.0 → 0.5.1, plus AMPR EMU 0.4.2.2 for the pack build.
- PS5Upload 12.6.24 → 13.0.5, Payload Manager 0.6.3 → 0.6.4, zftpd 1.7.0 → 1.7.1, garlic-savemgr 2.0 → 2.0.2 and PS5 Cooling & System Center – Pro 1.92.0 → 1.99.0.
- Web File Manager 1.14 → 1.15, Linux Flasher 1.6.4 → 1.6.5, Home Hider 2.0.0 → 2.1.0, PoorDS4 rc51 → 0.2.0 and WebKit Autoloader 0.6.0 from a pre-release to the release.

## Fixed

- After a BACKPORT to firmware 4 to 6, some games crashed at start because a needed replacement library was missing; the program now also picks the libraries that other replacement libraries need themselves (measured with Valheim on FW 4.03).
- Newer Unity games stayed on a black screen without an error message after a BACKPORT to firmware 4 or 5 (measured with Valheim on FW 4.03).
- Newer Unity games did not accept a controller after a BACKPORT to firmware 4 to 6 and asked for one to be connected; controls and vibration now work (measured with Valheim on FW 4.03).
- FileZilla started with the FILEZILLA button accepts files and folders dragged in from Explorer again; it now runs without the program's administrator rights.
- Packages and images built by the “PKG / FPKG” page with Dump Forge got a permission list that excluded the signed-in user; they now inherit the permissions of the target folder.
- A PS4 package with “PPSA” or “PPSS” in the label part of its content ID (such as PPSSPP) was taken for a PS5 metadata package.
- Cancelling while a zstd pack is built takes effect at once instead of after the current file, and “Updates” reports an unreadable newer release as unclear instead of up to date.
- A foreign image with path characters in file names could write outside the target folder when unpacked; such images are now refused.
- An existing result is only replaced after the questions – whoever declines or cancels there keeps it.
- With administrator rights, the WebKit host now only starts as a verified copy, and a downloaded installer only with a valid signature.
- Further bugs from a full review, among them reading the autoloader list, in “EDIT IMAGE”, on the “PKG / FPKG” page, when sending after success and on port 8888 (zftpd or web file manager).

## Removed

- The older ftpsrv-ps5 1.15-ng is no longer bundled.

## Downloads

- **Windows:** `PS5_Dump_Image_Converter_v2.0.2.exe` (needs administrator rights at startup).
- **Linux (x86-64):** `PS5_Dump_Image_Converter_v2.0.2_linux_x86_64` – make it executable with `chmod +x` after downloading.
- **macOS:** `PS5_Dump_Image_Converter_v2.0.2_macos_arm64.dmg` (Apple Silicon) and `PS5_Dump_Image_Converter_v2.0.2_macos_x86_64.dmg` (Intel). If macOS says “The developer cannot be verified” at the first start, section 20.3 of the user manual helps.

**Full Changelog**: https://github.com/strongt1me/PS5-Dump-Image-Converter/compare/v2.0.1...v2.0.2

<details>
<summary>Deutsch (German)</summary>

## Neu

- Sammelkonvertierung und AIO Konvertierung nehmen PS4- und PS5-Pakete (.pkg) als Quelle – Basis und Updates eines PS4-Spiels werden zu einem Spiel gebündelt – und bauen aus Spielordnern und Abbildern auch ein PS5-Paket (.pkg).

## Geändert

- Will ein Spiel nach einem BACKPORT für Firmware 4 bis 6 den PlayStation Store öffnen, den diese Firmware so noch nicht kennt, erfährt es jetzt, dass das nicht geht, statt auf einen Dialog zu warten, der nie erscheint.
- Ein Paket aus Dump Forge 0.6.0 trägt keine AMPR-Laufzeit mehr (Kraken Mount bringt sie mit); beim Umwandeln setzt Forge ampr-emu-ng ein, und die Rückfrage vor dem Bau sagt das.
- Ohne gewählte Fassung richtet sich AMPR EMU nach den Packs im Spiel: ohne Packs die neueste normale, bei LZ4-Packs die neueste pack-fähige, bei zstd-Pack die neueste NG-Fassung.
- Knopf 5 der KONSOLE-Leiste heißt jetzt „Cooling & System Center - Pro“.

## Aktualisiert

- BFpilot 0.4.4 → 0.5.0 (mehrsprachig: Deutsch, Englisch, Französisch, Italienisch) mit SMB-Freigaben und Archivdienst.
- Kraken Mount 0.3.1 → 0.4.2 (hängt jetzt auch Abbilder ein), Dump Forge 0.5.7 → 0.6.0, AMPR EMU NG 0.5.0 → 0.5.1, dazu AMPR EMU 0.4.2.2 für den Pack-Bau.
- PS5Upload 12.6.24 → 13.0.5, Payload Manager 0.6.3 → 0.6.4, zftpd 1.7.0 → 1.7.1, garlic-savemgr 2.0 → 2.0.2 und PS5 Cooling & System Center – Pro 1.92.0 → 1.99.0.
- Web File Manager 1.14 → 1.15, Linux Flasher 1.6.4 → 1.6.5, Home Hider 2.0.0 → 2.1.0, PoorDS4 rc51 → 0.2.0 und WebKit Autoloader 0.6.0 von einer Vorabfassung auf die Freigabe.

## Behoben

- Nach einem BACKPORT für Firmware 4 bis 6 stürzten manche Spiele beim Start ab, weil eine benötigte Ersatzbibliothek fehlte; das Programm wählt jetzt auch die Bibliotheken, die andere Ersatzbibliotheken selbst brauchen (an Valheim auf FW 4.03 gemessen).
- Neuere Unity-Spiele blieben nach einem BACKPORT für Firmware 4 oder 5 ohne Fehlermeldung im schwarzen Bild hängen (an Valheim auf FW 4.03 gemessen).
- Neuere Unity-Spiele nahmen nach einem BACKPORT für Firmware 4 bis 6 keinen Controller an und baten, ihn anzuschließen; jetzt funktionieren Steuerung und Vibration (an Valheim auf FW 4.03 gemessen).
- Das über FILEZILLA gestartete FileZilla nimmt wieder Dateien und Ordner an, die aus dem Explorer hineingezogen werden; es läuft jetzt ohne die Adminrechte des Programms.
- Pakete und Abbilder, die die Seite „PKG / FPKG“ mit Dump Forge baut, bekamen eine Rechteliste, die den angemeldeten Nutzer ausschloss; sie erben jetzt die Rechte des Zielordners.
- Ein PS4-Paket mit „PPSA“ oder „PPSS“ im Namensteil der Content-ID (etwa PPSSPP) galt als PS5-Metadatenpaket.
- Abbrechen beim Bau eines zstd-Packs greift sofort statt erst nach der laufenden Datei, und „Updates“ meldet eine nicht lesbare neuere Freigabe als unklar statt als aktuell.
- Ein fremdes Abbild mit Pfadzeichen in Dateinamen konnte beim Entpacken außerhalb des Zielordners schreiben; solche Abbilder werden jetzt abgelehnt.
- Ein vorhandenes Ergebnis wird erst nach den Rückfragen ersetzt – wer dort ablehnt oder abbricht, behält es.
- Mit Adminrechten startet der WebKit-Host nur noch als geprüfte Kopie und ein heruntergeladener Installer nur mit gültiger Signatur.
- Weitere Fehler aus einer Gesamtprüfung, unter anderem beim Lesen der Autoloader-Liste, in „ABBILD BEARBEITEN“, auf der Seite „PKG / FPKG“, beim Senden nach Erfolg und an Port 8888 (zftpd oder Web-Dateimanager).

## Entfernt

- Die ältere ftpsrv-ps5 1.15-ng liegt nicht mehr bei.

## Downloads

- **Windows:** `PS5_Dump_Image_Converter_v2.0.2.exe` (benötigt Administratorrechte beim Start).
- **Linux (x86-64):** `PS5_Dump_Image_Converter_v2.0.2_linux_x86_64` – nach dem Download mit `chmod +x` ausführbar machen.
- **macOS:** `PS5_Dump_Image_Converter_v2.0.2_macos_arm64.dmg` (Apple Silicon) und `PS5_Dump_Image_Converter_v2.0.2_macos_x86_64.dmg` (Intel). Meldet macOS beim ersten Start „Der Entwickler kann nicht überprüft werden“, hilft Abschnitt 20.3 im Benutzerhandbuch.

**Vollständiges Changelog**: https://github.com/strongt1me/PS5-Dump-Image-Converter/compare/v2.0.1...v2.0.2

</details>
