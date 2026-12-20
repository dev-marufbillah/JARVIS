$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$releaseInstaller = Join-Path $root "dist\installer\JARVIS-Setup-0.5.1.exe"
if (-not (Test-Path $releaseInstaller)) {
    throw "Build the installer before running this test: $releaseInstaller"
}

$runKey = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Run"
$existingRunValue = $null
if (Test-Path $runKey) {
    $existingRunValue = (Get-ItemProperty $runKey -Name JARVIS -ErrorAction SilentlyContinue).JARVIS
}
$testRoot = Join-Path $env:TEMP ("JARVIS-Installer-Test-" + [guid]::NewGuid().ToString("N"))
$installDir = Join-Path $testRoot "Install"
$testAppData = Join-Path $testRoot "AppData"
New-Item -ItemType Directory -Path $testRoot | Out-Null
$installerScript = Join-Path $root "installer\JARVIS.iss"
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
if (-not $compiler) { throw "Inno Setup 7 or 6 is required to validate the installer." }
if (-not ("JarvisInstallerTestSignal" -as [type])) {
    Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public static class JarvisInstallerTestSignal {
    [DllImport("kernel32.dll", CharSet = CharSet.Unicode, SetLastError = true)]
    public static extern IntPtr OpenEvent(uint desiredAccess, bool inheritHandle, string name);
    [DllImport("kernel32.dll", SetLastError = true)]
    public static extern bool CloseHandle(IntPtr handle);
}
"@
}
$testAppId = [guid]::NewGuid().ToString().ToUpperInvariant()
$testScript = Join-Path $root ("installer\JARVIS-test-" + [guid]::NewGuid().ToString("N") + ".iss")
$scriptTemplate = Get-Content -LiteralPath $installerScript -Raw
$currentInstaller = Join-Path $testRoot "JARVIS-Setup-0.5.1.exe"
$releaseBuild = Join-Path $root "dist\JARVIS\JARVIS.exe"
$buildHash = (Get-FileHash -LiteralPath $releaseBuild -Algorithm SHA256).Hash
Set-Content -LiteralPath $testScript -Value $scriptTemplate -Encoding UTF8
& $compiler "/DAppIdGuid=$testAppId" "/O$testRoot" $testScript
if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $currentInstaller)) {
    Remove-Item -LiteralPath $testRoot -Recurse -Force
    Remove-Item -LiteralPath $testScript -Force -ErrorAction SilentlyContinue
    throw "Could not compile the isolated 0.5.1 upgrade installer."
}
$testAppData = Join-Path $testRoot "AppData"
$installDir = Join-Path $testRoot "Install"
$testInstaller = $currentInstaller
$desktopShortcut = Join-Path ([Environment]::GetFolderPath("Desktop")) "JARVIS.lnk"
$startMenuShortcut = Join-Path ([Environment]::GetFolderPath("Programs")) "JARVIS.lnk"
$desktopBackup = Join-Path $testRoot "desktop-shortcut.backup"
$startMenuBackup = Join-Path $testRoot "start-menu-shortcut.backup"
$hadDesktopShortcut = Test-Path -LiteralPath $desktopShortcut
$hadStartMenuShortcut = Test-Path -LiteralPath $startMenuShortcut
if ($hadDesktopShortcut) { Copy-Item -LiteralPath $desktopShortcut -Destination $desktopBackup }
if ($hadStartMenuShortcut) { Copy-Item -LiteralPath $startMenuShortcut -Destination $startMenuBackup }
$originalAppData = $env:APPDATA
$env:APPDATA = $testAppData

try {
    $installArguments = "/VERYSILENT /SUPPRESSMSGBOXES /NORESTART /NOCLOSEAPPLICATIONS /DIR=`"$installDir`" /TASKS=desktopicon"
    $installProcess = Start-Process -FilePath $testInstaller -ArgumentList $installArguments -Wait -PassThru
    if ($installProcess.ExitCode -ne 0) { throw "Silent installation failed with exit code $($installProcess.ExitCode)." }

    $applicationPath = Join-Path $installDir "JARVIS.exe"
    $uninstallerPath = Join-Path $installDir "unins000.exe"
    if (-not (Test-Path -LiteralPath $applicationPath)) { throw "Installed executable was not found at $applicationPath." }
    if (-not (Test-Path -LiteralPath $uninstallerPath)) { throw "Registered uninstaller was not found at $uninstallerPath." }
    $uninstallRoot = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall"
    $uninstallKey = Get-ChildItem -LiteralPath $uninstallRoot | Where-Object {
        $entry = Get-ItemProperty -LiteralPath $_.PSPath
        $entry.UninstallString -and
            $entry.UninstallString.IndexOf($uninstallerPath, [StringComparison]::OrdinalIgnoreCase) -ge 0
    } | Select-Object -First 1 -ExpandProperty PSPath
    if (-not $uninstallKey) { throw "Could not locate the isolated JARVIS uninstall entry." }
    if (-not (Test-Path -LiteralPath $desktopShortcut)) { throw "Desktop shortcut was not created." }
    if (-not (Test-Path -LiteralPath $startMenuShortcut)) { throw "Start Menu shortcut was not created." }
    $shell = New-Object -ComObject WScript.Shell
    foreach ($shortcut in @($desktopShortcut, $startMenuShortcut)) {
        $shortcutTarget = $shell.CreateShortcut($shortcut).TargetPath
        $shortcutTargetFull = (Get-Item -LiteralPath $shortcutTarget).FullName
        $applicationPathFull = (Get-Item -LiteralPath $applicationPath).FullName
        if ([System.String]::Compare(
            $shortcutTargetFull,
            $applicationPathFull,
            [System.StringComparison]::OrdinalIgnoreCase
        ) -ne 0) { throw "Shortcut points to an unexpected executable: $shortcutTarget" }
    }

    $seedMemoryDir = Join-Path $testAppData "JARVIS"
    New-Item -ItemType Directory -Path $seedMemoryDir -Force | Out-Null
    $memoryPath = Join-Path $seedMemoryDir "memory.json"
    Set-Content -LiteralPath $memoryPath -Value '{ "preserved": true }' -Encoding UTF8

    foreach ($oldVersion in @("0.3.0", "0.4.0", "0.5.0")) {
        $previousPath = $env:PATH
        try {
            $env:PATH = "$env:SystemRoot\System32;$env:SystemRoot"
            $process = Start-Process -FilePath $applicationPath -ArgumentList @(
                "--desktop", "--background"
            ) -PassThru
        } finally {
            $env:PATH = $previousPath
        }
        $signalHandle = [IntPtr]::Zero
        $readyDeadline = (Get-Date).AddSeconds(30)
        while ($signalHandle -eq [IntPtr]::Zero -and (Get-Date) -lt $readyDeadline) {
            $process.Refresh()
            if ($process.HasExited) { throw "JARVIS exited during startup for the $oldVersion upgrade test (code $($process.ExitCode))." }
            $signalHandle = [JarvisInstallerTestSignal]::OpenEvent(0x0002, $false, "Local\JARVIS.Desktop.v1.Shutdown")
            if ($signalHandle -eq [IntPtr]::Zero) { Start-Sleep -Milliseconds 250 }
        }
        if ($signalHandle -eq [IntPtr]::Zero) { throw "JARVIS did not publish its shutdown signal for the $oldVersion upgrade test." }
        [JarvisInstallerTestSignal]::CloseHandle($signalHandle) | Out-Null

        Set-ItemProperty -LiteralPath $uninstallKey -Name DisplayVersion -Value $oldVersion

        $upgradeProcess = Start-Process -FilePath $currentInstaller -ArgumentList @(
            "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/NOCLOSEAPPLICATIONS",
            "/DIR=`"$installDir`"", "/TASKS=desktopicon",
            "/LOG=`"$(Join-Path $testRoot "upgrade-$oldVersion.log")`""
        ) -Wait -PassThru
        if ($upgradeProcess.ExitCode -ne 0) {
            $upgradeLog = Join-Path $testRoot "upgrade-$oldVersion.log"
            if (Test-Path -LiteralPath $upgradeLog) {
                Copy-Item -LiteralPath $upgradeLog -Destination (Join-Path $root "build\upgrade-failure.log") -Force
            }
            throw "Upgrade from $oldVersion failed with exit code $($upgradeProcess.ExitCode)."
        }
        Start-Sleep -Milliseconds 500
        if (-not $process.HasExited) {
            $process.Refresh()
            if (-not $process.HasExited) { throw "JARVIS remained running after the $oldVersion upgrade." }
        }
        $installedHash = (Get-FileHash -LiteralPath $applicationPath -Algorithm SHA256).Hash
        if ($installedHash -ne $buildHash) { throw "The installed executable does not match the 0.5.1 build after upgrading from $oldVersion." }
        if (-not (Test-Path -LiteralPath $memoryPath)) { throw "User memory was not preserved during upgrade from $oldVersion." }
        Write-Host "Upgrade from $oldVersion passed; the running tray process exited and the installed executable matches 0.5.1."
    }

    $selfCheck = Start-Process -FilePath $applicationPath -ArgumentList "--self-check" -Wait -PassThru
    if ($selfCheck.ExitCode -ne 0) { throw "Installed application self-check failed with exit code $($selfCheck.ExitCode)." }
    $diagnosticsPath = Join-Path $testAppData "JARVIS\diagnostics.json"
    if (-not (Test-Path $diagnosticsPath)) { throw "Installed self-check did not write diagnostics." }
    $diagnostics = Get-Content -LiteralPath $diagnosticsPath -Raw | ConvertFrom-Json
    if (-not $diagnostics.ok) { throw "Installed self-check reported failed dependencies." }

    $testRunValue = $null
    if (Test-Path $runKey) {
        $testRunValue = (Get-ItemProperty $runKey -Name JARVIS -ErrorAction SilentlyContinue).JARVIS
    }
    if ($testRunValue -ne $existingRunValue) {
        throw "The installer changed the existing Windows startup setting."
    }

    $uninstallProcess = Start-Process -FilePath $uninstallerPath -ArgumentList @(
        "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"
    ) -Wait -PassThru
    if ($uninstallProcess.ExitCode -ne 0) { throw "Uninstallation failed with exit code $($uninstallProcess.ExitCode)." }
    if (Test-Path -LiteralPath $installDir) { throw "Uninstall left the application directory behind." }
    if (Test-Path -LiteralPath $desktopShortcut) { throw "Uninstall left the desktop shortcut behind." }
    if (Test-Path -LiteralPath $startMenuShortcut) { throw "Uninstall left the Start Menu shortcut behind." }
    if (-not (Test-Path -LiteralPath $memoryPath)) { throw "Uninstall removed preserved user memory." }
    $afterUninstallRunValue = $null
    if (Test-Path $runKey) {
        $afterUninstallRunValue = (Get-ItemProperty $runKey -Name JARVIS -ErrorAction SilentlyContinue).JARVIS
    }
    if ($afterUninstallRunValue -ne $existingRunValue) {
        throw "The startup registry setting was not preserved during uninstall."
    }

    $reinstallProcess = Start-Process -FilePath $currentInstaller -ArgumentList @(
        "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/NOCLOSEAPPLICATIONS",
        "/DIR=`"$installDir`"", "/TASKS=desktopicon"
    ) -Wait -PassThru
    if ($reinstallProcess.ExitCode -ne 0) { throw "Reinstallation after uninstall failed with exit code $($reinstallProcess.ExitCode)." }
    if (-not (Test-Path -LiteralPath $applicationPath)) { throw "Reinstallation did not restore the executable." }
    $reinstalledHash = (Get-FileHash -LiteralPath $applicationPath -Algorithm SHA256).Hash
    if ($reinstalledHash -ne $buildHash) { throw "Reinstalled executable does not match the 0.5.1 build." }

    Write-Host "Fresh install, 0.3.0/0.4.0/0.5.0 upgrade metadata, running tray shutdown, executable integrity, memory preservation, uninstall, and reinstall all passed."
}
finally {
    $env:APPDATA = $originalAppData
    if (Test-Path -LiteralPath $installDir) {
        Get-Process JARVIS -ErrorAction SilentlyContinue |
            Where-Object { $_.Path -eq (Join-Path $installDir "JARVIS.exe") } |
            ForEach-Object { Stop-Process -Id $_.Id -Force -ErrorAction SilentlyContinue }
        $uninstallerPath = Join-Path $installDir "unins000.exe"
        if (Test-Path -LiteralPath $uninstallerPath) {
            Start-Process -FilePath $uninstallerPath -ArgumentList @(
                "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"
            ) -Wait | Out-Null
        }
    }
    if ($hadDesktopShortcut) {
        Copy-Item -LiteralPath $desktopBackup -Destination $desktopShortcut -Force
    } elseif (Test-Path -LiteralPath $desktopShortcut) {
        Remove-Item -LiteralPath $desktopShortcut -Force
    }
    if ($hadStartMenuShortcut) {
        Copy-Item -LiteralPath $startMenuBackup -Destination $startMenuShortcut -Force
    } elseif (Test-Path -LiteralPath $startMenuShortcut) {
        Remove-Item -LiteralPath $startMenuShortcut -Force
    }
    if (Test-Path -LiteralPath $testRoot) { Remove-Item -LiteralPath $testRoot -Recurse -Force }
    if (Test-Path -LiteralPath $testScript) { Remove-Item -LiteralPath $testScript -Force }
}
