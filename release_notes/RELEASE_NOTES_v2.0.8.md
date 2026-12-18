## New

- Button 13 “Orbit-Play-PS5” under CONSOLE: sends the Orbit Play helper to the PS5, shows the trust code and downloads the desktop app for your system, verified and with a progress bar while setting it up as well; plus its own guide in five languages.
- “Console & payloads” lists the Orbit Play helper with port 34179 among the services.
- Orbit Play asks you to quit the running desktop app before replacing the portable Windows or macOS app, finds the app even without a Start menu entry, reports cancelled setups, locked folders and a version that does not match the helper, and cleans up partial downloads itself.
- With the target format `.pkg` (tasks 5 and 6, PKG / FPKG page), the package's compression level, workers and verification are now right in the row next to TARGET FORMAT instead of only in the options; fields without effect on the package are hidden there.
- When started from source, `--help` and `--version` show the switches and the version right away; until now the program asked for administrator rights and opened the window.
- If a package gets fewer PlayGo chunks than the game uses (on the console the game would then wait for a “download”), the log warns after the build; the FAQ explains it and advises rebuilding packages from versions up to 2.0.5, which had only one chunk.
- If a game lacks its PlayGo table, the package build (PKG / FPKG, tasks 5 and 6) asks once per run whether Dump Forge should fetch it from Sony's update server (only versions on Sony's update list, usually the latest), “No” is preselected, and `--cli` fetches nothing.

## Changed

- Switching tasks and views is faster: the picture of the left sidebar is scaled only once per window size instead of on every switch (measured: from CONSOLE back to CONVERT about 0.15 instead of 0.7 seconds).
- If a package in a batch conversion would end up with the same name with `{name}` as another source (a second package, a game folder or an image), it keeps the Title ID; packages that are not built (DLC, retail) do not count.
- Before overwriting a file of the same name, the question now names the Title IDs of the existing file and of the source and warns if it is a different game (then with “No” preselected) – such as the other regional version of a package that got the same name with `{name}`.
- When packing without the originals, the program no longer points Unity titles to a profile from console traces – none is produced for them.
- The PKG / FPKG page now follows the output name template as well; only the folder when extracting is still named “Title [PPSA…]”.
- The startup searches for a new version of the program and for AMPR EMU NG run once per calendar day instead of at the earliest 24 hours after the last search.
- The trace assistant also looks for libSceAmpr in the modules next to the eboot.bin and recognises Unity only by two markers.

## Updated

- Dump Forge 0.6.3 → 0.6.4, the console ELF with AMPR EMU NG 0.5.3.
- Kraken Mount 0.4.5 → 0.5.1 (now also takes PS4 games, also from the M.2 SSD, and bundles AMPR EMU NG 0.5.3; the manual and FAQ say so), PS5Upload 13.1.29 → 13.1.40, PS5 Cooling & System Center – Pro 2.11.0 → 2.14.0 and PS5 Cleanup 1.7 → 1.8.
- Web File Manager 1.16 → 1.17 (resumes interrupted transfers), kstuff-ng 1.04 → 1.05, PrefBar 0.3.1 → 0.4.0 (adds a tile to the media section on start) and ftpsrv 0.22 → 0.23.
- Garlic SaveMgr 2.0.4 → 2.0.6 (imports ZIP archives with several saves) and PatchDL 0.3.15 → 0.3.17.

## Fixed

- Without a saved compression level, the PKG / FPKG page showed “9 – Maximum” but packed images with level 6; the level shown now applies.
- With the target format `.pkg`, the log said “Integrated in this run: AMPR EMU, PlayGo” and right after it that the integration has no effect on a package; the first line is no longer written there.
- A package (.pkg, PS4 or PS5) as source always appended the Title ID to the name, even with the template `{name}`; now `{name}` stands for the game title without ID there, and if you want the ID, use `{title} [{title_id}]`.
- When building a package, the report said “nothing needed” for a game without a PlayGo table of its own, although the package then gets only one chunk and the game may wait for a “download” on the console; a hint now recommends the folder or an image instead.
- The AMPR trace assistant now tells you before the first run if your title cannot record anything (Unity or without libSceAmpr), instead of letting you play up to five runs.
- If only the trace is missing after playing, the trace assistant reports that the emulator ran instead of “the game is probably still running”.
- In the LZ4 asset pack, the message “nothing to pack” carried the marker of the zstd path; it now reads [AMPR-PACK].
- On Linux the program now puts the manual, the FAQ and the guides into the folder `~/PS5ImageConverterPro/Hilfe` before opening them, so that a Snap browser such as Ubuntu’s Firefox finds them as well; it could not read them from the temp folder.
- A PS5 package with integrations converted to .exfat, .ffpfs or .ffpfsc was still named “Title [PPSA…]” while the overwrite question checked a different name; an existing file was then replaced without asking.
- BACKPORT did not read libraries from position 65 of the import list on; system modules such as SceShellCore have up to 77.
- On the command line (`--cli`), every question and its automatic answer appear in the output; without `--yes` a run used to end with return code 1 and no reason, for instance when the pre-check reported little free memory.
- On the command line the program no longer sends the result to the PS5 even if “Send result to PS5 after a successful run” is ticked in the window; with `--quiet` the reason for a refusal now appears on stderr.
- On the command line, a target format the task does not offer is now an input error (exit code 2); until now `--task 1 --format pkg` built a .ffpfsc, gave a wrong reason and reported success.
- If you change the game folder between two package builds, the new state now counts; until now the program kept asking for the PlayGo table although it was in the folder by then.
- With a .pkg as the source the program contradicted itself about PlayGo: task 7 said “not needed”, task 1 asked anyway. What counts now is what the game declares, an automatic tick also applies in task 1, and the log names files that only stem from the package build.
- If another task started and succeeded while the PKG / FPKG page was still unpacking, the page took that for its own conversion and, if so chosen, deleted the package although no image existed; now nothing else starts meanwhile, and only its own run counts.
- “Shut down after success” was silently skipped after a conversion through the PKG / FPKG page if the program was still deleting the package or the working folder.
- For an `.ffpfs` that wraps another image, the report said “not needed” for AMPR EMU, PlayGo and DLC although nobody had looked inside the game; it now says that it cannot tell.
- “Rebuild index only” in the AMPR EMU Manager took every folder unpacked from a .pkg for an APR title and added AMPR EMU; if the game does not import libSceAmpr at all, the program now asks.
- At 100 % Windows scaling, the log on the PKG page stays readable on low screens (1280 × 1024, 1600 × 900), and the Spanish interface shows the highest compression level in full in its field.
- The Y2JB Updater uses the FTP port from the settings that the program has just checked, instead of trying several ports.
- A `.ffpkg` unpacked with administrator rights left write-protected files, so AMPR EMU and asset packs failed there with "Access denied"; new folders are no longer write-protected, and folders unpacked earlier work as well.
- If the program was closed while it had a `.ffpkg` mounted as a drive to read its title and image, the drive stayed behind and the file was locked until a restart. The program now unmounts it when it ends.

## Downloads

- **Windows:** `PS5_Dump_Image_Converter_v2.0.8.exe` (needs administrator rights at startup).
- **Linux (x86-64):** `PS5_Dump_Image_Converter_v2.0.8_linux_x86_64` – make it executable with `chmod +x` after downloading.
- **macOS:** `PS5_Dump_Image_Converter_v2.0.8_macos_arm64.dmg` (Apple Silicon) and `PS5_Dump_Image_Converter_v2.0.8_macos_x86_64.dmg` (Intel). If macOS says “The developer cannot be verified” at the first start, section 20.3 of the user manual helps.

**Full Changelog**: https://github.com/strongt1me/PS5-Dump-Image-Converter/compare/v2.0.7...v2.0.8

<details>
<summary>Deutsch (German)</summary>

## Neu

- Knopf 13 „Orbit-Play-PS5“ unter KONSOLE: schickt den Orbit-Play-Helfer an die PS5, zeigt den Vertrauenscode und lädt die Desktop-App für dein System herunter, geprüft und mit Fortschrittsanzeige auch beim Einrichten; dazu eine eigene Anleitung in fünf Sprachen.
- „Konsole & Payloads“ führt den Orbit-Play-Helfer mit Port 34179 in der Liste der Dienste.
- Orbit Play bittet vor dem Ersetzen der portablen Windows- oder der macOS-App ums Beenden, wenn sie läuft, findet die App auch ohne Startmenü-Eintrag, meldet abgebrochene Setups, gesperrte Ordner und eine nicht zum Helfer passende Fassung und räumt halbe Downloads selbst auf.
- Beim Zielformat `.pkg` (Aufgaben 5 und 6, Seite PKG / FPKG) stehen Kompressionsstufe, Worker und Prüfung des Pakets jetzt direkt in der Zeile neben ZIELFORMAT statt nur in den Optionen; Felder ohne Wirkung auf das Paket sind dort ausgeblendet.
- Aus dem Quelltext gestartet zeigen `--help` und `--version` Schalter und Fassung sofort an; bisher fragte das Programm dafür nach Administratorrechten und öffnete das Fenster.
- Bekommt ein Paket weniger PlayGo-Chunks, als das Spiel nutzt (an der Konsole wartete es dann auf einen „Download“), warnt das Protokoll nach dem Bau; die FAQ erklärt das und rät, Pakete aus Fassungen bis 2.0.5 mit nur einem Chunk neu zu bauen.
- Fehlt einem Spiel die PlayGo-Tabelle, fragt der Paketbau (PKG / FPKG, Aufgaben 5 und 6) einmal je Lauf, ob Dump Forge sie von Sonys Update-Server holen soll (nur Fassungen aus Sonys Update-Liste, meist die neueste), vorbelegt ist „Nein“, ohne Fenster (`--cli`) wird nichts geholt.

## Geändert

- Aufgaben und Ansichten wechseln schneller: Das Bild der linken Leiste wird je Fenstergröße nur noch einmal umgerechnet statt bei jedem Wechsel (gemessen: von KONSOLE zurück zu UMWANDELN rund 0,15 statt 0,7 Sekunden).
- Ergäbe ein Paket in einer Sammelkonvertierung mit `{name}` denselben Namen wie eine andere Quelle (ein zweites Paket, ein Spielordner oder ein Abbild), behält es die Title-ID; Pakete, die nicht gebaut werden (DLC, Retail), zählen dabei nicht mit.
- Die Frage vor dem Überschreiben einer gleichnamigen Datei nennt jetzt die Title-IDs der vorhandenen Datei und der Quelle und warnt bei einem anderen Spiel (dann mit „Nein“ vorbelegt) – etwa der anderen Regionsfassung eines Pakets, die mit `{name}` denselben Namen bekam.
- Beim Packen ohne Originale verweist das Programm bei Unity-Titeln nicht mehr auf ein Profil aus Konsolen-Mitschnitten – bei ihnen entsteht keines.
- Die Seite PKG / FPKG folgt jetzt ebenfalls der Vorlage für den Ausgabenamen; nur der Ordner beim Extrahieren heißt weiter „Titel [PPSA…]“.
- Die Suchen beim Start nach einer neuen Fassung des Programms und nach AMPR EMU NG laufen einmal je Kalendertag statt frühestens 24 Stunden nach der letzten Suche.
- Der Mitschnitt-Assistent sucht libSceAmpr auch in den Modulen neben der eboot.bin und erkennt Unity erst an zwei Merkmalen.

## Aktualisiert

- Dump Forge 0.6.3 → 0.6.4, die Konsolen-ELF mit AMPR EMU NG 0.5.3.
- Kraken Mount 0.4.5 → 0.5.1 (nimmt jetzt auch PS4-Spiele an, auch von der M.2-SSD, bringt AMPR EMU NG 0.5.3 mit; Handbuch und FAQ nennen das), PS5Upload 13.1.29 → 13.1.40, PS5 Cooling & System Center – Pro 2.11.0 → 2.14.0 und PS5 Cleanup 1.7 → 1.8.
- Web File Manager 1.16 → 1.17 (setzt abgebrochene Übertragungen fort), kstuff-ng 1.04 → 1.05, PrefBar 0.3.1 → 0.4.0 (legt beim Start eine Kachel im Medienbereich an) und ftpsrv 0.22 → 0.23.
- Garlic SaveMgr 2.0.4 → 2.0.6 (nimmt ZIP-Archive mit mehreren Spielständen an) und PatchDL 0.3.15 → 0.3.17.

## Behoben

- Ohne gespeicherte Kompressionsstufe zeigte die Seite PKG / FPKG „9 – Maximal“, packte Abbilder aber mit Stufe 6; jetzt gilt die angezeigte Stufe.
- Beim Zielformat `.pkg` stand im Protokoll „Eingebaut wird in diesem Lauf: AMPR EMU, PlayGo“ und gleich danach, dass der Einbau beim Paket nicht wirkt; die erste Zeile entfällt dort.
- Ein Paket (.pkg, PS4 oder PS5) als Quelle hängte die Title-ID immer an den Namen an, auch mit der Vorlage `{name}`; jetzt steht `{name}` dort für den Spieltitel ohne ID, und wer die ID möchte, nimmt `{title} [{title_id}]`.
- Beim Paketbau meldete der Bericht für ein Spiel ohne eigene PlayGo-Tabelle „nichts nötig“, obwohl das Paket dann nur einen Chunk bekommt und das Spiel an der Konsole auf einen „Download“ warten kann; jetzt rät dort ein Hinweis zu Ordner oder Abbild.
- Der AMPR-Mitschnitt-Assistent sagt jetzt vor dem ersten Durchlauf, wenn dein Titel nichts aufzeichnen kann (Unity oder ohne libSceAmpr), statt dich bis zu fünf Durchläufe spielen zu lassen.
- Fehlt nach dem Spielen nur die Aufnahme, meldet der Mitschnitt-Assistent, dass der Emulator lief, statt „wahrscheinlich läuft das Spiel noch“.
- Im LZ4-Asset-Pack trug die Meldung „nichts zu packen“ die Marke des zstd-Wegs; jetzt steht dort [AMPR-PACK].
- Unter Linux legt das Programm Handbuch, FAQ und Anleitungen vor dem Öffnen in den Ordner `~/PS5ImageConverterPro/Hilfe`, damit sie auch ein Snap-Browser wie der Firefox von Ubuntu findet; aus dem Temp-Ordner konnte er sie nicht lesen.
- Ein PS5-Paket mit Einbau, umgewandelt zu .exfat, .ffpfs oder .ffpfsc, hieß weiter „Titel [PPSA…]“, während die Frage vor dem Überschreiben einen anderen Namen prüfte; eine vorhandene Datei wurde dann ohne Rückfrage ersetzt.
- BACKPORT las Bibliotheken ab der 65. Stelle der Importliste nicht; Systemmodule wie SceShellCore haben bis zu 77.
- Auf der Befehlszeile (`--cli`) stehen jede Rückfrage und ihre automatische Antwort in der Ausgabe; ohne `--yes` endete ein Lauf bisher mit Rückgabe 1 ohne Grund, etwa wenn die Vorprüfung wenig freien Arbeitsspeicher meldete.
- Auf der Befehlszeile sendet das Programm das Ergebnis nicht mehr an die PS5, auch wenn im Fenster „Ergebnis nach erfolgreichem Abschluss an PS5 senden“ angehakt ist; mit `--quiet` steht der Grund einer Ablehnung jetzt auf stderr.
- Ein Zielformat, das die Aufgabe nicht kennt, ist auf der Befehlszeile jetzt ein Eingabefehler (Rückgabe 2); bisher baute `--task 1 --format pkg` eine .ffpfsc, nannte einen falschen Grund und meldete Erfolg.
- Änderst du den Spielordner zwischen zwei Paketbauten, zählt jetzt der neue Stand; bisher fragte das Programm weiter nach der PlayGo-Tabelle, obwohl sie inzwischen im Ordner lag.
- Bei einem .pkg als Quelle widersprach sich das Programm bei PlayGo: Aufgabe 7 sagte „nicht nötig“, Aufgabe 1 fragte trotzdem. Jetzt zählt die Angabe des Spiels, ein automatischer Haken gilt auch in Aufgabe 1, und Dateien aus dem Paketbau nennt das Protokoll so.
- Gelang eine andere Aufgabe, während die Seite PKG / FPKG noch entpackte, hielt die Seite das für ihre Umwandlung und löschte auf Wunsch das Paket, obwohl kein Abbild entstanden war; jetzt startet so lange nichts anderes, und nur der eigene Lauf zählt.
- „Herunterfahren nach Erfolg“ fiel nach einer Umwandlung über die Seite PKG / FPKG ohne Meldung aus, wenn das Programm danach noch das Paket oder den Arbeitsordner löschte.
- Bei einem `.ffpfs`, in dem das Abbild noch einmal eingepackt ist, hieß es zu AMPR EMU, PlayGo und DLC „nicht nötig“, obwohl niemand ins Spiel gesehen hatte; jetzt steht dort, dass es sich nicht sagen lässt.
- „Nur Index neu bauen“ im AMPR EMU Manager hielt jeden aus einem .pkg entpackten Ordner für einen APR-Titel und legte AMPR EMU dazu; bindet das Spiel libSceAmpr gar nicht ein, fragt das Programm jetzt.
- Bei 100 % Windows-Skalierung bleibt das Protokoll der PKG-Seite auch auf niedrigen Bildschirmen (1280 × 1024, 1600 × 900) lesbar, und in der spanischen Oberfläche steht die höchste Packstufe ganz im Feld.
- Der Y2JB Updater nutzt den FTP-Port aus den Einstellungen, den das Programm eben geprüft hat, statt mehrere Ports durchzuprobieren.
- Ein mit Administratorrechten entpacktes `.ffpkg` hinterließ schreibgeschützte Dateien, sodass AMPR EMU und Asset-Packs dort mit „Zugriff verweigert“ scheiterten; neue Ordner sind nicht mehr schreibgeschützt, und in schon entpackte baut das Programm trotzdem ein.
- Wurde das Programm beendet, während es für Titel und Bild gerade ein `.ffpkg` als Laufwerk eingehängt hatte, blieb das Laufwerk stehen, und die Datei war bis zum Neustart gesperrt. Jetzt hängt das Programm es beim Beenden aus.

## Downloads

- **Windows:** `PS5_Dump_Image_Converter_v2.0.8.exe` (benötigt Administratorrechte beim Start).
- **Linux (x86-64):** `PS5_Dump_Image_Converter_v2.0.8_linux_x86_64` – nach dem Download mit `chmod +x` ausführbar machen.
- **macOS:** `PS5_Dump_Image_Converter_v2.0.8_macos_arm64.dmg` (Apple Silicon) und `PS5_Dump_Image_Converter_v2.0.8_macos_x86_64.dmg` (Intel). Meldet macOS beim ersten Start „Der Entwickler kann nicht überprüft werden“, hilft Abschnitt 20.3 im Benutzerhandbuch.

**Vollständiges Changelog**: https://github.com/strongt1me/PS5-Dump-Image-Converter/compare/v2.0.7...v2.0.8

</details>
