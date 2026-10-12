---
'engineering': minor
---

Add the `dependency-upgrade` skill, which audits each target version for supply-chain risk before installing, reads every changelog entry in the range, applies the required code changes the way the dependency's docs recommend, one dependency per commit, re-checks every pinned dependency against the issue in its comment, and writes one short note at `docs/dependency-upgrade/<date>.md` covering only what touches the codebase. Minimum release age is left to the package manager's own setting.
