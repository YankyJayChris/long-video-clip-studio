"""Portable regression suite for long-video-clip-studio.

Creates a tiny synthetic source, runs the universal pipeline stages for both
16:9 and 9:16, and checks the supporting scripts. No network and no real video
needed. Run:

  python selftest.py

Exits non-zero if any check fails.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
SKILL = os.path.dirname(HERE)
FAILS = []
PASSES = []


def check(name, ok, detail=""):
    (PASSES if ok else FAILS).append(name)
    print(("PASS " if ok else "FAIL ") + name + ((" :: " + str(detail)[:200]) if detail and not ok else ""))


def py(script, *args):
    return [sys.executable, os.path.join(HERE, script)] + [str(x) for x in args]


def run(cmd, capture=True):
    return subprocess.run(cmd, capture_output=capture, text=True)


def write_transcript(work, duration=30.0):
    words = []
    sentences = [
        "Money alone is not enough you must learn a skill and build a plan",
        "First you create value then you ask for more money and better opportunities",
        "If you are smart enough to get a job what else would you need?",
        "The difference between 70 percent and 20 percent is where you put your time",
        "We we must stop waiting and start building every single day",
    ]
    t = 0.0
    for sentence in sentences:
        for w in sentence.split():
            e = t + 0.28
            words.append({"w": w, "s": round(t, 3), "e": round(e, 3), "i": len(words)})
            t = e + 0.08
        t += 0.6
    json.dump({"source": os.path.join(work, "cut.mp4"), "language": "en",
               "duration": duration, "words": words},
              open(os.path.join(work, "transcript.json"), "w", encoding="utf-8"), indent=1)
    return words


def make_media(work):
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return False
    r = run([ffmpeg, "-v", "error", "-y", "-f", "lavfi",
             "-i", "testsrc=size=640x360:rate=30:duration=30",
             "-f", "lavfi", "-i", "sine=frequency=440:duration=30",
             "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
             "-c:a", "aac", "-shortest", os.path.join(work, "cut.mp4")])
    return r.returncode == 0


def main():
    # Static checks
    for name in ("SKILL.md", "README.md", "skill.json", "install.py",
                 "scripts/setup_project.py", "scripts/extract_insights.py",
                 "scripts/detect_stutters.py", "scripts/verify_visuals.py"):
        check("file exists: " + name, os.path.exists(os.path.join(SKILL, name)))
    try:
        manifest = json.load(open(os.path.join(SKILL, "skill.json"), encoding="utf-8"))
        check("skill.json valid", True)
        for key, rel in manifest.get("scripts", {}).items():
            check("manifest script: " + key, os.path.exists(os.path.join(SKILL, rel)))
    except Exception as e:
        check("skill.json valid", False, e)
    scripts = [f for f in os.listdir(HERE) if f.endswith(".py")]
    bad = []
    for name in scripts:
        r = run([sys.executable, "-m", "py_compile", os.path.join(HERE, name)])
        if r.returncode:
            bad.append(name + ": " + r.stderr[-200:])
    check("all scripts compile", not bad, "; ".join(bad))
    if shutil.which("node"):
        js = os.path.join(SKILL, "engine", "player.js")
        r = run(["node", "--check", js])
        check("player.js syntax", r.returncode == 0, r.stderr)

    tmp = tempfile.mkdtemp(prefix="lvc-selftest-")
    try:
        work = os.path.join(tmp, "work")
        os.makedirs(work, exist_ok=True)
        words = write_transcript(work)
        check("synthetic transcript", len(words) > 30)
        r = run(py("extract_insights.py", work))
        check("extract_insights", r.returncode == 0 and os.path.exists(os.path.join(work, "insights.json")), r.stdout)
        if os.path.exists(os.path.join(work, "insights.json")):
            d = json.load(open(os.path.join(work, "insights.json"), encoding="utf-8"))
            check("insights found numbers", len(d.get("numbers", [])) > 0)
            check("insights found questions", len(d.get("questions", [])) > 0)
        r = run(py("detect_stutters.py", work))
        check("detect_stutters", r.returncode == 0 and os.path.exists(os.path.join(work, "stutter_cuts.json")), r.stdout)
        if os.path.exists(os.path.join(work, "stutter_cuts.json")):
            d = json.load(open(os.path.join(work, "stutter_cuts.json"), encoding="utf-8"))
            check("stutter detects 'we we'", any("we" in p for p in d.get("preview", [])), d.get("preview"))

        test_project = os.path.join(tmp, "project")
        r = run(py("setup_project.py", "--name", "selftest-project", "--location", tmp))
        check("setup_project", r.returncode == 0 and os.path.exists(os.path.join(test_project, "project.json")) or
              os.path.exists(os.path.join(tmp, "selftest-project", "project.json")), r.stdout)

        has_media = make_media(work)
        check("synthetic media", has_media, "ffmpeg missing" if not has_media else "")
        if not has_media:
            return report()
        json.dump({"source": os.path.join(work, "cut.mp4"), "style": "warm-canvas"},
                  open(os.path.join(work, "edit.json"), "w", encoding="utf-8"))
        shutil.copy2(os.path.join(work, "transcript.json"), os.path.join(work, "transcript_edited.json"))
        for aspect, expected in (("16:9", "1920x1080"), ("9:16", "1080x1920")):
            r = run(py("plan_topics.py", work, "--count", "1", "--min-duration", "5",
                       "--max-duration", "12", "--aspect", aspect))
            check("plan_topics " + aspect, r.returncode == 0, r.stdout + r.stderr)
            plan_path = os.path.join(work, "clip_plan.json")
            if not os.path.exists(plan_path):
                continue
            data = json.load(open(plan_path, encoding="utf-8"))
            clip = data["clips"][0]
            clip["source_in"], clip["source_out"] = 0.0, 10.0
            clip["aspect"] = aspect
            approved = os.path.join(work, "clip_plan_approved.json")
            json.dump({"clips": [clip]}, open(approved, "w", encoding="utf-8"))
            out = os.path.join(tmp, "clips_" + aspect.replace(":", ""))
            r = run(py("prepare_clips.py", work, "--plan", approved, "--out-dir", out))
            check("prepare_clips " + aspect, r.returncode == 0, r.stdout + r.stderr)
            projects = ([os.path.join(out, d) for d in os.listdir(out)
                         if os.path.isdir(os.path.join(out, d))] if os.path.isdir(out) else [])
            if not projects:
                continue
            project = projects[0]
            r = run(py("universal_story.py", project))
            ok = r.returncode == 0 and '"design_space"' in r.stdout
            check("universal_story " + aspect, ok, r.stdout + r.stderr)
            if shutil.which("node"):
                r = run(["node", "--check", os.path.join(project, "story.js")])
                check("story.js syntax " + aspect, r.returncode == 0, r.stderr)
            r = run(py("render.py", project, "--check"))
            ok = r.returncode == 0 and expected in r.stdout
            check("render check " + aspect, ok, r.stdout + r.stderr)
            r = run(py("verify_visuals.py", project))
            check("visual QA " + aspect, r.returncode == 0 and os.path.exists(os.path.join(project, "visual_qa.json")), r.stdout)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
    return report()


def report():
    print("\n" + "=" * 48)
    print(f"passed: {len(PASSES)}  failed: {len(FAILS)}")
    if FAILS:
        print("failures:")
        for f in FAILS:
            print("  - " + f)
        sys.exit(1)
    print("ALL CHECKS PASSED")


if __name__ == "__main__":
    main()
