import os
import sys
import json
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.8.0-service-dispatcher"
LOG_FILE = "apex_node_core.log"
STATE_FILE = "apex_node_state_v1.json"
DISPATCH_FILE = "apex_node_dispatch_v1_8.json"


def write_log(level, message):
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{stamp}] [{SERVER_NAME}] [{MODULE_VERSION}] [{level}] {message}"
    print(line)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def load_state_safe():
    if not os.path.isfile(STATE_FILE):
        return {}
    try:
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception as exc:
        write_log("WARN", f"State load fallback in dispatcher: {exc}")
        return {}


def dispatch_command(action="ping"):
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cmd = (action or "ping").strip().lower()
    state = load_state_safe()
    layers = state.get("layers", {}) if isinstance(state.get("layers"), dict) else {}
    metrics = state.get("metrics", {}) if isinstance(state.get("metrics"), dict) else {}

    if cmd == "queue-summary":
        result = {
            "route": "task_queue",
            "metrics": {
                "total": metrics.get("total_queued_tasks", 0),
                "pending": metrics.get("pending_tasks", 0),
                "completed": metrics.get("completed_tasks", 0),
            },
        }
    elif cmd == "layers":
        result = {
            "route": "service_registry",
            "active_layers": sorted(list(layers.keys())),
            "layer_count": len(layers),
        }
    else:
        cmd = "ping"
        result = {
            "route": "gateway_health",
            "pong": True,
            "state_file_present": os.path.isfile(STATE_FILE),
            "log_file_present": os.path.isfile(LOG_FILE),
        }

    payload = {
        "dispatched_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "isolation_mode": "STANDALONE_CORE",
        "command": cmd,
        "result": result,
    }

    with open(DISPATCH_FILE, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f" {SERVER_NAME.upper()} — SERVICE DISPATCHER ({MODULE_VERSION}) ")
    print("=" * 78)
    print(f"  Server Identity : {SERVER_NAME} (Standalone)")
    print(f"  Command         : {cmd}")
    print(f"  Target Route    : {result.get('route')}")
    print(f"  Details         : {json.dumps(result, ensure_ascii=False)}")
    print(f"  Dispatch Saved  : {DISPATCH_FILE}")
    print("=" * 78)
    write_log("INFO", f"Dispatched command='{cmd}' via route='{result.get('route')}'")


def main():
    args = sys.argv[1:]
    cmd = args[0] if args else "ping"
    dispatch_command(cmd)


if __name__ == "__main__":
    main()
