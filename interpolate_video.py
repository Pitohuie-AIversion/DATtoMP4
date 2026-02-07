import argparse
import os
import subprocess
import sys
import imageio_ffmpeg

def get_ffmpeg_path():
    return imageio_ffmpeg.get_ffmpeg_exe()

def interpolate_video(input_path, output_path, target_fps=60):
    if not os.path.exists(input_path):
        print(f"Error: Input file {input_path} not found.")
        return

    ffmpeg_exe = get_ffmpeg_path()
    print(f"Using FFmpeg: {ffmpeg_exe}")
    
    # Filter description:
    # minterpolate: Motion Interpolation
    # fps: Target frame rate
    # mi_mode=mci: Motion Compensation Interpolation (high quality)
    # mc_mode=aobmc: Adaptive Overlapped Block Motion Compensation (reduces blocking artifacts)
    # me_mode=bidir: Bidirectional Motion Estimation (smoother)
    # vsbmc=1: Variable Size Block Motion Compensation (better accuracy)
    filter_str = f"minterpolate=fps={target_fps}:mi_mode=mci:mc_mode=aobmc:me_mode=bidir:vsbmc=1"
    
    # Check if GPU acceleration is available (NVENC)
    # Note: minterpolate filter runs on CPU, but encoding can use GPU.
    # We'll use libx264 for compatibility and quality as the bottleneck is the filter, not encoding.
    
    cmd = [
        ffmpeg_exe,
        "-y", # Overwrite output
        "-i", input_path,
        "-vf", filter_str,
        "-c:v", "libx264",
        "-preset", "medium",
        "-crf", "20", # High quality
        "-c:a", "copy", # Copy audio
        output_path
    ]
    
    print(f"Starting interpolation: {input_path} -> {output_path} @ {target_fps}fps")
    print("This process is CPU intensive and may take a while...")
    print(f"Command: {' '.join(cmd)}")
    
    try:
        subprocess.run(cmd, check=True)
        print(f"Successfully created: {output_path}")
    except subprocess.CalledProcessError as e:
        print(f"Error running FFmpeg: {e}")
    except KeyboardInterrupt:
        print("Interrupted by user.")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Interpolate video frame rate using FFmpeg MCI")
    parser.add_argument("input", type=str, help="Input video path")
    parser.add_argument("output", type=str, nargs="?", default=None, help="Output video path")
    parser.add_argument("--fps", type=int, default=60, help="Target FPS (default: 60)")
    
    args = parser.parse_args()
    
    if args.output is None:
        base, ext = os.path.splitext(args.input)
        args.output = f"{base}_{args.fps}fps{ext}"
        
    interpolate_video(args.input, args.output, args.fps)
