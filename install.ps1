#requires -Version 5.1
<#
.SYNOPSIS
    Installer dependensi PyTube untuk Windows.

.DESCRIPTION
    Memeriksa dan memasang Python 3.9+, pip, yt-dlp, dan FFmpeg.
    Bila winget tidak tersedia, FFmpeg portable diunduh ke folder bin\.

.EXAMPLE
    powershell -ExecutionPolicy Bypass -File .\install.ps1
#>

[CmdletBinding()]
param()

$ErrorActionPreference = "Stop"
$ProgressPreference = "SilentlyContinue"

$Root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $Root

function Write-Step {
    param([string]$Message)
    Write-Host ""
    Write-Host "==> $Message" -ForegroundColor Cyan
}

function Write-Ok {
    param([string]$Message)
    Write-Host "  [OK] $Message" -ForegroundColor Green
}

function Write-Warn {
    param([string]$Message)
    Write-Host "  [!] $Message" -ForegroundColor Yellow
}

function Write-Fail {
    param([string]$Message)
    Write-Host "  [X] $Message" -ForegroundColor Red
}

function Test-CommandExists {
    param([string]$Name)
    return [bool](Get-Command $Name -ErrorAction SilentlyContinue)
}

function Test-PythonExe {
    param([string]$Exe)
    if (-not $Exe) { return $null }
    try {
        $out = & $Exe -c "import sys; print(sys.executable)" 2>$null
        if ($LASTEXITCODE -eq 0 -and $out) {
            return $out.Trim()
        }
    } catch {
        return $null
    }
    return $null
}

function Find-Python {
    $cmd = Get-Command python -ErrorAction SilentlyContinue
    if ($cmd) {
        $found = Test-PythonExe $cmd.Source
        if ($found) { return $found }
    }

    $patterns = @(
        (Join-Path $env:LOCALAPPDATA "Programs\Python\Python3*\python.exe"),
        "C:\Python3*\python.exe",
        (Join-Path $env:ProgramFiles "Python3*\python.exe")
    )
    foreach ($pattern in $patterns) {
        $candidates = Get-ChildItem -Path $pattern -ErrorAction SilentlyContinue |
            Sort-Object FullName -Descending
        foreach ($candidate in $candidates) {
            $found = Test-PythonExe $candidate.FullName
            if ($found) { return $found }
        }
    }

    if (Test-CommandExists py) {
        $out = & py -3 -c "import sys; print(sys.executable)" 2>$null
        if ($LASTEXITCODE -eq 0 -and $out) {
            return $out.Trim()
        }
    }
    return $null
}

function Find-Ffmpeg {
    $cmd = Get-Command ffmpeg -ErrorAction SilentlyContinue
    if ($cmd) { return $cmd.Source }

    $local = Join-Path $Root "bin\ffmpeg.exe"
    if (Test-Path $local) { return $local }

    $pkgRoot = Join-Path $env:LOCALAPPDATA "Microsoft\WinGet\Packages"
    $packages = Get-ChildItem -Path $pkgRoot -Directory -Filter "Gyan.FFmpeg*" -ErrorAction SilentlyContinue
    foreach ($package in $packages) {
        $exe = Get-ChildItem -Path $package.FullName -Recurse -Filter "ffmpeg.exe" -ErrorAction SilentlyContinue |
            Select-Object -First 1
        if ($exe) { return $exe.FullName }
    }
    return $null
}

function Install-WingetPackage {
    param([string]$Id)
    if (-not (Test-CommandExists winget)) { return $false }
    Write-Host "  Memasang $Id via winget..."
    winget install --id $Id -e --source winget `
        --accept-package-agreements --accept-source-agreements --disable-interactivity
    return ($LASTEXITCODE -eq 0)
}

Write-Host ""
Write-Host "PyTube Installer - Windows" -ForegroundColor White
Write-Host "Folder proyek: $Root"

# --------------------------------------------------------------------------
# Python
# --------------------------------------------------------------------------
Write-Step "Memeriksa Python"
$python = Find-Python

if (-not $python) {
    Write-Warn "Python tidak ditemukan."
    if (Install-WingetPackage "Python.Python.3.13") {
        $python = Find-Python
    }
}

if (-not $python) {
    Write-Fail "Python belum terpasang."
    Write-Host "  Pasang Python 3.9+ dari https://www.python.org/downloads/"
    Write-Host "  Centang 'Add python.exe to PATH', lalu jalankan ulang skrip ini."
    exit 1
}

$versionText = (& $python -c "import sys; print('%d.%d.%d' % sys.version_info[:3])").Trim()
$version = [version]$versionText
Write-Ok "Python $versionText ($python)"

if ($version -lt [version]"3.9") {
    Write-Warn "Python $versionText terlalu lama (butuh 3.9+)."
    if (Install-WingetPackage "Python.Python.3.13") {
        $python = Find-Python
        $versionText = (& $python -c "import sys; print('%d.%d.%d' % sys.version_info[:3])").Trim()
        $version = [version]$versionText
        Write-Ok "Python $versionText ($python)"
    }
    if ($version -lt [version]"3.9") {
        Write-Fail "Silakan pasang Python 3.9+ secara manual lalu buka terminal baru."
        exit 1
    }
}

# --------------------------------------------------------------------------
# pip
# --------------------------------------------------------------------------
Write-Step "Memeriksa pip"
& $python -m pip --version | Out-Null
if ($LASTEXITCODE -ne 0) {
    Write-Warn "pip tidak ditemukan, mencoba ensurepip..."
    & $python -m ensurepip --upgrade
}

& $python -m pip install --upgrade --disable-pip-version-check pip
if ($LASTEXITCODE -ne 0) {
    Write-Fail "Gagal memperbarui pip."
    exit 1
}
Write-Ok "pip siap."

# --------------------------------------------------------------------------
# yt-dlp
# --------------------------------------------------------------------------
Write-Step "Memasang / memperbarui yt-dlp"
$requirements = Join-Path $Root "requirements.txt"
& $python -m pip install --upgrade --disable-pip-version-check -r $requirements
if ($LASTEXITCODE -ne 0) {
    Write-Fail "Gagal memasang yt-dlp."
    exit 1
}
$ytdlpVersion = (& $python -c "import yt_dlp; print(yt_dlp.version.__version__)").Trim()
Write-Ok "yt-dlp $ytdlpVersion"

# --------------------------------------------------------------------------
# FFmpeg
# --------------------------------------------------------------------------
Write-Step "Memeriksa FFmpeg"
$ffmpeg = Find-Ffmpeg

if ($ffmpeg) {
    Write-Ok "FFmpeg sudah terpasang."
} else {
    Write-Warn "FFmpeg tidak ditemukan."
    if (Install-WingetPackage "Gyan.FFmpeg") {
        $ffmpeg = Find-Ffmpeg
    }

    if (-not $ffmpeg) {
        Write-Warn "Mengunduh FFmpeg portable ke folder bin\ ..."
        [Net.ServicePointManager]::SecurityProtocol = [Net.SecurityProtocolType]::Tls12
        $zipPath = Join-Path $env:TEMP "pytube-ffmpeg.zip"
        $extractPath = Join-Path $env:TEMP "pytube-ffmpeg"
        $url = "https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip"

        Invoke-WebRequest -Uri $url -OutFile $zipPath -UseBasicParsing
        if (Test-Path $extractPath) {
            Remove-Item -Recurse -Force $extractPath
        }
        Expand-Archive -Path $zipPath -DestinationPath $extractPath -Force

        $binary = Get-ChildItem -Path $extractPath -Recurse -Filter "ffmpeg.exe" |
            Select-Object -First 1
        if (-not $binary) {
            Write-Fail "Arsip FFmpeg tidak valid."
            exit 1
        }

        $target = Join-Path $Root "bin"
        New-Item -ItemType Directory -Force -Path $target | Out-Null
        Copy-Item -Path (Join-Path $binary.DirectoryName "*") -Destination $target -Recurse -Force
        $ffmpeg = Join-Path $target "ffmpeg.exe"

        Remove-Item -Force $zipPath -ErrorAction SilentlyContinue
        Remove-Item -Recurse -Force $extractPath -ErrorAction SilentlyContinue
    }
}

if (-not $ffmpeg -or -not (Test-Path $ffmpeg)) {
    Write-Fail "FFmpeg gagal disiapkan."
    Write-Host "  Pasang manual: winget install Gyan.FFmpeg"
    exit 1
}
$ffmpegVersion = (& $ffmpeg -version 2>$null | Select-Object -First 1)
Write-Ok $ffmpegVersion

# --------------------------------------------------------------------------
# Tkinter
# --------------------------------------------------------------------------
Write-Step "Memeriksa Tkinter (GUI)"
& $python -c "import tkinter" 2>$null
if ($LASTEXITCODE -eq 0) {
    Write-Ok "Tkinter tersedia."
} else {
    Write-Warn "Tkinter tidak tersedia. GUI tidak bisa dijalankan, CLI tetap berfungsi."
    Write-Host "  Pasang ulang Python dari python.org dengan komponen Tcl/Tk."
}

# --------------------------------------------------------------------------
# Ringkasan
# --------------------------------------------------------------------------
Write-Host ""
Write-Host "Selesai! PyTube siap digunakan." -ForegroundColor Green
Write-Host "  GUI  : pythonw pytube_gui.py   (atau klik pytube_gui.bat)"
Write-Host "  CLI  : python pytube.py `"URL`""
Write-Host "  MP3  : python pytube.py `"URL`" --audio"
Write-Host "  FFmpeg: $ffmpeg"

if (-not (Test-CommandExists python)) {
    Write-Warn "Buka terminal baru agar perintah 'python' tersedia di PATH."
}

exit 0
