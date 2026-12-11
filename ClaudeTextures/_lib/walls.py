"""Walls and floors. Usage: blender -b --python walls.py -- <name> [<name> ...]"""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import bpy
import ctlib as C

N = 1024


def coords(size):
    lx, ly = size
    xs = (np.arange(N) + 0.5) / N * lx
    ys = (np.arange(N) + 0.5) / N * ly
    return np.meshgrid(xs, ys)


def masonry(size, seed, course, length, mortar, relief, bevel, wobble, slope=0.04, corner=(0.006, 0.025),
            tooling=0.0004, jumpers=3, bounds=None, wrap_y=False, edge_joint=True, chip=0.009, warp=0.0, relay=None, relay_zone=0.17):
    """Irregular coursed blocks, periodic in x. Each block gets chisel facets (min of tilted planes),
    its own depth, corner radius, bevel and tooling direction. A few 'jumper' blocks span two courses
    so the bed joints are not unbroken stripes. Every second course has a joint on the tile edge.
    bounds: explicit course boundaries instead of random ones. wrap_y: courses also tile vertically
    (floors). edge_joint=False staggers every course so no joints line up on the tile edge (brick).
    length may be a function rng -> length (brick bond with headers). chip: depth of the edge chips.
    warp: bends the whole layout by this many metres so joints wander and blocks go out of square.
    relay: an int relays the stones of every course differently while keeping the courses and
    every joint within relay_zone of the panel edge (so also the stones that cross it): a relaid
    panel still meets the original (walls only). Returns a dict of fields on the texture grid."""
    lx, ly = size
    rng = np.random.default_rng(seed)
    X, Y = coords(size)
    if warp:
        X = (X + warp * C.fbm(X.shape, size, 2.4, 1, 5, seed=seed + 40)) % lx
        Y = (Y + warp * C.fbm(X.shape, size, 2.4, 1, 5, seed=seed + 41)) % ly
    if bounds is not None:
        b = np.array(bounds, float)
    else:
        b = [0.0]
        while b[-1] < ly - course[0] * 0.6:
            b.append(b[-1] + rng.uniform(*course))
        if wrap_y:
            b = list(np.array(b) * ly / b[-1])
        else:
            b[-1] = ly + 0.02
        b = np.array(b)
    nc = len(b) - 1
    ci = np.clip(np.searchsorted(b, Y, side='right') - 1, 0, nc - 1)
    y0, y1 = b[ci], b[ci + 1]
    dx = np.zeros_like(X)
    U = np.zeros_like(X)
    sid = np.zeros(X.shape, int)
    for c in range(nc):
        m = ci == c
        cuts = [0.0]
        while cuts[-1] < lx:
            cuts.append(cuts[-1] + (length(rng) if callable(length) else rng.uniform(*length)))
        cuts = np.array(cuts) * lx / cuts[-1]
        off = 0.0 if c % 2 == 0 and edge_joint and not wrap_y else rng.uniform(0.25, 0.75) * lx
        if relay is not None:
            r2 = np.random.default_rng(relay * 1000 + c)
            draw = lambda: length(r2) if callable(length) else r2.uniform(*length)
            edge = (-off) % lx                                   # where the panel edge falls in this course
            cu = np.unique(np.round((cuts - edge) % lx, 6))      # the joints, measured from the edge
            a_ = cu[cu >= relay_zone].min()                      # the first and last joints that stay
            b_ = cu[cu <= lx - relay_zone].max()
            keep = set(cu[(cu <= a_) | (cu >= b_)].tolist())
            u0 = float((0.0 - edge) % lx)                        # the course's own seam has to remain a joint
            marks = [a_] + ([u0] if a_ + 0.05 < u0 < b_ - 0.05 else []) + [b_]
            for lo_, hi_ in zip(marks[:-1], marks[1:]):          # lay each stretch between kept joints afresh
                ls = []
                while sum(ls) < hi_ - lo_:
                    ls.append(draw())
                if len(ls) > 1 and sum(ls) - (hi_ - lo_) > ls[-1] / 2:
                    ls.pop()
                keep |= set((lo_ + np.cumsum(ls)[:-1] * (hi_ - lo_) / sum(ls)).tolist()) | {lo_, hi_}
            cuts = np.unique(np.round(np.concatenate([(np.array(sorted(keep)) + edge) % lx, [0.0, lx]]), 6))
        xr = (X[m] - off) % lx
        k = np.clip(np.searchsorted(cuts, xr, side='right') - 1, 0, len(cuts) - 2)
        dx[m] = np.minimum(xr - cuts[k], cuts[k + 1] - xr)
        U[m] = xr - (cuts[k] + cuts[k + 1]) / 2
        sid[m] = c * 64 + k
    used = set()
    for j in range(jumpers):
        c = int(rng.integers(1, nc - 2))
        if {c - 1, c, c + 1} & used:
            continue
        used |= {c, c + 1}
        ln, xa = rng.uniform(0.16, 0.26), rng.uniform(0, lx)
        rows = (ci == c) | (ci == c + 1)
        xr = (X - xa) % lx
        ins = rows & (xr < ln)
        out = rows & ~ins
        dx[out] = np.minimum(dx, np.minimum(xr - ln, lx - xr))[out]
        dx[ins] = np.minimum(xr, ln - xr)[ins]
        U[ins] = (xr - ln / 2)[ins]
        y0[ins], y1[ins] = b[c], b[c + 2]
        sid[ins] = nc * 64 + j
    V = Y - (y0 + y1) / 2
    dy = np.minimum(Y - y0, y1 - Y)
    sh = X.shape
    dx = dx + C.fbm(sh, size, 2.2, 3, 28, seed=seed + 1) * wobble
    dy = dy + C.fbm(sh, size, 2.2, 3, 28, seed=seed + 2) * wobble
    ns = sid.max() + 1
    r = rng.uniform(*corner, ns)[sid]
    qx, qy = r - dx, r - dy
    e = -(np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)) + np.minimum(np.maximum(qx, qy), 0) - r)
    return _faces(rng, e, U, V, X, Y, sid, ns, size, seed, mortar, relief, bevel, slope, tooling, chip)


def _faces(rng, e, U, V, X, Y, sid, ns, size, seed, mortar, relief, bevel, slope, tooling, chip=0.009):
    """Relief of the blocks once the layout is known: e = distance inside a block from its edge,
    U, V = position relative to the block's centre, sid = block id."""
    sh = X.shape
    depth = rng.uniform(0.4, 1.0, ns)[sid] * relief
    bev = rng.uniform(*bevel, ns)[sid]
    face = np.full(sh, 1.0)
    for i in range(3):
        face = np.minimum(face, rng.uniform(0, 0.005, ns)[sid] + rng.normal(0, slope, ns)[sid] * U
                          + rng.normal(0, slope, ns)[sid] * V)
    face = np.clip(face, -0.01, 0.006)
    face = face + C.fbm(sh, size, 3.0, 3, 30, seed=seed + 3) * 0.0011
    th = rng.uniform(0, np.pi, ns)[sid]                       # chisel marks, one direction per block
    lam = rng.uniform(0.012, 0.022, ns)[sid]
    warp = C.fbm(sh, size, 2.0, 8, 60, seed=seed + 4) * 0.0025
    tool = np.sin(2 * np.pi * (U * np.cos(th) + V * np.sin(th) + warp) / lam + rng.uniform(0, 6.3, ns)[sid])
    peck = C.sstep(-0.2, 0.9, C.fbm(sh, size, 1.6, 14, 90, seed=seed + 20))     # broken into patches of strokes
    tool = np.clip(tool, -0.3, 1) * peck * rng.uniform(0.15, 1, ns)[sid] * tooling
    hi = C.fbm(sh, size, 1.0, 80, 600, seed=seed + 5)
    face = face + tool + hi * 0.0001
    pits = C.sstep(2.3, 3.2, C.fbm(sh, size, 1.7, 18, 160, seed=seed + 6)) * 0.002
    chips = C.sstep(1.0, 2.2, C.fbm(sh, size, 2.0, 9, 70, seed=seed + 18)) * chip
    prof = np.clip((e - chips - mortar) / bev, 0, 1) ** 0.9
    n = C.fbm(sh, size, 2.4, 2.5, 60, seed=seed + 7)
    crack = np.exp(-(n / 0.012) ** 2) * C.sstep(1.0, 1.7, C.fbm(sh, size, 2.2, 2, 12, seed=seed + 8)) * prof
    gone = C.sstep(1.0, 1.9, C.fbm(sh, size, 2.0, 6, 60, seed=seed + 9))
    mort = 0.001 + 0.001 * hi + 0.0012 * C.fbm(sh, size, 1.5, 25, 200, seed=seed + 14) - 0.005 * gone
    H = mort + (0.004 + depth + face - pits - crack * 0.0015 - mort) * prof
    # sedimentary banding, nearly level, one tilt per block
    ts = rng.normal(0, 0.18, ns)[sid]
    q = (V * np.cos(ts) - U * np.sin(ts)) + C.fbm(sh, size, 2.2, 3, 40, seed=seed + 19) * 0.006
    strata = (np.sin(q * 190 + rng.uniform(0, 6.3, ns)[sid]) * 0.6 + np.sin(q * 470 + 1.7) * 0.4) * rng.uniform(0, 1, ns)[sid]
    return dict(H=H, sid=sid, e=e, X=X, Y=Y, U=U, V=V, hi=hi, prof=prof, crack=crack, pits=pits / 0.002, gone=gone,
                strata=strata, rng=rng, ns=ns)


def stone_wall(size, seed, pal, mortar_col, moss, soot, damp, dust=0.05, grime=1.0, dark_share=0.3, wseed=None, **kw):
    lx, ly = size
    f = masonry(size, seed, **kw)
    if wseed is not None:        # same blocks, different colours and weathering (panel variants); None leaves the approved wall untouched
        seed = wseed
    H, sid, Y, hi, prof = f['H'], f['sid'], f['Y'], f['hi'], f['prof']
    sh = H.shape
    rng = np.random.default_rng(seed + 10)
    ns = f['ns']
    t = rng.random(ns)[sid][..., None]
    k = rng.integers(0, len(pal) - 1, ns)[sid]
    pal = np.array(pal)
    base = pal[k] * (1 - t) + pal[k + 1] * t
    base = base * np.where(rng.random(ns) < dark_share, rng.uniform(0.5, 0.72, ns), rng.uniform(0.82, 1.22, ns))[sid][..., None]
    mott = C.fbm(sh, size, 2.0, 6, 200, seed=seed + 11)
    spk = C.fbm(sh, size, 0.8, 120, 500, seed=seed + 15)
    base = base * (0.86 + 0.12 * mott[..., None]) * (1 + 0.035 * spk[..., None]) * (1 + 0.16 * f['strata'][..., None])
    dustm = np.clip(C.sstep(-0.3, 1.5, C.fbm(sh, size, 1.8, 5, 120, seed=seed + 16)) * dust, 0, 1)[..., None]
    base = base * (1 - dustm) + np.array((0.14, 0.135, 0.12)) * dustm
    mcol = np.array(mortar_col) * (0.8 + 0.25 * hi[..., None] * 0.5 + 0.12 * mott[..., None])
    col = base * prof[..., None] + mcol * (1 - prof[..., None])
    cav = np.clip((C.blur(H, 0.02, size) - H) * 55, 0, 1)[..., None]
    col = col * (1 - cav) + col * np.array((0.4, 0.37, 0.33)) * cav
    edge = np.clip((H - C.blur(H, 0.004, size)) * 300, 0, 1)
    col *= (1 + 0.12 * edge)[..., None]
    stain = C.sstep(-0.5, 2.0, C.fbm(sh, size, 2.8, 2, 60, seed=seed + 17))[..., None]
    col *= 1 - 0.45 * stain * grime
    run = C.sstep(0.9, 2.0, C.fbm(sh, size, 2.0, 5, 30, stretch=(1, 14), seed=seed + 21))[..., None]   # sooty runs
    col *= 1 - 0.3 * run * grime
    col *= (1 - 0.6 * f['crack'])[..., None] * (1 - 0.35 * f['pits'])[..., None]
    streak = C.sstep(0.6, 1.8, C.fbm(sh, size, 2.0, 4, 22, stretch=(1, 10), seed=seed + 12))
    wet = np.clip((streak * 0.9 + C.sstep(0.55, 0.0, Y + 0.12 * mott)) * damp, 0, 1)
    col *= (1 - 0.5 * wet)[..., None]
    # moss: clumps with a clear edge, rooted in joints and hollows, thick near the floor
    mf = C.fbm(sh, size, 2.3, 3, 60, seed=seed + 13) * 0.55 + (1 - prof) * 0.7 + cav[..., 0] * 0.6
    mm = C.sstep(0.95, 1.2, mf + 1.25 * C.sstep(1.25, 0.0, Y) - 0.15 + 0.1 * spk) * moss
    mossc = np.array((0.017, 0.034, 0.008)) * (0.6 + 0.7 * C.sstep(-1, 1, spk)[..., None]) * (0.8 + 0.3 * mott[..., None])
    col = col * (1 - mm[..., None]) + mossc * mm[..., None]
    sootm = C.sstep(ly * 0.55, ly, Y + 0.15 * mott) * soot
    col *= (1 - 0.7 * sootm)[..., None]
    rough = 0.86 + 0.05 * hi - 0.08 * edge
    rough = rough * prof + 0.97 * (1 - prof)
    rough = rough - 0.3 * wet + 0.1 * mm
    H = H + mm * 0.003 * (0.6 + 0.4 * spk)
    return H, col, np.clip(rough, 0.3, 1)


def flagstones(size, seed, n=11, mortar=0.007, relief=0.006, bevel=(0.008, 0.02), wobble=0.004, slope=0.02,
               tooling=0.0, relax=2, pairs=0, relay=None):
    """Irregular polygonal paving that tiles in both directions: a relaxed Voronoi layout on the torus.
    pairs: extra stones set close beside others, which gives long straight shared edges and odd
    sizes, like slabs that broke in two, instead of an even honeycomb."""
    lx, ly = size
    rng = np.random.default_rng(seed)
    X, Y = coords(size)
    sh = X.shape
    P = rng.random((n, 2)) * (lx, ly)
    wrap = lambda d, l: (d + l / 2) % l - l / 2
    gx, gy = np.meshgrid((np.arange(96) + 0.5) / 96 * lx, (np.arange(96) + 0.5) / 96 * ly)
    for it in range(relax):          # even out the stone sizes, keep the irregular outlines
        best = np.full(gx.shape, 1e9)
        own = np.zeros(gx.shape, int)
        cx, cy = np.zeros(gx.shape), np.zeros(gx.shape)
        for i, (px, py) in enumerate(P):
            ax, ay = wrap(gx - px, lx), wrap(gy - py, ly)
            d = ax ** 2 + ay ** 2
            m = d < best
            best[m], own[m], cx[m], cy[m] = d[m], i, ax[m], ay[m]
        for i in range(n):
            m = own == i
            if m.any():
                P[i] = (P[i] + 0.8 * np.array((cx[m].mean(), cy[m].mean()))) % (lx, ly)
    for k in range(pairs):
        a, r = rng.uniform(0, 2 * np.pi), rng.uniform(0.09, 0.14)
        P = np.vstack([P, (P[k * n // max(pairs, 1)] + (r * np.cos(a), r * np.sin(a))) % (lx, ly)])
    if relay is not None:            # a variant for wall panels: stones near the side edges stay, the middle is laid afresh
        r2 = np.random.default_rng(relay)
        mid_ = (P[:, 0] > 0.32 * lx) & (P[:, 0] < 0.68 * lx)
        P[mid_] = np.stack([r2.uniform(0.36, 0.64, mid_.sum()) * lx, r2.random(mid_.sum()) * ly], 1)
    n = len(P)
    d1 = np.full(sh, 1e9)
    sid = np.zeros(sh, int)
    U, V = np.zeros(sh), np.zeros(sh)
    for i, (px, py) in enumerate(P):
        ax, ay = wrap(X - px, lx), wrap(Y - py, ly)
        d = ax ** 2 + ay ** 2
        m = d < d1
        d1[m], sid[m], U[m], V[m] = d[m], i, ax[m], ay[m]
    e = np.full(sh, 1e9)
    for j, (px, py) in enumerate(P):  # distance to the nearest joint = to the nearest bisector
        qx, qy = wrap(X - px, lx), wrap(Y - py, ly)
        L = np.hypot(U - qx, V - qy)
        e = np.where(sid == j, e, np.minimum(e, (qx ** 2 + qy ** 2 - d1) / (2 * np.maximum(L, 1e-6))))
    e = e + C.fbm(sh, size, 2.2, 3, 28, seed=seed + 1) * wobble
    return _faces(rng, e, U, V, X, Y, sid, n, size, seed, mortar, relief, bevel, slope, tooling)


def break_slabs(f, size, seed, share=0.2, depth=0.004):
    """One wandering crack right across some of the slabs. Returns (lowered height, crack mask)."""
    rng = np.random.default_rng(seed + 30)
    ns, sid = f['ns'], f['sid']
    sh = sid.shape
    th = rng.uniform(0, np.pi, ns)[sid]
    off = rng.uniform(-0.05, 0.05, ns)[sid]
    wander = C.fbm(sh, size, 2.2, 3, 40, seed=seed + 31) * 0.012
    d = f['U'] * np.cos(th) + f['V'] * np.sin(th) + off + wander
    line = np.exp(-(d / 0.0025) ** 2) * (rng.random(ns) < share)[sid] * f['prof']
    return f['H'] - line * depth, np.clip(f['crack'] + line, 0, 1)


def tint_blocks(f, size, seed, pal, mortar_col, dark_share=0.3, dust=0.05, strata=0.16, spread=(0.82, 1.22),
                dark=(0.5, 0.72)):
    """Colour before weathering: each block a mix of two neighbouring palette entries, some much
    darker, mottled and speckled; joints in the mortar colour."""
    sid, hi, prof = f['sid'], f['hi'], f['prof']
    sh = sid.shape
    rng = np.random.default_rng(seed + 10)
    ns = f['ns']
    t = rng.random(ns)[sid][..., None]
    k = rng.integers(0, len(pal) - 1, ns)[sid]
    pal = np.array(pal)
    base = pal[k] * (1 - t) + pal[k + 1] * t
    base = base * np.where(rng.random(ns) < dark_share, rng.uniform(*dark, ns), rng.uniform(*spread, ns))[sid][..., None]
    mott = C.fbm(sh, size, 2.0, 6, 200, seed=seed + 11)
    spk = C.fbm(sh, size, 0.8, 120, 500, seed=seed + 15)
    base = base * (0.86 + 0.12 * mott[..., None]) * (1 + 0.035 * spk[..., None]) * (1 + strata * f['strata'][..., None])
    dustm = np.clip(C.sstep(-0.3, 1.5, C.fbm(sh, size, 1.8, 5, 120, seed=seed + 16)) * dust, 0, 1)[..., None]
    base = base * (1 - dustm) + np.array((0.14, 0.135, 0.12)) * dustm
    mcol = np.array(mortar_col) * (0.8 + 0.25 * hi[..., None] * 0.5 + 0.12 * mott[..., None])
    return base * prof[..., None] + mcol * (1 - prof[..., None])


def weather(H, col, prof, size, seed, moss=0.0, soot=0.0, damp=0.0, grime=1.0, floor=False, crack=None,
            pits=None, salt=0.0, rough0=0.86, wet_rough=0.3, moss_col=(0.017, 0.034, 0.008), edge_light=0.12,
            runs=1.0, streaks=0.9, joint_moss=0.7):
    """Dirt and age on top of the block colours. Walls: dirt in the joints, stains, sooty runs, damp
    rising from the floor and running down in streaks, moss low down, soot under the ceiling, salt
    bloom above the damp. Floors: the same without any up/down direction; damp lies in the hollows."""
    lx, ly = size
    sh = H.shape
    X, Y = coords(size)
    hi = C.fbm(sh, size, 1.0, 80, 600, seed=seed + 5)
    mott = C.fbm(sh, size, 2.0, 6, 200, seed=seed + 11)
    spk = C.fbm(sh, size, 0.8, 120, 500, seed=seed + 15)
    cav = np.clip((C.blur(H, 0.02, size) - H) * 55, 0, 1)[..., None]
    col = col * (1 - cav) + col * np.array((0.4, 0.37, 0.33)) * cav
    edge = np.clip((H - C.blur(H, 0.004, size)) * 300, 0, 1)
    col = col * (1 + edge_light * edge)[..., None]
    stain = C.sstep(-0.5, 2.0, C.fbm(sh, size, 2.8, 2, 60, seed=seed + 17))[..., None]
    col *= 1 - 0.45 * stain * grime
    if crack is not None:
        col *= (1 - 0.6 * crack)[..., None]
    if pits is not None:
        col *= (1 - 0.35 * pits)[..., None]
    if floor:
        low = C.sstep(0.004, -0.004, H - C.blur(H, 0.09, size))          # hollows hold the water
        wet = np.clip((C.sstep(0.5, 1.5, C.fbm(sh, size, 2.6, 1.5, 14, seed=seed + 12)) * 0.8 + 0.5 * low) * damp, 0, 1)
        mf = C.fbm(sh, size, 2.3, 3, 60, seed=seed + 13) * 0.45 + (1 - prof) * 1.0 + cav[..., 0] * 0.3   # joints only
        mm = C.sstep(1.25, 1.5, mf + 0.1 * spk) * moss
        sootm = 0
    else:
        run = C.sstep(0.9, 2.0, C.fbm(sh, size, 2.0, 5, 30, stretch=(1, 14), seed=seed + 21))[..., None]
        col *= 1 - 0.3 * run * grime * runs
        streak = C.sstep(0.6, 1.8, C.fbm(sh, size, 2.0, 4, 22, stretch=(1, 10), seed=seed + 12))
        wet = np.clip((streak * streaks + C.sstep(0.55, 0.0, Y + 0.12 * mott)) * damp, 0, 1)
        mf = C.fbm(sh, size, 2.3, 3, 60, seed=seed + 13) * 0.55 + (1 - prof) * joint_moss + cav[..., 0] * 0.6
        mm = C.sstep(0.95, 1.2, mf + 1.25 * C.sstep(1.25, 0.0, Y) - 0.15 + 0.1 * spk) * moss
        sootm = C.sstep(ly * 0.55, ly, Y + 0.15 * mott) * soot
        if salt:   # efflorescence: pale crust where the rising damp dries out
            band = C.sstep(0.25, 0.6, Y + 0.1 * mott) * C.sstep(1.35, 0.8, Y + 0.1 * mott)
            sm = C.sstep(0.2, 1.9, C.fbm(sh, size, 2.2, 3, 50, seed=seed + 22) + 0.25 * spk) * band * salt * prof
            col = col * (1 - 0.6 * sm[..., None]) + np.array((0.09, 0.085, 0.075)) * 0.6 * sm[..., None]
    col *= (1 - 0.5 * wet)[..., None]
    mossc = np.array(moss_col) * (0.6 + 0.7 * C.sstep(-1, 1, spk)[..., None]) * (0.8 + 0.3 * mott[..., None])
    col = col * (1 - mm[..., None]) + mossc * mm[..., None]
    col = col * (1 - 0.7 * sootm)[..., None] if not floor else col
    rough = rough0 + 0.05 * hi - 0.08 * edge
    rough = rough * prof + 0.97 * (1 - prof)
    rough = rough - (rough0 - wet_rough) * wet + 0.1 * mm
    H = H + mm * 0.003 * (0.6 + 0.4 * spk)
    return H, col, np.clip(rough, 0.25, 1)


def build_floor(name, H, col, rough, size=(1.0, 1.0)):
    """Floor tile: relief up, 45 mm thick so the game's exact fit does not stretch the relief."""
    d = C.outdir(name)
    ob = C.heightfield(name, d, H, size, col, rough, lo=(24, 24), back=H.max() - 0.045, ao_dist=0.08)
    print('RELIEF', H.min(), H.max())
    for i in (-1, 0, 1):
        for j in (-1, 0, 1):
            if i or j:
                c = ob.copy()
                c.location = (i * size[0], j * size[1], 0)
                bpy.context.scene.collection.objects.link(c)
    C.preview(os.path.join(d, 'preview.png'), (0.5, 0.6, 0.0), (0.5, -1.3, 1.45),
              [((0.7, -0.9, 1.3), 220, C.TORCH), ((3.5, 2.5, 2.0), 20, (0.6, 0.65, 0.8))], backdrop='floor')
    for o in list(bpy.context.scene.objects):
        if o.data == ob.data and o != ob:
            bpy.data.objects.remove(o)
    C.export_obj(ob, os.path.join(d, f'{name}.obj'))
    C.report(ob, name)
    C.save_blend(name, d)


def build_wall(name, H, col, rough, size):
    d = C.outdir(name)
    back = H.max() - 0.075
    ob = C.heightfield(name, d, H, size, col, rough, lo=(20, 44), back=back)
    print('RELIEF', H.min(), H.max())
    ob.rotation_euler = (math.radians(90), 0, 0)
    C.apply_tf(ob)
    # preview: three panels in a row, torch-lit, seen down the corridor
    for i in (-1, 1):
        c = ob.copy()
        c.location.x = i * size[0]
        bpy.context.scene.collection.objects.link(c)
    C.preview(os.path.join(d, 'preview.png'), (0.5, 0.0, 1.1), (1.9, -1.9, 1.5),
              [((0.35, -0.6, 1.55), 260, C.TORCH), ((3.5, -2.5, 2.0), 25, (0.6, 0.65, 0.8))], backdrop='floor')
    for o in list(bpy.context.scene.objects):
        if o.data == ob.data and o != ob:
            bpy.data.objects.remove(o)
    ob.rotation_euler = (0, 0, math.radians(-90))
    C.apply_tf(ob)
    C.export_obj(ob, os.path.join(d, f'{name}.obj'))
    C.report(ob, name)
    C.save_blend(name, d)


def crypt_wall():
    size = (1.0, 2.12)
    pal = [(0.022, 0.024, 0.022), (0.036, 0.035, 0.03), (0.026, 0.03, 0.028), (0.042, 0.037, 0.029),
           (0.019, 0.021, 0.022), (0.032, 0.028, 0.023)]
    H, col, rough = stone_wall(size, 7, pal, (0.011, 0.0105, 0.0095), moss=0.95, soot=0.7, damp=0.85,
                               course=(0.13, 0.24), length=(0.2, 0.4), mortar=0.0035, relief=0.013,
                               bevel=(0.003, 0.008), wobble=0.003)
    build_wall('crypt-wall', H, col, rough, size)


def crypt_wall_variant(name, wseed, relay=None):
    """The dungeon wall again with the same stones in the same places (so every joint still meets
    its neighbour) but different stone tints, stains, damp and moss. Within 4 cm of the panel
    edge it is the original wall exactly, so variants and the original can be mixed freely."""
    size = (1.0, 2.12)
    pal = [(0.022, 0.024, 0.022), (0.036, 0.035, 0.03), (0.026, 0.03, 0.028), (0.042, 0.037, 0.029),
           (0.019, 0.021, 0.022), (0.032, 0.028, 0.023)]
    kw = dict(moss=0.95, soot=0.7, damp=0.85, course=(0.13, 0.24), length=(0.2, 0.4), mortar=0.0035, relief=0.013,
              bevel=(0.003, 0.008), wobble=0.003)
    H0, c0, r0 = stone_wall(size, 7, pal, (0.011, 0.0105, 0.0095), **kw)
    H1, c1, r1 = stone_wall(size, 7, pal, (0.011, 0.0105, 0.0095), wseed=wseed, relay=relay, **kw)
    X, Y = coords(size)
    w = C.sstep(0.04, 0.16, np.minimum(X, size[0] - X))
    build_wall(name, H0 * (1 - w) + H1 * w, c0 * (1 - w[..., None]) + c1 * w[..., None], r0 * (1 - w) + r1 * w, size)


def crypt_floor():
    """Dungeon floor: big rough four-sided flags laid in loose rows, out of square and uneven, with
    narrow earth-packed joints. Grey and dark so it separates from the warmer walls."""
    size = (1.0, 1.0)
    f = masonry(size, 23, course=(0.2, 0.34), length=(0.26, 0.52), mortar=0.0045, relief=0.011, bevel=(0.004, 0.01),
                wobble=0.004, slope=0.03, corner=(0.008, 0.03), tooling=0.0003, jumpers=1, wrap_y=True, chip=0.005,
                warp=0.022)
    pal = [(0.016, 0.017, 0.018), (0.025, 0.025, 0.024), (0.02, 0.022, 0.023), (0.029, 0.027, 0.024), (0.014, 0.015, 0.016)]
    col = tint_blocks(f, size, 23, pal, (0.006, 0.005, 0.004), dark_share=0.3, dust=0.02, strata=0.1,
                      spread=(0.78, 1.25), dark=(0.5, 0.72))
    H, crack = break_slabs(f, size, 23, share=0.2)
    H, col, rough = weather(H, col, f['prof'], size, 23, moss=0.6, damp=0.5, grime=0.9, floor=True,
                            crack=crack, pits=f['pits'], rough0=0.9, wet_rough=0.62, moss_col=(0.011, 0.018, 0.007),
                            edge_light=0.03)
    build_floor('crypt-floor', H, col, rough, size)


def castle_floor():
    """Castle cellar floor: dressed rectangular slabs in rows, worn, chipped at the corners, drier."""
    size = (1.0, 1.0)
    f = masonry(size, 41, course=(0.28, 0.38), length=(0.28, 0.58), mortar=0.003, relief=0.006, bevel=(0.004, 0.011),
                wobble=0.003, slope=0.018, corner=(0.006, 0.034), tooling=0.0003, jumpers=0, wrap_y=True, chip=0.012)
    pal = [(0.032, 0.03, 0.028), (0.045, 0.04, 0.034), (0.029, 0.029, 0.029), (0.05, 0.043, 0.035), (0.037, 0.033, 0.029)]
    col = tint_blocks(f, size, 41, pal, (0.011, 0.009, 0.007), dark_share=0.3, dust=0.04, strata=0.12,
                      spread=(0.72, 1.25), dark=(0.5, 0.72))
    H, crack = break_slabs(f, size, 41, share=0.2)
    H, col, rough = weather(H, col, f['prof'], size, 41, moss=0.2, damp=0.4, grime=1.0, floor=True,
                            crack=crack, pits=f['pits'], rough0=0.88, wet_rough=0.62, edge_light=0.04)
    build_floor('floor', H, col, rough, size)


def _castle(wseed=None):
    """Castle cellar wall: old hand-made brick in pale lime mortar on a two-course stone plinth.
    wseed: same bricks, other tints and weathering (a panel variant)."""
    ws = 51 if wseed is None else wseed
    size = (1.0, 2.12)
    lx, ly = size
    top = 0.43                                    # top of the plinth
    rng = np.random.default_rng(5)
    bb = [top]
    while bb[-1] < ly:
        bb.append(bb[-1] + rng.uniform(0.066, 0.074))
    bb[-1] = max(bb[-1], ly + 0.02)
    bb = [top - 0.07 * k for k in range(6, 0, -1)] + bb
    brick_len = lambda r: (0.112 if r.random() < 0.2 else 0.236) * r.uniform(0.96, 1.04)
    rl = dict(relay=None if wseed is None else 1, relay_zone=0.08)
    fb = masonry(size, 51, course=None, length=brick_len, **rl, mortar=0.0055, relief=0.005, bevel=(0.001, 0.003),
                 wobble=0.0016, slope=0.02, corner=(0.002, 0.005), tooling=0.0, jumpers=0, bounds=bb, edge_joint=False,
                 chip=0.005)
    fs = masonry(size, 52, course=None, length=(0.3, 0.52), mortar=0.004, relief=0.012, bevel=(0.004, 0.01),
                 wobble=0.003, jumpers=0, bounds=[-0.02, 0.2, top, 0.7, ly + 0.02], **rl)
    bricks = [(0.024, 0.014, 0.011), (0.037, 0.02, 0.014), (0.03, 0.018, 0.015), (0.043, 0.026, 0.018),
              (0.013, 0.01, 0.011), (0.03, 0.019, 0.021), (0.04, 0.03, 0.022)]
    cb = tint_blocks(fb, size, ws, bricks, (0.07, 0.062, 0.048), dark_share=0.3, dust=0.03, strata=0.0,
                     spread=(0.75, 1.2), dark=(0.35, 0.6))
    stones = [(0.03, 0.03, 0.028), (0.042, 0.039, 0.034), (0.035, 0.035, 0.034), (0.046, 0.041, 0.034)]
    cs = tint_blocks(fs, size, ws + 1, stones, (0.03, 0.027, 0.023), dark_share=0.2, dust=0.03)
    # spalled bricks: the fired face has flaked off a few of them, leaving a rough, paler hollow
    brng = np.random.default_rng(53)
    spall = (brng.random(fb['ns']) < 0.09)[fb['sid']] * C.sstep(-0.6, 0.4, C.fbm(fb['H'].shape, size, 2.0, 5, 60, seed=54)) * fb['prof']
    Hb = fb['H'] - spall * (0.004 + 0.0015 * C.fbm(fb['H'].shape, size, 1.2, 30, 300, seed=55))
    cb = cb * (1 - 0.5 * spall[..., None]) + np.array((0.05, 0.03, 0.02)) * 0.5 * spall[..., None]
    # sandy, slightly open texture of hand-made brick
    Hb = Hb + C.fbm(fb['H'].shape, size, 1.0, 60, 500, seed=56) * 0.00025 * fb['prof']
    m = C.sstep(top - 0.003, top + 0.003, fb['Y'])             # 0 plinth, 1 brick
    # the plinth stands well proud of the brick and ends in a weathered slope, so it casts a line
    ledge = 0.024 * C.sstep(top + 0.002, top - 0.03, fb['Y'])
    H = Hb * m + (fs['H'] + ledge) * (1 - m)
    col = cb * m[..., None] + cs * (1 - m[..., None])
    prof = fb['prof'] * m + fs['prof'] * (1 - m)
    crack = fb['crack'] * m + fs['crack'] * (1 - m)
    pits = fb['pits'] * m + fs['pits'] * (1 - m)
    H, col, rough = weather(H, col, prof, size, ws, moss=0.4, soot=0.85, damp=0.7, grime=1.0, crack=crack,
                            pits=pits, salt=0.2, rough0=0.95, wet_rough=0.8, edge_light=0.03, runs=0.2, streaks=0.15,
                            joint_moss=0.45)
    return H, col, rough, size


def panel(name, make, wseed=None, blend=(0.04, 0.16)):
    """Build a wall panel from make(wseed) -> (H, col, rough, size). With wseed it is a variant:
    the same stones with other weathering, equal to the original within 4 cm of its side edges so
    the two can stand side by side."""
    H, col, rough, size = make()
    if wseed is not None:
        H1, c1, r1, _ = make(wseed)
        X, Y = coords(size)
        w = C.sstep(blend[0], blend[1], np.minimum(X, size[0] - X))
        H, col, rough = H * (1 - w) + H1 * w, col * (1 - w[..., None]) + c1 * w[..., None], rough * (1 - w) + r1 * w
    build_wall(name, H, col, rough, size)


BUILD = {'crypt-wall-b': lambda: crypt_wall_variant('crypt-wall-b', 107, 1), 'crypt-wall-c': lambda: crypt_wall_variant('crypt-wall-c', 207, 2),
         'crypt-wall': crypt_wall, 'crypt-floor': crypt_floor, 'floor': castle_floor, 'wall': lambda: panel('wall', _castle),
         'wall-b': lambda: panel('wall-b', _castle, 151, (0.02, 0.07)), 'wall-c': lambda: panel('wall-c', _castle, 251, (0.02, 0.07))}


if __name__ == '__main__':
    for nm in C.arg():
        C.reset()
        BUILD[nm]()
