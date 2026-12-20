# Blender -b flythrough.blend --python render.py -- MODE OUTDIR [frames like 1,235,400] [percent]
import bpy, sys, json, os
a = sys.argv[sys.argv.index('--') + 1:]
mode, outdir = a[0], a[1]
frames = None
rng = None
if len(a) > 2 and '-' in a[2]:
    rng = [int(x) for x in a[2].split('-')]
elif len(a) > 2 and a[2] != 'all':
    frames = [int(x) for x in a[2].split(',')]
pct = int(a[3]) if len(a) > 3 else 100
sc = bpy.context.scene
D = bpy.data
night = mode == 'night'

for item in json.loads(sc['ic_night_json']):
    if item[0] == 'light':
        _, name, dv, nv = item
        D.lights[name].energy = nv if night else dv
    else:
        _, mat, node, ident, dv, nv = item
        n = D.materials[mat].node_tree.nodes[node]
        s = next(i for i in n.inputs if i.identifier == ident)
        s.default_value = nv if night else dv

sun = D.objects['Sun'].data
if night:
    sc.world = D.worlds['Night_TelAviv']
    sun.energy = 0.25
    sun.color = (0.55, 0.65, 1.0)
    sc.view_settings.exposure = float(os.environ.get('IC_EXP', '0.6'))
    for o in D.objects:
        if o.type == 'LIGHT' and o.name not in ('Sun',) and not o.name.startswith('NightLamp'):
            o.data.energy *= 2.5
else:
    w = D.worlds['Sky_TelAviv_Oct_1630']
    sc.world = w
    bgn = next(n for n in w.node_tree.nodes if n.bl_idname == 'ShaderNodeBackground')
    bgn.inputs['Strength'].default_value = float(os.environ.get('IC_SKY', '0.3'))
    sun.energy = float(os.environ.get('IC_SUN', '6'))
    sun.color = (1.0, 0.88, 0.74)
    sc.view_settings.exposure = float(os.environ.get('IC_EXP', '0'))

sc.render.resolution_percentage = pct
lean = os.environ.get('IC_LEAN') == '1'
KEEP = {'01_Architecture', '02_Windows_Doors', '10_Lights', '07_Balcony_Laundry'}
def walk(lc):
    for c in lc.children:
        yield c
        yield from walk(c)
if lean:
    for lc in walk(bpy.context.view_layer.layer_collection):
        n = lc.name
        if n[:2].isdigit() and int(n[:2]) <= 14 and n not in KEEP and not n.startswith(('11_', '12_', '13_')):
            lc.exclude = True
        if n.startswith('K_dec'):
            lc.exclude = True
sc.render.use_simplify = True
sc.render.simplify_subdivision_render = 1
try:
    bpy.context.preferences.system.gl_texture_limit = 'CLAMP_2048'
except Exception as e:
    print('texlimit', e)
sc.render.use_motion_blur = False

sc.render.image_settings.file_format = 'JPEG'
sc.render.image_settings.quality = 92
os.makedirs(outdir, exist_ok=True)
if frames:
    for f in frames:
        sc.frame_set(f)
        sc.render.filepath = os.path.join(outdir, f'{mode}_{f:04d}.jpg')
        import time; t=time.time(); bpy.ops.render.render(write_still=True); print('TIME', f, round(time.time()-t,1), flush=True)
        print('FRAME_DONE', f, flush=True)
else:
    if rng:
        sc.frame_start, sc.frame_end = rng
    sc.render.filepath = os.path.join(outdir, 'f_')
    sc.render.use_overwrite = False
    sc.render.use_placeholder = True
    bpy.ops.render.render(animation=True)
print('RENDER_OK')
