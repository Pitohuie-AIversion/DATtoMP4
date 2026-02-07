import cv2
import os
import torch
import sys
import types
import torchvision.transforms.functional as F

# Monkey patch torchvision to fix basicsr compatibility
try:
    from torchvision.transforms import functional_tensor
except ImportError:
    # Create a mock module
    ft = types.ModuleType("torchvision.transforms.functional_tensor")
    ft.rgb_to_grayscale = F.rgb_to_grayscale
    sys.modules["torchvision.transforms.functional_tensor"] = ft

from realesrgan import RealESRGANer
from basicsr.archs.rrdbnet_arch import RRDBNet
from tqdm import tqdm
from moviepy import VideoFileClip

import argparse

def enhance_video(input_path, output_path, model_path, tile=0, tile_pad=10, pre_pad=0, fp32=False, limit=None, start_frame=0):
    device = torch.device('cuda' if torch.cuda.is_available() else 'cpu')
    print(f"Using device: {device}")
    
    if str(device) == 'cpu':
        print("WARNING: Running on CPU. This will be extremely slow!")

    # Define model
    model = RRDBNet(num_in_ch=3, num_out_ch=3, num_feat=64, num_block=23, num_grow_ch=32, scale=4)
    upsampler = RealESRGANer(
        scale=4,
        model_path=model_path,
        model=model,
        tile=tile,
        tile_pad=tile_pad,
        pre_pad=pre_pad,
        half=not fp32,
        device=device,
    )

    # Open video
    cap = cv2.VideoCapture(input_path)
    if not cap.isOpened():
        print(f"Error: Could not open video {input_path}")
        return

    width = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH))
    height = int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    fps = cap.get(cv2.CAP_PROP_FPS)
    total_frames = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))

    # Calculate actual frames to process
    if start_frame > 0:
        cap.set(cv2.CAP_PROP_POS_FRAMES, start_frame)
        print(f"Skipping first {start_frame} frames")
        
    frames_to_process = total_frames - start_frame
    if limit:
        frames_to_process = min(frames_to_process, limit)
        print(f"Processing limit set to {frames_to_process} frames")

    print(f"Input video: {width}x{height} @ {fps}fps, processing {frames_to_process}/{total_frames} frames")

    # Output video
    # upscale 4x
    out_width = width * 4
    out_height = height * 4
    
    # Create temp video path (without audio)
    temp_output_path = output_path + ".temp.mp4"
    
    fourcc = cv2.VideoWriter_fourcc(*'mp4v')
    out = cv2.VideoWriter(temp_output_path, fourcc, fps, (out_width, out_height))

    frame_count = 0
    try:
        pbar = tqdm(total=frames_to_process, unit='frame')
        while True:
            if limit and frame_count >= limit:
                break
                
            ret, frame = cap.read()
            if not ret:
                break

            try:
                output, _ = upsampler.enhance(frame, outscale=4)
                out.write(output)
            except RuntimeError as e:
                print(f"Error processing frame: {e}")
                print("Try reducing tile size using --tile option (e.g., 400)")
                break
            
            frame_count += 1
            pbar.update(1)
            
    except KeyboardInterrupt:
        print("Interrupted by user")
    finally:
        cap.release()
        out.release()
        pbar.close()

    print("Video processing complete. Adding audio...")

    # Add audio using moviepy
    try:
        video_clip = VideoFileClip(input_path)
        
        # Calculate start time in seconds
        start_time = start_frame / fps
        
        # Calculate end time if limit is set
        end_time = None
        if limit:
            end_time = start_time + (limit / fps)
        else:
            end_time = video_clip.duration
            
        # Cut audio to match video segment
        video_clip = video_clip.subclipped(start_time, end_time)
            
        audio_clip = video_clip.audio
        
        final_clip = VideoFileClip(temp_output_path)
        if audio_clip:
            final_clip.audio = audio_clip
            
        final_clip.write_videofile(output_path, codec='libx264', audio_codec='aac')
        
        # Cleanup temp file
        final_clip.close()
        video_clip.close()
        if os.path.exists(temp_output_path):
            os.remove(temp_output_path)
            
        print(f"Enhanced video saved to {output_path}")
        
    except Exception as e:
        print(f"Error adding audio: {e}")
        print(f"Video without audio saved to {temp_output_path}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Enhance video quality using Real-ESRGAN")
    parser.add_argument("-i", "--input", type=str, default="AVSEQ01.mp4", help="Input video path")
    parser.add_argument("-o", "--output", type=str, default="AVSEQ01_enhanced.mp4", help="Output video path")
    parser.add_argument("-m", "--model", type=str, default="RealESRGAN_x4plus.pth", help="Model path")
    parser.add_argument("--tile", type=int, default=0, help="Tile size, 0 for auto")
    parser.add_argument("--limit", type=int, default=None, help="Limit number of frames (for testing)")
    parser.add_argument("--start", type=int, default=0, help="Start frame index")
    
    args = parser.parse_args()
    
    if not os.path.exists(args.input):
        print(f"Input file {args.input} not found.")
    elif not os.path.exists(args.model):
        print(f"Model file {args.model} not found. Please run download_models.py first.")
    else:
        enhance_video(args.input, args.output, args.model, tile=args.tile, limit=args.limit, start_frame=args.start)
