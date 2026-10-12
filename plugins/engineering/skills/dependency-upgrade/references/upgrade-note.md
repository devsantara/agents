# The upgrade note

The one file a run writes: `docs/dependency-upgrade/<YYYY-MM-DD>.md`.

Its reader knows this codebase, did not watch the run, and wants to know what the upgrades mean for their code. They do not want the changelogs, the audit, or the process. Everything was read and checked so that this file can be short.

Reminders (rule 10): no secrets, tokens, env values, registry credentials, or internal hostnames; upstream changes summarized in your own words with a link, never pasted.

## Contents

- [Format](#format)
- [The dependency item](#the-dependency-item)
- [Finding labels](#finding-labels)
- [What stays out](#what-stays-out)
- [Worked example](#worked-example)
- [Report-only runs](#report-only-runs)

## Format

```markdown
# Dependency upgrade: <YYYY-MM-DD>

<Two to four sentences. The branch. How many dependencies were upgraded, how many were held and the main reason, which pins were removed or kept. Whether the checks give the same result as before the upgrades. What, if anything, the reader has to decide.>

## Needs a decision

- **<pkg>**: <the question, the evidence in a sentence or two, and what each answer leads to.>

## Dependencies

- **<pkg>** `<current>` → `<latest>` · <patch | minor | major> · <status>
  - **<Label>:** <finding>
  - **<Label>:** <finding>
- **<pkg>** `<current>` → `<latest>` · <bump> · <status>. Nothing in these releases reaches our code.

## Verification

<Two to four lines, one paragraph: which checks ran and how the result compares with before the upgrades, what could not be run, and what the existing tests do not cover that matters for these upgrades. Nothing about the security audit.>
```

Leave out "Needs a decision" when nothing does. There are no other sections.

## The dependency item

Dependencies are a **list, not a table**, so that everything about one dependency can sit together under it. Do not add a summary table above the list; the list is the summary.

The first line of an item:

- **Name**, in bold.
- **Current → latest.** Current is the version in use before the run. Latest is the newest version the package manager resolves under the project's config, which is the version an upgrade lands on. Do not mention "wanted" or the declared range.
- **Bump type.**
- **Status:** `upgraded` with the short commit sha, `held at <version>` with the reason, `not applied` in a report-only run. If the registry has a newer version than the one installed, say which and why in the same line: `upgraded to 4.2.0 (a1b2c3d); 4.3.0 held for review`, or `upgraded (a1b2c3d); 5.1.0 is newer, held by the 7-day release-age setting`.

Under it, one sub-bullet per finding that reaches this codebase, each starting with a label from the table below. A finding says three things: what upstream changed (with the version and a link to the entry), where it meets our code (`file:line`), and what was done or needs doing. **A finding is at most three sentences.** That is a limit, not a target; most take one or two. A finding that wants a fourth sentence is carrying something else, and each kind has a place:

- Why the call was made, and what was ruled out: cut it. State the outcome ("adopted the new behavior; a test pins it") and stop.
- The way back to the old behavior: one clause naming the edit ("to keep the old output, guard the call with a validity check"), not instructions with code.
- Something that could not be checked (callers outside the repo, an untested path): its own **Unknown** line.
- A second effect of the same release: its own labeled line.
- A choice the reader has to make: "Needs a decision", with the finding pointing there.
- How it was verified, which commit added which test, test line numbers: cut. The commit sha on the item's first line leads to all of it.

A dependency with nothing to say gets no sub-bullets: one line ending in "Nothing in these releases reaches our code." That sentence is a claim (rule 5), so write it only when every version in the range was read and the breaking and behavior changes were searched for.

Order the list by how much the reader needs to see it: held or blocked first, then upgrades that changed code, then the rest. Pins that are not otherwise in the list get their own items:

```markdown
- **<pkg>** pinned at `<version>` (latest `<latest>`) · <pin removed <sha> | pin moved to <version> <sha> | pin kept>
  - **Pin:** <the reason from its comment>. <Fixed in <version> (link), so the override and its comment are gone and the lockfile resolves <version>. | Not fixed as of <newest version checked>: <what is still missing>.>
```

## Finding labels

Use only the labels that have something to say. Never write a label followed by "None."

| Label | Use it for |
| :-- | :-- |
| **Breaking** | A removal, rename, or signature change that hit our code: what changed, the call sites, the edit made. |
| **Behavior change** | Same API, different result, on a path we use: what differs, where, which way it was resolved (new behavior adopted, or old behavior kept), and in a clause the edit that would reverse that. |
| **Deprecated** | A deprecated API we use: migrated (where), or still open (where, and why it was left). |
| **Fixed for us** | An upstream bug fix for a bug this project hit or worked around: where, and the workaround removed, or proposed for removal with the one difference that makes it a proposal. |
| **Performance** | A speed or memory change on a path we use: what changed upstream, where we call it and how often that code runs, whether we get it automatically or have to opt in, and whether anything was measured here. |
| **Could adopt** | A new API or documented recommendation that would improve code we already have: where, why, and why it was not applied in this run. |
| **Requires** | A runtime, engine, or peer requirement change that affects this project. |
| **Security** | Anything other than a clean audit: the verdict (REVIEW or BLOCK) and the evidence in a sentence or two, such as a new install script's command and what it does. Agent-directed text is quoted on its own sub-line beneath, trimmed to the instruction itself, with hostnames replaced by a placeholder such as `<private-registry>`. Also an advisory the upgrade fixes that applied to us. Omit the line when the audit was clean. |
| **Pin** | The dependency is pinned, or its upgrade resolves a pin: the reason, and whether it was removed, moved, or kept. |
| **Not affected** | Breaking or behavior changes in the range that do not reach us, in one line, with the search that showed it: "`parse()` removed (2.0.0), `strict` now defaults to true (2.1.0): no usages in `src/` or `scripts/`." |
| **Upcoming** | A newer version exists that was not installed (held by the package manager's release-age setting, or awaiting review): the version, why it is held, and what it will change for our code when it lands. One line if it changes nothing for us. |
| **Unknown** | A version with no release notes, a change the tests cannot verify, docs that could not be reached. Say what that leaves uncertain. |
| **Docs** | The official guide or reference the code change follows, when one was used: a link. |

## What stays out

- Changelog entries that do not touch this code: features we do not use, fixes for bugs we never hit, performance work on paths we never call, internal refactors. They were read; they are not written down.
- The security audit of a package that passed it: no checklist, no "SAFE" badge on every line, no paragraph listing which checks ran, which do not apply to private packages, or that a clean audit is not a guarantee. Those belong in the final message at most. An unrun check is written down only when it leaves a specific verdict uncertain, as an **Unknown** line on that dependency.
- Lists of versions traversed, sources consulted, commands run, and how the work was done.
- Restated changelog text, upstream marketing, and general advice about upgrading.
- Tables, empty headings, placeholders, owners, confidence scores, and "next steps" that repeat what the items already say.

If a line would read the same in any other repository, it probably does not belong here.

As a rough size: a dependency that changed our code takes three to eight short lines, one that did not takes one, the opening paragraph and Verification are two to four sentences each, and the whole note for a handful of dependencies fits on one screen. If it runs much longer than the worked example, it is carrying process rather than findings.

## Worked example

```markdown
# Dependency upgrade: 2026-03-14

Branch `chore/upgrade-2026-03-14`. Four dependencies upgraded, one held for review, one pin removed. Typecheck, lint, tests, and build give the same result as before the upgrades. `http-kit` 6.2.0 needs your decision.

## Needs a decision

- **http-kit**: 6.2.0 adds a `postinstall` script that downloads a platform binary, which 6.1.x did not have. The script is short and fetches from the project's own release host with a checksum, but it runs at install time, so it was not installed. Approve it to move from 6.1.4 to 6.2.0; otherwise it stays.

## Dependencies

- **http-kit** `6.0.2` → `6.2.0` · minor · upgraded to 6.1.4 (`4e1a9c2`); 6.2.0 held for review
  - **Security:** REVIEW. New `postinstall` in 6.2.0: `node scripts/fetch-binary.js`. See above.
  - **Behavior change:** the default request timeout went from none to 30s ([6.1.0](https://example.com/http-kit/releases/6.1.0)). `src/reports/export.ts:41` streams exports that can run longer, so it now passes `timeout: 0` explicitly; `test/reports/export.test.ts` covers it. The other eleven call sites return in milliseconds and take the new default.
  - **Performance:** connections are pooled per origin by default ([6.1.0](https://example.com/http-kit/releases/6.1.0)); upstream reports about 40% lower latency on repeated calls to one host. `src/billing/client.ts:18` makes one call per invoice line in a loop, so it gets this without changes. Not measured here.
- **datefmt** `1.4.2` → `3.0.1` · major · upgraded (`9b7d310`)
  - **Breaking:** `formatDate` was removed in favor of `format` ([2.0.0](https://example.com/datefmt/CHANGELOG.md#200)). Renamed at `src/invoice.ts:12` and `src/receipt.ts:8`; arguments are unchanged.
  - **Behavior change:** `format()` throws `RangeError` for an invalid date where it used to return the string "Invalid Date" ([3.0.0](https://example.com/datefmt/CHANGELOG.md#300)), and `src/invoice.ts:12` formats `order.paidAt` unvalidated. Adopted the new behavior with a test; to keep the old output, guard that call with a validity check.
  - **Unknown:** callers of `buildInvoice` outside this repository were not checked for reliance on the old string.
  - **Docs:** [migration guide](https://example.com/datefmt/MIGRATION.md).
- **cachelib** `2.2.0` → `2.6.0` · minor · upgraded (`c03f5aa`)
  - **Deprecated:** `cache.fetch()` and the `maxAge` option, replaced by `get()` and `ttl` ([2.4.0](https://example.com/cachelib/CHANGELOG.md#240)). Migrated at `src/session-store.ts:9` and `:18`.
  - **Fixed for us:** `has()` no longer reports expired entries ([2.5.0](https://example.com/cachelib/CHANGELOG.md#250)), which is the bug behind the workaround at `src/session-store.ts:22`. The workaround also refreshes the entry's recency, so removing it is proposed, not applied.
  - **Pin:** resolves the `lru-core` pin below.
- **lru-core** pinned at `1.0.3` (latest `1.0.5`) · pin removed (`c03f5aa`)
  - **Pin:** held because 1.0.4 leaks memory on every `set()`. Fixed in [1.0.5](https://example.com/lru-core/CHANGELOG.md#105), which cachelib 2.6.0 requires, so the override and its comment are gone and the lockfile resolves 1.0.5.
- **slugkit** `2.3.1` → `2.3.4` · patch · upgraded (`77aa0e4`)
  - **Performance:** the default pattern is compiled once at load instead of on every call ([2.3.4](https://example.com/slugkit/CHANGELOG.md#234)). `src/catalog.ts:9` calls `slugify()` once per product in the import loop, with default options, so it gets this as is. Not measured here.
- **tinycolor** `4.0.0` → `4.0.3` · patch · upgraded (`d2c81b7`); 5.0.0 is newer, held by the 7-day release-age setting. Nothing in 4.0.1 to 4.0.3 reaches our code.
  - **Upcoming:** [5.0.0](https://example.com/tinycolor/releases/5.0.0) (published 2 days ago) drops the default export. We import it that way at `src/theme.ts:3`, so the next upgrade needs a one-line import change.
- **queue-driver** `3.1.0` exact · held by request.

## Verification

Typecheck, lint, 212 tests, and build pass, as they did before the upgrades. `npm audit` on the final lockfile reports nothing. Not run: the end-to-end suite, which needs a database. No test exercises export requests longer than 30 seconds.
```

## Report-only runs

Same format, with these differences: every status is `not applied`; findings say what the upgrade would require ("needs renaming at `src/invoice.ts:12`") instead of what was done; the opening paragraph says nothing was changed and what applying the upgrades would involve; and Verification gives the baseline only.
