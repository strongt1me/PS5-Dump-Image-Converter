# Changelog (English) – PS5 Dump & Image Converter

This English changelog starts with v2.0.0 and describes in plain language what changed for you as a user. The newest version is at the top. Earlier versions are listed in German in [CHANGELOG.md](CHANGELOG.md). Purely technical changes (for example to the build process or internal tests) are left out on purpose.

> **In short (v2.0.7):** Fixes from a full review, a minimum size for the PKG / FPKG page and new versions of Dump Forge, AMPR EMU NG and many bundled payloads.

---

## v2.0.8 – in preparation

- **New:** Button 13 “Orbit-Play-PS5” under CONSOLE: sends the Orbit Play helper to the PS5, shows the trust code and downloads the desktop app for your system, verified and with a progress bar while setting it up as well; plus its own guide in five languages.
- **Fixed:** A PS5 package (.pkg) as source always appended the Title ID to the name, even with the template `{name}`. Now `{name}` stands for the game title without ID there; if you want the ID, use `{title} [{title_id}]`.
- **Changed:** If two games in a batch conversion would end up with the same name with `{name}`, those keep the Title ID.
- **Fixed:** Orbit Play now finds the desktop app installed by its setup even without a Start menu entry; if your PS5's address is not known yet, the start message no longer shows a “?”.
- **Fixed:** The AMPR trace assistant now tells you before the first run if your title cannot record anything (Unity or without libSceAmpr), instead of letting you play up to five runs.
- **Fixed:** If only the trace is missing after playing, the trace assistant reports that the emulator ran instead of “the game is probably still running”.
- **Changed:** When packing without the originals, the program no longer points Unity titles to a profile from console traces – none is produced for them.
- **Fixed:** In the LZ4 asset pack, the message “nothing to pack” carried the marker of the zstd path; it now reads [AMPR-PACK].
- **Changed:** The PKG / FPKG page now follows the output name template as well; only the folder when extracting is still named “Title [PPSA…]”.
- **Changed:** The search for a new version of the program runs once per calendar day instead of at the earliest 24 hours after the last search.
- **Updated:** Dump Forge 0.6.3 → 0.6.4, the console ELF with AMPR EMU NG 0.5.3.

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
