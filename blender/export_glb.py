# Exports the apartment + our building shell to a compact GLB for the web viewer.
# Blender -b israel_canada_flythrough_v001.blend --python export_glb.py -- OUT.glb
import bpy, os, sys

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

# ---- bake layered base colors (tints, mixes, ramps, procedurals) so the web gets what Cycles shows
def principled_of(m):
    out = next((n for n in m.node_tree.nodes if n.type == 'OUTPUT_MATERIAL' and n.is_active_output), None)
    stack = [out.inputs['Surface']] if out else []
    while stack:
        s = stack.pop(0)
        if not s.is_linked:
            continue
        n = s.links[0].from_node
        if n.type == 'BSDF_PRINCIPLED':
            return n
        if n.type in ('MIX_SHADER', 'ADD_SHADER'):
            stack += [i for i in n.inputs if i.type == 'SHADER']
    return None

PROCEDURAL = {'TEX_NOISE', 'TEX_VORONOI', 'TEX_MAGIC', 'TEX_WAVE', 'TEX_MUSGRAVE', 'TEX_GRADIENT', 'TEX_BRICK', 'TEX_CHECKER', 'TEX_WHITE_NOISE'}
def upstream_uv_only(sock):
    ok, seen, stack = True, set(), [sock.links[0].from_node]
    while stack:
        n = stack.pop()
        if n in seen:
            continue
        seen.add(n)
        if n.type == 'TEX_IMAGE' and (n.projection != 'FLAT'):
            ok = False
        if n.type in PROCEDURAL and not n.inputs['Vector'].is_linked:
            ok = False
        for i in n.inputs:
            for l in i.links:
                fn = l.from_node
                if fn.type == 'TEX_COORD' and l.from_socket.name != 'UV':
                    ok = False
                stack.append(fn)
    return ok

def needs_bake(p):
    bc = p.inputs['Base Color']
    if not bc.is_linked:
        return False
    n = bc.links[0].from_node
    if n.type == 'TEX_IMAGE' and n.projection == 'FLAT':
        v = n.inputs['Vector']
        if not v.is_linked:
            return False
        src = v.links[0].from_node
        if src.type == 'TEX_COORD' and v.links[0].from_socket.name == 'UV':
            return False
        if src.type == 'MAPPING' and (not src.inputs['Vector'].is_linked or (src.inputs['Vector'].links[0].from_node.type in ('TEX_COORD', 'UVMAP') and src.inputs['Vector'].links[0].from_socket.name == 'UV')):
            return False
    return True

bscene = D.scenes.new('IC_bake')
bscene.render.engine = 'CYCLES'
bscene.cycles.samples = 1
bscene.cycles.device = 'CPU'
pm = D.meshes.new('IC_bake_plane')
pm.from_pydata([(-1, -1, 0), (1, -1, 0), (1, 1, 0), (-1, 1, 0)], [], [(0, 1, 2, 3)])
uvl = pm.uv_layers.new(name='UVMap')
for li, uv in zip(pm.loops, [(0, 0), (1, 0), (1, 1), (0, 1)]):
    uvl.data[li.index].uv = uv
plane = D.objects.new('IC_bake_plane', pm)
bscene.collection.objects.link(plane)

mats = []
for o in sel:
    for s in getattr(o, 'material_slots', []):
        if s.material and s.material.use_nodes and s.material not in mats:
            mats.append(s.material)
baked = 0
for m in mats:
    p = principled_of(m)
    if not p or not needs_bake(p):
        continue
    src = p.inputs['Base Color'].links[0].from_socket
    uv_ok = upstream_uv_only(p.inputs['Base Color'])
    res = 512 if uv_ok else 32
    nt = m.node_tree
    out = next(n for n in nt.nodes if n.type == 'OUTPUT_MATERIAL' and n.is_active_output)
    old_surf = out.inputs['Surface'].links[0].from_socket if out.inputs['Surface'].is_linked else None
    em = nt.nodes.new('ShaderNodeEmission')
    nt.links.new(src, em.inputs['Color'])
    nt.links.new(em.outputs['Emission'], out.inputs['Surface'])
    img = D.images.new('BK_' + m.name, res, res)
    tn = nt.nodes.new('ShaderNodeTexImage')
    tn.image = img
    for n in nt.nodes:
        n.select = False
    tn.select = True
    nt.nodes.active = tn
    pm.materials.clear()
    pm.materials.append(m)
    try:
        with bpy.context.temp_override(scene=bscene, view_layer=bscene.view_layers[0], active_object=plane,
                                       object=plane, selected_objects=[plane], selected_editable_objects=[plane]):
            bpy.ops.object.bake(type='EMIT', margin=2)
        ok = True
    except Exception as e:
        print('BAKE_FAIL', m.name, e)
        ok = False
    nt.nodes.remove(em)
    if old_surf:
        nt.links.new(old_surf, out.inputs['Surface'])
    if not ok:
        nt.nodes.remove(tn)
        continue
    if uv_ok:
        img.pack()
        nt.links.new(tn.outputs['Color'], p.inputs['Base Color'])
        print('BAKED_TEX', m.name)
    else:
        px = list(img.pixels)
        n = len(px) // 4
        avg = [sum(px[i::4]) / n for i in range(3)]
        # pixels of a byte image are display (sRGB) values; base color wants linear
        lin = [c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in avg]
        for l in list(p.inputs['Base Color'].links):
            nt.links.remove(l)
        p.inputs['Base Color'].default_value = (*lin, 1)
        nt.nodes.remove(tn)
        print('BAKED_FLAT', m.name, [round(c, 3) for c in lin])
    baked += 1
D.scenes.remove(bscene)
print('BAKED', baked, 'of', len(mats))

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
          export_draco_mesh_compression_enable=not os.environ.get('IC_NODRACO'),  # IC_NODRACO=1: plain GLB for hosts that can't fetch the decoder export_draco_mesh_compression_level=6,
          export_image_format='JPEG', export_jpeg_quality=72,
          export_lights=False, export_cameras=False, export_animations=False, export_yup=True)
props = bpy.ops.export_scene.gltf.get_rna_type().properties.keys()
kw = {k: v for k, v in kw.items() if k in props or k == 'filepath'}
bpy.ops.export_scene.gltf(**kw)
print('EXPORT_OK', OUT, 'objects', len(sel), 'decimated', heavy)
