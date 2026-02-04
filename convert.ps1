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

$InputFile = Resolve-Path $InputFile
$OutputFile = [System.IO.Path]::ChangeExtension($InputFile, ".mp4")
$LogFile = [System.IO.Path]::ChangeExtension($InputFile, ".log")

Write-Host "=== DAT to MP4 Converter ===" -ForegroundColor Cyan
Write-Host "Input: $InputFile"
Write-Host "Output: $OutputFile"

# 1. Check FFmpeg
if (-not (Get-Command "ffmpeg" -ErrorAction SilentlyContinue)) {
    Write-Error "FFmpeg is not installed or not in the system PATH."
    Write-Host "Please download FFmpeg from https://ffmpeg.org/download.html and add it to your PATH." -ForegroundColor Yellow
    exit 1
}

# 2. Probe Source
Write-Host "`n[1/4] Probing source file..." -ForegroundColor Green
ffprobe -hide_banner -i $InputFile 2>&1 | Out-String | Write-Host

# 3. Source Integrity Check
Write-Host "`n[2/4] Checking source integrity (this may take a while)..." -ForegroundColor Green
$checkProcess = Start-Process -FilePath "ffmpeg" -ArgumentList "-v error -i `"$InputFile`" -f null -" -NoNewWindow -Wait -PassThru -RedirectStandardError $LogFile

if ($checkProcess.ExitCode -ne 0) {
    Write-Warning "Source file integrity check reported errors! Check $LogFile for details."
    # We continue anyway as FFmpeg is good at handling damaged streams
} else {
    Write-Host "Source file appears healthy." -ForegroundColor Green
}

# 4. Conversion
Write-Host "`n[3/4] Converting to MP4..." -ForegroundColor Green
# Using -nostdin to prevent ffmpeg from swallowing console input
$convertArgs = "-i `"$InputFile`" -c:v libx264 -preset medium -crf 22 -c:a aac -b:a 128k -movflags +faststart -y `"$OutputFile`""
Start-Process -FilePath "ffmpeg" -ArgumentList $convertArgs -NoNewWindow -Wait

if (Test-Path $OutputFile) {
    Write-Host "Conversion completed." -ForegroundColor Green
} else {
    Write-Error "Conversion failed. Output file was not created."
    exit 1
}

# 5. Output Verification
Write-Host "`n[4/4] Verifying output file..." -ForegroundColor Green
$verifyLog = "$OutputFile.verify.log"
$verifyProcess = Start-Process -FilePath "ffmpeg" -ArgumentList "-v error -i `"$OutputFile`" -f null -" -NoNewWindow -Wait -PassThru -RedirectStandardError $verifyLog

if ($verifyProcess.ExitCode -eq 0) {
    $errors = Get-Content $verifyLog
    if ($null -eq $errors -or $errors.Count -eq 0) {
        Write-Host "Verification Successful: Output file is valid." -ForegroundColor Cyan
    } else {
        Write-Warning "Verification found issues. See $verifyLog"
    }
} else {
    Write-Error "Verification process failed."
}

Write-Host "`nDone!" -ForegroundColor Cyan
