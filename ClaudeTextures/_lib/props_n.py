"""Power plant set (after the user's references: a turbine hall in cool grey steel with lagged
pipes, caged vessels and trusses; a reactor vessel with yellow safety rails; an olive warhead with
yellow bands and hazard marks). Nothing here carries lettering; the trefoil is the plain hazard sign.
Usage: blender -b --python props_n.py -- <name> ..."""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import bpy
import ctlib as C
from props_e import Metal

R = math.radians
STEEL = (0.0105, 0.013, 0.017)             # cool grey-blue structural paint
LAG = (0.021, 0.024, 0.027)                # grey-white lagging and machine enamel, gone cold and dirty
YELLOW = (0.075, 0.05, 0.004)              # safety yellow
RED = (0.028, 0.0055, 0.004)               # oxide red, not signal red
OLIVE = (0.017, 0.02, 0.0085)


def plant(name, seed, paint=STEEL, p2=YELLOW, p3=RED, chips=0.9, rust=0.95, grime=0.3, foot=0.0):
    m = Metal(name, seed=seed, paint=paint, chips=chips, rust=rust, grime=grime, size=1.5, foot=foot)
    m.paint2, m.paint3 = p2, p3
    return m


def turned(m, prof, loc=(0, 0, 0), axis='z', layer='paint', part=0, hs=48, ls=12, lo_prof=None, rfun=None):
    """A lathed piece along an axis through loc. prof: (radius, height) pairs from low to high.
    ls=0: high-poly only (bands and mouldings that bake onto what is under them)."""
    for hi_ in (True, False):
        if not hi_ and not ls:
            continue
        ob = C.lathe('turned', prof if hi_ else (lo_prof or prof), hs if hi_ else ls, rfun=rfun)
        C.fix_normals(ob)
        ob.rotation_euler = {'z': (0, 0, 0), 'x': (0, R(90), 0), 'y': (R(-90), 0, 0)}[axis]
        ob.location = loc
        C.apply_tf(ob)
        if hi_:
            C.smooth(ob, 50)
            m.hi[layer].append(ob)
        else:
            m._lo(ob, part)


def capsule(r, z0, z1, d=None, n=7):
    """Profile of a vessel with dished ends."""
    d = d or r * 0.6
    low = [(max(r * math.sin(t), 0.0005), z0 + d * (1 - math.cos(t))) for t in np.linspace(0, math.pi / 2, n)]
    return low + [(max(r * math.sin(t), 0.0005), z1 - d * (1 - math.cos(t))) for t in np.linspace(math.pi / 2, 0, n)]


def trefoil(m, mapf, r, out, layer='black', n=8):
    """The three-bladed hazard sign as a thin sheet laid on a surface: mapf(u, v) gives the point for
    sign coordinates (u right, v up, in metres); out is the way the surface faces there."""
    vs, fs = [], []

    def add(poly):
        i0 = len(vs)
        vs.extend(mapf(u, v) for u, v in poly)
        fs.append(tuple(range(i0, i0 + len(poly))))
    add([(0.2 * r * math.cos(t), 0.2 * r * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 16, endpoint=False)])
    for c in (90, 210, 330):
        a0, a1 = R(c - 30), R(c + 30)
        for k in range(n):
            t0, t1 = a0 + (a1 - a0) * k / n, a0 + (a1 - a0) * (k + 1) / n
            add([(0.3 * r * math.cos(t0), 0.3 * r * math.sin(t0)), (r * math.cos(t0), r * math.sin(t0)), (r * math.cos(t1), r * math.sin(t1)),
                 (0.3 * r * math.cos(t1), 0.3 * r * math.sin(t1))])
    ob = C.mesh_obj('trefoil', vs, fs)
    nr = np.array([p.normal for p in ob.data.polygons])
    if (nr @ np.array(out, float)).sum() < 0:
        ob.data.flip_normals()
    m.hi[layer].append(ob)


def on_cyl(R_, x0=0.0, z0=0.0, axis='z', lift=0.0015):
    """Map sign coordinates onto the front (-y side) of a cylinder of radius R_."""
    rr = R_ + lift
    if axis == 'z':        # upright cylinder: u goes round it, v up it
        return lambda u, v: (x0 + rr * math.sin(u / rr), -rr * math.cos(u / rr), z0 + v)
    return lambda u, v: (x0 + u, -rr * math.cos(v / rr), z0 + rr * math.sin(v / rr))      # lying along x: v goes round it


# ------------------------------------------------------------------ structure
def column(name='plant-column'):
    """Riveted H-section stanchion, floor to ceiling, on a bolted base plate, with a yellow band at
    trolley height."""
    m = plant(name, 201, grime=0.3, foot=0.3)
    H = 2.07
    for sy in (-1, 1):
        m.plate((0.2, 0.016, H), (0, sy * 0.092, H / 2), bev=0.002)
        m.plate((0.203, 0.003, 0.32), (0, sy * 0.1005, 0.42), lo=False, layer='paint2')
        for z in np.linspace(0.08, H - 0.08, 15):
            for sx in (-0.07, 0.07):
                m.rivet((sx, sy * 0.101, z), (0, 1, 0), 0.007, 'paint2' if 0.26 < z < 0.58 else 'paint')
    m.plate((0.012, 0.168, H), (0, 0, H / 2))
    m.plate((0.3, 0.3, 0.02), (0, 0, 0.01))
    m.plate((0.26, 0.26, 0.016), (0, 0, H - 0.008))
    for sx in (-1, 1):
        for sy in (-1, 1):
            m.bolt((sx * 0.12, sy * 0.12, 0.02), (0, 0, 1), 0.012, 0.012)
        for z in (0.7, 1.4):                                       # stiffeners in the web
            m.plate((0.09, 0.166, 0.01), (sx * 0.051, 0, z), lo=False)
    m.finish(cage=0.008, ray=0.02, ao_dist=0.15)


def truss(name='plant-truss'):
    """One metre of lattice girder to run under the ceiling: angle-iron chords, flat-bar lacing,
    riveted gussets. Sections butt end to end."""
    m = plant(name, 203, paint=(0.007, 0.009, 0.012))
    L, Ht = 1.0, 0.38
    for z, dz in ((0.024, -0.02), (Ht - 0.024, 0.02)):
        for sy in (-1, 1):
            m.plate((L, 0.01, 0.048), (0, sy * 0.03, z))
        m.plate((L, 0.074, 0.008), (0, 0, z + dz))
    for k in range(4):
        x0, x1 = -0.5 + 0.25 * k, -0.25 + 0.25 * k
        za, zb = (0.03, Ht - 0.03) if k % 2 == 0 else (Ht - 0.03, 0.03)
        m.rod([(x0, 0, za), (x1, 0, zb)], 0.026, lo=4, flat=0.4)
    for k in range(5):
        x, z = -0.5 + 0.25 * k, (0.045 if k % 2 == 0 else Ht - 0.045)
        w = 0.06 if k in (0, 4) else 0.11
        m.plate((w, 0.072, 0.075), (x + (0.03 if k == 0 else -0.03 if k == 4 else 0), 0, z), lo=False, bev=0.002)
        for sy in (-1, 1):
            for dx in (-0.03, 0.03):
                if abs(x + dx) < 0.49:
                    m.rivet((x + dx, sy * 0.0365, z), (0, 1, 0), 0.006)
    m.finish(cage=0.008, ray=0.02, ao_dist=0.12)


def rail(name='plant-rail'):
    """One metre of safety railing in yellow: two pipe rails, posts on foot plates, a kick plate."""
    m = plant(name, 205, paint=YELLOW, chips=0.7, rust=0.7)
    for x in (-0.46, 0.46):
        m.rod([(x, 0, 0.0), (x, 0, 1.0)], 0.018, lo=6)
        m.plate((0.08, 0.08, 0.008), (x, 0, 0.004), lo=False, layer='steel')
        m.hi['paint'].append(C.uvsphere('cap', 0.022, (x, 0, 1.0), segs=16, rings=8))
        for sy in (-1, 1):
            m.bolt((x, sy * 0.028, 0.008), (0, 0, 1), 0.006, 0.006)
    for z in (1.0, 0.55):
        m.rod([(-0.5, 0, z), (0.5, 0, z)], 0.016, lo=6)
    m.plate((1.0, 0.006, 0.1), (0, 0, 0.06), bev=0.002)
    m.finish(cage=0.008, ray=0.02, ao_dist=0.1)


# ------------------------------------------------------------------ pipework and vessels
def big_pipe(name='plant-pipe'):
    """One metre of lagged steam main for a wall: white cladding in banded lengths, a bare flanged
    joint, a saddle bracket. Runs along x; the wall is behind it."""
    m = plant(name, 211, p2=LAG)
    zc, rl, rp = 0.16, 0.125, 0.085
    for a, b in ((-0.4985, 0.1), (0.3, 0.4985)):                                  # cladding
        turned(m, [(rl, a), (rl, b)], (0, 0, zc), 'x', 'paint2', ls=16)
        for x in ([a + 0.02, (a + b) / 2, b - 0.02] if b - a > 0.3 else [a + 0.02, b - 0.02]):
            m.hi['steel'].append(C.torus('band', rl + 0.001, 0.004, (x, 0, zc), (0, R(90), 0), major=48, minor=6))
        for x in (a, b):                                                           # end caps of the cladding
            if abs(x) < 0.49:
                turned(m, [(rp, 0), (rl, 0.0)], (x, 0, zc), 'x', 'steel', ls=0)
    turned(m, [(rp, 0.1), (rp, 0.3)], (0, 0, zc), 'x', 'paint', ls=10)            # bare pipe at the joint
    for sx in (-1, 1):
        turned(m, [(rp, 0), (0.135, 0), (0.135, 0.02), (rp, 0.02)], (0.2 + sx * 0.012 - 0.01, 0, zc), 'x', 'paint', ls=16)       # a solid disc on the game mesh too
    for k in range(8):
        t = 2 * math.pi * k / 8
        m.bolt((0.168, 0.112 * math.cos(t), zc + 0.112 * math.sin(t)), (1, 0, 0), 0.011, 0.064)
    bx = -0.25                                                                      # saddle bracket to the wall
    st = [C.torus('strap', rl + 0.006, 0.008, (bx, 0, zc), (0, R(90), 0), major=mj, minor=mn) for mj, mn in ((48, 8), (16, 3))]      # U-strap round the pipe
    for o in st:
        C.apply_tf(o)
    m.add(st[0], st[1], layer='steel')
    for dz in (-rl - 0.004, rl + 0.004):
        m.plate((0.04, 0.17, 0.01), (bx, 0.085, zc + dz), layer='steel')
    m.plate((0.07, 0.012, 0.34), (bx, 0.168, zc), layer='steel')
    m.finish(minor=lambda c, n: n.y > 0.7 and c.y > 0.17, cage=0.01, ray=0.025, ao_dist=0.15)


def riser(name='plant-riser'):
    """Lagged riser, floor to ceiling, with a flanged stop valve at hand height: spoked handwheel
    (separate part, turning on its spindle), wall clamps above and below."""
    m = plant(name, 213, p2=LAG)
    H, rl, rp, zv = 2.07, 0.11, 0.075, 1.1
    for a, b in ((0.0, zv - 0.2), (zv + 0.2, H)):
        turned(m, [(rl, a), (rl, b)], (0, 0, 0), 'z', 'paint2', ls=16)
        for z in np.linspace(a + 0.03, b - 0.03, 4):
            m.hi['steel'].append(C.torus('band', rl + 0.001, 0.004, (0, 0, z), major=48, minor=6))
    turned(m, [(rp, zv - 0.2), (rp, zv - 0.09), (0.12, zv - 0.05), (0.135, zv), (0.12, zv + 0.05), (rp, zv + 0.09), (rp, zv + 0.2)], layer='paint', ls=12)     # valve body
    for z in (zv - 0.15, zv + 0.13):
        turned(m, [(rp, z), (0.125, z), (0.125, z + 0.02), (rp, z + 0.02)], layer='paint', ls=16)
        for k in range(8):
            t = 2 * math.pi * k / 8 + 0.2
            m.bolt((0.105 * math.cos(t), 0.105 * math.sin(t), z - 0.008), (0, 0, 1), 0.009, 0.036)
    turned(m, [(0.05, 0.1), (0.05, 0.16), (0.03, 0.18), (0.03, 0.22)], (0, 0, zv), 'y', 'paint', ls=8)          # bonnet (toward +y, flipped below)
    m.hi['paint'][-1].data.transform(__import__('mathutils').Matrix.Scale(-1, 4, (0, 1, 0)))
    m.lo[-1].data.transform(__import__('mathutils').Matrix.Scale(-1, 4, (0, 1, 0)))
    C.fix_normals(m.hi['paint'][-1])
    C.fix_normals(m.lo[-1])
    piv = (0.0, -0.26, zv)
    m.rod([(0, -0.2, zv), (0, -0.275, zv)], 0.012, lo=5, layer='steel')                                              # spindle
    wh = [C.torus('wheel', 0.105, 0.011, piv, (R(90), 0, 0), major=mj, minor=mn) for mj, mn in ((48, 10), (14, 4))]
    for o in wh:
        C.apply_tf(o)
    m.add(wh[0], wh[1], part=1, layer='paint3')
    for k in range(5):
        t = 2 * math.pi * k / 5
        m.rod([piv, (0.1 * math.cos(t), -0.26, zv + 0.1 * math.sin(t))], 0.007, part=1, lo=3, layer='paint3')
    m.rod([(0, -0.25, zv), (0, -0.272, zv)], 0.024, part=1, lo=6, layer='paint3')
    for z in (0.45, 1.7):                                                                                           # clamps to the wall
        m.hi['paint'].append(C.torus('clamp', rl + 0.004, 0.008, (0, 0, z), major=40, minor=8))
        m.plate((0.05, 0.16, 0.012), (0, 0.17, z))
        m.plate((0.12, 0.012, 0.1), (0, 0.25, z))
    m.finish(minor=lambda c, n: n.y > 0.7 and c.y > 0.25, cage=0.01, ray=0.025, ao_dist=0.15, parts={'pipe': (0, (0, 0, 0)), 'wheel': (1, piv)})


def vessel(name='plant-vessel'):
    """Pressure vessel for a wall: a dished cylinder held in a cage of bars and hoops, pipes in at the
    top and out at the foot, a brass gauge."""
    m = plant(name, 215)
    r, z0, z1 = 0.15, 0.12, 0.84
    turned(m, capsule(r, z0, z1), ls=12, lo_prof=capsule(r, z0, z1, n=3))
    for z in (z0 + 0.1, z1 - 0.1):                                                   # weld seams of the dished ends
        m.hi['paint'].append(C.torus('seam', r + 0.001, 0.004, (0, 0, z), major=48, minor=6))
    turned(m, [(r + 0.002, 0.44), (r + 0.002, 0.52)], layer='paint2', ls=0)          # yellow band
    for k in range(6):                                                               # cage
        t = 2 * math.pi * k / 6 + 0.26
        m.rod([(0.195 * math.cos(t), 0.195 * math.sin(t), z0 + 0.02), (0.195 * math.cos(t), 0.195 * math.sin(t), z1 - 0.02)], 0.008, lo=3, layer='steel', sides=8)
    for z in (z0 + 0.06, (z0 + z1) / 2, z1 - 0.06):
        hp = [C.torus('hoop', 0.195, 0.008, (0, 0, z), major=mj, minor=mn) for mj, mn in ((48, 8), (12, 3))]
        m.add(hp[0], hp[1], layer='steel')
        m.plate((0.03, 0.09, 0.012), (0, 0.23, z), lo=False)                         # stays to the wall
    m.plate((0.2, 0.012, z1 - z0 + 0.1), (0, 0.27, (z0 + z1) / 2))
    m.rod([(0, 0, z0 + 0.02), (0, 0, 0.0)], 0.03, lo=6)                               # outlet
    m.rod([(0, 0, z1 - 0.02), (0, 0, z1 + 0.1), (0, 0.27, z1 + 0.1)], 0.028, lo=6)    # inlet, from the wall
    m.rod([(0.0, -r + 0.01, 0.66), (0.0, -r - 0.03, 0.66)], 0.008, lo=0, layer='brass')
    m.rod([(0.0, -r - 0.03, 0.66), (0.0, -r - 0.05, 0.66)], 0.038, lo=16, layer='brass', sides=24)
    m.plate((0.06, 0.002, 0.06), (0, -r - 0.051, 0.66), lo=False, layer='white', bev=0.027)
    m.plate((0.003, 0.002, 0.026), (0.006, -r - 0.0525, 0.668), (0, R(-40), 0), lo=False, layer='dark')
    m.finish(minor=lambda c, n: n.y > 0.7 and c.y > 0.27, cage=0.008, ray=0.02, ao_dist=0.12)


def tank(name='plant-tank'):
    """Receiver tank on a yellow skid: a lying vessel on two saddles, bolted manhole, a sight glass
    on the end, a yellow band, an outlet pipe turned up into the wall."""
    m = plant(name, 217, paint=LAG, grime=0.4, foot=0.25)
    r, zc, hl = 0.26, 0.5, 0.43
    turned(m, capsule(r, -hl, hl, d=0.14), (0, 0, zc), 'x', ls=16, lo_prof=capsule(r, -hl, hl, d=0.14, n=3))
    turned(m, [(r + 0.002, 0.1), (r + 0.002, 0.2)], (0, 0, zc), 'x', 'paint2', ls=0)
    for x in (-hl + 0.14, hl - 0.14):
        m.hi['paint'].append(C.torus('seam', r + 0.001, 0.005, (x, 0, zc), (0, R(90), 0), major=48, minor=6))
    for x in (-0.25, 0.25):                                                           # saddles
        m.plate((0.045, 0.42, 0.26), (x, 0, 0.23), layer='steel')
    for sy in (-1, 1):                                                                # skid, in yellow
        m.plate((0.96, 0.06, 0.1), (0, sy * 0.2, 0.05), layer='paint2')
    for x in (-0.42, 0.0, 0.42):
        m.plate((0.05, 0.36, 0.06), (x, 0, 0.05), layer='paint2')
    turned(m, [(0.1, 0), (0.1, 0.05), (0.12, 0.05), (0.12, 0.068), (0.0005, 0.074)], (-0.12, 0, zc + r - 0.014), ls=12)       # manhole
    for k in range(10):
        t = 2 * math.pi * k / 10
        m.bolt((-0.12 + 0.108 * math.cos(t), 0.108 * math.sin(t), zc + r + 0.05), (0, 0, 1), 0.009, 0.014)
    for z in (zc - 0.12, zc + 0.12):                                                  # sight glass on the near end
        m.rod([(0.2, -r + 0.03, z), (0.2, -r - 0.03, z)], 0.012, lo=0, layer='brass')
    m.rod([(0.2, -r - 0.03, zc - 0.13), (0.2, -r - 0.03, zc + 0.13)], 0.011, lo=5, layer='black', sides=14)
    m.rod([(hl - 0.05, 0.05, zc + 0.12), (hl + 0.03, 0.05, zc + 0.12), (hl + 0.03, 0.05, zc + 0.36), (hl + 0.03, 0.26, zc + 0.36)], 0.03, lo=6)       # outlet, up and into the wall
    wh = C.torus('wheel', 0.05, 0.008, (hl + 0.03, -0.01, zc + 0.24), (R(90), 0, 0), major=24, minor=8)
    lw = C.torus('lo-wheel', 0.05, 0.009, (hl + 0.03, -0.01, zc + 0.24), (R(90), 0, 0), major=10, minor=3)
    for o in (wh, lw):
        C.apply_tf(o)
    m.add(wh, lw, layer='paint3')
    m.rod([(hl + 0.03, 0.05, zc + 0.24), (hl + 0.03, -0.01, zc + 0.24)], 0.008, lo=0, layer='steel')
    m.finish(minor=lambda c, n: n.y > 0.7 and c.y > 0.255, cage=0.012, ray=0.03, ao_dist=0.2)


# ------------------------------------------------------------------ machines
def console(name='plant-console'):
    """Control desk: a steel pedestal, a sloping desk of switches and pilot lights, an upright panel
    of four brass-rimmed gauges, a red stop button. One pilot light glows."""
    m = plant(name, 221, paint=(0.012, 0.018, 0.02), grime=0.3, foot=0.2)
    W = 0.8
    m.plate((W, 0.4, 0.72), (0, 0.05, 0.36), bev=0.006)
    tilt = R(22)
    m.plate((W, 0.4, 0.03), (0, -0.03, 0.775), (tilt, 0, 0), bev=0.004)                # desk
    m.plate((W, 0.06, 0.34), (0, 0.2, 0.92), bev=0.006)                                # gauge panel
    yp = 0.17
    for k in range(4):
        x = -0.27 + 0.18 * k
        rg = [C.torus('rim', 0.058, 0.008, (x, yp - 0.004, 0.95), (R(90), 0, 0), major=mj, minor=mn) for mj, mn in ((40, 8), (12, 3))]
        m.add(rg[0], rg[1], layer='brass')
        m.plate((0.1, 0.003, 0.1), (x, yp - 0.0015, 0.95), lo=False, layer='white', bev=0.048)
        m.plate((0.004, 0.003, 0.045), (x + 0.012 * math.sin(k * 1.9), yp - 0.004, 0.962), (0, R(-50 + 35 * k), 0), lo=False, layer='dark')
        m.rivet((x, yp - 0.005, 0.95), (0, 1, 0), 0.006, 'brass')
    up = np.array((0, math.sin(tilt), math.cos(tilt)))                                 # desk normal
    dn = np.array((0, -math.cos(tilt), math.sin(tilt)))                                # down the slope
    dk = lambda x, s: tuple(np.array((x, -0.03, 0.775)) + dn * s + up * 0.016)
    for k in range(8):                                                                 # a row of toggles
        m.rod([dk(-0.3 + 0.062 * k, -0.06), tuple(np.array(dk(-0.3 + 0.062 * k, -0.06)) + up * 0.03 + dn * (0.012 if k % 3 else -0.012))], 0.006, lo=0, layer='black')
        m.hi['steel'].append(C.torus('nut', 0.009, 0.003, dk(-0.3 + 0.062 * k, -0.06), (tilt, 0, 0), major=12, minor=6))
    for k in range(5):                                                                 # pilot lights; one lit
        lens = C.uvsphere('lens', 0.013, dk(-0.3 + 0.062 * k, 0.05), (1, 1, 0.6), segs=14, rings=8)
        C.apply_tf(lens)
        m.hi['glow' if k == 1 else 'black'].append(lens)
        m.hi['steel'].append(C.torus('bezel', 0.014, 0.003, dk(-0.3 + 0.062 * k, 0.05), (tilt, 0, 0), major=16, minor=6))
    for k in range(6):                                                                 # a second row: rotary knobs
        kb = dk(-0.3 + 0.062 * k, 0.11)
        m.rod([kb, tuple(np.array(kb) + up * 0.016)], 0.014, lo=0, layer='black', sides=14)
        m.plate((0.003, 0.014, 0.004), tuple(np.array(kb) + up * 0.017), (tilt, 0, 0.6 * k), lo=False, layer='white')
    for k in range(3):                                                                 # and three small meters on the desk itself
        mt = dk(0.1 + 0.075 * k, 0.09)
        m.plate((0.06, 0.05, 0.006), tuple(np.array(mt) + up * 0.002), (tilt, 0, 0), lo=False, layer='brass', bev=0.002)
        m.plate((0.048, 0.038, 0.004), tuple(np.array(mt) + up * 0.005), (tilt, 0, 0), lo=False, layer='white', bev=0.001)
    stop = dk(0.27, -0.03)
    m.rod([stop, tuple(np.array(stop) + up * 0.018)], 0.022, lo=0, layer='steel')
    m.rod([tuple(np.array(stop) + up * 0.018), tuple(np.array(stop) + up * 0.04)], 0.036, lo=6, layer='paint3', sides=24)
    for k in range(6):                                                                 # vents in the pedestal
        m.plate((0.26, 0.004, 0.012), (-0.2, -0.151, 0.16 + 0.028 * k), lo=False, layer='dark')
    m.plate((0.3, 0.006, 0.44), (0.2, -0.152, 0.34), lo=False, bev=0.003)              # access door
    m.rod([(0.08, -0.156, 0.3), (0.08, -0.175, 0.3), (0.08, -0.175, 0.38), (0.08, -0.156, 0.38)], 0.006, lo=0, layer='steel')
    m.glow = (0.95, 0.6, 0.12)
    m.finish(cage=0.012, ray=0.03, ao_dist=0.2)


def generator(name='plant-generator'):
    """Generator: a finned stator barrel across a cast bed, end bells with a shaft stub and coupling
    guard at one end, a terminal box with three heavy cables to the floor, lifting eyes."""
    m = plant(name, 223, paint=(0.013, 0.017, 0.023), grime=0.45, foot=0.3)
    m.plate((0.94, 0.62, 0.34), (0, 0, 0.17), bev=0.01)                                # bed
    for k in range(5):                                                                 # louvres in the bed
        m.plate((0.5, 0.006, 0.02), (-0.1, -0.311, 0.08 + 0.045 * k), lo=False, layer='dark')
    zc, rb = 0.68, 0.3
    turned(m, [(0.16, -0.44), (0.2, -0.4), (rb - 0.03, -0.36), (rb, -0.3), (rb, 0.3), (rb - 0.03, 0.36), (0.2, 0.4), (0.16, 0.44)], (0, 0, zc), 'x', ls=16)
    for x in np.linspace(-0.27, 0.27, 13):                                             # cooling fins round the stator
        m.hi['paint'].append(C.torus('fin', rb + 0.006, 0.009, (float(x), 0, zc), (0, R(90), 0), major=56, minor=6))
    for x in (-0.33, 0.33):                                                            # end bell bolts
        for k in range(12):
            t = 2 * math.pi * k / 12
            m.bolt((x - 0.008 * np.sign(x), (rb - 0.045) * math.cos(t), zc + (rb - 0.045) * math.sin(t)), (float(np.sign(x)), 0, 0), 0.008, 0.02)
    turned(m, [(0.16, 0.44), (0.16, 0.455), (0.045, 0.455), (0.045, 0.47)], (0, 0, zc), 'x', 'steel', ls=10)       # bearing cap and shaft
    for sy in (-1, 1):                                                                 # feet of the barrel on the bed
        m.plate((0.5, 0.1, 0.1), (0, sy * 0.22, 0.38), bev=0.006)
    for x in (-0.2, 0.2):                                                              # lifting eyes
        ey = [C.torus('eye', 0.03, 0.009, (x, 0, zc + rb + 0.025), (R(90), 0, 0), major=mj, minor=mn) for mj, mn in ((24, 8), (8, 3))]
        for o in ey:
            C.apply_tf(o)
        m.add(ey[0], ey[1], layer='steel')
    m.plate((0.22, 0.09, 0.2), (0.12, -rb - 0.035, zc + 0.02), bev=0.006)              # terminal box
    for sx in (-1, 1):
        for sz in (-1, 1):
            m.bolt((0.12 + sx * 0.09, -rb - 0.08, zc + 0.02 + sz * 0.08), (0, -1, 0), 0.008, 0.006)
    for k in range(3):                                                                 # cables down to the floor
        x = 0.06 + 0.06 * k
        m.rod([(x, -rb - 0.035, zc - 0.08), (x, -rb - 0.04, 0.42), (x + 0.02 * (k - 1), -0.345, 0.3), (x + 0.03 * (k - 1), -0.36, 0.0)], 0.02, lo=5, layer='black', sides=12)
    turned(m, [(rb + 0.003, -0.05), (rb + 0.003, 0.05)], (0, 0, zc), 'x', 'paint2', hs=56, ls=0) if False else None
    m.plate((0.12, 0.004, 0.07), (-0.2, -rb * 0.985, zc + 0.04), lo=False, layer='brass', bev=0.002)      # maker's plate, blank
    m.finish(cage=0.014, ray=0.035, ao_dist=0.25)


def reactor(name='plant-reactor'):
    """Reactor vessel filling one cell: a ribbed shell on a skirt, a studded head flange, a dished
    head with a nozzle, a yellow band, a hazard sign, rungs up one side."""
    m = plant(name, 225, paint=LAG, grime=0.3, foot=0.3)
    r = 0.38
    prof = [(0.43, 0.0), (0.43, 0.1), (r, 0.12), (r, 1.52), (0.43, 1.54), (0.43, 1.63), (r - 0.01, 1.65)]
    prof += [(max((r - 0.01) * math.cos(t), 0.09), 1.65 + 0.34 * math.sin(t)) for t in np.linspace(0.15, 1.33, 7)] + [(0.09, 2.03), (0.0005, 2.05)]
    turned(m, prof, hs=64, ls=20, lo_prof=prof[:7] + [prof[9], prof[12], prof[-2], prof[-1]])
    for k in range(24):                                                                # head studs
        t = 2 * math.pi * k / 24
        m.bolt((0.405 * math.cos(t), 0.405 * math.sin(t), 1.63), (0, 0, 1), 0.012, 0.03)
    for k in range(8):                                                                 # stiffening ribs
        t = 2 * math.pi * k / 8 + 0.39
        m.plate((0.03, 0.012, 1.36), ((r + 0.012) * math.cos(t), (r + 0.012) * math.sin(t), 0.82), (0, 0, t), lo=False, bev=0.003)
    turned(m, [(r + 0.002, 0.86), (r + 0.002, 1.0)], layer='paint2', hs=64, ls=0)      # yellow band
    for k in range(6):                                                                 # red marks on the band
        t = 2 * math.pi * k / 6 + 0.1
        m.plate((0.05, 0.004, 0.05), ((r + 0.003) * math.sin(t), -(r + 0.003) * math.cos(t), 0.93), (0, 0, t), lo=False, layer='paint3')
    sign = on_cyl(r, 0.0, 1.25)                                                        # hazard sign on a yellow plate
    vs = [sign(u, v) for u, v in ((-0.11, -0.11), (0.11, -0.11), (0.11, 0.11), (-0.11, 0.11))]
    plate = C.mesh_obj('plate', [on_cyl(r, 0.0, 1.25, lift=0.001)(u, v) for u in np.linspace(-0.11, 0.11, 9) for v in (-0.11, 0.11)],
                       [(2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1) for i in range(8)])
    if np.array([p.normal for p in plate.data.polygons])[:, 1].sum() > 0:
        plate.data.flip_normals()
    m.hi['paint2'].append(plate)
    trefoil(m, on_cyl(r, 0.0, 1.25, lift=0.0025), 0.085, (0, -1, 0))
    for z in np.arange(0.3, 1.5, 0.24):                                                # rungs
        t = 0.9
        c, s_ = math.sin(t), -math.cos(t)
        m.rod([((r) * c - 0.05 * s_, r * s_ + 0.05 * c, z), ((r + 0.07) * c - 0.05 * s_, (r + 0.07) * s_ + 0.05 * c, z),
               ((r + 0.07) * c + 0.05 * s_, (r + 0.07) * s_ - 0.05 * c, z), (r * c + 0.05 * s_, r * s_ - 0.05 * c, z)], 0.008, lo=3, layer='paint2', sides=8)
    m.rod([(0, 0, 2.03), (0, 0, 2.07)], 0.06, lo=8)                                    # nozzle to the ceiling
    for sx in (-1, 1):                                                                 # coolant nozzles, piped up into the ceiling
        m.rod([(sx * (r - 0.02), 0.05, 1.36), (sx * 0.425, 0.05, 1.36), (sx * 0.425, 0.05, 2.07)], 0.045, lo=8, layer='paint')
        turned(m, [(0.045, 0), (0.07, 0), (0.07, 0.016), (0.045, 0.016)], (sx * (r + 0.006), 0.05, 1.36), 'x', 'paint', ls=10)
    lt = 0.9                                                                           # stiles of the ladder
    for sd in (-1, 1):
        m.rod([((r + 0.07) * math.sin(lt) + sd * 0.05 * math.cos(lt), -(r + 0.07) * math.cos(lt) + sd * 0.05 * math.sin(lt), 0.12),
               ((r + 0.07) * math.sin(lt) + sd * 0.05 * math.cos(lt), -(r + 0.07) * math.cos(lt) + sd * 0.05 * math.sin(lt), 1.5)], 0.009, lo=4, layer='paint2', sides=8)
    m.finish(cage=0.014, ray=0.035, ao_dist=0.3)


def warhead(name='plant-warhead'):
    """A weapon on its handling cradle: an olive ovoid with yellow bands, red marks and the hazard
    sign, a boxed tail with four fins; the cradle is a low steel trolley on four wheels."""
    m = plant(name, 227, paint=OLIVE, chips=0.6, rust=0.5)
    zc, rb = 0.38, 0.17
    prof = [(0.07, -0.42), (0.1, -0.33), (0.14, -0.2), (0.165, -0.05), (rb, 0.1), (0.165, 0.25), (0.13, 0.35), (0.07, 0.41), (0.0005, 0.43)]
    fine = [tuple(p) for p in __import__('props_d').spline(np.array([(a, 0.0, b) for a, b in prof], float), 40)[:, [0, 2]]]
    fine = [(max(float(a), 0.0005), float(b)) for a, b in fine]
    turned(m, fine, (0, 0, zc), 'x', hs=56, ls=16, lo_prof=prof)
    rad = lambda x: float(np.interp(x, [p[1] for p in prof], [p[0] for p in prof]))
    for a, b, lay in ((0.19, 0.26, 'paint2'), (-0.17, -0.11, 'paint2'), (0.345, 0.43, 'paint2')):         # bands and the nose cap
        xs = np.linspace(a, b, 8)
        turned(m, [(rad(x) + 0.0045, float(x)) for x in xs] if b < 0.42 else [(max(rad(x) + 0.0045, 0.0005), float(x)) for x in xs], (0, 0, zc), 'x', lay, hs=56, ls=0)
    for x in (0.02, 0.07, 0.12):                                                       # ribs
        m.hi['paint'].append(C.torus('rib', rad(x) + 0.001, 0.006, (x, 0, zc), (0, R(90), 0), major=56, minor=8))
    for x, t in ((0.225, 0.5), (0.225, 2.6), (-0.14, 1.2), (-0.14, 3.9)):              # red marks on the bands
        rr = rad(x) + 0.006
        m.plate((0.04, 0.03, 0.004), (x, -rr * math.cos(t), zc + rr * math.sin(t)), (R(90) - t, 0, 0), lo=False, layer='paint3')
    for x0, th in ((-0.045, 0.3), (-0.045, 2.4)):                                      # hazard signs, clear of the ribs
        base = on_cyl(rad(x0), x0, zc, axis='x', lift=0.011)
        spin = lambda u, v, base=base, th=th: base(u, v + th * rad(x0))
        trefoil(m, spin, 0.045, (0, -math.cos(th), math.sin(th)), layer='paint2' if False else 'black')
        lower = on_cyl(rad(x0), x0, zc, axis='x', lift=0.0085)                          # the yellow disc, just under the sign and well over the skin
        under = lambda u, v, lower=lower, th=th: lower(u, v + th * rad(x0))
        disc = C.mesh_obj('disc', [under(0, 0)] + [under(0.056 * math.cos(q), 0.056 * math.sin(q)) for q in np.linspace(0, 2 * math.pi, 24, endpoint=False)],
                          [(0, 1 + i, 1 + (i + 1) % 24) for i in range(24)])
        if (np.array([p.normal for p in disc.data.polygons]) @ np.array((0, -math.cos(th), math.sin(th)))).sum() < 0:
            disc.data.flip_normals()
        m.hi['paint2'].append(disc)
    turned(m, [(0.06, -0.54), (0.075, -0.4)], (0, 0, zc), 'x', ls=10)                  # tail cone
    for k in range(4):
        t = math.pi / 4 + k * math.pi / 2
        fin = [(-0.37, 0.06), (-0.54, 0.05), (-0.54, 0.2), (-0.47, 0.2)]                # a swept fin
        fv = [(x, (rr - 0.0) * math.cos(t) - 0.004 * math.sin(t) * sg, zc + rr * math.sin(t) + 0.004 * math.cos(t) * sg) for sg in (-1, 1) for x, rr in fin]
        fo = C.mesh_obj('fin', fv, [(0, 1, 2, 3), (7, 6, 5, 4), (0, 4, 5, 1), (1, 5, 6, 2), (2, 6, 7, 3), (3, 7, 4, 0)])
        C.fix_normals(fo)
        fl = fo.copy()
        fl.data = fo.data.copy()
        bpy.context.scene.collection.objects.link(fl)
        m.add(fo, fl)
    for x in (-0.2, 0.2):                                                              # cradle
        m.plate((0.035, 0.36, 0.2), (x, 0, 0.2), layer='steel')
        m.hi['black'].append(C.torus('pad', rad(x) + 0.003, 0.012, (x, 0, zc), (0, R(90), 0), major=40, minor=8))
    for sy in (-1, 1):
        m.plate((0.8, 0.04, 0.05), (0, sy * 0.17, 0.115), layer='steel')
        for x in (-0.3, 0.3):
            m.rod([(x, sy * 0.19, 0.055), (x, sy * 0.235, 0.055)], 0.055, lo=10, layer='black', sides=28)
            m.rod([(x, sy * 0.185, 0.055), (x, sy * 0.24, 0.055)], 0.018, lo=0, layer='steel')
    m.rod([(0.4, -0.1, 0.115), (0.445, -0.1, 0.115), (0.445, 0.1, 0.115), (0.4, 0.1, 0.115)], 0.012, lo=4, layer='steel')    # tow bar
    m.finish(cage=0.012, ray=0.03, ao_dist=0.2)


def drum(name='plant-drum'):
    """Waste drum: a dented yellow steel drum with rolling hoops, a clamped lid and the hazard sign."""
    m = plant(name, 229, paint=YELLOW, chips=0.75, rust=0.85, grime=0.3, foot=0.25)
    r, H = 0.285, 0.88
    prof = [(0.0005, 0.0), (r - 0.01, 0.0), (r, 0.012), (r, 0.28), (r + 0.012, 0.295), (r, 0.31), (r, 0.57), (r + 0.012, 0.585), (r, 0.6), (r, H - 0.03),
            (r + 0.008, H - 0.02), (r + 0.008, H - 0.004), (r - 0.012, H), (r - 0.02, H - 0.012), (0.0005, H - 0.012)]
    turned(m, prof, hs=64, ls=22, lo_prof=[prof[0], prof[1], prof[3], prof[4], prof[6], prof[7], prof[9], prof[11], prof[13], prof[14]])
    body = m.hi['paint'][-1]
    C.subsurf(body, 1)
    C.displace(body, 0.006, 6, 4, axis=(1, 0, 0))
    C.displace(body, 0.005, 7, 5, axis=(0, 1, 0))
    m.hi['steel'].append(C.torus('clamp', r + 0.008, 0.009, (0, 0, H - 0.012), major=64, minor=8))
    m.plate((0.03, 0.02, 0.03), (r + 0.012, 0, H - 0.012), lo=False, layer='steel')
    m.rod([(0.14, 0.05, H - 0.012), (0.14, 0.05, H + 0.004)], 0.028, lo=0, layer='steel')          # bung
    plate = on_cyl(r, 0.0, 0.44, lift=0.0015)
    trefoil(m, on_cyl(r, 0.0, 0.44, lift=0.003), 0.1, (0, -1, 0))
    m.finish(cage=0.012, ray=0.03, ao_dist=0.2)


def hazard_sign(name='plant-hazard-sign'):
    """Enamelled hazard plate for a wall: yellow, black border, the three-bladed sign."""
    m = plant(name, 231, paint=YELLOW, chips=0.7, rust=0.8)
    S = 0.3
    m.plate((S, 0.005, S), (0, 0, S / 2), fine=0.01, bev=0.0015)
    for (sx, sz, w, h) in ((0, 1, S - 0.02, 0.012), (0, -1, S - 0.02, 0.012), (1, 0, 0.012, S - 0.02), (-1, 0, 0.012, S - 0.02)):
        m.plate((w, 0.002, h), (sx * (S / 2 - 0.016), -0.003, S / 2 + sz * (S / 2 - 0.016)), lo=False, layer='black', bev=0.0005)
    trefoil(m, lambda u, v: (u, -0.0035, S / 2 + v), 0.095, (0, -1, 0))
    for sx in (-1, 1):
        for sz in (-1, 1):
            m.bolt((sx * (S / 2 - 0.016), -0.002, S / 2 + sz * (S / 2 - 0.016)), (0, -1, 0), 0.005, 0.004)
    m.finish(minor=lambda c, n: n.y > 0.7, cage=0.004, ray=0.01, ao_dist=0.03)


def striplight(name='plant-striplight'):
    """One metre of batten light for the ceiling: a steel channel, a white reflector, a bare tube in
    two lampholders (the tube has an emissive map)."""
    m = plant(name, 233, paint=(0.03, 0.031, 0.03), p2=(0.05, 0.05, 0.047), rust=0.7)
    m.plate((1.0, 0.09, 0.04), (0, 0, 0.05), bev=0.003)
    m.plate((0.96, 0.13, 0.006), (0, 0, 0.028), layer='paint2', bev=0.002)
    m.rod([(-0.44, 0, 0.013), (0.44, 0, 0.013)], 0.013, lo=6, layer='glow', sides=20)
    for sx in (-1, 1):
        m.plate((0.03, 0.04, 0.03), (sx * 0.455, 0, 0.016), layer='black', bev=0.003)
    for x in (-0.25, 0.25):                                                           # wire guard
        m.rod([(x, -0.05, 0.03), (x, -0.04, 0.0), (x, 0.04, 0.0), (x, 0.05, 0.03)], 0.003, lo=0, layer='steel', sides=6)
    m.glow = (1.0, 1.0, 1.0)
    m.finish(minor=lambda c, n: n.z > 0.7 and c.z > 0.065, cage=0.006, ray=0.016, ao_dist=0.05)


def cable_tray(name='plant-cable-tray'):
    """One metre of ladder tray under the ceiling: two side rails, rungs, five cables lying in it,
    two drop rods to the ceiling. Its top is the ceiling."""
    m = plant(name, 235)
    zt = 0.06
    for sy in (-1, 1):
        m.plate((1.0, 0.01, 0.055), (0, sy * 0.13, zt))
    for x in np.linspace(-0.4, 0.4, 5):
        m.rod([(x, -0.13, zt - 0.018), (x, 0.13, zt - 0.018)], 0.012, lo=4, flat=0.35)
    for k, (y, r) in enumerate(((-0.09, 0.014), (-0.05, 0.011), (-0.015, 0.017), (0.04, 0.012), (0.085, 0.015))):
        pts = [(x, y + 0.008 * math.sin(3.1 * x + k), zt - 0.004 + r + 0.006 * math.sin(5 * x + 2 * k)) for x in np.linspace(-0.4985, 0.4985, 7)]
        pts[0] = (pts[0][0], y, zt - 0.004 + r)                # the ends meet the next section
        pts[-1] = (pts[-1][0], y, zt - 0.004 + r)
        m.rod(pts, r, lo=4, layer='black', sides=10)
    for x in (-0.3, 0.3):
        for sy in (-1, 1):
            m.rod([(x, sy * 0.14, zt - 0.02), (x, sy * 0.14, 0.2)], 0.005, lo=3, layer='steel', sides=8)
        m.plate((0.03, 0.3, 0.006), (x, 0, zt - 0.032), lo=False, layer='steel')
    m.finish(cage=0.006, ray=0.016, ao_dist=0.08)


def duct(name='plant-duct'):
    """One metre of sheet-metal ventilation duct under the ceiling: flanged joints, cross-broken
    panels, a slotted grille underneath, strap hangers. Its top is the ceiling."""
    m = plant(name, 237, paint=(0.0075, 0.0102, 0.0145), chips=0.6, rust=0.8)           # galvanised grey-blue: neutral grey read as a tan beam
    W_, Hd, zc = 0.34, 0.2, 0.11
    m.plate((1.0, W_, Hd), (0, 0, zc), bev=0.003)
    for x in (-0.49, 0.0, 0.49):                                                      # flanged joints
        m.plate((0.016, W_ + 0.056, Hd + 0.05), (x, 0, zc - 0.003), bev=0.002)          # real geometry, so the joints show in the outline
        for sy in (-1, 1):
            for dz in (-0.07, 0.0, 0.07):
                m.bolt((x - 0.012, sy * (W_ / 2 + 0.016), zc + dz), (1, 0, 0), 0.005, 0.024)
    for x0 in (-0.245, 0.245):                                                        # cross breaks in each panel
        for sy in (-1, 1):
            for a, b in (((-0.2, -0.07), (0.2, 0.07)), ((-0.2, 0.07), (0.2, -0.07))):
                m.rod([(x0 + a[0], sy * (W_ / 2 + 0.0005), zc + a[1]), (x0 + b[0], sy * (W_ / 2 + 0.0005), zc + b[1])], 0.0025, lo=0, sides=6)
    for k in range(7):                                                                # grille underneath
        m.plate((0.012, 0.2, 0.004), (-0.33 + 0.03 * k, 0, zc - Hd / 2 - 0.0185), lo=False, layer='dark')
    m.plate((0.26, 0.25, 0.02), (-0.24, 0, zc - Hd / 2 - 0.009), bev=0.002)            # the grille box hangs below the duct
    for x in (-0.25, 0.25):                                                           # hangers
        for sy in (-1, 1):
            m.rod([(x, sy * (W_ / 2 + 0.006), zc - Hd / 2), (x, sy * (W_ / 2 + 0.006), 0.26)], 0.012, lo=3, layer='steel', flat=0.2)
    m.finish(cage=0.008, ray=0.02, ao_dist=0.1)


def pipe_bundle(name='plant-pipe-bundle'):
    """A rack of four service pipes up a wall, floor to ceiling: a lagged steam line, a red fire
    main, two small bores, clamped to two channel rails with U-bolts; one small bore elbows away
    into the wall."""
    m = plant(name, 239, p2=LAG)
    H = 2.07
    runs = ((-0.17, 0.045, 'paint2', H), (-0.05, 0.03, 'paint3', H), (0.05, 0.02, 'paint', 1.3), (0.14, 0.026, 'paint', H))
    for x, r, lay, top in runs:
        m.rod([(x, 0, 0.0), (x, 0, top)] if top == H else [(x, 0, 0.0), (x, 0, top), (x, 0.12, top)], r, lo=8, layer=lay, sides=24)
        for z in ((0.5, 1.6) if top == H else (0.5,)):                                # U-bolts
            ub = [C.torus('ubolt', r + 0.004, 0.004, (x, 0, z), major=mj, minor=mn) for mj, mn in ((24, 6), (8, 3))]
            m.add(ub[0], None, layer='steel')
            bpy.data.objects.remove(ub[1])
    for z in (0.5, 1.6):                                                              # channel rails
        m.plate((0.46, 0.04, 0.045), (-0.01, 0.055, z), layer='steel', bev=0.003)
        for x in (-0.22, 0.2):
            m.bolt((x, 0.03, z), (0, -1, 0), 0.008, 0.006)
    for z in (0.9, 1.75):                                                             # bands on the lagging, a flange on the fire main
        m.hi['steel'].append(C.torus('band', 0.046, 0.003, (-0.17, 0, z), major=32, minor=6))
    turned(m, [(0.03, 0), (0.055, 0), (0.055, 0.03), (0.03, 0.03)], (-0.05, 0, 1.05), 'z', 'paint3', ls=10)
    for k in range(6):
        t = 2 * math.pi * k / 6
        m.bolt((-0.05 + 0.044 * math.cos(t), 0.044 * math.sin(t), 1.045), (0, 0, 1), 0.005, 0.04)
    m.finish(minor=lambda c, n: n.y > 0.7 and c.y > 0.07, cage=0.008, ray=0.02, ao_dist=0.1)


def catwalk(name='plant-catwalk'):
    """One metre of raised grating walkway with yellow rails and kick plates on both sides; the ends
    are open so sections join."""
    from props_j import _deck, DECK
    m = plant(name, 241, foot=0.4)
    _deck(m, 1.0, 0.8)
    for sy in (-1, 1):
        y = sy * 0.385
        for x in (-0.46, 0.46):
            m.rod([(x, y, DECK - 0.04), (x, y, DECK + 1.0)], 0.018, lo=6, layer='paint2')
        for z in (DECK + 1.0, DECK + 0.55):
            m.rod([(-0.5, y, z), (0.5, y, z)], 0.016, lo=6, layer='paint2')
        m.plate((1.0, 0.006, 0.1), (0, y, DECK + 0.05), layer='paint2', bev=0.002)
    m.finish(cage=0.01, ray=0.025, ao_dist=0.15)


BUILD = {'plant-pipe-bundle': pipe_bundle, 'plant-catwalk': catwalk, 'plant-cable-tray': cable_tray, 'plant-duct': duct, 'plant-column': column, 'plant-truss': truss, 'plant-rail': rail, 'plant-pipe': big_pipe, 'plant-riser': riser, 'plant-vessel': vessel,
         'plant-tank': tank, 'plant-console': console, 'plant-generator': generator, 'plant-reactor': reactor, 'plant-warhead': warhead,
         'plant-drum': drum, 'plant-hazard-sign': hazard_sign, 'plant-striplight': striplight}

if __name__ == '__main__':
    for nm in C.arg():
        C.reset()
        BUILD[nm]()
