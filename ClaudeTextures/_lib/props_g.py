"""Things the player picks up or uses on any map: bronze key, throwing stone, map fragment, door
wedge (whole and snapped), wind-up noise decoy, lantern, oil flask, ladders, trap plate.
Usage: blender -b --python props_g.py -- <name> ..."""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import bpy
import ctlib as C
from props_d import rock, stone_mat, RUBBLE, SLATE, block, low_box, co_get, co_set, face_up
from props_e import Metal, steel_mat, brass_mat, gold_key, PLANT_GREY

R = math.radians
WOOD = ((0.004, 0.003, 0.0022), (0.012, 0.0085, 0.0058), (0.025, 0.019, 0.013))
DARKWOOD = ((0.002, 0.0015, 0.0011), (0.006, 0.0042, 0.0028), (0.014, 0.0105, 0.007))    # small things near the player's light


def wood_mat(name, seed=0.0, grain=(1, 0.05, 1), pal=WOOD):
    """Dark worn wood; the small grain component is the direction the grain runs."""
    nb = C.NB(name)
    col, r, h = C.wood_s(nb, *pal, grain=grain, gscale=62, seed=seed, rough=(0.8, 0.96))
    n = nb.noise(nb.co(1), 9, 4, 0.6)
    col = nb.mix(nb.mr(n, 0.5, 0.7, 0, 0.6), col, (0.003, 0.0025, 0.002))            # handled black
    return nb.finish(col, r, h, bump=1.5, ao=0.5, ao_dist=0.02)


def bronze_key(name='key-bronze'):
    gold_key(name, bronze=True)


def stone(name='stone-throw'):
    """A stone that fits the hand: broken, one face freshly split."""
    h = rock('hi-stone', 7, (0.095, 0.07, 0.055), sub=6, cuts=9, flat=0.05, depth=(0.35, 0.8))
    C.displace(h, 0.0015, 60, 3)
    C.displace(h, 0.0005, 180, 4)
    C.smooth(h, 50)
    h.data.materials.append(stone_mat(name + '-stone', RUBBLE, bump=3.0, seed=5.0, moss=0.15, dirt=0.25, cracks=1.0, lichen=0.3))
    low = rock(name, 7, (0.095, 0.07, 0.055), sub=2, cuts=9, flat=0.05, depth=(0.35, 0.8))
    C.finish_prop(name, [h], low, uv='smart', cage=0.004, ray=0.012, ao=0.9, ao_dist=0.04, sharp=50, fix=False)


def map_fragment(name='map-fragment'):
    """Torn corner of a plan on parchment: folded in four and opened again, edges ragged, the ink
    of the passages still to be made out (no writing)."""
    W, H = 0.2, 0.15
    rng = np.random.default_rng(3)

    def sheet(nx, ny):
        v, f = C.grid(nx, ny, W, H)
        v = np.array(v, float)
        x, y = v[:, 0] - W / 2, v[:, 1] - H / 2
        z = 0.012 * (np.abs(x) / (W / 2)) ** 1.3 + 0.008 * (np.abs(y) / (H / 2)) ** 1.5       # the folds lie low, the quarters rise
        z += 0.006 * np.sin(9 * x + 2) * np.cos(11 * y)
        z += 0.012 * np.clip((x - 0.05) / 0.05, 0, 1) * np.clip((y - 0.03) / 0.045, 0, 1)      # one corner curls up
        edge = np.minimum(W / 2 - np.abs(x), H / 2 - np.abs(y))
        tear = (edge < 1e-6)
        x = x - np.sign(x) * tear * (np.abs(x) > W / 2 - 1e-6) * (0.006 + 0.008 * (0.5 + 0.5 * np.sin(57 * y + 1)) + 0.004 * np.sin(131 * y))
        y = y - np.sign(y) * tear * (np.abs(y) > H / 2 - 1e-6) * (0.005 + 0.007 * (0.5 + 0.5 * np.sin(49 * x + 2)) + 0.004 * np.sin(117 * x))
        ob = C.mesh_obj('sheet', np.stack([x, y, z + 0.002], 1), f)
        return face_up(ob)
    hi, low = sheet(80, 60), sheet(8, 6)
    low.name = name
    for ob in (hi, low):                              # a pickup hangs in the air and turns: stand it up so its face shows
        ob.rotation_euler = (R(72), 0, 0)
        C.apply_tf(ob)
    z0 = co_get(low)[:, 2].min()
    for ob in (hi, low):
        co_set(ob, co_get(ob) - np.array((0, 0, z0)))
    C.smooth(hi, 80)
    nb = C.NB(name + '-parchment')
    co = nb.co(1)
    n1, n2 = nb.noise(co, 20, 5, 0.6), nb.noise(co, 160, 4, 0.65)
    col = nb.ramp(n1, [(0.3, (0.012, 0.0085, 0.004)), (0.55, (0.024, 0.018, 0.009)), (0.8, (0.04, 0.03, 0.016))])
    x = nb.xyz()[0]
    crease = nb.mr(nb.math('ABSOLUTE', x), 0.0, 0.006, 1, 0)
    col = nb.mix(nb.math('MULTIPLY', crease, 0.6), col, (0.012, 0.008, 0.004))                # dirt worked into the fold
    br = nb.n('ShaderNodeTexBrick', Vector=nb.vadd(co, nb.scale(nb.noise(co, 30, 2, 0.5, col=True), 0.004)), Scale=1.0, _offset=0.37)
    for k, v_ in (('Mortar Size', 0.0016), ('Brick Width', 0.047), ('Row Height', 0.031), ('Mortar Smooth', 0.2)):
        br.inputs[k].default_value = v_
    ink = nb.math('MULTIPLY', br.outputs['Fac'], nb.mr(nb.noise(co, 14, 3, 0.5), 0.35, 0.6, 0, 1))   # passages, worn away in places
    col = nb.mix(nb.math('MULTIPLY', ink, 0.95), col, (0.0012, 0.0008, 0.0005))
    col = nb.mix(nb.mr(nb.noise(nb.co(1, loc=(3, 1, 0)), 7, 3, 0.5), 0.55, 0.7, 0, 0.7), col, (0.012, 0.006, 0.003))    # water stains
    hi.data.materials.append(nb.finish(col, nb.mr(n2, 0.3, 0.7, 0.8, 0.95), nb.math('MULTIPLY', n2, 0.0004), bump=1.5))
    C.finish_prop(name, [hi], low, uv='smart', cage=0.004, ray=0.012, ao=0.6, ao_dist=0.03, sharp=180, fix=False)


def _wedge(L, Wd, Hh, loc=(0, 0, 0), rot=0.0, split=None):
    """Tapered block: full height at the back (+x), a blunt edge at the front. split = (side, where)
    keeps one half of it, broken along the grain."""
    y0, y1 = -Wd / 2, Wd / 2
    if split:
        y0, y1 = (split[1], Wd / 2) if split[0] > 0 else (-Wd / 2, split[1])
    v = [(-L / 2, y0, 0), (L / 2, y0, 0), (L / 2, y1, 0), (-L / 2, y1, 0), (-L / 2, y0, Hh * 0.12), (L / 2, y0, Hh), (L / 2, y1, Hh), (-L / 2, y1, Hh * 0.12)]
    f = [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    ob = C.mesh_obj('wedge', v, f)
    ob.rotation_euler = (0, 0, rot)
    ob.location = loc
    C.apply_tf(ob)
    C.fix_normals(ob)
    return ob


def _wedge_hi(ob, seed, rough_side=None):
    C.bevel(ob, 0.0025, 2, 40)
    C.mod(ob, 'SUBSURF', subdivision_type='SIMPLE', levels=5)
    C.displace(ob, 0.0012, 40, seed)
    C.displace(ob, 0.0004, 150, seed + 1)
    if rough_side is not None:                                             # splintered face of a break
        p, n = co_get(ob), co_get(ob, 'normal')
        m = (n @ np.array(rough_side)) > 0.7
        p[m] += np.array(rough_side) * (0.004 * np.sin(p[m, 0] * 260) * np.sin(p[m, 2] * 90 + p[m, 0] * 40))[:, None]
        co_set(ob, p)
    C.smooth(ob, 50)
    return ob


def wedge(name='door-wedge'):
    """Oak door wedge, hammered so often the thick end has mushroomed."""
    hi = _wedge_hi(_wedge(0.15, 0.06, 0.055), 3)
    hi.data.materials.append(wood_mat(name + '-oak', 2.0, pal=DARKWOOD))
    low = _wedge(0.15, 0.06, 0.055)
    low.name = name
    C.finish_prop(name, [hi], low, uv='smart', cage=0.008, ray=0.02, ao=0.8, ao_dist=0.04, sharp=40, fix=False)


def wedge_snapped(name='door-wedge-snapped'):
    """The same wedge after the door was forced: split down the grain, the halves lying apart."""
    A = dict(loc=(-0.01, -0.035, 0), rot=R(8), split=(-1, 0.004))
    B = dict(loc=(0.03, 0.04, 0), rot=R(-27), split=(1, 0.004))
    his = [_wedge_hi(_wedge(0.15, 0.06, 0.055, **A), 3, (math.sin(R(8)) * -1, math.cos(R(8)), 0)),
           _wedge_hi(_wedge(0.15, 0.06, 0.055, **B), 5, (math.sin(R(-27)), -math.cos(R(-27)), 0))]
    m = wood_mat(name + '-oak', 2.0, pal=DARKWOOD)
    for h in his:
        h.data.materials.append(m)
    low = C.join([_wedge(0.15, 0.06, 0.055, **A), _wedge(0.15, 0.06, 0.055, **B)], name)
    C.finish_prop(name, his, low, uv='smart', cage=0.009, ray=0.02, ao=0.8, ao_dist=0.04, sharp=40, fix=False)


def decoy(name='noise-decoy'):
    """Wind-up clockwork rattle: a brass drum on three feet with a toothed wheel showing through
    a slot, a bell on top and a butterfly key in the side. The key is a separate part."""
    m = Metal(name, seed=51, chips=0.3, rust=0.5, grime=0.0)
    zc = 0.05
    m.rod([(0, 0, 0.018), (0, 0, 0.082)], 0.046, lo=14, layer='brass', sides=48)                 # drum
    for z in (0.02, 0.08):
        m.hi['brass'].append(C.torus('rim', 0.046, 0.004, (0, 0, z), major=48, minor=8))
    for a in (0.3, 2.4, 4.5):                                                                    # feet
        m.rod([(0.036 * math.cos(a), 0.036 * math.sin(a), 0.0), (0.036 * math.cos(a), 0.036 * math.sin(a), 0.02)], 0.007, lo=5, layer='steel')
    m.plate((0.03, 0.004, 0.034), (0, -0.0452, zc), lo=False, layer='dark')                      # slot in the front
    for k in range(7):                                                                           # the wheel behind it
        m.plate((0.003, 0.006, 0.004), (-0.012 + k * 0.004, -0.0445, zc + 0.008 * math.sin(k * 1.1)), (0, R(20), 0), lo=False, layer='steel', bev=0.0005)
    bell = C.lathe('bell', [(0.0005, 0.112), (0.008, 0.111), (0.02, 0.104), (0.027, 0.094), (0.03, 0.084), (0.031, 0.082)], 32)
    C.fix_normals(bell)
    lbell = C.lathe('lo-bell', [(0.0005, 0.112), (0.02, 0.104), (0.031, 0.082)], 8)
    C.fix_normals(lbell)
    m.add(bell, lbell, layer='brass')
    m.rod([(0, 0, 0.11), (0, 0, 0.122)], 0.004, lo=0, layer='steel')
    for sx in (-1, 1):
        for k in range(3):
            a = sx * (0.9 + k * 0.5)
            m.rivet((0.0465 * math.sin(a), -0.0465 * math.cos(a), 0.03 + 0.02 * k), (0, 1, 0), 0.0028, 'brass')
    piv = (0.046, 0.0, zc)                                                                       # key in the right side
    m.rod([(0.044, 0, zc), (0.064, 0, zc)], 0.0045, part=1, lo=5, layer='steel')
    for sy in (-1, 1):
        wing = C.torus('wing', 0.013, 0.0035, (0.066, sy * 0.013, zc), (R(90), 0, R(90)), major=24, minor=8)
        lw = C.torus('lo-wing', 0.013, 0.004, (0.066, sy * 0.013, zc), (R(90), 0, R(90)), major=8, minor=3)
        for o in (wing, lw):
            C.apply_tf(o)
        m.add(wing, lw, part=1, layer='steel')
    m.finish(cage=0.004, ray=0.012, ao_dist=0.05, parts={'body': (0, (0, 0, 0)), 'key': (1, piv)})


def lantern(name='lantern'):
    """Storm lantern: tin oil font, glass chimney in a wire cage, pierced hood, wire bail. Used in
    the hand and set down. The glass has an emissive map (the game adds the flame and the light);
    the bail is a separate part that swings on its two pins."""
    m = Metal(name, seed=55, paint=(0.0045, 0.006, 0.0075), chips=0.8, rust=0.7, grime=0.0, size=1.4)
    for hi_ in (True, False):
        font = C.lathe('font', [(0.0005, 0.0), (0.056, 0.0), (0.06, 0.004), (0.06, 0.012), (0.052, 0.05), (0.03, 0.062), (0.022, 0.064), (0.022, 0.074)],
                       48 if hi_ else 12)
        C.fix_normals(font)
        hood = C.lathe('hood', [(0.034, 0.2), (0.04, 0.204), (0.04, 0.215), (0.03, 0.235), (0.02, 0.243), (0.024, 0.249), (0.024, 0.256), (0.0005, 0.262)],
                       48 if hi_ else 12)
        C.fix_normals(hood)
        gl = C.lathe('glass', [(0.024, 0.076), (0.038, 0.1), (0.043, 0.135), (0.04, 0.17), (0.033, 0.2)], 48 if hi_ else 12, cap_top=False)
        C.fix_normals(gl)
        if hi_:
            for o in (font, hood, gl):
                C.smooth(o, 50)
            m.hi['paint'] += [font, hood]
            m.hi['glow'].append(gl)
        else:
            for o in (font, hood, gl):
                m._lo(o, 0)
    for k in range(6):                                                                           # vents in the hood
        a = 2 * math.pi * k / 6
        m.plate((0.008, 0.004, 0.012), (0.036 * math.cos(a), 0.036 * math.sin(a), 0.222), (0, 0, a + R(90)), lo=False, layer='dark')
    for k in range(4):                                                                           # cage wires
        a = 2 * math.pi * k / 4 + 0.4
        c, s = math.cos(a), math.sin(a)
        m.rod([(0.05 * c, 0.05 * s, 0.056), (0.052 * c, 0.052 * s, 0.1), (0.05 * c, 0.05 * s, 0.17), (0.04 * c, 0.04 * s, 0.205)], 0.0022, lo=3, layer='steel', sides=8)
    for z in (0.105, 0.165):
        m.hi['steel'].append(C.torus('hoop', 0.0515 if z < 0.15 else 0.0505, 0.002, (0, 0, z), major=48, minor=6))
    m.rod([(0.03, 0, 0.058), (0.05, 0, 0.068)], 0.006, lo=5, layer='brass')                       # wick wheel
    m.hi['brass'].append(C.sweep('knob', [(0.05, 0, 0.068), (0.058, 0, 0.072)], 0.009, 12))
    m.rod([(-0.03, 0, 0.05), (-0.045, 0, 0.064)], 0.008, lo=5, layer='brass')                     # filler cap
    piv = (0.0, 0.0, 0.21)
    pts = [(-0.043, 0, 0.21)] + [(-0.075 * math.cos(t), 0, 0.21 + 0.115 * math.sin(t)) for t in np.linspace(0.2, math.pi - 0.2, 9)] + [(0.043, 0, 0.21)]
    m.rod(pts, 0.0028, part=1, lo=4, layer='steel', sides=8)
    m.rod([(-0.02, 0, 0.3235), (0.02, 0, 0.3235)], 0.0075, part=1, lo=6, layer='black')            # wooden grip
    m.glow = (1.0, 0.62, 0.22)
    m.finish(cage=0.005, ray=0.014, ao_dist=0.08, parts={'body': (0, (0, 0, 0)), 'bail': (1, piv)})


def flask(name='oil-flask'):
    """Tin oil flask: flat-sided can with a cone top, screw cap on a chain and a carrying loop."""
    m = Metal(name, seed=57, paint=(0.012, 0.0045, 0.003), chips=0.85, rust=0.7, grime=0.0, size=1.3)
    for hi_ in (True, False):
        oval = lambda a, z, r: r * (1 - 0.32 * math.sin(a) ** 2)
        b = C.lathe('can', [(0.0005, 0.0), (0.043, 0.0), (0.046, 0.004), (0.046, 0.1), (0.043, 0.106), (0.014, 0.132), (0.012, 0.134), (0.012, 0.146)],
                    48 if hi_ else 12, rfun=oval)
        C.fix_normals(b)
        if hi_:
            C.smooth(b, 50)
            m.hi['paint'].append(b)
        else:
            m._lo(b, 0)
    for z in (0.012, 0.094):
        r_ = C.torus('seam', 0.046, 0.0022, (0, 0, z), major=48, minor=6)
        r_.scale = (1, 0.68, 1)
        C.apply_tf(r_)
        m.hi['paint'].append(r_)
    m.rod([(0, 0, 0.142), (0, 0, 0.158)], 0.015, lo=8, layer='brass', sides=24)                   # cap
    m.rod([(0.03, 0, 0.118), (0.05, 0, 0.13), (0.05, 0, 0.09), (0.043, 0, 0.08)], 0.004, lo=4, layer='steel')        # loop
    m.finish(cage=0.004, ray=0.012, ao_dist=0.05)


def ladder(name='ladder-wood'):
    """One metre of pole ladder: split-ash rails, round rungs wedged through them, worn pale in
    the middle of each rung. Stacks end to end (rung spacing 0.25 m carries across the join)."""
    his, lows = [], []
    for sx in (-1, 1):
        rail = block((0.045, 0.032, 1.0), (sx * 0.2, 0, 0.5), 3 + sx, edge=0.008, bev=0.006, amp=0.6)
        C.tag(rail, 0.3 + 0.2 * sx)
        his.append(rail)
        lows.append(low_box((0.045, 0.032, 1.0), (sx * 0.2, 0, 0.5), chamfer=0.005))
    rails = C.join(his, 'hi-rails')
    rails.data.materials.append(wood_mat(name + '-rail', 1.0, grain=(1, 1, 0.05)))
    rungs = []
    for k in range(4):
        z = 0.125 + 0.25 * k
        rg = C.sweep('rung', [(-0.235, 0, z), (-0.1, 0, z - 0.003), (0.1, 0, z - 0.003), (0.235, 0, z)], lambda u: 0.014 + 0.002 * abs(u - 0.5) * 2, 16)
        C.tag(rg, 0.2 * k)
        rungs.append(rg)
        lows.append(C.sweep('lo-rung', [(-0.235, 0, z), (0.235, 0, z)], 0.0155, 6))
    rungs = C.join(rungs, 'hi-rungs')
    C.mod(rungs, 'SUBSURF', levels=1)
    C.displace(rungs, 0.0008, 60, 4)
    C.smooth(rungs, 60)
    rungs.data.materials.append(wood_mat(name + '-rung', 3.0, grain=(0.05, 1, 1), pal=((0.006, 0.0045, 0.003), (0.018, 0.013, 0.0085), (0.04, 0.03, 0.02))))
    low = C.join(lows, name)
    C.finish_prop(name, [rails, rungs], low, uv='smart', cage=0.008, ray=0.02, ao=0.85, ao_dist=0.08, sharp=40, fix=False)


def iron_ladder(name='ladder-iron'):
    """One metre of wall ladder in flat bar and round rungs, standing off the wall on two cleats."""
    m = Metal(name, seed=61, paint=PLANT_GREY, chips=0.85, rust=0.85, grime=0.3, size=1.4, foot=0.25)
    for sx in (-1, 1):
        m.plate((0.022, 0.06, 1.0), (sx * 0.19, 0, 0.5), bev=0.003)
        m.plate((0.022, 0.11, 0.05), (sx * 0.19, 0.075, 0.5), bev=0.002)                          # cleat to the wall
        m.plate((0.06, 0.008, 0.07), (sx * 0.19, 0.126, 0.5), layer='steel')
        m.bolt((sx * 0.19, 0.122, 0.5), (0, -1, 0), 0.008, 0.007)
    for k in range(4):
        z = 0.125 + 0.25 * k
        m.rod([(-0.2, 0, z), (0.2, 0, z)], 0.017, lo=6, layer='steel')
        for sx in (-1, 1):
            m.hi['steel'].append(C.sweep('peen', [(sx * 0.198, 0, z), (sx * 0.204, 0, z)], 0.022, 10))
    m.finish(minor=lambda c, n: n.y > 0.7 and c.y > 0.12, cage=0.006, ray=0.016, ao_dist=0.08)


def trap_plate(name='trap-plate'):
    """Pressure plate: a stone slab a finger lower than the floor in an iron curb, worn where
    feet have found it."""
    slab = block((0.56, 0.56, 0.04), (0, 0, 0.012), 5, edge=0.006, bev=0.006)
    slab.data.materials.append(stone_mat(name + '-stone', SLATE, bump=2.5, seed=9.0, moss=0.2, dirt=0.4, cracks=1.2, lichen=0.2))
    his, lows = [slab], [low_box((0.56, 0.56, 0.04), (0, 0, 0.012), chamfer=0.005)]
    curb = []
    for (sx, sy, w, d) in ((0, 1, 0.64, 0.035), (0, -1, 0.64, 0.035), (1, 0, 0.035, 0.57), (-1, 0, 0.035, 0.57)):
        c = C.box('curb', (w, d, 0.045), (sx * 0.3025, sy * 0.3025, 0.0225))
        C.bevel(c, 0.003, 2, 40)
        curb.append(c)
        lows.append(low_box((w, d, 0.045), (sx * 0.3025, sy * 0.3025, 0.0225), chamfer=0.003))
        for t in (-0.22, 0.0, 0.22):
            rv = C.uvsphere('rivet', 0.009, (sx * 0.3025 + (t if sx == 0 else 0), sy * 0.3025 + (t if sy == 0 else 0), 0.045), (1, 1, 0.5), segs=14, rings=8)
            C.apply_tf(rv)
            curb.append(rv)
    curb = C.join(curb, 'hi-curb')
    C.smooth(curb, 50)
    curb.data.materials.append(steel_mat(name + '-iron', 4.0, 0.8))
    his.append(curb)
    low = C.join(lows, name)
    C.finish_prop(name, his, low, uv='smart', cage=0.008, ray=0.02, ao=0.9, ao_dist=0.08, sharp=40, fix=False)


BUILD = {'key-bronze': bronze_key, 'stone-throw': stone, 'map-fragment': map_fragment, 'door-wedge': wedge, 'door-wedge-snapped': wedge_snapped,
         'noise-decoy': decoy, 'lantern': lantern, 'oil-flask': flask, 'ladder-wood': ladder, 'ladder-iron': iron_ladder, 'trap-plate': trap_plate}

if __name__ == '__main__':
    for nm in C.arg():
        C.reset()
        BUILD[nm]()
