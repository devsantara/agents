# Low Poly 3D Game Art: Field Brain

**Focus style:** faceted, paper-like low poly, the look of the stone tower diorama, with true papercraft and origami as its literal form. The focus section below sets the rules for that style; the general sections after it are the supporting craft and should be read through that lens.

## The brief this doc answers

Reading cannot produce ten years of experience. This doc gives the map, the vocabulary, the rules and the review criteria; the eye and the hands come from making and shipping assets against those criteria. The practice section says how.

The original ask was a broad survey. The deeper version changes four things.

**What a senior low poly artist does that the ask left out**

- Writes the style constraints before modeling: triangle budget, texel density, palette, shading model, scale grid. Low poly quality comes from consistency across a set, not from any single asset.
- Judges every asset in the engine, at game camera distance, under game lighting. The Blender viewport is not the product.
- Builds kits, not one-off models: pieces that snap together and share one material.
- Learns by taking shipped assets apart (wireframe, UVs, materials), not by reading descriptions of them.
- Measures: triangle and vertex counts, draw calls, texture memory.

**The rawest material to start from**

- Mesh files themselves. Open CC0 packs (Kenney, Quaternius, KayKit) in Blender and read the wireframe, UV layout and material slots.
- Primary documentation: the Blender manual, the Khronos glTF specification, and the Godot, Unity and Unreal asset pipeline docs.
- Real-world reference (animal anatomy, tools, rock formations, architecture). Copying other low poly art copies its mistakes.
- Breakdowns from people who shipped games, not tutorials aggregating other tutorials.

**Methods and tools**

- Blender poly modeling (box and edge modeling, Mirror, Bevel, Decimate, Weld), Statistics overlay, face orientation overlay.
- PureRef for reference boards; Sketchfab's model inspector for wireframe and UV study.
- Tests: silhouette (solid black), squint or grayscale value check, turntable, game-camera screenshot.
- Engine profiler and the Khronos glTF Validator for technical correctness.

**What shows the result is right, other than you or me**

- Numbers: triangle count against a written budget, draw calls and frame time in the engine profiler, a clean glTF Validator report.
- Other people: a silhouette recognition test on someone who has not seen the asset; critique on Polycount or a similar forum.
- Gatekeepers: store technical requirements (Unity Asset Store, Fab) and studio art tests.
- Side-by-side screenshots against a shipped reference asset in the same scene and lighting.

**The rewritten prompt**

> Build me a working reference for low poly 3D game art that I can model against, not just read. Start from primary material: the Blender manual, the glTF spec, engine pipeline docs, and breakdowns by artists who shipped low poly games. For each asset class (terrain, characters, creatures, props) give the construction patterns, the numeric constraints professionals hold themselves to, and the specific failure modes reviewers look for. Name the Blender tools and settings used at each step. For every rule, say why it exists so I know when to break it. End with a practice sequence whose outputs can be checked by something other than opinion: triangle counts, validator reports, profiler numbers, silhouette tests on other people, and comparison against named CC0 reference packs. Separate what is documented fact from craft convention and from your own inference.

## Focus style: faceted papercraft and origami low poly

The tower image is faceted flat-shaded low poly. It looks as if it could be folded from card, but it has no paper material: no grain, no cut edges, no tabs. "Papercraft" and "origami" style, strictly, mean the scene is rendered as if made of real paper. The two share one geometry discipline and differ in surface treatment, so this doc treats them as one style with three levels.

| Level | What it is | Surface | Example |
| --- | --- | --- | --- |
| 1. Faceted (paper-like) | Flat-shaded planes, flat color, soft lighting | Plain matte color | The tower diorama; most "low poly diorama" art |
| 2. Papercraft | Same forms, rendered as cut and glued card | Paper grain, visible sheet edges, overlaps, slight misalignment | Blender Studio's DOGWALK, Tearaway, Epistory, Paper Cut Mansion |
| 3. Origami | Forms that read as folded from one sheet, no cuts | Thin two-sided paper, crease lines, light crumple | Hirogami; Epistory's monsters |

Start at level 1. Level 2 is level 1 plus a material and a few construction habits. Level 3 is a narrower design language best kept for characters and creatures.

**What shipped projects did**

- **DOGWALK (Blender Studio, Blender to Godot).** The team's stated rules: keep geometry low poly with no high-poly baking, treat every asset as folded or cut paper, exaggerate hard silhouettes and edges, use simple flat normals, and accept pieces that are misaligned or do not touch because that adds believability. They kept standard PBR shading to keep the Godot export simple, scanned real paper models for textures, faked a rim to suggest paper thickness instead of solidifying meshes, and animated at a low frame rate like stop motion ([Blender Studio devlog](https://studio.blender.org/blog/devlog-papercraft-woods/)).
- **Epistory.** The art team found flat scrapbook collage too flat for a 3D world and settled on a mix: scrapbook-style ground tiles, papercraft volumes for objects, and origami for monsters ([art direction post](https://www.moddb.com/news/a-paper-on-art-direction)).
- **Paper Cut Mansion.** Assets were hand-drawn on real paper, including the fold lines and glue tabs a physical model would need, then brought into the engine ([Game Developer deep dive](https://gamedeveloper.com/art/deep-dive-how-paper-cut-mansion-was-made)).
- **Hirogami** (Bandai Namco Studios, 2025). A 3D platformer in which nearly everything is paper and the hero unfolds into a flat sheet and refolds into animal forms ([Epic Games Store feature](https://store.epicgames.com/news/how-a-small-team-of-bandai-namco-developers-built-out-hirogami-s-delicate-yet-robust-paper-world)); a previewer singled out its slightly crumpled, tactile surfaces ([PC Gamer](https://www.pcgamer.com/games/action/this-unique-action-platformer-lets-you-shapeshift-into-animal-forms-but-i-just-got-obsessed-with-being-a-flat-piece-of-paper)).

The common thread: the style is a material fiction held consistently. Every decision is answered by asking how it would be made from paper.

**The paper test: geometry rules**

These come from how real paper behaves. They are what makes a faceted model feel folded rather than merely low resolution.

1. **Every face is planar.** Paper cannot hold a twisted quad. Blender's paper model exporter rejects non-flat n-gons for exactly this reason ([Blender manual, Paper Model](https://docs.blender.org/manual/en/3.6/addons/import_export/paper_model.html)). Triangulate anything that is not flat.
2. **Surfaces curve in one direction only.** Card rolls into cylinders and cones; it cannot form a dome. Round things are faceted prisms and cones; spheres become a few flat panels.
3. **Edges are folds or cuts, and both are sharp.** No soft bevels, no smooth shading anywhere.
4. **Faces are chunky.** Real papercraft builders advise low aspect ratios because long thin faces are hard to assemble ([papercraft guide](https://www.deviantart.com/gedelgo/journal/Stuff-You-Might-Want-to-Know-About-Papercraft-528533435)). The same faces look wrong on screen.
5. **Few faces meet at a point.** A vertex where many folds converge cannot be built and reads as noise. Around six edges per vertex is the practical ceiling the same guide gives.
6. **Built from parts.** A paper model is separate shells glued together: wall tube, roof cone, block, flag. Model them as separate closed or open pieces that overlap, not one welded mesh.
7. **Thin things are sheets.** Leaves, flags, grass, wings and cloth are single planes with a fold or two, not solids.
8. **Imperfection is allowed.** Small gaps, overlaps and slightly uneven repeats read as handmade. Perfect symmetry reads as plastic.

The tower already follows most of these: a rolled-card wall, glued-on blocks, a cone roof, and pines that are literally stacks of paper cones.

**An external check that exists only for this style**

Unfold the model. Blender's Paper Model exporter turns a mesh into a printable net as PDF or SVG ([manual](https://docs.blender.org/manual/en/3.6/addons/import_export/paper_model.html)), and [PolyZamboni](https://extensions.blender.org/add-ons/polyzamboni/) on the official extensions site produces papercraft build instructions from a low poly mesh. If the net comes out as a few sensible pieces, the form is paper-plausible. If it shatters into dozens of slivers, the model has too many small or twisted faces. Printing and gluing one asset is the strongest test of all. Check which of these is available for your Blender version; the Paper Model manual pages found were for 4.0 and earlier.

## Building the paper look

Level 1 needs only flat shading, a restrained palette and soft light. Levels 2 and 3 add a paper material and a handful of construction habits. Do them in this order and stop when the look is right.

**Surface and material**

| Element | How | Level |
| --- | --- | --- |
| Matte finish | Roughness near 1, no specular highlights, no metal | 1 |
| Flat color per sheet | Palette atlas as in the Color section; one color per paper part, not per face | 1 |
| Tone variation between facets | Comes from lighting alone; do not paint it in | 1 |
| Paper grain | One subtle tileable fibre or watercolor-paper texture multiplied over the color, plus a faint normal or bump | 2 |
| Sheet edge | A thin lighter line at open edges to suggest thickness. DOGWALK faked this rim in the shader rather than adding geometry | 2 |
| Cut and overlap | Let parts overlap by a small amount and cast a tiny contact shadow | 2 |
| Two-sided paper | Double-sided material with a different back color, classically white. A shader can pick color by front or back face | 3 |
| Crease lines | Slightly darker or lighter line along fold edges, in texture or by an edge-detect shader | 3 |
| Crumple | Very small random vertex offsets or a soft noise normal map; keep it barely visible | 2 to 3 |
| Print and pencil marks | Optional drawn details, registration marks, visible tabs | 2 |

Palette: paper colors are slightly desaturated and never pure. Think coloured card stock. Limit the scene to the number of sheets you would buy: eight to twelve colors.

**Lighting**

- Light it like a tabletop photograph: one large soft key from above and to one side, weak fill, soft contact shadows.
- Ambient occlusion matters more here than in any other low poly style. It makes folds and overlaps read as physical.
- A little light passing through thin sheets (subsurface or a translucent back-light term) sells leaves and flags as paper.
- Shallow depth of field and a slight tilt-shift complete the miniature read.
- DOGWALK's team used simple, realistic lighting and standard PBR, reasoning that the assets need little help to stand out.

**Getting flat facets in the engine**

Two routes, with a real trade-off:

| Route | How | Gain | Cost |
| --- | --- | --- | --- |
| Split normals in the mesh | Shade Flat in Blender, export | Works with any standard material; no custom shader; this is what DOGWALK's portability choice implies | About three vertices per triangle |
| Derive normals in the shader | Compute the face normal from screen-space derivatives of world position (`ddx` / `ddy`, or `dFdx` / `dFdy`) | Vertices stay shared, any mesh becomes faceted ([Catlike Coding](https://catlikecoding.com/unity/tutorials/advanced-rendering/flat-and-wireframe-shading/), [Hextant Studios](https://hextantstudios.pages.dev/unity-flat-low-poly-shader)) | Needs a custom shader on every material; my understanding is that it can show artifacts at triangle edges, so test it |

Recommendation: split normals. At these triangle counts the vertex cost is negligible and it keeps the pipeline simple. Revisit only if a profiler says vertices are the bottleneck. Confidence: high for small scenes, untested for large open worlds.

**Asset recipes in paper logic**

| Asset | Think of it as | Build |
| --- | --- | --- |
| Tower, silo, tree trunk | A rolled sheet | 8 to 12 sided open tube, slight taper |
| Roof, pine layer, hat | A cone cut from a sector | Low-sided cone; stack several for pines, each rim slightly ragged |
| Stone, brick, crate | A folded box glued on | Small cuboids pushed part-way into the wall, uneven |
| Ground and hills | A crumpled sheet | Irregular triangulated plane; keep facets large |
| Rocks | A faceted folded lump | Five to nine planar faces, no smoothing |
| Deciduous tree | A folded ball or stacked discs | Low icosphere with planar faces, or layered flat cutouts |
| Grass, leaves, flags | Cut strips with one fold | Single planes, two-sided |
| Water | A flat sheet of blue card, or layered strips | Plane; waves as overlapping cut-outs rather than a shader |
| Clouds, smoke, fire | Flat cut-outs on wires | Billboards or layered planes |
| Characters | Box and tube paper toys | Segmented rigid parts, no skinning. DOGWALK kept characters simple with minimal rigging, dot eyes and a swappable sticker mouth |
| Animals (origami) | One folded sheet | Angular planes, sharp points for ears, beak, tail; white underside showing |

**Animation**

- Rigid, segmented motion suits paper. Parts rotate at joints; nothing stretches.
- Low frame rate or stepped keys give the stop-motion feel DOGWALK used.
- Paper-specific moves: unfolding and folding transitions, pop-up book reveals, flutter on thin sheets, a slight wobble on landing.

**Mistakes specific to this style**

- Glossy or plastic-looking materials.
- Smooth-shaded or beveled parts mixed in.
- Compound curves: domes, organic blobs, sculpted forms.
- Paper texture scaled too large or too strong, turning a miniature into a wall.
- Tiny triangles that could never be folded.
- Everything perfectly aligned and welded.
- Paper treatment on some assets and not others.
- Heavy outlines or linework fighting the folds.

**References for this style**

- **Games:** Tearaway and Tearaway Unfolded (Media Molecule), Hirogami, Epistory: Typing Chronicles, Paper Cut Mansion, Paper Beast, Lumino City (built from real paper models), Kami (2D paper folding), Yoshi's Crafted World (cardboard craft).
- **Open production:** Blender Studio's DOGWALK, with paper pine, bush and birch assets listed on its [project page](https://studio.blender.org/projects/dogwalk/3db3f7ad5c56f6/). Full files need a subscription.
- **Artists named by the DOGWALK team:** paper artist Kelly Pousette, Rex Crowle (Tearaway), illustrators Mark Janssen and Brendan Wenzel.
- **Physical craft:** low poly papercraft kits and Pepakura models, origami crease-pattern design (Robert Lang's work), pop-up book engineering, paper theatre and stop-motion sets.
- **Search terms:** papercraft 3D, paper diorama, low poly papercraft, origami style 3D, paper cut art, paper toy.

The game list beyond the four sourced titles is from general knowledge; look at each before relying on it.

**Practice for this style**

1. Rebuild the tower at level 1 following the paper test rules. Run it through the unfold check.
2. Add the level 2 material: grain, edge rim, overlaps. Compare with and without in the engine.
3. Print the net of one pine and one rock and glue them. Photograph them under a desk lamp and match that photo in the engine.
4. Design one origami animal from a real crease pattern, with a white reverse side.

## What low poly is

Low poly is two different things that share a name: a technical property (few polygons relative to what the hardware allows) and a deliberate art style where the facets stay visible. This doc is about the second, built on a working knowledge of the first.

**Definition and origin**

- There is no polygon threshold. The term is relative to the era, the target hardware, the detail required and the importance of the object: a count that is high for a background leaf is low for a main character ([Wikipedia](https://en.wikipedia.org/wiki/Low_poly)).
- In the 1990s the look was a hardware limit. Super Mario 64 (1996) was a technical showcase then and reads as low poly now.
- As a chosen style it dates to roughly 2013. Wikipedia credits illustrators such as Timothy J. Reynolds and names Mirror Moon EP (September 2013) as the oldest Steam game carrying the low poly tag.
- Kill Screen's three-part [history of low-poly art](https://killscreen.com/poly-generational-2) ties the style to Modernist ideas of reducing form to essentials. That framing is useful: the style is abstraction, not cheapness.

**How it looks: the defining characteristics**

1. **Visible facets.** Faces are flat shaded, so each polygon reads as a plane with one tone. The light does the texturing.
2. **Form carried by silhouette.** With no surface detail to lean on, the outline and the big planes must describe the object.
3. **Flat or near-flat color.** One color per face or per part, sometimes a gradient. Texture detail is rare and small.
4. **Deliberate, even polygon density.** Faces are similar in size across an asset and across the scene. Uneven density is the most common tell of amateur work.
5. **Exaggerated, simplified proportions.** Chunky hands, thick weapon handles, oversized heads. Thin features disappear at game distance.
6. **Low-fidelity shapes with high-fidelity rendering.** Modern low poly pairs simple meshes with good lighting, fog, bounce light and color grading ([Game Developer](https://gamedeveloper.com/design/how-to-make-low-poly-look-good)).

**Style families**

These are distinct styles with different rules. Decide which one you are making before you model anything. Mixing them in one game is the fastest way to look incoherent.

| Family | Shading | Color source | Typical look | Reference |
| --- | --- | --- | --- | --- |
| Faceted flat | Flat, hard edges everywhere | Flat color per face | Crystalline, triangulated terrain, origami feel | Mirror Moon EP, Superhot |
| Smooth stylized ("polygon" style) | Mix of smooth and hard edges, bevels | Palette or gradient atlas | Chunky toy-like props and characters | Synty POLYGON, KayKit, Kenney packs |
| Retro PS1 / N64 | Often vertex lit or unlit | Small pixel textures, affine wobble, low render resolution | Deliberately crunchy, nostalgic | PS1-style indie horror, Easy Delivery Co. |
| Pixelated 3D | Any, rendered to a low-resolution target | Flat color, minimal textures | Soft, pixel-art read of a 3D world | A Short Hike |
| Hand-painted low poly | Unlit or lightly lit | Painted diffuse texture carries light and detail | Painterly, detail in texture not mesh | Classic MMO-era art |

A Short Hike's look comes from rendering the camera to a small render texture and upscaling without filtering, a rendering decision layered on ordinary low poly meshes ([write-up of the GDC 2020 talk](https://j-red.github.io/arcadeflight)). The lesson generalizes: much of a low poly game's identity is in the renderer and lighting, not the mesh.

**What low poly is not**

- Not voxel art (cubes on a grid) and not pixel art.
- Not a decimated high-poly model. Running Decimate on a detailed mesh gives random triangles; real low poly places every edge on purpose.
- Not automatically cheap to render. Flat shading and many materials can cost more than a smooth mesh with one material (see the next section).

## Vocabulary and mesh fundamentals

The one fact that explains most low poly technical rules: the GPU counts vertices, not faces, and it splits a vertex whenever two faces disagree about it.

**Why flat shading costs vertices**

- A vertex on a hard edge, a UV seam or a vertex color boundary has more than one normal, UV or color, so it is duplicated for the graphics card. Unity's optimization guide states this directly and advises keeping hard edges and UV seams low ([Unity manual](https://docs.unity3d.com/462/Documentation/Manual/OptimizeForIntegratedCards.html)).
- A fully flat-shaded mesh therefore sends about three vertices per triangle. A smooth mesh shares them and sends far fewer.
- Blender's own glTF exporter notes the same effect: discontinuous UVs and flat-shaded edges raise the exported vertex count ([Blender manual, glTF](https://docs.blender.org/manual/en/latest/addons/scene_gltf2.html)).
- Practical reading: triangle count is the budget you plan with, vertex count after export is the number that is true. Check it in the engine, not in Blender.
- At low poly scale this rarely decides frame rate. Draw calls, overdraw and shader cost usually matter more ([Microsoft, "Polygons don't matter"](https://learn.microsoft.com/fr-fr/archive/blogs/torgo3000/performance-art-3-polygons-dont-matter)).

**Glossary**

| Term | Meaning | Why it matters in low poly |
| --- | --- | --- |
| Vertex, edge, face | Point, line between two points, surface bounded by edges | The whole craft is choosing where these go |
| Tri, quad, n-gon | Face with 3, 4, or 5+ sides | Engines render triangles only; quads are for editing, n-gons are for flat non-deforming areas at most |
| Topology | How faces connect across the surface | Decides how a mesh shades and bends |
| Edge loop / ring | Continuous run of edges around a form / parallel edges across it | The unit you add or remove detail with |
| Pole | Vertex with 3 or 5+ edges | Causes pinching on smooth, deforming surfaces; harmless on flat ones |
| Normal | Direction a face or vertex points | Controls shading; flipped normals render black or invisible |
| Flat vs smooth shading | One normal per face vs interpolated across faces | The core stylistic switch |
| Hard / sharp edge | Edge where normals are split | Gives a crease without extra geometry |
| Silhouette | The outline against the background | Carries most of the read at game distance |
| UV map, island, seam | 2D unwrap of the mesh, its pieces, its cuts | In palette workflows islands are collapsed onto color swatches |
| Texel density | Texture pixels per world unit | Must be consistent across assets for textured styles |
| Texture atlas | Many assets sharing one texture | One material, fewer draw calls |
| Vertex color | Color stored per vertex | Texture-free coloring; also used as masks for wind or AO |
| Draw call | One instruction to draw a mesh with a material | Roughly one per material per object; the common real bottleneck |
| Batching / instancing | Drawing many objects in one call | Needs shared material and mesh |
| LOD | Lower-detail versions swapped at distance | Often unnecessary for true low poly; useful for dense foliage |
| Pivot / origin | The point an object moves, rotates and snaps from | Wrong pivots break modular kits and animation |
| Manifold / watertight | Every edge shared by exactly two faces | Needed for clean collision, baking and printing |
| Backface culling | Not drawing faces pointing away | Single-sided planes vanish from behind unless doubled |
| Blockout / greybox | Rough primitive version for scale and layout | Where proportions get decided |
| Retopology | Rebuilding clean topology over a sculpt | Used when a creature starts as a sculpt |
| Rig, armature, skinning, weights | Skeleton, and how vertices follow bones | Low vertex counts make each weight decision visible |
| Collision mesh | Simplified invisible shape for physics | Never use the render mesh for complex props |

**Topology rules that hold in low poly**

- Every vertex must either change the silhouette, support a deformation, or mark a color or material boundary. If it does none, remove it.
- Triangles are fine and normal in a finished game mesh. Quads matter where a surface bends or needs loops.
- Control triangulation yourself on non-planar quads. The hidden diagonal decides how the face shades, and exporters pick arbitrarily.
- Keep face size roughly even. Long thin triangles shade badly and look like mistakes.
- No interior faces, no doubled vertices, no faces hidden inside other objects.

## Blender toolset for low poly

Low poly modeling uses a small part of Blender: about fifteen Edit Mode tools, six modifiers and four overlays. Fluency with these beats knowing the rest.

Shortcuts are the default keymap from memory and were not re-checked against the current manual, which blocked automated access. Confirm them in your Blender version (4.x and 5.x both apply).

**Edit Mode tools**

| Tool | Shortcut | Use in low poly |
| --- | --- | --- |
| Extrude | E | Growing forms from a base: limbs, branches, handles |
| Inset | I | Windows, panels, the step before an extrude |
| Loop Cut | Ctrl+R | Adding a loop where a form must bend or change width |
| Bevel | Ctrl+B | One-segment chamfers that catch light on hard edges |
| Knife | K | Placing an edge exactly where the silhouette needs it |
| Merge | M | Collapsing vertices; At Center and At Last are the daily ones |
| Dissolve | Ctrl+X, or X then Dissolve | Removing edges and vertices without leaving holes |
| Edge / Vertex Slide | G G | Moving a loop along the surface without changing the form |
| Fill / Grid Fill | F | Closing holes and caps |
| Triangulate / Tris to Quads | Ctrl+T / Alt+J | Controlling the diagonal on non-planar faces |
| Separate / Join | P / Ctrl+J | Splitting and combining parts |
| Proportional Editing | O | Soft terrain and organic shaping |
| Snapping | Shift+Tab | Vertex and grid snap for modular pieces |
| Recalculate Normals | Shift+N | Fixing flipped faces |
| Merge by Distance | M then By Distance | Removing doubled vertices |

**Modeling approaches**

- **Box modeling.** Start from a cube, extrude and cut. Best for props, buildings, chunky characters.
- **Edge or poly-by-poly modeling.** Trace a reference with extruded edges. Best for profiles such as blades, animal side views, faces.
- **Primitive assembly.** Combine low-segment cylinders, cones and icospheres. A 6 to 8 sided cylinder is the workhorse; an icosphere at subdivision 1 or 2 is the standard low poly rock or foliage blob.
- **Sculpt then reduce.** Sculpt a creature, then retopologize by hand. Decimate alone is a starting point, never the finish.

**Modifiers that matter**

| Modifier | Use | Caution |
| --- | --- | --- |
| Mirror | Model half; enable Clipping to weld the centre line | Apply before export; check for a centre seam |
| Array | Fences, stairs, tiled pieces | Combine with Merge to weld joins |
| Bevel | Non-destructive chamfers by angle or weight | Keep to one segment |
| Decimate | Collapse, Un-Subdivide or Planar reduction | Output needs manual clean-up |
| Triangulate | Fixing triangulation before export so the engine matches Blender | Put it last in the stack |
| Displace | Noise for terrain and rocks | Use with a texture and low strength |
| Solidify | Thickness for cloth, leaves, walls | Doubles the face count |
| Weld | Merging by distance, non-destructively |  |

Geometry Nodes is worth learning later for scattering foliage and rocks across terrain and for procedural kits. It is not needed to start.

**Shading controls**

- Object menu: Shade Flat, Shade Smooth, and Shade Auto Smooth (smooth below an angle, sharp above it). From 4.1 the auto smooth behaviour is a modifier rather than a mesh checkbox.
- Edge menu: Mark Sharp for a hard edge at a chosen place.
- The faceted style is Shade Flat everywhere. The smooth stylized style is Shade Smooth plus marked sharp edges or an angle threshold, which keeps cylinders round while corners stay crisp.

**Overlays and checks to keep on**

- **Statistics** (Viewport Overlays): live vertex, face and triangle counts.
- **Face Orientation**: blue is front, red is back. Any red on the outside is a bug.
- **Wireframe** toggle and **Backface Culling** in viewport shading: see the mesh as the engine will.
- **Mesh, Clean Up** menu: Delete Loose, Merge by Distance, Degenerate Dissolve, Limited Dissolve.
- **Select, Select All by Trait**: Non Manifold, Interior Faces, Loose Geometry.
- **Apply transforms** (Ctrl+A, Rotation and Scale) before export. Unapplied scale is a common cause of broken normals, bevels and physics.

**Add-ons worth knowing**

- LoopTools and Bool Tool (bundled or on the Blender Extensions platform): circle, relax, bridge; quick booleans.
- Palette and gradient UV tools: there are many, free and paid, that snap faces to a swatch on a shared texture. Examples include [Dynamic Color Palette](https://extensions.blender.org/add-ons/dynamic-color-palette/) on the official extensions site and [UV-Colorize](https://github.com/RouBroeck/UV-Colorize) (MIT). The technique needs no add-on; these only speed it up.
- A texel density checker, if you work in a textured style.
- Rigify (bundled) for human and animal control rigs.

## Color and surface

Pick one coloring method for the whole project. The default recommendation for a new low poly game is a single shared palette or gradient atlas: one small texture, one material, every asset.

**The four methods**

| Method | How it works | Gain | Cost | Choose when |
| --- | --- | --- | --- | --- |
| Material per color | Each color is its own material slot | Fastest to author | One draw call per material per object; dozens of materials across a kit | Prototyping only |
| Palette atlas | A small texture of flat swatches; each face's UVs are collapsed onto one swatch | One material and one draw call per mesh; recolor everything by editing one image | UVs carry no other information; needs nearest-neighbour filtering or padded swatches | Flat color style, most projects |
| Gradient atlas | Same, but swatches are gradient strips and UV islands are stretched along them | Cheap shading variation and fake lighting, still one material | More UV work per asset | Smooth stylized style |
| Vertex color | Color stored on the mesh, no texture | No texture or UVs at all | Each color boundary splits vertices; needs a shader that reads vertex color; not every engine's default material does | Terrain, procedural meshes, very small builds |

Evidence that the atlas approach is the working standard: KayKit packs are textured with one 1024 by 1024 gradient atlas per pack, which the author says can be downsampled to 128 by 128 ([KayKit Bits Bundle](https://kaylousberg.itch.io/bits-bundle-1)). The reason given across tools and devlogs is the same: one material per color multiplies materials and draw calls ([Dynamic Color Palette](https://fwdotcom.itch.io/dynamic-color-palette), [single material per scene devlog](https://papaya-games.itch.io/duck-in-town/devlog/73530/blazing-fast-rendering-with-a-single-material-per-scene)).

**Atlas workflow in Blender**

1. Make a small image (64 to 256 px) of swatches or vertical gradient strips.
2. One material: Image Texture into Principled BSDF Base Color. Set interpolation to Closest for flat swatches.
3. In Edit Mode select faces of one color, unwrap, scale the island to zero (S, 0) and move it onto the swatch. For gradients, scale to zero on one axis only and stretch along the strip.
4. Keep islands inside the swatch with a margin. Texture filtering and mipmaps bleed neighbouring colors at the edges.
5. Reuse the same image and material on every asset in the project.

**Building a palette**

- Limit it. Sixteen to forty colors for a whole game is typical of cohesive work (convention, not a rule).
- Each hue gets a ramp of three to five values. Shift hue as value changes: shadows toward cool and slightly more saturated, highlights toward warm. A ramp that only changes brightness looks dead.
- Hold back saturation. Oversaturated grass is a named beginner error; use saturation to pull the eye to focal points and add warmth to cool greens ([Game Developer](https://gamedeveloper.com/design/how-to-make-low-poly-look-good)).
- Check the palette in grayscale. If two adjacent materials have the same value, they merge at distance no matter the hue.
- Reserve one or two accent colors for interactive or important things. That is a game design tool, not decoration.
- Sources for study: [Lospec](https://lospec.com/palette-list) palette list; sampling from paintings and photographs rather than other games.

**Lighting does the texturing**

With flat color, the lighting setup is half the art. The same Game Developer article lists the standard recipe:

- One directional sun at a raking angle, so adjacent facets get different tones.
- Sky fill and baked or approximated bounce light, so shadows are not flat black.
- Different color temperature in light and shadow.
- Depth fog tinted to the mood, separating foreground from background.
- Final grade: warm highlights, cool shadows; depth of field for a miniature look.

**Retro and textured styles**

- PS1 style uses very small textures (often 64 to 256 px), nearest-neighbour filtering, and a low internal render resolution. One developer describes designing everything to read on a 456 by 256 screen ([80 Level interview](https://80.lv/articles/inside-the-making-of-easy-delivery-co)).
- For any textured style, fix a texel density and hold every asset to it. A 256 px crate next to a 2K barrel breaks the scene.
- Unlit materials are a valid choice: glTF supports them through the KHR\_materials\_unlit extension and Blender exports them ([Blender manual, glTF](https://docs.blender.org/manual/en/latest/addons/scene_gltf2.html)).

## Pipeline and budgets

An asset is finished when it is in the engine, at the right scale, with the right pivot, one material, working collision, and it looks right from the game camera. Everything before that is a draft.

**The production sequence**

1. **Brief.** What is it, how big on screen, does it move, how many instances, who interacts with it.
2. **Reference.** Real-world photos first, then two or three shipped assets in the target style. Board them in PureRef.
3. **Blockout.** Primitives only, at real scale, next to a human-height reference. Decide proportions and silhouette here.
4. **Engine check one.** Export the blockout and look at it from the game camera. Most proportion errors are caught now for free.
5. **Model.** Refine the blockout. Add edges only where the silhouette, a bend or a color break needs them.
6. **Clean.** Merge by distance, fix normals, remove hidden faces, set sharp edges, apply transforms, set the origin.
7. **Color.** UVs onto the shared atlas, or vertex paint.
8. **Rig and animate** if it moves.
9. **Export and import.** Collision, naming, material assignment.
10. **Engine check two.** Game camera, game lighting, next to its neighbours. Profile if it is instanced heavily.

**Scene conventions to fix on day one**

- **Units.** 1 Blender unit = 1 metre. Model at real scale; exaggerate proportions, not units.
- **Grid.** Choose a module (1 m, 2 m or 4 m are common) and build every environment piece to multiples of it. Power-of-two splits keep textures and pieces aligned ([80 Level](https://80.lv/articles/quick-tip-texture-planning-for-modular-environments)).
- **Orientation.** Blender is Z-up; glTF and most engines are Y-up. The glTF exporter converts. Godot documents that an asset's front should face Blender's negative Y ([Godot docs](https://docs.godotengine.org/en/4.0/getting_started/workflow/assets/importing_scenes.html)).
- **Pivots.** Props: bottom centre. Modular pieces: a consistent corner or bottom edge. Doors: the hinge. Weapons: the grip.
- **Naming.** A fixed pattern such as `category_object_variant` with the same pattern for meshes, materials and actions.

**Export format**

| Format | Status | Use |
| --- | --- | --- |
| glTF 2.0 (.glb) | Open Khronos standard; Godot's recommended format; Blender's exporter supports meshes, materials, skinning, shape keys and animation | Default choice, especially for Godot and web |
| FBX | Proprietary, long-standing default for Unity and Unreal pipelines | When the engine or a marketplace expects it |
| .blend direct | Godot imports .blend by calling Blender's glTF exporter behind the scenes | Fast iteration for solo work |
| OBJ | Static geometry only | Avoid for game assets |

Facts worth knowing about the Blender to glTF path, all from the [Blender manual](https://docs.blender.org/manual/en/latest/addons/scene_gltf2.html) and [Godot docs](https://docs.godotengine.org/en/stable/tutorials/assets_pipeline/importing_3d_scenes/node_type_customization.html):

- Quads and n-gons are triangulated automatically on export. Triangulate yourself if the diagonal matters.
- Blender materials export with backface culling off unless you enable it in the material, which makes the engine draw back faces. Turn it on.
- Godot reads object-name suffixes on import: `-col` adds a static collision from the mesh, `-colonly` turns the mesh into collision only, `-convcol` makes a convex shape. An action name containing `loop` imports as a looping animation.
- Validate exports with the [Khronos glTF Validator](https://github.khronos.org/glTF-Validator/).

**Budgets**

There is no published standard. The ranges below are approximate, from my reading of public stylized low poly packs, not from a cited source. Verify them by opening Kenney, Quaternius and KayKit files with Statistics on, then write your own table.

| Asset | Approximate triangles | Notes |
| --- | --- | --- |
| Small prop (mug, rock, crate) | 20 to 300 |  |
| Medium prop (barrel, chair, weapon) | 100 to 800 |  |
| Tree or large plant | 100 to 800 | Counts multiply by instance count |
| Building module (wall, roof piece) | 50 to 500 |  |
| Whole small building | 500 to 3,000 |  |
| Character, stylized | 500 to 5,000 | Hero characters at the upper end |
| Animal | 300 to 3,000 |  |
| Vehicle | 500 to 4,000 |  |

How professionals set a budget, which matters more than the numbers:

- Budget by screen size and importance. The Game Developer article makes the same point: small objects need relatively denser geometry, and small, medium and large variants should be separate models rather than one model scaled ([source](https://gamedeveloper.com/design/how-to-make-low-poly-look-good)).
- Budget the scene, not the asset: target platform frame time, then draw calls, then triangles on screen.
- One material per asset, ideally one per kit. This is usually worth more than halving triangle counts.
- Texture memory: a palette atlas is negligible. Textured styles should cap texture size per asset class.

**Collision**

- Use primitives (box, sphere, capsule) or a hand-made convex hull. A low poly render mesh is often simple enough to reuse for static scenery, but not for moving bodies.
- Characters use a capsule, never the mesh.

**Security and licensing**

- Check the license of every asset and add-on before it enters the project. CC0 is safe; marketplace licenses often restrict redistribution and seat count.
- Treat downloaded .blend files as code. Blender can auto-run embedded Python; keep Auto Run Python Scripts off in Preferences and prefer glTF or FBX from unknown sources.
- Install add-ons from the official Blender Extensions platform or a source you can inspect.

## Terrain and environment

Choose the terrain method from the game's camera and level design needs, not from what looks good in a render. For most small low poly games the right start is modular tiles on a grid; hand-modeled or heightmap terrain comes later if the design needs continuous ground.

**Four ways to build ground**

| Method | How | Gain | Cost | Fits |
| --- | --- | --- | --- | --- |
| Modular tiles | Square or hex pieces (flat, slope, cliff, corner, water edge) snapped on a grid | Fast level building, reusable, easy collision, instancing | Visible repetition; needs a complete tile set to avoid gaps | Strategy, city builders, top-down, platformers |
| Hand-modeled mesh | Subdivided plane shaped with proportional editing, then reduced and cleaned | Full art control over every facet | Slow to change; one big mesh culls poorly unless split into chunks | Small authored levels, islands, dioramas |
| Modifier-generated | Plane, subdivide, Displace with a noise texture, Decimate, Triangulate, Shade Flat | Minutes to a result | Random triangles; intersections and gameplay areas need manual clean-up | Background terrain, distant mountains, first drafts |
| Heightmap or procedural in engine | Engine terrain system or generated mesh, flat-shaded by shader | Large worlds, runtime LOD, painting tools | Engine terrain is a regular grid, which fights the faceted look; needs custom shading | Open worlds |

The modifier recipe is widely taught ([example tutorial](https://pentahelix.github.io/Creating-low-poly-terrain-in-Blender)). A developer who shipped maps this way reports the catch: the modifiers get the basics, and making it look good in-game, especially at intersections, takes a lot of manual clean-up ([Mind Over Mushroom devlog](https://www.moddb.com/news/creating-a-map-for-turn-based-tactics-game-mind-over-mushroom)).

**Terrain rules**

- **Irregular triangles on natural ground.** A regular grid of identical quads split the same way produces visible diagonal stripes. Vary the triangulation or jitter vertices horizontally.
- **Regular geometry where the player acts.** Paths, arenas and building plots are flat or gently sloped with clean edges. Chaos belongs at the margins.
- **Triangle size is scale.** Large facets read as far away or huge; small facets as near or small. Keep facet size consistent at a given distance from the camera.
- **Color by slope and height.** Grass on flats, rock on steep faces, sand at the waterline, snow on top. Vertex color or atlas UVs per face both work; assign per face so facets stay crisp.
- **Cliffs are their own assets.** Stretching a terrain mesh vertically gives long thin triangles. Build cliff pieces with deliberate planes and place them.
- **Split large terrain into chunks** so the engine can cull what is off screen.
- **Collision** can be the terrain mesh itself for static ground.

**Environment kit: the standard pieces**

- **Rocks.** Start from an icosphere or cube, cut large planes with the knife or a bisect, scale non-uniformly. Good rocks have three to six dominant planes and a clear top. Make three to five and reuse by rotating and scaling.
- **Trees.** Trunk is a tapered 5 to 6 sided cylinder, slightly bent. Foliage is either stacked cones (conifer), one to three deformed icospheres (deciduous), or flat cards (retro). The silhouette of the canopy, not leaf detail, identifies the species.
- **Grass and small plants.** Tufts of three to five triangles, or none: color patches on the ground often read better and cost nothing.
- **Water.** A flat plane with a shader. Faceted animated waves need a subdivided plane and vertex animation with recalculated face normals. Shore foam is usually a depth-based shader effect or a lighter band of ground color.
- **Buildings.** Modular walls, corners, roofs, doors and windows on the grid, plus a few unique hero pieces. A master's thesis on modular kits covers the snapping workflow in detail ([Bernstein, Modular Kits](https://wiki.beyondskyrim.org/w/images/e/e7/Bernstein_Mike_ModularKits3d.pdf)).
- **Sky and distance.** Gradient sky, fog, and simple silhouette mountains finish the scene more than extra props.

**Kit discipline**

- Decide the grid, pivot convention and palette before the first piece. A kit that changes convention halfway has to be redone; combining or re-planning after the fact can mean redoing UVs on hundreds of pieces ([Polycount thread](https://polycount.com/discussion/comment/2709190)).
- Build the minimum complete set first (floor, wall, inner corner, outer corner, door) and assemble a test room in the engine before making variants.
- Variation comes from rotation, non-uniform scale, palette swaps and a few alternates. Duplicating one tree at different scales alone looks messy; separate small, medium and large models hold up better ([Game Developer](https://gamedeveloper.com/design/how-to-make-low-poly-look-good)).

**Composition**

- Large, medium, small: every scene needs a few big shapes, some medium, and sparse small detail. Even distribution reads as noise.
- Cluster props in odd-numbered groups and leave empty ground. Rest areas make detail areas read.
- Guide the player with value and saturation: brightest and most saturated where they should go.

## Character design

A low poly character succeeds on three things in this order: silhouette, proportion, and how it deforms in motion. Surface detail is a distant fourth.

**Design before modeling**

- **Silhouette first.** Fill the design solid black. If the role (soldier, wizard, merchant) is not readable, no modeling will fix it. Give each character one distinguishing shape: hat, weapon, hair mass, cape.
- **Shape language.** Circles read friendly, squares sturdy, triangles dangerous or fast. Pick one dominant shape per character and repeat it.
- **Proportion in heads.** Realistic adults are about 7.5 heads tall. Stylized low poly usually sits between 2 heads (chibi, mobile) and 5 to 6 heads (Synty-like). Shorter proportions read better small on screen and hide animation roughness.
- **Thicken everything thin.** Wrists, ankles, fingers, necks and weapon grips are wider than life, or they flicker and vanish at distance.
- **Faces.** Options in rising cost: no face; painted or textured face on flat geometry; simple geometric nose and brow planes; modeled eyes and mouth. Most low poly games stop at the second or third.
- **Hands.** Mitten (thumb plus one block) is standard. Separate fingers only for first-person or close-up characters.

**Modeling pattern**

1. Load front and side reference as image empties. Model in a T-pose or A-pose; an A-pose with arms about 45 degrees down gives better shoulders when the arms rest ([Polycount critique thread](https://polycount.com/discussion/comment/1005967)).
2. Start from a cube with a Mirror modifier and clipping on.
3. Torso first as a box with 2 to 3 loops, then extrude neck, arms and legs. Limbs are 5 to 8 sided tubes.
4. Block the head as a separate box so head swaps are possible.
5. Add joint loops, then refine silhouette from front, side, three-quarter and top.
6. Clothing is mostly color and silhouette changes on the body mesh, not a separate layer. Separate meshes only for swappable gear.

**Topology for deformation**

- The common forum guidance is three edge loops at each bending joint: one on the pivot and one either side ([Polycount](https://polycount.com/discussion/comment/1005967)). At very low counts, two loops or a single loop with a triangle wedge on the outside of the bend is the usual compromise.
- There is no single correct joint topology. The test is whether it deforms well for the poses the game needs ([Blender Artists](https://blenderartists.org/t/how-do-i-fix-this-knee-topology/1653202)). Pose the elbow to 90 and 140 degrees and look.
- The Polycount wiki's [Limb Topology](http://wiki.polycount.com/wiki/Limb_Topology) page is the standard reference for low poly joints. It could not be opened during this research; read it directly.
- Shoulders and hips need more geometry than elbows and knees because they rotate on three axes.
- Keep quads through deforming areas; put triangles and loop terminations on rigid areas such as the skull, chest plate and boots.

**The segmented alternative**

No skinning at all: each body part is a separate rigid mesh parented to one bone, overlapping at the joints. Used by PS1-era games and many current stylized ones. Gain: no weight painting, no deformation artifacts, easy part swapping. Cost: visible seams, which must be embraced as style. For a first character this is the lower-risk route.

**Rigging and animation**

- **Bone count.** A humanoid game rig is roughly 20 to 35 deform bones without fingers (approximate, from common rigs). Fewer bones mean cheaper skinning and simpler animation.
- **Standard skeleton.** Matching a humanoid standard (Unity Humanoid, Unreal mannequin, Mixamo naming) lets animations be shared and retargeted. Synty's characters, for example, are set up for Unity's Mecanim and advertised as working with Mixamo animations ([Unity Asset Store listing](https://assetstore.unity.com/packages/3d/environments/urban/polygon-battle-royale-low-poly-3d-art-by-synty-128513)).
- **Weights.** At low vertex counts, paint or type weights per vertex. Automatic weights are a starting point. Limit to four bone influences per vertex, the common engine default, and normalize.
- **Rigify** generates a control rig; export only the deform bones.
- **Animation style.** Low poly tolerates and often benefits from snappy, pose-to-pose animation with strong key poses and few in-betweens. Stepped or low-frame-rate animation suits retro styles.
- **Minimum set** for a playable character: idle, walk, run, jump, fall, land, one attack or interact, hit, death. Name actions consistently and mark loops.
- **Export.** One armature, one action per clip, transforms applied, root bone at the origin on the ground.

**Modular characters**

Split at natural seams (neck, waist, wrists) with matching vertex positions and normals at the cut, all parts skinned to the same skeleton. This is how large character packs produce hundreds of combinations from a few dozen parts.

## Animals and creatures

Animal models fail on anatomy far more often than on technique. Learn the skeleton of the animal from photographs and skeletal diagrams, then simplify; do not start from another artist's low poly animal.

**The anatomy that people get wrong**

- **Quadruped legs are not human legs bent backwards.** Dogs, cats and horses walk on their toes. The joint that looks like a backward knee on the hind leg is the ankle (hock); the real knee is high, near the belly. On the front leg, the visible mid-leg joint is the wrist; the elbow sits against the chest.
- **Hind legs have a Z shape** (hip, knee forward, hock back, foot). Front legs are straighter. Getting this zigzag right is most of what makes a quadruped read as correct.
- **The shoulder blade slides** on the ribcage and is not fixed like a human's. The front of the body moves as a mass when walking.
- **The spine line** differs by species: cats arch and flex, horses are nearly rigid, dogs in between. The neck is part of the spine and usually longer than people model it.
- **Body is three masses:** ribcage (largest), pelvis (smaller, tilted), head. Block these as boxes first and connect them.

**Simplification method**

1. Collect side, front, top and three-quarter photos plus a skeleton diagram for the species.
2. Trace the side profile with edges (edge modeling), extrude to width, then shape the top view. Animals are identified from the side.
3. Reduce to the planes that define the species: muzzle length, ear shape, back line, tail carriage, leg length to body ratio. Exaggerate those two or three traits by 10 to 30 percent.
4. Legs as 4 to 6 sided tubes with loops at each joint. Paws and hooves as single blocks.
5. Ears and tails get their own small bone chains; they carry a lot of character in animation.
6. Fur, feathers and scales are suggested by silhouette breaks (a few spikes at the chest, cheeks, tail) and color patches, never modeled individually.

**Topology**

- Same joint logic as characters: around three loops where a limb bends is the forum-standard advice, and animal critiques on Polycount repeat it for legs ([Polycount](https://polycount.com/discussion/comment/2728413)).
- Run loops around the shoulder and hip masses so the leg can swing without collapsing the body.
- Align edge loops with where bone heads and tails will sit, and add loops around joints, as riggers advise for quadrupeds ([Blender Artists](https://blenderartists.org/t/quadruped-rigging-examples-for-spine-shoulders/549266)).
- Long necks and tails need evenly spaced rings, one per bone.

**Rig patterns**

| Body plan | Typical deform skeleton | Notes |
| --- | --- | --- |
| Quadruped | Root, 2 to 4 spine, 1 to 3 neck, head, jaw optional, 4 legs of 3 to 4 bones, 2 to 4 tail, ears | IK on legs. A public low poly husky uses 24 bones for legs, tail and spine ([CGTrader listing](https://www.cgtrader.com/3d-models/animal/mammal/low-poly-husky-dog-rigged)) |
| Bird | Spine, neck chain, head, 2 wings of 2 to 3 bones, 2 legs, tail fan | Wings fold; model them half open so both poses are reachable |
| Fish | Root plus a 3 to 5 bone spine chain, fins optional | Often animated by a vertex shader with no bones at all |
| Snake / worm | One long chain | Spline IK in Blender, baked to bones for export |
| Insect / spider | Rigid segments parented to bones | The segmented method fits arthropods naturally |
| Fantasy creature | Combine the above | Ground it in two real animals so joints make sense |

Rigify ships quadruped, bird and other animal metarigs that give a sensible starting skeleton.

**Creature design**

- Build from real anatomy plus one exaggeration. A dragon is a lizard body, bat wings and a horse-like neck; viewers accept it because each part moves like something they know.
- Decide how it moves before modeling. Locomotion sets leg length, mass distribution and bone count.
- Enemy readability: the dangerous part (jaw, claw, tail) should be the largest, most contrasting shape.
- Size relative to the player character is a design decision; block both together.

**Animation minimums**

Idle, walk, run, turn, eat or graze, attack, hit, death. Quadruped gaits are specific: walk is four-beat, trot is diagonal pairs, gallop has a suspension phase. Study Muybridge's animal locomotion plates or slow-motion video; a wrong gait is noticed immediately.

## Props, tools, weapons and buildings

Props are where a style gets established and where most of the asset count sits. Make the first ten props slowly, extract the rules they share, and the next two hundred go quickly.

**Hard-surface patterns**

- **Cylinders.** 6 to 8 sides for small objects, 8 to 12 for large or hero ones. Use one segment count per size class across the whole project so round things match.
- **Chamfer, do not round.** A single-segment bevel on main edges catches a highlight and reads as solid. Multi-segment bevels leave the style.
- **Taper and lean.** Perfectly parallel edges look computer-made. Slight taper on legs, handles, trunks and walls, and a small asymmetry, give the hand-made feel the style depends on.
- **Exaggerate function.** Oversize the part that says what the object is: axe head, key teeth, potion neck, hammer face.
- **Intersect instead of connect.** A handle can pass through a hammer head as a separate closed shape with no shared vertices. It saves triangles and time. Delete only faces that can never be seen.
- **Detail by color, then by silhouette, then by geometry.** A metal band on a barrel is a color change first; a raised ring only if it affects the outline.
- **Flat things get thickness** only if seen edge-on. Paper, leaves, flags and cloth can be single-sided planes with culling off, or thin solids.

**Asset class notes**

| Class | Pattern | Pivot | Watch for |
| --- | --- | --- | --- |
| Hand tools and melee weapons | Profile traced from side view, extruded, edges chamfered; grip 1.5 to 2 times real thickness | At the grip, aligned to the hand bone axis | Blades too thin to see edge-on |
| Firearms | Boxes and cylinders; separate meshes for magazine, slide, trigger if animated | Grip | Too much real-world detail breaking the style |
| Containers (crate, barrel, chest) | Box or 8 sided cylinder, color bands; lid separate if it opens | Bottom centre; lid at hinge | Every crate identical: make two or three variants |
| Furniture | Boxes with tapered legs | Bottom centre | Legs too thin |
| Pickups and consumables | Very simple, strong color, oversized | Centre, for spinning | Unreadable at pickup distance |
| Vehicles | Body shell from side profile; wheels as separate 8 to 12 sided cylinders | Body bottom centre; each wheel at its axle | Wheels merged into the body, impossible to spin |
| Foliage props | See terrain section | Base of trunk | Pivot above ground, plant floats on slopes |
| Building modules | On the grid, shared trim colors | Consistent corner or bottom edge | Sizes off-grid by a few millimetres, causing gaps |

**Modularity rules**

- Every dimension that touches a neighbour is a multiple of the grid unit.
- Pivots sit on grid points, in the same relative place on every piece of the same kind.
- Vertices on shared borders line up exactly; snap them.
- Test by building something in the engine with grid snapping on. Gaps, z-fighting and light leaks show up immediately.
- Hide joins with trim pieces, pillars and props rather than chasing perfect seams.

**Sets and variants**

- Design props in sets around a place or activity (blacksmith, kitchen, campsite), not one by one. A set shares palette, bevel size and proportion rules.
- Cheap variants: palette swap, damaged or open state, scale class (small, medium, large modeled separately), mirrored.
- Put all props of a set on one sheet in one scene, same light, and remove whichever one looks like it came from a different game.

**Interactive and animated props**

- Moving parts are separate objects with pivots at the hinge or axle, parented in a clear hierarchy. Simple motion (doors, levers, chests) is object animation or code, not bones.
- Name sockets or add empties where things attach: hand grip, muzzle, light position.
- Destructibles: model the intact and broken versions as separate assets and swap.

## Rules, patterns and anti-patterns

These are craft conventions, not laws. Each has a reason, and the reason tells you when to break it.

**Rules with reasons**

| Rule | Why | Break it when |
| --- | --- | --- |
| Every vertex earns its place: silhouette, deformation or color break | Unneeded vertices cost time, muddy shading and dilute the style | A loop is needed to keep face sizes even |
| Keep polygon density consistent across an asset and a scene | Uneven density reads as two art styles | A focal point (face, hero prop) deliberately gets more |
| One shading model per project | Mixed flat and smooth assets look like mixed asset packs | Never, within one game |
| One shared palette and material | Cohesion and draw calls | Special shaders: water, glass, emissive, foliage wind |
| Model at real scale on a fixed grid | Kits snap, physics behaves, assets from different days fit | Never for environment pieces |
| Judge at game camera distance in engine | That is the only view the player gets | Never |
| Exaggerate thin features | They vanish or flicker at distance | First-person or close-up assets |
| Bevels are one segment | More segments leave the style and add vertices | Large hero curves |
| Triangles are fine; n-gons only on flat rigid faces | Engines triangulate anyway; n-gons triangulate unpredictably on curves and bends |  |
| Loops at joints, tested by posing | Deformation is the only test of joint topology | Segmented characters need none |
| Choose triangulation on non-planar quads | The hidden edge changes shading and silhouette |  |
| Delete faces that can never be seen | Free savings in triangles and overdraw | The prop can be picked up, rotated or destroyed |
| Apply scale and rotation before export | Prevents broken normals, physics and animation |  |
| Start from real reference | Copying stylized work compounds its errors | Style-matching an existing kit, as a second reference |

**Patterns to reuse**

- Blockout, engine, refine: never polish before the engine check.
- Big, medium, small: three levels of form on every asset and in every scene.
- 70 / 30: about 70 percent simple rest area, 30 percent detail, on an asset and in a composition.
- Profile first: trace the most identifying view, then give it depth.
- Kit of parts: build variety from combinations, not unique models.
- One hero per set: one piece with extra care, the rest supporting it.
- Palette ramp with hue shift: every color is a small ramp that moves in hue as well as value.

**Anti-patterns reviewers spot at once**

- Decimated or auto-generated meshes passed off as low poly: random triangle sizes and directions.
- Low poly mesh with high-resolution realistic textures, or mixed texel density.
- Smooth shading on a blocky mesh with no sharp edges: dark smears across corners.
- Stripy regular triangulation on terrain.
- Over-saturated, full-brightness palette with no value structure.
- Detail spread evenly everywhere, no rest areas.
- Dense geometry on flat surfaces, sparse on curves.
- Dozens of materials on one asset.
- Flipped normals, doubled vertices, interior faces, unapplied scale.
- Pivot in the wrong place; asset off-grid.
- Assets from several packs with different bevel sizes, proportions and palettes in one scene.
- Realistic proportions with stylized rendering, or the reverse, without committing.

**Pre-export checklist**

- [ ] Silhouette reads in solid black from the game camera angle
- [ ] Triangle count within the written budget for its class
- [ ] No doubled vertices, loose geometry or interior faces
- [ ] Face Orientation overlay is all blue outside
- [ ] Shading set (flat, or smooth with sharp edges) and matches the project
- [ ] Non-planar quads triangulated deliberately
- [ ] One material, UVs on the shared atlas with margin
- [ ] Real-world scale, on the grid, scale and rotation applied
- [ ] Origin at the agreed pivot
- [ ] Named to convention; collision object or suffix present
- [ ] Backface culling enabled on the material
- [ ] Rigged assets: max four influences, weights normalized, tested in extreme poses
- [ ] Exported, validated, imported, viewed in engine beside its neighbours

## Design taste

Taste in low poly is the ability to see which edges, colors and shapes can be removed without losing the object, and to keep a whole set consistent. It is trained by comparison and critique, and it can be checked with a short list of questions.

**The questions a senior artist asks of any asset**

1. **Does it read?** In solid black, at game size, in under a second, to someone who has not seen it.
2. **Is every plane deliberate?** Could each facet be explained: this one catches the top light, this one turns the form. Accidental facets are the mark of generated or rushed work.
3. **Is the density even?** No cluster of tiny triangles next to large empty faces without a reason.
4. **Is there a hierarchy?** One primary shape, a few secondary, sparse tertiary. Same for color: one dominant, one secondary, one accent.
5. **Do the values work?** In grayscale, are the main forms still separated.
6. **Does it belong?** Next to ten other assets from the project, does anything about it (bevel size, saturation, proportion, facet size) stand out.
7. **Does it have character?** Some taper, lean, asymmetry or exaggeration that makes it feel made by a person.
8. **Does it serve the game?** The player can tell what it is for, and whether it can be used.

**Principles behind the questions**

- **Abstraction is choosing, not removing.** A good low poly fox is the five features that make it a fox, pushed. A bad one is a realistic fox with detail deleted.
- **Constraint creates cohesion.** A fixed palette, one bevel size, a segment-count rule and a facet-size range make unrelated objects look like one world. The constraint list is the style.
- **Lighting is part of the model.** Facets are placed to catch light. Rotate a light around the asset; planes should separate into clear tones from most directions.
- **Low fidelity shapes, high fidelity presentation.** The style looks cheap when both the meshes and the rendering are minimal. Soft bounce light, fog, color grading and depth of field over simple geometry is what modern low poly looks like ([Game Developer](https://gamedeveloper.com/design/how-to-make-low-poly-look-good)).
- **Restraint.** When unsure whether to add an edge or a color, do not.

**How to train the eye**

- **Deconstruct.** Open one professional asset a day in wireframe. Count triangles. Note where loops are, how cylinders are capped, how color is assigned. Write down one thing learned.
- **Master copies.** Rebuild a shipped asset from screenshots, then compare wireframes with the original if available. The differences are the lesson.
- **Paintovers and A/B.** Screenshot your asset next to the reference in the same scene. Mark every difference.
- **Variation drills.** Model the same object at 50, 150 and 500 triangles. Learn what each budget buys.
- **Collect and sort.** Keep a reference board of low poly work sorted into good and weak, and write why for each. Articulating the reason is what builds judgment.
- **Study outside the genre.** Paper craft, origami, wood carving, cubist and constructivist art, mid-century poster design, and toy design all solve the same reduction problem.
- **Seek critique** from people who do not know you. Self-review plateaus quickly.

**Reference games by lesson**

| Game | Study it for |
| --- | --- |
| A Short Hike | Low-resolution rendering over simple meshes; a full world from one small kit |
| Superhot | Extreme palette restraint; color as game information |
| Monument Valley | Geometry as composition; flat color and gradient lighting |
| Bad North | Tiny readable units, modular procedural islands |
| Totally Accurate Battle Simulator | Character through proportion and animation at very low detail |
| BattleBit Remastered | Low poly at large multiplayer scale |
| Untitled Goose Game | Smooth flat-color style with almost no texture |
| Sable | Line and flat color; strong silhouette-led world design |
| Townscaper | Modular rules producing organic variety |

Game names are from general knowledge and the [Wikipedia](https://en.wikipedia.org/wiki/Low_poly) and [hackmd](https://hackmd.io/@erlend/HyIkM1HVO) lists; the lessons are my reading. Look at each before taking the note on trust.

## Target look: the stone tower diorama

![Low poly stone watchtower diorama with pines on a faceted grass disc](poly-castle.png)

The reference image shared for this doc ([poly-castle.png](poly-castle.png)) is a round stone watchtower with a slate-blue cone roof and red flag, ringed by seven stacked-cone pines on a faceted grass disc with a dirt path. It is the faceted flat style presented as a diorama with soft, high-quality lighting. Everything below is my reading of the image, not information from its author.

**Why it works**

| Quality | What the image does |
| --- | --- |
| Silhouette | Tower, roof spike and flag form one tall shape; the pines step down from it on both sides into a triangle composition |
| Hierarchy | One hero (tower), one repeated secondary (pines), sparse tertiary (rocks, grass tufts, path) |
| Palette | About six hue families: warm grey stone, slate blue, two or three greens, brown wood, tan path, one red accent at the top |
| Accent | The only saturated warm color is the flag, placed at the highest point, so the eye lands on the tower |
| Value | Light stone against dark green trees separates the hero from its surround, in grayscale too |
| Facets | Every surface is flat shaded; the ground disc is irregular triangles, so light breaks it into many greens from one base color |
| Lighting | Soft key from upper left, soft contact shadows and ambient occlusion in crevices. Much of the appeal is here |
| Character | Wall tapers upward, stones protrude unevenly, battlements are slightly irregular, trees differ in height and lean |
| Rest areas | Plain wall between window and door; open grass in front |

**How to build it in Blender**

1. **Base.** Cylinder with 10 to 12 sides, short. Subdivide the top cap, triangulate, move vertices slightly in Z and XY. Shade Flat.
2. **Tower body.** 10 to 12 sided cylinder, tapered toward the top. Two or three loop cuts; scale one outward for the ledge under the battlements.
3. **Stonework.** Do not model every stone. Add 10 to 20 beveled cubes pushed partly into the wall, uneven in size and depth. A few loose blocks at the base tie it to the ground.
4. **Battlements.** Inset and extrude the top ring, then extrude alternate faces up for merlons. Nudge a few so they are not identical.
5. **Roof.** Cone with 8 to 10 sides, overhanging slightly. Thin cylinder pole; flag is a plane with a notch and two bends.
6. **Door and windows.** Inset a face, extrude inward, add a separate arched frame from a few boxes. Door planks and shutters are color, with one or two raised strips.
7. **Pines.** Trunk: 5 to 6 sided tapered cylinder. Foliage: 4 to 6 stacked cones of 6 to 8 sides, each smaller and slightly rotated. Jitter the lower rim vertices so the skirts look ragged. Make three sizes; do not scale one.
8. **Dressing.** Rocks from subdivision-1 icospheres cut with a few flat planes. Grass tufts of 3 to 5 thin triangles. The path is ground faces assigned a tan color.
9. **Color.** One palette atlas, about 12 swatches: three stone greys, three greens, two browns, slate, tan, red, dark window.
10. **Light.** One soft sun from upper left, a sky or fill light, ambient occlusion. In Blender, EEVEE with AO and soft shadows gets close.

**Budget and reality check**

- A scene like this fits in roughly 3,000 to 6,000 triangles (my estimate, not measured), under 800 for the tower.
- The image is a polished render, and possibly AI-generated: some stone and facet details merge in ways a modeler would not build, and it carries a stock-site watermark. Use it for mood, palette and composition. Take construction logic from real meshes in the reference packs.
- The soft shadows and occlusion will not appear by default in a game engine. Plan for baked lighting or vertex-color AO, screen-space AO, or a tuned real-time setup, and check the look in engine early.
- For game use the tower, each tree size, rocks and ground would be separate assets on a shared atlas, not one merged model.

## Reference catalog: scenes in the tower's family

The tower belongs to a recognizable genre: the low poly diorama. A small scene on a base, one hero structure, faceted flat shading, a tight palette, near-isometric camera, soft lighting. No list of such work can be complete; this catalog covers the recurring subjects, what each one teaches, and the search terms that find good examples.

**Subjects by theme**

| Theme | Classic subjects | What it trains | Search terms |
| --- | --- | --- | --- |
| Medieval and fantasy | Watchtower, castle keep, village houses, blacksmith, tavern, wizard tower, stone bridge, ruins, well, market stall | Stonework by suggestion, roofs, modular walls | low poly medieval village diorama; low poly castle; low poly fantasy house |
| Islands | Floating island, desert island with palm, pirate cove, volcano, island with waterfall | Faceted ground and cliffs, water, the underside rock mass | low poly floating island; low poly fantasy island |
| Coast and water | Lighthouse on rocks, fishing dock, boat, beach hut | Tall hero silhouette, rock clusters, water planes | low poly lighthouse; low poly harbor |
| Forest and wilderness | Cabin in the woods, campsite with tent and fire, treehouse, forest clearing, mountain peak | Tree variety, night lighting, emissive accents | low poly cabin; low poly campsite; low poly forest scene |
| Farm and countryside | Windmill, barn, farmhouse, crop fields, tractor, watermill | Repeating elements, field color blocking | low poly windmill; low poly farm diorama |
| Winter | Snowy cabin, ski lodge, igloo, frozen lake | Near-monochrome palette, value control | low poly winter scene |
| Desert and canyon | Mesa, oasis, western town, pyramid | Warm palette, large simple planes | low poly desert; low poly western town |
| Asian architecture | Pagoda, torii gate, shrine, tea house | Curved roofs at low segment counts | low poly pagoda; low poly japanese shrine |
| Interiors | Isometric room: bedroom, kitchen, cafe, workshop, classroom | Prop sets, clutter hierarchy, interior lighting | isometric low poly room; low poly kitchen diorama |
| City and modern | Street corner, shop, gas station, diner, city block | Signage, grid modules, vehicles | low poly city block; isometric low poly shop |
| Sci-fi | Mars cabin, space outpost, rover, lab | Hard-surface panels, emissive color | low poly space base; low poly sci-fi diorama |
| Mines and dungeons | Mine entrance, crystal cave, dungeon room, treasure room | Enclosed lighting, glowing crystals | low poly cave crystals; low poly dungeon |
| Creatures in scenes | Fox, deer, bear or dragon on a small terrain base | Animal reduction plus environment | low poly fox scene; low poly animals pack |

**Closest matches to the tower**

Build or study these next, in rising difficulty: lighthouse on a rock, windmill on a hill, cabin in the woods, floating island with a house, small medieval village, castle with walls and gate.

**Where to browse**

- **Sketchfab.** Models open in 3D with a wireframe inspector, which beats any still image. It has run low poly contests whose entries are a ready-made gallery: an isometric room challenge capped at 15k polygons ([Sketchfab blog](https://sketchfab.com/blogs/community/sketchfab-low-poly-challenge-isometric-room)) and a Low Poly Fantasy Island contest ([artist write-up](https://sketchfab.com/blogs/community/art-spotlight-the-wandering-island)).
- **Sketchfab Art Spotlight** articles: artists explain how one diorama was made, for example a [kitchen diorama](https://sketchfab.com/blogs/community/art-spotlight-kitchen-diorama/) and a [Tokyo diorama](https://80.lv/articles/tips-on-creating-stylized-3d-content/?amp=1) whose author describes budgeting vertices for real-time viewing.
- **Dribbble and Behance**, tags `lowpoly`, `diorama`, `isometric`, `blender3d`. Example portfolios with cabins, lighthouses and islands: [mwind](https://dribbble.com/mwind) and [Aaron Weyenberg](https://dribbble.com/aaronweyenberg/shots).
- **ArtStation**, search "low poly diorama" or "stylized diorama".
- **Polygon Runway** on YouTube: step-by-step Blender dioramas in this exact genre.
- **Artist lists**, such as IconScout's [low poly artists to follow](https://iconscout.com/blog/low-poly-3d-artists-to-follow).
- **Asset packs** from the Resources section: KayKit Medieval Hexagon and Forest Nature, Kenney's castle, nature and town kits, Quaternius medieval and nature packs. These are real game meshes of the same subjects.

**How to use a reference**

- Prefer references you can orbit and inspect. Many image-search results for this genre are AI-generated or stock renders; they are fine for mood and palette, and unreliable for how things are built.
- For each saved reference, note three things: the palette (count the hues), the hero-to-support ratio, and one construction idea to steal.
- Sort saved references into the style families from the first section. A board that mixes faceted, smooth and PS1 styles will pull your work in three directions.

## Practice path and proof

Skill here is built by finishing small assets against written criteria and having something other than your own opinion check them. Six stages, each ending in an output that can be verified.

| Stage | Build | Proof it is right |
| --- | --- | --- |
| 1. Dissect | Open 20 assets from Kenney, Quaternius and KayKit. Record triangle count, material count, cylinder sides, how color is applied | A filled table of real numbers that replaces the approximate budgets in this doc |
| 2. Style sheet | One page: shading model, palette atlas, grid unit, bevel size, segment rules, budgets per class | Another person can read it and predict what an asset should look like |
| 3. Ten props | One themed set on the shared atlas, each from real reference | Within budget; one material; five people name each prop from its black silhouette |
| 4. The tower diorama | Rebuild the target look as separate assets: tower, three pine sizes, rocks, ground | Side-by-side with the reference; under the triangle estimate; clean glTF Validator report; running in engine with frame time and draw calls recorded |
| 5. Modular kit | Floor, wall, corners, door, roof on the grid; assemble three different buildings in engine | No gaps or z-fighting with grid snap on; three buildings look distinct |
| 6. Character and animal | One segmented character, one skinned quadruped, each with idle and walk | Extreme-pose screenshots with no collapse; animations loop cleanly in engine; critique thread posted on Polycount or r/low\_poly and acted on |

**Ground rules for practice**

- Time-box. Thirty to ninety minutes per prop. Low poly rewards many finished pieces over one polished one.
- Finish means in engine. An asset that only exists in Blender is not counted.
- Keep every version. Comparing month one with month three is the clearest evidence of progress.
- After each asset, write one sentence on what you would do differently. That log becomes your own rule set.

**What this doc cannot tell you**

- Whether the approximate triangle budgets and bone counts match your target platform. Stage 1 and the engine profiler settle that.
- Whether the Blender shortcuts match your version; the manual does.
- Which engine you are targeting. Export settings, collision conventions and shaders differ; the pipeline section leans on Godot's documentation because it was the most explicit.

## Resources

Start with the reference meshes and the primary documentation; tutorials come third.

**Reference meshes to dissect (free, CC0)**

| Source | What it is | Study it for |
| --- | --- | --- |
| [Kenney](https://kenney.nl/assets) | Large library of CC0 game asset kits | Extreme economy, modular kits, consistent scale |
| [Quaternius](https://quaternius.com) | CC0 packs: characters, animals, nature, modular dungeons and sci-fi ([OpenGameArt index](https://opengameart.org/content/all-cc0-uploader-quaternius)) | Rigged and animated animals and characters |
| [KayKit by Kay Lousberg](https://kaylousberg.itch.io) | CC0 packs with one gradient atlas per pack | Gradient atlas texturing, chunky stylized props, rigged adventurers |
| [itch.io CC0 low poly tag](https://itch.io/game-assets/assets-cc0/tag-low-poly) | Many smaller authors | Range of styles, including PS1 |
| [Poly Pizza](https://poly.pizza) | Searchable low poly model index | Quick lookup of how others solved one object |
| [Sketchfab](https://sketchfab.com) | Model viewer with wireframe and UV inspector | Reading topology without downloading |

Commercial benchmark: Synty's POLYGON series on the Unity Asset Store and Fab. Not free, but the store pages and demo scenes show how a large kit is scoped and kept consistent.

**Primary documentation**

- [Blender Manual](https://docs.blender.org/manual/en/latest/): modeling tools, modifiers, and the [glTF exporter](https://docs.blender.org/manual/en/latest/addons/scene_gltf2.html).
- [Godot: importing 3D scenes](https://docs.godotengine.org/en/stable/tutorials/assets_pipeline/importing_3d_scenes/index.html), including [name suffixes](https://docs.godotengine.org/en/stable/tutorials/assets_pipeline/importing_3d_scenes/node_type_customization.html).
- Unity manual: model import and graphics performance; Unreal: static and skeletal mesh pipeline docs.
- [Khronos glTF](https://www.khronos.org/gltf/) specification and [Validator](https://github.khronos.org/glTF-Validator/).
- [Polycount wiki](http://wiki.polycount.com/wiki/Polycount): Topology, Limb Topology, Texel Density, Modular environments. The long-standing game art reference.

**Articles and talks**

- [How To Make Low Poly Look Good](https://gamedeveloper.com/design/how-to-make-low-poly-look-good), Pontus Albrecht, Game Developer: lighting, color and presentation.
- [A Comprehensive History of Low-Poly Art](https://killscreen.com/poly-generational-2), Kill Screen, three parts: the art-historical framing.
- Adam Robinson-Yu, GDC 2020 talk on building A Short Hike as a solo developer (on the GDC YouTube channel).
- [Performance Art 3: Polygons don't matter](https://learn.microsoft.com/fr-fr/archive/blogs/torgo3000/performance-art-3-polygons-dont-matter): vertex count versus polygon count.
- [Modular Kits in 3D environments](https://wiki.beyondskyrim.org/w/images/e/e7/Bernstein_Mike_ModularKits3d.pdf), Mike Bernstein, thesis.
- [Texture planning for modular environments](https://80.lv/articles/quick-tip-texture-planning-for-modular-environments), 80 Level.

**Video teachers (search by name; not opened for this research)**

- Grant Abbitt: Blender fundamentals and low poly beginner series.
- Imphenzia: fast low poly modeling with gradient palette texturing.
- Polygon Runway: stylized low poly dioramas, close to the tower reference.
- Blender Studio: official training and open production files.

**Tools**

- [Blender](https://www.blender.org) and the [Blender Extensions](https://extensions.blender.org) platform.
- [PureRef](https://www.pureref.com) for reference boards.
- [Lospec palette list](https://lospec.com/palette-list) for limited palettes.
- Mixamo for humanoid auto-rigging and animations to test characters quickly.
- Krita or any pixel editor for atlas textures.

**Communities for critique**

- [Polycount forum](https://polycount.com), [Blender Artists](https://blenderartists.org), r/low\_poly and r/blender, and the Discord servers of Kenney, KayKit and Synty.

**Off-topic books that build the eye**

- Color and Light, James Gurney: value and color temperature.
- Animal anatomy references for artists (Eliot Goldfinger; Ellenberger, Baum and Dittrich) and Muybridge's Animals in Motion.
- The Animator's Survival Kit, Richard Williams: timing and gaits.

## Sources and limits

Pages opened for this doc are linked inline where their facts are used. Three could not be read by the fetcher: the Blender manual glTF page and the Godot formats page (facts taken from search excerpts of those same pages) and the Polycount wiki. Resource links in this section were not all opened; each is the publisher's own address as best known. Shortcuts, budget ranges, bone counts and the reference-game notes come from general knowledge and are marked as such where they appear.
