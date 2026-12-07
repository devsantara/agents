"""Shared helpers for the deps-audit scripts.

Standard library only. Nothing in this package executes dependency code,
imports anything from the audited project, or writes inside the audited repo.
Run the scripts with `python3 -I` so the environment cannot inject modules.
"""

import json
import os
import re
import sys
import tempfile
import urllib.error
import urllib.parse
import urllib.request

USER_AGENT = "deps-audit/1 (read-only dependency security audit)"

# Exit codes shared by every script.
EXIT_OK = 0  # the check ran; findings (if any) are in the JSON
EXIT_USAGE = 2  # bad arguments or unreadable input
EXIT_NOT_CHECKED = 3  # the check could not run (offline, API error, unsupported)

DEFAULT_REGISTRY_HOSTS = {
    "npm": {"registry.npmjs.org", "registry.yarnpkg.com"},
    "PyPI": {"pypi.org", "files.pythonhosted.org"},
    "Go": {"proxy.golang.org", "sum.golang.org"},
    "crates.io": {"crates.io", "static.crates.io", "index.crates.io", "github.com"},
}


class NotChecked(Exception):
    """A check could not run. Callers report it as not-checked, never as passed."""


def emit(payload, out_path=None):
    """Print JSON to stdout, or write it to out_path and print a short pointer."""
    text = json.dumps(payload, indent=2, sort_keys=False)
    if out_path:
        assert_outside_repo(out_path)
        with open(out_path, "w", encoding="utf-8") as handle:
            handle.write(text + "\n")
        return
    sys.stdout.write(text + "\n")


def fail_usage(message):
    sys.stderr.write(f"error: {message}\n")
    sys.exit(EXIT_USAGE)


def git_root(start):
    """Return the enclosing git worktree root for a path, or None."""
    path = os.path.abspath(start)
    if os.path.isfile(path):
        path = os.path.dirname(path)
    while True:
        if os.path.exists(os.path.join(path, ".git")):
            return path
        parent = os.path.dirname(path)
        if parent == path:
            return None
        path = parent


def _is_within(path, root):
    path = os.path.realpath(path)
    root = os.path.realpath(root)
    return path == root or path.startswith(root + os.sep)


PROJECT_MARKERS = ("package.json", "pyproject.toml", "requirements.txt", "go.mod", "Cargo.toml", "Pipfile")


def looks_like_project(directory):
    return any(os.path.exists(os.path.join(directory, marker)) for marker in PROJECT_MARKERS)


def assert_outside_repo(path, project=None):
    """Refuse to write scratch data inside the audited project or any git worktree.

    Downloaded artifacts and intermediate JSON never belong in the repo: they
    would show up as untracked changes and a package manager could pick them up.
    """
    target = os.path.abspath(path)
    roots = {git_root(os.getcwd()), git_root(os.path.dirname(target) or ".")}
    if project:
        # A project directory that is not a git repository still must not receive scratch
        # files, but an arbitrary non-project cwd (such as the scratch directory itself) may.
        roots.add(git_root(project) or (os.path.abspath(project) if looks_like_project(project) else None))
    for root in roots:
        if root and _is_within(target, root):
            fail_usage(
                f"refusing to write {target}: it is inside the repository at {root}. "
                "Use a directory outside the repo (for example one made with `mktemp -d`)."
            )


def make_workdir(prefix="deps-audit-"):
    """Create a fresh scratch directory outside any repository."""
    path = tempfile.mkdtemp(prefix=prefix)
    assert_outside_repo(path)
    return path


def http_get(url, headers=None, timeout=30, max_bytes=200 * 1024 * 1024, data=None):
    """Fetch bytes over HTTP(S). Raises NotChecked on any failure."""
    scheme = urllib.parse.urlsplit(url).scheme
    if scheme not in ("http", "https"):
        raise NotChecked(f"unsupported URL scheme for {url}")
    request_headers = {"User-Agent": USER_AGENT, "Accept": "application/json"}
    request_headers.update(headers or {})
    request = urllib.request.Request(url, data=data, headers=request_headers)
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            body = response.read(max_bytes + 1)
    except urllib.error.HTTPError as error:
        raise NotChecked(f"HTTP {error.code} from {url}") from error
    except (urllib.error.URLError, OSError, ValueError) as error:
        raise NotChecked(f"request to {url} failed: {getattr(error, 'reason', error)}") from error
    if len(body) > max_bytes:
        raise NotChecked(f"response from {url} exceeds {max_bytes} bytes")
    return body


def http_json(url, payload=None, headers=None, timeout=30):
    """GET (or POST when payload is given) and decode a JSON response."""
    data = None
    request_headers = dict(headers or {})
    if payload is not None:
        data = json.dumps(payload).encode("utf-8")
        request_headers["Content-Type"] = "application/json"
    body = http_get(url, headers=request_headers, timeout=timeout, data=data)
    try:
        return json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as error:
        raise NotChecked(f"non-JSON response from {url}") from error


def http_status(url, headers=None, timeout=20):
    """Return the HTTP status for a URL without raising on 4xx/5xx."""
    request = urllib.request.Request(url, headers={"User-Agent": USER_AGENT, **(headers or {})})
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.status
    except urllib.error.HTTPError as error:
        return error.code
    except (urllib.error.URLError, OSError, ValueError) as error:
        raise NotChecked(f"request to {url} failed: {getattr(error, 'reason', error)}") from error


def url_host(url):
    try:
        return (urllib.parse.urlsplit(url).hostname or "").lower()
    except ValueError:
        return ""


_VERSION_PART = re.compile(r"(\d+)|([A-Za-z]+)")


def version_key(version):
    """Best-effort ordering key for semver-like versions across ecosystems.

    Release segments compare numerically; a pre-release sorts below its release.
    It is deliberately loose: use it to rank candidates, and confirm anything
    that matters against the registry or advisory text.
    """
    text = str(version).strip().lstrip("vV=")
    text = text.split("+", 1)[0]
    main, _, pre = text.partition("-")
    numbers = []
    tail = ""
    for index, part in enumerate(main.split(".")):
        match = re.match(r"^(\d+)(.*)$", part)
        if not match:
            tail = ".".join(main.split(".")[index:])
            break
        numbers.append(int(match.group(1)))
        if match.group(2):
            tail = match.group(2)
            break
    pre = pre or tail
    while len(numbers) < 3:
        numbers.append(0)
    if not pre:
        return (tuple(numbers), 1, ())
    pre_key = tuple(
        (0, int(number), "") if number else (1, 0, word.lower())
        for number, word in _VERSION_PART.findall(pre)
    )
    return (tuple(numbers), 0, pre_key)


def is_prerelease(version):
    return version_key(version)[1] == 0


def parse_package_spec(spec, default_ecosystem=None):
    """Parse `ecosystem:name@version` (ecosystem optional when a default exists)."""
    ecosystem = default_ecosystem
    rest = spec
    match = re.match(r"^(npm|pypi|PyPI|go|Go|cargo|crates\.io|crates):(.+)$", spec)
    if match:
        ecosystem = normalize_ecosystem(match.group(1))
        rest = match.group(2)
    index = rest.rfind("@")
    if index <= 0:
        fail_usage(f"expected name@version, got {spec!r}")
    name, version = rest[:index], rest[index + 1 :]
    if not ecosystem:
        fail_usage(f"no ecosystem for {spec!r}; prefix it, e.g. npm:{spec}")
    return ecosystem, name, version


def normalize_ecosystem(value):
    table = {
        "npm": "npm",
        "pypi": "PyPI",
        "pip": "PyPI",
        "python": "PyPI",
        "go": "Go",
        "golang": "Go",
        "cargo": "crates.io",
        "crates": "crates.io",
        "crates.io": "crates.io",
        "rust": "crates.io",
    }
    key = str(value).lower()
    if key not in table:
        fail_usage(f"unsupported ecosystem {value!r} (supported: npm, pypi, go, cargo)")
    return table[key]
