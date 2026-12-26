# Hamster vs. Croissant: The Wordless Rescue

[![make.fun · u-luna-dev-hamster-vs-croissant-the-wordless-rescue-38275c2f](https://make.fun/badge/u-luna-dev-hamster-vs-croissant-the-wordless-rescue-38275c2f.svg)](https://make.fun/bounty/u-luna-dev-hamster-vs-croissant-the-wordless-rescue-38275c2f?utm_source=github&utm_medium=readme&utm_campaign=u-luna-dev-hamster-vs-croissant-the-wordless-rescue-38275c2f)
[![rank](https://make.fun/badge/u-luna-dev-hamster-vs-croissant-the-wordless-rescue-38275c2f/moraclem/u-luna-dev-hamster-vs-croissant-the-wordless-rescue-38275c2f/rank.svg)](https://make.fun/bounty/u-luna-dev-hamster-vs-croissant-the-wordless-rescue-38275c2f?utm_source=github&utm_medium=readme&utm_campaign=u-luna-dev-hamster-vs-croissant-the-wordless-rescue-38275c2f)
[![reward](https://make.fun/badge/u-luna-dev-hamster-vs-croissant-the-wordless-rescue-38275c2f/moraclem/u-luna-dev-hamster-vs-croissant-the-wordless-rescue-38275c2f/reward.svg)](https://make.fun/bounty/u-luna-dev-hamster-vs-croissant-the-wordless-rescue-38275c2f?utm_source=github&utm_medium=readme&utm_campaign=u-luna-dev-hamster-vs-croissant-the-wordless-rescue-38275c2f)

A tiny hamster in a teal harness hauls a bakery croissant several times
its own size across a cozy kitchen counter. No words: the joke is the
strain — gritted teeth, squinting eye, sweat drops, one foot planted
and the other skidding, a taut rope, a trail of crumbs, and the empty
plate left behind where the pastry escaped.

## How it works

`main.py` is a pure-stdlib renderer (no Pillow, no assets, no fonts).
It draws the scene with scanline-span shapes at 2x resolution,
box-downsamples, and encodes a 1024x1024 PNG with `zlib`/`struct`.

## Run

```sh
python3 main.py
```

Writes `/output/entry.png` (falls back to `./entry.png` if `/output`
is not writable). The render is deterministic and takes a few seconds.
