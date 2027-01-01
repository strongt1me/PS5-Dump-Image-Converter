## New

- When opened, the “WebKit Autoloader” page checks itsPLK for the latest version, downloads its installer, verifies it (SHA-256) and preselects it. Before, it only showed what was bundled. An older version that you choose yourself stays selected.
- PS5 packages with their own passcode also work in Tasks 5 and 6. Enter it on the “PKG / FPKG” page: choose a source, right-click in the log → Options → Output & defaults → Debug passcode. If it is missing, the message says exactly that.
- If you change the source, target, target format or a check mark during a run, the log says that it only applies from the next START on.
- If empty folders of the game are missing from a `.ffpfs`, the log names them. The refusal for non-ASCII file names says which target formats work.

## Changed

- Faster: searching a large library no longer stutters while typing, the settings, a change of design and the diagnostic report are quicker, and with slow drives the window no longer freezes as long when a source is chosen.
- The German interface now uses the informal “du” throughout. Corrected texts: “AMPR EMU” instead of “APR-EMU”, accents while packing with zstd, “1 file” instead of “1 file(s)”. The “Updates” window and the MkPFS check show everything in the program's language.

## Updated

- WebKit Autoloader 0.9.0 → 0.9.1: according to the author ELF files load faster, with ps5-elfldr 0.28.1 and Payload Manager 0.6.7.
- Kraken Mount 0.6.4 → 0.6.5: installed games can be hidden, the “Files” tab shows them if you want, and it now rests completely in rest mode.
- kstuff-ng-p2k 1.06.2 → 1.06.5: faster start on firmware 11.60 to 14.42, missing licenses of add-ons are restored, and according to the author games such as “Silent Hill f” no longer crash with their add-ons.
- NeoEnabler 0.8.1 → 0.9.1: data for 63 firmware versions from 1.00 to 13.60, untested ones count as experimental. Note: on 13.20 and 13.60 it turns GPU Boost and CPU Boost on. Restart the console before switching.
- PS5 Cleanup 1.9 → 2.0: firmware 14.00 to 14.42 (with kstuff there), tiles instead of a long list, pictures and videos can be selected one by one.
- ps5upload 14.0.14 → 14.0.23: cheats no longer stop with “module … is not loaded”, large transfers get through even on a bad connection, and it no longer writes to the drive before rest mode.
- PatchDL 0.3.19 → 0.3.20: updates up to 512 GiB. zftpd 1.8.1 → 1.9.0: install packages from the web interface. Web File Manager 1.18 → 1.19: control with the DualSense, large folders are faster.
- garlic-savemgr 2.0.12 → 2.0.21 (several PS5 saves at once, search, plugins), PS5 Disk Space Analyzer 1.6.2 → 1.7.0 (firmware 14.00 to 14.42), PS4Mount 0.8.0 → 0.8.1 (games without a `CUSA` id too), Linux Flasher 2.1.2 → 2.2.0.
- PS5 Cooling & System Center 2.17.6 → 2.17.8, Payload Manager 0.6.6 → 0.6.7, PKG Manager 1.5.1 → 1.5.2 and Unified Autoloader 0.1.8 → 0.1.9.

## Fixed

- A WebKit Autoloader version fetched with “Updates” appears in the list right away, not only after restarting the program.
- Batch conversion: choosing the next games right after START could change the list of the running job, even with “Delete source after success”. Now the selection made at the start applies, and waiting games stay protected from being moved or renamed.
- An unreadable subfolder was missing from `.ffpfs` images (and from `.ffpfsc` with the PFS layout) while the job still reported success. Now it ends and names the folder. The same goes for the AMPR EMU index and for BACKPORT.
- Games with a `.pak` file of their own in the game folder counted as “asset pack already built in”. AMPR EMU then ended up in the result without its index, and asset packs were not built.
- Ctrl+B and Esc only work where START and CANCEL are visible. Before, Esc in the CONSOLE view cancelled the running conversion, and Ctrl+B started one from search fields, tool windows and open questions.
- Tasks, BACKPORT, AMPR index, asset packs and the library no longer work on the same game folder at the same time. The program says that it is in use.
- “Shut down after success” also waits for a second program window that is still working.
- If you choose the next game while an archive is being extracted or while “Edit image” is running, your choice stays. Before, it was overwritten without a word.
- Settings: “Saved” only appears when it is true. If the settings file could not be written, the change used to be lost silently; now the reason is shown.
- AMPR EMU Manager: “Remove” and “Restore original” also cover the `fakelib2` folder. If a file stays because it is in use, that no longer counts as success, and the log names it.
- BACKPORT while creating an image now also uses the firmware folder from the settings file, as the log already claimed. If a file cannot be read or copied, its name and the reason are shown.
- If the disk is full or the drive is gone, the error message says exactly that. Before, it partly pointed to other causes or the job was just called “cancelled”. If Dump Forge is ended from outside, that is shown too.
- Windows silently renamed files whose names end in a dot or a space while extracting. The program now refuses such images beforehand; for a package it warns and keeps the source.
- An image that the check at the end rejects is now called `….unfertig` (unfinished). Before, batch conversion and the command line left it under its normal name like a finished result.
- Task 5 on the command line ends with exit code 5 if sources were left out because their result would have the same name as another one. Before, it reported success.
- After handing over from the “PKG / FPKG” page, CONVERT shows your own entries again. Before, the source, target and format of the handover stayed there.
- “Updates” can be cancelled at once, even if a server does not answer. Before, that took up to 20 seconds.
- App Install checks the size after uploading. A file that was only half saved no longer counts as installed.
- Security: the previous PS4 extractor no longer writes outside the target folder, even if a package asks for it through its file names. The preview of a `.ffpfsc` no longer uses any amount of memory because of forged values.
- Two program windows no longer overwrite each other's settings, log lines or library covers and titles. If the packing profile of a game cannot move along when it is renamed, the program says so.
- “Send result” scrolls when there are many results; before, the lower ones were out of sight but ticked. Four more windows close with Esc, and long folder paths are left-aligned everywhere.
- Small screen at 125 % (such as 1366×768): the library showed neither cards nor list, on the “PKG / FPKG” page START was below the edge, and its options lacked fields. Now everything can be reached; in the library, the button “Folders” opens the scan folders there.
- With a single very large file, the bar and the size keep moving. A target file that is still growing no longer shows “remaining: 0”.
- The command line now also checks in advance whether there is enough space for a game folder. If OSFMount does not answer, the run ends after 60 seconds with a message instead of waiting forever.
- Questions and selection windows get the keyboard: Esc closes them, and Enter or the space bar no longer trigger the button behind them. With many leftovers from earlier runs, “Keep” and “Remove” stay visible.

## Downloads

- **Windows:** `PS5_Dump_Image_Converter_v2.0.15.exe` (needs administrator rights at startup).
- **Linux (x86-64):** `PS5_Dump_Image_Converter_v2.0.15_linux_x86_64` – make it executable with `chmod +x` after downloading.
- **macOS:** `PS5_Dump_Image_Converter_v2.0.15_macos_arm64.dmg` (Apple Silicon) and `PS5_Dump_Image_Converter_v2.0.15_macos_x86_64.dmg` (Intel). If macOS says “The developer cannot be verified” at the first start, section 20.3 of the user manual helps.

**Full Changelog**: https://github.com/strongt1me/PS5-Dump-Image-Converter/compare/v2.0.14...v2.0.15

<details>
<summary>Deutsch (German)</summary>

## Neu

- Die Seite „WebKit Autoloader“ sieht beim Öffnen bei itsPLK nach der neuesten Fassung, lädt ihren Installer, prüft ihn (SHA-256) und wählt sie vor. Vorher zeigte sie nur, was mitgeliefert war. Eine ältere Fassung, die du selbst wählst, bleibt gewählt.
- PS5-Pakete mit eigenem Passcode gehen auch in den Aufgaben 5 und 6. Trage ihn auf der Seite „PKG / FPKG“ ein: Quelle wählen, Rechtsklick ins Protokoll → Optionen → Ausgabe & Vorgaben → Debug-Passcode. Fehlt er, sagt die Meldung genau das.
- Stellst du während eines Laufs Quelle, Ziel, Zielformat oder einen Haken um, sagt das Protokoll, dass es erst ab dem nächsten STARTEN gilt.
- Fehlen leere Ordner des Spiels in einer `.ffpfs`, nennt das Protokoll sie. Die Absage bei Umlauten im Dateinamen sagt, welche Zielformate gehen.

## Geändert

- Schneller: Die Suche in einer großen Bibliothek stockt beim Tippen nicht mehr, die Einstellungen, ein Designwechsel und der Diagnosebericht sind zügiger, und auf langsamen Laufwerken steht das Fenster beim Wählen der Quelle nicht mehr so lange.
- Das Programm sagt durchgehend „du“. Dazu berichtigte Texte: Kurzhilfe am Haken „PlayGo“, „AMPR EMU“ statt „APR-EMU“, Umlaute beim zstd-Packen und „1 Datei“ statt „1 Datei(en)“. Das Fenster „Updates“ und die MkPFS-Prüfung zeigen alles in der Sprache des Programms.

## Aktualisiert

- WebKit Autoloader 0.9.0 → 0.9.1: ELF-Dateien laden laut Autor schneller, mit ps5-elfldr 0.28.1 und Payload Manager 0.6.7.
- Kraken Mount 0.6.4 → 0.6.5: installierte Spiele lassen sich ausblenden, der Reiter „Files“ zeigt sie auf Wunsch, und im Ruhemodus ruht es jetzt ganz.
- kstuff-ng-p2k 1.06.2 → 1.06.5: schnellerer Start auf Firmware 11.60 bis 14.42, fehlende Lizenzen von Zusatzinhalten werden wiederhergestellt, und Spiele wie „Silent Hill f“ stürzen mit ihren Zusatzinhalten laut Autor nicht mehr ab.
- NeoEnabler 0.8.1 → 0.9.1: Daten für 63 Firmware-Fassungen von 1.00 bis 13.60, ungeprüfte gelten als experimentell. Achtung: Auf 13.20 und 13.60 schaltet er GPU Boost und CPU Boost ein. Starte die Konsole vor dem Wechsel neu.
- PS5 Cleanup 1.9 → 2.0: Firmware 14.00 bis 14.42 (dort mit kstuff), Kacheln statt langer Liste, Bilder und Videos einzeln wählbar.
- ps5upload 14.0.14 → 14.0.23: Cheats brechen nicht mehr mit „module … is not loaded“ ab, große Übertragungen kommen auch bei schlechter Verbindung an, und vor dem Ruhemodus schreibt es nicht mehr auf das Laufwerk.
- PatchDL 0.3.19 → 0.3.20: Updates bis 512 GiB. zftpd 1.8.1 → 1.9.0: Pakete aus der Weboberfläche installieren. Web File Manager 1.18 → 1.19: Bedienung mit dem DualSense, große Ordner schneller.
- garlic-savemgr 2.0.12 → 2.0.21 (mehrere PS5-Spielstände auf einmal, Suche, Erweiterungen), PS5 Disk Space Analyzer 1.6.2 → 1.7.0 (Firmware 14.00 bis 14.42), PS4Mount 0.8.0 → 0.8.1 (auch Spiele ohne `CUSA`-Kennung), Linux Flasher 2.1.2 → 2.2.0.
- PS5 Cooling & System Center 2.17.6 → 2.17.8, Payload Manager 0.6.6 → 0.6.7, PKG Manager 1.5.1 → 1.5.2 und Unified Autoloader 0.1.8 → 0.1.9.

## Behoben

- Eine über „Updates“ geholte Fassung des WebKit Autoloaders steht sofort in der Auswahl, nicht erst nach einem Neustart des Programms.
- Sammelkonvertierung: Wer gleich nach STARTEN die nächsten Spiele auswählte, konnte die Liste des laufenden Laufs ändern, auch mit „Quelle nach Erfolg löschen“. Jetzt gilt die Auswahl vom Start, und wartende Spiele lassen sich nicht verschieben oder umbenennen.
- Ein nicht lesbarer Unterordner fehlte in `.ffpfs`-Abbildern (und in `.ffpfsc` mit der Bauform PFS), und der Lauf meldete trotzdem Erfolg. Jetzt endet er mit dem Namen des Ordners. Ebenso beim Index von AMPR EMU und beim BACKPORT.
- Spiele mit einer eigenen `.pak`-Datei im Spielordner galten als „Asset-Pack schon eingebaut“. AMPR EMU kam dann ohne seinen Index ins Ergebnis, und Asset-Packs wurden nicht gebaut.
- Strg+B und Esc wirken nur noch dort, wo STARTEN und ABBRECHEN zu sehen sind. Vorher brach Esc in der Ansicht KONSOLE die laufende Umwandlung ab, und Strg+B startete eine aus Suchfeldern, Werkzeugfenstern und offenen Rückfragen.
- Aufgabe, BACKPORT, AMPR-Index, Asset-Packs und Bibliothek arbeiten nicht mehr gleichzeitig am selben Spielordner. Das Programm sagt, dass er gerade in Arbeit ist.
- „Herunterfahren nach Erfolg“ wartet auch auf ein zweites Programmfenster, das noch arbeitet.
- Wählst du während des Entpackens eines Archivs oder während „Abbild bearbeiten“ schon das nächste Spiel, bleibt deine Wahl stehen. Vorher wurde sie ohne ein Wort überschrieben.
- Einstellungen: „Gespeichert“ steht nur noch da, wenn es stimmt. Ließ sich die Einstellungsdatei nicht schreiben, ging die Änderung bisher still verloren; jetzt steht der Grund da.
- AMPR EMU Manager: „Entfernen“ und „Original wiederherstellen“ gelten auch für den Ordner `fakelib2`. Bleibt eine Datei liegen, weil sie gerade offen ist, ist das kein Erfolg mehr, und das Protokoll nennt sie.
- BACKPORT beim Erstellen nutzt jetzt auch den Firmware-Ordner aus der Einstellungsdatei, wie es das Protokoll schon sagte. Lässt sich eine Datei nicht lesen oder kopieren, stehen Name und Grund da.
- Ist die Platte voll oder das Laufwerk weg, nennt die Fehlermeldung genau das. Vorher verwies sie teils auf andere Ursachen oder der Lauf hieß nur „Abgebrochen“. Wird Dump Forge von außen beendet, steht das ebenfalls da.
- Dateinamen mit Punkt oder Leerzeichen am Ende benannte Windows beim Entpacken still um. Das Programm lehnt solche Abbilder jetzt vorher ab; bei einem Paket warnt es und lässt die Quelle liegen.
- Ein Abbild, das die Prüfung am Ende verwirft, heißt jetzt `….unfertig`. Vorher lag es in der Sammelkonvertierung und auf der Kommandozeile unter seinem normalen Namen da wie ein fertiges Ergebnis.
- Aufgabe 5 auf der Kommandozeile endet mit dem Rückgabewert 5, wenn Quellen ausgelassen wurden, weil ihr Ergebnis so hieße wie ein anderes. Vorher meldete sie Erfolg.
- Nach „Übergeben“ auf der Seite „PKG / FPKG“ stehen in UMWANDELN wieder deine eigenen Angaben. Vorher blieben Quelle, Ziel und Format der Übergabe stehen.
- „Updates“ lässt sich sofort abbrechen, auch wenn ein Server nicht antwortet. Vorher dauerte das bis zu 20 Sekunden.
- App Install prüft nach dem Hochladen die Größe. Eine nur halb gespeicherte Datei gilt nicht mehr als installiert.
- Sicherheit: Der bisherige PS4-Entpacker schreibt nichts mehr außerhalb des Zielordners, auch wenn ein Paket das über seine Dateinamen verlangt. Die Vorschau einer `.ffpfsc` belegt mit gefälschten Angaben nicht mehr beliebig viel Speicher.
- Zwei Programmfenster überschreiben sich weder Einstellungen noch Protokollzeilen noch Bilder und Titel der Bibliothek. Kann beim Umbenennen eines Spiels sein Packprofil nicht mit umziehen, sagt es das Programm.
- „Ergebnis senden“ hat bei vielen Ergebnissen eine Rollfläche; vorher waren die unteren nicht zu sehen, aber angehakt. Vier weitere Fenster schließen mit Esc, und lange Ordnerpfade stehen überall linksbündig.
- Kleiner Bildschirm mit 125 % (etwa 1366×768): In der Bibliothek fehlten Karten und Liste, auf der Seite „PKG / FPKG“ lag STARTEN unter dem Rand. Jetzt ist alles erreichbar; der Knopf „Ordner“ klappt in der Bibliothek die Scan-Ordner auf.
- Bei einer einzelnen sehr großen Datei laufen Balken und Größe weiter mit. Eine Zieldatei, die noch wächst, zeigt nicht mehr „Rest: 0“.
- Auch auf der Kommandozeile prüft das Programm bei einem Spielordner vorher, ob der Platz reicht. Antwortet OSFMount nicht, endet der Lauf nach 60 Sekunden mit einer Meldung, statt für immer zu warten.
- Rückfragen und Auswahlfenster bekommen die Tastatur: Esc schließt sie, und Enter oder die Leertaste lösen nicht mehr den Knopf dahinter aus. Bei vielen Resten früherer Läufe bleiben „Behalten“ und „Entfernen“ sichtbar.

## Downloads

- **Windows:** `PS5_Dump_Image_Converter_v2.0.15.exe` (benötigt Administratorrechte beim Start).
- **Linux (x86-64):** `PS5_Dump_Image_Converter_v2.0.15_linux_x86_64` – nach dem Download mit `chmod +x` ausführbar machen.
- **macOS:** `PS5_Dump_Image_Converter_v2.0.15_macos_arm64.dmg` (Apple Silicon) und `PS5_Dump_Image_Converter_v2.0.15_macos_x86_64.dmg` (Intel). Meldet macOS beim ersten Start „Der Entwickler kann nicht überprüft werden“, hilft Abschnitt 20.3 im Benutzerhandbuch.

**Vollständiges Changelog**: https://github.com/strongt1me/PS5-Dump-Image-Converter/compare/v2.0.14...v2.0.15

</details>
