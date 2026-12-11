"""Metalwork: keys and the Service Wing's steel fittings (old power-plant style: thick enamel paint,
chipped to rust, rivets, bakelite, conduit).
Usage: blender -b --python props_e.py -- key|service-key|service-locker|service-breaker|service-door"""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import bpy
import ctlib as C
from props_d import chip, dense, co_get, co_set

PLANT_GREEN = (0.0085, 0.013, 0.0105)      # the dull grey-green of old switchgear
PLANT_GREY = (0.011, 0.012, 0.0125)


def edge_mask(nb, radius=0.005):
    """1 near any edge, 0 on flat metal; works on plain boxes (no dense mesh needed)."""
    bev = nb.n('ShaderNodeBevel', Radius=radius, _samples=8).outputs['Normal']
    dot = nb.n('ShaderNodeVectorMath', _operation='DOT_PRODUCT')
    nb.set(dot.inputs[0], bev)
    nb.set(dot.inputs[1], nb.n('ShaderNodeNewGeometry').outputs['Normal'])
    return nb.mr(dot.outputs['Value'], 0.992, 0.9, 0, 1)


def paint_s(nb, paint, seed=0.0, chips=0.5, rust=0.5, grime=0.35, size=1.0, foot=0.0):
    """Old enamel on steel: faded unevenly, flaked off at edges and in patches down to rusting
    metal, rust bleeding and running from the bare places, dirt low down."""
    co = nb.co(1, loc=(seed, seed * 1.3, seed * 0.7))
    z = nb.xyz()[2]
    big, mid, fine = nb.noise(co, 4, 5, 0.6), nb.noise(co, 22 / size, 5, 0.65), nb.noise(co, 150, 4, 0.6)
    col = nb.scale(paint, nb.mr(big, 0.2, 0.8, 0.75, 1.25))
    edge = edge_mask(nb)
    cn = nb.math('ADD', nb.math('ADD', nb.math('MULTIPLY', mid, 0.6), nb.math('MULTIPLY', fine, 0.4)),
                 nb.math('MULTIPLY', nb.math('SUBTRACT', big, 0.5), 0.6))
    t = 0.74 - 0.14 * chips
    flake = nb.math('MAXIMUM', nb.mr(cn, t, t + 0.012, 0, 1),
                    nb.math('MULTIPLY', edge, nb.mr(cn, 0.44, 0.5, 0, 1)))
    rm = nb.mr(nb.noise(co, 34, 4, 0.7), 0.35, 0.65, 0, 1)
    metal = nb.scale(nb.mix(rm, (0.009, 0.0085, 0.008), (0.024, 0.0105, 0.0045)), nb.mr(fine, 0.2, 0.8, 0.7, 1.3))
    halo = nb.math('MULTIPLY', nb.mr(cn, t - 0.11, t, 0, 1), rust * 0.75)                         # rust creeping under the paint
    col = nb.mix(halo, col, (0.017, 0.008, 0.0035))
    run = nb.math('MULTIPLY', nb.mr(nb.noise(nb.co((1, 1, 0.045), loc=(seed, 0, 0)), 46, 4, 0.6), 0.56, 0.74, 0, 1),
                  nb.mr(nb.noise(co, 3, 3, 0.5), 0.42, 0.6, 0, rust))                             # runs down the face
    col = nb.mix(nb.math('MULTIPLY', run, 0.65), col, (0.014, 0.007, 0.0035))
    if foot:                                                                                   # rust blooming up from a wet floor
        low = nb.math('MULTIPLY', nb.mr(z, 0.0, foot, 1, 0, 'SMOOTHSTEP'), nb.mr(nb.noise(co, 9, 4, 0.6), 0.3, 0.62, 0, 1))
        col = nb.mix(nb.math('MULTIPLY', low, 0.85), col, (0.016, 0.0075, 0.0032))
    col = nb.mix(flake, col, metal)
    dirt = nb.math('MULTIPLY', nb.mr(z, 0.0, grime, 1, 0, 'SMOOTHSTEP'), nb.mr(mid, 0.25, 0.7, 0.5, 1))
    col = nb.mix(nb.math('MULTIPLY', dirt, 0.85), col, (0.004, 0.0035, 0.003))
    up = nb.n('ShaderNodeSeparateXYZ', Vector=nb.n('ShaderNodeNewGeometry').outputs['Normal']).outputs['Z']
    dust = nb.math('MULTIPLY', nb.mr(up, 0.6, 0.95, 0, 1), nb.mr(mid, 0.3, 0.7, 0.4, 0.8))
    col = nb.mix(dust, col, (0.02, 0.018, 0.015))
    r = nb.mixf(flake, nb.mr(fine, 0.3, 0.7, 0.4, 0.58), nb.mixf(rm, 0.42, 0.93))
    r = nb.mixf(nb.math('MAXIMUM', nb.math('MULTIPLY', dirt, 0.8), dust), r, 0.95)
    h = nb.math('SUBTRACT', nb.math('MULTIPLY', fine, 0.00015), nb.math('MULTIPLY', flake, 0.0005))
    h = nb.math('ADD', h, nb.math('MULTIPLY', nb.math('MULTIPLY', flake, rm), nb.math('MULTIPLY', fine, 0.0006)))
    return col, r, h


def steel_mat(name, seed=0.0, rust=0.4, edge=0.003, shine=0.32):
    """Bare worked steel: dark, burnished on the edges, rust in the low places."""
    nb = C.NB(name)
    col, r, h = C.iron_s(nb, base=(0.006, 0.006, 0.0065), rust=(0.02, 0.009, 0.004), rust_amt=rust, seed=seed)
    edge = edge_mask(nb, edge)
    col = nb.mix(nb.math('MULTIPLY', edge, 0.5 if shine < 0.4 else 0.2), col, (0.017, 0.017, 0.018))
    r = nb.mixf(edge, r, shine)
    return nb.finish(col, r, h, bump=1.2)


def brass_mat(name, seed=0.0, bright=1.0, edge=0.003, tarnish=0.0, verdigris=0.35, tone=None):
    """Old brass or gilt bronze: brown tarnish, bright yellow where it is handled."""
    nb = C.NB(name)
    co = nb.co(1, loc=(seed, seed, seed))
    n1, n2 = nb.noise(co, 30, 5, 0.6), nb.noise(co, 220, 4, 0.65)
    col = nb.ramp(n1, [(0.3, (0.012, 0.007, 0.002)), (0.55, (0.03, 0.019, 0.005)), (0.8, (0.055, 0.036, 0.009))])
    edge = edge_mask(nb, edge)
    worn = nb.math('MAXIMUM', nb.math('MULTIPLY', edge, 0.85), nb.mr(n1, 0.62, 0.8, 0, 0.7)) if not tarnish else nb.mr(n1, 0.68, 0.85, 0, 0.45)
    if tarnish:                                                                                # an old key: brown all over, yellow only where a thumb rubs
        col = nb.scale(col, 0.55)
    col = nb.mix(worn, col, tuple(c * bright for c in (0.16, 0.105, 0.026)))
    pit = nb.mr(nb.voronoi(co, 300, 'F1'), 0.0, 0.1, 1, 0)
    col = nb.mix(nb.math('MULTIPLY', pit, 0.6), col, (0.006, 0.006, 0.003))
    verd = nb.mr(nb.noise(co, 12, 4, 0.6), 0.6 - 0.2 * (verdigris - 0.35), 0.72 - 0.2 * (verdigris - 0.35), 0, verdigris)
    col = nb.mix(nb.math('MULTIPLY', verd, nb.math('SUBTRACT', 1.0, worn)), col, (0.012, 0.02, 0.014))
    r = nb.mixf(worn, nb.mr(n2, 0.3, 0.7, 0.5, 0.7) if not tarnish else nb.mr(n2, 0.3, 0.7, 0.62, 0.8), 0.28 if not tarnish else 0.48)
    h = nb.math('SUBTRACT', nb.math('MULTIPLY', n2, 0.0003), nb.math('MULTIPLY', pit, 0.0004))
    if tone is not None:                  # bronze and copper: the same metal, redder
        col = nb.mix(1.0, col, tone, blend='MULTIPLY')
    return nb.finish(col, r, h, bump=1.2, ao=tarnish, ao_dist=0.012)      # tarnish: black in every recess


def flat_mat(name, col, rough=0.6):
    nb = C.NB(name)
    return nb.finish(col, rough)


class Metal:
    """Fabricated steelwork from plates, rods and rivets. Layers: 'paint', 'steel' (bare), 'brass',
    'dark' (openings), 'black' (bakelite, rubber). Small fittings are high-poly only and bake in."""

    def __init__(self, name, seed=1, paint=PLANT_GREEN, chips=0.5, rust=0.5, grime=0.35, size=1.0, foot=0.0):
        self.name, self.seed, self.paint = name, seed, paint
        self.kw = dict(chips=chips, rust=rust, grime=grime, size=size, foot=foot)
        self.hi = {k: [] for k in ('paint', 'paint2', 'paint3', 'steel', 'brass', 'dark', 'black', 'glow', 'white', 'mirror')}
        self.paint2, self.paint3 = (0.075, 0.05, 0.004), (0.05, 0.006, 0.004)      # second and third enamel: safety yellow, signal red
        self.glow = (0.73, 0.95, 0.89)            # colour of anything on the 'glow' layer (lamp glass, pilot lights)
        self.lo = []

    def _lo(self, ob, part):
        C.part_id(ob, part)
        self.lo.append(ob)

    def plate(self, size, loc, rot=(0, 0, 0), part=0, lo=True, layer='paint', bev=0.0018, fine=0.0):
        h = C.box('hi', size, loc, rot)
        C.bevel(h, min(bev, min(size) * 0.3), 2, 40)
        if fine:
            C.mod(h, 'SUBSURF', subdivision_type='SIMPLE', levels=max(1, math.ceil(math.log2(max(size) / fine))))
        self.hi[layer].append(h)
        if lo:
            l = C.box('lo', size, loc, rot)        # no chamfer on the game mesh: the thin strips bake as rows of dark dashes
            self._lo(l, part)
        return h

    def rod(self, pts, r, part=0, lo=6, layer='paint', sides=20, flat=1.0):
        if len(pts) > 2:        # bent rod: round the corners a little
            P = np.array(pts, float)
            pts_h = [tuple(P[0])]
            for i in range(1, len(P) - 1):
                a, b = P[i] + (P[i - 1] - P[i]) * 0.25, P[i] + (P[i + 1] - P[i]) * 0.25
                pts_h += [tuple(a), tuple(P[i] * 0.5 + (a + b) * 0.25), tuple(b)]
            pts_h.append(tuple(P[-1]))
        else:
            pts_h = pts
        h = C.sweep('hi-rod', pts_h, r, sides, flat=flat)
        C.smooth(h, 50)
        self.hi[layer].append(h)
        if lo:
            self._lo(C.sweep('lo-rod', pts, r, lo, flat=flat), part)
        return h

    def rivet(self, loc, normal, r=0.006, layer='paint'):
        s = C.uvsphere('rivet', r, loc, segs=14, rings=8)
        n = np.abs(np.array(normal))
        s.scale = tuple(np.where(n > 0.5, 0.55, 1.0))
        C.apply_tf(s)
        C.smooth(s, 80)
        self.hi[layer].append(s)

    def bolt(self, loc, axis, r=0.008, ln=0.008, layer='steel'):
        a = np.array(axis, float)
        p0 = np.array(loc, float)
        self.hi[layer].append(C.sweep('bolt', [tuple(p0), tuple(p0 + a * ln)], r, 6))

    def add(self, hi, lo=None, part=0, layer='paint'):
        self.hi[layer].append(hi)
        if lo is not None:
            self._lo(lo, part)

    def finish(self, **kw):
        his = []
        for layer, obs in self.hi.items():
            if not obs:
                continue
            for o in obs:
                C.apply_tf(o)
            ob = C.join(obs, 'hi-' + layer)
            C.smooth(ob, 40)
            if layer in ('paint', 'paint2', 'paint3'):
                nb = C.NB(self.name + '-' + layer)
                col, r, h = paint_s(nb, {'paint': self.paint, 'paint2': self.paint2, 'paint3': self.paint3}[layer], seed=self.seed, **self.kw)
                m = nb.finish(col, r, h, bump=1.5)
            elif layer == 'steel':
                m = steel_mat(self.name + '-steel', self.seed)
            elif layer == 'brass':
                m = brass_mat(self.name + '-brass', self.seed, 0.7)
            elif layer == 'dark':
                m = flat_mat(self.name + '-dark', (0.0008, 0.0008, 0.0008), 0.1)     # glossy on purpose: under the game's head-on light a matt
                # black reflects as much as the walls and looks tan; a polished black is black but for one small glint
            elif layer == 'mirror':          # silvered glass, as near a mirror as the game's material goes
                m = flat_mat(self.name + '-mirror', (0.03, 0.036, 0.04), 0.06)
            elif layer == 'glow':            # frosted glass with a lamp behind it: fly-specked, dirtier toward the edges
                nb = C.NB(self.name + '-glow')
                n = nb.noise(nb.co(1), 40, 5, 0.65)
                clean = nb.mr(n, 0.3, 0.62, 0.35, 1.0)
                m = nb.finish(nb.scale((0.03, 0.036, 0.033), clean), nb.mr(n, 0.3, 0.7, 0.3, 0.6), nb.math('MULTIPLY', n, 0.0002),
                              glow=nb.scale(self.glow, clean))
            elif layer == 'white':           # glazed ceramic gone grey, crazed
                nb = C.NB(self.name + '-white')
                co = nb.co(1)
                n = nb.noise(co, 45, 5, 0.6)
                craze = nb.mr(nb.voronoi(co, 260, 'DISTANCE_TO_EDGE'), 0.0, 0.03, 1, 0)
                col = nb.ramp(n, [(0.3, (0.022, 0.02, 0.016)), (0.55, (0.045, 0.041, 0.033)), (0.8, (0.075, 0.07, 0.058))])
                col = nb.mix(nb.math('MULTIPLY', craze, 0.6), col, (0.006, 0.005, 0.004))
                m = nb.finish(col, nb.mr(n, 0.3, 0.7, 0.35, 0.55), nb.math('MULTIPLY', craze, -0.0002), ao=0.6, ao_dist=0.01)
            else:
                nb = C.NB(self.name + '-black')
                n = nb.noise(nb.co(1), 60, 4, 0.6)
                m = nb.finish(nb.scale((0.004, 0.0035, 0.003), nb.mr(n, 0.2, 0.8, 0.7, 1.4)), nb.mr(n, 0.3, 0.7, 0.3, 0.5),
                              nb.math('MULTIPLY', n, 0.0002))
            ob.data.materials.append(m)
            his.append(ob)
        low = C.join(self.lo, self.name)
        kw.setdefault('cage', 0.008)
        kw.setdefault('ray', 0.02)
        kw.setdefault('ao', 0.9)
        kw.setdefault('ao_dist', 0.2)
        return C.finish_prop(self.name, his, low, uv='smart', sharp=40, fix=False, **kw)


# ------------------------------------------------------------------ locker
def locker(name='service-locker'):
    """Double steel clothes locker to hide in: louvred doors, pull handles, number plates,
    knuckle hinges, a recessed plinth. Dented, flaking, rust running from every seam."""
    W, D, H = 0.89, 0.50, 1.96
    m = Metal(name, seed=4, paint=(0.0062, 0.0125, 0.0088), chips=0.75, rust=0.7, grime=0.4, size=1.7, foot=0.3)
    yf = -0.225                                   # door face; handles stand out to the front of the box
    m.plate((W - 0.04, 0.4, 0.08), (0, 0.035, 0.04), layer='black')
    m.plate((W, 0.455, H - 0.08), (0, 0.0225, 0.08 + (H - 0.08) / 2), bev=0.004)
    m.plate((W + 0.012, 0.467, 0.014), (0, 0.0225, H - 0.007), lo=False)                       # folded top edge
    m.plate((0.03, 0.02, H - 0.13), (0, yf + 0.008, 1.02))                                     # mullion
    dw, dh, dz = W / 2 - 0.026, H - 0.17, 0.115
    hinge = {}
    for sx, part in ((-1, 1), (1, 2)):
        xc = sx * (dw / 2 + 0.018)
        door = m.plate((dw, 0.02, dh), (xc, yf + 0.01, dz + dh / 2), part=part, fine=0.012, bev=0.003)
        chip(door, [((xc + sx * 0.06, yf, 0.42), 0.13, 0.006), ((xc - sx * 0.1, yf, 1.32), 0.1, 0.004),
                    ((xc, yf, 0.9), 0.07, 0.0035)] if sx < 0 else [((xc - 0.05, yf, 0.62), 0.11, 0.005), ((xc + 0.08, yf, 1.5), 0.09, 0.004)], 3)
        hinge[part] = (sx * (W / 2 - 0.004), yf, 0.0)
        m.plate((dw - 0.1, 0.006, 0.52), (xc, yf - 0.001, 0.56), part=part, lo=False, bev=0.003)      # pressed panels
        m.plate((dw - 0.1, 0.006, 0.36), (xc, yf - 0.001, 1.39), part=part, lo=False, bev=0.003)
        for z0 in (dz + dh - 0.25, dz + 0.07):                                                 # louvres over dark slots
            for k in range(5):
                zc = z0 + k * 0.038
                m.plate((dw - 0.13, 0.004, 0.02), (xc, yf + 0.0012, zc - 0.014), part=part, lo=False, layer='dark')
                m.plate((dw - 0.11, 0.0035, 0.026), (xc, yf - 0.007, zc), (math.radians(-32), 0, 0), part=part, lo=False)
        hx = xc - sx * (dw / 2 - 0.055)
        m.plate((0.055, 0.005, 0.16), (hx, yf - 0.0025, 1.04), part=part, lo=False, layer='steel')
        m.rod([(hx, yf - 0.002, 0.975), (hx, yf - 0.032, 0.982), (hx, yf - 0.032, 1.098), (hx, yf - 0.002, 1.105)], 0.0095, part=part, lo=5,
              layer='steel')
        m.plate((0.022, 0.004, 0.03), (hx, yf - 0.002, 1.16), part=part, lo=False, layer='dark')   # keyhole escutcheon
        m.plate((0.075, 0.003, 0.034), (xc, yf - 0.0015, dz + dh - 0.33), part=part, lo=False, layer='brass')
        for rx in (-0.03, 0.03):
            m.rivet((xc + rx, yf - 0.003, dz + dh - 0.33), (0, 1, 0), 0.0035, 'brass')
        for hz in (dz + 0.16, dz + dh / 2, dz + dh - 0.16):
            hxp = sx * (W / 2 - 0.009)
            m.rod([(hxp, yf - 0.005, hz - 0.045), (hxp, yf - 0.005, hz + 0.045)], 0.009, part=part, lo=5, layer='steel')
        for rz in np.linspace(dz + 0.03, dz + dh - 0.03, 9):                                   # spot welds down the edges
            m.rivet((xc + sx * (dw / 2 - 0.012), yf - 0.0005, rz), (0, 1, 0), 0.004)
    for sx in (-1, 1):                                                                         # carcass seams on the sides
        for rz in np.linspace(0.14, H - 0.06, 12):
            m.rivet((sx * (W / 2), -0.17, rz), (1, 0, 0), 0.0045)
            m.rivet((sx * (W / 2), 0.21, rz), (1, 0, 0), 0.0045)
    inner = lambda c, n: n.y > 0.7 or n.z < -0.7 or (n.z > 0.7 and c.z > H - 0.02) or (abs(n.y) > 0.7 and c.y > yf + 0.015 and c.y < 0.2)
    m.finish(minor=inner, cage=0.012, ray=0.03, ao_dist=0.3,
             parts={'body': (0, (0, 0, 0)), 'door-l': (1, hinge[1]), 'door-r': (2, hinge[2])})


# ------------------------------------------------------------------ barred exit door
def jail_door(name='service-door'):
    """Barred steel exit door in its frame: flat-bar leaf, round bars, a riveted kick plate, a box
    lock, three knuckle hinges. The leaf is also exported on its own with the hinge at the origin."""
    W, H = 0.93, 2.07
    m = Metal(name, seed=9, paint=(0.0062, 0.0125, 0.0088), chips=0.8, rust=0.75, grime=0.5, size=1.6, foot=0.35)
    for sx in (-1, 1):                                                           # frame
        m.plate((0.07, 0.12, H), (sx * (W / 2 - 0.035), 0, H / 2), bev=0.004)
    m.plate((W, 0.12, 0.07), (0, 0, H - 0.035), bev=0.004)
    m.plate((W - 0.14, 0.11, 0.014), (0, 0, 0.007), layer='steel')
    lw, lz0, lz1 = W - 0.14 - 0.016, 0.03, H - 0.07 - 0.012
    lh = lz1 - lz0
    xs = lw / 2
    for sx in (-1, 1):                                                           # leaf stiles and rails
        m.plate((0.05, 0.032, lh), (sx * (xs - 0.025), 0, lz0 + lh / 2), part=1)
    rails = (lz0 + 0.025, lz0 + 0.38, lz0 + 1.03, lz1 - 0.025)
    for zr in rails:
        m.plate((lw - 0.1, 0.032, 0.05), (0, 0, zr), part=1)
    for k in range(7):                                                           # bars through the middle rail
        bx = (k - 3) * (lw - 0.1) / 7
        m.rod([(bx, 0, rails[1] + 0.02), (bx, 0, rails[3] - 0.02)], 0.0125, part=1, lo=6, layer='steel')
        for zr in (rails[2],):
            m.plate((0.034, 0.04, 0.056), (bx, 0, zr), part=1, lo=False)         # collars where they pass the rail
    m.plate((lw - 0.1, 0.008, rails[1] - rails[0] - 0.05), (0, -0.012, (rails[0] + rails[1]) / 2), part=1)        # kick plate
    m.plate((lw - 0.1, 0.008, rails[1] - rails[0] - 0.05), (0, 0.012, (rails[0] + rails[1]) / 2), part=1, lo=False)
    for sy in (-1, 1):
        for rx in np.linspace(-(lw - 0.16) / 2, (lw - 0.16) / 2, 7):
            for rz in (rails[0] + 0.05, rails[1] - 0.05):
                m.rivet((rx, sy * 0.016, rz), (0, 1, 0), 0.009)
        for zr in rails:
            for sx in (-1, 1):
                m.rivet((sx * (xs - 0.025), sy * 0.016, zr), (0, 1, 0), 0.007)
    lx = xs - 0.105                                                              # lock box on the latch side
    m.plate((0.17, 0.075, 0.24), (lx, 0, 1.03), part=1, bev=0.004)
    for sy in (-1, 1):
        m.plate((0.05, 0.004, 0.085), (lx + 0.02, sy * 0.039, 1.03), part=1, lo=False, layer='steel')
        m.plate((0.014, 0.008, 0.034), (lx + 0.02, sy * 0.039, 1.02), part=1, lo=False, layer='dark')
        m.hi['dark'].append(C.uvsphere('hole', 0.011, (lx + 0.02, sy * 0.04, 1.04), (1, 0.3, 1), segs=14, rings=8))
        m.rod([(lx - 0.045, sy * 0.036, 0.98), (lx - 0.045, sy * 0.07, 0.985), (lx - 0.045, sy * 0.07, 1.075), (lx - 0.045, sy * 0.036, 1.08)],
              0.008, part=1, lo=4, layer='steel')
        for cx_, cz_ in ((-0.07, 0.1), (0.07, 0.1), (-0.07, -0.1), (0.07, -0.1)):
            m.rivet((lx + cx_, sy * 0.0375, 1.03 + cz_), (0, 1, 0), 0.006)
    m.plate((0.03, 0.02, 0.04), (xs + 0.008, 0, 1.03), part=1, lo=False, layer='steel')          # bolt into the frame
    hxp = -xs - 0.004
    for hz in (0.3, 1.03, 1.78):                                                  # hinges
        m.rod([(hxp, -0.03, hz - 0.055), (hxp, -0.03, hz + 0.055)], 0.014, part=1, lo=6, layer='steel')
        m.plate((0.07, 0.006, 0.07), (hxp + 0.04, -0.019, hz), part=1, lo=False, layer='steel')
        m.plate((0.05, 0.006, 0.09), (hxp - 0.028, -0.03, hz), lo=False, layer='steel')
    m.finish(cage=0.012, ray=0.03, ao_dist=0.25, parts={'frame': (0, (0, 0, 0)), 'leaf': (1, (hxp, -0.03, 0.0))})


# ------------------------------------------------------------------ breaker box
def breaker(name='service-breaker'):
    """Cast switch box for a wall: bolted lid with an inspection glass and a warning plate, empty
    fuse clips, conduit top and bottom, and a side lever with a bakelite ball (separate part)."""
    m = Metal(name, seed=14, paint=(0.007, 0.011, 0.009), chips=0.85, rust=0.7, grime=0.0, size=1.6)
    m.plate((0.27, 0.012, 0.36), (-0.02, 0.094, 0.2), bev=0.003)                             # back plate
    for sx in (-1, 1):
        for sz in (-1, 1):
            m.bolt((-0.02 + sx * 0.118, 0.088, 0.2 + sz * 0.162), (0, -1, 0), 0.008, 0.007)
    bx = -0.02
    m.plate((0.23, 0.115, 0.29), (bx, 0.031, 0.2), bev=0.008)                                # box
    m.plate((0.245, 0.014, 0.305), (bx, -0.033, 0.2), bev=0.004)                             # lid
    for sx in (-1, 1):
        for sz in (-1, 1):
            m.bolt((bx + sx * 0.108, -0.04, 0.2 + sz * 0.138), (0, -1, 0), 0.0075, 0.008)
    for hz in (0.13, 0.27):                                                                  # lid hinges, left
        m.rod([(bx - 0.126, -0.036, hz - 0.03), (bx - 0.126, -0.036, hz + 0.03)], 0.007, lo=5, layer='steel')
    ring = C.torus('ring', 0.03, 0.006, (bx - 0.04, -0.041, 0.275), (math.radians(90), 0, 0), major=40, minor=10)   # inspection glass
    m.add(ring, layer='steel')
    m.plate((0.05, 0.003, 0.05), (bx - 0.04, -0.0405, 0.275), lo=False, layer='black', bev=0.02)       # dark glass
    tri = C.mesh_obj('tri', [(-0.036, 0, -0.03), (0.036, 0, -0.03), (0, 0, 0.034), (-0.036, 0.004, -0.03), (0.036, 0.004, -0.03), (0, 0.004, 0.034)],
                     [(0, 1, 2), (5, 4, 3), (0, 3, 4, 1), (1, 4, 5, 2), (2, 5, 3, 0)])
    C.fix_normals(tri)
    tri.location = (bx + 0.06, -0.045, 0.232)
    C.apply_tf(tri)
    C.bevel(tri, 0.0012, 2, 40)
    m.add(tri, layer='brass')
    tx, tz = bx + 0.06, 0.232                                                                # one bolt of lightning, cut into the plate
    m.rod([(tx + 0.006, -0.0468, tz + 0.02), (tx - 0.005, -0.0468, tz + 0.001), (tx + 0.005, -0.0468, tz + 0.001), (tx - 0.004, -0.0468, tz - 0.021)],
          0.0032, lo=0, layer='dark', sides=8, flat=0.4)
    fz = 0.135                                                                               # empty fuse clips under a guard
    m.plate((0.15, 0.004, 0.06), (bx, -0.0415, fz), lo=False, layer='black')
    for sx in (-1, 1):
        for sy_ in (-1, 1):
            m.plate((0.006, 0.02, 0.026), (bx + sx * 0.045 + sy_ * 0.009, -0.052, fz), lo=False, layer='brass', bev=0.001)
        m.plate((0.03, 0.006, 0.014), (bx + sx * 0.045, -0.045, fz), lo=False, layer='brass')
        m.bolt((bx + sx * 0.066, -0.043, fz), (0, -1, 0), 0.004, 0.004, 'brass')
    m.plate((0.13, 0.02, 0.008), (bx, -0.05, fz + 0.038), lo=True)                            # guard lip
    for px in (-0.06, 0.03):                                                                 # conduit and glands
        m.rod([(bx + px, 0.03, 0.34), (bx + px, 0.03, 0.4), (bx + px, 0.098, 0.4)], 0.014, lo=8, layer='steel')     # conduit, elbowed into the wall
        m.hi['steel'].append(C.sweep('gland', [(bx + px, 0.03, 0.345), (bx + px, 0.03, 0.363)], 0.021, 6))
    m.rod([(bx + 0.02, 0.098, 0.02), (bx + 0.02, 0.03, 0.02), (bx + 0.02, 0.03, 0.06)], 0.016, lo=8, layer='steel')
    m.hi['steel'].append(C.sweep('gland', [(bx + 0.02, 0.03, 0.04), (bx + 0.02, 0.03, 0.057)], 0.023, 6))
    # lever on the right side, thrown down (off)
    px_, pz_ = bx + 0.115, 0.255
    m.rod([(px_, 0.02, pz_), (px_ + 0.03, 0.02, pz_)], 0.026, lo=8)                           # pivot boss
    ang = math.radians(-58)
    tip = (px_ + 0.022, 0.02 - 0.135 * math.cos(ang), pz_ + 0.135 * math.sin(ang))
    m.rod([(px_ + 0.022, 0.02, pz_), tip], 0.0085, part=1, lo=5, layer='steel')
    m.rod([(px_ + 0.014, 0.02, pz_), (px_ + 0.034, 0.02, pz_)], 0.016, part=1, lo=6, layer='steel')
    ball = C.uvsphere('ball', 0.023, tip, segs=24, rings=14)
    lball = C.uvsphere('lo-ball', 0.023, tip, segs=8, rings=5)
    for o in (ball, lball):
        C.apply_tf(o)
    m.add(ball, lball, part=1, layer='black')
    m.plate((0.03, 0.004, 0.02), (px_ + 0.02, -0.004, pz_ + 0.062), (math.radians(20), 0, 0), lo=False, layer='steel')   # stops
    m.plate((0.03, 0.004, 0.02), (px_ + 0.02, -0.03, pz_ - 0.05), (math.radians(-40), 0, 0), lo=False, layer='steel')
    m.finish(minor=lambda c, n: n.y > 0.7, cage=0.008, ray=0.02, ao=0.95, ao_dist=0.12,
             parts={'body': (0, (0, 0, 0)), 'lever': (1, (px_ + 0.022, 0.02, pz_))})


# ------------------------------------------------------------------ keys
def gold_key(name='key', bronze=False):
    """The exit key: a heavy forged key with a ring bow, turned collars and a warded bit."""
    his, lows = [], []
    for hi_ in (True, False):
        obs = []
        bow = C.torus('bow', 0.037, 0.0078, (-0.09, 0, 0), (math.radians(90), 0, 0), major=64 if hi_ else 18, minor=16 if hi_ else 6)
        bow.scale = (1.0, 0.85, 1.08)
        obs.append(bow)
        for a in (0, 60, 120):                                                    # six-spoke tracery in the ring
            t = math.radians(a)
            p = [(-0.09 - 0.031 * math.cos(t), 0, -0.033 * math.sin(t)), (-0.09 + 0.031 * math.cos(t), 0, 0.033 * math.sin(t))]
            obs.append(C.sweep('spoke', p, 0.0036, 10 if hi_ else 4))
        hub = C.uvsphere('hub', 0.009, (-0.09, 0, 0), (1, 0.75, 1), segs=20 if hi_ else 8, rings=12 if hi_ else 5)
        obs.append(hub)
        prof = [(0.0005, -0.056), (0.0085, -0.056), (0.0085, -0.05), (0.015, -0.047), (0.015, -0.041), (0.0095, -0.038), (0.0095, -0.033),
                (0.0125, -0.03), (0.0125, -0.026), (0.0082, -0.023), (0.0076, 0.05), (0.0105, 0.053), (0.0105, 0.058), (0.0076, 0.061),
                (0.0074, 0.125), (0.0085, 0.129), (0.0085, 0.134), (0.005, 0.138), (0.0005, 0.139)]
        sh = C.lathe('shaft', prof, 28 if hi_ else 10)
        if hi_:
            C.subsurf(sh, 1)
        sh.rotation_euler = (0, math.radians(90), 0)
        obs.append(sh)
        for size, loc in (((0.05, 0.0042, 0.015), (0.097, 0, -0.012)), ((0.011, 0.0042, 0.04), (0.0775, 0, -0.035)),
                          ((0.011, 0.0042, 0.04), (0.1165, 0, -0.035)), ((0.007, 0.0042, 0.03), (0.097, 0, -0.03)),
                          ((0.018, 0.0042, 0.007), (0.081, 0, -0.0515)), ((0.018, 0.0042, 0.007), (0.113, 0, -0.0515)),
                          ((0.007, 0.0042, 0.006), (0.088, 0, -0.03)), ((0.007, 0.0042, 0.006), (0.106, 0, -0.038))):      # wards
            b = C.box('bit', size, loc)
            if hi_:
                C.bevel(b, 0.0012, 2, 40)
            obs.append(b)
        for o in obs:
            C.apply_tf(o)
        ob = C.join(obs, 'hi-key' if hi_ else name)
        (his if hi_ else lows).append(ob)
    hi, low = his[0], lows[0]
    C.displace(hi, 0.0004, 70, 2)
    C.smooth(hi, 60)
    hi.data.materials.append(brass_mat(name + '-gold', 3.0, 0.6, edge=0.0011, tarnish=0.9) if not bronze else
                             brass_mat(name + '-bronze', 7.0, 0.45, edge=0.0011, tarnish=0.95, verdigris=1.1, tone=(0.62, 0.5, 0.36)))    # brown, not pink
    C.finish_prop(name, [hi], low, uv='smart', cage=0.003, ray=0.008, ao=0.9, ao_dist=0.03, sharp=50, fix=False)


def service_key(name='service-key'):
    """Worn steel works key hanging upright, with a stamped brass tally on a wire ring."""
    his_s, his_b, lows = [], [], []
    for hi_ in (True, False):
        obs = []
        bow = C.torus('bow', 0.031, 0.0085, (0, 0, 0.196), (math.radians(90), 0, 0), major=64 if hi_ else 16, minor=14 if hi_ else 5)
        bow.scale = (1.0, 0.7, 0.86)
        obs.append(bow)
        prof = [(0.0005, 0.0), (0.0055, 0.001), (0.0068, 0.006), (0.0068, 0.118), (0.0105, 0.122), (0.0105, 0.13), (0.0075, 0.134),
                (0.0075, 0.16), (0.012, 0.166), (0.012, 0.172)]
        sh = C.lathe('shaft', prof, 24 if hi_ else 8)
        if hi_:
            C.subsurf(sh, 1)
        obs.append(sh)
        for size, loc in (((0.034, 0.005, 0.014), (0.019, 0, 0.05)), ((0.01, 0.005, 0.042), (0.031, 0, 0.031)),
                          ((0.008, 0.005, 0.03), (0.0195, 0, 0.036)), ((0.008, 0.005, 0.036), (0.009, 0, 0.033))):       # a solid bit cut into three wards
            b = C.box('bit', size, loc)
            if hi_:
                C.bevel(b, 0.001, 2, 40)
            obs.append(b)
        for o in obs:
            C.apply_tf(o)
        st = C.join(obs, 'hi-steel' if hi_ else 'lo-steel')
        # tally and its ring
        tag = C.lathe('tag', [(0.0005, -0.0016), (0.026, -0.0016), (0.027, 0.0), (0.026, 0.0016), (0.0005, 0.0016)], 48 if hi_ else 24)
        tag.rotation_euler = (math.radians(90 - 14), 0, math.radians(8))
        tag.location = (-0.03, -0.004, 0.118)
        ring = C.torus('wire', 0.017, 0.0016 if hi_ else 0.0022, (-0.028, -0.002, 0.158), (math.radians(90), 0, math.radians(75)),
                       major=40 if hi_ else 10, minor=8 if hi_ else 3)
        bobs = [tag, ring]
        if hi_:
            hole = C.torus('eyelet', 0.0042, 0.0014, (-0.03, -0.0055, 0.1385), (math.radians(90 - 14), 0, math.radians(8)), major=20, minor=6)
            bobs.append(hole)
            for k, (px_, pz_) in enumerate(((-0.036, 0.108), (-0.027, 0.118), (-0.023, 0.104))):     # punch marks
                d = C.uvsphere('stamp', 0.0028, (px_, -0.0066 + 0.0025 * (pz_ - 0.11) / 0.01, pz_), (1, 0.5, 1), segs=10, rings=6)
                C.apply_tf(d)
                his_s.append(d)
        for o in bobs:
            C.apply_tf(o)
        br = C.join(bobs, 'hi-brass' if hi_ else 'lo-brass')
        if hi_:
            his_s.insert(0, st)
            his_b.append(br)
        else:
            lows += [st, br]
    stamps = his_s[1:]
    steel = his_s[0]
    C.displace(steel, 0.0004, 80, 4)
    C.smooth(steel, 60)
    steel.data.materials.append(steel_mat(name + '-steel', 6.0, 0.7, edge=0.0011, shine=0.6))
    brass = his_b[0]
    C.smooth(brass, 60)
    brass.data.materials.append(brass_mat(name + '-brass', 2.0, 0.5, edge=0.0011, tarnish=0.7))
    dk = C.join(stamps, 'hi-stamps')
    dk.data.materials.append(flat_mat(name + '-dark', (0.003, 0.002, 0.001), 0.9))
    low = C.join(lows, name)
    C.finish_prop(name, [steel, brass, dk], low, uv='smart', cage=0.003, ray=0.008, ao=0.9, ao_dist=0.03, sharp=50, fix=False)


BUILD = {'key': gold_key, 'service-key': service_key, 'service-locker': locker, 'service-breaker': breaker, 'service-door': jail_door}

if __name__ == '__main__':
    for nm in C.arg():
        C.reset()
        BUILD[nm]()
