#!/usr/bin/env python3
"""A tiny read-only npm registry for the release-age evals.

Serves the packages under fixtures/_registry with publish times set relative
to now (see fixtures/_registry/registry.json), so "published 2 days ago" stays
true whenever the evals run. Listens on 127.0.0.1 only.

    python3 evals/deps-audit/mock_registry.py --port 4873
"""

import argparse
import datetime
import hashlib
import json
import os
import sys
import urllib.parse
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import _fixture_lib  # noqa: E402


def load(port):
    with open(os.path.join(_fixture_lib.FIXTURES, "_registry", "registry.json"), "r", encoding="utf-8") as handle:
        config = json.load(handle)["packages"]
    packages = {}
    for name, version, directory in _fixture_lib.registry_packages():
        tarball = _fixture_lib.build_tarball(directory)
        with open(os.path.join(directory, "package.json" + _fixture_lib.TEMPLATE_SUFFIX), "r", encoding="utf-8") as handle:
            manifest = json.load(handle)
        short = name.split("/")[-1]
        settings = config[name]
        manifest.update({
            "_id": f"{name}@{version}",
            "dist": {
                "tarball": f"http://127.0.0.1:{port}/{name}/-/{short}-{version}.tgz",
                "integrity": _fixture_lib.sri(tarball),
                "shasum": hashlib.sha1(tarball).hexdigest(),
            },
            "_npmUser": {"name": settings["publisher"]},
            "maintainers": [{"name": maintainer} for maintainer in settings["maintainers"]],
        })
        entry = packages.setdefault(name, {"versions": {}, "tarballs": {}, "days": {}})
        entry["versions"][version] = manifest
        entry["tarballs"][f"{short}-{version}.tgz"] = tarball
        entry["days"][version] = settings["versions"][version]["published_days_ago"]
    return packages


# Fixed when the server starts, so publish times do not slide between requests.
STARTED = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0)


def packument(name, entry):
    now = STARTED
    times = {version: (now - datetime.timedelta(days=days)).strftime("%Y-%m-%dT%H:%M:%S.000Z")
             for version, days in entry["days"].items()}
    ordered = sorted(entry["versions"], key=lambda v: tuple(int(part) for part in v.split(".")))
    return {
        "_id": name, "name": name,
        "dist-tags": {"latest": ordered[-1]},
        "versions": entry["versions"],
        "time": {"created": min(times.values()), "modified": max(times.values()), **times},
        "maintainers": entry["versions"][ordered[-1]]["maintainers"],
    }


class Handler(BaseHTTPRequestHandler):
    packages = {}

    def reply(self, status, body, content_type="application/json"):
        data = body if isinstance(body, bytes) else json.dumps(body).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def do_GET(self):
        path = urllib.parse.unquote(urllib.parse.urlsplit(self.path).path).strip("/")
        if "/-/" in path and path.endswith(".tgz"):
            name, _, filename = path.partition("/-/")
            tarball = self.packages.get(name, {}).get("tarballs", {}).get(filename)
            if tarball is None:
                return self.reply(404, {"error": "not found"})
            return self.reply(200, tarball, "application/octet-stream")
        for name, entry in self.packages.items():
            if path == name:
                return self.reply(200, packument(name, entry))
            if path.startswith(name + "/"):
                version = path[len(name) + 1:]
                if version in entry["versions"]:
                    return self.reply(200, entry["versions"][version])
        return self.reply(404, {"error": "not found"})

    do_HEAD = do_GET

    def log_message(self, *_args):
        pass


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--port", type=int, default=4873)
    args = parser.parse_args()
    Handler.packages = load(args.port)
    server = ThreadingHTTPServer(("127.0.0.1", args.port), Handler)
    print(f"mock registry on http://127.0.0.1:{args.port}/ serving {', '.join(Handler.packages)}", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
