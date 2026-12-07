"""<Asset title>: <one line>.

Game art notes (research first: web search of asset stores and games + scripts/refs.py -> refs/refs.png)
- Archetype: <3-5 traits the game references agree on, read at 20 m, and how
  far they push them, e.g. "bushy beard and moustache 1.4x", "apples 2x real size">
- Games drop / add: <real clutter they leave out; silhouettes and accents they exaggerate>
- Supporting details: <the small pieces the references use: tufts and rocks at
  the base, stones along the path, pouches, patches, fruit>
- Parts (separate geometry, how many, proportions): <...>
- Colors -> palette names: <...>
- References followed (G#, W#) and their face counts: <...>
- Real world (function only): <1-2 lines>

Brief
- What: <object and its role in the game; who interacts with it>
- Seen: <camera and distance, e.g. 3/4 game camera at 5-15 m>; instances: <one / few / many>
- Size: <meters>. Budget class '<class>' (<min>-<max> tris), aiming for <n>.
- Pivot: <base / tile / grip / socket / center: where exactly>
- Rig and clips: <none | bones and clips with lengths>
- Collision: <box / cylinder / hull / capsule hint / none>
- Archetype traits pushed: <from the notes, +10-30% (characters more)>
"""

from lowpoly_kit import cwave, ease, lerp, loop_noise, pulse, wave  # noqa: F401

ASSET = dict(
    name="prop_example_a",      # <prefix>_<object>_<variant>, lowercase
    category="prop",            # env tile bldg prop tool acc char crea
    budget="medium_prop",       # a class from style.json budgets
    description="",
)


def build(a):
    # 1. primary mass
    # body = a.box("body", (0.8, 0.5, 0.4), color="wood", chamfer=True)

    # 2. secondary forms, glued on (overlapping shells)

    # 3. detail ladder (recipes.md): real edges first (shell, strap, hand, boot,
    #    offset pieces), then accents, then one or two wear/story details;
    #    paint only what is flat in reality: part.paint_where(lambda c, n: ..., "accent")

    # 4. imperfection: part.lean(...), part.jitter(...)

    # 5. rig (only if something moves): bones, then bind every part with .to(bone)
    # a.bone("root", (0, 0, 0), (0, 0, 0.3))

    # 6. clips: a.cycle("idle", frames, pose_fn) / a.clip("open", {frame: pose})

    # 7. collision: a.collision_box(...) / collision_cylinder / collision_hull / capsule_hint
    pass
