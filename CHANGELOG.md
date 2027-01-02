# Changelog – PS5 Dump & Image Converter

Dieser Changelog beschreibt in einfacher Sprache, was sich in den einzelnen Versionen für dich als Nutzer verändert hat. Neuste Version steht oben. Rein technische Änderungen (z. B. am Bauprozess oder an internen Tests) sind hier bewusst weggelassen.

> **Kurz zum aktuellen Stand (v2.0.16):** Dump Forge 0.7.4 behält in PS4-Paketen die PlayGo-Teile und Trophäen, PS5-DLCs nur mit Schlüssel werden richtig erkannt, und 7-Zip sowie ps5upload sind auf dem neuesten Stand.

---

## v2.0.17 – in Vorbereitung

- **Neu:** Die .NET-Laufzeit 10 liegt dem Programm jetzt bei. PS5-Pakete lassen sich damit öffnen, prüfen und entpacken, ohne dass du etwas installierst, auch unter Linux und macOS. Der Download ist dadurch rund 36 MB größer.
- **Behoben:** Ist ein PS5-Paket beschädigt oder unvollständig, sagt das Programm genau das, in deiner Sprache. Vorher stand dort nur englischer Techniktext.

---

## v2.0.16 – 01.01.2027

- **Aktualisiert:** Dump Forge 0.7.3 → 0.7.4, am Rechner und auf der PS5. PS4-Pakete (`.pkg`) behalten jetzt die PlayGo-Teile des Spiels und seine Trophäen. Eine überzählige `trophy00.trp`, die beim Dumpen dazukam, bleibt weg.
- **Geändert:** Ein PS5-DLC, der nur aus seinem Schlüssel besteht, wird ein Paket ohne Abbild. Das Programm erkennt solche Pakete als PS5-Zusatzinhalt und nicht als PS4-Paket.
- **Geändert:** Die neuen Meldungen von Dump Forge 0.7.4 und die Zeilen zum DLC-Schlüssel stehen im Protokoll in deiner Sprache.
- **Aktualisiert:** 7-Zip 26.06 → 26.07 (entpackt Archive als Quelle). Laut Autor sind Fehler und Sicherheitslücken behoben.
- **Aktualisiert:** ps5upload 14.0.23 → 14.0.25: Wer eine abgebrochene Übertragung neu startet, bekommt keine falsche oder fehlende Datei mehr, und Ordner mit vielen kleinen Dateien laden schneller.
- **Behoben:** Lehnt Dump Forge ein PS4-Spiel ab, weil es kein normales Spiel ist (zum Beispiel ein PS2-Klassiker), steht der Grund jetzt in deiner Sprache im Protokoll statt auf Englisch.

---

## v2.0.15 – 01.01.2027

- **Neu:** Die Seite „WebKit Autoloader“ sieht beim Öffnen bei itsPLK nach der neuesten Fassung, lädt ihren Installer, prüft ihn (SHA-256) und wählt sie vor. Vorher zeigte sie nur, was mitgeliefert war. Eine ältere Fassung, die du selbst wählst, bleibt gewählt.
- **Aktualisiert:** WebKit Autoloader 0.9.0 → 0.9.1: ELF-Dateien laden laut Autor schneller, mit ps5-elfldr 0.28.1 und Payload Manager 0.6.7.
- **Aktualisiert:** Kraken Mount 0.6.4 → 0.6.5: installierte Spiele lassen sich ausblenden, der Reiter „Files“ zeigt sie auf Wunsch, und im Ruhemodus ruht es jetzt ganz.
- **Aktualisiert:** kstuff-ng-p2k 1.06.2 → 1.06.5: schnellerer Start auf Firmware 11.60 bis 14.42, fehlende Lizenzen von Zusatzinhalten werden wiederhergestellt, und Spiele wie „Silent Hill f“ stürzen mit ihren Zusatzinhalten laut Autor nicht mehr ab.
- **Aktualisiert:** NeoEnabler 0.8.1 → 0.9.1: Daten für 63 Firmware-Fassungen von 1.00 bis 13.60, ungeprüfte gelten als experimentell. Achtung: Auf 13.20 und 13.60 schaltet er GPU Boost und CPU Boost ein. Starte die Konsole vor dem Wechsel neu.
- **Aktualisiert:** PS5 Cleanup 1.9 → 2.0: Firmware 14.00 bis 14.42 (dort mit kstuff), Kacheln statt langer Liste, Bilder und Videos einzeln wählbar.
- **Aktualisiert:** ps5upload 14.0.14 → 14.0.23: Cheats brechen nicht mehr mit „module … is not loaded“ ab, große Übertragungen kommen auch bei schlechter Verbindung an, und vor dem Ruhemodus schreibt es nicht mehr auf das Laufwerk.
- **Aktualisiert:** PatchDL 0.3.19 → 0.3.20: Updates bis 512 GiB. zftpd 1.8.1 → 1.9.0: Pakete aus der Weboberfläche installieren. Web File Manager 1.18 → 1.19: Bedienung mit dem DualSense, große Ordner schneller.
- **Aktualisiert:** garlic-savemgr 2.0.12 → 2.0.21 (mehrere PS5-Spielstände auf einmal, Suche, Erweiterungen), PS5 Disk Space Analyzer 1.6.2 → 1.7.0 (Firmware 14.00 bis 14.42), PS4Mount 0.8.0 → 0.8.1 (auch Spiele ohne `CUSA`-Kennung), Linux Flasher 2.1.2 → 2.2.0.
- **Aktualisiert:** PS5 Cooling & System Center 2.17.6 → 2.17.8, Payload Manager 0.6.6 → 0.6.7, PKG Manager 1.5.1 → 1.5.2 und Unified Autoloader 0.1.8 → 0.1.9.
- **Behoben:** Eine über „Updates“ geholte Fassung des WebKit Autoloaders steht sofort in der Auswahl, nicht erst nach einem Neustart des Programms.
- **Behoben:** Sammelkonvertierung: Wer gleich nach STARTEN die nächsten Spiele auswählte, konnte die Liste des laufenden Laufs ändern, auch mit „Quelle nach Erfolg löschen“. Jetzt gilt die Auswahl vom Start, und wartende Spiele lassen sich nicht verschieben oder umbenennen.
- **Behoben:** Ein nicht lesbarer Unterordner fehlte in `.ffpfs`-Abbildern (und in `.ffpfsc` mit der Bauform PFS), und der Lauf meldete trotzdem Erfolg. Jetzt endet er mit dem Namen des Ordners. Ebenso beim Index von AMPR EMU und beim BACKPORT.
- **Behoben:** Spiele mit einer eigenen `.pak`-Datei im Spielordner galten als „Asset-Pack schon eingebaut“. AMPR EMU kam dann ohne seinen Index ins Ergebnis, und Asset-Packs wurden nicht gebaut.
- **Behoben:** Strg+B und Esc wirken nur noch dort, wo STARTEN und ABBRECHEN zu sehen sind. Vorher brach Esc in der Ansicht KONSOLE die laufende Umwandlung ab, und Strg+B startete eine aus Suchfeldern, Werkzeugfenstern und offenen Rückfragen.
- **Behoben:** Aufgabe, BACKPORT, AMPR-Index, Asset-Packs und Bibliothek arbeiten nicht mehr gleichzeitig am selben Spielordner. Das Programm sagt, dass er gerade in Arbeit ist.
- **Behoben:** „Herunterfahren nach Erfolg“ wartet auch auf ein zweites Programmfenster, das noch arbeitet.
- **Behoben:** Wählst du während des Entpackens eines Archivs oder während „Abbild bearbeiten“ schon das nächste Spiel, bleibt deine Wahl stehen. Vorher wurde sie ohne ein Wort überschrieben.
- **Behoben:** Einstellungen: „Gespeichert“ steht nur noch da, wenn es stimmt. Ließ sich die Einstellungsdatei nicht schreiben, ging die Änderung bisher still verloren; jetzt steht der Grund da.
- **Behoben:** AMPR EMU Manager: „Entfernen“ und „Original wiederherstellen“ gelten auch für den Ordner `fakelib2`. Bleibt eine Datei liegen, weil sie gerade offen ist, ist das kein Erfolg mehr, und das Protokoll nennt sie.
- **Behoben:** BACKPORT beim Erstellen nutzt jetzt auch den Firmware-Ordner aus der Einstellungsdatei, wie es das Protokoll schon sagte. Lässt sich eine Datei nicht lesen oder kopieren, stehen Name und Grund da.
- **Behoben:** Ist die Platte voll oder das Laufwerk weg, nennt die Fehlermeldung genau das. Vorher verwies sie teils auf andere Ursachen oder der Lauf hieß nur „Abgebrochen“. Wird Dump Forge von außen beendet, steht das ebenfalls da.
- **Behoben:** Dateinamen mit Punkt oder Leerzeichen am Ende benannte Windows beim Entpacken still um. Das Programm lehnt solche Abbilder jetzt vorher ab; bei einem Paket warnt es und lässt die Quelle liegen.
- **Neu:** PS5-Pakete mit eigenem Passcode gehen auch in den Aufgaben 5 und 6. Trage ihn auf der Seite „PKG / FPKG“ ein: Quelle wählen, Rechtsklick ins Protokoll → Optionen → Ausgabe & Vorgaben → Debug-Passcode. Fehlt er, sagt die Meldung genau das.
- **Neu:** Stellst du während eines Laufs Quelle, Ziel, Zielformat oder einen Haken um, sagt das Protokoll, dass es erst ab dem nächsten STARTEN gilt.
- **Neu:** Fehlen leere Ordner des Spiels in einer `.ffpfs`, nennt das Protokoll sie. Die Absage bei Umlauten im Dateinamen sagt, welche Zielformate gehen.
- **Behoben:** Ein Abbild, das die Prüfung am Ende verwirft, heißt jetzt `….unfertig`. Vorher lag es in der Sammelkonvertierung und auf der Kommandozeile unter seinem normalen Namen da wie ein fertiges Ergebnis.
- **Behoben:** Aufgabe 5 auf der Kommandozeile endet mit dem Rückgabewert 5, wenn Quellen ausgelassen wurden, weil ihr Ergebnis so hieße wie ein anderes. Vorher meldete sie Erfolg.
- **Behoben:** Nach „Übergeben“ auf der Seite „PKG / FPKG“ stehen in UMWANDELN wieder deine eigenen Angaben. Vorher blieben Quelle, Ziel und Format der Übergabe stehen.
- **Behoben:** „Updates“ lässt sich sofort abbrechen, auch wenn ein Server nicht antwortet. Vorher dauerte das bis zu 20 Sekunden.
- **Behoben:** App Install prüft nach dem Hochladen die Größe. Eine nur halb gespeicherte Datei gilt nicht mehr als installiert.
- **Behoben:** Sicherheit: Der bisherige PS4-Entpacker schreibt nichts mehr außerhalb des Zielordners, auch wenn ein Paket das über seine Dateinamen verlangt. Die Vorschau einer `.ffpfsc` belegt mit gefälschten Angaben nicht mehr beliebig viel Speicher.
- **Behoben:** Zwei Programmfenster überschreiben sich weder Einstellungen noch Protokollzeilen noch Bilder und Titel der Bibliothek. Kann beim Umbenennen eines Spiels sein Packprofil nicht mit umziehen, sagt es das Programm.
- **Geändert:** Schneller: Die Suche in einer großen Bibliothek stockt beim Tippen nicht mehr, die Einstellungen, ein Designwechsel und der Diagnosebericht sind zügiger, und auf langsamen Laufwerken steht das Fenster beim Wählen der Quelle nicht mehr so lange.
- **Behoben:** „Ergebnis senden“ hat bei vielen Ergebnissen eine Rollfläche; vorher waren die unteren nicht zu sehen, aber angehakt. Vier weitere Fenster schließen mit Esc, und lange Ordnerpfade stehen überall linksbündig.
- **Behoben:** Kleiner Bildschirm mit 125 % (etwa 1366×768): In der Bibliothek fehlten Karten und Liste, auf der Seite „PKG / FPKG“ lag STARTEN unter dem Rand. Jetzt ist alles erreichbar; der Knopf „Ordner“ klappt in der Bibliothek die Scan-Ordner auf.
- **Behoben:** Bei einer einzelnen sehr großen Datei laufen Balken und Größe weiter mit. Eine Zieldatei, die noch wächst, zeigt nicht mehr „Rest: 0“.
- **Behoben:** Auch auf der Kommandozeile prüft das Programm bei einem Spielordner vorher, ob der Platz reicht. Antwortet OSFMount nicht, endet der Lauf nach 60 Sekunden mit einer Meldung, statt für immer zu warten.
- **Behoben:** Rückfragen und Auswahlfenster bekommen die Tastatur: Esc schließt sie, und Enter oder die Leertaste lösen nicht mehr den Knopf dahinter aus. Bei vielen Resten früherer Läufe bleiben „Behalten“ und „Entfernen“ sichtbar.
- **Geändert:** Das Programm sagt durchgehend „du“. Dazu berichtigte Texte: Kurzhilfe am Haken „PlayGo“, „AMPR EMU“ statt „APR-EMU“, Umlaute beim zstd-Packen und „1 Datei“ statt „1 Datei(en)“. Das Fenster „Updates“ und die MkPFS-Prüfung zeigen alles in der Sprache des Programms.

---

## v2.0.14 – 28.12.2026

- **Aktualisiert:** Dump Forge 0.7.2 → 0.7.3, am Rechner und auf der PS5. Pakete (`.pkg`) behalten jetzt die PlayGo-Aufteilung des Spiels, wenn der Dump dessen PlayGo-Tabellen enthält. Laut Dump Forge behebt das den schwarzen Bildschirm in „Uncharted: Legacy of Thieves“.
- **Aktualisiert:** Unsignierte Programme eines PS4-Spiels signiert jetzt Dump Forge beim Bau. Das PS4-Paket muss dafür nicht mehr ein zweites Mal geschrieben werden. Das Programm prüft das fertige Paket weiterhin.
- **Neu:** Das Protokoll sagt in der Sprache des Programms, ob ein Paket die PlayGo-Aufteilung des Spiels behält, und wenn nicht, warum.
- **Geändert:** Die Meldungen von Dump Forge erscheinen samt Gründen in der Sprache des Programms: Protokollzeilen, Prüfschritte, Fehler, Hinweise zur Quelle und Absagen. Englisch bleibt nur, was es noch nicht kennt.
- **Aktualisiert:** Kraken Mount 0.6.3 → 0.6.4: erkennt PS4-Spiele auch ohne `CUSA`-Kennung, „Abbrechen“ wirkt auch bei wartenden Installationen, es bleibt nicht mehr hängen, wenn der Installer der PS5 nicht antwortet, und kommt mit dem Ruhemodus zurecht.
- **Aktualisiert:** LibProsperoPkg 2.6.0 → 3.0.0, das Werkzeug hinter „PS4 & PS5 PKG lesen“. Die Anzeige bleibt gleich. Eine eigene `LibProsperoPkg.dll` im Ordner `libs` muss jetzt die Fassung 3.0.0 haben, sonst nimmt das Programm die mitgelieferte.
- **Aktualisiert:** kstuff-ng-p2k 1.05.2 → 1.06.2: eine Datei für Firmware 1.00 bis 14.42, sie wählt die passende Betriebsart selbst.
- **Aktualisiert:** ps5debug-NG 1.3.4 → 1.3.5 (laut Autor kein Neustart der Konsole mehr bei gekauften PS5-Spielen auf Firmware 14.42), Prospero Manager 1.2.1 → 1.2.2 und CheatRunner 0.18.1 → 0.18.2 (beide jetzt bis Firmware 14.42).
- **Aktualisiert:** garlic-savemgr 2.0.8 → 2.0.12: Sicherungen zu GarlicSaves, Spielstände der Gemeinschaft suchen, Oberfläche in 16 Sprachen. garlic-worker 1.7.13 → 1.7.15.
- **Aktualisiert:** ps5upload 14.0.10 → 14.0.14: Übertragungen laufen nach Verbindungsabbrüchen weiter, ein abgebrochener Dump auf ein Laufwerk der PS5 wird fortgesetzt.
- **Aktualisiert:** NeoEnabler 0.8.0 → 0.8.1 (Firmware 14.42; dort braucht er laut Autor ein eigenes ps-patch-system, das nicht beiliegt).
- **Behoben:** PKG / FPKG: STARTEN konnte das vorige Paket umwandeln, obwohl im Quellfeld schon ein anderes stand (eingetippt, noch nicht gelesen oder nicht lesbar). Jetzt startet nur, was im Feld steht.
- **Behoben:** „Quelle nach Erfolg löschen“ löscht ein Archiv nicht mehr, wenn darin weitere Spiele oder Dateien liegen, die nicht umgewandelt wurden. Die Quelle bleibt auch, wenn das Programm selbst warnt, dass das Paket so nicht läuft.
- **Behoben:** Umlaute und japanische Zeichen in Dateinamen kommen in `.ffpkg`-Abbildern und beim Entpacken von PS5-Paketen richtig an. Vorher waren die Namen verstümmelt, trotz Erfolgsmeldung. Geht das Zielformat damit nicht, sagt es das Programm vor dem Start.
- **Behoben:** Autoloader: Eine neu eingetippte PS5-Adresse gilt sofort. Vorher konnten „Holen“, „Schreiben“ und „Löschen“ noch die vorige Konsole treffen oder nach deren Dateiliste arbeiten. Die Fragen vor „Löschen“ und „Zurückspielen“ nennen jetzt die Konsole.
- **Behoben:** Endet eine Übertragung von der PS5 zu früh, gilt die gekürzte Datei nicht mehr als fertig und ersetzt keine gute Sicherung (Bibliothek, Autoloader). Auch der Y2JB Updater lässt keine halbe Datei mehr liegen.
- **Behoben:** „Herunterfahren nach Erfolg“ und der Neustart nach einem Wechsel von Anzeige oder Design brechen keine laufende Arbeit mehr ab (PKG / FPKG, Asset-Pack, PS4-Entpacker, Archive, Mitschnitt).
- **Behoben:** Nach einem Besuch im AMPR EMU Manager startete STARTEN in UMWANDELN die falsche Aufgabe, und eine in der Bibliothek mit „Konvertieren“ gewählte Quelle konnte aus dem Feld verschwinden.
- **Behoben:** PS4-Spiele: Das Programm bietet weder PlayGo noch Sonys PlayGo-Tabelle an, die es dort nicht gibt. Die Option „Backport-Bibliotheken weglassen“ lässt den Bau eines PS4-Pakets nicht mehr scheitern.
- **Behoben:** Das Fake-Signieren übersah eine zweite Startdatei im Spielordner, zum Beispiel in „Uncharted: Legacy of Thieves“.
- **Behoben:** Die Vorlage für den Ausgabenamen wirkt auch, wenn die Quelle ein Abbild ist. Beim Ziel `.pkg` bleiben Title-ID und Version auch bei langen Titeln im Namen.
- **Behoben:** Einstellungen: Mit der rechten Maustaste eingefügte Archiv-Passwörter und Ausgabenamen werden gespeichert.
- **Behoben:** Knöpfe 4 bis 8 in KONSOLE: Antwortet ein laufender Dienst einmal nicht sofort, sendet das Programm das Payload nicht mehr ein zweites Mal.
- **Behoben:** „App direkt installieren“: Nach „Prüfen“ geänderte Felder gelten. Vorher wurde die alte Adresse installiert.
- **Behoben:** Bibliothek: „Aktualisieren“ liest ein ersetztes Abbild neu ein, und ein PS4-Paket, das beim ersten Einlesen gesperrt war, fehlt nicht mehr auf Dauer.
- **Behoben:** Bibliothek: Ein Spiel, das gerade verarbeitet wird, lässt sich nicht mehr umbenennen oder verschieben, auch nicht über „Rückgängig“. Das Verschieben in den Ordner eines anderen Spiels lehnt das Programm ab.
- **Behoben:** Bibliothek mit PS5: „Spiel beenden“ meldet Erfolg erst, wenn das Spiel zu ist. Bei zwei Kopien eines Spiels zeigt nur die laufende „läuft“, und nach „Abbrechen“ der Suche bleibt kein „Verbinde …“ stehen.
- **Behoben:** Kommandozeile: `--temp` gilt auch für das Entpacken eines Archivs. `--ampr-action ampr_assetpack` setzt die AMPR-Bibliothek mit ein, die das Asset-Pack liest; vorher fehlte sie trotz Erfolgsmeldung.
- **Behoben:** Aufgabe 8 erkennt eine am Ende abgeschnittene `.ffpkg`.
- **Behoben:** „Abbrechen“ wirkt auch, während ein fertiges Paket oder Abbild ins Ziel kopiert wird (PKG / FPKG, Aufgaben 1 bis 6), und die Anzeige läuft dabei mit. Vorher lief die Kopie erst zu Ende.
- **Behoben:** Beim Entpacken einer `.ffpkg` mit Umlauten oder japanischen Zeichen in den Dateinamen behalten die Dateien das Datum aus dem Abbild. Vorher trugen sie die Uhrzeit des Entpackens.
- **Geändert:** Ein Teil eines geteilten Archivs (`spiel.7z.001`, `spiel.zip.001`) wird als Quelle in jeder Aufgabe mit dem Grund abgelehnt: zuerst mit 7-Zip entpacken, dann Spielordner oder Abbild daraus wählen. Vorher fehlte der Grund in Aufgabe 6.
- **Behoben:** „Quelle nach Erfolg löschen“ löscht bei einem mehrteiligen RAR-Archiv alle Teile; vorher blieben die übrigen liegen. Ein späterer Teil als Quelle wird mit Hinweis auf den ersten Teil abgelehnt.
- **Geändert:** Aufgabe 5: Liegen in einem Ordner nur Archive, nennt die Meldung den Grund. Archive nimmt die Aufgabe nur, wenn sie selbst als Quelle gewählt sind.
- **Behoben:** Läuft der alte PS4-Entpacker noch, fragt das Programm beim Beenden nach, statt ihn ohne Rückfrage abzubrechen.
- **Geändert:** Alle Designs sind besser lesbar: Schrift hebt sich von ihrer Fläche mindestens im Verhältnis 4,5:1 ab (bisher 2:1), auch in den Ansichten für Farbschwäche.
- **Geändert:** Ansicht für Achromatopsie in den Designs „Futuristisch“ und „Ruhig Graphit“: „Abbrechen“ und die anderen roten Knöpfe sind dort jetzt grau mit weißer Schrift statt weiß. Nur so bleiben Erfolgs- und Warntexte beide gut lesbar.
- **Neu:** Die Diagnose weist darauf hin, dass ihr Bericht Ordner dieses Rechners samt Benutzername und die Adresse der PS5 nennt. Vor dem Weitergeben durchsehen.
- **Geändert:** Die Platzprüfung rechnet genauer: Archive nach ihrer entpackten Größe und keine Arbeitskopien mehr, die es gar nicht gibt. Ein Ziel im Ordner des Spiels lehnt das Programm vor dem Start ab.
- **Geändert:** Sicherheit: Windows-Befehle und Python startet das Programm nur noch über ihren festen Pfad, nie eine gleichnamige Datei neben der EXE. Orbit Play startet ohne Adminrechte.
- **Behoben:** Viele Fehlermeldungen standen in jeder Sprache auf Deutsch (Downloads, Archive, „App direkt installieren“, Signieren, Vorabprüfung). Jetzt erscheinen sie in der gewählten Sprache.
- **Behoben:** KONSOLE im kleinen Fenster: Knopf 13 war nicht oder nur halb zu sehen. Nach einem Wechsel von Design oder Farbschwäche bleibt die offene Seite hervorgehoben.
- **Behoben:** Linux und macOS: Nach dem Schließen eines Werkzeugfensters konnte das Programm hängen bleiben. Auf dem Mac öffnet die rechte Maustaste jetzt das Menü des Hauptfensters.
- **Behoben:** Zeilen im Protokoll, die sich widersprachen (DLC, PlayGo, Prüfung des Asset-Packs), stimmen jetzt. Handbuch, FAQ und Anleitungen sind in allen Sprachen an rund 20 Stellen berichtigt.
- **Neu:** Wurde das Ändern eines Abbilds oder Pakets mit Dump Forge unterbrochen, fragt das Programm gleich nach STARTEN, ob Dump Forge die Datei wiederherstellen soll. Nach „Nein“ endet der Lauf als Abbruch, und ein älteres Ergebnis im Ziel bleibt liegen.
- **Neu:** Die Sammelkonvertierung stellt diese Frage vor dem Lauf, je Datei einmal. Nach „Nein“ überspringt sie die Datei und baut die übrigen; für Abbilder, die schon im Zielformat vorliegen, fragt sie nicht.
- **Neu:** Kommandozeile: Mit `--wiederherstellen` stellt Dump Forge ein solches Abbild vor dem Lauf wieder her. Ohne den Schalter lehnt das Programm es mit Grund ab und ändert nichts; ein älteres Ergebnis im Ziel bleibt liegen.
- **Neu:** Wiederhergestellt wird nicht, solange ein anderes Programm das Abbild verwendet oder es sich noch ändert, etwa weil Dump Forge noch daran arbeitet. Die Meldung nennt das Programm, soweit es sich feststellen lässt.
- **Neu:** Während Dump Forge wiederherstellt, steht ein kleines Fenster mit ABBRECHEN. Solange es offen ist, beginnt kein zweiter Start (Strg+B) und endet das Programm nicht (Strg+Q, Schließen); das Fenster kommt dann nach vorn.
- **Behoben:** Enthält ein Spielordner Verknüpfungen (Junctions) oder andere Einträge, die sich nicht umwandeln lassen, nennt die Meldung beim Lesen der Quelle jetzt auch diese Einträge. Vorher endete sie nach dem Doppelpunkt.
- **Geändert:** Spanisch, Italienisch und Französisch: 95 Texte der Oberfläche sprachlich berichtigt.

---

## v2.0.13 – 27.12.2026

- **Behoben:** Y2JB Updater: „Fassungen laden“ endete nach einer Prüfung im Fenster „Updates“ bis zu einer Stunde lang mit „Netzfehler (429)“. Ist GitHubs Grenze von 60 Anfragen je Stunde erreicht, liest das Programm die Liste jetzt von der GitHub-Webseite, die nicht mitzählt.
- **Behoben:** „Konsole & Payloads“: „Ausgewähltes starten“ meldete bei ShadowMount+, es liege keine Datei im Ordner „helloworld“, obwohl sie beiliegt. Jetzt sendet der Knopf sie. Läuft ShadowMount+ schon, sendet er nichts und sagt es.
- **Behoben:** Schloss sich ein Fenster kurz nach dem Öffnen (etwa der Hinweis der Knöpfe 4 bis 8 in KONSOLE), konnte danach gelegentlich eine Fehlermeldung im Protokoll stehen.
- **Behoben:** „Konsole & Payloads“: Jede Abfrage des laufenden GDB-Servers (gdbsrv) ließ auf der PS5 eine Endlosschleife zurück. Nach mehreren Abfragen hing die Oberfläche der PS5 und startete neu.
- **Behoben:** „Konsole & Payloads“: Webserver, ps-patch-system, PS4Mount, PatchDL, Disk Space Analyzer und PS5 Cleanup brauchen beim ersten Start bis zu 20 Sekunden. Das Programm wartet jetzt lange genug, statt eine Warnung zu melden.
- **Behoben:** „Konsole & Payloads“: Belegte ein anderes Programm wie PS5-Tools den Port 8090, galt Home Hider als laufend. Beim Starten nennt die Meldung jetzt auch nicht mehr fälschlich zftpd.
- **Geändert:** „Weboberfläche öffnen“ sagt bei ps5upload und Disk Space Analyzer dazu, welcher Schalter auf der PS5 an sein muss, damit die Seite am PC erscheint.
- **Aktualisiert:** BFpilot 0.5.1 → 0.5.2 (installiert Pakete direkt aus dem Netzwerk und von NTFS-Laufwerken, startet auf Firmware 14.23 bis 14.42). Seine Seite öffnet sich nur noch über die IP-Adresse oder einen kurzen Namen, nicht über Namen wie `ps5.fritz.box`.
- **Aktualisiert:** PS5 Cooling & System Center 2.17.5 → 2.17.6 (erkennt unvollständige PS4-Pakete vor der Installation, beim Kopieren von einem FTP-Server fehlen keine Ordner mehr ohne Meldung).
- **Aktualisiert:** ps5upload 14.0.8 → 14.0.10 (der Befehl „LED wieder an“ ist weg, weil er bei manchen Konsolen den Signalton abschaltet), PrefBar 0.4.1 → 0.4.2 (Firmware 14.00 bis 14.40 als Versuch), zftpd 1.8.0 → 1.8.1 (für die PS5 unverändert).
- **Aktualisiert:** ftpsrv 1.16.1 → 1.16.2 (Firmware 14.40 und 14.42, auch beim Entschlüsseln geschützter Dateien).
- **Aktualisiert:** kstuff-ng 1.05 → 1.06, jetzt zwei Dateien: `kstuff-ng_v1.06.elf` für Firmware bis 13.60 und `kstuff-ng_v1.06_14xx.elf` nur für Firmware 14.00 bis 14.42. Beide sind an Konsolen getestet. Keine prüft selbst, ob sie zur Firmware passt.

---

## v2.0.12 – 26.12.2026

- **Behoben:** Pakete (`.pkg`) aus PS4-Spielen starteten nicht (CE-100008-9), wenn die Programme des Spiels unsigniert waren. Das Programm signiert sie jetzt im fertigen Paket – in den Aufgaben 5 und 6, auf der Seite „PKG / FPKG“ und über die Kommandozeile.
- **Behoben:** Aufgaben 5 und 6: Ein fertiges PS4-Paket (`.pkg`) meldete das Programm am Ende als fehlgeschlagen, und vor dem Bau verlangte es eine `param.json`, die ein PS4-Paket nicht braucht.
- **Behoben:** Bei älteren PS4-Spielen erkannte das Programm eine unsignierte `eboot.bin` nicht. Sie wird jetzt gefunden und signiert.
- **Neu:** Vor dem Bau eines PS4-Pakets prüft das Programm Title-ID, Content-ID und die Versionsangaben in der `param.sfo`. Stimmt eine nicht (etwa `1.14` statt `01.14`), entsteht kein Paket, und das Protokoll nennt die falsche Angabe. Kraken Mount nimmt solche Pakete nicht an.
- **Geändert:** Unsignierte Kopien, die ein Dumper unter `decrypted/` ablegt, lösen keine Frage nach der Signatur mehr aus und kommen nicht mit ins PS4-Paket.
- **Geändert:** Bibliothek, Quelle „PS5“: Läuft statt ShadowMount+ Kraken Mount 0.6.3 oder neuer, zählen das `fakelib` des Backport-Ordners und das des Spiels ebenfalls zusammen. Setzt Kraken Mount bei einem Spielordner seine eigene AMPR EMU NG ein, steht das dabei.
- **Aktualisiert:** PS5 Cooling & System Center 2.17.3 → 2.17.5 (signiert unsignierte Programme von PS4-Spielen beim Konvertieren, Kraken Mount 0.6.3 ist dabei).
- **Aktualisiert:** ps5upload 14.0.3 → 14.0.8 (eine Änderung an einem offenen Spielstand geht beim Schließen nicht mehr verloren; laut Autor noch nicht an einer echten PS5 getestet).
- **Aktualisiert:** zftpd 1.7.2 → 1.8.0 (startet auf Firmware 14.xx, Downloads über die Weboberfläche brechen nicht mehr vorzeitig ab). Laut Autor kann das Entschlüsseln geschützter Dateien auf Firmware 14.xx die Konsole abstürzen lassen.
- **Aktualisiert:** ps5debug-NG 1.3.3 → 1.3.4 und WelcomeHubActivator 1.3.0 → 1.4.0 (beide jetzt bis Firmware 14.42), PatchDL 0.3.18 → 0.3.19 (kennt die Firmware 14.00 bis 14.42).
- **Aktualisiert:** nanoDNS 0.4 → 0.4a (Firmware 14.42; blockiert ab Werk jetzt auch Sonys Server für Spielpakete, eine vorhandene `nanodns.ini` bleibt unverändert).
- **Aktualisiert:** Linux Flasher 2.1.0 → 2.1.2 (lädt das neueste PS5-CachyOS-Abbild vom 26.12.2026).
- **Behoben:** Der Knopf „Updates“ hielt eine Fassung mit Buchstabe am Ende (nanoDNS 0.4a) für die vorhandene 0.4 und meldete sie als aktuell. Jetzt weist er auf den Unterschied hin.

---

## v2.0.11 – 25.12.2026

- **Geändert:** Die Karten der Bibliothek tragen nur noch die Knöpfe, die du dort brauchst: am Rechner „Kopieren“, „Verschieben“, „Konvertieren“ und „Pfad öffnen“, bei der PS5 „Am PC herunterladen“ und beim laufenden Spiel „Spiel beenden“.
- **Neu:** „Verschieben“ in der Bibliothek bringt ein Spiel am Rechner in einen anderen Ordner. Auf ein anderes Laufwerk wird kopiert und geprüft, erst danach wird das Original gelöscht. Überschrieben wird dabei nichts.
- **Neu:** Bibliothek, Quelle „PS5“: Die Adresse der PS5 kannst du von Hand eintragen („Verbinden“), etwa für eine zweite Konsole. „PS5 suchen“ sucht sie wie bisher im Netz.
- **Entfernt:** Starten, Löschen, Ein- und Aushängen, Kopieren und Konvertieren auf der Konsole, App-Dumper und Dateimanager in der Bibliothek. Du findest sie im PS5 Cooling & System Center (Knopf 5) und unter „Konsole & Payloads“.
- **Entfernt:** „App installieren …“ in der Bibliothek (eine Homebrew-App aus ihrem ZIP auf die PS5 bringen).
- **Behoben:** Die Bibliothek nannte bei Spielen mit Backport-Ordner nur dessen Einbauten. Läuft auf der PS5 ShadowMount+ 1.7beta14a oder neuer, zählt jetzt auch das `fakelib` des Spiels, samt AMPR EMU und PlayGo darin.
- **Geändert:** „Updates“ bietet für NP Fake Signin nichts Neueres mehr an; mitgeliefert bleibt die 1.4.
- **Aktualisiert:** PS5 Cooling & System Center 2.17.0 → 2.17.3 (behebt Fehler bei Spielen mit Backport-Ordner und bei Trophäen in Dumps von PS4-Spielen, passt zu ShadowMount+ 1.7beta14a).
- **Aktualisiert:** ps5upload 13.1.57 → 14.0.3 (große Übertragungen beginnen nach einem beschädigten Block nicht mehr von vorn; einige Neuerungen sind laut Autor noch nicht an einer echten PS5 getestet).
- **Aktualisiert:** Kraken Mount 0.6.2 → 0.6.3 (das `fakelib` eines Backports ergänzt jetzt das des Spiels, statt es zu ersetzen).
- **Aktualisiert:** Linux Flasher 2.0.0 → 2.1.0 (neuer Knopf „M2“ für Linux auf einer M.2) und PatchDL 0.3.17 → 0.3.18 (hält PS4-Updates zurück, für die deine Firmware zu alt ist).
- **Aktualisiert:** zftpd 1.7.1 → 1.7.2, PrefBar 0.4.0 → 0.4.1, garlic-worker 1.7.11 → 1.7.13, NP Fake Signin 1.3 → 1.4 und garlic-savemgr 2.0.8 (die letzten beiden als Neubau mit neuerem SDK).

---

## v2.0.10 – 24.12.2026

- **Geändert:** Die Bibliothek sieht jetzt aus wie der Bereich „Spiele“ im PS5 Cooling & System Center: dunkelblaue Karten mit Titelbild, Marken und denselben Knöpfen, dazu Suche, Sortierung und die Wahl zwischen Kacheln und Liste.
- **Geändert:** Die verlangte Firmware steht in der Bibliothek als Marke auf der Karte – gelb, wenn sie über der Firmware der Konsole liegt; bei einem Spiel mit Backport steht dort die Firmware, auf die es herabgesetzt ist.
- **Neu:** Bibliothek, Quelle „PS5“: Kopieren, Verschieben, Konvertieren, Löschen, Ein- und Aushängen und „Spiel beenden“ direkt auf der Konsole, ausgeführt vom PS5 Cooling & System Center (die App muss dort laufen; Fassung 2.17.0 liegt bei).
- **Neu:** Vor dem Kopieren, Verschieben, Konvertieren und Löschen zeigt das Programm die möglichen Ziele oder was gelöscht würde; gelöscht wird erst nach deinem Druck auf „Löschen“. Was nicht geht, ist gesperrt und nennt den Grund.
- **Neu:** „Konvertieren“ macht aus einem Abbild auf der Konsole auf Wunsch auch einen Dump-Ordner; das Abbild bleibt dabei liegen.
- **Geändert:** Bibliothek, Quelle „Rechner“: „AMPR & APR-EMU …“ öffnet bei einem Abbild den AMPR EMU Manager; bei einem Spielordner heißt der Knopf „LZ4-/zstd-Asset-Packs …“ und öffnet das Asset-Pack-Fenster mit dem Ordner schon eingetragen.
- **Behoben:** Eine zweite Startdatei im Hauptordner des Spiels (etwa `tllr-boot.bin` bei Uncharted: Legacy of Thieves) wanderte beim Packen für AMPR EMU in die Packs, obwohl die PS5 sie selbst vom Datenträger liest. Sie bleibt jetzt immer lose, auch mit eigenen Packregeln.
- **Aktualisiert:** Dump Forge 0.7.0 → 0.7.2, am PC und auf der PS5. PS4-Pakete, die du aus einem Spielordner oder Abbild baust, sind jetzt komprimiert (bei einem Spiel 1,9 statt 6,5 GB).
- **Aktualisiert:** Dump Forge leert kaputte Zusatzinhalt-Felder mancher PS4-Spiele; laut Dump Forge konnte ein Paket damit die Konsole nach der Installation ausschalten. **Baue PS4-Pakete aus älteren Fassungen deshalb neu**, statt sie zu installieren.
- **Behoben:** Die Liste der PS5-Updates zeigte auch Zusatzinhalte (DLC) als Updates des Spiels, bei Final Fantasy VII Remake elf von zwölf Einträgen. Jetzt stehen dort nur noch die Updates des Spiels.
- **Behoben:** Aufgabe 8 nannte ein vollständiges Abbild „abgeschnitten“, wenn ein fremdes Werkzeug die Nullen am Dateiende eingespart hatte. Fehlen wirklich Daten, meldet sie es weiterhin.
- **Behoben:** Bei sehr großen PS5-Paketen (rund 400 GB) blieb das SDK der Programme unbekannt, weil deren Beschreibung über der bisherigen Lesegrenze lag.
- **Behoben:** „Abbild bearbeiten“ konnte ein Abbild beschädigen – bei `.exfat` nach einem gescheiterten „Anwenden“, bei `.ffpkg` und `.ffpfs`, wenn ein Virenscanner die Sicherungsdatei festhielt. `.exfat` und `.ffpkg` prüft das Programm jetzt vor dem ersten Schreiben.
- **Behoben:** Aufgabe 8 ließ Abbilder mit zerstörtem Inhaltsverzeichnis als bestanden durchgehen (nur mit Hinweis, bei `.exfat` ganz ohne). Jetzt meldet sie „beschädigt“.
- **Behoben:** Die Reparatur des exFAT-Startbereichs hielt einen beschädigten Bereich für „bereits in Ordnung“ und spielte auch eine beschädigte Sicherung ein. Jetzt zählt die Prüfsumme.
- **Behoben:** BACKPORT behandelte die Sicherungen des Programms (`eboot.bin.orig` und ähnliche) wie Programme des Spiels und setzte auch sie herab – das unveränderte Original war dann weg.
- **Behoben:** Der Einbau von BACKPORT, DLC EMU und AMPR EMU brach mittendrin ab, wenn im Spielordner schreibgeschützte Dateien lagen (Dump von einem schreibgeschützten Datenträger). Auch die `param.json` wird jetzt ganz oder gar nicht geschrieben.
- **Behoben:** Ein zweites offenes Programmfenster konnte beim Aufräumen die Arbeitsordner des ersten löschen.
- **Behoben:** Aufgaben mit einem `.exfat` als Quelle ließen nach einem Fehler einen halb gefüllten Zielordner ohne Kennzeichnung zurück; er heißt jetzt `.unvollstaendig`. Lief das Kopierwerkzeug gar nicht erst, galt das als Erfolg.
- **Behoben:** Mehrere Fehler bei zstd-Asset-Packs: sehr lange Dateinamen ließen sich nicht entpacken, nach einem Abbruch blieben halbe Ordner oder Bänder liegen, leere Ordner fehlten, und die Prüfung sagte „Prüfsummen stimmen“ auch für Teile, die keine tragen.
- **Behoben:** Zwei Dateien, deren Namen sich nur in Groß- und Kleinschreibung unterscheiden, überschrieben sich unter Windows still – beim Holen von der Konsole, beim Entpacken von zstd-Packs und beim Umwandeln ohne Zwischenordner. Jetzt endet der Lauf mit einer Meldung.
- **Behoben:** Beim Holen ganzer Ordner von der Konsole riss die Verbindung ab, wenn die PS5 länger als zehn Sekunden für eine Antwort brauchte, und eine unvollständig angekommene Datei fiel nicht auf.
- **Behoben:** Ansicht der ShadowMount+-Einstellungen: Ein von `fakelib_mode` auf `fakelib_exclude` umgestellter Titel verlor seinen Eintrag, Suchpfade aus einem zweiten gleichnamigen Abschnitt ließen sich nicht ändern, und Kommentare gingen verloren.
- **Behoben:** Mit einem im System eingetragenen Proxy erreichte das Programm den Payload Manager, ShadowMount+ und PatchDL auf der Konsole nicht.
- **Behoben:** Seite „PKG / FPKG“: Wer einen Ordner und eine Datei daraus zugleich hinzufügte, bekam das Paket doppelt, und die Anzeige blieb danach stehen.
- **Behoben:** Seite „PKG / FPKG“: Bei einem PS4-Spielordner fehlten die Content ID und `{region}` im Ausgabenamen. Das gebaute Paket trug sie immer.
- **Behoben:** Das Entpacken großer PS5-Pakete (Seite „PKG / FPKG“, Aufgaben 5 und 6) lief auf einem einzigen Prozessorkern. Jetzt arbeiten mehrere zugleich, höchstens die Hälfte; von einer USB-Festplatte auf eine SSD dauerte es rund ein Fünftel weniger.
- **Behoben:** Seite „PKG / FPKG“: Nach der Auswahl eines großen PS5-Pakets las das Programm es mehrmals, und das Fenster ruckelte. Jetzt liest es das Paket nur einmal, und das SDK steht in weniger als einer Sekunde fest statt nach rund fünf.
- **Behoben:** Ein Favorit ohne offenen Port wurde nach einem Neustart der Konsole nicht wieder von selbst gesendet, und ein laufendes Spiel wurde nicht erkannt, wenn in den Einstellungen ein anderer FTP-Port stand.
- **Behoben:** Beim Programmstart hielt das Programm ein beendetes Spiel für ein laufendes und sendete nichts von selbst, wenn die PS5 dessen Ordner unter `/mnt/sandbox` stehen ließ. Jetzt zählt nur ein Titel, dessen Programm dort eingehängt ist.
- **Behoben:** Einen Neustart der PS5 erkannte das Programm nicht, wenn ein Autoloader den ELF-Loader schon geladen hatte. Jetzt liest es die Startzeit der Konsole über den FTP-Server und schickt Favoriten danach wieder von selbst.
- **Behoben:** Das erste „Abbrechen“ nach dem Programmstart ließ gut eine Sekunde auf sich warten, auf einem ausgelasteten Rechner bis zu zwölf. Die Suche nach Unterprozessen, die das verursachte, dauert jetzt nur noch 0,01 s.
- **Behoben:** Bibliothek, „Umbenennen“: Teile eines geteilten Pakets (`_0`, `_1`, `_sc`) bleiben zusammen, ein eigenes Packprofil zieht mit um, und was die laufende Aufgabe benutzt, wird nicht umbenannt. Ungewöhnliche Zeichen im Titel brechen den Lauf nicht mehr ab.
- **Behoben:** Bibliothek, Suche: Ein Titel mit einem beschädigten Zeichen ließ die Liste dauerhaft leer, Ordner namens `Media` wurden übergangen, Spiele in verschachtelten Suchordnern doppelt gezeigt, und ein kurz gesperrtes Abbild blieb bis zu 90 Tage ohne Titelbild.
- **Behoben:** Eine neu angelegte `param.json` konnte aus dem Online-Nachschlag die Content-ID eines anderen Spiels bekommen. Und ein falsch geschriebenes Feld (`conceptId` als Zahl) führt nicht mehr dazu, dass die ganze Datei ersetzt wird.
- **Behoben:** „Quelle nach Erfolg löschen“ schützt jetzt auch Benutzerordner in OneDrive und mit Namen anderer Sprachen. Geht eine Quelle nicht ganz weg, steht der Grund im Protokoll.
- **Behoben:** Kommandozeile: `--source ""` arbeitete still im aktuellen Ordner und wird jetzt abgewiesen, ebenso eine unbrauchbare Vorlage bei `--ausgabename`. `--temp` gilt nur noch für den einen Lauf.
- **Neu:** Lassen sich die Einstellungen nicht speichern, steht das einmal im Protokoll. „PKG zusammenfügen“ warnt, wenn der Teil `_sc` fehlt.
- **Neu:** KLOG erklärt jetzt auch den Fehler `0x80B21104` (`CE-107872-5`): Auf dem Ziellaufwerk ist zu wenig Platz für das Paket frei. Die FAQ nennt ihn ebenfalls, mit dem Platzbedarf.
- **Neu:** Aufgabe 5 schreibt den Prüfbericht je Spiel jetzt wie Aufgabe 6, auch beim Ziel `.pkg`.
- **Neu:** kstuff-ng-p2k 1.05.2 von Pharaoh2k liegt bei und wird über „Updates“ aktuell gehalten.
- **Aktualisiert:** Kraken Mount 0.5.1 → 0.6.2 (eine laufende Homebrew schaltet die Konsole beim Schließen nicht mehr aus; laut Autor auch für Firmware bis 14.42).
- **Aktualisiert:** PS5 Cooling & System Center 2.14.0 → 2.17.0, ps5upload 13.1.45 → 13.1.57 und PS5 Cleanup 1.8 → 1.9 (Sichern und Wiederherstellen, Trophäen einzelner PS4-Spiele, vier neue Sprachen).
- **Aktualisiert:** Linux Flasher 1.6.5 → 2.0.0, PoorDS4 0.2.0 → 0.3.0, garlic-savemgr 2.0.6 → 2.0.8, garlic-worker (Stand 23.12.2026; die Fassung vom 18.12. weist der Server als veraltet ab) und WelcomeHubActivator 1.2.0 → 1.3.0.
- **Aktualisiert:** BFpilot 0.5.0 → 0.5.1, jetzt die unveränderte Freigabe des Autors mit Deutsch, Französisch, Italienisch und neu Arabisch. Dazu kommen FTP- und WebDAV-Freigaben, NTFS-Laufwerke (nur lesen) und das Fortsetzen abgebrochener Übertragungen.
- **Geändert:** Die Seite von BFpilot startet auf Englisch, nicht mehr in der Sprache des Browsers. Umstellen: „Settings → Language“. Pakete, Payloads, Speicher und Lüfter schaltest du unter „Settings → Features“ ein.
- **Aktualisiert:** ShadowMount+ 1.7beta12 → 1.7beta14a (Firmware 14.00 bis 14.42; alle Pakete eines Ordners auf einmal installieren; ein `fakelib` im Backport-Ordner und eines im Spiel werden zusammengelegt, bei gleichem Dateinamen zählt der Backport-Ordner).
- **Aktualisiert:** ftpsrv 1.16 → 1.16.1 (Firmware 14.00 bis 14.23, Übertragung überarbeitet) und Web File Manager 1.17 → 1.18 (Firmware bis 14.42, Herunterladen als TAR zuverlässiger, Fehler bei Dateinamen mit Sonderzeichen behoben).
- **Behoben:** „Updates“ meldete für ShadowMount+ „unklar“, weil der Autor inzwischen Fassungen mit einem Buchstaben am Ende veröffentlicht (1.7beta14a) und eine Freigabe die Marke „1.17beta13b“ statt 1.7beta13b trägt. Das Programm ordnet beides jetzt richtig ein.

## v2.0.9 – 19.12.2026

- **Neu:** Haken „Beim Programmstart mit der PS5 verbinden“ auf „Konsole & Payloads“: Ohne ihn sucht das Programm von selbst keine PS5, lädt keinen ELF-Loader und sendet nichts – weder beim Start noch auf Knopf 1. Sinnvoll, wenn auf der Konsole gerade ein Spiel läuft.
- **Geändert:** Beim Verbinden nimmt das Programm immer den neuesten vorhandenen ELF-Loader – auch eine über „Updates“ geholte neuere Fassung, nicht mehr nur die mitgelieferte.
- **Geändert:** Läuft beim Programmstart ein Spiel auf der PS5, sendet das Programm nichts von selbst – weder ELF-Loader noch Favoriten. Erkannt wird es an seinem Ordner unter `/mnt/sandbox`, den der FTP-Server zeigt (die Suchantwort der PS5 nennt es nicht). Die Knöpfe der Seite senden weiter.
- **Geändert:** Die Suche nach einer neueren Fassung des Programms läuft jetzt bei jedem Programmstart statt höchstens einmal am Tag. Eine Freigabe, die nach der letzten Suche erschien, meldete der Start sonst erst am nächsten Tag – der Knopf in den Einstellungen fand sie sofort.
- **Aktualisiert:** Dump Forge 0.6.4 → 0.7.0, die Konsolen-ELF wieder mit der neuesten AMPR EMU NG (0.5.4). Forge liest jetzt auch PS4-Pakete; das Programm führt sie weiter über seine eigenen PS4-Werkzeuge.
- **Aktualisiert:** AMPR EMU NG 0.5.3 → 0.5.4 (Ghost of Tsushima Director's Cut blieb als FPKG schwarz). Abbilder, die das Programm mit Dump Forge baut, bekommen jetzt die 0.5.4 statt der 0.5.1, die Forge mitbringt – am PC wie in der Konsolen-ELF; sie ist auch die Vorgabe für zstd.
- **Aktualisiert:** ps5upload 13.1.40 → 13.1.45 (Änderungen in den Apps am Rechner und Telefon; Helfer auf der PS5 mit derselben Bedienung).
- **Geändert:** Eine früher gespeicherte Adresse der PS5 bekommt beim Verbinden zuerst nur die PS5-typischen Ports und die übrigen erst, wenn dort die PS5 antwortet – so geht keine Webanfrage mehr an einen Netzdrucker, der inzwischen unter der alten Adresse steht.
- **Geändert:** Ein Favorit, der beim Programmstart an die PS5 ging und dessen Port danach vom PC aus zu blieb, geht beim nächsten Start nicht noch einmal von selbst hinaus; „Favoriten senden“ schickt ihn weiter, nach einem Neustart der Konsole geht er wieder von selbst.
- **Geändert:** Beim Beenden hängt das Programm mehrere eingehängte `.ffpkg` gleichzeitig aus, zusammen höchstens etwa 25 Sekunden; bisher nacheinander, bis zu 35 Sekunden je Laufwerk, wenn das Aushängen hakte.
- **Behoben:** Mit Administratorrechten konnte das Programm beim Schließen eines Fensters ohne Meldung verschwinden – ein harter Abbruch in der Dateiablage per Ziehen. Die Ablage ruft die Oberfläche jetzt nur noch im Takt des Hauptfensters.
- **Behoben:** Stockte die Leitung beim Senden eines Dienstes 3 Sekunden, brach der Versand ab und der Loader bekam ein halbes Payload. Gesendet wird jetzt mit 30 Sekunden Geduld je Schritt.
- **Behoben:** Vor dem Senden eines Favoriten von selbst fragt das Programm dessen Port noch einmal, bei ftpsrv und klogsrv auch den eingestellten. Ein laufender Dienst geht so nicht doppelt hinaus.

## v2.0.8 – 18.12.2026

- **Neu:** Knopf 13 „Orbit-Play-PS5“ unter KONSOLE: schickt den Orbit-Play-Helfer an die PS5, zeigt den Vertrauenscode und lädt die Desktop-App für dein System herunter, geprüft und mit Fortschrittsanzeige auch beim Einrichten; dazu eine eigene Anleitung in fünf Sprachen.
- **Neu:** „Konsole & Payloads“ führt den Orbit-Play-Helfer mit Port 34179 in der Liste der Dienste.
- **Neu:** Orbit Play bittet vor dem Ersetzen der portablen Windows- oder der macOS-App ums Beenden, wenn sie läuft, findet die App auch ohne Startmenü-Eintrag, meldet abgebrochene Setups, gesperrte Ordner und eine nicht zum Helfer passende Fassung und räumt halbe Downloads selbst auf.
- **Neu:** Beim Zielformat `.pkg` (Aufgaben 5 und 6, Seite PKG / FPKG) stehen Kompressionsstufe, Worker und Prüfung des Pakets jetzt direkt in der Zeile neben ZIELFORMAT statt nur in den Optionen; Felder ohne Wirkung auf das Paket sind dort ausgeblendet.
- **Geändert:** Aufgaben und Ansichten wechseln schneller: Das Bild der linken Leiste wird je Fenstergröße nur noch einmal umgerechnet statt bei jedem Wechsel (gemessen: von KONSOLE zurück zu UMWANDELN rund 0,15 statt 0,7 Sekunden).
- **Behoben:** Ohne gespeicherte Kompressionsstufe zeigte die Seite PKG / FPKG „9 – Maximal“, packte Abbilder aber mit Stufe 6; jetzt gilt die angezeigte Stufe.
- **Behoben:** Beim Zielformat `.pkg` stand im Protokoll „Eingebaut wird in diesem Lauf: AMPR EMU, PlayGo“ und gleich danach, dass der Einbau beim Paket nicht wirkt; die erste Zeile entfällt dort.
- **Neu:** Aus dem Quelltext gestartet zeigen `--help` und `--version` Schalter und Fassung sofort an; bisher fragte das Programm dafür nach Administratorrechten und öffnete das Fenster.
- **Behoben:** Ein Paket (.pkg, PS4 oder PS5) als Quelle hängte die Title-ID immer an den Namen an, auch mit der Vorlage `{name}`; jetzt steht `{name}` dort für den Spieltitel ohne ID, und wer die ID möchte, nimmt `{title} [{title_id}]`.
- **Geändert:** Ergäbe ein Paket in einer Sammelkonvertierung mit `{name}` denselben Namen wie eine andere Quelle (ein zweites Paket, ein Spielordner oder ein Abbild), behält es die Title-ID; Pakete, die nicht gebaut werden (DLC, Retail), zählen dabei nicht mit.
- **Geändert:** Die Frage vor dem Überschreiben einer gleichnamigen Datei nennt jetzt die Title-IDs der vorhandenen Datei und der Quelle und warnt bei einem anderen Spiel (dann mit „Nein“ vorbelegt) – etwa der anderen Regionsfassung eines Pakets, die mit `{name}` denselben Namen bekam.
- **Neu:** Bekommt ein Paket weniger PlayGo-Chunks, als das Spiel nutzt (an der Konsole wartete es dann auf einen „Download“), warnt das Protokoll nach dem Bau; die FAQ erklärt das und rät, Pakete aus Fassungen bis 2.0.5 mit nur einem Chunk neu zu bauen.
- **Behoben:** Beim Paketbau meldete der Bericht für ein Spiel ohne eigene PlayGo-Tabelle „nichts nötig“, obwohl das Paket dann nur einen Chunk bekommt und das Spiel an der Konsole auf einen „Download“ warten kann; jetzt rät dort ein Hinweis zu Ordner oder Abbild.
- **Neu:** Fehlt einem Spiel die PlayGo-Tabelle, fragt der Paketbau (PKG / FPKG, Aufgaben 5 und 6) einmal je Lauf, ob Dump Forge sie von Sonys Update-Server holen soll (nur Fassungen aus Sonys Update-Liste, meist die neueste), vorbelegt ist „Nein“, ohne Fenster (`--cli`) wird nichts geholt.
- **Behoben:** Der AMPR-Mitschnitt-Assistent sagt jetzt vor dem ersten Durchlauf, wenn dein Titel nichts aufzeichnen kann (Unity oder ohne libSceAmpr), statt dich bis zu fünf Durchläufe spielen zu lassen.
- **Behoben:** Fehlt nach dem Spielen nur die Aufnahme, meldet der Mitschnitt-Assistent, dass der Emulator lief, statt „wahrscheinlich läuft das Spiel noch“.
- **Geändert:** Beim Packen ohne Originale verweist das Programm bei Unity-Titeln nicht mehr auf ein Profil aus Konsolen-Mitschnitten – bei ihnen entsteht keines.
- **Behoben:** Im LZ4-Asset-Pack trug die Meldung „nichts zu packen“ die Marke des zstd-Wegs; jetzt steht dort [AMPR-PACK].
- **Geändert:** Die Seite PKG / FPKG folgt jetzt ebenfalls der Vorlage für den Ausgabenamen; nur der Ordner beim Extrahieren heißt weiter „Titel [PPSA…]“.
- **Behoben:** Unter Linux legt das Programm Handbuch, FAQ und Anleitungen vor dem Öffnen in den Ordner `~/PS5ImageConverterPro/Hilfe`, damit sie auch ein Snap-Browser wie der Firefox von Ubuntu findet; aus dem Temp-Ordner konnte er sie nicht lesen.
- **Geändert:** Die Suchen beim Start nach einer neuen Fassung des Programms und nach AMPR EMU NG laufen einmal je Kalendertag statt frühestens 24 Stunden nach der letzten Suche.
- **Behoben:** Ein PS5-Paket mit Einbau, umgewandelt zu .exfat, .ffpfs oder .ffpfsc, hieß weiter „Titel [PPSA…]“, während die Frage vor dem Überschreiben einen anderen Namen prüfte; eine vorhandene Datei wurde dann ohne Rückfrage ersetzt.
- **Behoben:** BACKPORT las Bibliotheken ab der 65. Stelle der Importliste nicht; Systemmodule wie SceShellCore haben bis zu 77.
- **Geändert:** Der Mitschnitt-Assistent sucht libSceAmpr auch in den Modulen neben der eboot.bin und erkennt Unity erst an zwei Merkmalen.
- **Behoben:** Auf der Befehlszeile (`--cli`) stehen jede Rückfrage und ihre automatische Antwort in der Ausgabe; ohne `--yes` endete ein Lauf bisher mit Rückgabe 1 ohne Grund, etwa wenn die Vorprüfung wenig freien Arbeitsspeicher meldete.
- **Behoben:** Auf der Befehlszeile sendet das Programm das Ergebnis nicht mehr an die PS5, auch wenn im Fenster „Ergebnis nach erfolgreichem Abschluss an PS5 senden“ angehakt ist; mit `--quiet` steht der Grund einer Ablehnung jetzt auf stderr.
- **Behoben:** Ein Zielformat, das die Aufgabe nicht kennt, ist auf der Befehlszeile jetzt ein Eingabefehler (Rückgabe 2); bisher baute `--task 1 --format pkg` eine .ffpfsc, nannte einen falschen Grund und meldete Erfolg.
- **Behoben:** Änderst du den Spielordner zwischen zwei Paketbauten, zählt jetzt der neue Stand; bisher fragte das Programm weiter nach der PlayGo-Tabelle, obwohl sie inzwischen im Ordner lag.
- **Behoben:** Bei einem .pkg als Quelle widersprach sich das Programm bei PlayGo: Aufgabe 7 sagte „nicht nötig“, Aufgabe 1 fragte trotzdem. Jetzt zählt die Angabe des Spiels, ein automatischer Haken gilt auch in Aufgabe 1, und Dateien aus dem Paketbau nennt das Protokoll so.
- **Behoben:** Gelang eine andere Aufgabe, während die Seite PKG / FPKG noch entpackte, hielt die Seite das für ihre Umwandlung und löschte auf Wunsch das Paket, obwohl kein Abbild entstanden war; jetzt startet so lange nichts anderes, und nur der eigene Lauf zählt.
- **Behoben:** „Herunterfahren nach Erfolg“ fiel nach einer Umwandlung über die Seite PKG / FPKG ohne Meldung aus, wenn das Programm danach noch das Paket oder den Arbeitsordner löschte.
- **Behoben:** Bei einem `.ffpfs`, in dem das Abbild noch einmal eingepackt ist, hieß es zu AMPR EMU, PlayGo und DLC „nicht nötig“, obwohl niemand ins Spiel gesehen hatte; jetzt steht dort, dass es sich nicht sagen lässt.
- **Behoben:** „Nur Index neu bauen“ im AMPR EMU Manager hielt jeden aus einem .pkg entpackten Ordner für einen APR-Titel und legte AMPR EMU dazu; bindet das Spiel libSceAmpr gar nicht ein, fragt das Programm jetzt.
- **Behoben:** Bei 100 % Windows-Skalierung bleibt das Protokoll der PKG-Seite auch auf niedrigen Bildschirmen (1280 × 1024, 1600 × 900) lesbar, und in der spanischen Oberfläche steht die höchste Packstufe ganz im Feld.
- **Behoben:** Der Y2JB Updater nutzt den FTP-Port aus den Einstellungen, den das Programm eben geprüft hat, statt mehrere Ports durchzuprobieren.
- **Behoben:** Ein mit Administratorrechten entpacktes `.ffpkg` hinterließ schreibgeschützte Dateien, sodass AMPR EMU und Asset-Packs dort mit „Zugriff verweigert“ scheiterten; neue Ordner sind nicht mehr schreibgeschützt, und in schon entpackte baut das Programm trotzdem ein.
- **Behoben:** Wurde das Programm beendet, während es für Titel und Bild gerade ein `.ffpkg` als Laufwerk eingehängt hatte, blieb das Laufwerk stehen, und die Datei war bis zum Neustart gesperrt. Jetzt hängt das Programm es beim Beenden aus.
- **Aktualisiert:** Dump Forge 0.6.3 → 0.6.4, die Konsolen-ELF mit AMPR EMU NG 0.5.3.
- **Aktualisiert:** Kraken Mount 0.4.5 → 0.5.1 (nimmt jetzt auch PS4-Spiele an, auch von der M.2-SSD, bringt AMPR EMU NG 0.5.3 mit; Handbuch und FAQ nennen das), PS5Upload 13.1.29 → 13.1.40, PS5 Cooling & System Center – Pro 2.11.0 → 2.14.0 und PS5 Cleanup 1.7 → 1.8.
- **Aktualisiert:** Web File Manager 1.16 → 1.17 (setzt abgebrochene Übertragungen fort), kstuff-ng 1.04 → 1.05, PrefBar 0.3.1 → 0.4.0 (legt beim Start eine Kachel im Medienbereich an) und ftpsrv 0.22 → 0.23.
- **Aktualisiert:** Garlic SaveMgr 2.0.4 → 2.0.6 (nimmt ZIP-Archive mit mehreren Spielständen an) und PatchDL 0.3.15 → 0.3.17.

---

## v2.0.7 – 10.12.2026

- **Geändert:** Die Seite PKG / FPKG stellt das Fenster auf eine Mindestgröße, sodass dort in der Regel nichts mehr gerollt werden muss.
- **Behoben:** Abgeschnittene Elemente, deutsch gebliebene Texte in den anderen Sprachen und mehrere Abbruch- und Fehlerwege.
- **Behoben:** Die Updatesuche in der Spiel-Info zeigt ihre Schlussmeldung auch ohne Treffer, und unter Linux und macOS gilt ein abgebrochener Lauf nicht mehr als gelungen.
- **Aktualisiert:** Dump Forge 0.6.2 → 0.6.3, AMPR EMU NG 0.5.2 → 0.5.3, PS5Upload 13.1.6 → 13.1.29, PS5 Cooling & System Center – Pro 2.5.4 → 2.11.0, Kraken Mount 0.4.4 → 0.4.5, PS5 Cleanup 1.5 → 1.7, garlic-worker 1.7.5 → 1.7.9 und PatchDL 0.3.13 → 0.3.15.
- **Aktualisiert:** WebKit Autoloader 0.9.0, Web File Manager 1.16, Garlic SaveMgr 2.0.4, Garlic Worker, NeoEnabler 0.8.0, ps5-exporter 0.3.2, Unified Autoloader 0.1.8, PS Patch System und Systemsprache Deutsch 0.4.
- **Entfernt:** OnionHEN 1.0.0-beta2; mitgeliefert ist nur noch OnionHEN 0.9.0, und „Updates“ bietet dafür nichts Neueres an.

---

## v2.0.6 – 05.12.2026

- **Neu:** Das Programm sucht beim Start einmal am Tag auf GitHub nach einer neueren Fassung von sich selbst und bietet sie nach deiner Bestätigung zum Herunterladen an; abschaltbar in den Einstellungen unter „NEUE FASSUNG DIESES PROGRAMMS“.
- **Neu:** Abbilder, die Dump Forge baut, bekommen die neueste AMPR EMU NG aus dem Versionsspeicher statt der, die Dump Forge mitbringt.
- **Geändert:** Der Start eines Titels auf der PS5 liest das Kernel-Protokoll der Konsole und sagt, ob er wirklich gestartet ist oder mit welchem Code die Konsole ihn abgelehnt hat; die Bibliothek kennzeichnet angemeldete Titel ohne erreichbare Quelle mit „Ohne Quelle“.
- **Geändert:** Ab Firmware 12 urteilen BACKPORT und Bibliothek nach dem SDK der Programme eines Spiels; eine höhere Firmware in der param.json erscheint nur noch als Hinweis.
- **Behoben:** Schrift auf hellen Hintergrundbildern bleibt lesbar, und beim Fortsetzen eines PS4-Updates wird jedes schon geladene Teil nachgeprüft.
- **Aktualisiert:** Dump Forge 0.6.1 → 0.6.2, AMPR EMU NG 0.5.1 → 0.5.2, Payload Manager 0.6.5 → 0.6.6, PS5Upload 13.1.1 → 13.1.6, PS5 Cooling & System Center – Pro 2.5.3 → 2.5.4, PS5 Cleanup 1.4 → 1.5, kstuff-ng 1.03 → 1.04 und PS5 Disk Space Analyzer 1.6.1 → 1.6.2.

---

## v2.0.5 – 04.12.2026

- **Behoben:** Die ShadowMount+-Dateien config.ini und profiles.ini kommen nach dem Bearbeiten Byte für Byte zurück, auch im Format 2, mit Byte-Order-Mark oder nicht in UTF-8 gespeichert, und das Programm liest die Datei direkt vor dem Schreiben noch einmal nach.
- **Behoben:** BACKPORT erkennt PS4-Spiele an der eboot.bin und baut im Zweifel keinen Backport ein, sondern sagt es; dazu viele Korrekturen aus einer Gesamtprüfung, darunter die Fehlermeldungen des Abbild-Editors in allen fünf Sprachen.
- **Neu:** 13 weitere Payloads bei „Konsole & Payloads“ (u. a. kstuff-ng, LiveShell, PS5Save, ps5-smbd und etaHEN, dazu OnionHEN 1.0.0-beta2 neben 0.9.0); „Updates“ prüft sie über den Payload-Spiegel von itsPLK.
- **Aktualisiert:** Kraken Mount 0.4.3 → 0.4.4, PS5Upload 13.0.16 → 13.1.1 und PS5 Cooling & System Center – Pro 2.3.2 → 2.5.3.

---

## v2.0.4 – 02.12.2026

- **Behoben:** Ein PS4-Spiel in einem Abbild startete an der Konsole nicht ohne eine param.json neben der param.sfo; das Programm prüft sie jetzt und bietet beim Bauen und in Aufgabe 8 an, sie anzulegen, zu ergänzen oder zu ersetzen (Befehlszeile: --param-json-reparieren).
- **Behoben:** Direkt-Downloads mischen nicht mehr zwei Fassungen eines Pakets unter demselben Dateinamen, und „Updates“ fragt eine Quelle innerhalb der Stunde nicht erneut (GitHub zählt auch Antworten „unverändert“ gegen sein Limit).
- **Behoben:** Die Sammelkonvertierung von Ordner zu Ordner konnte einen falschen Zielordner löschen, und das Beenden des Programms konnte ein fertiges Ergebnis löschen, wenn ein Elternordner des Ziels mit „ps5conv_“ begann.
- **Behoben:** Das Fortsetzen von Aufgabe 2 nach „Dump unvollständig“ baute ein halbes Spiel; der Zwischenstand trägt jetzt die Quelle und das Ergebnis der Vollständigkeitsprüfung.
- **Behoben:** Die Leser für PFS-, UFS2- und exFAT-Abbilder sind gegen unplausible Größen und Namen gehärtet, und Aufgabe 8 meldet einen Fehler in der param.json als FAILED statt als Warnung.
- **Geändert:** Quelle und Ziel dürfen mit jedem Einbau im selben Format sein, auch AMPR EMU in der Methode Normal; mit Adminrechten lädt und füllt das Programm nachinstallierte Pakete aus dem Einstellungsordner nicht mehr.
- **Aktualisiert:** PS5Upload 13.0.13 → 13.0.16 und PS5 Cooling & System Center – Pro 2.3.0 → 2.3.2.

---

## v2.0.3 – 30.11.2026

- **Behoben:** BACKPORT legt bei einem PS4-Spiel keine PS5-Ersatzbibliotheken mehr an und sagt stattdessen, ob für die Zielfirmware überhaupt ein Backport nötig wäre.
- **Behoben:** Der Backport-Ordner bekommt nur noch die Ersatzbibliotheken, die die gewählte Zielfirmware braucht, statt immer den vollen Satz.
- **Aktualisiert:** Kraken Mount 0.4.2 → 0.4.3 (mit Lüftersteuerung) und Dump Forge 0.6.0 → 0.6.1 samt Befehlszeile (baut auf Wunsch je Zusatzinhalt ein eigenes Paket).
- **Aktualisiert:** PS5Upload 13.0.5 → 13.0.13, Payload Manager 0.6.4 → 0.6.5, PS5 Cooling & System Center – Pro 1.99.0 → 2.3.0, PS5 Cleanup 1.3 → 1.4 und ps5debug-NG 1.3.2 → 1.3.3.
---

## v2.0.2 – 29.11.2026

- **Behoben:** Nach einem BACKPORT für Firmware 4 bis 6 stürzten manche Spiele beim Start ab, weil eine benötigte Ersatzbibliothek fehlte; das Programm wählt jetzt auch die Bibliotheken, die andere Ersatzbibliotheken selbst brauchen (an Valheim auf FW 4.03 gemessen).
- **Behoben:** Neuere Unity-Spiele blieben nach einem BACKPORT für Firmware 4 oder 5 ohne Fehlermeldung im schwarzen Bild hängen (an Valheim auf FW 4.03 gemessen).
- **Behoben:** Neuere Unity-Spiele nahmen nach einem BACKPORT für Firmware 4 bis 6 keinen Controller an und baten, ihn anzuschließen; jetzt funktionieren Steuerung und Vibration (an Valheim auf FW 4.03 gemessen).
- **Geändert:** Will ein Spiel nach einem BACKPORT für Firmware 4 bis 6 den PlayStation Store öffnen, den diese Firmware so noch nicht kennt, erfährt es jetzt, dass das nicht geht, statt auf einen Dialog zu warten, der nie erscheint.

- **Neu:** Sammelkonvertierung und AIO Konvertierung nehmen PS4- und PS5-Pakete (.pkg) als Quelle – Basis und Updates eines PS4-Spiels werden zu einem Spiel gebündelt – und bauen aus Spielordnern und Abbildern auch ein PS5-Paket (.pkg).
- **Behoben:** Das über FILEZILLA gestartete FileZilla nimmt wieder Dateien und Ordner an, die aus dem Explorer hineingezogen werden; es läuft jetzt ohne die Adminrechte des Programms.
- **Behoben:** Pakete und Abbilder, die die Seite „PKG / FPKG“ mit Dump Forge baut, bekamen eine Rechteliste, die den angemeldeten Nutzer ausschloss; sie erben jetzt die Rechte des Zielordners.
- **Behoben:** Ein PS4-Paket mit „PPSA“ oder „PPSS“ im Namensteil der Content-ID (etwa PPSSPP) galt als PS5-Metadatenpaket.
- **Behoben:** Abbrechen beim Bau eines zstd-Packs greift sofort statt erst nach der laufenden Datei, und „Updates“ meldet eine nicht lesbare neuere Freigabe als unklar statt als aktuell.
- **Behoben:** Ein fremdes Abbild mit Pfadzeichen in Dateinamen konnte beim Entpacken außerhalb des Zielordners schreiben; solche Abbilder werden jetzt abgelehnt.
- **Behoben:** Ein vorhandenes Ergebnis wird erst nach den Rückfragen ersetzt – wer dort ablehnt oder abbricht, behält es.
- **Behoben:** Mit Adminrechten startet der WebKit-Host nur noch als geprüfte Kopie und ein heruntergeladener Installer nur mit gültiger Signatur.
- **Behoben:** Weitere Fehler aus einer Gesamtprüfung, unter anderem beim Lesen der Autoloader-Liste, in „ABBILD BEARBEITEN“, auf der Seite „PKG / FPKG“, beim Senden nach Erfolg und an Port 8888 (zftpd oder Web-Dateimanager).
- **Geändert:** Ein Paket aus Dump Forge 0.6.0 trägt keine AMPR-Laufzeit mehr (Kraken Mount bringt sie mit); beim Umwandeln setzt Forge ampr-emu-ng ein, und die Rückfrage vor dem Bau sagt das.
- **Geändert:** Ohne gewählte Fassung richtet sich AMPR EMU nach den Packs im Spiel: ohne Packs die neueste normale, bei LZ4-Packs die neueste pack-fähige, bei zstd-Pack die neueste NG-Fassung.
- **Geändert:** Knopf 5 der KONSOLE-Leiste heißt jetzt „Cooling & System Center - Pro“.
- **Aktualisiert:** BFpilot 0.4.4 → 0.5.0 (mehrsprachig: Deutsch, Englisch, Französisch, Italienisch) mit SMB-Freigaben und Archivdienst.
- **Aktualisiert:** Kraken Mount 0.3.1 → 0.4.2 (hängt jetzt auch Abbilder ein), Dump Forge 0.5.7 → 0.6.0, AMPR EMU NG 0.5.0 → 0.5.1, dazu AMPR EMU 0.4.2.2 für den Pack-Bau.
- **Aktualisiert:** PS5Upload 12.6.24 → 13.0.5, Payload Manager 0.6.3 → 0.6.4, zftpd 1.7.0 → 1.7.1, garlic-savemgr 2.0 → 2.0.2 und PS5 Cooling & System Center – Pro 1.92.0 → 1.99.0.
- **Aktualisiert:** Web File Manager 1.14 → 1.15, Linux Flasher 1.6.4 → 1.6.5, Home Hider 2.0.0 → 2.1.0, PoorDS4 rc51 → 0.2.0 und WebKit Autoloader 0.6.0 von einer Vorabfassung auf die Freigabe.
- **Entfernt:** Die ältere ftpsrv-ps5 1.15-ng liegt nicht mehr bei.
---

## v2.0.1 – 23.11.2026

- **Neu:** Die Korrekturen für fehlende Funktionen decken vier weitere Fälle ab und lassen eine Funktion, die die Firmware doch hat, unangetastet (an FW 12.00 gemessen, noch ohne echten Backport erprobt); Titelprofile wirken weiter wie an der Konsole gemessen.
- **Geändert:** Die Rückfrage „Backport nötig“ erkennt ein schon herabgesetztes Spiel an seinen Programmen statt an der param.json – bei Spielordnern, .ffpkg, .exfat, .ffpfs, .ffpfsc und .pkg, ohne zu entpacken.
- **Neu:** Das KLOG-Fenster hebt die Kernel-Meldung „Call to unpatched function“ farbig hervor und weist darauf hin, dass dem Spiel meist eine Ersatzbibliothek fehlt.
- **Neu:** Vor dem Bau eines Pakets sagt das Programm jetzt, wenn Dump Forge die AMPR-Laufzeit des Spiels (auch ampr-emu-ng) durch seine eigene ersetzt, und nennt den Weg, sie zu behalten: ein Abbild aus den Aufgaben 1 bis 6, das ShadowMount+ startet.
- **Geändert:** Das Feld TEMP-ORDNER erscheint bei AMPR EMU mit LZ4-Asset-Pack nur noch, wenn schon vor dem Start feststeht, dass der Lauf einen Zwischenordner braucht (Packprofil des Anwenders neben dem Spielordner, Titelprofil mit mehreren Gruppen) – nicht mehr bei jedem Spiel.
- **Geändert:** Im BACKPORT-Fenster gibst du nur noch die Firmware an; Sicherung, Ersatzbibliotheken und der Ausgleich fehlender Funktionen laufen immer von selbst, die Haken und Felder entfallen.
- **Geändert:** Das BACKPORT-Fenster ist aufgeräumt: Spielname groß, Title-ID und Version als kleine Pillen, die automatischen Schritte als grüne Haken, die Hinweise auf je einen Satz.
- **Geändert:** Ein unbrauchbarer eigener Zielwert aus der Einstellungsdatei sperrt BACKPORT nicht mehr – das Protokoll nennt ihn, und es gilt der Wert der Firmware-Tabelle; eine Firmware-Referenz aus der Einstellungsdatei gilt jetzt auch im BACKPORT-Fenster.
- **Geändert:** Handbuch, FAQ, Anleitungen und README wurden in fünf Sprachen gegen das Programm geprüft und berichtigt; „Aufgabe 7 – PKG / FPKG“ steht jetzt vor „Aufgabe 8 – Validator“ (Kapitel 12 und 13).
- **Aktualisiert:** AMPR EMU NG 0.5.0, die jetzt die Vorgabe für zstd-Asset-Packs ist, und Kraken Mount 0.3.1; die Warnung zum Indexspeicher kennt NG 0.5.0.
- **Aktualisiert:** Dump Forge 0.5.7 (Konsolen-ELF und Befehlszeile), elfldr 0.28, WebKit Autoloader 0.8.4 (0.8.2 und 0.8.3 liegen zur Auswahl mit bei) und YT-Blocker 1.4r6.
- **Aktualisiert:** garlic-savemgr 2.0, PS5Upload 12.6.24 und PS5 Cooling & System Center – Pro 1.92.0.
- **Entfernt:** Die ältere OnionHEN 0.0.13 liegt nicht mehr bei; mitgeliefert wird nur noch OnionHEN 0.9.0.
- **Behoben:** Beim Umwandeln eines schon herabgesetzten Abbilds fragte das Programm manchmal trotzdem nach einem Backport für Firmware 12.
- **Behoben:** Das Handbuch sagte, Dump Forge übernehme `fakelib` unverändert ins Paket; bei Spielen mit AMPR EMU setzt es dort seine eigene Laufzeit ein, und die Protokollzeile zum Paketbau sagt es jetzt auch.
- **Behoben:** Mehrere Hinweise stimmten nicht mehr: die Kompressionsstufe (1 statt 3 = am schnellsten), die config.ini-Warnung zu ShadowMount+, was einem Backup fehlt (nur die Content-ID) und „zstd an der Konsole noch nicht gemessen“.
- **Behoben:** Die mitgelieferten Packprofile für ASTRO BOT und EA Sports UFC 6 griffen bei echten PS5-Dumps nie, weil das Programm die Title-ID nur in der param.sfo suchte, die PS5-Dumps nicht haben; jetzt liest es auch die param.json.
- **Behoben:** Im BACKPORT-Fenster wurde bei Anzeigegrößen ab 125 % Text in der Dateitabelle abgeschnitten (Spalte „Art“, bei 200 % auch Dateinamen und Status); die Spalten wachsen jetzt mit, die SDK-Zahl steht mittig, und der Warnsatz bricht nach der Fensterbreite um.
- **Behoben:** BACKPORT zählt gescheiterte Korrekturen in der Fehlerzahl mit, und wer das Fenster während der Korrekturen schließt, bekommt die Abbruchmeldung statt „Fertig“.
- **Behoben:** Ein Spielordner, bei dem ein BACKPORT nach der eboot.bin abgebrochen wurde, galt als „schon herabgesetzt“; jetzt zählen auch die Module in sce_module.
- **Behoben:** Nach einem BACKPORT für Firmware 4 bis 6 brachen manche Spiele gleich beim Start mit „Failed to create the heap“ ab: Die angepasste libc übergab der älteren Firmware ein Flag, das sie nicht kennt. BACKPORT passt diese Stellen jetzt mit an (an GTA V auf FW 4.03 gemessen).
- **Behoben:** Wandelt Dump Forge ein .pkg direkt in ein Abbild, nennt der Bericht jetzt den Austausch der AMPR-Laufzeit; ein „BACKPORT nötig“, das nur auf der param.json beruht, sagt das jetzt dazu.
- **Behoben:** Gezielt beschädigte Pakete und Abbilder können die Prüfung der Quelle nicht mehr minutenlang aufhalten oder mit einem Fehler abbrechen.
- **Behoben:** Im englischen, spanischen, französischen und italienischen Handbuch und in der FAQ standen in Beispielen deutsche oder englische Platzhalter wie `<PS5-Adresse>`; sie stehen jetzt in der Sprache des Dokuments.
- **Neu:** Vier weitere Payloads liegen bei: NTFS Browser 1.4.0, NoUpdate 1.0.0, Linux Flasher 1.6.4 und PS5 Cleanup 1.3; die drei mit Weboberfläche stehen unter KONSOLE in der Payload-Tabelle.
- **Neu:** Vor dem Bau eines Pakets nennt das Protokoll ein beschädigtes Bild in sce_sys auch, wenn die Quelle ein Abbild ist (.ffpkg, .exfat, .ffpfs, .ffpfsc), nicht nur bei einem Spielordner.
- **Behoben:** Beim Holen eines Ordners von der Konsole kann ein Dateiname mit Rückstrich oder „..“ nicht mehr aus dem Zielordner führen, und eine abgebrochene Übertragung lässt keine gekürzte Datei unter ihrem Endnamen zurück.
- **Behoben:** Läuft beim Holen einer einzelnen Datei von der Konsole der PC-Datenträger voll, wird die Übertragung trotzdem zu Ende gelesen – ftpsrv auf der Konsole bleibt bedienbar.
- **Behoben:** Wer das Programm schließt, während ein Archiv als Quelle entpackt wird, wird jetzt gefragt; 7-Zip wird angehalten und der halbe Entpackordner weggeräumt.
- **Behoben:** config.ini und profiles.ini von ShadowMount+, autoload.txt und das KLOG-Payload auf USB werden über eine Zwischendatei geschrieben – ein Verbindungsabriss hinterlässt auf der Konsole nie eine halbe Datei.
- **Behoben:** Der Knopf „Updates“ legt den Host des WebKit Autoloaders (.exe/.py) nie ohne Prüfsumme ab, und ein Werkzeug aus mehreren Dateien kommt ganz oder gar nicht an seinen Platz.
- **Behoben:** „Abbild bearbeiten“ legt ein nicht lesbares Rückgängig-Journal beiseite (.undo.defekt) und warnt, dass das Abbild halb geschrieben sein kann; über ein noch offenes Journal wird nicht mehr gespeichert.
- **Behoben:** Nach dem Umwandeln aus „Abbild bearbeiten“ hat das Hauptfenster sein Zielformat wieder; bei exFAT-Abbildern mit Clustern unter 4 KiB schreibt das Speichern nicht mehr in Nachbarcluster.
- **Behoben:** Eine eingefügte PS5-Update-Adresse mit Rückstrich oder „..“ im Dateinamen wird abgewiesen.
- **Behoben:** „PS4 PKG Dump & Image Converter“ legt ein Update, das nicht neuer als das gewählte Basisspiel ist, nicht mehr darüber, und ein zweites Update gleicher Fassung wird im Protokoll genannt, statt still wegzufallen.
- **Behoben:** „PS4 PKG Dump & Image Converter“: Ein reines Lizenz-DLC ohne Spieldaten hält den Lauf nicht mehr auf; ein gescheiterter oder abgebrochener Lauf räumt sein halbes Paket bzw. Abbild (.partial) weg, und eine Zeitgrenze wird als solche gemeldet.
- **Behoben:** Beim Zusammenführen von Basisspiel und Update zu einem PS4-Paket zählt die Platzprüfung jetzt auch das fertige Paket auf demselben Laufwerk.
- **Behoben:** Die Spiel-Info liest ein PS5-.pkg nicht mehr ganz in den Speicher, um seine Update-Adresse zu finden.
- **Geändert:** Der Knopf „Updates“ fragt GitHub nicht mehr nach DPI v2 (das Projekt hat keine Freigaben) – eine volle Prüfung bleibt so unter der Grenze von 60 Anfragen je Stunde.

---

## v2.0.0 – 19.11.2026

- **Neu:** PKG / FPKG sieht aus wie die Aufgaben 1 bis 6 (Einbau-Karte, Prüfung der Quelle, Fortschritt), und Pakete baut allein Dump Forge – aus Spielordnern und Abbildern, ohne Zwischenordner.
- **Neu:** Aus einem Spiel mit LZ4- oder zstd-Packs entsteht ein FPKG, weil Dump Forge die Packs beim Bau entpackt; ein PS4-Paket aus einem gepackten Dump-Ordner lehnt das Programm ab.
- **Neu:** Ein gewähltes Spiel erscheint auf PKG / FPKG sofort, die Größe wird danach deutlich schneller gezählt als bisher, und bei nicht lesbaren Ordnern steht „mind. X“ statt „unbekannt“.
- **Neu:** AMPR EMU, DLC EMU und PlayGo fragen vor dem Lauf nach, wenn das Spiel sie braucht und nicht mitbringt; eine weitere Frage erscheint, wenn es mehr Firmware verlangt, als die Konsole hat.
- **Neu:** Die Haken PlayGo und DLC setzt das Programm beim Wählen eines Spiels selbst, und die Seitenleiste zeigt den SDK-Stand, wenn die Firmware nicht in der param.json steht.
- **Neu:** Bei Archiven als Quelle zeigt das Programm den TEMP-ORDNER, fragt vor dem Entpacken wohin, rechnet die Platzprüfung mit der entpackten Größe, und EINSTELLUNGEN hat den Eintrag ARBEITSORDNER (TEMP).
- **Neu:** Im Asset-Pack-Fenster baut der Knopf PACKEN zstd-Packs direkt in einen fertigen Spielordner.
- **Neu:** Enthält ein Spielordner Verknüpfungen, Junctions oder andere Reparsepunkte, die Dump Forge ablehnt, warnt das Protokoll vor dem Start, und die Ablehnung steht in der Sprache des Fensters.
- **Geändert:** Aufklapplisten sind so breit wie ihr längster Eintrag, „Asset-Pack“ steht in Aufgabe 1 bei jeder Skalierung ganz im Feld, und der Fortschrittsbalken der Knopfleiste hat runde Ecken.
- **Geändert:** Die Kurzinfo bleibt im Bildschirm, und die automatische NG-Suche zeigt ihren Stand in den Einstellungen.
- **Aktualisiert:** Dump Forge 0.5.6 (Konsolen-ELF und Befehlszeile), Kraken Mount 0.3.0, PS4Mount 0.8.0, NeoEnabler 0.7.0 und garlic-worker 1.6.6.
- **Aktualisiert:** PS5Upload 12.6.11, PS5 Cooling & System Center – Pro 1.88.0, ProsperoMgr 1.2.1, MemDBG 20261112 und PatchDL 0.3.13.
- **Behoben:** Ein fertiges Paket bleibt erhalten, wenn das Ablegen scheitert, und STARTEN bleibt nicht gesperrt, wenn ein Spiel während der Prüfung aus der Liste genommen wird.
- **Behoben:** Die Prüfung der Quelle setzt die Haken zuverlässig, auch wenn sie bei einer langsamen Quelle länger dauert, und ein Wechsel der Aufgabe lässt keine fremden Haken stehen.

---

## v1.9.99 – 16.11.2026

- **Neu:** Automatische Suche nach neuen AMPR-EMU-NG-Fassungen beim Start (einmal am Tag, unter EINSTELLUNGEN abschaltbar); ohne Internet bleibt sie still.
- **Aktualisiert:** AMPR EMU NG 0.4.1, die jetzt die Vorgabe für zstd-Asset-Packs ist.
- **Geändert:** Der Haken „Dump-Ordner im Arbeitsordner statt beim Ziel anlegen“ erscheint nur noch, wenn ein Arbeitsordner gebraucht wird.
- **Behoben:** „Nach Aktualisierungen suchen“ im AMPR EMU Manager meldete nur einen Fehler.
- **Behoben:** Listenzeilen, Haken, Beschriftungen, Statuszeile und Fenster werden bei hoher Skalierung und in anderen Sprachen nicht mehr abgeschnitten.

## v1.9.98 – 15.11.2026

- **Neu:** Umwandlung ohne Zwischenordner: Dump-Ordner und Abbilder werden direkt gelesen und das Ergebnis in einem Zug geschrieben, auch mit AMPR EMU, Backport, Fake-Signatur, DLC EMU und PlayGo.
- **Neu:** .ffpkg-Abbilder werden ohne UFS2Tool, Dokan und Administratorrechte gelesen und geschrieben.
- **Neu:** LZ4-Asset-Packs entstehen ebenfalls ohne Zwischenordner; mit AMPR EMU NG bleiben die gepackten Originale im Ergebnis weg.
- **Neu:** ABBILD BEARBEITEN › „Direkt ändern“: Dateien in .exfat, .ffpkg und .ffpfs lassen sich ohne Entpacken ändern; ein Journal macht einen Abbruch rückgängig.
- **Neu:** ZIP-Archive als Quelle werden bei Abbildern nicht mehr entpackt, und EINSTELLUNGEN › ARCHIV-PASSWÖRTER nimmt eine eigene Passwortliste für Archive auf.
- **Neu:** „Quelle nach Erfolg löschen“ (Haken, `--quelle-loeschen`) löscht die Quelle nach einem geprüften Lauf endgültig, nach Rückfrage.
- **Neu:** WEITERE TOOLS › „Geräte im Netz“ findet NAS und Rechner im Netz und setzt eine Windows-Freigabe als Quelle oder Ziel.
- **Neu:** Eine Stufenzeile zeigt die Dauer jedes Abschnitts, eine Vorabprüfung nennt alle Befunde im Spielordner vor dem Start, und der Ausgabename lässt sich per Vorlage bilden (`--ausgabename`).
- **Neu:** Eine Karte entfernt die Reste gescheiterter Läufe auf Wunsch, und eine Warnung meldet, wenn der Indexspeicher von AMPR EMU NG für ein Spiel voraussichtlich nicht reicht.
- **Neu:** Das Programm folgt beim Start der Anzeigesprache des Systems, und „Vollständige Prüfung“ gilt für zstd und LZ4.
- **Geändert:** zstd packt mit allen Kernen und prüft standardmäßig per Stichprobe; zstd-Asset-Packs lassen Dateien lose, die AMPR EMU NG im Pack nicht fände.
- **Geändert:** TEMP-ORDNER erscheint nur noch, wo ein Zwischenordner angelegt wird; KOMPRESSION (PFS) ist nur bei .ffpfsc bedienbar; „Y2JB Updater“ passt ohne Scrollen ins Fenster.
- **Aktualisiert:** AMPR EMU NG 0.4.0-beta (Vorgabe für zstd-Asset-Packs), PS5Upload 12.4.12, PS5 Cooling & System Center – Pro 1.80.0, garlic-savemgr 1.15-beta23 und PS5-PKG-Tool 2.4.1.
- **Behoben:** Eine andere AMPR-EMU-Fassung als NG lässt sich nicht mehr in ein zstd-gepacktes Spiel ohne Originale einbauen oder übertragen, und Backport lässt vorhandenes AMPR EMU liegen.
- **Behoben:** Eine Quelle, die unter anderer Schreibung oder über eine Verknüpfung auch das Ziel ist, wird nicht mehr gelöscht oder als Rest angeboten.
- **Behoben:** „Direkt ändern“ spielt ein Journal nicht zurück, das nicht zum Abbild gehört, und die Platzprüfung rechnet DLC-Ordner neben dem Spiel mit.

## v1.9.97 – 11.11.2026

- **Neu:** Angefangene (abgebrochene) Downloads lassen sich löschen: im Download-Fenster, in den Ladefenstern der Update-Pakete und in Spiel-Info für das gezeigte Spiel; Reste früherer Läufe zeigt das Download-Fenster jetzt an.
- **Neu:** Die Seitenleiste zeigt über dem Cover die Firmware, die das Spiel braucht, und bei eingebautem Backport dessen Firmware.
- **Neu:** In der Einbauzeile von AMPR EMU wählst du unter der Methode das Packverfahren (LZ4 oder zstd); es ist nur bei Asset-Pack wählbar, und mit zstd wählt das Programm die neueste NG-Fassung.
- **Geändert:** Spiel-Info und das Ressourcen-Fenster haben runde Ecken (Windows 11) und lassen sich an Seiten und unteren Ecken vergrößern; Banner, Hinweiskarten und Tooltips sind ebenfalls abgerundet.
- **Geändert:** Auf PKG / FPKG steht der Hinweis „hierher ziehen oder wählen“ wie bei den Aufgaben 1 bis 6 grau im leeren Quellfeld.
- **Aktualisiert:** PS5Upload 12.4.9 und garlic-worker 1.5.5.

## v1.9.96 – 10.11.2026

- **Geändert:** Dateien mit der Endung .ini (etwa die dlc_emu.ini) bleiben beim Packen eines Asset-Packs lose und damit von Hand änderbar, bei zstd und bei LZ4.
- **Geändert:** Packen und Prüfen eines zstd-Asset-Packs lesen die Dateien jetzt in großen Blöcken im Voraus; das Packen ist dadurch schneller, und die Prüfung läuft auf Festplatten mit weniger Kopfsprüngen.
- **Geändert:** Ordner-Umwandlungen packen mit bis zu 8 statt 4 Fäden; die Prüfung „Schnell“ liest zusätzlich eine Stichprobe der Blöcke (etwa 1 %), „Vollständig“ liest weiter alles, „Aus“ prüft nur den Aufbau.
- **Behoben:** Ein fremder Spielordner mit manipuliertem zstd-Index kann beim Entpacken keine Dateien mehr außerhalb des Zielordners anlegen oder löschen.
- **Behoben:** Bricht eine Sicherung (`.orig`) oder ein exFAT-Bau mitten im Schreiben ab (Platte voll, Stromausfall), bleibt keine halbe Datei unter dem Endnamen liegen; ein vorhandenes Ergebnis bleibt bis zum Schluss unberührt.
- **Behoben:** Ein gebautes exFAT-Abbild, das sich nicht lesen lässt, gilt nicht mehr als fertig; ein nicht lesbarer Ordner beim Entpacken einer .ffpkg oder eines Asset-Packs wird gemeldet statt still ausgelassen.
- **Behoben:** Die Einrichtung für AMPR EMU meldet bei ShadowMount+ 1.7beta12 nicht mehr bei jedem Lauf eine Abweichung bei `on`/`1`; der Wechsel eines Abbilds von rw auf ro im INI-Editor behält seinen `mount_mode`.
- **Behoben:** Ein unvollständig verschobener Dump-Ordner (Aufgabe 4) trägt die Endung `.unvollstaendig`; ein abgebrochener Download wird beim nächsten Start abgeschlossen statt mit „HTTP 416“ zu scheitern.
- **Behoben:** Installer für OSFMount, Dokan und FileZilla liegen in einem privaten Ordner; eine bei der Laufwerkssuche gefundene `filezilla.exe` startet erst nach Rückfrage; die PS4-Updateabfrage folgt nur Adressen bei Sony; beim Entpacken von Archiven bleibt Platz auf dem Laufwerk frei.
- **Behoben:** ABBRECHEN beendet auch eine Engine, die gerade in einem langen Abschnitt steckt, nach einem sofortigen Neustart zuverlässig; die Rückfragen beim Überschreiben nennen jetzt, dass das vorhandene Ergebnis vor dem Bau gelöscht wird.
- **Aktualisiert:** AMPR EMU NG 0.3.5 (ein neues Spiel über einem vorhandenen Spielstand hängt nicht mehr im Ladebildschirm; die Laufzeit läuft flüssiger). Davor 0.3.4: die Laufzeit passt ihre Threads dem Spiel an und behebt Schwarzbild und Hänger bei Crimson Desert.
- **Aktualisiert:** PS5Upload 12.4.8, Web File Manager 1.14, garlic-savemgr 1.15-beta22, garlic-worker 1.5.4 und PS5 Cooling & System Center – Pro 1.79.0.

## v1.9.95 – 09.11.2026

- **Neu:** ShadowMount+ 1.7beta12 speichert die config.ini in Abschnitten und Einstellungen je Spiel und Abbild in einer profiles.ini; das Programm fragt einmal, ob die Konsole die Fassung davor oder ab 1.7beta12 nutzt, und behandelt die Dateien danach passend.
- **Geändert:** Der Hinweis zu `update_emulators=0` bei AMPR EMU NG erscheint vor dem Lauf statt mittendrin, damit ein Lauf mit automatischem Herunterfahren nicht auf eine Bestätigung wartet.
- **Aktualisiert:** ShadowMount+ 1.7beta12, ProsperoMgr 1.2, ftpsrv 0.22, PS5Upload 12.3.0, garlic-savemgr 1.15-beta20 und garlic-worker 1.5.2.
- **Aktualisiert:** ps5-ultrapack 2.4.0 im PS5-PKG-Tool.

## v1.9.94 – 08.11.2026

- **Behoben:** ABBRECHEN beim Herunterladen eines Spiel-Updates wirkt sofort, auch bei langsamer oder schweigender Verbindung; die Fenster zeigen von Anfang an, dass etwas geschieht (Verbinden, geladene Menge, Tempo, Stillstand).
- **Behoben:** Die Updateliste eines Spiels gibt bei einer langsamen Seite nicht mehr zu früh auf, meldet einen Fehlschlag nicht mehr als „Keine Updates gefunden“ und nimmt bei PS4-Spielen in der Bibliothek auch Sonys eigene Liste dazu.
- **Aktualisiert:** WebKit Autoloader 0.7.1, garlic-savemgr 1.15-beta15, PS5Upload 11.6.0, PS5 Cooling & System Center – Pro 1.78.0 und 7-Zip 26.06.
- **Aktualisiert:** ps5-ultrapack 2.3.4 im PS5-PKG-Tool; gebaute Pakete behalten lokalisierte Symbole und Hintergründe.

## v1.9.93 – 08.11.2026

- **Aktualisiert:** AMPR EMU NG 0.3.3 (u. a. vollständig installierte Spiele und Hänger bei vielen gepackten Dateien), PS5Upload 11.5.2 und PS5 Cooling & System Center – Pro 1.77.1.

## v1.9.92 – 07.11.2026

- **Neu:** Unsignierte Programme (einfache ELF-Dateien) werden beim Umwandeln auf Wunsch fake-signiert – per Rückfrage beim Start oder dauerhaft unter EINSTELLUNGEN.
- **Geändert:** Bei AMPR EMU NG mit zstd entfällt die Rückfrage nach den Originalen; sie fallen in der Arbeitskopie immer weg.

## v1.9.91 – 06.11.2026

- **Neu:** Archive (.zip, .7z, .rar) lassen sich direkt als Quelle wählen – in Aufgabe 1, in der Sammelkonvertierung, in Aufgabe 5 und auf der Kommandozeile (`--archiv-passwort`); das Programm entpackt sie selbst und räumt danach auf.
- **Neu:** WEITERE TOOLS › ABBILD BEARBEITEN entpackt ein Abbild (.ffpfsc, .ffpfs, .ffpkg, .exFAT), lässt Dateien ersetzen, umbenennen, löschen oder hinzufügen und speichert das Ergebnis als neues Abbild `<Name>_bearbeitet`; das Original bleibt unberührt.
- **Neu:** Asset-Packs lassen sich auch mit zstd statt LZ4 packen (nur für AMPR EMU NG); eigene TOML-Regeln (`_ampr_pack.toml` neben dem Dump oder als feste Regeldatei in den Einstellungen, auch mit `include_from` und `exclude_from`) bestimmen, was gepackt wird.
- **Neu:** Benutzerhandbuch, die drei Anleitungen, FAQ und README gibt es auch auf Englisch, Spanisch, Italienisch und Französisch; die Knöpfe öffnen die Fassung der Oberflächensprache (maschinell übersetzt, nicht von Muttersprachlern geprüft).
- **Geändert:** Die Anleitung zur neuen fakelib-Methode von ShadowMount+ ist mit 1.7beta11 abgeglichen (Log-Zeilen, Meldungen, `fakelib_mode`, `libkernel.sprx`).
- **Aktualisiert:** AMPR EMU NG 0.3.2 (läuft jetzt auch Resonance: A Plague Tale Legacy als voll gepackte Installation; 0.3.1: Days Gone Remastered und Sonic x Shadow Generations).
- **Aktualisiert:** zlib-ng 1.1.0 für MkPFS; auf Stufe 9 entstehen in einzelnen Blöcken andere Bytes, die PS5 liest sie im Test unverändert.
- **Aktualisiert:** PS5Upload 11.2.4, PS4Mount 0.7.3 und PS5 Cooling & System Center – Pro 1.76.9.

## v1.9.90 – 05.11.2026

- **Neu:** Die PKG/FPKG-Seite ist im Stil von Aufgabe 1 aufgebaut und erkennt PS4- und PS5-Pakete von selbst.
- **Neu:** AMPR EMU NG 0.3.0 (stille und Debug-Fassung); die NG-Fassungen stehen in allen Listen direkt unter der neuesten Fassung 0.4.2.1.
- **Neu:** Die Betriebsprüfung im Diagnosebericht nennt liegen gebliebene OSFMount- und UFS2-Laufwerke samt Befehl zum Aushängen.
- **Neu:** BACKPORT „Fehlende Funktionen neutralisieren“ (Haken, aus, ohne Garantie): Aufrufe, die die Zielfirmware nicht kennt, liefern einen leeren Rückgabewert, statt das Spiel abstürzen zu lassen.
- **Neu:** BACKPORT „Korrekturprofil des Spiels anwenden“ (Haken, aus, ohne Garantie): geprüfte Byte-Korrekturen je Titel und Fassung; mitgeliefert ist ein Profil für Anno 117 auf Firmware 4.xx.
- **Geändert:** Die Bereiche PS4 PKG und PS5 PKG passen ohne Rollen ins Fenster, das Zielformat zeigt nur noch die Endung (.ffpkg, .ffpfsc, .ffpfs, .exFAT, .pkg), und der Block „Ausgewähltes Paket“ ist weg.
- **Aktualisiert:** ShadowMount+ 1.7beta11, PS5Upload 11.0.8, PS5 Cooling & System Center – Pro 1.76.7, NeoEnabler 0.6.2, Web File Manager 1.13-rc2, PatchDL 0.3.12, CheatRunner 0.18.1, garlic-worker und das PS5-PKG-Tool 0.0.3.
- **Behoben:** Updates von Sony auf exFAT-Laufwerken beginnen sofort zu laden, statt beim Vorbereiten der Datei stundenlang stillzustehen; das Fenster zeigt, wann es mit dem Server verbindet.
- **Behoben:** ABBRECHEN im Ladefenster für Updates wirkt sofort, beim Einlesen eines PS5-PKG öffnen sich keine schwarzen Konsolenfenster mehr, und die PKG/FPKG-Seite steht beim ersten Klick gleich richtig.
- **Behoben:** ABBRECHEN stoppt die Umwandlung in den Aufgaben 1 bis 6 jetzt wirklich – bisher lief die Engine weiter, und nach „Abgebrochen“ erschien eine fertige Datei; halb entpackte Dump-Ordner werden entfernt.
- **Behoben:** Eine leere, falsch benannte oder abgeschnittene .exfat/.ffpkg wird vor dem Start abgewiesen, statt „erfolgreich“ in ein kleines, unbrauchbares Ergebnis verwandelt zu werden.
- **Behoben:** Aufgabe 8 meldet beschädigte Blöcke einer .ffpfsc (Entpackprüfung) und eine falsche Prüfsumme der exFAT-Boot-Region jetzt als beschädigt statt als Hinweis.
- **Behoben:** Aufgabe 2 bietet für eine .ffpfs wieder .ffpfsc an, die Kommandozeile hängt bei Rückfragen nicht mehr, und das Entpacken einer .ffpkg versucht bei einem abgewiesenen Laufwerksbuchstaben den nächsten freien.
- **Behoben:** Das Laufwerk einer .ffpkg wird beim Entpacken, Abbrechen und Prüfen sauber ausgehängt und bleibt nicht mehr im Explorer stehen; Vorschau, Entpacken und Prüfung hängen die Datei nacheinander ein, nicht mehr gleichzeitig.
- **Behoben:** Die Sammelkonvertierung nennt bei schon vorhandenen Zielen den richtigen Grund, und die Texte des AMPR EMU Managers nennen ihn wieder beim Namen statt „Aufgabe 7“.
- **Behoben:** BACKPORT meldete Funktionen aus Bibliotheken, die die Firmware-Tabelle gar nicht führt, fälschlich als fehlend.
- **Behoben:** Das Senden von PS4-Paketen an die Konsole (Remote Package Installer) gibt die Paketdatei beim Beenden sofort frei, statt sie noch kurz gesperrt zu halten.

## v1.9.89 – 29.10.2026

- **Neu:** Ziehen und Ablegen in die Felder Quelle, Ziel und Temp funktioniert auch, wenn das Programm als Administrator läuft; leere Felder zeigen einen grauen Hinweis, was man hineinziehen kann.
- **Neu:** Die Backport-Funktion wurde optimiert und verbessert: Der Backport lässt sich im Spiel integrieren oder separat als Ordner erstellen, der im Dump-Ordner des Spiels ausgetauscht wird (auch an die Konsole senden).
- **Neu:** Die Bibliothek zeigt die verlangte Firmware, liest `.ffpkg` ohne Einhängen und zeigt Update-Pakete (Delta) mit Titel und IDs.
- **Geändert:** Die Pfad-Karte springt nicht mehr, BAUFORM steht direkt unter dem Formathinweis, die Knöpfe in Aufgabe 7 heißen „PS4 PKG“ und „PS5 PKG“, und große runde Flächen rechnen viel schneller (der erste Wechsel zu PS5 PKG erscheint sofort).
- **Aktualisiert:** ShadowMount+ 1.7beta10, zftpd 1.7.0, PS5Upload 9.1.0, PS4Mount 0.7.2, PatchDL 0.3.11, NeoEnabler 0.5.3, WebKit Autoloader 0.6.2, ps5-unified-autoloader 0.1.7 und ps5-ultrapack 2.3.3.
- **Behoben:** Gleichzeitiges Lesen von Abbild-Angaben in der Bibliothek konnte die Lesefunktion der Engine dauerhaft ersetzt zurücklassen, sodass sie nur noch einen Teil des Verzeichnisbaums las.

## v1.9.88 – 26.10.2026

- **Neu:** Home Hider 2.0.0 als neuer Payload in Konsole & Payloads, mit eigenem Dienst auf Port 8090.
- **Neu:** BACKPORT hat den Haken „Nur benötigte Bibliotheken“: Dann werden nur die Ersatzbibliotheken eingesetzt, die das Spiel tatsächlich einbindet.
- **Aktualisiert:** ShadowMount+ 1.7beta8 (Vorabfassung; die Schnittstelle lauscht jetzt ab Werk im Netz), PS5Upload 8.2.0, sechs weitere Konsolen-Payloads (elfldr, Web File Manager, PS4Mount, NeoEnabler, PatchDL, Cooling Center), ps5-ultrapack im PS5-PKG-Tool und 7-Zip auf 26.05.
- **Entfernt:** Der WK-Autoloader (ausgebaut).
- **Behoben:** Die AMPR-EMU-Fassungsliste zeigt die normale Fassung jetzt mit ihrer gewohnten Nummer statt einem technischen Zusatz.
- **Behoben:** Die mitgelieferten BACKPORT-Ersatzbibliotheken liegen jetzt signiert (wie die Originale) statt als rohe Datei im Spiel – die Konsole lehnte die rohe Form beim Start ab. Enthält ein Dump bereits eine fremde AMPR- oder PlayGo-Bibliothek, fragt BACKPORT nach und räumt sie auf.

## v1.9.87 – 24.10.2026

- **Neu:** Hat ein Spiel PlayGo-Inhalte und ist PlayGo nicht angehakt, fragt das Programm vorab, ob es eingeschaltet werden soll – wie bei DLC EMU, auch ohne AMPR EMU.
- **Geändert:** Die param.json-Prüfung meldet fehlende optionale Felder (conceptId, gameIntent, originContentVersion), den Wert `upgradable` und ein niedrigeres targetContentVersion nur noch als Hinweis; Ukrainisch (uk-UA) gilt als bekannter Sprachcode.
- **Geändert:** Die Haken unter der Pfad-Karte stehen zweispaltig nebeneinander, solange die Karte breit genug ist.
- **Behoben:** Der Haken „Ergebnis nach erfolgreichem Abschluss an PS5 senden“ war von einem anderen Haken verdeckt; PlayGo allein ohne AMPR EMU wird jetzt tatsächlich eingebaut.

## v1.9.86 – 23.10.2026

- **Neu:** DLC EMU als Kästchen beim Erstellen. Hat das Spiel Zusatzinhalte (`dlcmap.json`, DLC-Ordner, `dlc_emu.ini`), fragt das Programm vorab, ob es eingeschaltet werden soll, und legt die `dlc_emu.ini` an.
- **Neu:** Vor einem .ffpfsc/.ffpfs bei sehr großen Spielen fragt das Programm, ob stattdessen ein anderes Format gebaut werden soll; im PKG-Bereich lässt sich der Temp-Ordner wählen; PS4- und PS5-Updates lassen sich direkt laden.
- **Aktualisiert:** ShadowMount+ 1.7beta7, neun Konsolen-Payloads und ps5-ultrapack 2.2.10; der Knopf heißt „LZ4 & Asset Pack Anleitung", die Anleitung folgt AMPR EMU 0.4.2.1.
- **Behoben:** Ein .zip/.rar als Quelle erscheint beim Entpacken im Feld, STARTEN wartet darauf, und mkpfs nennt bei einem Fehler seine letzten Zeilen; rahmenlose Fenster bleiben vor dem Hauptfenster, das Werbebanner schließt bündig mit der Karte ab.

## v1.9.85 – 20.10.2026

- **Neu:** Nach erfolgreichem Lauf kann das Ergebnis direkt an die PS5 gesendet werden – neuer Haken unterhalb von „Herunterfahren". Beim Einzellauf Ja/Nein-Dialog, beim Stapellauf Auswahlliste der erzeugten Abbilder; bei aktivem „Herunterfahren" entfällt der Dialog.

## v1.9.84 – 18.10.2026

- **Neu:** exfat2ampr 1.104 eingebunden – Konsole & Payloads zeigt den Eintrag mit Weboberfläche auf dem eigenen Port.
- **Geändert:** Der Knopf „Updates Online" im PS4 PKG-Fenster öffnet jetzt das Fenster „Spiel Info – Updates & Patches" statt einem eigenen Dialog (PS4- und PS5-Titel werden so gleich behandelt).
- **Aktualisiert:** Die Oberfläche ist jetzt vollständig auf Spanisch, Italienisch und Französisch verfügbar (neben Deutsch und Englisch).

## v1.9.83 – 17.10.2026

- **Neu:** PKG/FPKG-Bereich deutlich erweitert: Pakete direkt bauen (zwei wählbare Baumeister) mit Backport, Mindest-Firmware, Patch-Modus und Kompressionsoptionen; dazu Spiel-Detail-Fenster, Datei-Browser für Pakete und ein eigener Temp-Ordner.
- **Geändert:** PlayGo lässt sich jetzt auch ohne AMPR EMU einbauen, die Sammelkonvertierung erlaubt Dump-Ordner-Ziele jetzt auch mit Einbau, und AMPR EMU Manager ist über die Kommandozeile wieder erreichbar.
- **Behoben:** Ein nicht mögliches Zielformat wird jetzt gemeldet statt klanglos zu wechseln, verirrte Zwischendateien liegen jetzt im Arbeitsordner statt im System-Temp, und das Warnungs-Fenster vor dem Start lässt sich jetzt auch abbrechen statt nur zu informieren.

## v1.9.82 – 16.10.2026

- **Aktualisiert:** NeoEnabler 0.3.0 (Seite „Games“, PS4-Pro-Modus und 8 GiB je Spiel automatisch), PS5 Cooling & System Center – Pro 1.68.1 und PS5Upload 7.0.26.
- **Behoben:** Eine unlesbare oder abgerissene Antwort von Server oder Konsole löst keinen rohen Fehler mehr aus, ein Sony-Download hält bei einem Fehler sofort an, und ein volles Laufwerk wird als solches gemeldet.

## v1.9.81 – 16.10.2026

- **Neu:** Spiel-Info zeigt für PS5-Spiele Sonys offizielle Updateliste („PS5 · Sony“), wenn die param.json des Spiels ihre Adresse nennt; DOWNLOAD lädt das Paket direkt, fortsetzbar und mit Prüfung jedes Teils gegen Sonys SHA-256.
- **Neu:** NeoEnabler 0.2.1 in der Payload-Sammlung (PS4-Spiele im PS4-Pro-Modus starten); in Konsole & Payloads mit Zeile für das Panel auf Port 8765. Es setzt voraus, dass ps-patch-system vorher geladen wurde.
- **Aktualisiert:** nanoDNS 0.4 durch die Fassung der Freigabe ersetzt; die Engine im PS5-PKG-Tool (ps5-ultrapack) auf 2.2.5, Sonderzeichen in Spielnamen kommen jetzt richtig im Protokoll an.

## v1.9.80 – 15.10.2026

- **Neu:** Zwei weitere Designs im Fenster DESIGN: „Mitternachtsblau“ (tiefes Blau) und „Hell und klar“ (helle Flächen). Wie „Ruhig Graphit“ haben sie eine einheitliche Menüleiste und Überschriftenfarbe; die vier älteren Designs bleiben unverändert.
- **Neu:** WEITERE TOOLS → ASSET-PACK PRÜFEN / ENTPACKEN nimmt einen fertigen Spielordner mit Asset-Pack: PRÜFEN hält jeden Block gegen die Prüfsummen, ENTPACKEN legt die gepackten Dateien wieder lose hin – in einen neuen Ordner oder in den Spielordner selbst.
- **Neu:** Die LZ4-Stufe der Asset-Packs ist unter EINSTELLUNGEN wählbar. Die Vorgabe ist 9 statt bisher fest 12: nach Messungen höchstens 0,6 Prozentpunkte größer, aber 1,2- bis 3,6-mal schneller.
- **Geändert:** Das allgemeine Packprofil lässt schon verdichtete Dateien (Bilder, Archive, Ton, Video, Konfigurationen) lose, und leere Dateien legt das Programm nach dem Weglassen der Originale wieder an.
- **Aktualisiert:** PS5 Cooling & System Center – Pro 1.68.0.

## v1.9.79 – 15.10.2026

- **Neu:** Das Design „Ruhig Graphit“ (DESIGN → Ruhig Graphit): ruhiges Anthrazit mit einem stahlblauen Akzent, einer Farbe für die ganze Menüleiste und derselben Überschriftenfarbe auf allen Seiten; die vier bisherigen Designs bleiben unverändert.
- **Neu:** Ist kein Temp-Ordner gewählt, arbeitet eine Aufgabe unter Windows im Ordner „Temp - Dump-Image Converter“ im Wurzelverzeichnis des Systemlaufwerks (meist C:), den das Programm beim Start der Aufgabe anlegt.
- **Aktualisiert:** PS5 Payload Manager 0.6.1, PS4Mount 0.5.1, PS5Upload 7.0.23, OnionHEN 0.9.0, AnyPad PS5 0.9.5-beta, WK Autoloader 1.1.2 und PS5 Cooling & System Center – Pro 1.67.0.
- **Geändert:** Antworten aus dem Netz und Archive werden vorsichtiger eingelesen, die Umgebungsprüfung verlangt Python 3.11 statt 3.10, und die leere Bibliothek sagt, wie sie sich füllt.

## v1.9.78 – 15.10.2026

- **Neu:** Beim Bauen von Asset-Packs erkennt das Programm ASTRO BOT, EA Sports UFC 6 sowie Spiele der Insomniac- und der Unity-Engine und setzt ein getestetes Packprofil ein; eigene Profile bleiben unangetastet.
- **Geändert:** Weitere Dateien, die die Konsole außerhalb des Spiels liest (Texturdaten, Lademenü-Katalog, Scream-Audiodaten), bleiben beim Asset-Pack lose auf der Platte.
- **Aktualisiert:** PS4 Mount 0.5.0; neu in der Payload-Sammlung: Byepervisor Reborn.

## v1.9.77 – 14.10.2026

- **Neu:** Auf der Seite PKG stehen Cover und Titel des markierten Spiels in der Seitenleiste, und „Spiel Info – Updates & Patches“ zeigt seine Angaben samt Updates von orbispatches.com.
- **Geändert:** Der AMPR-Mitschnitt-Assistent ist von WEITERE TOOLS in die Ansicht KONSOLE umgezogen (Knopf „10. AMPR-Mitschnitt“) und beginnt erst mit STARTEN.
- **Geändert:** Die gewählte Zeile der Seitenleiste hat leicht runde Ecken, und die Knopfreihe steht etwa 5 mm unter dem Umschalter UMWANDELN/KONSOLE.

## v1.9.76 – 14.10.2026

- **Neu:** PS4Mount 0.4.4 (gasb07) liegt bei und steht in „Konsole & Payloads“ (Port 8770) – es spielt PS4-Fake-PKGs direkt vom USB-Laufwerk, ohne sie zu installieren.
- **Neu:** Bei Aufgabe 1 wählt der Knopf „Archiv…“ neben „Dump Ordner“ ein .zip, .7z oder .rar; die Zwischenfrage „Ordner oder Archiv“ entfällt.
- **Neu:** Archive mit Passwort werden entpackt – das Programm probiert „pippo“ und „DLPSGAME.COM“ und fragt sonst nach dem Passwort.
- **Aktualisiert:** Payload Manager 0.6.0; das Senden über ihn (wenn Port 9021 zu ist) ist an die neue Fassung angepasst.
- **Geändert:** Auf der Seite FPKG läuft der Fortschritt nur noch vorwärts und zeigt unter den Knöpfen Datei, Menge, Dateizahl und Zeit; das Protokoll steht in Worten, mit Abstand zwischen den Meldungen.
- **Geändert:** Die Seite PKG / FPKG hat keine Überschrift mehr, die Knöpfe PKG und FPKG sind größer und stehen bündig über der Karte QUELLE.
- **Behoben:** FPKG → .ffpkg scheiterte bei knappem Platz auf C: erst nach dem Entpacken; jetzt prüft das Programm vorher mit der echten Größe und baut das Abbild bei Bedarf auf dem Ziellaufwerk.
- **Behoben:** Kleine Auswahlfenster gingen in der Ecke oben links auf; sie stehen jetzt dort, wo geklickt wurde.

## v1.9.75 – 13.10.2026

- **Geändert:** Die Seitenleiste zeigt Aufgaben, Konsolen-Werkzeuge und die beiden Knöpfe am unteren Rand als Liste mit feinen Linien und linksbündiger Schrift; die gewählte Zeile trägt einen Balken in der Akzentfarbe.
- **Geändert:** Der Umschalter zwischen UMWANDELN und KONSOLE ist höher und größer beschriftet und trägt die kleine Zeile „BEREICH WECHSELN“.
- **Behoben:** Im hellen Design war die Schrift der Seitenleiste auf dem dunklen Standardbild kaum lesbar; sie bleibt jetzt in jedem Design und vor jedem Bild lesbar.

## v1.9.74 – 13.10.2026

- **Aktualisiert:** 7-Zip 26.04 (Entpacken von .7z und .rar, mit mehreren Sicherheitskorrekturen) und ps5-ultrapack 2.2.2 (Engine im PS5-Paket-Werkzeug).
- **Geändert:** Auf der Seite FPKG erscheint das Cover wie bei den Aufgaben 1 bis 6 in der Seitenleiste, „Spiel Info – Updates & Patches“ zeigt die Angaben des Pakets, und der Knopf „Vorschau öffnen“ entfällt.
- **Behoben:** Auf der Seite FPKG ist das Protokoll jetzt lesbar (rechts unter dem Ergebnis), und „Umwandlung starten“ und „Abbrechen“ beginnen an der linken Kante der Karten.
- **Behoben:** Scheitert der Bau eines exFAT-Abbilds oder wird er abgebrochen, bleibt keine leere oder halbe .exfat-Datei mehr im Zielordner liegen.

## v1.9.73 – 13.10.2026

- **Aktualisiert:** Der PlayGo-Stub (pgo_stub) liegt jetzt auch in Fassung 0.6 bei und lässt sich neben 0.5 auswählen.
- **Geändert:** Der Knopf „Updates“ meldet jetzt auch neue Fassungen des PlayGo-Stubs.
- **Geändert:** Der ShadowMount+-Editor kennt jetzt die Einstellungen aus 1.7beta5, darunter den Modus der fakelib und das Eingehängt-Lassen von Abbildern.
- **Behoben:** Der ShadowMount+-Editor schrieb für das Abfrageintervall der Spielordner 60 statt der Vorgabe 15 Sekunden.

## v1.9.72 – 12.10.2026

- **Neu:** Der Knopf „Updates“ auf „Konsole & Payloads“ prüft alle mitgelieferten Werkzeuge auf neuere Fassungen und bietet sie zum Herunterladen an.
- **Neu:** Auf „Konsole & Payloads“ legst du per Stern Favoriten fest, die das Programm beim Start und mit „Favoriten senden“ an die PS5 schickt (Port 9021 wird bei Bedarf zuerst geöffnet); ersetzt „Grundausstattung starten“.
- **Neu:** Im PS5 PKG Dump & Image Converter schickt die Aktion „Auf die PS5 entpacken“ ein Paket beim Lesen gleich per FTP an die Konsole – ohne entpackte Kopie auf dem PC und mit Fortsetzen nach einem Abbruch.
- **Neu:** Im PS5 PKG Dump & Image Converter gibt es einen Bereich „Optionen“ (Bibliotheksordner, Darstellung, Vorgaben für Ausgabe und Zielformat, Debug-Passcode, Export/Import/Zurücksetzen der Einstellungen).
- **Neu:** Im PS5 PKG Dump & Image Converter lässt sich das Cover des gewählten Pakets groß als Vorschau öffnen.
- **Neu:** Im PS5 PKG Dump & Image Converter steht in den Optionen ein zweiter Paketersteller zur Wahl (ProsperoPkgTool, neben dem bisherigen LibProsperoPkg) – nur für „Paket bauen“.
- **Geändert:** Der „AMPR EMU Manager“ ist in den Bereich KONSOLE gewandert (Knopf 9), und an seiner Stelle zeigt „7. PKG / FPKG“ die beiden PKG-Werkzeuge mit den Knöpfen „PKG“ und „FPKG“ eingebettet im rechten Bereich; die zwei Einträge unter WEITERE TOOLS sind entfallen.
- **Geändert:** Beim Öffnen des Programms ist im Bereich UMWANDELN nichts angekreuzt (AMPR EMU, PlayGo, BACKPORT), AMPR EMU steht auf Normal mit der neuesten Fassung ohne Pack, und Quelle, Ziel- und Temp-Ordner sind leer; ein leerer Temp-Ordner heißt Windows-Temp.
- **Geändert:** Die Live-Anzeige während eines Laufs nennt jetzt den freien Arbeitsspeicher und warnt unter 1 GB.
- **Geändert:** Beim Senden eines Ordners an die Konsole fragt das Programm bei einem vorhandenen Ziel, ob es fortsetzen soll, und baut eine abgerissene Verbindung neu auf.
- **Geändert:** Auf der Seite „WebKit Autoloader“ stehen die drei Wege in einer Reihe, über jedem Knopf sein Symbol (deutsch und englisch).
- **Geändert:** Das Banner von psxtools.de erscheint jetzt zwei Minuten nach dem Start, steht fünf Minuten und kommt danach alle 30 Minuten wieder; es folgt dem Fenster, ein Rechtsklick schließt es.
- **Geändert:** Das Umschalten zwischen den Ansichten und Aufgaben geht spürbar schneller, weil unveränderte runde Flächen nicht mehr neu gezeichnet werden.
- **Geändert:** Im PS5 PKG Dump & Image Converter steht das gewählte Paket jetzt in einem eigenen, klar abgesetzten Bereich statt dicht über den Aktions-Knöpfen.
- **Geändert:** Beim Lesen eines großen Pakets auf einer Festplatte zeigt das Programm jetzt ein Lebenszeichen, statt scheinbar stehenzubleiben.
- **Aktualisiert:** Das Fenster CREDITS dankt jetzt auch nexgen999, matem6 und Phoenixx.
- **Aktualisiert:** PKG Manager 1.5.1, WebKit Autoloader 0.6.1 (zur Auswahl neben den älteren), PS5Upload 7.0.22, AnyPad PS5 0.9.1-beta, PS5 Cooling & System Center 1.61.0, CheatRunner 0.18, WK-AutoLoader 1.1.1 und ShadowMount+ 1.7beta5fix1.
- **Aktualisiert:** Die Warnung vor Titeln ohne fakelib erkennt jetzt auch die neuen Einträge „fakelib_mode“ und „fakelib_default_mode“ von ShadowMount+ 1.7beta5 und nennt den auslösenden Eintrag.
- **Behoben:** PS5Upload wird an seinem Port 9120 erkannt (bisher war 9113 eingetragen).
- **Behoben:** In der Ansicht KONSOLE leuchten die Seitenknöpfe beim Darüberfahren wieder auf, wie in der Ansicht UMWANDELN.
- **Behoben:** Der Strich unter „OK“ erscheint in Meldungsfenstern nicht mehr beim Öffnen, sondern nur noch bei Bedienung mit der Tab-Taste.

## v1.9.71 – 09.10.2026

- **Neu:** Unter WEITERE TOOLS gibt es „PS5 PKG Dump & Image Converter“: PS5-Pakete (Debug-Pakete) prüfen, entpacken und zu .ffpfsc, .ffpfs, exFAT oder .ffpkg umwandeln, mit Bibliothek, Cover und technischer Übersicht – und aus einem Spielordner ein Debug-Paket bauen.
- **Neu:** Die Titelleisten aller Fenster sind unter Windows 11 dunkel graublau; im Design Hell bleiben sie hell. Die Knöpfe der Seitenleiste haben jetzt die Farbe der Knöpfe im rechten Bereich.
- **Aktualisiert:** PKG Manager 1.5.0 (Installationswarteschlange, klarere Meldung bei zu wenig Speicher), WebKit Autoloader 0.6.1 (zur Auswahl neben den älteren), PS5Upload 6.7.3 und AnyPad PS5 0.8.1-beta.
- **Behoben:** Das Abbrechen im PS4 PKG Dump & Image Converter hing fest, weil nur der äußere Prozess beendet wurde. Jetzt endet alles sofort, der Abbruch wird angezeigt und der Arbeitsordner im Hintergrund entfernt.

## v1.9.70 – 08.10.2026

- **Neu:** Aufgabe 1 nimmt auch ein Archiv (.zip, .7z oder .rar) mit dem Spielordner als Quelle; es wird in den Arbeitsordner entpackt, 7-Zip für .7z und .rar liegt bei.
- **Neu:** Geht beim Packen der Arbeitsspeicher aus, startet das Programm den Lauf selbst mit halb so vielen Kernen neu, bis zu dreimal.

## v1.9.69 – 08.10.2026

- **Neu:** Der Knopf „QR-Code“ zeigt die Adresse einer Weboberfläche der Konsole als QR-Code, den die Kamera des Handys liest; die App Dumper-Zeile nennt jetzt auch ihre laufende Version.
- **Neu:** Neuere Fassungen liegen bei: ps5upload 6.3.1, OnionHEN 0.9.0-beta2 und der WebKit Autoloader 0.6.0 (zur Auswahl neben den älteren).
- **Behoben:** In der Ansicht KONSOLE bleibt die Knopfleiste oben sichtbar und wird nicht mehr von den Seiten verdeckt.

## v1.9.68 – 07.10.2026

- **Behoben:** Die Einblendung des PS4-Hinweises während der Umwandlung warf seit v1.9.66 einen Fehler; Rückfragen und Meldungen kommen jetzt als oberstes Fenster nach vorn und lassen die Taskleiste blinken, und eine offene Rückfrage gilt nicht mehr als Stillstand.
- **Neu:** Bei der Konvertierung mehrerer Titel lässt sich die Rückfrage zu einer fehlerhaften param.json mit „Ja, für alle“ oder „Nein, für alle“ für den ganzen Lauf beantworten.

## v1.9.67 – 07.10.2026

- **Neu:** Im „PS4 PKG Dump & Image Converter“ wählst du bei mehreren Basispaketen eines Spiels selbst, welches gilt; Balken zeigen die Prozentzahl, die Suche nach Paketen wandert, und PS5-Pakete im Ordner werden neutral als „keine PS4-Pakete“ übersprungen.
- **Geändert:** Die Design-Namen heißen „Dunkel“, „Hell“ und „Metallisch“ (ohne PS3-Zusatz); die Rückfrage zur DLC-Einbettung nennt ihre Grenzen genauer.
- **Behoben:** Ein fertig geladenes Update meldet seinen erfolgreichen Abschluss und füllt den Balken auf 100 %.

## v1.9.66 – 07.10.2026

- **Neu:** Aufgabe 7 (AMPR EMU Manager) zeigt Ablageweg, Methode, Ablauf und Protokoll als Seite im rechten Bereich statt in eigenen Fenstern; im „PS4 PKG Dump & Image Converter“ öffnen die Quellknöpfe gleich die Auswahl, ein entpacktes Spiel lässt nur Abbilder zu, und die Knöpfe unter den Tabellen der Ansicht KONSOLE sind türkis.
- **Behoben:** Online-Updates für PS4-Spiele galten immer als „beschädigt“ (Sony prüft je Teil mit SHA-1); die verlangte Firmware steht als Fassung (z. B. 4.73) statt als Zahl.

## v1.9.65 – 07.10.2026

- **Neu:** WEITERE TOOLS → „PS4 PKG Dump & Image Converter“ vereint Entpacken zum Dump-Ordner, ffpfsc- und exFAT-Abbild, Paket aus Basis und Update, Updates bei Sony (PS4) und Senden an die Konsole, mit Gesamtfortschritt und Restzeit; „PS4 PKG → OTA“ und „PS4 PKG → ffpfsc“ gehen darin auf.
- **Neu:** Ansicht KONSOLE, Knopf 8: BFpilot, ein zweiter Dateimanager mit Weboberfläche (wird bei Bedarf selbst gesendet); Direct Stream entfällt. Das Programm steht jetzt unter GPL-3.0-or-later; AnyPad, Web File Manager, ps5upload, aria2, WK-AutoLoader und kstuff sind aktualisiert, der WebKit Autoloader v0.5.0 entfällt.
- **Behoben:** Die Auswahl der Knöpfe in der Ansicht KONSOLE springt nicht mehr auf den zuvor gewählten Knopf zurück; ein gedrückter Webdienst-Knopf bleibt hervorgehoben.

## v1.9.64 – 06.10.2026

- **Neu:** Lange Schritte (Prüfen, Prüfsummen, Übertragen, Arbeitskopie) zeigen Prozent und Restzeit in Statuszeile und Statusprotokoll; die Sammelkonvertierung zeigt Cover und Namen des jeweiligen Spiels; beim Wählen einer Quelle steht im Protokoll, was schon eingebaut ist und ob PlayGo nötig wäre; neues Kästchen „Dump-Ordner: Arbeitskopie vorher anlegen“.
- **Neu:** DPI v2 wird als OnionHEN-Plugin auf die PS5 gelegt; der WebKit Autoloader zeigt jeden Sendeschritt; Credits mit Bildern und Links der Entwickler.
- **Geändert/Behoben:** Meldungen und Rückfragen in der Optik des Programms, blaugraue Seitenleisten-Knöpfe, größeres Cover mit runden Ecken; die Sammelkonvertierung räumt Arbeitskopien nach jedem Spiel weg und bricht klar ab, wenn ein Quellordner während des Baus geleert wird.

---

## v1.9.63 – 06.10.2026

- **Neu:** Ansicht KONSOLE mit acht Knöpfen: „2. WebKit Autoloader“ ist eine Seite mit Fassungswahl, „5. CoolSysCent-Pro“ öffnet das PS5 Cooling & System Center, „6. ShadowMount+“ und „7. SMPlusGui“ öffnen ihre Weboberflächen (Payload wird bei Bedarf selbst gesendet) (Payload wird bei Bedarf selbst gesendet).
- **Neu:** Die Sammelkonvertierung nimmt Dump-Ordner als Quelle – mehrere in einem Dialog markieren oder einen Ordner voller Dumps wählen; WEITERE TOOLS → „PS4 PKG Dump & Image Converter“ fasst Lesen, Entpacken, Prüfen, Zusammenführen und Bauen von PS4-Paketen in einem Fenster zusammen, MicroMount ist entfernt.
- **Geändert:** Alle Fenster in runder Pillenoptik; das Hauptbild füllt nur noch den Bereich rechts der Seitenleiste (beide Bilder getrennt, Maße in den Einstellungen), die Seitenleiste ist wieder eckig mit mittigen Knopftexten; „Konsole & Payloads“ zeigt OnionHEN 0.9.0-beta1 und DPI v2 sowie die Versionen von ShadowMount+ und dem zweiten ELF-Loader.

---

## v1.9.62 – 04.10.2026

- **Neu:** Runde Oberfläche in Pillenform – Knöpfe, Eingabefelder und Klapplisten in den Ansichten UMWANDELN und KONSOLE, dazu schmalere, gleich breite Knöpfe in der Seitenleiste.
- **Neu:** WEITERE TOOLS → „ELF → EBOOT.BIN“ verpackt eine ELF-Datei als eboot.bin (Fake-SELF für gejailbreakte Konsolen), und „App direkt installieren“ lässt wählen, ob die Kachel unter Medien oder Spiele erscheint.
- **Behoben:** Die Beschriftungen „BEIM ERSTELLEN EINBAUEN“ und „BAUFORM“ wechseln beim Designwechsel ihre Schriftfarbe jetzt mit.

---

## v1.9.61 – 04.10.2026

- **Neu:** Der Knopf „FAQ“ links neben BENUTZERHANDBUCH öffnet häufige Fragen und Antworten – auf Deutsch oder Englisch, passend zur Sprache des Programms.
- **Neu:** Aufgabe 7 und der AMPR-Mitschnitt-Assistent warnen, wenn das gewählte Spiel in der ShadowMount+-Einstellung „fakelib_exclude“ steht – ShadowMount+ hängt dann für dieses Spiel keine fakelib ein.
- **Aktualisiert:** ShadowMount+ 1.7beta4 liegt bei.

---

## v1.9.60 – 04.10.2026

- **Neu:** Der Payload AnyPad PS5 (0.5.5-beta) liegt bei und macht Bluetooth-Controller wie DualShock 4, Xbox oder Switch Pro an der PS5 nutzbar; „Konsole & Payloads“ startet ihn und öffnet seine Kopplungsseite.
- **Aktualisiert:** Die eingebaute PFS-Engine MkPFS ist auf Fassung 1.1.0; die erzeugten Abbilder bleiben dieselben.
- **Aktualisiert:** Die mitgelieferten Payloads ps5-app-dumper (2.10) und aria2 (1.37.0-2) sind auf dem neuesten Stand.

---

## v1.9.59 – 04.10.2026

- **Neu:** Beim Durchsuchen der Bibliothek – auf dem Rechner und auf der PS5 – zeigt ein Fenster den Fortschritt mit Balken und Prozent und lässt sich abbrechen.
- **Neu:** Die Bibliothek listet auf dem Rechner auch Pakete (`.pkg`, `.fpkg`) mit Titel, Fassung, Firmware und Titelbild aus dem Paket; „Konvertieren“ öffnet bei einem PS4-Paket das Fenster „PS4 PKG → ffpfsc“ mit der Datei.
- **Geändert:** Das Durchsuchen ist deutlich schneller – ein Abbild wird nur noch beim ersten Mal geöffnet, und ein Spielordner, den du selbst als Suchordner einträgst, ist sofort ein Treffer; die Karten haben mehr Abstand zum Rand und zum Rollbalken.

---

## v1.9.58 – 03.10.2026

- **Neu:** Die Bibliothek zeigt ihre Titel als Karten über die ganze Breite (Titelbild, Plattform, Marken und die Knöpfe „Infos & Metadaten“, „Starten“, „Kopieren“, „Konvertieren“) mit Suche, Filtern und Sortierung in einer Kopfkarte; die Spalte rechts entfällt, die Angaben klappen am Knopf auf.
- **Neu:** Aufgabe 7 lässt die Fassung von AMPR EMU und – auf Wunsch – von PlayGo wählen; in der Liste steht die neueste oben und ist vorgewählt.
- **Geändert:** Titelbilder werden nur in der Nähe des sichtbaren Bereichs gebaut – Filtern, Sortieren und Rollen bleiben auch bei vielen Titeln flott.

---

## v1.9.57 – 03.10.2026

- **Neu:** In den Einstellungen stellt der Abschnitt „Anzeige“ die Skalierung (Schieberegler) und die Bildschirmauflösung (Klappliste) von Hand ein; automatisch bleibt die Vorgabe, was du wählst, bleibt bestehen, und ein Knopf stellt alles zurück.
- **Neu:** 20 neue Hintergrundbilder für den Hauptbereich (1920 × 1200) und 20 für die Seitenleiste (500 × 1200); auf einem 1920 × 1200-Schirm wird nichts mehr hochgerechnet. Helle Bilder sind für das Design Hell gedacht – in den dunklen Designs weisen die Einstellungen darauf hin, dass die Schrift darauf schlecht zu lesen ist.
- **Aktualisiert:** Der mitgelieferte Game Compressor ist auf Fassung 1.1.1.

---

## v1.9.56 – 02.10.2026

- **Neu:** Aufgabe 1 baut AMPR EMU (auch als Asset-Pack), PlayGo oder BACKPORT auf Wunsch in einen Dump-Ordner ein – vorher fragt das Programm, ob im Original oder in einer Sicherung eingebaut wird.
- **Neu:** „Konsole & Payloads“ kennt acht weitere Dienste (CheatRunner, App Dumper, Game Compressor, SMPlusGui, aria2, zftpd, GDB-Server, ps5debug-NG); dazu liegen 19 weitere Payloads bei, und ShadowMount+ (1.7beta3), CheatRunner, ps5upload, zftpd und WebKit Autoloader sind aktualisiert. Das Fenster des WebKit Autoloaders nennt die mitgelieferte Fassung.
- **Geändert:** „PKG BAUEN“ ist entfallen; „PKG lesen“ heißt jetzt „PS4 & PS5 PKG lesen“, „PKG entpacken“ heißt „PS4 PKG → Dump Ordner“. Der AMPR-Mitschnitt-Assistent prüft vorab ShadowMount+ auf der Konsole und stellt nach dem Lauf alles zurück. Der Diagnosebericht meldet ein hochgerechnetes Hintergrundbild nur noch, wenn man die Hochrechnung sieht.

---

## v1.9.55 – 01.10.2026

- **Neu:** Prospero Manager (Alles-in-einem-Weboberfläche für Dateien, PKGs, Spielstände und Payloads) ist in „Konsole & Payloads" eingebunden und hat einen eigenen Knopf „4. Prospero Manager" in der Ansicht KONSOLE – ein Druck schickt das Payload bei Bedarf selbst und öffnet anschließend die Weboberfläche.
- **Neu:** ShadowMount+ hat jetzt ebenfalls eine Weboberfläche in „Konsole & Payloads", dazu eine ausführliche Anleitung zu AMPR-Asset-Packs mit eigenem Knopf in der Titelleiste neben BENUTZERHANDBUCH.
- **Aktualisiert:** ps5-app-dumper, WebKit Autoloader und ps5upload auf ihre jeweils neueste Fassung.

---

## v1.9.54 – 30.09.2026

- **Neu:** AMPR-Mitschnitt-Assistent (WEITERE TOOLS) – überträgt einen Aufnahme-Bau des AMPR EMU auf die PS5, führt durch mehrere kurze Spieldurchläufe und erzeugt daraus automatisch ein Packprofil, das beim nächsten Packen des Titels verwendet wird.
- **Aktualisiert:** WebKit Autoloader auf v0.5.0 sowie die mitgelieferten Konsolen-Werkzeuge PKG Manager, Payload Manager, PS5Upload und OffAct auf ihre jeweils neueste Fassung.

---

## v1.9.52 – 28.09.2026

- **Neu:** WebKit Autoloader aktualisiert – der Installer enthält jetzt den Payload-Manager v0.5.1 (fix2).
- **Behoben:** Ob ein AMPR EMU eingebaut ist, richten Infobox, Bibliothek und die Warnungen beim Einbau jetzt einheitlich nach ShadowMount+ 1.7 – ein „fakelib2“ im Spielordner wird dabei wieder berücksichtigt.

---

## v1.9.51 – 27.09.2026

- **Neu:** Die Bibliothek ist neu gestaltet – Titel als Karten, Umschalter für Quelle und Ansicht, Sortierung auch für die Kacheln, kleine Titelbilder in der Liste.
- **Neu:** Die Bibliothek zeigt, ob ein Spiel schon AMPR EMU, PlayGo, BACKPORT oder ein Asset-Pack enthält, und „Auf PS5 starten“ startet den gewählten Titel direkt auf der Konsole (über websrv).
- **Behoben:** Beim Anklicken eines Spiels springen die Titelbilder in der Kachelansicht nicht mehr.

---

## v1.9.50 – 27.09.2026

- **Neu:** WK Autoloader v1.0.5 liegt bei und steht in „Konsole & Payloads“ zur Verfügung.
- **Geändert:** Die mitgelieferten kstuff-Payloads sind auf die zwei aktuellen Fassungen reduziert – kstuff v1.13 dr Beta4 (drakmor) und kstuff lite v1.11 Beta (EchoStretch); ältere kstuff-Builds wurden entfernt.

---

## v1.9.49 – 27.09.2026

- **Geändert:** Mitgelieferter unjail-Payload (unjail-ps5app-payload) auf v1.2 aktualisiert.

---

## v1.9.48 – 27.09.2026

- **Geändert:** Mitgelieferte Payloads aktualisiert – PKG Manager auf 1.4.0 und ShadowMount+ auf 1.7beta2. In „Konsole & Payloads“ wird jeweils automatisch die neueste Fassung verwendet.

---

## v1.9.47 – 27.09.2026

- **Neu:** In den Einstellungen unter „Darstellung“ regeln Schieberegler wieder, wie stark das Hintergrundbild durch Pfad-Karte, Knopfleiste und Status-Log scheint, sowie Helligkeit und Kontrast beider Bilder. Die Vorgaben lassen die Oberfläche unverändert.
- **Behoben:** Das Einstellungsfenster öffnet in normaler Größe statt schmal, und beim Scrollen verstellen sich keine Auswahllisten mehr.

---

## v1.9.46 – 27.09.2026

- **Neu:** Weboberflächen der Konsole (Payload-Manager, Garlic, Web-Dateimanager …) öffnen unter Windows im Programm und füllen dort die ganze Fläche; unter Linux und macOS weiter im Browser.
- **Neu:** Die Dienstetabelle zeigt die Version jedes Payloads, und die Firmware steht wie auf der Konsole, etwa „12.00“.
- **Geändert:** Das Programm startet immer in der Ansicht UMWANDELN.

---

## v1.9.45 – 26.09.2026

- **Neu:** Beim Start sucht das Programm die PS5 und verbindet sich – fehlt der ELF-Loader, lädt es ihn über den Payload Manager, dazu FTP-Server und Kernel-Protokoll. Dienste starten in Sekunden statt in einer halben Minute.
- **Neu:** „Konsole & Payloads“ und „Spielstände“ sind Seiten der Ansicht KONSOLE; die Bibliothek installiert Homebrew-Apps aus ihrem ZIP und nennt zu installierten Spielen Fassung und Firmware.

---

## v1.9.44 – 25.09.2026

- **Neu:** Die **Bibliothek** ist eine Seite der Ansicht KONSOLE – für den Rechner oder die PS5, mit Holen und Senden, App-Dumper, Firmware-Abgleich, Update-Hinweis und einheitlichem Umbenennen.
- **Behoben:** Viele Fehler aus einer vollständigen Durchsicht – „Abbrechen“ greift jetzt überall, das Fenster wartet nicht mehr auf langsame Laufwerke, und die englische Oberfläche ist vollständig übersetzt.
- **Geändert:** Beim Start legt das Programm kein Zertifikat und keine Virenschutz-Ausnahmen mehr an. Neue Payload-Fassungen, unter anderem ShadowMount+ 1.7beta1 und PKG Manager 1.2.4.

---

## v1.9.43 – 23.09.2026

- **Neu:** Die Ansicht **KONSOLE** ist fertig: Dienste-Ampel mit Payload-Start, Spiel holen, Zurückspielen, Spielstände und Kernel-Protokoll – und rechts der **Zustand der Konsole** (findet die PS5 auch im Ruhemodus).
- **Neu:** Der Ordner **libs** nimmt eine eigene Bibliothek zum Lesen von PS5-Paketen auf.
- **Neu:** PKG Manager 1.2.2 und die ActRemoteLink-Payloads liegen bei.

---

## v1.9.42 – 22.09.2026

- **Neu:** Umschalter **KONSOLE › / ‹ UMWANDELN** oben in der Seitenleiste – eine zweite Ansicht mit eigenen Knöpfen für die Arbeit mit der Konsole. Die Knöpfe stehen, ihre Funktionen kommen in den nächsten Versionen.

---

## v1.9.41 – 22.09.2026

- **Behoben:** Gesperrte Knöpfe sahen aus wie bedienbare; jetzt sind sie grau – auch wenn sie gerade unter der Maus gesperrt werden.

---

## v1.9.40 – 22.09.2026

- **Anleitung „fakelib – neue Methode“** um ShadowMount+ 1.7beta2 ergänzt: Backports wirken jetzt auch bei installierten PKGs, Emulator-Dateien dort nicht.

---

## v1.9.39 – 21.09.2026

- **Neu: PKG entpacken** (WEITERE TOOLS) – macht aus einer PS4-`.pkg` (Spiel, Patch oder DLC) einen Spielordner, mit Fortschrittsanzeige und Abbrechen.
- PS5-Pakete werden erkannt, lassen sich aber nicht entpacken.

---

## v1.9.38 – 21.09.2026

Eine Sicherung, die auf Erkennung baute, hält nicht. Jetzt hält sie immer.

### Was gemessen wurde

`Arkanoid – Eternal Battle` ist **kein** Unity-Titel – die Engine-Erkennung fand nichts, und das Programm ließ deshalb die gepackten Originaldateien entfernen. Das Abbild **stürzte an der Konsole ab**. Dieselbe Quelle, dieselben Bänder, aber mit den Originalen daneben: läuft.

Damit sind es **zwei von zwei** Versuchen ohne Originale, die abgestürzt sind – vorher schon *Ghost of Yotei*. Und bis heute hat **kein** Titel gezeigt, dass die Bänder überhaupt gelesen werden.

Beim Nachsehen fanden sich in Arkanoid `.gnf`-Texturatlanten bis 357 MB und zehn FMOD-`.bank`-Dateien. FMOD liest über eigene Datei-Rückrufe, große Atlanten werden eingeblendet – beides läuft am AMPR EMU vorbei. Die Erkennung kannte nur fünf Unity-Dateinamen.

### Was sich ändert

Solange das Packprofil **vom Programm** stammt, bleiben die gepackten Originaldateien jetzt **immer** stehen – auch wenn Sie „Originale weglassen“ gewählt haben. Eine Liste von Engines kann das nicht leisten: Sie müsste jede künftige schon kennen, und der Fehlschlag trifft Sie erst an der Konsole.

Die Engine-Erkennung bleibt, aber ihre Rolle hat sich gedreht. Sie sperrt nicht mehr – sie **erklärt**. Wird Unity erkannt, steht der Name samt gefundenen Dateien im Protokoll; sonst steht dort die allgemeine Begründung mit dem Arkanoid-Beleg.

### Der Weg ohne Originale bleibt offen

Er führt über ein **eigenes Packprofil aus Konsolen-Mitschnitten**: eine Datei `<Name des Dump-Ordners>_ampr_pack.toml` neben den Dump-Ordner legen. Wer aus Mitschnitten packt, weiß, was der Titel wirklich über APR liest – dann entscheidet er, nicht das Programm. Daran hat sich nichts geändert.

**Was das praktisch heißt:** Ein Abbild mit Asset-Pack wird über den normalen Weg nicht mehr kleiner als die Quelle, sondern größer – es enthält Originale und Bänder. Der Gewinn an Dateizahl bleibt (bei Arkanoid 1167 lose Dateien gegenüber 32 plus vier Bändern), die Ersparnis an Platz nicht.

---

> **Zum Stand v1.9.37:** Der Knopf „Asset-Pack bauen“ ist auch auf der Kommandozeile erreichbar (`--ampr-action ampr_assetpack`), und der ShadowMount+-Editor kennt die sechs neuen Einstellungen aus 1.7.

---

## v1.9.37 – 21.09.2026

Der Knopf aus v1.9.36 auch auf der Kommandozeile – und eine Größenangabe, die so nicht stimmte.

### `--ampr-action ampr_assetpack`

Der Knopf „Asset-Pack bauen“ gab es in v1.9.36 nur im Fenster. Die Kommandozeile kannte die Aktion nicht, und ihr Hilfetext behauptete weiterhin, Aufgabe 7 baue keine Bänder. Beides ist berichtigt:

```
--ampr-action ampr_assetpack --ampr-variant test-pack
```

Statt `--ampr-variant` geht auch die Schreibweise aus der Klappliste in einem Stück: `--ampr-version "0.4.2.1 test-pack"`.

Der Lauf beginnt **gar nicht**, wenn die Fassung keine Bänder lesen kann oder gar keine angegeben ist. Vorher zu prüfen ist hier wichtiger als im Fenster: Auf der Kommandozeile sitzt niemand davor, der eine Meldung nach einer halben Stunde noch liest.

### ShadowMount+ 1.7: sechs neue Einstellungen im Editor

ShadowMount+ 1.7 bringt Einstellungen mit, die der Editor noch nicht anbot. Nachgetragen, mit den Voreinstellungen von 1.7:

| Einstellung | Vorgabe | Wofür |
| --- | --- | --- |
| `api_enabled` | `1` | Die HTTP/JSON-Schnittstelle, über die das Programm die Konsole nach Spielen und Abbildern fragt |
| `nested_pfs_index_cache` | `0` | Fordert vor dem Einhängen den komprimierten Offset-Index eines verschachtelten PFS an |
| `fan_target_temperature` | `system` | Lässt die Lüfterregelung bei der Konsole |
| `auto_remove_missing_games` | `0` | Trägt fehlende Spiele aus der Systembibliothek aus |
| `auto_remove_games_with_dlc` | `0` | Dasselbe für Spiele mit installiertem DLC |
| `auto_remove_missing_delay_seconds` | `300` | Wartezeit davor |

Die drei `auto_remove_*` bleiben bewusst auf **aus**: Ein abgezogener USB-Stick ist kein Löschauftrag, und das Programm legt keine Konfiguration an, die auf der Konsole von selbst etwas austrägt.

**Eine vorhandene `config.ini` war nie in Gefahr.** Der Editor gibt Einstellungen, die er nicht kennt, unverändert weiter – ein vollständiger Durchlauf mit einer echten 1.7-Konfiguration erhielt alle 39 Einträge samt Werten und Kommentaren. Die neue Liste greift nur, wenn auf der Konsole noch gar keine Datei liegt. Eine Prüfung hält das jetzt fest, und zwar mit frei erfundenen Einstellungsnamen – so misst sie das Weitergeben und nicht die Liste.

### Korrektur: Ein Asset-Pack macht das Abbild nicht zwangsläufig größer

In den Texten zu v1.9.36 stand, ein nachgerüstetes Asset-Pack mache das Backup „größer, nicht kleiner“. An einem echten Abbild nachgemessen stimmt das so nicht:

| | vorher | nachher |
| --- | --- | --- |
| Abbilddatei | 364.904.448 B | 275.972.096 B |
| Dateien darin | 63 | 71 |
| **Inhalt** | 260.935.330 B | 271.961.880 B |

Der **Inhalt** wächst – um 4,2 %, denn die Originale bleiben und die Bänder kommen dazu. Die **Datei** wurde trotzdem um 24 % kleiner: Das Ausgangsabbild hatte 28,5 % Verschnitt, und der eingebaute exFAT-Schreiber packt ohne freie Zuordnungseinheiten.

Verlässlich ist also nur der Satz über den Inhalt. Wie sich die Dateigröße ändert, entscheidet die Quelle.

---

> **Zum Stand v1.9.36:** Der AMPR-EMU-Manager (Aufgabe 7) rüstet ein Asset-Pack in ein **fertiges** Backup nach – auf Knopfdruck, für Ordner, `.ffpfsc`, `.exFAT` und `.ffpkg`.

---

## v1.9.36 – 20.09.2026

Ein Asset-Pack nachträglich in ein fertiges Backup bauen.

### Der Knopf „Asset-Pack bauen“ in Aufgabe 7

Bisher entstanden AMPR-EMU-Asset-Pack-Bänder nur beim **Erstellen** eines Abbilds – über das Kästchen „AMPR EMU“ und die Methode „Asset-Pack“. Ein fertiges Backup ließ sich nur nachrüsten, indem man es noch einmal durch eine der Aufgaben 1 bis 6 schickte.

Jetzt macht es der **AMPR-EMU-Manager** direkt: Quelle wählen, im Fenster eine AMPR-Fassung auswählen, auf **Asset-Pack bauen** drücken. Alle vier Quellen, die Aufgabe 7 ohnehin annimmt, sind dabei – **Ordner**, `.ffpfsc`, `.exFAT` und `.ffpkg`. Umhüllende Formate werden nach dem Packen wieder zurückgepackt.

Gepackt wird erst, wenn `ampr_emu.index` steht: Das Packwerkzeug liest ihn, um die fileIds zu vergeben. Ein danach neu gebauter Index würde die fertigen Bänder unbrauchbar machen.

### Gepackt wird mit der Fassung, die im Fenster steht

Gesucht wird nichts automatisch – es zählt die Fassung, die oben im Auswahlfeld steht. Bänder lesen kann nur eine Fassung der Bauart **test-pack** oder **test-debug-pack**. Steht die Auswahl auf einer anderen, sagt das Fenster es sofort, statt eine halbe Stunde zu packen und am Ende Bänder zu hinterlassen, die niemand liest.

Fehlt `ampr_emu.index` im Spielordner, bricht der Lauf mit einem klaren Satz ab. Der Weg ist dann erst **Nur Index neu bauen**, danach das Asset-Pack.

### Die Originale bleiben liegen

Aufgabe 7 fragt **nicht**, ob gepackte Originaldateien entfernt werden sollen – sie bleiben immer. Der **Inhalt** wächst dadurch: Das Ergebnis enthält Originale und Bänder. Ob auch die Abbilddatei wächst, hängt vom Verschnitt der Quelle ab – siehe die Messung unter v1.9.37. Wer ein verlässlich kleineres Abbild möchte, baut es über die Aufgaben 1 bis 6 neu und beantwortet dort die Frage nach den Originalen.

Ein Gegenstück zum **Entfernen** gibt es bewusst nicht. Sobald ein Abbild einmal ohne Originale gebaut wurde, sind die Bänder die einzige Kopie der Spieldaten – ein „Asset-Pack entfernen“ würde sie löschen.

---

> **Zum Stand v1.9.35:** Dasselbe Format noch einmal bauen – mit Asset-Pack, PlayGo oder BACKPORT – geht in **allen** Aufgaben 2 bis 6 und für **jedes** Abbildformat.

---

## v1.9.35 – 20.09.2026

Dasselbe Format noch einmal bauen – jetzt überall und für alles.

### Was kaputt war

In v1.9.34 war `.exFAT` zu `.exFAT` freigegeben, aber die **Auswahlliste** bot es nie an: Sie warf das Selbst-Ziel unabhängig davon immer hinaus. Es gibt zwei Tore – die Liste im Auswahlfeld und die Prüfung beim Start –, und nur das zweite war geöffnet. Wer es benutzen wollte, kam gar nicht erst hin.

### Was jetzt gilt

Eine Regel statt einer Liste von Sonderfällen: **Quelle und Ziel dürfen dasselbe Format haben, sobald beim Bauen etwas hineinkommt.** Als „etwas“ zählt der AMPR-EMU-Asset-Pack, der **PlayGo-Stub** oder **BACKPORT** – PlayGo zählte bisher überhaupt nicht mit.

Das gilt in den **Aufgaben 2 bis 6** und für **jedes** Abbildformat:

| Format | Quelle und Ziel gleich? |
| --- | --- |
| `.ffpfsc` / `.ffpfs` | mit Asset-Pack, PlayGo oder BACKPORT |
| `.exFAT` | **immer** – in der Liste als „.exFAT (neu bauen)“ |
| `.ffpkg` | **immer** – in der Liste als „.ffpkg (neu validieren)“ |

Ohne Einbau bleibt das Ziel aus der Liste: Der Lauf wäre eine Kopie derselben Datei. `.exFAT` und `.ffpkg` sind ausgenommen, weil sie ohnehin vollständig entpackt, neu gebaut und dabei geprüft werden – der Zusatz in der Liste macht das sichtbar, sonst sähe der Eintrag wie ein Fehler aus.

### Damit das nicht wieder auseinanderläuft

Eine neue Prüfung geht **jede** Kombination aus Aufgabe, Format und Einbau-Zustand durch und verlangt, dass Auswahlliste und Startprüfung dasselbe sagen. Genau daran lag der Fehler in v1.9.34.

---

> **Zum Stand v1.9.34:** Ein vorhandenes `.exFAT`-Backup lässt sich in **einem** Lauf mit einem AMPR-EMU-Asset-Pack nachrüsten – Aufgabe 6, `.exFAT` als Quelle **und** als Ziel. Vorher brauchte es zwei Läufe.

---

## v1.9.34 – 20.09.2026

Ein exFAT-Backup nachrüsten, ohne zweimal zu starten.

### Was fehlte

Wer ein `.exFAT`-Backup hatte und ein Asset-Pack hineinbauen wollte, kam nicht direkt hin: `.exFAT` als Quelle **und** Ziel lief in „Quelle und Zielformat sind identisch“, und einen Weg dafür gab es im Programm gar nicht. Blieben zwei Läufe – erst nach Dump-Ordner, dann zurück – oder ein Formatwechsel.

Bei `.ffpfsc` gibt es den Weg seit v1.9.20, bei `.ffpkg` baut Aufgabe 4 sie ohnehin neu auf. Nur exFAT fehlte.

### Was jetzt geht

In **Aufgabe 6** wählst du die `.exFAT` als Quelle und `.exFAT` als Ziel, hakst AMPR EMU an und stellst die Methode auf *Neue Methode (Asset-Pack)*. Das Abbild wird entpackt, das Pack eingebaut, und daraus entsteht das neue Abbild – in einem Zug, mit Fortschritt, und der Zwischenordner verschwindet danach wieder.

Dasselbe Ziel wie die Quelle lässt sich weiterhin **nur** mit Asset-Pack wählen. Ohne ihn wäre der Lauf eine Kopie derselben Datei.

An einem echten Spiel nachgemessen (253 MB): aus 72 Dateien im Backup wurden 79 im Ergebnis – Manifest, Laufzeitdatei, Prüfsummen und vier Bänder kamen dazu –, 253,8 MB wurden 264,6 MB, Dauer 12 Sekunden. Der Quell-Dump blieb unverändert.

### Aufgabe 6 kann jetzt alle drei Formate neu bauen

Beim Nachzählen ist eine zweite Lücke aufgefallen: Aufgabe 6 versteht sich als *die Aufgabe für alle Fälle*, ließ aber zwei von drei Formaten nicht als Ziel zu, wenn die Quelle dasselbe Format hatte – obwohl die Wege dahinter längst da waren. Eine `.ffpkg` neu aufzubauen ging in Aufgabe 4 anstandslos, in Aufgabe 6 kam „Quelle und Zielformat sind identisch“.

Jetzt gilt in Aufgabe 6 für alle drei Abbildformate dasselbe:

| Format | Selbst-Ziel |
| --- | --- |
| `.ffpfsc` | nur mit Asset-Pack |
| `.exFAT` | nur mit Asset-Pack |
| `.ffpkg` | immer (sie wird ohnehin neu aufgebaut) |

An Aufgabe 2 und 4 ändert sich nichts.

### Warum nicht einfach hineinschreiben

Weil in einem fertigen exFAT-Abbild dieses Programms **kein Platz** ist. Nachgemessen: 95 Zuordnungseinheiten, 95 davon belegt, null frei. Eine Datei nachträglich hineinzulegen hieße, das Abbild zu vergrößern und dabei Bootbereich, Dateizuordnungstabelle und Belegungskarte neu zu schreiben – also neu bauen, nur mit mehr Risiko. Dazu kommt, dass das Packwerkzeug auf einem echten Ordner arbeitet und nicht auf einem Abbild.

Du brauchst deshalb einmal die Spielgröße an freiem Platz im Arbeitsordner.

---

> **Zum Stand v1.9.33:** Spiele auf Unity lesen ihre Daten am AMPR EMU vorbei. Bei ihnen bleiben die gepackten Originale jetzt liegen, auch wenn du „weglassen“ gewählt hast – sonst startet das Spiel nicht. Wer ein eigenes Packprofil aus Konsolen-Mitschnitten danebenlegt, entscheidet weiterhin selbst.

---

## v1.9.33 – 20.09.2026

Warum ein Abbild ohne Originale bei manchen Spielen nicht startet – und was das Programm jetzt daraus macht.

### Die Bänder bedienen nicht jeden Lesevorgang

Ein Asset-Pack liefert nur, was ein Spiel über APR liest. Was eine Spiel-Engine mit gewöhnlichem Datei-Zugriff holt, muss als richtige Datei im Abbild liegen – nach „Originale weglassen“ ist es sonst schlicht weg.

An der Konsole gemessen: Ein Unity-Spiel, ohne Originale gebaut. Der Emulator meldete für fünf Dateien der Unity-Laufzeit „No such file or directory“ – er hat sie also nicht aus den Bändern bedient. Im ganzen Mitschnitt stand **keine einzige** Zeile der Pack-Schicht, und das Spiel beendete sich kurz nach dem Start. Dasselbe Spiel mit denselben Bändern **und** den Originalen daneben lief durch.

### Was jetzt gilt

Das Programm erkennt solche Titel an ihren Laufzeitdateien (`data.unity3d`, `globalgamemanagers`, `global-metadata.dat`, `ScriptingAssemblies.json`, `RuntimeInitializeOnLoads.json`) und **lässt die Originale stehen**, auch wenn du das Weglassen gewählt hast. Im Protokoll steht, was gefunden wurde und warum. Das Abbild wird dadurch nicht kleiner – aber es startet.

Von 31 echten Spiel-Dumps sind 12 solche Titel. Die IL2CPP-Metadaten (`global-metadata.dat`) wandern außerdem nie mehr in ein Band, so wie schon die PlayGo-Dateien.

Warum das Programm nicht einfach alle fünf Dateien vom Packen ausnimmt: In dem Abbild, das abstürzte, waren 197 von 259 Dateien gepackt und entfernt – vier der fünf Namen waren dabei. Da aber keine einzige Zeile der Pack-Schicht im Mitschnitt steht, ist nicht belegt, dass für diesen Titel überhaupt *eine* gepackte Datei bedient wurde. Vier Namen mehr auszuschließen hieße raten, dass die übrigen 193 tragen. Und `data.unity3d` trägt bei vielen Titeln den gesamten Spielinhalt – lose gelassen bliebe vom Pack ohnehin nichts.

### Dein eigenes Packprofil hat Vorrang

Legst du eine Datei mit dem Namen deines Dump-Ordners und der Endung `_ampr_pack.toml` **neben** den Dump-Ordner – etwa `Mein Spiel_ampr_pack.toml` neben `Mein Spiel\` –, nimmt das Programm sie, schreibt sie nie um und hält dich auch nicht mehr auf. Wer aus Konsolen-Mitschnitten packt, weiß selbst, was der Titel über APR liest. Bisher war das gar nicht möglich: Gepackt wird in einem Ordner neben der Arbeitskopie, und die liegt in einem frisch erzeugten temporären Ordner.

Wählst du „weglassen“ und das Profil stammt vom Programm, steht der Vorbehalt jetzt gleich beim Bau im Protokoll: Es kann nicht wissen, was dein Titel wirklich über APR liest.

### Der Text beim Vermessen der Quelle blinkte

Während das Programm die Quelle vermisst, steht rechts neben dem Balken, wie weit es ist. Dieser Text wurde einmal je Sekunde geschrieben und 100 Millisekunden später vom Anzeige-Takt wieder gelöscht – am Widget nachgemessen war er **5 % der Zeit zu sehen** und blinkte ständig auf. Jetzt steht er durchgehend da (98 % der Zeit gemessen) und verschwindet erst, wenn das Vermessen fertig ist. Bei einem großen Dump dauert diese Phase Minuten bis Stunden.

### Beim Verschieben ins Ziel sah man gar nichts

Am Ende der Wege, die einen Dump-Ordner abliefern, wandert das Ergebnis aus dem Arbeitsordner ins Ziel. Liegt das Ziel auf **demselben** Datenträger, wird nur umbenannt – das dauert nichts. Liegt es auf einem **anderen**, wird jede Datei wirklich kopiert, und das geschah bisher vollständig stumm: Der Balken stand bei 95 %, das Feld daneben war leer, und bei einem Spielordner sind das zig Gigabyte. Jetzt sagt das Programm im Protokoll, dass über Laufwerksgrenzen kopiert wird, und zeigt Fortschritt, Menge und Tempo wie beim Anlegen der Arbeitskopie.

### Kein langer Vorgang mehr ohne Anzeige

Beide Befunde oben gehören zur selben Klasse: Etwas läuft minutenlang und sagt nichts. Damit das nicht wieder wächst, durchsucht eine neue Prüfung das ganze Programm nach Vorgängen, die über einen ganzen Ordnerbaum laufen, und meldet jeden, der überhaupt nichts anzeigt. Der Bestand ist durchgesehen: Was dort noch steht, läuft über kleine, feste Ordner oder räumt auf. Kommt etwas Neues dazu, fällt die Prüfung.

### Wenn der Arbeitsspeicher ausgeht

Ging während eines Laufs der Arbeitsspeicher aus, endete die Meldung im Fenster mit einem Doppelpunkt und nichts dahinter – diese Fehlerart trägt nämlich keinen Text. Jetzt steht dort ein Satz, der sagt, was los ist, samt dem tiefsten während des Laufs gemessenen Wert. Und schon vor dem Start warnt das Programm, wenn weniger als 1 GB frei ist – bei 0,8 GB brach ein Packlauf ab, nach dem Schließen anderer Programme lief derselbe Lauf durch.

---

> **Zum Stand v1.9.32:** Die Filmordner eines Spiels werden jetzt aus dem Ordnerbaum gelesen statt geraten – das Packwerkzeug unterscheidet Groß- und Kleinschreibung, und deshalb landeten bei einem echten Spiel 17 von 17 Filmen im Band, obwohl die Ausschlussliste „movies" kannte.

---

## v1.9.32 – 20.09.2026

Filme blieben trotz Ausschlussliste im Band. Ursache: Groß- und Kleinschreibung.

### Was war

Beim Prüfen der Reparatur aus v1.9.31 an einem echten Spiel („Wer wird Millionär") fiel auf: Alle 17 Filme lagen im Band, obwohl `movies/**` in der Ausschlussliste steht. Der Ordner heißt dort `Media/StreamingAssets/**Movies**/` – mit großem M. Das Packwerkzeug vergleicht Muster **schreibungsgenau**, `movies` trifft also `Movies` nicht.

### Was jetzt gilt

Das Programm liest die Film- und Videoordner (`movie`, `movies`, `video`, `videos` – in jeder Schreibung) **aus deinem Spielordner** und schließt sie in genau der dort vorhandenen Schreibweise aus. Dasselbe gilt für die Systemdateien: `playgo.pgm`, `*.packman` und die `pgc_*`-Dateien werden ebenfalls im Ordner gesucht, damit auch ein Spiel mit `PlayGo.pgm` richtig gepackt wird statt den Bau anzuhalten.

Nachgemessen am selben Spiel, mit dem Werkzeug des Entwicklers als Prüfer:

| | gepackt | lose | Filme im Band |
| --- | --- | --- | --- |
| vorher | 214 | 45 | 17 von 17 |
| jetzt | 197 | 62 | **0 von 17** |

Landet trotzdem ein Video in einem Band – etwa mit einem eigenen Packprofil –, sagt es das Programm im Protokoll. Abgebrochen wird deswegen nicht: Belegt ist nur, dass alle veröffentlichten Profile Filme lose lassen, nicht dass ein gepacktes Video ein Spiel anhält.

---

> **Zum Stand v1.9.31:** Das Asset-Pack packte Dateien mit, die das System selbst liest – allen voran `playgo.pgm`. Wurden die Originale danach entfernt, stürzte das Spiel kurz nach dem Start ab. Das ist behoben, und ein zweiter Riegel bricht den Bau ab, falls es doch wieder passiert.

---

## v1.9.31 – 20.09.2026

Asset-Packs: Spiele stürzten kurz nach dem Start ab. Die Ursache ist gefunden und doppelt abgesichert.

### Warum kein Spiel mit Asset-Pack lief

Beim Packen wanderten auch Dateien in die Bänder, die **das System selbst liest** – nicht der AMPR EMU: `cache_ps5/playgo.pgm`, `cache_ps5/game.sprig.packman` und die `pgc_*_dummy_file`. Solange die Originale liegen blieben, fiel das nicht auf. Wer aber beim Bau „Originale weglassen” wählte, bei dem wurden genau diese Dateien aus dem Spielordner **gelöscht** – und PlayGo liest sie an der Emulation vorbei. Das Spiel fragte, bekam nichts und stürzte rund eine Sekunde nach dem Start ab.

Nachgemessen an einem echten Abbild (Ghost of Yotei, 96,7 GB): Das Manifest führte 84.182 von 84.219 Dateien als gepackt, darunter alle genannten Systemdateien; im Abbild lagen danach noch 57 Dateien. Der Absturz sieht auf der Konsole gleich aus, egal welche Fassung des AMPR EMU eingebaut ist – geprüft mit 0.3.6.6 und 0.4.2.1.

Jetzt gilt: Diese Dateien landen **nie** in einem Band. Ebenso bleiben Filme (`movies/`) außen vor – so halten es auch die veröffentlichten Packprofile für Ghost of Yotei, Final Fantasy VII Rebirth und Spider-Man 2.

### Der zweite Riegel

Die Ausschlussliste allein genügt nicht, denn ein eigenes Packprofil kann sie umgehen. Deshalb sieht das Programm jetzt zusätzlich ins **fertige Manifest**: Steht dort eine solche Systemdatei als gepackt, bricht der Bau ab, **bevor** irgendetwas in den Spielordner übernommen oder gelöscht wird – mit einer Meldung, die die Datei nennt.

### Was die Konsole braucht, steht jetzt beim Bauen im Protokoll

Ein Asset-Pack hängt nicht nur am Abbild, sondern auch an zwei Einstellungen von ShadowMount+ – und je nach Spiel am PlayGo-Stub. Das Programm schreibt diese Punkte jetzt ans Ende des Baus, für genau das Abbild, das gerade entstanden ist:

- **`backport_fakelib=1`** in der `config.ini` von ShadowMount+ hängt den Ordner `fakelib` aus dem Abbild nach `common/lib` – nur so wird der eingebaute AMPR EMU überhaupt geladen. Das ist die Voreinstellung.
- **`global_fakelib_priority`** steht voreingestellt auf `game`, die Fassung aus dem Abbild gewinnt also. Steht dort `global` und liegt in `/data/shadowmount/fakelib` ein eigenes `libSceAmpr.sprx`, gewinnt jenes – und muss dann ebenfalls pack-fähig sein.
- **PlayGo:** Erklärt der Titel Sprach- oder Szenariopakete, gehört der Stub mit ins Abbild, sonst wartet das Spiel auf Pakete, die nie kommen.

Dieselben Punkte stehen jetzt auch im Benutzerhandbuch im Abschnitt zur neuen Methode.

### Was das für vorhandene Abbilder heißt

Ein Abbild, das mit „Originale weglassen” gebaut wurde, lässt sich nicht reparieren: Die Dateien fehlen darin physisch. Es muss neu gebaut werden. Die Anleitung des Entwicklers empfiehlt ohnehin, jedes Spiel **zuerst mit behaltenen Originalen** zu testen – so ist es auch voreingestellt.

---

## v1.9.30 – 20.09.2026

Der Treiber von OSFMount lässt sich jetzt im Programm einrichten – und „App direkt installieren“ erkennt einen Erfolg auch ohne Antwort der Konsole.

### OSFMount: Punkt 19 richtet den fehlenden Treiber ein

OSFMount braucht zum Einhängen seinen Treiber `osfdisk`, und der gehört zu einem virtuellen Gerät, das es von selbst nicht gibt. Fehlte nur dieser Treiber, bot der Diagnosebericht bisher einen `pnputil`-Befehl an. Der legt das Treiberpaket aber nur ab und installiert es auf vorhandene Geräte – das virtuelle Gerät legt er nicht an, und so blieb der Treiber aus.

Jetzt erledigt das **Punkt 19 (OSFMount installieren)** unter „Was man sonst ev. noch braucht“. Ist OSFMount schon da und fehlt nur der Treiber, wird nichts heruntergeladen: Das Programm legt das Gerät an und installiert den Treiber aus dem Programmordner von OSFMount. Lässt eine frische stille Installation den Treiber aus, holt es ihn gleich danach nach. Dafür braucht es Administratorrechte, die EXE hat sie. Windows fragt dabei eventuell, ob die Gerätesoftware von PassMark installiert werden soll – bestätige das. Verlangt Windows danach einen Neustart, sagt es dir die Erfolgsmeldung. Scheitert das Einrichten, nennt das Fehlerfenster den Schritt und den Grund.

Auch der Diagnosebericht rät im Abschnitt *Fremdwerkzeuge* jetzt zu Punkt 19. Zur Erinnerung: Das Programm selbst braucht OSFMount nicht, der eingebaute exFAT-Leser kommt ohne aus – OSFMount springt nur bei ungewöhnlichen Abbildern ein.

### „App direkt installieren“ meldete einen Fehlschlag, der keiner war

Bei **App direkt installieren** legt das Programm die Dateien auf der Konsole ab und lässt sie dann von einem kleinen Payload anmelden. Lauscht `elfldr` auf Port 9021, kommt dessen Ausgabe zurück, und daran liest das Programm ab, ob es geklappt hat. Ist der Port zu, weckt das Programm `elfldr` über den Payload Manager – und der gibt nichts zurück. Ohne Antwort meldete das Programm zwangsläufig „Die Konsole hat das Registrieren nicht bestätigt“, obwohl die Anwendung angemeldet sein konnte; die letzte Datei für `/system_ex` blieb dann liegen.

Das Payload schreibt seine Meldungen auf der Konsole zusätzlich nach `/data/appinst.log`. Genau die holt das Programm jetzt über FTP nach, wenn keine Ausgabe zurückkam: Es wartet bis zu 20 Sekunden, bis das Protokoll sein Urteil enthält, und beurteilt dieses. Damit ein Protokoll vom letzten Mal keinen Erfolg vortäuscht, überschreibt das Programm die Datei vor dem Start mit einer einmaligen Marke – steht die noch drin, lief das Payload nicht. Im Protokollfeld siehst du, wenn das Protokoll von der Konsole geholt wird.

### Jedes mitgelieferte Fremdwerkzeug ist genannt

Zwei Bestandteile lagen in jeder Fassung, ohne in `THIRD_PARTY_LICENSES.md` zu stehen: die **AMPR PackTools**, mit denen die Asset-Packs für den AMPR EMU entstehen, und **PS5-AppInstall** – das `appinst.elf` hinter „App direkt installieren“, abgeleitet von einem Beispiel aus John Törnbloms PS5 Payload SDK (GPL-3.0). Beide stehen jetzt in der Lizenzdatei, im Fenster **CREDITS** und in den Credits der README. Künftig hält ein Wächter jeden mitgelieferten Ordner gegen die Lizenzdatei, damit das nicht wieder passiert.

### Kleinigkeiten

- Alle drei Fassungen schleppten 23 Module der Bibliotheken `bcrypt` und `PyNaCl` mit. Sie gehörten zu `paramiko`, das das Programm längst nicht mehr benutzt; die Bauskripte installierten es eigens dafür. Beides ist raus, die Programmdateien werden dadurch etwas kleiner.
- Im Fenster **EINSTELLUNGEN** standen zwei Trennlinien unmittelbar übereinander. Der Abschnitt dazwischen war beim Ausbau der Bildeffekte entfallen, seine Linie blieb stehen.

---

## v1.9.29 – 19.09.2026

Ein neues Werkzeug für den NOR-Flash der Konsole – und die eigene Lizenz, die seit Juli fehlte.

### Neu unter WEITERE TOOLS: PS5 Wee Tools

**PS5 Wee Tools** von andy-man (GPL-3.0, Fassung 0.1.8) kommt jetzt mit. Es arbeitet nicht mit Spiel-Dumps, sondern mit dem NOR-Flash der Konsole: Es liest aus einem NOR-Dump Modell, SKU, Region, Seriennummern, Firmware und MAC-Adressen, zerlegt den Dump in seine Partitionen und setzt ihn wieder zusammen, zeigt das UART-Protokoll samt EMC-Fehlercodes und kann über einen SPI-Flasher (SPIway auf einem Teensy 2.0) den NOR lesen und beschreiben.

Du findest es unter **WEITERE TOOLS → PS5 Wee Tools (NOR)**. Vor dem Start fragt das Programm nach, vorbelegt ist *Nein* – ein falsch beschriebener NOR kann die Konsole unbrauchbar machen. Danach öffnet sich das Werkzeug in einem eigenen Konsolenfenster, unter Linux und macOS in einem Terminal, und übernimmt beim ersten Start die Sprache des Programms. Bis das Fenster steht, kann es bis zu einer Minute dauern – unter Windows und Linux entpackt sich die Programmdatei dafür ein zweites Mal. Gelesene Dumps und UART-Protokolle landen im Ordner `PS5 Wee Tools` neben dem Programm, unter macOS im Einstellungsordner.

Das Werkzeug liegt unverändert bei; Quelltext, Lizenz und Herkunft stehen im Ordner `PS5-Wee-Tools-0.1.8`. Der Diagnosebericht führt es mit Fassung und Quelle unter dem, was mitgeliefert wird.

### Die Lizenz des Programms liegt wieder bei

Das Programm steht unter der MIT-Lizenz. Die Datei `LICENSE` mit ihrem Text fehlte seit Juli im Repo und damit in jeder gebauten Fassung – unter Linux und macOS meldete das Programm beim Start trotzdem „MIT-Lizenz liegt bei“. Jetzt liegt sie wieder im Repo und steckt in jeder gebauten Fassung. Der Lizenztext, den das Programm unter Windows beim Start in die Registry schreibt, nennt jetzt denselben Inhaber und dasselbe Jahr wie die Datei; bisher standen dort ein anderer Inhaber und das jeweils laufende Jahr.

### Kleinigkeiten

- Im Fenster **CREDITS** enthielt die englische Fassung eine Zeile mit deutschen Wörtern.
- `THIRD_PARTY_LICENSES.md` führt jetzt auch `lz4` und `pyserial`.

---

## v1.9.28 – 19.09.2026

Zwei Treiberprüfungen, die „vorhanden“ meldeten, wo „einsatzbereit“ gemeint war – und eine Anleitung, auf die ein Knopf schon immer zeigte.

### OSFMount: der Treiber zählt, nicht nur das Programm

OSFMount braucht das Programm seit v1.9.25 nicht mehr – der eingebaute exFAT-Leser kommt ohne aus. Als Rückfall für ungewöhnliche Abbilder kann es aber einspringen, und dafür muss sein Treiber `osfdisk` installiert sein. Bisher stand im Diagnosebericht „vorhanden“, sobald OSFMount gefunden war – auch wenn der Treiber fehlte und OSFMount damit gar nichts einhängen konnte.

Jetzt sieht das Programm nach, nur lesend und ohne Administratorrechte: Dienst, Treiberpaket, Treiberdatei und Gerät. Im Abschnitt *Fremdwerkzeuge* des Diagnoseberichts steht dann „bereit“ oder genau, was fehlt, samt Abhilfe. Auch der Knopf **OSFMount installieren** prüft den Treiber mit: Fehlte er, meldete der Knopf bisher „bereits installiert und einsatzbereit“ und tat nichts. Scheitert die Einrichtung, nennt das Fehlerfenster jetzt den Grund, statt nur „konnte nicht installiert werden“.

### Dokan: nur Dokan 2 gilt

Einige Wege mit `.ffpkg` hängen das Abbild unter Windows über UFS2Tool ein und brauchen dafür den Treiber Dokan 2. Die Prüfung ließ bisher auch einen Treiber aus Dokan 1 gelten, wenn daneben die Bibliothek von Dokan 2 lag – die arbeitet aber nur mit ihrem eigenen Treiber. In diesem Mischzustand galt Dokan als vorhanden, der Knopf **Dokan2-Treiber installieren** tat nichts, und das Einhängen scheiterte trotzdem. Jetzt zählen nur Treiber und Bibliothek von Dokan 2 zusammen.

Außerdem steht Dokan jetzt im Diagnosebericht, im Abschnitt *Fremdwerkzeuge* gleich unter OSFMount: „bereit“ samt Fassung und Dienst – oder was fehlt. Liegen Treiber und Bibliothek da, ist der Dienst von Dokan aber abgeschaltet oder gar nicht eingetragen, hilft der Knopf nicht, weil er Dokan für installiert hält; dann rät der Bericht zur Neuinstallation über die Windows-Einstellungen.

### Die Anleitung zur neuen Methode ist da

Im Fenster hinter Knopf 7 hat jede der beiden AMPR-Methoden einen Knopf **Anleitung**. Bei der neuen Methode meldete er bisher immer, die Anleitung fehle. Jetzt öffnet er eine Anleitung für ShadowMountPlus ab 1.7 alpha8, geprüft am Quellcode der mitgelieferten Fassung 1.7 alpha13fix1: wo gesucht wird, wie der Cache aus Spiel-, globaler und Emulator-Bibliothek entsteht und wer bei gleichem Dateinamen gewinnt, alle Einstellungen, acht Stolperfallen, die Protokollzeilen und woran du erkennst, welche Fassung auf der Konsole läuft.

Zwei Punkte daraus betreffen den AMPR EMU direkt: Dateien aus `/data/shadowmount/emus` ersetzen nur, was das Spiel schon mitbringt – ohne `libSceAmpr.sprx` im Spiel bewirken sie nichts. Und mit `global_fakelib_priority=global` gewinnt eine ältere `libSceAmpr.sprx` im globalen Ordner auch gegen eine frisch aktualisierte.

---

## v1.9.27 – 18.09.2026

Zwei Korrekturen rund um den AMPR EMU: PlayGo lässt sich jetzt einschalten, solange es noch etwas nützt, und die Sicherung der Originalbibliothek sichert kein falsches Original mehr.

### PlayGo: gefragt wird vor der Arbeit, nicht danach

Manche Spiele erklären PlayGo-Inhalte – Sprach- oder Szenariopakete, erkennbar an `sce_sys/playgo-scenario.json`. Ohne den PlayGo-Stub warten sie unter Umständen auf Pakete, die nie kommen, und starten nicht. Bisher kam der Hinweis darauf zu spät: bei einem Dump-Ordner als Meldung mit nur „OK“ – danach lief die Aufgabe einfach los –, bei einem Abbild sogar erst im Protokoll, nachdem es ausgepackt war.

Jetzt fragt das Programm am Anfang des Laufs, bevor kopiert, entpackt oder gepackt wird: **„PlayGo einschalten?“** Vorbelegt ist *Ja* – das Kästchen wird angehakt, und der Stub kommt gleich mit ins Ergebnis. Mit *Nein* geht es ohne weiter.

Bei Abbildern (`.exFAT`, `.ffpfsc`, `.ffpfs`) sieht das Programm dafür ins Verzeichnis, ohne auszupacken – in Sekundenbruchteilen, auch bei sehr großen Spielen. Nur in ein `.ffpkg` lässt sich so nicht hineinsehen; dort kommt die Frage, sobald die Dateien ausgepackt daliegen, und immer noch vor dem Bau des Ergebnisses. Auf der Kommandozeile und bei der Sammelkonvertierung wird nie gefragt – dort steht ein Hinweis im Protokoll.

### Keine falsche `.orig`-Sicherung mehr

Beim Einbau des AMPR EMU wird eine schon vorhandene Bibliothek als `.orig` gesichert, damit sie sich später wiederherstellen lässt. Lag dort aber schon ein AMPR EMU aus einem früheren Einbau, wurde **dieser** als „Original“ gesichert: Im fertigen Abbild lag dann eine `libSceAmpr.sprx.orig`, die in Wahrheit der Emulator war, und „Zurücksetzen“ hätte ihn wieder zurückgelegt.

Jetzt erkennt das Programm Emulatoren und PlayGo-Stubs am Inhalt und sichert sie nicht mehr; echte Originale werden weiter gesichert. Das gilt für den Einbau beim Erstellen, für Aufgabe 7 und für das Ablegen über die Fenster „AMPR EMU – alte/neue Methode“.

---

## v1.9.26 – 18.09.2026

Ein Nachtrag zu v1.9.25: ein neues Payload und zwei Stellen, an denen der Diagnosebericht mehr sagt als vorher.

### Neu mitgeliefert: PKG Manager

`pkgmgr_v1.0.0.elf` kommt ab sofort mit – ein Paketverwalter für die Konsole mit Weboberfläche (itsPLK, GPL-3.0). Er installiert `.pkg`-Dateien direkt von USB oder über das lokale Netzwerk (Samba/SMB), beherrscht mehrteilige Pakete samt Datenträgerwechsel, erkennt bereits installierte Fassungen und legt auf Wunsch eine Kachel auf den Startbildschirm. Du findest ihn in der Schnellauswahl der Payloads.

### Der Diagnosebericht nennt die Fassung hinter der Fassung

Bei `lz4` fallen zwei Nummern auseinander: das Python-Paket (4.4.5) und die darin eingebettete C-Bibliothek (`liblz4` 1.9.4). Das ist unbedenklich – das Format ist unverändert, und es gibt keine bekannte Schwachstelle –, aber bisher sah man es nirgends. Jetzt steht beides im Bericht. `lz4` selbst fehlte in der Liste der geprüften Bibliotheken ganz, obwohl ohne dieses Modul kein Asset-Pack entsteht.

### Klartext-Pakete werden als solche erkannt

Der eingebaute PKG-Leser erkennt jetzt die Kennung, mit der ein unsigniertes Paket sich als Klartext ausweist, und meldet sie. Gelesen wurden solche Pakete schon vorher richtig – nur benannt wurden sie nicht.

### Kleinigkeiten

- Die Prüfung „Werkzeugpflege" sieht jetzt auch in den echten Payload-Ordner statt nur in Testordner; eine vergessene Zeile in der Lizenzdatei fällt damit schon im Testlauf auf.
- `lz4` ist in den Abhängigkeiten fest auf 4.4.5 gesetzt – vorher war es die einzige ungenaue Angabe.

---

## v1.9.25 – 18.09.2026

Ein vollständiger Durchgang durch das ganze Programm: jeder Verdacht nachgemessen, behoben und mit einem Wächtertest festgehalten, der ohne die Reparatur rot wird. Die wichtigste Entdeckung betrifft Abbilder mit Asset-Pack.

### Asset-Pack: der Index wurde beim Packen heimlich neu gebaut

Legst du die Spieldateien in gepackte Bänder (neue Methode des AMPR EMU), entstehen zuerst der `ampr_emu.index` und dann die Bänder, die sich auf dessen Satznummern beziehen. Beim anschliessenden Packen der `.ffpfsc`/`.ffpfs` hat die Engine den Index **noch einmal** neu erzeugt – still, und ohne dass eine Prüfung angeschlagen hätte.

Im Abbild zeigte danach jede Nummer auf eine andere Datei. An einem echten Spiel gemessen: 79 Index-Sätze gegen 72 Dateien im Manifest, **alle 72 falsch zugeordnet** – und das Protokoll meldete „Erfolgreich abgeschlossen". Auf der Konsole führt das zu Ladefehlern oder einem Spiel, das nicht startet.

Jetzt entscheidet allein das Programm über den Index, und die Engine fasst ihn nicht mehr an. **Betroffene Abbilder einmal neu bauen** – `.ffpkg` und `.exFAT` waren nie betroffen.

### Der Weg folgt jetzt der Anleitung des Entwicklers

Beim Bau der Bänder fehlten mehrere Schritte, die der Entwickler der Packwerkzeuge ausdrücklich verlangt. Neu dabei:

- die vollständige Dateiliste des Manifests wird gelesen, und jede lose gebliebene Datei muss wirklich im Spielordner liegen;
- Manifest, Index und Zwischenspeicher werden gegen den festen Speicherblock der Konsole gerechnet; passt es nicht, werden die Zwischenspeicher verkleinert statt später an der Konsole zu scheitern;
- die Prüfsummenbeilage `.crc` kommt mit ins Abbild, damit sich die Bänder später prüfen lassen;
- übernommen werden nur die Bänder, die das Manifest nennt – und danach wird nachgezählt, ob jedes angekommen ist;
- ein Packprofil aus einem abgebrochenen Lauf wird nicht mehr weiterbenutzt, und der Ausgabeordner neben dem Spiel bleibt nicht mehr liegen;
- Bibliotheksordner, Laufzeitprotokolle und der PlayGo-Zwischenspeicher wandern nicht mehr in die Bänder.

Der Indexbauer arbeitet ausserdem Byte für Byte wie das Skript des Entwicklers. Vorher waren Pfade mit Umlauten oder japanischen Zeichen falsch eingeordnet.

### Neu: gepackte Originale weglassen

Beim Start mit Asset-Pack fragt das Programm einmal, ob die gepackten Originaldateien im Ergebnis weggelassen werden sollen. Vorgabe ist **Nein**. Entfernt wird ausschliesslich in der Arbeitskopie, nie in deinem Dump-Ordner.

Platz spart das nur bei `.ffpfs`, `.exFAT` und `.ffpkg`. Eine `.ffpfsc` komprimiert besser als die Bänder – sie wurde mit Asset-Pack in keiner Messung kleiner. Und der Reihe nach: erst mit Originalen bauen und auf der Konsole durchspielen, dann ohne.

### Aufgabe 7 ist wieder nur der AMPR EMU Manager

Aufgabe 7 baut keine Asset-Pack-Bänder mehr und entfernt auch keine; ein vorhandenes Pack bleibt unangetastet. Bänder entstehen nur noch beim Erstellen eines Abbilds. Der Knopf „Asset-Pack entfernen" ist entfallen: Er löschte Manifest und Bänder in der Annahme, die Originale lägen daneben – seit sie weggelassen werden können, hätte er Spieldaten gelöscht.

Vorher baute Aufgabe 7 Bänder sogar dann, wenn das Kästchen „AMPR EMU" gar nicht angehakt war.

### PlayGo: ein Hinweis, wo vorher Schweigen war

Erklärt ein Spiel PlayGo-Inhalte (Sprachpakete, nachladbare Teile) und ist der PlayGo-Stub nicht angehakt, sagen das jetzt die Vorabprüfung und das Protokoll. Eingebaut wird er weiterhin nur, wenn du es willst. Die PlayGo-Fassung passt jetzt zur gewählten AMPR-Bauart.

### Warnung vor Einbauten aus früheren Läufen

Enthält dein Quellordner schon eine AMPR-Bibliothek, einen PlayGo-Stub, Backport-Bibliotheken oder ein Asset-Pack aus einem früheren Lauf, sagt die Vorabprüfung das vor dem Start. Die Kästchen legen nur etwas dazu – sie nehmen nichts heraus, und so kommt Altes ungefragt ins neue Abbild.

### OSFMount wird nicht mehr verlangt

Die Vorabprüfung warnte vor Aufgabe 2 und Aufgabe 3, OSFMount fehle. Das stimmte längst nicht mehr: Aufgabe 2 hängt überhaupt nichts ein, und Aufgabe 3 liest `.exFAT`-Abbilder mit dem eingebetteten Leser – ohne Einhängen, ohne Administratorrechte, auf jedem Betriebssystem. OSFMount ist nur noch der Rückfall für ein ungewöhnlich aufgebautes Abbild; wird er wirklich gebraucht, sagt das Programm es und kann ihn selbst installieren.

### Mitgelieferte Fremdwerkzeuge auf neuestem Stand

ShadowMount+ 1.7alpha13fix1 (vorher eine sieben Veröffentlichungen alte Fassung), elfldr 0.26, PS5Upload 5.28.0, PS5 Game Compressor 1.0.4, PS5 Web File Manager 1.9, GarlicSaves 1.13, PIZZA-HEN 2.00, ftpsrv 0.21.1 und PS4 FFPFSC 0.2.9.

**UFS2Tool** ist auf .NET 10 neu gebaut. Die bisher eingebettete .NET-8-Laufzeit wird ab dem 10.11.2026 nicht mehr mit Sicherheitskorrekturen versorgt; .NET 10 hat Unterstützung bis 2028.

### Neue Prüfung: Werkzeugpflege

Der Diagnosebericht vergleicht jetzt die mitgelieferten Payloads mit ihrer Auflistung in der Lizenzdatei – in beide Richtungen. Über `--werkzeuge-pruefen` lässt sich zusätzlich nachsehen, ob es neuere Fassungen gibt; das ist der einzige Netzzugriff dieses Laufs und geschieht nur auf diesen Befehl hin. Der Bericht nennt ausserdem die Fassung selbst installierter Fremdwerkzeuge.

### Abbrechen wirkt jetzt überall

„Abbrechen" wurde an mehreren Stellen erst nach dem nächsten Arbeitsschritt wirksam oder gar nicht: beim Auspacken einer `.exFAT`, beim Prüfen der Bänder, beim `.ffpkg`-Bau (die Datei landete trotzdem am Ziel), beim BACKPORT und beim Kopieren grosser Einzeldateien. Das Fenster fror dabei nicht mehr ein, und angefangene Ergebnisse bleiben nicht mehr liegen.

### Fenster, Fäden und Anzeige

- Kein Arbeitsschritt fasst mehr die Oberfläche direkt an; lange Messungen (BACKPORT-Platzbedarf, SDK-Angabe aus `eboot.bin`) laufen im Hintergrund statt das Fenster einzufrieren.
- Der Fortschrittsbalken springt nicht mehr und bleibt in der zweiten Stufe nicht mehr bei 98 %.
- Esc aus einem Werkzeugfenster bricht nicht mehr die laufende Aufgabe ab; „Nein" beim Beenden schliesst nicht mehr trotzdem die Fenster.
- Menüs klappen unter Linux wieder zuverlässig auf, und der Starter trägt den richtigen Fensternamen.
- Das Mausrad reagiert auf Touchpads und unter macOS.

### Was sonst noch behoben wurde

- Das Aufräumen beim Beenden konnte fertige Ergebnisse löschen; „Ziel enthält Quelle" löschte in einem Fall die Quelle.
- Aufgabe 8 hielt abgeschnittene Abbilder für bestanden; die Inspektion meldete Erfolg, auch wenn sie keine einzige Angabe lesen konnte.
- Die Vollständigkeitsprüfung zählte Dateien mit, die der Schreiber bewusst weglässt.
- Die Quellvorschau packte flache `.ffpfs` vollständig in den Temp-Ordner aus.
- Aufgabe 5 nimmt einen Ordner voller Abbilder an; Wege, die die Oberfläche anbot, sich aber nie starten liessen, sind repariert oder entfernt.
- Eine gewählte AMPR-Fassung wurde beim Bauen still durch eine andere ersetzt.
- Das Mac-Bündel veränderte UFS2Tool beim Signieren, wodurch `.ffpkg` dort unbrauchbar war; der Bau misst das jetzt nach.
- Gebaute Linux- und Mac-Fassungen finden ihre Zertifikate wieder (HTTPS-Abrufe wie die AMPR-Aktualisierung).
- Im Kommandozeilenbetrieb bleibt keine Rückfrage mehr stehen, die dort niemand beantworten kann.

---

## v1.9.24 – 15.09.2026

Die Bedienelemente richten sich nach der Anzeigeskalierung.

### Knöpfe passen sich hohen Auflösungen an

Auf einem hochauflösenden Bildschirm wirkten die Knöpfe zu klein, und ihre
Beschriftung stieß an den Rand. Dahinter stand ein Ungleichgewicht: Die
Schrift wuchs mit der eingestellten Anzeigeskalierung mit, die Knopfmaße
standen dagegen fest. Jetzt wachsen Höhe, Breite und Eckenrundung mit –
und mit ihnen die Fenster, die sich nach ihrem Inhalt richten.

- Bis 125 % Skalierung ändert sich **nichts**; das gewohnte Bild bleibt genau
  wie es war.
- Darüber wächst es mit: Bei 200 % wird aus einem 44 Pixel hohen Knopf
  einer mit 70 Pixeln.
- Das AMPR-EMU-Auswahlfenster und das Autoloader-Fenster ziehen mit, beim
  Autoloader auch das Bild.

---

## v1.9.23 – 15.09.2026

Eine wichtige Behebung am Packen, mehr sichtbarer Fortschritt und eine
gründlichere Selbstprüfung.

### Behoben: Es liess sich nichts mehr packen

Unter Umständen brach jeder Packlauf sofort ab, mit einer Meldung über ein
nicht verfügbares Rechenwerk („Unable to select compression backend“), und
es entstand keine Ausgabedatei. Ursache war ein älterer Ordner mit
nachinstallierten Zusatzpaketen im Benutzerprofil: Er stammte aus einer
früheren Python-Fassung, wurde aber bevorzugt geladen und verdeckte damit
die mitgelieferten Bestandteile.

Drei Dinge sind jetzt anders: Der Ordner trägt die Python-Fassung im Namen,
sodass ein alter nie wieder dazwischenkommt; er wird nur noch **nach** den
mitgelieferten Bestandteilen durchsucht; und lässt sich das schnelle
Rechenwerk nicht laden, wird still auf das eingebaute Standardverfahren
ausgewichen, statt den Lauf abzubrechen (etwas langsamer, gleiches Ergebnis).

### Sichtbarer Fortschritt statt scheinbarem Stillstand

Mehrere Arbeitsschritte haben lange gerechnet, ohne etwas anzuzeigen – das
war von einem Hänger nicht zu unterscheiden. Sie melden sich jetzt:

- **Arbeitskopie:** Das Vermessen der Quelle vor der Rückfrage läuft nicht
  mehr stumm und lässt sich abbrechen. Meist entfällt es ganz, weil die
  Grösse schon bekannt ist.
- **BACKPORT-Sicherung:** Die vollständige Kopie des Dump-Ordners (bei einem
  PS5-Spiel 40 bis 100 GB) zeigt jetzt laufend Dateizahl und Datenmenge.
- **BACKPORT-Platzprüfung:** Das Ausmessen des Ordners meldet sich unterwegs,
  statt das Fenster minutenlang stillstehen zu lassen.
- **Container-Kopie** beim Bearbeiten und die **Abschlussprüfung** bei 98 %
  zeigen ebenfalls, dass es vorangeht.

### Diagnose prüft mehr

- Sie stellt fest, ob das Rechenwerk zum Packen sich **wirklich laden**
  lässt – vorher meldete sie „Mod-Ule vollständig“, während kein Packlauf
  zustande kam.
- Sie prüft, dass alle acht Aufgaben ihre Quell- und Zielformate kennen.
- Sie erkennt jetzt auch Knöpfe, die für ihre Beschriftung zu klein sind,
  und nennt sie samt fehlender Pixelzahl. Das betrifft vor allem hohe
  Bildschirmauflösungen, wo die Schrift mitwächst.

### Kleinigkeiten

Im AMPR-EMU-Auswahlfenster ist der dritte Knopf entfallen; das Fenster wurde
entsprechend angepasst. Die beiden Methoden und alle Funktionen bleiben
unverändert erreichbar.

---

## v1.9.22 – 15.09.2026

Eine neue Einstellung für den Speicherort des vorübergehenden Dump-Ordners.

### Dump-Ordner in den Arbeitsordner statt zum Ziel

In der Pfad-Karte gibt es ein neues Häkchen: „Dump-Ordner im Arbeitsordner
statt beim Ziel anlegen“. Die Umpack-Wege (z. B. ffpfsc → ffpkg, ffpkg neu
packen, Abbild → ffpfsc mit Einbau) entpacken die Quelle vor dem Neubau in
einen vorübergehenden Dump-Ordner. Bisher lag der beim Ziel; mit dem Häkchen
wandert er in den Arbeitsordner, sodass am Ziel-Laufwerk nur das fertige
Ergebnis entsteht und dort nichts zwischengespeichert wird.

Voreinstellung ist **aus** – das bisherige Verhalten. Reine Entpack-Aufgaben
sind nicht betroffen: Dort ist der Dump-Ordner das Ergebnis und bleibt am Ziel.
Hinweis: Bei eingeschaltetem Häkchen muss der Arbeitsordner den vollständigen
Dump fassen.

### Behoben

- **Asset-Pack-Bau mit Sonderzeichen im Titel**: Enthielt der Spielname ein
  Zeichen ausserhalb der westlichen Windows-Zeichentabelle – etwa das
  „ō“ in „Ghost of Yōtei“ –, brach der Einbau des Asset-Packs ganz am Ende
  mit einem Kodierungsfehler ab. Das ist behoben; Titel mit solchen Zeichen
  lassen sich jetzt mit Asset-Pack bauen.

---

## v1.9.20 – 15.09.2026

Ein neuer Weg für Asset-Packs in „ffpfsc konvertieren“ und mehrere Fixes gegen
Einfrieren, verlorene Einstellungen und stille Wartezeiten.

### „ffpfsc → ffpfsc“ mit Asset-Pack (Aufgabe 2)

In „ffpfsc konvertieren“ kannst du eine `.ffpfsc` jetzt wieder zu einer `.ffpfsc`
machen – aber nur, wenn **AMPR EMU Asset-Pack** ausgewählt ist. Ohne Asset-Pack
bleibt diese Auswahl ausgeblendet (ein bloßes Umpacken brächte nichts). Ist das
Asset-Pack gewählt, wird beim Start die `.ffpfsc` entpackt, das Asset-Pack in den
Dump-Ordner eingebaut und daraus eine neue `.ffpfsc` **inklusive Asset-Pack** gepackt –
ohne Zwischenfrage.

### Behoben

- Das Programm **friert beim Starten nicht mehr ein** und bricht nicht mehr ab, wenn die
  Platzabfrage erscheint (z. B. bei `.ffpkg → .ffpfsc` mit AMPR EMU).
- Eine mit einem BOM gespeicherte Einstellungsdatei wird wieder korrekt gelesen und **nicht
  mehr überschrieben**; eine beschädigte Datei wird gesichert statt still ersetzt, und
  der Doktor weist darauf hin.
- Bei der **Abschlussprüfung** und beim **Entpacken einer `.ffpkg`** siehst du jetzt einen
  Fortschritt statt minutenlangem Stillstand; das Entpacken lässt sich abbrechen.
- In der **Sammelkonvertierung** überschreiben sich zwei gleichnamige Quellen (z. B.
  `Spiel.exfat` und `Spiel.ffpkg`) nicht mehr gegenseitig; die zweite wird mit Hinweis
  übersprungen.
- Auf **exFAT-Laufwerken** wird beim Prüfen nach dem Packen nicht mehr die ganze Quelle
  daneben kopiert.
- Der Hinweis im Werkzeug **„PKG lesen“** zu verschlüsselten Inhalten wurde für
  Debug-Pakete richtiggestellt.

---

## v1.9.19 – 13.09.2026

Ein neues Lese-Werkzeug für Pakete, vier neue Designs – und ein wichtiger Fix
gegen das Einfrieren beim Starten.

### Neu: „PKG lesen"

Ein neues Werkzeug unter „Weitere Tools" zeigt dir die Eckdaten einer fertigen
`.pkg`: Typ (Metadaten oder vollständiges Debug-/Retail-Abbild), Content-ID mit
Title-ID und Region, Größe und die Eintragstabelle des Pakets. Das eigentliche
Spiel im Paket ist verschlüsselt und lässt sich nicht auflisten – der äußere
Rahmen dafür vollständig.

### Vier neue Designs

Unter **DESIGN** stehen jetzt vier eigenständige Farbschemata zur Wahl:
**Futuristisch** (leuchtendes Neon-Cyan auf Teal-Schwarz), **Dunkel** (PS3
Piano Black – fast schwarz, glänzend, blauer Akzent), **Hell** (PS3
Keramikweiß – warmes, cremiges Weiß mit dunkler Schrift) und **Metallisch**
(PS3 Slim – gebürstetes Anthrazit mit Silber und Stahlblau). Das bisherige
„Mittel" entfällt; wer es gewählt hatte, startet mit „Dunkel". Alle vier
bleiben auch mit den Einstellungen für Farbschwäche gut lesbar, und das
Auswahlfenster ist größer geworden, damit Namen und Beschreibungen ohne
Scrollen hineinpassen.

### Behoben: Das Programm fror beim Starten ein

Wer ein exFAT-Abbild (Aufgabe 3) oder eine `.ffpkg` (Aufgabe 4) zu `.ffpfsc`
umwandeln wollte – ebenso in Aufgabe 6 – und dabei **AMPR EMU** oder
**BACKPORT** angehakt hatte, sah nach „STARTEN" nur noch
„Keine Rückmeldung": Das Programm hing, bevor überhaupt etwas geschah.
Jetzt erscheint wie vorgesehen die Rückfrage – und **Ja** erledigt alles in
einem Zug: Das Abbild wird entpackt, AMPR EMU (samt Asset-Pack) bzw. BACKPORT
werden eingebaut, und danach wird automatisch wieder `.ffpfsc` gepackt. Den
vorübergehenden Dump-Ordner räumt das Programm am Ende selbst weg – Aufgabe 1
musst du nicht mehr extra starten. Das dauert länger als das bloße Einhüllen
und braucht im Zielordner vorübergehend zusätzlich Platz. **Nein** beendet den
Vorgang, ohne etwas zu schreiben. Auf der Kommandozeile heißt der Schalter
dafür `--umhuellt-neu-packen`.

Dieselbe Ursache konnte auch FTP-Wege einfrieren lassen, die zuerst anbieten,
ftpsrv an die Konsole zu schicken – etwa beim Ablegen des WebKit-Installers
auf USB. Auch das ist behoben.

### Kleinigkeiten

Im Fenster „unjail senden" wurde die Knopfleiste bei sehr kleinem Fenster
zusammengedrückt – die Knöpfe sind jetzt immer voll sichtbar.

Die Zeile rechts neben dem Fortschrittsbalken („Copy: … | Rest: … | … MB/s |
ETA: …") brach bei einer Anzeigeskalierung von 125 % um – die Restzeit stand in
einer zweiten Zeile. Jetzt passt sie in eine Zeile: Der Balken ist dafür etwas
kürzer und behält seine Länge, statt je nach Text leicht zu zucken.

Auf der Kommandozeile kamen `--umhuellt-als-ordner`, `--param-json-reparieren`,
`--param-json-online` und `--ampr-index-trotz-assets` bei gewöhnlichen Aufgaben
nie an und blieben wirkungslos. Jetzt greifen sie wie beschrieben.

---

## v1.9.18 – 13.09.2026

Große Spieldateien beim Auspacken von `.ffpkg` – und eine Kleinigkeit im
Kommandozeilen-Fenster.

### `.ffpkg` mit Dateien über 2 GB

Aufgabe 4 konnte eine `.ffpkg` bisher nicht in einen Dump-Ordner oder eine
`.exFAT` auspacken, wenn darin eine **einzelne Datei größer als 2 GB** lag –
und viele große Spiele haben genau das. Der Vorgang brach mit einem kryptischen
Fehler ab. Jetzt werden solche Pakete vollständig und korrekt ausgepackt (an
einem echten Spiel mit einer 6,8-GB-Datei byte-genau geprüft). Der Weg von
`.ffpkg` nach `.ffpfsc` war nie betroffen.

### Kommandozeile

Das Fortschritts-Fenster des `--cli`-Modus zeigte in der Konfig-Anzeige immer
die Standard-Aufgabe – samt „BAUFORM"-Auswahl –, egal welche Aufgabe wirklich
lief. Jetzt passt die Anzeige zur tatsächlichen Aufgabe und zum Zielformat.

---

## v1.9.17 – 13.09.2026

Ein neuer Knopf unter „Weitere Tools", der den unjail-Daemon an die Konsole
schickt.

### Neu: „unjail senden"

unjail ist ein Konsolen-Daemon: Einmal gesendet, gibt er Homebrew-Anwendungen,
die danach fragen, Schreibzugriff außerhalb ihres eigenen Ordners. Du schickst
ihn einmal, bevor du solche Homebrew startest; er läuft dann bis zum Neustart
der Konsole. Adresse eintragen, senden – Fortschritt und die Antwort der
Konsole stehen die ganze Zeit im Fenster.

**Firmware.** Verifiziert ist unjail für 1.00 bis 10.60. Ab Firmware 11.00
bricht der Daemon beim Start ab, bevor er bereit ist – auf einer 12.00-Konsole
funktioniert er derzeit nicht. Das Fenster weist deutlich darauf hin.

---

## v1.9.15 – 12.09.2026

Ein Absturz behoben, und mehrere Stellen, an denen das Programm Platz und
Geduld gekostet hat, ohne es zu sagen.

### Absturz beim Asset-Pack in der Programmdatei

Wer in der fertigen Programmdatei ein Asset-Pack bauen ließ, bekam bei
manchen Titeln ein Fenster „Unhandled exception in script" mit zwei
Fehlermeldungen übereinander, beide `[Errno 22] Invalid argument`. Der Lauf
war damit beendet.

Die Ursache: Die Programmdatei hat kein Konsolenfenster. Für das Asset-Pack
ruft sie sich selbst ein zweites Mal auf, und das Packwerkzeug schreibt
seinen Fortschritt auf eine Ausgabe, die es in einem Programm ohne Konsole
nicht gibt. Schon der erste Fortschrittseintrag brachte es zum Absturz – und
die Fehlerbehandlung versuchte es auf demselben Weg gleich noch einmal.

Jetzt wird vor dem Start geprüft, ob die Ausgabe taugt. Falls nicht, bekommt
das Werkzeug eine Ersatzausgabe.

### Abbrüche bei knappem Arbeitsspeicher sagen jetzt, woran es liegt

Große Aufgaben brachen gelegentlich mit `[Errno 22] Invalid argument` ab –
einer Meldung, die nach einem Fehler im Spiel oder im Programm klingt. In
Messungen an 18 Läufen lag es jedes Mal an erschöpftem Arbeitsspeicher: Alle
vier solchen Abbrüche fielen in Momente mit höchstens 20 MB freiem Speicher,
keiner der Läufe mit mehr als 50 MB brach so ab. Windows meldet diesen
Zustand dort nicht als Speicherfehler, sondern als „ungültiges Argument".

Das Programm schreibt jetzt während jeder Aufgabe mit, wie wenig
Arbeitsspeicher zeitweise frei war. Bricht die Aufgabe ab und war es knapp,
steht das in der Fehlermeldung – mit dem Rat, andere Programme zu schließen
und es erneut zu versuchen. Bei ausreichend Speicher kommt kein Hinweis.

### Zu wenig Platz: jetzt mit Meldung und Ordnerwahl

Bisher rechnete das Programm vor dem Start mit Quellgröße mal 1,1, zeigte
eine Warnung – und ließ die Aufgabe trotzdem los. Wer zu wenig Platz
hatte, sah also, dass es eng wird, konnte aber nichts dagegen tun und
stand Stunden später vor einem abgebrochenen Lauf.

Jetzt hält die Aufgabe an und fragt. Der Dialog nennt je Ordner, was
gebraucht wird, was frei ist und was fehlt, und bietet drei Wege:
**Arbeitsordner wählen**, **Zielordner wählen** oder **Trotzdem starten**.
Nach jeder Neuwahl wird neu gerechnet – der andere Ordner kann genauso
knapp sein.

Gerechnet wird dabei genauer als vorher:

| Zielformat | Platzbedarf | gemessen an 51,08 GB |
| --- | --- | --- |
| `.ffpfsc` | 0,75× | 24,22 GB |
| `.ffpfs` / `.exfat` | 1,10× | 51,6 GB |
| `.ffpkg` | 1,30× | 61,11 GB |
| Dump-Ordner | 1,10× | 51,08 GB |

Die Zahlen stammen aus der Prüfmatrix, nicht aus einer Schätzung; auf die
gemessenen Werte ist ein Sicherheitsrand aufgeschlagen.

Der **Arbeitsordner (Temp)** wird mitgeprüft, und zwar unterschiedlich: Mit
AMPR EMU oder BACKPORT entsteht dort eine vollständige Arbeitskopie des
Dumps (bei einem 51-GB-Titel also 56 GB), ohne Integration braucht nur die
Packmaschine Zwischenraum (7,7 GB). Liegen Arbeits- und Zielordner auf
demselben Laufwerk, wird die Summe geprüft – getrennt sähe jeder für sich
gut aus, und zusammen reichte es trotzdem nicht.

Auf der Kommandozeile gibt es keinen Dialog: Dort wird gemeldet, und
`--yes` entscheidet wie bei jeder anderen Rückfrage.

### Ein fertiges .ffpkg belegte doppelt so viel Platz

Ein `.ffpkg` wird zuerst im Arbeitsordner gebaut und geprüft und danach ins
Ziel gebracht. Dieses „ins Ziel bringen" war bisher immer eine vollständige
Kopie: Bei einem 61-GB-Paket waren damit zeitweise **122 GB** belegt, dazu
kam ein zusätzlicher Schreibdurchgang über die ganzen 61 GB.

Liegen Arbeitsordner und Ziel auf demselben Laufwerk, wird jetzt verschoben
statt kopiert. Das kostet weder Zeit noch zusätzlichen Platz. Auf
verschiedenen Laufwerken wird weiterhin kopiert, und alle Prüfungen danach
laufen unverändert.

### Reste abgebrochener Läufe blieben liegen

Bricht eine Aufgabe ab, behält sie ihren Zwischenstand, damit sie sich
später fortsetzen lässt. Was älter als zwölf Stunden ist, räumt das Programm
eigentlich selbst weg – das tat es aber nur bei wenigen Aufgaben, weil das
Aufräumen an einer Stelle hing, die die meisten Aufgaben gar nicht
durchlaufen. In einer Prüfreihe lagen dadurch **178 GB** aus abgebrochenen
Läufen fast einen Tag im Arbeitsordner.

Jetzt wird am Ende jeder Aufgabe aufgeräumt. Die Zwölf-Stunden-Grenze
bleibt: Sie schützt Aufgaben, die gleichzeitig in einem zweiten
Programmfenster laufen.

### Aufgabe 7 scheiterte an einem Zielordner, den sie gar nicht braucht

Mit einem Dump-Ordner als Quelle arbeitet Aufgabe 7 im Ordner selbst. Das
Zielfeld wird dann ausgeblendet, und über der Quelle steht „QUELLE & ZIEL".
Beim Start wurde das ausgeblendete Feld trotzdem geprüft: Stand darin noch
ein Zielordner von einem früheren Lauf – etwa auf einem USB-Laufwerk, das
inzwischen abgesteckt ist –, brach die Aufgabe mit „Zielverzeichnis
existiert nicht" ab. Sehen oder leeren ließ sich das Feld in diesem Moment
nicht. Auf der Kommandozeile war es derselbe Fall: Ohne `--dest` galt der
gespeicherte Ordner.

Jetzt wird das Feld in diesem Fall nicht mehr geprüft; der gespeicherte
Ordner bleibt aber stehen. Mit einem `.ffpfsc`, `.exfat` oder `.ffpkg` als
Quelle schreibt Aufgabe 7 ins Ziel – dort fällt ein nicht vorhandener
Ordner weiterhin auf.

### Die BAUFORM steht nur noch da, wo sie etwas tut

Die Liste **BAUFORM (Container)** stand über allen acht Aufgaben und jedem
Zielformat. Sie wirkt aber ausschließlich bei `.ffpfsc`:

- Eine `.ffpfs` ist kein Container, sondern ein Abbild-Spiel – sie wird
  flach gebaut, die Einstellung wird nie abgefragt.
- `.exfat`, `.ffpkg` und der Dump-Ordner laufen über andere Wege.
- Die Aufgaben 7 und 8 haben überhaupt kein Zielformat.

Jetzt erscheint sie nur bei `.ffpfsc`.

### Lange Aufgaben sahen aus, als hingen sie

Bevor eine Aufgabe loslegt, misst sie die Quelle aus. Bei einem 51-GB-Dump
mit 17.000 Dateien auf einer USB-Platte dauert das **37 Minuten** – und in
dieser Zeit rührte sich nichts: keine Zahl, kein Text, kein Balken. Die
eingebaute Aufhänger-Erkennung hielt das für einen Absturz und schrieb
eine Fehlermeldung ins Protokoll eines völlig normalen Laufs. **Abbrechen
ging in dieser Zeit nicht.**

Betroffen waren sieben der acht Stellen, an denen gemessen wird; nur
Aufgabe 1 machte es richtig. Jetzt meldet jede von ihnen mit, wie viele
Dateien und wie viele Gigabyte schon gezählt sind, und reagiert sofort auf
Abbrechen.

Das ist dieselbe Ursache, die hinter den Balkensprüngen von v1.9.7 bis
v1.9.12 stand: Die Aufgabe arbeitete, aber niemand sah es.

---

## v1.9.14 – 12.09.2026

Eine neue Bibliothek mit Titelbildern, eine verständliche Anleitung für das
Werkzeug „App direkt installieren", und drei kleinere Korrekturen an der
Oberfläche.

### Die Bibliothek zeigt jetzt Cover statt nur Text

Bisher war die Bibliothek eine Liste mit Dateinamen. Jetzt gibt es eine
Kachelansicht mit dem Titelbild jedes Spiels – umschaltbar auf die alte
Liste, wenn dir die lieber ist. Die Ansicht wird gemerkt.

Die Titelbilder und Namen kommen aus derselben Quelle wie bei den Aufgaben
1–8: aus der `param.json` und dem `icon0.png` im Abbild selbst. Ein einmal
geöffnetes Titelbild bleibt auf der Platte liegen; beim zweiten Öffnen der
Bibliothek ist es sofort da.

**Zwei Quellen zur Auswahl:**

* **Rechner** – deine Ordner, jetzt rekursiv durchsucht. Bisher ging der
  Suchlauf nur eine Ebene tief: Wer seine Sicherungen in
  `Downloads/PS5/Spiele/...` abgelegt hatte, sah eine leere Liste. Gefunden
  werden alle fünf Bauformen (`.ffpfsc`, `.ffpfs`, `.exfat`, `.ffpkg` und
  Dump-Ordner).
* **PS5** – was auf der Konsole liegt. Gesucht wird an allen gängigen
  Ablageorten, auch an denen anderer Verwalter: `/data/games` (Itemzflow),
  `/data/etaHEN/games` und `/data/etaHEN/PS5`, `/data/homebrew`, dazu
  `games`, `homebrew` und `etaHEN/games` auf allen acht USB-Anschlüssen und
  auf der M.2-Erweiterung.

An der Konsole gemessen: 16 Titel in 1,6 Sekunden, 15 davon mit Titelbild.
Die Konsole führt zu jedem Spiel, das sie je gesehen hat, den Namen neben
der Kennung – darüber bekommen auch Abbilder ein Bild, deren Dateiname
keine Title-ID trägt.

**Hoch- und herunterladen:** Ein Abbild vom Rechner auf die PS5 schicken
oder von dort holen, mit Fortschrittsanzeige. Ordner sind bewusst
ausgenommen: Ein Dump besteht aus zehntausenden Dateien, und die Konsole
startet ihn von dort ohnehin nicht.

> **Zum Abbrechen eines Downloads:** Das legt den FTP-Dienst der PS5 lahm –
> sie nimmt danach keine Verbindung mehr an und muss neu gestartet werden.
> Der Abbrechen-Knopf fragt deshalb vorher nach, statt es stillschweigend zu
> tun. Beim Hochladen ist ein Abbruch harmlos, dort entfällt die Frage.

### „App direkt installieren" hat jetzt eine Anleitung

Über den Feldern standen drei Absätze Erklärung – vollständig und trotzdem
unverständlich, weil sie damit anfingen, was das Werkzeug technisch tut,
statt mit der Frage, die du hast: *Wofür brauche ich das, und was mache ich
jetzt?*

Im Fenster stehen jetzt zwei Sätze. Der Rest liegt hinter dem Knopf
**Anleitung**: eine Seite im Browser, die durchgeht, was du brauchst, was
du in welches Feld einträgst, was dabei auf der Konsole passiert und was
die Fehlercodes bedeuten. Auf Deutsch und Englisch, passend zur
eingestellten Sprache.

### Der Hinweis unter der Formatwahl nahm dem Protokoll den Platz

Bei `.ffpfsc` und `.ffpfs` standen dort vier Zeilen. Es sind jetzt drei,
mit derselben Aussage – die Zahl (150–250 MB/s, ein Zehntel der internen
SSD) und die Einstufung von ShadowMount+ stehen weiter da.

Bei der Gelegenheit kam ein aelterer Fall derselben Art heraus: Der
deutsche Satz zu `.exFAT` war ebenfalls zu lang und brach seit Langem auf
zwei Zeilen um. Auch er ist jetzt kuerzer.

### Die Bibliothek passte bei kleinem Fenster nicht mehr

Durch die beiden neuen Knöpfe wurde „Als Quelle übernehmen" bei der
kleinsten Fenstergröße auf gut die Hälfte zusammengedrückt, die Beschriftung
war abgeschnitten. Die Mindestbreite des Fensters ist jetzt so groß, wie die
Knopfreihe wirklich braucht.

---

## v1.9.13 – 10.09.2026

Diese Fassung bringt keine neuen Funktionen. Sie behebt, was seit v1.9.7 bei
den Aufgaben 1–8 den Eindruck erweckt hat, das Programm sei kaputt – und
zwei ältere Fehler, die dabei mit ans Licht kamen.

### Der Fortschrittsbalken sprang zwischen 0 % und 100 %

Der schwerste Fund, und er erklärt fast alles andere. Die Diagnoseberichte
zeigen ihn schwarz auf weiß:

| Version | Lauf | Befund |
| --- | --- | --- |
| v1.9.6 | 207 s | keine Auffälligkeit |
| v1.9.12 | 45 s | 26 Rücksprünge, bis 2,6 % → 0,0 % |
| v1.9.12 | 1769 s | 284 Rücksprünge, bis 100,0 % → 0,0 % |
| v1.9.12 | 4453 s | **567 Rücksprünge**, bis 100,0 % → 0,0 % |

Zwei Arbeitsschritte, die es in v1.9.6 noch nicht gab, schrieben ihren
eigenen Prozentwert direkt auf den Balken: das Anlegen der **Arbeitskopie**
(wenn AMPR EMU oder BACKPORT angehakt ist) und das **Packen der
Asset-Bänder**. Achtzig Millisekunden später setzte die reguläre Anzeige
wieder den Gesamtwert – der Balken zappelte zwischen beiden hin und her.

Beides zusammen hatte eine Folge, die schlimmer aussah als der Fehler selbst:
Weil sich weder Balken noch Statuszeile bewegten, hielt die eingebaute
Aufhänger-Erkennung das für einen Absturz und schrieb nach zwei Minuten eine
**Fehlermeldung ins Protokoll** – mitten in einem völlig normalen Lauf. Bei
einem 150-GB-Titel dauert allein die Arbeitskopie rund eine Stunde. Wer da
abbricht, bekommt kein Backup.

Jetzt rechnen beide Schritte ihren Anteil in den Gesamtfortschritt um, wie
jeder andere Schritt auch, und tragen ihre Zahlen zusätzlich in die
Statuszeile – so ist sichtbar, dass etwas geschieht.

### „mkpfs Exit-Code oder Disk-Full-Meldung" war geraten

Scheiterte eine Konvertierung, stand im Fenster:

> Die Konvertierung ist fehlgeschlagen.
> Details stehen im Konsolen-Fenster (z. B. mkpfs Exit-Code oder
> **Disk-Full-Meldung**).

Beides waren Beispiele, keines davon geprüft – das Programm hatte den freien
Platz nie nachgesehen. Zusammen mit der Protokollzeile „mkpfs beendet mit
Exit-Code 1" liest sich das wie ein Befund, und man sucht einen vollen
Datenträger, den es nicht gibt.

Die Meldung nennt jetzt nur noch, was **tatsächlich gemessen wurde**:

> Gemessen wurde:
> - Die Packmaschine endete mit Rückgabewert 1.
> - Die Ausgabeprüfung meldet: Ausgabepfad existiert nicht.

Der freie Platz erscheint dort nur, wenn er wirklich knapp ist – dann aber
mit Pfad und Zahl.

### Die Packmaschine verdeckte den eigentlichen Fehler

Geht beim Packen etwas schief, räumt die Packmaschine ihre halbfertige Datei
weg und meldet danach den ursprünglichen Fehler. Beim Wegräumen fing sie
allerdings nur den Fall „Datei ist schon weg" ab. Unter Windows ist aber ein
ganz anderer Fall der Normalfall: **„Datei ist noch belegt"** – ein
Virenscanner liest sie gerade, der Suchindex greift zu.

Dann ersetzte diese Meldung den echten Fehler. Was ankam, war

> Der Prozess kann nicht auf die Datei zugreifen, da sie von einem anderen
> Prozess verwendet wird

und die wirkliche Ursache stand nur noch als Fußnote im Stapel. Behoben; die
Ursache kommt jetzt durch.

### Eine belegte Zieldatei bricht den Lauf jetzt sofort ab

Vor jedem Packlauf räumt das Programm eine alte Zieldatei weg. Ging das
nicht, stand nur eine Warnung im Protokoll und der Lauf machte weiter – bis
er ein paar Minuten später mit einer Meldung scheiterte, die mit der Ursache
nichts zu tun hatte.

Jetzt wird sechsmal versucht (Windows gibt eine Datei meist nach
Sekundenbruchteilen wieder frei), und wenn es dabei bleibt, sagt das
Programm klar, welche Datei im Weg liegt und was die üblichen Ursachen sind.

### Der eingestellte Arbeitsordner wurde überschrieben

Ein älterer Fehler, der bisher niemandem aufgefallen ist, aber genau die
Sorte Ärger macht, die man nicht zuordnen kann.

Sechs Arbeitsschritte legen ihr Zwischenverzeichnis absichtlich im
**Zielordner** an. Ist der gerade nicht beschreibbar, weicht das Programm
aus – und trug den Ausweichort danach als neuen **Arbeitsordner** in die
Einstellungen ein. Damit war die eigene Angabe überschrieben, durch einen
Vorgang, der mit ihr nichts zu tun hatte.

Die Folge trifft erst später und ganz woanders: Fällt der Ausweich auf das
Systemlaufwerk, arbeitet ab da **jede** Aufgabe dort. Auf dem Prüfrechner
sind das 40 GB frei gegen 3454 GB auf dem eingestellten Laufwerk – ein
großer Titel scheitert dann an vollem Datenträger, und niemand weiß, warum.
Das Ausweichen wird weiterhin gemeldet, die Einstellung aber nur noch
angefasst, wenn es wirklich um den Arbeitsordner ging.

### Kleineres

* Der Weg **Dump-Ordner → .ffpfsc** meldete „Schritt 1 / 2 … inneres PFS …
  Nested-PFS-Pipeline", obwohl er in der Vorgabe-Bauform einen **einzigen**
  Durchgang macht. Wer das Protokoll las, suchte einen zweiten Schritt, den
  es nie gab.
* Dreizehn Meldungen der Abschlussphase standen fest auf Deutsch – in der
  englischen Oberfläche erschien dort „Validierung…", „Abschluss…",
  „Metadaten aufbereiten…". v1.9.7 hatte die beiden anderen Phasen
  umgestellt und diese übersehen.

---

## v1.9.12 – 08.09.2026

Der Abschluss der Durchsicht: die letzten drei Punkte der Befundliste.

### Der Backport sagt jetzt, ob es einen Weg zurück gibt

Die Rückfrage vor dem Start lautete nur:

> Alle ausführbaren Dateien in … werden auf Firmware 7.00 herabgesetzt und
> neu signiert. **Die Originale werden dabei ersetzt.** Fortfahren?

Ob dabei eine Sicherung angelegt wird, stand nirgends. Wer den Haken
abgewählt hatte, bestätigte das, ohne zu wissen, dass es keinen Rückweg gibt:
Bricht der Lauf mittendrin ab, ist der Dump zum Teil bearbeitet – einige
Dateien herabgesetzt, andere nicht. Gesagt hat das Programm es erst
**hinterher**, im Fehlerdialog.

Jetzt nennt die Rückfrage den Stand, und zwar erst, nachdem er wirklich
feststeht: Die Platzprüfung läuft davor, denn sie kann ein gewünschtes
„mit Sicherung“ noch in ein „ohne“ verwandeln.

### Kleineres

* Die heruntergeladene `filezilla_setup.exe` (rund 12 MB) blieb nach jedem
  Anlauf im Temp-Ordner liegen – auch bei einem Fehlschlag.
* Der Docstring des Credits-Fensters versprach ein rahmenloses Fenster. Das
  war es nie.

---

## v1.9.11 – 08.09.2026

Diese Fassung bringt keine neuen Funktionen. Sie ist das Ergebnis einer
Durchsicht von 57 offenen Punkten aus einer älteren Befundliste – elf davon
waren längst erledigt, 41 wirklich noch da. Sieben weitere Fehler kamen dabei
heraus, die in der Liste gar nicht standen.

### AMPR EMU und BACKPORT wurden auf drei Wegen übergangen

Der schwerste Fund. Gemessen wurde jeder Weg zweimal – einmal ohne und einmal
mit gesetzten Kästchen:

| Weg | ohne | mit |
| --- | --- | --- |
| `.ffpkg` → Dump-Ordner | 191 Dateien | 191 Dateien |
| `.exFAT` → `.ffpfsc` | keine Spur | keine Spur |
| `.ffpkg` → `.ffpfsc` | keine Spur | keine Spur |

Zum Vergleich: Bei `.exFAT` → Dump-Ordner werden aus 191 Dateien **200**.

Der erste Fall **konnte** einbauen und tat es nur nicht – das Gegenstück für
die `.exFAT` macht es seit jeher. Nachgeholt.

Die beiden anderen hüllen das Abbild als Ganzes in den Container und öffnen
seinen Inhalt nie; dort *kann* nichts eingebaut werden. Das Programm sagt es
jetzt vor dem Start und nennt den Umweg über den Dump-Ordner – statt ein
Backup ohne AMPR EMU zu liefern, das man für eines mit hält.

### Vier Knopfreihen waren zusammengedrückt

Eine neue Prüfung zieht **alle zwanzig** Werkzeugfenster auf ihre kleinste
Größe und misst nach. Sie fand auf Anhieb vier Reihen, von denen nur eine
gemeldet war:

| Fenster | war | ist |
| --- | --- | --- |
| Param-/Manifest-Editor | 12 px | 42 px |
| SELF-Inspektor | 10 px | 42 px |
| Dump Rename | 8 px | 42 px |
| KLOG (Breite) | 115 px | 135 px |

Dazu ein fünfter, der **nur auf Deutsch** auftrat: „Auf PS5 schreiben…“ bekam
im ShadowMount+-Editor 158 statt 242 px. Die englischen
Beschriftungen sind kürzer – deshalb ist es nie jemandem aufgefallen.

### Wenn etwas misslingt, sagt es das Programm

Der häufigste Fund war immer derselbe: Ein Aufruf scheitert, die Oberfläche
geht wortlos in den Ruhezustand, und der Knopf sieht kaputt aus.

* **KLOG** deutete jeden Verbindungsabbruch als „Datei nicht vorhanden“ – und
  bot dann an, den Payload in die Stickwurzel zu legen, obwohl er die Frage
  gar nicht stellen konnte.
* **Die Bibliothek** überging unlesbare und verschwundene Suchordner
  stillschweigend; man sah nur eine kürzere Trefferliste.
* **FileZilla** verwarf eine abgelehnte Dateiauswahl kommentarlos, und eine
  misslungene Installation stand nur im Protokoll.
* **Der Autoloader** kehrte bei einem leeren Ordner wortlos zurück.
* **Der WebKit-USB-Weg** zeigte Fehler nur im Meldungsfenster – nach dem
  Wegklicken waren sie verloren, auch für den Diagnosebericht.

### Kleineres, das trotzdem störte

* Der **Param-/Manifest-Editor** riet den Dokumenttyp am Dateinamen. Wer eine
  Manifestdatei `param.json` nannte, bekam die falschen Felder und beim
  Speichern das falsche Format. Er entscheidet jetzt am Inhalt – und prüft
  nach dem Speichern, was er geschrieben hat.
* **Dump Rename** hielt `CUSA00000` für eine PS5-Kennung und bot PS4-Dumps
  Namensvorschläge an, die es gar nicht anbieten will. Es lehnte außerdem eine
  reine Groß-/Kleinschreibungsänderung mit „existiert bereits“ ab, und nach
  dem Umbenennen zeigte das Quellfeld weiter auf den alten Namen.
* Der **WebKit-Host** lief unter Linux und macOS unsichtbar – die Adresse, die
  er nennt, sah niemand. Und er meldete „gestartet“, auch wenn er sofort
  wieder starb.
* Der **AMPR-Index-Builder** schrieb aus einem leeren Ordner einen Index mit
  null Einträgen – über eine womöglich brauchbare Datei am selben Ort.
* Das **Handbuch** hat 38 Seiten, nicht 30.

---

## v1.9.10 – 08.09.2026

Diese Fassung enthält keine neuen Funktionen, sondern das Ergebnis eines
Durchgangs durch **alle acht Aufgaben, alle Zielformate, alle vier
Kompressionsstufen und alle zweiundzwanzig Werkzeugfenster**. Vier Dinge
sind dabei aufgefallen.

### Aufgabe 7 verlangte ein Zielverzeichnis, das sie nie benutzt

Der AMPR EMU Manager arbeitet im Spielordner selbst. Trotzdem bestand das
Programm auf einer Zielangabe – und ohne sie ließ sich Aufgabe 7 **überhaupt
nicht starten**, weder im Fenster noch über die Kommandozeile.

Ein Ziel darf man weiterhin angeben; dann landet der Index dort. Nötig ist es
nicht mehr. Gibt man eines an, das es nicht gibt, wird das nach wie vor
beanstandet – ein Tippfehler soll nicht stillschweigend im Spielordner landen.

### „Asset-Pack herausnehmen“ baute es sofort wieder auf

Der Knopf aus v1.9.9 entfernte Manifest, Laufzeitdatei und Bänder – und legte
sie im selben Durchlauf wieder an, sobald die Methode auf *Asset-Pack* stand.
Also genau dann, wenn man ihn braucht.

Gemeldet wurde „Erfolgreich abgeschlossen“, und im Ordner lagen weiterhin alle
sechs Dateien. Wer das Pack loswerden wollte, hatte es noch, ohne es zu
merken. Jetzt bleibt es weg – nachgemessen an einem echten Spielordner:
sechs Dateien nach dem Packen, **null** nach dem Herausnehmen.

### Die Fassungsangabe aus der Klappliste taugt jetzt auch für die Kommandozeile

Das Fenster zeigt `0.4.2.1 test-pack` – Fassung und Variante in einem Stück –
und speichert es auch so. Wer das ablas und als `--ampr-version` einsetzte,
bekam „Keine passende Datei im Versionsordner“. Die Meldung deutete auf eine
fehlende Fassung, dabei stimmte nur die Schreibweise nicht.

Beide Schreibweisen gehen jetzt. Eine Variante mit Leerzeichen (`no debug`)
bleibt dabei ganz.

### Der AMPR-Index-Builder hatte keinen SCHLIESSEN-Knopf

Er war das einzige der zweiundzwanzig Werkzeugfenster mit richtigen Knöpfen
und ohne einen zum Schließen – nur das X der Fensterleiste half. Nachgeholt.

---

## v1.9.9 – 08.09.2026

### Die neue Methode lief nur mit installiertem Python

Wer v1.9.8 als fertige Programmdatei benutzte und *Asset-Pack* wählte, bekam
sofort einen Abbruch: Das Packwerkzeug suchte ein Python auf dem Rechner,
und die Kompressionsbibliothek LZ4 lag gar nicht erst in der Programmdatei.

Beides ist behoben. Das Programm ruft für den Packvorgang jetzt sich selbst
auf, statt nach einem fremden Python zu suchen, und alles Nötige steckt
darin. Es muss nichts nachinstalliert werden.

### Die Fassungsliste zeigt nur noch, was zur Methode passt

Nicht jede AMPR-Fassung kann Bänder lesen. Stand *Asset-Pack* eingestellt und
daneben eine Fassung, die das nicht beherrscht, entstand ein Spielordner, den
der Emulator auf der Konsole nicht öffnen konnte.

Jetzt richtet sich die Liste nach der Methode: Bei *Asset-Pack* stehen nur
pack-fähige Fassungen darin, bei *Normal* nur die übrigen.

### Fortschritt: kein Flackern mehr, und beim Packen bewegt sich etwas

Beim Anlegen der Arbeitskopie flackerte die Anzeige, weil die Größenangabe im
Takt des Balkens neu gezeichnet wurde. Sie hat jetzt ihren eigenen, ruhigeren
Takt.

Beim Packen selbst stand der Balken still – die Meldungen des Packwerkzeugs
landeten nur im Protokoll. Sie steuern jetzt den Balken. Während der
abschließenden Prüfung, die keine Prozentzahlen liefert, läuft eine Uhr mit,
damit sichtbar bleibt, dass etwas geschieht.

### Ein Asset-Pack lässt sich wieder herausnehmen

Aufgabe 7 hat einen neuen Knopf: Er entfernt Manifest, Laufzeitdatei und die
`.pak`-Bänder wieder aus einem Spielordner. Die Spieldateien bleiben, sie
lagen ohnehin einzeln daneben.

Damit lässt sich ein Backup mit Asset-Pack in eines ohne verwandeln, ohne es
neu erstellen zu müssen.

### Die Firmware-Auswahl war bei kleinem Fenster abgeschnitten

Die Einbauzeile hat mit der Methodenliste ein sechstes Bedienelement bekommen
und passte damit nicht mehr in die Karte: Bei der kleinsten Fensterbreite
ragte die BACKPORT-Firmware elf Pixel über den Rand hinaus und war weder zu
sehen noch anzuklicken.

Die Methodenliste ist jetzt so breit wie ihr längster Eintrag, und die Zeile
bleibt drin. Nebenwirkung: Sie rückt erst ab rund 1930 px Fensterbreite neben
die Prüfstufe statt wie bisher ab 1780 px – darunter steht sie in einer
eigenen Zeile.

---

## v1.9.8 – 07.09.2026

### AMPR EMU: eine zweite Methode zur Wahl

Neben der Klappliste für die AMPR-Fassung steht jetzt eine zweite: **Normal**
oder **Neue Methode (Asset-Pack)**.

*Normal* ist der bisherige Weg – die Spieldateien bleiben einzeln liegen.

Bei der *neuen Methode* wandern sie zusätzlich in gepackte Bänder
(`ampr_assets-*.pak`), die der Emulator ab Fassung 0.4.2.1 blockweise liest.
Das spart Platz und Dateideskriptoren. Alles Weitere läuft von selbst: Profil
schreiben, packen, prüfen, Bänder in den Spielordner legen.

Geprüft wird dabei **gegen die Quelle**, nicht nur gegen sich selbst. Jeder
zurückgerechnete Block wird Byte für Byte mit der Originaldatei verglichen;
erst danach wird etwas übernommen.

Die Originaldateien bleiben liegen. Sie zu entfernen lohnt erst nach einem
Lauf auf der Konsole – manche Spiele lesen über `mmap` am Emulator vorbei, und
das zeigt sich nicht am PC.

Zwei Dinge muss man wissen:

- Die neue Methode braucht eine **pack-fähige AMPR-Fassung** (`test-pack` oder
  `test-debug-pack`). Eine `test-nopack`-Fassung findet die Bänder nicht. Wer
  sie trotzdem wählt, wird darauf hingewiesen.
- Fehlt das Packwerkzeug oder das LZ4-Modul, fällt die Auswahl sichtbar auf
  *Normal* zurück – nicht erst nach einer halben Stunde Arbeit, sondern sofort
  bei der Wahl.

Systemdateien bleiben immer ungepackt: `eboot.bin`, `sce_sys`, die Module,
alles Ausführbare. Das ist keine Vorsichtsmaßnahme, sondern Bedingung – das
Ladeprogramm der Konsole liest sie, bevor der AMPR EMU überhaupt geladen ist.

### Backport: das Programm sagt vorher, was fehlen wird

Bisher zeigte sich erst auf der Konsole, ob ein herabgesetztes Spiel startet –
und wenn nicht, ohne brauchbare Meldung.

Wer einen entpackten Firmware-Bestand hinterlegt, bekommt die Antwort jetzt
vorher ins Protokoll: wie viele Funktionen auf der Zielfirmware fehlen und aus
welchen Bibliotheken sie stammen. Der Bestand wird über die Einstellung
`backport_firmware_referenz` angegeben – ein Ordner mit Unterordnern je
Fassung (`7.61`, `9.40`, …). Ohne ihn bleibt alles wie bisher.

Ein Befund ist kein Abbruchgrund: Genau diese Lücken sollen die
Ersatzbibliotheken schließen.

An zehn Spielen nachgemessen, wie groß die Lücke je Zielfirmware wirklich ist:

| Zielfirmware | fehlende Funktionen |
| --- | --- |
| 7.01 | 24 |
| 8.60 | 13 |
| 9.40 | 9 |
| 11.00 | keine |

Fast alles davon steckt in `libSceAgc` – und es sind über die Spiele hinweg
dieselben Funktionen.

### Backport: die Firmware-Auswahl richtet sich nach dem Bestand

Wählbar waren fest 4 bis 7. Diese Liste stand im Programm, obwohl daneben
schon alles für höhere Stände vorbereitet war.

Jetzt wird nachgesehen: Wer einen eigenen Bibliothekssatz als
`Backport_Fakelibs/8/fakelib/` ablegt, kann Firmware 8 danach auswählen. Am
Programm ist dafür nichts zu ändern.

Mitgeliefert werden weiterhin nur 4 bis 7 – aus rechtlichen Gründen, nicht aus
technischen. Ergänzt wurden außerdem die SDK-Kennungen für Firmware 11 und 12;
sie stammen aus echten Firmware-Modulen, nicht aus einer Hochrechnung.

---

## v1.9.7 – 06.09.2026

### Nichts wird mehr gelöscht, bevor der Ersatz da ist

Vier Wege räumten das vorhandene Ergebnis weg, bevor das neue gebaut war.
Ging beim Bauen etwas schief – volle Platte, Abbruch, ein Fehler im
Werkzeug –, war beides fort.

Der schlimmste Fall traf die **Quelldatei**: Steht im Feld ZIEL derselbe
Ordner, in dem die Quelle liegt, und ist das Zielformat `.ffpkg`, dann zeigte
der erwartete Ausgabepfad auf die Quelle selbst. Ein „Ja, überschreiben"
löschte sie, bevor ein einziger Arbeitsschritt begonnen hatte.

Die Sammelkonvertierung fragte gar nicht erst und entfernte vorhandene
Zieldateien stillschweigend. Jetzt wird gefragt – einmal für den ganzen Lauf,
nicht bei jeder Datei einzeln.

### Die Einstellungen konnten komplett verschwinden

Beim Speichern der zuletzt benutzten Pfade wurde die Einstellungsdatei zuerst
geleert und dann neu geschrieben. Brach das Schreiben ab, waren **alle**
Einstellungen weg – Sprache, Design, gemerkte Ordner. Außerdem gingen bei
gleichzeitigem Zugriff einzelne Änderungen verloren.

### Die englische Oberfläche spricht jetzt Englisch

Über 200 Texte standen fest auf Deutsch im Programm und erschienen auch dann
auf Deutsch, wenn die Oberfläche auf Englisch stand: die gesamte Statuszeile
während einer Umwandlung, die Warnungen vor dem Start, die Meldungen zu einer
untauglichen Quelle, das Fenster von Aufgabe 7, die Kurzhinweise der
Aufgabenknöpfe und der Bericht über einen unvollständigen Dump.

### Auf dem Mac waren Knöpfe kaum zu lesen

macOS zeichnet einen einfachen Knopf als Systemknopf und ignoriert dabei die
gewählte Hintergrundfarbe. Die helle Schrift des Programms stand dadurch auf
heller Systemfläche – je nach Farbe schwer bis gar nicht lesbar; im
Y2JB-Fenster war „Konsole leeren" vollständig unsichtbar. Alle Knöpfe des
Programms sind umgestellt. Unter Windows und Linux ändert sich dadurch
nichts.

### Vier Fenster ließen sich nicht schließen

Im PS4-PKG-Wandler, im Debug-`.pkg`-Bauer und im Umbenennen-Fenster warf der
Knopf SCHLIESSEN einen Fehler ins Protokoll, statt zuzumachen; es half nur
das X der Fensterleiste. Dem Y2JB-Fenster fehlte der Knopf ganz. Im
WebKit-Fenster lag er über dem Knopf darüber. Und Aufgabe 7 blieb offen
stehen, wenn man danach eine andere Aufgabe wählte.

### Kleinere Behebungen

- Fehlende Laufzeitpakete ließen sich nicht nachinstallieren – der Versuch
  brach mit einem internen Fehler ab, und die Engine startete nicht.
- Was ein Payload nach dem Senden zurückmeldet, steht jetzt im Protokoll.
  Bisher wurde die Antwort der Konsole verworfen.
- Eine in den Einstellungen geänderte PS5-Adresse wirkte nach dem ersten
  Verbinden nie wieder – die Fenster hielten den alten Wert fest.
- Beim Zurückspielen und Löschen im Autoloader werden einzelne Fehlschläge
  gemeldet, statt nur die Zahl der gelungenen.
- Die Infobox beantwortet „AMPR EMU eingebaut?" für einen Ordner und für ein
  Abbild jetzt gleich.

---

## v1.9.6 – 06.09.2026

### Nach dem Packen sah niemand hin

In der Voreinstellung lief nach dem Erstellen eines Abbilds **keine einzige
Kontrolle** – obwohl die Prüfstufe „Schnell“ genau das versprach. Jetzt wird
die Struktur des fertigen Abbilds wirklich geprüft. Wer die Zeit sparen will,
wählt „Aus“.

Dazu weist das Programm drei Quellen zurück, die es bisher stillschweigend
verarbeitet hat und die zu einem beschädigten Abbild führten: Dateien, die
beim Lesen kürzer sind als angekündigt, Namen mit Sonderzeichen und
Verknüpfungen (Symlinks) im Dump-Ordner.

### Auf dem Mac fror der Bildschirm beim allerersten Start ein

Beim ersten Start einer frisch geladenen App zeigt macOS einen Warnhinweis –
und der erschien, während das Fenster noch unsichtbar war. Ein unsichtbares
Fenster lag dann bildschirmfüllend über allem und wartete auf einen Klick, den
niemand sehen konnte. Der Hinweis wartet jetzt, bis das Fenster wirklich da
ist.

### „AMPR aktualisieren“ meldete immer „schon aktuell“

Der Knopf verglich die angebotenen Fassungen gegen einen Bestand, in dem auch
PlayGo mitzählte – und dessen Nummer ist höher als jede AMPR-Fassung. Dadurch
galt nie wieder etwas als neu. Außerdem:

- Fassungen aus einem selbst gewählten Ordner und die mitgelieferten stehen
  jetzt gemeinsam in allen Listen. Bisher zeigte die Auswahl beim Erstellen
  nur die einen, der AMPR-Manager nur die anderen.
- Die Debug- und die Nicht-Debug-Reihe werden getrennt gezählt. Wer eine
  Fassung „no debug“ hatte, bekam dieselbe Nummer als „debug“ nie angeboten.
- Fehlen die Bibliotheken im Dump, greift das Programm jetzt auf den
  Versionsspeicher zurück, statt nach einem Ordner zu fragen oder abzubrechen.

### Die config.ini der Konsole kam mit lauter Kommentarzeichen zurück

Wer den AMPR-Lauf die Einstellungen der Konsole korrigieren ließ, bekam eine
Datei zurück, in der **alle** bisherigen Einstellungen abgeschaltet waren –
Suchpfade, Port und Einhängepunkt. Nur die geänderten Zeilen überlebten.

### Sechs Knöpfe konnten gar nicht scheitern

Handbuch, Lizenz, AMPR-Anleitung, Download-Ordner und zweimal „Im Ordner
zeigen“ meldeten nie einen Fehler – auch dann nicht, wenn die Datei längst
nicht mehr da war. Jetzt sagen sie, was schiefging.

### Zwei neue Werkzeuge

- **Anwendung installieren:** Legt eine Kachel direkt auf der PS5 an, ohne den
  Umweg über eine Paketdatei.
- **Zweiter Sendeweg für Payloads:** Ist Port 9021 zu, geht die Datei über den
  Payload Manager – danach steht der Port wieder offen. Das betrifft alle
  Wege, die etwas an die Konsole schicken.

---

## v1.9.5 – 04.09.2026

### Minimiert heruntergefahren, und das Fenster war beim nächsten Start verstellt

Wer das Programm maximiert nutzte, es dann in die Taskleiste legte und den
Rechner herunterfuhr, fand es beim nächsten Start **nicht** maximiert vor –
sondern als fast bildschirmfüllendes Fenster mit sonderbarem Versatz.

Der Grund: Ein minimiertes Fenster meldet dem Programm nicht „maximiert“,
sondern „minimiert“. Beim Merken zählte nur die Frage, ob es maximiert sei –
und die war dann verneint. Gespeichert wurde daraufhin die volle
Bildschirmgröße als gewöhnliche Fenstergröße, also genau der Wert, den das
Programm dabei eigentlich vermeiden will.

Jetzt merkt sich das Programm laufend den letzten Zustand, in dem das Fenster
**nicht** minimiert war, und greift beim Schließen darauf zurück.

Über die Taskleiste geschlossen trat das nie auf – dort stellt Windows das
Fenster vorher wieder her. Betroffen war der Weg über **Herunterfahren oder
Abmelden** bei minimiertem Programm; wer die Einstellung „Rechner nach
erfolgreichem Abschluss herunterfahren“ nutzt, konnte darauf stoßen.

---

## v1.9.4 – 04.09.2026

### Das Fenster blieb bei zwei Bildschirmen nicht, wo es war

Die in v1.9.3 eingeführte gemerkte Fenstergröße hatte einen Haken: Wer zwei
Monitore nutzt und das Fenster auf dem zweiten stehen hatte, fand es beim
nächsten Start auf dem ersten wieder – jedes Mal.

Das Programm maß die Sichtbarkeit nur am ersten Bildschirm und hielt alles
dahinter für „außerhalb“. Jetzt zählt die gesamte Fläche über alle
Bildschirme – auch wenn der zweite links steht.

Die Sicherung dahinter bleibt: Wird ein Bildschirm abgezogen, rückt das
Fenster weiterhin auf den ersten zurück, statt im Nichts zu starten.

---

## v1.9.3 – 03.09.2026

### Das Fenster merkt sich seine Größe

Bisher startete das Programm **immer** maximiert. Auf einem großen Bildschirm
hieß das: bei jedem Start von Hand an der Ecke kleiner ziehen. Jetzt kommt es
in der Größe und an dem Ort zurück, wo Sie es verlassen haben – und maximiert,
wenn es maximiert war.

Beim ersten Start bleibt alles wie bisher. Passt ein gemerkter Wert nicht mehr
– etwa weil ein zweiter Bildschirm abgezogen wurde –, rückt das Fenster in die
Mitte, statt außerhalb zu starten.

### Das Handbuch erklärt, wofür jede Aufgabe gut ist

Vor jeder der acht Aufgaben steht ein Kasten **„Wofür ist das gut?“**. Bisher
stand dort, wie man sie bedient, aber nicht, wozu man sie braucht.

Aufgabe 6 sagt jetzt, worin sie sich von den Einzelaufgaben unterscheidet, und
Aufgabe 7 erklärt zuerst, was ein AMPR EMU überhaupt ist.

### PS5-Pakete lassen sich lesen

Eine `.pkg`-Datei der PS5 zeigt auf Wunsch ihren Inhalt: Art des Pakets,
Content-ID und die Liste der Einträge. Endet die Datei früher als angekündigt –
der übliche Fall bei einem geteilten Satz –, wird gesagt, wie viel fehlt.

Der eigentliche Spielinhalt bleibt verschlüsselt; das Programm sagt das
ausdrücklich, statt eine leere Liste zu zeigen.

### Behobene Fehler

- **Spiele in Unterordnern des USB-Sticks wurden übersehen.** Die Suche auf der
  Konsole kannte nur `usb0` bis `usb3` und keine Unterordner. Wer sein Spiel in
  `/mnt/usb0/homebrew` liegen hatte, fand es dort nicht wieder – obwohl die
  Konsole selbst es längst findet. Jetzt werden alle Orte durchsucht, die
  ShadowMount+ kennt.

- **Entpackte Ordner waren nicht mehr zugänglich.** Nach dem Entpacken zeigte
  der Explorer statt der erwarteten Größe nur ein paar hundert Megabyte, und
  die Ordner ließen sich nicht öffnen – obwohl alles vollständig entpackt war.
  Das Programm legte seinen Arbeitsordner so an, dass die Berechtigungen des
  Zielordners nicht mitgalten; beim Verschieben blieb das so. Wer den Dump
  danach ansehen wollte, kam nicht mehr hinein.

---

## v1.9.2 – 03.09.2026

### Bauform wählbar – und die schnellere ist voreingestellt

Unter QUELLE steht jetzt die Zeile **BAUFORM (Container)**. Zur Wahl stehen
**exFAT im Container** und **PFS im Container**. Voreingestellt ist die erste:
Sie entsteht in einem einzigen Durchgang statt in zweien – bei einer 200-MB-
Quelle 1,3 Sekunden statt 6,3.

Wer unkomprimiert baut, bekommt weiterhin den zweistufigen Weg; die
Engine nimmt dort den Schalter für „nicht komprimieren“ sonst nicht an. Das
Protokoll sagt es, wenn es umschaltet.

### Die Infobox sagt, ob schon ein AMPR EMU drinsteckt

Neue Zeile **AMPR EMU** in den Spielangaben. Sie beantwortet eine Frage, die
vorher nur ein Blick in den Dump beantworten konnte. Wo sich die Quelle nicht
öffnen lässt – etwa bei einem UFS2-basierten `.ffpkg` – steht dort
**nicht ermittelbar** statt einer Vermutung.

### Behobene Fehler

- **Aufgabe 7 vertauschte die Bauform.** Ein als exFAT-im-Container gebautes
  Abbild kam nach dem Bearbeiten als PFS-im-Container zurück. Es behält jetzt
  die Form, aus der es stammt.
- **Pack- und Prüfstufe fielen still auf die Vorgabe zurück.** Wer
  „Vollständig“ gewählt hatte, bekam unter Umständen die schnelle Prüfung –
  dauerhaft gespeichert, ohne dass die Oberfläche etwas anderes zeigte.
- **Die Prüfstufen-Liste blieb beim Sprachwechsel stehen.** Sie wird jetzt
  mitübersetzt, wie die Packstufe daneben.
- **Der Diagnosebericht zeigte die Engine-Ausgabe nicht.** Genau die Zeilen
  von mkpfs und UFS2Tool fehlten – also der Hauptteil eines Laufs, und
  ausgerechnet dann, wenn ein Lauf an der Engine scheitert.
- **Die eingestellte Schriftgröße wirkte auf dem Mac nicht.** Sie wurde
  gelesen, aber nie angewandt.
- **Die Vorschau packte einzeln liegende Abbilder aus,** statt sie zu lesen:
  bei 200 MB 4,97 Sekunden statt 0,12.

### Neue Engine

Die PFS-Verarbeitung läuft jetzt über **MkPFS 1.0.0**. Sie meldet unter
anderem keine falschen Warnungen mehr für Container der neuen Vorgabe-Bauform,
deren Spieldateien eine Ebene tiefer liegen.

---

## v1.9.1 – 26.08.2026

### „Ungeprüft" ist nicht dasselbe wie „fehlgeschlagen"

Aufgabe 8 prüft ein `.ffpkg` über ein Werkzeug, das Administratorrechte
braucht. Fehlten die, meldete der Bericht **fehlgeschlagen** – obwohl gar
nichts angesehen worden war. Ein einwandfreies Abbild las sich dadurch wie
ein beschädigtes.

Dafür gibt es jetzt einen dritten Status **UNGEPRÜFT**, und der Bericht sagt
im Klartext, dass das kein Urteil über die Datei ist und wie sich die Prüfung
nachholen lässt.

Im Kommandozeilenmodus gibt Aufgabe 8 in diesem Fall **4** zurück statt einer
1 – weder Erfolg noch Fehlschlag.

### Geteilte .pkg-Dateien: Reihenfolge abgesichert

Beim Zusammenführen geteilter Pakete gehört `_10` hinter `_9`, nicht zwischen
`_1` und `_2`. Das ist jetzt festgehalten, zusammen mit dem Fall eines
fehlenden Mittelteils.

---

## v1.9.0 – 26.08.2026

### Neuer Knopf: WebKit Autoloader

In der Titelleiste steht ein neuer Knopf **WEBKIT AUTOLOADER**. Er öffnet
ein kleines Fenster mit drei Wegen:

- **Host starten (Windows-Programm)** – täuscht der Konsole
  `manuals.playstation.net` vor und liefert ihr den Autoloader aus.
- **Host starten (Python-Skript)** – dasselbe für Linux und macOS.
- **Installer an die PS5 senden** – bringt die `.elf` auf die Konsole.

Beim Installer entscheidet das Programm selbst, welchen Weg es nimmt:
Lauscht ein Payload-Loader auf Port 9021, geht die Datei direkt dorthin.
Schweigt der Port, sagt das Programm das und legt die Datei stattdessen
per FTP ins Wurzelverzeichnis eines USB-Datenträgers – Port 2121 oder
2021, je nachdem, welcher antwortet. Von dort holt sie der Payload
Manager der Konsole ab. Danach liegt die Kachel **WebKit Autoload** auf
dem Startbildschirm unter **Medien**.

Erscheint eine neuere Fassung der drei Dateien, genügt es, sie in den
Ordner `PS5 WebKit Autoloader` zu legen; das Programm nimmt von selbst
die höchste Versionsnummer.

### Runde Ecken

Die beiden Karten im Hauptbereich – die mit QUELLE und Zielformat sowie das
Status-Log – haben jetzt abgerundete Ecken statt rechter Winkel.

### Durchsicht, Helligkeit und Kontrast einstellbar

Im Einstellungsfenster steht unter **Darstellung** eine Reihe Schieberegler:

- **Pfad-Karte**, **Knopfleiste unten** und **Status-Log** – wie stark das
  Hintergrundbild durch die jeweilige Fläche scheint.
- **Helligkeit** und **Kontrast** für das Hintergrundbild und, davon
  unabhängig, für das Bild der Seitenleiste.

Übernommen wird beim Loslassen des Reglers. Ein Knopf stellt alle sieben
wieder auf die Vorgabe – das ist genau der Zustand, den das Programm vorher
fest eingebaut hatte.

Das Status-Log reagiert schwächer als die beiden anderen Flächen: Es ist ein
Textfeld und damit deckend, ein Bild kann dort nicht durchscheinen. Der Regler
zieht stattdessen seine Farbe zur Farbe des Bildes hin.

### Miniaturvorschau der Hintergrundbilder

Neben beiden Klapplisten steht jetzt eine kleine Vorschau des gewählten
Bildes – mit Helligkeit und Kontrast, also so, wie es im Fenster ankommt.

### SHADOWMOUNT+ ist umgezogen

Der Konfigurationseditor sitzt nicht mehr als eigener Knopf in der
Titelleiste, sondern unter **WEITERE TOOLS**. Er kann alles wie vorher.

### Das Fenster steht beim Start still

Bisher sprang der Inhalt kurz nach dem Erscheinen des Fensters einmal
nach oben: Die obere Bedienzeile rutschte 8 Pixel höher, und die Karte
wurde flacher. Grund war die Reihenfolge – die endgültige Fensterbreite
stand erst fest, als das Fenster schon zu sehen war. Jetzt ist die
Anordnung fertig, bevor das Fenster erscheint.

---

## v1.8.100 – 25.08.2026

### Jetzt auch das ß

Mit v1.8.99 kamen die Umlaute; hier folgt der zweite Teil. Aus
„heisst“ wird „heißt“, aus „ausserhalb“
„außerhalb“, aus „Grösse“
„Größe“.

Das betrifft weniger Stellen, als man denkt: **von 194 geprüften
Wörtern brauchten 18 ein ß**. Nach kurzem Vokal bleibt es bei ss,
und das ist der häufigere Fall – „dass“,
„muss“, „Prozess“, „gemessen“,
„Klasse“ und „Abschluss“ stehen unverändert.

Eine Regel gibt es dabei nicht einmal im Ansatz: „Masse“ und
„Maße“ sind dasselbe Wortbild mit verschiedener Bedeutung.
Entschieden wurde deshalb wieder Wort für Wort.

Umgestellt sind 26 Textstellen im Programm und 54 in den Dokumenten. Dabei
kam heraus, dass ältere Changelog-Einträge noch die alte
Schreibweise trugen – auch die sind jetzt nachgezogen. Nur im Eintrag
zu v1.8.99 bleibt sie stehen: dort wird das Vorher zitiert.

### Behoben: Der Drehknopf blieb beim Designwechsel dunkel

Der Drehknopf für die Kernzahl holte seine Farben nur einmal, beim
Aufbau des Fensters. Wer danach auf das **helle** oder **mittlere** Design
umschaltete, hatte einen dunkelblauen Knopf auf heller Karte sitzen. Er
zieht jetzt mit.

### Aufgeräumt

Im Quelltext lag eine 1,78 MB große, vollständig ungenutzte Kopie
einer alten MkPFS-Fassung (0.0.8) – das Programm benutzt seit Langem
0.0.9 aus dem mitgelieferten Ordner. Zusammen mit weiteren Resten ist die
Programmdatei dadurch **42,9 % kleiner** geworden. Für Sie ändert
sich dadurch nichts außer der Ladezeit.

---

## v1.8.99 – 25.08.2026

### Echte Umlaute in der ganzen Oberfläche

An vielen Stellen stand bisher die Behelfsschreibweise: „fuer“ statt
„für“, „ueber“ statt „über“,
„geprueft“ statt „geprüft“. Das betraf das Protokoll
im Hauptfenster, die Meldungen der Prüfung, die Anzeigediagnose, die
Umgebungsprüfung und die Hinweise in den Dialogen.

Jetzt steht dort, was dort hingehört – in **410 Textstellen**
umgestellt. Zwei Beispiele aus der Diagnose:

- vorher: `Sichtbare Raender: keine (Fokusrahmen zaehlen nicht mit)`
- jetzt: `Sichtbare Ränder: keine (Fokusrahmen zählen nicht mit)`

Auch das Handbuch und der Changelog sind nachgezogen.

**Warum das nicht einfach „suchen und ersetzen“ war:** Die Buchstaben
„ue“ stehen auch dort, wo kein Umlaut hingehört – in
„neue“, „Quelle“, „Steuerung“,
„Vertrauenswürdig“. Eine schlichte Ersetzung hätte daraus
„nü“ und „Vertraünswürdig“ gemacht.
Umgestellt wurde deshalb über eine geprüfte Wortliste, Wort für
Wort entschieden.

**Was bewusst gleich bleibt:** Platzhalter wie `{hoehe}` sind Kennungen, keine
Sprache – sie bleiben, sonst findet das Programm sie nicht mehr. Und die
Kommentare im Quelltext sind Entwicklertext und wurden nicht angefasst.

---

## v1.8.98 – 25.08.2026

### Knopf 7 führt jetzt zu allen drei Wegen

Bisher war der AMPR EMU verstreut: Knopf 7 in der Seitenleiste bot den einen
Weg, zwei Knöpfe oben in der Titelleiste die beiden anderen. Wer nicht
wusste, dass es die oberen gibt, hat sie nie gefunden.

Jetzt öffnet **Knopf 7** ein kleines Fenster ohne Rahmen, mit runden
Ecken, und darin stehen alle drei zur Wahl:

- **AMPR EMU – neue Methode** (ab ShadowMount+ 1.7 alpha8)
- **AMPR EMU – alte Methode** (bis alpha6)
- **AMPR EMU ins Backup einbauen** (der bisherige Weg im Hauptbereich)

Neben den beiden Methoden steht je ein Knopf **Anleitung** – er
öffnet die Beschreibung zu genau dieser Fassung.

Ein zweiter Druck auf Knopf 7 schließt das Fenster wieder. Die beiden
Knöpfe oben in der Titelleiste sind dafür weggefallen – die
Leiste hat dadurch wieder Platz.

Das Fenster nimmt die Farben des gewählten Designs an und stört
Hintergrundbilder mit Transparenz nicht.

### Neu: Die Ablage ist wählbar – pro Spiel, global oder Emulatoren

ShadowMount+ liest Bibliotheken aus drei Quellen. Bisher benutzte das
Programm nur die erste. Im Auswahlfenster stehen jetzt alle drei:

- **Pro Spiel** – wie bisher: in den Backport-Ordner des Titels, sonst
  in den Spielordner. Gilt nur für dieses eine Spiel.
- **Global** – nach `/data/shadowmount/fakelib`. Gilt für **jedes**
  erfasste Spiel. Bei gleichem Dateinamen gewinnt voreingestellt die Datei
  des Spiels; das steuert `global_fakelib_priority`.
- **Emulatoren** – nach `/data/shadowmount/emus`. Erst ab 1.7 alpha8,
  und mit einer Einschränkung, die leicht zu übersehen ist: Dieser
  Ordner **ersetzt nur Dateien, die im fakelib des Spiels schon liegen**.
  Bei einem Spiel ohne `libSceAmpr.sprx` bringt er allein nichts.

Steht in Ihrer `config.ini` ein anderer Ordner, wird der benutzt – nicht
der Standard. Und ist der zugehörige Schalter ausgeschaltet
(`global_fakelib=0`, `update_emulators=0`), sagt das Protokoll es: Die
Dateien ließen sich sonst richtig ablegen und würden trotzdem nie
benutzt.

Die gewählte Ablage bleibt über Programmstarts hinweg gemerkt. Der
gewählte Weg ist am Haken zu erkennen, nicht nur an der Farbe.

### Behoben: Der Einbau ins Backup landete im falschen Ordner

Wer den AMPR EMU fest in ein Backup einbaut, legt zwei Bibliotheken in einen
Ordner im Spielverzeichnis. **Welcher Ordner das sein muss, war
einstellbar** – und die falsche Wahl führte dazu, dass die Konsole
die Dateien schlicht übersah. Ohne Meldung: Das Spiel startete, nur ohne
den Emulator.

Der Grund steht in ShadowMount+ selbst. Bis Fassung 1.7 alpha6 wurde
`fakelib2` bevorzugt und `fakelib` war der Rückfall; **ab alpha8 zählt
im Spielordner nur noch `fakelib`**. Eingehängt wird immer nur *ein*
Ordner. Nur `fakelib` wirkt also in beiden Fassungen – und genau dorthin
legt das Programm die Bibliotheken jetzt, ohne Nachfrage.

Zwei Dinge, die daran hängen:

- **Backport und AMPR EMU benutzen denselben Ordner.** Vorher konnten sie
  auseinanderlaufen – dann wirkte einer von beiden nicht.
- **Alte Sicherungen bleiben erreichbar.** Wer früher mit `fakelib2`
  gearbeitet hat, dessen Originaldateien liegen dort. Das Zurücksetzen
  durchsucht deshalb weiterhin beide Ordner und legt **jedes** gefundene
  Original wieder an seinen Platz.

Ist im Spielordner eine Ablage, die nur unter einer der beiden Fassungen
wirkt, steht das jetzt im Protokoll.

### Behoben: Ohne Konsole wurde nie etwas abgelegt

Wer die beiden Methoden ohne Verbindung zur PS5 benutzte, wählte einen
Spielordner am Rechner aus, sah alle Schritte durchlaufen – und bekam am
Ende nur „fehlgeschlagen“. Der Grund: Der letzte Schritt rief eine
Funktion auf, die es im Programm gar nicht gab. Abgelegt wurde nichts.
Jetzt legt er die Bibliotheken wirklich ab und sichert ein vorhandenes
Original einmalig als `.orig`.

### Kleinigkeiten

- Der Ordner mit den Diagnoseberichten läuft nicht mehr voll – die
  zehn neuesten bleiben, ältere räumt das Programm beim nächsten
  Bericht selbst weg.
- Drei Stellen, an denen ein fehlgeschlagenes Speichern stillschweigend
  verschluckt wurde, melden sich jetzt im Protokoll.

---

## v1.8.97 – 25.08.2026

### Neu: Farbsehschwäche auswählbar

Rund sechs von hundert Männern können Rot und Grün nicht zuverlässig
unterscheiden. Für sie sahen Erfolg, Warnung und Fehler bisher ähnlich aus –
im hellen Design waren Warnung und Fehler praktisch nicht auseinanderzuhalten.

In den **Einstellungen** steht dazu jetzt eine Auswahl:

- Keine
- Deuteranopie (Grünschwäche, am häufigsten)
- Protanopie (Rotschwäche)
- Tritanopie (Blauschwäche)
- Achromatopsie (kein Farbsehen)

Die Auswahl wirkt **sofort**, ohne Neustart. Geändert werden nur die Farben,
die eine Bedeutung tragen – Erfolg, Warnung, Fehler. Hintergründe, Schrift und
das gewählte Design bleiben, wie sie sind.

Der Gedanke dahinter ist nicht „andere Farben“, sondern eine andere Richtung:
Rot gegen Grün ist genau die Achse, die bei den häufigen Formen ausfällt.
Blau gegen Gelb bleibt erhalten – Erfolg wird deshalb türkis statt grün.
Dazu kommt Helligkeit als zweites Merkmal, das auch dort trägt, wo gar keine
Farbe wahrgenommen wird.

---

## v1.8.96 – 25.08.2026

### Die Oberfläche ist randlos

Um Karten, Eingabefelder, Listen und das Protokollfenster lagen dünne Linien.
Sie unterbrachen das durchlaufende Hintergrundbild und ließen die Oberfläche
unruhig wirken. **63 solcher Stellen** sind entfernt – im Hauptfenster wie in
allen Werkzeugfenstern.

Erhalten bleiben nur die drei **Farbfelder** im Design-Dialog: Ohne Umrandung
wäre nicht zu sehen, wo eine Farbe aufhört.

### Eingabefelder bleiben erkennbar

Ein Feld ohne Rand wäre unsichtbar, wenn es dieselbe Farbe hätte wie die
Fläche darunter – man sähe nicht mehr, wo zu klicken ist. Eingabefelder tragen
deshalb jetzt eine eigene, leicht abgesetzte Füllung. Sie leitet sich aus dem
gewählten Design ab und passt damit zu allen dreien.

Im hellen Design hob sich auch das Protokollfenster zu wenig ab; seine Farbe
ist etwas kräftiger geworden.

### Bedienung per Tastatur bleibt möglich

Bisher zeigte ein Rahmen, welcher Knopf gerade dran ist. Der Rahmen ist weg –
stattdessen ändert sich die **Fläche** des Bedienelements. Auf dunklen Flächen
wird sie heller, auf hellen dunkler, damit es in jedem Design zu sehen ist.

---

## v1.8.95 – 25.08.2026

### Das Programm ist wieder eine einzige Datei

AMPR EMU und PlayGo lagen seit v1.8.94 in einem Ordner **neben** dem Programm.
Der Gedanke dahinter: Eine neue AMPR-Fassung hätte sich hineinlegen lassen,
ohne auf ein Update zu warten.

Der Preis dafür war zu hoch. Wer das Programm weitergibt, verschiebt oder aus
dem Download-Ordner heraus startet und den Ordner dabei vergisst, hat in
**Aufgabe 7** keine einzige Version zur Auswahl – und zwar wortlos, mit der
Meldung „keine passende Datei“, ohne dass die Ursache erkennbar wäre.

Beides steckt jetzt wieder in der Programmdatei. Sie wächst dadurch um rund
1 MB. Beim Entpacken des heruntergeladenen Bündels ist nichts mehr
mitzukopieren.

**Eigene AMPR-Fassungen bleiben möglich:** Der AMPR-EMU-Manager hat dafür eine
eigene Ordnerwahl, auf der Kommandozeile leistet `--ampr-store` dasselbe.

### Die Umgebungsprüfung meldete auf Linux und macOS Fehler, die keine waren

`--doktor` prüft, ob sich die mitgelieferten Programme starten lassen. Auf
Linux und macOS hielt sie dabei auch Dateien für Programme, die keine sind –
etwa eine Lizenzdatei – und meldete dafür einen Fehler. Entschieden wird jetzt
am Dateiformat statt am Dateirecht.

---

## v1.8.94 – 25.08.2026

### Der Fortschrittsbalken bleibt nicht mehr stehen

In seltenen Fällen konnte die Anzeige einfrieren: Balken, Prozentzahl und
Statuszeile rührten sich nicht mehr, ohne dass eine Meldung erschien oder das
Programm abstürzte. Die Aufgabe lief dabei im Hintergrund weiter, war aber
nicht mehr zu verfolgen.

Die Anzeigerechnung verträgt jetzt jeden Wert, der bei ihr ankommt. Zusätzlich
bleibt der Balken immer innerhalb der Skala – bisher konnte ein Rechenfehler
ihn voll oder leer zeichnen, was ebenfalls wie Stillstand aussah.

### Sammelkonvertierung: eine durchgehende Anzeige statt mehrerer Anläufe

Bei mehreren Dateien lief der Balken bisher für jede Datei von vorn los. Der
Sprung zurück auf 0 % sah aus, als beginne alles von Neuem. Jede Datei bekommt
jetzt ihren Abschnitt: Bei zwei Dateien läuft die erste von 0 auf 50 %, die
zweite von 50 auf 100 %. Rückwärts läuft der Balken nie mehr.

Steht die Anzeige einmal länger als fünf Sekunden still – etwa während eines
großen Schreibvorgangs –, erscheint eine mitlaufende Uhr, damit erkennbar
bleibt, dass gearbeitet wird.

### Neu: Umgebungsprüfung („Doktor“)

Beantwortet in Sekunden, woran es liegt, wenn etwas nicht läuft. Im Fenster
**DIAGNOSE** im Abschnitt *Doktor*, oder als Befehl:

    PS5_Dump_Image_Converter.exe --doktor "E:\Temp" "E:\Ziel"

Geprüft werden unter anderem abgeschaltete lange Pfade in Windows (sie lassen
Pakete mit tiefen Ordnern abbrechen, oft mit einer Meldung, die nach etwas
anderem klingt), das Dateisystem der gewählten Ordner (auf FAT32 endet jede
Datei bei 4 GB), Schreibrecht und freier Platz, ob sich die mitgelieferten
Programme starten lassen, und ob die Einstellungsdatei lesbar ist.

Die Ausgabe eignet sich zum Kopieren in eine Fehlermeldung. Sie enthält keine
Zugangsdaten und stellt keine Verbindung ins Internet her. Die
Eingabeaufforderung muss als Administrator geöffnet sein – das Programm
verlangt die Rechte für jeden Aufruf.

### Der Diagnosebericht sagt mehr über Geschwindigkeit und Zustand

Zwei neue Abschnitte:

- **Optimierung** – Durchsatz der letzten Aufgabe, verglichen mit dem besten je
  gemessenen Lauf derselben Kompressionsstufe. Wird eine Aufgabe deutlich
  langsamer als früher, steht das jetzt im Bericht statt unbemerkt zu bleiben.
  Dazu die Größenaufteilung der Auslieferung und die Fassungen der
  Rechenbibliotheken.
- **Eigenschaften** – das Programm prüft beim Erstellen des Berichts selbst
  nach, ob seine Anzeigerechnung und der Leser der Spieldaten sich noch
  regelgerecht verhalten.

### AMPR EMU und PlayGo liegen jetzt neben dem Programm

Die Bibliotheken stecken nicht mehr in der Programmdatei, sondern im Ordner
**PlayGo & AMPR_EMU** daneben – wie die Hintergrundbilder. Neue Versionen
lassen sich damit einfach hineinlegen, ohne auf ein Programm-Update zu warten.
Beim Entpacken des heruntergeladenen Bündels ist der Ordner mitzukopieren.

---

## v1.8.93 – 23.08.2026

### PS4-PKG: Das zweite Backup zeigte die Spiele des ersten

Der schwerwiegendste Fehler dieser Fassung, aus der Praxis gemeldet. Der
Ablauf war reproduzierbar:

1. Ein PKG-Backup einlesen – alles wurde richtig angezeigt.
2. Ein zweites Backup einlesen – nur noch ein Fehler.
3. Ab da ließ sich **gar kein** Backup mehr einlesen, auch das erste nicht,
   das eben noch funktioniert hatte.

Beim Einlesen legt das Werkzeug ein Verzeichnis der gefundenen Spiele an. Das
wurde beim nächsten Mal wiederverwendet, **ohne zu prüfen, ob es überhaupt
zur neuen Quelle gehört**. Da alle Quellen denselben Arbeitsordner benutzen,
traf das immer zu: Das zweite Backup bekam die Spieleliste des ersten, mit
Verweisen auf Dateien, die es gar nicht betraf.

Das Verzeichnis hält seit jeher fest, woraus es entstanden ist – verglichen
wurde es nur nie. Jetzt wird verglichen und bei Abweichung neu eingelesen.
Wer dieselbe Quelle erneut einliest, wartet dabei nicht länger als bisher.

Alte Arbeitsordner müssen nicht von Hand aufgeräumt werden; sie werden
erkannt und ersetzt.

### Ein Fenster nahm dem Hauptfenster das Mausrad

Wer einmal mit der Maus über **Einstellungen** oder **Design-Einstellungen**
gefahren war, konnte danach den Inhalt des Hauptfensters nicht mehr mit dem
Mausrad rollen – bis zum Neustart des Programms.

Die beiden Fenster meldeten ihr Mausrad global an und meldeten es beim
Verlassen wieder ab. Dabei ging jede andere Mausrad-Zuordnung mit verloren,
auch die des Hauptfensters. Sie melden es jetzt nur noch für ihr eigenes
Fenster an.

### Die Protokolldatei wuchs ungebremst

Sie war auf 22 MB angewachsen, weil nichts ihre Größe begrenzte. Jetzt legt
das Programm bei 4 MB eine neue an und behält drei ältere.

Ein zweiter Grund für die Größe: Testläufe schrieben in dieselbe Datei wie
das laufende Programm. Im Diagnosebericht standen dadurch Zeilen, die
siebzehnmal dasselbe sagten und nach einem Fehler aussahen – tatsächlich
waren es Rückstände aus Testläufen. Tests schreiben jetzt woanders hin.

### Der Diagnosebericht meldet nur noch Echtes

- **„requests: fehlt"** stand im Bericht, obwohl das Programm diese
  Bibliothek gar nicht benutzt. Dasselbe galt für `paramiko`. Beide sind aus
  der Prüfliste heraus – eine falsche Fehlmeldung schickt nur auf die Suche
  nach einem Schaden, den es nicht gibt.
- **Die Größe der Protokolldatei steht jetzt im Bericht.** Wäre sie vorher
  schon dort gestanden, wären die 22 MB sofort aufgefallen.
- Der Bericht liest die Protokolldatei nur noch am Ende an, statt sie
  vollständig in den Speicher zu laden.

## v1.8.92 – 23.08.2026

### Ein Drehknopf statt der alten Spinbox

Die Zahl der **Worker** wurde bisher über ein Zahlenfeld mit zwei winzigen
Pfeilchen eingestellt. Die waren schwer zu treffen und sahen zwischen den
runden Bedienteilen ringsum fremd aus. An ihrer Stelle sitzt jetzt ein
Drehknopf: ein Ring, der sich mit gedrückter Maustaste durch den ganzen
Bereich führen lässt.

Drehknöpfe haben einen bekannten Nachteil – einen bestimmten Wert trifft man
schlechter als mit einem Zahlenfeld. Deshalb gibt es weiterhin vier genaue
Wege zum Ziel: **Mausrad** und **Pfeiltasten** ändern um eins, ein
**Doppelklick** springt zur Voreinstellung zurück, und die eingestellte Zahl
steht groß in der Mitte des Knopfes. Raten muss also niemand.

### Die AMPR-Spieleauswahl zeigt, um welches Spiel es geht

In der Auswahl standen die Spiele als `CUSA00775 (CUSA00775)` – die Kennung
zweimal, der Name nirgends. Jetzt steht dort der **Spielname**, die Kennung
bleibt in Klammern dahinter.

Die Namen liest das Programm aus der `param.sfo` beziehungsweise `param.json`
des jeweiligen Spiels von der Konsole. Für 20 Spiele dauert das etwa eine
Sekunde, und es geht dabei nichts ins Netz.

### Warum die Spielnamen vorher nie ankamen

Dahinter steckte ein Fehler im Lesen der `param.sfo`. Der Dateikopf trägt
**vier** Felder: Version, zwei Zeiger und die Anzahl der Einträge. Das
Programm las alle vier, ordnete sie aber **um eines versetzt** zu – die
Version landete auf dem ersten Zeiger, und als „Anzahl der Einträge" kam die
Adresse der Datentabelle heraus, eine viel zu große Zahl.

Der Leser lief daraufhin über das Dateiende hinaus, brach ab und lieferte
**gar nichts** zurück. Es stand also nie ein falscher Name da, sondern immer
ein leeres Feld. Betroffen war überall dort, wo Angaben aus einer `param.sfo`
gezeigt werden, nicht nur in dieser Auswahl.

### Das Auswahlfenster hat jetzt eine Größe und einen Rollbalken

Das Fenster war deutlich zu hoch geraten. Es ist jetzt etwa so groß wie das
Fenster des **JS Loaders** und hat einen **Rollbalken**; das Mausrad rollt
ebenfalls. Bei vielen Spielen bleiben die Knöpfe am unteren Rand damit
erreichbar, statt aus dem Bild zu rutschen.

### Online-Nachschlag: die Sperre gilt nur noch auf dem Mac

Seit v1.8.74 fragte das Programm **nirgends** mehr von sich aus bei
prosperopatches.com und orbispatches.com nach fehlenden Angaben. Abgestellt
wurde das damals wegen des Macs, wo die Firewall jede Verbindung meldet –
betroffen waren dann aber alle Systeme.

Unter **Windows und Linux** schlägt das Programm jetzt wieder von sich aus
nach. Auf dem **Mac** bleibt es abgeschaltet. In beiden Fällen ist das nur die
Werkseinstellung: Wer die Einstellung einmal selbst gesetzt hat, behält sie –
ein bewusstes Nein unter Windows gilt genauso wie ein bewusstes Ja auf dem
Mac. Der Knopf **Fehlende Angaben online nachschlagen** wirkt unabhängig davon
weiterhin überall.

## v1.8.91 – 23.08.2026

### CREDITS nennt den bestimmungsgemäßen Zweck

Im Fenster **CREDITS** steht jetzt zwischen Danksagung und Fußzeile eine
kurze Zeile: *Nur für eigene, rechtmäßig erworbene Inhalte. Nutzung auf
eigene Verantwortung. Keine Verbindung zu Sony Interactive Entertainment.*

Bewusst abgesetzt und **nicht** im Danksagungstext – der ist ein Dank an die
Community und soll das bleiben. Die ausführliche Fassung steht in der
[README](README.md).

### Die Danksagung ist vollständig

Ein Abgleich der Danksagung mit der Lizenzübersicht und allen 25
mitgelieferten Payloads brachte drei Lücken zutage:

- **SvenGDK** war nicht namentlich genannt. Der UFS2Tool-Autor stand in der
  Lizenzübersicht und in der README, in der Danksagung aber nur als „die
  Autorinnen und Autoren von UFS2Tool“ – während alle anderen einzeln
  aufgeführt sind.
- **Sechs Payloads** kamen gar nicht vor: OnionHEN, PIZZA-HEN, bfpilot,
  Dump Installer, kstuff lite und PS5Upload. Bei ihnen lässt sich kein
  Urheber ermitteln, weil die Dateien keine Angabe enthalten. Sie sind jetzt
  mit Projektnamen genannt, samt Einladung an ihre Entwickler, sich zu melden.
- **OnionHEN** fehlte als einziger der 25 Payloads in
  [THIRD_PARTY_LICENSES.md](THIRD_PARTY_LICENSES.md) – nachgetragen.

### Aufgeräumte Startseite

Die [README](README.md) ist von 804 auf 174 Zeilen geschrumpft. Weggefallen
ist vor allem der Versionsverlauf, der hier im Changelog steht – doppelt
gepflegt half er niemandem. Die Bedienung erklärt das Benutzerhandbuch, das
die README jetzt verlinkt.

## v1.8.90 – 23.08.2026

### Die Quelle startet leer, das Ziel bleibt stehen

Bisher standen beim Programmstart **beide** Pfade noch so da wie beim letzten
Mal. Das ist beim Ziel bequem – bei der Quelle aber riskant: Ein Klick auf
START wandelte dann den Dump der letzten Sitzung um, und das fällt erst auf,
wenn das Ergebnis fertig ist.

Ab jetzt:

| Feld | Beim Start |
| --- | --- |
| **QUELLE** | leer – muss bewusst gewählt werden |
| **ZIEL** | der zuletzt benutzte Ordner |

Die Begründung für den Unterschied: Ein falsches **Ziel** fällt sofort auf –
es entsteht eine Datei am falschen Ort, verwechselt wird nichts. Eine falsche
**Quelle** merkt man erst am fertigen Abbild.

Bequem bleibt es trotzdem: Der Knopf **Durchsuchen** öffnet weiterhin im
zuletzt benutzten Quellordner. Es ist also ein Klick mehr – kein Suchen von
vorn.

## v1.8.89 – 23.08.2026

### Aufgeräumt: 95 Zeilen, die nie liefen

Der Programmcode wurde gezielt nach Stellen durchsucht, die nie ausgeführt
werden. Am Verhalten ändert sich dadurch **nichts** – was nie lief, kann auch
nichts anders machen.

Gefunden und entfernt:

| Was | Umfang |
| --- | --- |
| Fünf Funktionen, die niemand aufruft | 86 Zeilen |
| Eine Rechnung, deren Ergebnis nie gelesen wird | 8 Zeilen |
| Reste einer ausgebauten Geschwindigkeitsanzeige | 3 Zeilen |

Die Rechnung ist der interessanteste Fall: Sie lief bei **jeder**
Fortschrittsmeldung – also während einer Umwandlung fortlaufend – und ihr
Ergebnis wurde nirgends verwendet.

Nicht angetastet wurden Funktionen, die zwar niemand im Programm aufruft,
die aber vom System gerufen werden (etwa die Behandlung von
Netzwerkanfragen) oder die als Schnittstelle gedacht sind.

### AMPR-Index-Builder: "app0" heißt jetzt "Dump"

Im Fenster **AMPR-Index-Builder** stand an drei Stellen "app0" – die
Beschriftung des Ordnerfelds, der Titel des Auswahldialogs und die
Begrüßung im Protokoll. Gemeint war immer der Dump-Ordner, und genau so
heißt es jetzt auch.

Unverändert bleibt die Meldung "Durchsuche /app0 auf der PS5": Dort ist
`/app0` der tatsächliche Pfad auf der Konsole, keine Beschriftung.

### Ein irreführender Kommentar richtiggestellt

Ein Kommentar benannte den falschen Verbraucher eines Zwischenspeichers.
Beim Aufräumen führte das beinahe dazu, etwas zu entfernen, das noch
gebraucht wird – der Speicher liefert die letzten 60 Protokollzeilen an den
**Diagnosebericht**. Der Kommentar sagt das jetzt.

## v1.8.88 – 23.08.2026

Kein neuer Funktionsumfang – diese Ausgabe behebt zwei Fehler, die auffielen,
weil der Programmcode einmal gezielt danach durchsucht wurde. Beide hatten
gemeinsam, dass sie **nichts meldeten**.

### Abbrechen stoppt jetzt wirklich alles

Beim Abbrechen eines Vorgangs sollte auch der Fortschrittsmesser stehen
bleiben, der während des Packens die Zieldatei beobachtet. Das war so
vorgesehen und im Programm sogar als Schritt 3 beschrieben – nur griff der
Schritt ins Leere.

Die Folge: Nach dem Abbruch lief im Hintergrund alle 150 Millisekunden eine
Messung weiter, bis das Packen von sich aus zu Ende kam. Bei einem großen
Abbild konnte das Minuten dauern. Sichtbar war davon nichts, aber nötig war es
auch nicht.

### Ein Lesefehler führte zum Absturz statt zu einer Meldung

Beim Ermitteln von Spielname und Title-ID liest das Programm zwei Dateien aus
dem Dump. Ist eine davon vorhanden, lässt sich aber nicht öffnen – gesperrt,
keine Leserechte, Fehler auf dem Datenträger –, war dafür eine saubere
Behandlung vorgesehen: Meldung ins Protokoll, weiter geht es ohne den Namen.

Diese Behandlung stürzte selbst ab. Statt der Meldung gab es einen Programm
fehler. Jetzt geschieht, was vorgesehen war.

## v1.8.87 – 23.08.2026

### PS4 PKG → ffpfsc einmal ganz durchgemessen

Die Funktion wurde von Anfang bis Ende durchgespielt und gegen die
Beschreibung des Originalwerkzeugs gehalten. Ergebnis: Sie arbeitet korrekt –
in **beiden** Ausgabeformaten.

| Format | Ergebnis |
| --- | --- |
| `.ffpfsc` | 80,8 MB, die Prüfung meldet 0 Warnungen und 0 Fehler |
| `.exfat` | 437,4 MB, gültiges exFAT-Dateisystem |

Das **exFAT-Format war bislang nie erprobt** – es geht. Ebenso stimmen die
Randfälle: Ein zweiter Bau ohne `--force` nennt Datei und Abhilfe, nach einem
Fehlschlag bleiben keine halben Dateien liegen, und der Arbeitsordner schrumpft
nach dem Lauf von 400 auf 6 MB.

### Wenn der Entpacker abstürzt, steht das jetzt da

An einem bestimmten Update-Paket stürzt der mitgelieferte Entpacker ab. Bisher
lasen Sie:

    extractor failed (3221225477) for ...pkg:

Eine nackte Zahl – und hinter dem Doppelpunkt nichts, denn ein abgestürztes
Programm hinterlässt keine Meldung. Wer das liest, sucht den Fehler bei sich
oder in der Datei. Jetzt steht dort, was wirklich los ist: dass der Entpacker
abgestürzt ist, woran das liegt – und **dass es nicht am Paket und nicht an
Ihrer Einrichtung liegt**.

### Intel-Macs bekommen keinen unbrauchbaren Helfer mehr

Die Mac-Fassung der beiden Hilfsprogramme gibt es nur für **Apple Silicon**.
Auf einem Intel-Mac wurde sie trotzdem angeboten und scheiterte beim Start.
Das Programm sieht jetzt nach, für welchen Prozessor eine Datei gebaut ist:

| Rechner | Ergebnis |
| --- | --- |
| Windows | die Windows-Fassung |
| Mac mit Apple Silicon | die Mac-Fassung |
| Mac mit Intel | keiner – das Fenster sagt es offen |
| Linux | keiner – dasselbe |

Besser vorher wissen als mitten im Lauf stehen bleiben.

## v1.8.86 – 23.08.2026

### Werkzeugfenster: derselbe Knopf schließt wieder

Bisher öffnete jeder Druck auf einen Knopf der oberen Leiste ein Fenster –
auch wenn es schon offen war. Jetzt schließt der zweite Druck es wieder.
Das gilt für alle Knöpfe, die ein Fenster öffnen, ebenso für die Einträge
unter **WEITERE TOOLS** und das Rechtsklick-Menü.

Läuft in einem Fenster gerade etwas, bleibt es stehen und kommt nach vorn,
statt den Vorgang abzuschneiden. Schließen Sie es von Hand über das X,
öffnet der nächste Druck wieder eines.

**FileZilla** und das **Benutzerhandbuch** sind ausgenommen – die starten
ein fremdes Programm, da gibt es nichts umzuschalten.

### PS4 PKG → ffpfsc: die Meldungen sagen jetzt die Wahrheit

Drei Fehler, die alle in dieselbe Falle führten – man suchte die Ursache an
der falschen Stelle:

| Was Sie bisher lasen | Was wirklich los war |
| --- | --- |
| „Paket nicht unterstützt oder verschlüsselt“ | Der **Zielpfad war zu lang**. Das Paket war einwandfrei. |
| „provide TITLE_ID or --all“ – obwohl `--all` angegeben war | Es gab **kein brauchbares Spiel**. |
| gar nichts, der Fehlertext fehlte ganz | Der Text enthielt ein Zeichen wie **®**, und daran ging die Ausgabe verloren. |

Der mitgelieferte Entpacker endet bei 259 Zeichen Pfadlänge. Das Programm
warnt jetzt **vorher**, wenn es eng wird, und benennt hinterher die
tatsächliche Ursache samt Abhilfe: einen kürzeren Zielordner wählen.

### Der Arbeitsordner weicht aufs richtige Laufwerk aus

Wird der Pfad zu lang, legt das Programm seinen Arbeitsordner woanders an.
Das ging bisher **immer auf das Systemlaufwerk** – also dorthin, wo Windows
liegt und der Platz meist am knappsten ist. Bei einem großen Spiel kann das
die Platte füllen.

Jetzt bleibt der Ausweichordner auf dem **Laufwerk Ihres Zielordners**:
Wählen Sie ein Ziel auf `E:`, arbeitet das Programm unter
`E:\ps4ffpsc_arbeit`. Kurze Zielpfade bleiben unverändert dort, wo Sie sie
hingelegt haben.

Außerdem greift die Schranke früher. Der alte Wert rechnete den Spieltitel
im Ordnernamen nicht mit und ließ nur zehn Zeichen Luft – bei einem Spiel
mit längerem Namen scheiterte die Umwandlung.

### macOS: PS4 PKG → ffpfsc lief gar nicht

Auf dem Mac brach die Funktion mit `Permission denied` ab. Zwei Ursachen:

1. Das Programm griff zur **Windows-Datei** des Entpackers, obwohl die
   passende Mac-Fassung danebenlag.
2. Beim Verpacken in das `.app` verlieren die Hilfsprogramme ihr
   Ausführungsrecht – es wird jetzt nachgezogen.

Dasselbe betraf das Einbetten von DLC: Dort fiel der Helfer bisher
**kommentarlos** aus, ohne jede Meldung.

## v1.8.85 – 23.08.2026

### PS4 PKG → ffpfsc ist wieder da

Die Funktion war in v1.8.82 vollständig entfernt worden. Sie ist jetzt
vollständig zurück:

| | |
| --- | --- |
| Eingebettetes Werkzeug | `PS4FFPFSC-0.2.8/` – 52 Dateien, 11 MB |
| Fenster und Menüeintrag | wie vorher, unter **WEITERE TOOLS** |
| Texte | 65 Sprachschlüssel |
| Tests | 71 Prüfungen in zwei Dateien, dazu der Layouttest |
| Handbuch | der Abschnitt – jetzt als **13.9**, weil 13.8 inzwischen AMPR EMU ist |

### Was NICHT zurückkommt

**Der Knopf NP-BINDUNG.** Der war schon eine Ausgabe vor dem Ausbau entfernt
worden, in v1.8.81, nachdem an der Konsole gemessen war, dass er nichts
bewirkt: Trophäen registrieren sich bei PS4-Titeln aus einem Abbild nicht,
und daran ändert das Nachlegen von Dateien nichts. Wiederhergestellt wurde
deshalb der Stand von **v1.8.81** – die Funktion vollständig, aber ohne dieses
Versprechen.

Aus demselben Grund trägt der Handbuchabschnitt den **korrigierten** Text: die
belegte Ursache, den Gegenbeweis über sechs PS5-Titel und alle vier
widerlegten Versuche – nicht die überholte Fassung von v1.8.80.

## v1.8.84 – 23.08.2026

### Werkzeugfenster bleiben vorn

Hattest du ein Fenster aus der oberen Leiste offen und wolltest den nächsten
Knopf drücken, war das erste danach verschwunden. Es lag hinter dem
Hauptfenster.

Schuld war nicht das Öffnen des zweiten Fensters, sondern der Klick auf das
Hauptfenster, den du brauchst, um an den Knopf zu kommen: Der holt es nach
vorn, und die Werkzeugfenster gehörten bisher zu niemandem – Windows hatte
also keinen Anlass, sie oben zu halten.

Jetzt gehören sie zum Hauptfenster und bleiben garantiert davor. **Ihren
Eintrag in der Taskleiste behalten sie**, und über Alt+Tab sind sie weiterhin
erreichbar.

Mitgenommen wurden dabei drei Fenster, die an der gemeinsamen Fensterroutine
vorbei entstehen – darunter **CREDITS**.

**Eine Änderung, die du merken wirst:** Weil die Fenster jetzt zum
Hauptfenster gehören, wandern sie mit ihm in die Taskleiste, wenn du es
minimierst – und kommen beim Wiederherstellen zurück.

## v1.8.83 – 22.08.2026

### Zwei neue Knöpfe: AMPR EMU, alte und neue Methode

Zwischen ShadowMountPlus **1.7 alpha6** und **1.7 alpha8** hat sich geändert,
wo das Werkzeug nach den Ersatzbibliotheken sucht. Der Haken: Eine Ablage, die
vorher richtig war, wirkt danach **nicht mehr** – ohne Fehlermeldung. Das Spiel
startet einfach ohne sie.

| | alte Methode | neue Methode |
| --- | --- | --- |
| Wo gesucht wird | `app0/fakelib2`, sonst `app0/fakelib` | `backports/<ID>/fakelib2` → `backports/<ID>/fakelib` → `<Spiel>/fakelib` |
| `fakelib2` im Spielordner | wirkt | **wird ignoriert** |
| global + spieleigen | zwei Schichten | vorher zusammenkopiert in einen Cache |
| Emulator-Dateien | gibt es nicht | aus `/data/shadowmount/emus/` |

**Welchen Knopf du brauchst, musst du nicht wissen.** Beide prüfen beim Start,
welche Fassung auf deiner Konsole läuft, und sagen es dir. Hast du den falschen
erwischt, kommt eine Rückfrage mit Begründung.

### Die Knöpfe erledigen alles selbst

Kein Formular zum Ausfüllen – der Knopf fängt an zu arbeiten. Er sucht die PS5
im Netz, stellt die ShadowMount+-Fassung fest, findet die Spiele (auch die aus
eingehängten Abbildern), bestimmt den Ablageort, nimmt die neueste
`libSceAmpr.sprx` und gleicht die `config.ini` ab. Zum Schluss wird die
abgelegte Datei zurückgelesen und geprüft.

**Die PS5 findet er selbst.** Erst die Adresse aus den Einstellungen, dann die
gespeicherten FTP-Profile, sonst das eigene Netz – rund vier Sekunden. Ein
offener Port genügt dabei nicht: Es muss sich ein Verzeichnis öffnen lassen,
das es nur auf einer Konsole gibt. Wird eine gefunden, die noch nicht
gespeichert ist, fragt er, ob er sie merken soll.

### Gefragt wird nur, wo es etwas zu entscheiden gibt

Und dann nicht mit „Ja/Nein". Unter jeder Antwortmöglichkeit steht ein Satz,
was sie bedeutet, und die empfohlene ist gekennzeichnet. Fünf Fragen können
vorkommen: welche Konsole, ob die Adresse gespeichert werden soll, welches
Spiel, ob `libScePlayGo.sprx` mit dazu soll, und ob abweichende Schlüssel in
der `config.ini` angepasst werden sollen. Ein Abbruch steigt überall sofort
aus, ohne etwas zu verändern.

## v1.8.82 – 22.08.2026

> **Überholt.** In v1.8.85 ist die Funktion wieder eingebaut. Das Folgende bleibt als Verlauf stehen.

### Die Funktion PS4 PKG → ffpfsc ist entfernt

Das Fenster, das aus PS4-PKG-Dateien Abbilder baute, gibt es nicht mehr. Mit
ihm verschwinden das eingebettete Werkzeug **PS4FFPFSC 0.2.8** (12 MB,
77 Dateien), 1 141 Zeilen Programmcode, 65 Texte, der Eintrag in der
Titelleiste und Abschnitt 13.8 des Handbuchs.

**Die EXE schrumpft von 116,3 MB auf 112,1 MB** – 4,2 MB weniger. Nicht die
vollen 12 MB: PyInstaller komprimiert die Datenordner im Bündel.

### Was bleibt

Alles andere. PS5-Abbilder werden weiterhin in allen bisherigen Aufgaben
umgewandelt: Dump-Ordner, `.ffpfsc`, `.exfat`, `.ffpkg`, Sammelkonvertierung,
AIO, AMPR EMU Manager und Validator. Die MkPFS-Packmaschine bleibt ebenfalls –
sie hat mit dem PS4-Werkzeug nichts zu tun.

Wer aus PS4-PKG-Dateien Abbilder bauen will, braucht dafür künftig ein anderes
Werkzeug. Was bei der Arbeit daran herausgekommen ist, bleibt in den Einträgen
zu v1.8.79 bis v1.8.81 stehen – vor allem, dass ein PS4-Titel aus einem Abbild
keine Trophäen registriert und dass Abbilder in die Wurzel des Datenträgers
gehören.

## v1.8.81 – 22.08.2026

### Zurückgenommen: der Knopf NP-BINDUNG

Der Knopf aus v1.8.80 ist wieder ausgebaut. Er hat die Trophäen **nicht**
repariert – das Versprechen war falsch.

Es entstand aus **einem einzigen** Spielstart, der ohne Fehlermeldung
durchlief. Der Lauf war untypisch. Später zeigte derselbe Aufbau den Fehler
wieder, und ein Blick ins Dateisystem der Konsole entschied es endgültig:
Unter `/user/trophy/conf/` legt jeder registrierte PS4-Titel einen Ordner an –
für die Titel aus dem Abbild stand dort nie einer, mit Datei wie ohne.

### Was wirklich dahintersteckt

`0x80551618` kommt aus Sonys Prüfkette, und die verlangt ein **regulär
installiertes Paket**. Ein eingehängtes Abbild ist keines. Am Abbild, an der
Konvertierung und an ShadowMount+ liegt es nicht – es ist so vorgesehen.

An zwei Titeln nachgemessen, mit neun Starts aus dem Abbild und zwei nach
Installation über den Package Installer:

| Lauf | Trophäen registriert |
| --- | --- |
| über den Package Installer installiert | **ja**, sofort beim ersten Start |
| aus dem Abbild, ohne `npbind.dat` | nein |
| aus dem Abbild, mit `npbind.dat` in `appmeta/` | nein |
| aus dem Abbild, zusätzlich mit `param.sfo` | nein |
| aus dem Abbild, `npbind.dat` in `appmeta/…/trophy2/` | nein |

### PS5-Titel sind davon nicht betroffen

Für jeden Titel der Konsole geprüft, ob seine Trophäen registriert sind:
**Sechs PS5-Titel liefen aus Abbildern und hatten alle sechs registriert** –
nur der PS4-Titel nicht. Am Abbildbetrieb liegt es also nicht. PS5-Spiele
gehen über die neuere Trophäenkette, PS4-Spiele über Sonys alte, und nur die
verlangt die Installation.

Auch der Registrierungseintrag von Hand nachgebaut ändert nichts – er lag nach
dem Spielstart unverändert da, das System hatte ihn nicht einmal angesehen.

**Brauchst du die Trophäen, installiere über den Package Installer.** Für
alles andere bleibt der Abbildweg – er spart den Speicherplatz der
Installation.

### Die EXE zeigt wieder ihre richtige Version an

In den Dateieigenschaften der EXE stand **1.8.72.0** – die Nummer war seit
v1.8.72 nicht mehr mitgezogen worden. Im Programm selbst stand immer die
richtige; sichtbar war der Fehler nur im Explorer unter „Eigenschaften".

Jetzt stehen alle vier Stellen, an denen die Version vorkommt, auf demselben
Stand, und vier neue Tests halten sie künftig zusammen.

### Der Kommandozeilenmodus meldet keinen stillen Erfolg mehr

Beim Testen aufgefallen: Ein Aufruf mit `--cli` beendete sich unter Windows
ohne Administratorrechte mit **Exit-Code 0** – ohne irgendetwas getan zu haben.
Das Programm versucht dort, sich mit erhöhten Rechten neu zu starten; der neue
Prozess ist aber abgekoppelt, und weder seine Ausgabe noch sein Exit-Code
kommen beim Aufrufer an. Ein Skript hielt die Aufgabe für erledigt.

Jetzt bricht `--cli` in diesem Fall mit **Exit-Code 3** ab und sagt, was zu tun
ist: Eingabeaufforderung oder PowerShell als Administrator öffnen. Im
GUI-Modus bleibt alles wie gehabt – dort ist der Neustart mit UAC-Dialog genau
richtig.

### Der Hinweis nach dem Bauen bleibt, sagt aber die Wahrheit

Erkennt das Programm einen PS4-Titel, steht im Protokoll weiterhin ein
Hinweis. Neu ist, was darin steht: dass Trophäen im Abbildbetrieb nicht
registrieren, warum das so ist, und dass Nachlegen von Dateien nichts daran
ändert. Im Handbuch ist Abschnitt 13.8 entsprechend neu geschrieben – dazu ein
zweiter Kasten für Spiele, die im Ladebildschirm hängen bleiben, der offen
sagt, dass die Ursache dort ungeklärt ist.

## v1.8.80 – 22.08.2026

> **Überholt.** Der hier beschriebene Knopf ist in v1.8.81 wieder ausgebaut worden – er hat die Trophäen nicht repariert. Das Folgende bleibt als Verlauf stehen.

### Der Knopf NP-BINDUNG

In v1.8.79 stand nur, **warum** die Trophäen scheitern. Jetzt lässt es sich beheben.

Unten links im PS4-Fenster gibt es den Knopf **NP-BINDUNG**. Er holt die `sce_sys/npbind.dat` aus dem fertigen Abbild und legt sie über FTP nach `/system_data/priv/appmeta/<Title-ID>/` – genau dorthin, wo die Konsole sie sucht und wo ShadowMount+ sie nicht ablegt.

**Wann du ihn drückst:** erst, wenn das Spiel auf der PS5 schon erscheint. Der Zielordner entsteht nämlich erst mit der Registrierung. Also: Abbild erstellen, auf den Datenträger legen, warten bis es eingelesen ist – und dann zurück ins Fenster, Spiel markieren, Knopf drücken. Ist der Titel noch nicht registriert, sagt dir das Protokoll genau das.

**Was er nicht tut:** Eine vorhandene Bindung wird nie überschrieben. Hast du das Spiel regulär über den Package Installer installiert, hat dessen Bindung Vorrang. Nach dem Ablegen wird die Datei zurückgelesen und verglichen.

Nachgemessen: Die `npbind.dat` aus unserem Abbild ist **byteweise identisch** mit der, die der Package Installer ablegt – es wird also nichts Erfundenes hingelegt, sondern genau die Datei, die dazugehört.

**Voraussetzung:** Die Adresse deiner PS5 muss in den Einstellungen stehen und die Konsole per FTP erreichbar sein – dieselbe Verbindung, die auch der AMPR EMU Manager nutzt.

## v1.8.79 – 22.08.2026

### PS5-Pakete werden benannt statt verschwiegen

Legst du einen Ordner mit PS5-Paketen ins PS4-Fenster, stand dort bisher nur **„0 Spiel(e) gefunden"** – ohne einen Grund. Jetzt sieht das Programm in die ersten vier Bytes jeder Datei und sagt dir, was los ist:

> In der Quelle liegen 4 Paket(e) für die PS5. Dieses Fenster baut Abbilder aus PS4-Paketen; PS5-Pakete kann das eingebettete Werkzeug nicht öffnen. Sie bleiben unberücksichtigt: …

Das kostet nichts – vier Bytes am Dateianfang, kein Entpacken. `\x7FCNT` ist ein PS4-Paket, `\x7FFIH` ein PS5-Paket. An 31 Paketen nachgemessen (20 PS4, 11 PS5): Das Kennzeichen stimmte ausnahmslos mit der Title-ID im Paket überein.

### Der Ablageort-Hinweis kommt zweimal statt viermal

Er erscheint jetzt **einmal eine Minute nach dem Start** und **einmal bei der Hälfte**. Die erste hängt bewusst an der Uhr und nicht am Fortschritt: Am Anfang steht der Balken je nach Spielgröße unterschiedlich lange bei wenigen Prozent – „eine Minute nach dem Start" ist dagegen bei jedem Spiel dieselbe Stelle. Dauer und Aussehen bleiben: 25 Sekunden, langsam ein- und ausgeblendet, kein Klick nötig.

### Richtigstellung: Eigene Ordner auf dem Stick

In v1.8.77 stand, ein selbst angelegter Ordner wie `/mnt/usb0/ps4ffpsc/` werde „nicht gefunden". Das war zu absolut. Richtig ist: Die **automatische Suche** geht dort nicht hinein – aber mit einem Eintrag in `/data/shadowmount/manual.lst` funktioniert er, das Spiel startet von dort.

Nur ist das nicht neustartfest. Der Eintrag hält einen absoluten Pfad samt Einhängepunkt fest, und hängen mehrere USB-Geräte an der Konsole, kann sich die Nummer beim Neustart drehen – aus `usb0` wird `usb1`, und der Titel ist weg. **Deshalb weiterhin: Abbild direkt in die Wurzel des Datenträgers.** Nicht weil ein Unterordner unmöglich wäre, sondern weil die Anheftung daran zerbricht.

### Neu dokumentiert: warum Trophäen scheitern

> **Überholt.** Die hier genannte Ursache stimmt nicht. Die Trophäen scheitern an Sonys Prüfkette, nicht an der NP-Bindung – siehe v1.8.81.

Startet ein PS4-Spiel aus einem Abbild, meldet die Konsole jedes Mal `Trophy registration failed (0x80551618)`. Der Grund liegt nicht am Abbild: ShadowMount+ sucht die NP-Bindung nur an den PS5-Stellen `sce_sys/trophy2/` und `sce_sys/uds/`. Ein PS4-Spiel legt sie flach unter `sce_sys/npbind.dat` ab – die Datei **ist im Abbild enthalten**, sie wird nur nie abgeholt.

Das Programm sagt das jetzt nach jedem Bau, und im Handbuch steht der ganze Zusammenhang. Denn ohne diese Erklärung sieht es aus wie ein Fehler der Konvertierung – und ist keiner.

## v1.8.78 – 22.08.2026

### Das PS4-Fenster sagt jetzt, für welche Konsole ein Titel ist

In der Liste der gefundenen Spiele steht eine neue Spalte **Konsole**. Sie sagt „PS4“ oder „PS5“, und zwar sofort beim Einlesen – nicht erst, wenn das Abbild fertig gebaut ist.

Das ist mehr als eine Auskunft: Dieses Fenster baut Abbilder aus **PS4**-Paketen. Legst du versehentlich ein PS5-Spiel hinein, wird die Zeile farbig hervorgehoben und im Protokoll steht, dass du dafür die Aufgaben 1 bis 6 nehmen sollst. Bisher hättest du den ganzen Bau abgewartet, um das zu erfahren.

Erkannt wird an der Title-ID: `CUSA` und `PUSA` sind PS4, `PPSA`, `PPSS`, `PPUS` und `PPJP` sind PS5. Sagt die Kennung nichts – etwa bei einem PS3-Titel mit `NPUB` –, steht dort **unklar** statt einer Vermutung.

### Die Nachprüfung des Abbilds hat nie stattgefunden

Nach jedem Bau meldete das Protokoll, das fertige Abbild werde geprüft, und gleich danach: `Das Abbild ließ sich nicht nachprüfen: [Errno 13] Permission denied`. Der Grund war eine vertauschte Übergabe – die Prüfung bekam den Zielordner statt der erzeugten Datei. Sie ist also seit ihrer Einführung nie gelaufen, obwohl sie genau dafür da ist, dir zu sagen, was wirklich im Abbild steht.

Aufgefallen ist das bei einer echten Konvertierung. Jetzt sucht das Programm die gebaute Datei im Zielordner – bevorzugt die zur Title-ID und zum gewählten Format – und prüft sie. Am Testtitel meldet sie sauber **113 Dateien**.

### Die Einblendung geht nicht mehr nach dem Ende auf

Der Hinweis zum Ablageort erschien in seltenen Fällen noch, wenn die Umwandlung schon fertig war – der letzte Sprung des Fortschrittsbalkens auf 100 % löste ihn nachträglich aus. Nach dem Ende kommt keine Einblendung mehr.

## v1.8.77 – 21.08.2026

### Ein dritter Ort, der funktioniert

`/mnt/usb0/etaHEN/games` wurde nachgemessen und tut es: Die Datei versuchsweise dorthin verschoben, binnen 20 Sekunden von ShadowMount+ eingehängt, danach zurückgelegt. Damit sind drei Orte auf dem Stick belegt:

| Ort | gemessen |
| --- | --- |
| `/mnt/usb0/` | binnen 15 Sekunden gefunden |
| `/mnt/usb0/homebrew/` | binnen 20 Sekunden eingehängt |
| `/mnt/usb0/etaHEN/games` | binnen 20 Sekunden eingehängt |

Ein selbst angelegter Ordner wie `/mnt/usb0/ps4ffpsc/` wird weiterhin nicht gefunden, und der interne Speicher bleibt tabu.

### Das PS4-Fenster ist wieder aufgeräumt

Der Ablageort-Kasten und die Hinweiszeile darunter standen dauerhaft im Fenster, obwohl man sie nur einmal lesen muss. Beides ist jetzt ausschließlich in der Einblendung, die während der Umwandlung erscheint – dort erreicht der Hinweis dich im richtigen Moment, nämlich während du auf den Balken wartest.

Das Fenster braucht dadurch **769 statt 959 Pixel** Höhe. Zum Vergleich: In v1.8.74 war es einen einzigen Pixel vom Überlaufen entfernt.

### Die Einblendung bleibt 25 Sekunden

Weil sie jetzt den ganzen Text trägt – Überschrift, die drei Zeilen, die Belege und die Einschränkung des Werkzeugs – wären 15 Sekunden zu knapp zum Lesen. Alles andere bleibt: viermal über den Vorgang verteilt, langsam ein- und ausgeblendet, ohne dass du etwas drücken musst.

## v1.8.76 – 21.08.2026

### Der wichtigste Hinweis kommt jetzt von selbst

Während eine PS4-Konvertierung läuft und du auf den Balken schaust, blendet sich der Hinweis ein, worauf es beim fertigen Abbild ankommt: **Es darf nur vom externen USB-Datenträger starten, nie von der internen SSD** – sonst reißt es beim Start die Konsole mit sich.

Die Einblendung erscheint **viermal** über den ganzen Vorgang verteilt, bleibt **15 Sekunden** stehen und blendet sich langsam ein und wieder aus. Du musst nichts drücken; sie geht von allein.

Verteilt wird nach Fortschritt, nicht nach Uhrzeit: Ein kleines Spiel ist in zwei Minuten fertig, ein großes braucht eine Stunde – so liegt sie in beiden Fällen richtig.

### Richtigstellung: /mnt/usb0/homebrew/ funktioniert doch

In v1.8.74 stand im PS4-Fenster „Unterordner werden nicht durchsucht". Das war zu pauschal und hätte dich von einem Ordner abhalten können, der funktioniert.

Nachgemessen an der Konsole: Ein Abbild in `/mnt/usb0/` wird binnen 15 Sekunden gefunden, eines in `/mnt/usb0/homebrew/` binnen 20 – eines in einem selbst angelegten Ordner nie. ShadowMount+ durchsucht nicht „keine Unterordner", sondern **nur die Pfade seiner eingebauten Liste**. `homebrew` steht darauf, ein eigener Ordner nicht.

### Der Kasten sagt es jetzt in drei Zeilen

Vorher brauchte er sieben und drückte das Fenster an den Rand des Bildschirms. Jetzt steht dort das Nötige, die Einzelheiten stehen im Tooltip:

    NUR VOM USB-DATENTRÄGER STARTEN
    ✓  Auf den USB-Datenträger: /mnt/usb0/ oder /mnt/usb0/homebrew/
    ✗  Nie auf die interne SSD – /data/homebrew und /data/etaHEN/games geben einen Kernel Panic
    !  Eigene Ordner wie /mnt/usb0/ps4ffpsc/ werden nie gefunden

Das Fenster braucht dadurch 959 statt 1012 Pixel Höhe – vorher war es einen Pixel vom Überlaufen entfernt.

## v1.8.75 – 21.08.2026

### Am Programm ändert sich nichts

Diese Ausgabe fasst ausschließlich die Testreihe an. Wer v1.8.74 benutzt, verpasst keine Funktion und keine Fehlerbehebung – die Bauten verhalten sich identisch. Sie ist trotzdem eigenständig, weil das mitgelieferte Prüfsummen-Verzeichnis jetzt den kompletten Testbestand mitführt.

### Der Testbestand liegt jetzt offen

Bisher blieben die Testdateien lokal; nur sieben von 58 lagen im Repository, und das eher aus Versehen. Wer nachvollziehen wollte, womit eine Aussage in diesem Changelog belegt ist, fand die Prüfungen nicht. Jetzt sind alle 58 dabei – zusammen rund 860 KB Text.

### Drei Ursachen für unzuverlässige Testläufe behoben

Ein Test schlug in einem Gesamtlauf fehl und lief in vier weiteren durch. Dahinter steckten drei voneinander unabhängige Dinge, keines davon eine Eigenheit, mit der man leben muss:

**Eine zerstörte Fensterwurzel.** Eine Prüfung „ist überhaupt eine Anzeige da?" legte beim Start ein Fenster an und zerstörte es sofort wieder. Danach lässt sich die Tk-Grafikschicht unter Windows nur noch unzuverlässig neu hochfahren – ein späteres Fenster scheitert dann mit einer Meldung über eine nicht lesbare `init.tcl`. Welcher Test es trifft, war Zufall.

**Ein fest erwarteter deutscher Text.** Ein Test verlangte wörtlich „BENUTZERHANDBUCH". Das Programm übernimmt beim Start aber die zuletzt gemerkte Sprache – wer es auf Englisch verlassen hatte, bekam einen roten Test, der mit der geprüften Sache nichts zu tun hatte.

**Ein zurückgezogenes Fenster und dein Hintergrundbild.** Drei weitere Tests übersprangen sich selbst, wenn gerade keine Beschriftung sichtbar war oder kein Hintergrundbild geladen. Beides hing an der Reihenfolge der Testdateien und an deinen Einstellungen, nicht am Prüfgegenstand.

Der Gesamtlauf liefert jetzt dreimal hintereinander dasselbe Ergebnis: 1155 Prüfungen grün, drei übersprungen – und diese drei mit Absicht (zwei Integrationstests, die man eigens einschalten muss, und einer, der nur auf Dateisystemen mit Groß- und Kleinschreibung gilt).

## v1.8.74 – 21.08.2026

### Keine Verbindungen mehr ohne dein Zutun

Fehlten in einem Backup Titel, Publisher oder Kategorie, hat das Programm sie bisher **ungefragt** nachgeschlagen – bei store.playstation.com, prosperopatches.com bzw. orbispatches.com, und über einen Umweg auch bei duckduckgo.com. Dabei ging die Title-ID des Spiels nach draußen, beim Umweg sogar der ausgeschriebene Titel. Unter Windows fällt das nicht auf, weil dort nichts nachfragt; auf einem Mac mit Firewall meldet sich jede dieser Verbindungen.

Das passiert jetzt nicht mehr von allein. Fehlt etwas, erscheint in der Spiel-Info ein Knopf **„Fehlende Angaben online nachschlagen“**. Erst der Klick baut eine Verbindung auf, und danach ist wieder zu. Fehlt nichts, erscheint der Knopf gar nicht.

Wer es lieber automatisch hätte, findet in den Einstellungen unter **METADATEN AUS DEM NETZ** ein Kästchen dafür. Ab Werk ist es leer. Darunter stehen die gefragten Dienste beim Namen.

Einmal geholte Angaben liegen weiterhin 30 Tage lokal und kosten keine zweite Verbindung. Unverändert bleiben: die Aktualisierungsprüfung, die Download-Verwaltung, die Verbindungen zu deiner PS5 und der Nachschlag bei defekter `param.json` – die laufen alle erst auf Knopfdruck, teils mit eigener Rückfrage.

### Das PS4-Fenster sagt jetzt, wohin das Abbild gehört

Ein umrandeter Kasten über „ABBILD ERSTELLEN“ mit dem, was an der Konsole gemessen wurde:

- **Direkt nach `/mnt/usb0/`** – Unterordner werden nicht durchsucht. Ein Abbild in `/mnt/usb0/ps4ffpsc/` wird nie gefunden.
- **Nicht nach `/data/homebrew` oder `/data/etaHEN/games`** – von dort gestartet gibt es einen Kernel Panic, die PS5 schaltet ab.
- **Nach so einem Absturz** bleibt ein leerer Eintrag zurück; erst die Kachel auf der PS5 löschen, sonst wird das Abbild auch am richtigen Ort nicht mehr gefunden.

Der bisherige Hinweistext desselben Fensters empfahl ausgerechnet den Unterordner, in dem nichts gefunden wird. Das ist korrigiert.

### Bei schmalem Fenster passt die obere Zeile wieder

In v1.8.73 ragte sie bei der kleinsten Fenstergröße um einen Pixel über die Karte hinaus – die Bildlaufleiste nimmt 15 Pixel, die in der Rechnung fehlten. Die Mindestbreite steht deshalb jetzt auf 1245 statt 1230 Pixeln.

## v1.8.73 – 21.08.2026

### Das Bedienfeld unter ZIELFORMAT ist aufgeräumt

Der Bereich mit Zielformat, Kompression und den Einbau-Optionen sah unordentlich aus, ohne dass man sagen konnte warum. Nachgemessen waren es vier Dinge:

**Nichts stand auf einer Linie.** Die fünf Elemente der Zeile „BEIM ERSTELLEN EINBAUEN“ waren über sechs Pixel verteilt – das AMPR-Kästchen vier Pixel tiefer als seine Klappliste daneben. Jetzt sitzen sie exakt auf einer Höhe, und zwar auch dann noch, wenn du die Sprache oder das Design wechselst oder mit einer anderen Bildschirmskalierung arbeitest.

**Eine Überschrift für drei Felder.** Über Kompression, Worker-Anzahl und Prüfstufe stand eine einzige lange Zeile: „KOMPRESSION (PFS) / WORKER-THREADS / PRÜFUNG“. Welches Wort zu welchem Kasten gehört, war nicht zu erkennen. Jetzt trägt jedes Feld seine eigene Beschriftung direkt über sich.

**Ungleiche Abstände.** In derselben Zeile waren es 5, 8, 15 und wieder 5 Pixel. Jetzt gilt überall dieselbe Regel: **eng** heißt „gehört zusammen“ (ein Kästchen und die Klappliste, die nur dazu gehört), **weit** heißt „ist eine eigene Einstellung“.

**Der Hinweistext klebte** mit einem einzigen Pixel Abstand an den Kästchen darüber. Jetzt hat er Luft.

### Bei breitem Fenster rückt die Einbau-Zeile nach oben

Rechts neben „PRÜFUNG“ blieb bisher viel Fläche leer, während sich AMPR EMU, PlayGo und BACKPORT eine Zeile weiter unten drängten. Ist das Fenster breit genug – ab etwa 1780 Pixeln –, stehen sie jetzt oben in derselben Zeile. Die Karte wird dadurch **66 Pixel niedriger**, und unten bleibt mehr Platz für das Protokoll.

Wird das Fenster schmaler, rutscht die Zeile von allein wieder an ihren alten Platz. Das ist keine Kosmetik: Ohne diesen Rückfall stünde BACKPORT bei schmalem Fenster außerhalb der Karte – sichtbar wäre es nicht, anklickbar auch nicht.

An dem, was das Programm mit deinen Dateien macht, ändert sich nichts.

## v1.8.72 – 21.08.2026

### .ffpkg läuft jetzt auch unter macOS und Linux

Bisher stand im Programm, das Erzeugen und Lesen einer `.ffpkg` gehe nur unter Windows. Das stimmte so nicht: Das dafür verwendete UFS2Tool läuft auf allen drei Systemen – es lag bei uns nur der Windows-Bau bei. Jetzt liegt für jedes System einer bei.

Einzig das **Einhängen einer .ffpkg als Laufwerk** bleibt Windows vorbehalten, weil es den Dokan-Treiber braucht. Unter macOS und Linux wird stattdessen direkt entpackt – das Ergebnis ist dasselbe.

### Kein installiertes .NET mehr nötig

Der bisher mitgelieferte Windows-Bau setzte stillschweigend voraus, dass auf deinem Rechner **.NET 8** installiert ist. Fehlte es, schlug jeder `.ffpkg`-Vorgang fehl, ohne dass irgendwo stand warum. Die neuen Bauten bringen alles mit, was sie brauchen.

Das Programm wächst dadurch um rund 11 MB.

### Der Diagnosebericht führt UFS2Tool als mitgeliefert

Mit Fassung, Plattform und Quelle – und die Aktualisierungsprüfung fragt es damit mit ab. Aus der Liste der Werkzeuge, die du selbst installieren musst, ist es verschwunden.

## v1.8.71 – 21.08.2026

### Bei kurzen Fenstern fällt nichts mehr aus dem Bild

Der Inhalt rechts braucht zusammen rund 1356 Pixel Höhe. Die Protokollfläche gibt nach und fängt das normalerweise auf – alles andere ist starr. War das Fenster kürzer als etwa 880 Pixel, stand der Rest einfach unter dem Fensterrand: Bei 768 Pixeln fehlten **STARTEN und ABBRECHEN**, nicht verkleinert, sondern außerhalb und nicht anklickbar. Auf einem 1366×768-Bildschirm traf das jeden.

Der Inhalt lässt sich jetzt rollen – mit Mausrad oder Bildlaufleiste. Reicht der Platz, ändert sich nichts: Die Leiste bleibt ausgeblendet und alles sitzt wie bisher.

### Der Diagnosebericht nennt die mitgelieferten Werkzeuge

Ein neuer Abschnitt listet Fassung und Herkunft von allem, was das Programm mitbringt – MkPFS, das PS4-Werkzeug, die AMPR-EMU-Bibliotheken, die Backport-Fakelibs, die Nutzlasten – dazu die gefundenen Fremdwerkzeuge und die Python-Bibliotheken. Das steht in jedem Bericht und braucht kein Internet.

### Neuer Knopf: Aktualisierungen prüfen

Im Diagnosefenster fragt ein Knopf die Quellen ab und schreibt unter den Bericht, wo es etwas Neueres gibt. Das läuft nur auf Knopfdruck – ein Fehlerbericht soll nicht an einer Internetverbindung hängen.

Mitgeprüft wird auch **AMPR EMU** – das Projekt veröffentlicht seine Fassungen auf GitHub.

Nicht alles hat eine abfragbare Quelle: FileZilla, OSFMount, die Fakelibs und die Nutzlasten veröffentlichen keine Fassungsliste. Dort steht, was vorliegt, und wo es herkommt.

## v1.8.70 – 21.08.2026

### Die Werkzeugleiste passt sich an, statt Knöpfe zu quetschen

Die dreizehn Knöpfe oben brauchen zusammen rund 1515 Pixel. War weniger da, hat sie das Programm nicht weggelassen, sondern zusammengedrückt – bei einem 1440 Pixel breiten Fenster war „BENUTZERHANDBUCH" noch 100 statt 189 Pixel breit, bei 1366 nur noch **26**. Lesen oder treffen konnte man ihn dann nicht mehr.

Reicht der Platz nicht, wandern einzelne Knöpfe jetzt ins Sammelmenü **WEITERE TOOLS**, wo sie unter einem Trennstrich stehen. Zieht man das Fenster wieder breiter, kommen sie an ihren Platz zurück. BEENDEN, DESIGN, EINSTELLUNGEN, WEITERE TOOLS und die Sprachumschaltung bleiben immer stehen.

### Die Statuszeile wird nicht mehr abgeschnitten

Die Zeile unten rechts nennt, was die gewählte Aufgabe tut. Sie brauchte 860 Pixel; bei schmalem Fenster standen 627 zur Verfügung, der Rest fehlte ohne jeden Hinweis. Sie bricht jetzt um.

### Kein Hintergrundbild wird mehr hochgerechnet

Eines der zwanzig Querformatbilder (`ray-burst`) war mit 1424 × 752 zu klein und wurde auf einem 1920er Bildschirm um 35 % hochgerechnet – es wirkte dadurch weich. Alle zwanzig Seitenleistenbilder waren 320 × 1000 und wurden um 54 % hochgerechnet.

Es liegen jetzt größere Fassungen bei: ein neues `ray-burst` in voller Größe und Seitenleistenbilder in 640 Pixeln Breite. Die übrigen neunzehn Querformatbilder sind unverändert.

### Das Fenster lässt sich nicht mehr schmaler als 1230 Pixel ziehen

Vorher 1200. Darunter passte die Überschrift „KOMPRESSION (PFS) / WORKER-THREADS / PRÜFUNG" nicht mehr in ihre Spalte.

## v1.8.69 – 20.08.2026

### Das Hintergrundbild sitzt jetzt vom ersten Moment an

Beim Öffnen des Fensters wurde das Hintergrundbild bisher **gar nicht auf die Fenstergröße gerechnet** – es blieb in der Größe der Bilddatei stehen, während Inhaltsfläche und Seitenleiste ihre Bilder längst angepasst hatten. Sichtbar wurde das als Bruch zwischen den Flächen, der erst verschwand, wenn man das Fenster einmal anfasste. Das Bild wird jetzt beim Start einmal nachgezogen.

Dasselbe beim **Wechsel des Designs**: Dabei meldet die Oberfläche für einen Augenblick eine Zwischengröße, und die dafür berechnete Fassung überschrieb kurz darauf die richtige. Auch das ist behoben – nach einem Designwechsel stimmen alle vier Flächen sofort.

### AMPR EMU und BACKPORT stehen jetzt in einer eigenen Zeile

Seit v1.8.68 standen acht Bedienelemente in einer Reihe – Kompression, Worker-Threads, Prüfstufe und die beiden Integrationen mit ihren Auswahllisten. Die Reihe braucht 1145 Pixel Breite, und so breit ist die Pfad-Karte nur bei einem Fenster ab rund 1725 Pixeln. Darunter standen die hinteren Bedienelemente außerhalb der Karte: nicht zu sehen und nicht anzuklicken. Bei 1366 Pixeln fehlten 352 Pixel.

**AMPR EMU und BACKPORT haben jetzt eine eigene Zeile** darunter, mit der Überschrift „BEIM ERSTELLEN EINBAUEN". Alles passt damit auch in schmale Fenster.

Zwei Folgen davon:

- Das Fenster lässt sich nicht mehr schmaler als 1200 Pixel ziehen (vorher 1100). Bei 1100 fiel schon die Prüfstufen-Liste aus der Karte heraus.
- Die Pfad-Karte ist 66 Pixel höher. Bei einem Fenster unter rund 860 Pixeln Höhe steht die Knopfleiste unten hinaus.

### Die Einstellungen nennen die Maße, die dein Bildschirm braucht

Bei der Bildauswahl stand bisher eine feste Zahl. Die stimmt aber nur für einen Bildschirm: Wie breit die Seitenleiste wirklich ist, hängt an deiner Anzeigeskalierung – bei 125 % sind es rund 500 statt der angegebenen 320 Pixel. Der Hinweis rechnet die nötige Größe jetzt für deinen Bildschirm aus.

Ein zu kleines Bild wird weiterhin angenommen, es wirkt dann nur weich gezogen. Verzerrt wird nie: Überstand wird mittig beschnitten.

### Der Diagnosebericht prüft die Darstellung mit

Ganz oben steht jetzt eine Urteilszeile, dazu kommen zwei neue Abschnitte. Geprüft werden zusammengedrückte und abgeschnittene Bedienelemente, zu enge Beschriftungen, hochgerechnete oder stehengebliebene Hintergrundbilder, die Anzeigeskalierung samt Schriftgröße sowie Arbeitsspeicher, angesammelte Bilder und Zeitgeber und die Reaktionszeit des Fensters. Steht dort „keine Auffälligkeit", ist die Oberfläche in Ordnung – sonst nennt jede Zeile das betroffene Element und die gemessenen Zahlen.

## v1.8.68 – 20.08.2026

### AMPR EMU und BACKPORT lassen sich beim Erstellen mit einbauen

In der Zeile mit Kompression und Worker-Threads stehen zwei neue Kästchen – dort, wo bisher nur „PRÜFUNG NACH DEM PACKEN" stand. Was du dort ankreuzt, fließt beim Erstellen gleich mit ins Backup:

- **AMPR EMU** legt die gewählte `libSceAmpr.sprx` in den fakelib-Ordner und baut danach `ampr_emu.index` neu. Die Version wählst du daneben aus – zwanzig stehen zur Verfügung, von 0.2.6 bis 0.3.5.1, jeweils mit und ohne Protokollausgabe.
- **PlayGo** ist ein eigenes Häkchen daneben. Wie im AMPR-Manager ist es nicht vorausgewählt: `libScePlayGo.sprx` stammt aus einem anderen Projekt und wird nur gebraucht, wenn ein Titel Inhalte als fehlend behandelt.
- **BACKPORT** setzt die SDK-Angaben aller Programmdateien auf die gewählte Firmware herab und legt die passenden Ersatzbibliotheken dazu. Angehoben wird nie – Dateien, die schon unter der Zielversion liegen, bleiben unberührt.

Beide Kästchen lassen sich zusammen ankreuzen. Dann läuft erst der Backport und danach der AMPR EMU – in dieser Reihenfolge, weil beide in denselben fakelib-Ordner schreiben.

**Das wirkt auf jedes Zielformat**: .ffpfsc, .ffpfs, .exFAT, .ffpkg und den Dump-Ordner. Egal, welchen Weg du gehst – am Ende entsteht jedes Backup aus einem Dump-Ordner, und genau dort wird eingebaut.

**Wenn deine Quelle ein Dump-Ordner ist** (Aufgabe 1), fragt das Programm vorher, ob es eine Arbeitskopie anlegen soll. Sagst du ja, bleibt dein Original unberührt – das kostet einmal denselben Platz. Sagst du nein, wird direkt in deinem Ordner gearbeitet; ersetzte Dateien bleiben dabei als `.orig` liegen. Kommt die Quelle aus einem Container, entfällt die Frage: Dort wird ohnehin in einen Arbeitsordner ausgepackt.

### Repariert

- **Die Liste der AMPR-Versionen zeigte die falsche als neueste.** „0.3.5" stand vor „0.3.5.1", und damit war beim Öffnen die ältere vorausgewählt. Das betraf auch den AMPR-EMU-Manager (Aufgabe 7).
- **PlayGo wurde nie gefunden.** Gesucht wurde nach derselben Versionsnummer wie beim AMPR-Modul – die es dort nie gibt, weil `libScePlayGo.sprx` aus einem eigenen Projekt stammt und getrennt zählt. Jetzt entscheidet die Variante: ohne Protokollausgabe bekommt „nolog", mit bekommt „log".

## v1.8.67 – 20.08.2026

### Jede Bauart einer .ffpfsc wird vollständig entpackt

Eine `.ffpfsc` kann auf mehrere Arten gebaut sein, und man sieht es der Datei von außen nicht an. Bisher packte das Programm höchstens **eine** Ebene tief aus. Steckte eine Ebene mehr darin, landete eine einzelne `.exfat`-Datei im Dump-Ordner – und gemeldet wurde trotzdem Erfolg. Das Backup war unbrauchbar, ohne dass etwas darauf hindeutete.

- **Aufgabe 2 und Aufgabe 4 packen jetzt Ebene für Ebene aus, bis die Spieldateien erscheinen.** Woran erkannt wird, was in der nächsten Ebene steckt: an der Kennung des Abbilds, nicht an seinem Namen oder seiner Endung. Damit sind alle vier Bauarten abgedeckt – auch die von `mkpfs pack folder` ohne `--raw`, bei der ein exFAT-Abbild zwischen Container und Spieldateien liegt.
- **Zum Schluss wird nachgezählt.** Dateien und Bytes werden gegen die Werte gehalten, die im Abbild stehen. Fehlt etwas, bricht die Aufgabe mit dem genauen Fehlbetrag ab, statt einen halben Ordner als fertig zu melden.
- **Gleichnamige Ordner werden beim Verschieben zusammengeführt** statt ineinandergelegt, und ein misslungenes Verschieben lässt die Aufgabe fehlschlagen. Vorher wurde es nur ins Protokoll geschrieben – und der Ordner, in dem die Dateien noch lagen, unmittelbar danach gelöscht.
- **Der Platzbedarf halbiert sich:** Jedes ausgepackte Abbild wird gelöscht, sobald seine Ebene fertig ist.
- **Aufgabe 7 (AMPR EMU Manager) ging denselben Weg** und zeigte bei so einem Container eine einzelne `.exfat` statt des Dump-Inhalts an. Auch sie packt jetzt vollständig aus.

### Neben QUELLE steht, wie der Container gebaut ist

Sobald eine `.ffpfsc` oder `.ffpfs` als Quelle anliegt, steht rechts daneben, was darin steckt – etwa "exFAT-Innenabbild (mkpfs pack folder/pack file)" oder "PFS-Innenabbild (Aufbau dieses Programms)". Ist eine Ebene zu viel darin, erscheint das in Orange; ein Tooltip erklärt, was das bedeutet und wie man es richtig baut. Geprüft wird im Hintergrund, gelesen werden dabei nur Kopf und Verzeichnisse, nie die Nutzdaten.

### .ffpfsc und .ffpfs lassen sich ineinander umwandeln

Beide Richtungen waren gesperrt, mit dem Hinweis "lässt sich nicht nachträglich entpacken". Das stimmte einmal, seit dem vollständigen Auspacken aber nicht mehr: Der Weg ist derselbe wie zu `.ffpkg` – erst in den Dump-Ordner, dann neu bauen. Aufgabe 2 bietet die beiden Formate jetzt an.

### Neu: PS4 PKG zu ffpfsc

Unter **WEITERE TOOLS** gibt es einen neuen Eintrag. Er führt PS4-PKG – Basisspiel, Patches und wahlweise DLC – oder ein bereits entpacktes PS4-Spiel zu einem ShadowMountPlus-Abbild zusammen, wahlweise als `.ffpfsc` oder als unkomprimiertes `.exfat`. Die Arbeit macht das eingebettete PS4 FFPFSC 0.2.8; die Oberfläche ist die dieses Programms, auf Deutsch und Englisch, mit Fortschritt, Protokoll und Abbruch.

Drei Fehler des Werkzeugs sind dabei aufgefallen und behoben:

- **Es verlangte einen Compiler und CMake**, obwohl der fertige PKG-Entpacker daneben liegt – und meldete deshalb immer "nicht bereit".
- **Ein Absturz des Entpackers galt als "PKG nicht unterstützt".** Beim Prüfen einer PKG mit Prüfsumme bricht er ab; der Rückgabewert wurde nicht angesehen, und heraus kam ein Fehler in der Datei statt einer im Werkzeug. Jetzt wird ohne Prüfsummenlauf wiederholt und diese selbst nachgerechnet.
- **Zu lange Arbeitspfade ließen das Entpacken scheitern** ("Failed to write extracted PKG entry"). Wird der Arbeitsordner zu tief, weicht das Programm auf einen kurzen Pfad aus und schreibt es ins Protokoll. Das fertige Abbild landet trotzdem im gewählten Zielordner.

Was die Vorlage als bekannte Einschränkung nennt, bleibt bestehen: Manche Spiele scheitern auf der Konsole an der Trophäenregistrierung (`errcode=0x80551618`), und die DLC-Einbettung ist ausdrücklich experimentell – sie ist deshalb standardmäßig aus und fragt vor dem Start nach.

## v1.8.66 – 20.08.2026

### Die Mac-Fassung sieht aus wie die Windows-Fassung

- **Die Schrift ist auf dem Mac so groß wie unter Windows.** Bisher stand die gesamte Oberfläche dort bei rund 60 % der gewohnten Größe – Titelleiste, Aufgabenknöpfe, Beschriftungen auf der Karte, Eingabefelder, Protokollfläche. Neun Punkt ergeben jetzt fünfzehn Bildpunkte statt neun, zwölf Punkt zwanzig statt zwölf.
- **Die Knöpfe tragen wieder ihre eigene Farbe.** Die Reihe oben von BENUTZERHANDBUCH bis BEENDEN erschien auf dem Mac als Reihe heller Kästen, und die beiden Knöpfe unten links in der Seitenleiste waren gar nicht mehr zu entziffern: helle Schrift auf hellem Grund. Beides ist behoben.

### Repariert

- **„FileZilla gestartet" blieb unten rechts stehen, bis etwas anderes die Zeile überschrieb** – auch dann noch, wenn FileZilla längst wieder geschlossen war. Die Meldung verschwindet jetzt von selbst: mit dem Programm, sobald es sich beenden lässt, sonst nach zehn Sekunden.

## v1.8.65 – 20.08.2026

### Repariert

- **Wer das Bibliotheksfenster schließt, während es noch sucht, löste im Hintergrund einen Absturz aus.** Zu sehen war davon nichts – das Programm lief weiter –, aber im Fehlerbericht stand ein Absturz, der keiner war. Dasselbe galt für den Protokollempfänger des JS-Loaders.

Beide melden ihr Ergebnis jetzt nur noch dann ins Fenster zurück, wenn es das Fenster überhaupt noch gibt. Fünf neue Prüfungen sichern das ab, eine davon aus einem echten Arbeitsfaden heraus – im Hauptfaden tritt der Fehler gar nicht auf.

## v1.8.64 – 20.08.2026

### Repariert

- **Das Kästchen „Rechner nach erfolgreichem Abschluss herunterfahren" wurde beim Wechsel des Farbschemas wieder grau.** Beim Start trug es die helle Schrift aus v1.8.63, nach dem ersten Wechsel von Dunkel auf Hell oder Mittel nicht mehr. Zwei Stellen im Programm setzten dieselbe Farbe, die zweite überschrieb die erste.

Zwei neue Prüfungen sichern das ab: Eine schaltet durch alle drei Farbschemata und wieder zurück und misst nach jedem Schritt die Schriftfarbe aller zehn Beschriftungen; die zweite verbietet die überschreibende Zeile ausdrücklich.

## v1.8.63 – 20.08.2026

### Lesbarkeit auf der Karte

- **Alle Texte auf der Karte sind jetzt hell geschrieben** – QUELLE, ZIELFORMAT, die Zeilenüberschrift, der Formathinweis, ZIELORDNER, TEMP-ORDNER und das Kästchen zum Herunterfahren. Bisher waren sie gedämpft grau; auf einer einfarbigen Fläche wirkt das ruhig, auf dem Hintergrundbild verschwanden sie dort, wo das Motiv hell wird.
- **Die Statuszeile und die Telemetriezeile darunter ebenso** – sie liegen auf demselben Bild und hatten dasselbe Problem.
- **Die Karte lässt 10 Prozentpunkte weniger vom Hintergrundbild durch** (40 statt 50 %). Das Motiv bleibt deutlich sichtbar, liegt der Schrift aber nicht mehr im Weg.

### Repariert

- **Beim Wechsel des Farbschemas wären zwei Aufhellungen wieder verschwunden.** „PRÜFUNG NACH DEM PACKEN" und das Kästchen zum Herunterfahren fehlten in der Tabelle, aus der die Schriftfarben nach einem Design-Wechsel nachgezogen werden.

## v1.8.62 – 19.08.2026

### Anzeige

- **„PRÜFUNG NACH DEM PACKEN" war schwer zu lesen.** Die Beschriftung sitzt rechts neben der Klappliste und damit über der hellsten Stelle der üblichen Hintergrundbilder. Sie ist jetzt hell geschrieben statt gedämpft wie die Beschriftungen daneben, die über dunklen Bereichen liegen.
- **Das Fenster ps5_autoloader ging viel zu breit auf** – gemessen 1651 statt der eingestellten 980 Pixel, weil die sieben Knöpfe nebeneinander so viel Platz verlangen. Auf einem kleineren Bildschirm wären die hinteren wieder abgeschnitten gewesen. Jetzt zwei Knopfreihen.
- **Dem Fenster ps5_autoloader fehlte die Überschrift**, die jedes andere Werkzeugfenster innen trägt. Es fing mitten im Hinweistext an.

## v1.8.61 – 19.08.2026

### Download-Fenster

- **Der Rechtsklick in einem Eingabefeld tat nichts.** Belegt war er nur auf dem Hauptfenster (Vollbild, Verkleinern, Beenden); Nebenfenster sind eigene Toplevels und erben das nicht. Ausgerechnet im Feld für Download-Adressen war er der naheliegende Weg – und der einzige, der nicht funktionierte. Jedes Textfeld im ganzen Programm hat jetzt „Ausschneiden / Kopieren / Einfügen / Alles markieren", auf dem Mac auch über Strg+Klick.
- **Mehrere Adressen auf einmal.** Sie wurden schon vorher alle erkannt, aber jede unbrauchbare Zeile öffnete ein eigenes Hinweisfenster – bei einem aus einer Seite kopierten Block mehrere hintereinander, hinter denen die Liste verschwand. Jetzt eine Zeile im Protokoll: wie viele übernommen, wie viele schon dastanden.
- **Zwischenablage überwachen.** Ist der Haken gesetzt, genügt im Browser der Rechtsklick auf den Download-Link und „Linkadresse kopieren" – die Adresse landet von selbst in der Liste und wird geladen. Die Überwachung läuft **auch bei geschlossenem Download-Fenster** und schon ab dem Programmstart; wird eine Adresse gefunden, öffnet sich das Fenster von selbst. Den Haken gibt es an zwei Stellen – im Download-Fenster und in den Einstellungen –, beide schalten dasselbe. Die Einstellung bleibt erhalten.
- **Dieselbe Adresse zweimal ergibt keinen zweiten Eintrag mehr.** Bisher blockierte nur, was gerade wartete oder lief; fertige und schon vorhandene Dateien wurden erneut aufgenommen. Fehlgeschlagene und abgebrochene bleiben ausgenommen – die soll man erneut anstoßen können.
- **Strg+Eingabe** schließt das Einfügefenster ab. Die bloße Eingabetaste kann es nicht sein: In einem mehrzeiligen Feld gehört sie zum Zeilenumbruch, und mehrere Zeilen sind hier der Normalfall.

### Backport – Deckung prüfen

- **Neu: „Deckung prüfen".** Bisher hieß „backportiert" nur, dass die Ersatzbibliotheken im Ordner liegen. Ob eine davon überhaupt liefert, was das Spiel von ihr verlangt, sah niemand nach – auf der Konsole fällt es erst beim Start auf, und dann ohne brauchbare Meldung. Das Programm liest jetzt die Importe des Spiels und die Exporte der Ersatzbibliotheken und schreibt ins Protokoll, welche Funktionen fehlen. Bibliotheken, die von der Konsole kommen, werden getrennt aufgeführt und nicht als Befund gemeldet.

### Neu: ps5_autoloader

- **Ein Fenster für die Startreihenfolge der Konsole** (WEITERE TOOLS → ps5_autoloader). Es liest und schreibt `/data/ps5_autoloader` über FTP: `autoload.txt` bearbeiten, Payloads hochladen und löschen, den ganzen Ordner als Schnappschuss sichern und zurückspielen.
- Beim Schreiben wird gewarnt, wenn die `autoload.txt` Dateien nennt, die gar nicht im Ordner liegen – die Konsole überspringt solche Zeilen stillschweigend.
- Nach dem Hochladen wird nachgesehen, ob die Datei das Ausführungsrecht trägt. Ohne das startet die Konsole sie nicht und sagt nichts dazu.

## v1.8.60 – 19.08.2026

### Die Knöpfe sind wieder erreichbar

- **In elf von vierzehn Werkzeugfenstern lag die unterste Knopfreihe außerhalb des Fensters.** Man musste es erst größer ziehen, um an „Schließen“ oder „Umbenennen“ zu kommen. Betroffen waren unter anderem der AMPR-Index-Builder (es fehlten 265 Pixel Höhe), die Bibliothek, der PKG-Merger, der Diagnosebericht, das KLOG-Fenster und „Dump umbenennen“.
- **Jedes Fenster richtet sich jetzt nach seinem Inhalt.** Die Größe wird beim Öffnen angepasst, der Bildschirm ist die Grenze. Wer ein Fenster von Hand vergrößert, behält das wie bisher.

### Anzeige

- **Die Protokollfläche lässt 30 % des Hintergrundbildes durchscheinen.** Bisher war sie fast deckend.
- **Die Knopfleiste unter der Karte ebenfalls.** Die Leiste mit „Starten“, „Abbrechen“ und der Größenanzeige zeigte das Hintergrundbild unverändert; neben der Karte darüber wirkte das Motiv dadurch wie gespiegelt. Auch dort trägt jetzt die Flächenfarbe, das Bild scheint zu 30 % durch.
- Eine Meldung beim Umbenennen eines Dump-Ordners hatte ein falsches schließendes Anführungszeichen.
- **Das Hintergrundbild sprang an der Kartenkante.** Die Karte zeichnete ihren Untergrund aus einem gestreckten Bild, während die Fläche darunter seit v1.8.55 formatfüllend beschnitten wird – dadurch tauchte das Motiv versetzt ein zweites Mal auf. Beide benutzen jetzt dieselbe Geometrie.
- **Das dritte Feld in der Bedienzeile hat jetzt eine Beschriftung.** Bisher stand dort nur „Schnell“, ohne dass erkennbar war, worum es geht. Rechts daneben steht jetzt „PRÜFUNG NACH DEM PACKEN“, und die Zeilenüberschrift nennt alle drei Felder.
- **Das Zahlenfeld für die Worker-Threads ist so hoch wie die Klapplisten daneben.** Es saß sichtbar tiefer und wirkte wie hineingerutscht.

### Neue AMPR-EMU-Fassungen

- **0.3.1, 0.3.4 und 0.3.5 liegen bei** und stehen im AMPR EMU Manager (Aufgabe 7) ganz oben zur Auswahl. Am Programm war dafür nichts zu ändern – der Versionsspeicher wird eingelesen, nicht aufgezählt.

---

## v1.8.59 – 19.08.2026

### Erstinstallation auf dem Mac

- **Im Abbild liegt jetzt „Erste Installation.command“.** Ein Doppelklick legt das Programm in den Programme-Ordner und entfernt die Markierung „aus dem Internet geladen“. Danach startet es ohne die Warnung von macOS. Nötig ist das **einmal pro heruntergeladener Fassung**, nicht bei jedem Start.
- Dazu eine Verknüpfung auf den Programme-Ordner für alle, die lieber ziehen.
- **Das Programm merkt jetzt, wenn macOS es aus einem Schattenordner startet.** Das passiert, solange die Markierung noch dran ist – Einstellungen und Protokolle gehen dann beim Beenden verloren. Statt merkwürdigem Verhalten gibt es einen Hinweis mit der Lösung.

### Schrift auf dem Mac

- **Deutlich größer.** Die bisherige Vergrößerung war zu vorsichtig geschätzt; am Diagnosebericht nachgerechnet ergibt sich dieselbe Zeichenhöhe wie unter Windows. Wer es anders möchte, ändert weiterhin `macos_font_scaling` in der Einstellungsdatei.
- Der Diagnosebericht nennt zusätzlich, in welcher Größe die Hintergrundbilder tatsächlich gezeichnet wurden – bisher stand dort nur, welche Bilddatei geladen ist.

---

## v1.8.58 – 19.08.2026

### Fehler verschwinden nicht mehr

- **Ein Fehler in der Oberfläche war bisher unsichtbar.** Das Programm läuft ohne Konsolenfenster; Tkinter schreibt Fehler aus Knöpfen und Tastenbindungen aber genau dorthin. Es gab keinen Protokolleintrag und keine Meldung – der Knopf tat einfach nichts. Solche Fehler landen jetzt im Protokoll, mit einer kurzen Zeile im Konsolenfenster.
- Dasselbe gilt für Fehler in den **Hintergrundvorgängen**, die während einer Umwandlung laufen.

### Die Diagnose sagt jetzt etwas über die Anzeige

- Der Bericht enthält sechs neue Abschnitte: **Anzeige** (Bildschirmgröße, DPI, Skalierung, Schriftarten, Design, Hintergrundbild), **Laufzeitumgebung**, gefundene **Fremdwerkzeuge**, **freier Speicherplatz** auf Quelle, Ziel und Temp, die **Fehler dieser Sitzung** und die letzten Zeilen der **Protokolldatei**.
- Damit lässt sich ein Anzeigefehler einordnen, den man nur sieht: Ein Bildschirmfoto zeigt, *dass* etwas falsch aussieht, der Bericht sagt, *warum*.
- Die Suche nach Fremdwerkzeugen wird dabei **nicht** neu angestoßen – der Bericht soll sofort da sein, nicht nach Minuten.

---

## v1.8.57 – 19.08.2026

### Ein Hinweis vor der Formatwahl

- **Unter der Zielformat-Liste steht jetzt, was ein PFS-Container kostet:** Die PS5 entpackt `.ffpfsc` und `.ffpfs` mit rund 150–250 MB/s – etwa ein Drittel eines USB-Laufwerks und ein Zehntel der internen SSD. Spiele, die viel nachladen oder Texturen streamen, können dadurch ruckeln. Bei `.exfat`, `.ffpkg` und Ordner-Zielen erscheint der Hinweis nicht.
- Er erscheint auch dann, wenn man **nur das Format** umstellt und nicht die Aufgabe – vorher hing der Text allein an der Aufgabenwahl.

---

## v1.8.56 – 19.08.2026

### Prüfung nach dem Packen ist wählbar

- **Neues Feld „PRÜFUNG“ neben den Worker-Threads** mit drei Stufen. *Schnell* ist voreingestellt: Das Packwerkzeug sieht sich das fertige Abbild noch einmal an, bevor es als fertig gilt. *Vollständig* liest es zusätzlich komplett zurück und dauert deutlich länger. *Aus* entspricht dem bisherigen Verhalten.
- **Bisher lief gar keine dieser Prüfungen.** Das Programm hat sie an sechs Stellen abgeschaltet – nicht sichtbar, nicht abwählbar. Die offizielle Anleitung zum Packen und das Referenzprogramm lassen sie laufen.
- Die Einstellung bleibt erhalten und übersteht einen Sprachwechsel.

---

## v1.8.55 – 19.08.2026

### Vier Befunde vom Mac

- **Ein Klick auf FileZilla ließ das Programm abstürzen.** Im Dateidialog stand ein Dateiname als Suchmuster. Windows kommt damit zurecht, macOS nicht – dort bricht das Betriebssystem das Programm ab, ohne eine Meldung zu zeigen. Dieselbe Ursache steckte ein zweites Mal im SELF-Inspektor; beide Stellen sind behoben, und eine Prüfung geht jetzt über alle Dateidialoge des Programms.
- **FileZilla wurde auf dem Mac nie gefunden**, auch wenn es installiert war: Gesucht wurde nur nach der Windows-Datei. Jetzt kennt das Programm auch `FileZilla.app` und die üblichen Linux-Pfade – und startet sie richtig.
- **Das Hintergrundbild wird nicht mehr verzerrt.** Es wurde bisher auf die Fenstergröße gestreckt; passte das Seitenverhältnis nicht, sah man es. Jetzt füllt es die Fläche formatfüllend aus und wird mittig beschnitten, wie ein Bildschirmhintergrund. Im Vollbild wurde es zuvor gar nicht angepasst.
- **Die Schrift ist auf dem Mac deutlich größer.** Dieselbe Punktangabe ergibt dort rund ein Drittel weniger Pixel als unter Windows. Knöpfe wachsen mit. Wem es noch nicht reicht, kann den Faktor in der Einstellungsdatei ändern (`macos_font_scaling`).

---

## v1.8.54 – 19.08.2026

### Zwei Fehler aus v1.8.53

- **Aufgabe 8 meldete FEHLGESCHLAGEN, obwohl alles in Ordnung war.** Die `param.json` steht in der Liste der unverzichtbaren Dateien. Fehlte sie, fiel das Urteil – und erst danach wurde angeboten, sie anzulegen. Im Protokoll stand dann „param.json wurde neu erstellt, Prüfung bestanden“ und darüber ein rotes Fehlerfenster. Die Datei wird jetzt vor der Prüfung behandelt.
- **Die Rückfrage stand auf Ja, obwohl ein Ja ins Netz greift.** Bis v1.8.52 hatte der Online-Nachschlag eine eigene Frage mit vorbelegtem Nein. Beim Zusammenlegen der beiden Fragen ging das verloren, und ein versehentliches Enter schickte die Titel-ID an prosperopatches.com. Führt ein Ja zu einem Netzabruf, steht der Knopf wieder auf Nein.

### Kleinere Berichtigungen

- **„Die Konvertierung ist fehlgeschlagen“** erschien auch bei Aufgabe 8 und der Inspektion – beide wandeln nichts um, sie lesen. Der Hinweis auf einen mkpfs-Exit-Code verwies dort auf einen Schritt, den es nicht gibt. Sie melden jetzt „Beanstandungen gefunden“.
- **Diese Fehlermeldungen waren als einzige noch fest auf Deutsch verdrahtet.** Im englischen Programm stand hier deutscher Text; jetzt zweisprachig wie der Rest.

---

## v1.8.53 – 18.08.2026

### Die param.json entsteht jetzt aus dem Backup selbst

- **Der Spielname kommt aus den Trophäen.** Im Container `sce_sys/trophy2/trophy00.ucp` steht er als lesbarer Text – bisher konnte ihn nur der Online-Nachschlag liefern.
- **Die Inhaltsversion kommt aus `sce_sys/pfs-version.dat`.** Dort steht, welcher Spielstand im Backup liegt, zum Beispiel `01.002.000` bei einem aktualisierten Spiel. Bisher wurde immer `01.000.000` eingetragen – bei einem gepatchten Spiel falsch, ohne dass man es der Datei ansieht.
- **Die Titel-ID wird zusätzlich in der `eboot.bin` gesucht**, falls `sce_sys/nptitle.dat` fehlt. Anders als der Ordnername lässt sie sich dort nicht versehentlich ändern.
- **Nur noch eine Bestätigung statt drei.** Der Online-Nachschlag für die Content-ID läuft gleich mit; dass dabei die Titel-ID an prosperopatches.com geht, steht in der einen Frage.
- **Die erzeugte Datei besteht jetzt die eigene Prüfung.** Seit v1.8.51 meldete ausgerechnet die selbst erstellte `param.json` Fehler: Zwei Pflichtfelder fehlten, und die Inhaltsversion stand im Format der Master-Version.

---

## v1.8.52 – 18.08.2026

### Drei Dinge, die man sieht

- **Das helle Design ist wieder hell.** Das Hintergrundbild ist dunkel gehalten und wurde bisher in jedem Design gleich stark eingemischt. Im hellen Design saßen helle Karten und Knöpfe dadurch vor fast schwarzem Grund, und Beschriftungen lagen je nach Stelle auf hellem oder dunklem Untergrund. Jetzt bleibt das Bild dort ein dezentes Wasserzeichen.
- **Kein fremdes Symbol mehr beim Start.** Für etwa eine Sekunde stand das Standardsymbol von Tkinter in der Taskleiste, bevor das richtige erschien. Das eigene Symbol wird jetzt gesetzt, sobald das Fenster entsteht.
- **Tabellenüberschriften sitzen über ihren Werten.** In allen Tabellen – param.json-Editor, Bibliothek, PKG-Merger und ShadowMount+ – waren die Überschriften zentriert, die Werte darunter linksbündig. Bei einem breit gezogenen Fenster standen sie weit auseinander.

---

## v1.8.51 – 18.08.2026

### Eine beschädigte param.json wird erkannt und repariert

- Bisher reichte es, dass sich die Datei überhaupt lesen ließ. Alles andere merkte man erst an der Konsole: „Missing/invalid param.json" – und niemand wusste, woran es lag.
- Jetzt wird sie inhaltlich geprüft. Auffällig sind zum Beispiel eine Versionsnummer, die als Zahl statt als Text gespeichert ist, eine Content-ID, die zu einer anderen Titel-ID gehört, ein fehlender Sprachblock oder ein unsichtbares Zeichen am Dateianfang.
- Wird etwas gefunden, bietet das Programm an, es zu **reparieren**. Ihre vorhandenen Angaben bleiben dabei erhalten – Titel, Altersfreigaben und Versionsstände werden nicht überschrieben. Die bisherige Fassung liegt danach als `param.json.alt` daneben.
- Das gilt beim Erstellen jedes Formats **und im Validator (Aufgabe 8)**: Dort wird die Datei mitgeprüft und die Reparatur gleich angeboten, statt den Befund nur zu melden.
- Für Skripte gibt es zwei neue Schalter: `--param-json-reparieren` repariert ohne Rückfrage, `--param-json-online` erlaubt das Nachschlagen von Titel und Content-ID im Netz. Beide sind aus, solange man sie nicht setzt.

---

## v1.8.50 – 18.08.2026

### Die Anwendung läuft jetzt auch auf dem Mac

- Neben der Windows-EXE und der Linux-Programmdatei entsteht auf einem Mac ein richtiges Programmbündel: **PS5 Dump & Image Converter.app**. Es hat ein Symbol im Dock, einen eigenen Namen in der Menüleiste und lässt sich wie jedes andere Mac-Programm starten.
- Erstellt wird es mit `./Build_macOS.sh`, in den Programme-Ordner gelegt mit `./Install_macOS.sh` – samt Eintrag im Launchpad. Ein Passwort ist dafür nicht nötig.
- Das Fenster wird in voller Bildschärfe gezeichnet und folgt dem dunklen Erscheinungsbild des Systems. Fehlt *Segoe UI*, wählt das Programm selbst die passendste Schrift Ihres Macs.
- Es gelten dieselben Einschränkungen wie unter Linux: `.ffpkg` lesen und erstellen sowie die Ersatzwege über OSFMount bleiben Windows vorbehalten. Alle übrigen Aufgaben stehen vollständig zur Verfügung, und das Programm sagt jetzt ausdrücklich „macOS“, wenn ein Weg dort nicht offensteht.
- Das Handbuch hat dafür ein neues Kapitel bekommen: **19 – Die Anwendung auf dem Mac**.

---

## v1.8.49 – 18.08.2026

### Nur Bibliotheken kommen in den fakelib-Ordner

- Bisher wurde der komplette mitgelieferte Ordner in das Spiel kopiert. Beim Satz für Firmware 7 war darin auch eine `ps5-backpork.elf` – 116 KB, der Payload des Werkzeugs, aus dem die Sätze stammen. Eine Bibliothek ist das nicht.
- ShadowMount+ hängt den Ordner nach `common/lib`, wo Bibliotheken **nach Namen** geladen werden, wenn ein Spiel sie anfordert. Nach dieser Datei fragt kein Spiel; sie war nur Ballast im Spielverzeichnis.
- Übernommen werden jetzt `.sprx` und `.prx`. Die leere Markierungsdatei (`FW7` und so weiter) bleibt erhalten – sie kostet nichts und verrät später, welcher Satz im Ordner liegt.
- Im Protokoll steht, was übersprungen wurde. Nur der Satz für Firmware 7 ist betroffen; in den Sätzen für 4, 5 und 6 gibt es die Datei gar nicht.
- Bereits erzeugte Backups bleiben unverändert. Die Datei darin richtet keinen Schaden an.

---

## v1.8.48 – 17.08.2026

### Man sieht jetzt, ob ein Backup zurückportiert ist

- Im Fenster **Spiel Info** steht eine neue Zeile **SDK (eboot.bin)**. Ist ein Backup zurückportiert, steht dort zum Beispiel `7.00 (zurückportiert – param.json nennt 9.00)`.
- Vorher war das nicht zu sehen: Ein Backport ändert nur die Kopfdaten von `eboot.bin` und der `.prx`-Dateien, nicht die `param.json` – und genau die wurde angezeigt.
- Auch die Meldung der Konsole hilft dabei nicht. ShadowMount+ meldet „Spiel backportiert", sobald ein Bibliotheksordner eingehängt wurde. Ein AMPR-EMU-Paket löst dieselbe Meldung aus, obwohl es nicht zurückportiert ist.

### REQUIRED FW zeigte oft den falschen Wert

- Bei **13 von 32** geprüften Spielen stand dort eine falsche Firmware, zum Beispiel `01.00.10.00` statt `10.01.00.00`.
- Betroffen war jedes Spiel mit zweistelliger Hauptversion (10, 11, 12).

### Ersatzbibliotheken: `fakelib` oder `fakelib2` wählbar

- Die Wahl steht im Fenster **BACKPORT** und im **AMPR EMU Manager**. Beide teilen dieselbe Einstellung: Wer an einer Stelle umstellt, stellt die andere mit um.
- Das muss so sein, weil ShadowMount+ nur **einen** der beiden Ordner einhängt und `fakelib2` bevorzugt. Zwei verschiedene Ordner hätten bedeutet, dass einer wirkungslos bleibt – ohne jede Meldung.
- Liegen nach einem Lauf beide Ordner vor, warnt das Programm und nennt den, der wirkt.
- Voreingestellt bleibt `fakelib`; es ändert sich also nichts von allein.

### Fortschrittsanzeige beim `.ffpkg`-Bau

- Der Balken stand zuletzt **49 von 87 Sekunden** unverändert bei 98 %, während im Hintergrund noch geprüft, kopiert und geprüft wurde.
- Jetzt läuft er durch: Der längste Stillstand liegt bei 10 Sekunden, und der Balken zeigt dreimal so viele Zwischenschritte.

### Aussehen und Sprache

- Neue Vorgabe-Hintergrundbilder (`bg_19_ray-burst`, `sidebar_20_glass-panels`). Eine eigene Wahl bleibt erhalten, „kein Bild" bleibt „kein Bild".
- Beim Wechsel des Designs werden jetzt auch die Knöpfe der Titelleiste, die Aufgabenknöpfe, die beiden Knöpfe unten in der Seitenleiste und die Klappmenüs mit umgefärbt. Im hellen Design war ein Knopf vorher praktisch unlesbar.
- Das Rechtsklick-Menü ist übersetzt – es war fest deutsch.
- Am Feld **WORKER-THREADS** erklärt ein Hinweis, was die gewählte Zahl bewirkt.

---

## v1.8.47 – 17.08.2026

### Die Kompressionsstufe wirkt endlich

- Die Auswahl **KOMPRESSION (PFS)** mit den Stufen 1, 3, 6 und 9 blieb ohne jede Wirkung. Gepackt wurde immer mit einer fest im Programm hinterlegten Stufe – 9 bei Aufgabe 1, 8 bei Aufgabe 3 und 6, 7 bei Aufgabe 4. Alle vier Stufen erzeugten dieselbe Datei.
- Besonders irreführend war die **Größenvorhersage** neben dem Quellfeld: Sie rechnete sehr wohl mit der gewählten Stufe, nur mit dem falschen Verfahren (zstd statt zlib). Die angekündigte Zielgröße änderte sich also beim Umstellen, die fertige Datei nie – genau dieser Widerspruch fällt beim Benutzen auf.
- Beides ist behoben. Die gewählte Stufe geht jetzt an die Engine, und die Vorhersage rechnet mit demselben Verfahren, das auch packt. An einem Testlauf gemessen: Stufe 1 ergibt 1.769.472 Bytes, Stufe 9 ergibt 1.310.720 Bytes – vorher waren es in allen vier Stellungen 1.310.720 Bytes.
- Der Startwert stand auf einer Stufe (7), die das Auswahlfeld gar nicht anbietet; er steht jetzt auf 6 – „Ausgewogen“, wie im Feld voreingestellt.
- Die angezeigte Zielgröße rechnet sich beim Umstellen der Stufe **sofort neu**. Bisher entstand sie nur beim Wechsel der Quelle; wer allein die Stufe änderte, sah weiterhin den alten Wert stehen – auch das ließ die Auswahl wirkungslos aussehen.

### Die Anwendung läuft jetzt auch unter Linux

- Es gibt eine **Linux-Fassung**: eine einzelne, eigenständige Programmdatei, gebaut mit `./Build_Linux.sh`. `./Install_Linux.sh` legt sie mit Symbol ins Anwendungsmenü, `--entfernen` nimmt das zurück.
- Die Oberfläche, alle acht Aufgaben in ihren nativen Wegen, der Kommandozeilenmodus und die Werkzeugfenster arbeiten dort wie gewohnt. **Root-Rechte braucht der normale Betrieb nicht** – unter Windows fragt das Programm beim Start danach, unter Linux startet es als normaler Benutzer.
- **Was unter Linux nicht geht:** `.ffpkg` lesen und bauen sowie die OSFMount-Ersatzwege. Diese hängen an UFS2Tool, dem Dokan-Treiber und OSFMount – reiner Windows-Software. Wählt man eine solche Aufgabe, sagt das Programm das jetzt klar, statt fehlende Administratorrechte zu melden. Die nativen MkPFS- und exFAT-Wege sind vollständig vorhanden.
- Die Einstellungen liegen unter Linux in `~/.config/PS5ImageConverterPro/`. Handbuch, Lizenzdateien und Zielordner öffnen über die Werkzeuge der Arbeitsumgebung; „im Dateimanager zeigen“ funktioniert mit Nautilus, Dolphin, Nemo und Thunar. Auch das Herunterfahren nach erfolgreichem Abschluss funktioniert dort – bisher meldete es „nur unter Windows unterstützt“.
- Die Oberfläche ist auf *Segoe UI* ausgelegt. Fehlt sie, sucht das Programm die beste vorhandene Schrift des Systems aus, statt auf eine beliebige Ersatzschrift zu fallen.

### Auch unter Windows behoben

- Beim Backport wurde `libc.prx` nicht mehr erkannt, sobald der Pfad aus PS5-Metadaten oder einer FTP-Liste stammte statt aus dem Dateisystem. Der Patch wurde dann stillschweigend übersprungen. Dateinamen werden jetzt an beiden Pfadtrennzeichen erkannt.

---

## v1.8.46 – 17.08.2026

### Protokollfeld: jetzt an der richtigen Stelle behoben

- Trotz v1.8.44 und v1.8.45 klebten weiterhin Meldungen und Fortschrittsbalken aneinander, zum Beispiel `>>> Schritt 2 / 2: inneres PFS -> komprimierter Aussencontainer...[####] 100% compress`.
- Beide Vorversionen hatten das **Einlesen** der Engine-Ausgabe verbessert. Der Fehler saß aber in der **Anzeige**: Wenn ein Fortschrittsbalken fortgeschrieben wird, muss die alte Zeile weg – und dabei verlor die Zeile darüber ihren Zeilenumbruch. Das Feld endete offen, und was danach kam, landete hinten an dieser Zeile.
- **Dabei gingen Meldungen verloren.** Eine so verklebte Zeile enthält einen Fortschrittsbalken und wurde beim nächsten Balken komplett gelöscht – mitsamt der Meldung darin. Bei einem gemessenen Lauf fehlten dadurch **72 Zeilen**, unter anderem der komplette Parameterblock mit Quell- und Zielpfad. Genau deshalb sah dieser Block im Feld immer abgeschnitten aus.
- Beides ist behoben: Vor jedem Einschub wird eine offene Zeile geschlossen. Fortschrittsbalken schreiben sich weiter fort wie bisher, und beim Wechsel des Arbeitsschritts bleibt der abgeschlossene Balken als Beleg stehen.

---

## v1.8.45 – 17.08.2026

### Protokollfeld: die zweite Stelle

- Nach v1.8.44 klebten bei **einigen** Aufgaben weiterhin Text und Fortschrittsbalken in einer Zeile, etwa `==========[####] 97% extract @ 96.35 MB/s`.
- Der Grund: Es gibt zwei Wege, auf denen Ausgaben ins Protokollfeld kommen. v1.8.44 reparierte den einen; Engines, die als eigener Prozess laufen (für `.exfat` und `.ffpkg`), liefern ihre Ausgabe dagegen **am Stück** – und dort wurde der Wagenrücklauf ersatzlos entfernt, statt als Zeilenwechsel zu gelten.
- Auch dieser Weg fasst jetzt Fortschrittszeilen zusammen. Damit ist das Feld bei allen Aufgaben ruhig.

---

## v1.8.44 – 17.08.2026

### Protokollfeld: Text und Fortschrittsbalken klebten aneinander

- Während einer Aufgabe standen im Protokollfeld Zeilen wie `Writing PFS image to E:\…\pfs_image.dat...[####------] 72% write @ 106 MB/s` – Meldung und Fortschrittsbalken in **einer** Zeile.
- Als Folge davon **stapelten sich die Balken**: Weil eine solche Zeile nicht als Fortschrittszeile erkannt wurde, hängte das Programm die nächste an, statt die vorige zu ersetzen. Das Feld lief mit fast gleichen Zeilen voll, und beim Rollen blieb oben eine angeschnittene Zeile stehen.
- Beides ist behoben. Jetzt steht **je Arbeitsschritt eine Zeile**, die sich fortschreibt; wechselt der Schritt (lesen → schreiben → komprimieren), bleibt die abgeschlossene Zeile als Beleg stehen.

---

## v1.8.43 – 17.08.2026

### PS5-Verbindung an einer Stelle

- In den **EINSTELLUNGEN** gibt es den neuen Abschnitt **PS5-Verbindung**: IP-Adresse, FTP-Port und KLOG-Port. Gespeichert wird beim Druck auf **Speichern**.
- Alle Fenster, die eine Verbindung brauchen – FTP-Übertragung, **KLOG**, **ShadowMount+**, AMPR Picker und **JS LOADER** – schlagen diese Werte vor. Bisher hielt jedes Fenster seine eigene Adresse, und beim JS Loader stand sie sogar fest im Programm. Wer die Konsole umzieht, musste sie an vier Stellen nachtragen.
- Ein Fenster, in dem Sie bewusst etwas anderes eintragen, behält seine eigene Angabe.
- **Stimmt ein Port nicht, findet das Programm ihn selbst.** Antwortet der eingetragene nicht, werden die bekannten durchprobiert (FTP: 2121, 1337, 21, 2120) und der wirksame übernommen und gemerkt.
- Ein Knopf **Verbindung testen** sagt sofort, ob die Konsole antwortet – und über welchen Port.

### KLOG hilft weiter, statt stumm zu bleiben

- Der Knopf **KLOG** prüft jetzt zuerst, ob auf der Konsole überhaupt etwas zuhört. Bisher öffnete sich nur ein Fenster, das keine Verbindung bekam.
- Läuft klogsrv noch nicht, antwortet aber der Payload-Loader, wird angeboten, den mitgelieferten Payload direkt zu senden.
- Antwortet auch der nicht, kann der Payload **per FTP auf einen an der PS5 angeschlossenen USB-Datenträger** übertragen werden. Gibt es dort einen Ordner `ps5_autoloader`, wird die Datei dorthin gelegt und in `autoload.txt` eingetragen – unter dem letzten Eintrag zuerst eine Pause, darunter der Dateiname. Gibt es den Ordner nicht, wird das Wurzelverzeichnis angeboten; das passt für den Payload Manager.

### Übersichtlichere Bibliothek

- Die Liste hat endlich **Rollbalken** – vorher war nicht zu sehen, dass es weitergeht.
- **Titel und Pfade werden nicht mehr abgeschnitten**; die Spalten sind breiter und wachsen mit dem Fenster.
- Ein Klick auf eine Spaltenüberschrift **sortiert**, ein zweiter dreht die Richtung um.
- Abwechselnd eingefärbte Zeilen machen es leichter, eine Zeile über alle Spalten zu verfolgen.
- In einem kleinen Fenster fehlten die Knöpfe am unteren Rand ganz – sie sind jetzt immer da.

### Ruhigeres Protokollfeld, ehrlichere Fortschrittsanzeige

- Der Fortschrittsbalken der Engine füllte das Protokollfeld mit hunderten fast gleichen Zeilen, und beim Rollen blieb oben eine angeschnittene Zeile stehen. Jetzt steht dort **eine** Zeile, die sich fortschreibt.
- Die Fortschrittsanzeige **blieb mitten in Aufgabe 1 mehrere Sekunden stehen** (bei einer kleinen Quelle 8–11 s, bei großen entsprechend länger), obwohl gearbeitet wurde. Sie läuft jetzt durch.
- Die Erklärtexte zu den Hintergrundbildern in den EINSTELLUNGEN sind deutlich kürzer.

---

## v1.8.42 – 16.08.2026

### Knopf BENUTZERHANDBUCH

- In der Titelleiste steht links neben **EN** ein neuer Knopf **BENUTZERHANDBUCH**. Ein Druck öffnet die Anleitung in Ihrem Browser.
- Das Handbuch liegt dem Programm bei – eine Internetverbindung braucht es dafür nicht.

### Fehlermeldungen, die stumm blieben

- Schlug ein **BACKPORT** fehl, blieb die Statuszeile auf dem alten Stand stehen, statt den Grund zu nennen. Sie zeigt ihn jetzt wieder.
- Dasselbe galt im Fenster **ShadowMount+** beim Laden und Schreiben der Konfiguration und beim Holen des Debug-Logs: Ging etwas schief, war das an der Oberfläche nicht zu sehen.

### Kleinere Verbesserung

- Im Fenster **EINSTELLUNGEN** lief der Hinweistext unten halb unter die Knöpfe *Speichern* und *Schließen* und war abgeschnitten. Er steht jetzt in einer eigenen Zeile darüber und bricht passend zur Fensterbreite um.

---

## v1.8.41 – 16.08.2026

### Zehn weitere Hintergrundbilder für den Hauptbereich

- Die Klappliste **Hintergrundbild** in den EINSTELLUNGEN bietet jetzt **zwanzig** Bilder statt zehn.
- Die neuen Bilder zeigen dieselben Motive wie die hohen Bilder der Seitenleiste: Polarlicht, Lichtstrahlen, Bokeh, Sternenfeld, Höhenlinien, Wellenringe, Fluchtpunktraster, Punktraster, ein Gitternetz mit Lichtschein und warme Bänder. Damit lassen sich Hauptbereich und Seitenleiste erstmals auf dasselbe Motiv einstellen.
- Sie sind so dunkel gehalten wie die bisherigen, damit Karten, Beschriftungen und Statuszeile davor lesbar bleiben.

---

## v1.8.40 – 16.08.2026

### FILEZILLA startet immer Ihr FileZilla

- Der Knopf **FILEZILLA** öffnete bisher ersatzweise ein eingebautes FTP-Fenster, wenn FileZilla nicht gefunden wurde. Dieses Fenster ist entfallen – der Knopf startet ausschließlich Ihre eigene Installation.
- **FileZilla wird jetzt auch an ungewöhnlichen Orten gefunden.** Bisher half nur eine feste Liste bekannter Pfade. Gesucht wird nun in jedem Ordner, dessen Name „FileZilla“ enthält – in den Programmordnern, unter `AppData` und direkt auf jedem festen Laufwerk. Damit werden auch `C:\FileZilla`, eigene Ordnernamen wie `FileZilla3_x64` und portable Ablagen erkannt.
- **Gesucht wird nur einmal.** Der Pfad wird nach dem Start gemerkt; beim nächsten Programmstart öffnet der Knopf FileZilla sofort. Passt der gemerkte Pfad nicht mehr, beginnt die Suche von selbst neu.
- Dasselbe galt für **OSFMount**: Auch dort wurde bei jedem Einhängen eines Abbilds neu gesucht. Der Pfad wird jetzt ebenfalls gemerkt.

### Hintergrundbilder getrennt wählbar

- Die **Sidebar** hat jetzt eine eigene Klappliste mit den mitgelieferten Bildern – wie der Hauptbereich. Vorher ließ sich dort nur ein eigenes Bild von der Festplatte wählen.
- Beide Listen zeigen nur, was in den jeweiligen Bereich passt: die breiten Bilder beim Hauptbereich, die hohen bei der Seitenleiste. Unterschieden wird am Bildformat, ein eigenes Bild landet also automatisch richtig.
- Das **Sidebar-Bild tritt jetzt weiter zurück** (50 statt 85 % Deckkraft). Im Hauptbereich verdecken Karten den größten Teil des Bildes – in der Seitenleiste steht es frei und wirkte dadurch deutlich kräftiger. Jetzt sind beide Bereiche gleich dezent.
- **Die Statuszeile flackerte** während einer laufenden Aufgabe. Sie bekommt – wie alle Beschriftungen auf dem Hintergrundbild – einen passenden Bildausschnitt hinterlegt; um dessen Größe zu bestimmen, wurde die Beschriftung kurz ohne diesen Ausschnitt gezeichnet. Bei jedem Fortschrittswert erneut, also mehrmals je Sekunde. Gemessen wird jetzt unsichtbar im Hintergrund.
- Der Einstellungen-Dialog hat einen Knopf **Speichern**. Änderungen wirken weiterhin sofort; der Knopf sichert den Stand und schließt das Fenster, damit man es nicht im Zweifel verlässt, ob etwas übernommen wurde.

### Danksagung vervollständigt

- Im Fenster **CREDITS** und in den beiliegenden Dokumenten sind jetzt alle 24 mitgelieferten Payloads namentlich aufgeführt, mit ihren Autoren, soweit diese aus den Dateien selbst hervorgehen. Ergänzt wurden außerdem die Grundlagen der BACKPORT-Funktion, der PlayGo-Stub, die genutzte Onlinequelle und das Forum psxtools.de.

---

## v1.8.39 – 16.08.2026

### Ruhiger Programmstart

- Beim Start blitzte das Fenster kurz **weiß** auf, danach schoben sich die Bedienelemente sichtbar an ihren Platz. Das Fenster erscheint jetzt erst, wenn es fertig aufgebaut ist. Dasselbe galt für alle Werkzeugfenster – auch sie öffnen sich nun sofort dunkel.
- In der Seitenleiste stand der **Spielname zeitweise über dem Cover** statt darunter, das Bild verschwand für einen Moment ganz und wanderte danach mehrfach. Cover und Name sitzen jetzt von Anfang an fest; nur der Name wird nachgetragen, sobald er bekannt ist.
- Der Spielname unter dem Cover ist **etwas größer**, und der Block aus Bild und Name sitzt ein Stück tiefer in der Seitenleiste.
- Der Startbildschirm hat **abgerundete Ecken**.
- Das Fenster, das beim Nachinstallieren von Dokan 2 erscheint, stand in hellen Systemfarben mit kaum lesbarer Schrift. Es passt sich jetzt dem Design an.

---

## v1.8.38 – 16.08.2026

### Hochgeladene Spiele starteten nicht mehr — behoben

Wer seit dem 15.08. ein Spiel mit diesem Programm auf die Konsole geladen hat, bekam beim Start **CE-107750-0** und sonst keinen Hinweis. Die Ursache lag nicht am Spiel und nicht an der Konvertierung, sondern am Übertragungsweg.

**Was passiert war:** Für mehr Tempo wurde bevorzugt der Payload **zftpd** (Port 2120) genutzt. Der legt jede hochgeladene Datei jedoch ohne Ausführungsrecht ab (Rechte `0666`). Die PS5 startet nichts, was nicht ausführbar ist – und nennt als Grund nur diesen Fehlercode. Der zuvor verwendete **ftpsrv** (Port 2121) legt Dateien mit `0777` ab; damit startet alles wie gewohnt.

An der Konsole nachgemessen, dieselbe Datei im selben Ordner:

| Payload | Port | Rechte danach |
| --- | --- | --- |
| ftpsrv 1.15-ng | 2121 | `0777` ✅ |
| zftpd 1.5.0 | 2120 | `0666` ❌ |

**Was sich ändert:**

- Das Programm verwendet wieder **ftpsrv auf Port 2121**. Läuft er nicht, wird wie gewohnt angeboten, den mitgelieferten Payload zu senden.
- zftpd wird nicht mehr angeboten und steht in der Suchreihenfolge ganz hinten – falls jemand ausschließlich zftpd laufen hat, kommt wenigstens eine Verbindung zustande.
- **Neu: Nach jedem Upload prüft das Programm die Rechte** und warnt im Protokoll, wenn eine Datei nicht ausführbar ist. Vorher blieb dieser Fehler stumm, bis das Spiel nicht anlief.

> **Wenn ein Spiel bei Ihnen nicht startet:** Laden Sie es mit dieser Version noch einmal hoch. Über zftpd übertragene Ordner bleiben unbrauchbar, solange die Rechte nicht stimmen – nachträglich lassen sie sich über zftpd auch nicht reparieren.

---

## v1.8.37 – 16.08.2026

### Beschnittene Knöpfe in vier Fenstern

Im neuen **BACKPORT**-Fenster waren die drei Knöpfe am unteren Rand leer – man sah nur graue Rechtecke – und das Feld für die Zielfirmware zeigte nichts an. Die Prüfung aller Fenster förderte dieselbe Ursache an drei weiteren Stellen zutage.

**Was dahintersteckte:** Wenn eine Liste, die sich über den ganzen freien Platz ausdehnt, vor der darunterliegenden Knopfleiste angelegt wird, nimmt sie sich den Platz zuerst. Für die Knöpfe bleibt dann nur der Rest – gemessen 24 statt 51 Pixel Höhe, zu wenig für die Beschriftung. Die Reihenfolge ist jetzt umgedreht: erst die feste Knopfleiste, dann die Liste in den verbleibenden Raum.

| Fenster | Was zu sehen war |
| --- | --- |
| **PKG-MERGER** | **Gar keine Knöpfe** – weder „Zusammenführen" noch „Schließen" |
| **BACKPORT** | Drei Knöpfe ohne Beschriftung, Firmware-Auswahl leer |
| **DOWNLOADS** | Fünf Knöpfe der unteren Reihe beschnitten |
| **ShadowMount+** | Knöpfe der Listenzeile beschnitten, „Auf PS5 schreiben…" seitlich gekappt |
| **JS Loader** | „Konsole leeren" auf 8 Pixel Breite geschrumpft, praktisch unsichtbar |

Der **PKG-Merger** war dabei am stärksten betroffen: Dort blieb von der Knopfleiste nichts übrig, das Fenster ließ sich also nur über das Kreuz in der Titelzeile schließen und die Zusammenführung gar nicht auslösen. Aufgefallen ist das erst beim zweiten Durchgang – im ersten öffnete sich das Fenster nicht, weil es einen Ordner mit geteilten `.pkg`-Dateien voraussetzt.

**Dazu im Einzelnen:**

- Die **Firmware-Auswahl im Backport-Fenster** blieb leer, weil der interne Wert nach dem Öffnen des Fensters verworfen wurde. Dass trotzdem „Firmware 7.00" in der Statuszeile stand, war Zufall – ohne Auswahl griff das Programm auf den letzten Listeneintrag zurück, und das ist zufällig ebenfalls 7.00. Jetzt zeigt das Feld seinen Wert an, und ohne Auswahl gilt ausdrücklich die Voreinstellung.
- Im **JS Loader** stehen die Aktionsknöpfe jetzt in zwei Zeilen. Alle fünf nebeneinander brauchten mehr Breite, als das Fenster hat.
- Bei **ShadowMount+** ist das Fenster etwas breiter; die Tabelle zeigt 12 statt 16 Zeilen auf einmal und lässt sich wie bisher scrollen.
- Im Download-Fenster heißt der Knopf jetzt kurz **Umsortieren**; was er tut, steht im Hinweis beim Darüberfahren.

Ein neuer Test öffnet die betroffenen Fenster und misst jeden Knopf aus, damit diese Fehlerklasse nicht unbemerkt zurückkehrt.

---

## v1.8.36 – 16.08.2026

### Titel und Content-ID bei defekter param.json

Fehlt `sce_sys/param.json` oder ist sie beschädigt, bietet das Programm seit jeher an, eine Ersatzdatei anzulegen. Seit v1.8.33 stammt die Titel-ID dafür zuverlässig aus `sce_sys/nptitle.dat`. **Titel und Content-ID standen dagegen in keiner einzigen lokalen Datei** – auch nicht in der `eboot.bin` (33 MB vollständig durchsucht) oder in `npbind.dat`. Die Ersatzdatei blieb an diesen beiden Stellen leer.

Beide lassen sich jetzt zur Titel-ID nachschlagen – auf derselben Seite, von der auch die Update-Liste im Fenster *Spiel-Info* kommt.

**Sie werden vorher gefragt.** Es ist eine eigene Ja/Nein-Rückfrage, getrennt von der Frage, ob überhaupt eine Ersatzdatei entstehen soll. Sie steht auf **Nein** voreingestellt und nennt ausdrücklich, was gesendet wird: die Titel-ID, sonst nichts.

**Ohne Nachschlag geht nichts verloren.** Sagen Sie Nein, gibt es kein Internet oder antwortet die Seite nicht, entsteht die Ersatzdatei genau wie bisher – nur mit der Titel-ID. Die Reparatur scheitert nie am Nachschlag.

An acht Backups nachgemessen: Die **Content-ID stimmte 8 von 8 Mal exakt**, der **Titel 7 von 8 Mal**. Die eine Abweichung ist eine Umbenennung zwischen Regionen (lokal „Instant Sports Plus", online „Instant Sports Paradise") – die Content-ID stimmte auch dort.

### Behobener Fehler

- **Im Fenster Spiel-Info stand die Titel-ID vor dem Titel.** Die Patch-Seite stellt sie seit einiger Zeit voran, sodass dort `PPSA19015: Arcade Game Zone` erschien statt `Arcade Game Zone`. Betraf nur den Fall, dass der Titel online geholt wurde.

---

## v1.8.35 – 16.08.2026

### BACKPORT – Spiele auf ältere Firmware herabsetzen

Ein PS5-Spiel merkt sich, mit welchem Entwicklungspaket (SDK) es gebaut wurde, und startet nur auf Firmware, die mindestens so neu ist. Verlangt ein Spiel 9.00, während die Konsole auf 4.50 steht, passiert beim Start nichts. Der neue Eintrag **BACKPORT** im Menü **WEITERE TOOLS** setzt diese Angabe herab.

**So läuft es ab:** Ordner wählen, Zielfirmware einstellen, auf *Backport starten* klicken. Das Programm geht jede ausführbare Datei durch – `eboot.bin`, `.prx` und `.sprx` –, entpackt sie, setzt die SDK-Angabe im Modulkopf herunter, signiert sie neu und legt zum Schluss die zur Zielfirmware passenden Ersatzbibliotheken in einen Ordner `fakelib` daneben. Zur Auswahl stehen die Firmware-Stände **4.00, 5.00, 6.00 und 7.00**; für jeden liegt ein eigener Bibliothekssatz bei.

**Was dabei geschützt ist:**

- **Sicherung zuerst.** Auf Wunsch (standardmäßig an) entsteht neben dem Spielordner eine vollständige Kopie mit Zeitstempel, bevor irgendetwas angefasst wird.
- **Alles oder nichts pro Datei.** Gearbeitet wird ausschließlich im Arbeitsspeicher. Eine Datei wird erst ersetzt, wenn Entpacken, Patchen *und* Neusignieren gelungen sind – und dann in einem Zug. Bricht ein Schritt ab, bleibt das Original unverändert.
- **Nur herabsetzen.** Dateien, die schon niedrig genug sind, bleiben unangetastet und werden als übersprungen ausgewiesen. Angehoben wird nie.
- **Nichts wird doppelt gepatcht.** Der Ordner `fakelib` bleibt außen vor – die Bibliotheken darin passen bereits.

**Vor dem Start sehen, was passieren würde:** Der Knopf **Nur prüfen** liest jede Datei und zeigt in der Liste ihr aktuelles SDK sowie das, was mit ihr geschähe – ohne etwas zu ändern. Beim Öffnen des Fensters läuft diese Prüfung automatisch.

**Zusätzlich abschaltbar:** Ein Ankreuzfeld aktiviert einen zusätzlichen Zeichenkettenpatch in `libc.prx`, der bei manchen Spielen für 6.xx nötig ist. Er ist als experimentell gekennzeichnet und standardmäßig aus.

> **Bestätigt am 16.08.2026:** Ein so behandeltes Spiel (Terminator 2D, von 10.00 auf 7.00 herabgesetzt) startet und läuft auf einer echten PS5 – mit den Ersatzbibliotheken erscheint dabei die Einblendung „Spiel backportiert“.
>
> **Bitte trotzdem beachten:** Das Ergebnis wird neu signiert, aber nicht *echt* signiert – es läuft nur auf einer bereits gejailbreakten Konsole. Ob ein bestimmtes Spiel nach dem Backport tatsächlich startet, hängt vom Spiel ab; manche verlangen Funktionen, die es auf der älteren Firmware schlicht nicht gibt. Deshalb: immer mit Sicherung arbeiten.

Alles läuft ohne Fremdwerkzeug und ohne zusätzliche Laufzeitumgebung – die Verfahren zum Entpacken und Signieren sind im Programm selbst nachgebaut.

---

## v1.8.34 – 16.08.2026

### Updates und Patches wirklich herunterladen

Bisher führte der Knopf **Download** im Fenster **Spiel-Info – Updates & Patches** nur auf eine Internetseite. Von dort musste die Datei von Hand geholt, selbst einsortiert und im Blick behalten werden. Das übernimmt jetzt das Programm.

- **Neuer Eintrag DOWNLOADS** im Menü **WEITERE TOOLS**. Dort stehen laufende und bereits vorhandene Downloads in einer Liste: Dateiname, Title-ID, Art, Größe, Fortschritt und Status.
- **Getrennte Ordner, automatisch einsortiert.** Die neueste Version eines Spiels gilt als Update und landet in **PS5 Spiele Updates**, jede ältere Fassung als Patch in **Patches**. Beide Ordner entstehen unterhalb des von dir gewählten Speicherorts. Liegt eine Datei im falschen Ordner, verschiebt sie der Knopf **Als Update/Patch umsortieren**.
- **Speicherort frei wählbar.** Beim ersten Download wird gefragt, auf welchem Datenträger die Pakete liegen sollen. Ändern lässt sich das jederzeit in den **Einstellungen** unter *Speicherort für Downloads* oder direkt im Download-Fenster.
- **Abbrechen und fortsetzen.** Ein laufender Download lässt sich anhalten; **Erneut versuchen** setzt genau dort fort, wo er stehen geblieben ist, statt von vorn zu beginnen. Auch ein Programmabsturz kostet den Fortschritt nicht.
- **Halbe Dateien sehen nie fertig aus.** Geladen wird in eine Datei mit der Endung `.teil`; erst wenn die Größe stimmt, bekommt sie ihren richtigen Namen.
- **Vorhandene einlesen** durchsucht beide Ordner und zeigt, was schon da ist – nützlich nach einem Neustart oder auf einem neu angeschlossenen Datenträger.

**Ein Schritt bleibt von Hand:** Die eigentliche Download-Adresse entsteht erst, wenn auf der Patch-Seite im Browser auf **DETAILS** geklickt wird, und dieser Klick ist dort absichtlich durch eine Sicherheitsabfrage geschützt. Das Programm umgeht diesen Schutz nicht. Der Ablauf ist deshalb: Auf **Download** klicken – die Seite öffnet sich, das Download-Fenster kommt nach vorn. Auf der Seite die Sicherheitsabfrage bestätigen, mit der rechten Maustaste auf **Download Piece PKG** klicken und *Link kopieren* wählen. Zurück im Download-Fenster genügt dann **Aus Zwischenablage** – alles Weitere läuft von allein. Mehrere Adressen dürfen auf einmal eingefügt werden.

---

## v1.8.33 – 15.08.2026

Ein zweiter Durchgang mit sechs anderen Backups (22 Konvertierungen über alle acht Aufgaben) hat weitere Fehler zutage gefördert. Sie sind hier behoben.

### Behobene Fehler

- **Beim Entpacken einer `.ffpkg` fehlte hinterher eine Datei.** Aus einem Paket mit 196 Dateien kamen 195 heraus; verloren ging `sce_sys/about/right.sprx` – eine Datei, die in jedem geprüften Backup vorkommt. Gemeldet wurde lediglich „robocopy fehlgeschlagen (rc=9)", ohne zu sagen, was fehlt. Das Ergebnis wird jetzt Datei für Datei gegen das Abbild geprüft, Fehlendes einzeln nachgeholt, und falls doch etwas übrig bleibt, nennt die Meldung die betroffenen Dateien beim Namen.
- **Quelldateien mit Sonderzeichen im Namen brachen den Packlauf ab.** `Matchbox™ Driving Adventures (01.000.001).exfat` endete mit einer Fehlermeldung über „non-ASCII characters", weil ein Containerverzeichnis solche Zeichen nicht speichern kann. Jetzt werden nur die betroffenen Zeichen ersetzt (`™` → `(TM)`, `–` → `-`), der übrige Name samt Versionsklammer bleibt erhalten.
- **Die Sammelkonvertierung verweigerte den Start wegen einer einzigen Quelle.** Lag in einer gemischten Auswahl eine Datei schon im Zielformat vor, wurde der gesamte Auftrag abgelehnt. Solche Quellen werden jetzt übersprungen und im Protokoll benannt; abgelehnt wird nur noch, wenn es überhaupt nichts zu tun gibt.
- **`.ffpfs` ließ sich nicht nachträglich komprimieren.** Der Weg `.ffpfs` → `.ffpfsc` (und umgekehrt) galt als „Quelle und Zielformat sind identisch", obwohl beide Formate sich genau darin unterscheiden.
- **Ein gewähltes Hintergrundbild war nach jedem Neustart weg.** Wurde eines der mitgelieferten Bilder ausgewählt, merkte sich das Programm einen Pfad, den es nach dem Beenden nicht mehr gibt – die Einstellung fiel still auf das Standardbild zurück. Bestehende Einstellungen werden beim nächsten Start automatisch repariert.
- **Geteilte `.pkg`-Dateien mit Punkt im Namen wurden übersehen.** Ein Satz wie `Spiel (01.003.000)_0.pkg` galt als „entspricht nicht dem Split-Namensschema" und tauchte im PKG-Merger gar nicht erst auf.
- **Arbeitsordner blieben liegen.** Nach jedem Lauf über die Kommandozeile blieb ein Ordner mit rund einem halben Megabyte im Temp-Verzeichnis zurück. Er wird jetzt am Ende entfernt, und Reste älterer Läufe werden beim Start mit aufgeräumt.

### Spiel-Info bleibt während einer Konvertierung nicht mehr leer

- Solange eine Aufgabe lief, holte das Programm keine Metadaten zur gewählten Quelle – aus gutem Grund, denn das Lesen eines mehrere Gigabyte großen Containers würde der laufenden Arbeit Platte und Rechenzeit wegnehmen. Nur sagte es das nicht: Das Fenster **Spiel-Info – Updates & Patches** blieb leer, und schlimmer, es zeigte teils noch Titel und Cover der **vorher** gewählten Quelle. Jetzt steht dort „Wird nach Abschluss der laufenden Aufgabe geladen", die alten Werte verschwinden, und sobald die Aufgabe fertig ist, werden Metadaten, Updates und Downloads automatisch nachgeladen.

### Bessere Title-ID bei defekter param.json

- Fehlt `sce_sys/param.json` oder ist sie beschädigt, bietet das Programm seit jeher an, eine Ersatzdatei anzulegen. Die dafür nötige Titel-ID wurde bisher ausschließlich aus dem **Ordnernamen** geraten – trägt der das Muster nicht, blieb die Ersatzdatei ohne Titel-ID. Jetzt wird zuerst `sce_sys/nptitle.dat` gelesen, eine kleine Metadatendatei direkt neben der `param.json`. In allen 32 geprüften Backups war sie vorhanden und stimmte mit der `param.json` überein. Der Ordnername bleibt der Notnagel, falls die Datei fehlt.

### Zwei zusätzliche Werkzeuge

Im Menü **WEITERE TOOLS** liegen jetzt auch **PKG-MERGER** und **PARAM/MANIFEST** (bisher eigene Schaltflächen in der Titelleiste) sowie zwei neue Einträge:

- **SELF-Inspektor** – zeigt den Aufbau einer `eboot.bin`, `.self`, `.sprx` oder `.prx`: Container-Art, eingebettetes ELF, Signaturkategorie und die Segmenttabelle. Es wird nur gelesen, nichts entschlüsselt.
- **Dump umbenennen** – schlägt aus Title-ID, Titel und Version einen sprechenden Ordnernamen vor und benennt auf Wunsch um.

### Kleinere Verbesserungen

- Die Cover-Vorschau in der Sidebar sitzt jetzt mittig in ihrer Fläche – vorher klebte sie oben und war seitlich um ein Pixel versetzt.
- Beim Sprachwechsel werden auch die Einträge im Menü **WEITERE TOOLS** übersetzt; sie blieben bisher in der Sprache des Programmstarts stehen.
- Beim Programmstart erscheint keine Warnung der Bildbibliothek mehr.

---

## v1.8.32 – 15.08.2026

Alle acht Aufgaben wurden mit echten Backups in allen Formaten durchgetestet (19 Konvertierungen, rund 10 GB Ergebnisse, dazu Uploads auf die Konsole). Was dabei auffiel, ist hier behoben.

### Behobene Fehler

- **Kommandozeilenmodus brach an einem Pfeilzeichen ab.** Leitete man die Ausgabe in eine Datei um, beendete ein „→" in einer Protokollzeile die ganze Aufgabe mit „Unerwarteter Fehler" – obwohl die Arbeit bereits fertig war. Betraf vier von neunzehn Testläufen.
- **Aufgabe 4 konnte eine `.ffpkg` nicht neu aufbauen.** Die Auswahlliste bot „.ffpkg (Neuvalidierung)" an, der Start brach aber mit „Quelle und Zielformat sind identisch" ab.
- **Validator meldete einwandfreie Backups als beschädigt.** `sce_sys/pfs-version.dat` galt als Pflichtdatei; von 32 geprüften Backups fehlt sie bei zweien. Sie ist jetzt eine Empfehlung – fehlt sie, gibt es eine Warnung statt eines Fehlschlags. `eboot.bin` und `param.json` bleiben Pflicht.
- **Validator hielt zwei reguläre Containerformen für kaputt.** Ein aus `.exfat` oder `.ffpkg` gebauter Container enthält absichtlich das jeweilige Abbild; das wurde als „falsch verschachtelt" gemeldet. Alle drei Bauformen werden jetzt erkannt, die tatsächlich fehlerhafte weiterhin gemeldet.
- **Eingebettete Abbilder bekamen verstümmelte Namen.** Aus `Spiel (01.003.000).exfat` wurde im Container `PPSA19015.003.000).exfat`. Der Originalname bleibt jetzt erhalten.
- **Wiederherstellen meldete einen Fehler, wenn es nichts zu tun gab.** Hat das Spiel die Bibliothek nie selbst mitgebracht, gibt es keine Sicherung – das ist der erwartete Zustand und kein Fehlschlag mehr.

### Bibliothek zeigt Container-Titel

- In einer Sammlung aus reinen Containerdateien blieb bei jedem Eintrag „–" stehen. Titel, Title-ID und Version werden jetzt aus dem Dateinamen gelesen; liegt der zugehörige Dump-Ordner daneben, gelten weiterhin dessen echte Werte.

### Konfigurationseditor erhält die Datei

- Beim Zurückschreiben von `config.ini` auf die PS5 wurde die Datei aus den Einträgen neu aufgebaut – Kommentare und die auskommentierte Vorlage gingen dabei verloren. Jetzt wird die vorhandene Datei bearbeitet: Kommentare bleiben, geänderte Werte werden ersetzt, entfernte Einträge auskommentiert statt gelöscht.

### Schnellere Übertragung zur PS5

- Der übliche FTP-Payload schaffte im Test 1,5 MB/s; 249 MB brauchten damit fast drei Minuten. Läuft der mitgelieferte **zftpd** auf der Konsole, wird er jetzt bevorzugt. Läuft er nicht, fragt das Programm einmal nach, ob es ihn an die Konsole schicken soll – bei „Nein" bleibt alles beim Alten.

---

## v1.8.31 – 15.08.2026

### Unvollständige Dumps fallen auf

- Fehlen im Quellordner Pflichtdateien wie `eboot.bin` oder `sce_sys/param.json`, erscheint **vor dem Start** ein Hinweis mit den fehlenden Namen. Die Aufgabe lässt sich trotzdem starten – gedacht ist der Hinweis für den Fall, dass ein Backup unbemerkt unvollständig kopiert wurde.
- Aufgabe 8 hat fehlende Pflichtdateien bisher nur beim Prüfen eines **Ordners** gemeldet. Jetzt meldet sie dieselben Dateien auch beim Prüfen einer fertigen `.ffpfsc`/`.ffpfs`-Datei. Ein aus einem unvollständigen Backup gebauter Container fällt damit auch nachträglich auf.
- Beide Stellen verwenden dieselbe Liste, damit Ordner und Container nicht zu unterschiedlichen Urteilen kommen.

### Falsch verschachtelte Container werden erkannt

- Ein `.ffpfsc` besteht aus zwei Ebenen: außen der Container, innen die Spieldateien. Ging beim Erzeugen etwas schief, konnte dazwischen eine weitere Ebene liegen – von außen sah die Datei normal aus, auf der Konsole war sie unbrauchbar.
- Aufgabe 8 schaut jetzt eine Ebene tiefer und meldet solche Dateien als fehlgeschlagen, mit Angabe dessen, was dort statt der Spieldateien liegt.
- Die Datei wird dafür **nicht** entpackt: Gelesen wird nur das Inhaltsverzeichnis der inneren Ebene – bei einer 392-MB-Datei rund 750 Kilobyte in unter einer Zehntelsekunde.
- Neu im Protokoll: `nesting`, `inner_files`, `inner_dirs` und `critical_files`.

---

## v1.8.30 – 15.08.2026

### Rechner nach getaner Arbeit herunterfahren

- Neues Ankreuzfeld unter TEMP-ORDNER: **Rechner nach erfolgreichem Abschluss herunterfahren**. Damit lassen sich lange Konvertierungen unbeaufsichtigt laufen lassen.
- Ist eine Aufgabe **fehlgeschlagen oder abgebrochen**, bleibt der Rechner an – die Fehlermeldung bleibt lesbar. Maßgeblich ist dabei das Ergebnis der Aufgabe selbst, nicht der angezeigte Text.
- Vor dem Herunterfahren erscheint ein Fenster mit 60-Sekunden-Countdown. Ein Klick auf „Abbrechen – Rechner anlassen" oder die ESC-Taste hält den Rechner an.
- Danach löst das Programm erst alle gemounteten Abbilder, entfernt die temporären Arbeitsdateien und schreibt das Protokoll auf die Festplatte. Erst dann fährt Windows herunter – ohne Rückfragen und ohne dass hängengebliebene Laufwerke oder Temp-Reste zurückbleiben.
- Bei aktivem Ankreuzfeld entfällt die Erfolgsmeldung zum Wegklicken; sie würde auf eine Bestätigung warten, die niemand gibt. Der Erfolg steht in Statuszeile und Protokoll.
- Die Einstellung wird gespeichert. Im Kommandozeilenmodus gibt es dafür den Schalter `--shutdown-on-success`.
- Hinweis: Das Herunterfahren erfolgt ohne Rückfragen und beendet auch andere Programme; ungespeicherte Arbeit dort geht verloren. Im Countdown-Fenster steht das noch einmal.

---

## v1.8.29 – 15.08.2026

### Keine Restflächen mehr auf dem Hintergrundbild

- Unten rechts stand dauerhaft ein kleines helles Rechteck. Dort sitzt die Anzeige für CPU-, RAM- und Temp-Auslastung, die außerhalb einer laufenden Aufgabe nur ihren Text verlor, aber sichtbar blieb. Jetzt verschwindet sie ganz und taucht erst wieder auf, wenn eine Aufgabe läuft.
- Die Größenangabe neben der Fortschrittsleiste hinterlegte ihren Text über die volle Spaltenbreite – das sah aus wie eine zweite, leere Fortschrittsleiste. Die Fläche ist jetzt so breit wie die Angabe selbst. Der reservierte Platz bleibt unverändert, längere Angaben haben sogar etwas mehr Raum als vorher.
- Direkt nach dem Programmstart und nach jeder Änderung der Fenstergröße zeigten Überschrift, Statuszeile und der Spielname in der Sidebar für einen Moment wieder einen Kasten. Beide Fälle werden jetzt automatisch nachgezeichnet.
- Ein Design-Wechsel im laufenden Betrieb ließ einzelne Beschriftungen in der Farbe des alten Designs zurück. Alle Beschriftungen wechseln jetzt gemeinsam.

### Schneller FTP-Payload wird gefunden

- Das mitgelieferte **zftpd** lauscht auf der Konsole auf Port 2120. Die automatische Suche kannte nur 2121, 1337 und 21 – wer zftpd über den JS Loader startete, wurde nicht gefunden. Port 2120 wird jetzt mitgeprüft.
- Scheitert die Verbindung im AMPR Picker, nennt die Meldung jetzt die geprüften Ports und weist auf die mitgelieferten Payloads hin: zftpd (Port 2120, schnellste Übertragung) und ftpsrv-ps5 (Port 2121).

### Lizenzen der mitgelieferten Payloads

- Neue Datei `THIRD_PARTY_LICENSES.md` mit den Lizenzbedingungen der mitgelieferten Fremdkomponenten. Sie liegt der Windows-EXE bei und lässt sich im Fenster CREDITS direkt öffnen.

---

## v1.8.28 – 15.08.2026

### Beschriftungen ohne Kasten

- Bei eingestelltem Hintergrundbild lag hinter QUELLE, ZIELFORMAT, KOMPRESSION, ZIELORDNER und TEMP-ORDNER ein heller Kasten. Jetzt ist nur noch die Schrift zu sehen, das Bild läuft ungestört durch.
- Der Hinweis unter dem Zielformat („Quelle: Dump-Ordner") hatte bisher sogar eine vollflächige Fläche – auch er steht jetzt frei auf dem Bild und passt sich beim Wechsel der Aufgabe oder der Sprache an.
- Ebenso randlos sind Überschrift, Zeile darunter, Statuszeile unten und die Beschriftungen in der Sidebar einschließlich des Spielnamens unter dem Cover.
- Nur die Größenangabe neben der Fortschrittsanzeige behält bewusst eine leicht abgedunkelte Fläche, damit sie über unruhigen Bildstellen lesbar bleibt.

---

## v1.8.27 – 15.08.2026

### AMPR-Versionen sind mitgeliefert

- Die AMPR-EMU- und PlayGo-Dateien gehören jetzt zum Programm. Aufgabe 7 findet sie von allein; der Versionsordner muss nicht mehr ausgewählt werden.
- Ein selbst gewählter Ordner hat weiterhin Vorrang, falls du eigene Versionen verwenden möchtest.
- In der Windows-EXE sind die Dateien eingebettet – auch dort ist keine Auswahl nötig.

### Hintergrundbilder zur Auswahl

- Im Design-Fenster lassen sich mitgelieferte Hintergrundbilder direkt aus einer Liste übernehmen.
- Ein eigenes Bild kann weiterhin über die Dateiauswahl gesetzt werden; diese startet jetzt im mitgelieferten Ordner.

### Zwei Werkzeuge entfernt

- **Y2JB** und **Dump umbenennen** sind aus dem Menü "Weitere Tools" entfernt. Dort verbleibt der AMPR-Index-Builder.
- Der JS Loader ist davon nicht betroffen und bleibt unverändert erhalten.

### AMPR und PlayGo getrennt wählbar

- Für `libSceAmpr.sprx` und `libScePlayGo.sprx` gibt es jetzt je ein eigenes Auswahlfeld. Vorher ließ sich nur eine der beiden Dateien setzen, obwohl sie unterschiedliche Versionsstände haben.
- Vorausgewählt ist nur `libSceAmpr.sprx` – das eigentliche APR-EMU-Modul. `libScePlayGo.sprx` stammt aus einem separaten Projekt und meldet dem Spiel, dass alle PlayGo-Inhalte bereits installiert sind; er wird nur bei Titeln gebraucht, die Inhalte als fehlend behandeln, und muss deshalb bewusst dazugewählt werden.
- Einzelne Felder lassen sich auf „nicht ändern" stellen, um nur eine der beiden Dateien zu tauschen.
- Wiederherstellen und Entfernen erfassen weiterhin beide Dateien.

### JS Loader findet eigene Payloads

- Die Schnellauswahl im JS Loader suchte in der Windows-EXE nur im eingebetteten Bereich. Eigene `.elf`-Dateien, die neben das Programm gelegt wurden, blieben dadurch unsichtbar. Jetzt wird beides berücksichtigt.

### Einstellungen gehen nicht mehr verloren

- Beim Speichern wurde die Einstellungsdatei zuerst geleert und dann neu geschrieben. Wurde in diesem Moment gelesen – oder brach das Programm dazwischen ab –, waren Temp-Ordner, PS5-Adresse, Hintergrundbild und die übrigen Werte verloren.
- Die Datei wird jetzt vollständig neben der alten aufgebaut und erst danach in einem Schritt ersetzt. Ist sie kurzzeitig belegt, wird der Vorgang wiederholt statt aufzugeben.

### Größenhinweis für das Hintergrundbild

- Bei den Einstellungen steht jetzt auch für das Haupt-Hintergrundbild eine Größenempfehlung (1920 x 1020 Pixel) – bisher gab es die nur beim Sidebar-Bild.
- Der Hinweis erklärt außerdem, dass das Bild auf die Fenstergröße gestreckt wird und ein abweichendes Seitenverhältnis daher verzerrt.

### Beschriftung von Aufgabe 7

- Der Aufgabenknopf zeigte einen internen Schlüsselnamen statt "7. AMPR EMU Manager".

---

## v1.8.26 – 15.08.2026

### Aufgabe 7 ist jetzt der AMPR EMU Manager

- Aus dem bisherigen fakelib Manager wurde ein Werkzeug rund um den AMPR-Emulator. Die früheren Datei-Aktionen (fakelib hinzufügen/entfernen, einzelne Dateien ins Stammverzeichnis kopieren) sind entfallen.
- Die Aufgabe arbeitet weiterhin mit Dump-Ordnern sowie `.ffpfsc`-, `.ffpfs`-, `.exFAT`- und `.ffpkg`-Quellen.

### AMPR-Versionen verwalten

- Aus einem frei wählbaren Ordner werden alle vorhandenen AMPR-EMU- und PlayGo-Ausgaben eingelesen, nach Version sortiert und mit Variante (`debug` / `no debug`) angezeigt.
- Die im Spiel installierte Version wird über ihre Prüfsumme erkannt und benannt – auch dann, wenn sie nicht selbst eingespielt wurde.
- Vor dem ersten Austausch wird die vom Spiel mitgelieferte Datei als `.orig` gesichert und lässt sich jederzeit zurückholen. Eine vorhandene Sicherung wird bei weiteren Wechseln nicht überschrieben.
- Eigene `.sprx`/`.prx`-Dateien können statt einer Version aus dem Ordner übernommen werden.

### ampr_emu.index automatisch

- Nach jedem Eingriff wird die Indexdatei neu aufgebaut, damit sie zum tatsächlichen Dateibestand passt.
- Der Index lässt sich zusätzlich direkt aus dem Spielverzeichnis einer angeschlossenen PS5 erzeugen und dorthin zurückschreiben.

### AMPR Picker: direkt auf der Konsole arbeiten

- Ein FTP-Browser zeigt die Spielordner der PS5, mit Schnellzugriffen auf `/data/etaHEN/games`, `/data/homebrew`, `/mnt/data`, `/user/app` und `/mnt/usb0`.
- Vor dem Indexieren wird geprüft, ob der gewählte Ordner wirklich ein Spielverzeichnis ist.
- AMPR- und PlayGo-Bibliothek lassen sich als Paar auf die Konsole übertragen und der Index anschließend neu bauen – ohne das Spiel-Image neu zu erstellen. Ein fehlender `fakelib`-Ordner wird dabei angelegt.
- Der FTP-Port wird selbst ermittelt (2121, 1337, 21), er muss nicht bekannt sein.

### FileZilla wird zuverlässiger gefunden

- Zusätzlich zu den Standardpfaden werden jetzt die Windows-Deinstallationseinträge ausgewertet und, falls nötig, die Laufwerke durchsucht. Damit wird FileZilla auch an ungewöhnlichen Installationsorten gefunden.
- Ein leerer Registry-Eintrag aus einer früheren Deinstallation führte dazu, dass im Arbeitsverzeichnis nach `filezilla.exe` gesucht wurde.

---

## v1.8.25 – 14.08.2026

### Aufgabe 7 schreibt .ffpfsc und .ffpfs wieder korrekt zurück

- Nach einer `fakelib`-Änderung an einer `.ffpfsc`- oder `.ffpfs`-Datei wurde eine Ebene zu viel eingepackt. Die Datei ließ sich zwar öffnen und wurde als gültig gemeldet, enthielt beim Entpacken aber nur einen einzelnen Container statt der Spieldateien – auf der Konsole unbrauchbar. Betroffen waren ausschließlich `.ffpfsc`/`.ffpfs` als Quelle; Dump-Ordner, `.exFAT` und `.ffpkg` waren nicht betroffen.
- Eine `.ffpfs`-Datei bleibt jetzt auch bei Aufgabe 7 unkomprimiert, statt trotz Endung komprimiert geschrieben zu werden.

### Fehlerhafte Ergebnisse werden nicht mehr als Erfolg gemeldet

- Beim Zielformat "Dump-Ordner" prüft die Abschlusskontrolle jetzt, ob wirklich ein Spiel-Dump entstanden ist. Vorher genügte irgendeine Datei im Zielordner, sodass ein unbrauchbares Ergebnis als "erfolgreich abgeschlossen" durchging.
- Schlägt die Abschlussprüfung fehl, zeigt das Statusfeld das auch an, statt weiter "erfolgreich" zu melden.

### Aufgabe 7 über die Kommandozeile

- Der `--cli`-Modus deckt jetzt wirklich alle acht Aufgaben ab. Aufgabe 7 wartete bisher ohne sichtbares Fenster endlos auf eine Eingabe im Auswahldialog.
- Die Aktion wird über `--fakelib-action` gewählt, ergänzt um `--fakelib-src`, `--fakelib-files`, `--fakelib-dirs`, `--fakelib-items` und die APR-Optionen. Fehlt die Angabe, bricht der Aufruf sofort mit einem Hinweis ab.

### Klare Meldung bei fehlenden Administratorrechten

- Beim Erzeugen einer `.ffpkg` ohne erhöhte Rechte erscheint sofort ein verständlicher Hinweis. Vorher wurden erst drei UFS2-Profile nacheinander durchprobiert, die alle mit einer technischen Windows-Fehlernummer abbrachen.

### Temporäre Dateien werden restlos entfernt

- Ordner mit schreibgeschützten Dateien – wie sie beim Entpacken einer `.ffpkg` entstehen – blieben bisher im Temp-Verzeichnis liegen und belegten pro Durchlauf mehrere hundert Megabyte.

### Englische Oberfläche

- Die Zielformate "Dump-Ordner" und ".ffpfs" ließen sich bei englischer Spracheinstellung über die Kommandozeile nicht auswählen.
- Die Abschlussmeldungen erscheinen jetzt ebenfalls auf Englisch, und der Rückgabewert der Kommandozeile meldet einen fehlgeschlagenen Lauf auch bei englischer Einstellung korrekt als Fehler.

### Protokollmeldungen

- Zwischenschritte tragen keine feste Aufgabennummer mehr. Da dieselben Schritte aus mehreren Aufgaben heraus laufen, stand dort teilweise eine andere Nummer als die tatsächlich gewählte Aufgabe.

---

## v1.8.24 – 14.08.2026

### Neue Werkzeuge in "Weitere Tools"

- **AMPR-Index-Builder**: Baut aus einem lokalen Ordner die Indexdatei `ampr_emu.index` für den AMPR-Dateiresolver.

Diese Werkzeuge sind über einen neuen Knopf "Weitere Tools" in der Titelleiste erreichbar, um die Knopfreihe nicht zu überladen.

### Titelleiste aufgeräumt

- Der Programmname/Version-Text links in der Titelleiste wurde entfernt, damit mehr Platz für die Werkzeug-Knöpfe bleibt.

### Realistischere Speicherplatz-Warnung

- Vor Aufgabe 2/4 wird jetzt die tatsächlich benötigte Zielgröße geschätzt (direkt aus dem Container gelesen, ohne ihn zu entpacken), statt einer festen 6-GB-Schwelle. Das warnt zuverlässig, bevor bei sehr großen Spielen mitten in der Verarbeitung der Speicherplatz ausgeht.

---

## v1.8.23 – 13.08.2026

### Automatische Bereinigung alter Temp-Dateien

- Die Rückfrage beim Start ("Alte Temp-Dateien gefunden") wird nicht mehr angezeigt.
- Gefundene alte temporäre PS5Conv-Dateien und -Ordner werden stattdessen automatisch im Hintergrund gelöscht.

### Sidebar-Logo-Bereich repariert

- Hinter "PS5 DUMP & IMAGE CONVERTER" sowie den Symbolen darüber in der Sidebar war bei aktivem Sidebar-Hintergrundbild noch ein grauer Kasten samt dünnem Rahmen sichtbar, unabhängig vom gewählten Design.
- Dieser Bereich zeigt das Hintergrundbild jetzt lückenlos, genau wie die übrigen Beschriftungen im Hauptfenster.

---

## v1.8.22 – 13.08.2026

### Zusatzfenster modernisiert

- Diagnose, KLog, Bibliothek, ShadowMount+, Param/Manifest-Editor, PKG-Merger, Design und Einstellungen wurden optisch überarbeitet und wirken nun deutlich weniger rustikal.
- Design- und Einstellungen-Fenster lassen sich jetzt in der Größe anpassen und besitzen bei Bedarf einen Scrollbereich – dadurch bleiben alle Knöpfe (z. B. ganz unten im Einstellungen-Fenster) auch bei höherer Windows-Bildschirmskalierung erreichbar.

### Hauptfenster überarbeitet

- Start- und Abbrechen-Knopf sowie die Ordner-Auswahl-Knöpfe (Quelle, Ziel, Temp) sind jetzt größer, abgerundet und deutlich besser lesbar.
- Mehr Abstand und größere Schrift in der Quelle-Karte und den Eingabefeldern.

### Hintergrundbild verfeinert

- Letzte schmale Ränder ohne Hintergrundbild in der Sidebar, im Content-Bereich und in der Quelle-Karte entfernt – das Bild reicht jetzt lückenlos bis an den Rand.
- Die Werkzeugleiste mit den Knöpfen Diagnose, KLog, Bibliothek, ShadowMount+, Param/Manifest und PKG-Merger zeigt bewusst kein Hintergrundbild mehr, damit die Knöpfe dort klar hervortreten.
- Neu in den Einstellungen: ein eigenes Hintergrundbild nur für die Sidebar (Aufgaben-Knöpfe links, Spielvorschau), unabhängig vom Hintergrundbild im Hauptbereich wählbar und ebenso jederzeit zurücksetzbar.
- Ein Wechsel des Designs (Dunkel/Mittel/Hell) ohne Neustart aktualisiert jetzt auch das Hintergrundbild und die Kartenbeschriftungen korrekt mit.

### Schärfere Darstellung bei Windows-Skalierung

- Die App ist jetzt DPI-bewusst und wird bei Windows-Bildschirmskalierung über 100 % scharf statt unscharf/vergrößert dargestellt.

---

## v1.8.21 – 13.08.2026

### Letzte bildlose Kästen im Hauptfenster entfernt

- Überschrift samt Untertitel, die Statuszeile unten rechts und die Start/Abbrechen-Leiste (inkl. Fortschritts- und Größenanzeige) zeigten noch einen dunklen Kasten statt des Hintergrundbilds, obwohl Titelleiste, Sidebar und Content-Bereich es bereits zeigten.
- Alle vier Bereiche zeigen das Hintergrundbild jetzt ebenfalls, Text bleibt weiterhin gut lesbar.

---

## v1.8.20 – 13.08.2026

### Hintergrundbild jetzt überall im Fenster sichtbar

- Titelleiste (oben) und Sidebar (links) waren bisher durchgehend deckende Flächen ohne jede Spur des Hintergrundbilds, obwohl der Content-Bereich rechts es schon zeigte.
- Beide zeigen das Hintergrundbild jetzt ebenfalls, während Buttons und Text weiterhin gut lesbar auf ihrer eigenen Hintergrundfarbe stehen.

---

## v1.8.19 – 12.08.2026

### Quelle-Karte im hellen Design korrigiert

- Im hellen Design wurde das Hintergrundbild bisher genauso stark in die Quelle-Karte eingemischt wie im dunklen und mittleren Design. Da das Hintergrundbild meist dunkel ist, wirkte die eigentlich weiße Karte dadurch unnötig dunkel-gräulich.
- Die Karte zeigt jetzt im hellen Design nur noch einen dezenten Hauch des Bildes und bleibt überwiegend hell. Dunkles und mittleres Design sind unverändert.

---

## v1.8.18 – 12.08.2026

### Beschriftungen ohne störenden Kasten

- QUELLE, ZIELFORMAT, KOMPRESSION/WORKER, ZIELORDNER und TEMP-ORDNER zeigen jetzt keinen sichtbaren, farblich unpassenden Kasten mehr, sondern den passenden Ausschnitt des Hintergrundbilds direkt hinter dem Text – gut lesbar und ohne Umrandung.
- Das Hintergrundbild in der Quelle-Karte läuft jetzt an jeder Stelle nahtlos in einem Stück durch, ohne sichtbaren Übergang zwischen Karte und restlichem Fenster.

### Wackeln beim Start behoben

- **Behoben:** Die Karte im Hauptbereich konnte beim Programmstart kurz sichtbar wackeln bzw. die Größe ändern. Das ist jetzt behoben.

### Kleinere Korrektur am Param-/Manifest-Editor

- Das Fenster zum Bearbeiten von `param.json`/`manifest.json` ist jetzt von Anfang an groß genug, sodass alle Knöpfe am unteren Rand sofort sichtbar sind, ohne das Fenster erst manuell zu vergrößern.

---

## v1.8.17 – 12.08.2026

### Hintergrundbild jetzt tatsächlich sichtbar

- Das in v1.8.16 eingeführte Hintergrundbild (Standard oder selbst gewählt) war bisher komplett unsichtbar, weil die Oberfläche es vollständig überdeckte.
- Jetzt ist es im Hauptbereich (rund um Quelle, Zielformat, Zielordner, Temp-Ordner) sichtbar, mit der gewohnten Deckkraft.

---

## v1.8.16 – 12.08.2026

### Eigenes Hintergrundbild wählbar

- Neuer Knopf **EINSTELLUNGEN** in der Titelleiste (neben DESIGN).
- Dort lässt sich ein beliebiges Bild als Hintergrund fürs Hauptfenster wählen (JPG, PNG, BMP, GIF, WEBP, TIFF usw.) – es wird automatisch in das passende Format umgewandelt, egal wie es ursprünglich vorliegt.
- Das Bild wird mit 30 % Deckkraft angezeigt, sofort und ohne Neustart, und bleibt auch nach einem Neustart des Programms erhalten.
- Über **Zurücksetzen** lässt sich jederzeit wieder der Standard-Hintergrund herstellen.

---

## v1.8.15 – 12.08.2026

### Fehlende param.json automatisch erstellen lassen

- Fehlt beim Erstellen von `.exfat`, `.ffpkg`, `.ffpfsc` oder `.ffpfs` die Datei `sce_sys/param.json` oder ist sie beschädigt, fragt das Programm jetzt: „Soll automatisch eine param.json dafür erstellt werden?“ – mit Ja/Nein.
- Bei **Ja** wird eine gültige param.json angelegt (die Titel-ID wird nach Möglichkeit aus dem Datei-/Ordnernamen erkannt, z. B. `PPSA04263`) und der Bau läuft normal weiter.
- Bei **Nein** bricht der Bau wie bisher mit einer klaren Meldung ab.

---

## v1.8.14 – 12.08.2026

### Nochmal schnellere Titel-Infos bei großen Spielen

- Bei sehr großen `.ffpfsc`-Dateien (viele tausend Dateien) erschienen die Titel-Infos bisher langsamer als bei kleineren Spielen. Das ist jetzt behoben – die Anzeige ist durchgängig schnell, egal wie viele Dateien das Spiel enthält.

### Schutz vor unvollständigen `.exfat`/`.ffpkg`-Dateien

- Fehlt in der Quelle die Datei `sce_sys/param.json` oder ist sie beschädigt, bricht die Erstellung von `.exfat`- und `.ffpkg`-Dateien jetzt sofort mit einer klaren Meldung ab, statt eine Datei zu erzeugen, die die PS5 anschließend nicht als gültigen Titel erkennt.

---

## v1.8.13 – 12.08.2026

### Schnellere Anzeige der Titel-Infos

- Wenn du dir die Infos zu einer `.ffpfsc`-Datei anzeigen lässt (Titel, Titel-ID, Version, Region), erscheinen diese jetzt spürbar schneller.
- Am angezeigten Inhalt ändert sich nichts – nur das Tempo.

---

## v1.8.12 – 11.08.2026

### Komplette englische Übersetzung

- Die Oberfläche ist jetzt durchgängig zweisprachig. Wenn du auf Englisch umschaltest, ist wirklich *alles* auf Englisch – auch alle Dialoge, Zusatzfenster und Meldungen. Vorher war nur ein Teil übersetzt.
- Sieben alte Werkzeuge, die über keinen Knopf mehr erreichbar waren, wurden entfernt. Am Funktionsumfang der acht Hauptaufgaben und der übrigen Werkzeuge ändert sich dadurch nichts.

---

## v1.8.11 – 10.08.2026

### Keine automatische Berichtsdatei mehr

- Nach einer Konvertierung wird keine zusätzliche `.json`-Berichtsdatei mehr im Zielordner abgelegt.
- Es erscheint nur noch die Meldung „Vorgang erfolgreich abgeschlossen!“.

---

## v1.8.10 – 10.08.2026

### Wichtiger Fehler bei der Grundkonvertierung behoben

- **Behoben:** Bei Aufgabe 1 (Dump-Ordner → `.ffpfsc`/`.ffpfs`) hatte die erzeugte Datei eine zusätzliche, ungewollte innere Verpackungsebene. Die Dateien haben jetzt denselben Aufbau wie bekannt funktionierende Referenzdateien. *(Eine endgültige Bestätigung auf echter Hardware steht noch aus.)*
- **Neu:** `.exfat`-Dateien werden nach dem Erstellen zusätzlich auf Vollständigkeit geprüft – unvollständige Dateien werden nicht mehr übernommen.
- **Verbessert:** `.ffpfs`-Dateien lassen sich jetzt in allen Aufgaben als Quelle verwenden, nicht mehr nur zum Prüfen.

---

## v1.8.9 – 10.08.2026

### Vollständigkeitsprüfung für `.ffpkg`-Dateien

- Nach dem Erstellen einer `.ffpkg`-Datei wird jetzt geprüft, ob wirklich alle Dateien aus dem Quellordner enthalten sind.
- Das hilft besonders bei Ordnern mit sehr vielen kleinen Dateien: Eine unvollständige Datei wird automatisch verworfen statt fälschlich als fertig übernommen.

---

## v1.8.8 – 10.08.2026

### Design-Wechsel mehrfach hintereinander möglich

- Du kannst das Design jetzt auch mehrmals nacheinander wechseln und anwenden, ohne dass der automatische Neustart beim zweiten Mal fehlschlägt.

---

## v1.8.7 – 10.08.2026

### Störende Meldung beim Neustart reduziert

- Die harmlose Meldung „Failed to remove temporary directory“ nach einem Design-Wechsel tritt jetzt seltener auf.
- Falls sie doch erscheint, kannst du sie gefahrlos mit OK bestätigen – das Programm funktioniert normal weiter.

---

## v1.8.6 – 09.08.2026

### Automatischer Neustart robuster gemacht

- Der Neustart nach einem Design-Wechsel ist jetzt zuverlässiger und stürzt nicht mehr durch zeitliche Überschneidungen ab.

---

## v1.8.5 – 09.08.2026

### Absturz beim Programmstart behoben

- **Behoben:** Die Windows-Version (`.exe`) stürzte direkt beim Start ab, sobald „Ziehen & Ablegen“ (Drag & Drop) aktiv wurde.
- Das Ziehen von Ordnern in die Felder für Quelle/Ziel/Temp funktioniert jetzt auch in der `.exe`.

---

## v1.8.4 – 09.08.2026

### Absturz nach Design-Wechsel vollständig behoben

- Der automatische Neustart nach einem Design-Wechsel funktioniert jetzt auch in der Windows-`.exe` zuverlässig und ohne Fehlermeldungen. *(Korrigiert einen unvollständigen ersten Behebungsversuch aus v1.8.2/v1.8.3.)*

---

## v1.8.2 – 09.08.2026

### Design wird jetzt überall korrekt angezeigt

- Nach dem Anwenden eines neuen Designs startet das Programm automatisch neu, damit das gewählte Farbschema wirklich in allen Fenstern korrekt erscheint.
- Läuft gerade eine Aufgabe, wird der Neustart bis nach deren Abschluss zurückgestellt – eine laufende Konvertierung wird nie unterbrochen.

---

## v1.8.1 – 09.08.2026

### Überarbeitete Farbdesigns und aufgeräumte Titelleiste

- Alle drei Farbdesigns (Hell, Mittel, Dunkel) haben jetzt sichtbare Kontraste – Karten, Buttons und Listen sind in jeder Variante gut lesbar.
- **Behoben:** Beim Überfahren mancher Buttons mit der Maus war der Text vorher unsichtbar (weiß auf hell).
- Dropdown-Listen und Tabellen passen sich jetzt ebenfalls dem gewählten Design an.
- Die Titelleiste zeigt nur noch aktiv genutzte Werkzeuge.

---

## v1.8.0 – 09.08.2026

### Großes Funktions-Update: Aus dem Konverter wird eine Werkzeug-Suite

Diese Version ergänzt viele neue Werkzeuge rund um die acht Hauptaufgaben, ohne die bewährte Konvertierung zu verändern. Neu unter anderem:

- **PKG-Merger** – geteilte Pakete wieder zusammenfügen
- **Param-/Manifest-Editor** – Metadaten bearbeiten (`param.json`/`manifest.json`)
- **Bibliothek** – mehrere Ordner durchsuchen, mit Cover-Anzeige
- **Diagnosebericht** – erzeugt einen Bericht zu Version/System/Log (Zugangsdaten werden geschwärzt)
- **Klog & ShadowMount+** – Werkzeuge für die PS5-Kommunikation
- **Deutsch/Englisch-Umschaltung** (Grundgerüst)
- **Neues Format `.ffpfs`** (unkomprimierte Variante)
- **Ziehen & Ablegen** (Drag & Drop), CLI-Modus, wählbare Kompressionsstufe, einstellbare Worker-Anzahl, Tastenkürzel

Außerdem behoben: mehrere Programmabstürze in Bibliothek, Diagnosebericht und PKG-Merger sowie eine Fortschrittsanzeige, die bei Aufgabe 1 nahe 95 % einzufrieren schien.

---

## v1.7.76 bis v1.7.90 – Zuverlässige `.ffpkg`-Erstellung

Diese Versionsreihe drehte sich vor allem darum, das Erstellen von `.ffpkg`-Dateien schrittweise **fehlerfrei und zuverlässig** zu machen. Für dich als Nutzer zählt vor allem das Ergebnis:

- Eine `.ffpkg`-Datei wird erst dann als fertig übernommen, wenn sie eine vollständige Prüfung bestanden hat. Fehlerhafte oder unvollständige Dateien werden automatisch verworfen statt ausgegeben.
- Frühere Abbrüche mit Meldungen wie „BAD MAGIC NUMBER“ oder beschädigte Dateien auf dem Ziellaufwerk gehören damit der Vergangenheit an.
- Die Fortschrittsanzeige während der `.ffpkg`-Erstellung zeigt jetzt den echten Fortschritt.
- Auch Ordner mit sehr vielen kleinen Dateien werden korrekt und vollständig verarbeitet.
- `.ffpkg` kann seit v1.7.84 nicht nur gelesen, sondern auch neu erzeugt werden.

*Die vielen Zwischenversionen (v1.7.76–v1.7.90) waren nötig, weil jeder Schritt an echten Beispieldateien getestet und der nächste Fehler gezielt behoben wurde.*

---

## v1.0.1 bis v1.7.75 – Grundlagen

In dieser frühen Phase entstand das eigentliche Programm: die erste Programmstruktur, die Windows-Oberfläche und die Grundfunktionen zum Packen, Entpacken und Konvertieren von PS5-Dumps. Zu diesen frühen Ständen liegen keine lückenlosen Einzelnotizen mehr vor, deshalb sind sie hier nur zusammengefasst.

---

*Hinweis: Sehr technische Details (Bauprozess, interne Tests, Runtime-Versionen usw.) sind in diesem Changelog absichtlich weggelassen. Sie finden sich bei Bedarf in den ausführlichen Release Notes.*
