import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.181.0-sho556-maintenance-package-closure-verifier"
LOG_FILE = "apex_node_core.log"
CLOSURE_CERT_FILE = "apex_node_maintenance_package_closure_cert_v1_180.json"
FINAL_SUMMARY_FILE = "apex_node_maintenance_package_final_summary_v1_179.json"
TRAIL_VERIFY_FILE = "apex_node_maintenance_package_audit_trail_verify_v1_178.json"
CLOSURE_VERIFY_FILE = "apex_node_maintenance_package_closure_verify_v1_181.json"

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


def verify_package_closure():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    cert_d = load_json_safe(CLOSURE_CERT_FILE)
    sum_d = load_json_safe(FINAL_SUMMARY_FILE)
    trail_v = load_json_safe(TRAIL_VERIFY_FILE)

    reasons = []
    cert_id = "apex-node-maintenance-pkg-closure-v1.157-v1.180"

    if cert_d is None:
        reasons.append(f"MISSING_OR_INVALID:{CLOSURE_CERT_FILE}")
    else:
        cert_id = str(cert_d.get("certificate_id", cert_id))
        if str(cert_d.get("gate_result", "")) != "PASS":
            reasons.append(f"CLOSURE_CERT_NOT_PASS({cert_d.get('status', 'UNKNOWN')})")
        c_digest = str(cert_d.get("sho556_maintenance_package_closure_certificate_digest", ""))
        if not is_valid_hex_digest(c_digest):
            reasons.append("INVALID_CLOSURE_CERT_DIGEST")

    if sum_d is None:
        reasons.append(f"MISSING_OR_INVALID:{FINAL_SUMMARY_FILE}")
    elif str(sum_d.get("gate_result", "")) != "PASS":
        reasons.append(f"FINAL_SUMMARY_NOT_PASS({sum_d.get('status', 'UNKNOWN')})")

    if trail_v is None:
        reasons.append(f"MISSING_OR_INVALID:{TRAIL_VERIFY_FILE}")
    elif str(trail_v.get("gate_result", "")) != "PASS":
        reasons.append(f"TRAIL_VERIFY_NOT_PASS({trail_v.get('status', 'UNKNOWN')})")

    gate_result = "PASS" if len(reasons) == 0 else "FAIL"
    verify_status = (
        "MAINTENANCE_PACKAGE_CLOSURE_VERIFIED_HIGH_ASSURANCE"
        if gate_result == "PASS"
        else "MAINTENANCE_PACKAGE_CLOSURE_VERIFY_FAILED"
    )
    verify_proof = sho556_digest(
        f"MAINT_PKG_CLOSURE_VERIFY:{cert_id}:{gate_result}:{verify_status}:{len(reasons)}:{now_str}"
    )

    short_guide = {
        "run_command": "python3 apex_node_core_sho556_maintenance_package_closure_verifier_v1_181.py",
        "check_result": "Look for Gate Result : PASS and Closure Verify : MAINTENANCE_PACKAGE_CLOSURE_VERIFIED_HIGH_ASSURANCE",
        "on_fail": "Check reasons list, re-run v1.178 -> v1.179 -> v1.180, then re-run v1.181.",
    }

    report = {
        "verified_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "certificate_id": cert_id,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "gate_result": gate_result,
        "status": verify_status,
        "steps_passed": str(cert_d.get("steps_passed", "10/10")) if cert_d else "0/10",
        "artifacts_ok": str(cert_d.get("artifacts_ok", "7/7")) if cert_d else "0/7",
        "reason_count": len(reasons),
        "reasons": reasons,
        "short_guide": short_guide,
        "sho556_maintenance_package_closure_verify_proof": verify_proof,
    }

    with open(CLOSURE_VERIFY_FILE, "w", encoding="utf-8") as vf:
        json.dump(report, vf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 MAINTENANCE PACKAGE CLOSURE VERIFIER ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Gate Result     : {green_text(gate_result) if gate_result == 'PASS' else red_text(gate_result)}")
    print(f"  Closure Verify  : {green_text(verify_status) if gate_result == 'PASS' else red_text(verify_status)}")
    print(f"  Certificate ID  : {cert_id}")
    print(f"  Steps Passed    : {report['steps_passed']}")
    print(f"  Artifacts OK    : {report['artifacts_ok']}")
    print(f"  Report Saved    : {CLOSURE_VERIFY_FILE}")
    print("=" * 78)

    if gate_result == "FAIL":
        err = f"[ERROR] Maintenance package closure verification failed -> {reasons}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log(
            "INFO",
            f"Maintenance package closure verified ({cert_id}, {report['artifacts_ok']}) -> {CLOSURE_VERIFY_FILE}",
        )


if __name__ == "__main__":
    verify_package_closure()
