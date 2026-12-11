"""Service Wing surfaces: board-marked concrete wall with a peeling painted dado, black quarry-tile
floor. Both tile sideways (and the floor both ways) with a 1 m period.
Usage: blender -b --python walls_b.py -- service-concrete|service-tile"""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import bpy
import ctlib as C
import walls as W


def wrapd(a, period):
    """Distance to 0 on a circle of the given period."""
    a = np.mod(a, period)
    return np.minimum(a, period - a)


def _concrete(wseed=None, base=(0.0125, 0.0128, 0.0128), paint_col=(0.0075, 0.0145, 0.0105), line=(0.0022, 0.0028, 0.0026), peel_bias=0.85):
    """Old poured concrete: the marks of the shuttering boards, fins where grout leaked between
    them, tie-rod holes weeping rust, air pockets and hairline cracks. The lower wall was painted
    in works green long ago and the paint is coming away in sheets."""
    size = (1.0, 2.12)
    lx, ly = size
    X, Y = W.coords(size)
    sh = X.shape
    rng = np.random.default_rng(71)
    shift = 0 if wseed is None else wseed          # a variant keeps the boards, fins and holes and moves the spalls, paint, stains
    fb = lambda beta, k0, k1, seed, stretch=(1, 1): C.fbm(sh, size, beta, k0, k1, stretch=stretch, seed=seed + (shift if seed >= 8 else 0))
    bh = 0.163
    bi = np.floor(Y / bh).astype(int)
    nb = bi.max() + 1
    H = rng.normal(0, 0.0007, nb)[bi]                                   # each board sat a little proud or shy
    H += 0.0005 * fb(1.6, 8, 300, 1, (18, 1)) * (0.5 + rng.random(nb)[bi])              # grain of the boards
    fin = np.exp(-(wrapd(Y, bh) / 0.0022) ** 2)
    H += 0.0013 * fin * (0.4 + 0.6 * C.sstep(-1, 1, fb(2.0, 3, 40, 2)))                 # fins along the board joints
    butt = np.exp(-(wrapd(X - rng.random(nb)[bi], lx) / 0.0018) ** 2)
    H += 0.0009 * butt                                                  # and where two boards met end to end
    H += 0.0008 * fb(2.6, 1, 8, 3) + 0.00018 * fb(1.0, 80, 600, 4)      # the wall is not flat, the face is sandy
    pock = C.sstep(2.3, 3.1, fb(1.7, 25, 220, 5))
    H -= 0.0028 * pock                                                  # air pockets
    n = fb(2.4, 1.5, 50, 6)
    crack = np.exp(-(n / 0.01) ** 2) * C.sstep(0.6, 1.5, fb(2.2, 1.5, 9, 7))
    H -= 0.0016 * crack
    spall = C.sstep(2.05, 2.45, fb(2.4, 2.5, 30, 8) + 0.6 * crack) * C.sstep(0.05, 0.2, np.minimum(X, lx - X))     # none on the seam: every variant shares that strip
    H -= spall * (0.004 + 0.0012 * fb(1.0, 60, 400, 9))                 # broken away to the aggregate
    holes = [(0.25, 0.57), (0.75, 0.57), (0.25, 1.55), (0.75, 1.55)]
    hole = np.zeros(sh)
    weep = np.zeros(sh)
    for hx, hy in holes:
        d = np.hypot(wrapd(X - hx, lx), Y - hy)
        hole = np.maximum(hole, C.sstep(0.016, 0.004, d))
        run = np.exp(-(wrapd(X - hx + 0.004 * fb(2.0, 3, 30, 10), lx) / 0.012) ** 2) * C.sstep(hy + 0.005, hy - 0.02, Y) * C.sstep(hy - np.random.default_rng(int(1000 * hx + 10 * hy) + shift + 7).uniform(0.25, 0.8), hy - 0.1, Y)
        weep = np.maximum(weep, run * np.random.default_rng(int(1000 * hx + 10 * hy) + shift).choice((0.0, 0.35, 1.0)))     # not every hole weeps, and not the same ones on each variant
    H -= 0.011 * hole
    # colour
    mott = fb(2.0, 4, 200, 11)
    lift = rng.uniform(0.82, 1.15, nb // 3 + 1)[bi // 3]                # one pour a little darker than the next
    col = np.array(base) * (lift * (0.9 + 0.12 * mott) * (1 + 0.05 * fb(0.8, 120, 500, 12)))[..., None]
    col *= (1 - 0.35 * pock - 0.55 * crack - 0.3 * fin * 0.5)[..., None]
    col = col * (1 - spall[..., None]) + np.array((0.02, 0.0185, 0.016)) * (0.7 + 0.5 * C.sstep(-1, 1, fb(1.0, 50, 300, 13)))[..., None] * spall[..., None]
    lime = C.sstep(0.9, 2.0, fb(2.2, 3, 40, 14) + crack * 1.5) * C.sstep(1.25, 1.6, Y)
    col = col * (1 - 0.45 * lime[..., None]) + np.array((0.034, 0.034, 0.032)) * 0.45 * lime[..., None]      # lime bloom along the cracks
    rough = 0.93 + 0.04 * mott - 0.03 * lime
    # the dado: enamel to 1.16 m with a dark line on top, peeling
    top = 1.16 + 0.004 * fb(2.0, 2, 20, 15)
    peel = C.sstep(0.35, 0.75, fb(2.3, 3, 26, 16) + 0.45 * fb(1.4, 20, 160, 17) + 1.1 * crack + 1.4 * spall + 0.9 * C.sstep(0.3, 0.0, Y) + 0.5 * fin - peel_bias)
    paint = C.sstep(top + 0.002, top - 0.002, Y) * (1 - peel)
    band = C.sstep(top - 0.045, top - 0.041, Y)
    green = np.array(paint_col) * (0.94 + 0.08 * fb(2.0, 3, 60, 18))[..., None]            # even, like paint
    pc = green * (1 - band[..., None]) + np.array(line) * band[..., None]
    pc *= (1 - 0.22 * C.sstep(1.0, 2.0, fb(2.0, 5, 30, 19, (1, 12))))[..., None]        # a few dirty runs on the paint
    col = col * (1 - paint[..., None]) + pc * paint[..., None]
    edge = np.clip(paint - C.blur(paint, 0.004, size), 0, 1) * 4      # the curled edge of each flake
    H += 0.0005 * paint + 0.0012 * np.clip(edge, 0, 1)
    rough = rough * (1 - paint) + (0.42 + 0.08 * fb(1.5, 20, 200, 20)) * paint
    # stains
    rust = np.clip(weep * (0.6 + 0.5 * C.sstep(-1, 1, fb(2.0, 6, 60, 21))), 0, 1)[..., None]
    col = col * (1 - 0.8 * rust) + np.array((0.02, 0.008, 0.003)) * 0.8 * rust
    col *= (1 - 0.92 * hole)[..., None]
    wetrun = C.sstep(0.8, 2.0, fb(2.0, 4, 26, 22, (1, 12)))[..., None]
    col *= 1 - 0.35 * wetrun
    foot = C.sstep(0.22, 0.0, Y + 0.05 * mott)[..., None]
    col = col * (1 - 0.75 * foot) + np.array((0.004, 0.0036, 0.003)) * 0.75 * foot      # filth along the floor
    soot = C.sstep(1.6, ly, Y + 0.1 * mott)[..., None]
    col *= 1 - 0.55 * soot
    cav = np.clip((C.blur(H, 0.015, size) - H) * 70, 0, 1)[..., None]
    col *= 1 - 0.5 * cav
    return H - H.min(), col, np.clip(rough, 0.3, 1), size


def tile():
    """Black quarry tiles, eight to the metre: worn dull down the middle of every passage, chipped
    at the edges to the red body, a few cracked across, grey filth in the joints."""
    size = (1.0, 1.0)
    X, Y = W.coords(size)
    sh = X.shape
    rng = np.random.default_rng(83)
    fb = lambda beta, k0, k1, seed, stretch=(1, 1): C.fbm(sh, size, beta, k0, k1, stretch=stretch, seed=seed)
    t = 0.125
    ix, iy = np.floor(X / t).astype(int) % 8, np.floor(Y / t).astype(int) % 8
    tid = ix + 8 * iy
    U, V = np.mod(X, t), np.mod(Y, t)
    wob = 0.0007 * fb(2.0, 6, 60, 1)
    e = np.minimum(np.minimum(U, t - U), np.minimum(V, t - V)) + wob - 0.0022           # distance in from the joint
    chip = C.sstep(0.9, 1.9, fb(2.0, 8, 70, 2)) * C.sstep(0.013, 0.0, e) + C.sstep(2.0, 2.6, fb(1.8, 14, 90, 3))
    chip = np.clip(chip, 0, 1)
    prof = np.clip((e - 0.004 * chip) / 0.0016, 0, 1)
    tilt = rng.normal(0, 0.012, 64)[tid] * (U - t / 2) + rng.normal(0, 0.012, 64)[tid] * (V - t / 2) + rng.normal(0, 0.0003, 64)[tid]
    H = prof * (0.003 + tilt) - 0.0016 * chip * prof
    H += 0.00012 * fb(1.0, 90, 600, 4) * prof - 0.0006 * C.sstep(0.3, 1.6, fb(2.6, 1, 6, 5)) * prof   # trodden hollows
    ang = rng.uniform(0, np.pi, 64)[tid]
    off = rng.uniform(-0.03, 0.03, 64)[tid]
    broke = (rng.random(64) < 0.11)[tid]
    dline = (U - t / 2) * np.cos(ang) + (V - t / 2) * np.sin(ang) - off + 0.004 * fb(2.0, 10, 80, 6)
    crack = np.exp(-(dline / 0.0011) ** 2) * broke * prof
    H -= 0.0013 * crack
    H += np.where(dline > 0, 0.0005, 0.0) * broke * prof                                # one half lifted
    grout = 0.0006 + 0.0006 * fb(1.4, 30, 300, 7)
    H = H * 1.0 + grout * (1 - prof)
    # colour: near black, each tile its own tone, a few fired browner
    tone = rng.uniform(0.7, 1.3, 64)[tid]
    brown = (rng.random(64) < 0.08)[tid][..., None]
    body = np.array((0.0042, 0.0044, 0.0048)) * (1 - brown) + np.array((0.009, 0.0055, 0.0045)) * brown
    col = body * (tone * (0.9 + 0.1 * fb(2.0, 8, 200, 8)))[..., None]
    clay = np.array((0.022, 0.0095, 0.006)) * (0.8 + 0.3 * C.sstep(-1, 1, fb(1.0, 60, 400, 9)))[..., None]
    col = col * (1 - chip[..., None]) + clay * chip[..., None]
    worn = C.sstep(-0.4, 1.2, fb(2.6, 1, 7, 10))                                         # where feet have gone
    col = col * (1 + 0.6 * worn[..., None] * (1 - chip[..., None]))                      # glaze scuffed grey
    dirt = np.array((0.0075, 0.007, 0.0062)) * (0.7 + 0.4 * C.sstep(-1, 1, fb(1.5, 20, 200, 11)))[..., None]
    col = col * prof[..., None] + dirt * (1 - prof[..., None])
    film = C.sstep(0.5, 1.8, fb(2.2, 3, 40, 12))[..., None] * 0.35                       # dust dried in patches
    col = col * (1 - film) + dirt * film
    col *= (1 - 0.7 * crack)[..., None]
    wet = C.sstep(1.2, 1.9, fb(2.8, 1, 10, 13)) * prof                                   # damp that never dries
    col *= (1 - 0.35 * wet)[..., None]
    rough = (0.46 + 0.34 * worn + 0.08 * fb(1.2, 40, 300, 14) + 0.25 * film[..., 0]) * (1 - chip) + 0.92 * chip
    rough = rough * prof + 0.96 * (1 - prof)
    rough = rough - 0.22 * wet
    W.build_floor('service-tile', H - H.min(), col, np.clip(rough, 0.12, 1), size)


def _plant(wseed=None):
    """Plant wall: the same poured concrete, cooler and cleaner, with a grey-blue dado under a
    safety-yellow line."""
    return _concrete(wseed, base=(0.017, 0.0185, 0.02), paint_col=(0.0095, 0.013, 0.019), line=(0.075, 0.05, 0.004), peel_bias=1.0)


def plant_floor():
    """Plant floor: a sealed grey screed, power-floated smooth, crazed and stained, with dark tyre
    and trolley tracks, oil spots and a saw-cut joint round each metre square."""
    size = (1.0, 1.0)
    X, Y = W.coords(size)
    sh = X.shape
    fb = lambda beta, k0, k1, seed, stretch=(1, 1): C.fbm(sh, size, beta, k0, k1, stretch=stretch, seed=seed)
    H = 0.0006 * fb(2.6, 1, 8, 1) + 0.00012 * fb(1.0, 90, 600, 2)
    cut = np.maximum(C.sstep(0.0035, 0.0015, wrapd(X, 1.0)), C.sstep(0.0035, 0.0015, wrapd(Y, 1.0)))         # saw cuts on the tile edge
    H -= 0.003 * cut
    n = fb(2.4, 2, 60, 3)
    craze = np.exp(-(n / 0.008) ** 2) * C.sstep(0.2, 1.3, fb(2.2, 2, 10, 4))
    H -= 0.0006 * craze
    pit = C.sstep(2.4, 3.1, fb(1.7, 30, 240, 5))
    H -= 0.0015 * pit
    mott = fb(2.0, 4, 200, 6)
    col = np.array((0.0125, 0.0135, 0.015)) * ((0.88 + 0.14 * mott) * (1 + 0.04 * fb(0.8, 120, 500, 7)))[..., None]
    track = C.sstep(0.4, 1.6, fb(2.2, 1, 5, 8, (6, 1)))[..., None]                                             # where trolleys run, along the passage
    col *= 1 - 0.4 * track
    oil = C.sstep(1.9, 2.8, fb(2.4, 3, 30, 9))
    col = col * (1 - 0.6 * oil[..., None]) + np.array((0.003, 0.003, 0.0028)) * 0.6 * oil[..., None]
    col *= (1 - 0.5 * craze - 0.6 * pit - 0.85 * cut)[..., None]
    seal = C.sstep(-0.6, 1.0, fb(2.4, 1.5, 12, 10))                                                            # worn sealer: shiny where it survives
    rough = np.clip(0.82 - 0.07 * seal + 0.1 * track[..., 0] - 0.25 * oil + 0.15 * cut, 0.45, 1)       # nearly even: patches of shine read as a noise map
    W.build_floor('plant-floor', H - H.min(), col, rough, size)


def plant_ceiling():
    """Plant ceiling: the underside of a ribbed steel deck, eight ribs to the metre, painted long ago:
    rust in the troughs and along the laps, soot, a water stain or two."""
    size = (1.0, 1.0)
    X, Y = W.coords(size)
    sh = X.shape
    fb = lambda beta, k0, k1, seed, stretch=(1, 1): C.fbm(sh, size, beta, k0, k1, stretch=stretch, seed=seed)
    d = wrapd(X, 0.125)                                              # ribs run along the passage
    rib = C.sstep(0.014, 0.05, d)                                    # 0 in the trough, 1 on the flat that hangs lowest
    H = 0.012 * rib          # shallow, with easy slopes: the 24 x 24 game mesh cannot follow deep ribs and the bake leaves pale stripes + 0.0004 * fb(2.4, 2, 30, 1)
    lap = C.sstep(0.004, 0.0015, wrapd(Y - 0.5, 1.0)) * rib          # where two sheets overlap, once per tile
    H += 0.0015 * C.sstep(0.0, 0.5, Y - 0.5) * 0 + 0.0012 * lap
    for sx in (0.1875, 0.6875):                                      # fixings
        fx = np.exp(-(((X - sx) ** 2 + (wrapd(Y - 0.25, 0.5)) ** 2) / 0.007 ** 2))
        H += 0.003 * fx
    mott = fb(2.0, 4, 200, 2)
    col = np.array((0.0058, 0.0068, 0.0085)) * ((0.85 + 0.18 * mott) * (1 + 0.04 * fb(0.8, 120, 500, 3)))[..., None]      # dark: it hangs 0.6 m from the player's light
    rust = np.clip(C.sstep(0.2, 1.4, fb(2.2, 3, 60, 4)) * (0.35 + 0.9 * (1 - rib)) + 1.2 * lap + C.sstep(1.2, 2.0, fb(2.4, 1.5, 10, 5)), 0, 1)[..., None]
    col = col * (1 - 0.85 * rust) + np.array((0.016, 0.007, 0.003)) * (0.7 + 0.5 * C.sstep(-1, 1, fb(1.0, 60, 400, 6)))[..., None] * 0.85 * rust
    soot = C.sstep(-0.8, 1.4, fb(2.4, 1.5, 9, 7))[..., None]
    col *= 1 - 0.5 * soot
    col *= (1 - 0.45 * (1 - rib))[..., None]                         # the troughs sit in their own dark
    rough = np.clip(0.82 + 0.12 * rust[..., 0] + 0.05 * soot[..., 0], 0.5, 1)
    W.build_floor('plant-ceiling', H - H.min(), col, rough, size)


BUILD = {'plant-ceiling': plant_ceiling, 'plant-wall': lambda: W.panel('plant-wall', _plant), 'plant-wall-b': lambda: W.panel('plant-wall-b', _plant, 400), 'plant-floor': plant_floor,
         'service-concrete': lambda: W.panel('service-concrete', _concrete), 'service-concrete-b': lambda: W.panel('service-concrete-b', _concrete, 400),
         'service-concrete-c': lambda: W.panel('service-concrete-c', _concrete, 800), 'service-tile': tile}

if __name__ == '__main__':
    for nm in C.arg():
        C.reset()
        BUILD[nm]()
