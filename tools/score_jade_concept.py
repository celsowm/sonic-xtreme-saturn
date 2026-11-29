"""Measured fidelity of a Jade Gully render against the approved painting.

Replaces the V4 colour-family L1 number (which ignored layout) with three
reproducible measurements taken from the SAME reference camera:

1. Keypoint error: annotated painting pixels of named landmarks versus the
   pinhole projection of the manifest's world positions.
2. Soft class IoU: both images are classified per pixel into the painting's
   colour classes (sky/water blue, bright grass, dark jungle, ochre cliff,
   white cloud/falls, gold, dark wood/shadow), pooled into a coarse grid
   (tolerant to small offsets) and compared class by class.
3. Per-class mean colour difference (CIE76 delta-E in Lab).

Overlay boxes painted on the concept (title, region labels, legend, tags)
are excluded from both images. Pure Python + numpy: the same code runs on the
host (PNG loading through Pillow) and inside Blender (bpy image loading).

No score here is a substitute for human visual review.

  python3 tools/score_jade_concept.py RENDER.png --out report.json [--diff diff.png]
  python3 tools/score_jade_concept.py --fit-camera      # refit reference camera
"""
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ANNOTATION = ROOT / 'assets/jade-gully/concept-v6/painting-annotation.json'
PAINTING = ROOT / 'docs/concepts/jade-gully-act1-concept.png'

CLASSES = ('blue', 'grass', 'jungle', 'cliff', 'white', 'gold', 'dark')


# ------------------------------------------------------------- projection
def _sub(a, b):
    return (a[0] - b[0], a[1] - b[1], a[2] - b[2])


def _dot(a, b):
    return a[0] * b[0] + a[1] * b[1] + a[2] * b[2]


def _cross(a, b):
    return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def _norm(a):
    n = math.sqrt(_dot(a, a))
    return (a[0] / n, a[1] / n, a[2] / n)


def project(point, camera, width, height, sensor=36.0):
    """Pixel (u, v) of a world point for a Blender look-at camera.

    Matches `to_track_quat('-Z', 'Y')` with world +Z up and sensor_fit AUTO
    (sensor spans the larger image dimension). Returns None behind camera.
    """
    loc, target, lens = camera['location'], camera['target'], camera['lens']
    f = _norm(_sub(target, loc))
    right = _norm(_cross(f, (0.0, 0.0, 1.0)))
    up = _cross(right, f)
    d = _sub(point, loc)
    z = _dot(d, f)
    if z <= 1e-6:
        return None
    fpx = lens / sensor * max(width, height)
    u = width / 2 + fpx * _dot(d, right) / z + camera.get('shift_x', 0.0) * max(width, height)
    v = height / 2 - fpx * _dot(d, up) / z - camera.get('shift_y', 0.0) * max(width, height)
    return (u, v)


def resolve(manifest, keypoint):
    """World position of a keypoint in `manifest` via its "ref" path:
    ["start"], ["hex_loop", "center"] or ["huts", "<id>", "deck"]; a 2D
    point takes its height from the keypoint's "z"."""
    if manifest is None or 'ref' not in keypoint:
        return list(keypoint['world'])
    node, path = manifest, list(keypoint['ref'])
    while path:
        key = path.pop(0)
        if isinstance(node, list):
            node = next(item for item in node if item.get('id') == key)
        else:
            node = node[key]
    point = list(node)
    if len(point) == 2:
        point.append(keypoint['z'])
    elif 'z' in keypoint:
        point[2] = keypoint['z']
    return point


def keypoint_errors(annotation, camera, manifest=None):
    w, h = annotation['image_size']
    out = {}
    for k in annotation['keypoints']:
        uv = project(resolve(manifest, k), camera, w, h)
        if uv is None:
            out[k['id']] = float('inf')
            continue
        out[k['id']] = math.hypot(uv[0] - k['painting_px'][0], uv[1] - k['painting_px'][1])
    return out


def keypoint_rms(errors):
    values = list(errors.values())
    return math.sqrt(sum(e * e for e in values) / len(values))


def fit_camera(annotation, start, iterations=4000):
    """Nelder-Mead over (location xyz, target xyz, lens) minimising keypoint
    RMS. Deterministic; returns the best camera dict and its RMS in pixels."""
    keys = ('location', 'target')

    def unpack(x):
        return {'location': tuple(x[0:3]), 'target': tuple(x[3:6]), 'lens': x[6]}

    def cost(x):
        if x[6] < 12 or x[6] > 120:
            return 1e9
        errs = keypoint_errors(annotation, unpack(x))
        return keypoint_rms(errs) if all(math.isfinite(e) for e in errs.values()) else 1e9

    x0 = list(start[keys[0]]) + list(start[keys[1]]) + [start['lens']]
    steps = [20, 20, 20, 20, 20, 10, 4]
    simplex = [x0] + [[x0[j] + (steps[i] if j == i else 0) for j in range(7)] for i in range(7)]
    values = [cost(p) for p in simplex]
    for _ in range(iterations):
        order = sorted(range(8), key=lambda i: values[i])
        simplex = [simplex[i] for i in order]
        values = [values[i] for i in order]
        if values[-1] - values[0] < 1e-6:
            break
        centroid = [sum(p[j] for p in simplex[:-1]) / 7 for j in range(7)]
        worst = simplex[-1]
        refl = [centroid[j] + (centroid[j] - worst[j]) for j in range(7)]
        fr = cost(refl)
        if fr < values[0]:
            exp = [centroid[j] + 2 * (centroid[j] - worst[j]) for j in range(7)]
            fe = cost(exp)
            simplex[-1], values[-1] = (exp, fe) if fe < fr else (refl, fr)
        elif fr < values[-2]:
            simplex[-1], values[-1] = refl, fr
        else:
            con = [centroid[j] + .5 * (worst[j] - centroid[j]) for j in range(7)]
            fc = cost(con)
            if fc < values[-1]:
                simplex[-1], values[-1] = con, fc
            else:
                best = simplex[0]
                simplex = [best] + [[best[j] + .5 * (p[j] - best[j]) for j in range(7)] for p in simplex[1:]]
                values = [values[0]] + [cost(p) for p in simplex[1:]]
    best = min(range(8), key=lambda i: values[i])
    cam = unpack(simplex[best])
    return {k: (tuple(round(c, 2) for c in v) if isinstance(v, tuple) else round(v, 2))
            for k, v in cam.items()}, values[best]


# ------------------------------------------------------------- classification
def classify(rgb):
    """Per-pixel class index (len(CLASSES) = unclassified) for sRGB 0..1."""
    import numpy as np
    r, g, b = rgb[..., 0], rgb[..., 1], rgb[..., 2]
    mx, mn = rgb.max(-1), rgb.min(-1)
    delta = mx - mn
    sat = np.where(mx > 1e-6, delta / np.maximum(mx, 1e-6), 0.0)
    safe = np.maximum(delta, 1e-6)
    hue = np.where(mx == r, ((g - b) / safe) % 6,
                   np.where(mx == g, (b - r) / safe + 2, (r - g) / safe + 4)) * 60.0
    hue = np.where(delta < 1e-6, 0.0, hue)
    label = np.full(r.shape, len(CLASSES), dtype=np.int8)
    # Order matters: later rules overwrite earlier ones.
    label[(hue >= 170) & (hue < 300) & (sat > .2) & (mx > .18)] = 0           # blue sky, water, haze
    label[(hue >= 65) & (hue < 170) & (sat > .3) & (mx > .42)] = 1            # grass
    label[(hue >= 60) & (hue < 175) & (sat > .2) & (mx <= .42) & (mx > .06)] = 2  # jungle
    label[((hue < 40) | (hue >= 345)) & (sat > .4) & (mx > .3)] = 3           # cliff
    label[(mx > .78) & (sat < .22)] = 4                                       # white
    label[(hue >= 38) & (hue < 65) & (sat > .45) & (mx > .62)] = 5            # gold
    label[(mx <= .2) & (label != 2)] = 6                                      # dark
    return label


def _mask(shape, boxes, scale):
    import numpy as np
    keep = np.ones(shape, dtype=bool)
    for x0, y0, x1, y1 in boxes:
        keep[int(y0 * scale[1]):int(y1 * scale[1]), int(x0 * scale[0]):int(x1 * scale[0])] = False
    return keep


def resample(rgb, width, height):
    import numpy as np
    h, w, _ = rgb.shape
    ys = (np.arange(height) * h / height).astype(int)
    xs = (np.arange(width) * w / width).astype(int)
    return rgb[ys][:, xs]


def class_grid(label, keep, cell):
    """Fraction of each class per cell (cells x cells grid), ignoring masked pixels."""
    import numpy as np
    h, w = label.shape
    gh, gw = h // cell, w // cell
    label = label[:gh * cell, :gw * cell]
    keep = keep[:gh * cell, :gw * cell]
    out = np.zeros((len(CLASSES), gh, gw), dtype=np.float64)
    weight = keep.reshape(gh, cell, gw, cell).sum((1, 3)).astype(np.float64)
    for c in range(len(CLASSES)):
        hit = ((label == c) & keep).reshape(gh, cell, gw, cell).sum((1, 3))
        out[c] = np.where(weight > 0, hit / np.maximum(weight, 1), 0)
    return out, weight > cell * cell * .5


def _lab(rgb):
    import numpy as np
    c = np.where(rgb <= .04045, rgb / 12.92, ((rgb + .055) / 1.055) ** 2.4)
    m = np.array([[.4124, .3576, .1805], [.2126, .7152, .0722], [.0193, .1192, .9505]])
    xyz = c @ m.T / np.array([.95047, 1.0, 1.08883])
    f = np.where(xyz > .008856, np.cbrt(xyz), 7.787 * xyz + 16 / 116)
    return np.stack((116 * f[..., 1] - 16, 500 * (f[..., 0] - f[..., 1]), 200 * (f[..., 1] - f[..., 2])), -1)


def score_images(painting, render, annotation, cell=24):
    """painting/render: float sRGB arrays (H, W, 3) in 0..1."""
    import numpy as np
    w, h = annotation['image_size']
    if painting.shape[:2] != (h, w):
        painting = resample(painting, w, h)
    if render.shape[:2] != (h, w):
        render = resample(render, w, h)
    keep = _mask((h, w), annotation['exclude_boxes'], (1.0, 1.0))
    lp, lr = classify(painting), classify(render)
    gp, valid = class_grid(lp, keep, cell)
    gr, _ = class_grid(lr, keep, cell)
    per_class, area = {}, {}
    for c, name in enumerate(CLASSES):
        a, b = gp[c][valid], gr[c][valid]
        union = np.maximum(a, b).sum()
        per_class[name] = float(np.minimum(a, b).sum() / union) if union > 0 else 1.0
        area[name] = float(a.mean())
    weighted = sum(per_class[n] * area[n] for n in CLASSES) / max(sum(area.values()), 1e-9)
    # Per-cell dominant-class agreement (layout at grid resolution).
    agree = float((gp.argmax(0) == gr.argmax(0))[valid].mean())
    labp, labr = _lab(painting), _lab(render)
    delta_e = {}
    for c, name in enumerate(CLASSES):
        mp, mr = (lp == c) & keep, (lr == c) & keep
        if mp.sum() < 50 or mr.sum() < 50:
            delta_e[name] = None
            continue
        delta_e[name] = float(np.linalg.norm(labp[mp].mean(0) - labr[mr].mean(0)))
    share_p = {n: float(((lp == c) & keep).sum() / keep.sum()) for c, n in enumerate(CLASSES)}
    share_r = {n: float(((lr == c) & keep).sum() / keep.sum()) for c, n in enumerate(CLASSES)}
    return {
        'cell_px': cell,
        'class_soft_iou': per_class,
        'area_weighted_iou': weighted,
        'dominant_class_agreement': agree,
        'class_mean_delta_e': delta_e,
        'class_share_painting': share_p,
        'class_share_render': share_r,
    }, (lp, lr, keep)


PALETTE = ((40, 90, 230), (90, 200, 40), (10, 70, 20), (190, 90, 20),
           (245, 245, 255), (255, 210, 30), (30, 20, 15), (255, 0, 255))


def diff_image(lp, lr, keep):
    """Painting classes | render classes | disagreement, as uint8 RGB."""
    import numpy as np
    pal = np.array(PALETTE, dtype=np.uint8)
    a, b = pal[lp], pal[lr]
    bad = np.zeros_like(a)
    bad[(lp != lr) & keep] = (255, 40, 40)
    bad[~keep] = (60, 60, 60)
    gap = np.full((lp.shape[0], 8, 3), 255, dtype=np.uint8)
    return np.concatenate((a, gap, b, gap, bad), 1)


def load_annotation(path=ANNOTATION):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def full_report(painting, render, annotation, camera, manifest=None):
    report, maps = score_images(painting, render, annotation)
    errs = keypoint_errors(annotation, camera, manifest)
    report['keypoint_error_px'] = {k: round(v, 1) for k, v in errs.items()}
    # Keypoints marked "warp": false conflict with another landmark at the
    # same manifest position (e.g. the arch pool painted in front of the
    # arch); they are reported as diagnostics but excluded from the gate.
    gated = {k['id'] for k in annotation['keypoints'] if k.get('warp', True)}
    report['keypoint_diagnostic_only'] = sorted(set(errs) - gated)
    errs = {k: v for k, v in errs.items() if k in gated}
    report['keypoint_rms_px'] = round(keypoint_rms(errs), 2)
    report['keypoint_rms_pct_width'] = round(100 * keypoint_rms(errs) / annotation['image_size'][0], 2)
    report['gates'] = gate(report, annotation)
    report['note'] = ('Automatic measurements from the reference camera; '
                      'visual acceptance still requires human review.')
    return report, maps


def gate(report, annotation):
    g = annotation['gates']
    out = {
        'keypoints': report['keypoint_rms_pct_width'] <= g['keypoint_rms_pct_width'],
        'layout_iou': report['area_weighted_iou'] >= g['area_weighted_iou'],
        'dominant_agreement': report['dominant_class_agreement'] >= g['dominant_class_agreement'],
        'colour': all(v is None or v <= g['class_delta_e'] for k, v in report['class_mean_delta_e'].items()
                      if report['class_share_painting'][k] >= .03),
    }
    out['all'] = all(out.values())
    # Floors are gates; the original pixel targets are reported, not gated.
    for k, v in g.get('targets', {}).items():
        out[f'target_{k}_met'] = report[k] >= v
    return out


# ------------------------------------------------------------- host CLI
def _load_png(path):
    import numpy as np
    from PIL import Image
    return np.asarray(Image.open(path).convert('RGB'), dtype=np.float64) / 255.0


def main(argv):
    import argparse
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument('render', nargs='?')
    p.add_argument('--out')
    p.add_argument('--diff')
    p.add_argument('--fit-camera', action='store_true')
    p.add_argument('--manifest', help='manifest whose landmark positions are scored')
    a = p.parse_args(argv)
    ann = load_annotation()
    if a.fit_camera:
        cam, rms = fit_camera(ann, ann['camera'])
        print(json.dumps({'camera': cam, 'keypoint_rms_px': round(rms, 2),
                          'errors_px': {k: round(v, 1) for k, v in keypoint_errors(ann, cam).items()}}, indent=2))
        return 0
    if not a.render:
        p.error('render PNG required')
    manifest = json.loads(Path(a.manifest).read_text(encoding='utf-8')) if a.manifest else None
    report, maps = full_report(_load_png(PAINTING), _load_png(a.render), ann, ann['camera'], manifest)
    text = json.dumps(report, indent=2) + '\n'
    if a.out:
        Path(a.out).write_text(text, encoding='utf-8')
    print(text)
    if a.diff:
        from PIL import Image
        Image.fromarray(diff_image(*maps)).save(a.diff)
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
