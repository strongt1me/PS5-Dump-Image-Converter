# -*- mode: python ; coding: utf-8 -*-
# PyInstaller .spec-Datei fuer PS5 Dump & Image Converter - macOS-Fassung
# =========================================================
# Verwendung:
#   ./Build_macOS.sh          (empfohlen - prueft Abhaengigkeiten mit)
#   pyinstaller PS5ImageConverter_Pro_macos.spec --clean
#
# Voraussetzungen:
#   Python von python.org oder aus Homebrew - das mitgelieferte
#   /usr/bin/python3 bringt kein brauchbares Tcl/Tk mit.
#   pip: pyinstaller pillow cryptography zstandard
#
# Unterschiede zur Linux-Fassung (PS5ImageConverter_Pro_linux.spec):
#   - Ergebnis ist ein Programmbuendel (.app) statt einer einzelnen Datei. Das
#     ist unter macOS keine Geschmacksfrage: Nur ein Buendel bekommt ein Symbol
#     im Dock, einen eigenen Namen in der Menueleiste und eine Info.plist - und
#     nur ueber die Info.plist laesst sich dem System sagen, dass das Fenster in
#     echter Bildschirmaufloesung und im dunklen Erscheinungsbild zu zeichnen
#     ist.
#   - Deshalb COLLECT + BUNDLE statt einer Onefile-Datei. Eine Onefile-Datei
#     liesse sich zwar in ein Buendel legen, entpackt sich aber bei jedem Start
#     neu nach /var/folders; der Start dauert dann Sekunden statt Sekunden-
#     bruchteile, und die Signatur des Buendels sagt nichts mehr ueber das aus,
#     was tatsaechlich laeuft.
#   - icon=app_icon.icns: .ico und .png zeigt der Finder als leeres Blatt.
#
# Unterschiede zur Windows-Fassung (PS5ImageConverter_Pro.spec):
#   - kein version=/uac_admin=: reine Windows-Angaben.
#   - UFS2Tool liegt seit v1.8.72 als eigenstaendiger Bau je Plattform bei
#     Binaerdateien (UFS2Tool.exe, Dokan).
#   - Der Buendelname traegt keine Version, die Ordner unter dist/ dagegen
#     schon: Im Programme-Ordner soll ueber Updates hinweg derselbe Name
#     stehen, damit eine neue Fassung die alte ersetzt statt sich danebenzulegen.
# =========================================================
import glob
import os
import platform
import re

# Pfad zum Projektordner (relativ zur .spec-Datei)
_here = os.path.dirname(os.path.abspath(SPEC))


def _app_version() -> str:
    """Liest APP_VERSION aus dem Hauptprogramm.

    Bewusst ausgelesen statt hier wiederholt: Die Windows-.spec traegt die
    Version fest im Namen, was bei jedem Versionssprung nachgezogen werden
    muss. Fuer die macOS-Fassung genuegt eine Stelle.
    """
    quelle = os.path.join(_here, 'PS5ImageConverter_Pro_FINAL_revised.py')
    try:
        with open(quelle, 'r', encoding='utf-8') as datei:
            for zeile in datei:
                treffer = re.match(r'^APP_VERSION\s*=\s*["\'](.+?)["\']', zeile)
                if treffer:
                    return treffer.group(1)
    except OSError:
        pass
    return 'unbekannt'


_version = _app_version()
# CFBundleShortVersionString erlaubt nur Ziffern und Punkte. Das fuehrende "v"
# aus APP_VERSION muss weg, sonst weist der Finder die Angabe still zurueck und
# zeigt im Informationsfenster gar keine Version an.
_plist_version = _version.lstrip('vV') or '0.0.0'
_arch = platform.machine() or 'x86_64'

#: Name der ausfuehrbaren Datei in Contents/MacOS/. Bewusst ohne Version: Der
#: Kommandozeilenaufruf (--cli) zeigt genau dorthin und soll ueber Updates
#: hinweg gleich bleiben.
_programmname = 'PS5_Dump_Image_Converter'
#: Name des Buendels im Finder und im Dock.
_buendelname = 'PS5 Dump & Image Converter'

#: Symbol des Buendels. Fehlt es, baut PyInstaller ohne Symbol weiter -
#: erzeugen laesst es sich jederzeit mit 'python extract_icon_icns.py'.
_icns = os.path.join(_here, 'app_icon.icns')

_mkpfs_roots = [
    _path
    for _path in glob.glob(os.path.join(_here, 'MkPFS-*'))
    if os.path.isdir(_path) and os.path.isfile(os.path.join(_path, 'mkpfs', '__init__.py'))
]

# Quellordner Datei fuer Datei einsammeln, ohne __pycache__.
# Bei (Ordner, Ziel) nimmt PyInstaller den ganzen Baum mit - also auch eine
# dort liegengebliebene .pyc. Im Buendel laege sie neben ihrer .py, und eine
# veraltete .pyc koennte eine aeltere Fassung des Moduls einschleusen,
# waehrend der Quelltext daneben die neue zeigt: ein Fehler, der sich nur an
# der EXE zeigt und aus der Quelle nie nachstellbar waere.
def _dateien_ohne_pycache(_quelle, _ziel, _ohne=()):
    """Sammelt einen Quellordner fuer die Einbettung.

    ``_ohne`` nennt Unterordner, die draussen bleiben - fuer MkPFS ist das
    ``tests``: Der Testbestand des Autors liegt seit dem 06.09.2026 daneben
    (425 KB) und gehoert in den Pruefstand, nicht in die Auslieferung.
    """
    _eintraege = []
    for _wurzel, _ordner, _dateien in os.walk(_quelle):
        _ordner[:] = [_o for _o in _ordner
                      if _o != '__pycache__' and _o not in _ohne]
        _rel = os.path.relpath(_wurzel, _quelle)
        _unterziel = _ziel if _rel == os.curdir else os.path.join(_ziel, _rel)
        for _datei in _dateien:
            if _datei.endswith(('.pyc', '.pyo')):
                continue
            _eintraege.append((os.path.join(_wurzel, _datei), _unterziel))
    return _eintraege

# Daten-Dateien die in das Programm eingebettet werden
_datas = [
    # app_icon.ico wird zur Laufzeit ueber Pillow gelesen und per iconphoto()
    # gesetzt - das ist das Symbol IM Fenster. Das Symbol DES Buendels im
    # Dock und im Finder ist eine andere Sache: Dafuer reicht PyInstaller
    # weiter unten app_icon.icns nach Contents/Resources durch.
    (os.path.join(_here, 'app_icon.ico'), '.'),
]

# splash_image.png fuer den Splashscreen einbetten falls vorhanden
_splash_image = os.path.join(_here, 'splash_image.png')
if os.path.isfile(_splash_image):
    _datas.append((_splash_image, '.'))

# helloworld-Ordner einbetten (JS Loader Dateien). Die Nutzlasten laufen auf
# der PS5, nicht auf dem Rechner - sie werden hier also genauso gebraucht.
_helloworld = os.path.join(_here, 'helloworld')
if os.path.isdir(_helloworld):
    _datas.append((_helloworld, 'helloworld'))

# 7-Zip fuer .7z und .rar als Quelle von Aufgabe 1 (seit v1.9.70; LGPL, Lizenztext liegt bei).
# Nur die Fassung dieser Plattform - siehe ps5_validator/utils/archiv_quelle.py.
_siebenzip = os.path.join(_here, '7-Zip-26.07')
if os.path.isdir(os.path.join(_siebenzip, 'macos-arm64')):
    # Seit 26.06 je Architektur ein Paket; beide Ordner kommen mit, archiv_quelle waehlt nach platform.machine().
    # Nicht ``_arch``: So heisst oben die Architektur dieses Baus, der Ordner in dist/ hiess sonst immer "..._macos_macos-x64".
    for _siebenzip_arch in ('macos-arm64', 'macos-x64'):
        _datas.append((os.path.join(_siebenzip, _siebenzip_arch), '7-Zip-26.07/' + _siebenzip_arch))
    _datas.append((os.path.join(_siebenzip, 'License.txt'), '7-Zip-26.07'))

# ffpfsc-pkg-tool fuer „PS5 PKG Dump & Image Converter“ (seit v1.9.71; GPL-3.0-or-later, Quelle und
# Lizenz liegen in PS5-PKG-Tool/). Nur der Bau dieser Plattform.
_pkgtool = os.path.join(_here, 'PS5-PKG-Tool')
import platform as _platform
_rid_mac = 'osx-arm64' if _platform.machine().lower() in ('arm64', 'aarch64') else 'osx-x64'
if os.path.isdir(os.path.join(_pkgtool, _rid_mac)):
    _datas.append((os.path.join(_pkgtool, _rid_mac), 'PS5-PKG-Tool/' + _rid_mac))
    _datas.append((os.path.join(_pkgtool, 'LICENSE'), 'PS5-PKG-Tool'))
    _datas.append((os.path.join(_pkgtool, 'NOTICE_Magick.NET.txt'), 'PS5-PKG-Tool'))
    # Die .NET-Laufzeit dazu (seit v2.0.17), damit niemand sie selbst installieren muss. Sie steht nicht in git; das Bauskript holt
    # sie. Ohne sie wird nicht gebaut - sonst fehlte sie still im fertigen Programm.
    _dotnet = os.path.join(_pkgtool, 'dotnet', _rid_mac)
    if not os.path.isdir(os.path.join(_dotnet, 'host', 'fxr')):
        raise SystemExit('FEHLER: .NET-Laufzeit fehlt (%s) - erst: python scripts/dotnet_laufzeit_holen.py' % _dotnet)
    _datas.append((_dotnet, 'PS5-PKG-Tool/dotnet/' + _rid_mac))

# Befehlszeile von Dump Forge (quer3q, GPL-3.0-or-later) fuer den Bau von Paketen aus Spielordnern und Abbildern
# im Bereich „PKG / FPKG“ (seit 16.11.2026; Herkunft und Pruefsummen in Dump-Forge-CLI/README.md). Nur die
# Befehlszeile dieser Plattform, dazu Lizenz und Hinweise.
_forgecli = os.path.join(_here, 'Dump-Forge-CLI')
# Seit Dump Forge 0.6.0 je Architektur eine Datei (vorher macos-universal); forge_cli.unterordner() waehlt genauso.
_forge_unter = 'macos-arm64' if platform.machine().lower() in ('arm64', 'aarch64') else 'macos-x64'
if os.path.isdir(os.path.join(_forgecli, _forge_unter)):
    _datas.append((os.path.join(_forgecli, _forge_unter), 'Dump-Forge-CLI/' + _forge_unter))
    for _n in ('LICENSE', 'THIRD-PARTY-NOTICES.md', 'README.md'):
        _datas.append((os.path.join(_forgecli, _n), 'Dump-Forge-CLI'))

# Lizenzen der mitgelieferten Fremdkomponenten einbetten. Das Programm enthaelt
# die Payloads aus helloworld/ - darunter zftpd unter MIT-Lizenz, die verlangt,
# dass der Lizenztext jeder Kopie beiliegt. Im Fenster CREDITS ist die Datei
# aufrufbar. Unter Linux uebernimmt das die einzige Lizenzablage: Eine
# Registrierung wie in der Windows-Registry gibt es dort nicht.
_third_party = os.path.join(_here, 'THIRD_PARTY_LICENSES.md')
if os.path.isfile(_third_party):
    _datas.append((_third_party, '.'))

# Die Lizenz des Programms selbst (seit 07.10.2026 GPL-3.0-or-later; der
# unveraenderte GPL-Text, Hinweis und Kennung in
# ps5_validator/utils/eigene_lizenz.py). Auch sie verlangt, jeder Kopie
# beizuliegen - bis v1.9.28 fehlte sie im Repo und damit in jedem Bau. Die
# Startmeldung "liegt als Datei bei" stimmt erst seitdem.
_eigene_lizenz = os.path.join(_here, 'LICENSE')
if os.path.isfile(_eigene_lizenz):
    _datas.append((_eigene_lizenz, '.'))

# Benutzerhandbuch einbetten - der Knopf BENUTZERHANDBUCH in der Titelleiste
# oeffnet es ueber open(1). README.md und CHANGELOG.md kommen mit, weil das
# Handbuch auf beide verlinkt. Die FAQ (deutsch und englisch) oeffnet der Knopf
# FAQ links daneben (seit 04.10.2026).
for _doc in ('BENUTZERHANDBUCH.html', 'BENUTZERHANDBUCH_EN.html', 'BENUTZERHANDBUCH_ES.html',
             'BENUTZERHANDBUCH_IT.html', 'BENUTZERHANDBUCH_FR.html',
             'README.md', 'README_DE.md', 'README_ES.md', 'README_IT.md', 'README_FR.md', 'CHANGELOG.md',
             'FAQ.html', 'FAQ_EN.html', 'FAQ_ES.html', 'FAQ_IT.html', 'FAQ_FR.html'):
    _doc_pfad = os.path.join(_here, _doc)
    if os.path.isfile(_doc_pfad):
        _datas.append((_doc_pfad, '.'))

# Die Anleitungen zu den beiden ShadowMountPlus-Fassungen. Das Auswahlfenster
# hinter Knopf 7 oeffnet sie; ohne sie waeren die beiden Knoepfe dort leer.
_anleitungen = os.path.join(_here, 'Anleitungen')
if os.path.isdir(_anleitungen):
    _datas.append((_anleitungen, 'Anleitungen'))

# Der WebKit Autoloader: Installer-Payload und Symbole kommen mit. Die beiden
# Hosts (webkit-autoloader-host_*.exe / .py) NICHT - das Programm laedt sie
# beim ersten Klick auf den Host-Knopf (SHA-256 geprueft) und startet dann
# die gespeicherte Datei. Im Arbeitsbaum duerfen sie liegen; hier bleiben sie draussen.
_webkit = os.path.join(_here, 'PS5 WebKit Autoloader')
if os.path.isdir(_webkit):
    for _wk_datei in sorted(os.listdir(_webkit)):
        if _wk_datei.lower().startswith('webkit-autoloader-host_'):
            continue
        _wk_pfad = os.path.join(_webkit, _wk_datei)
        if os.path.isfile(_wk_pfad):
            _datas.append((_wk_pfad, 'PS5 WebKit Autoloader'))

# Payload fuer die Direktinstallation einer Anwendung. Klein genug, um
# es immer mitzunehmen; ohne das ELF kann das Werkzeug die Kachel auf
# der Konsole nicht anmelden. appinst.c und NOTICE.md kommen mit, weil
# das Payload von GPL-3-Quellen abstammt.
_appinstall = os.path.join(_here, 'PS5-AppInstall')
if os.path.isdir(_appinstall):
    _datas.append((_appinstall, 'PS5-AppInstall'))

# MkPFS-Engine als Quellordner einbetten (z. B. MkPFS-1.1.0/)
for _mkpfs_src in _mkpfs_roots:
    _datas.extend(_dateien_ohne_pycache(_mkpfs_src,
                                        os.path.basename(_mkpfs_src),
                                        _ohne=('tests',)))

# ProsperoPkg 2.5 - das Werkzeug hinter "PS4 & PS5 PKG lesen" ("PKG bauen"
# ist seit dem 02.10.2026 ausgebaut). Alle vier Bauten kommen
# mit: Das Programm waehlt zur Laufzeit nach Betriebssystem und Prozessor
# (prosperopkg.plattformordner()), und wer eine Datei weitergibt, soll sie
# nicht getrennt danebenlegen muessen. Zusammen rund 6 MB.
#
# Bis v1.9.2 stand ProsperoPkg in keiner .spec. Die fertige Datei fand das
# Werkzeug deshalb nur, wenn der Quellordner danebenlag - im Auslieferungs-
# buendel lief "PKG bauen" ins Leere.
_prosperopkg = os.path.join(_here, 'ProsperoPkg-2.5')
if os.path.isdir(_prosperopkg):
    # bin/ und obj/ bleiben draussen: Wer die C#-Quellen daneben einmal
    # uebersetzt, legt unter src/ProsperoPkgCli/ 89 MB .NET-Bauausgabe ab.
    # Der Ordner ist git-ignoriert, deshalb faellt das im Baum nicht auf -
    # in der fertigen Datei aber schon: Die Windows-Fassung wuchs dadurch
    # von 143 auf 182 MB, bemerkt am 06.09.2026 beim Groessenvergleich mit
    # der Vorversion. Gebraucht werden nur die vier fertigen Bauten
    # (linux-x64, osx-arm64, osx-x64, win-x64), zusammen 6 MB.
    _datas.extend(_dateien_ohne_pycache(_prosperopkg, 'ProsperoPkg-2.5',
                                        _ohne=('bin', 'obj')))

# Eingebettetes PS4-FFPFSC (PS4 PKG -> ffpfsc, siehe dort UPSTREAM.md).
# Der Ordner enthaelt neben dem Python-Teil die beiden nativen Helfer in bin/
# und die von diesem Werkzeug geprueften MkPFS-Quellen; die Qt-Oberflaeche der
# Vorlage ist bewusst nicht dabei.
_ps4ffpsc = os.path.join(_here, 'PS4FFPFSC-0.2.9')
if os.path.isdir(_ps4ffpsc):
    _datas.extend(_dateien_ohne_pycache(_ps4ffpsc, 'PS4FFPFSC-0.2.9'))

# Mitgeliefertes PS5 Wee Tools (andy-man, GPL-3.0; NOR-Flash der Konsole,
# siehe dort UPSTREAM.md). Laeuft als eigener Prozess ueber den internen Modus
# --ps5-wee-tools, von einer Kopie im Arbeitsordner.
_wee_tools = os.path.join(_here, 'PS5-Wee-Tools-0.1.8')
if os.path.isdir(_wee_tools):
    _datas.extend(_dateien_ohne_pycache(_wee_tools, 'PS5-Wee-Tools-0.1.8'))

# Profilbilder der Entwickler im Fenster "Credits & Community" (credits_daten).
_credits_bilder = os.path.join(_here, 'credits')
if os.path.isdir(_credits_bilder):
    _datas.extend(_dateien_ohne_pycache(_credits_bilder, 'credits'))

# UFS2Tool 4.1 fuer diese Plattform. Eigenstaendig gebaut (getrimmt,
# ohne Globalisierung), damit auf dem Zielrechner kein .NET 8
# installiert sein muss - der frueher eingebettete Windows-Bau war
# framework-abhaengig und scheiterte ohne .NET stillschweigend.
_ufs2tool = os.path.join(_here, 'UFS2Tool-4.1')
if os.path.isdir(_ufs2tool):
    for _beilage in ('LICENSE', 'pruefsummen.json'):
        _quelle = os.path.join(_ufs2tool, _beilage)
        if os.path.isfile(_quelle):
            _datas.append((_quelle, 'UFS2Tool-4.1'))
    for _ziel in ['osx-arm64', 'osx-x64']:
        _bau = os.path.join(_ufs2tool, _ziel)
        if os.path.isdir(_bau):
            _datas.append((_bau, os.path.join('UFS2Tool-4.1', _ziel)))

# Mitgelieferte AMPR-EMU-/PlayGo-Versionen einbetten. Dadurch steht der
# Versionsspeicher in Aufgabe 7 ohne manuelle Ordnerwahl bereit - und die
# Auslieferung bleibt eine einzige Datei.
#
# In v1.8.94 lag der Ordner daneben, damit sich eine neue AMPR-Fassung
# hineinlegen laesst, ohne neu zu bauen. Das wiegt den Nachteil nicht auf:
# Wer die EXE weitergibt oder verschiebt und den Ordner vergisst, hat in
# Aufgabe 7 keine einzige Version zur Auswahl, ohne dass die Ursache
# erkennbar waere. Ein eigener Ordner bleibt ueber die Ordnerwahl im
# AMPR-EMU-Manager weiterhin moeglich.
_ampr_store = os.path.join(_here, 'PlayGo & AMPR_EMU')
if os.path.isdir(_ampr_store):
    _datas.append((_ampr_store, 'PlayGo & AMPR_EMU'))

# Die Packwerkzeuge des AMPR EMU ("neue Methode"), reiner Python-Quelltext.
_ampr_packtools = os.path.join(_here, 'AMPR_PackTools-4.0')
if os.path.isdir(_ampr_packtools):
    _datas.extend(_dateien_ohne_pycache(_ampr_packtools, 'AMPR_PackTools-4.0'))

# Ersatzbibliotheken fuer den Backport einbetten (je Firmware ein Satz).
_backport_libs = os.path.join(_here, 'Backport_Fakelibs')
if os.path.isdir(_backport_libs):
    _datas.append((_backport_libs, 'Backport_Fakelibs'))

# Mitgelieferte Hintergrundbilder einbetten (Auswahl im Design-Dialog).
_backgrounds = os.path.join(_here, 'Hintergrundbilder')
if os.path.isdir(_backgrounds):
    _datas.append((_backgrounds, 'Hintergrundbilder'))

# tkinterdnd2 (optionales Drag & Drop) bringt eigene, plattformspezifische
# Tcl/Tk-Bibliotheken mit (tkinterdnd2/tkdnd/<plattform>/). Der mitgelieferte
# PyInstaller-Community-Hook sammelt NUR den passenden Plattformordner - unter
# macOS also tkdnd/osx-64/ bzw. osx-arm64/ samt libtkdnd*.dylib. Ein zusaetzlicher
# manueller
# collect_data_files('tkinterdnd2')-Aufruf wuerde damit kollidieren; deshalb
# bewusst keiner (siehe ausfuehrliche Begruendung in der Windows-.spec).

a = Analysis(
    ['PS5ImageConverter_Pro_FINAL_revised.py'],
    pathex=[_here, *_mkpfs_roots],
    binaries=[],
    datas=_datas,
    hiddenimports=[
        # PS5 Wee Tools (PS5-Wee-Tools-0.1.8) liegt als Datenordner bei und
        # laeuft von einer Kopie im Arbeitsordner - PyInstaller sieht seine
        # Importe nicht. Der Waechter test_wee_tools haelt diese Liste gegen
        # den Quelltext des Werkzeugs. winsound gibt es nur unter Windows;
        # das Werkzeug importiert es mit Rueckfall.
        'serial',
        'serial.tools',
        'serial.tools.list_ports',
        'copy',
        'datetime',
        'json',
        'locale',
        'math',
        'random',
        'threading',
        'time',
        'tomllib',
        # LZ4 fuer das eingebettete AMPR-Packwerkzeug
        # (AMPR_PackTools-4.0/ampr_pack_format.py:987 importiert
        # lz4.block erst zur Laufzeit). Der Quelltext dieses Programms
        # importiert es nirgends unmittelbar - ohne diese Zeile findet
        # PyInstaller es nicht, und die neue AMPR-Methode faellt beim
        # Anwender auf 'Normal' zurueck, obwohl alles mitgeliefert ist.
        'lz4',
        'lz4.block',
        # Weitere Module, die ampr_pack.py und ampr_pack_format.py
        # brauchen. Sie liegen als Datenordner bei - PyInstaller liest
        # ihre Importe nicht.
        #
        # 'ctypes.util' hat es am 08.09.2026 beim Anwender zerlegt:
        # ctypes selbst ist eingebettet (samt _endian, _layout,
        # wintypes), das Untermodul util aber nicht - das zieht nur
        # herein, wer es ausdruecklich einbindet. Die neue Methode
        # brach damit sofort ab, sobald sie loslief.
        #
        # So wurde die Liste bestimmt: die Importe der beiden Dateien
        # einsammeln und gegen build/*/Analysis-00.toc halten. Von 23
        # gebrauchten Modulen fehlten genau diese vier. Bewacht von
        # test_ampr_assetpakete.EigenstaendigkeitTests.
        # Diese vier fehlten gemessen in der fertigen Datei.
        'array',
        'binascii',
        'ctypes.util',
        'math',
        # Diese beiden lagen nur zufaellig drin - ein anderes Modul
        # zog sie mit. Auf einen solchen Umweg sollte sich nichts
        # verlassen: Genau so war ctypes eingebettet und ctypes.util
        # trotzdem nicht da.
        'dataclasses',
        'fnmatch',
        'cryptography',
        'cryptography.hazmat.primitives.ciphers',
        'zlib_ng',
        'zlib_ng.zlib_ng',
        'unicodedata',
        'contextvars',
        'concurrent.futures',
        # Dynamisch importierter FFPKG-Validatorpfad
        'ps5_validator',
        'ps5_validator.core',
        'ps5_validator.core.dispatcher',
        'ps5_validator.core.validator_base',
        'ps5_validator.modules',
        'ps5_validator.modules.ffpkg_validator',
        'ps5_validator.modules.dump_validator',
        'ps5_validator.modules.extfat_validator',
        'ps5_validator.modules.ffpfs_validator',
        'ps5_validator.utils',
        'ps5_validator.utils.ffpkg_support',
        'ps5_validator.utils.file_io',
        'ps5_validator.utils.hashing',
        'ps5_validator.utils.logger',
        'ps5_validator.utils.pkg_reader',
        'ps5_validator.utils.pkg_merger',
        'ps5_validator.utils.param_manifest',
        'ps5_validator.utils.dump_rename',
        'ps5_validator.utils.i18n',
        'ps5_validator.utils.anzeige_diagnose',
        'ps5_validator.utils.anzeige_skalierung',
        'ps5_validator.utils.bibliothek_raster',
        'ps5_validator.utils.bibliothek_zeichnen',
        'ps5_validator.utils.bibliothek_app',
        'ps5_validator.utils.bibliothek_bannerbild',
        'ps5_validator.utils.cooling_center',
        'ps5_validator.utils.bibliothek_fortschritt',
        'ps5_validator.utils.bibliothek_paket',
        'ps5_validator.utils.bibliothek_verschieben',
        'ps5_validator.utils.ufs2_leser',
        'ps5_validator.utils.ablegen_admin',
        'ps5_validator.utils.hinweisfeld',
        'ps5_validator.utils.exfat_gezielt',
        'ps5_validator.utils.aktualisierungen',
        'ps5_validator.utils.ini_config',
        # Betriebssystem-Abstraktion (Schriften, Rechte, Dateien oeffnen)
        'ps5_validator.utils.plattform',
        # dpi_upload bewusst NICHT gebuendelt - wie in der Windows-.spec.
        'ps5_validator.utils.self_reader',
        'ps5_validator.utils.ps5_downloads',
        'ps5_validator.utils.ps5_backport',
        # Tkinter
        'tkinter',
        'tkinter.ttk',
        'tkinter.filedialog',
        'tkinter.messagebox',
        'tkinter.simpledialog',
        # Optionales Drag & Drop (Quelle/Ziel/Temp)
        'tkinterdnd2',
        # Optionale Live-Systemtelemetrie (CPU/RAM) waehrend laufender Aufgaben
        'psutil',
        # Pillow
        'PIL',
        'PIL.Image',
        'PIL.ImageTk',
        # Bruecke zwischen Pillow und Tcl/Tk. Sie wird nur zur Laufzeit aus
        # ImageTk heraus geladen, taucht also in keiner Importkette auf.
        # Ohne diesen Eintrag baut das Programm anstandslos und stuerzt beim
        # ersten Bild im Fenster ab: "No module named 'PIL._tkinter_finder'",
        # gefolgt von 'invalid command name "PyImagingPhoto"'. Unter Windows
        # loest der mitgelieferte PyInstaller-Hook das von selbst.
        'PIL._tkinter_finder',
        'PIL.ImageDraw',
        'PIL.ImageFilter',
        'PIL.ImageFont',
        'PIL.FpxImagePlugin',
        'PIL.MicImagePlugin',
        # Multiprocessing
        'multiprocessing',
        'multiprocessing.pool',
        # Stdlib
        'threading',
        'queue',
        'io',
        'base64',
        'tempfile',
        'subprocess',
        'pathlib',
        'struct',
        'hashlib',
        'zipfile',
        'shutil',
        'ctypes',
        'argparse',
        'datetime',
        'lzma',
        'pkgutil',
        'uuid',
        'zlib',
        'json',
        'logging',
        're',
        'os',
        'sys',
        'time',
        'urllib',
        'urllib.request',
        'urllib.parse',
        'webbrowser',
        'ftplib',
        'socket',
        'ssl',
        'stat',
        'http.server',
        'http.client',
        'email.utils',
        # Drittanbieter
        'cryptography',
        'cryptography.hazmat',
        'cryptography.hazmat.primitives',
        'cryptography.hazmat.primitives.ciphers',
        'cryptography.hazmat.primitives.hashes',
        'cryptography.hazmat.backends',
        'cryptography.hazmat.backends.openssl',
        'zstandard',
        # Vendorte MkPFS-Module fuer Analyse/Packaging explizit bekanntmachen
        'mkpfs',
        'mkpfs.ampr',
        'mkpfs.cli',
        'mkpfs.consts',
        'mkpfs.exfat',
        'mkpfs.exfat_writer',
        'mkpfs.logging',
        'mkpfs.pbar',
        'mkpfs.pfs',
        'mkpfs.utils',
        # bcrypt und PyNaCl standen hier bis v1.9.29: Abhaengigkeiten von
        # paramiko, das das Programm seit v1.8.93 nirgends benutzt. Gemessen
        # an der v1.9.29-EXE: 23 Module fuer nichts.
    ],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[
        'matplotlib',
        'numpy',
        'scipy',
        'pandas',
        'PyQt5',
        'PyQt6',
        'wx',
        'gi',
        # Pillows ImageMath rechnet mit uebergebenen Ausdruecken und hat eine offene Schwachstelle; das Programm nutzt es nirgends.
        'PIL.ImageMath',
        'PIL._imagingmath',
        # Reine Windows-Nutzlast: UFS2Tool.exe, dessen Laufzeit und der
        # Dokan-Treiber, alle als Base64 hinterlegt. Unter macOS nicht
        # ausfuehrbar; die Aufrufwege dorthin steigen vorher mit einer
        # eindeutigen Meldung aus.
    ],
    noarchive=False,
    optimize=1,
)

pyz = PYZ(a.pure, a.zipped_data)

exe = EXE(
    pyz,
    a.scripts,
    [],
    # True = die Bibliotheken wandern nicht in die Programmdatei, sondern
    # daneben. Genau das braucht ein Buendel: Contents/MacOS/ fuer das Programm,
    # Contents/Frameworks/ fuer alles Mitgelieferte.
    exclude_binaries=True,
    name=_programmname,
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    # False = kein Terminalfenster. Aus einer Shell gestartet landen Meldungen
    # weiterhin auf stdout/stderr; ueber den Finder gestartet bleibt es still.
    console=False,
    disable_windowed_traceback=False,
    # False, obwohl ein Buendel Dateien annehmen koennte: argv_emulation faengt
    # das Apple-Event "oeffne Dokument" mit einer eigenen Ereignisschleife ab,
    # bevor Tk seine eigene startet. Bei einem Tk-Programm bleibt das Fenster
    # danach bis zum ersten Klick taub. Dateien nimmt das Programm ohnehin ueber
    # seine eigenen Auswahldialoge und per Drag & Drop entgegen.
    argv_emulation=False,
    # None = fuer die Architektur bauen, auf der gebaut wird. 'universal2' setzt
    # voraus, dass jedes einzelne Rad (Pillow, cryptography, zstandard, zlib-ng)
    # als universal2 vorliegt; ein einziges ohne arm64-Anteil laesst den Bau
    # erst ganz am Ende scheitern.
    target_arch=None,
    # Die Signatur setzt Build_macOS.sh nachtraeglich ueber codesign: Sie muss
    # das fertige Buendel umfassen, PyInstaller signiert hier nur die einzelne
    # Programmdatei.
    codesign_identity=None,
    entitlements_file=None,
    icon=_icns if os.path.isfile(_icns) else None,
)

coll = COLLECT(
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    # Dieser Ordner ist das Zwischenergebnis, nicht das Auslieferungsstueck. Er
    # traegt Version und Architektur, damit mehrere Baustaende nebeneinander
    # liegen koennen, ohne sich zu ueberschreiben.
    name=f'{_programmname}_{_version}_macos_{_arch}',
)

app = BUNDLE(
    coll,
    name=f'{_buendelname}.app',
    icon=_icns if os.path.isfile(_icns) else None,
    bundle_identifier='com.jbuserc0re.ps5dumpimageconverter',
    version=_plist_version,
    info_plist={
        # CFBundleName steht in der Menueleiste neben dem Apfel. Apple empfiehlt
        # dort hoechstens 15 Zeichen; der volle Name steht im Finder darunter.
        'CFBundleName': 'PS5 Converter',
        'CFBundleDisplayName': _buendelname,
        'CFBundleShortVersionString': _plist_version,
        'CFBundleVersion': _plist_version,
        'CFBundleExecutable': _programmname,
        'CFBundlePackageType': 'APPL',
        'LSApplicationCategoryType': 'public.app-category.utilities',
        # Ohne diesen Eintrag zeichnet macOS das Fenster aus einem einfach
        # aufgeloesten Puffer in doppelter Groesse - auf jedem Retina-Bildschirm
        # sichtbar unscharf.
        'NSHighResolutionCapable': True,
        # False = das dunkle Erscheinungsbild des Systems gilt auch hier. Fehlt
        # der Eintrag, zwingt macOS aeltere Tk-Fassungen in das helle
        # Aqua-Aussehen; die hellen Systemleisten stossen sich dann mit dem
        # dunklen Design des Programms.
        'NSRequiresAquaSystemAppearance': False,
        'LSMinimumSystemVersion': '11.0',
        # Beginnt mit der Copyright-Zeile aus LICENSE (test_eigene_lizenz.py).
        'NSHumanReadableCopyright': 'Copyright (C) 2026 strongt1me - GPL-3.0-or-later',
        # Kein CFBundleDocumentTypes: Ohne argv_emulation (siehe oben) bekommt
        # das Programm das Apple-Event zum Oeffnen einer Datei gar nicht zu
        # sehen. Eine Dateizuordnung anzumelden, die dann nichts tut, waere
        # schlechter als keine.
    },
)
