#!/usr/bin/env python3
"""Bake ORIGINAL Entry Hills 64x64 VDP1 indexed8 textures from the V6 palette.

M5 of the V6 painting match. The colours are the class means measured on the
approved painting by tools/score_jade_concept.py (no pixels are copied from
the painting or from any third-party texture); patterns are deterministic
integer noise written here. Output has the same symbols as
tools/bake_stage_textures.py (stage_palette / stage_fallback_rgb /
stage_pixels[8][4096]) so src/stage_textures.c uploads it unchanged:
8 x 4096 = 32,768 bytes of VDP1 VRAM and one 256-entry CRAM bank.

Each Saturn face shows the WHOLE 64x64 texture (no UVs), and the stage baker
triangulates quads, so textures carry no borders or cell grids: the painted
checker is produced by alternating grass A / grass B materials per terrain
cell in tools/create_jade_entry_hills.py.

  python3 tools/bake_entry_hills_textures.py OUT.h [--preview DIR]
"""
import argparse
import math
import struct
import zlib
from pathlib import Path

SIZE = 64
COLORS_PER_TEXTURE = 31
# Slot order is the stage baker's colour index (tools/bake_greybox.py PALETTE).
# (name, base sRGB, shade sRGB, highlight sRGB, pattern)
TEXTURES = (
    ('grass_a', (112, 184, 44), (92, 160, 34), (150, 214, 70), 'blades'),
    ('bark_thatch', (176, 122, 52), (128, 84, 36), (222, 178, 84), 'fibre'),
    ('cliff_a', (196, 104, 46), (160, 82, 36), (232, 140, 72), 'strata'),
    ('leaves', (26, 84, 40), (14, 56, 26), (56, 120, 50), 'leaves'),
    ('cliff_b', (124, 64, 30), (96, 48, 22), (156, 86, 42), 'strata'),
    ('water', (70, 118, 214), (44, 86, 186), (190, 220, 252), 'ripples'),
    ('grass_b', (74, 146, 30), (58, 124, 22), (104, 174, 48), 'blades'),
    ('soil', (66, 44, 30), (46, 30, 22), (92, 64, 40), 'strata'),
)


def _hash(x, y, seed):
    h = (x * 374761393 + y * 668265263 + seed * 2246822519) & 0xffffffff
    h = ((h ^ (h >> 13)) * 1274126177) & 0xffffffff
    return (h ^ (h >> 16)) & 0xffff


def _value_noise(x, y, cell, seed):
    """Tileable bilinear value noise in [0, 65535] (period SIZE)."""
    n = SIZE // cell
    gx, gy = x // cell, y // cell
    fx, fy = x % cell, y % cell
    a = _hash(gx % n, gy % n, seed)
    b = _hash((gx + 1) % n, gy % n, seed)
    c = _hash(gx % n, (gy + 1) % n, seed)
    d = _hash((gx + 1) % n, (gy + 1) % n, seed)
    top = a * (cell - fx) + b * fx
    bot = c * (cell - fx) + d * fx
    return (top * (cell - fy) + bot * fy) // (cell * cell)


def _mix(c0, c1, t):
    """t in [0, 256]."""
    return tuple((p * (256 - t) + q * t + 128) >> 8 for p, q in zip(c0, c1))


def texture_rgb(index):
    name, base, shade, light, pattern = TEXTURES[index]
    out = []
    for y in range(SIZE):
        for x in range(SIZE):
            n = (_value_noise(x, y, 16, index) * 5 + _value_noise(x, y, 4, index + 40) * 3) >> 11
            # n in [0, 255]: broad painterly mottling.
            c = _mix(shade, base, min(256, 64 + n))
            h = _hash(x, y, index + 99)
            if pattern == 'blades':
                # Coherent blade strokes on an 8 px lattice: each cell may hold
                # one 2 px wide, slanted 5 px stroke (light) with a dark twin.
                # Single random dots read as speckle at Saturn scale.
                cx, cy = x // 8, y // 8
                hc = _hash(cx, cy, index + 77)
                if hc % 3 == 0:
                    bx, by = 1 + (hc >> 4) % 5, 1 + (hc >> 8) % 2
                    lx, ly = x % 8 - bx - (y % 8) // 3, y % 8 - by
                    if 0 <= ly < 5 and lx in (0, 1):
                        c = light
                    elif 0 <= ly < 5 and lx == 2 and hc % 2 == 0:
                        c = shade
            elif pattern == 'strata':
                band = (y + (_value_noise(x, 0, 16, index + 7) >> 13)) % 16
                if band in (0, 1):
                    c = _mix(c, shade, 200)
                elif band == 8:
                    c = _mix(c, light, 120)
            elif pattern == 'leaves':
                if (x * 3 + y * 5 + (h & 7)) % 11 == 0:
                    c = light
                elif h % 5 == 0:
                    c = shade
            elif pattern == 'fibre':
                if (x + (h & 3)) % 6 == 0:
                    c = shade
                elif (x + y // 3) % 9 == 0:
                    c = light
            elif pattern == 'ripples':
                wave = (y * 4 + (_value_noise(x, y, 16, index + 3) >> 11)) % 64
                if wave < 3:
                    c = _mix(c, light, 170)
                elif 18 <= wave < 22:
                    c = _mix(c, shade, 160)
            out.append(c)
    return name, out


def _quantize(pixels):
    """Deterministic: keep up to 31 most frequent RGB555 colours, then map."""
    def to555(c):
        return tuple(v >> 3 for v in c)
    q = [to555(c) for c in pixels]
    freq = {}
    for c in q:
        freq[c] = freq.get(c, 0) + 1
    chosen = sorted(freq, key=lambda c: (-freq[c], c))[:COLORS_PER_TEXTURE]
    cache = {}

    def nearest(c):
        if c not in cache:
            cache[c] = min(range(len(chosen)), key=lambda i: (
                sum((c[k] - chosen[i][k]) ** 2 for k in range(3)), i))
        return cache[c]
    return chosen, [nearest(c) + 1 for c in q]


def rgb555(c5):
    r, g, b = c5
    return 0x8000 | (b << 10) | (g << 5) | r


RING_SIZE = 32
RING_BAND = 1            # shares the bark/thatch palette band (gold family)
RING_FIRST_SLOT = 24     # band slots 24..30 hold the ring's own colours
RING_COLOURS = ((120, 72, 8), (196, 132, 16), (240, 188, 32), (255, 228, 96), (255, 250, 200))


def ring_pixels():
    """ORIGINAL 32x32 ring sprite: index 0 is VDP1-transparent outside and in
    the hole; a shaded gold annulus with a top-left highlight. Returns band
    palette slots (0 = transparent) per pixel."""
    out = []
    c = (RING_SIZE - 1) / 2
    for y in range(RING_SIZE):
        for x in range(RING_SIZE):
            dx, dy = x - c, y - c
            r = math.hypot(dx, dy)
            if r > 15.2 or r < 8.6:
                out.append(0)
                continue
            light = (-dx - dy) / (r + 1e-6)        # lit from the top left
            edge = r > 14.2 or r < 9.6
            level = 0 if edge else 1 + int(max(0.0, min(2.99, 1.5 + 1.5 * light)))
            if not edge and 11.0 < r < 12.6 and light > .55:
                level = 4
            out.append(RING_FIRST_SLOT + level)
    return out


PALM_SIZE = 64
PALM_BAND = 3            # shares the leaves band (8 colours used)
PALM_FIRST_SLOT = 20     # band slots 20..26 hold the palm's own colours
PALM_COLOURS = ((10, 52, 20), (24, 96, 30), (56, 150, 40), (130, 200, 70),   # fronds
                (78, 48, 22), (134, 88, 40), (190, 140, 72))                 # trunk


def palm_pixels():
    """ORIGINAL 64x64 palm sprite (index 0 transparent): a ringed, gently
    curved trunk and six drooping, two-tone fronds. Band slots per pixel."""
    img = [0] * (PALM_SIZE * PALM_SIZE)

    def put(x, y, slot):
        x, y = int(round(x)), int(round(y))
        if 0 <= x < PALM_SIZE and 0 <= y < PALM_SIZE:
            img[y * PALM_SIZE + x] = PALM_FIRST_SLOT + slot
    # Trunk: from (31, 63) curving to the crown at (36, 22).
    for i in range(0, 42):
        t = i / 41
        cx = 31 + 5 * t * t
        cy = 63 - 41 * t
        half = 2.8 - 1.2 * t
        for dx in range(-3, 4):
            if abs(dx) <= half:
                ring = (i // 3) % 2 == 0
                slot = 6 if dx < -half + 1.2 else (4 if ring or dx > half - 1 else 5)
                put(cx + dx, cy, slot)
    # Fronds: eight drooping arcs around the crown, drawn as tapered discs
    # with notched leaflet edges; lit (top) side lighter.
    crown = (36.0, 20.0)
    fronds = ((-168, 25, 14), (-140, 22, 9), (-112, 17, 5), (-78, 16, 5),
              (-45, 22, 9), (-12, 26, 14), (150, 18, 12), (30, 18, 12))
    for deg, length, droop in fronds:
        a = math.radians(deg)
        dx, dy = math.cos(a), math.sin(a)
        steps = int(length * 3)
        for i in range(steps):
            t = i / steps
            px = crown[0] + dx * length * t
            py = crown[1] + dy * length * t + droop * t * t
            width = 3.6 * (1 - t) + .8
            notch = (i % 5) < 2 and t > .2
            r = width - (1.2 if notch else 0)
            for oy in range(-5, 6):
                for ox in range(-5, 6):
                    d = math.hypot(ox, oy)
                    if d > r:
                        continue
                    slot = 3 if oy < -r / 2 else (0 if oy > r / 2 else (2 if t < .55 else 1))
                    put(px + ox, py + oy, slot)
    for cx, cy in ((34, 24), (38, 24), (36, 26)):         # coconuts
        for ox in (0, 1):
            for oy in (0, 1):
                put(cx + ox, cy + oy, 4)
    return img


def build():
    palette = [0x8000] * 256
    pixels, fallback, summary, rgb = [], [], [], []
    for i in range(len(TEXTURES)):
        name, px = texture_rgb(i)
        colours, slots = _quantize(px)
        if len(set(slots)) < 4:
            raise ValueError(f'texture {name} lacks detail')
        for j, c in enumerate(colours):
            palette[i * 32 + 1 + j] = rgb555(c)
        pixels.append([i * 32 + s for s in slots])
        fallback.append(rgb555(colours[0]))
        rgb.append([tuple(v << 3 for v in colours[s - 1]) for s in slots])
        summary.append((name, len(set(slots))))
    if len(set(pixels[RING_BAND])) >= RING_FIRST_SLOT:
        raise ValueError('ring colours would overlap the bark/thatch band')
    for k, c in enumerate(RING_COLOURS):
        palette[RING_BAND * 32 + RING_FIRST_SLOT + k] = rgb555(tuple(v >> 3 for v in c))
    if len(set(pixels[PALM_BAND])) >= PALM_FIRST_SLOT:
        raise ValueError('palm colours would overlap the leaves band')
    for k, c in enumerate(PALM_COLOURS):
        palette[PALM_BAND * 32 + PALM_FIRST_SLOT + k] = rgb555(tuple(v >> 3 for v in c))
    return palette, pixels, fallback, summary, rgb


def _arr(values, wrap, width):
    return '\n'.join('    ' + ', '.join(f'0x{v:0{width}X}u' for v in values[j:j + wrap]) + ','
                     for j in range(0, len(values), wrap))


def emit(palette, pixels, fallback):
    lines = [
        '/* AUTOGENERATED by tools/bake_entry_hills_textures.py: ORIGINAL procedural',
        ' * Entry Hills textures in the V6 painting-measured palette. Not copied art.',
        ' * Eight 64x64 indexed8 patterns / one 256-entry RGB555 palette bank. */',
        '#ifndef XTREME_GENERATED_STAGE_TEXTURE_DATA_H',
        '#define XTREME_GENERATED_STAGE_TEXTURE_DATA_H',
        'static const uint16_t stage_palette[256] = {', _arr(palette, 8, 4), '};',
        'static const uint16_t stage_fallback_rgb[8] = {', _arr(fallback, 8, 4), '};',
        'static const uint8_t stage_pixels[8][4096] = {',
    ]
    for (name, *_), values in zip(TEXTURES, pixels):
        lines += [f'  {{ /* {name} */', _arr(values, 16, 2), '  },']
    lines += ['};', '#endif', '']
    return '\n'.join(lines)


def emit_ring():
    px = [0 if p == 0 else RING_BAND * 32 + p for p in ring_pixels()]
    return '\n'.join([
        '/* AUTOGENERATED by tools/bake_entry_hills_textures.py: ORIGINAL 32x32',
        ' * indexed8 ring and 64x64 palm sprites (index 0 transparent), stage palette bank. */',
        '#ifndef XTREME_GENERATED_ENTRY_RING_DATA_H',
        '#define XTREME_GENERATED_ENTRY_RING_DATA_H',
        f'#define ENTRY_RING_SIZE {RING_SIZE}u',
        'static const uint8_t entry_ring_pixels[%d] = {' % (RING_SIZE * RING_SIZE),
        _arr(px, 16, 2), '};',
        f'#define ENTRY_PALM_SIZE {PALM_SIZE}u',
        'static const uint8_t entry_palm_pixels[%d] = {' % (PALM_SIZE * PALM_SIZE),
        _arr([0 if p == 0 else PALM_BAND * 32 + p for p in palm_pixels()], 16, 2), '};',
        '#endif', ''])


def write_png(path, width, height, rgb_rows):
    raw = b''.join(b'\x00' + bytes(v for px in row for v in px) for row in rgb_rows)

    def chunk(tag, data):
        return struct.pack('>I', len(data)) + tag + data + struct.pack('>I', zlib.crc32(tag + data) & 0xffffffff)
    path.write_bytes(b'\x89PNG\r\n\x1a\n' + chunk(b'IHDR', struct.pack('>IIBBBBB', width, height, 8, 2, 0, 0, 0))
                     + chunk(b'IDAT', zlib.compress(raw, 9)) + chunk(b'IEND', b''))


def preview(directory, rgb):
    """Contact sheet of the quantized (RGB555) textures, 2x scale."""
    directory.mkdir(parents=True, exist_ok=True)
    scale, gap = 2, 4
    w = len(rgb) * (SIZE * scale + gap)
    rows = []
    for y in range(SIZE * scale):
        row = []
        for px in rgb:
            for x in range(SIZE * scale):
                row.append(px[(y // scale) * SIZE + x // scale])
            row.extend([(255, 255, 255)] * gap)
        rows.append(row)
    write_png(directory / 'entry-hills-textures.png', w, SIZE * scale, rows)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('output', type=Path)
    p.add_argument('--preview', type=Path)
    p.add_argument('--ring-output', type=Path)
    a = p.parse_args()
    palette, pixels, fallback, summary, rgb = build()
    a.output.parent.mkdir(parents=True, exist_ok=True)
    a.output.write_text(emit(palette, pixels, fallback), encoding='ascii')
    if a.ring_output:
        a.ring_output.parent.mkdir(parents=True, exist_ok=True)
        a.ring_output.write_text(emit_ring(), encoding='ascii')
    if a.preview:
        preview(a.preview, rgb)
        rp = ring_pixels()
        sky = (90, 130, 220)
        rows = [[sky if rp[y // 4 * RING_SIZE + x // 4] == 0 else
                 RING_COLOURS[rp[y // 4 * RING_SIZE + x // 4] - RING_FIRST_SLOT]
                 for x in range(RING_SIZE * 4)] for y in range(RING_SIZE * 4)]
        write_png(a.preview / 'entry-hills-ring.png', RING_SIZE * 4, RING_SIZE * 4, rows)
        pp = palm_pixels()
        rows = [[sky if pp[y // 4 * PALM_SIZE + x // 4] == 0 else
                 PALM_COLOURS[pp[y // 4 * PALM_SIZE + x // 4] - PALM_FIRST_SLOT]
                 for x in range(PALM_SIZE * 4)] for y in range(PALM_SIZE * 4)]
        write_png(a.preview / 'entry-hills-palm.png', PALM_SIZE * 4, PALM_SIZE * 4, rows)
    for name, used in summary:
        print(f'[entry-hills] {name}: {used} INDEX8 colours (original procedural)')
    print('[entry-hills] VDP1 total: 8 x 64x64 = 32,768 bytes; one 256-colour CRAM bank')


if __name__ == '__main__':
    main()
