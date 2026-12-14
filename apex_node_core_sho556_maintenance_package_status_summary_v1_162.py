import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.162.0-sho556-maintenance-package-status-summary"
LOG_FILE = "apex_node_core.log"
SNAP_VERIFY_FILE = "apex_node_maintenance_package_snapshot_verify_v1_161.json"
FINAL_REPORT_FILE = "apex_node_maintenance_package_final_v1_159.json"
DRIFT_WATCH_FILE = "apex_node_maintenance_drift_watch_v1_156.json"
STATUS_SUMMARY_FILE = "apex_node_maintenance_package_status_v1_162.json"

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


def build_package_status_summary():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    snap_v = load_json_safe(SNAP_VERIFY_FILE)
    final_d = load_json_safe(FINAL_REPORT_FILE)
    drift_d = load_json_safe(DRIFT_WATCH_FILE)

    reasons = []
    if snap_v is None:
        reasons.append(f"MISSING_OR_INVALID:{SNAP_VERIFY_FILE}")
    elif str(snap_v.get("gate_result", "")) != "PASS":
        reasons.append(f"SNAP_VERIFY_NOT_PASS({snap_v.get('status', 'UNKNOWN')})")

    if final_d is None:
        reasons.append(f"MISSING_OR_INVALID:{FINAL_REPORT_FILE}")
    elif str(final_d.get("gate_result", "")) != "PASS":
        reasons.append(f"FINAL_NOT_PASS({final_d.get('status', 'UNKNOWN')})")

    if drift_d is None:
        reasons.append(f"MISSING_OR_INVALID:{DRIFT_WATCH_FILE}")
    elif str(drift_d.get("status", "")) != "MAINTENANCE_NO_DRIFT_HIGH_ASSURANCE":
        reasons.append(f"DRIFT_NOT_CLEAR({drift_d.get('status', 'UNKNOWN')})")

    gate_result = "PASS" if len(reasons) == 0 else "FAIL"
    summary_status = (
        "MAINTENANCE_PACKAGE_HEALTHY_HIGH_ASSURANCE"
        if gate_result == "PASS"
        else "MAINTENANCE_PACKAGE_ATTENTION_REQUIRED"
    )
    summary_digest = sho556_digest(
        f"MAINT_PKG_SUMMARY:{gate_result}:{summary_status}:{len(reasons)}:{now_str}"
    )

    short_guide = {
        "run_command": "python3 apex_node_core_sho556_maintenance_package_status_summary_v1_162.py",
        "check_result": "Look for Gate Result : PASS and apex_node_maintenance_package_status_v1_162.json",
        "on_fail": "Inspect reasons, run v1.158 -> v1.159 -> v1.160 -> v1.161, then re-run v1.162.",
    }

    summary = {
        "summarized_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "gate_result": gate_result,
        "status": summary_status,
        "steps_passed": str(final_d.get("steps_passed", "0/10")) if final_d else "0/10",
        "sources_verified": str(snap_v.get("sources_verified", "0/3")) if snap_v else "0/3",
        "reason_count": len(reasons),
        "reasons": reasons,
        "short_guide": short_guide,
        "sho556_maintenance_package_status_digest": summary_digest,
    }

    with open(STATUS_SUMMARY_FILE, "w", encoding="utf-8") as sf:
        json.dump(summary, sf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 MAINTENANCE PACKAGE STATUS SUMMARY ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Gate Result     : {green_text(gate_result) if gate_result == 'PASS' else red_text(gate_result)}")
    print(f"  Summary Status  : {green_text(summary_status) if gate_result == 'PASS' else red_text(summary_status)}")
    print(f"  Steps Passed    : {summary['steps_passed']}")
    print(f"  Sources Verified: {summary['sources_verified']}")
    print(f"  Reasons Count   : {len(reasons)}")
    print(f"  Summary Saved   : {STATUS_SUMMARY_FILE}")
    print("=" * 78)

    if gate_result == "FAIL":
        err = f"[ERROR] Maintenance package status summary flagged issues -> {reasons}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log(
            "INFO",
            f"Maintenance package status summary PASS ({summary['steps_passed']}, {summary['sources_verified']}) -> {STATUS_SUMMARY_FILE}",
        )


if __name__ == "__main__":
    build_package_status_summary()
