"""Flooded Cistern set: raised iron walkway (straight, corner, end), railing, stone steps, pump,
water gauge, intake grate, drain outlet, sluice gate, wet stone arch.
Usage: blender -b --python props_j.py -- <name> ..."""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import bpy
import ctlib as C
from props_d import block, low_box, stone_mat, chip
from props_e import Metal
from props_h import arch

R = math.radians
TAR = (0.004, 0.0045, 0.005)                 # black bitumen paint, mostly rust by now
WET = ((0.0028, 0.0034, 0.0034), (0.0075, 0.0088, 0.0085), (0.016, 0.0185, 0.0175))     # stone that never dries
DECK = 0.4                                   # height of the walkway above the floor


def iron(name, seed):
    return Metal(name, seed=seed, paint=TAR, chips=0.9, rust=0.95, grime=0.3, size=1.5, foot=0.45)


def _deck(m, L, Wd, x0=0.0, y0=0.0, legs=True, part=0):
    """Grating deck L x Wd with an angle-iron frame; its top is at DECK."""
    m.plate((L, Wd, 0.012), (x0, y0, DECK - 0.03), part=part, lo=False, layer='dark')           # the dark under the bars
    for sy in (-1, 1):
        m.plate((L, 0.035, 0.05), (x0, y0 + sy * (Wd / 2 - 0.0175), DECK - 0.025), part=part, bev=0.003)
    for sx in (-1, 1):
        m.plate((0.035, Wd - 0.07, 0.05), (x0 + sx * (L / 2 - 0.0175), y0, DECK - 0.025), part=part, bev=0.003)
    nb_ = int(round((Wd - 0.07) / 0.034))
    for k in range(nb_):                                                                         # bearing bars
        y = y0 - (Wd - 0.07) / 2 + (Wd - 0.07) * (k + 0.5) / nb_
        m.plate((L - 0.07, 0.007, 0.028), (x0, y, DECK - 0.014), part=part, lo=False, bev=0.001)
    for k in range(int(L / 0.1)):                                                                # cross rods
        x = x0 - L / 2 + 0.05 + 0.1 * k
        m.rod([(x, y0 - Wd / 2 + 0.035, DECK - 0.006), (x, y0 + Wd / 2 - 0.035, DECK - 0.006)], 0.004, part=part, lo=0, layer='paint', sides=8)
    lo = C.box('lo-grating', (L - 0.07, Wd - 0.07, 0.03), (x0, y0, DECK - 0.015))
    m._lo(lo, part)
    if legs:
        for sx in (-1, 1):
            for sy in (-1, 1):
                lx, ly = x0 + sx * (L / 2 - 0.03), y0 + sy * (Wd / 2 - 0.03)
                m.plate((0.045, 0.045, DECK - 0.05), (lx, ly, (DECK - 0.05) / 2), part=part, bev=0.004)
                m.plate((0.1, 0.1, 0.01), (lx, ly, 0.005), part=part, lo=False)
            m.rod([(x0 + sx * (L / 2 - 0.03), y0 - Wd / 2 + 0.03, 0.08), (x0 + sx * (L / 2 - 0.03), y0 + Wd / 2 - 0.03, DECK - 0.07)], 0.008, part=part, lo=4,
                  layer='paint', flat=2.0)                                                       # brace


def walkway(name='walkway-straight'):
    """One metre of raised grating on four legs, 0.8 m wide."""
    m = iron(name, 71)
    _deck(m, 1.0, 0.8)
    m.finish(cage=0.01, ray=0.025, ao_dist=0.15)


def walkway_corner(name='walkway-corner'):
    """Square of the same walkway for a turn or a landing."""
    m = iron(name, 72)
    _deck(m, 0.8, 0.8)
    m.finish(cage=0.01, ray=0.025, ao_dist=0.15)


def walkway_end(name='walkway-end'):
    """Where the walkway meets a landing: half a deck and two open treads down to the floor."""
    m = iron(name, 73)
    _deck(m, 0.5, 0.8, x0=-0.25)
    for k, (x, z) in enumerate(((0.12, DECK * 2 / 3), (0.36, DECK / 3))):                        # two treads of the same grating
        m.plate((0.2, 0.74, 0.008), (x, 0, z - 0.026), lo=False, layer='dark')
        for sx in (-1, 1):
            m.plate((0.02, 0.78, 0.035), (x + sx * 0.1, 0, z - 0.0175), lo=False, bev=0.002)
        for i in range(22):
            m.plate((0.18, 0.006, 0.026), (x, -0.36 + 0.72 * i / 21, z - 0.013), lo=False, bev=0.001)
        m._lo(C.box('lo-tread', (0.22, 0.78, 0.035), (x, 0, z - 0.0175)), 0)
    for sy in (-1, 1):                                                                           # stringers
        m.rod([(0.0, sy * 0.39, DECK - 0.03), (0.5, sy * 0.39, 0.02)], 0.018, lo=4, layer='paint', flat=0.35)
    m.finish(cage=0.01, ray=0.025, ao_dist=0.15)


def railing(name='walkway-railing'):
    """One metre of pipe railing with a kick plate, to bolt along the edge of the walkway."""
    m = iron(name, 74)
    for x in (-0.46, 0.46):
        m.rod([(x, 0, 0.0), (x, 0, 0.95)], 0.017, lo=6)
        m.plate((0.07, 0.07, 0.008), (x, 0, 0.004), lo=False)
        m.hi['paint'].append(C.uvsphere('cap', 0.021, (x, 0, 0.95), segs=16, rings=8))
    for z in (0.95, 0.5):
        m.rod([(-0.5, 0, z), (0.5, 0, z)], 0.015, lo=6)
    m.plate((1.0, 0.006, 0.1), (0, 0, 0.06), bev=0.002)
    m.finish(cage=0.008, ray=0.02, ao_dist=0.1)


def steps(name='stone-steps'):
    """Two worn stone steps down into the water, 0.8 m wide."""
    his = [block((0.8, 0.6, 0.2), (0, 0.0, 0.1), 3, edge=0.02, bev=0.012, amp=1.3), block((0.8, 0.3, 0.2), (0, 0.15, 0.3), 5, edge=0.02, bev=0.012, amp=1.3)]
    hi = C.join(his, 'hi-steps')

    from props_d import co_get, co_set                                                           # hollowed where feet go: pressed straight
    p, n = co_get(hi), co_get(hi, 'normal')                                                      # down, or the nosing folds over itself
    p[:, 2] -= 0.005 * np.exp(-(p[:, 0] / 0.22) ** 2) * np.clip((n[:, 2] - 0.3) / 0.6, 0, 1) ** 2
    co_set(hi, p)
    chip(hi, [((0.4, -0.3, 0.2), 0.07, 0.009), ((-0.4, 0.0, 0.4), 0.06, 0.008)], 3)
    hi.data.materials.append(stone_mat(name + '-stone', WET, bump=3.0, seed=31.0, moss=0.9, dirt=0.4, cracks=1.0, lichen=0.2))
    low = C.join([low_box((0.8, 0.6, 0.2), (0, 0.0, 0.1), chamfer=0), low_box((0.8, 0.3, 0.2), (0, 0.15, 0.3), chamfer=0)], name)     # no chamfer strips: they bake as dark dashes
    C.finish_prop(name, [hi], low, uv='smart', cage=0.035, ray=0.07, ao=0.85, ao_dist=0.2, sharp=40, fix=False)


def pump(name='cistern-pump'):
    """Stationary pump: a cast barrel on a bed plate, flanged suction and delivery pipes, a
    pressure gauge, and a big spoked handwheel on the side (separate part)."""
    m = iron(name, 75)
    m.plate((0.56, 0.44, 0.05), (0, 0, 0.025), bev=0.006)                                        # bed
    for sx in (-1, 1):
        for sy in (-1, 1):
            m.bolt((sx * 0.24, sy * 0.18, 0.05), (0, 0, 1), 0.013, 0.012)
    for hi_ in (True, False):
        b = C.lathe('barrel', [(0.0005, 0.05), (0.15, 0.05), (0.15, 0.09), (0.13, 0.1), (0.13, 0.58), (0.15, 0.59), (0.15, 0.63), (0.12, 0.68), (0.05, 0.74), (0.0005, 0.75)],
                    48 if hi_ else 14)
        C.fix_normals(b)
        if hi_:
            C.smooth(b, 50)
            m.hi['paint'].append(b)
        else:
            m._lo(b, 0)
    for z in (0.2, 0.34, 0.48):
        m.hi['paint'].append(C.torus('band', 0.131, 0.007, (0, 0, z), major=48, minor=8))
    for k in range(10):
        a = 2 * math.pi * k / 10
        m.bolt((0.14 * math.cos(a), 0.14 * math.sin(a), 0.63), (0, 0, 1), 0.009, 0.01)
    m.rod([(-0.12, 0, 0.2), (-0.3, 0, 0.2), (-0.3, 0, 0.0)], 0.05, lo=8)                         # suction, down into the floor
    m.rod([(-0.2, 0, 0.2), (-0.215, 0, 0.2)], 0.075, lo=10)
    m.rod([(0, 0.12, 0.45), (0, 0.24, 0.45)], 0.045, lo=8)                                       # delivery, into the wall
    m.rod([(0, 0.2, 0.45), (0, 0.215, 0.45)], 0.07, lo=10)
    m.rod([(0.03, -0.05, 0.72), (0.03, -0.05, 0.84)], 0.008, lo=4, layer='brass')                # gauge
    m.rod([(0.03, -0.06, 0.88), (0.03, -0.03, 0.88)], 0.045, lo=10, layer='brass', sides=28)
    m.plate((0.07, 0.003, 0.07), (0.03, -0.0615, 0.88), lo=False, layer='white', bev=0.03)
    m.plate((0.004, 0.002, 0.03), (0.036, -0.0635, 0.89), (0, R(-35), 0), lo=False, layer='dark')
    cx, cz = 0.19, 0.38                                                                          # handwheel on the right
    m.rod([(0.12, 0, cz), (0.22, 0, cz)], 0.022, lo=6, layer='steel')
    wheel = [C.torus('wheel', 0.17, 0.014, (cx + 0.02, 0, cz), (0, R(90), 0), major=mj, minor=mn) for mj, mn in ((56, 12), (14, 5))]
    for o in wheel:
        C.apply_tf(o)
    m.add(wheel[0], wheel[1], part=1)
    for k in range(5):
        a = 2 * math.pi * k / 5
        m.rod([(cx + 0.02, 0, cz), (cx + 0.02, 0.165 * math.cos(a), cz + 0.165 * math.sin(a))], 0.009, part=1, lo=4)
    m.rod([(cx + 0.0, 0, cz), (cx + 0.045, 0, cz)], 0.035, part=1, lo=8)
    m.rod([(cx + 0.02, 0.0, cz + 0.17), (cx + 0.1, 0.0, cz + 0.17)], 0.012, part=1, lo=5, layer='black')    # spinner knob
    m.finish(cage=0.01, ray=0.025, ao_dist=0.2, parts={'body': (0, (0, 0, 0)), 'wheel': (1, (cx + 0.02, 0, cz))})


def gauge(name='water-gauge'):
    """Water-level gauge for the wall: a slotted iron board, a glass tube in brass cocks, cast
    ticks for the scale (the game draws any numbers) and a float that rides in the tube (separate
    part)."""
    m = iron(name, 76)
    m.plate((0.16, 0.012, 0.9), (0, 0.03, 0.45), bev=0.003)
    for z in (0.04, 0.86):
        m.bolt((0, 0.024, z), (0, -1, 0), 0.009, 0.006)
    for k in range(17):                                                                          # scale
        z = 0.1 + 0.044 * k
        m.plate((0.05 if k % 4 == 0 else 0.028, 0.004, 0.005), (-0.045 + (0.011 if k % 4 else 0.0), 0.023, z), lo=False, layer='brass', bev=0.001)
    m.rod([(0.035, 0, 0.08), (0.035, 0, 0.82)], 0.012, lo=6, layer='black', sides=20)             # the tube, dark with slime
    for z in (0.07, 0.83):
        m.rod([(0.035, 0.03, z), (0.035, -0.004, z)], 0.016, lo=6, layer='brass')
        m.rod([(0.035, -0.004, z - 0.02), (0.035, -0.004, z + 0.02)], 0.018, lo=6, layer='brass')
    m.rod([(0.035, -0.014, 0.36), (0.035, -0.014, 0.4)], 0.009, part=1, lo=5, layer='brass')      # float marker on the front of the tube
    m.plate((0.05, 0.003, 0.008), (0.035, -0.0155, 0.38), part=1, lo=True, layer='brass', bev=0.001)
    m.finish(minor=lambda c, n: n.y > 0.7, cage=0.006, ray=0.016, ao_dist=0.08, parts={'board': (0, (0, 0, 0)), 'float': (1, (0.035, -0.014, 0.38))})


def grate(name='intake-grate'):
    """Intake grate: heavy flat bars in a bolted frame over a black opening, hung with weed."""
    m = iron(name, 77)
    S = 0.5
    m.plate((S - 0.06, 0.02, S - 0.06), (0, 0.02, S / 2), lo=False, layer='dark')
    for (sx, sz, w, h) in ((0, 1, S, 0.05), (0, -1, S, 0.05), (1, 0, 0.05, S), (-1, 0, 0.05, S)):
        m.plate((w, 0.03, h), (sx * (S / 2 - 0.025), 0, S / 2 + sz * (S / 2 - 0.025)), bev=0.003)
    for k in range(7):
        x = -0.18 + 0.06 * k
        m.plate((0.014, 0.04, S - 0.08), (x, 0.0, S / 2), (0, 0, R(18)), lo=False, bev=0.002)
    lo = C.box('lo-bars', (S - 0.08, 0.012, S - 0.08), (0, 0, S / 2))
    m._lo(lo, 0)
    for sx in (-1, 1):
        for sz in (-1, 1):
            m.bolt((sx * (S / 2 - 0.025), -0.015, S / 2 + sz * (S / 2 - 0.025)), (0, -1, 0), 0.011, 0.008)
    m.finish(minor=lambda c, n: n.y > 0.7, cage=0.01, ray=0.025, ao_dist=0.12)


def drain(name='drain-outlet'):
    """Drain outlet: the flanged mouth of a cast pipe standing out of the wall, black inside."""
    m = iron(name, 78)
    zc = 0.2
    prof = [(0.16, -0.2), (0.16, 0.02), (0.2, 0.02), (0.2, 0.05), (0.135, 0.05), (0.128, -0.16), (0.0005, -0.16)]      # a real bore, a hand and a half deep
    for hi_ in (True, False):
        b = C.lathe('pipe', prof, 48 if hi_ else 16)
        C.fix_normals(b)
        b.rotation_euler = (R(90), 0, 0)
        b.location = (0, 0, zc)
        C.apply_tf(b)
        if hi_:
            C.smooth(b, 50)
            m.hi['paint'].append(b)
        else:
            m._lo(b, 0)
    end = C.uvsphere('end', 0.126, (0, 0.155, zc), (1, 0.05, 1), segs=32, rings=10)          # blackness at the bottom of it
    C.apply_tf(end)
    m.hi['dark'].append(end)
    for k in range(8):
        a = 2 * math.pi * k / 8
        m.bolt((0.18 * math.cos(a), -0.05, zc + 0.18 * math.sin(a)), (0, -1, 0), 0.012, 0.01)
    m.plate((0.44, 0.012, 0.44), (0, 0.194, zc), bev=0.003)                                      # wall plate
    m.finish(minor=lambda c, n: n.y > 0.7 and c.y > 0.19, cage=0.012, ray=0.03, ao_dist=0.15)


def sluice(name='sluice-gate'):
    """Sluice gate: a riveted plate sliding between two channel posts, raised by a screw through
    the head beam with a handwheel on top. The gate plate is a separate part (origin at its foot)."""
    W, H = 0.93, 2.07
    m = iron(name, 79)
    for sx in (-1, 1):
        m.plate((0.09, 0.14, H - 0.3), (sx * (W / 2 - 0.045), 0, (H - 0.3) / 2), bev=0.004)
        m.plate((0.02, 0.04, H - 0.32), (sx * (W / 2 - 0.1), -0.05, (H - 0.3) / 2), lo=False, bev=0.002)
    m.plate((W, 0.16, 0.12), (0, 0, H - 0.36), bev=0.005)                                        # head beam
    m.rod([(0, 0, H - 0.3), (0, 0, H - 0.04)], 0.018, lo=6, layer='steel')                        # screw
    for k in range(9):
        m.hi['steel'].append(C.torus('thread', 0.019, 0.004, (0, 0, H - 0.28 + 0.026 * k), major=24, minor=6))
    wh = [C.torus('wheel', 0.13, 0.012, (0, 0, H - 0.03), major=mj, minor=mn) for mj, mn in ((48, 10), (12, 4))]
    m.add(wh[0], wh[1])
    for k in range(4):
        a = k * math.pi / 2
        m.rod([(0, 0, H - 0.03), (0.125 * math.cos(a), 0.125 * math.sin(a), H - 0.03)], 0.008, lo=4)
    gw, gh = W - 0.2, 1.25
    m.plate((gw, 0.02, gh), (0, 0.0, gh / 2), part=1, fine=0.02, bev=0.003)                       # the gate
    for z in (0.12, gh / 2, gh - 0.12):
        m.plate((gw, 0.035, 0.06), (0, -0.02, z), part=1, bev=0.003)
        for x in np.linspace(-gw / 2 + 0.05, gw / 2 - 0.05, 8):
            m.rivet((x, -0.039, z), (0, 1, 0), 0.009)
    m.rod([(0, -0.01, gh), (0, -0.01, H - 0.42)], 0.016, part=1, lo=6, layer='steel')             # lifting rod
    m.finish(cage=0.012, ray=0.03, ao_dist=0.25, parts={'frame': (0, (0, 0, 0)), 'gate': (1, (0, 0, 0))})


BUILD = {'walkway-straight': walkway, 'walkway-corner': walkway_corner, 'walkway-end': walkway_end, 'walkway-railing': railing, 'stone-steps': steps,
         'cistern-pump': pump, 'water-gauge': gauge, 'intake-grate': grate, 'drain-outlet': drain, 'sluice-gate': sluice,
         'cistern-arch': lambda: arch('cistern-arch', WET, False, 9)}

if __name__ == '__main__':
    for nm in C.arg():
        C.reset()
        BUILD[nm]()
