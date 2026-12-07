"""Test layouts for modular kits: put built pieces together on the grid the
way a level designer will, check every seam, and render the layout.

A kit piece that looks right alone can still leave a crack where it meets
its neighbour, flicker where two flush faces overlap, or end a course of
stones in a different place than the next piece starts it. Those show only
when the pieces stand together, so a kit is not done until it is assembled.

In a build script:

    LAYOUTS = [
        ("layout_dungeon", [("wall_straight", (0, 0, 0), 0),
                            ("wall_straight", (4, 0, 0), 0),
                            ("wall_corner", (8, 0, 0), 0),
                            ("wall_door", (8, 4, 0), 90)]),
    ]

run_build assembles each layout after building the assets, reports every
seam (pieces whose bounds come within 10 cm) and renders
lowpoly/sets/<layout>.png: the 3/4 game view, top view and a low view.
"""

import math

import bpy
import numpy as np
from mathutils import Matrix, Vector

from . import relations
from .preview import STAGE, Stage, _hex, _over, _save

NEAR = 0.1       # pieces this close are neighbours: they should meet
CRACK = 0.003    # neighbours further apart than this leave a visible crack


def _piece(asset, at, rot_z, k):
    ob = bpy.data.objects.get(asset)
    if ob is None or ob.type != "MESH":
        raise ValueError(f"layout: build asset '{asset}' before assembling it")
    me = ob.data
    co = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("co", co)
    m = Matrix.Translation(Vector(at)) @ Matrix.Rotation(math.radians(rot_z), 4, "Z")
    arr = relations._xf(m, co.reshape(-1, 3))
    # closed: kit pieces are built of closed shells, so a point can be inside one
    p = relations._Posed(f"{asset}@{k}", [tuple(f.vertices) for f in me.polygons], True, None)
    p.set(arr)
    uv = me.uv_layers.active
    # the atlas UV of a face is its color swatch
    p.colors = [tuple(round(c, 3) for c in uv.data[f.loop_indices[0]].uv) for f in me.polygons] if uv else None
    return p


def check(pieces):
    """Seams between placed pieces: gaps (cracks) and flush overlapping
    faces (flicker). pieces: [(asset, at, rot_z_deg), ...]."""
    placed = [_piece(a, at, rz, k) for k, (a, at, rz) in enumerate(pieces)]
    seams, errors, warnings = [], [], []
    for i in range(len(placed)):
        for j in range(i + 1, len(placed)):
            a, b = placed[i], placed[j]
            if not relations._near(a, b, NEAR):
                continue
            touching = a.tree().overlap(b.tree())
            gap = 0.0 if touching else relations._gap(a, b)
            if gap > NEAR:
                continue          # boxes near, meshes apart (an L-shaped piece and the tile in its crook)
            # a flush overlap hidden inside a third piece (the next floor tile) cannot flicker
            others = [o for n, o in enumerate(placed) if n not in (i, j)
                      and relations._near(o, a, NEAR) and relations._near(o, b, NEAR)]
            zf = relations.flush_overlaps(a, b, others)
            s = {"a": a.name, "b": b.name, "gap_m": round(gap, 4), "flush_overlap_cm2": round(zf * 1e4, 1)}
            seams.append(s)
            if gap > CRACK:
                errors.append(f"seam crack: '{a.name}' and '{b.name}' stand {gap * 100:.1f} cm apart: the "
                              f"pieces must end exactly on the grid line (size them to the grid, pivots on it)")
            if zf > relations.ZF_AREA:
                warnings.append(f"seam flicker: '{a.name}' and '{b.name}' overlap flush over {zf * 1e4:.0f} cm2: "
                                f"stop each piece at the grid line or step one face 1-2 cm back")
    if not seams and len(pieces) > 1:
        errors.append("layout: no two pieces meet; place them edge to edge on the grid")
    return {"seams": seams, "errors": errors, "warnings": warnings}


def render(name, pieces, style, path):
    """3/4 game view, top view and a low view of the layout (collection
    instances in a temporary scene: nothing in the user's scene moves)."""
    size = int(style["preview"]["size"])
    bg = _hex(style["preview"]["background"])
    gc = style["preview"]["game_camera"]
    st = Stage(style, size)
    try:
        lo = Vector((1e9, 1e9, 1e9))
        hi = -lo
        for k, (asset, at, rz) in enumerate(pieces):
            coll = bpy.data.collections[asset]
            inst = st._obj(f"{STAGE}_lay_{k}", None)
            inst.instance_type = "COLLECTION"
            inst.instance_collection = coll
            inst.location = at
            inst.rotation_euler = (0, 0, math.radians(rz))
            ob = bpy.data.objects[asset]
            m = Matrix.Translation(Vector(at)) @ Matrix.Rotation(math.radians(rz), 4, "Z")
            for c in ob.bound_box:
                w = m @ Vector(c)
                lo = Vector(map(min, lo, w))
                hi = Vector(map(max, hi, w))
        st.add_ground(lo.z, (lo + hi) / 2, max((hi - lo).length, 1.0) * 3)
        panels, labels = [], []
        for label, az, el in (("3/4 GAME", gc["azimuth_deg"], gc["elevation_deg"]), ("TOP", 0, 90),
                              ("LOW", 25, 8), ("BACK 3/4", gc["azimuth_deg"] + 180, gc["elevation_deg"])):
            st.frame(lo, hi, az, el, margin=1.06)
            panels.append(_over(st.render(), bg))
            labels.append(label)
    finally:
        st.close()
    return _save(panels, 2, path, labels, f"LAYOUT  |  {name}  |  {len(pieces)} PIECES")
