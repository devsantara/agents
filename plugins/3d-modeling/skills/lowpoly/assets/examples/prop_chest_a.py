"""Treasure chest A: interactive prop with a hinged lid, open/close clips.

Brief
- What: loot chest the player opens. Seen at 3-8 m from the game camera.
- Size: 0.8 x 0.5 m footprint, 0.62 m tall closed. Budget 'medium_prop'.
- Pivot: bottom center. The lid turns on its own bone at the back hinge.
- Clips: open (one-shot, anticipation -> overshoot -> settle), close,
  open_idle_loop (glow breathing while open). Moving parts are bones, not
  separate objects, so it stays one mesh / one material slot (+ glow).
- Identity traits pushed: barrel lid, iron straps, oversized gold lock.
  Coins and a glow sheet inside show only when it is open.
"""

from lowpoly_kit import wave

ASSET = dict(name="prop_chest_a", category="prop", budget="medium_prop",
             description="Wooden treasure chest, hinged lid, open/close clips")

W, D, H = 0.8, 0.5, 0.4      # body
HINGE = (0, D / 2, H)        # back top edge


def build(a):
    body = a.box("body", (W, D, H), color="wood", chamfer=True)
    body.paint_where(lambda c, n: n.z > 0.9, "bark_dark")          # inside floor reads as shadow
    for x in (-0.26, 0.26):
        a.box(f"strap_{x:+.2f}", (0.06, D + 0.02, H + 0.01), at=(x, 0, -0.005), color="iron_dark").to("root")
    a.box("lock_plate", (0.12, 0.03, 0.13), at=(0, -D / 2 - 0.005, H - 0.15), color="gold", chamfer=0.01).to("root")
    body.to("root")

    # barrel lid: arch profile drawn in Y/Z, extruded along X
    arch = [(-D / 2, 0), (D / 2, 0), (D / 2, 0.08), (D * 0.33, 0.17), (0, 0.21), (-D * 0.33, 0.17), (-D / 2, 0.08)]
    lid = a.prism("lid", [(y, z) for y, z in arch], depth=W, rot=(0, 0, 90), at=(0, 0, H), color="wood", chamfer=0.012)
    lid.to("lid")
    for x in (-0.26, 0.26):
        band = a.prism(f"lid_strap_{x:+.2f}", [(y * 1.03, z * 1.05 - 0.002) for y, z in arch], depth=0.06,
                       rot=(0, 0, 90), at=(x, 0, H), color="iron_dark")
        band.to("lid")
    a.box("hasp", (0.08, 0.03, 0.1), at=(0, -D / 2 - 0.012, H - 0.04), color="gold", chamfer=0.008).to("lid")

    # loot inside (seen only when open): one faceted pile + two loose coins
    # reads as treasure for far fewer triangles than many small coins
    a.blob("coin_pile", (0.46, 0.28, 0.14), at=(0, 0, H), color="gold", subdiv=0, jitter=0.1,
           flatten_bottom=1.0).to("root")
    for i, (x, y, tilt) in enumerate([(-0.29, 0.1, 12), (0.27, -0.12, -8)]):
        a.cylinder(f"coin_{i}", radius=0.05, height=0.02, sides=6, at=(x, y, H), rot=(tilt, 0, 0),
                   color="gold").to("root")
    # sheets are drawn in X/Z facing -Y; rot X -90 lays it flat, facing up
    a.sheet("glow", [(-0.24, -0.12), (0.24, -0.14), (0.26, 0.13), (-0.22, 0.12)], at=(0, 0, H + 0.003),
            rot=(-90, 0, 0), color="glow").to("root")

    a.bone("root", (0, 0, 0), (0, 0, 0.3))
    a.bone("lid", HINGE, (0, D / 2, H + 0.25), parent="root")

    # positive X tips an up-pointing bone forward; the lid opens backward,
    # so opening is negative X about the hinge
    closed = {"lid": {"rot": (0, 0, 0)}}
    a.clip("open", {
        0: closed,
        4: {"lid": {"rot": (-3, 0, 0)}},      # anticipation: a small hitch before it swings
        12: {"lid": {"rot": (-112, 0, 0)}},   # overshoot
        17: {"lid": {"rot": (-96, 0, 0)}},
        22: {"lid": {"rot": (-102, 0, 0)}},   # settle
    }, primary=True)
    a.clip("close", {
        0: {"lid": {"rot": (-102, 0, 0)}},
        5: {"lid": {"rot": (-108, 0, 0)}},
        12: closed,                           # slams shut (never past: it would cut into the body)
        15: {"lid": {"rot": (-4, 0, 0)}},     # bounces up
        18: closed,
    })
    a.cycle("open_idle", frames=48, pose=lambda t: {"lid": {"rot": (-102 + 1.5 * wave(t), 0, 0)}})
    a.collision_box((W + 0.04, D + 0.04, H + 0.22))
