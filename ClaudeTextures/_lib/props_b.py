"""Turned and blown pieces: bottle, candle, vase, potion flasks.
Usage: blender -b --python props_b.py -- castle-bottle|castle-candle|crypt-vase|potion-speed|potion-invisible"""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import bpy
import ctlib as C


def turned(name, prof, segs=48, levels=2, **kw):
    """Smooth high-poly lathe: coarse profile, subdivided."""
    ob = C.lathe(name, prof, segs, **kw)
    C.subsurf(ob, levels)
    C.smooth(ob, 60)
    return ob


def resample(prof, n):
    """Profile points evenly spaced along its length (for the game mesh)."""
    p = np.array(prof)
    d = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(p, axis=0).T))])
    t = np.linspace(0, d[-1], n)
    return list(zip(np.interp(t, d, p[:, 0]), np.interp(t, d, p[:, 1])))


def glass(nb, tint, dust=0.5, fill=None, liquid=None, bright=None, glow=0.0):
    """Dark hand-blown glass, opaque in the game: glossy where clean, matt where dust has settled.
    fill: height of the liquid surface; liquid/bright: its two colours. Returns the material."""
    co = nb.co(1)
    x, y, z = nb.xyz()
    n1 = nb.noise(co, 14, 5, 0.6)
    n2 = nb.noise(co, 70, 4, 0.6)
    col = nb.scale(tint, nb.mr(n1, 0.2, 0.8, 0.7, 1.25))
    glowc = None
    if fill is not None:
        # liquid seen through glass: deep at the bottom, lighter toward the surface, no marbling
        swirl = nb.mr(nb.noise(co, 5, 2, 0.5), 0.3, 0.7, -0.1, 0.1)
        depth = nb.math('POWER', nb.mr(z, 0.012, fill, 0.0, 1.0), 1.6)                # dark sediment low down
        lq = nb.mix(nb.math('ADD', depth, swirl, True), liquid, bright)
        speck = nb.mr(nb.voronoi(nb.co(1), 150, 'F1'), 0.0, 0.07, 1, 0)                # motes held in the liquid
        lq = nb.mix(nb.math('MULTIPLY', speck, 0.5), lq, nb.scale(bright, 1.6))
        inside = nb.mr(nb.math('ADD', z, nb.math('MULTIPLY', nb.math('SUBTRACT', n1, 0.5), 0.004)), fill - 0.003, fill + 0.003, 1, 0)
        line = nb.mr(nb.math('ABSOLUTE', nb.math('SUBTRACT', z, fill)), 0.0, 0.004, 0.35, 0)   # meniscus
        col = nb.mix(inside, col, lq)
        col = nb.mix(line, col, bright)
        if glow:
            glowc = nb.scale(nb.mix(inside, (0, 0, 0), lq), glow)
    # dust settles on what faces up (shoulders, lip) and clings in a few smears lower down
    up = nb.n('ShaderNodeSeparateXYZ', Vector=nb.n('ShaderNodeNewGeometry').outputs['Normal']).outputs['Z']
    settled = nb.math('MULTIPLY', nb.mr(up, 0.15, 0.75, 0, 1), nb.mr(n2, 0.2, 0.8, 0.6, 1.0))
    film = nb.mr(nb.noise(co, 6, 3, 0.5), 0.3, 0.75, 0.05, 0.3)                 # an even, thin film elsewhere
    grime = nb.math('MULTIPLY', nb.math('MAXIMUM', nb.math('MULTIPLY', settled, 0.8), film), dust)
    col = nb.mix(nb.math('MULTIPLY', grime, 0.6), col, (0.02, 0.018, 0.015))
    r = nb.mixf(grime, nb.mr(n2, 0.3, 0.7, 0.07, 0.14), 0.7)
    bub = nb.mr(nb.voronoi(co, 260, 'F1'), 0.0, 0.12, 1, 0)        # seeds in the glass
    h = nb.math('ADD', nb.math('MULTIPLY', nb.noise(co, 22, 3, 0.5), 0.0012), nb.math('MULTIPLY', bub, 0.0003))
    return nb.finish(col, r, h, bump=1.0, glow=glowc)


def cork_mat(name):
    nb = C.NB(name)
    co = nb.co(1)
    v = nb.voronoi(co, 380, 'F1')
    col = nb.ramp(nb.noise(co, 60, 5, 0.6), [(0.3, (0.03, 0.02, 0.012)), (0.6, (0.06, 0.042, 0.026)), (0.8, (0.085, 0.062, 0.038))])
    col = nb.scale(col, nb.mr(v, 0.0, 0.25, 0.55, 1.0))
    return nb.finish(col, 0.95, nb.math('MULTIPLY', nb.mr(v, 0, 0.3, 0, 1), 0.0008), bump=2.0)


def twine_mat(name):
    nb = C.NB(name)
    co = nb.co(1)
    tw = nb.wave(nb.co(1, rot=(0.5, 0.4, 0)), 2600, 0.5, 'Z')
    col = nb.ramp(nb.noise(co, 150, 4, 0.6), [(0.3, (0.007, 0.0055, 0.004)), (0.7, (0.022, 0.017, 0.011))])
    col = nb.scale(col, nb.mr(tw, 0, 1, 0.55, 1.0))
    return nb.finish(col, 1.0, nb.math('MULTIPLY', tw, 0.0004), bump=1.5)


# ------------------------------------------------------------------ bottle
def bottle(name='castle-bottle'):
    """Squat hand-blown bottle of dark green glass, corked and tied, dusty from the cellar."""
    lop = lambda a, z, r: r * (1 + 0.018 * math.sin(a + 0.7) * min(1, z / 0.1) + 0.012 * math.sin(2 * a + 9 * z))
    body = [(0.0005, 0.013), (0.016, 0.011), (0.029, 0.004), (0.035, 0.0), (0.0395, 0.003), (0.0418, 0.012), (0.042, 0.05),
            (0.0418, 0.1), (0.0405, 0.118), (0.036, 0.134), (0.027, 0.148), (0.0185, 0.158), (0.0145, 0.17), (0.0132, 0.19),
            (0.013, 0.208), (0.0134, 0.2125), (0.0168, 0.2145), (0.0172, 0.219), (0.0168, 0.2235), (0.014, 0.2255),
            (0.0128, 0.228), (0.0105, 0.2285)]
    g = turned('hi-glass', body, rfun=lop)
    cork = turned('hi-cork', [(0.0005, 0.218), (0.0112, 0.218), (0.0118, 0.228), (0.012, 0.2385), (0.0105, 0.2405), (0.0005, 0.2398)],
                  segs=24, levels=1, rfun=lambda a, z, r: r * (1 + 0.05 * math.sin(3 * a + 1)))
    C.displace(cork, 0.0006, 300, 2)
    tw = [C.torus('tw', 0.0146 + 0.0003 * k, 0.0017, (0, 0, 0.1975 + 0.0031 * k), (0.05 * (k - 1), 0.04, 0), major=48, minor=8)
          for k in range(4)]
    tw.append(C.sweep('tail', [(0.0145, 0.003, 0.2), (0.021, 0.006, 0.197), (0.024, 0.008, 0.186), (0.0225, 0.008, 0.172)], 0.001, 6))
    tw.append(C.uvsphere('knot', 0.0026, (0.0152, 0.003, 0.2005), segs=12, rings=8))
    tw = C.join(tw, 'hi-twine')
    C.smooth(tw, 80)
    nb = C.NB(name + '-glass')
    g.data.materials.append(glass(nb, (0.0022, 0.006, 0.003), dust=0.6, fill=0.128, liquid=(0.0005, 0.0008, 0.0005),
                                  bright=(0.0012, 0.0028, 0.0014)))
    cork.data.materials.append(cork_mat(name + '-cork'))
    tw.data.materials.append(twine_mat(name + '-twine'))
    low = C.lathe(name, [(0.035, 0.0), (0.0425, 0.008), (0.0425, 0.104), (0.039, 0.125), (0.028, 0.148), (0.0165, 0.164),
                         (0.0152, 0.194), (0.0178, 0.197), (0.0178, 0.2075), (0.015, 0.2105), (0.0182, 0.214), (0.0182, 0.224), (0.013, 0.228), (0.0125, 0.2395)],
                  14, cap_top=True, cap_bot=True, rfun=lop)
    C.finish_prop(name, [g, cork, tw], low, cage=0.004, ray=0.014, ao_dist=0.06, sharp=50)


# ------------------------------------------------------------------ candle
def candle(name='castle-candle'):
    """Tallow candle burnt part-way down on a small iron stick with a drip pan."""
    rng = np.random.default_rng(4)
    iron = turned('hi-stick', [(0.0005, 0.0), (0.034, 0.0), (0.0372, 0.002), (0.0372, 0.0045), (0.033, 0.008), (0.02, 0.011),
                               (0.0095, 0.0155), (0.0068, 0.026), (0.0095, 0.033), (0.0105, 0.036), (0.0095, 0.039),
                               (0.0065, 0.045), (0.0062, 0.057), (0.011, 0.0625), (0.0295, 0.0645), (0.0318, 0.0672),
                               (0.0318, 0.0712), (0.0295, 0.0702), (0.0165, 0.0675), (0.0165, 0.0835), (0.0142, 0.0835),
                               (0.0142, 0.069), (0.0005, 0.069)], segs=48, levels=2,
                   rfun=lambda a, z, r: r * (1 + 0.012 * math.sin(2 * a + 30 * z)))
    C.displace(iron, 0.0005, 60, 3)
    top = 0.214
    melt = lambda a, z, r: r * (1 + (0.1 * math.sin(a + 1.0) + 0.05 * math.sin(3 * a)) * max(0, (z - 0.19) / 0.03))
    wax = turned('hi-wax', [(0.0005, 0.069), (0.0128, 0.069), (0.0125, 0.1), (0.0122, 0.19), (0.0126, 0.208), (0.0122, top + 0.003),
                            (0.0105, top + 0.0045), (0.0085, top + 0.001), (0.0045, top - 0.004), (0.0005, top - 0.0045)],
                 segs=32, levels=2, rfun=melt)
    parts = [wax]
    for k in range(7):                       # runs of wax down one side, some reaching the pan
        a = 1.0 + rng.normal(0, 0.9)
        ln, z0 = rng.uniform(0.01, 0.05), top - rng.uniform(0.0, 0.03)
        if k < 2:
            ln, z0 = top - 0.085, top - 0.005
        d = C.uvsphere('drip', 0.0046, (0.0128 * math.cos(a), 0.0128 * math.sin(a), z0 - ln / 2), segs=14, rings=14)
        d.scale = (0.7, 1.0, ln / 2 / 0.0046)
        d.rotation_euler = (0, 0, a)
        parts.append(d)
        b = C.uvsphere('bead', 0.0055, (0.0138 * math.cos(a), 0.0138 * math.sin(a), z0 - ln), segs=12, rings=8)
        parts.append(b)
    for k in range(4):                       # wax pooled and set on the pan
        a, rr = 1.0 + rng.normal(0, 0.7), rng.uniform(0.017, 0.026)
        p = C.uvsphere('pool', rng.uniform(0.008, 0.013), (rr * math.cos(a), rr * math.sin(a), 0.0695), segs=14, rings=8)
        p.scale = (1, 1, 0.3)
        parts.append(p)
    wax = C.join(parts, 'hi-wax')
    C.displace(wax, 0.0004, 90, 5)
    C.smooth(wax, 80)
    wick = C.sweep('hi-wick', [(0.0005, 0, top - 0.006), (0.0004, 0.0002, top + 0.006), (0.0014, 0.0008, top + 0.013),
                               (0.0036, 0.0016, top + 0.017)], lambda t: 0.0013 * (1 - 0.4 * t), 8)
    nb = C.NB(name + '-iron')
    col, r, h = C.iron_s(nb, base=(0.005, 0.005, 0.0055), rust=(0.014, 0.007, 0.004), rust_amt=0.3, seed=2)
    iron.data.materials.append(nb.finish(col, r, h, bump=1.2))
    nb = C.NB(name + '-wax')
    co = nb.co(1)
    z = nb.xyz()[2]
    n1 = nb.noise(co, 40, 5, 0.6)
    col = nb.ramp(n1, [(0.3, (0.026, 0.02, 0.011)), (0.55, (0.042, 0.034, 0.02)), (0.8, (0.06, 0.05, 0.031))])
    soot = nb.math('MULTIPLY', nb.mr(z, top - 0.055, top + 0.003, 0, 1, 'SMOOTHSTEP'), nb.mr(nb.noise(co, 120, 4, 0.6), 0.3, 0.7, 0.5, 1))
    col = nb.mix(nb.math('MULTIPLY', soot, 0.9), col, (0.006, 0.005, 0.004))
    streak = nb.mr(nb.noise(nb.co((1, 1, 0.08)), 150, 4, 0.7), 0.5, 0.7, 0, 0.6)      # dirty runs down the shaft
    col = nb.mix(streak, col, (0.012, 0.01, 0.007))
    dirt = nb.mr(nb.noise(co, 200, 4, 0.7), 0.6, 0.75, 0, 0.5)
    col = nb.mix(dirt, col, (0.012, 0.01, 0.007))
    wax.data.materials.append(nb.finish(col, nb.mr(n1, 0.3, 0.7, 0.4, 0.58), nb.math('MULTIPLY', n1, 0.0005), bump=1.0))
    nb = C.NB(name + '-wick')
    wick.data.materials.append(nb.finish((0.003, 0.003, 0.003), 1.0))
    prof = [(0.034, 0.0), (0.0375, 0.004), (0.02, 0.011), (0.0085, 0.017), (0.0105, 0.036), (0.0068, 0.05), (0.011, 0.0625),
            (0.032, 0.066), (0.032, 0.0715), (0.0172, 0.0695), (0.0172, 0.0838), (0.0148, 0.084), (0.0142, 0.14),
            (0.014, 0.205), (0.0138, top + 0.004), (0.009, top + 0.001), (0.003, top - 0.004)]
    low = C.lathe(name, prof, 12, cap_top=True, cap_bot=True)
    C.fix_normals(low)
    lw = C.sweep('lo-wick', [(0.0005, 0, top - 0.005), (0.0006, 0.0002, top + 0.008), (0.0036, 0.0016, top + 0.017)], 0.0016, 4)
    low = C.join([low, lw], name)
    C.finish_prop(name, [iron, wax, wick], low, cage=0.0045, ray=0.014, ao_dist=0.05, sharp=50, fix=False)


# ------------------------------------------------------------------ vase
def vase(name='crypt-vase'):
    """Big earthenware storage jar: thrown by hand, two lug handles, a worn dark slip, chipped rim."""
    def wall(a, z, r):
        r *= 1 + 0.012 * math.sin(a + 0.4) + 0.008 * math.sin(2 * a + 7 * z)
        if z > 0.5:                                   # chips out of the rim
            for a0, w, dp in ((1.1, 0.32, 0.22), (3.9, 0.2, 0.14)):
                d = abs((a - a0 + math.pi) % (2 * math.pi) - math.pi)
                if d < w:
                    r *= 1 - dp * (1 - d / w) ** 0.6 * min(1, (z - 0.5) / 0.02)
        return r
    outer = [(0.0005, 0.0), (0.066, 0.0), (0.071, 0.004), (0.07, 0.012), (0.078, 0.03), (0.101, 0.08), (0.126, 0.15),
             (0.142, 0.22), (0.147, 0.28), (0.142, 0.335), (0.124, 0.385), (0.094, 0.425), (0.068, 0.448), (0.057, 0.465),
             (0.0545, 0.49), (0.058, 0.512), (0.07, 0.528), (0.077, 0.535), (0.076, 0.54), (0.071, 0.5395), (0.06, 0.528),
             (0.047, 0.508), (0.045, 0.47), (0.052, 0.445), (0.0005, 0.44)]
    body = turned('hi-body', outer, segs=64, levels=2, rfun=wall)
    C.displace(body, 0.0012, 14, 3)
    hs = []
    for sgn in (-1, 1):
        pts = [(sgn * 0.085, 0, 0.432), (sgn * 0.108, 0, 0.452), (sgn * 0.116, 0, 0.482), (sgn * 0.104, 0, 0.508),
               (sgn * 0.08, 0, 0.518), (sgn * 0.06, 0, 0.512)]
        P = np.array(pts)
        t = np.linspace(0, 1, 16)
        fine = [tuple(np.array([np.interp(x, np.linspace(0, 1, len(P)), P[:, k]) for k in range(3)])) for x in t]
        h = C.sweep(f'handle{sgn}', fine, lambda s: 0.0135 - 0.003 * math.sin(math.pi * s), 12, flat=1.5)
        C.subsurf(h, 1)
        C.displace(h, 0.0008, 40, 6)
        C.smooth(h, 80)
        hs.append(h)
    nb = C.NB(name + '-clay')
    co = nb.co(1)
    x, y, z = nb.xyz()
    n1 = nb.noise(co, 9, 5, 0.6)
    n2 = nb.noise(co, 60, 5, 0.65)
    rings = nb.wave(nb.co((0.05, 0.05, 1)), 420, 1.5, 'Z')                   # throwing rings
    slip = nb.ramp(n1, [(0.3, (0.016, 0.009, 0.006)), (0.55, (0.03, 0.016, 0.01)), (0.8, (0.042, 0.024, 0.014))])
    worn = nb.mr(nb.math('ADD', n1, nb.math('MULTIPLY', n2, 0.4)), 0.62, 0.8, 0, 0.85)   # bare clay showing
    col = nb.mix(worn, slip, (0.075, 0.05, 0.03))
    band = nb.math('MULTIPLY', nb.mr(nb.math('ABSOLUTE', nb.math('SUBTRACT', z, 0.39)), 0.0, 0.03, 1, 0), 1.0)   # combed band
    comb = nb.wave(nb.co(1), 300, 6.0, 'Z')
    col = nb.scale(col, nb.mr(nb.math('MULTIPLY', band, comb), 0, 1, 1, 0.55))
    lime = nb.math('MULTIPLY', nb.mr(nb.noise(nb.co((1, 1, 0.12)), 26, 4, 0.6), 0.6, 0.72, 0, 0.5), nb.mr(z, 0.05, 0.4, 1, 0.2))
    col = nb.mix(lime, col, (0.085, 0.08, 0.068))                           # pale water marks
    foot = nb.math('MULTIPLY', nb.mr(z, 0.0, 0.14, 1, 0), nb.mr(n2, 0.2, 0.7, 0.5, 1))
    col = nb.mix(nb.math('MULTIPLY', foot, 0.85), col, (0.01, 0.009, 0.007))
    r = nb.mixf(worn, nb.mr(n2, 0.3, 0.7, 0.62, 0.8), 0.95)
    h = nb.math('ADD', nb.math('MULTIPLY', rings, 0.0006), nb.math('MULTIPLY', n2, 0.0008))
    h = nb.math('SUBTRACT', h, nb.math('MULTIPLY', nb.math('MULTIPLY', band, comb), 0.0016))
    h = nb.math('SUBTRACT', h, nb.math('MULTIPLY', worn, 0.0005))
    m = nb.finish(col, r, h, bump=1.5)
    body.data.materials.append(m)
    for h_ in hs:
        h_.data.materials.append(m)
    lo_prof = [(0.066, 0.0), (0.0715, 0.006), (0.079, 0.03), (0.102, 0.08), (0.127, 0.15), (0.143, 0.22), (0.148, 0.28),
               (0.143, 0.335), (0.125, 0.385), (0.095, 0.425), (0.069, 0.448), (0.058, 0.465), (0.0555, 0.49), (0.059, 0.512),
               (0.071, 0.528), (0.078, 0.536), (0.0765, 0.541), (0.06, 0.528), (0.047, 0.508), (0.045, 0.47)]
    low = C.lathe(name, lo_prof, 20, cap_top=True, cap_bot=True, rfun=wall)
    C.fix_normals(low)
    lows = [low]
    for sgn in (-1, 1):
        pts = [(sgn * 0.085, 0, 0.432), (sgn * 0.108, 0, 0.452), (sgn * 0.116, 0, 0.482), (sgn * 0.104, 0, 0.508),
               (sgn * 0.08, 0, 0.518), (sgn * 0.06, 0, 0.512)]
        lows.append(C.sweep(f'lo-handle{sgn}', pts, 0.0132, 6, flat=1.5))
    low = C.join(lows, name)
    C.finish_prop(name, [body] + hs, low, cage=0.008, ray=0.03, ao_dist=0.15, sharp=50, fix=False)


# ------------------------------------------------------------------ potion flasks
def potion(name, kind):
    """Pickup flasks. Speed: round-bellied flask of fiery orange. Invisibility: tall cone of violet.
    The liquid glows faintly (emissive map) so a pickup can be found in the dark."""
    if kind == 'speed':
        body = [(0.0005, 0.006), (0.02, 0.004), (0.034, 0.0), (0.05, 0.008), (0.066, 0.03), (0.0735, 0.062), (0.072, 0.095),
                (0.06, 0.128), (0.04, 0.152), (0.025, 0.168), (0.0205, 0.185), (0.0198, 0.232), (0.0215, 0.24),
                (0.026, 0.2425), (0.0265, 0.248), (0.0255, 0.2525), (0.021, 0.254), (0.0185, 0.2545)]
        lo = [(0.034, 0.0), (0.052, 0.009), (0.0675, 0.03), (0.075, 0.062), (0.0735, 0.095), (0.0615, 0.128), (0.041, 0.152),
              (0.0265, 0.168), (0.0218, 0.185), (0.0212, 0.234), (0.0275, 0.2425), (0.0275, 0.252), (0.0195, 0.2555), (0.0185, 0.279)]
        fill, tint, liquid, bright, top, neck = 0.15, (0.012, 0.0035, 0.0015), (0.012, 0.0015, 0.0005), (0.16, 0.026, 0.003), 0.28, 0.0198
    else:
        body = [(0.0005, 0.005), (0.03, 0.003), (0.066, 0.0), (0.0735, 0.005), (0.074, 0.014), (0.066, 0.045), (0.05, 0.1),
                (0.034, 0.15), (0.0235, 0.185), (0.02, 0.205), (0.0195, 0.224), (0.0215, 0.2305), (0.0275, 0.233),
                (0.028, 0.238), (0.027, 0.242), (0.021, 0.2435), (0.0185, 0.244)]
        lo = [(0.066, 0.0), (0.075, 0.006), (0.075, 0.015), (0.0672, 0.045), (0.0512, 0.1), (0.035, 0.15), (0.0245, 0.185),
              (0.021, 0.205), (0.0208, 0.225), (0.029, 0.233), (0.029, 0.2415), (0.0195, 0.2445), (0.0185, 0.27)]
        fill, tint, liquid, bright, top, neck = 0.16, (0.0035, 0.002, 0.012), (0.003, 0.0012, 0.014), (0.035, 0.014, 0.12), 0.27, 0.0195
    lop = lambda a, z, r: r * (1 + 0.012 * math.sin(a + 0.7) + 0.009 * math.sin(2 * a + 11 * z))
    g = turned('hi-glass', body, rfun=lop)
    zl = lo[-2][1] - 0.012
    cork = turned('hi-cork', [(0.0005, zl), (neck - 0.002, zl), (neck - 0.0012, zl + 0.012), (neck - 0.0008, top - 0.003),
                              (neck - 0.0025, top), (0.0005, top - 0.001)], segs=24, levels=1,
                  rfun=lambda a, z, r: r * (1 + 0.05 * math.sin(3 * a + 1)))
    C.displace(cork, 0.0008, 250, 2)
    # wax seal run down over the lip, and a cord round the neck
    seal = turned('hi-seal', [(neck - 0.0035, top - 0.0135), (neck + 0.002, top - 0.016), (neck + 0.009, top - 0.022),
                              (neck + 0.0095, top - 0.03), (neck + 0.004, top - 0.04), (neck + 0.001, top - 0.042)],
                  segs=40, levels=2,
                  rfun=lambda a, z, r: r + 0.004 * max(0.0, math.sin(3 * a + 1.3)) * (top - 0.0135 - z) / 0.0285 + 0.0015 * math.sin(7 * a))
    cz = lo[7][1] if kind == 'speed' else lo[6][1]
    cr = lo[7][0] if kind == 'speed' else lo[6][0]
    tw = [C.torus('tw', cr + 0.0012 + 0.0003 * k, 0.0014, (0, 0, cz + 0.004 + 0.0028 * k), (0.04 * (k - 1), 0.03, 0), major=56, minor=8)
          for k in range(3)]
    tw.append(C.sweep('tail', [(cr + 0.002, 0.003, cz + 0.006), (cr + 0.012, 0.007, cz + 0.002), (cr + 0.017, 0.009, cz - 0.014),
                               (cr + 0.014, 0.009, cz - 0.032)], 0.0012, 6))
    tw = C.join(tw, 'hi-twine')
    C.smooth(tw, 80)
    nb = C.NB(name + '-glass')
    g.data.materials.append(glass(nb, tint, dust=0.3, fill=fill, liquid=liquid, bright=bright, glow=0.5))
    cork.data.materials.append(cork_mat(name + '-cork'))
    tw.data.materials.append(twine_mat(name + '-twine'))
    nb = C.NB(name + '-wax')
    n1 = nb.noise(nb.co(1), 60, 4, 0.6)
    wc = (0.07, 0.008, 0.005) if kind == 'speed' else (0.02, 0.014, 0.05)
    seal.data.materials.append(nb.finish(nb.scale(wc, nb.mr(n1, 0.2, 0.8, 0.6, 1.3)), nb.mr(n1, 0.3, 0.7, 0.3, 0.5),
                                         nb.math('MULTIPLY', n1, 0.0006)))
    lo2 = lo[:-2] + [(neck + 0.0085, top - 0.03), (neck + 0.008, top - 0.0215), (neck - 0.0005, top - 0.0145), (neck - 0.001, top)]
    low = C.lathe(name, lo2, 16, cap_top=True, cap_bot=True, rfun=lop)
    C.finish_prop(name, [g, cork, seal, tw], low, cage=0.006, ray=0.02, ao_dist=0.08, sharp=50)


BUILD = {'castle-bottle': bottle, 'castle-candle': candle, 'crypt-vase': vase,
         'potion-speed': lambda: potion('potion-speed', 'speed'), 'potion-invisible': lambda: potion('potion-invisible', 'invisible')}

if __name__ == '__main__':
    for nm in C.arg():
        C.reset()
        BUILD[nm]()
