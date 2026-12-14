import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.163.0-sho556-maintenance-package-health-gate"
LOG_FILE = "apex_node_core.log"
STATUS_SUMMARY_FILE = "apex_node_maintenance_package_status_v1_162.json"
SNAP_VERIFY_FILE = "apex_node_maintenance_package_snapshot_verify_v1_161.json"
FINAL_REPORT_FILE = "apex_node_maintenance_package_final_v1_159.json"
DRIFT_WATCH_FILE = "apex_node_maintenance_drift_watch_v1_156.json"
HEALTH_GATE_FILE = "apex_node_maintenance_package_health_gate_v1_163.json"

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


def evaluate_package_health_gate():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    summary_d = load_json_safe(STATUS_SUMMARY_FILE)
    snap_v = load_json_safe(SNAP_VERIFY_FILE)
    final_d = load_json_safe(FINAL_REPORT_FILE)
    drift_d = load_json_safe(DRIFT_WATCH_FILE)

    checks_passed = 0
    total_checks = 4
    reasons = []

    if summary_d is not None and str(summary_d.get("gate_result", "")) == "PASS":
        checks_passed += 1
    else:
        reasons.append(f"SUMMARY_CHECK_FAILED:{STATUS_SUMMARY_FILE}")

    if snap_v is not None and str(snap_v.get("gate_result", "")) == "PASS":
        checks_passed += 1
    else:
        reasons.append(f"SNAP_VERIFY_CHECK_FAILED:{SNAP_VERIFY_FILE}")

    if final_d is not None and str(final_d.get("gate_result", "")) == "PASS":
        checks_passed += 1
    else:
        reasons.append(f"FINAL_REPORT_CHECK_FAILED:{FINAL_REPORT_FILE}")

    if drift_d is not None and str(drift_d.get("status", "")) == "MAINTENANCE_NO_DRIFT_HIGH_ASSURANCE":
        checks_passed += 1
    else:
        reasons.append(f"DRIFT_WATCH_CHECK_FAILED:{DRIFT_WATCH_FILE}")

    gate_result = "PASS" if len(reasons) == 0 else "FAIL"
    gate_status = (
        "MAINTENANCE_PACKAGE_HEALTH_GATE_PASSED_HIGH_ASSURANCE"
        if gate_result == "PASS"
        else "MAINTENANCE_PACKAGE_HEALTH_GATE_BLOCKED_FAIL_SAFE"
    )
    gate_digest = sho556_digest(
        f"MAINT_PKG_HEALTH_GATE:{gate_result}:{gate_status}:{checks_passed}/{total_checks}:{len(reasons)}:{now_str}"
    )

    short_guide = {
        "run_command": "python3 apex_node_core_sho556_maintenance_package_health_gate_v1_163.py",
        "check_result": "Look for Gate Result : PASS and Checks Passed : 4/4",
        "on_fail": "Check reasons list, fix failing report/step, and re-run v1.163.",
    }

    gate_doc = {
        "evaluated_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "gate_result": gate_result,
        "status": gate_status,
        "checks_passed": f"{checks_passed}/{total_checks}",
        "reason_count": len(reasons),
        "reasons": reasons,
        "short_guide": short_guide,
        "sho556_maintenance_package_health_gate_digest": gate_digest,
    }

    with open(HEALTH_GATE_FILE, "w", encoding="utf-8") as gf:
        json.dump(gate_doc, gf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 MAINTENANCE PACKAGE HEALTH GATE ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Gate Result     : {green_text(gate_result) if gate_result == 'PASS' else red_text(gate_result)}")
    print(f"  Health Gate     : {green_text(gate_status) if gate_result == 'PASS' else red_text(gate_status)}")
    print(f"  Checks Passed   : {checks_passed}/{total_checks}")
    print(f"  Reasons Count   : {len(reasons)}")
    print(f"  Gate Saved      : {HEALTH_GATE_FILE}")
    print("=" * 78)

    if gate_result == "FAIL":
        err = f"[ERROR] Maintenance package health gate blocked -> {reasons}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log(
            "INFO",
            f"Maintenance package health gate PASS ({checks_passed}/{total_checks}) -> {HEALTH_GATE_FILE}",
        )


if __name__ == "__main__":
    evaluate_package_health_gate()
