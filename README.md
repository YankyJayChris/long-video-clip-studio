# Long Video Clip Studio

A portable AI-agent skill that turns one long video **or audio file** into a batch of edited, captioned, styled clips.

**NEW in this version:**
- 🎵 **Audio-only support**: Process MP3, WAV, M4A, AAC, OGG, FLAC and generate graphics-only videos
- 🎼 **Background music**: Add background music tracks at adjustable volume
- 🎨 **Auto logo detection**: Automatically finds logo.png/jpg/svg in your project folder
- ✨ **Content intelligence**: Graphics use real numbers, comparisons, lists and quotes from the transcript
- 🔍 **Visual QA**: Checks short beats, overlaps, clipped headlines, blank frames and black-heavy/footage-hidden frames
- 🎬 **Footage-first compositing**: Cover-fit scaling, translucent overlays, short 2–6.5s word-timed graphic beats and readable two-line captions
- 🚫 **No meaningless overlays**: Random word fragments are never turned into graphics; overlays appear only when the plan supplies a deliberate statement, otherwise footage + subtitles only
- 🧱 **Black-bar cleanup**: Detects and crops baked-in letterbox/pillarbox padding before scaling
- 🧹 **Stutter cleanup**: Optional removal of repeated words, filled pauses and false starts
- 📁 **Smart project structure**: All files stay in your project folder (Desktop/Documents), not buried in system directories
- 🗂️ **Multi-source library mode**: Feed in many videos and create clips that mix matching passages from all of them

It does the whole job with a universal set of scripts:

1. Transcribes the long video locally with Whisper.
2. Removes long silences and optional mistakes.
3. Mines the source video for frames, palettes, quotes and short loops.
4. Plans short beat windows (max 6.5s each) from the topic/transcript, then remaps them to exact spoken word times. No overlay text is generated unless the approved plan supplies a deliberate `statement`.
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

To verify an installation, run `python scripts/selftest.py`. It builds a tiny synthetic source and checks
the full 16:9 and 9:16 pipeline without needing a real video or network access.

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

**First, create a project folder (recommended):**

```bash
python scripts/setup_project.py --interactive
```

This creates a proper structure in Desktop or Documents with folders for source files, output, assets (logos, music), and references.

Then prompt the agent:

```text
Use long-video-clip-studio on "/path/to/long talk.mp4" (or audio.mp3). Make 5 clips of 3–5 minutes, auto layout,
creator-motion-graphics style, with channel intro and end card. Add background music from assets/music.mp3.
```

For vertical shorts:

```text
Use long-video-clip-studio on "/path/to/long talk.mp4". Make 8 vertical 9:16 shorts of 30–60 seconds.
Let the skill decide PiP and layout from the speaker position and story.
```

For audio-only (podcast, interview audio, music commentary):

```text
Use long-video-clip-studio on "podcast-episode.mp3". Make 10 clips of 2-3 minutes with graphics only.
Add my logo from assets/logo.png and background music at 10% volume.
```

The agent stops at `clip_plan.html` for approval. Say "approved" in chat, or make changes in the page and
export `clip_plan_approved.json`. The agent then prepares and renders everything.

## Multi-source library mode

Use this when you have many separate videos and want one or more videos assembled from matching passages
across all of them.

```text
Use long-video-clip-studio in library mode on all videos in "/path/to/videos".
Make 10 motivational videos of 3–5 minutes. Mix at most 3 sources per video.
Theme: inspirational videos about discipline, failure and success.
```

Or from the agent, in one line:

```bash
python scripts/run_library_pipeline.py --sources-dir "/path/to/videos" \
  --work "$HOME/Desktop/my-library" --theme "motivational videos about discipline" \
  --count 10 --min-duration 180 --max-duration 300 --max-sources 3
```

The skill:

1. gives each source its own workspace under `<library>/sources/`;
2. transcribes and cleans every source;
3. builds `<library>/content_index.json` with timed idea windows;
4. matches windows to your theme across all sources;
5. writes `clip_plan.html` with editable source segments, in/out times, match reasons and swap buttons;
6. assembles each approved video from its segments before applying the existing graphics engine.

You can also create the library folder first:

```bash
python scripts/setup_project.py --name "my-library" --location ~/Desktop \
  --videos "talk1.mp4" "talk2.mp4" "talk3.mp4"
```

**Project outputs** (all stay in your project folder):

```text
<project>/source/<video name>_studio/              transcript, cleaned master, plan, materials
<project>/output/<video name>_clips/<slug>/        cut.mp4, story.js, final.mp4, metadata.txt
<project>/output/<video name>_clips/series_manifest.json
<project>/output/<video name>_clips/youtube_upload_manifest.json

# Library mode
<library>/sources/<source id>/                      per-source transcript and cleaned master
<library>/content_index.json                        all timed idea windows and match scores
<library>/clip_plan.html                            editable multi-segment approval page
<library>/output/<library name>_clips/<slug>/       assembled cut.mp4, story.js, final.mp4
<library>/output/<library name>_clips/youtube_upload_manifest.json
```

**Logo**: Place `logo.png`, `logo.jpg`, or `logo.svg` in `<project>/assets/` or project root - it's auto-detected.

**Background music**: Place music files in `<project>/assets/` and reference with `--background-music assets/music.mp3 --music-volume 0.15`

## Layouts and captions

Layouts: `auto`, `pip`, `overlay`, `split`, `video-left`, `graphic-right`, `video-right`, `full`.
`auto` uses the transcript, graphic types and detected speaker position; PiP is optional and is not used
when it would hurt the story. `split` gives two video panels side by side for podcast-style clips.
9:16 exports use a native portrait design space: the speaker fills a top video band and graphics fill
the lower panel, so scenes fit the vertical frame rather than being cropped from a landscape canvas.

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
topic and word-level timing if missing, create a storyboard first and wait for approval. In clip-series mode
Creator graphics are footage overlays, not full-frame near-black scenes: the source video stays visible and
text changes every 1.5–2.5 seconds.

## Built-in styles

`warm-canvas`, `creator-motion-graphics`, `clean-tech`, `software-walkthrough`, `data-story`,
`chalk-talk`, `pop-info`. The clip planner can auto-select per clip; the approval page can override it.

## Notes

- Any source aspect ratio works: frames are cover-fitted around the detected subject, never stretched or pillarboxed.
- 9:16 uses a native portrait design space with a subject-aware video band and graphics below.
- **Audio-only mode**: Automatically detected for .mp3, .wav, .m4a, .aac, .ogg, .flac files. Creates graphics-only videos with colored backgrounds.
- Speaker detection uses OpenCV if available; otherwise it falls back to motion centroids. Skipped for audio-only.
- Captions are burned into the canvas, not through ffmpeg subtitles.
- A 3–5 minute clip on a laptop can take several minutes to render.
- The first Whisper run takes longest because of the model download.
- **Background music**: Loops automatically, mixes at specified volume (default 15%) and is ducked under speech.
- **Library segment times**: In multi-source plans, source in/out values are on each source's cleaned master so segment order and cuts stay exact.
- **Logo detection**: Checks project folder and assets/ for logo.png, logo.jpg, logo.svg, logo.gif (case-insensitive).

## Audio-Only Workflow

Process podcast audio, interviews, or any audio file:

1. **Setup project**: `python scripts/setup_project.py --video "podcast.mp3"`
2. **Place logo**: Copy to `<project>/assets/logo.png`
3. **Add music**: Copy to `<project>/assets/background.mp3`
4. **Run pipeline**: 
   ```bash
   python scripts/run_pipeline.py "<project>/source/podcast.mp3" \
       --work "<project>/output" \
       --audio-only \
       --background-music "<project>/assets/background.mp3" \
       --music-volume 0.1 \
       --count 10 \
       --min-duration 120 \
       --max-duration 180
   ```
5. The pipeline creates a silent colored video internally and generates graphics-only clips with your audio.

Made to be shared, copied and installed anywhere.
