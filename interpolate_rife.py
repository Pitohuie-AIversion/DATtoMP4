import sys
import os
import torch
import argparse
import shutil
import time
import glob
from tqdm import tqdm
import cv2
from moviepy import VideoFileClip, concatenate_videoclips

# Add Practical-RIFE-main to python path
sys.path.append(os.path.join(os.path.dirname(os.path.abspath(__file__)), 'lib', 'Practical-RIFE-main'))

try:
    from model.RIFE import Model
except ImportError:
    # Try alternate import path for different RIFE versions
    try:
        from train_log.RIFE_HDv3 import Model
    except ImportError:
        print("Error: Could not import RIFE model. Checked model.RIFE and train_log.RIFE_HDv3.")
        print("Please ensure you have the full RIFE code structure.")
        sys.exit(1)

def get_frame_count(path):
    # Try OpenCV first
    cap = cv2.VideoCapture(path)
    count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    cap.release()
    
    if count > 0:
        return count
        
    # If OpenCV fails, try ffmpeg probe (sometimes works for truncated files)
    # But usually truncated mp4 is hard to read frame count without scanning.
    # Let's try to fix it with ffmpeg first if size is significant
    if os.path.getsize(path) > 1024 * 1024: # > 1MB
        print(f"Warning: File {path} seems large but OpenCV cannot read it. Attempting repair...")
        fixed_path = path + ".fixed.mp4"
        # Try to recover using ffmpeg (ignoring errors)
        # ffmpeg -err_detect ignore_err -i input -c copy output
        cmd = f'ffmpeg -y -err_detect ignore_err -i "{path}" -c copy "{fixed_path}"'
        print(f"Running repair: {cmd}")
        os.system(cmd)
        
        if os.path.exists(fixed_path):
            cap = cv2.VideoCapture(fixed_path)
            count = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
            cap.release()
            if count > 0:
                print(f"Repair successful! Recovered {count} frames.")
                # Replace broken file with fixed file
                os.remove(path)
                os.rename(fixed_path, path)
                return count
            else:
                os.remove(fixed_path)
    
    return 0

def interpolate_video_rife(input_path, output_path, model_path, multi=2, scale=1.0, resume=False):
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    print(f"Using device: {device}")
    
    if str(device) == 'cpu':
        print("WARNING: Running RIFE on CPU is very slow. GPU is highly recommended.")

    # Load model
    model = Model()
    model.load_model(model_path, -1)
    model.eval()
    model.device()
    print(f"Loaded RIFE model from {model_path}")

    # Open video
    cap = cv2.VideoCapture(input_path)
    if not cap.isOpened():
        print(f"Error: Could not open video {input_path}")
        return

    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    fps = cap.get(cv2.CAP_PROP_FPS)
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    
    target_fps = fps * multi
    print(f"Input: {width}x{height} @ {fps}fps -> Target: {target_fps}fps")

    temp_output = output_path + ".temp.mp4"
    start_frame_idx = 0
    
    # Resume logic
    if resume and os.path.exists(temp_output):
        # Backup before anything else, just in case
        if os.path.getsize(temp_output) > 1024 * 1024:
             print("Checking existing temp file for resume...")
             
        processed_frames = get_frame_count(temp_output)
        
        if processed_frames > 0:
            # Rename current temp to part
            timestamp = int(time.time())
            part_filename = f"{output_path}.part{timestamp}.mp4"
            os.rename(temp_output, part_filename)
            print(f"Resuming detected. Saved progress to {part_filename} ({processed_frames} frames)")
            
            # Calculate input frames processed
            last_processed_idx = (processed_frames - 1) // multi
            start_frame_idx = int(last_processed_idx)
            
            print(f"Resuming from input frame index: {start_frame_idx}")
        else:
             # If file exists but is 0 frames (and small), it's safe to overwrite.
             # If it's large but unrecoverable, we should back it up rather than delete.
             if os.path.getsize(temp_output) > 1024 * 1024:
                 print("Warning: Existing temp file is large but unreadable/unrecoverable.")
                 backup_name = temp_output + ".corrupt"
                 os.rename(temp_output, backup_name)
                 print(f"Backed up corrupt file to {backup_name}")
                 # Start from 0
             else:
                 print("Found empty or invalid temp file. Starting from scratch.")
            
    # Setup output video
    fourcc = cv2.VideoWriter_fourcc(*'mp4v')
    out = cv2.VideoWriter(temp_output, fourcc, target_fps, (width, height))
    
    # Prepare padding for model
    ph = ((height - 1) // 32 + 1) * 32
    pw = ((width - 1) // 32 + 1) * 32
    padding = (0, pw - width, 0, ph - height)
    
    # Seek to start frame
    cap.set(cv2.CAP_PROP_POS_FRAMES, start_frame_idx)
    
    # Process frames
    pbar = tqdm(total=total_frames, initial=start_frame_idx, unit='frame')
    
    ret, frame = cap.read()
    if not ret:
        return
        
    last_frame = frame
    # Convert to tensor
    I1 = torch.from_numpy(frame.transpose(2,0,1)).to(device, non_blocking=True).unsqueeze(0).float() / 255.
    I1 = torch.nn.functional.pad(I1, padding)
    
    # Write first frame ONLY if we are at the very beginning
    if start_frame_idx == 0:
        out.write(last_frame)
    
    try:
        while True:
            ret, frame = cap.read()
            if not ret:
                break
                
            I0 = I1
            I1 = torch.from_numpy(frame.transpose(2,0,1)).to(device, non_blocking=True).unsqueeze(0).float() / 255.
            I1 = torch.nn.functional.pad(I1, padding)
            
            # Inference
            middle = model.inference(I0, I1, scale=scale)
            
            if multi == 2:
                mid_frame = (middle[0] * 255).byte().cpu().numpy().transpose(1, 2, 0)[:height, :width]
                out.write(mid_frame)
            elif multi >= 4:
                 mid_frame = (middle[0] * 255).byte().cpu().numpy().transpose(1, 2, 0)[:height, :width]
                 out.write(mid_frame)
            
            # Write current frame
            out.write(frame)
            
            pbar.update(1)
            
    except KeyboardInterrupt:
        print("Interrupted")
    finally:
        cap.release()
        out.release()
        pbar.close()
        
    print("Video interpolation complete. Merging parts and adding audio...")
    
    # Check for parts to merge
    parts = sorted(glob.glob(f"{output_path}.part*.mp4"))
    if os.path.exists(temp_output):
        parts.append(temp_output)
        
    if not parts:
        print("No video parts found.")
        return

    try:
        # Merge video parts
        clips = [VideoFileClip(p) for p in parts]
        final_video_clip = concatenate_videoclips(clips)
        
        # Add audio from original
        video_clip_original = VideoFileClip(input_path)
        audio_clip = video_clip_original.audio
        
        if audio_clip:
             # Cut audio to match video duration if needed, or just set it
             final_video_clip.audio = audio_clip
            
        final_video_clip.write_videofile(output_path, codec='libx264', audio_codec='aac')
        
        final_video_clip.close()
        for c in clips:
            c.close()
        video_clip_original.close()
        
        # Cleanup
        for p in parts:
            if os.path.exists(p):
                os.remove(p)
            
        print(f"Final video saved to {output_path}")
        
    except Exception as e:
        print(f"Error merging/processing audio: {e}")
        # If moviepy fails, try ffmpeg for concat
        print("Trying fallback ffmpeg concat...")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("-i", "--input", type=str, required=True)
    parser.add_argument("-o", "--output", type=str, default=None)
    parser.add_argument("--multi", type=int, default=2, help="Interpolation multiplier (2 for 2x fps)")
    parser.add_argument("--resume", action="store_true", help="Resume from previous temp file")
    
    args = parser.parse_args()
    
    if args.output is None:
        base, ext = os.path.splitext(args.input)
        args.output = f"{base}_{args.multi}x{ext}"
    
    # Model path in Practical-RIFE-main/train_log
    rife_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'lib', 'Practical-RIFE-main', 'train_log')
    
    interpolate_video_rife(args.input, args.output, rife_path, multi=args.multi, resume=args.resume)
