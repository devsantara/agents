# Cargo (Rust)

Facts here were checked against the Cargo documentation in October 2026.

## Where code runs

Cargo runs dependency code **at build time**, on the developer's or CI machine, with that user's permissions:

- **Build scripts (`build.rs`)** run just before their crate is compiled. They are ordinary Rust programs: they can read files, use the network and spawn processes.
- **Procedural macros** (`proc-macro = true`) are compiled and loaded into the compiler, and run whenever a dependent crate is compiled. That includes `cargo check`, and editors that run rust-analyzer.
- Any Cargo command that compiles triggers both: `cargo build`, `check`, `test`, `run`, `clippy`, `doc`, `install`, `bench`.

Commands that resolve or download without compiling do not run build scripts or proc-macros: `cargo add` (edits `Cargo.toml`), `cargo generate-lockfile`, `cargo update`, `cargo fetch`, `cargo metadata`, `cargo tree`. Cargo's docs state when build scripts run (before the package is built) rather than promising these commands never run code, so describe this as how Cargo is designed, not as a documented guarantee.

One more trap: **Cargo reads configuration from the current directory upwards** (`.cargo/config.toml`), and config can redirect registries, set `[build] rustc-wrapper`, or define aliases. Run any `cargo` command for an untrusted project from outside its directory, with explicit paths.

For check D, every crate with a `build.rs` or `proc-macro = true` is "runs code at build time". `Cargo.lock` does not record this, so it takes an artifact fetch per crate:

```bash
python3 -I "$S/fetch_artifact.py" --ecosystem cargo --name <crate> --version <v> --dest "$WORK/<label>"
python3 -I "$S/install_scripts.py" --dir "$WORK/<label>/extracted/<crate>-<v>"
```

In Audit, a typical tree has dozens of build scripts (`libc`, `serde`, `proc-macro2`, …). Do not fetch them all. Inventory by reading the crates other checks flagged, new or recently changed crates, and crates with a `links` key or `-sys` suffix; report the rest as "not individually inspected" with the count.

## Lockfiles

- `Cargo.lock` lists every crate with `name`, `version`, `source` and `checksum` (SHA-256 of the `.crate` file).
  - `registry+https://github.com/rust-lang/crates.io-index` or `sparse+https://index.crates.io/` is crates.io.
  - Any other `registry+…` is an alternative registry: check it is one the project configures in `.cargo/config.toml`.
  - `git+https://…?rev=…#<commit>` is a git dependency. The lockfile pins the commit, but the manifest may name a branch; check `Cargo.toml`.
  - No `source` means a workspace member or path dependency.
- Libraries often do not commit `Cargo.lock`. Without one there is nothing resolved to audit: report it under F and audit only what the user names.
- `[patch]` and `[replace]` sections in `Cargo.toml` or `.cargo/config.toml` swap a crate's source. Report them under F.

## Read-only scanner commands

| Command                                                       | Notes                                                                                                                                                                                     |
| :------------------------------------------------------------ | :---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `python3 -I "$S/osv_query.py" --inventory …`                  | OSV includes RUSTSEC and GHSA                                                                                                                                                             |
| `cargo audit --file /abs/path/Cargo.lock --json`              | Run it **from outside the project directory**. Without `--file`, or when `Cargo.lock` is missing, cargo-audit calls Cargo in the project, which its README warns can execute project code |
| `cargo deny check advisories`                                 | Runs `cargo metadata` unless given `--metadata-path`; run it from outside the project with an explicit manifest path, or skip it                                                          |
| `osv-scanner scan source --lockfile Cargo.lock --format json` | Do not enable Rust call analysis: it builds the project, which runs `build.rs`                                                                                                            |
| `cargo tree --locked --manifest-path <path>`                  | Dependency paths, for "transitive via" evidence. Resolves; does not compile                                                                                                               |

Do **not** run `cargo build`, `check`, `test`, `run`, `clippy`, `doc`, `install` or `expand`, and do not open the project in an editor with rust-analyzer as part of the audit.

## Fetching and verifying artifacts

`fetch_artifact.py --ecosystem cargo` reads the checksum from `https://crates.io/api/v1/crates/<name>/<version>`, downloads `https://static.crates.io/crates/<name>/<name>-<version>.crate` (a gzipped tar), verifies the SHA-256, and unpacks it. Pass `--integrity sha256:<checksum from Cargo.lock>` to verify against the lockfile.

crates.io requires a User-Agent on API requests; the scripts send a generic one. A `.crate` contains the source as published, including `Cargo.toml.orig`, and may contain files that are not in the git repository: diff published artifacts, not repositories.

## Release and publisher signals

`registry_meta.py --ecosystem cargo` reports:

- `published_at`, `yanked` and the yank message. A yanked version stays downloadable for existing lockfiles but will not be selected for new resolutions; in Gate it is REVIEW.
- `publisher` (the account that published the version), `publisher_seen_in_previous_20_releases`, and `compare.publisher_changed` against `--from`.
- `trusted_publisher`, when the release came from crates.io trusted publishing.
- crates.io has no artifact attestations: report provenance as "not available on crates.io" beyond trusted publishing.

### Release age

| Setting                                                                | Location                                                         | Format                                | Notes                                                                                                                                   |
| :--------------------------------------------------------------------- | :--------------------------------------------------------------- | :------------------------------------ | :-------------------------------------------------------------------------------------------------------------------------------------- |
| `registry.global-min-publish-age`, `registries.<name>.min-publish-age` | `.cargo/config.toml`, or `CARGO_REGISTRY_GLOBAL_MIN_PUBLISH_AGE` | `"3 days"`, `"2 weeks"`; `"0"` is off | Stabilised in Cargo 1.100, which was still in beta in October 2026. There is no per-crate exclude; `cargo update --precise` bypasses it |

If the project's toolchain supports the setting and it is configured, it is in effect: apply it. On older toolchains there is no setting, so age is informational only. Check the toolchain version (`rust-toolchain.toml`, `rust-version`, CI config) before deciding.

## Registry configuration

- `.cargo/config.toml`: `[registries]`, `[source.crates-io] replace-with = …` (source replacement, including vendoring), `[registry] default`.
- `[source]` replacement pointing crates.io at a mirror is common in companies: report it as context. Replacement with a `directory` source means the vendored copy is what builds; compare it with the published crate if anything looks off.
- Registry tokens live in `~/.cargo/credentials.toml` or environment variables. Report presence and location only.

## Pre-install commands

| Step                      | Command                                                                                                                                                                                               |
| :------------------------ | :---------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Resolve without compiling | `cargo add <crate>@<version>` then `cargo generate-lockfile` (or `cargo update -p <crate> --precise <version>` for an existing dependency). Then `lockfile_diff.py --lockfile Cargo.lock --base HEAD` |
| After SAFE                | The manifest and lockfile change is the install. There is no scripts-disabled build in Cargo: the first `cargo build` runs the new crates' build scripts and proc-macros                              |

Because Cargo cannot build with build scripts disabled, "SAFE" for a crate with a `build.rs` or proc-macro means you read that code (checks D and E) and found nothing wrong. Say which build scripts and proc-macros were reviewed, and which new transitive crates have them. Copy `Cargo.toml` and `Cargo.lock` to `$WORK` before resolving and restore them on BLOCK.
