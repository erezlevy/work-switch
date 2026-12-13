# work-switch

A Claude Code skill that turns a photo and a few answers into a short 3D video announcing your job change: a voxel
you walks from your old company's neon sign to the new one's, carrying Clawd (Claude Code's mascot) or a moving
box, with a voice-over, music, captions and an end card. Made for the LinkedIn feed (4:5) or Reels and Stories (9:16).

Everything runs on your machine: Blender renders the scene headless, [Kokoro](https://github.com/thewh1teagle/kokoro-onnx)
speaks the lines, ffmpeg does the rest. Your photo is only read by Claude to describe your look; it isn't uploaded
anywhere by the skill.

## Install

**Claude Code plugin (recommended).** In a Claude Code session:

```
/plugin install work-switch --marketplace erezlevy/work-switch
```

Or in two steps (any Claude Code version), in a session or with `claude plugin ...` from the terminal:

```
/plugin marketplace add erezlevy/work-switch
/plugin install work-switch@work-switch
```

Update with `claude plugin update work-switch@work-switch`; remove with `/plugin uninstall work-switch@work-switch`.

**Other agents, with the [skills CLI](https://github.com/vercel-labs/skills):**

```bash
npx skills add erezlevy/work-switch -a claude-code -g   # -g: all projects; leave it out for this project only
```

**By hand:** copy the skill folder into your skills directory.

```bash
git clone https://github.com/erezlevy/work-switch.git
cp -r work-switch/skills/work-switch ~/.claude/skills/
```

Then start a new session and ask for a video announcing your new job, or run the skill directly:
`/work-switch:work-switch` as a plugin, `/work-switch` when installed by hand or with the skills CLI.

**Use Opus** (`/model opus`) for best results: the skill reads your photo to build your character and judges the
previews by eye.

## What it needs

- Blender 4.2 or newer
- ffmpeg with libass (the Homebrew, apt, Nix and gyan.dev builds have it)
- Python 3.10+ with `kokoro-onnx soundfile numpy scipy`
- The Kokoro voice model (~340 MB, downloaded to `~/.cache/work-switch`)

The skill checks these first. For anything missing it explains what it is for and how big it is, works out how you
install software (Homebrew, Nix or a dotfiles repo, apt, winget, your project's virtualenv), proposes a plan in that
style, and installs only what you approve.

## How it goes

1. Preflight checks the tools.
2. A short interview: your name, old and new company, years, new role, Clawd or the box, an optional side-quest
   stop (a side project of yours), format, background colours, music (generated, your own track, or none), voice.
   Claude drafts the five lines; you approve them.
3. You share a photo; Claude describes you as a voxel character (hair, beard, glasses, outfit, accessories).
4. Logos come from Wikipedia or the company's site, built as 3D neon signs.
5. Voice-over, timeline and music: an original track generated in the style you ask for (trance, house, synthwave,
   lo-fi, cinematic, upbeat), or your own track, its drop on the big moment.
6. A preview GIF of the key moments for you to approve, then a half-size draft in minutes, then the final render
   (about an hour for 35 s).
7. Captions and the end card are burned in, loudness set for social feeds, and the result checked.

## Notes

- Company logos are trademarks of their owners; the skill uses them for your own career announcement.
- Clawd is Claude Code's mascot, rebuilt here from its terminal sprite.
- Captions use [Fredoka](https://github.com/hafontia/Fredoka-One) (SIL Open Font License, included).

## Releasing

The repo is its own plugin marketplace (`.claude-plugin/marketplace.json`, with the plugin at the root). Before
pushing a change users should get, bump `version` in `.claude-plugin/plugin.json` (`claude plugin update` only
installs a new version) and run `claude plugin validate .`.

## License

MIT, see [LICENSE](LICENSE). The bundled font is under the SIL Open Font License (`skills/work-switch/assets/fonts/OFL.txt`).
