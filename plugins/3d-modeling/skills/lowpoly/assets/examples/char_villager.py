"""Farmer villager NPC + straw hat accessory. Two assets from one build script.

Game art notes (refs/refs.png: farmer NPCs in box-head and chibi character
packs and farming games; one real photo of bib overalls for the cut)
- Archetype: bib overalls over a bright shirt with rolled sleeves, a wide
  straw sun hat (brim 1.6x the head width: the one silhouette shape), big
  chunky hands and boots. Games push the hat and hands 1.3x and keep the face
  friendly: brows, blush, a block nose.
- Games drop / add: real seams, stitching and work-wear clutter go; brass
  buttons, a chest pocket with a flap and a red shirt are the accents they keep.
- Supporting details: straps crossing to the back, buttons where straps meet
  the bib, chest pocket, collar, sleeve and trouser cuffs, ears, brows, blush.
- Box-head stylization (the low poly references): head ~1/3.5 of the height,
  sticker eyes, block nose, ears as blocks, hair as a few slabs; limbs as
  6-sided tubes with ball joints; 800-2,000 faces.
- Colors: denim blue overalls (cloth_blue / cloth_navy), red shirt, straw
  yellow hat with red_dark band, bark_dark boots and hair, gold buttons.
- Real world: the bib reaches mid-chest and the straps cross on the back.

Brief
- What: friendly background NPC, paper-toy build (segmented rigid parts, no
  smooth skinning), seen from a 3/4 game camera at 5-15 m and up close in
  dialogue.
- Size: 1.6 m to the top of the hair, 3.5 heads tall (style humanoid
  standard), faces -Y. Budget 'character' (500-5000): ~1300, spent on the
  details that tell who he is, not on smoother curves.
- Pivot: between the feet on the ground.
- Rig: 17 bones, every part bound rigidly (weight 1.0), parts overlap at the
  joints (shoulder and knee balls) so rotations never open a gap.
- Sockets: hat (brim height on the head axis), hand_r, hand_l (palm).
- Clips: idle_loop 3 s (breath, weight shift, head drift, blink),
  walk_loop 1 s (two steps, in place: no root motion).
- Hat: separate asset so any character can wear it; rim at z=0 = socket.
- Identity traits pushed: overalls with straps and brass buttons over a red
  shirt with rolled sleeves (= farmer), box head with ears, brows and blush,
  big hands with thumbs, chunky boots with soles; the hat brim is the one
  distinguishing silhouette shape.

Detail ladder used (big -> small): silhouette (hat, boots, hands) ->
clothing layers with real edges (bib, back panel, straps, collar, sleeve and
trouser cuffs) -> small accents (buttons, pocket, brows, ears, blush).
"""

from lowpoly_kit import cwave, pulse, wave

# --------------------------------------------------------------------- hat
HAT = dict(name="acc_hat_straw", category="acc", description="Straw sun hat, fits the humanoid 'hat' socket")


def build_hat(a):
    r = a.style["humanoid"]["hat_inner_radius"]    # opening must clear the standard box head
    # one lathe: brim underside -> folded rim edge -> brim top -> band -> crown
    # -> tip. The rim is a single fold, not a thin band (thin bands = slivers)
    hat = a.lathe("hat", [(r + 0.005, 0.0), (r + 0.17, -0.025), (r + 0.01, 0.03),
                          (r + 0.002, 0.065), (r - 0.02, 0.15), (0.0, 0.18)],
                  sides=10, color="straw", caps=(False, True))
    hat.paint_where(lambda c, n: 0.03 < c.z < 0.065, "red_dark")        # hat band, the accent
    hat.jitter(0.012, axes="z", only=lambda co: co.length > r + 0.1)     # wavy straw brim
    # worn accessories need no collision; open bottom: the head fills it


# --------------------------------------------------------------- villager
VILLAGER = dict(name="char_villager", category="char", description="Farmer villager NPC, idle + walk, wears acc_hat_straw")

SHIRT, SHIRT_DARK = "red", "red_dark"
OVERALL, OVERALL_DARK = "cloth_blue", "cloth_navy"
HAIR = "bark_dark"


def build_villager(a):
    S = a.style["humanoid"]
    hw, hd, hh, hz = S["head_width"], S["head_depth"], S["head_height"], S["head_bottom_z"]
    front = -hd / 2                                   # face plane (y) of the box head

    # ---- head (box head: the paper-toy read) built to the style's head
    # contract so every hat fits; face stickers; hair stays inside a hat
    a.box("head", (hw, hd, hh), at=(0, 0, hz), color="skin", chamfer=0.035).to("head")
    a.box("hair_top", (hw - 0.02, hd - 0.02, 0.07), at=(0, 0.01, hz + hh - 0.02), color=HAIR, chamfer=0.02).to("head")
    a.box("hair_back", (hw + 0.03, 0.1, 0.3), at=(0, hd / 2 - 0.03, hz + 0.12), color=HAIR, chamfer=0.02).to("head")
    a.box("nose", (0.06, 0.06, 0.07), at=(0, front - 0.01, 1.26), color="skin_tan", chamfer=0.01).to("head")
    a.box("mouth", (0.07, 0.012, 0.014), at=(0, front - 0.004, 1.19), color="red_dark").to("head")
    for side, x in (("l", 1), ("r", -1)):
        a.box(f"eye_{side}", (0.045, 0.02, 0.07), at=(0.085 * x, front - 0.003, 1.33), color="ink").to("eyes")
        a.box(f"brow_{side}", (0.07, 0.02, 0.022), at=(0.088 * x, front - 0.005, 1.4), rot=(0, -8 * x, 0),
              color=HAIR).to("head")
        a.box(f"blush_{side}", (0.06, 0.01, 0.03), at=(0.13 * x, front - 0.001, 1.25), color="rose").to("head")
        a.box(f"ear_{side}", (0.04, 0.07, 0.1), at=(x * (hw / 2 + 0.012), 0.01, 1.24), color="skin_tan",
              chamfer=0.01).to("head")
        a.box(f"sideburn_{side}", (0.03, 0.08, 0.12), at=(x * (hw / 2 - 0.004), 0.08, 1.27), color=HAIR).to("head")

    # ---- torso (shirt) and hips (overall), lathed then squashed front-to-back
    torso = a.lathe("torso", [(0.17, 0.74), (0.2, 0.9), (0.2, 1.04), (0.13, 1.14)], sides=8, color=SHIRT)
    torso.scale((1, 0.75, 1)).to("spine")
    a.lathe("collar", [(0.1, 1.1), (0.15, 1.13), (0.115, 1.18)], sides=8, color=SHIRT_DARK).scale((1, 0.8, 1)).to("spine")
    hips = a.lathe("hips", [(0.165, 0.58), (0.185, 0.68), (0.18, 0.8)], sides=8, color=OVERALL)
    hips.scale((1, 0.75, 1)).to("hips")

    # overall bib and back panel: layers cut from the torso (real edges), then
    # straps over the shoulders with brass buttons, a chest pocket
    bib = torso.shell("bib", lambda c, n: n.y < -0.45 and c.z < 1.0, OVERALL, thickness=0.012)
    torso.shell("back_panel", lambda c, n: n.y > 0.45 and c.z < 0.95, OVERALL, thickness=0.012)
    # chest pocket: a raised plate that follows the bib, a deeper flap and a
    # gold button. Same cloth color: its edges and the button make it read.
    # (Never a dark flat box or a dark flap: dark marks read as holes.)
    a.ridge("pocket", bib, [(0.03, -0.2, 0.82), (0.03, -0.2, 0.89)], width=0.1, height=0.01, taper=0,
            across=3, color=OVERALL)
    a.ridge("pocket_flap", bib, [(0.03, -0.2, 0.872), (0.03, -0.2, 0.9)], width=0.108, height=0.02, taper=0,
            across=3, color=OVERALL)
    a.ridge("pocket_button", bib, [(0.03, -0.2, 0.876), (0.03, -0.2, 0.89)], width=0.024, height=0.03, taper=0,
            across=2, color="gold")
    for side, x in (("l", 1), ("r", -1)):
        a.strap(f"strap_{side}", [(0.1 * x, -0.168, 0.95), (0.105 * x, -0.13, 1.1), (0.1 * x, 0.0, 1.16),
                                  (0.1 * x, 0.12, 1.1), (0.1 * x, 0.165, 0.92)],
                width=0.045, thickness=0.012, out=lambda p: (0.0, p.y, 0.35), color=OVERALL).to("spine")
        a.box(f"button_{side}", (0.03, 0.014, 0.03), at=(0.1 * x, -0.18, 0.94), color="gold").to("spine")

    # ---- left limbs, mirrored to the right (left = +X: the character faces -Y)
    a.blob("shoulder_l", (0.14, 0.14, 0.14), at=(0.215, 0, 1.04), color=SHIRT, subdiv=0).to("upper_arm_l")
    a.tube("upper_arm_l", [(0.22, 0, 1.04), (0.255, 0, 0.85)], [0.065, 0.055], sides=6, color=SHIRT).to("upper_arm_l")
    a.cylinder("sleeve_l", 0.066, 0.05, sides=6, at=(0.254, 0, 0.84), rot=(0, 10, 0), color=SHIRT_DARK).to("upper_arm_l")
    a.blob("elbow_l", (0.1, 0.1, 0.1), at=(0.256, 0, 0.85), color="skin", subdiv=0).to("forearm_l")
    a.tube("forearm_l", [(0.256, 0, 0.85), (0.275, -0.01, 0.67)], [0.05, 0.045], sides=6, color="skin").to("forearm_l")
    a.hand("hand_l", "l", at=(0.277, -0.012, 0.69), rot=(0, 6, 0), size=0.17, color="skin").to("hand_l")
    a.blob("hip_l", (0.15, 0.15, 0.13), at=(0.09, 0, 0.64), color=OVERALL, subdiv=0).to("thigh_l")
    a.tube("thigh_l", [(0.09, 0, 0.64), (0.1, 0, 0.36)], [0.075, 0.064], sides=6, color=OVERALL).to("thigh_l")
    a.blob("knee_l", (0.125, 0.125, 0.12), at=(0.1, 0, 0.36), color=OVERALL, subdiv=0).to("shin_l")
    a.tube("shin_l", [(0.1, 0, 0.36), (0.1, 0, 0.12)], [0.06, 0.058], sides=6, color=OVERALL).to("shin_l")
    a.cylinder("trouser_cuff_l", 0.07, 0.045, sides=6, at=(0.1, 0, 0.125), color=OVERALL_DARK).to("shin_l")
    a.boot("boot_l", at=(0.1, 0.0, 0.0), length=0.26, width=0.13, height=0.16, color="bark_dark",
           sole_color="charcoal").to("foot_l")
    for p in [x for x in a.parts if x.name.endswith("_l") and x.bone and x.bone.endswith("_l")]:
        p.mirror("X", name=p.name[:-2] + "_r").to(p.bone[:-2] + "_r")

    # ---- rig (armature space = asset space)
    a.bone("root", (0, 0, 0), (0, 0, 0.25))
    a.bone("hips", (0, 0, 0.6), (0, 0, 0.79), parent="root")
    a.bone("spine", (0, 0, 0.79), (0, 0, 1.1), parent="hips")
    a.bone("head", (0, 0, 1.12), (0, 0, 1.55), parent="spine")
    a.bone("eyes", (0, -0.18, 1.33), (0, -0.28, 1.33), parent="head")   # scale Z on this bone = blink
    for s, x in (("l", 1), ("r", -1)):
        a.bone(f"upper_arm_{s}", (0.22 * x, 0, 1.04), (0.255 * x, 0, 0.85), parent="spine")
        a.bone(f"forearm_{s}", (0.256 * x, 0, 0.85), (0.275 * x, -0.01, 0.69), parent=f"upper_arm_{s}")
        a.bone(f"hand_{s}", (0.277 * x, -0.012, 0.69), (0.285 * x, -0.02, 0.55), parent=f"forearm_{s}")
        a.bone(f"thigh_{s}", (0.09 * x, 0, 0.64), (0.1 * x, 0, 0.36), parent="hips")
        a.bone(f"shin_{s}", (0.1 * x, 0, 0.36), (0.1 * x, 0, 0.1), parent=f"thigh_{s}")
        a.bone(f"foot_{s}", (0.1 * x, 0, 0.1), (0.1 * x, -0.15, 0.04), parent=f"shin_{s}")
        # palm socket; +Z of the socket = the way a held tool's handle points (forward)
        a.socket(f"hand_{s}", at=(0.28 * x, -0.015, 0.61), bone=f"hand_{s}", rot=(90, 0, 0))
    a.socket(S["hat_socket"], at=(0, 0.01, S["hat_socket_z"]), bone="head")
    a.equip("acc_hat_straw", S["hat_socket"])
    a.capsule_hint(radius=0.26, height=1.62)

    # ---- idle: breath on the spine, weight shift on the hips, head drifts
    # behind the body (phase lag), arms hang loose, one blink per loop
    def idle(t):
        breath = wave(t)
        blink = pulse(t, 0.62, 0.035)
        return {
            "hips": {"loc": (0.008 * wave(t, 1, 0.25), 0, 0.004 * cwave(t, 2))},
            "spine": {"rot": (1.5 * breath, 0, 1.0 * wave(t, 1, 0.25))},
            "head": {"rot": (-2.0 * wave(t, 1, -0.12), 0, 3.0 * wave(t, 1, 0.35))},
            "eyes": {"scale": (1, 1, 1 - 0.9 * blink)},
            "upper_arm_l": {"rot": (1.5 * wave(t, 1, -0.1), -2 - 1.0 * breath, 0)},
            "upper_arm_r": {"rot": (1.5 * wave(t, 1, -0.15), 2 + 1.0 * breath, 0)},
            "forearm_l": {"rot": (-8, 0, 0)},
            "forearm_r": {"rot": (-8, 0, 0)},
        }

    # ---- walk: legs counter-swing, knee bends in the swing phase, arms
    # oppose the legs, body bobs twice per loop (low at contact)
    def walk(t):
        sl, sr = wave(t), wave(t, 1, 0.5)
        return {
            "hips": {"loc": (0, 0, 0.025 * cwave(t, 2)), "rot": (0, 0, 5 * sl)},
            "spine": {"rot": (4, 0, -7 * sl)},
            "head": {"rot": (-4, 0, 2 * sl)},
            "thigh_l": {"rot": (-26 * sl, 0, 0)},
            "thigh_r": {"rot": (-26 * sr, 0, 0)},
            "shin_l": {"rot": (42 * max(0.0, cwave(t)), 0, 0)},
            "shin_r": {"rot": (42 * max(0.0, cwave(t, 1, 0.5)), 0, 0)},
            "foot_l": {"rot": (-12 * max(0.0, cwave(t, 1, -0.1)), 0, 0)},
            "foot_r": {"rot": (-12 * max(0.0, cwave(t, 1, 0.4)), 0, 0)},
            "upper_arm_l": {"rot": (20 * sl, -3, 0)},
            "upper_arm_r": {"rot": (20 * sr, 3, 0)},
            "forearm_l": {"rot": (-14 - 8 * max(0.0, -sl), 0, 0)},
            "forearm_r": {"rot": (-14 - 8 * max(0.0, -sr), 0, 0)},
        }

    a.cycle("idle_loop", frames=72, pose=idle, primary=True)
    a.cycle("walk_loop", frames=24, pose=walk, keys=12, ground="hips")   # planted foot stays on the floor


# the hat is built first so the villager can equip it
ASSETS = [(HAT, build_hat), (VILLAGER, build_villager)]
