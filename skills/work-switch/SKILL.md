---
name: work-switch
description: Makes a short 3D announcement video of a job change, from the user's photo: a voxel version of them walks from the old company's neon sign to the new one's, carrying Claude's mascot Clawd (or a moving box), with voice-over, music and captions. Use when someone wants a video announcing a new job, a career move, or leaving a company.
---

# work-switch

Produce a 25-45 s video (4:5 for the LinkedIn feed, or 9:16 for Reels and Stories) announcing the user's move from one
company to another. Everything runs locally: Blender (headless), Kokoro TTS, ffmpeg. Best results with Opus: the
avatar comes from reading a photo, and the preview loop is judged by eye.

All commands run from this skill's `scripts/` folder with the Python that preflight approved. A **project** is one
folder per video (default `./work-switch/<first-name>-<new-company>/`) holding `project.json`, `avatar.json`,
`logos/` and everything generated.

## 1. Preflight

Run `python preflight.py`. It reports what each requirement is for, its size, what is missing, and how this machine
manages software (package managers, a Nix or dotfiles config, the project's environment, the Python in use).
Nothing gets installed without the user's yes:

1. **Learn the user's way of working** before proposing anything: their instructions (CLAUDE.md, AGENTS.md), and
   what preflight found. A machine managed declaratively (Nix, a dotfiles repo, a Brewfile) gets the tool added to
   that config, then the user applies it themselves; read that repo's own guide before editing it. Python packages go
   into the environment the user works in (their virtualenv, uv project or requirements file), never the system
   Python. The printed commands are fallbacks for a machine with no such setup.
2. **Show the plan** as a short table: each missing piece, what it is for, its size, and the exact command or file
   change that installs it. Ask for approval; the user can approve all of it, some of it, or install things their
   own way.
3. **Install only what was approved.** When the user applies a change themselves (a rebuild, a sudo command), give
   them the command and wait.

The voice model downloads with `python preflight.py --get-models` (~340 MB, into `~/.cache/work-switch`).
Done when preflight prints `READY`.

## 2. Interview

Follow [references/interview.md](references/interview.md): who, from where to where, Clawd or the box, an optional
side quest, format, background, music, voice, then draft the five lines and get them approved word for word.
Done when the user has approved the lines and the end card, and `project.json` holds them.

## 3. The person

Ask for a photo where the face, hair and outfit are clear (any photo works; it never leaves the machine). Read it
and write `avatar.json` following [references/avatar.md](references/avatar.md). Describe what you see; when
something is ambiguous (glasses or sunglasses, hair colour under strong light) ask.
Done when every field in avatar.md is set from the photo or from the user's answer.

## 4. Logos

For each company (and the side quest): `python fetch_logo.py <project> "<Company>"`. It reads the logo from the
company's Wikipedia infobox. Confirm it is the right organisation (the article title is in `source`) and the
current mark: compare with the company's own site when you can reach it, and fetch a better one with `--url` or the
user's file with `--file`. Set each section's `logo` to the saved file and `color` to the brand colour (from the
printed `colours` or the site). With no logo at all, leave `logo` out: the sign spells the name in neon.
Tell the user, once, that the logos are trademarks used here to announce their own move.
Done when every sign has a logo file or a deliberate text fallback, and a brand colour.

## 5. Voice-over

`python make_vo.py <project>`, then `python check.py <project> --vo`, which joins the lines into `vo/all.m4a`. Send
the user that file to listen to: names are where text-to-speech slips. For each name they say is wrong, add a
respelling to `project.json` `"say"` (e.g. `"Siobhan": "Shiv-awn"`, `"Nguyen": "Win"`) and run both again.
Done when the user says every line sounds right.

## 6. Timeline and preview

`python make_timeline.py <project>`. Send the user `music.wav` to listen to: for a generated track, offer another
style, tempo or `seed` (a new hook) if it isn't what they pictured; for their own track, tell them which second of it
lands on the big moment. Then `python render.py <project> --preview` (a few minutes) and look at
`preview/sheet.png` at full size. Check like a picky art director: the person looks like the photo, the logos read
and are the right ones, nothing important is cut off or hidden behind the person, the companion is visible. Fix
`avatar.json` or `project.json` (logo, `neon` colour, `set`) and preview again until it passes your own look.
Then send the user `preview/preview.gif`: the key moments in order, a second each, the storyboard of their video.
Ask them to approve it or say what to change; nothing renders before that yes, since renders take minutes to hours.
Done when the user approves the preview GIF.

## 7. Draft, then final

`python render.py <project> --draft`, `python finish.py <project> --draft`, `python check.py <project> --draft`:
half size, a few minutes. Look at the contact sheet; send the user `render/draft.mp4` to watch and listen to.
Then `python render.py <project> --final` (full quality; about 5-8 s a frame, so an hour or more for a 35 s video:
run it in the background and tell the user) and `python finish.py <project>`.
Done when `check.py <project>` reports the right size, audio, about -14 LUFS, and you have looked at every frame of
its contact sheet.

## 8. Hand-off

Give the user `render/final.mp4` with: what happens beat by beat, the checks that ran, and anything you could not
verify (e.g. you can't hear it: ask them to listen once before posting). Suggest a post caption in their voice if
they want one. If something breaks along the way, see [references/troubleshooting.md](references/troubleshooting.md).
