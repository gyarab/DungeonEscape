"""Barrels and torch. Usage: blender -b --python props_a.py -- crypt-barrel|crypt-torch ..."""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import bpy
import ctlib as C


# ------------------------------------------------------------------ barrel
def barrel(name, H=0.82, r_end=0.238, r_mid=0.287, n=20, seed=3, hoops=(0.075, 0.25, 0.75, 0.925),
           wood=((0.007, 0.006, 0.005), (0.02, 0.017, 0.014), (0.042, 0.037, 0.031)), rust=0.45, withy=0, grey=0.4):
    """Coopered barrel standing on end. withy=n binds it with bands of n split-wood hoops (the
    medieval way) instead of riveted iron ones."""
    rng = np.random.default_rng(seed)
    thick, zl = 0.028, H - 0.05
    hoop_t, hoop_g = (0.0085, 0.001) if withy else (0.006, 0.0025)
    pitch = 0.0155
    hoop_w = (lambda f: withy * pitch) if withy else (lambda f: 0.048 if f < 0.2 or f > 0.8 else 0.04)

    def R(z):
        t = 2 * z / H - 1
        return r_end + (r_mid - r_end) * (1 - t * t)

    # --- high: staves
    w = rng.uniform(0.75, 1.25, n)
    bounds = np.concatenate([[0], np.cumsum(w)]) / w.sum() * 2 * math.pi
    staves = []
    for i in range(n):
        gap = 0.0013 / r_end
        a0, a1 = bounds[i] + gap, bounds[i + 1] - gap
        dr, zb, zt = rng.uniform(-0.0024, 0.0024), rng.uniform(0, 0.003), H - rng.uniform(0, 0.007)
        verts, faces, K = [], [], 5
        zs = np.linspace(zb, zt, 34)
        for z in zs:
            ro = R(z) + dr
            for k in range(K):
                a = a0 + (a1 - a0) * k / (K - 1)
                verts.append((ro * math.cos(a), ro * math.sin(a), z))
            for a in (a1, a0):
                verts.append(((ro - thick) * math.cos(a), (ro - thick) * math.sin(a), z))
        m = K + 2
        for j in range(len(zs) - 1):
            for k in range(m):
                a, b = j * m + k, j * m + (k + 1) % m
                faces.append((a, b, b + m, a + m))
        faces.append(tuple(reversed(range(m))))
        faces.append(tuple(range((len(zs) - 1) * m, len(zs) * m)))
        ob = C.mesh_obj(f'stave{i}', verts, faces)
        C.tag(ob, rng.random())
        staves.append(ob)
    st = C.join(staves, 'hi-staves')
    C.fix_normals(st)
    C.bevel(st, 0.0034, 3, 40)
    C.displace(st, 0.0012, 9, seed)
    C.smooth(st, 40)

    # --- high: lid planks (top), plain disc (bottom)
    Rl = R(zl) - thick + 0.003
    planks, x = [], -Rl
    while x < Rl - 0.02:
        x1 = min(Rl, x + rng.uniform(0.085, 0.14))
        if Rl - x1 < 0.04:
            x1 = Rl
        xa, xb = x + 0.0007, x1 - 0.0007
        t0, t1 = math.acos(max(-1, min(1, xb / Rl))), math.acos(max(-1, min(1, xa / Rl)))
        arc = [(Rl * math.cos(t), Rl * math.sin(t)) for t in np.linspace(t0, t1, 12)]
        pts = arc + [(px, -py) for px, py in reversed(arc)]
        dz, m = rng.uniform(-0.0015, 0.0015), len(arc) * 2
        verts = [(px, py, zl + dz) for px, py in pts] + [(px, py, zl - 0.02) for px, py in pts]
        faces = [tuple(range(m)), tuple(reversed(range(m, 2 * m)))]
        faces += [(k, k + m, (k + 1) % m + m, (k + 1) % m) for k in range(m)]
        ob = C.mesh_obj('plank', verts, faces)
        C.tag(ob, rng.random())
        planks.append(ob)
        x = x1
    lid = C.join(planks, 'hi-lid')
    C.fix_normals(lid)
    C.bevel(lid, 0.0014, 2, 40)
    C.smooth(lid, 40)
    bot = C.lathe('hi-bottom', [(0.001, 0.004), (R(0) - 0.01, 0.004)], 48)
    C.tag(bot, 0.4)

    # --- high: hoops with a riveted lap joint
    iron_parts = []
    for hi, f in enumerate(hoops):
        zc, wd, t, g = f * H, hoop_w(f), hoop_t, hoop_g
        z0, z1 = zc - wd / 2, zc + wd / 2
        ph = rng.uniform(0, 6.28)
        wob = lambda a, z, r, ph=ph: r * (1 + 0.003 * math.sin(2 * a + ph))
        if withy:   # a band of half-round split rods, each a little out of true
            for q in range(withy):
                zq, rr_, ph2 = zc + (q - (withy - 1) / 2) * pitch, rng.uniform(0.0068, 0.0082), rng.uniform(0, 6.28)
                arc = [(R(zq) + g + rr_ * math.sin(u) * 1.1, zq - rr_ * math.cos(u)) for u in np.linspace(0, math.pi, 8)]
                rod = C.lathe(f'rod{hi}_{q}', [(R(zq) + g - 0.002, zq - rr_)] + arc + [(R(zq) + g - 0.002, zq + rr_)], 96,
                              rfun=lambda a, z, r, ph2=ph2: r * (1 + 0.004 * math.sin(2 * a + ph2) + 0.0025 * math.sin(7 * a + 2 * ph2)))
                iron_parts.append(rod)
        else:
            prof = [(R(z0) + g, z0), (R(z0) + g + t, z0), (R(z1) + g + t, z1), (R(z1) + g, z1)]
            hp = C.lathe(f'hoop{hi}', prof, 128, rfun=wob)
            C.bevel(hp, 0.0012, 2, 40)
            iron_parts.append(hp)
        aj, span, tl = rng.uniform(0, 6.28), (0.05 if withy else 0.085) / R(zc), 0.0035
        verts, faces, K = [], [], 10
        for k in range(K + 1):
            a = aj + span * (k / K - 0.5)
            for rr, z in ((g + t - 0.001, z0 + 0.002), (g + t + tl, z0 + 0.002), (g + t + tl, z1 - 0.002), (g + t - 0.001, z1 - 0.002)):
                rad = R(z) + rr
                verts.append((rad * math.cos(a), rad * math.sin(a), z))
        for k in range(K):
            for q in range(4):
                a, b2 = k * 4 + q, k * 4 + (q + 1) % 4
                faces.append((a, b2, b2 + 4, a + 4))
        faces += [(3, 2, 1, 0), tuple(range(K * 4, K * 4 + 4))]
        lap = C.mesh_obj(f'lap{hi}', verts, faces)
        C.fix_normals(lap)
        C.bevel(lap, 0.001, 2, 40)
        iron_parts.append(lap)
        for sgn in (() if withy else (-1, 1)):
            ar = aj + sgn * 0.024 / R(zc)
            rr = R(zc) + g + t + tl
            rv = C.uvsphere(f'rivet{hi}', 0.0085, (rr * math.cos(ar), rr * math.sin(ar), zc), segs=16, rings=10)
            rv.rotation_euler = (0, 0, ar)
            rv.scale = (0.45, 1, 1)
            iron_parts.append(rv)
    fe = C.join(iron_parts, 'hi-iron')
    C.displace(fe, 0.0007, 26, seed + 1)
    C.smooth(fe, 40)
    ab = bounds[n // 3] * 0.5 + bounds[n // 3 + 1] * 0.5
    bung = C.lathe('hi-bung', [(0.0, -0.03), (0.019, -0.03), (0.02, 0.006), (0.018, 0.0095), (0.0, 0.0095)], 24)
    bung.rotation_euler = (0, math.radians(90), ab)
    bung.location = (R(H * 0.5) * math.cos(ab), R(H * 0.5) * math.sin(ab), H * 0.5)
    C.tag(bung, 0.9)

    # --- materials
    def stave_mat(nm, grain, lidm=False):
        nb = C.NB(nm)
        col, r, h = C.wood_s(nb, *wood, grain=grain, gscale=38, var=0.6, seed=seed)
        z = nb.xyz()[2]
        co = nb.co(1)
        n1 = nb.noise(co, 7, 5, 0.6)
        if not lidm:
            stain = 0.0
            for f in hoops:
                d = nb.math('ABSOLUTE', nb.math('SUBTRACT', z, f * H))
                stain = nb.math('ADD', stain, nb.mr(d, 0.02, 0.085, 1, 0))
            stain = nb.math('MULTIPLY', nb.math('MINIMUM', stain, 1.0), nb.mr(n1, 0.25, 0.7, 0.25, 1.0))
            col = nb.mix(nb.math('MULTIPLY', stain, 0.7 if withy else 0.75), col, (0.012, 0.007, 0.004))
            dirt = nb.math('MULTIPLY', nb.mr(z, 0.0, 0.24, 1, 0), nb.mr(n1, 0.2, 0.6, 0.5, 1))
            col = nb.mix(nb.math('MULTIPLY', dirt, 0.92), col, (0.006, 0.006, 0.005))
            r = nb.math('ADD', r, nb.math('MULTIPLY', dirt, 0.1))
        else:
            ring = nb.mr(nb.noise(co, 4, 3, 0.5), 0.4, 0.65, 0, 0.6)
            col = nb.mix(ring, col, (0.008, 0.006, 0.005))
        wear = nb.mr(nb.noise(co, 2.2, 4, 0.6), 0.5, 0.75, 0, grey)
        col = nb.mix(wear, col, (0.06, 0.056, 0.05))   # dry grey weathering
        return nb.finish(col, r, h, bump=3.0)

    st.data.materials.append(stave_mat(name + '-staves', (1, 1, 0.05)))
    lm = stave_mat(name + '-lid', (1, 0.05, 1), True)
    lid.data.materials.append(lm)
    bot.data.materials.append(lm)
    bung.data.materials.append(lm)
    if withy:   # split hazel: dark bark, paler where the bark has rubbed off
        nb = C.NB(name + '-withy')
        co = nb.co(1)
        col, r, h = C.wood_s(nb, (0.0025, 0.002, 0.0016), (0.006, 0.0045, 0.0032), (0.012, 0.009, 0.006), grain=(1, 1, 1),
                             gscale=120, var=0.7, seed=seed + 5)
        rub = nb.mr(nb.noise(co, 30, 4, 0.6), 0.58, 0.74, 0, 0.4)
        col = nb.mix(rub, col, (0.026, 0.02, 0.013))
        fe.data.materials.append(nb.finish(col, r, h, bump=2.0))
    else:
        nb = C.NB(name + '-iron')
        col, r, h = C.iron_s(nb, base=(0.011, 0.011, 0.012), rust=(0.032, 0.015, 0.007), rust_amt=rust, seed=seed)
        fe.data.materials.append(nb.finish(col, r, h, bump=1.5))

    # --- low: lathe with the hoops as real steps in the silhouette
    def Rl_(z):
        for f in hoops:
            if abs(z - f * H) <= hoop_w(f) / 2 + 1e-6:
                return R(z) + hoop_g + hoop_t
        return R(z) + 0.002
    zs = set(H * np.array([0, 0.17, 0.3, 0.42, 0.5, 0.58, 0.7, 0.83, 1.0]))
    for f in hoops:
        z0, z1 = f * H - hoop_w(f) / 2, f * H + hoop_w(f) / 2
        zs |= {z0 - 0.0015, z0, z1, z1 + 0.0015}
    prof = [(Rl_(z), z) for z in sorted(zs)]
    prof += [(R(H) - thick + 0.001, H), (R(H) - thick + 0.001, zl)]
    low = C.lathe(name, prof, 36, cap_top=True, cap_bot=True)
    C.finish_prop(name, [st, lid, bot, fe, bung], low, cage=0.012, ray=0.036, sharp=45)


# ------------------------------------------------------------------ hand torch
def torch(name='crypt-torch'):
    """A crude hand torch: crooked whittled branch, pitch-soaked rags bound round the top in crossing
    turns and tied with cord, flaring to a ragged burnt-out crown, one loose rag end hanging.
    No metal: it has to look right both hung on a wall and held in the hand."""
    rng = np.random.default_rng(5)
    saw = lambda a, z, pitch, turn=1: ((z / pitch + turn * a / (2 * math.pi)) % 1.0)
    rh = lambda z: 0.0125 + 0.0065 * min(1, z / 0.3) ** 1.2
    asym = lambda a, z: 1 + 0.1 * math.sin(a + 1.3) + 0.06 * math.sin(2 * a + 26 * z) + 0.035 * math.sin(3 * a - 40 * z)
    jag = lambda a: 0.5 * math.sin(3 * a + 0.4) + 0.3 * math.sin(5 * a + 2.0) + 0.2 * math.sin(8 * a + 4.0)
    ZH, ZT = 0.256, 0.392     # head from ZH to the rim at about ZT

    def shape(ob):
        """Crooked shaft below the head (head stays on the axis so the game's flame sits on it),
        ragged rim on the crown."""
        for v in ob.data.vertices:
            z = v.co.z
            if z < ZH:
                k = (ZH - z)
                v.co.x += 0.012 * math.sin(k * 10.5) * min(1, k / 0.05)
                v.co.y += 0.007 * math.sin(k * 7.5 + 1.0) * min(1, k / 0.05)
            elif z > 0.365:
                v.co.z += 0.011 * jag(math.atan2(v.co.y, v.co.x)) * min(1, (z - 0.365) / 0.02)
        ob.data.update()

    # high: whittled, crooked shaft with knots
    prof = [(0.006, 0.0), (0.0108, 0.0025), (0.0125, 0.008)] + [(rh(z), z) for z in np.linspace(0.02, 0.33, 22)]
    shaft = C.lathe('hi-shaft', prof, 9, jitter=0.08, seed=2, cap_bot=True, cap_top=True)
    C.fix_normals(shaft)
    C.bevel(shaft, 0.001, 2, 12)
    knots = [C.uvsphere('knot', 0.0075, (rh(z) * math.cos(a) * 0.8, rh(z) * math.sin(a) * 0.8, z), (1, 1, 1.6))
             for z, a in ((0.115, 0.7), (0.205, 3.4), (0.17, 5.2), (0.03, 2.0))]
    shaft = C.join([shaft] + knots, 'hi-shaft')
    C.tag(shaft, 0.5)
    C.smooth(shaft, 28)
    # high: leather thong wound round the grip
    zs = np.linspace(0.05, 0.132, 100)
    grip = C.lathe('hi-grip', [(rh(zs[0]) - 0.002, zs[0])] + [(rh(z) + 0.0012, z) for z in zs] + [(rh(zs[-1]) - 0.002, zs[-1])], 64,
                   rfun=lambda a, z, r: r + 0.0024 * saw(a, z, 0.0165))
    C.displace(grip, 0.0004, 160, 3)
    C.smooth(grip, 80)
    # head envelope: narrow at the binding, flaring upward, open crater on top
    env_z = [ZH, 0.268, 0.283, 0.3, 0.32, 0.345, 0.37, ZT]
    env_r = [0.019, 0.0245, 0.029, 0.0325, 0.0355, 0.038, 0.0395, 0.0385]
    env = lambda z: float(np.interp(z, env_z, env_r))
    def wraps(a, z):
        # rolled rag turns: rounded bulges between grooves, wandering so they are not even rings,
        # crossed by one steeper strap
        zz = z + 0.007 * math.sin(2 * a + 1.5) + 0.004 * math.sin(5 * a + 0.3)
        g1 = 1 - math.sin(math.pi * saw(a, zz, 0.031, -1)) ** 0.6
        g2 = 1 - math.sin(math.pi * saw(a + 1.0, z, 0.09, 1)) ** 0.5
        return 0.0052 * g1 + 0.003 * g2
    zs = list(np.linspace(ZH, ZT, 140))
    prof = [(env(z), z) for z in zs] + [(0.034, ZT + 0.001), (0.027, ZT - 0.006), (0.016, ZT - 0.013), (0.004, ZT - 0.016)]
    head = C.lathe('hi-head', prof, 112, cap_top=True,
                   rfun=lambda a, z, r: r * asym(a, z) - wraps(a, z) * min(1, (ZT + 0.002 - z) / 0.012) * (1 if r > 0.03 or z < ZT - 0.02 else 0))
    C.displace(head, 0.0034, 65, 6)
    C.displace(head, 0.0011, 230, 7)
    C.smooth(head, 80)

    def ribbon(nm, n, thick):
        pts = [(0.031, 0.292), (0.0355, 0.274), (0.035, 0.254), (0.0315, 0.236), (0.029, 0.218), (0.031, 0.2)]
        t = np.linspace(0, 1, n)
        rr = np.interp(t, np.linspace(0, 1, len(pts)), [p[0] for p in pts])
        zz = np.interp(t, np.linspace(0, 1, len(pts)), [p[1] for p in pts])
        a0, verts, faces = 2.3, [], []
        cols = 5 if thick else 2
        for k in range(n):
            w = (0.024 - 0.011 * t[k]) / rr[k] / 2
            wig = 0.12 * math.sin(t[k] * 9) * t[k]
            for q in range(cols):
                a = a0 + wig + w * (2 * q / (cols - 1) - 1)
                r2 = rr[k] + (0.0015 * math.sin(q * 2.1 + k * 0.9) if thick else 0)
                verts.append((r2 * math.cos(a), r2 * math.sin(a), zz[k]))
        for k in range(n - 1):
            for q in range(cols - 1):
                i = k * cols + q
                faces.append((i, i + 1, i + cols + 1, i + cols))
        ob = C.mesh_obj(nm, verts, faces)
        if thick:
            C.mod(ob, 'SOLIDIFY', thickness=0.0016, offset=0)
            C.smooth(ob, 80)
        return ob
    rag = ribbon('hi-rag', 40, True)
    C.tag(rag, 0.3)
    # binding: a flat leather strap, two turns (round cord glints like brass under the game light)
    zs = np.linspace(0.2595, 0.2765, 30)
    cord = C.lathe('hi-strap', [(env(zs[0]) - 0.002, zs[0])] + [(env(z) + 0.0016, z) for z in zs] + [(env(zs[-1]) - 0.002, zs[-1])], 96,
                   rfun=lambda a, z, r: r * asym(a, z) + 0.0012 * saw(a, z, 0.0085))
    C.displace(cord, 0.0004, 160, 8)
    C.smooth(cord, 80)
    drips = []
    for k in range(6):
        a, ln = rng.uniform(0, 6.28), rng.uniform(1.8, 5.0)
        z = 0.258 - 0.0035 * ln
        dp = C.uvsphere('drip', 0.0036, ((rh(z) + 0.0008) * math.cos(a), (rh(z) + 0.0008) * math.sin(a), z), segs=16, rings=10)
        dp.scale = (1, 1, ln)
        drips.append(dp)
    drips = C.join(drips, 'hi-drips')
    C.smooth(drips, 80)
    his = [shaft, grip, head, rag, cord, drips]
    for h in his:
        C.apply_tf(h)
        shape(h)

    # materials
    nb = C.NB('torch-wood')
    col, r, h = C.wood_s(nb, (0.012, 0.009, 0.006), (0.034, 0.027, 0.019), (0.068, 0.056, 0.042), grain=(1, 1, 0.05),
                         gscale=110, rough=(0.88, 1.0))
    z = nb.xyz()[2]
    co = nb.co(1)
    worn = nb.mr(nb.noise(co, 22, 4, 0.6), 0.5, 0.7, 0, 0.55)
    col = nb.mix(worn, col, (0.09, 0.078, 0.062))
    soot = nb.math('MULTIPLY', nb.mr(z, 0.17, 0.26, 0, 1), nb.mr(nb.noise(co, 60, 4, 0.6), 0.3, 0.7, 0.6, 1))
    col = nb.mix(nb.math('MULTIPLY', soot, 0.95), col, (0.003, 0.0028, 0.0026))
    hand = nb.math('MULTIPLY', nb.mr(nb.noise(co, 35, 4, 0.6), 0.35, 0.7, 0, 0.6), nb.mr(z, 0.0, 0.16, 1, 0.3))
    col = nb.mix(hand, col, (0.012, 0.009, 0.007))
    shaft.data.materials.append(nb.finish(col, r, h, bump=3.0))

    nb = C.NB('torch-leather')
    co = nb.co(1)
    cr = nb.voronoi(co, 520, 'DISTANCE_TO_EDGE')
    tone = nb.noise(co, 70, 5, 0.6)
    col = nb.ramp(tone, [(0.3, (0.004, 0.0028, 0.002)), (0.55, (0.01, 0.006, 0.004)), (0.8, (0.02, 0.013, 0.008))])
    col = nb.scale(col, nb.mr(cr, 0.0, 0.25, 0.55, 1.0))
    r = nb.mr(tone, 0.3, 0.8, 0.82, 0.98)
    h = nb.math('ADD', nb.math('MULTIPLY', nb.mr(cr, 0, 0.3, 0, 1), 0.0005), nb.math('MULTIPLY', nb.noise(co, 300, 4, 0.6), 0.0004))
    grip.data.materials.append(nb.finish(col, r, h, bump=1.5))

    nb = C.NB('torch-rag')
    co = nb.co(1)
    z = nb.xyz()[2]
    wa = nb.wave(nb.co(1, rot=(0.25, 0.1, 0)), 1500, 1.2, 'Z')
    wb = nb.wave(nb.co(1, rot=(0, 0.2, 0.5)), 1500, 1.2, 'X')
    weave = nb.math('MULTIPLY', wa, wb)
    n1 = nb.noise(co, 45, 5, 0.6)
    cloth = nb.ramp(nb.noise(co, 120, 5, 0.6), [(0.25, (0.005, 0.004, 0.003)), (0.6, (0.01, 0.008, 0.005)), (0.85, (0.017, 0.013, 0.009))])
    cloth = nb.scale(cloth, nb.mr(weave, 0, 1, 0.7, 1.1))
    # pitch runs down from the crown; everything above the first turns is burnt black
    tar = nb.math('MULTIPLY', nb.mr(nb.noise(nb.co((1, 1, 0.12)), 90, 4, 0.6, 0.6), 0.45, 0.58, 0, 1), nb.mr(z, 0.2, 0.3, 0.3, 1))
    burnt = nb.mr(nb.math('ADD', nb.mr(z, 0.28, 0.335, 0, 1), nb.math('MULTIPLY', nb.math('SUBTRACT', n1, 0.5), 0.6)), 0.25, 0.7, 0, 1)
    dark = nb.math('MAXIMUM', tar, burnt)
    col = nb.mix(dark, cloth, (0.0012, 0.0011, 0.001))
    ash = nb.math('MULTIPLY', nb.mr(nb.noise(co, 260, 4, 0.7), 0.66, 0.73, 0, 1), nb.mr(z, 0.36, 0.4, 0, 0.7))
    col = nb.mix(ash, col, (0.07, 0.067, 0.062))
    r = nb.mixf(tar, 1.0, 0.8)
    r = nb.math('ADD', r, nb.math('MULTIPLY', burnt, 0.3), clamp=True)
    h = nb.math('ADD', nb.math('MULTIPLY', weave, 0.0005), nb.math('MULTIPLY', nb.noise(co, 320, 4, 0.6), 0.0006))
    h = nb.math('MULTIPLY', h, nb.mr(tar, 0, 1, 1, 0.3))
    # embers: what glows when the torch burns and for a while after it is put out. Bright cracks
    # between char plates, patchy, stronger toward the crown and inside the burnt-out crater.
    x, y, _ = nb.xyz()
    rad = nb.math('SQRT', nb.math('ADD', nb.math('MULTIPLY', x, x), nb.math('MULTIPLY', y, y)))
    plates = nb.voronoi(co, 190, 'DISTANCE_TO_EDGE')
    crack = nb.mr(plates, 0.0, 0.1, 1, 0)
    patch = nb.mr(nb.noise(co, 42, 4, 0.6), 0.4, 0.62, 0, 1)
    up = nb.mr(nb.math('ADD', z, nb.math('MULTIPLY', nb.math('SUBTRACT', n1, 0.5), 0.05)), 0.282, 0.365, 0, 1)
    crater = nb.math('MULTIPLY', nb.mr(rad, 0.036, 0.022, 0, 1), nb.mr(z, 0.368, 0.378, 0, 1))
    heat = nb.math('MULTIPLY', nb.math('ADD', nb.math('MULTIPLY', crack, 0.85), nb.math('MULTIPLY', patch, 0.22)),
                   nb.math('MULTIPLY', patch, up))
    heat = nb.math('MAXIMUM', heat, nb.math('MULTIPLY', crater, nb.mr(nb.noise(co, 150, 4, 0.7), 0.3, 0.75, 0.25, 1.0)))
    glow = nb.ramp(heat, [(0.0, (0, 0, 0)), (0.12, (0.05, 0.002, 0.0)), (0.4, (0.45, 0.03, 0.002)),
                          (0.72, (1.0, 0.2, 0.012)), (1.0, (1.0, 0.6, 0.14))])
    ragm = nb.finish(col, r, h, bump=1.5, glow=glow)
    head.data.materials.append(ragm)
    rag.data.materials.append(ragm)

    cord.data.materials.append(grip.data.materials[0])

    nb = C.NB('torch-pitch')
    drips.data.materials.append(nb.finish((0.0015, 0.0014, 0.0013), nb.mr(nb.noise(nb.co(1), 200, 3, 0.5), 0.3, 0.7, 0.6, 0.8),
                                          nb.math('MULTIPLY', nb.noise(nb.co(1), 400, 3, 0.5), 0.0002)))

    # low: one lathe following the same lopsided envelope and crater, plus the rag end as a two-sided strip
    prof = [(0.0068, 0.0), (0.012, 0.004), (rh(0.047) + 0.0012, 0.047), (rh(0.05) + 0.0042, 0.05), (rh(0.09) + 0.0042, 0.09),
            (rh(0.132) + 0.0042, 0.132), (rh(0.135) + 0.0012, 0.135), (rh(0.175) + 0.0016, 0.175), (rh(0.215) + 0.0016, 0.215),
            (rh(0.25) + 0.0016, 0.25)]
    prof += [(env(z) + 0.0018, z) for z in np.linspace(ZH + 0.002, ZT, 23)]
    prof += [(0.0345, ZT + 0.002), (0.027, ZT - 0.005), (0.015, ZT - 0.012)]
    low = C.lathe(name, prof, 18, cap_top=True, cap_bot=True,
                  rfun=lambda a, z, r: (r * asym(a, z) - 0.8 * wraps(a, z) * (1 if r > 0.03 or z < ZT - 0.02 else 0)) if z > ZH else r)
    C.fix_normals(low)
    low = C.join([low, ribbon('lo-rag', 6, False)], name)
    shape(low)
    C.finish_prop(name, his, low, cage=0.006, ray=0.02, ao_dist=0.09, sharp=50, fix=False)


def real_barrel():
    # the castle's storage cask: taller, darker oak, bound with bands of split-wood hoops
    barrel('real-barrel', H=0.86, r_end=0.236, r_mid=0.294, n=24, seed=11, hoops=(0.085, 0.3, 0.7, 0.915),
           wood=((0.004, 0.003, 0.0022), (0.012, 0.0085, 0.0058), (0.025, 0.019, 0.013)), withy=4, grey=0.2)


BUILD = {'real-barrel': real_barrel, 'crypt-barrel': lambda: barrel('crypt-barrel'), 'crypt-torch': torch}

if __name__ == '__main__':
    for nm in C.arg():
        C.reset()
        BUILD[nm]()
