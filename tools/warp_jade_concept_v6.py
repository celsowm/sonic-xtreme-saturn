"""Derive the V6 Jade Gully manifest by warping V4/V5 layout onto the painting.

The approved painting is an illustrated map, not a true perspective, so no
single camera can make every landmark land where it is painted (the best
rigid refit leaves ~77 px RMS). V6 keeps the fitted V4 reference camera and
moves the WORLD instead:

1. Each annotated keypoint's painted pixel is back-projected through the
   reference camera onto the horizontal plane at the landmark's own height,
   giving the XY where the landmark must be to appear where it is painted.
2. A ridge-regularised Gaussian radial-basis displacement field is solved
   so it approximates those XY offsets at the keypoints (without overshoot) and decays to zero far away.
3. The same field moves every coordinate in the manifest (terraces,
   islands, routes, walkways, huts, falls, props...). Heights are kept.
   Because nearby points move together, routes and walkway endpoints stay
   connected; validators and the navigation compiler re-check that.

  python3 tools/warp_jade_concept_v6.py            # writes the v6 manifest
"""
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools.score_jade_concept import ANNOTATION, _cross, _dot, _norm, _sub, project  # noqa: E402

SOURCE = ROOT / 'assets/levels/jade_gully_concept_v4.json'
TARGET = ROOT / 'assets/levels/jade_gully_concept_v6.json'
SIGMA = 45.0          # world units; huts are 30-50 apart
RIDGE = 0.05          # regularisation: trades exactness for no overshoot
POINT_KEYS = {'center', 'top', 'base', 'deck', 'from', 'to', 'start', 'goal'}
POINT_LISTS = {'routes', 'walkways', 'canyon_river', 'canyon_rim_stations',
               'monitors', 'springs', 'stars'}


def back_project(px, z, camera, width, height, sensor=36.0):
    """World XY on plane Z=z seen at pixel px from the look-at camera."""
    loc, target, lens = camera['location'], camera['target'], camera['lens']
    f = _norm(_sub(target, loc))
    right = _norm(_cross(f, (0.0, 0.0, 1.0)))
    up = _cross(right, f)
    fpx = lens / sensor * max(width, height)
    a = (px[0] - width / 2) / fpx
    b = -(px[1] - height / 2) / fpx
    ray = tuple(f[i] + a * right[i] + b * up[i] for i in range(3))
    t = (z - loc[2]) / ray[2]
    return (loc[0] + t * ray[0], loc[1] + t * ray[1])


def solve_field(annotation, sigma=SIGMA):
    """Return (centres, alphas) of an exact Gaussian RBF displacement field."""
    import numpy as np
    w, h = annotation['image_size']
    cam = annotation['camera']
    centres, offsets = [], []
    for k in annotation['keypoints']:
        if k.get('warp', True) is False:
            continue
        wx, wy, wz = k['world']
        tx, ty = back_project(k['painting_px'], wz, cam, w, h)
        centres.append((wx, wy))
        offsets.append((tx - wx, ty - wy))
    c = np.array(centres, dtype=float)
    d = np.array(offsets, dtype=float)
    r2 = ((c[:, None, :] - c[None, :, :]) ** 2).sum(-1)
    phi = np.exp(-r2 / (sigma * sigma)) + RIDGE * np.eye(len(c))
    alpha = np.linalg.solve(phi, d)
    return c, alpha


def displacement(field, x, y, sigma=SIGMA):
    import numpy as np
    c, alpha = field
    wts = np.exp(-(((c - (x, y)) ** 2).sum(-1)) / (sigma * sigma))
    dx, dy = wts @ alpha
    return float(dx), float(dy)


def warp_point(field, p):
    dx, dy = displacement(field, p[0], p[1])
    out = list(p)
    out[0] = round(p[0] + dx, 2)
    out[1] = round(p[1] + dy, 2)
    return out


def _is_point(v):
    return isinstance(v, list) and len(v) in (2, 3) and all(isinstance(x, (int, float)) for x in v)


def warp(data, field):
    out = json.loads(json.dumps(data))

    def visit(node, key=None, in_list=False):
        if isinstance(node, dict):
            for k, v in list(node.items()):
                if k in POINT_KEYS and _is_point(v):
                    node[k] = warp_point(field, v)
                elif k == 'rect' and isinstance(v, list) and len(v) == 4:
                    corners = [warp_point(field, p) for p in
                               ([v[0], v[1]], [v[2], v[1]], [v[0], v[3]], [v[2], v[3]])]
                    node[k] = [round(min(p[0] for p in corners), 2), round(min(p[1] for p in corners), 2),
                               round(max(p[0] for p in corners), 2), round(max(p[1] for p in corners), 2)]
                else:
                    visit(v, k, in_list or k in POINT_LISTS)
        elif isinstance(node, list):
            for i, v in enumerate(node):
                if in_list and _is_point(v):
                    node[i] = warp_point(field, v)
                else:
                    visit(v, key, in_list)

    for k, v in out.items():
        if k in ('world_bounds', 'overlay', 'render'):
            continue
        if k in ('start', 'goal'):
            out[k] = warp_point(field, v)
        else:
            visit(v, k, k in POINT_LISTS)
    # Short connector planks keep their authored length (the field may
    # compress them below the validator's minimum walkway length).
    for src, dst in zip(data['walkways'], out['walkways']):
        if 'from' not in src:
            continue
        before = math.dist(src['from'], src['to'])
        after = math.dist(dst['from'], dst['to'])
        if before < 10 and after < before and after > 1e-6:
            mid = [(a + b) / 2 for a, b in zip(dst['from'], dst['to'])]
            k = before / after
            dst['from'] = [round(m + (a - m) * k, 2) for a, m in zip(dst['from'], mid)]
            dst['to'] = [round(m + (b - m) * k, 2) for b, m in zip(dst['to'], mid)]
    # Warped region rectangles may overlap, as the painted regions do; the
    # validator assigns overlapping route stations in painting order.
    # Painting-specific presentation values that are not positions.
    for path, value in annotation_overrides().items():
        node = out
        keys = path.split('.')
        for key in keys[:-1]:
            node = node[key]
        node[keys[-1]] = value
    out['schema_version'] = 6
    out['status'] = ('V6 painting-warped layout (derived from schema 4 by '
                     'tools/warp_jade_concept_v6.py); offline art only')
    return out


def annotation_overrides():
    return json.loads(ANNOTATION.read_text(encoding='utf-8')).get('overrides', {})


def residuals(annotation, warped_keypoints):
    w, h = annotation['image_size']
    return {k['id']: math.hypot(*(a - b for a, b in zip(project(p, annotation['camera'], w, h), k['painting_px'])))
            for k, p in zip(annotation['keypoints'], warped_keypoints)}


def main():
    ann = json.loads(ANNOTATION.read_text(encoding='utf-8'))
    data = json.loads(SOURCE.read_text(encoding='utf-8'))
    field = solve_field(ann)
    out = warp(data, field)
    TARGET.write_text(json.dumps(out, indent=2) + '\n', encoding='utf-8')
    moved = [warp_point(field, k['world']) for k in ann['keypoints']]
    res = residuals(ann, moved)
    print(json.dumps({'written': str(TARGET.relative_to(ROOT)),
                      'keypoint_residual_px': {k: round(v, 1) for k, v in res.items()}}, indent=2))


if __name__ == '__main__':
    main()
