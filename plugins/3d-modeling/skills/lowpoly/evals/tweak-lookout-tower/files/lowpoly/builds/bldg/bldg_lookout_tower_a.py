"""Village lookout tower A: small wooden watchtower on four X-braced legs.

Game art notes (refs: lowpoly/assets/bldg_lookout_tower_a/refs/refs.png)
- Archetype: four chunky legs splayed outward at the foot (batter, W4-W6,
  G5), big X cross-braces stacked in tiers between the legs (the read at
  20 m: G2, G4, G8, W1-W3), a square platform that overhangs the leg line
  with a railing, a ladder up one face, a small pitched roof on the corner
  posts. Pushed: legs 0.2 m (2x real), braces 7-10 cm, batter 4.5 %, roof
  pitch ~42 deg and a wide eave overhang so the roof reads as a hat.
- Games drop: bolts and metal plates, stairs/landings, guy wires, weather
  boarding. Games add: X braces even in the railing panels (G2, W1), an
  alarm bell or lantern, stones at the feet, a thick plank deck edge.
- Supporting details: footing stones under each leg, iron bolt heads at
  every X crossing, knee braces under the roof plates, open gable trusses
  (king post + rafters), an alarm bell hung from the ridge (gold accent, the
  one signature prop of a lookout), two-tone tufts, a red flower pair, a
  mossy stone, a flat step stone at the ladder foot, a barrel at the foot.
  (A lantern and mushrooms were tried and cut: budget and color count.)
- Parts: 4 battered legs ground -> roof plate (5.25 m); girts at 0.45 m and
  1.85 m and the platform rim at 3.15 m; 2 X tiers per face (4 x 2 x 2 = 16
  diagonals); deck of 10 planks (top 3.3 m, 2.4 m square); railing with a
  top and bottom rail, a mid post and two Xs per panel, an opening at the
  ladder on the front; ladder of 2 rails + 10 rungs; roof plates, 8 knee
  braces, open gable trusses, ridge beam, 3 stepped board rows per slope,
  ridge cap.
- Colors -> palette: legs/girts/plates bark, braces/rails/rafters wood
  with wood_light tops, deck wood_light, roof red tops / red_dark sides,
  stones stone (lit stone_light, buried stone_dark), bolts and hoops
  iron_dark, bell gold, tufts grass_dark -> grass, flowers red + gold.
- References followed: G2 (1.5k faces: X tiers, ladder on the front),
  G4 (624: chunky X between legs), W4-W6 (splayed legs, ladder, small
  pitched roof), W1-W3 (X railing panels), G8 (2.5k). Ours ~2.8k tris.
- Real world: deck 3-4 m up on a small village tower, rail ~1 m, ladder at
  ~75 deg with rungs every 0.3 m, a person stands under the roof plates.

Brief
- What: village lookout tower; the player climbs the ladder to the deck.
  Landmark of a village map, seen from the 3/4 game camera at 10-25 m.
  Instances: one or two per map.
- Size: about 3.0 x 3.6 m footprint (ladder foot included), 6.4 m tall.
  Budget class 'building' (500-3000 tris), aiming for ~2,800.
- Pivot: base, center between the four leg feet at ground level. Faces -Y
  (the ladder side).
- Rig and clips: none (static); the bell could swing engine-side.
- Collision: four leg boxes, deck slab, railing walls (front with the
  opening), roof block, ladder box.
- Archetype traits pushed: splayed chunky legs, big X tiers, overhanging
  eave, oversized bell (0.48 m across).
"""

import math

ASSET = dict(
    name="bldg_lookout_tower_a",
    category="bldg",
    budget="building",
    description="Small wooden village lookout tower: X-braced legs, railed deck, ladder, pitched roof, bell",
)

B0 = 1.20        # leg center half spacing at the ground
BATTER = 0.045   # legs lean in this much per meter
LEG = 0.20
G_LO, G_MID = 0.45, 1.85          # girt centers
DT = 3.30                         # deck top
PT_ = 0.07                        # plank thickness
RIM_H = 0.18
RIM_Z = DT - PT_ - RIM_H / 2 + 0.006   # rim center: planks rest 6 mm into it
ZT = 5.25                         # leg tops (roof plates sit on them)
RAIL_TOP = DT + 0.95
RAIL_BOT = DT + 0.12


def h(z):
    return B0 - BATTER * z


# side frames: (name, legs at -u and +u, point(u, z, off))
SIDES = {
    "f": ((-1, -1), (1, -1), lambda u, z, o=0.0: (u, -(h(z) + o), z)),
    "b": ((1, 1), (-1, 1), lambda u, z, o=0.0: (-u, h(z) + o, z)),
    "l": ((-1, 1), (-1, -1), lambda u, z, o=0.0: (-(h(z) + o), -u, z)),
    "r": ((1, -1), (1, 1), lambda u, z, o=0.0: (h(z) + o, u, z)),
}


def light_top(p, a, top="wood_light", under=None):
    p.paint_where(lambda c, n: n.z > 0.5, top)
    if under:
        p.paint_where(lambda c, n: n.z < -0.5, under)
    return p


def build(a):
    rng = a.rng("tower")

    # ---- legs: battered, level cut at the top, buried in footing stones --
    legs = {}
    for sx in (-1, 1):
        for sy in (-1, 1):
            z0, z1 = -0.12, ZT
            leg = a.beam(f"leg_{'r' if sx > 0 else 'l'}{'b' if sy > 0 else 'f'}",
                         (sx * h(z0), sy * h(z0), z0), (sx * h(z1), sy * h(z1), z1),
                         size=LEG, color="bark", up=(1, 0, 0), ends=(None, (0, 0, 1)))
            leg.paint_where(lambda c, n: n.z > 0.5, "wood")
            legs[sx, sy] = leg

    # ---- girts, platform rim and X braces on every face ---------------
    girts = {}
    for s, (ka, kb, P) in SIDES.items():
        la, lb = legs[ka], legs[kb]
        for tag, z, size in (("lo", G_LO, (0.15, 0.13)), ("mid", G_MID, (0.15, 0.13)),
                             ("rim", RIM_Z, (0.16, RIM_H))):
            g = a.beam(f"girt_{tag}_{s}", P(-h(z), z), P(h(z), z), size=size, color="bark",
                       ends=(la, lb))
            light_top(g, a, "wood")
            girts[s, tag] = g, z, size[1]

        # two tiers of X: diagonals into the leg/girt corners, one laid a
        # little outboard of the other so they cross like a halved joint
        for tier, (lo, hi) in enumerate((("lo", "mid"), ("mid", "rim"))):
            glo, zlo, hlo = girts[s, lo]
            ghi, zhi, hhi = girts[s, hi]
            za, zb = zlo + hlo / 2, zhi - hhi / 2
            for k, (sgn, off) in enumerate(((1, 0.034), (-1, -0.034))):
                # sgn 1: from the -u leg low to the +u leg high; -1 mirrored
                ua = -sgn * (h(za) - LEG / 2)
                ub = sgn * (h(zb) - LEG / 2)
                lA, lB = (la, lb) if sgn > 0 else (lb, la)
                br = a.beam(f"brace_{s}{tier}{k}", P(ua, za, off), P(ub, zb, off), size=(0.07, 0.1),
                            color="wood", ends=([lA, glo], [lB, ghi]))
                light_top(br, a)
            # iron bolt through the crossing, on the outer face
            zc = (za + zb) / 2
            bx, by, bz = P(0, zc, 0.034 + 0.035 + 0.008)
            a.box(f"bolt_{s}{tier}", (0.06, 0.06, 0.06), at=(bx, by, bz),
                  rot=(0, 0, 45 if s in "fb" else 0), color="iron_dark", origin="center")

    # ---- deck: joists, planks across the rims -------------------------
    for i, x in enumerate((-0.36, 0.36)):
        j = a.beam(f"joist_{i}", (x, -h(RIM_Z), RIM_Z), (x, h(RIM_Z), RIM_Z), size=(0.12, RIM_H),
                   color="bark", ends=(girts["f", "rim"][0], girts["b", "rim"][0]))
    n_pl = 10
    span = 2.42
    pitch = span / n_pl
    for k in range(n_pl):
        y = -span / 2 + pitch * (k + 0.5)
        ln = 2.46 + rng.uniform(-0.07, 0.05)
        p = a.box(f"plank_{k:02d}", (ln, pitch - 0.024, PT_),
                  at=(rng.uniform(-0.03, 0.03), y, DT - PT_ / 2 + rng.uniform(-0.006, 0.004)),
                  rot=(rng.uniform(-0.8, 0.8), 0, rng.uniform(-1.2, 1.2)), color="wood", origin="center")
        p.paint_where(lambda c, n: n.z > 0.6, "wood" if rng.random() < 0.2 else "wood_light")

    # ---- railing: bottom and top rail, mid posts, X panels; front has the
    # ladder opening between two posts
    rails = {}
    for s, (ka, kb, P) in SIDES.items():
        la, lb = legs[ka], legs[kb]
        if s == "f":
            segs = [(-h(DT), -0.46), (0.46, h(DT))]
            posts = {}
            for sg in (-1, 1):
                posts[sg] = a.beam(f"gatepost_{'l' if sg < 0 else 'r'}", P(sg * 0.46, DT - 0.02),
                                   P(sg * 0.46, RAIL_TOP + 0.16), size=0.1, color="bark",
                                   ends=((0, 0, 1), (0, 0, 1)))
                a.cone(f"gatecap_{'l' if sg < 0 else 'r'}", 0.09, 0.08, sides=4, offset=math.pi / 4,
                       at=P(sg * 0.46, RAIL_TOP + 0.16), color="bark")
            ends_for = [(la, posts[-1]), (posts[1], lb)]
        else:
            mid = a.beam(f"railpost_{s}", P(0, DT - 0.02), P(0, RAIL_TOP + 0.1), size=0.09, color="bark",
                         ends=((0, 0, 1), (0, 0, 1)))
            a.cone(f"railcap_{s}", 0.08, 0.07, sides=4, offset=math.pi / 4, at=P(0, RAIL_TOP + 0.1),
                   color="bark")
            segs = [(-h(DT), 0.0), (0.0, h(DT))]
            ends_for = [(la, mid), (mid, lb)]
        for i, ((u0, u1), (ea, eb)) in enumerate(zip(segs, ends_for)):
            tr = a.beam(f"rail_top_{s}{i}", P(u0, RAIL_TOP), P(u1, RAIL_TOP), size=(0.11, 0.08),
                        color="wood", ends=(ea, eb))
            light_top(tr, a, "wood_light", "bark")
            brl = a.beam(f"rail_bot_{s}{i}", P(u0, RAIL_BOT), P(u1, RAIL_BOT), size=(0.07, 0.07),
                         color="wood", ends=(ea, eb))
            light_top(brl, a)
            rails[s, i] = tr
            # X in the panel: aim the ends at the four inner corners
            w0 = u0 + (LEG / 2 if ea in legs.values() else 0.05)
            w1 = u1 - (LEG / 2 if eb in legs.values() else 0.05)
            za, zb = RAIL_BOT + 0.035, RAIL_TOP - 0.04
            for k, (pa, pb, ta, tb, off) in enumerate((
                    ((w0, za), (w1, zb), [ea, brl], [eb, tr], 0.018),
                    ((w1, za), (w0, zb), [eb, brl], [ea, tr], -0.018))):
                x = a.beam(f"railx_{s}{i}{k}", P(pa[0], pa[1], off), P(pb[0], pb[1], off),
                           size=(0.04, 0.065), color="wood", ends=(ta, tb))
                light_top(x, a)

    # ---- ladder up the front -----------------------------------------
    slope = 0.25                      # run per meter of rise
    y_at = lambda z: -(h(DT) + 0.19) - (DT - z) * slope   # rail back face on the deck edge
    zt = DT + 0.82
    lrails = []
    for sg in (-1, 1):
        r = a.beam(f"ladder_rail_{'l' if sg < 0 else 'r'}", (sg * 0.27, y_at(-0.05), -0.05),
                   (sg * 0.27, y_at(zt), zt), size=(0.07, 0.09), color="wood",
                   ends=((0, 0, 1), (0, 0, 1)))
        r.paint_where(lambda c, n: n.z > 0.5, "wood_light")
        lrails.append(r)
    for i in range(10):
        z = 0.32 + 0.3 * i
        a.beam(f"rung_{i}", (-0.27, y_at(z), z), (0.27, y_at(z), z), size=(0.055, 0.045),
               color="wood_light", ends=(lrails[0], lrails[1]))

    # ---- roof frame: plates on the leg tops, knee braces ----------------
    plate_h = 0.15
    pz = ZT + plate_h / 2 - 0.01
    plates = {}
    for s, (ka, kb, P) in SIDES.items():
        hz = h(ZT)
        ext = 0.16 if s in "fb" else 0.12
        pl = a.beam(f"plate_{s}", P(-hz - ext, pz), P(hz + ext, pz),
                    size=(0.15 if s in "fb" else 0.13, plate_h), color="bark")
        plates[s] = pl
        for sg, leg in ((-1, legs[ka]), (1, legs[kb])):
            zl = ZT - 0.55
            uk = sg * (h(zl) - LEG / 2)
            kn = a.beam(f"knee_{s}{'a' if sg < 0 else 'b'}", P(uk, zl), P(sg * (hz - 0.55), ZT - 0.01),
                        size=(0.07, 0.08), color="wood", ends=(leg, pl))
            light_top(kn, a)
    PTOP = pz + plate_h / 2

    # ---- pitched roof, ridge along Y so the gable faces the front -------
    hz = h(ZT)
    x_edge = hz + 0.075                     # outer top corner of the side plates
    rise = 0.82
    s_ = rise / x_edge                      # roof slope dz/dx
    z_r = PTOP + rise
    eave = 1.42
    ang = math.degrees(math.atan(s_))
    yl = hz + 0.5                           # roof half length (gable overhang)
    ridge = a.box("ridge_beam", (0.12, 2 * yl - 0.1, 0.14), at=(0, 0, z_r - 0.13), color="bark")
    # open gable trusses (so the bell shows): king post on the plate, two
    # rafters under the roof boards, feet on the plate, heads on the king post
    ca, sa = math.cos(math.radians(ang)), math.sin(math.radians(ang))
    for s, sy in (("f", -1), ("b", 1)):
        king = a.beam(f"kingpost_{s}", (0, sy * hz, PTOP - 0.03), (0, sy * hz, z_r - 0.13),
                      size=(0.1, 0.12), color="bark", ends=((0, 0, 1), ridge))
        for sx in (-1, 1):
            d = 0.06                                     # rafter center below the roof underside
            foot = (sx * (x_edge - 0.12) - sx * d * sa, sy * hz, PTOP + 0.12 * s_ - d * ca)
            head = (sx * 0.05 - sx * d * sa, sy * hz, z_r - 0.05 * s_ - d * ca)
            r = a.beam(f"rafter_{s}{'l' if sx < 0 else 'r'}", foot, head, size=(0.08, 0.1),
                       color="wood", ends=(plates[s], king))
            r.paint_where(lambda c, n: n.z < -0.3, "bark")
    rows = 3
    L = math.hypot(eave, eave * s_)
    for sx in (-1, 1):
        for i in range(rows):
            t0 = max(0.0, i * L / rows - 0.06)
            t1 = (i + 1) * L / rows + 0.02
            tm = (t0 + t1) / 2
            thick = 0.07
            lift = (rows - 1 - i) * 0.03 + thick / 2
            nx, nz = sx * math.sin(math.radians(ang)), math.cos(math.radians(ang))
            cx = sx * tm * math.cos(math.radians(ang)) + nx * lift
            cz = z_r - tm * math.sin(math.radians(ang)) + nz * lift
            b = a.box(f"roof_{'l' if sx < 0 else 'r'}{i}",
                      (t1 - t0, 2 * yl - 0.04 * i + rng.uniform(-0.02, 0.02), thick),
                      at=(cx, rng.uniform(-0.015, 0.015), cz), rot=(0, sx * ang, 0),
                      color="red_dark", origin="center")
            b.paint_where(lambda c, n: n.z > 0.3, "red")
    for s in "fb":
        P = SIDES[s][2]
        for sg, side in ((-1, "l"), (1, "r")):
            u = sg * (hz + 0.16) * (1 if s == "f" else -1)
            plates[s].meet(a.part(f"roof_{side}{rows - 1}"), end=P(u, pz))
    cap = a.box("ridge_cap", (0.17, 0.17, 2 * yl + 0.06), at=(0, 0, z_r + 0.07), rot=(90, 45, 0),
                color="red_dark", origin="center")
    cap.paint_where(lambda c, n: n.z > 0.3, "red")

    # ---- alarm bell under the ridge -------------------------------------
    # hung low on an iron rod so it shows under the front plate at the game camera
    b0 = PTOP - 0.52                                   # bell lip
    a.beam("bell_rod", (0, 0, b0 + 0.3), (0, 0, z_r - 0.13), size=0.035, color="iron_dark",
           ends=(None, ridge))
    a.box("bell_yoke", (0.3, 0.09, 0.07), at=(0, 0, b0 + 0.36), color="bark", origin="center")
    a.lathe("bell", [(0.0, 0.0), (0.24, 0.0), (0.23, 0.05), (0.17, 0.15), (0.13, 0.29), (0.08, 0.35),
                     (0.0, 0.36)], sides=8, at=(0, 0, b0), color="gold")
    a.blob("bell_clapper", (0.08, 0.08, 0.08), at=(0, 0, b0 - 0.02), subdiv=0, jitter=0.0,
           color="iron_dark")
    a.cylinder("bell_rope", 0.016, 0.55, sides=4, at=(0, 0, b0 - 0.58), color="wood_light")

    # ---- footings and dressing ------------------------------------------
    for (sx, sy), leg in legs.items():
        a.stone(f"footing_{sx:+d}{sy:+d}", (0.52, 0.5, 0.3), at=(sx * h(0), sy * h(0), 0),
                rot=(0, 0, rng.uniform(0, 90)), color="stone", cuts=5, sink=0.35)
    a.stone("stone_moss", (0.38, 0.34, 0.26), at=(-1.62, 1.05, 0), rot=(0, 0, 25), color="stone",
            cuts=5, moss="grass_dark")
    a.stone("ladder_step", (0.6, 0.4, 0.1), at=(0, y_at(0) - 0.12, 0), rot=(0, 0, 6), color="stone",
            cuts=5, sink=0.45)

    # water barrel at the back-right leg
    bxp, byp = 1.6, 1.25
    a.lathe("barrel", [(0.0, 0.0), (0.22, 0.0), (0.26, 0.15), (0.27, 0.28), (0.26, 0.41), (0.22, 0.56),
                       (0.0, 0.56)], sides=7, at=(bxp, byp, 0), color="wood")
    for j, zb in enumerate((0.1, 0.44)):
        a.cylinder(f"barrel_hoop_{j}", 0.262 + 0.006, 0.05, sides=7, at=(bxp, byp, zb), color="iron_dark",
                   caps=(False, False))

    tr = a.rng("tufts")
    spots = [(-1.48, -1.38), (-1.05, -1.5), (1.42, -1.32), (1.55, -0.95), 
             (0.42, y_at(0) - 0.05), (-0.45, y_at(0) + 0.1), (1.88, 1.0)]
    for i, (x, y) in enumerate(spots):
        a.tuft(f"tuft_{i}", at=(x, y, 0), height=tr.uniform(0.3, 0.45), blades=4, spread=0.1,
               width=0.06, rot=(0, 0, tr.uniform(0, 360)))
    for i, (x, y) in enumerate([(-1.62, -1.3), (-1.5, -1.58)]):
        a.flower(f"flower_{i}", at=(x, y, 0), height=0.2 + 0.04 * i, color="red", head=0.15,
                 center_color="gold", stem_color="grass_dark", leaf_color="grass_dark")

    # ---- collision ------------------------------------------------------
    for (sx, sy) in legs:
        a.collision_box((0.24, 0.24, ZT), at=(sx * h(ZT / 2), sy * h(ZT / 2), 0))
    a.collision_box((2.5, 2.5, 0.3), at=(0, 0, DT - 0.3))
    for s, (ka, kb, P) in SIDES.items():
        x, y, _ = P(0, DT)
        if s in "fb":
            if s == "b":
                a.collision_box((2.2, 0.14, 0.95), at=(x, y, DT))
            else:
                for sg in (-1, 1):
                    a.collision_box((0.6, 0.14, 0.95), at=(sg * 0.78, y, DT))
        else:
            a.collision_box((0.14, 2.2, 0.95), at=(x, y, DT))
    a.collision_box((3.0, 2 * yl, rise + 0.3), at=(0, 0, ZT))
    a.collision_box((0.7, 0.3, DT), at=(0, y_at(DT / 2), 0), rot=(-math.degrees(math.atan(slope)), 0, 0))

    groups = {}
    for p in a.parts:
        key = p.name.split("_")[0]
        groups[key] = groups.get(key, 0) + p.tris * (2 if p.two_sided else 1)
    a.note("tris by group: " + ", ".join(f"{k}={v}" for k, v in sorted(groups.items(), key=lambda kv: -kv[1])))
