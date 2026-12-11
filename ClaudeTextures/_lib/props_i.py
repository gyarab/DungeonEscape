"""Cave and shrine set: rock outcrop, fallen rubble, secret stone door, pull-chain lever, sliding
slab in its frame, blank route plaque.
Usage: blender -b --python props_i.py -- <name> ..."""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import bpy
import ctlib as C
from props_d import rock, block, low_box, stone_mat, chip, face_up, SLATE, BASALT, RUBBLE, LIME
from props_e import steel_mat

R = math.radians


def _stones(spec, pal, name, seed, bump=3.0, **kw):
    """Join rocks given as (seed, size, loc, rot, high sub, low sub, cuts): (high-poly, [lows])."""
    his, lows = [], []
    for i, (sd, size, loc, rot, hs, ls, cuts) in enumerate(spec):
        h = rock('hi', sd, size, loc, sub=hs, cuts=cuts, flat=0.12, rot=rot, depth=(0.3, 0.75))
        C.displace(h, 0.003 if hs > 5 else 0.001, 28, seed + i)
        C.displace(h, 0.0008, 90, seed + 50)
        his.append(h)
        lows.append(rock('lo', sd, size, loc, sub=ls, cuts=cuts, flat=0.12, rot=rot, depth=(0.3, 0.75)))
    hi = C.join(his, 'hi-rock')
    C.smooth(hi, 50)
    hi.data.materials.append(stone_mat(name + '-stone', pal, bump=bump, seed=float(seed), **kw))
    return hi, lows


def outcrop(name='cave-outcrop'):
    """Rock standing out of the cave wall: three leaning fins of slate and what has fallen from them."""
    spec = [(11, (0.3, 0.26, 0.95), (0.0, 0.05, 0.0), 0.3, 7, 3, 9), (12, (0.24, 0.2, 0.62), (-0.17, -0.02, 0.0), -0.5, 7, 3, 9),
            (13, (0.22, 0.2, 0.44), (0.18, -0.04, 0.0), 0.9, 6, 3, 8), (14, (0.16, 0.12, 0.12), (0.05, -0.16, 0.0), 0.2, 5, 2, 7),
            (15, (0.1, 0.08, 0.07), (-0.2, -0.17, 0.0), 1.2, 5, 1, 7), (16, (0.08, 0.07, 0.05), (0.24, -0.17, 0.0), 2.0, 5, 1, 7)]
    hi, lows = _stones(spec, SLATE, name, 3, moss=0.5, dirt=0.15, cracks=1.2, lichen=0.4, strata=1.0)
    C.finish_prop(name, [hi], C.join(lows, name), uv='smart', cage=0.02, ray=0.05, ao=0.95, ao_dist=0.3, sharp=45, fix=False)


def rubble(name='cave-rubble'):
    """A spread of fallen stone to pick a way across: fist- and head-sized pieces in dirt."""
    rng = np.random.default_rng(9)
    spec = []
    for k in range(22):
        s_ = rng.uniform(0.05, 0.15)
        spec.append((30 + k, (s_ * 1.3, s_, s_ * rng.uniform(0.5, 0.8)), (rng.uniform(-0.34, 0.34), rng.uniform(-0.25, 0.25), 0.0), rng.uniform(0, 3),
                     6 if s_ > 0.1 else 5, 2 if s_ > 0.1 else 1, 8))
    hi, lows = _stones(spec, SLATE, name, 5, moss=0.2, dirt=0.3, cracks=1.0, lichen=0.2)
    oval = lambda a, z, r: r * 0.31 / math.hypot(0.31 * math.cos(a), 0.42 * math.sin(a)) * (1 + 0.07 * math.sin(3 * a + 1))
    grit = C.lathe('hi-grit', [(0.0005, 0.03), (0.15, 0.028), (0.3, 0.014), (0.38, 0.005), (0.42, 0.0005)], 96, rfun=oval)
    C.subsurf(grit, 2)
    C.displace(grit, 0.006, 35, 2, axis=(0, 0, 1))
    C.displace(grit, 0.002, 140, 3, axis=(0, 0, 1))
    C.smooth(face_up(grit), 80)
    nb = C.NB(name + '-grit')
    g1 = nb.noise(nb.co(1), 60, 5, 0.7)
    cm = nb.mr(nb.voronoi(nb.co(1), 90, 'F1'), 0.0, 0.25, 1, 0)
    col = nb.mix(nb.math('MULTIPLY', cm, 0.45), nb.ramp(g1, [(0.3, (0.0012, 0.0012, 0.0013)), (0.55, (0.0032, 0.0031, 0.0032)), (0.8, (0.008, 0.0078, 0.0078))]),
                 (0.018, 0.0185, 0.02))
    grit.data.materials.append(nb.finish(col, 0.97, nb.math('ADD', nb.math('MULTIPLY', g1, 0.002), nb.math('MULTIPLY', cm, 0.003)), bump=2.5))
    lows.append(face_up(C.lathe('lo-grit', [(0.0005, 0.03), (0.3, 0.014), (0.42, 0.0005)], 14, rfun=oval)))
    C.finish_prop(name, [hi, grit], C.join(lows, name), uv='smart', cage=0.02, ray=0.05, ao=0.95, ao_dist=0.25, sharp=45, fix=False)


def _courses(W, H, D, seed, y=0.0, part=0, rows=6):
    """A panel of fitted stone blocks W x H: (high-poly blocks, lows marked as `part`)."""
    rng = np.random.default_rng(seed)
    his, lows = [], []
    hs = np.full(rows, H / rows) * rng.uniform(0.85, 1.15, rows)
    hs *= H / hs.sum()
    z = 0.0
    for r in range(rows):
        n = 2 if r % 2 == 0 else 3
        ws = rng.uniform(0.7, 1.3, n)
        ws *= W / ws.sum()
        x = -W / 2
        for w in ws:
            size = (w - 0.006, D - rng.uniform(0, 0.012), hs[r] - 0.006)
            loc = (x + w / 2, y, z + hs[r] / 2)
            his.append(block(size, loc, seed * 20 + len(his), edge=0.02, bev=0.007))
            l = low_box(size, loc, chamfer=0.006)
            C.part_id(l, part)
            lows.append(l)
            x += w
        z += hs[r]
    return his, lows


def secret_door(name='secret-door'):
    """A piece of wall that is a door: coursed blocks on a hidden frame, a hand's breadth of dark
    all round where it does not quite meet the rock. The door is a separate part hung on one side."""
    W, H, D = 0.93, 2.07, 0.15
    his, lows = [], []
    for sx in (-1, 1):                                                   # rough-cut jambs and head
        size, loc = (0.07, D + 0.03, H), (sx * (W / 2 - 0.035), 0.0, H / 2)
        his.append(block(size, loc, 40 + sx, edge=0.03, bev=0.01, amp=1.5))
        l = low_box(size, loc, chamfer=0.008)
        C.part_id(l, 0)
        lows.append(l)
    size, loc = (W - 0.14, D + 0.03, 0.08), (0, 0, H - 0.04)
    his.append(block(size, loc, 44, edge=0.03, bev=0.01, amp=1.5))
    l = low_box(size, loc, chamfer=0.008)
    C.part_id(l, 0)
    lows.append(l)
    dh, dl = _courses(W - 0.14 - 0.03, H - 0.08 - 0.02, D - 0.03, 7, y=-0.01, part=1)
    hi = C.join(his + dh, 'hi-door')
    chip(hi, [((0.2, -0.08, 1.2), 0.07, 0.016), ((-0.3, -0.08, 0.4), 0.06, 0.014)], 3)
    hi.data.materials.append(stone_mat(name + '-stone', BASALT, bump=3.0, seed=13.0, moss=0.6, dirt=0.3, cracks=1.0, lichen=0.4))
    low = C.join(lows + dl, name)
    C.finish_prop(name, [hi], low, uv='smart', cage=0.03, ray=0.06, ao=0.92, ao_dist=0.2, sharp=40, fix=False,
                  parts={'frame': (0, (0, 0, 0)), 'door': (1, (-(W - 0.17) / 2, -0.01, 0.0))})


def pull(name='shortcut-lever'):
    """What opens the secret door: an iron ring on a short chain let into a stone boss. The chain
    and ring are a separate part that is pulled down."""
    from monsters import chain, iron_mat
    boss = block((0.2, 0.09, 0.2), (0, 0.045, 0.39), 5, edge=0.008, bev=0.012)
    chip(boss, [((0.1, 0.0, 0.49), 0.05, 0.014)], 2)
    boss.data.materials.append(stone_mat(name + '-stone', BASALT, bump=3.0, seed=17.0, moss=0.3, dirt=0.3, cracks=0.8, lichen=0.2))
    lb = low_box((0.2, 0.09, 0.2), (0, 0.045, 0.39), chamfer=0.01)
    C.part_id(lb, 0)
    iron = iron_mat(name + '-iron', 3.0)
    eye = [C.torus('eye', 0.022, 0.006, (0, -0.012, 0.33), (0, R(90), 0), major=mj, minor=mn) for mj, mn in ((32, 10), (8, 4))]
    for o in eye:
        C.apply_tf(o)
    C.part_id(eye[1], 0)
    links = chain((0, -0.012, 0.325), 4, R=0.018, r=0.005)
    ring = [C.torus('ring', 0.05, 0.008, (0, -0.012, 0.325 - 4 * 0.036 - 0.052), (R(90), 0, 0), major=mj, minor=mn) for mj, mn in ((48, 12), (12, 4))]
    for o in ring:
        C.apply_tf(o)
    hi_fe = C.join([eye[0], ring[0]] + [l[0] for l in links], 'hi-iron')
    C.displace(hi_fe, 0.0005, 70, 3)
    C.smooth(hi_fe, 60)
    hi_fe.data.materials.append(iron)
    lo_pull = C.join([ring[1]] + [l[1] for l in links], 'lo-pull')
    C.part_id(lo_pull, 1)
    low = C.join([lb, eye[1], lo_pull], name)
    C.finish_prop(name, [boss, hi_fe], low, uv='smart', cage=0.006, ray=0.016, ao=0.9, ao_dist=0.08, sharp=40, fix=False,
                  parts={'boss': (0, (0, 0, 0)), 'pull': (1, (0, -0.012, 0.33))})


def sliding_slab(name='sliding-slab'):
    """Burial-chamber door: one great slab with a sunk panel and a lifting ring, running in grooved
    jambs under a lintel. The slab is a separate part (origin at the middle of its foot)."""
    W, H, D = 0.93, 2.07, 0.2
    his, lows = [], []

    def stone(size, loc, seed, part, amp=1.0):
        his.append(block(size, loc, seed, edge=0.03, bev=0.008, amp=amp))     # coarse: these stones are up to 2 m long and a fine mesh makes a 400 MB file
        l = low_box(size, loc, chamfer=0.007)
        C.part_id(l, part)
        lows.append(l)
    for sx in (-1, 1):
        stone((0.11, D, H - 0.16), (sx * (W / 2 - 0.055), 0, (H - 0.16) / 2), 50 + sx, 0)
    stone((W, D + 0.03, 0.16), (0, 0, H - 0.08), 53, 0)
    stone((W - 0.22, 0.05, 0.03), (0, 0, 0.015), 54, 0)                           # worn sill
    sw, sh_ = W - 0.19, H - 0.2
    stone((sw, 0.09, sh_), (0, 0.0, 0.03 + sh_ / 2), 60, 1, amp=0.8)               # the slab
    stone((sw - 0.16, 0.012, 0.06), (0, -0.05, 1.5), 61, 1)                        # raised bands
    stone((sw - 0.16, 0.012, 0.06), (0, -0.05, 0.6), 62, 1)
    hi = C.join(his, 'hi-stone')
    chip(hi, [((sw / 2, -0.045, 0.9), 0.08, 0.018), ((-sw / 2, -0.045, 0.3), 0.07, 0.016), ((0.1, -0.045, 1.85), 0.05, 0.012)], 5)
    hi.data.materials.append(stone_mat(name + '-stone', LIME, bump=3.0, seed=21.0, moss=0.4, dirt=0.35, cracks=1.1, lichen=0.4))
    ring = [C.torus('ring', 0.055, 0.009, (0, -0.058, 1.0), (R(90), 0, 0), major=mj, minor=mn) for mj, mn in ((48, 12), (12, 4))]
    stp = [C.sweep('staple', [(0, -0.04, 1.06), (0, -0.07, 1.06)], 0.012, sd) for sd in (12, 5)]
    for o in ring:
        C.apply_tf(o)
    fe = C.join([ring[0], stp[0]], 'hi-iron')
    C.smooth(fe, 60)
    fe.data.materials.append(steel_mat(name + '-iron', 4.0, 0.85))
    lf = C.join([ring[1], stp[1]], 'lo-iron')
    C.part_id(lf, 1)
    low = C.join(lows + [lf], name)
    C.finish_prop(name, [hi, fe], low, uv='smart', cage=0.03, ray=0.06, ao=0.92, ao_dist=0.2, sharp=40, fix=False,
                  parts={'frame': (0, (0, 0, 0)), 'slab': (1, (0, 0, 0.03))})


def plaque(name='route-plaque'):
    """Blank stone tablet for a wall, a moulded border round a dressed field; the game draws the
    sign on it."""
    W, H = 0.42, 0.3
    his = [block((W, 0.04, H), (0, 0.02, H / 2), 3, edge=0.012, bev=0.006)]
    for (sx, sz, w, h) in ((0, 1, W - 0.02, 0.03), (0, -1, W - 0.02, 0.03), (1, 0, 0.03, H - 0.02), (-1, 0, 0.03, H - 0.02)):
        his.append(block((w, 0.014, h), (sx * (W / 2 - 0.025), -0.005, H / 2 + sz * (H / 2 - 0.025)), 5 + len(his), edge=0.012, bev=0.005))
    hi = C.join(his, 'hi-plaque')
    chip(hi, [((W / 2, -0.005, H), 0.05, 0.014), ((-W / 2, 0.0, 0.03), 0.04, 0.012)], 4)
    hi.data.materials.append(stone_mat(name + '-stone', LIME, bump=2.5, seed=27.0, moss=0.3, dirt=0.3, cracks=0.9, lichen=0.5))
    low = low_box((W, 0.045, H), (0, 0.0175, H / 2), chamfer=0.008)
    low.name = name
    C.finish_prop(name, [hi], low, uv='smart', cage=0.02, ray=0.04, ao=0.9, ao_dist=0.08, sharp=40, fix=False)


BUILD = {'cave-outcrop': outcrop, 'cave-rubble': rubble, 'secret-door': secret_door, 'shortcut-lever': pull, 'sliding-slab': sliding_slab,
         'route-plaque': plaque}

if __name__ == '__main__':
    for nm in C.arg():
        C.reset()
        BUILD[nm]()
