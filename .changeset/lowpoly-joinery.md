---
"3d-modeling": minor
---

lowpoly: members now join the parts they connect like carpentry. New `a.beam(..., ends=...)` and `part.meet(...)` cut a brace, rail, rung, rafter or leg end to the face it meets (butt, corner double cut, lap, level/plumb/miter cuts), and every build reports `open joint` warnings for ends that stop short or stand off a face. Adds joinery guidance to SKILL.md and recipes, a braced footbridge example, and three joinery eval cases.
