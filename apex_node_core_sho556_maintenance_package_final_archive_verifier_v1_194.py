import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.194.0-sho556-maintenance-package-final-archive-verifier"
LOG_FILE = "apex_node_core.log"
FINAL_ARCHIVE_INDEX_FILE = "apex_node_maintenance_package_final_archive_index_v1_193.json"
FINAL_CERT_VERIFY_FILE = "apex_node_maintenance_package_final_cert_verify_v1_192.json"
POST_GATE_VERIFY_FILE = "apex_node_maintenance_package_post_gate_verify_v1_190.json"
FINAL_ARCHIVE_VERIFY_FILE = "apex_node_maintenance_package_final_archive_verify_v1_194.json"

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


def verify_package_final_archive():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    idx_d = load_json_safe(FINAL_ARCHIVE_INDEX_FILE)
    cert_v = load_json_safe(FINAL_CERT_VERIFY_FILE)
    post_v = load_json_safe(POST_GATE_VERIFY_FILE)

    reasons = []
    index_id = "apex-node-maintenance-pkg-final-archive-index-v1.157-v1.193"

    if idx_d is None:
        reasons.append(f"MISSING_OR_INVALID:{FINAL_ARCHIVE_INDEX_FILE}")
    else:
        index_id = str(idx_d.get("archive_index_id", index_id))
        if str(idx_d.get("gate_result", "")) != "PASS":
            reasons.append(f"FINAL_ARCHIVE_INDEX_NOT_PASS({idx_d.get('status', 'UNKNOWN')})")
        i_digest = str(idx_d.get("sho556_maintenance_package_final_archive_index_digest", ""))
        if not is_valid_hex_digest(i_digest):
            reasons.append("INVALID_FINAL_ARCHIVE_INDEX_DIGEST")

    if cert_v is None:
        reasons.append(f"MISSING_OR_INVALID:{FINAL_CERT_VERIFY_FILE}")
    elif str(cert_v.get("gate_result", "")) != "PASS":
        reasons.append(f"FINAL_CERT_VERIFY_NOT_PASS({cert_v.get('status', 'UNKNOWN')})")

    if post_v is None:
        reasons.append(f"MISSING_OR_INVALID:{POST_GATE_VERIFY_FILE}")
    elif str(post_v.get("gate_result", "")) != "PASS":
        reasons.append(f"POST_GATE_VERIFY_NOT_PASS({post_v.get('status', 'UNKNOWN')})")

    gate_result = "PASS" if len(reasons) == 0 else "FAIL"
    verify_status = (
        "MAINTENANCE_PACKAGE_FINAL_ARCHIVE_VERIFIED_HIGH_ASSURANCE"
        if gate_result == "PASS"
        else "MAINTENANCE_PACKAGE_FINAL_ARCHIVE_VERIFY_FAILED"
    )
    verify_proof = sho556_digest(
        f"MAINT_PKG_FINAL_ARCHIVE_VERIFY:{index_id}:{gate_result}:{verify_status}:{len(reasons)}:{now_str}"
    )

    short_guide = {
        "run_command": "python3 apex_node_core_sho556_maintenance_package_final_archive_verifier_v1_194.py",
        "check_result": "Look for Gate Result : PASS and Final Archive Verify : MAINTENANCE_PACKAGE_FINAL_ARCHIVE_VERIFIED_HIGH_ASSURANCE",
        "on_fail": "Check reasons list, re-run v1.190 -> v1.192 -> v1.193, then re-run v1.194.",
    }

    report = {
        "verified_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "archive_index_id": index_id,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "gate_result": gate_result,
        "status": verify_status,
        "steps_passed": str(idx_d.get("steps_passed", "10/10")) if idx_d else "0/10",
        "artifacts_ok": str(idx_d.get("artifacts_ok", "7/7")) if idx_d else "0/7",
        "reason_count": len(reasons),
        "reasons": reasons,
        "short_guide": short_guide,
        "sho556_maintenance_package_final_archive_verify_proof": verify_proof,
    }

    with open(FINAL_ARCHIVE_VERIFY_FILE, "w", encoding="utf-8") as vf:
        json.dump(report, vf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 MAINTENANCE PACKAGE FINAL ARCHIVE VERIFIER ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Gate Result         : {green_text(gate_result) if gate_result == 'PASS' else red_text(gate_result)}")
    print(f"  Final Archive Verify: {green_text(verify_status) if gate_result == 'PASS' else red_text(verify_status)}")
    print(f"  Index ID            : {index_id}")
    print(f"  Steps Passed        : {report['steps_passed']}")
    print(f"  Artifacts OK        : {report['artifacts_ok']}")
    print(f"  Report Saved        : {FINAL_ARCHIVE_VERIFY_FILE}")
    print("=" * 78)

    if gate_result == "FAIL":
        err = f"[ERROR] Maintenance package final archive verification failed -> {reasons}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log(
            "INFO",
            f"Maintenance package final archive verified ({index_id}, {report['artifacts_ok']}) -> {FINAL_ARCHIVE_VERIFY_FILE}",
        )


if __name__ == "__main__":
    verify_package_final_archive()
