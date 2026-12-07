<#
.SYNOPSIS
    Build, sign, install, and activate the Monostack watch face on a Wear OS watch.
.EXAMPLE
    .\deploy.ps1
    .\deploy.ps1 192.168.1.50:5555
    .\deploy.ps1 -BuildOnly
#>
[CmdletBinding()]
param(
    [Parameter(Position = 0)]
    [string]$Target,

    [switch]$BuildOnly,

    [switch]$NoActivate,

    [switch]$Clean
)

$ErrorActionPreference = "Stop"
Set-StrictMode -Version Latest

function Invoke-Tool {
    param(
        [Parameter(Mandatory = $true)][string]$Exe,
        [Parameter(Mandatory = $true)][string[]]$Arguments
    )
    & $Exe @Arguments
    if ($LASTEXITCODE -ne 0) {
        throw "Command failed with exit code ${LASTEXITCODE}: $Exe $($Arguments -join ' ')"
    }
}

function Get-SdkRoot {
    foreach ($candidate in @($env:ANDROID_HOME, $env:ANDROID_SDK_ROOT, "$env:LOCALAPPDATA\Android\Sdk")) {
        if ($candidate -and (Test-Path $candidate)) {
            return $candidate
        }
    }
    throw "Android SDK not found. Set ANDROID_HOME or install the SDK under $env:LOCALAPPDATA\Android\Sdk."
}

function Get-LatestBuildTools {
    param([string]$Sdk)
    $btRoot = Join-Path $Sdk "build-tools"
    if (-not (Test-Path $btRoot)) {
        throw "Android build-tools directory not found: $btRoot"
    }
    $best = Get-ChildItem -Path $btRoot -Directory |
        Where-Object { $_.Name -match '^(\d+)\.(\d+)\.(\d+)' -and [int]$Matches[1] -ge 34 } |
        Sort-Object { [version]($_.Name -replace '-.*$', '') } |
        Select-Object -Last 1
    if (-not $best) {
        throw "No Android SDK build-tools >= 34 found in $btRoot"
    }
    return $best.FullName
}

function Get-LatestPlatformJar {
    param([string]$Sdk)
    $platRoot = Join-Path $Sdk "platforms"
    if (-not (Test-Path $platRoot)) {
        throw "Android platforms directory not found: $platRoot"
    }
    $best = Get-ChildItem -Path $platRoot -Directory |
        Where-Object { $_.Name -match '^android-(\d+)$' -and [int]$Matches[1] -ge 34 -and (Test-Path (Join-Path $_.FullName "android.jar")) } |
        Sort-Object { [int]($_.Name -replace '^android-', '') } |
        Select-Object -Last 1
    if (-not $best) {
        throw "No Android SDK platform >= 34 found in $platRoot"
    }
    return (Join-Path $best.FullName "android.jar")
}

function Get-AdbPath {
    param([string]$Sdk)
    $cmd = Get-Command adb -ErrorAction SilentlyContinue
    if ($cmd) {
        return $cmd.Source
    }
    $sdkAdb = Join-Path $Sdk "platform-tools\adb.exe"
    if (Test-Path $sdkAdb) {
        return $sdkAdb
    }
    throw "adb.exe not found in PATH or $sdkAdb"
}

function Get-ReadyDevices {
    param([string]$Adb)
    $lines = & $Adb devices
    if ($LASTEXITCODE -ne 0) {
        throw "adb devices failed with exit code $LASTEXITCODE"
    }
    $devices = @()
    foreach ($line in $lines) {
        if ($line -match '^(\S+)\s+device$') {
            $devices += $Matches[1]
        }
    }
    return ,$devices
}

function Ensure-DebugKeystore {
    $keystore = Join-Path $HOME ".android\debug.keystore"
    if (-not (Test-Path $keystore)) {
        $dir = Split-Path -Parent $keystore
        if (-not (Test-Path $dir)) {
            New-Item -ItemType Directory -Force -Path $dir | Out-Null
        }
        $keytool = Get-Command keytool -ErrorAction SilentlyContinue
        if (-not $keytool) {
            throw "Debug keystore not found at $keystore and keytool is not in PATH."
        }
        Write-Host "Creating debug keystore at $keystore..."
        Invoke-Tool $keytool.Source @(
            "-genkeypair", "-v",
            "-keystore", $keystore,
            "-storepass", "android",
            "-alias", "androiddebugkey",
            "-keypass", "android",
            "-keyalg", "RSA",
            "-keysize", "2048",
            "-validity", "10000",
            "-dname", "CN=Android Debug,O=Android,C=US"
        )
    }
    return $keystore
}

Push-Location $PSScriptRoot
try {
    $sdk = Get-SdkRoot
    $bt = Get-LatestBuildTools $sdk
    $jar = Get-LatestPlatformJar $sdk
    $aapt2 = Join-Path $bt "aapt2.exe"
    $zipalign = Join-Path $bt "zipalign.exe"
    $apksigner = Join-Path $bt "apksigner.bat"
    $keystore = Ensure-DebugKeystore

    $uv = Get-Command uv -ErrorAction SilentlyContinue
    if (-not $uv) {
        throw "uv not found in PATH."
    }

    Write-Host "Generating watchface.xml..."
    Invoke-Tool $uv.Source @("run", "-q", "python", "-I", "extras/gen_face.py", "res/raw/watchface.xml")

    if (Test-Path "build") {
        Remove-Item -Recurse -Force "build"
    }
    New-Item -ItemType Directory -Force -Path "build" | Out-Null

    Write-Host "Compiling and signing APK..."
    Invoke-Tool $aapt2 @("compile", "--dir", "res", "-o", "build\res.zip")
    Invoke-Tool $aapt2 @(
        "link", "-I", $jar, "--manifest", "AndroidManifest.xml",
        "--min-sdk-version", "34", "--target-sdk-version", "34",
        "--version-code", "1", "--version-name", "1.0",
        "-o", "build\unsigned.apk", "build\res.zip"
    )
    Invoke-Tool $zipalign @("-f", "-p", "4", "build\unsigned.apk", "build\aligned.apk")
    Invoke-Tool $apksigner @(
        "sign", "--ks", $keystore, "--ks-pass", "pass:android",
        "--out", "build\monostack-watchface.apk", "build\aligned.apk"
    )
    Write-Host "Built build\monostack-watchface.apk"

    if ($BuildOnly) {
        exit 0
    }

    $adb = Get-AdbPath $sdk
    $devices = Get-ReadyDevices $adb

    if ($Target) {
        if (($Target -match ':') -and ($devices -notcontains $Target)) {
            Write-Host "Connecting to $Target..."
            Invoke-Tool $adb @("connect", $Target)
            $devices = Get-ReadyDevices $adb
            if ($devices -notcontains $Target) {
                throw "Target '$Target' is not ready in 'adb devices' (check Wireless Debugging pairing/authorization on the watch)."
            }
        }
        $serial = $Target
    }
    else {
        if ($devices.Count -eq 0) {
            Write-Error "No ready ADB devices found. Enable Wireless Debugging on your watch and run '.\deploy.ps1 192.168.1.50:5555' (or connect via USB)."
            exit 1
        }
        if ($devices.Count -gt 1) {
            Write-Error ("Multiple ADB devices connected ({0}). Pass -Target <serial>." -f ($devices -join ", "))
            exit 1
        }
        $serial = $devices[0]
    }

    if ($Clean) {
        Write-Host "Uninstalling existing package on $serial..."
        $prevEAP = $ErrorActionPreference
        $ErrorActionPreference = "Continue"
        & $adb -s $serial uninstall us.lastra.monostack.watchface 2>&1 | Out-Null
        $ErrorActionPreference = $prevEAP
    }

    Write-Host "Installing to $serial..."
    Invoke-Tool $adb @("-s", $serial, "install", "-r", "build\monostack-watchface.apk")

    $prevEAP = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    foreach ($perm in @(
        "android.permission.BODY_SENSORS",
        "android.permission.ACTIVITY_RECOGNITION",
        "android.permission.health.READ_HEART_RATE"
    )) {
        & $adb -s $serial shell pm grant us.lastra.monostack.watchface $perm 2>&1 | Out-Null
    }
    $ErrorActionPreference = $prevEAP

    if (-not $NoActivate) {
        Write-Host "Activating watch face on $serial..."
        & $adb -s $serial shell am broadcast -a com.google.android.wearable.app.DEBUG_SURFACE --es operation set-watchface --es watchFaceId us.lastra.monostack.watchface
        if ($LASTEXITCODE -ne 0) {
            Write-Warning "Could not activate watch face via DEBUG_SURFACE broadcast (exit code $LASTEXITCODE); select 'Monostack' in the watch face picker."
        }
    }
}
finally {
    Pop-Location
}
