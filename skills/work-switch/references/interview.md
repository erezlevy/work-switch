# The interview

Ask in small batches (the structured question tool when you have one), offer a recommended option first, and
write the answers into `project.json` as you go. Use the person's name in every line, never a pronoun you'd have to
guess.

## What to ask

1. **Name** as it should appear on the end card.
2. **Old company** and **years** there (the role there is optional).
3. **New company** and **new role** (exact title, as they'd write it on LinkedIn).
4. **Companion**:
   - `clawd` (recommended for Claude users): Claude Code's mascot rides along in their arms and narrates.
   - `box`: the classic moving box of desk stuff; a narrator voice tells the story.
5. **Side quest** (optional): a stop between the two signs for something of theirs: a side project, an app, a
   community. Needs a name and a logo; a screen recording (any video, portrait is best) makes the phone come alive.
   With Clawd, Clawd grabs the phone and plays it; with the box, the phone drops into the box. The music's drop
   lands on that grab.
6. **Format**: `4:5` (LinkedIn feed, recommended) or `9:16` (Reels, Stories, Shorts).
7. **Background**: the neon hallway's colours (`set`).
   - `neon` (recommended): cyan and magenta on deep indigo.
   - `sunset`: orange and pink on plum.
   - `ocean`: aqua and blue on navy.
   - `mint`: green and cyan on dark teal.
   - `brand`: the new company's colour on the strips, the old one's on the accents.
   - Their own pair: `{"a": "#hex", "b": "#hex"}`.
   Logos glow in their own colours, so steer away from a set that matches a logo too closely.
8. **Music**: ask what they'd like to hear, in their own words ("chill", "epic", "something like a tech keynote").
   - Generated (recommended): an original track made on the spot, its drop timed to the big moment. Safe to post.
     Pick the style closest to their words, and tempo or key if they asked for them:

     | Style | Sounds like | Default tempo, key |
     | --- | --- | --- |
     | `trance` | euphoric, driving, big drop | 138, A minor |
     | `house` | groovy, piano stabs, club | 124, F minor |
     | `synthwave` | 80s neon, retro, nostalgic | 100, E minor |
     | `lofi` | chill, warm, relaxed, vinyl crackle | 82, C major |
     | `cinematic` | epic, dramatic, trailer drums | 90, D minor |
     | `upbeat` | bright, corporate, positive | 118, G major |

     Faster or slower is `bpm` (keep it within about 20 of the default); a brighter or darker feel can come from
     `key`; a different hook is a new `seed`.
   - Their own track: a file they have the rights to post (platforms mute or block copyrighted music). Its biggest
     lift in energy lands on the moment, or they name the second (`drop`) they want there.
   - `none`: voice only.
9. **Voice**: offer two or three, by mood.

| Mood | Kokoro voice | Speed |
| --- | --- | --- |
| hype (Clawd's default) | `am_michael` | 1.12 |
| warm | `af_heart` | 1.05 |
| playful | `am_puck` | 1.2 |
| calm, deep | `am_fenrir` | 0.95 |

## The lines

Five beats, in order: `intro` (at the old sign, while they pick up the companion), `walk` (the hallway), `side`
(only with a side quest), `arrive` (at the new sign), `outro` (under it, before the end card). Draft them in the
user's tone, show all of them at once, and let them rewrite any. Keep each line to one or two short sentences: the
timeline stretches to fit, but long lines make a slow video. Use "-" or "," rather than an em dash: the voice
reads punctuation.

Clawd talks in the first person about the person, by name:

```json
"intro":  "Big news! After five years at Northwind, Maya is moving on... and I'm coming along!",
"walk":   "Whoa, where are we going?",
"side":   "Wait! PixelPals! Just one game... okay, maybe five.",
"arrive": "Here we are! Maya just joined Contoso as a Staff Engineer!",
"outro":  "New chapter, same big energy!"
```

The box narrator speaks about the person, calmly:

```json
"intro":  "Six years at Fabrikam. Time to pack the desk.",
"walk":   "One last walk down the hall...",
"arrive": "And a new door opens. Dana just joined Tailspin as Head of Design!",
"outro":  "Here's to the next chapter."
```

## project.json

```json
{
  "name": "Dana Cohen",
  "from": {"company": "Fabrikam", "logo": "logos/fabrikam.svg", "years": 6, "color": "#1ED760"},
  "to": {"company": "Tailspin", "logo": "logos/tailspin.svg", "role": "Head of Design", "color": "#3B7BFF", "neon": "#3B7BFF"},
  "companion": "box",
  "side_quest": null,
  "format": "9:16",
  "set": "ocean",
  "music": {"style": "lofi", "bpm": 80},
  "voice": {"voice": "af_heart", "speed": 1.05},
  "say": {},
  "lines": {"intro": "...", "walk": "...", "arrive": "...", "outro": "..."},
  "card": {"title": "Dana Cohen", "subtitle": "Head of Design @ Tailspin"}
}
```

- `color`: the brand colour for that company's name in the captions.
- `neon` (optional): the colour the sign glows. Logos keep their own colours; an all-black logo glows warm white
  unless `neon` is set, which is usually what you want for a one-colour mark.
- `side_quest`: `{"name": "PixelPals", "logo": "logos/pixelpals.png", "screen": "clips/game.mp4", "color": "#2BD9FF"}`.
  Paths are relative to the project folder.
- `set`: a preset name, `"brand"` or `{"a": "#hex", "b": "#hex"}`; leave it out for `neon`.
- `music`: a style name (`"trance"` is the default), `{"style": "...", "bpm": 120, "key": "D", "seed": 2}` (all but
  `style` optional; keys are note names such as `"F#"`), `"none"`, or `{"file": "music/song.mp3", "drop": 61.2}`
  with the file copied into the project; leave `drop` out to use the detected lift, which `make_timeline.py` prints.
- `say`: respellings for the voice only; captions show `lines` as written.
