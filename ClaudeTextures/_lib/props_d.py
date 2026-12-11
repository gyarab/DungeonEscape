"""Stone: altar, pillar, wall plaque, boulder, ossuary tomb. Bone and fire: skeleton, fire pit.
Usage: blender -b --python props_d.py -- under-altar|under-pillar|under-ornament|boulder|tomb|skeleton|crypt-bonfire"""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import bpy
import ctlib as C

BASALT = ((0.003, 0.0032, 0.003), (0.008, 0.0082, 0.0075), (0.017, 0.0165, 0.015))     # dark shrine stone
LIME = ((0.012, 0.011, 0.009), (0.03, 0.027, 0.022), (0.056, 0.051, 0.043))           # pale burial limestone         # paler burial stone
RUBBLE = ((0.0045, 0.004, 0.0035), (0.011, 0.0095, 0.008), (0.023, 0.02, 0.0165))
SLATE = ((0.0028, 0.0032, 0.0038), (0.0075, 0.0083, 0.0095), (0.016, 0.0172, 0.019))   # cold dark rock       # field stone


# ------------------------------------------------------------------ mesh helpers
def co_get(ob, what='co'):
    n = len(ob.data.vertices)
    a = np.empty(n * 3, np.float32)
    ob.data.vertices.foreach_get(what, a)
    return a.reshape(n, 3).astype(np.float64)


def co_set(ob, a):
    ob.data.vertices.foreach_set('co', a.astype(np.float32).ravel())
    ob.data.update()


def face_up(ob):
    """Make a flat sheet (ash bed, dirt, cloth) face upward. Left to chance it may face down, and
    then its baked normals point into the floor and the game lights it black."""
    n = np.empty(len(ob.data.polygons) * 3, np.float32)
    ob.data.polygons.foreach_get('normal', n)
    if n.reshape(-1, 3)[:, 2].mean() < 0:
        ob.data.flip_normals()
        ob.data.update()
    return ob


def wob(p, seed, f):
    """Cheap smooth pseudo-noise (0..1) of position; the same on any mesh resolution."""
    k = np.random.default_rng(seed).normal(size=(3, 3)) * f
    return 0.5 + 0.5 * np.sin(p @ k[0] + seed) * np.sin(p @ k[1] + 1.7 * seed) * np.cos(p @ k[2])


def chip(ob, chips, seed=0):
    """Knock pieces off: each (centre, radius, depth) scoops the surface in. Every vertex of one
    chip moves the same way (the average normal there): moving each along its own normal folds
    the mesh inside out at edges and corners, which bakes as black specks."""
    co, nr = co_get(ob), co_get(ob, 'normal')
    for i, (c, r, d) in enumerate(chips):
        w = np.clip(1 - np.linalg.norm(co - np.array(c), axis=1) / r, 0, 1) ** 1.3
        if not w.any():
            continue
        way = (nr * w[:, None]).sum(0)
        way /= np.linalg.norm(way) + 1e-9
        co -= way * (w * d * (0.55 + 0.9 * wob(co, seed + i, 70)))[:, None]
    co_set(ob, co)


def dense(ob, edge=0.01, bev=0.004):
    """Bevel the arrises and subdivide until edges are about `edge` long."""
    if bev:
        C.bevel(ob, bev, 2, 40)
    C.mod(ob, 'SUBSURF', subdivision_type='SIMPLE', levels=max(1, math.ceil(math.log2(max(ob.dimensions) / edge))))
    return ob


def weather(ob, seed, amp=1.0):
    """Dressed stone after centuries: lumpy faces, softened arrises."""
    C.displace(ob, 0.0032 * amp, 9, seed)
    C.displace(ob, 0.0013 * amp, 34, seed + 1)
    C.displace(ob, 0.0005 * amp, 110, seed + 2)
    C.smooth(ob, 70)
    return ob


def block(size, loc, seed, edge=0.01, bev=0.004, amp=1.0, rot=(0, 0, 0)):
    return weather(dense(C.box('hi-block', size, loc, rot), edge, bev), seed, amp)


def low_box(size, loc, rot=(0, 0, 0), chamfer=0.005):
    l = C.box('lo', size, loc, rot)
    if chamfer:
        C.bevel(l, chamfer, 1, 40)
    return l


def relief(name, H, x0, z0, w, h, y0):
    """Dense carved panel facing -Y. H[row = z, col = x] is the height toward the viewer (metres)."""
    ny, nx = H.shape
    v, f = C.grid(nx - 1, ny - 1, w, h)
    ob = C.mesh_obj(name, np.stack([v[:, 0] + x0, y0 - H.ravel(), v[:, 1] + z0], 1), f)
    ob.data.shade_smooth()
    return ob


def gridxz(x0, z0, w, h, px):
    nx, ny = int(round(w / px)) + 1, int(round(h / px)) + 1
    return np.meshgrid(np.linspace(x0, x0 + w, nx), np.linspace(z0, z0 + h, ny))


def rock(name, seed, size, loc=(0, 0, 0), sub=5, cuts=12, flat=0.12, rot=0.0, depth=(0.62, 0.93)):
    """Broken field stone: a ball cut by random planes. Same seed gives the same stone at any `sub`.
    size = bounding box; it sits on loc with `flat` of its height sliced off underneath."""
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=sub, radius=1.0)
    ob = bpy.context.active_object
    ob.name = name
    co = co_get(ob)
    rng = np.random.default_rng(seed)
    for _ in range(cuts):
        n = rng.normal(size=3)
        n /= np.linalg.norm(n)
        over = np.clip(co @ n - rng.uniform(*depth), 0, None)
        co -= np.outer(over, n) * 0.92
    co *= (1 + 0.12 * (wob(co, seed, 2.2) - 0.5))[:, None]
    co -= (co.max(0) + co.min(0)) / 2
    co /= co.max(0)
    co[:, 2] = np.maximum(co[:, 2], -1 + 2 * flat)
    co[:, 2] = (co[:, 2] - co[:, 2].min()) / (co[:, 2].max() - co[:, 2].min())
    c, s = math.cos(rot), math.sin(rot)
    x, y = co[:, 0] * size[0] / 2, co[:, 1] * size[1] / 2
    co = np.stack([c * x - s * y + loc[0], s * x + c * y + loc[1], co[:, 2] * size[2] + loc[2]], 1)
    co_set(ob, co)
    return ob


# ------------------------------------------------------------------ stone material
def stone_s(nb, pal, seed=0.0, moss=0.3, dirt=0.25, cracks=0.6, lichen=0.0, strata=0.0):
    """Weathered stone. Returns (colour, roughness, height, cavity) for further layering."""
    dark, mid, light = pal
    co = nb.co(1, loc=(seed, seed * 1.7, seed * 0.6))
    z = nb.xyz()[2]
    big = nb.noise(co, 3.5, 5, 0.6)
    fine = nb.noise(co, 55, 6, 0.65)
    f = nb.math('ADD', nb.math('MULTIPLY', big, 0.65), nb.math('MULTIPLY', fine, 0.35))
    if strata:
        f = nb.mixf(strata, f, nb.noise(nb.co((0.25, 0.25, 9), loc=(seed, seed, seed)), 3, 4, 0.6, 1.0))
    col = nb.ramp(f, [(0.3, dark), (0.5, mid), (0.72, light)])
    speck = nb.mr(nb.voronoi(co, 260, 'F1'), 0.0, 0.1, 1, 0)                                # mineral grains
    col = nb.mix(nb.math('MULTIPLY', speck, 0.3), col, tuple(c * 1.6 for c in light))
    pt = nb.n('ShaderNodeNewGeometry').outputs['Pointiness']
    edge = nb.math('MULTIPLY', nb.mr(pt, 0.52, 0.6, 0, 1), nb.mr(fine, 0.3, 0.7, 0.3, 1))   # arrises rubbed pale
    col = nb.mix(nb.math('MULTIPLY', edge, 0.55), col, tuple(c * 1.35 for c in light))
    cav = nb.mr(pt, 0.485, 0.41, 0, 1)                                                       # dirt held in hollows
    col = nb.mix(nb.math('MULTIPLY', cav, 0.9), col, tuple(c * 0.15 for c in dark))
    stain = nb.mr(nb.noise(nb.co((1, 1, 0.22), loc=(seed, 0, 0)), 6, 5, 0.65), 0.5, 0.72, 0, 0.7)          # damp runs
    col = nb.mix(stain, col, tuple(c * 0.5 for c in dark))
    cw = nb.vadd(co, nb.scale(nb.noise(co, 6, 3, 0.5, col=True), 0.12))
    crk = nb.math('MULTIPLY', nb.mr(nb.voronoi(cw, 5.5, 'DISTANCE_TO_EDGE'), 0.0, 0.012, 1, 0),
                  nb.mr(nb.noise(co, 2.3, 3, 0.5), 0.5, 0.62, 0, cracks))                    # hairline cracks
    col = nb.mix(crk, col, (0.002, 0.002, 0.002))
    up = nb.n('ShaderNodeSeparateXYZ', Vector=nb.n('ShaderNodeNewGeometry').outputs['Normal']).outputs['Z']
    if lichen:
        lv = nb.voronoi(nb.vadd(co, nb.scale(nb.noise(co, 30, 3, 0.6, col=True), 0.03)), 28, 'F1')
        lm = nb.math('MULTIPLY', nb.mr(lv, 0.1, 0.22, 1, 0), nb.mr(nb.noise(co, 5, 3, 0.5), 0.5, 0.65, 0, lichen))
        col = nb.mix(lm, col, (0.04, 0.045, 0.032))
    mm = nb.math('MULTIPLY', nb.mr(up, 0.1, 0.85, 0.15, 1),
                 nb.mr(nb.math('ADD', nb.noise(co, 8, 5, 0.65), nb.math('MULTIPLY', cav, 0.25)), 0.56, 0.68, 0, 1))
    mm = nb.math('MULTIPLY', mm, moss)
    mt = nb.noise(co, 150, 3, 0.6)
    col = nb.mix(mm, col, nb.mix(mt, (0.006, 0.012, 0.003), (0.02, 0.032, 0.008)))
    dd = nb.math('MULTIPLY', nb.mr(z, 0.0, dirt, 1, 0, 'SMOOTHSTEP'), nb.mr(big, 0.25, 0.65, 0.5, 1))
    col = nb.mix(nb.math('MULTIPLY', dd, 0.85), col, (0.005, 0.0045, 0.0035))
    r = nb.mixf(mm, nb.mr(fine, 0.3, 0.7, 0.8, 0.97), 1.0)
    h = nb.math('SUBTRACT', nb.math('MULTIPLY', fine, 0.001), nb.math('MULTIPLY', speck, 0.0004))
    h = nb.math('SUBTRACT', h, nb.math('MULTIPLY', crk, 0.003))
    h = nb.math('ADD', h, nb.math('MULTIPLY', nb.math('MULTIPLY', mm, mt), 0.0018))
    return col, r, h, cav


def stone_mat(name, pal, bump=2.0, **kw):
    nb = C.NB(name)
    col, r, h, _ = stone_s(nb, pal, **kw)
    return nb.finish(col, r, h, bump=bump)


def hidden(c, n):
    """Faces nobody sees: undersides and the back against the wall."""
    return n.z < -0.7 or n.y > 0.7


# ------------------------------------------------------------------ altar
def altar(name='under-altar'):
    """Shrine altar: two steps, a block with corner piers and a carved sun ring, a heavy slab with an
    offering bowl cut into the top and a drain to the front. Old spills run down from it."""
    W, D = 0.65, 0.48
    hi = [block((W, D, 0.07), (0, 0, 0.035), 1), block((0.585, 0.415, 0.05), (0, 0, 0.095), 2),
          block((0.5, 0.33, 0.56), (0, 0, 0.40), 3)]
    for i, (sx, sy) in enumerate(((-1, -1), (1, -1), (-1, 1), (1, 1))):
        hi.append(block((0.075, 0.075, 0.56), (sx * 0.222, sy * 0.137, 0.40), 4 + i, bev=0.006))
    hi.append(block((0.565, 0.395, 0.036), (0, 0, 0.698), 9, bev=0.008))
    slab = dense(C.box('hi-slab', (W, D, 0.104), (0, 0, 0.768)), 0.006, 0.012)
    co = co_get(slab)
    top = co[:, 2] > 0.8195
    r = np.hypot(co[:, 0], co[:, 1] - 0.03)
    co[:, 2] -= top * 0.017 * C.sstep(0.118, 0.07, r)                                             # bowl
    co[:, 2] -= top * (co[:, 1] < -0.07) * 0.007 * C.sstep(0.013, 0.004, np.abs(co[:, 0]))        # drain
    co_set(slab, co)
    hi.append(weather(slab, 10, 0.8))
    chip(hi[-1], [((0.325, -0.24, 0.82), 0.07, 0.02), ((-0.3, -0.24, 0.72), 0.05, 0.016), ((-0.325, 0.1, 0.82), 0.045, 0.014),
                  ((0.1, -0.24, 0.82), 0.04, 0.012), ((-0.325, -0.24, 0.82), 0.05, 0.016), ((0.325, 0.05, 0.72), 0.045, 0.014),
                  ((-0.12, -0.24, 0.716), 0.035, 0.012), ((0.325, -0.1, 0.82), 0.03, 0.01)], 3)
    rim = C.torus('rim', 0.102, 0.013, (0, 0.03, 0.8215), major=96, minor=16)
    rim.scale = (1, 1, 0.62)
    C.apply_tf(rim)
    hi.append(weather(rim, 13, 0.5))
    wax, wax_lo = [], []
    for wx, wy, wh, wr in ((-0.255, 0.17, 0.048, 0.016), (-0.205, 0.192, 0.028, 0.014), (0.25, 0.175, 0.04, 0.017), (0.2, 0.19, 0.022, 0.015),
                           (0.288, 0.135, 0.014, 0.013)):                                              # burnt-down candles
        melt = lambda a, z, r: r * (1 + 0.16 * math.sin(2 * a + wx * 40) * (1 - (z - 0.82) / wh) + (0.5 if z < 0.826 else 0.0))
        c_ = C.lathe('stub', [(0.0005, 0.819), (wr, 0.819), (wr, 0.826), (wr * 0.98, 0.82 + wh), (wr * 0.6, 0.82 + wh - 0.004), (0.0005, 0.82 + wh - 0.006)], 32, rfun=melt)
        C.subsurf(c_, 2)
        c_.location = (wx, wy, 0)
        wax.append(c_)
        l_ = C.lathe('lo-stub', [(wr * 1.3, 0.82), (wr, 0.826), (wr, 0.82 + wh)], 6, cap_top=True)
        l_.location = (wx, wy, 0)
        C.apply_tf(l_)
        C.fix_normals(l_)
        wax_lo.append(l_)
    for k, (wx, wy, sc) in enumerate(((-0.3, 0.19, 1.0), (-0.27, 0.215, 0.7), (0.285, 0.2, 0.9), (-0.315, 0.15, 0.6))):          # wax run over the edge
        d_ = C.uvsphere('run', 0.012 * sc, (wx, wy, 0.8195), (1.3, 1.0, 0.3), segs=16, rings=8)
        wax.append(d_)
    for o in wax:
        C.apply_tf(o)
    wax = C.join(wax, 'hi-wax')
    C.displace(wax, 0.0006, 90, 4)
    C.smooth(wax, 80)
    nbw = C.NB(name + '-wax')
    wn = nbw.noise(nbw.co(1), 50, 5, 0.6)
    wcol = nbw.ramp(wn, [(0.3, (0.05, 0.04, 0.024)), (0.55, (0.085, 0.07, 0.044)), (0.8, (0.13, 0.11, 0.072))])
    wcol = nbw.mix(nbw.mr(nbw.noise(nbw.co(1), 160, 4, 0.7), 0.55, 0.75, 0, 0.6), wcol, (0.01, 0.008, 0.006))
    wax.data.materials.append(nbw.finish(wcol, nbw.mr(wn, 0.3, 0.7, 0.42, 0.6), nbw.math('MULTIPLY', wn, 0.0004), ao=0.85, ao_dist=0.01))      # burnt black in the cup
    chip(hi[0], [((0.325, -0.24, 0.07), 0.06, 0.02), ((-0.1, -0.24, 0.07), 0.04, 0.012)], 5)
    # carved front: ring, boss and rays
    fy, cz = -0.165, 0.43
    carve = [C.torus('ring', 0.085, 0.013, (0, fy, cz), (math.radians(90), 0, 0), major=64, minor=12)]
    carve.append(C.uvsphere('boss', 0.045, (0, fy, cz), (1, 0.3, 1), segs=32, rings=16))
    for k in range(8):
        a = math.pi / 8 + k * math.pi / 4
        carve.append(C.box('ray', (0.016, 0.014, 0.04), (0.128 * math.cos(a), fy, cz + 0.128 * math.sin(a)), (0, math.pi / 2 - a, 0)))
    for k in range(7):
        carve.append(C.box('dentil', (0.03, 0.016, 0.03), ((k - 3) * 0.048, fy, 0.2)))
    for o in carve:
        C.apply_tf(o)
    carve = C.join(carve, 'hi-carving')
    C.bevel(carve, 0.003, 2, 40)
    C.mod(carve, 'SUBSURF', subdivision_type='SIMPLE', levels=2)
    weather(carve, 12, 0.5)
    hi.append(carve)
    nb = C.NB(name + '-stone')
    col, r, h, cav = stone_s(nb, BASALT, seed=2.0, moss=0.35, dirt=0.3)
    x, y, z = nb.xyz()
    co_ = nb.co(1)
    wobx = nb.math('ADD', x, nb.math('MULTIPLY', nb.math('SUBTRACT', nb.noise(nb.co((1, 1, 0.5)), 14, 4, 0.6), 0.5), 0.11))
    run = nb.math('MULTIPLY', nb.mr(nb.math('ABSOLUTE', wobx), 0.012, 0.05, 1, 0), nb.mr(y, -0.06, -0.1, 0, 1))
    run = nb.math('MULTIPLY', run, nb.mr(nb.noise(nb.co((1, 1, 0.12)), 40, 4, 0.6), 0.38, 0.62, 0.0, 1))
    run = nb.math('MULTIPLY', run, nb.mr(z, 0.1, 0.8, 0.35, 1))
    bowl = nb.math('MULTIPLY', nb.mr(z, 0.79, 0.8, 0, 1),
                   nb.mr(nb.math('ADD', nb.math('POWER', x, 2), nb.math('POWER', nb.math('SUBTRACT', y, 0.03), 2)), 0.006, 0.014, 1, 0))
    spill = nb.math('MAXIMUM', run, bowl)
    col = nb.mix(nb.math('MULTIPLY', spill, 0.9), col, nb.mix(nb.noise(co_, 30, 3, 0.6), (0.004, 0.0016, 0.0012), (0.012, 0.0042, 0.003)))
    r = nb.mixf(spill, r, 0.42)
    soot = nb.math('MULTIPLY', nb.mr(z, 0.8, 0.815, 0, 1), nb.mr(y, 0.05, 0.2, 0, 1))                 # smoked where the candles stood
    col = nb.mix(nb.math('MULTIPLY', soot, nb.mr(nb.noise(co_, 12, 4, 0.6), 0.3, 0.7, 0.3, 0.9)), col, (0.002, 0.002, 0.002))
    m = nb.finish(col, r, h, bump=2.0)
    for o in hi:
        o.data.materials.append(m)
    hi.append(wax)
    lo = wax_lo + [low_box((W, D, 0.07), (0, 0, 0.035)), low_box((0.585, 0.415, 0.05), (0, 0, 0.095)), low_box((0.5, 0.33, 0.56), (0, 0, 0.40), chamfer=0)]
    for sx, sy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
        lo.append(low_box((0.075, 0.075, 0.56), (sx * 0.222, sy * 0.137, 0.40)))
    lo += [low_box((0.565, 0.395, 0.036), (0, 0, 0.698), chamfer=0), low_box((W, D, 0.104), (0, 0, 0.768), chamfer=0.012)]
    lr = C.torus('lo-ring', 0.085, 0.014, (0, fy, cz), (math.radians(90), 0, 0), major=16, minor=4)
    C.apply_tf(lr)
    lo.append(lr)
    lrim = C.torus('lo-rim', 0.102, 0.014, (0, 0.03, 0.8215), major=16, minor=4)
    lrim.scale = (1, 1, 0.62)
    C.apply_tf(lrim)
    lo.append(lrim)
    low = C.join(lo, name)
    C.finish_prop(name, hi, low, uv='smart', minor=hidden, cage=0.034, ray=0.07, ao=0.85, ao_dist=0.3, fix=False)


# ------------------------------------------------------------------ pillar
def pillar(name='under-pillar'):
    """Squat shrine column of four drums on a square plinth, with a carved band of bosses and a
    cushion capital under a square abacus. The drums have slipped and lost pieces."""
    P = [(0.150, 0.14), (0.160, 0.158), (0.160, 0.176), (0.134, 0.198), (0.134, 0.208), (0.142, 0.22), (0.142, 0.236),
         (0.122, 0.252), (0.120, 0.30), (0.119, 0.63), (0.116, 1.0), (0.111, 1.38), (0.1085, 1.462), (0.1155, 1.47),
         (0.114, 1.58), (0.107, 1.588), (0.105, 1.72), (0.105, 1.745), (0.114, 1.755), (0.114, 1.775), (0.105, 1.785),
         (0.108, 1.80), (0.128, 1.84), (0.150, 1.875), (0.156, 1.88)]
    joints = (0.63, 1.0, 1.38)
    slip = {0: (0.0, 0.0), 1: (0.0025, -0.001), 2: (-0.002, 0.0022), 3: (0.001, 0.0015)}

    def shape(a, z, r, fine=True):
        d = sum(z > j for j in joints)
        if 0.25 < z < 1.72:
            r += slip[d][0] * math.cos(a) + slip[d][1] * math.sin(a)
        if fine:
            for j in joints:
                r -= 0.0045 * math.exp(-((z - j) / 0.0035) ** 2)
            if 1.475 < z < 1.575:                                    # bosses round the band
                r += 0.008 * max(0.0, math.cos(6 * a)) ** 3 * math.sin(math.pi * (z - 1.475) / 0.1) ** 2
        return r
    pz = np.array([p[1] for p in P])
    pr = np.array([p[0] for p in P])
    zs = np.unique(np.concatenate([np.linspace(0.14, 1.88, 420), pz]))
    shaft = C.lathe('hi-shaft', [(float(np.interp(z, pz, pr)), float(z)) for z in zs], 160, rfun=shape)
    weather(shaft, 3, 0.9)
    chip(shaft, [((0.119, 0.0, 1.0), 0.075, 0.022), ((-0.08, -0.085, 0.63), 0.06, 0.02), ((0.02, -0.115, 1.38), 0.045, 0.016),
                 ((-0.1, 0.05, 0.3), 0.05, 0.014), ((0.11, -0.1, 1.86), 0.06, 0.02)], 7)
    plinth = block((0.32, 0.32, 0.14), (0, 0, 0.07), 5, bev=0.006)
    chip(plinth, [((0.16, -0.16, 0.14), 0.07, 0.022), ((-0.16, -0.16, 0.05), 0.05, 0.015)], 9)
    abacus = block((0.32, 0.32, 0.13), (0, 0, 1.945), 6, bev=0.008)
    chip(abacus, [((-0.16, -0.16, 1.88), 0.07, 0.022), ((0.16, 0.0, 2.01), 0.05, 0.015)], 11)
    m = stone_mat(name + '-stone', BASALT, seed=5.0, moss=0.3, dirt=0.35, cracks=0.8)
    for o in (shaft, plinth, abacus):
        o.data.materials.append(m)
    low = C.lathe(name, P, 16, cap_top=True, cap_bot=True, rfun=lambda a, z, r: shape(a, z, r, False))
    C.fix_normals(low)
    low = C.join([low, low_box((0.32, 0.32, 0.14), (0, 0, 0.07), chamfer=0.006), low_box((0.32, 0.32, 0.13), (0, 0, 1.945), chamfer=0.008)], name)
    C.finish_prop(name, [shaft, plinth, abacus], low, cage=0.025, ray=0.05, ao=0.95, ao_dist=0.3, sharp=50, fix=False)


# ------------------------------------------------------------------ wall plaque
def ornament(name='under-ornament'):
    """Carved shrine plaque for a wall: pointed-arch tablet, a rayed disc over three bars, a ledge."""
    hw, zs_, R, cx, top, back = 0.125, 0.47, 0.1525, 0.0275, 0.62, 0.04
    px = 0.0008
    X, Z = gridxz(-hw - 0.008, -0.008, 2 * hw + 0.016, top + 0.016, px)
    size = (2 * hw + 0.016, top + 0.016)

    def inside(hw_, z0, R_):
        """Distance inside a pointed-arch outline (positive inside)."""
        d = np.minimum(hw_ - np.abs(X), Z - z0)
        arc = R_ - np.maximum(np.hypot(X + cx, Z - zs_), np.hypot(X - cx, Z - zs_))
        return np.where(Z > zs_, np.minimum(d, arc), d)
    d = inside(hw, 0.0, R)
    H = 0.035 * C.sstep(-0.0005, 0.0025, d)
    H += 0.02 * C.sstep(0.0, 0.004, d) * C.sstep(0.03, 0.022, d)                    # frame
    H += 0.007 * C.sstep(0.02, 0.024, d) * C.sstep(0.04, 0.034, d)                  # inner bead
    sx, sz = X, Z - 0.405
    rr, an = np.hypot(sx, sz), np.arctan2(sz, sx)
    H += 0.019 * np.sqrt(np.clip(1 - (rr / 0.036) ** 2, 0, 1))                      # boss
    H += 0.009 * C.sstep(0.046, 0.05, rr) * C.sstep(0.064, 0.06, rr)                # ring
    ray = C.sstep(0.55, 0.8, np.cos(12 * an)) * C.sstep(0.068, 0.072, rr) * C.sstep(0.105, 0.085 + 0.012 * np.cos(12 * an), rr)
    H += 0.007 * ray * (d > 0.036)
    for bx in (-0.045, 0.0, 0.045):                                                 # three bars under a lintel
        bar = C.sstep(0.0125, 0.0095, np.abs(X - bx)) * C.sstep(0.085, 0.09, Z) * C.sstep(0.262, 0.255, Z)
        H += 0.009 * bar
    H += 0.011 * C.sstep(0.074, 0.07, np.abs(X)) * C.sstep(0.262, 0.266, Z) * C.sstep(0.288, 0.284, Z)
    H = np.maximum(H, 0.08 * C.sstep(-0.0005, 0.002, np.minimum(d, 0.045 - Z)) * (0.97 + 0.03 * C.sstep(0.004, 0.012, Z)))   # ledge
    # age: soft lumps, pitting, a crack across the tablet, bites out of the frame
    lump = C.fbm(X.shape, size, beta=2.6, kmin=3, seed=4)
    pit = C.fbm(X.shape, size, beta=1.2, kmin=60, kmax=500, seed=5)
    on = d > 0.001
    H += on * (0.0013 * lump - 0.0009 * np.clip(pit - 1.0, 0, 3))
    bite = C.sstep(1.1, 1.9, C.fbm(X.shape, size, beta=2.0, kmin=8, kmax=60, seed=8)) * C.sstep(0.04, 0.0, d)
    H -= on * 0.016 * bite
    cl = Z - (0.33 + 0.55 * X + 0.012 * np.sin(X * 90) + 0.004 * C.fbm(X.shape, size, beta=2, kmin=20, seed=9))
    H -= on * 0.006 * np.exp(-(cl / 0.0014) ** 2) * (Z > 0.05)
    H = np.where(on, np.maximum(H, 0.004), H)
    hi = relief('hi-plaque', H, -hw - 0.008, -0.008, size[0], size[1], back)
    nb = C.NB(name + '-stone')
    col, r, h, cav = stone_s(nb, BASALT, seed=8.0, moss=0.5, dirt=0.0, cracks=0.3)
    z = nb.xyz()[2]
    soot = nb.math('MULTIPLY', nb.mr(z, 0.03, 0.2, 1, 0), nb.mr(nb.noise(nb.co(1), 25, 4, 0.6), 0.3, 0.7, 0.4, 1))   # lamp soot above the ledge
    col = nb.mix(nb.math('MULTIPLY', soot, 0.7), col, (0.003, 0.003, 0.003))
    hi.data.materials.append(nb.finish(col, r, h, bump=2.0))

    def loop(hw_, z0, R_, y):
        ap = zs_ + math.sqrt(R_ ** 2 - cx ** 2)
        pts = [(-hw_, z0), (hw_, z0), (hw_, zs_)]
        th = [math.radians(t) for t in (22, 42, 60)]
        pts += [(R_ * math.cos(t) - cx, zs_ + R_ * math.sin(t)) for t in th] + [(0, ap)]
        pts += [(-(R_ * math.cos(t) - cx), zs_ + R_ * math.sin(t)) for t in reversed(th)] + [(-hw_, zs_)]
        return [(x, y, z_) for x, z_ in pts]
    L = [loop(hw, 0.03, R, back), loop(hw, 0.03, R, back - 0.055), loop(hw - 0.027, 0.057, R - 0.027, back - 0.055),
         loop(hw - 0.027, 0.057, R - 0.027, back - 0.037)]
    n = len(L[0])
    verts = [p for lp in L for p in lp]
    faces = [tuple(reversed(range(n))), tuple(range(3 * n, 4 * n))]
    for k in range(3):
        for i in range(n):
            a, b = k * n + i, k * n + (i + 1) % n
            faces.append((a, b, b + n, a + n))
    low = C.mesh_obj('lo-tablet', verts, faces)
    C.fix_normals(low)
    low = C.join([low, low_box((2 * hw, 0.08, 0.045), (0, 0, 0.0225), chamfer=0.003)], name)
    C.finish_prop(name, [hi], low, uv='smart', minor=hidden, cage=0.03, ray=0.07, ao=0.95, ao_dist=0.12, fix=False)


# ------------------------------------------------------------------ boulder
def boulder(name='boulder'):
    """Rock fall: angular blocks of cold dark stone come down in a heap, some split faces still
    pale, with broken pieces and grit spread round the foot."""
    rng = np.random.default_rng(5)
    FRESH = ((0.006, 0.0065, 0.0072), (0.014, 0.015, 0.0162), (0.03, 0.031, 0.033))
    spec = [(31, (0.36, 0.27, 0.3), (0.05, 0.09, 0.0), 0.3, 0), (33, (0.27, 0.23, 0.2), (-0.2, 0.06, 0.0), -0.5, 1), (34, (0.23, 0.19, 0.17), (0.2, -0.13, 0.0), 1.1, 0),
            (35, (0.21, 0.17, 0.14), (-0.04, -0.17, 0.0), 0.2, 1), (36, (0.22, 0.18, 0.16), (-0.02, 0.06, 0.26), 0.8, 0), (37, (0.16, 0.12, 0.1), (-0.27, -0.15, 0.0), 2.0, 0),
            (38, (0.14, 0.11, 0.09), (0.27, 0.11, 0.0), 0.6, 1)]
    for k in range(14):                                                                          # broken pieces
        a = 2 * math.pi * k / 14 + rng.uniform(-0.25, 0.25)
        s_ = rng.uniform(0.03, 0.07)
        rr = rng.uniform(0.75, 1.0)
        spec.append((50 + k, (s_ * 1.3, s_, s_ * 0.7), (0.33 * rr * math.cos(a), 0.28 * rr * math.sin(a), 0.0), rng.uniform(0, 3), int(rng.uniform() < 0.3)))
    his, lows = [[], []], []
    for i, (seed, size, loc, rot, fresh) in enumerate(spec):
        big = i < 7
        h = rock('hi-rock', seed, size, loc, sub=7 if big else 5, cuts=9 if big else 7, flat=0.14, rot=rot, depth=(0.3, 0.72))
        l = rock('lo-rock', seed, size, loc, sub=3 if big else 1, cuts=9 if big else 7, flat=0.14, rot=rot, depth=(0.3, 0.72))
        C.displace(h, 0.0025 if big else 0.001, 30, 4 + i)
        C.displace(h, 0.0008, 90, 6)
        his[fresh].append(h)
        lows.append(l)
    grit = C.lathe('hi-grit', [(0.0005, 0.035), (0.12, 0.032), (0.24, 0.016), (0.3, 0.006), (0.345, 0.0005)], 96,
                   rfun=lambda a, z, r: r * (1 + 0.08 * math.sin(3 * a + 2)) * 0.3 / math.hypot(0.3 * math.cos(a), 0.35 * math.sin(a)))
    C.subsurf(grit, 2)
    C.displace(grit, 0.005, 40, 2, axis=(0, 0, 1))
    C.displace(grit, 0.002, 140, 3, axis=(0, 0, 1))
    C.smooth(face_up(grit), 80)
    lgrit = C.lathe('lo-grit', [(0.0005, 0.035), (0.24, 0.016), (0.345, 0.0005)], 14,
                    rfun=lambda a, z, r: r * (1 + 0.08 * math.sin(3 * a + 2)) * 0.3 / math.hypot(0.3 * math.cos(a), 0.35 * math.sin(a)))
    face_up(lgrit)
    out = []
    for obs, pal, nm in ((his[0], SLATE, 'old'), (his[1], FRESH, 'fresh')):
        ob = C.join(obs, 'hi-' + nm)
        C.smooth(ob, 50)
        ob.data.materials.append(stone_mat(name + '-' + nm, pal, bump=3.0, seed=3.0 + len(out), moss=0.4 if nm == 'old' else 0.0, dirt=0.08, cracks=1.0,
                                           lichen=0.5 if nm == 'old' else 0.0, strata=0.7))
        out.append(ob)
    nb = C.NB(name + '-grit')
    co = nb.co(1)
    g1 = nb.noise(co, 60, 5, 0.7)
    gcol = nb.ramp(g1, [(0.3, (0.0012, 0.0012, 0.0013)), (0.55, (0.0032, 0.0031, 0.0032)), (0.8, (0.008, 0.0078, 0.0078))])       # dark earth, so the pile stands off the floor
    chipm = nb.mr(nb.voronoi(co, 90, 'F1'), 0.0, 0.25, 1, 0)
    grit.data.materials.append(nb.finish(nb.mix(nb.math('MULTIPLY', chipm, 0.45), gcol, (0.02, 0.0205, 0.022)), 0.97,
                                         nb.math('ADD', nb.math('MULTIPLY', g1, 0.002), nb.math('MULTIPLY', chipm, 0.003)), bump=2.5))
    low = C.join(lows + [lgrit], name)
    C.finish_prop(name, out + [grit], low, uv='smart', cage=0.02, ray=0.05, ao=0.95, ao_dist=0.3, sharp=45, fix=False)


# ------------------------------------------------------------------ tomb
def tomb(name='tomb'):
    """Stone bone chest on a plinth, rosettes and a blind doorway carved on the front; the slab
    that covered it has been dragged askew and what is inside shows."""
    L, D, z0, z1 = 0.72, 0.38, 0.1, 0.4
    hi = [block((0.78, 0.44, z0), (0, 0, z0 / 2), 20, bev=0.008)]
    chest = block((L, D, z1 - z0), (0, 0, (z0 + z1) / 2), 22)
    chip(chest, [((0.36, 0.19, 0.4), 0.06, 0.02), ((-0.36, 0.19, 0.2), 0.05, 0.016)], 4)
    hi.append(chest)
    X, Z = gridxz(-L / 2 + 0.006, z0 + 0.006, L - 0.012, z1 - z0 - 0.012, 0.001)
    size = (L - 0.012, z1 - z0 - 0.012)
    d = np.minimum(L / 2 - 0.006 - np.abs(X), np.minimum(Z - z0 - 0.006, z1 - 0.006 - Z))
    H = 0.012 * C.sstep(0.028, 0.023, d) + 0.006 * C.sstep(0.028, 0.031, d) * C.sstep(0.04, 0.037, d)
    zc = (z0 + z1) / 2
    for cxr in (-0.215, 0.215):                                                     # six-petal rosettes in a ring
        sx, sz = X - cxr, Z - zc
        rr, an = np.hypot(sx, sz), np.arctan2(sz, sx)
        petal = np.abs(np.cos(3 * an)) ** 0.6
        H += 0.014 * C.sstep(0.085 * (0.45 + 0.55 * petal), 0.068 * (0.45 + 0.55 * petal), rr) * C.sstep(0.012, 0.02, rr)
        H += 0.012 * np.sqrt(np.clip(1 - (rr / 0.017) ** 2, 0, 1))
        H += 0.007 * C.sstep(0.092, 0.096, rr) * C.sstep(0.107, 0.103, rr)
    dz = Z - (zc + 0.03)                                                            # blind doorway
    door = np.where(dz > 0, 0.065 - np.hypot(X, dz), 0.065 - np.abs(X))
    door = np.minimum(door, Z - (z0 + 0.04))
    H += 0.008 * C.sstep(-0.014, -0.01, door) * C.sstep(0.004, 0.0, door) - 0.012 * C.sstep(0.0, 0.004, door)
    H += 0.0012 * C.fbm(X.shape, size, beta=2.6, kmin=3, seed=14) - 0.0008 * np.clip(C.fbm(X.shape, size, beta=1.2, kmin=60, kmax=400, seed=15) - 1, 0, 3)
    hi.append(relief('hi-front', H + 0.007, X.min(), Z.min(), size[0], size[1], -D / 2))      # proud of the block, or the block's lumps poke through

    def askew(ob):
        ob.rotation_euler = (0, math.radians(2.5), math.radians(13.0))
        ob.location = (0.03, 0.085, z1 + 0.004)
        C.apply_tf(ob)
        return ob
    lid_h = C.join([dense(C.box('a', (0.78, 0.44, 0.04), (0, 0, 0.02)), 0.008, 0.006), dense(C.box('b', (0.7, 0.36, 0.035), (0, 0, 0.0575)), 0.008, 0.01)], 'hi-lid')
    weather(askew(lid_h), 25)
    chip(lid_h, [((-0.33, -0.1, z1 + 0.03), 0.09, 0.02), ((0.38, 0.3, z1 + 0.03), 0.07, 0.018)], 6)
    hi.append(lid_h)
    nb = C.NB(name + '-stone')
    col, r, h, _ = stone_s(nb, LIME, seed=11.0, moss=0.35, dirt=0.3, cracks=0.9, lichen=0.4)
    x, y, z = nb.xyz()
    up = nb.n('ShaderNodeSeparateXYZ', Vector=nb.n('ShaderNodeNewGeometry').outputs['Normal']).outputs['Z']
    gap = nb.math('MULTIPLY', nb.math('MULTIPLY', nb.mr(z, z1 - 0.02, z1 - 0.01, 0, 1), nb.mr(z, z1 + 0.012, z1 + 0.006, 0, 1)), nb.mr(up, 0.6, 0.8, 0, 1))
    col = nb.mix(gap, col, (0.0006, 0.0006, 0.0006))                    # the dark inside of the open chest
    m = nb.finish(col, r, h, bump=2.0)
    for o in hi:
        o.data.materials.append(m)
    # what shows in the gap at the front: a skull and long bones heaped to the brim
    bh, bl = [], []
    for res, tgt in ((48, bh), (8, bl)):
        sk = C.uvsphere('skull', 1.0, (0, 0, 0), segs=res, rings=max(5, res // 2))
        C.apply_tf(sk)
        skull_shape(sk)
        sk.scale = (0.85, 0.85, 0.85)
        sk.rotation_euler = (math.radians(10), math.radians(-18), math.radians(-70))
        sk.location = (-0.19, -0.115, z1 + 0.07)
        C.apply_tf(sk)
        tgt.append(sk)
    for (a, b, r_) in (((-0.02, -0.15, z1 + 0.012), (0.3, -0.125, z1 + 0.016), 0.013), ((0.02, -0.11, z1 + 0.014), (0.32, -0.16, z1 + 0.03), 0.011),
                       ((-0.33, -0.16, z1 + 0.012), (-0.08, -0.165, z1 + 0.014), 0.01)):
        a, b = np.array(a), np.array(b)
        prof = lambda u, r_=r_: r_ * (1 + 0.9 * max(0.0, abs(u - 0.5) * 2 - 0.72) / 0.28)
        bh.append(C.sweep('hi-bone', [tuple(a + (b - a) * u) for u in np.linspace(0, 1, 24)], prof, 14))
        bl.append(C.sweep('lo-bone', [tuple(a + (b - a) * u) for u in (0, 0.14, 0.86, 1)], prof, 5))
    bones = C.join(bh, 'hi-bones')
    C.displace(bones, 0.0006, 70, 3)
    C.smooth(bones, 80)
    nb2 = C.NB(name + '-bone')
    c2 = nb2.co(1)
    b1 = nb2.noise(c2, 18, 5, 0.6)
    bcol = nb2.ramp(b1, [(0.3, (0.016, 0.012, 0.007)), (0.55, (0.034, 0.027, 0.017)), (0.8, (0.058, 0.048, 0.033))])
    bcol = nb2.mix(nb2.mr(nb2.noise(c2, 6, 4, 0.6), 0.45, 0.65, 0, 0.85), bcol, (0.008, 0.005, 0.003))
    bones.data.materials.append(nb2.finish(bcol, nb2.mr(b1, 0.3, 0.7, 0.8, 0.95), nb2.math('MULTIPLY', nb2.noise(c2, 200, 4, 0.6), 0.0004), ao=0.7, ao_dist=0.02))
    lid_l = askew(C.join([low_box((0.78, 0.44, 0.04), (0, 0, 0.02)), low_box((0.7, 0.36, 0.035), (0, 0, 0.0575), chamfer=0.008)], 'lo-lid'))
    low = C.join([low_box((0.78, 0.44, z0), (0, 0, z0 / 2), chamfer=0.006), low_box((L, D, z1 - z0), (0, 0, (z0 + z1) / 2)), lid_l] + bl, name)
    C.finish_prop(name, hi + [bones], low, uv='smart', minor=hidden, cage=0.022, ray=0.05, ao=0.9, ao_dist=0.25, fix=False)


# ------------------------------------------------------------------ skeleton
def spline(pts, n):
    """Smooth curve through the points (Catmull-Rom), n samples evenly spaced along it."""
    P = np.array([pts[0]] + list(pts) + [pts[-1]], float)
    out = []
    for i in range(1, len(P) - 2):
        for t in np.linspace(0, 1, 24, endpoint=False):
            out.append(0.5 * ((2 * P[i]) + (-P[i - 1] + P[i + 1]) * t + (2 * P[i - 1] - 5 * P[i] + 4 * P[i + 1] - P[i + 2]) * t * t
                              + (-P[i - 1] + 3 * P[i] - 3 * P[i + 1] + P[i + 2]) * t ** 3))
    out.append(P[-2])
    out = np.array(out)
    d = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(out, axis=0), axis=1))])
    t = np.linspace(0, d[-1], n)
    return np.stack([np.interp(t, d, out[:, k]) for k in range(3)], 1)


def skull_shape(ob):
    """Turn a unit sphere into a skull (x = face, y = left, z = up); works at any resolution."""
    p = co_get(ob)
    p /= np.linalg.norm(p, axis=1)[:, None]
    x, y, z = p.T
    front, low = np.clip(x, 0, 1), np.clip(-z, 0, 1)
    q = p * np.array((0.094, 0.072, 0.068))
    q[:, 1] *= 1 - 0.2 * front ** 1.5                                   # the face is narrower than the brain case
    q[:, 2] += 0.008 * np.clip(-x, 0, 1) * np.clip(z, 0, 1)             # vault fuller at the back
    q[:, 2] -= 0.05 * front ** 1.3 * low ** 0.7                          # upper jaw hangs below it
    q[:, 0] -= 0.016 * front * low ** 2                                  # and tucks back to the teeth
    q[:, 2] = np.maximum(q[:, 2], -0.118 + 0.06 * np.clip(-x + 0.25, 0, 1))   # flat underneath, rising to the back

    def dent(c, rad, depth):
        c = np.array(c) / np.linalg.norm(c)
        w = np.clip(1 - np.linalg.norm(p - c, axis=1) / rad, 0, 1)
        return (1 - depth * w * w * (3 - 2 * w))[:, None]
    for s in (-1, 1):
        q *= dent((0.80, s * 0.40, 0.0), 0.34, 0.46)                    # eye sockets
        q *= dent((0.52, s * 0.78, -0.42), 0.33, 0.2)                   # hollow under the cheekbone
        q *= dent((0.3, s * 0.95, 0.05), 0.3, 0.07)                     # temples
        q *= dent((0.86, s * 0.3, 0.38), 0.26, -0.07)                   # brow ridges
    q *= dent((0.9, 0.0, -0.32), 0.2, 0.36)                            # nose opening
    co_set(ob, q)
    return ob


def skeleton(name='skeleton'):
    """Remains of someone who died curled on their side: the bones have settled where they lay.
    A curled body fits one grid cell at true scale, which a stretched-out skeleton cannot."""
    rng = np.random.default_rng(7)
    H, L = [], []

    def add(h, l):
        H.append(h)
        L.append(l)

    def bone(p0, p1, r, bow=0.0, ends=(1.0, 1.0), flat=1.0, knob=True, sides=6, joint=('knob', 'knob')):
        p0, p1 = np.array(p0, float), np.array(p1, float)
        side = np.cross(p1 - p0, (0, 0, 1))
        side /= np.linalg.norm(side) + 1e-9
        def rad(u):                                   # thin shaft, knuckles at the ends, the ends themselves rounded off
            k = r * (1 + 0.85 * ends[0] * math.exp(-(u / 0.1) ** 2) + 0.85 * ends[1] * math.exp(-((1 - u) / 0.1) ** 2))
            e = min(u, 1 - u) / 0.035
            return k * (math.sqrt(max(0.0, 1 - (1 - e) ** 2)) * 0.6 + 0.4 if e < 1 else 1.0)
        pts = lambda us: [tuple(p0 + (p1 - p0) * u + side * bow * math.sin(math.pi * u)) for u in us]
        h = [C.sweep('bone', pts(np.linspace(0, 1, 40)), lambda t: rad(t), 14, flat=flat)]
        if knob:
            ax = (p1 - p0) / np.linalg.norm(p1 - p0)
            lo_k = []
            for p, e, jt, sgn in ((p0, ends[0], joint[0], 1), (p1, ends[1], joint[1], -1)):
                kr = r * (1 + 0.85 * e)
                if jt == 'ball':          # hip or shoulder: a ball on a short neck, off to one side
                    spots = [(p + side * kr * 1.25 + ax * sgn * kr * 0.2, kr * 1.02)]
                elif jt == 'pair':        # knee or elbow: two knuckles side by side
                    spots = [(p + side * kr * 0.62 + ax * sgn * kr * 0.5, kr * 0.74), (p - side * kr * 0.62 + ax * sgn * kr * 0.5, kr * 0.74)]
                else:
                    spots = [(p + ax * sgn * kr * 0.55, kr * 0.8)]
                for c_, rr_ in spots:
                    k = C.uvsphere('knob', rr_, tuple(c_), (1, 1, flat), segs=14, rings=10)
                    C.apply_tf(k)
                    h.append(k)
                    if jt != 'knob':
                        lk = C.uvsphere('lo-knob', rr_, tuple(c_), (1, 1, flat), segs=6, rings=4)
                        C.apply_tf(lk)
                        lo_k.append(lk)
        us = (0.0, 0.035, 0.12, 0.35, 0.65, 0.88, 0.965, 1.0) if sides > 4 else (0.0, 0.1, 0.9, 1.0)
        lb = C.sweep('lo-bone', pts(us), lambda t: rad(us[min(int(round(t * (len(us) - 1))), len(us) - 1)]), sides, flat=flat)
        add(C.join(h, 'hi-bone'), C.join([lb] + lo_k, 'lo-bone') if knob and lo_k else lb)

    # --- spine, a beaded column curled round the chest
    S = spline([(-0.20, 0.10, 0.05), (-0.15, 0.19, 0.075), (-0.06, 0.27, 0.115), (0.07, 0.31, 0.125), (0.19, 0.29, 0.115),
                (0.28, 0.21, 0.07), (0.32, 0.11, 0.04)], 240)
    add(C.sweep('hi-spine', [tuple(p) for p in S], lambda u: 0.0095 + 0.009 * abs(math.sin(math.pi * 24 * u)) ** 0.5, 14),
        C.sweep('lo-spine', [tuple(p) for p in S[::20]] + [tuple(S[-1])], 0.0165, 6))
    mid = np.array((0.06, 0.02, 0.0))
    for k in range(23):                                              # the spines along the back
        i = int(240 * (k + 0.5) / 24)
        tan = S[min(i + 2, 239)] - S[max(i - 2, 0)]
        out = np.array((tan[1], -tan[0], 0.0))
        out /= np.linalg.norm(out)
        if out @ (mid - S[i]) > 0:
            out = -out
        ln_ = 0.02 + 0.014 * math.sin(math.pi * k / 23)
        q0, q1 = S[i] + out * 0.008, S[i] + out * (0.012 + ln_) + np.array((0, 0, -0.004)) + tan / np.linalg.norm(tan) * 0.008
        add(C.sweep('hi-proc', [tuple(q0), tuple((q0 + q1) / 2), tuple(q1)], lambda u: 0.0055 * (1 - 0.45 * u), 8, flat=0.55),
            C.sweep('lo-proc', [tuple(q0), tuple(q1)], lambda u: 0.006 * (1 - 0.45 * u), 3, flat=0.55))
    for k in range(10):                                              # ribs: hoops standing across the spine, open at the breastbone
        i = int(240 * (0.19 + 0.047 * k))
        tan = S[i + 2] - S[i - 2]
        chest = np.array((-tan[1], tan[0], 0.0))
        chest /= np.linalg.norm(chest)
        if chest @ (mid - S[i]) < 0:
            chest = -chest
        g = math.sin(math.pi * (k + 1.5) / 12)
        a, b = 0.062 + 0.034 * g, 0.075 + 0.045 * g
        sag = rng.uniform(0.82, 1.0)                                 # some have dropped
        cz = b * sag + 0.006
        c = S[i] + chest * a
        c[2] = cz
        lean = tan / np.linalg.norm(tan) * rng.uniform(-0.012, 0.012)
        span = (24, 336) if k < 7 else (75 + 12 * (k - 7), 285 - 12 * (k - 7))      # the last three float free
        def loop(n):
            return [tuple(c + chest * a * math.cos(math.radians(t)) + np.array((0, 0, b * sag)) * math.sin(math.radians(t))
                          + lean * math.cos(math.radians(t))) for t in np.linspace(span[0], span[1], n)]
        add(C.sweep('hi-rib', loop(48), 0.0055, 10, flat=1.35, caps=True), C.sweep('lo-rib', loop(9), 0.0062, 4, flat=1.35))
    i0, i1 = int(240 * 0.2), int(240 * 0.5)                           # breastbone lying where the chest fell in
    st = [(S[i][0] + 0.15 * (mid[0] - S[i][0]) / np.linalg.norm(mid[:2] - S[i][:2]) * 1.0, S[i][1] + 0.15 * (mid[1] - S[i][1]) / np.linalg.norm(mid[:2] - S[i][:2]), 0.012)
          for i in (i0, (i0 + i1) // 2, i1)]
    bone(st[0], st[2], 0.011, bow=0.01, ends=(0.5, 0.1), flat=0.45, knob=False)

    # --- skull on its side, jaw dropped away
    def skull(segs, rings, nm):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=1, segments=segs, ring_count=rings)
        ob = skull_shape(bpy.context.active_object)
        ob.name = nm
        return ob
    sk_h, sk_l = skull(96, 64, 'hi-skull'), skull(16, 11, 'lo-skull')
    teeth = []
    for t in np.linspace(-78, 78, 13):
        tx, ty = 0.05 + 0.03 * math.cos(math.radians(t)), 0.034 * math.sin(math.radians(t))
        tb = C.box('tooth', (0.0062, 0.0058, 0.011), (tx, ty, -0.119), (0, 0, math.radians(t)))
        C.bevel(tb, 0.0018, 2, 40)
        teeth.append(tb)
    sk_h = C.join([sk_h] + teeth, 'hi-skull')
    for ob in (sk_h, sk_l):
        ob.rotation_euler = (math.radians(82), 0, 0)
        C.apply_tf(ob)
        ob.rotation_euler = (0, 0, math.radians(-52))
        ob.location = (-0.275, 0.035, 0.074)
        C.apply_tf(ob)
    add(sk_h, sk_l)
    jaw = lambda n: [(-0.2 + 0.052 * math.cos(math.radians(t)) * 1.25, -0.115 + 0.047 * math.sin(math.radians(t)),
                      0.012 + (0.05 * max(0.0, (abs(t) - 95) / 45) ** 1.3)) for t in np.linspace(-140, 140, n)]
    jr = lambda u: 0.0075 + 0.004 * abs(2 * u - 1) ** 3
    add(C.sweep('hi-jaw', jaw(40), jr, 12, flat=1.7), C.sweep('lo-jaw', jaw(9), jr, 5, flat=1.7))

    # --- hips: two blades and the wedge between them
    for (px, py, pz, rx, rz), nm in (((0.335, 0.065, 0.03, 12, 20), 'a'), ((0.365, 0.02, 0.075, -28, 50), 'b')):
        for hi_, segs, rings in ((True, 32, 20), (False, 8, 6)):
            w = C.uvsphere('wing', 1.0, (0, 0, 0), segs=segs, rings=rings)
            p = co_get(w)
            p /= np.linalg.norm(p, axis=1)[:, None]
            q = p * np.array((0.078, 0.062, 0.016))
            q[:, 2] += 0.02 * (p[:, 0] ** 2 - 0.4)                       # dished like a blade
            q *= (1 - 0.55 * np.clip(1 - np.hypot(p[:, 0] + 0.45, p[:, 1]) / 0.5, 0, 1))[:, None]   # hip socket side pinched
            co_set(w, q)
            w.rotation_euler = (math.radians(rx), 0, math.radians(rz))
            w.location = (px, py, pz)
            C.apply_tf(w)
            (H if hi_ else L).append(w)
    bone((0.31, 0.115, 0.035), (0.365, 0.075, 0.03), 0.02, ends=(0.4, -0.3), flat=0.6, knob=False)       # sacrum
    for (px, py, pz, rz) in ((0.375, 0.0, 0.022, 35), (0.4, -0.03, 0.06, 70)):                          # the rings below the blades
        for hi_ in (True, False):
            t_ = C.torus('ring', 0.029, 0.0085 if hi_ else 0.0095, (px, py, pz), (math.radians(14), math.radians(10), math.radians(rz)),
                         major=32 if hi_ else 8, minor=10 if hi_ else 4)
            t_.scale = (1.25, 0.9, 1.0)
            C.apply_tf(t_)
            (H if hi_ else L).append(t_)

    # --- legs drawn up, arms folded in
    bone((0.33, 0.0, 0.03), (-0.04, -0.215, 0.022), 0.0125, bow=0.012, sides=8, joint=('ball', 'pair'))                # thighs
    bone((0.35, -0.035, 0.085), (-0.01, -0.27, 0.05), 0.0125, bow=-0.01, sides=8, joint=('ball', 'pair'))
    bone((-0.045, -0.245, 0.02), (0.30, -0.335, 0.016), 0.0105, bow=0.006, sides=8, ends=(1.2, 0.6))            # shins
    bone((-0.02, -0.3, 0.045), (0.31, -0.37, 0.016), 0.0105, bow=-0.004, sides=8, ends=(1.2, 0.6))
    bone((-0.03, -0.262, 0.012), (0.29, -0.352, 0.01), 0.0052, ends=(0.6, 0.6))       # the thin bones beside them
    bone((0.0, -0.318, 0.014), (0.3, -0.39, 0.009), 0.0052, ends=(0.6, 0.6))
    bone((-0.125, 0.175, 0.2), (-0.06, -0.075, 0.03), 0.0095, bow=0.008, sides=8, joint=('ball', 'pair'))              # upper arm fallen across the ribs
    bone((-0.07, -0.085, 0.018), (-0.285, -0.16, 0.016), 0.0068, ends=(0.7, 0.5))     # forearm
    bone((-0.055, -0.1, 0.012), (-0.27, -0.185, 0.012), 0.006, ends=(0.5, 0.8))
    bone((-0.02, -0.125, 0.016), (0.215, -0.07, 0.016), 0.0095, bow=-0.01, sides=8, joint=('pair', 'ball'))            # the other arm, slipped out underneath
    bone((0.2, -0.105, 0.012), (0.03, -0.185, 0.013), 0.0066, ends=(0.7, 0.5))
    bone((0.215, -0.125, 0.011), (0.05, -0.2, 0.011), 0.006, ends=(0.5, 0.8))
    bone((-0.17, 0.2, 0.012), (-0.055, 0.115, 0.014), 0.0058, bow=0.014, ends=(0.6, 0.6))   # collar bone
    for cx_, cy_, ang, spread, ln in ((-0.3, -0.17, 195, 60, 0.07), (0.04, -0.2, 200, 70, 0.065), (0.315, -0.345, 20, 55, 0.1),
                                      (0.325, -0.385, 5, 50, 0.1)):                  # hands and feet: fans of small bones
        for k in range(5):
            a = math.radians(ang + spread * (k / 4 - 0.5) + rng.uniform(-8, 8))
            l0, l1 = rng.uniform(0.008, 0.02), ln * rng.uniform(0.7, 1.05)
            bone((cx_ + l0 * math.cos(a), cy_ + l0 * math.sin(a), 0.008), (cx_ + l1 * math.cos(a), cy_ + l1 * math.sin(a), 0.007),
                 0.0042, ends=(0.5, 0.4), knob=False, sides=4)
    for hi_, segs, rings in ((True, 32, 16), (False, 8, 5)):                         # shoulder blade
        w = C.uvsphere('blade', 1.0, (0, 0, 0), (0.055, 0.075, 0.007), segs=segs, rings=rings)
        w.rotation_euler = (math.radians(8), math.radians(-6), math.radians(35))
        w.location = (-0.115, 0.275, 0.012)
        C.apply_tf(w)
        (H if hi_ else L).append(w)

    hi, low = C.join(H, 'hi-bones'), C.join(L, name)
    C.mod(hi, 'SUBSURF', levels=1)
    C.displace(hi, 0.0007, 60, 3)
    C.smooth(hi, 80)
    # fit the placement box exactly so the game's stretch leaves it alone
    p = co_get(hi)
    mn, mx = p.min(0), p.max(0)
    for ob in (hi, low):
        q = co_get(ob)
        q = (q - (mn + mx) / 2 * np.array((1, 1, 0)) - np.array((0, 0, mn[2]))) * (np.array((0.76, 0.74, 0.25)) / (mx - mn))
        co_set(ob, q)
    edge = lambda a, z, r: r / 0.34 * (0.3 + 0.03 * math.sin(3 * a + 1.0) + 0.018 * math.sin(7 * a) + 0.008 * math.sin(19 * a))
    rag = C.lathe('hi-rag', [(0.0005, 0.004), (0.1, 0.005), (0.2, 0.004), (0.3, 0.003), (0.34, 0.0006)], 96, rfun=edge)      # what is left of a shroud
    C.subsurf(rag, 2)
    C.displace(rag, 0.002, 30, 4, axis=(0, 0, 1))
    C.smooth(face_up(rag), 80)
    lrag = face_up(C.lathe('lo-rag', [(0.0005, 0.004), (0.34, 0.001)], 20, rfun=edge))
    low = C.join([low, lrag], name)
    nr = C.NB(name + '-rag')
    cr = nr.co(1)
    m1 = nr.noise(cr, 14, 5, 0.65)
    weave = nr.math('MULTIPLY', nr.wave(cr, 260, 1.5, 'X'), nr.wave(cr, 260, 1.5, 'Y'))
    rcol = nr.ramp(m1, [(0.3, (0.0022, 0.0019, 0.0016)), (0.55, (0.0055, 0.0046, 0.0036)), (0.8, (0.011, 0.009, 0.0065))])
    rag.data.materials.append(nr.finish(rcol, 0.96, nr.math('ADD', nr.math('MULTIPLY', weave, 0.0006), nr.math('MULTIPLY', m1, 0.002)), bump=2.0))
    nb = C.NB(name + '-bone')
    co = nb.co(1)
    z = nb.xyz()[2]
    n1, n2 = nb.noise(co, 16, 5, 0.6), nb.noise(co, 110, 5, 0.65)
    col = nb.ramp(n1, [(0.3, (0.018, 0.014, 0.008)), (0.55, (0.036, 0.029, 0.018)), (0.8, (0.06, 0.05, 0.034))])
    pt = nb.n('ShaderNodeNewGeometry').outputs['Pointiness']
    col = nb.mix(nb.mr(pt, 0.5, 0.42, 0, 0.92), col, (0.004, 0.003, 0.002))                        # dirt in every hollow
    col = nb.mix(nb.mr(nb.noise(co, 6, 4, 0.6), 0.44, 0.66, 0, 0.9), col, (0.011, 0.007, 0.004))      # brown staining
    pore = nb.mr(nb.voronoi(co, 420, 'F1'), 0.0, 0.1, 1, 0)
    col = nb.mix(nb.math('MULTIPLY', pore, nb.mr(n1, 0.4, 0.7, 0, 0.8)), col, (0.006, 0.004, 0.003))
    col = nb.mix(nb.math('MULTIPLY', nb.mr(z, 0.0, 0.05, 1, 0), nb.mr(n2, 0.2, 0.7, 0.6, 1)), col, (0.004, 0.0035, 0.003))   # earth from the floor
    col = nb.mix(nb.math('MULTIPLY', nb.mr(pt, 0.53, 0.62, 0, 1), 0.3), col, (0.075, 0.066, 0.048))  # rubbed high spots
    crk = nb.mr(nb.voronoi(nb.co((1, 1, 1)), 70, 'DISTANCE_TO_EDGE'), 0.0, 0.01, 1, 0)
    crk = nb.math('MULTIPLY', crk, nb.mr(nb.noise(co, 9, 3, 0.5), 0.55, 0.65, 0, 0.8))
    col = nb.mix(crk, col, (0.004, 0.003, 0.002))
    h = nb.math('SUBTRACT', nb.math('MULTIPLY', n2, 0.0005), nb.math('MULTIPLY', nb.math('ADD', pore, crk), 0.0006))
    hi.data.materials.append(nb.finish(col, nb.mr(n2, 0.3, 0.7, 0.82, 0.97), h, bump=1.5))
    C.finish_prop(name, [hi, rag], low, uv='smart', cage=0.006, ray=0.016, ao=0.9, ao_dist=0.08, sharp=60, fix=False, lay=True)


# ------------------------------------------------------------------ fire pit
def bonfire(name='crypt-bonfire'):
    """Burnt-down fire: a ring of sooted stones, a bed of ash and charcoal, charred logs still
    propped together with embers glowing in their cracks."""
    rng = np.random.default_rng(12)
    his, lows, stones_h = [], [], []
    for k in range(9):
        a = 2 * math.pi * k / 9 + rng.uniform(-0.08, 0.08)
        size = (rng.uniform(0.09, 0.165), rng.uniform(0.07, 0.115), rng.uniform(0.05, 0.1))
        rr0 = 0.222 + rng.uniform(-0.012, 0.012)
        loc = (rr0 * math.cos(a), rr0 * math.sin(a), -0.004)
        rot = a + math.pi / 2 + rng.uniform(-0.6, 0.6)
        h = rock('hi-stone', 40 + k, size, loc, sub=6, cuts=13, flat=0.16, rot=rot, depth=(0.38, 0.8))
        C.displace(h, 0.002, 22, k)
        C.displace(h, 0.0012, 70, k + 3)
        C.smooth(h, 80)
        stones_h.append(h)
        l = rock('lo-stone', 40 + k, size, loc, sub=2, cuts=13, flat=0.16, rot=rot, depth=(0.38, 0.8))
        lows.append(l)
    stones = C.join(stones_h, 'hi-stones')
    prof = [(0.0005, 0.034), (0.05, 0.036), (0.11, 0.03), (0.16, 0.021), (0.2, 0.01), (0.232, 0.003), (0.265, 0.002), (0.29, 0.0003)]
    ash = C.lathe('hi-ash', prof, 96)
    C.subsurf(ash, 2)
    C.displace(ash, 0.006, 16, 2, axis=(0, 0, 1))
    C.displace(ash, 0.002, 60, 3, axis=(0, 0, 1))
    C.smooth(face_up(ash), 80)
    coal = []
    for k in range(34):
        a, rr = rng.uniform(0, 6.28), 0.19 * math.sqrt(rng.uniform(0, 1))
        s = rng.uniform(0.014, 0.034)
        coal.append(rock('coal', 80 + k, (s * 1.5, s, s * 0.8), (rr * math.cos(a), rr * math.sin(a), 0.022 - 0.06 * rr), sub=3, cuts=8,
                         flat=0.1, rot=rng.uniform(0, 3)))
    coal = C.join(coal, 'hi-coal')
    C.smooth(coal, 40)
    logs_h, tops = [], []
    for k in range(6):
        a = 2 * math.pi * k / 6 + rng.uniform(-0.25, 0.25)
        r0, ln = rng.uniform(0.125, 0.16), rng.uniform(0.2, 0.3)
        foot = np.array((r0 * math.cos(a), r0 * math.sin(a), 0.03))
        tip = np.array((-0.035 * math.cos(a) + rng.uniform(-0.02, 0.02), -0.035 * math.sin(a) + rng.uniform(-0.02, 0.02), 0.0))
        d = tip - foot
        tip[2] = 0.03 + math.sqrt(max(ln ** 2 - d[0] ** 2 - d[1] ** 2, 0.01))
        if k in (1, 2, 4, 5):                               # two have burnt through and dropped across the bed
            b_ = a + rng.uniform(0.9, 1.4)
            foot = np.array((0.16 * math.cos(a), 0.16 * math.sin(a), 0.045))
            tip = np.array((0.15 * math.cos(a + 2.2 + 0.3 * k), 0.15 * math.sin(a + 2.2 + 0.3 * k), 0.05 + 0.012 * k))
        r_ = rng.uniform(0.026, 0.034)
        rad = lambda u, r_=r_: r_ * (1 - 0.3 * u) * (1 - 0.35 * max(0.0, u - 0.86) / 0.14)     # burnt to a point at the top
        pts = lambda n, foot=foot, tip=tip: [tuple(foot + (tip - foot) * u + np.array((0, 0, 0.006 * math.sin(math.pi * u)))) for u in np.linspace(0, 1, n)]
        h = C.sweep('hi-log', pts(40), rad, 24)
        logs_h.append(h)
        lows.append(C.sweep('lo-log', pts(4), rad, 7))
    logs = C.join(logs_h, 'hi-logs')
    C.subsurf(logs, 1)
    C.displace(logs, 0.004, 26, 5)
    C.smooth(logs, 80)
    his = [stones, ash, coal, logs]
    # materials
    nb = C.NB(name + '-stone')
    col, r, h, _ = stone_s(nb, ((0.0024, 0.0024, 0.0024), (0.006, 0.0058, 0.0056), (0.013, 0.0125, 0.012)), seed=6.0, moss=0.0, dirt=0.03, cracks=0.8)
    x, y, z = nb.xyz()
    rr = nb.math('SQRT', nb.math('ADD', nb.math('POWER', x, 2), nb.math('POWER', y, 2)))
    soot = nb.math('MULTIPLY', nb.mr(rr, 0.25, 0.19, 0, 1, 'SMOOTHSTEP'), nb.mr(nb.noise(nb.co(1), 14, 4, 0.6), 0.25, 0.7, 0.55, 1))
    col = nb.mix(soot, col, (0.0025, 0.0022, 0.002))
    nrm = nb.n('ShaderNodeSeparateXYZ', Vector=nb.n('ShaderNodeNewGeometry').outputs['Normal']).outputs
    inward = nb.math('DIVIDE', nb.math('MULTIPLY', nb.math('ADD', nb.math('MULTIPLY', nrm[0], x), nb.math('MULTIPLY', nrm[1], y)), -1.0), nb.math('MAXIMUM', rr, 0.01))
    lit = nb.math('MULTIPLY', nb.math('MULTIPLY', nb.mr(rr, 0.26, 0.17, 0, 1, 'SMOOTHSTEP'), nb.mr(z, 0.0, 0.07, 0.3, 1)), nb.mr(inward, 0.15, 0.7, 0, 1))   # ember light, only on faces turned to the fire
    col = nb.mix(nb.math('MULTIPLY', lit, 0.4), col, (0.05, 0.012, 0.003))
    stones.data.materials.append(nb.finish(col, r, h, bump=2.5, glow=nb.scale((0.5, 0.11, 0.02), nb.math('MULTIPLY', lit, 0.35))))

    def char(nm, ember, ashy):
        nb = C.NB(nm)
        co = nb.co(1)
        z = nb.xyz()[2]
        cw = nb.vadd(co, nb.scale(nb.noise(co, 22, 4, 0.6, col=True), 0.035))
        ce = nb.voronoi(nb.vadd(cw, nb.scale(nb.noise(co, 5, 2, 0.5, col=True), 0.06)), 46, 'DISTANCE_TO_EDGE', rand=1.0)                               # the checked surface of charred wood
        crack = nb.mr(ce, 0.0, 0.07, 1, 0)
        n1 = nb.noise(co, 22, 4, 0.6)
        col = nb.mix(nb.mr(n1, 0.3, 0.75, 0, 1), (0.0018, 0.0016, 0.0015), (0.006, 0.0055, 0.005))
        pt = nb.n('ShaderNodeNewGeometry').outputs['Pointiness']
        grey = nb.math('MULTIPLY', nb.math('MAXIMUM', nb.mr(ce, 0.16, 0.4, 0, 1), nb.mr(pt, 0.52, 0.6, 0, 1)), nb.mr(n1, 0.45, 0.75, 0, ashy * 0.5))
        col = nb.mix(grey, col, (0.011, 0.0105, 0.01))                             # ash on the raised scales
        hot = nb.math('MULTIPLY', nb.mr(z, 0.2, 0.03, 0, 1, 'SMOOTHSTEP'), nb.mr(nb.noise(co, 14, 4, 0.6), 0.5, 0.64, 0, 1))
        hot = nb.math('MULTIPLY', nb.math('MULTIPLY', hot, nb.mr(ce, 0.0, 0.12, 1, 0)), ember)
        col = nb.mix(hot, col, (0.25, 0.03, 0.004))
        glow = nb.scale(nb.mix(nb.mr(ce, 0.0, 0.05, 1, 0), (0.9, 0.12, 0.01), (1.0, 0.45, 0.08)), hot)
        hgt = nb.math('SUBTRACT', nb.math('MULTIPLY', n1, 0.001), nb.math('MULTIPLY', crack, 0.004))
        return nb.finish(col, nb.mr(n1, 0.3, 0.7, 0.75, 0.95), hgt, bump=2.0, glow=glow)
    logs.data.materials.append(char(name + '-char', 0.22, 0.8))
    coal.data.materials.append(char(name + '-coal', 1.0, 0.5))
    nb = C.NB(name + '-ash')
    co = nb.co(1)
    x, y, z = nb.xyz()
    rr = nb.math('SQRT', nb.math('ADD', nb.math('POWER', x, 2), nb.math('POWER', y, 2)))
    n1, n2 = nb.noise(co, 18, 5, 0.6), nb.noise(co, 120, 4, 0.65)
    col = nb.ramp(n1, [(0.3, (0.018, 0.017, 0.016)), (0.55, (0.042, 0.04, 0.037)), (0.8, (0.075, 0.072, 0.067))])
    col = nb.mix(nb.mr(nb.voronoi(co, 130, 'F1'), 0.0, 0.16, 0.8, 0), col, (0.002, 0.002, 0.002))            # charcoal crumbs
    col = nb.mix(nb.mr(rr, 0.17, 0.235, 0, 0.92), col, (0.0018, 0.0016, 0.0015))                              # soot scorched into the floor
    hot = nb.math('MULTIPLY', nb.mr(rr, 0.17, 0.03, 0, 1, 'SMOOTHSTEP'), nb.mr(nb.voronoi(nb.vadd(co, nb.scale(nb.noise(co, 20, 3, 0.5, col=True), 0.04)), 60, 'DISTANCE_TO_EDGE'), 0.0, 0.07, 1, 0))
    col = nb.mix(hot, col, (0.2, 0.025, 0.004))
    glow = nb.scale(nb.mix(n2, (0.8, 0.1, 0.01), (1.0, 0.4, 0.06)), hot)
    ash.data.materials.append(nb.finish(col, 0.97, nb.math('MULTIPLY', n2, 0.0012), bump=2.0, glow=glow))
    for l in lows:
        C.fix_normals(l)
    lows.append(face_up(C.lathe('lo-ash', [(0.0005, 0.036), (0.11, 0.032), (0.2, 0.012), (0.24, 0.003), (0.29, 0.0003)], 12)))
    low = C.join(lows, name)
    C.finish_prop(name, his, low, uv='smart', cage=0.012, ray=0.03, ao=0.9, ao_dist=0.15, sharp=60, fix=False)


BUILD = {'under-altar': altar, 'under-pillar': pillar, 'under-ornament': ornament, 'boulder': boulder, 'tomb': tomb,
         'skeleton': skeleton, 'crypt-bonfire': bonfire}

if __name__ == '__main__':
    for nm in C.arg():
        C.reset()
        BUILD[nm]()
