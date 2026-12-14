import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.172.0-sho556-maintenance-package-session-handoff"
LOG_FILE = "apex_node_core.log"
HEARTBEAT_FILE = "apex_node_maintenance_package_heartbeat_v1_171.json"
RELEASE_VERIFY_FILE = "apex_node_maintenance_package_release_verify_v1_168.json"
AUDIT_INDEX_FILE = "apex_node_maintenance_package_audit_index_v1_164.json"
HANDOFF_FILE = "apex_node_maintenance_package_handoff_v1_172.json"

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


def generate_session_handoff():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    hb_d = load_json_safe(HEARTBEAT_FILE)
    rel_v = load_json_safe(RELEASE_VERIFY_FILE)
    audit_d = load_json_safe(AUDIT_INDEX_FILE)

    reasons = []
    if hb_d is None:
        reasons.append(f"MISSING_OR_INVALID:{HEARTBEAT_FILE}")
    elif str(hb_d.get("gate_result", "")) != "PASS":
        reasons.append(f"HEARTBEAT_NOT_PASS({hb_d.get('status', 'UNKNOWN')})")

    if rel_v is None:
        reasons.append(f"MISSING_OR_INVALID:{RELEASE_VERIFY_FILE}")
    elif str(rel_v.get("gate_result", "")) != "PASS":
        reasons.append(f"RELEASE_VERIFY_NOT_PASS({rel_v.get('status', 'UNKNOWN')})")

    if audit_d is None:
        reasons.append(f"MISSING_OR_INVALID:{AUDIT_INDEX_FILE}")
    elif str(audit_d.get("gate_result", "")) != "PASS":
        reasons.append(f"AUDIT_INDEX_NOT_PASS({audit_d.get('status', 'UNKNOWN')})")

    gate_result = "PASS" if len(reasons) == 0 else "FAIL"
    handoff_status = (
        "MAINTENANCE_PACKAGE_SESSION_HANDOFF_READY_HIGH_ASSURANCE"
        if gate_result == "PASS"
        else "MAINTENANCE_PACKAGE_SESSION_HANDOFF_BLOCKED_FAIL_SAFE"
    )
    handoff_digest = sho556_digest(
        f"MAINT_PKG_HANDOFF:{gate_result}:{handoff_status}:{len(reasons)}:{now_str}"
    )

    short_guide = {
        "run_command": "python3 apex_node_core_sho556_maintenance_package_session_handoff_v1_172.py",
        "check_result": "Look for Gate Result : PASS and apex_node_maintenance_package_handoff_v1_172.json",
        "next_session_resume": "Verify apex_node_maintenance_package_handoff_v1_172.json shows PASS, then request v1.173.",
        "on_fail": "Inspect reasons list, re-run v1.169 -> v1.170 -> v1.171, then re-run v1.172.",
    }

    handoff_doc = {
        "handed_off_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "gate_result": gate_result,
        "status": handoff_status,
        "last_verified_module": MODULE_VERSION,
        "next_planned_module": "v1.173.0",
        "steps_passed": str(hb_d.get("steps_passed", "10/10")) if hb_d else "0/10",
        "artifacts_ok": str(audit_d.get("artifacts_ok", "7/7")) if audit_d else "0/7",
        "reason_count": len(reasons),
        "reasons": reasons,
        "short_guide": short_guide,
        "sho556_maintenance_package_handoff_digest": handoff_digest,
    }

    with open(HANDOFF_FILE, "w", encoding="utf-8") as hf:
        json.dump(handoff_doc, hf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 MAINTENANCE PACKAGE SESSION HANDOFF ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Gate Result     : {green_text(gate_result) if gate_result == 'PASS' else red_text(gate_result)}")
    print(f"  Handoff Status  : {green_text(handoff_status) if gate_result == 'PASS' else red_text(handoff_status)}")
    print(f"  Steps Passed    : {handoff_doc['steps_passed']}")
    print(f"  Artifacts OK    : {handoff_doc['artifacts_ok']}")
    print(f"  Next Planned    : {handoff_doc['next_planned_module']}")
    print(f"  Handoff Saved   : {HANDOFF_FILE}")
    print("=" * 78)

    if gate_result == "FAIL":
        err = f"[ERROR] Maintenance package session handoff blocked -> {reasons}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log(
            "INFO",
            f"Maintenance package session handoff READY ({handoff_doc['steps_passed']}, {handoff_doc['artifacts_ok']}) -> {HANDOFF_FILE}",
        )


if __name__ == "__main__":
    generate_session_handoff()
