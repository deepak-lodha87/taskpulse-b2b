import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.170.0-sho556-maintenance-package-recovery-check"
LOG_FILE = "apex_node_core.log"
DRIFT_GUARD_FILE = "apex_node_maintenance_package_drift_guard_v1_169.json"
RELEASE_VERIFY_FILE = "apex_node_maintenance_package_release_verify_v1_168.json"
PACKAGE_LOCK_FILE = "apex_node_maintenance_package_lock_v1_165.json"
RECOVERY_CHECK_FILE = "apex_node_maintenance_package_recovery_v1_170.json"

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


def check_package_recovery():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    guard_d = load_json_safe(DRIFT_GUARD_FILE)
    rel_v = load_json_safe(RELEASE_VERIFY_FILE)
    lock_d = load_json_safe(PACKAGE_LOCK_FILE)

    reasons = []
    lock_present = lock_d is not None and isinstance(lock_d.get("locked_hashes"), dict) and len(lock_d.get("locked_hashes")) > 0

    if guard_d is None:
        reasons.append(f"MISSING_OR_INVALID:{DRIFT_GUARD_FILE}")
    elif str(guard_d.get("gate_result", "")) != "PASS":
        reasons.append(f"DRIFT_GUARD_NOT_PASS({guard_d.get('status', 'UNKNOWN')})")

    if rel_v is None:
        reasons.append(f"MISSING_OR_INVALID:{RELEASE_VERIFY_FILE}")
    elif str(rel_v.get("gate_result", "")) != "PASS":
        reasons.append(f"RELEASE_VERIFY_NOT_PASS({rel_v.get('status', 'UNKNOWN')})")

    if not lock_present:
        reasons.append(f"LOCKFILE_UNAVAILABLE:{PACKAGE_LOCK_FILE}")

    if len(reasons) == 0:
        gate_result = "PASS"
        recovery_status = "RECOVERY_NOT_NEEDED_HIGH_ASSURANCE"
        recommended_action = "Package is clean and verified; continue to the next module."
    elif lock_present:
        gate_result = "FAIL"
        recovery_status = "RECOVERY_READY_FROM_LOCK_FAIL_SAFE"
        recommended_action = "Inspect reasons, run v1.158 -> v1.159 -> v1.165 -> v1.168 -> v1.169, then re-run v1.170."
    else:
        gate_result = "FAIL"
        recovery_status = "RECOVERY_REBUILD_REQUIRED_FAIL_SAFE"
        recommended_action = "Run full package chain from v1.157 -> v1.169, then re-run v1.170."

    recovery_digest = sho556_digest(
        f"MAINT_PKG_RECOVERY:{gate_result}:{recovery_status}:{len(reasons)}:{now_str}"
    )

    short_guide = {
        "run_command": "python3 apex_node_core_sho556_maintenance_package_recovery_check_v1_170.py",
        "check_result": "Look for Gate Result : PASS and Recovery Status : RECOVERY_NOT_NEEDED_HIGH_ASSURANCE",
        "on_fail": recommended_action,
    }

    rec_doc = {
        "checked_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "gate_result": gate_result,
        "status": recovery_status,
        "recommended_action": recommended_action,
        "reason_count": len(reasons),
        "reasons": reasons,
        "short_guide": short_guide,
        "sho556_maintenance_package_recovery_digest": recovery_digest,
    }

    with open(RECOVERY_CHECK_FILE, "w", encoding="utf-8") as rf:
        json.dump(rec_doc, rf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 MAINTENANCE PACKAGE RECOVERY CHECK ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Gate Result     : {green_text(gate_result) if gate_result == 'PASS' else red_text(gate_result)}")
    print(f"  Recovery Status : {green_text(recovery_status) if gate_result == 'PASS' else red_text(recovery_status)}")
    print(f"  Reasons Count   : {len(reasons)}")
    print(f"  Recovery Saved  : {RECOVERY_CHECK_FILE}")
    print("=" * 78)

    if gate_result == "FAIL":
        err = f"[ERROR] Maintenance package recovery needed -> {reasons}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log(
            "INFO",
            f"Maintenance package recovery check PASS ({recovery_status}) -> {RECOVERY_CHECK_FILE}",
        )


if __name__ == "__main__":
    check_package_recovery()
