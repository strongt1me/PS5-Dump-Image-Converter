## New

- Library, source “PS5”: copy, move, convert, delete, mount, unmount and “Close game” directly on the console, carried out by the PS5 Cooling & System Center (the app has to be running there; version 2.17.0 is bundled).
- Before copying, moving, converting and deleting, the program shows the possible targets or what would be deleted; nothing is deleted before you press “Delete”. What is not possible is disabled and gives the reason.
- “Convert” can also turn an image on the console into a dump folder; the image itself stays in place.
- If the settings cannot be saved, the log says so once. “Merge PKG” warns when the `_sc` part is missing.
- KLOG now also explains the error `0x80B21104` (`CE-107872-5`): the target drive has too little free space for the package. The FAQ lists it too, with the space needed.
- Task 5 now writes the check report for each game like task 6, also with the target `.pkg`.
- kstuff-ng-p2k 1.05.2 by Pharaoh2k is included and kept up to date via “Updates”.

## Changed

- The library now looks like the “Games” area of the PS5 Cooling & System Center: dark blue cards with cover, tags and the same buttons, plus search, sorting and a choice between tiles and list.
- The required firmware is now a tag on the library card – yellow if it is higher than the console's firmware; for a game with a backport the tag shows the firmware it was lowered to.
- Library, source “This PC”: “AMPR & APR-EMU …” opens the AMPR EMU Manager for an image; for a game folder the button reads “LZ4/zstd asset packs …” and opens the asset pack window with the folder already entered.
- The BFpilot page starts in English, no longer in the browser's language. To change it: “Settings → Language”. Packages, payloads, storage and fan are turned on under “Settings → Features”.

## Updated

- Dump Forge 0.7.0 → 0.7.2, on the PC and on the PS5. PS4 packages you build from a game folder or image are now compressed (1.9 instead of 6.5 GB for one game).
- Dump Forge blanks broken add-on fields that some PS4 games carry; according to Dump Forge, a package with them could power the console off after installation. **So rebuild PS4 packages made with older versions** instead of installing them.
- Kraken Mount 0.5.1 → 0.6.2 (closing a running homebrew no longer powers the console off; according to its author also for firmware up to 14.42).
- PS5 Cooling & System Center 2.14.0 → 2.17.0, ps5upload 13.1.45 → 13.1.57 and PS5 Cleanup 1.8 → 1.9 (backup and restore, trophies of single PS4 games, four new languages).
- Linux Flasher 1.6.5 → 2.0.0, PoorDS4 0.2.0 → 0.3.0, garlic-savemgr 2.0.6 → 2.0.8, garlic-worker (as of 2026-12-23; the server rejects the build of 2026-12-18 as outdated) and WelcomeHubActivator 1.2.0 → 1.3.0.
- BFpilot 0.5.0 → 0.5.1. It is now the author's unmodified release: German, French and Italian are included, and Arabic is new. It also adds FTP and WebDAV shares, NTFS drives (read-only) and resuming of interrupted transfers.
- ShadowMount+ 1.7beta12 → 1.7beta14a (firmware 14.00 to 14.42; install all packages of a folder in one go; a `fakelib` in the backport folder and one in the game are merged, and for the same file name the backport folder counts).
- ftpsrv 1.16 → 1.16.1 (firmware 14.00 to 14.23, transfers reworked) and Web File Manager 1.17 → 1.18 (firmware up to 14.42, more reliable download as TAR, errors with special characters in file names fixed).

## Fixed

- A second launch file in the game's main folder (such as `tllr-boot.bin` in Uncharted: Legacy of Thieves) went into the packs when packing for AMPR EMU, although the PS5 reads it from storage itself. It now always stays loose, even with your own pack rules.
- The list of PS5 updates also showed add-ons (DLC) as updates of the game, for Final Fantasy VII Remake eleven of twelve entries. Now it lists only the updates of the game itself.
- Task 8 called a complete image “truncated” when another tool had left out the zeros at the end of the file. If data is really missing, it still says so.
- For very large PS5 packages (around 400 GB) the SDK of the programs stayed unknown because their description was above the previous read limit.
- “Edit image” could damage an image – an `.exfat` after a failed “Apply”, an `.ffpkg` or `.ffpfs` if a virus scanner held on to the backup file. The program now checks `.exfat` and `.ffpkg` before the first write.
- Task 8 let images with a destroyed directory structure pass (only with a note, for `.exfat` without any). It now reports “damaged”.
- The repair of the exFAT boot area took a damaged area for “already fine” and also restored a damaged backup. Now the checksum decides.
- BACKPORT treated the program's own backups (`eboot.bin.orig` and similar) like programs of the game and lowered them too – the unchanged original was then gone.
- Adding BACKPORT, DLC EMU and AMPR EMU stopped halfway when the game folder contained write-protected files (dump from a write-protected drive). The `param.json` is now also written completely or not at all.
- A second open program window could delete the working folders of the first one while cleaning up.
- After an error, tasks with an `.exfat` as source left a half-filled target folder without any mark; it is now named `.unvollstaendig`. If the copy tool did not run at all, that counted as success.
- Several errors with zstd asset packs: very long file names could not be unpacked, half-finished folders or volumes stayed behind after cancelling, empty folders were missing, and the check said “checksums match” even for parts that carry none.
- Two files whose names differ only in upper and lower case silently overwrote each other on Windows – when fetching from the console, when unpacking zstd packs and when converting without an intermediate folder. The run now ends with a message.
- When fetching whole folders from the console, the connection broke if the PS5 took longer than ten seconds to answer, and a file that arrived incompletely went unnoticed.
- View of the ShadowMount+ settings: a title changed from `fakelib_mode` to `fakelib_exclude` lost its entry; search paths from a second section of the same name could not be changed; comments next to unchanged lines were lost.
- With a proxy set in the system, the program could not reach the Payload Manager, ShadowMount+ and PatchDL on the console.
- “PKG / FPKG” page: adding a folder together with a file from it listed the package twice, and the display then stopped updating.
- “PKG / FPKG” page: for a PS4 game folder the content ID and `{region}` in the output name were missing. The built package always had it.
- Unpacking large PS5 packages (“PKG / FPKG” page, tasks 5 and 6) ran on a single processor core. Now several work at the same time, at most half of them; from a USB hard disk to an SSD it took about a fifth less time.
- “PKG / FPKG” page: after selecting a large PS5 package, the program read it several times and the window stuttered. Now it reads the package only once, and the SDK is known in less than a second instead of about five.
- A favourite without an open port was not sent on its own again after a restart of the console, and a running game was not detected if a different FTP port was set.
- At program start the program took a closed game for a running one and sent nothing by itself when the PS5 had left the game's folder under `/mnt/sandbox` behind. Now only a title whose program is mounted there counts.
- The program did not notice a PS5 restart when an autoloader had already loaded the ELF loader. It now reads the console's start time through the FTP server and then sends favourites by itself again.
- The first “Cancel” after program start took a good second, up to twelve on a busy computer. The search for child processes that caused this now takes only 0.01 s.
- Library, “Rename”: the parts of a split package (`_0`, `_1`, `_sc`) stay together, your own pack profile moves along, and whatever the running task uses is not renamed. Unusual characters in a title no longer stop the run.
- Library, scan: a title with a damaged character left the list empty for good, folders named `Media` were skipped, games in nested scan folders were shown twice, and an image locked for a moment stayed without its cover for up to 90 days.
- A newly created `param.json` could get the content ID of another game from the online lookup. And a wrongly written field (`conceptId` as a number) no longer leads to the whole file being replaced.
- “Delete source after success” now also protects user folders in OneDrive and with names in other languages. If a source cannot be removed completely, the log states the reason.
- Command line: `--source ""` silently worked in the current folder and is now rejected, as is an unusable template for `--ausgabename`. `--temp` now applies to that one run only.
- “Updates” reported “unclear” for ShadowMount+ because its author now publishes versions with a trailing letter (1.7beta14a) and one release carries the tag “1.17beta13b” instead of 1.7beta13b. The program now puts both in the right order.

## Downloads

- **Windows:** `PS5_Dump_Image_Converter_v2.0.10.exe` (needs administrator rights at startup).
- **Linux (x86-64):** `PS5_Dump_Image_Converter_v2.0.10_linux_x86_64` – make it executable with `chmod +x` after downloading.
- **macOS:** `PS5_Dump_Image_Converter_v2.0.10_macos_arm64.dmg` (Apple Silicon) and `PS5_Dump_Image_Converter_v2.0.10_macos_x86_64.dmg` (Intel). If macOS says “The developer cannot be verified” at the first start, section 20.3 of the user manual helps.

**Full Changelog**: https://github.com/strongt1me/PS5-Dump-Image-Converter/compare/v2.0.9...v2.0.10

<details>
<summary>Deutsch (German)</summary>

## Neu

- Bibliothek, Quelle „PS5“: Kopieren, Verschieben, Konvertieren, Löschen, Ein- und Aushängen und „Spiel beenden“ direkt auf der Konsole, ausgeführt vom PS5 Cooling & System Center (die App muss dort laufen; Fassung 2.17.0 liegt bei).
- Vor dem Kopieren, Verschieben, Konvertieren und Löschen zeigt das Programm die möglichen Ziele oder was gelöscht würde; gelöscht wird erst nach deinem Druck auf „Löschen“. Was nicht geht, ist gesperrt und nennt den Grund.
- „Konvertieren“ macht aus einem Abbild auf der Konsole auf Wunsch auch einen Dump-Ordner; das Abbild bleibt dabei liegen.
- Lassen sich die Einstellungen nicht speichern, steht das einmal im Protokoll. „PKG zusammenfügen“ warnt, wenn der Teil `_sc` fehlt.
- KLOG erklärt jetzt auch den Fehler `0x80B21104` (`CE-107872-5`): Auf dem Ziellaufwerk ist zu wenig Platz für das Paket frei. Die FAQ nennt ihn ebenfalls, mit dem Platzbedarf.
- Aufgabe 5 schreibt den Prüfbericht je Spiel jetzt wie Aufgabe 6, auch beim Ziel `.pkg`.
- kstuff-ng-p2k 1.05.2 von Pharaoh2k liegt bei und wird über „Updates“ aktuell gehalten.

## Geändert

- Die Bibliothek sieht jetzt aus wie der Bereich „Spiele“ im PS5 Cooling & System Center: dunkelblaue Karten mit Titelbild, Marken und denselben Knöpfen, dazu Suche, Sortierung und die Wahl zwischen Kacheln und Liste.
- Die verlangte Firmware steht in der Bibliothek als Marke auf der Karte – gelb, wenn sie über der Firmware der Konsole liegt; bei einem Spiel mit Backport steht dort die Firmware, auf die es herabgesetzt ist.
- Bibliothek, Quelle „Rechner“: „AMPR & APR-EMU …“ öffnet bei einem Abbild den AMPR EMU Manager; bei einem Spielordner heißt der Knopf „LZ4-/zstd-Asset-Packs …“ und öffnet das Asset-Pack-Fenster mit dem Ordner schon eingetragen.
- Die Seite von BFpilot startet auf Englisch, nicht mehr in der Sprache des Browsers. Umstellen: „Settings → Language“. Pakete, Payloads, Speicher und Lüfter schaltest du unter „Settings → Features“ ein.

## Aktualisiert

- Dump Forge 0.7.0 → 0.7.2, am PC und auf der PS5. PS4-Pakete, die du aus einem Spielordner oder Abbild baust, sind jetzt komprimiert (bei einem Spiel 1,9 statt 6,5 GB).
- Dump Forge leert kaputte Zusatzinhalt-Felder mancher PS4-Spiele; laut Dump Forge konnte ein Paket damit die Konsole nach der Installation ausschalten. **Baue PS4-Pakete aus älteren Fassungen deshalb neu**, statt sie zu installieren.
- Kraken Mount 0.5.1 → 0.6.2 (eine laufende Homebrew schaltet die Konsole beim Schließen nicht mehr aus; laut Autor auch für Firmware bis 14.42).
- PS5 Cooling & System Center 2.14.0 → 2.17.0, ps5upload 13.1.45 → 13.1.57 und PS5 Cleanup 1.8 → 1.9 (Sichern und Wiederherstellen, Trophäen einzelner PS4-Spiele, vier neue Sprachen).
- Linux Flasher 1.6.5 → 2.0.0, PoorDS4 0.2.0 → 0.3.0, garlic-savemgr 2.0.6 → 2.0.8, garlic-worker (Stand 23.12.2026; die Fassung vom 18.12. weist der Server als veraltet ab) und WelcomeHubActivator 1.2.0 → 1.3.0.
- BFpilot 0.5.0 → 0.5.1, jetzt die unveränderte Freigabe des Autors mit Deutsch, Französisch, Italienisch und neu Arabisch. Dazu kommen FTP- und WebDAV-Freigaben, NTFS-Laufwerke (nur lesen) und das Fortsetzen abgebrochener Übertragungen.
- ShadowMount+ 1.7beta12 → 1.7beta14a (Firmware 14.00 bis 14.42; alle Pakete eines Ordners auf einmal installieren; ein `fakelib` im Backport-Ordner und eines im Spiel werden zusammengelegt, bei gleichem Dateinamen zählt der Backport-Ordner).
- ftpsrv 1.16 → 1.16.1 (Firmware 14.00 bis 14.23, Übertragung überarbeitet) und Web File Manager 1.17 → 1.18 (Firmware bis 14.42, Herunterladen als TAR zuverlässiger, Fehler bei Dateinamen mit Sonderzeichen behoben).

## Behoben

- Eine zweite Startdatei im Hauptordner des Spiels (etwa `tllr-boot.bin` bei Uncharted: Legacy of Thieves) wanderte beim Packen für AMPR EMU in die Packs, obwohl die PS5 sie selbst vom Datenträger liest. Sie bleibt jetzt immer lose, auch mit eigenen Packregeln.
- Die Liste der PS5-Updates zeigte auch Zusatzinhalte (DLC) als Updates des Spiels, bei Final Fantasy VII Remake elf von zwölf Einträgen. Jetzt stehen dort nur noch die Updates des Spiels.
- Aufgabe 8 nannte ein vollständiges Abbild „abgeschnitten“, wenn ein fremdes Werkzeug die Nullen am Dateiende eingespart hatte. Fehlen wirklich Daten, meldet sie es weiterhin.
- Bei sehr großen PS5-Paketen (rund 400 GB) blieb das SDK der Programme unbekannt, weil deren Beschreibung über der bisherigen Lesegrenze lag.
- „Abbild bearbeiten“ konnte ein Abbild beschädigen – bei `.exfat` nach einem gescheiterten „Anwenden“, bei `.ffpkg` und `.ffpfs`, wenn ein Virenscanner die Sicherungsdatei festhielt. `.exfat` und `.ffpkg` prüft das Programm jetzt vor dem ersten Schreiben.
- Aufgabe 8 ließ Abbilder mit zerstörtem Inhaltsverzeichnis als bestanden durchgehen (nur mit Hinweis, bei `.exfat` ganz ohne). Jetzt meldet sie „beschädigt“.
- Die Reparatur des exFAT-Startbereichs hielt einen beschädigten Bereich für „bereits in Ordnung“ und spielte auch eine beschädigte Sicherung ein. Jetzt zählt die Prüfsumme.
- BACKPORT behandelte die Sicherungen des Programms (`eboot.bin.orig` und ähnliche) wie Programme des Spiels und setzte auch sie herab – das unveränderte Original war dann weg.
- Der Einbau von BACKPORT, DLC EMU und AMPR EMU brach mittendrin ab, wenn im Spielordner schreibgeschützte Dateien lagen (Dump von einem schreibgeschützten Datenträger). Auch die `param.json` wird jetzt ganz oder gar nicht geschrieben.
- Ein zweites offenes Programmfenster konnte beim Aufräumen die Arbeitsordner des ersten löschen.
- Aufgaben mit einem `.exfat` als Quelle ließen nach einem Fehler einen halb gefüllten Zielordner ohne Kennzeichnung zurück; er heißt jetzt `.unvollstaendig`. Lief das Kopierwerkzeug gar nicht erst, galt das als Erfolg.
- Mehrere Fehler bei zstd-Asset-Packs: sehr lange Dateinamen ließen sich nicht entpacken, nach einem Abbruch blieben halbe Ordner oder Bänder liegen, leere Ordner fehlten, und die Prüfung sagte „Prüfsummen stimmen“ auch für Teile, die keine tragen.
- Zwei Dateien, deren Namen sich nur in Groß- und Kleinschreibung unterscheiden, überschrieben sich unter Windows still – beim Holen von der Konsole, beim Entpacken von zstd-Packs und beim Umwandeln ohne Zwischenordner. Jetzt endet der Lauf mit einer Meldung.
- Beim Holen ganzer Ordner von der Konsole riss die Verbindung ab, wenn die PS5 länger als zehn Sekunden für eine Antwort brauchte, und eine unvollständig angekommene Datei fiel nicht auf.
- Ansicht der ShadowMount+-Einstellungen: Ein von `fakelib_mode` auf `fakelib_exclude` umgestellter Titel verlor seinen Eintrag, Suchpfade aus einem zweiten gleichnamigen Abschnitt ließen sich nicht ändern, und Kommentare gingen verloren.
- Mit einem im System eingetragenen Proxy erreichte das Programm den Payload Manager, ShadowMount+ und PatchDL auf der Konsole nicht.
- Seite „PKG / FPKG“: Wer einen Ordner und eine Datei daraus zugleich hinzufügte, bekam das Paket doppelt, und die Anzeige blieb danach stehen.
- Seite „PKG / FPKG“: Bei einem PS4-Spielordner fehlten die Content ID und `{region}` im Ausgabenamen. Das gebaute Paket trug sie immer.
- Das Entpacken großer PS5-Pakete (Seite „PKG / FPKG“, Aufgaben 5 und 6) lief auf einem einzigen Prozessorkern. Jetzt arbeiten mehrere zugleich, höchstens die Hälfte; von einer USB-Festplatte auf eine SSD dauerte es rund ein Fünftel weniger.
- Seite „PKG / FPKG“: Nach der Auswahl eines großen PS5-Pakets las das Programm es mehrmals, und das Fenster ruckelte. Jetzt liest es das Paket nur einmal, und das SDK steht in weniger als einer Sekunde fest statt nach rund fünf.
- Ein Favorit ohne offenen Port wurde nach einem Neustart der Konsole nicht wieder von selbst gesendet, und ein laufendes Spiel wurde nicht erkannt, wenn in den Einstellungen ein anderer FTP-Port stand.
- Beim Programmstart hielt das Programm ein beendetes Spiel für ein laufendes und sendete nichts von selbst, wenn die PS5 dessen Ordner unter `/mnt/sandbox` stehen ließ. Jetzt zählt nur ein Titel, dessen Programm dort eingehängt ist.
- Einen Neustart der PS5 erkannte das Programm nicht, wenn ein Autoloader den ELF-Loader schon geladen hatte. Jetzt liest es die Startzeit der Konsole über den FTP-Server und schickt Favoriten danach wieder von selbst.
- Das erste „Abbrechen“ nach dem Programmstart ließ gut eine Sekunde auf sich warten, auf einem ausgelasteten Rechner bis zu zwölf. Die Suche nach Unterprozessen, die das verursachte, dauert jetzt nur noch 0,01 s.
- Bibliothek, „Umbenennen“: Teile eines geteilten Pakets (`_0`, `_1`, `_sc`) bleiben zusammen, ein eigenes Packprofil zieht mit um, und was die laufende Aufgabe benutzt, wird nicht umbenannt. Ungewöhnliche Zeichen im Titel brechen den Lauf nicht mehr ab.
- Bibliothek, Suche: Ein Titel mit einem beschädigten Zeichen ließ die Liste dauerhaft leer, Ordner namens `Media` wurden übergangen, Spiele in verschachtelten Suchordnern doppelt gezeigt, und ein kurz gesperrtes Abbild blieb bis zu 90 Tage ohne Titelbild.
- Eine neu angelegte `param.json` konnte aus dem Online-Nachschlag die Content-ID eines anderen Spiels bekommen. Und ein falsch geschriebenes Feld (`conceptId` als Zahl) führt nicht mehr dazu, dass die ganze Datei ersetzt wird.
- „Quelle nach Erfolg löschen“ schützt jetzt auch Benutzerordner in OneDrive und mit Namen anderer Sprachen. Geht eine Quelle nicht ganz weg, steht der Grund im Protokoll.
- Kommandozeile: `--source ""` arbeitete still im aktuellen Ordner und wird jetzt abgewiesen, ebenso eine unbrauchbare Vorlage bei `--ausgabename`. `--temp` gilt nur noch für den einen Lauf.
- „Updates“ meldete für ShadowMount+ „unklar“, weil der Autor inzwischen Fassungen mit einem Buchstaben am Ende veröffentlicht (1.7beta14a) und eine Freigabe die Marke „1.17beta13b“ statt 1.7beta13b trägt. Das Programm ordnet beides jetzt richtig ein.

## Downloads

- **Windows:** `PS5_Dump_Image_Converter_v2.0.10.exe` (benötigt Administratorrechte beim Start).
- **Linux (x86-64):** `PS5_Dump_Image_Converter_v2.0.10_linux_x86_64` – nach dem Download mit `chmod +x` ausführbar machen.
- **macOS:** `PS5_Dump_Image_Converter_v2.0.10_macos_arm64.dmg` (Apple Silicon) und `PS5_Dump_Image_Converter_v2.0.10_macos_x86_64.dmg` (Intel). Meldet macOS beim ersten Start „Der Entwickler kann nicht überprüft werden“, hilft Abschnitt 20.3 im Benutzerhandbuch.

**Vollständiges Changelog**: https://github.com/strongt1me/PS5-Dump-Image-Converter/compare/v2.0.9...v2.0.10

</details>
