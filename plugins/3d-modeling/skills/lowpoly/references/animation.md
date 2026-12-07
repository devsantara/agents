# Animation playbook

How to rig and animate faceted low poly assets with lowpoly_kit so the motion
is cheap, portable and alive. Read the section for the asset class you are
animating; the formulas are starting points, tune them by looking at the
filmstrips and `motion_range_m`.

Contents: Principles · Rig patterns · Axes and signs · Clip sets per class ·
Loop math · Recipes (idle, biped walk/run, one-shots, quadruped gaits, bird,
fish, snake, tails/ears, foliage, flags, fire, props, pickups, spins) ·
Timing and amplitude · Checklist

## Principles

- **Rigid, segmented motion suits paper.** Parts rotate at joints; nothing
  stretches. Bind parts rigidly (`.to(bone)`); use `.to_chain()` only for one
  continuous form that must bend (trunk, tail, snake, tentacle).
- **Every moving piece is a bone, never a separate animated object.** One
  mesh, one material, one draw call; clips export as skeletal animation every
  engine reads. Doors, lids, levers, wheels and blades are bones too.
- **Never animate the root object.** Locomotion is in place (no root motion);
  the game moves the character. This keeps clips valid wherever the asset sits.
- **Overlapping action is the cheapest life.** A child bone repeats its
  parent's motion a little later (negative phase) and a little larger. Head
  after spine, tail after hips, tree top after trunk, flag tip after flag root.
- **Pose to pose for actions.** Strong key poses, few in-betweens: anticipation,
  action, overshoot, settle. Low poly hides rough in-betweens and rewards snap.
- **Micro-animation is what reads as quality.** A blink, a breath, an ear flick,
  a leaf flutter. Keep them small and irregular in timing, never zero.
- **Optional stop motion:** `step=2` (constant keys on twos) gives the DOGWALK
  paper feel. Pick it per project, not per asset.

## Rig patterns

| Body plan | Bones (deform) | Notes |
|---|---|---|
| Humanoid (style standard) | root, hips, spine, head, eyes, upper_arm/forearm/hand ×2, thigh/shin/foot ×2 = 17 | Add `chest` or `neck` only if the design needs it. Sockets: hat, hand_r, hand_l |
| Quadruped | root, pelvis, spine_1..2, chest, neck_1..2, head, jaw?, ear ×2, tail_1..3, per leg 3 (upper, lower, foot) | Hind legs Z-shaped (hip, knee forward, hock back); front legs straighter, elbow against the chest |
| Bird | root, body, neck_1..2, head, wing_1..2 ×2, leg ×2, tail | Model wings half open so both folded and spread poses work |
| Fish | root, spine_1..4, tail fin | Or no bones and a vertex shader in engine |
| Snake / worm | `a.chain("seg", points)` 6-10 bones + `.to_chain()` | Traveling wave along the chain |
| Insect / spider | body, head, per leg 2 | Segmented rigid parts: arthropods are already rigid |
| Tree / plant | root, trunk_1..3, branch or canopy bones | Canopy clumps on their own bones: rustle out of phase |
| Prop | root + one bone per moving part, head at the hinge/axle | Lid bone head on the hinge line; wheel bone head on the axle |

Bone heads are pivots: place them exactly on the joint (elbow, hinge, axle).
Joints need overlap so rotation never opens a gap: a faceted ball (`blob`,
subdiv 0) at shoulders, hips and knees, or parts that run past the joint.

## Axes and signs

Pose values are in armature axes: +X is the asset's left (screen right when
you face it), +Y is back, +Z is up; the asset faces -Y.

| Want | Bone points | Rotation |
|---|---|---|
| Lean/nod forward | up (+Z): spine, head, trunk | `rot=(+a, 0, 0)` |
| Swing a leg or arm forward | down (-Z): thigh, upper_arm | `rot=(-a, 0, 0)` |
| Bend a knee (shin goes back) | down | `rot=(+a, 0, 0)` on the shin |
| Bend an elbow (hand comes forward/up) | down | `rot=(-a, 0, 0)` on the forearm |
| Raise left arm sideways (+X side) | down | `rot=(0, -a, 0)`; right arm `rot=(0, +a, 0)` |
| Turn head/torso to its left | up | `rot=(0, 0, +a)` |
| Tilt head toward its left shoulder | up | `rot=(0, +a, 0)` |
| Open a back-hinged lid/door upward | up | `rot=(-a, 0, 0)` |
| Blink | eyes bone at eye height | `scale=(1, 1, 0.1)` |
| Bob / sink | any | `loc=(0, 0, dz)` (usually on hips or root-child) |

If a motion goes the wrong way, flip the sign; the filmstrip shows it at once.

## Clip sets per class

Names are what the engine sees (NLA track names). Loops end in `_loop`.

| Class | Minimum | Nice to have |
|---|---|---|
| Player / NPC | idle_loop, walk_loop | run_loop, jump, fall_loop, land, interact or attack, hit, death, talk_loop, wave |
| Creature / animal | idle_loop, walk_loop | run_loop, eat_loop or graze_loop, attack, hit, death, alert |
| Tree / plant / grass | wind_loop | wind_strong_loop |
| Flag, banner, cloth sign | wind_loop | |
| Door, chest, gate | open, close | open_idle_loop, locked_rattle |
| Lever, switch, button | on, off | |
| Windmill, waterwheel, fan | spin_loop | |
| Pickup (coin, gem, tool on the ground) | idle_loop (bob + slow turn) | collect |
| Fire, torch, crystal | flicker_loop | |
| Tools / held props | none (the character animates them) | use (if the tool itself moves, e.g. a drill bit) |

Ask what the game needs before building one-shots the brief did not mention;
idle (and walk for anything that moves) is the default.

## Loop math

`t` runs 0 to 1 over the clip. A loop is seamless when every term returns to
its start at t = 1:

- `wave(t, n, phase)` with **integer n**. n = 1: one swing per loop; n = 2:
  twice (walk bob happens twice per two-step cycle).
- Overlap: same wave, child phase `-0.05 .. -0.2`, amplitude ×1.2-1.6.
- Irregular but loopable: `loop_noise(t, seed)` (sum of integer-frequency
  sines), or add `0.3 * wave(t, 3, 0.17)` to a main wave.
- Blinks and twitches: `pulse(t, center, width)` returns 0..1; width 0.03-0.05
  of a 3 s loop ≈ 0.1-0.15 s. Put the blink off-center (0.6) so it does not
  coincide with the loop seam.
- Swing phases: `max(0, cwave(t))` is "only during the first and last
  quarter": used for knee bend in the swing phase.

## Recipes

Amplitudes in degrees unless noted. `sl = wave(t)`, `sr = wave(t, 1, 0.5)`.

**Humanoid idle_loop** (2.5-4 s, 60-96 frames)
- breath: spine `rot x 1.2..2 * wave(t)`; optional chest scale 1 + 0.01·wave
- weight shift: hips `loc x 0.006..0.01 * wave(t, 1, 0.25)`
- head drift: head `rot x -2 * wave(t, 1, -0.12)`, `rot z 3 * wave(t, 1, 0.35)`
- arms hang loose: upper_arm `rot x 1.5 * wave(t, 1, -0.1)`, slight abduction ±2-3
- forearms slightly bent: `rot x -6..-10` constant
- blink: eyes `scale (1, 1, 1 - 0.9 * pulse(t, 0.62, 0.035))`
- motion_range_m: 0.03-0.08

**Feet on the floor.** Legs that swing about the hip lift the foot by
`L (1 - cos angle)`, and a hip bob added by hand easily drives the planted
foot into the ground (the villager example sank 4 cm before this rule). Pass
`ground="hips"` (`"pelvis"` for animals: the bone that carries every leg) to
`a.cycle` / `a.clip` for walks, trots, idles and turns: at every key the
build moves that bone so the lowest foot is back on the floor, which also
gives the right low-at-contact bob. The motion check reports `sinks` (a foot
over 2 cm under the floor) and lists per foot the share of the loop it is
planted and its phase (`report.json` clips.ground_contacts).

**Biped walk_loop** (in place, 0.9-1.1 s = 22-26 frames, keys 12, `ground="hips"`)
- thighs `rot x -24..-28 * sl` / `* sr`; shins `+38..45 * max(0, cwave(t))` (right: phase 0.5)
- feet `-10..-14 * max(0, cwave(t, 1, -0.1))` lift the toe in swing
- hips bob `loc z 0.02..0.03 * cwave(t, 2)` (low at contact), twist `rot z 4..6 * sl`
- spine counter-twist `rot z -6..-8 * sl`, lean `rot x 3..5`
- arms oppose legs: upper_arm_l `rot x +18..22 * sl`, forearms `-12..-16` minus a little in the back swing
- head stays level-ish: counter the spine twist by a third
- motion_range_m: 0.5-0.8 for a 1.6 m character

**Biped run_loop** (0.55-0.7 s, 14-17 frames): thighs ±40-50, shins up to 80-95,
lean spine +10..14, bob 0.05-0.07 with both feet off the ground at mid-stride,
arms bent at 70-90 and swinging ±30-40.

**One-shots, pose to pose** (frame numbers at 24 fps)
- jump: 0 stand, 4 crouch (hips loc z -0.12, thighs -35, shins +70), 7 push (stretch),
  10-16 air (tuck legs), 20 land crouch, 26 recover. Keep the root on the ground: the game moves it up.
- attack / tool swing (pickaxe, axe, sword): 0 ready, 6-8 wind-up (arm back and up,
  spine twist away, rot -100..-140 on upper_arm), 10-11 strike (fast, past the target),
  13 contact hold, 18-22 follow-through, 28-32 recover. Anticipation long, strike short.
- interact / pick up: reach 8, hold 14, return 22.
- hit: 0 rest, 2 snap back (spine -12, head -18), 8 overshoot forward slightly, 14 settle.
- death: 0, 6 stagger, 14 knees buckle (hips loc z down), 22 fall (spine rot x -80..90
  via hips), 26 bounce, 30 still. Non-looping; hold the last pose.
- wave (greeting): raise arm sideways 120-150 over 6 frames, forearm wiggle ±25 at 3 Hz, lower.

**Quadruped walk_loop** (4-beat: LH, LF, RH, RF): phase per leg
`LH 0, LF 0.25, RH 0.5, RF 0.75`. Upper leg `rot x -22 * wave(t, 1, -phase)`;
lower leg bends in swing `+35 * max(0, cwave(t, 1, -phase))` (hind hock bends
the other way: `-35` on the lower hind bone); spine roll `rot y 3 * wave(t, 2)`;
head bob `rot x 3 * wave(t, 2, -0.1)`; tail sway `rot z 8 * wave(t, 1, -0.2)`.
Trot: diagonal pairs share a phase (LH+RF 0, RH+LF 0.5), faster (0.5-0.7 s),
upper legs `±28..35`, lower legs bend in swing only (`max(0, ...)`), paws flex in
swing; `ground="pelvis"` keeps the stance pair on the floor (no flight phase
for a game trot). Check in `report.json`: the two paws of a diagonal pair have
the same `forward_peak_phase` (within 0.15), each paw `planted_share` 0.35-0.6,
`drift_m` under 0.1. Tail: 2-4 bones, `rot z 6..10 * wave(t, 2, -0.15 * i)` (lagging
down the chain), ears a small counter-bob.
Gallop: suspension phase, spine flex ±10, legs gathered under the body.

**Quadruped idle_loop**: breath on spine and chest, head looks around
(rot z ±10 over the loop, held), ear twitch `pulse` on one ear only, tail slow
sway with overlap down the chain, a blink.

**Bird**: flap_loop wings `rot y ±50..70 * wave(t)` with wing_2 lagging (phase
-0.12, ×1.3); body bob opposite to the down-stroke. idle: head jerks (step=2 suits it), tail flick.

**Fish swim_loop**: traveling wave down the spine, each bone `rot z
A_i * wave(t, 1, -0.15 * i)` with A growing toward the tail (4, 7, 11, 16).

**Snake / worm**: same traveling wave on a `chain`, plus a small `rot x` lift.

**Tails, ears, antennae**: chain with overlap; ears get rare twitches
(`pulse`) rather than continuous motion.

**Foliage wind_loop** (4-8 s): trunk bones `rot x/y` with integer waves and
growing amplitude up the trunk (see the pine example); canopy clumps on their
own bones add `loop_noise` rustle 1-3. Gentle: tip moves ~5% of tree height
(0.15-0.3 m for a 4-5 m tree). Grass tufts and flowers: 1-2 bones, larger angles.

**Flag / banner wind_loop**: 3-4 bones along the cloth from the pole; each
`rot z 10..25 * wave(t, 2, -0.12 * i)` growing toward the free end, plus
`loop_noise` flutter on the last bone.

**Fire / torch flicker_loop**: flame bones `scale (1, 1, 1 + 0.15 * loop_noise(t, seed, 4))`,
small `rot` jitter, `step=2` reads as stylized flame.

**Door, chest, gate, shutter, cupboard door**: the leaf's bone on its hinge
line (`a.hinge`). `clip("open", {0: closed, 4: a small hitch the opening way
(-3), 12: overshoot (-112), 17: (-96), 22: rest (-102)})`; close: swing back,
land exactly shut, bounce open 3-5 degrees and settle shut. Never past shut:
the leaf would pass into the frame or body (the motion check reports it as a
`collision`). See prop_chest_a. Two doors of a cupboard swing apart (left
door one way, right door mirrored), never into each other.

**Drawer**: `clip("drawer_open", {0: closed, 10: {"drawer": {"loc": (0, -0.8 *
depth, 0)}}, 13: {... -0.75 * depth}})`, straight out along -Y.

**Hanging sign / lantern wind_loop** (3-5 s): one bone with its head on the hook
line at the top; `rot` about the hook axis `7 * wave(t) + 2 * wave(t, 2, 0.2)`
degrees. The chains ride on the same bone; the hooks stay put.

**Pickup idle_loop** (2-3 s): bone at the object's center: `loc z 0.05 * wave(t)`,
`rot z 360 * t` with `interp="LINEAR"` and keys ≥ 12. Pickup pivot is the center, not the base.

**Constant spin** (windmill, wheel, fan): `rot` axis angle `360 * t`, `interp="LINEAR"`,
keys 12-24 (each key under 90 degrees apart). The bone head on the axle (a.wheel's
`.center`), the bone along the axle; the motion check reports `wobble` (spinning
off-center) and `bob` (the lowest point rising and sinking: too few rim sides).

## Timing and amplitude

| Clip | Length | motion_range_m (typical) |
|---|---|---|
| idle (character) | 2.5-4 s | 0.03-0.08 |
| walk | 0.9-1.1 s | 0.5-0.8 |
| run | 0.55-0.7 s | 0.8-1.2 |
| wind (tree 4-5 m) | 4-8 s | 0.15-0.35 |
| wind (bush, grass) | 2-4 s | 0.05-0.15 |
| creature idle | 3-5 s | 0.03-0.1 |
| door/chest open | 0.6-1 s | whole lid travel |

`motion_range_m` is the largest distance any vertex travels during the clip.
Near zero means the motion is invisible in game; far above the table means
it will look frantic or break the silhouette.

## Checklist

- [ ] Every clip the brief needs exists; loops end in `_loop` and `loop_seam_error` is 0
- [ ] Filmstrip shows the intended motion in the right direction
- [ ] No gaps open at joints in the extreme frames (look at the filmstrip)
- [ ] The build reports no `collision`, `detaches`, `sinks`, `wobble` or `bob` (motion check)
- [ ] Idle has at least two independent micro-motions (breath + blink, sway + rustle)
- [ ] One-shots have anticipation and settle, and end in a pose the next clip can blend from
- [ ] Root object never animated; locomotion in place
