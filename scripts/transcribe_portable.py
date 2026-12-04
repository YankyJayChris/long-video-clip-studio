"""Transcribe a long video with faster-whisper, with word timestamps.

Portable: reads the WAV directly with the standard library so it works with
newer PyAV versions. Uses Apple Metal when available, otherwise CPU.

Usage:
  python transcribe_portable.py VIDEO --work WORK [--model MODEL] [--lang en]
"""
import argparse
import json
import os
import subprocess
import sys
import time
import wave

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from common import die, probe, save_state  # noqa: E402
from transcribe import write_txt  # noqa: E402

PROMPT = "Umm, so, uh, today I'm, I'm going to show you, like, how this works. Hmm, okay, let me, let me start again."


def load_wav(path):
    with wave.open(path, "rb") as w:
        n, sr = w.getnframes(), w.getframerate()
        raw = w.readframes(n)
    return np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768.0, sr


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--work", required=True)
    ap.add_argument("--model", default="small.en")
    ap.add_argument("--lang", default="en")
    a = ap.parse_args()
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        die("faster-whisper is not installed. Run: python scripts/setup.py")
    work = os.path.abspath(a.work)
    os.makedirs(work, exist_ok=True)
    wav = os.path.join(work, "audio16k.wav")
    if not os.path.exists(wav):
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", a.video, "-vn", "-ac", "1",
                        "-ar", "16000", "-c:a", "pcm_s16le", wav], check=True)
    audio, sr = load_wav(wav)
    print(f"audio {len(audio) / sr:.1f}s at {sr}Hz", flush=True)
    model = None
    for dev, ct in (("mps", "float16"), ("cpu", "int8")):
        try:
            model = WhisperModel(a.model, device=dev, compute_type=ct)
            print(f"Whisper loaded on {dev}", flush=True)
            break
        except Exception as e:
            print(f"{dev} unavailable ({e}); trying next", flush=True)
    if model is None:
        die("could not load the Whisper model")
    t0 = time.time()
    segs, tinfo = model.transcribe(audio, language=a.lang if a.lang != "auto" else None,
                                   word_timestamps=True, vad_filter=False, beam_size=5,
                                   condition_on_previous_text=False, initial_prompt=PROMPT)
    words, segments = [], []
    for s in segs:
        first = len(words)
        for w in (s.words or []):
            t = w.word.strip()
            if not t:
                continue
            words.append({"i": len(words), "w": t, "s": round(w.start, 3),
                          "e": round(max(w.end, w.start + 0.02), 3), "p": round(w.probability, 3)})
        if len(words) > first:
            segments.append({"s": round(s.start, 3), "e": round(s.end, 3), "w0": first,
                             "w1": len(words) - 1, "text": s.text.strip()})
        print(f"  {s.end:7.1f}s / {len(audio) / sr:.1f}s", end="\r", flush=True)
    print()
    info = probe(a.video)
    out = {"source": os.path.abspath(a.video), "language": tinfo.language, "model": a.model,
           "duration": info["duration"], "words": words, "segments": segments}
    with open(os.path.join(work, "transcript.json"), "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=0)
    write_txt(os.path.join(work, "transcript.txt"), words, info["duration"], "Transcript of source video")
    save_state(work, source=os.path.abspath(a.video), language=tinfo.language,
               whisper_model=a.model, source_info=info)
    print(json.dumps({"work": work, "words": len(words), "seconds": round(time.time() - t0, 1)}, indent=2))


if __name__ == "__main__":
    main()
