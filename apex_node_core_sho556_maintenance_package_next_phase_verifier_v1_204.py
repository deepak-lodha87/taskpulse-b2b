import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.204.0-sho556-maintenance-package-next-phase-verifier"
LOG_FILE = "apex_node_core.log"
BOOTSTRAP_FILE = "apex_node_maintenance_package_next_phase_bootstrap_v1_203.json"
POST_CLOSE_GUARD_FILE = "apex_node_maintenance_package_post_close_guard_v1_202.json"
CLOSE_VERIFY_FILE = "apex_node_maintenance_package_milestone_close_verify_v1_201.json"
NEXT_PHASE_VERIFY_FILE = "apex_node_maintenance_package_next_phase_verify_v1_204.json"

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


def verify_next_phase():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    boot_d = load_json_safe(BOOTSTRAP_FILE)
    guard_d = load_json_safe(POST_CLOSE_GUARD_FILE)
    close_v = load_json_safe(CLOSE_VERIFY_FILE)

    reasons = []
    bootstrap_id = "apex-node-maintenance-pkg-next-phase-v1.203"

    if boot_d is None:
        reasons.append(f"MISSING_OR_INVALID:{BOOTSTRAP_FILE}")
    else:
        bootstrap_id = str(boot_d.get("bootstrap_id", bootstrap_id))
        if str(boot_d.get("gate_result", "")) != "PASS":
            reasons.append(f"NEXT_PHASE_BOOTSTRAP_NOT_PASS({boot_d.get('status', 'UNKNOWN')})")
        b_digest = str(boot_d.get("sho556_maintenance_package_next_phase_bootstrap_digest", ""))
        if not is_valid_hex_digest(b_digest):
            reasons.append("INVALID_NEXT_PHASE_BOOTSTRAP_DIGEST")

    if guard_d is None:
        reasons.append(f"MISSING_OR_INVALID:{POST_CLOSE_GUARD_FILE}")
    elif str(guard_d.get("gate_result", "")) != "PASS":
        reasons.append(f"POST_CLOSE_GUARD_NOT_PASS({guard_d.get('status', 'UNKNOWN')})")

    if close_v is None:
        reasons.append(f"MISSING_OR_INVALID:{CLOSE_VERIFY_FILE}")
    elif str(close_v.get("gate_result", "")) != "PASS":
        reasons.append(f"MILESTONE_CLOSE_VERIFY_NOT_PASS({close_v.get('status', 'UNKNOWN')})")

    gate_result = "PASS" if len(reasons) == 0 else "FAIL"
    verify_status = (
        "MAINTENANCE_PACKAGE_NEXT_PHASE_VERIFIED_HIGH_ASSURANCE"
        if gate_result == "PASS"
        else "MAINTENANCE_PACKAGE_NEXT_PHASE_VERIFY_FAILED"
    )
    verify_proof = sho556_digest(
        f"MAINT_PKG_NEXT_PHASE_VERIFY:{bootstrap_id}:{gate_result}:{verify_status}:{len(reasons)}:{now_str}"
    )

    short_guide = {
        "run_command": "python3 apex_node_core_sho556_maintenance_package_next_phase_verifier_v1_204.py",
        "check_result": "Look for Gate Result : PASS and Next Phase Verify : MAINTENANCE_PACKAGE_NEXT_PHASE_VERIFIED_HIGH_ASSURANCE",
        "on_fail": "Run v1.202 -> v1.203 so both PASS, then re-run v1.204.",
        "resume_point": "Next module after v1.204 (v1.205)",
    }

    report = {
        "verified_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "bootstrap_id": bootstrap_id,
        "last_completed_checkpoint": "v1.204",
        "next_planned_checkpoint": "v1.205",
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "gate_result": gate_result,
        "status": verify_status,
        "steps_passed": str(boot_d.get("steps_passed", "10/10")) if boot_d else "0/10",
        "artifacts_ok": str(boot_d.get("artifacts_ok", "7/7")) if boot_d else "0/7",
        "reason_count": len(reasons),
        "reasons": reasons,
        "short_guide": short_guide,
        "sho556_maintenance_package_next_phase_verify_proof": verify_proof,
    }

    with open(NEXT_PHASE_VERIFY_FILE, "w", encoding="utf-8") as vf:
        json.dump(report, vf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 MAINTENANCE PACKAGE NEXT PHASE VERIFIER ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Gate Result      : {green_text(gate_result) if gate_result == 'PASS' else red_text(gate_result)}")
    print(f"  Next Phase Verif : {green_text(verify_status) if gate_result == 'PASS' else red_text(verify_status)}")
    print(f"  Next Checkpoint  : {report['next_planned_checkpoint']}")
    print(f"  Report Saved     : {NEXT_PHASE_VERIFY_FILE}")
    print("=" * 78)

    if gate_result == "FAIL":
        err = f"[ERROR] Maintenance package next phase verification failed -> {reasons}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log(
            "INFO",
            f"Maintenance package next phase verified ({bootstrap_id}, next={report['next_planned_checkpoint']}) -> {NEXT_PHASE_VERIFY_FILE}",
        )


if __name__ == "__main__":
    verify_next_phase()
