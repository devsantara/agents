"""Validation against the style guide's pre-export checklist and paper test.

validate(asset_name) -> {"stats": ..., "errors": [...], "warnings": [...]}
errors must be fixed; warnings need a reason to keep.
"""

import json
import math
import os
import struct
import tempfile

import bmesh
import bpy
from mathutils import Vector


def _collection(name):
    c = bpy.data.collections.get(name)
    if c is None or not c.get("lowpoly_asset"):
        raise KeyError(f"No generated asset named '{name}'")
    return c


def _tri_area_stats(bm):
    areas = sorted(f.calc_area() for f in bm.faces)
    if not areas:
        return 0, 0
    lo = areas[int(len(areas) * 0.1)]
    hi = areas[int(len(areas) * 0.9) - 1 if len(areas) > 1 else 0]
    return lo, hi


def mesh_checks(ob, style, category=None):
    me = ob.data
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.normal_update()
    stats, errors, warnings = {}, [], []
    tris = sum(len(f.verts) - 2 for f in bm.faces)
    stats["tris"] = tris
    stats["verts_blender"] = len(bm.verts)

    # vertices the GPU actually gets: split by normal (flat) and UV
    uv_lay = bm.loops.layers.uv.active
    keys = set()
    for f in bm.faces:
        n = tuple(round(c, 4) for c in f.normal)
        for l in f.loops:
            uv = tuple(round(c, 4) for c in l[uv_lay].uv) if uv_lay else ()
            keys.add((l.vert.index, n, uv))
    stats["verts_gpu_est"] = len(keys)

    # shading: faceted style = flat everywhere
    smooth = sum(1 for p in me.polygons if p.use_smooth)
    if smooth:
        errors.append(f"{smooth} faces are smooth shaded; the faceted style is flat everywhere")

    # paper rule 1: planar faces
    nonplanar = 0
    for f in bm.faces:
        if len(f.verts) > 3:
            c = f.calc_center_median()
            if max(abs((v.co - c).dot(f.normal)) for v in f.verts) > 1e-3:
                nonplanar += 1
    if nonplanar:
        errors.append(f"{nonplanar} non-planar faces (twisted quads/n-gons); triangulate them")

    # degenerate and sliver faces (paper rule 4: chunky faces)
    degenerate = sum(1 for f in bm.faces if f.calc_area() < 1e-7)
    if degenerate:
        errors.append(f"{degenerate} degenerate (zero-area) faces")
    slivers = 0
    for f in bm.faces:
        if len(f.verts) != 3:
            continue
        a, b, c = (v.co for v in f.verts)
        edges = sorted([(a - b).length, (b - c).length, (c - a).length])
        area = f.calc_area()
        if edges[2] > 1e-6 and area > 1e-9:
            height = 2 * area / edges[2]
            if edges[2] / max(height, 1e-9) > 12:
                slivers += 1
    stats["sliver_tris"] = slivers
    if slivers > max(3, 0.05 * tris):
        warnings.append(f"{slivers} long thin triangles; they shade badly and could never be folded from paper")

    # loose geometry, non-manifold
    loose_v = sum(1 for v in bm.verts if not v.link_edges)
    loose_e = sum(1 for e in bm.edges if not e.link_faces)
    if loose_v or loose_e:
        errors.append(f"loose geometry: {loose_v} verts, {loose_e} edges")
    multi = sum(1 for e in bm.edges if len(e.link_faces) > 2)
    if multi:
        errors.append(f"{multi} edges shared by more than two faces (internal faces / bad joins)")
    open_edges = sum(1 for e in bm.edges if len(e.link_faces) == 1)
    stats["open_edges"] = open_edges

    # doubled vertices inside one shell
    # same position is fine across shells (overlapping glued parts, two-sided
    # sheets); inside one connected shell it is an unwelded seam
    doubles = 0
    seen = {}
    for v in bm.verts:
        k = tuple(round(c, 5) for c in v.co)
        if k in seen:
            if _same_shell(v, seen[k]):
                doubles += 1
        else:
            seen[k] = v
    if doubles:
        errors.append(f"{doubles} doubled vertices inside a shell; merge by distance")

    # inverted shells: closed shells must have positive signed volume
    inverted = 0
    for shell in _shells(bm):
        faces = shell
        if all(len(e.link_faces) == 2 for f in faces for e in f.edges):
            vol = 0.0
            for f in faces:
                vs = [v.co for v in f.verts]
                for i in range(1, len(vs) - 1):
                    vol += vs[0].dot(vs[i].cross(vs[i + 1])) / 6.0
            if vol < -1e-9:
                inverted += 1
    if inverted:
        errors.append(f"{inverted} closed shells are inside out (flipped normals)")

    # paper rule 5: few faces meet at a point
    # cone apexes (a closed fan of triangles) are rolled paper and fine
    valence = [len(v.link_edges) for v in bm.verts]
    high = sum(1 for v in bm.verts if len(v.link_edges) > 8 and not (
        all(len(f.verts) == 3 for f in v.link_faces) and len(v.link_faces) == len(v.link_edges)))
    stats["max_valence"] = max(valence) if valence else 0
    if high:
        warnings.append(f"{high} vertices where more than 8 edges meet; reads as noise, could not be folded")

    # density spread
    lo, hi = _tri_area_stats(bm)
    stats["face_area_p10_p90_ratio"] = round(hi / lo, 1) if lo > 0 else None
    # informational: chamfer corner triangles are small by design, so only an
    # extreme spread is worth a warning; judge density on the contact sheet
    if lo > 0 and hi / lo > 2500:
        warnings.append(f"face sizes vary {hi / lo:.0f}x between the 10th and 90th percentile; look for clusters of tiny triangles")

    # palette usage
    style_names = style.names
    uv_ok = True
    used = set()
    if uv_lay is None:
        errors.append("no UV map; faces are not on the palette atlas")
        uv_ok = False
    else:
        g = 8
        for f in bm.faces:
            uvs = {(round(l[uv_lay].uv.x, 4), round(l[uv_lay].uv.y, 4)) for l in f.loops}
            if len(uvs) != 1:
                uv_ok = False
                continue
            u, v = next(iter(uvs))
            col, row = int(u * g), int((1 - v) * g)
            idx = row * g + col
            if 0 <= idx < len(style_names):
                used.add(style_names[idx])
            else:
                uv_ok = False
        if not uv_ok:
            errors.append("some faces are not collapsed onto a single palette swatch")
    stats["colors"] = sorted(used)
    # characters carry skin, hair, clothes and accents; nature pieces and
    # tiles carry small modeled details (flower petals and centers, mushroom
    # caps, stone tops), each a tiny accent; props should stay tight
    limit = {"char": 13, "crea": 10, "bldg": 10, "env": 12, "tile": 12}.get(category, 8)
    if len(used) > limit:
        warnings.append(f"{len(used)} palette colors on one asset (limit {limit} for '{category}'); keep one dominant, "
                        "one secondary and a few accents so the asset still reads at distance")

    # materials
    mats = [m.name for m in me.materials if m]
    stats["materials"] = mats
    allowed = {style["material"]["name"], style["material"]["glow_name"]}
    if any(m not in allowed for m in mats) or not mats:
        errors.append(f"materials {mats}: use only the shared palette material")
    for m in me.materials:
        if m and not m.use_backface_culling:
            warnings.append(f"material {m.name} has backface culling off")

    # transforms
    if any(abs(s - 1) > 1e-4 for s in ob.scale) or any(abs(r) > 1e-5 for r in ob.rotation_euler):
        errors.append("mesh object has unapplied rotation/scale")

    bm.free()
    return stats, errors, warnings


def _same_shell(a, b):
    seen, stack = {a}, [a]
    while stack and len(seen) < 4000:
        v = stack.pop()
        if v is b:
            return True
        for e in v.link_edges:
            o = e.other_vert(v)
            if o not in seen:
                seen.add(o)
                stack.append(o)
    return False


def _shells(bm):
    seen = set()
    for f in bm.faces:
        if f.index in seen:
            continue
        shell, stack = [], [f]
        seen.add(f.index)
        while stack:
            cur = stack.pop()
            shell.append(cur)
            for e in cur.edges:
                for nf in e.link_faces:
                    if nf.index not in seen:
                        seen.add(nf.index)
                        stack.append(nf)
        yield shell


def pivot_checks(ob, pivot, root, grid=2.0):
    errors, warnings, stats = [], [], {}
    co = [v.co for v in ob.data.vertices]
    lo = Vector((min(c.x for c in co), min(c.y for c in co), min(c.z for c in co)))
    hi = Vector((max(c.x for c in co), max(c.y for c in co), max(c.z for c in co)))
    size = hi - lo
    stats["dimensions_m"] = [round(s, 3) for s in size]
    stats["bounds_local"] = [[round(c, 3) for c in lo], [round(c, 3) for c in hi]]
    if pivot == "tile":
        # tiles: centered, and the top of the border at walking height (z = 0);
        # dips, skirts and thickness may go below
        h = max(size.x, size.y) / 2
        border = [c for c in co if abs(abs(c.x) - (hi.x - lo.x) / 2) < 2e-3 or abs(abs(c.y) - (hi.y - lo.y) / 2) < 2e-3]
        top = max((c.z for c in border), default=lo.z)
        if abs(top) > 0.05:
            errors.append(f"pivot 'tile': the top of the tile border is at z={top:.3f}; walking height must be z=0")
        if lo.z < -max(1.0, h):
            errors.append(f"pivot 'tile': geometry reaches z={lo.z:.2f}, deeper than a tile should")
    if pivot == "cell":
        # kit pieces: the origin is the center of the grid cell the piece
        # belongs to, at floor level; walls lie on the cell's edges
        if not (-0.2 <= lo.z <= 0.02):
            errors.append(f"pivot 'cell': lowest point is z={lo.z:.3f}; the floor level of the cell is z=0 "
                          "(walls may sink up to 0.2 m)")
        reach = grid / 2 + 0.45
        out = max(abs(lo.x), abs(hi.x), abs(lo.y), abs(hi.y))
        if out > reach:
            errors.append(f"pivot 'cell': geometry reaches {out:.2f} m from the origin; a kit piece stays in its "
                          f"{grid:g} m cell (walls centered on its edges, up to {reach:.2f} m out): put the origin "
                          "at the center of the cell the piece belongs to")
    if pivot == "base":
        if not (-0.2 <= lo.z <= 0.02):
            errors.append(f"pivot '{pivot}': lowest point is z={lo.z:.3f}; the origin must sit on the ground (base at z=0, roots may sink up to 0.2 m)")
        foot = [c for c in co if c.z <= lo.z + max(0.1 * size.z, 0.02)]
        fx = (min(c.x for c in foot), max(c.x for c in foot))
        fy = (min(c.y for c in foot), max(c.y for c in foot))
        tol = max(0.05, 0.1 * max(size.x, size.y))
        if not (fx[0] - tol <= 0 <= fx[1] + tol and fy[0] - tol <= 0 <= fy[1] + tol):
            errors.append(f"pivot '{pivot}': origin is outside the footprint; center the base on 0,0")
    if pivot == "tile":
        cx, cy = (lo.x + hi.x) / 2, (lo.y + hi.y) / 2
        if abs(cx) > 1e-3 or abs(cy) > 1e-3:
            errors.append(f"tile is not centered on the origin (center {cx:.3f}, {cy:.3f})")
    if pivot == "center":
        c = (lo + hi) / 2
        if c.length > 0.1 * max(size.x, size.y, size.z) + 0.01:
            errors.append(f"pivot 'center': geometry center is at {tuple(round(v, 3) for v in c)}; build it around 0,0,0")
    if pivot == "grip":
        r = max(0.05, max(size) * 0.1)
        if not any(c.length < r for c in co):
            warnings.append("pivot 'grip': no geometry near the origin; the origin should be where the hand holds it")
    if pivot == "socket" and lo.z < -(0.25 * size.z + 0.02):
        warnings.append("pivot 'socket': geometry hangs below the socket point; check it sits on the wearer")
    if root is not None:
        stats["slot"] = [round(c, 3) for c in root.location]
    return stats, errors, warnings


def rig_checks(rig, mesh_ob, style):
    stats, errors, warnings = {}, [], []
    bones = rig.data.bones
    stats["bones"] = len(bones)
    stats["deform_bones"] = sum(1 for b in bones if b.use_deform)
    me = mesh_ob.data
    max_inf = 0
    unweighted = 0
    unnormalized = 0
    for v in me.vertices:
        ws = [g.weight for g in v.groups if g.weight > 1e-4]
        max_inf = max(max_inf, len(ws))
        if not ws:
            unweighted += 1
        elif abs(sum(ws) - 1.0) > 0.02:
            unnormalized += 1
    stats["max_influences"] = max_inf
    limit = int(style["humanoid"].get("max_influences", 4))
    if max_inf > limit:
        errors.append(f"vertices with {max_inf} bone influences (limit {limit})")
    if unweighted:
        errors.append(f"{unweighted} vertices have no bone weights")
    if unnormalized:
        errors.append(f"{unnormalized} vertices have weights that do not sum to 1")
    if not any(m.type == "ARMATURE" and m.object == rig for m in mesh_ob.modifiers):
        errors.append("mesh has no Armature modifier pointing at the rig")
    if any(abs(s - 1) > 1e-4 for s in rig.scale) or any(abs(r) > 1e-5 for r in rig.rotation_euler):
        errors.append("rig object has unapplied rotation/scale")
    return stats, errors, warnings


def clip_checks(rig, asset_name):
    stats, errors, warnings = {}, [], []
    ad = rig.animation_data
    clips = []
    if not ad:
        return stats, errors, warnings
    tracks = {t.name: t for t in ad.nla_tracks}
    acts = [a for a in bpy.data.actions if a.get("lowpoly_asset") == asset_name]
    scene = bpy.context.scene
    keep_action = ad.action
    keep_frame = scene.frame_current
    for act in acts:
        clip = act.get("lowpoly_clip", act.name)
        info = {"clip": clip, "action": act.name, "frames": [int(act.frame_start), int(act.frame_end)],
                "seconds": round((act.frame_end - act.frame_start) / scene.render.fps, 2),
                "loop": bool(act.use_cyclic), "on_nla_track": clip in tracks}
        if act.use_cyclic:
            ad.action = act
            poses = []
            for fr in (act.frame_start, act.frame_end):
                scene.frame_set(int(fr))
                poses.append({pb.name: pb.matrix_basis.copy() for pb in rig.pose.bones})
            worst = 0.0
            for n, m0 in poses[0].items():
                m1 = poses[1][n]
                worst = max(worst, max(abs(m0[i][j] - m1[i][j]) for i in range(4) for j in range(4)))
            info["loop_seam_error"] = round(worst, 5)
            if worst > 1e-3:
                errors.append(f"clip '{clip}' does not loop: first and last poses differ ({worst:.4f})")
            if not clip.endswith("_loop"):
                warnings.append(f"looping clip '{clip}' should end with _loop (engines read it as looping)")
        if not info["on_nla_track"]:
            warnings.append(f"clip '{clip}' is not on an NLA track")
        info["motion_range_m"] = _motion_range(rig, act, scene)
        clips.append(info)
    ad.action = keep_action
    scene.frame_set(keep_frame)
    stats["clips"] = clips
    return stats, errors, warnings


def _motion_range(rig, act, scene, samples=12):
    """Largest distance any vertex travels during the clip (meters).
    Subtle idles: a few cm. Walks and attacks: tens of cm."""
    mesh = next((c for c in rig.children if c.type == "MESH" and not c.get("lowpoly_collision")), None)
    if mesh is None:
        return None
    ad = rig.animation_data
    ad.action = act
    dg = bpy.context.evaluated_depsgraph_get()
    f0, f1 = act.frame_start, act.frame_end
    lo = hi = None
    for i in range(samples):
        scene.frame_set(int(round(f0 + (f1 - f0) * i / samples)))
        ev = mesh.evaluated_get(dg)
        me = ev.to_mesh()
        co = [v.co.copy() for v in me.vertices]
        ev.to_mesh_clear()
        if lo is None:
            lo, hi = [c.copy() for c in co], [c.copy() for c in co]
        else:
            for k, c in enumerate(co):
                lo[k] = Vector(map(min, lo[k], c))
                hi[k] = Vector(map(max, hi[k], c))
    if lo is None:
        return None
    d = [(h - l).length for l, h in zip(lo, hi)]
    return round(max(d), 3)


def export_dry_run(coll, path=None):
    """Export the asset's collection to a .glb and read it back: the numbers
    the engine will really see. With path=None the file is a temp file and is
    deleted afterwards; with a path it is the asset's real export and stays."""
    keep = path is not None
    if keep:
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    else:
        fd, path = tempfile.mkstemp(suffix=".glb")
        os.close(fd)
    try:
        bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", collection=coll.name,
                                  collection_center_mode="INSTANCE_OFFSET", export_animation_mode="NLA_TRACKS",
                                  export_apply=False, export_yup=True)
        with open(path, "rb") as f:
            data = f.read()
        jlen = struct.unpack_from("<I", data, 12)[0]
        j = json.loads(data[20:20 + jlen])
        render = {"verts": 0, "tris": 0}
        collision = {"verts": 0, "tris": 0}
        mesh_is_col = {}
        for n in j.get("nodes", []):
            if "mesh" in n:
                mesh_is_col[n["mesh"]] = "-col" in n.get("name", "")
        for mi, m in enumerate(j.get("meshes", [])):
            bucket = collision if mesh_is_col.get(mi) else render
            for p in m["primitives"]:
                bucket["verts"] += j["accessors"][p["attributes"]["POSITION"]]["count"]
                if "indices" in p:
                    bucket["tris"] += j["accessors"][p["indices"]]["count"] // 3
        nodes = [n.get("name", "") for n in j.get("nodes", [])]
        return {
            "file_kb": round(len(data) / 1024, 1),
            "verts": render["verts"],
            "tris": render["tris"],
            "collision_tris": collision["tris"],
            "materials": [m.get("name") for m in j.get("materials", [])],
            "double_sided": any(m.get("doubleSided") for m in j.get("materials", [])),
            "animations": [a.get("name") for a in j.get("animations", [])],
            "skins": len(j.get("skins", [])),
            "nodes": nodes,
            **({"path": path} if keep else {}),
        }
    except Exception as e:  # report, do not crash the build
        return {"error": f"{type(e).__name__}: {e}"}
    finally:
        if not keep:
            try:
                os.remove(path)
            except OSError:
                pass


def validate(asset_name, style, export=True, export_path=None):
    coll = _collection(asset_name)
    ob = bpy.data.objects.get(asset_name)
    rig = bpy.data.objects.get(f"{asset_name}_rig")
    root = rig or ob
    report = {"asset": asset_name, "category": coll.get("lowpoly_category"), "errors": [], "warnings": [], "stats": {}}

    def merge(res):
        s, e, w = res
        report["stats"].update(s)
        report["errors"] += e
        report["warnings"] += w

    merge(mesh_checks(ob, style, coll.get("lowpoly_category")))
    pivot = root.get("lowpoly_pivot", "base")
    merge(pivot_checks(ob, pivot, root, float(style.get("grid", 2.0)) if hasattr(style, "get") else 2.0))
    budget_class = root.get("lowpoly_budget")
    if budget_class:
        lo, hi = style.budget(budget_class)
        t = report["stats"]["tris"]
        report["stats"]["budget"] = f"{budget_class} {lo}-{hi}"
        if t > hi:
            report["errors"].append(f"{t} tris is over the '{budget_class}' budget ({lo}-{hi})")
        elif t < lo:
            report["warnings"].append(f"{t} tris is under the '{budget_class}' budget ({lo}-{hi}); is the silhouette rich enough?")
    if rig:
        merge(rig_checks(rig, ob, style))
        merge(clip_checks(rig, asset_name))
    cols = [o.name for o in coll.all_objects if o.get("lowpoly_collision")]
    report["stats"]["collision"] = cols or ("capsule hint" if root.get("capsule_radius") else None)
    if not cols and not root.get("capsule_radius") and coll.get("lowpoly_category") not in ("acc",):
        report["warnings"].append("no collision: add collision_box/cylinder/hull, or capsule_hint for characters")
    report["stats"]["sockets"] = [o.get("lowpoly_socket") for o in coll.all_objects if o.get("lowpoly_socket")]
    if export:
        report["export"] = export_dry_run(coll, export_path)
        if "error" in report["export"]:
            report["errors"].append(f"glTF export failed: {report['export']['error']}")
    return report
