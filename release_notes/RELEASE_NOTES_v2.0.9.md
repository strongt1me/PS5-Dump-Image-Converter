## New

- Checkbox “Connect to the PS5 at program start” on “Console & payloads”: without it the program looks for no PS5 by itself, loads no ELF loader and sends nothing – neither at start nor on button 1. Useful while a game is running on the console.

## Changed

- When connecting, the program always takes the newest ELF loader available – including a newer version fetched with “Updates”, no longer just the bundled one.
- If a game is running on the PS5 at program start, the program sends nothing by itself – neither ELF loader nor favorites. It is detected by its folder under `/mnt/sandbox`, which the FTP server shows (the PS5's search reply does not name it). The buttons of the page still send.
- The search for a newer version of the program now runs at every program start instead of at most once a day. A release published after the last search used to be reported only the next day – the button in the settings found it at once.
- When connecting, a previously saved PS5 address first gets only the ports typical of a PS5 and the others only once the PS5 answers there – so no web request goes to a network printer that now sits at the old address.
- A favorite that was sent to the PS5 at program start and whose port then stayed closed from the PC is not sent again by itself at the next start; “Send favorites” still sends it, and after a console restart it goes out by itself again.
- On exit the program unmounts several mounted `.ffpkg` at the same time, at most about 25 seconds in total; before, one after another, up to 35 seconds per drive when unmounting got stuck.

## Updated

- Dump Forge 0.6.4 → 0.7.0, the console ELF again with the newest AMPR EMU NG (0.5.4). Forge now also reads PS4 packages; the program keeps handling them with its own PS4 tools.
- AMPR EMU NG 0.5.3 → 0.5.4 (Ghost of Tsushima Director's Cut stayed on a black screen as an FPKG). Images the program builds with Dump Forge now get 0.5.4 instead of the 0.5.1 Forge ships – on the PC and in the console ELF alike; it is also the default for zstd.
- ps5upload 13.1.40 → 13.1.45 (changes in the apps on the computer and phone; the helper on the PS5 works the same).

## Fixed

- When run as administrator, the program could vanish without a message when a window was closed – a hard abort in the drag-and-drop hook. The hook now calls the interface only from the main window's timer.
- If the line stalled for 3 seconds while a service was being sent, the transfer was cut off and the loader received half a payload. Sending now allows 30 seconds per step.
- Before sending a favorite by itself, the program asks its port once more – for ftpsrv and klogsrv also the configured one. A running service is no longer sent twice.

## Downloads

- **Windows:** `PS5_Dump_Image_Converter_v2.0.9.exe` (needs administrator rights at startup).
- **Linux (x86-64):** `PS5_Dump_Image_Converter_v2.0.9_linux_x86_64` – make it executable with `chmod +x` after downloading.
- **macOS:** `PS5_Dump_Image_Converter_v2.0.9_macos_arm64.dmg` (Apple Silicon) and `PS5_Dump_Image_Converter_v2.0.9_macos_x86_64.dmg` (Intel). If macOS says “The developer cannot be verified” at the first start, section 20.3 of the user manual helps.

**Full Changelog**: https://github.com/strongt1me/PS5-Dump-Image-Converter/compare/v2.0.8...v2.0.9

<details>
<summary>Deutsch (German)</summary>

## Neu

- Haken „Beim Programmstart mit der PS5 verbinden“ auf „Konsole & Payloads“: Ohne ihn sucht das Programm von selbst keine PS5, lädt keinen ELF-Loader und sendet nichts – weder beim Start noch auf Knopf 1. Sinnvoll, wenn auf der Konsole gerade ein Spiel läuft.

## Geändert

- Beim Verbinden nimmt das Programm immer den neuesten vorhandenen ELF-Loader – auch eine über „Updates“ geholte neuere Fassung, nicht mehr nur die mitgelieferte.
- Läuft beim Programmstart ein Spiel auf der PS5, sendet das Programm nichts von selbst – weder ELF-Loader noch Favoriten. Erkannt wird es an seinem Ordner unter `/mnt/sandbox`, den der FTP-Server zeigt (die Suchantwort der PS5 nennt es nicht). Die Knöpfe der Seite senden weiter.
- Die Suche nach einer neueren Fassung des Programms läuft jetzt bei jedem Programmstart statt höchstens einmal am Tag. Eine Freigabe, die nach der letzten Suche erschien, meldete der Start sonst erst am nächsten Tag – der Knopf in den Einstellungen fand sie sofort.
- Eine früher gespeicherte Adresse der PS5 bekommt beim Verbinden zuerst nur die PS5-typischen Ports und die übrigen erst, wenn dort die PS5 antwortet – so geht keine Webanfrage mehr an einen Netzdrucker, der inzwischen unter der alten Adresse steht.
- Ein Favorit, der beim Programmstart an die PS5 ging und dessen Port danach vom PC aus zu blieb, geht beim nächsten Start nicht noch einmal von selbst hinaus; „Favoriten senden“ schickt ihn weiter, nach einem Neustart der Konsole geht er wieder von selbst.
- Beim Beenden hängt das Programm mehrere eingehängte `.ffpkg` gleichzeitig aus, zusammen höchstens etwa 25 Sekunden; bisher nacheinander, bis zu 35 Sekunden je Laufwerk, wenn das Aushängen hakte.

## Aktualisiert

- Dump Forge 0.6.4 → 0.7.0, die Konsolen-ELF wieder mit der neuesten AMPR EMU NG (0.5.4). Forge liest jetzt auch PS4-Pakete; das Programm führt sie weiter über seine eigenen PS4-Werkzeuge.
- AMPR EMU NG 0.5.3 → 0.5.4 (Ghost of Tsushima Director's Cut blieb als FPKG schwarz). Abbilder, die das Programm mit Dump Forge baut, bekommen jetzt die 0.5.4 statt der 0.5.1, die Forge mitbringt – am PC wie in der Konsolen-ELF; sie ist auch die Vorgabe für zstd.
- ps5upload 13.1.40 → 13.1.45 (Änderungen in den Apps am Rechner und Telefon; Helfer auf der PS5 mit derselben Bedienung).

## Behoben

- Mit Administratorrechten konnte das Programm beim Schließen eines Fensters ohne Meldung verschwinden – ein harter Abbruch in der Dateiablage per Ziehen. Die Ablage ruft die Oberfläche jetzt nur noch im Takt des Hauptfensters.
- Stockte die Leitung beim Senden eines Dienstes 3 Sekunden, brach der Versand ab und der Loader bekam ein halbes Payload. Gesendet wird jetzt mit 30 Sekunden Geduld je Schritt.
- Vor dem Senden eines Favoriten von selbst fragt das Programm dessen Port noch einmal, bei ftpsrv und klogsrv auch den eingestellten. Ein laufender Dienst geht so nicht doppelt hinaus.

## Downloads

- **Windows:** `PS5_Dump_Image_Converter_v2.0.9.exe` (benötigt Administratorrechte beim Start).
- **Linux (x86-64):** `PS5_Dump_Image_Converter_v2.0.9_linux_x86_64` – nach dem Download mit `chmod +x` ausführbar machen.
- **macOS:** `PS5_Dump_Image_Converter_v2.0.9_macos_arm64.dmg` (Apple Silicon) und `PS5_Dump_Image_Converter_v2.0.9_macos_x86_64.dmg` (Intel). Meldet macOS beim ersten Start „Der Entwickler kann nicht überprüft werden“, hilft Abschnitt 20.3 im Benutzerhandbuch.

**Vollständiges Changelog**: https://github.com/strongt1me/PS5-Dump-Image-Converter/compare/v2.0.8...v2.0.9

</details>
