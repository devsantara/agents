"""Geometry: Part objects and faceted primitives built with bmesh.

Every primitive is built in asset-local space (meters, Z up, front = -Y) with
its own origin at the point named in its docstring, then moved by ``at`` and
rotated by ``rot`` (XYZ euler degrees about that origin). Transforms are baked
into the vertices immediately, so parts never carry object transforms.

Faces store a palette color in an int face layer (index + 1, 0 = unpainted).
Colors become atlas UVs when the asset is finalized.
"""

import math
import random

import bmesh
from mathutils import Euler, Matrix, Vector

COLOR_LAYER = "lp_color"


def new_bm():
    bm = bmesh.new()
    bm.faces.layers.int.new(COLOR_LAYER)
    return bm


def _vec(v):
    if isinstance(v, (int, float)):
        return Vector((v, v, v))
    return Vector(v)


def placement_matrix(at=(0, 0, 0), rot=(0, 0, 0)):
    r = Euler([math.radians(a) for a in rot], "XYZ").to_matrix().to_4x4()
    return Matrix.Translation(Vector(at)) @ r


class Part:
    """One shell of an asset: a closed or open piece glued to the others.

    Parts stay separate shells in the final mesh (paper rule 6: built from
    parts) but are joined into one object with one material at finalize.
    """

    def __init__(self, asset, name, bm, color=None, two_sided=False, back_color=None):
        self.asset = asset
        self.name = name
        self.bm = bm
        self.bone = None
        self.chain = None  # list of bone names for smooth chain weights
        self.two_sided = two_sided
        self.back_color = back_color
        self.axis = None  # (start, end) for members built with a.beam
        if color is not None:
            self.paint(color)

    # ---------------------------------------------------------------- info
    @property
    def tris(self):
        return sum(len(f.verts) - 2 for f in self.bm.faces)

    def bounds(self):
        xs = [v.co.x for v in self.bm.verts]
        ys = [v.co.y for v in self.bm.verts]
        zs = [v.co.z for v in self.bm.verts]
        return Vector((min(xs), min(ys), min(zs))), Vector((max(xs), max(ys), max(zs)))

    def __repr__(self):
        return f"<Part {self.name} tris={self.tris} bone={self.bone}>"

    # ----------------------------------------------------------- transforms
    def transform(self, matrix):
        bmesh.ops.transform(self.bm, matrix=matrix, verts=self.bm.verts)
        if self.axis:
            self.axis = tuple(matrix @ Vector(pt) for pt in self.axis)
        if matrix.determinant() < 0:
            bmesh.ops.reverse_faces(self.bm, faces=self.bm.faces)
        return self

    def move(self, x=0.0, y=0.0, z=0.0):
        return self.transform(Matrix.Translation(Vector((x, y, z))))

    def rotate(self, x=0.0, y=0.0, z=0.0, pivot=(0, 0, 0)):
        p = Vector(pivot)
        r = Euler((math.radians(x), math.radians(y), math.radians(z)), "XYZ").to_matrix().to_4x4()
        return self.transform(Matrix.Translation(p) @ r @ Matrix.Translation(-p))

    def scale(self, s, pivot=(0, 0, 0)):
        s = _vec(s)
        p = Vector(pivot)
        m = Matrix.Diagonal((s.x, s.y, s.z, 1.0))
        return self.transform(Matrix.Translation(p) @ m @ Matrix.Translation(-p))

    def lean(self, dx=0.0, dy=0.0, z0=None, z1=None):
        """Shear: offset grows linearly from 0 at z0 to (dx, dy) at z1.

        Gives trunks, walls and legs the slight lean that stops them looking
        computer-made.
        """
        lo, hi = self.bounds()
        z0 = lo.z if z0 is None else z0
        z1 = hi.z if z1 is None else z1
        span = max(z1 - z0, 1e-6)
        for v in self.bm.verts:
            t = min(max((v.co.z - z0) / span, 0.0), 1.0)
            v.co.x += dx * t
            v.co.y += dy * t
        return self

    def jitter(self, amount, seed=None, axes="xyz", keep_below=None, only=None):
        """Random vertex offsets for hand-made imperfection.

        amount: max offset in meters. keep_below: verts with z <= this stay put
        (keeps bases flat on the ground). only: optional fn(co) -> bool.
        Non-planar faces this creates are triangulated at finalize.
        """
        rng = self.asset.rng(seed if seed is not None else self.name)
        for v in self.bm.verts:
            if keep_below is not None and v.co.z <= keep_below + 1e-6:
                continue
            if only is not None and not only(v.co.copy()):
                continue
            if "x" in axes:
                v.co.x += rng.uniform(-amount, amount)
            if "y" in axes:
                v.co.y += rng.uniform(-amount, amount)
            if "z" in axes:
                v.co.z += rng.uniform(-amount, amount)
        return self

    # --------------------------------------------------------------- color
    def _layer(self):
        return self.bm.faces.layers.int[COLOR_LAYER]

    def paint(self, color):
        idx = self.asset.style.color_index(color) + 1
        lay = self._layer()
        for f in self.bm.faces:
            f[lay] = idx
        return self

    def paint_where(self, fn, color):
        """Paint faces where fn(center, normal) is true. Both are Vectors."""
        idx = self.asset.style.color_index(color) + 1
        lay = self._layer()
        n = 0
        for f in self.bm.faces:
            if fn(f.calc_center_median(), f.normal.copy()):
                f[lay] = idx
                n += 1
        return n

    def paint_top(self, color, min_dot=0.6):
        """Paint faces that point up (snow caps, grass tops, moss)."""
        return self.paint_where(lambda c, n: n.z >= min_dot, color)

    # --------------------------------------------------------------- copies
    def copy(self, name=None):
        bm = self.bm.copy()
        p = Part(self.asset, name or f"{self.name}_copy", bm, two_sided=self.two_sided, back_color=self.back_color)
        p.bone = self.bone
        p.chain = list(self.chain) if self.chain else None
        p.axis = tuple(Vector(pt) for pt in self.axis) if self.axis else None
        self.asset.parts.append(p)
        return p

    def mirror(self, axis="X", name=None):
        """Mirrored copy across the asset's local axis plane (X: left/right)."""
        p = self.copy(name or f"{self.name}_mirror")
        s = {"X": (-1, 1, 1), "Y": (1, -1, 1), "Z": (1, 1, -1)}[axis.upper()]
        p.transform(Matrix.Diagonal((*s, 1.0)))
        return p

    def shell(self, name, where, color, thickness=0.012, gap=0.004):
        """Clothing or armor layer cut from this part: the faces where
        where(center, normal) is true, pushed out by gap, given a real
        thickness, as a new part on the same bone. Overall bib, vest, collar,
        apron, belt band, shoulder pad, sleeve cuff, roof trim. Layers with
        an edge read as clothing; paint alone reads as a printed toy."""
        faces = [f for f in self.bm.faces if where(f.calc_center_median(), f.normal.copy())]
        if not faces:
            raise ValueError(f"shell '{name}': no faces of '{self.name}' match")
        bm = build_shell(self.bm, faces, thickness, gap)
        p = self.asset._part(name, bm, color, (0, 0, 0), (0, 0, 0))
        p.bone = self.bone
        p.chain = list(self.chain) if self.chain else None
        return p

    def meet(self, *targets, end=None, joint="butt", embed=0.01, end_color=None):
        """Cut this straight member's end to the parts it joins, like a
        carpenter: stretched if it stops short, trimmed if it runs in too
        deep, its end on the face of each target (several = a corner), sunk
        `embed` into it. A normal (x, y, z) instead of a part = a plain cut
        through `end`. end: a point near the end to cut (default: the end
        nearer the targets). joint='lap' for a member lying across the
        target's face. For boxes, cylinders and other straight parts; build
        new members with a.beam(..., ends=...)."""
        from . import joinery
        joinery.meet(self, targets[0] if len(targets) == 1 else list(targets), end=end, joint=joint,
                     embed=embed, end_color=end_color)
        return self

    def drop(self, onto=None, sink=0.005, up=False):
        """Move the part straight down until it rests on the ground (z = 0)
        or on `onto` (a Part or a list of Parts), sunk `sink` into it. Use it
        for anything that lies or stands on something: windfall fruit, a mug
        on a table, a sack on a cart, a rock on a slope, a rotated log.
        up=True moves it up instead, into the part above (a pine cone under
        its branch, a lamp under a bracket). Returns the distance moved."""
        self.bm.verts.ensure_lookup_table()
        if onto is None and not up:
            dz = -sink - min(v.co.z for v in self.bm.verts)
            self.move(0, 0, dz)
            return dz
        from mathutils.bvhtree import BVHTree
        targets = onto if isinstance(onto, (list, tuple)) else [onto]
        if not targets or targets[0] is None:
            raise ValueError(f"part '{self.name}': drop(up=True) needs onto=<the part above>")
        trees = [BVHTree.FromBMesh(t.bm) for t in targets]
        d = Vector((0, 0, 1 if up else -1))
        best = None
        for v in self.bm.verts:
            for t in trees:
                loc, nrm, _, dist = t.ray_cast(v.co - d * 1e-4, d, 50.0)
                if loc is None:
                    continue
                if nrm.dot(d) > 0:      # leaving it: this vertex is already inside, so the part rests on it
                    return 0.0
                if best is None or dist < best:
                    best = dist
        if best is None:
            raise ValueError(f"part '{self.name}': nothing of {[t.name for t in targets]} "
                             f"{'above' if up else 'below'} it to rest on")
        move = d * (best - 1e-4 + sink)
        self.move(*move)
        return move.z

    def loose(self, reason):
        """Say this part floats on purpose (smoke puff, spark, magic orb,
        a bird in flight). Every other part must touch something that is
        held: the build reports a floating part as an error."""
        self.loose_reason = str(reason) or "floats on purpose"
        return self

    def to(self, bone):
        """Bind this part rigidly (weight 1.0) to a bone."""
        self.bone = bone
        return self

    def to_chain(self, bones):
        """Bind with smooth weights blended along a bone chain (trunks, tails)."""
        self.chain = list(bones)
        return self


# ---------------------------------------------------------------------------
# Primitive builders. Each returns a bmesh; Asset wraps them into Parts.
# ---------------------------------------------------------------------------

def _ring(bm, center, radius, sides, z=0.0, offset=0.0):
    out = []
    for i in range(sides):
        a = offset + 2 * math.pi * i / sides
        out.append(bm.verts.new((center[0] + radius * math.cos(a), center[1] + radius * math.sin(a), z)))
    return out


def _recalc(bm):
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces[:])


def build_box(size, chamfer=0.0, origin="bottom"):
    sx, sy, sz = size
    bm = new_bm()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=(sx, sy, sz), verts=bm.verts)
    if origin == "bottom":
        bmesh.ops.translate(bm, vec=(0, 0, sz / 2), verts=bm.verts)
    if chamfer > 0:
        c = min(chamfer, 0.45 * min(sx, sy, sz))
        bmesh.ops.bevel(bm, geom=bm.edges[:], offset=c, segments=1, affect="EDGES", clamp_overlap=True)
    _recalc(bm)
    return bm


def build_lathe(profile, sides, offset=0.0, cap_bottom=True, cap_top=True):
    """Revolve [(radius, z), ...] (bottom to top) around Z.

    A radius of 0 at either end becomes a single pole vertex. Faces between
    rings are planar trapezoids, so lathed forms are paper-plausible.
    """
    bm = new_bm()
    rings = []
    for r, z in profile:
        if r <= 1e-6:
            rings.append([bm.verts.new((0, 0, z))])
        else:
            rings.append(_ring(bm, (0, 0), r, sides, z, offset))
    for a, b in zip(rings[:-1], rings[1:]):
        if len(a) == 1 and len(b) == 1:
            continue
        if len(a) == 1:
            for i in range(sides):
                bm.faces.new((a[0], b[i], b[(i + 1) % sides]))
        elif len(b) == 1:
            for i in range(sides):
                bm.faces.new((a[i], a[(i + 1) % sides], b[0]))
        else:
            for i in range(sides):
                j = (i + 1) % sides
                bm.faces.new((a[i], a[j], b[j], b[i]))
    if cap_bottom and len(rings[0]) > 2:
        bm.faces.new(list(reversed(rings[0])))
    if cap_top and len(rings[-1]) > 2:
        bm.faces.new(rings[-1])
    _recalc(bm)
    return bm


def build_cylinder(sides, radius, height, radius_top=None, caps=(True, True), offset=0.0):
    rt = radius if radius_top is None else radius_top
    return build_lathe([(radius, 0.0), (rt, height)], sides, offset, caps[0], caps[1])


def build_cone(sides, radius, height, base_cap=True, offset=0.0):
    return build_lathe([(radius, 0.0), (0.0, height)], sides, offset, base_cap, False)


def build_tube(path, radii, sides, caps=(True, True), offset=0.0):
    """Sweep a ring along a polyline. radii: one value or one per point.

    Bent tubes produce non-planar quads; finalize triangulates them so every
    face stays flat.
    """
    pts = [Vector(p) for p in path]
    if isinstance(radii, (int, float)):
        radii = [radii] * len(pts)
    assert len(radii) == len(pts), "tube: radii must match path length"
    tangents = []
    for i in range(len(pts)):
        if i == 0:
            t = pts[1] - pts[0]
        elif i == len(pts) - 1:
            t = pts[-1] - pts[-2]
        else:
            t = (pts[i] - pts[i - 1]).normalized() + (pts[i + 1] - pts[i]).normalized()
        tangents.append(t.normalized())
    # parallel transport frame
    t0 = tangents[0]
    ref = Vector((0, 0, 1)) if abs(t0.z) < 0.9 else Vector((1, 0, 0))
    n = t0.cross(ref).normalized()
    frames = []
    for i, t in enumerate(tangents):
        if i > 0:
            rot = tangents[i - 1].rotation_difference(t)
            n = rot @ n
        b = t.cross(n).normalized()
        frames.append((n.normalized(), b))
    bm = new_bm()
    rings = []
    for p, r, (nn, bb) in zip(pts, radii, frames):
        if r <= 1e-6:
            rings.append([bm.verts.new(p)])
            continue
        ring = []
        for k in range(sides):
            a = offset + 2 * math.pi * k / sides
            ring.append(bm.verts.new(p + r * (math.cos(a) * nn + math.sin(a) * bb)))
        rings.append(ring)
    for a, b in zip(rings[:-1], rings[1:]):
        if len(a) == 1 and len(b) == 1:
            continue
        if len(a) == 1:
            for k in range(sides):
                bm.faces.new((a[0], b[k], b[(k + 1) % sides]))
        elif len(b) == 1:
            for k in range(sides):
                bm.faces.new((a[k], a[(k + 1) % sides], b[0]))
        else:
            for k in range(sides):
                j = (k + 1) % sides
                bm.faces.new((a[k], a[j], b[j], b[k]))
    if caps[0] and len(rings[0]) > 2:
        bm.faces.new(list(reversed(rings[0])))
    if caps[1] and len(rings[-1]) > 2:
        bm.faces.new(rings[-1])
    _recalc(bm)
    return bm


def build_blob(size, subdiv=1, jitter=0.12, flatten_bottom=None, rng=None):
    """Faceted ball: icosphere with radial jitter, scaled to size (x, y, z).

    Origin at the center. subdiv 0 = 20 tris (joints, berries, pebbles: reads
    as a gem), 1 = 80 tris (canopy clumps, bushes), 2 = 320 tris (hero
    clumps only). flatten_bottom: how much to cut off the bottom, as a
    fraction of the radius (1.0 = a dome cut at the center, 0.3 = a slight
    flat seat).
    """
    rng = rng or random.Random(0)
    bm = new_bm()
    # Blender's icosphere counts the bare icosahedron as subdivisions=1
    bmesh.ops.create_icosphere(bm, subdivisions=int(subdiv) + 1, radius=1.0)
    for v in bm.verts:
        v.co *= 1.0 + rng.uniform(-jitter, jitter)
    if flatten_bottom:
        # cut with a plane and cap it: one clean planar bottom face instead of
        # squashed slivers (clamping vertices would leave tiny triangles)
        cut = -1.0 + max(0.0, min(flatten_bottom, 1.6))
        res = bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], dist=1e-5,
                                     plane_co=(0, 0, cut), plane_no=(0, 0, -1), clear_outer=True)
        edges = [e for e in res["geom_cut"] if isinstance(e, bmesh.types.BMEdge)]
        if edges:
            bmesh.ops.holes_fill(bm, edges=edges, sides=0)
        bmesh.ops.dissolve_degenerate(bm, edges=bm.edges[:], dist=1e-4)
    sx, sy, sz = size
    bmesh.ops.scale(bm, vec=(sx / 2, sy / 2, sz / 2), verts=bm.verts)
    _recalc(bm)
    return bm


def build_rock(size, cuts=5, rng=None):
    """Faceted rock: icosphere cut by large random planes, flat bottom.

    Origin at the bottom center. Good rocks have 3 to 6 dominant planes and a
    clear top; cuts=4..6 gives that. A cut that leaves a sliver face or a
    broken edge is re-rolled, so small stones stay clean.
    """
    rng = rng or random.Random(0)
    for attempt in range(8):
        bm = _rock_once(cuts, random.Random(rng.random()) if attempt else rng)
        # split faces the corner welding bent, as the build will, then judge
        bm.normal_update()
        bent = [f for f in bm.faces if len(f.verts) > 3 and
                max(abs((v.co - f.calc_center_median()).dot(f.normal)) for v in f.verts) > 1e-4]
        if bent:
            bmesh.ops.triangulate(bm, faces=bent, quad_method="BEAUTY", ngon_method="BEAUTY")
        ok = (all(f.calc_area() > 0.004 for f in bm.faces) and
              all(e.calc_length() > 0.05 for e in bm.edges) and
              all(len(e.link_faces) == 2 for e in bm.edges) and
              all(len(v.link_edges) <= 8 for v in bm.verts))
        if ok or attempt == 7:
            break
        bm.free()
    zs = [v.co.z for v in bm.verts]
    xs = [v.co.x for v in bm.verts]
    ys = [v.co.y for v in bm.verts]
    w, d, h = max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs)
    cx, cy = (max(xs) + min(xs)) / 2, (max(ys) + min(ys)) / 2
    bmesh.ops.translate(bm, vec=(-cx, -cy, -min(zs)), verts=bm.verts)
    sx, sy, sz = size
    bmesh.ops.scale(bm, vec=(sx / w, sy / d, sz / h), verts=bm.verts)
    _recalc(bm)
    return bm


def _rock_once(cuts, rng):
    bm = new_bm()
    bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1.0)
    for v in bm.verts:
        v.co *= 1.0 + rng.uniform(-0.08, 0.08)
    for _ in range(cuts):
        ang = rng.uniform(0, 2 * math.pi)
        tilt = rng.uniform(-0.2, 0.9)
        nrm = Vector((math.cos(ang), math.sin(ang), tilt)).normalized()
        d = rng.uniform(0.55, 0.8)
        res = bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], dist=1e-5,
                                     plane_co=nrm * d, plane_no=nrm, clear_outer=True)
        edges = [e for e in res["geom_cut"] if isinstance(e, bmesh.types.BMEdge)]
        if edges:
            bmesh.ops.holes_fill(bm, edges=edges, sides=0)
    res = bmesh.ops.bisect_plane(bm, geom=bm.verts[:] + bm.edges[:] + bm.faces[:], dist=1e-5,
                                 plane_co=(0, 0, -0.45), plane_no=(0, 0, -1), clear_outer=True)
    edges = [e for e in res["geom_cut"] if isinstance(e, bmesh.types.BMEdge)]
    if edges:
        bmesh.ops.holes_fill(bm, edges=edges, sides=0)
    # a cut landing a hair away from a corner leaves a sliver that collapses
    # once the rock is scaled down to a stone: weld such corners (unit size)
    bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=0.06)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges[:], dist=1e-4)
    return bm


def build_prism(profile, depth, chamfer=0.0):
    """Extrude a 2D profile [(x, z), ...] (drawn as seen from the front, -Y)
    along Y, centered on y = 0. Profile first: trace the most identifying
    view (axe head, blade, ear, gable wall), then give it depth.
    """
    bm = new_bm()
    front = [bm.verts.new((x, -depth / 2, z)) for x, z in profile]
    back = [bm.verts.new((x, depth / 2, z)) for x, z in profile]
    n = len(profile)
    bm.faces.new(front)
    bm.faces.new(list(reversed(back)))
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((front[i], front[j], back[j], back[i]))
    _recalc(bm)
    if chamfer > 0:
        edges = [e for e in bm.edges if abs(e.verts[0].co.y - e.verts[1].co.y) < 1e-6]
        bmesh.ops.bevel(bm, geom=edges, offset=chamfer, segments=1, affect="EDGES", clamp_overlap=True)
        _recalc(bm)
    return bm


def build_sheet(profile):
    """A single flat sheet from a 2D profile [(x, z), ...] in the XZ plane,
    facing -Y. Leaves, flags, grass blades, ears, paper cut-outs."""
    bm = new_bm()
    verts = [bm.verts.new((x, 0.0, z)) for x, z in profile]
    f = bm.faces.new(verts)
    f.normal_update()
    if f.normal.y > 0:
        bmesh.ops.reverse_faces(bm, faces=[f])
    return bm


def build_mesh(verts, faces):
    bm = new_bm()
    vs = [bm.verts.new(v) for v in verts]
    for f in faces:
        bm.faces.new([vs[i] for i in f])
    bm.normal_update()
    return bm


def build_ground(size, cells, jitter=0.3, height=0.0, height_fn=None, rng=None, diagonal="random"):
    """Irregular triangulated ground patch centered on the origin at z = 0.

    Border vertices sit exactly on the cell grid (z from height_fn only), so
    any two patches built with the same size, cells and height_fn tile
    without seams. Interior vertices are jittered in XY (fraction of a cell)
    and Z (meters), and each cell's diagonal is chosen at random, which avoids
    the stripy regular triangulation reviewers spot at once.
    """
    rng = rng or random.Random(0)
    w, d = size
    nx, ny = cells
    hx, hy = w / nx, d / ny
    bm = new_bm()
    grid = {}
    for j in range(ny + 1):
        for i in range(nx + 1):
            x = -w / 2 + i * hx
            y = -d / 2 + j * hy
            border = i in (0, nx) or j in (0, ny)
            z = height_fn(x, y) if height_fn else 0.0
            if not border:
                x += rng.uniform(-jitter, jitter) * hx
                y += rng.uniform(-jitter, jitter) * hy
                if height_fn:
                    z = height_fn(x, y)
                z += rng.uniform(-height, height)
            grid[i, j] = bm.verts.new((x, y, z))
    for j in range(ny):
        for i in range(nx):
            a, b, c, e = grid[i, j], grid[i + 1, j], grid[i + 1, j + 1], grid[i, j + 1]
            flip = rng.random() < 0.5 if diagonal == "random" else (i + j) % 2 == 0
            if flip:
                bm.faces.new((a, b, c))
                bm.faces.new((a, c, e))
            else:
                bm.faces.new((a, b, e))
                bm.faces.new((b, c, e))
    for f in bm.faces:
        f.normal_update()
        if f.normal.z < 0:
            f.normal_flip()
    return bm


def build_hex_ground(radius, rings, jitter=0.3, height=0.0, height_fn=None, rng=None, pointy=False):
    """Triangulated hexagon patch centered on the origin (flat-top by default).

    radius: center to corner. rings: subdivisions per edge. Border vertices
    are fixed, so neighbouring hex tiles share identical edges.
    """
    rng = rng or random.Random(0)
    n = rings
    step = radius / n
    bm = new_bm()
    verts = {}
    for q in range(-n, n + 1):
        for r in range(-n, n + 1):
            s = -q - r
            if max(abs(q), abs(r), abs(s)) > n:
                continue
            # axial -> cartesian (pointy-top lattice), rotate 30 deg for flat-top
            x = step * (q + r / 2.0)
            y = step * (r * math.sqrt(3) / 2.0)
            if not pointy:
                x, y = (x * math.cos(math.pi / 6) - y * math.sin(math.pi / 6),
                        x * math.sin(math.pi / 6) + y * math.cos(math.pi / 6))
            border = max(abs(q), abs(r), abs(s)) == n
            z = height_fn(x, y) if height_fn else 0.0
            if not border:
                x += rng.uniform(-jitter, jitter) * step * 0.5
                y += rng.uniform(-jitter, jitter) * step * 0.5
                if height_fn:
                    z = height_fn(x, y)
                z += rng.uniform(-height, height)
            verts[q, r] = bm.verts.new((x, y, z))
    for (q, r), v in list(verts.items()):
        a, b, c = verts.get((q + 1, r)), verts.get((q, r + 1)), verts.get((q + 1, r - 1))
        if a and b:
            bm.faces.new((v, a, b))
        if a and c:
            bm.faces.new((v, c, a))
    for f in bm.faces:
        f.normal_update()
        if f.normal.z < 0:
            f.normal_flip()
    return bm


# ---------------------------------------------------------------------------
# Detail builders: small parts that make characters and props read as
# finished (hands with thumbs, booted feet, straps, clothing layers) and
# seam-safe path tiles. Multi-color builders return (bm, colors) where
# colors[i] names the role of face i; the Asset maps roles to palette names.
# ---------------------------------------------------------------------------

def merge_into(dst, src, role=None, roles=None):
    """Append src's geometry to dst. Returns the list of new faces."""
    vmap = {v: dst.verts.new(v.co) for v in src.verts}
    out = []
    for f in src.faces:
        out.append(dst.faces.new([vmap[v] for v in f.verts]))
        if roles is not None:
            roles.append(role)
    src.free()
    return out


def _yz_prism(profile_yz, thickness, chamfer):
    """Prism whose profile [(y, z), ...] lies in the YZ plane (side view),
    extruded along X and centered on x = 0."""
    bm = build_prism([(y, z) for y, z in profile_yz], thickness, chamfer)
    # build_prism draws the profile in XZ and extrudes along Y: turn it so the
    # profile's horizontal axis becomes +Y and the extrusion becomes X
    bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(90), 3, "Z"))
    _recalc(bm)
    return bm


def build_hand(size, pose="open", thumb=True, cuff=True, chamfer=0.01):
    """Right hand hanging from the wrist at the origin: length `size` along
    -Z, palm facing +X (toward the body), thumb forward (-Y), back of the
    hand -X. Roles: 'hand', 'cuff'. Mirror for the left hand.

    pose 'open': mitten paddle (relaxed, waving, pointing). 'fist': closed
    block with the thumb across the front; a handle can pass through it, so
    use it for holding tools.
    """
    s = size
    bm, roles = new_bm(), []
    if pose == "fist":
        merge_into(bm, build_box((0.42 * s, 0.56 * s, 0.62 * s), chamfer, "center"), "hand", roles)
        bmesh.ops.translate(bm, vec=(0.02 * s, 0, -0.36 * s), verts=bm.verts)
        if thumb:  # wraps across the front of the fist, from the palm side
            t = build_box((0.36 * s, 0.15 * s, 0.15 * s), 0.0, "center")
            bmesh.ops.translate(t, vec=(0.06 * s, -0.31 * s, -0.27 * s), verts=t.verts)
            merge_into(bm, t, "hand", roles)
    else:
        prof = [(0.26 * s, 0.0), (0.29 * s, -0.5 * s), (0.25 * s, -0.84 * s), (0.12 * s, -0.98 * s),
                (-0.06 * s, -1.0 * s), (-0.2 * s, -0.9 * s), (-0.27 * s, -0.6 * s), (-0.25 * s, 0.0)]
        merge_into(bm, _yz_prism(prof, 0.5 * s, chamfer), "hand", roles)
        if thumb:
            t = build_box((0.17 * s, 0.17 * s, 0.42 * s), 0.0, "center")
            bmesh.ops.rotate(t, verts=t.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(-28), 3, "X"))
            bmesh.ops.translate(t, vec=(0.05 * s, -0.3 * s, -0.36 * s), verts=t.verts)
            merge_into(bm, t, "hand", roles)
    if cuff:
        c = build_cylinder(6, 0.3 * s, 0.2 * s)
        bmesh.ops.scale(c, vec=(1.0, 1.12, 1.0), verts=c.verts)
        bmesh.ops.translate(c, vec=(0, 0, -0.06 * s), verts=c.verts)
        merge_into(bm, c, "cuff", roles)
    _recalc(bm)
    return bm, roles


def build_boot(length, width, height, cuff=False):
    """Boot standing on the ground, origin on the ground under the ankle, toe
    pointing -Y (ankle at 30% of the length from the heel). Roles: 'sole',
    'upper', 'shaft', 'cuff'. Sole, sloped toe and shaft are separate shells:
    three readable parts where a single box reads as a brick."""
    L, W, H = length, width, height
    bm, roles = new_bm(), []
    sole = build_box((W * 1.08, L * 1.04, 0.035), 0.0, "bottom")
    bmesh.ops.translate(sole, vec=(0, -0.2 * L, 0), verts=sole.verts)
    merge_into(bm, sole, "sole", roles)
    up = [(-0.3 * L, 0.03), (0.6 * L, 0.03), (0.7 * L, 0.065), (0.64 * L, 0.11),
          (0.3 * L, 0.15), (-0.3 * L, 0.15)]
    upper = _yz_prism([(-y, z) for y, z in up], W, 0.012)      # -y: the toe goes forward
    merge_into(bm, upper, "upper", roles)
    shaft_h = max(H - 0.12, 0.02)
    shaft = build_box((W * 0.94, 0.44 * L, shaft_h), 0.008, "bottom")
    bmesh.ops.translate(shaft, vec=(0, 0.08 * L, 0.12), verts=shaft.verts)
    merge_into(bm, shaft, "shaft", roles)
    if cuff:
        c = build_box((W * 1.06, 0.5 * L, 0.04), 0.006, "bottom")
        bmesh.ops.translate(c, vec=(0, 0.08 * L, 0.12 + shaft_h - 0.035), verts=c.verts)
        merge_into(bm, c, "cuff", roles)
    _recalc(bm)
    return bm, roles


def build_strap(path, width, thickness, out=(0, -1, 0), closed=False):
    """Flat band swept along a polyline (suspenders, belts, bag straps,
    bindings, bandanas). The band lies flat against a surface whose outward
    normal is `out`: a vector, or fn(point) -> vector (e.g. radial from the
    body axis for a belt around a torso)."""
    pts = [Vector(p) for p in path]
    n = len(pts)
    rects = []
    for i, p in enumerate(pts):
        if closed:
            t = (pts[(i + 1) % n] - pts[i - 1])
        elif i == 0:
            t = pts[1] - pts[0]
        elif i == n - 1:
            t = pts[-1] - pts[-2]
        else:
            t = (pts[i] - pts[i - 1]).normalized() + (pts[i + 1] - pts[i]).normalized()
        t.normalize()
        o = Vector(out(p.copy()) if callable(out) else out)
        o = (o - t * o.dot(t))
        o = o.normalized() if o.length > 1e-9 else Vector((0, -1, 0))
        s = t.cross(o).normalized()
        rects.append([p + s * width / 2 + o * thickness / 2, p - s * width / 2 + o * thickness / 2,
                      p - s * width / 2 - o * thickness / 2, p + s * width / 2 - o * thickness / 2])
    bm = new_bm()
    vs = [[bm.verts.new(c) for c in r] for r in rects]
    segs = range(n) if closed else range(n - 1)
    for i in segs:
        a, b = vs[i], vs[(i + 1) % n]
        for k in range(4):
            j = (k + 1) % 4
            bm.faces.new((a[k], a[j], b[j], b[k]))
    if not closed:
        bm.faces.new(list(reversed(vs[0])))
        bm.faces.new(vs[-1])
    _recalc(bm)
    return bm


def build_shell(src, faces, thickness, gap):
    """Clothing / armor layer: copy the given faces of src, push them out by
    `gap` along the surface, and give them `thickness` so the layer has a
    real edge (bib, collar, vest, apron, belt band, shoulder pad, roof trim)."""
    bm = new_bm()
    vmap = {}
    for f in faces:
        for v in f.verts:
            if v not in vmap:
                vmap[v] = bm.verts.new(v.co)
        bm.faces.new([vmap[v] for v in f.verts])
    bm.normal_update()
    normals = {}
    for v in bm.verts:
        nn = Vector()
        for f in v.link_faces:
            nn += f.normal
        normals[v] = nn.normalized() if nn.length > 1e-9 else Vector()
    for v, nn in normals.items():
        v.co += nn * (gap + thickness)
    bmesh.ops.solidify(bm, geom=bm.faces[:], thickness=thickness)
    _recalc(bm)
    return bm


def _seg_dist(x, y, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    t = max(0.0, min(1.0, ((x - ax) * dx + (y - ay) * dy) / (dx * dx + dy * dy)))
    return math.hypot(x - ax - t * dx, y - ay - t * dy)


PATH_KINDS = ("grass", "straight", "corner", "t", "cross", "end")


def _path_field(kind, h):
    """Distance from (x, y) to the path centerline of a tile kind.
    straight: -Y to +Y. corner: joins -Y and +X. t: -Y to +Y plus +X.
    cross: all four edges. end: from -Y to a round dead end at the center."""
    far = 4 * h
    return {
        "grass": lambda x, y: 1e9,
        "straight": lambda x, y: abs(x),
        "corner": lambda x, y: abs(math.hypot(x - h, y + h) - h),
        "t": lambda x, y: min(abs(x), _seg_dist(x, y, 0, 0, far, 0)),
        "cross": lambda x, y: min(abs(x), abs(y)),
        "end": lambda x, y: _seg_dist(x, y, 0, -far, 0, 0),
    }[kind]


def build_path_tile(kind, size, cells, width, relief, path_relief, jitter, wobble, rolls, skirt, rng,
                    depth=0.0, bank=0.0, lip=0.0, edge_relief=0.0, relief_scale=2.2):
    """Seam-safe ground tile with an optional sunken path.

    Seam contract (identical for every tile built with the same size, cells,
    width, depth, bank, lip and edge_relief, in any 90-degree rotation):
    border vertices sit on the cell grid; grass border heights follow one
    even profile along every edge (edge_relief, 0 = flat at z = 0); the path
    crosses an edge centered, its grass edge at +-width/2 (height lip) and
    its floor edge at +-(width/2 - bank) (height -depth).
    Interior: grass vertices get XY jitter and relief, a smooth height field
    of a few gentle waves `relief_scale` m long (soft hummocks: neighbouring
    facets tilt alike, so light changes gradually; 0 = independent random
    heights per vertex, which reads as a noisy light/dark checkerboard),
    faded to the border profile over the outer cells. Path vertices sit on
    a nearly flat floor `depth` below the grass, and the path border is a
    real bank: the grass edge line and the path floor line are separate
    vertices joined by a strip of bank faces (the dirt edge you see where a
    worn path cuts into turf). Cell diagonals never cut across the path
    border. `rolls` layouts are tried and the most even one is kept.
    Returns (bm, roles) with roles 'grass', 'path', 'bank', 'skirt' per face.
    """
    if kind not in PATH_KINDS:
        raise ValueError(f"path tile kind must be one of {PATH_KINDS}")
    h = size / 2
    cell = size / cells
    hw = width / 2
    split = depth > 0 or bank > 0
    if kind != "grass":
        if abs(hw / cell - round(hw / cell)) > 1e-6:
            raise ValueError(f"path width {width} m must be a multiple of 2 cells ({2 * cell:.3f} m) so the path "
                             f"border lands on the shared edge vertices; change width or cells")
        if split and bank > hw - 0.55 * cell:
            raise ValueError(f"bank {bank} m is too wide for a {width} m path on {cell:.3f} m cells; "
                             f"use bank <= {hw - 0.55 * cell:.3f} or more cells")
    inner = hw - bank
    f = _path_field(kind, h)
    G, E, P = "grass", "edge", "path"

    def edge_z(t):
        # one even profile for every tile edge (z(t) = z(-t), equal at both
        # corners), so any edge meets any other in any rotation
        if edge_relief <= 0:
            return 0.0
        k = 2 * math.pi * t / size
        return edge_relief * (0.6 * math.cos(2 * k) + 0.4 * math.cos(3 * k))

    def proj(x, y, target):
        for _ in range(12):
            d = f(x, y)
            e = 1e-4
            gx = (f(x + e, y) - f(x - e, y)) / (2 * e)
            gy = (f(x, y + e) - f(x, y - e)) / (2 * e)
            g2 = gx * gx + gy * gy
            if g2 < 1e-9 or abs(d - target) < 1e-7:
                break
            x -= (d - target) * gx / g2
            y -= (d - target) * gy / g2
        return x, y

    def tilt(a, b, c):
        u, v = b - a, c - a
        n = u.cross(v)
        return math.degrees(math.atan2(math.hypot(n.x, n.y), abs(n.z)))

    p_limit = (inner - 0.3 * cell) if split else (hw - 0.2 * cell)

    def layout(r):
        u = lambda s: r.uniform(-s, s)  # noqa: E731
        lo, hi = -relief[0], relief[1]
        mid, half = (lo + hi) / 2, (hi - lo) / 2
        waves = []
        if relief_scale > 0:
            for k, amp in ((1.0, 1.0), (0.7, 0.55), (1.45, 0.35)):
                t = r.uniform(0, 2 * math.pi)
                waves.append((math.cos(t), math.sin(t), 2 * math.pi / (relief_scale * k), r.uniform(0, 2 * math.pi), amp))
        wsum = sum(w[4] for w in waves) or 1.0

        def grass_z(x, y):
            if not waves:
                return r.uniform(lo, hi)
            fz = sum(a_ * math.sin((cx * x + cy * y) * fr + ph) for cx, cy, fr, ph, a_ in waves) / wsum
            t = max(0.0, min(1.0, (h - max(abs(x), abs(y))) / (1.5 * cell)))
            return (mid + half * fz + u(0.12 * half)) * (t * t * (3 - 2 * t))

        verts, roles, idx = [], [], {}
        for j in range(cells + 1):
            for i in range(cells + 1):
                x0, y0 = -h + i * cell, -h + j * cell
                border = i in (0, cells) or j in (0, cells)
                d = f(x0, y0)
                if border:
                    if abs(d - hw) < 1e-6:
                        role, z = E, lip
                    elif d < hw:
                        role, z = P, -depth
                    else:
                        role, z = G, edge_z(x0 if j in (0, cells) else y0)
                    co = Vector((x0, y0, z))
                else:
                    role = E if abs(d - hw) < 0.5 * cell else (P if d < hw else G)
                    if role == G:
                        x, y = x0 + u(jitter * cell), y0 + u(jitter * cell)
                        if f(x, y) < hw + 0.2 * cell:
                            x, y = x0, y0
                        co = Vector((x, y, grass_z(x, y)))
                    elif role == P:
                        x, y = x0 + u(jitter * cell), y0 + u(jitter * cell)
                        if f(x, y) > p_limit:
                            x, y = x0, y0
                        if f(x, y) > p_limit:   # a grid point inside the bank: pull it onto the floor
                            x, y = proj(x, y, p_limit - 0.1 * cell)
                        co = Vector((x, y, -depth + u(path_relief)))
                    else:
                        junction = abs(abs(x0) - hw) < 1e-6 and abs(abs(y0) - hw) < 1e-6 and kind in ("t", "cross")
                        if junction:
                            x, y = x0, y0
                        else:
                            x, y = proj(x0 + u(jitter * cell), y0 + u(jitter * cell), hw + u(wobble))
                        co = Vector((x, y, (lip + u(path_relief)) if split else u(path_relief * 2)))
                idx[i, j] = len(verts)
                verts.append(co)
                roles.append(role)
        faces, froles = [], []
        for j in range(cells):
            for i in range(cells):
                q = [idx[i, j], idx[i + 1, j], idx[i + 1, j + 1], idx[i, j + 1]]
                splits = [((q[0], q[1], q[2]), (q[0], q[2], q[3])), ((q[0], q[1], q[3]), (q[1], q[2], q[3]))]

                def bad(sp):
                    rs = [{roles[v] for v in t} for t in sp]
                    if any(P in s_ and G in s_ for s_ in rs):
                        return 2
                    return 1 if any(s_ == {E} for s_ in rs) else 0
                b0, b1 = bad(splits[0]), bad(splits[1])
                pick = splits[r.random() < 0.5] if b0 == b1 else splits[0 if b0 < b1 else 1]
                for t in pick:
                    rs = {roles[v] for v in t}
                    if P in rs and G not in rs:
                        fr = "path"
                    elif G in rs and P not in rs:
                        fr = "grass"
                    else:
                        c = (verts[t[0]] + verts[t[1]] + verts[t[2]]) / 3
                        fr = "path" if f(c.x, c.y) < hw else "grass"
                    faces.append(t)
                    froles.append(fr)
        # path/grass borders that run through a non-edge vertex cannot get a bank
        bad_border = 0
        if split:
            owners = {}
            for t, fr in zip(faces, froles):
                for a_, b_ in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])):
                    owners.setdefault((min(a_, b_), max(a_, b_)), set()).add(fr)
            bad_border = sum(1 for (a_, b_), s_ in owners.items()
                             if s_ == {"grass", "path"} and (roles[a_] != E or roles[b_] != E))
        tilts = [tilt(verts[t[0]], verts[t[1]], verts[t[2]]) for t, fr in zip(faces, froles) if fr == "grass"]
        inner_z = [v.z for v, ro in zip(verts, roles) if ro == G and abs(abs(v.x) - h) > 1e-6 and abs(abs(v.y) - h) > 1e-6]
        if tilts:
            mean = sum(tilts) / len(tilts)
            score = max(tilts) / max(mean, 1e-3) + abs(sum(inner_z) / len(inner_z) if inner_z else 0.0) * 200
        else:
            score = 0.0
        return score + 100 * bad_border, verts, faces, froles, idx, roles

    best = None
    for k in range(max(1, rolls)):
        cand = layout(random.Random(rng.random()))
        if best is None or cand[0] < best[0]:
            best = cand
    _, verts, faces, froles, idx, vroles = best

    def floor_point(i):
        x, y = verts[i].x, verts[i].y
        on_x, on_y = abs(abs(x) - h) < 1e-6, abs(abs(y) - h) < 1e-6
        if on_y and not on_x:            # bottom / top edge: the path crosses at right angles
            x = math.copysign(inner, x)
        elif on_x and not on_y:          # left / right edge
            y = math.copysign(inner, y)
        elif abs(abs(x) - hw) < 1e-6 and abs(abs(y) - hw) < 1e-6 and kind in ("t", "cross"):
            x, y = math.copysign(inner, x), math.copysign(inner, y)
        else:
            x, y = proj(x, y, inner)
        return Vector((x, y, -depth))

    bm = new_bm()
    top, bot = {}, {}

    def vtop(i):
        if i not in top:
            top[i] = bm.verts.new(verts[i])
        return top[i]

    def vbot(i):
        if not split or vroles[i] != E:
            return vtop(i)
        if i not in bot:
            bot[i] = bm.verts.new(floor_point(i))
        return bot[i]

    roles = []
    owners = {}
    for t, fr in zip(faces, froles):
        vs = [vbot(i) for i in t] if fr == "path" else [vtop(i) for i in t]
        face = bm.faces.new(vs)
        face.normal_update()
        if face.normal.z < 0:
            face.normal_flip()
        roles.append(fr)
        for a_, b_ in ((t[0], t[1]), (t[1], t[2]), (t[2], t[0])):
            owners.setdefault((min(a_, b_), max(a_, b_)), set()).add(fr)
    if split:
        for (a_, b_), s_ in owners.items():
            if s_ != {"grass", "path"} or vroles[a_] != E or vroles[b_] != E:
                continue
            face = bm.faces.new((vtop(a_), vtop(b_), vbot(b_), vbot(a_)))
            face.normal_update()
            if face.normal.z < 0:
                face.normal_flip()
            roles.append("bank")
    if skirt > 0:
        bm.normal_update()
        top_loop = _boundary_loop(bm)
        bot_loop = [bm.verts.new((v.co.x, v.co.y, -skirt)) for v in top_loop]
        n = len(top_loop)
        walls = []
        for k in range(n):
            m = (k + 1) % n
            walls.append(bm.faces.new((top_loop[k], bot_loop[k], bot_loop[m], top_loop[m])))
            roles.append("skirt")
        bottom = bm.faces.new(list(reversed(bot_loop)))
        roles.append("skirt")
        bm.normal_update()
        if bottom.normal.z > 0:
            bottom.normal_flip()
        for face in walls:
            c = face.calc_center_median()
            if face.normal.dot(Vector((c.x, c.y, 0.0))) < 0:   # side walls face outward
                face.normal_flip()
    return bm, roles


def _boundary_loop(bm):
    """Vertices of the single open boundary of a disk-like surface, in order."""
    nxt = {}
    for e in bm.edges:
        if len(e.link_faces) != 1:
            continue
        f = e.link_faces[0]
        for lp in f.loops:
            if lp.edge == e:
                nxt[lp.vert] = lp.link_loop_next.vert
    if not nxt:
        return []
    start = next(iter(nxt))
    loop, v = [start], nxt[start]
    while v is not start and len(loop) <= len(nxt):
        loop.append(v)
        v = nxt[v]
    return loop


# ---------------------------------------------------------------------------
# Nature builders: trunk with root flare, branches, grass tufts, flowers
# ---------------------------------------------------------------------------

def build_trunk(height, radius, top_radius, roots, flare, flare_height, root_depth, bend, rings, sides,
                jitter, twist, cap, rng):
    """Tree trunk and its root flare as ONE shell.

    Cross-section rings from below the ground to the top. With roots >= 3
    every ring has a rounded lobe per root (shoulder, crest, shoulder) and a
    valley vertex between roots; toward the ground the lobes swell outward
    (buttress roots, easing in over several rings: no knife-edge fins) and
    keep going out and down below z = 0, so roots grow out of the trunk and
    into the soil instead of leaning on it like sticks. Higher up the lobes
    fade into a round, slightly irregular trunk; where they have faded (the
    flare height) the trunk drops to half the sides (each root keeps its two
    shoulders), so a slim upper trunk is not cut into tall slivers. Per-vertex
    radial jitter gives the bark its faceted texture.
    Returns (bm, roles): roles 'bark' or 'root_shadow' (the valleys between
    roots near the ground, where the light does not reach).
    """
    roots = int(roots)
    lobed = roots >= 3
    n = 4 * roots if lobed else int(sides)   # per root: shoulder, crest, shoulder, valley
    fh = max(flare_height, 1e-3)
    upper = max(int(rings), 2)
    zs = [-root_depth, 0.0, 0.12 * fh, 0.3 * fh, 0.55 * fh, fh]
    zs += [fh + (height - fh) * k / upper for k in range(1, upper + 1)]
    base_ang = rng.uniform(0, 2 * math.pi)
    strength = [rng.uniform(0.7, 1.3) for _ in range(roots)] if lobed else []
    crest_jit = [rng.uniform(-0.25, 0.25) * math.pi / max(roots, 1) for _ in range(roots)] if lobed else []
    bend = Vector((bend[0], bend[1], 0.0)) if bend else Vector((0, 0, 0))
    bm = new_bm()
    ring_verts = []
    wob = [Vector((rng.uniform(-1, 1), rng.uniform(-1, 1), 0)) * 0.05 * radius for _ in zs]
    for ri, z in enumerate(zs):
        t = max(0.0, min(1.0, z / height))
        r = radius + (top_radius - radius) * t
        c = bend * (t ** 1.5) + (wob[ri] if z > fh else Vector((0, 0, 0)))
        if z <= 0:
            F = 1.0 + 0.12 * (-z / max(root_depth, 1e-3))   # roots dive into the soil, not along it
        elif z < fh:
            F = (1.0 - z / fh) ** 1.6                        # full, bulging roots (a knee), not thin fins
        else:
            F = 0.0
        tw = twist * t
        ring = []
        for k in (range(0, n, 2) if lobed and z >= fh - 1e-9 else range(n)):
            if lobed:
                root, part = divmod(k, 4)
                half = math.pi / roots
                center = base_ang + tw + 2 * math.pi * root / roots
                if part == 3:                      # valley between this root and the next
                    ang = center + half
                    grow = 0.08 * flare * F
                else:                              # shoulder, crest, shoulder: a rounded lobe
                    ang = center + crest_jit[root] + (part - 1) * 0.36 * half
                    grow = flare * strength[root] * F * (1.0 if part == 1 else 0.78)
            else:
                ang = base_ang + tw + 2 * math.pi * k / n
                grow = 0.25 * flare * F
            rr = r * (1.0 + grow) * (1.0 + (rng.uniform(-jitter, jitter) if 0 < z else 0.0))
            ring.append(bm.verts.new((c.x + rr * math.cos(ang), c.y + rr * math.sin(ang), z)))
        ring_verts.append(ring)
    roles = []
    for a_, b_ in zip(ring_verts[:-1], ring_verts[1:]):
        if len(b_) * 2 == len(a_):
            # side reduction: each upper vertex sits over an even lower one;
            # the odd lower vertex (crest or valley) fans into its two neighbours
            m = len(b_)
            for i in range(m):
                l0, l1, l2 = a_[2 * i], a_[2 * i + 1], a_[(2 * i + 2) % len(a_)]
                u0, u1 = b_[i], b_[(i + 1) % m]
                for tri in ((l0, l1, u0), (l1, l2, u1), (l1, u1, u0)):
                    bm.faces.new(tri)
                    roles.append("bark")
            continue
        for k in range(len(a_)):
            j = (k + 1) % len(a_)
            bm.faces.new((a_[k], a_[j], b_[j], b_[k]))
            # below the soil line: darker (contact shadow, damp bark)
            low = a_[k].co.z < 0.0
            roles.append("root_shadow" if low else "bark")
    if cap:
        bm.faces.new(ring_verts[-1])
        roles.append("bark")
    _recalc(bm)
    return bm, roles


def branch_path(start, direction, length, segments=4, bend=0.2, kink=0.12, rng=None):
    """Polyline for a branch: from start along direction, arcing upward by
    `bend` (fraction of length) with small random elbows (`kink`)."""
    rng = rng or random.Random(0)
    s = Vector(start)
    d = Vector(direction).normalized()
    up = Vector((0, 0, 1))
    side = d.cross(up)
    if side.length < 1e-3:
        side = Vector((1, 0, 0))
    side.normalize()
    lift = side.cross(d).normalized()
    if lift.z < 0:
        lift = -lift
    pts = [s.copy()]
    for k in range(1, segments + 1):
        t = k / segments
        p = s + d * length * t + lift * bend * length * t * t
        if k < segments:
            p += side * rng.uniform(-kink, kink) * length / segments
            p += lift * rng.uniform(-0.5, 0.5) * kink * length / segments
        pts.append(p)
    return pts


def build_tuft(height, blades, spread, width, lean, rng):
    """Grass tuft: thin three-sided blades (closed, visible from every side,
    no two-sided sheets needed) fanned out from one spot. Origin at the
    base center; the base sits 2 cm below z = 0 so it never floats."""
    bm = new_bm()
    for b in range(int(blades)):
        ang = 2 * math.pi * b / blades + rng.uniform(-0.45, 0.45)
        dx, dy = math.cos(ang), math.sin(ang)
        r0 = rng.uniform(0.0, spread * 0.45)
        base = Vector((r0 * dx, r0 * dy, -0.02))
        hgt = height * rng.uniform(0.6, 1.0)
        out = hgt * lean * rng.uniform(0.6, 1.3)
        tip = base + Vector((dx * out, dy * out, hgt + 0.02))
        w = width * rng.uniform(0.8, 1.2)
        px, py = -dy, dx
        a_ = bm.verts.new(base + Vector((px * w / 2, py * w / 2, 0)))
        b_ = bm.verts.new(base - Vector((px * w / 2, py * w / 2, 0)))
        c_ = bm.verts.new(base - Vector((dx * w * 0.45, dy * w * 0.45, 0)))
        t_ = bm.verts.new(tip)
        for tri in ((a_, b_, t_), (b_, c_, t_), (c_, a_, t_), (a_, c_, b_)):
            bm.faces.new(tri)
    _recalc(bm)
    return bm


def copy_colored(dst, src, color_index):
    """Append src's faces to dst, painted with one palette index (index + 1
    as stored in the color layer). Frees src."""
    lay = dst.faces.layers.int[COLOR_LAYER]
    vmap = {v: dst.verts.new(v.co) for v in src.verts}
    for f in src.faces:
        nf = dst.faces.new([vmap[v] for v in f.verts])
        nf[lay] = color_index
    src.free()
