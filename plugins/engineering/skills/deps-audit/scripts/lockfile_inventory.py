#!/usr/bin/env python3
"""Inventory resolved dependencies from lockfiles and report source-integrity issues.

Read-only. Parses lockfiles as data; runs no package manager and no project code.
The only subprocess is `git` (ls-files / check-ignore) to see whether a lockfile
is committed.

    python3 -I lockfile_inventory.py --root . --out "$WORK/inventory.json"
    python3 -I lockfile_inventory.py --lockfile package-lock.json --full

stdout is a compact summary (counts, check F issues grouped by kind). The full
package list goes to --out, which must be outside the repository, or to stdout
with --full.
"""

import argparse
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import _common  # noqa: E402
import _lockfiles  # noqa: E402

JS_LOCKS = ("package-lock.json", "npm-shrinkwrap.json", "pnpm-lock.yaml", "yarn.lock", "bun.lock", "bun.lockb")
PY_LOCKS = ("uv.lock", "poetry.lock", "pdm.lock", "Pipfile.lock")
EXAMPLES_PER_KIND = 15


def git_state(path):
    """Return 'tracked', 'untracked', 'ignored', or None when git cannot tell."""
    directory = os.path.dirname(os.path.abspath(path))
    name = os.path.basename(path)
    try:
        tracked = subprocess.run(
            ["git", "-C", directory, "ls-files", "--error-unmatch", name],
            capture_output=True, timeout=20,
        )
        if tracked.returncode == 0:
            return "tracked"
        ignored = subprocess.run(
            ["git", "-C", directory, "check-ignore", "-q", name], capture_output=True, timeout=20,
        )
        if ignored.returncode == 0:
            return "ignored"
        if ignored.returncode == 1:
            return "untracked"
    except (OSError, subprocess.SubprocessError):
        return None
    return None


def has_lock_upwards(directory, root, names, predicate=None):
    current = os.path.abspath(directory)
    root = os.path.abspath(root)
    while True:
        try:
            entries = os.listdir(current)
        except OSError:
            entries = []
        if any(name in entries for name in names):
            return True
        if predicate and any(predicate(name) for name in entries):
            return True
        if current == root or os.path.dirname(current) == current:
            return False
        current = os.path.dirname(current)


def manifests_without_lockfile(root):
    missing = []
    for current, dirs, files in os.walk(root):
        dirs[:] = sorted(d for d in dirs if d not in _lockfiles.SKIP_DIRS)
        if "package.json" in files:
            try:
                with open(os.path.join(current, "package.json"), "r", encoding="utf-8") as handle:
                    manifest = json.load(handle)
            except (OSError, ValueError):
                manifest = {}
            has_deps = any(manifest.get(key) for key in
                           ("dependencies", "devDependencies", "optionalDependencies"))
            if has_deps and not has_lock_upwards(current, root, JS_LOCKS):
                missing.append(os.path.join(current, "package.json"))
        if "pyproject.toml" in files or "Pipfile" in files or "requirements.in" in files:
            name = next(n for n in ("pyproject.toml", "Pipfile", "requirements.in") if n in files)
            if not has_lock_upwards(current, root, PY_LOCKS,
                                    lambda n: bool(_lockfiles.REQUIREMENTS_RE.match(n)) and n.endswith(".txt")):
                missing.append(os.path.join(current, name))
        if "go.mod" in files and "go.sum" not in files:
            try:
                with open(os.path.join(current, "go.mod"), "r", encoding="utf-8") as handle:
                    if "require" in handle.read():
                        missing.append(os.path.join(current, "go.mod"))
            except OSError:
                pass
        if "Cargo.toml" in files and not has_lock_upwards(current, root, ("Cargo.lock",)):
            missing.append(os.path.join(current, "Cargo.toml"))
    return missing


def summarize(result, full):
    packages = result["packages"]
    by_kind = {}
    for issue in result["issues"]:
        bucket = by_kind.setdefault(issue["kind"], {"count": 0, "examples": []})
        bucket["count"] += 1
        if len(bucket["examples"]) < EXAMPLES_PER_KIND:
            bucket["examples"].append({key: value for key, value in issue.items() if key not in ("check", "kind")})
    by_source = {}
    for package in packages:
        by_source[package["source_type"]] = by_source.get(package["source_type"], 0) + 1
    known_scripts = [p for p in packages if p["has_install_script"] is not None]
    summary = {
        "path": result["path"],
        "format": result["format"],
        "ecosystem": result["ecosystem"],
        "git": result.get("git"),
        "package_count": len(packages),
        "direct_count": sum(1 for p in packages if p["direct"]),
        "dev_only_count": sum(1 for p in packages if p["dev"]),
        "by_source": by_source,
        "install_scripts_recorded": bool(known_scripts),
        "install_script_packages": sorted(
            {f"{p['name']}@{p['version']}" for p in packages if p["has_install_script"]}),
        "issues_by_kind": by_kind,
        "notes": result["notes"],
    }
    if full:
        summary["packages"] = packages
        summary["issues"] = result["issues"]
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--root", default=".", help="project directory to search for lockfiles")
    parser.add_argument("--lockfile", action="append", default=[], help="parse this lockfile (repeatable)")
    parser.add_argument("--prod-only", action="store_true", help="drop packages known to be dev-only")
    parser.add_argument("--allow-registry", action="append", default=[], metavar="HOST",
                        help="additional registry host to treat as expected (repeatable)")
    parser.add_argument("--out", help="write the full inventory JSON here (must be outside the repo)")
    parser.add_argument("--full", action="store_true", help="print full package lists to stdout")
    args = parser.parse_args()

    root = os.path.abspath(args.root)
    paths = [os.path.abspath(path) for path in args.lockfile] or _lockfiles.find_lockfiles(root)
    full_results, summaries, unsupported = [], [], []
    registry_configs = {}

    for path in paths:
        if not os.path.isfile(path):
            unsupported.append({"path": path, "reason": "file not found"})
            continue
        try:
            result = _lockfiles.parse_lockfile(path)
        except (ValueError, OSError, KeyError, TypeError) as error:
            unsupported.append({"path": path, "reason": f"not parsed: {error}"})
            continue
        directory = os.path.dirname(path)
        config = registry_configs.get(directory)
        if config is None:
            config = _lockfiles.read_registry_config(directory)
            if directory != root:
                parent = _lockfiles.read_registry_config(root)
                config["hosts"] |= parent["hosts"]
                config["scopes"] = {**parent["scopes"], **config["scopes"]}
                config["credentials"] += parent["credentials"]
                config["files"] += [f for f in parent["files"] if f not in config["files"]]
            registry_configs[directory] = config
        _lockfiles.apply_registry_policy(
            result, _common.DEFAULT_REGISTRY_HOSTS.get(result["ecosystem"], set()), config, args.allow_registry)
        if args.prod_only:
            result["packages"] = [p for p in result["packages"] if p["dev"] is not True]
        result["git"] = git_state(path)
        if result["git"] in ("untracked", "ignored"):
            result["issues"].append({
                "check": "F", "kind": f"lockfile_{result['git']}", "package": None,
                "detail": f"{os.path.relpath(path, root)} exists but is {result['git']} in git, "
                          "so installs elsewhere are not reproducible",
            })
        full_results.append(result)
        summaries.append(summarize(result, args.full))

    credentials, config_files, hosts, scopes = [], [], set(), {}
    for config in registry_configs.values():
        for credential in config["credentials"]:
            if credential not in credentials:
                credentials.append(credential)
        config_files += [f for f in config["files"] if f not in config_files]
        hosts |= config["hosts"]
        scopes.update(config["scopes"])

    payload = {
        "status": "ok" if summaries else "not_checked",
        "root": root,
        "git_root": _common.git_root(root),
        "lockfiles": summaries,
        "manifests_without_lockfile": [] if args.lockfile else manifests_without_lockfile(root),
        "registry_config": {
            "files": config_files,
            "configured_hosts": sorted(hosts),
            "scoped_registries": scopes,
            # Values are never read into this output; only where a credential sits.
            "credentials_present": credentials,
        },
        "unsupported": unsupported,
    }
    if not summaries:
        payload["reason"] = "no supported lockfile found"
    if args.out:
        full = dict(payload)
        full["lockfiles"] = [summarize(result, True) for result in full_results]
        _common.emit(full, args.out)
        payload["full_inventory"] = os.path.abspath(args.out)
    _common.emit(payload)
    sys.exit(_common.EXIT_OK if summaries else _common.EXIT_NOT_CHECKED)


if __name__ == "__main__":
    main()
