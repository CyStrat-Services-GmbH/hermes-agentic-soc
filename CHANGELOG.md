# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project
adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

The catalog installs an exact commit, so the changelog is written per release
and the released commit is the one pinned in the catalog entry.

## [Unreleased]

### Added
- `iis_exposure_check`: an exact-allowlist, host-approved, one-request exposure
  check for NemesIIS (`CVE-2026-142748`) and iis2bleed
  (`CVE-2026-145705`). It returns binary verdicts without exploit, range,
  memory-disclosure or RCE payloads.
- `iis_patch_evidence_assess` and the bundled read-only Windows PowerShell
  collector confirm the two binary verdicts from local Windows,
  `System.Web.dll`, IIS/ASP.NET, transport and restart state.
- `iis-vulnerability-check` skill and vulnerability-manager profile workflow,
  including the machine-readable `confirmed` distinction between remote
  exposure and local patch evidence.

### Security
- IIS target interaction is disabled until an operator configures exact URLs.
  Every executing call requires a target-bound Hermes approval. Redirects,
  query strings, credentials, wildcards, custom headers and extra flags are
  refused.

## [0.2.7] — 2026-11-23

### Fixed
- `thor_lite_scan` refused every current THOR build. THOR 10.7's `--help` omits
  `--jsonfile`, `--jsonv2` and `--suppresspi`, and THOR 11 renamed the flags. The
  launcher now reads `--version`, verifies `--fullhelp` (10.7) or `--help long`
  (11) and runs each version with its own flags, including `--nothordb` /
  `--no-thordb`.
- THOR's own status messages (Lite licence notice, root and Full Disk Access
  notices, match limits) counted as findings, so a clean THOR Lite scan was
  assessed "Verdächtig". They are now `record_kind: message` and never raise the
  verdict; ERROR messages still prevent a low-risk result.
- The default score band ignored THOR's alert rule. A score of 81 or more is now
  an alert only with a sub-score above 75.
- Process, event-log, file-time and reason fields are read from the names real
  JSON v2 exports use (`pid`/`created`, `event_id`/`event_channel`/`EventRecordID`,
  `file.created`, `signature.description`).

### Added
- `thor_parse` reads THOR 11 JSON v3.
- `THOR_LICENSE` is passed through to THOR, and only to THOR.
- Operator guide: how to obtain THOR Lite and its licence, and how to add
  Nextron's thor-skill and YARAHQ's yara-rule-skill as companion skills.

### Changed
- JSON v1 is refused with a hint to use `--jsonv2`, instead of being imported
  without its reasons.
- Scan paths containing `,`, `<…>`, `$` or `%` are refused; THOR would split or
  expand them.
- The THOR skills state which facts apply to THOR 10 or 11 and to Lite or full
  THOR, aligned with Nextron's thor-skill. The YARA skills point to yara-rule-skill.

- **Role split:** `soc-l2-incident-responder` is replaced by `soc-l2-analyst`
  (independent validation, scope, impact, incident recommendation) and
  `soc-incident-handler` (approval-ready response options, evidence custody,
  coordination, approval tracking). Analysis and response no longer share one
  persona or one decision right. Migration: [L2 role split](docs/MIGRATION-L2-SPLIT.md).
- **Profile contracts:** every SOUL now carries six additional contract
  sections — intake fields, owned versus not-owned decisions, an explicit
  handoff contract stating what the receiver must re-verify, and a direct
  human emergency path. The durable contract stays in the SOUL; the ordered
  procedure stays in the skill.
- **Shared method library:** five new product-neutral skills —
  `evidence-handling`, `analytical-reasoning`, `data-quality-coverage`,
  `case-handoff` and `soc-l2-investigation`. Role count 6 → 7, skill count
  39 → 44, workflow references 3 → 7.
- Every role now names exactly one leading skill. L2 and vulnerability
  management previously pointed at `alert-triage`; they now own
  `soc-l2-investigation` and `vulnerability-management`.

## [0.2.6] — 2026-11-12

### Changed
- The README opens with the line the demo video uses: *"When agentic AI goes on
the offensive, the world needs a new kind of defense."* The following paragraph
is the second sentence of the same announcement (*"Defenders don't need
another chatbot beside their security stack…"*), so README and video say the
same thing in the same words. The German README carries the translation.
- Removed the duplicated "when agentic AI goes on the offensive" wording from
the old opening paragraph.

## [0.2.5] — 2026-11-12

### Fixed
- Three README badges still described an older project: `license.svg` said
  "Pending approval" while the manifest, LICENSE and README all say Apache-2.0,
  `integrations.svg` said 21 planned instead of 25, and `hermes.svg` advertised
  0.23.1 although `requires_hermes` is `>=0.23.0`. They are the first thing a
  visitor sees on the repository page.
- Tests now derive each badge from its source of truth (`plugin.yaml` licence and
  floor, `templates/registry.yaml` count), so a badge cannot drift again without
  the suite failing.

## [0.2.4] — 2026-11-11

### Changed
- README (EN/DE), the preview badge, the integration roadmap and the 0.1.1 review
  record no longer describe the repository as private, and link the open catalog
  PR instead. The plugin README is what a reviewer sees at the pinned commit, so
  a wrong visibility claim there was a review defect, not a wording issue.

## [0.2.3] — 2026-11-11

### Added
- `## Security disclosure` in `README.md` and `README.de.md`: network, commands,
  reads outside the plugin, writes, credentials, background activity and model
  context. Rule 13 of the catalog requires this in the README, not only in
  `SECURITY.md`.
- `docs/CATALOG-SUBMISSION.md` records the submission PR and the hackathon path.

### Fixed
- `README.de.md` no longer claims the licence is awaiting approval.

## [0.2.2] — 2026-11-11

### Changed
- exploit labs is described as a confirmed supporter and cooperation partner.
  The offensive-research capability itself remains unbuilt and out of this
  release — cooperation is agreed, delivery is not.

## [0.2.1] — 2026-11-11

### Changed
- Partnership and contributor statements name companies, not people. The
  generator (`scripts/build_assets.py`, `scripts/profile_souls.py`) is the
  source for the persona footer, so it changed first and every profile SOUL was
  regenerated.

## [0.2.0] — 2026-11-11

### Changed
- **Breaking:** the shipped package is defense-only. Removed the three
  offensive/research profiles, the `authorized-research` skill, the `purple-team`
  workflow, the `soc_research_plan` tool, the `offensive_preview_enabled` config
  key and the scope checker that only that tool used. Tool count 8 → 7,
  profiles 9 → 6, skills 40 → 39, workflows 4 → 3.
- Licence changed from a placeholder to **Apache-2.0**; `NOTICE` separates the
  code and documentation from THOR binaries, signatures and brand assets.
- `requires_hermes` is `>=0.23.0`, and the package ships no `[build-system]`
  block so several profiles can install the same plugin without a uv workspace
  name collision.

### Added
- Vulnerability management as the sixth technology domain (Tenable, Qualys
  VMDR, Rapid7 InsightVM, Greenbone/OpenVAS); CyStrat SOC Suite is documented as
  the cross-domain platform instead of one of the domains.
- `docs/PLANNED-OFFENSIVE-RESEARCH.md` states what a later release will add and
  that nothing of it is present, previewable or enableable now.
- `docs/CATALOG-SUBMISSION.md` maps the catalog admission rules to evidence.

Earlier releases (v0.1.0 – v0.1.6) are documented on
[GitHub Releases](https://github.com/CyStrat-Services-GmbH/hermes-agentic-soc/releases).

[Unreleased]: https://github.com/CyStrat-Services-GmbH/hermes-agentic-soc/compare/v0.2.4...HEAD
[0.2.4]: https://github.com/CyStrat-Services-GmbH/hermes-agentic-soc/compare/v0.2.3...v0.2.4
[0.2.3]: https://github.com/CyStrat-Services-GmbH/hermes-agentic-soc/compare/v0.2.2...v0.2.3
[0.2.2]: https://github.com/CyStrat-Services-GmbH/hermes-agentic-soc/compare/v0.2.1...v0.2.2
[0.2.1]: https://github.com/CyStrat-Services-GmbH/hermes-agentic-soc/compare/v0.2.0...v0.2.1
[0.2.0]: https://github.com/CyStrat-Services-GmbH/hermes-agentic-soc/compare/v0.1.6...v0.2.0
