import os
import sys
import json
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.25.0-task-restore-deleted"
LOG_FILE = "apex_node_core.log"
STATE_FILE = "apex_node_state_v1.json"
DELETED_TASKS_FILE = "apex_node_deleted_tasks_v1_23.json"


def write_log(level, message):
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{stamp}] [{SERVER_NAME}] [{MODULE_VERSION}] [{level}] {message}"
    print(line)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def load_or_init_state():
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
        data["layers"].setdefault(
            "task_queue",
            {"status": "ACTIVE", "role": "Ordered task dispatch & execution tracking", "items": []},
        )
        data["layers"]["task_queue"].setdefault("items", [])
        return data
    except Exception as exc:
        write_log("WARN", f"State load fallback in restore: {exc}")
        return default_state


def load_deleted_list():
    if not os.path.isfile(DELETED_TASKS_FILE):
        return []
    try:
        with open(DELETED_TASKS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, list) else []
    except Exception as exc:
        write_log("WARN", f"Deleted archive read fallback in restore: {exc}")
        return []


def restore_deleted_task(task_id):
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    deleted_list = load_deleted_list()

    restored_task = None
    remaining_deleted = []

    for item in deleted_list:
        if restored_task is None and isinstance(item, dict) and item.get("id") == task_id:
            restored_task = dict(item)
            restored_task.pop("deleted_at", None)
            restored_task["restored_at"] = now_str
        else:
            remaining_deleted.append(item)

    if restored_task is None:
        print("=" * 78)
        print(f" {SERVER_NAME.upper()} — RESTORE DELETED TASK ({MODULE_VERSION}) ")
        print("=" * 78)
        print(f"  Server Identity : {SERVER_NAME} (Standalone)")
        print(f"  Result          : Task ID #{task_id} not found in {DELETED_TASKS_FILE}")
        print("=" * 78)
        write_log("WARN", f"Restore skipped: Task ID #{task_id} not found in deleted archive")
        return

    with open(DELETED_TASKS_FILE, "w", encoding="utf-8") as df:
        json.dump(remaining_deleted, df, indent=2, ensure_ascii=False)

    state = load_or_init_state()
    items = state["layers"]["task_queue"].get("items", [])
    if not isinstance(items, list):
        items = []

    existing_ids = {x.get("id") for x in items if isinstance(x, dict) and "id" in x}
    if restored_task.get("id") in existing_ids:
        max_id = max([int(x) for x in existing_ids if isinstance(x, int)] + [0])
        restored_task["original_id"] = restored_task.get("id")
        restored_task["id"] = max_id + 1

    items.append(restored_task)
    state["layers"]["task_queue"]["items"] = items

    total = len(items)
    completed = sum(1 for x in items if isinstance(x, dict) and x.get("status") == "COMPLETED")
    pending = sum(1 for x in items if isinstance(x, dict) and x.get("status") == "PENDING")

    state["metrics"] = {
        "total_queued_tasks": total,
        "completed_tasks": completed,
        "pending_tasks": pending,
    }
    state["last_updated_at"] = now_str

    with open(STATE_FILE, "w", encoding="utf-8") as sf:
        json.dump(state, sf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f" {SERVER_NAME.upper()} — RESTORE DELETED TASK ({MODULE_VERSION}) ")
    print("=" * 78)
    print(f"  Server Identity : {SERVER_NAME} (Standalone)")
    print(f"  Restored Task   : #{restored_task.get('id')} [{restored_task.get('priority', 'NORMAL')}] {restored_task.get('title')}")
    print(f"  Queue Metrics   : Total={total} | Pending={pending} | Completed={completed}")
    print(f"  State Updated   : {STATE_FILE}")
    print("=" * 78)
    write_log("INFO", f"Restored deleted task #{restored_task.get('id')} ('{restored_task.get('title')}') to active queue")


def main():
    args = sys.argv[1:]
    if not args:
        print("Usage: python3 apex_node_core_task_restore_deleted_v1_25.py <task_id>")
        return
    try:
        task_id = int(args[0].strip().lstrip("#"))
    except ValueError:
        print(f"Invalid task ID: {args[0]}")
        return
    restore_deleted_task(task_id)


if __name__ == "__main__":
    main()
