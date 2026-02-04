import os
import sys
import subprocess
import argparse
import shutil
from pathlib import Path

def check_ffmpeg():
    """Check if ffmpeg and ffprobe are available."""
    ffmpeg_path = shutil.which("ffmpeg")
    ffprobe_path = shutil.which("ffprobe")
    
    if not ffmpeg_path or not ffprobe_path:
        print("Error: FFmpeg is not installed or not in the PATH.")
        print("To install in Anaconda, run: conda install -c conda-forge ffmpeg")
        sys.exit(1)
    return ffmpeg_path, ffprobe_path

def probe_file(file_path):
    """Probe the input file using ffprobe."""
    print(f"\n[1/4] Probing source file: {file_path}")
    try:
        subprocess.run(["ffprobe", "-hide_banner", str(file_path)], check=True)
    except subprocess.CalledProcessError:
        print("Warning: ffprobe encountered an error reading the file info.")

def check_integrity(file_path, log_file):
    """Check file integrity by decoding to null."""
    print(f"\n[2/4] Checking source integrity (this may take a while)...")
    with open(log_file, "w") as f_err:
        result = subprocess.run(
            ["ffmpeg", "-v", "error", "-i", str(file_path), "-f", "null", "-"],
            stderr=f_err
        )
    
    if result.returncode != 0:
        print(f"Warning: Integrity check reported errors! Check {log_file} for details.")
    else:
        # Check if log file is empty
        if os.path.getsize(log_file) == 0:
            print("Source file appears healthy.")
        else:
            print(f"Warning: Integrity check reported issues. Check {log_file} for details.")

def convert_file(input_path, output_path):
    """Convert the file to MP4."""
    print(f"\n[3/4] Converting to MP4: {output_path}")
    
    cmd = [
        "ffmpeg",
        "-i", str(input_path),
        "-c:v", "libx264",
        "-preset", "medium",
        "-crf", "22",
        "-c:a", "aac",
        "-b:a", "128k",
        "-movflags", "+faststart",
        "-y",  # Overwrite output
        str(output_path)
    ]
    
    try:
        subprocess.run(cmd, check=True)
        print("Conversion completed.")
    except subprocess.CalledProcessError:
        print("Error: Conversion failed.")
        sys.exit(1)

def verify_output(output_path):
    """Verify the converted output file."""
    print(f"\n[4/4] Verifying output file...")
    verify_log = str(output_path) + ".verify.log"
    
    with open(verify_log, "w") as f_err:
        result = subprocess.run(
            ["ffmpeg", "-v", "error", "-i", str(output_path), "-f", "null", "-"],
            stderr=f_err
        )
    
    if result.returncode == 0:
        if os.path.getsize(verify_log) == 0:
            print("Verification Successful: Output file is valid.")
        else:
            print(f"Warning: Verification found issues. See {verify_log}")
    else:
        print("Error: Verification process failed.")

def main():
    parser = argparse.ArgumentParser(description="Convert VCD .DAT files to MP4 using FFmpeg.")
    parser.add_argument("input_file", help="Path to the input .DAT file")
    args = parser.parse_args()
    
    input_path = Path(args.input_file).resolve()
    if not input_path.exists():
        print(f"Error: File not found: {input_path}")
        sys.exit(1)
        
    output_path = input_path.with_suffix(".mp4")
    log_file = input_path.with_suffix(".log")
    
    print("=== DAT to MP4 Converter (Python) ===")
    print(f"Input: {input_path}")
    print(f"Output: {output_path}")
    
    check_ffmpeg()
    probe_file(input_path)
    check_integrity(input_path, log_file)
    convert_file(input_path, output_path)
    verify_output(output_path)
    print("\nDone!")

if __name__ == "__main__":
    main()
