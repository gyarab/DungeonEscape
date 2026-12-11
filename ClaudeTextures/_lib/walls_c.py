"""More tiling surfaces: ceilings for the dungeon and the castle cellar, cave wall, floor and
ceiling, and the wet stone of the Flooded Cistern. Ceilings are built like floor tiles (relief
toward the viewer); the game turns them over.
Usage: blender -b --python walls_c.py -- <name> ..."""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import bpy
import ctlib as C
import walls as W
from walls_b import wrapd


def _fb(sh, size):
    return lambda beta, k0, k1, seed, stretch=(1, 1): C.fbm(sh, size, beta, k0, k1, stretch=stretch, seed=seed)


def crypt_ceiling():
    """Dungeon ceiling: long rough slabs laid across the passage, black with torch smoke, lime
    weeping from the joints and hardening into little teats."""
    size = (1.0, 1.0)
    f = W.masonry(size, 61, course=(0.3, 0.5), length=(0.45, 0.9), mortar=0.005, relief=0.012, bevel=(0.005, 0.012),
                  wobble=0.004, slope=0.03, corner=(0.008, 0.03), tooling=0.0004, jumpers=0, wrap_y=True, chip=0.008)
    pal = [(0.014, 0.015, 0.016), (0.022, 0.022, 0.021), (0.018, 0.019, 0.02), (0.025, 0.023, 0.021)]
    col = W.tint_blocks(f, size, 61, pal, (0.005, 0.0045, 0.004), dark_share=0.3, dust=0.0, strata=0.12)
    H, crack = W.break_slabs(f, size, 61, share=0.25)
    H, col, rough = W.weather(H, col, f['prof'], size, 61, moss=0.0, damp=0.6, grime=1.0, floor=True, crack=crack, pits=f['pits'],
                              rough0=0.93, wet_rough=0.55, edge_light=0.02)
    fb = _fb(H.shape, size)
    soot = C.sstep(-1.2, 1.2, fb(2.4, 1.5, 12, 3))[..., None]
    col = col * (1 - 0.75 * soot)                                                    # smoke
    lime = C.sstep(1.6, 2.4, fb(2.0, 6, 60, 4) + 1.4 * (1 - f['prof']))
    col = col * (1 - 0.6 * lime[..., None]) + np.array((0.04, 0.039, 0.035)) * 0.6 * lime[..., None]
    teat = C.sstep(2.5, 3.3, fb(1.6, 30, 160, 5) + 1.0 * lime)
    H = H + 0.004 * lime + 0.006 * teat
    W.build_floor('crypt-ceiling', H - H.min(), col, rough, size)


def castle_ceiling():
    """Cellar ceiling: three oak joists to the metre with wide boards laid over them, dry, smoked
    brown-black, dust and old web in the angles."""
    size = (1.0, 1.0)
    X, Y = W.coords(size)
    sh = X.shape
    fb = _fb(sh, size)
    rng = np.random.default_rng(67)
    # boards run along x above the joists, five to the metre
    bw = 0.2
    bi = np.floor(Y / bw).astype(int) % 5
    gap = np.exp(-(wrapd(Y, bw) / 0.0022) ** 2)
    Hb = rng.normal(0, 0.0012, 5)[bi] + 0.0006 * fb(1.6, 8, 300, 1, (18, 1)) - 0.004 * gap
    cb = np.array((0.0075, 0.0055, 0.0038))[None, None, :] * (rng.uniform(0.7, 1.3, 5)[bi] * (0.85 + 0.2 * fb(1.8, 4, 200, 2, (10, 1))))[..., None]
    knot = C.sstep(2.6, 3.2, fb(2.0, 10, 40, 3))
    cb *= (1 - 0.6 * knot - 0.85 * gap)[..., None]
    # joists run along y
    jd = wrapd(X - 1 / 6, 1 / 3)
    prof = C.sstep(0.058, 0.046, jd)
    arris = C.sstep(0.046, 0.058, jd) * C.sstep(0.07, 0.058, jd)
    Hj = 0.036 * prof + 0.0007 * fb(1.6, 8, 300, 4, (1, 18)) * prof - 0.0015 * np.exp(-(fb(2.2, 2, 30, 5, (1, 6)) / 0.012) ** 2) * prof    # shakes
    ji = np.floor(X * 3).astype(int) % 3
    cj = np.array((0.006, 0.0043, 0.003))[None, None, :] * (rng.uniform(0.75, 1.25, 3)[ji] * (0.85 + 0.2 * fb(1.8, 4, 200, 6, (1, 10))))[..., None]
    H = Hb * (1 - prof) + Hj
    col = cb * (1 - prof[..., None]) + cj * prof[..., None]
    col *= (1 - 0.55 * arris)[..., None]                                             # shadow line beside each joist
    smoke = C.sstep(-1.0, 1.4, fb(2.4, 1.5, 10, 7))[..., None]
    col *= 1 - 0.55 * smoke
    dust = (C.sstep(0.075, 0.06, jd) * C.sstep(0.05, 0.062, jd) * C.sstep(0.2, 1.6, fb(2.0, 5, 60, 8)))[..., None]       # web and dust in the angles
    col = col * (1 - 0.6 * dust) + np.array((0.02, 0.019, 0.017)) * 0.6 * dust
    rough = np.clip(0.9 + 0.05 * fb(1.2, 30, 300, 9), 0.6, 1)
    W.build_floor('castle-ceiling', H - H.min(), col, rough, size)


def _rock(size, seed, relief, ledge=0.012, tilt=0.06, relay=None):
    """Fractured rock face: irregular blocks, each broken on its own tilted plane and standing
    more or less proud, hairline fractures between them, big swells behind. Tiles both ways.
    (ledge and tilt are kept for the callers; contour-line bedding read as wood grain.)"""
    X, Y = W.coords(size)
    fb = _fb(X.shape, size)
    f = W.flagstones(size, seed, n=max(6, int(round(9 * size[0] * size[1]))), mortar=0.002, relief=relief * 0.7, bevel=(0.004, 0.016), wobble=0.007,
                     slope=6.0 * relief, tooling=0.0, relax=1, pairs=3, relay=relay)
    H = f['H'] + relief * 0.3 * fb(2.7, 1, 7, seed) + 0.0004 * fb(1.0, 80, 600, seed + 7)
    return X, Y, H, fb, 1 - f['prof'], f['crack']


def _cave(wseed=None):
    """Cave wall: dark bedded slate, the beds standing out as ledges, wet seams, rust and lime
    bleeding from the joints, moss where the floor keeps it damp."""
    size = (1.0, 2.12)
    X, Y, H, fb0, joint, part = _rock(size, 71, 0.027, relay=None if wseed is None else 1)          # shallow enough for the panel mesh to follow: deeper, the bake misses and leaves flat tan patches
    shift = 0 if wseed is None else wseed          # a variant keeps the rock and moves the stains, seeps, lime and moss
    fb = lambda beta, k0, k1, seed, stretch=(1, 1): fb0(beta, k0, k1, seed + shift, stretch)
    mott = fb(2.0, 4, 200, 20)
    col = np.array((0.0105, 0.0112, 0.0125)) * ((0.8 + 0.25 * mott) * (1 + 0.06 * fb(0.8, 120, 500, 21)))[..., None]
    band = C.sstep(0.3, 1.5, fb(2.2, 1, 6, 22, (1, 5)))[..., None]                    # browner beds
    col = col * (1 - 0.5 * band) + np.array((0.013, 0.0105, 0.0085)) * 0.5 * band
    col *= (1 - 0.65 * joint - 0.75 * part)[..., None]
    seep = C.sstep(0.7, 1.9, fb(2.0, 4, 24, 23, (1, 11)) + 0.4 * joint)
    rust = (seep * C.sstep(0.2, 1.4, fb(2.2, 2, 14, 24)))[..., None]
    col = col * (1 - 0.6 * rust) + np.array((0.018, 0.008, 0.0035)) * 0.6 * rust
    lime = (C.sstep(1.3, 2.2, fb(2.0, 5, 50, 25) + 0.3 * joint) * C.sstep(0.9, 1.4, Y))[..., None]     # 0.3: the full joint mask paints flat pale polygons
    col = col * (1 - 0.5 * lime) + np.array((0.04, 0.04, 0.037)) * 0.5 * lime
    wet = np.clip(seep * 0.9 + C.sstep(0.5, 0.0, Y + 0.1 * mott), 0, 1)
    col *= (1 - 0.45 * wet)[..., None]
    cav = np.clip((C.blur(H, 0.02, size) - H) * 55, 0, 1)
    moss = C.sstep(0.95, 1.2, fb(2.3, 3, 60, 26) * 0.55 + cav * 0.8 + 1.2 * C.sstep(1.1, 0.0, Y) - 0.1)
    mc = np.array((0.011, 0.021, 0.007)) * (0.7 + 0.5 * C.sstep(-1, 1, fb(0.8, 120, 500, 27)))[..., None]
    col = col * (1 - moss[..., None]) + mc * moss[..., None]
    col *= (1 - 0.5 * cav)[..., None]
    rough = np.clip(0.9 + 0.05 * mott - 0.32 * wet + 0.1 * moss, 0.5, 1)
    return H - H.min(), col, rough, size


def _cave_flat(name, seed, ceiling):
    size = (1.0, 1.0)
    X, Y, H, fb, joint, part = _rock(size, seed, 0.022, ledge=0.006, tilt=0.03)
    H = H * 0.8
    mott = fb(2.0, 4, 200, seed + 20)
    col = np.array((0.0095, 0.0102, 0.0112)) * ((0.8 + 0.25 * mott) * (1 + 0.06 * fb(0.8, 120, 500, seed + 21)))[..., None]
    col *= (1 - 0.6 * joint - 0.4 * part)[..., None]
    low = C.sstep(0.004, -0.006, H - C.blur(H, 0.1, size))                            # hollows
    if ceiling:
        soot = C.sstep(-1.0, 1.3, fb(2.4, 1.5, 10, seed + 22))[..., None]
        col *= 1 - 0.6 * soot
        nub = C.sstep(2.4, 3.2, fb(1.6, 25, 140, seed + 23) + joint)
        H += 0.007 * nub
        col = col * (1 - 0.5 * nub[..., None]) + np.array((0.035, 0.034, 0.03)) * 0.5 * nub[..., None]     # lime drips
        wet = np.clip(C.sstep(0.6, 1.8, fb(2.6, 1.5, 12, seed + 24)), 0, 1)
    else:
        grit = low * C.sstep(-0.5, 0.5, fb(1.2, 30, 200, seed + 22))                  # gravel washed into the hollows
        H += 0.003 * grit * C.sstep(-1, 1, fb(1.0, 60, 300, seed + 23))
        col = col * (1 - 0.7 * grit[..., None]) + np.array((0.016, 0.0145, 0.012)) * (0.7 + 0.5 * C.sstep(-1, 1, fb(1.0, 60, 300, seed + 23)))[..., None] * 0.7 * grit[..., None]
        wet = np.clip(low * 0.6 + C.sstep(1.0, 1.9, fb(2.6, 1.5, 12, seed + 24)), 0, 1)
    col *= (1 - 0.45 * wet)[..., None]
    cav = np.clip((C.blur(H, 0.02, size) - H) * 55, 0, 1)
    col *= (1 - 0.5 * cav)[..., None]
    rough = np.clip(0.92 + 0.04 * mott - 0.4 * wet, 0.45, 1)
    W.build_floor(name, H - H.min(), col, rough, size)


def _cistern(wseed=None):
    """Cistern wall: the dungeon's stone under water for years. Below the tide line it is black-
    green and slick; a pale crust marks where the water stood; above it runs rust and moss."""
    size = (1.0, 2.12)
    pal = [(0.02, 0.023, 0.022), (0.03, 0.031, 0.028), (0.024, 0.028, 0.027), (0.034, 0.032, 0.027), (0.018, 0.021, 0.022)]
    H, col, rough = W.stone_wall(size, 91, pal, (0.009, 0.009, 0.0085), moss=1.0, soot=0.3, damp=1.0, wseed=wseed, relay=None if wseed is None else 1, edge_joint=False,     # no joints on the seam: they stacked into a column every metre
                                
                                 course=(0.16, 0.28), length=(0.24, 0.48), mortar=0.004, relief=0.013, bevel=(0.003, 0.009), wobble=0.003)
    X, Y = W.coords(size)
    fb0 = _fb(H.shape, size)
    fb = lambda beta, k0, k1, seed, stretch=(1, 1): fb0(beta, k0, k1, seed + (0 if wseed is None else wseed), stretch)     # the tide line, crust and rust runs differ on a variant
    line = 0.72 + 0.012 * fb(2.2, 2, 20, 1)
    under = C.sstep(line + 0.01, line - 0.03, Y)[..., None]
    algae = np.array((0.0035, 0.0065, 0.004)) * (0.7 + 0.5 * C.sstep(-1, 1, fb(1.4, 20, 200, 2)))[..., None]
    col = col * (1 - 0.8 * under) + algae * 0.8 * under
    crust = (C.sstep(line - 0.012, line, Y) * C.sstep(line + 0.06, line + 0.012, Y) * C.sstep(-0.6, 1.2, fb(2.0, 6, 80, 3)))[..., None]
    col = col * (1 - 0.75 * crust) + np.array((0.045, 0.043, 0.036)) * 0.75 * crust
    run = (C.sstep(0.9, 1.9, fb(2.0, 4, 24, 4, (1, 12))) * C.sstep(line, line + 0.2, Y))[..., None]
    col = col * (1 - 0.55 * run) + np.array((0.02, 0.009, 0.004)) * 0.55 * run
    rough = np.clip(rough * (1 - under[..., 0]) + (0.18 + 0.1 * fb(1.4, 20, 200, 5)) * under[..., 0] + 0.2 * crust[..., 0], 0.1, 1)
    H = H + 0.0015 * crust[..., 0]
    return H, col, rough, size


def cistern_floor():
    """Cistern floor: the dungeon's flags, never dry: silt in every joint, water standing in the
    worn places, green at the edges of the puddles."""
    size = (1.0, 1.0)
    f = W.masonry(size, 93, course=(0.2, 0.34), length=(0.26, 0.52), mortar=0.0045, relief=0.011, bevel=(0.004, 0.01),
                  wobble=0.004, slope=0.03, corner=(0.008, 0.03), tooling=0.0003, jumpers=1, wrap_y=True, chip=0.005, warp=0.022)
    pal = [(0.013, 0.015, 0.016), (0.02, 0.021, 0.02), (0.016, 0.019, 0.02), (0.023, 0.022, 0.02), (0.011, 0.013, 0.014)]
    col = W.tint_blocks(f, size, 93, pal, (0.006, 0.0055, 0.0045), dark_share=0.3, dust=0.0, strata=0.1)
    H, crack = W.break_slabs(f, size, 93, share=0.25)
    H, col, rough = W.weather(H, col, f['prof'], size, 93, moss=0.9, damp=1.0, grime=1.0, floor=True, crack=crack, pits=f['pits'],
                              rough0=0.75, wet_rough=0.2, moss_col=(0.008, 0.016, 0.007), edge_light=0.02)
    fb = _fb(H.shape, size)
    pool = C.sstep(0.003, -0.004, H - C.blur(H, 0.12, size)) * C.sstep(-0.3, 0.8, fb(2.6, 1, 8, 1))
    level = np.percentile(H, 35)
    H = np.where(pool > 0.5, np.maximum(H, level), H)                                 # standing water lies flat
    col = col * (1 - 0.6 * pool[..., None]) + np.array((0.004, 0.006, 0.005)) * 0.6 * pool[..., None]
    rough = np.clip(rough * (1 - pool) + 0.06 * pool, 0.05, 1)
    W.build_floor('cistern-floor', H - H.min(), col, rough, size)


def _tower(wseed=None):
    """Bell tower wall: big pale ashlar, weathered and lichened, with a square putlog hole
    left by the builders' scaffold."""
    size = (1.0, 2.12)
    pal = [(0.03, 0.029, 0.026), (0.042, 0.039, 0.033), (0.035, 0.035, 0.033), (0.047, 0.042, 0.034), (0.026, 0.027, 0.026)]
    H, col, rough = W.stone_wall(size, 101, pal, (0.014, 0.013, 0.011), moss=0.55, soot=0.25, damp=0.45, wseed=wseed, relay=None if wseed is None else 1, edge_joint=False,
                                
                                 course=(0.2, 0.32), length=(0.3, 0.62), mortar=0.004, relief=0.012, bevel=(0.003, 0.009), wobble=0.003)
    X, Y = W.coords(size)
    fb0 = _fb(H.shape, size)
    fb = lambda beta, k0, k1, seed, stretch=(1, 1): fb0(beta, k0, k1, seed + (0 if wseed is None else wseed), stretch)
    hole = np.zeros(H.shape)
    for hx in ():                                            # no putlog hole: at this depth it reads as a dark sticker
        hole = np.maximum(hole, C.sstep(0.036, 0.03, np.maximum(wrapd(X - hx, size[0]), np.abs(Y - 1.38))))
    H = H - 0.012 * hole
    col = col * (1 - 0.93 * hole[..., None])
    lich = (C.sstep(1.1, 1.7, fb(2.2, 4, 60, 2)) * C.sstep(0.6, 1.2, Y))[..., None]            # grey-yellow lichen higher up
    col = col * (1 - 0.6 * lich) + np.array((0.04, 0.041, 0.027)) * 0.6 * lich
    return H - H.min(), col, rough, size


def foundry_grating():
    """Foundry floor: heavy iron grating over a black drain channel, wet, scaled with rust."""
    size = (1.0, 1.0)
    X, Y = W.coords(size)
    fb = _fb(X.shape, size)
    bar = C.sstep(0.0085, 0.006, wrapd(X, 0.04))                      # bearing bars, 25 to the metre
    cross = C.sstep(0.007, 0.0045, wrapd(Y, 0.125))                   # cross rods, 8 to the metre
    frame = np.maximum(C.sstep(0.03, 0.026, wrapd(X, 1.0)), C.sstep(0.03, 0.026, wrapd(Y, 1.0)))     # each panel in its own frame
    top = np.maximum(np.maximum(bar, cross * 0.75), frame)
    H = 0.024 * top + 0.0006 * fb(1.4, 30, 300, 1) * top
    rust = C.sstep(-0.2, 1.2, fb(2.2, 3, 60, 2))[..., None]
    iron = np.array((0.0045, 0.0045, 0.005)) * (1 - rust) + np.array((0.017, 0.0075, 0.0032)) * rust
    iron = iron * (0.8 + 0.3 * C.sstep(-1, 1, fb(1.0, 60, 400, 3)))[..., None]
    wear = (C.sstep(-0.3, 1.2, fb(2.6, 1, 6, 4)) * (top > 0.5))[..., None]                 # bright where boots polish it
    iron = iron * (1 - 0.6 * wear) + np.array((0.02, 0.02, 0.022)) * 0.6 * wear
    col = iron * top[..., None] + np.array((0.0006, 0.0006, 0.0007)) * (1 - top[..., None])
    wet = C.sstep(0.6, 1.8, fb(2.6, 1.5, 12, 5))
    rough = np.clip((0.75 - 0.35 * wear[..., 0] - 0.4 * wet) * top + 0.2 * (1 - top), 0.1, 1)
    W.build_floor('foundry-grating', H, col, rough, size)


def _panel(name, make, wseed=None):
    """Build a wall panel; with wseed, a variant with the same stones but other weathering, equal
    to the original within 4 cm of its edges so the two can stand side by side."""
    H, col, rough, size = make()
    if wseed is not None:
        H1, c1, r1, _ = make(wseed)
        X, Y = W.coords(size)
        w = C.sstep(0.04, 0.16, np.minimum(X, size[0] - X))
        H, col, rough = H * (1 - w) + H1 * w, col * (1 - w[..., None]) + c1 * w[..., None], rough * (1 - w) + r1 * w
    W.build_wall(name, H, col, rough, size)


BUILD = {'cave-wall': lambda: _panel('cave-wall', _cave), 'cave-wall-b': lambda: _panel('cave-wall-b', _cave, 500),
         'foundry-grating': foundry_grating, 'tower-wall': lambda: _panel('tower-wall', _tower), 'tower-wall-b': lambda: _panel('tower-wall-b', _tower, 311),
         'cistern-wall-b': lambda: _panel('cistern-wall-b', _cistern, 313), 'crypt-ceiling': crypt_ceiling, 'castle-ceiling': castle_ceiling,
         'cave-floor': lambda: _cave_flat('cave-floor', 75, False), 'cave-ceiling': lambda: _cave_flat('cave-ceiling', 79, True),
         'cistern-wall': lambda: _panel('cistern-wall', _cistern), 'cistern-floor': cistern_floor}

if __name__ == '__main__':
    for nm in C.arg():
        C.reset()
        BUILD[nm]()
