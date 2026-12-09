# avatar.json: the person, from their photo

The figure is built from blocks in Clawd's style, so a likeness comes from a handful of strong reads: skin tone,
hair shape and colour, facial hair, eyewear, the outfit's colours, one or two signature accessories. Pick colours
from the photo itself (midtones, not highlights or shadows), as hex. Leave out what isn't there.

```json
{
  "skin": "#C48C69",
  "height": 1.0,
  "hair": {"style": "quiff", "color": "#211C19", "sides": "#3A3330", "grey": 0.0, "brows": "#211C19"},
  "beard": {"style": "short", "color": "#3A2E28", "grey": 0.5},
  "glasses": {"style": "aviator", "frame": "#D9DDE2", "lens": "#2D4F8F"},
  "headwear": {"style": "cap", "color": "#2A2A2E"},
  "top": {"style": "tee", "color": "#EFE9DC", "inner": "#F2F2F2"},
  "bottom": {"style": "trousers", "color": "#242A3C", "legs": "#C48C69"},
  "shoes": {"color": "#ECE8E0"},
  "accessories": ["chain", "watch"]
}
```

| Field | Values | Notes |
| --- | --- | --- |
| `skin` | hex | Cheek midtone |
| `height` | 0.9-1.1 | Rarely needed |
| `hair.style` | `bald`, `buzz`, `short`, `quiff`, `curly`, `afro`, `long`, `bun`, `ponytail` | `long` reaches the shoulders |
| `hair.sides` | hex | A fade: lighter or greyer than the top; defaults to `color` |
| `hair.grey`, `beard.grey` | 0-1 | Share of grey: 0.5 is salt and pepper |
| `beard.style` | `none`, `stubble`, `short`, `full`, `goatee`, `mustache` | |
| `glasses.style` | `none`, `clear`, `sunglasses`, `aviator` | Sunglasses hide the eyes; `lens` tints them |
| `headwear.style` | `cap`, `beanie`, `hijab` | Omit the section when there is none |
| `top.style` | `tee`, `longsleeve`, `shirt`, `sweater`, `hoodie`, `blazer` | `inner`: the shirt under a blazer, or a shirt's placket |
| `bottom.style` | `trousers`, `shorts`, `skirt` | `legs`: tights or skin below a skirt |
| `accessories` | `chain`, `watch`, `bracelet`, `earrings`, `lanyard` | |

Check the result in the preview against the photo: if it doesn't read as them, the usual fixes are the hair style,
the beard's size and grey, and the top's colour.
