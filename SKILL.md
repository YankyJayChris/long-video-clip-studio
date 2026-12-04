---
name: long-video-clip-studio
description: Turn one long talking-head/recording video into multiple short, styled clips or 9:16 shorts. Plans clips from the transcript, asks for approval, detects speaker position, decides whether PiP, split-screen, overlay or full graphics fit the story, adds animated captions, logos, scrolling text, Creator Motion Graphics and Pop Info scenes, then renders 1080p/9:16 MP4s. Use when the user gives a long video and wants clips, shorts, highlights or a content series.
---

# Long Video Clip Studio

Portable skill for turning a long video into a batch of short videos or vertical shorts. It is a superset of
the original `ai-video-editor`: the old single-video workflow still works, and the clip-studio workflow adds
topic planning, an interactive approval plan, source-material mining, subject-position detection, AI layout
and PiP decisions, animated captions, Creator Motion Graphics and Pop Info scenes, 9:16 output, reference-image
styles and batch rendering.

The user should only run the installer once in a terminal. After that, all work happens through agent prompts;
never ask a non-technical user to run pipeline scripts manually.

`SKILL` below means this skill's folder (the folder containing this file). Run scripts with the Python the
user has (`python` on Windows, usually `python3` on macOS/Linux). Always quote paths. Every script prints
JSON or a short report; read it before the next step.

## 0. Setup (first time only)

The user runs one installer from the extracted folder:

```
python install.py            # or ./install.sh on macOS/Linux, install.bat on Windows
```

The installer copies the skill into the detected agent folder(s) and checks Python packages plus Chromium.
ffmpeg must be installed separately (Windows: `winget install Gyan.FFmpeg`, macOS: `brew install ffmpeg`,
Linux: `sudo apt install ffmpeg`). Ask before installing anything system-wide.

If this skill is already installed but something is missing, the agent runs:

```
python "SKILL/scripts/setup.py" --check
python "SKILL/scripts/setup.py"
```

OpenCV is optional. If installed, subject detection uses face cascades; otherwise it uses a built-in
motion-centroid fallback with ffmpeg, Pillow and numpy.

## 1. Ask the user first

Before touching the video, ask all relevant questions in one go:

1. **How many clips?** [5]. Target length? [3–5 minutes]; for shorts use [30–60 seconds].
2. **Topic focus:** free text and/or a JSON file of `{name, keywords:[...]}` topics. [auto from transcript].
3. **Style:** read `SKILL/styles/index.json`; offer the ids in one line. [auto per clip].
4. **Aspect:** 16:9 or 9:16 shorts [16:9].
5. **Layout:** auto, pip, overlay, split video, video-left with graphic-right, video-right, full graphic.
   Default to `auto`: the skill detects the speaker and lets the story decide; PiP is not forced.
6. **PiP:** auto / on / off [auto]. If auto, use it only when the footage matters alongside the graphic.
7. **Subtitles:** yes/no [yes]; position [bottom], animation [pop], size, text colour, highlight colour, pill.
8. **Branding:** logo image? brand name? channel ID intro and end card? scrolling ticker? [none].
9. **Cut silent pauses and mistakes?** [yes / yes].
10. **Visibility:** Unlisted / Private / Public [Unlisted].
11. **Reference graphics?** Ask for images or a reference style file if the user wants a custom look.
12. **Rendering:** render all approved clips, or only stills for review? [render all].

If the user already answered some, ask only the rest. Do not render before the plan is approved.
If the user says "approved" in chat instead of exporting the HTML file, copy `WORK/clip_plan.json` to
`WORK/clip_plan_approved.json` and apply any changes they stated in the message. The user never needs to
run a script or upload the plan file.

## 2. Transcribe and clean the master

Recommended one-command path:

```
python "SKILL/scripts/run_pipeline.py" "VIDEO" --count 5 --min-duration 180 --max-duration 300 \
    --aspect 16:9 --layout auto --pip auto
```

For vertical shorts use `--aspect 9:16`. Add `--intro-outro --brand "Channel Name"` for channel ID intro
and end-card graphics. The pipeline creates `<video name>_studio` next to the video, transcribes with
portable faster-whisper, removes long pauses, detects the speaker position into `subject.json`, extracts
materials, proposes clips, writes an interactive `clip_plan.html`, then stops for approval.

Manual stage control:

```
python "SKILL/scripts/transcribe_portable.py" "VIDEO" --work WORK --lang en --model small.en
python "SKILL/scripts/cut.py" WORK --dry-run --style STYLE --captions yes
```

Read `WORK/transcript.txt` for retakes, false starts and explicit redo cues, then write `WORK/edits.json`:

```json
{ "remove": [ {"from": 41, "to": 58, "why": "first take of the intro"} ] }
```

`from`/`to` are word indices. Show the `mistake_cuts` list for approval when the user asked. Then run:

```
python "SKILL/scripts/cut.py" WORK --style STYLE --captions yes --height 1080
```

This writes `WORK/cut.mp4`, `WORK/transcript_edited.json` and `WORK/cut_plan.json`. The plan is later used
to remap source timestamps to the cleaned timeline.

## 3. Find materials inside the source

```
python "SKILL/scripts/extract_materials.py" WORK --keywords "value,money,goals" --clips
```

Writes `WORK/materials/`:

- `frames/` — sampled frames around beats, keyword moments and a time grid
- `contact.png` — view this before choosing graphics
- `palette.json` data inside `materials.json` — dominant colours from the source
- `quotes.json` data inside `materials.json` — quotable timed lines
- `clips/` — optional 3-second loops when `--clips` is used

Use these materials when choosing graphic types, colours, frame overlays and quote cards. During approval,
the agent should view `contact.png` and mention any strong visuals it found.

## 4. Reference / sample graphics (optional)

```
python "SKILL/scripts/extract_style.py" IMAGE [IMAGE ...] --work WORK --name "My Style" \
    [--base-style pop-info] [--logo LOGO.png]
```

The script copies images into `WORK/references`, samples dominant colours, infers light/dark, guesses shape
and type language, and writes:

- `WORK/style_profile.json`
- `WORK/custom_styles/<id>/style.json`, `base.js`, `style.md`
- `WORK/assets/logo.png` when `--logo` is used

You (the agent) should view the images and adjust `WORK/style_profile.json` if the automatic palette needs
tuning. The custom style is project-local: the installed skill folder is never modified.

## 5. Plan and approve clips

```
python "SKILL/scripts/plan_topics.py" WORK --count 5 --min-duration 180 --max-duration 300 \
    [--keywords "value,money,goals"] [--topics topics.json] [--style auto]
python "SKILL/scripts/make_plan_html.py" WORK
```

The planner proposes several graphic beats per clip, not just one. Open/serve `WORK/clip_plan.html`; the user
can enable/disable clips and edit source in/out, style, layout, visibility, PiP corner, graphic beats,
subtitle colour/position, brand name, ticker and metadata. Then export `clip_plan_approved.json`. Put that
file in `WORK` or pass its path with `--approved`.

`clip_plan.json` / `clip_plan_approved.json` fields:

```json
{
  "clips": [{
    "enabled": true,
    "slug": "01_value_secret",
    "title": "...", "hook": "...", "description": "...", "tags": [],
    "style": "warm-canvas", "visibility": "Unlisted", "aspect": "16:9",
    "pip_corner": "auto", "pip": "auto", "layout": "auto",
    "subtitle": {"position": "bottom", "size": 68, "color": "#ffffff",
                 "highlight": "#f2c14e", "bg": true, "align": "center",
                 "animation": "pop"},
    "ticker": {"enabled": false, "text": "", "position": "bottom", "speed": 70},
    "brand": "My Channel",
    "source_in": 958.0, "source_out": 1240.0,
    "target_duration": [180, 300],
    "beats": [{"t0": 12, "t1": 25, "anchor": "phrase in transcript",
               "type": "bubble_idea", "quote": "..."}]
  }]
}
```

## 6. Prepare every clip

```
python "SKILL/scripts/prepare_clips.py" WORK --plan WORK/clip_plan_approved.json
```

Creates a series folder next to `WORK` (or `--out-dir`), with one project per enabled clip. Each project
contains `cut.mp4`, `cut.wav`, `transcript_edited.*`, `beats.json`, `clip.json`, `metadata.txt`, `edit.json`,
`materials/`, `assets/logo.png` when supplied, and its style profile. Clip times are remapped through
`cut_plan.json`, so source ranges chosen from the original transcript remain correct after silence removal.

Before this step, `detect_subject.py` writes `WORK/subject.json`. For every clip, `prepare_clips.py` reads the
detected focus inside that source range and resolves `auto` layout/PiP/corner. Podcast/interview language
prefers split, heavy data beats prefer graphic-right, vertical clips prefer overlay when a subject is found,
and PiP is disabled when it would compete with a full graphic scene.

## 7. Universal story and review

`SKILL/scripts/universal_story.py` generates `story.js` for every project from the same script. It supports
these reusable graphic types:

`ladder`, `split`, `donut`, `graph`, `curve`, `flow`, `sail`, `bars`, `tabs`, `kinetic`, `lower_third`,
`callout`, `stat`, `quote`, `checklist`, `timeline`, `pyramid`, `funnel`, `cycle`, `matrix`, `compare`,
`map_path`, `podcast_split`, `logo_bug`, `crawler`, `bubble_idea`, `pop_info`, `wave`, `number_card`,
`creator_kinetic`, `creator_counter`, `creator_mockup`, `creator_wrong`, `creator_takeaway`,
`channel_intro`, `channel_outro`, `pop_speech`.

Transitions: `push`, `fade`, `whip`, `whipV`, `glitch`, `flash`, `iris`, `zoom`, `reveal`, `slide`,
`blur`, `pop`, `up`, `down`, `left`, `cut`. Subtitle animations: `pop`, `slam`, `slide-up`, `typewriter`,
`bounce`, `wave`, `glitch`, `none`.

Layouts:

- `auto` — resolved from topic, beat types, subject detection and aspect ratio
- `pip` — full video with a rounded PiP speaker window on graphic beats
- `overlay` — graphics over the full video
- `split` — two video panels side by side with graphic overlay; good for podcast-style clips
- `video-left` / `graphic-right` — speaker left, graphic panel right
- `video-right` — graphic panel left, speaker right
- `full` — full graphic scene with no video

Captions are drawn into the canvas from word timestamps with editable position, colours and animation,
so no ffmpeg/libass is required. Captions draw on top of graphics as well as plain footage. For 9:16,
the 1280×720 design canvas is rendered into a centered vertical video window over a subject-aware blurred
background, preserving the existing layouts and graphics without authoring a second script.

```
python "SKILL/scripts/universal_story.py" PROJECT
python "SKILL/scripts/render.py" PROJECT --check
python "SKILL/scripts/render.py" PROJECT --stills auto
```

Open `PROJECT/stills/contact.png`, look at it, and fix clipped text, overlaps or style problems by editing
`beats.json`, the subtitle/style fields in the approved plan, or `style_profile.json`, then regenerate.

## 8. Pop Info illustrated storyboard requests

If the user asks for a Pop Info-style animated explainer or supplies the full Pop Info reference file, load
`SKILL/references/pop-info-guide.md` before building.

Ask for the topic/script and word-level timing if missing. If the user only has audio, offer to transcribe.
Then create an HTML storyboard with 6–10 canvas panels, one per beat, with start/end, exact words, camera
move, transition from the previous beat and key sounds. List assumed facts/numbers below the grid. Wait for
approval before the full animation, then reuse the approved drawing code. Use the `pop_info`,
`pop_speech` and `bubble_idea` graphic types for clip-series videos that need this flavour.

## 9. Creator Motion Graphics requests

If the user supplies a Creator Motion Graphics reference or asks for that look, load
`SKILL/references/creator-motion-guide.md` before building. Ask for the exact script/topic and word-level
timing if missing, then produce an HTML storyboard with one panel per beat: exact words, camera move,
transition and sound cue. Do not invent facts or numbers. Wait for approval.

Use `creator_kinetic`, `creator_counter`, `creator_mockup`, `creator_wrong`, `creator_takeaway`,
`channel_intro` and `channel_outro` for clip series. Preserve the reference font pairs, near-black editing
room, glow/grid/vignette, slam typography, punch zoom, shake, highlighter swipes, hand-drawn marks,
rolling counters, whip/glitch/flash cuts and the supplied sound vocabulary when the user asks for a full
animation rather than a clip series.

## 10. Render the batch

```
python "SKILL/scripts/render_clips.py" SERIES --fps 60 --crf 18 --preset veryfast
```

Writes `PROJECT/final.mp4` (and `PROJECT/final_60fps.mp4` when `--fps 60`), updates
`SERIES/series_manifest.json` and creates `SERIES/youtube_upload_manifest.json`. 16:9 projects render
1920×1080; 9:16 projects render 1080×1920. Audio is normalized to about -14 LUFS. 60 fps is produced
from the native frame rate by frame duplication when needed.

To render only review stills for the whole series, use `--stills auto` and stop before the full render.

## 11. Publishing

If the agent has a YouTube/Zapier connector with upload actions, read `youtube_upload_manifest.json` and
upload each output with its title, description, tags and visibility. If only a connector is bound but no
action tools are available, leave the manifest ready and tell the user uploads were not performed.

## Fixing things later

- Wrong source range: edit `source_in`/`source_out` in the approved plan, re-run `prepare_clips.py` only.
- Graphic timing: edit `beats.json` in the project, re-run `universal_story.py`, then `render.py`.
- Subtitle position or colour: edit the approved plan's `subtitle` object, re-run `prepare_clips.py` and
  `universal_story.py`.
- Misheard caption: edit the word in `PROJECT/transcript_edited.json`, re-run `universal_story.py`.
- Style: edit `style_profile.json`, re-run `universal_story.py`; no transcription or cut is needed.
- Only one clip changed: render just that project with `render.py PROJECT`.

## Limits

- Best with 16:9 sources; other aspect ratios are center-cropped to the design canvas.
- 9:16 output uses a centered 16:9 story window over a subject-aware blurred background.
- Subject detection uses optional OpenCV face detection, otherwise a motion-centroid fallback.
- One continuous recording per source video; join clips first with ffmpeg if needed.
- ffmpeg 9.1 compatible: no `-filter_complex_script`, no libass caption filter.
