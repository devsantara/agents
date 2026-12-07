"""lowpoly_kit: build faceted low poly game assets in Blender from small,
re-runnable build scripts. See references/api.md for the full API.

Typical call (through the Blender MCP execute tool):

    import sys
    sys.path.insert(0, "<skill>/scripts")
    for m in [m for m in sys.modules if m.split(".")[0] == "lowpoly_kit"]:
        del sys.modules[m]
    import lowpoly_kit as lp
    result = lp.run_build("<project>/lowpoly/builds/env/env_oak_a.py")
"""

import datetime
import importlib.util
import os
import traceback

import bpy

from . import anim, check, preview
from . import export as exporter
from .anim import cwave, ease, lerp, loop_noise, pulse, wave
from .asset import Asset, BuildError
from .style import Style, ensure_project, find_lowpoly_dir

__all__ = ["run_build", "init_project", "validate", "render_previews", "export_asset", "preview_clip", "preview_set",
           "list_assets", "remove_asset",
           "wave", "cwave", "pulse", "loop_noise", "ease", "lerp", "Asset", "BuildError"]


def init_project(project_dir):
    """Create <project>/lowpoly/{style.json, builds/, assets/, sets/} if missing."""
    return ensure_project(os.path.join(os.path.abspath(project_dir), "lowpoly"))


def _load_module(path):
    import sys
    name = "lowpoly_build_" + os.path.splitext(os.path.basename(path))[0]
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    keep, sys.dont_write_bytecode = sys.dont_write_bytecode, True  # no __pycache__ in the project
    try:
        spec.loader.exec_module(mod)
    finally:
        sys.dont_write_bytecode = keep
    return mod


def _specs(mod):
    if hasattr(mod, "ASSETS"):
        return [(dict(meta), fn) for meta, fn in mod.ASSETS]
    if hasattr(mod, "ASSET") and hasattr(mod, "build"):
        return [(dict(mod.ASSET), mod.build)]
    raise BuildError("Build script must define ASSET + build(a), or ASSETS = [(meta, build_fn), ...]")


def _save_state():
    ctx = bpy.context
    vl = ctx.view_layer
    return {"active": vl.objects.active, "selected": [o for o in ctx.selected_objects],
            "frame": ctx.scene.frame_current}


def _restore_state(state):
    ctx = bpy.context
    try:
        if ctx.mode != "OBJECT":
            bpy.ops.object.mode_set(mode="OBJECT")
        for o in ctx.view_layer.objects:
            o.select_set(False)
        for o in state["selected"]:
            try:
                o.select_set(True)
            except (ReferenceError, RuntimeError):
                pass
        try:
            ctx.view_layer.objects.active = state["active"]
        except (ReferenceError, RuntimeError):
            pass
        ctx.scene.frame_set(state["frame"])
    except Exception:
        pass


def run_build(path, only=None, previews=True, clips=True, export=True, validate_export=True,
              replace="unchanged", save=False):
    """Build every asset in a build script, validate it, render its preview
    sheets and write its deliverables into lowpoly/assets/<asset>/.

    only: list of asset names to (re)build from a multi-asset script.
    previews: True = all six sheets + clip filmstrips (final passes);
              "quick" = preview + silhouette sheets only (blockout and
              iteration passes, about 4x faster); False = none.
    export: write <asset>.glb and <asset>.blend (True); with False only a
            temporary glTF dry run is checked (validate_export).
    replace: 'unchanged' rebuilds only assets not hand-edited since
             generation; 'force' replaces anyway (ask the user first).
    save: save the open .blend afterwards (use in file mode, where every MCP
          call opens the file fresh).
    Returns a JSON-safe dict: per-asset stats, errors, warnings and the paths
    of the files written (look at every preview sheet listed).
    """
    path = os.path.abspath(path)
    lowpoly_dir = find_lowpoly_dir(path)
    paths = ensure_project(lowpoly_dir)
    style = Style(paths["style"])
    state = _save_state()
    out = {"build_script": path, "blend_file": bpy.data.filepath or "(unsaved session)", "assets": []}
    built = []
    try:
        mod = _load_module(path)
        for meta, fn in _specs(mod):
            if only and meta["name"] not in only:
                continue
            entry = {"asset": meta["name"]}
            out["assets"].append(entry)
            a = Asset(style, meta["name"], meta["category"], budget=meta.get("budget"), pivot=meta.get("pivot"),
                      seed=meta.get("seed"), description=meta.get("description", ""),
                      build_script=os.path.relpath(path, os.path.dirname(lowpoly_dir)), replace=replace)
            try:
                fn(a)
                a.finalize()
            except Exception as e:
                entry["build_error"] = f"{type(e).__name__}: {e}"
                entry["traceback"] = traceback.format_exc(limit=6)
                continue
            built.append(a.name)
            if a.notes:
                entry["notes"] = a.notes
            adir = os.path.join(paths["assets"], a.name)
            glb = os.path.join(adir, f"{a.name}.glb") if export else None
            rep = check.validate(a.name, style, export=bool(export or validate_export), export_path=glb)
            entry.update(rep)
            entry["warnings"] = list(a.joint_warnings) + entry.get("warnings", [])
            entry.setdefault("stats", {})["open_joints"] = a.joint_gaps
            files = {}
            if export:
                if glb and os.path.exists(glb) and "error" not in rep.get("export", {}):
                    files["glb"] = glb
                blend = exporter.write_blend(a.name, style, os.path.join(adir, f"{a.name}.blend"))
                if "error" in blend:
                    entry["errors"].append(f".blend export failed: {blend['error']}")
                else:
                    files["blend"] = blend["path"]
            if previews:
                pdir = os.path.join(adir, "previews")
                sheets = preview.QUICK_SHEETS if previews == "quick" else preview.SHEETS
                files["previews"] = preview.render_sheets(a.name, style, pdir, sheets)
                bad = {k: v for k, v in files["previews"].items() if str(v).startswith("ERROR")}
                if bad:
                    entry["preview_error"] = bad
                if clips and previews != "quick":
                    files["filmstrips"] = {}
                    for c in a.clips:
                        fp = os.path.join(pdir, f"clip_{c['clip']}.png")
                        try:
                            files["filmstrips"][c["clip"]] = preview.filmstrip(a.name, c["clip"], style, fp)
                        except Exception as e:
                            files["filmstrips"][c["clip"]] = f"ERROR {type(e).__name__}: {e}"
                    # every animated asset also gets a video per clip (real speed, looped)
                    files["videos"] = {}
                    for c in a.clips:
                        fp = os.path.join(pdir, f"clip_{c['clip']}.mp4")
                        try:
                            files["videos"][c["clip"]] = preview.clip_video(a.name, c["clip"], style, fp)
                        except Exception as e:
                            files["videos"][c["clip"]] = f"ERROR {type(e).__name__}: {e}"
                            entry.setdefault("warnings", []).append(f"clip video '{c['clip']}' failed: {e}")
            entry["files"] = files
        if previews and len(built) > 1:
            try:
                stem = os.path.splitext(os.path.basename(path))[0]
                out["set_sheet"] = preview.set_sheet(built, style, os.path.join(paths["sets"], f"{stem}.png"))
            except Exception as e:
                out["set_sheet_error"] = f"{type(e).__name__}: {e}"
    except Exception as e:
        out["error"] = f"{type(e).__name__}: {e}"
        out["traceback"] = traceback.format_exc(limit=8)
    finally:
        _restore_state(state)
    if save and bpy.data.filepath:
        bpy.ops.wm.save_mainfile()
        out["saved"] = bpy.data.filepath
    out["ok"] = not out.get("error") and all(not e.get("build_error") and not e.get("errors") for e in out["assets"])
    out["finished"] = datetime.datetime.now().isoformat(timespec="seconds")
    return out


def validate(asset_name, project_dir, export=True):
    style = _style_for(project_dir)
    return check.validate(asset_name, style, export=export)


def render_previews(asset_name, project_dir, sheets=None):
    """Re-render an asset's preview sheets (all six, or a list of names from
    preview.SHEETS) into lowpoly/assets/<asset>/previews/."""
    style = _style_for(project_dir)
    d = os.path.join(exporter.asset_dir(style, asset_name), "previews")
    return preview.render_sheets(asset_name, style, d, sheets or preview.SHEETS)


def export_asset(asset_name, project_dir):
    """Re-write <asset>.glb and <asset>.blend, e.g. after a hand edit."""
    style = _style_for(project_dir)
    d = exporter.asset_dir(style, asset_name)
    coll = bpy.data.collections[asset_name]
    glb = check.export_dry_run(coll, os.path.join(d, f"{asset_name}.glb"))
    blend = exporter.write_blend(asset_name, style, os.path.join(d, f"{asset_name}.blend"))
    return {"glb": glb, "blend": blend}


def preview_clip(asset_name, clip, project_dir, frames=8):
    style = _style_for(project_dir)
    d = os.path.join(exporter.asset_dir(style, asset_name), "previews")
    return preview.filmstrip(asset_name, clip, style, os.path.join(d, f"clip_{clip}.png"), frames=frames)


def preview_video(asset_name, clip, project_dir):
    """Render <asset>/previews/clip_<clip>.mp4 (3/4 game view, real speed,
    looped twice). run_build already does this on final passes."""
    style = _style_for(project_dir)
    d = os.path.join(exporter.asset_dir(style, asset_name), "previews")
    return preview.clip_video(asset_name, clip, style, os.path.join(d, f"clip_{clip}.mp4"))


def preview_set(asset_names, project_dir, out_name="set"):
    style = _style_for(project_dir)
    return preview.set_sheet(asset_names, style, os.path.join(style.dir, "sets", f"{out_name}.png"))


def remove_asset(asset_name):
    """Delete one generated asset (its collection, objects, mesh, rig and
    clips). Only works on assets this kit made. Ask the user first."""
    c = bpy.data.collections.get(asset_name)
    if c is None or not c.get("lowpoly_asset"):
        raise BuildError(f"'{asset_name}' is not an asset made by lowpoly_kit")
    parents = [p for p in bpy.data.collections if c.name in p.children]
    Asset._remove_asset(c)
    # prune the category / top collections the kit made, once they are empty
    for p in parents:
        grand = [g for g in bpy.data.collections if p.name in g.children]
        if not p.children and not p.objects and p.name.startswith("assets"):
            bpy.data.collections.remove(p)
            for g in grand:
                if g.name == "assets" and not g.children and not g.objects:
                    bpy.data.collections.remove(g)
    return {"removed": asset_name}


def list_assets():
    """Generated assets in this file: name, category, tris, clips, slot."""
    res = []
    top = bpy.data.collections.get("assets")
    if not top:
        return res
    for c in top.children_recursive:
        if not c.get("lowpoly_asset"):
            continue
        ob = bpy.data.objects.get(c["lowpoly_asset"])
        rig = bpy.data.objects.get(c["lowpoly_asset"] + "_rig")
        root = rig or ob
        res.append({"asset": c.name, "category": c.get("lowpoly_category"),
                    "tris": sum(len(p.vertices) - 2 for p in ob.data.polygons) if ob else None,
                    "clips": list(root.get("lowpoly_clips", [])) if root else [],
                    "build_script": root.get("lowpoly_build_script") if root else None,
                    "slot": [round(v, 2) for v in c.instance_offset]})
    return res


def _style_for(project_dir):
    if not project_dir:
        raise BuildError("Pass project_dir (the folder that contains lowpoly/).")
    return Style(ensure_project(os.path.join(os.path.abspath(project_dir), "lowpoly"))["style"])
