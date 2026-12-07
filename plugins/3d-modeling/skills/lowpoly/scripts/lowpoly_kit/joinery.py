"""Joinery: straight members meet the parts they connect the way carpentry does.

A brace, strut, rafter, rung, rail, joist, leg or arm is a straight member whose
ends bear on other parts. Built as a plain box from point to point, its end is
cut square to its own axis, so wherever it meets a face at an angle one corner
sinks in and the other stands off: a wedge of daylight at every joint. Stop it a
little short and the gap runs all the way round. At the game camera both read
as a modeling mistake (the user, on a bridge whose diagonal rail braces did
this: "not connected correctly, the gaps is annoying").

A carpenter cuts the end to the face it bears on. `meet` does the same: it finds
the face of each target the member runs into, stretches the member if it stops
short, and cuts the end on that face, sunk `embed` into it, so the seam is one
clean line. Joints:

- butt: the end bears on the target's face (a brace on a post, a rafter on a
  ridge beam, a rung between ladder rails, a rail into a post). Two or more
  targets = a corner: the end is cut on each face (a diagonal into the corner
  of a post and a rail gets the classic double cut).
- lap: the member lies across the target's face (an X-brace on the face of a
  post); its end is cut on the target's far face, flush with its edge.
- a normal (nx, ny, nz) instead of a part: a plain cut through the end point
  (a level cut on a leg standing on the ground, a plumb cut on a rafter tail,
  a miter on the bisector of two members).

`check` finds the joints that were left open: member ends that stop short of a
part they point at, or meet its face square and stand off it at one corner.
"""

import bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree

EMBED = 0.01        # how far a butt end sinks into the face it bears on (m)
LAP_INSET = 0.003   # a lapped end stops this far inside the target's far face
GAP_MIN = 0.01      # smaller gaps vanish at the game camera
GAP_MAX = 0.06      # larger ones are spacing, not a joint
END_TOL = 0.006     # end-face vertices lie this close to the very end of a member


class JointError(ValueError):
    pass


# ---------------------------------------------------------------- geometry
def _tree(part):
    part.bm.normal_update()
    return BVHTree.FromBMesh(part.bm)


def _is_part(x):
    return hasattr(x, "bm") and hasattr(x, "name")


def _is_vec(x):
    try:
        return not _is_part(x) and len(x) == 3 and all(isinstance(c, (int, float)) for c in x)
    except TypeError:
        return False


def member_axis(part):
    """(center, unit axis, half length, cross size) of a straight member.

    Beams know their axis (start -> end); any other part gets the principal
    axis of its vertices. The center is the middle of the vertex span along
    the axis, the cross size the largest width across it."""
    co = [v.co.copy() for v in part.bm.verts]
    if not co:
        raise JointError(f"'{part.name}' has no geometry")
    ax = getattr(part, "axis", None)
    if ax:
        o = Vector(ax[0])
        d = (Vector(ax[1]) - o).normalized()
    else:
        import numpy as np
        a = np.array([c[:] for c in co])
        m = a.mean(axis=0)
        _, vecs = np.linalg.eigh(np.cov((a - m).T))
        o = Vector(m.tolist())
        d = Vector(vecs[:, -1].tolist()).normalized()
    proj = [(c - o).dot(d) for c in co]
    lo, hi = min(proj), max(proj)
    c = o + d * ((lo + hi) / 2)
    cross = 2 * max(((p - c) - d * (p - c).dot(d)).length for p in co)
    return c, d, (hi - lo) / 2, cross


def _dominant_color(part):
    lay = part._layer()
    counts = {}
    for f in part.bm.faces:
        if f[lay]:
            counts[f[lay]] = counts.get(f[lay], 0) + 1
    return max(counts, key=counts.get) if counts else 0


def _origins(part, c, D):
    """Ray origins spread over the member's cross-section: its axis first."""
    seen, out = set(), [c.copy()]
    for v in part.bm.verts:
        r = v.co - c
        perp = r - D * r.dot(D)
        key = tuple(round(x, 3) for x in perp)
        if key not in seen and perp.length > 1e-5:
            seen.add(key)
            out.append(c + perp * 0.9)
    return out[:25]


def _plane_on(part, target, c, D, half, cross, origins, joint, embed):
    """Cut plane (point q, normal m toward the member's middle, hit distance,
    hit by the axis?) where the member running along D meets `target`."""
    tree = _tree(target)
    hits = []
    for k, o in enumerate(origins):
        loc, nrm, _, dist = tree.ray_cast(o, D)
        if loc is None:
            continue
        if joint == "lap":
            loc2, n2, _, d2 = tree.ray_cast(loc + D * 1e-4, D)
            if loc2 is None:
                continue
            hits.append((k, dist + d2, loc2, n2))
        else:
            hits.append((k, dist, loc, nrm))
    if not hits and joint == "lap":
        raise JointError(f"lap: '{part.name}' does not lie on '{target.name}': place it against the face, "
                         f"sunk a few mm into it, with its end across the part")
    if not hits:
        tip = c + D * half
        loc, nrm, _, dist = tree.find_nearest(tip)
        if loc is None or dist > max(0.3, 3 * cross):
            raise JointError(f"'{part.name}' does not point at '{target.name}': aim its end at the face it joins")
        hits.append((-1, (loc - c).dot(D), loc, nrm))
    axis_hits = [h for h in hits if h[0] == 0]
    k, dist, loc, n = axis_hits[0] if axis_hits else min(hits, key=lambda h: h[1])
    n = n.normalized()
    if joint == "lap":
        m = -n if n.dot(D) > 0 else n
        q = loc + m * LAP_INSET
    else:
        m = n if n.dot(D) < 0 else -n
        q = loc - m * embed
    if -D.dot(m) < 0.17:
        raise JointError(f"'{part.name}' runs almost parallel to the face of '{target.name}' it should meet "
                         f"(within 10 degrees): aim it into the face, or lay it on the face with joint='lap'")
    if (c - q).dot(m) <= 0:
        raise JointError(f"'{target.name}' reaches past the middle of '{part.name}': the member is too short "
                         f"or the target is on the wrong end")
    return q, m, dist, k == 0


def _extend(part, c, D, q, m, margin=0.004):
    """Slide the far half of the member along D until all of it crosses the plane."""
    far = [v for v in part.bm.verts if (v.co - c).dot(D) > 0]
    dm = -D.dot(m)
    need = max([((v.co - q).dot(m) + margin) / dm for v in far] + [0.0])
    if need > 0:
        for v in far:
            v.co += D * need


def _cut(part, q, m, cap_color):
    """Remove everything behind the plane (q, m) and close the cut with a cap."""
    bm = part.bm
    geom = bm.verts[:] + bm.edges[:] + bm.faces[:]
    bmesh.ops.bisect_plane(bm, geom=geom, dist=1e-6, plane_co=q, plane_no=m, clear_inner=True)
    open_edges = [e for e in bm.edges if len(e.link_faces) == 1
                  and all(abs((v.co - q).dot(m)) < 1e-4 for v in e.verts)]
    if open_edges:
        res = bmesh.ops.holes_fill(bm, edges=open_edges, sides=0)
        lay = part._layer()
        for f in res["faces"]:
            f[lay] = cap_color
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    if not bm.faces:
        raise JointError(f"cutting '{part.name}' removed all of it: check its ends and targets")


def meet(part, targets, end=None, joint="butt", embed=EMBED, end_color=None):
    """Trim or stretch one end of a straight member so it meets `targets`
    like a carpenter's joint. targets: a Part, a list of Parts (a corner), or
    a normal (nx, ny, nz) for a plain cut through `end`. end: a point near
    the end to work on (required with a normal), +1 / -1 along the member's
    axis, or None = the end nearer the targets. Returns the part."""
    if joint not in ("butt", "lap"):
        raise JointError(f"joint must be 'butt' or 'lap', not {joint!r}")
    items = [targets] if (_is_part(targets) or _is_vec(targets)) else list(targets)
    if not items:
        return part
    for t in items:
        if not (_is_part(t) or _is_vec(t)):
            raise JointError(f"'{part.name}': a joint target must be a part or a normal (x, y, z), got {t!r}")
        if t is part:
            raise JointError(f"'{part.name}' cannot meet itself")
    c, d, half, cross = member_axis(part)
    if end is None:
        if any(_is_vec(t) for t in items):
            raise JointError(f"'{part.name}': a plain cut needs end=<point> to say where")
        best = None
        for s in (1, -1):
            tip = c + d * (s * half)
            dist = min(_tree(t).find_nearest(tip)[3] or 1e9 for t in items)
            if best is None or dist < best[0]:
                best = (dist, s)
        s = best[1]
    elif isinstance(end, (int, float)):
        s = 1 if end > 0 else -1
    else:
        s = 1 if (Vector(end) - c).dot(d) >= 0 else -1
    D = d * s
    tip = Vector(end) if (end is not None and not isinstance(end, (int, float))) else c + D * half
    origins = _origins(part, c, D)
    planes = []
    for t in items:
        if _is_vec(t):
            n = Vector(t).normalized()
            m = n if n.dot(c - tip) > 0 else -n
            if -D.dot(m) < 0.17:
                raise JointError(f"'{part.name}': the cut normal {tuple(t)} is almost across the member")
            planes.append((tip, m, (tip - c).dot(D), True))
        else:
            planes.append(_plane_on(part, t, c, D, half, cross, origins, joint, embed))
    # the member must reach the first face it runs into; the others then trim it
    primary = min(planes, key=lambda p: (not p[3], p[2]))
    _extend(part, c, D, primary[0], primary[1])
    cap = end_color if end_color is not None else _dominant_color(part)
    if isinstance(cap, str):
        cap = part.asset.style.color_index(cap) + 1
    for q, m, _, _ in planes:
        _cut(part, q, m, cap)
    return part


# ------------------------------------------------------------------- check
def _bounds(part):
    lo, hi = part.bounds()
    return lo, hi


def _near(lo1, hi1, lo2, hi2, pad):
    return all(lo1[i] - pad <= hi2[i] and lo2[i] - pad <= hi1[i] for i in range(3))


def _dir_label(D):
    i = max(range(3), key=lambda k: abs(D[k]))
    return ("+" if D[i] > 0 else "-") + "XYZ"[i]


def check(parts, limit=12, ground=None):
    """Warnings for open joints: a straight member whose end stops short of a
    part it points at, or meets that part's face square and stands off it at
    one corner (a wedge gap). Members: parts at least 3x longer than wide and
    over 12 cm long. ground: z below which everything is buried (base and
    tile assets: 0), or None. Returns (warnings, count)."""
    members = []
    for p in parts:
        if p.two_sided or len(p.bm.verts) < 4:
            continue
        try:
            c, d, half, cross = member_axis(p)
        except Exception:
            continue
        if 2 * half >= 0.12 and 2 * half >= 3 * cross:
            members.append((p, c, d, half, cross))
    if not members:
        return [], 0
    boxes = {p.name: _bounds(p) for p in parts}
    trees = {}

    def tree(p):
        if p.name not in trees:
            trees[p.name] = _tree(p)
        return trees[p.name]

    found = []
    for p, c, d, half, cross in members:
        proj = [(v.co - c).dot(d) for v in p.bm.verts]
        for s in (1, -1):
            D = d * s
            # the end face: vertices at the very end (a chamfer ring just
            # behind it is a deliberate groove, not a gap)
            top = max(x * s for x in proj)
            ends = [v.co.copy() for v, x in zip(p.bm.verts, proj) if x * s >= top - END_TOL]
            elo = Vector([min(v[i] for v in ends) for i in range(3)])
            ehi = Vector([max(v[i] for v in ends) for i in range(3)])
            near = [q for q in parts if q is not p and not q.two_sided
                    and _near(elo, ehi, *boxes[q.name], GAP_MAX)]
            if not near:
                continue
            # what each end vertex sees of each nearby part
            seen = {q.name: [tree(q).find_nearest(v) for v in ends] for q in near}
            def touches(h, v):
                return h[0] is not None and (h[3] < 0.0015 or (v - h[0]).dot(h[1]) < 0)

            touching = [any(touches(seen[q.name][i], v) for q in near) for i, v in enumerate(ends)]
            buried = [ground is not None and v.z < ground - 0.002 for v in ends]
            if sum(buried) * 2 >= len(ends):
                continue          # set into the ground: its exposed lip is not a joint
            visible = [i for i in range(len(ends)) if not touching[i] and not buried[i]]
            if not visible:
                continue          # the end is buried in what it joins: a closed joint
            issue = None
            for q in near:
                # a wedge: the end bears on q at one side and stands off it at the other
                contact = any(touches(seen[q.name][i], v) for i, v in enumerate(ends))
                gaps = []
                for i in visible:
                    loc, nrm, _, dist = seen[q.name][i]
                    if loc is None or not (GAP_MIN < dist < GAP_MAX):
                        continue
                    # the face must face the end, and lie ahead of it
                    if nrm.dot(D) < -0.3 and (loc - ends[i]).dot(D) > 0.5 * dist:
                        gaps.append(dist)
                if not gaps:
                    continue
                if contact:
                    cand = ("wedge", max(gaps), q.name)
                elif len(gaps) == len(visible):
                    cand = ("short", min(gaps), q.name)
                else:
                    continue
                if issue is None or cand[1] > issue[1]:
                    issue = cand
            if issue:
                found.append((p.name, _dir_label(D), *issue))
    found.sort(key=lambda f: -f[3])
    out = []
    for name, lab, kind, gap, other in found[:limit]:
        mm = round(gap * 1000)
        if kind == "wedge":
            out.append(f"open joint: '{name}' (end toward {lab}) meets '{other}' cut square, one side stands "
                       f"{mm} mm off its face: cut the end to the face (a.beam ends=..., or "
                       f"part.meet({other}))")
        else:
            out.append(f"open joint: '{name}' (end toward {lab}) stops {mm} mm short of '{other}': "
                       f"run it into the face (a.beam ends=..., or part.meet({other}))")
    if len(found) > limit:
        out.append(f"open joint: {len(found) - limit} more like these")
    return out, len(found)
