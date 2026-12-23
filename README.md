# A Cat Secretly Running a Christmas Bakery

[![make.fun](https://make.fun/badge/u-kiencx-a-cat-secretly-running-a-christmas-bakery-6a7331bf.svg)](https://make.fun/bounty/u-kiencx-a-cat-secretly-running-a-christmas-bakery-6a7331bf)
[![rank](https://make.fun/badge/rank/sanschiko3-dotcom/cat-bakery-20261223-v1.svg)](https://make.fun/bounty/u-kiencx-a-cat-secretly-running-a-christmas-bakery-6a7331bf)
[![reward](https://make.fun/badge/reward/sanschiko3-dotcom/cat-bakery-20261223-v1.svg)](https://make.fun/bounty/u-kiencx-a-cat-secretly-running-a-christmas-bakery-6a7331bf)

Entry for the [make.fun bounty](https://make.fun/bounty/u-kiencx-a-cat-secretly-running-a-christmas-bakery-6a7331bf):
a flat storybook illustration of an orange tabby cat — chef hat, apron, a
dusting of flour on one cheek — secretly running a Christmas bakery at
night, holding out a tray of steaming croissants. Around it: a lit brick
oven, shelves of loaves, cupcakes and a gingerbread man, string lights, a
snowy moonlit window, a small Christmas tree, an open flour sack, and
floury paw prints trailing across the rug.

## How it is made

Pure Python standard library, no Pillow: the scene is drawn with geometric
primitives (rectangles, ellipses, polygons, thick lines) into an RGB pixel
buffer at 2x supersampling, box-downsampled to 1024x1024 for smooth edges,
and written as a PNG with a hand-rolled encoder (`zlib` + `struct`).
Deterministic — every run produces byte-identical output.

## Run

```sh
MAKEFUN_OUTPUT_DIR=. python3 main.py   # writes ./entry.png (1024x1024)
```
