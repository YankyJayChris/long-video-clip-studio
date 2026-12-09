# Creator Motion Graphics illustrated-kinetic guide

Use this when the user asks for the Nafay 3D Style Library **Creator Motion Graphics** look, or supplies the
complete Creator Motion Graphics reference file. Treat that file as ground truth for look, motion and sound.
The built-in engine is `styles/creator-motion-graphics/base.js`; this note is the compact contract for
adapting it.

**Clip-series override (footage first).** The full reference is a pure full-graphic short-form style. The
clip-studio render path is different: it must keep the original footage dominant. In any layout other than
`full`, never paint an opaque near-black frame. Keep at least 60% of the frame showing cover-fitted source
video; use a translucent top/bottom shade or small glass card for contrast. Max 6.5 seconds per graphic
beat. Each beat must be anchored to the exact spoken words; if a planned anchor cannot be found in the
transcript, drop it instead of assigning an arbitrary time range. Never slice caption words into random
overlay statements like “FACT YOU MIGHT”. An overlay statement must be a complete, deliberate sentence
supplied in the approved plan; otherwise draw no overlay and let the footage plus subtitles carry the clip.
A static full-frame statement is a failure, not a style choice.

## Before building anything

Ask for:

1. **Topic or script.** Never build with "no topic yet".
2. **Word-level timing.** Ask for a word-level SRT or word timestamps. If the user only has audio, offer to
   transcribe it into word timings.

If timing is line-level only, spread words across the line span in proportion to word length. Duration is
the last word end plus about 1.2 seconds. Build the timeline from these times. Every on-screen word slams
in at the start of its spoken word, within 0.03 s. Show 2–6 key words per sentence, not the full transcript.
Cut only at idea boundaries, never mid-word.

## Storyboard first

Before the full build, create one HTML page with a grid of 6–10 canvas panels, one per beat. Draw each panel
with the reference's own helpers and finishing pass so the still already looks finished. Under each panel
list beat number, start/end, exact on-screen words, camera move or emphasis, transition from the previous
beat, and key sounds. Below the grid list assumed facts/numbers. Wait for approval, then reuse the approved
drawing code.

## Style contract

- Keep the page, player, `CM` and `SFX` blocks unchanged.
- Keep `window.seek(t)`, `window.DURATION`, `window.scoreSound` and `window.SFX` exposed.
- Load Anton, Instrument Serif italic and Inter before the first draw.
- Footage-first: source video fills the frame via cover-fit; a translucent shade/panel provides contrast. The near-black editing-room surface is reserved for explicit `full` graphic scenes.
- Run `background()` and `finishing()` only when the layout is `full`; otherwise they must not cover the A-roll.
- Every frame is a pure function of `t`; use `CM.rng(seed)` and `CM.noise1(seed)`, never `Math.random`.
- At 1280×720: statement text 80 px+, labels the story depends on 28 px+, key numbers 120 px+.
- Keep frames well under 50 ms. Fill the frame; phone readable.

## Type and colour

- Anton caps for statements, 80–220 px.
- Instrument Serif italic in yellow for one soft/emotional phrase.
- Inter for labels and small supporting lines.
- At most one yellow word per line; green only for money/growth numbers; red only for the wrong idea.

## Motion language

- Words slam in one at a time, large and blurred, settling with an expo ease.
- Cards, chips and pills pop with overshoot.
- Mockups swing in with `drawYaw()` 3D tilt or slide up from below.
- Emphasis: punch zoom and shake on hardest words; yellow highlighter swipe that turns the word dark;
  hand-drawn circle and arrow; red strike-through; stamp for flat rejection.
- Numbers: rolling green counter with glow. On lock: boom, white flash, light leak, spark streaks.
- Proof shots: code-drawn generic browser pages, phone chats, dashboards and cards with invented names.
  Label illustrative figures as examples. No real logos, brands, people, receipts or messages.
- Scene changes are hard cuts or short fades for clip-series overlays. Whip/glitch/flash are reserved for explicit full-graphic scenes and must never hide a weak cut.
- Chrome: small topic label top-left; STEP pill only for real sequences.
- Hook lands under 2 seconds; something new every 0.5–1.5 seconds in full-graphic scenes, or every 1.5–2.5 seconds over footage; takeaway holds about 1.5–2 seconds.

## Sound

- Low drone and riser into the first big word; half-time beat under body; tape stop on the wrong idea;
  beat back for the takeaway.
- Word slams → `slam`; pills/chips/cards → `pop`; cuts → `whoosh`, `glitch` or flash `slam`;
  highlighter/hand marks → `marker`; strike → `strike`; typing → `keys`; sent message → `send`;
  incoming → `ping`; clicks → `click`; counters → `tick` only when number changes, max 12/s;
  big number lock → `boom` + `slam` + `shimmer`; rejection → `stamp`.
- Voiceover mix uses `SFX.live(..., { voiceover: true })`; mark small sounds `soft: true`.
- Keep booms for 2–3 biggest moments, no riser over speech, no drone under speech.
- Sound score reads the same timeline as the picture.

## Rendering

Open the HTML in headless Chrome, call `window.seek(i / 30)` for every frame, capture the canvas, pipe frames
to ffmpeg. Render effects with:

```js
SFX.render(window.scoreSound, window.DURATION, 48000, { voiceover: false })
```

With narration, render effects with `{ voiceover: true }` and mix under the user's audio.
