[Project overview](../README.md) / [Documentation](README.md) / Architecture

# Architecture

The native Hermes entrypoint registers nine tools, one `pre_tool_call` hook, four slash commands and the shipped namespaced skills. It performs no network or data-directory I/O at registration. It uses only documented `ctx` operations and the public `plugins.plugin_storage.plugin_data_dir` helper ([Hermes plugin API](https://hermes-agent.nousresearch.com/docs/developer-guide/plugins)).

## Data flow

```mermaid
flowchart TD
    A["Hermes tool or slash command"] --> B["Strict argument validation"]
    B --> C{"Sensitive execution?"}
    C -->|"Yes: scan or profile creation"| D["Hermes-owned human approval"]
    C -->|"No: local evidence analysis"| E["Lazy profile-scoped runtime"]
    D --> E
    E --> F["Allowed-root evidence import"]
    E --> G["Fixed-argv local THOR Filescan"]
    E --> N["Exact-allowlist one-GET IIS exposure check"]
    E --> O["Local IIS patch-evidence assessor"]
    F --> H["Strict JSON v2/v3 or NDJSON adapter"]
    G --> H
    N --> J
    O --> J
    H --> I["Exact event inventory and observation groups"]
    I --> J["Deterministic conservative policy"]
    J --> K["Private normalized.json, case.json and report.md"]
    K --> L["Minimized preview and report paths"]
    E -.-> M["Metadata-only local audit"]
    K -.-> M
    classDef host fill:#0055FF,color:#fff,stroke:#00C2FF
    classDef evidence fill:#102530,color:#fff,stroke:#00C2FF
    classDef control fill:#302510,color:#fff,stroke:#FFD600
    class A,B host
    class C,D control
    class E,F,G,H,I,J,K,L,M evidence
```

The diagram describes the normal host-mediated path, not an authorization guarantee for direct Python calls. `/thor-scan` is preview-only; scan execution must enter through the normal tool pipeline.

No LLM decides severity. No external connector is active by default. Workflow YAML files guide agents and reviewers but are not advertised as an executable runner. Root portable `plugin.json`/`mcp.json` files are omitted to avoid accidental MCP launches or duplicate skill namespaces.

## Trust boundaries

| Boundary | Control | Limitation |
|---|---|---|
| Hermes → plugin | Public registration API, strict schema and host approval | Fully trusted plugins and direct library calls are outside the approval boundary |
| Filesystem → evidence engine | Canonical allowed roots, credential-file refusal and bounded imports | Not an OS sandbox or a complete acquisition/custody system |
| Plugin → THOR | Operator-selected executable, fixed argv, minimal environment and timeout | No vendor-binary sandbox or real licensed scan validation in this build |
| Plugin → authorized IIS URL | Exact configured URL, target-bound approval, fixed curl argv, no redirects/ranges/body retention | Remote result cannot prove patch state; proxy can hide origin |
| Local collector evidence → assessor | Strict schema, allowed root, recomputed version/build verdict | Collector runs separately on Windows; no compromise assessment |
| Reports → model context | Minimized preview and private output paths | Hermes may send tool output to its configured provider |
| Future remote integrations | Proposed server-side read-only RBAC and tenant isolation | No verified live remote connector exists yet |

Read [SECURITY.md](../SECURITY.md) for the full threat boundary and the [operator guide](OPERATOR-GUIDE.md) for deployment controls.

## Module ownership

- **api:** Strict finite tool schema subset and host approval directive, with no model-controlled shell flags.
- **security:** Canonical path containment, best-effort minimisation and structural authorization-scope checks.
- **tools/thor:** Strict structured import of JSON v2 and v3, explicit version rejection, exact counts and verified local Filescan invocation for THOR 10.7 and 11.
- **tools/iis_exposure:** Exact-target remote exposure fingerprinting and deterministic local patch/configuration confirmation for the two supported IIS CVEs.
- **scoring:** Conservative provisional policy, evidence limits and case rendering.
- **runtime:** Operator configuration, private staged report publication, lazy salt and lifecycle audit with explicit post-operation audit-failure semantics.
- **tools/capabilities:** Offline inventory separating implemented functions, planned technology coverage and unverified configuration presence.
- **templates/skills:** Extensible role and technology inventory; generated mechanically from reviewable definitions.

## Compatibility and deliberate limits

Hermes v0.23.0 is the declared minimum, with integration validation against the inspected upstream revision recorded in VALIDATION.md. The actual vendor scanner is external and probed through `--version` and its full CLI help. JSON v2 and v3 are read through separate field maps because v3 is structurally distinct; JSON v1 is refused because it keeps reasons in flat `reason_N` keys ([Nextron JSON versions](https://github.com/NextronSystems/jsonlog)).

The same-host/scan/file+hash identity is conservative observation grouping, not complete forensic event correlation. Records with no stable artifact key remain separate. Human analysts validate suspicious behavior, potential duplicates, attack time, priority and business impact.
