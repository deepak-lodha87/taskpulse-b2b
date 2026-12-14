import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.177.0-sho556-maintenance-package-audit-trail"
LOG_FILE = "apex_node_core.log"
ARCHIVE_VERIFY_FILE = "apex_node_maintenance_package_archive_verify_v1_176.json"
SEAL_VERIFY_FILE = "apex_node_maintenance_package_seal_verify_v1_174.json"
HANDOFF_FILE = "apex_node_maintenance_package_handoff_v1_172.json"
AUDIT_TRAIL_FILE = "apex_node_maintenance_package_audit_trail_v1_177.json"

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
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass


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


def build_package_audit_trail():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    arch_v = load_json_safe(ARCHIVE_VERIFY_FILE)
    seal_v = load_json_safe(SEAL_VERIFY_FILE)
    handoff_d = load_json_safe(HANDOFF_FILE)

    sources = [
        ("v1.172_handoff", HANDOFF_FILE, handoff_d),
        ("v1.174_seal_verify", SEAL_VERIFY_FILE, seal_v),
        ("v1.176_archive_verify", ARCHIVE_VERIFY_FILE, arch_v),
    ]

    reasons = []
    trail_entries = []

    for stage_name, path, doc in sources:
        if doc is None:
            reasons.append(f"MISSING_OR_INVALID:{path}")
            trail_entries.append({
                "stage": stage_name,
                "file": path,
                "gate_result": "FAIL",
                "status": "MISSING_OR_INVALID",
            })
        else:
            g_res = str(doc.get("gate_result", "UNKNOWN"))
            st_val = str(doc.get("status", "UNKNOWN"))
            if g_res != "PASS":
                reasons.append(f"{stage_name.upper()}_NOT_PASS({st_val})")
            trail_entries.append({
                "stage": stage_name,
                "file": path,
                "gate_result": g_res,
                "status": st_val,
            })

    gate_result = "PASS" if len(reasons) == 0 else "FAIL"
    trail_status = (
        "MAINTENANCE_PACKAGE_AUDIT_TRAIL_COMPLETE_HIGH_ASSURANCE"
        if gate_result == "PASS"
        else "MAINTENANCE_PACKAGE_AUDIT_TRAIL_INCOMPLETE_FAIL_SAFE"
    )
    trail_id = "apex-node-maintenance-pkg-trail-v1.172-v1.177"
    trail_digest = sho556_digest(
        f"MAINT_PKG_AUDIT_TRAIL:{trail_id}:{gate_result}:{trail_status}:{len(trail_entries)}:{len(reasons)}:{now_str}"
    )

    short_guide = {
        "run_command": "python3 apex_node_core_sho556_maintenance_package_audit_trail_v1_177.py",
        "check_result": "Look for Gate Result : PASS and Trail Status : MAINTENANCE_PACKAGE_AUDIT_TRAIL_COMPLETE_HIGH_ASSURANCE",
        "on_fail": "Check reasons list, re-run missing/failed stage (v1.172 -> v1.176), then re-run v1.177.",
    }

    trail_doc = {
        "recorded_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "trail_id": trail_id,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "gate_result": gate_result,
        "status": trail_status,
        "entries_count": len(trail_entries),
        "trail_entries": trail_entries,
        "reason_count": len(reasons),
        "reasons": reasons,
        "short_guide": short_guide,
        "sho556_maintenance_package_audit_trail_digest": trail_digest,
    }

    with open(AUDIT_TRAIL_FILE, "w", encoding="utf-8") as tf:
        json.dump(trail_doc, tf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 MAINTENANCE PACKAGE AUDIT TRAIL ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Gate Result     : {green_text(gate_result) if gate_result == 'PASS' else red_text(gate_result)}")
    print(f"  Trail Status    : {green_text(trail_status) if gate_result == 'PASS' else red_text(trail_status)}")
    print(f"  Trail ID        : {trail_id}")
    print(f"  Entries Count   : {len(trail_entries)}")
    print(f"  Reasons Count   : {len(reasons)}")
    print(f"  Trail Saved     : {AUDIT_TRAIL_FILE}")
    print("=" * 78)

    if gate_result == "FAIL":
        err = f"[ERROR] Maintenance package audit trail incomplete -> {reasons}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log(
            "INFO",
            f"Maintenance package audit trail recorded ({trail_id}, {len(trail_entries)} stages) -> {AUDIT_TRAIL_FILE}",
        )


if __name__ == "__main__":
    build_package_audit_trail()
