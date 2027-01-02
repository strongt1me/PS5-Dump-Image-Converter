# =============================================================================
# PS5 Dump & Image Converter v2.0.16 - EXE Build-Skript
# =============================================================================
# Einfach per Doppelklick starten - keine manuelle Execution Policy noetig!
# Das Skript startet sich bei Bedarf automatisch mit Bypass-Policy neu.
# =============================================================================

param(
    [switch]$MitOnly
)

# --- Selbst-Neustart mit Bypass-Policy (loest "Ausfuehrung deaktiviert"-Fehler) ---
if ($ExecutionContext.SessionState.LanguageMode -ne "FullLanguage") {
    $restartArgs = @("-NoProfile", "-ExecutionPolicy", "Bypass", "-File", $PSCommandPath)
    foreach ($entry in $PSBoundParameters.GetEnumerator()) {
        $name = [string]$entry.Key
        $value = $entry.Value

        if ($value -is [System.Management.Automation.SwitchParameter]) {
            if ($value.IsPresent) {
                $restartArgs += "-$name"
            }
            continue
        }

        if ($null -eq $value) {
            continue
        }

        if ($value -is [SecureString]) {
            Write-Host "WARNUNG: Parameter '-$name' ist SecureString und wird beim Neustart nicht automatisch uebergeben." -ForegroundColor Yellow
            continue
        }

        $restartArgs += "-$name"
        $restartArgs += [string]$value
    }

    Start-Process powershell.exe -ArgumentList $restartArgs -Verb RunAs -Wait
    exit
}

$ErrorActionPreference = "Stop"
Set-Location -Path $PSScriptRoot

$EXE_VERSION = "v2.0.16"
$EXE_NAME    = "PS5_Dump_Image_Converter_$EXE_VERSION.exe"

# Ablage unter dist/ - je Plattform ein Ordner.
#
# Bis v1.8.92 landete alles nebeneinander in dist/: Windows, Linux,
# macOS und die Auslieferungsbuendel, zuletzt 127 Eintraege und 23 GB.
# Wer die Dateien einer bestimmten Fassung suchte, musste sie sich aus
# der Liste zusammenklauben.
#
# Die Buendel bleiben dabei ganze Ordner. Sie sind das, was man
# weitergibt - Programm, README, Changelog, Handbuch und Lizenzen -, und
# duerfen nicht nach Plattform auseinandergenommen werden.
$ORDNER_WINDOWS = Join-Path $PSScriptRoot "dist\Windows"
$ORDNER_LINUX   = Join-Path $PSScriptRoot "dist\Linux"
$ORDNER_MACOS   = Join-Path $PSScriptRoot "dist\macOS"
$ORDNER_BUENDEL = Join-Path $PSScriptRoot "dist\Buendel"
foreach ($_o in @($ORDNER_WINDOWS, $ORDNER_LINUX, $ORDNER_MACOS, $ORDNER_BUENDEL)) {
    if (-not (Test-Path $_o)) { New-Item -ItemType Directory -Path $_o -Force | Out-Null }
}

if ($MitOnly) {
    Write-Host "      Hinweis: -MitOnly ist veraltet und hat keine zusaetzliche Wirkung." -ForegroundColor DarkGray
}

Write-Host ""
Write-Host "=============================================" -ForegroundColor Cyan
Write-Host "  PS5 Dump & Image Converter - EXE Build   " -ForegroundColor Cyan
Write-Host "  Version: $EXE_VERSION                    " -ForegroundColor Cyan
Write-Host "=============================================" -ForegroundColor Cyan
Write-Host ""

# --- Interpreter waehlen ---
# Bevorzugt der Projekt-Interpreter aus .venv: Damit entstehen EXE und
# Testlaeufe auf derselben Python-Version. Fehlt die Umgebung, wird das
# System-Python verwendet.
$PYTHON = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
if (-not (Test-Path $PYTHON)) {
    $PYTHON = "python"
    Write-Host "      Hinweis: .venv nicht gefunden - System-Python wird verwendet." -ForegroundColor Yellow
}

# --- Schritt 1: Python pruefen ---
Write-Host "[1/5] Pruefe Python-Installation..." -ForegroundColor Yellow
Write-Host "      Interpreter: $PYTHON" -ForegroundColor Gray
try {
    $pyVer = & $PYTHON --version 2>&1
    Write-Host "      $pyVer gefunden." -ForegroundColor Green
} catch {
    Write-Host "FEHLER: Python nicht gefunden. Bitte von https://python.org installieren." -ForegroundColor Red
    exit 1
}

# --- Schritt 2: Pakete installieren ---
Write-Host ""
Write-Host "[2/5] Installiere/aktualisiere Abhaengigkeiten..." -ForegroundColor Yellow
Write-Host "      pip aktualisieren..." -ForegroundColor Gray
& $PYTHON -m pip install --upgrade pip --quiet
Write-Host "      PyInstaller installieren/aktualisieren..." -ForegroundColor Gray
& $PYTHON -m pip install pyinstaller --upgrade --quiet
if ($LASTEXITCODE -ne 0) {
    Write-Host "FEHLER: PyInstaller konnte nicht installiert werden." -ForegroundColor Red
    exit 1
}
$pyiVer = & $PYTHON -m PyInstaller --version 2>&1
Write-Host "      PyInstaller $pyiVer bereit." -ForegroundColor Green
Write-Host "      Pillow installieren/aktualisieren..." -ForegroundColor Gray
& $PYTHON -m pip install pillow --upgrade --quiet
if ($LASTEXITCODE -ne 0) {
    Write-Host "FEHLER: Pillow konnte nicht installiert werden." -ForegroundColor Red
    exit 1
}
Write-Host "      cryptography installieren/aktualisieren..." -ForegroundColor Gray
& $PYTHON -m pip install cryptography --upgrade --quiet
if ($LASTEXITCODE -ne 0) {
    Write-Host "FEHLER: cryptography konnte nicht installiert werden." -ForegroundColor Red
    exit 1
}
Write-Host "      zstandard installieren/aktualisieren..." -ForegroundColor Gray
& $PYTHON -m pip install zstandard --upgrade --quiet
if ($LASTEXITCODE -ne 0) {
    Write-Host "FEHLER: zstandard konnte nicht installiert werden." -ForegroundColor Red
    exit 1
}
Write-Host "      zlib-ng 1.1.0 installieren (MkPFS-Abhaengigkeit, festgenagelt)..." -ForegroundColor Gray
# Auf 1.1.0 festgenagelt (06.11.2026): buendelt zlib-ng 2.3.3 statt 2.2.5 und schreibt auf Stufe 9 (Vorgabe von
# Aufgabe 1) andere Bytes als 1.0.0; an der Konsole geprueft (Teardown: der Entpacker der PS5 nimmt sie, 86 betroffene
# Dateien byte-gleich). Weiter anheben nur nach einem Konsolentest - dann requirements.txt und beide Shell-Skripte
# mit anpassen (test_zlib_ng_festgenagelt).
& $PYTHON -m pip install zlib-ng==1.1.0 --upgrade --quiet
if ($LASTEXITCODE -ne 0) {
    Write-Host "FEHLER: zlib-ng konnte nicht installiert werden." -ForegroundColor Red
    exit 1
}
# paramiko wurde hier bis v1.9.29 installiert (fuer "SFTP-Unterstuetzung").
# Das Programm benutzt es seit v1.8.93 nirgends - es geht ueber
# urllib.request ins Netz und ueber ftplib auf die Konsole. In der EXE landete
# es ohnehin nicht; nur seine Abhaengigkeiten bcrypt und PyNaCl kamen ueber
# die hiddenimports mit (23 Module fuer nichts, an v1.9.29 gemessen).
Write-Host "      tkinterdnd2 installieren/aktualisieren (Drag & Drop, optional)..." -ForegroundColor Gray
& $PYTHON -m pip install tkinterdnd2 --upgrade --quiet
if ($LASTEXITCODE -ne 0) {
    Write-Host "WARNUNG: tkinterdnd2 konnte nicht installiert werden - EXE laeuft ohne Drag & Drop." -ForegroundColor Yellow
}
Write-Host "      psutil installieren/aktualisieren (Live-Systemtelemetrie, optional)..." -ForegroundColor Gray
& $PYTHON -m pip install psutil --upgrade --quiet
if ($LASTEXITCODE -ne 0) {
    Write-Host "WARNUNG: psutil konnte nicht installiert werden - EXE zeigt keine CPU/RAM-Telemetrie." -ForegroundColor Yellow
}
Write-Host "      lz4 installieren/aktualisieren (AMPR-Assetpakete, optional)..." -ForegroundColor Gray
& $PYTHON -m pip install lz4 --upgrade --quiet
if ($LASTEXITCODE -ne 0) {
    Write-Host "WARNUNG: lz4 konnte nicht installiert werden - die neue AMPR-EMU-Methode (Asset-Pack) faellt dann auf 'Normal' zurueck." -ForegroundColor Yellow
}
Write-Host "      pyserial installieren/aktualisieren (PS5 Wee Tools, optional)..." -ForegroundColor Gray
& $PYTHON -m pip install pyserial --upgrade --quiet
if ($LASTEXITCODE -ne 0) {
    Write-Host "WARNUNG: pyserial konnte nicht installiert werden - PS5 Wee Tools startet dann nicht." -ForegroundColor Yellow
}
# Nur Windows: Weboberflaechen der Konsole rechts im Programm (WebView2 ueber
# pythonnet; aus pywebview kommen nur die beiden DLLs von Microsoft).
Write-Host "      pythonnet installieren/aktualisieren (Weboberflaechen im Programm, optional)..." -ForegroundColor Gray
& $PYTHON -m pip install pythonnet --upgrade --quiet
if ($LASTEXITCODE -ne 0) {
    Write-Host "WARNUNG: pythonnet konnte nicht installiert werden - Weboberflaechen oeffnen dann im Browser." -ForegroundColor Yellow
}
Write-Host "      pywebview installieren/aktualisieren (WebView2-DLLs, optional)..." -ForegroundColor Gray
& $PYTHON -m pip install pywebview --upgrade --quiet
if ($LASTEXITCODE -ne 0) {
    Write-Host "WARNUNG: pywebview konnte nicht installiert werden - Weboberflaechen oeffnen dann im Browser." -ForegroundColor Yellow
}
Write-Host "      Alle Pakete installiert." -ForegroundColor Green

# --- Schritt 3: Pflicht-Dateien pruefen ---
Write-Host ""
Write-Host "[3/5] Pruefe Pflicht-Dateien..." -ForegroundColor Yellow
$missingFiles = @()
$requiredFiles = @(
    "PS5ImageConverter_Pro_FINAL_revised.py",
    "PS5ImageConverter_Pro.spec",
    "extract_icon.py"
) 
foreach ($requiredFile in $requiredFiles) {
    if (-not (Test-Path $requiredFile)) {
        Write-Host "      FEHLER: $requiredFile fehlt!" -ForegroundColor Red
        $missingFiles += $requiredFile
    } else {
        Write-Host "      OK: $requiredFile" -ForegroundColor Green
    }
}

# MkPFS 1.1.0 muss als entpackter Quellordner vorliegen
$mkpfsSrcOk = Test-Path "MkPFS-1.1.0\mkpfs\__init__.py"
if (-not $mkpfsSrcOk) {
    Write-Host "      FEHLER: MkPFS 1.1.0 fehlt (erwartet: MkPFS-1.1.0\\mkpfs\\__init__.py)" -ForegroundColor Red
    $missingFiles += "MkPFS 1.1.0"
} else {
    if ($mkpfsSrcOk) {
        Write-Host "      OK: MkPFS-1.1.0\\mkpfs\\__init__.py" -ForegroundColor Green
    }
}

if ($missingFiles.Count -gt 0) {
    Write-Host ""
    Write-Host "FEHLER: Pflicht-Dateien fehlen. Bitte den Quellordner vollständig bereitstellen." -ForegroundColor Red
    exit 1
}

# helloworld-Ordner pruefen (optional aber empfohlen)
if (Test-Path "helloworld") {
    $jsCount = (Get-ChildItem "helloworld" -Filter "*.js").Count
    $elfCount = (Get-ChildItem "helloworld" -Filter "*.elf").Count
    if (($jsCount + $elfCount) -gt 0) {
        Write-Host "      OK: helloworld/ ($jsCount JS, $elfCount ELF Dateien)" -ForegroundColor Green
    } else {
        # Ein leerer Ordner wird von PyInstaller nicht eingebettet - die
        # Schnellauswahl im JS Loader bleibt dann leer.
        Write-Host "      WARNUNG: helloworld/ ist leer - JS Loader hat keine Schnellzugriff-Dateien" -ForegroundColor Yellow
    }
} else {
    Write-Host "      WARNUNG: helloworld/ fehlt - JS Loader hat keine Schnellzugriff-Dateien" -ForegroundColor Yellow
}

# --- Schritt 4: Alt-Artefakte bereinigen + Icon synchronisieren ---
Write-Host ""
Write-Host "[4/5] Bereinige alte Build-Artefakte und synchronisiere App-Icon..." -ForegroundColor Yellow
$buildDir = Join-Path $PSScriptRoot "build"
$distExePath = Join-Path $ORDNER_WINDOWS $EXE_NAME

if (Test-Path $buildDir) {
    Remove-Item $buildDir -Recurse -Force
    Write-Host "      build/ entfernt." -ForegroundColor Green
} else {
    Write-Host "      build/ bereits sauber." -ForegroundColor DarkGray
}

if (Test-Path $distExePath) {
    Remove-Item $distExePath -Force
    Write-Host "      Alte EXE entfernt: dist\$EXE_NAME" -ForegroundColor Green
} else {
    Write-Host "      Keine alte EXE im dist/-Ordner gefunden." -ForegroundColor DarkGray
}

& $PYTHON extract_icon.py
if ($LASTEXITCODE -ne 0) {
    Write-Host "FEHLER: Icon-Extraktion fehlgeschlagen." -ForegroundColor Red
    exit 1
}
Write-Host "      app_icon.ico synchronisiert." -ForegroundColor Green

# Microsofts .NET-Laufzeit fuer das Paketwerkzeug (seit v2.0.17 im Programm). Liegt sie schon da, wird nichts geladen.
& $PYTHON scripts\dotnet_laufzeit_holen.py win-x64
if ($LASTEXITCODE -ne 0) {
    Write-Host "FEHLER: .NET-Laufzeit fehlt und laesst sich nicht holen." -ForegroundColor Red
    exit 1
}

# --- Schritt 5: EXE erstellen ---
Write-Host ""
Write-Host "[5/5] Erstelle EXE (dauert 2-5 Minuten)..." -ForegroundColor Yellow
Write-Host "      (cryptography und die .NET-Werkzeuge erhoehen die Groesse etwas)" -ForegroundColor Gray
Write-Host "      (UPX-Komprimierung ist deaktiviert, um False Positives zu reduzieren)" -ForegroundColor Gray
Write-Host ""
& $PYTHON -m PyInstaller PS5ImageConverter_Pro.spec --clean --noconfirm
if ($LASTEXITCODE -ne 0) {
    Write-Host ""
    Write-Host "FEHLER: EXE-Erstellung fehlgeschlagen." -ForegroundColor Red
    Write-Host "Tipp: Fehlermeldung oben lesen. Haeufige Ursachen:" -ForegroundColor Yellow
    Write-Host "  - Fehlende Pakete: pip install pillow cryptography zstandard" -ForegroundColor Yellow
    exit 1
}

# --- Ergebnis ---
Write-Host ""
Write-Host "=============================================" -ForegroundColor Green
Write-Host "  BUILD ERFOLGREICH!" -ForegroundColor Green
Write-Host "=============================================" -ForegroundColor Green
Write-Host ""
# PyInstaller legt die EXE in dist\ ab. Dort sammelte sich mit der Zeit
# alles nebeneinander - Windows, Linux, macOS und die Buendel, zuletzt 127
# Eintraege. Seit v1.8.93 bekommt jede Plattform ihren Ordner; die frisch
# gebaute Datei wandert gleich dorthin.
$exeRoh  = Join-Path $PSScriptRoot "dist\$EXE_NAME"
$exePath = Join-Path $ORDNER_WINDOWS $EXE_NAME
if (Test-Path $exeRoh) {
    if (-not (Test-Path $ORDNER_WINDOWS)) { New-Item -ItemType Directory -Path $ORDNER_WINDOWS -Force | Out-Null }
    Move-Item $exeRoh $exePath -Force
}
# Der AMPR-/PlayGo-Ordner steckt wieder IN der EXE (siehe .spec).
#
# Zwischenzeitlich lag er daneben, damit sich eine neue AMPR-Fassung
# hineinlegen laesst, ohne neu zu bauen. Das wiegt den Nachteil nicht auf:
# Wer die EXE weitergibt oder verschiebt und den Ordner vergisst, hat in
# Aufgabe 7 keine einzige Version zur Auswahl - ohne erkennbare Ursache.
# Die Auslieferung ist wieder eine einzige Datei.
#
# Ein eigener Ordner bleibt moeglich: Der AMPR-EMU-Manager hat dafuer eine
# Ordnerwahl, und --ampr-store tut auf der Kommandozeile dasselbe.
$AMPR_QUELLE = Join-Path $PSScriptRoot "PlayGo & AMPR_EMU"
if (-not (Test-Path $AMPR_QUELLE)) {
    Write-Host "      WARNUNG: 'PlayGo & AMPR_EMU' nicht gefunden - Aufgabe 7 findet keine Versionen." -ForegroundColor Yellow
}

# Ein danebenliegender Ordner aus einem frueheren Bau wuerde nur verwirren.
$amprAlt = Join-Path $ORDNER_WINDOWS "PlayGo & AMPR_EMU"
if (Test-Path $amprAlt) {
    Remove-Item $amprAlt -Recurse -Force
    Write-Host "      Alten AMPR-Ordner neben der EXE entfernt (steckt jetzt darin)." -ForegroundColor Gray
}

if (Test-Path $exePath) {
    $sizeMB = [math]::Round((Get-Item $exePath).Length / 1MB, 1)
    Write-Host "  EXE:     dist\Windows\$EXE_NAME" -ForegroundColor White
    Write-Host "  Groesse: $sizeMB MB" -ForegroundColor White
} else {
    Write-Host "  EXE:     dist\Windows\$EXE_NAME" -ForegroundColor White
}
# --- Auslieferungsbuendel zusammenstellen ---
#
# Bis v1.8.49 wurde dieser Ordner von Hand gefuellt. Nach einem Bau blieb er
# deshalb mit der alten Fassung liegen, ohne dass es jemand merkte - dieselbe
# Art Fehler, die schon das Handbuch-PDF zwei Versionen alt werden liess.
# Jetzt entsteht er bei jedem erfolgreichen Bau neu.
#
# Die Linux-Programmdatei kommt mit, WENN sie vorhanden ist. Sie entsteht in
# WSL ueber ./Build_Linux.sh und liegt danach in dist/; fehlt sie, ist das
# kein Fehler - das Buendel enthaelt dann nur die Windows-Fassung.
#
# Dasselbe gilt fuer die macOS-Fassung. Sie entsteht auf einem Mac ueber
# ./Build_macOS.sh --dmg; das .app-Buendel selbst ist ein Ordner und taugt
# nicht zum Weitergeben ueber Windows, weil dabei Rechte und erweiterte
# Attribute verlorengehen - und mit ihnen die Signatur. Deshalb wird nur das
# fertige Abbild uebernommen. Zwei Architekturen, weil ein Buendel immer nur
# zu einer passt.
$buendelName = "PS5_Dump_Image_Converter_$EXE_VERSION"
$buendel     = Join-Path $ORDNER_BUENDEL $buendelName
$linuxName   = "PS5_Dump_Image_Converter_${EXE_VERSION}_linux_x86_64"
$macosNamen  = @(
    "PS5_Dump_Image_Converter_${EXE_VERSION}_macos_arm64.dmg",
    "PS5_Dump_Image_Converter_${EXE_VERSION}_macos_x86_64.dmg"
)

if (Test-Path $exePath) {
    Write-Host ""
    Write-Host "  Buendel: dist\Buendel\$buendelName" -ForegroundColor White
    if (Test-Path $buendel) { Remove-Item $buendel -Recurse -Force }
    New-Item -ItemType Directory -Path $buendel -Force | Out-Null

    # Jede Plattform aus ihrem eigenen Ordner holen.
    $mitnehmen  = @(Join-Path $ORDNER_WINDOWS $EXE_NAME)
    $mitnehmen += Join-Path $ORDNER_LINUX $linuxName
    $mitnehmen += $macosNamen | ForEach-Object { Join-Path $ORDNER_MACOS $_ }
    $mitnehmen += @("README.md", "README_DE.md", "README_ES.md", "README_IT.md", "README_FR.md", "CHANGELOG.md",
                    "BENUTZERHANDBUCH.pdf", "BENUTZERHANDBUCH_EN.pdf", "BENUTZERHANDBUCH_ES.pdf",
                    "BENUTZERHANDBUCH_IT.pdf", "BENUTZERHANDBUCH_FR.pdf",
                    "FAQ.pdf", "FAQ_EN.pdf", "FAQ_ES.pdf", "FAQ_IT.pdf", "FAQ_FR.pdf",
                    "LICENSE", "THIRD_PARTY_LICENSES.md") |
                  ForEach-Object { Join-Path $PSScriptRoot $_ }

    foreach ($quelle in $mitnehmen) {
        $name = Split-Path $quelle -Leaf
        if (Test-Path $quelle) {
            Copy-Item $quelle $buendel -Force
            $mb = [math]::Round((Get-Item $quelle).Length / 1MB, 2)
            Write-Host ("           {0,-46} {1,8} MB" -f $name, $mb) -ForegroundColor Gray
        } elseif ($name -eq $linuxName) {
            Write-Host "           (keine Linux-Fassung in dist/Linux - uebersprungen)" -ForegroundColor DarkGray
        } elseif ($macosNamen -contains $name) {
            # Nur einmal melden: Von den beiden Architekturen kann hoechstens
            # eine dort liegen, die andere fehlt zwangslaeufig.
            if ($name -eq $macosNamen[0]) {
                Write-Host "           (keine macOS-Fassung in dist/macOS - uebersprungen)" -ForegroundColor DarkGray
            }
        } else {
            Write-Host "           FEHLT: $name" -ForegroundColor Yellow
        }
    }
    # Der AMPR-Ordner gehoert NICHT mehr ins Buendel - er steckt in der
    # Programmdatei. Ihn danebenzulegen hiesse, dieselben 3 MB zweimal
    # auszuliefern, und der danebenliegende wuerde nie benutzt.

    # Diese Ordner MUESSEN neben der EXE liegen und duerfen NICHT in sie
    # hinein: Eingebettet landen sie beim Start im Nur-Lese-Temp-Ordner
    # (_MEIPASS) - dort koennte niemand etwas hineinlegen, und genau dafuer
    # sind sie da. Mitgegeben wird nur die jeweilige Anleitung; die Dateien
    # selbst (eigene Bibliotheken) bringt der Anwender. "Streaming" (das
    # ProsperoLight-Abbild) ist seit dem 25.09.2026 nicht mehr dabei - die
    # Funktion ist aus dem Programm genommen.
    #
    # Dass sie leer neben der EXE stehen, ist der Sinn: So sieht man auf
    # einen Blick, wohin die Dateien gehoeren.
    foreach ($_ordner in @("libs")) {
        $_ziel = Join-Path $buendel $_ordner
        $_quelle = Join-Path $PSScriptRoot "$_ordner\README.md"
        if (Test-Path $_quelle) {
            New-Item -ItemType Directory -Path $_ziel -Force | Out-Null
            Copy-Item $_quelle $_ziel -Force
            Write-Host "           $_ordner\README.md (Ordner neben der EXE)" -ForegroundColor Gray
        } else {
            Write-Host "           FEHLT: $_ordner\README.md" -ForegroundColor Yellow
        }
    }

    # -Recurse, sonst faellt der Ordnerinhalt aus der Summe.
    $gesamt = (Get-ChildItem $buendel -Recurse -File | Measure-Object -Property Length -Sum).Sum
    Write-Host ("           zusammen {0:N1} MB" -f ($gesamt / 1MB)) -ForegroundColor Gray
}

Write-Host ""
Write-Host "  Hinweis: Die EXE benoetigt Administratorrechte (UAC-Prompt beim Start)." -ForegroundColor Gray
Write-Host "  Hinweis: Antivirenprogramme koennen die EXE faelschlicherweise blockieren." -ForegroundColor Gray
Write-Host "           In diesem Fall: Ausnahme in Antivirus hinzufuegen." -ForegroundColor Gray

Write-Host ""
