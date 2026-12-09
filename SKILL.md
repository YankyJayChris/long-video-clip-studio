---
name: long-video-clip-studio
description: Turn one long video/audio file OR a whole library of many videos into multiple short, styled clips or 9:16 shorts. Multi-source library mode indexes every source, matches passages by theme across all videos, and assembles mixed-source videos with editable segments. Supports audio-only inputs, speaker detection, optional PiP, animated captions, logos, scrolling text, Creator Motion Graphics, Pop Info scenes and background music. All project files stay in the user's chosen folder (Desktop/Documents), never in system skill directories.
---

# Long Video Clip Studio

Portable skill for turning a long video OR audio file into a batch of short videos or vertical shorts. It is a superset of
the original `ai-video-editor`: the old single-video workflow still works, and the clip-studio workflow adds
topic planning, an interactive approval plan, source-material mining, subject-position detection, AI layout
and PiP decisions, animated captions, Creator Motion Graphics and Pop Info scenes, 9:16 output, reference-image
styles, batch rendering, **audio-only support**, **background music**, and **auto logo detection**.

**NEW FEATURES:**
- **Audio-only mode**: Process MP3, WAV, M4A, AAC, OGG, FLAC files and generate graphics-only videos
- **Background music**: Add background music tracks at adjustable volume
- **Auto logo detection**: Automatically finds and uses logo.png, logo.jpg, logo.svg, etc. in project folder
- **Content intelligence**: Extracts real numbers, comparisons, lists, questions and quotes from the transcript so graphics use source content instead of placeholders
- **Automatic visual QA**: Flags short/overlapping beats, overlong headlines and blank frames before rendering
- **Stutter cleanup**: Optional detection of repeated words, filled pauses and false starts
- **Music ducking**: Background music is ducked under the voice automatically
- **Project folder management**: Keep all files in user's project folder, not system directories
- **Multi-source library mode**: Ingest many videos/audio files, match ideas across them by theme, and assemble mixed-source videos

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

## 0.1 Project Folder Setup (IMPORTANT)

**Always create a project folder in Desktop or Documents, NOT in system directories like ~/.workbuddy-ai/skills/, ~/.claude/skills/, or ~/.config/opencode/skills/.**

Interactive setup:
```
python "SKILL/scripts/setup_project.py" --interactive
```

Or specify details:
```
python "SKILL/scripts/setup_project.py" --name "my-video-project" --location ~/Desktop --video "/path/to/video.mp4"
```

This creates a proper project structure:
```
my-video-project/
├── source/          # Place original video/audio files here
├── output/          # Rendered clips go here
├── assets/          # Logo, background music, images
├── references/      # Reference images for custom styles
└── project.json     # Project metadata
```

**Logo Detection**: Place `logo.png`, `logo.jpg`, `logo.svg`, etc. in the `assets/` folder or project root. The skill will auto-detect and use it.

**Background Music**: Place music files (MP3, WAV, etc.) in the `assets/` folder and reference them with `--background-music`.

## 0.2 Multi-source library mode

Use this when the user supplies many videos/audio files and wants clips whose content can come from any of them.

Create the library project first:
```
python "SKILL/scripts/setup_project.py" --name "my-library" --location ~/Desktop --sources-dir "/path/to/videos"
```
Or let the pipeline create it:
```
python "SKILL/scripts/run_library_pipeline.py" --sources-dir "/path/to/videos" \
    --work ~/Desktop/my-library --theme "motivational videos about discipline" \
    --count 10 --min-duration 180 --max-duration 300 --max-sources 3
```
`--sources` accepts individual files and `--sources-manifest` accepts a JSON list of paths. Each source gets its own work folder under `<library>/sources/<source_id>/`; nothing is written into the installed skill.

The library pipeline transcribes and cleans every source, extracts insights, builds `<library>/content_index.json` of timed idea windows, proposes cross-source videos, writes `<library>/clip_plan.html`, and stops for approval. With `--approved PATH --render` it assembles and renders the approved plan.

## 1. Ask the user first

Before touching the video, ask all relevant questions in one go:

1. **Project folder location:** Where should the project be created? [Desktop or Documents]
2. **Input type:** Video or audio-only file?
3. **How many clips?** [5]. Target length? [3–5 minutes]; for shorts use [30–60 seconds].
4. **Topic focus:** free text and/or a JSON file of `{name, keywords:[...]}` topics. [auto from transcript].
5. **Style:** read `SKILL/styles/index.json`; offer the ids in one line. [auto per clip].
6. **Aspect:** 16:9 or 9:16 shorts [16:9].
7. **Layout:** auto, pip, overlay, split video, video-left with graphic-right, video-right, full graphic.
   Default to `auto`: the skill detects the speaker and lets the story decide; PiP is not forced.
8. **PiP:** auto / on / off [auto]. If auto, use it only when the footage matters alongside the graphic.
9. **Subtitles:** yes/no [yes]; position [bottom], animation [pop], size, text colour, highlight colour, pill.
10. **Branding:** logo image? brand name? channel ID intro and end card? scrolling ticker? [auto-detect logo.png]
11. **Background music:** music file path? volume? [none / 15%]. Music is ducked under speech.
12. **Cut silent pauses, stutters and mistakes?** [yes / yes / yes].
13. **Visibility:** Unlisted / Private / Public [Unlisted].
14. **Reference graphics?** Ask for images or a reference style file if the user wants a custom look.
15. **Rendering:** render all approved clips, or only stills for review? [render all].
16. **Source mode:** single video/audio, or multi-source library? For library mode also ask for the theme and the maximum number of sources per video [3].

If the user already answered some, ask only the rest. Do not render before the plan is approved.
If the user says "approved" in chat instead of exporting the HTML file, copy `WORK/clip_plan.json` to
`WORK/clip_plan_approved.json` and apply any changes they stated in the message. The user never needs to
run a script or upload the plan file.

## 2. Transcribe and clean the master

**Audio-only mode**: The pipeline automatically detects audio files (.mp3, .wav, .m4a, .aac, .ogg, .flac) and creates a silent colored video for the graphics engine. No video footage is needed.

Recommended one-command path:

```
python "SKILL/scripts/run_pipeline.py" "VIDEO_OR_AUDIO" --count 5 --min-duration 180 --max-duration 300 \
    --aspect 16:9 --layout auto --pip auto [--background-music "path/to/music.mp3" --music-volume 0.15]
```

For audio-only files, add `--audio-only` or the pipeline will auto-detect based on file extension.

For many sources, use the library orchestrator instead:
```
python "SKILL/scripts/run_library_pipeline.py" --sources-dir "/path/to/videos" \
    --work "/path/to/library" --theme "inspirational and motivational" \
    --count 10 --min-duration 180 --max-duration 300 --max-sources 3
```
It creates one work folder per source and a global `content_index.json` before planning.

For vertical shorts use `--aspect 9:16`. Add `--intro-outro --brand "Channel Name"` for channel ID intro
and end-card graphics. The pipeline creates `<video name>_studio` next to the video, transcribes with
portable faster-whisper, removes long pauses, detects the speaker position (video only) into `subject.json`, 
extracts materials, proposes clips, writes an interactive `clip_plan.html`, then stops for approval.

**Background music**: Use `--background-music "/path/to/music.mp3"` and `--music-volume 0.15` (15% volume) to add background music. Music is ducked under speech by default. Add `--auto-stutter` to remove repeated words, filled pauses and false starts. The pipeline writes `WORK/insights.json` with real numbers, comparisons, lists, questions and quotes from the transcript, and the planner attaches them to graphic beats.

**Logo**: Place logo.png, logo.jpg, logo.svg, or logo.gif in the project folder or assets/ subdirectory for auto-detection.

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

This writes `WORK/cut.mp4`, `WORK/transcript_edited.json`, `WORK/cut_plan.json` and `WORK/letterbox.json`.
`cut.py` samples several frames for persistent black borders and crops baked-in letterbox/pillarbox padding
before scaling, so archival 4:3-in-16:9 sources become full-frame footage instead of black side bars. The
plan is later used to remap source timestamps to the cleaned timeline.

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
               "type": "bubble_idea", "quote": "..."}],
    "segments": [
      {"order": 1, "source_id": "talk_001", "source_in": 95.0, "source_out": 118.0,
       "why_matched": "matched: discipline, habits", "text": "..."}
    ]
  }]
}
```
Library plans also include top-level `"mode": "library"`, `"time_base": "cleaned"`, and a `sources` map. Single-source plans keep working unchanged.


## 6. Prepare every clip

```
python "SKILL/scripts/prepare_clips.py" WORK --plan WORK/clip_plan_approved.json
```

Creates a series folder next to `WORK` (or `--out-dir`), with one project per enabled clip. Each project
contains `cut.mp4`, `cut.wav`, `transcript_edited.*`, `beats.json`, `clip.json`, `metadata.txt`, `edit.json`,
`materials/`, `assets/logo.png` when supplied, and its style profile. Clip times are remapped through
`cut_plan.json`, so source ranges chosen from the original transcript remain correct after silence removal.

For library plans, `prepare_clips.py` detects the plan's `segments`, extracts each segment from its own source's cleaned master, remaps original times if needed, normalizes resolution/fps/audio, concatenates them into one `cut.mp4`, and writes a final relative transcript plus absolute-time beats.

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

**Professional compositing contract (default for all styles):**

- Footage is the story. In every layout except `full`, cover-fit the source video around the detected subject and keep at least 60% of the frame visible. Never repaint the whole canvas black or cover the frame with an opaque card.
- Source frames are decoded with `force_original_aspect_ratio=increase`, never stretched. `FOOTAGE.draw()` then cover-crops around `subject_focus`; no letterboxing or black bars.
- One focal point per frame. Max 2 text lines, inside the middle 80% of the frame. Use a translucent shade or small glass card for contrast, not a full-frame black background.
- Subtitles are word-timed and are the default text layer. Decorative overlay text is off by default.
- A statement overlay appears only if the approved plan supplies a complete, meaningful `statement` on the beat. Arbitrary transcript chunks are never turned into graphics. If no statement is supplied, the frame is footage + subtitles only.
- Graphic beats are short: 2–6.5 seconds. `prepare_clips.py` places an editorial beat only when its anchor is found in the spoken transcript at or after the previous beat. Unmatched anchors are discarded, never given arbitrary time ranges. Beats never overlap and leave at least 0.5 seconds between windows.
- Motion uses ease-out entrances, small overshoot and quick settles. Use hard cuts and fades by default; limit whip/glitch/flash to deliberate full-graphic moments.
- Captions are capped at 2 lines and about 40 characters per line, with a dark stroke/pill. They sit above ticker/platform UI and never cover eyes or mouths.

Captions are drawn into the canvas from word timestamps with editable position, colours and animation,
so no ffmpeg/libass is required. Captions draw on top of graphics as well as plain footage. For 9:16,
the story uses a native 720×1280 portrait design space: the speaker occupies a top video band and the
graphic scenes fill the lower panel. Graphics fit the vertical frame instead of being cropped out of a
landscape canvas.

```
python "SKILL/scripts/universal_story.py" PROJECT
python "SKILL/scripts/render.py" PROJECT --check
python "SKILL/scripts/render.py" PROJECT --stills auto
```

Open `PROJECT/stills/contact.png`, look at it, and fix clipped text, overlaps or style problems by editing
`beats.json`, the subtitle/style fields in the approved plan, or `style_profile.json`, then regenerate.
Run `python "SKILL/scripts/verify_visuals.py" PROJECT [--stills]` to write `visual_qa.json`. It flags short
beats, overlaps, overlong headlines, blank frames and content concentrated at the frame edge. Warnings are
advisory and never block a render. The end-to-end pipeline runs this check automatically unless `--skip-qa`
is passed.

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
`channel_intro` and `channel_outro` for clip series. For clip series, the engine's creator beats are
**footage overlays**: translucent shade, short word bursts, glass cards and light transitions; at least
60% of the source video remains visible. A word burst is allowed only when it is a deliberate, complete
`statement` approved in the plan; never slice random caption words into pseudo-quotes. If the user says the
overlay text is meaningless or redundant with subtitles, set no statements: the result is footage + subtitles
only. Preserve the reference font pairs, slam typography, one yellow highlight word, highlighter swipes,
hand-drawn marks and rolling counters for real full-graphic scenes. Reserve the near-black editing room,
glow/grid/vignette, punch zoom, shake and whip/glitch/flash cuts for explicit full-graphic scenes or a
user-supplied reference that requires them.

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

- Works with any source aspect ratio. Frames are cover-fitted around the detected subject; non-16:9 sources are cropped, never stretched or pillarboxed.
- 9:16 uses a native portrait design space with a subject-aware video band and graphics below.
- Subject detection uses optional OpenCV face detection, otherwise a motion-centroid fallback.
- Multi-source library mode joins selected passages from many recordings automatically; single-video mode still expects one continuous recording per source.
- ffmpeg 9.1 compatible: no `-filter_complex_script`, no libass caption filter.
