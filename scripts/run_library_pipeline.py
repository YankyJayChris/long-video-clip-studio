"""End-to-end orchestrator for multi-source library mode.

Transcribes every source into its own workspace, indexes timed idea windows
across all sources, proposes cross-source videos, stops for approval, then
assembles and renders the approved videos.

Usage:
  python run_library_pipeline.py --sources-dir "/path/to/videos" --work "/path/to/project" \
      --theme "motivational videos" --count 10 --min-duration 180 --max-duration 300

  python run_library_pipeline.py --work "/path/to/project" \
      --approved "/path/to/project/clip_plan_approved.json" --render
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
from setup_project import clean_id, collect  # noqa: E402

AUDIO_EXT = (".mp3", ".wav", ".m4a", ".aac", ".ogg", ".flac", ".wma")


def call(cmd):
    print("+ " + " ".join(('"%s"' % c if " " in c else c) for c in cmd), flush=True)
    if subprocess.run(cmd).returncode != 0:
        die("pipeline step failed: " + os.path.basename(cmd[1] if len(cmd) > 1 else cmd[0]))


def py(script, *args):
    return [sys.executable, os.path.join(HERE, script)] + [str(x) for x in args]


def detect_logo(root):
    names = ["logo.png", "logo.jpg", "logo.jpeg", "logo.svg", "logo.webp", "logo.gif",
             "Logo.png", "Logo.jpg", "LOGO.png"]
    for folder in (root, os.path.dirname(root)):
        for name in names:
            path = os.path.join(folder, name)
            if os.path.exists(path):
                assets = os.path.join(root, "assets")
                os.makedirs(assets, exist_ok=True)
                dest = os.path.join(assets, "logo" + os.path.splitext(name)[1])
                if os.path.abspath(path) != os.path.abspath(dest):
                    shutil.copy2(path, dest)
                return dest
    return None


def resolve_sources(args, root):
    reg_path = os.path.join(root, "sources.json")
    if os.path.exists(reg_path):
        data = json.load(open(reg_path, encoding="utf-8"))
        rows = data.get("sources", []) if isinstance(data, dict) else data
        return [{"id": r.get("id") or clean_id(r.get("file", "source"), i + 1),
                 "file": os.path.abspath(r["file"]),
                 "work": os.path.abspath(r.get("work") or os.path.join(root, "sources", r.get("id") or f"src_{i+1:03d}")),
                 "label": r.get("label") or os.path.basename(r["file"]),
                 "enabled": r.get("enabled", True)} for i, r in enumerate(rows)]
    files = collect(args.sources or [], args.sources_dir, args.sources_manifest)
    if not files:
        die("no sources given. Use --sources, --sources-dir or --sources-manifest.")
    rows = []
    for i, path in enumerate(files, 1):
        sid = clean_id(path, i)
        work = os.path.join(root, "sources", sid)
        rows.append({"id": sid, "file": path, "work": work,
                     "label": os.path.basename(path), "enabled": True})
    json.dump({"sources": rows}, open(reg_path, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    return rows


def prepare_source(src, args, logo):
    src_file = src["file"]
    work = src["work"]
    os.makedirs(work, exist_ok=True)
    is_audio = str(src_file).lower().endswith(AUDIO_EXT) or args.audio_only
    video = src_file
    if is_audio:
        print(f"audio-only source: {os.path.basename(src_file)}", flush=True)
        video = os.path.join(work, "silent_video.mp4")
        if not os.path.exists(video):
            call(py("audio_to_video.py", src_file, "--work", work, "--width",
                    "1080" if args.aspect == "9:16" else "1920", "--height",
                    "1920" if args.aspect == "9:16" else "1080"))
    json.dump({"audio_only": bool(is_audio),
               "background_music": os.path.abspath(args.background_music) if args.background_music else None,
               "music_volume": args.music_volume, "logo_path": logo},
              open(os.path.join(work, "project_settings.json"), "w", encoding="utf-8"), indent=2)
    transcript = os.path.join(work, "transcript.json")
    if not os.path.exists(transcript) or args.retranscribe:
        call(py("transcribe_portable.py", video, "--work", work, "--model", args.model, "--lang", args.lang))
    else:
        print("using existing transcript: " + transcript)
    if args.auto_stutter:
        call(py("detect_stutters.py", work))
    cut = os.path.join(work, "cut.mp4")
    if not os.path.exists(cut) or args.recut:
        cmd = py("cut.py", work, "--pause", args.pause, "--height", args.height)
        if args.no_silence:
            cmd.append("--no-silence")
        if args.auto_stutter:
            cmd.append("--auto-stutter")
        if is_audio:
            cmd.append("--audio-only")
        call(cmd)
    subject = os.path.join(work, "subject.json")
    if not os.path.exists(subject) and not args.no_subject and not is_audio:
        call(py("detect_subject.py", work, "--interval", args.subject_interval))
    materials = os.path.join(work, "materials", "materials.json")
    if not os.path.exists(materials) and not args.skip_materials:
        cmd = py("extract_materials.py", work, "--interval", args.materials_interval)
        if args.keywords:
            cmd += ["--keywords", args.keywords]
        call(cmd)
    call(py("extract_insights.py", work))
    return {"id": src["id"], "file": src_file, "work": work, "label": src["label"],
            "audio_only": bool(is_audio)}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--sources", nargs="*", help="source video/audio files")
    ap.add_argument("--sources-dir", help="folder containing source videos/audio")
    ap.add_argument("--sources-manifest", help="JSON file listing source paths")
    ap.add_argument("--work", help="library project folder (default: beside first source)")
    ap.add_argument("--name", help="folder name when --work is omitted")
    ap.add_argument("--theme", default="", help="what to extract, e.g. 'motivational videos about discipline'")
    ap.add_argument("--count", type=int, default=10)
    ap.add_argument("--min-duration", type=int, default=180)
    ap.add_argument("--max-duration", type=int, default=300)
    ap.add_argument("--max-sources", type=int, default=3)
    ap.add_argument("--keywords", default="")
    ap.add_argument("--topics", help="JSON file: [{name, keywords:[...]}]")
    ap.add_argument("--style", default="auto")
    ap.add_argument("--lang", default="en")
    ap.add_argument("--model", default="small.en")
    ap.add_argument("--no-silence", action="store_true")
    ap.add_argument("--auto-stutter", action="store_true")
    ap.add_argument("--pause", type=float, default=0.3)
    ap.add_argument("--height", type=int, default=1080)
    ap.add_argument("--aspect", default="16:9", choices=["16:9", "9:16"])
    ap.add_argument("--layout", default="auto")
    ap.add_argument("--pip", default="auto", choices=["auto", "on", "off"])
    ap.add_argument("--intro-outro", action="store_true")
    ap.add_argument("--brand", default="")
    ap.add_argument("--no-subject", action="store_true")
    ap.add_argument("--subject-interval", type=float, default=1.0)
    ap.add_argument("--skip-materials", action="store_true")
    ap.add_argument("--materials-interval", type=float, default=20.0)
    ap.add_argument("--skip-qa", action="store_true")
    ap.add_argument("--window", type=float, default=45.0)
    ap.add_argument("--step", type=float, default=20.0)
    ap.add_argument("--background-music")
    ap.add_argument("--music-volume", type=float, default=0.15)
    ap.add_argument("--audio-only", action="store_true", help="treat all sources as audio-only")
    ap.add_argument("--approved", help="approved clip plan JSON")
    ap.add_argument("--render", action="store_true")
    ap.add_argument("--fps", type=int, default=60)
    ap.add_argument("--crf", type=int, default=18)
    ap.add_argument("--preset", default="veryfast")
    ap.add_argument("--workers", type=int, default=0)
    ap.add_argument("--stills", help="render only contact sheets ('auto' or times)")
    ap.add_argument("--replan", action="store_true")
    ap.add_argument("--retranscribe", action="store_true")
    ap.add_argument("--recut", action="store_true")
    a = ap.parse_args()

    if not a.work:
        first = (a.sources or [None])[0]
        parent = os.path.dirname(os.path.abspath(first)) if first else os.path.expanduser("~/Desktop")
        folder = a.name or "video-library"
        a.work = os.path.join(parent, folder)
    root = os.path.abspath(os.path.expanduser(a.work))
    os.makedirs(root, exist_ok=True)
    for sub in ("assets", "references", "output", "sources"):
        os.makedirs(os.path.join(root, sub), exist_ok=True)
    sources = resolve_sources(a, root)
    logo = detect_logo(root)
    prepared = []
    for src in sources:
        if src.get("enabled", True) is False:
            continue
        prepared.append(prepare_source(src, a, logo))
    json.dump({"sources": prepared}, open(os.path.join(root, "sources.json"), "w", encoding="utf-8"),
              indent=2, ensure_ascii=False)
    json.dump({"audio_only": bool(a.audio_only), "background_music":
               os.path.abspath(a.background_music) if a.background_music else None,
               "music_volume": a.music_volume, "logo_path": logo,
               "theme": a.theme, "aspect": a.aspect},
              open(os.path.join(root, "project_settings.json"), "w", encoding="utf-8"), indent=2)

    idx = os.path.join(root, "content_index.json")
    if not os.path.exists(idx) or a.replan or a.retranscribe or a.recut:
        cmd = py("index_sources.py", root, "--theme", a.theme, "--keywords", a.keywords,
                 "--window", a.window, "--step", a.step)
        if a.topics:
            cmd += ["--topics", a.topics]
        call(cmd)
    plan_path = os.path.join(root, "clip_plan.json")
    if not os.path.exists(plan_path) or a.replan:
        cmd = py("plan_topics.py", root, "--library", "--count", a.count,
                 "--min-duration", a.min_duration, "--max-duration", a.max_duration,
                 "--style", a.style, "--aspect", a.aspect, "--layout", a.layout,
                 "--pip", a.pip, "--brand", a.brand, "--theme", a.theme,
                 "--max-sources", a.max_sources)
        if a.keywords:
            cmd += ["--keywords", a.keywords]
        if a.topics:
            cmd += ["--topics", a.topics]
        if a.intro_outro:
            cmd.append("--intro-outro")
        call(cmd)
    html = os.path.join(root, "clip_plan.html")
    call(py("make_plan_html.py", root, "--out", html))
    print("\nPLAN_READY=" + html, flush=True)

    approved = a.approved or os.path.join(root, "clip_plan_approved.json")
    if not os.path.exists(approved):
        print(json.dumps({"status": "awaiting_approval", "review_html": html,
                          "theme": a.theme, "sources": len(prepared),
                          "next": "Approve in chat or edit the page and rerun with --approved PATH [--render]"},
                         indent=2, ensure_ascii=False))
        return
    stored = os.path.join(root, "clip_plan_approved.json")
    if os.path.abspath(approved) != os.path.abspath(stored):
        shutil.copy2(approved, stored)
    series = os.path.join(root, "output", os.path.basename(root) + "_clips")
    call(py("prepare_clips.py", root, "--plan", stored, "--out-dir", series))
    if not a.skip_qa:
        manifest = json.load(open(os.path.join(series, "series_manifest.json"), encoding="utf-8"))
        for c in manifest.get("clips", []):
            project = c.get("project")
            if project and os.path.isdir(project):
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
    call(cmd)


if __name__ == "__main__":
    main()
