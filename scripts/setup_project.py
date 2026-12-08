"""Create a clean project folder for long-video-clip-studio.

All working files stay in the user's chosen folder (Desktop/Documents by
default). Nothing is written into the installed skill directory.

Usage:
  python setup_project.py --interactive
  python setup_project.py --name "my-video-project" --location ~/Desktop \
      [--video "/path/to/long-video.mp4"] [--audio "/path/to/podcast.mp3"]

The created layout is:

  my-video-project/
  ├── source/        original video or audio (copied when --video/--audio is given)
  ├── output/        rendered clips and manifests
  ├── assets/        logo.png, background music, reference images
  ├── references/    style-reference images
  └── project.json   project metadata
"""
import argparse
import json
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from common import die  # noqa: E402


def ask(prompt, default=""):
    try:
        value = input(prompt + (f" [{default}]" if default else "") + ": ").strip()
    except EOFError:
        value = ""
    return value or default


def build(name, location, source=None):
    location = os.path.abspath(os.path.expanduser(location))
    if not os.path.isdir(location):
        die("location does not exist: " + location)
    root = os.path.join(location, name)
    if os.path.exists(root):
        die("project folder already exists: " + root)
    for sub in ("source", "output", "assets", "references"):
        os.makedirs(os.path.join(root, sub), exist_ok=True)
    copied = None
    if source:
        source = os.path.abspath(os.path.expanduser(source))
        if not os.path.exists(source):
            die("source file not found: " + source)
        copied = os.path.join(root, "source", os.path.basename(source))
        shutil.copy2(source, copied)
    meta = {
        "name": name,
        "root": root,
        "source": copied,
        "folders": {"source": os.path.join(root, "source"),
                    "output": os.path.join(root, "output"),
                    "assets": os.path.join(root, "assets"),
                    "references": os.path.join(root, "references")},
        "notes": "Place logo.png and music files in assets/. Reference images go in references/.",
    }
    with open(os.path.join(root, "project.json"), "w", encoding="utf-8") as fh:
        json.dump(meta, fh, indent=2, ensure_ascii=False)
    return meta


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--interactive", action="store_true", help="ask for name, location and source file")
    ap.add_argument("--name", help="project folder name")
    ap.add_argument("--location", default=os.path.expanduser("~/Desktop"), help="parent folder")
    ap.add_argument("--video", help="video file to copy into source/")
    ap.add_argument("--audio", help="audio file to copy into source/")
    a = ap.parse_args()

    name, location, source = a.name, a.location, (a.video or a.audio)
    if a.interactive:
        name = ask("Project name", name or "my-video-project")
        location = ask("Parent folder", location)
        source = ask("Source video or audio (leave blank to add later)", source or "")
    if not name:
        die("project name is required (--name or --interactive)")
    meta = build(re.sub(r"[^A-Za-z0-9 _-]", "", name).strip().replace(" ", "-") or "my-video-project",
                 location, source)
    print(json.dumps({"ok": True, **meta}, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
