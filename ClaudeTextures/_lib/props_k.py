"""Bell Tower set: belfry arch, spiral step and handrail, bell with clapper on its headstock, bell
rope under a beam, caged ladder, hanging scrap.
Usage: blender -b --python props_k.py -- <name> ..."""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import bpy
import ctlib as C
from props_c import Joinery, OAK, GREY
from props_d import weather, stone_mat, co_get, co_set
from props_e import Metal, brass_mat, steel_mat, PLANT_GREY
from props_h import arch

R = math.radians
ASHLAR = ((0.0058, 0.0055, 0.0048), (0.014, 0.013, 0.011), (0.029, 0.027, 0.022))


def _wedge(r0, r1, th, h, n):
    """Stair wedge between two radii, th radians wide, h high."""
    v = []
    for z in (0.0, h):
        for a in np.linspace(0, th, n):
            v.append((r0 * math.cos(a), r0 * math.sin(a), z))
        for a in np.linspace(th, 0, n):
            v.append((r1 * math.cos(a), r1 * math.sin(a), z))
    m = 2 * n
    f = [tuple(range(m - 1, -1, -1)), tuple(range(m, 2 * m))] + [(i, (i + 1) % m, m + (i + 1) % m, m + i) for i in range(m)]
    ob = C.mesh_obj('wedge', v, f)
    C.fix_normals(ob)
    return ob


def spiral_step(name='spiral-step'):
    """One step of a stone spiral stair: the tread and its slice of the centre post cut from a
    single block. Twelve make a turn, each 0.19 m higher and 30 degrees round; radius 0.5 m."""
    th, h = math.pi / 6 * 1.12, 0.19                    # a little overlap under the next step
    hi = C.join([_wedge(0.06, 0.5, th, h, 9), C.lathe('drum', [(0.0005, 0.0), (0.1, 0.0), (0.1, h), (0.0005, h)], 32)], 'hi-step')
    C.bevel(hi, 0.008, 2, 40)
    C.mod(hi, 'SUBSURF', subdivision_type='SIMPLE', levels=5)
    weather(hi, 3, 1.2)
    p, n = co_get(hi), co_get(hi, 'normal')
    rr = np.hypot(p[:, 0], p[:, 1])
    p[:, 2] -= 0.006 * np.exp(-((rr - 0.3) / 0.1) ** 2) * np.clip((n[:, 2] - 0.3) / 0.6, 0, 1) ** 2      # trodden
    co_set(hi, p)
    hi.data.materials.append(stone_mat(name + '-stone', ASHLAR, bump=3.0, seed=41.0, moss=0.2, dirt=0.35, cracks=1.0, lichen=0.2))
    low = C.join([_wedge(0.06, 0.5, th, h, 4), C.lathe('lo-drum', [(0.1, 0.0), (0.1, h)], 10, cap_top=True)], name)
    C.fix_normals(low)
    C.finish_prop(name, [hi], low, uv='smart', cage=0.02, ray=0.05, ao=0.9, ao_dist=0.15, sharp=40, fix=False)


def spiral_rail(name='spiral-handrail'):
    """Handrail for the spiral stair: one step's length of iron bar following the wall, on a cleat."""
    m = Metal(name, seed=81, paint=PLANT_GREY, chips=0.9, rust=0.9, grime=0.0, size=1.3)
    th, h, r = math.pi / 6, 0.19, 0.46
    pts = [(r * math.cos(a), r * math.sin(a), 0.9 + h * a / th) for a in np.linspace(0, th, 7)]
    m.rod(pts, 0.014, lo=6, sides=16, layer='steel')                         # forged bar, no paint left on it
    for a in (th * 0.12, th * 0.88):                                           # a cleat at each end
        zz = 0.9 + h * a / th
        m.rod([(r * math.cos(a), r * math.sin(a), zz - 0.012), (0.5 * math.cos(a), 0.5 * math.sin(a), zz - 0.03)], 0.009, lo=4, layer='steel')
        m.plate((0.008, 0.05, 0.07), (0.498 * math.cos(a), 0.498 * math.sin(a), zz - 0.03), (0, 0, a), layer='steel')
    m.finish(cage=0.006, ray=0.016, ao_dist=0.08)


def bell(name='tower-bell'):
    """The tower bell: green bronze, hung by its crown loops from an oak headstock on iron
    gudgeons. The bell with its headstock swings on the gudgeons; the clapper is a separate part
    hung inside the crown."""
    j = Joinery(name, seed=17, wood=OAK)
    path = [(0.0005, 0.49), (0.07, 0.485), (0.13, 0.46), (0.15, 0.42), (0.155, 0.36), (0.17, 0.28), (0.2, 0.16), (0.235, 0.08), (0.27, 0.03), (0.275, 0.0),
            (0.25, 0.005), (0.215, 0.07), (0.18, 0.16), (0.15, 0.28), (0.135, 0.36), (0.13, 0.41), (0.0005, 0.44)]
    bh = C.lathe('hi-bell', path, 64)
    C.fix_normals(bh)
    C.subsurf(bh, 1)
    parts = [bh]
    for z in (0.045, 0.06, 0.3, 0.315):                                    # moulding wires
        k = np.interp(z, [p[1] for p in path[9::-1]], [p[0] for p in path[9::-1]])
        parts.append(C.torus('wire', float(k) + 0.001, 0.004, (0, 0, z), major=64, minor=8))
    for a in range(4):                                                     # crown loops
        t = C.torus('cannon', 0.035, 0.012, (0.05 * math.cos(a * math.pi / 2), 0.05 * math.sin(a * math.pi / 2), 0.5), (R(90), 0, a * math.pi / 2 + R(90)), major=24, minor=10)
        parts.append(t)
    for o in parts:
        C.apply_tf(o)
    bz = C.join(parts, 'hi-bronze')
    C.displace(bz, 0.0008, 40, 3)
    C.smooth(bz, 60)
    bz.data.materials.append(brass_mat(name + '-bronze', 9.0, 0.4, tarnish=0.5, verdigris=1.2, tone=(0.85, 0.62, 0.42)))
    bl = C.lathe('lo-bell', path[::2] + [path[-1]] if len(path) % 2 == 0 else path[::2], 24)
    C.fix_normals(bl)
    j.low_obj(bl, part=0)
    j.board((0.74, 0.13, 0.15), (0, 0, 0.615), part=0)                      # headstock
    for sx in (-1, 1):
        j.plate((0.035, 0.145, 0.2), (sx * 0.1, 0, 0.6), part=0)            # straps down to the crown
        j.plate((0.09, 0.06, 0.06), (sx * 0.39, 0, 0.6), lo=True, part=0)   # gudgeons
        for z in (0.56, 0.66):
            j.stud((sx * 0.1, -0.075, z), (0, 1, 0), 0.009)
    cl = [C.sweep('rod', [(0, 0, 0.43), (0, 0.01, 0.2), (0, 0.035, 0.06)], lambda u: 0.009 + 0.004 * u, sd) for sd in (12, 5)]
    ball = [C.uvsphere('ball', 0.04, (0, 0.035, 0.07), (1, 1, 1.2), segs=sg, rings=rg) for sg, rg in ((24, 14), (8, 5))]
    for o in ball:
        C.apply_tf(o)
    ch = C.join([cl[0], ball[0]], 'hi-clapper')
    C.smooth(ch, 60)
    ch.data.materials.append(steel_mat(name + '-iron', 5.0, 0.8))
    j.low_obj(C.join([cl[1], ball[1]], 'lo-clapper'), part=1)
    j.finish(extra_hi=[bz, ch], parts={'bell': (0, (0, 0, 0.6)), 'clapper': (1, (0, 0, 0.43))}, cage=0.016, ray=0.035)


def bell_rope(name='bell-rope'):
    """What you pull: a rope with a woollen sally and a knotted tail, hanging through a guide in an
    oak beam. The rope is a separate part hung from the beam."""
    from monsters import rope_mat
    j = Joinery(name, seed=19, wood=GREY)
    j.board((1.0, 0.13, 0.13), (0, 0, 1.935))
    j.plate((0.12, 0.15, 0.012), (0, 0, 1.865))
    top = 1.86
    pts = [(0, 0, top), (0.012, 0.004, 1.5), (-0.006, 0.01, 1.32), (0.01, -0.004, 1.0), (0.03, 0.006, 0.7), (0.012, 0, 0.42)]
    rad = lambda u: 0.012 + 0.002 * math.sin(140 * u)                        # laid rope: the strands show as a wave in the outline
    rp = [C.sweep('rope', [tuple(p) for p in __import__('props_d').spline(np.array(pts, float), n)], rad, sd) for n, sd in ((60, 14), (9, 6))]
    knot = [C.uvsphere('knot', 0.03, (0.012, 0, 0.42), (1, 1, 1.3), segs=sg, rings=rg) for sg, rg in ((16, 10), (6, 4))]
    for o in knot:
        C.apply_tf(o)
    rh = C.join([rp[0], knot[0]], 'hi-rope')
    C.displace(rh, 0.0012, 120, 3)
    C.smooth(rh, 60)
    rh.data.materials.append(rope_mat(name + '-rope'))
    sal = [C.sweep('sally', [(0.004, 0.004, 1.28), (0.006, 0.0, 1.14), (0.012, -0.003, 1.0)], lambda u: 0.012 + 0.02 * math.sin(math.pi * u) ** 0.6, sd) for sd in (16, 6)]
    C.mod(sal[0], 'SUBSURF', levels=2)
    C.displace(sal[0], 0.004, 160, 5)                                       # the woollen grip, fuzzy
    C.smooth(sal[0], 80)
    nbs = C.NB(name + '-sally')
    cs = nbs.co(1)
    stripe = nbs.mr(nbs.wave(cs, 14, 0.5, 'Z'), 0.45, 0.55, 0, 1)
    nbs_col = nbs.mix(stripe, (0.03, 0.004, 0.003), (0.05, 0.045, 0.035))
    nbs_col = nbs.mix(nbs.mr(nbs.noise(cs, 20, 4, 0.6), 0.45, 0.7, 0, 0.7), nbs_col, (0.006, 0.005, 0.004))
    sal[0].data.materials.append(nbs.finish(nbs_col, 0.98, nbs.math('MULTIPLY', nbs.noise(cs, 300, 3, 0.6), 0.002), bump=2.0))
    j.low_obj(C.join([rp[1], knot[1], sal[1]], 'lo-rope'), part=1)
    j.finish(extra_hi=[rh, sal[0]], parts={'beam': (0, (0, 0, 0)), 'rope': (1, (0, 0, top))}, cage=0.008, ray=0.02)


def caged_ladder(name='ladder-caged'):
    """One metre of the outside maintenance ladder: flat-bar stiles, round rungs, a safety hoop
    and five straps behind the climber, cleats to the wall."""
    m = Metal(name, seed=83, paint=PLANT_GREY, chips=0.9, rust=0.9, grime=0.0, size=1.4)
    for sx in (-1, 1):
        m.plate((0.022, 0.06, 1.0), (sx * 0.2, 0, 0.5), bev=0.003)
        for cz in (0.25, 0.75):                                               # stand-offs to the wall
            m.plate((0.022, 0.12, 0.05), (sx * 0.2, 0.08, cz), bev=0.002)
            m.plate((0.07, 0.008, 0.08), (sx * 0.2, 0.136, cz), layer='steel')
    for k in range(4):
        z = 0.125 + 0.25 * k
        m.rod([(-0.21, 0, z), (0.21, 0, z)], 0.017, lo=6, layer='steel')
    hoop = [(0.2 * math.cos(t) * 1.0, -0.36 * math.sin(t), 0.75) for t in np.linspace(0, math.pi, 13)]
    m.rod(hoop, 0.012, lo=4, flat=2.2)
    for t in np.linspace(0.35, math.pi - 0.35, 5):
        m.rod([(0.2 * math.cos(t), -0.36 * math.sin(t), 0.0), (0.2 * math.cos(t), -0.36 * math.sin(t), 1.0)], 0.009, lo=4, flat=2.0)
    m.finish(minor=lambda c, n: n.y > 0.7 and c.y > 0.13, cage=0.006, ray=0.016, ao_dist=0.1)


def hanging_metal(name='hanging-metal'):
    """What bangs in the wind: a holed bucket and a length of broken strap hung by chain from a
    hook in the wall. The load is a separate part swinging from the hook."""
    from monsters import chain
    m = Metal(name, seed=85, paint=(0.006, 0.0065, 0.007), chips=0.95, rust=1.0, grime=0.0, size=1.6)
    m.plate((0.07, 0.01, 0.12), (0, 0.055, 0.62), layer='steel', bev=0.002)
    m.rod([(0, 0.05, 0.63), (0, 0.0, 0.63), (0, -0.005, 0.6), (0, 0.012, 0.585)], 0.007, lo=4, layer='steel')
    piv = (0.0, 0.0, 0.6)
    for pr in chain((0, 0, 0.6), 5, R=0.014, r=0.004):
        m.add(pr[0], pr[1], part=1, layer='steel')
    for hi_ in (True, False):
        b = C.lathe('bucket', [(0.0005, 0.0), (0.085, 0.0), (0.09, 0.006), (0.115, 0.22), (0.12, 0.225), (0.111, 0.222), (0.086, 0.012), (0.0005, 0.012)], 40 if hi_ else 10)
        C.fix_normals(b)
        b.rotation_euler = (R(14), R(-8), 0)
        b.location = (0.0, 0.0, 0.17)
        C.apply_tf(b)
        if hi_:
            C.displace(b, 0.006, 14, 5, axis=(1, 0, 0))        # dented sideways: along the normals the thin wall would cross itself
            C.displace(b, 0.004, 17, 6, axis=(0, 1, 0))
            C.smooth(b, 60)
            m.hi['paint'].append(b)
        else:
            m._lo(b, 1)
    m.rod([(-0.11, 0.0, 0.385), (-0.05, 0.0, 0.46), (0.0, 0.0, 0.47), (0.05, 0.0, 0.455), (0.11, 0.0, 0.375)], 0.004, part=1, lo=3, layer='steel')     # bail
    m.rod([(0.06, -0.03, 0.46), (0.075, -0.05, 0.2), (0.07, -0.04, 0.02)], 0.012, part=1, lo=4, flat=0.25)        # strap
    m.finish(minor=lambda c, n: n.y > 0.7 and c.y > 0.05, cage=0.006, ray=0.016, ao_dist=0.1, parts={'hook': (0, (0, 0, 0)), 'load': (1, piv)})


BUILD = {'spiral-step': spiral_step, 'spiral-handrail': spiral_rail, 'tower-bell': bell, 'bell-rope': bell_rope, 'ladder-caged': caged_ladder,
         'hanging-metal': hanging_metal, 'belfry-arch': lambda: arch('belfry-arch', ASHLAR, True, 11)}

if __name__ == '__main__':
    for nm in C.arg():
        C.reset()
        BUILD[nm]()
