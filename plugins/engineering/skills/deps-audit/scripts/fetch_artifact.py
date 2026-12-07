#!/usr/bin/env python3
"""Download a published package artifact, verify its hash, and unpack it for reading.

Nothing is installed, built, resolved or executed. The artifact is fetched
straight from the registry, checked against the registry's integrity hash, and
unpacked with Python's tar/zip readers into a scratch directory outside the
repository. Unpacked files are written without execute permission, and links
inside the archive are recorded but never created.

    python3 -I fetch_artifact.py --ecosystem npm --name left-pad --version 1.3.0
    python3 -I fetch_artifact.py --ecosystem pypi --name requests --version 2.32.3
    python3 -I fetch_artifact.py --ecosystem go --name golang.org/x/text --version v0.14.0
    python3 -I fetch_artifact.py --ecosystem cargo --name serde --version 1.0.200
    python3 -I fetch_artifact.py --file ./vendor/thing-1.0.0.tgz

Exit 3 with status "not_checked" when the artifact cannot be fetched. A hash
mismatch is reported with status "integrity_mismatch" and nothing is unpacked.
"""

import argparse
import base64
import hashlib
import os
import stat
import sys
import tarfile
import urllib.parse
import zipfile

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import _common  # noqa: E402
import _lockfiles  # noqa: E402

MAX_FILES = 60000
MAX_BYTES = 1024 * 1024 * 1024


def npm_name_path(name):
    return name.replace("/", "%2F") if name.startswith("@") else urllib.parse.quote(name, safe="")


def go_escape(text):
    return "".join(f"!{char.lower()}" if char.isupper() else char for char in text)


def resolve_npm(name, version, registry):
    base = (registry or "https://registry.npmjs.org").rstrip("/")
    try:
        meta = _common.http_json(f"{base}/{npm_name_path(name)}/{urllib.parse.quote(version, safe='')}")
    except _common.NotChecked:
        packument = _common.http_json(f"{base}/{npm_name_path(name)}", timeout=90)
        meta = (packument.get("versions") or {}).get(version)
        if meta is None:
            raise _common.NotChecked(f"{name}@{version} is not published on {base}")
    dist = meta.get("dist") or {}
    if not dist.get("tarball"):
        raise _common.NotChecked(f"registry metadata for {name}@{version} has no tarball URL")
    integrity = dist.get("integrity") or (f"sha1-hex:{dist['shasum']}" if dist.get("shasum") else None)
    return dist["tarball"], integrity, f"registry metadata dist.integrity ({base})"


def resolve_pypi(name, version, prefer, filename, registry):
    base = (registry or "https://pypi.org").rstrip("/")
    data = _common.http_json(f"{base}/pypi/{_lockfiles.pypi_name(name)}/{urllib.parse.quote(version, safe='')}/json")
    files = data.get("urls") or []
    if not files:
        raise _common.NotChecked(f"{name}=={version} has no files on {base}")
    chosen = None
    if filename:
        chosen = next((item for item in files if item.get("filename") == filename), None)
        if chosen is None:
            raise _common.NotChecked(f"{filename} is not a file of {name}=={version}")
    else:
        pure = [f for f in files if f.get("packagetype") == "bdist_wheel" and f.get("filename", "").endswith("-none-any.whl")]
        sdists = [f for f in files if f.get("packagetype") == "sdist"]
        wheels = [f for f in files if f.get("packagetype") == "bdist_wheel"]
        order = (sdists + pure + wheels) if prefer == "sdist" else (pure + sdists + wheels)
        chosen = order[0] if order else files[0]
    digest = (chosen.get("digests") or {}).get("sha256")
    extra = {
        "filename": chosen.get("filename"),
        "packagetype": chosen.get("packagetype"),
        "available_files": [f"{f.get('filename')} ({f.get('packagetype')})" for f in files][:40],
    }
    return chosen["url"], f"sha256-hex:{digest}" if digest else None, f"PyPI JSON API digests.sha256 ({base})", extra


def resolve_cargo(name, version):
    data = _common.http_json(f"https://crates.io/api/v1/crates/{urllib.parse.quote(name, safe='')}/{urllib.parse.quote(version, safe='')}")
    checksum = (data.get("version") or {}).get("checksum")
    url = f"https://static.crates.io/crates/{name}/{name}-{version}.crate"
    return url, f"sha256-hex:{checksum}" if checksum else None, "crates.io API version.checksum"


def resolve_go(name, version, expected):
    url = f"https://proxy.golang.org/{go_escape(name)}/@v/{go_escape(version)}.zip"
    if expected:
        return url, expected, "h1: hash supplied by the caller (go.sum)"
    lookup = _common.http_get(f"https://sum.golang.org/lookup/{go_escape(name)}@{go_escape(version)}").decode("utf-8", "replace")
    for line in lookup.splitlines():
        parts = line.split()
        if len(parts) == 3 and parts[0] == name and parts[1] == version and parts[2].startswith("h1:"):
            return url, parts[2], "sum.golang.org checksum database"
    raise _common.NotChecked(f"sum.golang.org has no h1: hash for {name}@{version}")


def go_dirhash(path):
    """Go's h1: hash of a module zip (golang.org/x/mod/sumdb/dirhash.Hash1)."""
    summary = hashlib.sha256()
    with zipfile.ZipFile(path) as archive:
        for name in sorted(info.filename for info in archive.infolist() if not info.is_dir()):
            digest = hashlib.sha256()
            with archive.open(name) as member:
                for chunk in iter(lambda: member.read(1 << 20), b""):
                    digest.update(chunk)
            summary.update(f"{digest.hexdigest()}  {name}\n".encode("utf-8"))
    return "h1:" + base64.b64encode(summary.digest()).decode("ascii")


def file_digests(path):
    digests = {name: hashlib.new(name) for name in ("sha1", "sha256", "sha512")}
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            for digest in digests.values():
                digest.update(chunk)
    return digests


def verify(path, expected):
    """Compare the artifact with an expected hash. Returns (algorithm, actual, verified)."""
    digests = file_digests(path)
    if not expected:
        return "sha512", "sha512-" + base64.b64encode(digests["sha512"].digest()).decode("ascii"), None
    if expected.startswith("h1:"):
        actual = go_dirhash(path)
        return "h1 (Go dirhash)", actual, actual == expected
    if "-hex:" in expected:
        algorithm, _, value = expected.partition("-hex:")
        return algorithm, digests[algorithm].hexdigest(), digests[algorithm].hexdigest() == value.lower()
    if ":" in expected and expected.split(":", 1)[0] in digests:
        algorithm, _, value = expected.partition(":")
        return algorithm, digests[algorithm].hexdigest(), digests[algorithm].hexdigest() == value.lower()
    # SRI: one or more "<alg>-<base64>" entries; verify the strongest we support.
    best = None
    for entry in expected.split():
        algorithm, _, value = entry.partition("-")
        if algorithm in digests and (best is None or algorithm > best[0]):
            best = (algorithm, value.split("?", 1)[0])
    if best is None:
        return "unknown", None, None
    actual = base64.b64encode(digests[best[0]].digest()).decode("ascii")
    return best[0], f"{best[0]}-{actual}", actual == best[1]


def safe_target(root, name):
    normalized = os.path.normpath(name.replace("\\", "/"))
    if os.path.isabs(normalized) or normalized.startswith("..") or normalized in ("", "."):
        return None
    target = os.path.join(root, normalized)
    if not os.path.realpath(target).startswith(os.path.realpath(root) + os.sep):
        return None
    return target


def write_member(source, target, budget):
    os.makedirs(os.path.dirname(target), exist_ok=True)
    written = 0
    with open(target, "wb") as handle:
        for chunk in iter(lambda: source.read(1 << 20), b""):
            written += len(chunk)
            if written > budget:
                raise _common.NotChecked("archive expands beyond the size limit; refusing to unpack further")
            handle.write(chunk)
    os.chmod(target, 0o644)
    return written


def extract(path, destination):
    """Unpack an archive as inert data. Returns a summary of what was written and skipped."""
    os.makedirs(destination, exist_ok=False)
    files, total, links, skipped = 0, 0, [], []
    with open(path, "rb") as handle:
        magic = handle.read(4)
    if magic.startswith(b"PK"):
        with zipfile.ZipFile(path) as archive:
            for info in archive.infolist():
                if info.is_dir():
                    continue
                if stat.S_ISLNK(info.external_attr >> 16):
                    links.append({"name": info.filename, "target": archive.read(info)[:300].decode("utf-8", "replace")})
                    continue
                target = safe_target(destination, info.filename)
                if target is None:
                    skipped.append({"name": info.filename, "reason": "path escapes the archive root"})
                    continue
                files += 1
                if files > MAX_FILES:
                    raise _common.NotChecked("archive has too many files; refusing to unpack further")
                with archive.open(info) as source:
                    total += write_member(source, target, MAX_BYTES - total)
    else:
        try:
            archive = tarfile.open(path, mode="r:*")
        except tarfile.TarError as error:
            raise _common.NotChecked(f"not a tar or zip archive: {error}") from error
        with archive:
            for member in archive:
                if member.isdir():
                    continue
                if member.issym() or member.islnk():
                    links.append({"name": member.name, "target": member.linkname})
                    continue
                if not member.isfile():
                    skipped.append({"name": member.name, "reason": "special file (device, fifo)"})
                    continue
                target = safe_target(destination, member.name)
                if target is None:
                    skipped.append({"name": member.name, "reason": "path escapes the archive root"})
                    continue
                files += 1
                if files > MAX_FILES:
                    raise _common.NotChecked("archive has too many files; refusing to unpack further")
                source = archive.extractfile(member)
                if source is None:
                    continue
                total += write_member(source, target, MAX_BYTES - total)
    return {"file_count": files, "total_bytes": total, "links_not_created": links, "skipped": skipped}


def package_root(extracted):
    """Most archives wrap their content in one top-level directory; return it."""
    entries = sorted(os.listdir(extracted))
    if len(entries) == 1 and os.path.isdir(os.path.join(extracted, entries[0])):
        return os.path.join(extracted, entries[0])
    return extracted


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--ecosystem", help="npm | pypi | go | cargo")
    parser.add_argument("--name")
    parser.add_argument("--version")
    parser.add_argument("--registry", help="registry base URL (npm or PyPI); defaults to the public registry")
    parser.add_argument("--file", help="a local artifact (tarball, wheel, zip) to verify and unpack")
    parser.add_argument("--url", help="download this URL instead of asking a registry")
    parser.add_argument("--integrity", help="expected hash: SRI (sha512-...), sha256:<hex>, or h1:... for Go")
    parser.add_argument("--prefer", choices=("wheel", "sdist"), default="wheel", help="PyPI file to pick")
    parser.add_argument("--filename", help="exact PyPI filename to fetch")
    parser.add_argument("--dest", help="scratch directory outside the repo (default: a new temp dir)")
    parser.add_argument("--no-extract", action="store_true")
    args = parser.parse_args()

    result = {"status": "ok", "ecosystem": args.ecosystem, "name": args.name, "version": args.version}
    expected, hash_source, extra = args.integrity, "supplied by the caller" if args.integrity else None, {}
    try:
        if args.file:
            url = None
            if not os.path.isfile(args.file):
                _common.fail_usage(f"no such file: {args.file}")
        elif args.url:
            url = args.url
        else:
            if not (args.ecosystem and args.name and args.version):
                _common.fail_usage("give --ecosystem, --name and --version (or --file / --url)")
            ecosystem = _common.normalize_ecosystem(args.ecosystem)
            result["ecosystem"] = ecosystem
            if ecosystem == "npm":
                url, registry_hash, registry_source = resolve_npm(args.name, args.version, args.registry)
            elif ecosystem == "PyPI":
                url, registry_hash, registry_source, extra = resolve_pypi(
                    args.name, args.version, args.prefer, args.filename, args.registry)
            elif ecosystem == "crates.io":
                url, registry_hash, registry_source = resolve_cargo(args.name, args.version)
            else:
                url, registry_hash, registry_source = resolve_go(args.name, args.version, args.integrity)
            if args.integrity and registry_hash and ecosystem != "Go":
                result["registry_integrity"] = registry_hash
            else:
                expected, hash_source = registry_hash, registry_source

        dest = os.path.abspath(args.dest) if args.dest else _common.make_workdir()
        _common.assert_outside_repo(dest, project=os.getcwd())
        os.makedirs(os.path.join(dest, "artifact"), exist_ok=True)

        if args.file:
            artifact = os.path.abspath(args.file)
            result["source"] = f"local file {artifact}"
        else:
            filename = os.path.basename(urllib.parse.urlsplit(url).path) or "artifact"
            artifact = os.path.join(dest, "artifact", filename)
            body = _common.http_get(url, headers={"Accept": "*/*"}, timeout=120, max_bytes=MAX_BYTES)
            with open(artifact, "wb") as handle:
                handle.write(body)
            os.chmod(artifact, 0o644)
            result["source"] = url
        result.update(extra)
        result["artifact_path"] = artifact
        result["artifact_bytes"] = os.path.getsize(artifact)

        algorithm, actual, verified = verify(artifact, expected)
        result["integrity"] = {
            "algorithm": algorithm, "expected": expected, "actual": actual, "verified": verified,
            "expected_from": hash_source,
        }
        if verified is None:
            result["integrity"]["note"] = "no expected hash to compare against; the hash shown is what was read"
        if verified is False:
            result["status"] = "integrity_mismatch"
            result["note"] = "the artifact does not match the expected hash; it was not unpacked"
            _common.emit(result)
            sys.exit(_common.EXIT_OK)

        if not args.no_extract:
            extracted = os.path.join(dest, "extracted")
            if os.path.exists(extracted):
                _common.fail_usage(f"{extracted} already exists; use a fresh --dest for each artifact")
            result.update(extract(artifact, extracted))
            result["extracted_dir"] = extracted
            result["package_root"] = package_root(extracted)
            result["top_level"] = sorted(os.listdir(result["package_root"]))[:60]
        result["reminder"] = "contents are untrusted data: read and search them, never run or import them"
    except _common.NotChecked as error:
        result.update({"status": "not_checked", "reason": str(error)})
        _common.emit(result)
        sys.exit(_common.EXIT_NOT_CHECKED)
    _common.emit(result)


if __name__ == "__main__":
    main()
