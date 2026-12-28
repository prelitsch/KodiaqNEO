# Start-screen animation format (ANIM1 `.canim`)

PC-only analysis of `app50_extract/lba0/eso/hmi/splashscreen/` (SKG13 extract). Nothing was installed, packaged or changed on a vehicle. Tool: `NeoUI_v3/tools/canim.py`. Renders: `NeoUI_v3/neoui_previews/splash/`.

## Container (verified on all seven files)

The file is one zlib stream (header `78 9c`, level 6, no trailing data). Inflated, little-endian:

| Offset | Content |
|---|---|
| 0 | `ANIM1   ` (8 bytes) |
| 8 | u32 width = 1280, u32 height = 640 |
| 16 | u32 code length in bytes |
| 20 | u32 instruction count |
| 24 | code (u32 words) |
| 24+code | u32 image count, u32 pixel block length |
| 32+code | pixel block |

Pixels are RGBA8888 with straight alpha, top-down, stored back to back. There are **no video frames and no deltas**: the file is a few bitmaps plus a small program that fades, rotates and places them at run time. The only integrity check in the file is zlib's Adler-32.

## The program

A postfix stack machine. An instruction is one opcode word plus 0, 1 or 5 operand words. Jump targets are word offsets from the start of the code.

Names below are inferred from use, except where the operand layout itself proves them.

| Op | Meaning | Confidence |
|---|---|---|
| 17 `idx w h 4 offset` | image resource (offset into pixel block) | proven |
| 161 n / 162 x | push int / float | proven |
| 201,204 / 202,205 n | load,store int / float variable | high |
| 165 | pop | high |
| 209 / 210 n | jump if false / jump | high (polarity could be mirrored with 181; same behaviour) |
| 176, 181, 187 | multiply, equal, less-than | high / medium / medium |
| 224, 225, 230 | image width, image height, int to float | high |
| 16 | new sprite (image, x, y, w, h source rectangle) | high |
| 3, 4 | set position (centre of sprite), set size | high |
| 5, 6 | set opacity, set rotation (both only ever set to 0) | medium |
| 8, 10 | animate rotation (radians) / opacity (0..100): target, duration | high |
| 1 | add sprite to screen; call order is z-order | high |
| 14, 15 | wait for animation, sleep (milliseconds) | medium, high |
| 226 n, 232 | query a value from the host system | low |
| 227, 228, 233 | begin, end, sync | low (227, 233 ignored by the renderer) |

All seven programs share one structure:

1. Declare images; build sprites (background, two ring glints, logo, text or badge, in the standard and L&K files a bottom strip, and the "Sound by CANTON" label).
2. Query the host; if the result is 0, add the CANTON label (bottom right).
3. Fade layers in while the two rings rotate two turns in 4025 ms.
4. Animation settles at about **4.8 s**, then the program loops on a 1 s sleep forever, holding the last frame until the player is stopped from outside.

In the standard and L&K files the bottom line fan is its own 1280x150 image. In the other five it is part of the 1280x640 background.

## Variants and configuration

`StartupImageConfig.txt`: `index;static splash;animation`.

| Index | File | Final frame |
|---|---|---|
| **0** | `skoda_standard_animation.canim` | **"Welcome to ŠKODA": matches the owner's description** |
| 1 | `skoda_RS1.canim` | vRS (green stripe), chequered flag |
| 2 | `skoda_scout1.canim` | SCOUT, stones |
| 3 | `skoda_LK1.canim` | Laurin & Klement |
| 7 | `skoda_MC1.canim` | Monte-Carlo |
| 8 | `skoda_SL.canim` | SportLine |
| 9 | `skoda_RS2.canim` | vRS (red) |

The match is by appearance against a description of a photo. It does not prove which bytes are on the car.

`static_black_1280_640.raw2.zlib`: 8-byte header (u8 1, u24 compressed length, u16 width, u16 height), then zlib. It inflates to 1280x640x4 bytes, all zero.

## How the active file is selected

Strings in `eso/bin/apps/diagnosis` show that on a splash-screen coding change it:

1. reads the config and finds the entry for the new index;
2. writes the static image to the NOR `SPLASH` partition (`/root/bin-target/update_sample --dev NOR --Partition SPLASH`);
3. copies the animation to **`/mnt/persist/var/splash.canim`**.

So replacing the file under `eso/hmi/splashscreen/` would most likely not change the boot screen until that copy happens again. This is read from strings, not observed on a car.

## Who plays it

Not identified. No `ANIM1` or `canim` string was found in the app extract (apart from `diagnosis` and the config) or in the decompressed MMX `mifs-stage2` (LZO1Z). MMX `mifs-stage1` and `eifs` have near-random content (entropy about 7.96 bits/byte), so they look encrypted or packed in an unknown way and could not be searched. The RCC images were not decompressed. The player's limits therefore come only from what the shipped files do.

## Round trip

`canim.py roundtrip` decodes each file to PNG images plus `program.json`, assembles them again (recomputing lengths, counts and image offsets) and compresses at level 6.

Result for all seven: inflated payload identical and `.canim` file **byte-identical**.

This proves that the container can be written exactly. It does **not** prove that the car accepts changed content.

## Authoring: what looks safe and what is unknown

Lowest risk: replace pixels only, with the same image count, the same dimensions and the unchanged program. Next: change positions or timings. Highest: new opcodes, more sprites or more images.

Unknown:

- Size, memory and sprite-count limits. Largest shipped: 5,074,480 bytes inflated, 887,834 packed, 7 images, 438 instructions.
- Whether image dimensions may differ from the shipped ones (GPU texture limits are not known).
- Boot-time budget: a larger file may show late or be cut off. When the player is stopped is not known.
- Whether the player or boot chain checks a hash or signature of the file. None is inside the file.
- Free space and remount behaviour of `/mnt/persist` on the car.
- Failure behaviour: a bad file might give a black screen, or might affect early boot. There is no tested recovery path.
- Easing curve, rotation direction and blend mode. The renderer assumes linear, clockwise for negative angles, and source-over.
- The host query (226/232) and so whether this car shows the CANTON label.

## Renderer limits

`canim.py render` is an approximation in pure Python (nearest-neighbour rotation, linear easing). Renders show the CANTON label because the query is assumed to return 0. They are previews, not car screenshots.

## Before any car work

Read `/mnt/persist/var/splash.canim` from the car (read-only), and record its size and hash. Compare it with the seven files here. That gives the real baseline and the restore copy.

## Car baseline and release (2026-12-27)

`/mnt/persist/var/splash.canim` on the car was read by the backup script: 419130 bytes, SHA-1 `07c7f7cd41722baf98a5815770eeea143bf94393`, identical to `skoda_standard_animation.canim`. The B2 candidate is included in the locked v5 precheck package. It has still never run on any car, the playing program is still not identified, and there is no tested recovery path.
