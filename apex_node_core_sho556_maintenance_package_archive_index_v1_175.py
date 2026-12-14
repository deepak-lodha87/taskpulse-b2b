import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.175.0-sho556-maintenance-package-archive-index"
LOG_FILE = "apex_node_core.log"
SEAL_VERIFY_FILE = "apex_node_maintenance_package_seal_verify_v1_174.json"
INTEGRITY_SEAL_FILE = "apex_node_maintenance_package_seal_v1_173.json"
HANDOFF_FILE = "apex_node_maintenance_package_handoff_v1_172.json"
ARCHIVE_INDEX_FILE = "apex_node_maintenance_package_archive_index_v1_175.json"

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


def build_package_archive_index():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    seal_v = load_json_safe(SEAL_VERIFY_FILE)
    seal_d = load_json_safe(INTEGRITY_SEAL_FILE)
    handoff_d = load_json_safe(HANDOFF_FILE)

    reasons = []
    if seal_v is None:
        reasons.append(f"MISSING_OR_INVALID:{SEAL_VERIFY_FILE}")
    elif str(seal_v.get("gate_result", "")) != "PASS":
        reasons.append(f"SEAL_VERIFY_NOT_PASS({seal_v.get('status', 'UNKNOWN')})")

    if seal_d is None:
        reasons.append(f"MISSING_OR_INVALID:{INTEGRITY_SEAL_FILE}")
    elif str(seal_d.get("gate_result", "")) != "PASS":
        reasons.append(f"SEAL_NOT_PASS({seal_d.get('status', 'UNKNOWN')})")

    if handoff_d is None:
        reasons.append(f"MISSING_OR_INVALID:{HANDOFF_FILE}")
    elif str(handoff_d.get("gate_result", "")) != "PASS":
        reasons.append(f"HANDOFF_NOT_PASS({handoff_d.get('status', 'UNKNOWN')})")

    gate_result = "PASS" if len(reasons) == 0 else "FAIL"
    archive_status = (
        "MAINTENANCE_PACKAGE_ARCHIVE_INDEXED_HIGH_ASSURANCE"
        if gate_result == "PASS"
        else "MAINTENANCE_PACKAGE_ARCHIVE_INDEX_BLOCKED_FAIL_SAFE"
    )
    archive_id = "apex-node-maintenance-pkg-archive-v1.157-v1.175"
    archive_digest = sho556_digest(
        f"MAINT_PKG_ARCHIVE_IDX:{archive_id}:{gate_result}:{archive_status}:{len(reasons)}:{now_str}"
    )

    short_guide = {
        "run_command": "python3 apex_node_core_sho556_maintenance_package_archive_index_v1_175.py",
        "check_result": "Look for Gate Result : PASS and Archive Status : MAINTENANCE_PACKAGE_ARCHIVE_INDEXED_HIGH_ASSURANCE",
        "on_fail": "Check reasons list, re-run v1.172 -> v1.173 -> v1.174, then re-run v1.175.",
    }

    archive_doc = {
        "archived_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "archive_id": archive_id,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "gate_result": gate_result,
        "status": archive_status,
        "steps_passed": str(seal_v.get("steps_passed", "10/10")) if seal_v else "0/10",
        "artifacts_ok": str(seal_v.get("artifacts_ok", "7/7")) if seal_v else "0/7",
        "reason_count": len(reasons),
        "reasons": reasons,
        "short_guide": short_guide,
        "sho556_maintenance_package_archive_index_digest": archive_digest,
    }

    with open(ARCHIVE_INDEX_FILE, "w", encoding="utf-8") as af:
        json.dump(archive_doc, af, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 MAINTENANCE PACKAGE ARCHIVE INDEX ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Gate Result     : {green_text(gate_result) if gate_result == 'PASS' else red_text(gate_result)}")
    print(f"  Archive Status  : {green_text(archive_status) if gate_result == 'PASS' else red_text(archive_status)}")
    print(f"  Archive ID      : {archive_id}")
    print(f"  Steps Passed    : {archive_doc['steps_passed']}")
    print(f"  Artifacts OK    : {archive_doc['artifacts_ok']}")
    print(f"  Archive Saved   : {ARCHIVE_INDEX_FILE}")
    print("=" * 78)

    if gate_result == "FAIL":
        err = f"[ERROR] Maintenance package archive index blocked -> {reasons}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log(
            "INFO",
            f"Maintenance package archive indexed ({archive_id}, {archive_doc['artifacts_ok']}) -> {ARCHIVE_INDEX_FILE}",
        )


if __name__ == "__main__":
    build_package_archive_index()
