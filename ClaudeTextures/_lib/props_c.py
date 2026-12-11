"""Carpentry: tables, chair, crate, wardrobes.
Usage: blender -b --python props_c.py -- castle-table|crypt-table|castle-chair|under-box|crypt-wardrobe|wardrobe"""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import bpy
import ctlib as C

OAK = ((0.004, 0.003, 0.0022), (0.0115, 0.0082, 0.0058), (0.024, 0.018, 0.0125))       # dark brown oak
WALNUT = ((0.003, 0.0022, 0.0018), (0.009, 0.006, 0.0045), (0.019, 0.013, 0.0095))    # darker, redder
GREY = ((0.0045, 0.004, 0.0034), (0.0125, 0.011, 0.0092), (0.026, 0.023, 0.0195))     # weathered grey-brown


class Joinery:
    """Furniture from boards. Every board is a box: bevelled, bowed and worn in the high-poly, a
    chamfered box in the game mesh. Boards are grouped by their long axis so the grain runs along
    them. Iron fittings and pegs are high-poly only unless lo=True (they bake into the wood)."""

    def __init__(self, name, seed=1, wood=OAK, bare=(0.036, 0.029, 0.021)):
        self.name, self.seed, self.wood, self.bare = name, seed, wood, bare
        self.rng = np.random.default_rng(seed)
        self.hi = {'x': [], 'y': [], 'z': []}
        self.iron, self.lo, self.other = [], [], []

    def board(self, size, loc, rot=(0, 0, 0), axis=None, part=0, lo=True, chamfer=0.004, jitter=0.0015):
        ax = axis or 'xyz'[int(np.argmax(size))]
        j = self.rng.uniform(-jitter, jitter, 3)
        h = C.box('b', size, tuple(np.array(loc) + j), rot)
        C.tag(h, self.rng.random())
        self.hi[ax].append(h)
        if lo:
            l = C.box('l', size, tuple(np.array(loc) + j), rot)
            if chamfer:
                C.bevel(l, min(chamfer, min(size) * 0.3), 1, 40)
            C.part_id(l, part)
            self.lo.append(l)

    def low_box(self, size, loc, rot=(0, 0, 0), part=0, chamfer=0.004):
        l = C.box('l', size, loc, rot)
        if chamfer:
            C.bevel(l, min(chamfer, min(size) * 0.3), 1, 40)
        C.part_id(l, part)
        self.lo.append(l)

    def low_obj(self, ob, part=0):
        C.part_id(ob, part)
        self.lo.append(ob)

    def plate(self, size, loc, rot=(0, 0, 0), lo=False, part=0):
        h = C.box('fe', size, loc, rot)
        C.bevel(h, min(size) * 0.3, 2, 40)
        self.iron.append(h)
        if lo:
            self.low_box(size, loc, rot, part, chamfer=0)

    def stud(self, loc, normal, r=0.0055, iron=True):
        """Nail head (iron) or peg end (wood) standing a little proud of the surface."""
        s = C.uvsphere('stud', r, loc, segs=12, rings=8)
        n = np.abs(np.array(normal))
        s.scale = tuple(np.where(n > 0.5, 0.45, 1.0))
        C.apply_tf(s)
        if iron:
            self.iron.append(s)
        else:
            C.tag(s, self.rng.random())
            self.hi['xyz'[int(np.argmax(n))]].append(s)

    def wood_mat(self, ax):
        nb = C.NB(f'{self.name}-wood-{ax}')
        grain = {'x': (0.05, 1, 1), 'y': (1, 0.05, 1), 'z': (1, 1, 0.05)}[ax]
        col, r, h = C.wood_s(nb, *self.wood, grain=grain, gscale=62, var=0.6, seed=self.seed, rough=(0.8, 0.96))
        co = nb.co(1)
        z = nb.xyz()[2]
        pt = nb.n('ShaderNodeNewGeometry').outputs['Pointiness']
        n1 = nb.noise(co, 30, 4, 0.6)
        edge = nb.math('MULTIPLY', nb.mr(pt, 0.515, 0.6, 0, 1), nb.mr(n1, 0.3, 0.7, 0.2, 1))     # rubbed bare
        col = nb.mix(nb.math('MULTIPLY', edge, 0.6), col, self.bare)
        cav = nb.mr(pt, 0.485, 0.4, 0, 1)
        col = nb.mix(nb.math('MULTIPLY', cav, 0.7), col, (0.004, 0.003, 0.002))
        stain = nb.mr(nb.noise(co, 5, 4, 0.6), 0.52, 0.72, 0, 0.55)                               # old spills, damp
        col = nb.mix(stain, col, (0.006, 0.005, 0.004))
        up = nb.n('ShaderNodeSeparateXYZ', Vector=nb.n('ShaderNodeNewGeometry').outputs['Normal']).outputs['Z']
        dust = nb.math('MULTIPLY', nb.mr(up, 0.5, 0.95, 0, 1), nb.mr(nb.noise(co, 9, 4, 0.6), 0.3, 0.7, 0.25, 0.6))   # dust on tops
        col = nb.mix(dust, col, (0.03, 0.027, 0.022))
        dirt = nb.math('MULTIPLY', nb.mr(z, 0.0, 0.3, 1, 0, 'SMOOTHSTEP'), nb.mr(n1, 0.2, 0.6, 0.55, 1))   # damp and dirt from the floor
        col = nb.mix(nb.math('MULTIPLY', dirt, 0.92), col, (0.0035, 0.003, 0.0025))
        r = nb.mixf(edge, r, 0.7)
        return nb.finish(col, r, h, bump=3.0)

    def finish(self, extra_hi=(), **kw):
        his = []
        for ax, obs in self.hi.items():
            if not obs:
                continue
            ob = C.join(obs, 'hi-wood-' + ax)
            C.bevel(ob, 0.003, 3, 40)
            C.mod(ob, 'SUBSURF', subdivision_type='SIMPLE', levels=3)
            C.displace(ob, 0.0011, 11, self.seed)
            C.displace(ob, 0.0004, 60, self.seed + 3)
            C.smooth(ob, 50)
            ob.data.materials.append(self.wood_mat(ax))
            his.append(ob)
        if self.iron:
            fe = C.join(self.iron, 'hi-iron')
            C.mod(fe, 'SUBSURF', subdivision_type='SIMPLE', levels=2)
            C.displace(fe, 0.0005, 40, self.seed + 1)
            C.smooth(fe, 50)
            nb = C.NB(self.name + '-iron')
            col, r, h = C.iron_s(nb, base=(0.006, 0.006, 0.0065), rust=(0.016, 0.008, 0.0045), rust_amt=0.45, seed=self.seed)
            fe.data.materials.append(nb.finish(col, r, h, bump=1.5))
            his.append(fe)
        his += list(extra_hi)
        low = C.join(self.lo, self.name)
        kw.setdefault('cage', 0.008)
        kw.setdefault('ray', 0.02)
        kw.setdefault('ao_dist', 0.25)
        return C.finish_prop(self.name, his, low, uv='smart', sharp=40, fix=False, **kw)


# ------------------------------------------------------------------ tables
def castle_table(name='castle-table'):
    """Pegged oak side table: three-plank top, square legs, aprons and an H-stretcher."""
    W, D, H, t = 0.68, 0.57, 0.74, 0.034
    j = Joinery(name, seed=3)
    rng = j.rng
    y = -D / 2
    for dy in (0.185, 0.2, 0.185):                      # top planks, slightly uneven
        j.board((W - rng.uniform(0, 0.008), dy - 0.002, t), (rng.uniform(-0.003, 0.003), y + dy / 2, H - t / 2 + rng.uniform(-0.0015, 0.0015)))
        y += dy
    lx, ly, ls = W / 2 - 0.055, D / 2 - 0.055, 0.058
    for sx in (-1, 1):
        for sy in (-1, 1):
            j.board((ls, ls, H - t), (sx * lx, sy * ly, (H - t) / 2))
            for dz in (0.025, 0.07):                     # peg ends where the aprons are pinned
                j.stud((sx * (lx + ls / 2), sy * ly, H - t - dz), (1, 0, 0), 0.0065, iron=False)
                j.stud((sx * lx, sy * (ly + ls / 2), H - t - dz), (0, 1, 0), 0.0065, iron=False)
    az = H - t - 0.0475
    for sy in (-1, 1):
        j.board((2 * lx - ls + 0.01, 0.024, 0.095), (0, sy * ly, az))
    for sx in (-1, 1):
        j.board((0.024, 2 * ly - ls + 0.01, 0.095), (sx * lx, 0, az))
        j.board((0.03, 2 * ly - ls + 0.01, 0.045), (sx * lx, 0, 0.14))
    j.board((2 * lx + 0.01, 0.045, 0.03), (0, 0, 0.14))
    j.finish()


def crypt_table(name='crypt-table'):
    """Rough dungeon table: two wide planks on slab ends, a through-stretcher held by wedges."""
    W, D, H, t = 0.62, 0.55, 0.68, 0.04
    j = Joinery(name, seed=8, wood=GREY, bare=(0.034, 0.03, 0.025))
    rng = j.rng
    for sy, dy in ((-1, 0.268), (1, 0.272)):
        j.board((W - rng.uniform(0, 0.012), dy, t), (rng.uniform(-0.004, 0.004), sy * (D / 4), H - t / 2), rot=(0, 0, rng.uniform(-0.01, 0.01)),
                axis='x')
    ex = W / 2 - 0.085
    for sx in (-1, 1):
        j.board((0.042, D - 0.1, H - t - 0.05), (sx * ex, 0, 0.05 + (H - t - 0.05) / 2), axis='z')      # slab end
        j.board((0.075, D - 0.03, 0.05), (sx * ex, 0, 0.025), axis='y')                                   # sledge foot
        j.board((0.06, D - 0.14, 0.035), (sx * ex, 0, H - t - 0.0175), axis='y')                          # batten under the top
        j.board((0.016, 0.03, 0.085), (sx * (ex + 0.045), 0, 0.3), rot=(0, sx * 0.14, 0), axis='z')       # wedge
    j.board((W - 0.02, 0.036, 0.1), (0, 0, 0.29), axis='x')                                               # stretcher
    for sx in (-1, 1):
        for sy in (-1, 1):
            j.stud((sx * ex, sy * (D / 4), H + 0.0005), (0, 0, 1), 0.006)
            j.stud((sx * ex, sy * (D / 4 + 0.07), H + 0.0005), (0, 0, 1), 0.006)
    j.finish()


def castle_chair(name='castle-chair'):
    """Plain high-backed oak chair: square posts, plank seat, slatted back, low stretchers."""
    W, D, H, sh = 0.49, 0.49, 0.94, 0.455
    j = Joinery(name, seed=5, wood=((0.0045, 0.003, 0.002), (0.013, 0.0085, 0.0055), (0.027, 0.019, 0.012)))
    rng = j.rng
    p = 0.046
    px, py = W / 2 - p / 2 - 0.004, D / 2 - p / 2 - 0.004
    for sx in (-1, 1):
        j.board((p, p, sh - 0.024), (sx * px, -py, (sh - 0.024) / 2))             # front legs
        j.board((p, p, H), (sx * px, py, H / 2))                                   # back posts
        j.board((0.022, 2 * py - p + 0.01, 0.06), (sx * px, 0, sh - 0.056))        # side seat rails
        j.board((0.022, 2 * py - p + 0.01, 0.032), (sx * px, 0, 0.17))             # side stretchers
        for sy in (-1, 1):
            j.stud((sx * (px + p / 2), sy * py, sh - 0.056), (1, 0, 0), 0.006, iron=False)
    for sy in (-1, 1):
        j.board((2 * px - p + 0.01, 0.022, 0.06), (0, sy * py, sh - 0.056))        # front and back seat rails
        j.board((2 * px - p + 0.01, 0.022, 0.032), (0, sy * py, 0.1 if sy < 0 else 0.24))
    y = -D / 2
    for dy in (0.16, 0.166, 0.164 - p + 0.004):                                    # seat planks; the last fits between the posts
        wd = W if y + dy < py - p / 2 + 0.002 else 2 * px - p - 0.002
        j.board((wd - rng.uniform(0, 0.004), dy - 0.002, 0.024), (0, y + dy / 2, sh - 0.012 + rng.uniform(-0.001, 0.001)), axis='x')
        y += dy
    inner = 2 * px - p + 0.01
    j.board((inner, 0.026, 0.115), (0, py, H - 0.075))                             # crest rail
    j.board((inner, 0.024, 0.05), (0, py, sh + 0.14))                              # lower back rail
    n = 3
    for k in range(n):                                                             # back slats
        x = (k - (n - 1) / 2) * 0.105
        j.board((0.062, 0.014, H - 0.13 - sh - 0.165 + 0.02), (x, py, (H - 0.13 + sh + 0.165) / 2), axis='z')
    for sx in (-1, 1):
        j.stud((sx * px, py - p / 2, H - 0.075), (0, 1, 0), 0.006, iron=False)
    j.finish()


def crate(name='under-box'):
    """Nailed plank crate with outside battens and iron corner straps, lid on."""
    W, D, H, t = 0.45, 0.42, 0.36, 0.016
    j = Joinery(name, seed=12, wood=GREY, bare=(0.034, 0.03, 0.025))
    rng = j.rng
    bw, bt = 0.05, 0.014                       # battens stand proud of the sides
    iw, id_, lid = W - 2 * bt, D - 2 * bt, 0.02
    hs = (H - lid) / 3
    for k in range(3):                         # side walls: three boards high, hairline gaps
        z = hs * (k + 0.5)
        for sy in (-1, 1):
            j.board((iw - rng.uniform(0, 0.004), t, hs - 0.003), (0, sy * (id_ / 2 - t / 2), z), axis='x', lo=False)
        for sx in (-1, 1):
            j.board((t, id_ - 2 * t - rng.uniform(0, 0.003), hs - 0.003), (sx * (iw / 2 - t / 2), 0, z), axis='y', lo=False)
    j.low_box((iw, id_, H - lid), (0, 0, (H - lid) / 2))
    y = -D / 2
    for dy in (0.105, 0.11, 0.1, 0.105):       # lid boards
        j.board((W - rng.uniform(0, 0.006), dy - 0.003, lid), (rng.uniform(-0.002, 0.002), y + dy / 2, H - lid / 2), axis='x', lo=False)
        y += dy
    j.low_box((W, D, lid), (0, 0, H - lid / 2))
    for sx in (-1, 1):                         # battens on the long sides and across the lid
        for sy in (-1, 1):
            j.board((bw, bt, H - lid - 0.004), (sx * (iw / 2 - bw / 2), sy * (id_ / 2 + bt / 2), (H - lid) / 2), axis='z')
            j.board((bt, bw, H - lid - 0.004), (sx * (iw / 2 + bt / 2), sy * (id_ / 2 - bw / 2), (H - lid) / 2), axis='z')
            for kz in (0.06, 0.17, 0.28):
                j.stud((sx * (iw / 2 - bw / 2), sy * (id_ / 2 + bt), kz), (0, 1, 0), 0.0068)
                j.stud((sx * (iw / 2 + bt), sy * (id_ / 2 - bw / 2), kz), (1, 0, 0), 0.0068)
            # iron strap folded round the top corner of the lid
            j.plate((0.075, 0.032, 0.003), (sx * (W / 2 - 0.0375), sy * (D / 2 - 0.045), H + 0.0012))
            j.plate((0.003, 0.032, 0.05), (sx * (W / 2 + 0.0012), sy * (D / 2 - 0.045), H - 0.025))
            j.stud((sx * (W / 2 - 0.05), sy * (D / 2 - 0.045), H + 0.003), (0, 0, 1), 0.0045)
            j.stud((sx * (W / 2 + 0.003), sy * (D / 2 - 0.045), H - 0.035), (1, 0, 0), 0.0045)
    j.finish(cage=0.007)


# ------------------------------------------------------------------ wardrobes (hiding places)
def wardrobe(name, W, D, H, castle):
    """Two-door cupboard big enough to hide in. Built facing -Y; exported turned like a wall panel.
    Doors are also written as separate OBJs with the hinge line at the origin.
    castle=False: crude plank doors on long iron strap hinges, ring pulls.
    castle=True: framed panel doors, stepped cornice, block feet, turned knobs."""
    j = Joinery(name, seed=21 if castle else 17, wood=WALNUT if castle else GREY,
                bare=(0.03, 0.022, 0.016) if castle else (0.034, 0.03, 0.025))
    rng = j.rng
    t, base, corn = 0.028, 0.1, 0.075 if castle else 0.045
    cw = W - 0.04                                   # carcass width; cornice and base stand out to W
    yf, yb = -D / 2 + 0.05, D / 2                   # carcass front edge, back
    cd, cy = yb - yf, (yb + yf) / 2
    zt = H - corn
    for sx in (-1, 1):                              # sides
        j.board((t, cd, zt - 0.02), (sx * (cw / 2 - t / 2), cy, 0.02 + (zt - 0.02) / 2), axis='z')
    j.board((cw - 2 * t, cd - 0.01, 0.026), (0, cy, base + 0.013), axis='x')            # floor
    j.board((cw - 2 * t, cd - 0.01, 0.026), (0, cy, zt - 0.013), axis='x')              # top
    for k in range(4):                              # back boards
        bwid = (cw - 2 * t) / 4
        j.board((bwid - 0.002, 0.014, zt - base), (-(cw - 2 * t) / 2 + bwid * (k + 0.5), yb - 0.012, (zt + base) / 2), axis='z')
    # base
    if castle:
        j.board((W - 0.01, 0.03, base - 0.03), (0, -D / 2 + 0.03, 0.03 + (base - 0.03) / 2), axis='x')
        for sx in (-1, 1):
            for yy in (-D / 2 + 0.04, D / 2 - 0.04):
                j.board((0.075, 0.075, 0.036), (sx * (W / 2 - 0.0375), yy, 0.018), axis='x')
            j.board((0.02, D - 0.06, base - 0.03), (sx * (W / 2 - 0.012), 0.01, 0.03 + (base - 0.03) / 2), axis='y')
    else:
        j.board((W - 0.006, 0.026, base), (0, -D / 2 + 0.035, base / 2), axis='x')
        for sx in (-1, 1):
            j.board((0.024, D - 0.07, base), (sx * (W / 2 - 0.013), 0.025, base / 2), axis='y')
    # cornice
    if castle:
        for k, (out, hh) in enumerate(((0.012, 0.022), (0.006, 0.026), (0.0, 0.027))):
            z = zt + sum(h_ for _, h_ in ((0.012, 0.022), (0.006, 0.026), (0.0, 0.027))[:k]) + hh / 2
            j.board((W - 2 * out, D - out, hh), (0, out / 2, z), axis='x')
    else:
        j.board((W, D, corn - 0.004), (0, 0, zt + (corn - 0.004) / 2), axis='x')
        j.board((W - 0.05, 0.02, 0.05), (0, -D / 2 + 0.045, zt - 0.03), axis='x')
    # doors
    dz0, dz1 = base + 0.004, zt - 0.03 if castle else zt - 0.06
    dh, dw, dt = dz1 - dz0, cw / 2 - 0.003, 0.028
    dy = yf - dt / 2 - 0.001
    hinge = {}
    for sx, part in ((-1, 1), (1, 2)):
        xc = sx * (dw / 2 + 0.0015)
        hinge[part] = (sx * (cw / 2), dy, 0.0)
        j.low_box((dw, dt, dh), (xc, dy, dz0 + dh / 2), part=part)
        if castle:
            st = 0.075
            for ex in (-1, 1):                     # stiles
                j.board((st, dt, dh), (xc + ex * (dw / 2 - st / 2), dy, dz0 + dh / 2), axis='z', lo=False)
            rails = (dz0 + 0.05, dz0 + dh * 0.42, dz1 - 0.05)
            for zr in rails:
                j.board((dw - 2 * st + 0.004, dt, 0.1), (xc, dy, zr), axis='x', lo=False)
            for za, zb in ((rails[0] + 0.05, rails[1] - 0.05), (rails[1] + 0.05, rails[2] - 0.05)):   # sunk panels
                j.board((dw - 2 * st + 0.004, 0.012, zb - za + 0.004), (xc, dy + 0.004, (za + zb) / 2), axis='z', lo=False)
                j.board((dw - 2 * st - 0.05, 0.008, zb - za - 0.05), (xc, dy - 0.004, (za + zb) / 2), axis='z', lo=False)   # raised field
            for zr in (rails[0], rails[2]):
                for ex in (-1, 1):
                    j.stud((xc + ex * (dw / 2 - st / 2), dy - dt / 2, zr), (0, 1, 0), 0.006, iron=False)
            kx, kz = xc - sx * (dw / 2 - st / 2), dz0 + dh * 0.5                       # turned knob
            kn = C.lathe('knob', [(0.0005, 0.0), (0.013, 0.0), (0.011, 0.006), (0.009, 0.011), (0.018, 0.017), (0.0225, 0.024),
                                  (0.019, 0.031), (0.0005, 0.034)], 20)
            kn.rotation_euler = (math.radians(90), 0, 0)
            kn.location = (kx, dy - dt / 2, kz)
            C.apply_tf(kn)
            lk = kn.copy()
            lk.data = kn.data.copy()
            bpy.context.scene.collection.objects.link(lk)
            C.subsurf(kn, 2)
            C.tag(kn, 0.5)
            j.hi['y'].append(kn)
            j.low_obj(lk, part)
            j.plate((0.022, 0.003, 0.05), (kx, dy - dt / 2 - 0.001, kz - 0.085))       # key plate
        else:
            x = xc - dw / 2
            for bw in (dw * 0.34, dw * 0.3, dw * 0.36):                               # door planks
                j.board((bw - 0.003, dt, dh - rng.uniform(0, 0.006)), (x + bw / 2, dy, dz0 + dh / 2), axis='z', lo=False)
                x += bw
            for zr in (dz0 + 0.22, dz0 + dh / 2, dz1 - 0.22):                         # strap hinges across the planks
                ln = dw * 0.72
                hx = sx * (cw / 2) - sx * ln / 2
                j.plate((ln, 0.004, 0.036), (hx, dy - dt / 2 - 0.002, zr))
                j.plate((0.05, 0.004, 0.06), (sx * (cw / 2 - 0.025), dy - dt / 2 - 0.002, zr))
                for k in range(4):
                    j.stud((sx * (cw / 2) - sx * (0.03 + k * (ln - 0.06) / 3), dy - dt / 2 - 0.004, zr), (0, 1, 0), 0.0055)
            rx, rz = xc - sx * (dw / 2 - 0.05), dz0 + dh * 0.5                         # ring pull
            j.plate((0.03, 0.004, 0.03), (rx, dy - dt / 2 - 0.002, rz + 0.03))
            ring = C.torus('ring', 0.03, 0.0045, (rx, dy - dt / 2 - 0.008, rz), (math.radians(90 - 8), 0, 0), major=32, minor=8)
            C.apply_tf(ring)
            lr = C.torus('lo-ring', 0.03, 0.005, (rx, dy - dt / 2 - 0.008, rz), (math.radians(90 - 8), 0, 0), major=10, minor=4)
            C.apply_tf(lr)
            j.iron.append(ring)
            j.low_obj(lr, part)
    inside = lambda c, n: (n.y > 0.7 or n.z < -0.7 or (abs(c.x) < cw / 2 - t + 0.002 and c.y > yf + 0.002 and base < c.z < zt)
                           or (n.z > 0.7 and c.z > H - 0.01) or (abs(n.y) > 0.7 and c.y > dy and c.y < yf + 0.02 and abs(c.x) < cw / 2 - t))
    j.finish(turn=True, minor=inside, cage=0.012, ray=0.03, ao_dist=0.3,
             parts={'body': (0, (0, 0, 0)), 'door-l': (1, hinge[1]), 'door-r': (2, hinge[2])})


# ------------------------------------------------------------------ basket
def basket(name='crypt-basket'):
    """Round willow basket: weavers passing over and under upright stakes, a thick roped rim,
    two loop handles. Dry, matt, grey-brown."""
    stakes, wh, amp = 24, 0.0172, 0.0058
    R = lambda z: float(np.interp(z, [0, 0.03, 0.12, 0.22, 0.3, 0.345], [0.148, 0.17, 0.196, 0.21, 0.207, 0.198]))

    def weave(a, z, r):
        row = math.floor(z / wh)
        f = z / wh - row
        over = math.cos(stakes / 2 * a + math.pi * row)              # +1 in front of a stake, -1 behind the next
        rod = math.sqrt(max(0.0, 1 - (2 * f - 1) ** 2))              # each weaver is a round rod
        return r + amp * over + 0.0045 * rod - 0.0045
    zs = list(np.linspace(0.004, 0.345, 20 * 9))
    prof = [(R(z), z) for z in zs] + [(R(z) - 0.016, z) for z in reversed(zs[8:])] + [(0.0005, zs[8])]
    body = C.lathe('hi-weave', prof, stakes * 12, rfun=weave)
    C.smooth(body, 80)
    C.tag(body, 0.2)
    rods = []
    for k in range(stakes):                                           # the stakes show wherever a weaver goes behind
        a = 2 * math.pi * k / stakes
        pts = [((R(z) + 0.001) * math.cos(a), (R(z) + 0.001) * math.sin(a), z) for z in np.linspace(0.002, 0.35, 24)]
        rods.append(C.sweep('stake', pts, 0.0042, 8))
    rods = C.join(rods, 'hi-stakes')
    C.smooth(rods, 80)
    C.tag(rods, 0.8)
    rim = C.lathe('hi-rim', [(0.199 + 0.016 * math.cos(u) - 0.006, 0.35 + 0.016 * math.sin(u)) for u in np.linspace(0, 2 * math.pi, 20)], 240,
                  rfun=lambda a, z, r: r + 0.004 * math.sin(30 * a + (z - 0.35) / 0.016 * 2.6))
    C.smooth(rim, 80)
    C.tag(rim, 0.5)
    hs, lows = [], []
    for sx in (-1, 1):
        pts = [(y, sx * (0.196 + 0.022 * math.sin(math.pi * k / 14)), 0.35 + 0.027 * math.sin(math.pi * k / 14))
               for k, y in enumerate(np.linspace(-0.07, 0.07, 15))]
        for off in (-0.006, 0.006):
            h = C.sweep('handle', [(x, y, z + off * 0.6 * math.cos(k * 1.4)) for k, (x, y, z) in enumerate(pts)], 0.0075, 10)
            C.subsurf(h, 1)
            C.smooth(h, 80)
            C.tag(h, 0.5)
            hs.append(h)
        lows.append(C.sweep('lo-handle', pts[::2], 0.012, 5))
    nb = C.NB(name + '-willow')
    co = nb.co(1)
    z = nb.xyz()[2]
    row = nb.math('FLOOR', nb.math('DIVIDE', z, wh))
    tone = nb.n('ShaderNodeTexWhiteNoise', _noise_dimensions='1D', W=row).outputs['Value']      # one tone per weaver
    tone = nb.mixf(nb.mr(nb.attr(), 0.3, 0.7, 1, 0), tone, 0.5)                                   # rim/stakes: plain
    n2 = nb.noise(co, 90, 4, 0.6)
    fib = nb.noise(nb.co((0.25, 0.25, 6)), 120, 3, 0.5)                                           # fibres along the rods
    col = nb.ramp(nb.math('ADD', nb.math('MULTIPLY', tone, 0.75), nb.math('MULTIPLY', fib, 0.25)),
                  [(0.2, (0.0075, 0.006, 0.0045)), (0.5, (0.017, 0.014, 0.0105)), (0.8, (0.031, 0.026, 0.02))])
    col = nb.scale(col, nb.mr(n2, 0.2, 0.8, 0.8, 1.15))
    f = nb.math('FRACT', nb.math('DIVIDE', z, wh))
    gap = nb.math('MULTIPLY', nb.mr(nb.math('ABSOLUTE', nb.math('SUBTRACT', f, 0.5)), 0.36, 0.5, 0, 1), nb.mr(nb.attr(), 0.3, 0.4, 1, 0))
    col = nb.mix(nb.math('MULTIPLY', gap, 0.8), col, (0.003, 0.0025, 0.002))                      # dark between the rows
    dirt = nb.math('MULTIPLY', nb.mr(z, 0.0, 0.14, 1, 0), nb.mr(n2, 0.2, 0.7, 0.5, 1))
    col = nb.mix(nb.math('MULTIPLY', dirt, 0.85), col, (0.005, 0.0045, 0.0035))
    h = nb.math('MULTIPLY', fib, 0.0004)
    m = nb.finish(col, nb.mr(n2, 0.3, 0.7, 0.86, 0.97), h, bump=1.5)
    for ob in [body, rods, rim] + hs:
        ob.data.materials.append(m)
    lz = [0.004, 0.03, 0.12, 0.22, 0.3, 0.336]
    lo = [(R(z) + 0.005, z) for z in lz] + [(0.2135, 0.342), (0.2155, 0.357), (0.205, 0.367), (0.19, 0.361), (0.186, 0.343)]
    lo += [(R(z) - 0.013, z) for z in (0.3, 0.2, 0.1, 0.03)] + [(0.0005, 0.03)]
    low = C.lathe(name, lo, 24)
    C.fix_normals(low)
    low = C.join([low] + lows, name)
    C.finish_prop(name, [body, rods, rim] + hs, low, cage=0.012, ray=0.035, ao_dist=0.2, sharp=60, fix=False)


BUILD = {'crypt-wardrobe': lambda: wardrobe('crypt-wardrobe', 0.86, 0.5, 1.94, False),
         'wardrobe': lambda: wardrobe('wardrobe', 0.88, 0.5, 1.96, True), 'crypt-basket': basket,
         'castle-table': castle_table, 'crypt-table': crypt_table, 'castle-chair': castle_chair, 'under-box': crate}

if __name__ == '__main__':
    for nm in C.arg():
        C.reset()
        BUILD[nm]()
