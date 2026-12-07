# lowpoly_kit API

The library lives in `scripts/lowpoly_kit/`. Build scripts receive an `Asset`
builder `a` and describe the asset; `run_build` turns that into a finished,
validated asset in the open Blender scene.

Contents: Build script shape · Coordinates · Primitives (incl. `a.beam` joinery) · Detail builders · Nature builders · Supporting details ·
Part methods · Rig · Sockets and equipment · Collision · Clips · Motion helpers · run_build result ·
Other entry points · Preview sheets · Reference research

## Build script shape

```python
from lowpoly_kit import wave, cwave, pulse, loop_noise, ease, lerp

ASSET = dict(name="env_oak_a", category="env", budget="tree",
             description="...", pivot=None, seed=None)

def build(a):
    ...
```

Several assets from one script (kits, variants, an accessory + its wearer):

```python
ASSETS = [(dict(name="acc_hat_straw", category="acc"), build_hat),
          (dict(name="char_villager", category="char"), build_villager)]
```

Assets build in list order; build an accessory before a character that equips it.
Variants: `ASSETS = [(dict(name=f"env_rock_{v}", category="env", budget="rock", seed=i), build_rock) for i, v in enumerate("abc")]`,
and read `a.seed` / `a.rng()` inside the build.

`ASSET` keys: `name` (lowercase `prefix_object_variant`), `category` (env, tile,
bldg, prop, tool, acc, char, crea), optional `budget` (class from
style.json `budgets`), `pivot` (base, tile, grip, socket, center; default from
the category), `seed`, `description`.

## Coordinates

- Meters, Z up, the asset faces **-Y**, its left is **+X**. Asset space = armature space.
- Model around the pivot: for `base` assets the ground point under the asset is (0,0,0);
  for `tile`, the tile center at walking height; for `grip`, the hand's hold point;
  for `socket`, the attach point (a hat's rim center).
- `at=(x,y,z)` places a primitive's own origin; `rot=(x,y,z)` is XYZ euler degrees
  about that origin. Everything is baked into vertices: parts never carry transforms.

## Primitives (methods on `a`, each returns a Part)

`color` is a palette name from style.json (`"leaf"`, `"stone_light"`, ...).
`sides` is an int or a size class (`"tiny" "small" "medium" "large" "hero"`);
omitted, it is picked from the radius so round things match across the project.

| Call | Origin | Use |
|---|---|---|
| `a.box(name, (sx,sy,sz), at, rot, color, chamfer=0, origin="bottom")` | bottom center (or `"center"`) | crates, walls, heads, boots, planks. `chamfer=True` = style chamfer |
| `a.beam(name, start, end, size=0.08, color, ends=(None, None), joint="butt", embed=0.01, sides=None, up=(0,0,1), chamfer=0, end_color=None)` | asset space, start -> end | every straight member that joins other parts: braces, struts, rails, rafters, joists, rungs, legs, brackets. `size` = thickness or `(w, h)` (h toward `up`); `sides=n` = round (size = diameter). `ends=(at_start, at_end)`, each `None` (square end), a Part (butt: the end is cut on that part's face, sunk `embed` into it), a list of Parts (corner: cut on each face) or a normal `(x,y,z)` (plain cut through the point: level foot, plumb tail, miter). The member is stretched or trimmed onto the face, so aim the end at it (or at the corner); `joint="lap"` = the member lies across the target's face and ends flush with its far edge. See recipes.md "Joinery" |
| `a.cylinder(name, radius, height, sides, radius_top, at, rot, color, caps=(T,T), offset)` | bottom center | trunks, posts, handles, towers. Tapered with `radius_top` |
| `a.cone(name, radius, height, sides, at, rot, color, base_cap=True, ragged=0, offset)` | base center | pine tiers, roofs, spikes, hats. `ragged` jitters the rim (m) |
| `a.lathe(name, [(r,z),...], sides, at, rot, color, caps=(T,T), offset)` | revolves around local Z | hats, barrels, pots, towers with ledges, mushrooms, bottles. r=0 at an end = point |
| `a.tube(name, [p0,p1,...], radii, sides, color, caps=(T,T))` | asset space | branches, limbs, tails, roots, bent handles, garlands |
| `a.blob(name, (sx,sy,sz), at, rot, color, subdiv=1, jitter=0.12, flatten_bottom=None)` | center | canopy clumps, bushes, joints (subdiv 0), berries. 20 tris at subdiv 0 (a gem), 80 at 1, 320 at 2. Not for hands: use `a.hand` |
| `a.rock(name, (sx,sy,sz), at, rot, color, cuts=5)` | bottom center | rocks with 3-6 big planes, flat base |
| `a.prism(name, [(x,z),...], depth, at, rot, color, chamfer=0)` | profile drawn front-on (XZ), extruded along Y, centered | axe/pick heads, blades, gable walls, ears, signs, lids (rotate it) |
| `a.sheet(name, [(x,z),...], at, rot, color, back_color=None)` | XZ plane facing -Y | leaves, flags, grass blades, wings, paper cut-outs. Two-sided automatically |
| `a.ground(name, (w,d), (nx,ny), color, jitter=0.3, height=0, height_fn=None, at)` | center, z=0 | square tiles/terrain: irregular triangles, seam-safe border |
| `a.hex_ground(name, radius, rings, color, jitter, height, height_fn, at, pointy=False)` | center | hex tiles, same seam rules |
| `a.mesh(name, verts, faces, color, two_sided=False, face_colors=None)` | asset space | anything else; `face_colors` = one palette name per face |
| `a.path_tile(name, kind, width=grid/2, cells=8, color="grass", path_color="path", skirt=0, skirt_color="dirt", relief=(0.025, 0.035), relief_scale=2.2, depth=0.06, bank=0.1, lip=0.02, edge_relief=0.012, bank_color="dirt", shade=None, merge=0.9, rolls=24)` | tile center, grass at z=0 | seam-safe grass/path tiles: kind grass, straight (-Y..+Y), corner (-Y..+X), t, cross, end. The path is sunk `depth` below the grass behind a sloped dirt `bank` with a raised grass `lip`; the grass rolls in a smooth field of gentle hummocks `relief_scale` m long (neighbouring facets tilt alike, so the light changes gradually; `relief_scale=0` = random height per vertex, a noisy light/dark checkerboard the user called "too crowded / too contrast"). `merge` merges that share of inner grass vertices away: larger, irregular, calm facets (the detail goes into the dressing); borders are untouched. `shade=(hollow, top)` paints grass colors into hollows and sunlit tops: they repeat on every copy and draw the grid on a map, so only for one-off hero tiles. Any rotation meets any other tile built with the same cells, width, depth, bank, lip and edge_relief (path edges meet path edges, grass edges grass edges). `cells` must make the path border land on the grid: with a 1 m path on a 2 m tile, 4, 8 or 12. `depth=0, bank=0` = flat painted path. ~200-300 tris with skirt |

`height_fn(x, y) -> z` shapes ground; border vertices take it too, so two tiles built
with the same function on a shared edge meet exactly (slopes, ramps).

Helpers on `a`: `a.seg("medium")` sides for a class, `a.chamfer` style chamfer,
`a.rng("salt")` seeded `random.Random`, `a.style` (the style sheet; `a.style["humanoid"]`),
`a.part(name)`, `a.remove(part)`, `a.tris` running count, `a.note(text)` (reported back).

## Detail builders

The pieces that make a character or prop read as finished. Each returns one
Part; bind it with `.to(bone)` like any other part.

| Call | Origin | Notes |
|---|---|---|
| `a.hand(name, side="r", at, rot, size=0.15, color="skin", cuff_color=None, pose="open", thumb=True)` | wrist; hand hangs down -Z, palm toward the body (+X for the right hand), thumb forward | `pose="fist"` for holding (handle through the fist). `cuff_color` adds a glove or sleeve cuff. `side="l"` mirrors. 40-90 tris |
| `a.beard(name, at, width=head_width, length=0.37, color="copper", dark="bark_dark", light="orange", moustache=True, rot)` | under the nose on the face front: `(0, -head_depth/2, nose_bottom_z)` | bushy beard as a VOLUME: jaw mask standing out of the face, dark round core under the chin, 7 lathed locks (bulging, then pointed) hanging down and forward and flaring out (back row `dark`), moustache tubes in `light`. Stands out of the face in the side views. `length` = reach below the nose (0.2 short, 0.37 chest, 0.55 wizard). Grey: `color="stone_light", dark="stone", light="snow"`. ~330 tris. `.to("head")` |
| `a.boot(name, at, rot, length=0.26, width=0.13, height=0.17, color, sole_color="charcoal", shaft_color=None, cuff_color=None)` | ground under the ankle, toe -Y (ankle 30% from the heel) | sole + sloped toe + shaft. Height under 0.13 = shoe. 70-90 tris |
| `a.strap(name, path, width, thickness=0.012, out=(0,-1,0), color, closed=False)` | asset space | flat band along a polyline; `out` = outward normal of the surface it lies on, a vector or `fn(point)` (e.g. `lambda p: (p.x, p.y, 0)` around a torso) |
| `part.shell(name, where, color, thickness=0.012, gap=0.004)` | on the part | layer from the faces where `where(center, normal)` holds, pushed out and thickened, same bone as the part: bib, vest, apron, collar, belt band, shoulder pad, roof trim |

## Nature builders

Dense, detailed environment pieces in the project style. Each returns Parts
like any primitive.

| Call | Origin | Notes |
|---|---|---|
| `a.trunk(name, height, radius, top_radius=0.55r, roots=5, flare=1.3, flare_height=2.8r, root_depth=0.16, bend=(dx,dy), rings=auto, jitter=0.07, twist=0.5, cap=False, color="bark", root_color="bark_dark", at)` | base center | trunk and roots as ONE shell: each root a full, rounded lobe (shoulder, crest, shoulder) that bulges out of the trunk and dives into the soil (no stick roots, no knife-edge fins), one bark color above ground (`root_color` only below it), bark facets from jitter and twist. `.top` = top center. roots < 3 = plain round trunk. 250-450 tris |
| `a.branch(name, start, direction, length, radius, tip_radius=0.4r, segments=4, bend=0.2, kink=0.12, forks=0, fork_at=(0.45,0.8), fork_len=(0.35,0.6), fork_angle=(25,45), sides="tiny", color="bark", under_color="bark_dark")` | asset space | crooked tapered limb arcing up, with `forks` side branches, one part; undersides dark (separates limbs). `.tips` = every branch end (main first) for crown clumps; `.path`. Start it inside the trunk |
| `a.canopy(name, center, size=(sx,sy,sz), clumps=16, tips=(), bones=None, subdiv=1, colors=("leaf_dark","leaf","leaf_light"), big=(0.32,0.54), small=(0.15,0.27), small_share=0.4, jitter=0.15, flatten=None, core=True, low=-0.55, under=None)` | asset space | dense crown: clumps on the branch `tips`, the rest spread over an ellipsoid (big on top, small breaking the outline), `under` hanging clumps (default clumps // 4, at least 4) so the underside is rounded and lumpy from the side, and a round dark core inside; shaded dark (inside, undersides) -> mid -> light (sunlit tops). Never cut a tree crown flat (`flatten` is for bushes on the ground). `bones={bone: anchor}` binds each clump to the nearest anchor. Returns clump parts (`<name>_NN`, `<name>_core`), each with `.center`. ~60-80 tris per big clump |
| `a.dress_tile(tile, stones=7, tufts=9, flowers=3, pebbles=4, margin=0.15, name=None, stone_colors, tuft_colors, flower_colors, stem_color, pebble_colors, tuft_blades=(4,6))` | on the tile | dressing for a `path_tile` part as one part of separate shells, made with the supporting-detail builders below: lit stones lining the path edge in clusters, two-tone curved tufts along the verge and in clumps, petal flowers in one color per clump, pebbles on the path; all `margin` inside the border (tiles still meet), seeded by name (variants differ). 600-1,100 tris |

## Supporting details

Small pieces as game packs model them: a real shape and two tones, never a
single-color lump or a painted patch. Each returns one Part (bind it with
`.to(bone)`); the tone helpers `a.lighter(color)` / `a.darker(color)` give the
palette neighbor one value step away.

| Call | Origin | Notes |
|---|---|---|
| `a.tuft(name, at, height=0.22, blades=6, spread=0.08, width=0.045, lean=0.4, color="grass_dark", tip_color="auto", rot)` | base | curved, tapering, twisted closed blades, tips one step lighter (`tip_color=None`: one color). ~10 tris a blade |
| `a.flower(name, at, height=0.2, color="rose", center_color="yellow", stem_color="grass_dark", leaf_color="grass", head=0.12, petals=5, leaves=2)` | base | curved stem, leaf blades, cupped star head with thick petal tips and a raised center, tilted. ~70 tris. Plant clumps of one color |
| `a.stone(name, (sx,sy,sz), at, rot, color="stone", top_color="auto", cuts=6, moss=None, sink=0.3)` | bottom center, sunk `sink` x height | faceted stone, lit top, darker underside; `moss="leaf_dark"` adds a raised moss patch on top. 30-60 tris |
| `a.mushroom(name, at, size=0.12, cap="red", spots="paper_white", stem="cream", gills="cream", n_spots=3, lean=random)` | stem foot | bulged stem, domed cap with turned rim, gills, raised spots (`n_spots=0` + `cap="wood_light"` for a brown one). size = cap diameter. 100-140 tris; groups of 2-3 sizes |
| `a.acorn(name, at, size=0.12, color="ochre", cap="bark", rot, n=1)` | stem (twig) top, hangs -Z | egg-shaped nut with a dark tip under a wider, domed, bumpy cup with an overhanging lip, bent stalk; `n=2-3` = a cluster fanning from one twig (caps touch, never cut). On the ground: `n=1, rot=(80-100, 0, any)`, z = 0.3 x size. On a 5-6 m tree size 0.28-0.35. ~95 tris each |
| `a.fruit(name, at, size=0.2, color="red", stem="bark", leaf="leaf", rot)` | stem top, hangs -Z | faceted body with a top dimple, stem, leaf (`leaf=None` for none). ~40 tris. Apples, oranges, plums |
| `a.moss(name, at, (sx,sy,h), on=None, normal=(0,0,1), color="leaf_dark", top_color="auto", sink=0.35)` | base center | raised moss (or snow) patch of a few low domes; `on=part` snaps it to that part's surface nearest `at` and follows its facing and bone. Use instead of painting moss |
| `a.ridge(name, on, path, width, height=0.015, across=2, samples=auto, sink=0.004, taper=0.2, color=None)` | asset space | raised strip that FOLLOWS the surface of part `on`: hat crests and ribs, bands, seams, trims, piping. `path` is a polyline near the surface (snapped onto it); the strip stands `height` above the surface everywhere and its base is sunk `sink`, so it never floats or hides behind a curve. `color=None` = the surface's color. Patch or pocket: a 2-point path, `taper=0`, `across=3` |

## Part methods (chainable)

- `.move(x, y, z)` · `.rotate(x, y, z, pivot=(0,0,0))` · `.scale(s or (x,y,z), pivot)`
- `.lean(dx, dy, z0=None, z1=None)` shear that grows with height: the hand-made lean.
- `.jitter(amount, seed=None, axes="xyz", keep_below=None, only=fn(co)->bool)` imperfection.
- `.paint(color)` · `.paint_where(fn(center, normal)->bool, color)` · `.paint_top(color, min_dot=0.6)`
- `.copy(name)` · `.mirror("X", name)` (left -> right) · `.bounds()` · `.tris`
- `.meet(*targets, end=None, joint="butt", embed=0.01, end_color=None)` cut a straight part's
  end (box post, cylinder leg, a beam) to the faces it joins, like `a.beam`'s `ends`: stretched if
  it stops short, trimmed if it runs in. `end` = a point near the end to cut (default: the end
  nearer the targets; required for a plain cut with a normal). Several targets = a corner.
- `.to(bone)` rigid bind (weight 1.0) · `.to_chain([bones])` smooth weights along a chain

Faces that end up non-planar (jitter, bent tubes) are triangulated at finalize.
Every face needs a color: an unpainted part stops the build with its name.

## Rig

```python
a.bone(name, head, tail, parent=None, roll=0, deform=True)
a.chain("tail", [p0, p1, p2, p3], parent="pelvis")   # -> ["tail_1", "tail_2", "tail_3"]
```

Bones are unconnected (they can rotate, move and scale). Once any bone exists,
every part must be bound with `.to()` or `.to_chain()`. The result is ONE mesh
skinned to the armature `<name>_rig` (the asset root): one draw call, max one
influence for rigid parts, at most two along chains.

## Sockets and equipment

```python
a.socket("hand_r", at=(x,y,z), bone="hand_r", rot=(90,0,0))   # empty <name>_socket_hand_r
a.equip("acc_hat_straw", "hat")    # linked duplicate of an already-built asset, parented to the socket
```

Socket +Z is the direction whatever attaches points "up/out" (a hat's up, a
held tool's handle direction). Equipped items are separate objects named
`<name>_equip_<asset>`; delete them to export the bare character.

## Collision

`a.collision_box((sx,sy,sz), at, rot)` · `a.collision_cylinder(radius, height, at, sides=8)` ·
`a.collision_hull(parts=None)` · `a.capsule_hint(radius, height)` (characters and creatures:
stored as `capsule_radius` / `capsule_height` on the root, no mesh).
Collision meshes are named `<name>_col-colonly` (Godot reads the suffix), wire display, never rendered.

## Clips

```python
a.cycle(clip, frames, pose_fn, keys=None, step=None, primary=False)   # looping; "_loop" appended
a.clip(clip, {frame: pose, ...}, interp="BEZIER", primary=False)      # one-shot, pose to pose
```

A pose is `{bone: {"rot": (x,y,z) deg, "loc": (x,y,z) m, "scale": s or (x,y,z)}}` in
**armature axes** (not bone-local). Bones left out are keyed at rest, so every
clip keys every bone. `pose_fn(t)` gets `t` in [0, 1); the end key is copied from
the start, so loops are seamless when the motion uses integer frequencies.
`step=2` keys every 2 frames with constant interpolation (stop-motion paper feel).
Rotation sign guide: +X tips an up-pointing bone forward (-Y) and swings a
down-pointing limb backward. See animation.md.

Each clip becomes action `<asset>_<clip>` on its own muted NLA track named
`<clip>`; the primary clip is the active action so pressing Play shows it.

## Motion helpers (`from lowpoly_kit import ...`)

`wave(t, n=1, phase=0)` sin · `cwave(t, n, phase)` cos · `pulse(t, center, width)` smooth 0..1
bump, loop-aware (blinks, twitches) · `loop_noise(t, seed, octaves=3, amp=1)` seamless wobble ·
`ease(x)` smoothstep · `lerp(a, b, t)`.

## run_build result

```python
result = lp.run_build(path, only=None, previews=True, clips=True, export=True,
                      validate_export=True, replace="unchanged", save=False)
```

`previews`: `True` all sheets + clip filmstrips and clip videos (final runs), `"quick"`
preview + silhouette sheets only (iteration passes), `False` none. `export`:
write `<asset>.glb` and `<asset>.blend` into `lowpoly/assets/<asset>/` (with
`False` only a temporary glTF dry run is checked).

```
{"ok": bool, "error"?, "assets": [{
   "asset", "build_error"?, "traceback"?,
   "errors": [...],           # must be fixed
   "warnings": [...],         # fix, or have a reason to keep
   "stats": {tris, verts_blender, verts_gpu_est, colors, materials, dimensions_m,
             bounds_local, slot, budget, sliver_tris, max_valence,
             face_area_p10_p90_ratio, bones, max_influences,
             clips: [{clip, frames, seconds, loop, loop_seam_error, motion_range_m}],
             collision, sockets, open_joints},
   "export": {tris, verts, collision_tris, animations, materials, file_kb, nodes, path},
   "files": {"glb": "<path>", "blend": "<path>",
             "previews": {"preview", "wireframe", "silhouette", "game_camera",
                          "scale", "palette", "closeup": "<png>"},   # "ERROR ..." if one failed
             "filmstrips": {clip: "<png>"},
             "videos": {clip: "<mp4>"}},
   "preview_error"?: {...}}],
 "set_sheet"?: "<png in lowpoly/sets/>"}
```

`open_joints` counts member ends left open, each also a `warnings` entry
("open joint: 'brace_f0' (end toward -X) meets 'post_f0' cut square, one side
stands 14 mm off its face ..."): a straight part (3x longer than wide, over
12 cm) whose end stops 1-6 cm short of a part it points at, or touches it at one
side and stands off at the other. Ends buried in what they join or in the
ground (base and tile assets) are closed. Fix with `ends=` / `.meet()`.

`replace="unchanged"` refuses to overwrite an asset that was edited by hand
since it was generated (its mesh fingerprint changed). Ask the user before
`replace="force"`.

## Preview sheets

In `lowpoly/assets/<asset>/previews/`, each with a title bar (name, triangles,
size) and labelled panels. Views follow Blender's: FRONT from -Y (the side the
asset faces), BACK from +Y, LEFT from -X, RIGHT from +X.

| Sheet | Panels |
|---|---|
| `preview.png` | front, back, left, right (10 degrees up), top, 3/4 game view; beauty render |
| `wireframe.png` | the same six, clay with a dark wire; title adds the vertex count |
| `silhouette.png` | front, back, left, right straight on, top, 3/4; black on white |
| `game_camera.png` | perspective game camera (style `preview.game_camera`: elevation, fov, `screen_width_m` across `screen_px`) from front, back, left, right, top-down and 3/4, cropped at true screen pixel size |
| `scale.png` | front and right beside the 1.75 m figure with meter lines, top on the 1 m grid with grid cells centered on the pivot, 3/4 with the figure on a floor grid |
| `palette.png` | 3/4 color, the same in grayscale (value check), swatches used with hex and area share |
| `closeup.png` | 2x crops of the 3/4 view from the front-quarter and back-quarter: top, middle, bottom (tiles: one end, middle, other end). The detail check: trims that do not follow a curve, dark marks that read as holes, seams at roots, floating pieces |
| `clip_<clip>.png` | 8 evenly spaced poses from the game camera; title has length and loop/one-shot |
| `clip_<clip>.mp4` | the clip playing at real speed from the 3/4 game view, looped twice, 540 px (encoded by Blender itself, no ffmpeg needed) |

## Other entry points

- `lp.init_project(project_dir)` creates `lowpoly/{style.json,builds,assets,sets}`.
- `lp.list_assets()` generated assets in the open file: category, tris, clips, slot, build script.
- `lp.validate(name, project_dir)` re-run checks after manual edits.
- `lp.export_asset(name, project_dir)` rewrites `<asset>.glb` and `<asset>.blend` (after hand edits).
- `lp.render_previews(name, project_dir, sheets=None)` re-renders the sheets (all, or a list such as `["preview", "scale"]`).
- `lp.preview_clip(name, clip, project_dir, frames=8)` · `lp.preview_video(name, clip, project_dir)` · `lp.preview_set([names], project_dir, out_name)` (into `lowpoly/sets/`).
- `lp.remove_asset(name)` deletes one generated asset from the scene (ask first).

## Reference research (scripts/refs.py)

Background Blender, independent of the open scene. Game art first:

```bash
"$BLENDER" -b --factory-startup -P <skill>/scripts/refs.py -- --out <project>/lowpoly/assets/<asset>/refs \
    --game "<object as games name it>" [--category <sketchfab category>] \
    [--page <asset store / game page url>]... [--image <direct image url>]... \
    [--real "<exact real object>"] [--n-game 10] [--n-real 3] [--max-faces 12000]

# drop off-target pictures and/or add pages, rebuild the sheet without searching again
"$BLENDER" -b --factory-startup -P <skill>/scripts/refs.py -- --out <dir> --resheet --drop G4,R2 [--page <url>]...
```

Writes `refs.png` with three sections and the images:
- **G1..** game assets: Sketchfab models tagged low poly (then any), most
  liked, ranked by object words in name (x2) and tags (class words like
  "character" or "tree" count a quarter), with face counts. `--category`:
  characters-creatures, nature-plants, architecture, weapons-military,
  furniture-home, animals-pets, cars-vehicles, places-travel, food-drink.
- **W1..** game art from your web search: each `--page` adds its preview
  image (og:image); itch.io pages add up to 2 screenshots. Works for itch.io,
  Kenney, Quaternius, many stores; JS-only pages may have none (then pass
  `--image` with a direct image url).
- **R1..** optional real photos (Wikimedia Commons / Openverse), for function
  and proportions only.

`sources.json` keeps kind, title, author, license, page and face count per
picture. Prints `LOWPOLY_REFS {json}` with the sheet path, labels, counts,
failures and notes.
