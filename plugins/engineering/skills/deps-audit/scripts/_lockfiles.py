"""Lockfile parsers for deps-audit. Standard library only, read-only.

Every parser returns a dict:

    {"format": str, "ecosystem": str, "packages": [pkg, ...], "issues": [issue, ...],
     "notes": [str, ...]}

where a package is

    {"name", "version", "ecosystem", "resolved", "integrity", "source_type",
     "direct", "dev", "optional", "has_install_script"}

`source_type` is one of registry | git | url | path | workspace. Fields the
lockfile format does not record are None, which means "unknown", not "no".
Issues are check F findings (source integrity) that can be read straight off
the lockfile.
"""

import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import _miniyaml  # noqa: E402

try:  # Python 3.11+
    import tomllib
except ModuleNotFoundError:  # pragma: no cover - depends on interpreter
    tomllib = None

LOCKFILE_NAMES = {
    "package-lock.json": "npm",
    "npm-shrinkwrap.json": "npm",
    "pnpm-lock.yaml": "pnpm",
    "yarn.lock": "yarn",
    "bun.lock": "bun",
    "bun.lockb": "bun-binary",
    "uv.lock": "uv",
    "poetry.lock": "poetry",
    "Pipfile.lock": "pipenv",
    "pdm.lock": "pdm",
    "go.sum": "go",
    "Cargo.lock": "cargo",
}

SKIP_DIRS = {
    ".git", "node_modules", ".venv", "venv", "env", "__pycache__", "vendor", "target",
    "dist", "build", ".next", ".turbo", ".tox", ".mypy_cache", ".pnpm-store", ".yarn",
    "site-packages",
}

REQUIREMENTS_RE = re.compile(r"^(requirements|constraints)([-_.].+)?\.(txt|in)$|^.*[-_.]requirements\.txt$")


def find_lockfiles(root):
    """Locate lockfiles under root, skipping vendored and build directories."""
    found = []
    for current, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS)
        for name in sorted(files):
            if name in LOCKFILE_NAMES:
                if name == "go.sum" and "go.mod" not in files:
                    continue
                found.append(os.path.join(current, name))
            elif REQUIREMENTS_RE.match(name) and name.endswith(".txt"):
                found.append(os.path.join(current, name))
    return found


def parse_lockfile(path, as_name=None):
    """Parse a lockfile. `as_name` names its format when the file itself was renamed or copied
    (for example an old lockfile saved as before.json): pass the real lockfile's basename."""
    name = os.path.basename(path)
    if name not in LOCKFILE_NAMES and not name.endswith(".txt") and as_name:
        name = os.path.basename(as_name)
    kind = LOCKFILE_NAMES.get(name)
    if kind is None and name.endswith(".txt"):
        kind = "requirements"
    parser = {
        "npm": parse_package_lock,
        "pnpm": parse_pnpm_lock,
        "yarn": parse_yarn_lock,
        "bun": parse_bun_lock,
        "uv": parse_uv_lock,
        "poetry": parse_poetry_lock,
        "pdm": parse_poetry_lock,
        "pipenv": parse_pipfile_lock,
        "requirements": parse_requirements,
        "go": parse_go_sum,
        "cargo": parse_cargo_lock,
    }.get(kind)
    if parser is None:
        raise ValueError(f"unsupported lockfile format: {name}")
    result = parser(path)
    result.setdefault("notes", [])
    result.setdefault("issues", [])
    result["path"] = path
    return result


def _pkg(name, version, ecosystem, **extra):
    package = {
        "name": name,
        "version": version,
        "ecosystem": ecosystem,
        "resolved": None,
        "integrity": None,
        "source_type": "registry",
        "direct": None,
        "dev": None,
        "optional": None,
        "has_install_script": None,
    }
    package.update(extra)
    return package


def _issue(kind, package, detail, **extra):
    issue = {"check": "F", "kind": kind, "package": package, "detail": detail}
    issue.update(extra)
    return issue


def _read_json(path):
    with open(path, "r", encoding="utf-8") as handle:
        return json.load(handle)


def _read_text(path):
    with open(path, "r", encoding="utf-8", errors="replace") as handle:
        return handle.read()


def _manifest_deps(directory, filename="package.json"):
    """Return (prod names, dev names, {name: spec}) from a manifest, or None."""
    path = os.path.join(directory, filename)
    if not os.path.isfile(path):
        return None
    try:
        data = _read_json(path)
    except (OSError, ValueError):
        return None
    prod = dict(data.get("dependencies") or {})
    prod.update(data.get("optionalDependencies") or {})
    dev = dict(data.get("devDependencies") or {})
    specs = dict(dev)
    specs.update(prod)
    return set(prod), set(dev), specs


_FULL_SHA = re.compile(r"\b[0-9a-f]{40}\b")


def _insecure(url):
    """Plain HTTP to anything but the local machine."""
    text = str(url)
    return text.startswith("http://") and not re.match(r"^http://(localhost|127\.0\.0\.1|\[::1\])([:/]|$)", text)


def classify_source(spec):
    """Classify a resolved URL or version specifier into a source type."""
    if not spec:
        return "registry"
    text = str(spec)
    lowered = text.lower()
    if lowered.startswith(("git+", "git://", "git@", "github:", "gitlab:", "bitbucket:")) or re.search(r"\.git([#?]|$)", lowered):
        return "git"
    if "codeload.github.com" in lowered or re.search(r"(github|gitlab)\.com/[^/]+/[^/]+/(tar\.gz|archive|tarball)/", lowered):
        return "git"
    if lowered.startswith(("file:", "link:", "portal:", "./", "../", "/")):
        return "path"
    if lowered.startswith("workspace:"):
        return "workspace"
    if lowered.startswith(("http://", "https://")):
        return "url"
    return "registry"


def source_is_pinned(spec):
    """True when a git/URL source names an immutable commit rather than a branch or tag."""
    return bool(_FULL_SHA.search(str(spec or "")))


# --------------------------------------------------------------------------- npm


def parse_package_lock(path):
    data = _read_json(path)
    version = data.get("lockfileVersion", 1)
    packages, issues, notes = [], [], []
    directory = os.path.dirname(path)

    if "packages" in data:
        root = data["packages"].get("", {})
        root_prod = set(root.get("dependencies") or {}) | set(root.get("optionalDependencies") or {})
        root_dev = set(root.get("devDependencies") or {})
        for key, entry in data["packages"].items():
            if key == "":
                continue
            if "node_modules/" not in key:
                # A workspace member listed by its own path.
                continue
            name = entry.get("name") or key.split("node_modules/")[-1]
            if entry.get("link"):
                packages.append(_pkg(name, entry.get("version"), "npm", source_type="workspace",
                                     resolved=entry.get("resolved"), direct=True))
                continue
            resolved = entry.get("resolved")
            source = classify_source(resolved)
            if source == "url":
                # Registry tarballs are plain https URLs too; the registry policy check judges the host.
                source = "registry"
            top_level = key == f"node_modules/{name}"
            package = _pkg(
                name, entry.get("version"), "npm",
                resolved=resolved, integrity=entry.get("integrity"), source_type=source,
                direct=top_level and name in (root_prod | root_dev),
                dev=bool(entry.get("dev") or entry.get("devOptional")),
                optional=bool(entry.get("optional")),
                has_install_script=bool(entry.get("hasInstallScript")),
                lock_path=key,
            )
            packages.append(package)
            if entry.get("inBundle"):
                continue
            _npm_source_issues(package, issues)
        manifest = _manifest_deps(directory)
        if manifest:
            _, _, specs = manifest
            locked = dict(root.get("dependencies") or {})
            locked.update(root.get("optionalDependencies") or {})
            locked.update(root.get("devDependencies") or {})
            _manifest_mismatch(specs, locked, issues)
    else:
        notes.append("lockfileVersion 1: install scripts and direct/transitive are not recorded")

        def walk(deps, depth):
            for name, entry in (deps or {}).items():
                resolved = entry.get("resolved")
                version_text = entry.get("version")
                source = classify_source(resolved or version_text)
                if source == "url":
                    source = "registry"
                package = _pkg(
                    name, version_text, "npm", resolved=resolved, integrity=entry.get("integrity"),
                    source_type=source, direct=None, dev=bool(entry.get("dev")),
                    optional=bool(entry.get("optional")),
                )
                packages.append(package)
                if not entry.get("bundled"):
                    _npm_source_issues(package, issues)
                walk(entry.get("dependencies"), depth + 1)

        walk(data.get("dependencies"), 0)

    return {"format": f"package-lock v{version}", "ecosystem": "npm", "packages": packages,
            "issues": issues, "notes": notes}


def _npm_source_issues(package, issues):
    label = f"{package['name']}@{package['version']}"
    source = package["source_type"]
    resolved = package.get("resolved")
    if source in ("git", "path"):
        issues.append(_issue(
            "non_registry_source", label,
            f"resolved from a {source} source: {resolved or package['version']}",
            source_type=source, pinned=source_is_pinned(resolved or package["version"]),
        ))
    if source == "registry" and not package.get("integrity"):
        issues.append(_issue("missing_integrity", label, "lockfile entry has no integrity hash",
                             resolved=resolved))
    if resolved and _insecure(resolved):
        issues.append(_issue("insecure_url", label, f"resolved over plain HTTP: {resolved}"))


def _manifest_mismatch(manifest_specs, locked_specs, issues):
    for name, spec in sorted(manifest_specs.items()):
        if name not in locked_specs:
            issues.append(_issue("manifest_mismatch", name,
                                 f"declared in the manifest ({spec}) but missing from the lockfile"))
        elif str(locked_specs[name]) != str(spec):
            issues.append(_issue(
                "manifest_mismatch", name,
                f"manifest wants {spec} but the lockfile was resolved for {locked_specs[name]}"))
    for name in sorted(set(locked_specs) - set(manifest_specs)):
        issues.append(_issue("manifest_mismatch", name,
                             "present in the lockfile root but not declared in the manifest"))


# -------------------------------------------------------------------------- pnpm


def _pnpm_split(key):
    """Split a pnpm package key into (name, version-or-source)."""
    key = str(key).lstrip("/")
    paren = key.find("(")
    if paren != -1:
        key = key[:paren]
    index = key.find("@", 1)
    if index == -1:
        slash = key.rfind("/")  # lockfile v5: /name/1.2.3_peer@1
        return key[:slash], key[slash + 1 :].split("_", 1)[0]
    return key[:index], key[index + 1 :]


def _pnpm_dep_key(name, value):
    value = str(value)
    if re.match(r"^@?[^@/][^@]*@", value) and not value[0].isdigit():
        return value  # an alias: the value already names the real package
    return f"{name}@{value}"


def parse_pnpm_lock(path):
    documents = [doc for doc in _miniyaml.load_all(_read_text(path)) if isinstance(doc, dict)]
    packages, issues, notes = [], [], []
    directory = os.path.dirname(path)
    version = None
    if len(documents) > 1:
        notes.append(f"{len(documents)} YAML documents (pnpm stores its own tooling in a separate document)")

    for document in documents:
        version = version or document.get("lockfileVersion")
        importers = document.get("importers")
        if not isinstance(importers, dict):
            importers = {".": document}  # single-package lockfile v5
        snapshots = document.get("snapshots") if isinstance(document.get("snapshots"), dict) else {}
        direct_prod, direct_dev, tooling, roots = set(), set(), set(), []

        for importer_path, importer in importers.items():
            if not isinstance(importer, dict):
                continue
            specs = {}
            for section, bucket in (
                ("dependencies", direct_prod), ("optionalDependencies", direct_prod),
                ("devDependencies", direct_dev), ("packageManagerDependencies", tooling),
                ("configDependencies", tooling),
            ):
                for name, value in (importer.get(section) or {}).items():
                    resolved_version = value.get("version") if isinstance(value, dict) else value
                    if bucket is not tooling and isinstance(value, dict) and value.get("specifier") is not None:
                        specs[name] = value.get("specifier")
                    if resolved_version is None:
                        continue
                    key = _pnpm_dep_key(name, resolved_version)
                    bucket.add(_pnpm_split(key))
                    if bucket is direct_prod:
                        roots.append(key)
            manifest = _manifest_deps(os.path.join(directory, str(importer_path)))
            if manifest and specs:
                _manifest_mismatch(manifest[2], specs, issues)

        prod = None
        if snapshots:
            prod, queue = set(), list(roots)
            while queue:
                key = queue.pop()
                if key in prod:
                    continue
                prod.add(key)
                snapshot = snapshots.get(key) or {}
                for section in ("dependencies", "optionalDependencies"):
                    for name, value in (snapshot.get(section) or {}).items():
                        queue.append(_pnpm_dep_key(name, value))
            prod = {_pnpm_split(key) for key in prod}

        optional_keys = {
            _pnpm_split(key) for key, snapshot in snapshots.items()
            if isinstance(snapshot, dict) and snapshot.get("optional")
        }

        for key, entry in (document.get("packages") or {}).items():
            entry = entry if isinstance(entry, dict) else {}
            name, key_version = _pnpm_split(key)
            resolution = entry.get("resolution") if isinstance(entry.get("resolution"), dict) else {}
            real_version = str(entry.get("version") or key_version)
            identity = (name, key_version)
            source = "registry"
            resolved = resolution.get("tarball")
            if resolution.get("type") == "git" or resolution.get("commit") or resolution.get("repo"):
                source = "git"
                resolved = f"{resolution.get('repo')}#{resolution.get('commit')}"
            elif resolution.get("type") == "directory" or resolution.get("directory"):
                source = "path"
                resolved = resolution.get("directory")
            else:
                hinted = classify_source(key_version if key_version != real_version else resolved)
                if hinted in ("git", "path", "workspace"):
                    source = hinted
                    resolved = resolved or key_version
            is_tooling = identity in tooling
            if "dev" in entry:
                dev = bool(entry.get("dev"))
            elif is_tooling:
                dev = True
            elif prod is not None:
                dev = identity not in prod
            else:
                dev = None
            package = _pkg(
                name, real_version, "npm", resolved=resolved, integrity=resolution.get("integrity"),
                source_type=source,
                direct=identity in direct_prod or identity in direct_dev or is_tooling,
                dev=dev,
                optional=bool(entry.get("optional")) or identity in optional_keys,
                has_install_script=bool(entry["requiresBuild"]) if "requiresBuild" in entry else None,
            )
            if is_tooling:
                package["tooling"] = True
            if entry.get("deprecated"):
                package["deprecated"] = str(entry["deprecated"])[:300]
            packages.append(package)
            label = f"{name}@{real_version}"
            if source in ("git", "path"):
                issues.append(_issue("non_registry_source", label, f"resolved from a {source} source: {resolved}",
                                     source_type=source, pinned=source_is_pinned(resolved)))
            if source == "registry" and not resolution.get("integrity"):
                issues.append(_issue("missing_integrity", label, "lockfile entry has no integrity hash",
                                     resolved=resolved))
            if resolved and _insecure(resolved):
                issues.append(_issue("insecure_url", label, f"resolved over plain HTTP: {resolved}"))

    if not any(package["has_install_script"] is not None for package in packages):
        notes.append("this pnpm lockfile version does not record install scripts; use install_scripts.py --registry-lookup")
    return {"format": f"pnpm-lock v{version}", "ecosystem": "npm", "packages": packages,
            "issues": issues, "notes": notes}


# -------------------------------------------------------------------------- yarn


def _yarn_split(spec):
    spec = spec.strip().strip('"')
    index = spec.find("@", 1)
    if index == -1:
        return spec, ""
    return spec[:index], spec[index + 1 :]


def parse_yarn_lock(path):
    text = _read_text(path)
    directory = os.path.dirname(path)
    manifest = _manifest_deps(directory)
    prod, dev = (manifest[0], manifest[1]) if manifest else (set(), set())
    packages, issues, notes = [], [], []
    notes.append("yarn.lock does not record install scripts or dev/prod for transitive packages")

    def finish(name, version, resolved, integrity, source, label_spec):
        direct = name in prod or name in dev if manifest else None
        package = _pkg(
            name, version, "npm", resolved=resolved, integrity=integrity, source_type=source,
            direct=direct, dev=(name in dev and name not in prod) if direct else None,
        )
        packages.append(package)
        label = f"{name}@{version}"
        if source in ("git", "path"):
            issues.append(_issue("non_registry_source", label,
                                 f"resolved from a {source} source: {resolved or label_spec}",
                                 source_type=source, pinned=source_is_pinned(resolved or label_spec)))
        elif source == "registry" and not integrity:
            issues.append(_issue("missing_integrity", label, "lockfile entry has no integrity hash or checksum",
                                 resolved=resolved))
        if resolved and _insecure(resolved):
            issues.append(_issue("insecure_url", label, f"resolved over plain HTTP: {resolved}"))

    if "__metadata:" in text:
        document = _miniyaml.load(text)
        for key, entry in document.items():
            if key == "__metadata" or not isinstance(entry, dict):
                continue
            resolution = str(entry.get("resolution") or key.split(",")[0])
            name, locator = _yarn_split(resolution)
            protocol = locator.split(":", 1)[0] if ":" in locator else ""
            source = "registry"
            resolved = None
            if protocol == "workspace":
                source = "workspace"
            elif protocol in ("file", "portal", "link"):
                source = "path"
                resolved = locator
            elif protocol in ("http", "https") and classify_source(locator) != "git":
                resolved = locator.split("#", 1)[0]
            elif protocol not in ("npm", "patch"):
                source = "git" if classify_source(locator) == "git" or "commit=" in locator else "registry"
                resolved = locator if source == "git" else None
            if protocol == "patch":
                notes.append(f"{name} is patched by the project (patch: protocol)")
            if source == "workspace":
                continue
            finish(name, str(entry.get("version")), resolved, entry.get("checksum"), source, locator)
        return {"format": "yarn.lock (berry)", "ecosystem": "npm", "packages": packages,
                "issues": issues, "notes": notes}

    current = None

    def flush():
        if not current:
            return
        name, spec = _yarn_split(current["specs"][0])
        resolved = current.get("resolved")
        source = classify_source(resolved or spec)
        if source == "url":
            source = "registry"
        integrity = current.get("integrity")
        finish(name, current.get("version"), resolved, integrity, source, spec)

    for line in text.splitlines():
        if not line.strip() or line.startswith("#"):
            continue
        if not line.startswith(" "):
            flush()
            current = {"specs": [part.strip() for part in line.rstrip(":").split(",")]}
            continue
        if current is None or line.startswith("    "):
            continue
        field, _, value = line.strip().partition(" ")
        if field in ("version", "resolved", "integrity"):
            current[field] = value.strip().strip('"')
    flush()
    return {"format": "yarn.lock v1", "ecosystem": "npm", "packages": packages, "issues": issues,
            "notes": notes}


# --------------------------------------------------------------------------- bun


def parse_bun_lock(path):
    if path.endswith(".lockb"):
        raise ValueError("bun.lockb is binary; migrate to the text bun.lock to audit it")
    text = _read_text(path)
    text = re.sub(r"^\s*//.*$", "", text, flags=re.M)
    text = re.sub(r",(\s*[}\]])", r"\1", text)
    data = json.loads(text)
    packages, issues = [], []
    prod, dev = set(), set()
    for workspace in (data.get("workspaces") or {}).values():
        prod |= set(workspace.get("dependencies") or {}) | set(workspace.get("optionalDependencies") or {})
        dev |= set(workspace.get("devDependencies") or {})
    for key, entry in (data.get("packages") or {}).items():
        if not isinstance(entry, list) or not entry:
            continue
        name, spec = _yarn_split(str(entry[0]))
        source = classify_source(spec)
        if source == "workspace":
            continue
        if source == "url":
            source = "registry"
        integrity = next((item for item in reversed(entry) if isinstance(item, str) and
                          re.match(r"^sha(1|256|384|512)-", item)), None)
        resolved = entry[1] if len(entry) > 1 and isinstance(entry[1], str) and entry[1] else None
        if source != "registry":
            resolved = spec
        direct = key == name and (name in prod or name in dev)
        package = _pkg(name, spec if source == "registry" else None, "npm", resolved=resolved,
                       integrity=integrity, source_type=source, direct=direct,
                       dev=(name in dev and name not in prod) if direct else None)
        packages.append(package)
        label = f"{name}@{spec}"
        if source in ("git", "path"):
            issues.append(_issue("non_registry_source", label, f"resolved from a {source} source: {spec}",
                                 source_type=source, pinned=source_is_pinned(spec)))
        elif not integrity:
            issues.append(_issue("missing_integrity", label, "lockfile entry has no integrity hash"))
    return {"format": f"bun.lock v{data.get('lockfileVersion')}", "ecosystem": "npm", "packages": packages,
            "issues": issues,
            "notes": ["bun.lock does not record install scripts; check trustedDependencies in package.json"]}


# ------------------------------------------------------------------------ Python


def pypi_name(name):
    return re.sub(r"[-_.]+", "-", str(name)).lower()


def _load_toml(path):
    if tomllib is None:
        raise ValueError("parsing this lockfile needs Python 3.11+ (tomllib)")
    with open(path, "rb") as handle:
        return tomllib.load(handle)


def _is_sdist(filename):
    return str(filename).endswith((".tar.gz", ".zip", ".tar.bz2", ".tgz"))


def parse_uv_lock(path):
    data = _load_toml(path)
    packages, issues, notes = [], [], []
    direct, direct_dev = set(), set()
    entries = data.get("package") or []
    for entry in entries:
        source = entry.get("source") or {}
        if any(kind in source for kind in ("editable", "virtual")):
            direct |= {pypi_name(dep.get("name")) for dep in entry.get("dependencies") or []}
            for group in (entry.get("dev-dependencies") or {}).values():
                direct_dev |= {pypi_name(dep.get("name")) for dep in group}
            for group in (entry.get("optional-dependencies") or {}).values():
                direct |= {pypi_name(dep.get("name")) for dep in group}
    for entry in entries:
        source = entry.get("source") or {}
        name = pypi_name(entry.get("name"))
        version = entry.get("version")
        if any(kind in source for kind in ("editable", "virtual")):
            continue
        wheels = entry.get("wheels") or []
        sdist = entry.get("sdist") or {}
        hashes = [item.get("hash") for item in wheels if item.get("hash")]
        if sdist.get("hash"):
            hashes.append(sdist["hash"])
        source_type, resolved = "registry", source.get("registry")
        if "git" in source:
            source_type, resolved = "git", source["git"]
        elif "url" in source:
            source_type, resolved = "url", source["url"]
        elif "path" in source or "directory" in source:
            source_type, resolved = "path", source.get("path") or source.get("directory")
        is_direct = name in direct or name in direct_dev
        package = _pkg(
            name, version, "PyPI", resolved=resolved, integrity=hashes[0] if hashes else None,
            source_type=source_type, direct=is_direct,
            dev=(name in direct_dev and name not in direct) if is_direct else None,
            has_install_script=bool(sdist) and not wheels if source_type == "registry" else None,
        )
        packages.append(package)
        label = f"{name}=={version}"
        if source_type != "registry":
            issues.append(_issue("non_registry_source", label, f"resolved from a {source_type} source: {resolved}",
                                 source_type=source_type, pinned=source_is_pinned(resolved)))
        elif not hashes:
            issues.append(_issue("missing_integrity", label, "no wheel or sdist hash recorded"))
        if package["has_install_script"]:
            package["install_note"] = "sdist only: installing builds it, which runs the package's build backend"
    return {"format": f"uv.lock v{data.get('version')}", "ecosystem": "PyPI", "packages": packages,
            "issues": issues, "notes": notes}


def parse_poetry_lock(path):
    data = _load_toml(path)
    packages, issues = [], []
    legacy_files = (data.get("metadata") or {}).get("files") or {}
    for entry in data.get("package") or []:
        name = pypi_name(entry.get("name"))
        version = entry.get("version")
        files = entry.get("files") or legacy_files.get(entry.get("name")) or []
        hashes = [item.get("hash") for item in files if isinstance(item, dict) and item.get("hash")]
        filenames = [item.get("file") for item in files if isinstance(item, dict)]
        source = entry.get("source") or {}
        kind = source.get("type") or ("git" if entry.get("git") else None)
        source_type, resolved = "registry", source.get("url")
        if kind == "git":
            reference = source.get("resolved_reference") or entry.get("revision") or ""
            source_type, resolved = "git", f"{source.get('url') or entry.get('git')}#{reference}"
        elif kind in ("url",):
            source_type = "url"
        elif kind in ("directory", "file"):
            source_type = "path"
        groups = entry.get("groups")
        category = entry.get("category")
        dev = None
        if groups:
            dev = not any(group in ("main", "default") for group in groups)
        elif category:
            dev = category != "main"
        package = _pkg(
            name, version, "PyPI", resolved=resolved, integrity=hashes[0] if hashes else None,
            source_type=source_type, dev=dev, optional=bool(entry.get("optional")),
            has_install_script=(bool(filenames) and all(_is_sdist(f) for f in filenames))
            if source_type == "registry" else None,
        )
        packages.append(package)
        label = f"{name}=={version}"
        if source_type != "registry":
            issues.append(_issue("non_registry_source", label, f"resolved from a {source_type} source: {resolved}",
                                 source_type=source_type, pinned=source_is_pinned(resolved)))
        elif not hashes:
            issues.append(_issue("missing_integrity", label, "no file hashes recorded"))
    lock_format = "pdm.lock" if path.endswith("pdm.lock") else "poetry.lock"
    return {"format": lock_format, "ecosystem": "PyPI", "packages": packages, "issues": issues,
            "notes": ["direct vs transitive is not recorded here; read pyproject.toml for direct dependencies"]}


def parse_pipfile_lock(path):
    data = _read_json(path)
    packages, issues, notes = [], [], []
    for source in (data.get("_meta") or {}).get("sources") or []:
        notes.append(f"index: {source.get('url')}")
    for section, dev in (("default", False), ("develop", True)):
        for raw_name, entry in (data.get(section) or {}).items():
            name = pypi_name(raw_name)
            version = str(entry.get("version") or "").lstrip("=") or None
            hashes = entry.get("hashes") or []
            source_type, resolved = "registry", None
            if entry.get("git"):
                source_type, resolved = "git", f"{entry['git']}#{entry.get('ref', '')}"
            elif entry.get("file") or entry.get("path"):
                location = entry.get("file") or entry.get("path")
                source_type = "url" if str(location).startswith("http") else "path"
                resolved = location
            packages.append(_pkg(name, version, "PyPI", resolved=resolved,
                                 integrity=hashes[0] if hashes else None, source_type=source_type, dev=dev))
            label = f"{name}=={version}" if version else name
            if source_type != "registry":
                issues.append(_issue("non_registry_source", label,
                                     f"resolved from a {source_type} source: {resolved}",
                                     source_type=source_type, pinned=source_is_pinned(resolved)))
            elif not hashes:
                issues.append(_issue("missing_integrity", label, "no hashes recorded"))
    return {"format": "Pipfile.lock", "ecosystem": "PyPI", "packages": packages, "issues": issues, "notes": notes}


_REQ_PIN = re.compile(r"^([A-Za-z0-9][A-Za-z0-9._-]*)(\[[^\]]*\])?\s*===?\s*([^\s;#]+)")
_REQ_NAME = re.compile(r"^([A-Za-z0-9][A-Za-z0-9._-]*)")


def parse_requirements(path):
    text = _read_text(path).replace("\\\n", " ")
    packages, issues, notes = [], [], []
    base = os.path.basename(path).lower()
    dev = True if re.search(r"dev|test|lint|docs|ci", base) else None
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        hashes = re.findall(r"--hash[= ]([a-z0-9]+:[0-9a-f]+)", line)
        body = re.sub(r"\s+--hash[= ]\S+", "", line)
        body = re.sub(r"\s+#.*$", "", body).strip()
        if body.startswith(("--index-url", "-i ", "--extra-index-url", "--find-links", "-f ", "--trusted-host")):
            option, _, value = body.partition(" ")
            if "=" in option:
                option, _, value = option.partition("=")
            kind = {"--extra-index-url": "extra_index_url", "--trusted-host": "trusted_host"}.get(option)
            notes.append(f"{option} {value}".strip())
            if kind == "extra_index_url":
                issues.append(_issue(kind, None, f"{option} {value}: a second index enables dependency confusion "
                                     "unless every private name is pinned to its index"))
            elif kind == "trusted_host":
                issues.append(_issue(kind, None, f"--trusted-host {value}: TLS verification is disabled for this host"))
            continue
        if body.startswith(("-r ", "--requirement", "-c ", "--constraint")):
            notes.append(f"includes {body.split(None, 1)[-1]}")
            continue
        if body.startswith("-") and not body.startswith(("-e ", "--editable")):
            continue
        marker_free = body.split(";", 1)[0].strip()
        if marker_free.startswith(("-e ", "--editable")) or "://" in marker_free or " @ " in marker_free:
            target = marker_free.split(" @ ", 1)[-1].replace("-e ", "").replace("--editable ", "").strip()
            name_match = _REQ_NAME.match(marker_free) if " @ " in marker_free else None
            egg = re.search(r"[#&]egg=([A-Za-z0-9._-]+)", target)
            fallback = os.path.basename(target.split("#", 1)[0].split("@", 1)[0].rstrip("/")) or target
            name = pypi_name(name_match.group(1) if name_match else (egg.group(1) if egg else fallback))
            source_type = classify_source(target)
            source_type = "path" if source_type == "registry" else source_type
            packages.append(_pkg(name, None, "PyPI", resolved=target, source_type=source_type, dev=dev,
                                 integrity=hashes[0] if hashes else None))
            issues.append(_issue("non_registry_source", name, f"installed from a {source_type} source: {target}",
                                 source_type=source_type, pinned=source_is_pinned(target)))
            continue
        pin = _REQ_PIN.match(marker_free)
        if pin:
            packages.append(_pkg(pypi_name(pin.group(1)), pin.group(3), "PyPI", dev=dev,
                                 integrity=hashes[0] if hashes else None))
            continue
        name_match = _REQ_NAME.match(marker_free)
        if name_match:
            name = pypi_name(name_match.group(1))
            packages.append(_pkg(name, None, "PyPI", dev=dev))
            issues.append(_issue("unpinned_requirement", name,
                                 f"not pinned to an exact version: {marker_free}"))
    pinned = [package for package in packages if package["version"] and package["source_type"] == "registry"]
    unhashed = [package for package in pinned if not package["integrity"]]
    if unhashed:
        names = ", ".join(package["name"] for package in unhashed[:10])
        issues.append(_issue(
            "missing_integrity", None,
            f"{len(unhashed)} of {len(pinned)} pinned requirements have no --hash "
            f"(pip cannot verify what it downloads): {names}{' …' if len(unhashed) > 10 else ''}",
            count=len(unhashed)))
    return {"format": "requirements.txt", "ecosystem": "PyPI", "packages": packages, "issues": issues,
            "notes": notes}


# ---------------------------------------------------------------------------- Go


def parse_go_sum(path):
    directory = os.path.dirname(path)
    sums = {}
    for line in _read_text(path).splitlines():
        parts = line.split()
        if len(parts) == 3 and not parts[1].endswith("/go.mod"):
            sums[(parts[0], parts[1])] = parts[2]
    packages, issues, notes, unhashed = [], [], [], []
    mod_path = os.path.join(directory, "go.mod")
    mod_text = _read_text(mod_path) if os.path.isfile(mod_path) else ""
    go_version = re.search(r"^go\s+(\d+)\.(\d+)", mod_text, flags=re.M)
    if go_version and (int(go_version.group(1)), int(go_version.group(2))) < (1, 17):
        notes.append("go.mod predates Go 1.17, so indirect requirements may be incomplete; "
                     "`go list -m all` gives the full build list")
    in_block = None
    for raw in mod_text.splitlines():
        line = raw.strip()
        if in_block:
            if line == ")":
                in_block = None
                continue
            statement = f"{in_block} {line}"
        else:
            opener = re.match(r"^(require|replace|exclude|retract)\s*\($", line)
            if opener:
                in_block = opener.group(1)
                continue
            statement = line
        if statement.startswith("require "):
            match = re.match(r"^require\s+(\S+)\s+(\S+)(\s*//\s*indirect)?", statement)
            if not match:
                continue
            module, version = match.group(1), match.group(2)
            integrity = sums.get((module, version))
            packages.append(_pkg(module, version, "Go", integrity=integrity, direct=not match.group(3),
                                 has_install_script=False))
            if not integrity:
                unhashed.append(f"{module}@{version}")
        elif statement.startswith("replace "):
            match = re.match(r"^replace\s+(\S+)(?:\s+\S+)?\s+=>\s+(\S+)(?:\s+(\S+))?", statement)
            if not match:
                continue
            module, target, target_version = match.groups()
            if target.startswith((".", "/")):
                issues.append(_issue("non_registry_source", module,
                                     f"replaced with the local path {target}", source_type="path", pinned=False))
            else:
                issues.append(_issue("non_registry_source", module,
                                     f"replaced with {target} {target_version or ''}".strip(),
                                     source_type="replace", pinned=bool(target_version)))
    if unhashed:
        # Not an integrity gap by itself: Go refuses to build a package whose module zip hash is
        # missing, so these are modules needed only for the module graph, or go.sum is stale.
        notes.append(f"{len(unhashed)} required module(s) have no zip hash in go.sum (graph-only, or stale go.sum): "
                     + ", ".join(unhashed[:8]) + (" …" if len(unhashed) > 8 else ""))
    notes.append("Go runs no code at module download time; cgo, go:generate and init() run at build or run time")
    return {"format": "go.mod + go.sum", "ecosystem": "Go", "packages": packages, "issues": issues,
            "notes": notes}


# ------------------------------------------------------------------------- Cargo


def _cargo_entries(path):
    if tomllib is not None:
        return _load_toml(path).get("package") or []
    entries = []
    for block in _read_text(path).split("[[package]]")[1:]:
        entry = {}
        for field in ("name", "version", "source", "checksum"):
            match = re.search(rf'^{field}\s*=\s*"([^"]*)"', block, flags=re.M)
            if match:
                entry[field] = match.group(1)
        dependencies = re.search(r"^dependencies\s*=\s*\[(.*?)\]", block, flags=re.M | re.S)
        if dependencies:
            entry["dependencies"] = re.findall(r'"([^"]+)"', dependencies.group(1))
        entries.append(entry)
    return entries


def parse_cargo_lock(path):
    entries = _cargo_entries(path)
    packages, issues = [], []
    direct = set()
    for entry in entries:
        if not entry.get("source"):
            direct |= {str(dep).split(" ")[0] for dep in entry.get("dependencies") or []}
    for entry in entries:
        source = entry.get("source")
        if not source:
            continue  # a workspace member or path dependency of the project itself
        name, version = entry.get("name"), entry.get("version")
        kind, _, location = source.partition("+")
        source_type = "git" if kind == "git" else "registry"
        package = _pkg(name, version, "crates.io", resolved=location, integrity=entry.get("checksum"),
                       source_type=source_type, direct=name in direct)
        packages.append(package)
        label = f"{name}@{version}"
        if source_type == "git":
            issues.append(_issue("non_registry_source", label, f"resolved from git: {location}",
                                 source_type="git", pinned=source_is_pinned(location)))
        elif not entry.get("checksum"):
            issues.append(_issue("missing_integrity", label, "registry package has no checksum"))
    return {"format": "Cargo.lock", "ecosystem": "crates.io", "packages": packages, "issues": issues,
            "notes": ["Cargo.lock does not mark build scripts, proc-macros or dev-only crates; "
                      "inspect crates with install_scripts.py --dir"]}


# ------------------------------------------------------------ registry policy


_NPMRC_SECRET = re.compile(r"(_authToken|_auth|_password|:username|:email|npm_token)", re.I)


def read_registry_config(project_dir):
    """Read which registries a project is configured to use, without printing secrets.

    Returns {"hosts": set, "scopes": {scope: host}, "credentials": [...], "files": [...]}.
    Credentials are reported by file, line and key only. Values are never returned.
    """
    hosts, scopes, credentials, files = set(), {}, [], []
    npmrc = os.path.join(project_dir, ".npmrc")
    if os.path.isfile(npmrc):
        files.append(npmrc)
        for number, raw in enumerate(_read_text(npmrc).splitlines(), start=1):
            line = raw.strip()
            if not line or line.startswith(("#", ";")) or "=" not in line:
                continue
            key, _, value = line.partition("=")
            key, value = key.strip(), value.strip().strip("\"'")
            if _NPMRC_SECRET.search(key):
                if re.search(r"_authToken|_auth$|_password", key, re.I):
                    credentials.append({
                        "file": npmrc, "line": number, "key": re.sub(r"^//[^:]+/:", "//<host>/:", key),
                        "literal": not value.startswith("${"),
                    })
                continue
            if key == "registry":
                hosts.add(_host(value))
            elif key.endswith(":registry"):
                scopes[key[: -len(":registry")]] = _host(value)
                hosts.add(_host(value))
    yarnrc = os.path.join(project_dir, ".yarnrc.yml")
    if os.path.isfile(yarnrc):
        files.append(yarnrc)
        config = _miniyaml.load(_read_text(yarnrc))
        if isinstance(config, dict):
            if config.get("npmRegistryServer"):
                hosts.add(_host(config["npmRegistryServer"]))
            for scope, settings in (config.get("npmScopes") or {}).items():
                if isinstance(settings, dict):
                    if settings.get("npmRegistryServer"):
                        scopes[f"@{scope}"] = _host(settings["npmRegistryServer"])
                        hosts.add(_host(settings["npmRegistryServer"]))
                    if settings.get("npmAuthToken") or settings.get("npmAuthIdent"):
                        credentials.append({"file": yarnrc, "line": None, "key": f"npmScopes.{scope}.npmAuthToken",
                                            "literal": not str(settings.get("npmAuthToken", "")).startswith("${")})
            if config.get("npmAuthToken") or config.get("npmAuthIdent"):
                credentials.append({"file": yarnrc, "line": None, "key": "npmAuthToken",
                                    "literal": not str(config.get("npmAuthToken", "")).startswith("${")})
    hosts.discard("")
    return {"hosts": hosts, "scopes": scopes, "credentials": credentials, "files": files}


def _host(url):
    match = re.match(r"^[a-z+]+://([^/:@]+@)?([^/:]+)", str(url).strip(), flags=re.I)
    return match.group(2).lower() if match else ""


def apply_registry_policy(result, default_hosts, config=None, extra_hosts=()):
    """Add issues for packages resolved from hosts the project is not configured to use."""
    config = config or {"hosts": set(), "scopes": {}}
    allowed = set(default_hosts) | set(config["hosts"]) | {host.lower() for host in extra_hosts}
    for package in result["packages"]:
        resolved = package.get("resolved")
        if package["source_type"] not in ("registry", "url") or not resolved:
            continue
        if not str(resolved).startswith(("http://", "https://")):
            continue
        host = _host(resolved)
        label = f"{package['name']}@{package['version']}"
        if host and host not in allowed:
            result["issues"].append(_issue(
                "unexpected_registry", label,
                f"resolved from {host}, which is not the default registry or one configured for this project",
                resolved=resolved, host=host))
        scope = package["name"].split("/")[0] if package["name"].startswith("@") else None
        expected = config["scopes"].get(scope) if scope else None
        if expected and host and host != expected:
            result["issues"].append(_issue(
                "scope_registry_mismatch", label,
                f"{scope} is pinned to {expected} but this entry was resolved from {host} "
                "(possible dependency confusion)", resolved=resolved, host=host))
    return result
