import os
import json
import shutil
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.2.0-health-monitor"
LOG_FILE = "apex_node_core.log"
STATE_FILE = "apex_node_state_v1.json"
HEALTH_FILE = "apex_node_health_v1_2.json"

REQUIRED_LAYERS = [
    "gateway",
    "scope_guard",
    "task_queue",
    "health_monitor",
    "storage_state",
    "logging",
]


def write_log(level, message):
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{stamp}] [{SERVER_NAME}] [{MODULE_VERSION}] [{level}] {message}"
    print(line)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def inspect_disk_space(path="."):
    try:
        usage = shutil.disk_usage(path)
        free_mb = round(usage.free / (1024 * 1024), 2)
        total_mb = round(usage.total / (1024 * 1024), 2)
        return {
            "available": True,
            "free_mb": free_mb,
            "total_mb": total_mb,
        }
    except Exception as exc:
        return {
            "available": False,
            "error": str(exc),
        }


def inspect_state_file():
    if not os.path.isfile(STATE_FILE):
        return {
            "exists": False,
            "valid_json": False,
            "missing_layers": list(REQUIRED_LAYERS),
            "metrics": {},
        }

    try:
        size_bytes = os.path.getsize(STATE_FILE)
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            return {
                "exists": True,
                "size_bytes": size_bytes,
                "valid_json": False,
                "missing_layers": list(REQUIRED_LAYERS),
                "metrics": {},
            }

        layers = data.get("layers", {})
        if not isinstance(layers, dict):
            layers = {}
        missing = [name for name in REQUIRED_LAYERS if name not in layers]
        metrics = data.get("metrics", {}) if isinstance(data.get("metrics"), dict) else {}

        return {
            "exists": True,
            "size_bytes": size_bytes,
            "valid_json": True,
            "server_name": data.get("server_name", SERVER_NAME),
            "isolation_mode": data.get("isolation_mode", "STANDALONE_CORE"),
            "missing_layers": missing,
            "metrics": metrics,
        }
    except Exception as exc:
        return {
            "exists": True,
            "valid_json": False,
            "error": str(exc),
            "missing_layers": list(REQUIRED_LAYERS),
            "metrics": {},
        }


def run_health_check():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    disk = inspect_disk_space(".")
    state_info = inspect_state_file()
    log_exists = os.path.isfile(LOG_FILE)
    log_size = os.path.getsize(LOG_FILE) if log_exists else 0

    issues = []
    if not state_info.get("exists"):
        issues.append(f"Missing state file: {STATE_FILE}")
    elif not state_info.get("valid_json"):
        issues.append(f"Corrupt or non-object JSON in {STATE_FILE}")
    elif state_info.get("missing_layers"):
        issues.append(f"Missing core layers: {', '.join(state_info['missing_layers'])}")

    if not log_exists:
        issues.append(f"Missing log file: {LOG_FILE}")

    if disk.get("available") and disk.get("free_mb", 0) < 50:
        issues.append(f"Low free storage space: {disk.get('free_mb')} MB")

    overall_status = "HEALTHY" if not issues else "DEGRADED"

    report = {
        "checked_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "isolation_mode": "STANDALONE_CORE",
        "overall_status": overall_status,
        "issues": issues,
        "state_check": state_info,
        "log_check": {
            "exists": log_exists,
            "size_bytes": log_size,
        },
        "disk_check": disk,
    }

    with open(HEALTH_FILE, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f" {SERVER_NAME.upper()} — HEALTH MONITOR ({MODULE_VERSION}) ")
    print("=" * 78)
    print(f"  Server Identity : {SERVER_NAME} (Standalone)")
    print(f"  Overall Status  : {overall_status}")
    print(f"  State File      : {STATE_FILE} (valid={state_info.get('valid_json')})")
    print(f"  Log File        : {LOG_FILE} (exists={log_exists}, size={log_size} B)")
    if disk.get("available"):
        print(f"  Storage Space   : {disk['free_mb']} MB free / {disk['total_mb']} MB total")
    if issues:
        print("-" * 78)
        print("  Detected Issues:")
        for item in issues:
            print(f"    - {item}")
    print("=" * 78)
    print(f"  Health Report Saved To : {HEALTH_FILE}")
    write_log("INFO", f"Health check completed | status={overall_status} | issues={len(issues)}")


if __name__ == "__main__":
    run_health_check()
