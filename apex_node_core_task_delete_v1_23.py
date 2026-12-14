import os
import sys
import json
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.23.0-task-delete"
LOG_FILE = "apex_node_core.log"
STATE_FILE = "apex_node_state_v1.json"
DELETED_TASKS_FILE = "apex_node_deleted_tasks_v1_23.json"


def write_log(level, message):
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{stamp}] [{SERVER_NAME}] [{MODULE_VERSION}] [{level}] {message}"
    print(line)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def load_deleted_list():
    if not os.path.isfile(DELETED_TASKS_FILE):
        return []
    try:
        with open(DELETED_TASKS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, list) else []
    except Exception as exc:
        write_log("WARN", f"Deleted archive read fallback: {exc}")
        return []


def delete_task_by_id(task_id):
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    if not os.path.isfile(STATE_FILE):
        print("=" * 78)
        print(f" {SERVER_NAME.upper()} — DELETE TASK BY ID ({MODULE_VERSION}) ")
        print("=" * 78)
        print(f"  State File Missing : {STATE_FILE}")
        print("=" * 78)
        write_log("WARN", f"Delete task failed: {STATE_FILE} missing.")
        return

    with open(STATE_FILE, "r", encoding="utf-8") as f:
        state = json.load(f)

    if not isinstance(state, dict):
        write_log("ERROR", f"Invalid state JSON in {STATE_FILE}")
        return

    state.setdefault("layers", {})
    state["layers"].setdefault(
        "task_queue",
        {"status": "ACTIVE", "role": "Ordered task dispatch & execution tracking", "items": []},
    )
    items = state["layers"]["task_queue"].get("items", [])
    if not isinstance(items, list):
        items = []

    removed_task = None
    kept_items = []

    for item in items:
        if removed_task is None and isinstance(item, dict) and item.get("id") == task_id:
            removed_task = dict(item)
            removed_task["deleted_at"] = now_str
        else:
            kept_items.append(item)

    if removed_task is not None:
        deleted_history = load_deleted_list()
        deleted_history.append(removed_task)
        with open(DELETED_TASKS_FILE, "w", encoding="utf-8") as df:
            json.dump(deleted_history, df, indent=2, ensure_ascii=False)

    state["layers"]["task_queue"]["items"] = kept_items
    total = len(kept_items)
    completed = sum(1 for x in kept_items if isinstance(x, dict) and x.get("status") == "COMPLETED")
    pending = sum(1 for x in kept_items if isinstance(x, dict) and x.get("status") == "PENDING")

    state["metrics"] = {
        "total_queued_tasks": total,
        "completed_tasks": completed,
        "pending_tasks": pending,
    }
    state["last_updated_at"] = now_str

    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f" {SERVER_NAME.upper()} — DELETE TASK BY ID ({MODULE_VERSION}) ")
    print("=" * 78)
    print(f"  Server Identity : {SERVER_NAME} (Standalone)")
    if removed_task is None:
        print(f"  Result          : Task ID #{task_id} not found in active queue")
    else:
        print(f"  Removed Task    : #{task_id} [{removed_task.get('priority', 'NORMAL')}] {removed_task.get('title')}")
        print(f"  Archived To     : {DELETED_TASKS_FILE}")
    print(f"  Queue Metrics   : Total={total} | Pending={pending} | Completed={completed}")
    print("=" * 78)

    if removed_task is None:
        write_log("WARN", f"Delete skipped: Task ID #{task_id} not found")
    else:
        write_log("INFO", f"Removed task ID #{task_id} ('{removed_task.get('title')}') and archived to {DELETED_TASKS_FILE}")


def main():
    args = sys.argv[1:]
    if not args:
        print("Usage: python3 apex_node_core_task_delete_v1_23.py <task_id>")
        return
    try:
        task_id = int(args[0].strip().lstrip("#"))
    except ValueError:
        print(f"Invalid task ID: {args[0]}")
        return
    delete_task_by_id(task_id)


if __name__ == "__main__":
    main()
