"""Generate a silent video from audio for audio-only inputs.

This creates a blank colored video that matches the audio duration,
allowing the graphics engine to work with audio-only content.

Usage:
  python audio_to_video.py AUDIO --work WORK [--color "#1a1a1a"] [--width 1920] [--height 1080]
"""
import argparse
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from common import die, probe  # noqa: E402


def create_silent_video(audio_path, work, color="#1a1a1a", width=1920, height=1080, fps=30):
    """Create a colored video matching the audio duration."""
    # Get audio duration
    try:
        result = subprocess.run(
            ["ffprobe", "-v", "error", "-show_entries", "format=duration", 
             "-of", "default=noprint_wrappers=1:nokey=1", audio_path],
            capture_output=True, text=True, check=True
        )
        duration = float(result.stdout.strip())
    except Exception as e:
        die(f"Could not probe audio: {e}")
    
    output = os.path.join(work, "silent_video.mp4")
    
    # Create a colored video with audio
    cmd = [
        "ffmpeg", "-y", "-v", "error",
        "-f", "lavfi", "-i", f"color=c={color}:s={width}x{height}:d={duration}:r={fps}",
        "-i", audio_path,
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "23",
        "-c:a", "aac", "-b:a", "192k",
        "-shortest", "-movflags", "+faststart",
        output
    ]
    
    try:
        subprocess.run(cmd, check=True, capture_output=True)
        print(f"Created silent video: {output}")
        return output
    except subprocess.CalledProcessError as e:
        die(f"Failed to create video: {e.stderr.decode()}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("audio", help="path to audio file")
    ap.add_argument("--work", required=True, help="project folder")
    ap.add_argument("--color", default="#1a1a1a", help="background color (default: dark gray)")
    ap.add_argument("--width", type=int, default=1920)
    ap.add_argument("--height", type=int, default=1080)
    ap.add_argument("--fps", type=int, default=30)
    a = ap.parse_args()
    
    if not os.path.exists(a.audio):
        die(f"Audio file not found: {a.audio}")
    
    os.makedirs(a.work, exist_ok=True)
    
    video_path = create_silent_video(
        a.audio, a.work, 
        color=a.color, 
        width=a.width, 
        height=a.height,
        fps=a.fps
    )
    
    print(json.dumps({
        "video": video_path,
        "audio": os.path.abspath(a.audio),
        "mode": "audio_only"
    }, indent=2))


if __name__ == "__main__":
    main()
