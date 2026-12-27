<#
.SYNOPSIS
    Converts VCD .DAT files to MP4 using FFmpeg and performs integrity checks.

.DESCRIPTION
    This script automates the process of:
    1. Checking if FFmpeg is installed.
    2. Probing the source file.
    3. Checking source file integrity.
    4. Converting .DAT to .MP4 (H.264/AAC).
    5. Verifying the output file.

.PARAMETER InputFile
    The path to the source .DAT file.

.EXAMPLE
    .\convert.ps1 -InputFile "AVSEQ01.DAT"
#>

param (
    [Parameter(Mandatory=$true)]
    [string]$InputFile
)

$ErrorActionPreference = "Stop"
$InputFile = (Resolve-Path -LiteralPath $InputFile).ProviderPath
$OutputFile = [System.IO.Path]::ChangeExtension($InputFile, ".mp4")
$LogFile = [System.IO.Path]::ChangeExtension($InputFile, ".log")

Write-Host "=== DAT to MP4 Converter ===" -ForegroundColor Cyan
Write-Host "Input: $InputFile"
Write-Host "Output: $OutputFile"

if ($InputFile -in @($OutputFile, $LogFile)) {
    throw "Input must be distinct from the output and log files."
}

# 1. Check FFmpeg
if (-not (Get-Command "ffmpeg" -ErrorAction SilentlyContinue) -or -not (Get-Command "ffprobe" -ErrorAction SilentlyContinue)) {
    Write-Error "Both ffmpeg and ffprobe are required in the system PATH."
    Write-Host "Please download FFmpeg from https://ffmpeg.org/download.html and add it to your PATH." -ForegroundColor Yellow
    exit 1
}

# 2. Probe Source
Write-Host "`n[1/4] Probing source file..." -ForegroundColor Green
ffprobe -hide_banner -i $InputFile

# 3. Source Integrity Check
Write-Host "`n[2/4] Checking source integrity (this may take a while)..." -ForegroundColor Green
$checkProcess = Start-Process -FilePath "ffmpeg" -ArgumentList "-v error -i `"$InputFile`" -f null -" -NoNewWindow -Wait -PassThru -RedirectStandardError $LogFile

if ($checkProcess.ExitCode -ne 0) {
    Write-Warning "Source file integrity check reported errors! Check $LogFile for details."
    # We continue anyway as FFmpeg is good at handling damaged streams
} else {
    Write-Host "Source file appears healthy." -ForegroundColor Green
}

# 4. Stage in the destination directory, preserving any prior output on errors.
$candidate = "$OutputFile.$([Guid]::NewGuid().ToString('N')).mp4"
$verifyLog = "$OutputFile.verify.log"
try {
    Write-Host "`n[3/4] Converting to MP4..." -ForegroundColor Green
    ffmpeg -nostdin -i $InputFile -c:v libx264 -preset medium -crf 22 -c:a aac -b:a 128k -movflags +faststart -n $candidate
    if ($LASTEXITCODE -ne 0 -or -not (Test-Path -LiteralPath $candidate -PathType Leaf)) {
        throw "Conversion failed."
    }

    # 5. Verify the new encode before publishing it.
    Write-Host "`n[4/4] Verifying output file..." -ForegroundColor Green
    $verifyProcess = Start-Process -FilePath "ffmpeg" -ArgumentList "-nostdin -v error -i `"$candidate`" -f null -" -NoNewWindow -Wait -PassThru -RedirectStandardError $verifyLog
    if ($verifyProcess.ExitCode -ne 0 -or (Get-Item -LiteralPath $verifyLog).Length -ne 0) {
        throw "Verification failed. See $verifyLog"
    }
    if ([IO.File]::Exists($OutputFile)) {
        [IO.File]::Replace($candidate, $OutputFile, [NullString]::Value)
    } else {
        [IO.File]::Move($candidate, $OutputFile)
    }
} finally {
    if (Test-Path -LiteralPath $candidate -PathType Leaf) {
        Remove-Item -LiteralPath $candidate
    }
}

Write-Host "`nDone!" -ForegroundColor Cyan
