"""Bounded, non-exploitative IIS exposure check.

One ordinary GET is sent to each exact operator-allowlisted URL. Redirects,
credentials, query strings, custom headers, range probes and exploit payloads
are deliberately unsupported.
"""

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import tempfile
import time
import urllib.parse
from datetime import datetime
from pathlib import Path

from ..security import BoundaryError

USER_AGENT = "Hermes-Agentic-SOC-IIS-Vuln-Check/1.0"
MAX_TARGETS = 100
MAX_HEADER_BYTES = 64 * 1024
SAFE_COOKIE = re.compile(r"[A-Za-z0-9_.-]{1,128}")


def canonical_url(value: str) -> str:
    """Return one strict HTTP(S) URL suitable for exact allowlist matching."""
    if not isinstance(value, str) or not value or len(value) > 2048:
        raise BoundaryError("IIS check targets must be non-empty HTTP(S) URLs no longer than 2048 characters.")
    if any(ord(char) < 32 or ord(char) == 127 for char in value):
        raise BoundaryError("IIS check targets cannot contain control characters.")
    try:
        parsed = urllib.parse.urlsplit(value)
        port = parsed.port
    except ValueError:
        raise BoundaryError("IIS check target URL is malformed.") from None
    if (parsed.scheme.lower() not in {"http", "https"} or not parsed.hostname
            or parsed.username is not None or parsed.password is not None
            or parsed.query or parsed.fragment):
        raise BoundaryError("Use an HTTP(S) URL without credentials, query string or fragment.")
    host = parsed.hostname.lower()
    if any(char in host for char in "*?[]%"):
        raise BoundaryError("IIS check target hosts must be literal names or addresses; wildcards and zones are refused.")
    if port is not None and not 1 <= port <= 65535:
        raise BoundaryError("IIS check target port is invalid.")
    if ":" in host:
        host = f"[{host}]"
    default_port = 80 if parsed.scheme.lower() == "http" else 443
    netloc = host if port in (None, default_port) else f"{host}:{port}"
    path = parsed.path or "/"
    if re.search(r"%(?![0-9A-Fa-f]{2})", path):
        raise BoundaryError("IIS check URL paths contain an invalid percent escape.")
    try:
        decoded_path = urllib.parse.unquote(path, errors="strict")
    except UnicodeDecodeError:
        raise BoundaryError("IIS check URL path encoding is invalid.") from None
    if ("\\" in decoded_path or any(ord(char) < 32 or ord(char) == 127 for char in decoded_path)
            or any(segment in {".", ".."} for segment in decoded_path.split("/"))):
        raise BoundaryError("Backslashes, control characters and dot segments are not accepted in IIS check URL paths.")
    return urllib.parse.urlunsplit((parsed.scheme.lower(), netloc, path, "", ""))


def allowed_target(target: str, configured: object) -> str:
    if not isinstance(configured, list) or not configured or len(configured) > MAX_TARGETS:
        raise BoundaryError("iis_scan_targets must be a non-empty operator-configured list of exact URLs.")
    if not all(isinstance(item, str) for item in configured):
        raise BoundaryError("iis_scan_targets contains an invalid entry.")
    canonical = canonical_url(target)
    allowlist = {canonical_url(item) for item in configured}
    if canonical not in allowlist:
        raise BoundaryError("Target is not an exact match in the operator-configured iis_scan_targets allowlist.")
    return canonical


def network_env() -> dict[str, str]:
    """Pass only proxy and CA routing required by the HTTP client."""
    allowed = {
        "HTTP_PROXY", "HTTPS_PROXY", "NO_PROXY",
        "http_proxy", "https_proxy", "no_proxy",
        "SSL_CERT_FILE", "SSL_CERT_DIR", "CURL_CA_BUNDLE",
    }
    env = {key: value for key, value in os.environ.items() if key in allowed}
    env.update({"LANG": "C", "LC_ALL": "C"})
    return env


def parse_headers(raw: bytes) -> dict[str, list[str]]:
    if len(raw) > MAX_HEADER_BYTES:
        raise BoundaryError("IIS response headers exceed the 64 KiB safety limit.")
    text = raw.decode("iso-8859-1", errors="strict").replace("\r\n", "\n")
    blocks = []
    for block in re.split(r"\n\s*\n", text):
        lines = [line for line in block.splitlines() if line.strip()]
        if lines and lines[0].upper().startswith("HTTP/"):
            blocks.append(lines)
    if not blocks:
        return {}
    headers: dict[str, list[str]] = {}
    for line in blocks[-1][1:]:
        if line[:1] in {" ", "\t"} or ":" not in line:
            continue
        name, value = line.split(":", 1)
        name = name.strip().lower()
        if re.fullmatch(r"[a-z0-9-]{1,64}", name):
            headers.setdefault(name, []).append(value.strip()[:2048])
    return headers


def first(headers: dict[str, list[str]], name: str) -> str:
    values = headers.get(name, [])
    return values[0] if values else ""


def cookie_names(headers: dict[str, list[str]]) -> set[str]:
    result = set()
    for value in headers.get("set-cookie", []):
        name = value.split(";", 1)[0].split("=", 1)[0].strip()
        if SAFE_COOKIE.fullmatch(name):
            result.add(name.lower())
    return result


def indicators(meta: dict, headers: dict[str, list[str]]) -> dict:
    server = first(headers, "server")
    powered = first(headers, "x-powered-by")
    cookies = cookie_names(headers)
    iis_match = re.search(r"Microsoft-IIS(?:/([0-9.]+))?", server, re.I)
    iis_signals = ["server_header"] if iis_match else []
    aspnet_signals = []
    if headers.get("x-aspnet-version"):
        aspnet_signals.append("x_aspnet_version")
    if headers.get("x-aspnetmvc-version"):
        aspnet_signals.append("x_aspnetmvc_version")
    if "asp.net" in powered.lower():
        aspnet_signals.append("x_powered_by_aspnet")
    if "asp.net_sessionid" in cookies:
        aspnet_signals.append("aspnet_session_cookie")
    if ".aspxauth" in cookies:
        aspnet_signals.append("aspx_auth_cookie")
    intermediary = []
    for name in ("via", "cf-ray", "x-cache", "x-served-by", "x-azure-ref", "akamai-grn"):
        if headers.get(name):
            intermediary.append(name)
    if re.search(r"cloudflare|akamai|fastly|varnish|cloudfront", server, re.I):
        intermediary.append("edge_server_header")
    http_version = str(meta.get("http_version") or "")
    alt_svc = first(headers, "alt-svc")
    return {
        "iis_observed": bool(iis_signals),
        "iis_version": iis_match.group(1) if iis_match and iis_match.group(1) else None,
        "iis_signals": iis_signals,
        "classic_aspnet_observed": bool(aspnet_signals),
        "classic_aspnet_signals": sorted(set(aspnet_signals)),
        "http2_negotiated": http_version == "2",
        "http3_negotiated": http_version == "3",
        "http3_advertised": bool(re.search(r"(?:^|[,\s])h3(?:-|=|\s|$)", alt_svc, re.I)),
        "intermediary_observed": bool(intermediary),
        "intermediary_signals": sorted(set(intermediary)),
    }


def finding(cve: str, name: str, vulnerable: bool, status: str, confidence: str,
            evidence: list[str], verification_required: bool = True) -> dict:
    return {
        "id": cve,
        "name": name,
        "vulnerable": vulnerable,
        "verdict": "VULNERABLE" if vulnerable else "NOT_VULNERABLE",
        "status": status,
        "confirmed": False,
        "confidence": confidence,
        "decision_basis": "remote_conservative_exposure_check",
        "verification_required": verification_required,
        "evidence": evidence,
    }


def classify(observed: dict) -> list[dict]:
    iis = observed["iis_observed"]
    aspnet = observed["classic_aspnet_observed"]
    affected_transport = (observed["http2_negotiated"] or observed["http3_negotiated"]
                          or observed["http3_advertised"])
    edge = observed["intermediary_observed"]
    confidence = "medium" if edge else "high"
    if iis and aspnet:
        nemes = finding("CVE-2026-142748", "NemesIIS", True,
                        "REMOTE_IIS_AND_CLASSIC_ASPNET_PATCH_UNKNOWN", confidence,
                        ["iis_observed", "classic_aspnet_observed"])
    elif iis or aspnet:
        nemes = finding("CVE-2026-142748", "NemesIIS", True,
                        "REMOTE_AFFECTED_PLATFORM_ASSUMED_PATCH_UNKNOWN", "low",
                        ["iis_observed" if iis else "classic_aspnet_observed"])
    else:
        nemes = finding("CVE-2026-142748", "NemesIIS", False,
                        "REQUIRED_PLATFORM_NOT_OBSERVED", "low", [])
    if iis and affected_transport:
        bleed = finding("CVE-2026-145705", "iis2bleed", True,
                        "REMOTE_IIS_AND_HTTP2_OR_HTTP3_PATCH_UNKNOWN", confidence,
                        ["iis_observed", "http2_or_http3_observed"])
    elif iis:
        bleed = finding("CVE-2026-145705", "iis2bleed", False,
                        "AFFECTED_TRANSPORT_NOT_OBSERVED", "medium" if not edge else "low",
                        ["iis_observed", "http1_only_observed"])
    else:
        bleed = finding("CVE-2026-145705", "iis2bleed", False,
                        "HTTP_SYS_NOT_OBSERVED", "low",
                        ["http2_or_http3_observed"] if affected_transport else [])
    return [nemes, bleed]


def _curl() -> str:
    executable = shutil.which("curl")
    if not executable:
        raise BoundaryError("curl with HTTP/2 support is required for the IIS exposure check.")
    probe = subprocess.run([executable, "--version"], env=network_env(), stdin=subprocess.DEVNULL,
                           capture_output=True, timeout=5, check=False)
    first_line = probe.stdout.splitlines()[0] if probe.stdout else b""
    if probe.returncode or b"HTTP2" not in probe.stdout.upper() or b"curl " not in first_line:
        raise BoundaryError("Installed curl could not be verified with HTTP/2 support.")
    return executable


def scan_one(target: str, timeout: int) -> dict:
    executable = _curl()
    started = time.monotonic()
    with tempfile.TemporaryDirectory(prefix="agentic-soc-iis-") as temporary:
        header_path = Path(temporary) / "headers"
        argv = [
            executable, "--silent", "--show-error", "--http2",
            "--proto", "=http,https", "--connect-timeout", str(min(timeout, 10)),
            "--max-time", str(timeout), "--max-filesize", "131072",
            "--user-agent", USER_AGENT, "--header", "Accept: */*",
            "--dump-header", str(header_path), "--output", os.devnull,
            "--write-out", "%{json}", target,
        ]
        process = subprocess.run(argv, env=network_env(), stdin=subprocess.DEVNULL,
                                 capture_output=True, timeout=timeout + 2, check=False)
        try:
            meta = json.loads(process.stdout) if process.stdout else {}
        except (json.JSONDecodeError, UnicodeDecodeError):
            meta = {}
        raw_headers = header_path.read_bytes() if header_path.is_file() else b""
    response_code = int(meta.get("response_code") or 0)
    reachable = bool(response_code or raw_headers)
    if not reachable:
        return {
            "ok": False,
            "schema_version": "1.0",
            "scan_status": "INCOMPLETE",
            "target": target,
            "method": "REMOTE_NON_EXPLOITATIVE_GET",
            "summary": {"vulnerable": False, "verdict": "NOT_VULNERABLE", "confirmed": False},
            "findings": [
                finding("CVE-2026-142748", "NemesIIS", False, "UNREACHABLE", "low", []),
                finding("CVE-2026-145705", "iis2bleed", False, "UNREACHABLE", "low", []),
            ],
            "network": {"reachable": False, "curl_exit_code": process.returncode,
                        "duration_ms": round((time.monotonic() - started) * 1000)},
            "limitations": ["No response was obtained; NOT_VULNERABLE means not exposed from this scanner vantage point, not patched."],
        }
    observed = indicators(meta, parse_headers(raw_headers))
    findings = classify(observed)
    vulnerable = any(item["vulnerable"] for item in findings)
    return {
        "ok": True,
        "schema_version": "1.0",
        "scan_status": "COMPLETE",
        "target": target,
        "method": "REMOTE_NON_EXPLOITATIVE_GET",
        "summary": {"vulnerable": vulnerable,
                    "verdict": "VULNERABLE" if vulnerable else "NOT_VULNERABLE",
                    "confirmed": False},
        "findings": findings,
        "network": {
            "reachable": True,
            "status_code": response_code,
            "http_version": str(meta.get("http_version") or "") or None,
            "curl_exit_code": process.returncode,
            "duration_ms": round((time.monotonic() - started) * 1000),
        },
        "indicators": observed,
        "limitations": [
            "The remote binary verdict is an exposure-management decision, not proof of exploitation.",
            "A VULNERABLE remote verdict assumes an unpatched origin until the local patch check proves otherwise.",
            "A reverse proxy can hide or replace origin behavior.",
            "No redirect, range request, malformed path, memory-disclosure probe or RCE payload was sent.",
        ],
    }


def check(target: str, configured_targets: object, timeout: object, execute: bool = False) -> dict:
    canonical = allowed_target(target, configured_targets)
    if isinstance(timeout, bool) or not isinstance(timeout, int):
        raise BoundaryError("iis_scan_timeout must be an integer.")
    timeout = max(2, min(timeout, 60))
    if not execute:
        return {
            "ok": True,
            "dry_run": True,
            "target": canonical,
            "method": "REMOTE_NON_EXPLOITATIVE_GET",
            "requires_human_approval": True,
            "request_count": 1,
            "redirects_followed": False,
        }
    return scan_one(canonical, timeout)


def _pairs(items):
    result = {}
    for key, value in items:
        if key in result:
            raise BoundaryError("Duplicate JSON keys make IIS patch evidence ambiguous.")
        result[key] = value
    return result


def _version(value: object) -> tuple[int, int, int, int]:
    if not isinstance(value, str) or not re.fullmatch(r"\d{1,5}(?:\.\d{1,5}){3}", value):
        raise BoundaryError("IIS patch evidence contains an invalid four-part version.")
    return tuple(int(part) for part in value.split("."))


def _nemes_threshold(version: tuple[int, int, int, int], os_build: int) -> tuple[int, int, int, int] | None:
    if version[:3] == (2, 0, 50727):
        if os_build == 14393:
            return (2, 0, 50727, 8990)
        if os_build == 17763:
            return (2, 0, 50727, 9077)
        return (2, 0, 50727, 9192)
    if version[0] == 4:
        if os_build == 26300 and version[1] == 8 and version[2] >= 9000:
            return (4, 8, 10011, 0)
        if version[1] == 8 and version[2] >= 9000:
            return (4, 8, 9366, 0)
        if version[1] == 8 and version[2] >= 4000:
            return (4, 8, 4813, 0)
        return (4, 7, 4152, 0)
    return None


def _iis2_fixed_revision(product_name: str, build: int) -> tuple[int, str] | None:
    server = "server" in product_name.lower()
    table = {
        20348: (6016, "KB5133464"),
        17763: (9623, "KB5134640"),
        26200: (10248, "KB5135566"),
        26300: (10248, "KB5135566"),
        28000: (3779, "KB5135564"),
        19044: (7940, "KB5134642"),
        19045: (7940, "KB5134642"),
    }
    if build == 26100:
        # MSRC also lists the lower fixed Hotpatch builds. Any later revision
        # on the same servicing branch supersedes that fix.
        return ((33917, "KB5134633 (Hotpatch) or KB5134635") if server else
                (10185, "KB5135659 (Hotpatch) or KB5135566"))
    return table.get(build)


def _local_finding(cve: str, name: str, vulnerable: bool, confirmed: bool,
                   status: str, evidence: list[str], remediation: str) -> dict:
    return {
        "id": cve,
        "name": name,
        "vulnerable": vulnerable,
        "verdict": "VULNERABLE" if vulnerable else "NOT_VULNERABLE",
        "confirmed": confirmed,
        "status": status,
        "confidence": "high" if confirmed else "low",
        "decision_basis": "local_read_only_patch_and_configuration_state",
        "verification_required": not confirmed,
        "evidence": evidence,
        "remediation": remediation,
    }


def assess_local_evidence(raw: bytes) -> dict:
    """Recompute both verdicts from the bundled collector's raw fields."""
    if len(raw) > 1024 * 1024:
        raise BoundaryError("IIS local evidence exceeds the 1 MiB limit.")
    try:
        data = json.loads(raw.decode("utf-8-sig"), object_pairs_hook=_pairs,
                          parse_constant=lambda _: (_ for _ in ()).throw(ValueError()))
    except (UnicodeDecodeError, json.JSONDecodeError, ValueError, RecursionError):
        raise BoundaryError("IIS local evidence is not strict UTF-8 JSON.") from None
    required = {"schema_version", "collector", "timestamp", "platform", "iis", "system_web_versions", "pending_restart"}
    if not isinstance(data, dict) or set(data) != required:
        raise BoundaryError("IIS local evidence fields do not match the collector contract.")
    if data["schema_version"] != "1.0" or data["collector"] != "Get-IISDecember2026Evidence.ps1":
        raise BoundaryError("Unsupported IIS local evidence collector or schema version.")
    if not isinstance(data["timestamp"], str) or len(data["timestamp"]) > 64:
        raise BoundaryError("IIS local evidence timestamp is invalid.")
    try:
        if datetime.fromisoformat(data["timestamp"].replace("Z", "+00:00")).tzinfo is None:
            raise ValueError
    except ValueError:
        raise BoundaryError("IIS local evidence timestamp must be timezone-aware ISO 8601.") from None
    platform, iis = data["platform"], data["iis"]
    if (not isinstance(platform, dict) or set(platform) != {"product_name", "build", "revision"}
            or not isinstance(platform["product_name"], str) or not platform["product_name"].strip()
            or len(platform["product_name"]) > 200
            or isinstance(platform["build"], bool) or not isinstance(platform["build"], int)
            or isinstance(platform["revision"], bool) or not isinstance(platform["revision"], int)
            or not 0 <= platform["build"] <= 100000 or not 0 <= platform["revision"] <= 1000000):
        raise BoundaryError("IIS local platform evidence is invalid.")
    expected_iis = {"installed", "classic_aspnet_present", "enable_http2_tls",
                    "enable_http2_cleartext", "enable_http3"}
    if (not isinstance(iis, dict) or set(iis) != expected_iis
            or not isinstance(iis["installed"], bool) or not isinstance(iis["classic_aspnet_present"], bool)
            or any(not (iis[key] is None or (type(iis[key]) is int and iis[key] in (0, 1)))
                   for key in expected_iis - {"installed", "classic_aspnet_present"})
            or not isinstance(data["pending_restart"], bool)
            or not isinstance(data["system_web_versions"], list)
            or len(data["system_web_versions"]) > 32):
        raise BoundaryError("IIS local feature evidence is invalid.")
    versions = [_version(value) for value in data["system_web_versions"]]
    build, revision = platform["build"], platform["revision"]

    if not iis["installed"] or not iis["classic_aspnet_present"]:
        nemes = _local_finding("CVE-2026-142748", "NemesIIS", False, True,
                               "CLASSIC_ASPNET_NOT_PRESENT", ["local_feature_state"],
                               "No CVE-specific remediation required for this host state.")
    elif build in {9200, 9600}:
        nemes = _local_finding("CVE-2026-142748", "NemesIIS", True, True,
                               "AFFECTED_NO_VENDOR_FIX_LISTED", ["unsupported_windows", "classic_aspnet_present"],
                               "Isolate and upgrade the unsupported Windows/IIS platform.")
    elif not versions:
        nemes = _local_finding("CVE-2026-142748", "NemesIIS", True, False,
                               "SYSTEM_WEB_VERSION_MISSING", ["classic_aspnet_present"],
                               "Repair evidence collection and verify every System.Web.dll copy.")
    else:
        comparisons = [(version, _nemes_threshold(version, build)) for version in versions]
        unknown = any(threshold is None for _, threshold in comparisons)
        old = any(threshold is not None and version < threshold for version, threshold in comparisons)
        vulnerable = old or data["pending_restart"] or unknown
        confirmed = not unknown
        status = ("SYSTEM_WEB_BELOW_FIXED_VERSION" if old else
                  "PATCHED_PENDING_RESTART" if data["pending_restart"] else
                  "UNRECOGNIZED_SYSTEM_WEB_VERSION" if unknown else "PATCHED")
        nemes = _local_finding("CVE-2026-142748", "NemesIIS", vulnerable, confirmed, status,
                               ["system_web_versions", "pending_restart"],
                               "Install the December 2026 .NET Framework security update and restart." if vulnerable else
                               "Maintain the installed fixed .NET Framework build.")

    fixed = _iis2_fixed_revision(platform["product_name"], build)
    transports_disabled = all(iis[key] == 0 for key in
                              ("enable_http2_tls", "enable_http2_cleartext", "enable_http3"))
    if not iis["installed"]:
        bleed = _local_finding("CVE-2026-145705", "iis2bleed", False, True,
                               "IIS_NOT_PRESENT", ["local_feature_state"],
                               "No IIS-specific remediation required for this host state.")
    elif fixed is None:
        bleed = _local_finding("CVE-2026-145705", "iis2bleed", False, True,
                               "PLATFORM_NOT_LISTED_AS_AFFECTED", ["windows_build"],
                               "Continue normal Windows servicing and verify the current MSRC affected-product list.")
    elif revision >= fixed[0]:
        vulnerable = data["pending_restart"]
        bleed = _local_finding("CVE-2026-145705", "iis2bleed", vulnerable, True,
                               "PATCHED_PENDING_RESTART" if vulnerable else "PATCHED",
                               ["windows_build", fixed[1], "pending_restart"],
                               "Restart, then rerun the collector." if vulnerable else
                               "Maintain the installed fixed Windows build.")
    elif transports_disabled:
        bleed = _local_finding("CVE-2026-145705", "iis2bleed", False, True,
                               "MITIGATED_UNPATCHED", ["http2_and_http3_explicitly_disabled"],
                               f"Install {fixed[1]}; transport disablement is a temporary mitigation.")
    else:
        bleed = _local_finding("CVE-2026-145705", "iis2bleed", True, True,
                               "WINDOWS_BUILD_BELOW_FIXED_VERSION", ["windows_build", "affected_transport_not_disabled"],
                               f"Install {fixed[1]} or a superseding Windows security update, then restart.")

    findings = [nemes, bleed]
    vulnerable = any(item["vulnerable"] for item in findings)
    confirmed = all(item["confirmed"] for item in findings)
    return {
        "ok": True,
        "schema_version": "1.0",
        "assessment": "LOCAL_READ_ONLY_CONFIRMATION",
        "summary": {
            "vulnerable": vulnerable,
            "verdict": "VULNERABLE" if vulnerable else "NOT_VULNERABLE",
            "confirmed": confirmed,
        },
        "findings": findings,
        "source": {
            "collector": data["collector"],
            "timestamp": data["timestamp"],
            "windows_build": f"{build}.{revision}",
        },
        "limitations": [
            "Confirmation is based on local patch and configuration state, not exploit execution.",
            "This assessment does not establish whether the host was compromised before remediation.",
        ],
    }
