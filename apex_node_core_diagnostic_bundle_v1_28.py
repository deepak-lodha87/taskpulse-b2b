import os
import json
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.28.0-diagnostic-bundle"
LOG_FILE = "apex_node_core.log"
STATE_FILE = "apex_node_state_v1.json"
CONFIG_FILE = "apex_node_config_v1_10.json"
SUMMARY_FILE = "apex_node_summary_v1_6.json"
STATS_FILE = "apex_node_queue_stats_v1_24.json"
HTTP_REPORT_FILE = "apex_node_http_v1_15.json"
DIAGNOSTIC_FILE = "apex_node_diagnostic_v1_28.json"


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
            return json.load(f)
    except Exception as exc:
        return {"_parse_error": str(exc), "_file": path}


def read_tail_lines(path, max_lines=30):
    if not os.path.isfile(path):
        return []
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            lines = [ln.rstrip("\r\n") for ln in f.readlines()]
        return lines[-max_lines:]
    except Exception:
        return []


def build_diagnostic_bundle():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    workspace = os.getcwd()

    tracked_files = {
        "state": STATE_FILE,
        "config": CONFIG_FILE,
        "summary": SUMMARY_FILE,
        "queue_stats": STATS_FILE,
        "http_report": HTTP_REPORT_FILE,
        "log": LOG_FILE,
    }

    file_presence = {}
    for label, fname in tracked_files.items():
        full_path = os.path.join(workspace, fname)
        exists = os.path.isfile(full_path)
        size_bytes = os.path.getsize(full_path) if exists else 0
        file_presence[label] = {
            "file": fname,
            "exists": exists,
            "size_bytes": size_bytes,
        }

    bundle = {
        "generated_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "isolation_mode": "STANDALONE_CORE",
        "workspace_dir": workspace,
        "files": file_presence,
        "snapshots": {
            "state": load_json_safe(STATE_FILE),
            "config": load_json_safe(CONFIG_FILE),
            "summary": load_json_safe(SUMMARY_FILE),
            "queue_stats": load_json_safe(STATS_FILE),
            "http_report": load_json_safe(HTTP_REPORT_FILE),
        },
        "recent_logs": read_tail_lines(LOG_FILE, max_lines=30),
    }

    with open(DIAGNOSTIC_FILE, "w", encoding="utf-8") as df:
        json.dump(bundle, df, indent=2, ensure_ascii=False)

    present_count = sum(1 for v in file_presence.values() if v["exists"])
    log_count = len(bundle["recent_logs"])

    print("=" * 78)
    print(f" {SERVER_NAME.upper()} — DIAGNOSTIC BUNDLE ({MODULE_VERSION}) ")
    print("=" * 78)
    print(f"  Server Identity : {SERVER_NAME} (Standalone)")
    print(f"  Tracked Files   : {present_count}/{len(tracked_files)} present in workspace")
    print(f"  Recent Log Tail : {log_count} line(s) captured")
    print(f"  Bundle Saved To : {DIAGNOSTIC_FILE}")
    print("=" * 78)
    write_log(
        "INFO",
        f"Diagnostic bundle created at {DIAGNOSTIC_FILE} | files_present={present_count}/{len(tracked_files)} | log_lines={log_count}",
    )


if __name__ == "__main__":
    build_diagnostic_bundle()
