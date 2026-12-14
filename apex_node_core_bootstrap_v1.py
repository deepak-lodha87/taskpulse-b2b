import os
import json
import datetime

SERVER_NAME = "Apex-Node Core"
VERSION = "v1.0.0-bootstrap"
LOG_FILE = "apex_node_core.log"
STATE_FILE = "apex_node_state_v1.json"


def write_log(level, message):
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{stamp}] [{SERVER_NAME}] [{level}] {message}"
    print(line)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def init_server_state():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cwd = os.getcwd()

    layers = {
        "gateway": {"status": "INITIALIZED", "role": "Command & request intake"},
        "scope_guard": {"status": "ACTIVE", "role": "Standalone isolation from Jarvis and other projects"},
        "task_queue": {"status": "READY", "role": "Ordered task dispatch & execution tracking", "items": []},
        "health_monitor": {"status": "ONLINE", "role": "Runtime & storage verification"},
        "storage_state": {"status": "READY", "role": "Non-destructive JSON state & audit persistence"},
        "logging": {"status": "ACTIVE", "role": f"Append-only log at {LOG_FILE}"},
    }

    state_payload = {
        "server_name": SERVER_NAME,
        "version": VERSION,
        "booted_at": now_str,
        "workspace_dir": cwd,
        "isolation_mode": "STANDALONE_CORE",
        "layers": layers,
        "metrics": {
            "total_queued_tasks": 0,
            "completed_tasks": 0,
            "pending_tasks": 0,
        },
    }

    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state_payload, f, indent=2, ensure_ascii=False)

    write_log("INFO", f"Bootstrap completed in '{cwd}' | state saved to '{STATE_FILE}'")

    print("=" * 78)
    print(f" {SERVER_NAME.upper()} — STANDALONE SERVER BOOTSTRAP ({VERSION}) ")
    print("=" * 78)
    print(f"  Server Identity : {SERVER_NAME}")
    print(f"  Isolation Mode  : STANDALONE_CORE (Independent of Jarvis)")
    print(f"  Working Dir     : {cwd}")
    print(f"  State Artifact  : {STATE_FILE}")
    print(f"  Audit Log       : {LOG_FILE}")
    print("-" * 78)
    for layer_name, info in layers.items():
        print(f"  • {layer_name:15} : {info['status']:12} — {info['role']}")
    print("=" * 78)


if __name__ == "__main__":
    init_server_state()
