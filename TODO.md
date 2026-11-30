# Open work and publication constraints

## Project and release maintenance

The repository is public. The [Apache-2.0 licence](LICENSE) covers the project code and documentation; [NOTICE](NOTICE) explains the exclusions. Publishing the repository does not authorize publication of a video, a public post or a submission on behalf of the partners.

- **Catalog:** For a new release, verify the submitted entry against the reviewed public 40-character commit SHA. A branch name or local working tree is not a reproducible pin. See [catalog submission](docs/CATALOG-SUBMISSION.md).
- **Submission materials:** Check the applicable requirements and obtain approval for the specific video, post or submission before publication. Label historical materials with the version they demonstrate.

## Confirmed publication constraints

- THOR is external. No vendor binary, signature, private rule or license is included, downloaded or sublicensed.
- The owner requested the three company logos in the documentation. Original marks and dark-background documentation panels are included with [provenance](assets/brand/README.md); this is not a general trademark or public-release grant.

## Functional roadmap

- Real integration acceptance tests across Windows, Linux and macOS.
- Signed-off read-only connector implementations and tool-specific host approvals.
- Forensic multi-source event-log correlation, provenance and full unique-entity inventory.
- Analyst-controlled ATT&CK mapping with evidence-specific rationale.
- Executable workflow runner only after explicit state, approval and recovery design.
- Customer data retention/erasure, hardened access controls and audit export.
- Threat-model review for untrusted logs and MCP results.

## Earlier THOR planning notes

Retained from the original release checklist; these entries are not a statement of current support. See the [operator guide](docs/OPERATOR-GUIDE.md) and [validation record](docs/VALIDATION.md) for the applicable build.

- **THOR verification:** Operator installs an appropriately licensed THOR Lite separately; test a bounded authorized directory and the actual installed CLI flags/output.
- THOR v3 support using version-specific fixtures; legacy CSV/text adapters kept separate.
