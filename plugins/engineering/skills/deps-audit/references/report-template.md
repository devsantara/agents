# `report.md` structure

Use this structure for a standalone audit and when another skill asks for the two output files. Keep it factual: no introductions, no filler, no restating what a check is. Every claim carries its evidence inline. Sections with nothing to report keep their heading and say "None." so a reader can tell the section was considered.

Packages with no findings appear only in the counts: no entry, no table row and no "listed for completeness" mention anywhere in the report, including the Informational section. Long evidence (install script content, code diffs, lists longer than about ten lines) and packages with several findings go inside `<details>` blocks so the report stays scannable.

Never print a secret. Text quoted from a package or an advisory goes in a code block or blockquote, marked as quoted.

## Template

````markdown
# Dependency security check: <YYYY-MM-DD>

**Overall risk:** <one line. Examples: "High: 1 known-malicious package and 2 exploitable vulnerabilities on production paths." / "Low: no known vulnerabilities; 3 hygiene recommendations.">

Mode: <audit | gate | diff> · Scope: <whole repo | packages gated | base..head> · Ecosystems: <npm (pnpm 11.2), PyPI (uv)> · Packages checked: <n> (<direct> direct, <transitive> transitive) · Generated: <ISO 8601>

## Counts

|          |  P0 |  P1 |  P2 |  P3 |
| :------- | --: | --: | --: | --: |
| Findings |   0 |   0 |   0 |   0 |

<Gate and Diff, and Audit when verdicts are assigned:>

| Verdict | Packages |
| :------ | -------: |
| BLOCK   |        0 |
| REVIEW  |        0 |
| SAFE    |        0 |

Packages with no findings: <n>.

## BLOCK and REVIEW

<One entry per package, BLOCK first. Omit the section body with "None." when empty.>

### BLOCK: <name>@<version>

- **Why:** <trigger, with the advisory ID or file path>
- **Evidence:** <advisory ID and source; registry field; path inside the package; file:line in our code>
- **Do instead:** <newest version that passes, gated: `<name>@<x.y.z>` (SAFE)> / <alternative package> / <no passing version exists>

### REVIEW: <name>@<old> → <new>

- **Why:** <trigger: younger than the release-age setting / publisher change / new install script / unexplained code change / provenance lost / medium vulnerability>
- **Evidence:** <for release age: the setting, its source file, the publish time; for publisher: old and new account from registry metadata; …>
- **Fallback:** <`<name>@<x.y.z>`, gated SAFE> / none
- **To approve:** <what a human should look at to decide>

<details>
<summary>Install script content: <name>@<version> (<hook>, new)</summary>

```<language>
<full script content, quoted from the package>
```

</details>

## Findings by priority

### P0

#### <name>@<version>: <advisory ID or short title>

- **Check:** <A–G> · **Dependency:** <prod | dev>, <direct | transitive via <parent>>
- **What:** <one-line summary from the advisory or the observation>
- **Evidence:** <advisory ID(s) with source; severity label and CVSS; affected range; KEV listed or not; EPSS score>
- **Reachability:** <`src/file.js:12` calls <api> / searched <where> for <what>, no usages / unknown because …>
- **Priority reasoning:** <one line: the factors that set this priority>
- **Remediation:** <upgrade to <version> (clears <n> advisories) / via <parent>: upgrade <parent> to … / no fix: mitigate by …>

### P1

<same shape>

### P2

<same shape. Where many findings share a package, group them:>

<details>
<summary><name>@<version>: <n> findings, fixed together by <version></summary>

| Advisory | Severity     | Reachability          | Fixed in |
| :------- | :----------- | :-------------------- | :------- |
| GHSA-…   | medium (5.3) | not found: searched … | 4.17.21  |

</details>

### P3

<same shape, or a table when the entries are short>

## Install-time code execution

<Audit: which packages run code at install or build time, and what the project currently allows.>

| Package        | What runs                                                        | Allowed by project config | Notes                                          |
| :------------- | :--------------------------------------------------------------- | :------------------------ | :--------------------------------------------- |
| esbuild@0.25.0 | `postinstall`: `node install.js` (downloads the platform binary) | yes (`allowBuilds`)       | reviewed: fetches from registry.npmjs.org only |

## Informational

- **Recently published; no release-age policy configured:** <name>@<version> (published <date>, <n> days ago), …
- <other notes that are not findings, each as one line with a count and no per-package rows: "41 packages have never published provenance", "18 packages had a release gap of over a year at some point; none is recent", Renovate/Dependabot age settings present, …>

## Not checked

<Every check that could not run, for which packages, and why. "None." only when every check ran everywhere.>

| Check | Scope                 | Reason                                   |
| :---- | :-------------------- | :--------------------------------------- |
| A, B  | all packages          | offline mode: OSV was not queried        |
| C     | @corp/* (12 packages) | private registry requires authentication |

## Install hygiene recommendations

<Report only; nothing was changed. Each one names the file and setting.>

- <Configure a minimum release age: `minimumReleaseAge: 10080` in `pnpm-workspace.yaml` (pnpm's built-in default of 1 day currently applies).>
- <Use frozen-lockfile installs in CI: `pnpm install --frozen-lockfile` in `.github/workflows/ci.yml`.>
- <Keep install scripts disabled with an explicit allowlist: …>

## Method

- Sources queried: <OSV.dev, CISA KEV, FIRST EPSS, registry.npmjs.org, deps.dev, …> at <time>.
- Tools: <osv_query.py, npm audit --package-lock-only (npm 12.2.0), govulncheck not installed, …>
- Read-only: nothing was installed, built or executed, and no project file was changed outside this folder.

This check reduces risk; it does not certify these dependencies as safe. It finds known and visible problems: an advisory that has not been published yet, or malicious code that does not match any signal checked here, will not appear.
````

## Notes on filling it in

- **Overall risk line.** Lead with the worst thing found. If checks A or B did not run, the line says so before anything else: "Unknown: vulnerability and malware checks did not run (offline)."
- **Counts** include every finding in the report, so they match what a reader can count below.
- **Gate and Diff reports** use the same structure. "Findings by priority" then covers only the gated packages, and "Install-time code execution" lists the scripts of the gated packages with new or changed ones marked.
- **Evidence style.** Prefer the specific over the general: "`dist.attestations` absent on 2.4.0; present on 2.3.9 (registry.npmjs.org)" rather than "provenance is missing".
- **Reachability evidence** always names what was searched and where, even when the answer is "no usages".
- **One finding, one remediation.** When a single upgrade clears several advisories, say so once and point the others at it.
- **Packages without findings stay out of the body.** That includes the Informational section: a signal you looked at and decided is not a finding gets one summarizing line with a count ("18 packages had a release gap of over a year at some point in their history; none is recent"), never a row per package.
- **Do not pad.** No executive summary beyond the risk line, no glossary, no explanation of what CVSS is.
