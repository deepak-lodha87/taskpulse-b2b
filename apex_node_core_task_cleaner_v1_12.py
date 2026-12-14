import os
import json
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.12.0-task-cleaner"
LOG_FILE = "apex_node_core.log"
STATE_FILE = "apex_node_state_v1.json"
ARCHIVE_TASKS_FILE = "apex_node_completed_tasks_v1_12.json"


def write_log(level, message):
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{stamp}] [{SERVER_NAME}] [{MODULE_VERSION}] [{level}] {message}"
    print(line)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def load_json_list_safe(path):
    if not os.path.isfile(path):
        return []
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, list) else []
    except Exception as exc:
        write_log("WARN", f"Failed to read archive list from {path}: {exc}")
        return []


def archive_completed_tasks():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    if not os.path.isfile(STATE_FILE):
        print("=" * 78)
        print(f" {SERVER_NAME.upper()} — COMPLETED TASK ARCHIVER ({MODULE_VERSION}) ")
        print("=" * 78)
        print(f"  State File Missing : {STATE_FILE}")
        print("=" * 78)
        write_log("WARN", f"Task cleaner skipped: {STATE_FILE} not found.")
        return

    with open(STATE_FILE, "r", encoding="utf-8") as f:
        state = json.load(f)

    if not isinstance(state, dict):
        write_log("ERROR", f"Invalid state root in {STATE_FILE}")
        return

    state.setdefault("layers", {})
    state["layers"].setdefault("task_queue", {"status": "ACTIVE", "role": "Ordered task dispatch & execution tracking", "items": []})
    items = state["layers"]["task_queue"].get("items", [])
    if not isinstance(items, list):
        items = []

    completed_now = []
    remaining_items = []
    for item in items:
        if isinstance(item, dict) and item.get("status") == "COMPLETED":
            item_copy = dict(item)
            item_copy["archived_at"] = now_str
            completed_now.append(item_copy)
        else:
            remaining_items.append(item)

    existing_archive = load_json_list_safe(ARCHIVE_TASKS_FILE)
    existing_archive.extend(completed_now)
    with open(ARCHIVE_TASKS_FILE, "w", encoding="utf-8") as af:
        json.dump(existing_archive, af, indent=2, ensure_ascii=False)

    state["layers"]["task_queue"]["items"] = remaining_items
    pending_count = sum(1 for x in remaining_items if isinstance(x, dict) and x.get("status") == "PENDING")
    state["metrics"] = {
        "total_queued_tasks": len(remaining_items),
        "completed_tasks": 0,
        "pending_tasks": pending_count,
    }
    state["last_updated_at"] = now_str

    with open(STATE_FILE, "w", encoding="utf-8") as sf:
        json.dump(state, sf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f" {SERVER_NAME.upper()} — COMPLETED TASK ARCHIVER ({MODULE_VERSION}) ")
    print("=" * 78)
    print(f"  Server Identity   : {SERVER_NAME} (Standalone)")
    print(f"  Archived Now      : {len(completed_now)} task(s)")
    print(f"  Active Queue Left : {len(remaining_items)} item(s) ({pending_count} PENDING)")
    print(f"  Archive File      : {ARCHIVE_TASKS_FILE}")
    print("=" * 78)
    write_log(
        "INFO",
        f"Archived {len(completed_now)} completed task(s) to {ARCHIVE_TASKS_FILE} | active_left={len(remaining_items)}",
    )


if __name__ == "__main__":
    archive_completed_tasks()
