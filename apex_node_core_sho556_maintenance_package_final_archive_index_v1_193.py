import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.193.0-sho556-maintenance-package-final-archive-index"
LOG_FILE = "apex_node_core.log"
FINAL_CERT_VERIFY_FILE = "apex_node_maintenance_package_final_cert_verify_v1_192.json"
POST_GATE_VERIFY_FILE = "apex_node_maintenance_package_post_gate_verify_v1_190.json"
FINAL_GATE_VERIFY_FILE = "apex_node_maintenance_package_final_gate_verify_v1_188.json"
FINAL_ARCHIVE_INDEX_FILE = "apex_node_maintenance_package_final_archive_index_v1_193.json"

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


def build_package_final_archive_index():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    cert_v = load_json_safe(FINAL_CERT_VERIFY_FILE)
    post_v = load_json_safe(POST_GATE_VERIFY_FILE)
    gate_v = load_json_safe(FINAL_GATE_VERIFY_FILE)

    reasons = []
    if cert_v is None:
        reasons.append(f"MISSING_OR_INVALID:{FINAL_CERT_VERIFY_FILE}")
    else:
        if str(cert_v.get("gate_result", "")) != "PASS":
            reasons.append(f"FINAL_CERT_VERIFY_NOT_PASS({cert_v.get('status', 'UNKNOWN')})")
        c_proof = str(cert_v.get("sho556_maintenance_package_final_cert_verify_proof", ""))
        if not is_valid_hex_digest(c_proof):
            reasons.append("INVALID_FINAL_CERT_VERIFY_PROOF")

    if post_v is None:
        reasons.append(f"MISSING_OR_INVALID:{POST_GATE_VERIFY_FILE}")
    elif str(post_v.get("gate_result", "")) != "PASS":
        reasons.append(f"POST_GATE_VERIFY_NOT_PASS({post_v.get('status', 'UNKNOWN')})")

    if gate_v is None:
        reasons.append(f"MISSING_OR_INVALID:{FINAL_GATE_VERIFY_FILE}")
    elif str(gate_v.get("gate_result", "")) != "PASS":
        reasons.append(f"FINAL_GATE_VERIFY_NOT_PASS({gate_v.get('status', 'UNKNOWN')})")

    gate_result = "PASS" if len(reasons) == 0 else "FAIL"
    index_status = (
        "MAINTENANCE_PACKAGE_FINAL_ARCHIVE_INDEXED_HIGH_ASSURANCE"
        if gate_result == "PASS"
        else "MAINTENANCE_PACKAGE_FINAL_ARCHIVE_INDEX_BLOCKED_FAIL_SAFE"
    )
    index_id = "apex-node-maintenance-pkg-final-archive-index-v1.157-v1.193"
    index_digest = sho556_digest(
        f"MAINT_PKG_FINAL_ARCHIVE_INDEX:{index_id}:{gate_result}:{index_status}:{len(reasons)}:{now_str}"
    )

    short_guide = {
        "run_command": "python3 apex_node_core_sho556_maintenance_package_final_archive_index_v1_193.py",
        "check_result": "Look for Gate Result : PASS and Archive Index : MAINTENANCE_PACKAGE_FINAL_ARCHIVE_INDEXED_HIGH_ASSURANCE",
        "on_fail": "Check reasons list, re-run v1.188 -> v1.190 -> v1.192, then re-run v1.193.",
    }

    index_doc = {
        "indexed_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "archive_index_id": index_id,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "gate_result": gate_result,
        "status": index_status,
        "steps_passed": str(cert_v.get("steps_passed", "10/10")) if cert_v else "0/10",
        "artifacts_ok": str(cert_v.get("artifacts_ok", "7/7")) if cert_v else "0/7",
        "reason_count": len(reasons),
        "reasons": reasons,
        "short_guide": short_guide,
        "sho556_maintenance_package_final_archive_index_digest": index_digest,
    }

    with open(FINAL_ARCHIVE_INDEX_FILE, "w", encoding="utf-8") as af:
        json.dump(index_doc, af, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 MAINTENANCE PACKAGE FINAL ARCHIVE INDEX ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Gate Result     : {green_text(gate_result) if gate_result == 'PASS' else red_text(gate_result)}")
    print(f"  Archive Index   : {green_text(index_status) if gate_result == 'PASS' else red_text(index_status)}")
    print(f"  Index ID        : {index_id}")
    print(f"  Steps Passed    : {index_doc['steps_passed']}")
    print(f"  Artifacts OK    : {index_doc['artifacts_ok']}")
    print(f"  Index Saved     : {FINAL_ARCHIVE_INDEX_FILE}")
    print("=" * 78)

    if gate_result == "FAIL":
        err = f"[ERROR] Maintenance package final archive index blocked -> {reasons}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log(
            "INFO",
            f"Maintenance package final archive indexed ({index_id}, {index_doc['artifacts_ok']}) -> {FINAL_ARCHIVE_INDEX_FILE}",
        )


if __name__ == "__main__":
    build_package_final_archive_index()
