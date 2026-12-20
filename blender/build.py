# Builds the Israel Canada neighborhood flythrough around the existing 4-room apartment model.
# Run: Blender -b dira_4rooms_v006.blend --python build.py -- OUT.blend
import bpy, bmesh, math, random, sys
from mathutils import Vector, Matrix, noise

random.seed(11)
D = bpy.data
sc = bpy.context.scene
OUT = sys.argv[sys.argv.index('--') + 1]

FH = 3.3          # floor to floor
L = 8             # our apartment's floor index (9th floor)
G = -L * FH       # ground level z
NF = 16           # floors in our building
FRAMES = 408

# ---------------------------------------------------------------- housekeeping
def find_lc(lc, name):
    if lc.name == name:
        return lc
    for c in lc.children:
        r = find_lc(c, name)
        if r:
            return r

for n in ['09_Context', 'zz_archive']:
    lc = find_lc(bpy.context.view_layer.layer_collection, n)
    if lc:
        lc.exclude = True

root = D.collections.new('20_Neighborhood')
sc.collection.children.link(root)

def coll(name, parent=root):
    c = D.collections.new(name)
    parent.children.link(c)
    return c

NIGHT = []   # (socket, day value, night value)

def principled(m):
    return next(n for n in m.node_tree.nodes if n.bl_idname == 'ShaderNodeBsdfPrincipled')

def mat(name, color, rough=0.5, metal=0.0, emis=None, night_es=0.0, trans=0.0, ior_level=None):
    m = D.materials.new(name)
    try:
        m.use_nodes = True
    except Exception:
        pass
    b = principled(m)
    b.inputs['Base Color'].default_value = (*color, 1)
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    if trans:
        b.inputs['Transmission Weight'].default_value = trans
    if ior_level is not None:
        b.inputs['Specular IOR Level'].default_value = ior_level
    if emis:
        b.inputs['Emission Color'].default_value = (*emis, 1)
        b.inputs['Emission Strength'].default_value = 0.0
        NIGHT.append((b.inputs['Emission Strength'], 0.0, night_es))
    return m

M = {
    'plaster': mat('IC_Plaster', (0.86, 0.85, 0.81), 0.75),
    'glass':   mat('IC_Glass', (0.11, 0.14, 0.17), 0.02, metal=0.35, ior_level=1.0),
    'winlit':  mat('IC_GlassLit', (0.11, 0.14, 0.17), 0.02, metal=0.35, emis=(1.0, 0.72, 0.42), night_es=5.0, ior_level=1.0),
    'slab':    mat('IC_Slab', (0.93, 0.92, 0.9), 0.6),
    'rail':    mat('IC_RailGlass', (0.55, 0.65, 0.68), 0.05, trans=0.6),
    'metal':   mat('IC_Metal', (0.12, 0.12, 0.13), 0.35, metal=0.8),
    'roof':    mat('IC_Roof', (0.5, 0.5, 0.49), 0.85),
    'asphalt': mat('IC_Asphalt', (0.06, 0.06, 0.065), 0.9),
    'walk':    mat('IC_Sidewalk', (0.55, 0.53, 0.5), 0.85),
    'stone':   mat('IC_PathStone', (0.78, 0.74, 0.66), 0.7),
    'sand':    mat('IC_Sand', (0.76, 0.66, 0.5), 0.95),
    'trunk':   mat('IC_Trunk', (0.17, 0.11, 0.07), 0.9),
    'palmtr':  mat('IC_PalmTrunk', (0.36, 0.29, 0.2), 0.9),
    'hedge':   mat('IC_Hedge', (0.05, 0.14, 0.03), 0.8),
    'pool':    mat('IC_Pool', (0.05, 0.45, 0.55), 0.02, ior_level=1.0),
    'skin':    mat('IC_Skin', (0.55, 0.38, 0.28), 0.6),
    'dark':    mat('IC_Dark', (0.03, 0.03, 0.035), 0.6),
    'bird':    mat('IC_Bird', (0.9, 0.9, 0.9), 0.6),
    'lamp':    mat('IC_LampHead', (0.9, 0.9, 0.85), 0.3, emis=(1.0, 0.8, 0.55), night_es=25.0),
    'head':    mat('IC_Headlight', (0.9, 0.9, 0.9), 0.2, emis=(1.0, 0.95, 0.85), night_es=30.0),
    'tail':    mat('IC_Taillight', (0.4, 0.02, 0.02), 0.3, emis=(1.0, 0.05, 0.03), night_es=15.0),
}
# highlight outline (animated, not part of day/night)
hl = D.materials.new('IC_Highlight')
try:
    hl.use_nodes = True
except Exception:
    pass
hb = principled(hl)
hb.inputs['Base Color'].default_value = (0.1, 0.85, 0.75, 1)
hb.inputs['Emission Color'].default_value = (0.1, 0.95, 0.8, 1)
M['hl'] = hl

def nodes_mat(name):
    m = D.materials.new(name)
    try:
        m.use_nodes = True
    except Exception:
        pass
    return m, m.node_tree.nodes, m.node_tree.links, principled(m)

# grass: two greens mixed by noise + bump
def grass_mat():
    m, n, l, b = nodes_mat('IC_Grass')
    geo = n.new('ShaderNodeNewGeometry')
    nz = n.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 0.08
    nz2 = n.new('ShaderNodeTexNoise'); nz2.inputs['Scale'].default_value = 3.0
    ramp = n.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].color = (0.045, 0.12, 0.025, 1)
    ramp.color_ramp.elements[1].color = (0.13, 0.23, 0.05, 1)
    bump = n.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = 0.3
    l.new(geo.outputs['Position'], nz.inputs['Vector'])
    l.new(geo.outputs['Position'], nz2.inputs['Vector'])
    l.new(nz.outputs['Fac'], ramp.inputs['Fac'])
    l.new(ramp.outputs['Color'], b.inputs['Base Color'])
    l.new(nz2.outputs['Fac'], bump.inputs['Height'])
    l.new(bump.outputs['Normal'], b.inputs['Normal'])
    b.inputs['Roughness'].default_value = 0.9
    return m
M['grass'] = grass_mat()

def foliage_mat(name, c1, c2):
    m, n, l, b = nodes_mat(name)
    geo = n.new('ShaderNodeNewGeometry')
    nz = n.new('ShaderNodeTexNoise'); nz.inputs['Scale'].default_value = 1.5
    ramp = n.new('ShaderNodeValToRGB')
    ramp.color_ramp.elements[0].color = (*c1, 1)
    ramp.color_ramp.elements[1].color = (*c2, 1)
    nzb = n.new('ShaderNodeTexNoise'); nzb.inputs['Scale'].default_value = 12
    bump = n.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = 0.6
    l.new(geo.outputs['Position'], nz.inputs['Vector'])
    l.new(nz.outputs['Fac'], ramp.inputs['Fac'])
    l.new(ramp.outputs['Color'], b.inputs['Base Color'])
    l.new(geo.outputs['Position'], nzb.inputs['Vector'])
    l.new(nzb.outputs['Fac'], bump.inputs['Height'])
    l.new(bump.outputs['Normal'], b.inputs['Normal'])
    b.inputs['Roughness'].default_value = 0.75
    return m
M['leaf'] = foliage_mat('IC_Leaf', (0.04, 0.12, 0.02), (0.16, 0.26, 0.05))
M['palm'] = foliage_mat('IC_PalmLeaf', (0.08, 0.16, 0.03), (0.22, 0.3, 0.08))

# sea: animated bumpy water
def sea_mat():
    m, n, l, b = nodes_mat('IC_Sea')
    geo = n.new('ShaderNodeNewGeometry')
    sc_ = n.new('ShaderNodeVectorMath'); sc_.operation = 'SCALE'; sc_.inputs['Scale'].default_value = 0.12
    nz = n.new('ShaderNodeTexNoise'); nz.noise_dimensions = '4D'
    nz.inputs['Scale'].default_value = 1.0; nz.inputs['Detail'].default_value = 6
    bump = n.new('ShaderNodeBump'); bump.inputs['Strength'].default_value = 0.12
    l.new(geo.outputs['Position'], sc_.inputs[0])
    l.new(sc_.outputs['Vector'], nz.inputs['Vector'])
    l.new(nz.outputs['Fac'], bump.inputs['Height'])
    l.new(bump.outputs['Normal'], b.inputs['Normal'])
    b.inputs['Base Color'].default_value = (0.004, 0.05, 0.11, 1)
    b.inputs['Roughness'].default_value = 0.22
    b.inputs['Specular IOR Level'].default_value = 0.2
    w = nz.inputs['W']
    w.default_value = 0.0; w.keyframe_insert('default_value', frame=1)
    w.default_value = 3.0; w.keyframe_insert('default_value', frame=FRAMES)
    return m
M['sea'] = sea_mat()

# neighbor facade: windows from a brick texture in world space, random lit windows at night
def facade_mat():
    m, n, l, b = nodes_mat('IC_FacadeShader')
    geo = n.new('ShaderNodeNewGeometry')
    sep = n.new('ShaderNodeSeparateXYZ')
    add = n.new('ShaderNodeMath'); add.operation = 'ADD'
    zoff = n.new('ShaderNodeMath'); zoff.operation = 'SUBTRACT'; zoff.inputs[1].default_value = G
    comb = n.new('ShaderNodeCombineXYZ')
    scl = n.new('ShaderNodeVectorMath'); scl.operation = 'SCALE'; scl.inputs['Scale'].default_value = 0.05
    br = n.new('ShaderNodeTexBrick'); br.offset = 0.0; br.squash = 1.0
    br.inputs['Scale'].default_value = 1.0
    br.inputs['Mortar Size'].default_value = 0.045
    br.inputs['Mortar Smooth'].default_value = 0.0
    br.inputs['Brick Width'].default_value = 0.16
    br.inputs['Row Height'].default_value = FH * 0.05
    br.inputs['Color1'].default_value = (0, 0, 0, 1)
    br.inputs['Color2'].default_value = (1, 1, 1, 1)
    br.inputs['Bias'].default_value = 0.0
    l.new(geo.outputs['Position'], sep.inputs[0])
    l.new(sep.outputs['X'], add.inputs[0]); l.new(sep.outputs['Y'], add.inputs[1])
    l.new(sep.outputs['Z'], zoff.inputs[0])
    l.new(add.outputs[0], comb.inputs['X']); l.new(zoff.outputs[0], comb.inputs['Y'])
    l.new(comb.outputs[0], scl.inputs[0]); l.new(scl.outputs['Vector'], br.inputs['Vector'])
    win = n.new('ShaderNodeMath'); win.operation = 'SUBTRACT'; win.inputs[0].default_value = 1.0
    l.new(br.outputs['Fac'], win.inputs[1])
    # wall colour per building
    oi = n.new('ShaderNodeObjectInfo')
    wr = n.new('ShaderNodeValToRGB')
    wr.color_ramp.elements[0].color = (0.88, 0.86, 0.8, 1)
    wr.color_ramp.elements[1].color = (0.78, 0.72, 0.62, 1)
    e = wr.color_ramp.elements.new(0.5); e.color = (0.8, 0.8, 0.79, 1)
    l.new(oi.outputs['Random'], wr.inputs['Fac'])
    mixc = n.new('ShaderNodeMix'); mixc.data_type = 'RGBA'
    mixc.inputs['B'].default_value = (0.09, 0.115, 0.14, 1)
    l.new(win.outputs[0], mixc.inputs['Factor']); l.new(wr.outputs['Color'], mixc.inputs['A'])
    l.new(mixc.outputs['Result'], b.inputs['Base Color'])
    mixr = n.new('ShaderNodeMix'); mixr.data_type = 'FLOAT'
    mixr.inputs['A'].default_value = 0.75; mixr.inputs['B'].default_value = 0.06
    l.new(win.outputs[0], mixr.inputs['Factor']); l.new(mixr.outputs['Result'], b.inputs['Roughness'])
    # lit windows: brick random colour above a threshold
    bw = n.new('ShaderNodeRGBToBW'); l.new(br.outputs['Color'], bw.inputs[0])
    gt = n.new('ShaderNodeMath'); gt.operation = 'GREATER_THAN'; gt.inputs[1].default_value = 0.6
    l.new(bw.outputs[0], gt.inputs[0])
    m1 = n.new('ShaderNodeMath'); m1.operation = 'MULTIPLY'
    l.new(gt.outputs[0], m1.inputs[0]); l.new(win.outputs[0], m1.inputs[1])
    m2 = n.new('ShaderNodeMath'); m2.operation = 'MULTIPLY'; m2.inputs[1].default_value = 0.0
    l.new(m1.outputs[0], m2.inputs[0])
    NIGHT.append((m2.inputs[1], 0.0, 4.0))
    b.inputs['Emission Color'].default_value = (1.0, 0.72, 0.42, 1)
    l.new(m2.outputs[0], b.inputs['Emission Strength'])
    return m
M['facade'] = facade_mat()

# ---------------------------------------------------------------- mesh builder
class MB:
    def __init__(s, name, mats):
        s.name, s.mats, s.bm = name, mats, bmesh.new()
        s.idx = {m: i for i, m in enumerate(mats)}

    def box(s, x0, y0, z0, x1, y1, z1, m):
        x0, x1 = sorted((x0, x1)); y0, y1 = sorted((y0, y1)); z0, z1 = sorted((z0, z1))
        c = Vector(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2))
        r = bmesh.ops.create_cube(s.bm, size=1.0, matrix=Matrix.LocRotScale(c, None, Vector((x1 - x0, y1 - y0, z1 - z0))))
        for f in {f for v in r['verts'] for f in v.link_faces}:
            f.material_index = s.idx[m]

    def mat_geom(s, verts, m):
        for f in {f for v in verts for f in v.link_faces}:
            f.material_index = s.idx[m]

    def build(s, col, parent=None, smooth=False):
        me = D.meshes.new(s.name)
        s.bm.to_mesh(me); s.bm.free()
        for m in s.mats:
            me.materials.append(M[m])
        if smooth:
            for p in me.polygons:
                p.use_smooth = True
        o = D.objects.new(s.name, me)
        col.objects.link(o)
        if parent:
            o.parent = parent
        return o

# ---------------------------------------------------------------- our building
BX0, BX1, BY0, BY1 = -5.32, 22.0, -22.0, 6.33
AX1, AY0 = 5.2, -6.25
bcol = coll('21_OurBuilding')
upper = D.objects.new('UpperFloors_Lift', None)
bcol.objects.link(upper)

BM_MATS = ['plaster', 'glass', 'winlit', 'slab', 'rail', 'metal', 'roof']
lower = MB('OurBuilding_Lower', BM_MATS)
upp = MB('OurBuilding_Upper', BM_MATS)

def windows_along(mb, axis, fixed, a0, a1, z0, outward, skip=None):
    # axis 'x': facade runs along x at y=fixed; outward = +1/-1 normal direction
    step = 3.4
    n = int((a1 - a0) // step)
    start = a0 + ((a1 - a0) - n * step) / 2 + step / 2
    for i in range(n):
        c = start + i * step
        if skip and skip[0] - 1.2 < c < skip[1] + 1.2:
            continue
        lit = 'winlit' if random.random() < 0.42 else 'glass'
        w = 1.9 if (i % 3) else 2.6
        zs, ze = z0 + (0.6 if (i % 3) else 0.05), z0 + 2.55
        d0, d1 = fixed - outward * 0.06, fixed + outward * 0.04
        if axis == 'x':
            mb.box(c - w / 2, d0, zs, c + w / 2, d1, ze, lit)
            mb.box(c - w / 2 - 0.05, d0, zs - 0.05, c + w / 2 + 0.05, d1 - outward * 0.01, zs, 'metal')
        else:
            mb.box(d0, c - w / 2, zs, d1, c + w / 2, ze, lit)
            mb.box(d0, c - w / 2 - 0.05, zs - 0.05, d1 - outward * 0.01, c + w / 2 + 0.05, zs, 'metal')

def balcony(mb, x0, y0, x1, y1, z0, open_side):
    mb.box(x0, y0, z0 - 0.25, x1, y1, z0 + 0.1, 'slab')
    h0, h1 = z0 + 0.1, z0 + 1.05
    t = 0.03
    sides = {'-x': (x0, y0, x0 + t, y1), '+x': (x1 - t, y0, x1, y1), '-y': (x0, y0, x1, y0 + t), '+y': (x0, y1 - t, x1, y1)}
    for k, (a, b_, c, d) in sides.items():
        if k == open_side:
            continue
        mb.box(a, b_, h0, c, d, h1, 'rail')
        mb.box(a, b_, h1, c, d, h1 + 0.04, 'metal')

for k in range(0, NF + 1):
    mb = upp if k > L else lower
    z0 = G + k * FH
    top = z0 - (0.04 if k == L else 0.0)
    bot = z0 - (0.35 if k == L + 1 else 0.3)
    if k > 0:
        mb.box(BX0 - 0.25, BY0 - 0.25, bot, BX1 + 0.25, BY1 + 0.25, top, 'slab')
    if k == NF:
        # roof: parapet + plant
        mb.box(BX0 - 0.25, BY0 - 0.25, z0, BX1 + 0.25, BY0, z0 + 1.1, 'plaster')
        mb.box(BX0 - 0.25, BY1, z0, BX1 + 0.25, BY1 + 0.25, z0 + 1.1, 'plaster')
        mb.box(BX0 - 0.25, BY0, z0, BX0, BY1, z0 + 1.1, 'plaster')
        mb.box(BX1, BY0, z0, BX1 + 0.25, BY1, z0 + 1.1, 'plaster')
        mb.box(BX0, BY0, z0, BX1, BY1, z0 + 0.05, 'roof')
        mb.box(6, -14, z0, 14, -8, z0 + 2.4, 'plaster')
        mb.box(15, -4, z0, 19, 2, z0 + 1.6, 'metal')
        break
    zt = G + (k + 1) * FH - 0.3
    if k == L:
        mb.box(AX1, BY0, z0, BX1, BY1, zt, 'plaster')
        mb.box(BX0, BY0, z0, AX1, AY0, zt, 'plaster')
        windows_along(mb, 'y', BX0, BY0, AY0, z0, -1)
        windows_along(mb, 'x', BY1, AX1, BX1, z0, +1)
    else:
        mb.box(BX0, BY0, z0, BX1, BY1, zt, 'plaster')
        windows_along(mb, 'y', BX0, BY0, BY1, z0, -1, skip=(-5.67, -0.11))
        windows_along(mb, 'x', BY1, BX0, BX1, z0, +1)
        balcony(mb, -7.15, -5.67, BX0, -0.11, z0, '+x')
    windows_along(mb, 'x', BY0, BX0, BX1, z0, -1, skip=(8.5, 15.5))
    windows_along(mb, 'y', BX1, BY0, BY1, z0, +1, skip=(-12, -6))
    if k > 0:
        balcony(mb, 8.5, BY0 - 1.8, 15.5, BY0, z0, '+y')
        balcony(mb, BX1, -12, BX1 + 1.8, -6, z0, '-x')

# entrance canopy and lobby glass at ground floor
lower.box(2, BY0 - 4, G + 3.0, 10, BY0, G + 3.25, 'slab')
lower.build(bcol)
upp.build(bcol, parent=upper)

# lift the ceilings of the apartment with the upper floors (dollhouse reveal)
for name in ['Ceiling', 'Ceiling_balcony', 'Lobby_ceiling']:
    o = D.objects.get(name)
    if o:
        mw = o.matrix_world.copy()
        o.parent = upper
        o.matrix_world = mw

upper.location = (0, 0, 0); upper.keyframe_insert('location', frame=288)
upper.location = (0, 0, 46); upper.keyframe_insert('location', frame=345)

# glowing outline around our apartment
hlm = MB('Apartment_Highlight', ['hl'])
t = 0.12
for z in (-0.06, 2.97):
    hlm.box(BX0 - 0.32, AY0 - 0.3, z - t, BX0 - 0.32 + t, BY1 + 0.3, z + t, 'hl')
    hlm.box(BX0 - 0.3, BY1 + 0.3, z - t, AX1 + 0.3, BY1 + 0.3 + t, z + t, 'hl')
for x, y in ((BX0 - 0.32, AY0 - 0.3), (BX0 - 0.32, BY1 + 0.3), (AX1 + 0.3, BY1 + 0.3)):
    hlm.box(x, y, -0.06, x + t, y + t, 2.97, 'hl')
hl_obj = hlm.build(bcol)
for f, v in ((1, True), (172, False), (318, True)):
    hl_obj.hide_render = v; hl_obj.keyframe_insert('hide_render', frame=f)
es = hb.inputs['Emission Strength']
for f, v in ((1, 0), (175, 0), (205, 14), (285, 14), (315, 0)):
    es.default_value = v; es.keyframe_insert('default_value', frame=f)
hb.inputs['Alpha'].default_value = 1.0

# ---------------------------------------------------------------- ground, streets, sea
gcol = coll('22_Ground')
XL = [-190, -60, 70, 200, 330, 460, 590]
YL = [-470, -340, -210, -80, 60, 190, 320, 450]
SW = 7.0   # half road width
gm = MB('Ground', ['grass', 'asphalt', 'walk', 'sand', 'stone', 'pool', 'hedge'])
gm.box(-205, -2500, G - 1, 2500, 2500, G, 'grass')
gm.box(-262, -2500, G - 1.2, -205, 2500, G - 0.3, 'sand')
for x in XL:
    gm.box(x - SW, -2500, G, x + SW, 2500, G + 0.02, 'asphalt')
    gm.box(x - SW - 3.5, -2500, G, x - SW, 2500, G + 0.15, 'walk')
    gm.box(x + SW, -2500, G, x + SW + 3.5, 2500, G + 0.15, 'walk')
for y in YL:
    gm.box(-195, y - SW, G, 2500, y + SW, G + 0.03, 'asphalt')
    gm.box(-195, y - SW - 3.5, G, 2500, y - SW, G + 0.15, 'walk')
    gm.box(-195, y + SW, G, 2500, y + SW + 3.5, G + 0.15, 'walk')
# promenade
gm.box(-205, -2500, G, -197.5, 2500, G + 0.15, 'stone')
# our garden: paths, pool, hedges
gm.box(4, -49.5, G, 8, BY0 - 4, G + 0.05, 'stone')
gm.box(-36, -20, G, -12, 2, G + 0.06, 'stone')
gm.box(-33, -17, G + 0.06, -15, -1, G + 0.08, 'pool')
gm.box(-12, -10, G, BX0, -6, G + 0.05, 'stone')
for (x0, y0, x1, y1) in ((-49, -47, 59, -46), (-49, 48, 59, 49), (-49, -46, -48, 48), (58, -46, 59, 48)):
    gm.box(x0, y0, G, x1, y1, G + 1.0, 'hedge')
gm.build(gcol)

sea = MB('Sea', ['sea'])
sea.box(-30000, -30000, G - 1.25, -255, 30000, G - 0.95, 'sea')
sea.build(gcol)

# ---------------------------------------------------------------- neighbors
ncol = coll('23_Neighbors')
def neighbor(i, x, y, w, d, nf):
    mb = MB(f'Nbr_{i:03d}', ['facade', 'slab', 'rail', 'roof', 'metal'])
    H = nf * FH
    mb.box(x, y, G, x + w, y + d, G + H - 0.3, 'facade')
    for k in range(1, nf + 1):
        z = G + k * FH
        mb.box(x - 0.2, y - 0.2, z - 0.3, x + w + 0.2, y + d + 0.2, z, 'slab')
    mb.box(x, y, G + H, x + w, y + d, G + H + 0.05, 'roof')
    mb.box(x + w * 0.3, y + d * 0.3, G + H, x + w * 0.6, y + d * 0.6, G + H + 2.5, 'slab')
    # stacked balconies on two facades
    for side in random.sample(['-x', '+x', '-y', '+y'], 2):
        cols = random.sample(range(1, 5), 2)
        for c in cols:
            for k in range(1, nf):
                z = G + k * FH
                if side in ('-y', '+y'):
                    cx = x + w * c / 5
                    yy = y if side == '-y' else y + d
                    s_ = -1 if side == '-y' else 1
                    mb.box(cx - 1.8, yy, z - 0.2, cx + 1.8, yy + s_ * 1.6, z + 0.1, 'slab')
                    mb.box(cx - 1.8, yy + s_ * 1.57, z + 0.1, cx + 1.8, yy + s_ * 1.6, z + 1.05, 'rail')
                else:
                    cy = y + d * c / 5
                    xx = x if side == '-x' else x + w
                    s_ = -1 if side == '-x' else 1
                    mb.box(xx, cy - 1.8, z - 0.2, xx + s_ * 1.6, cy + 1.8, z + 0.1, 'slab')
                    mb.box(xx + s_ * 1.57, cy - 1.8, z + 0.1, xx + s_ * 1.6, cy + 1.8, z + 1.05, 'rail')
    return mb.build(ncol)

def blocks():
    for i in range(len(XL) - 1):
        for j in range(len(YL) - 1):
            yield XL[i] + SW + 3.5, YL[j] + SW + 3.5, XL[i + 1] - SW - 3.5, YL[j + 1] - SW - 3.5

PARKS = {(1, 4)}   # block north of ours is a park
TREES = []         # (x, y, kind)
bi = 0
for i in range(len(XL) - 1):
    for j in range(len(YL) - 1):
        x0, y0 = XL[i] + SW + 3.5, YL[j] + SW + 3.5
        x1, y1 = XL[i + 1] - SW - 3.5, YL[j + 1] - SW - 3.5
        if (i, j) == (1, 3):        # our block
            continue
        if (i, j) in PARKS:
            for _ in range(45):
                TREES.append((random.uniform(x0 + 4, x1 - 4), random.uniform(y0 + 4, y1 - 4), 'round'))
            continue
        # 2x2 plots per block
        for px in range(2):
            for py in range(2):
                if random.random() < 0.12:
                    continue
                cw, cd = (x1 - x0) / 2, (y1 - y0) / 2
                w, d = random.uniform(18, 30), random.uniform(16, 26)
                bx = x0 + px * cw + random.uniform(4, max(4.1, cw - w - 4))
                by = y0 + py * cd + random.uniform(4, max(4.1, cd - d - 4))
                dist = math.hypot(bx - 8, by + 8)
                nf = random.choice([6, 8, 9, 12, 14, 16, 18, 22, 26]) if dist < 600 else random.choice([5, 8, 10, 12])
                neighbor(bi, bx, by, w, d, nf); bi += 1
                for _ in range(3):
                    TREES.append((bx + random.uniform(-3, w + 3), by - random.uniform(3, 6), 'round'))

# far skyline (cheap boxes)
far = MB('FarCity', ['facade', 'roof'])
for _ in range(260):
    a = random.uniform(-1.2, 1.2)
    r = random.uniform(1000, 1900)
    x, y = 300 + r * math.cos(a), r * math.sin(a)
    w, d, h = random.uniform(20, 45), random.uniform(20, 45), random.uniform(15, 110)
    far.box(x, y, G, x + w, y + d, G + h, 'facade')
far.build(ncol)

# ---------------------------------------------------------------- vegetation
vcol = coll('24_Vegetation')
proto = coll('29_Prototypes')

def make_round_tree(name, mat='leaf'):
    mb = MB(name, ['trunk', mat])
    r = bmesh.ops.create_cone(mb.bm, cap_ends=True, segments=8, radius1=0.2, radius2=0.12, depth=3.4,
                              matrix=Matrix.Translation((0, 0, 1.7)))
    mb.mat_geom(r['verts'], 'trunk')
    for (cx, cy, cz, rad) in ((0, 0, 4.4, 2.1), (0.9, 0.4, 3.8, 1.5), (-0.8, -0.5, 4.0, 1.6), (0.2, -0.3, 5.3, 1.4)):
        r = bmesh.ops.create_icosphere(mb.bm, subdivisions=3, radius=rad, matrix=Matrix.Translation((cx, cy, cz)))
        for v in r['verts']:
            n_ = v.co - Vector((cx, cy, cz))
            v.co += n_.normalized() * noise.noise(v.co * 0.9) * 0.55 * rad
        mb.mat_geom(r['verts'], mat)
    return mb.build(proto, smooth=True)

def make_palm(name):
    mb = MB(name, ['palmtr', 'palm'])
    r = bmesh.ops.create_cone(mb.bm, cap_ends=True, segments=8, radius1=0.28, radius2=0.2, depth=9,
                              matrix=Matrix.Translation((0, 0, 4.5)))
    mb.mat_geom(r['verts'], 'palmtr')
    for i in range(12):
        a = i / 12 * math.tau
        rot = Matrix.Rotation(a, 4, 'Z') @ Matrix.Rotation(math.radians(-35 - 10 * (i % 2)), 4, 'Y')
        mtx = Matrix.Translation((0, 0, 9.0)) @ rot @ Matrix.Translation((1.9, 0, 0)) @ Matrix.LocRotScale(None, None, (3.8, 0.55, 0.04))
        r = bmesh.ops.create_cube(mb.bm, size=1.0, matrix=mtx)
        mb.mat_geom(r['verts'], 'palm')
    return mb.build(proto)

def make_cypress(name):
    mb = MB(name, ['trunk', 'leaf'])
    r = bmesh.ops.create_cone(mb.bm, cap_ends=True, segments=12, radius1=1.0, radius2=0.05, depth=8,
                              matrix=Matrix.Translation((0, 0, 4.6)))
    for v in r['verts']:
        v.co.x += noise.noise(v.co * 1.3) * 0.15
    mb.mat_geom(r['verts'], 'leaf')
    return mb.build(proto, smooth=True)

P_ROUND = [make_round_tree('Proto_Tree_A'), make_round_tree('Proto_Tree_B')]
P_PALM = make_palm('Proto_Palm')
P_CYP = make_cypress('Proto_Cypress')

def place(proto_obj, x, y, s=1.0):
    o = D.objects.new(proto_obj.name.replace('Proto_', 'Veg_'), proto_obj.data)
    o.location = (x, y, G)
    o.rotation_euler = (0, 0, random.uniform(0, math.tau))
    o.scale = (s, s, s * random.uniform(0.9, 1.15))
    vcol.objects.link(o)

for (x, y, k) in TREES:
    place(random.choice(P_ROUND), x, y, random.uniform(0.8, 1.3))
# street trees along sidewalks near the center
for x in XL[:5]:
    for y in range(-330, 330, 14):
        if any(abs(y - yy) < 14 for yy in YL):
            continue
        for s_ in (-1, 1):
            place(random.choice(P_ROUND), x + s_ * (SW + 1.8), y + random.uniform(-1, 1), random.uniform(0.7, 1.0))
# promenade palms
for y in range(-900, 900, 11):
    place(P_PALM, -201.5, y + random.uniform(-1, 1), random.uniform(0.85, 1.2))
# our garden
for (x, y) in ((-40, -30), (-40, 10), (-25, 30), (-10, 38), (30, 38), (45, 25), (45, -30), (30, -40), (-20, -40), (-42, -10)):
    place(random.choice(P_ROUND), x, y, random.uniform(1.0, 1.4))
for (x, y) in ((-14, -24), (-36, -22), (-36, 6), (-12, 6), (0, -30), (18, -30)):
    place(P_PALM, x, y, random.uniform(0.9, 1.2))
for x in range(-44, 56, 6):
    place(P_CYP, x, 44, 0.8)

# hide prototypes from render (they sit at the origin)
for o in proto.objects:
    o.hide_render = True; o.hide_viewport = True

# ---------------------------------------------------------------- people, cars, lamps
pcol = coll('25_Life')
SHIRTS = [(0.8, 0.8, 0.78), (0.12, 0.2, 0.4), (0.6, 0.15, 0.12), (0.15, 0.35, 0.2), (0.85, 0.6, 0.2),
          (0.1, 0.1, 0.1), (0.55, 0.5, 0.65), (0.9, 0.45, 0.5)]
PANTS = [(0.08, 0.1, 0.18), (0.25, 0.22, 0.2), (0.55, 0.5, 0.42), (0.05, 0.05, 0.05)]
for i, c in enumerate(SHIRTS):
    M[f'shirt{i}'] = mat(f'IC_Shirt{i}', c, 0.8)
for i, c in enumerate(PANTS):
    M[f'pants{i}'] = mat(f'IC_Pants{i}', c, 0.8)

PEOPLE = []
for i in range(len(SHIRTS)):
    sh, pa = f'shirt{i}', f'pants{i % len(PANTS)}'
    mb = MB(f'Proto_Person_{i}', [sh, pa, 'skin', 'dark'])
    mb.box(-0.13, -0.08, 0, -0.02, 0.08, 0.85, pa)
    mb.box(0.02, -0.08, 0, 0.13, 0.08, 0.85, pa)
    mb.box(-0.2, -0.11, 0.85, 0.2, 0.11, 1.45, sh)
    mb.box(-0.27, -0.06, 0.9, -0.2, 0.06, 1.42, sh)
    mb.box(0.2, -0.06, 0.9, 0.27, 0.06, 1.42, sh)
    r = bmesh.ops.create_uvsphere(mb.bm, u_segments=10, v_segments=8, radius=0.12, matrix=Matrix.Translation((0, 0, 1.6)))
    mb.mat_geom(r['verts'], 'skin')
    PEOPLE.append(mb.build(proto, smooth=False))
    PEOPLE[-1].hide_render = True; PEOPLE[-1].hide_viewport = True

def walker(x, y, dx, dy, speed=0.055):
    p = random.choice(PEOPLE)
    o = D.objects.new('Person', p.data)
    pcol.objects.link(o)
    o.rotation_euler = (0, 0, math.atan2(dy, dx) - math.pi / 2)
    s_ = random.uniform(0.92, 1.08); o.scale = (s_, s_, s_)
    o.location = (x, y, G + 0.15); o.keyframe_insert('location', frame=1)
    o.location = (x + dx * speed * FRAMES, y + dy * speed * FRAMES, G + 0.15); o.keyframe_insert('location', frame=FRAMES)

pref = bpy.context.preferences.edit
pref.keyframe_new_interpolation_type = 'LINEAR'
for _ in range(70):     # promenade
    d_ = random.choice((-1, 1))
    walker(random.uniform(-204, -199), random.uniform(-250, 250), 0, d_, random.uniform(0.045, 0.065))
for x in XL[:4]:        # sidewalks near the center
    for _ in range(16):
        d_ = random.choice((-1, 1))
        walker(x + random.choice((-1, 1)) * (SW + random.uniform(0.8, 2.6)), random.uniform(-200, 200), 0, d_)
for y in YL[2:6]:
    for _ in range(14):
        d_ = random.choice((-1, 1))
        walker(random.uniform(-180, 300), y + random.choice((-1, 1)) * (SW + random.uniform(0.8, 2.6)), d_, 0)
for _ in range(14):     # garden strollers
    a = random.uniform(0, math.tau)
    walker(random.uniform(-40, 50), random.uniform(-45, 40), math.cos(a), math.sin(a), 0.03)

# cars
CARC = [(0.8, 0.8, 0.8), (0.05, 0.05, 0.06), (0.5, 0.52, 0.55), (0.6, 0.05, 0.05), (0.1, 0.18, 0.4), (0.9, 0.9, 0.92)]
CARS = []
for i, c in enumerate(CARC):
    M[f'car{i}'] = mat(f'IC_Car{i}', c, 0.25, metal=0.6)
    mb = MB(f'Proto_Car_{i}', [f'car{i}', 'glass', 'dark', 'head', 'tail'])
    mb.box(-2.2, -0.9, 0.3, 2.2, 0.9, 0.95, f'car{i}')
    mb.box(-1.2, -0.8, 0.95, 1.0, 0.8, 1.45, 'glass')
    mb.box(-1.9, -0.92, 0.0, 1.9, 0.92, 0.35, 'dark')
    mb.box(2.18, -0.8, 0.6, 2.24, -0.5, 0.75, 'head'); mb.box(2.18, 0.5, 0.6, 2.24, 0.8, 0.75, 'head')
    mb.box(-2.24, -0.8, 0.65, -2.18, -0.5, 0.78, 'tail'); mb.box(-2.24, 0.5, 0.65, -2.18, 0.8, 0.78, 'tail')
    CARS.append(mb.build(proto)); CARS[-1].hide_render = True; CARS[-1].hide_viewport = True

def car(x, y, dx, dy, speed):
    o = D.objects.new('Car', random.choice(CARS).data)
    pcol.objects.link(o)
    o.rotation_euler = (0, 0, math.atan2(dy, dx))
    o.location = (x, y, G + 0.02); o.keyframe_insert('location', frame=1)
    o.location = (x + dx * speed * FRAMES, y + dy * speed * FRAMES, G + 0.02); o.keyframe_insert('location', frame=FRAMES)

for x in XL[:5]:
    for _ in range(7):
        d_ = random.choice((-1, 1))
        car(x - d_ * 3.3, random.uniform(-450, 450), 0, d_, random.uniform(0.3, 0.5))
for y in YL[1:7]:
    for _ in range(7):
        d_ = random.choice((-1, 1))
        car(random.uniform(-180, 600), y + d_ * 3.3, d_, 0, random.uniform(0.3, 0.5))
pref.keyframe_new_interpolation_type = 'BEZIER'

# street lamps around our block + night point lights
lcol = coll('26_Lamps')
lamp = MB('StreetLamps', ['metal', 'lamp'])
LAMP_PTS = []
for x in (-60, 70):
    for y in range(-75, 60, 22):
        for s_ in (-1, 1):
            LAMP_PTS.append((x + s_ * (SW + 0.8), y))
for y in (-80, 60):
    for x in range(-55, 70, 22):
        for s_ in (-1, 1):
            LAMP_PTS.append((x, y + s_ * (SW + 0.8)))
for x in range(-202, -201, 1):
    for y in range(-300, 300, 20):
        LAMP_PTS.append((-198.5, y))
for (x, y) in LAMP_PTS:
    lamp.box(x - 0.07, y - 0.07, G, x + 0.07, y + 0.07, G + 6, 'metal')
    lamp.box(x - 0.3, y - 0.3, G + 6, x + 0.3, y + 0.3, G + 6.2, 'lamp')
lamp.build(lcol)
NIGHT_LIGHTS = []
for (x, y) in LAMP_PTS[::3]:
    if x < -150:
        continue
    ld = D.lights.new('NightLamp', 'POINT'); ld.energy = 0; ld.color = (1.0, 0.78, 0.5); ld.shadow_soft_size = 0.3
    lo = D.objects.new('NightLamp', ld); lo.location = (x, y, G + 5.8); lcol.objects.link(lo)
    NIGHT.append((ld, 0.0, 1500.0))   # handled specially (energy)

# ---------------------------------------------------------------- camera
ccol = coll('27_Flythrough')
cam_d = D.cameras.new('Flythrough_Cam'); cam_d.lens = 30; cam_d.clip_end = 40000; cam_d.clip_start = 0.1
cam = D.objects.new('Flythrough_Cam', cam_d); ccol.objects.link(cam)
tgt = D.objects.new('Flythrough_Target', None); ccol.objects.link(tgt)
con = cam.constraints.new('TRACK_TO'); con.target = tgt
con.track_axis = 'TRACK_NEGATIVE_Z'; con.up_axis = 'UP_Y'
KEYS = [
    (1,   (360, 250, 190),   (-90, 0, -20)),
    (90,  (230, 330, 150),   (-20, -5, -15)),
    (170, (60, 175, 62),     (0, -6, -2)),
    (235, (-46, 56, 10),     (-2, 0, 1.4)),
    (280, (-31, 30, 6.5),    (-2.5, 0, 1.3)),
    (330, (-22, 21, 25),     (-0.5, 0, 0.6)),
    (372, (-12.5, 13.5, 19), (0, 0, 0.5)),
    (408, (-8.5, 9.5, 14.5), (0.3, 0, 0.6)),
]
for f, cl, tl in KEYS:
    cam.location = cl; cam.keyframe_insert('location', frame=f)
    tgt.location = tl; tgt.keyframe_insert('location', frame=f)
sc.camera = cam

# ---------------------------------------------------------------- birds (gulls flying past the camera)
brd = coll('28_Birds')
def bird_flock(fc, span, dist, n, side=1):
    for i in range(n):
        body_mb = MB('Bird', ['bird'])
        r = bmesh.ops.create_uvsphere(body_mb.bm, u_segments=8, v_segments=6, radius=0.5,
                                      matrix=Matrix.LocRotScale(None, None, (0.32, 0.09, 0.09)))
        body = body_mb.build(brd, smooth=True)
        wings = []
        for s_ in (-1, 1):
            wm = MB('Wing', ['bird'])
            wm.box(-0.12, 0, -0.008, 0.12, s_ * 0.6, 0.008, 'bird')
            w = wm.build(brd, parent=body)
            wings.append((w, s_))
        off = Vector((random.uniform(-6, 6), random.uniform(-3, 3), random.uniform(-6, 6)))
        speed = random.uniform(0.2, 0.28)
        phase = random.uniform(0, 6)
        for f in range(fc - span, fc + span + 1, 4):
            sc.frame_set(max(1, min(FRAMES, f)))
            mw = cam.matrix_world
            fwd = (mw.to_quaternion() @ Vector((0, 0, -1))).normalized()
            right = (mw.to_quaternion() @ Vector((1, 0, 0))).normalized()
            up = (mw.to_quaternion() @ Vector((0, 1, 0))).normalized()
            p = mw.translation + fwd * (dist + off.z) + right * (side * speed * (f - fc) + off.x) + up * (off.y + 0.6 * math.sin(f / 9 + phase))
            body.location = p
            body.rotation_euler = (0, 0, math.atan2(right.y * side, right.x * side))
            body.keyframe_insert('location', frame=f); body.keyframe_insert('rotation_euler', frame=f)
        for w, s_ in wings:
            for f in range(fc - span, fc + span + 1, 3):
                k = ((f + int(phase * 3)) // 3) % 2
                w.rotation_euler = (s_ * math.radians(35 if k else -25), 0, 0)
                w.keyframe_insert('rotation_euler', frame=f)

bird_flock(60, 70, 32, 9, 1)
bird_flock(232, 60, 22, 7, -1)
bird_flock(150, 70, 60, 6, 1)
sc.frame_set(1)

# ---------------------------------------------------------------- worlds and render settings
day_world = sc.world
nw = D.worlds.new('Night_TelAviv')
nw.use_fake_user = True
try:
    nw.use_nodes = True
except Exception:
    pass
nn, nl = nw.node_tree.nodes, nw.node_tree.links
bg = next(n for n in nn if n.bl_idname == 'ShaderNodeBackground')
tc = nn.new('ShaderNodeTexCoord')
sep = nn.new('ShaderNodeSeparateXYZ')
ramp = nn.new('ShaderNodeValToRGB')
ramp.color_ramp.elements[0].position = 0.0
ramp.color_ramp.elements[0].color = (0.045, 0.035, 0.05, 1)
ramp.color_ramp.elements[1].position = 0.35
ramp.color_ramp.elements[1].color = (0.004, 0.007, 0.022, 1)
nl.new(tc.outputs['Generated'], sep.inputs[0])
nl.new(sep.outputs['Z'], ramp.inputs['Fac'])
nl.new(ramp.outputs['Color'], bg.inputs['Color'])
bg.inputs['Strength'].default_value = 1.0
sun = D.objects['Sun']
sc['ic_sun_day'] = sun.data.energy
sc['ic_sun_day_color'] = list(sun.data.color)

sc.frame_start, sc.frame_end = 1, FRAMES
sc.render.fps = 24
sc.render.resolution_x, sc.render.resolution_y = 1080, 1080
sc.render.resolution_percentage = 100
sc.render.engine = 'BLENDER_EEVEE'
ev = sc.eevee
for k, v in (('taa_render_samples', 24), ('use_raytracing', True), ('use_shadows', True), ('use_gtao', True)):
    try:
        setattr(ev, k, v)
    except Exception:
        pass
for obj_, k in ((sc.render, 'use_motion_blur'), (ev, 'use_motion_blur')):
    try:
        setattr(obj_, k, True)
    except Exception:
        pass
try:
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = 'AgX - Medium High Contrast'
except Exception:
    pass

# store what toggles day/night for the render script
sc['ic_night_sockets'] = len(NIGHT)
import json
night_desc = []
for item, dv, nv in NIGHT:
    if isinstance(item, bpy.types.Light):
        night_desc.append(['light', item.name, dv, nv])
    else:
        node = item.node
        mat_name = next(m.name for m in D.materials if m.node_tree and node.name in m.node_tree.nodes and m.node_tree.nodes[node.name] == node)
        night_desc.append(['socket', mat_name, node.name, item.identifier, dv, nv])
sc['ic_night_json'] = json.dumps(night_desc)

fur = D.objects.get('Curves.001')
if fur:
    fur.hide_render = True   # sofa fur: 400 s per frame in Eevee, invisible at this distance
bpy.ops.wm.save_as_mainfile(filepath=OUT, compress=True)
print('BUILD_OK', OUT, 'neighbors', bi, 'trees', len(vcol.objects))
