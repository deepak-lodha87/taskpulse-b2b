import os
import sys
import json
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.7.0-task-scheduler"
LOG_FILE = "apex_node_core.log"
STATE_FILE = "apex_node_state_v1.json"
CHECKPOINT_FILE = "apex_node_checkpoint_v1_7.json"


def write_log(level, message):
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{stamp}] [{SERVER_NAME}] [{MODULE_VERSION}] [{level}] {message}"
    print(line)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def load_state_safe():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    default_state = {
        "server_name": SERVER_NAME,
        "version": MODULE_VERSION,
        "booted_at": now_str,
        "workspace_dir": os.getcwd(),
        "isolation_mode": "STANDALONE_CORE",
        "layers": {
            "gateway": {"status": "ONLINE", "role": "Command & request intake"},
            "scope_guard": {"status": "ACTIVE", "role": "Standalone isolation from Jarvis and other projects"},
            "task_queue": {"status": "ACTIVE", "role": "Ordered task dispatch & execution tracking", "items": []},
            "health_monitor": {"status": "ONLINE", "role": "Runtime & storage verification"},
            "storage_state": {"status": "READY", "role": "Non-destructive JSON state & audit persistence"},
            "logging": {"status": "ACTIVE", "role": f"Append-only log at {LOG_FILE}"},
        },
        "metrics": {
            "total_queued_tasks": 0,
            "completed_tasks": 0,
            "pending_tasks": 0,
        },
    }

    if not os.path.isfile(STATE_FILE):
        return default_state

    try:
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            return default_state
        data.setdefault("layers", default_state["layers"])
        data["layers"].setdefault("task_queue", default_state["layers"]["task_queue"])
        data["layers"]["task_queue"].setdefault("items", [])
        data.setdefault("metrics", default_state["metrics"])
        return data
    except Exception as exc:
        write_log("WARN", f"State load fallback used: {exc}")
        return default_state


def refresh_metrics(state):
    items = state["layers"]["task_queue"].get("items", [])
    total = len(items)
    completed = sum(1 for x in items if x.get("status") == "COMPLETED")
    pending = sum(1 for x in items if x.get("status") == "PENDING")
    state["metrics"] = {
        "total_queued_tasks": total,
        "completed_tasks": completed,
        "pending_tasks": pending,
    }


def save_state_safe(state):
    refresh_metrics(state)
    state["last_updated_at"] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2, ensure_ascii=False)


def run_batch(limit=1):
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    state = load_state_safe()
    items = state["layers"]["task_queue"].get("items", [])

    prio_order = {"HIGH": 0, "MEDIUM": 1, "NORMAL": 2}
    pending_indices = [
        idx for idx, item in enumerate(items) if isinstance(item, dict) and item.get("status") == "PENDING"
    ]
    pending_indices.sort(
        key=lambda idx: (
            prio_order.get(items[idx].get("priority", "NORMAL"), 2),
            items[idx].get("id", 0),
        )
    )

    executed = []
    for idx in pending_indices[: max(0, int(limit))]:
        items[idx]["status"] = "COMPLETED"
        items[idx]["completed_at"] = now_str
        executed.append({
            "id": items[idx].get("id"),
            "priority": items[idx].get("priority", "NORMAL"),
            "title": items[idx].get("title"),
        })

    save_state_safe(state)

    checkpoint = {
        "resumed_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "isolation_mode": "STANDALONE_CORE",
        "batch_limit": limit,
        "executed_count": len(executed),
        "executed_tasks": executed,
        "metrics_after_run": state["metrics"],
    }

    with open(CHECKPOINT_FILE, "w", encoding="utf-8") as f:
        json.dump(checkpoint, f, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f" {SERVER_NAME.upper()} — RESUME & BATCH SCHEDULER ({MODULE_VERSION}) ")
    print("=" * 78)
    print(f"  Server Identity : {SERVER_NAME} (Standalone)")
    print(f"  Session Status  : RESUMED at {now_str}")
    print(f"  Executed Tasks  : {len(executed)} (limit={limit})")
    for t in executed:
        print(f"    - #{t['id']} [{t['priority']}] {t['title']} -> COMPLETED")
    print(
        f"  Queue Metrics   : Total={state['metrics']['total_queued_tasks']} | "
        f"Pending={state['metrics']['pending_tasks']} | "
        f"Completed={state['metrics']['completed_tasks']}"
    )
    print(f"  Checkpoint File : {CHECKPOINT_FILE}")
    print("=" * 78)
    write_log(
        "INFO",
        f"Session resumed | executed={len(executed)} | pending={state['metrics']['pending_tasks']} | completed={state['metrics']['completed_tasks']}",
    )


def main():
    args = sys.argv[1:]
    limit = 1
    if args:
        try:
            limit = max(0, int(args[0]))
        except ValueError:
            limit = 1
    run_batch(limit=limit)


if __name__ == "__main__":
    main()
