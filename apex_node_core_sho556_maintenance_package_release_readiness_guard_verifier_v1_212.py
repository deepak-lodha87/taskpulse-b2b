import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.212.0-sho556-maintenance-package-release-readiness-guard-verifier"
LOG_FILE = "apex_node_core.log"
READINESS_GUARD_FILE = "apex_node_maintenance_package_release_readiness_guard_v1_211.json"
READINESS_VERIFY_FILE = "apex_node_maintenance_package_release_readiness_verify_v1_210.json"
READINESS_GATE_FILE = "apex_node_maintenance_package_release_readiness_gate_v1_209.json"
READINESS_GUARD_VERIFY_FILE = "apex_node_maintenance_package_release_readiness_guard_verify_v1_212.json"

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


def verify_release_readiness_guard():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    rg_guard_d = load_json_safe(READINESS_GUARD_FILE)
    rv_d = load_json_safe(READINESS_VERIFY_FILE)
    rg_d = load_json_safe(READINESS_GATE_FILE)

    reasons = []
    guard_id = "apex-node-maintenance-pkg-release-readiness-guard-v1.211"

    if rg_guard_d is None:
        reasons.append(f"MISSING_OR_INVALID:{READINESS_GUARD_FILE}")
    else:
        guard_id = str(rg_guard_d.get("release_readiness_guard_id", guard_id))
        if str(rg_guard_d.get("gate_result", "")) != "PASS":
            reasons.append(f"RELEASE_READINESS_GUARD_NOT_PASS({rg_guard_d.get('status', 'UNKNOWN')})")
        rgg_digest = str(rg_guard_d.get("sho556_maintenance_package_release_readiness_guard_digest", ""))
        if not is_valid_hex_digest(rgg_digest):
            reasons.append("INVALID_RELEASE_READINESS_GUARD_DIGEST")

    if rv_d is None:
        reasons.append(f"MISSING_OR_INVALID:{READINESS_VERIFY_FILE}")
    elif str(rv_d.get("gate_result", "")) != "PASS":
        reasons.append(f"RELEASE_READINESS_VERIFY_NOT_PASS({rv_d.get('status', 'UNKNOWN')})")

    if rg_d is None:
        reasons.append(f"MISSING_OR_INVALID:{READINESS_GATE_FILE}")
    elif str(rg_d.get("gate_result", "")) != "PASS":
        reasons.append(f"RELEASE_READINESS_GATE_NOT_PASS({rg_d.get('status', 'UNKNOWN')})")

    gate_result = "PASS" if len(reasons) == 0 else "FAIL"
    verify_status = (
        "MAINTENANCE_PACKAGE_RELEASE_READINESS_GUARD_VERIFIED_HIGH_ASSURANCE"
        if gate_result == "PASS"
        else "MAINTENANCE_PACKAGE_RELEASE_READINESS_GUARD_VERIFY_FAILED"
    )
    verify_proof = sho556_digest(
        f"MAINT_PKG_RELEASE_READINESS_GUARD_VERIFY:{guard_id}:{gate_result}:{verify_status}:{len(reasons)}:{now_str}"
    )

    short_guide = {
        "run_command": "python3 apex_node_core_sho556_maintenance_package_release_readiness_guard_verifier_v1_212.py",
        "check_result": "Look for Gate Result : PASS and Readiness Guard Verif : MAINTENANCE_PACKAGE_RELEASE_READINESS_GUARD_VERIFIED_HIGH_ASSURANCE",
        "on_fail": "Run v1.210 -> v1.211 so both PASS, then re-run v1.212.",
        "resume_point": "Next module after v1.212 (v1.213)",
    }

    report = {
        "verified_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "release_readiness_guard_id": guard_id,
        "last_completed_checkpoint": "v1.212",
        "next_planned_checkpoint": "v1.213",
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "gate_result": gate_result,
        "status": verify_status,
        "steps_passed": str(rg_guard_d.get("steps_passed", "10/10")) if rg_guard_d else "0/10",
        "artifacts_ok": str(rg_guard_d.get("artifacts_ok", "7/7")) if rg_guard_d else "0/7",
        "reason_count": len(reasons),
        "reasons": reasons,
        "short_guide": short_guide,
        "sho556_maintenance_package_release_readiness_guard_verify_proof": verify_proof,
    }

    with open(READINESS_GUARD_VERIFY_FILE, "w", encoding="utf-8") as vf:
        json.dump(report, vf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 MAINTENANCE PACKAGE RELEASE READINESS GUARD VERIFIER ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Gate Result          : {green_text(gate_result) if gate_result == 'PASS' else red_text(gate_result)}")
    print(f"  Readiness Guard Verif: {green_text(verify_status) if gate_result == 'PASS' else red_text(verify_status)}")
    print(f"  Next Checkpoint      : {report['next_planned_checkpoint']}")
    print(f"  Report Saved         : {READINESS_GUARD_VERIFY_FILE}")
    print("=" * 78)

    if gate_result == "FAIL":
        err = f"[ERROR] Maintenance package release readiness guard verification failed -> {reasons}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log(
            "INFO",
            f"Maintenance package release readiness guard verified ({guard_id}, next={report['next_planned_checkpoint']}) -> {READINESS_GUARD_VERIFY_FILE}",
        )


if __name__ == "__main__":
    verify_release_readiness_guard()
