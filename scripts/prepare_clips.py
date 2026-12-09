"""Create one render-ready project folder per approved clip.

Reads the approved clip plan, remaps source times through the optional cleaned
master (cut.mp4 + cut_plan.json), extracts each clip from that master, writes a
local transcript and beat file, and creates metadata/edit state.

Usage:
  python prepare_clips.py WORK [--plan clip_plan_approved.json] [--out-dir SERIES]
"""
import argparse
import json
import os
import re
import shutil
import string
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from common import die, load_state, probe, run, save_state  # noqa: E402
from transcribe import write_txt  # noqa: E402


def norm(s):
    return re.sub(r"\s+", " ", str(s or "").lower().translate(str.maketrans("", "", string.punctuation + "~"))).strip()


def make_remap(work, fps):
    p = os.path.join(work, "cut_plan.json")
    if not os.path.exists(p):
        return lambda t: float(t), False
    plan = json.load(open(p, encoding="utf-8"))
    frames = plan.get("keep_frames") or []
    if not frames:
        return lambda t: float(t), False
    offsets, acc = [], 0
    for a, b in frames:
        offsets.append((int(a), int(b), acc))
        acc += int(b) - int(a)

    def remap(t):
        f = int(round(float(t) * fps))
        for a, b, off in offsets:
            if f < a:
                return off / float(fps)
            if f < b:
                return (off + (f - a)) / float(fps)
        return acc / float(fps)

    return remap, True


def propagate_settings(work, project):
    """Copy project settings (music, logo, volume) into a clip project.

    render.py reads project_settings.json from the clip folder, while
    run_pipeline.py writes it into the work folder. Without this the batch
    renderer silently drops background music.
    """
    src = os.path.join(work, "project_settings.json")
    if not os.path.exists(src):
        return None
    try:
        settings = json.load(open(src, encoding="utf-8"))
    except Exception:
        return None
    # Resolve relative asset paths against the work folder so the clip project
    # can be rendered from any directory.
    for key in ("background_music", "logo_path"):
        value = settings.get(key)
        if value and not os.path.isabs(value):
            settings[key] = os.path.abspath(os.path.join(work, value))
    json.dump(settings, open(os.path.join(project, "project_settings.json"), "w", encoding="utf-8"),
              indent=2, ensure_ascii=False)
    return settings


def clip_subject(work, src_in, src_out):
    """Pick the subject focus detected inside this clip's source range."""
    path = os.path.join(work, "subject.json")
    if not os.path.exists(path):
        return {"x": 0.5, "y": 0.38, "confidence": 0.0, "method": "center"}
    try:
        data = json.load(open(path, encoding="utf-8"))
    except Exception:
        return {"x": 0.5, "y": 0.38, "confidence": 0.0, "method": "center"}
    points = [p for p in data.get("timeline", []) if src_in - 1 <= float(p.get("t", 0)) <= src_out + 1]
    if not points:
        points = data.get("timeline", [])
    if not points:
        focus = data.get("focus") or {}
        return {"x": float(focus.get("x", 0.5)), "y": float(focus.get("y", 0.38)),
                "confidence": float(data.get("confidence", 0.0)), "method": data.get("method", "center")}
    return {"x": round(sum(float(p.get("x", 0.5)) for p in points) / len(points), 4),
            "y": round(sum(float(p.get("y", 0.38)) for p in points) / len(points), 4),
            "confidence": round(sum(float(p.get("confidence", 0.0)) for p in points) / len(points), 3),
            "method": points[0].get("method", "center")}


def read_sources(work, plan):
    """Return {source_id: source info} from a library plan or project registry."""
    data = plan.get("sources")
    if isinstance(data, dict):
        return data
    if isinstance(data, list):
        return {str(s.get("id")): s for s in data if s.get("id")}
    path = os.path.join(work, "sources.json")
    if os.path.exists(path):
        try:
            rows = json.load(open(path, encoding="utf-8")).get("sources", [])
            return {str(s.get("id")): s for s in rows if s.get("id")}
        except Exception:
            return {}
    return {}


def source_master(info):
    work = info.get("work") or ""
    master = os.path.join(work, "cut.mp4") if work else ""
    if master and os.path.exists(master):
        return master
    return info.get("file") or ""


def remap_source_time(work, t, fps):
    if not work:
        return float(t)
    remap, used = make_remap(work, int(fps or 30))
    return remap(t) if used else float(t)


def source_words(work, start, end):
    path = os.path.join(work, "transcript_edited.json") if work else ""
    if not path or not os.path.exists(path):
        path = os.path.join(work, "transcript.json") if work else ""
    if not path or not os.path.exists(path):
        return []
    words = json.load(open(path, encoding="utf-8")).get("words", [])
    return [w for w in words if start <= (float(w["s"]) + float(w["e"])) / 2 < end]


def shifted_words(words, start, offset, source_id):
    out = []
    for w in words:
        s = round(float(w["s"]) - start + offset, 3)
        e = round(max(float(w["e"]) - start + offset, s + 0.03), 3)
        out.append({"i": len(out), "w": w.get("w", ""), "s": s, "e": e,
                    "p": w.get("p", 1), "src": w.get("i"), "source_id": source_id})
    return out


def extract_library_segment(master, dest, start, end, width, height, fps, focus, info):
    vf = (f"fps={fps},scale={width}:{height}:force_original_aspect_ratio=increase,"
          f"crop={width}:{height}:x=(iw-ow)*{focus:.4f}:y=0,setsar=1")
    cmd = ["ffmpeg", "-v", "error", "-y", "-ss", f"{start:.6f}", "-i", master]
    if not info.get("has_audio"):
        cmd += ["-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo"]
    cmd += ["-t", f"{max(0.2, end - start):.6f}", "-vf", vf, "-map", "0:v:0"]
    cmd += ["-map", "0:a:0" if info.get("has_audio") else "1:a"]
    cmd += ["-c:v", "libx264", "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
            "-r", str(fps), "-c:a", "aac", "-b:a", "256k", "-ar", "48000", "-ac", "2",
            "-movflags", "+faststart", dest]
    run(cmd)


def concat_library_segments(paths, out):
    if not paths:
        die("no source segments were extracted")
    if len(paths) == 1:
        shutil.copy2(paths[0], out)
        return
    list_path = out + ".segments.txt"
    with open(list_path, "w", encoding="utf-8") as fh:
        for p in paths:
            fh.write("file '" + os.path.abspath(p).replace("'", "'\\''") + "'\n")
    run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", list_path,
         "-c", "copy", "-avoid_negative_ts", "make_zero", "-movflags", "+faststart", out])


def library_beats(clip, duration):
    out = []
    for i, b in enumerate(clip.get("beats", []) or []):
        try:
            t0 = max(0.0, float(b.get("t0", 0)))
            t1 = min(float(duration), float(b.get("t1", t0 + 13)))
        except Exception:
            continue
        if t1 <= t0 + 1:
            continue
        out.append({"t0": round(t0, 2), "t1": round(t1, 2),
                    "type": b.get("type") or b.get("graphic") or "split",
                    "anchor": b.get("anchor") or b.get("words") or "",
                    "quote": b.get("quote", ""), "transition": b.get("transition") or "push",
                    "big": bool(b.get("big", False)), "pip": b.get("pip") or "PiP shrink then expand",
                    "bg": b.get("bg", True), "iris": bool(b.get("iris", False)),
                    "items": b.get("items", []), "left": b.get("left", ""), "right": b.get("right", ""),
                    "text": b.get("text", ""), "number": b.get("number"),
                    "number_text": b.get("number_text", ""), "data": b.get("data", []),
                    "brand": b.get("brand", clip.get("brand", "")),
                    "source_id": b.get("source_id", "")})
    return out


def prepare_library_clips(work, plan, series, fps):
    """Build one assembled project per enabled multi-source clip."""
    sources = read_sources(work, plan)
    os.makedirs(series, exist_ok=True)
    built = []
    state = load_state(work)
    for clip in plan.get("clips", []):
        if clip.get("enabled", True) is False:
            continue
        segs = sorted(clip.get("segments", []) or [], key=lambda s: int(s.get("order", 0)))
        if not segs:
            continue
        slug = clip.get("slug") or re.sub(r"[^a-z0-9]+", "_", clip.get("title", "clip").lower()).strip("_")[:48]
        project = os.path.join(series, slug)
        os.makedirs(project, exist_ok=True)
        seg_dir = os.path.join(project, "segments")
        os.makedirs(seg_dir, exist_ok=True)
        settings = propagate_settings(work, project)
        aspect = str(clip.get("aspect") or state.get("aspect") or "16:9")
        vertical = aspect == "9:16"
        width, height = (1080, 1920) if vertical else (1920, 1080)
        segment_files, transcript, sources_used, first_subject = [], [], [], None
        cursor = 0.0
        for i, seg in enumerate(segs):
            sid = str(seg.get("source_id") or "")
            info = dict(sources.get(sid, {}))
            if not info:
                info = {"id": sid, "file": seg.get("source_file", ""),
                        "work": seg.get("source_work", ""), "label": seg.get("source_label", sid)}
            src_work = info.get("work") or ""
            master = source_master(info)
            if not master or not os.path.exists(master):
                print(f"skipping segment {i + 1}: source master not found for {sid}")
                continue
            st = load_state(src_work)
            sfps = int(st.get("fps") or fps or 30)
            s = float(seg.get("source_in", 0))
            e = float(seg.get("source_out", 0))
            if str(seg.get("time_base") or plan.get("time_base") or "cleaned") == "original":
                s, e = remap_source_time(src_work, s, sfps), remap_source_time(src_work, e, sfps)
            dur = e - s
            if dur < 1:
                continue
            subject = clip_subject(src_work, s, e)
            if first_subject is None:
                first_subject = subject
            focus = float(subject.get("x", 0.5)) if float(subject.get("confidence", 0)) >= 0.25 else 0.5
            focus = max(0.15, min(0.85, focus))
            media = probe(master)
            dest = os.path.join(seg_dir, f"seg_{i:02d}.mp4")
            print(f"extracting {sid} {s:.1f}-{e:.1f}s -> {slug}", flush=True)
            extract_library_segment(master, dest, s, e, width, height, sfps, focus, media)
            segment_files.append(dest)
            words = source_words(src_work, s, e)
            transcript.extend(shifted_words(words, s, cursor, sid))
            sources_used.append({"source_id": sid, "source_label": info.get("label", sid),
                                 "source_file": info.get("file", ""), "master": master,
                                 "source_in": round(s, 3), "source_out": round(e, 3),
                                 "duration": round(dur, 3), "why_matched": seg.get("why_matched", "")})
            cursor += dur
        if not segment_files:
            continue
        concat_library_segments(segment_files, os.path.join(project, "cut.mp4"))
        run(["ffmpeg", "-v", "error", "-y", "-i", os.path.join(project, "cut.mp4"), "-vn",
             "-ac", "2", "-ar", "48000", "-c:a", "pcm_s16le", os.path.join(project, "cut.wav")])
        json.dump({"language": state.get("language", "en"), "duration": round(cursor, 3),
                   "words": transcript}, open(os.path.join(project, "transcript_edited.json"), "w", encoding="utf-8"),
                  indent=0, ensure_ascii=False)
        write_txt(os.path.join(project, "transcript_edited.txt"), transcript, cursor,
                  "Transcript of this assembled clip", note="Times are relative to the final clip.")
        beats = library_beats(clip, cursor)
        json.dump({"beats": beats}, open(os.path.join(project, "beats.json"), "w", encoding="utf-8"),
                  indent=2, ensure_ascii=False)
        subject = first_subject or {"x": 0.5, "y": 0.38, "confidence": 0.0, "method": "center"}
        layout, pip_enabled, pip_corner = decide_layout(clip, beats, subject, aspect)
        sid = clip.get("style") if clip.get("style") not in (None, "", "auto") else None
        copy_style(work, project, sid)
        for row in sources_used:
            mats = os.path.join(row.get("source_file") and os.path.dirname(row["source_file"]) or "", "materials")
            sw = sources.get(row["source_id"], {}).get("work", "")
            mats = os.path.join(sw, "materials") if sw else mats
            if os.path.isdir(mats):
                shutil.copytree(mats, os.path.join(project, "materials_" + row["source_id"]), dirs_exist_ok=True)
        meta = {"slug": slug, "title": clip.get("title", slug), "hook": clip.get("hook", ""),
                "description": clip.get("description", ""), "tags": clip.get("tags", []),
                "visibility": clip.get("visibility", "Unlisted"), "source": sources_used[0]["master"],
                "source_in": sources_used[0]["source_in"], "source_out": sources_used[-1]["source_out"],
                "duration": round(cursor, 3), "style": sid or "warm-canvas", "aspect": aspect,
                "pip_corner": pip_corner, "pip": clip.get("pip", "auto"), "pip_enabled": pip_enabled,
                "layout": layout, "subject_focus": subject, "subtitle": clip.get("subtitle", {}),
                "ticker": clip.get("ticker", {}), "brand": clip.get("brand", ""),
                "logo": os.path.exists(os.path.join(project, "assets", "logo.png")),
                "background_music": (settings or {}).get("background_music"),
                "music_volume": (settings or {}).get("music_volume", 0.15),
                "mode": "library", "sources_used": sources_used, "beats": beats}
        json.dump(meta, open(os.path.join(project, "clip.json"), "w", encoding="utf-8"),
                  indent=2, ensure_ascii=False)
        open(os.path.join(project, "metadata.txt"), "w", encoding="utf-8").write(
            f"Title: {meta['title']}\nHook: {meta['hook']}\n\n{meta['description']}\n\nTags: {', '.join(meta['tags'])}\n"
            f"Sources: {', '.join(s['source_label'] for s in sources_used)}\n")
        save_state(project, source=os.path.join(project, "cut.mp4"), style=meta["style"],
                   captions=True, fps=fps, width=width, height=height, aspect=aspect,
                   duration=round(cursor, 3), slug=slug, visibility=meta["visibility"],
                   pip_corner=pip_corner, pip_enabled=pip_enabled, layout=layout,
                   subject_focus=subject, subtitle=meta["subtitle"], ticker=meta["ticker"],
                   brand=meta["brand"], logo=meta["logo"], clip=meta,
                   background_music=meta["background_music"], music_volume=meta["music_volume"])
        built.append({"slug": slug, "project": project, "duration": round(cursor, 2),
                      "style": meta["style"], "visibility": meta["visibility"], "aspect": aspect,
                      "layout": layout, "pip": pip_enabled, "beats": len(beats),
                      "sources": [s["source_id"] for s in sources_used]})
    manifest = {"work": work, "plan": plan.get("plan_path", ""), "mode": "library",
                "sources": sources, "series_dir": series, "clip_count": len(built), "clips": built}
    json.dump(manifest, open(os.path.join(series, "series_manifest.json"), "w", encoding="utf-8"),
              indent=2, ensure_ascii=False)
    print(json.dumps({"series_dir": series, "manifest": os.path.join(series, "series_manifest.json"),
                      "clips": built}, indent=2, ensure_ascii=False))


def decide_layout(clip, beats, subject, aspect):
    """Let the story/topic decide layout and PiP unless the user overrode them."""
    text = " ".join([clip.get("title", ""), clip.get("hook", ""),
                     " ".join(str(b.get("anchor", "")) for b in beats)]).lower()
    layout = str(clip.get("layout") or "auto").lower()
    pip = str(clip.get("pip") or "auto").lower()
    graphic_types = " ".join(str(b.get("type", "")) for b in beats).lower()
    duration = max(1.0, sum(max(0.0, float(b.get("t1", 0)) - float(b.get("t0", 0))) for b in beats))
    coverage = duration / max(1.0, float(clip.get("target_duration", [1, 1])[1]))

    if layout == "auto":
        if any(k in text for k in ("podcast", "guest", "interview", "conversation")) or "podcast_split" in graphic_types:
            layout = "split"
        elif aspect == "9:16":
            # Keep the speaker visible even with low detection confidence:
            # overlay puts graphics on the footage, graphic-right reserves a
            # top video band and a lower graphics panel.
            layout = "overlay" if float(subject.get("confidence", 0)) >= 0.25 else "graphic-right"
        elif any(k in graphic_types for k in ("donut", "graph", "bars", "curve", "stat")) and float(subject.get("confidence", 0)) < 0.25:
            # Only use a side panel when no usable subject was detected.
            # With a subject, full-frame footage beats a half-frame graphic.
            layout = "graphic-right"
        else:
            layout = "overlay"

    if pip == "auto":
        # Overlay already keeps the full frame visible. PiP is only enabled when
        # the layout itself asks for it, or when the user explicitly chooses on.
        pip_enabled = layout == "pip"
        if aspect == "9:16" and float(subject.get("confidence", 0)) < 0.25:
            pip_enabled = False
    else:
        pip_enabled = pip in ("on", "true", "yes", "1")

    corner = str(clip.get("pip_corner") or "auto").lower()
    if corner == "auto":
        corner = "bottom-left" if float(subject.get("x", 0.5)) >= 0.5 else "bottom-right"
    return layout, pip_enabled, corner


def find_words(words, anchor, after=0.0):
    """Find an anchor at or after `after` seconds so beats stay in spoken order."""
    hay = [norm(w.get("w")) for w in words]
    needle = norm(anchor).split()
    if not needle:
        return None
    for i in range(len(hay) - len(needle) + 1):
        if float(words[i].get("s", 0)) < after - 0.05:
            continue
        if hay[i:i + len(needle)] == needle:
            return i, i + len(needle) - 1
    # fall back to the first 8 words: long anchors often include punctuation changes
    short = needle[:8]
    for i in range(len(hay) - len(short) + 1):
        if float(words[i].get("s", 0)) < after - 0.05:
            continue
        if hay[i:i + len(short)] == short:
            return i, i + len(short) - 1
    # Fuzzy fallback: anchors are editorial labels, not exact transcript quotes.
    # Match the first window after the cursor that shares half the keywords.
    keys = set(w for w in needle if len(w) > 2)
    if keys:
        for i in range(len(hay) - len(needle) + 1):
            if float(words[i].get("s", 0)) < after - 0.05:
                continue
            window = hay[i:i + len(needle)]
            if sum(1 for w in window if w in keys) / len(keys) >= 0.5:
                return i, i + len(needle) - 1
    return None


def slice_words(words, start, end):
    out = []
    for w in words:
        mid = (float(w["s"]) + float(w["e"])) / 2
        if start <= mid < end:
            out.append({"i": len(out), "w": w["w"], "s": round(float(w["s"]) - start, 3),
                        "e": round(max(float(w["e"]) - start, 0.03), 3),
                        "p": w.get("p", 1), "src": w.get("i")})
    return out


MAX_BEAT = 6.5
MIN_BEAT_GAP = 8.0
CREATOR_TYPES = ("creator_kinetic", "creator_counter", "creator_wrong", "creator_takeaway")


def beat_overlaps(a0, a1, b0, b1, pad=0.0):
    """True when two beat windows touch or overlap, with optional breathing room."""
    return not (a1 + pad <= b0 or a0 >= b1 + pad)


def build_beats(clip, words, duration):
    """Build short, non-overlapping graphic beats from exact spoken words.

    Editorial anchors are used only when they can be found in the transcript at
    or after the previous beat. Every remaining gap is filled from transcript
    word groups. This prevents long static cards and stops repeated anchors from
    being placed at the wrong moment in the voice.
    """
    raw = clip.get("beats") or []
    beats = []

    def add_beat(source, t0, t1, anchor, index):
        kind = source.get("type") or source.get("graphic") or "creator_kinetic"
        if kind not in CREATOR_TYPES:
            kind = CREATOR_TYPES[index % len(CREATOR_TYPES)]
        return {
            "t0": round(t0, 2), "t1": round(t1, 2),
            "type": kind,
            "anchor": anchor,
            "statement": source.get("statement", ""),
            "quote": "",
            "transition": "fade" if index % 2 == 0 else "cut",
            "big": False,
            "pip": "",
            "bg": True,
            "iris": False,
            "items": [],
            "left": source.get("left", ""),
            "right": source.get("right", ""),
            "text": source.get("text", ""),
            "number": source.get("number"),
            "number_text": source.get("number_text", ""),
            "data": source.get("data", []),
            "brand": source.get("brand", clip.get("brand", "")),
        }

    cursor = 0.0
    for i, b in enumerate(raw):
        anchor = b.get("anchor") or b.get("words") or ""
        found = find_words(words, anchor, cursor)
        if not found:
            continue
        a, z = found
        t0 = max(cursor, float(words[a]["s"]) - 0.15)
        span = min(MAX_BEAT, max(2.2, float(words[z]["e"]) + 0.35 - t0))
        t1 = min(duration, t0 + span)
        if t1 - t0 < 1.8:
            continue
        beats.append(add_beat(b, t0, t1, anchor, len(beats)))
        cursor = t1 + 0.6
        if cursor >= duration:
            break

    # Fill every remaining gap with a short statement taken from the exact words
    # being spoken at that moment. This is the voice-alignment guarantee.
    chunk, chunks = [], []
    for w in words:
        chunk.append(w)
        if len(chunk) >= 8 or re.search(r"[.!?][\"')\]]*$", str(w.get("w", ""))):
            chunks.append(chunk)
            chunk = []
    if chunk:
        chunks.append(chunk)

    occupied = [(float(b["t0"]), float(b["t1"])) for b in beats]
    last_added = -1.0e9
    for group in chunks:
        if len(group) < 3:
            continue
        s, e = float(group[0]["s"]), float(group[-1]["e"])
        if s < 1.0 or s > duration - 3.0:
            continue
        t0 = max(0.0, s - 0.1)
        t1 = min(duration, t0 + min(MAX_BEAT, max(2.2, e - t0 + 0.4)))
        if t1 - t0 < 1.8:
            continue
        if t0 < last_added + MIN_BEAT_GAP:
            continue
        if any(beat_overlaps(t0, t1, a, z, pad=0.5) for a, z in occupied):
            continue
        anchor = " ".join(str(w.get("w", "")) for w in group[:8])
        kind = CREATOR_TYPES[len(beats) % len(CREATOR_TYPES)]
        beats.append(add_beat({"type": kind}, t0, t1, anchor, len(beats)))
        occupied.append((t0, t1))
        last_added = t1

    beats = [b for b in beats if 1.8 <= float(b["t1"]) - float(b["t0"]) <= MAX_BEAT + 0.01]
    beats.sort(key=lambda b: float(b["t0"]))
    return beats


def copy_style(work, project, sid):
    if not sid or sid == "auto":
        return
    for root in (os.path.join(work, "custom_styles", sid), os.path.join(work, "styles", sid)):
        if os.path.exists(os.path.join(root, "style.json")):
            dst = os.path.join(project, "custom_styles", sid)
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            if os.path.abspath(root) != os.path.abspath(dst):
                shutil.copytree(root, dst, dirs_exist_ok=True)
            break
    prof = os.path.join(work, "style_profile.json")
    if os.path.exists(prof):
        shutil.copy2(prof, os.path.join(project, "style_profile.json"))
    refs = os.path.join(work, "references")
    if os.path.isdir(refs):
        shutil.copytree(refs, os.path.join(project, "references"), dirs_exist_ok=True)
    logo = os.path.join(work, "assets", "logo.png")
    if os.path.exists(logo):
        os.makedirs(os.path.join(project, "assets"), exist_ok=True)
        shutil.copy2(logo, os.path.join(project, "assets", "logo.png"))
    mats = os.path.join(work, "materials")
    if os.path.isdir(mats):
        shutil.copytree(mats, os.path.join(project, "materials"), dirs_exist_ok=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("work")
    ap.add_argument("--plan", help="approved plan JSON (default: WORK/clip_plan_approved.json or clip_plan.json)")
    ap.add_argument("--out-dir", help="series folder (default: next to WORK)")
    a = ap.parse_args()
    work = os.path.abspath(a.work)
    state = load_state(work)
    plan_path = a.plan or os.path.join(work, "clip_plan_approved.json")
    if not os.path.exists(plan_path):
        plan_path = os.path.join(work, "clip_plan.json")
    if not os.path.exists(plan_path):
        die("no clip plan found. Run plan_topics.py then make_plan_html.py.")
    plan = json.load(open(plan_path, encoding="utf-8"))
    plan["plan_path"] = plan_path
    if plan.get("mode") == "library" or any(c.get("segments") for c in plan.get("clips", [])):
        series = os.path.abspath(a.out_dir or os.path.join(work, "output", os.path.basename(work) + "_clips"))
        prepare_library_clips(work, plan, series, int(state.get("fps") or 30))
        return
    master = os.path.join(work, "cut.mp4")
    cleaned = os.path.exists(master)
    if not cleaned:
        master = state.get("source") or json.load(open(os.path.join(work, "transcript.json"), encoding="utf-8"))["source"]
    info = probe(master)
    fps = int(state.get("fps") or round(info["fps"])) or 30
    tr_path = os.path.join(work, "transcript_edited.json" if cleaned else "transcript.json")
    if not os.path.exists(tr_path):
        die("missing " + tr_path)
    words = json.load(open(tr_path, encoding="utf-8"))["words"]
    remap, used_master = make_remap(work, fps)
    series = os.path.abspath(a.out_dir or os.path.join(os.path.dirname(work), os.path.basename(work) + "_clips"))
    os.makedirs(series, exist_ok=True)
    built = []
    for clip in plan.get("clips", []):
        if clip.get("enabled", True) is False:
            continue
        src_in = remap(clip["source_in"])
        src_out = remap(clip["source_out"])
        src_out = min(src_out, info["duration"])
        if src_out - src_in < 5:
            print(f"skipping {clip.get('slug', 'clip')}: remapped duration is under 5s")
            continue
        slug = clip.get("slug") or re.sub(r"[^a-z0-9]+", "_", clip.get("title", "clip").lower()).strip("_")[:48]
        project = os.path.join(series, slug)
        os.makedirs(project, exist_ok=True)
        settings = propagate_settings(work, project)
        dur = src_out - src_in
        print(f"extracting {slug}: {src_in:.1f}-{src_out:.1f}s -> {dur:.1f}s", flush=True)
        run(["ffmpeg", "-v", "error", "-y", "-ss", f"{src_in:.6f}", "-i", master,
             "-t", f"{dur:.6f}", "-map", "0:v:0", "-map", "0:a:0?", "-c:v", "libx264",
             "-preset", "veryfast", "-crf", "18", "-pix_fmt", "yuv420p",
             "-c:a", "aac", "-b:a", "256k", "-movflags", "+faststart", os.path.join(project, "cut.mp4")])
        if info["has_audio"]:
            run(["ffmpeg", "-v", "error", "-y", "-i", os.path.join(project, "cut.mp4"), "-vn",
                 "-ac", "2", "-ar", "48000", "-c:a", "pcm_s16le", os.path.join(project, "cut.wav")])
        else:
            run(["ffmpeg", "-v", "error", "-y", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo",
                 "-t", f"{dur:.6f}", "-c:a", "pcm_s16le", os.path.join(project, "cut.wav")])
        cw = slice_words(words, src_in, src_out)
        json.dump({"language": state.get("language", "en"), "duration": round(dur, 3), "words": cw},
                  open(os.path.join(project, "transcript_edited.json"), "w", encoding="utf-8"),
                  ensure_ascii=False, indent=0)
        write_txt(os.path.join(project, "transcript_edited.txt"), cw, dur,
                  "Transcript of this clip", note="Times are relative to the clip.")
        beats = build_beats(clip, cw, dur)
        json.dump({"beats": beats}, open(os.path.join(project, "beats.json"), "w", encoding="utf-8"),
                  indent=2, ensure_ascii=False)
        aspect = str(clip.get("aspect") or state.get("aspect") or "16:9")
        subject = clip_subject(work, src_in, src_out)
        layout, pip_enabled, pip_corner = decide_layout(clip, beats, subject, aspect)
        sid = clip.get("style") if clip.get("style") not in (None, "", "auto") else None
        copy_style(work, project, sid)
        meta = {"slug": slug, "title": clip.get("title", slug), "hook": clip.get("hook", ""),
                "description": clip.get("description", ""), "tags": clip.get("tags", []),
                "visibility": clip.get("visibility", "Unlisted"),
                "source": master, "source_in": clip["source_in"], "source_out": clip["source_out"],
                "master_in": round(src_in, 3), "master_out": round(src_out, 3),
                "duration": round(dur, 3), "style": sid or "warm-canvas",
                "aspect": aspect,
                "pip_corner": pip_corner,
                "pip": clip.get("pip", "auto"),
                "pip_enabled": pip_enabled,
                "layout": layout,
                "subject_focus": subject,
                "subtitle": clip.get("subtitle", {}),
                "ticker": clip.get("ticker", {}),
                "brand": clip.get("brand", ""),
                "logo": os.path.exists(os.path.join(project, "assets", "logo.png")),
                "background_music": (settings or {}).get("background_music"),
                "music_volume": (settings or {}).get("music_volume", 0.15),
                "beats": beats}
        json.dump(meta, open(os.path.join(project, "clip.json"), "w", encoding="utf-8"), indent=2, ensure_ascii=False)
        open(os.path.join(project, "metadata.txt"), "w", encoding="utf-8").write(
            f"Title: {meta['title']}\nHook: {meta['hook']}\n\n{meta['description']}\n\nTags: {', '.join(meta['tags'])}\n")
        vertical = aspect == "9:16"
        save_state(project, source=os.path.join(project, "cut.mp4"), style=meta["style"],
                   captions=True, fps=fps, width=1080 if vertical else 1920,
                   height=1920 if vertical else 1080, aspect=aspect, duration=round(dur, 3),
                   slug=slug, visibility=meta["visibility"], pip_corner=meta["pip_corner"],
                   pip_enabled=meta["pip_enabled"], layout=meta["layout"],
                   subject_focus=subject, subtitle=meta["subtitle"], ticker=meta["ticker"],
                   brand=meta["brand"], logo=meta["logo"], clip=meta,
                   background_music=meta["background_music"], music_volume=meta["music_volume"])
        built.append({"slug": slug, "project": project, "duration": round(dur, 2),
                      "style": meta["style"], "visibility": meta["visibility"], "aspect": aspect,
                      "layout": layout, "pip": pip_enabled, "beats": len(beats)})
    manifest = {"work": work, "plan": plan_path, "master": master, "remapped": used_master,
                "series_dir": series, "clip_count": len(built), "clips": built}
    json.dump(manifest, open(os.path.join(series, "series_manifest.json"), "w", encoding="utf-8"),
              indent=2, ensure_ascii=False)
    print(json.dumps({"series_dir": series, "manifest": os.path.join(series, "series_manifest.json"),
                      "clips": built}, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
