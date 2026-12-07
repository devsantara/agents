# Asset recipes

Construction recipes per asset class, in the paper logic of the style guide
(references/low-poly-3d-game-art.md: "Asset recipes in paper logic", "Terrain and
environment", "Character design", "Animals and creatures", "Props, tools,
weapons and buildings"). Numbers are starting points, not laws: the game art
notes from your research (SKILL.md step 1) and the preview sheets decide.
The target is how good games and asset packs show the object, not the real
object.

Contents: Every asset · Detail ladder per class · Trees (deciduous/oak, conifer/pine, Christmas tree,
palm, dead tree) · Bushes, grass, flowers · Rocks · Ground tiles (square, hex,
slope, path, water edge, cliff) · Water · Function and fit (sizes the player
needs, what rests on what, what moves on what) · Buildings (hero building, cottage with door and
steps, log cabin, modular kit) · Fences, bridges, signs (hanging signs) · Joinery · Containers and
furniture (barrels, crates, tables and chairs, cupboards) · Wells and carts · Tools and weapons ·
Pickups · Accessories (hats, helmets, backpacks) · Characters · Animals and creatures · Vehicles ·
Kits and variants

## Every asset

1. **Write the brief first** (in the build script docstring): what it is, how big on
   screen, camera distance, does it move, how many instances, who interacts with it,
   budget class, pivot.
2. **Name the 2-4 identity traits players recognize** (what the game references
   agree on) and push them 10-30%: oak = broad lumpy crown + thick short trunk with
   a fork; pine = stepped spire; miner = big beard, helmet lamp, pickaxe; pickaxe =
   long curved double pick head. Reality only checks function and proportion.
3. **Big, medium, small, and rich.** One primary mass, several secondary forms,
   and plenty of small detail clustered where things meet: the base of a tree,
   a path edge, joints, hems, rims, corners. Leave a few calm rest areas so the
   detail reads, but a finished game asset looks rich at the game camera, never
   bare: a blockout with nicer colors is not finished.
4. **Detail by color, then silhouette, then geometry.** A band on a barrel is a color
   change first; a raised ring only if it shows in the outline.
5. **Chunky faces, planar faces, few faces at a point.** Round things are 5-12 sided
   prisms and cones (one count per size class: `sides="small"` etc.), spheres are
   subdiv 0-1 blobs. Single-segment chamfers only.
6. **Imperfection.** Lean, taper, jitter and slightly uneven repeats. Perfect symmetry
   reads as plastic; random noise reads as decimation. Aim for deliberate wonkiness.
7. **Thicken thin things.** Handles 1.5-2x real thickness, legs, wrists, necks,
   branches and blades wider than life (`style.min_feature` = 4 cm).
8. **Color restraint.** One dominant, one secondary, a few accents (props 3-7
   swatches, characters up to ~12 for skin, hair, clothes and accents).
   Accents (red, gold, glow) mark what matters to the player.
9. **Then the detail pass** (SKILL.md step 6): walk the class's detail ladder
   below. Anything with an edge in reality gets geometry; paint only what is
   flat in reality. Hero assets spend 50-90% of the class budget.
10. **Marks are modeled or left out.** Soot, dirt, stains, moss, burns, holes
   and hollows painted on faces (or stuck on as dark boxes and blobs) read as
   holes or leaks in the mesh at game size: the user's review of a miner's
   soot smudge ("what is on the shirt black ... like an leaks") and of green
   paint on a tree root said exactly that. Moss is a raised `a.moss`
   patch; a patch on clothes is a raised `a.ridge` plate in a cloth color;
   dirt and wear are left out or made one warm step lighter. Shading by
   facing (dark undersides, lit tops, snow on up-facing faces) is not a mark
   and stays.
11. **Details hug their surface.** Ribs, crests, bands, seams, trims, pockets
   and patches on a curved surface follow it: `a.ridge(name, on=part, path,
   ...)` snaps them onto it. A flat fin or box placed at an estimated height
   floats on one side and sinks on the other (the user saw a hat's ribs that
   "has not follow the hat shapes/curve so its like a leak or hidden some
   stripe spot behind the hat"). Check `closeup.png`.
12. **Signature organic masses are volumes, never flat cut-outs.** Beards, hair
   masses, manes, tails, fur ruffs and crowns of foliage are built from rounded
   pieces in depth (a blob core, lathed locks, tubes) that stand out of the body
   in the side views. An extruded profile (`a.prism`) reads as cardboard from the
   3/4 view: the user's verdict on a prism beard was "kinda flat than before (the
   previous bread is good)". Use `a.beard`; check the LEFT/RIGHT panels.
13. **Supporting details are small models, not lumps.** Each has a shape and
   two tones, like the pieces in asset packs: `a.tuft` (curved blades,
   lighter tips), `a.stone` (lit top, optional moss), `a.flower` (petals,
   center, leaves), `a.mushroom` (cap, gills, spots), `a.acorn`, `a.fruit`
   (stem, leaf). A 6-triangle cone mushroom or a single-color blob acorn
   reads "too austere/stiff" (the user's words).
14. **Members meet like carpentry.** Wherever a straight member bears on
   another part (a brace on a post, a rafter on a ridge, a rail into a post, a
   rung between ladder rails, a table apron into a leg, a lantern arm on a
   wall), its end is cut to that face and sunk into it. A box placed from
   point to point is cut square to its own axis: met at an angle, one corner
   digs in and the other stands off, a wedge of daylight at every joint; set a
   little short, the gap runs all round. Both read as broken modeling (the
   user, on a bridge's diagonal rail braces: "not connected correctly, the
   gaps is annoying"). Build members with `a.beam(..., ends=...)` or fix a
   part with `part.meet(target)`; see "Joinery" below. The build reports any
   joint left open as an `open joint` warning.

## Detail ladder per class

What a finished asset adds after the blockout, in order. Every asset climbs
all three rungs; many-instance assets (forest fillers, plain field tiles) can
make a lighter variant afterwards.

| Class | 1. Construction with real edges | 2. Accents | 3. Wear and story |
|---|---|---|---|
| Character | the archetype's signature shapes first (a miner's bushy beard, a wizard's hat), `a.hand` with thumbs (fist when holding), `a.boot` with soles, clothing layers via `part.shell` (bib, vest, apron, collar, belt band), `a.strap` (suspenders, bag strap), sleeve and trouser cuffs, hair and beard as chunky locks, hat crests and ribs with `a.ridge` | ears, thick brows, nose, mouth, buttons and buckles (gold boxes), pocket with a flap, pouch, badge, tool loop | rolled sleeve, a raised patch in a lighter cloth tone (`a.ridge`, 2-point path), a worn tool handle; no soot or dirt decals |
| Creature | separate paws/hooves, ear inner (shell or sheet), tail tuft, mane or crest as 3-5 spikes | eyes with a highlight face, nose/beak, claws, horns | scar, spots, belly color |
| Tree / plant | `a.trunk` with rounded root lobes grown from it, crooked `a.branch` limbs with forks, a dense `a.canopy` (14-24 clumps + hanging underside clumps, dark-mid-light) | `a.fruit`, `a.acorn`, cones, flowers, a nest; `a.tuft`, `a.stone` and `a.mushroom` groups at the base | broken branch stub with a pale end, a raised `a.moss` patch on a root or a stone; no painted moss, no dark hollows |
| Building | stones/planks as offset pieces, window and door frames, sills, beams, roof trim and ridge, chimney cap | lantern (glow), sign, flower box, door knocker, shutters | missing stone, crooked shingle, ivy |
| Prop / container | lid rim, bands and straps, hinges, feet, handles | lock plate, rivets (small boxes), label board | dent, chip, rope tie |
| Tool / weapon | separate head, collar/wedge, grip wrap band, pommel or knob | rivets, a strap loop, a gem | notch in the blade, worn handle color |
| Tile | skirt for the diorama edge, sunken path with a dirt bank and calm, large-faceted, shaded grass (`a.path_tile`) | `a.dress_tile`: lit stones lining the path edge, two-tone tufts, petal flowers, pebbles | a mossy stone, a mushroom group, wheel ruts, plain variants for wide fields |

## Trees

Build a tree as the hero of its spot: rich at the game camera, then make a
lighter variant if a forest needs hundreds. Make small / medium / large as
separate builds (variants via `ASSETS`), never one tree scaled. Give it a
wind_loop if the brief says the world moves (or offer it). Start from
`assets/examples/env_apple_a.py`.

**Deciduous / oak** (`tree`, 1,500-3,200 tris, 4-6 m, pivot base)
- Trunk: `a.trunk(...)`, 4-6 roots grown from it (full rounded lobes that bulge
  out of the trunk and dive into the ground; never separate stick roots leaning
  on it, never thin fins), radius 0.28-0.4, a slight `bend`, faceted bark from
  the default jitter and twist, one bark color above ground.
- Limbs: 3-5 `a.branch(...)` from inside the trunk top, crooked (`kink`),
  arcing up, 1-3 `forks` each; oak limbs leave low and nearly horizontal.
  Their dark undersides separate them from each other and from the crown.
- Crown: `a.canopy(...)` with 14-24 clumps on and around the branch tips,
  `bones` = limb tips so each clump rustles with its limb; oak = wider than
  tall (size x 1.1-1.3 of height), lumpy, crown base low (`low=-0.35..-0.5`);
  lime / round trees taller. Dense: no see-through gaps, the outline broken
  by small clumps, dark-mid-light shading so clumps read as separate masses.
  The underside is rounded and lumpy from the side (the default `under`
  hanging clumps); a crown cut flat underneath reads as a cheap cap.
- Supporting details (pick 3-5 that fit the species and story), all from the
  supporting-detail builders: fruit or nuts tucked into the crown surface
  (oak: `a.acorn(..., n=2-3)` clusters, 3-5 of them, size 0.28-0.35 (smaller reads
  as a single dot at the game camera; ~95 tris an acorn, ~1,000 for the set), twig tucked
  into the lower outer rim of a LIT clump so they show against the leaves from
  the game camera, never in the dark underside, plus 2-4 fallen acorns in the
  grass; apple: `a.fruit`, oversized), a branch stub with a
  pale broken end, `a.tuft` groups, an `a.stone` (one with `moss=`) and an
  `a.mushroom` group of 2-3 sizes around the roots, fallen fruit. Moss on a
  root is a raised `a.moss(on=trunk)` patch, never paint; leave hollows out
  (a dark blob on the bark reads as a hole or a leak).
- Rig: root, trunk_1 (`trunk.to_chain`), one bone per limb; clumps follow the
  nearest limb, rustling out of phase.
- Watch for: lollipop (one ball on a stick), a crown of few big balls (reads
  sparse and cheap), a flat crown underside, stick roots or knife-edge root
  fins, a pole trunk, painted moss or dark hollows, cool blue-greens (warm the
  greens toward yellow: they read friendlier and match the style reference).

**Conifer / pine** (`tree`, 400-1,000 tris, 3-6 m) - see `assets/examples/env_pine_a.py`
- 5-7 stacked cones (`sides="medium"`), radius shrinking upward, each cone taller than
  its radius (steep skirts), rims `ragged=0.05-0.08`, each tier turned (`offset`),
  tiers slightly off-axis so the spire is not a perfect cone.
- Trunk foot from `a.trunk(..., roots=4)` visible under the lowest tier; dark tier
  undersides (`paint_where(n.z < -0.3)`), lighter tier tips on top.
- Supporting details: a few cones (`wood` blobs) hanging under tiers, `a.tuft` and an
  `a.stone` at the foot; snow caps (`paint_top("snow")`: a whole up-facing region,
  shading, not a mark) for a winter variant.

**Christmas tree** (`tree` or `medium_prop`, 300-700 tris)
- The pine recipe, slightly fuller and more symmetric (it is cultivated), in `leaf`.
- Ornaments: subdiv 0 blobs 8-12 cm in 2-3 accent colors (`red`, `gold`, `ice`), placed
  on tier rims (sample points around each cone's base ring), never inside the cones.
- Star topper: `a.prism` from a 5-point star profile (10 points alternating radius
  r, 0.45r), 3 cm deep, `yellow` or `glow`.
- Garland/lights: a thin `a.tube` spiralling down the tiers (radius 2-3 cm, 5 sides),
  or a few `glow` blobs; `glow` faces use the emissive material.
- Gifts at the base: 2-3 chamfered boxes with a ribbon color band (`paint_where`).
- Micro-animation: twinkle_loop = ornament/star bones scale 1 + 0.15·pulse at staggered
  centers, slow star turn; plus the pine wind if outdoors.

**Palm**: curved tube trunk with rings (alternate `bark`/`wood` paint per ring),
6-9 frond sheets (two-sided, one fold = two sheets at an angle), coconut blobs.
**Dead tree / stump**: tube trunk with broken top (jitter the top ring), 3-5 bare
branches as tapered tubes, `bark_dark`.

## Bushes, grass, flowers

- Bush (`plant`, 60-200 tris): 2-4 overlapping blobs, flattened bottom, sunk 3 cm.
- Grass tuft (40-70 tris): `a.tuft(...)`, 4-7 curved closed blades 15-30 cm,
  `grass_dark` with lighter tips so it reads against the ground. Clusters of 2-3 at
  bases and edges, not evenly spread.
- Bush (`plant`, 150-500 tris): `a.canopy(..., clumps=6-9, core=True, low=-0.2,
  under=0, flatten=0.4)` sitting on the ground, berries (`a.fruit(..., size=0.08,
  leaf=None)`) or `a.flower` heads as a few accents.
- Flower (~70 tris): `a.flower(...)`, petals, center and leaves; clumps of 2-3 in one
  color, head 10-14 cm (smaller vanishes at the game camera).
- Mushroom (100-140 tris): `a.mushroom(...)`, groups of 2-3 sizes and leans; 0.15-0.25 m
  caps beside a tree (oversized like fruit: life-size ones vanish at the game camera).
- Animation: 1-2 bones, wind_loop 2-4 s, larger angles than trees (5-12 deg).

## Rocks

(`rock`, 20-150 tris, pivot base) `a.stone(name, size, cuts=5-6)` (or `a.rock`
for big boulders): 3-6 dominant planes and a lit top. Make 3-5 variants (seeds)
and reuse by rotation and scale in the level. Moss as a raised patch
(`a.stone(..., moss="leaf_dark")`), never painted on. Clusters: one big, two
small, overlapping, a tuft at the foot.

## Ground tiles

Grid unit = `style.grid` (default 2 m). Pivot `tile`: tile center at walking height
(z = 0), so tiles snap on grid cell centers (Godot GridMap, Unity grid snapping).
Start from `assets/examples/tile_village_ground.py`.

- **Grass and path tiles**: `a.path_tile("ground", kind, width=g/2, skirt=0.2)`,
  kind = grass, straight, corner, t, cross, end, then `a.dress_tile(tile)`. It keeps
  the seam contract for you (border vertices on the cell grid, one border height
  profile for every grass edge, the path crossing each edge centered at the same
  depth), sinks the path 6 cm below the grass behind a sloped dirt bank with a
  raised grass lip (that edge is what makes a path read as worn into the ground),
  facets the grass (8 border cells, inner vertices merged into larger irregular
  facets on gentle smooth hummocks, one base green that the light shades: calm),
  snaps the corner into a round bend and rolls several layouts to keep the most
  even one. Every tile built with the same cells, width, depth and bank meets every
  other in any 90-degree rotation. The width must be a multiple of two cells.
- **Dressing**: `a.dress_tile(tile)` adds lit stones lining the path edge in small
  clusters, curved two-tone grass tufts along the verge and in clumps, petal flowers,
  pebbles on the path; all inside a 15 cm margin so neighbours never cut them, seeded
  by the asset name. Add story pieces with the same builders (an `a.stone` with moss,
  an `a.mushroom` group) inside the margin. A dressed tile lands at 900-1,400 tris. The style reference's path has exactly this: tufts and rocks along a sunken
  dirt path.
- **Repetition**: dressing differs per tile name; for wide fields make 2-3 grass
  variants (different names = different seeds) and one plainer variant
  (`dress_tile(t, stones=2, tufts=4, flowers=0)`). Keep the grass calm: the defaults
  (smooth hummocks, `merge=0.9`, `shade=None`) give one base green that the light
  shades. Random per-vertex heights (`relief_scale=0`) or `shade` patches read as a
  crowded, contrasty light/dark checkerboard and repeat the 2 m grid across a map (the
  user: "the grass poly is too crowded ... or the color too contrast"); the dressing
  carries the variety. Stronger `relief` / `edge_relief` than the defaults also shows
  the grid: the facets on each side of a border tilt apart and every border reads as
  a straight crease. Prove a kit on a 5x5 or 6x6 field at the game camera.
  Before calling a ground kit done, look at a field of 5 x 5 or more tiles: place
  copies in all rotations in a scratch scene and render it top-down and at the game
  camera (`lp.preview_set` only lays assets side by side).
- **Thickness / diorama look**: `skirt=0.2` adds dirt side walls and a bottom. It
  is hidden under neighbours and gives map edges the diorama slab of the style
  reference. For continuous terrain with a separate cliff set, use `skirt=0`.
- **Collision**: the grass is at z = 0 and the path 6 cm lower; a box with its top at
  z = 0 is fine for most games; use the mesh itself (static) if feet must touch the
  path floor.
- **Other ground** (no path): `a.ground("top", (g, g), (4, 4), "grass", jitter=0.3,
  height=0.03)` also has fixed borders; use the same `cells` across the kit.
- **Custom generated tiles**: build vertices and faces yourself and pass
  `a.mesh(name, verts, faces, face_colors=[...])` with one palette name per face.
- **Slope / ramp**: `height_fn=lambda x, y: rise * (y / g + 0.5)`; the border follows the
  function, so it matches a flat tile at the low edge and a raised tile at the high edge.
- **Water edge**: ground with the water side lowered (`height_fn`), `sand` strip, water
  plane as a separate tile or part slightly below z = 0.
- **Cliff**: build as its own piece with deliberate vertical planes (`a.prism` from a
  jagged profile, or stacked jittered boxes), not a stretched ground mesh.
- **Hex tiles**: `a.hex_ground(name, radius, rings=3)`; flat-top by default.
- **Kit discipline**: decide grid, pivot, `cells`, path width, depth and palette first;
  build the minimum complete set (grass, path straight, path corner), check the set
  sheet, then variants (2-3 grass variants with different names break repetition).
- Collision: `collision_box((g, g, 0.2), at=(0, 0, -0.2))` for flat tiles, hull for slopes.

## Water

Flat plane in `water`, slightly below the ground; waves as overlapping cut-out
sheets (`water_dark`/`ice`) rather than a shader if the paper look matters. Animate
the cut-outs (bob 2-4 cm, drift) in a loop. Large water bodies usually belong to
the engine (shader); say so.

## Function and fit

A player walks up to these things, sits at them, walks through them, climbs
them and watches them move. Get the sizes from the table (the humanoid
contract is 1.6 m; the scale figure 1.75 m), declare the ones that matter with
`a.dim(label, part_or_value, lo, hi)` so the build checks them, and read
`stats.dims` in the result.

| Thing | Size (game-readable, about 10% chunkier than life is fine) |
|---|---|
| Chair / bench seat | 0.42-0.48 m high, 0.40-0.48 m deep; seat to table top 0.25-0.33 m |
| Table top | 0.72-0.78 m; apron bottom at least 0.6 m (knees); legs inset 5-10 cm from the edge |
| Counter / cupboard top | 0.88-0.92 m; plinth 8-12 cm, set back 5 cm (toe kick) |
| Door opening (clear) | 2.0-2.2 m x 0.9-1.0 m for the 1.75 m figure (game doors run 10-25% bigger: up to 2.5 x 1.3) |
| Window sill / head | sill 0.8-1.0 m, head level with the door head |
| Step riser / tread | riser 0.15-0.19 m, all equal (`a.stairs`); tread 0.28-0.32 m |
| Rail / parapet | 0.9-1.1 m above the walking surface (deck, platform, step nose) |
| Ladder | rung pitch 0.25-0.33 m, clear width 0.35-0.5 m, rails reach 0.9 m above the platform or meet its edge (`a.ladder`) |
| Wall thickness | timber 0.15-0.2 m, stone 0.3-0.6 m (show it in the door and window reveals) |
| Eave overhang | 0.3-0.6 m past the wall face (cottages); chimney top (cap or crown) 0.6 m above the highest roof within 3 m of it, usually the ridge cap |
| Well wall | 0.7-0.9 m high, 0.25-0.35 m thick |
| Cart wheel | 0.8-1.2 m diameter for a hand cart; the bed clears the wheels by 3-5 cm |
| Hanging sign | board bottom at least 2.2 m above the ground; arm 0.8-1.2 m |
| Barrel / crate | barrel 0.7-1.0 m tall, bulge 10-15% wider than the heads; crate 0.5-1.0 m a side |

What rests on what (the build reports `floating` and `hovering` parts as errors):
- Every part touches what holds it, within 1 cm, overlapping a few mm where it
  bears. Use `part.drop()` to set loose objects on the ground,
  `part.drop(onto=top)` for things on furniture, `part.drop(onto=arm, up=True)` for things hung
  under something, `a.beam(..., ends=...)` / `part.meet` for members.
- Every leg, post, wheel and foot reaches the floor: model legs from the
  floor up (`ends=((0, 0, 1), None)`), never down from a top at a guessed length.
- A top (table, counter, bench) bears on its aprons or legs: its underside
  touches them; nothing pokes through it.
- Things that only touch at a point (a chain, a hook, a rope end) overlap by
  their own thickness: rope wraps the drum, its end goes through the handle.

What moves on what (the motion check reports `collision`, `detaches`,
`sinks`, `wobble`, `bob`):
- **Hinged leaves** (doors, gates, shutters, lids, cupboard doors):
  `a.hinge("door", leaf_parts, edge="-x", axis="z", third="low")` puts the bone
  on the hinge line; `third` is the face the leaf opens toward. Leave 1-2 cm
  between the leaf and the frame on the hinge side, and swing it 80-110 degrees
  toward the side with no stop or jamb in the way. Reveals (gaps around a
  closed leaf) 0.5-1.5 cm, even all around.
- **Drawers** slide on a bone: `loc` along -Y by 50-80% of the drawer depth.
  The drawer box is a hollow (5 pieces) inside a hollow carcass (panels, not
  a solid box), with 0.5-1 cm play on each side.
- **Wheels** (`a.wheel`): the bone head at `.center`, its axis along `.axis`,
  `rot` about the axle at constant speed (`interp="LINEAR"`). An axle that runs
  through both hubs and ends past them. Coaxial wheels share one axle line.
- **Hanging things** (signs, lanterns, buckets): the bone head on the line
  through the hooks (top), the chains bound to the same bone (they swing with
  it), swing 5-12 degrees in a `wind_loop`. The swinging part must clear the
  post at the extreme of the swing.
- **Walks** stay planted: `a.cycle("walk", ..., ground="hips")`.

## Buildings

**Hero building** (`building`, 500-3000 tris, pivot base at the door side center)
- Block it: footprint and height on the grid (walls 2.5-3 m per floor), one primary
  mass + one secondary (porch, tower, chimney) + small details.
- Walls: boxes (stone/plaster) or a `lathe` for round towers (10-12 sides, slight taper,
  a ledge ring under the battlements). Stones by suggestion: 10-20 small chamfered
  boxes pushed half into the wall, uneven, a few loose at the base.
- Roof: gable = `a.prism` from a triangle profile with overhang; hip/cone roofs =
  `a.cone` 4 or 8-10 sides; shingles as color bands or 2-3 stepped layers.
- Timber framing (half-timbered walls, porches, market stalls, watchtowers,
  scaffolds, mine supports): posts, beams, knee braces and rafters as `a.beam`
  members joined to each other (see Joinery): knee braces double-cut into the
  post and beam corner, rafters butted on the ridge beam with plumb-cut tails.
- Openings: doors/windows are color insets (`charcoal` glass, `wood` door) plus a separate
  frame of 3-4 boxes; shutters and doors on their own bones if they open.
- Details: chimney, steps, a lantern (`glow`), a sign, flower box; one accent (red door,
  flag at the top).
- Micro-animation: door open/close, flag wind_loop, smoke puffs (sheets scaling up and
  fading by scale), windmill spin.

**Cottage with a door, steps and a chimney** (`building`): walls as four
boxes 0.2 m thick (not one solid box: the door and window reveals must show
the thickness), the door opening cut by building the front wall in pieces
around it (left, right, above), a frame or lintel 0.1-0.2 m past each side of
every opening. The door leaf sits in the opening 1 cm from the frame, on a
bone at its hinge edge (`a.hinge`), opening inward or outward with nothing in
its sweep. Porch: a deck box at threshold height, then `a.stairs(top=front
edge of the deck)` down to the ground. Roof: two `a.prism` slopes or a gable
prism overhanging 0.3-0.6 m, resting on the wall tops (its underside touches
them). Chimney: a stack from the ground or the wall, running up past the roof
surface with no gap where it passes; its cap stands 0.6 m above the highest
roof within 3 m, which near the ridge means the ridge cap, not just the slope
it passes through (measure that in an `a.dim`). Collision: walls as
separate boxes around the door, so the doorway stays open.

**Log cabin**: `a.log_walls("logs", width, depth, height, log=0.24-0.3,
openings=[("front", -0.5, 0.5, 0.0, 2.1), ("left", -0.4, 0.4, 0.9, 1.6)])`
does the corners (courses alternate half a log, ends run past the corner,
each log rests on the one below) and cuts the logs at openings against jamb
boards; `g.openings` gives the clear openings (pass them to `a.dim`). Gable
ends: shorter logs stepping in, or a board gable; purlins `a.beam` from
gable to gable resting on the top logs; roof boards on the purlins.

**Modular kit** (`building_module`, 50-500 tris each): wall, wall with door, wall with
window, outer corner, inner corner, floor, roof pieces. A kit piece repeats hundreds
of times in a level, so its budget is a hard limit: make the piece fit it (bigger,
fewer stones; no chamfer on repeated small parts; detail on 2-4 accents), never
add or widen a budget class.
- **One pivot rule for every piece**: each piece belongs to one grid cell (2 m)
  and its origin is that cell's center at floor level: `pivot="cell"` for walls,
  doorways and corners, and the floor tile's `tile` pivot is the same point. A wall
  lies on the cell's -Y edge (its center line from (-1, -1) to (1, -1)), a corner
  closes the cell's (-1, -1) corner with walls on its -Y and -X edges, a floor
  fills the cell. Every piece then snaps to cell centers and turns in 90 degree
  steps; a level designer never has to know which piece uses which anchor. Never
  mix edge-midpoint, vertex and cell-center pivots in one kit.
- **Grid**: every length a whole number of cells; one wall height for all pieces.
- **Stone walls**: `a.masonry_wall((-1, -1, 0), (1, -1, 0), height, depth,
  course=0.4-0.45, stone=0.8-1.0, sink=0.04, openings=[(u0, u1, z_top)],
  lintel=0.3)`: running bond, ends flush on the grid line, lintels seated in the
  wall, about 130-200 tris for a 2 x 3 m wall. Sunk 3-5 cm below the floor top
  so no wall bottom lies flush on the floor.
- **Outer corner**: two masonry walls from the cell corner, bonded:
  `a.masonry_wall("wall_s", (-1, -1, 0), (1, -1, 0), ..., bond=("even", None))` and
  `a.masonry_wall("wall_w", (-1, -1, 0), (-1, 1, 0), ..., bond=("odd", None))`:
  alternate courses run through the corner block, so it is filled, interlocked
  and free of flush overlaps. A plain (non-stone) wall: one box runs half the
  wall thickness past the corner point, the other stops at its inner face.
- **Floor**: a slab exactly one cell, its border top at z = 0 (raised flags
  inside the border are fine).
- **Assemble** a test room with `LAYOUTS` in the same build script (api.md
  "Kit layouts"), every piece at a cell center (odd meters on a 2 m grid) and
  turned 0/90/180/270: the corners, a straight run, the doorway, the floor under
  them. Every `seam crack` is an error, `seam flicker` a warning; look at
  `lowpoly/sets/<layout>.png`.

## Fences, bridges, signs

(`bldg`: a fence segment is `building_module`, 50-500 tris; a gate with its posts,
hinges and latch is `medium_prop`, 100-800; a footbridge or a hanging sign on its
post is `building`, 500-3000.)
Fence segment = grid length, posts as 5-6 sided cylinders or chamfered boxes, rails
as `a.beam` members butted into the posts (`ends=(post_a, post_b)`) with a slight
lean, ends where the next segment's post sits. Bridge planks: uneven boxes; a plank
that reaches a post is cut to fit against it (`plank.meet(post)`). Railing braces
and truss diagonals go post to post into the corner under the rail (see Joinery).
Gates: a Z brace (`a.beam` from the bottom rail at the hinge side up to the top
rail at the latch side, both ends into the rail and stile corner); the gate
leaf on a hinge bone (`a.hinge(..., edge="-x", axis="z")`) with a 1-3 cm gap
to the latch post and the hinge post. Signs: board box + post, text is not
modeled (decal in engine).

**Hanging sign**: post from the ground, an arm `a.beam` butted into the post
(or lapped on it) with a knee brace double-cut into the corner, two eye
hooks (small `a.links` of one link, or rings) on the arm's underside, two
`a.links` chains from the hooks down to eye hooks on the board's top edge
(the chains' ends pass through the eyes), and the board with a painted or
chunky built icon. Bones: `root`, and `board` with its head on the line
through the arm hooks; bind the chains and board to `board`. `wind_loop`:
`rot` about the arm's axis, 6-10 degrees, integer frequency, with a smaller
second harmonic; check the board clears the post at full swing. Worked example:
`assets/examples/bldg_bridge_a.py` (arched footbridge: posts, arched rail, braces
butted into the post faces and double-cut under the rail, planks cut to the end posts).

## Joinery (braces, struts, rails, rafters, rungs, legs)

Any straight member whose end bears on another part is joined the way a
carpenter would join it: the end cut to the face it meets and sunk into it, so
the seam is one clean line from every side. Build such members with
`a.beam(name, start, end, size, color, ends=(at_start, at_end))`; aim each end at
the face (or the corner) it joins, the kit stretches or trims the member onto it.
Fix any other straight part (a box post, a cylinder leg) with `part.meet(target)`.

| Joint | Where | Build |
|---|---|---|
| Butt | brace foot on a post, strut on a wall, rung between ladder rails, fence rail into a post, joist on a beam, rafter foot on a wall plate | `ends=(post, None)`: end on the face, sunk `embed` (1 cm) |
| Corner (double cut) | diagonal brace into the corner of a post and a rail, knee brace under a beam and against a post, rafter head under a ridge beam and against a king post | `ends=(..., [post, rail])`: the end is cut on both faces; aim the end point at the corner |
| Lap | X-brace laid across the face of posts, batten across planks, cleat on a door | place the member on the face, sunk 5 mm into it, `joint="lap"`: the end is cut flush with the target's far edge |
| Plain cut | leg foot standing level, rafter tail cut plumb at the eave, miter where two members meet end to end | a normal instead of a part: `ends=((0, 0, 1), post)` = level foot; `(1, 0, 0)` = plumb; the bisector normal for a miter |
| Rest on | beam lying on posts, plank on stringers, crossbeam under stringers | no cut needed: let it overlap the support 5-10 mm; a gap under a resting member reads as floating |

```python
# railing bay: diagonal from the foot of the outer post into the corner under the rail
br = a.beam("brace_f0", (x_outer_face, y, deck + 0.1), (x_inner_face, y, rail_bottom),
            size=(0.06, 0.075), color="wood", ends=(post_outer, [post_inner, rail]))
br.paint_where(lambda c, n: n.z > 0.5, "wood_light")

# ladder: rungs butted into both rails
for i in range(6):
    z = 0.3 + 0.32 * i
    a.beam(f"rung_{i}", (-0.25, 0, z), (0.25, 0, z), size=0.05, sides=6, color="wood",
           ends=(rail_l, rail_r))

# a box post that stops short of the beam above it
post.meet(beam)
```

Rules of thumb:
- Members are thicker than life (4-8 cm for a footbridge brace) and every joint
  shows its cut: games read construction from these lines.
- Hardware sits on the joint, not near it: a bolt head or peg goes on the face
  where the member meets the post, rope lashing wraps the crossing.
- Aim, don't measure: the end point only has to be near the face, not on it. If
  the build says a member "does not point at" its target, the end is aimed
  past the part; if it "runs almost parallel", the member lies along the face
  and wants `joint="lap"`.
- Read every `open joint` warning: each names the member, the end and the gap.
  Fix it with `ends=` or `.meet()`, or state why the gap is meant (a rope
  bridge's hanging planks, a broken fence).

## Containers and furniture

(`small_prop`/`medium_prop`, pivot bottom center; lids at the hinge) Chests =
`assets/examples/prop_chest_a.py`. Make 2-3 variants; never every crate identical.

- **Barrel**: one `a.lathe` of 8-10 sides whose profile bulges (heads 85-90%
  of the belly), with the head recessed 2-3 cm below the stave tops (profile:
  ... -> stave top -> step in -> head -> center); hoops as `a.ridge` around
  the body (they hug the bulge at their height) or as short lathe bands whose
  radius is the profile's at that height plus 5 mm; stave lines as faint
  vertical color bands or `a.ridge`. Variants: size, open/lidless, a missing
  hoop, a tilted lid, color.
- **Crate**: a frame (corner posts or edge battens) and boards that span
  between frame members and touch at least two of them; boards 1-2 cm proud of
  the frame or flush inside it, never coplanar with it (flicker). Variants:
  board count, a diagonal brace, an open top, a broken board, size.
- **Table and chairs**: legs from the floor up (`a.beam((x, y, 0), (x, y,
  top_z), ends=((0, 0, 1), top))`), aprons between the legs under the top,
  stretchers low between the legs; the top resting on the aprons. Chair: legs,
  seat, back posts continuing from the back legs, a back rail or slats. Check
  the chair tucks in: the table's apron bottom above the chair seat, the
  chair's back under the top edge (a second asset placed under the table in a
  `LAYOUTS` entry shows it). `a.dim` the top height, seat height and their
  difference.
- **Cupboard**: carcass from panels (sides, bottom, top, back, a face frame),
  standing on a plinth; doors as boards inside the face-frame openings with
  even 0.5-1 cm reveals, each on a hinge bone at its outer edge (`a.hinge`);
  handles as small built knobs or bars; the drawer a 5-piece box behind its
  front, inside the carcass with 0.5-1 cm play, sliding out on a bone (`loc`
  -Y, 50-80% of its depth) in its own clip. Clips: `open` (both doors 95-105
  degrees, outward, not into each other) and `drawer_open`.

## Wells and carts

**Well**: `a.masonry_ring(center, radius 0.6-0.8, height 0.7-0.9)` (staggered
wedge stones), a cap ring of boards or flat stones on top, two posts standing
on the wall top (or from the ground, outside the wall) carrying a small gable
roof that rests on them. The windlass: an axle `a.beam(..., sides=8)` that
passes through both posts, a drum (`a.cylinder` around the axle between the
posts), a crank (an arm and a handle) on one axle end outside a post. Rope: a
few turns wound on the drum (short `a.tube`s around it), then a `tube` hanging
straight down into the opening to the bucket's handle (the end passes through
it). Bucket: tapered `lathe` with an iron band and a bent handle `tube`, hanging
inside the opening clear of the wall, its top below the wall top. If the
windlass turns, its bone head is on the axle line.

**Hand cart**: bed (a frame of beams and floor boards), two handles running
forward from the bed, an axle across under the bed, two `a.wheel`s on the axle
ends with `center.z = radius - 0.005`, the axle through both hubs. A leg or prop
under the handles' front end so the cart stands level. Bones: `root`, `wheel_l`,
`wheel_r` (heads at the wheel centers, along the axle); `spin_loop` with
`interp="LINEAR"`: `rot` 360 degrees about the axle per loop, both wheels the
same way. Keep 3-5 cm between the wheels and the bed.

## Tools and weapons

(`tool`, 60-600 tris, pivot `grip`: the origin is where the hand holds it)
- Model upright: handle along **+Z** from the grip, the working end (pick, blade,
  head) up top, its front/striking side toward **-Y**. Then a hand socket with
  `rot=(90, 0, 0)` holds it pointing forward; adjust the socket, not the tool.
- Handle: 6-sided tapered cylinder or bent `tube`, 1.5-2x real thickness (a 3.5 cm
  real handle becomes 5-6 cm), a grip wrap as a color band, a knob at the end.
- Head: `a.prism` from the side profile (trace the identifying silhouette), 4-8 cm
  deep, `chamfer=True`; oversize the working part 20-30%.
- **Pickaxe**: handle 0.8-0.9 m; head = curved double pick profile (one side pointed,
  other side chisel or point) about 0.5-0.6 m wide, slightly curving down at both ends,
  `iron`/`steel` with a `steel` edge highlight via `paint_where`; a wedge/collar box
  where head meets handle. Grip at 15-25% from the bottom.
- Axe, hammer, shovel, sword, bow, staff: same rules. Blades are never paper-thin edge-on.
- The holding hand is `a.hand(..., pose="fist")` with the socket inside the fist, so
  the handle visibly passes through it; carried on the shoulder reads strongly for
  heavy tools (pickaxe, shovel, axe). Pose that arm out from the body: the elbow
  beside the ribs (not in the belly), the forearm angled out so it clears the torso
  by 1-2 cm, and the fist in front of the shoulder, clear of a beard or hair that
  hangs there (widen the elbow or shorten the beard). Check `pressed in at rest`.
- Held items get no animation of their own; the character's clip moves them.
  Dropped/world versions are pickups (below).

## Pickups

Very simple, strong color, oversized (1.3-2x), readable at pickup distance. Build it
around 0,0,0 with `pivot="center"` so it spins in place. idle_loop: bob + linear
turn (animation.md). A world version of a tool (pickaxe lying on the ground) is a
separate asset name (`tool_pickaxe_iron_pickup`) so the held tool keeps its grip pivot. Coins: 6-8 sided cylinders; gems: subdiv 0 blobs or
octahedra in `ice`/`red`/`glow`.

## Accessories (hats, helmets, backpacks, capes)

(`acc`, 20-400 tris, pivot `socket`) Accessories attach to sockets defined by the
style's humanoid contract, so one hat fits every standard character.
- **Hats**: model the rim center at (0, 0, 0) = the `hat` socket, opening radius at
  least `style.humanoid.hat_inner_radius` (it must clear the box head's corners), crown
  above. `a.lathe` profile: rim underside -> folded rim edge -> brim top -> band ->
  crown -> tip; `caps=(False, True)` (open bottom, the head fills it). Straw hat, top
  hat, wizard hat (tall bent cone: lathe + `lean`), hard hat (lathed dome + brim +
  lamp in `glow`; its crest and side ribs are `a.ridge(name, on=dome, path=[points
  over the dome from brim to brim], width=0.03-0.05, height=0.015-0.025)`, which
  hug the curve all the way down, never boxes or fins placed at a guessed height),
  cap (half-dome + flat bill prism), crown (jagged lathe ring, `gold`, gems).
- **Bands, trims and ribs on any curved accessory** follow the surface with
  `a.ridge`, or are a painted lathe band (`paint_where` on the band faces), which
  follows the shape by construction. Check `closeup.png` from both quarters.
- **Helmets**: same contract; leave the face open.
- **Backpacks / quivers**: socket `back` on the spine or chest bone (never the
  hips: it would not follow the torso); pivot where it touches the back. The
  pack's front face 0.5-1.5 cm off the back, straps as `a.strap` over the
  shoulders and under the arms with `out` pointing away from the body, 0.5-1.5
  cm off the surface they follow. Budget `accessory` (20-400) like any worn
  item: sack 12-40 tris (box, no chamfer), flap 12-20, a 6-sided bedroll
  24-36 with 2 ties, 2 pouches about 24 each, 2 straps of 4-6 segments 60-100,
  buckles as 4-sided studs: about 300-380. Drop a pouch or the mug before
  reaching for a bigger class.
- Fit check: equip it on the reference character in the same build script
  (`a.equip`) and give that character a walk. The build reports `fit` errors
  when the body pokes out through a worn item that covers it (a head through a
  hat: widen the opening) and warnings when an item sits more than 1.5 cm deep
  in the body, `collision` errors when a moving limb passes into it, and the
  `fit` list in report.json with every contact's depth. Look at the preview
  and closeup sheets from every side as well.

## Characters (NPC / player)

(`char`, 500-5000 tris, aim 600-1500; pivot between the feet) See
`assets/examples/char_villager.py` for the full pattern.
- **Silhouette first**: one distinguishing shape per character (hat, tool, hair mass,
  cape, belly). Shape language: round = friendly, square = sturdy, triangle = danger.
- **Proportions**: the style's humanoid contract (1.6 m, 3.5 heads, box head of fixed
  size, hat socket height). Stick to it so hats, tools and clips are shared. Kids or
  giants: build to the contract, then scale the whole character and say so.
- **Build**: box head (chamfered) with sticker eyes (`ink` boxes on an `eyes` bone for
  blinks), nose block, mouth, brows, ears, blush; hair as chunky boxes and lathed
  locks inside the head's footprint (sideburns below a hat); beards with `a.beard`
  (a volume of hanging locks, never a flat prism slab); lathed torso and hips
  squashed front-to-back; limbs as 6-sided tubes; ball joints (subdiv 0 blobs) at
  shoulders, hips, elbows, knees.
- **Hands**: `a.hand(name, "l", at=wrist, size=0.15-0.18)`, big (stylized), thumb
  forward, palm toward the body; `pose="fist"` for the hand that holds a tool (the
  handle passes through it); `cuff_color` for gloves or a sleeve cuff. Build the left
  hand and mirror it. Never a bare blob: it reads as a gem.
- **Feet**: `a.boot(name, at=(x, 0, 0), length=0.24-0.3, width=0.12-0.14)`: sole,
  sloped toe and shaft as separate shells; `cuff_color` for a turned-down top; height
  under 0.13 for shoes.
- **Clothing = layers with edges, not paint.** Shirt and trousers are the body parts'
  color; everything with an edge in reality is a thin layer on top:
  `torso.shell("bib", lambda c, n: n.y < -0.45 and c.z < 1.0, "cloth_blue")` for a
  bib, vest, apron or back panel (it stays on the torso's bone); `a.strap` for
  suspenders, belts, bag straps and bandoliers; short wider cylinders for sleeve and
  trouser cuffs; a lathe ring for a collar; small gold boxes for buttons and buckles;
  a pocket as a raised `a.ridge` plate with a flap (never a dark box: dark
  marks read as holes). `assets/examples/char_villager.py` shows all of them.
- **Hats and helmets**: lathe the shell; crests, ribs and bands with
  `a.ridge(name, on=shell, path=[points over the dome], width, height)` so they
  follow the curve exactly; brims and visors as prisms. Look at `closeup.png`.
- **Budget**: a detailed NPC lands at 1,500-3,000 triangles; spend them on the
  ladder above, not on more sides on the limbs.
- **Rig**: the 17-bone humanoid (animation.md). Sockets `hat`, `hand_r`, `hand_l`
  (+ `back` if needed). `capsule_hint(radius ≈ half shoulder width + 0.05, height)`.
- **Player vs NPC**: players get the fuller clip set and a little more detail on the
  face; NPCs idle + walk (+ talk/wave).
- **Archetypes as games show them** (check the game references; they win over
  reality): miner = stocky, big bushy beard and moustache (`a.beard`), hard hat with a front
  lamp (a band and lens, no cords or belt batteries) and ribs that follow the
  dome, pickaxe on the shoulder, maybe a lantern or ore sack (no soot smudges:
  they read as holes); farmer = straw hat, overalls in
  `cloth_blue`, pitchfork or basket; blacksmith = leather apron, big forearms,
  hammer; knight = helmet, tabard in an accent color, sword and shield; merchant
  = apron, round belly, coin pouch; wizard = tall bent hat, long beard, robe as a
  flared lathe hiding the legs (animate the robe with a swing bone), staff.
  Stylize like games do: head, hands, feet, beard and gear 1.2-1.5x; thick
  brows; chunky props. Drop real-world clutter (cords, small buckles, labels).

## Animals and creatures

(`crea`, 300-3000 tris; pivot between the feet) Anatomy errors are the common failure:
- **Quadruped legs are not human legs bent backwards.** Hind leg is a Z: hip, knee
  forward (high, near the belly), hock back, then the foot. Front legs straighter,
  elbow against the chest, visible joint = wrist.
- **Three masses**: ribcage (largest), pelvis (smaller, tilted), head; block them as
  chamfered boxes or blobs, connect with a neck (longer than you think).
- **Trace the side profile** (`a.prism` for heads, ears, tails), animals are identified
  from the side. Push 2-3 species traits 10-30%: fox = long muzzle, tall ears, big
  tail; rabbit = ears, round body; deer = long legs, slender neck, antlers; bear = mass
  and hump; bird = beak and wing shape.
- **Fur/feathers/scales by silhouette breaks and color patches only**: a few spikes at
  cheeks, chest, tail tip (`cream`/`paper_white` tips and bellies).
- **Origami option** (style level 3): angular sheets with a `back_color="paper_white"`
  underside, sharp ear/tail points.
- **Legs**: 4-6 sided tubes, a block for paws/hooves; joints get blobs.
- **Rig and clips**: animation.md (quadruped, bird, fish, snake). Ears and tails carry
  the character: give them their own bones and overlap. Legs of 2-3 bones each
  (upper, lower, paw), all carried by the pelvis bone, so `ground="pelvis"` can
  keep the paws on the floor in walks and trots.
- **Fantasy creatures**: two real animals combined (dragon = lizard body + bat wings +
  horse neck). The dangerous part (jaw, claw, tail) is the largest, most contrasting
  shape. Size relative to the player is a design decision: show the scale figure.
- **Slimes / blobs / spirits**: a blob body with 1-2 bones and squash-stretch via scale
  (the one place scale animation is the main motion), sticker eyes.

## Vehicles

(`vehicle`, 500-4000 tris) Body from the side profile (`a.prism`), wheels from
`a.wheel` (or 12-16 sided cylinders) on their own bones with heads on the axle
(spin_loop with `interp="LINEAR"`), doors on hinge bones (`a.hinge`). Pivot bottom
center. See "Wells and carts" for a cart.

## Kits and variants

- Design in sets around a place or activity (forest, mine, farm, village). A set shares
  palette, chamfer size, side counts and proportions.
- One build script per set is fine (`ASSETS` list); the set sheet renders them
  together with the scale figure: remove or fix whichever looks like it came from
  another game.
- Cheap variants: seed, palette swap (different `color=` arguments), damaged/open state,
  size class built separately (small, medium, large).
