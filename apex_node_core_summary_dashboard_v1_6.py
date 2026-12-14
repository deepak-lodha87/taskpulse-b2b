import os
import json
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.6.0-summary-dashboard"
LOG_FILE = "apex_node_core.log"
STATE_FILE = "apex_node_state_v1.json"
HEALTH_FILE = "apex_node_health_v1_2.json"
SNAPSHOT_FILE = "apex_node_snapshot_v1_3.json"
REGISTRY_FILE = "apex_node_registry_v1_4.json"
AUDIT_FILE = "apex_node_audit_v1_5.json"
SUMMARY_FILE = "apex_node_summary_v1_6.json"


def write_log(level, message):
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{stamp}] [{SERVER_NAME}] [{MODULE_VERSION}] [{level}] {message}"
    print(line)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def load_json_safe(path):
    if not os.path.isfile(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else None
    except Exception as exc:
        write_log("WARN", f"Failed to read {path}: {exc}")
        return None


def build_summary():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    state_data = load_json_safe(STATE_FILE)
    health_data = load_json_safe(HEALTH_FILE)
    snap_data = load_json_safe(SNAPSHOT_FILE)
    reg_data = load_json_safe(REGISTRY_FILE)
    audit_data = load_json_safe(AUDIT_FILE)

    metrics = state_data.get("metrics", {}) if state_data and isinstance(state_data.get("metrics"), dict) else {}
    health_status = health_data.get("overall_status", "UNKNOWN") if health_data else "NOT_CHECKED"
    scope_info = snap_data.get("scope_verification", {}) if snap_data and isinstance(snap_data.get("scope_verification"), dict) else {}
    reg_summary = (
        f"{reg_data.get('registered_count', 0)}/{reg_data.get('total_expected', 0)}"
        if reg_data
        else "NOT_CHECKED"
    )
    level_counts = audit_data.get("level_counts", {}) if audit_data and isinstance(audit_data.get("level_counts"), dict) else {}

    summary_payload = {
        "generated_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "isolation_mode": "STANDALONE_CORE",
        "health_status": health_status,
        "scope_isolated": scope_info.get("isolated", False),
        "queue_metrics": {
            "total": metrics.get("total_queued_tasks", 0),
            "pending": metrics.get("pending_tasks", 0),
            "completed": metrics.get("completed_tasks", 0),
        },
        "module_registry": reg_summary,
        "log_summary": {
            "total_lines": audit_data.get("total_lines", 0) if audit_data else 0,
            "info": level_counts.get("INFO", 0),
            "warn": level_counts.get("WARN", 0),
            "error": level_counts.get("ERROR", 0),
        },
        "artifacts_present": {
            "state": state_data is not None,
            "health": health_data is not None,
            "snapshot": snap_data is not None,
            "registry": reg_data is not None,
            "audit": audit_data is not None,
        },
    }

    with open(SUMMARY_FILE, "w", encoding="utf-8") as f:
        json.dump(summary_payload, f, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f" {SERVER_NAME.upper()} — SUMMARY DASHBOARD ({MODULE_VERSION}) ")
    print("=" * 78)
    print(f"  Server Identity : {SERVER_NAME} (Standalone)")
    print(f"  Health Status   : {health_status}")
    print(f"  Scope Isolated  : {summary_payload['scope_isolated']}")
    print(
        f"  Queue Metrics   : Total={summary_payload['queue_metrics']['total']} | "
        f"Pending={summary_payload['queue_metrics']['pending']} | "
        f"Completed={summary_payload['queue_metrics']['completed']}"
    )
    print(f"  Module Registry : {reg_summary}")
    print(
        f"  Log Audit       : Lines={summary_payload['log_summary']['total_lines']} | "
        f"INFO={summary_payload['log_summary']['info']} | "
        f"WARN={summary_payload['log_summary']['warn']} | "
        f"ERROR={summary_payload['log_summary']['error']}"
    )
    print("=" * 78)
    print(f"  Summary Saved To : {SUMMARY_FILE}")
    write_log("INFO", f"Summary dashboard generated at {SUMMARY_FILE} | health={health_status}")


if __name__ == "__main__":
    build_summary()
