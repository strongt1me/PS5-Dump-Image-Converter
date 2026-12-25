## New

- “Move” in the library puts a game on the computer into another folder. To another drive it is copied and verified, and only then is the original deleted. Nothing is overwritten.
- Library, source “PS5”: you can enter the address of the PS5 by hand (“Connect”), for example for a second console. “Find PS5” still searches the network for it.

## Changed

- The cards of the library now carry only the buttons you need there: on the computer “Copy”, “Move”, “Convert” and “Open path”, for the PS5 “Download to PC” and, on the running game, “Close game”.
- “Updates” no longer offers anything newer for NP Fake Signin; the bundled version stays 1.4.

## Updated

- PS5 Cooling & System Center 2.17.0 → 2.17.3 (fixes for games with a backport folder and for trophies in dumps of PS4 games, matches ShadowMount+ 1.7beta14a).
- ps5upload 13.1.57 → 14.0.3 (large uploads no longer start over because of one damaged block; according to its author some of the changes are not tested on a real PS5 yet).
- Kraken Mount 0.6.2 → 0.6.3 (a backport's `fakelib` now goes over the game's own one instead of replacing it).
- Linux Flasher 2.0.0 → 2.1.0 (new “M2” button for Linux on an M.2) and PatchDL 0.3.17 → 0.3.18 (holds back PS4 updates your firmware is too old for).
- zftpd 1.7.1 → 1.7.2, PrefBar 0.4.0 → 0.4.1, garlic-worker 1.7.11 → 1.7.13, NP Fake Signin 1.3 → 1.4 and garlic-savemgr 2.0.8 (the last two rebuilt with a newer SDK).

## Fixed

- For games with a backport folder the library listed only what that folder contains. If the PS5 runs ShadowMount+ 1.7beta14a or newer, the game's own `fakelib` now counts too, including an AMPR EMU or PlayGo in it.

## Removed

- Starting, deleting, mounting and unmounting, copying and converting on the console, App Dumper and file manager in the library. You find them in the PS5 Cooling & System Center (button 5) and under “Console & payloads”.
- “Install app …” in the library (putting a homebrew app from its ZIP onto the PS5).

## Downloads

- **Windows:** `PS5_Dump_Image_Converter_v2.0.11.exe` (needs administrator rights at startup).
- **Linux (x86-64):** `PS5_Dump_Image_Converter_v2.0.11_linux_x86_64` – make it executable with `chmod +x` after downloading.
- **macOS:** `PS5_Dump_Image_Converter_v2.0.11_macos_arm64.dmg` (Apple Silicon) and `PS5_Dump_Image_Converter_v2.0.11_macos_x86_64.dmg` (Intel). If macOS says “The developer cannot be verified” at the first start, section 20.3 of the user manual helps.

**Full Changelog**: https://github.com/strongt1me/PS5-Dump-Image-Converter/compare/v2.0.10...v2.0.11

<details>
<summary>Deutsch (German)</summary>

## Neu

- „Verschieben“ in der Bibliothek bringt ein Spiel am Rechner in einen anderen Ordner. Auf ein anderes Laufwerk wird kopiert und geprüft, erst danach wird das Original gelöscht. Überschrieben wird dabei nichts.
- Bibliothek, Quelle „PS5“: Die Adresse der PS5 kannst du von Hand eintragen („Verbinden“), etwa für eine zweite Konsole. „PS5 suchen“ sucht sie wie bisher im Netz.

## Geändert

- Die Karten der Bibliothek tragen nur noch die Knöpfe, die du dort brauchst: am Rechner „Kopieren“, „Verschieben“, „Konvertieren“ und „Pfad öffnen“, bei der PS5 „Am PC herunterladen“ und beim laufenden Spiel „Spiel beenden“.
- „Updates“ bietet für NP Fake Signin nichts Neueres mehr an; mitgeliefert bleibt die 1.4.

## Aktualisiert

- PS5 Cooling & System Center 2.17.0 → 2.17.3 (behebt Fehler bei Spielen mit Backport-Ordner und bei Trophäen in Dumps von PS4-Spielen, passt zu ShadowMount+ 1.7beta14a).
- ps5upload 13.1.57 → 14.0.3 (große Übertragungen beginnen nach einem beschädigten Block nicht mehr von vorn; einige Neuerungen sind laut Autor noch nicht an einer echten PS5 getestet).
- Kraken Mount 0.6.2 → 0.6.3 (das `fakelib` eines Backports ergänzt jetzt das des Spiels, statt es zu ersetzen).
- Linux Flasher 2.0.0 → 2.1.0 (neuer Knopf „M2“ für Linux auf einer M.2) und PatchDL 0.3.17 → 0.3.18 (hält PS4-Updates zurück, für die deine Firmware zu alt ist).
- zftpd 1.7.1 → 1.7.2, PrefBar 0.4.0 → 0.4.1, garlic-worker 1.7.11 → 1.7.13, NP Fake Signin 1.3 → 1.4 und garlic-savemgr 2.0.8 (die letzten beiden als Neubau mit neuerem SDK).

## Behoben

- Die Bibliothek nannte bei Spielen mit Backport-Ordner nur dessen Einbauten. Läuft auf der PS5 ShadowMount+ 1.7beta14a oder neuer, zählt jetzt auch das `fakelib` des Spiels, samt AMPR EMU und PlayGo darin.

## Entfernt

- Starten, Löschen, Ein- und Aushängen, Kopieren und Konvertieren auf der Konsole, App-Dumper und Dateimanager in der Bibliothek. Du findest sie im PS5 Cooling & System Center (Knopf 5) und unter „Konsole & Payloads“.
- „App installieren …“ in der Bibliothek (eine Homebrew-App aus ihrem ZIP auf die PS5 bringen).

## Downloads

- **Windows:** `PS5_Dump_Image_Converter_v2.0.11.exe` (benötigt Administratorrechte beim Start).
- **Linux (x86-64):** `PS5_Dump_Image_Converter_v2.0.11_linux_x86_64` – nach dem Download mit `chmod +x` ausführbar machen.
- **macOS:** `PS5_Dump_Image_Converter_v2.0.11_macos_arm64.dmg` (Apple Silicon) und `PS5_Dump_Image_Converter_v2.0.11_macos_x86_64.dmg` (Intel). Meldet macOS beim ersten Start „Der Entwickler kann nicht überprüft werden“, hilft Abschnitt 20.3 im Benutzerhandbuch.

**Vollständiges Changelog**: https://github.com/strongt1me/PS5-Dump-Image-Converter/compare/v2.0.10...v2.0.11

</details>
