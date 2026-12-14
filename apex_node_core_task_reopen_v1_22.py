import os
import sys
import json
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.22.0-task-reopen"
LOG_FILE = "apex_node_core.log"
STATE_FILE = "apex_node_state_v1.json"


def write_log(level, message):
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{stamp}] [{SERVER_NAME}] [{MODULE_VERSION}] [{level}] {message}"
    print(line)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def reopen_task_by_id(task_id):
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    if not os.path.isfile(STATE_FILE):
        print("=" * 78)
        print(f" {SERVER_NAME.upper()} — REOPEN TASK BY ID ({MODULE_VERSION}) ")
        print("=" * 78)
        print(f"  State File Missing : {STATE_FILE}")
        print("=" * 78)
        write_log("WARN", f"Reopen task failed: {STATE_FILE} missing.")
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

    matched_task = None
    already_pending = False

    for item in items:
        if isinstance(item, dict) and item.get("id") == task_id:
            matched_task = item
            if item.get("status") == "PENDING":
                already_pending = True
            else:
                item["status"] = "PENDING"
                item["reopened_at"] = now_str
                item.pop("completed_at", None)
                item.pop("completed_by", None)
            break

    total = len(items)
    completed = sum(1 for x in items if isinstance(x, dict) and x.get("status") == "COMPLETED")
    pending = sum(1 for x in items if isinstance(x, dict) and x.get("status") == "PENDING")

    state["metrics"] = {
        "total_queued_tasks": total,
        "completed_tasks": completed,
        "pending_tasks": pending,
    }
    state["last_updated_at"] = now_str

    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f" {SERVER_NAME.upper()} — REOPEN TASK BY ID ({MODULE_VERSION}) ")
    print("=" * 78)
    print(f"  Server Identity : {SERVER_NAME} (Standalone)")
    if matched_task is None:
        print(f"  Result          : Task ID #{task_id} not found in active queue")
    elif already_pending:
        print(f"  Result          : Task #{task_id} ('{matched_task.get('title')}') is already PENDING")
    else:
        print(f"  Reopened Task   : #{task_id} [{matched_task.get('priority', 'NORMAL')}] {matched_task.get('title')}")
    print(f"  Queue Metrics   : Total={total} | Pending={pending} | Completed={completed}")
    print("=" * 78)

    if matched_task is None:
        write_log("WARN", f"Task ID #{task_id} not found during reopen attempt")
    elif already_pending:
        write_log("INFO", f"Task ID #{task_id} already PENDING")
    else:
        write_log("INFO", f"Reopened task ID #{task_id} ('{matched_task.get('title')}') to PENDING | pending={pending}")


def main():
    args = sys.argv[1:]
    if not args:
        print("Usage: python3 apex_node_core_task_reopen_v1_22.py <task_id>")
        return
    try:
        task_id = int(args[0].strip().lstrip("#"))
    except ValueError:
        print(f"Invalid task ID: {args[0]}")
        return
    reopen_task_by_id(task_id)


if __name__ == "__main__":
    main()
