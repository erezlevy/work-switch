# Troubleshooting

- **`Blender failed`**: the last lines of `render/<mode>.log` are printed. A missing logo file, a bad path in
  `project.json` or an unsupported SVG are the usual causes. Blender 4.2+ is required.
- **An SVG logo imports as nothing or as a block**: some SVGs use only CSS classes or clip paths. Find a simpler
  file (the company's press kit, `--url`), use a PNG with transparency, or leave `logo` out for neon lettering.
- **The logo is the wrong company or an old mark**: Wikipedia matched another article. Pass a more specific name
  ("Wix.com" rather than "Wix") or fetch from the company's site with `--url`.
- **A name is mispronounced**: add a respelling to `"say"`: split syllables with hyphens ("Fore-ter" for "Forter"),
  or spell the sound ("low-co" for "loco"). Re-run `make_vo.py`, then `make_timeline.py` (line lengths changed).
- **A line runs into the next** (`make_timeline.py` stops): shorten that line.
- **Captions show a fallback font**: the ffmpeg build lacks libass font support; preflight's libass row says so.
- **Wikipedia rate-limits** (`429`): wait a minute between logo lookups.
- **The final render is slow**: about 5-8 s a frame on a recent laptop GPU. Run it in the background; the draft is
  the place to iterate.
- **Changing only the end of the video**: Blender can render a frame range
  (`<blender> -b <project>/scene.blend -o //render/part_ -s <first> -e <last> -a`), and ffmpeg can splice it onto
  the earlier render; re-run `finish.py` after.
- **The user's track drops in the wrong place**: `make_timeline.py` prints which second of the track lands on the
  big moment. Set `"drop"` in `project.json` `music` to the second they want, re-run `make_timeline.py`.
- **The user's track ends before the video**: it fades out at its end and the rest is voice only. Pick a longer
  track, or an earlier `drop` in it (more of the track is left after the moment).
- **A sign's colours fight the background**: try another `set`, or give the sign a `neon` colour.
