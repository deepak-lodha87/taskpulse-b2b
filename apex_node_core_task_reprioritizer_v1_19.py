import os
import sys
import json
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.19.0-task-reprioritizer"
LOG_FILE = "apex_node_core.log"
STATE_FILE = "apex_node_state_v1.json"

VALID_PRIORITIES = ("HIGH", "MEDIUM", "NORMAL")


def write_log(level, message):
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{stamp}] [{SERVER_NAME}] [{MODULE_VERSION}] [{level}] {message}"
    print(line)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def reprioritize_task(task_id, new_priority):
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    prio = (new_priority or "").strip().upper()

    if prio not in VALID_PRIORITIES:
        print(f"Invalid priority '{new_priority}'. Allowed: {', '.join(VALID_PRIORITIES)}")
        return

    if not os.path.isfile(STATE_FILE):
        print("=" * 78)
        print(f" {SERVER_NAME.upper()} — TASK REPRIORITIZER ({MODULE_VERSION}) ")
        print("=" * 78)
        print(f"  State File Missing : {STATE_FILE}")
        print("=" * 78)
        write_log("WARN", f"Reprioritize failed: {STATE_FILE} not found.")
        return

    with open(STATE_FILE, "r", encoding="utf-8") as f:
        state = json.load(f)

    if not isinstance(state, dict):
        write_log("ERROR", f"Invalid state JSON in {STATE_FILE}")
        return

    items = state.get("layers", {}).get("task_queue", {}).get("items", [])
    if not isinstance(items, list):
        items = []

    matched = None
    old_prio = None
    for item in items:
        if isinstance(item, dict) and item.get("id") == task_id:
            matched = item
            old_prio = item.get("priority", "NORMAL")
            item["priority"] = prio
            item["reprioritized_at"] = now_str
            break

    state["last_updated_at"] = now_str
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f" {SERVER_NAME.upper()} — TASK REPRIORITIZER ({MODULE_VERSION}) ")
    print("=" * 78)
    print(f"  Server Identity : {SERVER_NAME} (Standalone)")
    if matched is None:
        print(f"  Result          : Task ID #{task_id} not found in active queue")
        write_log("WARN", f"Reprioritize skipped: Task ID #{task_id} not found")
    else:
        print(f"  Task ID         : #{task_id} — {matched.get('title', '')}")
        print(f"  Priority Change : {old_prio} -> {prio}")
        print(f"  State Updated   : {STATE_FILE}")
        write_log("INFO", f"Updated priority of task #{task_id} from {old_prio} to {prio}")
    print("=" * 78)


def main():
    args = sys.argv[1:]
    if len(args) < 2:
        print("Usage: python3 apex_node_core_task_reprioritizer_v1_19.py <task_id> <HIGH|MEDIUM|NORMAL>")
        return
    try:
        task_id = int(args[0].strip().lstrip("#"))
    except ValueError:
        print(f"Invalid task ID: {args[0]}")
        return
    reprioritize_task(task_id, args[1])


if __name__ == "__main__":
    main()
