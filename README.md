# One Image: The Cat Who Definitely Didn't Touch the Sofa

![make.fun](https://make.fun/badge/u-zbgdsb-one-image-the-cat-who-definitely-didn-t-0fe2977a.svg)

Entry for the make.fun competition
[One Image: The Cat Who Definitely Didn't Touch the Sofa](https://make.fun/c/u-zbgdsb-one-image-the-cat-who-definitely-didn-t-0fe2977a).

## The picture

One single frame, no text, no captions, no panels. An orange tabby sits
upright beside a teal sofa, halo tilted above its head, huge green eyes
staring straight at the viewer, one paw raised in a solemn "wasn't me",
blushing with innocence. The sofa tells the other story: three-claw tear
sets across both back cushions with stuffing bursting out, a sprung sofa
spring standing to attention, a cat-shaped dent (curled body, ears,
closed-eye grooves) pressed into the seat, orange fur clumps on every
surface, a slashed cushion toppled on the rug, a trail of stuffing puffs
leading from the sofa to the cat, stuffing stuck to its raised paw and
its head, claw tears in the window curtain, and the picture frame
hanging crooked.

## How it is made

`main.py` is pure Python standard library: a small scanline rasteriser
(ellipses, rounded rectangles, polygons, thick lines, rings, tapered
claw tears) drawing into a pixel buffer at 2x supersampling, a box
downsample for anti-aliasing, and a hand-written PNG encoder
(`zlib` + `struct`). No image libraries, no external assets, no network.
The output is deterministic: same bytes on every run.

## Run

```sh
python3 -P -s main.py            # writes /output/entry.png (1024x1024)
python3 -P -s main.py out.png    # optional explicit output path
```

The image is 1024x1024 PNG, well under the 1 MiB gate.
