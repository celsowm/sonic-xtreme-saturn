"""Host tests for the V6 M5 Saturn Entry Hills slice (before any SH-2 build)."""
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from tools import entry_hills_slice as eh  # noqa: E402
from tools import bake_entry_hills_textures as tex  # noqa: E402
from tools import bake_greybox as baker  # noqa: E402


def obj_text(meshes, collision):
    """Same record shapes the LibSaturn Toolkit exporter writes."""
    lines, base = [], 1
    for m in meshes:
        if collision and not m.collision:
            continue
        lines.append('o ' + m.name + ('_collision' if collision else ''))
        lines += ['v %.6f %.6f %.6f' % v for v in m.verts]
        lines += ['f ' + ' '.join(str(base + i) for i in f) for f in m.faces]
        base += len(m.verts)
    return '\n'.join(lines) + '\n'


class Slice(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.meshes, cls.ents, cls.report = eh.build()

    def test_budget(self):
        self.assertLessEqual(self.report['render_triangles'], eh.MAX_TRIANGLES)
        self.assertLessEqual(self.report['collision_triangles'], eh.MAX_TRIANGLES)
        self.assertGreater(self.report['collision_triangles'], 100)

    def test_bakes_without_degenerate_faces(self):
        _, faces = baker.parse_obj(obj_text(self.meshes, False))
        self.assertEqual(len(faces), self.report['render_triangles'])
        _, col = baker.parse_obj(obj_text(self.meshes, True))
        self.assertEqual(len(col), self.report['collision_triangles'])

    def test_every_mesh_selects_its_texture_slot(self):
        slots = {name: i for i, (name, *_rest) in enumerate(tex.TEXTURES)}
        expected = {'eh_grass_a': 'grass_a', 'eh_grass_b': 'grass_b', 'eh_cliff_a': 'cliff_a',
                    'eh_cliff_b': 'cliff_b', 'eh_water': 'water', 'eh_leaves': 'leaves',
                    'eh_bark': 'bark_thatch', 'eh_soil': 'soil'}
        for suffix, texture in expected.items():
            self.assertEqual(baker.PALETTE[suffix], (slots[texture], slots[texture]))
        for m in self.meshes:
            self.assertTrue(any(m.name.endswith('_' + s) for s in expected), m.name)

    def test_palms_are_sprites_not_meshes(self):
        self.assertFalse(any('palm' in m.name for m in self.meshes))
        props = [e for e in self.ents if e['kind'] == 'prop']
        self.assertEqual(len(props), len(eh.PALMS))
        self.assertTrue(all(e['id'].startswith('palm_') for e in props))
        self.assertEqual(baker.KINDS.index('prop'), 7)    # src/main.c kind 7u

    def test_checker_alternates(self):
        names = [m.name for m in self.meshes]
        self.assertTrue(any(n.endswith('_eh_grass_a') for n in names))
        self.assertTrue(any(n.endswith('_eh_grass_b') for n in names))

    def test_spawn_goal_and_rings_are_over_ground(self):
        data = eh.load()
        terraces = [t for t in data['terraces'] if t.get('region') == eh.REGION]
        slopes = [s for s in data['slopes'] if s['region'] == eh.REGION]
        for e in self.ents:
            if e['kind'] in ('player_spawn', 'goal', 'ring', 'prop'):
                x, y, z = e['position']
                top = eh.surface_height(terraces, x, y, slopes)
                self.assertIsNotNone(top, e['id'])
                self.assertGreater(z, top - 1.0, e['id'])
        self.assertGreaterEqual(sum(e['kind'] == 'ring' for e in self.ents), 8)

    def test_entry_run_lane_is_continuous_lawn(self):
        """The Ymir entry_run case holds UP (+Y) from the spawn."""
        terraces = [t for t in eh.load()['terraces'] if t.get('region') == eh.REGION]
        x, y, z = next(e for e in self.ents if e['kind'] == 'player_spawn')['position']
        for dy in range(0, 26, 2):
            self.assertEqual(eh.surface_height(terraces, x, y + dy), 6, dy)

    def test_deterministic(self):
        self.assertEqual(eh.build()[2], self.report)


class Textures(unittest.TestCase):
    def test_original_textures_fit_vdp1_and_cram(self):
        palette, pixels, fallback, summary, _ = tex.build()
        self.assertEqual(len(palette), 256)
        self.assertEqual(len(pixels), 8)
        for i, px in enumerate(pixels):
            self.assertEqual(len(px), 64 * 64)
            self.assertTrue(all(i * 32 < p <= i * 32 + 31 for p in px))
        self.assertTrue(all(used >= 4 for _, used in summary))

    def test_ring_sprite_is_transparent_outside_and_in_hole(self):
        px = tex.ring_pixels()
        self.assertEqual(len(px), 32 * 32)
        self.assertEqual(px[0], 0)                       # corner
        self.assertEqual(px[16 * 32 + 16], 0)            # hole
        self.assertGreaterEqual(px[16 * 32 + 3], tex.RING_FIRST_SLOT)   # annulus
        self.assertTrue(all(p == 0 or tex.RING_FIRST_SLOT <= p <= 31 for p in px))
        palette = tex.build()[0]
        band = tex.RING_BAND * 32
        self.assertTrue(all(palette[band + tex.RING_FIRST_SLOT + k] & 0x8000
                            for k in range(len(tex.RING_COLOURS))))

    def test_palm_sprite_has_transparent_sky_and_trunk_base(self):
        px = tex.palm_pixels()
        self.assertEqual(len(px), 64 * 64)
        self.assertEqual(px[0], 0)
        self.assertNotEqual(px[63 * 64 + 31], 0)          # trunk reaches the ground
        self.assertTrue(all(p == 0 or tex.PALM_FIRST_SLOT <= p < 32 for p in px))
        self.assertGreater(sum(p != 0 for p in px), 600)

    def test_backdrop_fits_nbg0_and_is_seamless(self):
        from tools import bake_entry_hills_backdrop as bd
        px = bd.pixels()
        self.assertEqual(len(px), bd.WIDTH * bd.HEIGHT)
        self.assertTrue(bd.WIDTH % 8 == 0 and bd.HEIGHT % 8 == 0 and bd.WIDTH <= 512 and bd.HEIGHT <= 512)
        self.assertTrue(all(0 <= p <= len(bd.COLOURS) for p in px))
        self.assertEqual(px[0], 0)                                   # sky transparent
        self.assertNotEqual(px[(bd.HEIGHT - 1) * bd.WIDTH], 0)       # void opaque
        self.assertLessEqual(bd.WIDTH * bd.HEIGHT, 0x76000 - 0x62000)   # NBG0 cell window
        last = px[(bd.HEIGHT - 2) * bd.WIDTH:]                          # band ends in the void
        self.assertTrue(all(p == len(bd.COLOURS) for p in last))
        # Seam: the first and last columns differ no more than neighbours do.
        col = lambda x: [px[y * bd.WIDTH + x] != 0 for y in range(bd.HEIGHT)]
        self.assertLessEqual(sum(a != b for a, b in zip(col(0), col(bd.WIDTH - 1))), 8)
        self.assertEqual(bd.emit(), bd.emit())

    def test_deterministic_header(self):
        a = tex.emit(*tex.build()[:3])
        b = tex.emit(*tex.build()[:3])
        self.assertEqual(a, b)
        self.assertIn('stage_pixels[8][4096]', a)


if __name__ == '__main__':
    unittest.main()
