# DAT to MP4 Conversion & Enhancement Project

This project provides tools to convert VCD `.DAT` files to modern `.mp4` format, enhance their quality using Real-ESRGAN AI upscaling, and increase frame rate using RIFE.

## Directory Structure

*   **root**: Contains Python and PowerShell scripts.
*   **data/**: Place your input `.DAT` files and intermediate `.mp4` files here.
*   **models/**: Stores AI models (e.g., `RealESRGAN_x4plus.pth`).
*   **lib/**: External libraries (e.g., Practical-RIFE).
*   **output/**: Destination for enhanced video files.
*   **logs/**: Log files from conversion and verification processes.

## Prerequisites

1.  **FFmpeg**: Must be installed and in your system PATH.
2.  **Python Environment**: Recommended to use Anaconda/Miniconda.
    *   Dependencies: `torch`, `torchvision`, `opencv-python`, `moviepy`, `basicsr`, `tqdm`, `sk-video`, `imageio_ffmpeg`
    *   Install: `pip install torch torchvision opencv-python moviepy basicsr tqdm sk-video imageio_ffmpeg`

## Usage Guide

### 1. Setup Models
Download the required Real-ESRGAN model:
```bash
python download_models.py
```
This will download `RealESRGAN_x4plus.pth` to the `models/` directory.

### 2. Convert DAT to MP4
Convert the raw VCD file to a standard MP4 format.

Both scripts encode to a temporary MP4 beside the destination. The new file
must contain a video stream and decode without errors before it replaces the
previous output. Audio is optional. Each check writes a fresh log before
replacing the adjacent `.log` or `.mp4.verify.log` file, so links to earlier
logs cannot truncate the source or an existing MP4. Both scripts reject a
symbolic link at the MP4 destination before writing logs, even if its target
is missing. The Python CLI resolves input links before deriving filenames.
For PowerShell, use regular files for input, output and logs. It refuses
reparse points. Separate hard links remain supported.

**Option A: Python (Recommended)**
```bash
python convert.py "data/AVSEQ01.DAT"
```
*   Input: `data/AVSEQ01.DAT`
*   Output: `data/AVSEQ01.mp4`

**Option B: PowerShell**
```powershell
.\convert.ps1 -InputFile "data/AVSEQ01.DAT"
```

### 3. Enhance Video Quality (Upscale)
Upscale the converted MP4 (4x resolution) using Real-ESRGAN.

```bash
python enhance_video.py
```
*   Default Input: `data/AVSEQ01.mp4`
*   Default Output: `output/AVSEQ01_enhanced.mp4`
*   Default Model: `models/RealESRGAN_x4plus.pth`

**Custom Arguments:**
```bash
python enhance_video.py -i "data/my_video.mp4" -o "output/my_video_enhanced.mp4" --tile 400
```
*   `--tile`: Use tile processing to save memory (e.g., 400 or 200) if you encounter CUDA Out of Memory errors.
*   `--limit`: Limit the number of frames (useful for testing).

### 4. Frame Interpolation (RIFE)
Increase frame rate (e.g., 25fps -> 50fps) using RIFE AI model.

```bash
python interpolate_rife.py -i "output/AVSEQ01_enhanced.mp4" --multi 2
```
*   `-i`: Input video path.
*   `--multi`: Multiplier for frame rate (e.g., 2 for 2x fps).
*   Output will be saved as `output/AVSEQ01_enhanced_2x.mp4` by default.

**Alternative: CPU Interpolation (FFmpeg)**
If you don't have a GPU or RIFE fails, you can use FFmpeg's minterpolate (slow):
```bash
python interpolate_video.py -i "output/AVSEQ01_enhanced.mp4" --fps 60
```

## Manual FFmpeg Commands

If you prefer manual conversion:

```bash
# Convert DAT to MP4
ffmpeg -i "data/AVSEQ01.DAT" -c:v libx264 -preset medium -crf 22 -c:a aac -b:a 128k -movflags +faststart "data/output.mp4"

# Check Integrity
ffmpeg -v error -i "data/AVSEQ01.DAT" -f null -
```
x:\2026\DATtoMP4\DATtoMP4\
├── data/                   # 存放输入文件 (.DAT) 和中间转换文件 (.mp4)
├── models/                 # 存放 AI 模型文件 (RealESRGAN, flownet 等)
├── output/                 # 存放最终增强和插帧后的视频
├── logs/                   # 存放运行日志
├── lib/                    # [新增] 存放第三方库
│   └── Practical-RIFE-main/ # RIFE 插帧库代码
├── convert.py              # 格式转换脚本 (DAT -> MP4)
├── convert.ps1             # 格式转换脚本 (PowerShell版)
├── enhance_video.py        # 视频增强脚本 (Real-ESRGAN, 4x Upscale)
├── interpolate_rife.py     # [新增] AI 插帧脚本 (RIFE, 2x Frame Rate)
├── interpolate_video.py    # [新增] CPU 插帧脚本 (FFmpeg minterpolate)
├── download_models.py      # 模型下载脚本
└── README.md               # 项目说明文档 (已更新插帧部分)
