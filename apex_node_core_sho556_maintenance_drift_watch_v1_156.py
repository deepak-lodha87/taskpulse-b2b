import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.156.0-sho556-maintenance-drift-watch"
LOG_FILE = "apex_node_core.log"
DRIFT_WATCH_FILE = "apex_node_maintenance_drift_watch_v1_156.json"

SOURCES = {
    "health_report_v144": "apex_node_maintenance_health_report_v1_144.json",
    "ledger_verify_v149": "apex_node_maintenance_ledger_verify_v1_149.json",
    "release_tag_v154": "apex_node_maintenance_release_v1_154.json",
    "release_verify_v155": "apex_node_maintenance_release_verify_v1_155.json",
}

RED = "\033[91m"
GREEN = "\033[92m"
CYAN = "\033[96m"
BOLD = "\033[1m"
RESET = "\033[0m"


def red_text(msg):
    return f"{RED}{BOLD}{msg}{RESET}"


def green_text(msg):
    return f"{GREEN}{msg}{RESET}"


def write_log(level, message):
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{stamp}] [{SERVER_NAME}] [{MODULE_VERSION}] [{level}] {message}"
    if level in ("ERROR", "WARN", "CRITICAL"):
        print(red_text(line))
    else:
        print(line)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def sho556_digest(material_str):
    raw = material_str.encode("utf-8")
    h1 = hashlib.sha512(b"SHO556:A:" + raw).hexdigest()
    h2 = hashlib.sha3_512(b"SHO556:B:" + raw).hexdigest()
    return (h1 + h2)[:139]


def load_json_safe(path):
    if not os.path.isfile(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else None
    except Exception:
        return None


def run_maintenance_drift_watch():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    loaded = {}
    issues = []
    chain_heads = set()

    for key, path in SOURCES.items():
        doc = load_json_safe(path)
        if doc is None:
            issues.append(f"MISSING_OR_INVALID:{path}")
            continue
        loaded[key] = doc
        head = str(doc.get("verified_chain_head", ""))
        if head:
            chain_heads.add(head)
        doc_issues = doc.get("issues", [])
        if isinstance(doc_issues, list) and len(doc_issues) > 0:
            issues.append(f"UPSTREAM_ISSUES_IN:{path}({len(doc_issues)})")

    expected_statuses = {
        "health_report_v144": "MAINTENANCE_HEALTH_OPTIMAL_HIGH_ASSURANCE",
        "ledger_verify_v149": "MAINTENANCE_LEDGER_VERIFIED_HIGH_ASSURANCE",
        "release_tag_v154": "MAINTENANCE_RELEASE_TAGGED_HIGH_ASSURANCE",
        "release_verify_v155": "MAINTENANCE_RELEASE_VERIFIED_HIGH_ASSURANCE",
    }

    for key, req_status in expected_statuses.items():
        if key in loaded:
            cur = str(loaded[key].get("status", ""))
            if cur != req_status:
                issues.append(f"STATUS_DRIFT:{key}={cur}")

    if len(chain_heads) == 0:
        issues.append("MISSING_VERIFIED_CHAIN_HEAD")
        resolved_head = ""
    elif len(chain_heads) > 1:
        issues.append("CHAIN_HEAD_DRIFT_DETECTED")
        resolved_head = sorted(chain_heads)[0]
    else:
        resolved_head = next(iter(chain_heads))

    has_drift = len(issues) > 0
    watch_status = (
        "MAINTENANCE_DRIFT_DETECTED"
        if has_drift
        else "MAINTENANCE_NO_DRIFT_HIGH_ASSURANCE"
    )
    watch_digest = sho556_digest(
        f"MAINT_DRIFT_WATCH:{watch_status}:{resolved_head}:{len(loaded)}/{len(SOURCES)}:{len(issues)}:{now_str}"
    )

    watch_doc = {
        "checked_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "status": watch_status,
        "sources_checked": f"{len(loaded)}/{len(SOURCES)}",
        "verified_chain_head": resolved_head,
        "issue_count": len(issues),
        "issues": issues,
        "sho556_maintenance_drift_watch_digest": watch_digest,
    }

    with open(DRIFT_WATCH_FILE, "w", encoding="utf-8") as wf:
        json.dump(watch_doc, wf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 MAINTENANCE DRIFT WATCH ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Watch Status    : {red_text(watch_status) if has_drift else green_text(watch_status)}")
    print(f"  Sources Checked : {len(loaded)}/{len(SOURCES)}")
    print(f"  Drift Issues    : {len(issues)}")
    print(f"  SHO-556 Digest  : {watch_digest[:44]}...")
    print(f"  Report Saved    : {DRIFT_WATCH_FILE}")
    print("=" * 78)

    if has_drift:
        err = f"[ERROR] Maintenance drift detected -> {issues}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log(
            "INFO",
            f"Maintenance drift watch clean ({len(loaded)}/{len(SOURCES)} sources intact) -> {DRIFT_WATCH_FILE}",
        )


if __name__ == "__main__":
    run_maintenance_drift_watch()
