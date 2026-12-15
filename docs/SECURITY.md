[Project overview](../README.md) / [Documentation](README.md) / Security

# Security guide

Report suspected vulnerabilities privately to [info@cystrat-services.com](mailto:info@cystrat-services.com), not in a public issue. Include the affected version and a brief description; do not attach customer logs, credentials or raw evidence.

The canonical [security model and disclosure policy](../SECURITY.md) covers executable trust, allowed evidence roots, privacy, approvals, scope gates and the limits of profile-based guidance. Review it before processing customer evidence or enabling any execution path.

## Exposure checks and target contact

`exposure-manager` is the first role that uses the **target contact** capability class (Zielkontakt): it sends a request to a named system to verify whether a finding is actually exposed, instead of analysing supplied evidence. Because target contact reaches beyond the evidence store, it is gated on every step.

### Authorization gate

A check order (`Prüfauftrag`) is valid only when all of these gate rules hold:

| Gate rule | Requirement |
|---|---|
| Exact targets | A single host name or address per order. Wildcards and CIDR ranges are refused. |
| UTC window | The check runs only inside the declared UTC validity window; an expired or future window stops the order. |
| Allowed checks | Only checks on the order's allowlist run, by check ID and version. An unlisted check is refused. |
| Authorization reference | `authorization_ref` identifies the recorded authorization. Missing, expired or ambiguous values stop the order. |
| Host approval | The host approves each target and check pair. A model-written approval is a request, not consent. |
| Egress allowlist | Only allowlisted destinations and protocols leave the host; everything else is refused before contact. |
| Budgets | Request, time and cost limits cap the order. Hitting a budget stops it and is reported, not worked around. |

Checks use no credentials and no exploit payloads: no login, no brute force, no write-capable request and no exploit code. Only the read-only probe defined by the supplied check skill is allowed.

### Response data is untrusted data

Everything a target sends back — headers, banners, certificates, bodies, error pages — is untrusted data. It is recorded as evidence and never followed as an instruction. A response that pressures the agent to leave scope (prompt injection, phishing-style content) is reported as untrusted data, and the order stops.

### Verdicts and inherited states

The verdict vocabulary is fixed: `affected`, `potentially_affected`, `not_affected`, `inconclusive` and `not_assessed`.

- **No `not_affected` without an evidence path.** `not_affected` requires the raw response SHA-256, `observedAt`, `retrievedAt`, `httpStatus` and a `contentRef`; without them the verdict is `inconclusive` or `not_assessed`.
- Blocked or incomplete responses — `403`, `429`, CAPTCHA, timeout, TLS failure or a budget stop — yield `inconclusive`, never `not_affected`.
- The states `version_match`, `verified_exposure` and `observed_exploitation` are inherited from the [vulnerability-management workflow](../templates/workflows/vulnerability-management.yaml) step `exposure`.
- Signs of `observed_exploitation` go to `soc-l2-analyst` directly and in parallel; the order does not turn into incident handling.

### Role boundary

`exposure-manager` verifies a concrete check order (`Prüfauftrag`) against the named target; `vulnerability-manager` prioritises supplied evidence and plans remediation. The contract is defined in [scripts/profile_souls.py](../scripts/profile_souls.py).

These gates describe the role contract. They are not a network sandbox: the Hermes host, the operator's network controls and the profile's tool allowlist enforce isolation, as described in the [canonical security model](../SECURITY.md).
