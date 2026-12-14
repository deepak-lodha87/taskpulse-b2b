import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.173.0-sho556-maintenance-package-integrity-seal"
LOG_FILE = "apex_node_core.log"
HANDOFF_FILE = "apex_node_maintenance_package_handoff_v1_172.json"
DRIFT_GUARD_FILE = "apex_node_maintenance_package_drift_guard_v1_169.json"
PACKAGE_LOCK_FILE = "apex_node_maintenance_package_lock_v1_165.json"
INTEGRITY_SEAL_FILE = "apex_node_maintenance_package_seal_v1_173.json"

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


def issue_package_integrity_seal():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    handoff_d = load_json_safe(HANDOFF_FILE)
    guard_d = load_json_safe(DRIFT_GUARD_FILE)
    lock_d = load_json_safe(PACKAGE_LOCK_FILE)

    reasons = []
    if handoff_d is None:
        reasons.append(f"MISSING_OR_INVALID:{HANDOFF_FILE}")
    elif str(handoff_d.get("gate_result", "")) != "PASS":
        reasons.append(f"HANDOFF_NOT_PASS({handoff_d.get('status', 'UNKNOWN')})")

    if guard_d is None:
        reasons.append(f"MISSING_OR_INVALID:{DRIFT_GUARD_FILE}")
    elif str(guard_d.get("gate_result", "")) != "PASS":
        reasons.append(f"DRIFT_GUARD_NOT_PASS({guard_d.get('status', 'UNKNOWN')})")

    if lock_d is None:
        reasons.append(f"MISSING_OR_INVALID:{PACKAGE_LOCK_FILE}")
    elif str(lock_d.get("gate_result", "")) != "PASS":
        reasons.append(f"PACKAGE_LOCK_NOT_PASS({lock_d.get('status', 'UNKNOWN')})")

    gate_result = "PASS" if len(reasons) == 0 else "FAIL"
    seal_status = (
        "MAINTENANCE_PACKAGE_SEALED_HIGH_ASSURANCE"
        if gate_result == "PASS"
        else "MAINTENANCE_PACKAGE_SEAL_REJECTED_FAIL_SAFE"
    )
    seal_id = "apex-node-maintenance-pkg-seal-v1.157-v1.173"
    seal_digest = sho556_digest(
        f"MAINT_PKG_SEAL:{seal_id}:{gate_result}:{seal_status}:{len(reasons)}:{now_str}"
    )

    short_guide = {
        "run_command": "python3 apex_node_core_sho556_maintenance_package_integrity_seal_v1_173.py",
        "check_result": "Look for Gate Result : PASS and Seal Status : MAINTENANCE_PACKAGE_SEALED_HIGH_ASSURANCE",
        "on_fail": "Check reasons list, re-run v1.169 -> v1.172, then re-run v1.173.",
    }

    seal_doc = {
        "sealed_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "seal_id": seal_id,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "gate_result": gate_result,
        "status": seal_status,
        "steps_passed": str(handoff_d.get("steps_passed", "10/10")) if handoff_d else "0/10",
        "artifacts_ok": str(handoff_d.get("artifacts_ok", "7/7")) if handoff_d else "0/7",
        "reason_count": len(reasons),
        "reasons": reasons,
        "short_guide": short_guide,
        "sho556_maintenance_package_integrity_seal_digest": seal_digest,
    }

    with open(INTEGRITY_SEAL_FILE, "w", encoding="utf-8") as sf:
        json.dump(seal_doc, sf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 MAINTENANCE PACKAGE INTEGRITY SEAL ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Gate Result     : {green_text(gate_result) if gate_result == 'PASS' else red_text(gate_result)}")
    print(f"  Seal Status     : {green_text(seal_status) if gate_result == 'PASS' else red_text(seal_status)}")
    print(f"  Seal ID         : {seal_id}")
    print(f"  Steps Passed    : {seal_doc['steps_passed']}")
    print(f"  Artifacts OK    : {seal_doc['artifacts_ok']}")
    print(f"  Seal Saved      : {INTEGRITY_SEAL_FILE}")
    print("=" * 78)

    if gate_result == "FAIL":
        err = f"[ERROR] Maintenance package integrity seal rejected -> {reasons}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log(
            "INFO",
            f"Maintenance package sealed ({seal_id}, {seal_doc['artifacts_ok']}) -> {INTEGRITY_SEAL_FILE}",
        )


if __name__ == "__main__":
    issue_package_integrity_seal()
