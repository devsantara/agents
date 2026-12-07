"""Project style sheet, palette atlas and the shared material.

One palette image + one material for every asset in the project: one draw
call per mesh, recolor everything by editing one image (docs: Color and
surface, palette atlas method).
"""

import difflib
import json
import os
import shutil

import bpy

KIT_DIR = os.path.dirname(os.path.abspath(__file__))
SKILL_DIR = os.path.dirname(os.path.dirname(KIT_DIR))
DEFAULT_STYLE = os.path.join(SKILL_DIR, "assets", "style.default.json")
GRID = 8  # 8 x 8 swatches, fixed so swatch UVs never move


def _hex_to_rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))


def find_lowpoly_dir(start):
    """Walk up from a build script to the project's lowpoly/ folder."""
    p = os.path.abspath(start)
    if os.path.isfile(p):
        p = os.path.dirname(p)
    while True:
        if os.path.basename(p) == "lowpoly":
            return p
        cand = os.path.join(p, "lowpoly")
        if os.path.isdir(cand):
            return cand
        parent = os.path.dirname(p)
        if parent == p:
            raise RuntimeError(f"No lowpoly/ folder found above {start}. Create <project>/lowpoly/ first.")
        p = parent


def ensure_project(lowpoly_dir):
    """Create lowpoly/{style.json,builds,assets,sets} if missing. Returns paths."""
    for d in ("builds", "assets", "sets"):
        os.makedirs(os.path.join(lowpoly_dir, d), exist_ok=True)
    style_path = os.path.join(lowpoly_dir, "style.json")
    if not os.path.exists(style_path):
        shutil.copyfile(DEFAULT_STYLE, style_path)
    return {"lowpoly_dir": lowpoly_dir, "style": style_path,
            "builds": os.path.join(lowpoly_dir, "builds"),
            "assets": os.path.join(lowpoly_dir, "assets"),
            "sets": os.path.join(lowpoly_dir, "sets")}


class Style:
    def __init__(self, path):
        self.path = path
        self.dir = os.path.dirname(path)
        with open(path) as f:
            self.data = json.load(f)
        self.colors = [tuple(c) for c in self.data["palette"]["colors"]]
        if len(self.colors) > GRID * GRID:
            raise ValueError(f"Palette has {len(self.colors)} colors; the atlas holds {GRID * GRID}.")
        self.names = [c[0] for c in self.colors]
        self.emissive = set(self.data["palette"].get("emissive", []))
        self.px = int(self.data["palette"].get("swatch_px", 16))

    def __getitem__(self, k):
        return self.data[k]

    def get(self, k, default=None):
        return self.data.get(k, default)

    # -------------------------------------------------------------- palette
    def color_index(self, name):
        try:
            return self.names.index(name)
        except ValueError:
            close = difflib.get_close_matches(str(name), self.names, n=4)
            raise ValueError(f"Unknown palette color '{name}'. Close: {close}. "
                             f"Add new colors to the END of palette.colors in {self.path}.") from None

    def uv(self, index):
        col, row = index % GRID, index // GRID
        return ((col + 0.5) / GRID, 1.0 - (row + 0.5) / GRID)

    def segments(self, size_class):
        return int(self.data["segments"][size_class])

    def budget(self, budget_class):
        return tuple(self.data["budgets"][budget_class])

    # ---------------------------------------------------------------- image
    def _pixels(self):
        size = GRID * self.px
        px = [0.0] * (size * size * 4)
        for i in range(GRID * GRID):
            if i < len(self.colors):
                r, g, b = _hex_to_rgb(self.colors[i][1])
            else:
                r, g, b = 1.0, 0.0, 1.0  # unused slot: magenta, so a bad UV is obvious
            col, row = i % GRID, i // GRID
            y0 = (GRID - 1 - row) * self.px  # image rows start at the bottom
            for y in range(y0, y0 + self.px):
                base = (y * size + col * self.px) * 4
                for x in range(self.px):
                    k = base + x * 4
                    px[k], px[k + 1], px[k + 2], px[k + 3] = r, g, b, 1.0
        return size, px

    def ensure_image(self):
        name = self.data["material"]["image_name"]
        size, px = self._pixels()
        path = os.path.join(self.dir, "palette.png")
        img = bpy.data.images.get(name)
        if img is None or tuple(img.size) != (size, size):
            if img is not None:
                bpy.data.images.remove(img)
            img = bpy.data.images.new(name, size, size, alpha=False)
        current = [0.0] * (size * size * 4)
        img.pixels.foreach_get(current)
        changed = any(abs(a - b) > 1.5 / 255 for a, b in zip(current[::97], px[::97])) or not img.packed_file
        if changed:
            img.pixels.foreach_set(px)
            img.filepath_raw = path
            img.file_format = "PNG"
            img.save()
            img.pack()
        img.use_fake_user = True
        return img

    def _material(self, name, emissive):
        img = self.ensure_image()
        mat = bpy.data.materials.get(name)
        if mat is not None and mat.use_nodes and any(
                n.type == "TEX_IMAGE" and n.image == img for n in mat.node_tree.nodes):
            # Already set up (possibly tweaked by the user): keep it as is.
            mat.use_backface_culling = bool(self.data["material"].get("backface_culling", True))
            return mat
        if mat is None:
            mat = bpy.data.materials.new(name)
        mat.use_nodes = True
        nt = mat.node_tree
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        out.location = (400, 0)
        bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
        bsdf.location = (100, 0)
        tex = nt.nodes.new("ShaderNodeTexImage")
        tex.location = (-300, 0)
        tex.image = img
        tex.interpolation = "Closest"
        nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
        bsdf.inputs["Roughness"].default_value = float(self.data["material"].get("roughness", 0.95))
        bsdf.inputs["Metallic"].default_value = 0.0
        if emissive:
            nt.links.new(tex.outputs["Color"], bsdf.inputs["Emission Color"])
            bsdf.inputs["Emission Strength"].default_value = 2.0
        nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
        mat.use_backface_culling = bool(self.data["material"].get("backface_culling", True))
        mat["lowpoly"] = True
        return mat

    def material(self):
        return self._material(self.data["material"]["name"], emissive=False)

    def glow_material(self):
        return self._material(self.data["material"]["glow_name"], emissive=True)
