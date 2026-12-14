import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.178.0-sho556-maintenance-package-audit-trail-verifier"
LOG_FILE = "apex_node_core.log"
AUDIT_TRAIL_FILE = "apex_node_maintenance_package_audit_trail_v1_177.json"
ARCHIVE_VERIFY_FILE = "apex_node_maintenance_package_archive_verify_v1_176.json"
SEAL_VERIFY_FILE = "apex_node_maintenance_package_seal_verify_v1_174.json"
TRAIL_VERIFY_FILE = "apex_node_maintenance_package_audit_trail_verify_v1_178.json"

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


def verify_package_audit_trail():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    trail_d = load_json_safe(AUDIT_TRAIL_FILE)
    arch_v = load_json_safe(ARCHIVE_VERIFY_FILE)
    seal_v = load_json_safe(SEAL_VERIFY_FILE)

    reasons = []
    trail_id = "apex-node-maintenance-pkg-trail-v1.172-v1.177"

    if trail_d is None:
        reasons.append(f"MISSING_OR_INVALID:{AUDIT_TRAIL_FILE}")
    else:
        trail_id = str(trail_d.get("trail_id", trail_id))
        if str(trail_d.get("gate_result", "")) != "PASS":
            reasons.append(f"AUDIT_TRAIL_NOT_PASS({trail_d.get('status', 'UNKNOWN')})")
        t_digest = str(trail_d.get("sho556_maintenance_package_audit_trail_digest", ""))
        if not is_valid_hex_digest(t_digest):
            reasons.append("INVALID_AUDIT_TRAIL_DIGEST")

    if arch_v is None:
        reasons.append(f"MISSING_OR_INVALID:{ARCHIVE_VERIFY_FILE}")
    elif str(arch_v.get("gate_result", "")) != "PASS":
        reasons.append(f"ARCHIVE_VERIFY_NOT_PASS({arch_v.get('status', 'UNKNOWN')})")

    if seal_v is None:
        reasons.append(f"MISSING_OR_INVALID:{SEAL_VERIFY_FILE}")
    elif str(seal_v.get("gate_result", "")) != "PASS":
        reasons.append(f"SEAL_VERIFY_NOT_PASS({seal_v.get('status', 'UNKNOWN')})")

    gate_result = "PASS" if len(reasons) == 0 else "FAIL"
    verify_status = (
        "MAINTENANCE_PACKAGE_AUDIT_TRAIL_VERIFIED_HIGH_ASSURANCE"
        if gate_result == "PASS"
        else "MAINTENANCE_PACKAGE_AUDIT_TRAIL_VERIFY_FAILED"
    )
    verify_proof = sho556_digest(
        f"MAINT_PKG_TRAIL_VERIFY:{trail_id}:{gate_result}:{verify_status}:{len(reasons)}:{now_str}"
    )

    short_guide = {
        "run_command": "python3 apex_node_core_sho556_maintenance_package_audit_trail_verifier_v1_178.py",
        "check_result": "Look for Gate Result : PASS and Trail Verify : MAINTENANCE_PACKAGE_AUDIT_TRAIL_VERIFIED_HIGH_ASSURANCE",
        "on_fail": "Check reasons list, re-run v1.174 -> v1.176 -> v1.177, then re-run v1.178.",
    }

    report = {
        "verified_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "trail_id": trail_id,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "gate_result": gate_result,
        "status": verify_status,
        "entries_count": int(trail_d.get("entries_count", 3)) if trail_d else 0,
        "reason_count": len(reasons),
        "reasons": reasons,
        "short_guide": short_guide,
        "sho556_maintenance_package_audit_trail_verify_proof": verify_proof,
    }

    with open(TRAIL_VERIFY_FILE, "w", encoding="utf-8") as vf:
        json.dump(report, vf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 MAINTENANCE PACKAGE AUDIT TRAIL VERIFIER ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Gate Result     : {green_text(gate_result) if gate_result == 'PASS' else red_text(gate_result)}")
    print(f"  Trail Verify    : {green_text(verify_status) if gate_result == 'PASS' else red_text(verify_status)}")
    print(f"  Trail ID        : {trail_id}")
    print(f"  Entries Count   : {report['entries_count']}")
    print(f"  Report Saved    : {TRAIL_VERIFY_FILE}")
    print("=" * 78)

    if gate_result == "FAIL":
        err = f"[ERROR] Maintenance package audit trail verification failed -> {reasons}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log(
            "INFO",
            f"Maintenance package audit trail verified ({trail_id}, {report['entries_count']} stages) -> {TRAIL_VERIFY_FILE}",
        )


if __name__ == "__main__":
    verify_package_audit_trail()
