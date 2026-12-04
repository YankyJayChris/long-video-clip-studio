# Pop Info illustrated-explainer guide

Use this when the user asks for the Nafay 3D Style Library **Pop Info** look, or provides a reference animation
like the complete Pop Info HTML file. Treat the supplied file as ground truth for look, motion and sound.
The built-in engine is `styles/pop-info/base.js`; this note is the compact contract for adapting it.

## Before building anything

Ask for two things if they are missing:

1. **Topic or script.** Never build with "no topic yet".
2. **Word-level SRT or word timestamps.** If the user only has audio, offer to transcribe it into word timings.

If timing is line-level only, spread each line's words across its span in proportion to word length.
Duration should be the last word end plus about 1.2 seconds. Do not invent unverified facts or numbers;
ask if a number matters.

## Storyboard first

Before the full animation, create one HTML storyboard page with a grid of 6–10 canvas panels, one per beat.
Each panel must be drawn with the Pop Info helpers and finishing pass so the still already looks finished.
Under each panel show:

- beat number, start and end time
- exact on-screen words
- camera move or emphasis
- how it enters from the previous beat (continuation or named cut)
- key sounds

Below the grid, list every assumed fact or number. Wait for approval, then reuse the approved drawing code
in the full animation.

## Style contract

- Flat vector art drawn entirely in canvas paths. No images, no outlines, one flat shadow tone per object.
- Work in the 680×383 design space and let `renderAt()` scale it. Crisp at any size; readable on phones.
- Keep the reference player, `CM`, `SFX`, `window.seek(t)`, `window.DURATION`, `window.scoreSound` and
  `window.SFX`. Keep the "Load voiceover" button working.
- Fonts: Fredoka 500–700, loaded before the first draw.
- Main number at 21 px or more in design space, labels at 11 px or more, titles at 26 px or more.
- Every frame is a pure function of `t`. Use `CM.rng(seed)` and `CM.noise1(seed)`; never `Math.random`.
- Static layer caching is fine. Every frame should render well under 50 ms.

## Palette

- Sage wall `#D7DCCB`, warm floor `#C4B79D`
- Warm accents `#E07A5F`, `#F2CC8F`, `#81B29A`, `#6C9BB8`
- Deep teal idea bubble `#2F6F73`
- Coral alerts/signs `#E85D4A`
- Sunny yellow tags/iris/sparkles `#FFD86B`
- Text: white or deep teal

## Staging and motion

One scene per idea:

1. Teal iris opens with a yellow ring.
2. Background shelves/scene slide in from both sides.
3. One character pops up and reacts with a strong simple emotion: eyebrows, mouth, blinks, sweat drop, sigh.
4. The idea appears in a teal bubble with a friendly mascot/icon, a number that counts up with an eased curve,
   and a small pill tag.
5. Dotted path draws while the journey is described; a pin drops on the destination.
6. Camera makes one slow push toward the point of interest.
7. Iris closes on the takeaway.

Use `prog()`, `popS()`, `wobble()`, `blink()`, the easings, `rr()`, dust, `drawWipe()`, the parallax split
between background and foreground, and `explainer()` as the compositor. Change the story, words and props;
do not change the medium. Never reuse the reference's milk-store story unless the user asks for it.

## Sound

Soft, toy-like and sparse:

- rounded pops for bubbles, tags and pin
- little sine bloops for reactions
- wooden taps for landings, counters and path dots
- airy whooshes for iris and slides
- one breathy sigh

No chimes, bells, pings or sparkle sounds. When voiceover is loaded, the player calls
`SFX.live(..., { voiceover: true })`, which lowers music and plays sounds marked `soft` at about 55%.
Mark taps, counter ticks and path dots `soft: true`; keep pops for bubble, tag and pin.

## Rendering

Open the HTML in headless Chrome, call `window.seek(i / 30)` for every frame, capture the canvas and pipe
frames into ffmpeg. Render effects with:

```js
SFX.render(window.scoreSound, window.DURATION, 48000, { voiceover: false })
```

With a voiceover, render effects with `{ voiceover: true }` and mix them under the user's audio.
