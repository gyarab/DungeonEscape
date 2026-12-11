"""Iron Foundry set: furnace, lift platform, puddle, inspection mirror, transfer gate, bootprints.
Usage: blender -b --python props_m.py -- <name> ..."""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import bpy
import ctlib as C
from props_d import face_up
from props_e import Metal, PLANT_GREY

R = math.radians
SOOT = (0.0032, 0.003, 0.003)


def furnace(name='foundry-furnace'):
    """Furnace: an iron-cased stack on a plinth, banded and riveted, a fire door standing open on
    the glow inside, an ash door below and a flue going up through the roof. The fire door is a
    separate part; the fire has an emissive map."""
    m = Metal(name, seed=111, paint=SOOT, chips=0.9, rust=0.9, grime=0.3, size=1.6, foot=0.3)
    W, D, H = 0.86, 0.66, 1.5
    m.plate((W + 0.06, D + 0.06, 0.12), (0, 0, 0.06), bev=0.01)                                  # plinth
    m.plate((W, D, H - 0.12), (0, 0, 0.12 + (H - 0.12) / 2), bev=0.008)
    yf = -D / 2
    for z in (0.3, 0.95, 1.4):                                                                   # bands
        m.plate((W + 0.012, D + 0.012, 0.06), (0, 0, z), lo=False, bev=0.003)
        for x in np.linspace(-W / 2 + 0.05, W / 2 - 0.05, 9):
            m.rivet((x, yf - 0.007, z), (0, 1, 0), 0.01)
    # the fire: everything sits in front of the casing's own face, or the bake would only ever see the casing
    m.plate((0.4, 0.004, 0.34), (0, yf - 0.003, 0.66), lo=False, layer='dark')                    # the back of the fire hole
    rng = np.random.default_rng(5)
    for k in range(22):                                                                          # a bed of coals
        c_ = C.uvsphere('coal', rng.uniform(0.022, 0.04), (rng.uniform(-0.15, 0.15), yf - 0.014, 0.535 + rng.uniform(0, 0.08) + 0.06 * (k % 3 == 0)),
                        (1, 0.3, rng.uniform(0.6, 0.9)), segs=10, rings=6)
        C.apply_tf(c_)
        m.hi['glow'].append(c_)
    for k in range(6):                                                                           # grate bars in front of them
        m.rod([(-0.15 + 0.06 * k, yf - 0.027, 0.52), (-0.15 + 0.06 * k, yf - 0.027, 0.63)], 0.007, lo=0, layer='steel', sides=8)
    for (sx, sz, w_, h_) in ((0, 1, 0.44, 0.04), (0, -1, 0.44, 0.04), (1, 0, 0.04, 0.38), (-1, 0, 0.04, 0.38)):                   # door frame
        m.plate((w_, 0.04, h_), (sx * 0.2, yf - 0.016, 0.66 + sz * 0.17), lo=False, bev=0.005)
    lo_fire = C.box('lo-fire', (0.44, 0.004, 0.38), (0, yf - 0.034, 0.66))
    m._lo(lo_fire, 0)
    piv = (-0.22, yf - 0.03, 0.66)                                                               # door, swung open to the left
    a = R(110)
    c, s_ = math.cos(a), math.sin(a)
    dc = (piv[0] + 0.19 * c, piv[1] - 0.19 * s_, 0.66)
    m.plate((0.38, 0.035, 0.32), dc, (0, 0, -a), part=1, bev=0.006)
    m.plate((0.3, 0.045, 0.24), dc, (0, 0, -a), part=1, lo=False, bev=0.006)
    m.rod([(dc[0] + 0.13 * c - 0.03 * s_, dc[1] - 0.13 * s_ - 0.03 * c, 0.62), (dc[0] + 0.13 * c - 0.03 * s_, dc[1] - 0.13 * s_ - 0.03 * c, 0.7)], 0.009, part=1, lo=4,
          layer='steel')
    for z in (0.56, 0.76):
        m.rod([(piv[0], piv[1], z - 0.03), (piv[0], piv[1], z + 0.03)], 0.013, lo=5, layer='steel')
    m.plate((0.3, 0.02, 0.14), (0, yf - 0.01, 0.24), lo=False, bev=0.004)                        # ash door
    m.plate((0.2, 0.006, 0.02), (0, yf - 0.022, 0.21), lo=False, layer='dark')
    m.rod([(0.2, 0, H), (0.2, 0, 2.07)], 0.13, lo=10, sides=40)                                  # flue
    m.rod([(0.2, 0, H), (0.2, 0, H + 0.03)], 0.16, lo=10, sides=40)
    m.hi['paint'].append(C.torus('joint', 0.131, 0.008, (0.2, 0, 1.8), major=40, minor=8))
    m.rod([(0.38, -0.05, 1.75), (0.5, -0.05, 1.75), (0.5, -0.05, 1.6)], 0.008, lo=4, layer='steel')      # damper
    m.glow = (1.0, 0.33, 0.05)
    m.finish(minor=lambda c, n: n.y > 0.7 and c.y > D / 2 - 0.002, cage=0.014, ray=0.13, ao_dist=0.25, parts={'body': (0, (0, 0, 0)), 'door': (1, piv)})     # a long ray: the coals lie deep in the fire hole


def lift(name='foundry-lift'):
    """Goods lift: a chequer-plate platform with a toe board, hung by four rods from a head frame
    on two posts, wound by a crank on the right-hand post. Parts: frame, platform (origin at the
    middle of its underside), crank."""
    m = Metal(name, seed=113, paint=(0.0045, 0.005, 0.0055), chips=0.95, rust=0.95, grime=0.3, size=1.6, foot=0.3)
    S, H = 0.9, 2.07
    for sx in (-1, 1):
        m.plate((0.1, 0.11, H), (sx * (S / 2 - 0.05), 0.345, H / 2), bev=0.005)
        m.plate((0.14, 0.14, 0.012), (sx * (S / 2 - 0.03), 0.36, 0.006), lo=False)
    m.plate((S, 0.08, 0.08), (0, 0.36, H - 0.04), bev=0.004)
    m.plate((0.07, 0.56, 0.07), (0, 0.1, H - 0.045), bev=0.004)                                  # jib over the platform
    m.rod([(-0.04, -0.12, H - 0.11), (0.04, -0.12, H - 0.11)], 0.07, lo=10, layer='steel', sides=32)     # sheave
    pz = 0.25
    m.plate((0.78, 0.7, 0.02), (0, -0.04, pz), part=1, fine=0.03, bev=0.003)
    for i in range(8):
        for k in range(7):
            m.plate((0.04, 0.008, 0.004), (-0.3 + 0.086 * i, -0.33 + 0.096 * k, pz + 0.012), (0, 0, R(45 if (i + k) % 2 else -45)), part=1, lo=False, bev=0.001)
    for (sx, sy, w, d) in ((0, -1, 0.78, 0.012), (1, 0, 0.012, 0.7), (-1, 0, 0.012, 0.7)):
        m.plate((w, d, 0.09), (sx * 0.384, -0.04 + sy * 0.344, pz + 0.055), part=1, bev=0.002)
    for sx in (-1, 1):
        for sy in (-1, 1):
            m.rod([(sx * 0.36, -0.04 + sy * 0.32, pz + 0.01), (0, -0.12, H - 0.2)], 0.012, part=1, lo=4, layer='steel', sides=10)
    m.rod([(0, -0.12, H - 0.2), (0, -0.12, H - 0.12)], 0.016, part=1, lo=5, layer='steel')
    for sx in (-1, 1):                                                                           # side rails on the platform
        m.rod([(sx * 0.384, -0.38, pz + 0.1), (sx * 0.384, -0.38, pz + 0.75), (sx * 0.384, 0.3, pz + 0.75), (sx * 0.384, 0.3, pz + 0.1)], 0.014, part=1, lo=5)
    cx, cz = S / 2 - 0.03, 1.05                                                                  # winch
    m.rod([(cx - 0.05, 0.3, cz), (cx + 0.05, 0.3, cz)], 0.07, lo=10, layer='steel', sides=28)
    for k in range(6):                                                                           # cable wound on the drum
        m.hi['black'].append(C.torus('turn', 0.072, 0.007, (cx - 0.035 + 0.014 * k, 0.3, cz), (0, R(90), 0), major=28, minor=6))
    piv = (cx + 0.05, 0.3, cz)
    m.rod([piv, (cx + 0.07, 0.3, cz), (cx + 0.07, 0.3, cz - 0.24), (cx + 0.2, 0.3, cz - 0.24)], 0.014, part=2, lo=5, layer='steel')
    m.rod([(cx + 0.1, 0.3, cz - 0.24), (cx + 0.2, 0.3, cz - 0.24)], 0.022, part=2, lo=6, layer='black')
    m.finish(cage=0.01, ray=0.025, ao_dist=0.25, parts={'frame': (0, (0, 0, 0)), 'platform': (1, (0, -0.04, pz - 0.01)), 'crank': (2, piv)})


def puddle(name='puddle'):
    """Standing water on the floor: a thin lobed sheet, dark brown-green, slick, with a damp rim."""
    edge = lambda a, z, r: r / 0.3 * (0.25 + 0.035 * math.sin(2 * a + 1) + 0.03 * math.sin(3 * a + 2.2) + 0.012 * math.sin(7 * a)) * (1 + 0.3 * math.cos(a + 0.4) ** 2)
    hi = face_up(C.lathe('hi-puddle', [(0.0005, 0.004), (0.15, 0.004), (0.25, 0.0038), (0.285, 0.0025), (0.3, 0.0003)], 128, rfun=edge))
    C.subsurf(hi, 2)
    C.smooth(hi, 80)
    nb = C.NB(name + '-water')
    co = nb.co(1)
    x, y, z = nb.xyz()
    rim = nb.mr(z, 0.0034, 0.0015, 0, 1)                                                      # the damp edge, matt
    n = nb.noise(co, 6, 3, 0.5)
    col = nb.mix(rim, nb.scale((0.0055, 0.0062, 0.0042), nb.mr(n, 0.2, 0.8, 0.7, 1.3)), (0.0035, 0.003, 0.0025))
    ripple = nb.math('MULTIPLY', nb.noise(nb.vadd(co, nb.scale(nb.noise(co, 5, 2, 0.5, col=True), 0.2)), 26, 3, 0.5), 0.0012)
    hi.data.materials.append(nb.finish(col, nb.mixf(rim, 0.1, 0.8), ripple, bump=1.0))
    low = face_up(C.lathe(name, [(0.0005, 0.004), (0.25, 0.0038), (0.3, 0.0003)], 28, rfun=edge))
    C.finish_prop(name, [hi], low, uv='smart', cage=0.004, ray=0.012, ao=0.2, ao_dist=0.02, sharp=180, fix=False)


def mirror(name='inspection-mirror'):
    """Inspection mirror: a round glass in a brass rim on a jointed steel stem with a wooden grip."""
    m = Metal(name, seed=115, chips=0.3, rust=0.5, grime=0.0)
    tilt = R(35)
    c = np.array((0.0, -0.02, 0.2))
    nrm = np.array((0, -math.cos(tilt), math.sin(tilt)))
    rim = [C.torus('rim', 0.045, 0.006, tuple(c), (R(90) - tilt, 0, 0), major=mj, minor=mn) for mj, mn in ((48, 10), (24, 4))]
    for o in rim:
        C.apply_tf(o)
    m.add(rim[0], rim[1], layer='brass')
    gl = [C.uvsphere('glass', 0.044, tuple(c), (1, 0.06, 1), segs=sg, rings=rg) for sg, rg in ((32, 12), (24, 4))]
    for o in gl:
        o.rotation_euler = (-tilt, 0, 0)
        C.apply_tf(o)
    m.add(gl[0], gl[1], layer='mirror')
    m.rod([tuple(c - nrm * 0.008), tuple(c - nrm * 0.02), (0, 0.0, 0.13)], 0.004, lo=4, layer='steel')
    m.rod([(0, 0, 0.13), (0, 0, 0.125)], 0.008, lo=6, layer='brass')
    m.rod([(0, 0, 0.125), (0, 0, 0.0)], 0.011, lo=6, layer='black')
    m.finish(cage=0.003, ray=0.008, ao_dist=0.03)


def transfer_gate(name='transfer-gate'):
    """Transfer gate: a frame of channel iron with a gate of round bars that slides aside on an
    overhead track. The gate is a separate part (origin at the middle of its foot)."""
    W, H = 0.93, 2.07
    m = Metal(name, seed=117, paint=PLANT_GREY, chips=0.9, rust=0.9, grime=0.4, size=1.5, foot=0.3)
    for sx in (-1, 1):
        m.plate((0.07, 0.12, H - 0.1), (sx * (W / 2 - 0.035), 0, (H - 0.1) / 2), bev=0.004)
    m.plate((W, 0.14, 0.1), (0, 0, H - 0.05), bev=0.005)
    m.plate((W - 0.14, 0.05, 0.012), (0, 0, 0.006), layer='steel')                                # floor guide
    gw, gh = W - 0.16, H - 0.16
    for z in (0.05, gh / 2, gh - 0.03):
        m.plate((gw, 0.035, 0.05), (0, 0, 0.012 + z), part=1, bev=0.003)
    for k in range(8):
        x = -gw / 2 + 0.04 + (gw - 0.08) * k / 7
        m.rod([(x, 0, 0.03), (x, 0, gh)], 0.011, part=1, lo=5, layer='steel')
    for x in (-gw / 2 + 0.1, gw / 2 - 0.1):                                                       # hangers and rollers
        m.plate((0.03, 0.01, 0.08), (x, -0.03, gh + 0.03), part=1, lo=False, layer='steel')
        m.rod([(x, -0.05, gh + 0.07), (x, -0.02, gh + 0.07)], 0.03, part=1, lo=8, layer='steel', sides=24)
    m.plate((0.12, 0.06, 0.16), (gw / 2 - 0.09, -0.03, 1.0), part=1, bev=0.004)                   # lock box
    m.plate((0.012, 0.005, 0.03), (gw / 2 - 0.09, -0.062, 1.0), part=1, lo=False, layer='dark')
    m.finish(cage=0.01, ray=0.025, ao_dist=0.25, parts={'frame': (0, (0, 0, 0)), 'gate': (1, (0, 0, 0.012))})


def bootprints(name='bootprints'):
    """A pair of wet bootprints, one a pace ahead of the other: sole and heel of each, with the
    bars of the tread, as thin dark slick films."""
    def piece(cx, cy, rx, ry, rot, x, y, res, toe=0.0):
        f = lambda a, z, r: r * (1 + toe * max(math.sin(a), 0) ** 2)
        s_ = face_up(C.lathe('print', [(0.0005, 0.0018), (0.8, 0.0018), (1.0, 0.0004)], res, rfun=f))
        s_.scale = (rx, ry, 1)
        s_.location = (cx, cy, 0)
        C.apply_tf(s_)
        s_.rotation_euler = (0, 0, rot)
        s_.location = (x, y, 0)
        C.apply_tf(s_)
        return s_

    def boot(x, y, rot, res):
        return [piece(0, 0.045, 0.048, 0.085, rot, x, y, res, toe=0.12), piece(0, -0.095, 0.04, 0.042, rot, x, y, res)]
    spec = ((-0.09, -0.14, R(10)), (0.09, 0.14, R(-8)))
    hi = C.join([p for q in spec for p in boot(*q, 64)], 'hi-prints')
    C.subsurf(hi, 2)
    C.smooth(hi, 80)
    nb = C.NB(name + '-wet')
    co = nb.co(1)
    tread = nb.math('MULTIPLY', nb.mr(nb.wave(co, 95, 0.0, 'Y'), 0.3, 0.7, 0, 1), nb.mr(nb.noise(co, 30, 3, 0.5), 0.25, 0.55, 0.5, 1))
    hi.data.materials.append(nb.finish(nb.mix(tread, (0.0008, 0.0009, 0.0009), (0.003, 0.0028, 0.0024)), nb.mixf(tread, 0.08, 0.35),
                                       nb.math('MULTIPLY', tread, -0.0008), bump=2.0))
    low = C.join([p for q in spec for p in boot(*q, 16)], name)
    C.finish_prop(name, [hi], low, uv='smart', cage=0.003, ray=0.01, ao=0.2, ao_dist=0.02, sharp=180, fix=False)


BUILD = {'foundry-furnace': furnace, 'foundry-lift': lift, 'puddle': puddle, 'inspection-mirror': mirror, 'transfer-gate': transfer_gate,
         'bootprints': bootprints}

if __name__ == '__main__':
    for nm in C.arg():
        C.reset()
        BUILD[nm]()
