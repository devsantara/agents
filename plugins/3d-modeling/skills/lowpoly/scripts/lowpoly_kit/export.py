"""Deliverable files per asset, in lowpoly/assets/<asset>/:

  <asset>.glb    the game file: one mesh per asset (plus rig, collision
                 '-colonly' meshes, sockets as empties), pivot at the origin
                 (collection Instance Offset), every clip as a glTF animation
                 (NLA tracks), palette texture embedded.
  <asset>.blend  the source: only this asset, moved to the origin, palette
                 image packed, primary clip active and the timeline set to it.

The .glb is written by check.export_dry_run (it reads the file back for the
engine-side numbers). The .blend is written by a separate background Blender
(standalone.py) from a library dump of the asset's collection, so the user's
open scene is never moved, saved or changed.
"""

import json
import os
import subprocess
import tempfile

import bpy

STANDALONE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "standalone.py")


def asset_dir(style, asset_name):
    return os.path.join(style.dir, "assets", asset_name)


def write_blend(asset_name, style, path, timeout=240):
    coll = bpy.data.collections[asset_name]
    rig = bpy.data.objects.get(f"{asset_name}_rig")
    act = rig.animation_data.action if rig and rig.animation_data else None
    info = {
        "collection": coll.name,
        "offset": list(coll.instance_offset),
        "fps": int(style.get("fps", 24)),
        "frames": [int(act.frame_start), int(act.frame_end)] if act else None,
    }
    fd, tmp = tempfile.mkstemp(suffix=".blend")
    os.close(fd)
    try:
        bpy.data.libraries.write(tmp, {coll}, path_remap="ABSOLUTE", fake_user=False, compress=False)
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        cmd = [bpy.app.binary_path, "-b", "--factory-startup", "--python", STANDALONE, "--",
               tmp, os.path.abspath(path), json.dumps(info)]
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
        lines = [ln for ln in p.stdout.splitlines() if ln.startswith("LOWPOLY_STANDALONE ")]
        if not lines:
            tail = (p.stderr or p.stdout or "").strip()[-600:]
            return {"error": f"standalone save failed (exit {p.returncode}): {tail}"}
        return json.loads(lines[-1][len("LOWPOLY_STANDALONE "):])
    except Exception as e:
        return {"error": f"{type(e).__name__}: {e}"}
    finally:
        try:
            os.remove(tmp)
        except OSError:
            pass
