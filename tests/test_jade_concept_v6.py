"""Host tests for the V6 painting score and painting-warped manifest."""
import json
import math
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools import score_jade_concept as score  # noqa: E402
from tools import warp_jade_concept_v6 as warp  # noqa: E402
from tools.validate_jade_concept_v4 import route_regions, validate  # noqa: E402
from tools.compile_jade_navigation_v5 import compile_navigation  # noqa: E402

try:
    import numpy as np
except ImportError:  # pragma: no cover
    np = None


class Projection(unittest.TestCase):
    cam = {'location': (0, -100, 100), 'target': (0, 0, 0), 'lens': 36}

    def test_target_projects_to_centre(self):
        u, v = score.project((0, 0, 0), self.cam, 1000, 800)
        self.assertAlmostEqual(u, 500, places=6)
        self.assertAlmostEqual(v, 400, places=6)

    def test_axes_right_and_up(self):
        u, _ = score.project((10, 0, 0), self.cam, 1000, 800)
        _, v = score.project((0, 10, 10), self.cam, 1000, 800)
        self.assertGreater(u, 500)      # +X is image right
        self.assertLess(v, 400)         # further/higher is image up

    def test_behind_camera(self):
        self.assertIsNone(score.project((0, -200, 200), self.cam, 1000, 800))

    def test_back_projection_round_trip(self):
        for p in ((12, 30, 5), (-40, 80, 22), (70, 10, -3)):
            px = score.project(p, self.cam, 1000, 800)
            x, y = warp.back_project(px, p[2], self.cam, 1000, 800)
            self.assertAlmostEqual(x, p[0], places=6)
            self.assertAlmostEqual(y, p[1], places=6)


class Annotation(unittest.TestCase):
    def setUp(self):
        self.ann = score.load_annotation()
        self.v6 = json.loads(warp.TARGET.read_text(encoding='utf-8'))

    def test_keypoints_inside_image_and_resolvable(self):
        w, h = self.ann['image_size']
        self.assertGreaterEqual(len(self.ann['keypoints']), 10)
        for k in self.ann['keypoints']:
            self.assertTrue(0 <= k['painting_px'][0] < w and 0 <= k['painting_px'][1] < h, k['id'])
            self.assertEqual(len(score.resolve(self.v6, k)), 3)

    def test_exclude_boxes_inside_image(self):
        w, h = self.ann['image_size']
        for x0, y0, x1, y1 in self.ann['exclude_boxes']:
            self.assertTrue(0 <= x0 < x1 <= w and 0 <= y0 < y1 <= h)

    def test_warp_brings_landmarks_within_gate(self):
        errs = score.keypoint_errors(self.ann, self.ann['camera'], self.v6)
        warped = [e for k, e in errs.items()
                  if next(p for p in self.ann['keypoints'] if p['id'] == k).get('warp', True)]
        rms = math.sqrt(sum(e * e for e in warped) / len(warped))
        self.assertLessEqual(100 * rms / self.ann['image_size'][0],
                             self.ann['gates']['keypoint_rms_pct_width'])

    def test_fit_camera_does_not_get_worse(self):
        start = score.keypoint_rms(score.keypoint_errors(self.ann, self.ann['camera']))
        _, rms = score.fit_camera(self.ann, self.ann['camera'], iterations=300)
        self.assertLessEqual(rms, start + 1e-6)


class WarpedManifest(unittest.TestCase):
    def setUp(self):
        self.v4 = json.loads(warp.SOURCE.read_text(encoding='utf-8'))
        self.v6 = json.loads(warp.TARGET.read_text(encoding='utf-8'))

    def test_committed_manifest_is_reproducible(self):
        ann = score.load_annotation()
        self.assertEqual(warp.warp(self.v4, warp.solve_field(ann)), self.v6)

    def test_validates_and_keeps_navigation(self):
        validate(self.v6)
        a = compile_navigation(self.v4)['summary']
        b = compile_navigation(self.v6)['summary']
        for key in ('route_count', 'walkway_count', 'aerial_transfer_edges', 'supported_edges',
                    'reachable_nodes_in_presentation_graph'):
            self.assertEqual(a[key], b[key], key)

    def test_heights_are_preserved(self):
        for r0, r1 in zip(self.v4['routes'], self.v6['routes']):
            self.assertEqual([p[2] for p in r0['points']], [p[2] for p in r1['points']])

    def test_field_is_bounded(self):
        field = warp.solve_field(score.load_annotation())
        worst = max(math.hypot(*warp.displacement(field, x, y))
                    for x in range(-200, 241, 10) for y in range(-60, 301, 10))
        self.assertLess(worst, 100.0)

    def test_route_regions_prefers_painting_order(self):
        regions = [{'id': 'a', 'rect': [0, 0, 10, 10]}, {'id': 'b', 'rect': [5, 0, 20, 10]}]
        self.assertEqual(route_regions([(1, 1), (7, 1), (15, 1), (7, 1)], regions), ['a', 'a', 'b', 'b'])


@unittest.skipIf(np is None, 'numpy unavailable')
class Scoring(unittest.TestCase):
    def setUp(self):
        self.ann = {'image_size': [96, 48], 'exclude_boxes': [], 'keypoints': [], 'camera': {}}

    def image(self, split):
        img = np.zeros((48, 96, 3))
        img[:, :split] = (.1, .3, .9)     # blue
        img[:, split:] = (.2, .7, .1)     # grass
        return img

    def test_identical_images_score_one(self):
        report, _ = score.score_images(self.image(48), self.image(48), self.ann, cell=8)
        self.assertAlmostEqual(report['area_weighted_iou'], 1.0)
        self.assertAlmostEqual(report['dominant_class_agreement'], 1.0)

    def test_shifted_layout_scores_lower(self):
        same, _ = score.score_images(self.image(48), self.image(48), self.ann, cell=8)
        moved, _ = score.score_images(self.image(48), self.image(80), self.ann, cell=8)
        self.assertLess(moved['area_weighted_iou'], same['area_weighted_iou'])

    def test_classes(self):
        px = np.array([[[.1, .3, .9], [.2, .7, .1], [.02, .15, .03], [.7, .3, .05],
                        [.95, .95, .97], [1.0, .8, .1], [.08, .05, .04]]])
        self.assertEqual(list(score.classify(px)[0]), list(range(7)))

    def test_excluded_boxes_ignored(self):
        ann = dict(self.ann, exclude_boxes=[[48, 0, 96, 48]])
        report, _ = score.score_images(self.image(48), self.image(70), ann, cell=8)
        self.assertAlmostEqual(report['area_weighted_iou'], 1.0)


if __name__ == '__main__':
    unittest.main()
