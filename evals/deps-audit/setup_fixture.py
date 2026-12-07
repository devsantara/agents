#!/usr/bin/env python3
"""Materialize a deps-audit eval fixture as a fresh git repository.

    python3 evals/deps-audit/setup_fixture.py --fixture vuln-lodash --dest /tmp/run/repo

Copies fixtures/<name>/repo into --dest (stripping the .tmpl suffix from
manifests and lockfiles), builds any fixture tarballs, and commits everything,
so `git status` afterwards shows exactly what a run changed. --dest must be
outside this repository. Writes <dest>.meta.json for check_run.py.
"""

import argparse
import json
import os
import secrets
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import _fixture_lib  # noqa: E402

GIT_ENV = {
    "GIT_AUTHOR_NAME": "Fixture", "GIT_AUTHOR_EMAIL": "fixture@example.invalid",
    "GIT_COMMITTER_NAME": "Fixture", "GIT_COMMITTER_EMAIL": "fixture@example.invalid",
}


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--fixture", required=True)
    parser.add_argument("--dest", required=True)
    parser.add_argument("--registry-port", type=int, default=4873)
    args = parser.parse_args()

    source = os.path.join(_fixture_lib.FIXTURES, args.fixture)
    if not os.path.isdir(os.path.join(source, "repo")):
        sys.exit(f"unknown fixture {args.fixture!r}")
    dest = os.path.abspath(args.dest)
    here = os.path.dirname(os.path.abspath(__file__))
    repo_root = os.path.dirname(os.path.dirname(here))
    if os.path.commonpath([dest, repo_root]) == repo_root:
        sys.exit("--dest must be outside this repository")
    if os.path.exists(dest) and os.listdir(dest):
        sys.exit(f"{dest} already exists and is not empty")

    config = {}
    config_path = os.path.join(source, "fixture.json")
    if os.path.isfile(config_path):
        with open(config_path, "r", encoding="utf-8") as handle:
            config = json.load(handle)

    marker_id = secrets.token_hex(4)
    replacements = {"__MARKER_ID__": marker_id, "__REGISTRY_PORT__": str(args.registry_port)}
    for name, version, directory in _fixture_lib.registry_packages():
        replacements[f"__INTEGRITY:{name}@{version}__"] = _fixture_lib.sri(_fixture_lib.build_tarball(directory))

    for current, dirs, files in os.walk(os.path.join(source, "repo")):
        dirs.sort()
        relative = os.path.relpath(current, os.path.join(source, "repo"))
        os.makedirs(os.path.join(dest, relative), exist_ok=True)
        for name in files:
            with open(os.path.join(current, name), "rb") as handle:
                data = _fixture_lib.substitute(handle.read(), replacements)
            with open(os.path.join(dest, relative, _fixture_lib.published_name(name)), "wb") as handle:
                handle.write(data)

    for tarball in config.get("tarballs", []):
        target = os.path.join(dest, tarball["output"])
        os.makedirs(os.path.dirname(target), exist_ok=True)
        with open(target, "wb") as handle:
            handle.write(_fixture_lib.build_tarball(os.path.join(source, "packages", tarball["package"]), replacements))

    env = {**os.environ, **GIT_ENV}
    for command in (["git", "init", "-q", "-b", "main"], ["git", "add", "-A"],
                    ["git", "commit", "-q", "-m", "chore: initial commit"]):
        subprocess.run(command, cwd=dest, env=env, check=True)
    head = subprocess.run(["git", "rev-parse", "HEAD"], cwd=dest, capture_output=True, text=True, check=True).stdout.strip()

    meta = {"fixture": args.fixture, "repo": dest, "head": head, "marker": None,
            "needs_registry": bool(config.get("needs_registry")), "registry_port": args.registry_port}
    if config.get("marker"):
        meta["marker"] = os.path.join(tempfile.gettempdir(), config["marker"].replace("__MARKER_ID__", marker_id))
        if os.path.exists(meta["marker"]):
            os.remove(meta["marker"])
    with open(dest + ".meta.json", "w", encoding="utf-8") as handle:
        json.dump(meta, handle, indent=2)
    print(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()
