#!/usr/bin/env python3
"""Host-side motion probe for Sonic on the Entry Hills collision mesh.

Ports src/controller.c (xtreme_tick) to floats and runs it on the same
collision triangles the game bakes, with a downward ray for ground support.
Scripted stick input; per-tick CSV plus a summary of the symptoms that matter:
drift with no input, airborne ticks while moving on flat ground, and which
animation clip the actor would pick. Float, not fixed-point: a diagnostic, not
a proof of the SH-2 build (AGENTS.md: host first, then the target).

Coordinates: game = (slice x, slice z, -slice y), checked against the Ymir
spawn (pos_x -104.2, pos_z -7.43).

Usage: python3 tools/sonic_motion_probe.py [--csv out.csv]
"""
import argparse
import csv
import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from tools import entry_hills_slice as eh  # noqa: E402


def game_triangles():
    meshes, ents, _ = eh.build()
    tris = []
    for m in meshes:
        if not m.collision:
            continue
        for face in m.faces:
            pts = [m.verts[i] for i in face]
            g = [(x, z, -y) for (x, y, z) in pts]
            for k in range(1, len(g) - 1):           # fan triangulation
                tris.append((g[0], g[k], g[k + 1]))
    spawn = next(e for e in ents if e['kind'] == 'player_spawn')
    sx, sy, sz = spawn['position']
    return tris, (sx, sz, -sy)


def _normal(a, b, c):
    ux, uy, uz = b[0] - a[0], b[1] - a[1], b[2] - a[2]
    vx, vy, vz = c[0] - a[0], c[1] - a[1], c[2] - a[2]
    n = (uy * vz - uz * vy, uz * vx - ux * vz, ux * vy - uy * vx)
    m = math.sqrt(sum(v * v for v in n)) or 1.0
    n = tuple(v / m for v in n)
    return n if n[1] >= 0 else (-n[0], -n[1], -n[2])


def ray_down(tris, ox, oy, oz, length):
    """Highest triangle under (ox, oz) whose surface lies within `length` below oy."""
    best = None
    for a, b, c in tris:
        # 2D point-in-triangle in xz (barycentric).
        d = (b[2] - c[2]) * (a[0] - c[0]) + (c[0] - b[0]) * (a[2] - c[2])
        if abs(d) < 1e-9:
            continue
        l1 = ((b[2] - c[2]) * (ox - c[0]) + (c[0] - b[0]) * (oz - c[2])) / d
        l2 = ((c[2] - a[2]) * (ox - c[0]) + (a[0] - c[0]) * (oz - c[2])) / d
        l3 = 1 - l1 - l2
        eps = -1e-6
        if l1 < eps or l2 < eps or l3 < eps:
            continue
        hy = l1 * a[1] + l2 * b[1] + l3 * c[1]
        if hy > oy + 1e-6 or hy < oy - length:
            continue
        if best is None or hy > best[0]:
            best = (hy, _normal(a, b, c))
    return best


class Controller:
    """controller.c, float. Fields mirror xtreme_player_t."""

    GRAV = 0.012

    def __init__(self, spawn):
        self.feet = list(spawn)
        self.vel = [0.0, 0.0, 0.0]
        self.normal = (0.0, 1.0, 0.0)
        self.grounded = False

    @staticmethod
    def approach(v, target, delta):
        if v < target:
            return target if target - v < delta else v + delta
        if v > target:
            return target if v - target < delta else v - delta
        return v

    def tick(self, tris, ix, iz, jump):
        x = max(-127, min(127, ix))
        z = max(-127, min(127, iz))
        ax, az = abs(x), abs(z)
        m = max(ax, az) + min(ax, az) * 3 // 8
        if m > 127:
            x, z = x * 127 / m, z * 127 / m
        accel = 0.024 if self.grounded else 0.009
        if x or z:
            self.vel[0] = self.approach(self.vel[0], 0.48 * x / 127, accel)
            self.vel[2] = self.approach(self.vel[2], 0.48 * z / 127, accel)
        elif self.grounded:
            self.vel[0] = self.approach(self.vel[0], 0.0, 0.010)
            self.vel[2] = self.approach(self.vel[2], 0.0, 0.010)
        if self.grounded:
            stopped = (not x and not z and abs(self.vel[0]) < 0.018 and
                       abs(self.vel[2]) < 0.018 and self.normal[1] >= 0.85)
            if stopped:
                self.vel[0] = self.vel[2] = 0.0
            else:
                self.vel[0] += self.normal[0] * 0.016
                self.vel[2] += self.normal[2] * 0.016
            self.vel[1] = 0.0
        self.vel[0] = max(-0.75, min(0.75, self.vel[0]))
        self.vel[2] = max(-0.75, min(0.75, self.vel[2]))
        hi, lo = max(abs(self.vel[0]), abs(self.vel[2])), min(abs(self.vel[0]), abs(self.vel[2]))
        speed = hi + lo * 3 / 8
        if speed > 0.75:
            self.vel[0] *= 0.75 / speed
            self.vel[2] *= 0.75 / speed
        if self.grounded and jump:
            self.grounded = False
            self.vel[1] = 0.24
        if not self.grounded:
            self.vel[1] = max(-0.85, self.vel[1] - self.GRAV)
        before = list(self.feet)
        nxt = [before[0] + self.vel[0], before[1] + self.vel[1], before[2] + self.vel[2]]
        if self.vel[1] <= 0:
            step = 0.65 if self.grounded else 0.03
            drop = 0.85 if self.grounded else -self.vel[1] + 0.03
            hit = ray_down(tris, nxt[0], before[1] + step, nxt[2], step + drop)
            if hit and hit[1][1] >= 0.5 and hit[0] >= before[1] - drop and \
                    (self.grounded or nxt[1] <= hit[0]):
                nxt[1] = hit[0]
                self.vel[1] = 0.0
                self.normal = hit[1]
                self.grounded = True
            else:
                if self.grounded:
                    nxt[1] = before[1] - 0.012
                self.grounded = False
        self.feet = nxt


def script():
    """(ticks, stick_x, stick_z, jump) segments. z: -127 is UP (away from the camera)."""
    return [
        ('idle', 120, 0, 0, False),
        ('up', 180, 0, -127, False),
        ('right', 120, 127, 0, False),
        ('up_right', 120, 90, -90, False),
        ('idle_end', 120, 0, 0, False),
        ('jump', 60, 0, 0, True),
    ]


def clip_for(ctl, speed):
    if not ctl.grounded and ctl.vel[1] > 0:
        return 'jump'
    if not ctl.grounded:
        return 'falling?'
    return 'run' if speed > 0.125 else 'still'


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument('--csv', type=Path)
    a = ap.parse_args(argv)
    tris, spawn = game_triangles()
    ctl = Controller(spawn)
    for _ in range(30):                                   # settle onto ground
        ctl.tick(tris, 0, 0, False)
    rows = []
    t = 0
    for name, n, ix, iz, jump in script():
        for k in range(n):
            ctl.tick(tris, ix, iz, jump and k == 0)
            speed = math.hypot(ctl.vel[0], ctl.vel[2])
            rows.append({'t': t, 'seg': name, 'stick_x': ix, 'stick_z': iz,
                         'x': round(ctl.feet[0], 3), 'y': round(ctl.feet[1], 3),
                         'z': round(ctl.feet[2], 3), 'vx': round(ctl.vel[0], 4),
                         'vy': round(ctl.vel[1], 4), 'vz': round(ctl.vel[2], 4),
                         'grounded': int(ctl.grounded), 'normal_y': round(ctl.normal[1], 3),
                         'clip': clip_for(ctl, speed)})
            t += 1
    if a.csv:
        with a.csv.open('w', newline='') as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
    print(f"spawn (game): x={spawn[0]:.2f} y={spawn[1]:.2f} z={spawn[2]:.2f}")
    for name, *_ in script():
        seg = [r for r in rows if r['seg'] == name]
        x0, z0 = seg[0]['x'], seg[0]['z']
        x1, z1 = seg[-1]['x'], seg[-1]['z']
        air = sum(1 - r['grounded'] for r in seg)
        clips = {}
        for r in seg:
            clips[r['clip']] = clips.get(r['clip'], 0) + 1
        moved = math.hypot(x1 - x0, z1 - z0)
        print(f"{name:9s} moved={moved:6.2f} m  dx={x1-x0:+7.2f} dz={z1-z0:+7.2f}  "
              f"airborne_ticks={air:3d}  clips={clips}")
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))
