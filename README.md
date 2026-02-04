# DAT to MP4 Conversion Guide

This guide explains how to convert VCD `.DAT` files (like `AVSEQ01.DAT`) to modern `.mp4` format using FFmpeg.

## Prerequisites

1.  **FFmpeg**: You must have FFmpeg installed and added to your system PATH.
    *   Download: [https://ffmpeg.org/download.html](https://ffmpeg.org/download.html)
    *   Verify installation by opening a terminal and typing `ffmpeg -version`.

## Quick Start

We provide both PowerShell and Python scripts to automate the process.

### Option 1: Python (Anaconda) - Recommended

1.  **Install FFmpeg** in your Conda environment:
    ```bash
    conda install -c conda-forge ffmpeg
    ```
2.  **Run the script**:
    ```bash
    python convert.py "AVSEQ01.DAT"
    ```

### Option 2: PowerShell (Windows Default)

1.  Open PowerShell in this directory.
2.  Run the script:
    ```powershell
    .\convert.ps1 -InputFile "AVSEQ01.DAT"
    ```

## Manual Instructions

If you prefer to run the commands manually, here are the steps:

### 1. Check Source Information
Inspect the file streams (typically MPEG-1 Video + MP2 Audio):
```bash
ffprobe "AVSEQ01.DAT"
```

### 2. Check Source Integrity
Scan the source file for corruption before converting:
```bash
ffmpeg -v error -i "AVSEQ01.DAT" -f null -
```
*   If this prints nothing, the file is healthy.
*   If it prints errors, the file might be damaged (FFmpeg can usually still convert it, but glitches may occur).

### 3. Convert to MP4
This command converts the video to H.264 and audio to AAC for maximum compatibility:
```bash
ffmpeg -i "AVSEQ01.DAT" -c:v libx264 -preset medium -crf 22 -c:a aac -b:a 128k -movflags +faststart "output.mp4"
```
*   `-c:v libx264`: Use the standard H.264 video encoder.
*   `-crf 22`: Constant Rate Factor (Quality). Lower is better quality (18-28 is normal range).
*   `-c:a aac`: Use AAC audio encoder.
*   `-b:a 128k`: Audio bitrate.
*   `-movflags +faststart`: Optimizes the MP4 for web streaming/fast playback start.

### 4. Verify Output
Check the converted file for errors:
```bash
ffmpeg -v error -i "output.mp4" -f null -
```

## Troubleshooting
*   **"ffmpeg is not recognized..."**: Make sure you installed FFmpeg and added `bin` folder to your Environment Variables.
*   **Audio Sync Issues**: If audio is out of sync, try adding `-fflags +genpts` before `-i`.
