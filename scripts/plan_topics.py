"""Propose standalone clips from a transcribed long video.

Usage:
  python plan_topics.py WORK --count 5 --min-duration 180 --max-duration 300 \
      [--keywords "value,money,goals"] [--topics topics.json] [--style warm-canvas]
"""
import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
from common import die  # noqa: E402

STOP = set("""a an the and or but if then than so of to in on at for from with by about
into over after before is are was were be been being it its this that these those
i you he she they we me him her them us my your his their our not no do does did
have has had will would can could should may might must as just also very really
there here what when where why how who which all any some more most much many own
same such only too now get got go going one two three up down out off again further
""".split())

STYLE_HINTS = {
    "money": "data-story", "finance": "data-story", "invest": "data-story",
    "goal": "pop-info", "success": "pop-info", "habit": "pop-info",
    "mindset": "clean-tech", "philosophy": "clean-tech",
    "motivation": "creator-motion-graphics", "why not": "creator-motion-graphics",
    "personal": "warm-canvas", "learn": "warm-canvas",
}

HEADLINE_TYPES = {"ladder", "split", "donut", "graph", "curve", "flow", "sail", "bars",
                  "tabs", "lower_third", "callout", "stat", "quote", "checklist",
                  "timeline", "pyramid", "funnel", "cycle", "matrix", "compare",
                  "map_path", "podcast_split", "wave", "number_card"}

GRAPHIC_TYPES = [
    "ladder", "split", "donut", "graph", "curve", "flow", "sail", "bars", "tabs", "kinetic",
    "lower_third", "callout", "stat", "quote", "checklist", "timeline", "pyramid", "funnel",
    "cycle", "matrix", "compare", "map_path", "podcast_split", "logo_bug", "crawler",
    "bubble_idea", "pop_info", "wave", "number_card",
    "creator_kinetic", "creator_counter", "creator_mockup", "creator_wrong", "creator_takeaway",
    "channel_intro", "channel_outro", "pop_speech",
]

GRAPHIC_HINTS = [
    (("70", "30", "percent", "cent", "allocate", "budget", "split"), "donut"),
    (("compound", "interest", "lender", "borrow", "passive", "grow"), "curve"),
    (("wage", "profit", "salary", "income", "revenue"), "graph"),
    (("poor", "rich", "philosophy", "spend", "invest"), "flow"),
    (("goal", "millionaire", "discipline", "skill", "habit"), "bars"),
    (("book", "journal", "learn", "observe", "experience", "read"), "tabs"),
    (("wind", "sail", "easier", "responsibility", "direction"), "sail"),
    (("value", "marketplace", "hour", "paid", "price"), "ladder"),
    (("why not", "impossible", " believe", "now"), "kinetic"),
    (("quote", "said", "remember", "words"), "quote"),
    (("number", "million", "billion", "percent", "times", "stat"), "stat"),
    (("first", "then", "next", "finally", "steps"), "checklist"),
    (("history", "timeline", "years", "journey", "before after"), "timeline"),
    (("base", "foundation", "levels", "stage"), "pyramid"),
    (("filter", "narrow", "funnel", "lead", "customer"), "funnel"),
    (("loop", "repeat", "cycle", "again", "daily"), "cycle"),
    (("urgent", "important", "matrix", "priority"), "matrix"),
    (("versus", "compare", "better", "either", "options"), "compare"),
    (("map", "path", "route", "destination", "journey"), "map_path"),
    (("podcast", "guest", "host", "interview", "conversation"), "podcast_split"),
    (("logo", "brand", "channel", "intro card"), "logo_bug"),
    (("scroll", "ticker", "headline", "news", "caption strip"), "crawler"),
    (("idea", "bubble", "thought", "mascot", " cartoon"), "bubble_idea"),
    (("illustrated", "scene", "cosy", "explainer", "character"), "pop_info"),
    (("sound", "wave", "audio", "music"), "wave"),
    (("lower third", "name", "title card"), "lower_third"),
    (("wrong", "mistake", "stop", "never", "dont", "avoid"), "creator_wrong"),
    (("big", "huge", "number", "million", "percent", "rolling", "counter"), "creator_counter"),
    (("website", "app", "dashboard", "browser", "phone", "mockup"), "creator_mockup"),
    (("takeaway", "remember", "conclusion", "start today", "final"), "creator_takeaway"),
    (("creator", "kinetic", "slam", "hard truth", "no more", "stop saying"), "creator_kinetic"),
    (("question", "ask", "wonder", "why", "how"), "pop_speech"),
]


def words_norm(words):
    return [(w["w"].lower().translate(str.maketrans("", "", ",.;:!?\"'()[]")), w) for w in words]


def keyword_scores(tokens, keywords):
    wanted = [k.lower() for k in keywords]
    scores = {}
    for k in wanted:
        scores[k] = sum(1 for t in tokens if k in t)
    return scores


def top_terms(tokens, extra=None, n=6):
    freq = {}
    for t in tokens:
        if len(t) > 2 and t not in STOP and not t.isdigit():
            freq[t] = freq.get(t, 0) + 1
    for k in (extra or []):
        k = k.lower()
        if k in freq:
            freq[k] += 3
    return [w for w, _ in sorted(freq.items(), key=lambda x: (-x[1], x[0]))[:n]]


def suggest_style(terms, override):
    if override and override != "auto":
        return override
    text = " ".join(terms).lower()
    for hint, style in STYLE_HINTS.items():
        if hint in text:
            return style
    return "warm-canvas"


def suggest_graphic(terms):
    text = " ".join(terms).lower()
    for hints, typ in GRAPHIC_HINTS:
        if any(h in text for h in hints):
            return typ
    return "split"


def pick_windows(words, target, count, keywords, topics, min_gap=8):
    duration = words[-1]["e"] if words else 0
    candidates = []
    if topics:
        for tp in topics:
            kws = tp.get("keywords", [tp.get("name", "")])
            best = None
            step = max(10, target / 3)
            for s in range(0, max(1, int(duration - target)), int(step)):
                e = min(duration, s + target)
                seg = [w for w in words if s <= (w["s"] + w["e"]) / 2 < e]
                toks = [t for t, _ in words_norm(seg)]
                score = sum(keyword_scores(toks, kws).values())
                if best is None or score > best[0]:
                    best = (score, s, e)
            if best:
                candidates.append({"s": best[1], "e": best[2], "keywords": kws, "name": tp.get("name")})
    else:
        step = max(10, target / 2)
        for s in range(0, max(1, int(duration - target)), int(step)):
            e = min(duration, s + target)
            seg = [w for w in words if s <= (w["s"] + w["e"]) / 2 < e]
            toks = [t for t, _ in words_norm(seg)]
            kw = keyword_scores(toks, keywords)
            score = sum(kw.values()) * 2 + len(set(t for t in toks if t not in STOP and len(t) > 3)) / 10
            candidates.append({"s": s, "e": e, "score": score, "keywords": keywords})
    candidates.sort(key=lambda x: x.get("score", 0), reverse=True)
    chosen = []
    for c in candidates:
        if len(chosen) >= count:
            break
        if any(abs(c["s"] - x["s"]) < min_gap or not (c["e"] <= x["s"] or c["s"] >= x["e"]) for x in chosen):
            continue
        chosen.append(c)
    chosen.sort(key=lambda x: x["s"])
    return chosen


def sentence_at(words, s, e):
    seg = [w for w in words if s <= (w["s"] + w["e"]) / 2 < e]
    if not seg:
        return "", []
    txt = " ".join(w["w"] for w in seg)
    parts = re.split(r"(?<=[.!?])\s+", txt)
    return parts[0][:180], seg


def timed_sentences(words, s, e):
    """Split a transcript window into timed idea sentences."""
    seg = [w for w in words if s <= (w["s"] + w["e"]) / 2 < e]
    out, cur = [], []
    for w in seg:
        cur.append(w)
        if re.search(r"[.!?][\"')\]]*$", w["w"]):
            out.append(cur)
            cur = []
    if cur:
        out.append(cur)
    return out


def insight_for(insights, s, e, kind):
    """Find an extracted insight whose source timing falls inside this window."""
    rows = (insights or {}).get(kind, []) or []
    for row in rows:
        if float(row.get("t0", 0)) >= s - 0.5 and float(row.get("t1", 0)) <= e + 0.5:
            return row
    return None


def enrich_beat(beat, insights, s, e):
    """Attach real transcript data to a beat so graphics are not placeholders."""
    if not insights:
        return beat
    low = (beat.get("type") or "").lower()
    if low in ("donut", "stat", "graph", "bars", "creator_counter", "number_card"):
        row = insight_for(insights, s + beat["t0"], s + beat["t1"], "numbers")
        if row:
            beat["number"] = row.get("value")
            beat["number_text"] = row.get("text", "")
            beat["quote"] = row.get("context", beat.get("quote", ""))[:120]
            found = re.findall(r"\d+(?:[.,]\d+)?", str(row.get("context", "")))
            if len(found) >= 2:
                beat["data"] = [float(x.replace(",", "")) for x in found[:6]]
    if low in ("split", "compare", "creator_wrong", "matrix"):
        row = insight_for(insights, s + beat["t0"], s + beat["t1"], "comparisons")
        if row:
            beat["left"] = row.get("left", "")
            beat["right"] = row.get("right", "")
    if low in ("ladder", "pyramid", "checklist", "funnel", "cycle", "tabs", "timeline"):
        row = insight_for(insights, s + beat["t0"], s + beat["t1"], "lists")
        if row:
            beat["items"] = row.get("items", [])
    if low in ("pop_speech", "bubble_idea", "quote"):
        row = insight_for(insights, s + beat["t0"], s + beat["t1"], "questions")
        if row:
            beat["anchor"] = row.get("text", beat.get("anchor", ""))
    if not beat.get("quote"):
        row = insight_for(insights, s + beat["t0"], s + beat["t1"], "quotes")
        if row:
            beat["quote"] = row.get("text", "")[:120]
    return beat


def make_beats(words, s, e, terms, primary, insights=None):
    """Propose several beats per clip instead of a single graphic."""
    sents = timed_sentences(words, s, e)
    if not sents:
        return []
    # One new idea every ~35s, and no graphic card longer than ~6.5s. A long
    # static statement is the most common reason a clip feels unwatchable.
    target = max(3, min(9, int((e - s) / 35) + 2))
    if len(sents) > target:
        scored = []
        for idx, sent in enumerate(sents):
            toks = [t for t, _ in words_norm(sent)]
            score = sum(keyword_scores(toks, terms).values()) + idx / max(1, len(sents))
            scored.append((score, idx))
        picked = sorted(idx for _, idx in sorted(scored, reverse=True)[:target])
    else:
        picked = list(range(len(sents)))
    beats = []
    prev_end = 0.0
    for i in picked:
        sent = sents[i]
        text = " ".join(w["w"] for w in sent).strip()
        a, b = sent[0]["s"], sent[-1]["e"]
        toks = [t for t, _ in words_norm(sent)]
        gtype = suggest_graphic(toks)
        if gtype == "split" and primary != "split" and len(beats) == 0:
            gtype = primary
        t0 = max(0.0, a - s - 0.1)
        t1 = min(e - s, b - s + 0.8)
        if t1 - t0 < 2.5:
            mid = (a + b) / 2 - s
            t0 = max(0.0, mid - 1.5)
            t1 = min(e - s, mid + 1.5)
        if t1 - t0 > 6.5:
            t1 = t0 + 6.5
        if t0 < prev_end + 0.6:
            t0 = min(max(0.0, e - s - 2.5), prev_end + 0.8)
            t1 = min(e - s, t0 + 6.5)
        if t1 - t0 < 2.0 or t0 >= e - s:
            continue
        anchor_text = " ".join(text.split()[:6]) if gtype in HEADLINE_TYPES else text[:180]
        transitions = ["fade", "cut", "reveal", "push", "fade", "slide", "cut", "iris"]
        transition = transitions[i % len(transitions)]
        if gtype.startswith("creator_"):
            transition = "fade" if len(beats) % 2 == 0 else "cut"
        beat = {"t0": round(t0, 2), "t1": round(t1, 2), "anchor": anchor_text,
                "type": gtype, "quote": text[:120] if gtype in ("quote", "kinetic", "logo_bug") else "",
                "transition": transition, "duration": round(t1 - t0, 1)}
        beats.append(enrich_beat(beat, insights, s, e))
        prev_end = t1
    return beats


def make_title(sentence, terms, name=None):
    """Build a specific title from the opening words instead of top terms."""
    if name:
        return f"{name} — Key Ideas from the Source"
    txt = re.sub(r"^\s*(?:because|so|and|but|well|you know|look|okay|ok|now|see)\b[\s,]*",
                 "", str(sentence or ""), flags=re.I)
    parts = txt.split()
    if len(parts) > 12:
        parts = parts[:12]
    while parts and parts[-1].lower() in ("the", "a", "an", "and", "or", "of", "to", "in"):
        parts.pop()
    if len(parts) < 4:
        a = terms[0].title() if terms else "Key"
        b = terms[1].title() if len(terms) > 1 else "Ideas"
        return f"{a} & {b} — Key Ideas from the Source"
    return " ".join(parts).rstrip(".,;:!? ") + " — Key Ideas"


def make_clips(work, words, windows, style, min_dur, max_dur, intro_outro=False, brand="",
               aspect="16:9", layout="auto", pip="auto", insights=None):
    clips = []
    for i, win in enumerate(windows, 1):
        s, e = win["s"], win["e"]
        seg = [w for w in words if s <= (w["s"] + w["e"]) / 2 < e]
        toks = [t for t, _ in words_norm(seg)]
        terms = top_terms(toks, win.get("keywords"))
        graphic = suggest_graphic(terms)
        first, _ = sentence_at(words, s, min(e, s + 25))
        name = win.get("name")
        title = make_title(first, terms, name)
        desc = (first + "\n\n" if first else "") + (
            "A standalone clip selected from the source video by topic. "
            "Includes editable on-screen graphics and word-timed captions.\n\n"
            "Source: " + os.path.basename(os.path.dirname(work)) + ".")
        beats = make_beats(words, s, e, terms, graphic, insights)
        if not beats and first:
            beats = [enrich_beat({"t0": 1.0, "t1": min(13.0, e - s), "anchor": first,
                                  "type": graphic, "quote": ""}, insights, s, e)]
        if intro_outro:
            dur = e - s
            intro = {"t0": 0.0, "t1": min(2.2, dur * 0.2), "type": "channel_intro",
                     "anchor": brand or title, "quote": "", "brand": brand, "transition": "fade"}
            outro = {"t0": max(1.0, dur - min(3.0, dur * 0.2)), "t1": dur,
                     "type": "channel_outro", "anchor": brand or title,
                     "quote": "Watch the next video to keep going.", "brand": brand, "transition": "fade"}
            beats = [intro] + [b for b in beats if b.get("t0", 0) >= intro["t1"] and b.get("t1", 0) <= outro["t0"]] + [outro]
        clips.append({
            "slug": f"{i:02d}_" + re.sub(r"[^a-z0-9]+", "_", (name or " ".join(terms[:2])).lower()).strip("_")[:42],
            "enabled": True,
            "title": title,
            "hook": first,
            "description": desc,
            "tags": terms + ["motivation", "personal development", "key ideas"],
            "style": suggest_style(terms, style),
            "visibility": "Unlisted",
            "aspect": aspect,
            "pip_corner": "auto",
            "pip": pip,
            "layout": layout,
            "subtitle": {"position": "bottom", "size": 68, "color": "#ffffff",
                         "highlight": "#f2c14e", "bg": True, "align": "center",
                         "animation": "pop"},
            "ticker": {"enabled": False, "text": "", "position": "bottom", "speed": 70},
            "brand": brand,
            "source_in": round(s, 1),
            "source_out": round(e, 1),
            "target_duration": [min_dur, max_dur],
            "beats": beats,
        })
    return clips


def dedupe_key(text):
    return " ".join(re.findall(r"[a-z0-9]+", str(text or "").lower())[:10])


def plan_library(lib, count, min_dur, max_dur, max_sources, style, aspect, layout, pip,
                 intro_outro, brand, theme):
    """Plan standalone videos from the best matching windows across all indexed sources."""
    idx_path = os.path.join(lib, "content_index.json")
    if not os.path.exists(idx_path):
        die("content_index.json not found. Run index_sources.py first.")
    data = json.load(open(idx_path, encoding="utf-8"))
    windows = [w for w in data.get("windows", []) if float(w.get("duration", 0)) >= 5]
    if not windows:
        die("the content index has no usable windows")
    sources = {s.get("id"): s for s in data.get("sources", [])}
    terms_global = data.get("terms", [])
    transitions = ["push", "fade", "whip", "glitch", "flash", "iris", "zoom", "reveal"]
    used = set()
    clips = []
    target = (min_dur + max_dur) / 2.0

    for i in range(max(1, int(count))):
        chosen, chosen_sources, total = [], set(), 0.0
        for w in windows:
            key = dedupe_key(w.get("text", ""))
            if key in used:
                continue
            sid = w.get("source_id")
            if sid in chosen_sources and len(chosen_sources) >= max_sources:
                continue
            if len(chosen) >= 10:
                break
            if total and total + float(w.get("duration", 0)) > max_dur + 8:
                continue
            chosen.append(dict(w))
            used.add(key)
            chosen_sources.add(sid)
            total += float(w.get("duration", 0))
            if total >= target * 0.85:
                break
        if not chosen:
            break

        chosen.sort(key=lambda w: (-float(w.get("score", 0)), w.get("source_id", ""), w.get("source_in", 0)))
        ordered, pool, last = [], list(chosen), None
        while pool:
            nxt = next((w for w in pool if w.get("source_id") != last), pool[0])
            ordered.append(nxt)
            last = nxt.get("source_id")
            pool.remove(nxt)
        chosen = ordered

        if total > max_dur:
            overflow = total - max_dur
            tail = chosen[-1]
            kept = max(8.0, float(tail.get("duration", 0)) - overflow)
            if kept < float(tail.get("duration", 0)):
                tail["source_out"] = round(float(tail.get("source_in", 0)) + kept, 2)
                tail["duration"] = round(kept, 2)
                total = sum(float(w.get("duration", 0)) for w in chosen)

        segments, beats, cursor = [], [], 0.0
        for j, w in enumerate(chosen, 1):
            dur = float(w.get("duration", 0))
            source = sources.get(w.get("source_id"), {})
            segments.append({
                "order": j,
                "source_id": w.get("source_id"),
                "source_file": w.get("source_file") or source.get("file", ""),
                "source_label": w.get("source_label") or source.get("label", ""),
                "source_work": w.get("source_work") or source.get("work", ""),
                "source_in": w.get("source_in"),
                "source_out": w.get("source_out"),
                "time_base": w.get("time_base", "cleaned"),
                "duration": round(dur, 2),
                "why_matched": w.get("why_matched", ""),
                "text": str(w.get("text", ""))[:320],
            })
            gtype = suggest_graphic(w.get("terms", []))
            base_beat = {"t0": round(cursor, 2), "t1": round(cursor + dur, 2),
                         "anchor": " ".join(str(w.get("text", "")).split()[:8]),
                         "type": gtype, "quote": "",
                         "transition": ("fade" if gtype.startswith("creator_") else transitions[j % len(transitions)]),
                         "duration": round(dur, 2), "source_id": w.get("source_id")}
            ins = w.get("insights", {}) or {}
            if ins.get("numbers"):
                row = ins["numbers"][0]
                base_beat["number"] = row.get("value")
                base_beat["number_text"] = row.get("text", "")
                base_beat["quote"] = str(row.get("context", ""))[:120]
            if ins.get("comparisons"):
                row = ins["comparisons"][0]
                base_beat["left"] = row.get("left", "")
                base_beat["right"] = row.get("right", "")
            if ins.get("lists"):
                base_beat["items"] = ins["lists"][0].get("items", [])
            if ins.get("questions"):
                base_beat["anchor"] = str(ins["questions"][0].get("text", base_beat["anchor"]))[:180]
            if ins.get("quotes") and not base_beat["quote"]:
                base_beat["quote"] = str(ins["quotes"][0].get("text", ""))[:120]
            # A multi-source segment can be a minute long. Split it into short
            # editable graphic scenes so text never sits unchanged for a minute.
            nsub = max(1, int((dur + 5.9) // 6.0))
            for k in range(nsub):
                sub = dict(base_beat)
                a = cursor + dur * k / nsub
                b = cursor + dur * (k + 1) / nsub
                sub["t0"], sub["t1"] = round(a, 2), round(b, 2)
                sub["duration"] = round(b - a, 2)
                if k:
                    sub["quote"] = ""
                beats.append(sub)
            cursor += dur

        first = chosen[0]
        terms = list(first.get("terms", []))[:8] or list(terms_global)[:8]
        title = make_title(" ".join(str(first.get("text", "")).split()[:12]), terms)
        hook = str(first.get("text", ""))[:200]
        labels = sorted(set(s.get("source_label") or s.get("source_id") for s in segments))
        desc = (hook + "\n\n" if hook else "")
        desc += ("A standalone video assembled from matching passages across the source library. "
                 "All timing, graphics, captions and source ranges remain editable.\n\n")
        desc += "Sources: " + ", ".join(str(x) for x in labels)
        if theme:
            desc += "\nTheme: " + theme
        slug = f"{i + 1:02d}_" + re.sub(r"[^a-z0-9]+", "_", title.lower()).strip("_")[:42]
        clip = {
            "enabled": True, "slug": slug, "title": title, "hook": hook,
            "description": desc, "tags": list(dict.fromkeys(terms + ["motivation", "inspirational", "key ideas"])),
            "style": suggest_style(terms, style), "visibility": "Unlisted", "aspect": aspect,
            "pip_corner": "auto", "pip": pip, "layout": layout,
            "subtitle": {"position": "bottom", "size": 68, "color": "#ffffff",
                         "highlight": "#f2c14e", "bg": True, "align": "center", "animation": "pop"},
            "ticker": {"enabled": False, "text": "", "position": "bottom", "speed": 70},
            "brand": brand, "source_id": segments[0]["source_id"],
            "source_in": segments[0]["source_in"], "source_out": segments[-1]["source_out"],
            "time_base": "cleaned", "segments": segments,
            "source_labels": labels, "target_duration": [min_dur, max_dur],
            "estimated_duration": round(total, 2), "beats": beats,
        }
        if intro_outro:
            intro = {"t0": 0.0, "t1": min(2.2, total * 0.08), "type": "channel_intro",
                     "anchor": brand or title, "quote": "", "brand": brand, "transition": "fade"}
            outro = {"t0": max(1.0, total - min(3.0, total * 0.08)), "t1": total,
                     "type": "channel_outro", "anchor": brand or title,
                     "quote": "Watch the next video to keep going.", "brand": brand, "transition": "fade"}
            beats = [intro] + [b for b in beats if b.get("t0", 0) >= intro["t1"] and b.get("t1", 0) <= outro["t0"]] + [outro]
            clip["beats"] = beats
        clips.append(clip)

    return {"mode": "library", "work": lib, "theme": theme or "", "time_base": "cleaned",
            "sources": sources, "count": len(clips), "clips": clips}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("work")
    ap.add_argument("--count", type=int, default=5)
    ap.add_argument("--min-duration", type=int, default=180)
    ap.add_argument("--max-duration", type=int, default=300)
    ap.add_argument("--keywords", default="")
    ap.add_argument("--topics", help="JSON file: [{name, keywords:[...]}]")
    ap.add_argument("--style", default="auto")
    ap.add_argument("--intro-outro", action="store_true", help="add channel ID intro and end-card beats")
    ap.add_argument("--brand", default="", help="brand/channel name used by intro and end cards")
    ap.add_argument("--aspect", default="16:9", choices=["16:9", "9:16"], help="output aspect ratio")
    ap.add_argument("--layout", default="auto",
                    help="auto, pip, overlay, split, video-left, graphic-right, video-right or full")
    ap.add_argument("--pip", default="auto", choices=["auto", "on", "off"], help="use PiP on graphic beats")
    ap.add_argument("--library", action="store_true", help="plan from WORK/content_index.json across many sources")
    ap.add_argument("--theme", default="", help="theme request used by cross-source planning")
    ap.add_argument("--max-sources", type=int, default=3, help="maximum distinct sources per output video")
    a = ap.parse_args()
    work = os.path.abspath(a.work)
    if a.library:
        plan = plan_library(work, a.count, a.min_duration, a.max_duration, a.max_sources,
                            a.style, a.aspect, a.layout, a.pip, a.intro_outro, a.brand, a.theme)
        out = os.path.join(work, "clip_plan.json")
        json.dump(plan, open(out, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
        print(json.dumps({"plan": out, "mode": "library", "clips": len(plan["clips"]),
                          "durations": [c.get("estimated_duration") for c in plan["clips"]]},
                         indent=2, ensure_ascii=False))
        return
    tr = json.load(open(os.path.join(work, "transcript.json"), encoding="utf-8"))
    words = tr["words"]
    topics = json.load(open(a.topics, encoding="utf-8")) if a.topics else None
    keywords = [k.strip() for k in a.keywords.split(",") if k.strip()]
    insight_path = os.path.join(work, "insights.json")
    insights = json.load(open(insight_path, encoding="utf-8")) if os.path.exists(insight_path) else None
    target = (a.min_duration + a.max_duration) / 2
    windows = pick_windows(words, target, a.count, keywords, topics)
    clips = make_clips(work, words, windows, a.style, a.min_duration, a.max_duration,
                       a.intro_outro, a.brand, a.aspect, a.layout, a.pip, insights)
    plan = {"source": tr["source"], "language": tr.get("language", "en"),
            "count": len(clips), "clips": clips}
    out = os.path.join(work, "clip_plan.json")
    json.dump(plan, open(out, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    print(json.dumps({"plan": out, "clips": len(clips),
                      "durations": [round(c["source_out"] - c["source_in"]) for c in clips]}, indent=2))


if __name__ == "__main__":
    main()
