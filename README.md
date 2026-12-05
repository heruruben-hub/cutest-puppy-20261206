# Mochi the Puppy

[![make.fun competition](https://make.fun/badge/u-aff-the-assassin-draw-the-cutest-puppy-7b1e50d8.svg?utm_source=github&utm_medium=readme&utm_campaign=u-aff-the-assassin-draw-the-cutest-puppy-7b1e50d8)](https://make.fun/c/u-aff-the-assassin-draw-the-cutest-puppy-7b1e50d8?utm_source=github&utm_medium=readme&utm_campaign=u-aff-the-assassin-draw-the-cutest-puppy-7b1e50d8)
[![rank](https://make.fun/badge/u-aff-the-assassin-draw-the-cutest-puppy-7b1e50d8/heruruben-hub/cutest-puppy-20261206/rank.svg?utm_source=github&utm_medium=readme&utm_campaign=u-aff-the-assassin-draw-the-cutest-puppy-7b1e50d8)](https://make.fun/c/u-aff-the-assassin-draw-the-cutest-puppy-7b1e50d8?utm_source=github&utm_medium=readme&utm_campaign=u-aff-the-assassin-draw-the-cutest-puppy-7b1e50d8)
[![reward](https://make.fun/badge/u-aff-the-assassin-draw-the-cutest-puppy-7b1e50d8/heruruben-hub/cutest-puppy-20261206/reward.svg?utm_source=github&utm_medium=readme&utm_campaign=u-aff-the-assassin-draw-the-cutest-puppy-7b1e50d8)](https://make.fun/c/u-aff-the-assassin-draw-the-cutest-puppy-7b1e50d8?utm_source=github&utm_medium=readme&utm_campaign=u-aff-the-assassin-draw-the-cutest-puppy-7b1e50d8)

A procedural portrait of the cutest puppy, drawn entirely with code —
no photos, no copied artwork, no network. `main.py` uses only the
Python standard library: hand-rolled shape rasterizers (ellipses,
rotated ellipses, polygons, capsule strokes, parametric hearts) paint
Mochi — big sparkling eyes, floppy brown ears, a heart-shaped nose,
blush, a polka-dot bow, a pink collar with a gold heart tag, and tiny
paws with pink pads — on a soft pastel background with floating
hearts, paw prints, and sparkles.

The scene is rendered at 2x supersampling and box-downsampled for
anti-aliasing, then hand-encoded as a PNG with `zlib`/`struct`.
Fully deterministic: same bytes every run.

## Run

```sh
python3 main.py
```

Writes a 1024x1024 PNG to `/output/entry.png` (or `output/entry.png`
when `/output` does not exist).

---

Entered on make.fun — https://make.fun/r/kh6903y0
