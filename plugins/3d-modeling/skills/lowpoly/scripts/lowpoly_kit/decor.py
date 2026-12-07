"""Small supporting details: tufts, stones, flowers, mushrooms, acorns, fruit,
moss cushions, and raised ridges/patches that follow a surface.

Game asset packs make these small pieces read with a real shape and two
tones, not as single-color lumps: blades that curve and lighten toward the
tip, stones with a lit top, flowers with petals and a center, mushrooms with
a cap, gills and raised spots. Each builder returns (bm, roles): one role
per face, in face order, which the Asset methods map to palette colors.

Everything is closed geometry (no two-sided sheets), origin at the point the
docstring names, built at the origin and moved by the caller.
"""

import math
import random

import bmesh
from mathutils import Matrix, Vector

from .geo import (COLOR_LAYER, _recalc, build_blob, build_box, build_lathe, build_rock, build_tube, new_bm,
                  placement_matrix)


def _append(dst, src, role, roles, matrix=None):
    """Append src (freed) to dst, one role for all its faces."""
    if matrix is not None:
        bmesh.ops.transform(src, matrix=matrix, verts=src.verts)
    vmap = {v: dst.verts.new(v.co) for v in src.verts}
    for f in src.faces:
        dst.faces.new([vmap[v] for v in f.verts])
        roles.append(role)
    src.free()


def _append_roles(dst, src, src_roles, roles, matrix=None):
    if matrix is not None:
        bmesh.ops.transform(src, matrix=matrix, verts=src.verts)
    vmap = {v: dst.verts.new(v.co) for v in src.verts}
    for f, r in zip(src.faces, src_roles):
        dst.faces.new([vmap[v] for v in f.verts])
        roles.append(r)
    src.free()


def _roles_by_normal(bm, up=0.5, down=-0.3, names=("top", "side", "under")):
    bm.normal_update()
    out = []
    for f in bm.faces:
        nz = f.normal.z
        out.append(names[0] if nz > up else names[2] if nz < down else names[1])
    return out


def _orient(normal):
    """Rotation matrix taking +Z to `normal`."""
    n = Vector(normal).normalized()
    return n.to_track_quat("Z", "Y").to_matrix().to_4x4()


# ------------------------------------------------------------------ blades
def blades(height=0.22, count=6, spread=0.08, width=0.045, lean=0.4, rng=None, segments=2):
    """Grass tuft: `count` curved, tapering, slightly twisted blades of
    triangular cross-section fanned out from one spot. Origin at the base;
    the base sits 2 cm below z = 0 so it never floats. ~10 tris a blade.
    Roles: 'base' (lower half), 'tip' (upper half: the lighter tone)."""
    rng = rng or random.Random(0)
    bm = new_bm()
    roles = []
    segments = max(1, int(segments))
    for b in range(int(count)):
        ang = 2 * math.pi * b / count + rng.uniform(-0.5, 0.5)
        d = Vector((math.cos(ang), math.sin(ang), 0.0))
        side = Vector((-d.y, d.x, 0.0))
        r0 = rng.uniform(0.0, spread * 0.5)
        base = d * r0 + Vector((0, 0, -0.02))
        h = height * rng.uniform(0.55, 1.0)
        out = h * lean * rng.uniform(0.6, 1.4)
        w = width * rng.uniform(0.8, 1.2)
        twist = rng.uniform(-0.5, 0.5)
        rings = []
        for k in range(segments):
            t = k / segments
            c = base + d * (out * t * t) + Vector((0, 0, (h + 0.02) * t))
            ww = w * (1.0 - 0.5 * t)
            sd = side * math.cos(twist * t) + d * math.sin(twist * t)
            fwd = d * math.cos(twist * t) - side * math.sin(twist * t)
            pts = (c + sd * ww / 2, c - sd * ww / 2, c - fwd * ww * 0.45)
            rings.append([bm.verts.new(p) for p in pts])
        tip = bm.verts.new(base + d * out + Vector((0, 0, h + 0.02)))
        r = rings[0]
        bm.faces.new((r[0], r[2], r[1]))
        roles.append("base")
        for k in range(segments - 1):
            a_, b_ = rings[k], rings[k + 1]
            for i in range(3):
                j = (i + 1) % 3
                bm.faces.new((a_[i], a_[j], b_[j], b_[i]))
                roles.append("base" if (k + 1) / segments <= 0.5 else "tip")
        top = rings[-1]
        for i in range(3):
            bm.faces.new((top[i], top[(i + 1) % 3], tip))
            roles.append("tip" if segments > 1 else "base")
    _recalc(bm)
    return bm, roles


# ------------------------------------------------------------------ stones
def stone(size, rng=None, cuts=6):
    """Faceted stone (cut icosphere, flat seat), origin at the bottom
    center. Roles by facing: 'top' (lit, nz > 0.5), 'side', 'under'."""
    bm = build_rock(size, cuts, rng or random.Random(0))
    return bm, _roles_by_normal(bm)


def cushion(size, rng=None, lumps=4):
    """Moss / snow patch: a few low, overlapping domes spread over an
    irregular oval of `size` (x, y, height), origin at the center of its
    flat base (sink it a little into what it sits on). Reads as a soft
    patch, not a ball. Roles 'top', 'side', 'under'."""
    rng = rng or random.Random(0)
    sx, sy, sz = size
    bm = new_bm()
    roles = []
    for k in range(max(1, int(lumps))):
        if k == 0:
            cx = cy = 0.0
            f = 1.0
        else:
            ang = 2 * math.pi * k / (lumps - 1) + rng.uniform(-0.5, 0.5)
            cx, cy = 0.3 * sx * math.cos(ang), 0.3 * sy * math.sin(ang)
            f = rng.uniform(0.5, 0.7)
        d = build_blob((sx * 0.62 * f, sy * 0.62 * f, 2 * sz * f * rng.uniform(0.8, 1.0)), 0, 0.16, 1.0, rng)
        _append_roles(bm, d, _roles_by_normal(d, up=0.55, down=-0.6), roles, Matrix.Translation((cx, cy, 0)))
    return bm, roles


def pebble(size, rng=None):
    bm = build_blob(size, 0, 0.14, None, rng or random.Random(0))
    bmesh.ops.translate(bm, vec=(0, 0, size[2] * 0.3), verts=bm.verts)
    return bm, _roles_by_normal(bm)


# ----------------------------------------------------------------- flowers
def flower(height=0.18, head=0.09, petals=5, leaves=2, rng=None):
    """Small flower: curved stem, `leaves` leaf blades at the foot, a star
    head of `petals` cupped petals with a raised center, tilted a little.
    Origin at the base. ~60-70 tris. Roles 'stem', 'leaf', 'petal', 'center'."""
    rng = rng or random.Random(0)
    bm = new_bm()
    roles = []
    sbm, _ = blades(height, 1, 0.0, 0.022, 0.12, rng, segments=2)
    top = max(sbm.verts, key=lambda v: v.co.z).co.copy()
    _append(bm, sbm, "stem", roles)
    if leaves:
        lbm, _ = blades(height * 0.45, int(leaves), 0.02, 0.05, 0.9, rng, segments=2)
        _append(bm, lbm, "leaf", roles)
    # star head built flat at the origin, then tilted and moved onto the stem
    hb = new_bm()
    P = int(petals)
    tips_t, tips_b, notches, angs = [], [], [], []
    for k in range(P):
        a = 2 * math.pi * k / P + rng.uniform(-0.08, 0.08)
        r = head / 2 * rng.uniform(0.9, 1.05)
        x, y = r * math.cos(a), r * math.sin(a)
        # each petal tip has a little thickness (top and bottom point), so
        # the top and the bottom never share a triangle
        tips_t.append(hb.verts.new((x, y, 0.15 * head)))
        tips_b.append(hb.verts.new((x, y, 0.11 * head)))
        an = a + math.pi / P
        notches.append(hb.verts.new((0.16 * head * math.cos(an), 0.16 * head * math.sin(an), 0.0)))
        angs.append(an)
    # small inner rings at the notch angles, above and below (no hub fans)
    in_t = [hb.verts.new((0.07 * head * math.cos(a), 0.07 * head * math.sin(a), 0.06 * head)) for a in angs]
    in_b = [hb.verts.new((0.07 * head * math.cos(a), 0.07 * head * math.sin(a), -0.08 * head)) for a in angs]
    for k in range(P):
        left, right = notches[(k - 1) % P], notches[k]
        # fans from each tip (top and bottom differ: no shared diagonal)
        it_l, it_r, ib_l, ib_r = in_t[(k - 1) % P], in_t[k], in_b[(k - 1) % P], in_b[k]
        hb.faces.new((tips_t[k], right, it_r))
        hb.faces.new((tips_t[k], it_r, it_l))
        hb.faces.new((tips_t[k], it_l, left))
        hb.faces.new((tips_b[k], left, ib_l))
        hb.faces.new((tips_b[k], ib_l, ib_r))
        hb.faces.new((tips_b[k], ib_r, right))
        hb.faces.new((left, tips_b[k], tips_t[k]))
        hb.faces.new((tips_t[k], tips_b[k], right))
    hb.faces.new(in_t)
    hb.faces.new(list(reversed(in_b)))
    _recalc(hb)
    head_roles = ["petal"] * len(hb.faces)
    cbm = build_lathe([(0.17 * head, 0.0), (0.12 * head, 0.1 * head), (0.0, 0.13 * head)], 5)
    _append_roles(hb, cbm, ["center"] * len(cbm.faces), head_roles)
    axis = Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), 0.0))
    if axis.length < 1e-3:
        axis = Vector((1.0, 0.0, 0.0))
    tilt = Matrix.Rotation(math.radians(rng.uniform(8, 25)), 4, axis.normalized())
    _append_roles(bm, hb, head_roles, roles, Matrix.Translation(top + Vector((0, 0, 0.005))) @ tilt)
    _recalc(bm)
    return bm, roles


# --------------------------------------------------------------- mushrooms
def mushroom(size=0.12, spots=3, lean=0.0, rng=None):
    """Toadstool: slightly bulged stem, domed cap with a turned rim, gills
    under the cap, `spots` raised spots on it. size = cap diameter; the stem
    is ~0.8 x as tall. Origin at the stem foot (2 cm below z = 0). ~100-140
    tris. Roles 'stem', 'cap', 'gills', 'spot'."""
    rng = rng or random.Random(0)
    bm = new_bm()
    roles = []
    R = size / 2
    h = size * rng.uniform(0.7, 0.9)
    stem = build_lathe([(0.34 * R, -0.02), (0.4 * R, 0.3 * h), (0.3 * R, h + 0.1 * R)], 6)
    _append(bm, stem, "stem", roles)
    cap = build_lathe([(0.25 * R, h), (R, h + 0.1 * R), (1.04 * R, h + 0.3 * R), (0.8 * R, h + 0.68 * R),
                       (0.38 * R, h + 0.92 * R), (0.0, h + 0.98 * R)], 8, offset=rng.uniform(0, 1))
    cap_roles = _roles_by_normal(cap, up=-0.2, down=-0.2, names=("cap", "cap", "gills"))
    _append_roles(bm, cap, cap_roles, roles)
    a0 = rng.uniform(0, 2 * math.pi)
    for k in range(int(spots)):
        if k == 0:
            rr, zz, ang = 0.18 * R, h + 0.96 * R, a0
        else:
            rr, zz = 0.68 * R, h + 0.78 * R
            ang = a0 + 2 * math.pi * k / max(int(spots) - 1, 1) + rng.uniform(-0.4, 0.4)
        p = Vector((rr * math.cos(ang), rr * math.sin(ang), zz))
        nrm = Vector((p.x / R, p.y / R, (zz - h) / R + 0.2)).normalized()
        sr = R * rng.uniform(0.15, 0.22)
        sp = build_lathe([(sr, -0.02 * R), (sr * 0.75, 0.06 * R)], 5)
        _append(bm, sp, "spot", roles, Matrix.Translation(p) @ _orient(nrm))
    if lean:
        bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0),
                         matrix=Matrix.Rotation(math.radians(lean), 3, Vector((math.cos(a0), math.sin(a0), 0))))
    _recalc(bm)
    return bm, roles


# ------------------------------------------------------------ nuts & fruit
def _acorn_one(s, rng):
    """One acorn as games draw it, origin at the stem top, hanging -Z.
    s = length from the nut tip to the top of the cap."""
    bm = new_bm()
    roles = []
    # nut: taller than wide, egg-shaped, a small pointed tip (darker)
    nut = build_lathe([(0.0, 0.0), (0.08 * s, 0.04 * s), (0.26 * s, 0.2 * s), (0.32 * s, 0.44 * s),
                       (0.3 * s, 0.62 * s)], 6, cap_top=True)
    nut_roles = ["tip" if f.calc_center_median().z < 0.06 * s else "nut" for f in nut.faces]
    _append_roles(bm, nut, nut_roles, roles)
    # cap: a wider domed cup with an overhanging lip, bumpy (scaly) top;
    # starts inside the nut so there is no gap under the lip
    prof = [(0.27 * s, 0.6 * s), (0.36 * s, 0.585 * s), (0.39 * s, 0.66 * s), (0.31 * s, 0.81 * s),
            (0.0, 0.95 * s)]
    cap = build_lathe(prof, 6, offset=0.5, cap_bottom=False)
    for v in cap.verts:
        z = v.co.z / s
        if 0.75 < z < 0.85 or 0.63 < z < 0.69:       # scales: uneven rings
            k = 1 + rng.uniform(-0.07, 0.07)
            v.co.x *= k
            v.co.y *= k
    _append(bm, cap, "cap", roles)
    # stem: a stalk with a slight bend (long enough to fan out in a cluster)
    st = build_lathe([(0.05 * s, 0.93 * s), (0.034 * s, 1.25 * s)], 3)
    bend = Matrix.Translation((0, 0, 0.93 * s)) @ Matrix.Rotation(math.radians(rng.uniform(8, 18)), 4, "X") \
        @ Matrix.Translation((0, 0, -0.93 * s))
    _append(bm, st, "stem", roles, bend)
    bmesh.ops.translate(bm, vec=(0, 0, -1.25 * s), verts=bm.verts)
    return bm, roles


def acorn(size=0.12, rng=None, n=1):
    """Acorn, or a cluster of n (2-3) on one twig, as games draw them: an
    egg-shaped nut with a dark tip under a wider, domed, bumpy cup with an
    overhanging lip, and a bent stalk. Origin at the stem top (the twig top
    for a cluster): it hangs down -Z. ~95 tris each. Roles 'nut', 'tip',
    'cap', 'stem'."""
    rng = rng or random.Random(0)
    n = max(1, int(n))
    if n == 1:
        bm, roles = _acorn_one(size, rng)
        _recalc(bm)
        return bm, roles
    bm = new_bm()
    roles = []
    base = rng.uniform(0, 360)
    for i in range(n):
        one, r1 = _acorn_one(size * rng.uniform(0.85, 1.0), rng)
        az = math.radians(base + 360.0 * i / n + rng.uniform(-20, 20))
        tilt = math.radians(rng.uniform(36, 46))      # fan out from the twig: caps touch, never cut
        m = Matrix.Rotation(az, 4, "Z") @ Matrix.Rotation(tilt, 4, "X")
        _append_roles(bm, one, r1, roles, m)
    twig = build_lathe([(0.06 * size, 0.0), (0.045 * size, 0.3 * size)], 4)
    _append(bm, twig, "stem", roles)
    _recalc(bm)
    return bm, roles


# ----------------------------------------------------------------- beards
# (x, depth behind the face front, z below the anchor, radius, length, tilt
#  forward, flare out, role): back row darker for depth, front row main
_LOCKS = [
    (0.06, -0.01, -0.095, 0.085, 0.26, -16, -6, "back"),
    (-0.06, -0.01, -0.095, 0.085, 0.25, -16, 6, "back"),
    (0.19, 0.02, -0.065, 0.08, 0.21, -10, -18, "back"),
    (-0.19, 0.02, -0.065, 0.08, 0.22, -10, 18, "back"),
    (0.0, -0.055, -0.075, 0.1, 0.33, -24, 0, "front"),
    (0.105, -0.045, -0.07, 0.09, 0.28, -20, -12, "front"),
    (-0.105, -0.045, -0.07, 0.09, 0.29, -20, 12, "front"),
]


def beard(width=0.4, length=0.37, moustache=True, rng=None):
    """Bushy beard as games draw it: a volume, never a flat cut-out. A jaw
    mask standing out of the face, a dark round core under the chin, seven
    lathed locks (bulging, then pointed) hanging down and forward and
    flaring out, back row darker, and two tapered moustache tubes sweeping
    out and down. Origin = under the nose on the face front (the face looks
    down -Y); width = head width; length = how far the longest lock reaches
    below the origin. ~330 tris. Roles 'mask', 'core', 'back', 'front',
    'moustache'."""
    rng = rng or random.Random(0)
    sx, sl = width / 0.4, length / 0.37
    bm = new_bm()
    roles = []
    mask = build_box((width + 0.05 * sx, 0.1 * sx, 0.18 * sx), 0.02 * sx)
    _append(bm, mask, "mask", roles, Matrix.Translation((0, 0.005 * sx, -0.14 * sx)))
    core = build_blob((0.42 * sx, 0.24 * sx, 0.24 * sl), 0, 0.05, None, rng)
    _append(bm, core, "core", roles, Matrix.Translation((0, 0.05 * sx, -0.165 * max(sl, 0.6))))
    for i, (x, dy, dz, r, h, tilt, flare, role) in enumerate(_LOCKS):
        r, h = r * sx, h * sl * rng.uniform(0.92, 1.06)
        lock = build_lathe([(0.85 * r, 0.0), (r, 0.3 * h), (0.62 * r, 0.72 * h), (0.0, h)], 5, offset=0.4 * i)
        m = placement_matrix((x * sx, dy * sx, dz * sx), (180 + tilt, flare + rng.uniform(-3, 3), 0))
        _append(bm, lock, role, roles, m)
    if moustache:
        for side in (1, -1):
            path = [(0.0, -0.045 * sx, 0.0), (0.08 * side * sx, -0.05 * sx, -0.01 * sx),
                    (0.155 * side * sx, -0.04 * sx, -0.045 * sx), (0.21 * side * sx, -0.025 * sx, -0.1 * sx)]
            tube = build_tube([Vector(q) for q in path], [0.047 * sx, 0.044 * sx, 0.032 * sx, 0.012 * sx], 5)
            _append(bm, tube, "moustache", roles)
    _recalc(bm)
    return bm, roles


def fruit(size=0.2, leaf=True, rng=None):
    """Round fruit (apple, pear-ish when squashed by the caller): faceted
    body with a top dimple, stem and an optional leaf. Origin at the stem
    top: it hangs down -Z. ~40 tris. Roles 'fruit', 'stem', 'leaf'."""
    rng = rng or random.Random(0)
    bm = new_bm()
    roles = []
    body = build_blob((size, size, size * 0.9), 0, 0.06, None, rng)
    top = max(body.verts, key=lambda v: v.co.z)
    top.co.z -= 0.12 * size                     # dimple where the stem sits
    _append(bm, body, "fruit", roles)
    st = build_lathe([(0.035 * size, 0.3 * size), (0.025 * size, 0.62 * size)], 4)
    _append(bm, st, "stem", roles, Matrix.Rotation(math.radians(rng.uniform(-15, 15)), 4, "X"))
    if leaf:
        lb = new_bm()
        L, W, T = 0.42 * size, 0.17 * size, 0.02 * size
        pts = [(0, 0), (W / 2, L * 0.45), (0, L), (-W / 2, L * 0.45)]
        bot = [lb.verts.new((x, y, -T / 2)) for x, y in pts]
        tp = [lb.verts.new((x, y, T / 2 + (0.03 * size if y == L * 0.45 else 0))) for x, y in pts]
        lb.faces.new(list(reversed(bot)))
        lb.faces.new(tp)
        for i in range(4):
            j = (i + 1) % 4
            lb.faces.new((bot[i], bot[j], tp[j], tp[i]))
        _recalc(lb)
        m = (Matrix.Translation((0, 0, 0.52 * size)) @ Matrix.Rotation(math.radians(rng.uniform(0, 360)), 4, "Z")
             @ Matrix.Rotation(math.radians(-35), 4, "X"))
        _append(bm, lb, "leaf", roles, m)
    bmesh.ops.translate(bm, vec=(0, 0, -0.62 * size), verts=bm.verts)
    _recalc(bm)
    return bm, roles


# ------------------------------------------------------ surface-following
def ridge(rows, heights, sink=0.004):
    """Raised strip from surface samples. rows: [(points_across, normal)]
    along the path, points on the surface; heights: one per row. Closed
    solid: top follows the surface offset by the height, base sunk `sink`
    under it. Roles all 'ridge'."""
    bm = new_bm()
    sections = []
    for (pts, nrm), h in zip(rows, heights):
        base_l = pts[0] - nrm * sink
        base_r = pts[-1] - nrm * sink
        tops = [p + nrm * h for p in pts]
        sec = [base_l] + tops + [base_r]
        sections.append([bm.verts.new(p) for p in sec])
    m = len(sections[0])
    for a_, b_ in zip(sections[:-1], sections[1:]):
        for i in range(m):
            j = (i + 1) % m
            bm.faces.new((a_[i], a_[j], b_[j], b_[i]))
    bm.faces.new(list(reversed(sections[0])))
    bm.faces.new(sections[-1])
    _recalc(bm)
    return bm, ["ridge"] * len(bm.faces)


def resample(points, n):
    """n points evenly spaced by arc length along a polyline."""
    pts = [Vector(p) for p in points]
    seg = [(b - a).length for a, b in zip(pts, pts[1:])]
    total = sum(seg)
    if total < 1e-9 or n < 2:
        return pts[:1] * max(n, 1)
    out = []
    for k in range(n):
        d = total * k / (n - 1)
        acc = 0.0
        for i, L in enumerate(seg):
            if acc + L >= d - 1e-9 or i == len(seg) - 1:
                t = 0.0 if L < 1e-9 else min(1.0, max(0.0, (d - acc) / L))
                out.append(pts[i].lerp(pts[i + 1], t))
                break
            acc += L
    return out


def set_colors(bm, roles, index_of):
    """Write palette indices (index + 1) into the color layer from roles;
    index_of: {role: index + 1}. Roles not in it keep their color."""
    lay = bm.faces.layers.int[COLOR_LAYER]
    for f, r in zip(bm.faces, roles):
        if r in index_of:
            f[lay] = index_of[r]


def merge_painted(dst, src, matrix=None):
    """Append src (freed) to dst keeping its per-face colors."""
    if matrix is not None:
        bmesh.ops.transform(src, matrix=matrix, verts=src.verts)
    ls = src.faces.layers.int[COLOR_LAYER]
    ld = dst.faces.layers.int[COLOR_LAYER]
    vmap = {v: dst.verts.new(v.co) for v in src.verts}
    for f in src.faces:
        nf = dst.faces.new([vmap[v] for v in f.verts])
        nf[ld] = f[ls]
    src.free()
