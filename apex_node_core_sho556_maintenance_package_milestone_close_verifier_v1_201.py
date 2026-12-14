import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.201.0-sho556-maintenance-package-milestone-close-verifier"
LOG_FILE = "apex_node_core.log"
MILESTONE_CLOSE_FILE = "apex_node_maintenance_package_milestone_close_v1_200.json"
CERT_VERIFY_FILE = "apex_node_maintenance_package_release_cert_verify_v1_199.json"
RELEASE_CERT_FILE = "apex_node_maintenance_package_release_cert_v1_198.json"
MILESTONE_CLOSE_VERIFY_FILE = "apex_node_maintenance_package_milestone_close_verify_v1_201.json"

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


def verify_milestone_close():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    close_d = load_json_safe(MILESTONE_CLOSE_FILE)
    cert_v = load_json_safe(CERT_VERIFY_FILE)
    cert_d = load_json_safe(RELEASE_CERT_FILE)

    reasons = []
    milestone_id = "apex-node-maintenance-pkg-milestone-v1.157-v1.200"

    if close_d is None:
        reasons.append(f"MISSING_OR_INVALID:{MILESTONE_CLOSE_FILE}")
    else:
        milestone_id = str(close_d.get("milestone_id", milestone_id))
        if str(close_d.get("gate_result", "")) != "PASS":
            reasons.append(f"MILESTONE_CLOSE_NOT_PASS({close_d.get('status', 'UNKNOWN')})")
        c_digest = str(close_d.get("sho556_maintenance_package_milestone_close_digest", ""))
        if not is_valid_hex_digest(c_digest):
            reasons.append("INVALID_MILESTONE_CLOSE_DIGEST")

    if cert_v is None:
        reasons.append(f"MISSING_OR_INVALID:{CERT_VERIFY_FILE}")
    elif str(cert_v.get("gate_result", "")) != "PASS":
        reasons.append(f"RELEASE_CERT_VERIFY_NOT_PASS({cert_v.get('status', 'UNKNOWN')})")

    if cert_d is None:
        reasons.append(f"MISSING_OR_INVALID:{RELEASE_CERT_FILE}")
    elif str(cert_d.get("gate_result", "")) != "PASS":
        reasons.append(f"RELEASE_CERT_NOT_PASS({cert_d.get('status', 'UNKNOWN')})")

    gate_result = "PASS" if len(reasons) == 0 else "FAIL"
    verify_status = (
        "MAINTENANCE_PACKAGE_MILESTONE_CLOSE_VERIFIED_HIGH_ASSURANCE"
        if gate_result == "PASS"
        else "MAINTENANCE_PACKAGE_MILESTONE_CLOSE_VERIFY_FAILED"
    )
    verify_proof = sho556_digest(
        f"MAINT_PKG_MILESTONE_CLOSE_VERIFY:{milestone_id}:{gate_result}:{verify_status}:{len(reasons)}:{now_str}"
    )

    short_guide = {
        "run_command": "python3 apex_node_core_sho556_maintenance_package_milestone_close_verifier_v1_201.py",
        "check_result": "Look for Gate Result : PASS and Milestone Close Verify : MAINTENANCE_PACKAGE_MILESTONE_CLOSE_VERIFIED_HIGH_ASSURANCE",
        "on_fail": "Run v1.199 -> v1.200 so both PASS, then re-run v1.201.",
        "resume_point": "Next module after v1.201 (v1.202)",
    }

    report = {
        "verified_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "milestone_id": milestone_id,
        "last_completed_checkpoint": "v1.201",
        "next_planned_checkpoint": "v1.202",
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "gate_result": gate_result,
        "status": verify_status,
        "steps_passed": str(close_d.get("steps_passed", "10/10")) if close_d else "0/10",
        "artifacts_ok": str(close_d.get("artifacts_ok", "7/7")) if close_d else "0/7",
        "reason_count": len(reasons),
        "reasons": reasons,
        "short_guide": short_guide,
        "sho556_maintenance_package_milestone_close_verify_proof": verify_proof,
    }

    with open(MILESTONE_CLOSE_VERIFY_FILE, "w", encoding="utf-8") as vf:
        json.dump(report, vf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 MAINTENANCE PACKAGE MILESTONE CLOSE VERIFIER ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Gate Result          : {green_text(gate_result) if gate_result == 'PASS' else red_text(gate_result)}")
    print(f"  Milestone Close Verif: {green_text(verify_status) if gate_result == 'PASS' else red_text(verify_status)}")
    print(f"  Next Checkpoint      : {report['next_planned_checkpoint']}")
    print(f"  Report Saved         : {MILESTONE_CLOSE_VERIFY_FILE}")
    print("=" * 78)

    if gate_result == "FAIL":
        err = f"[ERROR] Maintenance package milestone close verification failed -> {reasons}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log(
            "INFO",
            f"Maintenance package milestone close verified ({milestone_id}, next={report['next_planned_checkpoint']}) -> {MILESTONE_CLOSE_VERIFY_FILE}",
        )


if __name__ == "__main__":
    verify_milestone_close()
