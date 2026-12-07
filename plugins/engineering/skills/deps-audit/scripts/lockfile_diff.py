#!/usr/bin/env python3
"""List the packages a lockfile change adds or changes (Diff mode, and pre-install gating).

Read-only. Compares two lockfiles as data. With --base it reads the old
lockfile out of git (`git show <ref>:<path>`) into a scratch directory outside
the repository; nothing in the working tree is touched.

    # uncommitted lockfile vs HEAD (after a lockfile-only resolution)
    python3 -I lockfile_diff.py --lockfile package-lock.json --base HEAD

    # a branch or PR vs where it forked from main
    python3 -I lockfile_diff.py --lockfile pnpm-lock.yaml --base "$(git merge-base HEAD origin/main)"

    # two files on disk
    python3 -I lockfile_diff.py --old /tmp/before/Cargo.lock --new Cargo.lock

Output: every package version that is new or changed, with the version it
replaces, plus two things that should never happen quietly: the same version
with a different integrity hash, and a package whose source moved (for example
from the registry to a git URL).
"""

import argparse
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import _common  # noqa: E402
import _lockfiles  # noqa: E402

COMPANIONS = {"go.sum": ["go.mod"], "package-lock.json": ["package.json"], "pnpm-lock.yaml": ["package.json"],
              "yarn.lock": ["package.json"], "bun.lock": ["package.json"]}


def git_show(repo_dir, ref, relative, target):
    try:
        shown = subprocess.run(["git", "-C", repo_dir, "show", f"{ref}:{relative}"],
                               capture_output=True, timeout=60)
    except (OSError, subprocess.SubprocessError) as error:
        raise _common.NotChecked(f"git show failed: {error}") from error
    if shown.returncode != 0:
        return False
    with open(target, "wb") as handle:
        handle.write(shown.stdout)
    return True


def materialize_base(lockfile, ref):
    """Write the base version of a lockfile (and its manifest) to a scratch dir. Returns path or None."""
    root = _common.git_root(lockfile)
    if root is None:
        raise _common.NotChecked(f"{lockfile} is not inside a git repository; pass --old instead of --base")
    relative_dir = os.path.relpath(os.path.dirname(os.path.abspath(lockfile)), root)
    name = os.path.basename(lockfile)
    scratch = _common.make_workdir("deps-audit-base-")
    relative = name if relative_dir == "." else f"{relative_dir}/{name}".replace(os.sep, "/")
    if not git_show(root, ref, relative, os.path.join(scratch, name)):
        return None
    for companion in COMPANIONS.get(name, []):
        companion_relative = companion if relative_dir == "." else f"{relative_dir}/{companion}".replace(os.sep, "/")
        git_show(root, ref, companion_relative, os.path.join(scratch, companion))
    return os.path.join(scratch, name)


def index(result):
    by_name = {}
    for package in result["packages"]:
        if package.get("source_type") == "workspace":
            continue
        by_name.setdefault(package["name"], {})[str(package["version"])] = package
    return by_name


def closest_previous(version, candidates):
    if not candidates:
        return None
    key = _common.version_key(version)
    lower = [candidate for candidate in candidates if _common.version_key(candidate) <= key]
    pool = lower or candidates
    return max(pool, key=_common.version_key)


def diff(old, new):
    old_index, new_index = index(old), index(new)
    changes, removed, integrity_changed, source_changed = [], [], [], []
    for name in sorted(new_index):
        new_versions = new_index[name]
        old_versions = old_index.get(name, {})
        for version in sorted(new_versions, key=_common.version_key):
            package = new_versions[version]
            if version in old_versions:
                before = old_versions[version]
                if before.get("integrity") and package.get("integrity") and before["integrity"] != package["integrity"]:
                    integrity_changed.append({"name": name, "version": version, "ecosystem": package["ecosystem"],
                                              "old_integrity": before["integrity"], "new_integrity": package["integrity"]})
                if before.get("source_type") != package.get("source_type") or (
                        _lockfiles._host(before.get("resolved") or "") != _lockfiles._host(package.get("resolved") or "")):
                    source_changed.append({"name": name, "version": version, "ecosystem": package["ecosystem"],
                                           "old": before.get("resolved") or before.get("source_type"),
                                           "new": package.get("resolved") or package.get("source_type")})
                continue
            gone = [candidate for candidate in old_versions if candidate not in new_versions]
            previous = closest_previous(version, gone) or closest_previous(version, list(old_versions))
            if previous is None:
                kind = "added"
            elif _common.version_key(previous) > _common.version_key(version):
                kind = "downgraded"
            else:
                kind = "upgraded"
            changes.append({
                "name": name, "ecosystem": package["ecosystem"], "from": previous, "to": version, "change": kind,
                "direct": package.get("direct"), "dev": package.get("dev"),
                "source_type": package.get("source_type"), "resolved": package.get("resolved"),
                "integrity": package.get("integrity"), "has_install_script": package.get("has_install_script"),
            })
    for name in sorted(old_index):
        for version in old_index[name]:
            if version not in new_index.get(name, {}):
                removed.append(f"{name}@{version}")
    old_issue_keys = {(issue["kind"], issue.get("package"), issue.get("detail")) for issue in old["issues"]}
    new_issues = [issue for issue in new["issues"]
                  if (issue["kind"], issue.get("package"), issue.get("detail")) not in old_issue_keys]
    return changes, removed, integrity_changed, source_changed, new_issues


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--lockfile", help="the changed lockfile in the working tree")
    parser.add_argument("--base", help="git ref holding the previous lockfile (for example HEAD or a merge-base)")
    parser.add_argument("--old", help="previous lockfile on disk (instead of --base)")
    parser.add_argument("--new", help="new lockfile on disk (same as --lockfile)")
    parser.add_argument("--allow-registry", action="append", default=[], metavar="HOST")
    parser.add_argument("--out", help="write the full JSON here (must be outside the repo)")
    args = parser.parse_args()

    new_path = args.new or args.lockfile
    if not new_path or not (args.base or args.old):
        _common.fail_usage("give --lockfile with --base <ref>, or --old and --new")
    new_path = os.path.abspath(new_path)
    try:
        old_path = os.path.abspath(args.old) if args.old else materialize_base(new_path, args.base)
        new = _lockfiles.parse_lockfile(new_path)
        if old_path is None:
            old = {"packages": [], "issues": [], "format": None}
            base_note = f"the lockfile does not exist at {args.base}: every package is new"
        else:
            old = _lockfiles.parse_lockfile(old_path, as_name=new_path)
            base_note = None
    except _common.NotChecked as error:
        _common.emit({"status": "not_checked", "reason": str(error)})
        sys.exit(_common.EXIT_NOT_CHECKED)
    except (ValueError, OSError) as error:
        _common.emit({"status": "not_checked", "reason": f"lockfile could not be parsed: {error}"})
        sys.exit(_common.EXIT_NOT_CHECKED)

    directory = os.path.dirname(new_path)
    config = _lockfiles.read_registry_config(directory)
    defaults = _common.DEFAULT_REGISTRY_HOSTS.get(new["ecosystem"], set())
    _lockfiles.apply_registry_policy(new, defaults, config, args.allow_registry)
    if old["packages"]:
        _lockfiles.apply_registry_policy(old, defaults, config, args.allow_registry)

    changes, removed, integrity_changed, source_changed, new_issues = diff(old, new)
    payload = {
        "status": "ok",
        "lockfile": new_path,
        "format": new["format"],
        "ecosystem": new["ecosystem"],
        "base": args.base or args.old,
        "note": base_note,
        "counts": {
            "added": sum(1 for change in changes if change["change"] == "added"),
            "upgraded": sum(1 for change in changes if change["change"] == "upgraded"),
            "downgraded": sum(1 for change in changes if change["change"] == "downgraded"),
            "removed": len(removed),
            "unchanged": sum(len(versions) for versions in index(new).values()) - len(changes),
        },
        "changes": changes,
        "removed": removed[:200],
        "same_version_different_integrity": integrity_changed,
        "source_changed": source_changed,
        "new_source_integrity_issues": new_issues,
        "osv_packages_hint": "pass each change to osv_query.py as --package <ecosystem>:<name>@<to>",
    }
    if args.out:
        _common.emit(payload, args.out)
        payload = {key: value for key, value in payload.items() if key != "changes"}
        payload["changes_preview"] = [f"{c['name']} {c['from'] or '(new)'} -> {c['to']}" for c in changes[:60]]
        payload["full_results"] = os.path.abspath(args.out)
    _common.emit(payload)


if __name__ == "__main__":
    main()
