"""Build a reusable custom motion-graphics style from reference/sample images.

The script samples dominant colours, infers light/dark, guesses font weight and
shape language, and writes a project-local style. It never modifies the skill.

Usage:
  python extract_style.py IMAGE [IMAGE ...] --work WORK --name "My Style" \
      [--base-style warm-canvas] [--light|--dark]
"""
import argparse
import colorsys
import glob
import json
import os
import re
import shutil
import sys

from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from common import die, style_dir  # noqa: E402


def hexcol(rgb):
    return "#%02x%02x%02x" % tuple(max(0, min(255, int(round(v)))) for v in rgb)


def lum(rgb):
    return (0.2126 * rgb[0] + 0.7152 * rgb[1] + 0.0722 * rgb[2]) / 255.0


def sat(rgb):
    return colorsys.rgb_to_hsv(*(v / 255.0 for v in rgb))[1]


def analyze_image(path, colors=12):
    im = Image.open(path).convert("RGB")
    im.thumbnail((320, 320), Image.LANCZOS)
    small = im.resize((160, 160), Image.LANCZOS)
    q = small.quantize(colors=colors, method=Image.MEDIANCUT).convert("RGB")
    counts = {}
    pixels = q.get_flattened_data() if hasattr(q, "get_flattened_data") else q.getdata()
    for px in pixels:
        counts[px] = counts.get(px, 0) + 1
    ranked = sorted(counts.items(), key=lambda kv: -kv[1])
    palette = [{"hex": hexcol(c), "rgb": list(c), "count": n,
                "share": round(n / (160 * 160), 3), "sat": round(sat(c), 3), "lum": round(lum(c), 3)}
               for c, n in ranked]
    mean_lum = sum(lum(c) * n for c, n in ranked) / (160 * 160)
    colorful = sorted(palette, key=lambda x: (-(x["sat"] * (0.35 + x["share"]))))
    edges = 0
    gray = small.convert("L")
    pix = gray.load()
    for y in range(1, 159):
        for x in range(1, 159):
            if abs(pix[x, y] - pix[x - 1, y]) > 32 or abs(pix[x, y] - pix[x, y - 1]) > 32:
                edges += 1
    density = round(edges / (158 * 158), 3)
    return {"file": os.path.abspath(path), "size": list(im.size), "palette": palette,
            "light": mean_lum > 0.55, "mean_lum": round(mean_lum, 3),
            "edge_density": density,
            "shape_hint": "rounded cards and soft shadows" if density < 0.18 else "sharp geometric blocks",
            "type_hint": "heavy display text" if density > 0.12 else "clean editorial text"}


def pick(images, want_light, key, fallback):
    for im in images:
        for c in im[key]:
            if (c["lum"] > 0.6) if want_light else (c["lum"] < 0.4):
                return c["hex"]
    for im in images:
        if im[key]:
            return im[key][0]["hex"]
    return fallback


def build_profile(name, images, force_light=None):
    light = force_light if force_light is not None else sum(1 for i in images if i["light"]) >= len(images) / 2
    allc = [c for im in images for c in im["palette"]]
    common = sorted(allc, key=lambda c: -c["share"])[:8]
    colorful = sorted(allc, key=lambda c: -(c["sat"] * (0.3 + c["share"])))[:12]
    background = pick(images, light, "palette", "#f7f3ed" if light else "#10151c")
    bg_lum = next((c["lum"] for c in common if c["hex"] == background), 0.9 if light else 0.1)
    panel = next((c["hex"] for c in common if c["hex"] != background and
                  abs(c["lum"] - bg_lum) > 0.08 and
                  ((c["lum"] > 0.82) if light else (c["lum"] < 0.32))),
                 "#ffffff" if light else "#182029")
    ink = "#111111" if light else "#eef1f5"
    sub = "#4a4642" if light else "#9da9b7"
    accents = []
    for c in colorful:
        usable = (0.20 < c["lum"] < 0.86 and c["sat"] > 0.15 and
                  c["hex"] != background and c["hex"] != panel)
        if usable and c["hex"] not in accents:
            accents.append(c["hex"])
        if len(accents) >= 4:
            break
    accents += ["#b07d12" if light else "#f2c14e", "#147d9c" if light else "#4fd1c5",
                "#2f6ec4" if light else "#6aa9f5", "#c23b3b" if light else "#e06c6c"]
    pal = {"bg": background, "panel": panel, "ink": ink, "sub": sub,
           "gold": accents[0], "cyan": accents[1], "blue": accents[2], "red": accents[3],
           "green": "#2b8a4b" if light else "#5fcf8d", "ring": accents[1]}
    sid = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "reference-style"
    return {
        "id": sid, "title": name, "light": bool(light), "palette": pal,
        "colors": [c["hex"] for c in common], "accents": accents[:4],
        "fonts": {"heading": "Inter", "body": "Inter", "heading_weight": 800,
                  "body_weight": 600, "hint": "heavy display text" if any(i["type_hint"].startswith("heavy") for i in images) else "clean editorial text"},
        "shapes": {"hint": "rounded cards and soft shadows" if all(i["shape_hint"].startswith("rounded") for i in images) else "sharp geometric blocks", "rounded": True},
        "sample_count": len(images),
    }


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("images", nargs="+")
    ap.add_argument("--work", required=True)
    ap.add_argument("--name", default="Reference Style")
    ap.add_argument("--base-style", default="warm-canvas")
    ap.add_argument("--logo", help="logo/image to copy to WORK/assets/logo.png")
    ap.add_argument("--light", dest="light", action="store_true", default=None)
    ap.add_argument("--dark", dest="light", action="store_false")
    a = ap.parse_args()
    work = os.path.abspath(a.work)
    os.makedirs(work, exist_ok=True)
    ref_dir = os.path.join(work, "references")
    os.makedirs(ref_dir, exist_ok=True)
    paths = []
    for src in a.images:
        src = os.path.abspath(src)
        if not os.path.exists(src):
            die("image not found: " + src)
        dst = os.path.join(ref_dir, f"reference_{len(paths) + 1:02d}" + os.path.splitext(src)[1].lower())
        shutil.copy2(src, dst)
        paths.append(dst)
    analyzed = [analyze_image(p) for p in paths]
    profile = build_profile(a.name, analyzed, a.light)
    sid = profile["id"]
    style_root = os.path.join(work, "custom_styles", sid)
    os.makedirs(style_root, exist_ok=True)
    base = style_dir(a.base_style)
    if not base:
        die("base style not found: " + a.base_style)
    shutil.copy2(os.path.join(base, "base.js"), os.path.join(style_root, "base.js"))
    meta = {"id": sid, "title": profile["title"], "family": "Reference-derived",
            "fonts": ["800 60px \"Inter\"", "700 34px \"Inter\"", "600 22px \"Inter\"", "600 20px \"Inter\""],
            "source_images": paths, "has_aroll": True}
    json.dump(meta, open(os.path.join(style_root, "style.json"), "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    md = [f"# {profile['title']}", "", "Reference-derived custom style. Generated from sample graphics;",
          "edit `style_profile.json` and `style.json` if the result needs manual tuning.", "",
          "## Palette", ""]
    for k, v in profile["palette"].items():
        md.append(f"- `{k}`: `{v}`")
    md += ["", "## Shape and type", "", f"- Shapes: {profile['shapes']['hint']}",
           f"- Type: {profile['fonts']['hint']}", "", "## Source images", ""]
    md += [f"- `{p}`" for p in paths]
    open(os.path.join(style_root, "style.md"), "w", encoding="utf-8").write("\n".join(md) + "\n")
    logo_path = ""
    if a.logo:
        src = os.path.abspath(a.logo)
        if not os.path.exists(src):
            die("logo not found: " + src)
        assets = os.path.join(work, "assets")
        os.makedirs(assets, exist_ok=True)
        logo_path = os.path.join(assets, "logo.png")
        shutil.copy2(src, logo_path)
        profile["logo"] = logo_path
    json.dump({"profile": profile, "analysis": analyzed},
              open(os.path.join(work, "style_profile.json"), "w", encoding="utf-8"), indent=2, ensure_ascii=False)
    print(json.dumps({"style": sid, "style_dir": style_root,
                      "style_profile": os.path.join(work, "style_profile.json"),
                      "light": profile["light"], "palette": profile["palette"],
                      "logo": logo_path}, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
