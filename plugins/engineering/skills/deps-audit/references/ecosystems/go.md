# Go modules

Facts here were checked against the Go documentation in October 2026.

## Where code runs

Go was designed so that fetching and building code does not execute it. There are no install hooks.

- **Download (`go get`, `go mod download`, `go mod tidy`):** runs no module code.
- **Build:** compiles. Two caveats:
  - **cgo** (`import "C"`) invokes the C compiler with flags from `#cgo` directives. Go restricts which flags are allowed, but C code from the module is compiled and linked in.
  - **`go:generate`** directives run only when someone runs `go generate`. Never run it during an audit, and flag a dependency whose docs ask users to.
- **Run time:** every imported package's `init()` functions run when the built program starts. Malicious Go modules typically hide in `init()` or in an innocuous-looking exported function. This is check E territory, not install-time execution.
- **Tools run with `go run pkg@version` or `go install pkg@version`** do execute that code. Treat a `go run`/`go install` of a new tool as an install of that tool and gate it.

For check D, report "no install-time execution in Go" as the pass statement, and list cgo usage and `go:generate` directives from `install_scripts.py --dir` as context.

## Lockfiles

- `go.mod` lists required modules. From Go 1.17 it lists every module that provides a package to the build, with `// indirect` marking transitive ones. `replace` directives redirect a module to another module, a fork, or a local path.
- `go.sum` holds `h1:` hashes for module zips and `go.mod` files. It can contain more entries than the build uses; it is a checksum list, not a dependency list.
- `lockfile_inventory.py` builds the package list from `go.mod`, attaches hashes from `go.sum`, and flags modules with no hash, local-path replacements and module replacements.
- `vendor/` directories: when present with `-mod=vendor`, the vendored copy is what gets built. Compare it with the module zip (check E) if anything looks off.
- For a `go.mod` older than Go 1.17, `go list -m all` gives the complete build list. It does not execute code, but it may download modules.

## Read-only scanner commands

| Command                                                   | Notes                                                                                                                                                                                                                                                                             |
| :-------------------------------------------------------- | :-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| `govulncheck ./...`                                       | Preferred for check A: reports only vulnerabilities whose affected symbols are reachable in the call graph. Static analysis; it type-checks and needs the Go toolchain, and does not run the project's code. `-format json` always exits 0, so read the output, not the exit code |
| `govulncheck -scan module`                                | Module-level scan when the code does not build                                                                                                                                                                                                                                    |
| `python3 -I "$S/osv_query.py" --inventory …`              | OSV includes the Go vulnerability database (`GO-` IDs) and GHSA. `GO-` entries carry `affected_symbols`, which are what to search for when govulncheck is unavailable                                                                                                             |
| `osv-scanner scan source --lockfile go.mod --format json` | Its Go call analysis needs the Go compiler; `--no-call-analysis=go` turns that off                                                                                                                                                                                                |
| `go mod verify`                                           | Re-hashes the local module cache against `go.sum`                                                                                                                                                                                                                                 |
| `go list -m -u -json all`                                 | Lists modules with available updates, `Retracted` and `Deprecated` fields                                                                                                                                                                                                         |

Do **not** run `go generate`, `go build`, `go test`, `go run` or `go install` as part of the audit. `govulncheck` is the exception by design: it analyses without executing.

## Fetching and verifying artifacts

```bash
python3 -I "$S/fetch_artifact.py" --ecosystem go --name github.com/gin-gonic/gin --version v1.9.1 --dest "$WORK/<label>"
python3 -I "$S/fetch_artifact.py" --ecosystem go --name <module> --version <v> --integrity "h1:<hash from go.sum>" --dest …
```

The script downloads `https://proxy.golang.org/<module>/@v/<version>.zip`, computes Go's `h1:` directory hash, and compares it with the hash from the checksum database (`sum.golang.org/lookup/<module>@<version>`) or the one you pass from `go.sum`. Module paths with uppercase letters are escaped as `!` plus the lowercase letter (`github.com/!burnt!sushi/toml`).

Because the checksum database is a public transparency log, a hash that matches it means everyone gets the same bytes for that version; it says nothing about whether those bytes are benign.

## Release and publisher signals

- `registry_meta.py --ecosystem go` reads `…/@v/<version>.info` from the proxy: the commit time and the `Origin` (repository URL, ref and commit hash). It also reads the latest `go.mod` for `// Deprecated:` and `retract` directives covering the version.
- **Go has no minimum-release-age setting** (a `GOCOOLDOWN` proposal exists but is not implemented). No setting is in effect, so age is informational only.
- **There is no publisher identity.** A version is whatever the source repository tagged. The signals to use instead:
  - the `Origin` repository matches the module path and has not moved;
  - the tag points at a commit on the default branch (a tag on an orphan commit is suspicious);
  - retraction and deprecation notices;
  - `replace` directives pointing at a fork.
- Report publisher and provenance as "not available for Go" rather than as a pass.

## Private modules and source integrity

- `GOPRIVATE`, `GONOPROXY`, `GONOSUMDB`, `GONOSUMCHECK`, `GOINSECURE` and `GOFLAGS=-mod=mod` change where modules come from, whether TLS is required, and whether hashes are checked against the public checksum database. Read them from the environment files and CI config the project commits (`.envrc`, CI variables, `go env -json` output if the user provides it). `GONOSUMDB` or `GOINSECURE` covering a public module path is a check F finding.
- `GOPROXY` pointing at a private proxy is normal for companies; report it as context. `GOPROXY=direct` skips the proxy cache and fetches from the VCS host.
- Typosquatting in Go is about module paths: `github.com/gorilla/mux` versus `github.com/gorila/mux`, or the right repository name under a different owner. Compare new module paths against the canonical one.

## Pre-install commands

| Step                     | Command                                                                                                                                                                  |
| :----------------------- | :----------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| Resolve without building | `go get <module>@<version>` edits `go.mod` and `go.sum` and downloads to the module cache; it runs no module code. Then `lockfile_diff.py --lockfile go.sum --base HEAD` |
| After SAFE               | The same `go get` is the install; there are no scripts to disable. `go mod tidy` afterwards is also safe                                                                 |

Copy `go.mod` and `go.sum` to `$WORK` before `go get` and restore them on BLOCK. Resolving first and gating second is acceptable in Go because download executes nothing; the gate must still finish before anything is built or run.
