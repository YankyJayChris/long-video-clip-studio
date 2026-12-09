"""Build a global, searchable index of timed idea windows from many sources.

Usage:
  python index_sources.py LIBRARY --theme "motivational videos" \
      [--keywords "discipline,habits"] [--topics topics.json] \
      [--window 45] [--step 20]

LIBRARY must contain sources.json. Each source work folder should have a
transcript_edited.json (cleaned master timeline) or transcript.json.
"""
import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from common import die  # noqa: E402

STOP = set("""a an the and or but if then than so of to in on at for from with by about
into over after before is are was were be been being it its this that these those
i you he she they we me him her them us my your his their our not no do does did
have has had will would can could should may might must as just also very really
there here what when where why how who which all any some more most much many own
same such only too now get got go going one two three up down out off again further
know think said say like""".split())

SYNONYMS = {
    "motivation": ("motivate", "motivational", "inspired", "inspire", "inspiration", "drive",
                   "passion", "energy", "push", "believe", "dream", "goals", "success"),
    "inspirational": ("inspire", "inspired", "inspiration", "motivation", "courage", "hope",
                      "overcome", "possibility", "dream", "believe"),
    "money": ("wealth", "income", "profit", "salary", "rich", "financial", "value", "price", "invest"),
    "success": ("win", "winner", "achieve", "achievement", "goal", "goals", "results", "progress"),
    "discipline": ("habit", "habits", "routine", "consistency", "daily", "practice", "repeat"),
    "failure": ("fail", "mistake", "mistakes", "lose", "lost", "setback", "excuse", "fear"),
    "mindset": ("belief", "believe", "attitude", "thinking", "think", "philosophy", "choice"),
    "growth": ("learn", "learning", "skill", "skills", "improve", "experience", "education"),
    "leadership": ("leader", "team", "responsibility", "decision", "decisions", "vision"),
    "life": ("living", "person", "people", "journey", "time", "future", "change"),
}


def tokens(text):
    return [t for t in re.findall(r"[a-z0-9']+", str(text or "").lower()) if t not in STOP and len(t) > 2]


def expand_terms(theme="", keywords=None, topics=None):
    words = []
    words += tokens(theme)
    for k in keywords or []:
        words += tokens(k)
    for tp in topics or []:
        words += tokens(tp.get("name", ""))
        for k in tp.get("keywords", []) or []:
            words += tokens(k)
    expanded = set(words)
    for word in list(expanded):
        for base, relatives in SYNONYMS.items():
            if word == base or word.startswith(base[:5]) or base.startswith(word[:5]):
                expanded.update(relatives)
                break
        for base, relatives in SYNONYMS.items():
            if any(word.startswith(r[:5]) or r.startswith(word[:5]) for r in relatives):
                expanded.add(base)
                expanded.update(relatives)
    expanded.discard("")
    return sorted(expanded)


def load_registry(lib):
    path = os.path.join(lib, "sources.json")
    if not os.path.exists(path):
        die("sources.json not found in " + lib)
    data = json.load(open(path, encoding="utf-8"))
    rows = data.get("sources", []) if isinstance(data, dict) else data
    out = []
    for row in rows:
        if row.get("enabled", True) is False:
            continue
        sid = row.get("id")
        work = row.get("work") or os.path.join(lib, "sources", sid or "source")
        out.append({"id": sid, "file": row.get("file") or "", "work": work,
                    "label": row.get("label") or os.path.basename(str(row.get("file") or sid))})
    if not out:
        die("no enabled sources in sources.json")
    return out


def transcript_for(work):
    for name in ("transcript_edited.json", "transcript.json"):
        path = os.path.join(work, name)
        if os.path.exists(path):
            data = json.load(open(path, encoding="utf-8"))
            return data.get("words", []), name
    return [], None


def insights_for(work, s, e):
    path = os.path.join(work, "insights.json")
    if not os.path.exists(path):
        return {}
    try:
        data = json.load(open(path, encoding="utf-8"))
    except Exception:
        return {}
    out = {}
    for kind in ("numbers", "comparisons", "lists", "questions", "quotes"):
        rows = []
        for row in data.get(kind, []) or []:
            t0, t1 = float(row.get("t0", 0)), float(row.get("t1", 0))
            if t0 >= s - 0.5 and t1 <= e + 0.5:
                rows.append(row)
        if rows:
            out[kind] = rows
    return out


def score_window(text, terms, insights, theme_terms):
    toks = set(tokens(text))
    matched = sorted(toks.intersection(set(terms)))
    theme_hits = sorted(toks.intersection(set(theme_terms)))
    reasons = []
    if matched:
        reasons.append("matched: " + ", ".join(matched[:6]))
    if theme_hits and not matched:
        reasons.append("theme: " + ", ".join(theme_hits[:6]))
    for kind in ("numbers", "quotes", "comparisons", "lists", "questions"):
        if insights.get(kind):
            reasons.append(kind)
    score = len(matched) * 3.0 + len(theme_hits) * 1.2
    score += len(insights.get("numbers", [])) * 2.0
    score += len(insights.get("quotes", [])) * 1.8
    score += len(insights.get("comparisons", [])) * 2.0
    score += len(insights.get("lists", [])) * 2.0
    score += len(insights.get("questions", [])) * 1.0
    score += min(3.0, len(text) / 90.0)
    if re.search(r"\b(never|always|remember|secret|truth|power|stop|start|believe|first|because)\b", text, re.I):
        score += 1.5
    return round(score, 3), reasons


def make_windows(words, duration, window, step):
    if not words:
        return []
    window = max(6.0, float(window))
    step = max(3.0, float(step))
    starts = []
    if duration <= window + 0.5:
        starts = [0.0]
    else:
        t = 0.0
        while t < duration - 2.0:
            starts.append(t)
            nxt = t + step
            if nxt > duration - window:
                nxt = max(0.0, duration - window)
            if nxt <= t:
                break
            t = nxt
            if len(starts) > 2000:
                break
    seen = set()
    out = []
    for s in starts:
        e = min(duration, s + window)
        key = (round(s, 2), round(e, 2))
        if key in seen:
            continue
        seen.add(key)
        seg = [w for w in words if s <= (float(w["s"]) + float(w["e"])) / 2 < e]
        if len(seg) < 6:
            continue
        text = re.sub(r"\s+", " ", " ".join(str(w["w"]) for w in seg)).strip()
        if len(text) < 25:
            continue
        out.append((round(s, 2), round(e, 2), text, seg))
    return out


def build_index(lib, theme, keywords, topics, window, step):
    registry = load_registry(lib)
    terms = expand_terms(theme, keywords, topics)
    theme_terms = expand_terms(theme)
    windows = []
    stats = []
    for src in registry:
        work = src["work"]
        words, transcript_name = transcript_for(work)
        if not words:
            stats.append({"source_id": src["id"], "error": "no transcript"})
            continue
        duration = max(float(w["e"]) for w in words)
        made = make_windows(words, duration, window, step)
        for s, e, text, seg in made:
            ins = insights_for(work, s, e)
            score, why = score_window(text, terms, ins, theme_terms)
            windows.append({
                "id": f"{src['id']}_{len(windows):04d}",
                "source_id": src["id"],
                "source_file": src["file"],
                "source_label": src["label"],
                "source_work": work,
                "time_base": "cleaned" if transcript_name == "transcript_edited.json" else "original",
                "source_in": s,
                "source_out": e,
                "duration": round(e - s, 2),
                "text": text,
                "terms": sorted(set(tokens(text)))[:40],
                "insights": {k: v[:4] for k, v in ins.items()},
                "score": score,
                "why_matched": "; ".join(why[:4]) or "general content",
            })
        stats.append({"source_id": src["id"], "label": src["label"],
                      "transcript": transcript_name, "words": len(words),
                      "windows": len(made), "duration": round(duration, 2)})
    windows.sort(key=lambda w: (-float(w["score"]), w["source_id"], w["source_in"]))
    result = {"mode": "library", "library": lib, "theme": theme or "",
              "terms": terms, "sources": registry, "source_stats": stats,
              "window": window, "step": step, "windows": windows}
    out = os.path.join(lib, "content_index.json")
    json.dump(result, open(out, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    print(json.dumps({"index": out, "sources": len(registry), "windows": len(windows),
                      "terms": terms[:20]}, indent=2, ensure_ascii=False))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("library")
    ap.add_argument("--theme", default="")
    ap.add_argument("--keywords", default="")
    ap.add_argument("--topics", help="JSON file: [{name, keywords:[...]}]")
    ap.add_argument("--window", type=float, default=45.0)
    ap.add_argument("--step", type=float, default=20.0)
    a = ap.parse_args()
    lib = os.path.abspath(a.library)
    keywords = [k.strip() for k in a.keywords.split(",") if k.strip()]
    topics = json.load(open(a.topics, encoding="utf-8")) if a.topics else None
    build_index(lib, a.theme, keywords, topics, a.window, a.step)


if __name__ == "__main__":
    main()
