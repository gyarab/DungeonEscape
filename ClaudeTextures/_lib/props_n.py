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
LAG = (0.04, 0.041, 0.039)                 # white-grey pipe lagging and machine enamel
YELLOW = (0.075, 0.05, 0.004)              # safety yellow
RED = (0.05, 0.006, 0.004)
OLIVE = (0.013, 0.0155, 0.0065)


def plant(name, seed, paint=STEEL, p2=YELLOW, p3=RED, chips=0.85, rust=0.8, grime=0.0, foot=0.0):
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
    m = plant(name, 203)
    L, Ht = 1.0, 0.32
    for z, dz in ((0.024, -0.02), (Ht - 0.024, 0.02)):
        for sy in (-1, 1):
            m.plate((L, 0.01, 0.048), (0, sy * 0.03, z))
        m.plate((L, 0.074, 0.008), (0, 0, z + dz))
    for k in range(4):
        x0, x1 = -0.5 + 0.25 * k, -0.25 + 0.25 * k
        za, zb = (0.03, Ht - 0.03) if k % 2 == 0 else (Ht - 0.03, 0.03)
        m.rod([(x0, 0, za), (x1, 0, zb)], 0.02, lo=4, flat=0.4)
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
        turned(m, [(rl, a), (rl, b)], (0, 0, zc), 'x', 'paint2', ls=12)
        for x in ([a + 0.02, (a + b) / 2, b - 0.02] if b - a > 0.3 else [a + 0.02, b - 0.02]):
            m.hi['steel'].append(C.torus('band', rl + 0.001, 0.004, (x, 0, zc), (0, R(90), 0), major=48, minor=6))
        for x in (a, b):                                                           # end caps of the cladding
            if abs(x) < 0.49:
                turned(m, [(rp, 0), (rl, 0.0)], (x, 0, zc), 'x', 'steel', ls=0)
    turned(m, [(rp, 0.1), (rp, 0.3)], (0, 0, zc), 'x', 'paint', ls=10)            # bare pipe at the joint
    for sx in (-1, 1):
        turned(m, [(rp, 0), (0.135, 0), (0.135, 0.02), (rp, 0.02)], (0.2 + sx * 0.012 - 0.01, 0, zc), 'x', 'paint', ls=12,
               lo_prof=[(0.135, 0), (0.135, 0.02)])
    for k in range(8):
        t = 2 * math.pi * k / 8
        m.bolt((0.168, 0.112 * math.cos(t), zc + 0.112 * math.sin(t)), (1, 0, 0), 0.011, 0.064)
    bx = -0.25                                                                      # saddle bracket to the wall
    m.plate((0.07, 0.2, 0.012), (bx, 0.07, zc - rl - 0.012))
    m.plate((0.07, 0.012, 0.16), (bx, 0.164, zc - rl + 0.06))
    m.rod([(bx, 0.03, zc - rl - 0.01), (bx, 0.16, zc - rl + 0.1)], 0.012, lo=4, flat=0.4)
    m.finish(minor=lambda c, n: n.y > 0.7 and c.y > 0.165, cage=0.01, ray=0.025, ao_dist=0.15)


def riser(name='plant-riser'):
    """Lagged riser, floor to ceiling, with a flanged stop valve at hand height: spoked handwheel
    (separate part, turning on its spindle), wall clamps above and below."""
    m = plant(name, 213, p2=LAG)
    H, rl, rp, zv = 2.07, 0.11, 0.075, 1.1
    for a, b in ((0.0, zv - 0.2), (zv + 0.2, H)):
        turned(m, [(rl, a), (rl, b)], (0, 0, 0), 'z', 'paint2', ls=12)
        for z in np.linspace(a + 0.03, b - 0.03, 4):
            m.hi['steel'].append(C.torus('band', rl + 0.001, 0.004, (0, 0, z), major=48, minor=6))
    turned(m, [(rp, zv - 0.2), (rp, zv - 0.09), (0.12, zv - 0.05), (0.135, zv), (0.12, zv + 0.05), (rp, zv + 0.09), (rp, zv + 0.2)], layer='paint', ls=12)     # valve body
    for z in (zv - 0.15, zv + 0.13):
        turned(m, [(rp, z), (0.125, z), (0.125, z + 0.02), (rp, z + 0.02)], layer='paint', ls=12, lo_prof=[(0.125, z), (0.125, z + 0.02)])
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
    m.rod([(0.0, -r - 0.03, 0.66), (0.0, -r - 0.05, 0.66)], 0.038, lo=8, layer='brass', sides=24)
    m.plate((0.06, 0.002, 0.06), (0, -r - 0.051, 0.66), lo=False, layer='white', bev=0.027)
    m.plate((0.003, 0.002, 0.026), (0.006, -r - 0.0525, 0.668), (0, R(-40), 0), lo=False, layer='dark')
    m.finish(minor=lambda c, n: n.y > 0.7 and c.y > 0.27, cage=0.008, ray=0.02, ao_dist=0.12)


def tank(name='plant-tank'):
    """Receiver tank on a skid: a lying vessel on two saddles, bolted manhole on top, drain valve at
    one end, a yellow band."""
    m = plant(name, 217, paint=LAG, grime=0.2, foot=0.2)
    r, zc, hl = 0.2, 0.36, 0.42
    turned(m, capsule(r, -hl, hl), (0, 0, zc), 'x', ls=14, lo_prof=capsule(r, -hl, hl, n=3))
    turned(m, [(r + 0.002, 0.12), (r + 0.002, 0.2)], (0, 0, zc), 'x', 'paint2', ls=0)
    for x in (-hl + 0.12, hl - 0.12):
        m.hi['paint'].append(C.torus('seam', r + 0.001, 0.004, (x, 0, zc), (0, R(90), 0), major=48, minor=6))
    for x in (-0.24, 0.24):                                                           # saddles
        m.plate((0.04, 0.34, 0.2), (x, 0, 0.16), layer='steel')
        m.plate((0.1, 0.36, 0.012), (x, 0, 0.066), layer='steel')
    for sy in (-1, 1):                                                                # skid
        m.plate((0.92, 0.05, 0.06), (0, sy * 0.16, 0.03), layer='steel')
    for x in (-0.4, 0.4):
        m.plate((0.04, 0.3, 0.04), (x, 0, 0.03), layer='steel')
    turned(m, [(0.085, 0), (0.085, 0.045), (0.1, 0.045), (0.1, 0.06), (0.0005, 0.065)], (-0.1, 0, zc + r - 0.012), ls=10)       # manhole
    for k in range(8):
        t = 2 * math.pi * k / 8
        m.bolt((-0.1 + 0.09 * math.cos(t), 0.09 * math.sin(t), zc + r + 0.045), (0, 0, 1), 0.008, 0.012)
    m.rod([(hl - 0.04, 0, zc - 0.1), (hl + 0.06, 0, zc - 0.1), (hl + 0.06, 0, 0.14)], 0.022, lo=6)           # drain
    wh = C.torus('wheel', 0.045, 0.007, (hl + 0.06, -0.05, 0.22), (R(90), 0, 0), major=24, minor=8)
    lw = C.torus('lo-wheel', 0.045, 0.008, (hl + 0.06, -0.05, 0.22), (R(90), 0, 0), major=8, minor=3)
    for o in (wh, lw):
        C.apply_tf(o)
    m.add(wh, lw, layer='paint3')
    m.rod([(hl + 0.06, 0, 0.22), (hl + 0.06, -0.05, 0.22)], 0.007, lo=0, layer='steel')
    m.finish(cage=0.01, ray=0.025, ao_dist=0.2)


# ------------------------------------------------------------------ machines
def console(name='plant-console'):
    """Control desk: a steel pedestal, a sloping desk of switches and pilot lights, an upright panel
    of four brass-rimmed gauges, a red stop button. One pilot light glows."""
    m = plant(name, 221, paint=(0.0075, 0.012, 0.0125), grime=0.2, foot=0.2)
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
    stop = dk(0.27, 0.0)
    m.rod([stop, tuple(np.array(stop) + up * 0.018)], 0.022, lo=0, layer='steel')
    m.rod([tuple(np.array(stop) + up * 0.018), tuple(np.array(stop) + up * 0.04)], 0.036, lo=6, layer='paint3', sides=24)
    for k in range(6):                                                                 # vents in the pedestal
        m.plate((0.26, 0.004, 0.012), (-0.2, -0.151, 0.16 + 0.028 * k), lo=False, layer='dark')
    m.plate((0.3, 0.006, 0.44), (0.2, -0.152, 0.34), lo=False, bev=0.003)              # access door
    m.rod([(0.08, -0.156, 0.3), (0.08, -0.175, 0.3), (0.08, -0.175, 0.38), (0.08, -0.156, 0.38)], 0.006, lo=0, layer='steel')
    m.glow = (0.95, 0.6, 0.12)
    m.finish(cage=0.012, ray=0.03, ao_dist=0.2)


def generator(name='plant-generator'):
    """Generator set: a ribbed bed casing, the machine barrel across it with dished end bells, an
    exciter housing on top, a terminal box and bolted covers."""
    m = plant(name, 223, paint=LAG, grime=0.25, foot=0.25)
    m.plate((0.9, 0.6, 0.46), (0, 0, 0.23), bev=0.008)                                 # bed
    for k in range(9):                                                                 # cooling ribs
        m.plate((0.03, 0.62, 0.3), (-0.36 + 0.09 * k, 0, 0.26), lo=False, bev=0.006)
    zc, rb = 0.72, 0.25
    turned(m, capsule(rb, -0.36, 0.36, d=0.12), (0, 0, zc), 'x', ls=14, lo_prof=capsule(rb, -0.36, 0.36, d=0.12, n=3))
    for x in (-0.22, 0.22):
        m.hi['paint'].append(C.torus('joint', rb + 0.004, 0.012, (x, 0, zc), (0, R(90), 0), major=48, minor=8))
        for k in range(12):
            t = 2 * math.pi * k / 12
            m.bolt((x - 0.008, (rb + 0.012) * math.cos(t), zc + (rb + 0.012) * math.sin(t)), (1, 0, 0), 0.007, 0.016)
    turned(m, [(rb + 0.002, -0.06), (rb + 0.002, 0.06)], (0, 0, zc), 'x', 'paint2', ls=0)       # yellow band
    turned(m, capsule(0.11, 0, 0.26, d=0.07), (-0.1, 0, zc + rb - 0.04), ls=10, lo_prof=capsule(0.11, 0, 0.26, d=0.07, n=3))     # exciter
    m.plate((0.16, 0.05, 0.18), (0.25, -0.325, 0.3), bev=0.004)                        # terminal box
    for sx in (-1, 1):
        for sz in (-1, 1):
            m.bolt((0.25 + sx * 0.06, -0.35, 0.3 + sz * 0.07), (0, -1, 0), 0.007, 0.006)
    m.rod([(0.25, -0.325, 0.39), (0.25, -0.325, 0.5), (0.25, -0.2, 0.56)], 0.016, lo=5, layer='black')        # cable
    for sx in (-1, 1):
        for sy in (-1, 1):
            m.bolt((sx * 0.41, sy * 0.26, 0.46), (0, 0, 1), 0.014, 0.014)
    m.finish(cage=0.012, ray=0.03, ao_dist=0.25)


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
    for a, b, lay in ((0.2, 0.25, 'paint2'), (-0.14, -0.1, 'paint2'), (0.345, 0.43, 'paint2')):         # bands and the nose cap
        xs = np.linspace(a, b, 8)
        turned(m, [(rad(x) + 0.0045, float(x)) for x in xs] if b < 0.42 else [(max(rad(x) + 0.0045, 0.0005), float(x)) for x in xs], (0, 0, zc), 'x', lay, hs=56, ls=0)
    for x in (0.02, 0.07, 0.12):                                                       # ribs
        m.hi['paint'].append(C.torus('rib', rad(x) + 0.001, 0.006, (x, 0, zc), (0, R(90), 0), major=56, minor=8))
    for x, t in ((0.225, 0.5), (0.225, 2.6), (-0.12, 1.2), (-0.12, 3.9)):              # red marks on the bands
        rr = rad(x) + 0.006
        m.plate((0.04, 0.03, 0.004), (x, -rr * math.cos(t), zc + rr * math.sin(t)), (R(90) - t, 0, 0), lo=False, layer='paint3')
    for x0, th in ((-0.03, 0.35), (-0.03, -1.0)):                                      # hazard signs
        base = on_cyl(rad(x0), x0, zc, axis='x', lift=0.005)
        spin = lambda u, v, base=base, th=th: base(u, v + th * rad(x0))
        trefoil(m, spin, 0.045, (0, -math.cos(th), math.sin(th)), layer='paint2' if False else 'black')
        disc = C.mesh_obj('disc', [spin(0.06 * math.cos(q), 0.06 * math.sin(q)) for q in np.linspace(0, 2 * math.pi, 20, endpoint=False)], [tuple(range(20))])
        disc.data.transform(__import__('mathutils').Matrix.Translation((0, 0.0025 * math.cos(th), -0.0025 * math.sin(th))))
        if np.array([p.normal for p in disc.data.polygons]) @ np.array((0, -math.cos(th), math.sin(th))) < 0:
            disc.data.flip_normals()
        m.hi['paint2'].append(disc)
    m.plate((0.16, 0.2, 0.2), (-0.455, 0, zc), bev=0.004)                              # tail shroud
    m.plate((0.16, 0.16, 0.012), (-0.535, 0, zc), lo=False, layer='dark')
    for k in range(4):
        t = math.pi / 4 + k * math.pi / 2
        m.plate((0.17, 0.008, 0.17), (-0.445, 0.13 * math.cos(t), zc + 0.13 * math.sin(t)), (t - math.pi / 2, 0, 0), bev=0.002)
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
    turned(m, prof, hs=64, ls=16, lo_prof=[prof[0], prof[1], prof[3], prof[4], prof[6], prof[7], prof[9], prof[11], prof[13], prof[14]])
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
    m = plant(name, 233, p2=LAG)
    m.plate((1.0, 0.09, 0.04), (0, 0, 0.05), bev=0.003)
    m.plate((0.96, 0.13, 0.006), (0, 0, 0.028), layer='paint2', bev=0.002)
    m.rod([(-0.44, 0, 0.013), (0.44, 0, 0.013)], 0.013, lo=6, layer='glow', sides=20)
    for sx in (-1, 1):
        m.plate((0.03, 0.04, 0.03), (sx * 0.455, 0, 0.016), layer='black', bev=0.003)
    m.glow = (0.82, 0.92, 1.0)
    m.finish(minor=lambda c, n: n.z > 0.7 and c.z > 0.065, cage=0.006, ray=0.016, ao_dist=0.05)


BUILD = {'plant-column': column, 'plant-truss': truss, 'plant-rail': rail, 'plant-pipe': big_pipe, 'plant-riser': riser, 'plant-vessel': vessel,
         'plant-tank': tank, 'plant-console': console, 'plant-generator': generator, 'plant-reactor': reactor, 'plant-warhead': warhead,
         'plant-drum': drum, 'plant-hazard-sign': hazard_sign, 'plant-striplight': striplight}

if __name__ == '__main__':
    for nm in C.arg():
        C.reset()
        BUILD[nm]()
