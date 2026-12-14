import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.179.0-sho556-maintenance-package-final-summary"
LOG_FILE = "apex_node_core.log"
TRAIL_VERIFY_FILE = "apex_node_maintenance_package_audit_trail_verify_v1_178.json"
ARCHIVE_VERIFY_FILE = "apex_node_maintenance_package_archive_verify_v1_176.json"
HANDOFF_FILE = "apex_node_maintenance_package_handoff_v1_172.json"
FINAL_SUMMARY_FILE = "apex_node_maintenance_package_final_summary_v1_179.json"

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


def build_package_final_summary():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    trail_v = load_json_safe(TRAIL_VERIFY_FILE)
    arch_v = load_json_safe(ARCHIVE_VERIFY_FILE)
    handoff_d = load_json_safe(HANDOFF_FILE)

    reasons = []
    if trail_v is None:
        reasons.append(f"MISSING_OR_INVALID:{TRAIL_VERIFY_FILE}")
    elif str(trail_v.get("gate_result", "")) != "PASS":
        reasons.append(f"TRAIL_VERIFY_NOT_PASS({trail_v.get('status', 'UNKNOWN')})")

    if arch_v is None:
        reasons.append(f"MISSING_OR_INVALID:{ARCHIVE_VERIFY_FILE}")
    elif str(arch_v.get("gate_result", "")) != "PASS":
        reasons.append(f"ARCHIVE_VERIFY_NOT_PASS({arch_v.get('status', 'UNKNOWN')})")

    if handoff_d is None:
        reasons.append(f"MISSING_OR_INVALID:{HANDOFF_FILE}")
    elif str(handoff_d.get("gate_result", "")) != "PASS":
        reasons.append(f"HANDOFF_NOT_PASS({handoff_d.get('status', 'UNKNOWN')})")

    gate_result = "PASS" if len(reasons) == 0 else "FAIL"
    summary_status = (
        "MAINTENANCE_PACKAGE_FINAL_SUMMARY_READY_HIGH_ASSURANCE"
        if gate_result == "PASS"
        else "MAINTENANCE_PACKAGE_FINAL_SUMMARY_BLOCKED_FAIL_SAFE"
    )
    summary_id = "apex-node-maintenance-pkg-summary-v1.157-v1.179"
    summary_digest = sho556_digest(
        f"MAINT_PKG_FINAL_SUMMARY:{summary_id}:{gate_result}:{summary_status}:{len(reasons)}:{now_str}"
    )

    short_guide = {
        "run_command": "python3 apex_node_core_sho556_maintenance_package_final_summary_v1_179.py",
        "check_result": "Look for Gate Result : PASS and Summary Status : MAINTENANCE_PACKAGE_FINAL_SUMMARY_READY_HIGH_ASSURANCE",
        "on_fail": "Check reasons list, re-run v1.172 -> v1.178, then re-run v1.179.",
    }

    summary_doc = {
        "summarized_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "summary_id": summary_id,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "gate_result": gate_result,
        "status": summary_status,
        "steps_passed": str(handoff_d.get("steps_passed", "10/10")) if handoff_d else "0/10",
        "artifacts_ok": str(handoff_d.get("artifacts_ok", "7/7")) if handoff_d else "0/7",
        "entries_count": int(trail_v.get("entries_count", 3)) if trail_v else 0,
        "reason_count": len(reasons),
        "reasons": reasons,
        "short_guide": short_guide,
        "sho556_maintenance_package_final_summary_digest": summary_digest,
    }

    with open(FINAL_SUMMARY_FILE, "w", encoding="utf-8") as sf:
        json.dump(summary_doc, sf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 MAINTENANCE PACKAGE FINAL SUMMARY ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Gate Result     : {green_text(gate_result) if gate_result == 'PASS' else red_text(gate_result)}")
    print(f"  Summary Status  : {green_text(summary_status) if gate_result == 'PASS' else red_text(summary_status)}")
    print(f"  Summary ID      : {summary_id}")
    print(f"  Steps Passed    : {summary_doc['steps_passed']}")
    print(f"  Artifacts OK    : {summary_doc['artifacts_ok']}")
    print(f"  Summary Saved   : {FINAL_SUMMARY_FILE}")
    print("=" * 78)

    if gate_result == "FAIL":
        err = f"[ERROR] Maintenance package final summary blocked -> {reasons}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log(
            "INFO",
            f"Maintenance package final summary ready ({summary_id}, {summary_doc['artifacts_ok']}) -> {FINAL_SUMMARY_FILE}",
        )


if __name__ == "__main__":
    build_package_final_summary()
