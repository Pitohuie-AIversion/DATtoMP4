import sys
import subprocess
import argparse
import shutil
import tempfile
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

def _entry(path):
    """Resolve directory aliases without following the final link."""
    path = Path(path)
    return path.parent.resolve() / path.name


def _media_entry(path):
    entry = _entry(path)
    if entry.is_symlink():
        raise ValueError("Refusing symbolic links for media paths; use the actual files.")
    return entry


def _validate_output(input_path, output_path):
    source, output = _media_entry(input_path), _media_entry(output_path)
    if source in (output, output.with_name(output.name + ".verify.log")):
        raise ValueError("Input must be distinct from the output and verification log.")


def _decode_to_log(file_path, log_file, *, require_video=False):
    """Record decoder errors without truncating files linked to an old log."""
    log = Path(log_file)
    if _entry(log) == _media_entry(file_path):
        raise ValueError("The log must be distinct from the media file.")
    cmd = ["ffmpeg", "-nostdin", "-v", "error", "-i", str(file_path)]
    if require_video:
        # A successful audio-only decode is not a valid video conversion.
        cmd.extend(["-map", "0:V:0", "-map", "0:a?"])
    with tempfile.TemporaryDirectory(dir=log.parent) as staging:
        staged_log = Path(staging) / "decode.log"
        with staged_log.open("w") as stream:
            result = subprocess.run([*cmd, "-f", "null", "-"], stderr=stream)
        success = result.returncode == 0 and staged_log.stat().st_size == 0
        staged_log.replace(log)
    return success


def check_integrity(file_path, log_file):
    """Check file integrity by decoding to null."""
    print("\n[2/4] Checking source integrity (this may take a while)...")
    if _decode_to_log(file_path, log_file):
        print("Source file appears healthy.")
    else:
        print(f"Warning: Integrity check reported issues. Check {log_file} for details.")

def convert_file(input_path, output_path):
    """Convert the file to MP4."""
    print(f"\n[3/4] Converting to MP4: {output_path}")
    
    cmd = [
        "ffmpeg",
        "-nostdin",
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

def verify_output(output_path, verify_log=None):
    """Verify the converted output file."""
    print(f"\n[4/4] Verifying output file...")
    if verify_log is None:
        verify_log = str(output_path) + ".verify.log"
    
    if _decode_to_log(output_path, verify_log, require_video=True):
        print("Verification Successful: Output file is valid.")
        return True
    print(f"Error: Verification failed. See {verify_log}")
    return False


def convert_verified(input_path, output_path):
    """Publish only a verified encode, keeping existing output intact on failure."""
    _validate_output(input_path, output_path)
    with tempfile.TemporaryDirectory(dir=output_path.parent) as staging:
        candidate = Path(staging) / output_path.name
        convert_file(input_path, candidate)
        if not verify_output(candidate, str(output_path) + ".verify.log"):
            sys.exit(1)
        candidate.replace(output_path)

def main():
    parser = argparse.ArgumentParser(description="Convert VCD .DAT files to MP4 using FFmpeg.")
    parser.add_argument("input_file", help="Path to the input .DAT file")
    args = parser.parse_args()
    
    input_path = Path(args.input_file).resolve()
    if not input_path.is_file():
        print(f"Error: File not found: {input_path}")
        sys.exit(1)
        
    output_path = input_path.with_suffix(".mp4")
    log_file = input_path.with_suffix(".log")
    if input_path in (output_path, log_file):
        parser.error("Input must be distinct from the output and log files.")
    
    # A previous MP4 could point at a log that is about to be replaced.
    try:
        _validate_output(input_path, output_path)
    except ValueError as exc:
        parser.error(str(exc))

    print("=== DAT to MP4 Converter (Python) ===")
    print(f"Input: {input_path}")
    print(f"Output: {output_path}")
    
    check_ffmpeg()
    probe_file(input_path)
    check_integrity(input_path, log_file)
    convert_verified(input_path, output_path)
    print("\nDone!")

if __name__ == "__main__":
    main()
