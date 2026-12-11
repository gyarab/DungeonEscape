#!/usr/bin/env python3
"""Panels built without Blender: meshes and material maps painted in numpy.

Usage: python3 _lib/procedural.py [name ...]
Names: service-ceiling, foundry-ceiling, foundry-wall, foundry-wall-b.

Writes ClaudeTextures/<name>/<name>.obj and <name>-color/-normal/-roughness.png (1024 px) with the
same bounds, facing and UV layout as the Blender-built panels, so the game's converter and fitting
treat them exactly like the others:
  ceiling tiles: x 0..1, z -1..0, face up (+y), top at y 0.009, 4 cm thick; u along x, v along -z.
  wall panels:   z 0..1 wide, y 0..2.12 tall, face toward -x; u along z, v up the height.
Every map tiles across neighbouring panels (left and right edges meet; ceilings on all four).
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
N = 1024


# ---------- noise ----------
def tnoise(rng, g, gy=None, n=N):
    """Tileable value noise: a g x gy random grid wrapped and smoothly resized to n x n."""
    gy = gy or g
    grid = rng.random((gy, g)).astype(np.float32)
    big = np.tile(grid, (3, 3))
    im = Image.fromarray(big).resize((3 * n, 3 * n), Image.BICUBIC)
    a = np.asarray(im)[n:2 * n, n:2 * n]
    return (a - a.min()) / (a.max() - a.min() + 1e-6)


def fbm(rng, base=4, octaves=5, aspect=1, gain=0.5):
    out, amp, tot = np.zeros((N, N), np.float32), 1.0, 0.0
    for o in range(octaves):
        g = base * 2 ** o
        out += amp * tnoise(rng, g, max(1, int(g * aspect)))
        tot += amp
        amp *= gain
    return out / tot


def smooth(x, a, b):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


UU, VV = np.meshgrid(np.arange(N) / N, np.arange(N) / N)   # image x -> u, image y -> 1 - v


def disc(cx, cy, r):
    """Distance field to a point, wrapped horizontally; in pixels."""
    dx = np.abs(np.arange(N)[None, :] - cx)
    dx = np.minimum(dx, N - dx)
    dy = np.arange(N)[:, None] - cy
    return np.sqrt(dx ** 2 + dy ** 2) / r


# ---------- maps ----------
def normal_map(h, strength):
    """Tangent-space normal map (OpenGL convention: green up) from a height field in 0..1."""
    dx = (np.roll(h, -1, 1) - np.roll(h, 1, 1)) * 0.5 * strength
    dy = (np.roll(h, -1, 0) - np.roll(h, 1, 0)) * 0.5 * strength
    nx, ny, nz = -dx, dy, np.ones_like(h)   # image rows run down, v runs up
    ln = np.sqrt(nx ** 2 + ny ** 2 + nz ** 2)
    return np.stack([nx / ln, ny / ln, nz / ln], -1) * 0.5 + 0.5


def save(name, color, height, rough, strength):
    d = ROOT / name
    d.mkdir(exist_ok=True)
    to8 = lambda a: Image.fromarray((np.clip(a, 0, 1) * 255 + 0.5).astype(np.uint8))
    to8(color).save(d / f"{name}-color.png")
    to8(normal_map(height, strength)).save(d / f"{name}-normal.png")
    to8(rough).save(d / f"{name}-roughness.png")


# ---------- meshes ----------
def write_obj(name, verts, uvs, norms, faces):
    lines = [f"# {name}: built by _lib/procedural.py", f"o {name}"]
    lines += [f"v {x:.6f} {y:.6f} {z:.6f}" for x, y, z in verts]
    lines += [f"vt {u:.6f} {v:.6f}" for u, v in uvs]
    lines += [f"vn {x:.4f} {y:.4f} {z:.4f}" for x, y, z in norms]
    lines += ["s 1"] + ["f " + " ".join(f"{a}/{b}/{c}" for a, b, c in f) for f in faces]
    (ROOT / name / f"{name}.obj").write_text("\n".join(lines) + "\n")


def panel_mesh(name, height, depth, kind, grid=24):
    """A slab whose front face is a grid displaced by the height map (depth metres of relief)."""
    V, U, Nn, F = [], [], [], []

    def sample(u, v):
        x = min(N - 1, int(u * (N - 1)))
        y = min(N - 1, int((1 - v) * (N - 1)))
        return float(height[y, x])

    if kind == "ceiling":
        front = lambda u, v, h: (u, 0.009 - depth + depth * h, -v)
        back = lambda u, v: (u, -0.031, -v)
        fn, bn = (0, 1, 0), (0, -1, 0)
    else:   # wall
        front = lambda u, v, h: (-0.019 + depth - depth * h, v * 2.12, u)
        back = lambda u, v: (0.054, v * 2.12, u)
        fn, bn = (-1, 0, 0), (1, 0, 0)
    idx = {}
    for j in range(grid + 1):
        for i in range(grid + 1):
            u, v = i / grid, j / grid
            V.append(front(u, v, sample(u, v))); U.append((u, v)); Nn.append(fn)
            idx[i, j] = len(V)
    for j in range(grid):
        for i in range(grid):
            a, b, c, d = idx[i, j], idx[i + 1, j], idx[i + 1, j + 1], idx[i, j + 1]
            quad = [a, b, c, d] if kind == "wall" else [a, d, c, b]
            F.append([(k, k, k) for k in quad])
    # back and four sides as plain quads (their texture is never seen up close)
    def quad(p, nrm, uv):
        base = len(V)
        for q, t in zip(p, uv):
            V.append(q); U.append(t); Nn.append(nrm)
        F.append([(base + k + 1,) * 3 for k in range(4)])
    corners = [(0, 0), (1, 0), (1, 1), (0, 1)]
    quad([back(u, v) for u, v in (corners if kind == "ceiling" else corners[::-1])], bn, corners)
    for (u0, v0), (u1, v1) in zip(corners, corners[1:] + corners[:1]):
        f0, f1 = front(u0, v0, sample(u0, v0)), front(u1, v1, sample(u1, v1))
        b0, b1 = back(u0, v0), back(u1, v1)
        e = np.array(f1) - np.array(f0)
        nrm = np.cross(e, np.array(b0) - np.array(f0))
        nrm = nrm / (np.linalg.norm(nrm) + 1e-9)
        center = np.array([0.5, -0.011, -0.5]) if kind == "ceiling" else np.array([0.017, 1.06, 0.5])
        if np.dot(nrm, (np.array(f0) + np.array(f1)) / 2 - center) < 0:
            quad([f0, b0, b1, f1], tuple(-nrm), [(u0, v0), (u0, v0), (u1, v1), (u1, v1)])
        else:
            quad([f0, f1, b1, b0], tuple(nrm), [(u0, v0), (u1, v1), (u1, v1), (u0, v0)])
    write_obj(name, V, U, Nn, F)
    return sum(len(f) - 2 for f in F)


# ---------- the panels ----------
def service_ceiling():
    """Board-formed concrete slab: shuttering boards, tie holes, water stains, a hairline crack."""
    rng = np.random.default_rng(31)
    boards = 6
    bu = UU * boards
    bi = np.floor(bu).astype(int)
    bf = bu - bi
    offs = rng.normal(0, 1, boards + 1)[bi]
    grain = fbm(rng, base=2, octaves=5, aspect=16)            # stretched along the boards
    groove = 1 - smooth(np.minimum(bf, 1 - bf), 0.0, 0.012)    # thin joint between boards
    holes = np.zeros((N, N), np.float32)
    for k in range(boards):
        for row in (0.25, 0.75):
            holes = np.maximum(holes, 1 - smooth(disc((k + 0.5) / boards * N, row * N, 9), 0.6, 1.0))
    pits = smooth(fbm(rng, base=24, octaves=3), 0.72, 0.85)
    h = 0.6 + 0.08 * offs * 0.3 + 0.12 * (grain - 0.5) - 0.35 * groove - 0.5 * holes - 0.15 * pits
    stain = smooth(fbm(rng, base=3, octaves=5), 0.45, 0.75)
    leak = smooth(fbm(rng, base=2, octaves=4, aspect=10), 0.55, 0.8) * groove.clip(0, 1) ** 0.2
    wander = fbm(rng, base=3, octaves=6, gain=0.62) - 0.5
    crack_line = np.abs(VV - 0.55 - 0.22 * wander)
    width = 0.0012 + 0.0016 * fbm(rng, base=12, octaves=2)
    crack = (1 - smooth(crack_line, 0.0, width)) * smooth(UU, 0.12, 0.3) * (1 - smooth(UU, 0.55, 0.8))
    h -= 0.3 * crack
    base = np.array([0.42, 0.44, 0.41])
    tone = 0.85 + 0.15 * grain + 0.02 * offs
    col = base[None, None, :] * tone[..., None]
    col *= (1 - 0.35 * stain[..., None] * np.array([1.0, 0.95, 1.05]))       # damp patches
    col = col * (1 - 0.45 * leak[..., None]) + leak[..., None] * np.array([0.20, 0.17, 0.12]) * 0.45
    col *= (1 - 0.55 * groove[..., None]) * (1 - 0.7 * holes[..., None]) * (1 - 0.6 * crack[..., None])
    rough = 0.9 - 0.12 * stain - 0.1 * leak + 0.05 * pits
    save("service-ceiling", col, h, rough, 9)
    return panel_mesh("service-ceiling", h, 0.006, "ceiling")


def foundry_ceiling():
    """Riveted iron deck plates, soot-blackened, with rust where water ran."""
    rng = np.random.default_rng(57)
    plates = 2
    pu, pv = UU * plates, VV * plates
    fu, fv = pu - np.floor(pu), pv - np.floor(pv)
    edge = np.minimum(np.minimum(fu, 1 - fu), np.minimum(fv, 1 - fv))
    seam = 1 - smooth(edge, 0.0, 0.008)
    lip = smooth(edge, 0.008, 0.02) * (1 - smooth(edge, 0.02, 0.05))
    rivets = np.zeros((N, N), np.float32)
    step = N / plates
    for k in range(plates):
        for m in range(plates):
            x0, y0 = k * step, m * step
            for t in np.linspace(0.08, 0.92, 9):
                for cx, cy in ((x0 + t * step, y0 + 0.045 * step), (x0 + t * step, y0 + 0.955 * step),
                               (x0 + 0.045 * step, y0 + t * step), (x0 + 0.955 * step, y0 + t * step)):
                    d = disc(cx, cy, 9)
                    rivets = np.maximum(rivets, np.sqrt(np.clip(1 - d ** 2, 0, 1)))
    dents = fbm(rng, base=3, octaves=4)
    h = 0.55 + 0.1 * (dents - 0.5) - 0.45 * seam + 0.08 * lip + 0.4 * rivets
    rust = smooth(fbm(rng, base=4, octaves=6), 0.58, 0.72)
    soot = 0.55 + 0.45 * fbm(rng, base=2, octaves=4)
    iron = np.array([0.24, 0.22, 0.21])
    rustc = np.array([0.36, 0.18, 0.09])
    col = iron[None, None, :] * (0.8 + 0.4 * dents[..., None])
    col = col * (1 - rust[..., None]) + rustc * (0.7 + 0.5 * fbm(rng, base=16, octaves=3)[..., None]) * rust[..., None]
    col *= soot[..., None] * (1 - 0.6 * seam[..., None])
    col += 0.06 * rivets[..., None] * (1 - rust[..., None])               # worn rivet heads catch the light
    rough = 0.62 + 0.25 * rust + 0.12 * (1 - soot) - 0.15 * rivets * (1 - rust)
    save("foundry-ceiling", col, h, rough, 10)
    return panel_mesh("foundry-ceiling", h, 0.008, "ceiling")


def foundry_wall(variant=""):
    """Firebrick in running bond on a cast-iron skirting, soot rising to the top."""
    rng = np.random.default_rng(83 if not variant else 89)
    H = 2.12
    y_m = (1 - VV) * H                           # metres from the floor (image top is the wall top)
    plinth = 0.24
    course = 0.085
    row = np.floor((y_m - plinth) / course).astype(int)
    fy = (y_m - plinth) / course - row
    bx = UU * 4 + 0.5 * (row % 2)                # four bricks a metre, half-brick offset
    bi = np.floor(bx).astype(int)
    fx = bx - bi
    mortar = 1 - smooth(np.minimum(np.minimum(fx, 1 - fx) * 0.25 / course, np.minimum(fy, 1 - fy)), 0.02, 0.09)
    brick_id = (row * 7 + bi * 13) % 97
    tint = rng.random(100)[brick_id]
    face = fbm(rng, base=8, octaves=4)
    chips = smooth(fbm(rng, base=32, octaves=2), 0.75, 0.88)
    above = y_m >= plinth
    proud = rng.normal(0, 1, 100)[brick_id]
    h = np.where(above, 0.65 + 0.05 * proud + 0.1 * (face - 0.5) - 0.5 * mortar - 0.25 * chips, 0.8)
    # cast-iron skirting: a raised top rail and a row of bolts
    rail = smooth(np.abs(y_m - plinth + 0.015), 0.0, 0.012)
    bolts = np.zeros((N, N), np.float32)
    for k in range(5):
        d = disc((k + 0.5) / 5 * N, (1 - 0.12 / H) * N, 10)
        bolts = np.maximum(bolts, np.sqrt(np.clip(1 - d ** 2, 0, 1)))
    h = np.where(above, h, 0.7 + 0.05 * face + 0.3 * bolts) - 0.2 * (1 - rail) * (np.abs(y_m - plinth) < 0.02)
    soot = smooth(y_m / H, 0.25, 1.0) * (0.7 + 0.3 * fbm(rng, base=3, octaves=4))
    brick = np.stack([0.50 + 0.10 * tint, 0.24 + 0.06 * tint, 0.15 + 0.04 * tint], -1) * (0.8 + 0.35 * face[..., None])
    mort = np.array([0.30, 0.28, 0.25])
    col = brick * (1 - mortar[..., None]) + mort * mortar[..., None]
    col *= (1 - 0.5 * chips[..., None])
    iron = np.array([0.16, 0.15, 0.15]) * (0.8 + 0.4 * face[..., None]) + 0.08 * bolts[..., None]
    col = np.where(above[..., None], col, iron)
    col *= (1 - 0.8 * soot[..., None])
    rough = np.where(above, 0.9 - 0.1 * mortar, 0.6 - 0.2 * bolts) + 0.05 * soot
    if variant:
        # the B panel: a vertical iron tie strap with rivets, and a heat-scorched bloom beside it
        strap = (np.abs(UU - 0.62) < 0.035) & above
        r = np.zeros((N, N), np.float32)
        for t in np.linspace(0.18, 0.96, 12):
            d = disc(0.62 * N, (1 - t) * N, 7)
            r = np.maximum(r, np.sqrt(np.clip(1 - d ** 2, 0, 1)))
        h = np.where(strap, 0.85 + 0.25 * r, h)
        col = np.where(strap[..., None], np.array([0.14, 0.12, 0.11]) * (1 - 0.6 * soot[..., None]) + 0.07 * r[..., None], col)
        rough = np.where(strap, 0.55 - 0.15 * r, rough)
        scorch = smooth(1 - disc(0.3 * N, 0.45 * N, 260), 0.0, 0.8)
        col *= (1 - 0.6 * scorch[..., None])
        col += scorch[..., None] * np.array([0.10, 0.04, 0.0]) * 0.4
    name = "foundry-wall" + variant
    save(name, col, h, rough, 8)
    return panel_mesh(name, h, 0.012, "wall", grid=32)


BUILD = {"service-ceiling": service_ceiling, "foundry-ceiling": foundry_ceiling,
         "foundry-wall": lambda: foundry_wall(), "foundry-wall-b": lambda: foundry_wall("-b")}

if __name__ == "__main__":
    for name in sys.argv[1:] or BUILD:
        tris = BUILD[name]()
        print(f"{name}: {tris} triangles")
