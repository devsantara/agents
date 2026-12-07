# 3d-modeling

Skills and tools for 3D modeling, animation and game art in Blender.

## Install

```bash
claude plugin marketplace add devsantara/agents
claude plugin install 3d-modeling@devsantara
```

## Requirements

- [Blender](https://www.blender.org).
- A Blender MCP server connected to Claude Code, exposing tools such as `get_objects_summary` and `execute_blender_code`, for working live in your open scene. Without one, skills fall back to headless Blender through the shell, so the `blender` binary must be on `PATH`, in `$BLENDER_PATH`, or at `/Applications/Blender.app/Contents/MacOS/Blender`.
- Web search, for reference research (optional but recommended).

## Contents

| Component        | Description                                                                                                   |
| :--------------- | :------------------------------------------------------------------------------------------------------------ |
| `skills/lowpoly` | Game-ready faceted low poly assets with a shared palette, rigs, micro-animations, `.glb` exports and previews |

## Skills

### lowpoly

Builds game-ready faceted low poly 3D assets directly in Blender, in a paper-like papercraft style (the stone tower diorama look).

Ask for an asset in plain words ("make me a pine tree", "I need a pickaxe for the game", "add an idle animation to the fox") and Claude will:

1. Research how games show the object and save a reference sheet.
2. Write a short build script for the asset with the bundled `lowpoly_kit` library.
3. Build it in your open Blender scene, in its own collection, without touching your other objects.
4. Join it into one flat-shaded mesh on a shared palette material, with the right pivot, budget, collision, sockets, and a rig and micro-animations (idle, walk, wind, open) when it needs them.
5. Validate it, export `<asset>.blend` and `<asset>.glb`, and render preview sheets: wireframe, silhouette, game camera, scale, palette, turnaround, close-up, plus an MP4 for each animation clip.

Everything is written to `<project>/lowpoly/` in your working directory:

```text
lowpoly/
├── style.json                 # Project style sheet: palette, grid, budgets, game camera
├── palette.png                # Shared palette atlas
├── builds/<category>/<asset>.py
├── assets/<asset>/            # refs/, <asset>.blend, <asset>.glb, previews/
└── sets/                      # One sheet per multi-asset build
```

Re-running a build replaces the asset and its files in place, so later tweaks are small edits to its build script.
