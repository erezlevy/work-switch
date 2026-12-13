# work-switch

A Claude Code skill that turns a photo and a few answers into a short 3D video announcing your job change: a voxel
you walks from your old company's neon sign to the new one's, carrying Clawd (Claude Code's mascot) or a moving
box, with a voice-over, music, captions and an end card. Made for the LinkedIn feed (4:5) or Reels and Stories (9:16).

Everything runs on your machine: Blender renders the scene headless, [Kokoro](https://github.com/thewh1teagle/kokoro-onnx)
speaks the lines, ffmpeg does the rest. Your photo is only read by Claude to describe your look; it isn't uploaded
anywhere by the skill.

## Install

```bash
git clone https://github.com/erezlevy/work-switch.git
cp -r work-switch/skills/work-switch ~/.claude/skills/        # for all your projects
# or: cp -r work-switch/skills/work-switch .claude/skills/    # for one project
```

Then in Claude Code: `/work-switch`, or just ask for a video announcing your new job.

**Use Opus** (`/model opus`) for best results: the skill reads your photo to build your character and judges the
previews by eye.

## What it needs

The skill checks these first and tells you how to install whatever is missing (it asks before installing):

- Blender 4.2 or newer
- ffmpeg with libass (the Homebrew, apt and gyan.dev builds have it)
- Python 3.10+ with `kokoro-onnx soundfile numpy scipy`
- The Kokoro voice model (~340 MB, downloaded to `~/.cache/work-switch`)
- Optional: [whisper.cpp](https://github.com/ggml-org/whisper.cpp) to check the voice-over is pronounced right

## How it goes

1. Preflight checks the tools.
2. A short interview: your name, old and new company, years, new role, Clawd or the box, an optional side-quest
   stop (a side project of yours), format, background colours, music (built in, your own track, or none), voice.
   Claude drafts the five lines; you approve them.
3. You share a photo; Claude describes you as a voxel character (hair, beard, glasses, outfit, accessories).
4. Logos come from Wikipedia or the company's site, built as 3D neon signs.
5. Voice-over, timeline and music (an original synthesized trance bed or your track, its drop on the big moment).
6. A preview sheet in a few minutes, a half-size draft in minutes, then the final render (about an hour for 35 s).
7. Captions and the end card are burned in, loudness set for social feeds, and the result checked.

## Notes

- Company logos are trademarks of their owners; the skill uses them for your own career announcement.
- Clawd is Claude Code's mascot, rebuilt here from its terminal sprite.
- Captions use [Fredoka](https://github.com/hafontia/Fredoka-One) (SIL Open Font License, included).

## License

MIT, see [LICENSE](LICENSE). The bundled font is under the SIL Open Font License (`skills/work-switch/assets/fonts/OFL.txt`).
