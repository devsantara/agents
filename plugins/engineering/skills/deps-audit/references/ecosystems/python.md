# Python ecosystem: pip, uv, Poetry, PDM, Pipenv

Facts here were checked against the tools' documentation in October 2026. Confirm anything a verdict depends on against the current docs for the version the project uses.

## Contents

- [Where code runs at install time](#where-code-runs-at-install-time)
- [Lockfiles](#lockfiles)
- [Read-only scanner commands](#read-only-scanner-commands)
- [Fetching and verifying artifacts](#fetching-and-verifying-artifacts)
- [Release-age settings](#release-age-settings)
- [Index configuration](#index-configuration)
- [Pre-install commands](#pre-install-commands)

## Where code runs at install time

The dividing line in Python is **wheel versus sdist**.

- **Wheel (`.whl`):** unpacked without running package code.
- **Sdist (`.tar.gz`, `.zip`):** must be built first, which runs `setup.py` or the PEP 517 build backend named in `pyproject.toml`, plus anything in `build-system.requires`. A package with an in-tree backend (`backend-path`) ships the code that builds it.
- **Resolution can build too.** To learn an sdist-only package's dependencies, pip, uv and Poetry may build it for metadata. That is why `pip download`, `pip install --dry-run`, `uv lock` and `poetry lock` are not automatically safe.
- **`.pth` files** in a wheel run at every interpreter start once installed. A line starting with `import` executes code. `install_scripts.py --dir` lists them with `executes_code`.
- **Editable and VCS installs** (`-e .`, `pkg @ git+https://…`) build from source.
- **`uvx`, `pipx run`, `pip install` into a throwaway venv** all download and execute: never use them to inspect a package.

So for check D: a dependency that publishes **no wheel** for the target platform runs code at install. `lockfile_inventory.py` marks sdist-only entries in `uv.lock` and `poetry.lock` as `has_install_script`; `registry_meta.py` reports `install_scripts.wheels` and `sdists` counts, and `compare.wheels_dropped` when a new version stops shipping wheels (a red flag: it forces a build).

## Lockfiles

| File                    | Records hashes                                                     | Notes                                                                                                        |
| :---------------------- | :----------------------------------------------------------------- | :----------------------------------------------------------------------------------------------------------- |
| `uv.lock`               | per wheel and sdist                                                | `source` shows registry, git, url or path; sdist-only packages are visible                                   |
| `poetry.lock`           | `files[].hash`                                                     | `[package.source]` for git and non-default indexes; `groups` (Poetry 2) or `category` (older) marks dev      |
| `pdm.lock`              | `files[].hash`                                                     |                                                                                                              |
| `Pipfile.lock`          | `hashes`                                                           | `default` versus `develop`                                                                                   |
| `pylock.toml` (PEP 751) | yes                                                                | Not parsed by the scripts yet: mark its checks not checked, or audit the equivalent `uv.lock`                |
| `requirements.txt`      | only with `--hash=` (pip-compile `--generate-hashes`, `uv export`) | May be unpinned. The scripts flag unpinned entries, missing hashes, `--extra-index-url` and `--trusted-host` |

`uv.lock`, `poetry.lock` and `pdm.lock` are TOML: the scripts need Python 3.11+ to parse them and report "not parsed" otherwise. A `pyproject.toml` with no lockfile and no pinned requirements file means versions are not reproducible: report it under F, and audit what `pyproject.toml` allows only as "not resolvable without a lockfile".

## Read-only scanner commands

| Command                                                                | Notes                                                                                            |
| :--------------------------------------------------------------------- | :----------------------------------------------------------------------------------------------- |
| `python3 -I "$S/osv_query.py" --inventory …`                           | Primary source for A and B. OSV includes PYSEC and GHSA                                          |
| `pip-audit --disable-pip --require-hashes -r requirements.txt -f json` | Only safe in this form. `--disable-pip` needs hashed requirements or `--no-deps` with exact pins |
| `pip-audit --no-deps -r requirements.txt -f json`                      | For pinned but unhashed files; no resolution                                                     |
| `osv-scanner scan source --lockfile <file> --format json`              | Supports `uv.lock`, `poetry.lock`, `pdm.lock`, `Pipfile.lock`, `requirements.txt`                |
| `uv audit --frozen --output-format json`                               | Preview feature in uv; reads the lockfile and queries OSV                                        |

Do **not** use: plain `pip-audit -r <file>` or `pip-audit` on a project directory (it resolves in a temporary virtual environment, which its own docs describe as equivalent to `pip install`), `pip download`, `pip install --dry-run` on anything that may need an sdist, `python setup.py <anything>`, `uvx`, `pipx run`.

## Fetching and verifying artifacts

```bash
python3 -I "$S/fetch_artifact.py" --ecosystem pypi --name <pkg> --version <v> --dest "$WORK/<label>"
python3 -I "$S/fetch_artifact.py" --ecosystem pypi --name <pkg> --version <v> --prefer sdist --dest …
python3 -I "$S/fetch_artifact.py" --ecosystem pypi --name <pkg> --version <v> --filename <exact file> --dest …
```

The script reads `https://pypi.org/pypi/<name>/<version>/json`, picks a file (a pure-Python wheel first, then the sdist, then the first platform wheel), verifies `digests.sha256`, and unpacks with Python's zip/tar readers. `available_files` in the output lists the alternatives.

- Review **what will actually be installed**: if the project's platform gets a wheel, review the wheel. Review the sdist as well when a build is possible or when its content should match the wheel.
- A wheel that differs from its sdist in ways the build does not explain is a check E finding. Compare the Python sources of the two.
- Manual equivalent: `curl -sSfL "$URL" -o "$WORK/f.whl"`, `shasum -a 256`, then `unzip -q` (wheel) or `tar -xzf` (sdist). Never `pip download`.
- Other endpoints: `https://pypi.org/integrity/<name>/<version>/<filename>/provenance` (PEP 740 attestations; 404 means none), and the Simple API with `Accept: application/vnd.pypi.simple.v1+json` for per-file upload times and the project status (`quarantined` means PyPI has pulled it as unsafe).

PyPI's JSON API does not say who uploaded a release, so the publisher-change part of check C is "not available on PyPI". Provenance attestations, when present, do name the publishing repository and workflow: a change there is the signal to compare.

## Release-age settings

| Tool   | Setting and location                                                                 | Format                                                               | Exclude                          | Since                              | Built-in default |
| :----- | :----------------------------------------------------------------------------------- | :------------------------------------------------------------------- | :------------------------------- | :--------------------------------- | :--------------- |
| uv     | `exclude-newer` in `[tool.uv]` (`pyproject.toml`) or `uv.toml`; `UV_EXCLUDE_NEWER`   | RFC 3339 timestamp, or a duration such as `7 days` / `P7D` (0.9.17+) | `exclude-newer-package`          | timestamps early; durations 0.9.17 | none             |
| pip    | `--uploaded-prior-to`, `PIP_UPLOADED_PRIOR_TO`, or `uploaded-prior-to` in `pip.conf` | ISO 8601 datetime, or a days duration such as `P3D` (26.1+)          | none                             | 26.0                               | none             |
| Poetry | `solver.min-release-age` (`poetry.toml` or `poetry config`)                          | days                                                                 | `solver.min-release-age-exclude` | 2.4                                | 0 (off)          |
| PDM    | `exclude-newer` under `[tool.pdm.resolution]`, or `strategy.exclude-newer`           | timestamp, date, or `3d` / `12h` / `1w`                              | `exclude-newer-override`         | 2.26–2.27                          | none             |
| Pipenv | none                                                                                 |                                                                      |                                  |                                    |                  |

A fixed timestamp (`exclude-newer = "2026-09-01T00:00:00Z"`) is a cutoff, not an age: a version uploaded after it would not be resolved at all. Report "newer than the project's `exclude-newer` cutoff" as REVIEW with the cutoff quoted. A relative duration converts to minutes for `registry_meta.py --min-age-minutes`.

## Index configuration

- `pyproject.toml`: `[[tool.uv.index]]` (with `explicit = true` and `[tool.uv.sources]` pinning a package to an index), `[[tool.poetry.source]]`, `[[tool.pdm.source]]`.
- `uv.toml`, `pip.conf` / `pip.ini`, `PIP_INDEX_URL`, `PIP_EXTRA_INDEX_URL`, and `--index-url` / `--extra-index-url` lines inside requirements files.
- **Dependency confusion** is the classic risk with `--extra-index-url`: pip treats all indexes as equals and picks the highest version anywhere. An internal name without an explicit index pin, alongside an extra index, is a P1 finding. uv's default `first-index` strategy and explicit indexes avoid it; say which the project uses.
- Index URLs can embed credentials (`https://user:token@host/simple`). Report that a credential is present and where. Never print it.

## Pre-install commands

| Tool   | Lockfile-only resolution (no build)                                            | Install without building                                                                                     |
| :----- | :----------------------------------------------------------------------------- | :----------------------------------------------------------------------------------------------------------- |
| uv     | `uv add <pkg>==<v> --no-sync --no-build` (existing deps: `uv lock --no-build`) | `uv sync --no-build`                                                                                         |
| pip    | none: gate from registry metadata                                              | `pip install --only-binary :all: <pkg>==<v>` (add `--require-hashes -r <file>` when the project uses hashes) |
| Poetry | `poetry add <pkg>@<v> --lock` (may build an sdist for metadata; see below)     | set `installer.only-binary = ":all:"`, then `poetry install`                                                 |
| PDM    | `pdm add <pkg>==<v> --no-sync` (check `pdm add --help` for the version in use) | confirm the candidate ships a wheel, then `pdm sync`                                                         |

Notes:

- Flags differ between tool versions. If a command rejects a flag listed here, read its `--help` and find the equivalent; do not drop the safety flag and proceed.
- `--no-build` makes uv fail instead of building an sdist. If it fails, that is the finding: the package (or one of its dependencies) has no wheel and installing it runs build code. Review that sdist (checks D and E) before any install, and let the user decide.
- Poetry and PDM can fall back to building an sdist to read its metadata while locking. Before `poetry add --lock`, confirm with `registry_meta.py` that the candidate ships a wheel; if it does not, gate from registry metadata instead of locking.
- Workspace members and editable installs are the project's own code and are built on sync regardless.
- "Scripts disabled" in Python means "wheels only". Hand back the wheels-only install command after a SAFE verdict, and name any package that would need an sdist build.
