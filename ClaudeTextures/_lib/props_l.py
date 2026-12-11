"""Campaign props: field log on its lectern, archive strongbox, three evidence papers, maintenance
cage, escape hatch, observation grille, barricade (standing and collapsed), archive reset relay.
Usage: blender -b --python props_l.py -- <name> ..."""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import bpy
import ctlib as C
from props_c import Joinery, OAK, GREY
from props_d import co_get, co_set, face_up
from props_e import Metal, flat_mat, PLANT_GREY, PLANT_GREEN

R = math.radians


def paper_mat(name, tone, ink, lines='rule', seed=0.0):
    """Old paper. lines: 'rule' = ruled ledger, 'plan' = drawn passages, 'sketch' = loose strokes."""
    nb = C.NB(name)
    co = nb.co(1, loc=(seed, seed, 0))
    n1, n2 = nb.noise(co, 20, 5, 0.6), nb.noise(co, 160, 4, 0.65)
    col = nb.ramp(n1, [(0.3, tuple(c * 0.45 for c in tone)), (0.55, tuple(c * 0.8 for c in tone)), (0.8, tone)])
    if lines == 'rule':
        mark = nb.math('MAXIMUM', nb.mr(nb.wave(co, 60, 0.0, 'Z'), 0.94, 0.99, 0, 1), nb.mr(nb.wave(co, 9, 0.0, 'X'), 0.985, 0.998, 0, 1))
        mark = nb.math('MAXIMUM', mark, nb.math('MULTIPLY', nb.mr(nb.noise(nb.co((30, 1, 240), loc=(seed, 0, 0)), 1.0, 3, 0.6), 0.56, 0.62, 0, 1),
                                               nb.mr(nb.noise(co, 9, 2, 0.5), 0.45, 0.55, 0, 1)))                  # lines of writing, unreadable
    elif lines == 'plan':                                   # a surveyor's plan: runs of wall at right angles, broken where doors are
        wa, wb = nb.wave(co, 6.5, 0.0, 'X'), nb.wave(co, 4.5, 0.0, 'Z')
        ka, kb = nb.noise(nb.co((2, 1, 30), loc=(seed, 0, 0)), 1.0, 2, 0.5), nb.noise(nb.co((30, 1, 2), loc=(0, 0, seed)), 1.0, 2, 0.5)
        mark = nb.math('MAXIMUM', nb.math('MULTIPLY', nb.mr(wa, 0.975, 0.995, 0, 1), nb.mr(ka, 0.45, 0.5, 0, 1)),
                       nb.math('MULTIPLY', nb.mr(wb, 0.975, 0.995, 0, 1), nb.mr(kb, 0.45, 0.5, 0, 1)))
        dots = nb.mr(nb.voronoi(co, 26, 'F1'), 0.0, 0.08, 1, 0)                                   # survey marks
        mark = nb.math('MAXIMUM', mark, nb.math('MULTIPLY', dots, nb.mr(nb.noise(co, 6, 2, 0.5), 0.55, 0.6, 0, 1)))
    else:                                                   # a drawing in charcoal: long loose strokes
        sw = nb.vadd(co, nb.scale(nb.noise(co, 5, 3, 0.5, col=True), 0.2))
        mark = nb.math('MULTIPLY', nb.mr(nb.voronoi(sw, 13, 'DISTANCE_TO_EDGE'), 0.0, 0.06, 1, 0), nb.mr(nb.noise(co, 4, 2, 0.5), 0.36, 0.44, 0, 1))
        mark = nb.math('MAXIMUM', mark, nb.math('MULTIPLY', nb.mr(nb.wave(sw, 22, 2.0, 'X'), 0.93, 0.99, 0, 1), nb.mr(nb.noise(co, 7, 2, 0.5), 0.55, 0.6, 0, 1)))
    col = nb.mix(nb.math('MULTIPLY', nb.math('MULTIPLY', mark, nb.mr(nb.noise(co, 14, 3, 0.5), 0.3, 0.6, 0.3, 1)), 0.9), col, ink)
    col = nb.mix(nb.mr(nb.noise(nb.co(1, loc=(3, 1, seed)), 7, 3, 0.5), 0.55, 0.7, 0, 0.6), col, tuple(c * 0.25 for c in tone))     # stains
    return nb.finish(col, nb.mr(n2, 0.3, 0.7, 0.8, 0.95), nb.math('MULTIPLY', n2, 0.0004), bump=1.5)


def paper(name, tone, ink, lines, seed, W=0.21, H=0.29):
    """A single sheet, dog-eared and creased across, standing so its face shows as it turns."""
    def sheet(nx, ny):
        v, f = C.grid(nx, ny, W, H)
        v = np.array(v, float)
        x, z = v[:, 0] - W / 2, v[:, 1]
        y = 0.006 * np.sin(11 * z + seed) * np.cos(7 * x) + 0.012 * (np.abs(z - H / 2) / (H / 2)) ** 2      # creased across the middle
        y -= 0.02 * np.clip((x - W * 0.3) / (W * 0.2), 0, 1) * np.clip((z - H * 0.8) / (H * 0.2), 0, 1)     # one corner turned
        return C.mesh_obj('sheet', np.stack([x, y, z], 1), f)
    hi, low = sheet(60, 80), sheet(6, 8)
    for ob in (hi, low):
        ob.rotation_euler = (R(-12), 0, 0)
        C.apply_tf(ob)
        n = np.empty(len(ob.data.polygons) * 3, np.float32)
        ob.data.polygons.foreach_get('normal', n)
        if n.reshape(-1, 3)[:, 1].mean() > 0:
            ob.data.flip_normals()
    z0 = co_get(low)[:, 2].min()
    for ob in (hi, low):
        co_set(ob, co_get(ob) - np.array((0, 0, z0)))
    low.name = name
    C.smooth(hi, 80)
    hi.data.materials.append(paper_mat(name + '-paper', tone, ink, lines, seed))
    C.finish_prop(name, [hi], low, uv='smart', cage=0.004, ray=0.012, ao=0.5, ao_dist=0.03, sharp=180, fix=False)


def field_log(name='field-log'):
    """Field log: a ledger lying open on a reading desk, chained to it. Low enough to read
    standing, shallow enough to leave the corridor clear."""
    j = Joinery(name, seed=23, wood=OAK)
    W, D, H = 0.46, 0.34, 1.02
    for sx in (-1, 1):
        j.board((0.03, D - 0.04, H - 0.14), (sx * (W / 2 - 0.015), 0.02, (H - 0.14) / 2))
    j.board((W - 0.06, 0.022, 0.5), (0, D / 2 - 0.03, 0.55))                                  # back
    j.board((W - 0.06, D - 0.08, 0.024), (0, 0.02, 0.3))                                      # shelf
    tilt = R(24)
    j.board((W + 0.04, D + 0.06, 0.026), (0, 0, H - 0.085), (tilt, 0, 0))                     # desk
    j.board((W + 0.04, 0.02, 0.03), (0, -D / 2 - 0.012, H - 0.165), (tilt, 0, 0))             # lip that stops the book
    up, out = np.array((0, math.sin(tilt), math.cos(tilt))), np.array((0, math.cos(tilt), -math.sin(tilt)))   # desk normal, and down the slope is -out
    c0 = np.array((0, 0, H - 0.085)) + up * 0.02
    book_hi, cover = [], C.box('cover', (0.36, 0.25, 0.008), tuple(c0), (tilt, 0, 0))
    cover.data.materials.append(flat_mat(name + '-leather', (0.004, 0.0025, 0.0018), 0.7))
    for sx in (-1, 1):
        pg = C.box('pages', (0.168, 0.235, 0.022), tuple(c0 + up * 0.015 + np.array((sx * 0.087, 0, 0))), (tilt, R(sx * 5), 0))
        C.bevel(pg, 0.006, 3, 40)
        C.mod(pg, 'SUBSURF', subdivision_type='SIMPLE', levels=4)
        C.displace(pg, 0.0008, 60, 2 + sx)
        C.smooth(pg, 60)
        book_hi.append(pg)
        j.low_box((0.168, 0.235, 0.022), tuple(c0 + up * 0.015 + np.array((sx * 0.087, 0, 0))), (tilt, R(sx * 5), 0), chamfer=0.004)
    pages = C.join(book_hi, 'hi-pages')
    pages.data.materials.append(paper_mat(name + '-paper', (0.06, 0.05, 0.032), (0.003, 0.002, 0.0015), 'rule', 2.0))
    j.low_box((0.36, 0.25, 0.008), tuple(c0), (tilt, 0, 0), chamfer=0)
    j.plate((0.02, 0.006, 0.02), (W / 2 - 0.03, -D / 2 + 0.03, H - 0.19))
    j.finish(extra_hi=[pages, cover])


def vault(name='archive-vault'):
    """Archive strongbox: banded and riveted iron, a coffered lid on two hinges, a hasp and
    swinging latch in front. The lid and the latch are separate parts."""
    m = Metal(name, seed=91, paint=(0.0045, 0.0055, 0.006), chips=0.85, rust=0.85, grime=0.2, size=1.4, foot=0.2)
    W, D, H = 0.62, 0.42, 0.36
    m.plate((W, D, H), (0, 0, H / 2), bev=0.006)
    lz = H + 0.035
    m.plate((W + 0.016, D + 0.016, 0.07), (0, 0, lz), part=1, bev=0.008)
    m.plate((W - 0.1, D - 0.1, 0.012), (0, 0, lz + 0.038), part=1, lo=False, bev=0.004)
    for x in (-0.2, 0.2):                                                                     # bands over body and lid
        m.plate((0.05, D + 0.006, H), (x, 0, H / 2), lo=False, bev=0.002)
        m.plate((0.05, D + 0.022, 0.076), (x, 0, lz), part=1, lo=False, bev=0.002)
        for z in np.linspace(0.05, H - 0.05, 4):
            m.rivet((x, -D / 2 - 0.004, z), (0, 1, 0), 0.008)
        m.rod([(x, D / 2 + 0.01, H - 0.02), (x, D / 2 + 0.01, H + 0.03)], 0.014, lo=5, layer='steel')       # hinge knuckles
    for sx in (-1, 1):                                                                        # drop handles
        m.rod([(sx * (W / 2 + 0.004), -0.07, 0.2), (sx * (W / 2 + 0.035), -0.07, 0.17), (sx * (W / 2 + 0.035), 0.07, 0.17), (sx * (W / 2 + 0.004), 0.07, 0.2)], 0.008,
              lo=4, layer='steel')
    m.plate((0.07, 0.008, 0.1), (0, -D / 2 - 0.012, H - 0.03), part=1, lo=False, layer='steel', bev=0.002)   # hasp, on the lid
    m.plate((0.03, 0.02, 0.04), (0, -D / 2 - 0.014, H - 0.08), lo=True, layer='steel')                       # staple
    piv = (0.045, -D / 2 - 0.03, H - 0.08)
    m.rod([(-0.05, -D / 2 - 0.03, H - 0.08), (0.05, -D / 2 - 0.03, H - 0.08)], 0.007, part=2, lo=4, layer='steel')   # latch bar
    m.rod([(0.05, -D / 2 - 0.03, H - 0.08), (0.05, -D / 2 - 0.03, H - 0.14)], 0.007, part=2, lo=4, layer='steel')
    m.plate((0.016, 0.004, 0.03), (0, -D / 2 - 0.004, H - 0.16), lo=False, layer='dark')                    # keyhole
    m.finish(cage=0.01, ray=0.025, ao_dist=0.15, parts={'body': (0, (0, 0, 0)), 'lid': (1, (0, D / 2 + 0.01, H)), 'latch': (2, piv)})


def cage(name='maintenance-cage'):
    """Maintenance cage: an open-fronted iron lift cage on a plate floor, hung from an eye in its
    roof frame, with a control handle on the corner post (separate part)."""
    m = Metal(name, seed=93, paint=PLANT_GREY, chips=0.9, rust=0.9, grime=0.3, size=1.5, foot=0.3)
    S, H = 0.8, 1.9
    m.plate((S, S, 0.02), (0, 0, 0.01), fine=0.04, bev=0.002)
    for sx in (-1, 1):
        for sy in (-1, 1):
            m.plate((0.04, 0.04, H - 0.02), (sx * (S / 2 - 0.02), sy * (S / 2 - 0.02), 0.02 + (H - 0.02) / 2), bev=0.004)
    for z in (H - 0.02, 1.0, 0.12):
        for sx in (-1, 1):
            m.plate((0.03, S - 0.08, 0.03), (sx * (S / 2 - 0.02), 0, z), bev=0.003)
        m.plate((S - 0.08, 0.03, 0.03), (0, S / 2 - 0.02, z), bev=0.003)
    m.plate((S - 0.08, 0.03, 0.03), (0, -S / 2 + 0.02, H - 0.02), bev=0.003)
    for k in range(6):                                                                        # bars on three sides
        t = -S / 2 + 0.08 + (S - 0.16) * k / 5
        for sx in (-1, 1):
            m.rod([(sx * (S / 2 - 0.02), t, 0.12), (sx * (S / 2 - 0.02), t, H - 0.02)], 0.007, lo=3, sides=8)
        m.rod([(t, S / 2 - 0.02, 0.12), (t, S / 2 - 0.02, H - 0.02)], 0.007, lo=3, sides=8)
    for sx in (-1, 1):
        m.rod([(sx * (S / 2 - 0.02), sx * (S / 2 - 0.02) * -1 * 0 + (-S / 2 + 0.02), H - 0.02), (0, 0, H + 0.14)], 0.01, lo=4)        # bridle to the eye
        m.rod([(sx * (S / 2 - 0.02), S / 2 - 0.02, H - 0.02), (0, 0, H + 0.14)], 0.01, lo=4)
    eye = [C.torus('eye', 0.045, 0.012, (0, 0, H + 0.17), (R(90), 0, 0), major=mj, minor=mn) for mj, mn in ((32, 10), (10, 4))]
    for o in eye:
        C.apply_tf(o)
    m.add(eye[0], eye[1], layer='steel')
    m.rod([(-S / 2 + 0.06, -S / 2 + 0.02, 1.0), (S / 2 - 0.06, -S / 2 + 0.02, 1.0)], 0.006, lo=3, layer='steel')      # chain across the open front (drawn taut)
    piv = (S / 2 - 0.02, -S / 2 - 0.004, 1.15)                                                                      # control handle
    m.plate((0.06, 0.012, 0.12), (S / 2 - 0.02, -S / 2 - 0.004, 1.15), layer='steel', bev=0.002)
    m.rod([piv, (S / 2 - 0.02, -S / 2 - 0.05, 1.33)], 0.009, part=1, lo=4, layer='steel')
    m.rod([(S / 2 - 0.02, -S / 2 - 0.05, 1.33), (S / 2 - 0.02, -S / 2 - 0.075, 1.42)], 0.016, part=1, lo=6, layer='black')
    m.finish(cage=0.008, ray=0.02, ao_dist=0.25, parts={'cage': (0, (0, 0, 0)), 'handle': (1, piv)})


def hatch(name='escape-hatch'):
    """Escape hatch for the floor: an angle-iron curb and a chequer-plate lid with a ring, hinged
    along the back. The lid is a separate part."""
    m = Metal(name, seed=95, paint=(0.0035, 0.0035, 0.004), chips=0.95, rust=0.95, grime=0.0, size=1.6)
    S = 0.8
    for (sx, sy, w, d) in ((0, 1, S, 0.05), (0, -1, S, 0.05), (1, 0, 0.05, S), (-1, 0, 0.05, S)):
        m.plate((w, d, 0.05), (sx * (S / 2 - 0.025), sy * (S / 2 - 0.025), 0.025), bev=0.003)
    m.plate((S - 0.11, S - 0.11, 0.012), (0, 0, 0.05), part=1, fine=0.03, bev=0.002)
    for i in range(9):                                                                        # raised chequer
        for k in range(9):
            m.plate((0.035, 0.008, 0.004), (-0.28 + 0.07 * i, -0.28 + 0.07 * k, 0.057), (0, 0, R(45 if (i + k) % 2 else -45)), part=1, lo=False, bev=0.001)
    for x in (-0.22, 0.22):
        m.rod([(x - 0.07, S / 2 - 0.05, 0.06), (x + 0.07, S / 2 - 0.05, 0.06)], 0.018, lo=6, layer='steel')
        m.plate((0.1, 0.1, 0.008), (x, S / 2 - 0.1, 0.06), part=1, lo=False, layer='steel')
    ring = [C.torus('ring', 0.045, 0.0055, (0, -0.22, 0.061), major=mj, minor=mn) for mj, mn in ((40, 10), (20, 4))]
    m.add(ring[0], ring[1], part=1, layer='steel')
    m.finish(cage=0.008, ray=0.02, ao_dist=0.1, parts={'curb': (0, (0, 0, 0)), 'lid': (1, (0, S / 2 - 0.05, 0.058))})


def grille(name='observation-grille'):
    """Spy grille for a wall: a slot behind close bars in a bolted plate, with a cover that slides
    aside (separate part)."""
    m = Metal(name, seed=97, paint=PLANT_GREY, chips=0.85, rust=0.85, grime=0.0, size=1.3)
    m.plate((0.44, 0.012, 0.22), (0, 0.006, 0.11), bev=0.003)
    m.plate((0.3, 0.008, 0.07), (-0.03, 0.001, 0.11), lo=False, layer='dark')
    for k in range(9):
        m.rod([(-0.17 + 0.035 * k, -0.004, 0.07), (-0.17 + 0.035 * k, -0.004, 0.15)], 0.005, lo=0, layer='steel', sides=8)
    for sx in (-1, 1):
        for sz in (-1, 1):
            m.bolt((sx * 0.195, -0.002, 0.11 + sz * 0.085), (0, -1, 0), 0.009, 0.006)
    for z in (0.062, 0.158):                                                                  # runners
        m.plate((0.42, 0.012, 0.01), (0, -0.01, z), lo=False, bev=0.002)
    m.plate((0.16, 0.006, 0.086), (0.12, -0.013, 0.11), part=1, bev=0.002)                     # cover, slid half open
    m.rod([(0.12, -0.016, 0.11), (0.12, -0.035, 0.11)], 0.008, part=1, lo=5, layer='steel')
    m.finish(minor=lambda c, n: n.y > 0.7, cage=0.006, ray=0.016, ao_dist=0.06, parts={'plate': (0, (0, 0, 0)), 'cover': (1, (0.12, -0.013, 0.11))})


def barricade(name='barricade'):
    """A passage boarded shut in a hurry: two props jammed between floor and roof, five odd
    planks nailed across them, none level."""
    j = Joinery(name, seed=29, wood=GREY)
    for sx in (-1, 1):
        j.board((0.08, 0.07, 2.02), (sx * 0.34, 0.02, 1.01), (0, R(sx * 1.5), 0))
    for z, w, a, ln in ((0.3, 0.16, 3, 0.9), (0.66, 0.13, -5, 0.86), (1.02, 0.18, 2, 0.92), (1.38, 0.12, -3, 0.84), (1.72, 0.15, 6, 0.88)):
        j.board((ln, 0.028, w), (j.rng.uniform(-0.02, 0.02), -0.03, z), (0, R(a), 0))
        for sx in (-1, 1):
            for dz in (-w * 0.25, w * 0.25):
                j.stud((sx * 0.34, -0.046, z + dz + sx * math.tan(R(a)) * -0.34), (0, 1, 0), 0.007)
    j.finish()


def barricade_down(name='barricade-collapsed'):
    """The same barricade after something came through: planks and props in a heap, clear to
    walk over."""
    j = Joinery(name, seed=31, wood=OAK)
    for (size, loc, rot) in (((0.9, 0.16, 0.028), (0.0, -0.1, 0.02), (0, 0, R(12))), ((0.86, 0.13, 0.028), (0.05, 0.12, 0.09), (R(14), R(9), R(-28))),
                             ((0.92, 0.18, 0.028), (-0.04, 0.02, 0.17), (R(-12), R(16), R(48))), ((0.6, 0.12, 0.028), (0.2, -0.18, 0.2), (R(24), R(-30), R(-70))),
                             ((0.45, 0.15, 0.028), (-0.25, 0.2, 0.03), (0, 0, R(80))), ((1.1, 0.08, 0.07), (-0.05, 0.25, 0.045), (0, R(3), R(-8))),
                             ((0.7, 0.08, 0.07), (0.1, -0.02, 0.27), (R(8), R(-32), R(22))), ((0.5, 0.14, 0.028), (-0.18, -0.12, 0.26), (R(-30), R(38), R(-15)))):       # heaped, some still propped on others
        j.board(size, loc, rot)
    j.finish()


def relay(name='archive-relay'):
    """Archive reset relay: a slate-backed knife switch in an open iron box with a pilot light and
    a spent-fuse flag. The switch blade is a separate part."""
    m = Metal(name, seed=99, paint=PLANT_GREEN, chips=0.8, rust=0.7, grime=0.0, size=1.4)
    W, H, D = 0.26, 0.36, 0.09
    m.plate((W, 0.012, H), (0, D - 0.006, H / 2), bev=0.003)
    for (sx, sz, w, h) in ((0, 1, W, 0.014), (0, -1, W, 0.014), (1, 0, 0.014, H), (-1, 0, 0.014, H)):
        m.plate((w, D, h), (sx * (W / 2 - 0.007), D / 2, H / 2 + sz * (H / 2 - 0.007)), bev=0.002)
    m.plate((W - 0.05, 0.012, H - 0.12), (0, D - 0.018, H / 2 - 0.03), lo=False, layer='black', bev=0.002)       # slate
    piv = (0, D - 0.05, 0.1)
    for z in (0.1, 0.24):                                                                     # jaws
        for sx in (-1, 1):
            m.plate((0.006, 0.03, 0.03), (sx * 0.012, D - 0.04, z), lo=False, layer='brass', bev=0.001)
    ang = R(-40)                                                                              # blade pulled open
    tip = (0, D - 0.05 - 0.15 * math.sin(-ang), 0.1 + 0.15 * math.cos(ang))
    m.rod([piv, tip], 0.006, part=1, lo=4, layer='brass', flat=2.5)
    m.rod([tip, (tip[0], tip[1] - 0.04, tip[2] + 0.02)], 0.012, part=1, lo=6, layer='black')
    lens = [C.uvsphere('lens', 0.014, (-0.07, D - 0.03, H - 0.05), (1, 0.7, 1), segs=sg, rings=rg) for sg, rg in ((20, 10), (8, 4))]
    for o in lens:
        C.apply_tf(o)
    m.add(lens[0], lens[1], layer='glow')
    m.rod([(0.07, D - 0.02, H - 0.05), (0.07, D - 0.035, H - 0.05)], 0.016, lo=8, layer='white', sides=24)      # the flag that drops when it is spent
    m.rod([(0.05, D / 2, H), (0.05, D / 2, H + 0.05), (0.05, D + 0.004, H + 0.05)], 0.011, lo=6, layer='steel')
    m.glow = (0.95, 0.75, 0.2)
    m.finish(minor=lambda c, n: n.y > 0.7 and c.y > D - 0.002, cage=0.006, ray=0.016, ao_dist=0.08, parts={'box': (0, (0, 0, 0)), 'blade': (1, piv)})


BUILD = {'field-log': field_log, 'archive-vault': vault, 'maintenance-cage': cage, 'escape-hatch': hatch, 'observation-grille': grille,
         'barricade': barricade, 'barricade-collapsed': barricade_down, 'archive-relay': relay,
         'paper-sketch': lambda: paper('paper-sketch', (0.04, 0.031, 0.017), (0.0015, 0.001, 0.0006), 'sketch', 1.0),
         'paper-roster': lambda: paper('paper-roster', (0.06, 0.056, 0.045), (0.003, 0.003, 0.006), 'rule', 2.0),
         'paper-survey': lambda: paper('paper-survey', (0.0035, 0.009, 0.03), (0.075, 0.085, 0.09), 'plan', 3.0)}

if __name__ == '__main__':
    for nm in C.arg():
        C.reset()
        BUILD[nm]()
