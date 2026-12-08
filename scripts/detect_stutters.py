"""Find repeated words and false starts in a Whisper transcript.

This does not edit anything. It writes WORK/stutter_cuts.json with a list of
word-index ranges that can be passed to cut.py via --auto-stutter. The agent
should review that file before applying it.

Usage:
  python detect_stutters.py WORK
"""
import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from common import die  # noqa: E402

FILLERS = {"um", "uh", "erm", "er", "ah", "hmm", "mm", "like"}
START_WORDS = {"i", "you", "we", "they", "it", "the", "a", "an", "and", "but", "so", "if", "when"}


def clean(word):
    return re.sub(r"[^a-z0-9']", "", str(word or "").lower())


def detect(words):
    cuts = []
    n = len(words)
    # 1. Immediate repeats: "and and", "I I", "the the"
    for i in range(n - 1):
        a, b = clean(words[i].get("w")), clean(words[i + 1].get("w"))
        gap = float(words[i + 1].get("s", 0)) - float(words[i].get("e", 0))
        if a and a == b and a not in FILLERS and gap < 0.9:
            cuts.append({"from": i, "to": i, "why": "repeated word"})
    # 2. Triple repeats: "no no no"
    for i in range(n - 2):
        a = clean(words[i].get("w"))
        if a and a == clean(words[i + 1].get("w")) == clean(words[i + 2].get("w")) and a not in FILLERS:
            cuts.append({"from": i, "to": i + 1, "why": "triple repeat"})
    # 3. Filled pauses held on their own
    for i, w in enumerate(words):
        if clean(w.get("w")) in FILLERS:
            nxt = clean(words[i + 1].get("w")) if i + 1 < n else ""
            if nxt in FILLERS:
                continue
            cuts.append({"from": i, "to": i, "why": "filled pause"})
    # 4. False start: the same opening word is attempted twice across a real
    # hesitation, e.g. "if I, if I would have..." or "and don't, Don't use".
    for i in range(n - 4):
        first = clean(words[i].get("w"))
        if not first or first not in START_WORDS or first in FILLERS:
            continue
        for j in range(i + 1, min(i + 4, n - 1)):
            gap = float(words[j].get("s", 0)) - float(words[j - 1].get("e", 0))
            if gap < 0.55:
                continue
            if clean(words[j].get("w")) == first:
                cuts.append({"from": i, "to": j - 1, "why": "false start"})
                break
    # Merge overlapping ranges, keep the widest reason
    merged = []
    for c in sorted(cuts, key=lambda x: (x["from"], -x["to"])):
        if merged and c["from"] <= merged[-1]["to"]:
            merged[-1]["to"] = max(merged[-1]["to"], c["to"])
        else:
            merged.append(dict(c))
    return [c for c in merged if c["to"] - c["from"] < 12]


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("work")
    a = ap.parse_args()
    work = os.path.abspath(a.work)
    path = os.path.join(work, "transcript.json")
    if not os.path.exists(path):
        path = os.path.join(work, "transcript_edited.json")
    if not os.path.exists(path):
        die("no transcript found in " + work)
    words = json.load(open(path, encoding="utf-8")).get("words", [])
    if not words:
        die("transcript has no words")
    cuts = detect(words)
    out = {"source": path, "count": len(cuts), "remove": cuts,
           "preview": [" ".join(clean(w.get("w")) for w in words[c["from"]:c["to"] + 1])[:120] for c in cuts]}
    dest = os.path.join(work, "stutter_cuts.json")
    json.dump(out, open(dest, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    print(json.dumps({"candidate_cuts": len(cuts), "file": dest,
                      "preview": out["preview"][:12]}, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
