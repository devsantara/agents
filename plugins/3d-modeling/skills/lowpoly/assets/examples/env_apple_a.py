"""Apple tree A: orchard / village apple tree, dense round crown with fruit, gentle wind.

Game art notes (research, SKILL.md step 1)
- How games show it (game asset packs and stylized orchards): a short, slightly
  crooked trunk with a visible root flare, a low fork into 3-4 limbs, and a
  dense round-to-wide crown of many overlapping leaf clumps, lit dark at the
  bottom and bright on top. The fruit is what says "apple tree": oversized red
  apples dotted over the crown surface and a few windfalls in the grass. Games
  drop blossom, leaf shapes and the props real orchards use; they keep the
  red-on-green contrast.
- Defining features, pushed: crown 1.1x as wide as the tree is tall and low
  (base at 40% of the height); apples 2x real size so they read at game
  distance; trunk short and thick (fork at 35-40% of the height).
- Parts: trunk with 5 rounded root lobes grown from it (one piece), 4 limbs
  with 2 forks each, crown of 18 clumps + hanging underside clumps + core, 12
  apples with stems and leaves, 3 windfalls, tufts, a mossy stone, mushrooms.
- Colors: bark / bark_dark (root shadow below the soil), leaf_dark / leaf /
  leaf_light (canopy shading), red apples and mushroom caps, cream, grass
  tufts, stone tones. 12 colors: details reuse colors already on the tree.
- Real world (function only): apple trees are 3-6 m in orchards, pruned into
  an open vase on a short trunk.

Brief
- What: village / orchard tree, set dressing with collision. A few to a dozen
  instances; the same build works without apples for a plain broadleaf.
- Seen: 3/4 game camera at 10-25 m. Size ~5 m tall, crown ~5.2 m wide.
- Budget 'tree' (300-3500): ~3,000 tris, spent on crown clumps, fruit and base details.
- Pivot base (trunk center on the ground; roots sink 16 cm).
- Rig: root, trunk_1, one bone per limb (its clumps and apples ride on it).
  wind_loop 5 s: trunk sways, limbs rustle out of phase, 0.15-0.3 m at the edge.
- Collision: cylinder around the trunk (the crown is walk-under).
"""

from lowpoly_kit import loop_noise, wave

ASSET = dict(
    name="env_apple_a",
    category="env",
    budget="tree",
    description="Apple tree: dense round crown with red apples, root flare, wind_loop",
)


def build(a):
    rng = a.rng("layout")

    # trunk and roots: one shell, roots swell out of it and dive into the soil
    trunk = a.trunk("trunk", height=2.1, radius=0.32, top_radius=0.21, roots=5, bend=(0.12, 0.05))
    trunk.to_chain(["root", "trunk_1"])
    a.bone("root", (0, 0, 0), (0, 0, 0.4))
    a.bone("trunk_1", (0, 0, 0.4), tuple(trunk.top), parent="root")

    # limbs: crooked, forked, starting inside the trunk top; tips carry clumps
    limbs = {
        "limb_l": ((0.05, 0.0, 1.9), (1.0, -0.2, 0.9), 1.6),
        "limb_r": ((0.05, 0.05, 2.0), (-1.0, 0.3, 0.8), 1.5),
        "limb_b": ((0.08, 0.1, 2.1), (0.1, 1.0, 1.0), 1.3),
        "limb_t": ((0.1, 0.05, 2.15), (0.1, -0.2, 1.0), 1.3),
    }
    tips, anchors = [], {}
    for bone, (start, direction, length) in limbs.items():
        b = a.branch(bone, start, direction, length, 0.15, forks=2, segments=4, bend=0.25)
        b.to(bone)
        tips += b.tips
        anchors[bone] = b.tips[0]
        a.bone(bone, start, tuple(b.tips[0]), parent="trunk_1")

    # dense crown: clumps on the first branch tips, the rest spread over the
    # crown, shaded dark -> light; each clump rides the nearest limb
    crown = a.canopy("crown", center=(0.15, 0.1, 3.55), size=(5.0, 4.4, 3.4), clumps=18, tips=tips[:6],
                     bones=anchors, low=-0.35)

    # apples: on the outside of the clumps, mostly on the sides and lower half
    # (where the player looks), oversized so they read at game distance
    n = 0
    for clump in crown[:-1]:
        if n >= 12 or rng.random() < 0.35:
            continue
        lo, hi = clump.bounds()
        c = clump.center
        for _ in range(rng.choice((1, 1, 2))):
            v = max(clump.bm.verts, key=lambda v: (v.co - c).normalized().dot(
                (c - a.part("crown_core").center).normalized()) + rng.uniform(-0.6, 0.6) - 0.4 * (v.co.z > c.z))
            p = c + (v.co - c) * 0.97   # stem tucked into the clump: never floating
            a.fruit(f"apple_{n:02d}", at=(p.x, p.y, p.z + 0.05), size=0.24, color="red",
                    rot=(0, 0, rng.uniform(0, 360))).to(clump.bone)
            n += 1

    # supporting details at the base, each a small model with two tones:
    # windfalls lying on their side, tufts, a mossy stone, a mushroom group
    for i, (x, y) in enumerate(((0.75, -0.55), (-0.6, -0.8), (0.95, 0.35))):
        a.fruit(f"windfall_{i}", at=(x, y, 0.08), size=0.21, color="red", leaf=None,
                rot=(rng.uniform(80, 110), 0, rng.uniform(0, 360))).to("root").drop(sink=0.01)
    for i, (x, y) in enumerate(((0.55, -0.35), (-0.45, -0.5), (0.2, 0.6), (-0.7, 0.3))):
        a.tuft(f"tuft_{i}", at=(x, y, 0.0), height=0.24, color="grass_dark").to("root")
    a.stone("stone", (0.36, 0.28, 0.22), at=(-0.85, 0.45, 0.0), rot=(0, 0, 25), moss="leaf_dark").to("root")
    a.part("stone_moss").to("root")
    for i, (x, y, s) in enumerate(((-0.55, 0.78, 0.22), (-0.36, 0.9, 0.15))):   # oversized, like the apples
        # red cap, cream spots: reuses the apple red and the stem cream (12-color limit)
        a.mushroom(f"mushroom_{i}", at=(x, y, 0.0), size=s, cap="red", spots="cream").to("root")

    def wind(t):
        # integer frequencies only (seamless loop); limbs rustle out of phase
        pose = {"trunk_1": {"rot": (0.6 * wave(t), 0.3 * wave(t, 1, 0.25), 0)}}
        for i, bone in enumerate(limbs):
            pose[bone] = {"rot": (1.2 * wave(t, 1, -0.1 - 0.04 * i) + 1.2 * loop_noise(t, 11 + i),
                                  1.0 * loop_noise(t, 21 + i), 0)}
        return pose

    a.cycle("wind_loop", frames=120, pose=wind)
    a.collision_cylinder(radius=0.45, height=2.2)
