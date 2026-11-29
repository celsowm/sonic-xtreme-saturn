"""Saturn Entry Hills vertical slice: Blender scene + LibSaturn Toolkit export.

blender -b --factory-startup --python-exit-code 1 \
  --python tools/create_jade_entry_hills.py -- <toolkit> <output> [--preview]

Geometry comes from tools/entry_hills_slice.py (host-tested budgets). The
render materials here are only viewport/preview colours; on Saturn every face
uses the original indexed8 texture selected by its object-name suffix.
--preview additionally renders a chase-height still for review (Workbench).
"""
import json
import sys
from pathlib import Path

import bpy

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from tools import entry_hills_slice as eh  # noqa: E402

args = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
if len(args) not in (2, 3):
    raise SystemExit('expected TOOLKIT_CHECKOUT OUTPUT_DIRECTORY [--preview]')
toolkit, out = (Path(a).resolve() for a in args[:2])
sys.path.insert(0, str(toolkit))
from libsaturn_toolkit.exporter import export_bundle  # noqa: E402

PREVIEW = {
    'eh_grass_a': (.44, .72, .17), 'eh_grass_b': (.29, .57, .12), 'eh_water': (.27, .46, .84),
    'eh_cliff_a': (.77, .41, .18), 'eh_cliff_b': (.49, .25, .12), 'eh_soil': (.26, .17, .12),
    'eh_leaves': (.10, .33, .16), 'eh_bark': (.69, .48, .20),
}


def material(name):
    mat = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    mat.diffuse_color = (*PREVIEW[name], 1)
    return mat


def main():
    meshes, ents, report = eh.build()
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.unit_settings.system = 'METRIC'
    scene.unit_settings.scale_length = 1.0
    for m in meshes:
        suffix = next(s for s in PREVIEW if m.name.endswith('_' + s))
        data = bpy.data.meshes.new(m.name)
        data.from_pydata(m.verts, [], m.faces)
        data.update()
        obj = bpy.data.objects.new(m.name, data)
        scene.collection.objects.link(obj)
        data.materials.append(material(suffix))
        obj['saturn_mesh'] = 'render'
        if m.collision:
            col = obj.copy()
            col.name = m.name + '_collision'
            scene.collection.objects.link(col)
            col['saturn_mesh'] = 'collision'
            col.hide_render = True
            col.display_type = 'WIRE'
    for e in ents:
        obj = bpy.data.objects.new(e['id'], None)
        scene.collection.objects.link(obj)
        obj.location = e['position']
        obj.empty_display_type = 'SPHERE'
        obj['saturn_id'] = e['id']
        obj['saturn_kind'] = e['kind']
    bpy.context.view_layer.update()
    out.mkdir(parents=True, exist_ok=True)
    generated = export_bundle(bpy.context, out / 'jade_gully.json')
    info = json.loads(generated[0].read_text())
    if len(info['entities']) != len(ents):
        raise RuntimeError('entity export mismatch')
    (out / 'entry-hills-report.json').write_text(json.dumps(report, indent=2) + '\n')
    bpy.ops.wm.save_as_mainfile(filepath=str(out / 'jade_gully.blend'))
    if '--preview' in args:
        render_preview(scene, ents)
    print('[entry-hills]', json.dumps(report))
    print('[entry-hills] NOT Saturn-qualified until the Ymir cases pass.')


def render_preview(scene, ents):
    spawn = next(e for e in ents if e['kind'] == 'player_spawn')['position']
    cam = bpy.data.objects.new('preview_cam', bpy.data.cameras.new('preview_cam'))
    scene.collection.objects.link(cam)
    cam.location = (spawn[0], spawn[1] - 9, spawn[2] + 5.5)
    look = (spawn[0], spawn[1] + 20, spawn[2])
    from mathutils import Vector
    cam.rotation_euler = (Vector(look) - cam.location).to_track_quat('-Z', 'Y').to_euler()
    cam.data.angle = 1.05      # ~60 degrees, the Saturn chase FOV
    scene.camera = cam
    sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN'))
    scene.collection.objects.link(sun)
    sun.rotation_euler = (.7, .2, .6)
    scene.render.engine = 'BLENDER_WORKBENCH'
    scene.display.shading.light = 'STUDIO'
    scene.display.shading.color_type = 'MATERIAL'
    scene.render.resolution_x, scene.render.resolution_y = 640, 448
    world = bpy.data.worlds.new('sky')
    scene.world = world
    world.color = (.30, .48, .85)
    scene.display.shading.background_type = 'WORLD'
    scene.render.filepath = str(out / 'entry-hills-chase-preview.png')
    bpy.ops.render.render(write_still=True)
    cam.location = (-70, -95, 95)
    cam.rotation_euler = (Vector((-75, 55, 5)) - cam.location).to_track_quat('-Z', 'Y').to_euler()
    scene.render.filepath = str(out / 'entry-hills-overview-preview.png')
    bpy.ops.render.render(write_still=True)


if __name__ == '__main__':
    main()
