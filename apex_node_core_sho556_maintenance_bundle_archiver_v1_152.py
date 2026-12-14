import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.152.0-sho556-maintenance-bundle-archiver"
LOG_FILE = "apex_node_core.log"
BUNDLE_FILE = "apex_node_maintenance_bundle_v1_152.json"

REQUIRED_INPUTS = {
    "snapshot_verify_v142": "apex_node_maintenance_snapshot_verify_v1_142.json",
    "cycle_verify_v147": "apex_node_maintenance_cycle_verify_v1_147.json",
    "ledger_summary_v150": "apex_node_maintenance_ledger_summary_v1_150.json",
    "ledger_summary_verify_v151": "apex_node_maintenance_ledger_summary_verify_v1_151.json",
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


def file_sha256_and_size(path):
    if not os.path.isfile(path):
        return None
    h = hashlib.sha256()
    size = 0
    with open(path, "rb") as f:
        while True:
            chunk = f.read(65536)
            if not chunk:
                break
            size += len(chunk)
            h.update(chunk)
    return {"path": path, "size": size, "sha256": h.hexdigest()}


def archive_maintenance_bundle():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    loaded = {}
    bundled_files = {}
    issues = []
    chain_heads = set()

    for key, path in REQUIRED_INPUTS.items():
        doc = load_json_safe(path)
        finfo = file_sha256_and_size(path)
        if doc is None or finfo is None:
            issues.append(f"MISSING_OR_INVALID_INPUT:{path}")
            continue
        loaded[key] = doc
        bundled_files[path] = finfo
        head = str(doc.get("verified_chain_head", ""))
        if head:
            chain_heads.add(head)

    expected_statuses = {
        "snapshot_verify_v142": "MAINTENANCE_SNAPSHOT_VERIFIED_HIGH_ASSURANCE",
        "cycle_verify_v147": "MAINTENANCE_CYCLE_VERIFIED_HIGH_ASSURANCE",
        "ledger_summary_v150": "MAINTENANCE_LEDGER_SUMMARY_READY_HIGH_ASSURANCE",
        "ledger_summary_verify_v151": "MAINTENANCE_LEDGER_SUMMARY_VERIFIED_HIGH_ASSURANCE",
    }

    for key, req_st in expected_statuses.items():
        if key in loaded:
            cur_st = str(loaded[key].get("status", ""))
            if cur_st != req_st:
                issues.append(f"STATUS_MISMATCH:{key}={cur_st}")

    if len(chain_heads) == 0:
        issues.append("MISSING_VERIFIED_CHAIN_HEAD")
        resolved_head = ""
    elif len(chain_heads) > 1:
        issues.append("CHAIN_HEAD_DIVERGENCE_IN_BUNDLE")
        resolved_head = sorted(chain_heads)[0]
    else:
        resolved_head = next(iter(chain_heads))

    has_alert = len(issues) > 0
    bundle_status = (
        "MAINTENANCE_BUNDLE_DEGRADED"
        if has_alert
        else "MAINTENANCE_BUNDLE_ARCHIVED_HIGH_ASSURANCE"
    )
    bundle_digest = sho556_digest(
        f"MAINT_BUNDLE:{bundle_status}:{resolved_head}:{len(bundled_files)}:{now_str}"
    )

    bundle_doc = {
        "archived_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "status": bundle_status,
        "verified_chain_head": resolved_head,
        "bundled_count": len(bundled_files),
        "issue_count": len(issues),
        "issues": issues,
        "bundled_files": bundled_files,
        "sho556_maintenance_bundle_digest": bundle_digest,
    }

    with open(BUNDLE_FILE, "w", encoding="utf-8") as bf:
        json.dump(bundle_doc, bf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 MAINTENANCE BUNDLE ARCHIVER ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Bundle Status   : {red_text(bundle_status) if has_alert else green_text(bundle_status)}")
    print(f"  Bundled Files   : {len(bundled_files)}")
    print(f"  SHO-556 Digest  : {bundle_digest[:44]}...")
    print(f"  Bundle Saved    : {BUNDLE_FILE}")
    print("=" * 78)

    if has_alert:
        err = f"[ERROR] Maintenance bundle archived with issues -> {issues}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log(
            "INFO",
            f"Maintenance bundle archived ({len(bundled_files)} files) -> {BUNDLE_FILE}",
        )


if __name__ == "__main__":
    archive_maintenance_bundle()
