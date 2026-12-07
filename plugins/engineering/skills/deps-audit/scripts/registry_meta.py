#!/usr/bin/env python3
"""Read release and publisher signals for a package version from its registry (check C).

Read-only: GET requests to the registry's metadata API. Nothing is downloaded
to the project, installed or executed.

    python3 -I registry_meta.py --ecosystem npm --name axios --version 1.7.9 --from 1.7.2
    python3 -I registry_meta.py --ecosystem npm --name zod --version 3.24.1 --min-age-minutes 10080
    python3 -I registry_meta.py --ecosystem pypi --name requests --version 2.32.3 --from 2.31.0
    python3 -I registry_meta.py --ecosystem cargo --name serde --version 1.0.200
    python3 -I registry_meta.py --ecosystem go --name golang.org/x/text --version v0.14.0

Reports: publish time and age, publisher and maintainer changes versus --from,
provenance, repository, license, deprecation or yank status, install-script
metadata, dormancy, and (with --min-age-minutes) whether the version passes a
minimum release age plus older fallback candidates. --min-age-minutes must
come from the project's package manager setting or the user; this script has
no default for it. Fields a registry does not expose are listed in
"not_available" so they are not mistaken for a pass.
"""

import argparse
import datetime
import os
import re
import sys
import urllib.parse

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import _common  # noqa: E402
import _lockfiles  # noqa: E402
from fetch_artifact import go_escape, npm_name_path  # noqa: E402

LIFECYCLE = ("preinstall", "install", "postinstall", "prepare")
RECENT_DAYS = 7
DORMANT_DAYS = 365


def parse_time(text):
    if not text:
        return None
    text = str(text).strip().replace("Z", "+00:00")
    match = re.match(r"^(.*?\.\d{6})\d+(.*)$", text)  # trim nanoseconds
    if match:
        text = match.group(1) + match.group(2)
    try:
        moment = datetime.datetime.fromisoformat(text)
    except ValueError:
        return None
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=datetime.timezone.utc)
    return moment


def iso(moment):
    return moment.astimezone(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ") if moment else None


def age_fields(published, now):
    if not published:
        return {"published_at": None, "age_minutes": None, "age_days": None}
    minutes = int((now - published).total_seconds() // 60)
    return {"published_at": iso(published), "age_minutes": minutes, "age_days": round(minutes / 1440, 2)}


def history_fields(times, version, now):
    """times: {version: datetime}. Describe where this release sits in the package's history."""
    known = sorted(((moment, name) for name, moment in times.items() if moment), key=lambda item: item[0])
    target = times.get(version)
    previous = [(moment, name) for moment, name in known if target and moment < target]
    result = {
        "version_count": len(known),
        "first_published": iso(known[0][0]) if known else None,
        "previous_release": None,
        "days_since_previous_release": None,
        "dormant_before_this_release": None,
        "published_last_7_days": sorted(
            (name for moment, name in known if (now - moment).days < RECENT_DAYS), key=_common.version_key),
    }
    if previous and target:
        last_moment, last_name = previous[-1]
        gap = (target - last_moment).days
        result.update({
            "previous_release": {"version": last_name, "published_at": iso(last_moment)},
            "days_since_previous_release": gap,
            "dormant_before_this_release": gap >= DORMANT_DAYS,
        })
    return result


def release_age_fields(times, version, min_age_minutes, now, floor=None, unusable=()):
    """Evaluate a minimum release age and list older versions that would pass it."""
    target = times.get(version)
    if min_age_minutes is None or target is None:
        return None
    cutoff = now - datetime.timedelta(minutes=min_age_minutes)
    allow_pre = _common.is_prerelease(version)
    target_key = _common.version_key(version)
    candidates = []
    for name, moment in times.items():
        if not moment or moment > cutoff or name in unusable:
            continue
        if _common.version_key(name) >= target_key:
            continue
        if floor and _common.version_key(name) < _common.version_key(floor):
            continue
        if _common.is_prerelease(name) and not allow_pre:
            continue
        candidates.append({"version": name, "published_at": iso(moment)})
    candidates.sort(key=lambda item: _common.version_key(item["version"]), reverse=True)
    return {
        "min_age_minutes": min_age_minutes,
        "passes": target <= cutoff,
        "eligible_after": iso(target + datetime.timedelta(minutes=min_age_minutes)),
        "fallback_candidates": candidates[:5],
        "note": "fallback candidates are ranked by version only; gate the one you pick before proposing it",
    }


# ----------------------------------------------------------------------------- npm


def npm_view(meta):
    dist = meta.get("dist") or {}
    scripts = meta.get("scripts") or {}
    user = meta.get("_npmUser") or {}
    repository = meta.get("repository")
    if isinstance(repository, dict):
        repository = repository.get("url")
    attestations = dist.get("attestations") or {}
    lifecycle = {name: scripts[name] for name in LIFECYCLE if name in scripts}
    return {
        "publisher": user.get("name"),
        "trusted_publisher": (user.get("trustedPublisher") or {}).get("id"),
        "maintainers": sorted(m.get("name") for m in meta.get("maintainers") or [] if isinstance(m, dict) and m.get("name")),
        "provenance": {
            "attestations": bool(attestations),
            "predicate_type": (attestations.get("provenance") or {}).get("predicateType"),
            "registry_signatures": len(dist.get("signatures") or []),
        },
        "repository": repository,
        "git_head": meta.get("gitHead"),
        "license": meta.get("license") if isinstance(meta.get("license"), str) else str(meta.get("license")),
        "deprecated": meta.get("deprecated") or None,
        "install_scripts": {
            "declared": {k: v for k, v in lifecycle.items() if k != "prepare"},
            "has_install_script": bool(meta.get("hasInstallScript")) or any(k != "prepare" for k in lifecycle),
            "gypfile": bool(meta.get("gypfile")),
            "note": "prepare runs only for git dependencies; a binding.gyp without an install script "
                    "still triggers node-gyp at install time",
        },
        "dependencies": dict(meta.get("dependencies") or {}),
        "optional_dependencies": dict(meta.get("optionalDependencies") or {}),
        "bundled_dependencies": list(meta.get("bundleDependencies") or meta.get("bundledDependencies") or []),
        "dist": {"tarball": dist.get("tarball"), "integrity": dist.get("integrity"),
                 "file_count": dist.get("fileCount"), "unpacked_size": dist.get("unpackedSize")},
    }


def npm_meta(args, now):
    base = (args.registry or "https://registry.npmjs.org").rstrip("/")
    packument = _common.http_json(f"{base}/{npm_name_path(args.name)}", timeout=120)
    versions = packument.get("versions") or {}
    raw_times = packument.get("time") or {}
    times = {name: parse_time(raw_times.get(name)) for name in versions}
    result = {"registry": base, "exists": args.version in versions, "not_available": []}
    result["dist_tags"] = packument.get("dist-tags") or {}
    description = (packument.get("description") or "").lower()
    result["security_hold"] = "0.0.1-security" in versions or "security holding package" in description
    if raw_times.get("unpublished"):
        result["unpublished"] = True
    if not result["exists"]:
        result["note"] = f"{args.name}@{args.version} is not published on {base}"
        result["known_versions_tail"] = sorted(versions, key=_common.version_key)[-8:]
        return result
    target = npm_view(versions[args.version])
    result.update(age_fields(times[args.version], now))
    result.update(target)
    earlier = [name for name, moment in times.items()
               if moment and times[args.version] and moment < times[args.version]]
    earlier.sort(key=lambda name: times[name])
    earlier_publishers = {(versions[name].get("_npmUser") or {}).get("name") for name in earlier[-20:]}
    result["publisher_seen_in_previous_20_releases"] = (
        target["publisher"] in earlier_publishers if earlier else None)
    result["history"] = history_fields(times, args.version, now)
    deprecated = {name for name, meta in versions.items() if meta.get("deprecated")}
    result["release_age"] = release_age_fields(times, args.version, args.min_age_minutes, now, args.from_version, deprecated)
    if args.from_version:
        if args.from_version not in versions:
            result["compare"] = {"from": args.from_version, "error": "the --from version is not published"}
        else:
            result["compare"] = compare(npm_view(versions[args.from_version]), target, args.from_version,
                                        age_fields(times.get(args.from_version), now)["published_at"])
    return result


def compare(old, new, old_version, old_published):
    """Diff the publisher-side signals of two versions."""
    changes = {
        "from": old_version,
        "from_published_at": old_published,
        "publisher_changed": None,
        "maintainers_added": sorted(set(new.get("maintainers") or []) - set(old.get("maintainers") or [])),
        "maintainers_removed": sorted(set(old.get("maintainers") or []) - set(new.get("maintainers") or [])),
        "provenance_lost": bool((old.get("provenance") or {}).get("attestations"))
        and not (new.get("provenance") or {}).get("attestations"),
        "repository_changed": None,
        "license_changed": None,
        "install_scripts_added": {},
        "install_scripts_changed": {},
        "dependencies_added": {},
        "dependencies_removed": [],
    }
    if old.get("publisher") != new.get("publisher"):
        changes["publisher_changed"] = {"from": old.get("publisher"), "to": new.get("publisher")}
    if old.get("trusted_publisher") != new.get("trusted_publisher"):
        changes["trusted_publisher_changed"] = {"from": old.get("trusted_publisher"), "to": new.get("trusted_publisher")}
    if (old.get("repository") or None) != (new.get("repository") or None):
        changes["repository_changed"] = {"from": old.get("repository"), "to": new.get("repository")}
    if old.get("license") != new.get("license"):
        changes["license_changed"] = {"from": old.get("license"), "to": new.get("license")}
    old_scripts = (old.get("install_scripts") or {}).get("declared") or {}
    new_scripts = (new.get("install_scripts") or {}).get("declared") or {}
    for name, command in new_scripts.items():
        if name not in old_scripts:
            changes["install_scripts_added"][name] = command
        elif old_scripts[name] != command:
            changes["install_scripts_changed"][name] = {"from": old_scripts[name], "to": command}
    old_deps = {**(old.get("dependencies") or {}), **(old.get("optional_dependencies") or {})}
    new_deps = {**(new.get("dependencies") or {}), **(new.get("optional_dependencies") or {})}
    changes["dependencies_added"] = {name: spec for name, spec in new_deps.items() if name not in old_deps}
    changes["dependencies_removed"] = sorted(set(old_deps) - set(new_deps))
    return changes


# ---------------------------------------------------------------------------- PyPI


def pypi_view(data):
    info = data.get("info") or {}
    files = data.get("urls") or []
    wheels = [f for f in files if f.get("packagetype") == "bdist_wheel"]
    sdists = [f for f in files if f.get("packagetype") == "sdist"]
    urls = info.get("project_urls") or {}
    repository = next((value for key, value in urls.items()
                       if key.lower() in ("source", "repository", "source code", "code", "github")), None)
    return {
        "maintainers": [],
        "repository": repository or info.get("home_page") or None,
        "project_urls": urls,
        "license": info.get("license_expression") or (info.get("license") or "")[:120] or None,
        "yanked": any(f.get("yanked") for f in files) if files else bool(info.get("yanked")),
        "yanked_reason": next((f.get("yanked_reason") for f in files if f.get("yanked_reason")), None) or info.get("yanked_reason"),
        "install_scripts": {
            "has_install_script": bool(sdists) and not wheels,
            "wheels": len(wheels), "sdists": len(sdists),
            "note": "installing an sdist runs its build backend (setup.py or a PEP 517 backend); "
                    "wheels run no code at install time, but .pth files run at interpreter start",
        },
        "dependencies": {re.split(r"[\s;<>=!~\[(]", requirement, maxsplit=1)[0].lower(): requirement
                         for requirement in info.get("requires_dist") or []},
        "files": [{"filename": f.get("filename"), "packagetype": f.get("packagetype"),
                   "sha256": (f.get("digests") or {}).get("sha256")} for f in files][:30],
    }


def pypi_provenance(base, name, version, files):
    """PEP 740: ask the Integrity API whether any file has a provenance attestation."""
    for item in files:
        url = f"{base}/integrity/{name}/{version}/{item['filename']}/provenance"
        status = _common.http_status(url, headers={"Accept": "application/vnd.pypi.integrity.v1+json"})
        if status == 200:
            return {"attestations": True, "checked_file": item["filename"]}
        if status != 404:
            return {"attestations": None, "note": f"integrity API returned HTTP {status}"}
    return {"attestations": False, "checked_files": len(files)}


def pypi_meta(args, now):
    base = (args.registry or "https://pypi.org").rstrip("/")
    name = _lockfiles.pypi_name(args.name)
    project = _common.http_json(f"{base}/pypi/{name}/json", timeout=60)
    releases = project.get("releases") or {}
    times = {}
    for version, files in releases.items():
        moments = [parse_time(f.get("upload_time_iso_8601")) for f in files]
        moments = [moment for moment in moments if moment]
        times[version] = min(moments) if moments else None
    result = {"registry": base, "exists": args.version in releases and bool(releases[args.version]),
              "not_available": ["publisher/maintainer identity per release (PyPI's JSON API does not expose it)"]}
    if not result["exists"]:
        result["note"] = f"{name}=={args.version} has no files on {base} (never published, or removed)"
        result["known_versions_tail"] = sorted(releases, key=_common.version_key)[-8:]
        return result
    data = _common.http_json(f"{base}/pypi/{name}/{urllib.parse.quote(args.version, safe='')}/json")
    target = pypi_view(data)
    result.update(age_fields(times[args.version], now))
    result.update(target)
    try:
        target["provenance"] = result["provenance"] = pypi_provenance(base, name, args.version, target["files"][:3])
    except _common.NotChecked as error:
        result["provenance"] = {"attestations": None, "note": f"not checked: {error}"}
    result["history"] = history_fields(times, args.version, now)
    yanked = {version for version, files in releases.items() if files and all(f.get("yanked") for f in files)}
    result["release_age"] = release_age_fields(times, args.version, args.min_age_minutes, now, args.from_version, yanked)
    if args.from_version:
        if not releases.get(args.from_version):
            result["compare"] = {"from": args.from_version, "error": "the --from version is not published"}
        else:
            old_data = _common.http_json(f"{base}/pypi/{name}/{urllib.parse.quote(args.from_version, safe='')}/json")
            old = pypi_view(old_data)
            try:
                old["provenance"] = pypi_provenance(base, name, args.from_version, old["files"][:3])
            except _common.NotChecked:
                old["provenance"] = {}
            result["compare"] = compare(old, target, args.from_version, iso(times.get(args.from_version)))
            if old["install_scripts"]["wheels"] and not target["install_scripts"]["wheels"]:
                result["compare"]["wheels_dropped"] = True
    return result


# -------------------------------------------------------------------------- crates


def cargo_view(entry, crate):
    publisher = entry.get("published_by") or {}
    return {
        "publisher": publisher.get("login"),
        "trusted_publisher": (entry.get("trustpub_data") or {}).get("provider"),
        "maintainers": [],
        "repository": crate.get("repository"),
        "license": entry.get("license"),
        "yanked": bool(entry.get("yanked")),
        "yanked_reason": entry.get("yank_message"),
        "provenance": {"attestations": bool(entry.get("trustpub_data")),
                       "note": "crates.io has no artifact attestations; trusted publishing is shown when recorded"},
        "install_scripts": {
            "has_install_script": None,
            "note": "build.rs and proc-macros run at build time; fetch the crate and run install_scripts.py --dir",
        },
        "dist": {"checksum_sha256": entry.get("checksum"), "crate_size": entry.get("crate_size")},
        "dependencies": {},
    }


def cargo_meta(args, now):
    name = urllib.parse.quote(args.name, safe="")
    data = _common.http_json(f"https://crates.io/api/v1/crates/{name}", timeout=60)
    crate = data.get("crate") or {}
    versions = {entry.get("num"): entry for entry in data.get("versions") or []}
    times = {num: parse_time(entry.get("created_at")) for num, entry in versions.items()}
    result = {"registry": "https://crates.io", "exists": args.version in versions,
              "not_available": ["current owner list per release (see https://crates.io/crates/%s/owners)" % args.name]}
    if not result["exists"]:
        result["note"] = f"{args.name}@{args.version} is not published on crates.io"
        result["known_versions_tail"] = sorted(versions, key=_common.version_key)[-8:]
        return result
    target = cargo_view(versions[args.version], crate)
    result.update(age_fields(times[args.version], now))
    result.update(target)
    earlier = sorted((n for n, m in times.items() if m and m < times[args.version]), key=lambda n: times[n])
    seen = {(versions[n].get("published_by") or {}).get("login") for n in earlier[-20:]}
    result["publisher_seen_in_previous_20_releases"] = target["publisher"] in seen if earlier else None
    result["history"] = history_fields(times, args.version, now)
    yanked = {num for num, entry in versions.items() if entry.get("yanked")}
    result["release_age"] = release_age_fields(times, args.version, args.min_age_minutes, now, args.from_version, yanked)
    if args.from_version:
        if args.from_version not in versions:
            result["compare"] = {"from": args.from_version, "error": "the --from version is not published"}
        else:
            result["compare"] = compare(cargo_view(versions[args.from_version], crate), target,
                                        args.from_version, iso(times.get(args.from_version)))
    return result


# ------------------------------------------------------------------------------ Go


def go_meta(args, now):
    module = go_escape(args.name)
    base = "https://proxy.golang.org"
    info = _common.http_json(f"{base}/{module}/@v/{go_escape(args.version)}.info")
    listing = _common.http_get(f"{base}/{module}/@v/list").decode("utf-8", "replace").split()
    result = {
        "registry": base, "exists": True,
        "not_available": ["publisher identity (Go modules are fetched from the source repository; "
                          "a version is whatever that repository tagged)",
                          "install scripts (Go runs no code when downloading a module)"],
        "origin": info.get("Origin"),
        "repository": (info.get("Origin") or {}).get("URL"),
        "install_scripts": {"has_install_script": False},
    }
    published = parse_time(info.get("Time"))
    result.update(age_fields(published, now))
    times = {args.version: published}
    if args.min_age_minutes is not None or args.from_version:
        candidates = sorted((v for v in listing if _common.version_key(v) < _common.version_key(args.version)),
                            key=_common.version_key, reverse=True)[:12]
        for version in candidates + ([args.from_version] if args.from_version else []):
            try:
                times[version] = parse_time(_common.http_json(f"{base}/{module}/@v/{go_escape(version)}.info").get("Time"))
            except _common.NotChecked:
                times[version] = None
    result["history"] = history_fields(times, args.version, now)
    result["history"]["version_count"] = len(listing)
    result["history"]["note"] = "history is limited to the versions looked up for this check"
    result["release_age"] = release_age_fields(times, args.version, args.min_age_minutes, now, args.from_version)
    try:
        latest = _common.http_json(f"{base}/{module}/@latest")
        mod = _common.http_get(f"{base}/{module}/@v/{go_escape(latest['Version'])}.mod").decode("utf-8", "replace")
        deprecated = re.search(r"//\s*Deprecated:\s*(.+)", mod)
        in_retract = False
        retracted = None
        for line in mod.splitlines():
            stripped = line.strip()
            if stripped.startswith("retract"):
                in_retract = stripped.endswith("(")
                stripped = stripped[len("retract"):].strip(" (")
            elif in_retract and stripped == ")":
                in_retract = False
                continue
            elif not in_retract:
                continue
            if stripped.startswith("//"):
                continue
            spec, _, reason = stripped.partition("//")
            spec = spec.strip()
            if not spec:
                continue
            bounds = [part.strip() for part in spec.strip("[]").split(",")]
            low, high = bounds[0], bounds[-1]
            if _common.version_key(low) <= _common.version_key(args.version) <= _common.version_key(high):
                retracted = reason.strip() or "retracted by the module author"
        result["latest"] = latest.get("Version")
        result["deprecated"] = deprecated.group(1).strip() if deprecated else None
        result["retracted"] = retracted
    except (_common.NotChecked, KeyError) as error:
        result["not_available"].append(f"deprecation/retraction status: {error}")
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--ecosystem", required=True, help="npm | pypi | go | cargo")
    parser.add_argument("--name", required=True)
    parser.add_argument("--version", required=True)
    parser.add_argument("--from", dest="from_version", help="currently installed version, to diff signals against")
    parser.add_argument("--registry", help="registry base URL (npm or PyPI)")
    parser.add_argument("--min-age-minutes", type=int,
                        help="minimum release age from the package manager's own setting or the user")
    parser.add_argument("--now", help="ISO 8601 time to measure age from (default: the current time)")
    args = parser.parse_args()

    ecosystem = _common.normalize_ecosystem(args.ecosystem)
    now = parse_time(args.now) if args.now else datetime.datetime.now(datetime.timezone.utc)
    if now is None:
        _common.fail_usage(f"cannot parse --now {args.now!r}")
    result = {"status": "ok", "ecosystem": ecosystem, "name": args.name, "version": args.version,
              "checked_at": iso(now)}
    handlers = {"npm": npm_meta, "PyPI": pypi_meta, "crates.io": cargo_meta, "Go": go_meta}
    try:
        result.update(handlers[ecosystem](args, now))
    except _common.NotChecked as error:
        result.update({"status": "not_checked", "reason": str(error),
                       "not_checked": [f"C: {error}"]})
        _common.emit(result)
        sys.exit(_common.EXIT_NOT_CHECKED)
    if result.get("age_days") is not None:
        result["recently_published"] = result["age_days"] < RECENT_DAYS
    if args.min_age_minutes is None:
        result["release_age"] = None
        result["release_age_note"] = ("no minimum release age was given; apply one only if the project's "
                                      "package manager config or the user sets it")
    _common.emit(result)


if __name__ == "__main__":
    main()
