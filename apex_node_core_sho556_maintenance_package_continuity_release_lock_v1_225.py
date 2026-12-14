import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.225.0-sho556-maintenance-package-continuity-release-lock"
LOG_FILE = "apex_node_core.log"
POST_AUDIT_GUARD_VERIFY_FILE = "apex_node_maintenance_package_post_audit_continuity_guard_verify_v1_224.json"
POST_AUDIT_GUARD_FILE = "apex_node_maintenance_package_post_audit_continuity_guard_v1_223.json"
AUDIT_GUARD_VERIFY_FILE = "apex_node_maintenance_package_continuity_audit_guard_verify_v1_222.json"
CONTINUITY_RELEASE_LOCK_FILE = "apex_node_maintenance_package_continuity_release_lock_v1_225.json"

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


def is_valid_hex_digest(val):
    return isinstance(val, str) and len(val) >= 32 and all(c in "0123456789abcdef" for c in val)


def lock_continuity_release():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    pagv_d = load_json_safe(POST_AUDIT_GUARD_VERIFY_FILE)
    pag_d = load_json_safe(POST_AUDIT_GUARD_FILE)
    agv_d = load_json_safe(AUDIT_GUARD_VERIFY_FILE)

    reasons = []
    release_lock_id = "apex-node-maintenance-pkg-continuity-release-lock-v1.225"

    if pagv_d is None:
        reasons.append(f"MISSING_OR_INVALID:{POST_AUDIT_GUARD_VERIFY_FILE}")
    else:
        if str(pagv_d.get("gate_result", "")) != "PASS":
            reasons.append(f"POST_AUDIT_CONTINUITY_GUARD_VERIFY_NOT_PASS({pagv_d.get('status', 'UNKNOWN')})")
        pagv_proof = str(pagv_d.get("sho556_maintenance_package_post_audit_continuity_guard_verify_proof", ""))
        if not is_valid_hex_digest(pagv_proof):
            reasons.append("INVALID_POST_AUDIT_CONTINUITY_GUARD_VERIFY_PROOF")

    if pag_d is None:
        reasons.append(f"MISSING_OR_INVALID:{POST_AUDIT_GUARD_FILE}")
    elif str(pag_d.get("gate_result", "")) != "PASS":
        reasons.append(f"POST_AUDIT_CONTINUITY_GUARD_NOT_PASS({pag_d.get('status', 'UNKNOWN')})")

    if agv_d is None:
        reasons.append(f"MISSING_OR_INVALID:{AUDIT_GUARD_VERIFY_FILE}")
    elif str(agv_d.get("gate_result", "")) != "PASS":
        reasons.append(f"CONTINUITY_AUDIT_GUARD_VERIFY_NOT_PASS({agv_d.get('status', 'UNKNOWN')})")

    gate_result = "PASS" if len(reasons) == 0 else "FAIL"
    lock_status = (
        "MAINTENANCE_PACKAGE_CONTINUITY_RELEASE_LOCKED_HIGH_ASSURANCE"
        if gate_result == "PASS"
        else "MAINTENANCE_PACKAGE_CONTINUITY_RELEASE_LOCK_BLOCKED_FAIL_SAFE"
    )
    lock_digest = sho556_digest(
        f"MAINT_PKG_CONTINUITY_RELEASE_LOCK:{release_lock_id}:{gate_result}:{lock_status}:{len(reasons)}:{now_str}"
    )

    short_guide = {
        "run_command": "python3 apex_node_core_sho556_maintenance_package_continuity_release_lock_v1_225.py",
        "check_result": "Look for Gate Result : PASS and Release Lock : MAINTENANCE_PACKAGE_CONTINUITY_RELEASE_LOCKED_HIGH_ASSURANCE",
        "on_fail": "Run v1.223 -> v1.224 so both PASS, then re-run v1.225.",
        "resume_point": "Next module after v1.225 (v1.226)",
    }

    report = {
        "locked_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "continuity_release_lock_id": release_lock_id,
        "last_completed_checkpoint": "v1.225",
        "next_planned_checkpoint": "v1.226",
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "gate_result": gate_result,
        "status": lock_status,
        "steps_passed": str(pagv_d.get("steps_passed", "10/10")) if pagv_d else "0/10",
        "artifacts_ok": str(pagv_d.get("artifacts_ok", "7/7")) if pagv_d else "0/7",
        "reason_count": len(reasons),
        "reasons": reasons,
        "short_guide": short_guide,
        "sho556_maintenance_package_continuity_release_lock_digest": lock_digest,
    }

    with open(CONTINUITY_RELEASE_LOCK_FILE, "w", encoding="utf-8") as lf:
        json.dump(report, lf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 MAINTENANCE PACKAGE CONTINUITY RELEASE LOCK ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Gate Result     : {green_text(gate_result) if gate_result == 'PASS' else red_text(gate_result)}")
    print(f"  Release Lock    : {green_text(lock_status) if gate_result == 'PASS' else red_text(lock_status)}")
    print(f"  Next Checkpoint : {report['next_planned_checkpoint']}")
    print(f"  Lock Saved      : {CONTINUITY_RELEASE_LOCK_FILE}")
    print("=" * 78)

    if gate_result == "FAIL":
        err = f"[ERROR] Maintenance package continuity release lock blocked -> {reasons}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log(
            "INFO",
            f"Maintenance package continuity release locked ({release_lock_id}, next={report['next_planned_checkpoint']}) -> {CONTINUITY_RELEASE_LOCK_FILE}",
        )


if __name__ == "__main__":
    lock_continuity_release()
