"""Service Wing fixtures, old power-plant style: pipe run, ceiling lamp, cartridge fuse, sign plate,
camera, terminal, rolling shutter and its control box, vent grille.
Usage: blender -b --python props_f.py -- <name> ..."""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import bpy
import ctlib as C
from props_e import Metal, PLANT_GREEN, PLANT_GREY

OXIDE = (0.0095, 0.0115, 0.0095)           # pipework in the same tired green-grey enamel, rusting through
GREEN = (0.0062, 0.0125, 0.0088)           # the same enamel as the locker and door
R = math.radians


def flange(m, x, y, z, axis='x', r=0.06, t=0.012, bolts=6, part=0):
    """Pair of bolted pipe flanges at a joint."""
    a = np.array({'x': (1, 0, 0), 'z': (0, 0, 1)}[axis], float)
    c = np.array((x, y, z), float)
    for s in (-1, 1):
        m.rod([tuple(c + a * s * 0.002), tuple(c + a * s * (0.002 + t))], r, part=part, lo=16, sides=32)
    for k in range(bolts):
        t_ = 2 * math.pi * k / bolts
        off = np.array((0, math.cos(t_), math.sin(t_))) if axis == 'x' else np.array((math.cos(t_), math.sin(t_), 0))
        p = c + off * r * 0.78
        m.hi['steel'].append(C.sweep('bolt', [tuple(p - a * (t + 0.014)), tuple(p + a * (t + 0.014))], 0.009, 6))


def pipe(name='service-pipe'):
    """One metre of steam pipe for a wall: red-leaded, a bolted flange joint, a weld seam, and a
    strap bracket standing it off the wall. Runs along x; the wall is behind it."""
    m = Metal(name, seed=21, paint=OXIDE, chips=0.95, rust=0.95, grime=0.0, size=1.8)
    z, y = 0.065, 0.0
    m.rod([(-0.4985, y, z), (0.4985, y, z)], 0.0375, lo=10, sides=32)
    flange(m, 0.28, y, z)
    for x in (-0.12,):                                                       # weld bead
        m.hi['steel'].append(C.torus('weld', 0.0375, 0.004, (x, y, z), (0, R(90), 0), major=40, minor=8))
    bx = -0.3                                                                # bracket
    m.plate((0.075, 0.008, 0.13), (bx, 0.062, z), layer='steel')
    m.plate((0.03, 0.03, 0.03), (bx, 0.045, z), lo=False, layer='steel')
    m.hi['steel'].append(C.torus('strap', 0.041, 0.006, (bx, y, z), (0, R(90), 0), major=40, minor=8))
    lo = C.torus('lo-strap', 0.041, 0.007, (bx, y, z), (0, R(90), 0), major=10, minor=4)
    C.apply_tf(lo)
    m._lo(lo, 0)
    for sz in (-1, 1):
        m.bolt((bx, 0.058, z + sz * 0.05), (0, -1, 0), 0.008, 0.008)
    m.finish(cage=0.008, ray=0.02, ao_dist=0.1)


def elbow(name='service-pipe-elbow'):
    """Quarter bend for the same pipe, flanged at both ends: comes in along x, leaves upward."""
    m = Metal(name, seed=22, paint=OXIDE, chips=0.95, rust=0.95, grime=0.0, size=1.8)
    y, rb = 0.0, 0.11
    pts = [(-0.16, y, 0.065)] + [(-rb * math.cos(t) * 0 - rb + rb * math.sin(t) - 0.0, y, 0.065 + rb - rb * math.cos(t)) for t in np.linspace(0, math.pi / 2, 9)] + [(0.0, y, 0.065 + rb + 0.05)]
    h = C.sweep('hi-bend', [pts[0]] + [tuple(p) for p in pts[1:]], 0.0375, 32)
    C.smooth(h, 60)
    m.add(h, C.sweep('lo-bend', [pts[0], pts[1], pts[4], pts[7], pts[-2], pts[-1]], 0.0375, 10))
    flange(m, -0.14, y, 0.065)
    flange(m, 0.0, y, 0.065 + rb + 0.03, axis='z')
    m.finish(cage=0.008, ray=0.02, ao_dist=0.1)


def bracket(name='service-pipe-bracket'):
    """Split collar and wall plate that carries the pipe."""
    m = Metal(name, seed=23, paint=PLANT_GREY, chips=0.7, rust=0.8, grime=0.0)
    z = 0.0525
    for s in (-1, 1):
        m.hi['paint'].append(C.torus('half', 0.043, 0.009, (0, 0, z), (0, R(90), 0), major=40, minor=10))
    lo = C.torus('lo-collar', 0.043, 0.0095, (0, 0, z), (0, R(90), 0), major=12, minor=4)
    lo.scale = (1, 1, 3.2)         # along the pipe
    C.apply_tf(lo)
    m._lo(lo, 0)
    m.hi['paint'][-1].scale = (1, 1, 3.2)         # along the pipe
    m.hi['paint'][-2].scale = (1, 1, 3.2)         # along the pipe
    for sz in (-1, 1):                                                       # lugs and clamp bolts
        m.plate((0.03, 0.02, 0.018), (0, 0, z + sz * 0.052), lo=True)
        m.hi['steel'].append(C.sweep('bolt', [(0, -0.016, z + sz * 0.052), (0, 0.016, z + sz * 0.052)], 0.006, 6))
    m.plate((0.03, 0.03, 0.03), (0, 0.04, z), lo=False)
    m.plate((0.075, 0.008, 0.105), (0, 0.049, z), layer='paint')
    for sz in (-1, 1):
        m.bolt((0, 0.045, z + sz * 0.04), (0, -1, 0), 0.007, 0.007)
    m.finish(cage=0.006, ray=0.016, ao_dist=0.08)


def lamp(name='service-lamp'):
    """Bulkhead fitting for the ceiling: pressed steel tray, a frosted glass under a wire guard,
    conduit in at one end. Hangs with its top face on the ceiling; the glass has an emissive map."""
    m = Metal(name, seed=31, paint=PLANT_GREY, chips=0.6, rust=0.6, grime=0.0)
    W, D, H = 0.52, 0.22, 0.075
    m.plate((W, D, 0.05), (0, 0, H - 0.025), bev=0.006)
    m.plate((W - 0.05, D - 0.05, 0.012), (0, 0, H - 0.056), lo=False, bev=0.003)
    g = C.box('glass', (0.42, 0.13, 0.03), (0, 0, 0.022))
    C.bevel(g, 0.012, 4, 40)
    C.smooth(g, 60)
    lg = C.box('lo-glass', (0.42, 0.13, 0.03), (0, 0, 0.022))
    C.bevel(lg, 0.01, 1, 40)
    m.add(g, lg, layer='glow')
    for x in np.linspace(-0.2, 0.2, 6):                                      # wire guard
        m.rod([(x, -0.082, 0.045), (x, -0.078, 0.004), (x, 0.078, 0.004), (x, 0.082, 0.045)], 0.003, lo=0, layer='steel', sides=8)
    for y in (-0.045, 0.045):
        m.rod([(-0.225, y, 0.045), (-0.215, y, 0.002), (0.215, y, 0.002), (0.225, y, 0.045)], 0.003, lo=0, layer='steel', sides=8)
    for sx in (-1, 1):
        for sy in (-1, 1):
            m.bolt((sx * 0.235, sy * 0.085, 0.05), (0, 0, -1), 0.006, 0.006)
    m.rod([(0.26, 0, H - 0.02), (0.32, 0, H - 0.02)], 0.011, lo=6, layer='steel')       # conduit
    m.hi['steel'].append(C.sweep('gland', [(0.262, 0, H - 0.02), (0.28, 0, H - 0.02)], 0.017, 6))
    m.finish(minor=lambda c, n: n.z > 0.7 and c.z > H - 0.005, cage=0.008, ray=0.02, ao_dist=0.1)


def fuse(name='service-fuse'):
    """Cartridge fuse for the breaker: a ceramic barrel between two brass caps with blade tags."""
    m = Metal(name, seed=33, chips=0.3, rust=0.3, grime=0.0)
    for hi_ in (True, False):
        b = C.lathe('barrel', [(0.0005, 0.02), (0.0155, 0.02), (0.016, 0.03), (0.016, 0.1), (0.0155, 0.11), (0.0005, 0.11)], 40 if hi_ else 10)
        C.fix_normals(b)
        if hi_:
            C.smooth(b, 50)
            m.hi['white'].append(b)
        else:
            m._lo(b, 0)
    for z0 in (0.0, 0.1):
        m.rod([(0, 0, z0 + 0.004), (0, 0, z0 + 0.03)], 0.0178, lo=10, layer='brass', sides=40)
        zt = z0 - 0.018 if z0 == 0 else z0 + 0.03
        m.plate((0.016, 0.003, 0.024), (0, 0, zt + 0.011), layer='brass', bev=0.0008)
        m.hi['dark'].append(C.sweep('hole', [(0, -0.003, zt + 0.006 if z0 == 0 else zt + 0.016), (0, 0.003, zt + 0.006 if z0 == 0 else zt + 0.016)], 0.0032, 10))
    band = C.lathe('band', [(0.0164, 0.052), (0.0166, 0.054), (0.0166, 0.076), (0.0164, 0.078)], 40)       # paper label, no lettering
    C.fix_normals(band)
    m.hi['black'].append(band)
    m.finish(cage=0.003, ray=0.008, ao_dist=0.03)


def sign(name='service-sign'):
    """Blank enamelled sign plate with a raised border; the game writes on it."""
    m = Metal(name, seed=35, paint=(0.0035, 0.0055, 0.0045), chips=0.75, rust=0.8, grime=0.0, size=1.3)
    W, H = 0.56, 0.164
    m.plate((W, 0.004, H), (0, 0, H / 2), fine=0.01, bev=0.0015)
    for (sx, sz, w, h) in ((0, 1, W - 0.03, 0.004), (0, -1, W - 0.03, 0.004), (1, 0, 0.004, H - 0.03), (-1, 0, 0.004, H - 0.03)):
        m.plate((w, 0.003, h), (sx * (W / 2 - 0.015), -0.0025, H / 2 + sz * (H / 2 - 0.015)), lo=False, bev=0.001)
    for sx in (-1, 1):
        for sz in (-1, 1):
            m.bolt((sx * (W / 2 - 0.03), -0.002, H / 2 + sz * (H / 2 - 0.03)), (0, -1, 0), 0.006, 0.004)
    m.finish(minor=lambda c, n: n.y > 0.7, cage=0.004, ray=0.01, ao_dist=0.03)


def camera(name='service-camera'):
    """Old box camera on a wall bracket: sunshield, lens barrel, armoured cable. The head (with its
    knuckle) is a separate part that turns on the bracket pin."""
    m = Metal(name, seed=37, paint=PLANT_GREY, chips=0.6, rust=0.6, grime=0.0)
    m.plate((0.09, 0.008, 0.11), (0, 0.096, 0.07), bev=0.002)                # wall plate
    for sx in (-1, 1):
        for sz in (-1, 1):
            m.bolt((sx * 0.032, 0.092, 0.07 + sz * 0.04), (0, -1, 0), 0.006, 0.006)
    m.rod([(0, 0.092, 0.07), (0, 0.02, 0.07), (0, 0.0, 0.11)], 0.012, lo=6)   # arm
    pin = (0.0, 0.0, 0.125)
    m.rod([(0, 0, 0.105), (0, 0, 0.145)], 0.016, lo=8, layer='steel')
    tilt = R(16)                                                             # head looks along the wall (+x) and a little down
    d = np.array((math.cos(tilt), 0, -math.sin(tilt)))
    up = np.array((math.sin(tilt), 0, math.cos(tilt)))
    hc = np.array((0.055, 0.0, 0.178))
    m.plate((0.2, 0.076, 0.068), tuple(hc), (0, tilt, 0), part=1, bev=0.004)
    m.plate((0.235, 0.092, 0.006), tuple(hc + up * 0.038 + d * 0.014), (0, tilt, 0), part=1, bev=0.002)      # sunshield
    m.rod([(0, 0.0, 0.132), (0.004, 0.0, 0.15)], 0.02, part=1, lo=8)                             # knuckle
    front = hc + d * 0.1
    m.rod([tuple(front), tuple(front + d * 0.04)], 0.027, part=1, lo=10, layer='black', sides=28)
    m.hi['steel'].append(C.torus('ring', 0.027, 0.004, tuple(front + d * 0.04), (0, R(90) + tilt, 0), major=32, minor=8))
    gl = C.uvsphere('lens', 0.022, tuple(front + d * 0.034), (0.35, 1, 1), segs=20, rings=10)
    gl.rotation_euler = (0, tilt, 0)
    C.apply_tf(gl)
    m.hi['dark'].append(gl)
    for k in range(4):                                                       # cooling slots in the side
        m.plate((0.004, 0.003, 0.04), tuple(hc - d * (0.03 + 0.014 * k) + np.array((0, -0.0385, 0))), (0, tilt, 0), part=1, lo=False, layer='dark')
    m.rod([(-0.03, 0.03, 0.17), (-0.06, 0.07, 0.12), (-0.04, 0.094, 0.03)], 0.006, lo=4, layer='black')  # cable to the wall
    m.finish(cage=0.006, ray=0.016, ao_dist=0.1, parts={'bracket': (0, (0, 0, 0)), 'head': (1, pin)})


def terminal(name='service-terminal'):
    """Wall console for the camera feeds: a steel cabinet with a hooded picture tube, a sloping
    shelf of heavy keys, pilot lights and a ventilation grille. The tube face is a separate part
    (a flat screen the game can draw on)."""
    m = Metal(name, seed=39, paint=GREEN, chips=0.7, rust=0.6, grime=0.0, size=1.4)
    W, H, D = 0.44, 0.52, 0.17
    yb = D / 2
    m.plate((W, D, H), (0, 0, H / 2), bev=0.006)
    yf = -D / 2
    m.plate((0.33, 0.03, 0.27), (0, yf - 0.012, 0.345), bev=0.008)                               # bezel
    m.plate((0.28, 0.012, 0.215), (0, yf - 0.022, 0.345), lo=False, layer='dark', bev=0.02)
    sc = C.box('hi-screen', (0.26, 0.004, 0.195), (0, yf - 0.021, 0.345))
    C.bevel(sc, 0.018, 4, 40)
    lsc = C.mesh_obj('lo-screen', [(-0.13, yf - 0.024, 0.2475), (0.13, yf - 0.024, 0.2475), (0.13, yf - 0.024, 0.4425), (-0.13, yf - 0.024, 0.4425)], [(0, 1, 2, 3)])
    m.add(sc, lsc, part=1, layer='dark')            # a dead tube: matt black is the darkest thing the game's light allows
    m.plate((0.35, 0.05, 0.008), (0, yf - 0.03, 0.485), (R(-12), 0, 0), bev=0.002)               # hood
    m.plate((0.36, 0.1, 0.02), (0, yf - 0.045, 0.165), (R(22), 0, 0), bev=0.004)                 # key shelf
    for r_ in range(2):
        for k in range(7):
            m.plate((0.03, 0.026, 0.014), (-0.126 + k * 0.042, yf - 0.06 + r_ * 0.036, 0.173 + r_ * 0.015), (R(22), 0, 0), lo=False, layer='black', bev=0.004)
    for k, x in enumerate((-0.15, -0.11, -0.07)):                                                # pilot lights
        m.hi['steel'].append(C.torus('ring', 0.011, 0.003, (x, yf - 0.002, 0.075), (R(90), 0, 0), major=24, minor=8))
        lens = C.uvsphere('lens', 0.0095, (x, yf - 0.002, 0.075), (1, 0.6, 1), segs=16, rings=8)
        C.apply_tf(lens)
        m.hi['glow' if k == 0 else 'black'].append(lens)
    for k in range(6):                                                                           # grille
        m.plate((0.15, 0.004, 0.007), (0.11, yf - 0.0005, 0.045 + k * 0.014), lo=False, layer='dark')
    m.rod([(0.15, 0.03, H), (0.15, 0.03, H + 0.05), (0.15, yb + 0.01, H + 0.05)], 0.013, lo=6, layer='steel')     # conduit to the wall
    for sx in (-1, 1):
        for sz in (0.03, H - 0.03):
            m.rivet((sx * (W / 2 - 0.02), yf - 0.001, sz), (0, 1, 0), 0.006)
    m.glow = (0.9, 0.35, 0.05)
    m.finish(minor=lambda c, n: n.y > 0.7 and c.y > yb - 0.01, cage=0.01, ray=0.025, ao_dist=0.15,
             parts={'body': (0, (0, 0, 0)), 'screen': (1, (0, yf - 0.024, 0.345))})


def shutter(name='service-shutter'):
    """Rolling steel shutter in its frame: side channels, the roll box above, a curtain of curved
    slats with a bottom rail and lifting handles. The curtain is a separate part (origin at the
    middle of its bottom edge, where it meets the floor)."""
    W, H, D = 0.93, 2.07, 0.15
    m = Metal(name, seed=41, paint=GREEN, chips=0.8, rust=0.8, grime=0.5, size=1.6, foot=0.3)
    for sx in (-1, 1):
        m.plate((0.06, 0.09, H - 0.24), (sx * (W / 2 - 0.03), 0, (H - 0.24) / 2), bev=0.003)
        m.plate((0.012, 0.03, H - 0.26), (sx * (W / 2 - 0.066), -0.03, (H - 0.24) / 2), lo=False, bev=0.002)     # channel lips
    m.plate((W, D, 0.24), (0, 0, H - 0.12), bev=0.006)                                           # roll box
    m.plate((W - 0.08, 0.004, 0.16), (0, -D / 2 - 0.001, H - 0.12), lo=False, bev=0.002)
    for x in np.linspace(-W / 2 + 0.06, W / 2 - 0.06, 6):
        for z in (H - 0.215, H - 0.025):
            m.rivet((x, -D / 2 - 0.001, z), (0, 1, 0), 0.006)
    cw, ctop = W - 0.13, H - 0.25
    n = 26
    sh = (ctop - 0.07) / n
    for k in range(n):                                                                           # slats
        z = 0.07 + sh * (k + 0.5)
        s_ = C.sweep('slat', [(-cw / 2, 0.0, z), (cw / 2, 0.0, z)], sh * 0.62, 12, flat=0.45)
        s_.rotation_euler = (0, 0, 0)
        C.smooth(s_, 60)
        m.add(s_, part=1)
    cur = C.box('lo-curtain', (cw, 0.03, ctop - 0.07), (0, 0, 0.07 + (ctop - 0.07) / 2))
    m._lo(cur, 1)
    m.plate((cw, 0.04, 0.07), (0, 0, 0.035), part=1, bev=0.004)                                  # bottom rail
    for sx in (-1, 1):
        m.rod([(sx * 0.2 - 0.05, -0.02, 0.05), (sx * 0.2 - 0.05, -0.05, 0.05), (sx * 0.2 + 0.05, -0.05, 0.05), (sx * 0.2 + 0.05, -0.02, 0.05)], 0.007, part=1,
              lo=4, layer='steel')
    m.plate((0.07, 0.012, 0.05), (0, -0.026, 0.04), part=1, lo=False, layer='steel')             # lock plate
    m.plate((0.008, 0.006, 0.02), (0, -0.033, 0.04), part=1, lo=False, layer='dark')
    m.finish(cage=0.012, ray=0.03, ao_dist=0.25, parts={'frame': (0, (0, 0, 0)), 'curtain': (1, (0, 0, 0))})


def shutter_box(name='service-shutter-box'):
    """Push-button station for the shutter: cast box, a raise and a lower button under a pilot
    light, conduit below. Buttons and the pilot lens are separate parts."""
    m = Metal(name, seed=43, paint=GREEN, chips=0.8, rust=0.7, grime=0.0, size=1.5)
    W, H, D = 0.15, 0.24, 0.09
    m.plate((W + 0.03, 0.008, H + 0.03), (0, D - 0.004, H / 2 + 0.03), bev=0.002)
    m.plate((W, D - 0.008, H), (0, (D - 0.008) / 2, H / 2 + 0.03), bev=0.008)
    m.plate((W - 0.014, 0.01, H - 0.014), (0, -0.004, H / 2 + 0.03), bev=0.004)
    for sx in (-1, 1):
        for sz in (-1, 1):
            m.bolt((sx * (W / 2 - 0.017), -0.008, H / 2 + 0.03 + sz * (H / 2 - 0.017)), (0, -1, 0), 0.006, 0.006)
    pz = 0.03 + H - 0.05
    m.hi['steel'].append(C.torus('ring', 0.019, 0.005, (0, -0.01, pz), (R(90), 0, 0), major=32, minor=8))
    lens = C.uvsphere('lens', 0.017, (0, -0.01, pz), (1, 0.7, 1), segs=20, rings=10)
    llens = C.uvsphere('lo-lens', 0.017, (0, -0.01, pz), (1, 0.7, 1), segs=8, rings=4)
    for o in (lens, llens):
        C.apply_tf(o)
    m.add(lens, llens, part=1, layer='glow')
    piv = {}
    for k, bz in enumerate((0.03 + H - 0.115, 0.03 + H - 0.185)):
        m.hi['steel'].append(C.torus('collar', 0.024, 0.005, (0, -0.01, bz), (R(90), 0, 0), major=32, minor=8))
        m.rod([(0, -0.008, bz), (0, -0.03, bz)], 0.019, part=2 + k, lo=10, layer='black', sides=28)
        piv[k] = (0, -0.008, bz)
    m.rod([(0, D / 2, 0.03), (0, D / 2, -0.0)], 0.014, lo=6, layer='steel')
    m.hi['steel'].append(C.sweep('gland', [(0, D / 2, 0.012), (0, D / 2, 0.03)], 0.02, 6))
    m.glow = (0.25, 0.9, 0.4)
    m.finish(minor=lambda c, n: n.y > 0.7, cage=0.006, ray=0.016, ao_dist=0.08,
             parts={'body': (0, (0, 0, 0)), 'lamp': (1, (0, -0.01, pz)), 'button-up': (2, piv[0]), 'button-down': (3, piv[1])})


def vent(name='service-vent'):
    """Wall vent: a louvred steel grille on a short stub of duct, furred with dust, one blade bent."""
    m = Metal(name, seed=45, paint=PLANT_GREY, chips=0.6, rust=0.6, grime=0.0)
    W, H, D = 0.5, 0.3, 0.12
    m.plate((W - 0.06, D, H - 0.06), (0, D / 2, H / 2), bev=0.003)                               # duct stub
    m.plate((W - 0.075, 0.01, H - 0.075), (0, 0.004, H / 2), lo=False, layer='dark')
    for (sx, sz, w, h) in ((0, 1, W, 0.04), (0, -1, W, 0.04), (1, 0, 0.04, H), (-1, 0, 0.04, H)):       # frame
        m.plate((w, 0.012, h), (sx * (W / 2 - 0.02), -0.004, H / 2 + sz * (H / 2 - 0.02)), bev=0.002)
    n = 8
    for k in range(n):
        z = 0.052 + k * (H - 0.104) / (n - 1)
        bent = k == 5
        m.plate((W - 0.08, 0.003, 0.03), (0, -0.002 - (0.006 if bent else 0), z + (0.004 if bent else 0)), (R(-38 if not bent else -62), 0, R(2.5) if bent else 0), lo=False)
    lo = C.box('lo-grille', (W - 0.08, 0.004, H - 0.08), (0, -0.004, H / 2))
    m._lo(lo, 0)
    for sx in (-1, 1):
        for sz in (-1, 1):
            m.bolt((sx * (W / 2 - 0.02), -0.008, H / 2 + sz * (H / 2 - 0.02)), (0, -1, 0), 0.006, 0.004)
    m.finish(minor=lambda c, n: n.y > 0.7, cage=0.008, ray=0.02, ao_dist=0.12)


BUILD = {'service-pipe': pipe, 'service-pipe-elbow': elbow, 'service-pipe-bracket': bracket, 'service-lamp': lamp, 'service-fuse': fuse,
         'service-sign': sign, 'service-camera': camera, 'service-terminal': terminal, 'service-shutter': shutter,
         'service-shutter-box': shutter_box, 'service-vent': vent}

if __name__ == '__main__':
    for nm in C.arg():
        C.reset()
        BUILD[nm]()
