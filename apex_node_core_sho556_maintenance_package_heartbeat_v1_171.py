import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.171.0-sho556-maintenance-package-heartbeat"
LOG_FILE = "apex_node_core.log"
RECOVERY_CHECK_FILE = "apex_node_maintenance_package_recovery_v1_170.json"
DRIFT_GUARD_FILE = "apex_node_maintenance_package_drift_guard_v1_169.json"
STATUS_SUMMARY_FILE = "apex_node_maintenance_package_status_v1_162.json"
HEARTBEAT_FILE = "apex_node_maintenance_package_heartbeat_v1_171.json"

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


def emit_package_heartbeat():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    rec_d = load_json_safe(RECOVERY_CHECK_FILE)
    guard_d = load_json_safe(DRIFT_GUARD_FILE)
    sum_d = load_json_safe(STATUS_SUMMARY_FILE)

    reasons = []
    if rec_d is None:
        reasons.append(f"MISSING_OR_INVALID:{RECOVERY_CHECK_FILE}")
    elif str(rec_d.get("gate_result", "")) != "PASS":
        reasons.append(f"RECOVERY_NOT_PASS({rec_d.get('status', 'UNKNOWN')})")

    if guard_d is None:
        reasons.append(f"MISSING_OR_INVALID:{DRIFT_GUARD_FILE}")
    elif str(guard_d.get("gate_result", "")) != "PASS":
        reasons.append(f"DRIFT_GUARD_NOT_PASS({guard_d.get('status', 'UNKNOWN')})")

    if sum_d is None:
        reasons.append(f"MISSING_OR_INVALID:{STATUS_SUMMARY_FILE}")
    elif str(sum_d.get("gate_result", "")) != "PASS":
        reasons.append(f"STATUS_SUMMARY_NOT_PASS({sum_d.get('status', 'UNKNOWN')})")

    gate_result = "PASS" if len(reasons) == 0 else "FAIL"
    pulse_status = (
        "MAINTENANCE_PACKAGE_HEARTBEAT_ALIVE_HIGH_ASSURANCE"
        if gate_result == "PASS"
        else "MAINTENANCE_PACKAGE_HEARTBEAT_DEGRADED_FAIL_SAFE"
    )
    pulse_digest = sho556_digest(
        f"MAINT_PKG_HEARTBEAT:{gate_result}:{pulse_status}:{len(reasons)}:{now_str}"
    )

    short_guide = {
        "run_command": "python3 apex_node_core_sho556_maintenance_package_heartbeat_v1_171.py",
        "check_result": "Look for Gate Result : PASS and Pulse Status : MAINTENANCE_PACKAGE_HEARTBEAT_ALIVE_HIGH_ASSURANCE",
        "on_fail": "Check reasons list, run v1.169 -> v1.170, then re-run v1.171.",
    }

    hb_doc = {
        "beaten_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "gate_result": gate_result,
        "status": pulse_status,
        "steps_passed": str(sum_d.get("steps_passed", "10/10")) if sum_d else "0/10",
        "files_verified": str(guard_d.get("artifacts_matched", "7/7")) if guard_d else "0/7",
        "reason_count": len(reasons),
        "reasons": reasons,
        "short_guide": short_guide,
        "sho556_maintenance_package_heartbeat_digest": pulse_digest,
    }

    with open(HEARTBEAT_FILE, "w", encoding="utf-8") as hf:
        json.dump(hb_doc, hf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 MAINTENANCE PACKAGE HEARTBEAT ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Gate Result     : {green_text(gate_result) if gate_result == 'PASS' else red_text(gate_result)}")
    print(f"  Pulse Status    : {green_text(pulse_status) if gate_result == 'PASS' else red_text(pulse_status)}")
    print(f"  Steps Passed    : {hb_doc['steps_passed']}")
    print(f"  Files Verified  : {hb_doc['files_verified']}")
    print(f"  Reasons Count   : {len(reasons)}")
    print(f"  Heartbeat Saved : {HEARTBEAT_FILE}")
    print("=" * 78)

    if gate_result == "FAIL":
        err = f"[ERROR] Maintenance package heartbeat degraded -> {reasons}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log(
            "INFO",
            f"Maintenance package heartbeat ALIVE ({hb_doc['steps_passed']}, {hb_doc['files_verified']}) -> {HEARTBEAT_FILE}",
        )


if __name__ == "__main__":
    emit_package_heartbeat()
