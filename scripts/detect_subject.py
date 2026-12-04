"""Detect where the speaker/subject sits in a video.

Uses OpenCV face detection when it is available, otherwise a dependency-free
motion-centroid method built from ffmpeg + Pillow + numpy. The result is used by
the planner to choose a layout, a PiP corner and a vertical safe crop.

Usage:
  python detect_subject.py WORK [--video VIDEO] [--interval 1.0]
"""
import argparse
import io
import json
import os
import subprocess
import sys

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from common import die  # noqa: E402


def source_video(work, override=None):
    if override:
        return os.path.abspath(override)
    cut = os.path.join(work, "cut.mp4")
    if os.path.exists(cut):
        return cut
    tp = os.path.join(work, "transcript.json")
    if os.path.exists(tp):
        src = json.load(open(tp, encoding="utf-8")).get("source")
        if src and os.path.exists(src):
            return os.path.abspath(src)
    die("no video found. Pass --video PATH or run transcription/cut first.")


def sample_frames(video, interval, width=160, height=90):
    """Yield (time_seconds, RGB PIL image) samples from ffmpeg."""
    cmd = ["ffmpeg", "-v", "error", "-i", video,
           "-vf", f"fps=1/{interval},scale={width}:{height}",
           "-f", "image2pipe", "-vcodec", "mjpeg", "-q:v", "5", "-"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    idx = 0
    buf = bytearray()
    while True:
        chunk = p.stdout.read(1 << 20)
        if not chunk:
            break
        buf += chunk
        while True:
            s = buf.find(b"\xff\xd8")
            e = buf.find(b"\xff\xd9", s + 2) if s >= 0 else -1
            if s < 0 or e < 0:
                break
            data = bytes(buf[s:e + 2])
            del buf[:e + 2]
            try:
                im = Image.open(io.BytesIO(data)).convert("RGB")
                yield idx * interval, im
            except Exception:
                pass
            idx += 1
    try:
        p.stdout.close()
        p.stderr.close()
    except Exception:
        pass
    p.wait()


def face_detector():
    try:
        import cv2
    except Exception:
        return None, None
    root = os.path.dirname(cv2.__file__)
    for name in ("haarcascade_frontalface_default.xml", "haarcascade_profileface.xml"):
        path = os.path.join(root, "data", name)
        if os.path.exists(path):
            cascade = cv2.CascadeClassifier(path)
            if not cascade.empty():
                return cv2, cascade
    return None, None


def detect(work, video, interval):
    cv2, cascade = face_detector()
    timeline, prev = [], None
    xx, yy = np.meshgrid(np.linspace(0, 1, 160), np.linspace(0, 1, 90))
    for t, im in sample_frames(video, interval):
        arr = np.asarray(im)
        point, conf, method = None, 0.0, "motion-centroid"
        if cv2 is not None:
            gray = cv2.cvtColor(arr, cv2.COLOR_RGB2GRAY)
            faces = cascade.detectMultiScale(gray, scaleFactor=1.1, minNeighbors=3, minSize=(12, 12))
            if len(faces):
                x, y, w, h = max(faces, key=lambda f: f[2] * f[3])
                point = ((x + w / 2) / arr.shape[1], (y + h / 2) / arr.shape[0])
                conf = min(1.0, 0.55 + (w * h) / float(arr.shape[0] * arr.shape[1]) * 4)
                method = "haar-face"
        if point is None:
            cur = np.asarray(im.convert("L"), dtype=np.float32) / 255.0
            if prev is None:
                prev = cur
                continue
            diff = np.abs(cur - prev)
            cutoff = float(np.percentile(diff, 90))
            weights = np.clip(diff - max(0.05, cutoff), 0, None)
            total = float(weights.sum())
            if total > 0.4:
                point = (float((weights * xx).sum() / total), float((weights * yy).sum() / total))
                conf = min(0.85, 0.25 + total / 300.0)
            prev = cur
        if point is None:
            continue
        x = max(0.0, min(1.0, float(point[0])))
        y = max(0.0, min(1.0, float(point[1])))
        timeline.append({"t": round(t, 2), "x": round(x, 4), "y": round(y, 4),
                         "confidence": round(float(conf), 3), "method": method})
    if not timeline:
        return {"method": "center", "confidence": 0.0, "focus": {"x": 0.5, "y": 0.38},
                "timeline": [], "source": video}
    xs = [p["x"] for p in timeline]
    ys = [p["y"] for p in timeline]
    cs = [p["confidence"] for p in timeline]
    focus = {"x": round(float(np.median(xs)), 4), "y": round(float(np.median(ys)), 4)}
    # Motion centroids often sit at the mouth/chest; lift the crop slightly for faces.
    if timeline[0]["method"] == "motion-centroid":
        focus["y"] = round(max(0.2, focus["y"] - 0.06), 4)
    return {"method": timeline[0]["method"], "confidence": round(float(np.median(cs)), 3),
            "focus": focus, "focus_x": focus["x"], "focus_y": focus["y"],
            "timeline": timeline, "source": video}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("work")
    ap.add_argument("--video", help="override the video to analyse")
    ap.add_argument("--interval", type=float, default=1.0, help="sample interval in seconds")
    a = ap.parse_args()
    work = os.path.abspath(a.work)
    os.makedirs(work, exist_ok=True)
    video = source_video(work, a.video)
    result = detect(work, video, max(0.2, a.interval))
    out = os.path.join(work, "subject.json")
    json.dump(result, open(out, "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    print(json.dumps({"subject": out, "method": result["method"], "focus": result["focus"],
                      "confidence": result["confidence"], "samples": len(result["timeline"])}, indent=2))


if __name__ == "__main__":
    main()
