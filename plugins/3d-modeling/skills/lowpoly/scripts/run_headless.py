"""File mode: build into a .blend on disk with background Blender.

Use when the Blender MCP live session is not available (Blender closed, MCP
not connected) or the user names a .blend file that is not open.

    "<blender>" -b <file.blend> -P <skill>/scripts/run_headless.py -- <build.py> [--only a,b] [--quick | --no-previews] [--no-export] [--force]

The .blend is saved after the build. If the file does not exist yet, start
Blender with --factory-startup and pass --save-as <file.blend> instead of the
file argument:

    "<blender>" -b --factory-startup -P <skill>/scripts/run_headless.py -- <build.py> --save-as <new.blend>

Prints one line 'LOWPOLY_RESULT <json>' with the same dict run_build returns.
"""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy  # noqa: E402

import lowpoly_kit as lp  # noqa: E402


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    if not argv:
        print("usage: ... -- <build.py> [--only a,b] [--quick | --no-previews] [--no-export] [--force] [--save-as file.blend]")
        sys.exit(2)
    build = argv[0]
    only = None
    save_as = None
    if "--only" in argv:
        only = argv[argv.index("--only") + 1].split(",")
    if "--save-as" in argv:
        save_as = os.path.abspath(argv[argv.index("--save-as") + 1])
    previews = False if "--no-previews" in argv else ("quick" if "--quick" in argv else True)
    res = lp.run_build(build, only=only, previews=previews, export="--no-export" not in argv,
                       replace="force" if "--force" in argv else "unchanged")
    if save_as:
        bpy.ops.wm.save_as_mainfile(filepath=save_as)
        res["saved"] = save_as
    elif bpy.data.filepath:
        bpy.ops.wm.save_mainfile()
        res["saved"] = bpy.data.filepath
    print("LOWPOLY_RESULT " + json.dumps(res, default=str))


main()
