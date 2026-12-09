"""Create a clean project folder for long-video-clip-studio.

All working files stay in the user's chosen folder (Desktop/Documents by
default). Nothing is written into the installed skill directory.

Usage:
  python setup_project.py --interactive
  python setup_project.py --name "my-video-project" --location ~/Desktop \
      [--video "/path/to/long-video.mp4"] [--audio "/path/to/podcast.mp3"]
  python setup_project.py --name "my-library" --location ~/Desktop \
      --videos "a.mp4" "b.mp4" --sources-dir "/path/to/more videos"
  python setup_project.py --name "my-library" --location ~/Desktop \
      --sources-manifest "/path/to/sources.json"

The created layout is:

  my-video-project/
  ├── source/        original video or audio (copied when a single source is given)
  ├── sources/       per-source workspaces when multiple sources are given
  ├── output/        rendered clips and manifests
  ├── assets/        logo.png, background music, reference images
  ├── references/    style-reference images
  └── project.json   project metadata
"""
import argparse
import glob
import json
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from common import die  # noqa: E402

MEDIA_EXT = (".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v", ".mp3", ".wav",
             ".m4a", ".aac", ".ogg", ".flac", ".wma")


def ask(prompt, default=""):
    try:
        value = input(prompt + (f" [{default}]" if default else "") + ": ").strip()
    except EOFError:
        value = ""
    return value or default


def clean_id(name, idx):
    base = re.sub(r"[^a-z0-9]+", "_", os.path.splitext(os.path.basename(name))[0].lower()).strip("_")
    return (base[:24] or "source") + "_" + f"{idx:03d}"


def collect(paths, folder=None, manifest=None):
    raw = []
    for p in paths or []:
        if not p:
            continue
        q = str(p).strip().strip('"').strip("'")
        if not q or q.lower() == "none":
            continue
        if "," in q and not os.path.exists(q):
            raw.extend([x.strip() for x in q.split(",") if x.strip()])
        else:
            raw.append(q)
    if folder:
        folder = os.path.abspath(os.path.expanduser(folder))
        if not os.path.isdir(folder):
            die("source folder does not exist: " + folder)
        for ext in MEDIA_EXT:
            raw.extend(glob.glob(os.path.join(folder, "*" + ext)))
            raw.extend(glob.glob(os.path.join(folder, "*" + ext.upper())))
    if manifest:
        manifest = os.path.abspath(os.path.expanduser(manifest))
        if not os.path.exists(manifest):
            die("sources manifest not found: " + manifest)
        try:
            data = json.load(open(manifest, encoding="utf-8"))
        except Exception as e:
            die("could not read sources manifest: " + str(e))
        rows = data.get("sources") if isinstance(data, dict) else data
        for row in rows or []:
            raw.append(row.get("file") or row.get("path") or row.get("source") if isinstance(row, dict) else row)
    out, seen = [], set()
    for p in raw:
        if not p:
            continue
        q = os.path.abspath(os.path.expanduser(str(p)))
        if q in seen:
            continue
        if not os.path.exists(q):
            die("source file not found: " + q)
        if not q.lower().endswith(MEDIA_EXT):
            print("skipping unsupported source type: " + q)
            continue
        seen.add(q)
        out.append(q)
    return out


def build(name, location, sources=None):
    location = os.path.abspath(os.path.expanduser(location))
    if not os.path.isdir(location):
        die("location does not exist: " + location)
    root = os.path.join(location, name)
    if os.path.exists(root):
        die("project folder already exists: " + root)
    for sub in ("source", "sources", "output", "assets", "references"):
        os.makedirs(os.path.join(root, sub), exist_ok=True)
    sources = sources or []
    registry = []
    copied_single = None
    for idx, src in enumerate(sources, 1):
        sid = clean_id(src, idx)
        if len(sources) == 1:
            target = os.path.join(root, "source", os.path.basename(src))
            work = root
        else:
            work = os.path.join(root, "sources", sid)
            os.makedirs(work, exist_ok=True)
            target = os.path.join(work, "source" + os.path.splitext(src)[1].lower())
        if os.path.abspath(src) != os.path.abspath(target):
            shutil.copy2(src, target)
        registry.append({"id": sid, "file": target, "work": work,
                         "label": os.path.basename(src), "enabled": True})
        if len(sources) == 1:
            copied_single = target
    meta = {
        "name": name,
        "root": root,
        "source": copied_single,
        "sources": registry,
        "mode": "library" if len(sources) > 1 else "single",
        "folders": {"source": os.path.join(root, "source"),
                    "sources": os.path.join(root, "sources"),
                    "output": os.path.join(root, "output"),
                    "assets": os.path.join(root, "assets"),
                    "references": os.path.join(root, "references")},
        "notes": "Place logo.png and music files in assets/. Reference images go in references/.",
    }
    with open(os.path.join(root, "project.json"), "w", encoding="utf-8") as fh:
        json.dump(meta, fh, indent=2, ensure_ascii=False)
    with open(os.path.join(root, "sources.json"), "w", encoding="utf-8") as fh:
        json.dump({"sources": registry}, fh, indent=2, ensure_ascii=False)
    return meta


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--interactive", action="store_true", help="ask for name, location and source file(s)")
    ap.add_argument("--name", help="project folder name")
    ap.add_argument("--location", default=os.path.expanduser("~/Desktop"), help="parent folder")
    ap.add_argument("--video", help="video file to copy into source/")
    ap.add_argument("--audio", help="audio file to copy into source/")
    ap.add_argument("--videos", nargs="*", help="multiple video or audio files")
    ap.add_argument("--sources-dir", help="folder containing source videos or audio files")
    ap.add_argument("--sources-manifest", help="JSON file listing source paths")
    a = ap.parse_args()

    source_list = collect([a.video, a.audio] + list(a.videos or []), a.sources_dir, a.sources_manifest)
    name, location = a.name, a.location
    if a.interactive:
        name = ask("Project name", name or "my-video-project")
        location = ask("Parent folder", location)
        entry = ask("Source files or folder (comma-separated; leave blank to add later)", "")
        if entry:
            if os.path.isdir(os.path.abspath(os.path.expanduser(entry))):
                source_list = collect([], entry)
            else:
                source_list = collect([entry])
    if not name:
        die("project name is required (--name or --interactive)")
    meta = build(re.sub(r"[^A-Za-z0-9 _-]", "", name).strip().replace(" ", "-") or "my-video-project",
                 location, source_list)
    print(json.dumps({"ok": True, **meta}, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
