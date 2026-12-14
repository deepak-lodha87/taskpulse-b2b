import os
import json
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.3.0-scope-storage"
LOG_FILE = "apex_node_core.log"
STATE_FILE = "apex_node_state_v1.json"
SNAPSHOT_FILE = "apex_node_snapshot_v1_3.json"


def write_log(level, message):
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{stamp}] [{SERVER_NAME}] [{MODULE_VERSION}] [{level}] {message}"
    print(line)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def load_state_safe():
    if not os.path.isfile(STATE_FILE):
        return None
    try:
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else None
    except Exception as exc:
        write_log("WARN", f"Failed to parse state file during snapshot: {exc}")
        return None


def verify_scope_isolation(state_data):
    if not state_data:
        return {
            "isolated": False,
            "reason": "State file missing or unreadable",
        }
    mode = state_data.get("isolation_mode", "UNKNOWN")
    isolated = mode == "STANDALONE_CORE"
    return {
        "isolated": isolated,
        "isolation_mode": mode,
        "reason": "Standalone server scope verified" if isolated else "Non-standalone mode detected",
    }


def create_storage_snapshot():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    state_data = load_state_safe()
    scope_check = verify_scope_isolation(state_data)

    snapshot_payload = {
        "snapshotted_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "scope_verification": scope_check,
        "source_state_file": STATE_FILE,
        "source_state_present": state_data is not None,
        "metrics_snapshot": state_data.get("metrics", {}) if state_data else {},
        "layers_snapshot": list(state_data.get("layers", {}).keys()) if state_data and isinstance(state_data.get("layers"), dict) else [],
    }

    with open(SNAPSHOT_FILE, "w", encoding="utf-8") as f:
        json.dump(snapshot_payload, f, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f" {SERVER_NAME.upper()} — SCOPE GUARD & STORAGE SNAPSHOT ({MODULE_VERSION}) ")
    print("=" * 78)
    print(f"  Server Identity : {SERVER_NAME} (Standalone)")
    print(f"  Scope Isolated  : {scope_check['isolated']} ({scope_check.get('isolation_mode', 'N/A')})")
    print(f"  State Present   : {snapshot_payload['source_state_present']}")
    print(f"  Snapshot Saved  : {SNAPSHOT_FILE}")
    print("=" * 78)
    write_log(
        "INFO",
        f"Snapshot created at {SNAPSHOT_FILE} | scope_isolated={scope_check['isolated']} | state_present={snapshot_payload['source_state_present']}",
    )


if __name__ == "__main__":
    create_storage_snapshot()
