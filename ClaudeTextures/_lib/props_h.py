"""Castle and dungeon set: plank door in its frame, portcullis in its channels, gate chain, pulley,
release lever, stone corridor arch (castle and Underworld variants).
Usage: blender -b --python props_h.py -- <name> ..."""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import bpy
import ctlib as C
from props_c import Joinery, OAK, GREY
from props_d import block, low_box, stone_mat, chip, co_get, co_set, RUBBLE, BASALT
from props_e import Metal, brass_mat, flat_mat, steel_mat

R = math.radians


def door(name='door-wood'):
    """Cellar door for one corridor opening: oak posts and lintel, a leaf of five planks on three
    strap hinges, studded, with a bronze lock plate and ring. The leaf is a separate part hung on
    the hinge side."""
    W, H = 0.93, 2.07
    j = Joinery(name, seed=11, wood=OAK)
    for sx in (-1, 1):
        j.board((0.09, 0.15, H), (sx * (W / 2 - 0.045), 0, H / 2))
    j.board((W - 0.18, 0.15, 0.11), (0, 0, H - 0.055))
    lw, lh, t = W - 0.18 - 0.012, H - 0.11 - 0.012, 0.045
    pw = lw / 5
    for k in range(5):
        j.board((pw - 0.003, t, lh - j.rng.uniform(0, 0.006)), (-lw / 2 + pw * (k + 0.5), -0.01, 0.006 + lh / 2), part=1, axis='z')
    for z in (0.28, 1.0, 1.72):                                          # ledges on the back, straps on the front
        j.board((lw - 0.03, 0.03, 0.11), (0, 0.027, z), part=1)
        j.plate((lw - 0.05, 0.007, 0.05), (-0.02, -0.036, z), part=1)
        j.plate((0.07, 0.01, 0.09), (-lw / 2 + 0.01, -0.037, z), part=1)
        for x in np.linspace(-lw / 2 + 0.07, lw / 2 - 0.09, 6):
            j.stud((x, -0.04, z), (0, 1, 0), 0.008)
    for k in range(5):
        for z in (0.1, 0.64, 1.36, 1.86):
            j.stud((-lw / 2 + pw * (k + 0.5), -0.033, z), (0, 1, 0), 0.007)
    lx = lw / 2 - 0.085                                                  # bronze lock
    lock = [C.box('lock', (0.11, 0.012, 0.17), (lx, -0.038, 1.0)), C.torus('ring', 0.036, 0.007, (lx - 0.005, -0.052, 0.95), (R(90), 0, 0), major=40, minor=10),
            C.sweep('eye', [(lx - 0.005, -0.04, 0.99), (lx - 0.005, -0.056, 0.99)], 0.009, 10)]
    C.bevel(lock[0], 0.003, 2, 40)
    for cx, cz in ((-0.04, 0.07), (0.04, 0.07), (-0.04, -0.07), (0.04, -0.07)):
        s = C.uvsphere('pin', 0.006, (lx + cx, -0.044, 1.0 + cz), (1, 0.5, 1), segs=12, rings=8)
        C.apply_tf(s)
        lock.append(s)
    bz = C.join(lock, 'hi-bronze')
    C.smooth(bz, 50)
    bz.data.materials.append(brass_mat(name + '-bronze', 7.0, 0.5, tarnish=0.8, verdigris=0.9, tone=(1.0, 0.62, 0.42)))
    hole = C.box('hole', (0.012, 0.004, 0.034), (lx + 0.022, -0.0445, 1.03))
    hole.data.materials.append(flat_mat(name + '-dark', (0.0006, 0.0006, 0.0006), 1.0))
    j.low_box((0.11, 0.012, 0.17), (lx, -0.038, 1.0), part=1, chamfer=0)
    lr = C.torus('lo-ring', 0.036, 0.008, (lx - 0.005, -0.052, 0.95), (R(90), 0, 0), major=10, minor=4)
    C.apply_tf(lr)
    j.low_obj(lr, part=1)
    j.finish(extra_hi=[bz, hole], parts={'frame': (0, (0, 0, 0)), 'leaf': (1, (-lw / 2, -0.01, 0.0))})


def portcullis(name='portcullis'):
    """Drop gate: an oak grille shod with iron, each upright ending in a spike, sliding in two iron
    channels under a slotted beam. The gate is a separate part (origin at the middle of its foot)."""
    W, H = 0.93, 2.07
    from props_c import WALNUT
    j = Joinery(name, seed=13, wood=WALNUT)
    for sx in (-1, 1):                                                  # channels
        j.plate((0.07, 0.11, H - 0.14), (sx * (W / 2 - 0.035), 0, (H - 0.14) / 2), lo=True)
        j.plate((0.014, 0.03, H - 0.16), (sx * (W / 2 - 0.077), -0.04, (H - 0.14) / 2))
        j.plate((0.014, 0.03, H - 0.16), (sx * (W / 2 - 0.077), 0.04, (H - 0.14) / 2))
    j.board((W, 0.15, 0.14), (0, 0, H - 0.07))                           # the beam it rises into
    gw, gh = W - 0.16, H - 0.2
    n = 6
    for k in range(n):                                                  # uprights
        x = -gw / 2 + gw * (k + 0.5) / n
        j.board((0.055, 0.05, gh - 0.1), (x, 0, 0.1 + (gh - 0.1) / 2), part=1, axis='z')
        sp = C.lathe('spike', [(0.0005, 0.0), (0.012, 0.03), (0.03, 0.1), (0.031, 0.135)], 4, phase=R(45))
        C.fix_normals(sp)
        sp.location = (x, 0, 0)
        C.apply_tf(sp)
        j.iron.append(sp)
        ls = C.lathe('lo-spike', [(0.0005, 0.0), (0.03, 0.1), (0.031, 0.135)], 4, phase=R(45))
        C.fix_normals(ls)
        ls.location = (x, 0, 0)
        C.apply_tf(ls)
        j.low_obj(ls, part=1)
    for z in (0.3, 0.78, 1.26, 1.74):                                    # rails, banded and nailed at every crossing
        j.board((gw, 0.04, 0.07), (0, -0.012, z), part=1, axis='x')
        j.plate((gw, 0.006, 0.03), (0, -0.034, z), part=1)
        for k in range(n):
            j.stud((-gw / 2 + gw * (k + 0.5) / n, -0.038, z), (0, 1, 0), 0.009)
    j.plate((0.06, 0.012, 0.08), (0, 0, gh + 0.02), part=1, lo=True)      # lifting eye
    j.finish(parts={'frame': (0, (0, 0, 0)), 'gate': (1, (0, 0, 0))})


def gate_chain(name='gate-chain'):
    """Half a metre of heavy hand-forged chain; hang sections end to end."""
    from monsters import chain, iron_mat
    links = chain((0, 0, 0.5), 10, R=0.025, r=0.0085)
    hi = C.join([l[0] for l in links], 'hi-chain')
    C.displace(hi, 0.0006, 60, 3)
    C.smooth(hi, 60)
    hi.data.materials.append(iron_mat(name + '-iron', 3.0, rust=0.35))
    low = C.join([l[1] for l in links], name)
    C.finish_prop(name, [hi], low, uv='smart', cage=0.004, ray=0.012, ao=0.9, ao_dist=0.04, sharp=60, fix=False)


def pulley(name='gate-pulley'):
    """Gate pulley: a grooved iron sheave in a strap cheek bolted overhead. The wheel is a separate
    part turning on its pin."""
    m = Metal(name, seed=63, chips=0.5, rust=0.8, grime=0.0)
    zc = 0.13
    m.plate((0.16, 0.1, 0.012), (0, 0, 0.294), layer='steel')                                   # ceiling plate
    for sy in (-1, 1):
        m.plate((0.05, 0.008, 0.2), (0, sy * 0.032, 0.19), layer='steel', bev=0.002)
        for sx in (-1, 1):
            m.bolt((sx * 0.055, sy * 0.03, 0.288), (0, 0, -1), 0.009, 0.008)
    for hi_ in (True, False):
        prof = [(0.016, -0.022), (0.03, -0.024), (0.1, -0.024), (0.112, -0.018), (0.112, -0.012), (0.095, -0.004), (0.095, 0.004), (0.112, 0.012),
                (0.112, 0.018), (0.1, 0.024), (0.03, 0.024), (0.016, 0.022)]
        w = C.lathe('wheel', prof if hi_ else [prof[i] for i in (0, 2, 3, 5, 6, 8, 9, 11)], 56 if hi_ else 14)
        C.fix_normals(w)
        w.rotation_euler = (R(90), 0, 0)
        w.location = (0, 0, zc)
        C.apply_tf(w)
        if hi_:
            C.smooth(w, 50)
            m.hi['steel'].append(w)
        else:
            m._lo(w, 1)
    for k in range(4):                                                                           # lightening holes
        a = k * math.pi / 2 + 0.4
        m.hi['dark'].append(C.sweep('hole', [(0.062 * math.cos(a), -0.026, zc + 0.062 * math.sin(a)), (0.062 * math.cos(a), 0.026, zc + 0.062 * math.sin(a))], 0.018, 12))
    m.rod([(0, -0.045, zc), (0, 0.045, zc)], 0.013, lo=6, layer='steel')                         # pin
    m.finish(cage=0.006, ray=0.016, ao_dist=0.08, parts={'cheek': (0, (0, 0, 0)), 'wheel': (1, (0, 0, zc))})


def lever(name='gate-lever'):
    """Gate release for the wall: a wrought lever in a notched quadrant, a wooden grip black with
    hands. The lever is a separate part turning on the pivot."""
    m = Metal(name, seed=65, chips=0.5, rust=0.8, grime=0.0)
    m.plate((0.2, 0.012, 0.36), (0, 0.054, 0.2), layer='steel', bev=0.003)                      # wall plate
    for sx in (-1, 1):
        for sz in (-1, 1):
            m.bolt((sx * 0.075, 0.048, 0.2 + sz * 0.15), (0, -1, 0), 0.01, 0.008)
    piv = (0.0, 0.0, 0.09)
    m.rod([(0, 0.05, 0.09), (0, -0.03, 0.09)], 0.016, lo=6, layer='steel')
    arc = [(0.19 * math.sin(t), 0.02, 0.09 + 0.19 * math.cos(t)) for t in np.linspace(-0.75, 0.75, 13)]
    m.rod(arc, 0.006, lo=4, layer='steel', flat=2.6)                                             # quadrant
    for t in np.linspace(-0.7, 0.7, 9):
        m.plate((0.008, 0.014, 0.012), (0.2 * math.sin(t), 0.02, 0.09 + 0.2 * math.cos(t)), (0, t, 0), lo=False, layer='steel', bev=0.001)
    for sx in (-1, 1):
        m.rod([(sx * 0.14, 0.05, 0.09 + 0.13), (sx * 0.14, 0.02, 0.09 + 0.13)], 0.008, lo=0, layer='steel')
    ang = -0.55                                                                                  # thrown to one side
    d = np.array((math.sin(ang), 0, math.cos(ang)))
    P = lambda s: tuple(np.array((0, -0.012, 0.09)) + d * s)
    m.rod([P(0.0), P(0.3)], 0.011, part=1, lo=5, layer='steel', flat=1.6)
    m.rod([P(0.3), P(0.42)], 0.017, part=1, lo=7, layer='black')                                 # grip
    m.rod([P(-0.02), P(0.02)], 0.022, part=1, lo=0, layer='steel')
    m.plate((0.012, 0.03, 0.03), P(0.205), (0, ang, 0), part=1, lo=False, layer='steel')         # pawl
    m.finish(minor=lambda c, n: n.y > 0.7, cage=0.006, ray=0.016, ao_dist=0.1, parts={'mount': (0, (0, 0, 0)), 'lever': (1, piv)})


def arch(name='stone-arch', pal=RUBBLE, pointed=False, seed=3):
    """Corridor arch: piers of four blocks each and a ring of wedge stones over the passage, the
    keystone proud. pointed=True gives the Underworld's two-centred arch."""
    W, H, D = 0.95, 2.07, 0.2
    rng = np.random.default_rng(seed)
    his, lows = [], []

    def stone(size, loc, rot=(0, 0, 0), r_mid=None):
        """A block; with r_mid, a wedge stone of a ring of that mid radius (size[0] is its length on
        the outside of the ring), so the joints close on the underside of the arch too."""
        k = len(his)
        if r_mid is None:
            his.append(block(size, loc, seed * 10 + k, edge=0.012, bev=0.007, rot=rot))
            lows.append(low_box(size, loc, rot, chamfer=0))
            return
        for ob, tgt in ((block(size, (0, 0, 0), seed * 10 + k, edge=0.012, bev=0.007), his), (low_box(size, (0, 0, 0), chamfer=0), lows)):
            p = co_get(ob)
            p[:, 0] *= (r_mid + p[:, 2]) / (r_mid + size[2] / 2)
            co_set(ob, p)
            ob.rotation_euler = rot
            ob.location = loc
            C.apply_tf(ob)
            tgt.append(ob)
    pw = 0.125
    spring = 1.52
    z = 0.0
    for hgt in ((0.42, 0.36, 0.38, 0.36) if not pointed else (0.4, 0.33, 0.35, 0.32)):
        for sx in (-1, 1):
            stone((pw + rng.uniform(-0.006, 0.01), D - rng.uniform(0, 0.012), hgt - 0.002), (sx * (W / 2 - pw / 2), 0, z + hgt / 2))
        z += hgt
    ri, t = W / 2 - pw, 0.125
    if pointed:                                                      # two arcs struck from beyond the opposite springing, meeting in a point
        spring = 1.4
        rr = 1.72 * ri
        amax = math.acos((rr - ri) / rr)
        ln = amax * (rr + t) / 4.4 * 0.985
        for side in (-1, 1):
            for k in range(4):
                a = amax * (k + 0.5) / 4.4
                x, zz = -side * (rr - ri) + side * (rr + t / 2) * math.cos(a), spring + (rr + t / 2) * math.sin(a)
                stone((ln, D + rng.uniform(-0.01, 0.0), t), (x, 0, zz), (0, side * (math.pi / 2 - a), 0), r_mid=rr + t / 2)
        stone((ln * 1.1, D + 0.03, t + 0.09), (0, 0, spring + rr * math.sin(amax) + t / 2 - 0.05))     # deep enough to close the point from below
    else:
        n = 9
        ln = math.pi * (ri + t) / n * 0.985
        for k in range(n):
            a = math.pi * (k + 0.5) / n
            key = k == n // 2
            stone((ln, D + (0.03 if key else rng.uniform(-0.01, 0.0)), t + (0.04 if key else 0.0)),
                  (-(ri + t / 2) * math.cos(a), 0, spring + (ri + t / 2) * math.sin(a) + (0.012 if key else 0.0)), (0, a - math.pi / 2, 0), r_mid=ri + t / 2)
    hi = C.join(his, 'hi-arch')
    chip(hi, [((-(W / 2 - pw), -D / 2, 1.1), 0.07, 0.02), ((W / 2 - pw, -D / 2, 0.5), 0.06, 0.018), ((0.1, -D / 2, spring + ri), 0.05, 0.016)], seed)
    hi.data.materials.append(stone_mat(name + '-stone', pal, bump=3.0, seed=float(seed), moss=0.5, dirt=0.3, cracks=1.0, lichen=0.4))
    low = C.join(lows, name)
    C.finish_prop(name, [hi], low, uv='smart', cage=0.03, ray=0.06, ao=0.9, ao_dist=0.25, sharp=40, fix=False)


BUILD = {'door-wood': door, 'portcullis': portcullis, 'gate-chain': gate_chain, 'gate-pulley': pulley, 'gate-lever': lever,
         'stone-arch': arch, 'under-arch': lambda: arch('under-arch', BASALT, True, 5)}

if __name__ == '__main__':
    for nm in C.arg():
        C.reset()
        BUILD[nm]()
