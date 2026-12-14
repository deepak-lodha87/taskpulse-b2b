import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.215.0-sho556-maintenance-package-final-continuity-seal"
LOG_FILE = "apex_node_core.log"
POST_GUARD_VERIFY_FILE = "apex_node_maintenance_package_post_readiness_guard_verify_v1_214.json"
POST_READINESS_GUARD_FILE = "apex_node_maintenance_package_post_readiness_guard_v1_213.json"
READINESS_GUARD_VERIFY_FILE = "apex_node_maintenance_package_release_readiness_guard_verify_v1_212.json"
FINAL_CONTINUITY_SEAL_FILE = "apex_node_maintenance_package_final_continuity_seal_v1_215.json"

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


def seal_final_continuity():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    pgv_d = load_json_safe(POST_GUARD_VERIFY_FILE)
    prg_d = load_json_safe(POST_READINESS_GUARD_FILE)
    rgv_d = load_json_safe(READINESS_GUARD_VERIFY_FILE)

    reasons = []
    seal_id = "apex-node-maintenance-pkg-final-continuity-seal-v1.215"

    if pgv_d is None:
        reasons.append(f"MISSING_OR_INVALID:{POST_GUARD_VERIFY_FILE}")
    else:
        if str(pgv_d.get("gate_result", "")) != "PASS":
            reasons.append(f"POST_READINESS_GUARD_VERIFY_NOT_PASS({pgv_d.get('status', 'UNKNOWN')})")
        pgv_proof = str(pgv_d.get("sho556_maintenance_package_post_readiness_guard_verify_proof", ""))
        if not is_valid_hex_digest(pgv_proof):
            reasons.append("INVALID_POST_READINESS_GUARD_VERIFY_PROOF")

    if prg_d is None:
        reasons.append(f"MISSING_OR_INVALID:{POST_READINESS_GUARD_FILE}")
    elif str(prg_d.get("gate_result", "")) != "PASS":
        reasons.append(f"POST_READINESS_GUARD_NOT_PASS({prg_d.get('status', 'UNKNOWN')})")

    if rgv_d is None:
        reasons.append(f"MISSING_OR_INVALID:{READINESS_GUARD_VERIFY_FILE}")
    elif str(rgv_d.get("gate_result", "")) != "PASS":
        reasons.append(f"RELEASE_READINESS_GUARD_VERIFY_NOT_PASS({rgv_d.get('status', 'UNKNOWN')})")

    gate_result = "PASS" if len(reasons) == 0 else "FAIL"
    seal_status = (
        "MAINTENANCE_PACKAGE_FINAL_CONTINUITY_SEALED_HIGH_ASSURANCE"
        if gate_result == "PASS"
        else "MAINTENANCE_PACKAGE_FINAL_CONTINUITY_SEAL_BLOCKED_FAIL_SAFE"
    )
    seal_digest = sho556_digest(
        f"MAINT_PKG_FINAL_CONTINUITY_SEAL:{seal_id}:{gate_result}:{seal_status}:{len(reasons)}:{now_str}"
    )

    short_guide = {
        "run_command": "python3 apex_node_core_sho556_maintenance_package_final_continuity_seal_v1_215.py",
        "check_result": "Look for Gate Result : PASS and Final Seal : MAINTENANCE_PACKAGE_FINAL_CONTINUITY_SEALED_HIGH_ASSURANCE",
        "on_fail": "Run v1.213 -> v1.214 so both PASS, then re-run v1.215.",
        "resume_point": "Next module after v1.215 (v1.216)",
    }

    report = {
        "sealed_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "final_continuity_seal_id": seal_id,
        "last_completed_checkpoint": "v1.215",
        "next_planned_checkpoint": "v1.216",
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "gate_result": gate_result,
        "status": seal_status,
        "steps_passed": str(pgv_d.get("steps_passed", "10/10")) if pgv_d else "0/10",
        "artifacts_ok": str(pgv_d.get("artifacts_ok", "7/7")) if pgv_d else "0/7",
        "reason_count": len(reasons),
        "reasons": reasons,
        "short_guide": short_guide,
        "sho556_maintenance_package_final_continuity_seal_digest": seal_digest,
    }

    with open(FINAL_CONTINUITY_SEAL_FILE, "w", encoding="utf-8") as sf:
        json.dump(report, sf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 MAINTENANCE PACKAGE FINAL CONTINUITY SEAL ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Gate Result     : {green_text(gate_result) if gate_result == 'PASS' else red_text(gate_result)}")
    print(f"  Final Seal      : {green_text(seal_status) if gate_result == 'PASS' else red_text(seal_status)}")
    print(f"  Next Checkpoint : {report['next_planned_checkpoint']}")
    print(f"  Seal Saved      : {FINAL_CONTINUITY_SEAL_FILE}")
    print("=" * 78)

    if gate_result == "FAIL":
        err = f"[ERROR] Maintenance package final continuity seal blocked -> {reasons}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log(
            "INFO",
            f"Maintenance package final continuity sealed ({seal_id}, next={report['next_planned_checkpoint']}) -> {FINAL_CONTINUITY_SEAL_FILE}",
        )


if __name__ == "__main__":
    seal_final_continuity()
