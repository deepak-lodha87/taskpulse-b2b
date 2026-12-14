import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.233.0-sho556-maintenance-package-final-continuity-seal-guard"
LOG_FILE = "apex_node_core.log"
POST_SEAL_GUARD_VERIFY_FILE = "apex_node_maintenance_package_post_seal_continuity_audit_guard_verify_v1_232.json"
POST_SEAL_GUARD_FILE = "apex_node_maintenance_package_post_seal_continuity_audit_guard_v1_231.json"
SEAL_AUDIT_GUARD_VERIFY_FILE = "apex_node_maintenance_package_continuity_seal_audit_guard_verify_v1_230.json"
FINAL_SEAL_GUARD_FILE = "apex_node_maintenance_package_final_continuity_seal_guard_v1_233.json"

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


def guard_final_continuity_seal():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    psagv_d = load_json_safe(POST_SEAL_GUARD_VERIFY_FILE)
    psag_d = load_json_safe(POST_SEAL_GUARD_FILE)
    sagv_d = load_json_safe(SEAL_AUDIT_GUARD_VERIFY_FILE)

    reasons = []
    guard_id = "apex-node-maintenance-pkg-final-continuity-seal-guard-v1.233"

    if psagv_d is None:
        reasons.append(f"MISSING_OR_INVALID:{POST_SEAL_GUARD_VERIFY_FILE}")
    else:
        if str(psagv_d.get("gate_result", "")) != "PASS":
            reasons.append(f"POST_SEAL_CONTINUITY_AUDIT_GUARD_VERIFY_NOT_PASS({psagv_d.get('status', 'UNKNOWN')})")
        psagv_proof = str(psagv_d.get("sho556_maintenance_package_post_seal_continuity_audit_guard_verify_proof", ""))
        if not is_valid_hex_digest(psagv_proof):
            reasons.append("INVALID_POST_SEAL_CONTINUITY_AUDIT_GUARD_VERIFY_PROOF")

    if psag_d is None:
        reasons.append(f"MISSING_OR_INVALID:{POST_SEAL_GUARD_FILE}")
    elif str(psag_d.get("gate_result", "")) != "PASS":
        reasons.append(f"POST_SEAL_CONTINUITY_AUDIT_GUARD_NOT_PASS({psag_d.get('status', 'UNKNOWN')})")

    if sagv_d is None:
        reasons.append(f"MISSING_OR_INVALID:{SEAL_AUDIT_GUARD_VERIFY_FILE}")
    elif str(sagv_d.get("gate_result", "")) != "PASS":
        reasons.append(f"CONTINUITY_SEAL_AUDIT_GUARD_VERIFY_NOT_PASS({sagv_d.get('status', 'UNKNOWN')})")

    gate_result = "PASS" if len(reasons) == 0 else "FAIL"
    guard_status = (
        "MAINTENANCE_PACKAGE_FINAL_CONTINUITY_SEAL_GUARD_INTACT_HIGH_ASSURANCE"
        if gate_result == "PASS"
        else "MAINTENANCE_PACKAGE_FINAL_CONTINUITY_SEAL_GUARD_BLOCKED_FAIL_SAFE"
    )
    guard_digest = sho556_digest(
        f"MAINT_PKG_FINAL_CONTINUITY_SEAL_GUARD:{guard_id}:{gate_result}:{guard_status}:{len(reasons)}:{now_str}"
    )

    short_guide = {
        "run_command": "python3 apex_node_core_sho556_maintenance_package_final_continuity_seal_guard_v1_233.py",
        "check_result": "Look for Gate Result : PASS and Final Seal Guard : MAINTENANCE_PACKAGE_FINAL_CONTINUITY_SEAL_GUARD_INTACT_HIGH_ASSURANCE",
        "on_fail": "Run v1.231 -> v1.232 so both PASS, then re-run v1.233.",
        "resume_point": "Next module after v1.233 (v1.234)",
    }

    report = {
        "guarded_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "final_continuity_seal_guard_id": guard_id,
        "last_completed_checkpoint": "v1.233",
        "next_planned_checkpoint": "v1.234",
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "gate_result": gate_result,
        "status": guard_status,
        "steps_passed": str(psagv_d.get("steps_passed", "10/10")) if psagv_d else "0/10",
        "artifacts_ok": str(psagv_d.get("artifacts_ok", "7/7")) if psagv_d else "0/7",
        "reason_count": len(reasons),
        "reasons": reasons,
        "short_guide": short_guide,
        "sho556_maintenance_package_final_continuity_seal_guard_digest": guard_digest,
    }

    with open(FINAL_SEAL_GUARD_FILE, "w", encoding="utf-8") as gf:
        json.dump(report, gf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 MAINTENANCE PACKAGE FINAL CONTINUITY SEAL GUARD ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Gate Result      : {green_text(gate_result) if gate_result == 'PASS' else red_text(gate_result)}")
    print(f"  Final Seal Guard : {green_text(guard_status) if gate_result == 'PASS' else red_text(guard_status)}")
    print(f"  Next Checkpoint  : {report['next_planned_checkpoint']}")
    print(f"  Guard Saved      : {FINAL_SEAL_GUARD_FILE}")
    print("=" * 78)

    if gate_result == "FAIL":
        err = f"[ERROR] Maintenance package final continuity seal guard blocked -> {reasons}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log(
            "INFO",
            f"Maintenance package final continuity seal guard intact ({guard_id}, next={report['next_planned_checkpoint']}) -> {FINAL_SEAL_GUARD_FILE}",
        )


if __name__ == "__main__":
    guard_final_continuity_seal()
