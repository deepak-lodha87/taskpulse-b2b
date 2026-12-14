import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.209.0-sho556-maintenance-package-release-readiness-gate"
LOG_FILE = "apex_node_core.log"
LOCK_VERIFY_FILE = "apex_node_maintenance_package_continuity_lock_verify_v1_208.json"
CONTINUITY_LOCK_FILE = "apex_node_maintenance_package_continuity_lock_v1_207.json"
GUARD_VERIFY_FILE = "apex_node_maintenance_package_next_phase_guard_verify_v1_206.json"
READINESS_GATE_FILE = "apex_node_maintenance_package_release_readiness_gate_v1_209.json"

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


def evaluate_release_readiness():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    lv_d = load_json_safe(LOCK_VERIFY_FILE)
    lock_d = load_json_safe(CONTINUITY_LOCK_FILE)
    gv_d = load_json_safe(GUARD_VERIFY_FILE)

    reasons = []
    gate_id = "apex-node-maintenance-pkg-release-readiness-gate-v1.209"

    if lv_d is None:
        reasons.append(f"MISSING_OR_INVALID:{LOCK_VERIFY_FILE}")
    else:
        if str(lv_d.get("gate_result", "")) != "PASS":
            reasons.append(f"CONTINUITY_LOCK_VERIFY_NOT_PASS({lv_d.get('status', 'UNKNOWN')})")
        lv_proof = str(lv_d.get("sho556_maintenance_package_continuity_lock_verify_proof", ""))
        if not is_valid_hex_digest(lv_proof):
            reasons.append("INVALID_CONTINUITY_LOCK_VERIFY_PROOF")

    if lock_d is None:
        reasons.append(f"MISSING_OR_INVALID:{CONTINUITY_LOCK_FILE}")
    elif str(lock_d.get("gate_result", "")) != "PASS":
        reasons.append(f"CONTINUITY_LOCK_NOT_PASS({lock_d.get('status', 'UNKNOWN')})")

    if gv_d is None:
        reasons.append(f"MISSING_OR_INVALID:{GUARD_VERIFY_FILE}")
    elif str(gv_d.get("gate_result", "")) != "PASS":
        reasons.append(f"NEXT_PHASE_GUARD_VERIFY_NOT_PASS({gv_d.get('status', 'UNKNOWN')})")

    gate_result = "PASS" if len(reasons) == 0 else "FAIL"
    readiness_status = (
        "MAINTENANCE_PACKAGE_RELEASE_READY_HIGH_ASSURANCE"
        if gate_result == "PASS"
        else "MAINTENANCE_PACKAGE_RELEASE_READINESS_BLOCKED_FAIL_SAFE"
    )
    readiness_digest = sho556_digest(
        f"MAINT_PKG_RELEASE_READINESS_GATE:{gate_id}:{gate_result}:{readiness_status}:{len(reasons)}:{now_str}"
    )

    short_guide = {
        "run_command": "python3 apex_node_core_sho556_maintenance_package_release_readiness_gate_v1_209.py",
        "check_result": "Look for Gate Result : PASS and Readiness Gate : MAINTENANCE_PACKAGE_RELEASE_READY_HIGH_ASSURANCE",
        "on_fail": "Run v1.207 -> v1.208 so both PASS, then re-run v1.209.",
        "resume_point": "Next module after v1.209 (v1.210)",
    }

    report = {
        "evaluated_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "release_readiness_gate_id": gate_id,
        "last_completed_checkpoint": "v1.209",
        "next_planned_checkpoint": "v1.210",
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "gate_result": gate_result,
        "status": readiness_status,
        "steps_passed": str(lv_d.get("steps_passed", "10/10")) if lv_d else "0/10",
        "artifacts_ok": str(lv_d.get("artifacts_ok", "7/7")) if lv_d else "0/7",
        "reason_count": len(reasons),
        "reasons": reasons,
        "short_guide": short_guide,
        "sho556_maintenance_package_release_readiness_gate_digest": readiness_digest,
    }

    with open(READINESS_GATE_FILE, "w", encoding="utf-8") as rf:
        json.dump(report, rf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 MAINTENANCE PACKAGE RELEASE READINESS GATE ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Gate Result     : {green_text(gate_result) if gate_result == 'PASS' else red_text(gate_result)}")
    print(f"  Readiness Gate  : {green_text(readiness_status) if gate_result == 'PASS' else red_text(readiness_status)}")
    print(f"  Next Checkpoint : {report['next_planned_checkpoint']}")
    print(f"  Gate Saved      : {READINESS_GATE_FILE}")
    print("=" * 78)

    if gate_result == "FAIL":
        err = f"[ERROR] Maintenance package release readiness gate blocked -> {reasons}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log(
            "INFO",
            f"Maintenance package release ready ({gate_id}, next={report['next_planned_checkpoint']}) -> {READINESS_GATE_FILE}",
        )


if __name__ == "__main__":
    evaluate_release_readiness()
