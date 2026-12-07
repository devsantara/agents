---
name: lowpoly
description: Create game-ready faceted low poly 3D assets directly in Blender through the Blender MCP, in a paper-like style (the stone tower diorama look) - trees (oak, pine, Christmas tree), bushes, rocks, ground tiles, buildings, bridges, fences, props, chests, tools and weapons (pickaxe, axe, sword), hats and other accessories, NPC and player characters, animals and creatures - designed the way games show them (researched from game asset packs and low poly game art first, real photos only for function), dense with supporting detail, with one shared palette material, budgets, correct pivots, rigs, collision and idle/walk/wind/open micro-animations, validated, delivered as .blend + .glb per asset with wireframe, silhouette, game camera, scale, palette, turnaround and close-up preview sheets and an MP4 per animation clip. Use this whenever the user wants any 3D model, game asset, prop, character, creature, environment piece, tile set or asset animation made or changed in Blender, even when they only say "make me a tree", "I need a pickaxe for the game" or "add an idle animation to the fox", and when they ask to tweak an asset this skill built earlier.
---

# Low poly assets

Build assets in the faceted, paper-like low poly style of
`references/low-poly-3d-game-art.md` (read its "Focus style" section once if you have
not), directly in the user's open Blender via the Blender MCP. Every asset ends
as three things: the asset in the user's scene, its deliverable files
(`<asset>.blend` source and `<asset>.glb` game file) and its preview sheets
(six views plus a close-up; animated assets also an MP4 per clip), all in
`<project>/lowpoly/assets/<asset>/`, plus a short report.

You are the game artist here, not a modeler copying reality. The target is
how good games and asset packs show the object: the archetype players
recognize at a glance, stylized and pushed, rich with small supporting
details, attractive at the size the player sees it. Real photos only check
function and proportion. So research game art before any geometry, and
judge the result from rendered previews next to those references, never
from the code alone.

Consistency across a set comes from `lowpoly_kit`, a small library in
`scripts/` that enforces one palette, one material, one shading model, one
set of side counts, pivots and proportions in code, and builds the dense
nature pieces (trunks with roots, branches, crowns, dressed ground tiles)
the same way every time.

## How it works

1. You research the object (step 1) and save the reference sheet with the asset.
2. You write a short build script per asset (or per set) in
   `<project>/lowpoly/builds/<category>/<asset_name>.py`.
3. One MCP call runs it. The kit builds the parts, joins them into one flat-shaded
   mesh on the shared palette atlas (one material), triangulates any non-planar
   face, rigs and keys the clips, adds sockets and collision, puts the asset in its
   own collection on a free showcase slot, validates it against the guide's
   checklist, writes the `.glb` and `.blend`, and renders the preview sheets.
4. You read the report and the sheets, fix, and re-run. Re-running replaces the
   asset and its files in place, so "make it taller" later is a one-number edit.

## Setup (once per session)

1. **Project folder.** The project root is the working directory. The kit keeps
   everything in `<project>/lowpoly/`:
   - `style.json`: the project's style sheet (palette, grid, side counts,
     budgets, humanoid contract, game camera), created from
     `assets/style.default.json` on the first run. Skim it once: you will use
     its color names.
   - `palette.png`: the shared palette atlas.
   - `builds/<category>/*.py`: build scripts, the source of truth.
   - `assets/<asset>/`: `refs/` (research), `<asset>.blend`, `<asset>.glb`,
     `previews/` (the six sheets, a close-up sheet, and per clip a filmstrip and an MP4).
   - `sets/`: one sheet per multi-asset build script, every asset side by side.
2. **Blender.** Call `mcp__blender__get_objects_summary`.
   - It answers: **live mode** (default). Look at what is in the scene. The kit
     only ever creates and replaces objects inside its own `assets` collections
     and a temporary preview scene; never delete, move or edit the user's objects.
     The `.blend` deliverable is written by a separate background Blender, so the
     user's open file is never saved or changed by it.
   - It fails, or the user names a `.blend` that is not open: **file mode** (below).
     Tell the user you are working on the file headless.
3. **Bootstrap snippet** for every live-mode call (`mcp__blender__execute_blender_code`).
   Substitute the absolute skill directory and project path; dropping the cached
   modules picks up any library change:

```python
import sys
SK = "<SKILL_DIR>/scripts"
if SK not in sys.path:
    sys.path.insert(0, SK)
for m in [m for m in list(sys.modules) if m.split(".")[0] == "lowpoly_kit"]:
    del sys.modules[m]
import lowpoly_kit as lp
result = lp.run_build("<PROJECT>/lowpoly/builds/env/env_oak_a.py", previews="quick")
```

**File mode** (no live session): run headless Blender through Bash. Find the
binary with `which blender`, `$BLENDER_PATH`, or
`/Applications/Blender.app/Contents/MacOS/Blender`.

```bash
"$BLENDER" -b path/to/file.blend -P <SKILL_DIR>/scripts/run_headless.py -- <build.py> [--quick]
"$BLENDER" -b --factory-startup -P <SKILL_DIR>/scripts/run_headless.py -- <build.py> --save-as new.blend
```

It saves the file and prints `LOWPOLY_RESULT {json}`, the same dict as `run_build`.

## Workflow for each asset

### 1. Research how games show it (always, before any geometry)

A low poly model can only be as right as your picture of it, and the right
picture is game art: players expect a miner to have a bushy beard and a
helmet lamp, whatever a real miner looks like. Spend a few minutes on this,
even for a "simple" pickaxe or tree.

1. **Game art first.** Web search (WebSearch / web fetch, when available) for
   the exact object as a game asset: "low poly miner character game asset",
   "stylized oak tree asset pack", "low poly grass path tiles". Look on asset
   stores and in games: itch.io, Sketchfab, Kenney, Quaternius, KayKit, Poly
   Pizza, Fab, CGTrader, ArtStation, Synty. Keep the 3-6 best pages that show
   the object itself in a game style, close to the faceted low poly look.
   Skip photos, renders of other topics, and pages where the object is a dot.
2. **Reference sheet.** Run the reference script (background Blender, works in
   live and file mode, about 10 s) with the pages you kept:

```bash
"$BLENDER" -b --factory-startup -P <SKILL_DIR>/scripts/refs.py -- \
    --out <PROJECT>/lowpoly/assets/<asset>/refs \
    --game "miner character" --category characters-creatures \
    --page https://<asset store page> --page https://<game page> \
    --real "miner hard hat cap lamp"
```

   `refs/refs.png` shows G1.. game assets (Sketchfab models tagged low poly,
   ranked by how well name and tags match, with face counts), W1.. your pages
   (their preview images; itch.io pages add screenshots), and R1.. 1-3 real
   photos (optional, for function and proportion only). Read the image. Drop
   anything off target and rebuild without searching again:
   `-- --out <dir> --resheet --drop G4,R2` (add `--page` to add more). Aim
   for at least 5 on-target game references. `--category`: characters-creatures,
   nature-plants, architecture, weapons-military, furniture-home, animals-pets.
   Search terms describe the object only: never a project, company or person name.
3. **Game art notes.** Write them at the top of the build script's docstring:
   - **Archetype**: the 3-5 traits the game references agree on, the ones a
     player reads at 20 m (miner: bushy beard and moustache, hard hat with a
     front lamp, pickaxe on the shoulder, stocky), and how far they push them
     (head, hands and beard 1.2-1.5x, apples 2x).
   - **What games drop** from reality (cords, batteries, small buckles, leaf
     shapes) and what they add (exaggerated silhouettes, color accents).
   - **Supporting details** the references use (tufts and rocks at a tree's
     foot, stones along a path, pouches and patches on a character): your
     detail list for step 6.
   - **Parts** with proportions (crown 1.2x as wide as tall, 20 clumps; fork
     at 35% of the height), colors mapped to palette names, and the
     references you follow (G1, W2) with their face counts against our budget.
   - **Real world**, one or two lines: what keeps it functional (pick head
     with a point and a chisel end, handle 0.8-0.9 m).
   The pictures are study material: learn the shape language, never copy a
   specific model or a recognizable design from another game.

### 2. Brief

Below the game art notes, in the same docstring, fill from the request with
sensible defaults you state rather than questions you ask: what it is and its
role in the game, size in meters, camera distance, does it move, how many
instances, budget class, pivot, clips. Ask the user only when the answer
changes the asset fundamentally and cannot be inferred.

Defaults when the request is silent:
- Style level 1 (faceted flat color). Papercraft level 2-3 only on request.
- Characters and creatures: `idle_loop` + `walk_loop`, sockets, capsule hint.
- Trees, plants, flags, fires: a gentle `wind_loop` / `flicker_loop` (the
  micro-animation that makes a world feel alive). For dense forests mention that
  engine-side shader wind is cheaper and the static mesh works for that too.
- Props with moving parts (lids, doors, wheels, blades): those parts on bones with
  their natural clips (`open`/`close`, `spin_loop`). Static props: no rig.
- Tools and weapons: static, `grip` pivot, ready for a hand socket.
- Accessories: `socket` pivot on the humanoid contract.

Then take the archetype traits from the game art notes and push them
10-30% (more for characters). Abstraction is choosing, not removing: a good
low poly fox is the five features that make it a fox, pushed, dressed with
the small details that make it alive.

### 3. Build script

Start from the closest file in `assets/examples/` and the recipe for its class
in `references/recipes.md`. Copy `assets/build_template.py` for anything else.
The full API is in `references/api.md`; rigs, signs and motion formulas are in
`references/animation.md`.

For characters, creatures and buildings, do a **blockout run first**: primitives
only, at real scale. Proportions and silhouette get decided on the preview and
scale sheets next to the 1.75 m figure and against the references. Refine after.

While iterating, run with `previews="quick"` (file mode: `--quick`): only the
preview and silhouette sheets, about four times faster. The final run (step 7)
renders everything.

### 4. Run, then fix every error

Read `result`. `build_error` means nothing was built (fix the script). `errors`
must be fixed: they are checklist failures (non-planar faces, unpainted faces,
over budget, wrong pivot, broken loop, inside-out shells). Each `warning` needs a
fix or a reason you can state. Useful stats: `tris` against `budget`,
`verts_gpu_est` (what the GPU really gets), `colors` (aim for 3-7),
`dimensions_m`, `open_joints` (members whose end stops short of, or stands off,
the part it joins: each also a warning naming the member and the gap), per
clip `loop_seam_error` (must be 0) and `motion_range_m` (compare with
animation.md's table), and `export.animations` (the clip names the engine will see).

The build also checks how the parts relate (`stats.relations`, `stats.dims`,
`stats.motion`, all detailed in `lowpoly/assets/<asset>/report.json`). These
are the mistakes players notice first and the sheets hide; every one is an
error to fix, not to explain:
- **floating**: a part that touches nothing connected to the ground (or to
  the main part, for tools and hats): a lantern a few cm under its arm, a
  stone above the wall. `part.loose("why")` only for things that really
  float (smoke, a spark, a magic orb).
- **hovering**: a leg, wheel, post or foot that stops just above the floor.
- **dim**: a dimension you declared with `a.dim` is out of its range.
- per clip: **collision** (a moving part passes into another: a door through
  its frame, an arm through the body), **detaches** (a part loses everything
  holding it while it moves), **sinks** (a foot, paw or wheel goes into the
  ground), **wobble** / **bob** (a wheel off its axle, or too few sides).
- **fit**: a body part pokes out through an equipped item that covers it (a
  head through the side of a hat).
Warnings: **poke-through** (a member end sticking a little out of the far
face), **z-fighting** (flush faces in two colors flicker), **unrooted**
branches, **tile edge** dressing, **pivot** (a door or lid turning about
its middle). `report.json` also lists every part's bounds and what it
touches, and per clip each moving bone's pivot, axis and angle, and each
foot's plant share and phase: read it to answer questions the sheets cannot
(does the door swing on its hinge, which feet move together).

### 5. Look at it, next to the references

Open the images with Read. Every sheet has a title bar (triangles, size) and
labelled panels; views follow Blender's (FRONT looks from -Y, the side the
asset faces; RIGHT from +X):

| Sheet (`files.previews`) | Panels | Judge |
|---|---|---|
| `preview.png` | front, back, left, right, top, 3/4 game | shape, proportions, detail, against `refs.png` |
| `silhouette.png` | the same six in black | readability, recognizable outline from every side |
| `wireframe.png` | clay + wire, same six | density even, no tiny-triangle clusters, every edge deliberate |
| `game_camera.png` | perspective game camera from front, back, left, right, top-down, 3/4, at true screen pixel size | does it read at the size the player sees it |
| `scale.png` | front and side with a 1.75 m figure and meter lines, top on the 1 m grid and grid cells, 3/4 with the figure | real scale, footprint on the grid, walk-under clearance |
| `palette.png` | 3/4 in color and grayscale, swatches with area share | one dominant, one secondary, few accents; values separate the forms |
| `closeup.png` | 2x crops of the 3/4 view, front- and back-quarter: top, middle, bottom; last row: LOW (from just above the floor) and UNDERSIDE (floor hidden) | every trim follows its surface, no dark mark that reads as a hole, no seam, nothing floating or buried, details rich and clean; every foot, leg and wheel on the floor; what holds what up |
| `clip_<clip>.png` | 8 poses of each clip from the game camera | motion reads, amplitude, no popping |
| `clip_<clip>.mp4` | the clip at real speed from the 3/4 game view, looped twice (final runs) | timing, smoothness, the loop seam (watch it yourself only if a tool can play it; the user will) |

Put `preview.png` and `refs.png` side by side first: would it sit naturally
in the games and packs you referenced? Is every archetype trait from the game
art notes there and pushed, and does it look as rich as they do?
Then ask the senior artist's questions from the guide's "Design taste" section:
1. Does it read in solid black at game size?
2. Is every plane deliberate, or are there accidental facets?
3. Is the polygon density even, with no cluster of tiny triangles?
4. Is there a hierarchy of one primary form, several secondary forms and rich small detail clustered at transitions, with a few calm areas?
5. Do the values separate the main forms in grayscale?
6. Does it belong next to the project's other assets (side counts, chamfer, saturation)?
7. Does it have character (taper, lean, asymmetry, exaggeration)?
8. Does it serve the game: is its purpose and interactivity readable?
9. Is it attractive: warm, harmonious colors with a dark-to-light value gradient, no large bare surfaces at the game camera?
10. Up close (`closeup.png`): does every rib, band and patch follow its surface, is any dark mark or blob reading as a hole or a leak, is any piece floating or sunk, does every brace, rail and rung meet what it joins with no daylight at the joint, and is every small detail a real little model?
11. Does it work like the real thing: is it the size the player needs (seat, counter and rail heights, door opening, step risers, rung pitch: declare them with `a.dim`), does everything rest on what holds it, does every door, lid and wheel turn on its hinge or axle without passing through anything, and do feet stay planted?

Do at least one improvement pass: first builds nearly always have a proportion,
readability or motion-amplitude problem that only shows in the renders. Stop
when the answers are yes, or after about three passes, and say what you would
still improve.

For a set (several assets, or a new asset joining existing ones), look at the
`set_sheet` or call `lp.preview_set([...], project_dir)`: everything should look
like one game. For a modular kit (walls, floors, fences, tiles), also add
`LAYOUTS` to the build script: the pieces put together on the grid (a
straight run, a corner, a doorway). The run checks every seam (a crack is an
error, flush overlapping faces a warning) and renders
`lowpoly/sets/<layout>.png`; look at it like a level designer would.

### 6. Detail pass

Once silhouette and proportions are right, spend the budget on detail. Game
assets look rich: the user's verdict on bare first versions was "too quiet,
make it denser, with many supporting small details", and that holds for
every class. Low poly means chunky, deliberate pieces, not few of them: the
finished asset next to its blockout should look clearly richer at the game
camera while keeping the same silhouette. Walk the **detail ladder** for the
class in `references/recipes.md`, using the detail list from your notes:

1. **Construction with real edges and depth.** Anything that has an edge in
   reality gets geometry, not paint: roots that grow out of the trunk
   (`a.trunk`), forked limbs (`a.branch`), a dense shaded crown
   (`a.canopy`), a path sunk into the turf with a bank (`a.path_tile`),
   clothing layers (`part.shell`), straps (`a.strap`), hands with thumbs
   (`a.hand`), boots with soles (`a.boot`), planks, stones, trims, frames,
   braces and rails joined into their posts (`a.beam` with `ends`).
2. **Accents that carry meaning.** The archetype's signature pieces (beard,
   lamp, fruit, a gem), buttons, buckles, rivets, pockets, pouches, brows.
3. **Supporting details and story.** Small pieces that place the asset in a
   world, each a small model with its own shape and two tones, the way asset
   packs make them: curved two-tone tufts (`a.tuft`), lit stones with a moss
   patch (`a.stone`, `a.moss`), petal flowers (`a.flower`), spotted mushrooms
   (`a.mushroom`), acorn clusters and fruit with stems (`a.acorn`, `a.fruit`), a
   dressed path (`a.dress_tile`), a raised patch on clothes (`a.ridge`).
   Cluster them at transitions (bases, edges, joints, hems), not evenly. A
   single-color lump or a 6-triangle cone reads "too austere/stiff" (the
   user's words): use the builders, or model the same richness yourself.

Four rules the user's reviews made explicit:
- **Marks are modeled or left out.** Soot, dirt, stains, moss and hollows
  painted on faces, or stuck on as dark boxes and blobs, read as holes or
  leaks at game size (the user on a miner's soot mark: "what is on the shirt
  black ... like an leaks"; on painted moss: "the back root has green things
  that not should exist"). Make moss a
  raised `a.moss` patch, a clothes patch a raised `a.ridge` plate in a cloth
  tone, and leave dirt, soot and hollows out.
- **Signature masses are volumes.** A beard, hair mass, mane or tail is
  built from rounded pieces in depth (`a.beard`, blobs, lathed locks, tubes)
  that stand out of the body in the side views; an extruded cut-out reads
  flat (the user, on a prism beard: "kinda flat than before (the previous
  bread is good)").
- **Details hug their surface.** Ribs, crests, bands, seams and pockets on a
  curved surface are built with `a.ridge(name, on=part, path, width, height)`,
  which snaps them onto it. A flat fin or box at an estimated height floats
  on one side and hides on the other (the user: the hat stripes have "not
  follow the hat shapes/curve so its like a leak"). Check `closeup.png`
  every pass.
- **Members meet like carpentry.** A brace, strut, rail, rafter, rung, leg
  or bracket whose end bears on another part has that end cut to the
  part's face and sunk into it, the way a carpenter fits a brace to a post.
  A box placed from point to point is cut square to its own axis, so at an
  angle one corner digs in and the other stands off: a wedge of daylight at
  every joint (the user, on a footbridge's diagonal rail braces: "not
  connected correctly, the gaps is annoying"). Build members with
  `a.beam(name, start, end, size, color, ends=(post, [post2, rail]))`
  (a list = into a corner) and fix other straight parts with
  `part.meet(target)`; aim the ends at the faces, the kit fits them.
  Every `open joint` warning is a joint to close (recipes.md "Joinery").
- **Everything rests on something, and works.** Each part touches what
  holds it: a mug sits on the table (`part.drop(onto=top)`), windfall fruit
  lies on the ground (`part.drop()`), a cone hangs from its branch
  (`part.drop(onto=tier, up=True)`), a sign hangs on chain links that pass
  through each other (`a.links`). Moving parts turn where the real thing
  turns: a door, lid or gate on its hinge edge (`a.hinge`), a wheel on its
  axle with enough rim sides to roll without bobbing (`a.wheel`), with room
  to move through their whole clip. Walks keep the planted foot on the
  floor (`a.cycle(..., ground="hips")`). Stairs, ladders and stone walls
  have their own builders that get the counts, pitch and bond right
  (`a.stairs`, `a.ladder`, `a.masonry_wall`, `a.masonry_ring`), and so do
  log walls with crossed corners (`a.log_walls`). Declare
  the dimensions that make it usable with `a.dim` (recipes.md "Function
  and fit" has the ranges).

Shade for depth: undersides, insides and crevices one value darker
(`leaf_dark`, `bark_dark`), sunlit tops lighter; it separates overlapping
parts and is most of what makes an asset read as rich instead of flat.
Shading paints whole regions by facing; it never makes a mark, and never
leaves a thin sliver of a region peeking out between overlapping parts (a
lit band showing under the next pine tier reads as a seam: light whole
tiers instead). Paint is for
what is flat in reality: stripes, labels, blush, a band of color.
Organic forms stay full and soft: tree roots are rounded lobes that dive
into the ground (`a.trunk`), a crown's underside is rounded and lumpy
(`a.canopy` hangs clumps under it), never thin fins or a flat cut.
Hero and feature assets (player, named NPC, a feature tree, a dressed tile)
land at 50-90% of their class budget: a character at 1,500-3,000 triangles,
a tree at 1,500-3,200, a dressed tile at 900-1,400. Offer a lighter variant
when many instances are likely. The budget classes in `style.json` are the
project's agreement with its engine: fit the asset to the class its
category names in the recipes (every worn `acc` item, even a big backpack,
is `accessory`) with fewer, bigger pieces and no chamfer on small repeated
parts; never move it to a roomier class, add a class or widen one to make
it pass unless the user asks. Re-run and compare the sheets with the
previous ones.

### 7. Final run and deliverables

Run once more with full previews (the default: `previews=True`, file mode
without `--quick`). Check `files` in the result for every asset: `glb`,
`blend`, the `previews` (six sheets and `closeup`), and per clip one
filmstrip and one video (`files.videos`, `clip_<clip>.mp4`: every animated
asset ships with them), none starting with `ERROR`. Read every sheet of each
asset once more: this is what the user sees.

### 8. Report

Keep it short:
- A table with one row per asset: name, tris / budget, colors, bones, clips (seconds),
  collision, pivot, and where it is (collection `assets/assets_<category>/<name>`).
- The research in 1-2 sentences: the archetype traits and supporting details
  you built from the game references, and which ones (G/W numbers) you followed.
- Design choices made on the user's behalf (defaults, traits pushed), in 1-3 sentences.
- The files, per asset: `<asset>.glb`, `<asset>.blend`, the preview sheets
  (six + close-up), the clip filmstrips and MP4 videos, and `refs/refs.png`,
  as absolute paths.
- If live mode and the user's .blend is unsaved, say so (you do not save the
  user's file unless asked; the asset's own `.blend` is already saved).

## Style rules and why

These come from the guide; follow them and you rarely need to read it whole.
- **Every face planar, flat shaded, matte.** Paper cannot hold a twisted quad;
  smooth shading on a faceted mesh smears. The kit enforces planarity and flat shading.
- **Surfaces curve one way only.** Round things are 5-12 sided prisms, cones and
  lathes; balls are subdiv 0-1 blobs. No domes from dense spheres, no sculpted blobs.
- **Chunky faces, few at a point.** Long thin slivers and many-edge vertices read as
  noise and could never be folded. The checks flag both.
- **Built from parts.** Separate shells that overlap and are glued on (stones on a
  wall, tiers of a pine), not one welded mesh. Small misalignment is allowed; a
  gap where one member bears on another is not (joints are cut to fit, step 6).
- **Thin things are sheets** (leaves, flags, grass, wings), two-sided.
- **Every vertex earns its place:** silhouette, deformation or color break.
- **One shared palette material for every asset.** One draw call, recolor the whole
  game by editing one image, and colors that agree across assets. Never invent
  materials or ad-hoc colors: use palette names; if a color is truly missing, append
  it to the END of `palette.colors` in style.json (swatch positions never move) and
  tell the user.
- **Side counts and chamfer from style.json**, never ad hoc, so round things and
  edges match across the project.
- **Real scale, -Y forward, pivots by class** (base on the ground, tile center,
  tool grip, accessory socket, pickup center). Wrong pivots break kits and animation.
- **Humanoid contract** (`style.json` `humanoid`): shared height, box head size and
  hat/hand sockets so every hat, tool and clip fits every character.
- **Exaggerate thin features** (handles, legs, wrists, blades) or they vanish at distance.
- **Imperfection over symmetry:** lean, taper, jitter, uneven repeats.
- **Rich, not noisy.** Dense supporting detail is the goal (step 6), but every
  piece must be chunky, deliberate and say something about the object. Random
  extra edges, tiny bevels, smooth subdivisions and scattered colors are noise.
  Big surfaces stay calm (large facets on ground and crowns); the richness
  lives in the small modeled pieces on them.
- **Marks are modeled or left out; details hug their surface; members meet
  like carpentry** (step 6). Dark paint patches and stuck-on dark blobs read
  as holes; trims at an estimated height float or hide; a brace cut square
  against a post leaves a wedge of daylight.
- **Warm, lit color.** Warm yellow-greens, earthy browns, one saturated accent;
  every mass shaded dark (under) -> mid -> light (top) with palette neighbours.

## Scene etiquette

- Each asset lives in collection `assets/assets_<category>/<name>`: root is the
  armature `<name>_rig` (or the mesh if static), mesh `<name>`, sockets
  `<name>_socket_*`, collision `<name>_col-colonly`, equipped items `<name>_equip_*`.
  The collection's Instance Offset is the asset's pivot.
- Rebuilding an asset that the user edited by hand is refused (its fingerprint
  changed). Ask before passing `replace="force"`, or build a new variant name.
- Assets are placed on free showcase slots (one row per category), clear of the
  user's objects. Never move the user's things to make room.
- Clips: action `<name>_<clip>` on a muted NLA track named `<clip>`; the primary
  clip is active so Play in the timeline shows it.

## Deliverable files

Written by every run (`export=True`, the default) into `lowpoly/assets/<asset>/`:
- `<asset>.glb`: the game file. One mesh on the palette material (one draw
  call), the rig and every clip as a glTF animation (from the NLA tracks), the
  `-colonly` collision meshes, sockets as empties, equipped items, palette
  texture embedded, pivot at the origin (the collection's Instance Offset).
  Godot reads the `-colonly` suffix and `_loop` clip names directly; Unity and
  Unreal import glb through their glTF importers.
- `<asset>.blend`: the source. Only this asset, at the origin, palette image
  packed, primary clip active and the timeline set to it, NLA tracks kept.
- `report.json`: parts, contacts, dimensions, and per clip collisions,
  ground contacts and moving bones (step 4).
- `previews/`: the six sheets, `closeup.png`, and for every clip
  `clip_<clip>.png` (filmstrip) and `clip_<clip>.mp4` (the clip playing at
  real speed, looped twice, from the 3/4 game view; Blender encodes it, no
  ffmpeg needed). Every animated asset ships with its MP4s.

After a hand edit in the scene, `lp.export_asset("<asset>", "<PROJECT>")`
rewrites both and `lp.render_previews("<asset>", "<PROJECT>")` the sheets.
Equipped items (`_equip_`) export with the character; for a bare character the
user can delete them in the `.blend` and re-export.

## Files

- `references/api.md`: every kit function and the result format.
- `references/recipes.md`: construction recipes per asset class (trees, tiles,
  rocks, buildings, cottages, log cabins, modular kits, fences, gates and
  bridges, hanging signs, barrels, crates, furniture, cupboards, wells, carts,
  tools, pickups, accessories, characters, creatures), joinery (butt, corner,
  lap and plain cuts) and "Function and fit" (sizes a player needs, what rests
  on what, what moves on what).
- `references/animation.md`: rig patterns, axis signs, clip sets, loop math,
  motion formulas, timing and amplitude table.
- `assets/examples/`: worked builds to start from. `env_apple_a.py` (deciduous tree:
  trunk with root lobes, forked limbs, dense shaded crown with a hanging underside,
  apples with stems and leaves, a mossy stone, mushrooms and tufts at the base,
  wind), `env_pine_a.py` (conifer: tiers lit toward the top, hanging two-tone cones,
  wind), `char_villager.py` (detailed humanoid: overalls with straps, a raised pocket
  that follows the bib (`a.ridge`), hands with thumbs, booted feet, face details;
  straw hat accessory, sockets, idle/walk, two assets in one script), `prop_chest_a.py` (hinged lid, one-shot clips, glow),
  `tile_village_ground.py` (seam-safe tile kit: sunken paths with banks, calm
  large-faceted shaded grass, detailed dressing, skirt), `bldg_bridge_a.py`
  (arched footbridge: arched stringers and rail, posts, diagonal braces butted
  into the post faces and double-cut into the corner under the rail, planks
  cut to the end posts, footing stones, lantern).
- `assets/build_template.py`: blank build script with the brief headings.
- `assets/style.default.json`: the default style sheet copied into new projects.
- `scripts/refs.py`: game-first reference research (step 1).
- `scripts/run_headless.py`: file-mode runner.
- `scripts/lowpoly_kit/`: the kit. You call it through `a`; read the source only
  to debug a check: `relations.py` (floating, hovering, poke-through,
  z-fighting, dims, fit and motion checks), `structures.py` (wheel, chain,
  stairs, ladder, masonry, log walls, hinge), `layout.py` (kit layouts and seam
  checks), `joinery.py` (beam ends and the open-joint check).
