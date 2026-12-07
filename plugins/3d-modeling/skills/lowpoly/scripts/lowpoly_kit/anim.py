"""Animation: loopable motion helpers and clip creation on pose bones.

All animation lives on pose bones, never on the asset's root object, so clips
are independent of where the asset sits in the scene and export cleanly.

Pose dicts use ARMATURE axes (X right, Y back, Z up; the asset faces -Y), not
bone-local axes, so "nod the head forward 10 degrees" is always
{"head": {"rot": (10, 0, 0)}} whatever the bone roll:

    {"bone_name": {"rot": (x, y, z) degrees, "loc": (x, y, z) meters,
                   "scale": s or (x, y, z)}}

Positive X rotation tips a bone's tail toward -Y (forward) for bones that
point up. Every clip keys every bone on every key, so switching clips in the
engine never leaves a bone stuck in another clip's pose.
"""

import math
import random

import bpy
from mathutils import Euler, Matrix, Quaternion, Vector

TAU = 2 * math.pi


# ----------------------------------------------------------- loopable motion
def wave(t, n=1, phase=0.0):
    """sin over the loop. n must be an integer for the clip to loop."""
    return math.sin(TAU * (n * t + phase))


def cwave(t, n=1, phase=0.0):
    return math.cos(TAU * (n * t + phase))


def pulse(t, center, width):
    """Smooth 0..1 bump around center (loop-aware). Blinks, twitches, hops."""
    d = abs((t - center + 0.5) % 1.0 - 0.5)
    if d >= width:
        return 0.0
    x = d / width
    return 0.5 * (1 + math.cos(math.pi * x))


def loop_noise(t, seed=0, octaves=3, amp=1.0):
    """Organic but seamless wobble: sum of integer-frequency sines."""
    rng = random.Random(seed)
    total, norm = 0.0, 0.0
    for k in range(1, octaves + 1):
        a = 1.0 / k
        total += a * math.sin(TAU * (k * t + rng.random()))
        norm += a
    return amp * total / norm


def ease(x):
    x = min(max(x, 0.0), 1.0)
    return x * x * (3 - 2 * x)


def lerp(a, b, t):
    return a + (b - a) * t


# ------------------------------------------------------------ pose -> bones
def _to_local(bone, spec):
    """Convert an armature-axes pose spec to bone-local (quat, loc, scale)."""
    m = bone.matrix_local.to_3x3()
    mi = m.inverted()
    q = Quaternion()
    loc = Vector()
    scl = Vector((1, 1, 1))
    if spec:
        if "rot" in spec:
            r = Euler([math.radians(a) for a in spec["rot"]], "XYZ").to_matrix()
            q = (mi @ r @ m).to_quaternion()
        if "loc" in spec:
            loc = mi @ Vector(spec["loc"])
        if "scale" in spec:
            s = spec["scale"]
            s = (s, s, s) if isinstance(s, (int, float)) else s
            sm = Matrix.Diagonal(Vector(s))
            scl = (mi @ sm @ m).to_scale()
    return q, loc, scl


def _fcurves(action):
    for layer in action.layers:
        for strip in layer.strips:
            for cb in strip.channelbags:
                yield from cb.fcurves


def make_clip(arm_obj, asset_name, clip, frames, keyed_poses, cyclic, interpolation="BEZIER"):
    """Create one action from {frame: pose_dict}. Returns the action."""
    ad = arm_obj.animation_data or arm_obj.animation_data_create()
    act_name = f"{asset_name}_{clip}"
    old = bpy.data.actions.get(act_name)
    if old is not None:
        bpy.data.actions.remove(old)
    act = bpy.data.actions.new(act_name)
    act.use_fake_user = True
    act["lowpoly_asset"] = asset_name
    act["lowpoly_clip"] = clip
    ad.action = act
    bones = [b for b in arm_obj.data.bones]
    prev_q = {}
    for frame in sorted(keyed_poses):
        pose = keyed_poses[frame] or {}
        unknown = set(pose) - {b.name for b in bones}
        if unknown:
            raise ValueError(f"clip '{clip}': unknown bones {sorted(unknown)}")
        for b in bones:
            pb = arm_obj.pose.bones[b.name]
            pb.rotation_mode = "QUATERNION"
            q, loc, scl = _to_local(b, pose.get(b.name))
            pq = prev_q.get(b.name)
            if pq is not None and pq.dot(q) < 0:
                q.negate()
            prev_q[b.name] = q.copy()
            pb.rotation_quaternion = q
            pb.location = loc
            pb.scale = scl
            pb.keyframe_insert("rotation_quaternion", frame=frame, group=b.name)
            pb.keyframe_insert("location", frame=frame, group=b.name)
            pb.keyframe_insert("scale", frame=frame, group=b.name)
    first, last = min(keyed_poses), max(keyed_poses)
    act.use_frame_range = True
    act.frame_start = first
    act.frame_end = last
    act.use_cyclic = bool(cyclic)
    for fc in _fcurves(act):
        for kp in fc.keyframe_points:
            kp.interpolation = interpolation
            if interpolation == "BEZIER":
                kp.handle_left_type = "AUTO_CLAMPED"
                kp.handle_right_type = "AUTO_CLAMPED"
        if cyclic and not any(m.type == "CYCLES" for m in fc.modifiers):
            fc.modifiers.new("CYCLES")
        fc.update()
    # reset the pose so the rest pose is shown when no action is active
    for pb in arm_obj.pose.bones:
        pb.rotation_quaternion = Quaternion()
        pb.location = Vector()
        pb.scale = Vector((1, 1, 1))
    ad.action = None
    return act


def sample_cycle(pose_fn, frames, keys=None, step=None):
    """Turn pose_fn(t in [0,1)) into {frame: pose} with a seamless end key."""
    if step:
        key_frames = list(range(0, frames, step))
    else:
        keys = keys or max(8, min(24, frames // 3))
        key_frames = sorted({round(i * frames / keys) for i in range(keys)})
    out = {f: pose_fn(f / frames) for f in key_frames}
    out[frames] = out[0]
    return out


def stash_clips(arm_obj, actions, primary=None):
    """Put every clip on its own muted NLA track named after the clip and make
    the primary clip the active action, so pressing play shows it and a glTF
    export (Animation mode: Actions or NLA Tracks) gets every clip once."""
    ad = arm_obj.animation_data or arm_obj.animation_data_create()
    ad.action = None
    for tr in list(ad.nla_tracks):
        ad.nla_tracks.remove(tr)
    for act in actions:
        tr = ad.nla_tracks.new()
        tr.name = act["lowpoly_clip"]
        tr.strips.new(act["lowpoly_clip"], int(act.frame_start), act)
        tr.mute = True
    if actions:
        prim = primary or actions[0]
        ad.action = prim
    return ad
