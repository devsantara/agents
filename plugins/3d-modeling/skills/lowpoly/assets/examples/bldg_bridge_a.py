"""Wooden footbridge A: arched plank footbridge over a stream.

Game art notes (refs: lowpoly/assets/bldg_bridge_a/refs/refs.png)
- Archetype: a hump-backed arch (the side profile is the read at 20 m),
  individual planks laid across with visible gaps, chunky posts with a
  continuous handrail following the arch, taller end posts with caps.
  Pushed: rise 0.62 m over 6 m (about 1.4x a real footbridge), planks and
  posts 1.5x real thickness, end posts tall and capped.
- Games drop: nails, metal brackets, real-world safety mesh and kick boards,
  plank wear decals. Games add: exaggerated arch, uneven plank ends, rope
  lashing on end posts, a lantern, stones piled at the feet.
- Supporting details: stones piled around the end post feet, flat step
  stones at both ends, grass tufts and flowers at the four corners, a mossy
  stone, a mushroom pair at a post foot, iron bolts at the joints, rope
  lashing on the end posts, a hanging lantern (the one warm accent).
- Parts: 22-24 planks (0.24 m across, 1.3 m long, 7 cm thick) on two arched
  stringers; crossbeams under each post pair; 5 posts per side (end posts
  0.16 m, inner 0.11 m), arched top rail at 0.9 m above the deck, one
  diagonal brace per bay leaning toward the middle (truss read, G10);
  end-post caps (pyramid on a plate), rope rings, iron bolts.
- Colors -> palette: plank tops wood_light, plank sides/posts wood,
  stringers and crossbeams bark (undersides bark_dark), rope straw, bolts
  iron_dark, stones stone / stone_light, lantern iron_dark + glow,
  tufts grass_dark, flowers rose/yellow, mushrooms red.
- References followed: G7 arched bridge (1.4k faces), G10 truss rails
  (1.5k), G2 chunky posts (924), W16 end posts with rope (sketchfab),
  W13/W14 rope-lashing language. Ours ~2.5k tris: in line with G3/G4.
- Real world: deck about 1.2-1.5 m wide, handrail 0.9-1.1 m, posts bolted
  to the stringers/crossbeams; the deck ends rest on the banks.

Brief
- What: walkable footbridge spanning a 2-4 m stream or ditch; the player
  walks over it. Hero piece of a village/forest map.
- Seen: 3/4 game camera at 8-20 m; instances: a few per map.
- Size: 7.3 x 2.0 m footprint, deck span 6 m (3 grid cells), 1.4 m tall.
  Budget class 'building' (500-3000 tris), aiming for ~2,400.
- Pivot: base, centre of the span at bank level (z = 0 = the banks the
  deck ends rest on). Spans along X; front (-Y) shows the arch profile.
- Rig and clips: none (static). The lantern could get an engine-side flicker.
- Collision: 6 deck boxes following the arch + 6 rail boxes per side.
- Archetype traits pushed: arch rise, chunky posts/planks, capped end posts.
"""

import math

ASSET = dict(
    name="bldg_bridge_a",
    category="bldg",
    budget="building",
    description="Arched wooden plank footbridge with handrails, stone footings, lantern",
)

HALF = 3.0          # half span of the deck (m)
RISE = 0.62         # arch rise at the centre
END_Z = 0.16        # deck top at the ends (resting on the banks)
PLANK_T = 0.07
PLANK_L = 1.30
STR_Y, STR_W, STR_H = 0.52, 0.13, 0.16
POST_Y = 0.73
RAIL_H = 0.9
XP = [-2.85, -1.45, 0.0, 1.45, 2.85]   # post stations


def deck(x):
    return END_Z + RISE * (1 - (x / HALF) ** 2)


def slope_deg(x):
    """Y rotation that lays +X along the deck (positive Y tips +X down)."""
    return math.degrees(math.atan(2 * RISE * x / HALF ** 2))


def beam(a, name, x0, x1, y, zc, w, h, n, color):
    """Bent beam with vertical cross-sections along the arch: every face planar."""
    verts, faces = [], []
    for i in range(n + 1):
        x = x0 + (x1 - x0) * i / n
        z = zc(x)
        verts += [(x, y - w / 2, z - h / 2), (x, y + w / 2, z - h / 2),
                  (x, y + w / 2, z + h / 2), (x, y - w / 2, z + h / 2)]
    for i in range(n):
        for k in range(4):
            k1 = (k + 1) % 4
            faces.append((i * 4 + k, i * 4 + k1, (i + 1) * 4 + k1, (i + 1) * 4 + k))
    faces.append((3, 2, 1, 0))
    m = n * 4
    faces.append((m, m + 1, m + 2, m + 3))
    return a.mesh(name, verts, faces, color=color)


def build(a):
    rng = a.rng("planks")

    # ---- deck planks, spaced by arc length -----------------------------
    xs = [-HALF + 2 * HALF * i / 400 for i in range(401)]
    s = [0.0]
    for i in range(1, len(xs)):
        s.append(s[-1] + math.hypot(xs[i] - xs[i - 1], deck(xs[i]) - deck(xs[i - 1])))
    total = s[-1]
    n = round(total / 0.27)
    pitch = total / n

    def x_at(target):
        for i in range(1, len(s)):
            if s[i] >= target:
                t = (target - s[i - 1]) / (s[i] - s[i - 1])
                return xs[i - 1] + t * (xs[i] - xs[i - 1])
        return xs[-1]

    for k in range(n):
        x = x_at((k + 0.5) * pitch)
        ln = PLANK_L + rng.uniform(-0.05, 0.06)
        p = a.box(f"plank_{k:02d}", (pitch - 0.028, ln, PLANK_T),
                  at=(x, rng.uniform(-0.03, 0.03), deck(x) - PLANK_T / 2 + rng.uniform(-0.006, 0.006)),
                  rot=(rng.uniform(-1.2, 1.2), slope_deg(x), rng.uniform(-2.0, 2.0)),
                  color="wood", origin="center")
        top = "wood" if rng.random() < 0.18 else "wood_light"
        p.paint_where(lambda c, nn: nn.z > 0.6, top)

    # ---- stringers and crossbeams ------------------------------------
    for side, y in (("l", -STR_Y), ("r", STR_Y)):
        st = beam(a, f"stringer_{side}", -HALF - 0.22, HALF + 0.22, y,
                  lambda x: deck(x) - PLANK_T - STR_H / 2 + 0.005, STR_W, STR_H, 14, "bark")
        st.paint_where(lambda c, nn: nn.z < -0.5, "bark_dark")
    for i, x in enumerate(XP):
        z = deck(x) - PLANK_T - STR_H - 0.05
        cb = a.box(f"crossbeam_{i}", (0.13, 2 * POST_Y + 0.26, 0.12), at=(x, 0, z),
                   rot=(0, slope_deg(x), 0), color="bark", origin="center")
        cb.paint_where(lambda c, nn: nn.z < -0.5, "bark_dark")

    # ---- posts, rails, braces -----------------------------------------
    posts = {}
    for side, sy in (("f", -1), ("b", 1)):
        y = sy * POST_Y
        for i, x in enumerate(XP):
            end = i in (0, len(XP) - 1)
            bottom = deck(x) - PLANK_T - STR_H - 0.09   # ends inside the crossbeam it bears on (never flush with it)
            if end:
                top = deck(x) + RAIL_H + 0.24
                w = 0.16
                post = a.box(f"post_{side}{i}", (w, w, top + 0.12), at=(x, y, -0.12),
                             color="bark", chamfer=True)
                a.box(f"cap_plate_{side}{i}", (0.2, 0.2, 0.045), at=(x, y, top), color="wood_light")
                a.cone(f"cap_{side}{i}", 0.14, 0.11, sides=4, offset=math.pi / 4, at=(x, y, top + 0.045),
                       color="bark_dark")
                for j, dz in enumerate((-0.13, -0.075)):
                    a.cylinder(f"rope_{side}{i}_{j}", 0.122, 0.04, sides=6, at=(x, y, top + dz),
                               color="straw", caps=(False, False))
            else:
                top = deck(x) + RAIL_H
                post = a.box(f"post_{side}{i}", (0.11, 0.11, top - bottom), at=(x, y, bottom), color="wood")
            posts[side, i] = post
            # bolts: through the crossbeam and under the rail, on the outer face
            a.box(f"bolt_{side}{i}", (0.05, 0.03, 0.05), at=(x, y + sy * (0.08 if end else 0.055),
                  deck(x) + RAIL_H - 0.14), color="iron_dark", origin="center", rot=(0, 45, 0))

        rail = beam(a, f"rail_{side}", XP[0], XP[-1], y, lambda x: deck(x) + RAIL_H, 0.11, 0.09, 12, "wood")
        rail.paint_where(lambda c, nn: nn.z > 0.5, "wood_light")
        rail.paint_where(lambda c, nn: nn.z < -0.5, "bark")

        # one diagonal per bay, rising toward the middle of the bridge. Joinery:
        # the foot butts on the outer post's face, the head goes into the
        # corner under the rail and against the inner post (double cut), both
        # ends cut on the faces and sunk into them: no gap at any joint.
        for i in range(len(XP) - 1):
            lo, hi = (i, i + 1) if abs(XP[i]) > abs(XP[i + 1]) else (i + 1, i)
            xl, xh = XP[lo], XP[hi]
            toward = math.copysign(1, xh - xl)
            x0 = xl + toward * 0.06                    # at the outer post's face
            x1 = xh - toward * 0.055                   # at the inner post's face
            br = a.beam(f"brace_{side}{i}", (x0, y, deck(x0) + 0.1),
                        (x1, y, deck(x1) + RAIL_H - 0.045), size=(0.06, 0.075), color="wood",
                        ends=(posts[side, lo], [posts[side, hi], rail]))
            br.paint_where(lambda c, nn: nn.z > 0.5, "wood_light")

    # deck planks that reach an end post are cut to fit against it (stretched
    # onto its face if they stop short, trimmed if they run into it)
    for k in range(n):
        p = a.part(f"plank_{k:02d}")
        lo, hi = p.bounds()
        for (side, i), post in posts.items():
            plo, phi = post.bounds()
            if lo.x < phi.x and hi.x > plo.x and lo.y < phi.y + 0.06 and hi.y > plo.y - 0.06:
                p.meet(post)

    # ---- lantern on the front-left end post ---------------------------
    lx, ly = XP[0], -POST_Y
    ltop = deck(lx) + RAIL_H + 0.24
    arm = a.box("lantern_arm", (0.3, 0.05, 0.05), at=(lx - 0.17, ly, ltop - 0.3), color="iron_dark",
                origin="center")
    a.box("lantern_strut", (0.04, 0.04, 0.2), at=(lx - 0.14, ly, ltop - 0.42), rot=(0, -45, 0),
          color="iron_dark", origin="center")
    hx = lx - 0.29
    hz = ltop - 0.33
    a.cylinder("lantern_hook", 0.018, 0.07, sides=4, at=(hx, ly, hz - 0.07), color="iron_dark")
    a.lathe("lantern_top", [(0.085, 0.0), (0.075, 0.02), (0.02, 0.075), (0.0, 0.08)], sides=6,
            at=(hx, ly, hz - 0.15), color="iron_dark")
    a.cylinder("lantern_glass", 0.06, 0.15, sides=6, at=(hx, ly, hz - 0.3), color="glow")
    a.lathe("lantern_base", [(0.0, 0.0), (0.05, 0.0), (0.08, 0.025), (0.08, 0.035), (0.0, 0.035)],
            sides=6, at=(hx, ly, hz - 0.325), color="iron_dark", caps=(False, False))
    # pushed 1.35x so the one warm accent reads at the game camera
    for p in a.parts:
        if p.name.startswith("lantern_") and p is not arm:
            p.scale(1.35, pivot=(hx, ly, hz))

    # ---- footings, step stones, dressing ------------------------------
    for e, sx in (("w", -1), ("e", 1)):
        x0 = sx * 2.85
        for side, sy in (("f", -1), ("b", 1)):
            y0 = sy * POST_Y
            a.stone(f"foot_{e}{side}_0", (0.46, 0.42, 0.4), at=(x0 + sx * 0.12, y0 + sy * 0.12, 0),
                    rot=(0, 0, 20 * sx * sy), color="stone", cuts=5, sink=0.25)
            if side != ("f" if e == "w" else "b"):
                a.stone(f"foot_{e}{side}_1", (0.32, 0.3, 0.24), at=(x0 - sx * 0.2, y0 + sy * 0.17, 0),
                        rot=(0, 0, 35 * sy), color="stone", cuts=5,
                        moss="grass_dark" if (e, side) == ("e", "b") else None)
            if side == ("f" if e == "w" else "b"):
                a.stone(f"foot_{e}{side}_2", (0.2, 0.18, 0.14), at=(x0 + sx * 0.36, y0 - sy * 0.02, 0),
                        rot=(0, 0, -25), color="stone", cuts=5)
        # flat step stones in front of each deck end
        a.stone(f"step_{e}_0", (0.62, 0.55, 0.12), at=(sx * 3.5, -0.18, 0), rot=(0, 0, 8 * sx),
                color="stone", sink=0.45, cuts=5)
        a.stone(f"step_{e}_1", (0.42, 0.4, 0.1), at=(sx * 3.45, 0.38, 0), rot=(0, 0, -15 * sx),
                color="stone", sink=0.45, cuts=5)

    tr = a.rng("tufts")
    tuft_spots = [(-3.12, -1.14), (-2.55, -1.06), (-3.3, 0.98), (2.62, -1.1),
                  (3.2, -1.0), (2.78, 1.12), (-3.85, -0.6), (3.9, 0.72)]
    for i, (x, y) in enumerate(tuft_spots):
        a.tuft(f"tuft_{i}", at=(x, y, 0), height=tr.uniform(0.3, 0.42), blades=5, spread=0.1,
               width=0.055, rot=(0, 0, tr.uniform(0, 360)))
    for i, (x, y) in enumerate([(-3.02, -1.32), (-3.24, -1.22)]):
        a.flower(f"flower_{i}", at=(x, y, 0), height=0.2 + 0.05 * i, color="rose", head=0.15,
                 center_color="straw", stem_color="grass_dark", leaf_color="grass_dark")

    # ---- collision: deck along the arch + rail walls ------------------
    segs = 6
    for i in range(segs):
        xa = -HALF + 2 * HALF * i / segs
        xb = -HALF + 2 * HALF * (i + 1) / segs
        xm = (xa + xb) / 2
        ln = math.hypot(xb - xa, deck(xb) - deck(xa)) + 0.04
        ang = slope_deg(xm)
        a.collision_box((ln, PLANK_L, 0.25), at=(xm, 0, deck(xm) - 0.25), rot=(0, ang, 0))
        for sy in (-1, 1):
            a.collision_box((ln, 0.14, RAIL_H), at=(xm, sy * POST_Y, deck(xm)), rot=(0, ang, 0))

    groups = {}
    for p in a.parts:
        key = p.name.split("_")[0]
        groups[key] = groups.get(key, 0) + p.tris * (2 if p.two_sided else 1)
    a.note("tris by group: " + ", ".join(f"{k}={v}" for k, v in sorted(groups.items(), key=lambda kv: -kv[1])))
