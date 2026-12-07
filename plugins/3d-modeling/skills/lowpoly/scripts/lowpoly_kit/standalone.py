"""Run by export.write_blend in a fresh background Blender:

    blender -b --factory-startup --python standalone.py -- <library.blend> <out.blend> <info json>

Appends the asset's collection from the library dump into an empty scene,
moves it to the origin (the collection's Instance Offset is the pivot), packs
the palette image, sets the timeline to the primary clip and saves. Prints
'LOWPOLY_STANDALONE <json>'.
"""

import json
import os
import sys

import bpy
from mathutils import Vector


def main():
    argv = sys.argv[sys.argv.index("--") + 1:]
    lib, out, info = argv[0], argv[1], json.loads(argv[2])
    for ob in list(bpy.data.objects):
        bpy.data.objects.remove(ob, do_unlink=True)
    for coll in (bpy.data.meshes, bpy.data.cameras, bpy.data.lights, bpy.data.materials):
        for d in list(coll):
            if d.users == 0:
                coll.remove(d)
    for c in list(bpy.data.collections):
        bpy.data.collections.remove(c)

    with bpy.data.libraries.load(lib, link=False) as (src, dst):
        dst.collections = [info["collection"]]
    coll = dst.collections[0]
    sc = bpy.context.scene
    sc.name = info["collection"]
    sc.collection.children.link(coll)
    off = Vector(info["offset"])
    for ob in coll.all_objects:
        if ob.parent is None:
            ob.location = ob.location - off
    coll.instance_offset = (0, 0, 0)
    sc.render.fps = info["fps"]
    if info.get("frames"):
        sc.frame_start, sc.frame_end = info["frames"]
        sc.frame_current = info["frames"][0]
    try:
        bpy.ops.file.pack_all()
    except Exception:
        pass
    for lib_ in list(bpy.data.libraries):
        bpy.data.libraries.remove(lib_)
    bpy.ops.wm.save_as_mainfile(filepath=out, compress=True, relative_remap=False)
    tris = sum(len(p.vertices) - 2 for ob in coll.all_objects if ob.type == "MESH"
               and not ob.get("lowpoly_collision") for p in ob.data.polygons)
    print("LOWPOLY_STANDALONE " + json.dumps({
        "path": out, "file_kb": round(os.path.getsize(out) / 1024, 1),
        "objects": sorted(o.name for o in coll.all_objects), "tris": tris,
        "packed_images": [i.name for i in bpy.data.images if i.packed_file],
    }))


main()
