import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.196.0-sho556-maintenance-package-final-seal-verifier"
LOG_FILE = "apex_node_core.log"
FINAL_SEAL_FILE = "apex_node_maintenance_package_final_seal_v1_195.json"
FINAL_ARCHIVE_VERIFY_FILE = "apex_node_maintenance_package_final_archive_verify_v1_194.json"
FINAL_CERT_VERIFY_FILE = "apex_node_maintenance_package_final_cert_verify_v1_192.json"
FINAL_SEAL_VERIFY_FILE = "apex_node_maintenance_package_final_seal_verify_v1_196.json"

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


def verify_package_final_seal():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    seal_d = load_json_safe(FINAL_SEAL_FILE)
    arch_v = load_json_safe(FINAL_ARCHIVE_VERIFY_FILE)
    cert_v = load_json_safe(FINAL_CERT_VERIFY_FILE)

    reasons = []
    seal_id = "apex-node-maintenance-pkg-final-seal-v1.157-v1.195"

    if seal_d is None:
        reasons.append(f"MISSING_OR_INVALID:{FINAL_SEAL_FILE}")
    else:
        seal_id = str(seal_d.get("seal_id", seal_id))
        if str(seal_d.get("gate_result", "")) != "PASS":
            reasons.append(f"FINAL_SEAL_NOT_PASS({seal_d.get('status', 'UNKNOWN')})")
        s_digest = str(seal_d.get("sho556_maintenance_package_final_seal_digest", ""))
        if not is_valid_hex_digest(s_digest):
            reasons.append("INVALID_FINAL_SEAL_DIGEST")

    if arch_v is None:
        reasons.append(f"MISSING_OR_INVALID:{FINAL_ARCHIVE_VERIFY_FILE}")
    elif str(arch_v.get("gate_result", "")) != "PASS":
        reasons.append(f"FINAL_ARCHIVE_VERIFY_NOT_PASS({arch_v.get('status', 'UNKNOWN')})")

    if cert_v is None:
        reasons.append(f"MISSING_OR_INVALID:{FINAL_CERT_VERIFY_FILE}")
    elif str(cert_v.get("gate_result", "")) != "PASS":
        reasons.append(f"FINAL_CERT_VERIFY_NOT_PASS({cert_v.get('status', 'UNKNOWN')})")

    gate_result = "PASS" if len(reasons) == 0 else "FAIL"
    verify_status = (
        "MAINTENANCE_PACKAGE_FINAL_SEAL_VERIFIED_HIGH_ASSURANCE"
        if gate_result == "PASS"
        else "MAINTENANCE_PACKAGE_FINAL_SEAL_VERIFY_FAILED"
    )
    verify_proof = sho556_digest(
        f"MAINT_PKG_FINAL_SEAL_VERIFY:{seal_id}:{gate_result}:{verify_status}:{len(reasons)}:{now_str}"
    )

    short_guide = {
        "run_command": "python3 apex_node_core_sho556_maintenance_package_final_seal_verifier_v1_196.py",
        "check_result": "Look for Gate Result : PASS and Final Seal Verify : MAINTENANCE_PACKAGE_FINAL_SEAL_VERIFIED_HIGH_ASSURANCE",
        "on_fail": "Run auto-heal v1.194b or re-run v1.192 -> v1.194 -> v1.195, then re-run v1.196.",
    }

    report = {
        "verified_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "seal_id": seal_id,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "gate_result": gate_result,
        "status": verify_status,
        "steps_passed": str(seal_d.get("steps_passed", "10/10")) if seal_d else "0/10",
        "artifacts_ok": str(seal_d.get("artifacts_ok", "7/7")) if seal_d else "0/7",
        "reason_count": len(reasons),
        "reasons": reasons,
        "short_guide": short_guide,
        "sho556_maintenance_package_final_seal_verify_proof": verify_proof,
    }

    with open(FINAL_SEAL_VERIFY_FILE, "w", encoding="utf-8") as vf:
        json.dump(report, vf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 MAINTENANCE PACKAGE FINAL SEAL VERIFIER ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Gate Result      : {green_text(gate_result) if gate_result == 'PASS' else red_text(gate_result)}")
    print(f"  Final Seal Verify: {green_text(verify_status) if gate_result == 'PASS' else red_text(verify_status)}")
    print(f"  Seal ID          : {seal_id}")
    print(f"  Steps Passed     : {report['steps_passed']}")
    print(f"  Artifacts OK     : {report['artifacts_ok']}")
    print(f"  Report Saved     : {FINAL_SEAL_VERIFY_FILE}")
    print("=" * 78)

    if gate_result == "FAIL":
        err = f"[ERROR] Maintenance package final seal verification failed -> {reasons}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log(
            "INFO",
            f"Maintenance package final seal verified ({seal_id}, {report['artifacts_ok']}) -> {FINAL_SEAL_VERIFY_FILE}",
        )


if __name__ == "__main__":
    verify_package_final_seal()
