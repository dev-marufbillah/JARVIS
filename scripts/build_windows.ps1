$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
Set-Location $root

$python = Join-Path $root ".venv\Scripts\python.exe"
if (-not (Test-Path $python)) {
    throw "Create the project environment first: py -3.12 -m venv .venv"
}

& $python -m pip install -r requirements-build.txt
if ($LASTEXITCODE -ne 0) { throw "Could not install desktop build dependencies." }

$modelName = "vosk-model-small-en-us-0.15"
$modelPath = Join-Path $root "models\$modelName"
$modelZip = Join-Path $root "models\$modelName.zip"
$expectedHash = "30F26242C4EB449F948E42CB302DD7A686CB29A3423A8367F99FF41780942498"
if (-not (Test-Path (Join-Path $modelPath "am"))) {
    New-Item -ItemType Directory -Force (Join-Path $root "models") | Out-Null
    & curl.exe -L --fail --retry 2 --output $modelZip "https://alphacephei.com/vosk/models/$modelName.zip"
    if ($LASTEXITCODE -ne 0) { throw "Could not download the official Vosk English model." }
    $actualHash = (Get-FileHash $modelZip -Algorithm SHA256).Hash
    if ($actualHash -ne $expectedHash) { throw "The downloaded Vosk model failed its SHA-256 integrity check." }
    Expand-Archive -LiteralPath $modelZip -DestinationPath (Join-Path $root "models") -Force
}

& $python (Join-Path $root "scripts\create_icon.py")
if ($LASTEXITCODE -ne 0) { throw "Could not generate the application icon." }

$buildArgs = @(
    "-m", "PyInstaller", "--noconfirm", "--clean", "--windowed", "--onedir",
    "--name", "JARVIS", "--icon", "assets\jarvis.ico",
    "--add-data", "config.example.json;.",
    "--add-data", "models\$modelName;models\$modelName",
    "--add-data", "templates;templates",
    "--add-data", "static;static",
    "--add-data", "THIRD_PARTY_NOTICES.md;.",
    "--hidden-import", "jarvis.web_app",
    "--hidden-import", "pystray._win32",
    "--hidden-import", "pyttsx3.drivers.sapi5",
    "--hidden-import", "speech_recognition",
    "--hidden-import", "win32com.client",
    "--hidden-import", "pyaudio",
    "--hidden-import", "keyring.backends.Windows",
    "--collect-all", "keyring",
    "--hidden-import", "edge_tts",
    "--collect-all", "edge_tts",
    "--hidden-import", "jarvis.diagnostics",
    "--collect-all", "vosk",
    "--collect-all", "pygame",
    "main.py"
)
& $python @buildArgs
if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed to build JARVIS." }

$compiler = (Get-Command ISCC.exe -ErrorAction SilentlyContinue).Source
if (-not $compiler) {
    $possible = @(
        (Join-Path $root "build\InnoSetup7.1.1\ISCC.exe"),
        (Join-Path $root "build\InnoSetup7\ISCC.exe"),
        "${env:LOCALAPPDATA}\Programs\Inno Setup 7\ISCC.exe",
        "${env:LOCALAPPDATA}\Programs\Inno Setup 6\ISCC.exe",
        "${env:ProgramFiles}\Inno Setup 7\ISCC.exe",
        "${env:ProgramFiles(x86)}\Inno Setup 7\ISCC.exe",
        "${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe",
        "${env:ProgramFiles}\Inno Setup 6\ISCC.exe"
    )
    $compiler = $possible | Where-Object { Test-Path $_ } | Select-Object -First 1
}
if (-not $compiler) {
    throw "Inno Setup 7 or 6 is required to build the installer. Install it from https://jrsoftware.org/isdl.php, then rerun this script."
}

& $compiler (Join-Path $root "installer\JARVIS.iss")
if ($LASTEXITCODE -ne 0) { throw "Inno Setup failed to build the installer. Repair or reinstall Inno Setup if its compiler reports missing signature files." }
Write-Host "Installer ready at dist\installer\JARVIS-Setup-0.5.1.exe"
