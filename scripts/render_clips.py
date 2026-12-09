"""Render every prepared clip with the same universal story and export manifests.

Usage:
  python render_clips.py SERIES_DIR [--stills auto] [--fps 60] [--crf 18] \
      [--preset veryfast] [--workers 2] [--dry-run]
"""
import argparse
import json
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from common import die, probe  # noqa: E402


def call(cmd):
    print("+ " + " ".join(('"%s"' % c if " " in c else c) for c in cmd), flush=True)
    return subprocess.run(cmd).returncode == 0


def py(script, *args):
    return [sys.executable, os.path.join(HERE, script)] + list(args)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("series_dir")
    ap.add_argument("--stills", help="'auto' or comma-separated times; writes contact sheets without rendering")
    ap.add_argument("--fps", type=int, default=0, help="also export final_<fps>fps.mp4 (0 disables)")
    ap.add_argument("--crf", type=int, default=18)
    ap.add_argument("--preset", default="veryfast")
    ap.add_argument("--workers", type=int, default=0)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()
    series = os.path.abspath(a.series_dir)
    manifest_path = os.path.join(series, "series_manifest.json")
    if not os.path.exists(manifest_path):
        die("series_manifest.json not found. Run prepare_clips.py first.")
    manifest = json.load(open(manifest_path, encoding="utf-8"))
    projects = [os.path.join(series, c["slug"]) for c in manifest.get("clips", [])]
    projects = [p for p in projects if os.path.isdir(p)]
    if a.dry_run:
        print(json.dumps({"projects": projects}, indent=2))
        return
    results, errors = [], []
    for project in projects:
        slug = os.path.basename(project)
        print(f"\n=== {slug} ===", flush=True)
        story = os.path.join(project, "story.js")
        if not call(py("universal_story.py", project)):
            errors.append(slug + ": story generation failed")
            continue
        if not call(py("render.py", project, "--check")):
            errors.append(slug + ": story check failed")
            continue
        if a.stills:
            if not call(py("render.py", project, "--stills", a.stills)):
                errors.append(slug + ": stills failed")
            continue
        cmd = py("render.py", project, "--crf", str(a.crf), "--preset", a.preset)
        if a.workers:
            cmd += ["--workers", str(a.workers)]
        if not call(cmd):
            errors.append(slug + ": render failed")
            continue
        final = os.path.join(project, "final.mp4")
        out = final
        info = probe(final)
        if a.fps and abs(info["fps"] - a.fps) > 0.2:
            out = os.path.join(project, f"final_{a.fps}fps.mp4")
            vf = f"fps={a.fps}"
            ok = call(["ffmpeg", "-v", "error", "-y", "-i", final, "-vf", vf,
                       "-c:v", "libx264", "-preset", "veryfast", "-crf", "18",
                       "-pix_fmt", "yuv420p", "-c:a", "copy", "-movflags", "+faststart", out])
            if not ok:
                errors.append(slug + ": fps conversion failed")
                out = final
        elif a.fps:
            out = os.path.join(project, f"final_{a.fps}fps.mp4")
            shutil.copy2(final, out)
        clip = json.load(open(os.path.join(project, "clip.json"), encoding="utf-8"))
        results.append({"slug": slug, "project": project, "output": out,
                        "title": clip.get("title"), "visibility": clip.get("visibility", "Unlisted"),
                        "duration": round(probe(out)["duration"], 2)})
    manifest["renders"] = results
    manifest["errors"] = errors
    json.dump(manifest, open(manifest_path, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    upload = []
    for r in results:
        slug = r["slug"]
        meta = os.path.join(r["project"], "metadata.txt")
        clip = json.load(open(os.path.join(r["project"], "clip.json"), encoding="utf-8"))
        upload.append({"file": r["output"], "metadata_file": meta, "title": r["title"],
                       "description": clip.get("description", ""), "tags": clip.get("tags", []),
                       "visibility": r["visibility"], "category": "Education", "language": "en",
                       "duration_seconds": r["duration"], "source": clip.get("source"),
                       "mode": clip.get("mode", "single"),
                       "sources_used": clip.get("sources_used", [])})
    up_path = os.path.join(series, "youtube_upload_manifest.json")
    json.dump(upload, open(up_path, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    print(json.dumps({"rendered": len(results), "errors": errors,
                      "series_manifest": manifest_path, "upload_manifest": up_path}, indent=2, ensure_ascii=False))
    if errors:
        sys.exit(2)


if __name__ == "__main__":
    main()
