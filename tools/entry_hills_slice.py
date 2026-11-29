"""Saturn Entry Hills vertical slice (M5): pure-Python geometry from the V6 manifest.

Only the ENTRY HILLS region of assets/levels/jade_gully_concept_v6.json is
built, in metres (1 concept unit = 1 m), Blender RH Z-up. The Blender script
tools/create_jade_entry_hills.py instantiates these meshes and exports them
through the LibSaturn Blender Toolkit; host tests check the budgets here.

Budget: at most 448 render triangles and 448 collision triangles after the
stage baker triangulates quads (tools/bake_greybox.py MAX_FACES), every
coordinate inside +/-256 m, exactly one spawn and one goal.

Painted checker: each terrace top is a grid of cells alternating the
`eh_grass_a` / `eh_grass_b` materials; cliffs alternate `eh_cliff_a` /
`eh_cliff_b`. Object-name suffixes select the texture slot in the baker.
Hills, the village and everything beyond Entry Hills are deliberately absent.
"""
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import jade_concept_v4_geometry as geo  # noqa: E402

MANIFEST = ROOT / 'assets/levels/jade_gully_concept_v6.json'
REGION = 'entry_hills'
MAX_TRIANGLES = 448
LIMIT_M = 256.0
FOOTPRINT = .92          # terrace footprint as a fraction of manifest size
SKIRT_DEPTH = 7.0         # Ymir run 3: 10 m cliffs cost 18 ms VDP1 flush up close
ROUTE_LIFT = .6          # manifest route height above terrace tops
GOAL_ROUTE_INDEX = 5     # main route station on Entry Upper, end of the slice
RING_SPACING = 8.0        # m; each ring is one VDP1 sprite quad
MIN_CELL = 12.0          # m; Ymir run 1 at 9.5 m measured p95 50 ms
WATERFALL_DROP = 14.0    # painted falls run 40+ m; the slice shows the top
PALMS = ((-114.0, 14.0), (-70.0, 20.0), (-110.0, 72.0))


def load(path=MANIFEST):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def triangles(faces):
    return sum(len(f) - 2 for f in faces)


def _squircle(u, v):
    """Square [-1,1]^2 -> rounded rectangle (half square, half disc)."""
    du = u * math.sqrt(max(0.0, 1 - v * v / 2))
    dv = v * math.sqrt(max(0.0, 1 - u * u / 2))
    return (u + du) / 2, (v + dv) / 2


def _inside_footprint(t, x, y):
    hw, hh = t['size'][0] / 2 * FOOTPRINT, t['size'][1] / 2 * FOOTPRINT
    dx, dy = (x - t['center'][0]) / hw, (y - t['center'][1]) / hh
    return dx ** 4 + dy ** 4 <= 1.0


def _inside_ellipse(c, size, x, y):
    return ((x - c[0]) / (size[0] / 2)) ** 2 + ((y - c[1]) / (size[1] / 2)) ** 2 <= 1.0


def _orient(verts, face, want):
    """Return face wound so its normal points along `want` (x, y, z)."""
    a, b, c = (verts[i] for i in face[:3])
    u = [b[k] - a[k] for k in range(3)]
    v = [c[k] - a[k] for k in range(3)]
    n = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
    return face if sum(n[k] * want[k] for k in range(3)) >= 0 else tuple(reversed(face))


class Mesh:
    def __init__(self, name, collision=False):
        self.name, self.collision = name, collision
        self.verts, self.faces = [], []

    def add(self, points, want):
        base = len(self.verts)
        self.verts.extend(points)
        self.faces.append(_orient(self.verts, tuple(range(base, base + len(points))), want))


def terrace_meshes(t, higher, pools, cell):
    """Checker top (grass A/B + water cells) and tapered cliff skirt."""
    cx, cy = t['center']
    hw, hh = t['size'][0] / 2 * FOOTPRINT, t['size'][1] / 2 * FOOTPRINT
    nx, ny = max(2, round(2 * hw / cell)), max(2, round(2 * hh / cell))
    z = float(t['top'])

    def p(i, j):
        u, v = _squircle(2 * i / nx - 1, 2 * j / ny - 1)
        return (round(cx + u * hw, 3), round(cy + v * hh, 3), z)

    keep = {}
    for i in range(nx):
        for j in range(ny):
            corners = (p(i, j), p(i + 1, j), p(i + 1, j + 1), p(i, j + 1))
            mx = sum(c[0] for c in corners) / 4
            my = sum(c[1] for c in corners) / 4
            if any(_inside_footprint(h, mx, my) for h in higher):
                continue
            water = any(_inside_ellipse(q['center'], q['size'], mx, my) for q in pools)
            keep[(i, j)] = (corners, 'water' if water else ('a' if (i + j) % 2 == 0 else 'b'))
    tops = {k: Mesh(f"{t['id']}_top_eh_{m}", collision=True)
            for k, m in (('a', 'grass_a'), ('b', 'grass_b'), ('water', 'water'))}
    for corners, kind in keep.values():
        tops[kind].add(list(corners), (0, 0, 1))
    skirts = {'a': Mesh(f"{t['id']}_skirt_eh_cliff_a"), 'b': Mesh(f"{t['id']}_skirt_eh_cliff_b")}
    serial = 0
    for (i, j), (corners, _) in sorted(keep.items()):
        for di, dj, a, b in ((0, -1, 0, 1), (1, 0, 1, 2), (0, 1, 2, 3), (-1, 0, 3, 0)):
            if (i + di, j + dj) in keep:
                continue
            pa, pb = corners[a], corners[b]
            mx, my = (pa[0] + pb[0]) / 2, (pa[1] + pb[1]) / 2
            if any(_inside_footprint(h, mx, my) for h in higher):
                continue
            ba = (round(cx + (pa[0] - cx) * .7, 3), round(cy + (pa[1] - cy) * .7, 3), z - SKIRT_DEPTH)
            bb = (round(cx + (pb[0] - cx) * .7, 3), round(cy + (pb[1] - cy) * .7, 3), z - SKIRT_DEPTH)
            skirts['a' if serial % 2 == 0 else 'b'].add([pa, pb, bb, ba], (mx - cx, my - cy, 0))
            serial += 1
    return [m for m in (*tops.values(), *skirts.values()) if m.faces]


def ramp_mesh(slope, segments=3):
    (x0, y0, z0), (x1, y1, z1) = slope['from'], slope['to']
    length = math.hypot(x1 - x0, y1 - y0)
    rx, ry = (y1 - y0) / length * slope['width'] / 2, -(x1 - x0) / length * slope['width'] / 2
    m = Mesh(f"{slope['id']}_ramp_eh_grass_b", collision=True)
    for k in range(segments):
        t0, t1 = k / segments, (k + 1) / segments
        a = [x0 + (x1 - x0) * t0, y0 + (y1 - y0) * t0, z0 + (z1 - z0) * t0 + .05]
        b = [x0 + (x1 - x0) * t1, y0 + (y1 - y0) * t1, z0 + (z1 - z0) * t1 + .05]
        quad = [(a[0] - rx, a[1] - ry, a[2]), (a[0] + rx, a[1] + ry, a[2]),
                (b[0] + rx, b[1] + ry, b[2]), (b[0] - rx, b[1] - ry, b[2])]
        m.add([tuple(round(c, 3) for c in q) for q in quad], (0, 0, 1))
    return m


def arch_meshes(arch):
    verts, faces, mats = geo.arch(arch['center'][0], arch['center'][1], arch['base_z'],
                                  arch['radius'], arch['thickness'], arch['width'], segments=5)
    names = {0: 'eh_grass_a', 1: 'eh_cliff_a', 2: 'eh_soil'}
    out = {}
    for f, mat in zip(faces, mats):
        m = out.setdefault(mat, Mesh(f"{arch['id']}_{names[mat]}"))
        base = len(m.verts)
        m.verts.extend(tuple(round(c, 3) for c in verts[i]) for i in f)
        m.faces.append(tuple(range(base, base + len(f))))
    return list(out.values())


def waterfall_mesh(fall, terraces):
    """Hang the fall on the south (camera-facing) edge of its terrace."""
    x, y, z = fall['top']
    w = fall['width'] / 2
    owner = min(terraces, key=lambda t: abs(t['top'] - z) + abs(t['center'][0] - x) * .01)
    while not _inside_footprint(owner, x, y + .5) and y < owner['center'][1]:
        y += .5
    y -= .3
    m = Mesh(f"{fall['id']}_eh_water")
    m.add([(x - w, y, z), (x + w, y, z), (x + w, y, z - WATERFALL_DROP),
           (x - w, y, z - WATERFALL_DROP)], (0, -1, 0))
    return m


def palm_meshes(k, x, y, z):
    h, r = 7.0, .55
    trunk, crown = Mesh(f'palm_{k}_trunk_eh_bark'), Mesh(f'palm_{k}_crown_eh_leaves')
    ring = [(x + r * math.cos(a), y + r * math.sin(a)) for a in (0, 2 * math.pi / 3, 4 * math.pi / 3)]
    for i in range(3):
        (ax, ay), (bx, by) = ring[i], ring[(i + 1) % 3]
        crown_lean = .8
        trunk.add([(round(ax, 3), round(ay, 3), z), (round(bx, 3), round(by, 3), z),
                   (round(bx + crown_lean, 3), round(by, 3), z + h),
                   (round(ax + crown_lean, 3), round(ay, 3), z + h)],
                  ((ax + bx) / 2 - x, (ay + by) / 2 - y, 0))
    cx, top = x + .8, z + h
    rim = [(round(cx + 4.2 * math.cos(a), 3), round(y + 4.2 * math.sin(a), 3), top - .8)
           for a in (k * .7 + q * math.pi / 2 for q in range(4))]
    for i in range(4):
        a, b = rim[i], rim[(i + 1) % 4]
        crown.add([a, b, (cx, y, top + 1.4)], (0, 0, 1))
        crown.add([b, a, (cx, y, top - 1.6)], (0, 0, -1))
    return [trunk, crown]


def surface_height(terraces, x, y, slopes=()):
    """Highest walkable top (terrace or ramp) under (x, y), or None."""
    best = None
    for t in terraces:
        if _inside_footprint(t, x, y):
            best = max(best, t['top']) if best is not None else t['top']
    for sl in slopes:
        (x0, y0, z0), (x1, y1, z1) = sl['from'], sl['to']
        dx, dy = x1 - x0, y1 - y0
        length2 = dx * dx + dy * dy
        t = ((x - x0) * dx + (y - y0) * dy) / length2
        side = abs((x - x0) * dy - (y - y0) * dx) / math.sqrt(length2)
        if 0 <= t <= 1 and side <= sl['width'] / 2:
            z = z0 + (z1 - z0) * t
            best = max(best, z) if best is not None else z
    return best


def entities(data, terraces):
    route = data['routes'][0]['points'][:GOAL_ROUTE_INDEX + 1]
    sx, sy, sz = data['start']
    out = [{'id': 'spawn', 'kind': 'player_spawn', 'position': (sx, sy, sz + .5)}]
    gx, gy, gz = route[GOAL_ROUTE_INDEX]
    out.append({'id': 'goal', 'kind': 'goal', 'position': (gx, gy, gz - ROUTE_LIFT + .5)})
    n = 0
    for a, b in zip(route, route[1:]):
        steps = max(1, int(math.dist(a[:2], b[:2]) // RING_SPACING))
        for s in range(1, steps + 1):
            t = s / (steps + 1)
            x, y = a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t
            z = a[2] + (b[2] - a[2]) * t - ROUTE_LIFT + 1.5
            out.append({'id': f'ring_{n:02d}', 'kind': 'ring', 'position': (x, y, z)})
            n += 1
    region = next(r['rect'] for r in data['regions'] if r['id'] == REGION)
    inside = lambda p: region[0] <= p[0] <= region[2] and region[1] <= p[1] <= region[3]  # noqa: E731
    for k, p in enumerate(q for q in data['springs'] if inside(q)):
        out.append({'id': f'spring_{k}', 'kind': 'spring', 'position': (p[0], p[1], p[2] + .3)})
    for k, p in enumerate(q for q in data['monitors'] if inside(q)):
        out.append({'id': f'monitor_{k}', 'kind': 'prop', 'position': (p[0], p[1], p[2] + .8)})
    return [dict(e, position=tuple(round(c, 3) for c in e['position'])) for e in out]


def build(data=None, cell=None):
    """Return (meshes, entities, report). Picks the finest cell size in budget."""
    data = data or load()
    terraces = sorted((t for t in data['terraces'] if t.get('region') == REGION),
                      key=lambda t: -t['top'])
    pools = [p for p in data['pools'] if p.get('region', REGION) == REGION
             and any(_inside_footprint(t, *p['center']) for t in terraces)]
    fixed = [ramp_mesh(s) for s in data['slopes'] if s['region'] == REGION]
    fixed += [m for a in data['arches'] if a['region'] == REGION for m in arch_meshes(a)]
    fixed += [waterfall_mesh(f, terraces) for f in data['waterfalls'] if f['region'] == REGION]
    for k, (x, y) in enumerate(PALMS):
        z = surface_height(terraces, x, y)
        if z is None:
            raise ValueError(f'palm {k} not on a terrace')
        fixed += palm_meshes(k, x, y, z)
    sizes = [cell] if cell else [c / 2 for c in range(int(MIN_CELL * 2), 41)]
    for size in sizes:
        meshes = list(fixed)
        for idx, t in enumerate(terraces):
            meshes += terrace_meshes(t, terraces[:idx], pools, size)
        render = sum(triangles(m.faces) for m in meshes)
        collision = sum(triangles(m.faces) for m in meshes if m.collision)
        if render <= MAX_TRIANGLES and collision <= MAX_TRIANGLES:
            break
    else:
        raise ValueError('Entry Hills does not fit the 448-triangle budget')
    ents = entities(data, terraces)
    report = {'cell_m': size, 'render_triangles': render, 'collision_triangles': collision,
              'render_vertices': sum(len(m.verts) for m in meshes),
              'meshes': len(meshes), 'entities': len(ents),
              'terraces': [t['id'] for t in terraces]}
    check(meshes, ents)
    return meshes, ents, report


def check(meshes, ents):
    for m in meshes:
        for v in m.verts:
            if any(abs(c) > LIMIT_M for c in v):
                raise ValueError(f'{m.name}: coordinate outside +/-256 m')
        for f in m.faces:
            if len(f) not in (3, 4):
                raise ValueError(f'{m.name}: only tris/quads')
    kinds = [e['kind'] for e in ents]
    if kinds.count('player_spawn') != 1 or kinds.count('goal') != 1 or len(ents) > 64:
        raise ValueError('entity contract')


def check_bake(greybox_h, collision_h):
    """Verify the SH-2 headers the stage baker produced for this slice."""
    import re
    def count(text, macro):
        return int(re.search(r'^#define\s+' + macro + r'\s+(\d+)u', text, re.M).group(1))
    g, c = Path(greybox_h).read_text(), Path(collision_h).read_text()
    _, ents, report = build()
    result = {'render_triangles': count(g, 'STAGE_FACE_COUNT'),
              'collision_triangles': count(c, 'COLLISION_FACE_COUNT'),
              'entities': count(g, 'STAGE_ENTITY_COUNT')}
    if result['render_triangles'] != report['render_triangles'] or result['render_triangles'] > MAX_TRIANGLES:
        raise ValueError(f'render triangles {result} vs {report}')
    if result['collision_triangles'] != report['collision_triangles']:
        raise ValueError(f'collision triangles {result} vs {report}')
    if result['entities'] != len(ents):
        raise ValueError('entity count mismatch')
    print('[entry-hills] baked slice verified:', result)
    return result


if __name__ == '__main__':
    if len(sys.argv) == 4 and sys.argv[1] == '--check-bake':
        check_bake(sys.argv[2], sys.argv[3])
    else:
        print(json.dumps(build()[2], indent=2))
