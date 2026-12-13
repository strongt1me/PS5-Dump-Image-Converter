# Lizenzen mitgelieferter Fremdkomponenten

Diese Datei führt die Komponenten auf, die zusammen mit dem PS5 Dump & Image
Converter ausgeliefert und in die Windows-EXE eingebettet werden. Sie ist
Bestandteil jeder Weitergabe des Programms.

Das Programm selbst steht seit dem 07.10.2026 unter der GNU General Public
License, Version 3 oder (nach Wahl) jeder späteren Fassung (GPL-3.0-or-later);
der unveränderte Lizenztext steht in der Datei [LICENSE](LICENSE), die
ebenfalls jeder Weitergabe beiliegt. Fassungen bis einschließlich v1.9.64 wurden
unter der MIT-Lizenz veröffentlicht. Für die hier aufgeführten Komponenten gelten
ihre eigenen Lizenzen.

Weitere im Programm verwendete oder verlinkte Projekte sind im Fenster **CREDITS**
sowie im Abschnitt „Referenzen" der [README.md](README.md) aufgeführt. Für Werkzeuge,
die nicht mitgeliefert, sondern nur heruntergeladen oder verlinkt werden, gelten die
Bedingungen der jeweiligen Anbieter.

> **Zur Herkunft der Namen:** Die unten genannten Autorinnen und Autoren stammen aus
> den Dateien selbst – aus Copyright-Zeilen, Credit-Bannern und Projektadressen, die
> im jeweiligen Payload hinterlegt sind – oder aus der Dokumentation des Projekts.
> Wo sich kein Beleg finden ließ, steht das Projekt ohne Zuordnung. Lieber eine
> Lücke als eine falsche Zuschreibung; Hinweise auf fehlende Nennungen sind
> ausdrücklich willkommen.

---

## Payloads im Ordner `helloworld/`

Alle Dateien werden unverändert in der Form weitergegeben, in der ihre Autoren sie
veröffentlicht haben. Es gelten deren jeweilige Lizenzbedingungen. Wer einzelne
Payloads weiterverteilt, sollte die Bedingungen des jeweiligen Projekts prüfen.

Den Wortlaut der GNU General Public License 3.0 enthält
`helloworld/LICENSE-GPL-3.0.txt` – der unveränderte Text der Free Software
Foundation. Er gilt für die Zeilen unten, die GPL-3.0 oder GPL-3.0-or-later
nennen: PS5 PKG Manager, ActRemoteLink (Agent und PIN-Anzeige), OnionHEN, DPI v2 (OnionHEN-Plugin),
unjail-ps5app-payload, Prospero Manager, WebKit Autoloader (Installer), CheatRunner,
BackPork, shsrv, gdbsrv, MemDBG, ps5-hwinfo, ps5-syslang, ps5-unified-autoloader, PoorDS4,
garlic-worker, PS5 Cooling & System Center – Pro und Home Hider (mit der eingebauten LiveShell Engine),
seit dem 03.12.2026 auch kstuff-ng, PS5 Disk Space Analyzer, PS5Save, PrefBar, der PS5-Helfer von Orbit Play,
LiveShell, PS5 Web Browser Fullscreen, ps5-smbd (eigener Code), ps5-homeassistant, ps5-exporter und etaHEN.
Wo der Quelltext des jeweiligen Projekts zu finden ist, steht in seiner Zeile. Eine Ausnahme ist OnionHEN: Sein Quelltext ist beim Autor seit dem 07.12.2026 nicht mehr veröffentlicht (siehe dort).

Für aria2 gilt die GNU General Public License 2.0; ihren Wortlaut – der Text aus dem Projekt,
unverändert – enthält `helloworld/LICENSE-GPL-2.0.txt`. Für SMPlusGui, den Lapy JB Daemon und
WelcomeHubActivator gilt die MIT-Lizenz, ebenso für die Hermes-Teile in PS5 Web Browser Fullscreen; ihre
Texte stehen unten, wie bei zftpd. ps-patch-system steht unter der Apache License 2.0; ihren Wortlaut –
der Text aus dem Projekt, unverändert – enthält `helloworld/LICENSE-Apache-2.0.txt`. ps5-smbd bringt
**libsmb2** (GNU Lesser General Public License 2.1 oder später; Wortlaut aus dem Projekt, unverändert, in
`helloworld/LICENSE-LGPL-2.1.txt`) und **libdcerpc** (BSD-2-Clause, Text unten) statisch eingebunden mit.
ps5-self-pager steht unter der Unlicense (gemeinfrei) und knüpft nichts an die Weitergabe.

| Datei | Projekt | Autor / Herkunft | Beleg |
| --- | --- | --- | --- |
| `ftpsrv-ps5_v0.22.elf` | ftpsrv | ps5-payload-dev | Projektadresse im ELF; Release v0.22 vom 08.11.2026 (SHA-256 gegen den Release-Anhang geprüft; beim Autor heißt die Datei „ftpsrv-ps5.elf“) |
| `ftpsrv-ps5_v1.16-ng-stable.elf` | ftpsrv-ng | John Törnblom & drakmor | Copyright- und Bannerzeile; `github.com/drakmor/ftpsrv` (Fork von `ps5-payload-dev/ftpsrv`, GPL-3.0), Release 1.16-ng-stable vom 20.09.2026 (SHA-256 gleich dem Digest des Release-Anhangs; beim Autor heißt die Datei „ftpsrv-ps5.elf“). Die frühere Fassung 1.15-ng liegt seit 26.11.2026 nicht mehr bei |
| `klogsrv-ps5_v0.9.elf` | klogsrv | John Törnblom | Copyright-Zeile im ELF |
| `websrv-ps5_v0.34.elf` | websrv | ps5-payload-dev | SDK-Adresse im ELF |
| `OffAct_v0.4.2.elf` | OffAct | ps5-payload-dev | Projektadresse im ELF; geladen aus dem Release v0.4.2 (die alte Datei hieß „v0.34" - dieses Tag gab es beim Autor nie, vermutlich ein Zahlendreher) |
| `ps5-app-dumper_v2.10.elf` | ps5-app-dumper | EchoStretch | `github.com/EchoStretch/ps5-app-dumper`, Release v2.10 (SHA-256 gegen den Release-Anhang geprüft); im ELF die Fußzeile der Weboberfläche „PS5 APP DUMPER · EchoStretch · GPL-3.0“ und `"version": "2.10"`; kein LICENSE im Repo |
| `np-fake-signin-v1.3.elf` | NP Fake Signin | earthonion | „NP Fake Signin (by earthonion)" |
| `garlic-savemgr_v2.0.4.elf` | GarlicSaves Save-Manager | earthonion | Sponsorenlink im ELF; Release v2.0.4 vom 04.12.2026 (SHA-256 `b2044181f43c3a5372796f56e2fffe866374b0523ecc985bc5edb9dcb488caf2` gleich dem Digest des Release-Anhangs, „v2.0.4“ in der Weboberfläche im ELF, Port 8082 unverändert; laut Notizen: v2.0.3 die Ordner-Verschlüsselung scheiterte nicht mehr mit „native is not defined“ und legt das PFS immer mit der erkannten Geometrie an, v2.0.4 Spielstand-Uploads bis 11 GiB und Browser-Uploads bis eine Stunde); davor Release v2.0.2 vom 27.11.2026 (in deren Datei stand „v2.0.2“, Port 8082 unverändert, gebaut mit clang 22.1.2; die Freigaben 2.0.1 und 2.0.2 haben keine Notizen, laut Tag-Vergleich v2.0…v2.0.2 (6 Commits): ZIP-Export entschlüsselter Spielstände mit verschachtelten Ordnern behoben (PR #33), Angaben in der Antwort auf einen Import werden maskiert), davor Release v2.0 vom 20.11.2026, laut Autor die erste stabile Fassung, von `github.com/earthonion/garlic-savemgr` (dort heißt die Datei „garlic-savemgr.elf“), SHA-256 gegen den GitHub-Digest geprüft. Neu gegenüber v1.15-beta23 laut Tag-Vergleich (7 Commits): Aufbewahrung `keep_last` für lokale und USB-Ziele, Sicherung der Spielstände von ProsperoEden (PPSA99008 und PPSA99016) und eine Korrektur für neuere Spiele, die importierte Spielstände als beschädigt ablehnten; `keep_last` und ProsperoEden stehen im ELF, Port 8082 unverändert. Bei v2.0 zeigte die Weboberfläche noch „v1.15-beta23“ an (vom Autor nicht angehoben, in der Datei der v2.0 gelesen), v2.0 war mit clang 18.1.8 gebaut (beta23: 22.1.2); in v2.0.2 steht „v2.0.2“ in der Weboberfläche. Auf `git.etawen.dev/earthonion/garlic-savemgr` liegt zur v2.0 eine gleich große Datei (1 865 720 Bytes, Inhalt nicht verglichen); mitgeliefert wird der GitHub-Bau. Davor v1.15-beta23 vom 11.11.2026 (PFS-Metadaten bleiben erhalten, Verschlüsselung des Arbeitsdienstes angeglichen) |
| `shadowmountplus_v1.7beta12.elf` | ShadowMount+ | drakmor; Dank an VoidWhisper, Gezine, earthonion, EchoStretch, owendswang (libsmb2) und John Törnblom | Bannerzeile im ELF; aus der Vorabfassung 1.7beta12 (SHA-256 gegen den Release-Anhang geprüft); enthält für SMB-Netzfreigaben **libsmb2** (LGPL-2.1; Lizenztext und Hinweise liegen dem Release-Zip unter `licenses/` bei); beim Autor heißt die Datei „shadowmountplus.elf” |
| `nanodns_v0.4.elf` | nanodns | drakmor | „(c) Drakmor" |
| `game-compressor_v1.1.1.elf` | PS5 Game Compressor | Juma Sayeh | „Built by Juma Sayeh“ im ELF (dazu „Tested by Osama Abualia“); `github.com/juma-sayeh/PS5-Game-Compressor`, dort kein LICENSE; „v1.1.1“ im ELF; die Fassung steht auf der Release-Seite des Projekts noch nicht (Stand 03.10.2026, dort zuletzt 1.0.4), die SHA-256 stimmt mit der SHA256SUMS der Fassung überein |
| `pldmgr_v0.6.6.elf` | PS5 Payload Manager | itsPLK | Projektadresse im ELF, innen „PLDMGR_VER:0.6.6“; `github.com/itsPLK/ps5-payload-manager`, Release v0.6.6 vom 05.12.2026 (laut Notizen: 0.6.6 nimmt die in 0.6.4 eingeführte Überwachung des eigenen Webservers wieder heraus – sie startete den Server auf manchen Konsolen alle paar Sekunden neu („Service Restored“, #190) –, DNS-Abfragen bleiben nach einem Fehler nicht mehr gestört, wenn der zweite DNS-Server 127.0.0.2 ist, wie bei NanoDNS üblich (#183); 0.6.5 eine kleine Schnittstelle `/api/v1/` für andere Payloads – eigene Updates prüfen und einspielen, installierte Payloads starten; abschaltbar mit der Einstellung „Payload API“ –, neue Kategorien Games, Files & Saves, Monitoring & Debugging; 0.6.4: wahlweise zum Startbildschirm nach dem Autoload, Ungarisch, ein unlesbarer Payload-Ordner leert die Liste nicht mehr, Payloads direkt nach elfldr im Autoload scheitern nicht mehr mit „0 bytes sent“, der eigene Webserver wird überwacht und neu gestartet); SHA-256 `43817f3d…de087e43` gleich dem Digest des Release-Anhangs und der Prüfsumme im itsPLK-Spiegel; Port 8084 und `/version` unverändert |
| `pkgmgr_v1.5.1.elf` | PS5 PKG Manager | itsPLK | `github.com/itsPLK/ps5-pkg-manager` im ELF (Titelzeile „PKG Manager v1.5.1 (914311f …)“); GPL-3.0 (LICENSE im Quellarchiv des Projekts); SHA-256 gegen den Release-Anhang geprüft; beim Autor heißt die Datei „pkg-manager_v1.5.1.elf“ |
| `actremotelink_agent_v2.0.elf` | ActRemoteLink (Agent) | francoataffarel; Dank an earthonion (np-fake-signin) | `github.com/francoataffarel/ActRemoteLink`, GPL-3.0-or-later (README des Projekts); Fassung aus `VERSION`; Bauten: `https://github.com/francoataffarel/ActRemoteLink/releases/download/v2.0/ActRemoteLink.zip`, Quelltext: Tag `v2.0` des Projekts |
| `actremotelink_pin_notify_v2.0.elf` | ActRemoteLink (PIN-Anzeige) | francoataffarel | dasselbe Projekt, dieselbe Lizenz und derselbe Download wie die Zeile darüber |
| `ps5debug-NG_v1.3.3.elf` | ps5debug-NG | Pharaoh2k; ursprünglicher Autor OSR (OpenSourcereR); laut README Dank an jogolden (ps4debug), Ctn und SiSTRo (ps5debug), EchoStretch und Sonic-Iso | „Coded by Pharaoh2k.“ und „ps5debug-NG by Pharaoh2k v1.3.3“ im ELF (bis 1.3.2 „Coded by OpenSourcereR“); geladen aus dem Release 1.3.3 vom 29.11.2026 (`github.com/Pharaoh2k/ps5debug-NG`, GPL-3.0, laut GitHub-Schnittstelle kein Fork); SHA-256 `f1e78d61…4531fb4c` gleich dem Digest des Release-Anhangs; 1.3.3 laut Notizen: Trennen löscht Hardware-Haltepunkte auch an einem laufenden Spiel, kein Absturz von SceShellCore beim sofortigen Wiederverbinden, eine gescheiterte Thread-Abfrage beendet die Sitzung nicht mehr; laut Quelltextvergleich kein geänderter Port (744 im Katalog) |
| `elfldr-ps5_v0.28.elf` | elfldr | ps5-payload-dev (John Törnblom) | Quelldateiname `elfldr.c` im ELF; geladen aus dem Release v0.28 (19.11.2026), SHA-256 gleich dem Digest des Release-Anhangs „elfldr-ps5.elf“ |
| `web-file-mgr-v1.16.elf` | PS5 Web File Manager | owendswang | „v1.16“ und die eigene Seite `http://127.0.0.1:8888/` im ELF; `github.com/owendswang/ps5-web-file-manager`, Release v1.16 vom 09.12.2026 (SHA-256 `ffbcb33767ff746a6a756b2b2835b27b08e58678b054cab6f46fcb0769f15471`; neu laut Notizen: 1.16 schnelleres Schreiben auf die interne Platte `/data/` bei älterer Firmware (laut Autor etwa 150 MB/s) und kleinere Korrekturen an Oberfläche und Hintergrund; 1.15b vom 07.12.2026 ntfs-3g 2026.11.23 (NTFS-Schreibvorgänge vor der Erfolgsmeldung abgeschlossen), schnellere Dateiliste, eine Rückfrage beim Herunterladen mehrerer Dateien, andere Partitionen werden nicht mehr für NTFS gehalten; 1.15 vom 26.11.2026: NTFS-USB-Laufwerke lesen, beschreiben und Pakete von dort installieren – dafür ist laut Quelltext die ntfs-3g-Bibliothek eingebunden –, PKG-Dateien bleiben nach dem Installieren nicht mehr gesperrt, fester Versatz für Firmware 10.20 im Vollbild-Teil; seit 1.14: FTP und WebDAV über „Manage Paths“, die Datei ist dadurch deutlich größer; Vollbild-Schalter nur PS5, beim Autor weiter als experimentell bezeichnet – auf Firmware 11.60 stürzt dabei laut Autor die ShellUI beim Zurückstellen ab; SHA-256 gegen den GitHub-Digest des Release-Anhangs geprüft; den dort zusätzlich angebotenen `wfm-7zip-helper` liefert das Programm nicht mit) |
| `webkit-autoloader-installer_v0.9.0.elf` | PS5 WebKit Autoloader (Installer) | itsPLK | „WebKit Autoloader v0.9.0“ im ELF; Original-Release v0.9.0 von itsPLK vom 07.12.2026 (GPL-3.0; neu laut Notizen: Wobkot 728f988, Relapse läuft ganz ohne Netz, Poops entfernt – Relapse ist der einzige Kernel-Exploit; enthält ps5-unified-autoloader v0.1.8 mit Payload Manager v0.6.6 und ps5-elfldr v0.28, beide Dateien im ELF benannt); SHA-256 `64a06c787918d2eb8822545e98a8a187dee3e3a21d5e2485c30512719300fdbe` gleich dem Digest des Release-Anhangs; die Datei heißt beim Autor genauso; davor v0.8.4 vom 23.11.2026 (Wobkot 452046e mit Relapse auch für Firmware 3.00 bis 4.51) |
| `ProsperoMgr_v1.2.1.elf` | Prospero Manager | notmaj0r | `github.com/notmaj0r/ProsperoMgr`, Release v1.2.1 vom 15.11.2026, GPL-3.0 (LICENSE im Quellarchiv); SHA-256 gegen den Release-Anhang geprüft; Neuerungen laut Notizen seit v1.2: Logos für Payloads und Repositories, klarere PKG-Installation (mehrere Pakete auf einmal wählen, Prüfschritt, Grundspiel zuerst), Spiele werden am Inhalt ihres Ordners erkannt, besseres Verhalten bei Netzwechsel; Port 7070 unverändert (README des Autors nachgesehen). Vorherige Datei (unversioniert, ohne Autorenzuordnung) war dieselbe Software in einer älteren Bauart - ersetzt. Achtung: `Phoenixx1202/ProsperoMgr` ist nur ein Fork von notmaj0r, nicht die Quelle. |
| `CheatRunner_v0.18.1.elf` | CheatRunner | maj0r | „CheatRunner v0.18.1 by maj0r“ im ELF; `github.com/notmaj0r/CheatRunner`, Release v0.18.1, GPL-3.0; SHA-256 gegen den Release-Anhang geprüft |
| `ps4mount_v0.8.0.elf` | PS4Mount | gasb07 | „PS4Mount 0.8.0” und die eigene Seite `http://127.0.0.1:8770/` im ELF; `github.com/gasb07/ps4mount`, Release v0.8.0 vom 13.11.2026, GPL-3.0-or-later (README und LICENSE im Quellarchiv des Projekts; Quelltext: Tag `v0.8.0`); das ELF verwendet das PS5 Payload SDK von John Törnblom (GPL-3.0-or-later), Schlüsseldaten aus LibOrbisPkg von maxton (LGPL-3.0) und SQLite (gemeinfrei); SHA-256 gegen den Release-Anhang geprüft (Neuerungen laut Notizen seit 0.7.3: PS4Mount verschiebt keine Pakete mehr, Spiele, Updates und Add-ons laufen aus dem Ordner, in dem sie liegen, früher geordnete Bibliotheken laufen weiter; Korrekturen bei Add-ons mit großer Kopie, beim Protokoll und bei einem Spiel auf zwei Laufwerken; Port 8770 unverändert, im ELF nachgesehen); beim Autor heißt die Datei „ps4mount.elf” |
| `neo-manager_v0.8.0.elf` | NeoEnabler | gasb07 | „NeoEnabler 0.8.0” (auch „build: NeoEnabler 0.8.0“ für `GET /status`) und die eigene Seite `http://127.0.0.1:8765/` im ELF; `github.com/gasb07/NeoEnabler`, Release v0.8.0 vom 08.12.2026 (SHA-256 `1004116f467bad96c75623f1992317cc55c6196db0cd72830a3a5369fa554852` gleich dem Digest des Release-Anhangs; laut Notizen: experimenteller 8-GB-Modus für Firmware 13.00 und 12.02, Zwischenspeicher für einen deutlich schnelleren Abgleich der Patches; Port 8765 unverändert), GPL-3.0 (LICENSE im Quellarchiv des Projekts); das ELF enthält die Laufzeit des PS5 Payload SDK von John Törnblom (GPL-3.0-or-later) und Teile von ps-patch-system (illusion, Apache-2.0); SHA-256 gegen den Release-Anhang geprüft; beim Autor heißt die Datei „neo-manager.elf”; braucht ps-patch-system, das vorher geladen sein muss; lädt beim Start die Spielpatches aus dem Projekt des Autors (`api.github.com`, `raw.githubusercontent.com`) und trägt sie in die Dateien von ps-patch-system ein (Sicherung unter `/data/neo-enabler/xml-backup/`) |
| `exfat2ampr.elf` | exFAT2AMPR | V-10 | `SPDX-License-Identifier: GPL-3.0-or-later` mit Zusatzbedingungen (NOTICE im Quelltext, eingebettet im ELF); `github.com/exFAT2AMPR/exfat2ampr`, Fassung 1.104 (keine Versionsnummer im Dateinamen; Fassung nur zur Laufzeit per `GET /api/state -> “version”` abrufbar); SHA-256 `ffc0956937077c29d7afdf60c9a01b62fa23034d2b50013608139b57f8b90d16`; enthält AMPR EMU 0.4.2.1 (Drakmor, GPL-3.0-or-later) eingebettet |
| `HomeHider_v2.1.0.elf` | Home Hider | Euphoric-Dev | „Home Hider“ und die eigene Seite `http://127.0.0.1:8090/` im ELF (`HOMEHIDER-ELF-VERSION=2.1.0`); `github.com/Euphoric-Dev/HomeHider`, Freigabe „HomeHider v2.1“ (Tag `RELEASE-V2.1`, 28.10.2026), GPL-3.0 (LICENSE im Projekt, Quelltext im Quellarchiv der Freigabe, `HomeHider.v2.1.source.zip`); SHA-256 `ba4e135e11a2528048b1b5c21c252fed450c59a156203ff765e7bbffb82265ac`, gleich dem Digest des Release-Anhangs; beim Autor heißt die Datei „HomeHider.elf“; ersetzt seit 26.11.2026 die Fassung 2.0.0. Enthält die **LiveShell Engine 1.5.2** von ZiZc3 (`github.com/ZiZc3/LiveShell`, GPL-3.0; Fassungsangabe im ELF der 2.1.0 gelesen; aufgebaut auf OnionHEN und dem PS5 Payload SDK von John Törnblom), die Home Hider für den Live-Hintergrund an den ELF-Loader übergibt (eigener Port 9050), sowie SQLite und stb (gemeinfrei). Schreibt in die Startbildschirm-Datenbank der Konsole (Sicherung vor jeder Änderung, laut Autor alles rückgängig zu machen); an der Konsole nicht nachgemessen |
| `kraken-mount_v0.4.5.elf` | Kraken Mount | quer3q | „kraken-mount/0.4.5“ und „Kraken Mount 0.4.5“ im ELF; `github.com/quer3q/kraken-mount`, Release v0.4.5 (10.12.2026), GPL-3.0-or-later (README und LICENSE im Projekt; laut GitHub-Schnittstelle kein Fork); SHA-256 `aa60afbca183c9f3636a5a381e570af0feab6bb6d371f9acddd1220e8640460f`, gleich dem Digest des Release-Anhangs und der `SHA256SUMS` des Autors; beim Autor heißt die Datei „kraken-mount.elf“. Bindet Spielordner (unverpackt, zstd, LZ4), Debug-FPKG-Dateien und seit 0.4.2 Abbilder (`.exfat`, `.ffpkg`, `.ffpfs`, `.ffpfsc`; nur lesend, geprüft mit den Lesern aus dem Repository von PS5 Dump Forge, quer3q, laut `Cargo.toml` auf dem Stand von v0.6.0) ohne Installation ein und bringt laut Release-Notizen ampr-emu-ng (quer3q, GPL-3.0-or-later; in 0.4.5 wie schon in 0.3.2, 0.4.0, 0.4.2, 0.4.3 und 0.4.4 die Fassung v0.5.1 (0.3.1 brachte v0.5.0 mit), im ELF byte-gleich der Freigabe des NG-Projekts nachgewiesen) mit, seit 0.3.0 außerdem dlc_emu 0.3 und pgo_stub 0.6 von drakmor (laut Release-Notizen und README; beide werden einem Spiel nur in die fakelib gelegt, wenn es keinen eigenen mitbringt); seit 0.3.2 prüft es beim Start auf GitHub, ob eine neuere Fassung erschienen ist, und kann sie über den ELF-Loader nachladen (laut Release-Notizen und README; im ELF `api/self_update`); seit 0.4.0 installiert es auf Wunsch FPKG-Spiele, Patches und DLC über den Installer der Konsole (laut README zusätzlich mit fpkg-enable und ppr-patch; den Installationsweg übernimmt es laut README aus Dump Forge von quer3q) und zeigt auf der Konsole installierte Spiele; seit 0.4.1 antwortet es auf der Konsole selbst (nur `127.0.0.1`) auch auf der Schnittstelle von ShadowMount+ (Port 10101, für Programme, die nur ShadowMount+ kennen); seit 0.4.3 regelt es auf Wunsch den Lüfter (Einstellung `fan_on`, ab Werk aus) und lässt ein auf der Konsole installiertes Spiel, dessen Paket einen eigenen AMPR-Emulator mitbringt, immer über ampr-emu-ng laufen (laut Release-Notizen); seit 0.4.4 durchsucht und verwaltet es im Reiter „Files“ die Ordner der Konsole (Ordner anlegen, umbenennen, kopieren, verschieben, entpacken, löschen; Systempfade und eingehängte Pfade lehnt es ab), schaltet Scan-Ordner einzeln (`include`, `scan_depth`) und kennt `web_ui` mit dem Wert `loopback` (nur der Browser der Konsole; laut Release-Notizen und README), die Weboberfläche steckt gzip-komprimiert im ELF; seit 0.4.5 erscheint es in der Prozessliste unter seinem eigenen Namen (statt als namenloses Payload), und ein nach dem Beenden eines Spiels hängen gebliebenes Aufräumen blockiert Starten, Beenden und Suche nicht mehr (laut Release-Notizen); Registrierung, fakelib-Überlagerung, Backports, das Einhängen von Abbildern und die Lüftersteuerung sind laut README aus ShadowMount+ von drakmor (GPL-3.0) übernommen; gebaut mit dem PS5 Payload SDK von John Törnblom (GPL-3.0-or-later). Braucht ein beendetes ShadowMount+ (seit 0.4.0 startet es ohne kstuff; ein fake-signiertes Spiel braucht kstuff weiter) |
| `ps5-dump-forge_v0.6.4.elf` | Dump Forge | quer3q | „Dump Forge v0.6.4“ (eingebettete Seite) und `github.com/quer3q/ps5-dump-forge` im ELF; Release v0.6.4 (12.12.2026), GPL-3.0-or-later (README und LICENSE im Projekt; laut GitHub-Schnittstelle kein Fork). **Eigener Bau (13.12.2026):** aus der Marke v0.6.4 mit ampr-emu-ng 0.5.3 statt 0.5.1 und dem PS5-Payload-SDK v0.50 neu gebaut, damit auch auf der Konsole erstellte Abbilder die neueste NG bekommen; SHA-256 `3a122291c7aad152ae503cc7b916ea20f54e69cb48673c2e9b0c8d6c83ee39c2` (20.582.256 Byte). Änderung, Quellen und Bauweg (GPL-3.0, entsprechender Quelltext) in `helloworld/ps5-dump-forge-0.6.4-ng0.5.3/` (`README.md`, `ng053.patch`); die Freigabe des Autors (SHA-256 `033ae5e174f536ca416ab74c3bd0142d80bcc275fe9f128eaaf5c0a166795883`, beim Autor „ps5-dump-forge-0.6.4-ps5.elf“) ist nicht mehr beigelegt. Wandelt PS5-Spielabbilder und -ordner um und bearbeitet sie (Abbild-Formate, Debug-FPKG, zstd- und LZ4-Packs); die Weboberfläche liegt auf Port 8095 und teilt ihn mit AnyPad PS5. Enthält laut `THIRD-PARTY-NOTICES.md` der 0.6.4 (seit 0.6.0 unverändert) die Paket-Bausteine von ps5upload (phantomptr, GPL-3.0, `vendor/`, v12.6.30) und die Laufzeit ampr-emu-ng (quer3q, GPL-3.0-or-later; in der Freigabe v0.5.1, im eigenen Bau hier v0.5.3, byte-gleich der Freigabe v0.5.3); die bis 0.5.7 beiliegende Laufzeit ampr_emu 0.4.2.1 von drakmor ist seit 0.6.0 entfallen. Seit 0.6.1 baut es auf Wunsch je Zusatzinhalt aus der `dlc_emu.ini` ein eigenes Paket, liest installierte Spiele auf der Konsole (nur lesend) und `.ffpfsc` anderer Werkzeuge (laut Release-Notizen). Neu in 0.6.2 laut Release-Notizen: der Bereich „Workbench“ (Dump-Prüfung, Vergleich zweier Spiele, Sprachen, Sony-Metadaten wiederherstellen, DLC-Pakete, Patch-`.pkg` auf das passende Basis-`.pkg` anwenden), ein FPKG folgt den Regeln von sdk-fpkg279-fix15 (ohne `fakelib/libScePlayGo.sprx` – nur in 0.6.2 –, `sce_sys/lem_notification.dat` und bei einem ungepackten Spiel ohne `ampr_emu.index`; `sdkVersion` 0 in der `param.json` wird aus der `eboot.bin` ergänzt), so viele PlayGo-Chunks im Paket, wie das Spiel nutzt, auf Wunsch ohne DLC-Emulator (`--strip-dlc-emu`), am Rechner als Vorgabe die Kompressionsstufe „smallest“. Neu in 0.6.3 laut Release-Notizen: Ein FPKG behält den PlayGo-Stub wieder (am 09.12.2026 in beide Richtungen gemessen), `.bin`-Programme im Hauptordner des Spiels werden wie die `eboot.bin` signiert, Sony-Metadaten eines DLC kommen aus dessen eigener Content-ID; laut Quelltext lässt ein Paket zudem die `Saved`-Ordner weg, die ein Unreal-Spiel beim Laufen anlegt. Neu in 0.6.4 laut Release-Notizen: Sony-Metadaten lassen sich auch aus einer Datei wiederherstellen (Versions-XML, Manifest oder `_sc.pkg`, bis 256 MiB), ein Standard-Zielordner in den Einstellungen, ein Spiel mit vielen leeren Dateien baut wieder ein Paket, ein Paket behält `versionFileUri` in der `param.json`, `.bin`-Programme im Hauptordner werden nie in zstd- oder LZ4-Packs gepackt, und der Prozess auf der PS5 heißt „ps5-dump-forge.elf“ statt „payload.elf“; den PlayGo-Stub behält ein Paket weiter (am 12.12.2026 gemessen). Mit der Befehlszeile der 0.6.2 gemessen (05.12.2026): Die beim Umwandeln eingesetzte `libSceAmpr.sprx` ist byte-gleich der ampr-emu-ng 0.5.1 im Programm (wie mit der 0.6.0 am 26.11.2026); ab 0.5.6 liegt jeder Freigabe ein `payloads.json` für den Payload Manager bei; weitere Hinweise (LZ4 unter BSD-2-Clause, HDE64) stehen in `THIRD-PARTY-NOTICES.md` des Projekts |
| `patchdl_0.3.15.elf` | PatchDL | Knutwurst | `SPDX-License-Identifier: GPL-3.0-or-later`; Copyright 2026 Knutwurst; `github.com/knutwurst/ps5-patchdl`, Fassung 0.3.15 (Release v0.3.15 vom 10.12.2026); SHA-256 `c992687dab04802df887213a745aa52035e62f31fa78f99b1b0dda1ac141c8ed`, gleich dem Digest des Release-Anhangs; laut Notizen 0.3.15 zeigt die Übersicht IP-Adresse und Port der Konsole, 0.3.14 bietet bei Spielen mit Zusatzinhalten eigener Daten (gleiche Title-ID) nur noch Updates des Spiels selbst an (laut Autor nicht erprobt), meldet einen zu vollen Spiel-Datenträger richtig und `/api/diag/<title id>` nennt auch die Einträge der App-Datenbank; seit 0.3.13 mit Zusatzbedingungen nach Abschnitt 7 der GPL (Datei NOTICE im Quelltext: Urheberhinweis in der Info-Box der Einstellungsseite, Kennzeichnung veränderter Fassungen); die Datei wird unverändert weitergegeben |
| `zftpd-ps5-v1.7.1.elf` | zftpd | seregonwar | Projektadresse, MIT-Lizenz (unten); „Version 1.7.1“ im ELF; SHA-256 gegen den Release-Anhang geprüft; neu in 1.7.1 laut Notizen: liegen gebliebene Pakete unter `/data/zftpd/pkg/` werden nach jedem Installationsausgang und beim Start (älter als sechs Stunden) entfernt, abgebrochene Web-Uploads werden gelöscht, `close()` wird nach `EINTR` nicht mehr wiederholt; Ports laut README unverändert (FTP auf der Konsole 2120, Weboberfläche fest 8888) |
| `zftpd-ps5-zhttp-v1.7.1.elf` | zftpd (zhttp-Variante) | seregonwar | Projektadresse, MIT-Lizenz (unten); „Version 1.7.1“ im ELF; SHA-256 gegen den Release-Anhang geprüft |
| `bdj_unpatch_1340.elf` | Y2JB-P2JB-bdj_unpatch | owendswang | im Fenster CREDITS verlinkt |
| `PIZZA-HEN-v2.00.elf` | PIZZA-HEN | – | kein Beleg in der Datei |
| `bfpilot_v0.5.0-multilang.elf` | BFpilot (mehrsprachige Fassung) | ItsBlurf (BFpilot contributors); Übersetzung: Projektinhaber | `github.com/ItsBlurf/BFpilot`, MIT-Lizenz (unten); mehrsprachige Fassung (Deutsch, Englisch, Französisch, Italienisch – kein Spanisch mehr), vom Projektinhaber übersetzt und selbst gebaut aus der Vorabfassung 0.5.0 des Autors (Freigabe v0.4.9 vom 24.10.2026, dort nur englisch) – also nicht der Release-Anhang, ihre SHA-256 (`1d24fad3…242fe8`) lässt sich gegen keinen Digest halten; „bfpilot-v0.5.0“ im ELF, Port 5905 unverändert; neu laut Notizen des Autors: SMB2/3-Freigaben, Pakete von SMB, Archivdienst mit AES-ZIP, SDK 0.45; davor 0.4.4-multilang (Herkunft nicht belegt) |
| `dump_installer_v1.07.elf` | Dump Installer | – | kein Beleg in der Datei |
| `kstuff_lite_v1.11_Beta_EchoStretch.elf` | kstuff lite (EchoStretch-Build) | EchoStretch | Release v1.11 von `github.com/EchoStretch/kstuff-lite` |
| `kstuff_v1.13-fpkg-dr-test5.elf` | kstuff (dr) | drakmor | „Welcome To Kstuff Lite 1.13-fpkg-dr-test5“ und „By sleirsgoevy“ im ELF; „dr“ = drakmor; Fassung vom Nutzer geliefert (07.10.2026, ersetzt die frühere „Beta4“, die innen „1.13-fpkg-dr-test4“ trug); öffentlich nicht nachprüfbar – die Freigaben von `github.com/drakmor/kstuff-lite` (Fork) enden bei 1.2-dr-test2, und `drakmor/kstuff` gibt es nicht |
| `ps5upload-13.1.29.elf` | PS5Upload | phantomptr | Eigenname `ps5upload`; Release v13.1.29 vom 11.12.2026 (SHA-256 `745acf8058655393d52f9d37195f9c962d86675ea4e17cfe67c399e43cf0930e` gleich dem Digest des Release-Anhangs, innen „13.1.29“ und „PS5UPLOAD_HELPER_VERSION=13.1.29“; laut Notizen: 13.1.29 Tailscale unterwegs fragt nach der Anmeldung statt die Mobilfunkadresse zu nehmen, Bibliotheken aktualisiert (laut Autor am Telefon nicht erprobt); 13.1.28 Controller von Freunden in Play Rooms funktionieren auf Firmware 4.03, auf 4.xx und 5.xx ein Ausweichweg (dort laut Autor nicht erprobt); 13.1.27 das Installationsfenster der PS5-Seite rollt und bleibt im Bild, ein umbenanntes PS4-Spiel hängt beim Installieren nicht mehr minutenlang bei 100 % (laut Autor an keiner PS5 erprobt), Maus und Tastatur am Telefon arbeiten wie echte, ein noch geprüftes App-Update wird beim Beenden nicht mehr installiert; 13.1.26 das Aufräumen hängt nicht mehr an Updates, die die PS5 nie löscht, Meldungen des Hilfsdienstes werden auf der PS5 angezeigt, eigene Zielordner beim Hochladen, die Seite der PS5 zeigt Fortschritt und Restzeit beim Installieren, Korrekturen an Touchpad und Tastatur am Telefon und an Spielständen (kein Wiederherstellen mehr in den Ordner eines anderen Benutzers) (mehrere Punkte laut Autor an keiner Konsole erprobt); 13.1.25 das Telefon als Touchpad und Tastatur der PS5, laufende Spiele lassen sich nicht deinstallieren, Tailscale-Schlüssel und PSN-Anmeldedaten sind über Dateizugriff nicht mehr lesbar, viele Korrekturen an Payload-Seite und Dateien (mehrere Punkte laut Autor an keiner Konsole erprobt); 13.1.24 neu gestaltete Payload-Seite, Spiele von einer Netzfreigabe über einen zweiten Rechner installieren, übrig gebliebene Einträge gelöschter Spiele aufräumen; 13.1.23 der Hilfsdienst bleibt nach dem Ruhemodus erreichbar, Game Hub eines Spiels öffnen, Meldung „Installed“ mit Open, Installieren über nexHEN, wenn der eigene Installer nicht startet; 13.1.22 schnellere Prüfung nach dem Hochladen, Laufwerken Namen geben, Spielstände nur zum Lesen ändern auf der PS5 nichts mehr, nexHEN im Payload-Katalog; 13.1.21 große Uploads auf exFAT-USB scheitern nicht mehr, automatische Sicherungen kopieren unveränderte Spielstände nicht erneut; 13.1.20 die Reiter Add-ons und Updates folgen einer Installation, Name auf der PS5 für Spiele auf einer Netzfreigabe (#1140), eigene Play-Rooms-Seite (#1166), Host startet den Hilfsdienst selbst (#1168), in der Weboberfläche Herunterladen, Prüfsummen, „Upload & install“, Spielnamen und Payload-Wiedergabelisten, unter Windows alle Laufwerke in Files und Doppelklick auf ein Payload sendet es an den Loader (#1173) (mehrere Punkte laut Autor an keiner Konsole erprobt); 13.1.19 „Close room“ in PS5Upload Play schließt den Raum auch mit Mitspielern und beendet Remote Play (#1169); 13.1.18 Tailscale verbindet wieder bei einem Exit-Node im Tailnet (#1055), kein Austausch des elfldr, solange ein Spiel läuft, Installieren von USB markiert installierte Pakete zuverlässig, mehr der App in der Weboberfläche (Docker); 13.1.17 neueste Dateien zuerst in der Dateiauswahl (#1159), beim Aktualisieren wartet die App, bis der alte Hilfsdienst wirklich beendet ist (er hält dafür bis zuletzt einen kleinen Port offen; ältere Hilfsdienste: 15 s Wartezeit, #903), PS4-Spielstände zeigen ihre letzte Änderung, ein mit Update gedumptes PS4-Spiel gilt als Spiel, „Leave out the backport (fakelib/)“ auch für Pakete; 13.1.16 Kopieren auf Freigaben ohne Groß-/Kleinschreibung verliert keine Datei mehr, sichereres Beenden und Ersetzen des Hilfsdienstes, Zusatzinhalte lassen sich auf der Spielseite von der PS5 löschen, Korrekturen an PS5Upload Play; 13.1.15 Raumcodes auf einer selbst betriebenen Beitrittsseite (#1150); 13.1.14 von Kraken Mount ab 0.4.2 eingehängte Abbilder sind spielbar (#1148), der Reiter Add-ons zeigt die auf der PS5 installierten Zusatzinhalte, Mitspieler über das Internet auch von einem Windows-PC mit WSL oder Hyper-V (#1146); 13.1.13 bis 13.1.11 Räume Schritt für Schritt, Quick Play statt eigener Benutzer je Mitspieler, bis 16 Zuschauer, Schutz des eigenen Profils, PS4-Mitspieler mit H.264; 13.1.12 automatische Sicherungen erfassen PS4-Spielstände wieder; 13.1.10 schnellere Installation direkt von einer Netzfreigabe (#1017), unfertige Uploads fortsetzen (#1120), Raumbeitritt mit Raumcode von überall; 13.1.9 „Stream & Install“ über den USB-Adapter lädt keine Teile doppelt (#986), Duplikate: Auswahl, welche Kopie bleibt (#1096); 13.1.8 PS4-Spielstand-Exporte gelten nicht mehr als Spiele (#1096), mehrere Pakete auf einmal installieren (#1121), gebaute Pakete starten nicht mehr mit 0x80a4000c, Unreal-Spiele ohne `Saved`-Ordner im Paket; 13.1.7 Spielstand auf eine andere PS5 kopieren klappt immer (#1101), Save Data nennt Spielstände geteilter Ausgaben (#1119), die PS5-Seite durchsucht jedes Laufwerk (#1096) (viele Punkte laut Autor an keiner Konsole erprobt); 13.1.6 ein Download auf die PS5 läuft in Stücken über bis zu vier Verbindungen und setzt nach einem Abbruch fort, prüft HTTPS-Zertifikate und fragt bei einer nicht auflösbaren Adresse einen öffentlichen DNS-Server (braucht den neuen Hilfsdienst), OnionHEN und ps5-mvfg in der Payload-Liste, eine Warnung vor zwei Homebrew-Enablern zugleich, 64 MB Vorrat beim Installieren über den USB-Adapter (#986), Minion „Install all DLC“ und Backports nicht mehr als Update (#1096) (mehrere Punkte laut Autor an keiner Konsole erprobt); 13.1.5 das Kopieren eines Spielstands auf eine andere PS5 geht wieder (#1101, braucht den neuen Hilfsdienst auf der Ziel-PS5, laut Autor auf Firmware 13.60 erprobt); 13.1.4 eine von der PS5 abgelehnte Schreibaktion nennt im Protokoll des Hilfsdienstes Ordner und Grund (#1101); 13.1.3 App und Seite der PS5 lesen eine Spielbibliothek gleich (auch geteilte `.7z`/`.zip`), Updates und Backports als Patch-Pakete erscheinen auf der Seite der PS5 als Update ihres Spiels (#1096), Minion installiert von jeder Art Server und von USB ohne vorheriges Kopieren (#1073), große PS5-Spiele scheitern bei „Stream & Install“ nicht mehr nach 15 Minuten (#1098); 13.1.2 ein Update oder ein unlesbares Paket gilt nicht mehr als zweite Kopie des Spiels (#1093), aus einem Ordner angemeldete Spiele starten nach einem Neustart der PS5 wieder (#1084), neuere Bibliotheken für zstd (mit Sicherheitskorrektur), xz und 7z, Einstellungen und Protokolle des Hilfsdienstes sind für andere Apps nicht mehr beschreibbar (mehrere Punkte laut Autor an keiner Konsole oder Netzfreigabe erprobt); 13.1.0 Internet-Räume brauchen PS5Upload ab 13.0.17, Minion zeigt alle Spiele in einem Raster und installiert direkt von Netzfreigaben, dazu SFTP-, FTP(S)- und WebDAV-Server, App, Seite der PS5 und andere Geräte sehen gegenseitig, wer installiert oder kopiert, und blockieren sich nicht mehr, die eigenen Bibliotheken eines Spiels (`fakelib`) lassen sich auf seiner Seite abschalten (#1064), „Stream & Install“ über den USB-Adapter wieder schnell (#986), Umwandeln: Spiele, die am Titelbild stehen blieben, bekommen alle Teile angemeldet, „Sign in“ holt np-fake-signin selbst, RAR-Leser libarchive 3.8.11 (Hilfsdienst danach erneut senden); 13.1.1 Uploads gehen wieder über den USB-Adapter, wenn die App es sagt, „Another install is running“ ohne laufende Installation behoben (#1080), die Meldung nennt, wer installiert, drei klare Einstellungen für die Bibliotheken eines Backports und ein Vorschlag nach einem Absturz (#1064) (mehrere Punkte beider Fassungen laut Autor an keiner Konsole erprobt); 13.0.21 die kstuff-Fassungen im Payload-Katalog einheitlich benannt und neutral beschrieben, ein aus seinem Paket installiertes PS5Upload Play wird erkannt, PS5-Pakete mit einer Title-ID ohne PPSA gelten nach der Installation als installiert, Fortschritt beim Laden von Clips (#1062), die Installationswarteschlange nennt den Installationsort der PS5 (#1065), ein früher geladenes kstuff wird an den Zeilen im Protokoll der Konsole erkannt, Fehlerberichte sagen, wie ein Spiel endete und ob der Hilfsdienst dessen `fakelib` eingesetzt hat (#1064), Lichtleiste und Vibration eines später verbundenen DualSense in Play (#1013, #1009), unter Linux weniger Hänger in Play bei 1080p (#996); 13.0.22 große Uploads warten am Ende nicht mehr minutenlang auf die Prüfung auf der PS5, am USB-Netzwerkadapter ab Werk 128-KiB-Übertragungen auf RTL8157 und RTL8159, ein Schalter „Maximum speed“ (experimentell) und vorsichtigere 16K-Pakete, „Stream & Install“ über den Adapter deutlich schneller (alles #986), Installationen von Links, die die PS5 nicht selbst laden kann, laufen über den Rechner, „Stream & Install“ endet nach 15 Minuten ohne neue Daten mit einer Meldung statt zu hängen (#1060) (mehrere Punkte beider Fassungen laut Autor an keiner Konsole erprobt); 13.0.14 Fehlerberichte nennen, warum die PS5 eine Übertragungsverbindung beendet hat (#986); 13.0.15 jede Dateiauswahl merkt sich ihren Ordner (#1040), ein USB-Netzwerkadapter mit nicht unterstütztem Chip wird benannt, PS5Upload Play koppelt mit PS5Upload in Docker, „Back up now“ sagt, worauf es noch wartet (#1039), ein Paket in einen schreibgeschützten Ordner nennt den Ordner; 13.0.16 die Installationswarteschlange nennt den freien Platz jedes Laufwerks (#1042), das Schließen des Fensters lässt PS5Upload wieder in der Menüleiste bzw. im Tray laufen; 13.0.17 Fehlerberichte füllen beim Senden an GitHub die richtigen Felder (#1053), eine Installation, die die PS5 mangels Speicher ablehnt, sagt es und nennt Einstellungen › Speicher › Installationsort (#1050), ein USB-Netzwerkadapter fällt nicht mehr wegen einer zu großen Einstellungskopie auf den eigenen Port der PS5 zurück (#986), das Kopieren großer Dateien auf ein exFAT-USB-Laufwerk soll seine Geschwindigkeit halten (#1049), das Hinzufügen einer Konsole startet nicht mehr deren komplette Sicherung (#1047), Rumble erreicht einen DualSense in der PC-App (#1009), eigene Tailscale-Relay-Server gehen auch nur mit Namen (#1044); 13.0.18 die App wechselt zu Tailscale, sobald die PS5 zu Hause nicht mehr antwortet, und Remote Play koppelt auch darüber (#1055); 13.0.19 Tastatur und Maus lassen sich aus einem Stream immer zurückholen (Strg+Alt oder Esc halten), PS5Upload Play gibt es auch als .pkg (Fake-Paket), „Join“ zeigt eine echte Raumseite, private Räume erscheinen als gesperrte Karten (mehrere Punkte laut Autor an keiner Konsole erprobt); 13.0.20 kstuff-ng (kstuff-Fassung für Firmware 1.00 bis 13.60, Beta, Fake-Paket-Installation auf 12.00 bis 13.60) steht im Payload-Katalog bei den anderen kstuff-Fassungen und der Hinweis bei Abbildern nennt die Abhängigkeit der Einhängegeschwindigkeit vom kstuff, Play erkennt eine von der PS5 vergessene Kopplung und bietet „Pair again“ an (#1009), die Tailscale-Prüfung fragt Hilfsdienst und Remote Play wirklich ab und die App trägt sich beim Verbinden zu Hause in die Tailscale-Liste der PS5 ein (#1055), unter Linux bleibt die Hardware-Dekodierung nach einem einzelnen Absturz an und das Fenster lädt sich nach einem Absturz des Darstellungsprozesses selbst neu (#996), eine PS5 lässt sich im Reiter und in „Manage PS5s“ umbenennen (#1061), Fehlerberichte zu einer mittendrin abgebrochenen Stream-Installation sagen mehr (#1060), Play zeigt, als welcher PS5-Benutzer gestreamt wird, und koppelt einen zweiten Benutzer (#1041), am USB-Ethernet-Adapter empfängt die PS5 auf zwei Threads (neue Einstellungen für Übertragungsgröße, Paketgröße 16K und das frühere Empfangsverfahren) und „Stream & Install“ läuft auch über den Adapter, was den neuen Hilfsdienst braucht, also nach dem Aktualisieren erneut senden (#986), Rooms mit den Reitern Public und Private (mehrere Punkte laut Autor an keiner Konsole erprobt); 13.0.8 und 13.0.9 Fehlerberichte zu DualSense, Decoder und Netzfreigaben, Minion listet Backport-Pakete in Backport-Ordnern (#1001); 13.0.10 „Skip files already there (fast)“ überspringt wieder, ein anderes Payload beendet den Hilfsdienst nicht mehr; 13.0.11 Vorabfassung; 13.0.12 die PS5 lädt einen Link selbst herunter, ein backportiertes Spiel mit eigener Bibliothek bekommt sie nicht mehr von PS5Upload, wenn ShadowMount+ sie abgeschaltet hat (#1018); 13.0.13 der USB-Netzwerkadapter wieder mit 8 Empfangspuffern (#986); 13.0.6 App, Weboberfläche und Seiten für Mitspieler öffnen in der Sprache des Geräts, PS5Upload Play merkt einen abgeschalteten Rechner binnen Sekunden, der Stream-Schlüssel von „Go live“ ist für andere Benutzer des Rechners nicht mehr sichtbar; 13.0.7 „Leave“ in Play Together gibt den Platz sofort frei, weniger Bildaussetzer in Remote Play bei 1080p60 (#996), Trigger-Effekte des DualSense kommen nach einem kurzen Abbruch zurück, beim Senden des Hilfsdienstes keine zweite Verbindung zum ELF-Loader (Port 9021, #1006); 13.0.3 Exporte nur noch in den gewählten Ordner, `rm -r` und `chmod -R` gehen nicht mehr in eingehängte Spielstände oder Abbilder, „Set up Play“ wartet beim Offline-Anmelden den Neustart ab, schnellere Prüfung nach dem Entpacken in einen Ordner (#991), Korrekturen an PS5Upload Play; 13.0.4 Korrekturen aus einer weiteren Durchsicht des Codes (Raumpasswörter, Speichergrenze der Sofortwiedergabe, Uhrzeit setzen, importierte Wiedergabelisten schalten den Autoloader nicht mehr ein); 13.0.5 Remote Play lässt eine dauerhaft ausgelenkte Achse eines unbekannten Controllers als rechten Stick weg, Minion findet Updates und Zusatzinhalte bis zwölf Ordner tief (#1001), ein vollständig geschriebenes Paket bleibt erhalten, wenn eine Umwandlung bei der Prüfung stehen bleibt (#1002); 13.0.2 laut Notizen: in Play Rooms wird geprüft, wer schon mitgespielt hat, Raumname und Raum-Einstellungen bleiben, NFS-Freigaben lesen viel schneller (#992), Remote Play unter Linux in 1080p mit schnellerem Bildweg (#996), Installationen aus der Warteschlange überall abbrechbar, dazu Härtungen aus einer Durchsicht des Codes; Neuerungen laut Notizen seit 12.6.32: 12.6.33 die zwei Wege für Fake-Pakete (installieren mit dem neuesten kstuff bis Firmware 13.60 oder mit Kraken Mount einhängen) nebeneinander erklärt, 12.6.34 eigene Payload-Quellen (GitHub, Gitea, Forgejo) wieder da und zwei Spalten im Dateibrowser, 12.6.35 bis 12.6.37 Korrekturen an Feldern, laufenden Bauten und Uploads, Mitspieler über Firefox, VPN oder IPv6, 12.6.38 nach „Rebuild Database“ verschwundene Spiele zurückholen und passwortgeschützte RAR auf der PS5 entpacken, 12.6.39 ein Mitspieler kann das laufende Spiel nicht mehr über den PS5-Benutzer beenden, Deinstallieren auf Wunsch samt Spieldateien, ein abgelehnter Start startet das PS5-Menü nicht mehr neu, 12.6.40 bis 12.6.42 Vollbild und Startbildschirm-Symbol am Handy, „Go live“ über Docker, 12.6.43 Auswahl aus Archiven mit mehreren Paketen, große Cheat-Tabellen, Workshop baut kein Paket, das die PS5 nicht öffnen kann, 12.6.44 bis 12.6.46 Remote-Play-Ansicht für Fernseher, Ordnergrößen, Sicherungszeiten in Ortszeit, Platz nach dem Löschen eines frisch installierten Pakets, 13.0.0 Play Rooms und die PS5-App „PS5Upload Play“ (Mitspielen mit eigenem Controller), Minion-Warteschlange, Spielstandabgleich, USB-Adapter, neue Nutzungsbedingungen, 13.0.1 nur das Docker-Abbild der Weboberfläche; zuvor seit 12.6.30: 12.6.31 Name eines Fake-Pakets vor dem Installieren ändern, „Stream & install“ meldet eine fehlende Verbindung statt bei 0 % zu stehen, Entpack-Optionen für gepackte Spiele auch auf der Konsole, die App meldet einen veralteten Hilfsdienst, 12.6.32 richtiger freier Speicher unter „Files“, ein abgeschnittenes oder noch kopiertes Paket gilt nicht mehr als vollständig; zuvor seit 12.6.26: 12.6.27 PS4-Zusatzinhalte mit abweichender Title-ID werden installiert, lange Namen am Handy lesbar, „Server shutting down“ wird erklärt, 12.6.28 keine Warnung mehr für Fake-PS5-Spiele bis Firmware 13.60 (mit dem kstuff vom November 2026), Sicherungszeiten in Ortszeit, Spielstände von EglantinePS5 werden mitgesichert, 12.6.29 die Warnung für Fake-Spiele entfällt ganz, mehrere Korrekturen an Sicherungen und Cheats, der SDK Changer schreibt nicht mehr über das Dateiende, 12.6.30 Dateien am Handy (Zurück, kompakte Leiste, Auswahl per langem Drücken), Play Together auf dem Fernseher, gepackte Spiele werden beim Umwandeln in ein .pkg wieder entpackt, aktualisierte PS4-Spiele zeigen ihre echte Fassung; zuvor seit 12.6.24: 12.6.25 FTP-Downloads setzen nach einem Abbruch mitten in der Datei fort, schnelleres Beenden bei Server-Ordnern, Sicherheitsaktualisierungen der SSH- und der Cookie-Bibliothek, 12.6.26 Cheats für PS4-Spiele finden den Code des Spiels, Remote-Play-Einrichtung für eine PS5 ohne Hilfsdienst; zuvor seit 12.6.22: 12.6.23 „Zur Warteschlange“ streamt auch Pakete, klare Meldung, wenn Windows die Engine sperrt, eigene Payloads zuerst auf der Seite „On your PS5“, Spielstände auf einen anderen Benutzer auch bei Spielen mit wechselnden Speicherplatz-Namen, 12.6.24 Play-Together-Hinweis verschwindet nach höchstens 30 Sekunden, ein wartendes Paket startet mit „Stream & install“; zuvor seit 12.6.11: 12.6.12 (Vorabfassung) Datei aus einem Link direkt in einen PS5-Ordner speichern, das zu große Entpacken wird jetzt auch auf der Konsole abgelehnt, 12.6.13 fortgesetzte Uploads werden früher fertig und zwei gleichzeitig gesendete Hilfsdienste streiten nicht mehr (laut Autor an keiner Konsole erprobt), 12.6.14 (Vorabfassung) der Hilfsdienst startet auch bei doppeltem Senden, und das Deinstallieren eines von ShadowMount+ eingetragenen Spiels lässt dessen Einhängung in Ruhe, 12.6.15 eigener Play-Together-Server und ein Hilfsdienst, der sich selbst aktualisiert, 12.6.16 Sicherungen auf einer Netzwerkfreigabe zusätzlich auf einem PS5-Laufwerk und nach Benutzer geordnet, 12.6.17 (Vorabfassung) Schreiben in `/app_temp0` eines laufenden Spiels, 12.6.18 der Hilfsdienst wird nicht mehr von selbst ersetzt (laut Autor stürzten dabei zwei Konsolen ab, Ursache noch unbekannt), 12.6.19 Fortschritt und Fortsetzen von Sicherungen, Ordner auf der PS5 mitsichern, Entpacken in den geöffneten Ordner, 12.6.20 per Tailscale-Adresse hinzugefügte PS5 erscheint auch bei einer Engine auf einem anderen Rechner, 12.6.21 klarere AMPR-Auswahl beim Konvertieren (LZ4-Packs immer mit ampr_emu 0.4.2.1, zstd-Packs mit dem Emulator, der zstd liest), 12.6.22 die Prüfung nach dem Hochladen zeigt ihren Fortschritt und wird beim Fortsetzen nicht wiederholt; zuvor seit 12.5.1: 12.6.0 Sicherungsabgleich zwischen zwei PS5, Paket als Datei kopieren statt installieren (für Kraken Mount), Payloads kommen vom Nutzer (die App lädt sie nicht mehr selbst), 12.6.1 alle Laufwerke im Dateibrowser und ein Hinweis, wenn Kraken Mount älter als 0.2.1 ist, 12.6.2 (Vorabfassung) übersichtlichere Payload-Seite und der Hinweis, PS5-Fake-Pakete auf Firmware über 11.60 mit Kraken Mount einzuhängen, 12.6.3 vorhandenes Spiel auf der PS5 ersetzen, 12.6.4 Trophäen nach der Offline-Aktivierung und Korrekturen aus einer Prüfrunde, 12.6.5 Sicherungen auf einem PS5-Laufwerk und höhere Remote-Play-Bitrate, 12.6.7 (12.6.6 wurde nicht veröffentlicht) Paket als Datei an die PS5 senden, 12.6.8 Korrektur am Remote Play unter Linux, 12.6.9 (Vorabfassung) Gesamtprüfung von App, Engine und PS5-Hilfsdienst mit Korrekturen (Mausrad ändert keine Zahlenfelder mehr, Sicherungen, Remote Play, Cheats, Namen in älteren Kodierungen, Hochladen und Installieren), 12.6.10 (Vorabfassung) Bildrate auf Firmware 4.x und Korrekturen am Telefon, 12.6.11 Entpacken einer RAR, die nicht auf das Laufwerk passt, wird am Anfang abgelehnt (laut Autor an keiner Konsole erprobt); zuvor seit 12.4.12: 12.4.13 bis 12.4.23 (darunter Korrekturen an den Cheats, Play Together auch über IPv6, Payload-Quellen als Liste, PS5Upload von einer Konsole entfernen, zstd-Laufzeit ab 0.4.0 in neuen Packs), 12.5.1 großes Convert-Update (zstd-Packs mit ampr-emu-ng 0.4.1 für jedes PS5-Spiel, Packs in jedem Abbildformat, Umwandeln direkt aus Archiven, Abbild an Ort und Stelle ändern, Umwandeln auf der PS5 in Minion, Debug-Paket mit Kraken Mount einhängen statt installieren); davor seit 12.4.9: 12.4.10 sammelt Korrekturen aus einer Gesamtprüfung von App, Engine und PS5-Hilfsdienst (Dateiaktionen im geöffneten Ordner, Einhängen von Abbildern, Sicherungsdaten, beschädigte Pakete), 12.4.11 Remote Play und Hinweis zum Backport, 12.4.12 Sicherung auf einen anderen Benutzer wiederherstellen und Rückfrage beim Einhängen eines gepackten Spiels ohne ShadowMount+; zuvor 12.4.9, 12.4.8, 12.4.4 und die Reihe 12.4.5 bis 12.4.7 vom 10. und 11.11.2026, die der Autor jeweils am selben Tag abgelöst hat); wie 6.x bis 12.x mit dem Verbindungsprotokoll AVA1 (Port 9120 unverändert, Minion weiter auf 9180, Notizen der Freigaben 13.0.14 bis 13.1.29 und `payload/README.md` der v13.1.18 nachgesehen, keine neuen Dienstports), passt also zur PC-App ab 6.0; die PC-App 11.x meldet bei einem älteren Hilfsdienst auf der Konsole „Update the helper to play together“ (Notizen von 11.0.0) |
| `OnionHEN_v0.9.0.elf` | OnionHEN | aydencharles | Projektadresse im ELF (`github.com/aydencharles/onionHEN`); GPL-3.0 (LICENSE im Projekt, beim Einspielen gelesen). Seit dem 07.12.2026 ist das Projekt laut seinem README closed-source; Freigabe, Tag und Quelltext der v0.9.0 sind dort nicht mehr abrufbar (geprüft am 08.12.2026); aus dem Release v0.9.0 (stabile Fassung nach v0.9.0-beta1 und -beta2), SHA-256 gegen den Release-Anhang geprüft; beim Autor heißt die Datei „OnionHEN.elf“; die ältere v0.0.13 lag bis zum 22.11.2026 daneben und wird nicht mehr mitgeliefert |
| `dpiv2-13.60-1.00.elf` | DPI v2 (OnionHEN-Plugin) | OnionBuddies | „DPI v2“, „DPIV00001“ und Pfade unter `/data/OnionHEN/` im ELF; Quelltext `github.com/OnionBuddies/onionHEN-dpiv2-plugin`, GPL-3.0 (LICENSE im Projekt); beim Autor gibt es dazu keine Freigabe (keine Release-Anhänge) – die Datei hat der Nutzer geliefert, ihre SHA-256 lässt sich gegen nichts prüfen; ein Plugin für OnionHEN, das auf der Konsole im Ordner „/data/OnionHEN/plugins“ als „DPIV00001.elf“ liegt und von OnionHEN gestartet wird |
| `unjail-ps5app-payload.elf` | unjail-ps5app-payload | SvenGDK | GPL-3.0 (Lizenztext + Quellcode in `helloworld/unjail-ps5app-payload-1.2/`); aus dem Release v1.2 |
| `SMPlusGui_v1.0.1.elf` | SMPlusGui | KarnerF | „SMPlusGui by Karner“ im ELF; `github.com/KarnerF/SMPlusGui`, Release v1.0.1, MIT-Lizenz (unten); SHA-256 gegen den Release-Anhang geprüft |
| `ps5-backpork_v0.1.elf` | BackPork | BestPig; Dank an idlesauce | „Welcome To BackPork 0.1 By BestPig“ im ELF; `github.com/BestPig/BackPork`, Release 0.1, GPL-3.0; beim Autor heißt die Datei „ps5-backpork.elf“; SHA-256 gegen den Release-Anhang geprüft |
| `aria2-v1.37.0-3.elf` | aria2 für PS5 | Tatsuhiro Tsujikawa (aria2); PS5-Bau: owendswang | „Copyright (C) 2006, 2019 Tatsuhiro Tsujikawa“ im ELF; `github.com/owendswang/ps5-aria2` (GitHub-Fork von `aria2/aria2`), Release v1.37.0-3, GPL-2.0 (Wortlaut: `helloworld/LICENSE-GPL-2.0.txt`); SHA-256 gegen den Release-Anhang geprüft |
| `shsrv-ps5_v0.20.elf` | shsrv | ps5-payload-dev | `github.com/ps5-payload-dev/shsrv`, Release v0.20, GPL-3.0; kein Beleg im ELF selbst; beim Autor heißt die Datei „shsrv-ps5.elf“; SHA-256 gegen den Release-Anhang geprüft |
| `gdbsrv-ps5_v0.9.elf` | gdbsrv | John Törnblom (ps5-payload-dev) | „Copyright (C) 2025 John Törnblom“ im ELF; `github.com/ps5-payload-dev/gdbsrv`, Release v0.9, GPL-3.0; beim Autor heißt die Datei „gdbsrv-ps5.elf“; SHA-256 gegen den Release-Anhang geprüft |
| `MemDBG-ps5_nightly-20261112.elf` | MemDBG | seregonwar | „MemDBG by seregonwar“ im ELF; `github.com/seregonwar/MemDBG`, Freigabe nightly-20261112-g6e31144, GPL-3.0; beim Autor heißt die Datei „MemDBG-ps5.elf“; SHA-256 gegen den Release-Anhang geprüft |
| `ps5-self-pager-full-system_v1.2.elf` | ps5-self-pager (ganzes System) | idlesauce | `github.com/idlesauce/ps5-self-pager`, Release v1.2, Unlicense (gemeinfrei, ohne Bedingungen); kein Beleg im ELF selbst; beim Autor heißt die Datei „ps5-self-pager-full-system.elf“; SHA-256 gegen den Release-Anhang geprüft |
| `ps5-self-pager-game_v1.2.elf` | ps5-self-pager (Spiel) | idlesauce | dasselbe Projekt und dieselbe Lizenz wie die Zeile darüber; beim Autor heißt die Datei „ps5-self-pager-game.elf“ |
| `ps5-self-pager-shellcore_v1.2.elf` | ps5-self-pager (ShellCore) | idlesauce | dasselbe Projekt und dieselbe Lizenz wie oben; beim Autor heißt die Datei „ps5-self-pager-shellcore.elf“ |
| `ps5-self-pager-system-common-lib_v1.2.elf` | ps5-self-pager (Systembibliotheken) | idlesauce | dasselbe Projekt und dieselbe Lizenz wie oben; beim Autor heißt die Datei „ps5-self-pager-system-common-lib.elf“ |
| `ps5-hwinfo-sysinfo_v0.1.elf` | ps5-hwinfo (Systemdaten) | drakmor | `github.com/drakmor/ps5-hwinfo`, Release 0.1, GPL-3.0; kein Beleg im ELF selbst; beim Autor heißt die Datei „hwinfo_sysinfo.elf“; SHA-256 gegen den Release-Anhang geprüft |
| `ps5-hwinfo-bench_v0.1.elf` | ps5-hwinfo (Benchmark) | drakmor | dasselbe Projekt und dieselbe Lizenz wie die Zeile darüber; beim Autor heißt die Datei „hwinfo_bench.elf” |
| `byepervisor_reborn.elf` | Byepervisor Reborn | drakmor (Fork von PS5Dev) | Hypervisor-Exploit für FW 6.xx–13.60; `github.com/drakmor/Byepervisor-Reborn` (Fork von `PS5Dev/Byepervisor-Reborn`), GPL-3.0 (LICENSE im Projekt); kein Release vorhanden – Datei vom Nutzer eingebracht (15.10.2026); SHA-256 lässt sich gegen keinen Anhang prüfen |
| `lapy_jb_daemon-v1.2.elf` | PS5 Lapy JB Daemon | Arksama (Team PHU); Freigabe von itsPLK | `github.com/itsPLK/PS5-Lapy-JB-Daemon` (GitHub-Fork von `ArkSama/PS5-Lapy-JB-Daemon`, das selbst keine Freigabe hat), Release v1.2; MIT-Lizenz mit Bitte um Namensnennung (unten); kein Beleg im ELF selbst; SHA-256 gegen den Release-Anhang geprüft |
| `ps5-syslang-de-v0.4.elf` | ps5-syslang (Systemsprache Deutsch) | owendswang | `github.com/owendswang/ps5-syslang`, Release v0.4 (10.12.2026), GPL-3.0; kein Beleg im ELF selbst; SHA-256 `7a0902d34770b4ef1888b57e103bb7fe11d928b28b1255933c8dfac421ee80a8` gleich dem Digest des Release-Anhangs; neu laut Notizen: kehrt nach dem Sprachwechsel zum Startbildschirm zurück |
| `ps5-unified-autoloader-v0.1.8-eb06156.elf` | ps5-unified-autoloader | itsPLK | `github.com/itsPLK/ps5-unified-autoloader`, Release v0.1.8-eb06156 vom 07.12.2026, GPL-3.0; „ps5-autoloader v0.1.8“, „PLDMGR_VER:0.6.6“ und Adressen von itsPLK (Payload Manager) im ELF; SHA-256 `6396e3d4fd18c25dc2172b3550e6ff3dcd625f800b95295bf0b827a09c7069a1` gleich dem Digest des Release-Anhangs; die Freigabe hat keine Notizen, laut Tag-Vergleich zu v0.1.7-abc3b82 nur die Fassungsnummer und der eingebundene Payload Manager auf v0.6.6 angehoben |
| `PoorDS4_v0.2.0.elf` | PoorDS4 | ItsBlurf; baut auf Ghostcontrol von StonedModder auf | `github.com/ItsBlurf/PoorDS4` (laut NOTICE.md des Projekts ein GitHub-Fork von Ghostcontrol), Release v0.2.0 vom 21.10.2026 (ersetzt seit 26.11.2026 die Vorabfassung rc51), GPL-3.0 oder neuer; im ELF „[PoorDS4] version=0.2.0“, kein Autorenvermerk; beim Autor heißt die Datei „PoorDS4.elf“; SHA-256 `c5f257ca2bf2f95949d09f95dd6feb3353b2ad37e24c972d09fccc3beb11301c`, gleich dem Digest des Release-Anhangs und der `SHA256SUMS.txt` der Freigabe. Vor dem Laden eine laufende ältere Fassung mit der Beenden-Datei stoppen (Hinweis des Autors) |
| `PoorDS4-status_v0.2.0.elf` | PoorDS4 (Statusanzeige) | ItsBlurf | dasselbe Projekt, dieselbe Freigabe und dieselbe Lizenz wie die Zeile darüber; beim Autor heißt die Datei „PoorDS4-status.elf“; SHA-256 gegen den Release-Anhang geprüft |
| `PoorDS4-stop_v0.2.0.elf` | PoorDS4 (Beenden) | ItsBlurf | dasselbe Projekt, dieselbe Freigabe und dieselbe Lizenz wie oben; beim Autor heißt die Datei „PoorDS4-stop.elf“; SHA-256 gegen den Release-Anhang geprüft |
| `garlic-worker-ps5_2026-12-09.elf` | garlic-worker | earthonion | `github.com/earthonion/garlic-worker`, Freigabe v1.7.9 vom 09.12.2026 (SHA-256 `d538deae83e8c56e388446a90273e460b0125042cdab46d2e778a97ffae9ed83` gleich dem Digest des Release-Anhangs; laut Notizen: v1.7.9 Startfehler auf der PS5 durch zu frühes Protokollieren behoben, Protokoll-Plätze beginnen bei -1, damit `savedata_init()` den Loader-Deskriptor 0 nicht beschreibt; v1.7.8 Startkorrekturen für die PS5 (kein `fcntl` mehr, Protokoll-Empfänger erst nach der Startmeldung); v1.7.7 gleiche Protokollzeilen werden zusammengefasst und als Textstrom auf Port 9089 der PS5 ausgegeben (für nc/telnet, keine Weboberfläche); v1.7.6 mehrere Spielstände in einem Auftrag verschlüsseln, ein gemeinsames Ergebnisarchiv; davor v1.7.5 vom 05.12.2026; v1.7.4 einstellbar mehrere gleichzeitige HTTP-Arbeiter (`concurrentWorkers=1-8`, `httpConcurrentWorkers=1-8`, ab Werk eine Verbindung wie bisher), v1.7.5 Zustand gleichzeitiger HTTP-Arbeiter je Faden, kein gegenseitiges Überschreiben der Spielstand-Metadaten; v1.6.7 bis v1.7.2 ohne Notizen), davor Freigabe v1.6.6 vom 18.11.2026 (laut Notizen seit v1.5.9: v1.6.0 Copy-on-Write-Abbilder nach dem Füllen des flachen PFS mit genauer Geometrie und korrigierter Mount-Fertigstellung, v1.6.1 bis v1.6.6 chives.json und geschützte Metadaten in jedem Spielstand-Verzeichnis, Auswahl des passenden Spielstands bei Archiven mit mehreren Spielständen und kein doppeltes PS5IMAGE, PS5PARAM, PS5PARAM_SIZE und PS5KEY mehr beim Entschlüsseln (ältere Ausgaben bleiben lesbar); davor laut Quelltext-Vergleich v1.5.5 bis v1.5.9: Verschlüsselung der Spielstände angeglichen und PFS-Metadaten erhalten, Konto-ID in beiden Bytefolgen erhalten, PS5IMAGE und PS5KEY für Copy-on-Write-Spielstände beim Entschlüsseln ausgegeben; zuvor v1.5.5 vom 11.11.2026 (Korrektur bei Copy-on-Write-Verschlüsselung und PFS-Dateibesitzer), v1.5.4 vom 10.11.2026, v1.5.2 vom 09.11.2026 und „latest“ vom 30.10.2026, Build e0cbe2d), GPL-3.0; im ELF steht nur die Fassung („garlic-worker/v1.7.9“), kein Beleg für den Autor; beim Autor heißt die Datei „garlic-worker-ps5.elf“; SHA-256 gegen den Release-Anhang geprüft |
| `AnyPad-PS5-0.9.5-beta.elf` | AnyPad PS5 | elmonomalvad0 (früher als sinfiltros auf GitHub) | „0.9.5-beta“ und die eigene Seite `http://127.0.0.1:8095/` im ELF; seit Oktober 2026 auf Codeberg: `codeberg.org/elmonomalva0/Any-Pad-ps5`, Release v0.9.5-beta vom 14.10.2026 (das GitHub-Konto `sinfiltros` gibt es nicht mehr; die README nennt elmonomalvad0 als denselben Autor, und die dort erneut veröffentlichte v0.5.5-beta ist byte-gleich mit der früheren GitHub-Freigabe); GPL-3.0-or-later (README, LICENSE im Projekt); SHA-256 gegen die `.sha256`-Datei der Freigabe geprüft |
| `PS5_Cooling_System_Center_v2.11.0.elf` | PS5 Cooling & System Center – Pro | Projektinhaber (eigene Entwicklung, keine Fremdsoftware) | „PS5 Cooling & System Center - Pro 2.11.0“ und die eigene Seite `http://127.0.0.1:8086` im ELF; Release v2.11.0 vom 11.12.2026 (SHA-256 `e73ea130ad1026b4564f1d323e9623fe5498a8216b2b655edb089de253b5fc7e` gleich dem Digest des Release-Anhangs; neu laut Notizen: 2.11.0 Zugriffsrechte im Dateimanager ändern (auch für alles darin), der ganze Systembereich ist im Dateimanager änderbar mit deutlicher Warnung (gesperrt bleiben „/“, `/dev`, `/proc`, Verknüpfungen und nicht eingesteckte Laufwerke), an der Konsole mit Firmware 12.00 laut Notizen erprobt; 2.10.2 „Update now“ nennt vorher die Neuerungen der neuen Fassung, die Konsole meldet eine neue Fassung einmal links oben, „Update now“ steht auch im Options-Menü der Vollbild-App; 2.10.1 der Knopf „Update now“ sitzt unten links in der Seitenleiste, das Öffnen der Seite oder der Vollbild-App sucht selbst nach einer neuen Fassung (höchstens alle zehn Minuten, nur bei eingeschalteter Suche), die Seite „Cooling“ ist neu aufgeteilt; 2.10.0 AMPR EMU NG 0.5.3 und Kraken Mount 0.4.5 in der App, vor dem Start von Kraken Mount legt sie ihr neuestes NG nach `/data/krakenmount/ampr/`; 2.9.0 Bereich „Emulators“ (Emulatoren aus dem Katalog des ProsperoStore laden, starten, aktualisieren, löschen), deutlich schnellere Downloads bei gesperrten öffentlichen DNS-Servern, Dump Forge 0.6.3, 22 weitere Fehlercodes des Installers im Klartext; 2.8.0 Aktualisierung aus der App heraus (einmal am Tag Frage an GitHub, „Update now“ lädt die App und nur die schon installierten Kacheln, prüft jede Datei gegen die SHA-256 von GitHub und schickt die neue ELF an den Loader auf Port 9021; 2.8.0 selbst einmal von Hand einspielen), die Kreis-Taste im Browser der Konsole geht einen Schritt zurück, die Vollbild-App zeigt den Temperaturverlauf und Einstellungen je Spiel im Reiter Disc, Korrekturen an direkt bearbeiteten Abbildern, automatischen Sicherungen, Dumps auf USB und Ruhemodus; Auswerfen unverändert; 2.7.0 automatische Sicherung der Spielstände, wenn ein Spiel endet und sich die Daten geändert haben (ab Werk aus, „Keep per game“ 0 bis 100), Spielstände von ProsperoEden sichern, prüfen und wiederherstellen, die Liste zeigt die neuesten 100 Sicherungen, 224 Texte je Sprache aus 2.6.0 jetzt übersetzt; 2.6.0 AMPR EMU (NG) und AMPR-Index direkt in `.ffpkg`- und `.ffpfs`-Abbilder (mit `<Abbild>.undo` im selben Journalformat wie „Abbild bearbeiten“ dieses Programms), sonst in den Backport-Ordner `<Suchpfad>/backports/<Title-ID>`, Index gleich nach dem Installieren, `.ffpfs` lesbar, AMPR EMU NG 0.5.2 und Dump Forge 0.6.2 in der App; die Kacheln FAKE86921 und FAKE86922 aus der Freigabe neu kopieren); davor Release v2.5.4 vom 05.12.2026 (neu laut Notizen: 2.5.4 eine neuere Fassung eines Payloads ersetzt die vorhandene beim „Import from PC“ und beim Kopieren vom USB-Laufwerk auf den internen Speicher – mit Rückfrage, Größe und Datum beider Fassungen; die alte Datei bleibt ganz, bis die neue vollständig da ist –, FAT32-Laufwerke werden erkannt und Dateien ab 4 GiB vorher abgewiesen, ein zweites Speichern eines Payload-Profils kurz nach dem ersten verwirft das erste nicht mehr, erprobt auf einer Slim mit Firmware 12.00; die Kacheln FAKE86921 und FAKE86922 aus der Freigabe neu kopieren; 2.5.3 hält das Auswerfen eines USB-Laufwerks zurück, solange ein laufendes Spiel es eingehängt hat – ShadowMountPlus hängt es bei Spielen mit Fakelib oder Backport in deren Sandbox ein – und nennt das Spiel; ausgeworfen wird über ShadowMountPlus, nur ohne laufendes ShadowMountPlus wirft die App selbst aus; die Temperaturabfrage an USB-Laufwerke hängt an einem eigenen Schalter „USB-Laufwerkstemperatur“, ab Werk aus; 2.5.2 war am 04.12.2026 wenige Stunden online und wurde zurückgezogen, ihr Inhalt steckt in 2.5.3; 2.5.1 das Startprofil läuft etwa 5 s statt 25 s nach dem Start der App; 2.5.0 wirft USB-Laufwerke auch ohne laufendes ShadowMountPlus selbst aus – mit dessen Auswerf-Code (GPL-3.0) und denselben Prüfungen wie ShadowMountPlus 1.7beta12; abgelehnt wird, solange ein ShadowMountPlus läuft, das älter als 1.7beta10 ist oder nicht antwortet; während und eine Minute nach dem Auswerfen keine Temperaturabfrage an Laufwerke, Kraken Mount 0.4.4 sucht in der Zeit keine Laufwerke; 2.4.0 Übertemperaturschutz (ab Werk aus), Temperatur von USB-Laufwerken und der M.2-Erweiterung, Kraken Mount 0.4.4 in der App, die Kacheln von Kraken Mount und Dump Forge kommen wieder, wenn man sie selbst startet, Hinweis, wenn Kraken Mount den Port von ShadowMountPlus belegt; 2.4.1 Ruhemodus, Neu starten und Ausschalten gehen über das Ein/Aus-Menü der Konsole (mit ihrer Meldung und Abmelden), Ausschalten schaltet auch bei eingeschaltetem Ruhemodus ganz aus; 2.3.1 eine Fassung mit Korrekturen (Packen mit einem geprüften Profil geht wieder, PS4Mount lässt Spiele auf einem erweiterten Speicher in Ruhe, „Fake-Anmeldung zurücksetzen“ setzt wirklich zurück, Korrekturen an Vollbild-App, Installieren ohne Netzwerk und Spielständen); 2.3.2 der AMPR-Index eines Abbilds mit Packs sagt es sofort statt erst nach dem Einhängen, ein gescheiterter AMPR-Auftrag hinterlässt eine Protokollzeile; 2.1.0 DLC als eigene Pakete mit Dump Forge 0.6.1, Warteschlange beim Hochladen im Dateimanager, Kraken Mount 0.4.3 und Dump Forge 0.6.1 in der App (Kraken Mounts Reiter „Fan“ in der App-Kopie abgeschaltet), kein Lüfter-Vollgas beim Start während eines Spiels; 2.2.0 Pakete ohne Netzverbindung installieren, DLC nur mit Lizenz, zwei vollständige Prüfungen von Vollbild- und Browser-App; 2.3.0 Knopf zur Weboberfläche von Kraken Mount (Port 8097), die Medienkachel kommt nach dem Löschen wieder; 2.0.0: Profilvorschläge je Spiel aus gemessenen Sitzungen (Kühl/Leise, mit Übernehmen und Ausblenden, die App schaltet nie selbst um), Vorher-nachher-Vergleich eines Spielprofils, Zeit über dem Ziel und Lüftersprünge in der Spielzeit, Rückfrage vor dem Entfernen eines Spielprofils, Korrekturen an Browser- und Vollbild-Oberfläche; davor seit 1.96.1: 1.97.0 Dump Forge 0.6.0 und Kraken Mount 0.4.1 in der App (LZ4 nur noch mit AMPR EMU NG, die API der App-Kopie von Kraken Mount auf Port 18097), ein Absturz beim Auslesen von Spielständen behoben, Lüfter-Modus „Beobachten“ gibt die Steuerung zurück, 1.98.0 Kraken Mount 0.4.2 (hängt auch Abbilder ein), Reiter „KrakenMount“, Konsolenordner „Kraken-Games“ statt „FPKG-Games“ (wird umbenannt), Umwandeln und Kopieren mit drei Zielen, 1.99.0 Kraken Mount spielt die Ordner von ShadowMountPlus, solange dieses nicht läuft, Statuslampe im Reiter, „Löschen“ entfernt ein Spiel von Kraken Mount ganz; davor seit 1.95.1: 1.96.0 Suche im Dateimanager (auch in Unterordnern), Spieltitel neben Titel-IDs, Kraken Mount 0.4.0 in der App, 1.96.1 Hinweis „Neue Version läuft“ in einer noch offenen Weboberfläche und bei einer älteren Kachel; davor seit 1.94.0: 1.95.0 Kraken Mount 0.3.2 mit NG 0.5.1 in der App (dessen eigene Updateprüfung in der App-Kopie abgeschaltet), sicherere NTFS-Laufwerke (abgebrochene Änderungen verlieren keine Namen mehr, präparierte Sticks werden abgewiesen), Rückgängigmachen beim Entpacken von LZ4- und zstd-Paketen, Sicherungen mit der PS5-Spielstand-Datenbank, Korrekturen an Lüftersteuerung (Notgrenze, Einzelausreißer), „Ersetzen“ behält die alte Datei bei einem Fehler und eine vollständige Prüfung der App, 1.95.1 nur Texte (Kraken Mount nicht mehr „Beta“, für große Spiele zstd-Pakete statt .pkg empfohlen); davor seit 1.92.0: 1.93.0 NTFS-Laufwerke im Dateimanager lesen und beschreiben (mit dem Treiber von PS5-NTFS-BROWSER, abcde6543; siehe die Zeile NTFS Browser), Firmware-Marke nach dem SDK des Spiels und Backport-Prüfung auch für FPKGMount-Spiele, 1.94.0 deutlich schnellerer NTFS-Zugriff, AMPR EMU NG 0.5.1 und 0.5.0 in der App (0.4.1 entfallen) und zstd 1.6.0; davor seit 1.91.0 (in 1.92.0): Prüfung beschädigter PNG-Bilder in `sce_sys` vor dem Konvertieren, beim Löschen eines installierten Spiels gehen seine Zusatzinhalte mit, Löschen von PS4Mount-Spielen abgesichert, großgeschriebene Überschriften der Vollbild-App übersetzt; davor seit 1.88.0: 1.88.1 Auswerfen von USB-Laufwerken auch im Dateimanager, 1.89.0 Packen in LZ4- oder zstd-Packs beim Umwandeln in ein Abbild und Bau mit dem PS5-Payload-SDK v0.50 (Firmware 1.00 bis 14.22), 1.90.0 sicheres Auswerfen (erst alles schreiben, dann über ShadowMountPlus), Dump Forge 0.5.6 in der App statt Download, die Weboberfläche nimmt nur die IP-Adresse der Konsole und lokale Namen an, 1.91.0 Löschen von PS4Mount-Spielen und Dump Forge 0.5.7 in der App (das ELF wuchs dadurch von 15,5 auf 24,3 MB); davor seit 1.86.6: 1.86.7 „Original danach“ auch bei einem von ShadowMountPlus eingehängten Spiel und Verschieben auf demselben Laufwerk ohne Kopie, 1.87.0 Spielstände auf eine andere Konsole übertragen (Knopf „Als ZIP“, PS5 und PS4), 1.88.0 Spielstände auch in der Vollbild-App über ein USB-Laufwerk, alle Spielstände eines Spiels in einem Zug und eine Prüfrunde zum sicheren Einspielen; vorher 1.86.6 „Original danach“ beim Konvertieren, Kopieren und Entpacken, eingebettetes Kraken Mount v0.3.0, `payload-manager.json` als Release-Datei) aus `github.com/strongt1me/ps5-cooling-system-center-pro` (dort Quelltext und LICENSE: GPL-3.0); SHA-256 gegen den Release-Anhang und die Prüfsumme in `payload-manager.json` geprüft |
| `YT-Blocker_v1.4r6.elf` | YT-Blocker | Fassung 1.4: MasterPS0 (Sammlung „PS5 Host Payloads“); Methode von SvenGDK; Fassungen 1.4r3 bis 1.4r6: Nachbau, im Quelltext ohne Namen (vom Nutzer geliefert) | Am 22.11.2026 vom Nutzer als aktuellste Fassung geliefert (beim Nutzer heißt die Datei „YT-Blocker_v1.4r6_(1.00-14.22).elf“, also Firmware 1.00 bis 14.22; hier ohne Klammern abgelegt, Inhalt und SHA-256 unverändert); ersetzt die Fassung 1.4 (seit 10.10.2026 als „_13.60“ abgelegt). Zu dieser Datei gibt es keine öffentliche Freigabe. Der Quelltext v1.4r6 (`main.c`, `Makefile`, CHANGELOG bis r6) liegt beim Projektinhaber, nicht im Projekt: Kopf GPL-3.0-or-later, „Copyright (C) 2025“ ohne Namen, laut Kopf aus der kompilierten „ytblocker14.elf“ nachgebaut; die ELF neben dem Quelltext ist byte-gleich mit dieser Datei. Gegenprobe vom 22.11.2026: Die Meldungstexte des Quelltexts (samt „v1.4r6“) stehen in der ELF, und ein Neubau mit clang 21.1.8 und ps5-payload-sdk ergibt dieselben 1799 Funktionen, alle aus `main.c` und SQLite gleich groß, `.data` und `.dynstr` byte-gleich. Byte-gleich ist der Neubau nicht: Der Code ist 832 Bytes größer, nur im Startcode des SDK und in dessen `timegm`/`__secs_to_tm` (das Makefile nennt SDK v0.50; welche SDK-Fassung beim Neubau vorlag, wurde nicht abgelesen). Wie v1.4 setzt sie die Fassung der YouTube-App (PPSA01650 bis PPSA01652) in `appinfo.db` und `param.json` auf 99.999.999, nach der Anleitung „How to fully block YouTube from being updated on the PS5 when using YT2JB“ von SvenGDK (`gist.github.com/SvenGDK/6525ec4af64e45a847e35af45da46ab4`, ohne Lizenzangabe; im ELF in der Meldung „Full-Y2JB-YouTube-Block“ verlinkt). Nach dem CHANGELOG ab r3 zusätzlich `app.db` (`AppInfoJson`) und eine Sicherung nach `/data/y2jb_blocker_backup`; r6 meldet sich als Daemon („Daemon: aktiv (Patches bleiben erhalten)“), schreibt `/data/y2jb_blocker_backup/daemon.log` und patcht erneut, wenn der Wert zurückgesetzt wurde (im Quelltext ein Wächter über kqueue mit 30-Sekunden-Rückfall; Lauf auf der Konsole nicht gemessen). Gebaut mit clang 21.1.8 (1,2 MB statt 2,1 MB bei v1.4), enthält SQLite 3.50.0 (gemeinfrei), keine Pfade des Bauenden im ELF; SHA-256 `acbc4b10c2de38978fee5c901b51f542181b5b8a422064841a4633618a2a83ff` |
| `ntfs-browser_v1.4.0.elf` | NTFS Browser | abcde6543 | „NTFS Browser“ und die eigene Weboberfläche im ELF (Port 8085 laut README des Autors, `GET /api/status` nennt die Fassung); Release v1.4.0 vom 22.11.2026 aus `github.com/abcde6543/PS5-NTFS-BROWSER` (GPL-3.0, LICENSE im Projekt); SHA-256 gegen den Release-Anhang, `SHA256SUMS` und die ELF im Zip der Freigabe geprüft; liest und schreibt NTFS-USB-Laufwerke, seit 1.4.0 auch Löschen (laut Autor noch nicht mit Windows-chkdsk und nicht an einer echten Konsole erprobt); beim Autor heißt die Datei „ntfs-browser.elf“ |
| `NoUpdate_v1.0.0.elf` | NoUpdate | ZER0DAY (zerodayofficial) | „ZER0DAY“ im ELF und im README; Release v1.0.0 aus `github.com/zerodayofficial/NoUpdate`, am 22.11.2026 mit neuer ELF und passendem Quelltext ersetzt (GPL-3.0, LICENSE im Projekt, C#-Quelltext im Ordner `src/`); SHA-256 gegen den Release-Anhang, `SHA256SUMS.txt` und die Notizen geprüft; ohne Weboberfläche; laut Autor nur an Firmware 10.01 erprobt; beim Autor heißt die Datei „NoUpdate.elf“ |
| `Linux_Flasher_v1.6.5.elf` | Linux Flasher | abrocoma | „Linux Flasher 1.6.5“ und die eigene Seite `http://127.0.0.1:9077/` im ELF (`PORT 9077` im Quelltext, bindet an alle Adressen); Release v1.6.5 vom 25.11.2026 (ändert laut Notizen und Diff nur die Voreinstellung: PS5-CachyOS 7.3.5-pc8fe2, Abbild vom 25.11.2026) aus `github.com/abrocoma/PS5-Linux-Flasher` (GPL-3.0-or-later laut README, LICENSE und docs/THIRD_PARTY.txt im Projekt); SHA-256 gegen den Release-Anhang geprüft; schreibt ein Linux-Abbild auf ein USB-Laufwerk (das Laufwerk wird dabei gelöscht); beim Autor heißt die Datei „Linux_Flasher.elf“ |
| `ps5cleanup_v1.7.elf` | PS5 Cleanup | da_Chris86 (xXBneutzerNameXx) | „PS5 Cleanup 1.7“ (auch „PS5CLEANUP-VERSION 1.7“) im ELF; Release v1.7 vom 09.12.2026 aus `github.com/xXBneutzerNameXx/PS5-Cleanup`, SHA-256 `95805443e3a1bd5e4187dcdd4b30d6edab26e865b7d05590b9d98e1759cb0a3e` gleich dem Digest des Release-Anhangs; neu laut Notizen 1.7: Programmordner mit einem nicht leeren Unterordner wie `backup`, `savexport` oder `dump` stehen rot als vermutlich eigene Spiele, Spielstände oder Sicherungen, das Protokoll ist auf einer deutschen PS5 durchgehend deutsch, sonst englisch, Anleitungen auch auf Französisch und Italienisch; Port 9100 bis 9109 laut Notizen unverändert; davor Release v1.6 vom 07.12.2026 (SHA-256 `41e4bea5…e1b36e81`); neu laut Notizen 1.6: „Start the new version“ startet nach „Get update“ die eben geladene, geprüfte Fassung, Backports von ShadowMount+ als eigene Einträge (gesperrt, solange das Spiel installiert ist oder in einem Suchordner von ShadowMount+ liegt, auch eigene Suchordner aus `config.ini`), jeder gelöschte Eintrag wird nachgeprüft, mehr Reste werden ihrem Programm zugeordnet, Fortschritt beim Durchsuchen; Port 9100 unverändert (im ELF nachgesehen); davor Release v1.5 vom 05.12.2026 (GPL-3.0, LICENSE im Projekt; Quelltext der Konsolenfassung im Ordner `1.6/`, bei 1.5 im Ordner `1.5/`, das frühere Windows-Programm stand unter MIT; das Repo war am 28.11.2026 abends nicht erreichbar, seit 30.11.2026 wieder – dasselbe Konto, kein Fork, unsere 1.3 ist byte-gleich dem Anhang v1.3); SHA-256 `ae0a35f9…556476bb` gleich dem Digest des Release-Anhangs; seit 1.4 auf Wunsch auch als App mit eigener Kachel (eigener Anhang `PS5Cleanup_App_1.5.zip`, liegt nicht bei; die ELF allein läuft wie 1.3), deshalb 32,2 statt 10,2 MB; neu laut Notizen 1.5: Spanisch und Portugiesisch, die neue ELF bringt eine installierte App samt der ELF darin auf ihren Stand, Ordner ohne Zugriffsrechte und private Ordner von Homebrew werden vollständig gelöscht, der Payload Manager läuft weiter, wenn nur einzelne Payloads in seinem Ordner gelöscht werden, erprobt auf einer PS5 Pro mit Firmware 12.00; Weboberfläche auf Port 9100 (belegt: der nächste freie bis 9109, laut README); startet im Testmodus; die Datei heißt beim Autor genauso |
| `kstuff-ng_v1.04.elf` | kstuff-ng | EchoStretch; im ELF dazu Drakmor, ArkSama und Fuuko | „Welcome To Kstuff NG 1.04“ und „By EchoStretch, Drakmor, ArkSama and Fuuko“ im ELF; `github.com/EchoStretch/kstuff-ng`, Freigabe v1.04 vom 05.12.2026 (Beta; laut Freigabetext Firmware 1.00 bis 13.60; neu laut Notizen: schnellerer Start und schnellere FPKG-Patch-Installation, eine Kernel-Panik beim Laden behoben (beides von Pharaoh2k), stabiler im Ruhemodus, beim Laden von Spielen und beim Patchen der ShellUI, gelegentliche Fehler beim Patchen der app.db behoben, zusätzliche Grenzprüfungen bei SELF, RIF und EEKPFS, ungenutzter Debugger-Code entfernt; empfohlene Startreihenfolge laut Autor kstuff-ng → ShadowMount+ → nanoDNS → ftpsrv; 1.03 zuverlässigere FPKG-Installation, ungenutzter Code zum Einhängen von Ordnern und Abbildern entfernt), GPL-3.0 (LICENSE im Projekt); SHA-256 `e026e08c000faba8a9efc22e37380f689f4978133ed2bfaff7f2f7d863bb0d00` gleich dem Digest des Release-Anhangs, der `.sha256`-Datei des Autors und der Prüfsumme im itsPLK-Spiegel. Ein zweites kstuff neben einem laufenden bricht laut Quelltext mit „ps5-kstuff is already loaded“ ab – nur eines laden; etaHEN lädt selbst eines. Beim Autor heißt die Datei „kstuff.elf“ |
| `ps5-disk-space-analyzer_v1.6.2.elf` | PS5 Disk Space Analyzer | igorwojda | Projektadresse und die Fassung „1.6.2“ im ELF; `github.com/igorwojda/ps5-disk-space-analyzer`, Freigabe v1.6.2 vom 04.12.2026 (neu laut Notizen: aufgeräumte Einstellungen, der Name eines USB-Laufwerks wird einmal je Laufwerk gelesen statt alle paar Sekunden, beim Start beendet die App eine noch laufende Kopie ihrer selbst, ein Protokoll übersteht einen Absturz), GPL-3.0-or-later (README); SHA-256 `06d94faabf2bebde1b6fd4733ecdb2cdca488717228a92a9b70f09acd6a906fc` gleich dem Digest des Release-Anhangs und der Prüfsumme im itsPLK-Spiegel. Zeigt, was wie viel Platz belegt, und kann Spiele, Updates und Zusatzinhalte deinstallieren; Weboberfläche auf Port 8833 (vom PC aus erst nach Einschalten von „Remote Management“, optional mit Passwort, laut README), fragt selbst bei GitHub nach neuen Fassungen (Adresse im ELF), enthält laut README eine Kopie von PS5 Web Browser Fullscreen. Beim Autor heißt die Datei „disk-space-analyzer-v1.6.2.elf“ |
| `PS5Save_v4.elf` | PS5Save | heni0xyz | „PS5Save \| Version %s“ und `/mnt/usb0/backup.conf` im ELF; `github.com/heni0xyz/PS5Save`, Freigabe v4 vom 29.11.2026, GPL-3.0 (LICENSE im Projekt); SHA-256 `4ad1d8c60e62a0a8a1e55c5241116e9b5a6e7e14f7989e7fa3b62ef862e0e844` gleich dem Digest des Release-Anhangs und der Prüfsumme im itsPLK-Spiegel. Sichert Spielstände und weitere Ordner auf einen USB-Datenträger nach der Datei `backup.conf` in dessen Wurzel (die Beispieldatei der Freigabe liegt nicht bei; in ihr sind die PS4- und PS5-Spielstände ab Werk aus). Beim Autor heißt die Datei „backup.elf“ |
| `PrefBar_v0.3.1.elf` | PrefBar | X1NONs | „PrefBar V0.3.1 by X1NONs“ im ELF; `github.com/X1NONs/PrefBar`, Freigabe v0.3.1 vom 24.11.2026, GPL-3.0 (README; Teile aus Common FPS, SimpleFPS, ps5-dualsense-overlay und shsrv laut `Docs/CREDITS.md`); SHA-256 `b876836d4597e28e519ae6bc80df0eeceefde2e8648491c66d4983a779dff134` gleich dem Digest des Release-Anhangs. Leistungsanzeige über Spielen; Weboberfläche auf Port 8998 ohne Anmeldung („all IPv4 interfaces, unrestricted clients“ im ELF); laut README Firmware 4.xx bis 13.xx. Beim Autor heißt die Datei „Prefbar_V0.3.1.elf“ |
| `orbit-play-ps5_v0.8.1.elf` | Orbit Play (PS5-Helfer) | saawant12 | „orbit-play“, Fassung „0.8.1“ und die eigene Seite `http://127.0.0.1:34179/` im ELF; `github.com/saawant12/orbit-play-ps5`, Freigabe v0.8.1 vom 14.11.2026; der PS5-Helfer steht unter GPL-3.0-or-later (`LICENSES/GPL-3.0-or-later.txt`), die Desktop-App unter AGPL-3.0-only, Quelltext im Quellarchiv der Freigabe; SHA-256 `80147c2c50c68911dd69015785d1096778deefff605b22128a80e5da3213a3f5` gleich dem Digest des Release-Anhangs. Gegenstück zur Remote-Play-App für den PC; sie verlangt einen Helfer derselben Fassung und sendet ihn sonst selbst; laut README nur an Firmware 13.60 erprobt. Beim Autor heißt die Datei „orbit-play-0.8.1-ps5.elf“ |
| `LiveShell_v1.7.0.elf` | LiveShell | ZiZc3 (im ELF „By AZiZ“) | „LiveShell Engine v1.7.0“ und die eigene Seite `http://127.0.0.1:9050/` im ELF; `github.com/ZiZc3/LiveShell`, Freigabe v1.7.0 vom 10.11.2026, GPL-3.0 (README); SHA-256 `c16ddbdf5e84698281a5a18b48be4b1d3d9e153e704bcb6b8eaabe2c27fe95eb` gleich dem Digest des Release-Anhangs. Animierte Hintergründe, Kacheln und Avatare für den Startbildschirm; mitgeliefert ist „liveshell.elf“, das nach dem Einschalten zwei Minuten wartet (laut Autor sicherer im Autoload), nicht „liveshell-fast.elf“. Beim Autor heißt die Datei „liveshell.elf“ |
| `ps5-web-browser-fullscreen_v0.1b.elf` | PS5 Web Browser Fullscreen | owendswang | „web-browser-fullscreen“ und `SPDX-License-Identifier: GPL-3.0-or-later` im ELF; `github.com/owendswang/ps5-web-browser-fullscreen`, Freigabe v0.1b vom 10.11.2026, GPL-3.0-or-later, Hermes-Teile (Meta) unter MIT (README; Text unten); SHA-256 `520977607a22ecdf51c8d8b75360486026e0bd8780ded8026c3456fac7997a97` gleich dem Digest des Release-Anhangs. Schaltet den Browser der PS5 nur im Speicher auf Vollbild; braucht einen elfldr auf 9021; laut Freigabetext auf 4.03, 12.20 und 13.60 erprobt, auf 11.60 stürzt die Systemoberfläche beim Zurücksetzen ab. Das Gegenstück „web-browser-restore-v0.1b.elf“ liegt nicht bei (ein Neustart setzt ebenfalls zurück). Beim Autor heißt die Datei „web-browser-fullscreen-v0.1b.elf“ |
| `ps5-smbd_v0.3.0.elf` | ps5-smbd | Marice | „ps5-smbd“ im ELF (Hersteller in der WS-Discovery-Antwort, Startmeldung mit Login); `github.com/Marice/ps5-smbd`, Freigabe v0.3.0 vom 31.10.2026; eigener Code GPL-3.0, statisch eingebunden **libsmb2** (LGPL-2.1-or-later, Ronnie Sahlberg) und **libdcerpc** (BSD-2-Clause), Lizenzhinweise im Projekt unter `third_party/` (README); SHA-256 `577ae81e1e6214d74934b7de39a19bd515f30bf76cb0958233092b5d6dfa8dff` gleich dem Digest des Release-Anhangs. Stellt `/data` und `/mnt` als Windows-Freigabe bereit (Port 445, dazu 137, 5353, 5355, 3702 und 5357), Anmeldung fest `ps5`/`ps5` – laut Autor kann jeder im Netz, der den Login kennt, alles unter `/data` und `/mnt` ändern oder löschen. Beim Autor heißt die Datei „ps5-smbd.elf“ |
| `WelcomeHubActivator_v1.2.0.elf` | WelcomeHubActivator | ghost1372 (Mahdi Hosseini) | Projektadresse und „v1.2.0“ im ELF; `github.com/ghost1372/WelcomeHubActivator`, Freigabe v1.2.0 vom 23.10.2026, MIT (LICENSE, „Copyright (c) 2026 Mahdi Hosseini“; Text unten); SHA-256 `f989cc412ef782a01f394fe80cf8fc237970884ba90ce4fe4baac165c0b5a2a6` gleich dem Digest des Release-Anhangs. Schaltet den „Welcome Hub“ frei und ändert dazu `/system_data/priv/mms/app.db` (legt vorher `app.bckdb` an); laut README Firmware 10.00 bis 13.60, vorher Fake-Aktivierung und Fake-Anmeldung nötig; öffnet seine Seite `http://127.0.0.1:7777` selbst im Browser der Konsole. Beim Autor heißt die Datei „WelcomeHubActivator-v1.2.0.elf“ |
| `ps5-homeassistant_v0.3.0.elf` | ps5-homeassistant | Marice | „PS5HA_VER:0.3.0“ und `github.com/Marice/ps5-homeassistant` im ELF; Freigabe v0.3.0 vom 23.10.2026, GPL-3.0-or-later (README), enthält SQLite 3.46.1 (gemeinfrei); SHA-256 `4716f2e9f13bce2f914b1603ec37b175a6e2505c02201037c5f36bbbfbddb6c2` gleich dem Digest des Release-Anhangs. Meldet die PS5 per MQTT an Home Assistant; braucht ps5-exporter ab 0.3.0 und einen MQTT-Broker; eingestellt wird nur von der Konsole selbst aus (`127.0.0.1:9160`). Beim Autor heißt die Datei „ps5-homeassistant.elf“ |
| `ps5-exporter_v0.3.2.elf` | ps5-exporter | Marice | „PS5EXPORTER_VER:0.3.2“ im ELF; `github.com/Marice/ps5-exporter`, Freigabe v0.3.2 vom 09.12.2026, GPL-3.0-or-later (README); SHA-256 `89f73c67fd9e3ed0c8239bafb9aac89e3c4e3359ed07a5ae8595e44e7883b131` gleich dem Digest des Release-Anhangs und der `SHA256SUMS` des Autors; neu laut Notizen: `/metrics` scheitert nicht mehr mit „metrics output did not fit“, wenn viele Spiele installiert sind (Puffer 256 statt 64 KB). Prometheus-Messwerte unter `/metrics` auf Port 9100, ohne Weboberfläche – derselbe Port wie die Seite von PS5 Cleanup: Belegt ihn schon ein anderes Programm, beendet sich ps5-exporter („cannot listen on port %d (already in use?)“ im ELF); PS5 Cleanup weicht laut seinem README auf den nächsten freien Port aus. Das Grafana-Dashboard der Freigabe liegt nicht bei. Beim Autor heißt die Datei „ps5-exporter.elf“ |
| `ps-patch-system_48007192576.elf` | ps-patch-system (PS5-Lader) | illusionyy | Bauort `ps-patch-system/patch-bundle-loader` im ELF; `github.com/illusionyy/ps-patch-system`, Freigabe „48007192576“ (Laufnummer des Baus, keine Fassungsnummer) vom 08.12.2026, Apache-2.0 (LICENSE im Projekt; Wortlaut in `helloworld/LICENSE-Apache-2.0.txt`); SHA-256 `9d0efb2f842ae820b378199269253a008cde8c303dd4494a15c9fc48ad9db489` gleich dem Digest des Release-Anhangs und der Summe im itsPLK-Spiegel; neu laut Notizen seit „38108724867“ (11.10.2026): Patch-Namen mit Nicht-ASCII-Zeichen in der Seite, ShellCore-Hooks für Firmware 1.xx–2.xx und 7.xx, Ereignisprotokoll und Wiederholung der Verbindung im Patch-Server, Laden der PRX mit Handschlag; Port 23900 unverändert (`WEB_PORT` in `shared/server_data.h` der Freigabe). Von den vier Anhängen nur der für die PS5 empfohlene Lader „patch-bundle-loader-prospero.elf“: Er entpackt das eingebettete Bündel, legt eine Kopie unter `/data/user/patch_backup/bin/` ab und startet es (laut Quelltext). Wendet XML-Spielpatches an, Seite `http://<PS5-IP>:23900`; laut README Firmware 3.00 bis 12.70, braucht einen elfldr auf 9021. Beim Autor heißt die Datei „patch-bundle-loader-prospero.elf“ |
| `etaHEN-2.5B.elf` | etaHEN | etaHEN (Organisation; das README verweist auf LightningMods) | „Bootstrapping etaHEN.elf“ und „Connected to localhost:9021“ im ELF; `github.com/etaHEN/etaHEN`, Freigabe 2.5B vom 25.12.2025, GPL-3.0-or-later (README, LICENSE und Dateikopf); SHA-256 `4845cac45095361b8983b14d6690622183b0dcfbf6d7fda16e161aa91ff0531e` gleich dem Digest des Release-Anhangs und der Prüfsumme im itsPLK-Spiegel. Beim Autor heißt die Datei „etaHEN-2.5B.bin“; sie ist ein ELF (Kopf gelesen) und liegt deshalb als `.elf` hier – Inhalt unverändert. Braucht einen elfldr auf 9021 und lädt selbst ein kstuff (außer mit einer Datei `no_kstuff`); welche Firmware 2.5B abdeckt, nennt der Autor nicht. Laut den Notizen von OnionHEN 0.9.0 startet OnionHEN nicht, wenn etaHEN schon läuft |

Weitere Payload-Sammlungen und Werkzeuge, die im Fenster **CREDITS** verlinkt sind:
**aldostools** (PS5-Payloads), **owendswang** (Autoloader, bdj_unpatch),
**soniciso** (ELF Arsenal), **Gezine**, **EchoStretch**, **drakmor**, **itsPLK**,
**seregonwar** und **ps5-payload-dev**.

---

## zftpd (seregonwar)

Projektseite: https://github.com/seregonwar/zftpd

Zero-Copy-FTP/HTTP-Daemon in C11. Auf Konsolen lauscht er standardmäßig auf
Port 2120; die Variante `zhttp` stellt zusätzlich einen HTTP-Dateiexplorer auf
demselben Port bereit. Startoptionen: `-p <PORT>`, `-d <VERZEICHNIS>`.

> **Hinweis zum Einsatz in diesem Programm:** Für Übertragungen zur Konsole wird
> seit v1.8.38 **ftpsrv auf Port 2121** verwendet. zftpd legt Dateien ohne
> Ausführungsrecht ab (`0666`); hochgeladene Spiele starten damit nicht. Der
> Payload bleibt beigelegt, wird aber nicht mehr vorgeschlagen. Unter „Konsole & Payloads“
> lässt er sich weiterhin starten und zeigt dort seinen Dateibrowser (Port 2120).

```
MIT License

Copyright (c) 2026 Seregon

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

---

## SMPlusGui (KarnerF)

Projektseite: https://github.com/KarnerF/SMPlusGui

Weboberfläche zum Einstellen von ShadowMount+; läuft als Payload auf der PS5 und zeigt ihre Seite dort
im Browser.

```
MIT License

Copyright (c) 2026 KarnerF

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

---

## BFpilot (ItsBlurf)

Projektseite: https://github.com/ItsBlurf/BFpilot

Dateimanager mit Weboberfläche für die PS5 (Knopf 8 der Ansicht KONSOLE, Port 5905). Mitgeliefert wird eine vom Projektinhaber übersetzte Fassung der Vorabfassung 0.5.0 (`helloworld/bfpilot_v0.5.0-multilang.elf`); der Lizenztext stammt aus der Datei LICENSE des Projekts.

```
MIT License

Copyright (c) 2024 ItsBlurf / BFpilot contributors

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

---

## PS5 Lapy JB Daemon (Arksama / Team PHU)

Projektseite: https://github.com/itsPLK/PS5-Lapy-JB-Daemon (GitHub-Fork von
https://github.com/ArkSama/PS5-Lapy-JB-Daemon)

Daemon, der die Jailbreak-auf-Abruf-Schnittstelle von etaHEN nachbildet. Der Lizenztext enthält neben der
MIT-Lizenz die Bitte um Namensnennung des ursprünglichen Autors und einen Haftungshinweis; beides ist
hier unverändert wiedergegeben.

```
MIT License

Copyright (c) 2026 Arksama (Team PHU)

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

Credits to original author when re-used in derivative works appreciated.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.

---

DISCLAIMER

This software is provided for educational and interoperability purposes only.
It is intended to be used on PS5 consoles owned by the user, on firmware
versions that have been publicly jailbroken via third-party tools.

The daemon mimics etaHEN's jailbreak-on-demand API for homebrew apps that
expect that environment. It does not bypass any DRM or grant access to
copyrighted material. Use it only with software you have the right to run.

Use of this software in ways that violate Sony's Terms of Service is at
your own risk. The authors take no responsibility for misuse.
```

---

## WelcomeHubActivator (ghost1372)

Projektseite: https://github.com/ghost1372/WelcomeHubActivator

Payload, das den „Welcome Hub“ der PS5 freischaltet. Lizenztext aus dem Projekt, unverändert:

```
MIT License

Copyright (c) 2026 Mahdi Hosseini

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

---

## Hermes in PS5 Web Browser Fullscreen (owendswang)

Projektseite: https://github.com/owendswang/ps5-web-browser-fullscreen

Das Payload selbst steht unter GPL-3.0-or-later; die Teile aus Hermes (der JavaScript-Maschine von Meta) stehen
laut README unter der MIT-Lizenz. Lizenztext, wie ihn das Projekt mitliefert:

```
MIT License

Copyright (c) Meta Platforms, Inc. and affiliates.

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
```

---

## libsmb2 und libdcerpc in ps5-smbd (Ronnie Sahlberg)

Projektseite von ps5-smbd: https://github.com/Marice/ps5-smbd – die Lizenzhinweise der beiden Bibliotheken
liegen dort unter `third_party/`.

**libsmb2** (die SMB-Bibliothek) steht unter der GNU Lesser General Public License 2.1 oder (nach Wahl) einer
späteren Fassung; ihren Wortlaut enthält `helloworld/LICENSE-LGPL-2.1.txt`. Der Hinweis des Projekts dazu:

```
The lib and include directories (except DCE/RPC)
===============================================
The smb2 client library itself, i.e. the lib directory and non-DCE/RPC
headers under include/, is licenced under GNU Lesser General Public
License as published by the Free Software Foundation; either version 2.1
of the License, or (at your option) any later version.
```

**libdcerpc** (DCE/RPC) steht unter der BSD-2-Clause-Lizenz. Lizenztext aus dem Projekt, unverändert:

```
libdcerpc is licenced under the 2-Clause BSD License
(SPDX-License-Identifier: BSD-2-Clause).

This applies to everything in the libdcerpc/ directory. Every source
file also contains a licence boilerplate or an SPDX-License-Identifier;
the files without one (build files, documentation and the YAML examples)
are under the same licence.

Copyright (C) 2018 by Ronnie Sahlberg <ronniesahlberg@gmail.com>

Redistribution and use in source and binary forms, with or without modification, are permitted provided that the following conditions are met:

1. Redistributions of source code must retain the above copyright notice, this list of conditions and the following disclaimer.

2. Redistributions in binary form must reproduce the above copyright notice, this list of conditions and the following disclaimer in the documentation and/or other materials provided with the distribution.

THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS" AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS BE LIABLE FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY, OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
```

---

## Weitere eingebettete Bestandteile

| Bestandteil | Herkunft | Verwendung im Programm |
| --- | --- | --- |
| **MkPFS 1.1.0** | PSBrew / Renan Barreto (@RenanGBarreto) | PFS-Verarbeitung – die Kern-Engine für `.ffpfs`/`.ffpfsc` |
| **LibProsperoPkg 2.6.0** | SvenGDK | Das Werkzeug hinter „PS4 & PS5 PKG lesen“ (bis 02.10.2026 auch hinter „PKG bauen“, das seitdem ausgebaut ist); liegt als `prosperopkg` für vier Plattformen bei (GPL-3.0). Der Ordner heißt noch `ProsperoPkg-2.5` – maßgeblich ist `ProsperoPkg-2.5/fassung.json`. **Seit 29.09.2026 mit einem eigenen Patch** (behebt einen Abbruch beim Bauen von Titeln mit vielen kleinen Dateien), geänderte Quelle und Begründung in `ProsperoPkg-2.5/patch/` |
| **OrbisPkgTool 1.0.0** | pearlxcore ([OrbisPkgTool](https://github.com/pearlxcore/OrbisPkgTool), Commit `5cd42a5`) | Die Befehlszeile hinter „PS4 PKG → OTA“: PS4-Pakete lesen, entpacken, prüfen, zusammenführen, neu packen und bauen. **MIT-Lizenz**, Text in `OrbisPkgTool-1.0.0/LICENSE`. Eigenständig gebaut und deshalb mit .NET-10-Laufzeit (siehe den Abschnitt unten), nur für Windows; **eine Änderung am Quelltext** (die Ausgabe wird als UTF-8 geschrieben), Herkunft, Bauparameter und Prüfsummen in `OrbisPkgTool-1.0.0/` (`UPSTREAM.md`, `pruefsummen.json`, `patch/`). Das **PS4 PKG Tool** von pearlxcore (GPL-3.0), das dieselbe Bibliothek benutzt, diente nur als Anregung für das Fenster – aus ihm ist kein Code übernommen |
| **PS4 FFPFSC 0.2.9** | siehe `PS4FFPFSC-0.2.9/UPSTREAM.md` | PS4-Pakete nach `.ffpfsc` (GPL-3.0-or-later); bringt eigene Fremdbestandteile mit, deren Lizenzen in `PS4FFPFSC-0.2.9/LICENSES/` liegen |
| **PS5 Wee Tools 0.1.8** | andy-man ([ps5-wee-tools](https://github.com/andy-man/ps5-wee-tools)) | Werkzeug für den NOR-Flash der Konsole (GPL-3.0); unverändert mitgeliefert und als eigenständiges Programm gestartet (WEITERE TOOLS). Quelltext, Lizenz und Herkunft in `PS5-Wee-Tools-0.1.8/` (`LICENSE`, `UPSTREAM.md`, `herkunft.json`) |
| **UFS2Tool** | SvenGDK und Mitwirkende | Erzeugen und Prüfen der UFS2-Struktur in `.ffpkg` – **hier für Dateien >2 GB gepatcht** (`UFS2Tool-4.1/patch/`); trägt die .NET-Laufzeit in sich, siehe eigenen Abschnitt unten |
| **AMPR EMU** | drakmor / Roman Tarasov (`drakmor/ampr_emu`, GPL-3.0-or-later – Copyright-Zeile im Quellprojekt) | Aufgabe 7: Ersatzmodul für den APR-Dateiresolver. Mitgeliefert sind gebaute `libSceAmpr.sprx` mehrerer Fassungen; die Fassung 0.4.2.2 liegt nur als Pack-Bau (`0.4.2.2 test-pack`, 427.382 Byte, SHA-256 `b33ae9f13dd4160142a1adb5584a617039aceb1f7e57397e95dd857888773598`) bei und ist **keine öffentliche Freigabe**: Auf `github.com/drakmor/ampr_emu` gibt es sie noch nicht (neueste Freigabe 0.4.2.1 vom 06.09.2026); die Datei kam am 24.11.2026 als Discord-Anhang zum Projektinhaber, innen „0.4.2.2 (c) Drakmor“ mit dem Baudatum „Oct 31 2026“; im Zeichenkettenvergleich mit dem Pack-Bau der 0.4.2.1 sind außer Fassung, Baudatum und fünf neuen internen Abbruchmeldungen keine neuen lesbaren Zeichenketten (keine Netz- oder Shell-Bezüge) dazugekommen; der Quellcode liegt öffentlich unter https://github.com/drakmor/ampr_emu |
| **ampr-emu-ng 0.5.3, 0.5.2, 0.5.1, 0.5.0, 0.4.1, 0.4.0-beta und 0.3.5** | quer3q (`quer3q/ampr-emu-ng`, GPL-3.0-or-later wie das Ursprungsprojekt) | Aufgabe 1 und 7: eigenständige Weiterentwicklung des AMPR EMU, in den Listen als „NG 0.5.3“, „NG 0.5.2“, „NG 0.5.1“, „NG 0.5.0“, „NG 0.4.1“, „NG 0.4.0-beta“, „NG 0.3.5“, „NG 0.3.4“, „NG 0.3.3“, „NG 0.3.2“, „NG 0.3.1“, „NG 0.3.0“ und „NG 0.2.0“ geführt (je Fassung eine stille und eine Debug-Datei, unter der neuesten Fassung von drakmor einsortiert). Mitgeliefert sind die Freigabe v0.5.3 vom 10.12.2026 (Marke auf Commit 97ccaf5) als `0.5.3 ng/libSceAmpr.sprx` (Release-Anhang `libSceAmpr.sprx`) und `0.5.3 ng-debug/libSceAmpr.sprx` (Release-Anhang `libSceAmpr-debug.sprx`), die Freigabe v0.5.2 vom 05.12.2026 (Marke auf Commit ae5e1d1) als `0.5.2 ng/libSceAmpr.sprx` (Release-Anhang `libSceAmpr.sprx`) und `0.5.2 ng-debug/libSceAmpr.sprx` (Release-Anhang `libSceAmpr-debug.sprx`), die Freigabe v0.5.1 vom 23.11.2026 (Marke auf Commit e1789c1) als `0.5.1 ng/libSceAmpr.sprx` (Release-Anhang `libSceAmpr.sprx`) und `0.5.1 ng-debug/libSceAmpr.sprx` (Release-Anhang `libSceAmpr-debug.sprx`), die Freigabe v0.5.0 vom 20.11.2026 (Marke auf Commit d20210e) als `0.5.0 ng/libSceAmpr.sprx` (Release-Anhang `libSceAmpr.sprx`) und `0.5.0 ng-debug/libSceAmpr.sprx` (Release-Anhang `libSceAmpr-debug.sprx`), die Freigabe v0.4.1 vom 15.11.2026 (Marke auf Commit 8b61a06) als `0.4.1 ng/libSceAmpr.sprx` (Release-Anhang `libSceAmpr.sprx`) und `0.4.1 ng-debug/libSceAmpr.sprx` (Release-Anhang `libSceAmpr-debug.sprx`), die Vorabfassung „beta“ vom 14.11.2026 (Commit 54d6ac2, Anhänge von 17:36 UTC) als `0.4.0-beta ng/libSceAmpr.sprx` und `0.4.0-beta ng-debug/libSceAmpr.sprx` sowie `PlayGo & AMPR_EMU/AMPR_EMU/0.3.5 ng/libSceAmpr.sprx` (Release-Anhang `libSceAmpr.sprx`) und `0.3.5 ng-debug/libSceAmpr.sprx` (Release-Anhang `libSceAmpr-debug.sprx`) aus der Freigabe v0.3.5 vom 11.11.2026 sowie die der Freigaben v0.3.4 vom 09.11.2026 (`0.3.4 ng`, `0.3.4 ng-debug`), v0.3.3 vom 07.11.2026 (`0.3.3 ng`, `0.3.3 ng-debug`), v0.3.2 vom 06.11.2026 (`0.3.2 ng`, `0.3.2 ng-debug`), v0.3.1 vom 05.11.2026 (`0.3.1 ng`, `0.3.1 ng-debug`), v0.3.0 vom 04.11.2026 (`0.3.0 ng`, `0.3.0 ng-debug`) und v0.2.0 vom 02.11.2026 (`0.2.0 ng`, `0.2.0 ng-debug`); SHA-256 jeweils gegen den GitHub-Digest geprüft; der Quellcode liegt öffentlich unter https://github.com/quer3q/ampr-emu-ng |
| **AMPR PackTools 4.0** | drakmor / Roman Tarasov – aus der AMPR-EMU-Ausgabe `ampr-emu-0.4.2.1-fix` (Ordner `ampr-pack-tools-windows-x64`) | Baut, prüft und entpackt die Asset-Packs (`.pak`) für den AMPR EMU; liegt als Python-Werkzeug in `AMPR_PackTools-4.0/` bei, mit `USER_GUIDE_EN.md` und `BUILD_INFO.txt`. Das Packformat nutzt LZ4 – dessen Lizenztext liegt daneben (`LICENSE-LZ4.txt`: `lib/` BSD-2-Clause, sonst GPL-2.0-or-later). Seit 29.09.2026 wird daraus auch `ampr_pack_profile.py` aktiv aus dem Programm heraus aufgerufen (Mitschnitt-Assistent, eigener Selbstaufruf `--ampr-pack-profil`), nicht mehr nur mitgeliefert |
| **AMPR-Pack-Profile** (ASTRO BOT, Insomniac, Unity, EA Sports UFC 6) | danthespal ([MkPFS.CSharp](https://github.com/danthespal/MkPFS.CSharp), GPL-3.0-or-later) | Vier getestete Packprofile in `AMPR_PackTools-4.0/profiles/` (`astrobot.toml`, `insomniac.toml`, `unity.toml`, `ufc6-PPSA23566.toml`); auf echten PS5-Dumps gemessene Dateilisten und Engine-Regeln, die das Programm ab v1.9.78 automatisch einsetzt, wenn Spieltitel oder Engine erkannt werden. Die TOML-Dateien sind inhaltlich von MkPFS.CSharp abgeleitet; GPL-3.0-or-later gilt entsprechend. |
| **libScePlayGo-Stub (pgo_stub) 0.6 und 0.5** | drakmor und PS5-Homebrew-Community (GPL-3.0) | Aufgabe 7: meldet PlayGo-Inhalte als vollständig installiert; beide Fassungen liegen nebeneinander; Quellcode und Lizenztext liegen unter `PlayGo & AMPR_EMU/PlayGo_v0.6/Quellcode/` und `PlayGo_v0.5/Quellcode/` bei; 0.6 aus der Freigabe „PlayGo emu 0.6“ vom 10.10.2026 (`github.com/drakmor/pgo_stub`, SHA-256 der beiden Anhänge gegen den GitHub-Digest geprüft; die README im Quelltext nennt noch „0.5“) |
| **DLC EMU 0.3 (`dlc_emu`)** | drakmor (`drakmor/dlc_emu`, GPL-3.0; Dank an idlesauce für `ps4-eboot-dlc-patcher`) | Kästchen „DLC EMU“ beim Erstellen: drei Ersatzbibliotheken (`libSceAppContent`, `libSceNpEntitlementAccess`, `libSceGameUpdate`) in den fakelib-Ordner, dazu eine `dlc_emu.ini`; je Fassung als `log` und `nolog` unter `PlayGo & AMPR_EMU/DLC_EMU/0.3/`, mit Lizenztext und README; SHA-256 der Release-Datei `dlc_emu_0.3.zip` gegen den Digest geprüft, die Anhänge stammen unverändert daraus |
| **PS5-AppInstall (`appinst.elf`)** | abgeleitet vom Beispiel `samples/install_app` des **PS5 Payload SDK** von **John Törnblom** | Das Werkzeug „App direkt installieren“ schickt es an die Konsole und registriert die Anwendung. GPL-3.0-or-later; Quelltext `appinst.c`, Herkunft und die Abweichungen vom Vorbild in `PS5-AppInstall/NOTICE.md` |
| **Ersatzbibliotheken für BACKPORT** | PS5 BackPork Kitchen | Firmware-Profile 4.00 bis 7.00 im Ordner `Backport_Fakelibs/`. Die darin enthaltenen `libSceAmpr.sprx`/`libScePlayGo.sprx` sind davon ausgenommen – das sind seit 28.10.2026 die eigenen, oben gelisteten AMPR-EMU- und PlayGo-Stub-Dateien (drakmor), nicht Bestandteile von PS5 BackPork Kitchen |
| **PS5 WebKit Autoloader 0.4.0, 0.5.1, 0.5.2, 0.6.0, 0.6.1, 0.6.2, 0.7.1, 0.8.2, 0.8.3, 0.8.4 und 0.9.0** | itsPLK ([ps5-webkit-autoloader](https://github.com/itsPLK/ps5-webkit-autoloader)) | Legt eine Kachel auf den Startbildschirm der Konsole; liegt je Fassung als Installer im Ordner `PS5 WebKit Autoloader/` bei; Host (Windows-Programm) und Skript liefert das Programm seit v1.9.90 nicht mehr mit, sondern lädt sie beim ersten Klick auf den jeweiligen Knopf aus dem Release des Autors (`github.com/itsPLK/ps5-webkit-autoloader`, SHA-256 gegen den Release-Anhang geprüft) in den Einstellungsordner; die Fassung wählt man auf der Seite „WebKit Autoloader“. Unveränderte Original-Releases v0.4.0, v0.5.1, v0.5.2, v0.6.0, v0.6.1, v0.6.2, v0.7.1, v0.8.2, v0.8.3, v0.8.4 und v0.9.0 (v0.5.0 entfernt: Dateien defekt; bis 29.11.2026 lag als v0.6.0 die Vorabfassung v0.6.0-pre-4488577 bei); GPL-3.0 (LICENSE im Projekt, an jedem dieser Tags vorhanden); SHA-256 aller dreiunddreißig Dateien gegen den Release-Anhang geprüft |
| **QR-Kodierer (`ps5_validator/utils/qr_klein.py`)** | EchoStretch, slopmaster33 (webhb 0.4.1, GPL-3.0-or-later) | Zeigt die Adresse einer Weboberfläche als QR-Code (Byte-Modus, Stufe M, Versionen 1 bis 6). Eine Übertragung von `qr.c` aus dem webhb-Archiv nach Python; für 14 Eingaben gegen das übersetzte C-Original auf gleiche Module geprüft. |
| **7-Zip 26.06** | Igor Pavlov ([7-zip.org](https://www.7-zip.org/)) | Entpackt `.7z`- und `.rar`-Archive, die als Quelle von Aufgabe 1 dienen (`7-Zip-26.06/`: `7z.exe` und `7z.dll` für Windows, `7zz` für Linux und je ein `7zz` für macOS auf Apple Silicon und auf Intel (seit 26.06 getrennte Pakete); unverändert, aus den Paketen `7z2606-x64.exe`, `7z2606-linux-x64.tar.xz`, `7z2606-mac.tar.xz` und `7z2606-mac-x64.tar.xz` der Freigabe 26.06 vom 07.11.2026 auf `github.com/ip7z/7zip`, SHA-256 gegen den GitHub-Digest geprüft). Lizenz: GNU LGPL, für einen Teil des Codes mit der „unRAR license restriction“ (verbietet nur, damit einen RAR-Packer nachzubauen) und BSD – Text in `7-Zip-26.06/License.txt`. |
| **PS5-PKG-Tool 2.5.1 (`ffpfsc-pkg-tool`)** | Quelltext aus **ps5-fpkg-converter 0.0.3** (Autor laut `pyproject.toml`: „Sub“; GPL-3.0-or-later), mit der Engine von **ps5-ultrapack** (Knutwurst; bis einschließlich 2.4.1 MIT, seit 2.4.2 GPL-3.0-or-later mit Zusatzbedingungen nach Abschnitt 7 – der Quelltext hier stammt aus der MIT-Zeit, von der neueren Fassung wird nur die Versionsnummer geführt, Näheres in `PS5-PKG-Tool/README.md`) | Das Werkzeug hinter „PS5 PKG Dump & Image Converter“: PS5-Pakete lesen, prüfen und entpacken (auch direkt auf die PS5); gebaut werden Pakete seit dem 17.11.2026 von Dump Forge. Gebaut aus `PS5-PKG-Tool/src/` (net10.0, abhängig von der .NET-Laufzeit), je Plattform ein Ordner. Enthält die Bibliothek **LibProsperoPkg** in der Fassung 1.2.0 (GPL-3.0-or-later, Build d7090eb6; als fertige Datei – die Quelle liegt nicht bei, die Herkunft steht in `PS5-PKG-Tool/src/ffpfsc-pkg-tool/lib/README.md`), **LibOrbisPkg** (LGPL-3.0, Quelle in `src/LibOrbisPkg`), **Magick.NET** (Apache-2.0, Hinweise in `PS5-PKG-Tool/NOTICE_Magick.NET.txt`), **BCnEncoder.Net** (MIT oder Unlicense) und **CommunityToolkit.HighPerformance** (MIT). Lizenztext: `PS5-PKG-Tool/LICENSE`. |
| **Dump Forge 0.6.4 – Befehlszeile (`Dump-Forge-CLI/`)** | quer3q ([ps5-dump-forge](https://github.com/quer3q/ps5-dump-forge), GPL-3.0-or-later; Freigabe v0.6.4 vom 12.12.2026) | Der **Paketersteller** (seit 17.11.2026 der einzige) im Bereich „PKG / FPKG“ (Fenster „PS5 PKG Dump & Image Converter“): Das Programm führt die Befehlszeile `ps5-dump-forge` aus (`convert <Quelle> --to pkg`, `inspect --json`), um aus Spielordnern und Abbildern (.ffpkg, .ffpfsc, .ffpfs, .exFAT) ein Debug-Paket (FPKG) zu bauen und zu prüfen - Forge selbst, nichts davon ist nachgebaut. Je Plattform eine Datei, unverändert aus der Freigabe (seit 0.6.0 blanke Dateien statt Archive, hier nur umbenannt): Windows x64 (`Dump-Forge-CLI/win-x64/`), Windows arm64 (`win-arm64/`), macOS Apple Silicon (`macos-arm64/`) und Intel (`macos-x64/`, vorher eine gemeinsame `macos-universal/`), Linux x64 (`linux-x64/`) und arm64 (`linux-arm64/`), beide statisch; SHA-256 der Dateien gegen `SHA256SUMS` und den Digest der Freigabe geprüft (alle sechs, 09.12.2026), alle Prüfsummen in `Dump-Forge-CLI/README.md`; die beiden macOS-Dateien laufen im fertigen macOS-Bündel der CI (Apple Silicon und Intel; für 0.6.0 im Lauf vom 26.11.2026), die Linux-arm64-Datei der 0.6.0 lief unter arm64-Emulation, die Windows-arm64-Datei wurde nicht ausgeführt. Ein `.pkg` trägt seit 0.6.0 keine AMPR-Laufzeit mehr (gemessen 26.11.2026; bis 0.5.7 setzte Forge dort ampr_emu 0.4.2.1 ein), seit 0.6.2 bei einem ungepackten Spiel kein `ampr_emu.index` (gemessen 05.12.2026); den PlayGo-Stub (`fakelib/libScePlayGo.sprx`) ließ nur 0.6.2 weg, 0.6.3 behält ihn wieder (gemessen 09.12.2026). Lizenztext (`LICENSE`) und `THIRD-PARTY-NOTICES.md` (die in Forge enthaltenen Fremdteile: ps5upload-Engine von phantomptr, ampr-emu-ng von quer3q, LZ4 u. a.) liegen im Ordner bei, seit 0.6.0 aus dem Quelltext der Marke, weil die Freigabe sie nicht mehr anhängt. Quelltext: <https://github.com/quer3q/ps5-dump-forge/tree/v0.6.4>. **Aus dem Quelltext übertragen** (nach Python, auf den Weg zur `eboot.bin` beschnitten; dieselbe Lizenz): das Lesen des SDK einer `eboot.bin` (`programm_sdk.py`, nach `crates/ps5-dump-forge-core/src/sdk.rs`) und das Lesen einer Datei aus einem `.pkg` – Kopf und Behälter, äußeres PFS mit AES-128-XTS, Beschreibung und Kraken-Decoder des inneren Abbilds, inneres Dateisystem (`pkg_eboot.py`, nach `crates/ps5-dump-forge-fpkg` und `vendor/ps5upload-fpkg`; der Kraken-Teil dort wiederum nach der Beschreibung von powzix/ooz, GPL-3.0) |
| **Hintergrundbilder** | für dieses Programm erstellt | Haupt- und Sidebar-Hintergründe |
| **Microsoft WebView2 SDK 1.0.3856.49** (nur Windows) | Microsoft Corporation – `Microsoft.Web.WebView2.Core.dll` und `WebView2Loader.dll` (x64), von Microsoft signiert; entnommen dem Paket **pywebview 6.2.1** (BSD-3-Clause), von dem sonst nichts eingebettet wird | Zeigt die Weboberflächen der Konsole rechts im Programm, über die in Windows enthaltene WebView2-Laufzeit. BSD-artige Lizenz von Microsoft – Wortlaut im eigenen Abschnitt unten |

---

---

## Eigener UFS2-Schreiber nach UFS2Tool (`ps5_validator/utils/ufs2_schreiber.py`)

Das Programm schreibt eine `.ffpkg` selbst, ohne UFS2Tool aufzurufen
(Datei `ps5_validator/utils/ufs2_schreiber.py`). Das ist ein **Nachbau des Erzeugers von
UFS2Tool 4.1** (`Ufs2ImageCreator.cs`, `Ufs2Superblock.cs`, `Ufs2Inode.cs`, `Ufs2DirectoryEntry.cs`
von SvenGDK) in Python: Größenschätzung, Aufbau von Superblock und Zylindergruppen, Blockvergabe und
Verzeichnisblöcke folgen seinem Quelltext, damit dasselbe Abbild entsteht (die Tests vergleichen
byteweise gegen `UFS2Tool newfs -D`). Es gilt deshalb dessen Lizenz, BSD 2-Clause, die hier mit
dem Hinweis auf den Urheber wiedergegeben wird:

```
BSD 2-Clause License

Copyright (c) 2026, SvenGDK
All rights reserved.

Redistribution and use in source and binary forms, with or without
modification, are permitted provided that the following conditions are met:

1. Redistributions of source code must retain the above copyright notice, this
   list of conditions and the following disclaimer.

2. Redistributions in binary form must reproduce the above copyright notice,
   this list of conditions and the following disclaimer in the documentation
   and/or other materials provided with the distribution.

THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS"
AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE
IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE
DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT HOLDER OR CONTRIBUTORS BE LIABLE
FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL
DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR
SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER
CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY,
OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE
OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
```

---

## Die .NET-Laufzeit von Microsoft in `UFS2Tool`

UFS2Tool selbst steht unter BSD-2-Clause. Die hier gebündelte Fassung ist
zusätzlich **gepatcht** – streamendes Entpacken für Dateien über 2 GB
(`Ufs2Image.ReadFileToStream`, behebt die int32-Grenze beim `.ffpkg`-Auspacken);
geänderte Quelle und Beschreibung liegen in `UFS2Tool-4.1/patch/`. Es ist hier
aber **eigenständig** gebaut – `dotnet publish --self-contained true -p:PublishSingleFile=true`,
siehe `UFS2Tool-4.1/pruefsummen.json` – und trägt Microsofts **.NET-10-**
**Laufzeit damit in der Programmdatei**. Am 17.09.2026 an den neuen
Binärdateien nachgemessen:

| Bau | Größe | `System.Private.CoreLib` | `coreclr` |
| --- | --- | --- | --- |
| `win-x64` | 12,7 MB | 62× | 17× |
| `linux-x64` | 14,3 MB | 56× | 13× |
| `osx-x64` | 13,8 MB | 56× | 75× |
| `osx-arm64` | 13,0 MB | 56× | 78× |

Eingebettet ist die Fassung **10.0.11**.

**Warum .NET 10.** Bis zum 17.09.2026 steckte hier **8.0.30**. Microsofts
Unterstützung für .NET 8 endet am **10.11.2026**; danach gäbe es für die
mitgelieferte Laufzeit keine Sicherheitskorrekturen mehr. .NET 10 ist LTS und
wird bis zum **14.11.2028** gepflegt. Neu gebaut wurde aus derselben Quelle
(UFS2Tool 4.1.0) mit demselben Patch, nur mit `TargetFramework net10.0`;
Einzelheiten in `UFS2Tool-4.1/patch/PATCH.md`. Das mitgelieferte ProsperoPkg
verlangt ohnehin bereits .NET 10.

**Nicht überall MIT.** Der Quellcode von .NET steht unter der MIT-Lizenz, die
**Windows-Binärdateien** aber unter einem eigenen Vertrag. Microsoft sagt das
selbst in `dotnet/core/license-information.md`: „On Linux and macOS: MIT
license" – „On Windows: .NET Library License". Für die drei Nicht-Windows-
Bauten oben gilt also MIT, für `win-x64` die **.NET Library License**. Wer
sich auf die MIT-Angabe der NuGet-Pakete stützt, liegt für Windows falsch;
dieser Widerspruch ist bei Microsoft als `dotnet/runtime` Issue #108905
gemeldet und war beim Nachsehen am 03.09.2026 offen.

Die Weitergabe ist **ausdrücklich erlaubt** (.NET Library License §3.a,
„Distributable Code"), solange das eigene Programm dem etwas Eigenes
hinzufügt – was hier der Fall ist. Die Laufzeit wird unverändert
weitergegeben.

**Keine weiteren Sonderbedingungen.** Issue #108905 nennt vier Dateien mit
eigenen Verträgen – `D3DCompiler_47_cor3.dll` (Windows SDK License) und
`vcruntime140_cor3.dll` (Visual C++ Runtime License) unter ihnen. Am
03.09.2026 im .NET-8-Bau und am 17.09.2026 erneut in allen vier .NET-10-Bauten
nachgesehen: **keine davon ist enthalten.** Das Bündel gibt Namen
unverschleiert preis – `System.Private.CoreLib` steht 62× darin –, die
Abwesenheit ist also ein Befund und kein Messfehler. UFS2Tool
ist ein Konsolenprogramm ohne Oberfläche; die betroffenen Dateien gehören
zur Desktop-Beilage, die hier nicht mitkommt.

**Dasselbe gilt für `OrbisPkgTool`** (seit 05.10.2026, nur `win-x64`): Auch diese
Befehlszeile ist eigenständig gebaut (`PublishSingleFile`, getrimmt, 12,8 MB) und
trägt die .NET-**10.0.12**-Laufzeit in sich – es gilt für sie also die .NET Library
License wie für den Windows-Bau von `UFS2Tool`, und die Weitergabe ist aus demselben
Grund erlaubt. Auf die vier Dateien mit eigenen Verträgen aus Issue #108905 am
05.10.2026 in der fertigen Datei nachgesehen: keine davon ist enthalten (weder
`D3DCompiler_47_cor3.dll` noch `vcruntime140_cor3.dll` noch ein anderer `*_cor3.dll`-Name);
`System.Private.CoreLib` und `coreclr` stehen darin, die Abwesenheit ist also ein
Befund und kein Messfehler. Gebaut ist `net10.0-windows` ohne Windows Forms und ohne WPF.

**Nicht betroffen:** `ProsperoPkg-2.5` ist bewusst framework-abhängig gebaut
(`--self-contained false`) und enthält keine Laufzeit – nachgemessen: 1,3 MB
je Plattform, keine einzige `coreclr`-Marke. Es verlangt ein installiertes
.NET 10 und sagt das beim Fehlen auch. Ebenso wenig betroffen sind `MkPFS`
und `PS4FFPFSC`; beide bringen ihre eigenen Lizenztexte mit.

Quellen, am 03.09.2026 geprüft:
[license-information.md](https://github.com/dotnet/core/blob/main/license-information.md) ·
[license-information-windows.md](https://github.com/dotnet/core/blob/main/license-information-windows.md) ·
[Issue #108905](https://github.com/dotnet/runtime/issues/108905) ·
[.NET Library License](https://dotnet.microsoft.com/en-us/dotnet_library_license.htm)

## Microsoft WebView2 SDK (nur Windows)

Die beiden Dateien `Microsoft.Web.WebView2.Core.dll` und `WebView2Loader.dll`
stammen aus dem NuGet-Paket **Microsoft.Web.WebView2 1.0.3856.49** (über
pywebview 6.2.1) und werden unverändert weitergegeben. Die Browser-Engine
selbst (WebView2-Laufzeit) liegt nicht bei – sie gehört zu Windows. Lizenz
laut nuget.org, am 26.09.2026 nachgelesen:

```
Copyright (C) Microsoft Corporation. All rights reserved.

Redistribution and use in source and binary forms, with or without
modification, are permitted provided that the following conditions are met:

* Redistributions of source code must retain the above copyright notice, this
  list of conditions and the following disclaimer.
* Redistributions in binary form must reproduce the above copyright notice,
  this list of conditions and the following disclaimer in the documentation
  and/or other materials provided with the distribution.
* The name of Microsoft Corporation, or the names of its contributors may not
  be used to endorse or promote products derived from this software without
  specific prior written permission.

THIS SOFTWARE IS PROVIDED BY THE COPYRIGHT HOLDERS AND CONTRIBUTORS "AS IS"
AND ANY EXPRESS OR IMPLIED WARRANTIES, INCLUDING, BUT NOT LIMITED TO, THE
IMPLIED WARRANTIES OF MERCHANTABILITY AND FITNESS FOR A PARTICULAR PURPOSE ARE
DISCLAIMED. IN NO EVENT SHALL THE COPYRIGHT OWNER OR CONTRIBUTORS BE LIABLE
FOR ANY DIRECT, INDIRECT, INCIDENTAL, SPECIAL, EXEMPLARY, OR CONSEQUENTIAL
DAMAGES (INCLUDING, BUT NOT LIMITED TO, PROCUREMENT OF SUBSTITUTE GOODS OR
SERVICES; LOSS OF USE, DATA, OR PROFITS; OR BUSINESS INTERRUPTION) HOWEVER
CAUSED AND ON ANY THEORY OF LIABILITY, WHETHER IN CONTRACT, STRICT LIABILITY,
OR TORT (INCLUDING NEGLIGENCE OR OTHERWISE) ARISING IN ANY WAY OUT OF THE USE
OF THIS SOFTWARE, EVEN IF ADVISED OF THE POSSIBILITY OF SUCH DAMAGE.
```

## Verfahren, die nachgebaut wurden

Kein Fremdcode, aber fremde Vorarbeit – ohne die es die Funktion **BACKPORT**
nicht gäbe:

| Person / Projekt | Beitrag |
| --- | --- |
| **BestPig** | BackPork – Verfahren und Starter `ps5-backpork.elf` |
| **idlesauce** | ursprüngliches Downgrade-Skript |
| **John Törnblom** | `make_fself.py` – Signieren von ELF zu SELF |
| **CyB1K** | SelfUtil, dessen Entpackverfahren hier nachgebaut ist |
| **PS5 BackPork Kitchen** | Vorlage für Firmware-Profile und Ersatzbibliotheken |

Ebenfalls nur Ideen, kein Code (der Code dazu ist hier neu geschrieben):

| Person / Projekt | Idee |
| --- | --- |
| **kvaps – fpkg2ftp** (GPL-3.0-or-later) | Ein PS5-Paket lesen und die Dateien gleich per FTP an die Konsole schicken, eine angefangene Datei dort fortsetzen, wo die Konsole sie hat, und nach einem Abriss neu verbinden (`pkg_direkt`, `konsole_ftp`, Befehl `stream-inner` des PKG-Werkzeugs) |
| **KINGDKAK – PS5-FFPFSC-PRO** | Idee der Voreinstellungen Schnell, Ausgewogen, Maximal und Wenig RAM für Kompressionsstufe und Kernzahl (die Werte waren hier eigene; die Blockgröße gehörte nicht dazu). Die Knöpfe gibt es seit dem 11.10.2026 nicht mehr; die Namensnennung bleibt, weil frühere Fassungen die Idee enthielten |

---

## Profilbilder im Fenster CREDITS

Der Ordner `credits/` enthält die öffentlichen GitHub-Profilbilder der Entwicklerinnen
und Entwickler, denen das Fenster **Credits & Community** dankt (Liste:
`ps5_validator/utils/credits_daten.py`). Sie dienen allein der Namensnennung, wurden
einmal von GitHub geladen und auf 160 × 160 px verkleinert; Herkunft und Prüfsumme
jedes Bildes stehen in `credits/herkunft.json`. Die Rechte an den Bildern liegen bei
den jeweiligen Kontoinhabern. Zur Laufzeit lädt das Programm nichts aus dem Netz.

---

## Verwendete Python-Bibliotheken

Diese Bibliotheken werden in die EXE eingebettet; es gelten ihre jeweiligen Lizenzen:

**Pillow**, **cryptography**, **zstandard**, **zlib-ng**, **tkinterdnd2**, **psutil**,
**lz4** (für die Asset-Packs des AMPR EMU) und **pyserial** (BSD-3-Clause, für PS5 Wee Tools)
sowie **PyInstaller** für den Bau der Windows-EXE. Nur in der Windows-EXE, für die
Weboberflächen im Programm: **pythonnet** (MIT) mit **clr_loader** (MIT, Benedikt
Reinartz), **cffi** (MIT-0) und **pycparser** (BSD-3-Clause) – die Brücke zu .NET.

---

## Genutzte Onlinequelle

**prosperopatches.com** – dorthin wird auf ausdrückliche Rückfrage die Title-ID
gesendet, um bei fehlender oder defekter `param.json` Titel und Content-ID
nachzuschlagen. Die Frage ist auf **Nein** voreingestellt; ohne Zustimmung
verlässt keine Angabe den Rechner.
