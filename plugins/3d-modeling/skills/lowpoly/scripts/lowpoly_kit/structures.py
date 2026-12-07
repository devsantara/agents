"""Structure builders: assemblies whose parts must meet the way they do in
the real thing. Each one gets the relations right by construction, so the
agent only chooses sizes:

- a.wheel   rim, hub and spokes seated in both; enough sides that a spinning
            wheel stays on the ground; .center / .axis for its bone
- a.links   a chain of interlocking links, each turned 90 degrees to the last
- a.stairs  equal risers from the ground to a threshold, one stepped solid
- a.ladder  two rails and evenly pitched rungs butted into both
- a.masonry_ring / a.masonry_wall
            stones in courses, each resting on the course below, joints
            staggered half a stone (running bond), openings left clear
- a.hinge   a bone on the hinge line of a door, lid, gate or board

All return a Group (a list of Parts with .to(bone), .paint(color) and the
measurements as attributes). Stairs and ladders also declare their key
dimensions (a.dim), so they show up in stats.dims.
"""

import math

import bmesh
from mathutils import Matrix, Vector

from . import geo


class Group(list):
    """Parts built together. .to(bone) binds all of them."""

    def to(self, bone):
        for p in self:
            p.to(bone)
        return self

    def paint(self, color):
        for p in self:
            p.paint(color)
        return self

    def bounds(self):
        bs = [p.bounds() for p in self]
        lo = Vector([min(b[0][i] for b in bs) for i in range(3)])
        hi = Vector([max(b[1][i] for b in bs) for i in range(3)])
        return lo, hi


def _perp(d):
    d = Vector(d).normalized()
    a = Vector((0, 0, 1)) if abs(d.z) < 0.9 else Vector((1, 0, 0))
    u = d.cross(a).normalized()
    return u, d.cross(u).normalized()


def _ring_bm(ri, ro, half_w, n, offset):
    """Flat annulus around local Z, n sides, a vertex at angle `offset`."""
    bm = geo.new_bm()
    rows = []
    for i in range(n):
        a = offset + 2 * math.pi * i / n
        c, s = math.cos(a), math.sin(a)
        rows.append([bm.verts.new((r * c, r * s, z)) for r, z in
                     ((ri, -half_w), (ro, -half_w), (ro, half_w), (ri, half_w))])
    for i in range(n):
        a, b = rows[i], rows[(i + 1) % n]
        for k in range(4):
            bm.faces.new((a[k], a[(k + 1) % 4], b[(k + 1) % 4], b[k]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return bm


def _wedge_bm(ri, ro, a0, a1, h):
    """Ring segment stone: inner and outer faces flat, sides on the radial
    planes at angles a0 and a1 (neighbours meet face to face, no overlap)."""
    bm = geo.new_bm()
    pts = [(ri, a0), (ro, a0), (ro, a1), (ri, a1)]
    bot = [bm.verts.new((r * math.cos(a), r * math.sin(a), 0.0)) for r, a in pts]
    top = [bm.verts.new((r * math.cos(a), r * math.sin(a), h)) for r, a in pts]
    bm.faces.new(list(reversed(bot)))
    bm.faces.new(top)
    for i in range(4):
        j = (i + 1) % 4
        bm.faces.new((bot[i], bot[j], top[j], top[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return bm


def _loop_bm(points, radius, sides, plane_n):
    """Closed tube along a closed planar polyline (a chain link)."""
    bm = geo.new_bm()
    pts = [Vector(p) for p in points]
    n = len(pts)
    pn = Vector(plane_n).normalized()
    rings = []
    for i in range(n):
        t = (pts[(i + 1) % n] - pts[i - 1]).normalized()
        side = t.cross(pn).normalized()
        rings.append([bm.verts.new(pts[i] + (side * math.cos(2 * math.pi * k / sides)
                                             + pn * math.sin(2 * math.pi * k / sides)) * radius)
                      for k in range(sides)])
    for i in range(n):
        a, b = rings[i], rings[(i + 1) % n]
        for k in range(sides):
            bm.faces.new((a[k], a[(k + 1) % sides], b[(k + 1) % sides], b[k]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])
    return bm


class Structures:
    """Mixed into Asset."""

    # ------------------------------------------------------------- wheel
    def wheel(self, name, center, radius, width=None, spokes=8, axis=(1, 0, 0), hub=None, rim=None,
              sides=None, spoke_size=None, color="wood", hub_color=None, rim_color=None, max_bump=0.009):
        """Spoked wheel: rim (a faceted ring), hub (a short cylinder along the
        axle) and `spokes` spokes, each cut into the hub and the rim. center:
        the hub center (put it at z = radius - 0.005 so the rim touches the
        ground); axis: the axle direction. The rim gets enough sides that the
        lowest point moves at most `max_bump` while it turns (a 12-sided 0.45 m
        wheel would bob 1.5 cm). Returns a Group (.rim, .hub, .spokes,
        .center, .axis, .radius); bind it with .to(bone) and give the bone
        its head at .center: spin it with rot about the axle, interp LINEAR."""
        c, ax = Vector(center), Vector(axis).normalized()
        r = float(radius)
        w = width or max(0.05, 0.12 * r)
        rim_t = rim or max(0.035, 0.14 * r)
        hub_r = hub or max(0.05, 0.22 * r)
        need = math.pi / math.acos(max(-1.0, 1 - max_bump / r)) if r > max_bump else 6
        n = sides or max(10, int(math.ceil(need / 2.0)) * 2)
        rot = Vector((0, 0, 1)).rotation_difference(ax).to_matrix().to_4x4()
        m = Matrix.Translation(c) @ rot
        down = rot.inverted() @ Vector((0, 0, -1))
        offset = math.atan2(down.y, down.x) if down.xy.length > 1e-6 else 0.0
        rim_p = self._part(f"{name}_rim", _ring_bm(r - rim_t, r, w / 2, n, offset), rim_color or color,
                           (0, 0, 0), (0, 0, 0))
        rim_p.transform(m)
        hb = geo.build_cylinder(self._sides(None, hub_r), hub_r, w * 1.8)
        bmesh.ops.translate(hb, vec=(0, 0, -w * 0.9), verts=hb.verts)
        hub_p = self._part(f"{name}_hub", hb, hub_color or color, (0, 0, 0), (0, 0, 0))
        hub_p.transform(m)
        u, v = _perp(ax)
        ss = spoke_size or max(0.03, 0.07 * r)
        sp = []
        for k in range(spokes):
            a = 2 * math.pi * k / spokes + offset + math.pi / spokes
            d = u * math.cos(a) + v * math.sin(a)
            sp.append(self.beam(f"{name}_spoke_{k}", c + d * hub_r * 0.5, c + d * (r - rim_t * 0.5),
                                size=ss, color=color, up=ax))
        g = Group([rim_p, hub_p] + sp)
        g.rim, g.hub, g.spokes, g.center, g.axis, g.radius = rim_p, hub_p, sp, c, ax, r
        return g

    # ------------------------------------------------------------- chain
    def links(self, name, start, end, link=0.07, wire=None, sides=4, color="iron_dark"):
        """Chain from `start` to `end`: oval links `link` long outside, of
        wire `wire` thick, each turned 90 degrees to the one before and
        passing through its opening, so each bears on the next (the chain is
        one connected piece). The first link's outer end is at `start`, the
        last one's at `end`: put them through an eye, a hook or a ring.
        Returns a Group (.links, .pitch)."""
        A, B = Vector(start), Vector(end)
        D = B - A
        L = D.length
        if L < link * 0.999:
            raise ValueError(f"links '{name}': start and end are closer than one link ({link} m)")
        D.normalize()
        d = wire or max(0.01, link * 0.18)
        wo = link * 0.62
        rc, s = (wo - d) / 2, (link - wo) / 2
        nl = max(1, int(round((L - link) / (link - 1.8 * d))) + 1) if L > link * 1.001 else 1
        pitch = (L - link) / (nl - 1) if nl > 1 else 0.0
        while nl > 1 and pitch > link - 1.6 * d:      # the links would not reach each other
            nl += 1
            pitch = (L - link) / (nl - 1)
        n0, n1 = _perp(D)
        out = []
        for i in range(nl):
            ctr = A + D * (link / 2 + i * pitch)
            pn = n0 if i % 2 == 0 else n1
            side = D.cross(pn).normalized()
            pts = []
            for deg, e in ((-90, s), (0, s), (90, s), (90, -s), (180, -s), (270, -s)):
                r = math.radians(deg)
                pts.append(ctr + D * (e + rc * math.cos(r)) + side * (rc * math.sin(r)))
            out.append(self._part(f"{name}_{i}", _loop_bm(pts, d / 2, sides, pn), color, (0, 0, 0), (0, 0, 0)))
        g = Group(out)
        g.links, g.pitch = out, pitch
        return g

    # ------------------------------------------------------------- stairs
    def stairs(self, name, top, direction=(0, -1, 0), width=1.0, tread=0.28, max_riser=0.19, color="stone",
               sink=0.03, ground=0.0):
        """Steps from the ground up to a threshold, as one stepped solid with
        equal risers. top: the middle of the threshold's front edge (its z is
        the height to climb); direction: horizontal, from the threshold out
        to where the stairs start. riser = height / ceil(height / max_riser),
        every tread `tread` deep. Returns a Group (.riser, .tread, .steps)
        and declares dims '<name>_riser' (0.12-0.22) and '<name>_tread' (>= 0.25)."""
        T = Vector(top)
        h = T.z - ground
        if h <= 0.05:
            raise ValueError(f"stairs '{name}': the threshold is not above the ground")
        n = max(1, int(math.ceil(h / max_riser - 1e-9)))
        riser = h / n
        k = n - 1                       # the threshold is the last tread
        if k == 0:
            raise ValueError(f"stairs '{name}': {h:.2f} m is one step; raise the threshold or use a single block")
        prof = [(0.0, -sink), (k * tread, -sink)]
        for j in range(1, k + 1):
            x = (k - j + 1) * tread
            prof += [(x, j * riser), (x - tread, j * riser)]
        bm = geo.build_prism(prof, width)
        d = Vector(direction)
        d.z = 0
        d.normalize()
        rot = Matrix((d, Vector((0, 0, 1)).cross(d), Vector((0, 0, 1)))).transposed().to_4x4()
        p = self._part(name, bm, color, (0, 0, 0), (0, 0, 0))
        p.transform(Matrix.Translation(Vector((T.x, T.y, ground))) @ rot)
        g = Group([p])
        g.riser, g.tread, g.steps = riser, tread, k
        self.dim(f"{name}_riser", riser, 0.12, 0.22)
        self.dim(f"{name}_tread", tread, 0.25, None)
        return g

    # ------------------------------------------------------------- ladder
    def ladder(self, name, bottom, top, width=0.45, pitch=0.3, rail=0.06, rung=0.045, across=None,
               first=None, color="wood", rung_color=None, ends=None):
        """Two rails from `bottom` to `top` (their centerline), `width` apart
        (center to center), and rungs every `pitch` along them, each butted
        into both rails. ends: passed to both rails (e.g. ((0, 0, 1), platform)
        = level feet on the ground, heads cut against the platform). across:
        the direction from the left rail to the right (default horizontal,
        square to the ladder). Default ends: feet cut level when `bottom` is
        on the ground; lean the top against the platform's edge (or pass
        ends=((0, 0, 1), deck) for a ladder that runs into the deck's
        underside). Returns a Group (.rails, .rungs, .pitch) and declares
        '<name>_rung_pitch' (0.25-0.36) and '<name>_clear_width' (>= 0.35)."""
        B, T = Vector(bottom), Vector(top)
        if ends is None:
            ends = ((0, 0, 1), None) if B.z <= 0.02 else (None, None)
        ax = (T - B).normalized()
        L = (T - B).length
        side = Vector(across).normalized() if across else ax.cross(Vector((0, 0, 1)))
        if side.length < 1e-6:
            side = Vector((1, 0, 0))
        side.normalize()
        rl = self.beam(f"{name}_rail_l", B - side * width / 2, T - side * width / 2, size=rail, color=color,
                       ends=ends)
        rr = self.beam(f"{name}_rail_r", B + side * width / 2, T + side * width / 2, size=rail, color=color,
                       ends=ends)
        f = pitch if first is None else first
        rungs = []
        s = f
        i = 0
        while s <= L - 0.08:
            p = B + ax * s
            rungs.append(self.beam(f"{name}_rung_{i}", p - side * width / 2, p + side * width / 2, size=rung,
                                   sides=6, color=rung_color or color, ends=(rl, rr)))
            s += pitch
            i += 1
        g = Group([rl, rr] + rungs)
        g.rails, g.rungs, g.pitch = (rl, rr), rungs, pitch
        self.dim(f"{name}_rung_pitch", pitch, 0.25, 0.36)
        self.dim(f"{name}_clear_width", width - rail, 0.35, None)
        return g

    # ------------------------------------------------------------- masonry
    def masonry_ring(self, name, center, radius, height, depth=0.26, course=0.18, stone=0.4, sink=0.03,
                     colors=("stone", "stone_light", "stone_dark"), chamfer=0.0, jitter=0.008):
        """Round wall of stones (a well, a tower base): `radius` outside,
        `depth` thick, courses about `course` high from `sink` below the
        ground to `height`; every course turned half a stone against the one
        below (running bond), each stone resting on the course under it and
        pressed against its neighbours. Returns a Group (.stones, .top_z)."""
        c = Vector(center)
        nc = max(1, int(round((height + sink) / course)))
        ch = (height + sink) / nc
        per = max(6, int(round(2 * math.pi * (radius - depth / 2) / stone)))
        rng = self.rng(name)
        stones = []
        step = 2 * math.pi / per
        for k in range(nc):
            z0 = c.z - sink + k * ch
            for i in range(per):
                a0 = step * (i + 0.5 * (k % 2))
                b = self._part(f"{name}_{k}_{i}", _wedge_bm(radius - depth, radius, a0, a0 + step, ch),
                               rng.choice(colors), (0, 0, 0), (0, 0, 0))
                out = rng.uniform(0, jitter)          # some stones stand a little proud
                b.move(math.cos(a0 + step / 2) * out + c.x, math.sin(a0 + step / 2) * out + c.y, z0)
                stones.append(b)
        g = Group(stones)
        g.stones, g.top_z, g.courses, g.per_course = stones, c.z - sink + nc * ch, nc, per
        return g

    def masonry_wall(self, name, start, end, height, depth=0.3, course=0.2, stone=0.45, sink=0.0,
                     openings=(), lintel=None, bearing=0.15, lintel_color="wood",
                     colors=("stone", "stone_light", "stone_dark"), chamfer=0.0, ground=0.0, jitter=0.006,
                     bond=(None, None)):
        """Straight wall of stones from `start` to `end` (the wall's center
        line on the ground): courses about `course` high, running bond (odd
        courses start with a half stone, so both ends stay flush and a kit
        piece meets its neighbour on the grid line), each stone resting on
        the one below. openings: [(u0, u1, z_top)] along the wall from
        `start` (m); z_top snaps to the nearest course line. lintel=h puts a
        beam over every opening: h high (whole courses), `bearing` into the
        wall on each side, 2 cm proud of both faces, the stones cut around
        it (never overlapping it). bond=(at_start, at_end): None keeps that
        end flush; "even" or "odd" makes it a bonded corner with another wall
        that starts or ends at the same point: in even (or odd) courses this
        wall's end stone runs depth/2 past the point through the corner block,
        in the other courses it stops depth/2 short, at the face of the other
        wall's stone. Give the two walls opposite parities at their shared
        point. Corner stones are not jittered, so the walls never overlap or
        crack there. Returns a Group (.stones, .lintels, .openings with the
        snapped tops, .top_z)."""
        A, B = Vector(start), Vector(end)
        D = B - A
        D.z = 0
        L = D.length
        D.normalize()
        ang = math.degrees(math.atan2(D.y, D.x))
        nc = max(1, int(round((height + sink) / course)))
        ch = (height + sink) / nc
        base = ground - sink
        ns = max(1, int(round(L / stone)))
        sl = L / ns
        rng = self.rng(name)
        mid = (A + B) / 2
        cuts_by_course = [[] for _ in range(nc)]     # (u0, u1) spans to leave empty per course
        snapped, lintel_spans = [], []
        for o0, o1, top in openings:
            kt = max(1, min(nc, int(round((top - base) / ch))))
            snapped.append((o0, o1, base + kt * ch))
            for k in range(kt):
                cuts_by_course[k].append((o0, o1))
            if lintel:
                kl = max(1, int(round(lintel / ch)))
                l0, l1 = max(0.0, o0 - bearing), min(L, o1 + bearing)
                for k in range(kt, min(nc, kt + kl)):
                    cuts_by_course[k].append((l0, l1))
                lintel_spans.append((l0, l1, base + kt * ch, base + min(nc, kt + kl) * ch))
        half = depth / 2

        def _span(mode, k):
            if mode is None:
                return 0.0
            own = (k % 2 == 0) == (mode == "even")
            return half if own else -half

        stones = []
        for k in range(nc):
            z0 = base + k * ch
            ua, ub = -_span(bond[0], k), L + _span(bond[1], k)
            cuts = [ua] + [sl * (i + (0.5 if k % 2 else 0)) for i in range(1, ns + (1 if k % 2 else 0))] + [ub]
            cuts = sorted({round(x, 6) for x in cuts if ua <= x <= ub})
            if len(cuts) > 2 and cuts[1] - cuts[0] < 0.6 * sl:     # no sliver at a shortened end
                cuts.pop(1)
            if len(cuts) > 2 and cuts[-1] - cuts[-2] < 0.6 * sl:
                cuts.pop(-2)
            for i, (u0, u1) in enumerate(zip(cuts, cuts[1:])):
                pieces = [(u0, u1)]
                for c0, c1 in cuts_by_course[k]:
                    nxt = []
                    for a0, a1 in pieces:
                        if a1 <= c0 or a0 >= c1:
                            nxt.append((a0, a1))
                            continue
                        if a0 < c0:
                            nxt.append((a0, c0))
                        if a1 > c1:
                            nxt.append((c1, a1))
                    pieces = nxt
                for j, (a0, a1) in enumerate(pieces):
                    if a1 - a0 < 0.03:
                        continue
                    b = self.box(f"{name}_{k}_{i}_{j}", (a1 - a0, depth, ch), color=rng.choice(colors),
                                 chamfer=chamfer)
                    corner = (bond[0] and a0 < half + 1e-6) or (bond[1] and a1 > L - half - 1e-6)
                    b.move((a0 + a1) / 2 - L / 2, 0.0 if corner else rng.uniform(-jitter, jitter), 0)
                    b.rotate(z=ang)
                    b.move(mid.x, mid.y, z0)
                    stones.append(b)
        lintels = []
        for n_, (l0, l1, z0, z1) in enumerate(lintel_spans):
            b = self.box(f"{name}_lintel_{n_}", (l1 - l0, depth + 0.04, z1 - z0), color=lintel_color, chamfer=chamfer)
            b.move((l0 + l1) / 2 - L / 2, 0, 0)
            b.rotate(z=ang)
            b.move(mid.x, mid.y, z0)
            lintels.append(b)
        g = Group(stones + lintels)
        g.stones, g.lintels, g.openings, g.top_z = stones, lintels, snapped, base + nc * ch
        return g

    # ------------------------------------------------------------- logs
    def log_walls(self, name, width, depth, height, log=0.26, overhang=None, sides=8, openings=(),
                  jamb=0.07, color="bark", end_color="wood_light", jamb_color="wood"):
        """Four log walls around a width x depth floor (log centerlines on
        that rectangle, centered on the pivot), notched at the corners the
        way log cabins are: the front/back logs and the side logs alternate
        half a log in height at every corner, each log rests on the one
        below in its wall (tangent: no gap, no overlap), and every log runs
        `overhang` (default 0.8 x log) past the outside of the corner. The
        side walls start with a half-buried sill log.
        openings: [(wall, u0, u1, z0, z1)], wall 'front' (-Y), 'back' (+Y),
        'left' (-X) or 'right' (+X), u along the wall measured from its
        center (x for front/back, y for left/right): every log crossing the
        opening is cut and butts into a vertical jamb board at u0 and u1.
        Returns a Group (.logs, .jambs, .top_z, .openings: the clear
        openings (wall, u0, u1, z0, z1) between jambs and remaining logs)."""
        r = log / 2
        ov = log * 0.8 if overhang is None else overhang
        hw, hd = width / 2, depth / 2
        n = self._sides(sides, r)
        walls = {"front": ("x", -hd, hw, 0.0), "back": ("x", hd, hw, 0.0),
                 "left": ("y", -hw, hd, 0.5), "right": ("y", hw, hd, 0.5)}
        logs, jambs, clear = [], [], []
        top = 0.0
        for wall, (axis, off, half, phase) in walls.items():
            ext = half + r + ov
            along = (1, 0, 0) if axis == "x" else (0, 1, 0)
            ops = [o for o in openings if o[0] == wall]
            centers = []
            k = -1 if phase else 0
            while (k + phase) * log + r - r < height - 1e-6:
                centers.append((k, (k + phase) * log + r))
                k += 1
            for k, zc in centers:
                spans = [(-ext, ext)]
                for _, u0, u1, z0, z1 in ops:
                    if zc + r > z0 + 0.01 and zc - r < z1 - 0.01:
                        nxt = []
                        for a0, a1 in spans:
                            if a1 <= u0 or a0 >= u1:
                                nxt.append((a0, a1))
                                continue
                            if a0 < u0:
                                nxt.append((a0, u0))          # ends inside the jamb (never flush with it)
                            if a1 > u1:
                                nxt.append((u1, a1))
                        spans = nxt
                for j, (a0, a1) in enumerate(spans):
                    if a1 - a0 < 0.05:
                        continue
                    p0 = (a0, off, zc) if axis == "x" else (off, a0, zc)
                    p1 = (a1, off, zc) if axis == "x" else (off, a1, zc)
                    lg = self.beam(f"{name}_{wall}_{k + 1}_{j}", p0, p1, size=log, sides=n, color=color)
                    lg.paint_where(lambda c, nn, D=along: abs(nn.x * D[0] + nn.y * D[1]) > 0.9, end_color)
                    logs.append(lg)
                top = max(top, zc + r)
            for _, u0, u1, z0, z1 in ops:
                cut = [zc for _, zc in centers if zc + r > z0 + 0.01 and zc - r < z1 - 0.01]
                if not cut:
                    continue
                cz0 = max(0.0, min(cut) - r)
                cz1 = max(cut) + r
                for side, u in (("a", u0), ("b", u1)):
                    at = (u, off, cz0) if axis == "x" else (off, u, cz0)
                    size = (jamb, log + 0.02, cz1 - cz0) if axis == "x" else (log + 0.02, jamb, cz1 - cz0)
                    jambs.append(self.box(f"{name}_{wall}_jamb_{len(jambs)}{side}", size, at=at, color=jamb_color))
                clear.append((wall, u0 + jamb / 2, u1 - jamb / 2, cz0, cz1))
        g = Group(logs + jambs)
        g.logs, g.jambs, g.top_z, g.openings = logs, jambs, top, clear
        return g

    # ------------------------------------------------------------- hinge
    def hinge(self, bone, parts, edge="-x", axis="z", parent="root", third="center", at=None):
        """Bone on the hinge line of a door, gate leaf, shutter, lid or
        swinging board, binding `parts` to it. edge: the side of the parts'
        bounds the hinge is on ('-x', '+x', '-y', '+y', '-z', '+z'); axis: the
        hinge direction ('x', 'y' or 'z'); third: where across the leaf's
        thickness the hinge sits ('low', 'center', 'high'). The bone runs
        along the hinge, so a clip that rotates about that axis swings the
        leaf around its edge. at: give the head point yourself instead."""
        ps = list(parts) if isinstance(parts, (list, tuple)) else [parts]
        lo = Vector([min(p.bounds()[0][i] for p in ps) for i in range(3)])
        hi = Vector([max(p.bounds()[1][i] for p in ps) for i in range(3)])
        ai = "xyz".index(axis)
        si = "xyz".index(edge[1])
        if ai == si:
            raise ValueError(f"hinge '{bone}': the edge {edge} cannot lie along the axis {axis}")
        ti = 3 - ai - si
        if at is not None:
            head = Vector(at)
        else:
            head = (lo + hi) / 2
            head[si] = lo[si] if edge[0] == "-" else hi[si]
            head[ti] = {"low": lo[ti], "center": (lo[ti] + hi[ti]) / 2, "high": hi[ti]}[third]
            head[ai] = lo[ai]
        tail = head.copy()
        tail[ai] = head[ai] + max(hi[ai] - lo[ai], 0.1)
        self.bone(bone, head, tail, parent=parent)
        for p in ps:
            p.to(bone)
        return bone
