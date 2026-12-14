import os
import json
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.4.0-module-registry"
LOG_FILE = "apex_node_core.log"
STATE_FILE = "apex_node_state_v1.json"
REGISTRY_FILE = "apex_node_registry_v1_4.json"

CORE_MODULES = [
    {"version": "v1.0.0-bootstrap", "file": "apex_node_core_bootstrap_v1.py", "layer": "bootstrap_core"},
    {"version": "v1.1.0-gateway-queue", "file": "apex_node_core_gateway_queue_v1_1.py", "layer": "gateway_task_queue"},
    {"version": "v1.2.0-health-monitor", "file": "apex_node_core_health_monitor_v1_2.py", "layer": "health_monitor"},
    {"version": "v1.3.0-scope-storage", "file": "apex_node_core_scope_storage_v1_3.py", "layer": "scope_storage_snapshot"},
    {"version": "v1.4.0-module-registry", "file": "apex_node_core_module_registry_v1_4.py", "layer": "module_registry"},
]


def write_log(level, message):
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{stamp}] [{SERVER_NAME}] [{MODULE_VERSION}] [{level}] {message}"
    print(line)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def inspect_modules():
    entries = []
    present_count = 0
    for mod in CORE_MODULES:
        path = mod["file"]
        exists = os.path.isfile(path)
        size_bytes = os.path.getsize(path) if exists else 0
        if exists:
            present_count += 1
        entries.append({
            "version": mod["version"],
            "layer": mod["layer"],
            "file": path,
            "present": exists,
            "size_bytes": size_bytes,
            "status": "REGISTERED" if exists else "MISSING",
        })
    return entries, present_count, len(CORE_MODULES)


def sync_registry_to_state(present_count, total_count):
    if not os.path.isfile(STATE_FILE):
        return False
    try:
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            state = json.load(f)
        if not isinstance(state, dict):
            return False
        state.setdefault("layers", {})
        state["layers"]["module_registry"] = {
            "status": "ACTIVE",
            "role": "Core module inventory & readiness tracking",
            "registered_modules": f"{present_count}/{total_count}",
        }
        state["last_updated_at"] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with open(STATE_FILE, "w", encoding="utf-8") as f:
            json.dump(state, f, indent=2, ensure_ascii=False)
        return True
    except Exception as exc:
        write_log("WARN", f"Could not sync module_registry into state: {exc}")
        return False


def run_registry_check():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    entries, present_count, total_count = inspect_modules()
    state_synced = sync_registry_to_state(present_count, total_count)

    report = {
        "checked_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "isolation_mode": "STANDALONE_CORE",
        "registered_count": present_count,
        "total_expected": total_count,
        "state_synced": state_synced,
        "modules": entries,
    }

    with open(REGISTRY_FILE, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f" {SERVER_NAME.upper()} — MODULE REGISTRY ({MODULE_VERSION}) ")
    print("=" * 78)
    print(f"  Server Identity   : {SERVER_NAME} (Standalone)")
    print(f"  Registered Modules: {present_count}/{total_count} present")
    print(f"  State Synced      : {state_synced}")
    print("-" * 78)
    for item in entries:
        print(
            f"  • {item['version']:23} | {item['status']:10} | "
            f"{item['size_bytes']:6} B | {item['file']}"
        )
    print("=" * 78)
    print(f"  Registry Report Saved : {REGISTRY_FILE}")
    write_log("INFO", f"Module registry check complete | registered={present_count}/{total_count} | state_synced={state_synced}")


if __name__ == "__main__":
    run_registry_check()
