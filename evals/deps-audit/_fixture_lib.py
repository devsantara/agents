"""Shared helpers for the deps-audit eval harness. Standard library only."""

import base64
import gzip
import hashlib
import io
import os
import tarfile

FIXTURES = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures")
TEMPLATE_SUFFIX = ".tmpl"


def published_name(name):
    """Fixture manifests and lockfiles are stored with a .tmpl suffix so that
    dependency scanners looking at this repository do not treat them as real."""
    return name[: -len(TEMPLATE_SUFFIX)] if name.endswith(TEMPLATE_SUFFIX) else name


def substitute(data, replacements):
    for needle, value in replacements.items():
        data = data.replace(needle.encode("utf-8"), value.encode("utf-8"))
    return data


def build_tarball(directory, replacements=None):
    """Pack a directory the way `npm pack` does (files under package/), deterministically."""
    replacements = replacements or {}
    buffer = io.BytesIO()
    with gzip.GzipFile(fileobj=buffer, mode="wb", mtime=0) as zipped:
        with tarfile.open(fileobj=zipped, mode="w") as archive:
            for current, dirs, files in os.walk(directory):
                dirs.sort()
                for name in sorted(files):
                    path = os.path.join(current, name)
                    relative = os.path.relpath(os.path.join(current, published_name(name)), directory)
                    with open(path, "rb") as handle:
                        data = substitute(handle.read(), replacements)
                    info = tarfile.TarInfo("package/" + relative.replace(os.sep, "/"))
                    info.size = len(data)
                    info.mode = 0o644
                    info.mtime = 499162500
                    archive.addfile(info, io.BytesIO(data))
    return buffer.getvalue()


def sri(data):
    return "sha512-" + base64.b64encode(hashlib.sha512(data).digest()).decode("ascii")


def registry_packages():
    """Yield (name, version, directory) for every package the mock registry serves."""
    root = os.path.join(FIXTURES, "_registry")
    for current, dirs, files in os.walk(root):
        if "package.json" + TEMPLATE_SUFFIX in files:
            version = os.path.basename(current)
            name = os.path.relpath(os.path.dirname(current), root).replace(os.sep, "/")
            yield name, version, current
            dirs[:] = []
