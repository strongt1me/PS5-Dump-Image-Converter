# Changelog (English) – PS5 Dump & Image Converter

This English changelog starts with v2.0.0 and describes in plain language what changed for you as a user. The newest version is at the top. Earlier versions are listed in German in [CHANGELOG.md](CHANGELOG.md). Purely technical changes (for example to the build process or internal tests) are left out on purpose.

> **In short (v2.0.16):** Dump Forge 0.7.4 keeps the PlayGo parts and trophies in PS4 packages, PS5 DLCs that consist only of a key are recognised correctly, and 7-Zip and ps5upload are up to date.

---

## v2.0.17 – in preparation

- **New:** The program now includes the .NET 10 runtime. You can open, check and unpack PS5 packages without installing anything, on Linux and macOS too. The download is about 36 MB larger because of it.
- **Fixed:** If a PS5 package is damaged or incomplete, the program now says exactly that, in your language. Before, it only showed technical text.

---

## v2.0.16 – 2027-01-01

- **Updated:** Dump Forge 0.7.3 → 0.7.4, on the computer and on the PS5. PS4 packages (`.pkg`) now keep the game's PlayGo parts and its trophies. An extra `trophy00.trp` added by the dump is left out.
- **Changed:** A PS5 DLC that consists only of its key becomes a package without an image. The program recognises such packages as PS5 additional content and not as a PS4 package.
- **Changed:** The new messages of Dump Forge 0.7.4 and the lines about the DLC key appear in the log in your language.
- **Updated:** 7-Zip 26.06 → 26.07 (unpacks archives used as a source). According to the author, bugs and vulnerabilities were fixed.
- **Updated:** ps5upload 14.0.23 → 14.0.25: restarting an interrupted transfer no longer leaves a wrong or missing file, and folders with many small files download faster.
- **Fixed:** When Dump Forge refuses a PS4 game because it is not a regular game (for example a PS2 classic), the reason now appears in your language instead of always in English.

---

## v2.0.15 – 2027-01-01

- **New:** When opened, the “WebKit Autoloader” page checks itsPLK for the latest version, downloads its installer, verifies it (SHA-256) and preselects it. Before, it only showed what was bundled. An older version that you choose yourself stays selected.
- **Updated:** WebKit Autoloader 0.9.0 → 0.9.1: according to the author ELF files load faster, with ps5-elfldr 0.28.1 and Payload Manager 0.6.7.
- **Updated:** Kraken Mount 0.6.4 → 0.6.5: installed games can be hidden, the “Files” tab shows them if you want, and it now rests completely in rest mode.
- **Updated:** kstuff-ng-p2k 1.06.2 → 1.06.5: faster start on firmware 11.60 to 14.42, missing licenses of add-ons are restored, and according to the author games such as “Silent Hill f” no longer crash with their add-ons.
- **Updated:** NeoEnabler 0.8.1 → 0.9.1: data for 63 firmware versions from 1.00 to 13.60, untested ones count as experimental. Note: on 13.20 and 13.60 it turns GPU Boost and CPU Boost on. Restart the console before switching.
- **Updated:** PS5 Cleanup 1.9 → 2.0: firmware 14.00 to 14.42 (with kstuff there), tiles instead of a long list, pictures and videos can be selected one by one.
- **Updated:** ps5upload 14.0.14 → 14.0.23: cheats no longer stop with “module … is not loaded”, large transfers get through even on a bad connection, and it no longer writes to the drive before rest mode.
- **Updated:** PatchDL 0.3.19 → 0.3.20: updates up to 512 GiB. zftpd 1.8.1 → 1.9.0: install packages from the web interface. Web File Manager 1.18 → 1.19: control with the DualSense, large folders are faster.
- **Updated:** garlic-savemgr 2.0.12 → 2.0.21 (several PS5 saves at once, search, plugins), PS5 Disk Space Analyzer 1.6.2 → 1.7.0 (firmware 14.00 to 14.42), PS4Mount 0.8.0 → 0.8.1 (games without a `CUSA` id too), Linux Flasher 2.1.2 → 2.2.0.
- **Updated:** PS5 Cooling & System Center 2.17.6 → 2.17.8, Payload Manager 0.6.6 → 0.6.7, PKG Manager 1.5.1 → 1.5.2 and Unified Autoloader 0.1.8 → 0.1.9.
- **Fixed:** A WebKit Autoloader version fetched with “Updates” appears in the list right away, not only after restarting the program.
- **Fixed:** Batch conversion: choosing the next games right after START could change the list of the running job, even with “Delete source after success”. Now the selection made at the start applies, and waiting games stay protected from being moved or renamed.
- **Fixed:** An unreadable subfolder was missing from `.ffpfs` images (and from `.ffpfsc` with the PFS layout) while the job still reported success. Now it ends and names the folder. The same goes for the AMPR EMU index and for BACKPORT.
- **Fixed:** Games with a `.pak` file of their own in the game folder counted as “asset pack already built in”. AMPR EMU then ended up in the result without its index, and asset packs were not built.
- **Fixed:** Ctrl+B and Esc only work where START and CANCEL are visible. Before, Esc in the CONSOLE view cancelled the running conversion, and Ctrl+B started one from search fields, tool windows and open questions.
- **Fixed:** Tasks, BACKPORT, AMPR index, asset packs and the library no longer work on the same game folder at the same time. The program says that it is in use.
- **Fixed:** “Shut down after success” also waits for a second program window that is still working.
- **Fixed:** If you choose the next game while an archive is being extracted or while “Edit image” is running, your choice stays. Before, it was overwritten without a word.
- **Fixed:** Settings: “Saved” only appears when it is true. If the settings file could not be written, the change used to be lost silently; now the reason is shown.
- **Fixed:** AMPR EMU Manager: “Remove” and “Restore original” also cover the `fakelib2` folder. If a file stays because it is in use, that no longer counts as success, and the log names it.
- **Fixed:** BACKPORT while creating an image now also uses the firmware folder from the settings file, as the log already claimed. If a file cannot be read or copied, its name and the reason are shown.
- **Fixed:** If the disk is full or the drive is gone, the error message says exactly that. Before, it partly pointed to other causes or the job was just called “cancelled”. If Dump Forge is ended from outside, that is shown too.
- **Fixed:** Windows silently renamed files whose names end in a dot or a space while extracting. The program now refuses such images beforehand; for a package it warns and keeps the source.
- **New:** PS5 packages with their own passcode also work in Tasks 5 and 6. Enter it on the “PKG / FPKG” page: choose a source, right-click in the log → Options → Output & defaults → Debug passcode. If it is missing, the message says exactly that.
- **New:** If you change the source, target, target format or a check mark during a run, the log says that it only applies from the next START on.
- **New:** If empty folders of the game are missing from a `.ffpfs`, the log names them. The refusal for non-ASCII file names says which target formats work.
- **Fixed:** An image that the check at the end rejects is now called `….unfertig` (unfinished). Before, batch conversion and the command line left it under its normal name like a finished result.
- **Fixed:** Task 5 on the command line ends with exit code 5 if sources were left out because their result would have the same name as another one. Before, it reported success.
- **Fixed:** After handing over from the “PKG / FPKG” page, CONVERT shows your own entries again. Before, the source, target and format of the handover stayed there.
- **Fixed:** “Updates” can be cancelled at once, even if a server does not answer. Before, that took up to 20 seconds.
- **Fixed:** App Install checks the size after uploading. A file that was only half saved no longer counts as installed.
- **Fixed:** Security: the previous PS4 extractor no longer writes outside the target folder, even if a package asks for it through its file names. The preview of a `.ffpfsc` no longer uses any amount of memory because of forged values.
- **Fixed:** Two program windows no longer overwrite each other's settings, log lines or library covers and titles. If the packing profile of a game cannot move along when it is renamed, the program says so.
- **Changed:** Faster: searching a large library no longer stutters while typing, the settings, a change of design and the diagnostic report are quicker, and with slow drives the window no longer freezes as long when a source is chosen.
- **Fixed:** “Send result” scrolls when there are many results; before, the lower ones were out of sight but ticked. Four more windows close with Esc, and long folder paths are left-aligned everywhere.
- **Fixed:** Small screen at 125 % (such as 1366×768): the library showed neither cards nor list, on the “PKG / FPKG” page START was below the edge, and its options lacked fields. Now everything can be reached; in the library, the button “Folders” opens the scan folders there.
- **Fixed:** With a single very large file, the bar and the size keep moving. A target file that is still growing no longer shows “remaining: 0”.
- **Fixed:** The command line now also checks in advance whether there is enough space for a game folder. If OSFMount does not answer, the run ends after 60 seconds with a message instead of waiting forever.
- **Fixed:** Questions and selection windows get the keyboard: Esc closes them, and Enter or the space bar no longer trigger the button behind them. With many leftovers from earlier runs, “Keep” and “Remove” stay visible.
- **Changed:** The German interface now uses the informal “du” throughout. Corrected texts: “AMPR EMU” instead of “APR-EMU”, accents while packing with zstd, “1 file” instead of “1 file(s)”. The “Updates” window and the MkPFS check show everything in the program's language.

---

## v2.0.14 – 2026-12-28

- **Updated:** Dump Forge 0.7.2 → 0.7.3, on the computer and on the PS5. Packages (`.pkg`) now keep the game's own PlayGo layout if the dump still contains its three PlayGo tables. According to Dump Forge, this fixes the black screen in “Uncharted: Legacy of Thieves”.
- **Updated:** Dump Forge now signs the unsigned programs of a PS4 game while building. The PS4 package no longer has to be written a second time for this. The program still checks the finished package.
- **New:** The log says in the program's language whether a package keeps the game's own PlayGo layout and, if not, why.
- **Changed:** Dump Forge's messages appear in the program's language, including the reasons: log lines, verification steps, errors, notes on a source and refusals. Only wordings the program does not know yet stay in English.
- **Updated:** Kraken Mount 0.6.3 → 0.6.4: recognises PS4 games without a `CUSA` id too, “Cancel” also works on waiting installs, it no longer gets stuck when the PS5 installer does not answer, and copes with rest mode.
- **Updated:** LibProsperoPkg 2.6.0 → 3.0.0, the tool behind “Read PS4 & PS5 PKG”. The display stays the same. Your own `LibProsperoPkg.dll` in the `libs` folder must now be version 3.0.0, otherwise the program uses the bundled one.
- **Updated:** kstuff-ng-p2k 1.05.2 → 1.06.2: one file for firmware 1.00 to 14.42, it picks the matching mode itself.
- **Updated:** ps5debug-NG 1.3.4 → 1.3.5 (according to the author no more console reboots with purchased PS5 games on firmware 14.42), Prospero Manager 1.2.1 → 1.2.2 and CheatRunner 0.18.1 → 0.18.2 (both now up to firmware 14.42).
- **Updated:** garlic-savemgr 2.0.8 → 2.0.12: backups to GarlicSaves, search for community saves, interface in 16 languages. garlic-worker 1.7.13 → 1.7.15.
- **Updated:** ps5upload 14.0.10 → 14.0.14: transfers continue after connection trouble, an interrupted dump to a drive on the PS5 is resumed.
- **Updated:** NeoEnabler 0.8.0 → 0.8.1 (firmware 14.42; according to the author it needs its own ps-patch-system there, which is not included).
- **Fixed:** PKG / FPKG: START could convert the previous package although the source field already showed another one (typed in, not read yet or unreadable). Now only what is in the field is started.
- **Fixed:** “Delete the source after success” no longer deletes an archive that holds more games or files that were not converted. The source also stays if the program itself warns that the package will not run like this.
- **Fixed:** Umlauts and Japanese characters in file names now arrive correctly in `.ffpkg` images and when unpacking PS5 packages. Before, the names were garbled despite a success message. If the target format cannot hold them, the program says so before the start.
- **Fixed:** Autoloader: a newly typed PS5 address applies at once. Before, “Fetch”, “Write” and “Delete” could still reach the previous console or work from its file list. The questions before “Delete” and “Restore” now name the console.
- **Fixed:** If a transfer from the PS5 ends too early, the shortened file no longer counts as complete and replaces no good backup (library, autoloader). The Y2JB updater no longer leaves half a file behind either.
- **Fixed:** “Shut down after success” and the restart after changing display or design no longer cut off running work (PKG / FPKG, asset pack, PS4 unpacker, archives, recording).
- **Fixed:** After a visit to the AMPR EMU Manager, START in CONVERT started the wrong task, and a source chosen in the library with “Convert” could disappear from the field.
- **Fixed:** PS4 games: the program offers neither PlayGo nor Sony's PlayGo table, which do not exist there. The option to leave out the backport libraries no longer makes building a PS4 package fail.
- **Fixed:** Fake signing missed a second start file in the game folder, for example in “Uncharted: Legacy of Thieves”.
- **Fixed:** The template for the output name also works if the source is an image. For the target `.pkg`, title ID and version stay in the name even with long titles.
- **Fixed:** Settings: archive passwords and output names pasted with the right mouse button are saved.
- **Fixed:** Buttons 4 to 8 in CONSOLE: if a running service once does not answer at once, the program no longer sends the payload a second time.
- **Fixed:** “Install app directly”: fields changed after “Check” apply. Before, the old address was installed.
- **Fixed:** Library: “Refresh” reads a replaced image again, and a PS4 package that was locked at the first reading is no longer missing for good.
- **Fixed:** Library: a game that is being processed can no longer be renamed or moved, not even with “Undo”. The program refuses to move a game into the folder of another game.
- **Fixed:** Library with PS5: “Close game” reports success only once the game is closed. With two copies of a game only the running one shows “running”, and after cancelling the search no “Connecting …” stays behind.
- **Fixed:** Command line: `--temp` also applies to unpacking an archive. `--ampr-action ampr_assetpack` also puts in the AMPR library that reads the asset pack; before, it was missing despite the success message.
- **Fixed:** Task 8 recognises an `.ffpkg` that is cut off at the end.
- **Fixed:** “Cancel” also works while a finished package or image is being copied to the target (PKG / FPKG, tasks 1 to 6), and the display keeps moving. Before, the copy ran to the end first.
- **Fixed:** When unpacking an `.ffpkg` with umlauts or Japanese characters in the file names, the files keep the date from the image. Before, they carried the time of unpacking.
- **Changed:** One part of a split archive (`game.7z.001`, `game.zip.001`) is refused as a source in every task with the reason: extract it with 7-Zip first, then choose the game folder or image from it. Before, task 6 gave no reason.
- **Fixed:** “Delete source after success” deletes every part of a multi-part RAR archive; before, the other parts were left behind. A later part chosen as the source is refused with a pointer to the first part.
- **Changed:** Task 5: if a folder holds nothing but archives, the message says why. The task takes archives only when they are chosen as the source themselves.
- **Fixed:** If the old PS4 unpacker is still running, the program asks before it quits instead of cancelling it without a question.
- **Changed:** All designs are easier to read: text stands out from its background by at least 4.5:1 (before: 2:1), also in the views for colour vision deficiency.
- **Changed:** Achromatopsia view in the designs “Futuristic” and “Calm Graphite”: “Cancel” and the other red buttons are now grey with white text instead of white. Only this way do success and warning texts both stay easy to read.
- **New:** The diagnostics window points out that its report names folders of this computer including the user name, and the PS5's address. Check it before passing it on.
- **Changed:** The space check is more accurate: archives by their unpacked size, and no working copies that do not exist. The program refuses a target inside the game folder before the start.
- **Changed:** Security: the program starts Windows commands and Python only by their fixed path, never a file of the same name next to the EXE. Orbit Play starts without admin rights.
- **Fixed:** Many error messages were German in every language (downloads, archives, “Install app directly”, signing, pre-check). They now appear in the chosen language.
- **Fixed:** CONSOLE in a small window: button 13 was not or only half visible. After changing the design or the colour vision setting, the open page stays highlighted.
- **Fixed:** Linux and macOS: the program could hang after closing a tool window. On the Mac, the right mouse button now opens the menu of the main window.
- **Fixed:** Log lines that contradicted each other (DLC, PlayGo, asset pack check) are now right. Handbook, FAQ and guides are corrected in all languages in about 20 places.
- **New:** If an edit of an image or package with Dump Forge was interrupted, the program asks right after START whether Dump Forge should restore the file. After “No” the run ends as cancelled, and an older result in the target stays.
- **New:** The batch conversion asks this question before the run, once per file. After “No” it skips the file and builds the others; it does not ask for images that are already in the target format.
- **New:** Command line: with `--wiederherstellen` Dump Forge restores such an image before the run. Without the switch the program refuses it with the reason and changes nothing; an older result in the target stays.
- **New:** Nothing is restored while another program is using the image or it is still changing, for example because Dump Forge is still working on it. The message names that program where it can be determined.
- **New:** While Dump Forge restores, a small window with CANCEL is shown. As long as it is open, no second start begins (Ctrl+B) and the program does not quit (Ctrl+Q, closing); the window comes to the front instead.
- **Fixed:** If a game folder holds links (junctions) or other entries that cannot be converted, the message shown when the source is read now lists those entries too. Before, it ended after the colon.
- **Changed:** Spanish, Italian and French: 95 interface texts proofread and corrected.

---

## v2.0.13 – 2026-12-27

- **Fixed:** Y2JB Updater: after a check in the “Updates” window, “Load releases” ended with “Network error (429)” for up to an hour. When GitHub's limit of 60 requests per hour is reached, the program now reads the list from the GitHub website, which does not count.
- **Fixed:** “Console & payloads”: for ShadowMount+, “Start selected” reported that there is no file in the “helloworld” folder although it is bundled. The button now sends it. If ShadowMount+ is already running, it sends nothing and says so.
- **Fixed:** If a window closed shortly after opening (such as the notice of buttons 4 to 8 in CONSOLE), an error message could occasionally appear in the log afterwards.
- **Fixed:** “Console & payloads”: every status check of the running GDB server (gdbsrv) left an endless loop behind on the PS5. After several checks the PS5 interface froze and restarted.
- **Fixed:** “Console & payloads”: web server, ps-patch-system, PS4Mount, PatchDL, Disk Space Analyzer and PS5 Cleanup need up to 20 seconds on their first start. The program now waits long enough instead of showing a warning.
- **Fixed:** “Console & payloads”: if another program such as PS5-Tools used port 8090, Home Hider was shown as running. When starting, the message no longer wrongly names zftpd either.
- **Changed:** For ps5upload and Disk Space Analyzer, “Open web interface” now says which switch must be on at the PS5 so that the page appears on the PC.
- **Updated:** BFpilot 0.5.1 → 0.5.2 (installs packages straight from the network and from NTFS drives, starts on firmware 14.23 to 14.42). Its page now opens only via the IP address or a short name, not via names such as `ps5.fritz.box`.
- **Updated:** PS5 Cooling & System Center 2.17.5 → 2.17.6 (recognizes incomplete PS4 packages before installing, copying from an FTP server no longer leaves out folders without a message).
- **Updated:** ps5upload 14.0.8 → 14.0.10 (the command “light back to normal” is gone because it turns off the beep on some consoles), PrefBar 0.4.1 → 0.4.2 (firmware 14.00 to 14.40 experimental), zftpd 1.8.0 → 1.8.1 (unchanged for the PS5).
- **Updated:** ftpsrv 1.16.1 → 1.16.2 (firmware 14.40 and 14.42, also when decrypting protected files).
- **Updated:** kstuff-ng 1.05 → 1.06, now two files: `kstuff-ng_v1.06.elf` for firmware up to 13.60 and `kstuff-ng_v1.06_14xx.elf` only for firmware 14.00 to 14.42. Both have been tested on consoles. Neither checks whether it matches the firmware.

---

## v2.0.12 – 2026-12-26

- **Fixed:** Packages (`.pkg`) made from PS4 games did not start (CE-100008-9) if the game's programs were unsigned. The program now signs them in the finished package – in Tasks 5 and 6, on the “PKG / FPKG” page and from the command line.
- **Fixed:** Tasks 5 and 6: the program reported a finished PS4 package (`.pkg`) as failed at the end, and before building it asked for a `param.json` that a PS4 package does not need.
- **Fixed:** In older PS4 games the program did not recognize an unsigned `eboot.bin`. It is now found and signed.
- **New:** Before building a PS4 package, the program checks the title ID, the content ID and the version entries in `param.sfo`. If one is wrong (for example `1.14` instead of `01.14`), no package is built and the log names the wrong entry. Kraken Mount does not accept such packages.
- **Changed:** Unsigned copies that a dumper leaves under `decrypted/` no longer trigger the question about signing, and they are left out of PS4 packages.
- **Changed:** Library, source “PS5”: if Kraken Mount 0.6.3 or newer runs instead of ShadowMount+, the `fakelib` of the backport folder and that of the game count together too. If Kraken Mount uses its own AMPR EMU NG for a game folder, the details say so.
- **Updated:** PS5 Cooling & System Center 2.17.3 → 2.17.5 (signs unsigned programs of PS4 games when converting, includes Kraken Mount 0.6.3).
- **Updated:** ps5upload 14.0.3 → 14.0.8 (an edit in an open save is no longer lost when you close it; according to its author not tested on a real PS5 yet).
- **Updated:** zftpd 1.7.2 → 1.8.0 (starts on firmware 14.xx, downloads through the web page are no longer cut short). According to its author, decrypting protected files on firmware 14.xx can crash the console.
- **Updated:** ps5debug-NG 1.3.3 → 1.3.4 and WelcomeHubActivator 1.3.0 → 1.4.0 (both now up to firmware 14.42), PatchDL 0.3.18 → 0.3.19 (knows firmware 14.00 to 14.42).
- **Updated:** nanoDNS 0.4 → 0.4a (firmware 14.42; by default it now also blocks Sony's server for game packages, an existing `nanodns.ini` stays as it is).
- **Updated:** Linux Flasher 2.1.0 → 2.1.2 (downloads the newest PS5-CachyOS image of 2026-12-26).
- **Fixed:** The “Updates” button took a version with a letter at the end (nanoDNS 0.4a) for the installed 0.4 and reported it as up to date. It now points out the difference.

---

## v2.0.11 – 2026-12-25

- **Changed:** The cards of the library now carry only the buttons you need there: on the computer “Copy”, “Move”, “Convert” and “Open path”, for the PS5 “Download to PC” and, on the running game, “Close game”.
- **New:** “Move” in the library puts a game on the computer into another folder. To another drive it is copied and verified, and only then is the original deleted. Nothing is overwritten.
- **New:** Library, source “PS5”: you can enter the address of the PS5 by hand (“Connect”), for example for a second console. “Find PS5” still searches the network for it.
- **Removed:** Starting, deleting, mounting and unmounting, copying and converting on the console, App Dumper and file manager in the library. You find them in the PS5 Cooling & System Center (button 5) and under “Console & payloads”.
- **Removed:** “Install app …” in the library (putting a homebrew app from its ZIP onto the PS5).
- **Fixed:** For games with a backport folder the library listed only what that folder contains. If the PS5 runs ShadowMount+ 1.7beta14a or newer, the game's own `fakelib` now counts too, including an AMPR EMU or PlayGo in it.
- **Changed:** “Updates” no longer offers anything newer for NP Fake Signin; the bundled version stays 1.4.
- **Updated:** PS5 Cooling & System Center 2.17.0 → 2.17.3 (fixes for games with a backport folder and for trophies in dumps of PS4 games, matches ShadowMount+ 1.7beta14a).
- **Updated:** ps5upload 13.1.57 → 14.0.3 (large uploads no longer start over because of one damaged block; according to its author some of the changes are not tested on a real PS5 yet).
- **Updated:** Kraken Mount 0.6.2 → 0.6.3 (a backport's `fakelib` now goes over the game's own one instead of replacing it).
- **Updated:** Linux Flasher 2.0.0 → 2.1.0 (new “M2” button for Linux on an M.2) and PatchDL 0.3.17 → 0.3.18 (holds back PS4 updates your firmware is too old for).
- **Updated:** zftpd 1.7.1 → 1.7.2, PrefBar 0.4.0 → 0.4.1, garlic-worker 1.7.11 → 1.7.13, NP Fake Signin 1.3 → 1.4 and garlic-savemgr 2.0.8 (the last two rebuilt with a newer SDK).

---

## v2.0.10 – 2026-12-24

- **Changed:** The library now looks like the “Games” area of the PS5 Cooling & System Center: dark blue cards with cover, tags and the same buttons, plus search, sorting and a choice between tiles and list.
- **Changed:** The required firmware is now a tag on the library card – yellow if it is higher than the console's firmware; for a game with a backport the tag shows the firmware it was lowered to.
- **New:** Library, source “PS5”: copy, move, convert, delete, mount, unmount and “Close game” directly on the console, carried out by the PS5 Cooling & System Center (the app has to be running there; version 2.17.0 is bundled).
- **New:** Before copying, moving, converting and deleting, the program shows the possible targets or what would be deleted; nothing is deleted before you press “Delete”. What is not possible is disabled and gives the reason.
- **New:** “Convert” can also turn an image on the console into a dump folder; the image itself stays in place.
- **Changed:** Library, source “This PC”: “AMPR & APR-EMU …” opens the AMPR EMU Manager for an image; for a game folder the button reads “LZ4/zstd asset packs …” and opens the asset pack window with the folder already entered.
- **Fixed:** A second launch file in the game's main folder (such as `tllr-boot.bin` in Uncharted: Legacy of Thieves) went into the packs when packing for AMPR EMU, although the PS5 reads it from storage itself. It now always stays loose, even with your own pack rules.
- **Updated:** Dump Forge 0.7.0 → 0.7.2, on the PC and on the PS5. PS4 packages you build from a game folder or image are now compressed (1.9 instead of 6.5 GB for one game).
- **Updated:** Dump Forge blanks broken add-on fields that some PS4 games carry; according to Dump Forge, a package with them could power the console off after installation. **So rebuild PS4 packages made with older versions** instead of installing them.
- **Fixed:** The list of PS5 updates also showed add-ons (DLC) as updates of the game, for Final Fantasy VII Remake eleven of twelve entries. Now it lists only the updates of the game itself.
- **Fixed:** Task 8 called a complete image “truncated” when another tool had left out the zeros at the end of the file. If data is really missing, it still says so.
- **Fixed:** For very large PS5 packages (around 400 GB) the SDK of the programs stayed unknown because their description was above the previous read limit.
- **Fixed:** “Edit image” could damage an image – an `.exfat` after a failed “Apply”, an `.ffpkg` or `.ffpfs` if a virus scanner held on to the backup file. The program now checks `.exfat` and `.ffpkg` before the first write.
- **Fixed:** Task 8 let images with a destroyed directory structure pass (only with a note, for `.exfat` without any). It now reports “damaged”.
- **Fixed:** The repair of the exFAT boot area took a damaged area for “already fine” and also restored a damaged backup. Now the checksum decides.
- **Fixed:** BACKPORT treated the program's own backups (`eboot.bin.orig` and similar) like programs of the game and lowered them too – the unchanged original was then gone.
- **Fixed:** Adding BACKPORT, DLC EMU and AMPR EMU stopped halfway when the game folder contained write-protected files (dump from a write-protected drive). The `param.json` is now also written completely or not at all.
- **Fixed:** A second open program window could delete the working folders of the first one while cleaning up.
- **Fixed:** After an error, tasks with an `.exfat` as source left a half-filled target folder without any mark; it is now named `.unvollstaendig`. If the copy tool did not run at all, that counted as success.
- **Fixed:** Several errors with zstd asset packs: very long file names could not be unpacked, half-finished folders or volumes stayed behind after cancelling, empty folders were missing, and the check said “checksums match” even for parts that carry none.
- **Fixed:** Two files whose names differ only in upper and lower case silently overwrote each other on Windows – when fetching from the console, when unpacking zstd packs and when converting without an intermediate folder. The run now ends with a message.
- **Fixed:** When fetching whole folders from the console, the connection broke if the PS5 took longer than ten seconds to answer, and a file that arrived incompletely went unnoticed.
- **Fixed:** View of the ShadowMount+ settings: a title changed from `fakelib_mode` to `fakelib_exclude` lost its entry; search paths from a second section of the same name could not be changed; comments next to unchanged lines were lost.
- **Fixed:** With a proxy set in the system, the program could not reach the Payload Manager, ShadowMount+ and PatchDL on the console.
- **Fixed:** “PKG / FPKG” page: adding a folder together with a file from it listed the package twice, and the display then stopped updating.
- **Fixed:** “PKG / FPKG” page: for a PS4 game folder the content ID and `{region}` in the output name were missing. The built package always had it.
- **Fixed:** Unpacking large PS5 packages (“PKG / FPKG” page, tasks 5 and 6) ran on a single processor core. Now several work at the same time, at most half of them; from a USB hard disk to an SSD it took about a fifth less time.
- **Fixed:** “PKG / FPKG” page: after selecting a large PS5 package, the program read it several times and the window stuttered. Now it reads the package only once, and the SDK is known in less than a second instead of about five.
- **Fixed:** A favourite without an open port was not sent on its own again after a restart of the console, and a running game was not detected if a different FTP port was set.
- **Fixed:** At program start the program took a closed game for a running one and sent nothing by itself when the PS5 had left the game's folder under `/mnt/sandbox` behind. Now only a title whose program is mounted there counts.
- **Fixed:** The program did not notice a PS5 restart when an autoloader had already loaded the ELF loader. It now reads the console's start time through the FTP server and then sends favourites by itself again.
- **Fixed:** The first “Cancel” after program start took a good second, up to twelve on a busy computer. The search for child processes that caused this now takes only 0.01 s.
- **Fixed:** Library, “Rename”: the parts of a split package (`_0`, `_1`, `_sc`) stay together, your own pack profile moves along, and whatever the running task uses is not renamed. Unusual characters in a title no longer stop the run.
- **Fixed:** Library, scan: a title with a damaged character left the list empty for good, folders named `Media` were skipped, games in nested scan folders were shown twice, and an image locked for a moment stayed without its cover for up to 90 days.
- **Fixed:** A newly created `param.json` could get the content ID of another game from the online lookup. And a wrongly written field (`conceptId` as a number) no longer leads to the whole file being replaced.
- **Fixed:** “Delete source after success” now also protects user folders in OneDrive and with names in other languages. If a source cannot be removed completely, the log states the reason.
- **Fixed:** Command line: `--source ""` silently worked in the current folder and is now rejected, as is an unusable template for `--ausgabename`. `--temp` now applies to that one run only.
- **New:** If the settings cannot be saved, the log says so once. “Merge PKG” warns when the `_sc` part is missing.
- **New:** KLOG now also explains the error `0x80B21104` (`CE-107872-5`): the target drive has too little free space for the package. The FAQ lists it too, with the space needed.
- **New:** Task 5 now writes the check report for each game like task 6, also with the target `.pkg`.
- **New:** kstuff-ng-p2k 1.05.2 by Pharaoh2k is included and kept up to date via “Updates”.
- **Updated:** Kraken Mount 0.5.1 → 0.6.2 (closing a running homebrew no longer powers the console off; according to its author also for firmware up to 14.42).
- **Updated:** PS5 Cooling & System Center 2.14.0 → 2.17.0, ps5upload 13.1.45 → 13.1.57 and PS5 Cleanup 1.8 → 1.9 (backup and restore, trophies of single PS4 games, four new languages).
- **Updated:** Linux Flasher 1.6.5 → 2.0.0, PoorDS4 0.2.0 → 0.3.0, garlic-savemgr 2.0.6 → 2.0.8, garlic-worker (as of 2026-12-23; the server rejects the build of 2026-12-18 as outdated) and WelcomeHubActivator 1.2.0 → 1.3.0.
- **Updated:** BFpilot 0.5.0 → 0.5.1. It is now the author's unmodified release: German, French and Italian are included, and Arabic is new. It also adds FTP and WebDAV shares, NTFS drives (read-only) and resuming of interrupted transfers.
- **Changed:** The BFpilot page starts in English, no longer in the browser's language. To change it: “Settings → Language”. Packages, payloads, storage and fan are turned on under “Settings → Features”.
- **Updated:** ShadowMount+ 1.7beta12 → 1.7beta14a (firmware 14.00 to 14.42; install all packages of a folder in one go; a `fakelib` in the backport folder and one in the game are merged, and for the same file name the backport folder counts).
- **Updated:** ftpsrv 1.16 → 1.16.1 (firmware 14.00 to 14.23, transfers reworked) and Web File Manager 1.17 → 1.18 (firmware up to 14.42, more reliable download as TAR, errors with special characters in file names fixed).
- **Fixed:** “Updates” reported “unclear” for ShadowMount+ because its author now publishes versions with a trailing letter (1.7beta14a) and one release carries the tag “1.17beta13b” instead of 1.7beta13b. The program now puts both in the right order.

## v2.0.9 – 2026-12-19

- **New:** Checkbox “Connect to the PS5 at program start” on “Console & payloads”: without it the program looks for no PS5 by itself, loads no ELF loader and sends nothing – neither at start nor on button 1. Useful while a game is running on the console.
- **Changed:** When connecting, the program always takes the newest ELF loader available – including a newer version fetched with “Updates”, no longer just the bundled one.
- **Changed:** If a game is running on the PS5 at program start, the program sends nothing by itself – neither ELF loader nor favorites. It is detected by its folder under `/mnt/sandbox`, which the FTP server shows (the PS5's search reply does not name it). The buttons of the page still send.
- **Changed:** The search for a newer version of the program now runs at every program start instead of at most once a day. A release published after the last search used to be reported only the next day – the button in the settings found it at once.
- **Updated:** Dump Forge 0.6.4 → 0.7.0, the console ELF again with the newest AMPR EMU NG (0.5.4). Forge now also reads PS4 packages; the program keeps handling them with its own PS4 tools.
- **Updated:** AMPR EMU NG 0.5.3 → 0.5.4 (Ghost of Tsushima Director's Cut stayed on a black screen as an FPKG). Images the program builds with Dump Forge now get 0.5.4 instead of the 0.5.1 Forge ships – on the PC and in the console ELF alike; it is also the default for zstd.
- **Updated:** ps5upload 13.1.40 → 13.1.45 (changes in the apps on the computer and phone; the helper on the PS5 works the same).
- **Changed:** When connecting, a previously saved PS5 address first gets only the ports typical of a PS5 and the others only once the PS5 answers there – so no web request goes to a network printer that now sits at the old address.
- **Changed:** A favorite that was sent to the PS5 at program start and whose port then stayed closed from the PC is not sent again by itself at the next start; “Send favorites” still sends it, and after a console restart it goes out by itself again.
- **Changed:** On exit the program unmounts several mounted `.ffpkg` at the same time, at most about 25 seconds in total; before, one after another, up to 35 seconds per drive when unmounting got stuck.
- **Fixed:** When run as administrator, the program could vanish without a message when a window was closed – a hard abort in the drag-and-drop hook. The hook now calls the interface only from the main window's timer.
- **Fixed:** If the line stalled for 3 seconds while a service was being sent, the transfer was cut off and the loader received half a payload. Sending now allows 30 seconds per step.
- **Fixed:** Before sending a favorite by itself, the program asks its port once more – for ftpsrv and klogsrv also the configured one. A running service is no longer sent twice.

## v2.0.8 – 2026-12-18

- **New:** Button 13 “Orbit-Play-PS5” under CONSOLE: sends the Orbit Play helper to the PS5, shows the trust code and downloads the desktop app for your system, verified and with a progress bar while setting it up as well; plus its own guide in five languages.
- **New:** “Console & payloads” lists the Orbit Play helper with port 34179 among the services.
- **New:** Orbit Play asks you to quit the running desktop app before replacing the portable Windows or macOS app, finds the app even without a Start menu entry, reports cancelled setups, locked folders and a version that does not match the helper, and cleans up partial downloads itself.
- **New:** With the target format `.pkg` (tasks 5 and 6, PKG / FPKG page), the package's compression level, workers and verification are now right in the row next to TARGET FORMAT instead of only in the options; fields without effect on the package are hidden there.
- **Changed:** Switching tasks and views is faster: the picture of the left sidebar is scaled only once per window size instead of on every switch (measured: from CONSOLE back to CONVERT about 0.15 instead of 0.7 seconds).
- **Fixed:** Without a saved compression level, the PKG / FPKG page showed “9 – Maximum” but packed images with level 6; the level shown now applies.
- **Fixed:** With the target format `.pkg`, the log said “Integrated in this run: AMPR EMU, PlayGo” and right after it that the integration has no effect on a package; the first line is no longer written there.
- **New:** When started from source, `--help` and `--version` show the switches and the version right away; until now the program asked for administrator rights and opened the window.
- **Fixed:** A package (.pkg, PS4 or PS5) as source always appended the Title ID to the name, even with the template `{name}`; now `{name}` stands for the game title without ID there, and if you want the ID, use `{title} [{title_id}]`.
- **Changed:** If a package in a batch conversion would end up with the same name with `{name}` as another source (a second package, a game folder or an image), it keeps the Title ID; packages that are not built (DLC, retail) do not count.
- **Changed:** Before overwriting a file of the same name, the question now names the Title IDs of the existing file and of the source and warns if it is a different game (then with “No” preselected) – such as the other regional version of a package that got the same name with `{name}`.
- **New:** If a package gets fewer PlayGo chunks than the game uses (on the console the game would then wait for a “download”), the log warns after the build; the FAQ explains it and advises rebuilding packages from versions up to 2.0.5, which had only one chunk.
- **Fixed:** When building a package, the report said “nothing needed” for a game without a PlayGo table of its own, although the package then gets only one chunk and the game may wait for a “download” on the console; a hint now recommends the folder or an image instead.
- **New:** If a game lacks its PlayGo table, the package build (PKG / FPKG, tasks 5 and 6) asks once per run whether Dump Forge should fetch it from Sony's update server (only versions on Sony's update list, usually the latest), “No” is preselected, and `--cli` fetches nothing.
- **Fixed:** The AMPR trace assistant now tells you before the first run if your title cannot record anything (Unity or without libSceAmpr), instead of letting you play up to five runs.
- **Fixed:** If only the trace is missing after playing, the trace assistant reports that the emulator ran instead of “the game is probably still running”.
- **Changed:** When packing without the originals, the program no longer points Unity titles to a profile from console traces – none is produced for them.
- **Fixed:** In the LZ4 asset pack, the message “nothing to pack” carried the marker of the zstd path; it now reads [AMPR-PACK].
- **Changed:** The PKG / FPKG page now follows the output name template as well; only the folder when extracting is still named “Title [PPSA…]”.
- **Fixed:** On Linux the program now puts the manual, the FAQ and the guides into the folder `~/PS5ImageConverterPro/Hilfe` before opening them, so that a Snap browser such as Ubuntu’s Firefox finds them as well; it could not read them from the temp folder.
- **Changed:** The startup searches for a new version of the program and for AMPR EMU NG run once per calendar day instead of at the earliest 24 hours after the last search.
- **Fixed:** A PS5 package with integrations converted to .exfat, .ffpfs or .ffpfsc was still named “Title [PPSA…]” while the overwrite question checked a different name; an existing file was then replaced without asking.
- **Fixed:** BACKPORT did not read libraries from position 65 of the import list on; system modules such as SceShellCore have up to 77.
- **Changed:** The trace assistant also looks for libSceAmpr in the modules next to the eboot.bin and recognises Unity only by two markers.
- **Fixed:** On the command line (`--cli`), every question and its automatic answer appear in the output; without `--yes` a run used to end with return code 1 and no reason, for instance when the pre-check reported little free memory.
- **Fixed:** On the command line the program no longer sends the result to the PS5 even if “Send result to PS5 after a successful run” is ticked in the window; with `--quiet` the reason for a refusal now appears on stderr.
- **Fixed:** On the command line, a target format the task does not offer is now an input error (exit code 2); until now `--task 1 --format pkg` built a .ffpfsc, gave a wrong reason and reported success.
- **Fixed:** If you change the game folder between two package builds, the new state now counts; until now the program kept asking for the PlayGo table although it was in the folder by then.
- **Fixed:** With a .pkg as the source the program contradicted itself about PlayGo: task 7 said “not needed”, task 1 asked anyway. What counts now is what the game declares, an automatic tick also applies in task 1, and the log names files that only stem from the package build.
- **Fixed:** If another task started and succeeded while the PKG / FPKG page was still unpacking, the page took that for its own conversion and, if so chosen, deleted the package although no image existed; now nothing else starts meanwhile, and only its own run counts.
- **Fixed:** “Shut down after success” was silently skipped after a conversion through the PKG / FPKG page if the program was still deleting the package or the working folder.
- **Fixed:** For an `.ffpfs` that wraps another image, the report said “not needed” for AMPR EMU, PlayGo and DLC although nobody had looked inside the game; it now says that it cannot tell.
- **Fixed:** “Rebuild index only” in the AMPR EMU Manager took every folder unpacked from a .pkg for an APR title and added AMPR EMU; if the game does not import libSceAmpr at all, the program now asks.
- **Fixed:** At 100 % Windows scaling, the log on the PKG page stays readable on low screens (1280 × 1024, 1600 × 900), and the Spanish interface shows the highest compression level in full in its field.
- **Fixed:** The Y2JB Updater uses the FTP port from the settings that the program has just checked, instead of trying several ports.
- **Fixed:** A `.ffpkg` unpacked with administrator rights left write-protected files, so AMPR EMU and asset packs failed there with "Access denied"; new folders are no longer write-protected, and folders unpacked earlier work as well.
- **Fixed:** If the program was closed while it had a `.ffpkg` mounted as a drive to read its title and image, the drive stayed behind and the file was locked until a restart. The program now unmounts it when it ends.
- **Updated:** Dump Forge 0.6.3 → 0.6.4, the console ELF with AMPR EMU NG 0.5.3.
- **Updated:** Kraken Mount 0.4.5 → 0.5.1 (now also takes PS4 games, also from the M.2 SSD, and bundles AMPR EMU NG 0.5.3; the manual and FAQ say so), PS5Upload 13.1.29 → 13.1.40, PS5 Cooling & System Center – Pro 2.11.0 → 2.14.0 and PS5 Cleanup 1.7 → 1.8.
- **Updated:** Web File Manager 1.16 → 1.17 (resumes interrupted transfers), kstuff-ng 1.04 → 1.05, PrefBar 0.3.1 → 0.4.0 (adds a tile to the media section on start) and ftpsrv 0.22 → 0.23.
- **Updated:** Garlic SaveMgr 2.0.4 → 2.0.6 (imports ZIP archives with several saves) and PatchDL 0.3.15 → 0.3.17.

---

## v2.0.7 – 2026-12-10

- **Changed:** The PKG / FPKG page sets a minimum window size, so you normally no longer need to scroll there.
- **Fixed:** Cut-off elements, texts that stayed German in the other languages and several cancel and error paths.
- **Fixed:** The update search in Game Info shows its final message even without results, and on Linux and macOS a cancelled run no longer counts as successful.
- **Updated:** Dump Forge 0.6.2 → 0.6.3, AMPR EMU NG 0.5.2 → 0.5.3, PS5Upload 13.1.6 → 13.1.29, PS5 Cooling & System Center – Pro 2.5.4 → 2.11.0, Kraken Mount 0.4.4 → 0.4.5, PS5 Cleanup 1.5 → 1.7, garlic-worker 1.7.5 → 1.7.9 and PatchDL 0.3.13 → 0.3.15.
- **Updated:** WebKit Autoloader 0.9.0, Web File Manager 1.16, Garlic SaveMgr 2.0.4, Garlic Worker, NeoEnabler 0.8.0, ps5-exporter 0.3.2, Unified Autoloader 0.1.8, PS Patch System and the German system language payload 0.4.
- **Removed:** OnionHEN 1.0.0-beta2; only OnionHEN 0.9.0 is bundled now, and “Updates” no longer offers anything newer for it.

---

## v2.0.6 – 2026-12-05

- **New:** Once a day at program start the program looks on GitHub for a newer version of itself and offers to download it after you confirm; it can be switched off in the settings under “NEW VERSION OF THIS PROGRAM”.
- **New:** Images built with Dump Forge get the newest AMPR EMU NG from the version store instead of the one Dump Forge brings along.
- **Changed:** Starting a title on the PS5 reads the console’s kernel log and says whether it really started or with which code the console refused it; the library marks registered titles without a reachable source as “No source”.
- **Changed:** From firmware 12 on, BACKPORT and the library decide by the SDK of the game’s programs; a higher firmware in param.json is only shown as a note.
- **Fixed:** Text on bright background images stays readable, and resuming a PS4 update checks every part that was already downloaded again.
- **Updated:** Dump Forge 0.6.1 → 0.6.2, AMPR EMU NG 0.5.1 → 0.5.2, Payload Manager 0.6.5 → 0.6.6, PS5Upload 13.1.1 → 13.1.6, PS5 Cooling & System Center – Pro 2.5.3 → 2.5.4, PS5 Cleanup 1.4 → 1.5, kstuff-ng 1.03 → 1.04 and PS5 Disk Space Analyzer 1.6.1 → 1.6.2.

---

## v2.0.5 – 2026-12-04

- **Fixed:** The ShadowMount+ files config.ini and profiles.ini come back byte for byte after editing, also in format 2, with a byte order mark or when not saved in UTF-8, and the program reads the file again right before writing it.
- **Fixed:** BACKPORT recognises PS4 games by their eboot.bin and, when in doubt, builds no backport and says so; plus many fixes from a full review, among them the image editor's error messages in all five languages.
- **New:** 13 more payloads under “Console & payloads” (among them kstuff-ng, LiveShell, PS5Save, ps5-smbd and etaHEN, plus OnionHEN 1.0.0-beta2 next to 0.9.0); “Updates” checks them through itsPLK’s payload mirror.
- **Updated:** Kraken Mount 0.4.3 → 0.4.4, PS5Upload 13.0.16 → 13.1.1 and PS5 Cooling & System Center – Pro 2.3.2 → 2.5.3.

---

## v2.0.4 – 2026-12-02

- **Fixed:** A PS4 game in an image did not start on the console without a param.json next to its param.sfo; the program now checks for it, and on build and in task 8 offers to create, complete or replace it (command line: --param-json-reparieren).
- **Fixed:** Direct downloads no longer mix two versions of one package under the same file name, and “Updates” no longer asks a source again within the hour (GitHub counts even answers of “unchanged” against its limit).
- **Fixed:** Batch conversion from folder to folder could delete the wrong target folder, and closing the program could delete a finished result when a parent folder of the target started with “ps5conv_”.
- **Fixed:** Resuming task 2 after “dump incomplete” built a half game; the saved state now carries the source and the result of the completeness check.
- **Fixed:** The readers for PFS, UFS2 and exFAT images are hardened against implausible sizes and names, and task 8 reports an error in the param.json as FAILED instead of a warning.
- **Changed:** Source and target may be in the same format with every integration, also AMPR EMU in the Normal method; with administrator rights the program no longer loads or fills packages installed afterwards from the settings folder.
- **Updated:** PS5Upload 13.0.13 → 13.0.16 and PS5 Cooling & System Center – Pro 2.3.0 → 2.3.2.

---

## v2.0.3 – 2026-11-30

- **Fixed:** BACKPORT no longer puts PS5 replacement libraries into a PS4 game and instead says whether the target firmware needs a backport at all.
- **Fixed:** The backport folder only gets the replacement libraries the chosen target firmware needs instead of always the full set.
- **Updated:** Kraken Mount 0.4.2 → 0.4.3 (with fan control) and Dump Forge 0.6.0 → 0.6.1 including the command line (can build a separate package for each add-on).
- **Updated:** PS5Upload 13.0.5 → 13.0.13, Payload Manager 0.6.4 → 0.6.5, PS5 Cooling & System Center – Pro 1.99.0 → 2.3.0, PS5 Cleanup 1.3 → 1.4 and ps5debug-NG 1.3.2 → 1.3.3.
---

## v2.0.2 – 2026-11-29

- **Fixed:** After a BACKPORT to firmware 4 to 6, some games crashed at start because a needed replacement library was missing; the program now also picks the libraries that other replacement libraries need themselves (measured with Valheim on FW 4.03).
- **Fixed:** Newer Unity games stayed on a black screen without an error message after a BACKPORT to firmware 4 or 5 (measured with Valheim on FW 4.03).
- **Fixed:** Newer Unity games did not accept a controller after a BACKPORT to firmware 4 to 6 and asked for one to be connected; controls and vibration now work (measured with Valheim on FW 4.03).
- **Changed:** When a game wants to open the PlayStation Store after a BACKPORT to firmware 4 to 6, which that firmware does not support in this form, it is now told that this is not possible instead of waiting for a dialog that never appears.

- **New:** Batch conversion and AIO conversion accept PS4 and PS5 packages (.pkg) as a source – base and updates of a PS4 game are bundled into one game – and also build a PS5 package (.pkg) from game folders and images.
- **Fixed:** FileZilla started with the FILEZILLA button accepts files and folders dragged in from Explorer again; it now runs without the program's administrator rights.
- **Fixed:** Packages and images built by the “PKG / FPKG” page with Dump Forge got a permission list that excluded the signed-in user; they now inherit the permissions of the target folder.
- **Fixed:** A PS4 package with “PPSA” or “PPSS” in the label part of its content ID (such as PPSSPP) was taken for a PS5 metadata package.
- **Fixed:** Cancelling while a zstd pack is built takes effect at once instead of after the current file, and “Updates” reports an unreadable newer release as unclear instead of up to date.
- **Fixed:** A foreign image with path characters in file names could write outside the target folder when unpacked; such images are now refused.
- **Fixed:** An existing result is only replaced after the questions – whoever declines or cancels there keeps it.
- **Fixed:** With administrator rights, the WebKit host now only starts as a verified copy, and a downloaded installer only with a valid signature.
- **Fixed:** Further bugs from a full review, among them reading the autoloader list, in “EDIT IMAGE”, on the “PKG / FPKG” page, when sending after success and on port 8888 (zftpd or web file manager).
- **Changed:** A package from Dump Forge 0.6.0 no longer carries an AMPR runtime (Kraken Mount brings its own); when converting, Forge inserts ampr-emu-ng, and the question before the build says so.
- **Changed:** Without a chosen version, AMPR EMU follows the packs in the game: without packs the newest regular one, with LZ4 packs the newest pack-capable one, with a zstd pack the newest NG version.
- **Changed:** Button 5 of the CONSOLE bar is now called “Cooling & System Center - Pro”.
- **Updated:** BFpilot 0.4.4 → 0.5.0 (multilingual: German, English, French, Italian) with SMB shares and an archive service.
- **Updated:** Kraken Mount 0.3.1 → 0.4.2 (now also mounts images), Dump Forge 0.5.7 → 0.6.0, AMPR EMU NG 0.5.0 → 0.5.1, plus AMPR EMU 0.4.2.2 for the pack build.
- **Updated:** PS5Upload 12.6.24 → 13.0.5, Payload Manager 0.6.3 → 0.6.4, zftpd 1.7.0 → 1.7.1, garlic-savemgr 2.0 → 2.0.2 and PS5 Cooling & System Center – Pro 1.92.0 → 1.99.0.
- **Updated:** Web File Manager 1.14 → 1.15, Linux Flasher 1.6.4 → 1.6.5, Home Hider 2.0.0 → 2.1.0, PoorDS4 rc51 → 0.2.0 and WebKit Autoloader 0.6.0 from a pre-release to the release.
- **Removed:** The older ftpsrv-ps5 1.15-ng is no longer bundled.
---

## v2.0.1 – 2026-11-23

- **New:** The corrections for missing functions cover four more cases and leave a function the firmware does have untouched (measured on FW 12.00, not yet tried with a real backport); title profiles still work as measured on the console.
- **Changed:** The “Backport needed” question recognises an already lowered game by its programs, not the param.json – for game folders, .ffpkg, .exfat, .ffpfs, .ffpfsc and .pkg, without unpacking.
- **New:** The KLOG window highlights the kernel message “Call to unpatched function” and points out that the game usually lacks a replacement library.
- **New:** Before a package is built, the program now says when Dump Forge would replace the game's AMPR runtime (even ampr-emu-ng) with its own, and names the way to keep it: an image from tasks 1 to 6, started with ShadowMount+.
- **Changed:** With AMPR EMU and an LZ4 asset pack, the TEMP FOLDER field now appears only when it is already clear before the start that the run needs an intermediate folder (a pack profile of the user next to the game folder, a title profile with several groups) – no longer for every game.
- **Changed:** In the BACKPORT window you only choose the firmware; backup, replacement libraries and compensation for missing functions always run by themselves, the checkboxes and fields are gone.
- **Changed:** The BACKPORT window is tidied up: the game name is large, Title ID and version are small pills, the automatic steps are green ticks, and the notes are down to one sentence each.
- **Changed:** An unusable custom target value in the settings file no longer blocks BACKPORT – the log names it, and the value from the firmware table applies; a firmware reference from the settings file now also applies in the BACKPORT window.
- **Changed:** The manual, FAQ, guides and README were checked against the program in five languages and corrected; “Task 7 – PKG / FPKG” now comes before “Task 8 – Validator” (chapters 12 and 13).
- **Updated:** AMPR EMU NG 0.5.0, now the default for zstd asset packs, and Kraken Mount 0.3.1; the index-memory warning knows NG 0.5.0.
- **Updated:** Dump Forge 0.5.7 (console ELF and command line), elfldr 0.28, WebKit Autoloader 0.8.4 (0.8.2 and 0.8.3 are included as a choice too) and YT-Blocker 1.4r6.
- **Updated:** garlic-savemgr 2.0, PS5Upload 12.6.24 and PS5 Cooling & System Center – Pro 1.92.0.
- **Removed:** The older OnionHEN 0.0.13 is no longer included; only OnionHEN 0.9.0 is bundled.
- **Fixed:** When converting an already lowered image, the program sometimes still asked for a backport to firmware 12.
- **Fixed:** The manual said Dump Forge takes `fakelib` over into a package unchanged; for games with AMPR EMU it puts its own runtime there, and the log line for package builds now says so too.
- **Fixed:** Several hints were out of date: the compression level (1 = fastest), the ShadowMount+ config.ini warning, what a backup is missing (only the content ID) and “zstd not yet measured on the console”.
- **Fixed:** The bundled pack profiles for ASTRO BOT and EA Sports UFC 6 never applied to real PS5 dumps, because the program looked for the title ID only in the param.sfo, which PS5 dumps do not have; it now also reads the param.json.
- **Fixed:** In the BACKPORT window, text in the file table was cut off at display sizes from 125 % (the “Kind” column, at 200 % also file names and status); the columns now grow with it, the SDK number is centred, and the warning sentence wraps at the window width.
- **Fixed:** BACKPORT counts failed corrections in its error count, and closing the window while the corrections run brings the cancel message instead of “Done”.
- **Fixed:** A game folder whose BACKPORT was cancelled after the eboot.bin counted as “already lowered”; the modules in sce_module now count too.
- **Fixed:** After a BACKPORT to firmware 4 to 6, some games stopped right at the start with “Failed to create the heap”: the adjusted libc passed the older firmware a flag it does not know. BACKPORT now adjusts these places too (measured with GTA V on FW 4.03).
- **Fixed:** When Dump Forge converts a .pkg straight into an image, the report now names the exchange of the AMPR runtime; a “BACKPORT needed” that rests on the param.json alone now says so.
- **Fixed:** Deliberately damaged packages and images can no longer hold up the source check for minutes or make it end with an error.
- **Fixed:** In the English, Spanish, French and Italian manuals and in the FAQ, examples showed German or English placeholders such as `<PS5-Adresse>`; they are now in the language of the document.
- **New:** Four more payloads are bundled: NTFS Browser 1.4.0, NoUpdate 1.0.0, Linux Flasher 1.6.4 and PS5 Cleanup 1.3; the three with a web interface appear in the payload table under CONSOLE.
- **New:** Before a package is built, the log also names a damaged picture in sce_sys when the source is an image (.ffpkg, .exfat, .ffpfs, .ffpfsc), not only a game folder.
- **Fixed:** When a folder is copied from the console, a file name with a backslash or “..” can no longer lead outside the target folder, and a broken transfer no longer leaves a cut file under its final name.
- **Fixed:** If the PC drive runs full while a single file is fetched from the console, the transfer is still read to the end, so ftpsrv on the console stays usable.
- **Fixed:** Closing the program while an archive is being unpacked as the source now asks first, stops 7-Zip and removes the half-unpacked folder.
- **Fixed:** config.ini and profiles.ini of ShadowMount+, autoload.txt and the KLOG payload on USB are written through a temporary file, so a broken connection never leaves a half file on the console.
- **Fixed:** The Updates button no longer stores the WebKit Autoloader host (.exe/.py) without a checksum, and a tool with several files is stored completely or not at all.
- **Fixed:** “Edit image” keeps an undo journal that cannot be read (as .undo.defekt) and warns that the image may be half written, and it no longer saves over an undo journal that is still pending.
- **Fixed:** After converting from “Edit image”, the main window gets its target format back; on exFAT images with clusters below 4 KiB, saving no longer writes into neighbouring clusters.
- **Fixed:** A pasted PS5 update address whose file name contains a backslash or “..” is refused.
- **Fixed:** PS4 PKG Dump & Image Converter no longer lays an update that is not newer than the chosen base game over it, and a second update with the same version is named in the log instead of being dropped silently.
- **Fixed:** PS4 PKG Dump & Image Converter: a licence-only DLC without game data no longer stops the run; a failed or cancelled run removes its half package or half image (.partial), and a time limit is reported as such.
- **Fixed:** When base game and update are merged into one PS4 package, the space check now also counts the finished package on the same drive.
- **Fixed:** The game info no longer reads a whole PS5 .pkg into memory to find its update address.
- **Changed:** The Updates button no longer asks GitHub about DPI v2 (its project has no releases), so a full check stays below the limit of 60 requests per hour.

---

## v2.0.0 – 2026-11-19

- **New:** PKG / FPKG looks like tasks 1 to 6 (add-ons, source check, progress), and Dump Forge alone builds packages – from game folders and images, without an intermediate folder.
- **New:** A game with LZ4 or zstd packs becomes an FPKG because Dump Forge unpacks the packs during the build; a PS4 package from a packed dump folder is refused.
- **New:** A chosen game appears on PKG / FPKG immediately, its size is counted afterwards and much faster than before, and unreadable folders show “at least X” instead of “unknown”.
- **New:** AMPR EMU, DLC EMU and PlayGo ask before the run if the game needs them and does not bring them; one more question appears if the game demands more firmware than the console has.
- **New:** The program sets the PlayGo and DLC checkboxes itself when you choose a game, and the sidebar shows the SDK level when the firmware is not in the param.json.
- **New:** For archives as a source, the program shows the TEMP FOLDER, asks where to unpack first, counts the unpacked size in the space check, and SETTINGS gets a WORKING FOLDER (TEMP) entry.
- **New:** In the Asset Pack window, the PACK button builds zstd packs directly into a finished game folder.
- **New:** If a game folder contains links, junctions or other reparse points that Dump Forge refuses, the log warns before the start, and the refusal appears in the language of the window.
- **Changed:** Drop-down lists are as wide as their longest entry, “Asset Pack” fits completely in the field of task 1 at every scaling, and the progress bar of the button row has rounded corners.
- **Changed:** The tooltip stays on the screen, and the automatic NG search shows its status in the settings.
- **Updated:** Dump Forge 0.5.6 (console ELF and command line), Kraken Mount 0.3.0, PS4Mount 0.8.0, NeoEnabler 0.7.0 and garlic-worker 1.6.6.
- **Updated:** PS5Upload 12.6.11, PS5 Cooling & System Center – Pro 1.88.0, ProsperoMgr 1.2.1, MemDBG 20261112 and PatchDL 0.3.13.
- **Fixed:** A finished package is kept when saving it fails, and START no longer stays locked when a game is removed from the list during the check.
- **Fixed:** The source check sets the checkboxes reliably even when a slow source makes it take longer, and switching the task no longer leaves foreign checkboxes behind.
