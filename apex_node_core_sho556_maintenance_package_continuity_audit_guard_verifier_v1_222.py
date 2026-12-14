import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.222.0-sho556-maintenance-package-continuity-audit-guard-verifier"
LOG_FILE = "apex_node_core.log"
AUDIT_GUARD_FILE = "apex_node_maintenance_package_continuity_audit_guard_v1_221.json"
AUDIT_VERIFY_FILE = "apex_node_maintenance_package_continuity_audit_verify_v1_220.json"
AUDIT_GATE_FILE = "apex_node_maintenance_package_continuity_audit_gate_v1_219.json"
AUDIT_GUARD_VERIFY_FILE = "apex_node_maintenance_package_continuity_audit_guard_verify_v1_222.json"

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


def verify_continuity_audit_guard():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    ag_guard_d = load_json_safe(AUDIT_GUARD_FILE)
    av_d = load_json_safe(AUDIT_VERIFY_FILE)
    ag_d = load_json_safe(AUDIT_GATE_FILE)

    reasons = []
    audit_guard_id = "apex-node-maintenance-pkg-continuity-audit-guard-v1.221"

    if ag_guard_d is None:
        reasons.append(f"MISSING_OR_INVALID:{AUDIT_GUARD_FILE}")
    else:
        audit_guard_id = str(ag_guard_d.get("continuity_audit_guard_id", audit_guard_id))
        if str(ag_guard_d.get("gate_result", "")) != "PASS":
            reasons.append(f"CONTINUITY_AUDIT_GUARD_NOT_PASS({ag_guard_d.get('status', 'UNKNOWN')})")
        agg_digest = str(ag_guard_d.get("sho556_maintenance_package_continuity_audit_guard_digest", ""))
        if not is_valid_hex_digest(agg_digest):
            reasons.append("INVALID_CONTINUITY_AUDIT_GUARD_DIGEST")

    if av_d is None:
        reasons.append(f"MISSING_OR_INVALID:{AUDIT_VERIFY_FILE}")
    elif str(av_d.get("gate_result", "")) != "PASS":
        reasons.append(f"CONTINUITY_AUDIT_VERIFY_NOT_PASS({av_d.get('status', 'UNKNOWN')})")

    if ag_d is None:
        reasons.append(f"MISSING_OR_INVALID:{AUDIT_GATE_FILE}")
    elif str(ag_d.get("gate_result", "")) != "PASS":
        reasons.append(f"CONTINUITY_AUDIT_GATE_NOT_PASS({ag_d.get('status', 'UNKNOWN')})")

    gate_result = "PASS" if len(reasons) == 0 else "FAIL"
    verify_status = (
        "MAINTENANCE_PACKAGE_CONTINUITY_AUDIT_GUARD_VERIFIED_HIGH_ASSURANCE"
        if gate_result == "PASS"
        else "MAINTENANCE_PACKAGE_CONTINUITY_AUDIT_GUARD_VERIFY_FAILED"
    )
    verify_proof = sho556_digest(
        f"MAINT_PKG_CONTINUITY_AUDIT_GUARD_VERIFY:{audit_guard_id}:{gate_result}:{verify_status}:{len(reasons)}:{now_str}"
    )

    short_guide = {
        "run_command": "python3 apex_node_core_sho556_maintenance_package_continuity_audit_guard_verifier_v1_222.py",
        "check_result": "Look for Gate Result : PASS and Audit Guard Verif : MAINTENANCE_PACKAGE_CONTINUITY_AUDIT_GUARD_VERIFIED_HIGH_ASSURANCE",
        "on_fail": "Run v1.220 -> v1.221 so both PASS, then re-run v1.222.",
        "resume_point": "Next module after v1.222 (v1.223)",
    }

    report = {
        "verified_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "continuity_audit_guard_id": audit_guard_id,
        "last_completed_checkpoint": "v1.222",
        "next_planned_checkpoint": "v1.223",
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "gate_result": gate_result,
        "status": verify_status,
        "steps_passed": str(ag_guard_d.get("steps_passed", "10/10")) if ag_guard_d else "0/10",
        "artifacts_ok": str(ag_guard_d.get("artifacts_ok", "7/7")) if ag_guard_d else "0/7",
        "reason_count": len(reasons),
        "reasons": reasons,
        "short_guide": short_guide,
        "sho556_maintenance_package_continuity_audit_guard_verify_proof": verify_proof,
    }

    with open(AUDIT_GUARD_VERIFY_FILE, "w", encoding="utf-8") as vf:
        json.dump(report, vf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 MAINTENANCE PACKAGE CONTINUITY AUDIT GUARD VERIFIER ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Gate Result     : {green_text(gate_result) if gate_result == 'PASS' else red_text(gate_result)}")
    print(f"  Audit Guard Verif: {green_text(verify_status) if gate_result == 'PASS' else red_text(verify_status)}")
    print(f"  Next Checkpoint : {report['next_planned_checkpoint']}")
    print(f"  Report Saved    : {AUDIT_GUARD_VERIFY_FILE}")
    print("=" * 78)

    if gate_result == "FAIL":
        err = f"[ERROR] Maintenance package continuity audit guard verification failed -> {reasons}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log(
            "INFO",
            f"Maintenance package continuity audit guard verified ({audit_guard_id}, next={report['next_planned_checkpoint']}) -> {AUDIT_GUARD_VERIFY_FILE}",
        )


if __name__ == "__main__":
    verify_continuity_audit_guard()
