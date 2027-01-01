"""Dump Forges englische Meldungen in der Sprache des Programms.

Dump Forge schreibt seine Protokollzeilen, Fehlertexte und Befunde englisch. Dieses Modul kennt die Wortlaute, die Dump Forge 0.7.3
an Testspielen schrieb (20 Messreihen am 28.12.2026: Ordner, Abbilder und Pakete, PS5 und PS4, mit Absicht kaputte Quellen), dazu
Wortlaute aus Forges Quelltext, die sich mit den Testspielen nicht ausloesen liessen, und gibt sie mit den Texten ``ps5pkg.forge_*``
wieder. Was es nicht kennt, bleibt, wie Forge es schreibt - nichts wird verschluckt.

Eine zweite Messung am selben Tag (12 831 Ausgabezeilen, 539 verschiedene Wortlaute: beschaedigte Abbilder, Pakete, Packs und
``ampr_emu.index``) hat die Gruende ergaenzt, die bis dahin englisch im Satz standen (:data:`_INDEX_GRUENDE`, :data:`_PACK_GRUENDE`,
:data:`_PAKETSCHADEN_GRUENDE`, :data:`_ABBILD_GRUENDE`, :data:`_SONDER_GRUENDE`). Der Rahmen ``<Abbild>: <Grund>`` steht als letzter
Eintrag in :data:`FEHLER`; ein Grund, den keine Liste kennt, bleibt englisch - ebenso ein Text des Betriebssystems, der in der
Sprache des Systems kommt.

Die Wortlaute von Dump Forge 0.7.4 (PlayGo-Teile und Trophaeen im PS4-Paket, DLC nur mit Schluessel) sind am 01.01.2027 gemessen.

Die Tabellen sind Daten: ``(Muster, Textschluessel, Gruppe mit dem Grund, Gruende)``. Trifft ein Muster, fuellen seine Gruppen die
Platzhalter des Texts; steht in der genannten Gruppe einer der bekannten Gruende, tritt dessen Text an ihre Stelle, sonst bleibt dort
Forges Wortlaut. Die Reihenfolge zaehlt: Das erste Muster gilt, der Auffang fuer ``check: ...`` steht deshalb zuletzt. Seine Gruende
sind die Pruefschritte eines Pakets (``fpkg verify: cnt body digest``) und die Pruefpunkte eines Abbilds; ein Schritt, den die
Tabelle nicht kennt, bleibt englisch.

Zwei Dinge gehen ueber das einfache Einsetzen hinaus:

* Ein Grund kann selbst wieder einen Grund derselben Tabelle enthalten - eine Quelle in einer Quelle (``<Ordner> with zstd packs
  unpacked``), ein Pruefpunkt im Pruefpunkt (``inner image geometry: ...``). Solche Gruppen heissen ``innere...`` und werden mit
  derselben Tabelle uebersetzt (:func:`_grund`).
* Bei den Saetzen in :data:`AUFZAEHLUNG` ist der Grund eine Liste (``a, b, c``); jeder Teil wird fuer sich uebersetzt.

Gruende, die nicht gemessen, sondern als ganzer Text aus der Befehlszeile oder aus Forges Quelltext gelesen sind, stehen in
:data:`NUR_GELESEN`.
"""
from __future__ import annotations

import functools
import re
from typing import Callable

#: Forge schreibt dieselben Zeilen zur AMPR-Laufzeit unter drei Marken - je nachdem, ob es Packs entpackt, anlegt oder keine anfasst.
_MARKE = r"^(?:AMPR|zstd|LZ4): "
#: Der Name des Pruefpunkts zur ``ampr_emu.index`` (Vorabpruefung); dahinter steht Forges Urteil.
_INDEX = r"^ampr_emu\.index for a libSceAmpr title"

_SIGN_GRUENDE = (
    (r"^segment (?P<nr>\d+) runs past the end of the file$", "ps5pkg.forge_sign_grund_segment"),
    (r"^program headers past the end of the file$", "ps5pkg.forge_sign_grund_kopftabelle"),
    (r"^unsupported header entry size$", "ps5pkg.forge_sign_grund_eintragsgroesse"),
    (r"^not an x86-64 ELF version 1$", "ps5pkg.forge_sign_grund_kein_x86"),
    (r"^not a 64-bit little-endian ELF$", "ps5pkg.forge_sign_grund_kein_64bit"),
    (r"^not a whole PS5 or PS4 ELF header$", "ps5pkg.forge_sign_grund_kopf_unvollstaendig"),
)
_PLAYGO_GRUENDE = (
    (r"^one of its three playgo \.dat tables is missing$", "ps5pkg.playgo_grund_tabelle"),
    (r"^its file map places (?P<n>\d+)% of the game's bytes, not 90%$", "ps5pkg.playgo_grund_anteil"),
    (r"^an Unreal pak names chunk (?P<chunk>\d+) of (?P<von>\d+)$", "ps5pkg.playgo_grund_pak_chunk"),
    (r"^(?:playgo-ficm\.dat puts every file in chunk 0|every file is in chunk 0)$", "ps5pkg.playgo_grund_ein_chunk"),
    (r"^playgo-chunk\.dat is not a PS5 chunk table$", "ps5pkg.playgo_grund_keine_tabelle"),
    (r"^playgo-hash-table\.dat is damaged$", "ps5pkg.playgo_grund_hash_kaputt"),
    (r"^playgo-ficm\.dat does not match playgo-hash-table\.dat$", "ps5pkg.playgo_grund_passt_nicht"),
    (r"^the build is not Kraken-compressed$", "ps5pkg.playgo_grund_ohne_kraken"),
    (r"^an update keeps its base's layout$", "ps5pkg.playgo_grund_update"),
    (r"^playgo-hash-table\.dat's hashes are not strictly increasing$", "ps5pkg.playgo_grund_hash_reihenfolge"),
    (r"^playgo-chunk\.dat's size field is not its length$", "ps5pkg.playgo_grund_laenge"),
    (r"^playgo-scenario\.json is over (?P<grenze>\d+ \w+)$", "ps5pkg.playgo_grund_szenario_gross"),
    (r"^its chunk records and labels overlap$", "ps5pkg.playgo_grund_ueberlappt"),
    (r"^its chunk or scenario records do not match their counts$", "ps5pkg.playgo_grund_anzahl"),
    (r"^no chunk names a language$", "ps5pkg.playgo_grund_keine_sprache"),
    (r"^it declares (?P<n>\d+) chunks$", "ps5pkg.playgo_grund_chunkzahl"),
    (r"^it declares (?P<szenarien>\d+) scenarios, default (?P<vorgabe>\d+)$", "ps5pkg.playgo_grund_szenariozahl"),
    (r"^it declares (?P<szenarien>\d+) scenarios and has no playgo-scenario\.json$", "ps5pkg.playgo_grund_ohne_szenariodatei"),
    (r"^table (?P<nr>\d+) is outside the file$", "ps5pkg.playgo_grund_tabelle_ausserhalb"),
    (r"^scenario (?P<nr>\d+)'s chunk list is not in the table$", "ps5pkg.playgo_grund_szenario_liste"),
    (r"^scenario (?P<nr>\d+) names chunk (?P<chunk>\d+) of (?P<von>\d+)$", "ps5pkg.playgo_grund_szenario_chunk"),
    (r"^scenario (?P<nr>\d+) names a chunk twice$", "ps5pkg.playgo_grund_szenario_doppelt"),
    (r"^playgo-ficm\.dat names chunk (?P<chunk>\d+) of (?P<von>\d+)$", "ps5pkg.playgo_grund_ficm_chunk"),
    (r"^the game's files name (?P<n>\d+) chunks of (?P<von>\d+)$", "ps5pkg.playgo_grund_dateien_chunks"),
)
_PFS_GRUENDE = (
    (r"^version/magic$", "ps5pkg.forge_pfs_grund_kennung"),
    (r"^too short$", "ps5pkg.forge_pfs_grund_zu_kurz"),
)
_PAKET_GRUENDE = (
    (r"^no \\x7FFIH magic at offset 0$", "ps5pkg.forge_paket_grund_kennung"),
    (r"^(?P<n>\d+) bytes, shorter than a package header$", "ps5pkg.forge_paket_grund_zu_kurz"),
    (r"^this is a PS4 package \(\\x7FCNT at offset 0\)$", "ps5pkg.forge_paket_grund_ps4"),
    (r"^a licence-only DLC package has no image$", "ps5pkg.forge_paket_grund_schluesselpaket"),
)
_NAME_GRUENDE = (
    (r"^non-ASCII name \(PFS images hold ASCII names only\)$", "ps5pkg.forge_name_grund_nicht_ascii"),
    (r"^empty name$", "ps5pkg.forge_name_grund_leer"),
    (r"^'/' in a name$", "ps5pkg.forge_name_grund_schraegstrich"),
    (r"^control character in name$", "ps5pkg.forge_name_grund_steuerzeichen"),
    (r"^name longer than (?P<grenze>\d+) bytes$", "ps5pkg.forge_name_grund_zu_lang"),
    (r"^'\.' or '\.\.' as a name$", "ps5pkg.forge_name_grund_punkt"),
)
_AMPR_ALT = (
    (r"^the game's runtime$", "ps5pkg.forge_ampr_alt_spiel"),
    (r"^the game's ampr_emu (?P<fassung>\S+)$", "ps5pkg.forge_ampr_alt_spiel_fassung"),
    (r"^ampr-emu-ng (?P<fassung>\S+)$", "ps5pkg.forge_ampr_alt_ng"),
    (r"^the tracing runtime$", "ps5pkg.forge_ampr_alt_mitschnitt"),
    (r"^an ampr-emu-ng naming no version$", "ps5pkg.forge_ampr_alt_ohne_fassung"),
)
#: Wie Forge eine Quelle beschreibt. Die Huellen (entpackte Packs, Aenderungen, ein DLC daraus) stehen vor den Grundformen, weil
#: deren Muster sonst den Zusatz in den Pfad zoegen; was in der Huelle steckt (``innere``), wird wieder hier nachgeschlagen.
_QUELLART = (
    (r"^(?P<innere>.+) with zstd packs unpacked$", "ps5pkg.forge_quellart_zstd_entpackt"),
    (r"^(?P<innere>.+) with LZ4 packs unpacked \((?P<n>\d+) packed files in (?P<baende>\d+) volumes\)$", "ps5pkg.forge_quellart_lz4_entpackt"),
    (r"^(?P<innere>.+) as LZ4 packs \((?P<baende>\d+) volumes, made on demand\)$", "ps5pkg.forge_quellart_lz4_gepackt"),
    (r"^(?P<innere>.+) with (?P<n>\d+) edits$", "ps5pkg.forge_quellart_geaendert"),
    (r"^DLC (?P<kennung>\S+) of (?P<innere>.+)$", "ps5pkg.forge_quellart_dlc"),
    (r"^folder (?P<pfad>.+) \((?P<dateien>\d+) files, (?P<leer>\d+) empty dirs\)$", "ps5pkg.forge_quellart_ordner"),
    (r"^fpkg (?P<pfad>.+) \((?P<cid>[^()]+)\)$", "ps5pkg.forge_quellart_paket"),
    (r"^exfat (?P<pfad>.+) \((?P<kib>\d+) KiB clusters, (?P<n>\d+) clusters\)$", "ps5pkg.forge_quellart_exfat"),
    (r"^ffpkg (?P<pfad>.+) \(UFS2, (?P<kib>\d+) KiB blocks, (?P<n>\d+) files\)$", "ps5pkg.forge_quellart_ufs2"),
    (r"^(?P<pfad>.+) \((?P<innen>[^()]+\.\w+)\) \(UFS2, (?P<kib>\d+) KiB blocks, (?P<n>\d+) files\)$", "ps5pkg.forge_quellart_ffpfsc"),
    (r"^PFS image (?P<pfad>.+)$", "ps5pkg.forge_quellart_pfs"),
    (r"^PS4 package: pkg (?P<pfad>.+) \(PFS, (?P<kib>\d+) KiB blocks, (?P<n>\d+) files\)$", "ps5pkg.forge_quellart_ps4_paket"),
    (r"^file (?P<pfad>.+)$", "ps5pkg.forge_quellart_datei"),
)
_WEGLASSEN_GRUENDE = (
    (r"^generated by packaging; a stale copy$", "ps5pkg.forge_weglassen_grund_erzeugt"),
    (r"^runtime settings the game wrote$", "ps5pkg.forge_weglassen_grund_einstellungen"),
    (r"^reserved/SDK-generated directory$", "ps5pkg.forge_weglassen_grund_reserviert"),
    (r"^build-project file$", "ps5pkg.forge_weglassen_grund_projekt"),
    (r"^a dumper's entitlement record$", "ps5pkg.forge_weglassen_grund_berechtigung"),
    (r"^decryption sidecar from an extraction$", "ps5pkg.forge_weglassen_grund_entschluesselung"),
    (r"^build-project scenario sidecar$", "ps5pkg.forge_weglassen_grund_szenario"),
    (r"^Unreal Saved folder left by a run$", "ps5pkg.forge_weglassen_grund_unreal_saved"),
    (r"^Unreal runtime config written by a run$", "ps5pkg.forge_weglassen_grund_unreal_einstellungen"),
)
#: Was Forge an einem Programm repariert hat - mehrere Teile stehen mit Komma hintereinander (:data:`AUFZAEHLUNG`).
_REPARIEREN_GRUENDE = (
    (r"^older signature rewritten to the PS5 one$", "ps5pkg.forge_reparieren_grund_signatur"),
    (r"^version records realigned \(\+(?P<n>\d+) bytes at (?P<stelle>0x[0-9a-fA-F]+)\)$", "ps5pkg.forge_reparieren_grund_versionen"),
)
#: Die Dateien, die beim Paketbau entstanden sind statt aus der Quelle zu kommen (``check: source hashes: ...; made by the build:``).
_BAU_ENTSTANDEN = (
    (r"^(?P<pfad>.+) \(rewritten\)$", "ps5pkg.forge_bau_umgeschrieben"),
    (r"^(?P<pfad>.+) \(repaired\)$", "ps5pkg.forge_bau_repariert"),
    (r"^(?P<pfad>.+) \(generated\)$", "ps5pkg.forge_bau_erzeugt"),
)
#: Die Pruefschritte nach dem Bau eines Pakets (``check: fpkg verify: <Name> <Einzelheit>``, rund 36 Zeilen je Paket). Forge schreibt
#: sie nur nach bestandener Pruefung - ein gescheiterter Schritt kommt als Fehler. Alle Formen sind gemessen; FIH ist der Paketkopf,
#: CNT der Container dahinter, "outer" das aeussere Abbild, SI der Anhang am Ende der Datei.
_PV = r"^fpkg verify: "
_PAKET_PRUEFSCHRITTE = (
    (_PV + r"fih debug image signed byte (?P<byte>0x[0-9a-fA-F]+)$", "ps5pkg.forge_pv_fih_debug"),
    (_PV + r"fih format version 3 (?P<n>\d+)$", "ps5pkg.forge_pv_fih_version"),
    (_PV + r"cnt package digest$", "ps5pkg.forge_pv_cnt_paket"),
    (_PV + r"cnt digest-table digest$", "ps5pkg.forge_pv_cnt_tabelle"),
    (_PV + r"cnt header rollup digest$", "ps5pkg.forge_pv_cnt_kopf"),
    (_PV + r"cnt second rollup digest$", "ps5pkg.forge_pv_cnt_zweite"),
    (_PV + r"cnt body digest$", "ps5pkg.forge_pv_cnt_rumpf"),
    (_PV + r"cnt finalized-image digest$", "ps5pkg.forge_pv_cnt_fih"),
    (_PV + r"cnt descriptor pairs$", "ps5pkg.forge_pv_cnt_deskriptor"),
    (_PV + r"cnt image-key digest$", "ps5pkg.forge_pv_cnt_schluessel"),
    (_PV + r"cnt imagedigs digest$", "ps5pkg.forge_pv_cnt_imagedigs"),
    (_PV + r"cnt entry (?P<id>0x[0-9a-fA-F]+) digest Match$", "ps5pkg.forge_pv_cnt_eintrag_stimmt"),
    (_PV + r"cnt entry (?P<id>0x[0-9a-fA-F]+) digest SelfSlotZero$", "ps5pkg.forge_pv_cnt_eintrag_selbst"),
    (_PV + r"param\.json digest in GeneralDigests$", "ps5pkg.forge_pv_param_general"),
    (_PV + r"cnt general digest content$", "ps5pkg.forge_pv_general_inhalt"),
    (_PV + r"cnt general digest game$", "ps5pkg.forge_pv_general_spiel"),
    (_PV + r"cnt general digest header$", "ps5pkg.forge_pv_general_kopf"),
    (_PV + r"cnt general digest system$", "ps5pkg.forge_pv_general_system"),
    (_PV + r"cnt general digest playgo$", "ps5pkg.forge_pv_general_playgo"),
    (_PV + r"cnt general digest param$", "ps5pkg.forge_pv_general_param"),
    (_PV + r"cnt general digest target$", "ps5pkg.forge_pv_general_ziel"),
    (_PV + r"outer superblock is where the header says block (?P<nr>\d+)$", "ps5pkg.forge_pv_superblock_ort"),
    (_PV + r"outer superblock ICV$", "ps5pkg.forge_pv_superblock_icv"),
    (_PV + r"outer inode table digest$", "ps5pkg.forge_pv_inodetabelle"),
    (_PV + r"outer inode (?P<nr>\d+) block signatures (?P<n>\d+) block\(s\)$", "ps5pkg.forge_pv_inode_signaturen"),
    (_PV + r"outer blocks (?:match|decrypt to) their imagedigs entry (?P<schlecht>\d+) of (?P<n>\d+) sampled failed \((?P<bloecke>\d+"
     r") blocks, seed (?P<seed>\d+), policy (?P<regel>\d+)\)$", "ps5pkg.forge_pv_bloecke_stichprobe"),
    (_PV + r"outer blocks (?:match|decrypt to) their imagedigs entry (?P<schlecht>\d+) of (?P<n>\d+) failed$", "ps5pkg.forge_pv_bloecke_alle"),
    (_PV + r"outer uroot holds pfs_image\.dat and naps_pkg_layout\.dat (?P<liste>.+)$", "ps5pkg.forge_pv_uroot"),
    (_PV + r"outer flat-path table hashes the uroot names (?P<n>\d+) name\(s\), (?P<eintraege>\d+) table entries$", "ps5pkg.forge_pv_flt"),
    (_PV + r"license\.info names the content and the licence-only type$", "ps5pkg.forge_pv_lizenz"),
    (_PV + r"si playgo-chunk\.crc$", "ps5pkg.forge_pv_si_crc_ohne"),
    (_PV + r"si playgo-chunk\.crc (?P<n>\d+) bytes$", "ps5pkg.forge_pv_si_crc"),
)
#: Was Forge nach dem Schreiben eines Abbilds prueft (``check: ...``); in einer ``.ffpfsc`` dasselbe noch einmal fuer das Abbild darin.
_PRUEFPUNKTE = _PAKET_PRUEFSCHRITTE + (
    (r"^inner image (?P<innere>.+)$", "ps5pkg.forge_pruefpunkt_inneres"),
    (r"^geometry: raw volume at byte 0, (?P<sektor>\d+) B sectors, (?P<kib>\d+) KiB clusters$", "ps5pkg.forge_pruefpunkt_geometrie_exfat"),
    (r"^geometry: UFS2 at byte 0, (?P<kib>\d+) KiB blocks and fragments, (?P<bloecke>\d+) blocks = file length, (?P<gruppen>\d+) group"
     r"s of (?P<je>\d+)$", "ps5pkg.forge_pruefpunkt_geometrie_ufs2"),
    (r"^geometry: PFS v2 at byte 0, mode (?P<modus>0x[0-9a-fA-F]+), (?P<kib>\d+) KiB blocks, (?P<bloecke>\d+) blocks = (?P<n>\d+) byt"
     r"es, (?P<inodes>\d+) inodes$", "ps5pkg.forge_pruefpunkt_geometrie_pfs"),
    (r"^last group: (?P<bloecke>\d+) blocks, more than its (?P<meta>\d+) metadata blocks$", "ps5pkg.forge_pruefpunkt_letzte_gruppe"),
    (r"^root directory: mode (?P<modus>[0-7]+)$", "ps5pkg.forge_pruefpunkt_stammordner"),
    (r"^container: (?P<datei>.+), (?P<n>\d+) bytes in (?P<bloecke>\d+) PFSC blocks \((?P<komprimiert>\d+) compressed\), stored in (?P<"
     r"gespeichert>\d+) bytes \((?P<prozent>\d+)%\)$", "ps5pkg.forge_pruefpunkt_container"),
)
#: Punkte der Vorabpruefung, die erfuellt sind (``readiness [ok] <Name>: <Einzelheit>``).
_PUNKT = (
    (r"^eboot\.bin present: the title module is the package root's eboot\.bin$", "ps5pkg.forge_punkt_eboot"),
    (r"^param\.json present: a PS5 title uses param\.json, not param\.sfo$", "ps5pkg.forge_punkt_param"),
    (r"^no param\.sfo: a param\.sfo makes the launch path treat the title as PS4$", "ps5pkg.forge_punkt_keine_sfo"),
    (r"^content id: (?P<cid>.+) \((?P<n>\d+) chars\)$", "ps5pkg.forge_punkt_cid"),
    (r"^icon0\.png and icon0\.dds present: both are carried as container entries$", "ps5pkg.forge_punkt_icon"),
    (r"^sce_sys/about/right\.sprx present: the rights module a debug package ships$", "ps5pkg.forge_punkt_right"),
    (r"^eboot\.bin module magic: PS4 SELF wrapper \((?P<bytes>\[[^\]]*\])\)$", "ps5pkg.forge_punkt_kennung_ps4"),
    (r"^eboot\.bin module magic: PS5 SELF wrapper \((?P<bytes>\[[^\]]*\])\)$", "ps5pkg.forge_punkt_kennung_ps5"),
    (r"^eboot\.bin module magic: raw ELF \((?P<bytes>\[[^\]]*\])\)$", "ps5pkg.forge_punkt_kennung_elf"),
    (r'^drm: applicationDrmType is rewritten to "standard" in the package; a free or upgradable value makes the console'
     r" lock the title$", "ps5pkg.forge_punkt_drm"),
    (_INDEX + r": eboot\.bin imports libSceAmpr; the package or image will carry an ampr_emu\.index generated from its files \(the fol"
     r"der has none\)$", "ps5pkg.forge_punkt_ampr_index"),
    (_INDEX + r": the game's ampr_emu\.index matches its LZ4 packs record by record \((?P<n>\d+) files\)$", "ps5pkg.forge_punkt_ampr_index_lz4"),
    (_INDEX + r": eboot\.bin imports libSceAmpr and the folder's ampr_emu\.index matches its (?P<n>\d+) files$",
     "ps5pkg.forge_punkt_ampr_index_passt"),
    (r"^module names match eboot\.bin: eboot\.bin loads these in another letter case; a game folder or \.ffpkg built here takes the eb"
     r"oot's spelling, the source is left as it is: (?P<liste>.+)$", "ps5pkg.forge_punkt_modulnamen"),
)
#: Punkte der Vorabpruefung, die nicht erfuellt sind (``readiness [warning] not met: <Name> (<Einzelheit>)``). Zur ``ampr_emu.index``
#: haengt Forge an sein Urteil, was mit der Datei weiter geschieht (``innere``), und nennt eine Beispieldatei (``innere2``); beide
#: Saetze stehen am Ende dieser Tabelle. Beanstandet die AMPR-Laufzeit die Datei, nennt Forge deren Grund (``innere3``); die
#: Wortlaute dieser Pruefung stehen ganz am Ende.
_PUNKT_2 = (
    (r"^icon0\.png and icon0\.dds present \(both are carried as container entries\)$", "ps5pkg.forge_punkt_icon"),
    (r"^sce_sys/about/right\.sprx present \(the rights module a debug package ships\)$", "ps5pkg.forge_punkt_right"),
    (r"^eboot\.bin present \(the title module is the package root's eboot\.bin\)$", "ps5pkg.forge_punkt_eboot"),
    (r"^param\.json present \(a PS5 title uses param\.json, not param\.sfo\)$", "ps5pkg.forge_punkt_param"),
    (r"^no param\.sfo \(a param\.sfo makes the launch path treat the title as PS4\)$", "ps5pkg.forge_punkt_keine_sfo"),
    (r"^content id \(no contentId in sce_sys/param\.json\)$", "ps5pkg.forge_punkt_cid_fehlt"),
    (r"^content id \((?P<cid>.+) \((?P<n>\d+) chars\)\)$", "ps5pkg.forge_punkt_cid"),
    (r"^eboot\.bin module magic \(unknown \((?P<bytes>\[[^\]]*\])\)\)$", "ps5pkg.forge_punkt_kennung_unbekannt"),
    (r"^eboot\.bin module magic \(genuine SELF \((?P<bytes>\[[^\]]*\])\)\)$", "ps5pkg.forge_punkt_kennung_echt"),
    (_INDEX + r" \(the game is in (?P<art>\S+) asset packs and has no ampr_emu\.index: the AMPR runtime finds a packed file only throu"
     r"gh its record there, so none would be served from anything that keeps the packs\)$", "ps5pkg.forge_punkt_ampr_index_fehlt_packs"),
    (_INDEX + r" \(the folder's ampr_emu\.index could not be read: (?P<innere>.+)\)$", "ps5pkg.forge_punkt_ampr_index_nicht_lesbar"),
    (_INDEX + r" \(the folder's ampr_emu\.index is not a readable AMPRIDX3 index: (?P<innere>.+)\)$", "ps5pkg.forge_punkt_ampr_index_kein_index"),
    (_INDEX + r" \(the folder's ampr_emu\.index is stale \((?P<fehlend>\d+) listed missing, (?P<unbekannt>\d+) unlisted, (?P<groessen>"
     r"\d+) sizes differ; (?P<innere2>.+?)\): (?P<innere>.+)\)$", "ps5pkg.forge_punkt_ampr_index_veraltet"),
    (_INDEX + r" \((?P<innere3>.+); (?P<innere>(?:it goes as it is into|a package, image or folder made from it) .+)\)$",
     "ps5pkg.forge_punkt_ampr_index_beanstandet"),
    (r"^it goes as it is into a package, image or folder that keeps the packs; unpacking the asset packs or making new zstd packs writ"
     r"es a fresh one, and so does Rebuild AMPR index$", "ps5pkg.forge_index_folge_zstd"),
    (r"^it goes as it is into a package, image or folder that keeps the packs; unpacking the asset packs writes a fresh one$",
     "ps5pkg.forge_index_folge_packs"),
    (r"^a package, image or folder made from it carries one generated from its files$", "ps5pkg.forge_index_folge_neu"),
    (r"^(?P<pfad>.+) is listed but missing$", "ps5pkg.forge_index_beispiel_fehlt"),
    (r"^(?P<pfad>.+) is listed at (?P<soll>\d+) bytes, (?P<ist>\d+) on disk$", "ps5pkg.forge_index_beispiel_groesse"),
    (r"^(?P<pfad>.+) is not listed$", "ps5pkg.forge_index_beispiel_unbekannt"),
    # Die Pruefung der AMPR-Laufzeit (vendor ``ampr_index.rs``: ``check``, ``path_problem``) - aus Forges Quelltext gelesen: 30 Messlaeufe am
    # 28.12.2026 (Ordner mit und ohne Packs, 14 Arten Schaden) haben dieses Urteil nicht ausgeloest.
    (r"^ampr_emu\.index is not one the AMPR runtime accepts: (?P<innere>.+)$", "ps5pkg.forge_index_urteil_laufzeit"),
    (r"^it has no AMPRIDX3 header$", "ps5pkg.forge_index_urteil_kennung"),
    (r"^its header names another version or record size$", "ps5pkg.forge_index_urteil_version"),
    (r"^it lists no file$", "ps5pkg.forge_index_urteil_leer"),
    (r"^it lists more files or path bytes than the runtime takes$", "ps5pkg.forge_index_urteil_zu_viel"),
    (r"^its hash table is not a power of two at least as large as its records$", "ps5pkg.forge_index_urteil_tabelle_groesse"),
    (r"^its hash table overlaps its paths or is not 8-byte aligned$", "ps5pkg.forge_index_urteil_tabelle_lage"),
    (r"^it is shorter than its header says$", "ps5pkg.forge_index_urteil_zu_kurz"),
    (r"^record (?P<n>\d+)'s path is out of bounds or too long$", "ps5pkg.forge_index_urteil_eintrag_pfad"),
    (r"^(?P<pfad>.+): its path has no NUL after it$", "ps5pkg.forge_index_urteil_kein_nul"),
    (r"^(?P<pfad>.+): the path is (?P<n>\d+) bytes long; the AMPR runtime takes paths under (?P<grenze>\d+) bytes \(wit"
     r"h /app0/\)$",
     "ps5pkg.forge_index_urteil_pfad_lang"),
    (r"^(?P<pfad>.+): a name in the path is (?P<n>\d+) bytes long; the AMPR runtime takes names of at most (?P<grenze>"
     r"\d+) bytes$",
     "ps5pkg.forge_index_urteil_name_lang"),
    (r"^(?P<pfad>.+): the path does not start with /app0/$", "ps5pkg.forge_index_urteil_kein_app0"),
    (r"^(?P<pfad>.+): the path holds a NUL byte$", "ps5pkg.forge_index_urteil_pfad_nul"),
    (r"^(?P<pfad>.+): the path holds a backslash \(\\\)$", "ps5pkg.forge_index_urteil_rueckstrich"),
    (r'^(?P<pfad>.+): the path has an empty, "\." or "\.\." part$', "ps5pkg.forge_index_urteil_pfad_punkt"),
    (r"^an empty hash slot is not zero$", "ps5pkg.forge_index_urteil_platz_nicht_null"),
    (r"^a hash slot names no record or carries unknown flags$", "ps5pkg.forge_index_urteil_platz_fremd"),
    (r"^(?P<pfad>.+): its hash slot holds another hash$", "ps5pkg.forge_index_urteil_hash"),
    (r"^its hash table does not hold every record once$", "ps5pkg.forge_index_urteil_nicht_jeder"),
    (r"^its hash table is too crowded to look every file up$", "ps5pkg.forge_index_urteil_zu_voll"),
    (r"^(?P<pfad>.+) and (?P<pfad2>.+) differ only in letter case$", "ps5pkg.forge_index_urteil_gross_klein"),
    (r"^(?P<pfad>.+) is not found through its hash$", "ps5pkg.forge_index_urteil_nicht_gefunden"),
)
_KATEGORIE = (
    (r"^base game$", "ps5pkg.forge_kategorie_spiel"),
    (r"^app$", "ps5pkg.forge_kategorie_app"),
)
_SPRACHEN_GRUENDE = (
    (r"^the game declares no PlayGo languages, so all of them; choose one under Game language to declare only that one$", "ps5pkg.forge_sprachen_grund_keine"),
    (r"^as the game's own (?P<datei>playgo-\S+) declares them$", "ps5pkg.forge_sprachen_grund_datei"),
    (r"^as chosen for this package$", "ps5pkg.forge_sprachen_grund_gewaehlt"),
)
#: Warum Forge eine Datei nicht ins Abbild aufnimmt (``edit --add``, Vorabpruefung).
_AENDERN_GRUENDE = (
    (r"^(?P<pfad>.+) does not exist$", "ps5pkg.forge_aendern_grund_fehlt"),
    (r"^(?P<pfad>.+) already exists$", "ps5pkg.forge_aendern_grund_vorhanden"),
    (r"^(?P<pfad>.+) is not in the game$", "ps5pkg.forge_aendern_grund_nicht_im_spiel"),
    (r"^(?P<pfad>.+) is a link \(not followed\)$", "ps5pkg.forge_aendern_grund_verknuepfung"),
    (r"^(?P<pfad>.+) is not a file or folder$", "ps5pkg.forge_aendern_grund_keine_datei"),
    (r"^(?P<pfad>.+) is inside the game folder$", "ps5pkg.forge_aendern_grund_im_spielordner"),
    (r"^(?P<pfad>.+) is a folder$", "ps5pkg.forge_aendern_grund_ordner"),
    (r"^(?P<pfad>.+): name is not valid UTF-8$", "ps5pkg.forge_aendern_grund_utf8"),
    (r'^"(?P<pfad>.*)" is not a valid game path$', "ps5pkg.forge_aendern_grund_kein_spielpfad"),
    (r"^(?P<pfad>.+) is a file$", "ps5pkg.forge_aendern_grund_datei"),
)

#: Warum Forge das Protokoll einer unterbrochenen Aenderung nicht abschliessen kann (``ps5-dump-forge-patch``, ``restore``). Die
#: ersten drei gemessen am 28.12.2026 (eine fremde Datei, das Protokoll eines Abbilds anderer Laenge, ein gekipptes Byte); die
#: Wortlaute des vierten sind aus Forges Quelltext gelesen (sie verlangen ein Protokoll mit gueltiger Pruefsumme und falschem Inhalt).
_JOURNAL_GRUENDE = (
    (r"^(?P<pfad>.+): not an undo journal; it is kept$", "ps5pkg.forge_journal_grund_keins"),
    (r"^(?P<pfad>.+): it was written for an image of another length; it is kept$", "ps5pkg.forge_journal_grund_andere_laenge"),
    (r"^the undo journal (?P<pfad>.+) is damaged; the image may be part-edited: keep both files$",
     "ps5pkg.forge_journal_grund_beschaedigt"),
    (r"^(?P<pfad>.+): (?:an entry runs past its end(?: or the image's)?|bytes left after its last entry); it is kept$",
     "ps5pkg.forge_journal_grund_unstimmig"),
)

#: Warum Forge eine ``ampr_emu.index`` nicht liest (``AMPR: ampr_emu.index does not read (damaged): <Grund>``). Der Grund ist
#: geschachtelt (``352 bytes, path index: record 3 has no slot``): Was vor dem Doppelpunkt steht, heisst ``innere`` und wird hier
#: wieder nachgeschlagen. Gemessen am 28.12.2026 mit ``convert <Ordner> --to ffpfs`` an 25 mit Absicht beschaedigten Dateien.
_INDEX_GRUENDE = (
    (r"^(?P<n>\d+) bytes, over the (?P<grenze>\d+) bytes read for a check$", "ps5pkg.forge_index_grund_zu_gross"),
    (r"^(?P<n>\d+) bytes, (?P<innere>.+)$", "ps5pkg.forge_index_grund_groesse"),
    (r"^not a path index: bad magic$", "ps5pkg.forge_index_grund_kennung"),
    (r"^path index: (?P<innere>.+)$", "ps5pkg.forge_index_grund_pfadindex"),
    (r"^record (?P<n>\d+): (?P<innere>.+)$", "ps5pkg.forge_index_grund_eintrag"),
    (r"^slot (?P<n>\d+): (?P<innere>.+)$", "ps5pkg.forge_index_grund_platz"),
    (r"^shorter than its header$", "ps5pkg.forge_index_grund_kopf_kurz"),
    (r"^version (?P<ist>\d+), expected (?P<soll>\d+)$", "ps5pkg.forge_index_grund_version"),
    (r"^record size (?P<satz>\d+) / slot size (?P<platz>\d+), expected (?P<satz_soll>\d+) / (?P<platz_soll>\d+)$",
     "ps5pkg.forge_index_grund_groessen"),
    (r"^(?P<n>\d+) records \((?P<von>\d+)\.\.=(?P<bis>\d+) allowed\)$", "ps5pkg.forge_index_grund_eintragszahl"),
    (r"^(?P<n>\d+) path bytes$", "ps5pkg.forge_index_grund_pfadbytes"),
    (r"^(?P<plaetze>\d+) slots for (?P<n>\d+) records \(power of two, at least 2 and the record count\)$", "ps5pkg.forge_index_grund_platzzahl"),
    (r"^slot table overflows$", "ps5pkg.forge_index_grund_tabelle_ueberlauf"),
    (r"^slot table at (?P<ab>\d+) is misaligned or overlaps the path blob \(ends (?P<ende>\d+)\)$", "ps5pkg.forge_index_grund_tabelle_lage"),
    (r"^truncated: slot table ends at (?P<ende>\d+), file is (?P<n>\d+) bytes$", "ps5pkg.forge_index_grund_abgeschnitten"),
    (r"^path (?P<ab>\d+)\+(?P<n>\d+) is outside the blob or not NUL-terminated$", "ps5pkg.forge_index_grund_pfad_ausserhalb"),
    (r"^path is not UTF-8$", "ps5pkg.forge_index_grund_pfad_utf8"),
    (r'^path (?P<pfad>".*") does not start with /app0/$', "ps5pkg.forge_index_grund_pfad_app0"),
    (r'^path (?P<pfad>".*") is over (?P<grenze>\d+) bytes$', "ps5pkg.forge_index_grund_pfad_zu_lang"),
    (r"^empty path$", "ps5pkg.forge_index_grund_pfad_leer"),
    (r'^path (?P<pfad>".*") has a backslash or NUL$', "ps5pkg.forge_index_grund_pfad_rueckstrich"),
    (r'^path (?P<pfad>".*") has an empty, `\.` or `\.\.` component$', "ps5pkg.forge_index_grund_pfad_punkt"),
    (r'^path (?P<pfad>".*") has a component over (?P<grenze>\d+) bytes$', "ps5pkg.forge_index_grund_pfad_teil_lang"),
    (r'^duplicate path (?P<pfad>".*")$', "ps5pkg.forge_index_grund_pfad_doppelt"),
    (r"^empty slot is not zero$", "ps5pkg.forge_index_grund_platz_nicht_null"),
    (r"^record (?P<n>\d+) does not exist$", "ps5pkg.forge_index_grund_eintrag_fehlt"),
    (r"^unknown flags (?P<wert>0x[0-9a-fA-F]+)$", "ps5pkg.forge_index_grund_merker"),
    (r"^record (?P<n>\d+) is referenced twice$", "ps5pkg.forge_index_grund_eintrag_doppelt"),
    (r"^hash does not match record (?P<n>\d+)$", "ps5pkg.forge_index_grund_hash"),
    (r"^record (?P<n>\d+) has no slot$", "ps5pkg.forge_index_grund_ohne_platz"),
    (r"^record (?P<n>\d+) is unreachable by its probe chain$", "ps5pkg.forge_index_grund_unerreichbar"),
)
#: Was an einem beschaedigten PS5-Paket nicht stimmt (``<Paket>: corrupt package: <Grund>``) - gekuerzte Pakete, gekippte Bytes.
_PAKETSCHADEN_GRUENDE = (
    (r"^a read of (?P<n>\d+) bytes at (?P<ab>0x[0-9a-fA-F]+) runs past the package's end (?P<ende>0x[0-9a-fA-F]+) \(tru"
     r"ncated\?\)$",
     "ps5pkg.forge_paketschaden_lesen"),
    (r"^outer image offset (?P<wert>0x[0-9a-fA-F]+)$", "ps5pkg.forge_paketschaden_aussen_lage"),
    (r"^outer image size (?P<wert>0x[0-9a-fA-F]+) is not a whole number of blocks$", "ps5pkg.forge_paketschaden_aussen_groesse"),
    (r"^the outer image \((?P<n>0x[0-9a-fA-F]+) bytes at (?P<ab>0x[0-9a-fA-F]+)\) runs past the package's end (?P<ende>"
     r"0x[0-9a-fA-F]+) \(truncated\?\)$",
     "ps5pkg.forge_paketschaden_aussen_ende"),
    (r"^the header's superblock offset (?P<wert>0x[0-9a-fA-F]+) is outside the outer image$", "ps5pkg.forge_paketschaden_superblock_lage"),
    (r"^the container offset (?P<wert>0x[0-9a-fA-F]+) is past the package's end (?P<ende>0x[0-9a-fA-F]+) \(truncated\?"
     r"\)$",
     "ps5pkg.forge_paketschaden_container_lage"),
    (r"^header block size (?P<wert>0x[0-9a-fA-F]+)$", "ps5pkg.forge_paketschaden_blockgroesse"),
    (r"^no \\x7FCNT container at (?P<ab>0x[0-9a-fA-F]+)$", "ps5pkg.forge_paketschaden_kein_container"),
    (r"^outer block (?P<n>\d+) does not match its imagedigs entry$", "ps5pkg.forge_paketschaden_block_pruefsumme"),
    (r"^the outer superblock does not match its digests$", "ps5pkg.forge_paketschaden_superblock_pruefsumme"),
    (r"^the metadata base (?P<wert>0x[0-9a-fA-F]+) is past the mount's (?P<ende>0x[0-9a-fA-F]+)$", "ps5pkg.forge_paketschaden_metadaten_lage"),
    (r"^the patch header is truncated$", "ps5pkg.forge_paketschaden_patchkopf_kurz"),
    (r"^the patch header says (?P<soll>\d+) bytes, the file has (?P<ist>\d+) \(truncated\?\)$", "ps5pkg.forge_paketschaden_patchkopf_laenge"),
)
#: Warum sich LZ4- oder zstd-Packs nicht oeffnen lassen (``opening the LZ4 packs: <Grund>``; Befund ``LZ4 packs: ... is damaged``).
#: Die Feldnamen des Pack-Verzeichnisses (``version``, ``header size`` ...) stehen als eigene Eintraege dahinter (``innere``).
_PACK_GRUENDE = (
    (r"^manifest is shorter than its header$", "ps5pkg.forge_pack_grund_kopf_kurz"),
    (r"^manifest (?P<innere>version|header size|flags|endian marker|file record size|chunk record size|pack record size"
     r") is (?P<ist>0x[0-9a-fA-F]+), not (?P<soll>0x[0-9a-fA-F]+)$",
     "ps5pkg.forge_pack_grund_feld"),
    (r"^version$", "ps5pkg.forge_pack_feld_version"),
    (r"^header size$", "ps5pkg.forge_pack_feld_kopfgroesse"),
    (r"^flags$", "ps5pkg.forge_pack_feld_merker"),
    (r"^endian marker$", "ps5pkg.forge_pack_feld_bytefolge"),
    (r"^file record size$", "ps5pkg.forge_pack_feld_dateieintrag"),
    (r"^chunk record size$", "ps5pkg.forge_pack_feld_stueckeintrag"),
    (r"^pack record size$", "ps5pkg.forge_pack_feld_bandeintrag"),
    (r"^manifest header CRC mismatch$", "ps5pkg.forge_pack_grund_kopf_crc"),
    (r"^manifest payload CRC mismatch$", "ps5pkg.forge_pack_grund_inhalt_crc"),
    (r"^manifest is (?P<n>\d+) bytes, its header declares (?P<kopf>\d+) \+ (?P<rest>\d+)$", "ps5pkg.forge_pack_grund_laenge"),
    (r"^manifest reserved field is not zero$", "ps5pkg.forge_pack_grund_reserviert"),
    (r"^(?P<datei>\S+): (?P<n>\d+) bytes with payload (?P<nutz>\d+) at (?P<ab>\d+), the manifest says (?P<n_soll>\d+) b"
     r"ytes with payload (?P<nutz_soll>\d+)$",
     "ps5pkg.forge_pack_grund_band_groesse"),
    (r"^not an AMPRDAT3 volume \((?P<datei>[^()]+)\): bad magic$", "ps5pkg.forge_pack_grund_band_kennung"),
    (r"^volume (?P<datei>\S+) named in (?P<index>\S+) is missing$", "ps5pkg.forge_pack_grund_band_fehlt"),
    (r"^(?P<datei>\S+): invalid size (?P<n>\d+)$", "ps5pkg.forge_pack_grund_zstd_index_groesse"),
    (r"^invalid zstd pack index header or CRC$", "ps5pkg.forge_pack_grund_zstd_index_kopf"),
    (r"^(?P<datei>\S+): invalid zstd pack volume header$", "ps5pkg.forge_pack_grund_zstd_band_kopf"),
    (r"^(?P<datei>\S+): size (?P<ist>\d+), expected (?P<soll>\d+)$", "ps5pkg.forge_pack_grund_zstd_band_groesse"),
    (r"^missing (?P<datei>\S+)$", "ps5pkg.forge_pack_grund_zstd_band_fehlt"),
)
#: Dateien, die gepackt und zugleich lose vorliegen (``LZ4: 3 files both packed and on disk: <Teile>: <Dateien>``).
_DOPPELT_GRUENDE = (
    (r"^(?P<n>\d+) identical \(plain copy kept\)$", "ps5pkg.forge_doppelt_gleich"),
    (r"^(?P<n>\d+) different \(packed copy used\)$", "ps5pkg.forge_doppelt_verschieden"),
)
#: Warum Forge ein Abbild oder Paket nicht liest - der Text hinter ``<Pfad>: `` (PFS, UFS2, exFAT, Container, PS4-Paket). Was ein
#: Verzeichnis oder eine Inode davorsetzt (``/data (inode 7): ...``), heisst ``innere`` und wird hier wieder nachgeschlagen.
_ABBILD_GRUENDE = (
    (r"^signed PFS images are not supported$", "ps5pkg.forge_abbild_grund_pfs_signiert"),
    (r"^unsupported PFS block size (?P<n>\d+)$", "ps5pkg.forge_abbild_grund_pfs_blockgroesse"),
    (r"^the inode table declares (?P<n>\d+) inodes \(at most (?P<grenze>\d+) are read\)$", "ps5pkg.forge_abbild_grund_pfs_inodezahl"),
    (r"^the inode table does not fit the image$", "ps5pkg.forge_abbild_grund_pfs_inodetabelle"),
    (r"^the super-root is not a directory$", "ps5pkg.forge_abbild_grund_pfs_wurzel_kein_ordner"),
    (r"^the super-root \(inode (?P<n>\d+)\): (?P<innere>.+)$", "ps5pkg.forge_abbild_grund_pfs_wurzel_inode"),
    (r"^the super-root: (?P<innere>.+)$", "ps5pkg.forge_abbild_grund_pfs_wurzel"),
    (r"^the flat path table \(inode (?P<n>\d+)\): (?P<innere>.+)$", "ps5pkg.forge_abbild_grund_pfs_pfadtabelle_inode"),
    (r"^the flat path table does not match the directory tree \(the console looks files up through it\)$",
     "ps5pkg.forge_abbild_grund_pfs_pfadtabelle_passt_nicht"),
    (r"^(?P<pfad>/.*?) \(inode (?P<n>\d+)\) is not a directory$", "ps5pkg.forge_abbild_grund_pfs_kein_ordner"),
    (r"^(?P<pfad>/.*?) \(inode (?P<n>\d+)\): (?P<innere>.+)$", "ps5pkg.forge_abbild_grund_pfs_pfad_inode"),
    (r"^inode number out of range$", "ps5pkg.forge_abbild_grund_pfs_inode_nummer"),
    (r"^unsupported PFS layout \(two sizes on a plain file\)$", "ps5pkg.forge_abbild_grund_pfs_zwei_groessen"),
    (r"^unsupported PFS pointer layout$", "ps5pkg.forge_abbild_grund_pfs_zeiger"),
    (r"^damaged directory entry at byte (?P<ab>\d+)$", "ps5pkg.forge_abbild_grund_pfs_eintrag_kaputt"),
    (r"^an entry name at byte (?P<ab>\d+) is not UTF-8$", "ps5pkg.forge_abbild_grund_pfs_name_utf8"),
    ('^entry name (?P<name>".*") holds \'/\' or NUL$', "ps5pkg.forge_abbild_grund_pfs_name_zeichen"),
    (r"^(?P<pfad>/.*?): listed as a directory, inode (?P<n>\d+) is not one$", "ps5pkg.forge_abbild_grund_pfs_ordner_eingetragen"),
    (r"^(?P<pfad>/.*?): listed as a file, inode (?P<n>\d+) is not one$", "ps5pkg.forge_abbild_grund_pfs_datei_eingetragen"),
    (r"^(?P<pfad>/.*?): directory inode (?P<n>\d+) is reached twice \(a cycle\?\)$", "ps5pkg.forge_abbild_grund_pfs_kreis"),
    (r"^UFS2 superblock has bad (?P<feld>\w+): (?P<wert>\d+)$", "ps5pkg.forge_abbild_grund_ufs2_superblock"),
    (r"^cannot read the inode of (?P<pfad>.+?): (?P<innere>.+)$", "ps5pkg.forge_abbild_grund_ufs2_inode_lesen"),
    (r"^inode number (?P<n>\d+) is out of range \(image has (?P<grenze>\d+) inodes\)$", "ps5pkg.forge_abbild_grund_ufs2_inode_nummer"),
    (r"^inode (?P<n>\d+) would point at block (?P<block>\d+) which is past the image's (?P<grenze>\d+) blocks$",
     "ps5pkg.forge_abbild_grund_ufs2_block"),
    (r"^directory entry at offset (?P<ab>\d+) has invalid record length (?P<n>\d+)$", "ps5pkg.forge_abbild_grund_ufs2_eintragslaenge"),
    (r"^the image's directories add up to more than (?P<grenze>\d+) bytes: the image is damaged$", "ps5pkg.forge_abbild_grund_ufs2_ordner_zu_gross"),
    (r"^directory inode (?P<n>\d+) holds a name that contains a NUL \(bytes (?P<bytes>[0-9a-f]*)\)$", "ps5pkg.forge_abbild_grund_ufs2_name_nul"),
    (r"^directory inode (?P<n>\d+) holds a name that is not UTF-8 \(bytes (?P<bytes>[0-9a-f]*)\)$", "ps5pkg.forge_abbild_grund_ufs2_name_utf8"),
    (r"^ffpkg .+ holds no files$", "ps5pkg.forge_abbild_grund_ufs2_leer"),
    (r"^io: failed to fill whole buffer$", "ps5pkg.forge_abbild_grund_datei_endet"),
    (r"^the root directory: (?P<innere>.+)$", "ps5pkg.forge_abbild_grund_stamm"),
    (r"^directory (?P<ordner>.+?): (?P<innere>.+)$", "ps5pkg.forge_abbild_grund_ordner"),
    (r"^exFAT sector shift (?P<n>\d+) is out of range$", "ps5pkg.forge_abbild_grund_exfat_sektor"),
    (r"^exFAT cluster shift (?P<n>\d+) is out of range for (?P<sektor>\d+)-byte sectors$", "ps5pkg.forge_abbild_grund_exfat_cluster"),
    (r"^exFAT heap ends at (?P<ende>0x[0-9a-fA-F]+), past the image's (?P<grenze>0x[0-9a-fA-F]+)$", "ps5pkg.forge_abbild_grund_exfat_datenbereich"),
    (r"^exFAT FAT at (?P<ab>0x[0-9a-fA-F]+) is past the image$", "ps5pkg.forge_abbild_grund_exfat_fat"),
    (r"^cluster (?P<n>\d+) is outside the volume's (?P<grenze>\d+) clusters$", "ps5pkg.forge_abbild_grund_exfat_cluster_ausserhalb"),
    (r"^the volume's directories add up to more than its (?P<grenze>\d+) bytes: they overlap, so the image is damaged$",
     "ps5pkg.forge_abbild_grund_exfat_ordner_zu_gross"),
    (r"^the root directory holds a name that contains a NUL \(UTF-16 units (?P<einheiten>[0-9a-f ]*)\)$",
     "ps5pkg.forge_abbild_grund_exfat_stamm_name_nul"),
    (r"^directory (?P<ordner>.+) holds a name that contains a NUL \(UTF-16 units (?P<einheiten>[0-9a-f ]*)\)$",
     "ps5pkg.forge_abbild_grund_exfat_ordner_name_nul"),
    (r"^(?P<datei>.+) claims (?P<n>\d+) bytes, more than the volume's (?P<grenze>\d+)$", "ps5pkg.forge_abbild_grund_exfat_datei_zu_gross"),
    (r"^CNT claims (?P<n>\d+) entries \(at most (?P<grenze>\d+) accepted\)$", "ps5pkg.forge_abbild_grund_cnt_eintraege"),
    (r"^CNT claims (?P<n>\d+) bytes \(at most (?P<grenze>\d+) accepted\)$", "ps5pkg.forge_abbild_grund_cnt_bytes"),
    (r"^FIH outer image range overflows$", "ps5pkg.forge_abbild_grund_fih_ueberlauf"),
    (r"^the PS4 package has no usable content ID$", "ps5pkg.forge_abbild_grund_ps4_ohne_cid"),
    (r"^this PS4 package holds no image, so it has no files to read$", "ps5pkg.forge_abbild_grund_ps4_ohne_abbild"),
    (r"^the PS4 package's image has no PFS superblock$", "ps5pkg.forge_abbild_grund_ps4_ohne_superblock"),
    (r"^the PS4 package's image has no pfs_image\.dat$", "ps5pkg.forge_abbild_grund_ps4_ohne_pfs_image"),
    (r"^this PS4 package isn't made with the usual all-zero passcode, or it is damaged, so its files can't be read$",
     "ps5pkg.forge_abbild_grund_ps4_passcode"),
    (r"^wrong passcode: the container's key check fails for this passcode$", "ps5pkg.forge_abbild_grund_passcode"),
    (r"^this PS4 update is a delta update: it holds differences from the previous version, not files, so it can't be re"
     r"ad or merged here$",
     "ps5pkg.forge_abbild_grund_ps4_delta"),
    (r"^a licence-only package has no image$", "ps5pkg.forge_abbild_grund_schluesselpaket"),
    (r"^not a licence-only package$", "ps5pkg.forge_abbild_grund_kein_schluesselpaket"),
    (r"^the licence-only package has no license\.info$", "ps5pkg.forge_abbild_grund_ohne_lizenz"),
    (r"^license\.info is too short to hold a key$", "ps5pkg.forge_abbild_grund_lizenz_kurz"),
    (r"^license\.info: it is encrypted with a passcode other than the one used to open it$", "ps5pkg.forge_abbild_grund_lizenz_passcode"),
    (r"^not a PS5 package \(no \\x7FFIH header\)$", "ps5pkg.forge_abbild_grund_kein_ps5_paket"),
    (r"^not a finalized PS5 package \(no \\x7FFIH magic\)$", "ps5pkg.forge_abbild_grund_kein_fertiges_paket"),
)
#: Die Arten von Sonderdateien in einem ``.ffpkg`` (zweiter mehrzeiliger Fehler: je Datei eine Zeile ``<Pfad> (<Art>)``).
_SONDER_GRUENDE = (
    (r"^unallocated inode$", "ps5pkg.forge_sonder_frei"),
    (r"^unknown type$", "ps5pkg.forge_sonder_unbekannt"),
    (r"^symlink$", "ps5pkg.forge_sonder_verknuepfung"),
    (r"^FIFO$", "ps5pkg.forge_sonder_fifo"),
    (r"^character device$", "ps5pkg.forge_sonder_zeichengeraet"),
    (r"^block device$", "ps5pkg.forge_sonder_blockgeraet"),
    (r"^socket$", "ps5pkg.forge_sonder_socket"),
    (r"^whiteout$", "ps5pkg.forge_sonder_whiteout"),
)

#: Protokollzeilen (``log``-Ereignisse von ``convert`` und ``edit``).
ZEILEN = (
    (r"^fself: can't sign (?P<datei>.+?): (?P<grund>.+); left as it is$", "ps5pkg.forge_nicht_signierbar", "grund", _SIGN_GRUENDE),
    (r"^fself: (?P<datei>\S+): (?P<n>\d+) records set to the signed sizes$", "ps5pkg.forge_index_signierte_groessen", "", ()),
    (r"^(?:\w+: )?PlayGo: the game's own layout is not kept \((?P<grund>.+)\); building the generated layout$",
     "ps5pkg.forge_playgo_eigen_nicht", "grund", _PLAYGO_GRUENDE),
    (r"^title id (?P<tid>\S+) differs from the content id's (?P<aus_cid>\S+): the packaged param\.json names (?P<neu>\S"
     r"+)$",
     "ps5pkg.forge_titleid_weicht_ab", "", ()),
    (r'^fpkg: warning: content id "(?P<wert>.+)" does not follow the PS5 pattern \((?P<vorlage>\S+) and (?P<n>\d+) capi'
     r"tal letters or digits\)$",
     "ps5pkg.forge_cid_muster_warnung", "", ()),
    (r"^fpkg: warning: (?P<pfad>.+) is not an 8-bit (?P<art>\w+) PNG, as the console expects$", "ps5pkg.forge_png_warnung", "", ()),
    (r"^fpkg: warning: (?P<pfad>.+) is not a plain UCP container \(sealed or damaged\)$", "ps5pkg.forge_ucp_warnung", "", ()),
    (_MARKE + r"(?P<datei>\S+) does not read \(damaged\): (?P<grund>.+)$", "ps5pkg.forge_ampr_index_kaputt", "grund", _INDEX_GRUENDE),
    (_MARKE + r"(?P<datei>\S+) does not list exactly the files written \(stale\)$", "ps5pkg.forge_ampr_index_veraltet", "", ()),
    (r"^no eboot\.bin: packaged as additional content \(DLC\) or an update$", "ps5pkg.forge_ohne_eboot", "", ()),
    (_MARKE + r"leaving out (?P<pfad>.+): a \.pkg carries no AMPR runtime, the console's loader provides it$",
     "ps5pkg.forge_ampr_laufzeit_raus", "", ()),
    (_MARKE + r"no AMPR runtime goes into a \.pkg: the console's loader provides it$", "ps5pkg.forge_ampr_keine_laufzeit", "", ()),
    (_MARKE + r"leaving out (?P<pfad>[^:()]+)$", "ps5pkg.forge_ampr_datei_raus", "", ()),
    (_MARKE + r"installing ampr-emu-ng (?P<fassung>\S+) at (?P<pfad>\S+)$", "ps5pkg.forge_ampr_einsetzen", "", ()),
    (_MARKE + r"replacing (?P<alt>.+) at (?P<pfad>\S+) with the bundled ampr-emu-ng (?P<neu>\S+)$", "ps5pkg.forge_ampr_ersetzen", "alt", _AMPR_ALT),
    (_MARKE + r"keeping the game's ampr-emu-ng(?P<fassung> \S+)? at (?P<pfad>\S+) \(the bundled one is (?P<neu>\S+)\)$",
     "ps5pkg.forge_ampr_behalten_ng", "", ()),
    (_MARKE + r"keeping the game's ampr_emu(?P<fassung> \S+)? at (?P<pfad>\S+) \(replace_ampr_emu is off\)$",
     "ps5pkg.forge_ampr_behalten_alt", "", ()),
    (r"^(?:zstd|LZ4): eboot\.bin does not import libSceAmpr; injecting ampr-emu-ng$", "ps5pkg.forge_ampr_einschleusen", "", ()),
    (_MARKE + r"no (?P<datei>\S+) yet$", "ps5pkg.forge_ampr_noch_kein_index", "", ()),
    (_MARKE + r"writing a new (?P<datei>\S+) for (?P<n>\d+) files \(the edits change them\)$", "ps5pkg.forge_ampr_index_neu_edit", "", ()),
    (_MARKE + r"writing a new (?P<datei>\S+) for (?P<n>\d+) files$", "ps5pkg.forge_ampr_index_neu", "", ()),
    (_MARKE + r"keeping (?P<datei>\S+) as it is: it must match the packs$", "ps5pkg.forge_ampr_index_bleibt_packs", "", ()),
    (_MARKE + r"keeping (?P<datei>\S+), it lists exactly these files$", "ps5pkg.forge_ampr_index_bleibt", "", ()),
    (_MARKE + r"keeping (?P<datei>\S+), it lists exactly the edited files$", "ps5pkg.forge_ampr_index_bleibt_edit", "", ()),
    (r"^remove backport: leaving out (?P<pfad>.+)$", "ps5pkg.forge_backport_raus", "", ()),
    (r"^remove backport: keeping emulators (?P<liste>.+)$", "ps5pkg.forge_backport_emulatoren", "", ()),
    (r"^remove backport: nothing to remove, no backport library in fakelib$", "ps5pkg.forge_backport_nichts", "", ()),
    (r"^(?P<art>zstd|LZ4): a \.pkg carries no packs: unpacking the game's (?P=art) packs$", "ps5pkg.forge_packs_entpacken", "", ()),
    (r"^zstd: (?P<quelle>.+) with zstd packs unpacked$", "ps5pkg.forge_zstd_entpackt", "quelle", _QUELLART),
    (r"^LZ4: (?P<quelle>.+) with LZ4 packs unpacked \((?P<n>\d+) packed files in (?P<baende>\d+) volumes\)$",
     "ps5pkg.forge_lz4_entpackt", "quelle", _QUELLART),
    (r"^unpack LZ4: nothing to unpack, the source holds no LZ4 packs$", "ps5pkg.forge_lz4_nichts", "", ()),
    (r"^fpkg: leaving out (?P<pfad>\S+): ampr-emu-ng builds its own$", "ps5pkg.forge_weglassen_index", "", ()),
    (r"^fpkg: leaving out (?P<pfad>.+?) \((?P<grund>[^()]+)\)$", "ps5pkg.forge_weglassen", "grund", _WEGLASSEN_GRUENDE),
    (r"^fpkg: left out (?P<n>\d+) generated or stale file\(s\)$", "ps5pkg.forge_weggelassen_anzahl", "", ()),
    (r"^fpkg: keeping (?P<pfad>.+?) \(not a known stub\)$", "ps5pkg.forge_behalten_kein_stub", "", ()),
    (r"^fpkg: repairing (?P<pfad>.+?): (?P<grund>.+)$", "ps5pkg.forge_reparieren", "grund", _REPARIEREN_GRUENDE),
    (r"^readiness \[ok\] source: (?P<quelle>.+): (?P<dateien>\d+) files, (?P<gib>[\d.]+) GiB$",
     "ps5pkg.forge_bereit_quelle", "quelle", _QUELLART),
    (r"^readiness \[ok\] (?P<punkt>.+)$", "ps5pkg.forge_bereit_ok", "punkt", _PUNKT),
    (r"^readiness \[warning\] not met: (?P<punkt>.+)$", "ps5pkg.forge_bereit_warnung", "punkt", _PUNKT_2),
    (r"^source: (?P<quelle>.+)$", "ps5pkg.forge_quelle", "quelle", _QUELLART),
    (r"^title id: (?P<tid>\S+)$", "ps5pkg.forge_titleid", "", ()),
    (r"^(?:check: )?console: installing needs (?P<was>.+)$", "ps5pkg.forge_konsole_braucht", "", ()),
    (r"^category: (?P<art>.+)$", "ps5pkg.forge_kategorie", "art", _KATEGORIE),
    (r"^firmware: the package requires system software (?P<fw>.+)$", "ps5pkg.forge_firmware", "", ()),
    (r"^firmware: param\.json names no requiredSystemSoftwareVersion$", "ps5pkg.forge_firmware_fehlt", "", ()),
    (r"^metadata: a \.pkg writes PlayGo tables of its own; it takes the languages of Sony's playgo-chunk\.dat$",
     "ps5pkg.forge_metadaten_playgo_eigen", "", ()),
    (r"^PS4 package: read back (?P<n>\d+) files: match$", "ps5pkg.forge_ps4_zurueckgelesen", "", ()),
    (r"^PS4 package: PlayGo: (?P<n>\d+) chunks?$", "ps5pkg.forge_ps4_playgo_chunks", "", ()),
    (r"^PS4 package: left out (?P<pfad>.+), an extra trophy file added by the dump$", "ps5pkg.forge_ps4_trophaee_raus", "", ()),
    (r"^fpkg: entitlement key from the source package's licence$", "ps5pkg.forge_schluessel_aus_paket", "", ()),
    (r"^fpkg: entitlement key from (?P<datei>.+)$", "ps5pkg.forge_schluessel_aus", "", ()),
    (r"^fpkg: (?P<datei>.+) ignored: this is not additional content$", "ps5pkg.forge_schluessel_ignoriert", "", ()),
    (r"^fpkg: licence-only package: an entitlement key and no data, so no image to mount$", "ps5pkg.forge_schluesselpaket", "", ()),
    (r"^fpkg: licence-only package: leaving out (?P<liste>.+) \(it holds param\.json and icon0\.png only\)$",
     "ps5pkg.forge_schluesselpaket_ohne_dateien", "", ()),
    (r"^fpkg: licence-only package: param\.json goes without (?P<liste>.+) \(not part of one\)$",
     "ps5pkg.forge_schluesselpaket_felder", "", ()),
    (r"^fpkg: licence-only package: param\.json names no requiredSystemSoftwareVersion, (?P<wert>0x[0-9a-fA-F]+) written$",
     "ps5pkg.forge_schluesselpaket_firmware_ergaenzt", "", ()),
    (r"^fpkg: warning: licence-only package: param\.json's requiredSystemSoftwareVersion is under (?P<grenze>[\d.]+) \(Sony's tools refuse that\); kept$",
     "ps5pkg.forge_schluesselpaket_firmware_niedrig", "", ()),
    (r"^fpkg: warning: licence-only package: param\.json has no conceptId \(Sony's tools refuse a package without one\); none is written$",
     "ps5pkg.forge_schluesselpaket_ohne_conceptid", "", ()),
    (r"^fpkg: warning: licence-only package: (?P<pfad>\S+) is not a 512x512 RGB PNG without alpha \(Sony's tools refuse any other\); written as it is$",
     "ps5pkg.forge_schluesselpaket_icon_art", "", ()),
    (r"^PS4 package: blanked malformed (?P<felder>.+) in param\.sfo$", "ps5pkg.forge_ps4_sfo_geleert", "", ()),
    (r"^PS4 package: (?P<cid>\S{36})$", "ps5pkg.forge_ps4_paket_cid", "", ()),
    (r"^fpkg: size check: (?P<gib>[\d.]+) GiB uncompressed, (?P<grenze>[\d.]+) GiB the most PS5 firmware (?P<fw>\S+) op"
     r"ens$",
     "ps5pkg.forge_groessenpruefung", "", ()),
    (r"^fpkg: size class: attributePub=(?P<klasse>\d+) \(estimate (?P<gib>[\d.]+) GiB, (?P<dateien>\d+) files\)$",
     "ps5pkg.forge_groessenklasse", "", ()),
    (r"^fpkg: languages: all (?P<n>\d+) \((?P<vorgabe>[\w-]+) by default; (?P<grund>.+)\)$", "ps5pkg.forge_sprachen", "grund", _SPRACHEN_GRUENDE),
    (r"^fpkg: planning (?P<quelle>.+)$", "ps5pkg.forge_paket_planen", "quelle", _QUELLART),
    (r"^package: content id (?P<cid>\S+), about (?P<groesse>.+)$", "ps5pkg.forge_paket_cid", "", ()),
    (r"^fpkg: compressing the image$", "ps5pkg.forge_paket_komprimieren", "", ()),
    (r"^fpkg: writing the image$", "ps5pkg.forge_paket_abbild_schreiben", "", ()),
    (r"^fpkg: writing the layout$", "ps5pkg.forge_paket_layout_schreiben", "", ()),
    (r"^fpkg: writing the header$", "ps5pkg.forge_paket_kopf_schreiben", "", ()),
    (r"^fpkg: writing the container$", "ps5pkg.forge_paket_container_schreiben", "", ()),
    (r"^fpkg: writing the install metadata$", "ps5pkg.forge_paket_installationsdaten", "", ()),
    (r"^fpkg: verifying$", "ps5pkg.forge_paket_pruefen", "", ()),
    (r"^fpkg: done$", "ps5pkg.forge_paket_fertig", "", ()),
    (r"^fpkg: verifying \(fast: sampled blocks, seed (?P<seed>\d+), policy (?P<regel>\d+)\)$", "ps5pkg.forge_paket_pruefen_schnell", "", ()),
    (r"^hashing (?P<n>\d+) files not read whole, front to back, during the write$", "ps5pkg.forge_pruefsummen_beim_schreiben", "", ()),
    (r"^verify: fast, (?P<geprueft>\d+) bytes of (?P<gesamt>\d+) bytes in (?P<proben>\d+) samples \(seed (?P<seed>\d+)"
     r"\), policy (?P<regel>\d+)$",
     "ps5pkg.forge_pruefung_schnell_bytes", "", ()),
    (r"^verify: fast, (?P<geprueft>[\d.]+ [KMGT]iB) of (?P<gesamt>[\d.]+ [KMGT]iB) in (?P<proben>\d+) samples \(seed (?"
     r"P<seed>\d+)\), policy (?P<regel>\d+)$",
     "ps5pkg.forge_pruefung_schnell", "", ()),
    (r"^verify: full, (?P<geprueft>\d+) bytes of (?P<gesamt>\d+) bytes$", "ps5pkg.forge_pruefung_voll_bytes", "", ()),
    (r"^verify: full, (?P<geprueft>[\d.]+ [KMGT]iB) of (?P<gesamt>[\d.]+ [KMGT]iB)$", "ps5pkg.forge_pruefung_voll", "", ()),
    (r"^wrote (?P<art>exFAT|UFS2|PFS) image: (?P<n>\d+) bytes, (?P<dateien>\d+) files, (?P<ordner>\d+) dirs$",
     "ps5pkg.forge_abbild_geschrieben", "", ()),
    (r"^\.ffpfsc: zlib level (?P<stufe>\d+) of 0–9 \((?P<bibliothek>[^()]+)\), (?P<kib>\d+) KiB blocks, a block kept co"
     r"mpressed when it saves at least (?P<prozent>\d+)%, (?P<kerne>\d+) compression threads$",
     "ps5pkg.forge_ffpfsc_vorgaben", "", ()),
    (r"^wrote \.ffpfsc: (?P<n>\d+) bytes holding (?P<innen>\S+) \((?P<art>\w+) image: (?P<innen_bytes>\d+) bytes, (?P<d"
     r"ateien>\d+) files, (?P<ordner>\d+) dirs\); (?P<komprimiert>\d+) of (?P<bloecke>\d+) blocks compressed, (?P<unkom"
     r"primiert>\d+) raw; stored (?P<prozent>[\d.]+)% of (?P<von>\d+) bytes; (?P<tempo>[\d.]+ \w+/s) of image at zlib l"
     r"evel (?P<stufe>\d+)$",
     "ps5pkg.forge_ffpfsc_geschrieben", "", ()),
    (r"^edit: (?P<aenderungen>\d+) changes, (?P<schreiben>\d+) writes \((?P<live>\d+) over live metadata, a (?P<journal"
     r">\d+) byte undo journal\)$",
     "ps5pkg.forge_edit", "", ()),
    (r"^rebuild: writing an edited copy beside (?P<pfad>.+) \(about the image's size of free space\); it replaces the s"
     r"ource only once it verifies$",
     "ps5pkg.forge_neu_schreiben", "", ()),
    (r"^(?:\w+: )?an earlier edit of this image was interrupted: its undo journal restored the image$",
     "ps5pkg.forge_edit_wiederhergestellt", "", ()),
    (r"^(?:\w+: )?an earlier edit of this image was interrupted before it changed anything: its incomplete undo journal"
     r" was deleted$",
     "ps5pkg.forge_edit_protokoll_geloescht", "", ()),
    (r"^check: package: (?P<n>\d+) bytes, content id (?P<cid>\S+)$", "ps5pkg.forge_check_paket", "", ()),
    (r"^check: source hashes: (?P<gleich>\d+) of (?P<alle>\d+) packaged files are the source's bytes \((?P<kopf>\d+) as"
     r" container entries\); made by the build: (?P<liste>.+) and (?P<mehr>\d+) more$",
     "ps5pkg.forge_check_quellhashes_bau_mehr", "liste", _BAU_ENTSTANDEN),
    (r"^check: source hashes: (?P<gleich>\d+) of (?P<alle>\d+) packaged files are the source's bytes \((?P<kopf>\d+) as"
     r" container entries\); made by the build: (?P<liste>.+)$",
     "ps5pkg.forge_check_quellhashes_bau", "liste", _BAU_ENTSTANDEN),
    (r"^check: source hashes: (?P<gleich>\d+) of (?P<alle>\d+) packaged files are the source's bytes \((?P<kopf>\d+) as"
     r" container entries\)$",
     "ps5pkg.forge_check_quellhashes", "", ()),
    (r"^check: reader: (?P<quelle>.+)$", "ps5pkg.forge_check_leser", "quelle", _QUELLART),
    (r"^check: manifest: (?P<n>\d+) files, same paths as the source$", "ps5pkg.forge_check_dateiliste", "", ()),
    (r"^check: empty dirs: (?P<n>\d+) match$", "ps5pkg.forge_check_leere_ordner", "", ()),
    (r"^check: sizes: (?P<n>\d+) bytes in (?P<dateien>\d+) files match$", "ps5pkg.forge_check_groessen", "", ()),
    (r"^check: blake3: (?P<proben>\d+) samples, (?P<geprueft>\d+) of (?P<gesamt>\d+) bytes in (?P<dateien>\d+) files, m"
     r"atch the source \(fast, seed (?P<seed>\d+), policy (?P<regel>\d+)\)$",
     "ps5pkg.forge_check_blake3_schnell", "", ()),
    (r"^check: blake3: (?P<dateien>\d+) files match the source$", "ps5pkg.forge_check_blake3_voll", "", ()),
    (r"^check: image size: (?P<n>\d+) bytes, (?P<kib>\d+) KiB aligned$", "ps5pkg.forge_check_abbildgroesse", "", ()),
    (r"^(?P<art>LZ4|zstd): (?P<n>\d+) files both packed and on disk: (?P<grund>\d+ (?:identical|different) \([^()]+\)(?"
     r":, \d+ different \([^()]+\))?): (?P<dateien>.+)$",
     "ps5pkg.forge_packs_doppelt", "grund", _DOPPELT_GRUENDE),
    (r"^check: (?P<was>.+)$", "ps5pkg.forge_check", "was", _PRUEFPUNKTE),
)
#: Befunde von ``inspect`` (Seite PKG / FPKG, beim Lesen einer Quelle).
BEFUNDE = (
    (r"^already (?P<sektor>\d+)-byte sectors \+ (?P<kib>\d+) KiB clusters; conversion only rewrites it$", "ps5pkg.forge_befund_exfat_passt", "", ()),
    (r"^geometry differs from the SMP fast path \((?P<sektor>\d+) B sectors, (?P<kib>\d+) KiB clusters\); converting to"
     r" \.exfat rebuilds it$",
     "ps5pkg.forge_befund_exfat_geometrie", "", ()),
    (r"^the image size is not a multiple of (?P<kib>\d+) KiB$", "ps5pkg.forge_befund_groesse_kein_vielfaches", "", ()),
    (r"^the volume does not start at byte 0 \(partitioned\); SMP needs a raw image$", "ps5pkg.forge_befund_partitioniert", "", ()),
    (r"^sce_sys/param\.json is missing$", "ps5pkg.forge_vorab_param_fehlt", "", ()),
    (r"^sce_sys/param\.json is not valid JSON$", "ps5pkg.forge_vorab_param_kein_json", "", ()),
    (r"^sce_sys/param\.json has no usable titleId, and none follows from its contentId$", "ps5pkg.forge_vorab_param_ohne_titleid", "", ()),
    (r"^eboot\.bin is missing at the game root$", "ps5pkg.forge_vorab_eboot_fehlt", "", ()),
    (r"^LZ4 packs: (?P<datei>\S+) is damaged: (?P<grund>.+)$", "ps5pkg.forge_befund_lz4_verzeichnis_kaputt", "grund", _PACK_GRUENDE),
    (r"^name not ASCII \(refused by \.ffpfs\): (?P<pfad>.+)$", "ps5pkg.forge_befund_name_nicht_ascii", "", ()),
)
#: Fehlertexte aus einer Zeile.
FEHLER = (
    (r"^(?:\w+: )?(?P<datei>\S*entitlement_key\.dat): not 16 bytes or 32 hex digits$", "ps5pkg.forge_schluessel_ungueltig", "", ()),
    (r"^(?:\w+: )?(?:preparing the package: )?a licence-only package \(an entitlement key, no data\) needs (?P<pfad>\S+): add a 512x512 RGB PNG$",
     "ps5pkg.forge_schluesselpaket_icon_fehlt", "", ()),
    (r"^(?:\w+: )?(?:preparing the package: )?sce_sys/param\.json does not read as a JSON object$",
     "ps5pkg.forge_schluesselpaket_param_kaputt", "", ()),
    (r"^(?:\w+: )?(?:(?:preparing|writing) the package: )?content id must be (?P<soll>\d+) ASCII characters$",
     "ps5pkg.forge_cid_36_zeichen", "", ()),
    (r"^(?:\w+: )?(?:writing the PS4 package: )?the game's sce_sys files are too large for a package's container \((?P<n>\d+) bytes\)$",
     "ps5pkg.forge_ps4_sce_sys_gross", "", ()),
    (r"^(?:\w+: )?(?:writing the PS4 package: )?a PS4 package can only hold names in plain ASCII, and this game has the"
     r" folder (?P<name>.+)$",
     "ps5pkg.forge_ps4_ascii_ordner", "", ()),
    (r"^(?:\w+: )?(?:writing the PS4 package: )?a PS4 package can only hold names in plain ASCII, and this game has the"
     r" file (?P<name>.+)$",
     "ps5pkg.forge_ps4_ascii_datei", "", ()),
    (r'^(?:\w+: )?(?:preparing the package: )?content id "(?P<wert>.+)" has characters a content id never has \(only le'
     r"tters, digits, - and _\)$",
     "ps5pkg.forge_cid_zeichen", "", ()),
    (r"^(?:\w+: )?this game holds both zstd and LZ4 packs, and a \.pkg carries none: unpack it into a folder first \(--"
     r"zstd-unpack, then --lz4-unpack\)$",
     "ps5pkg.forge_beide_packs", "", ()),
    (r"^(?:\w+: )?(?P<pfad>.+) is neither a folder nor a supported image \((?P<abbilder>[^()]+)\) or archive \((?P<arch"
     r"ive>[^()]+)\)$",
     "ps5pkg.forge_keine_quelle", "", ()),
    (r"^(?:\w+: )?(?P<pfad>.+?): (?:(?P=pfad): )?the image holds no exFAT volume \(raw, MBR or GPT\)$", "ps5pkg.forge_kein_exfat", "", ()),
    (r"^(?:\w+: )?(?P<pfad>.+?): (?:ffpkg (?P=pfad): )?not a UFS2 image: magic at offset (?P<stelle>\d+) was (?P<ist>0x"
     r"[0-9a-fA-F]+), expected (?P<soll>0x[0-9a-fA-F]+)$",
     "ps5pkg.forge_kein_ufs2", "", ()),
    (r"^(?:\w+: )?(?P<pfad>.+): not a PFS image \((?P<grund>[^()]+)\)$", "ps5pkg.forge_kein_pfs", "grund", _PFS_GRUENDE),
    (r"^(?:\w+: )?(?P<pfad>.+?): (?:(?P=pfad): )?the image is smaller than one sector$", "ps5pkg.forge_abbild_zu_klein", "", ()),
    (r"^(?:\w+: )?(?P<pfad>.+): not a PS5 package: (?P<grund>.+)$", "ps5pkg.forge_kein_ps5_paket", "grund", _PAKET_GRUENDE),
    (r"^(?:\w+: )?(?P<pfad>.+): read of (?P<n>\d+) bytes at (?P<ab>0x[0-9a-fA-F]+) past end (?P<ende>0x[0-9a-fA-F]+)$",
     "ps5pkg.forge_lesen_ueber_ende", "", ()),
    (r"^(?:\w+: )?(?P<pfad>.+): an earlier edit of this image was interrupted: open it in Edit to restore it(?: first)?"
     r"$",
     "ps5pkg.forge_edit_unterbrochen", "", ()),
    (r"^(?:\w+: )?(?P<pfad>.+?): an earlier edit's undo journal could not be settled: (?P<grund>.+)$",
     "ps5pkg.forge_edit_nicht_abschliessbar", "grund", _JOURNAL_GRUENDE),
    (r"^(?:\w+: )?opening (?P<pfad>.+) to edit it: (?P<grund>.+)$", "ps5pkg.forge_oeffnen_zum_aendern", "", ()),
    (r"^(?:\w+: )?output folder (?P<pfad>.+?): (?P<grund>.+)$", "ps5pkg.forge_ausgabeordner", "", ()),
    # Zweite Messung (28.12.2026). Der Rahmen ganz am Ende faengt jeden Lesefehler eines Abbilds oder Pakets, den keiner davor trifft.
    (r"^(?:\w+: )?(?P<pfad>.+?): corrupt package: (?P<grund>.+)$", "ps5pkg.forge_paket_beschaedigt", "grund", _PAKETSCHADEN_GRUENDE),
    (r"^(?:\w+: )?(?P<pfad>.+?): retail package: the header's signed byte is (?P<ist>0x[0-9a-fA-F]+) \(debug packages c"
     r"arry (?P<soll>0x[0-9a-fA-F]+)\); retail packages are out of scope$",
     "ps5pkg.forge_paket_verkaufsfassung", "", ()),
    (r"^(?:\w+: )?(?P<pfad>.+?): damaged PFSC container: its length or table position disagrees with the file$",
     "ps5pkg.forge_pfsc_beschaedigt", "", ()),
    (r"^(?:\w+: )?opening the (?P<art>LZ4|zstd) packs: (?P<grund>.+)$", "ps5pkg.forge_packs_oeffnen", "grund", _PACK_GRUENDE),
    (r"^(?:\w+: )?(?:writing the package: )?(?P<datei>.+) block (?P<n>\d+) \((?P<band>\S+) at (?P<ab>\d+)\): LZ4 data d"
     r"oes not decode to (?P<soll>\d+) bytes$",
     "ps5pkg.forge_lz4_block_kaputt", "", ()),
    (r"^(?:\w+: )?(?:writing the package: )?(?P<datei>.+) chunk (?P<n>\d+): zstd frame or checksum$", "ps5pkg.forge_zstd_stueck_kaputt", "", ()),
    (r"^(?:\w+: )?(?P<pfad>.+) is not a PS5 package \(no \\x7FFIH, \\x7FCNT or \\x7FLIH header\)$", "ps5pkg.forge_kein_ps5_paket_kopf", "", ()),
    (r"^(?:\w+: )?inode (?P<n>\d+) would point at block (?P<block>\d+) which is past the image's (?P<grenze>\d+) blocks"
     r"$",
     "ps5pkg.forge_abbild_grund_ufs2_block", "", ()),
    (r"^(?:\w+: )?creating (?P<pfad>.+?): (?P<grund>.+)$", "ps5pkg.forge_anlegen", "", ()),
    (r"^(?:\w+: )?a \.ffpfs keeps every file in one run: convert it to \.exfat or \.ffpkg to add files$",
     "ps5pkg.forge_aendern_ffpfs_am_stueck", "", ()),
    (r"^(?:\w+: )?a (?P<art>\.ffpfsc|\.pkg) can only be rebuilt, not edited in place$", "ps5pkg.forge_aendern_nur_neu_bauen", "", ()),
    (r"^(?:\w+: )?a patch package \(LIH\) can be browsed and extracted from, not edited$", "ps5pkg.forge_aendern_patchpaket", "", ()),
    (r"^(?:\w+: )?(?P<pfad>.+?\.(?i:ffpfsc?|ffpkg|exfat|pkg)): (?:(?:ffpkg )?(?P=pfad): )?(?P<grund>.+)$",
     "ps5pkg.forge_abbild_grund", "grund", _ABBILD_GRUENDE),
)
#: Erste Zeile eines mehrzeiligen Fehlers.
FEHLER_KOPF = (
    (r"^(?:\w+: )?preflight failed:\s*$", "ps5pkg.forge_vorab_kopf", "", ()),
    (r"^(?:\w+: )?(?P<pfad>.+?): ffpkg (?P=pfad) holds (?P<n>\d+) special file\(s\) \(symlinks, devices, FIFOs, sockets"
     r"\), which a package cannot hold:\s*$",
     "ps5pkg.forge_sonderdateien_kopf", "", ()),
)
#: Jede weitere Zeile eines mehrzeiligen Fehlers, ohne ihre Einrueckung.
FEHLER_FOLGE = (
    (r"^sce_sys/param\.json is missing$", "ps5pkg.forge_vorab_param_fehlt", "", ()),
    (r"^sce_sys/param\.json is not valid JSON$", "ps5pkg.forge_vorab_param_kein_json", "", ()),
    (r"^sce_sys/param\.json is (?P<n>\d+) bytes, too big to be one$", "ps5pkg.forge_vorab_param_zu_gross", "", ()),
    (r"^sce_sys/param\.json has no usable titleId, and none follows from its contentId$", "ps5pkg.forge_vorab_param_ohne_titleid", "", ()),
    (r"^content id: no contentId in sce_sys/param\.json: a package needs a (?P<soll>\d+)-character contentId in sce_sys"
     r"/param\.json$",
     "ps5pkg.forge_vorab_cid_fehlt", "", ()),
    (r"^content id: (?P<wert>.+) \((?P<n>\d+) chars\): a package needs a (?P<soll>\d+)-character contentId in sce_sys/p"
     r"aram\.json$",
     "ps5pkg.forge_vorab_cid_laenge", "", ()),
    (r"^eboot\.bin is missing at the game root$", "ps5pkg.forge_vorab_eboot_fehlt", "", ()),
    (r"^additional content \(no eboot\.bin\) can only be packaged as fpkg or written to a folder$", "ps5pkg.forge_vorab_zusatzinhalt", "", ()),
    (r"^a PS4 game needs an eboot\.bin in its root$", "ps5pkg.forge_vorab_ps4_eboot", "", ()),
    (r"^this isn't a PS4 game: its param\.sfo says CATEGORY \"(?P<art>[^\"]*)\", where a game says \"(?P<soll>[^\"]+)\"$",
     "ps5pkg.forge_vorab_ps4_kategorie", "", ()),
    (r"^a PS4 add-on's files go into a folder only$", "ps5pkg.forge_vorab_ps4_zusatz", "", ()),
    (r"^the game's param\.sfo has no usable CONTENT_ID \((?P<soll>\d+) characters, like (?P<beispiel>[^()]+)\), which a"
     r" package is named and keyed by$",
     "ps5pkg.forge_vorab_ps4_cid", "", ()),
    (r"^sce_sys/param\.json applicationCategoryType is (?P<wert>\S+): only a base game \((?P<spiel>\d+)\) or an app \(("
     r"?P<app>\d+)\) can be packaged; patches and DLC are not supported yet$",
     "ps5pkg.forge_vorab_kategorie", "", ()),
    (r"^zstd unpack: the source holds no zstd packs \(ampr_zstd\.index\)$", "ps5pkg.forge_vorab_zstd_keine_packs", "", ()),
    (r"^add (?P<von>.+) as (?P<nach>\S+): (?P=von) does not exist$", "ps5pkg.forge_vorab_hinzu_fehlt", "", ()),
    (r"^add (?P<von>.+) as (?P<nach>\S+): (?P<grund>.+)$", "ps5pkg.forge_vorab_hinzu", "grund", _AENDERN_GRUENDE),
    (r"^delete (?P<pfad>.+): (?P=pfad) is not in the game$", "ps5pkg.forge_vorab_loeschen_fehlt", "", ()),
    (r"^(?P<pfad>.+) is inside the source folder (?P<quelle>.+)$", "ps5pkg.forge_vorab_ziel_in_quellordner", "", ()),
    (r"^(?P<pfad>.+) is inside the source (?P<quelle>.+)$", "ps5pkg.forge_vorab_ziel_in_quelle", "", ()),
    (r"^not enough space in (?P<ordner>.+): about (?P<noetig>\d+) MiB needed, (?P<frei>\d+) MiB free \(space a delete just freed may s"
     r"till be being freed; try again in a minute\)$",
     "ps5pkg.forge_vorab_platz_warten", "", ()),
    (r"^not enough space in (?P<ordner>.+): about (?P<noetig>\d+) MiB needed, (?P<frei>\d+) MiB free$", "ps5pkg.forge_vorab_platz", "", ()),
    (r"^(?P<ordner>.+) is FAT32, which cannot hold a file over 4 GiB \((?P<n>\d+) bytes needed\)$", "ps5pkg.forge_vorab_fat32", "", ()),
    (r"^(?P<ordner>.+) \((?P<dateisystem>[^()]+)\) cannot hold a file over (?P<grenze>\d+ \w+) \((?P<n>\d+) bytes needed\)$",
     "ps5pkg.forge_vorab_dateigrenze", "", ()),
    # Nur das Ziel selbst: "rename a to b: b already exists" (einen Schalter, den das Programm nicht setzt) bleibt, wie Forge es schreibt.
    (r"^(?!(?:add|delete|rename|new folder) )(?P<pfad>.+) already exists$", "ps5pkg.forge_vorab_ziel_vorhanden", "", ()),
    (r"^(?P<datei>.+) is (?P<n>\d+) bytes long without its \.ffpfsc: ShadowMountPlus fails to mount a \.ffpfsc whose na"
     r"me is over (?P<grenze>\d+) bytes \(UTF-8, extension excluded\), as its mount point would pass the PS5's (?P<ps5>"
     r"\d+)-byte limit$",
     "ps5pkg.forge_vorab_name_zu_lang_ffpfsc", "", ()),
    (r"^(?P<datei>.+) is (?P<n>\d+) bytes long without its (?P<endung>\.\w+): output names are at most (?P<grenze>\d+) "
     r"bytes \(UTF-8, extension excluded\)$",
     "ps5pkg.forge_vorab_name_zu_lang", "", ()),
    (r"^(?P<pfad>.+) must end in (?P<endung>\.\w+): the extension picks the mount driver$", "ps5pkg.forge_vorab_endung", "", ()),
    (r"^(?:[\w ]+: )?(?P<n>\d+) name problem\(s\) keep this tree out of an? (?P<art>PFS|exFAT) image:$", "ps5pkg.forge_vorab_namen_kopf", "", ()),
    (r"^(?P<pfad>.+): (?P<grund>non-ASCII name \(PFS images hold ASCII names only\)|empty name|'/' in a name|control ch"
     r"aracter in name|name longer than \d+ bytes|'\.' or '\.\.' as a name)$",
     "ps5pkg.forge_vorab_namen_zeile", "grund", _NAME_GRUENDE),
    (r"^(?P<pfad>.+) \((?P<grund>FIFO|character device|block device|symlink|socket|whiteout|unallocated inode|unknown t"
     r"ype)\)$",
     "ps5pkg.forge_sonderdatei_zeile", "grund", _SONDER_GRUENDE),
    (r"^nested deeper than (?P<grenze>\d+) directories \(image readers' limit\): (?P<pfade>.+)$", "ps5pkg.forge_vorab_zu_tief", "", ()),
    (r"^remove backport: eboot\.bin has no readable SDK version, so whether the backport lowered it can't be told$",
     "ps5pkg.forge_vorab_backport_sdk_unlesbar", "", ()),
    (r"^sce_sys/param\.json applicationCategoryType is not a number: only a base game \((?P<spiel>\d+)\) or an app \((?"
     r"P<app>\d+)\) can be packaged; patches and DLC are not supported yet$",
     "ps5pkg.forge_vorab_kategorie_keine_zahl", "", ()),
    (r"^a PS4 game takes no LZ4 or zstd pack, backport, AMPR runtime, metadata, DLC package or DLC strip option$",
     "ps5pkg.forge_vorab_ps4_schalter", "", ()),
    (r"^a patch package \(LIH\) holds only what its update changed, so it can't be converted: open it in Edit to extrac"
     r"t its files$",
     "ps5pkg.forge_vorab_patchpaket", "", ()),
    (r"^(?P<pfad>.+?): an earlier edit's undo journal could not be settled: (?P<grund>.+)$",
     "ps5pkg.forge_edit_nicht_abschliessbar", "grund", _JOURNAL_GRUENDE),
    (r"^a \.ffpfs keeps every file in one run: convert it to \.exfat or \.ffpkg to add files$", "ps5pkg.forge_aendern_ffpfs_am_stueck", "", ()),
    (r"^a (?P<art>\.ffpfsc|\.pkg) can only be rebuilt, not edited in place$", "ps5pkg.forge_aendern_nur_neu_bauen", "", ()),
    (r"^a patch package \(LIH\) can be browsed and extracted from, not edited$", "ps5pkg.forge_aendern_patchpaket", "", ()),
)
#: Saetze, deren Grund eine Aufzaehlung ist (``a, b, c``): Jeder Teil wird fuer sich uebersetzt, ein unbekannter bleibt stehen.
AUFZAEHLUNG = frozenset({
    "ps5pkg.forge_reparieren", "ps5pkg.forge_check_quellhashes_bau", "ps5pkg.forge_check_quellhashes_bau_mehr",
    "ps5pkg.forge_packs_doppelt",
})
#: Gruende, deren Wortlaut nur aus der Befehlszeile oder aus Forges Quelltext gelesen ist (mit den Testspielen nicht auszuloesen).
NUR_GELESEN = (
    "ps5pkg.forge_sign_grund_kopf_unvollstaendig", "ps5pkg.playgo_grund_ohne_kraken", "ps5pkg.playgo_grund_update",
    "ps5pkg.playgo_grund_hash_reihenfolge", "ps5pkg.playgo_grund_laenge", "ps5pkg.playgo_grund_szenario_gross",
    "ps5pkg.playgo_grund_ueberlappt", "ps5pkg.playgo_grund_anzahl", "ps5pkg.playgo_grund_keine_sprache",
    "ps5pkg.forge_pfs_grund_zu_kurz", "ps5pkg.forge_paket_grund_ps4", "ps5pkg.forge_name_grund_leer",
    "ps5pkg.forge_name_grund_schraegstrich", "ps5pkg.forge_name_grund_steuerzeichen", "ps5pkg.forge_name_grund_zu_lang",
    "ps5pkg.forge_name_grund_punkt", "ps5pkg.forge_ampr_alt_mitschnitt", "ps5pkg.forge_ampr_alt_ohne_fassung",
    "ps5pkg.forge_weglassen_grund_entschluesselung", "ps5pkg.forge_weglassen_grund_szenario", "ps5pkg.forge_sprachen_grund_gewaehlt",
    # Aus Forges Quelltext (0.7.3), nach dem Gegenlesen vom 28.12.2026:
    "ps5pkg.playgo_grund_chunkzahl", "ps5pkg.playgo_grund_szenariozahl", "ps5pkg.playgo_grund_ohne_szenariodatei",
    "ps5pkg.playgo_grund_tabelle_ausserhalb", "ps5pkg.playgo_grund_szenario_liste", "ps5pkg.playgo_grund_szenario_chunk",
    "ps5pkg.playgo_grund_szenario_doppelt", "ps5pkg.playgo_grund_ficm_chunk", "ps5pkg.playgo_grund_dateien_chunks",
    "ps5pkg.forge_ampr_alt_spiel_fassung", "ps5pkg.forge_quellart_lz4_gepackt", "ps5pkg.forge_quellart_geaendert",
    "ps5pkg.forge_quellart_dlc", "ps5pkg.forge_quellart_datei", "ps5pkg.forge_weglassen_grund_unreal_saved",
    "ps5pkg.forge_weglassen_grund_unreal_einstellungen", "ps5pkg.forge_reparieren_grund_versionen",
    "ps5pkg.forge_punkt_kennung_echt", "ps5pkg.forge_punkt_modulnamen", "ps5pkg.forge_punkt_ampr_index_lz4",
    "ps5pkg.forge_punkt_ampr_index_passt", "ps5pkg.forge_punkt_ampr_index_fehlt_packs", "ps5pkg.forge_punkt_ampr_index_nicht_lesbar",
    "ps5pkg.forge_punkt_ampr_index_kein_index", "ps5pkg.forge_punkt_ampr_index_veraltet", "ps5pkg.forge_punkt_ampr_index_beanstandet",
    "ps5pkg.forge_index_folge_zstd", "ps5pkg.forge_index_folge_packs", "ps5pkg.forge_index_folge_neu",
    "ps5pkg.forge_index_beispiel_fehlt", "ps5pkg.forge_index_beispiel_groesse", "ps5pkg.forge_index_beispiel_unbekannt",
    "ps5pkg.forge_aendern_grund_fehlt", "ps5pkg.forge_aendern_grund_vorhanden", "ps5pkg.forge_aendern_grund_nicht_im_spiel",
    "ps5pkg.forge_aendern_grund_verknuepfung", "ps5pkg.forge_aendern_grund_keine_datei", "ps5pkg.forge_aendern_grund_im_spielordner",
    "ps5pkg.forge_aendern_grund_ordner", "ps5pkg.forge_aendern_grund_utf8",
    # Nebenbefunde vom 28.12.2026 (ein Protokoll mit gueltiger Pruefsumme und falschem Inhalt laesst sich nicht herstellen):
    "ps5pkg.forge_journal_grund_unstimmig",
    # Aus Forges Quelltext (0.7.4): nur das Aendern am Abbild oder ein Leser fuer andere Pakete kaeme dahin.
    "ps5pkg.forge_paket_grund_schluesselpaket", "ps5pkg.forge_abbild_grund_schluesselpaket",
    "ps5pkg.forge_abbild_grund_kein_schluesselpaket",
    # Zweite Messung (28.12.2026): was sich auch mit beschaedigten Abbildern, Paketen und Packs nicht ausloesen liess.
    "ps5pkg.forge_index_grund_zu_gross", "ps5pkg.forge_index_grund_unerreichbar", "ps5pkg.forge_doppelt_gleich",
    "ps5pkg.forge_abbild_grund_kein_ps5_paket", "ps5pkg.forge_abbild_grund_kein_fertiges_paket", "ps5pkg.forge_sonder_verknuepfung",
    "ps5pkg.forge_sonder_fifo", "ps5pkg.forge_sonder_zeichengeraet", "ps5pkg.forge_sonder_blockgeraet", "ps5pkg.forge_sonder_socket",
    "ps5pkg.forge_sonder_whiteout", "ps5pkg.forge_index_urteil_laufzeit", "ps5pkg.forge_index_urteil_kennung",
    "ps5pkg.forge_index_urteil_version", "ps5pkg.forge_index_urteil_leer", "ps5pkg.forge_index_urteil_zu_viel",
    "ps5pkg.forge_index_urteil_tabelle_groesse", "ps5pkg.forge_index_urteil_tabelle_lage", "ps5pkg.forge_index_urteil_zu_kurz",
    "ps5pkg.forge_index_urteil_eintrag_pfad", "ps5pkg.forge_index_urteil_kein_nul", "ps5pkg.forge_index_urteil_pfad_lang",
    "ps5pkg.forge_index_urteil_name_lang", "ps5pkg.forge_index_urteil_kein_app0", "ps5pkg.forge_index_urteil_pfad_nul",
    "ps5pkg.forge_index_urteil_rueckstrich", "ps5pkg.forge_index_urteil_pfad_punkt", "ps5pkg.forge_index_urteil_platz_nicht_null",
    "ps5pkg.forge_index_urteil_platz_fremd", "ps5pkg.forge_index_urteil_hash", "ps5pkg.forge_index_urteil_nicht_jeder",
    "ps5pkg.forge_index_urteil_zu_voll", "ps5pkg.forge_index_urteil_gross_klein", "ps5pkg.forge_index_urteil_nicht_gefunden",
)
#: So tief folgt :func:`_grund` einem Grund im Grund (eine ``.ffpfsc`` mit entpackten Packs und Aenderungen kommt auf drei).
_TIEFE = 5


@functools.lru_cache(maxsize=None)
def _tabelle(name: str) -> tuple:
    """Die Tabelle mit fertigen Mustern - erst beim ersten Gebrauch uebersetzt (rund 530 Muster)."""
    return tuple((re.compile(muster), schluessel, gruppe, tuple((re.compile(m), s) for m, s in gruende))
                 for muster, schluessel, gruppe, gruende in globals()[name])


def _grund(wert: str, gruende: tuple, t: "Callable[..., str]", tiefe: int = 0) -> str:
    """``wert`` als einer der ``gruende`` in der Sprache von ``t``; trifft keiner, bleibt ``wert``, wie Forge ihn schreibt.

    Steht im Grund wieder einer derselben Tabelle (Gruppen ``innere...``), wird er ebenso uebersetzt.
    """
    for muster, schluessel in gruende:
        treffer = muster.match(wert)
        if treffer is None:
            continue
        teile = {k: "" if v is None else v for k, v in treffer.groupdict().items()}
        if tiefe < _TIEFE:
            for gruppe in teile:
                if gruppe.startswith("innere") and teile[gruppe]:
                    teile[gruppe] = _grund(teile[gruppe], gruende, t, tiefe + 1)
        return t(schluessel, **teile)
    return wert


def _satz(name: str, text: str, t: "Callable[..., str]") -> "str | None":
    """``text`` nach der Tabelle ``name`` in der Sprache von ``t`` - ``None``, wenn kein Muster trifft."""
    roh = str(text).strip()
    for muster, schluessel, gruppe, gruende in _tabelle(name):
        treffer = muster.match(roh)
        if treffer is None:
            continue
        werte = {k: "" if v is None else v for k, v in treffer.groupdict().items()}
        if schluessel in AUFZAEHLUNG:
            # Immer teilen: "a (repaired), b (rewritten)" traefe sonst als Ganzes das Muster des letzten Teils.
            werte[gruppe] = ", ".join(_grund(teil, gruende, t) for teil in werte[gruppe].split(", "))
        elif gruende:
            werte[gruppe] = _grund(werte[gruppe], gruende, t)
        return t(schluessel, **werte)
    return None


def zeile(text: str, t: "Callable[..., str]") -> "str | None":
    """Eine Protokollzeile von Dump Forge in der Sprache von ``t`` - ``None``, wenn der Wortlaut nicht bekannt ist."""
    return _satz("ZEILEN", text, t)


def befund(text: str, t: "Callable[..., str]") -> str:
    """Ein Befund von ``inspect`` in der Sprache von ``t``; ein unbekannter bleibt, wie er ist."""
    satz = _satz("BEFUNDE", text, t)
    return str(text) if satz is None else satz


def fehler(text: str, t: "Callable[..., str]") -> str:
    """Forges Fehlertext in der Sprache von ``t``; ein unbekannter bleibt, wie er ist.

    Ein mehrzeiliger Fehler hat einen Kopf (``preflight failed:``) und je Ursache eine eingerueckte Zeile. Nur unter einem bekannten
    Kopf werden die Folgezeilen uebersetzt; eine unbekannte Folgezeile bleibt stehen.
    """
    zeilen = str(text).strip().splitlines()
    if not zeilen:
        return text
    if len(zeilen) == 1:
        satz = _satz("FEHLER", zeilen[0], t)
        return text if satz is None else satz
    kopf = _satz("FEHLER_KOPF", zeilen[0], t)
    if kopf is None:
        return text
    erg = [kopf]
    for folge in zeilen[1:]:
        satz = _satz("FEHLER_FOLGE", folge, t)
        erg.append(folge if satz is None else folge[:len(folge) - len(folge.lstrip())] + satz)
    return "\n".join(erg)
