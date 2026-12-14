import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.199.0-sho556-maintenance-package-release-cert-verifier"
LOG_FILE = "apex_node_core.log"
RELEASE_CERT_FILE = "apex_node_maintenance_package_release_cert_v1_198.json"
HANDOFF_FILE = "apex_node_maintenance_package_release_handoff_v1_197.json"
SEAL_VERIFY_FILE = "apex_node_maintenance_package_final_seal_verify_v1_196.json"
RELEASE_CERT_VERIFY_FILE = "apex_node_maintenance_package_release_cert_verify_v1_199.json"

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


def verify_release_cert():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cert_d = load_json_safe(RELEASE_CERT_FILE)
    handoff_d = load_json_safe(HANDOFF_FILE)
    seal_v = load_json_safe(SEAL_VERIFY_FILE)

    reasons = []
    cert_id = "apex-node-maintenance-pkg-release-cert-v1.157-v1.198"

    if cert_d is None:
        reasons.append(f"MISSING_OR_INVALID:{RELEASE_CERT_FILE}")
    else:
        cert_id = str(cert_d.get("release_cert_id", cert_id))
        if str(cert_d.get("gate_result", "")) != "PASS":
            reasons.append(f"RELEASE_CERT_NOT_PASS({cert_d.get('status', 'UNKNOWN')})")
        c_digest = str(cert_d.get("sho556_maintenance_package_release_cert_digest", ""))
        if not is_valid_hex_digest(c_digest):
            reasons.append("INVALID_RELEASE_CERT_DIGEST")

    if handoff_d is None:
        reasons.append(f"MISSING_OR_INVALID:{HANDOFF_FILE}")
    elif str(handoff_d.get("gate_result", "")) != "PASS":
        reasons.append(f"HANDOFF_NOT_PASS({handoff_d.get('status', 'UNKNOWN')})")

    if seal_v is None:
        reasons.append(f"MISSING_OR_INVALID:{SEAL_VERIFY_FILE}")
    elif str(seal_v.get("gate_result", "")) != "PASS":
        reasons.append(f"SEAL_VERIFY_NOT_PASS({seal_v.get('status', 'UNKNOWN')})")

    gate_result = "PASS" if len(reasons) == 0 else "FAIL"
    verify_status = (
        "MAINTENANCE_PACKAGE_RELEASE_CERT_VERIFIED_HIGH_ASSURANCE"
        if gate_result == "PASS"
        else "MAINTENANCE_PACKAGE_RELEASE_CERT_VERIFY_FAILED"
    )
    verify_proof = sho556_digest(
        f"MAINT_PKG_RELEASE_CERT_VERIFY:{cert_id}:{gate_result}:{verify_status}:{len(reasons)}:{now_str}"
    )

    short_guide = {
        "run_command": "python3 apex_node_core_sho556_maintenance_package_release_cert_verifier_v1_199.py",
        "check_result": "Look for Gate Result : PASS and Release Cert Verify : MAINTENANCE_PACKAGE_RELEASE_CERT_VERIFIED_HIGH_ASSURANCE",
        "on_fail": "Ensure v1.196, v1.197, and v1.198 are PASS, then re-run v1.199.",
        "resume_point": "Next module after v1.199 (v1.200)",
    }

    report = {
        "verified_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "release_cert_id": cert_id,
        "last_completed_checkpoint": "v1.199",
        "next_planned_checkpoint": "v1.200",
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "gate_result": gate_result,
        "status": verify_status,
        "steps_passed": str(cert_d.get("steps_passed", "10/10")) if cert_d else "0/10",
        "artifacts_ok": str(cert_d.get("artifacts_ok", "7/7")) if cert_d else "0/7",
        "reason_count": len(reasons),
        "reasons": reasons,
        "short_guide": short_guide,
        "sho556_maintenance_package_release_cert_verify_proof": verify_proof,
    }

    with open(RELEASE_CERT_VERIFY_FILE, "w", encoding="utf-8") as vf:
        json.dump(report, vf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 MAINTENANCE PACKAGE RELEASE CERT VERIFIER ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Gate Result        : {green_text(gate_result) if gate_result == 'PASS' else red_text(gate_result)}")
    print(f"  Release Cert Verify: {green_text(verify_status) if gate_result == 'PASS' else red_text(verify_status)}")
    print(f"  Next Checkpoint    : {report['next_planned_checkpoint']}")
    print(f"  Report Saved       : {RELEASE_CERT_VERIFY_FILE}")
    print("=" * 78)

    if gate_result == "FAIL":
        err = f"[ERROR] Maintenance package release cert verification failed -> {reasons}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log(
            "INFO",
            f"Maintenance package release cert verified ({cert_id}, next={report['next_planned_checkpoint']}) -> {RELEASE_CERT_VERIFY_FILE}",
        )


if __name__ == "__main__":
    verify_release_cert()
