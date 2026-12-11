"""Monsters: hunter and lurker. Each is modelled like clay: overlapping balls and tubes are fused by
voxel remeshing and smoothed into one skin, bony detail is added and fused again, then anatomy
(ribs, hollows, sockets) is pushed into the surface. Body, arms and legs stay separate skins that
overlap at shoulder and hip, so the game can swing the limbs about those joints.
Usage: blender -b --python monsters.py -- hunter|lurker"""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import bpy
from mathutils import Vector, Euler, Matrix
import ctlib as C
from props_d import co_get, co_set, spline

Z = np.array((0.0, 0.0, 1.0))


def V(p):
    return np.array(p, float)


def unit(v):
    v = np.array(v, float)
    return v / np.linalg.norm(v)


class Frame:
    """A posed local frame (the head): forward is -y, up is z; pitch tips the nose down."""

    def __init__(self, origin, pitch=0.0, yaw=0.0, roll=0.0):
        self.rot = Euler((math.radians(pitch), math.radians(roll), math.radians(yaw)), 'XYZ')
        self.M = np.array(self.rot.to_matrix())
        self.o = V(origin)

    def __call__(self, p):
        return self.o + self.M @ V(p)

    def d(self, v):
        return self.M @ V(v)


# ------------------------------------------------------------------ clay
def ball(c, r, scale=(1, 1, 1), rot=None, segs=24):
    ob = C.uvsphere('ball', r, tuple(c), scale, segs=segs, rings=max(6, segs // 2))
    if rot is not None:
        ob.rotation_euler = rot
    C.apply_tf(ob)
    return ob


def axes_rot(a, b, c):
    """Euler rotation that takes x, y, z to the three unit vectors."""
    return Matrix(np.stack([a, b, c], 1).tolist()).to_euler()


def tube(pts, radii, sides=16, flat=1.0, step=0.012, ends=True):
    """Sausage through the points; radii per point. flat scales the section sideways (see C.sweep)."""
    pts = np.array(pts, float)
    radii = [radii] * len(pts) if np.isscalar(radii) else list(radii)
    seg = np.linalg.norm(np.diff(pts, axis=0), axis=1)
    d = np.concatenate([[0], np.cumsum(seg)]) / seg.sum()
    n = max(4, int(seg.sum() / step) + 2)
    P = spline(pts, n) if len(pts) > 2 else np.linspace(pts[0], pts[-1], n)
    obs = [C.sweep('tube', [tuple(p) for p in P], lambda u: float(np.interp(u, d, radii)), sides, flat=flat)]
    if ends:
        for p, r in ((pts[0], radii[0]), (pts[-1], radii[-1])):
            if r > 0.003:
                obs.append(ball(p, r * min(flat, 1.0), segs=sides))
    return obs


def spike(base, tip, r, bend=(0, 0, 0), lo_seg=1):
    """Claw, tooth or spine: (high-poly, game mesh). Face attribute pid runs 0 at the root to 1 at the tip."""
    b, t, r = V(base), V(tip), float(r)
    ctl = np.array([b, (b + t) / 2 + V(bend), t])
    hi = C.sweep('hi-spike', [tuple(p) for p in spline(ctl, 9)], lambda u: r * (1 - u) ** 0.75 + 0.0004, 10)
    C.tag(hi, per_face=np.concatenate([np.repeat(np.linspace(0, 1, 8), 10), [0, 1]]))
    lo = C.sweep('lo-spike', [tuple(p) for p in spline(ctl, lo_seg + 1)], lambda u: r * 1.1 * (1 - u) ** 0.75 + 0.0004, 4, caps=False)
    return hi, lo


def flat_list(obs):
    out = []
    for o in obs:
        out += flat_list(o) if isinstance(o, (list, tuple)) else [o]
    return out


def fuse(obs, name, voxel, smooth=0, factor=0.5):
    obs = flat_list(obs)
    ob = C.join(obs, name) if len(obs) > 1 else obs[0]
    ob.name = name
    C.mod(ob, 'REMESH', mode='VOXEL', voxel_size=voxel, adaptivity=0.0)
    if smooth:
        C.mod(ob, 'SMOOTH', factor=factor, iterations=smooth)
    return ob


def push(ob, fn):
    """Move every vertex along its normal by fn(positions, normals)."""
    p, n = co_get(ob), co_get(ob, 'normal')
    co_set(ob, p + n * fn(p, n)[:, None])


def dent(ob, c, rad, depth):
    c = V(c)
    push(ob, lambda p, n: -depth * np.exp(-2.5 * (np.linalg.norm(p - c, axis=1) / rad) ** 2))


class Surf:
    """Where the skin is: front or back surface (y) of a mesh at a given x and height."""

    def __init__(self, ob):
        self.p = co_get(ob)

    def y(self, x, z, front=False, tol=0.007):
        while True:
            m = (np.abs(self.p[:, 0] - x) < tol) & (np.abs(self.p[:, 2] - z) < tol)
            if m.any():
                return float(self.p[m, 1].min() if front else self.p[m, 1].max())
            tol *= 1.6

    def front(self, x, z):
        return self.y(x, z, True)

    def back(self, x, z):
        return self.y(x, z, False)


def cords(ob, specs, n=11):
    """Sinews lying on the skin of a limb. specs: [(start, end, side direction, reach, radius)]:
    for points along start-end the skin is found looking out along the direction (no further than
    reach) and a thin cord is laid there, mostly sunk in."""
    P = co_get(ob)
    out = []
    for a, b, d, reach, rad in specs:
        a, b = V(a), V(b)
        ax = unit(b - a)
        d = unit(V(d) - ax * (V(d) @ ax))
        pts = []
        for t in np.linspace(0.06, 0.94, n):
            c = a + (b - a) * t
            w = P - c
            al = w @ ax
            m = np.abs(al) < 0.008
            w = w[m] - np.outer(al[m], ax)
            ln = np.linalg.norm(w, axis=1) + 1e-9
            k = ((w @ d) / ln > 0.9) & (ln < reach)
            if k.any():
                pts.append(c + d * (ln[k].max() - rad * 0.3))
        if len(pts) > 3:
            out.append(tube(pts, [rad * 0.7] + [rad] * (len(pts) - 2) + [rad * 0.7], sides=10, step=0.008, ends=False))
    return out


def lowpoly(hi, name, tris):
    lo = hi.copy()
    lo.data = hi.data.copy()
    lo.name = name
    bpy.context.scene.collection.objects.link(lo)
    lo.data.materials.clear()
    C.mod(lo, 'DECIMATE', decimate_type='COLLAPSE', ratio=tris / C.tris(lo), use_collapse_triangulate=True)
    return lo


def fit_box(objs, ref, size):
    """Scale everything so that ref exactly fills the game's box (x, y, z here), feet on the floor.
    Returns the same mapping for single points (pivots, material landmarks)."""
    p = np.concatenate([co_get(o) for o in ref])
    lo, hi = p.min(0), p.max(0)
    s = V(size) / (hi - lo)
    t = -(lo + hi) / 2 * s
    t[2] = -lo[2] * s[2]
    for o in objs:
        co_set(o, co_get(o) * s + t)
    return lambda q: V(q) * s + t


# ------------------------------------------------------------------ limbs
def hand(W, hd, pn, side, scale=1.0, curl=1.0, seed=0, fingers=4, claw=0.05, reach=1.0, thick=1.0):
    """Clay and claws for a hand at wrist W. hd: wrist to knuckles, pn: the way the palm faces."""
    rng = np.random.default_rng(seed)
    hd = unit(hd)
    pn = unit(pn - hd * (pn @ hd))
    sa = side * np.cross(hd, pn)                      # toward the little finger
    clay, claws = [], []
    clay.append(ball(W + hd * 0.042 * scale, 1, (0.031 * scale, 0.046 * scale, 0.013 * scale), axes_rot(sa, hd, pn)))

    def digit(b, d, lens, curls, r0, cl):
        pts = [b]
        for l, c in zip(lens, curls):
            d = unit(d + pn * c * curl * rng.uniform(0.8, 1.2))
            pts.append(pts[-1] + d * l)
        path, rad = [pts[0]], [r0 * 1.05]
        for i in range(1, len(pts)):                                          # each bone waisted between its joints
            t = 1 - 0.16 * i
            path += [pts[i - 1] * 0.5 + pts[i] * 0.5, pts[i] - pn * r0 * 0.12]
            rad += [r0 * 0.72 * t, r0 * (1.02 if i < len(pts) - 1 else 0.62) * t]
        clay.append(tube(path, rad, sides=12, step=0.005))
        dc = unit(d + pn * 0.6)
        cl = cl * rng.choice((0.45, 0.8, 1.0, 1.0, 1.2))                    # no two alike, some broken short
        claws.append(spike(pts[-1] - d * 0.008, pts[-1] + dc * cl, r0 * 0.66, bend=-pn * cl * 0.14, lo_seg=2))
    for i in range(fingers):
        k = i - (fingers - 1) / 2
        clay.append(tube([W - pn * 0.01 * scale, W + hd * 0.078 * scale + sa * k * 0.021 * scale - pn * 0.012 * scale], [0.0085 * scale, 0.0075 * scale],
                         sides=10, ends=False))                                             # bones of the hand
        ln = scale * (1 - 0.07 * abs(k) - 0.06 * (k > 0)) * rng.uniform(0.95, 1.05)
        digit(W + hd * 0.078 * scale + sa * k * 0.021 * scale, unit(hd + sa * k * 0.27 - pn * 0.14),
              (0.06 * ln * reach, 0.047 * ln * reach, 0.036 * ln * reach), (0.05, 0.5, 0.75), 0.0108 * scale * thick, claw * ln)
    digit(W + hd * 0.03 * scale - sa * 0.034 * scale, unit(-sa * 0.8 + hd * 0.5 + pn * 0.25),
          (0.05 * scale * reach, 0.038 * scale * reach), (0.1, 0.5), 0.0115 * scale * thick, claw * 0.85 * scale)
    return clay, claws


def foot(F, fd, side, scale=1.0, toes=3, seed=0, claw=0.048):
    """Clay and claws for a foot whose pad sits at F on the floor, toes along fd."""
    rng = np.random.default_rng(seed)
    fd = unit((fd[0], fd[1], 0))
    sa = side * np.cross(fd, Z)
    clay, claws = [ball(F, 1, (0.04 * scale, 0.055 * scale, 0.03 * scale), axes_rot(sa, fd, Z))], []
    for i in range(toes):
        k = i - (toes - 1) / 2
        d = unit(fd + sa * k * 0.45)
        ln = scale * (1 - 0.12 * abs(k)) * rng.uniform(0.95, 1.05)
        b = F + d * 0.035 * scale - Z * 0.006 * scale
        p1 = b + d * 0.055 * ln + Z * 0.012 * scale
        p2 = p1 + d * 0.042 * ln - Z * 0.016 * scale
        r0 = 0.0165 * scale
        clay.append(tube([b, b * 0.5 + p1 * 0.5, p1 + Z * r0 * 0.15, p1 * 0.5 + p2 * 0.5, p2], [r0, r0 * 0.78, r0 * 1.0, r0 * 0.7, r0 * 0.68], sides=12, step=0.006))
        claws.append(spike(p2 - d * 0.008, p2 + d * claw * ln - Z * (p2[2] - 0.004), r0 * 0.6, bend=Z * 0.012, lo_seg=2))
    return clay, claws


def arm(side, S, E, W, hd, pn, r, seed, hand_scale=1.0, curl=1.0, claw=0.05, fingers=4, reach=1.0, thick=1.0):
    """Clay for one arm from shoulder S through elbow E to wrist W. r: radii at shoulder, biceps,
    elbow, forearm, wrist. Returns the layers: core (masses), mid (bone under skin), fine (hand,
    cords) and the claws."""
    S, E, W = V(S), V(E), V(W)
    back = unit(np.cross(E - S, W - E) * side + 1e-6)
    out = unit(np.cross(W - E, back))
    core = [ball(S + unit(E - S) * r[0] * 0.6, 1, (r[0] * 0.8, r[0] * 0.85, r[0] * 1.7), axes_rot(out, np.cross(unit(E - S), out), unit(E - S))),   # shoulder muscle
            tube([S, E], [r[1] * 0.6, r[2] * 0.8]), tube([E, W], [r[2] * 0.8, r[4]])]           # bone
    sv = np.cross(unit(W - E), out)
    for k in (-1, 1):                                                                           # a muscle each side of the bone
        core.append(tube([S + out * k * r[0] * 0.2, S * 0.58 + E * 0.42 + out * k * r[1] * 0.5, E + out * k * r[2] * 0.2],
                         [r[0] * 0.75, r[1] * (0.82 if k < 0 else 0.7), r[2] * 0.7]))
        core.append(tube([E + sv * k * r[2] * 0.3, E * 0.72 + W * 0.28 + sv * k * r[3] * 0.48 + out * 0.008, W + sv * k * r[4] * 0.3],
                         [r[2] * 0.72, r[3] * 0.72, r[4] * 0.75]))
    el = unit(E - (S + W) / 2)
    u_, sv_ = unit(W - E), np.cross(unit(W - E), out)
    mid = [tube([E + el * r[2] * 0.2 - u_ * r[2] * 0.5, E + el * r[2] * 1.0 - u_ * r[2] * 0.1, E + el * r[2] * 0.5 + u_ * r[2] * 1.4], [r[2] * 0.45, r[2] * 0.4, r[2] * 0.2])]   # point of the elbow
    for k in (-1, 1):                                                                           # knuckles of the joint either side
        mid.append(tube([E + sv_ * k * r[2] * 0.7 - u_ * r[2] * 0.6, E + sv_ * k * r[2] * 0.85 + u_ * r[2] * 0.3], [r[2] * 0.3, r[2] * 0.42 if k > 0 else r[2] * 0.3], ends=True))
    clay, claws = hand(W, hd, pn, side, hand_scale, curl, seed, fingers=fingers, claw=claw, reach=reach, thick=thick)
    fine = [clay, tube([W + sv_ * r[4] * 0.75 - u_ * r[4] * 1.2, W + sv_ * r[4] * 0.95 - u_ * r[4] * 0.1], [r[4] * 0.3, r[4] * 0.5]),
            tube([W - sv_ * r[4] * 0.7 - u_ * r[4] * 0.9, W - sv_ * r[4] * 0.8], [r[4] * 0.3, r[4] * 0.38])]     # wrist bones
    for k in (-1, 1):                                                                           # cords along the forearm
        sv = np.cross(unit(W - E), out) * k
        fine.append(tube([E * 0.78 + W * 0.22 + out * r[3] * 0.8 + sv * r[3] * 0.35, E * 0.4 + W * 0.6 + out * r[3] * 0.6 + sv * r[3] * 0.3,
                          W + out * r[4] * 0.7 + sv * r[4] * 0.4], 0.006, sides=10, ends=False))
    lines = [(S, E, out, r[0] * 1.7, 0.006), (S, E, -out, r[0] * 1.7, 0.0065), (S, E, np.cross(unit(E - S), out), r[0] * 1.7, 0.0055),
             (S, E, -np.cross(unit(E - S), out), r[0] * 1.7, 0.0055)]
    axis = [(S, r[0]), (E, r[2]), (W, r[4]), (W + unit(hd) * 0.3 * hand_scale, 0.05 * hand_scale)]
    return dict(core=core, mid=mid, fine=fine, claws=claws, cords=lines, axis=axis)


def leg(side, H, K, A, F, fd, r, seed, foot_scale=1.0, toes=3, claw=0.048):
    """Clay for one leg: hip H, knee K, hock A, pad F. r: radii at hip, thigh, knee, calf, hock, pastern."""
    H, K, A, F = V(H), V(K), V(A), V(F)
    fwd = unit((fd[0], fd[1], 0))
    top = F + Z * 0.035 * foot_scale
    lat = np.cross(unit(K - H), fwd)
    core = [ball(H + unit(K - H) * r[0] * 0.5, 1, (r[0] * 0.8, r[0] * 0.85, r[0] * 1.6), axes_rot(lat, np.cross(unit(K - H), lat), unit(K - H))),
            tube([H, K], [r[1] * 0.75, r[2] * 0.85]), tube([K, A], [r[2] * 0.85, r[4]]), tube([A, top], [r[4], r[5]]),
            tube([H + fwd * r[0] * 0.3, H * 0.58 + K * 0.42 + fwd * r[1] * 0.62, K + fwd * r[2] * 0.3], [r[0] * 0.7, r[1] * 0.72, r[2] * 0.7]),     # front of the thigh
            tube([K - fwd * r[2] * 0.3, K * 0.72 + A * 0.28 - fwd * r[3] * 0.75, A - fwd * r[4] * 0.6], [r[2] * 0.7, r[3] * 0.8, r[4] * 0.6])]     # calf
    for k in (-1, 1):                                                                           # hamstrings
        core.append(tube([H - fwd * r[0] * 0.3 + lat * k * r[0] * 0.2, H * 0.55 + K * 0.45 - fwd * r[1] * 0.55 + lat * k * r[1] * 0.28,
                          K - fwd * r[2] * 0.3 + lat * k * r[2] * 0.4], [r[0] * 0.6, r[1] * 0.62, r[2] * 0.45]))
    dn = unit(A - K)
    mid = [ball(K + fwd * r[2] * 0.7, 1, (r[2] * 0.45, r[2] * 0.32, r[2] * 0.6), axes_rot(lat, fwd, np.cross(lat, fwd)), segs=16),   # knee cap
           tube([K + fwd * r[2] * 0.5 + dn * r[2] * 0.6, K * 0.45 + A * 0.55 + fwd * (r[3] * 0.55)], [r[2] * 0.38, r[2] * 0.2], ends=False),      # shin ridge
           tube([A - fwd * r[4] * 0.3 - dn * r[4] * 1.5, A - fwd * r[4] * 1.3 + Z * r[4] * 0.6], [r[4] * 0.5, r[4] * 0.6])]         # heel bone
    for k in (-1, 1):
        mid.append(tube([K + lat * k * r[2] * 0.75 - dn * r[2] * 0.7, K + lat * k * r[2] * 0.9 + dn * r[2] * 0.5], [r[2] * 0.3, r[2] * 0.42 if k > 0 else r[2] * 0.34]))
    clay, claws = foot(F, fd, side, foot_scale, toes, seed, claw)
    fine = [clay, tube([K * 0.5 + A * 0.5 - fwd * (r[3] * 0.85 + 0.004), A - fwd * r[4] * 0.95 + Z * 0.012], [0.0085, 0.007], sides=10, ends=False)]
    lines = [(H, K, fwd + lat * k, r[0] * 1.7, 0.007) for k in (-0.9, 0.0, 0.9)] + [(H, K, -fwd + lat * k, r[0] * 1.7, 0.0065) for k in (-0.6, 0.6)]
    lines += [(K, A, fwd, r[3] * 2.0, 0.008), (K, A, lat, r[3] * 2.0, 0.006), (K, A, -lat, r[3] * 2.0, 0.006)]
    axis = [(H, r[0]), (K, r[2]), (A, r[4]), (F, 0.04 * foot_scale), (F + fwd * 0.12 * foot_scale, 0.03 * foot_scale)]
    return dict(core=core, mid=mid, fine=fine, claws=claws, cords=lines, axis=axis)


def joint_normal(ax, j):
    """Direction along the limb at joint j of its axis: the cut there is square to it."""
    return unit(V(ax[j + 1][0]) - V(ax[j - 1][0]))


def seg_of(pts, ax):
    """Which bone of a limb each point belongs to: 0 upper arm or thigh, 1 forearm or shin, 2 hand
    or foot. Nearest bone wins; within 10 cm of a joint the cut plane decides."""
    pts = np.atleast_2d(np.asarray(pts, float))
    P, Rr = [V(p) for p, r in ax], [r for p, r in ax]
    d = []
    for k in range(len(P) - 1):
        dd = P[k + 1] - P[k]
        t = np.clip((pts - P[k]) @ dd / (dd @ dd), 0, 1)
        d.append(np.linalg.norm(pts - (P[k] + np.outer(t, dd)), axis=1) - (Rr[k] + (Rr[k + 1] - Rr[k]) * t))
    sg = np.minimum(np.argmin(np.array(d), axis=0), 2)
    for j in (1, 2):
        w = pts - P[j]
        near, side = np.linalg.norm(w, axis=1) < 0.1, w @ joint_normal(ax, j) > 0
        sg[near & side & (sg == j - 1)] = j
        sg[near & ~side & (sg == j)] = j - 1
    return sg


def split_parts(lo, cuts, axes):
    """Mark the limbs of a one-piece game mesh as moving parts. cuts: [(joint, outward normal of
    the cut, point inside the limb, unused)] per limb; axes: [body, limb, ...], each a list of
    (point, radius) down its middle. The mesh is cut cleanly along each plane, then every face
    goes to the axis whose surface it is nearest; close to a joint the cut plane decides."""
    import bmesh
    bm = bmesh.new()
    bm.from_mesh(lo.data)
    for S, a, seed, test in cuts:
        S_, a_ = Vector(S), Vector(a)
        fs = [f for f in bm.faces if (f.calc_center_median() - S_).length < 0.34]
        geom = list({v for f in fs for v in f.verts}) + list({e for f in fs for e in f.edges}) + fs
        bmesh.ops.bisect_plane(bm, geom=geom, dist=1e-6, plane_co=S_, plane_no=a_, clear_inner=False, clear_outer=False)
    for ax in axes[1:]:                                   # and a clean cut at each joint inside a limb: elbow and wrist, knee and ankle
        for j in (1, 2):
            P_, n_ = Vector(V(ax[j][0])), Vector(joint_normal(ax, j))
            fs = [f for f in bm.faces if (f.calc_center_median() - P_).length < 0.16]
            geom = list({v for f in fs for v in f.verts}) + list({e for f in fs for e in f.edges}) + fs
            bmesh.ops.bisect_plane(bm, geom=geom, dist=1e-6, plane_co=P_, plane_no=n_, clear_inner=False, clear_outer=False)
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.faces.ensure_lookup_table()
    lay = bm.faces.layers.int.get('part') or bm.faces.layers.int.new('part')
    cen = np.array([f.calc_center_median() for f in bm.faces])
    score = []
    for ax in axes:
        best = np.full(len(cen), 1e9)
        for (p0, r0), (p1, r1) in zip(ax[:-1], ax[1:]):
            p0, p1 = V(p0), V(p1)
            d = p1 - p0
            t = np.clip((cen - p0) @ d / (d @ d), 0, 1)
            best = np.minimum(best, np.linalg.norm(cen - (p0 + np.outer(t, d)), axis=1) - (r0 + (r1 - r0) * t))
        score.append(best)
    part = np.argmin(np.array(score), axis=0)
    for i, (S, a, seed, test) in enumerate(cuts, 1):
        w = cen - V(S)
        near = np.linalg.norm(w, axis=1) < 0.6 * np.linalg.norm(V(seed) - V(S)) + 0.02
        side = w @ V(a) > 0
        part[near & side & (part == 0) & (score[i] < 0.05)] = i
        part[near & ~side & (part == i)] = 0
    seg = np.zeros(len(cen), int)                        # which bone of its limb each face rides on
    for i, ax in enumerate(axes[1:], 1):
        m = part == i
        if m.any():
            seg[m] = seg_of(cen[m], ax)
    sl = bm.faces.layers.int.get('seg') or bm.faces.layers.int.new('seg')
    for f, v, g in zip(bm.faces, part.tolist(), seg.tolist()):
        f[lay] = v
        f[sl] = g
    print('REPORT parts (body, then limbs):', np.bincount(part, minlength=len(axes)).tolist())
    bm.to_mesh(lo.data)
    bm.free()


# ------------------------------------------------------------------ materials
def spheres(nb, pts):
    """Mask that is 1 inside any of the spheres [(centre, radius)], soft at the edge."""
    inside = None
    for q, rad in pts:
        dn = nb.n('ShaderNodeVectorMath', _operation='DISTANCE')
        nb.set(dn.inputs[0], nb.n('ShaderNodeTexCoord').outputs['Object'])
        nb.set(dn.inputs[1], tuple(float(v) for v in q))
        m = nb.mr(dn.outputs['Value'], rad * 0.7, rad, 1, 0)
        inside = m if inside is None else nb.math('MAXIMUM', inside, m)
    return inside


def skin_mat(name, pal, seed=0.0, bone=(0.026, 0.021, 0.015), flesh=(0.0055, 0.0011, 0.0009), mouth=(), pits=(), wet=0.5, torn=0.5,
             fibre=1.0, belly=None, drool=(), scars=1.0, boils=1.0, veins=0.5, mottle=None, livid=(),
             gore=((0.0012, 0.0004, 0.0004), (0.009, 0.0016, 0.0016)), slaver=(0.0005, 0.00025, 0.0002)):
    """Hide of something long dead that still walks: near black and wet, stretched thin and pale
    over every bone (vertex attribute 'bone', see mark_bone), split open here and there to raw
    flesh, stringy with sinew. mouth: spheres [(point, radius)] of raw gullet; pits: spheres that
    are simply black (eye sockets, nose)."""
    nb = C.NB(name)
    co = nb.co(1, loc=(seed * 3.1, seed * 1.7, seed * 2.3))
    big, mid, fine = nb.noise(co, 3.5, 4, 0.55), nb.noise(co, 14, 5, 0.6), nb.noise(co, 80, 4, 0.65)
    col = nb.ramp(nb.math('ADD', nb.math('MULTIPLY', big, 0.55), nb.math('MULTIPLY', mid, 0.45)),
                  [(0.32, pal[0]), (0.5, pal[1]), (0.7, pal[2])])
    if belly is not None:                                                                        # pallid underside
        ny = nb.n('ShaderNodeSeparateXYZ', Vector=nb.n('ShaderNodeNewGeometry').outputs['Normal']).outputs['Y']
        col = nb.mix(nb.math('MULTIPLY', nb.mr(ny, -0.1, -0.8, 0, 1), nb.mr(big, 0.3, 0.6, 0.35, 0.8)), col, belly)
    bn = nb.attr('bone')
    col = nb.mix(nb.math('MULTIPLY', bn, nb.mr(mid, 0.25, 0.7, 0.3, 0.75)), col, bone)           # thin over the bone
    col = nb.mix(nb.math('MULTIPLY', bn, nb.mr(nb.noise(co, 9, 4, 0.6), 0.45, 0.65, 0, 0.8)), col, nb.scale(pal[0], 0.8))      # and stained
    warp = nb.vadd(co, nb.scale(nb.noise(co, 6, 3, 0.5, col=True), 0.12))
    vein = nb.math('MULTIPLY', nb.mr(nb.voronoi(warp, 11, 'DISTANCE_TO_EDGE'), 0.0, 0.03, 1, 0), nb.mr(nb.noise(co, 2.2, 2, 0.5), 0.45, 0.62, 0, 1))
    col = nb.mix(nb.math('MULTIPLY', vein, veins), col, (0.001, 0.001, 0.003))
    cw = nb.vadd(co, nb.scale(nb.noise(co, 25, 3, 0.5, col=True), 0.02))
    crack = nb.mr(nb.voronoi(cw, 95, 'DISTANCE_TO_EDGE'), 0.0, 0.09, 1, 0)                      # fine plates
    fold = nb.mr(nb.voronoi(nb.vadd(co, nb.scale(nb.noise(co, 9, 3, 0.5, col=True), 0.09)), 30, 'DISTANCE_TO_EDGE'), 0.0, 0.035, 1, 0)
    col = nb.mix(nb.math('MULTIPLY', nb.math('MAXIMUM', nb.math('MULTIPLY', crack, 0.2), fold), 0.5), col, nb.scale(pal[0], 0.4))
    blot = nb.mr(nb.noise(nb.co(1, loc=(2, seed + 4, 1)), 2.6, 3, 0.5), 0.45, 0.62, 0, 0.75)                 # dark mottling, as bruises go
    col = nb.mix(blot, col, mottle if mottle is not None else nb.scale(pal[0], 0.6))
    fib = nb.noise(nb.vadd(nb.co((75, 75, 6), loc=(seed, 0, 0)), nb.scale(nb.noise(co, 8, 3, 0.5, col=True), 5.0)), 1.0, 4, 0.65)       # sinew runs down the body
    crinkle = nb.noise(nb.vadd(co, nb.scale(nb.noise(co, 30, 2, 0.5, col=True), 0.03)), 55, 6, 0.7)
    pore = nb.mr(nb.voronoi(co, 420, 'F1'), 0.0, 0.5, 1, 0)
    tw = nb.vadd(nb.co(1, loc=(seed + 3, 1, 5)), nb.scale(nb.noise(co, 28, 4, 0.6, col=True), 0.05))
    rip = nb.math('MULTIPLY', nb.mr(nb.noise(tw, 6.0, 3, 0.5), 0.63 - 0.05 * torn, 0.655 - 0.05 * torn, 0, 1), 1.0 if torn else 0.0)   # skin gone
    lip = nb.math('MULTIPLY', nb.mr(nb.noise(tw, 6.0, 3, 0.5), 0.6 - 0.05 * torn, 0.63 - 0.05 * torn, 0, 1), 1.0 if torn else 0.0)     # its curled edge
    raw = nb.mix(nb.mr(fib, 0.3, 0.7, 0, 1), nb.scale(flesh, 0.25), flesh)
    col = nb.mix(lip, col, nb.scale(bone, 0.7))
    col = nb.mix(rip, col, raw)
    col = nb.mix(nb.mr(fine, 0.6, 0.8, 0, 0.25), col, pal[2])                                   # scurf
    sw = nb.vadd(nb.co(1, rot=(0.5, 0.3, 0.9), loc=(seed, 3, 1)), nb.scale(nb.noise(co, 3, 3, 0.5, col=True), 0.22))
    wv, where = nb.wave(sw, 7.0, 0.0, 'X'), nb.mr(nb.noise(nb.co(1, loc=(4, 2, seed)), 4.0, 3, 0.5), 0.5, 0.6, 0, scars)
    cut = nb.math('MULTIPLY', nb.mr(wv, 0.984, 0.996, 0, 1), where)                              # old slashes, healed badly
    weal = nb.math('MULTIPLY', nb.math('MULTIPLY', nb.mr(wv, 0.9, 0.975, 0, 1), nb.mr(wv, 0.998, 0.984, 0, 1)), where)
    col = nb.mix(nb.math('MULTIPLY', weal, 0.6), col, nb.scale(bone, 0.75))
    col = nb.mix(cut, col, nb.scale(flesh, 0.5))
    boil = nb.math('MULTIPLY', nb.math('POWER', nb.mr(nb.voronoi(co, 42, 'F1'), 0.0, 0.3, 1, 0), 2.0),
                   nb.mr(nb.noise(nb.co(1, loc=(1, seed, 6)), 3.2, 3, 0.5), 0.56, 0.66, 0, boils))    # clusters of boils
    col = nb.mix(nb.math('MULTIPLY', boil, 0.55), col, nb.scale(bone, 0.8))
    hard = nb.mr(bn, 0.85, 1.0, 0, 1)                                                            # bare bone: cracked, pitted, stained
    bw = nb.vadd(co, nb.scale(nb.noise(co, 14, 3, 0.5, col=True), 0.05))
    split = nb.math('MULTIPLY', nb.mr(nb.voronoi(bw, 24, 'DISTANCE_TO_EDGE'), 0.0, 0.01, 1, 0), nb.math('MULTIPLY', hard, nb.mr(nb.noise(co, 7, 3, 0.5), 0.4, 0.6, 0.2, 1)))
    pitted = nb.math('MULTIPLY', nb.mr(nb.voronoi(co, 150, 'F1'), 0.0, 0.3, 0.6, 0), hard)
    col = nb.mix(nb.math('MULTIPLY', nb.math('MAXIMUM', split, nb.math('MULTIPLY', pitted, 0.5)), 0.85), col, (0.0012, 0.0009, 0.0006))
    col = nb.mix(nb.math('MULTIPLY', hard, nb.mr(nb.noise(nb.co(1, loc=(seed, 9, 4)), 16, 4, 0.6), 0.45, 0.7, 0, 0.7)), col, (0.006, 0.0038, 0.002))
    h = nb.math('MULTIPLY', crack, -0.0002)
    for a, k in ((fold, -0.0009), (nb.math('SUBTRACT', fib, 0.5), 0.0036 * fibre), (nb.math('SUBTRACT', crinkle, 0.5), 0.0028), (pore, -0.0003),
                 (vein, 0.0015), (cut, -0.0024), (weal, 0.0013), (boil, 0.003), (split, -0.0014), (pitted, -0.0005), (nb.math('SUBTRACT', mid, 0.5), 0.0016), (lip, 0.0012), (rip, -0.0022), (bn, 0.0004)):
        h = nb.math('ADD', h, nb.math('MULTIPLY', a, k))
    r = nb.mr(mid, 0.3, 0.7, 0.72 - 0.2 * wet, 0.9 - 0.2 * wet)
    slick = nb.math('MAXIMUM', nb.math('MULTIPLY', fold, 0.6), nb.mr(nb.noise(nb.co(1, loc=(seed, 7, 3)), 4.5, 3, 0.5), 0.55, 0.7, 0, 1))
    r = nb.mixf(nb.math('MULTIPLY', slick, wet), r, 0.36)                                        # running wet
    r = nb.mixf(rip, r, 0.3)
    r = nb.mixf(nb.math('MULTIPLY', boil, 0.8), r, 0.3)
    if mouth:
        inside = spheres(nb, mouth)
        col = nb.mix(inside, col, nb.mix(nb.mr(mid, 0.35, 0.65, 0, 1), gore[0], gore[1]))
        r = nb.mixf(inside, r, 0.18)
    if drool:                                                                                    # black slaver run down from the mouth
        dr = nb.math('MULTIPLY', spheres(nb, drool), nb.mr(nb.noise(nb.co((38, 38, 3)), 1.0, 3, 0.6), 0.35, 0.6, 0.25, 1))
        col = nb.mix(dr, col, slaver)
        r = nb.mixf(dr, r, 0.14)
    if livid:                                                                                    # where the blood has settled: hands and feet
        lv = nb.math('MULTIPLY', spheres(nb, livid), 0.75)
        col = nb.mix(lv, col, nb.mix(nb.mr(mid, 0.3, 0.7, 0, 1), (0.004, 0.0012, 0.006), (0.012, 0.004, 0.015)))
    if pits:
        dark = spheres(nb, pits)
        col = nb.mix(dark, col, (0.0003, 0.0003, 0.0003))
        r = nb.mixf(dark, r, 0.9)
    return nb.finish(col, r, h, bump=1.5)


def iron_mat(name, seed=0.0, rust=0.75):
    nb = C.NB(name)
    col, r, h = C.iron_s(nb, base=(0.0035, 0.0035, 0.004), rust=(0.018, 0.0075, 0.003), rust_amt=rust, seed=seed)
    return nb.finish(col, r, h, bump=1.5, ao=0.5, ao_dist=0.01)


def cloth_mat(name, tone=1.0):
    """Sacking gone black with filth (tone lifts it toward grey)."""
    nb = C.NB(name)
    co = nb.co(1)
    m1 = nb.noise(co, 14, 5, 0.65)
    weave = nb.math('MULTIPLY', nb.wave(co, 300, 1.5, 'X'), nb.wave(co, 300, 1.5, 'Z'))
    col = nb.ramp(m1, [(0.3, tuple(c * tone for c in (0.0016, 0.0014, 0.0012))), (0.55, tuple(c * tone for c in (0.0042, 0.0035, 0.0028))),
                       (0.8, tuple(c * tone for c in (0.009, 0.0074, 0.0055)))])
    return nb.finish(col, 0.96, nb.math('ADD', nb.math('MULTIPLY', weave, 0.0007), nb.math('MULTIPLY', m1, 0.003)), bump=2.0)


def rope_mat(name):
    nb = C.NB(name)
    co = nb.co(1)
    tw = nb.wave(nb.co(1, rot=(0.9, 0.4, 0.2)), 170, 2.0, 'X')
    n = nb.noise(co, 60, 4, 0.6)
    col = nb.ramp(nb.math('ADD', nb.math('MULTIPLY', n, 0.6), nb.math('MULTIPLY', tw, 0.4)),
                  [(0.3, (0.004, 0.003, 0.002)), (0.55, (0.011, 0.0085, 0.0055)), (0.8, (0.022, 0.017, 0.011))])
    return nb.finish(col, 0.95, nb.math('ADD', nb.math('MULTIPLY', tw, 0.0012), nb.math('MULTIPLY', n, 0.0006)), bump=2.0)


def flesh_mat(name):
    nb = C.NB(name)
    n = nb.noise(nb.co(1), 45, 4, 0.6)
    col = nb.ramp(n, [(0.3, (0.002, 0.0005, 0.0005)), (0.55, (0.008, 0.0015, 0.0015)), (0.8, (0.02, 0.004, 0.004))])
    return nb.finish(col, 0.22, nb.math('MULTIPLY', n, 0.0004))


def sack_mat(name):
    """Burlap, ochre under the dirt, soaked dark where the vertex attribute 'stain' says."""
    nb = C.NB(name)
    co = nb.co(1)
    m1 = nb.noise(co, 12, 5, 0.65)
    weave = nb.math('MULTIPLY', nb.wave(co, 230, 1.0, 'X'), nb.wave(co, 230, 1.0, 'Z'))
    col = nb.ramp(m1, [(0.3, (0.014, 0.0125, 0.01)), (0.55, (0.03, 0.027, 0.022)), (0.8, (0.055, 0.05, 0.041))])            # dirty off-white linen, paler than the walls
    col = nb.mix(nb.mr(weave, 0.0, 0.3, 0.55, 0.0), col, (0.003, 0.002, 0.001))
    col = nb.mix(nb.mr(nb.noise(co, 4, 4, 0.6), 0.5, 0.7, 0, 0.7), col, (0.004, 0.003, 0.0018))          # filth
    st = nb.mr(nb.math('MULTIPLY', nb.attr('stain'), nb.mr(nb.noise(co, 30, 4, 0.6), 0.2, 0.7, 0.55, 1.0)), 0.2, 0.42, 0, 1)      # a soaked patch has an edge
    col = nb.mix(st, col, nb.mix(nb.mr(m1, 0.3, 0.7, 0, 1), (0.0007, 0.00025, 0.00015), (0.0035, 0.001, 0.0005)))      # old blood, brown-black
    h = nb.math('ADD', nb.math('MULTIPLY', weave, 0.0009), nb.math('MULTIPLY', nb.math('SUBTRACT', m1, 0.5), 0.003))
    return nb.finish(col, nb.mixf(st, 0.95, 0.5), h, bump=2.0)      # half matt: fully glossy, the head read as a helmet; fully matt, the stain washed out


def sack_head(head):
    """A sack pulled over the head and gathered at the neck, posed by the head frame: [high-poly,
    game mesh]. Stains under the eyes and mouth are written to the vertex attribute 'stain'."""
    prof = [(0.0005, 0.165), (0.06, 0.155), (0.105, 0.11), (0.125, 0.04), (0.122, -0.03), (0.1, -0.09), (0.072, -0.125), (0.085, -0.15),
            (0.11, -0.19), (0.118, -0.215)]
    wrap = lambda a: (a + math.pi) % (2 * math.pi) - math.pi
    nose = lambda a, z: 0.07 * math.exp(-(wrap(a - 1.5 * math.pi) / 0.45) ** 2) * math.exp(-((z + 0.01) / 0.05) ** 2)

    def fold(a, z, r, fine=True):
        g = 0.3 + 0.7 * min(max((0.02 - z) / 0.14, 0.0), 1.0)                   # gathered toward the rope
        return r * (1 + (0.075 * math.sin(7 * a + 2.0 * math.sin(26 * z)) + (0.025 * math.sin(13 * a + 1.3) if fine else 0.0)) * g + nose(a, z))
    P3 = spline(np.array([(r, 0.0, z) for r, z in prof]), 48)[::-1]
    out = []
    for hi_ in (True, False):
        pr = [(max(float(p[0]), 0.0005), float(p[2])) for p in P3] if hi_ else prof[::-1]
        ob = C.lathe('hi-sack' if hi_ else 'lo-sack', pr, 96 if hi_ else 32, rfun=fold if hi_ else (lambda a, z, r: fold(a, z, r, False)))     # the game mesh follows the big folds
        q = co_get(ob)
        a = np.arctan2(q[:, 1], q[:, 0])
        hem = q[:, 2] < -0.2
        q[hem, 2] += 0.018 * np.sin(5 * a[hem] + 1) + 0.01 * np.sin(11 * a[hem])     # ragged hem
        co_set(ob, q)
        nr = np.empty(len(ob.data.polygons) * 3, np.float32)
        ob.data.polygons.foreach_get('normal', nr)
        cen = np.empty(len(ob.data.polygons) * 3, np.float32)
        ob.data.polygons.foreach_get('center', cen)
        if (nr.reshape(-1, 3)[:, :2] * cen.reshape(-1, 3)[:, :2]).sum() < 0:
            ob.data.flip_normals()
        if hi_:
            z = q[:, 2]
            da = (a + 0.5 * math.pi + math.pi) % (2 * math.pi) - math.pi       # 0 at the face
            wob_ = 0.02 * np.sin(9 * da + 2) + 0.015 * np.sin(23 * z * 9 + da * 5)
            st = 1.4 * np.exp(-(((da - 0.12) * 0.12) ** 2 * 0.5 + (z + 0.085 + wob_) ** 2) / 0.05 ** 2)   # one soak from the mouth, off to one side
            st = np.maximum(st, 1.2 * np.exp(-((da - 0.18 + 2 * wob_) * 0.12 / 0.06) ** 2) * np.clip((-0.03 - z) / 0.03, 0, 1))   # and what ran from it
            for e in (-0.3, 0.3):                                              # and under each eye
                de = da - e
                st = np.maximum(st, 2.0 * np.exp(-((de * 0.12) ** 2 + ((z - 0.03) * (1.6 if e > 0 else 0.8)) ** 2) / 0.014 ** 2))        # the holes it looks through, torn unevenly
            at = ob.data.attributes.new('stain', 'FLOAT', 'POINT')
            at.data.foreach_set('value', np.clip(st, 0, 1).astype(np.float32))
            C.displace(ob, 0.005, 22, 7)
            C.displace(ob, 0.001, 80, 8)
            C.smooth(ob, 80)
            q = co_get(ob)
        co_set(ob, q @ head.M.T + head.o)
        out.append(ob)
    eyes = [head((0.1285 * math.cos(1.5 * math.pi + e), 0.1285 * math.sin(1.5 * math.pi + e), 0.03)) for e in (-0.3, 0.3)]
    return out, eyes


# ------------------------------------------------------------------ things worn or driven in
def ring(c, axis, R, r, band=1.0, oval=1.0, res=(40, 10), lres=(10, 4)):
    """Hoop round something (collar, shackle, belt, noose): [high-poly, game mesh]."""
    a = unit(axis)
    b = unit(np.cross(a, Z if abs(a[2]) < 0.9 else (1.0, 0.0, 0.0)))
    out = []
    for major, minor in (res, lres):
        t = C.torus('ring', R, r, tuple(V(c)), axes_rot(b, np.cross(a, b), a), major=major, minor=minor)
        t.scale = (oval, 1, band)
        C.apply_tf(t)
        out.append(t)
    return out


def chain(p0, n, way=(0, 0, -1), R=0.015, r=0.0042):
    """n links hanging from p0: [(high-poly, game mesh)]."""
    way = unit(way)
    u1 = unit(np.cross(way, (1.0, 0.0, 0.0) if abs(way[0]) < 0.9 else (0.0, 1.0, 0.0)))
    u2 = np.cross(way, u1)
    out = []
    for k in range(n):
        c = V(p0) + way * (R * 2.0 * k + R * 1.3)
        u = u1 if k % 2 == 0 else u2
        pair = []
        for major, minor in ((20, 8), (6, 3)):
            t = C.torus('link', R, r, tuple(c), axes_rot(way, u, np.cross(way, u)), major=major, minor=minor)
            t.scale = (1.45, 1, 1)
            C.apply_tf(t)
            pair.append(t)
        out.append(pair)
    return out


def strip(start, out, wd, length, w, seed):
    """A rag hanging from start: out = away from the body, wd = across the rag. [high, game mesh]."""
    start, out, wd = V(start), unit(out), unit(wd)
    res = []
    for n, m in ((16, 4), (3, 1)):
        vs, fs = [], []
        for k in range(n + 1):
            t = k / n
            p = start - Z * length * t + out * (0.006 + 0.03 * t * t + 0.006 * math.sin(9 * t + seed)) + wd * 0.012 * math.sin(5 * t + 2 * seed)
            wk = w * (1 - 0.55 * t * t) * (1 + 0.12 * math.sin(13 * t + seed))
            for j in range(m + 1):
                x = j / m - 0.5
                rag = 0.035 * math.sin(7 * j + 3 * seed) * (t ** 3)                # torn unevenly at the bottom
                vs.append(p + wd * wk * x + out * 0.006 * math.sin(2.3 * j + 6 * t + seed) - Z * rag)
        for k in range(n):
            for j in range(m):
                a = k * (m + 1) + j
                fs.append((a, a + 1, a + m + 2, a + m + 1))
        ob = C.mesh_obj('rag', vs, fs)
        nr = np.empty(len(ob.data.polygons) * 3, np.float32)
        ob.data.polygons.foreach_get('normal', nr)
        if nr.reshape(-1, 3).mean(0) @ out < 0:
            ob.data.flip_normals()
        res.append(ob)
    return res


def nail(p, way, ln=0.1, sunk=0.04, w=0.011):
    """A square iron spike driven in at p. [high, game mesh]."""
    way = unit(way)
    u = unit(np.cross(way, Z if abs(way[2]) < 0.9 else (1.0, 0.0, 0.0)))
    tip = V(p) + way * (ln - sunk)
    res = []
    for _ in range(2):
        sh = C.sweep('nail', [tuple(V(p) - way * sunk), tuple(tip)], w * 0.72, 4, caps=False)
        hd = C.box('head', (w * 2.3, w * 2.1, w * 0.75), tuple(tip), tuple(axes_rot(u, np.cross(way, u), way)))
        C.apply_tf(hd)
        res.append(C.join([sh, hd], 'nail'))
    C.bevel(res[0], 0.0012, 2, 40)
    return res


def mark_bone(skin, obs, near=0.002, far=0.011):
    """Vertex attribute 'bone' on the skin: 1 where it lies on one of the bony parts (obs: the
    clay that stood for knuckles, ribs, spine...), fading to 0 a little way off."""
    from mathutils import kdtree
    pts = np.concatenate([co_get(o)[::2] for o in flat_list(obs)])
    kd = kdtree.KDTree(len(pts))
    for i, p in enumerate(pts.tolist()):
        kd.insert(p, i)
    kd.balance()
    P = co_get(skin)
    d = np.fromiter((kd.find(p)[2] for p in P.tolist()), np.float32, len(P))
    at = skin.data.attributes.get('bone') or skin.data.attributes.new('bone', 'FLOAT', 'POINT')
    at.data.foreach_set('value', np.clip((far - d) / (far - near), 0, 1).astype(np.float32))


def keep(obs):
    """Copies of clay parts, kept aside so that mark_bone can find them after they are fused."""
    out = []
    for o in flat_list(obs):
        c = o.copy()
        c.data = o.data.copy()
        out.append(c)                     # not linked to the scene: only their vertices are read
    return out


def skull_clay(head, sc):
    """A skull as clay, posed by the head frame; sc stretches it (width, depth, height). Also
    returns its vertices in head coordinates (x left, -y face, z up) for placing teeth."""
    from props_d import skull_shape
    ob = C.uvsphere('skull', 1.0, (0, 0, 0), segs=72, rings=40)
    C.apply_tf(ob)
    skull_shape(ob)
    q = co_get(ob)
    L = np.stack([q[:, 1] * sc[0], -q[:, 0] * sc[1], q[:, 2] * sc[2]], 1)
    co_set(ob, L @ head.M.T + head.o)
    return ob, L


def ribcage(chest, rad, n=8, top=0.1, gap=0.036, r=0.0085, stop=(2.95, 2.95, 2.95, 2.9, 2.75, 2.45, 2.1, 1.7), seed=0):
    """Rib hoops on an egg of radii rad in the chest frame: each drops toward the front, the lower
    ones stop short of the breast bone. Returns clay tubes."""
    out = []
    rng = np.random.default_rng(seed)
    for i in range(n):
        for s in (-1, 1):
            z0, drop = top - gap * i + rng.uniform(-0.006, 0.006), 0.05 + 0.013 * i + rng.uniform(-0.01, 0.012)
            th = np.linspace(0.22, stop[min(i, len(stop) - 1)] * rng.choice((1.0, 1.0, 0.93, 0.8)), 14)
            rr = r * rng.uniform(0.8, 1.15)
            pts = []
            for t in th:
                z = z0 - drop * (t / math.pi) ** 1.2
                k = math.sqrt(max(1 - (z / rad[2]) ** 2, 0.2)) - 0.012
                pts.append(chest((s * rad[0] * k * math.sin(t), rad[1] * k * math.cos(t), z)))
            out.append(tube(pts, [rr * 0.8] + [rr] * 12 + [rr * 0.7], sides=10, step=0.008, ends=False))
    return out


def horn_mat(name, root=(0.006, 0.0045, 0.003), mid=(0.028, 0.02, 0.012), tip=(0.085, 0.07, 0.048), gloss=0.28):
    """Claws, teeth and spines: dark and dirty at the root, worn pale at the point."""
    nb = C.NB(name)
    co = nb.co(1)
    t = nb.math('ADD', nb.attr('pid'), nb.math('MULTIPLY', nb.math('SUBTRACT', nb.noise(co, 55, 4, 0.6), 0.5), 0.35))
    col = nb.ramp(t, [(0.08, root), (0.45, mid), (0.9, tip)])
    col = nb.mix(nb.mr(nb.noise(co, 140, 3, 0.6), 0.55, 0.7, 0, 0.5), col, root)
    return nb.finish(col, nb.mr(t, 0, 1, 0.6, gloss), nb.math('MULTIPLY', nb.noise(co, 260, 3, 0.6), 0.0003))


def eye_mat(name, glow):
    nb = C.NB(name)
    return nb.finish(tuple(v * 0.05 for v in glow), 0.12, None, glow=glow)


# ------------------------------------------------------------------ assembly
def assemble(name, box, skin, limbs, extra, eyes, mats, tris, spine, gear=(), size=2048):
    """skin: the one-piece high-poly hide. limbs: {part: (clay dict, joint, direction, inner point,
    test)}; their claws move with them, extra spikes (teeth, spines) stay on the body.
    mats(fit) -> (skin, horn, eye) materials, built after everything is scaled to the game's box."""
    C.smooth(skin, 180)
    lo = lowpoly(skin, 'lo-skin', tris)
    order = list(limbs)
    split_parts(lo, [limbs[k][1:5] for k in order], [spine] + [limbs[k][0]['axis'] for k in order])
    lows = [lo]
    for i, k in enumerate(['body'] + order):
        sp = extra if k == 'body' else limbs[k][0]['claws']
        if sp:
            for q in sp:                    # each claw rides on the bone it grows from
                C.part_id(q[1], i)
                C.seg_id(q[1], 0 if k == 'body' else int(seg_of(co_get(q[1]).mean(0), limbs[k][0]['axis'])[0]))
            lows.append(C.join([q[1] for q in sp], 'lo-horn-' + k))
    spikes = list(extra) + [q for k in order for q in limbs[k][0]['claws']]
    horn = C.join([q[0] for q in spikes], 'hi-horn')
    C.smooth(horn, 180)
    eye = C.join(list(eyes), 'hi-eyes') if len(eyes) > 1 else eyes[0]
    C.smooth(eye, 180)
    for g in gear:                         # gear: [(high-poly with its material, game mesh, part it rides on[, bone 0-2])]
        h_, l_, k = g[:3]
        C.smooth(h_, 60)
        C.part_id(l_, (['body'] + order).index(k))
        C.seg_id(l_, 0 if k == 'body' else g[3] if len(g) > 3 else int(seg_of(co_get(l_).mean(0), limbs[k][0]['axis'])[0]))
        lows.append(l_)
    his = [skin, horn, eye] + [g[0] for g in gear]
    fit = fit_box(his + lows, lows, box)
    for ob, m in zip(his, mats(fit)):
        ob.data.materials.clear()          # a boolean cut can leave an empty slot behind
        ob.data.materials.append(m)
    low = C.join(lows, name)
    parts = {'body': (0, (0.0, 0.0, 0.0))}
    for i, k in enumerate(order, 1):       # each limb whole (as before) and as three bones: joints at elbow and wrist, knee and ankle
        ax, root = limbs[k][0]['axis'], limbs[k][5] if len(limbs[k]) > 5 else limbs[k][1]
        parts[k] = (i, tuple(fit(root)), None, 'body')
        parent = 'body'
        for s_, (nm, pv) in enumerate(zip(('upper', 'fore', 'hand') if k.startswith('arm') else ('thigh', 'shin', 'foot'), (root, ax[1][0], ax[2][0]))):
            parts[f'{k}-{nm}'] = (i, tuple(fit(pv)), s_, parent)
            parent = f'{k}-{nm}'
    C.finish_prop(name, his, low, size=size, cage=0.007, ray=0.018, ao=0.93, ao_dist=0.35, sharp=180, fix=False,
                  uv=lambda ob: C.uv_smart(ob, 74, 0.0025), parts=parts, light=420.0, cap=True)


# ------------------------------------------------------------------ hunter
def hunter(name='hunter'):
    """The pursuer: a starved thing that was once shaped like a man. It stoops under the ceiling
    with its head hung low and cocked, looking up from black sockets with two sparks in them; the
    jaw has dropped off its hinges, long and full of needles. Its elbows are raised out to the
    walls like a spider's and the hands hang forward, each finger ending in a hooked blade."""
    rng = np.random.default_rng(3)
    chest = Frame((0, 0.09, 1.47), pitch=30, yaw=9, roll=-5)       # twisted into the lunge
    head = Frame((0.03, -0.25, 1.55), pitch=-4, yaw=-16, roll=20)
    sc = (1.35, 1.35, 1.6)                                           # a skull too big and too long for the neck
    SL, SR = chest((0.185, 0, 0.17)), chest((-0.185, 0, 0.17))
    # the creature's left is +x. Right arm cocked high, left lower; left leg leads.
    # left arm lunges at whoever is in front, right arm is cocked high; left leg mid-stride
    arms = {'arm-l': (1, SL, (0.42, 0.1, 1.5), (0.26, -0.1, 1.3), (-0.15, -0.85, -0.5), (0.0, 0.5, -0.85), 0.45),
            'arm-r': (-1, SR, (-0.45, 0.1, 1.84), (-0.42, -0.14, 1.56), (0.15, -0.7, -0.7), (0.0, 0.7, -0.7), 0.9)}
    legs = {'leg-l': (1, (0.1, 0.15, 0.9), (0.2, -0.2, 0.58), (0.2, 0.12, 0.3), (0.22, -0.12, 0.035), (0.25, -1, 0)),
            'leg-r': (-1, (-0.1, 0.15, 0.9), (-0.19, 0.0, 0.56), (-0.2, 0.22, 0.33), (-0.22, 0.1, 0.035), (-0.3, -1, 0))}
    limbs = {}
    for k, (s, Sh, E, W, hd, pn, curl) in arms.items():
        limbs[k] = (arm(s, Sh, E, W, V(hd), V(pn), (0.056, 0.049, 0.03, 0.043, 0.022), seed=5 + s, hand_scale=1.45, curl=curl, claw=0.075),
                    V(Sh) + V((s * 0.02, 0, 0)), unit(V((s, 0, 0)) + 0.35 * unit(V(E) - V(Sh))), V(E), None)
    for k, (s, H, K, A, F, fd) in legs.items():
        limbs[k] = (leg(s, H, K, A, F, fd, (0.085, 0.07, 0.04, 0.062, 0.03, 0.032), seed=9 + s, claw=0.06),
                    V(H) + unit(V(K) - V(H)) * 0.03, unit(V(K) - V(H)), V(K), (lambda c, s=s: c.x * s > 0.004))
        A_ = V(A)
        limbs[k][0]['claws'].append(spike(A_ + V((0, 0.02, 0.01)), A_ + V((0, 0.05, 0.04)), 0.0095, bend=(0, 0.004, -0.008), lo_seg=2))    # hock spur
    neck = [chest((0, 0.0, 0.19)), V((0.005, -0.17, 1.63)), head((0, 0.07, -0.02))]
    core = [ball((0, 0.16, 0.94), 1, (0.12, 0.07, 0.07)),                                       # pelvis: a shallow basin, not a ball
            tube([(0, 0.17, 0.95), (0.012, 0.2, 1.08), (-0.008, 0.19, 1.18), (0, 0.15, 1.27)], [0.07, 0.046, 0.05, 0.075], flat=0.62),   # wasted waist, the spine carrying it
            ball(chest((0, 0, 0)), 1, (0.16, 0.125, 0.2), chest.rot),                           # rib cage
            ball(chest((0, 0.06, 0.13)), 1, (0.14, 0.075, 0.1), chest.rot),                     # hunch
            tube(neck, [0.062, 0.05, 0.048])]
    for s in (-1, 1):
        core.append(tube([chest((0, 0.03, 0.22)), chest((s * 0.1, 0.03, 0.2)), chest((s * 0.18, 0.0, 0.175))], [0.04, 0.036, 0.034]))   # shoulders
        core.append(tube([(s * 0.06, 0.2, 1.0), (s * 0.11, 0.2, 0.86)], [0.05, 0.04]))            # what is left of the haunch
        core.append(ball(chest((s * 0.1, 0.1, 0.1)), 1, (0.07, 0.03, 0.1), chest.rot))          # shoulder blades
    base = fuse([core] + [limbs[k][0]['core'] for k in limbs], 'base', 0.005, smooth=5)

    def hollow(p, n):
        x, y, z = p.T
        return -0.034 * C.sstep(1.0, 1.08, z) * C.sstep(1.34, 1.22, z) * C.sstep(-0.15, -0.6, n[:, 1]) * C.sstep(0.15, 0.1, np.abs(x))
    push(base, hollow)                                                                           # belly drawn in under the ribs
    S = Surf(base)
    rad = (0.16, 0.125, 0.2)
    kf = lambda z: math.sqrt(max(1 - (z / rad[2]) ** 2, 0.2))
    bones = [limbs[k][0]['mid'] for k in limbs] + ribcage(chest, rad, r=0.007, gap=0.034, seed=7)
    bones.append(tube([chest((0, -rad[1] * kf(z) - 0.002, z)) for z in (-0.03, 0.05, 0.13)], [0.011, 0.013, 0.014], sides=12))     # breast bone
    for s in (-1, 1):
        bones.append(tube([(s * 0.035, 0.225, 1.0), (s * 0.105, 0.175, 1.025), (s * 0.128, 0.1, 1.0), (s * 0.105, 0.06, 0.945)], [0.011, 0.016, 0.017, 0.012],
                          sides=12))                                                            # the crest of the hip bone, a blade under the skin
        bones.append(tube([chest((s * 0.02, -rad[1] * kf(0.15) - 0.004, 0.15)), chest((s * 0.1, -0.075, 0.175)), chest((s * 0.185, -0.03, 0.175))],
                          0.013, sides=12))                                                     # collar bones
        bones.append(tube([chest((s * 0.06, 0.125, 0.19)), chest((s * 0.125, 0.135, 0.1)), chest((s * 0.11, 0.14, 0.0))], [0.012, 0.014, 0.009],
                          sides=10))                                                            # edge of the shoulder blade
    skull, L = skull_clay(head, sc)
    zb = L[:, 2].min()
    # the jaw: hinged under the ears, dropped far open and knocked a little sideways
    hinge = V((0, 0.012 * sc[1], -0.05 * sc[2]))
    jaw_rot = np.array(Euler((math.radians(42), 0, math.radians(15)), 'XYZ').to_matrix())
    jaw = lambda q: head(hinge + jaw_rot @ (V(q) - hinge))
    half = [(0.058 * sc[0], 0.012 * sc[1], -0.05 * sc[2]), (0.055 * sc[0], 0.02 * sc[1], zb + 0.012), (0.046 * sc[0], -0.032 * sc[1], zb - 0.008),
            (0.03 * sc[0], -0.07 * sc[1], zb - 0.01)]
    path = half + [(0, -0.082 * sc[1], zb - 0.01)] + [(-x, y, z) for x, y, z in half[::-1]]
    bones.append(tube([jaw(q) for q in path], [0.012, 0.013, 0.013, 0.013, 0.015, 0.013, 0.013, 0.013, 0.012], sides=12, step=0.008))
    held = keep(bones + [skull])
    base = fuse([base, bones], 'mid', 0.0035, smooth=4)
    S = Surf(base)
    fine = [limbs[k][0]['fine'] for k in limbs] + [cords(base, limbs[k][0]['cords']) for k in limbs] + [skull]     # the skull goes in late so it stays sharp
    knobs = []
    for z in np.arange(0.98, 1.72, 0.034):                                                       # backbone
        knobs.append(ball((rng.uniform(-0.004, 0.004), S.back(0, z) - 0.005, z), 0.011 * rng.uniform(0.8, 1.35), (0.9, 1.0, 1.8), segs=14))
    for p in spline(np.array(neck), 9)[2:-1]:                                                    # and on over the neck
        knobs.append(ball(p + V((0, 0.014, 0.045)), 0.011 * rng.uniform(0.8, 1.3), (0.9, 1.5, 1.0), segs=12))
    fine.append(knobs)
    for s in (-1, 1):
        a, b = head((s * 0.05 * sc[0], 0.03, -0.07 * sc[2])), chest((s * 0.022, -rad[1] * kf(0.15) - 0.004, 0.155))
        fine.append(tube([a, (a + b) / 2 + V((s * 0.008, -0.012, -0.01)), b], 0.0095, sides=12))  # neck cords
    fine.append(tube([head((0, 0.02, zb - 0.01)), head((0.005, -0.03, zb - 0.045)), jaw((0.004, -0.06 * sc[1], zb + 0.004))], [0.02, 0.017, 0.012],
                     flat=1.5, sides=12))                                                       # tongue
    held += keep([knobs] + [limbs[k][0]['fine'][1:3] for k in ('arm-l', 'arm-r')])
    skin = fuse([base, fine], 'hi-skin', 0.0024, smooth=2)
    for s in (-1, 1):
        dent(skin, (s * 0.07, S.front(s * 0.07, 1.6), 1.6), 0.03, 0.008)                         # hollows above the collar bones
    C.displace(skin, 0.002, 22, 1)
    C.displace(skin, 0.0006, 90, 2)
    mark_bone(skin, held)
    # teeth: needles, uneven, the eye teeth long. The upper row follows the rim of the skull.
    teeth = []
    rim = L[L[:, 2] < zb + 0.012]
    ang = np.arctan2(rim[:, 0], -rim[:, 1])
    for ph in np.linspace(-1.25, 1.25, 15):
        m = np.abs(ang - ph) < 0.14
        if not m.any():
            continue
        q = rim[m][np.argmax(np.hypot(rim[m, 0], rim[m, 1]))]
        ln = (0.046 if abs(abs(ph) - 0.55) < 0.1 else 0.012 + 0.02 * rng.uniform(0, 1)) * (1.0 if abs(ph) < 1.0 else 0.7)
        b = V((q[0] * 0.93, q[1] * 0.93, zb + 0.004))
        teeth.append(spike(head(b), head(b + V((rng.uniform(-0.003, 0.003), -0.002 - 0.08 * ln, -ln))), 0.0034 + 0.055 * ln, bend=head.d((0, -0.0015, 0))))
    arc = spline(np.array(path[2:-2]), 15)
    for i, q in enumerate(arc):
        ln = (0.04 if i in (4, 10) else 0.01 + 0.02 * rng.uniform(0, 1))
        b = V(q) + V((0, 0, 0.009))
        teeth.append(spike(jaw(b), jaw(b + V((rng.uniform(-0.003, 0.003), -0.1 * ln, ln))), 0.0034 + 0.055 * ln, bend=head.d((0, -0.001, 0))))
    spines = []
    for y in np.linspace(0.0, 0.085, 4):                                                         # broken crest on the skull
        zs = (0.068 * math.sqrt(max(1 - ((y - 0.02) / 0.095) ** 2, 0.05)) - 0.006) * sc[2]
        ln = rng.uniform(0.025, 0.06)
        b = head((0, y * sc[1], zs))
        spines.append(spike(b, b + head.d((rng.uniform(-0.2, 0.2), 0.62, 0.78)) * ln, 0.007, bend=head.d((0, -0.004, 0.004))))
    S2 = Surf(skin)
    for z in np.arange(1.16, 1.74, 0.046):                                                       # spines down the back, some snapped short
        ln = (0.035 + 0.06 * math.exp(-((z - 1.6) / 0.2) ** 2)) * rng.choice((0.35, 0.8, 1.0, 1.2))
        b = V((0, S2.back(0, z) - 0.008, z))
        spines.append(spike(b, b + unit(chest.d((rng.uniform(-0.15, 0.15), 0.85, 0.4))) * ln, 0.0085, bend=(0, -0.004, 0.006)))
    sockets = [head((s * 0.023 * sc[0], -0.06 * sc[1], 0.0)) for s in (-1, 1)]
    eyes = [ball(head((s * 0.0195 * sc[0], -0.051 * sc[1], 0.0)), 0.0046, segs=14) for s in (-1, 1)]

    def mats(fit):
        gullet = [(fit(head((0, -0.02, zb - 0.035))), 0.04), (fit(head((0, -0.055, zb - 0.05))), 0.04), (fit(jaw((0, -0.045 * sc[1], zb + 0.0))), 0.035)]
        pits = [(fit(p), 0.019) for p in sockets] + [(fit(head((0, -0.086 * sc[1], -0.022 * sc[2]))), 0.012)]
        slaver = [(fit(jaw((0, -0.07 * sc[1], zb - 0.01))), 0.06), (fit(chest((0, -0.13, 0.12))), 0.09), (fit(chest((0, -0.14, 0.0))), 0.07),
                  (fit(head((0, -0.075 * sc[1], zb + 0.035))), 0.07),                              # blood round the teeth
                  (fit(V(arms['arm-l'][3]) + unit(V(arms['arm-l'][4])) * 0.22), 0.13)]              # and on the hand that struck
        return (skin_mat(name + '-skin', ((0.0008, 0.0007, 0.0007), (0.0028, 0.0025, 0.0025), (0.0078, 0.007, 0.0068)), seed=1.0,
                         bone=(0.16, 0.13, 0.075), flesh=(0.022, 0.0026, 0.002), mouth=gullet, pits=pits, wet=0.5, torn=0.28, drool=slaver,
                         gore=((0.003, 0.0004, 0.0004), (0.03, 0.003, 0.003)), slaver=(0.0042, 0.0005, 0.0004), mottle=(0.0004, 0.0003, 0.0003)),      # burnt red-brown hide, yellow bone, fresh blood
                horn_mat(name + '-horn', root=(0.004, 0.002, 0.0015), mid=(0.009, 0.0075, 0.005), tip=(0.03, 0.027, 0.02), gloss=0.6), eye_mat(name + '-eye', (1.0, 0.2, 0.04)))
    # what it broke out of: an iron collar and a wrist shackle, both trailing chain; sacking at the waist
    iron, sack, gear = iron_mat(name + '-iron', 2.0), cloth_mat(name + '-sack', 6.0), []

    def wear(pair, mat, part='body'):
        pair[0].data.materials.append(mat)
        gear.append((pair[0], pair[1], part))
    nk = spline(np.array(neck), 9)
    wear(ring(nk[2], nk[3] - nk[1], 0.07, 0.0095, band=2.4), iron)                 # low on the neck, not behind the head
    for pr in chain(nk[2] + V((0.0, -0.074, -0.012)), 6):
        wear(pr, iron)
    Wl, El = V(arms['arm-l'][3]), V(arms['arm-l'][2])
    ul = unit(Wl - El)
    wear(ring(Wl - ul * 0.04, ul, 0.034, 0.007, band=2.2), iron, 'arm-l')
    for pr in chain(Wl - ul * 0.04 - Z * 0.036, 4):
        wear(pr, iron, 'arm-l')
    wear(ring((0, 0.172, 1.1), Z, 0.068, 0.0075, oval=0.82, res=(40, 8), lres=(10, 3)), sack)
    for i, (a, ln, w) in enumerate(((-1.75, 0.46, 0.085), (-1.35, 0.3, 0.07), (-2.3, 0.36, 0.075), (-0.9, 0.4, 0.08), (-2.9, 0.22, 0.07), (-0.3, 0.28, 0.07),
                                    (1.4, 0.42, 0.09), (1.9, 0.3, 0.07), (0.7, 0.24, 0.07), (2.5, 0.32, 0.08))):                                   # a real loincloth of rags, not threads
        o_, t_ = V((math.cos(a), math.sin(a), 0)), V((-math.sin(a), math.cos(a), 0))
        wear(strip((0.07 * math.cos(a), 0.172 + 0.058 * math.sin(a), 1.098), o_, t_, ln, w, i * 1.7), sack)
    spine = [((0, 0.15, 0.93), 0.1), ((0, 0.17, 1.1), 0.07), (chest.o, 0.17), (neck[1], 0.05), (head.o, 0.1)]
    assemble(name, (0.97, 0.75, 1.90), skin, limbs, teeth + spines, eyes, mats, 15900, spine, gear)


# ------------------------------------------------------------------ lurker
def lurker(name='lurker'):
    """The ambusher: tall, grey as a drowned man, leaning over whoever comes. A hanged man: the
    sack is still over its head and the rope round its neck, and the head lolls on the broken
    neck; the mouth is in the chest, a gash from throat to
    belly with the ribs bent outward into teeth. One arm hangs to the floor, the other is
    already reaching."""
    rng = np.random.default_rng(11)
    chest = Frame((0, 0.08, 1.47), pitch=24, yaw=-6, roll=14)      # one shoulder dropped
    rad = (0.2, 0.16, 0.25)
    head = Frame((0.115, -0.26, 1.72), pitch=22, yaw=14, roll=62)  # lying on its own shoulder, the neck broken
    sc = (1.5, 1.5, 1.5)
    SL, SR = chest((0.21, 0, 0.2)), chest((-0.21, 0, 0.2))
    # left arm hangs past the knee, right hand is spread flat on the wall
    arms = {'arm-l': (1, SL, (0.44, 0.1, 1.2), (0.43, -0.06, 0.74), (0.0, -0.15, -1.0), (0.0, 1.0, -0.15), 0.85),
            'arm-r': (-1, SR, (-0.44, 0.08, 1.2), (-0.38, -0.2, 0.92), (0.12, -0.6, -0.79), (0.0, 0.8, -0.6), 0.6)}     # half raised, groping forward (flat on the wall it looked like a wave)
    legs = {'leg-l': (1, (0.12, 0.24, 0.95), (0.17, 0.11, 0.54), (0.17, 0.3, 0.1), (0.2, 0.15, 0.04), (0.3, -1, 0)),
            'leg-r': (-1, (-0.12, 0.24, 0.95), (-0.18, 0.14, 0.54), (-0.17, 0.31, 0.1), (-0.21, 0.19, 0.04), (-0.4, -1, 0))}
    limbs = {}
    for k, (s, Sh, E, W, hd, pn, curl) in arms.items():
        limbs[k] = (arm(s, Sh, E, W, V(hd), V(pn), (0.082, 0.074, 0.05, 0.06, 0.036), seed=21 + s, hand_scale=1.3, curl=curl, claw=0.02, reach=1.7, thick=0.8),
                    V(Sh) + V((s * 0.025, 0, 0)), unit(V((s, 0, 0)) + 0.35 * unit(V(E) - V(Sh))), V(E), None)
    for k, (s, H, K, A, F, fd) in legs.items():
        limbs[k] = (leg(s, H, K, A, F, fd, (0.125, 0.112, 0.07, 0.082, 0.048, 0.044), seed=25 + s, foot_scale=1.3, claw=0.03),
                    V(H) + unit(V(K) - V(H)) * 0.03, unit(V(K) - V(H)), V(K), (lambda c, s=s: c.x * s > 0.004))
    neck = [chest((0, 0.03, 0.22)), V((0.01, -0.13, 1.76)), head((0, 0.075, -0.035))]
    core = [ball((0, 0.24, 0.98), 1, (0.145, 0.12, 0.11)),                                      # pelvis
            tube([(0, 0.23, 1.0), (0, 0.19, 1.14), (0, 0.14, 1.28), (0, 0.1, 1.4)], [0.15, 0.17, 0.175, 0.17], flat=0.9),       # one slack trunk
            ball((0.0, 0.12, 1.06), 1, (0.175, 0.15, 0.14)),                                    # the belly, dropped, hanging over the hips
            ball(chest((0, 0, 0)), 1, rad, chest.rot),                                          # chest
            ball(chest((0, 0.07, 0.16)), 1, (0.16, 0.09, 0.12), chest.rot),                     # stoop
            tube(neck, [0.075, 0.058, 0.052]), ball(head((0, 0, 0)), 1, (0.09, 0.1, 0.105), head.rot)]
    for s in (-1, 1):
        core.append(tube([chest((0, 0.03, 0.26)), chest((s * 0.11, 0.03, 0.235)), chest((s * 0.2, 0.0, 0.205))], [0.045, 0.04, 0.04]))    # shoulders
        core.append(tube([(s * 0.07, 0.3, 1.04), (s * 0.12, 0.28, 0.9)], [0.06, 0.05]))          # wasted buttocks
    base = fuse([core] + [limbs[k][0]['core'] for k in limbs], 'base', 0.005, smooth=5)
    cut = ball(chest((0, -0.168, -0.02)), 1, (0.105, 0.12, 0.235), chest.rot, segs=32)          # the gash, collar bone to navel
    C.mod(base, 'BOOLEAN', operation='DIFFERENCE', object=cut, solver='EXACT')
    bpy.data.objects.remove(cut)
    S = Surf(base)
    kf = lambda z: math.sqrt(max(1 - (z / rad[2]) ** 2, 0.2))
    yf = lambda x, z: -rad[1] * kf(z) * math.sqrt(max(1 - (x / (rad[0] * kf(z))) ** 2, 0.0))
    bones = [limbs[k][0]['mid'] for k in limbs] + ribcage(chest, rad, n=9, top=0.15, gap=0.04, r=0.009, stop=(2.45, 2.4, 2.35, 2.35, 2.35, 2.35, 2.25, 2.0, 1.7), seed=3)
    lips = {}
    for s in (-1, 1):
        pts = []
        for u in np.linspace(0.03, 0.97, 18):
            z = -0.25 + 0.46 * u
            x = s * (0.108 + 0.012 * math.sin(9 * u + s)) * math.sin(math.pi * u) ** 0.8
            pts.append(chest((x, yf(x, z) - 0.004, z)))
        lips[s] = np.array(pts)
        bones.append(tube(pts, [0.008] + [0.015] * 16 + [0.008], sides=12, step=0.01))          # the lips of it
        bones.append(ball((s * 0.11, S.front(s * 0.11, 1.04) + 0.012, 1.04), 0.032, (1.0, 0.8, 1.3), segs=16))    # hip bones
        bones.append(tube([chest((s * 0.03, yf(s * 0.03, 0.2) - 0.004, 0.2)), chest((s * 0.12, -0.06, 0.215)), chest((s * 0.21, -0.02, 0.21))], 0.014, sides=12))   # collar bones
    held = keep(bones)
    base = fuse([base, bones], 'mid', 0.0035, smooth=4)
    S = Surf(base)
    fine = [limbs[k][0]['fine'] for k in limbs] + [cords(base, limbs[k][0]['cords']) for k in limbs]
    knobs = []
    for z in np.arange(1.03, 1.7, 0.04):                                                         # backbone
        knobs.append(ball((rng.uniform(-0.005, 0.005), S.back(0, z) - 0.006, z), 0.013 * rng.uniform(0.8, 1.35), (0.9, 1.0, 1.8), segs=14))
    for p in spline(np.array(neck), 8)[1:-1]:
        knobs.append(ball(p + V((0, 0.04, 0.014)), 0.012 * rng.uniform(0.8, 1.3), (0.9, 1.0, 1.5), segs=12))
    fine.append(knobs)
    for s in (-1, 1):
        a, b = head((s * 0.075, 0.04, -0.11)), chest((s * 0.03, yf(s * 0.03, 0.2) - 0.004, 0.2))
        fine.append(tube([a, (a + b) / 2 + V((s * 0.01, -0.015, 0)), b], 0.009, sides=12))       # neck cords
    held += keep([knobs] + [limbs[k][0]['fine'][1:3] for k in ('arm-l', 'arm-r')])
    skin = fuse([base, fine], 'hi-skin', 0.0024, smooth=2)

    def sag(p, n):
        x, y, z = p.T
        ph = 2 * np.pi * z / 0.11 + 2.0 * np.sin(7 * x + 1.0) + 1.5 * np.sin(6 * y)
        return 0.009 * (np.abs(np.sin(ph / 2)) ** 0.5 - 0.72) * C.sstep(0.98, 1.06, z) * C.sstep(1.36, 1.26, z) * C.sstep(0.19, 0.14, np.abs(x))
    push(skin, sag)                                                                              # loose skin on the belly
    C.displace(skin, 0.0024, 18, 5)
    C.displace(skin, 0.0007, 85, 6)
    mark_bone(skin, held)
    teeth = []
    for s in (-1, 1):                                                                            # ribs bent outward into teeth
        for u in np.sort(rng.uniform(0.07, 0.93, 11)):                                            # broken ribs for fangs, no two alike
            b = lips[s][int(round(u * 17))]
            ln = rng.choice((0.035, 0.06, 0.085, 0.12)) * rng.uniform(0.8, 1.15) * (0.7 + 0.45 * math.sin(math.pi * u))
            way = unit(chest.d((-s * rng.uniform(0.4, 1.0), -0.7, rng.uniform(-0.35, 0.35))))
            teeth.append(spike(b - way * 0.012, b + way * ln, 0.0075 + 0.035 * ln, bend=chest.d((s * 0.25, -0.1, 0)) * ln, lo_seg=2))
        for u in np.sort(rng.uniform(0.1, 0.9, 9)):                                               # a second row further in
            b = lips[s][int(round(u * 17))] + chest.d((-s * 0.022, 0.035, 0))
            ln = rng.uniform(0.02, 0.045)
            way = unit(chest.d((-s * 1.0, -0.25, rng.uniform(-0.3, 0.3))))
            teeth.append(spike(b - way * 0.01, b + way * ln, 0.005 + 0.04 * ln))
    (sack_hi, sack_lo), seen = sack_head(head)
    eyes = [ball(seen[0], 0.0036, segs=12), ball(seen[1] - head.d((0, 0, 0.004)), 0.0052, segs=12)]   # two dim points, not a pair

    def mats(fit):
        maw = [(fit(chest((0, -0.1, z))), 0.105) for z in (-0.2, -0.1, 0.0, 0.1, 0.17)]
        slaver = [(fit(chest((0, -0.15, -0.3))), 0.07)]                       # only under the gash: on the belly it read as a codpiece
        ends = [(fit(V(arms[k][3]) + unit(V(arms[k][4])) * 0.18), 0.24) for k in arms] + [(fit(V(legs[k][4])), 0.22) for k in legs]
        return (skin_mat(name + '-skin', ((0.0026, 0.0042, 0.0058), (0.0075, 0.0118, 0.015), (0.017, 0.025, 0.031)), seed=4.0, livid=ends,
                         bone=(0.026, 0.036, 0.038), flesh=(0.014, 0.0013, 0.004), mouth=maw, wet=0.12, torn=0.12, fibre=0.7, veins=0.9, boils=1.3,
                         belly=(0.014, 0.022, 0.0235), drool=slaver, mottle=(0.0075, 0.0028, 0.0098),
                         gore=((0.0012, 0.0002, 0.0003), (0.012, 0.0014, 0.0018))),        # drowned blue-green, purple where the blood settled, crimson inside
                horn_mat(name + '-horn', mid=(0.05, 0.045, 0.034), tip=(0.15, 0.14, 0.115)), eye_mat(name + '-eye', (0.3, 0.37, 0.48)))
    # the rope it was hanged with, iron spikes somebody drove into it, and strings of flesh across the gash
    iron, rope, meat, gear = iron_mat(name + '-iron', 5.0), rope_mat(name + '-rope'), flesh_mat(name + '-meat'), []

    def wear(pair, mat, part='body'):
        pair[0].data.materials.append(mat)
        gear.append((pair[0], pair[1], part))
    nk = spline(np.array(neck), 9)
    wear([sack_hi, sack_lo], sack_mat(name + '-sack'))
    wear(ring(head((0, 0, -0.125)), head.d((0, 0, 1)), 0.08, 0.011, res=(40, 10), lres=(10, 4)), rope)
    knot = head((-0.06, 0.07, -0.125))                                    # behind the ear, so the cut end hangs down the back of the shoulder, not across the gash
    kn = [C.uvsphere('knot', 1.0, tuple(knot), (0.02, 0.02, 0.036), segs=sg, rings=rg) for sg, rg in ((16, 10), (6, 4))]
    for o in kn:
        C.apply_tf(o)
    wear(kn, rope)
    tail = [knot, knot + V((-0.03, 0.03, -0.12)), knot + V((-0.02, 0.07, -0.26)), knot + V((-0.05, 0.08, -0.4))]        # the cut end, short and crooked
    wear([tube(tail, [0.0095, 0.0095, 0.0095, 0.012], sides=12, ends=False)[0], C.sweep('lo-rope', [tuple(p) for p in tail], 0.0105, 5)], rope)
    P, N = co_get(skin), co_get(skin, 'normal')
    for q, tilt in ((chest((0.16, 0.0, 0.27)), (0.3, 0.0, 0.2)), (chest((-0.17, 0.02, 0.26)), (-0.2, -0.2, 0.3)), (chest((0.07, 0.1, 0.29)), (0.0, 0.3, 0.3)),
                    (chest((-0.13, -0.11, 0.2)), (-0.1, -0.5, 0.2)), (chest((0.19, -0.06, 0.12)), (0.5, -0.4, 0.0)), (chest((-0.03, 0.16, 0.12)), (0.0, 0.4, 0.1))):
        i = int(np.argmin(np.linalg.norm(P - V(q), axis=1)))
        wear(nail(P[i], N[i] + V(tilt), ln=rng.uniform(0.08, 0.12), sunk=0.035, w=rng.uniform(0.009, 0.012)), iron)
    for i, j in ((2, 4), (5, 3), (7, 9), (9, 8), (11, 13), (14, 12), (15, 15)):                   # strings across the gash
        a_, b_ = lips[-1][i], lips[1][j]
        mid_ = (a_ + b_) / 2 + chest.d((0, -0.012, -0.02)) * rng.uniform(0.5, 1.5)
        wear([tube([a_, mid_, b_], [0.006, 0.003, 0.006], sides=8, step=0.006, ends=False)[0], C.sweep('lo-string', [tuple(a_), tuple(mid_), tuple(b_)], 0.0045, 3)], meat)
    spine = [((0, 0.24, 0.98), 0.13), ((0, 0.17, 1.2), 0.16), (chest.o, 0.2), (neck[1], 0.06), (head.o, 0.11)]
    assemble(name, (0.98, 0.78, 1.97), skin, limbs, teeth, eyes, mats, 16300, spine, gear)


# ------------------------------------------------------------------ worker
def worker_mat(name, flesh=(), boots=(), cap=(), blood=(), seed=0.0):
    """Boiler suit of oily canvas; the spheres say where the body is bare skin, boot leather or
    the wool of the cap instead."""
    nb = C.NB(name)
    co = nb.co(1, loc=(seed, seed * 2, seed))
    n1, n2 = nb.noise(co, 9, 5, 0.6), nb.noise(co, 90, 4, 0.65)
    weave = nb.math('MULTIPLY', nb.wave(co, 420, 1.0, 'X'), nb.wave(co, 420, 1.0, 'Z'))
    col = nb.ramp(n1, [(0.3, (0.003, 0.007, 0.018)), (0.55, (0.0055, 0.014, 0.036)), (0.8, (0.01, 0.024, 0.06))])            # blue drill, strong enough to survive the warm light
    oil = nb.mr(nb.noise(nb.co(1, loc=(4, seed, 2)), 5, 4, 0.6), 0.56, 0.72, 0, 0.85)
    col = nb.mix(oil, col, (0.0015, 0.0014, 0.0013))                                          # oil and soot
    fold = nb.noise(nb.vadd(nb.co((9, 9, 34), loc=(seed, 0, 0)), nb.scale(nb.noise(co, 5, 3, 0.5, col=True), 2.0)), 1.0, 4, 0.6)
    z = nb.xyz()[2]
    col = nb.mix(nb.math('MULTIPLY', nb.mr(z, 0.5, 0.0, 0, 1), 0.7), col, (0.004, 0.0035, 0.003))    # mud to the knees
    h = nb.math('ADD', nb.math('MULTIPLY', weave, 0.0005), nb.math('MULTIPLY', nb.math('SUBTRACT', fold, 0.5), 0.006))
    r = nb.mixf(oil, nb.mr(n2, 0.3, 0.7, 0.85, 0.97), 0.5)
    if blood:                                                                                  # the wound he is holding
        bl = nb.math('MULTIPLY', spheres(nb, blood), nb.mr(nb.noise(co, 18, 4, 0.6), 0.25, 0.6, 0.4, 1))
        col = nb.mix(bl, col, (0.009, 0.0011, 0.0009))
        r = nb.mixf(bl, r, 0.3)
    if flesh:
        f = spheres(nb, flesh)
        skin = nb.ramp(n2, [(0.3, (0.026, 0.019, 0.015)), (0.55, (0.048, 0.037, 0.03)), (0.8, (0.075, 0.06, 0.05))])            # pale, bloodless
        skin = nb.mix(nb.mr(nb.noise(co, 14, 4, 0.6), 0.5, 0.68, 0, 0.8), skin, (0.006, 0.004, 0.003))          # grime
        col = nb.mix(f, col, skin)
        r = nb.mixf(f, r, 0.82)                         # matt: shiny skin reads as bronze
        h = nb.mixf(f, h, nb.math('MULTIPLY', n2, 0.0005))
    for pts, c_, rr in ((boots, (0.0028, 0.0022, 0.0018), 0.5), (cap, (0.0026, 0.0024, 0.0022), 0.95)):
        if pts:
            m_ = spheres(nb, pts)
            col = nb.mix(m_, col, c_)
            r = nb.mixf(m_, r, rr)
            h = nb.mixf(m_, h, nb.math('MULTIPLY', n2, 0.0006))
    return nb.finish(col, r, h, bump=1.2)


def worker(name='worker'):
    """The wounded maintenance man: boiler suit, flat cap, heavy boots; one leg bandaged and
    carried, his weight on a stick, the free hand pressed to his ribs, head down. Limbs are
    separate parts like the monsters'."""
    rng = np.random.default_rng(41)
    chest = Frame((0.02, 0.01, 1.22), pitch=12, yaw=-6, roll=-7)             # leaning on the stick
    head = Frame((0.045, -0.075, 1.6), pitch=20, yaw=8, roll=-5)
    SL, SR = chest((0.19, 0, 0.2)), chest((-0.19, 0, 0.2))
    # right hand on the stick, left hand on the ribs; left leg is the hurt one
    arms = {'arm-l': (1, SL, (0.25, 0.05, 1.16), (0.1, -0.13, 1.13), (-0.9, -0.3, -0.1), (0.0, 0.95, 0.0), 0.9),
            'arm-r': (-1, SR, (-0.27, 0.03, 1.14), (-0.27, -0.16, 0.93), (0.0, -0.95, -0.25), (0.0, -0.25, -0.97), 2.4)}     # fist closed on the knob of the stick
    legs = {'leg-l': (1, (0.1, 0.03, 0.93), (0.13, -0.14, 0.52), (0.12, 0.04, 0.15), (0.13, -0.07, 0.06), (0.2, -1, 0)),
            'leg-r': (-1, (-0.1, 0.03, 0.93), (-0.12, 0.0, 0.5), (-0.13, 0.07, 0.09), (-0.14, -0.05, 0.035), (-0.25, -1, 0))}
    limbs = {}
    for k, (s, Sh, E, W, hd, pn, curl) in arms.items():
        d = arm(s, Sh, E, W, V(hd), V(pn), (0.055, 0.052, 0.045, 0.046, 0.034), seed=31 + s, hand_scale=0.82, curl=curl, claw=0.003, reach=0.72, thick=1.75)
        d['cords'] = []                                                      # sleeves, not sinew
        limbs[k] = (d, V(Sh) + V((s * 0.02, 0, 0)), unit(V((s, 0, 0)) + 0.35 * unit(V(E) - V(Sh))), V(E), None)
    boots = []
    for k, (s, H, K, A, F, fd) in legs.items():
        d = leg(s, H, K, A, F, fd, (0.095, 0.085, 0.066, 0.064, 0.052, 0.05), seed=35 + s, foot_scale=1.0, toes=0)
        d['cords'] = []
        fw = unit((fd[0], fd[1], 0))
        d['fine'].append(tube([V(A) + Z * 0.02, V(F) + Z * 0.02, V(F) + fw * 0.1 + Z * 0.005], [0.055, 0.05, 0.04], flat=0.8))      # boot
        d['fine'].append(tube([V(A) - fw * 0.03 - Z * 0.07, V(F) + fw * 0.11 - Z * 0.022], [0.046, 0.042], flat=0.45))               # sole
        boots += [(V(F) + fw * 0.03, 0.13), (V(A), 0.09)]
        limbs[k] = (d, V(H) + unit(V(K) - V(H)) * 0.03, unit(V(K) - V(H)), V(K), (lambda c, s=s: c.x * s > 0.004))
    neck = [chest((0, 0.0, 0.26)), None, head((0, 0.035, -0.06))]
    neck[1] = (V(neck[0]) + V(neck[2])) / 2 + V((0, -0.008, 0))       # straight: a kink here shows as a lump beside the jaw
    core = [ball((0, 0.03, 0.96), 1, (0.165, 0.115, 0.12)),                                     # hips
            tube([(0, 0.03, 0.98), (0.01, 0.03, 1.08), chest((0, 0, -0.06))], [0.14, 0.118, 0.14], flat=0.78),    # belly, drawn in at the belt
            ball(chest((0, 0.012, 0.05)), 1, (0.165, 0.095, 0.2), chest.rot),                   # rib cage: deep, not round
            ball(chest((0, 0.03, 0.2)), 1, (0.2, 0.085, 0.07), chest.rot),                      # the yoke of the shoulders
            tube(neck, [0.05, 0.044, 0.044])]
    for s in (-1, 1):
        core.append(tube([head((s * 0.03, 0.06, -0.03)), chest((s * 0.07, 0.05, 0.27)), chest((s * 0.15, 0.03, 0.23))], [0.04, 0.045, 0.04]))     # the muscle from skull to shoulder
        core.append(tube([chest((0, 0.02, 0.27)), chest((s * 0.1, 0.02, 0.25)), chest((s * 0.185, 0.0, 0.215))], [0.05, 0.05, 0.05]))
    base = fuse([core] + [limbs[k][0]['core'] for k in limbs], 'base', 0.005, smooth=6)
    # the head: a real skull under the skin, a jaw hung on it, then flesh where a face has flesh
    skull, L = skull_clay(head, (0.95, 1.0, 1.08))          # a touch narrower than a bare skull: the flesh of the face makes up the width
    zb = L[:, 2].min()
    half = [(0.058, 0.012, -0.05), (0.055, 0.02, zb + 0.012), (0.046, -0.032, zb - 0.01), (0.03, -0.07, zb - 0.012)]
    jawp = half + [(0, -0.08, zb - 0.012)] + [(-x, y, z) for x, y, z in half[::-1]]
    mid = [skull, tube([head(q) for q in jawp], [0.012, 0.013, 0.012, 0.011, 0.011, 0.011, 0.012, 0.013, 0.012], sides=12, step=0.008),
           ball(head((0, -0.07, zb - 0.014)), 1, (0.02, 0.014, 0.013), head.rot),               # chin
           ball(head((0, -0.03, zb + 0.0)), 1, (0.045, 0.05, 0.02), head.rot),                  # floor of the mouth
           ball(head((0, 0.005, 0.078)), 1, (0.086, 0.098, 0.03), head.rot), ball(head((0, -0.095, 0.064)), 1, (0.06, 0.042, 0.01), head.rot)]   # cap and its peak, no wider than the head
    for s in (-1, 1):
        mid.append(ball(head((s * 0.05, -0.02, zb + 0.03)), 1, (0.02, 0.035, 0.035), head.rot))  # the muscle of the jaw
        mid.append(ball(head((s * 0.04, -0.046, -0.028)), 1, (0.02, 0.014, 0.024), head.rot))    # cheeks, hollow
        mid.append(ball(head((s * 0.03, -0.056, -0.001)), 0.0125, segs=14))                      # eyeballs, sunk under the brow
    base = fuse([base, mid], 'mid', 0.0035, smooth=4)
    fine = [limbs[k][0]['fine'] for k in limbs]
    fine.append(tube([head((0, -0.08, 0.01)), head((0, -0.092, -0.02)), head((0, -0.099, -0.034))], [0.007, 0.008, 0.0095], sides=12))    # nose
    for s in (-1, 1):
        fine.append(ball(head((s * 0.009, -0.091, -0.038)), 0.006, segs=10))                    # nostrils
        fine.append(ball(head((s * 0.07, 0.01, -0.015)), 1, (0.007, 0.016, 0.026), head.rot))   # ears
        fine.append(tube([head((s * 0.045, -0.078, 0.02)), head((s * 0.02, -0.086, 0.024))], 0.006, sides=8))       # brows
    fine.append(tube([head((-0.016, -0.081, zb + 0.002)), head((0, -0.087, zb + 0.001)), head((0.016, -0.081, zb + 0.002))], 0.0036, sides=8))     # lower lip, slack
    for z_ in (0.2, 0.12, 0.04, -0.04):                                                         # buttons down the front
        fine.append(ball(chest((0.0, -0.103 - 0.01 * (z_ < 0.1), z_)), 0.008, segs=10))
    skin = fuse([base, fine], 'hi-skin', 0.0024, smooth=2)
    dent(skin, head((0, -0.09, zb + 0.007)), 0.012, 0.003)                                      # the line of the mouth

    def creases(p, n):                                                                          # cloth bunched at the joints and waist
        x, y, z = p.T
        ph = 2 * np.pi * z / 0.045 + 3.0 * np.sin(9 * x + 1) + 2.5 * np.sin(8 * y)
        ph = ph + 2.5 * np.sin(31 * x) * np.sin(27 * y)                                         # broken up: even rings look like a tyre man
        return 0.004 * np.sin(ph) * (np.exp(-((z - 0.52) / 0.09) ** 2) + np.exp(-((z - 1.0) / 0.07) ** 2) + 0.6 * np.exp(-((z - 0.2) / 0.08) ** 2))
    push(skin, creases)
    C.displace(skin, 0.003, 14, 7)
    C.displace(skin, 0.0006, 90, 8)
    at = skin.data.attributes.new('bone', 'FLOAT', 'POINT')                                      # unused here, but the shared kit expects it
    eyes = [ball(head((s * 0.03, -0.0665, -0.001)), 0.0042, (1, 0.5, 0.55), head.rot, segs=12) for s in (-1, 1)]    # a dark slit between the lids
    # what he carries and wears: the stick, a belt, the bandage
    from props_g import wood_mat
    gear = []

    def wear(pair, mat, part='body'):
        pair[0].data.materials.append(mat)
        gear.append((pair[0], pair[1], part))
    Wr = V(arms['arm-r'][3])
    grip = Wr + unit(V(arms['arm-r'][4])) * 0.06
    top, foot_ = grip - Z * 0.035, V((grip[0] - 0.02, grip[1] - 0.06, 0.0))
    stick = [C.sweep('stick', [tuple(top), tuple(top * 0.5 + foot_ * 0.5 + V((0.006, 0, 0))), tuple(foot_)], lambda u: 0.021 - 0.005 * u, sd) for sd in (14, 6)]
    knob = [C.uvsphere('knob', 0.024, tuple(top), (1, 1, 0.8), segs=sg, rings=rg) for sg, rg in ((16, 10), (6, 4))]
    for o in knob:
        C.apply_tf(o)
    sh = C.join([stick[0], knob[0]], 'hi-stick')
    C.displace(sh, 0.001, 50, 3)
    sh.data.materials.append(wood_mat(name + '-stick', 3.0, grain=(1, 1, 0.05)))
    gear.append((sh, C.join([stick[1], knob[1]], 'lo-stick'), 'arm-r', 2))            # the stick goes with the hand
    wear(ring((0, 0.03, 1.03), Z, 0.152, 0.012, band=2.0, oval=0.82), cloth_mat(name + '-belt'))
    nb = C.NB(name + '-bandage')
    co = nb.co(1)
    b1 = nb.noise(co, 30, 4, 0.6)
    bcol = nb.ramp(b1, [(0.3, (0.035, 0.032, 0.026)), (0.55, (0.07, 0.065, 0.054)), (0.8, (0.11, 0.104, 0.088))])
    bcol = nb.mix(nb.mr(nb.noise(nb.co(1, loc=(2, 5, 1)), 9, 3, 0.5), 0.42, 0.56, 0, 1), bcol, (0.012, 0.0015, 0.001))        # soaked through
    band = nb.finish(bcol, 0.95, nb.math('MULTIPLY', nb.wave(co, 300, 1.0, 'Z'), 0.0006), bump=2.0)
    K_, A_ = V(legs['leg-l'][2]), V(legs['leg-l'][3])
    b0, b1 = K_ + (A_ - K_) * 0.2, K_ + (A_ - K_) * 0.66                                         # one flat wrap round the shin
    sleeve = [C.sweep('bandage', [tuple(b0 + (b1 - b0) * u) for u in np.linspace(0, 1, n_)], lambda u: 0.072 - 0.014 * u + 0.002 * math.sin(40 * u), sd)
              for n_, sd in ((30, 20), (3, 8))]
    C.displace(sleeve[0], 0.002, 40, 5)
    wear(sleeve, band, 'leg-l')

    def mats(fit):
        flesh = [(fit(head((0, 0.0, -0.03))), 0.135), (fit(V(arms['arm-l'][3]) + unit(V(arms['arm-l'][4])) * 0.07), 0.1), (fit(grip), 0.1)]
        cap_ = [(fit(head((0, -0.02, 0.1))), 0.11)]
        wound = [(fit(V(arms['arm-l'][3]) + V((0.0, 0.02, -0.04))), 0.16), (fit(V(arms['arm-l'][3]) + V((0.03, 0.0, -0.17))), 0.12),
                 (fit(V(legs['leg-l'][1]) + V((0.03, -0.06, -0.08))), 0.1)]                        # soaked down the side to the hip
        return (worker_mat(name + '-suit', flesh, [(fit(p), r) for p, r in boots], cap_, wound, seed=3.0),
                horn_mat(name + '-nail', root=(0.012, 0.008, 0.006), mid=(0.02, 0.014, 0.01), tip=(0.03, 0.022, 0.016)), eye_mat(name + '-eye', (0.012, 0.012, 0.012)))
    spine = [((0, 0.03, 0.96), 0.13), ((0.01, 0.03, 1.1), 0.13), (chest.o, 0.17), (neck[1], 0.05), (head.o, 0.1)]
    assemble(name, (0.62, 0.46, 1.72), skin, limbs, [], eyes, mats, 14500, spine, gear)


# ------------------------------------------------------------------ keeper (power plant)
def suit_mat(name, pal, growth=(), rubber=(), rips=(), seed=0.0, glowcol=(0.45, 1.0, 0.22)):
    """A rubberised protective suit gone hard and filthy; where the spheres `growth` are it has
    burst over swollen flesh with veins that glow; `rubber` spheres are black gloves and boots;
    `rips` are tears with dark burnt flesh inside."""
    nb = C.NB(name)
    co = nb.co(1, loc=(seed, seed * 2, seed))
    n1, n2 = nb.noise(co, 7, 5, 0.6), nb.noise(co, 90, 4, 0.65)
    col = nb.ramp(n1, [(0.3, pal[0]), (0.55, pal[1]), (0.8, pal[2])])
    stain = nb.mr(nb.noise(nb.co(1, loc=(4, seed, 2)), 4.5, 4, 0.6), 0.5, 0.68, 0, 0.9)          # oil, soot, old water
    col = nb.mix(stain, col, (0.0018, 0.0017, 0.0014))
    z = nb.xyz()[2]
    col = nb.mix(nb.math('MULTIPLY', nb.mr(z, 0.6, 0.0, 0, 1), 0.7), col, (0.003, 0.0028, 0.0022))      # filth to the knees
    craze = nb.math('MULTIPLY', nb.mr(nb.voronoi(nb.vadd(co, nb.scale(nb.noise(co, 20, 2, 0.5, col=True), 0.03)), 70, 'DISTANCE_TO_EDGE'), 0.0, 0.03, 1, 0),
                    nb.mr(nb.noise(co, 5, 3, 0.5), 0.45, 0.62, 0, 1))                             # perished rubber, cracked
    col = nb.mix(nb.math('MULTIPLY', craze, 0.8), col, (0.001, 0.001, 0.0008))
    fold = nb.noise(nb.vadd(nb.co((9, 9, 30), loc=(seed, 0, 0)), nb.scale(nb.noise(co, 5, 3, 0.5, col=True), 2.0)), 1.0, 4, 0.6)
    h = nb.math('ADD', nb.math('MULTIPLY', nb.math('SUBTRACT', fold, 0.5), 0.007), nb.math('MULTIPLY', craze, -0.0012))
    r = nb.mixf(stain, nb.mr(n2, 0.3, 0.7, 0.8, 0.94), 0.62)          # dull: at 0.5 the suit shone like bronze
    glow = None
    if rubber:
        rb = spheres(nb, rubber)
        col = nb.mix(rb, col, nb.scale((0.0011, 0.0011, 0.0012), nb.mr(n2, 0.2, 0.8, 0.7, 1.4)))
        r = nb.mixf(rb, r, 0.5)                         # 0.42 read as chrome, 0.8 as tan cloth
    if rips:
        rp = nb.math('MULTIPLY', spheres(nb, rips), nb.mr(nb.noise(nb.co(1, loc=(1, 3, seed)), 16, 4, 0.6), 0.35, 0.5, 0, 1))
        col = nb.mix(rp, col, nb.mix(nb.mr(n2, 0.3, 0.7, 0, 1), (0.0012, 0.0005, 0.0004), (0.012, 0.003, 0.002)))
        h = nb.math('ADD', h, nb.math('MULTIPLY', rp, -0.003))
        r = nb.mixf(rp, r, 0.35)
    if growth:
        g = spheres(nb, growth)
        warp = nb.vadd(co, nb.scale(nb.noise(co, 5, 3, 0.5, col=True), 0.22))                      # well warped, or the veins make a football
        vein = nb.mr(nb.voronoi(warp, 24, 'DISTANCE_TO_EDGE'), 0.0, 0.022, 1, 0)
        boil = nb.math('POWER', nb.mr(nb.voronoi(co, 34, 'F1'), 0.0, 0.34, 1, 0), 2.0)
        flesh = nb.ramp(n2, [(0.3, (0.006, 0.0025, 0.002)), (0.55, (0.02, 0.008, 0.006)), (0.8, (0.045, 0.022, 0.014))])      # scalded, yellowing
        flesh = nb.mix(nb.math('MULTIPLY', boil, 0.6), flesh, (0.05, 0.04, 0.012))
        flesh = nb.mix(vein, flesh, (0.01, 0.03, 0.004))
        col = nb.mix(g, col, flesh)
        r = nb.mixf(g, r, 0.3)
        h = nb.math('ADD', h, nb.math('MULTIPLY', g, nb.math('ADD', nb.math('MULTIPLY', boil, 0.004), nb.math('MULTIPLY', vein, 0.0012))))
        pulse = nb.mr(nb.noise(nb.co(1, loc=(seed, 5, 9)), 6, 3, 0.5), 0.35, 0.65, 0.05, 1.0)
        glow = nb.scale(glowcol, nb.math('MULTIPLY', nb.math('MULTIPLY', g, vein), pulse))            # the veins glow, unevenly
    return nb.finish(col, r, h, bump=1.4, glow=glow) if glow is not None else nb.finish(col, r, h, bump=1.4)


def lens_mat(name, glow):
    """A mask lens lit from behind: fogged and dirty, brightest off-centre, never an even disc."""
    nb = C.NB(name)
    co = nb.co(1)
    fog = nb.mr(nb.noise(co, 55, 4, 0.6), 0.3, 0.7, 0.12, 1.0)
    smear = nb.mr(nb.noise(nb.co((90, 90, 12)), 1.0, 3, 0.6), 0.4, 0.65, 0.45, 1.0)
    lit = nb.math('ADD', 0.45, nb.math('MULTIPLY', nb.math('MULTIPLY', fog, smear), 0.55))        # never below half: the lenses are how he is found in the dark
    return nb.finish(nb.scale(tuple(v * 0.03 for v in glow), lit), 0.2, None, glow=nb.scale(glow, lit))


def rubber_mat(name):
    nb = C.NB(name)
    n = nb.noise(nb.co(1), 60, 4, 0.6)
    return nb.finish(nb.scale((0.0014, 0.0014, 0.0016), nb.mr(n, 0.2, 0.8, 0.6, 1.5)), nb.mr(n, 0.3, 0.7, 0.5, 0.65), nb.math('MULTIPLY', n, 0.0004))


def keeper(name='keeper'):
    """The plant's monster: the last man of the last shift, still in his protective suit. A hooded
    head behind a gas mask with two glowing lenses, a ribbed hose from the mask to a filter box on
    his chest; the suit has split over one shoulder and down the back where the flesh has swollen
    into growths with glowing veins. He stoops, reaches with the left hand and drags a length of
    flanged pipe in the right. Limbs are jointed like the other figures'."""
    rng = np.random.default_rng(53)
    chest = Frame((0.0, 0.07, 1.3), pitch=24, yaw=5, roll=0)
    head = Frame((0.03, -0.27, 1.6), pitch=30, yaw=-12, roll=-16)      # thrust forward and down, cocked
    SL, SR = chest((0.25, 0, 0.27)), chest((-0.24, 0, 0.16))             # the shoulder with the growth rides high
    arms = {'arm-l': (1, SL, (0.43, 0.07, 1.16), (0.41, -0.1, 0.88), (-0.05, -0.3, -0.95), (0.0, 0.95, -0.3), 1.7),      # hanging, the fingers hooked
            'arm-r': (-1, SR, (-0.41, 0.12, 1.12), (-0.43, 0.0, 0.8), (0.0, -0.25, -0.97), (1.0, 0.0, 0.0), 2.3)}
    legs = {'leg-l': (1, (0.13, 0.09, 0.95), (0.17, -0.08, 0.52), (0.17, 0.06, 0.16), (0.18, -0.02, 0.07), (0.2, -1, 0)),
            'leg-r': (-1, (-0.13, 0.09, 0.95), (-0.17, 0.04, 0.5), (-0.18, 0.17, 0.16), (-0.19, 0.09, 0.07), (-0.3, -1, 0))}
    limbs, gloves, boots = {}, [], []
    for k, (s, Sh, E, W, hd, pn, curl) in arms.items():
        d = arm(s, Sh, E, W, V(hd), V(pn), (0.09, 0.082, 0.064, 0.07, 0.052), seed=61 + s, hand_scale=1.2, curl=curl, claw=0.003, reach=0.62, thick=2.3)
        d['cords'] = []
        d['core'] = [tube([V(Sh), V(E)], [0.105, 0.092]), tube([V(E), V(W)], [0.092, 0.074])]      # a sleeve: no shoulder ball, no muscle
        d['mid'] = []
        d['fine'].append(tube([V(W) - unit(V(W) - V(E)) * 0.1, V(W) - unit(V(W) - V(E)) * 0.04], [0.058, 0.064], sides=14))      # the cuff of the gauntlet
        gloves.append((V(W) + unit(V(hd)) * 0.1, 0.19))
        limbs[k] = (d, V(Sh) + V((s * 0.02, 0, 0)), unit(V((s, 0, 0)) + 0.35 * unit(V(E) - V(Sh))), V(E), None)
    for k, (s, H, K, A, F, fd) in legs.items():
        d = leg(s, H, K, A, F, fd, (0.125, 0.112, 0.088, 0.092, 0.07, 0.066), seed=65 + s, foot_scale=1.25, toes=0)
        d['cords'] = []
        d['core'] = [tube([V(H), V(K)], [0.14, 0.122]), tube([V(K), V(A)], [0.122, 0.1])]          # a trouser leg
        d['mid'] = []
        fw = unit((fd[0], fd[1], 0))
        heel, toe = V((A[0], A[1], 0.0)) - fw * 0.05, V((F[0], F[1], 0.0)) + fw * 0.17
        d['fine'] = [tube([V(A), heel * 0.5 + toe * 0.5 + Z * 0.09, toe + Z * 0.055], [0.078, 0.07, 0.056], flat=0.85),            # boot, flat on the floor
                     tube([heel + Z * 0.03, toe + Z * 0.03], [0.064, 0.06], flat=0.5)]                                        # sole
        d['fine'].append(tube([V(K) * 0.45 + V(A) * 0.55, V(K) * 0.4 + V(A) * 0.6], [0.098, 0.1], sides=14))                          # the top of the boot
        boots += [(V(F) + fw * 0.08, 0.2), (V(A), 0.14), (V(K) * 0.25 + V(A) * 0.75, 0.13)]
        limbs[k] = (d, V(H) + unit(V(K) - V(H)) * 0.03, unit(V(K) - V(H)), V(K), (lambda c, s=s: c.x * s > 0.004))
    neck = [chest((0, 0.0, 0.3)), None, head((0, 0.04, -0.07))]
    neck[1] = (V(neck[0]) + V(neck[2])) / 2
    core = [tube([(0, 0.09, 0.9), (0, 0.09, 1.05), chest((0, 0.0, -0.04)), chest((0, 0.02, 0.16))], [0.2, 0.225, 0.235, 0.215], flat=0.8),       # the suit: one bag, no waist
            tube([SL, chest((0, 0.04, 0.3)), SR], [0.1, 0.12, 0.1], flat=0.9),                  # the yoke, slumped to one side
            tube(neck, [0.1, 0.092, 0.09]),                                                     # the hood's drape over the neck
            ball(head((0, 0.012, 0.0)), 1, (0.118, 0.135, 0.14), head.rot),                     # hood
            ball(head((0, -0.085, -0.02)), 1, (0.09, 0.055, 0.1), head.rot)]                    # face piece of the mask
    base = fuse([core] + [limbs[k][0]['core'] for k in limbs], 'base', 0.005, smooth=6)
    # the growths: his left shoulder, the back of the neck, down the spine
    lumps = [(chest((0.17, 0.11, 0.27)), 0.125), (chest((0.04, 0.16, 0.31)), 0.105), (chest((0.26, 0.06, 0.34)), 0.085), (chest((0.11, 0.1, 0.42)), 0.075),
             (head((0.1, 0.09, -0.03)), 0.065), (chest((-0.04, 0.17, 0.1)), 0.08), (chest((0.3, 0.02, 0.2)), 0.07),
             (chest((0.15, -0.09, 0.3)), 0.085), (head((0.115, -0.01, 0.03)), 0.062), (head((0.1, -0.07, -0.08)), 0.048), (chest((0.26, -0.06, 0.2)), 0.06)]
    mid = [limbs[k][0]['mid'] for k in limbs] + [ball(c, r, segs=20) for c, r in lumps]
    for i in range(16):                                                                         # and the boils on them
        c, r = lumps[int(rng.integers(0, len(lumps)))]
        dv = unit(rng.normal(0, 1, 3) + np.array((0.3, 0.6, 0.5)))
        mid.append(ball(V(c) + dv * r * 0.95, rng.uniform(0.02, 0.045), segs=12))
    base = fuse([base, mid], 'mid', 0.0035, smooth=4)
    fine = [limbs[k][0]['fine'] for k in limbs]
    fine.append(tube([chest((0.02, -0.14, 0.26)), chest((0.01, -0.155, 0.1)), chest((0.0, -0.16, -0.1))], 0.011, sides=10, ends=False))     # the suit's front flap
    for s_ in (-1, 1):                                                                          # housings for the lenses, part of the mask itself
        fine.append(ball(head((s_ * 0.056, -0.126, 0.015)), 1, (0.027, 0.02, 0.027), head.rot, segs=20))
    skin = fuse([base, fine], 'hi-skin', 0.0024, smooth=2)

    def creases(p, n):
        x, y, z = p.T
        out = np.zeros(len(p))
        for jt, ax_ in joints:                                                                   # deep folds across the limb at each joint
            w = p - jt
            ph = (w @ ax_) * 2 * np.pi / 0.05 + 3.0 * np.sin(23 * x + 3 * y) + 2.0 * np.sin(31 * y + 1.0)
            out += 0.0065 * np.sin(ph) * np.exp(-(np.linalg.norm(w, axis=1) / 0.095) ** 2)
        ph = 2 * np.pi * z / 0.11 + 5.0 * np.sin(8 * x + 1) + 4.0 * np.sin(7 * y) + 3.5 * np.sin(29 * x) * np.sin(25 * y)
        return out + 0.004 * np.sin(ph) * C.sstep(0.85, 1.0, z) * C.sstep(1.45, 1.3, z)          # and slack round the body
    joints = [(V(arms[k][2]), unit(V(arms[k][3]) - V(arms[k][1]))) for k in arms] + [(V(legs[k][2]), unit(V(legs[k][3]) - V(legs[k][1]))) for k in legs]
    joints += [(V((s_ * 0.13, 0.09, 0.93)), Z) for s_ in (-1, 1)] + [(V(arms[k][3]) - unit(V(arms[k][3]) - V(arms[k][2])) * 0.08, unit(V(arms[k][3]) - V(arms[k][2]))) for k in arms]
    push(skin, creases)
    C.displace(skin, 0.004, 12, 7)
    C.displace(skin, 0.0007, 90, 8)
    skin.data.attributes.new('bone', 'FLOAT', 'POINT')
    lens = [head((s_ * 0.056, -0.143, 0.015)) for s_ in (-1, 1)]                                # on the housings: within 6 mm of the skin, or the bake misses them
    eyes = [ball(lens[1], 0.018, (1, 0.22, 1), head.rot, segs=20)]                              # one lens still lit; the other is dead                      # the lenses: the only light he gives off besides the veins
    # the mask's fittings, the hose and filter, the pipe
    iron, rub, gear = iron_mat(name + '-iron', 7.0, rust=0.35), rubber_mat(name + '-rubber'), []          # mostly dark steel: rustier, the canister and box read as bright tin

    def wear(pair, mat, part='body', seg=None):
        pair[0].data.materials.append(mat)
        gear.append((pair[0], pair[1], part) if seg is None else (pair[0], pair[1], part, seg))
    fwd = head.d((0, -1, 0))
    for p in lens:
        wear(ring(p + fwd * 0.004, fwd, 0.021, 0.006, res=(32, 8), lres=(12, 4)), iron)
    dead = [ball(lens[0], 0.018, (1, 0.22, 1), head.rot, segs=sg) for sg in (20, 8)]           # cracked and dark
    nbd = C.NB(name + '-deadlens')
    wear(dead, nbd.finish((0.0011, 0.0011, 0.001), 0.1, None))                                   # glossy: matt black reads tan under the game's light
    can0, can1 = head((0.03, -0.12, -0.075)), head((0.115, -0.165, -0.13))                    # hung to one side of the snout
    wear([C.sweep('can', [tuple(can0), tuple(can1)], 0.037, sd) for sd in (24, 8)], iron)       # filter canister, hung to the side of the snout
    wear(ring(can1 - unit(can1 - can0) * 0.01, can1 - can0, 0.038, 0.006, res=(24, 6), lres=(10, 4)), iron)
    box_c = chest((-0.07, -0.19, 0.0))
    hose = [head((-0.02, -0.13, -0.09)), head((-0.07, -0.2, -0.2)), chest((-0.25, -0.28, 0.1)), chest((-0.24, -0.23, -0.03)), chest((-0.14, -0.2, -0.01))]      # from the snout, a slack loop into the side of the filter
    hp = spline(np.array(hose), 160)                                                            # fine enough to carry the ribs
    wear([C.sweep('hose', [tuple(q) for q in hp], lambda u: 0.014 + 0.0032 * math.sin(2 * math.pi * 38 * u), 12), C.sweep('lo-hose', [tuple(q) for q in hp[::16]] + [tuple(hp[-1])], 0.0165, 6)], rub)
    bx = [C.box('filter', (0.13, 0.07, 0.12), tuple(box_c), tuple(chest.rot)) for _ in range(2)]
    C.bevel(bx[0], 0.008, 3, 40)
    ribs = [C.box('rib', (0.095, 0.01, 0.011), tuple(chest((-0.07, -0.226, dz))), tuple(chest.rot)) for dz in (-0.036, -0.012, 0.012, 0.036)]      # the grille
    for o in ribs:
        C.bevel(o, 0.003, 2, 40)
    bx[0] = C.join([bx[0]] + ribs, 'hi-filter')
    wear(bx, iron)
    for dz in (0.06, -0.06):                                                                    # straps of the filter box round the body
        wear(ring(chest((0, 0.0, dz)), chest.d((0, 0, 1)), 0.25, 0.008, band=2.6, oval=0.82, res=(48, 6), lres=(20, 4)), rub)
    nb = C.NB(name + '-band')
    bn = nb.noise(nb.co(1), 40, 4, 0.6)
    yel = nb.mix(nb.mr(nb.noise(nb.co(1), 9, 3, 0.5), 0.45, 0.62, 0, 0.9), nb.ramp(bn, [(0.3, (0.03, 0.02, 0.002)), (0.6, (0.065, 0.043, 0.004)), (0.85, (0.1, 0.07, 0.008))]), (0.004, 0.0035, 0.002))
    band = nb.finish(yel, 0.85, nb.math('MULTIPLY', bn, 0.0008), bump=1.5)
    Sr_, Er_ = V(arms['arm-r'][1]), V(arms['arm-r'][2])
    wear(ring(Sr_ * 0.45 + Er_ * 0.55, Er_ - Sr_, 0.112, 0.01, band=4.0, res=(32, 6), lres=(14, 4)), band, 'arm-r', 0)
    tape = cloth_mat(name + '-tape', 5.0)
    for k in arms:
        Ek, Wk = V(arms[k][2]), V(arms[k][3])
        wear(ring(Wk - unit(Wk - Ek) * 0.07, Wk - Ek, 0.087, 0.009, band=3.0, res=(28, 6), lres=(12, 4)), tape, k, 1)
    for k in legs:
        Kk, Ak = V(legs[k][2]), V(legs[k][3])
        wear(ring(Kk * 0.42 + Ak * 0.58, Ak - Kk, 0.124, 0.01, band=3.0, res=(28, 6), lres=(14, 4)), tape, k, 1)
    wear(ring((0, 0.09, 1.0), Z, 0.238, 0.014, band=2.2, oval=0.82, res=(48, 6), lres=(20, 4)), rub)
    Wr, hd_r = V(arms['arm-r'][3]), unit(V(arms['arm-r'][4]))
    grip = Wr + hd_r * 0.09
    pd = unit(V((0.06, 0.72, -0.69)))                                                           # the pipe, trailed behind him
    p0, p1 = grip - pd * 0.2, grip + pd * 0.78
    pipe = [C.sweep('pipe', [tuple(p0), tuple(p1)], 0.026, sd) for sd in (20, 8)]
    fl = ring(p1 - pd * 0.012, pd, 0.045, 0.02, res=(24, 8), lres=(8, 3))
    ph_ = C.join([pipe[0], fl[0]], 'hi-pipe')
    ph_.data.materials.append(iron_mat(name + '-pipe', 3.0, rust=0.9))
    gear.append((ph_, C.join([pipe[1], fl[1]], 'lo-pipe'), 'arm-r', 2))

    def mats(fit):
        grow = [(fit(c), r * 1.2) for c, r in lumps]
        rub_ = [(fit(p), r) for p, r in gloves + boots] + [(fit(head((0, -0.105, -0.02))), 0.092)]      # and the face piece of the mask
        rips = [(fit(V(legs['leg-r'][2]) + V((-0.03, -0.08, 0.12))), 0.1), (fit(V(arms['arm-l'][2]) + V((0.02, -0.05, -0.02))), 0.08), (fit(chest((-0.16, -0.12, -0.02))), 0.09)]
        return (suit_mat(name + '-suit', ((0.002, 0.0025, 0.0015), (0.005, 0.0062, 0.0038), (0.0105, 0.0125, 0.0078)), grow, rub_, rips, seed=5.0),
                horn_mat(name + '-nail', root=(0.002, 0.002, 0.002), mid=(0.004, 0.004, 0.004), tip=(0.008, 0.008, 0.008), gloss=0.5),
                lens_mat(name + '-eye', (0.42, 0.62, 0.1)))
    spine = [((0, 0.09, 0.99), 0.17), ((0, 0.08, 1.14), 0.18), (chest.o, 0.23), (neck[1], 0.09), (head.o, 0.14)]
    assemble(name, (0.95, 0.78, 1.96), skin, limbs, [], eyes, mats, 14800, spine, gear)


BUILD = {'hunter': hunter, 'lurker': lurker, 'worker': worker, 'keeper': keeper}

if __name__ == '__main__':
    for nm in C.arg():
        C.reset()
        BUILD[nm]()
