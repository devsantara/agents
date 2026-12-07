#!/usr/bin/env python3
"""Validate a verdicts.json file against the deps-audit contract (schema_version 1).

    python3 -I validate_verdicts.py path/to/verdicts.json

Checks the shape documented in references/verdicts.schema.json plus the rules a
JSON Schema cannot express, such as fail-closed: a package whose known
vulnerability (A) or known-malicious (B) check did not run may not be SAFE.
Exit 0 when valid, 1 when not. Reads one file; writes nothing.
"""

import datetime
import json
import re
import sys

SCHEMA_VERSION = 1
MODES = ("audit", "gate", "diff")
VERDICTS = ("SAFE", "REVIEW", "BLOCK")
CHECKS = ("A", "B", "C", "D", "E", "F", "G")
PRIORITIES = ("P0", "P1", "P2", "P3")
ECOSYSTEMS = ("npm", "pypi", "go", "cargo")
NOT_CHECKED = re.compile(r"^([A-G])\b")


def is_text(value):
    return isinstance(value, str) and value.strip() != ""


def validate(data):
    errors = []

    def need(condition, message):
        if not condition:
            errors.append(message)
        return condition

    if not need(isinstance(data, dict), "top level must be an object"):
        return errors
    need(data.get("schema_version") == SCHEMA_VERSION,
         f"schema_version must be {SCHEMA_VERSION}, got {data.get('schema_version')!r}")
    need(data.get("mode") in MODES, f"mode must be one of {MODES}, got {data.get('mode')!r}")
    generated = data.get("generated_at")
    if need(is_text(generated), "generated_at must be an ISO 8601 string"):
        try:
            datetime.datetime.fromisoformat(generated.replace("Z", "+00:00"))
        except ValueError:
            errors.append(f"generated_at is not ISO 8601: {generated!r}")
    packages = data.get("packages")
    if not need(isinstance(packages, list), "packages must be an array"):
        return errors

    for index, package in enumerate(packages):
        where = f"packages[{index}]"
        if not need(isinstance(package, dict), f"{where} must be an object"):
            continue
        label = f"{where} ({package.get('name')})"
        for field in ("name", "ecosystem", "from", "to", "verdict", "fallback_version", "findings", "not_checked"):
            need(field in package, f"{label}: missing required field {field!r}")
        need(is_text(package.get("name")), f"{label}: name must be a non-empty string")
        need(package.get("ecosystem") in ECOSYSTEMS,
             f"{label}: ecosystem must be one of {ECOSYSTEMS}, got {package.get('ecosystem')!r}")
        for field in ("from", "to", "fallback_version"):
            value = package.get(field)
            need(value is None or is_text(value), f"{label}: {field} must be a string or null")
        need(is_text(package.get("to")) or is_text(package.get("from")),
             f"{label}: at least one of from/to must be a version")
        verdict = package.get("verdict")
        need(verdict in VERDICTS, f"{label}: verdict must be one of {VERDICTS}, got {verdict!r}")

        findings = package.get("findings")
        max_priority = None
        has_malicious = False
        if need(isinstance(findings, list), f"{label}: findings must be an array"):
            for position, finding in enumerate(findings):
                spot = f"{label}.findings[{position}]"
                if not need(isinstance(finding, dict), f"{spot} must be an object"):
                    continue
                need(finding.get("check") in CHECKS, f"{spot}: check must be one of A-G, got {finding.get('check')!r}")
                identifier = finding.get("id")
                need("id" in finding and (identifier is None or is_text(identifier)), f"{spot}: id must be a string or null")
                need(finding.get("priority") in PRIORITIES,
                     f"{spot}: priority must be P0-P3, got {finding.get('priority')!r}")
                need(is_text(finding.get("summary")), f"{spot}: summary must be a non-empty string")
                need(is_text(finding.get("evidence")), f"{spot}: evidence must be a non-empty string")
                if finding.get("priority") in PRIORITIES and finding.get("check") != "G":
                    rank = PRIORITIES.index(finding["priority"])
                    max_priority = rank if max_priority is None else min(max_priority, rank)
                if finding.get("check") == "B":
                    has_malicious = True

        not_checked = package.get("not_checked")
        unchecked_letters = set()
        if need(isinstance(not_checked, list), f"{label}: not_checked must be an array"):
            for position, item in enumerate(not_checked):
                match = NOT_CHECKED.match(item) if isinstance(item, str) else None
                if need(match is not None,
                        f"{label}.not_checked[{position}]: must start with a check letter A-G then the reason"):
                    unchecked_letters.add(match.group(1))

        if verdict == "SAFE":
            need(not unchecked_letters & {"A", "B"},
                 f"{label}: fail-closed violated - verdict SAFE while check A or B is not_checked")
            need(max_priority is None or max_priority >= 3,
                 f"{label}: verdict SAFE but a finding other than policy (G) is above low priority (P3)")
        if has_malicious:
            need(verdict == "BLOCK", f"{label}: a check B (known-malicious) finding requires verdict BLOCK")
        if verdict == "BLOCK":
            need(bool(findings), f"{label}: BLOCK needs at least one finding with evidence")
        if verdict == "SAFE" and package.get("fallback_version") is not None:
            errors.append(f"{label}: fallback_version is only meaningful for REVIEW or BLOCK")

    for field in ("summary",):
        if field in data:
            need(isinstance(data[field], dict), f"{field} must be an object when present")
    if "not_checked" in data:
        need(isinstance(data["not_checked"], list) and all(isinstance(item, str) for item in data["not_checked"]),
             "top-level not_checked must be an array of strings when present")
    return errors


def main():
    if len(sys.argv) != 2 or sys.argv[1] in ("-h", "--help"):
        sys.stderr.write(__doc__)
        sys.exit(2)
    try:
        with open(sys.argv[1], "r", encoding="utf-8") as handle:
            data = json.load(handle)
    except (OSError, ValueError) as error:
        print(json.dumps({"valid": False, "errors": [f"cannot read JSON: {error}"]}, indent=2))
        sys.exit(1)
    errors = validate(data)
    print(json.dumps({"valid": not errors, "errors": errors,
                      "packages": len(data.get("packages", [])) if isinstance(data, dict) else 0}, indent=2))
    sys.exit(0 if not errors else 1)


if __name__ == "__main__":
    main()
