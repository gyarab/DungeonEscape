"""Power plant, the everyday props: bulkhead door, hide-in switchgear cabinet, doorway frame,
workbench, operator's chair, transit crate, cabinet key, wall lamp, hard hat, flask, toolbox, fire
extinguisher, radiation meter. Same palette and rules as props_n (no lettering).
Usage: blender -b --python props_o.py -- <name> ..."""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import bpy
import ctlib as C
from props_n import plant, turned, capsule, trefoil, on_cyl, STEEL, LAG, YELLOW, RED, OLIVE

R = math.radians
CAB = (0.013, 0.017, 0.022)                # cabinet enamel: the structural grey-blue, a little lighter


def stripes(m, cx, cz, w, h, y, n=6, layer='black'):
    """Diagonal hazard bars across a w x h patch on a wall facing -y (lay a yellow plate under them)."""
    vs, fs = [], []
    step = w / n
    cl = lambda v: min(max(v, -w / 2), w / 2)
    for k in range(-2, n + 1):
        x0 = -w / 2 + k * step
        pts = [(x0, -h / 2), (x0 + step / 2, -h / 2), (x0 + step / 2 + h, h / 2), (x0 + h, h / 2)]
        if cl(pts[1][0]) - cl(pts[0][0]) < 1e-5 and cl(pts[2][0]) - cl(pts[3][0]) < 1e-5:
            continue
        i0 = len(vs)
        vs += [(cx + cl(px), y, cz + pz) for px, pz in pts]
        fs.append((i0, i0 + 1, i0 + 2, i0 + 3))
    ob = C.mesh_obj('stripes', vs, fs)
    if np.array([p.normal for p in ob.data.polygons])[:, 1].sum() > 0:
        ob.data.flip_normals()
    m.hi[layer].append(ob)


def wheel(m, c, r, part, layer='paint3', spokes=5, tube=0.011, axis='y'):
    """A spoked handwheel facing -y at c: rim, spokes and boss on one moving part."""
    rim = [C.torus('rim', r, tube, c, (R(90), 0, 0), major=mj, minor=mn) for mj, mn in ((48, 10), (16, 4))]
    for o in rim:
        C.apply_tf(o)
    m.add(rim[0], rim[1], part=part, layer=layer)
    for k in range(spokes):
        t = 2 * math.pi * k / spokes + 0.3
        m.rod([c, (c[0] + r * math.cos(t), c[1], c[2] + r * math.sin(t))], tube * 0.65, part=part, lo=3, layer=layer)
    m.rod([(c[0], c[1] + 0.012, c[2]), (c[0], c[1] - 0.016, c[2])], tube * 2.4, part=part, lo=6, layer=layer)


# ------------------------------------------------------------------ doors and hiding place
def door(name='plant-door'):
    """Bulkhead door for one opening: a welded frame with a hazard-striped head, a heavy ribbed leaf
    with a dark porthole, four dogs and a central handwheel. Parts: frame, leaf (hung on the left),
    wheel (turning on its spindle)."""
    W, H = 0.93, 2.07
    m = plant(name, 301, grime=0.4, foot=0.3)
    for sx in (-1, 1):
        m.plate((0.08, 0.15, H), (sx * (W / 2 - 0.04), 0, H / 2), bev=0.004)
    m.plate((W - 0.16, 0.15, 0.11), (0, 0, H - 0.055), bev=0.004)
    m.plate((W - 0.16, 0.12, 0.02), (0, 0, 0.01), layer='steel')                       # sill
    m.plate((W - 0.2, 0.004, 0.08), (0, -0.077, H - 0.055), lo=False, layer='paint2')  # hazard bars on the head
    stripes(m, 0, H - 0.055, W - 0.2, 0.08, -0.0795, n=9)
    lw, lh, yl = W - 0.16 - 0.012, H - 0.11 - 0.02 - 0.012, -0.01
    z0 = 0.026
    m.plate((lw, 0.06, lh), (0, yl, z0 + lh / 2), part=1, bev=0.006)
    yf = yl - 0.03
    for z in (0.42, 1.32, 1.86):                                                        # stiffeners
        m.plate((lw - 0.06, 0.02, 0.05), (0, yf - 0.008, z), part=1, lo=False, bev=0.004)
    m.plate((lw - 0.02, 0.004, 0.09), (0, yf - 0.002, 1.2), part=1, lo=False, layer='paint2')      # yellow band
    for x in np.linspace(-lw / 2 + 0.03, lw / 2 - 0.03, 9):                             # rivets round the edge
        for z in (z0 + 0.03, z0 + lh - 0.03):
            m.rivet((x, yf - 0.001, z), (0, 1, 0), 0.007)
    for z in np.linspace(z0 + 0.2, z0 + lh - 0.2, 8):
        for sx in (-1, 1):
            m.rivet((sx * (lw / 2 - 0.03), yf - 0.001, z), (0, 1, 0), 0.007)
    pc = (0.0, yf - 0.004, 1.6)                                                         # porthole
    pr = [C.torus('port', 0.085, 0.014, pc, (R(90), 0, 0), major=mj, minor=mn) for mj, mn in ((40, 10), (14, 4))]
    for o in pr:
        C.apply_tf(o)
    m.add(pr[0], pr[1], part=1, layer='steel')
    gl = C.uvsphere('glass', 0.078, pc, (1, 0.08, 1), segs=28, rings=10)
    C.apply_tf(gl)
    m.hi['dark'].append(gl)
    for k in range(8):
        t = 2 * math.pi * k / 8
        m.bolt((0.085 * math.cos(t), yf - 0.012, 1.6 + 0.085 * math.sin(t)), (0, -1, 0), 0.006, 0.006)
    for sx, z in ((1, 0.5), (1, 1.75), (-1, 0.9), (1, 1.12)):                           # dogs
        m.plate((0.09, 0.016, 0.03), (sx * (lw / 2 - 0.03), yf - 0.01, z), part=1, lo=False, layer='steel', bev=0.003)
        m.bolt((sx * (lw / 2 - 0.06), yf - 0.018, z), (0, -1, 0), 0.009, 0.008)
    wc = (0.0, yf - 0.05, 0.98)                                                         # handwheel on its spindle
    m.rod([(0, yf, 0.98), (0, yf - 0.05, 0.98)], 0.016, part=1, lo=5, layer='steel')
    wheel(m, wc, 0.13, 2)
    hx = -lw / 2 - 0.004
    for hz in (0.35, 1.05, 1.75):                                                       # hinges
        m.rod([(hx, yf + 0.005, hz - 0.06), (hx, yf + 0.005, hz + 0.06)], 0.016, part=1, lo=6, layer='steel')
        m.plate((0.1, 0.008, 0.08), (hx + 0.055, yf - 0.002, hz), part=1, lo=False, layer='steel')
    m.finish(cage=0.012, ray=0.03, ao_dist=0.25, parts={'frame': (0, (0, 0, 0)), 'leaf': (1, (hx, yf + 0.005, 0.0)), 'wheel': (2, wc)})


def cabinet(name='plant-wardrobe'):
    """Switchgear cabinet to hide in: two tall doors with louvres, T-handles and a hazard plate, a
    plinth, a cable trunk on top. Parts: body, door-l, door-r (each hung on its outer edge)."""
    W, D, H = 0.88, 0.50, 1.96
    m = plant(name, 303, paint=CAB, grime=0.4, foot=0.3)
    yf = -0.225
    m.plate((W - 0.04, 0.42, 0.09), (0, 0.03, 0.045), layer='steel')                    # plinth
    m.plate((W, 0.455, H - 0.17), (0, 0.0225, 0.09 + (H - 0.17) / 2), bev=0.005)
    m.plate((W - 0.2, 0.3, 0.08), (0, 0.05, H - 0.04), bev=0.004)                       # cable trunk
    for x in (-0.2, 0.0, 0.2):
        m.rod([(x, 0.05, H - 0.08), (x, 0.05, H - 0.0)], 0.022, lo=0, layer='black')
    m.plate((0.03, 0.02, H - 0.24), (0, yf + 0.008, 1.0))                               # mullion
    dw, dh, dz = W / 2 - 0.024, H - 0.25, 0.125
    hinge = {}
    for sx, part in ((-1, 1), (1, 2)):
        xc = sx * (dw / 2 + 0.017)
        m.plate((dw, 0.022, dh), (xc, yf + 0.011, dz + dh / 2), part=part, bev=0.004)
        m.plate((dw - 0.1, 0.006, 0.7), (xc, yf - 0.001, 0.62), part=part, lo=False, bev=0.003)          # pressed panels
        m.plate((dw - 0.1, 0.006, 0.42), (xc, yf - 0.001, 1.3), part=part, lo=False, bev=0.003)
        hinge[part] = (sx * (W / 2 - 0.004), yf, 0.0)
        for k in range(6):                                                              # louvres
            zc = dz + dh - 0.24 + k * 0.034
            m.plate((dw - 0.13, 0.004, 0.018), (xc, yf + 0.001, zc - 0.012), part=part, lo=False, layer='dark')
            m.plate((dw - 0.11, 0.0035, 0.024), (xc, yf - 0.007, zc), (R(-32), 0, 0), part=part, lo=False)
        hx = xc - sx * (dw / 2 - 0.05)                                                  # T-handle
        m.rod([(hx, yf, 1.0), (hx, yf - 0.04, 1.0)], 0.012, part=part, lo=5, layer='steel')
        m.rod([(hx - 0.045, yf - 0.04, 1.0), (hx + 0.045, yf - 0.04, 1.0)], 0.011, part=part, lo=5, layer='black')
        m.hi['steel'].append(C.torus('rose', 0.022, 0.005, (hx, yf - 0.002, 1.0), (R(90), 0, 0), major=24, minor=6))
        for hz in (dz + 0.18, dz + dh / 2, dz + dh - 0.18):
            hxp = sx * (W / 2 - 0.008)
            m.rod([(hxp, yf - 0.005, hz - 0.05), (hxp, yf - 0.005, hz + 0.05)], 0.01, part=part, lo=5, layer='steel')
    px = -(dw / 2 + 0.017)                                                              # hazard plate on the left door
    m.plate((0.17, 0.004, 0.17), (px, yf - 0.005, 1.3), part=1, lo=False, layer='paint2', bev=0.002)
    trefoil(m, lambda u, v: (px + u, yf - 0.0085, 1.3 + v), 0.06, (0, -1, 0))
    for k, lay in enumerate(('paint3', 'black', 'black')):                              # pilot lamps on the right door
        ln = C.uvsphere('lens', 0.013, ((dw / 2 + 0.017) - 0.05 + 0.05 * k, yf - 0.004, 1.42), (1, 0.6, 1), segs=14, rings=8)
        C.apply_tf(ln)
        m.hi[lay].append(ln)
    m.finish(minor=lambda c, n: n.y > 0.7 or n.z < -0.7, cage=0.012, ray=0.03, ao_dist=0.3,
             parts={'body': (0, (0, 0, 0)), 'door-l': (1, hinge[1]), 'door-r': (2, hinge[2])})


def portal(name='plant-portal'):
    """Steel doorway frame for an opening without a door: channel jambs, a head beam on riveted
    gussets, hazard bars on the head and the lower jambs."""
    W, H, D = 0.95, 2.07, 0.2
    m = plant(name, 305, grime=0.4, foot=0.3)
    for sx in (-1, 1):
        x = sx * (W / 2 - 0.05)
        m.plate((0.1, D, H - 0.12), (x, 0, (H - 0.12) / 2), bev=0.004)
        m.plate((0.103, 0.004, 0.9), (x, -D / 2 - 0.001, 0.55), lo=False, layer='paint2')
        stripes(m, x, 0.55, 0.103, 0.9, -D / 2 - 0.0035, n=1)
        m.plate((0.16, 0.012, 0.16), (sx * (W / 2 - 0.13), -D / 2 + 0.006, H - 0.2), (0, 0, 0), lo=False, bev=0.003)      # gusset
        for dx, dz in ((0, 0.05), (0, -0.05), (0.05, 0.05), (-0.05, -0.05)):
            m.rivet((sx * (W / 2 - 0.13) + dx, -D / 2 - 0.001, H - 0.2 + dz), (0, 1, 0), 0.007)
        m.plate((0.1, D + 0.04, 0.014), (x, 0, 0.007), layer='steel')
    m.plate((W, D, 0.12), (0, 0, H - 0.06), bev=0.004)
    m.plate((W - 0.04, 0.004, 0.085), (0, -D / 2 - 0.001, H - 0.06), lo=False, layer='paint2')
    stripes(m, 0, H - 0.06, W - 0.04, 0.085, -D / 2 - 0.0035, n=9)
    m.finish(cage=0.012, ray=0.03, ao_dist=0.25)


# ------------------------------------------------------------------ furniture
def bench(name='plant-table'):
    """Steel workbench: a plate top with an upstand at the back, angle-iron legs, a lower shelf, one
    drawer."""
    W, D, H = 0.68, 0.57, 0.74
    m = plant(name, 307, grime=0.35, foot=0.25)
    m.plate((W, D, 0.022), (0, 0, H - 0.011), layer='steel', bev=0.003)
    m.plate((W, 0.012, 0.07), (0, D / 2 - 0.006, H + 0.03), bev=0.002)
    for sx in (-1, 1):
        for sy in (-1, 1):
            m.plate((0.04, 0.04, H - 0.022), (sx * (W / 2 - 0.03), sy * (D / 2 - 0.03), (H - 0.022) / 2), bev=0.003)
        m.plate((0.03, D - 0.1, 0.03), (sx * (W / 2 - 0.03), 0, 0.2))
    m.plate((W - 0.07, D - 0.07, 0.014), (0, 0, 0.215), bev=0.002)                      # shelf
    for sy in (-1, 1):
        m.plate((W - 0.1, 0.03, 0.05), (0, sy * (D / 2 - 0.03), H - 0.05))
    m.plate((0.34, 0.02, 0.1), (-0.1, -D / 2 + 0.02, H - 0.085), bev=0.003)              # drawer front
    m.rod([(-0.17, -D / 2 + 0.01, H - 0.085), (-0.17, -D / 2 - 0.015, H - 0.085), (-0.03, -D / 2 - 0.015, H - 0.085), (-0.03, -D / 2 + 0.01, H - 0.085)], 0.006,
          lo=0, layer='steel')
    m.finish(cage=0.01, ray=0.025, ao_dist=0.2)


def chair(name='plant-chair'):
    """Operator's chair: five stout tube legs with a foot ring, a pillar, a round seat and a curved
    back pad carried on two bent tubes."""
    m = plant(name, 309, grime=0.3)
    for k in range(5):
        t = 2 * math.pi * k / 5 + 0.3
        m.rod([(0, 0, 0.09), (0.225 * math.cos(t), 0.225 * math.sin(t), 0.035)], 0.021, lo=5)
        m.rod([(0.225 * math.cos(t), 0.225 * math.sin(t), 0.035), (0.225 * math.cos(t), 0.225 * math.sin(t), 0.0)], 0.017, lo=0, layer='black')
    m.rod([(0, 0, 0.06), (0, 0, 0.44)], 0.026, lo=8, layer='steel')
    turned(m, [(0.034, 0.06), (0.05, 0.06), (0.034, 0.13)], ls=0)
    fr = [C.torus('footring', 0.15, 0.009, (0, 0, 0.23), major=mj, minor=mn) for mj, mn in ((40, 8), (14, 4))]       # foot ring
    m.add(fr[0], fr[1], layer='steel')
    for k in range(3):
        t = 2 * math.pi * k / 3 + 0.9
        m.rod([(0, 0, 0.23), (0.15 * math.cos(t), 0.15 * math.sin(t), 0.23)], 0.006, lo=3, layer='steel')
    turned(m, [(0.0005, 0.44), (0.19, 0.44), (0.2, 0.455), (0.2, 0.485), (0.17, 0.505), (0.0005, 0.512)], layer='black', hs=40, ls=18)       # seat
    for sx in (-1, 1):                                                                  # two bent tubes carry the back
        m.rod([(sx * 0.11, 0.13, 0.45), (sx * 0.11, 0.235, 0.47), (sx * 0.11, 0.25, 0.8)], 0.012, lo=5, layer='steel')
    for dx, a in ((-0.115, -22), (0.0, 0), (0.115, 22)):                                # the pad, in three facets round the sitter's back
        y = 0.238 - 0.022 * (dx != 0)
        hb = C.box('hi-back', (0.125, 0.045, 0.21), (dx, y, 0.8), (0, 0, R(a)))
        C.bevel(hb, 0.018, 3, 40)
        m.add(hb, C.box('lo-back', (0.125, 0.045, 0.21), (dx, y, 0.8), (0, 0, R(a))), layer='black')
    m.finish(cage=0.008, ray=0.02, ao_dist=0.15)


def crate(name='plant-box'):
    """Transit case: an olive steel box with corner straps, two toggle latches, drop handles, a yellow
    band and the hazard sign."""
    W, D, H = 0.45, 0.42, 0.36
    m = plant(name, 311, paint=(0.0135, 0.016, 0.0068), chips=0.75, rust=0.7, grime=0.3, foot=0.2)
    m.plate((W, D, H - 0.09), (0, 0, (H - 0.09) / 2), bev=0.006)
    m.plate((W + 0.012, D + 0.012, 0.085), (0, 0, H - 0.0425), bev=0.008)               # lid
    yf = -D / 2
    m.plate((W + 0.002, 0.004, 0.07), (0, yf - 0.001, 0.13), lo=False, layer='paint2')  # yellow band, front
    m.plate((0.11, 0.004, 0.11), (0.1, yf - 0.003, 0.14), lo=False, layer='paint2', bev=0.002)
    trefoil(m, lambda u, v: (0.1 + u, yf - 0.0065, 0.14 + v), 0.04, (0, -1, 0))
    for sx in (-1, 1):
        m.plate((0.03, D + 0.006, H - 0.09), (sx * (W / 2 - 0.02), 0, (H - 0.09) / 2), lo=False, layer='steel', bev=0.002)        # straps
        m.plate((0.05, 0.01, 0.08), (sx * 0.13, yf - 0.006, H - 0.1), lo=False, layer='steel', bev=0.002)                        # latches
        m.rod([(sx * 0.13 - 0.015, yf - 0.012, H - 0.075), (sx * 0.13 + 0.015, yf - 0.012, H - 0.075)], 0.005, lo=0, layer='steel')
        hx = sx * (W / 2 + 0.004)                                                       # drop handles
        m.rod([(hx, -0.07, 0.2), (hx + sx * 0.03, -0.07, 0.16), (hx + sx * 0.03, 0.07, 0.16), (hx, 0.07, 0.2)], 0.007, lo=3, layer='steel')
    for sx in (-1, 1):
        for sy in (-1, 1):
            m.rivet((sx * (W / 2 - 0.02), sy * (D / 2 + 0.003), 0.04), (0, 1, 0), 0.006, 'steel')
    m.finish(cage=0.018, ray=0.036, ao_dist=0.15)


# ------------------------------------------------------------------ small things
def key(name='plant-key'):
    """Cabinet key: a round bow, a long shank and a stepped bit, with a large red tag on a split
    ring so it is seen from down the corridor. Hangs upright."""
    m = plant(name, 313, chips=0.4, rust=0.5, grime=0.0)
    m.rod([(0, 0, 0.0), (0, 0, 0.142)], 0.0075, lo=6, layer='steel')
    bow = [C.torus('bow', 0.03, 0.0075, (0, 0, 0.17), (R(90), 0, 0), major=mj, minor=mn) for mj, mn in ((36, 8), (12, 4))]
    for o in bow:
        C.apply_tf(o)
    m.add(bow[0], bow[1], layer='steel')
    m.plate((0.034, 0.007, 0.02), (0.02, 0, 0.012), layer='steel', bev=0.0015)          # the bit, stepped
    m.plate((0.02, 0.007, 0.016), (0.013, 0, 0.038), layer='steel', bev=0.0015)
    rg = [C.torus('ring', 0.016, 0.0022, (0.034, -0.004, 0.148), (R(90), 0, R(70)), major=mj, minor=mn) for mj, mn in ((32, 6), (10, 3))]
    for o in rg:
        C.apply_tf(o)
    m.add(rg[0], rg[1], layer='steel')
    turned(m, [(0.0005, -0.0025), (0.034, -0.0025), (0.034, 0.0025), (0.0005, 0.0025)], (0.044, -0.009, 0.1), 'y', 'paint3', hs=32, ls=14)      # tag
    m.finish(cage=0.003, ray=0.008, ao_dist=0.03)


def lamp(name='plant-lamp'):
    """Bulkhead lamp for a wall: a cast back box, a glass dome in a wire guard, conduit going up. The
    glass has an emissive map."""
    m = plant(name, 315, grime=0.2)
    m.plate((0.15, 0.04, 0.2), (0, 0.08, 0.13), bev=0.006)
    turned(m, [(0.06, 0.0), (0.07, 0.01), (0.07, 0.04)], (0, 0.06, 0.13), 'y', ls=10)
    m.hi['paint'][-1].data.transform(__import__('mathutils').Matrix.Scale(-1, 4, (0, 1, 0)) @ __import__('mathutils').Matrix.Translation((0, -0.12, 0)))
    m.lo[-1].data.transform(__import__('mathutils').Matrix.Scale(-1, 4, (0, 1, 0)) @ __import__('mathutils').Matrix.Translation((0, -0.12, 0)))
    C.fix_normals(m.hi['paint'][-1])
    C.fix_normals(m.lo[-1])
    for sg, rg, lo_ in ((28, 14, False), (16, 8, True)):
        g = C.uvsphere('glass', 0.058, (0, 0.02, 0.13), (1, 1.25, 1), segs=sg, rings=rg)
        C.apply_tf(g)
        if lo_:
            m._lo(g, 0)
        else:
            m.hi['glow'].append(g)
    for k in range(4):                                                                  # guard
        t = k * math.pi / 2 + math.pi / 4
        m.rod([(0.068 * math.cos(t), 0.06, 0.13 + 0.068 * math.sin(t)), (0.066 * math.cos(t), -0.01, 0.13 + 0.066 * math.sin(t)), (0, -0.066, 0.13)], 0.006, lo=4,
              layer='steel', sides=8)
    hoop = [C.torus('hoop', 0.066, 0.006, (0, 0.0, 0.13), (R(90), 0, 0), major=mj, minor=mn) for mj, mn in ((32, 6), (12, 4))]      # the guard is real geometry: baked flat it vanished
    for o in hoop:
        C.apply_tf(o)
    m.add(hoop[0], hoop[1], layer='steel')
    m.rod([(0, 0.08, 0.23), (0, 0.08, 0.33)], 0.012, lo=5, layer='steel')
    m.glow = (1.0, 0.82, 0.5)
    m.finish(minor=lambda c, n: n.y > 0.7 and c.y > 0.095, cage=0.006, ray=0.016, ao_dist=0.06)


def wall_strip(name='plant-wall-strip'):
    """Tube light for a wall, in place of a torch: a steel channel, two lampholders, a bare tube
    with blackened ends behind a wire guard, conduit going up. The tube has an emissive map; the
    game makes it flicker."""
    m = plant(name, 327, paint=(0.03, 0.031, 0.03), rust=0.75, grime=0.25)
    L = 0.62
    m.plate((L, 0.045, 0.075), (0, 0.045, 0.06), bev=0.004)
    m.plate((L - 0.04, 0.004, 0.11), (0, 0.021, 0.06), lo=False, layer='paint2', bev=0.002)       # reflector
    m.rod([(-0.26, -0.005, 0.06), (0.26, -0.005, 0.06)], 0.014, lo=6, layer='glow', sides=20)
    for sx in (-1, 1):
        m.plate((0.035, 0.05, 0.04), (sx * 0.275, 0.0, 0.06), layer='black', bev=0.003)
        m.rod([(sx * 0.255, -0.005, 0.06), (sx * 0.225, -0.005, 0.06)], 0.0145, lo=0, layer='black', sides=20)      # burnt ends of the tube
    for x in (-0.15, 0.0, 0.15):
        m.rod([(x, 0.02, 0.11), (x, -0.03, 0.095), (x, -0.03, 0.025), (x, 0.02, 0.01)], 0.003, lo=0, layer='steel', sides=6)
    m.rod([(0.2, 0.045, 0.095), (0.2, 0.045, 0.2)], 0.011, lo=5, layer='steel')
    m.paint2 = (0.05, 0.05, 0.047)
    m.glow = (1.0, 1.0, 1.0)
    m.finish(minor=lambda c, n: n.y > 0.7 and c.y > 0.065, cage=0.006, ray=0.016, ao_dist=0.05)


def helmet(name='plant-helmet'):
    """Hard hat: a yellow shell with a peak, three ribs over the crown, scuffed and cracked."""
    m = plant(name, 317, paint=(0.115, 0.072, 0.005), chips=0.6, rust=0.0, grime=0.2)
    peak = lambda a, z, r: r * (1 + (0.32 * max(math.cos(a + math.pi / 2), 0) ** 2 if z < 0.018 else 0.0)) * (1.12 if abs(math.sin(a)) > 0 else 1) ** (0 if z < 0 else 1) \
        / (1.0 + 0.1 * abs(math.cos(a)))
    prof = [(0.132, 0.0), (0.134, 0.008), (0.112, 0.016), (0.108, 0.05), (0.098, 0.09), (0.075, 0.122), (0.04, 0.14), (0.0005, 0.146)]
    turned(m, prof, hs=48, ls=24, rfun=peak)
    turned(m, [(0.0005, 0.0), (0.124, 0.0), (0.124, 0.004), (0.0005, 0.004)], layer='dark', hs=32, ls=12)       # the dark inside
    for dx in (0.0,):                                                                   # one ridge over the crown
        pts = [(dx, -0.1 * math.cos(t) * 1.05, 0.02 + 0.13 * math.sin(t)) for t in np.linspace(0.25, math.pi - 0.25, 9)]
        m.rod(pts, 0.011, lo=4, sides=10, flat=0.7)
    m.finish(cage=0.006, ray=0.016, ao_dist=0.05)


def flask(name='plant-flask'):
    """Vacuum flask: a dented steel bottle with a screw cup and a carrying strap lug."""
    m = plant(name, 319, paint=(0.008, 0.016, 0.014), chips=0.7, rust=0.5, grime=0.2)
    turned(m, [(0.0005, 0.0), (0.04, 0.0), (0.043, 0.006), (0.043, 0.19), (0.036, 0.205)], hs=32, ls=10)
    turned(m, [(0.036, 0.205), (0.039, 0.21), (0.039, 0.265), (0.034, 0.272), (0.0005, 0.274)], layer='steel', hs=32, ls=10)
    for z in (0.03, 0.17):
        m.hi['steel'].append(C.torus('band', 0.0435, 0.003, (0, 0, z), major=32, minor=6))
    m.rod([(0.043, 0, 0.16), (0.07, 0, 0.14), (0.07, 0, 0.07), (0.043, 0, 0.05)], 0.006, lo=3, layer='black', flat=0.5)
    m.finish(cage=0.004, ray=0.012, ao_dist=0.04)


def toolbox(name='plant-toolbox'):
    """Steel toolbox: a red barn-lid box, a round bar handle, two latches, a dented corner."""
    m = plant(name, 321, paint=RED, chips=0.85, rust=0.8, grime=0.3, foot=0.1)
    W, D = 0.42, 0.2
    m.plate((W, D, 0.13), (0, 0, 0.065), bev=0.005)
    for hi_ in (True, False):                                                           # the lid: a low roof
        v = [(-W / 2, -D / 2, 0.13), (W / 2, -D / 2, 0.13), (W / 2, D / 2, 0.13), (-W / 2, D / 2, 0.13),
             (-W / 2, -D / 4, 0.2), (W / 2, -D / 4, 0.2), (W / 2, D / 4, 0.2), (-W / 2, D / 4, 0.2)]
        ob = C.mesh_obj('lid', v, [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (2, 3, 7, 6), (1, 2, 6, 5), (3, 0, 4, 7)])
        C.fix_normals(ob)
        if hi_:
            C.bevel(ob, 0.005, 2, 40)
            m.hi['paint'].append(ob)
        else:
            m._lo(ob, 0)
    m.rod([(-0.13, 0, 0.2), (-0.13, 0, 0.245), (0.13, 0, 0.245), (0.13, 0, 0.2)], 0.008, lo=4, layer='steel')
    for sx in (-1, 1):
        m.plate((0.035, 0.008, 0.06), (sx * 0.12, -D / 2 - 0.004, 0.125), lo=False, layer='steel', bev=0.002)
        m.rod([(sx * (W / 2 + 0.001), -0.05, 0.13), (sx * (W / 2 + 0.001), 0.05, 0.13)], 0.006, lo=0, layer='steel')
    m.finish(cage=0.006, ray=0.016, ao_dist=0.08)


def extinguisher(name='plant-extinguisher'):
    """Fire extinguisher on a wall bracket: a red cylinder, a brass head with a lever and gauge, a
    black hose clipped to its side, a blank band where the label was."""
    m = plant(name, 323, paint=RED, chips=0.7, rust=0.6, grime=0.25)
    r, z0, z1 = 0.075, 0.03, 0.5
    turned(m, capsule(r, z0, z1, d=0.04), hs=40, ls=12, lo_prof=capsule(r, z0, z1, d=0.04, n=3))
    turned(m, [(0.06, 0.0), (0.066, 0.004), (0.066, 0.035)], layer='black', ls=10)      # foot ring
    turned(m, [(r + 0.002, 0.24), (r + 0.002, 0.36)], layer='paint2', hs=40, ls=0)
    turned(m, [(0.022, 0.49), (0.022, 0.53), (0.03, 0.535), (0.03, 0.56), (0.0005, 0.565)], layer='brass', hs=24, ls=8)
    m.rod([(0, 0.0, 0.56), (0, -0.1, 0.6)], 0.007, lo=3, layer='black', flat=2.2)       # lever
    m.rod([(0, 0.0, 0.545), (0, -0.09, 0.54)], 0.007, lo=3, layer='steel', flat=2.0)    # carrying handle
    m.rod([(0.028, 0, 0.545), (0.05, 0, 0.545)], 0.016, lo=0, layer='brass')            # gauge
    m.rod([(-0.03, 0, 0.53), (-0.09, 0, 0.5), (-0.092, 0, 0.3), (-0.085, -0.01, 0.16)], 0.011, lo=5, layer='black', sides=12)       # hose
    m.rod([(-0.085, -0.01, 0.16), (-0.085, -0.012, 0.1)], 0.015, lo=5, layer='black')
    m.plate((0.05, 0.012, 0.36), (0, r + 0.02, 0.3), layer='steel')                     # bracket
    m.hi['steel'].append(C.torus('strap', r + 0.004, 0.006, (0, 0, 0.42), major=40, minor=6))
    m.plate((0.1, 0.04, 0.008), (0, r + 0.0, 0.026), layer='steel')
    m.finish(minor=lambda c, n: n.y > 0.7 and c.y > r + 0.024, cage=0.006, ray=0.016, ao_dist=0.08)


def meter(name='plant-geiger'):
    """Radiation meter: an olive box with its lit dial, two knobs and a pilot lamp on the front, a
    yellow band, a carrying handle, and a probe on a coiled lead clipped to the back. The dial and
    lamp have an emissive map."""
    m = plant(name, 325, paint=OLIVE, chips=0.6, rust=0.4, grime=0.2)
    W, D, H = 0.2, 0.1, 0.12
    yf = -D / 2
    m.plate((W, D, H), (0, 0, H / 2), bev=0.006)
    m.plate((W + 0.003, D + 0.003, 0.018), (0, 0, 0.018), lo=False, layer='paint2', bev=0.001)   # yellow band
    m.plate((0.1, 0.008, 0.076), (-0.04, yf - 0.003, 0.066), layer='steel', bev=0.002)            # dial bezel, proud of the face
    dial = C.box('dial', (0.084, 0.004, 0.06), (-0.04, yf - 0.0075, 0.066))
    m.hi['glow'].append(dial)
    m.plate((0.002, 0.003, 0.042), (-0.032, yf - 0.0095, 0.062), (0, R(35), 0), lo=False, layer='dark')      # needle
    for k in range(5):                                                                              # scale marks
        m.plate((0.002, 0.003, 0.008), (-0.07 + 0.015 * k, yf - 0.0095, 0.088), lo=False, layer='dark')
    for x in (0.035, 0.072):
        m.rod([(x, yf, 0.085), (x, yf - 0.018, 0.085)], 0.013, lo=6, layer='black', sides=14)       # knobs
    ln = C.uvsphere('lens', 0.009, (0.053, yf - 0.002, 0.04), (1, 0.7, 1), segs=12, rings=8)
    C.apply_tf(ln)
    m.hi['glow'].append(ln)
    m.rod([(-0.085, 0, H), (-0.085, 0, H + 0.045), (0.085, 0, H + 0.045), (0.085, 0, H)], 0.006, lo=4, layer='steel')       # handle
    yb = D / 2 + 0.018
    m.rod([(-0.07, yb, 0.06), (0.07, yb, 0.06)], 0.014, lo=6, layer='steel', sides=16)             # probe, clipped to the back
    for x in (-0.04, 0.04):
        m.plate((0.012, 0.022, 0.034), (x, D / 2 + 0.01, 0.06), lo=False, layer='steel', bev=0.002)
    lead = [(0.07 + 0.012 * (k / 12), yb + 0.012 * math.sin(k * 1.9), 0.06 + 0.012 * math.cos(k * 1.9) - 0.003 * k) for k in range(13)] + [(W / 2, 0.02, 0.03)]
    m.rod(lead, 0.0035, lo=0, layer='black', sides=6)
    m.glow = (0.4, 1.0, 0.35)
    m.finish(cage=0.004, ray=0.012, ao_dist=0.04)


BUILD = {'plant-wall-strip': wall_strip, 'plant-door': door, 'plant-wardrobe': cabinet, 'plant-portal': portal, 'plant-table': bench, 'plant-chair': chair, 'plant-box': crate,
         'plant-key': key, 'plant-lamp': lamp, 'plant-helmet': helmet, 'plant-flask': flask, 'plant-toolbox': toolbox,
         'plant-extinguisher': extinguisher, 'plant-geiger': meter}

if __name__ == '__main__':
    for nm in C.arg():
        C.reset()
        BUILD[nm]()
