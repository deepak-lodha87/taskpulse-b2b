import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.143.0-sho556-maintenance-audit-summary"
LOG_FILE = "apex_node_core.log"
AUDIT_SUMMARY_FILE = "apex_node_maintenance_audit_summary_v1_143.json"

STAGE_FILES = {
    "final_seal_v137": "apex_node_final_readiness_seal_v1_137.json",
    "final_seal_verify_v138": "apex_node_final_readiness_seal_verify_v1_138.json",
    "maintenance_guard_v139": "apex_node_stable_state_maintenance_v1_139.json",
    "maintenance_verify_v140": "apex_node_maintenance_guard_verify_v1_140.json",
    "snapshot_archive_v141": "apex_node_maintenance_snapshot_v1_141.json",
    "snapshot_verify_v142": "apex_node_maintenance_snapshot_verify_v1_142.json",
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


def file_sha256(path):
    if not os.path.isfile(path):
        return None
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            chunk = f.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def build_maintenance_audit_summary():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    loaded = {}
    stage_states = {}
    issues = []
    chain_heads = set()

    for stage_key, path in STAGE_FILES.items():
        doc = load_json_safe(path)
        fhash = file_sha256(path)
        if doc is None or fhash is None:
            issues.append(f"MISSING_OR_INVALID_STAGE_FILE:{path}")
            stage_states[stage_key] = {"file": path, "present": False, "sha256": None, "status": "MISSING"}
            continue
        loaded[stage_key] = doc
        st = str(doc.get("status") or doc.get("final_status") or "UNKNOWN")
        head = str(doc.get("verified_chain_head") or doc.get("final_verified_chain_head") or "")
        if head:
            chain_heads.add(head)
        stage_states[stage_key] = {
            "file": path,
            "present": True,
            "sha256": fhash,
            "status": st,
            "verified_chain_head": head,
        }

    expected_ok = {
        "final_seal_v137": "FINAL_READINESS_SEAL_LOCKED_HIGH_ASSURANCE",
        "final_seal_verify_v138": "FINAL_READINESS_SEAL_VERIFIED_HIGH_ASSURANCE",
        "maintenance_guard_v139": "STABLE_STATE_MAINTENANCE_ACTIVE",
        "maintenance_verify_v140": "MAINTENANCE_GUARD_VERIFIED_HIGH_ASSURANCE",
        "snapshot_archive_v141": "MAINTENANCE_SNAPSHOT_ARCHIVED_HIGH_ASSURANCE",
        "snapshot_verify_v142": "MAINTENANCE_SNAPSHOT_VERIFIED_HIGH_ASSURANCE",
    }

    healthy_stages = 0
    for key, req_status in expected_ok.items():
        cur_st = stage_states.get(key, {}).get("status", "")
        if cur_st == req_status:
            healthy_stages += 1
        else:
            issues.append(f"STAGE_STATUS_MISMATCH:{key}={cur_st}")

    if len(chain_heads) == 0:
        issues.append("NO_VERIFIED_CHAIN_HEAD")
        resolved_head = ""
    elif len(chain_heads) > 1:
        issues.append("CHAIN_HEAD_DIVERGENCE_ACROSS_STAGES")
        resolved_head = sorted(chain_heads)[0]
    else:
        resolved_head = next(iter(chain_heads))

    has_alert = len(issues) > 0
    summary_status = (
        "MAINTENANCE_AUDIT_DEGRADED"
        if has_alert
        else "MAINTENANCE_AUDIT_HEALTHY_HIGH_ASSURANCE"
    )
    summary_digest = sho556_digest(
        f"MAINT_AUDIT:{summary_status}:{resolved_head}:{healthy_stages}/{len(STAGE_FILES)}:{now_str}"
    )

    summary_doc = {
        "audited_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "status": summary_status,
        "stages_healthy": f"{healthy_stages}/{len(STAGE_FILES)}",
        "verified_chain_head": resolved_head,
        "issue_count": len(issues),
        "issues": issues,
        "stages": stage_states,
        "sho556_maintenance_audit_digest": summary_digest,
    }

    with open(AUDIT_SUMMARY_FILE, "w", encoding="utf-8") as af:
        json.dump(summary_doc, af, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 MAINTENANCE AUDIT SUMMARY ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Audit Status    : {red_text(summary_status) if has_alert else green_text(summary_status)}")
    print(f"  Stages Healthy  : {healthy_stages}/{len(STAGE_FILES)}")
    print(f"  SHO-556 Digest  : {summary_digest[:44]}...")
    print(f"  Summary Saved   : {AUDIT_SUMMARY_FILE}")
    print("=" * 78)

    if has_alert:
        err = f"[ERROR] Maintenance audit summary degraded -> {issues}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log(
            "INFO",
            f"Maintenance audit summary healthy ({healthy_stages}/{len(STAGE_FILES)} stages) -> {AUDIT_SUMMARY_FILE}",
        )


if __name__ == "__main__":
    build_maintenance_audit_summary()
