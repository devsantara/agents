"""Reference research for one object, game art first: how other games and
asset packs show it, as one labelled sheet to study before building.

Runs in background Blender (it has HTTPS, numpy and image loading), in both
live and file mode; it never touches an open scene:

    "<blender>" -b --factory-startup -P <skill>/scripts/refs.py -- \\
        --out <project>/lowpoly/assets/<asset>/refs \\
        --game "miner character" [--category characters-creatures] \\
        [--page <asset store / game page url>]... [--image <direct image url>]... \\
        [--real "coal miner helmet lamp"] [--n-game 10] [--n-real 3] [--max-faces 12000]

    # later: drop off-target pictures, add pages, rebuild the sheet (no new search)
    ... -- --out <dir> --resheet --drop G4,G7,R2 [--page <url>]...

Sources (no API keys):
- G1..: game assets: Sketchfab models tagged low poly (falls back to all
  models), sorted by likes, ranked by how many object words their name and
  tags contain; --category narrows to a Sketchfab category
  (characters-creatures, nature-plants, architecture, weapons-military,
  furniture-home, animals-pets, cars-vehicles, places-travel, food-drink).
- W1..: game art you found with web search: asset store and game pages
  (itch.io, Kenney, Quaternius, KayKit, Fab, CGTrader, ArtStation, Poly
  Pizza...) via their preview image (itch.io pages add screenshots), or
  direct image urls.
- R1..: optional real photos (Wikimedia Commons, Openverse), only to check
  function and proportions.

Writes into --out: game_NN.*, web_NN.*, real_NN.*, sources.json (kind,
title, author, license, page, face count) and refs.png (the sheet). Prints
one line 'LOWPOLY_REFS <json>'.

Search terms describe the object only (never a project, company or person
name). The pictures are study material: learn the shape language, never
copy a specific model or a recognizable design from another game.
"""

import concurrent.futures
import html
import json
import os
import re
import sys
import urllib.parse
import urllib.request

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bpy  # noqa: E402
import numpy as np  # noqa: E402

from lowpoly_kit.font import draw_text, text_size  # noqa: E402

UA = "lowpoly-refs/1.0 (reference images for game asset modeling)"
TILE_W, TILE_H = 300, 225
COLS = 5
STYLE_WORDS = {"low", "poly", "lowpoly", "low-poly", "stylized", "stylised", "3d", "model", "game", "asset", "cartoon",
               "simple", "cute", "free", "a", "an", "the", "of", "with"}
# class words: they match half of the site, so the specific object word decides
GENERIC_WORDS = {"character", "characters", "npc", "person", "man", "woman", "tree", "trees", "plant", "prop", "props",
                 "item", "object", "pack", "kit", "set", "tile", "tiles", "building", "animal", "creature", "tool",
                 "weapon", "hat", "environment", "rigged", "animated"}


def _get(url, timeout=20):
    req = urllib.request.Request(url, headers={"User-Agent": UA})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def _json(url):
    return json.loads(_get(url).decode("utf-8", "replace"))


def search_commons(q, n):
    url = ("https://commons.wikimedia.org/w/api.php?action=query&generator=search&gsrnamespace=6"
           f"&gsrsearch={urllib.parse.quote(q + ' filetype:bitmap')}&gsrlimit={n * 2}"
           "&prop=imageinfo&iiprop=url|extmetadata&iiurlwidth=640&format=json")
    pages = sorted(_json(url).get("query", {}).get("pages", {}).values(), key=lambda p: p.get("index", 0))
    out = []
    for p in pages:
        ii = (p.get("imageinfo") or [{}])[0]
        meta = ii.get("extmetadata", {})
        img = ii.get("thumburl") or ii.get("url")
        if not img:
            continue
        out.append({"title": p["title"].replace("File:", ""), "image_url": img,
                    "page_url": ii.get("descriptionurl"),
                    "author": re.sub("<[^>]+>", "", meta.get("Artist", {}).get("value", ""))[:80],
                    "license": meta.get("LicenseShortName", {}).get("value", ""), "source": "Wikimedia Commons"})
    return out[:n]


def search_openverse(q, n):
    j = _json(f"https://api.openverse.org/v1/images/?q={urllib.parse.quote(q)}&page_size={n}")
    return [{"title": r.get("title", ""), "image_url": r.get("thumbnail") or r.get("url"),
             "page_url": r.get("foreign_landing_url"), "author": r.get("creator", ""),
             "license": r.get("license", ""), "source": "Openverse"} for r in j.get("results", [])][:n]


def _sketchfab(params):
    j = _json("https://api.sketchfab.com/v3/search?type=models&sort_by=-likeCount&count=24&"
              + urllib.parse.urlencode(params))
    return j.get("results", [])


def search_sketchfab(q, n, max_faces, category=None):
    """Most liked game-style models of the object: low poly tagged first
    (then any), ranked by how many object words (query words that are not
    style words) their name (x2) and tags contain, so 'miner character'
    models come before mining props and packs."""
    base = {"q": q, "max_face_count": max_faces}
    if category:
        base["categories"] = category
    seen, raw = set(), []
    for extra in ({"tags": "lowpoly"}, {"tags": "low-poly"}, {}):
        try:
            res = _sketchfab({**base, **extra})
        except Exception:
            continue
        for m in res:
            if m.get("uid") not in seen:
                seen.add(m.get("uid"))
                raw.append(m)
        if len(raw) >= 2 * n:
            break
    words = [w for w in re.findall(r"[a-z0-9]+", q.lower()) if w not in STYLE_WORDS]
    weight = {w: 0.25 if w in GENERIC_WORDS else 1.0 for w in words}
    out = []
    for m in raw:
        imgs = sorted(m.get("thumbnails", {}).get("images", []), key=lambda i: i.get("width", 0))
        pick = next((i for i in imgs if i.get("width", 0) >= 400), imgs[-1] if imgs else None)
        if not pick:
            continue
        lic = m.get("license")
        name = m.get("name", "")
        tags = " ".join(t.get("slug", "") for t in m.get("tags", []))
        score = sum(weight[w] * (2 * (w in name.lower()) + (w in tags)) for w in words)
        out.append({"title": name, "image_url": pick["url"], "page_url": m.get("viewerUrl"),
                    "author": (m.get("user") or {}).get("username", ""),
                    "license": lic.get("label", "") if isinstance(lic, dict) else (lic or ""),
                    "faces": m.get("faceCount"), "source": "Sketchfab", "score": score})
    # stable sort keeps the like order within each score; drop models that
    # match no object word at all when enough others do
    out.sort(key=lambda o: -o["score"])
    matched = [o for o in out if o["score"] >= 1]
    return (matched if len(matched) >= min(n, 4) else out)[:n]


def page_images(page, shots=2):
    """Preview image of a web page (og:image / twitter:image), plus up to
    `shots` gallery screenshots on itch.io pages."""
    text = _get(page).decode("utf-8", "replace")
    out = []
    m = re.search(r'<meta[^>]+(?:property|name)=["\'](?:og:image|twitter:image)["\'][^>]*>', text, re.I)
    if m:
        c = re.search(r'content=["\']([^"\']+)', m.group(0))
        if c:
            out.append(urllib.parse.urljoin(page, html.unescape(c.group(1))))
    if "itch.io" in urllib.parse.urlparse(page).netloc:
        for u in re.findall(r'href="(https://img\.itch\.zone/[^"]+/original/[^"]+)"', text):
            if u not in out and len(out) < 1 + shots:
                out.append(u)
    return out


def _ext(url, data):
    if data[:3] == b"\xff\xd8\xff":
        return ".jpg"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return ".png"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return ".webp"
    return os.path.splitext(urllib.parse.urlparse(url).path)[1].lower() or ".img"


def download(items, out_dir):
    def one(it):
        try:
            data = _get(it["image_url"], timeout=30)
            if len(data) < 1000:
                raise ValueError("too small")
            path = os.path.join(out_dir, it["id"] + _ext(it["image_url"], data))
            with open(path, "wb") as f:
                f.write(data)
            it["file"] = path
        except Exception as e:
            it["error"] = f"{type(e).__name__}: {e}"[:160]
        return it
    with concurrent.futures.ThreadPoolExecutor(8) as ex:
        return list(ex.map(one, items))


def _load_tile(path):
    """Image file -> TILE_H x TILE_W RGB array (top-down), letterboxed."""
    img = bpy.data.images.load(path, check_existing=False)
    try:
        w, h = img.size
        if w == 0 or h == 0:
            raise ValueError("unreadable image")
        k = min(TILE_W / w, TILE_H / h)
        nw, nh = max(int(w * k), 1), max(int(h * k), 1)
        img.scale(nw, nh)
        px = np.empty(nw * nh * 4, dtype=np.float32)
        img.pixels.foreach_get(px)
        px = np.clip(px.reshape(nh, nw, 4)[::-1, :, :3], 0, 1)  # stored (sRGB) values, written back as is
    finally:
        bpy.data.images.remove(img)
    tile = np.ones((TILE_H, TILE_W, 3), dtype=np.float32) * 0.2
    y0, x0 = (TILE_H - nh) // 2, (TILE_W - nw) // 2
    tile[y0:y0 + nh, x0:x0 + nw] = px
    return tile


def _faces(n):
    if not n:
        return ""
    return f" {n / 1000:.1f}K" if n >= 1000 else f" {n}"


def sheet(groups, path):
    pad, head = 6, 34
    rows = []
    for title, items in groups:
        if not items:
            continue
        rows.append(("title", title))
        for i in range(0, len(items), COLS):
            rows.append(("tiles", items[i:i + COLS]))
    W = COLS * TILE_W + (COLS + 1) * pad
    H = sum(head if k == "title" else TILE_H + pad for k, _ in rows) + pad
    img = np.ones((H, W, 3), dtype=np.float32) * 0.12
    y = 0
    for kind, val in rows:
        if kind == "title":
            parts = val.split("  |  ")
            while len(parts) > 1 and text_size("  |  ".join(parts))[0] > W - 20:
                parts.pop()
            draw_text(img, 10, y + 10, "  |  ".join(parts), (0.95, 0.95, 0.92), scale=2)
            y += head
            continue
        for c, it in enumerate(val):
            x0 = pad + c * (TILE_W + pad)
            try:
                img[y:y + TILE_H, x0:x0 + TILE_W] = _load_tile(it["file"])
            except Exception as e:
                it["error"] = f"{type(e).__name__}: {e}"[:160]
                draw_text(img, x0 + 10, y + TILE_H // 2, "UNREADABLE", (0.9, 0.5, 0.4), scale=2)
            label = it["label"] + (_faces(it.get("faces")) + " FACES" if it.get("faces") else "")
            draw_text(img, x0 + 8, y + 8, label, (0.1, 0.1, 0.1), scale=2, bg=(0.97, 0.97, 0.96), bg_alpha=0.85)
        y += TILE_H + pad
    rgba = np.concatenate([img[::-1], np.ones((H, W, 1), dtype=np.float32)], axis=2)
    out = bpy.data.images.new("__refs_sheet__", W, H, alpha=False)
    try:
        out.pixels.foreach_set(np.ascontiguousarray(rgba).ravel())
        out.filepath_raw = path
        out.file_format = "PNG"
        out.save()
    finally:
        bpy.data.images.remove(out)
    return path


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []

    def opt(name, default=None):
        return argv[argv.index(name) + 1] if name in argv else default

    def many(name):
        return [argv[i + 1] for i, a in enumerate(argv[:-1]) if a == name]

    out_dir = opt("--out")
    if not out_dir:
        print("usage: ... -- --out <dir> --game <query> [--category slug] [--page url]... [--image url]... "
              "[--real <query>] | --out <dir> --resheet [--drop G2,W1] [--page url]...")
        sys.exit(2)
    out_dir = os.path.abspath(out_dir)
    os.makedirs(out_dir, exist_ok=True)
    src_path = os.path.join(out_dir, "sources.json")
    game_q = opt("--game") or opt("--lowpoly")
    real_q = opt("--real")
    category = opt("--category")
    n_real, n_game = int(opt("--n-real", 3)), int(opt("--n-game", opt("--n-lowpoly", 10)))
    max_faces = int(opt("--max-faces", 12000))
    notes = []
    old = []
    if "--resheet" in argv:
        if not os.path.exists(src_path):
            print("LOWPOLY_REFS " + json.dumps({"error": f"no {src_path}; run a search first"}))
            sys.exit(1)
        meta = json.load(open(src_path))
        game_q, real_q = meta.get("game_query") or meta.get("lowpoly_query"), meta.get("real_query")
        category, max_faces = meta.get("category"), meta.get("max_faces", max_faces)
        drop = {d.strip().upper() for d in ",".join(many("--drop")).split(",") if d.strip()}
        for it in meta.get("items", []):
            if it.get("label", "").upper() in drop:
                if it.get("file") and os.path.exists(it["file"]):
                    os.remove(it["file"])
                continue
            old.append(it)
    game, real, web = [], [], []
    if "--resheet" not in argv:
        if game_q:
            try:
                game = search_sketchfab(game_q, n_game, max_faces, category)
            except Exception as e:
                notes.append(f"Sketchfab search failed: {e}")
        if real_q:
            try:
                real = search_commons(real_q, n_real)
            except Exception as e:
                notes.append(f"Commons search failed: {e}")
            if len(real) < n_real:
                try:
                    real += search_openverse(real_q, n_real - len(real))
                except Exception as e:
                    notes.append(f"Openverse search failed: {e}")
    for u in many("--image"):
        web.append({"title": u.rsplit("/", 1)[-1][:60], "image_url": u, "page_url": u, "source": "web"})
    for pg in many("--page"):
        try:
            urls = page_images(pg)
            if not urls:
                notes.append(f"no preview image on {pg}; pass a direct image url with --image")
            for u in urls:
                web.append({"title": urllib.parse.urlparse(pg).netloc + urllib.parse.urlparse(pg).path[:40],
                            "image_url": u, "page_url": pg, "source": "web page"})
        except Exception as e:
            notes.append(f"could not read {pg}: {e}")

    def next_no(prefix):
        nums = [int(it["id"].split("_")[1]) for it in old if it.get("id", "").startswith(prefix + "_")]
        return max(nums, default=0) + 1
    new = []
    for prefix, lab, kind, items in (("game", "G", "game", game), ("web", "W", "web", web), ("real", "R", "real", real)):
        start = next_no(prefix)
        for i, it in enumerate(items, start):
            it["id"], it["label"], it["kind"] = f"{prefix}_{i:02d}", f"{lab}{i}", kind
            new.append(it)
    items = old + download(new, out_dir)
    ok = [it for it in items if it.get("file") and os.path.exists(it["file"])]
    cat = f" ({category})" if category else ""
    groups = [(f"GAME ASSETS: {game_q}{cat}  |  SKETCHFAB LOW POLY, MOST LIKED, UNDER {max_faces} FACES",
               [i for i in ok if i.get("kind") == "game"]),
              ("GAME ART FROM WEB SEARCH  |  ASSET STORES, GAME PAGES", [i for i in ok if i.get("kind") == "web"]),
              (f"REAL (FUNCTION AND PROPORTION ONLY): {real_q}", [i for i in ok if i.get("kind") == "real"])]
    sheet_path = sheet(groups, os.path.join(out_dir, "refs.png")) if ok else None
    with open(src_path, "w") as f:
        json.dump({"game_query": game_q, "category": category, "real_query": real_q, "max_faces": max_faces,
                   "items": items, "notes": notes}, f, indent=2)
    print("LOWPOLY_REFS " + json.dumps({
        "sheet": sheet_path, "sources": src_path, "downloaded": len(ok),
        "failed": [(i["label"], i.get("error")) for i in items if not i.get("file")],
        "game": [(i["label"], i["title"][:50], i.get("faces")) for i in ok if i.get("kind") == "game"],
        "web": [(i["label"], i["title"][:50]) for i in ok if i.get("kind") == "web"],
        "real": [(i["label"], i["title"][:50]) for i in ok if i.get("kind") == "real"],
        "notes": notes}))


main()
