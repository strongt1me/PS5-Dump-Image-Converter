## New

- Before building a PS4 package, the program checks the title ID, the content ID and the version entries in `param.sfo`. If one is wrong (for example `1.14` instead of `01.14`), no package is built and the log names the wrong entry. Kraken Mount does not accept such packages.

## Changed

- Unsigned copies that a dumper leaves under `decrypted/` no longer trigger the question about signing, and they are left out of PS4 packages.
- Library, source “PS5”: if Kraken Mount 0.6.3 or newer runs instead of ShadowMount+, the `fakelib` of the backport folder and that of the game count together too. If Kraken Mount uses its own AMPR EMU NG for a game folder, the details say so.

## Updated

- PS5 Cooling & System Center 2.17.3 → 2.17.5 (signs unsigned programs of PS4 games when converting, includes Kraken Mount 0.6.3).
- ps5upload 14.0.3 → 14.0.8 (an edit in an open save is no longer lost when you close it; according to its author not tested on a real PS5 yet).
- zftpd 1.7.2 → 1.8.0 (starts on firmware 14.xx, downloads through the web page are no longer cut short). According to its author, decrypting protected files on firmware 14.xx can crash the console.
- ps5debug-NG 1.3.3 → 1.3.4 and WelcomeHubActivator 1.3.0 → 1.4.0 (both now up to firmware 14.42), PatchDL 0.3.18 → 0.3.19 (knows firmware 14.00 to 14.42).
- nanoDNS 0.4 → 0.4a (firmware 14.42; by default it now also blocks Sony's server for game packages, an existing `nanodns.ini` stays as it is).
- Linux Flasher 2.1.0 → 2.1.2 (downloads the newest PS5-CachyOS image of 2026-12-26).

## Fixed

- Packages (`.pkg`) made from PS4 games did not start (CE-100008-9) if the game's programs were unsigned. The program now signs them in the finished package – in Tasks 5 and 6, on the “PKG / FPKG” page and from the command line.
- Tasks 5 and 6: the program reported a finished PS4 package (`.pkg`) as failed at the end, and before building it asked for a `param.json` that a PS4 package does not need.
- In older PS4 games the program did not recognize an unsigned `eboot.bin`. It is now found and signed.
- The “Updates” button took a version with a letter at the end (nanoDNS 0.4a) for the installed 0.4 and reported it as up to date. It now points out the difference.

## Downloads

- **Windows:** `PS5_Dump_Image_Converter_v2.0.12.exe` (needs administrator rights at startup).
- **Linux (x86-64):** `PS5_Dump_Image_Converter_v2.0.12_linux_x86_64` – make it executable with `chmod +x` after downloading.
- **macOS:** `PS5_Dump_Image_Converter_v2.0.12_macos_arm64.dmg` (Apple Silicon) and `PS5_Dump_Image_Converter_v2.0.12_macos_x86_64.dmg` (Intel). If macOS says “The developer cannot be verified” at the first start, section 20.3 of the user manual helps.

**Full Changelog**: https://github.com/strongt1me/PS5-Dump-Image-Converter/compare/v2.0.11...v2.0.12

<details>
<summary>Deutsch (German)</summary>

## Neu

- Vor dem Bau eines PS4-Pakets prüft das Programm Title-ID, Content-ID und die Versionsangaben in der `param.sfo`. Stimmt eine nicht (etwa `1.14` statt `01.14`), entsteht kein Paket, und das Protokoll nennt die falsche Angabe. Kraken Mount nimmt solche Pakete nicht an.

## Geändert

- Unsignierte Kopien, die ein Dumper unter `decrypted/` ablegt, lösen keine Frage nach der Signatur mehr aus und kommen nicht mit ins PS4-Paket.
- Bibliothek, Quelle „PS5“: Läuft statt ShadowMount+ Kraken Mount 0.6.3 oder neuer, zählen das `fakelib` des Backport-Ordners und das des Spiels ebenfalls zusammen. Setzt Kraken Mount bei einem Spielordner seine eigene AMPR EMU NG ein, steht das dabei.

## Aktualisiert

- PS5 Cooling & System Center 2.17.3 → 2.17.5 (signiert unsignierte Programme von PS4-Spielen beim Konvertieren, Kraken Mount 0.6.3 ist dabei).
- ps5upload 14.0.3 → 14.0.8 (eine Änderung an einem offenen Spielstand geht beim Schließen nicht mehr verloren; laut Autor noch nicht an einer echten PS5 getestet).
- zftpd 1.7.2 → 1.8.0 (startet auf Firmware 14.xx, Downloads über die Weboberfläche brechen nicht mehr vorzeitig ab). Laut Autor kann das Entschlüsseln geschützter Dateien auf Firmware 14.xx die Konsole abstürzen lassen.
- ps5debug-NG 1.3.3 → 1.3.4 und WelcomeHubActivator 1.3.0 → 1.4.0 (beide jetzt bis Firmware 14.42), PatchDL 0.3.18 → 0.3.19 (kennt die Firmware 14.00 bis 14.42).
- nanoDNS 0.4 → 0.4a (Firmware 14.42; blockiert ab Werk jetzt auch Sonys Server für Spielpakete, eine vorhandene `nanodns.ini` bleibt unverändert).
- Linux Flasher 2.1.0 → 2.1.2 (lädt das neueste PS5-CachyOS-Abbild vom 26.12.2026).

## Behoben

- Pakete (`.pkg`) aus PS4-Spielen starteten nicht (CE-100008-9), wenn die Programme des Spiels unsigniert waren. Das Programm signiert sie jetzt im fertigen Paket – in den Aufgaben 5 und 6, auf der Seite „PKG / FPKG“ und über die Kommandozeile.
- Aufgaben 5 und 6: Ein fertiges PS4-Paket (`.pkg`) meldete das Programm am Ende als fehlgeschlagen, und vor dem Bau verlangte es eine `param.json`, die ein PS4-Paket nicht braucht.
- Bei älteren PS4-Spielen erkannte das Programm eine unsignierte `eboot.bin` nicht. Sie wird jetzt gefunden und signiert.
- Der Knopf „Updates“ hielt eine Fassung mit Buchstabe am Ende (nanoDNS 0.4a) für die vorhandene 0.4 und meldete sie als aktuell. Jetzt weist er auf den Unterschied hin.

## Downloads

- **Windows:** `PS5_Dump_Image_Converter_v2.0.12.exe` (benötigt Administratorrechte beim Start).
- **Linux (x86-64):** `PS5_Dump_Image_Converter_v2.0.12_linux_x86_64` – nach dem Download mit `chmod +x` ausführbar machen.
- **macOS:** `PS5_Dump_Image_Converter_v2.0.12_macos_arm64.dmg` (Apple Silicon) und `PS5_Dump_Image_Converter_v2.0.12_macos_x86_64.dmg` (Intel). Meldet macOS beim ersten Start „Der Entwickler kann nicht überprüft werden“, hilft Abschnitt 20.3 im Benutzerhandbuch.

**Vollständiges Changelog**: https://github.com/strongt1me/PS5-Dump-Image-Converter/compare/v2.0.11...v2.0.12

</details>
