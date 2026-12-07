"""Pine tree A: medium, stacked paper tiers with drooping skirts, gentle wind idle.

Game art notes (stylized forest packs and the style reference's pines)
- Archetype: tall stepped spire of 6-7 tiers, each tier a steep skirt that
  droops at the rim, ragged and turned so no seams stack; a bare trunk foot
  with roots under the lowest tier. Lit dark under each tier; the value
  steps lighter toward the sunlit top (whole tiers, never a thin painted
  band where a tier peeks out under the next: that reads as a seam).
- Supporting details: two-tone cones hanging just under the tier rims
  (outside the skirt below, so they read), two-tone grass tufts and a lit
  stone with a moss patch at the foot.

Brief
- What: conifer for forest dressing (the tower diorama's pine). Instanced
  many times, seen from a 3/4 game camera at 10-30 m.
- Size: ~4.6 m tall, crown ~2 m wide. Budget class 'tree' (300-3500 tris),
  ~1,100: forests need many.
- Pivot: trunk base on the ground (z=0); roots sink 12 cm so it never floats
  on a slope.
- Motion: wind_loop, 4 s; upper tiers lag the trunk (overlapping action).
- Archetype traits pushed: tall stepped spire, steep drooping skirts with
  ragged rims, trunk foot with roots showing under the lowest tier.
"""

import math

from lowpoly_kit import wave

ASSET = dict(
    name="env_pine_a",
    category="env",
    budget="tree",
    description="Medium pine, 7 drooping ragged tiers, roots, cones, wind idle",
)


def build(a):
    a.trunk("trunk", height=2.0, radius=0.16, top_radius=0.08, roots=4, root_depth=0.12,
            bend=(0.03, -0.02)).to_chain(["root", "trunk_1"])

    tiers = 7
    tier_bone = ["trunk_1", "trunk_1", "trunk_2", "trunk_2", "trunk_2", "top", "top"]
    rng = a.rng("pine")
    for i in range(tiers):
        f = i / (tiers - 1)
        r = 1.0 - 0.68 * f                  # skirts shrink upward
        h = 1.0 - 0.25 * f                  # steep: height > radius, unlike a mushroom cap
        # skirt that droops at the rim: base ring, a shoulder ring, the tip
        tier = a.lathe(f"tier_{i}", [(r, 0.0), (0.6 * r, 0.42 * h), (0.0, h)], sides="large",
                       at=(0.03 * f + rng.uniform(-0.03, 0.03), -0.02 * f + rng.uniform(-0.03, 0.03), 0.8 + i * 0.47),
                       rot=(0, 0, 17 * i), color="leaf")
        for v in tier.bm.verts:             # ragged, hand-cut rim
            if abs(v.co.z - (0.8 + i * 0.47)) < 1e-4:
                v.co.z += rng.uniform(-0.07, 0.03)
                v.co.x += rng.uniform(-0.05, 0.05)
                v.co.y += rng.uniform(-0.05, 0.05)
        if i >= 5:                          # sunlit top: whole tiers one step lighter
            tier.paint_where(lambda c, n: True, "leaf_light")
        tier.paint_where(lambda c, n: n.z < -0.3, "leaf_dark")     # dark underside reads as depth
        tier.to(tier_bone[i])
        if i in (1, 2, 3, 4):               # cones hanging just under the tier rim
            for k in range(1 if i == 4 else 2):
                ang = rng.uniform(0, 2 * math.pi) if k == 0 else ang + rng.uniform(2.0, 4.2)
                x, y = 0.88 * r * math.cos(ang), 0.88 * r * math.sin(ang)
                cone = a.lathe(f"cone_{i}_{k}", [(0.0, -0.2), (0.05, -0.16), (0.066, -0.095), (0.05, -0.035),
                                                 (0.0, 0.0)], sides=6,
                               at=(x, y, 0.8 + i * 0.47 - 0.02), rot=(rng.uniform(-12, 12), rng.uniform(-12, 12), 0),
                               color="wood")
                cone.paint_where(lambda c, n: n.z < -0.25, "bark")     # scales darker underneath
                cone.drop(onto=tier, up=True, sink=0.02)    # stem tucked into the tier above
                cone.to(tier_bone[i])

    # supporting details at the foot
    a.stone("rock", (0.34, 0.26, 0.2), at=(0.42, -0.3, 0.0), moss="leaf_dark").to("root")
    a.part("rock_moss").to("root")
    for i, (x, y) in enumerate(((-0.32, -0.28), (0.25, 0.35), (-0.15, 0.4))):
        a.tuft(f"tuft_{i}", at=(x, y, 0.0), height=0.22, color="grass_dark").to("root")

    # rig: root stays planted, three bones bend up the tree
    a.bone("root", (0, 0, 0), (0, 0, 0.4))
    a.bone("trunk_1", (0, 0, 0.4), (0, 0, 1.8), parent="root")
    a.bone("trunk_2", (0, 0, 1.8), (0.01, 0, 2.9), parent="trunk_1")
    a.bone("top", (0.01, 0, 2.9), (0.025, 0, 4.6), parent="trunk_2")

    def wind(t):
        # integer frequencies only, so the 4 s loop is seamless; each bone
        # lags the one below (negative phase) and swings a little more
        # gentle: ~0.25 m at the tip of a 4.4 m tree (check motion_range_m)
        gust = 0.35 * wave(t, 2, 0.1)
        return {
            "trunk_1": {"rot": (0.6 * wave(t) + 0.4 * gust, 0.35 * wave(t, 1, 0.25), 0)},
            "trunk_2": {"rot": (1.0 * wave(t, 1, -0.07) + 0.6 * gust, 0.55 * wave(t, 1, 0.18), 0)},
            "top": {"rot": (1.6 * wave(t, 1, -0.14) + gust, 0.85 * wave(t, 1, 0.11), 0)},
        }

    a.cycle("wind_loop", frames=96, pose=wind)
    a.collision_cylinder(radius=0.18, height=2.0)
