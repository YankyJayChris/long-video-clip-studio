"""Mine a transcript for concrete content that graphics can actually use.

Instead of filling charts with placeholder numbers, this extracts real numbers,
comparisons, lists, questions and quote-worthy lines with their source timing.

Usage:
  python extract_insights.py WORK

Reads WORK/transcript.json (or transcript_edited.json) and writes
WORK/insights.json. The clip planner reads that file when present.
"""
import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from common import die  # noqa: E402

STRONG = ("never", "always", "remember", "truth", "secret", "power", "money", "value",
          "success", "fail", "win", "wealth", "free", "price", "cost", "invest",
          "skill", "habit", "discipline", "choice", "decision", "change", "stop",
          "start", "believe", "impossible", "opportunity", " responsibility")
LIST_MARKERS = ("first", "second", "third", "fourth", "next", "then", "finally", "last",
                "one", "two", "three", "four", "five", "six", "seven")
COMPARE = ("versus", "instead of", "rather than", "more than", "less than", "but",
           "however", "whereas", "compared to", "better than", "worse than",
           "on the other hand", "the difference between")
NUM_WORDS = {"one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6,
             "seven": 7, "eight": 8, "nine": 9, "ten": 10, "hundred": 100,
             "thousand": 1000, "million": 1000000, "billion": 1000000000}


def sentence_groups(words, max_gap=1.1, max_len=42):
    """Group words into timed sentences without relying on Whisper punctuation."""
    out, cur = [], []
    for w in words:
        if cur and float(w["s"]) - float(cur[-1]["e"]) > max_gap:
            out.append(cur)
            cur = []
        cur.append(w)
        if len(cur) >= max_len or re.search(r"[.!?][\"')\]]*$", str(w["w"])):
            out.append(cur)
            cur = []
    if cur:
        out.append(cur)
    return out


def text_of(group):
    return re.sub(r"\s+", " ", " ".join(str(w["w"]) for w in group)).strip()


def span(group):
    return round(float(group[0]["s"]), 2), round(float(group[-1]["e"]), 2)


def numbers(groups):
    out = []
    for g in groups:
        txt = text_of(g)
        matches = list(re.finditer(r"\b\d+(?:[.,]\d+)?\s*(?:%|percent|million|billion|thousand|k\b|c\b|years?|months?|days?|hours?|dollars?)?\b", txt, re.I))
        if not matches:
            continue
        a, b = span(g)
        for m in matches[:6]:
            raw = m.group(0).strip()
            digit = re.search(r"\d+(?:[.,]\d+)?", raw)
            val = float(digit.group(0).replace(",", "")) if digit else None
            out.append({"text": raw, "value": val, "context": txt[:180], "t0": a, "t1": b})
    return out


def comparisons(groups):
    out = []
    for g in groups:
        txt = text_of(g)
        low = txt.lower()
        hit = next((c for c in COMPARE if c in low), None)
        if not hit or len(txt) < 18:
            continue
        parts = re.split(r"\b(?:versus|instead of|rather than|but|however|while|whereas|not|compared to|better than|worse than)\b", txt, flags=re.I)
        parts = [p.strip(" ,.;:") for p in parts if len(p.strip(" ,.;:")) > 2]
        if len(parts) < 2:
            continue
        a, b = span(g)
        out.append({"left": parts[0][:70], "right": parts[1][:70], "text": txt[:180],
                    "marker": hit, "t0": a, "t1": b})
    return out


def lists(groups):
    out = []
    for g in groups:
        txt = text_of(g)
        low = txt.lower()
        # Only count markers that start a clause; bare words like "one" inside a
        # sentence create false list matches.
        hits = [m for m in LIST_MARKERS
                if re.search(r"(?:^|[.!?;:]\s+|\b(?:and|or|then)\s+)" + re.escape(m) + r"\b", low)]
        if len(hits) < 2:
            continue
        pieces = re.split(r"\b(?:first|second|third|fourth|next|then|finally|lastly|last)\b[,:]?\s*", txt, flags=re.I)
        items = [p.strip(" ,.;:") for p in pieces if len(p.strip(" ,.;:")) > 2]
        if len(items) < 2:
            continue
        a, b = span(g)
        out.append({"items": [i[:80] for i in items[:6]], "text": txt[:180], "t0": a, "t1": b})
    return out


def questions(groups):
    out = []
    for g in groups:
        txt = text_of(g)
        if "?" not in txt or len(txt) > 260:
            continue
        a, b = span(g)
        out.append({"text": txt[:180], "t0": a, "t1": b})
    return out


def quotes(groups):
    scored = []
    for g in groups:
        txt = text_of(g)
        if not (18 <= len(txt) <= 170):
            continue
        low = txt.lower()
        score = sum(1 for s in STRONG if s in low)
        if score < 1:
            continue
        a, b = span(g)
        scored.append({"text": txt[:180], "score": score + (1 if "?" not in txt else 0),
                       "t0": a, "t1": b})
    scored.sort(key=lambda x: (-x["score"], x["t0"]))
    return scored[:40]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("work")
    a = ap.parse_args()
    work = os.path.abspath(a.work)
    path = os.path.join(work, "transcript_edited.json")
    if not os.path.exists(path):
        path = os.path.join(work, "transcript.json")
    if not os.path.exists(path):
        die("no transcript found in " + work)
    data = json.load(open(path, encoding="utf-8"))
    words = data.get("words", [])
    if not words:
        die("transcript has no words")
    groups = sentence_groups(words)
    result = {
        "source": path,
        "sentences": len(groups),
        "numbers": numbers(groups),
        "comparisons": comparisons(groups),
        "lists": lists(groups),
        "questions": questions(groups),
        "quotes": quotes(groups),
        "opening": text_of(groups[0]) if groups else "",
    }
    out = os.path.join(work, "insights.json")
    json.dump(result, open(out, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    print(json.dumps({"insights": out, "sentences": len(groups),
                      "numbers": len(result["numbers"]), "comparisons": len(result["comparisons"]),
                      "lists": len(result["lists"]), "questions": len(result["questions"]),
                      "quotes": len(result["quotes"])}, indent=2))


if __name__ == "__main__":
    main()
