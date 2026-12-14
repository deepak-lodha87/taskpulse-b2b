import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.180.0-sho556-maintenance-package-closure-cert"
LOG_FILE = "apex_node_core.log"
FINAL_SUMMARY_FILE = "apex_node_maintenance_package_final_summary_v1_179.json"
TRAIL_VERIFY_FILE = "apex_node_maintenance_package_audit_trail_verify_v1_178.json"
ARCHIVE_VERIFY_FILE = "apex_node_maintenance_package_archive_verify_v1_176.json"
CLOSURE_CERT_FILE = "apex_node_maintenance_package_closure_cert_v1_180.json"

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


def issue_package_closure_certificate():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    sum_d = load_json_safe(FINAL_SUMMARY_FILE)
    trail_v = load_json_safe(TRAIL_VERIFY_FILE)
    arch_v = load_json_safe(ARCHIVE_VERIFY_FILE)

    reasons = []
    if sum_d is None:
        reasons.append(f"MISSING_OR_INVALID:{FINAL_SUMMARY_FILE}")
    else:
        if str(sum_d.get("gate_result", "")) != "PASS":
            reasons.append(f"FINAL_SUMMARY_NOT_PASS({sum_d.get('status', 'UNKNOWN')})")
        s_digest = str(sum_d.get("sho556_maintenance_package_final_summary_digest", ""))
        if not is_valid_hex_digest(s_digest):
            reasons.append("INVALID_FINAL_SUMMARY_DIGEST")

    if trail_v is None:
        reasons.append(f"MISSING_OR_INVALID:{TRAIL_VERIFY_FILE}")
    elif str(trail_v.get("gate_result", "")) != "PASS":
        reasons.append(f"TRAIL_VERIFY_NOT_PASS({trail_v.get('status', 'UNKNOWN')})")

    if arch_v is None:
        reasons.append(f"MISSING_OR_INVALID:{ARCHIVE_VERIFY_FILE}")
    elif str(arch_v.get("gate_result", "")) != "PASS":
        reasons.append(f"ARCHIVE_VERIFY_NOT_PASS({arch_v.get('status', 'UNKNOWN')})")

    gate_result = "PASS" if len(reasons) == 0 else "FAIL"
    closure_status = (
        "MAINTENANCE_PACKAGE_CLOSURE_CERTIFIED_HIGH_ASSURANCE"
        if gate_result == "PASS"
        else "MAINTENANCE_PACKAGE_CLOSURE_REJECTED_FAIL_SAFE"
    )
    cert_id = "apex-node-maintenance-pkg-closure-v1.157-v1.180"
    closure_digest = sho556_digest(
        f"MAINT_PKG_CLOSURE_CERT:{cert_id}:{gate_result}:{closure_status}:{len(reasons)}:{now_str}"
    )

    short_guide = {
        "run_command": "python3 apex_node_core_sho556_maintenance_package_closure_cert_v1_180.py",
        "check_result": "Look for Gate Result : PASS and Closure Status : MAINTENANCE_PACKAGE_CLOSURE_CERTIFIED_HIGH_ASSURANCE",
        "on_fail": "Check reasons list, re-run v1.176 -> v1.178 -> v1.179, then re-run v1.180.",
    }

    cert_doc = {
        "certified_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "certificate_id": cert_id,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "gate_result": gate_result,
        "status": closure_status,
        "steps_passed": str(sum_d.get("steps_passed", "10/10")) if sum_d else "0/10",
        "artifacts_ok": str(sum_d.get("artifacts_ok", "7/7")) if sum_d else "0/7",
        "entries_count": int(sum_d.get("entries_count", 3)) if sum_d else 0,
        "reason_count": len(reasons),
        "reasons": reasons,
        "short_guide": short_guide,
        "sho556_maintenance_package_closure_certificate_digest": closure_digest,
    }

    with open(CLOSURE_CERT_FILE, "w", encoding="utf-8") as cf:
        json.dump(cert_doc, cf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 MAINTENANCE PACKAGE CLOSURE CERT ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Gate Result     : {green_text(gate_result) if gate_result == 'PASS' else red_text(gate_result)}")
    print(f"  Closure Status  : {green_text(closure_status) if gate_result == 'PASS' else red_text(closure_status)}")
    print(f"  Certificate ID  : {cert_id}")
    print(f"  Steps Passed    : {cert_doc['steps_passed']}")
    print(f"  Artifacts OK    : {cert_doc['artifacts_ok']}")
    print(f"  Cert Saved      : {CLOSURE_CERT_FILE}")
    print("=" * 78)

    if gate_result == "FAIL":
        err = f"[ERROR] Maintenance package closure certificate rejected -> {reasons}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log(
            "INFO",
            f"Maintenance package closure certified ({cert_id}, {cert_doc['artifacts_ok']}) -> {CLOSURE_CERT_FILE}",
        )


if __name__ == "__main__":
    issue_package_closure_certificate()
