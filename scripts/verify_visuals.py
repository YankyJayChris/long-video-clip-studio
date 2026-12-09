"""Automatically flag likely visual problems before a full render.

Checks the approved plan/beats for structural issues (too-short beats, overlaps,
overlong headlines, subtitle/ticker collisions) and analyses rendered stills for
blank frames and content hugging the frame edge.

Usage:
  python verify_visuals.py PROJECT [--stills]

Run `render.py PROJECT --stills auto` first when you want image checks.
Writes PROJECT/visual_qa.json.
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from common import load_state  # noqa: E402

HEADLINE_TYPES = {"ladder", "split", "donut", "graph", "curve", "flow", "sail", "bars",
                  "tabs", "lower_third", "callout", "stat", "quote", "checklist",
                  "timeline", "pyramid", "funnel", "cycle", "matrix", "compare",
                  "map_path", "podcast_split", "wave", "number_card"}


def structural(project):
    flags = []
    state = load_state(project)
    beats_path = os.path.join(project, "beats.json")
    beats = json.load(open(beats_path, encoding="utf-8")).get("beats", []) if os.path.exists(beats_path) else []
    dur = float(state.get("duration") or 0)
    for i, b in enumerate(beats):
        t0, t1 = float(b.get("t0", 0)), float(b.get("t1", 0))
        span = t1 - t0
        if span < 1.5:
            flags.append({"level": "warn", "beat": i, "issue": "beat shorter than 1.5s",
                          "detail": f"{t0:.2f}-{t1:.2f}s"})
        if span > 45:
            flags.append({"level": "info", "beat": i, "issue": "long beat may need more graphics",
                          "detail": f"{span:.1f}s"})
        anchor = str(b.get("anchor") or "")
        if b.get("type") in HEADLINE_TYPES and len(anchor.split()) > 7:
            flags.append({"level": "warn", "beat": i, "issue": "headline uses only first 6 words",
                          "detail": anchor[:70]})
        if t0 < 0 or t1 > dur + 0.6:
            flags.append({"level": "warn", "beat": i, "issue": "beat outside clip duration",
                          "detail": f"{t0:.2f}-{t1:.2f}s of {dur:.1f}s"})
    for i in range(len(beats) - 1):
        a, b = beats[i], beats[i + 1]
        overlap = min(float(a.get("t1", 0)), float(b.get("t1", 0))) - max(float(a.get("t0", 0)), float(b.get("t0", 0)))
        if overlap > 0.6:
            flags.append({"level": "warn", "beat": i, "issue": "overlapping beats",
                          "detail": f"{overlap:.2f}s overlap"})
    sub = state.get("subtitle") or {}
    size = float(sub.get("size") or 68)
    ticker = state.get("ticker") or {}
    if ticker.get("enabled") and str(sub.get("position") or "bottom").startswith("bottom"):
        flags.append({"level": "info", "issue": "ticker and bottom captions may collide",
                      "detail": "captions are clamped above the ticker automatically"})
    if size > 110:
        flags.append({"level": "warn", "issue": "subtitle size may overflow narrow frames",
                      "detail": f"size {int(size)}"})
    return flags, state


def image_checks(project):
    flags = []
    folder = os.path.join(project, "stills")
    if not os.path.isdir(folder):
        return flags
    try:
        from PIL import Image
    except ImportError:
        return flags
    files = sorted(f for f in os.listdir(folder) if f.startswith("still_") and f.endswith(".png"))
    for name in files:
        path = os.path.join(folder, name)
        try:
            im = Image.open(path).convert("L")
        except Exception:
            continue
        w, h = im.size
        small = im.resize((min(240, w), min(240, h)))
        px = list(small.get_flattened_data() if hasattr(small, "get_flattened_data") else small.getdata())
        dark = sum(1 for v in px if v < 18) / max(1, len(px))
        if dark > 0.93:
            flags.append({"level": "warn", "issue": "near-blank frame", "detail": name})
        elif dark > 0.55:
            flags.append({"level": "warn", "issue": "black-heavy frame; footage is barely visible",
                          "detail": f"{name}: {dark * 100:.0f}% near-black pixels"})
        # Bright pixels at the edge are only suspicious when the edge is much
        # brighter than the frame overall. A bright side-panel is intentional.
        edge = 0.02
        band = int(min(w, h) * edge)
        edge_px = []
        for y in range(small.height):
            for x in range(small.width):
                if x < band or x >= small.width - band or y < band or y >= small.height - band:
                    edge_px.append(px[y * small.width + x])
        bright_all = sum(1 for v in px if v > 200) / max(1, len(px))
        bright_edge = sum(1 for v in edge_px if v > 200) / max(1, len(edge_px))
        if bright_edge > 0.2 and bright_edge > bright_all * 1.8 + 0.1:
            flags.append({"level": "info", "issue": "bright content concentrated at frame edge",
                          "detail": f"{name}: edge {bright_edge * 100:.0f}% vs frame {bright_all * 100:.0f}%"})
    return flags


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("project")
    ap.add_argument("--stills", action="store_true", help="also analyse rendered stills")
    a = ap.parse_args()
    project = os.path.abspath(a.project)
    flags, state = structural(project)
    if a.stills:
        flags += image_checks(project)
    warns = sum(1 for f in flags if f["level"] == "warn")
    report = {"project": project, "duration": state.get("duration"),
              "aspect": state.get("aspect"), "flags": flags,
              "warnings": warns, "ok": warns == 0}
    out = os.path.join(project, "visual_qa.json")
    json.dump(report, open(out, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    print(json.dumps({"report": out, "warnings": warns,
                      "needs_review": warns > 0, "flags": flags[:20]}, indent=2, ensure_ascii=False))
    # Warnings are advisory: never block the pipeline on them.
    sys.exit(0)


if __name__ == "__main__":
    main()
