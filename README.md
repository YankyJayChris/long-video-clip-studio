# Long Video Clip Studio

A portable AI-agent skill that turns one long video into a batch of edited, captioned, styled clips.

It does the whole job with a universal set of scripts:

1. Transcribes the long video locally with Whisper.
2. Removes long silences and optional mistakes.
3. Mines the source video for frames, palettes, quotes and short loops.
4. Plans several graphic beats per clip from the topic/transcript.
5. Shows an interactive approval page for clips, timing, layout, style, subtitles, logo, ticker and metadata.
6. Extracts every clip from the cleaned master in the source-video folder.
7. Generates `story.js` for each clip from one universal script — no per-video coding.
8. Detects the speaker position and decides whether PiP, overlay, split-screen, graphic-right or full
   graphics fit the story.
9. Supports 37 reusable graphic types, Creator Motion Graphics and Pop Info scenes, 16 transitions and
   animated captions with logos and scrolling text.
10. Renders 1080p 16:9 or 1080×1920 9:16 MP4s and a YouTube upload manifest.

No paid APIs. Transcription, graphics and rendering all run locally.

## What is in the box

- `install.py` / `install.sh` / `install.bat` — the only script a human needs to run, once.
- `SKILL.md` — instructions the agent follows.
- `scripts/` — universal pipeline scripts, including subject detection.
- `engine/` and `styles/` — canvas renderer and built-in style engines.
- `assets/fonts/` — local fonts.
- `references/` — story guide, example, Pop Info and Creator Motion Graphics guides.
- `skill.json` — portable manifest for installers/other agents.

## Requirements

- Python 3.9+
- ffmpeg and ffprobe on PATH
- first-run Python packages: `faster-whisper`, `playwright`, `numpy`, `pillow`
- optional: `opencv-python-headless` improves speaker-position detection with face cascades

The agent can install Python packages with `scripts/setup.py`. ffmpeg must be installed by the user:

- Windows: `winget install Gyan.FFmpeg`
- macOS: `brew install ffmpeg`
- Linux: `sudo apt install ffmpeg`

The first transcription downloads a Whisper model once (about 0.5 GB for `small.en`).

## Install in any agent

Unzip the package, open a terminal in the extracted `long-video-clip-studio` folder and run exactly one command:

```bash
python install.py          # macOS/Linux: ./install.sh   Windows: install.bat
```

The installer copies the skill into the detected agent folder(s) and checks dependencies. You do not need
to run any other script. From then on, describe what you want in the agent chat and the agent runs the
pipeline internally.

### WorkBuddy

```text
~/.workbuddy-ai/skills/long-video-clip-studio/
```

Then say:

```text
Use long-video-clip-studio on "/path/to/long-video.mp4". Make 5 clips of 3–5 minutes.
```

### Claude Code

```text
~/.claude/skills/long-video-clip-studio/
```

### OpenCode

```text
~/.config/opencode/skills/long-video-clip-studio/
```

or the Claude-compatible path above.

### Cursor / Windsurf / other agents

Copy the folder into that agent's custom-instructions/skills directory, or attach `SKILL.md` as project
instructions. The scripts are plain Python and do not depend on WorkBuddy APIs.

### Windows paths

```text
C:\Users\<you>\.claude\skills\long-video-clip-studio\
C:\Users\<you>\.workbuddy-ai\skills\long-video-clip-studio\
```

## Share with classmates

1. Zip the whole `long-video-clip-studio` folder.
2. Send the ZIP and this README.
3. They unzip it anywhere and run one installer command: `python install.py`.
4. They install ffmpeg if the installer asks for it.
5. They open their agent and make a normal chat request. No other terminal commands are needed.

Do not rename or flatten the folder: `SKILL.md`, `scripts/`, `engine/` and `styles/` must stay together.

## Typical use

Just prompt the agent:

```text
Use long-video-clip-studio on "/path/to/long talk.mp4". Make 5 clips of 3–5 minutes, auto layout,
creator-motion-graphics style, with channel intro and end card.
```

For vertical shorts:

```text
Use long-video-clip-studio on "/path/to/long talk.mp4". Make 8 vertical 9:16 shorts of 30–60 seconds.
Let the skill decide PiP and layout from the speaker position and story.
```

The agent stops at `clip_plan.html` for approval. Say "approved" in chat, or make changes in the page and
export `clip_plan_approved.json`. The agent then prepares and renders everything.

Outputs are created in:

```text
<video folder>/<video name>_studio/                 transcript, cleaned master, plan, materials
<video folder>/<video name>_studio_clips/<slug>/    cut.mp4, story.js, final.mp4, metadata.txt
<video folder>/<video name>_studio_clips/series_manifest.json
<video folder>/<video name>_studio_clips/youtube_upload_manifest.json
```

## Layouts and captions

Layouts: `auto`, `pip`, `overlay`, `split`, `video-left`, `graphic-right`, `video-right`, `full`.
`auto` uses the transcript, graphic types and detected speaker position; PiP is optional and is not used
when it would hurt the story. `split` gives two video panels side by side for podcast-style clips.
9:16 exports place the 16:9 story window over a subject-aware blurred vertical background.

Subtitles are editable in the approval page: position, size, text colour, active-word highlight,
alignment, background pill, animation and custom x/y. Animation modes are `pop`, `slam`, `slide-up`,
`typewriter`, `bounce`, `wave`, `glitch` and `none`. Captions are canvas-burned and draw over both
footage and graphics.

## Graphics library

`ladder`, `split`, `donut`, `graph`, `curve`, `flow`, `sail`, `bars`, `tabs`, `kinetic`, `lower_third`,
`callout`, `stat`, `quote`, `checklist`, `timeline`, `pyramid`, `funnel`, `cycle`, `matrix`, `compare`,
`map_path`, `podcast_split`, `logo_bug`, `crawler`, `bubble_idea`, `pop_info`, `wave`, `number_card`,
`creator_kinetic`, `creator_counter`, `creator_mockup`, `creator_wrong`, `creator_takeaway`,
`channel_intro`, `channel_outro`, `pop_speech`.

Transitions: `push`, `fade`, `whip`, `whipV`, `glitch`, `flash`, `iris`, `zoom`, `reveal`, `slide`,
`blur`, `pop`, `up`, `down`, `left`, `cut`.

## Reference graphics and logos

```bash
python scripts/extract_style.py image1.png image2.jpg --work WORK --name "My Style" --logo logo.png
```

The skill samples colours, infers light/dark, writes `style_profile.json`, creates a project-local custom
style and copies the logo for use in lower-thirds, logo bugs and podcast layouts.

For the Nafay 3D **Pop Info** illustrated style, read `references/pop-info-guide.md`. For the supplied
**Creator Motion Graphics** reference, read `references/creator-motion-guide.md`. Both workflows ask for the
topic and word-level timing if missing, create a storyboard first and wait for approval.

## Built-in styles

`warm-canvas`, `creator-motion-graphics`, `clean-tech`, `software-walkthrough`, `data-story`,
`chalk-talk`, `pop-info`. The clip planner can auto-select per clip; the approval page can override it.

## Notes

- 16:9 sources are best; other ratios are center-cropped to the design canvas.
- 9:16 uses a centered 16:9 story window over a blurred, subject-aware background.
- Speaker detection uses OpenCV if available; otherwise it falls back to motion centroids.
- Captions are burned into the canvas, not through ffmpeg subtitles.
- A 3–5 minute clip on a laptop can take several minutes to render.
- The first Whisper run takes longest because of the model download.

Made to be shared, copied and installed anywhere.
