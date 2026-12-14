import os
import sys
import json
import shutil
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.35.0-preflight-check"
LOG_FILE = "apex_node_core.log"
STATE_FILE = "apex_node_state_v1.json"
CONFIG_FILE = "apex_node_config_v1_10.json"
PREFLIGHT_REPORT_FILE = "apex_node_preflight_v1_35.json"


def write_log(level, message):
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{stamp}] [{SERVER_NAME}] [{MODULE_VERSION}] [{level}] {message}"
    print(line)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def check_json_file(path):
    if not os.path.isfile(path):
        return {"file": path, "exists": False, "valid_json": False, "note": "missing"}
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            return {"file": path, "exists": True, "valid_json": False, "note": "root is not object"}
        return {"file": path, "exists": True, "valid_json": True, "note": "ok"}
    except Exception as exc:
        return {"file": path, "exists": True, "valid_json": False, "note": str(exc)}


def run_preflight_check():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    workspace = os.getcwd()

    py_ver = f"{sys.version_info.major}.{sys.version_info.minor}.{sys.version_info.micro}"
    py_ok = sys.version_info >= (3, 7)

    writable_ok = os.access(workspace, os.W_OK | os.R_OK)

    try:
        usage = shutil.disk_usage(workspace)
        free_mb = round(usage.free / (1024 * 1024), 2)
        disk_ok = usage.free >= (10 * 1024 * 1024)
    except Exception:
        free_mb = -1.0
        disk_ok = False

    state_check = check_json_file(STATE_FILE)
    config_check = check_json_file(CONFIG_FILE)

    all_critical_ok = py_ok and writable_ok and disk_ok
    overall_status = "READY" if all_critical_ok else "DEGRADED"

    report = {
        "checked_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "isolation_mode": "STANDALONE_CORE",
        "overall_status": overall_status,
        "workspace_dir": workspace,
        "checks": {
            "python_version": {"value": py_ver, "ok": py_ok},
            "workspace_rw": {"ok": writable_ok},
            "disk_free_mb": {"value": free_mb, "ok": disk_ok},
            "state_json": state_check,
            "config_json": config_check,
        },
    }

    with open(PREFLIGHT_REPORT_FILE, "w", encoding="utf-8") as rf:
        json.dump(report, rf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f" {SERVER_NAME.upper()} — PRE-FLIGHT READINESS CHECK ({MODULE_VERSION}) ")
    print("=" * 78)
    print(f"  Server Identity : {SERVER_NAME} (Standalone)")
    print(f"  Overall Status  : {overall_status}")
    print(f"  Python Runtime  : {py_ver} ({'OK' if py_ok else 'CHECK'})")
    print(f"  Workspace R/W   : {'OK' if writable_ok else 'DENIED'} | Free Disk: {free_mb} MB")
    print(
        f"  Core JSONs      : state={state_check['note']} | config={config_check['note']}"
    )
    print(f"  Report Saved To : {PREFLIGHT_REPORT_FILE}")
    print("=" * 78)
    write_log(
        "INFO",
        f"Preflight check completed | status={overall_status} | python={py_ver} | free_mb={free_mb} | state={state_check['note']}",
    )


if __name__ == "__main__":
    run_preflight_check()
