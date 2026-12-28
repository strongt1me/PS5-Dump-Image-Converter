## New

- The log says in the program's language whether a package keeps the game's own PlayGo layout and, if not, why.
- The diagnostics window points out that its report names folders of this computer including the user name, and the PS5's address. Check it before passing it on.
- If an edit of an image or package with Dump Forge was interrupted, the program asks right after START whether Dump Forge should restore the file. After “No” the run ends as cancelled, and an older result in the target stays.
- The batch conversion asks this question before the run, once per file. After “No” it skips the file and builds the others; it does not ask for images that are already in the target format.
- Command line: with `--wiederherstellen` Dump Forge restores such an image before the run. Without the switch the program refuses it with the reason and changes nothing; an older result in the target stays.
- Nothing is restored while another program is using the image or it is still changing, for example because Dump Forge is still working on it. The message names that program where it can be determined.
- While Dump Forge restores, a small window with CANCEL is shown. As long as it is open, no second start begins (Ctrl+B) and the program does not quit (Ctrl+Q, closing); the window comes to the front instead.

## Changed

- Dump Forge's messages appear in the program's language, including the reasons: log lines, verification steps, errors, notes on a source and refusals. Only wordings the program does not know yet stay in English.
- One part of a split archive (`game.7z.001`, `game.zip.001`) is refused as a source in every task with the reason: extract it with 7-Zip first, then choose the game folder or image from it. Before, task 6 gave no reason.
- Task 5: if a folder holds nothing but archives, the message says why. The task takes archives only when they are chosen as the source themselves.
- All designs are easier to read: text stands out from its background by at least 4.5:1 (before: 2:1), also in the views for colour vision deficiency.
- Achromatopsia view in the designs “Futuristic” and “Calm Graphite”: “Cancel” and the other red buttons are now grey with white text instead of white. Only this way do success and warning texts both stay easy to read.
- The space check is more accurate: archives by their unpacked size, and no working copies that do not exist. The program refuses a target inside the game folder before the start.
- Security: the program starts Windows commands and Python only by their fixed path, never a file of the same name next to the EXE. Orbit Play starts without admin rights.
- Spanish, Italian and French: 95 interface texts proofread and corrected.

## Updated

- Dump Forge 0.7.2 → 0.7.3, on the computer and on the PS5. Packages (`.pkg`) now keep the game's own PlayGo layout if the dump still contains its three PlayGo tables. According to Dump Forge, this fixes the black screen in “Uncharted: Legacy of Thieves”.
- Dump Forge now signs the unsigned programs of a PS4 game while building. The PS4 package no longer has to be written a second time for this. The program still checks the finished package.
- Kraken Mount 0.6.3 → 0.6.4: recognises PS4 games without a `CUSA` id too, “Cancel” also works on waiting installs, it no longer gets stuck when the PS5 installer does not answer, and copes with rest mode.
- LibProsperoPkg 2.6.0 → 3.0.0, the tool behind “Read PS4 & PS5 PKG”. The display stays the same. Your own `LibProsperoPkg.dll` in the `libs` folder must now be version 3.0.0, otherwise the program uses the bundled one.
- kstuff-ng-p2k 1.05.2 → 1.06.2: one file for firmware 1.00 to 14.42, it picks the matching mode itself.
- ps5debug-NG 1.3.4 → 1.3.5 (according to the author no more console reboots with purchased PS5 games on firmware 14.42), Prospero Manager 1.2.1 → 1.2.2 and CheatRunner 0.18.1 → 0.18.2 (both now up to firmware 14.42).
- garlic-savemgr 2.0.8 → 2.0.12: backups to GarlicSaves, search for community saves, interface in 16 languages. garlic-worker 1.7.13 → 1.7.15.
- ps5upload 14.0.10 → 14.0.14: transfers continue after connection trouble, an interrupted dump to a drive on the PS5 is resumed.
- NeoEnabler 0.8.0 → 0.8.1 (firmware 14.42; according to the author it needs its own ps-patch-system there, which is not included).

## Fixed

- PKG / FPKG: START could convert the previous package although the source field already showed another one (typed in, not read yet or unreadable). Now only what is in the field is started.
- “Delete the source after success” no longer deletes an archive that holds more games or files that were not converted. The source also stays if the program itself warns that the package will not run like this.
- Umlauts and Japanese characters in file names now arrive correctly in `.ffpkg` images and when unpacking PS5 packages. Before, the names were garbled despite a success message. If the target format cannot hold them, the program says so before the start.
- Autoloader: a newly typed PS5 address applies at once. Before, “Fetch”, “Write” and “Delete” could still reach the previous console or work from its file list. The questions before “Delete” and “Restore” now name the console.
- If a transfer from the PS5 ends too early, the shortened file no longer counts as complete and replaces no good backup (library, autoloader). The Y2JB updater no longer leaves half a file behind either.
- “Shut down after success” and the restart after changing display or design no longer cut off running work (PKG / FPKG, asset pack, PS4 unpacker, archives, recording).
- After a visit to the AMPR EMU Manager, START in CONVERT started the wrong task, and a source chosen in the library with “Convert” could disappear from the field.
- PS4 games: the program offers neither PlayGo nor Sony's PlayGo table, which do not exist there. The option to leave out the backport libraries no longer makes building a PS4 package fail.
- Fake signing missed a second start file in the game folder, for example in “Uncharted: Legacy of Thieves”.
- The template for the output name also works if the source is an image. For the target `.pkg`, title ID and version stay in the name even with long titles.
- Settings: archive passwords and output names pasted with the right mouse button are saved.
- Buttons 4 to 8 in CONSOLE: if a running service once does not answer at once, the program no longer sends the payload a second time.
- “Install app directly”: fields changed after “Check” apply. Before, the old address was installed.
- Library: “Refresh” reads a replaced image again, and a PS4 package that was locked at the first reading is no longer missing for good.
- Library: a game that is being processed can no longer be renamed or moved, not even with “Undo”. The program refuses to move a game into the folder of another game.
- Library with PS5: “Close game” reports success only once the game is closed. With two copies of a game only the running one shows “running”, and after cancelling the search no “Connecting …” stays behind.
- Command line: `--temp` also applies to unpacking an archive. `--ampr-action ampr_assetpack` also puts in the AMPR library that reads the asset pack; before, it was missing despite the success message.
- Task 8 recognises an `.ffpkg` that is cut off at the end.
- “Cancel” also works while a finished package or image is being copied to the target (PKG / FPKG, tasks 1 to 6), and the display keeps moving. Before, the copy ran to the end first.
- When unpacking an `.ffpkg` with umlauts or Japanese characters in the file names, the files keep the date from the image. Before, they carried the time of unpacking.
- “Delete source after success” deletes every part of a multi-part RAR archive; before, the other parts were left behind. A later part chosen as the source is refused with a pointer to the first part.
- If the old PS4 unpacker is still running, the program asks before it quits instead of cancelling it without a question.
- Many error messages were German in every language (downloads, archives, “Install app directly”, signing, pre-check). They now appear in the chosen language.
- CONSOLE in a small window: button 13 was not or only half visible. After changing the design or the colour vision setting, the open page stays highlighted.
- Linux and macOS: the program could hang after closing a tool window. On the Mac, the right mouse button now opens the menu of the main window.
- Log lines that contradicted each other (DLC, PlayGo, asset pack check) are now right. Handbook, FAQ and guides are corrected in all languages in about 20 places.
- If a game folder holds links (junctions) or other entries that cannot be converted, the message shown when the source is read now lists those entries too. Before, it ended after the colon.

## Downloads

- **Windows:** `PS5_Dump_Image_Converter_v2.0.14.exe` (needs administrator rights at startup).
- **Linux (x86-64):** `PS5_Dump_Image_Converter_v2.0.14_linux_x86_64` – make it executable with `chmod +x` after downloading.
- **macOS:** `PS5_Dump_Image_Converter_v2.0.14_macos_arm64.dmg` (Apple Silicon) and `PS5_Dump_Image_Converter_v2.0.14_macos_x86_64.dmg` (Intel). If macOS says “The developer cannot be verified” at the first start, section 20.3 of the user manual helps.

**Full Changelog**: https://github.com/strongt1me/PS5-Dump-Image-Converter/compare/v2.0.13...v2.0.14

<details>
<summary>Deutsch (German)</summary>

## Neu

- Das Protokoll sagt in der Sprache des Programms, ob ein Paket die PlayGo-Aufteilung des Spiels behält, und wenn nicht, warum.
- Die Diagnose weist darauf hin, dass ihr Bericht Ordner dieses Rechners samt Benutzername und die Adresse der PS5 nennt. Vor dem Weitergeben durchsehen.
- Wurde das Ändern eines Abbilds oder Pakets mit Dump Forge unterbrochen, fragt das Programm gleich nach STARTEN, ob Dump Forge die Datei wiederherstellen soll. Nach „Nein“ endet der Lauf als Abbruch, und ein älteres Ergebnis im Ziel bleibt liegen.
- Die Sammelkonvertierung stellt diese Frage vor dem Lauf, je Datei einmal. Nach „Nein“ überspringt sie die Datei und baut die übrigen; für Abbilder, die schon im Zielformat vorliegen, fragt sie nicht.
- Kommandozeile: Mit `--wiederherstellen` stellt Dump Forge ein solches Abbild vor dem Lauf wieder her. Ohne den Schalter lehnt das Programm es mit Grund ab und ändert nichts; ein älteres Ergebnis im Ziel bleibt liegen.
- Wiederhergestellt wird nicht, solange ein anderes Programm das Abbild verwendet oder es sich noch ändert, etwa weil Dump Forge noch daran arbeitet. Die Meldung nennt das Programm, soweit es sich feststellen lässt.
- Während Dump Forge wiederherstellt, steht ein kleines Fenster mit ABBRECHEN. Solange es offen ist, beginnt kein zweiter Start (Strg+B) und endet das Programm nicht (Strg+Q, Schließen); das Fenster kommt dann nach vorn.

## Geändert

- Die Meldungen von Dump Forge erscheinen samt Gründen in der Sprache des Programms: Protokollzeilen, Prüfschritte, Fehler, Hinweise zur Quelle und Absagen. Englisch bleibt nur, was es noch nicht kennt.
- Ein Teil eines geteilten Archivs (`spiel.7z.001`, `spiel.zip.001`) wird als Quelle in jeder Aufgabe mit dem Grund abgelehnt: zuerst mit 7-Zip entpacken, dann Spielordner oder Abbild daraus wählen. Vorher fehlte der Grund in Aufgabe 6.
- Aufgabe 5: Liegen in einem Ordner nur Archive, nennt die Meldung den Grund. Archive nimmt die Aufgabe nur, wenn sie selbst als Quelle gewählt sind.
- Alle Designs sind besser lesbar: Schrift hebt sich von ihrer Fläche mindestens im Verhältnis 4,5:1 ab (bisher 2:1), auch in den Ansichten für Farbschwäche.
- Ansicht für Achromatopsie in den Designs „Futuristisch“ und „Ruhig Graphit“: „Abbrechen“ und die anderen roten Knöpfe sind dort jetzt grau mit weißer Schrift statt weiß. Nur so bleiben Erfolgs- und Warntexte beide gut lesbar.
- Die Platzprüfung rechnet genauer: Archive nach ihrer entpackten Größe und keine Arbeitskopien mehr, die es gar nicht gibt. Ein Ziel im Ordner des Spiels lehnt das Programm vor dem Start ab.
- Sicherheit: Windows-Befehle und Python startet das Programm nur noch über ihren festen Pfad, nie eine gleichnamige Datei neben der EXE. Orbit Play startet ohne Adminrechte.
- Spanisch, Italienisch und Französisch: 95 Texte der Oberfläche sprachlich berichtigt.

## Aktualisiert

- Dump Forge 0.7.2 → 0.7.3, am Rechner und auf der PS5. Pakete (`.pkg`) behalten jetzt die PlayGo-Aufteilung des Spiels, wenn der Dump dessen PlayGo-Tabellen enthält. Laut Dump Forge behebt das den schwarzen Bildschirm in „Uncharted: Legacy of Thieves“.
- Unsignierte Programme eines PS4-Spiels signiert jetzt Dump Forge beim Bau. Das PS4-Paket muss dafür nicht mehr ein zweites Mal geschrieben werden. Das Programm prüft das fertige Paket weiterhin.
- Kraken Mount 0.6.3 → 0.6.4: erkennt PS4-Spiele auch ohne `CUSA`-Kennung, „Abbrechen“ wirkt auch bei wartenden Installationen, es bleibt nicht mehr hängen, wenn der Installer der PS5 nicht antwortet, und kommt mit dem Ruhemodus zurecht.
- LibProsperoPkg 2.6.0 → 3.0.0, das Werkzeug hinter „PS4 & PS5 PKG lesen“. Die Anzeige bleibt gleich. Eine eigene `LibProsperoPkg.dll` im Ordner `libs` muss jetzt die Fassung 3.0.0 haben, sonst nimmt das Programm die mitgelieferte.
- kstuff-ng-p2k 1.05.2 → 1.06.2: eine Datei für Firmware 1.00 bis 14.42, sie wählt die passende Betriebsart selbst.
- ps5debug-NG 1.3.4 → 1.3.5 (laut Autor kein Neustart der Konsole mehr bei gekauften PS5-Spielen auf Firmware 14.42), Prospero Manager 1.2.1 → 1.2.2 und CheatRunner 0.18.1 → 0.18.2 (beide jetzt bis Firmware 14.42).
- garlic-savemgr 2.0.8 → 2.0.12: Sicherungen zu GarlicSaves, Spielstände der Gemeinschaft suchen, Oberfläche in 16 Sprachen. garlic-worker 1.7.13 → 1.7.15.
- ps5upload 14.0.10 → 14.0.14: Übertragungen laufen nach Verbindungsabbrüchen weiter, ein abgebrochener Dump auf ein Laufwerk der PS5 wird fortgesetzt.
- NeoEnabler 0.8.0 → 0.8.1 (Firmware 14.42; dort braucht er laut Autor ein eigenes ps-patch-system, das nicht beiliegt).

## Behoben

- PKG / FPKG: STARTEN konnte das vorige Paket umwandeln, obwohl im Quellfeld schon ein anderes stand (eingetippt, noch nicht gelesen oder nicht lesbar). Jetzt startet nur, was im Feld steht.
- „Quelle nach Erfolg löschen“ löscht ein Archiv nicht mehr, wenn darin weitere Spiele oder Dateien liegen, die nicht umgewandelt wurden. Die Quelle bleibt auch, wenn das Programm selbst warnt, dass das Paket so nicht läuft.
- Umlaute und japanische Zeichen in Dateinamen kommen in `.ffpkg`-Abbildern und beim Entpacken von PS5-Paketen richtig an. Vorher waren die Namen verstümmelt, trotz Erfolgsmeldung. Geht das Zielformat damit nicht, sagt es das Programm vor dem Start.
- Autoloader: Eine neu eingetippte PS5-Adresse gilt sofort. Vorher konnten „Holen“, „Schreiben“ und „Löschen“ noch die vorige Konsole treffen oder nach deren Dateiliste arbeiten. Die Fragen vor „Löschen“ und „Zurückspielen“ nennen jetzt die Konsole.
- Endet eine Übertragung von der PS5 zu früh, gilt die gekürzte Datei nicht mehr als fertig und ersetzt keine gute Sicherung (Bibliothek, Autoloader). Auch der Y2JB Updater lässt keine halbe Datei mehr liegen.
- „Herunterfahren nach Erfolg“ und der Neustart nach einem Wechsel von Anzeige oder Design brechen keine laufende Arbeit mehr ab (PKG / FPKG, Asset-Pack, PS4-Entpacker, Archive, Mitschnitt).
- Nach einem Besuch im AMPR EMU Manager startete STARTEN in UMWANDELN die falsche Aufgabe, und eine in der Bibliothek mit „Konvertieren“ gewählte Quelle konnte aus dem Feld verschwinden.
- PS4-Spiele: Das Programm bietet weder PlayGo noch Sonys PlayGo-Tabelle an, die es dort nicht gibt. Die Option „Backport-Bibliotheken weglassen“ lässt den Bau eines PS4-Pakets nicht mehr scheitern.
- Das Fake-Signieren übersah eine zweite Startdatei im Spielordner, zum Beispiel in „Uncharted: Legacy of Thieves“.
- Die Vorlage für den Ausgabenamen wirkt auch, wenn die Quelle ein Abbild ist. Beim Ziel `.pkg` bleiben Title-ID und Version auch bei langen Titeln im Namen.
- Einstellungen: Mit der rechten Maustaste eingefügte Archiv-Passwörter und Ausgabenamen werden gespeichert.
- Knöpfe 4 bis 8 in KONSOLE: Antwortet ein laufender Dienst einmal nicht sofort, sendet das Programm das Payload nicht mehr ein zweites Mal.
- „App direkt installieren“: Nach „Prüfen“ geänderte Felder gelten. Vorher wurde die alte Adresse installiert.
- Bibliothek: „Aktualisieren“ liest ein ersetztes Abbild neu ein, und ein PS4-Paket, das beim ersten Einlesen gesperrt war, fehlt nicht mehr auf Dauer.
- Bibliothek: Ein Spiel, das gerade verarbeitet wird, lässt sich nicht mehr umbenennen oder verschieben, auch nicht über „Rückgängig“. Das Verschieben in den Ordner eines anderen Spiels lehnt das Programm ab.
- Bibliothek mit PS5: „Spiel beenden“ meldet Erfolg erst, wenn das Spiel zu ist. Bei zwei Kopien eines Spiels zeigt nur die laufende „läuft“, und nach „Abbrechen“ der Suche bleibt kein „Verbinde …“ stehen.
- Kommandozeile: `--temp` gilt auch für das Entpacken eines Archivs. `--ampr-action ampr_assetpack` setzt die AMPR-Bibliothek mit ein, die das Asset-Pack liest; vorher fehlte sie trotz Erfolgsmeldung.
- Aufgabe 8 erkennt eine am Ende abgeschnittene `.ffpkg`.
- „Abbrechen“ wirkt auch, während ein fertiges Paket oder Abbild ins Ziel kopiert wird (PKG / FPKG, Aufgaben 1 bis 6), und die Anzeige läuft dabei mit. Vorher lief die Kopie erst zu Ende.
- Beim Entpacken einer `.ffpkg` mit Umlauten oder japanischen Zeichen in den Dateinamen behalten die Dateien das Datum aus dem Abbild. Vorher trugen sie die Uhrzeit des Entpackens.
- „Quelle nach Erfolg löschen“ löscht bei einem mehrteiligen RAR-Archiv alle Teile; vorher blieben die übrigen liegen. Ein späterer Teil als Quelle wird mit Hinweis auf den ersten Teil abgelehnt.
- Läuft der alte PS4-Entpacker noch, fragt das Programm beim Beenden nach, statt ihn ohne Rückfrage abzubrechen.
- Viele Fehlermeldungen standen in jeder Sprache auf Deutsch (Downloads, Archive, „App direkt installieren“, Signieren, Vorabprüfung). Jetzt erscheinen sie in der gewählten Sprache.
- KONSOLE im kleinen Fenster: Knopf 13 war nicht oder nur halb zu sehen. Nach einem Wechsel von Design oder Farbschwäche bleibt die offene Seite hervorgehoben.
- Linux und macOS: Nach dem Schließen eines Werkzeugfensters konnte das Programm hängen bleiben. Auf dem Mac öffnet die rechte Maustaste jetzt das Menü des Hauptfensters.
- Zeilen im Protokoll, die sich widersprachen (DLC, PlayGo, Prüfung des Asset-Packs), stimmen jetzt. Handbuch, FAQ und Anleitungen sind in allen Sprachen an rund 20 Stellen berichtigt.
- Enthält ein Spielordner Verknüpfungen (Junctions) oder andere Einträge, die sich nicht umwandeln lassen, nennt die Meldung beim Lesen der Quelle jetzt auch diese Einträge. Vorher endete sie nach dem Doppelpunkt.

## Downloads

- **Windows:** `PS5_Dump_Image_Converter_v2.0.14.exe` (benötigt Administratorrechte beim Start).
- **Linux (x86-64):** `PS5_Dump_Image_Converter_v2.0.14_linux_x86_64` – nach dem Download mit `chmod +x` ausführbar machen.
- **macOS:** `PS5_Dump_Image_Converter_v2.0.14_macos_arm64.dmg` (Apple Silicon) und `PS5_Dump_Image_Converter_v2.0.14_macos_x86_64.dmg` (Intel). Meldet macOS beim ersten Start „Der Entwickler kann nicht überprüft werden“, hilft Abschnitt 20.3 im Benutzerhandbuch.

**Vollständiges Changelog**: https://github.com/strongt1me/PS5-Dump-Image-Converter/compare/v2.0.13...v2.0.14

</details>
