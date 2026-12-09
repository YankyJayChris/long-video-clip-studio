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


def write_library_transcript(work, sentences):
    words = []
    t = 0.0
    for sentence in sentences:
        for w in sentence.split():
            e = t + 0.34
            words.append({"w": w, "s": round(t, 3), "e": round(e, 3), "i": len(words)})
            t = e + 0.10
        t += 0.25
    json.dump({"source": os.path.join(work, "cut.mp4"), "language": "en",
               "duration": round(t, 2), "words": words},
              open(os.path.join(work, "transcript.json"), "w", encoding="utf-8"), indent=1)
    return words


def make_media(work, duration=30.0, frequency=440, name="cut.mp4"):
    ffmpeg = shutil.which("ffmpeg")
    if not ffmpeg:
        return False
    os.makedirs(work, exist_ok=True)
    r = run([ffmpeg, "-v", "error", "-y", "-f", "lavfi",
             "-i", f"testsrc=size=640x360:rate=30:duration={duration}",
             "-f", "lavfi", "-i", f"sine=frequency={frequency}:duration={duration}",
             "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p",
             "-c:a", "aac", "-shortest", os.path.join(work, name)])
    return r.returncode == 0


def main():
    # Static checks
    for name in ("SKILL.md", "README.md", "skill.json", "install.py",
                 "scripts/setup_project.py", "scripts/extract_insights.py",
                 "scripts/detect_stutters.py", "scripts/verify_visuals.py",
                 "scripts/index_sources.py", "scripts/run_library_pipeline.py"):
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

    # Footage-first regression guards: these were the exact failures that made
    # renders look black, stretched and text-only.
    render_src = open(os.path.join(HERE, "render.py"), encoding="utf-8").read()
    check("render cover-fit preserves aspect", "force_original_aspect_ratio=increase" in render_src)
    story_src = open(os.path.join(HERE, "universal_story.py"), encoding="utf-8").read()
    opaque_fill = "c.fillStyle='#09090a'; c.fillRect(0,0,1280,720)"
    check("creator beats do not repaint full frame", opaque_fill not in story_src and "uShade(c,0.05,0.52)" in story_src)
    check("creator overlays require approved statements",
          "var BURSTS = __BURSTS__" in story_src and
          "if(!q)return;" in story_src and
          "range(0, len(words), 4)" not in story_src and
          'b.get("statement")' in story_src)
    qa_src = open(os.path.join(HERE, "verify_visuals.py"), encoding="utf-8").read()
    check("QA flags black-heavy frames", "black-heavy frame" in qa_src)
    plan_src = open(os.path.join(HERE, "plan_topics.py"), encoding="utf-8").read()
    check("planner caps graphic beats", "6.5" in plan_src and "int((e - s) / 35) + 2" in plan_src)
    cut_src = open(os.path.join(HERE, "cut.py"), encoding="utf-8").read()
    check("cut detects baked-in black bars", "def detect_bars" in cut_src and "letterbox.json" in cut_src)
    prep_src = open(os.path.join(HERE, "prepare_clips.py"), encoding="utf-8").read()
    check("prepare aligns beats to spoken anchors",
          "find_words(words, anchor, cursor)" in prep_src and
          "MAX_BEAT = 6.5" in prep_src and "def beat_overlaps" in prep_src)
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
        r = run([sys.executable, "-c",
                 "import sys; sys.path.insert(0, " + repr(HERE) + "); "
                 "from common import probe; from cut import detect_bars; "
                 "print(detect_bars(" + repr(os.path.join(work, "cut.mp4")) + ", "
                 "probe(" + repr(os.path.join(work, "cut.mp4")) + ")))"])
        check("bar detection avoids false positives", r.returncode == 0 and r.stdout.strip() == "None", r.stdout + r.stderr)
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
            if aspect == "16:9":
                est = json.load(open(os.path.join(project, "edit.json"), encoding="utf-8"))
                est["style"] = "creator-motion-graphics"
                est["layout"] = "overlay"
                json.dump(est, open(os.path.join(project, "edit.json"), "w", encoding="utf-8"), indent=2)
                r = run(py("universal_story.py", project))
                story_text = open(os.path.join(project, "story.js"), encoding="utf-8").read()
                opaque_fill = "c.fillStyle='#09090a'; c.fillRect(0,0,1280,720)"
                check("creator story is footage overlay",
                      r.returncode == 0 and "uShade(c,0.05,0.52)" in story_text and opaque_fill not in story_text
                      and "drawCreatorVoice" in story_text and "var BURSTS = [" in story_text,
                      r.stdout + r.stderr)
                if shutil.which("node"):
                    r = run(["node", "--check", os.path.join(project, "story.js")])
                    check("creator story.js syntax", r.returncode == 0, r.stderr)
            r = run(py("render.py", project, "--check"))
            ok = r.returncode == 0 and expected in r.stdout
            check("render check " + aspect, ok, r.stdout + r.stderr)
            r = run(py("verify_visuals.py", project))
            check("visual QA " + aspect, r.returncode == 0 and os.path.exists(os.path.join(project, "visual_qa.json")), r.stdout)

        lib = os.path.join(tmp, "library")
        registry = []
        variants = [
            ["Discipline beats motivation and builds daily habits for success",
             "First you learn a skill then you create value and keep going",
             "Never stop because failure is only a lesson on the path"],
            ["Success begins with one small daily habit and a clear plan",
             "Money follows value so improve your skill every single day",
             "Believe in the work and ignore fear when motivation disappears"],
            ["Discipline is a promise you keep when inspiration is gone",
             "Failure teaches the lesson that success later remembers",
             "Start today build value repeat the habit and grow"],
        ]
        for i, sentences in enumerate(variants, 1):
            sid = f"src_{i:03d}"
            sw = os.path.join(lib, "sources", sid)
            check("library source media " + sid, make_media(sw, 12.0, 300 + i * 100))
            write_library_transcript(sw, sentences)
            shutil.copy2(os.path.join(sw, "transcript.json"), os.path.join(sw, "transcript_edited.json"))
            json.dump({"source": os.path.join(sw, "cut.mp4"), "fps": 30, "language": "en",
                       "aspect": "16:9", "style": "warm-canvas"},
                      open(os.path.join(sw, "edit.json"), "w", encoding="utf-8"))
            r = run(py("extract_insights.py", sw))
            check("library insights " + sid, r.returncode == 0, r.stdout + r.stderr)
            registry.append({"id": sid, "file": os.path.join(sw, "cut.mp4"), "work": sw,
                             "label": sid + ".mp4", "enabled": True})
        json.dump({"sources": registry}, open(os.path.join(lib, "sources.json"), "w", encoding="utf-8"), indent=2)
        json.dump({"aspect": "16:9", "language": "en", "fps": 30},
                  open(os.path.join(lib, "edit.json"), "w", encoding="utf-8"))
        r = run(py("index_sources.py", lib, "--theme", "motivation discipline success",
                   "--window", "6", "--step", "4"))
        check("library index", r.returncode == 0 and os.path.exists(os.path.join(lib, "content_index.json")), r.stdout + r.stderr)
        idx = json.load(open(os.path.join(lib, "content_index.json"), encoding="utf-8"))
        check("library index windows", len(idx.get("windows", [])) >= 3, len(idx.get("windows", [])))
        r = run(py("plan_topics.py", lib, "--library", "--count", "1", "--min-duration", "5",
                   "--max-duration", "12", "--max-sources", "3", "--theme",
                   "motivation discipline success"))
        check("library plan", r.returncode == 0, r.stdout + r.stderr)
        plan = json.load(open(os.path.join(lib, "clip_plan.json"), encoding="utf-8"))
        check("library plan mode", plan.get("mode") == "library" and bool(plan.get("clips")), plan.get("mode"))
        check("library multi-segment", len(plan["clips"][0].get("segments", [])) >= 2,
              len(plan["clips"][0].get("segments", [])))
        check("library multi-source", len(set(s["source_id"] for s in plan["clips"][0]["segments"])) >= 2,
              [s["source_id"] for s in plan["clips"][0]["segments"]])
        r = run(py("make_plan_html.py", lib))
        html_text = open(os.path.join(lib, "clip_plan.html"), encoding="utf-8").read()
        check("library approval page", r.returncode == 0 and "Source segments" in html_text and "__SOURCES__" not in html_text, r.stderr)
        js_path = os.path.join(tmp, "library_plan.js")
        open(js_path, "w", encoding="utf-8").write(html_text.split("<script>", 1)[1].split("</script>", 1)[0])
        if shutil.which("node"):
            r = run(["node", "--check", js_path])
            check("library plan js syntax", r.returncode == 0, r.stderr)
        approved = os.path.join(lib, "clip_plan_approved.json")
        json.dump({"clips": [plan["clips"][0]]}, open(approved, "w", encoding="utf-8"), indent=2)
        series = os.path.join(lib, "output", "library_clips")
        r = run(py("prepare_clips.py", lib, "--plan", approved, "--out-dir", series))
        check("library prepare", r.returncode == 0, r.stdout + r.stderr)
        manifest = json.load(open(os.path.join(series, "series_manifest.json"), encoding="utf-8"))
        check("library manifest mode", manifest.get("mode") == "library" and bool(manifest.get("clips")), manifest.get("mode"))
        if manifest.get("clips"):
            lproject = manifest["clips"][0]["project"]
            check("library assembled cut", os.path.exists(os.path.join(lproject, "cut.mp4")))
            lclip = json.load(open(os.path.join(lproject, "clip.json"), encoding="utf-8"))
            check("library sources used", len(lclip.get("sources_used", [])) >= 2, lclip.get("sources_used"))
            r = run(py("universal_story.py", lproject))
            check("library universal_story", r.returncode == 0, r.stdout + r.stderr)
            r = run(py("render.py", lproject, "--check"))
            check("library render check", r.returncode == 0, r.stdout + r.stderr)
            r = run(py("verify_visuals.py", lproject))
            check("library visual QA", r.returncode == 0 and os.path.exists(os.path.join(lproject, "visual_qa.json")), r.stdout)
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
