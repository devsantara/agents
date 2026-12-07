"""Relations: how the parts of an asset hold together, at rest and in motion.

The mesh checks (check.py) judge one mesh. The failures players and art
directors notice first are between parts: a lantern that floats a few
centimetres under its arm, a chair leg that stops short of the floor, a rail
that pokes out of the far side of its post, a door that swings through its own
frame, a foot that sinks into the ground at every step, two faces in one plane
that flicker. A builder writing code sees none of them from the default
elevated camera; ambient occlusion fills the gap and the shared material hides
the pass-through.

Everything here works on the parts before they are joined (static) and on the
joined, skinned mesh while each clip plays (motion). Every part is split into
its shells (connected pieces), so a dressing part made of many stones is
checked stone by stone.

static(asset)  -> contacts, floating shells, supports that hover above the
                  ground, members that poke out of the far face of what they
                  join, z-fighting faces, tile dressing that crosses the tile
                  edge, declared dimensions (a.dim)
motion(asset)  -> per clip: collisions that appear while it plays, contacts
                  that open, parts that sink into the ground, per moving bone
                  its pivot, axis and angle, wheel wobble, foot plants, drift
"""

import math

import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

TOUCH = 0.01        # parts closer than this touch: a 1 cm gap vanishes at the game camera
HOVER = 0.15        # a support whose foot stops this close above the ground should reach it
SINK = 0.02         # a moving part may dip this far into the ground before it shows
COLLIDE = 0.01      # extra penetration during a clip that reads as one part passing through another
SEPARATE = 0.02     # parts touching at rest that drift further apart than this during a clip
POKE_MIN, POKE_MAX = 0.005, 0.035  # a member end this far out of the far face is a sloppy overshoot
ZF_DIST, ZF_AREA = 5e-4, 1e-4      # coplanar within 0.5 mm over more than 1 cm^2 flickers
LIMIT = 10          # messages per kind


# ------------------------------------------------------------------ shells
class Shell:
    """One connected piece of a part, in asset space."""

    def __init__(self, part, k, n, vidx, co, faces, off, closed):
        self.part = part
        self.k = k
        self.name = part.name if n == 1 else f"{part.name}#{k + 1}"
        self.vidx = vidx            # indices into part.bm.verts
        self.co = co                # [Vector]
        self.faces = faces          # [(local indices)]
        self.off = off              # per vertex even-offset direction (inflation)
        self.closed = closed
        arr = np.array([c[:] for c in co])
        self.lo, self.hi = arr.min(axis=0), arr.max(axis=0)
        self.center = (self.lo + self.hi) / 2
        self.bone = None
        self._trees = {}

    def tree(self, inflate=0.0):
        t = self._trees.get(inflate)
        if t is None:
            co = self.co if not inflate else [c + o * inflate for c, o in zip(self.co, self.off)]
            t = BVHTree.FromPolygons(co, self.faces)
            self._trees[inflate] = t
        return t

    def at(self):
        return "(" + ", ".join(f"{v:.2f}" for v in self.center) + ")"


def shells_of(part):
    bm = part.bm
    lay = bm.faces.layers.int.get("lp_color")
    bm.verts.ensure_lookup_table()
    bm.verts.index_update()
    bm.normal_update()
    n = len(bm.verts)
    parent = list(range(n))

    def find(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i

    for e in bm.edges:
        a, b = find(e.verts[0].index), find(e.verts[1].index)
        if a != b:
            parent[a] = b
    groups = {}
    for v in bm.verts:
        groups.setdefault(find(v.index), []).append(v.index)
    faces = {}
    for f in bm.faces:
        faces.setdefault(find(f.verts[0].index), []).append(f)
    roots = sorted((r for r in groups if r in faces), key=lambda r: min(groups[r]))
    out = []
    for k, r in enumerate(roots):
        vidx = groups[r]
        local = {vi: i for i, vi in enumerate(vidx)}
        co, off = [], []
        for vi in vidx:
            v = bm.verts[vi]
            co.append(v.co.copy())
            dots = [v.normal.dot(f.normal) for f in v.link_faces] or [1.0]
            off.append(v.normal * (1.0 / max(min(dots), 0.35)))
        fl = [tuple(local[v.index] for v in f.verts) for f in faces[r]]
        closed = all(len(e.link_faces) == 2 for f in faces[r] for e in f.edges)
        sh = Shell(part, k, len(roots), vidx, co, fl, off, closed)
        sh.colors = [f[lay] for f in faces[r]] if lay is not None else None
        out.append(sh)
    return out


def _reach(adj, seeds, cut=()):
    """Shells connected to `seeds` through contacts, minus the `cut` pairs."""
    cut = set(cut)
    held, stack = set(seeds), list(seeds)
    while stack:
        i = stack.pop()
        for j in adj[i]:
            if j not in held and (min(i, j), max(i, j)) not in cut:
                held.add(j)
                stack.append(j)
    return held


def _boxes_near(a, b, pad):
    return bool(np.all(a.lo - pad <= b.hi) and np.all(b.lo - pad <= a.hi))


_RAYS = (Vector((0.3141, 0.2718, 0.9083)).normalized(), Vector((-0.6234, 0.7071, -0.3338)).normalized())


def _parity(t, p):
    """Ray parity: True when p is inside the closed mesh of tree t. Two rays
    must agree, so a ray grazing an edge cannot flip the answer."""
    for d in _RAYS:
        n, o = 0, p.copy()
        for _ in range(64):
            loc, _, _, _ = t.ray_cast(o, d)
            if loc is None:
                break
            n += 1
            o = loc + d * 1e-5
        if n % 2 == 0:
            return False
    return True


def _inside(sh, p):
    """p inside the closed shell. The nearest face's normal is fast but can
    point the wrong way near a concave edge (an L-shaped or notched piece), so
    a ray parity test confirms it."""
    if not sh.closed:
        return False
    t = sh.tree()
    loc, nrm, _, _ = t.find_nearest(p)
    return loc is not None and (p - loc).dot(nrm) < 0 and _parity(t, p)


def touching(a, b, tol=TOUCH):
    """True when the shells intersect, lie within `tol` of each other, or one
    sits inside the other."""
    if not _boxes_near(a, b, tol):
        return False
    ta, tb = a.tree(), b.tree()
    if ta.overlap(tb):
        return True
    if tol and (a.tree(tol).overlap(tb) or ta.overlap(b.tree(tol))):
        return True
    if np.all(a.lo >= b.lo) and np.all(a.hi <= b.hi) and _inside(b, a.co[0]):
        return True
    if np.all(b.lo >= a.lo) and np.all(b.hi <= a.hi) and _inside(a, b.co[0]):
        return True
    return False


def distance(a, b, cap=1.0):
    """Approximate smallest distance between two shells (vertex to surface)."""
    best = cap
    for x, y in ((a, b), (b, a)):
        t = y.tree()
        step = max(1, len(x.co) // 200)
        for c in x.co[::step]:
            loc, _, _, d = t.find_nearest(c, best)
            if loc is not None and d < best:
                best = d
    return best


def _cm(m):
    return f"{m * 100:.1f} cm" if m < 0.1 else f"{m:.2f} m"


# ------------------------------------------------------------------ static
def static(asset):
    """Contacts and part-level problems of an asset's parts. Returns a dict
    with 'errors', 'warnings', 'summary' and 'parts' (for report.json); also
    keeps the shells on the asset for motion()."""
    shells = []
    for p in asset.parts:
        shells += shells_of(p)
    asset._shells = shells
    n = len(shells)
    pivot = asset.pivot
    ground = 0.0 if pivot in ("base", "tile", "cell") else None
    errors, warnings = [], []

    # contacts (pairs whose boxes are near, then exact)
    order = np.argsort([s.lo[0] for s in shells])
    adj = [set() for _ in range(n)]
    for ii, i in enumerate(order):
        a = shells[i]
        for j in order[ii + 1:]:
            b = shells[j]
            if b.lo[0] - TOUCH > a.hi[0]:
                break
            if touching(a, b):
                adj[i].add(int(j))
                adj[int(j)].add(int(i))
    asset._adj = adj

    # what holds what: the ground (base, tile) or the main shell (tools, hats, pickups)
    loose = {i for i, s in enumerate(shells) if getattr(s.part, "loose_reason", None)}
    if ground is not None:
        seeds = {i for i, s in enumerate(shells) if s.lo[2] <= ground + TOUCH}
    else:
        seeds = set()
    if not seeds and shells:
        vol = [float(np.prod(np.maximum(s.hi - s.lo, 1e-3))) for s in shells]
        seeds = {int(np.argmax(vol))}
    held = _reach(adj, seeds | loose)
    asset._seeds, asset._loose, asset._held = seeds, loose, held
    floating = [i for i in range(n) if i not in held]
    comps, seen = [], set()
    for i in floating:
        if i in seen:
            continue
        comp, st = [], [i]
        seen.add(i)
        while st:
            k = st.pop()
            comp.append(k)
            for j in adj[k]:
                if j not in seen and j not in held:
                    seen.add(j)
                    st.append(j)
        comps.append(comp)
    what = "the ground" if ground is not None else f"the main part '{shells[next(iter(seeds))].name}'" if shells else ""
    for comp in comps[:LIMIT]:
        names = [shells[k].name for k in comp]
        best = (9.0, None)
        for k in comp[:6]:
            for j in held:
                if _boxes_near(shells[k], shells[j], 0.5):
                    d = distance(shells[k], shells[j], best[0])
                    if d < best[0]:
                        best = (d, shells[j].name)
        lead = f"'{names[0]}' at {shells[comp[0]].at()}" + (f" (with {len(names) - 1} touching it)" if len(names) > 1 else "")
        near = f": the nearest held part, '{best[1]}', is {_cm(best[0])} away" if best[1] else ""
        errors.append(f"floating: {lead} touches nothing that connects to {what}{near}. Move it into contact "
                      f"(overlap a few mm), join it (a.beam ends=, part.meet), or mark it part.loose('why') "
                      f"if it really floats")
    if len(comps) > LIMIT:
        errors.append(f"floating: {len(comps) - LIMIT} more floating groups")

    # supports that stop just above the ground with nothing under them
    hover = []
    if pivot in ("base", "cell"):
        for i, s in enumerate(shells):
            if i in loose or not (TOUCH < s.lo[2] <= HOVER):
                continue
            if any(shells[j].lo[2] < s.lo[2] - TOUCH for j in adj[i]):
                continue          # it is carried by something that goes lower (a stretcher between legs)
            hover.append(i)
            if len(hover) <= LIMIT:
                errors.append(f"hovering: '{s.name}' stops {_cm(float(s.lo[2]))} above the ground with nothing "
                              f"under it (a leg, wheel, post or foot that misses the floor): run it down to z=0 "
                              f"(a straight part: part.meet((0, 0, 1), end=(x, y, 0))), or, if it hangs from "
                              f"above, keep it at least {HOVER * 100:.0f} cm clear")
        if len(hover) > LIMIT:
            errors.append(f"hovering: {len(hover) - LIMIT} more")

    # branch bases must start inside what they grow from
    for i, s in enumerate(shells):
        root = getattr(s.part, "root_point", None)
        if root is None or s.k:
            continue
        r = Vector(root)
        ok = False
        for j in range(n):
            if shells[j].part is s.part:
                continue
            if _boxes_near(shells[j], s, 0.3) and not shells[j].part.two_sided:
                loc, nrm, _, d = shells[j].tree().find_nearest(r)
                if loc is not None and (d <= TOUCH or (r - loc).dot(nrm) < 0):
                    ok = True
                    break
        if not ok:
            warnings.append(f"unrooted: '{s.name}' starts at {tuple(round(c, 2) for c in r)}, outside the trunk "
                            f"or limb it grows from: start it inside that part")

    pokes = _pokes(asset, shells, warnings, ground)
    zf = _zfight(shells, warnings)
    if pivot == "tile" and shells:
        main = max(shells, key=lambda s: float(np.prod(np.maximum(s.hi - s.lo, 1e-3))))
        hx, hy = (main.hi[0] - main.lo[0]) / 2, (main.hi[1] - main.lo[1]) / 2
        cross = [s for s in shells if s is not main and (s.lo[0] < -hx - 0.002 or s.hi[0] > hx + 0.002
                                                         or s.lo[1] < -hy - 0.002 or s.hi[1] > hy + 0.002)]
        for s in cross[:LIMIT]:
            warnings.append(f"tile edge: '{s.name}' at {s.at()} crosses the tile border; the neighbour tile will "
                            f"cut it in half: keep dressing inside the border")
    dims, dim_errors = _dims(asset)
    errors += dim_errors

    parts = []
    by_part = {}
    for i, s in enumerate(shells):
        by_part.setdefault(s.part.name, []).append(i)
    for p in asset.parts:
        idx = by_part.get(p.name, [])
        if not idx:
            continue
        lo = np.min([shells[i].lo for i in idx], axis=0)
        hi = np.max([shells[i].hi for i in idx], axis=0)
        touch = sorted({shells[j].part.name for i in idx for j in adj[i]} - {p.name})
        info = {"name": p.name, "bone": p.bone or (p.chain[0] if p.chain else None), "shells": len(idx),
                "tris": p.tris, "lo": [round(float(v), 4) for v in lo], "hi": [round(float(v), 4) for v in hi],
                "touches": touch}
        if getattr(p, "axis", None):
            info["axis"] = [[round(c, 4) for c in p.axis[0]], [round(c, 4) for c in p.axis[1]]]
        if getattr(p, "loose_reason", None):
            info["loose"] = p.loose_reason
        if len(idx) > 1:
            info["floating_shells"] = [shells[i].name for i in idx if i in floating]
        parts.append(info)
    summary = {"parts": len(asset.parts), "shells": n, "floating": len(floating), "hovering": len(hover),
               "pokes": pokes, "zfight": zf}
    return {"errors": errors, "warnings": warnings, "summary": summary, "parts": parts, "dims": dims,
            "floating": [shells[i].name for i in floating], "hovering": [shells[i].name for i in hover]}


def _pokes(asset, shells, warnings, ground=None):
    """A member whose end runs a little out of the far face of the part it
    passes through: the sloppy overshoot of a rail through its end post.
    Measured on the member's real end vertices."""
    from . import joinery
    found = {}
    for p in asset.parts:
        if p.two_sided or len(p.bm.verts) < 4:
            continue
        try:
            c, d, half, cross = joinery.member_axis(p)
        except Exception:
            continue
        if not (2 * half >= 0.12 and 2 * half >= 3 * cross):
            continue
        cos_ = [v.co.copy() for v in p.bm.verts]
        for sgn in (1, -1):
            D = d * sgn
            proj = [(v - c).dot(D) for v in cos_]
            far = max(proj)
            ends = [v for v, t in zip(cos_, proj) if t >= far - max(cross, 0.02)]
            cap = sum(ends, Vector((0, 0, 0))) / len(ends)     # middle of the real end
            cap = c + D * (cap - c).dot(D)                      # on the axis: the member passes through q
            for q in shells:
                if q.part is p or not q.closed:
                    continue
                for v in (cap,):
                    if not (np.all(q.lo - POKE_MAX <= np.array(v[:])) and np.all(np.array(v[:]) <= q.hi + POKE_MAX)):
                        continue
                    if ground is not None and v.z < ground + 0.005:
                        continue          # below the ground: nobody sees it
                    if _inside(q, v):
                        continue
                    t = q.tree()
                    loc, nrm, _, dist = t.ray_cast(v, -D, POKE_MAX)
                    if loc is None or nrm.dot(D) < 0.3 or dist < POKE_MIN:
                        continue
                    loc2, nrm2, _, thick = t.ray_cast(loc - D * 1e-4, -D, 2.0)
                    if loc2 is None or nrm2.dot(D) > -0.3:
                        continue
                    if (loc2 - c).dot(D) < -half + 1e-3:
                        continue          # the member starts inside q: not a pass-through
                    if dist <= min(POKE_MAX, max(0.015, 0.25 * thick)):
                        key = (p.name, q.name)
                        found[key] = max(found.get(key, 0.0), dist)
    items = sorted(found.items(), key=lambda kv: -kv[1])
    for (name, q), dist in items[:LIMIT]:
        warnings.append(f"poke-through: '{name}' runs {_cm(dist)} out of the far face of '{q}': stop it inside "
                        f"(a.beam ends=..., part.meet({q})) or let it run on clearly past it")
    return len(items)


def _poly2d(pts, n):
    u = Vector((1, 0, 0)) if abs(n.x) < 0.9 else Vector((0, 1, 0))
    u = (u - n * u.dot(n)).normalized()
    v = n.cross(u)
    return [(p.dot(u), p.dot(v)) for p in pts], u, v


def _clip_area(a, b):
    """Area of the intersection of two convex polygons (Sutherland-Hodgman)."""
    def area(poly):
        return 0.5 * sum(poly[i - 1][0] * poly[i][1] - poly[i][0] * poly[i - 1][1] for i in range(len(poly)))
    if area(a) < 0:
        a = a[::-1]
    if area(b) < 0:
        b = b[::-1]
    out = a
    for i in range(len(b)):
        if not out:
            return 0.0, []
        p1, p2 = b[i - 1], b[i]
        inp, out = out, []

        def side(q):
            return (p2[0] - p1[0]) * (q[1] - p1[1]) - (p2[1] - p1[1]) * (q[0] - p1[0])

        for j in range(len(inp)):
            cur, prev = inp[j], inp[j - 1]
            sc, sp = side(cur), side(prev)
            if sc >= 0:
                if sp < 0:
                    t = sp / (sp - sc)
                    out.append((prev[0] + t * (cur[0] - prev[0]), prev[1] + t * (cur[1] - prev[1])))
                out.append(cur)
            elif sp >= 0:
                t = sp / (sp - sc)
                out.append((prev[0] + t * (cur[0] - prev[0]), prev[1] + t * (cur[1] - prev[1])))
    return (abs(area(out)), out) if len(out) >= 3 else (0.0, [])


def _face_table(s):
    if getattr(s, "_ft", None) is not None:
        return s._ft
    tab = {}
    cols = getattr(s, "colors", None)
    for fi, f in enumerate(s.faces):
        pts = [s.co[i] for i in f]
        nrm = Vector((0, 0, 0))
        for i in range(len(pts)):
            a, b = pts[i], pts[(i + 1) % len(pts)]
            nrm += Vector(((a.y - b.y) * (a.z + b.z), (a.z - b.z) * (a.x + b.x), (a.x - b.x) * (a.y + b.y)))
        if nrm.length < 1e-9:
            continue
        nrm.normalize()
        key = tuple(round(c, 2) for c in nrm)
        lo = Vector([min(p[i] for p in pts) for i in range(3)])
        hi = Vector([max(p[i] for p in pts) for i in range(3)])
        tab.setdefault(key, []).append((nrm, nrm.dot(pts[0]), pts, lo, hi, cols[fi] if cols else None))
    s._ft = tab
    return tab


def flush_overlaps(a, b, others=()):
    """Faces of a and b that lie in one plane, face the same way, differ in
    color and overlap where it can be seen (not buried inside one of
    `others`). Returns the visible overlap area (m2)."""
    ta, tb = _face_table(a), _face_table(b)
    total = 0.0
    for key, fa in ta.items():
        fb = tb.get(key)
        if not fb:
            continue
        for na, da, pa, loa, hia, ca in fa:
            for nb, db, pb, lob, hib, cb in fb:
                if ca is not None and ca == cb:
                    continue          # one flat color: nothing to flicker between
                if na.dot(nb) < 0.9995 or abs(da - db) > ZF_DIST:
                    continue
                if any(loa[k] > hib[k] + 1e-4 or lob[k] > hia[k] + 1e-4 for k in range(3)):
                    continue
                pa2, u, v = _poly2d(pa, na)
                pb2, _, _ = _poly2d(pb, na)
                area, poly = _clip_area(pa2, pb2)
                if area <= 1e-6:
                    continue
                cx = sum(p[0] for p in poly) / len(poly)
                cy = sum(p[1] for p in poly) / len(poly)
                probe = u * cx + v * cy + na * (da + 0.003)
                if any(_near_pt(o, probe) and _inside(o, probe) for o in others):
                    continue          # buried: no one sees it
                total += area
    return total


def _near_pt(s, p):
    return bool(np.all(s.lo - 1e-3 <= np.array(p[:])) and np.all(np.array(p[:]) <= s.hi + 1e-3))


def _zfight(shells, warnings):
    """Faces of two different shells that lie in one plane, face the same
    way, differ in color and overlap in sight: the renderer cannot decide
    which is in front (flicker)."""
    found = []
    n = len(shells)
    closed = [s for s in shells if s.closed]
    for i in range(n):
        a = shells[i]
        for j in range(i + 1, n):
            b = shells[j]
            if not _boxes_near(a, b, 0.001):
                continue
            others = [o for o in closed if o is not a and o is not b and _boxes_near(o, a, 0.01)]
            hit = flush_overlaps(a, b, others)
            if hit > ZF_AREA:
                found.append((a.name, b.name, hit))
    found.sort(key=lambda f: -f[2])
    for x, y, area in found[:LIMIT]:
        warnings.append(f"z-fighting: '{x}' and '{y}' have overlapping faces in one plane ({area * 1e4:.0f} cm2) "
                        f"in two colors: they flicker in the engine; push one 1-2 cm out or in")
    return len(found)


def _dims(asset):
    out, errors = {}, []
    for label, value, lo, hi, at in getattr(asset, "dims", []):
        try:
            v = _measure(value, at)
        except Exception as e:
            errors.append(f"dim '{label}': could not measure ({type(e).__name__}: {e})")
            continue
        out[label] = {"value": round(v, 4)}
        if lo is not None:
            out[label]["min"] = lo
        if hi is not None:
            out[label]["max"] = hi
        if (lo is not None and v < lo - 1e-6) or (hi is not None and v > hi + 1e-6):
            rng = f"{lo if lo is not None else '-'}..{hi if hi is not None else '-'}"
            errors.append(f"dim '{label}' is {v:.3f} m, outside {rng}: fix the geometry (or the range, if the "
                          f"brief says why)")
    return out, errors


def _measure(value, at):
    if callable(value):
        return float(value())
    if hasattr(value, "bm"):
        lo, hi = value.bounds()
        return float({"top": hi.z, "bottom": lo.z, "height": hi.z - lo.z, "width": hi.x - lo.x,
                      "depth": hi.y - lo.y, "length": max(hi - lo)}[at])
    return float(value)


# ------------------------------------------------------------------ motion
JOINT_R = 0.1      # parts on a parent and a child bone may overlap this close to the joint
DESIGNED = 0.02    # pieces this deep in each other at rest are meant to interpenetrate


class _Posed:
    """A shell (or an equipped item) with the coordinates of one frame."""

    def __init__(self, name, faces, closed, bone):
        self.name, self.faces, self.closed, self.bone = name, faces, closed, bone
        self.co = []
        self.arr = None
        self.lo = self.hi = None
        self._t = {}

    def set(self, arr):
        self.arr = arr
        self.co = [Vector(r) for r in arr]
        self.lo, self.hi = arr.min(axis=0), arr.max(axis=0)
        self._t = {}

    def tree(self, inflate=0.0):
        t = self._t.get(inflate)
        if t is None:
            co = self.co if not inflate else [c + o * inflate for c, o in zip(self.co, _offsets(self.co, self.faces))]
            t = BVHTree.FromPolygons(co, self.faces)
            self._t[inflate] = t
        return t


def _offsets(co, faces):
    """Even-offset direction per vertex: moving every vertex by it moves
    every face out by 1."""
    acc = [Vector((0, 0, 0)) for _ in co]
    fn = []
    for f in faces:
        n = Vector((0, 0, 0))
        for i in range(len(f)):
            a, b = co[f[i]], co[f[(i + 1) % len(f)]]
            n += Vector(((a.y - b.y) * (a.z + b.z), (a.z - b.z) * (a.x + b.x), (a.x - b.x) * (a.y + b.y)))
        n = n.normalized() if n.length > 1e-12 else n
        fn.append(n)
        for i in f:
            acc[i] += n
    vn = [a.normalized() if a.length > 1e-12 else a for a in acc]
    lo = [1.0] * len(co)
    for f, n in zip(faces, fn):
        for i in f:
            lo[i] = min(lo[i], vn[i].dot(n))
    return [v * (1.0 / max(m, 0.35)) for v, m in zip(vn, lo)]


def _depth(a, b, skip=None):
    """Deepest vertex of a inside closed b (m), ignoring a's vertices within
    skip=(point, radius) of a joint; 0 if none or b is open."""
    if not b.closed:
        return 0.0
    arr = a.arr
    m = np.all((arr >= b.lo) & (arr <= b.hi), axis=1)
    if skip is not None:
        m &= np.linalg.norm(arr - np.array(skip[0][:]), axis=1) > skip[1]
    if not m.any():
        return 0.0
    t = b.tree()
    best = 0.0
    for i in np.nonzero(m)[0]:
        v = a.co[i]
        loc, nrm, _, d = t.find_nearest(v)
        if loc is not None and d > best and (v - loc).dot(nrm) < 0 and _parity(t, v):
            best = d
    return best


def _near(a, b, pad):
    return bool(np.all(a.lo - pad <= b.hi) and np.all(b.lo - pad <= a.hi))


def _gap(a, b):
    best = 1.0
    for x, y in ((a, b), (b, a)):
        t = y.tree()
        step = max(1, len(x.co) // 150)
        for c in x.co[::step]:
            loc, _, _, d = t.find_nearest(c, best)
            if loc is not None and d < best:
                best = d
    return best


def _xf(m, local):
    r = np.array([list(m[i][:3]) for i in range(3)])
    t = np.array([m[i][3] for i in range(3)])
    return local @ r.T + t


def _turns(mats):
    """How many full turns the bone makes over the clip (accumulated)."""
    qs = [m.to_quaternion() for m in mats]
    total = sum(q0.rotation_difference(q1).angle for q0, q1 in zip(qs, qs[1:] + qs[:1]))
    return total / (2 * math.pi)


def _pivot_offsets(pts, head, axis):
    """Where the turning axis sits in the part, seen along the axis: its
    distance to the part's middle and to the nearest edge, and whether the
    part is round about it (as wide as it is tall)."""
    u = Vector((1, 0, 0)) if abs(axis.x) < 0.9 else Vector((0, 1, 0))
    u = (u - axis * u.dot(axis)).normalized()
    v = axis.cross(u)
    uu = pts @ np.array(u[:]) - head.dot(u)
    vv = pts @ np.array(v[:]) - head.dot(v)
    lo_u, hi_u, lo_v, hi_v = uu.min(), uu.max(), vv.min(), vv.max()
    cu, cv = (lo_u + hi_u) / 2, (lo_v + hi_v) / 2
    if lo_u <= 0 <= hi_u and lo_v <= 0 <= hi_v:
        edge = min(-lo_u, hi_u, -lo_v, hi_v)
    else:
        edge = math.hypot(max(lo_u, 0, -hi_u), max(lo_v, 0, -hi_v))
    wu, wv = hi_u - lo_u, hi_v - lo_v
    return {"pivot_center_m": round(math.hypot(cu, cv), 3), "pivot_edge_m": round(edge, 3),
            "extent_m": round(max(wu, wv), 3), "round": bool(min(wu, wv) > 0.85 * max(wu, wv))}


def motion(asset, samples=16):
    """Play every clip and measure what the motion does to the parts: needs
    static() to have run and the mesh, rig and clips to exist."""
    import bpy
    rig, mesh = asset.rig_obj, asset.mesh_obj
    shells = getattr(asset, "_shells", None)
    if not rig or not shells or not asset.clips:
        return {"errors": [], "warnings": [], "clips": []}
    me = mesh.data
    nv = len(me.vertices)
    starts = {p.name: a for p, a, z in asset._ranges}
    if asset._ranges[-1][2] != nv:
        return {"errors": [], "warnings": ["motion check skipped: the mesh changed after it was built"],
                "clips": []}
    parents = {b["name"]: b["parent"] for b in asset.bones}

    def joint_of(x, y):
        """The child bone when x and y are parent and child (they meet at its head)."""
        if parents.get(x) == y:
            return x
        if parents.get(y) == x:
            return y
        return None

    rest = np.empty(nv * 3)
    me.vertices.foreach_get("co", rest)
    rest = rest.reshape(-1, 3)
    posed, gidx = [], []
    for s in shells:
        ps = _Posed(s.name, s.faces, s.closed, _dominant_bone(asset, s))
        gidx.append(np.array([starts[s.part.name] + i for i in s.vidx], dtype=np.int64))
        ps.set(rest[gidx[-1]])
        posed.append(ps)
    n = len(posed)

    sock = {s["name"]: s for s in asset.sockets}
    equips = []
    rig_inv = rig.matrix_world.inverted()
    for ob in asset.collection.all_objects:
        src = ob.get("lowpoly_equip")
        if not src or ob.type != "MESH":
            continue
        s_def = sock.get(ob.parent.get("lowpoly_socket")) if ob.parent else None
        eme = ob.data
        co = np.empty(len(eme.vertices) * 3)
        eme.vertices.foreach_get("co", co)
        counts = {}
        for p in eme.polygons:
            for ek in p.edge_keys:
                counts[ek] = counts.get(ek, 0) + 1
        e = _Posed(f"equip:{src}", [tuple(p.vertices) for p in eme.polygons],
                   all(c == 2 for c in counts.values()), (s_def or {}).get("bone") or "(root)")
        e.obj, e.local = ob, co.reshape(-1, 3)
        equips.append(e)
    pool = posed + equips

    ad = rig.animation_data
    scene = bpy.context.scene
    keep_action, keep_frame = ad.action, scene.frame_current
    keep_basis = {pb.name: pb.matrix_basis.copy() for pb in rig.pose.bones}
    rest_heads = {b.name: b.head_local.copy() for b in rig.data.bones}
    ground = 0.0 if asset.pivot in ("base", "tile", "cell") else None
    seeds, loose, held = asset._seeds, asset._loose, asset._held
    adj = asset._adj
    rest_contacts = [(i, j) for i in range(n) for j in adj[i] if j > i and posed[i].bone != posed[j].bone]
    errors, warnings, clips = [], [], []
    rest_depth = {}

    try:
        ad.action = None
        for pb in rig.pose.bones:
            pb.matrix_basis = Matrix.Identity(4)
        bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()
        for e in equips:
            e.rest = _xf(rig_inv @ e.obj.evaluated_get(dg).matrix_world, e.local)
            e.set(e.rest)

        def depth_at_rest(key):
            if key not in rest_depth:
                a, b = pool[key[0]], pool[key[1]]
                ra, rb = _Posed(a.name, a.faces, a.closed, a.bone), _Posed(b.name, b.faces, b.closed, b.bone)
                ra.set(rest[gidx[key[0]]] if key[0] < n else a.rest)
                rb.set(rest[gidx[key[1]]] if key[1] < n else b.rest)
                child = joint_of(a.bone, b.bone)
                skip = (rest_heads[child], JOINT_R) if child else None
                rest_depth[key] = max(_depth(ra, rb, skip), _depth(rb, ra, skip)) if _near(ra, rb, 0.0) else 0.0
            return rest_depth[key]

        # a limb pressed into the body at rest: parts on bones that neither join (parent and child)
        # nor branch from one parent sit deeper than DESIGNED in each other (a forearm in the belly,
        # a hand in the hip). Such a pair is skipped in the clips below, so it is caught here.
        def bones_of(k):
            p = shells[k].part
            return set(p.chain) if p.chain else {posed[k].bone}

        def related(x, y):
            return x == y or joint_of(x, y) or parents.get(x) == parents.get(y)

        pressed = []
        for i in range(n):
            for j in adj[i]:
                if j <= i:
                    continue
                bi, bj = posed[i].bone, posed[j].bone
                if any(related(x, y) for x in bones_of(i) for y in bones_of(j)):
                    continue
                if getattr(shells[i].part, "soft", False) or getattr(shells[j].part, "soft", False):
                    continue
                d = depth_at_rest((i, j))
                if d > DESIGNED:
                    pressed.append((d, posed[i].name, bi, posed[j].name, bj))
        for d, a_n, a_b, b_n, b_b in sorted(pressed, reverse=True)[:LIMIT]:
            errors.append(f"pressed in at rest: '{a_n}' ({a_b}) and '{b_n}' ({b_b}) sit {_cm(d)} inside each "
                          f"other, and their bones do not join: a limb pushed into the body. Pose it to rest "
                          f"on the surface (within 1-2 cm) or move the part")

        acts = [a for a in bpy.data.actions if a.get("lowpoly_asset") == asset.name]
        for act in acts:
            clip = act.get("lowpoly_clip", act.name)
            ad.action = act
            f0, f1 = act.frame_start, act.frame_end
            count = samples if act.use_cyclic else samples + 1
            frames = sorted({int(round(f0 + (f1 - f0) * i / samples)) for i in range(count)})
            nf = len(frames)
            per = {"clip": clip, "loop": bool(act.use_cyclic), "frames": [int(f0), int(f1)], "sampled": nf}
            zlo = np.zeros((n, nf))
            ymid = np.zeros((n, nf))
            moved = np.zeros(n)
            means = []
            bone_mats = {}
            collisions, opened, detached = {}, {}, {}
            for fi, fr in enumerate(frames):
                scene.frame_set(fr)
                dg = bpy.context.evaluated_depsgraph_get()
                ev = mesh.evaluated_get(dg)
                em = ev.to_mesh()
                arr = np.empty(len(em.vertices) * 3)
                em.vertices.foreach_get("co", arr)
                ev.to_mesh_clear()
                arr = arr.reshape(-1, 3)
                means.append(arr.mean(axis=0))
                for k, ps in enumerate(posed):
                    pts = arr[gidx[k]]
                    ps.set(pts)
                    zlo[k, fi] = ps.lo[2]
                    ymid[k, fi] = (ps.lo[1] + ps.hi[1]) / 2
                    moved[k] = max(moved[k], float(np.max(np.linalg.norm(pts - rest[gidx[k]], axis=1))))
                heads = {}
                for pb in rig.pose.bones:
                    bone_mats.setdefault(pb.name, []).append((pb.matrix @ pb.bone.matrix_local.inverted()).copy())
                    heads[pb.name] = pb.head.copy()
                for e in equips:
                    e.set(_xf(rig_inv @ e.obj.evaluated_get(dg).matrix_world, e.local))

                # collisions: pieces that pass into each other while the clip plays
                active = [k for k in range(n) if moved[k] > 0.002] + list(range(n, len(pool)))
                act_set = set(active)
                for k in active:
                    a = pool[k]
                    for m2 in range(len(pool)):
                        if m2 == k or (m2 in act_set and m2 < k):
                            continue
                        b = pool[m2]
                        if a.bone == b.bone or not _near(a, b, 0.0):
                            continue
                        key = (min(k, m2), max(k, m2))
                        if (k < n and getattr(shells[k].part, "soft", False)) or \
                                (m2 < n and getattr(shells[m2].part, "soft", False)):
                            continue      # foliage brushing through foliage or a branch reads fine
                        rd = depth_at_rest(key)
                        if rd > DESIGNED:
                            continue
                        child = joint_of(a.bone, b.bone)
                        skip = (heads[child], JOINT_R) if child else None
                        d = max(_depth(a, b, skip), _depth(b, a, skip))
                        if d > rd + COLLIDE and d > collisions.get(key, (0, 0))[0]:
                            collisions[key] = (d, fr)

                # contacts that open: a part that loses every contact holding it
                cut = []
                for i, j in rest_contacts:
                    if moved[i] < 0.002 and moved[j] < 0.002:
                        continue
                    a, b = posed[i], posed[j]
                    if _near(a, b, SEPARATE) and (a.tree().overlap(b.tree()) or a.tree(SEPARATE).overlap(b.tree())):
                        continue
                    g = _gap(a, b)
                    if g > SEPARATE:
                        cut.append((i, j))
                        if g > opened.get((i, j), (0, 0))[0]:
                            opened[(i, j)] = (g, fr)
                if cut:
                    lost = held - _reach(adj, seeds | loose, cut)
                    for i, j in cut:
                        for x in (i, j):
                            if x in lost and x not in detached:
                                other = j if x == i else i
                                detached[x] = (posed[other].name, opened[(i, j)][0], fr)
            per["collisions"] = [{"a": pool[a].name, "b": pool[b].name, "depth_m": round(d, 3), "frame": fr}
                                 for (a, b), (d, fr) in sorted(collisions.items(), key=lambda kv: -kv[1][0])]
            per["opened_contacts"] = [{"a": posed[a].name, "b": posed[b].name, "gap_m": round(g, 3), "frame": fr}
                                      for (a, b), (g, fr) in sorted(opened.items(), key=lambda kv: -kv[1][0])][:20]
            per["detached"] = [{"part": posed[x].name, "from": o, "gap_m": round(g, 3), "frame": fr}
                               for x, (o, g, fr) in detached.items()]
            for c in per["collisions"][:LIMIT]:
                errors.append(f"collision in '{clip}': '{c['a']}' and '{c['b']}' pass {_cm(c['depth_m'])} into "
                              f"each other at frame {c['frame']}: move the pivot, limit the swing, or give it room")
            for c in per["detached"][:LIMIT]:
                errors.append(f"detaches in '{clip}': '{c['part']}' comes {_cm(c['gap_m'])} off '{c['from']}' at "
                              f"frame {c['frame']} and nothing else holds it: bind it to the bone of what holds it, "
                              f"or put the joint's bone head where the two meet")

            # ground: parts that sink, feet that plant
            feet = []
            if ground is not None:
                for k, ps in enumerate(posed):
                    r0 = float(rest[gidx[k]][:, 2].min())
                    if moved[k] < 0.002 or r0 > 0.06:
                        continue
                    sink = ground - float(zlo[k].min())
                    if sink > SINK and r0 > ground - 0.005:
                        errors.append(f"sinks in '{clip}': '{ps.name}' goes {_cm(sink)} below the ground: keep feet, "
                                      f"paws and wheels on it (a.cycle(..., ground='hips') lifts the body "
                                      f"where the legs need it)")
                    feet.append({"part": ps.name, "bone": ps.bone, "min_z": round(float(zlo[k].min()), 3),
                                 "rest_min_z": round(r0, 3),
                                 "planted_share": round(float(np.mean(zlo[k] <= ground + SINK)), 2),
                                 "lift_m": round(float(zlo[k].max() - zlo[k].min()), 3),
                                 "forward_peak_phase": round(int(np.argmin(ymid[k])) / nf, 3),
                                 "lift_peak_phase": round(int(np.argmax(zlo[k])) / nf, 3)})
            per["ground_contacts"] = feet

            # moving bones: pivot, axis and angle; spins that wobble or bob
            bones = []
            for name, mats in bone_mats.items():
                qs = [m.to_quaternion() for m in mats]
                angs = [q.angle if q.angle <= math.pi else 2 * math.pi - q.angle for q in qs]
                kmax = int(np.argmax(angs))
                trans = max((m.translation - mats[0].translation).length for m in mats)
                if math.degrees(angs[kmax]) < 1.0 and trans < 0.002:
                    continue
                own = [k for k in range(n) if posed[k].bone == name]
                head = rest_heads[name]
                info = {"bone": name, "head": [round(c, 3) for c in head],
                        "max_angle_deg": round(math.degrees(angs[kmax]), 1),
                        "axis": [round(c, 3) for c in qs[kmax].axis], "parts": sorted({posed[k].name for k in own})[:12]}
                spin = bool(act.use_cyclic) and _turns(mats) >= 0.9
                info["spin"] = spin
                if own and (spin or math.degrees(angs[kmax]) >= 20):
                    ax = qs[kmax].axis.normalized()
                    pts = np.concatenate([rest[gidx[k]] for k in own])
                    off = _pivot_offsets(pts, head, ax)
                    info.update(off)
                    lead = info["parts"][0]
                    if spin:
                        if off["round"] and off["pivot_center_m"] > 0.01:
                            errors.append(f"wobble in '{clip}': '{lead}' (bone '{name}') spins about a point "
                                          f"{_cm(off['pivot_center_m'])} off its center: put the bone head on the "
                                          f"axle (wheel.center)")
                        if ground is not None and min(float(rest[gidx[k]][:, 2].min()) for k in own) <= TOUCH:
                            low = zlo[own].min(axis=0)
                            info["ground_bob_m"] = round(float(low.max() - low.min()), 3)
                            if info["ground_bob_m"] > 0.01:
                                errors.append(f"bob in '{clip}': '{lead}' rises and sinks "
                                              f"{_cm(info['ground_bob_m'])} as it turns: more rim sides (a.wheel "
                                              f"does it) and the axle at its center")
                    elif off["pivot_center_m"] < off["pivot_edge_m"] and off["extent_m"] > 0.15 and \
                            asset.category not in ("char", "crea", "env"):
                        warnings.append(f"pivot in '{clip}': '{lead}' turns about a point {_cm(off['pivot_center_m'])} "
                                        f"from its middle, not at an edge: a door, lid, gate or swinging board turns "
                                        f"on its hinge line (a.hinge)")
                bones.append(info)
            per["bones"] = bones
            mc = np.array(means)
            per["drift_m"] = round(float(np.max(np.linalg.norm(mc[:, :2] - mc[0, :2], axis=1))), 3)
            if act.use_cyclic and asset.category in ("char", "crea") and per["drift_m"] > 0.1:
                warnings.append(f"drift in '{clip}': the body travels {_cm(per['drift_m'])} over the loop; loops "
                                f"play in place (the game moves the character)")
            clips.append(per)
    finally:
        ad.action = keep_action
        if keep_action is None:
            for pb in rig.pose.bones:
                pb.matrix_basis = keep_basis.get(pb.name, Matrix.Identity(4))
        scene.frame_set(keep_frame)
    return {"errors": errors[:3 * LIMIT], "warnings": warnings[:3 * LIMIT], "clips": clips}


def _dominant_bone(asset, s):
    p = s.part
    if p.bone:
        return p.bone
    if p.chain:
        c = Vector(s.center.tolist())
        best = None
        for b in asset.bones:
            if b["name"] not in p.chain:
                continue
            h, t = b["head"], b["tail"]
            ab = t - h
            tt = max(0.0, min(1.0, (c - h).dot(ab) / max(ab.length_squared, 1e-9)))
            d = (c - (h + ab * tt)).length
            if best is None or d < best[0]:
                best = (d, b["name"])
        return best[1] if best else p.chain[0]
    return None


def plant(asset, act, poses, bone):
    """For clip key poses: move `bone` up or down at every key so the lowest
    point of the parts that stand on the ground at rest (feet, paws, hooves)
    is back at its rest height. Returns new poses (copies)."""
    import copy
    import bpy
    rig, mesh = asset.rig_obj, asset.mesh_obj
    if bone not in rig.data.bones:
        raise ValueError(f"ground='{bone}': no such bone")
    me = mesh.data
    rest = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("co", rest)
    rest = rest.reshape(-1, 3)
    floor = float(rest[:, 2].min())
    low = np.nonzero(rest[:, 2] <= floor + 0.06)[0]
    if floor > 0.05 or not len(low):
        raise ValueError(f"ground='{bone}': nothing stands on the ground at rest")
    names = {g.index: g.name for g in mesh.vertex_groups}
    under = {bone}
    for b in rig.data.bones:
        p = b.parent
        while p is not None:
            if p.name == bone:
                under.add(b.name)
                break
            p = p.parent
    for vi in low[:: max(1, len(low) // 50)]:
        gs = [names[g.group] for g in me.vertices[int(vi)].groups if g.weight > 0.5]
        if gs and not set(gs) & under:
            raise ValueError(f"ground='{bone}': the feet hang from '{gs[0]}', which '{bone}' does not carry")
    scene = bpy.context.scene
    ad = rig.animation_data
    keep, keep_frame = ad.action, scene.frame_current
    out = {}
    try:
        ad.action = act
        for f in sorted(poses):
            scene.frame_set(int(f))
            dg = bpy.context.evaluated_depsgraph_get()
            ev = mesh.evaluated_get(dg)
            em = ev.to_mesh()
            arr = np.empty(len(em.vertices) * 3)
            em.vertices.foreach_get("co", arr)
            ev.to_mesh_clear()
            lowest = float(arr.reshape(-1, 3)[low, 2].min())
            pose = copy.deepcopy(poses[f] or {})
            spec = pose.setdefault(bone, {})
            loc = list(spec.get("loc", (0.0, 0.0, 0.0)))
            loc[2] += floor - lowest
            spec["loc"] = tuple(loc)
            out[f] = pose
    finally:
        ad.action = keep
        for pb in rig.pose.bones:
            pb.matrix_basis = Matrix.Identity(4)
        scene.frame_set(keep_frame)
    return out


def _covers(e, et, b):
    """Does worn item e sit over body part b the way a hat or helmet sits over
    a head: item above the part's top and all around it, so anything of the
    part outside the item has poked through its wall? A pack, a strap or a
    belt sits on the body without enclosing it: those are checked for depth
    only, since a ray out of the torso is meant to miss a pack."""
    bc = (b.lo + b.hi) / 2
    if not (e.lo[0] < bc[0] < e.hi[0] and e.lo[1] < bc[1] < e.hi[1] and e.lo[2] < b.hi[2] < e.hi[2]):
        return False
    if et.ray_cast(Vector((bc[0], bc[1], b.hi[2] - 0.005)), Vector((0, 0, 1)), 2.0)[0] is None:
        return False
    z = min(max(e.lo[2] + 0.03, b.lo[2] + 0.005), b.hi[2] - 0.005)
    o = Vector((bc[0], bc[1], z))
    return all(et.ray_cast(o, Vector(d), 2.0)[0] is not None
               for d in ((1, 0, 0), (-1, 0, 0), (0, 1, 0), (0, -1, 0)))


def fit(asset):
    """How worn items (accessory assets on sockets: hats, helmets, packs)
    sit on the body in the rest pose. Errors: body pokes out through an item
    that covers it (a head through a hat). Warnings: an item sunk deep into
    the body. Returns {'errors', 'warnings', 'fit': [...]}."""
    import bpy
    shells = getattr(asset, "_shells", None)
    obs = [ob for ob in asset.collection.all_objects if ob.get("lowpoly_equip") and ob.type == "MESH"]
    if not shells or not obs:
        return {"errors": [], "warnings": [], "fit": []}
    mesh, rig = asset.mesh_obj, asset.rig_obj
    me = mesh.data
    rest = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("co", rest)
    rest = rest.reshape(-1, 3)
    starts = {p.name: a for p, a, z in asset._ranges}
    body = []
    for s in shells:
        ps = _Posed(s.name, s.faces, s.closed, None)
        ps.set(rest[np.array([starts[s.part.name] + i for i in s.vidx], dtype=np.int64)])
        body.append(ps)
    keep = None
    if rig:
        ad = rig.animation_data
        keep = (ad.action if ad else None, {pb.name: pb.matrix_basis.copy() for pb in rig.pose.bones})
        if ad:
            ad.action = None
        for pb in rig.pose.bones:
            pb.matrix_basis = Matrix.Identity(4)
        bpy.context.view_layer.update()
    errors, warnings, out = [], [], []
    try:
        root_inv = (rig or mesh).matrix_world.inverted()
        dg = bpy.context.evaluated_depsgraph_get()
        for ob in obs:
            src = ob["lowpoly_equip"]
            sroot = bpy.data.objects.get(f"{src}_rig") or bpy.data.objects.get(src)
            worn = (sroot.get("lowpoly_category") if sroot else None) == "acc"
            eme = ob.data
            co = np.empty(len(eme.vertices) * 3)
            eme.vertices.foreach_get("co", co)
            counts = {}
            for p in eme.polygons:
                for ek in p.edge_keys:
                    counts[ek] = counts.get(ek, 0) + 1
            e = _Posed(src, [tuple(p.vertices) for p in eme.polygons], all(c == 2 for c in counts.values()), None)
            e.set(_xf(root_inv @ ob.evaluated_get(dg).matrix_world, co.reshape(-1, 3)))
            et = e.tree()
            mid = (e.lo + e.hi) / 2
            for b in body:
                if not _near(e, b, 0.0):
                    continue
                d = max(_depth(e, b), _depth(b, e))
                entry = {"equip": src, "part": b.name, "depth_m": round(d, 3)}
                covers = _covers(e, et, b)
                poke = 0.0
                if covers:
                    lo, hi = e.lo + 0.005, e.hi - 0.005
                    for v in b.co:
                        if not (lo[0] < v.x < hi[0] and lo[1] < v.y < hi[1] and e.lo[2] + 0.01 < v.z < e.hi[2]):
                            continue
                        if e.closed and _inside(e, v):
                            continue
                        out_dir = Vector((v.x - mid[0], v.y - mid[1], 0.0))
                        if out_dir.length < 1e-6:
                            out_dir = Vector((0, 0, 1))
                        hit = et.ray_cast(v, out_dir.normalized(), 2.0)[0]
                        if hit is None:
                            loc, _, _, dist = et.find_nearest(v)
                            if loc is not None:
                                poke = max(poke, dist)
                    entry["pokes_out_m"] = round(poke, 3)
                if d > 0.002 or poke > 0:
                    out.append(entry)
                if not worn:
                    continue          # a tool in a fist sits in it by design
                if poke > 0.005:
                    errors.append(f"fit: '{b.name}' pokes {_cm(poke)} out through '{src}' above its rim: widen "
                                  f"the opening (humanoid hat_inner_radius) or raise the item")
                elif d > 0.015 and not covers:
                    warnings.append(f"fit: '{src}' sits {_cm(d)} deep in '{b.name}': it reads as cut into the "
                                    f"body; move it out to rest on the surface (straps hug it within 1-2 cm)")
    finally:
        if rig and keep is not None:
            if rig.animation_data:
                rig.animation_data.action = keep[0]
            for pb in rig.pose.bones:
                pb.matrix_basis = keep[1].get(pb.name, Matrix.Identity(4))
            bpy.context.view_layer.update()
    return {"errors": errors[:LIMIT], "warnings": warnings[:LIMIT], "fit": out}
