## Changed

- For ps5upload and Disk Space Analyzer, “Open web interface” now says which switch must be on at the PS5 so that the page appears on the PC.

## Updated

- BFpilot 0.5.1 → 0.5.2 (installs packages straight from the network and from NTFS drives, starts on firmware 14.23 to 14.42). Its page now opens only via the IP address or a short name, not via names such as `ps5.fritz.box`.
- PS5 Cooling & System Center 2.17.5 → 2.17.6 (recognizes incomplete PS4 packages before installing, copying from an FTP server no longer leaves out folders without a message).
- ps5upload 14.0.8 → 14.0.10 (the command “light back to normal” is gone because it turns off the beep on some consoles), PrefBar 0.4.1 → 0.4.2 (firmware 14.00 to 14.40 experimental), zftpd 1.8.0 → 1.8.1 (unchanged for the PS5).
- ftpsrv 1.16.1 → 1.16.2 (firmware 14.40 and 14.42, also when decrypting protected files).
- kstuff-ng 1.05 → 1.06, now two files: `kstuff-ng_v1.06.elf` for firmware up to 13.60 and `kstuff-ng_v1.06_14xx.elf` only for firmware 14.00 to 14.42. Both have been tested on consoles. Neither checks whether it matches the firmware.

## Fixed

- Y2JB Updater: after a check in the “Updates” window, “Load releases” ended with “Network error (429)” for up to an hour. When GitHub's limit of 60 requests per hour is reached, the program now reads the list from the GitHub website, which does not count.
- “Console & payloads”: for ShadowMount+, “Start selected” reported that there is no file in the “helloworld” folder although it is bundled. The button now sends it. If ShadowMount+ is already running, it sends nothing and says so.
- If a window closed shortly after opening (such as the notice of buttons 4 to 8 in CONSOLE), an error message could occasionally appear in the log afterwards.
- “Console & payloads”: every status check of the running GDB server (gdbsrv) left an endless loop behind on the PS5. After several checks the PS5 interface froze and restarted.
- “Console & payloads”: web server, ps-patch-system, PS4Mount, PatchDL, Disk Space Analyzer and PS5 Cleanup need up to 20 seconds on their first start. The program now waits long enough instead of showing a warning.
- “Console & payloads”: if another program such as PS5-Tools used port 8090, Home Hider was shown as running. When starting, the message no longer wrongly names zftpd either.

## Downloads

- **Windows:** `PS5_Dump_Image_Converter_v2.0.13.exe` (needs administrator rights at startup).
- **Linux (x86-64):** `PS5_Dump_Image_Converter_v2.0.13_linux_x86_64` – make it executable with `chmod +x` after downloading.
- **macOS:** `PS5_Dump_Image_Converter_v2.0.13_macos_arm64.dmg` (Apple Silicon) and `PS5_Dump_Image_Converter_v2.0.13_macos_x86_64.dmg` (Intel). If macOS says “The developer cannot be verified” at the first start, section 20.3 of the user manual helps.

**Full Changelog**: https://github.com/strongt1me/PS5-Dump-Image-Converter/compare/v2.0.12...v2.0.13

<details>
<summary>Deutsch (German)</summary>

## Geändert

- „Weboberfläche öffnen“ sagt bei ps5upload und Disk Space Analyzer dazu, welcher Schalter auf der PS5 an sein muss, damit die Seite am PC erscheint.

## Aktualisiert

- BFpilot 0.5.1 → 0.5.2 (installiert Pakete direkt aus dem Netzwerk und von NTFS-Laufwerken, startet auf Firmware 14.23 bis 14.42). Seine Seite öffnet sich nur noch über die IP-Adresse oder einen kurzen Namen, nicht über Namen wie `ps5.fritz.box`.
- PS5 Cooling & System Center 2.17.5 → 2.17.6 (erkennt unvollständige PS4-Pakete vor der Installation, beim Kopieren von einem FTP-Server fehlen keine Ordner mehr ohne Meldung).
- ps5upload 14.0.8 → 14.0.10 (der Befehl „LED wieder an“ ist weg, weil er bei manchen Konsolen den Signalton abschaltet), PrefBar 0.4.1 → 0.4.2 (Firmware 14.00 bis 14.40 als Versuch), zftpd 1.8.0 → 1.8.1 (für die PS5 unverändert).
- ftpsrv 1.16.1 → 1.16.2 (Firmware 14.40 und 14.42, auch beim Entschlüsseln geschützter Dateien).
- kstuff-ng 1.05 → 1.06, jetzt zwei Dateien: `kstuff-ng_v1.06.elf` für Firmware bis 13.60 und `kstuff-ng_v1.06_14xx.elf` nur für Firmware 14.00 bis 14.42. Beide sind an Konsolen getestet. Keine prüft selbst, ob sie zur Firmware passt.

## Behoben

- Y2JB Updater: „Fassungen laden“ endete nach einer Prüfung im Fenster „Updates“ bis zu einer Stunde lang mit „Netzfehler (429)“. Ist GitHubs Grenze von 60 Anfragen je Stunde erreicht, liest das Programm die Liste jetzt von der GitHub-Webseite, die nicht mitzählt.
- „Konsole & Payloads“: „Ausgewähltes starten“ meldete bei ShadowMount+, es liege keine Datei im Ordner „helloworld“, obwohl sie beiliegt. Jetzt sendet der Knopf sie. Läuft ShadowMount+ schon, sendet er nichts und sagt es.
- Schloss sich ein Fenster kurz nach dem Öffnen (etwa der Hinweis der Knöpfe 4 bis 8 in KONSOLE), konnte danach gelegentlich eine Fehlermeldung im Protokoll stehen.
- „Konsole & Payloads“: Jede Abfrage des laufenden GDB-Servers (gdbsrv) ließ auf der PS5 eine Endlosschleife zurück. Nach mehreren Abfragen hing die Oberfläche der PS5 und startete neu.
- „Konsole & Payloads“: Webserver, ps-patch-system, PS4Mount, PatchDL, Disk Space Analyzer und PS5 Cleanup brauchen beim ersten Start bis zu 20 Sekunden. Das Programm wartet jetzt lange genug, statt eine Warnung zu melden.
- „Konsole & Payloads“: Belegte ein anderes Programm wie PS5-Tools den Port 8090, galt Home Hider als laufend. Beim Starten nennt die Meldung jetzt auch nicht mehr fälschlich zftpd.

## Downloads

- **Windows:** `PS5_Dump_Image_Converter_v2.0.13.exe` (benötigt Administratorrechte beim Start).
- **Linux (x86-64):** `PS5_Dump_Image_Converter_v2.0.13_linux_x86_64` – nach dem Download mit `chmod +x` ausführbar machen.
- **macOS:** `PS5_Dump_Image_Converter_v2.0.13_macos_arm64.dmg` (Apple Silicon) und `PS5_Dump_Image_Converter_v2.0.13_macos_x86_64.dmg` (Intel). Meldet macOS beim ersten Start „Der Entwickler kann nicht überprüft werden“, hilft Abschnitt 20.3 im Benutzerhandbuch.

**Vollständiges Changelog**: https://github.com/strongt1me/PS5-Dump-Image-Converter/compare/v2.0.12...v2.0.13

</details>
