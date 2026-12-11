"""Shared helpers for the ClaudeTextures models (run inside Blender 5.3).

Conventions
- Blender units = metres, Z up. Props: origin at bottom centre, front faces -Y
  (exported OBJ: Y up, front +Z, which is what the game's wall-mount yaw expects).
- Wall panels are built facing -Y and turned -90 deg about Z before export, so the
  OBJ is long in Z with the stone face toward -X (the loader rotates it by +90 deg).
- Textures: <name>-color.png (sRGB), <name>-normal.png (OpenGL, +Y green),
  <name>-roughness.png (linear grey). The game multiplies roughness by 0.93.
- All materials are dielectric (metalness 0); metal reads through colour + roughness,
  because the game has no environment map.
"""
import bpy, bmesh, math, os, sys
import numpy as np
from mathutils import Vector

ROOT = '/home/vlada/dungeons/ClaudeTextures'
TORCH = (1.0, 0.52, 0.22)


# ------------------------------------------------------------------ scene
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.engine = 'CYCLES'
    p = bpy.context.preferences.addons['cycles'].preferences
    for t in ('OPTIX', 'CUDA'):
        try:
            p.compute_device_type = t
            p.get_devices()
            if any(d.type == t for d in p.devices):
                for d in p.devices:
                    d.use = d.type == t
                sc.cycles.device = 'GPU'
                break
        except Exception:
            pass
    sc.view_settings.view_transform = 'AgX'
    sc.view_settings.look = 'AgX - Punchy'
    sc.world = bpy.data.worlds.new('world')
    return sc


def outdir(name):
    d = os.path.join(ROOT, name)
    os.makedirs(d, exist_ok=True)
    return d


def arg(default=None):
    a = sys.argv[sys.argv.index('--') + 1:] if '--' in sys.argv else []
    return a if a else ([default] if default else [])


# ------------------------------------------------------------------ mesh helpers
def mesh_obj(name, verts, faces, uvs=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(v) for v in verts], [], [tuple(f) for f in faces])
    me.update()
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    if uvs is not None:  # per-vertex uvs
        uv = me.uv_layers.new(name='UVMap')
        idx = np.zeros(len(me.loops), int)
        me.loops.foreach_get('vertex_index', idx)
        uv.data.foreach_set('uv', np.asarray(uvs, float)[idx].ravel())
    return ob


def grid(nx, ny, lx, ly):
    xs = np.linspace(0, lx, nx + 1)
    ys = np.linspace(0, ly, ny + 1)
    X, Y = np.meshgrid(xs, ys)
    v = np.stack([X.ravel(), Y.ravel(), np.zeros(X.size)], 1)
    i = np.arange((ny + 1) * (nx + 1)).reshape(ny + 1, nx + 1)
    f = np.stack([i[:-1, :-1].ravel(), i[:-1, 1:].ravel(), i[1:, 1:].ravel(), i[1:, :-1].ravel()], 1)
    return v, f


def lathe(name, prof, segs, jitter=0.0, seed=0, cap_top=False, cap_bot=False, phase=0.0, rfun=None):
    """prof: list of (r, z) bottom to top. rfun(angle, z, r) -> r lets a part be non-round.
    The segment-0 meridian is marked as a UV seam."""
    rng = np.random.default_rng(seed)
    verts, faces = [], []
    n = len(prof)
    for j, (r, z) in enumerate(prof):
        for i in range(segs):
            a = 2 * math.pi * i / segs + phase
            rr = r * (1 + jitter * rng.uniform(-1, 1)) if r > 0 else 0
            if rfun:
                rr = rfun(a - phase, z, rr)
            verts.append((rr * math.cos(a), rr * math.sin(a), z))
    for j in range(n - 1):
        for i in range(segs):
            a, b = j * segs + i, j * segs + (i + 1) % segs
            faces.append((a, b, b + segs, a + segs))
    if cap_bot:
        faces.append(tuple(reversed(range(segs))))
    if cap_top:
        faces.append(tuple(range((n - 1) * segs, n * segs)))
    ob = mesh_obj(name, verts, faces)
    for e in ob.data.edges:
        v0, v1 = e.vertices
        if v0 % segs == 0 and v1 % segs == 0 and abs(v0 - v1) == segs:
            e.use_seam = True
    return ob


def mod(ob, kind, apply=True, **kw):
    m = ob.modifiers.new(kind, kind)
    for k, v in kw.items():
        setattr(m, k, v)
    if apply:
        select([ob])
        bpy.ops.object.modifier_apply(modifier=m.name)
    return m


def bevel(ob, width=0.002, segs=2, angle=35):
    mod(ob, 'BEVEL', width=width, segments=segs, limit_method='ANGLE', angle_limit=math.radians(angle))


def subsurf(ob, levels=1):
    mod(ob, 'SUBSURF', levels=levels)


def uvsphere(name, r, loc, scale=(1, 1, 1), segs=12, rings=8):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=r, location=loc, segments=segs, ring_count=rings)
    ob = bpy.context.active_object
    ob.name = name
    ob.scale = scale
    return ob


def torus(name, R, r, loc, rot=(0, 0, 0), major=48, minor=8):
    bpy.ops.mesh.primitive_torus_add(major_radius=R, minor_radius=r, location=loc, rotation=rot,
                                     major_segments=major, minor_segments=minor)
    ob = bpy.context.active_object
    ob.name = name
    return ob


def box(name, size, loc=(0, 0, 0), rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot)
    ob = bpy.context.active_object
    ob.name = name
    ob.scale = size
    apply_tf(ob)
    return ob


def sweep(name, pts, radius, sides=8, flat=1.0, caps=True):
    """Tube along a polyline. radius: number or function of 0..1 along the path; flat squashes the
    section in its binormal direction (straps, handles)."""
    P = [Vector(p) for p in pts]
    n = len(P)
    T = [(P[min(i + 1, n - 1)] - P[max(i - 1, 0)]).normalized() for i in range(n)]
    ref = Vector((0, 0, 1)) if abs(T[0].z) < 0.9 else Vector((1, 0, 0))
    N = [(ref - ref.dot(T[0]) * T[0]).normalized()]
    for i in range(1, n):
        v = N[-1] - N[-1].dot(T[i]) * T[i]
        N.append(v.normalized())
    verts, faces = [], []
    for i in range(n):
        r = radius(i / (n - 1)) if callable(radius) else radius
        B = T[i].cross(N[i])
        for k in range(sides):
            a = 2 * math.pi * k / sides
            verts.append(tuple(P[i] + r * (math.cos(a) * N[i] + flat * math.sin(a) * B)))
    for i in range(n - 1):
        for k in range(sides):
            a, b = i * sides + k, i * sides + (k + 1) % sides
            faces.append((a, b, b + sides, a + sides))
    if caps:
        faces.append(tuple(reversed(range(sides))))
        faces.append(tuple(range((n - 1) * sides, n * sides)))
    ob = mesh_obj(name, verts, faces)
    fix_normals(ob)
    return ob


def tag(ob, value=None, per_face=None):
    """Face attribute 'pid' (0..1) used by materials for per-part variation."""
    me = ob.data
    at = me.attributes.get('pid') or me.attributes.new('pid', 'FLOAT', 'FACE')
    vals = np.full(len(me.polygons), value if value is not None else 0.5, float)
    if per_face is not None:
        vals = np.asarray(per_face, float)
    at.data.foreach_set('value', vals)


def smooth(ob, angle=35):
    ob.data.shade_smooth()
    ob.data.set_sharp_from_angle(angle=math.radians(angle))


def select(obs, active=None):
    bpy.ops.object.select_all(action='DESELECT')
    for o in obs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = active or obs[0]


def join(obs, name):
    select(obs)
    bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    ob.name = name
    ob.data.name = name
    return ob


def apply_tf(ob):
    select([ob])
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)


def tris(ob):
    return sum(len(p.vertices) - 2 for p in ob.data.polygons)


def displace(ob, amp, scale, seed=0, axis=None):
    """Cheap lumpy noise displacement along the vertex normals (or one axis). Positions and normals
    are read once up front: reading v.normal inside the loop makes Blender recompute every normal
    after each moved vertex, which never finishes on a dense mesh."""
    from mathutils import noise
    me = ob.data
    n = len(me.vertices)
    co = np.empty(n * 3, np.float32)
    me.vertices.foreach_get('co', co)
    co = co.reshape(n, 3)
    if axis is None:
        nr = np.empty(n * 3, np.float32)
        me.vertices.foreach_get('normal', nr)
        nr = nr.reshape(n, 3)
    else:
        nr = np.tile(np.array(axis, np.float32), (n, 1))
    off = np.array((seed * 7.1, seed * 3.3, seed * 1.7))
    p = co * scale + off
    d = np.fromiter((noise.noise(Vector(q)) for q in p.tolist()), np.float32, n)
    me.vertices.foreach_set('co', (co + nr * d[:, None] * amp).ravel())
    me.update()


def uv_unwrap(ob, angle=50, margin=0.006):
    """Seams on sharp edges plus any seams already marked (lathe meridians), then unwrap and pack."""
    select([ob])
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_mode(type='EDGE')
    bpy.ops.mesh.select_all(action='DESELECT')
    bpy.ops.mesh.edges_select_sharp(sharpness=math.radians(angle))
    bpy.ops.mesh.mark_seam(clear=False)
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.unwrap(method='ANGLE_BASED', margin=margin)
    bpy.ops.uv.average_islands_scale()
    bpy.ops.uv.pack_islands(margin=margin, rotate=True)
    bpy.ops.object.mode_set(mode='OBJECT')


def uv_smart(ob, angle=66, margin=0.004):
    """Box-like models: project each flat side on its own, no stretched unwraps."""
    select([ob])
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.smart_project(angle_limit=math.radians(angle), island_margin=margin)
    bpy.ops.object.mode_set(mode='OBJECT')


def uv_shrink(ob, minor, factor=0.35, margin=0.004):
    """Give less texture space to faces nobody looks at (backs, undersides, insides).
    minor(centre, normal) -> True for such a face. Each is shrunk in place, then all are repacked."""
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    uvl = bm.loops.layers.uv.active
    for f in bm.faces:
        if minor(f.calc_center_median(), f.normal):
            cu = sum((lp[uvl].uv for lp in f.loops), Vector((0, 0))) / len(f.loops)
            for lp in f.loops:
                lp[uvl].uv = cu + (lp[uvl].uv - cu) * factor
    bm.to_mesh(ob.data)
    bm.free()
    select([ob])
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.uv.select_all(action='SELECT')
    bpy.ops.uv.pack_islands(margin=margin, rotate=True)
    bpy.ops.object.mode_set(mode='OBJECT')


def part_id(ob, value):
    """Face attribute 'part': which separately exported moving part a face belongs to (0 = fixed)."""
    me = ob.data
    at = me.attributes.get('part') or me.attributes.new('part', 'INT', 'FACE')
    at.data.foreach_set('value', np.full(len(me.polygons), value, np.int32))


def seg_id(ob, value):
    """Face attribute 'seg': which segment of a jointed part a face belongs to (thigh 0, shin 1, foot 2)."""
    me = ob.data
    at = me.attributes.get('seg') or me.attributes.new('seg', 'INT', 'FACE')
    at.data.foreach_set('value', np.full(len(me.polygons), value, np.int32))


def export_parts(low, name, d, parts, cap=False):
    """parts: {suffix: (part id, pivot)} or (part id, pivot, segment, parent). Writes
    <name>-<suffix>.obj for each, sharing the model's textures, with the pivot (hinge, axle, joint)
    moved to the origin, and <name>-parts.json with each pivot in the full model's OBJ coordinates
    (x right, y up, z toward the viewer of the export). A part with a segment is one bone of a
    jointed limb: 'parent' names the part it hangs from, and its pivot relative to that parent is
    the difference of the two pivots."""
    import json
    info = {}
    for k, v in parts.items():
        p = v[1]
        info[k] = {'file': f'{name}-{k}.obj', 'pivot': [round(p[0], 4), round(p[2], 4), round(-p[1], 4)]}
        if len(v) > 3 and v[3]:
            info[k]['parent'] = v[3]
    with open(os.path.join(d, f'{name}-parts.json'), 'w') as fh:
        json.dump(info, fh, indent=1)
    for suffix, v in parts.items():
        pid, pivot, seg = v[0], v[1], (v[2] if len(v) > 2 else None)
        c = low.copy()
        c.data = low.data.copy()
        bpy.context.scene.collection.objects.link(c)
        bm = bmesh.new()
        bm.from_mesh(c.data)
        lay = bm.faces.layers.int['part']
        sl = bm.faces.layers.int.get('seg') if seg is not None else None
        bmesh.ops.delete(bm, geom=[f for f in bm.faces if f[lay] != pid or (sl is not None and f[sl] != seg)], context='FACES')
        if cap:     # a part cut out of a one-piece skin: close the cut so nothing is seen through it
            uvl = bm.loops.layers.uv.active
            rim = {l.vert.index: l[uvl].uv.copy() for f in bm.faces for l in f.loops if any(e.is_boundary for e in l.vert.link_edges)}
            new = bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if e.is_boundary], sides=0)['faces']
            for f in new:
                for l in f.loops:
                    l[uvl].uv = rim.get(l.vert.index, (0.5, 0.5))
            bmesh.ops.triangulate(bm, faces=new)
        bmesh.ops.translate(bm, verts=bm.verts, vec=-Vector(pivot))
        bm.to_mesh(c.data)
        bm.free()
        export_obj(c, os.path.join(d, f'{name}-{suffix}.obj'))
        print(f'PART {name}-{suffix}: tris={tris(c)} pivot=({pivot[0]:.3f},{pivot[1]:.3f},{pivot[2]:.3f})')
        bpy.data.objects.remove(c)


# ------------------------------------------------------------------ node builder
MATS = {}


class NB:
    """Small shader-graph builder. finish() records colour/roughness/normal sockets for baking."""

    def __init__(self, name):
        self.mat = bpy.data.materials.new(name)
        self.mat.use_nodes = True
        self.nt = self.mat.node_tree
        self.nt.nodes.clear()
        self.out = self.n('ShaderNodeOutputMaterial')
        MATS[self.mat.name] = self

    def n(self, t, **kw):
        node = self.nt.nodes.new(t)
        for k, v in kw.items():
            if k.startswith('_'):
                setattr(node, k[1:], v)
            else:
                self.set(node.inputs[k], v)
        return node

    def set(self, sock, v):
        if isinstance(v, bpy.types.NodeSocket):
            self.nt.links.new(v, sock)
        else:
            for link in list(sock.links):
                self.nt.links.remove(link)
            if isinstance(v, (tuple, list)) and len(v) == 3 and sock.type == 'RGBA':
                sock.default_value = (*v, 1)
            elif isinstance(v, (int, float)) and sock.type == 'RGBA':
                sock.default_value = (v, v, v, 1)
            else:
                sock.default_value = v

    def co(self, scale=(1, 1, 1), loc=(0, 0, 0), rot=(0, 0, 0), space='Object'):
        tc = self.n('ShaderNodeTexCoord')
        mp = self.n('ShaderNodeMapping', Location=loc, Rotation=rot,
                    Scale=scale if isinstance(scale, (tuple, list)) else (scale,) * 3)
        self.set(mp.inputs['Vector'], tc.outputs[space])
        return mp.outputs['Vector']

    def noise(self, vec, scale=5, detail=6, rough=0.55, dist=0.0, col=False):
        nd = self.n('ShaderNodeTexNoise', Vector=vec, Scale=scale, Detail=detail, Roughness=rough, Distortion=dist)
        return nd.outputs['Color' if col else 'Fac']

    def voronoi(self, vec, scale=5, feature='F1', out='Distance', rand=1.0):
        nd = self.n('ShaderNodeTexVoronoi', Vector=vec, Scale=scale, Randomness=rand, _feature=feature)
        return nd.outputs[out]

    def wave(self, vec, scale=5, dist=0, direction='Z', kind='BANDS', detail=2, profile='SIN'):
        nd = self.n('ShaderNodeTexWave', Vector=vec, Scale=scale, Distortion=dist, Detail=detail,
                    _wave_type=kind, _bands_direction=direction, _rings_direction=direction, _wave_profile=profile)
        return nd.outputs['Fac']

    def math(self, op, a, b=0.0, clamp=False):
        nd = self.n('ShaderNodeMath', _operation=op, _use_clamp=clamp)
        self.set(nd.inputs[0], a)
        self.set(nd.inputs[1], b)
        return nd.outputs[0]

    def mr(self, v, a, b, c=0.0, d=1.0, interp='LINEAR'):
        nd = self.n('ShaderNodeMapRange', _interpolation_type=interp)
        self.set(nd.inputs['Value'], v)
        for k, x in zip(('From Min', 'From Max', 'To Min', 'To Max'), (a, b, c, d)):
            self.set(nd.inputs[k], x)
        return nd.outputs['Result']

    def ramp(self, fac, stops):
        nd = self.n('ShaderNodeValToRGB')
        self.set(nd.inputs['Fac'], fac)
        el = nd.color_ramp.elements
        while len(el) < len(stops):
            el.new(0.5)
        for e, (p, c) in zip(el, stops):
            e.position = p
            e.color = (*c, 1)
        return nd.outputs['Color']

    def mix(self, fac, a, b, blend='MIX'):
        nd = self.n('ShaderNodeMix', _data_type='RGBA', _blend_type=blend)
        ins = {s.identifier: s for s in nd.inputs}
        self.set(ins['Factor_Float'], fac)
        self.set(ins['A_Color'], a)
        self.set(ins['B_Color'], b)
        return [s for s in nd.outputs if s.identifier == 'Result_Color'][0]

    def mixf(self, fac, a, b):
        return self.math('ADD', self.math('MULTIPLY', a, self.math('SUBTRACT', 1.0, fac)),
                         self.math('MULTIPLY', b, fac))

    def scale(self, col, f):
        nd = self.n('ShaderNodeVectorMath', _operation='SCALE')
        self.set(nd.inputs[0], col)
        self.set(nd.inputs['Scale'], f)
        return nd.outputs[0]

    def vadd(self, a, b):
        nd = self.n('ShaderNodeVectorMath', _operation='ADD')
        self.set(nd.inputs[0], a)
        self.set(nd.inputs[1], b)
        return nd.outputs[0]

    def xyz(self, space='Object'):
        sep = self.n('ShaderNodeSeparateXYZ')
        self.set(sep.inputs[0], self.n('ShaderNodeTexCoord').outputs[space])
        return sep.outputs

    def attr(self, name='pid'):
        return self.n('ShaderNodeAttribute', _attribute_name=name).outputs['Fac']

    def finish(self, col, rough, height=None, ao=0.0, ao_dist=0.04, bump=1.0, glow=None):
        """glow: optional emission colour (embers, lamps); baked to <name>-emissive.png."""
        if ao:
            aon = self.n('ShaderNodeAmbientOcclusion', Distance=ao_dist, _only_local=True, _samples=16)
            col = self.scale(col, self.mr(aon.outputs['AO'], 0, 1, 1 - ao, 1))
        bsdf = self.n('ShaderNodeBsdfPrincipled', **{'Base Color': col, 'Roughness': rough})
        if height is not None:
            bp = self.n('ShaderNodeBump', Height=height, Distance=1.0, Strength=bump)
            self.set(bsdf.inputs['Normal'], bp.outputs['Normal'])
        self.set(self.out.inputs['Surface'], bsdf.outputs[0])
        self.col, self.rough, self.bsdf, self.glow = col, rough, bsdf, glow
        return self.mat


# ------------------------------------------------------------------ material kit (linear colours)
# Kit functions take an NB and return (colour, roughness, height) sockets so callers can layer
# stains or wear on top before nb.finish().
def grime(nb, col, amount=0.35, scale=3.0, seed=0.0):
    g = nb.noise(nb.co(1, loc=(seed, seed, seed)), scale, 4, 0.6)
    return nb.scale(col, nb.mr(g, 0.35, 0.7, 1 - amount, 1.0))


def wood_s(nb, dark=(0.03, 0.018, 0.01), mid=(0.075, 0.046, 0.025), light=(0.14, 0.095, 0.055),
           grain=(1, 1, 0.05), gscale=40, var=0.3, seed=0.0, rough=(0.6, 0.88)):
    """Aged wood. grain = mapping scale, the small component is the grain direction.
    Face attribute 'pid' shifts the pattern and tone per board."""
    pid = nb.attr()
    co = nb.vadd(nb.co(grain, loc=(seed, seed * 1.3, seed * 0.7)), nb.scale((13.7, 7.3, 3.1), pid))
    fib = nb.noise(co, gscale * 2.2, 8, 0.65)
    band = nb.noise(co, gscale * 0.3, 5, 0.55, 2.2)
    f = nb.math('ADD', nb.math('MULTIPLY', fib, 0.4), nb.math('MULTIPLY', band, 0.6))
    f = nb.math('ADD', f, nb.math('MULTIPLY', nb.math('SUBTRACT', pid, 0.5), var))
    col = nb.ramp(f, [(0.28, dark), (0.5, mid), (0.72, light)])
    cr = nb.mr(nb.noise(co, gscale * 0.7, 4, 0.6), 0.6, 0.68, 0, 1)   # weathering checks along the grain
    col = nb.scale(col, nb.mr(cr, 0, 1, 1, 0.3))
    h = nb.math('ADD', nb.math('MULTIPLY', fib, 0.0007), nb.math('MULTIPLY', band, 0.0009))
    h = nb.math('SUBTRACT', h, nb.math('MULTIPLY', cr, 0.0022))
    r = nb.mr(fib, 0.3, 0.7, rough[0], rough[1])
    return col, r, h


def iron_s(nb, base=(0.016, 0.015, 0.014), rust=(0.05, 0.022, 0.009), rust_amt=0.5, seed=0.0):
    """Forged iron as a dielectric: dark, pitted, with rust blooms and brighter worn patches."""
    co = nb.co(1, loc=(seed, seed * 0.7, seed * 1.9))
    pit = nb.noise(co, 140, 6, 0.65)
    ham = nb.voronoi(co, 55, 'SMOOTH_F1')
    m = nb.mr(nb.noise(co, 14, 7, 0.7, 0.4), 0.6 - rust_amt * 0.2, 0.74 - rust_amt * 0.2, 0, 1)
    tone = nb.mr(nb.noise(co, 40, 4, 0.6), 0, 1, 0.7, 1.35)
    col = nb.mix(m, nb.scale(base, tone), nb.scale(rust, tone))
    col = nb.mix(nb.mr(pit, 0.62, 0.78, 0, 0.7), col, (0.008, 0.006, 0.005))
    r = nb.mixf(m, nb.mr(pit, 0.3, 0.7, 0.5, 0.72), 0.92)
    h = nb.math('ADD', nb.math('MULTIPLY', pit, 0.0005), nb.math('MULTIPLY', m, 0.0005))
    h = nb.math('ADD', h, nb.math('MULTIPLY', ham, 0.0012))
    return col, r, h


# ------------------------------------------------------------------ baking
def _img(name, size, data=False):
    im = bpy.data.images.new(name, size, size, alpha=False, float_buffer=False)
    if data:
        im.colorspace_settings.name = 'Non-Color'
    return im


def _target(obs, im):
    for ob in obs:
        for slot in ob.material_slots:
            nt = slot.material.node_tree
            node = nt.nodes.get('BAKE') or nt.nodes.new('ShaderNodeTexImage')
            node.name = 'BAKE'
            node.image = im
            nt.nodes.active = node


def _surface(mat, sock_name):
    nb = MATS[mat.name]
    if sock_name == 'bsdf':
        nb.set(nb.out.inputs['Surface'], nb.bsdf.outputs[0])
        return
    em = nb.nt.nodes.get('BAKE_EM') or nb.n('ShaderNodeEmission')
    em.name = 'BAKE_EM'
    glow = nb.glow if nb.glow is not None else (0.0, 0.0, 0.0)
    nb.set(em.inputs['Color'], {'col': nb.col, 'rough': nb.rough, 'glow': glow}[sock_name])
    nb.set(nb.out.inputs['Surface'], em.outputs[0])


def save_img(im, path):
    im.filepath_raw = path
    im.file_format = 'PNG'
    im.save()
    im.filepath = path


def img_np(im):
    w, h = im.size
    a = np.empty(w * h * 4, np.float32)
    im.pixels.foreach_get(a)
    return a.reshape(h, w, 4)[..., :3].astype(float)


def s2l(a):
    return np.where(a <= 0.04045, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)


def _bakeslot(low, name):
    if not low.material_slots:
        nb = NB(name + '-bakeslot')
        nb.finish((0.5, 0.5, 0.5), 0.5)
        low.data.materials.append(nb.mat)


def bake_hilo(his, low, name, d, size=1024, cage=0.015, ray=0.04, ao=0.85, ao_dist=0.2, ao_gamma=1.0):
    """Bake colour, roughness, tangent normal and AO from the high-poly objects onto the game mesh.
    AO is multiplied into the base colour (linear) because the game material has no AO slot."""
    sc = bpy.context.scene
    _bakeslot(low, name)
    sc.world.light_settings.distance = ao_dist
    mats = {s.material for h in his for s in h.material_slots}
    res = {}
    glowing = any(MATS[m.name].glow is not None for m in mats)
    for p in ('color', 'roughness') + (('emissive',) if glowing else ()) + ('normal', 'ao'):
        im = _img(f'{name}-{p}', size, data=p not in ('color', 'emissive'))
        _target([low], im)
        for m in mats:
            _surface(m, {'color': 'col', 'roughness': 'rough', 'emissive': 'glow'}.get(p, 'bsdf'))
        sc.cycles.samples = 160 if p == 'ao' else 16
        select(his + [low], active=low)
        kw = dict(use_selected_to_active=True, cage_extrusion=cage, max_ray_distance=ray, margin=32)   # wide: thin islands bleed black into the mipmaps otherwise
        if p == 'normal':
            bpy.ops.object.bake(type='NORMAL', normal_space='TANGENT', **kw)
        else:
            bpy.ops.object.bake(type='AO' if p == 'ao' else 'EMIT', **kw)
        res[p] = im
    c = s2l(img_np(res['color']))
    a = img_np(res['ao'])[..., :1]
    c *= (1 - ao) + ao * a ** ao_gamma
    write_png(c, os.path.join(d, f'{name}-color.png'), srgb=True)
    for p in ('roughness', 'normal', 'ao') + (('emissive',) if glowing else ()):
        save_img(res[p], os.path.join(d, f'{name}-{p}.png'))


def stash(obs, coll='high'):
    """Keep the high-poly source in the .blend, hidden."""
    c = bpy.data.collections.get(coll) or bpy.data.collections.new(coll)
    if c.name not in bpy.context.scene.collection.children:
        bpy.context.scene.collection.children.link(c)
    for o in obs:
        for u in o.users_collection:
            u.objects.unlink(o)
        c.objects.link(o)
        o.hide_render = True
    c.hide_viewport = True


def baked_material(name, d):
    nb = NB(name + '-baked')
    tc = nb.n('ShaderNodeTexCoord')

    def tex(p, data):
        im = bpy.data.images.load(os.path.join(d, f'{name}-{p}.png'), check_existing=True)
        if data:
            im.colorspace_settings.name = 'Non-Color'
        t = nb.n('ShaderNodeTexImage', _image=im)
        nb.set(t.inputs['Vector'], tc.outputs['UV'])
        return t.outputs['Color']

    nm = nb.n('ShaderNodeNormalMap', Color=tex('normal', True))
    r = nb.math('MULTIPLY', nb.n('ShaderNodeSeparateColor', Color=tex('roughness', True)).outputs[1], 0.93)
    bsdf = nb.n('ShaderNodeBsdfPrincipled', **{'Base Color': tex('color', False), 'Roughness': r,
                                                'Normal': nm.outputs['Normal']})
    nb.set(nb.out.inputs['Surface'], bsdf.outputs[0])
    return nb.mat


def use_baked(ob, name, d, keep_source=True):
    if keep_source:
        src = ob.copy()
        src.data = ob.data.copy()
        src.name = name + '-procedural'
        bpy.context.scene.collection.objects.link(src)
        src.hide_render = True
        src.hide_set(True)
    ob.data.materials.clear()
    ob.data.materials.append(baked_material(name, d))
    ob.data.polygons.foreach_set('material_index', np.zeros(len(ob.data.polygons), int))
    ob.data.update()


# ------------------------------------------------------------------ export / preview / save
def export_obj(ob, path, pivot_to_origin=False):
    loc = ob.location.copy()
    if pivot_to_origin:
        ob.location = (0, 0, 0)
    select([ob])
    bpy.ops.wm.obj_export(filepath=path, export_selected_objects=True, export_materials=False,
                          export_triangulated_mesh=True, forward_axis='NEGATIVE_Z', up_axis='Y',
                          export_uv=True, export_normals=True, apply_modifiers=True)
    ob.location = loc


def _dark_mat():
    nb = NB('preview-backdrop')
    co = nb.co(1)
    v = nb.voronoi(co, 3.0, 'DISTANCE_TO_EDGE')
    tone = nb.mr(nb.noise(co, 6, 5, 0.6), 0.3, 0.7, 0.05, 0.11)
    col = nb.scale((1.0, 0.92, 0.82), nb.math('MULTIPLY', tone, nb.mr(v, 0.0, 0.04, 0.35, 1.0)))
    nb.finish(col, 0.9, nb.math('MULTIPLY', v, 0.01), ao=0.0)
    return nb.mat


def _plane(name, size, loc, rot, mat):
    bpy.ops.mesh.primitive_plane_add(size=size, location=loc, rotation=rot)
    p = bpy.context.active_object
    p.name = name
    p.data.materials.append(mat)
    return p


def _look(cam, target):
    d = Vector(target) - cam.location
    cam.rotation_euler = d.to_track_quat('-Z', 'Y').to_euler()


def preview(path, target, cam_pos, lights, res=(560, 420), lens=35, backdrop='corner', world=0.004):
    """lights: list of (location, watts, colour). backdrop: 'corner', 'floor' or None."""
    sc = bpy.context.scene
    col = bpy.data.collections.get('preview') or bpy.data.collections.new('preview')
    if col.name not in sc.collection.children:
        sc.collection.children.link(col)
    made = []
    if backdrop:
        m = _dark_mat()
        made.append(_plane('pv-floor', 8, (0, 0, -0.001), (0, 0, 0), m))
        if backdrop == 'corner':
            made.append(_plane('pv-wall', 8, (0, 0.6, 2), (math.radians(90), 0, 0), m))
    for i, (loc, w, c) in enumerate(lights):
        ld = bpy.data.lights.new(f'pv-light{i}', 'POINT')
        ld.energy, ld.color, ld.shadow_soft_size = w, c, 0.03
        lo = bpy.data.objects.new(f'pv-light{i}', ld)
        lo.location = loc
        sc.collection.objects.link(lo)
        made.append(lo)
    cd = bpy.data.cameras.new('pv-cam')
    cd.lens = lens
    cam = bpy.data.objects.new('pv-cam', cd)
    cam.location = cam_pos
    sc.collection.objects.link(cam)
    _look(cam, target)
    made.append(cam)
    for o in made:
        for c in o.users_collection:
            c.objects.unlink(o)
        col.objects.link(o)
    sc.camera = cam
    w = bpy.data.worlds.new('pv-world')
    w.use_nodes = True
    w.node_tree.nodes['Background'].inputs['Color'].default_value = (world, world, world * 1.2, 1)
    sc.world = w
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.resolution_percentage = 100
    sc.cycles.samples = 64
    sc.cycles.use_denoising = True
    sc.render.image_settings.file_format = 'PNG'
    sc.render.filepath = path
    bpy.ops.render.render(write_still=True)
    return made


def save_blend(name, d):
    bpy.ops.file.make_paths_relative() if bpy.data.filepath else None
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(d, f'{name}.blend'), relative_remap=True, compress=True)


def report(ob, name):
    dims = ob.dimensions
    print(f'REPORT {name}: tris={tris(ob)} dims=({dims.x:.3f},{dims.y:.3f},{dims.z:.3f})')


# ------------------------------------------------------------------ numpy texture tools (tiling)
def fbm(shape, size, beta=2.0, kmin=1.0, kmax=None, stretch=(1, 1), seed=0):
    """Tileable fractal noise (std 1). size=(Lx, Ly) metres; k in cycles/metre."""
    rng = np.random.default_rng(seed)
    h, w = shape
    ky = np.fft.fftfreq(h, d=size[1] / h)[:, None] * stretch[1]
    kx = np.fft.fftfreq(w, d=size[0] / w)[None, :] * stretch[0]
    k = np.sqrt(kx * kx + ky * ky)
    f = np.where(k >= kmin, np.maximum(k, 1e-6) ** (-beta / 2), 0.0)
    if kmax:
        f *= np.exp(-(k / kmax) ** 2)
    n = np.real(np.fft.ifft2(np.fft.fft2(rng.standard_normal(shape)) * f))
    return (n - n.mean()) / (n.std() + 1e-9)


def blur(a, sigma, size):
    h, w = a.shape
    ky = np.fft.fftfreq(h, d=size[1] / h)[:, None]
    kx = np.fft.fftfreq(w, d=size[0] / w)[None, :]
    g = np.exp(-2 * (math.pi * sigma) ** 2 * (kx * kx + ky * ky))
    return np.real(np.fft.ifft2(np.fft.fft2(a) * g))


def sstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def sample(H, x, y, size):
    """Bilinear periodic sample of H (rows = y bottom->top) at metre coords."""
    h, w = H.shape
    px = (np.asarray(x) / size[0]) * w - 0.5
    py = (np.asarray(y) / size[1]) * h - 0.5
    x0, y0 = np.floor(px).astype(int), np.floor(py).astype(int)
    fx, fy = px - x0, py - y0
    a = H[y0 % h, x0 % w] * (1 - fx) + H[y0 % h, (x0 + 1) % w] * fx
    b = H[(y0 + 1) % h, x0 % w] * (1 - fx) + H[(y0 + 1) % h, (x0 + 1) % w] * fx
    return a * (1 - fy) + b * fy


def write_png(arr, path, srgb=False):
    """arr: (h, w) or (h, w, 3) floats 0..1, row 0 = bottom. srgb=True converts linear->sRGB."""
    a = np.clip(arr, 0, 1)
    if a.ndim == 2:
        a = np.repeat(a[..., None], 3, 2)
    if srgb:
        a = np.where(a <= 0.0031308, a * 12.92, 1.055 * a ** (1 / 2.4) - 0.055)
    h, w, _ = a.shape
    im = bpy.data.images.new(os.path.basename(path)[:-4], w, h, alpha=False)
    im.colorspace_settings.name = 'Non-Color'
    px = np.concatenate([a, np.ones((h, w, 1))], 2).astype(np.float32)
    im.pixels.foreach_set(px.ravel())
    save_img(im, path)
    return im


def heightfield(name, d, H, size, color, rough, lo=(20, 44), back=None, tex=1024, hi_w=768,
                pad=0.12, ao=0.8, ao_dist=0.12, nstrength=0.7):
    """Tileable relief panel in the XY plane (relief +Z).
    H: (n, n) heights in metres over size=(lx, ly); color linear (n, n, 3); rough (n, n).
    A dense displaced grid (padded with wrapped copies so edge AO matches across the seam) is the
    high-poly; normal and AO are baked from it onto a lo[0] x lo[1] grid. Optional flat back face
    at z=back shares the UVs. Returns the low-poly object."""
    lx, ly = size
    sc = bpy.context.scene
    nx, ny = int(hi_w * (lx + 2 * pad) / lx), int(hi_w * (ly + 2 * pad) / lx)
    v, f = grid(nx, ny, lx + 2 * pad, ly + 2 * pad)
    v[:, 0] -= pad
    v[:, 1] -= pad
    v[:, 2] = sample(H, v[:, 0], v[:, 1], size)
    hi = mesh_obj(name + '-hi', v, f)
    hi.data.materials.append(bpy.data.materials.new('hi'))
    smooth(hi, 180)
    Hs = blur(H, 0.012, size)
    v, f = grid(lo[0], lo[1], lx, ly)
    v[:, 2] = sample(Hs, v[:, 0], v[:, 1], size)
    low = mesh_obj(name, v, f, uvs=np.stack([v[:, 0] / lx, v[:, 1] / ly], 1))
    smooth(low, 180)
    # flat shading normals: the normal map then carries the whole surface direction, so neighbouring
    # panels shade identically along the shared edge
    low.data.normals_split_custom_set_from_vertices([(0, 0, 1)] * len(low.data.vertices))
    _bakeslot(low, name)
    sc.world.light_settings.distance = ao_dist
    out = {}
    for p in ('normal', 'ao'):
        im = _img(f'{name}-{p}', tex, data=True)
        _target([low], im)
        sc.cycles.samples = 8 if p == 'normal' else 192
        select([hi, low], active=low)
        kw = dict(use_selected_to_active=True, cage_extrusion=0.03, max_ray_distance=0.08, margin=0)
        if p == 'normal':
            bpy.ops.object.bake(type='NORMAL', normal_space='TANGENT', **kw)
        else:
            bpy.ops.object.bake(type='AO', **kw)
        save_img(im, os.path.join(d, f'{name}-{p}.png'))
        out[p] = im
    if nstrength != 1:   # the game light is at the eye: full-strength normals break up at grazing angles
        nm = img_np(out['normal']) * 2 - 1
        nm[..., :2] *= nstrength
        nm /= np.linalg.norm(nm, axis=2, keepdims=True)
        out['normal'] = write_png(nm * 0.5 + 0.5, os.path.join(d, f'{name}-normal.png'))
    nr = img_np(out['normal'])[..., 0] - 0.5
    print('NORMALCHECK corr(R, -dH/dx) =', float(np.corrcoef(nr.ravel(), -(np.roll(H, -1, 1) - np.roll(H, 1, 1)).ravel())[0, 1]))
    a = img_np(out['ao'])[..., :1]
    write_png(color * ((1 - ao) + ao * a), os.path.join(d, f'{name}-color.png'), srgb=True)
    write_png(rough, os.path.join(d, f'{name}-roughness.png'))
    bpy.data.objects.remove(hi)
    if back is not None:
        bm = bmesh.new()
        bm.from_mesh(low.data)
        uvl = bm.loops.layers.uv.active
        vs = [bm.verts.new(p) for p in ((0, 0, back), (0, ly, back), (lx, ly, back), (lx, 0, back))]
        fc = bm.faces.new(vs)
        for lp, uv in zip(fc.loops, ((0, 0), (0, 1), (1, 1), (1, 0))):
            lp[uvl].uv = uv
        bm.to_mesh(low.data)
        bm.free()
        me = low.data
        nl = [(0, 0, 1)] * len(me.loops)
        for li in me.polygons[len(me.polygons) - 1].loop_indices:
            nl[li] = (0, 0, -1)
        me.normals_split_custom_set(nl)
    use_baked(low, name, d, keep_source=False)
    return low


# ------------------------------------------------------------------ prop pipeline
def fix_normals(ob):
    select([ob])
    bpy.ops.object.mode_set(mode='EDIT')
    bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.object.mode_set(mode='OBJECT')


def finish_prop(name, his, low, size=1024, cage=0.012, ray=0.035, ao=0.85, ao_dist=0.2, sharp=40,
                light=300.0, fix=True, uv='unwrap', parts=None, turn=False, minor=None, lay=False, cap=False):
    """UV the game mesh, bake from the high-poly objects, export, render a Blender preview, save.
    uv='smart' for box-like models. parts: see export_parts (pivots in the model's built position).
    turn: the model was built facing -Y like every prop but the game wants it like a wall panel
    (front -X, turned by its placement heading): rotate it after baking.
    lay: the game stands this model up before laying it down again (skeleton): export it tipped
    so that the loader's quarter turn puts it back on the floor."""
    d = outdir(name)
    for h in his:
        apply_tf(h)
    if fix:   # skip for meshes with open two-sided strips
        fix_normals(low)
    smooth(low, sharp)
    (uv if callable(uv) else uv_smart if uv == 'smart' else uv_unwrap)(low)     # uv may be a function of the mesh
    if minor:
        uv_shrink(low, minor)
    bake_hilo(his, low, name, d, size=size, cage=cage, ray=ray, ao=ao, ao_dist=ao_dist)
    use_baked(low, name, d, keep_source=False)
    stash(his)
    if turn:
        low.rotation_euler = (0, 0, math.radians(-90))
        apply_tf(low)
        parts = {k: (i, (p[1], -p[0], p[2])) for k, (i, p) in (parts or {}).items()}
    if lay:
        low.rotation_euler = (math.radians(90), 0, 0)
        apply_tf(low)
    export_obj(low, os.path.join(d, f'{name}.obj'))
    if lay:
        low.rotation_euler = (math.radians(-90), 0, 0)
        apply_tf(low)
    if parts:
        export_parts(low, name, d, parts, cap)
    report(low, name)
    if turn:      # back to facing -Y for the preview render and the saved source
        low.rotation_euler = (0, 0, math.radians(90))
        apply_tf(low)
    dm = low.dimensions
    s = max(dm) * 1.15 + 0.25
    c = (0, 0, dm.z * 0.5)
    preview(os.path.join(d, 'preview.png'), c, (s * 0.75, -s * 1.25, dm.z * 0.6 + s * 0.45),
            [((-s * 0.6, -s * 0.9, dm.z + s * 0.35), light * s * s, TORCH),
             ((s * 1.5, -s * 0.2, dm.z + 0.3), light * s * s * 0.06, (0.55, 0.65, 0.85))])
    save_blend(name, d)
    return low
