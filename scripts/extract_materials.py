"""Find useful materials inside a source video or prepared clip.

Samples frames around graphic beats and keyword moments, extracts a colour
palette, pulls quotable lines from the transcript and optionally saves short
video loops. The agent can view the contact sheet before choosing graphics.

Usage:
  python extract_materials.py WORK [--out WORK/materials] [--keywords "value,money"]
  python extract_materials.py PROJECT --clips --interval 30
"""
import argparse
import json
import os
import re
import string
import sys

from PIL import Image, ImageDraw

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from common import die, load_state, probe, run  # noqa: E402

STOP = set("""a an the and or but if then than so of to in on at for from with by about into over
after before is are was were be been being it its this that these those i you he she they we me
him her them us my your his their our not no do does did have has had will would can could should
as just also very really there here what when where why how who which all any some more most much
many own same such only too now get got go going one two three up down out off again""".split())


def norm(s):
    return re.sub(r"\s+", " ", str(s or "").lower().translate(str.maketrans("", "", string.punctuation + "~"))).strip()


def load_context(path):
    state = load_state(path)
    tr_paths = [os.path.join(path, "transcript_edited.json"), os.path.join(path, "transcript.json")]
    tr = None
    for p in tr_paths:
        if os.path.exists(p):
            tr = json.load(open(p, encoding="utf-8"))
            break
    src = state.get("source") or (tr or {}).get("source") or ""
    if not os.path.exists(src):
        alt = os.path.join(path, "cut.mp4")
        src = alt if os.path.exists(alt) else ""
    beats = []
    bp = os.path.join(path, "beats.json")
    if os.path.exists(bp):
        beats = json.load(open(bp, encoding="utf-8")).get("beats", [])
    elif os.path.exists(os.path.join(path, "clip.json")):
        beats = json.load(open(os.path.join(path, "clip.json"), encoding="utf-8")).get("beats", [])
    return src, tr or {}, beats, state


def keyword_times(words, keywords, limit=12):
    if not words:
        return []
    kws = [k.lower() for k in keywords if k.strip()]
    if not kws:
        freq = {}
        for w in words:
            t = norm(w.get("w"))
            if len(t) > 3 and t not in STOP and not t.isdigit():
                freq[t] = freq.get(t, 0) + 1
        kws = [k for k, _ in sorted(freq.items(), key=lambda x: -x[1])[:5]]
    scored = []
    for i, w in enumerate(words):
        t = norm(w.get("w"))
        score = sum(1 for k in kws if k in t)
        if score:
            scored.append((score, i))
    scored.sort(reverse=True)
    times = []
    for _, i in scored:
        t = float(words[i]["s"])
        if all(abs(t - x) > 6 for x in times):
            times.append(t)
        if len(times) >= limit:
            break
    return sorted(times)


def collect_times(duration, beats, words, keywords, interval, max_frames):
    times = []
    for b in beats:
        try:
            t0, t1 = float(b.get("t0", 0)), float(b.get("t1", 0))
            if t1 > t0:
                times += [t0 + 0.3, (t0 + t1) / 2, t1 - 0.3]
        except Exception:
            pass
    times += keyword_times(words, keywords)
    if interval > 0:
        times += [i * interval for i in range(int(duration / interval) + 1)]
    clean = []
    for t in times:
        t = max(0.0, min(duration - 0.1, float(t)))
        if all(abs(t - x) > 2.0 for x in clean):
            clean.append(t)
    clean.sort()
    if len(clean) > max_frames:
        step = len(clean) / float(max_frames)
        clean = [clean[int(i * step)] for i in range(max_frames)]
    return clean


def dominant_palette(image, colors=10):
    im = image.convert("RGB").resize((120, 120), Image.LANCZOS)
    q = im.quantize(colors=colors, method=Image.MEDIANCUT).convert("RGB")
    counts = {}
    pixels = q.get_flattened_data() if hasattr(q, "get_flattened_data") else q.getdata()
    for px in pixels:
        counts[px] = counts.get(px, 0) + 1
    out = []
    for rgb, n in sorted(counts.items(), key=lambda kv: -kv[1])[:8]:
        out.append({"hex": "#%02x%02x%02x" % rgb, "share": round(n / 14400.0, 3)})
    return out


def quotes_from(words, keywords, limit=12):
    if not words:
        return []
    kws = [k.lower() for k in keywords if k.strip()]
    out, cur = [], []
    for w in words:
        cur.append(w)
        if re.search(r"[.!?][\"')\]]*$", str(w.get("w", ""))):
            text = " ".join(str(x.get("w", "")) for x in cur).strip()
            low = norm(text)
            if kws and not any(k in low for k in kws):
                cur = []
                continue
            out.append({"text": text[:220], "s": round(float(cur[0]["s"]), 2),
                        "e": round(float(cur[-1]["e"]), 2)})
            cur = []
    if len(out) > limit:
        out = out[:limit]
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("work")
    ap.add_argument("--out")
    ap.add_argument("--keywords", default="")
    ap.add_argument("--interval", type=float, default=20.0, help="sample every N seconds (0 disables grid)")
    ap.add_argument("--max-frames", type=int, default=36)
    ap.add_argument("--clips", action="store_true", help="also extract 3s video loops around key moments")
    a = ap.parse_args()
    work = os.path.abspath(a.work)
    src, tr, beats, state = load_context(work)
    if not src:
        die("no source video found in " + work)
    info = probe(src)
    keywords = [k.strip() for k in a.keywords.split(",") if k.strip()]
    out = os.path.abspath(a.out or os.path.join(work, "materials"))
    frames_dir = os.path.join(out, "frames")
    clips_dir = os.path.join(out, "clips")
    os.makedirs(frames_dir, exist_ok=True)
    if a.clips:
        os.makedirs(clips_dir, exist_ok=True)
    words = tr.get("words", [])
    times = collect_times(info["duration"], beats, words, keywords, a.interval, a.max_frames)
    frames, palette = [], []
    for i, t in enumerate(times):
        path = os.path.join(frames_dir, f"frame_{i:03d}_{t:07.2f}.jpg")
        run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.3f}", "-i", src, "-frames:v", "1",
             "-vf", "scale=640:-2", "-q:v", "3", path])
        try:
            palette += dominant_palette(Image.open(path))
        except Exception:
            pass
        frames.append({"time": round(t, 2), "file": path})
        if a.clips and i < 8:
            dur = min(3.0, max(0.5, info["duration"] - t))
            run(["ffmpeg", "-v", "error", "-y", "-ss", f"{t:.3f}", "-i", src, "-t", f"{dur:.3f}",
                 "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
                 "-an", os.path.join(clips_dir, f"clip_{i:02d}_{t:07.2f}.mp4")])
    contact = None
    if frames:
        cols, tw, th = 4, 320, 180
        rows = (len(frames) + cols - 1) // cols
        sheet = Image.new("RGB", (cols * tw + (cols + 1) * 10, rows * (th + 26) + 10), (18, 18, 20))
        d = ImageDraw.Draw(sheet)
        for i, f in enumerate(frames):
            im = Image.open(f["file"]).convert("RGB").resize((tw, th), Image.LANCZOS)
            x, y = 10 + (i % cols) * (tw + 10), 10 + (i // cols) * (th + 26)
            sheet.paste(im, (x, y))
            d.text((x, y + th + 5), f"t={f['time']:.1f}s", fill=(230, 230, 230))
        contact = os.path.join(out, "contact.png")
        sheet.save(contact)
    quotes = quotes_from(words, keywords)
    json.dump({"source": src, "sample_count": len(frames), "frames": frames,
               "contact_sheet": contact, "palette": palette[:16], "quotes": quotes,
               "keywords": keywords}, open(os.path.join(out, "materials.json"), "w", encoding="utf-8"),
              indent=2, ensure_ascii=False)
    print(json.dumps({"materials": out, "contact_sheet": contact, "frames": len(frames),
                      "quotes": len(quotes)}, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
