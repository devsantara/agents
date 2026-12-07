"""Preview sheets for self-review and for the user.

Renders happen in a temporary scene that links the asset collections, so the
user's scene, camera, lights and render settings are never touched. Every
temporary datablock is removed afterwards.

Per asset (lowpoly/assets/<asset>/previews/), each sheet has a title bar with
the asset's triangles and size, and a label on every panel:

  preview.png      beauty render: front, back, left, right, top, 3/4 game view
  wireframe.png    clay + wire, same six views: topology and density
  silhouette.png   black on white, same six views (sides straight on)
  game_camera.png  perspective game camera at game elevation and gameplay
                   framing from front, back, left, right, top-down and 3/4
  scale.png        front and side with a 1.75 m figure and meter lines, top
                   view on a 1 m / grid-cell overlay, 3/4 view with the figure
  palette.png      3/4 view in color and in grayscale (value check) and the
                   swatches used, with area share
  closeup.png      top / middle / bottom bands (tiles: along their length)
                   from the front-quarter and back-quarter: detail check;
                   last row: a low view from just above the floor (gaps
                   under legs and feet) and the underside with the floor
                   hidden (what holds what up)
  clip_<clip>.png  8 poses of each clip from the game camera
  clip_<clip>.mp4  the clip playing at real speed from the 3/4 game view,
                   looped twice (final passes)

View names follow Blender's: FRONT looks from -Y (assets face -Y), RIGHT from
+X, LEFT from -X, BACK from +Y.
"""

import math
import os
import tempfile
from collections import defaultdict

import bpy
import numpy as np
from mathutils import Matrix, Vector

from .font import draw_text, text_size

STAGE = "__lowpoly_preview__"
SHEETS = ("preview", "wireframe", "silhouette", "game_camera", "scale", "palette", "closeup")
QUICK_SHEETS = ("preview", "silhouette")


def _hex(h):
    h = h.lstrip("#")
    return [int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4)]


class Stage:
    def __init__(self, style, size, samples=24):
        self.style = style
        self.size = size
        self.temp_objects = []
        self.temp_data = []
        self.temp_images = []
        self.restore_hide = []
        self.wire_mods = []
        self._proj = None
        old = bpy.data.scenes.get(STAGE)
        if old:
            bpy.data.scenes.remove(old)
        sc = bpy.data.scenes.new(STAGE)
        self.scene = sc
        sc.render.engine = "BLENDER_EEVEE"
        sc.render.resolution_x = size
        sc.render.resolution_y = size
        sc.render.resolution_percentage = 100
        sc.render.film_transparent = True
        sc.render.image_settings.file_format = "PNG"
        sc.render.image_settings.color_mode = "RGBA"
        sc.render.fps = int(style.get("fps", 24))
        try:
            sc.eevee.taa_render_samples = samples
            sc.eevee.use_shadows = True
            sc.eevee.use_fast_gi = True
        except Exception:
            pass
        try:
            sc.view_settings.view_transform = "Standard"
            sc.view_settings.look = "None"
        except Exception:
            pass
        world = bpy.data.worlds.new(STAGE)
        self.temp_data.append(world)
        world.use_nodes = True
        bg = world.node_tree.nodes.get("Background")
        bg.inputs["Color"].default_value = (0.72, 0.78, 0.88, 1)
        bg.inputs["Strength"].default_value = 0.55
        sc.world = world
        # key: one large soft sun from upper left front (tabletop photo)
        sun_d = bpy.data.lights.new(STAGE + "_sun", "SUN")
        self.temp_data.append(sun_d)
        sun_d.energy = 3.2
        sun_d.angle = math.radians(12)
        sun_d.color = (1.0, 0.96, 0.9)
        sun = self._obj(STAGE + "_sun", sun_d)
        sun.rotation_euler = (math.radians(50), 0, math.radians(-35))
        cam_d = bpy.data.cameras.new(STAGE + "_cam")
        self.temp_data.append(cam_d)
        cam_d.type = "ORTHO"
        cam_d.clip_start = 0.01
        cam_d.clip_end = 2000
        self.cam = self._obj(STAGE + "_cam", cam_d)
        sc.camera = self.cam
        self.ground = None
        self.human = None

    def _obj(self, name, data):
        ob = bpy.data.objects.new(name, data)
        self.scene.collection.objects.link(ob)
        self.temp_objects.append(ob)
        return ob

    def _mat(self, name, rgb):
        m = bpy.data.materials.new(name)
        self.temp_data.append(m)
        m.use_nodes = True
        b = m.node_tree.nodes.get("Principled BSDF")
        b.inputs["Base Color"].default_value = (*rgb, 1)
        b.inputs["Roughness"].default_value = 1.0
        m.diffuse_color = (*rgb, 1)
        return m

    def link(self, collections):
        for c in collections:
            if c.name not in self.scene.collection.children:
                self.scene.collection.children.link(c)
        # never render collision, sockets or rigs
        for c in collections:
            for ob in c.all_objects:
                if ob.get("lowpoly_collision") and not ob.hide_render:
                    self.hide(ob)

    def hide(self, ob):
        self.restore_hide.append((ob, ob.hide_render))
        ob.hide_render = True

    def add_ground(self, z, center, radius):
        me = bpy.data.meshes.new(STAGE + "_ground")
        self.temp_data.append(me)
        r = radius
        me.from_pydata([(-r, -r, 0), (r, -r, 0), (r, r, 0), (-r, r, 0)], [], [(0, 1, 2, 3)])
        me.materials.append(self._mat(STAGE + "_groundmat", [c ** 2.2 for c in _hex(self.style["preview"]["background"])]))
        g = self._obj(STAGE + "_ground", me)
        g.location = (center.x, center.y, z - 0.002)
        self.ground = g
        return g

    def add_human(self, at, height):
        """Grey 1.75 m figure for scale (capsule body + head)."""
        import bmesh
        bm = bmesh.new()
        body_h = height * 0.82
        bmesh.ops.create_cone(bm, cap_ends=True, segments=8, radius1=0.18, radius2=0.2, depth=body_h)
        bmesh.ops.translate(bm, vec=(0, 0, body_h / 2), verts=bm.verts)
        head = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=height * 0.09)
        bmesh.ops.translate(bm, vec=(0, 0, body_h + height * 0.09), verts=head["verts"])
        me = bpy.data.meshes.new(STAGE + "_human")
        self.temp_data.append(me)
        bm.to_mesh(me)
        bm.free()
        me.materials.append(self._mat(STAGE + "_humanmat", (0.35, 0.35, 0.37)))
        h = self._obj(STAGE + "_human", me)
        h.location = at
        self.human = h
        return h

    def add_wire(self, collections, clay=(0.62, 0.6, 0.56), wire=(0.015, 0.016, 0.02)):
        """Clay copies with a dark wireframe on top; the originals are hidden
        for the stage's lifetime. Copies share the mesh (and the rig), so a
        posed asset shows posed topology. Set the line width per view with
        set_wire_width()."""
        clay_m = self._mat(STAGE + "_clay", clay)
        wire_m = self._mat(STAGE + "_wire", wire)
        for c in collections:
            for ob in list(c.all_objects):
                if ob.type != "MESH" or ob.get("lowpoly_collision") or ob.hide_render:
                    continue
                for kind, mat in (("clay", clay_m), ("wire", wire_m)):
                    cp = ob.copy()
                    self.scene.collection.objects.link(cp)
                    self.temp_objects.append(cp)
                    for s in cp.material_slots:
                        s.link = "OBJECT"
                        s.material = mat
                    if kind == "wire":
                        m = cp.modifiers.new("lp_wire", "WIREFRAME")
                        m.use_replace = True
                        m.use_even_offset = True
                        m.use_relative_offset = False
                        m.use_boundary = True
                        m.offset = 0.0
                        self.wire_mods.append(m)
                self.hide(ob)

    def set_wire_width(self, px=1.4):
        if self.cam.data.type == "ORTHO":
            t = self.cam.data.ortho_scale / self.size * px
        else:
            t = 0.01
        for m in self.wire_mods:
            m.thickness = t

    def frame(self, lo, hi, az_deg, el_deg, margin=1.12, min_scale=0.05):
        """Orthographic camera looking at the box lo..hi from azimuth/elevation
        (az 0 = from the front, -Y; 90 = from +X; el 90 = straight down)."""
        self.cam.data.type = "ORTHO"
        center = (lo + hi) / 2
        az, el = math.radians(az_deg), math.radians(min(el_deg, 89.9))  # 90 exactly has no defined roll
        d = Vector((math.cos(el) * math.sin(az), -math.cos(el) * math.cos(az), math.sin(el)))
        dist = (hi - lo).length * 2 + 2
        loc = center + d * dist
        quat = (-d).to_track_quat("-Z", "Y")
        self.cam.location = loc
        self.cam.rotation_euler = quat.to_euler()
        # the camera lives only in the stage scene, so matrix_world is not
        # refreshed by the context view layer: build the matrix ourselves
        inv = (Matrix.Translation(loc) @ quat.to_matrix().to_4x4()).inverted()
        corners = [Vector((x, y, z)) for x in (lo.x, hi.x) for y in (lo.y, hi.y) for z in (lo.z, hi.z)]
        pts = [inv @ c for c in corners]
        w = max(p.x for p in pts) - min(p.x for p in pts)
        h = max(p.y for p in pts) - min(p.y for p in pts)
        cx = (max(p.x for p in pts) + min(p.x for p in pts)) / 2
        cy = (max(p.y for p in pts) + min(p.y for p in pts)) / 2
        scale = max(w * margin, h * margin, min_scale)
        self.cam.data.ortho_scale = scale
        self.cam.data.shift_x = cx / scale
        self.cam.data.shift_y = cy / scale
        self._proj = (inv, cx, cy, scale)

    def frame_game(self, lo, hi, az_deg, el_deg, fov_deg, screen_width_m, screen_px, margin=1.25):
        """Perspective game camera at the real gameplay distance (the full
        screen shows `screen_width_m` meters at the asset), cropped around the
        asset at the screen's pixel density: the panel shows the asset as
        many pixels big as it is in the game. Assets bigger than the crop are
        shown whole (scaled down). Returns True when the panel is 1:1."""
        cd = self.cam.data
        cd.type = "PERSP"
        cd.sensor_fit = "AUTO"
        cd.shift_x = cd.shift_y = 0.0
        center = (lo + hi) / 2
        dist = screen_width_m / (2 * math.tan(math.radians(fov_deg) / 2))
        crop = self.size * screen_width_m / screen_px
        need = (hi - lo).length * margin
        width = max(crop, need)
        cd.angle = 2 * math.atan(width / 2 / dist)
        az, el = math.radians(az_deg), math.radians(min(el_deg, 89.9))
        d = Vector((math.cos(el) * math.sin(az), -math.cos(el) * math.cos(az), math.sin(el)))
        self.cam.location = center + d * dist
        self.cam.rotation_euler = (-d).to_track_quat("-Z", "Y").to_euler()
        self._proj = None
        return need <= crop

    def project(self, pt):
        """World point -> (x, y) pixel, y down, for the last ortho frame()."""
        inv, cx, cy, scale = self._proj
        p = inv @ Vector(pt)
        u = (p.x - cx) / scale + 0.5
        v = (p.y - cy) / scale + 0.5
        return u * self.size, (1 - v) * self.size

    def render(self, engine="BLENDER_EEVEE"):
        """Render to an RGBA float array, row 0 at the top."""
        self.scene.render.engine = engine
        fd, path = tempfile.mkstemp(suffix=".png")
        os.close(fd)
        self.scene.render.filepath = path
        bpy.ops.render.render(write_still=True, scene=self.scene.name)
        img = bpy.data.images.load(path)
        self.temp_images.append(img)
        w, h = img.size
        arr = np.empty(w * h * 4, dtype=np.float32)
        img.pixels.foreach_get(arr)
        os.remove(path)
        return arr.reshape(h, w, 4)[::-1].copy()

    def silhouette(self):
        sh = self.scene.display.shading
        sh.light = "FLAT"
        sh.color_type = "SINGLE"
        sh.single_color = (0, 0, 0)
        hidden = [o for o in (self.ground, self.human) if o and not o.hide_render]
        for o in hidden:
            o.hide_render = True
        img = self.render("BLENDER_WORKBENCH")
        for o in hidden:
            o.hide_render = False
        return img

    def close(self):
        for ob, was in reversed(self.restore_hide):
            try:
                ob.hide_render = was
            except ReferenceError:
                pass
        for ob in self.temp_objects:
            try:
                bpy.data.objects.remove(ob, do_unlink=True)
            except ReferenceError:
                pass
        for d in self.temp_data:
            try:
                if isinstance(d, bpy.types.Mesh):
                    bpy.data.meshes.remove(d)
                elif isinstance(d, bpy.types.Material):
                    bpy.data.materials.remove(d)
                elif isinstance(d, bpy.types.Light):
                    bpy.data.lights.remove(d)
                elif isinstance(d, bpy.types.Camera):
                    bpy.data.cameras.remove(d)
                elif isinstance(d, bpy.types.World):
                    bpy.data.worlds.remove(d)
            except ReferenceError:
                pass
        for img in self.temp_images:
            try:
                bpy.data.images.remove(img)
            except ReferenceError:
                pass
        bpy.data.scenes.remove(self.scene)


# ------------------------------------------------------------------ compose
DARK = (0.13, 0.13, 0.14)
INK = (0.12, 0.12, 0.13)
PAPER = (0.97, 0.97, 0.96)


def _over(arr, bg):
    rgb, a = arr[..., :3], arr[..., 3:4]
    return rgb * a + np.array(bg, dtype=np.float32) * (1 - a)


def _gray(rgb):
    y = rgb[..., 0] * 0.2126 + rgb[..., 1] * 0.7152 + rgb[..., 2] * 0.0722
    return np.repeat(y[..., None], 3, axis=2)


def _compose(panels, cols, labels=None, title=None, pad=4):
    """Panels (top-down RGB arrays of one size) into a grid with labels and a
    title bar. Returns a top-down RGB array."""
    h, w = panels[0].shape[:2]
    rows = math.ceil(len(panels) / cols)
    top = 34 if title else 0
    W, H = cols * w + (cols + 1) * pad, rows * h + (rows + 1) * pad + top
    sheet = np.ones((H, W, 3), dtype=np.float32) * 0.15
    if title:
        sheet[:top] = DARK
        parts = title.split("  |  ")
        while len(parts) > 1 and text_size("  |  ".join(parts))[0] > W - 20:
            parts.pop()
        draw_text(sheet, 10, 10, "  |  ".join(parts), (0.96, 0.96, 0.94), scale=2)
    for i, p in enumerate(panels):
        r, c = i // cols, i % cols
        y0 = top + pad + r * (h + pad)
        x0 = pad + c * (w + pad)
        sheet[y0:y0 + h, x0:x0 + w] = p[..., :3]
        if labels and i < len(labels) and labels[i]:
            draw_text(sheet, x0 + 8, y0 + 8, labels[i], INK, scale=2, bg=PAPER, bg_alpha=0.8)
    return sheet


def _write_png(sheet, path):
    H, W = sheet.shape[:2]
    rgba = np.concatenate([sheet[::-1], np.ones((H, W, 1), dtype=np.float32)], axis=2)
    img = bpy.data.images.new("__lowpoly_sheet__", W, H, alpha=False)
    try:
        img.pixels.foreach_set(np.ascontiguousarray(rgba, dtype=np.float32).ravel())
        os.makedirs(os.path.dirname(path), exist_ok=True)
        img.filepath_raw = path
        img.file_format = "PNG"
        img.save()
    finally:
        bpy.data.images.remove(img)
    return path


def _save(panels, cols, path, labels=None, title=None):
    return _write_png(_compose(panels, cols, labels, title), path)


def _line(img, mask, p0, p1, color, width=1, alpha=1.0):
    """Draw a straight line into img (top-down) where mask is True."""
    H, W = img.shape[:2]
    n = int(max(abs(p1[0] - p0[0]), abs(p1[1] - p0[1]))) + 2
    xs = np.linspace(p0[0], p1[0], n)
    ys = np.linspace(p0[1], p1[1], n)
    col = np.array(color, dtype=np.float32)
    for o in range(width):
        off = o - width // 2
        for dx, dy in ((off, 0), (0, off)):
            xi = np.round(xs + dx).astype(int)
            yi = np.round(ys + dy).astype(int)
            ok = (xi >= 0) & (xi < W) & (yi >= 0) & (yi < H)
            xi, yi = xi[ok], yi[ok]
            m = mask[yi, xi]
            xi, yi = xi[m], yi[m]
            img[yi, xi] = img[yi, xi] * (1 - alpha) + col * alpha


# ---------------------------------------------------------------- helpers
def _render_objects(coll):
    return [ob for ob in coll.all_objects if ob.type == "MESH" and not ob.get("lowpoly_collision") and not ob.hide_render]


def _asset_bounds(coll):
    pts = []
    for ob in coll.all_objects:
        if ob.type == "MESH" and not ob.get("lowpoly_collision"):
            pts += [ob.matrix_world @ Vector(c) for c in ob.bound_box]
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return lo, hi


def _ground_z(coll, lo, hi):
    """Walking height: the pivot for base and tile pivots (roots and tile
    skirts reach below it), else the lowest point (tools, pickups, hats)."""
    name = coll.get("lowpoly_asset", coll.name)
    root = bpy.data.objects.get(f"{name}_rig") or bpy.data.objects.get(name)
    pivot = root.get("lowpoly_pivot") if root else None
    z = coll.instance_offset.z
    if pivot in ("base", "tile", "cell") and lo.z - 1e-4 <= z <= hi.z + 1e-4:
        return z
    return lo.z


def _floor_z(coll, lo, hi):
    """Where to put a rendered floor. Tiles are their own ground (their
    hollows dip below the walking height), so the floor goes under the slab;
    everything else stands on the walking height, so roots sink into it."""
    name = coll.get("lowpoly_asset", coll.name)
    root = bpy.data.objects.get(f"{name}_rig") or bpy.data.objects.get(name)
    if root and root.get("lowpoly_pivot") == "tile":
        return lo.z
    return _ground_z(coll, lo, hi)


def _title(coll, sheet):
    lo, hi = _asset_bounds(coll)
    tris = sum(len(p.vertices) - 2 for ob in _render_objects(coll) for p in ob.data.polygons)
    d = hi - lo
    return f"{coll.name}  |  {sheet}  |  {tris} TRIS  |  W {d.x:.2f} X D {d.y:.2f} X H {d.z:.2f} M"


def _six_views(gc, side_el):
    return [("FRONT -Y", 0, side_el), ("BACK +Y", 180, side_el), ("LEFT -X", -90, side_el),
            ("RIGHT +X", 90, side_el), ("TOP", 0, 90), ("3/4 GAME", gc["azimuth_deg"], gc["elevation_deg"])]


def _color_shares(coll, style):
    area = defaultdict(float)
    g = 8
    for ob in _render_objects(coll):
        me = ob.data
        uv = me.uv_layers.active
        if not uv:
            continue
        sx, sy, sz = ob.matrix_world.to_scale()
        k = abs(sx * sy * sz) ** (2 / 3)
        for p in me.polygons:
            u, v = uv.data[p.loop_start].uv
            idx = int((1 - v) * g) * g + int(u * g)
            if 0 <= idx < len(style.names):
                area[style.names[idx]] += p.area * k
    total = sum(area.values()) or 1.0
    return sorted(((n, a / total) for n, a in area.items()), key=lambda t: -t[1])


# ------------------------------------------------------------------ sheets
def preview_grid(coll, style, path):
    size = int(style["preview"]["size"])
    bg = _hex(style["preview"]["background"])
    st = Stage(style, size)
    try:
        st.link([coll])
        lo, hi = _asset_bounds(coll)
        st.add_ground(_floor_z(coll, lo, hi), (lo + hi) / 2, max((hi - lo).length, 1.0) * 4)
        panels, labels = [], []
        for label, az, el in _six_views(style["preview"]["game_camera"], 10):
            st.frame(lo, hi, az, el)
            panels.append(_over(st.render(), bg))
            labels.append(label)
    finally:
        st.close()
    return _save(panels, 3, path, labels, _title(coll, "PREVIEW"))


def wireframe_grid(coll, style, path):
    size = int(style["preview"]["size"])
    bg = [0.93, 0.93, 0.92]
    st = Stage(style, size, samples=12)
    try:
        st.link([coll])
        lo, hi = _asset_bounds(coll)
        verts = sum(len(ob.data.vertices) for ob in _render_objects(coll))
        st.add_wire([coll])
        panels, labels = [], []
        for label, az, el in _six_views(style["preview"]["game_camera"], 10):
            st.frame(lo, hi, az, el)
            st.set_wire_width(1.3)
            panels.append(_over(st.render(), bg))
            labels.append(label)
    finally:
        st.close()
    return _save(panels, 3, path, labels, _title(coll, "WIREFRAME") + f"  |  {verts} VERTS")


def silhouette_grid(coll, style, path):
    size = int(style["preview"]["size"])
    st = Stage(style, size)
    try:
        st.link([coll])
        lo, hi = _asset_bounds(coll)
        panels, labels = [], []
        for label, az, el in _six_views(style["preview"]["game_camera"], 0):
            st.frame(lo, hi, az, el)
            panels.append(_over(st.silhouette(), [1, 1, 1]))
            labels.append(label)
    finally:
        st.close()
    return _save(panels, 3, path, labels, _title(coll, "SILHOUETTE"))


def game_camera_grid(coll, style, path):
    size = int(style["preview"]["size"])
    bg = _hex(style["preview"]["background"])
    gc = style["preview"]["game_camera"]
    fov = float(gc.get("fov_deg", 40))
    screen_m = float(gc.get("screen_width_m", 16))
    screen_px = int(gc.get("screen_px", 1920))
    el = gc["elevation_deg"]
    st = Stage(style, size, samples=16)
    try:
        st.link([coll])
        lo, hi = _asset_bounds(coll)
        st.add_ground(_floor_z(coll, lo, hi), (lo + hi) / 2, max((hi - lo).length, screen_m) * 6)
        views = [("GAME FRONT", 0, el), ("GAME BACK", 180, el), ("GAME LEFT", -90, el),
                 ("GAME RIGHT", 90, el), ("GAME TOP-DOWN", 0, 90), ("GAME 3/4", gc["azimuth_deg"], el)]
        panels, labels = [], []
        one_to_one = True
        for label, az, e in views:
            one_to_one = st.frame_game(lo, hi, az, e, fov, screen_m, screen_px) and one_to_one
            panels.append(_over(st.render(), bg))
            labels.append(label)
    finally:
        st.close()
    px = "TRUE PIXEL SIZE" if one_to_one else "SCALED DOWN TO FIT"
    title = f"{coll.name}  |  GAME CAMERA  |  {el:.0f}' UP, FOV {fov:.0f}'  |  {screen_m:g} M ACROSS {screen_px} PX  |  {px}"
    return _save(panels, 3, path, labels, title)


def scale_grid(coll, style, path):
    """Front and side beside the human figure with meter lines, top view on
    the 1 m grid with the style grid cells (centered on the pivot), and the
    3/4 view with the figure on a 1 m floor grid."""
    size = int(style["preview"]["size"]) * 4 // 3
    bg = _hex(style["preview"]["background"])
    gc = style["preview"]["game_camera"]
    hh = float(style["preview"]["human_scale_height"])
    cell = float(style.get("grid", 2.0))
    line_c, cell_c = (0.55, 0.58, 0.62), (0.25, 0.42, 0.75)
    st = Stage(style, size)
    try:
        st.link([coll])
        lo, hi = _asset_bounds(coll)
        z0 = _ground_z(coll, lo, hi)
        piv = Vector(coll.instance_offset)
        st.add_human((0, 0, z0), hh)
        span = max(hi.z - z0, hh)
        step = 1 if span <= 12 else (2 if span <= 25 else 5)
        panels, labels = [], []

        def union(hx, hy):
            l2 = Vector((min(lo.x, hx - 0.25), min(lo.y, hy - 0.25), min(lo.z, z0)))
            h2 = Vector((max(hi.x, hx + 0.25), max(hi.y, hy + 0.25), max(hi.z, z0 + hh)))
            return l2, h2

        def elevation_panel(label, az, hx, hy):
            st.human.location = (hx, hy, z0)
            l2, h2 = union(hx, hy)
            st.frame(l2, h2, az, 0, margin=1.25)
            img = st.render()
            rgb = _over(img, bg)
            mask = img[..., 3] < 0.5
            k = 0
            while z0 + k * step <= h2.z + 0.01:
                z = z0 + k * step
                _, y = st.project((piv.x, piv.y, z))
                _line(rgb, mask, (0, y), (size, y), line_c if k else (0.3, 0.3, 0.32), 2 if k == 0 else 1)
                if k:
                    draw_text(rgb, 6, int(y) - 18, f"{k * step} M", (0.3, 0.32, 0.36), scale=2)
                k += 1
            panels.append(rgb)
            labels.append(f"{label} | {hi.z - z0:.2f} M ABOVE GROUND")

        cy = (lo.y + hi.y) / 2
        cx = (lo.x + hi.x) / 2
        elevation_panel("FRONT", 0, hi.x + 0.55, cy)
        elevation_panel("RIGHT", 90, cx, hi.y + 0.55)

        # top: 1 m lines and grid cells (cells centered on the pivot, the
        # tile convention); lines only on the background
        st.human.location = (hi.x + 0.55, cy, z0)
        l2, h2 = union(hi.x + 0.55, cy)
        st.frame(l2, h2, 0, 90, margin=1.3)
        img = st.render()
        rgb = _over(img, bg)
        mask = img[..., 3] < 0.5
        ext = int(max(h2.x - l2.x, h2.y - l2.y) * 1.5) + 2
        for k in range(-ext, ext + 1):
            for p0, p1 in (((piv.x + k, piv.y - ext, z0), (piv.x + k, piv.y + ext, z0)),
                           ((piv.x - ext, piv.y + k, z0), (piv.x + ext, piv.y + k, z0))):
                _line(rgb, mask, st.project(p0), st.project(p1), line_c, 1)
        n_cells = int(ext / cell) + 2
        for k in range(-n_cells, n_cells + 1):
            off = (k + 0.5) * cell
            for p0, p1 in (((piv.x + off, piv.y - ext, z0), (piv.x + off, piv.y + ext, z0)),
                           ((piv.x - ext, piv.y + off, z0), (piv.x + ext, piv.y + off, z0))):
                _line(rgb, mask, st.project(p0), st.project(p1), cell_c, 2)
        panels.append(rgb)
        labels.append(f"TOP | {hi.x - lo.x:.2f} X {hi.y - lo.y:.2f} M | GRID 1 M, CELL {cell:g} M")

        # 3/4 with the figure, floor grid drawn around the feet
        st.human.location = (hi.x + 0.55, cy, z0)
        st.frame(l2, h2, gc["azimuth_deg"], gc["elevation_deg"], margin=1.2)
        img = st.render()
        rgb = _over(img, bg)
        mask = img[..., 3] < 0.5
        for k in range(-ext, ext + 1):
            for p0, p1 in (((piv.x + k, piv.y - ext, z0), (piv.x + k, piv.y + ext, z0)),
                           ((piv.x - ext, piv.y + k, z0), (piv.x + ext, piv.y + k, z0))):
                _line(rgb, mask, st.project(p0), st.project(p1), line_c, 1, alpha=0.7)
        panels.append(rgb)
        labels.append(f"3/4 | FIGURE {hh:.2f} M")
    finally:
        st.close()
    return _save(panels, 2, path, labels, _title(coll, "SCALE"))


def palette_sheet(coll, style, path):
    size = int(style["preview"]["size"])
    bg = _hex(style["preview"]["background"])
    gc = style["preview"]["game_camera"]
    st = Stage(style, size)
    try:
        st.link([coll])
        lo, hi = _asset_bounds(coll)
        st.add_ground(_floor_z(coll, lo, hi), (lo + hi) / 2, max((hi - lo).length, 1.0) * 4)
        st.frame(lo, hi, gc["azimuth_deg"], gc["elevation_deg"])
        color = _over(st.render(), bg)
    finally:
        st.close()
    gray = _gray(color)
    shares = _color_shares(coll, style)
    hexes = {n: h for n, h in style.colors}
    table = np.ones((size, size, 3), dtype=np.float32) * np.array(PAPER, dtype=np.float32)
    draw_text(table, 12, 12, f"{len(shares)} COLORS, BY AREA", INK, scale=2)
    n = max(len(shares), 1)
    row = max(min(44, (size - 44) // n), 14)
    sc = 2 if row >= 24 else 1
    for i, (name, share) in enumerate(shares):
        y = 40 + i * row
        sw = row - 6
        table[y:y + sw, 12:12 + sw] = np.array(_hex(hexes[name]), dtype=np.float32)
        table[y:y + sw, 12:13] = table[y:y + sw, 11 + sw:12 + sw] = 0.3
        table[y:y + 1, 12:12 + sw] = table[y + sw - 1:y + sw, 12:12 + sw] = 0.3
        tag = "  GLOW" if name in style.emissive else ""
        draw_text(table, 20 + sw, y + max((sw - 7 * sc) // 2 - 3, 0), f"{name} {hexes[name]}{tag}", INK, scale=sc)
        # share bar under the name, light so it does not read as text
        bar_w = int((size - 40 - sw) * share)
        by = y + sw - 3
        table[by:by + 3, 20 + sw:20 + sw + max(bar_w, 2)] = (0.72, 0.74, 0.78)
        pct = f"{share * 100:.0f}%" if share >= 0.005 else "<1%"
        tw = text_size(pct, sc)[0]
        draw_text(table, size - 12 - tw, y + max((sw - 7 * sc) // 2 - 3, 0), pct, INK, scale=sc)
    panels = [color, gray, table]
    labels = ["3/4 GAME COLOR", "VALUE (GRAYSCALE)", ""]
    return _save(panels, 3, path, labels, _title(coll, "PALETTE"))


def closeup_grid(coll, style, path, zoom=2.0):
    """Close-ups at `zoom` x: the 3/4 view from the front-quarter and the
    back-quarter, each cut into three crops along the asset's taller screen
    axis (top, middle, bottom of a character or tree; one end, middle, other
    end of a tile), centered on the asset. Detail problems hide at
    full-asset framing: trims that do not follow a curve, dark marks that
    read as holes, seams at roots, floating or buried pieces."""
    size = int(style["preview"]["size"])
    bg = _hex(style["preview"]["background"])
    st = Stage(style, size)
    try:
        st.link([coll])
        lo, hi = _asset_bounds(coll)
        st.add_ground(_floor_z(coll, lo, hi), (lo + hi) / 2, max((hi - lo).length, 1.0) * 4)
        flat = (hi - lo).z < 0.35 * max((hi - lo).x, (hi - lo).y)
        el = 40 if flat else 22
        corners = [Vector((x, y, z)) for x in (lo.x, hi.x) for y in (lo.y, hi.y) for z in (lo.z, hi.z)]
        cam = st.cam.data
        panels, labels = [], []
        for side, az in (("FRONT 3/4", 30), ("BACK 3/4", 210)):
            st.frame(lo, hi, az, el, margin=1.02)
            inv, cx, cy, scale = st._proj
            pts = [inv @ c for c in corners]
            w = max(p.x for p in pts) - min(p.x for p in pts)
            h = max(p.y for p in pts) - min(p.y for p in pts)
            win = max(w, h) / zoom
            if not flat:   # characters, trees, props: top to bottom (head, body, feet / crown, trunk, roots)
                names = ("TOP", "MIDDLE", "BOTTOM")
                centers = [(cx, cy + (h - win) / 2), (cx, cy), (cx, cy - (h - win) / 2)]
            else:
                names = ("END A", "MIDDLE", "END B")
                centers = [(cx - (w - win) / 2, cy), (cx, cy), (cx + (w - win) / 2, cy)]
            for name, (wx, wy) in zip(names, centers):
                cam.ortho_scale = win * 1.04
                cam.shift_x = wx / cam.ortho_scale
                cam.shift_y = wy / cam.ortho_scale
                panels.append(_over(st.render(), bg))
                labels.append(f"{name}  {side}")
        # LOW row: from just above the floor (legs, wheels and posts that
        # miss it, things that hover) and from below with the floor hidden
        # (what holds what up: stringers, joists, bearings, the underside)
        st.frame(lo, hi, 30, 12 if flat else 5, margin=1.05)
        panels.append(_over(st.render(), bg))
        labels.append("LOW  FRONT 3/4")
        if st.ground is not None:
            st.ground.hide_render = True
        try:
            st.frame(lo, hi, 210, -35, margin=1.05)
            panels.append(_over(st.render(), bg))
            labels.append("UNDERSIDE  FLOOR HIDDEN")
        finally:
            if st.ground is not None:
                st.ground.hide_render = False
    finally:
        st.close()
    # columns: front-quarter, back-quarter; rows: the three crops, then low and under
    order = [0, 3, 1, 4, 2, 5, 6, 7]
    return _save([panels[k] for k in order], 2, path, [labels[k] for k in order],
                 _title(coll, f"CLOSE-UP {zoom:g}X"))


SHEET_FUNCS = {"preview": preview_grid, "wireframe": wireframe_grid, "silhouette": silhouette_grid,
               "game_camera": game_camera_grid, "scale": scale_grid, "palette": palette_sheet,
               "closeup": closeup_grid}


def render_sheets(asset_name, style, out_dir, sheets=SHEETS):
    """Render the named sheets into out_dir. Returns {sheet: path or error}."""
    coll = bpy.data.collections[asset_name]
    out = {}
    for s in sheets:
        try:
            out[s] = SHEET_FUNCS[s](coll, style, os.path.join(out_dir, f"{s}.png"))
        except Exception as e:  # one failing sheet must not hide the others
            out[s] = f"ERROR {type(e).__name__}: {e}"
    return out


# --------------------------------------------------------------- animation
def filmstrip(asset_name, clip, style, out_path, frames=8, size=256):
    """Render `frames` evenly spaced poses of one clip from the game camera."""
    coll = bpy.data.collections[asset_name]
    rig = bpy.data.objects.get(f"{asset_name}_rig")
    act = next((a for a in bpy.data.actions
                if a.get("lowpoly_asset") == asset_name and a.get("lowpoly_clip") == clip), None)
    if rig is None or act is None:
        raise KeyError(f"No clip '{clip}' on '{asset_name}'")
    bg = _hex(style["preview"]["background"])
    gc = style["preview"]["game_camera"]
    st = Stage(style, size, samples=8)
    ad = rig.animation_data
    keep = ad.action
    home = bpy.context.scene
    keep_frame = home.frame_current

    def goto(fr):
        # the render takes the rig's pose from the active scene's evaluation,
        # so step both scenes (the user's frame is restored afterwards)
        fr = int(round(fr))
        home.frame_set(fr)
        st.scene.frame_set(fr)

    try:
        st.link([coll])
        ad.action = act
        f0, f1 = int(act.frame_start), int(act.frame_end)
        # bounds over the whole clip so the camera does not swim
        los, his = [], []
        sample = [f0 + (f1 - f0) * i / frames for i in range(frames)]
        if not act.use_cyclic:
            sample = [f0 + (f1 - f0) * i / (frames - 1) for i in range(frames)]  # one-shots: show the end pose
        for fr in sample:
            goto(fr)
            lo, hi = _asset_bounds_evaluated(coll, home)
            los.append(lo)
            his.append(hi)
        lo = Vector((min(v.x for v in los), min(v.y for v in los), min(v.z for v in los)))
        hi = Vector((max(v.x for v in his), max(v.y for v in his), max(v.z for v in his)))
        st.add_ground(_floor_z(coll, lo, hi), (lo + hi) / 2, max((hi - lo).length, 1) * 4)
        panels, labels = [], []
        for fr in sample:
            goto(fr)
            st.frame(lo, hi, gc["azimuth_deg"], 12)
            panels.append(_over(st.render(), bg))
            labels.append(f"F {int(round(fr))}")
    finally:
        ad.action = keep
        home.frame_set(keep_frame)
        st.close()
    fps = int(style.get("fps", 24))
    title = f"{asset_name}  |  {clip}  |  {f1 - f0} FRAMES = {(f1 - f0) / fps:.2f} S AT {fps} FPS" + \
            ("  |  LOOP" if act.use_cyclic else "  |  ONE-SHOT")
    return _save(panels, min(frames, 8), out_path, labels, title)


def clip_video(asset_name, clip, style, out_path, size=540, loops=2, max_frames=144):
    """MP4 of one clip from the 3/4 game view, looped `loops` times, at the
    clip's real speed (fps from the style). Frames are rendered one by one
    in the stage (the rig's pose is stepped in both scenes, as for the
    filmstrip), then encoded by Blender's own sequencer: no ffmpeg needed."""
    import shutil
    coll = bpy.data.collections[asset_name]
    rig = bpy.data.objects.get(f"{asset_name}_rig")
    act = next((a for a in bpy.data.actions
                if a.get("lowpoly_asset") == asset_name and a.get("lowpoly_clip") == clip), None)
    if rig is None or act is None:
        raise KeyError(f"No clip '{clip}' on '{asset_name}'")
    bg = _hex(style["preview"]["background"])
    gc = style["preview"]["game_camera"]
    fps = int(style.get("fps", 24))
    st = Stage(style, size, samples=8)
    ad = rig.animation_data
    keep = ad.action
    home = bpy.context.scene
    keep_frame = home.frame_current
    tmp = tempfile.mkdtemp(prefix="lp_clip_")
    vid = None

    def goto(fr):
        home.frame_set(fr)
        st.scene.frame_set(fr)

    try:
        st.link([coll])
        ad.action = act
        f0, f1 = int(act.frame_start), int(act.frame_end)
        frames = list(range(f0, f1 if act.use_cyclic else f1 + 1))
        step = max(1, math.ceil(len(frames) / max_frames))   # long clips: every 2nd frame, same speed
        frames = frames[::step]
        los, his = [], []
        for fr in frames[::max(1, len(frames) // 8)]:
            goto(fr)
            lo, hi = _asset_bounds_evaluated(coll, home)
            los.append(lo)
            his.append(hi)
        lo = Vector((min(v.x for v in los), min(v.y for v in los), min(v.z for v in los)))
        hi = Vector((max(v.x for v in his), max(v.y for v in his), max(v.z for v in his)))
        st.add_ground(_floor_z(coll, lo, hi), (lo + hi) / 2, max((hi - lo).length, 1) * 4)
        st.frame(lo, hi, gc["azimuth_deg"], gc["elevation_deg"])
        names = []
        for i, fr in enumerate(frames):
            goto(fr)
            img = _over(st.render(), bg)
            sheet = np.concatenate([img, np.ones(img.shape[:2] + (1,), np.float32)], axis=2)
            path = os.path.join(tmp, f"f_{i:04d}.png")
            _write_rgba(sheet, path)
            names.append(os.path.basename(path))
        names = names * max(1, int(loops))
        # encode: an image strip in a throwaway scene, rendered as H.264
        vid = bpy.data.scenes.new(STAGE + "_video")
        se = vid.sequence_editor_create()
        strips = se.strips if hasattr(se, "strips") else se.sequences
        strip = strips.new_image("frames", os.path.join(tmp, names[0]), 1, 1)
        for n in names[1:]:
            strip.elements.append(n)
        vid.frame_start, vid.frame_end = 1, len(names)
        vid.render.fps = max(1, round(fps / step))
        vid.render.resolution_x = vid.render.resolution_y = size
        vid.render.resolution_percentage = 100
        ims = vid.render.image_settings
        try:
            ims.media_type = "VIDEO"
        except Exception:
            pass
        ims.file_format = "FFMPEG"
        vid.render.ffmpeg.format = "MPEG4"
        vid.render.ffmpeg.codec = "H264"
        vid.render.ffmpeg.constant_rate_factor = "HIGH"
        vid.render.use_sequencer = True
        vid.render.filepath = out_path
        os.makedirs(os.path.dirname(out_path), exist_ok=True)
        bpy.ops.render.render(animation=True, scene=vid.name)
    finally:
        ad.action = keep
        home.frame_set(keep_frame)
        st.close()
        if vid is not None:
            bpy.data.scenes.remove(vid)
        shutil.rmtree(tmp, ignore_errors=True)
    if not os.path.exists(out_path):
        raise RuntimeError("the video encoder wrote no file")
    return out_path


def _write_rgba(arr, path):
    """Float RGBA array (row 0 at the top) -> PNG through a temporary image."""
    h, w = arr.shape[:2]
    img = bpy.data.images.new("__lp_frame__", w, h, alpha=True)
    try:
        img.pixels.foreach_set(np.ascontiguousarray(arr[::-1]).ravel())
        img.filepath_raw = path
        img.file_format = "PNG"
        img.save()
    finally:
        bpy.data.images.remove(img)


def _asset_bounds_evaluated(coll, scene):
    try:
        dg = bpy.context.evaluated_depsgraph_get()
        pts = []
        for ob in coll.all_objects:
            if ob.type != "MESH" or ob.get("lowpoly_collision"):
                continue
            ev = ob.evaluated_get(dg)
            me = ev.to_mesh()
            mw = ev.matrix_world
            pts += [mw @ v.co for v in me.vertices]
            ev.to_mesh_clear()
        lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
        hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
        return lo, hi
    except Exception:
        lo, hi = _asset_bounds(coll)
        pad = (hi - lo) * 0.15
        return lo - pad, hi + pad


# --------------------------------------------------------------------- sets
def set_sheet(asset_names, style, out_path):
    """All assets of a set side by side, same light, plus the human figure:
    remove whichever one looks like it came from a different game.

    Assets are shown as collection instances lined up in the stage scene (the
    collection's Instance Offset is the pivot), so their showcase slots in the
    user's scene do not matter and nothing in it moves."""
    colls = [bpy.data.collections[n] for n in asset_names]
    size = int(style["preview"]["size"]) * 2
    bg = _hex(style["preview"]["background"])
    gc = style["preview"]["game_camera"]
    st = Stage(style, size)
    try:
        cursor, gap = 0.0, 0.35
        lo = Vector((0, 0, 0))
        hi = Vector((0, 0, 0))
        for c in colls:
            wlo, whi = _asset_bounds(c)
            off = Vector(c.instance_offset)
            llo, lhi = wlo - off, whi - off
            inst = st._obj(STAGE + "_inst_" + c.name, None)
            inst.instance_type = "COLLECTION"
            inst.instance_collection = c
            inst.location = (cursor - llo.x, 0, 0)
            lo = Vector((min(lo.x, cursor), min(lo.y, llo.y), min(lo.z, llo.z)))
            hi = Vector((max(hi.x, cursor + (lhi.x - llo.x)), max(hi.y, lhi.y), max(hi.z, lhi.z)))
            cursor += (lhi.x - llo.x) + gap
        hh = float(style["preview"]["human_scale_height"])
        st.add_human((cursor + 0.2, 0, 0), hh)
        hi = Vector((cursor + 0.45, max(hi.y, 0.25), max(hi.z, hh)))
        lo = Vector((lo.x, min(lo.y, -0.25), lo.z))
        st.add_ground(lo.z, (lo + hi) / 2, max((hi - lo).length, 1) * 3)
        st.frame(lo, hi, gc["azimuth_deg"] * 0.5, gc["elevation_deg"] * 0.8)
        panels = [_over(st.render(), bg)]
    finally:
        st.close()
    title = f"SET  |  {len(colls)} ASSETS, LEFT TO RIGHT: " + ", ".join(asset_names)
    if text_size(title)[0] > size - 20:
        title = f"SET  |  {len(colls)} ASSETS + {hh:.2f} M FIGURE"
    return _save(panels, 1, out_path, None, title)
