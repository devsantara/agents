"""Village ground tile kit: grass, straight path, corner, T, cross, dead end.

Game art notes (refs: stylized village / nature tile kits; the style reference's
diorama ground)
- Archetype: faceted grass slabs with a soil side; dirt paths sunk into the
  turf behind a visible dirt bank, never painted flat on top; stones, grass
  tufts and a few flowers along the path edge. Calm grass: one base green on
  large facets over gentle smooth hummocks, so the light gives many soft greens
  without a light/dark checkerboard or a pattern that repeats every tile.
- Supporting details: stones lining the path edge in small clusters, tufts
  along the verge and in clumps, flowers in one color per clump, pebbles on
  the path floor; all clear of the tile border.

Brief
- What: modular ground tiles for a top-down / 3/4 village map on the style
  grid (2 m). Characters walk on them; instances: hundreds.
- Size: grid x grid, grass at z = 0 (pivot 'tile': tile center), path 6 cm
  lower. Budget 'tile' (100-1200): ~300 tris of ground and skirt, 400-700 of
  dressing; plainer grass variant for wide fields.
- Seam contract (a.path_tile guarantees it for every tile built with the same
  grid, cells, width, depth and bank): border vertices on the cell grid, one
  border height profile for every grass edge, the path crossing every path
  edge centered (-0.5..+0.5 m) at the same depth, so any tile meets any other
  in any 90-degree rotation. Path tiles: straight runs -Y to +Y, corner joins
  -Y and +X, t adds +X to the straight, end comes in from -Y. Rotate the part
  (or the instance in the engine) for other directions.
- Skirt 0.2 m: the diorama look of the style reference at map edges; hidden
  under neighbours elsewhere. Drop it (skirt=0) for continuous terrain under a
  separate cliff/edge set.
- Repetition control: dressing is seeded by the tile name, so each tile and
  variant differs; two grass variants plus a plain one to mix.
- Collision: one flat box per tile, top at z = 0 (grass level).
"""

TILE = dict(category="tile", budget="tile")
KINDS = [("tile_grass_a", "grass", "full"), ("tile_grass_b", "grass", "full"), ("tile_grass_plain_a", "grass", "plain"),
         ("tile_path_straight_a", "straight", "full"), ("tile_path_corner_a", "corner", "full"),
         ("tile_path_t_a", "t", "full"), ("tile_path_cross_a", "cross", "full"), ("tile_path_end_a", "end", "full")]


def tile(kind, dressing):
    def build(a):
        g = float(a.style["grid"])
        ground = a.path_tile("ground", kind=kind, width=g / 2, skirt=0.2)
        if dressing == "plain":
            a.dress_tile(ground, stones=2, tufts=4, flowers=0)
        else:
            a.dress_tile(ground)
        a.collision_box((g, g, 0.2), at=(0, 0, -0.2))
    return build


ASSETS = [(dict(TILE, name=name, description=f"Village ground tile: {kind}"), tile(kind, dressing))
          for name, kind, dressing in KINDS]
