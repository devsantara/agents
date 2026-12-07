# engineering

Engineering workflow skills for Claude Code.

```text
/plugin install engineering --marketplace devsantara/agents
```

## Skills

### deps-audit

Answers one question with evidence: is it safe to have, or to add, these dependencies?

It covers known vulnerabilities, known-malicious packages, supply-chain signals (release age, publisher changes, provenance), install-time code execution, package content, and lockfile and source integrity. It is strictly read-only: it never installs, builds or runs dependency or project code, and it hands remediation to a human or to an upgrade skill.

It runs in two ways:

- **When you ask:** `/engineering:deps-audit` (or `/deps-audit`), "audit our dependencies", "is this package safe?", "review this Renovate PR for security".
- **Automatically, before Claude changes dependencies:** whenever Claude is about to add, install, update or bump a package or regenerate a lockfile, including as a side step of another task. Claude gates the exact versions first, reports a verdict in chat, and only then installs, with install scripts disabled. Automatic triggering is the model's decision, not a hard guarantee; a `PreToolUse` hook on install commands would make it one.

| Mode  | What it checks                              | Example                               |
| :---- | :------------------------------------------ | :------------------------------------ |
| Audit | Every resolved package in the lockfiles     | `/deps-audit`                         |
| Gate  | Specific versions before they are installed | `/deps-audit gate axios@1.7.9`        |
| Diff  | What a lockfile change adds or changes      | `/deps-audit diff --base origin/main` |

Each gated package gets a verdict: **SAFE**, **REVIEW** (a human decides, evidence attached) or **BLOCK**. Audit findings get a priority, P0 to P3, based on severity, known exploitation (CISA KEV, EPSS), reachability from your code, production versus dev, and whether a fix exists.

A standalone audit writes `docs/deps-audit/<date>/report.md` and `verdicts.json`. It does not commit them: the report can list unfixed vulnerabilities, so it asks first, and warns if the repository is public. A pre-install check writes no files.

Supported ecosystems: npm, pnpm, Yarn and Bun; pip, uv, Poetry, PDM and Pipenv; Go modules; Cargo.

Requirements: `python3` (3.9 or later; 3.11 or later to read `uv.lock`, `poetry.lock` and `pdm.lock`) and network access to OSV.dev and the package registries. Optional scanners (`osv-scanner`, `govulncheck`, `cargo audit`, `pip-audit`) are used when installed. With no network, run it with `--offline`: checks that need the network are reported as not checked, never as passed.

This reduces risk; it does not certify a dependency as safe.
