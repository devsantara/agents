# npm ecosystem: npm, pnpm, Yarn, Bun

Facts here were checked against the tools' documentation in October 2026. Setting names, units and defaults in this area change between releases, so confirm anything a verdict depends on against the current docs for the version the project uses.

## Contents

- [Which package manager and version](#which-package-manager-and-version)
- [Where code runs at install time](#where-code-runs-at-install-time)
- [Lockfiles](#lockfiles)
- [Read-only scanner commands](#read-only-scanner-commands)
- [Fetching and verifying artifacts](#fetching-and-verifying-artifacts)
- [Release-age settings](#release-age-settings)
- [Install-script policy](#install-script-policy)
- [Registry configuration](#registry-configuration)
- [Pre-install commands](#pre-install-commands)

## Which package manager and version

Look at, in order: `packageManager` in `package.json` (also `devEngines.packageManager`), which lockfile exists, `.tool-versions` / `mise.toml` / `.nvmrc`, and CI setup steps. The version matters because defaults differ (see the two tables below). Read the version from those files. Do not run the package manager inside the project just to ask its version: with a `packageManager` field, `pnpm --version` can fetch the pinned release and rewrite `pnpm-lock.yaml` (pnpm 12 appends its own tooling document). If you need the installed binary's version, run `<pm> --version` from `$WORK`, outside the repo.

## Where code runs at install time

- **Lifecycle scripts** of dependencies: `preinstall`, `install`, `postinstall`.
- **Implicit native build:** a package with `binding.gyp` and no `install` script gets `node-gyp rebuild`.
- **`prepare`** (and `prepack`) for git and directory dependencies: the package manager clones the repo and runs its build.
- **Prebuilt-binary downloaders** invoked from those scripts (`node-pre-gyp`, `prebuild-install`, custom `install.js`).
- **The project's own** `preinstall`/`postinstall`/`prepare` scripts in the root `package.json` and workspaces.
- **pnpm hooks:** `.pnpmfile.cjs` / `.pnpmfile.mjs` run during resolution, and `ignoreScripts` does not stop them. A new or changed pnpmfile in a PR is install-time code.
- **npx / dlx / `bunx` / `yarn dlx`** download and execute a package: never use them to inspect one.

`require()`-time code is not install-time, but it runs on first import, including inside build tools and test runners. Check E covers it.

## Lockfiles

| File                                               | Records integrity                       | Records install scripts | Notes                                                                                                                                                                              |
| :------------------------------------------------- | :-------------------------------------- | :---------------------- | :--------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `package-lock.json`, `npm-shrinkwrap.json` (v2/v3) | `integrity` (SRI)                       | `hasInstallScript`      | `resolved` is the tarball URL; `dev`, `optional` flags per package                                                                                                                 |
| `package-lock.json` v1                             | yes                                     | no                      | No direct/transitive information                                                                                                                                                   |
| `pnpm-lock.yaml` (v9)                              | `resolution.integrity`                  | no                      | May contain **two YAML documents** (pnpm's own tooling first); a parser that reads only the first sees no project dependencies. `tarball:` appears only for non-default registries |
| `pnpm-lock.yaml` (v6 and earlier)                  | yes                                     | `requiresBuild`         |                                                                                                                                                                                    |
| `yarn.lock` v1                                     | `integrity` (absent in very old files)  | no                      | `resolved` URL with `#sha1`                                                                                                                                                        |
| `yarn.lock` (Berry)                                | `checksum` (Yarn's own format, not SRI) | no                      | `resolution: name@npm:version`; `patch:` means the project patches the package                                                                                                     |
| `bun.lock` (text, default since Bun 1.2)           | SRI                                     | no                      | JSON with trailing commas. `bun.lockb` is binary and not parsed: report it as not checked and suggest migrating to `bun.lock`                                                      |

`lockfile_inventory.py` parses all of the text formats. For formats that do not record install scripts, use `install_scripts.py --registry-lookup`.

## Read-only scanner commands

| Command                                                                         | Notes                                                                                                                                                |
| :------------------------------------------------------------------------------ | :--------------------------------------------------------------------------------------------------------------------------------------------------- |
| `python3 -I "$S/osv_query.py" --inventory …`                                    | Primary source for A and B                                                                                                                           |
| `npm audit --package-lock-only --json`                                          | Reads the lockfile only; no `node_modules` needed. Add `--omit=dev` for prod-only                                                                    |
| `pnpm audit --json` (`--prod`)                                                  | Works from `pnpm-lock.yaml`. Run it on a copy in `$WORK`: see the note below                                                                         |
| `yarn npm audit --all --recursive --json` (Berry)                               | NDJSON output; exits non-zero on findings                                                                                                            |
| `yarn audit --json` (Classic)                                                   | Uses a registry endpoint that is being retired; treat a failure as "secondary scanner unavailable"                                                   |
| `bun audit --json`                                                              | Reads `bun.lock`                                                                                                                                     |
| `osv-scanner scan source --lockfile <file> --format json`                       | Lockfile only. Add `--offline` with a pre-downloaded database for offline mode. Do not use `osv-scanner fix`: it can trigger package manager scripts |
| `npm view <pkg>@<version> dist.tarball dist.integrity dist.attestations --json` | Registry metadata only; nothing is downloaded                                                                                                        |
| `npm diff --diff=<pkg>@<old> --diff=<pkg>@<new>`                                | Compares registry tarballs; `--diff-name-only` lists files                                                                                           |

**Package manager commands can modify the project even when they only "read".** With a `packageManager` pin, pnpm 12 rewrote `pnpm-lock.yaml` on `pnpm --version`, `pnpm config get` and `pnpm audit` (it adds its own tooling document). So: copy `package.json`, the lockfile, `pnpm-workspace.yaml` and `.npmrc` into `$WORK` and run audit commands there; read settings from the config files directly, not through `<pm> config get`; and compare `git status --porcelain` before and after any package manager command you do run in the project. If something changed, restore it from the copy you made, and say so in the report.

Do **not** use during an audit: `npm install`/`ci`, `npm audit fix`, `npx`, `pnpm dlx`, `yarn dlx`, `bunx`, `npm rebuild`, `npm explore`, or anything that runs package scripts. `npm audit signatures` and `pnpm audit signatures` verify registry signatures and provenance, but they read the installed `node_modules`, so they are a post-install follow-up, not a pre-install check.

## Fetching and verifying artifacts

```bash
python3 -I "$S/fetch_artifact.py" --ecosystem npm --name <pkg> --version <v> --dest "$WORK/<label>"
python3 -I "$S/fetch_artifact.py" --ecosystem npm --name @scope/pkg --version <v> --registry <url> --dest …
python3 -I "$S/fetch_artifact.py" --file ./vendor/pkg-1.0.0.tgz --dest …      # local tarball
```

The script reads `dist.tarball` and `dist.integrity` from the registry, downloads the tarball, verifies the SRI hash, and unpacks under `<dest>/extracted/package` with no execute bits and no symlinks. Pass `--integrity <hash from the lockfile>` to verify against what the lockfile pinned rather than what the registry says today; a mismatch between the two is a check F finding.

Manual equivalent: `curl -sSfL "$TARBALL" -o "$WORK/p.tgz"`, compare `openssl dgst -sha512 -binary "$WORK/p.tgz" | base64` with the `sha512-…` value, then `tar -xzf "$WORK/p.tgz" -C "$WORK/x"`. Never `npm pack <pkg>` inside the project, and never `npm install` into a temp directory to "just look".

Registry endpoints, if you need them directly:

- `https://registry.npmjs.org/<name>`: the packument. `time` holds publish times and keeps entries for removed versions.
- `https://registry.npmjs.org/<name>/<version>`: one version. Scoped names use `@scope%2Fname`.
- `https://registry.npmjs.org/-/npm/v1/attestations/<name>@<version>`: provenance attestations.
- A security hold looks like a single `0.0.1-security` version with the description "security holding package".

## Release-age settings

Read the setting for the package manager the project actually uses. "Built-in default" is what that version applies when the project sets nothing: it counts as a setting in effect, and the report should say it is a default rather than a project choice.

| Package manager | Setting and location                                            | Unit                                                   | Exclude list                                             | Since | Built-in default                       |
| :-------------- | :-------------------------------------------------------------- | :----------------------------------------------------- | :------------------------------------------------------- | :---- | :------------------------------------- |
| pnpm            | `minimumReleaseAge` in `pnpm-workspace.yaml` (or global config) | minutes                                                | `minimumReleaseAgeExclude` (names, globs, `pkg@version`) | 10.16 | **1440 (1 day) from v11**; none before |
| npm             | `min-release-age` in `.npmrc`, or `--min-release-age`           | days                                                   | `min-release-age-exclude`                                | 11.10 | none                                   |
| Yarn Berry      | `npmMinimalAgeGate` in `.yarnrc.yml` (also per `npmScopes`)     | duration such as `3d`, `12h`; a bare number is minutes | `npmPreapprovedPackages`                                 | 4.10  | **`1d` from 4.15**; none before        |
| Bun             | `minimumReleaseAge` under `[install]` in `bunfig.toml`          | seconds                                                | `minimumReleaseAgeExcludes`                              | 1.3   | none                                   |
| Deno            | `minimumDependencyAge` in `deno.json`                           | ISO 8601 duration, minutes, or a cutoff date           | `exclude` in the object form                             | 2.5   | **24 hours from 2.9**                  |
| Yarn Classic    | none                                                            |                                                        |                                                          |       |                                        |

Related pnpm settings worth reporting when present: `minimumReleaseAgeStrict` (pnpm 11+; the built-in default is non-strict, so pnpm may still pick a younger version when nothing older satisfies the range), `trustPolicy: no-downgrade` (refuses a version whose provenance is weaker than earlier versions), `blockExoticSubdeps` (blocks git and tarball transitive dependencies; on by default from v11). npm's `before` config pins resolution to a date and overrides `min-release-age` when both are set.

Convert to minutes for `registry_meta.py --min-age-minutes`: days × 1440, hours × 60, seconds ÷ 60.

## Install-script policy

What each package manager does with dependency lifecycle scripts by default, and where the allowlist lives. Report the current policy (`install_scripts.py` prints it as `project_script_policy`) and recommend an allowlist where there is none.

| Package manager                      | Default for dependency scripts                                                 | Allowlist                                                                                                               |
| :----------------------------------- | :----------------------------------------------------------------------------- | :---------------------------------------------------------------------------------------------------------------------- |
| npm 12+                              | Blocked unless allowed                                                         | `allowScripts` in `package.json` (`"pkg@version": true`); manage with `npm install-scripts approve`, then `npm rebuild` |
| npm 11 and earlier                   | Run (11.16+ warns about scripts not in `allowScripts`, without blocking)       | `ignore-scripts=true` in `.npmrc` blocks everything                                                                     |
| pnpm 10                              | Blocked unless allowed                                                         | `onlyBuiltDependencies`, or `allowBuilds` (10.26+), in `pnpm-workspace.yaml`                                            |
| pnpm 11+                             | Blocked unless allowed; unapproved builds fail the install (`strictDepBuilds`) | `allowBuilds` only (`pkg: true`); the older keys were removed                                                           |
| Yarn Berry 4.14+                     | Blocked (`enableScripts: false`)                                               | `dependenciesMeta.<pkg>.built: true` in `package.json`                                                                  |
| Yarn Berry before 4.14, Yarn Classic | Run                                                                            | `enableScripts: false` / `--ignore-scripts`                                                                             |
| Bun                                  | Blocked except a built-in list of well-known packages                          | `trustedDependencies` in `package.json` (defining it replaces the built-in list)                                        |

`dangerouslyAllowAllBuilds` (pnpm), `dangerously-allow-all-scripts` (npm) and `enableScripts: true` (Yarn) switch the protection off: report them as G findings.

## Registry configuration

- Project `.npmrc`: `registry=`, `@scope:registry=`. From pnpm 11, pnpm reads `.npmrc` only for registry and auth settings; everything else lives in `pnpm-workspace.yaml`.
- `.yarnrc.yml`: `npmRegistryServer`, `npmScopes.<scope>.npmRegistryServer`.
- `bunfig.toml`: `[install] registry`, `[install.scopes]`.
- Auth lines (`//host/:_authToken=…`, `_auth`, `npmAuthToken`) are credentials. `lockfile_inventory.py` reports where they are without reading the values into its output; a literal token (not `${ENV_VAR}`) in a committed file is a finding.
- The user-level `~/.npmrc` also affects resolution but belongs to the person, not the project. Do not read it unless the user asks; if you must, extract only `registry` keys.

When a scope maps to a private registry, pass `--registry <that url>` to `registry_meta.py` and `fetch_artifact.py` for packages in that scope. The scripts send no credentials: a registry that needs auth returns 401/403 and the check is recorded as not checked ("private registry requires authentication").

## Pre-install commands

Step 2 of the pre-install protocol (resolve the lockfile only, scripts disabled), then the install to hand back after a SAFE verdict.

| Package manager | Lockfile-only resolution                                                             | Install with scripts disabled            |
| :-------------- | :----------------------------------------------------------------------------------- | :--------------------------------------- |
| npm             | `npm install <pkg>@<v> --package-lock-only --ignore-scripts`                         | `npm install <pkg>@<v> --ignore-scripts` |
| pnpm            | `pnpm add <pkg>@<v> --lockfile-only` (existing deps: `pnpm install --lockfile-only`) | `pnpm add <pkg>@<v> --ignore-scripts`    |
| Yarn Berry      | `yarn add <pkg>@<v> --mode=update-lockfile`                                          | `yarn add <pkg>@<v> --mode=skip-build`   |
| Yarn Classic    | no lockfile-only mode: gate from registry metadata instead                           | `yarn add <pkg>@<v> --ignore-scripts`    |
| Bun             | `bun add <pkg>@<v> --lockfile-only`                                                  | `bun add <pkg>@<v> --ignore-scripts`     |

Notes:

- Flags differ between package manager versions. If a command rejects a flag listed here, read its `--help` and find the equivalent; do not drop the safety flag and proceed.
- Lockfile-only resolution edits `package.json` and the lockfile. Copy both to `$WORK` first and restore them on BLOCK or a declined REVIEW.
- A git or directory dependency may be cloned and have its `prepare` script run even during resolution. If the change involves one, do not resolve: gate it from its source instead and flag it under check F.
- `.pnpmfile.cjs` runs during pnpm resolution. If the project has one, it is the project's own code and was already trusted by the user; if the _change being gated_ adds or edits it, treat that as install-time code and review it first.
- `--ignore-scripts` also skips the project's own lifecycle scripts. If the project relies on a `postinstall` or `prepare` of its own, tell the user which script was skipped and let them run it.
- After a SAFE install, the packages whose scripts you reviewed and found necessary can be allowlisted by the user (see the table above) and built with `npm rebuild <pkg>` / `pnpm rebuild <pkg>`. Do not edit the allowlist yourself as part of the audit.
