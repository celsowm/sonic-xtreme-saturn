# Jade Gully Act 1 — concept V6: measured painting match and Saturn Entry Hills slice

**Status:** V6 makes "match the painting 1:1" measurable and moves the Blender
concept closer to the approved painting
[`jade-gully-act1-concept.png`](jade-gully-act1-concept.png). It then builds
**Entry Hills only** on Saturn. The keypoint and colour gates pass. The two layout
gates (IoU, dominant agreement) **do not pass yet**. The Saturn slice, now with a VDP2 panorama and
distance fade, passes all four Ymir cases (run 10, status `pass`, emulator only). Mednafen and real hardware have **not** been run.
The SONIC X-TREME logo and characters are not reproduced.

![V6 compare: painting, render, 50% blend](v6/concept-v6-compare.jpg)

## M0 — measurement

- `assets/jade-gully/concept-v6/painting-annotation.json` holds 12
  hand-measured painted landmarks (±15 px) with the world point each one refers
  to. It also lists the overlay boxes to ignore (title, labels, legend,
  START/GOAL tags) and the gates. **The owner still has to approve the
  annotation.**
- `tools/score_jade_concept.py` scores a render against the painting from the
  V4 reference camera. It reports:
  - keypoint RMS as a percentage of image width
  - soft IoU per colour class and area-weighted IoU on a 24 px grid, over 7
    classes: blue, grass, jungle, cliff, white, gold, dark
  - agreement on the dominant class per cell
  - mean Lab ΔE per class

  It also writes a class-diff image.
- No single rigid camera fits: the best refit leaves 77 px RMS, because the
  painting is an illustration rather than a true perspective. V6 therefore
  moves the **world** instead.
  - `tools/warp_jade_concept_v6.py` back-projects each painted pixel and
    solves a ridge-regularised Gaussian RBF displacement field (σ 45, ridge
    0.05). It applies the field to every XY in the V4 manifest and keeps all
    heights.
  - The result is `assets/levels/jade_gully_concept_v6.json` (schema 6). It
    still validates and keeps V4's navigation graph: 11 routes, 20 walkways,
    26 transfers and 74 reachable nodes.
  - `arch_pool` shares its XY with `arch_apex` but has a different target
    pixel, so it is diagnostic only.

## M1–M3 — layout, materials, atmosphere

Generator changes (all in `tools/create_jade_gully_concept_v4.py` and its
geometry module):
- **Atmosphere:** aerial haze, and a continuous ridged snowy mountain range.
- **Layout:**
  - Hex loop turned three-quarter-on (yaw 30°, radius 28).
  - Giant-tree crown behind the huts.
  - Cumulus cloud void with 14 decorative checker islands (no route or
    collision uses them).
  - Dark back-left forest.
  - Jungle floor under the village instead of lawn.
- **Huts:** steep golden thatch roofs (`pitch`).
- **Waterfalls:** finer streaks.
- **Colour:** grass, cliff, gold and jungle re-sampled from the painting's
  measured class means; warm sunlight.

Score history. All rows are scored with the current scorer, which is
deterministic, from the reference camera. Keypoint error is in % of image
width, and the gate is ≤1.5.

| Build | Area-weighted IoU | Dominant agreement | Keypoints (% width) |
|---|---|---|---|
| V5 (before V6) | 0.285 | 0.333 | 8.11 |
| V6 first quick | 0.298 | 0.371 | 2.04 (incl. arch_pool) |
| iteration d | 0.313 | 0.418 | 0.63 |
| iteration j (dark far jungle) | 0.330 | 0.426 | 0.63 |
| full build (first) | 0.330 | 0.425 | 0.63 |
| **colour pass (saturated grass, sky, void, haze)** | **0.337** | **0.449** | **0.63** |

Full-build ΔE per class after the colour pass: jungle 2.7, dark 4.9, white 6.0,
cliff 7.0, gold 7.5, grass 8.1, blue 10.7 — all within the 12 gate (before it:
blue 12.1, grass 15.3). The pass brightened and yellowed the grass checker, deepened
the sky ramp and void emission, and made the aerial haze a saturated blue,
after measuring the painting/render Lab means per class and per screen band.

The render still has too much grass (29% of pixels against 20% in the
painting) and too little jungle (10% against 14%).

**Gates (unchanged):**

| Gate | Threshold | Result |
|---|---|---|
| Keypoints | ≤1.5% | **pass** |
| Area-weighted IoU | ≥0.6 | **fail** |
| Dominant-class agreement | ≥0.65 | **fail** |
| Class ΔE | ≤12 | **pass** |

Calibration of the IoU gate:

| Painting compared against | Area-weighted IoU |
|---|---|
| Itself shifted 12 px | 0.73 |
| Itself shifted 24/12 px | 0.51 |
| Itself with a 4 px blur | 0.76 |

So 0.6 means "within about a 20 px misregistration of the painting itself". A 3D
render of a painterly image may never reach that.

**Gate decision (2026-11-29, the owner delegated it: "u decide").** The annotation
is approved as is. Keypoints (≤1.5% of width) and per-class colour (ΔE ≤12) stay
the hard 1:1 gates. IoU and dominant-class agreement become no-regression floors
at the best V6 result (≥0.33 and ≥0.44). The original 0.6 and 0.65 targets are
still written to `concept-v6-score.json` (`target_*_met`), and they are **not
met**. Thresholds and their basis are in `painting-annotation.json`.

Rebuild after the decision (`bash scripts/build-jade-concept-v6-mac.sh`, 6 min
24 s): IoU 0.337, agreement 0.449, keypoints 0.63%, so `gates.all` = true and
both targets are false.

## M4 — full build and review

`bash scripts/build-jade-concept-v6-mac.sh` writes to
`build/jade-gully-concept-v6/`:
- the map and clean images, the five region close-ups, top view and routes
- the compare image (painting | render | 50% blend)
- `jade-gully-v6-class-diff.png`
- `concept-v6-score.json`
- the `.blend` file

The colour-pass build took 5 min 34 s wall time (first build 5 min 59 s) on Blender 5.2.2 LTS (hash d13f752e3b9c) on the
Mac.

## M5 — Saturn Entry Hills vertical slice

`XTREME_STAGE_LAYOUT=entry_hills` builds only the Entry Hills region of the V6
manifest. Classic and Adventure are unchanged.
- `tools/entry_hills_slice.py` is pure-Python and host-tested.
  `tools/create_jade_entry_hills.py` exports it through the pinned LibSaturn
  Blender Toolkit.
- **Terraces:** five terraces with checker tops (alternating grass A/B cells;
  pool areas become water cells). Higher terraces cut out the cells of lower
  ones. Each terrace has a tapered 7 m cliff skirt alternating two ochre tones.
- **Other geometry:** both ramps, the grass arch and two falls. Palms are 2D:
  eight 64×64 indexed8 sprites, one billboard quad each (exported as `prop`).
- **Budget:** 12 m cells, 348 render triangles and 130 collision triangles
  (limit 448). There are 21 entities: spawn, goal, 10 rings, 4 springs and
  5 monitors.
- **Textures:** `tools/bake_entry_hills_textures.py` generates eight
  **original** procedural 64×64 indexed8 textures in the painting-measured
  palette: 32 KiB of VDP1 VRAM and one CRAM bank. The existing
  `src/stage_textures.c` uploads them unchanged.
- **Rings** are sprites: an original 32×32 indexed8 ring (index 0
  transparent), drawn as one camera-facing `sat_quad3_billboard` quad each.
  The flat 8-quad octagon is no longer used here.
- **Sky:** a per-line VDP2 back-screen gradient from
  `sat_vdp2_back_screen_set_lines`, with a transparent VDP1 erase.
- **VDP2 panorama (run 10):** `tools/bake_entry_hills_backdrop.py` makes an
  original 512×128 indexed8 NBG0 band — snowy range, dark far-jungle ridge and
  a cumulus cloud sea into the blue void — seamless horizontally, index 0
  transparent over the line sky. NBG0 sits at priority 3 under VDP1 (6), only
  inside VDP2 window 0 fitted each frame to the band's on-screen rows; the
  back-screen lines from row 120 continue the void colour, so nothing repeats.
  Its horizon row tracks the chase camera pitch; CRAM bank claimed through
  `sat_palette_register`; layers committed once per vblank.
- **Distance fade (run 10):** stage faces whose camera depth passes 46 m take
  one of eight VDP2 alpha colour-calc slots (`sat_fade3d_slot`, 2 m hysteresis,
  `sat_vdp2_sprite_color_calc_configure_alpha(6)`) and dissolve into the
  panorama by 76 m instead of popping at the cull edge.

### Ymir results (emulator only)

- Command: `bash scripts/qualify-jade-entry-hills-mac.sh`.
- SDK: LibSaturn `df14a5eca0f0397331642e4117c480b874ccaddd`.
- Toolkit: `573fd8aa63c6ef0698f455b7cbd8afaba597d2ce`.
- Evidence was kept local (`--no-publish`).
- In every run, all cases had zero world/HUD errors, late swaps and draw
  timeouts, and stayed grounded with no respawn. `entry_run` covered 35.5 m.

| Run (game commit) | Change | idle / jump p95 | entry_run p95 (p50, rate) | hud_pages p95 |
|---|---|---|---|---|
| 1 `10869d4` | 9.5 m cells, 19 octagon rings | 50 ms | 67 ms | 67 ms |
| 2 `ef2fea2` | 12 m cells, 5 rings | 50 ms | 50 ms | 50 ms |
| 3 `f9c533a` | rings as sprites, 10 rings | **34 ms pass** | 51 ms (50, 20/s) | 50 ms |
| 4 `848b61f` | rear cull 12 m, 7 m cliffs | **34 ms pass** | 50 ms (34, 29.4/s) | 50 ms |
| 5 `5a674f3` | 8 palms as 2D sprites, monitors dropped (306 tris) | **pass** (30/s, ~275 commands) | fails p95 only (30.0/s, terminal 34 ms) | 50 ms (24.2/s) |
| 6 `7129cf5` | cull box 40 m side / 70 m ahead | **pass** (~214 commands) | **pass** p95 34 (33, 30/s) | 50 ms: viewer draws whole stage |
| 7 `c4b1ec9` | debug viewer culls 45 m around its look-at point | **pass** | **pass** p95 34 (33, 30/s, scene 17) | **pass** p95 34 |
| 8 `e4e70c4` | VDP2 NBG0 panorama 512×256 + distance fade | start-up `SAT_ERR_CAPACITY`: 128 KiB > the 80 KiB NBG0 cell window | — | — |
| 9 `2914f0f` | panorama 512×128 in a VDP2 window | **pass** | **pass** | world error −1 (viewer: window rect inverted) |
| 10 `da434b5` | window clamped when band off screen | **pass** p95 34 (29.5–30/s) | **pass** p95 34 (30/s, scene 18) | **pass** p95 34 |

Run 4:
- `idle` and `jump_in_place` pass every gate: about 313 world commands, scene
  p95 22 ms, flush 6 ms, 230,440 bytes of VDP1 VRAM free.
- `entry_run` fails only the p95 gate: facing the Entry Upper cliff, flush
  rises to 17 ms (VDP1 filling large textured polygons).
- `hud_pages` fails: with debug pages on, scene p95 is 30 ms.

The table is based on Ymir's XFP1/XTDB data. It is **not** a display-FPS
measurement.

![Ymir run 4: idle, entry_run fields 100/140/199](v6/ymir-entry-hills-run4.png)

Run 7 (idle; entry_run fields 100 and 199; debug viewer with the memory page). Palms and rings are sprites:

![Ymir run 7](v6/ymir-entry-hills-run7.png)

Run 10 (VDP2 panorama, far terraces fading into it):

![Ymir run 10](v6/ymir-entry-hills-run10.png)

Run 7 trade-off (fixed in run 10 by the distance fade): scenery beyond 70 m
ahead popped in. The debug viewer still shows only 45 m around its target.

Visible issues:
- The SDK draws near-plane-clipped faces in their flat fallback colour (the
  flat green at the bottom of the frame).
- Cliff strata stretch on large quads.
- Painter-order overlap at terrace edges.

### Mednafen (emulator only, no timings)

Game `c4b1ec9`, same disc as Ymir run 7, Mednafen 1.32.1 on macOS, launched with
`mednafen -force_module ss -ss.bios_na_eu <US BIOS> -ss.bios_jp <JP BIOS> build/game/disc/xtreme.cue`,
no input, window captured with `screencapture` after 25 s. The game boots and
draws Entry Hills: VDP2 sky gradient, textured terraces, palm and ring sprites.
**Sonic is not visible in that frame**, while Ymir shows him. This is not explained
yet (the qualification harness reads telemetry only from Ymir), so it is an open defect.

![Mednafen boot, 25 s, no input](v6/mednafen-entry-hills-boot.png)

**Not done:** Mednafen timings and the missing-Sonic investigation, physical Saturn, ring collection, hills
(dropped for budget), and anything beyond Entry Hills.

## Commands

```
python3 -m unittest tests.test_jade_concept_v4 tests.test_jade_concept_v5 \
  tests.test_jade_route_audit tests.test_jade_navigation_v5 \
  tests.test_jade_concept_v6 tests.test_jade_entry_hills
python3 tools/warp_jade_concept_v6.py
bash scripts/build-jade-concept-v6-mac.sh
bash scripts/qualify-jade-entry-hills-mac.sh      # add --publish to push evidence
```

## Runs 11–13: VDP1 presentation and off-screen bound (2026-11-29)

Mednafen (headless, SDL dummy driver, `-qtrecord`, 25 s, no input) showed the
panorama, palms and rings but not Sonic or the near ground. Cause: the default
`SAT_VDP1_FRAME_AUTO` swaps every field, so an unfinished VDP1 list was shown
half drawn (Ymir does not model VDP1 draw time). Fixes:

- Game 3f6dd3b: `SAT_VDP1_FRAME_ON_SUBMIT` (same fix as the sm64sd-saturn
  castle). Mednafen now shows Sonic and the full scene. Ymir then reports the
  real cost: idle/jump 20/s, 38–64 late swaps.
- LibSaturn 3856ee4f (local `main`, not pushed):
  `sat_render3d_set_offscreen_scale(1..6)`, default 6 unchanged, plus a host
  test. Host suite: 195 pass; `test_parallel_completion` is skipped on macOS
  (exit 77); `test_vdp1_upload` link failure exists before the change.
- Game 63c0b82: bound 2.

Ymir (`bash scripts/qualify-jade-entry-hills-mac.sh`, evidence 8kgut_uv, local):

| case | p50 | p95 | submissions/s | late swaps |
|---|---|---|---|---|
| idle | 33 | 34 | 29.5 | 0 |
| jump_in_place | 33 | 34 | 30.0 | 0 |
| hud_pages | 33 | 34 | 36.9 | 16 |
| entry_run | 35 | 50 | 25.1 | 36 |

Bound 1 gives entry_run 1 late swap but 20/s (CPU fallback), so 2 is kept.
**entry_run still fails the p95 ≤ 38 ms gate.** The next lever is
subdividing the big ground faces offline. Real hardware has not been run.

## Run 15: paced ON_SUBMIT with overlapped CPU/VDP1 (2026-11-29)

Before this run, the loop's `sat_wait_vblank` made each frame cost CPU
time plus VDP1 time. Shrinking the ground cells did not help: a 9 m cell
gave 1 late swap but a 24 ms scene, so entry_run still ran at 20/s.

LibSaturn 1ace07a3 (local `main`, not pushed) adds three opt-in functions:

- `sat_vdp1_set_min_swap_fields` — a minimum number of fields between
  swaps.
- `sat_vdp1_set_swap_commits_vdp2` — the library commits the VDP2 layers in
  each swap's VBlank.
- `sat_vdp1_wait_swap_requested` — waits until the last list's swap has
  been requested.

Host tests cover the swap-interval logic, the VDP1 hardware model (swaps
exactly two fields apart, no added late swaps, the commit made inside the
VBlank) and API validation. The commit also fixes the existing
`test_vdp1_upload` link failure. Suite: 198 pass;
`test_parallel_completion` is skipped on macOS.

The game drops the loop-top wait. It sets the backdrop after
`sat_vdp1_wait_swap_requested`, then calls `sat_end_frame`.

Ymir (`bash scripts/qualify-jade-entry-hills-mac.sh`, evidence h5gkyg52, local,
game 7cf34e1 + this change, SDK 1ace07a3): **pass**.

| case | p50 | p95 | submissions/s | late swaps |
|---|---|---|---|---|
| idle | 33 | 34 | 31.0 | 0 |
| jump_in_place | 33 | 34 | 30.0 | 0 |
| hud_pages | 33 | 34 | 30.0 | 0 |
| entry_run | 33 | 34 | 30.0 | 0 |

Mednafen 1.32.1 (headless, 25 s, no input): the full scene with Sonic is
drawn. Mednafen gives no timing figures. Real hardware has not been run.
