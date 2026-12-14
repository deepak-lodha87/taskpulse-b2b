import os
import json
import hashlib
import datetime
import subprocess
import sys

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.146.0-sho556-maintenance-cycle-runner"
LOG_FILE = "apex_node_core.log"
ALERT_RECORD_FILE = "apex_node_maintenance_alert_v1_145.json"
CYCLE_REPORT_FILE = "apex_node_maintenance_cycle_v1_146.json"

PIPELINE_SCRIPTS = [
    ("v1.139_guard", "apex_node_core_sho556_stable_state_maintenance_guard_v1_139.py"),
    ("v1.140_guard_verify", "apex_node_core_sho556_maintenance_guard_verifier_v1_140.py"),
    ("v1.141_snapshot_archive", "apex_node_core_sho556_maintenance_snapshot_archiver_v1_141.py"),
    ("v1.142_snapshot_verify", "apex_node_core_sho556_maintenance_snapshot_verifier_v1_142.py"),
    ("v1.143_audit_summary", "apex_node_core_sho556_maintenance_audit_summary_v1_143.py"),
    ("v1.144_health_report", "apex_node_core_sho556_maintenance_health_reporter_v1_144.py"),
    ("v1.145_alert_dispatch", "apex_node_core_sho556_maintenance_alert_dispatch_v1_145.py"),
]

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
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")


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


def run_maintenance_cycle():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    step_results = {}
    failed_steps = []

    for step_name, script_path in PIPELINE_SCRIPTS:
        if not os.path.isfile(script_path):
            failed_steps.append(f"MISSING_SCRIPT:{script_path}")
            step_results[step_name] = {"script": script_path, "exit_code": -1, "ok": False}
            continue
        proc = subprocess.run([sys.executable, script_path], capture_output=True, text=True)
        ok = proc.returncode == 0
        step_results[step_name] = {
            "script": script_path,
            "exit_code": proc.returncode,
            "ok": ok,
        }
        if not ok:
            failed_steps.append(f"EXIT_{proc.returncode}:{script_path}")

    alert_doc = load_json_safe(ALERT_RECORD_FILE)
    alert_status = str(alert_doc.get("status", "UNKNOWN")) if isinstance(alert_doc, dict) else "MISSING_ALERT_DOC"
    chain_head = str(alert_doc.get("verified_chain_head", "")) if isinstance(alert_doc, dict) else ""
    stages_healthy = str(alert_doc.get("stages_healthy", "0/6")) if isinstance(alert_doc, dict) else "0/6"

    if len(failed_steps) > 0:
        cycle_status = "MAINTENANCE_CYCLE_FAILED"
    elif alert_status != "NO_ACTION_REQUIRED_HEALTHY":
        cycle_status = "MAINTENANCE_CYCLE_COMPLETED_WITH_ALERTS"
    else:
        cycle_status = "MAINTENANCE_CYCLE_OPTIMAL_HIGH_ASSURANCE"

    passed_count = sum(1 for v in step_results.values() if v.get("ok") is True)
    cycle_digest = sho556_digest(
        f"MAINT_CYCLE:{cycle_status}:{chain_head}:{passed_count}/{len(PIPELINE_SCRIPTS)}:{alert_status}:{now_str}"
    )

    cycle_doc = {
        "executed_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "status": cycle_status,
        "steps_passed": f"{passed_count}/{len(PIPELINE_SCRIPTS)}",
        "stages_healthy": stages_healthy,
        "alert_status": alert_status,
        "verified_chain_head": chain_head,
        "failed_steps": failed_steps,
        "steps": step_results,
        "sho556_maintenance_cycle_digest": cycle_digest,
    }

    with open(CYCLE_REPORT_FILE, "w", encoding="utf-8") as cf:
        json.dump(cycle_doc, cf, indent=2, ensure_ascii=False)

    has_alert = cycle_status != "MAINTENANCE_CYCLE_OPTIMAL_HIGH_ASSURANCE"
    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 MAINTENANCE CYCLE RUNNER ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Cycle Status    : {red_text(cycle_status) if has_alert else green_text(cycle_status)}")
    print(f"  Steps Passed    : {passed_count}/{len(PIPELINE_SCRIPTS)}")
    print(f"  Alert Status    : {alert_status}")
    print(f"  SHO-556 Digest  : {cycle_digest[:44]}...")
    print(f"  Cycle Saved     : {CYCLE_REPORT_FILE}")
    print("=" * 78)

    if has_alert:
        err = f"[ERROR] Maintenance cycle finished with issues -> status={cycle_status}, failed={failed_steps}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log(
            "INFO",
            f"Maintenance cycle optimal ({passed_count}/{len(PIPELINE_SCRIPTS)} steps passed) -> {CYCLE_REPORT_FILE}",
        )


if __name__ == "__main__":
    run_maintenance_cycle()
