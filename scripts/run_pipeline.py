"""End-to-end orchestrator for long-video-clip-studio.

The script always stops before rendering until an approved plan is supplied,
so the agent/user can review clip_plan.html first.

Examples:
  python run_pipeline.py "long talk.mp4" --count 5 --min-duration 180 --max-duration 300
  python run_pipeline.py "long talk.mp4" --approved "long talk_studio/clip_plan_approved.json" --render --fps 60
"""
import argparse
import json
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from common import die  # noqa: E402


def detect_logo(work):
    """Auto-detect logo file in project folder or parent directory."""
    logo_patterns = ["logo.png", "logo.jpg", "logo.jpeg", "logo.svg", "logo.webp", 
                     "logo.gif", "Logo.png", "Logo.jpg", "LOGO.png"]
    
    # Check in work directory first
    for pattern in logo_patterns:
        path = os.path.join(work, pattern)
        if os.path.exists(path):
            return path
    
    # Check in parent directory (the main project folder)
    parent = os.path.dirname(work)
    for pattern in logo_patterns:
        path = os.path.join(parent, pattern)
        if os.path.exists(path):
            # Copy to work/assets for easy access
            assets_dir = os.path.join(work, "assets")
            os.makedirs(assets_dir, exist_ok=True)
            dest = os.path.join(assets_dir, "logo" + os.path.splitext(pattern)[1])
            shutil.copy2(path, dest)
            return dest
    
    return None


def call(cmd):
    print("+ " + " ".join(('"%s"' % c if " " in c else c) for c in cmd), flush=True)
    if subprocess.run(cmd).returncode != 0:
        die("pipeline step failed: " + os.path.basename(cmd[1] if len(cmd) > 1 else cmd[0]))


def py(script, *args):
    return [sys.executable, os.path.join(HERE, script)] + [str(x) for x in args]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("video")
    ap.add_argument("--work", help="project folder (default: next to the video)")
    ap.add_argument("--count", type=int, default=5)
    ap.add_argument("--min-duration", type=int, default=180)
    ap.add_argument("--max-duration", type=int, default=300)
    ap.add_argument("--keywords", default="")
    ap.add_argument("--topics", help="JSON file: [{name, keywords:[...]}]")
    ap.add_argument("--style", default="auto")
    ap.add_argument("--lang", default="en")
    ap.add_argument("--model", default="small.en")
    ap.add_argument("--no-silence", action="store_true")
    ap.add_argument("--auto-stutter", action="store_true",
                    help="detect and remove repeated words and false starts")
    ap.add_argument("--pause", type=float, default=0.3)
    ap.add_argument("--height", type=int, default=1080, help="master/render output height [1080]")
    ap.add_argument("--approved", help="approved clip plan JSON")
    ap.add_argument("--render", action="store_true")
    ap.add_argument("--fps", type=int, default=60)
    ap.add_argument("--crf", type=int, default=18)
    ap.add_argument("--preset", default="veryfast")
    ap.add_argument("--workers", type=int, default=0)
    ap.add_argument("--stills", help="render only contact sheets ('auto' or times) and exit")
    ap.add_argument("--aspect", default="16:9", choices=["16:9", "9:16"], help="output aspect ratio")
    ap.add_argument("--layout", default="auto", help="auto, pip, overlay, split, video-left, graphic-right, video-right or full")
    ap.add_argument("--pip", default="auto", choices=["auto", "on", "off"], help="PiP on graphic beats")
    ap.add_argument("--intro-outro", action="store_true", help="add channel ID intro and end-card graphics")
    ap.add_argument("--brand", default="", help="brand/channel name for intro, end card and ticker")
    ap.add_argument("--no-subject", action="store_true", help="skip speaker-position detection")
    ap.add_argument("--subject-interval", type=float, default=1.0)
    ap.add_argument("--skip-materials", action="store_true")
    ap.add_argument("--materials-interval", type=float, default=20.0)
    ap.add_argument("--skip-qa", action="store_true", help="skip automatic visual QA on prepared clips")
    ap.add_argument("--replan", action="store_true")
    ap.add_argument("--retranscribe", action="store_true")
    ap.add_argument("--recut", action="store_true")
    ap.add_argument("--audio-only", action="store_true", help="treat input as audio-only, generate graphics without video")
    ap.add_argument("--background-music", help="path to background music file to overlay")
    ap.add_argument("--music-volume", type=float, default=0.15, help="background music volume (0.0-1.0, default 0.15)")
    a = ap.parse_args()
    video = os.path.abspath(a.video)
    if not os.path.exists(video):
        die("video not found: " + video)
    work = os.path.abspath(a.work or os.path.join(os.path.dirname(video),
                            os.path.splitext(os.path.basename(video))[0] + "_studio"))
    os.makedirs(work, exist_ok=True)
    
    # Detect audio-only files automatically
    audio_exts = ('.mp3', '.wav', '.m4a', '.aac', '.ogg', '.flac', '.wma')
    is_audio_only = a.audio_only or video.lower().endswith(audio_exts)
    
    # Auto-detect logo in project folder
    logo_path = detect_logo(work)
    if logo_path:
        print(f"Detected logo: {logo_path}")
    
    # Save project settings including music and logo
    project_settings = {
        "audio_only": is_audio_only,
        "background_music": os.path.abspath(a.background_music) if a.background_music else None,
        "music_volume": a.music_volume,
        "logo_path": logo_path
    }
    import json
    with open(os.path.join(work, "project_settings.json"), "w") as f:
        json.dump(project_settings, f, indent=2)

    # Handle audio-only mode: create a silent video first
    if is_audio_only:
        print(f"Audio-only mode detected for: {os.path.basename(video)}")
        silent_video = os.path.join(work, "silent_video.mp4")
        if not os.path.exists(silent_video):
            aspect_w = 1920 if a.aspect == "16:9" else 1080
            aspect_h = 1080 if a.aspect == "16:9" else 1920
            call(py("audio_to_video.py", video, "--work", work, 
                   "--width", aspect_w, "--height", aspect_h))
        video = silent_video  # Use the generated video for the rest of the pipeline
    
    transcript = os.path.join(work, "transcript.json")
    if not os.path.exists(transcript) or a.retranscribe:
        call(py("transcribe_portable.py", video, "--work", work, "--model", a.model, "--lang", a.lang))
    else:
        print("using existing transcript: " + transcript)

    if a.auto_stutter:
        call(py("detect_stutters.py", work))

    cut = os.path.join(work, "cut.mp4")
    if not os.path.exists(cut) or a.recut:
        cmd = py("cut.py", work, "--pause", a.pause, "--height", a.height)
        if a.no_silence:
            cmd.append("--no-silence")
        if a.auto_stutter:
            cmd.append("--auto-stutter")
        if is_audio_only:
            cmd.append("--audio-only")
        call(cmd)
    else:
        print("using cleaned master: " + cut)

    # Skip subject detection for audio-only since there's no speaker to detect
    subject = os.path.join(work, "subject.json")
    if not os.path.exists(subject) and not a.no_subject and not is_audio_only:
        call(py("detect_subject.py", work, "--interval", a.subject_interval))
    else:
        print("using existing subject detection or skipping: " + subject)

    materials = os.path.join(work, "materials", "materials.json")
    if not os.path.exists(materials) and not a.skip_materials:
        cmd = py("extract_materials.py", work, "--interval", a.materials_interval)
        if a.keywords:
            cmd += ["--keywords", a.keywords]
        call(cmd)
    else:
        print("using existing materials or skipping: " + materials)

    insights = os.path.join(work, "insights.json")
    if not os.path.exists(insights) or a.replan:
        call(py("extract_insights.py", work))
    else:
        print("using existing insights: " + insights)

    plan_path = os.path.join(work, "clip_plan.json")
    if not os.path.exists(plan_path) or a.replan:
        cmd = py("plan_topics.py", work, "--count", a.count, "--min-duration", a.min_duration,
                 "--max-duration", a.max_duration, "--style", a.style)
        if a.keywords:
            cmd += ["--keywords", a.keywords]
        if a.topics:
            cmd += ["--topics", a.topics]
        cmd += ["--aspect", a.aspect, "--layout", a.layout, "--pip", a.pip, "--brand", a.brand]
        if a.intro_outro:
            cmd.append("--intro-outro")
        call(cmd)
    html = os.path.join(work, "clip_plan.html")
    call(py("make_plan_html.py", work, "--out", html))
    print("\nPLAN_READY=" + html, flush=True)

    approved = a.approved or os.path.join(work, "clip_plan_approved.json")
    if not os.path.exists(approved):
        print(json.dumps({"status": "awaiting_approval", "review_html": html,
                          "next": "Review/edit the plan, download clip_plan_approved.json, then rerun with --approved PATH [--render]"},
                         indent=2))
        return

    stored = os.path.join(work, "clip_plan_approved.json")
    if os.path.abspath(approved) != os.path.abspath(stored):
        shutil.copy2(approved, stored)
    series = os.path.join(os.path.dirname(work), os.path.basename(work) + "_clips")
    call(py("prepare_clips.py", work, "--plan", stored, "--out-dir", series))
    if not a.skip_qa:
        projects = [os.path.join(series, c["slug"]) for c in
                    json.load(open(os.path.join(series, "series_manifest.json"), encoding="utf-8")).get("clips", [])]
        for project in projects:
            if os.path.isdir(project):
                call(py("verify_visuals.py", project))
    if not (a.render or a.stills):
        print(json.dumps({"status": "clips_prepared", "series": series,
                          "next": "Run render_clips.py SERIES or rerun with --render"}, indent=2))
        return
    cmd = py("render_clips.py", series, "--fps", a.fps, "--crf", a.crf, "--preset", a.preset)
    if a.workers:
        cmd += ["--workers", a.workers]
    if a.stills:
        cmd += ["--stills", a.stills]
    subprocess.run(cmd, check=True)


if __name__ == "__main__":
    main()
