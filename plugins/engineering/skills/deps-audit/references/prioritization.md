# Prioritization: P0–P3

Audit mode gives every finding a priority. Gate and Diff findings carry one too (the `priority` field in `verdicts.json`), though there the per-package verdict is what drives the decision.

CVSS describes how bad a vulnerability could be in the worst deployment. Priority describes how much it matters **in this project, now**. Never rank on CVSS alone: a critical-severity bug in a dev-only tool that no code path reaches is less urgent than a medium one in a request handler that is being exploited in the wild.

## What each level means

| Priority | Meaning                                                                                                                                             | Expected response                              |
| :------- | :-------------------------------------------------------------------------------------------------------------------------------------------------- | :--------------------------------------------- |
| **P0**   | Active or imminent harm: known malware in the tree, a vulnerability under active exploitation on a reachable production path, evidence of tampering | Now. Stop shipping or installing until handled |
| **P1**   | Serious and plausible: high or critical severity in production with a reachable or unknown path, or strong supply-chain red flags                   | This week                                      |
| **P2**   | Real but contained: medium severity, or high severity that is unreachable, dev-only or hard to exploit                                              | Next planned dependency update                 |
| **P3**   | Low risk or hygiene: low severity, informational signals, policy notes                                                                              | Backlog; fix opportunistically                 |

## Factors

1. **Severity.** The advisory's label (critical, high, medium, low) or CVSS base score. With no score at all (some `GO-` and `PYSEC-` entries), read the advisory and treat it as medium until you know better, saying that you did.
2. **Exploitation.**
   - **KEV listed:** known to be exploited in the wild. The strongest single signal.
   - **EPSS:** the estimated probability of exploitation in the next 30 days. At or above 0.10 (10%) is high; from 0.01 up to 0.10 is elevated; below 0.01 is background.
3. **Reachability.** Reachable (with `file:line`), not found (with what was searched), or unknown.
4. **Environment.** Production dependency or dev-only; direct or transitive.
5. **Fix available.** A fixed version exists, or it does not.

## Vulnerabilities (check A)

Start from severity, then adjust.

| Severity | Starting priority |
| :------- | :---------------- |
| Critical | P1                |
| High     | P1                |
| Medium   | P2                |
| Low      | P3                |
| Unknown  | P2, and say why   |

Adjustments, applied in this order:

- **KEV listed:** P0 when the dependency is in production and the affected code is reachable or reachability is unknown; otherwise raise one level.
- **EPSS ≥ 0.10:** raise one level. It reaches P0 only when the affected code is reachable in production.
- **Critical and reachable in production:** P0.
- **Not reachable (searched, no usages):** lower one level. Reachability with evidence confirms the starting priority; it is the absence of a path that lowers it.
- **Dev-only dependency:** lower one level. Exception: issues that hit developer machines or CI directly (malicious code, install-time execution, a build-tool vulnerability triggered by untrusted input during the build) are not lowered.
- **No fix available:** keep the priority, and change the remediation to a mitigation (below). Lack of a fix makes a finding harder, not less important.

Never lower below P3. Never lower a KEV-listed production finding below P1.

Direct versus transitive does not change priority. It changes the remediation: a transitive fix usually means upgrading the direct parent, or an override or resolution entry.

### One-line reasoning

Every finding states its reasoning in one line, naming the factors that moved it:

- `P0: critical, KEV-listed, reachable at src/upload.js:41, prod, fix in 4.2.1`
- `P0: high (CVSS 7.2), EPSS 0.21, reachable at src/render.js:7 (_.template on request input), prod, fix in 4.18.0`
- `P1: high (CVSS 7.5), EPSS 0.02, reachable at api/search.go:88, prod, fix in 0.3.8`
- `P2: high, not reachable (searched src/ for "parseQuery(", no usages), prod, fix in 2.3.1`
- `P3: medium, dev-only (jest transitive), not reachable from shipped code, fix in 29.7.1`
- `P2: severity unknown (GO-2026-5970 has no CVSS; advisory describes a DoS), reachability unknown, prod`

## Other checks

| Finding                                                                                                                                         | Priority                                                          |
| :---------------------------------------------------------------------------------------------------------------------------------------------- | :---------------------------------------------------------------- |
| **B** Known-malicious package in the tree                                                                                                       | **P0**, always                                                    |
| **F** Same version with a different integrity hash                                                                                              | P0 until explained                                                |
| **E** Confirmed malicious pattern (exfiltration, download-and-execute, backdoor)                                                                | P0                                                                |
| **E** AI-directed text together with obfuscated code                                                                                            | P0                                                                |
| **C** Provenance lost against the previous version; publisher never seen on this package                                                        | P1                                                                |
| **D** New install script with red-flag behaviour (network, credential access) that is not yet confirmed malicious                               | P1                                                                |
| **F** Unexpected registry; scope registry mismatch; unpinned git or URL source; plain HTTP source; extra index with internal names              | P1                                                                |
| **E** Unexplained code change; AI-directed text by itself; obfuscation in a package that does not normally ship it                              | P1                                                                |
| **C** Younger than the release-age setting in effect; dormant package suddenly publishing; maintainer added; repository link changed or removed | P2                                                                |
| **D** New or changed install script that looks benign (for example a native build)                                                              | P2                                                                |
| **F** Missing integrity hash; manifest and lockfile disagree; pinned git source; lockfile not committed; literal credential committed in config | P2 (a committed live credential is P1: say where, never print it) |
| **C** Deprecated, yanked, archived or unmaintained                                                                                              | P2 in production, P3 dev-only                                     |
| **C** Never had provenance; recently published with no release-age policy                                                                       | P3 (informational)                                                |
| **G** License change or conflict, low Scorecard, hygiene recommendation                                                                         | P3. G never raises a verdict                                      |

## From priority to Gate verdict

In Gate and Diff the verdict comes from the triggers in SKILL.md, not from priority arithmetic. The two stay consistent like this:

- **BLOCK** always has at least one P0 or P1 finding: malware (B), a critical or high vulnerability not fixed in the target, or confirmed malicious content.
- **REVIEW** has at least one finding above P3 that a human needs to weigh.
- **SAFE** has no finding above P3, apart from G notes, and checks A and B both ran.

Gate is deliberately stricter than Audit on vulnerabilities. A high-severity vulnerability in a version you are _about to add_ is BLOCK even when it looks unreachable, because picking a fixed version costs nothing at that moment. The same vulnerability in a version already in the tree is prioritized in Audit by the rubric above.

## Remediation wording

- **Fix exists:** name the version to target, and make it one that clears every advisory on that package: `upgrade lodash 4.17.20 → 4.18.0 or later (clears all 5 advisories)`. Hand off to `deps-upgrade`.
- **Transitive:** name the path and the lever: `via express@4.19.2 → qs@6.11.0; upgrade express to 4.21.2 or later, or add an override for qs@6.13.0`.
- **No fix:** `no fix: mitigate by …`, with something concrete: avoid the affected API, validate or limit the input that reaches it, pin to the last unaffected version, replace the package, or remove it.
- **Malicious or tampered:** remove the package, rotate any secrets that were available to the install environment, and review what ran. Do not suggest "upgrade" as the only step for malware.
