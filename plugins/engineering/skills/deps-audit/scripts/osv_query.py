#!/usr/bin/env python3
"""Query OSV.dev for known vulnerabilities and known-malicious packages (checks A and B).

Read-only: sends package names and versions to api.osv.dev and reads the answer.
With --enrich it also reads the CISA KEV catalog and FIRST EPSS scores.

    python3 -I osv_query.py --inventory "$WORK/inventory.json" --enrich
    python3 -I osv_query.py --lockfile pnpm-lock.yaml --prod-only
    python3 -I osv_query.py --package npm:lodash@4.17.20 --package pypi:requests@2.19.0

stdout lists only packages with advisories, plus counts. If OSV cannot be
reached the status is "not_checked" and the exit code is 3: treat every queried
package as not checked for A and B, never as clean.
"""

import argparse
import json
import math
import os
import sys
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import _common  # noqa: E402
import _lockfiles  # noqa: E402

OSV_BATCH = "https://api.osv.dev/v1/querybatch"
OSV_VULN = "https://api.osv.dev/v1/vulns/{}"
KEV_FEED = "https://www.cisa.gov/sites/default/files/feeds/known_exploited_vulnerabilities.json"
EPSS_API = "https://api.first.org/data/v1/epss?cve={}"
BATCH_SIZE = 500
EPSS_CHUNK = 80


def cvss3_base_score(vector):
    """Compute a CVSS v3.x base score from its vector string. Returns None if unparseable."""
    try:
        metrics = dict(part.split(":", 1) for part in vector.split("/")[1:])
        scope_changed = metrics["S"] == "C"
        attack_vector = {"N": 0.85, "A": 0.62, "L": 0.55, "P": 0.2}[metrics["AV"]]
        complexity = {"L": 0.77, "H": 0.44}[metrics["AC"]]
        privileges = {"N": 0.85, "L": 0.68 if scope_changed else 0.62, "H": 0.5 if scope_changed else 0.27}[metrics["PR"]]
        interaction = {"N": 0.85, "R": 0.62}[metrics["UI"]]
        impact_weights = {"H": 0.56, "L": 0.22, "N": 0.0}
        confidentiality, integrity, availability = (impact_weights[metrics[key]] for key in ("C", "I", "A"))
    except (KeyError, ValueError, IndexError):
        return None
    iss = 1 - (1 - confidentiality) * (1 - integrity) * (1 - availability)
    impact = 7.52 * (iss - 0.029) - 3.25 * (iss - 0.02) ** 15 if scope_changed else 6.42 * iss
    exploitability = 8.22 * attack_vector * complexity * privileges * interaction
    if impact <= 0:
        return 0.0
    raw = min(1.08 * (impact + exploitability), 10) if scope_changed else min(impact + exploitability, 10)
    return math.ceil(raw * 10 - 1e-9) / 10


def severity_label(score):
    if score is None:
        return None
    if score >= 9.0:
        return "CRITICAL"
    if score >= 7.0:
        return "HIGH"
    if score >= 4.0:
        return "MEDIUM"
    if score > 0:
        return "LOW"
    return "NONE"


def summarize_severity(vuln):
    database = vuln.get("database_specific") or {}
    vector, score, version = None, None, None
    for entry in vuln.get("severity") or []:
        kind = entry.get("type", "")
        if kind == "CVSS_V3" and score is None:
            vector, version = entry.get("score"), "3"
            score = cvss3_base_score(vector or "")
        elif kind == "CVSS_V4" and vector is None:
            vector, version = entry.get("score"), "4"
    label = database.get("severity")
    if isinstance(label, str):
        label = {"MODERATE": "MEDIUM"}.get(label.upper(), label.upper())
    else:
        label = severity_label(score)
    return {
        "label": label or "UNKNOWN",
        "cvss_score": score,
        "cvss_version": version,
        "cvss_vector": vector,
        "label_source": "advisory database" if database.get("severity") else ("computed from CVSS v3 vector" if score is not None else None),
    }


def is_malicious(vuln):
    identifiers = [vuln.get("id", "")] + list(vuln.get("aliases") or []) + list(vuln.get("related") or [])
    if any(str(identifier).startswith("MAL-") for identifier in identifiers):
        return True
    database = vuln.get("database_specific") or {}
    if "CWE-506" in (database.get("cwe_ids") or []):
        return True
    summary = (vuln.get("summary") or "").lower()
    return "malicious package" in summary or "embedded malicious code" in summary or "malware in " in summary


def affected_for(vuln, name, ecosystem):
    wanted = _lockfiles.pypi_name(name) if ecosystem == "PyPI" else name
    matches = []
    for affected in vuln.get("affected") or []:
        package = affected.get("package") or {}
        candidate = package.get("name", "")
        if ecosystem == "PyPI":
            candidate = _lockfiles.pypi_name(candidate)
        if package.get("ecosystem", "").split(":")[0] == ecosystem and candidate == wanted:
            matches.append(affected)
    return matches


def fix_info(vuln, name, ecosystem, version):
    """Work out which affected range contains the version and where it is fixed."""
    ranges, fixed_versions, symbols = [], [], []
    containing_fix = None
    current = _common.version_key(version)
    for affected in affected_for(vuln, name, ecosystem):
        specific = affected.get("ecosystem_specific") or {}
        for imported in specific.get("imports") or []:
            for symbol in imported.get("symbols") or []:
                symbols.append(f"{imported.get('path')}.{symbol}")
        for function in specific.get("affected_functions") or []:
            symbols.append(str(function))
        for entry in affected.get("ranges") or []:
            if entry.get("type") not in ("SEMVER", "ECOSYSTEM"):
                continue
            introduced = None
            for event in entry.get("events") or []:
                if "introduced" in event:
                    introduced = event["introduced"]
                elif "fixed" in event or "last_affected" in event:
                    span = {"introduced": introduced, "fixed": event.get("fixed"),
                            "last_affected": event.get("last_affected")}
                    ranges.append(span)
                    if span["fixed"]:
                        fixed_versions.append(span["fixed"])
                        lower_ok = introduced in (None, "0") or _common.version_key(introduced) <= current
                        if lower_ok and current < _common.version_key(span["fixed"]):
                            containing_fix = containing_fix or span["fixed"]
                    introduced = None
            if introduced is not None:
                ranges.append({"introduced": introduced, "fixed": None, "last_affected": None})
    later = sorted({fix for fix in fixed_versions if _common.version_key(fix) > current}, key=_common.version_key)
    return {
        "fixed_in": containing_fix or (later[0] if later else None),
        "fix_available": bool(fixed_versions),
        "affected_ranges": ranges[:12],
        "affected_symbols": sorted(set(symbols))[:40],
    }


def merge_duplicates(advisories):
    """Collapse the same vulnerability reported by several databases (GHSA, PYSEC, GO, RUSTSEC)."""
    groups = []
    for advisory in advisories:
        identifiers = {advisory["id"], *advisory.get("aliases", [])}
        matched = [group for group in groups if group[0] & identifiers]
        if not matched:
            groups.append((identifiers, [advisory]))
            continue
        target = matched[0]
        target[0].update(identifiers)
        target[1].append(advisory)
        for other in matched[1:]:
            target[0].update(other[0])
            target[1].extend(other[1])
            groups.remove(other)
    merged = []
    for identifiers, members in groups:
        members.sort(key=lambda item: (not item["id"].startswith(("GHSA-", "MAL-")), item["id"]))
        primary = dict(members[0])
        if len(members) > 1:
            primary["also_reported_as"] = [member["id"] for member in members[1:]]
            primary["aliases"] = sorted(identifiers - {primary["id"]})
            primary["malicious"] = any(member.get("malicious") for member in members)
            primary["fix_available"] = any(member.get("fix_available") for member in members)
            fixes = {member["id"]: member.get("fixed_in") for member in members}
            distinct = {fix for fix in fixes.values() if fix}
            if len(distinct) > 1:
                # Databases disagree: report the highest so the recommendation clears all of them.
                primary["fixed_in"] = max(distinct, key=_common.version_key)
                primary["fixed_in_by_source"] = fixes
            elif distinct:
                primary["fixed_in"] = next(iter(distinct))
            symbols = set()
            for member in members:
                symbols.update(member.get("affected_symbols") or [])
            primary["affected_symbols"] = sorted(symbols)[:40]
            if (primary.get("severity") or {}).get("label") in (None, "UNKNOWN"):
                rated = [m["severity"] for m in members if (m.get("severity") or {}).get("label") not in (None, "UNKNOWN")]
                if rated:
                    primary["severity"] = rated[0]
        merged.append(primary)
    return merged


def collect_packages(args):
    packages = []
    for spec in args.package:
        ecosystem, name, version = _common.parse_package_spec(spec, args.ecosystem and _common.normalize_ecosystem(args.ecosystem))
        packages.append({"name": name, "version": version, "ecosystem": ecosystem, "direct": True, "dev": None})
    for path in args.lockfile:
        try:
            packages += _lockfiles.parse_lockfile(os.path.abspath(path))["packages"]
        except (ValueError, OSError) as error:
            _common.fail_usage(f"cannot parse {path}: {error}")
    if args.inventory:
        try:
            with open(args.inventory, "r", encoding="utf-8") as handle:
                inventory = json.load(handle)
        except (OSError, ValueError) as error:
            _common.fail_usage(f"cannot read inventory {args.inventory}: {error}")
        for lockfile in inventory.get("lockfiles", []):
            if "packages" not in lockfile:
                _common.fail_usage("inventory has no package lists; create it with lockfile_inventory.py --out")
            packages += lockfile["packages"]
    unique, skipped = {}, []
    for package in packages:
        if args.prod_only and package.get("dev") is True:
            continue
        if not package.get("version") or package.get("source_type") in ("git", "path", "workspace", "url"):
            skipped.append({"name": package.get("name"), "version": package.get("version"),
                            "reason": f"{package.get('source_type') or 'unversioned'} source: OSV matches registry versions only"})
            continue
        key = (package["ecosystem"], package["name"], str(package["version"]))
        merged = unique.setdefault(key, {"name": package["name"], "version": str(package["version"]),
                                         "ecosystem": package["ecosystem"], "direct": False, "dev": True})
        merged["direct"] = merged["direct"] or bool(package.get("direct"))
        # A package is dev-only only if every occurrence is dev-only.
        merged["dev"] = merged["dev"] and package.get("dev") is True
    return list(unique.values()), skipped


def query_batches(packages):
    """Return {index: [vuln ids]} for the queried packages."""
    hits = {}
    for start in range(0, len(packages), BATCH_SIZE):
        chunk = packages[start : start + BATCH_SIZE]
        queries = [{"package": {"name": p["name"], "ecosystem": p["ecosystem"]}, "version": p["version"]}
                   for p in chunk]
        pending = list(range(len(chunk)))
        while pending:
            response = _common.http_json(OSV_BATCH, payload={"queries": [queries[i] for i in pending]}, timeout=60)
            results = response.get("results") or []
            if len(results) != len(pending):
                raise _common.NotChecked("OSV returned an unexpected number of results")
            following = []
            for position, result in zip(pending, results):
                for vuln in result.get("vulns") or []:
                    hits.setdefault(start + position, []).append(vuln["id"])
                if result.get("next_page_token"):
                    queries[position]["page_token"] = result["next_page_token"]
                    following.append(position)
            pending = following
    return hits


def fetch_details(identifiers):
    details, errors = {}, []

    def fetch(identifier):
        return identifier, _common.http_json(OSV_VULN.format(identifier), timeout=30)

    with ThreadPoolExecutor(max_workers=8) as pool:
        futures = {identifier: pool.submit(fetch, identifier) for identifier in identifiers}
        for identifier, future in futures.items():
            try:
                details[identifier] = future.result()[1]
            except _common.NotChecked as error:
                errors.append(f"{identifier}: {error}")
    return details, errors


def enrich(cves):
    """Look up CISA KEV listing and EPSS scores for CVE ids. Each source fails independently."""
    kev, epss, not_checked = {}, {}, []
    if not cves:
        return kev, epss, not_checked
    try:
        catalog = _common.http_json(KEV_FEED, timeout=60)
        for entry in catalog.get("vulnerabilities") or []:
            if entry.get("cveID") in cves:
                kev[entry["cveID"]] = {
                    "listed": True, "date_added": entry.get("dateAdded"),
                    "ransomware_use": entry.get("knownRansomwareCampaignUse"),
                }
        kev["_checked"] = True
    except _common.NotChecked as error:
        not_checked.append(f"A (KEV): {error}")
    ordered = sorted(cves)
    try:
        for start in range(0, len(ordered), EPSS_CHUNK):
            response = _common.http_json(EPSS_API.format(",".join(ordered[start : start + EPSS_CHUNK])), timeout=30)
            for entry in response.get("data") or []:
                epss[entry["cve"]] = {"score": float(entry["epss"]), "percentile": float(entry["percentile"]),
                                      "date": entry.get("date")}
        epss["_checked"] = True
    except (_common.NotChecked, KeyError, ValueError) as error:
        not_checked.append(f"A (EPSS): {error}")
    return kev, epss, not_checked


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--package", action="append", default=[], metavar="ECOSYSTEM:NAME@VERSION")
    parser.add_argument("--ecosystem", help="default ecosystem for --package specs without a prefix")
    parser.add_argument("--lockfile", action="append", default=[])
    parser.add_argument("--inventory", help="full inventory JSON written by lockfile_inventory.py --out")
    parser.add_argument("--prod-only", action="store_true")
    parser.add_argument("--enrich", action="store_true", help="add CISA KEV and EPSS data for each CVE")
    parser.add_argument("--offline", action="store_true", help="make no network calls; report not_checked")
    parser.add_argument("--out", help="write the full JSON here (must be outside the repo)")
    args = parser.parse_args()

    if not (args.package or args.lockfile or args.inventory):
        _common.fail_usage("give --package, --lockfile or --inventory")
    packages, skipped = collect_packages(args)
    base = {"queried": len(packages), "skipped": skipped, "source": "api.osv.dev"}

    if args.offline:
        _common.emit({"status": "not_checked", "reason": "offline mode: OSV was not queried",
                      "not_checked": ["A: offline mode", "B: offline mode"], **base}, args.out)
        if args.out:
            _common.emit({"status": "not_checked", "reason": "offline mode", "full_results": args.out, **base})
        sys.exit(_common.EXIT_NOT_CHECKED)

    try:
        hits = query_batches(packages)
    except _common.NotChecked as error:
        payload = {"status": "not_checked", "reason": str(error),
                   "not_checked": [f"A: {error}", f"B: {error}"], **base}
        _common.emit(payload, args.out)
        if args.out:
            _common.emit(payload)
        sys.exit(_common.EXIT_NOT_CHECKED)

    identifiers = sorted({identifier for ids in hits.values() for identifier in ids})
    details, errors = fetch_details(identifiers)
    cves = set()
    for vuln in details.values():
        cves |= {alias for alias in [vuln.get("id", "")] + list(vuln.get("aliases") or []) if alias.startswith("CVE-")}
    kev, epss, not_checked = enrich(cves) if args.enrich else ({}, {}, [])
    if not args.enrich:
        not_checked.append("A (KEV/EPSS): not requested; rerun with --enrich")

    vulnerable, withdrawn = [], 0
    for index, ids in sorted(hits.items()):
        package = packages[index]
        advisories = []
        for identifier in ids:
            vuln = details.get(identifier)
            if vuln is None:
                advisories.append({"id": identifier, "detail": "not_checked: advisory detail could not be fetched"})
                continue
            if vuln.get("withdrawn"):
                withdrawn += 1
                continue
            aliases = list(vuln.get("aliases") or [])
            advisory_cves = [alias for alias in [identifier] + aliases if alias.startswith("CVE-")]
            advisory = {
                "id": identifier,
                "aliases": aliases,
                "malicious": is_malicious(vuln),
                "summary": (vuln.get("summary") or (vuln.get("details") or "")[:200]).strip(),
                "severity": summarize_severity(vuln),
                "published": vuln.get("published"),
                "modified": vuln.get("modified"),
                "url": f"https://osv.dev/vulnerability/{identifier}",
            }
            advisory.update(fix_info(vuln, package["name"], package["ecosystem"], package["version"]))
            if args.enrich:
                advisory["kev"] = (
                    next((kev[cve] for cve in advisory_cves if cve in kev), {"listed": False})
                    if kev.get("_checked") else "not_checked")
                scores = [epss[cve] for cve in advisory_cves if cve in epss]
                advisory["epss"] = (
                    (max(scores, key=lambda item: item["score"]) if scores else None)
                    if epss.get("_checked") else "not_checked")
            advisories.append(advisory)
        advisories = merge_duplicates(advisories)
        if advisories:
            advisories.sort(key=lambda item: (not item.get("malicious"), -(item.get("severity", {}).get("cvss_score") or 0)))
            vulnerable.append({**package, "advisories": advisories})

    payload = {
        "status": "ok" if not errors else "partial",
        **base,
        "clean": len(packages) - len(vulnerable),
        "vulnerable_packages": len(vulnerable),
        "malicious_packages": sorted(
            f"{p['name']}@{p['version']}" for p in vulnerable if any(a.get("malicious") for a in p["advisories"])),
        "withdrawn_advisories_ignored": withdrawn,
        "errors": errors,
        "not_checked": not_checked,
        "note": "fixed_in and version ordering are best-effort; confirm against the advisory before recommending a version",
        "vulnerable": vulnerable,
    }
    _common.emit(payload, args.out)
    if args.out:
        brief = dict(payload)
        brief["full_results"] = os.path.abspath(args.out)
        brief["vulnerable"] = [
            {"name": p["name"], "version": p["version"], "ecosystem": p["ecosystem"], "direct": p["direct"],
             "dev": p["dev"], "advisories": [
                 {"id": a["id"], "malicious": a.get("malicious"), "severity": (a.get("severity") or {}).get("label"),
                  "fixed_in": a.get("fixed_in")} for a in p["advisories"]]}
            for p in vulnerable]
        _common.emit(brief)
    sys.exit(_common.EXIT_OK)


if __name__ == "__main__":
    main()
