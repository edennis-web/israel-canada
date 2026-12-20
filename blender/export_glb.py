# Exports the apartment + our building shell to a compact GLB for the web viewer.
# Blender -b israel_canada_flythrough_v001.blend --python export_glb.py -- OUT.glb
import bpy, sys

OUT = sys.argv[sys.argv.index('--') + 1]
D = bpy.data
vl = bpy.context.view_layer

def walk(lc):
    for c in lc.children:
        yield c
        yield from walk(c)

DROP = ('09_', '11_', '12_', '13_', '22_', '23_', '24_', '25_', '26_', '27_', '28_', '29_', 'zz_')
for lc in walk(vl.layer_collection):
    if lc.name.startswith(DROP):
        lc.exclude = True

fur = D.objects.get('Curves.001')
if fur:
    fur.hide_render = True

bpy.ops.object.select_all(action='DESELECT')
sel = []
for o in vl.objects:
    if o.type in ('MESH', 'CURVE') and o.visible_get() and not o.hide_render:
        sel.append(o)
# keep parents (the lift empty, furniture pivots) so hierarchy survives
extra = set()
for o in sel:
    p = o.parent
    while p:
        extra.add(p)
        p = p.parent
for o in sel + list(extra):
    try:
        o.select_set(True)
    except RuntimeError:
        pass

# lighten heavy meshes
dg = bpy.context.evaluated_depsgraph_get()
heavy = 0
for o in sel:
    if o.type != 'MESH':
        continue
    n = len(o.evaluated_get(dg).data.polygons)
    if n > 4000:
        m = o.modifiers.new('web_decimate', 'DECIMATE')
        m.ratio = max(0.06, 4000 / n)
        heavy += 1
for o in sel:
    for m in o.modifiers:
        if m.type == 'SUBSURF':
            m.render_levels = min(m.render_levels, 1)
            m.levels = min(m.levels, 1)

# smaller textures
for im in D.images:
    if im.size[0] > 512 or im.size[1] > 512:
        w, h = im.size
        f = 512 / max(w, h)
        try:
            im.scale(max(1, int(w * f)), max(1, int(h * f)))
        except Exception as e:
            print('scale fail', im.name, e)

kw = dict(filepath=OUT, use_selection=True, export_apply=True, export_format='GLB',
          export_draco_mesh_compression_enable=True, export_draco_mesh_compression_level=6,
          export_image_format='JPEG', export_jpeg_quality=72,
          export_lights=False, export_cameras=False, export_animations=False, export_yup=True)
props = bpy.ops.export_scene.gltf.get_rna_type().properties.keys()
kw = {k: v for k, v in kw.items() if k in props or k == 'filepath'}
bpy.ops.export_scene.gltf(**kw)
print('EXPORT_OK', OUT, 'objects', len(sel), 'decimated', heavy)
