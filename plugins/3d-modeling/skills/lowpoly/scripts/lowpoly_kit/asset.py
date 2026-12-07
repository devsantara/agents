"""Asset builder: parts -> one game-ready asset in its own collection.

Scene layout produced for every asset (names use the asset name, e.g.
env_oak_a):

    assets                      top collection
      assets_<category>         one per category
        env_oak_a               the asset's collection (instance_offset = pivot)
          env_oak_a_rig         armature, the asset root (only if rigged)
            env_oak_a           the mesh: all parts joined, 1 material
            env_oak_a_socket_*  empties parented to bones (attach points)
            env_oak_a_col-colonly  collision (wire, not rendered)

The root sits on a showcase slot so assets do not overlap. Export a single
asset with the glTF exporter's collection export and Scene Origin =
"Instance Offset" (or move the root to 0,0,0) and it lands at its pivot.
"""

import datetime
import hashlib
import math
import random
import re

import bmesh
import bpy
from mathutils import Matrix, Vector

from . import anim, decor, geo, joinery, relations
from .structures import Structures

NAME_RE = re.compile(r"^[a-z][a-z0-9_]*$")
ROW_SPACING = 8.0
SLOT_GAP = 1.0
TOP = "assets"


def _seed_of(*parts):
    h = hashlib.sha1("|".join(str(p) for p in parts).encode()).hexdigest()
    return int(h[:8], 16)


def mesh_fingerprint(me):
    co = [0.0] * (len(me.vertices) * 3)
    me.vertices.foreach_get("co", co)
    s = sum(round(c, 4) for c in co)
    return f"{len(me.vertices)}:{len(me.polygons)}:{s:.3f}"


class BuildError(RuntimeError):
    pass


class Asset(Structures):
    """Collects parts, rig, sockets, collision and clips; finalize() makes it real."""

    def __init__(self, style, name, category, budget=None, pivot=None, seed=None,
                 description="", build_script=None, replace="unchanged"):
        if not NAME_RE.match(name):
            raise BuildError(f"Asset name '{name}' must be lowercase letters, digits and underscores.")
        cats = style["categories"]
        if category not in cats:
            raise BuildError(f"Unknown category '{category}'. Use one of {sorted(k for k in cats if not k.startswith('_'))}.")
        self.style = style
        self.name = name
        self.category = category
        self.budget_class = budget or cats[category]["budget"]
        self.pivot = pivot or cats[category]["pivot"]
        self.seed = seed if seed is not None else _seed_of(name)
        self.description = description
        self.build_script = build_script
        self.replace = replace
        self.parts = []
        self.bones = []  # dicts: name, head, tail, parent, roll, deform
        self.sockets = []
        self.collisions = []
        self.clips = []  # dicts: clip, frames, poses, cyclic, interp
        self.primary_clip = None
        self.equips = []
        self.capsule = None
        self.notes = []
        self.joint_warnings, self.joint_gaps = [], None
        self.dims = []          # (label, value, lo, hi, at) from a.dim
        self.relations = None   # relations.static result
        self.motion = None      # relations.motion result
        self.fit = None         # relations.fit result (worn items)
        self.created = []  # datablocks created by finalize (for cleanup on error)
        self.collection = None
        self.mesh_obj = None
        self.rig_obj = None
        self.root = None

    # -------------------------------------------------------------- helpers
    def rng(self, salt=""):
        return random.Random(_seed_of(self.seed, salt))

    def seg(self, size_class):
        """Cylinder sides for a size class from the style sheet."""
        return self.style.segments(size_class)

    @property
    def chamfer(self):
        return float(self.style["chamfer"])

    def _part(self, name, bm, color, at, rot, **kw):
        if any(p.name == name for p in self.parts):
            raise BuildError(f"Duplicate part name '{name}'.")
        p = geo.Part(self, name, bm, color=color, **kw)
        if tuple(at) != (0, 0, 0) or tuple(rot) != (0, 0, 0):
            p.transform(geo.placement_matrix(at, rot))
        self.parts.append(p)
        return p

    def part(self, name):
        for p in self.parts:
            if p.name == name:
                return p
        raise KeyError(name)

    def remove(self, part):
        self.parts.remove(part)
        part.bm.free()

    @property
    def tris(self):
        return sum(p.tris for p in self.parts) + sum(p.tris for p in self.parts if p.two_sided)

    # ----------------------------------------------------------- primitives
    def box(self, name, size, at=(0, 0, 0), rot=(0, 0, 0), color=None, chamfer=0.0, origin="bottom"):
        """Box. origin 'bottom' = bottom center, 'center' = center. chamfer=True
        uses the style chamfer (one segment, catches a highlight)."""
        c = self.chamfer if chamfer is True else float(chamfer or 0)
        return self._part(name, geo.build_box(size, c, origin), color, at, rot)

    def beam(self, name, start, end, size=0.08, color=None, ends=(None, None), joint="butt",
             embed=joinery.EMBED, sides=None, up=(0, 0, 1), chamfer=0.0, end_color=None):
        """Straight member from `start` to `end` whose ends meet what they
        join like carpentry: braces, struts, rafters, joists, rungs, rails,
        legs, arms, lantern brackets. size: thickness (square) or (w, h),
        h measured toward `up`; sides=n makes it round (size = diameter).
        ends=(at_start, at_end), each None (square end at the point), a Part
        (butt on its face), a list of Parts (a corner: cut on each face) or a
        normal (x, y, z) (a plain cut through the point: level foot, plumb
        tail, miter). The member is stretched or trimmed to the face it runs
        into and sunk `embed` into it, so aim each end at the face (or the
        corner) it joins; the points need not be exact. joint='lap': it lies
        across the target's face and its end is cut flush with the far edge."""
        start, end = Vector(start), Vector(end)
        length = (end - start).length
        if length < 1e-4:
            raise BuildError(f"beam '{name}': start and end are the same point")
        D = (end - start) / length
        upv = Vector(up)
        if abs(upv.normalized().dot(D)) > 0.999:
            upv = Vector((0, 1, 0)) if abs(D.y) < 0.9 else Vector((1, 0, 0))
        zz = (upv - D * upv.dot(D)).normalized()
        yy = zz.cross(D)
        if sides:
            r = (size if isinstance(size, (int, float)) else max(size)) / 2
            bm = geo.build_cylinder(self._sides(sides, r), r, length)
            m = Matrix((yy, zz, D)).transposed().to_4x4()   # local Z along the member
            m.translation = start
        else:
            w, h = (size, size) if isinstance(size, (int, float)) else size
            c = self.chamfer if chamfer is True else float(chamfer or 0)
            bm = geo.build_box((length, w, h), c, "center")
            m = Matrix((D, yy, zz)).transposed().to_4x4()   # local X along the member
            m.translation = (start + end) / 2
        p = self._part(name, bm, color, (0, 0, 0), (0, 0, 0))
        p.transform(m)
        p.axis = (start.copy(), end.copy())
        for point, e in zip((start, end), ends):
            if e is None or (not joinery._is_vec(e) and not joinery._is_part(e) and not list(e)):
                continue
            try:
                joinery.meet(p, e, end=point, joint=joint, embed=embed, end_color=end_color)
            except joinery.JointError as err:
                raise BuildError(f"beam '{name}': {err}") from None
        return p

    def cylinder(self, name, radius, height, sides=None, radius_top=None, at=(0, 0, 0), rot=(0, 0, 0),
                 color=None, caps=(True, True), offset=0.0):
        """Tapered prism, origin at the bottom center. sides: int or size class."""
        n = self._sides(sides, radius)
        return self._part(name, geo.build_cylinder(n, radius, height, radius_top, caps, offset), color, at, rot)

    def cone(self, name, radius, height, sides=None, at=(0, 0, 0), rot=(0, 0, 0), color=None,
             base_cap=True, ragged=0.0, offset=0.0):
        """Cone, origin at the base center. ragged: jitter (m) on rim vertices
        so stacked pine skirts and roofs look hand-cut."""
        n = self._sides(sides, radius)
        bm = geo.build_cone(n, radius, height, base_cap, offset)
        p = self._part(name, bm, color, (0, 0, 0), (0, 0, 0))
        if ragged:
            rng = self.rng(name)
            for v in p.bm.verts:
                if v.co.z < 1e-6:
                    v.co.z += rng.uniform(-ragged, ragged * 0.5)
                    v.co.x *= 1 + rng.uniform(-ragged, ragged) / max(radius, 1e-3)
                    v.co.y *= 1 + rng.uniform(-ragged, ragged) / max(radius, 1e-3)
        if tuple(at) != (0, 0, 0) or tuple(rot) != (0, 0, 0):
            p.transform(geo.placement_matrix(at, rot))
        return p

    def lathe(self, name, profile, sides=None, at=(0, 0, 0), rot=(0, 0, 0), color=None,
              caps=(True, True), offset=0.0):
        """Revolve [(radius, z), ...] bottom to top around local Z. Hats,
        barrels, pots, towers, mushrooms, bottles."""
        n = self._sides(sides, max(r for r, _ in profile))
        return self._part(name, geo.build_lathe(profile, n, offset, caps[0], caps[1]), color, at, rot)

    def tube(self, name, path, radii, sides=None, color=None, caps=(True, True), offset=0.0):
        """Ring swept along a polyline in asset space. Branches, limbs, tails,
        bent handles, roots. Use radius 0 at an end for a point."""
        r = radii if isinstance(radii, (int, float)) else max(radii)
        n = self._sides(sides, r)
        return self._part(name, geo.build_tube(path, radii, n, caps, offset), color, (0, 0, 0), (0, 0, 0))

    def blob(self, name, size, at=(0, 0, 0), rot=(0, 0, 0), color=None, subdiv=1, jitter=0.12, flatten_bottom=None):
        """Faceted ball (icosphere), origin at the center. Canopy clumps,
        bushes, heads, berries (subdiv 0)."""
        bm = geo.build_blob(size, subdiv, jitter, flatten_bottom, self.rng(name))
        return self._part(name, bm, color, at, rot)

    def rock(self, name, size, at=(0, 0, 0), rot=(0, 0, 0), color=None, cuts=5):
        """Faceted rock with a flat bottom, origin at the bottom center."""
        return self._part(name, geo.build_rock(size, cuts, self.rng(name)), color, at, rot)

    def prism(self, name, profile, depth, at=(0, 0, 0), rot=(0, 0, 0), color=None, chamfer=0.0):
        """Extrude a front-view profile [(x, z), ...] along Y (centered).
        chamfer=True uses the style chamfer on the profile edges."""
        c = self.chamfer if chamfer is True else float(chamfer or 0)
        return self._part(name, geo.build_prism(profile, depth, c), color, at, rot)

    def sheet(self, name, profile, at=(0, 0, 0), rot=(0, 0, 0), color=None, back_color=None):
        """Flat single sheet (two-sided at finalize). back_color gives
        origami/paper a different reverse side."""
        return self._part(name, geo.build_sheet(profile), color, at, rot, two_sided=True, back_color=back_color)

    def mesh(self, name, verts, faces, color=None, two_sided=False, face_colors=None):
        """Raw vertices + faces (indices) in asset space. face_colors: one
        palette name per face (generated terrain, painted-by-role meshes)."""
        p = self._part(name, geo.build_mesh(verts, faces), color, (0, 0, 0), (0, 0, 0), two_sided=two_sided)
        if face_colors is not None:
            self._paint_roles(p, face_colors, {c: c for c in set(face_colors)})
        return p

    def _paint_roles(self, part, roles, colors):
        if len(roles) != len(part.bm.faces):
            raise BuildError(f"'{part.name}': {len(roles)} colors for {len(part.bm.faces)} faces")
        lay = part._layer()
        idx = {r: self.style.color_index(c) + 1 for r, c in colors.items() if c}
        part.bm.faces.ensure_lookup_table()
        for f, r in zip(part.bm.faces, roles):
            if r in idx:
                f[lay] = idx[r]

    # ------------------------------------------------------- detail builders
    def hand(self, name, side="r", at=(0, 0, 0), rot=(0, 0, 0), size=0.15, color="skin", cuff_color=None,
             pose="open", thumb=True, chamfer=0.01):
        """Hand with a thumb, hanging from the wrist at `at` (origin = wrist),
        palm toward the body, thumb forward. pose 'open' (mitten paddle) or
        'fist' (holds a handle through it). cuff_color adds a glove or sleeve
        cuff ring at the wrist. side 'l' mirrors it. ~40-90 tris. Gloves:
        color='bark' or 'wood', cuff_color the same or darker."""
        bm, roles = geo.build_hand(size, pose, thumb, cuff_color is not None, chamfer)
        if side == "l":
            bmesh.ops.scale(bm, vec=(-1, 1, 1), verts=bm.verts)
            bmesh.ops.reverse_faces(bm, faces=bm.faces[:])
        p = self._part(name, bm, None, (0, 0, 0), (0, 0, 0))
        self._paint_roles(p, roles, {"hand": color, "cuff": cuff_color})
        if tuple(at) != (0, 0, 0) or tuple(rot) != (0, 0, 0):
            p.transform(geo.placement_matrix(at, rot))
        return p

    def boot(self, name, at=(0, 0, 0), rot=(0, 0, 0), length=0.26, width=0.13, height=0.17,
             color="bark_dark", sole_color="charcoal", shaft_color=None, cuff_color=None):
        """Boot or shoe: sole + sloped toe + shaft as separate shells, origin
        on the ground under the ankle, toe forward (-Y). height under 0.13
        makes a low shoe. ~70-90 tris."""
        bm, roles = geo.build_boot(length, width, height, cuff_color is not None)
        p = self._part(name, bm, None, (0, 0, 0), (0, 0, 0))
        self._paint_roles(p, roles, {"sole": sole_color, "upper": color, "shaft": shaft_color or color,
                                     "cuff": cuff_color})
        if tuple(at) != (0, 0, 0) or tuple(rot) != (0, 0, 0):
            p.transform(geo.placement_matrix(at, rot))
        return p

    def strap(self, name, path, width, thickness=0.012, out=(0, -1, 0), color=None, closed=False):
        """Flat band along a polyline: suspenders, belts, bag straps, rope
        bindings, bandanas, banner ropes. `out` is the outward normal of the
        surface it lies on (vector or fn(point) -> vector)."""
        return self._part(name, geo.build_strap(path, width, thickness, out, closed), color, (0, 0, 0), (0, 0, 0))

    def path_tile(self, name, kind="straight", width=None, cells=8, color="grass", path_color="path",
                  skirt=0.0, skirt_color="dirt", relief=(0.025, 0.035), path_relief=0.008, jitter=0.3,
                  wobble=0.04, rolls=24, size=None, at=(0, 0, 0), depth=0.06, bank=0.1, lip=0.02,
                  edge_relief=0.012, bank_color="dirt", shade=None, merge=0.9, relief_scale=2.2):
        """Seam-safe ground tile on the style grid, center pivot, grass at z=0.
        kind: grass, straight (-Y..+Y), corner (-Y..+X), t (-Y..+Y and +X),
        cross, end (from -Y to a dead end). Rotate the part in 90-degree steps
        for other directions. Every tile built with the same size, cells,
        width, depth, bank, lip and edge_relief meets every other in any
        rotation. The path is sunk `depth` below the grass behind a sloped
        dirt bank `bank` wide with a raised grass lip; depth=0, bank=0 gives
        the old flat painted path. skirt > 0 adds side walls and a bottom
        (diorama look at map edges). relief: (hollow, hummock) in m, as a
        smooth field of gentle hummocks `relief_scale` m long (0 = random
        height per vertex: a noisy light/dark checkerboard, avoid). The
        defaults are tuned on a 6 x 6 field so tile borders do not show:
        stronger relief or edge_relief makes the facets on each side of a
        border tilt apart and every border reads as a straight crease.
        shade: None (default: one base green, the light does the shading),
        or (hollow, top) grass colors painted into hollows and sunlit tops;
        those patches repeat on every copy of a tile and show the grid on a
        map, so keep them for one-off hero tiles. merge: share (0-1) of the
        inner grass vertices merged away
        so the grass reads as larger, irregular facets (calm ground; the
        detail goes into the dressing); border vertices are never touched,
        so seams are unaffected. 0 keeps the even grid. Dress it with
        `dress_tile`."""
        size = float(self.style["grid"]) if size is None else size
        width = size / 2 if width is None else width
        bm, roles = geo.build_path_tile(kind, size, cells, width, relief, path_relief, jitter, wobble,
                                        rolls, skirt, self.rng(name), depth=depth, bank=bank, lip=lip,
                                        edge_relief=edge_relief, relief_scale=relief_scale)
        p = self._part(name, bm, None, at, (0, 0, 0))
        self._paint_roles(p, roles, {"grass": color, "path": path_color, "skirt": skirt_color,
                                     "bank": bank_color})
        lay = p._layer()
        grass_idx = self.style.color_index(color) + 1
        if merge > 0:
            # merge an independent set of inner grass vertices (no two
            # neighbors) into their surroundings: larger, uneven facets
            rng = self.rng(name + "_merge")
            ax, ay = at[0], at[1]
            half = size / 2 - 1e-4
            cand = [v for v in p.bm.verts
                    if abs(v.co.x - ax) < half and abs(v.co.y - ay) < half and len(v.link_faces) >= 4
                    and all(f[lay] == grass_idx for f in v.link_faces)
                    and all(len(e.link_faces) == 2 for e in v.link_edges)]
            rng.shuffle(cand)
            chosen, blocked, extra = [], set(), {}
            for v in cand:
                if v in blocked or rng.random() > merge:
                    continue
                nbrs = [e.other_vert(v) for e in v.link_edges]
                # re-triangulating the hole can add up to 2 edges to each
                # neighbor: keep every vertex at 8 edges or fewer (no fans)
                if any(len(u.link_edges) + extra.get(u, 0) + 2 > 8 for u in nbrs):
                    continue
                for u in nbrs:
                    extra[u] = extra.get(u, 0) + 2
                chosen.append(v)
                blocked.add(v)
                blocked.update(nbrs)
            if chosen:
                bmesh.ops.dissolve_verts(p.bm, verts=chosen)
                ngons = [f for f in p.bm.faces if len(f.verts) > 3 and f[lay] == grass_idx]
                bmesh.ops.triangulate(p.bm, faces=ngons, quad_method="BEAUTY", ngon_method="BEAUTY")
            p.bm.normal_update()
        if shade:
            # texture from the relief: the lowest fifth of the grass faces
            # darker, the highest sunlit fifth lighter (ranked per tile, so
            # every tile gets both, however much grass it has)
            dark = self.style.color_index(shade[0]) + 1 if shade[0] else None
            light = self.style.color_index(shade[1]) + 1 if shade[1] else None
            grass = sorted((f for f in p.bm.faces if f[lay] == grass_idx),
                           key=lambda f: f.calc_center_median().z)
            k = max(1, round(0.2 * len(grass))) if grass else 0
            for f in grass[:k]:
                if dark:
                    f[lay] = dark
            for f in [f for f in grass[len(grass) - 2 * k:] if f.normal.z > 0.85][-k:]:
                if light:
                    f[lay] = light
        p.tile = {"kind": kind, "size": size, "width": width, "depth": depth if kind != "grass" else 0.0,
                  "bank": bank, "at": tuple(at), "cells": cells}
        return p

    def dress_tile(self, tile, stones=7, tufts=9, flowers=3, pebbles=4, margin=0.15, name=None,
                   stone_colors=("stone", "stone", "stone_light", "stone_dark"),
                   tuft_colors=("grass_dark", "grass_dark", "grass_light"),
                   flower_colors=("rose", "yellow", "paper_white"), stem_color="grass_dark",
                   pebble_colors=("stone", "stone", "stone_light"), tuft_blades=(4, 6)):
        """Small 3D dressing on a path_tile, as one part of separate shells,
        built with the same detail builders as a.stone / a.tuft / a.flower:
        stones with lit tops lining the path edge in clusters of 1-3, half
        sunk into the verge; curved two-tone grass tufts along the verge and
        in small clumps in the grass; flowers with petals, a center and
        leaves, one color per clump; pebbles on the path floor.
        Without a path the stones form one small rock group. Everything stays
        `margin` inside the tile border, so tiles still meet cleanly in any
        rotation, and is seeded by the part name, so variants differ.
        Counts are totals; 0 skips a kind."""
        meta = getattr(tile, "tile", None)
        if meta is None:
            raise BuildError("dress_tile needs a part made by path_tile")
        from mathutils.bvhtree import BVHTree
        tree = BVHTree.FromBMesh(tile.bm)
        cx, cy, cz = meta["at"]
        h, hw = meta["size"] / 2, meta["width"] / 2
        has_path = meta["kind"] != "grass"
        field = geo._path_field(meta["kind"], h)
        floor_edge = hw - meta["bank"]
        rng = self.rng(name or f"{tile.name}_dress")
        bm = geo.new_bm()
        placed = []
        seeds = {}   # cluster centers per kind: clumps spread over the tile instead of piling up

        def ground_z(x, y):
            hit = tree.ray_cast(Vector((cx + x, cy + y, cz + 5.0)), Vector((0, 0, -1)))
            return hit[0].z if hit[0] is not None else cz

        def free(x, y, r):
            return all((x - px) ** 2 + (y - py) ** 2 > (r + pr) ** 2 for px, py, pr in placed)

        def sample(where, r, near=None, spread=0.2, tries=120, kind="x"):
            lim = h - margin - r
            for k in range(tries):
                if near:
                    x, y = near[0] + rng.uniform(-spread, spread), near[1] + rng.uniform(-spread, spread)
                    if abs(x) > lim or abs(y) > lim:
                        continue
                else:
                    x, y = rng.uniform(-lim, lim), rng.uniform(-lim, lim)
                    gap = 0.5 if k < tries // 2 else 0.25
                    if any((x - sx_) ** 2 + (y - sy_) ** 2 < gap * gap for sx_, sy_ in seeds.get(kind, ())):
                        continue
                if where(field(x, y)) and free(x, y, r):
                    if not near:
                        seeds.setdefault(kind, []).append((x, y))
                    return x, y
            return None

        def put(built, x, y, z, colors, tilt=0.0):
            src = self._decor_bm(built, colors)
            m = geo.placement_matrix((cx + x, cy + y, z), (rng.uniform(-tilt, tilt), rng.uniform(-tilt, tilt),
                                                           rng.uniform(0, 360)))
            decor.merge_painted(bm, src, m)

        def toned(color):
            return {"top": self.lighter(color), "side": color, "under": self.darker(color)}

        def clusters(total, size_):
            out, left = [], total
            while left > 0:
                k = min(left, rng.choice(size_))
                out.append(k)
                left -= k
            return out

        verge = (lambda d: hw + 0.03 <= d <= hw + 0.16) if has_path else (lambda d: True)
        verge_wide = (lambda d: hw + 0.05 <= d <= hw + 0.4) if has_path else (lambda d: True)
        grass = (lambda d: d >= hw + 0.3) if has_path else (lambda d: True)
        on_path = (lambda d: d <= floor_edge - 0.08) if has_path else (lambda d: False)

        # stones: lining the path edge (or one rock group on plain grass)
        for k in clusters(stones, (1, 2, 2, 3)):
            seed = sample(verge, 0.12, kind="stone")
            if seed is None:
                continue
            for s_i in range(k):
                pos = seed if s_i == 0 else sample(verge, 0.07, near=seed, spread=0.22)
                if pos is None:
                    continue
                s = rng.uniform(0.09, 0.17) * (1.0 if s_i == 0 else 0.8)
                dims = (s * rng.uniform(1.0, 1.4), s, s * rng.uniform(0.55, 0.8))
                placed.append((pos[0], pos[1], dims[0] * 0.55))
                st = decor.stone(dims, random.Random(rng.random()), 5)
                zs = [v.co.z for v in st[0].verts]
                # lowest point 22% of the real height down, so the up-to-12 deg tilt keeps it 10-40% sunk
                put(st, pos[0], pos[1], ground_z(*pos) - min(zs) - 0.22 * (max(zs) - min(zs)),
                    toned(rng.choice(stone_colors)), tilt=12)
        # grass tufts: most along the verge, some in small clumps in the grass
        for ci, k in enumerate(clusters(tufts, (2, 3, 3))):
            seed = sample(verge_wide if ci % 3 != 2 else grass, 0.08, kind="tuft")
            if seed is None:
                continue
            for t_i in range(k):
                pos = seed if t_i == 0 else sample(lambda d: d >= hw + 0.04 if has_path else True, 0.06,
                                                   near=seed, spread=0.18)
                if pos is None:
                    continue
                placed.append((pos[0], pos[1], 0.06))
                col = rng.choice(tuft_colors)
                tuft = decor.blades(rng.uniform(0.14, 0.26), rng.randint(*tuft_blades), 0.08, 0.042, 0.42,
                                    random.Random(rng.random()))
                put(tuft, pos[0], pos[1], ground_z(*pos), {"base": col, "tip": self.lighter(col)})
        # flowers: one color per clump, away from the path
        for k in clusters(flowers, (2, 3)):
            seed = sample(grass, 0.06, kind="flower") or sample(verge_wide, 0.06, kind="flower")
            if seed is None:
                continue
            col = rng.choice(flower_colors)
            for f_i in range(k):
                pos = seed if f_i == 0 else sample(grass, 0.05, near=seed, spread=0.15)
                if pos is None:
                    continue
                placed.append((pos[0], pos[1], 0.05))
                fl = decor.flower(rng.uniform(0.15, 0.22), rng.uniform(0.1, 0.13), 5, rng.choice((1, 2)),
                                  random.Random(rng.random()))
                put(fl, pos[0], pos[1], ground_z(*pos), {"stem": stem_color, "leaf": self.lighter(stem_color),
                                                         "petal": col,
                                                         "center": "orange" if col == "yellow" else "yellow"})
        # pebbles on the path floor
        for _ in range(pebbles if has_path else 0):
            pos = sample(on_path, 0.05)
            if pos is None:
                continue
            s = rng.uniform(0.06, 0.1)      # big enough to read as stones at the game camera
            dims = (s * 1.3, s, s * 0.55)
            placed.append((pos[0], pos[1], s))
            # pebbles are small faceted blobs: cut rocks this small collapse into slivers
            pb = decor.pebble(dims, random.Random(rng.random()))
            zs = [v.co.z for v in pb[0].verts]
            put(pb, pos[0], pos[1], ground_z(*pos) - min(zs) - 0.22 * (max(zs) - min(zs)),
                toned(rng.choice(pebble_colors)), tilt=8)
        if not bm.faces:
            bm.free()
            raise BuildError(f"dress_tile '{tile.name}': nothing fitted; lower margin or counts")
        p = self._part(name or f"{tile.name}_dress", bm, None, (0, 0, 0), (0, 0, 0))
        p.bone = tile.bone
        return p

    # ------------------------------------------------ small supporting details
    # Each is a small model with its own shape and two tones, as game packs
    # show them; never a single-color lump and never a painted patch.
    LIGHTER = {"grass_dark": "grass", "grass": "grass_light", "leaf_dark": "leaf", "leaf": "leaf_light",
               "stone_dark": "stone", "stone": "stone_light", "stone_light": "stone_pale",
               "bark_dark": "bark", "bark": "wood", "wood": "wood_light", "slate_dark": "slate",
               "slate": "slate_light", "red_dark": "red", "dirt": "path", "path": "sand",
               "cloth_navy": "cloth_blue", "water_dark": "water", "iron_dark": "iron", "iron": "steel"}
    DARKER = {v: k for k, v in LIGHTER.items()}

    def lighter(self, color):
        """One value step lighter in the palette (same hue family), or the
        color itself when the palette has no lighter step."""
        return self.LIGHTER.get(color, color)

    def darker(self, color):
        return self.DARKER.get(color, color)

    def _decor(self, name, built, colors, at, rot):
        bm, roles = built
        p = self._part(name, bm, None, at, rot)
        self._paint_roles(p, roles, colors)
        return p

    def _decor_bm(self, built, colors):
        """(bm, roles) -> bm with its color layer written (for merging)."""
        bm, roles = built
        idx = {r: self.style.color_index(c) + 1 for r, c in colors.items() if c}
        decor.set_colors(bm, roles, idx)
        return bm

    def tuft(self, name, at=(0, 0, 0), height=0.22, blades=6, spread=0.08, width=0.045, lean=0.4,
             color="grass_dark", tip_color="auto", rot=(0, 0, 0)):
        """Grass tuft: curved, tapering, twisted blades (closed, no two-sided
        sheets), lighter toward the tips (tip_color 'auto' = one step lighter
        than color; None = one color). Origin at the base. ~10 tris a blade.
        Tree bases, rock feet, fence posts, path edges, tiles."""
        tip = self.lighter(color) if tip_color == "auto" else (tip_color or color)
        built = decor.blades(height, blades, spread, width, lean, self.rng(name))
        return self._decor(name, built, {"base": color, "tip": tip}, at, rot)

    def flower(self, name, at=(0, 0, 0), height=0.2, color="rose", center_color="yellow",
               stem_color="grass_dark", leaf_color="grass", head=0.12, petals=5, leaves=2):
        """Small flower: curved stem, leaf blades at the foot, a cupped star
        head of `petals` petals with a raised center, slightly tilted. Origin
        at the base. ~60-70 tris. Plant them in clumps of one color."""
        built = decor.flower(height, head, petals, leaves, self.rng(name))
        return self._decor(name, built, {"stem": stem_color, "leaf": leaf_color, "petal": color,
                                         "center": center_color}, at, (0, 0, 0))

    def stone(self, name, size, at=(0, 0, 0), rot=(0, 0, 0), color="stone", top_color="auto", cuts=6,
              moss=None, sink=0.3):
        """Small faceted stone with a lit top (top_color 'auto' = one step
        lighter) and, with moss='leaf' (or any color), a raised moss cushion
        on top, never painted moss. Origin at the bottom center; sunk `sink`
        x its height into the ground. Path edges, tree feet, tiles."""
        top = self.lighter(color) if top_color == "auto" else (top_color or color)
        built = decor.stone(size, self.rng(name), cuts)
        zs = [v.co.z for v in built[0].verts]
        at = Vector(at) - Vector((0, 0, min(zs) + sink * (max(zs) - min(zs))))   # of the cut stone's real height
        p = self._decor(name, built, {"top": top, "side": color, "under": self.darker(color)}, tuple(at), rot)
        if moss:
            lo, hi = p.bounds()
            c = (lo + hi) / 2
            self.moss(name + "_moss", (c.x, c.y, hi.z), (size[0] * 0.7, size[1] * 0.6, size[2] * 0.14),
                      on=p, normal=(0, 0, 1), color=moss)
        return p

    def mushroom(self, name, at=(0, 0, 0), size=0.12, cap="red", spots="paper_white", stem="cream",
                 gills="cream", n_spots=3, lean=None):
        """Toadstool: bulged stem, domed cap with a turned rim, gills under
        it, raised spots (n_spots, 0 for a plain brown cap). size = cap
        diameter. Origin at the stem foot. ~100-140 tris. Groups of 2-3 of
        different sizes and leans read best."""
        rng = self.rng(name)
        lean = rng.uniform(-12, 12) if lean is None else lean
        built = decor.mushroom(size, n_spots, lean, rng)
        return self._decor(name, built, {"stem": stem, "cap": cap, "gills": gills, "spot": spots}, at,
                           (0, 0, 0))

    def acorn(self, name, at=(0, 0, 0), size=0.12, color="ochre", cap="bark", rot=(0, 0, 0), n=1):
        """Acorn (n=1) or a cluster of 2-3 on one twig: egg-shaped nut with a
        dark tip under a wider domed, bumpy cup with an overhanging lip.
        Origin at the stem / twig top, hanging down -Z (tuck the twig into a
        clump). On the ground: n=1, rot=(80-100, 0, any), z = 0.3 * size."""
        return self._decor(name, decor.acorn(size, self.rng(name), n),
                           {"nut": color, "tip": cap, "cap": cap, "stem": self.darker(cap)}, at, rot)

    def beard(self, name, at=(0, 0, 0), width=None, length=0.37, color="copper", dark="bark_dark",
              light="orange", moustache=True, rot=(0, 0, 0)):
        """Bushy beard and moustache as one volumetric part (jaw mask, dark
        core, 7 hanging locks in two tones, moustache tubes). at = under the
        nose on the face front: (0, -head_depth / 2, nose_z - 0.05). width
        defaults to the style's head width. Bind it with .to("head")."""
        w = width if width is not None else self.style["humanoid"]["head_width"]
        return self._decor(name, decor.beard(w, length, moustache, self.rng(name)),
                           {"mask": color, "core": dark, "back": dark, "front": color, "moustache": light}, at, rot)

    def fruit(self, name, at=(0, 0, 0), size=0.2, color="red", stem="bark", leaf="leaf", rot=(0, 0, 0)):
        """Round fruit (apple, orange, plum): faceted body with a top dimple,
        stem and a leaf (leaf=None for none). Origin at the stem top, hanging
        down -Z (tuck the stem into a clump); on the ground rotate it."""
        return self._decor(name, decor.fruit(size, bool(leaf), self.rng(name)),
                           {"fruit": color, "stem": stem, "leaf": leaf}, at, rot)

    def moss(self, name, at, size, on=None, normal=(0, 0, 1), color="leaf_dark", top_color="auto", sink=0.35):
        """Raised moss (or snow) patch: a few low overlapping domes over an
        oval of `size` (x, y, height). With on=<part> it snaps to that part's surface nearest to
        `at` and follows its facing; otherwise it sits at `at` facing
        `normal`. Use this instead of painting moss on faces: painted green
        or dark patches read as holes or leaks at game size."""
        from mathutils.bvhtree import BVHTree
        at, nrm = Vector(at), Vector(normal).normalized()
        if on is not None:
            on.bm.normal_update()
            loc, n2, _, _ = BVHTree.FromBMesh(on.bm).find_nearest(at)
            if loc is not None:
                at, nrm = loc, n2
        top = self.lighter(color) if top_color == "auto" else (top_color or color)
        bm, roles = decor.cushion(size, self.rng(name))
        m = Matrix.Translation(at - nrm * sink * size[2]) @ decor._orient(nrm)
        bmesh.ops.transform(bm, matrix=m, verts=bm.verts)
        p = self._part(name, bm, None, (0, 0, 0), (0, 0, 0))
        self._paint_roles(p, roles, {"top": top, "side": color, "under": color})
        if on is not None:
            self._follow(p, on)
        return p

    def ridge(self, name, on, path, width, height=0.015, across=2, samples=None, sink=0.004, taper=0.2,
              color=None):
        """Raised strip that FOLLOWS the surface of `on` (a part): hat ribs
        and crests, bands, seams, trims, piping, welts. `path` is a polyline
        near the surface (it is snapped onto it); the strip is `width` wide
        and stands `height` above the surface everywhere, its base sunk
        `sink` into it, so it never floats or hides behind a curve, unlike a
        flat fin placed at an estimated height. taper: share of the length
        at each end over which the height eases to 35% (0 = square ends).
        across: samples across the width (3 for wide strips on round
        surfaces). For a patch or pocket use a 2-point path, taper=0,
        across=3."""
        from mathutils.bvhtree import BVHTree
        on.bm.normal_update()
        tree = BVHTree.FromBMesh(on.bm)
        pts = [Vector(p) for p in path]
        total = sum((b - a).length for a, b in zip(pts, pts[1:]))
        n = samples or max(3, min(16, round(total / max(1.5 * width, 0.03)) + 1))
        res = decor.resample(pts, n)
        rows, heights, acc = [], [], 0.0
        for i, p in enumerate(res):
            if i:
                acc += (res[i] - res[i - 1]).length
            t = (res[min(i + 1, n - 1)] - res[max(i - 1, 0)]).normalized()
            loc, nrm, _, _ = tree.find_nearest(p)
            if loc is None:
                raise BuildError(f"ridge '{name}': no surface of '{on.name}' near {tuple(round(c, 3) for c in p)}")
            side = t.cross(nrm)
            side = side.normalized() if side.length > 1e-6 else Vector((1, 0, 0))
            pts_across, normals = [], []
            for j in range(max(2, int(across))):
                o = (j / (max(2, int(across)) - 1) - 0.5) * width
                l2, n2, _, _ = tree.find_nearest(loc + side * o)
                pts_across.append(l2)
                normals.append(n2)
            navg = sum(normals, Vector()).normalized()
            rows.append((pts_across, navg))
            end = min(acc, total - acc)
            k = 1.0 if taper <= 0 else min(1.0, end / max(taper * total, 1e-6))
            k = k * k * (3 - 2 * k)
            heights.append(height * (0.35 + 0.65 * k))
        bm, roles = decor.ridge(rows, heights, sink)
        p = self._part(name, bm, color, (0, 0, 0), (0, 0, 0))
        if color is None:           # same color as the surface it sits on
            lay = on._layer()
            counts = {}
            for f in on.bm.faces:
                counts[f[lay]] = counts.get(f[lay], 0) + 1
            idx = max(counts, key=counts.get)
            pl = p._layer()
            for f in p.bm.faces:
                f[pl] = idx
        self._follow(p, on)
        return p

    @staticmethod
    def _follow(p, on):
        """Bind p to the same bone (or bone chain) as `on`."""
        if on.chain:
            p.to_chain(on.chain)
        elif on.bone:
            p.to(on.bone)

    def trunk(self, name, height, radius, top_radius=None, roots=5, flare=1.3, flare_height=None,
              root_depth=0.16, bend=(0.0, 0.0), rings=None, sides=None, jitter=0.07, twist=0.5, cap=False,
              color="bark", root_color="bark_dark", at=(0, 0, 0)):
        """Tree trunk whose roots grow out of it, as ONE shell: buttress
        ridges (one per root, uneven) swell out toward the ground and dive
        below z=0, fading into a round, slightly twisted, faceted trunk
        higher up. No stick roots leaning on the trunk. flare: how far the
        roots reach at the ground, in trunk radii (1.0 = twice the trunk
        radius). flare_height: how high the ridges climb (default 2.8 x
        radius). bend: (dx, dy) offset of the top. Each root is a rounded lobe
        (shoulder, crest, shoulder) that eases into the trunk, one bark color
        above ground (root_color only below the soil line). .top is the top
        center (attach limbs just below it, ends buried inside)."""
        top_radius = radius * 0.55 if top_radius is None else top_radius
        flare_height = 2.8 * radius if flare_height is None else flare_height
        rings = rings or max(2, round((height - flare_height) / 0.45))
        n_sides = self._sides(sides, radius)
        bm, roles = geo.build_trunk(height, radius, top_radius, roots, flare, flare_height, root_depth, bend,
                                    rings, n_sides, jitter, twist, cap, self.rng(name))
        p = self._part(name, bm, None, at, (0, 0, 0))
        self._paint_roles(p, roles, {"bark": color, "root_shadow": root_color or color})
        p.top = Vector(at) + Vector((bend[0], bend[1], height))
        return p

    def branch(self, name, start, direction, length, radius, tip_radius=None, segments=4, bend=0.2, kink=0.12,
               forks=0, fork_at=(0.45, 0.8), fork_len=(0.35, 0.6), fork_angle=(25, 45), sides="tiny",
               color="bark", under_color="bark_dark"):
        """Crooked, tapered branch: a tube along an upward-arcing path with
        small elbows, plus `forks` smaller branches leaving it, as one part
        of separate shells (one bone). Undersides get under_color (shadow
        that separates the limbs). .tips lists every branch end, main tip
        first: put crown clumps there. Start the branch inside the trunk."""
        rng = self.rng(name)
        tip_radius = radius * 0.4 if tip_radius is None else tip_radius
        pts = geo.branch_path(start, direction, length, segments, bend, kink, rng)
        radii = [radius + (tip_radius - radius) * k / segments for k in range(segments + 1)]
        n = self._sides(sides, radius)
        bm = geo.build_tube(pts, radii, n, (False, True), 0.0)
        tips = [pts[-1]]
        d = Vector(direction).normalized()
        side = d.cross(Vector((0, 0, 1)))
        if side.length < 1e-3:
            side = Vector((1, 0, 0))
        side.normalize()
        lift = side.cross(d).normalized()
        for i in range(int(forks)):
            t = rng.uniform(*fork_at)
            seg = t * segments
            k = min(int(seg), segments - 1)
            frac = seg - k
            p0 = pts[k].lerp(pts[k + 1], frac)
            r0 = radii[k] + (radii[k + 1] - radii[k]) * frac
            phi = 2 * math.pi * i / max(forks, 1) + rng.uniform(-0.6, 0.6)
            a = math.radians(rng.uniform(*fork_angle))
            fd = d * math.cos(a) + (side * math.cos(phi) + lift * math.sin(phi)) * math.sin(a)
            fd.z += 0.25
            fd.normalize()
            fl = length * rng.uniform(*fork_len)
            fpts = geo.branch_path(p0 - fd * r0 * 0.5, fd, fl, max(2, segments - 1), bend, kink, rng)
            fr = [r0 * 0.7 + (tip_radius * 0.8 - r0 * 0.7) * j / (len(fpts) - 1) for j in range(len(fpts))]
            fbm = geo.build_tube(fpts, fr, max(4, n - 1), (False, True), 0.0)
            geo.copy_colored(bm, fbm, 0)
            tips.append(fpts[-1])
        p = self._part(name, bm, color, (0, 0, 0), (0, 0, 0))
        if under_color:
            p.paint_where(lambda c, nn: nn.z < -0.35, under_color)
        p.tips = tips
        p.path = pts
        p.root_point = pts[0].copy()
        return p

    def canopy(self, name, center, size, clumps=16, tips=(), bones=None, subdiv=1,
               colors=("leaf_dark", "leaf", "leaf_light"), big=(0.32, 0.54), small=(0.15, 0.27),
               small_share=0.4, jitter=0.15, flatten=None, core=True, low=-0.55, under=None):
        """Dense crown of overlapping faceted clumps on an ellipsoid of `size`
        (x, y, z) around `center`: clumps on the branch `tips` first, the rest
        spread evenly over the crown (golden spiral), big ones on top, small
        ones breaking the outline at the sides, a dark core clump inside so
        no gaps show through. Shaded by height and facing: dark (undersides,
        inside, low), mid, light (sunlit tops), so every clump reads as a
        separate mass with depth. low: how far down the sides clumps go (-1
        = bottom, 0 = equator). under: clumps hanging under the crown
        (default clumps // 4, at least 4) so the underside is rounded and
        lumpy from the side, never a flat cut; 0 for none. flatten: cut
        clump bottoms flat (None: never; only for bushes sitting on the
        ground). bones: {bone: anchor point}; each clump goes to the nearest
        anchor (wind rustle). Returns the clump parts (<name>_NN,
        <name>_core); each has .center."""
        rng = self.rng(name)
        c = Vector(center)
        sx, sy, sz = size
        m = (sx + sy + sz) / 3
        pts = [Vector(t) for t in tips]
        n = max(0, int(clumps) - len(pts))
        golden = math.pi * (3 - math.sqrt(5))
        a0 = rng.uniform(0, 2 * math.pi)
        for k in range(n):
            zz = 0.92 - (0.92 - low) * (k + 0.5) / max(n, 1)
            rr = math.sqrt(max(0.0, 1 - zz * zz))
            ang = a0 + k * golden + rng.uniform(-0.25, 0.25)
            s = rng.uniform(0.55, 0.8)
            pts.append(c + Vector((sx / 2 * s * rr * math.cos(ang), sy / 2 * s * rr * math.sin(ang),
                                   sz / 2 * s * zz)))
        # underside: hanging clumps between the limbs, at uneven depths
        n_main = len(pts)
        nu = max(4, int(clumps) // 4) if under is None else int(under)
        for k in range(nu):
            ang = a0 + 2 * math.pi * (k + 0.5) / max(nu, 1) + rng.uniform(-0.35, 0.35)
            zz = rng.uniform(-0.85, -0.5)
            s = rng.uniform(0.35, 0.72)
            rr = math.sqrt(max(0.0, 1 - zz * zz))
            pts.append(c + Vector((sx / 2 * s * rr * math.cos(ang), sy / 2 * s * rr * math.sin(ang),
                                   sz / 2 * s * zz)))
        parts = []
        for i, p in enumerate(pts):
            zn = (p.z - c.z) / (sz / 2)
            if i >= n_main:   # hanging underside clump: mid size, rounded
                d = m * rng.uniform(0.2, 0.32)
                part = self.blob(f"{name}_{i:02d}", (d * rng.uniform(0.95, 1.2), d * rng.uniform(0.95, 1.2),
                                                     d * rng.uniform(0.75, 0.95)), at=p,
                                 rot=(0, 0, rng.uniform(0, 360)), subdiv=max(0, subdiv - 1), jitter=jitter)
                part.center = p
                parts.append(part)
                continue
            is_small = i >= len(tips) and zn < 0.6 and rng.random() < small_share
            d = m * rng.uniform(*(small if is_small else big))
            dims = (d * rng.uniform(0.9, 1.15), d * rng.uniform(0.9, 1.15), d * rng.uniform(0.72, 0.92))
            part = self.blob(f"{name}_{i:02d}", dims, at=p, rot=(0, 0, rng.uniform(0, 360)),
                             subdiv=max(0, subdiv - 1) if is_small else subdiv, jitter=jitter,
                             flatten_bottom=flatten if zn < 0.15 else None)
            part.center = p
            parts.append(part)
        if core:
            part = self.blob(f"{name}_core", (sx * 0.62, sy * 0.62, sz * 0.55), at=c - Vector((0, 0, sz * 0.05)),
                             subdiv=max(0, subdiv - 1), jitter=jitter * 0.7, flatten_bottom=flatten)
            part.center = c
            parts.append(part)
        zmin = min(pp.bounds()[0].z for pp in parts)
        zmax = max(pp.bounds()[1].z for pp in parts)
        span = max(zmax - zmin, 1e-6)
        dark, mid, light = colors

        def lit(co, nn):
            return 0.55 * (co.z - zmin) / span + 0.45 * (nn.z * 0.5 + 0.5)
        for pp in parts:
            if core and pp is parts[-1]:
                pp.paint(dark)
                continue
            pp.paint(mid)
            if light:
                pp.paint_where(lambda co, nn: lit(co, nn) > 0.7 and nn.z > 0.3, light)
            if dark:
                pp.paint_where(lambda co, nn: nn.z < -0.3 or lit(co, nn) < 0.36, dark)
        if bones:
            anchors = {b: Vector(v) for b, v in bones.items()}
            for pp in parts:
                pp.to(min(anchors, key=lambda b: (anchors[b] - pp.center).length))
        for part in parts:
            part.soft = True     # foliage: clumps may brush through each other in the wind
        return parts

    def ground(self, name, size, cells, color=None, jitter=0.3, height=0.0, height_fn=None,
               at=(0, 0, 0), diagonal="random"):
        """Irregular triangulated ground patch, seam-safe borders (tiles)."""
        bm = geo.build_ground(size, cells, jitter, height, height_fn, self.rng(name), diagonal)
        return self._part(name, bm, color, at, (0, 0, 0))

    def hex_ground(self, name, radius, rings, color=None, jitter=0.3, height=0.0, height_fn=None,
                   at=(0, 0, 0), pointy=False):
        bm = geo.build_hex_ground(radius, rings, jitter, height, height_fn, self.rng(name), pointy)
        return self._part(name, bm, color, at, (0, 0, 0))

    def _sides(self, sides, radius):
        if isinstance(sides, int):
            return sides
        if isinstance(sides, str):
            return self.seg(sides)
        # by size: small things fewer sides, one count per class
        if radius < 0.06:
            return self.seg("tiny")
        if radius < 0.2:
            return self.seg("small")
        if radius < 0.6:
            return self.seg("medium")
        if radius < 1.5:
            return self.seg("large")
        return self.seg("hero")

    # -------------------------------------------------------------- rigging
    def bone(self, name, head, tail, parent=None, roll=0.0, deform=True):
        """Add a bone (armature space = asset space). Unconnected, so every
        bone can rotate, move and scale freely."""
        if any(b["name"] == name for b in self.bones):
            raise BuildError(f"Duplicate bone '{name}'.")
        if parent and not any(b["name"] == parent for b in self.bones):
            raise BuildError(f"Bone '{name}': parent '{parent}' must be added first.")
        self.bones.append(dict(name=name, head=Vector(head), tail=Vector(tail), parent=parent,
                               roll=roll, deform=deform))
        return name

    def chain(self, prefix, points, parent=None):
        """Bones along a polyline: prefix_1 .. prefix_n. Tails, necks, trunks."""
        names = []
        for i in range(len(points) - 1):
            nm = f"{prefix}_{i + 1}"
            self.bone(nm, points[i], points[i + 1], parent=parent if i == 0 else names[-1])
            names.append(nm)
        return names

    def socket(self, name, at, bone=None, rot=(0, 0, 0)):
        """Attach point (empty) for hats, tools, effects. +Z of the socket is
        the 'up' / 'out' direction of whatever attaches."""
        self.sockets.append(dict(name=name, at=Vector(at), bone=bone, rot=rot))

    def equip(self, asset_name, socket):
        """Show another (already built) asset attached at a socket, as a
        linked duplicate inside this asset's collection."""
        self.equips.append(dict(asset=asset_name, socket=socket))

    # ------------------------------------------------------------ collision
    def collision_box(self, size, at=(0, 0, 0), rot=(0, 0, 0)):
        self.collisions.append(("box", geo.build_box(size, 0, "bottom"), at, rot))

    def collision_cylinder(self, radius, height, at=(0, 0, 0), sides=8):
        self.collisions.append(("cylinder", geo.build_cylinder(sides, radius, height), at, (0, 0, 0)))

    def collision_hull(self, parts=None):
        """Convex hull around the given parts (default: all)."""
        bm = geo.new_bm()
        for p in (parts or self.parts):
            for v in p.bm.verts:
                bm.verts.new(v.co)
        bmesh.ops.convex_hull(bm, input=bm.verts[:])
        bmesh.ops.dissolve_limit(bm, angle_limit=math.radians(5), verts=bm.verts[:], edges=bm.edges[:])
        self.collisions.append(("hull", bm, (0, 0, 0), (0, 0, 0)))

    def capsule_hint(self, radius, height):
        """Characters and creatures collide as a capsule made in the engine;
        record its size on the root instead of shipping a mesh."""
        self.capsule = dict(radius=radius, height=height)

    # ----------------------------------------------------------- animation
    def cycle(self, clip, frames, pose, keys=None, step=None, primary=False, interp="BEZIER", ground=None):
        """Looping clip from pose(t) -> pose dict, t in [0, 1). Use only
        integer-frequency waves so the loop is seamless. step=2 gives a
        stop-motion feel (constant interpolation on twos). interp='LINEAR'
        for constant-speed spins (windmill, wheel, pickup turn).
        ground='hips' (or the bone that carries every leg: 'pelvis', 'body')
        keeps the feet on the floor: at every key the build measures the
        lowest foot and moves that bone up or down so the planted foot
        touches z = 0 (no sinking, no floating; the body comes out low at
        contact by itself). Use it on walks, trots and idles; not on runs
        and jumps, which leave the ground."""
        if not clip.endswith("_loop"):
            clip = clip + "_loop"
        poses = anim.sample_cycle(pose, frames, keys, step)
        self.clips.append(dict(clip=clip, frames=frames, poses=poses, cyclic=True,
                               interp="CONSTANT" if step else interp, ground=ground))
        if primary or self.primary_clip is None:
            self.primary_clip = clip
        return clip

    def clip(self, clip, poses, interp="BEZIER", primary=False, ground=None):
        """One-shot clip from key poses {frame: pose dict} (pose to pose).
        ground: as in cycle (keeps the feet on the floor at every key)."""
        frames = max(poses)
        self.clips.append(dict(clip=clip, frames=frames, poses=dict(poses), cyclic=False, interp=interp,
                               ground=ground))
        if primary:
            self.primary_clip = clip
        return clip

    def note(self, text):
        self.notes.append(text)

    def dim(self, label, value, lo=None, hi=None, at="top"):
        """Declare a dimension that matters to the player and the range it
        must fall in (meters): seat height, door opening, riser, rail height,
        rung pitch. value: a number, a Part (measured at finalize: at='top',
        'bottom', 'height', 'width', 'depth' or 'length'), or a function
        returning a number (measured at finalize, after every edit). Out of
        range is an error; every dim is reported in stats.dims."""
        self.dims.append((label, value, lo, hi, at))
        return label

    # ============================================================ finalize
    def finalize(self):
        if not self.parts:
            raise BuildError("No parts were built.")
        if self.clips and not self.bones:
            raise BuildError("Clips need a rig: add bones (at least one 'root') and bind parts.")
        self._precheck()
        try:
            self.joint_warnings, self.joint_gaps = joinery.check(
                self.parts, ground=0.0 if self.pivot in ("base", "tile", "cell") else None)
        except Exception as e:   # the joint check must never stop a build
            self.joint_warnings, self.joint_gaps = [], None
            self.notes.append(f"joint check skipped: {type(e).__name__}: {e}")
        out, ranges = self._combine_parts()  # pure bmesh work: nothing in the scene yet
        try:
            self.relations = relations.static(self)
        except Exception as e:   # the relation checks must never stop a build
            self.relations = None
            self.notes.append(f"relation check skipped: {type(e).__name__}: {e}")
        try:
            self._prepare_collection()
            self._build_mesh(out, ranges)
            if self.bones:
                self._build_rig()
            else:
                self.root = self.mesh_obj
            self._build_sockets()
            self._build_collisions()
            self._build_equips()
            if self.clips:
                self._build_clips()
            self._write_metadata()
            self._place()
        except Exception:
            self.cleanup()
            raise
        if self.equips and self.relations is not None:
            try:
                self.fit = relations.fit(self)
            except Exception as e:   # never stop a build
                self.fit = None
                self.notes.append(f"fit check skipped: {type(e).__name__}: {e}")
        if self.clips and self.relations is not None:
            try:
                self.motion = relations.motion(self)
            except Exception as e:   # never stop a build
                import traceback
                self.motion = None
                self.notes.append(f"motion check skipped: {type(e).__name__}: {e} "
                                  f"{traceback.format_exc(limit=3).splitlines()[-2].strip()}")
        return self

    def cleanup(self):
        for idb in reversed(self.created):
            try:
                if isinstance(idb, bpy.types.Object):
                    bpy.data.objects.remove(idb, do_unlink=True)
                elif isinstance(idb, bpy.types.Mesh):
                    bpy.data.meshes.remove(idb)
                elif isinstance(idb, bpy.types.Armature):
                    bpy.data.armatures.remove(idb)
                elif isinstance(idb, bpy.types.Action):
                    bpy.data.actions.remove(idb)
                elif isinstance(idb, bpy.types.Collection):
                    bpy.data.collections.remove(idb)
            except ReferenceError:
                pass
        self.created.clear()

    # ---------------------------------------------------------- collection
    def _get_coll(self, name, parent):
        c = bpy.data.collections.get(name)
        if c is None:
            c = bpy.data.collections.new(name)
        if c.name not in parent.children:
            parent.children.link(c)
        return c

    def _prepare_collection(self):
        scene = bpy.context.scene
        top = self._get_coll(TOP, scene.collection)
        cat = self._get_coll(f"{TOP}_{self.category}", top)
        if "lowpoly_row" not in cat:
            # rows are handed out in order of first use: the first asset of a
            # session sits near the origin, not tens of meters away
            rows = [c.get("lowpoly_row") for c in top.children if c.get("lowpoly_row") is not None]
            cat["lowpoly_row"] = (max(rows) + 1) if rows else 0
        self._row = int(cat["lowpoly_row"])
        self._prev_slot = None
        old = bpy.data.collections.get(self.name)
        if old is not None:
            if not old.get("lowpoly_asset"):
                raise BuildError(f"A collection named '{self.name}' exists and was not made by this kit. "
                                 f"Pick another asset name.")
            old_mesh = bpy.data.objects.get(self.name)
            fp = old.get("lowpoly_fingerprint")
            if old_mesh is not None and old_mesh.type == "MESH" and fp and self.replace != "force":
                if mesh_fingerprint(old_mesh.data) != fp:
                    raise BuildError(f"'{self.name}' was edited by hand after it was generated. "
                                     f"Ask the user before replacing it (rebuild with replace='force'), "
                                     f"or build under a new variant name.")
            self._prev_slot = tuple(old.instance_offset)
            self._remove_asset(old)
        coll = bpy.data.collections.new(self.name)
        cat.children.link(coll)
        self.created.append(coll)
        coll["lowpoly_asset"] = self.name
        self.collection = coll
        # the rig needs Edit Mode, which needs the collection enabled in the view layer
        for c in (top, cat, coll):
            lc = _find_layer_collection(bpy.context.view_layer.layer_collection, c.name)
            if lc is not None:
                lc.exclude = False
                lc.hide_viewport = False
            c.hide_viewport = False

    @staticmethod
    def _remove_asset(coll):
        name = coll["lowpoly_asset"]
        for ob in list(coll.all_objects):
            data = ob.data
            bpy.data.objects.remove(ob, do_unlink=True)
            if data is not None and data.users == 0:
                if isinstance(data, bpy.types.Mesh):
                    bpy.data.meshes.remove(data)
                elif isinstance(data, bpy.types.Armature):
                    bpy.data.armatures.remove(data)
        for act in list(bpy.data.actions):
            if act.get("lowpoly_asset") == name:
                bpy.data.actions.remove(act)
        for child in list(coll.children):
            bpy.data.collections.remove(child)
        bpy.data.collections.remove(coll)

    def _link(self, ob):
        self.collection.objects.link(ob)
        self.created.append(ob)
        return ob

    def _precheck(self):
        names = {b["name"] for b in self.bones}
        if self.bones:
            unbound = [p.name for p in self.parts if not p.bone and not p.chain]
            if unbound:
                raise BuildError(f"Rigged asset has parts with no bone: {unbound}. Use part.to('bone').")
            bad = [(p.name, p.bone) for p in self.parts if p.bone and p.bone not in names]
            bad += [(p.name, b) for p in self.parts if p.chain for b in p.chain if b not in names]
            if bad:
                raise BuildError(f"Parts bound to unknown bones: {bad}")
        for c in self.clips:
            for pose in c["poses"].values():
                unknown = set(pose or {}) - names
                if unknown:
                    raise BuildError(f"clip '{c['clip']}' poses unknown bones {sorted(unknown)}")
        for s in self.sockets:
            if s["bone"] and s["bone"] not in names:
                raise BuildError(f"socket '{s['name']}': unknown bone '{s['bone']}'")
        mine = set()
        old = bpy.data.collections.get(self.name)
        if old is not None and old.get("lowpoly_asset"):
            mine = {o.name for o in old.all_objects}
        wanted = [self.name] + ([f"{self.name}_rig"] if self.bones else [])
        clash = [n for n in wanted if bpy.data.objects.get(n) is not None and n not in mine]
        if clash:
            raise BuildError(f"Objects {clash} already exist and are not part of this asset. Pick another name.")

    # ---------------------------------------------------------------- mesh
    def _combine_parts(self):
        style = self.style
        out = bmesh.new()
        col = out.faces.layers.int.new(geo.COLOR_LAYER)
        ranges = []  # (part, first_vert, last_vert_exclusive)
        problems = []
        for p in self.parts:
            bm = p.bm
            bm.normal_update()
            lay = bm.faces.layers.int[geo.COLOR_LAYER]
            # paper rule 1: every face planar -> triangulate the ones that are not
            nonplanar = []
            for f in bm.faces:
                if len(f.verts) > 3:
                    c = f.calc_center_median()
                    n = f.normal
                    if max(abs((v.co - c).dot(n)) for v in f.verts) > 1e-4:
                        nonplanar.append(f)
            if nonplanar:
                bmesh.ops.triangulate(bm, faces=nonplanar, quad_method="BEAUTY", ngon_method="BEAUTY")
            bmesh.ops.dissolve_degenerate(bm, edges=bm.edges[:], dist=1e-5)
            unpainted = sum(1 for f in bm.faces if f[lay] == 0)
            if unpainted:
                problems.append(f"part '{p.name}' has {unpainted} unpainted faces (give it color=...)")
            start = len(out.verts)
            vmap = {v: out.verts.new(v.co) for v in bm.verts}
            dupes = 0
            for f in bm.faces:
                try:
                    nf = out.faces.new([vmap[v] for v in f.verts])
                except ValueError:   # a sliver collapsed by the cleanup above left a twin face
                    dupes += 1
                    continue
                nf[col] = f[lay]
            if dupes:
                self.notes.append(f"part '{p.name}': dropped {dupes} duplicate face(s) left by a collapsed sliver")
            if p.two_sided:
                back = style.color_index(p.back_color) + 1 if p.back_color else None
                bvmap = {v: out.verts.new(v.co) for v in bm.verts}
                for f in bm.faces:
                    nf = out.faces.new([bvmap[v] for v in reversed(f.verts)])
                    nf[col] = back or f[lay]
            ranges.append((p, start, len(out.verts)))
        if problems:
            out.free()
            raise BuildError("; ".join(problems))
        return out, ranges

    def _build_mesh(self, out, ranges):
        style = self.style
        me = bpy.data.meshes.new(self.name)
        self.created.append(me)
        out.to_mesh(me)
        out.free()

        # colors -> atlas UVs (each face collapsed onto its swatch center)
        n_poly = len(me.polygons)
        colors = [0] * n_poly
        me.attributes[geo.COLOR_LAYER].data.foreach_get("value", colors)
        uv = me.uv_layers.new(name="UVMap")
        loop_uv = [0.0] * (len(me.loops) * 2)
        for poly in me.polygons:
            u, v = style.uv(colors[poly.index] - 1)
            for li in poly.loop_indices:
                loop_uv[li * 2] = u
                loop_uv[li * 2 + 1] = v
        uv.data.foreach_set("uv", loop_uv)

        me.materials.append(style.material())
        glow = {style.color_index(n) + 1 for n in style.emissive if n in style.names}
        if any(c in glow for c in colors):
            me.materials.append(style.glow_material())
            me.polygons.foreach_set("material_index", [1 if c in glow else 0 for c in colors])
        me["lowpoly_colors"] = sorted({style.names[c - 1] for c in colors})
        me.attributes.remove(me.attributes[geo.COLOR_LAYER])
        me.shade_flat()
        me.validate(clean_customdata=False)
        me.update()

        ob = bpy.data.objects.new(self.name, me)
        self._link(ob)
        self.mesh_obj = ob
        self._ranges = ranges

    # ----------------------------------------------------------------- rig
    def _build_rig(self):
        arm = bpy.data.armatures.new(f"{self.name}_rig")
        self.created.append(arm)
        rig = bpy.data.objects.new(f"{self.name}_rig", arm)
        self._link(rig)
        arm.display_type = "STICK"
        rig.show_in_front = True
        vl = bpy.context.view_layer
        prev_active = vl.objects.active
        prev_mode = bpy.context.mode
        if prev_mode != "OBJECT":
            bpy.ops.object.mode_set(mode="OBJECT")
        vl.objects.active = rig
        bpy.ops.object.mode_set(mode="EDIT")
        try:
            for b in self.bones:
                eb = arm.edit_bones.new(b["name"])
                eb.head = b["head"]
                eb.tail = b["tail"]
                eb.roll = math.radians(b["roll"])
                eb.use_deform = b["deform"]
                eb.use_connect = False
                if b["parent"]:
                    eb.parent = arm.edit_bones[b["parent"]]
        finally:
            bpy.ops.object.mode_set(mode="OBJECT")
            vl.objects.active = prev_active
        self.rig_obj = rig
        self.root = rig

        # bind: one mesh, rigid parts weight 1.0, chains blended
        ob = self.mesh_obj
        names = [b["name"] for b in self.bones]
        groups = {n: ob.vertex_groups.new(name=n) for n in names}
        me = ob.data
        for p, a, z in self._ranges:
            idx = list(range(a, z))
            if p.chain:
                self._weight_chain(me, idx, p.chain, groups)
            else:
                groups[p.bone].add(idx, 1.0, "REPLACE")
        ob.parent = rig
        mod = ob.modifiers.new("Armature", "ARMATURE")
        mod.object = rig

    def _weight_chain(self, me, idx, chain, groups):
        segs = []
        for n in chain:
            b = next(b for b in self.bones if b["name"] == n)
            segs.append((n, b["head"], b["tail"]))
        for i in idx:
            co = me.vertices[i].co
            ds = []
            for n, h, t in segs:
                ab = t - h
                tt = max(0.0, min(1.0, (co - h).dot(ab) / max(ab.length_squared, 1e-9)))
                ds.append((n, (co - (h + ab * tt)).length + 1e-4))
            ds.sort(key=lambda x: x[1])
            (n1, d1), (n2, d2) = ds[0], ds[1] if len(ds) > 1 else (ds[0][0], 1e9)
            w1 = (1 / d1 ** 2) / ((1 / d1 ** 2) + (1 / d2 ** 2))
            groups[n1].add([i], w1, "REPLACE")
            if n2 != n1 and 1 - w1 > 0.02:
                groups[n2].add([i], 1 - w1, "REPLACE")

    # ------------------------------------------------------------- sockets
    def _build_sockets(self):
        bpy.context.view_layer.update()
        self._socket_objs = {}
        for s in self.sockets:
            e = bpy.data.objects.new(f"{self.name}_socket_{s['name']}", None)
            e.empty_display_type = "ARROWS"
            e.empty_display_size = 0.12
            self._link(e)
            world = geo.placement_matrix(s["at"], s["rot"])
            e.parent = self.root
            if s["bone"]:
                if not self.rig_obj or s["bone"] not in self.rig_obj.data.bones:
                    raise BuildError(f"socket '{s['name']}': unknown bone '{s['bone']}'")
                e.parent_type = "BONE"
                e.parent_bone = s["bone"]
            bpy.context.view_layer.update()
            e.matrix_world = world
            e["lowpoly_socket"] = s["name"]
            self._socket_objs[s["name"]] = e

    def _build_collisions(self):
        for i, (kind, bm, at, rot) in enumerate(self.collisions):
            if tuple(at) != (0, 0, 0) or tuple(rot) != (0, 0, 0):
                bmesh.ops.transform(bm, matrix=geo.placement_matrix(at, rot), verts=bm.verts)
            suffix = "" if i == 0 else f"_{i + 1}"
            nm = f"{self.name}_col{suffix}-colonly"
            me = bpy.data.meshes.new(nm)
            self.created.append(me)
            bm.to_mesh(me)
            bm.free()
            ob = bpy.data.objects.new(nm, me)
            self._link(ob)
            ob.parent = self.root
            ob.display_type = "WIRE"
            ob.hide_render = True
            ob["lowpoly_collision"] = kind

    def _build_equips(self):
        for eq in self.equips:
            src = bpy.data.objects.get(eq["asset"])
            if src is None or src.type != "MESH":
                raise BuildError(f"equip: build asset '{eq['asset']}' before equipping it")
            sock = self._socket_objs.get(eq["socket"])
            if sock is None:
                raise BuildError(f"equip: unknown socket '{eq['socket']}'")
            ob = bpy.data.objects.new(f"{self.name}_equip_{eq['asset']}", src.data)
            self._link(ob)
            ob.parent = sock
            ob.matrix_parent_inverse = Matrix.Identity(4)
            ob.matrix_basis = Matrix.Identity(4)
            ob["lowpoly_equip"] = eq["asset"]

    def _build_clips(self):
        acts = []
        prim = None
        for c in self.clips:
            act = anim.make_clip(self.rig_obj, self.name, c["clip"], c["frames"], c["poses"],
                                 c["cyclic"], c["interp"])
            if c.get("ground"):
                for _ in range(2):   # measure, correct, measure again
                    c["poses"] = relations.plant(self, act, c["poses"], c["ground"])
                    bpy.data.actions.remove(act)
                    act = anim.make_clip(self.rig_obj, self.name, c["clip"], c["frames"], c["poses"],
                                         c["cyclic"], c["interp"])
            self.created.append(act)
            acts.append(act)
            if c["clip"] == self.primary_clip:
                prim = act
        anim.stash_clips(self.rig_obj, acts, prim)

    # ------------------------------------------------------------ metadata
    def _write_metadata(self):
        r = self.root
        r["lowpoly_asset"] = self.name
        r["lowpoly_category"] = self.category
        r["lowpoly_budget"] = self.budget_class
        r["lowpoly_pivot"] = self.pivot
        if self.description:
            r["lowpoly_description"] = self.description
        if self.build_script:
            r["lowpoly_build_script"] = self.build_script
        if self.capsule:
            r["capsule_radius"] = self.capsule["radius"]
            r["capsule_height"] = self.capsule["height"]
        if self.clips:
            r["lowpoly_clips"] = [c["clip"] for c in self.clips]
        c = self.collection
        c["lowpoly_category"] = self.category
        c["lowpoly_fingerprint"] = mesh_fingerprint(self.mesh_obj.data)
        c["lowpoly_generated"] = datetime.datetime.now().isoformat(timespec="seconds")
        try:
            c.asset_mark()
            c.asset_data.description = self.description or self.name
            c.asset_data.tags.new(self.category, skip_if_exists=True)
        except Exception:
            pass

    # ----------------------------------------------------------- placement
    def local_bounds(self):
        me = self.mesh_obj.data
        co = [v.co for v in me.vertices]
        lo = Vector((min(c.x for c in co), min(c.y for c in co), min(c.z for c in co)))
        hi = Vector((max(c.x for c in co), max(c.y for c in co), max(c.z for c in co)))
        return lo, hi

    def _place(self):
        lo, hi = self.local_bounds()
        if self._prev_slot is not None:
            slot = Vector(self._prev_slot)
        else:
            slot = find_slot(self._row, lo, hi, exclude=self.collection)
        self.root.location = slot
        self.collection.instance_offset = slot
        bpy.context.view_layer.update()


# --------------------------------------------------------------------------
def _find_layer_collection(lc, name):
    if lc.collection.name == name:
        return lc
    for child in lc.children:
        found = _find_layer_collection(child, name)
        if found is not None:
            return found
    return None


def _asset_collections():
    top = bpy.data.collections.get(TOP)
    if not top:
        return []
    return [c for c in top.children_recursive if c.get("lowpoly_asset")]


def find_slot(row, lo, hi, exclude=None):
    """Next free spot in a category's showcase row (rows step along +Y,
    assets step along +X), clear of other assets and of the user's objects."""
    y = row * ROW_SPACING
    x = 0.0
    taken = []
    for c in _asset_collections():
        if c == exclude:
            continue
        ob = bpy.data.objects.get(c["lowpoly_asset"])
        if ob is None or ob.type != "MESH":
            continue
        off = Vector(c.instance_offset)
        mlo = Vector(ob.bound_box[0])
        mhi = Vector(ob.bound_box[6])
        taken.append((off.x + mlo.x, off.y + mlo.y, off.x + mhi.x, off.y + mhi.y))
    for ob in bpy.context.scene.objects:
        if ob.type != "MESH" or ob.get("lowpoly_asset") or ob.parent and ob.parent.get("lowpoly_asset"):
            continue
        if any(ob.name in c.all_objects for c in _asset_collections()):
            continue
        pts = [ob.matrix_world @ Vector(b) for b in ob.bound_box]
        taken.append((min(p.x for p in pts), min(p.y for p in pts), max(p.x for p in pts), max(p.y for p in pts)))
    for _ in range(200):
        box = (x + lo.x - SLOT_GAP / 2, y + lo.y - SLOT_GAP / 2, x + hi.x + SLOT_GAP / 2, y + hi.y + SLOT_GAP / 2)
        hit = [t for t in taken if not (box[2] <= t[0] or box[0] >= t[2] or box[3] <= t[1] or box[1] >= t[3])]
        if not hit:
            return Vector((round(x, 3), y, 0.0))
        x = max(t[2] for t in hit) - lo.x + SLOT_GAP
    return Vector((x, y, 0.0))
