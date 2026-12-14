import os
import sys
import json
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.18.0-task-lister"
LOG_FILE = "apex_node_core.log"
STATE_FILE = "apex_node_state_v1.json"
ARCHIVE_TASKS_FILE = "apex_node_completed_tasks_v1_12.json"
LIST_REPORT_FILE = "apex_node_tasks_view_v1_18.json"


def write_log(level, message):
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{stamp}] [{SERVER_NAME}] [{MODULE_VERSION}] [{level}] {message}"
    print(line)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def load_active_items():
    if not os.path.isfile(STATE_FILE):
        return []
    try:
        with open(STATE_FILE, "r", encoding="utf-8") as f:
            state = json.load(f)
        if not isinstance(state, dict):
            return []
        items = state.get("layers", {}).get("task_queue", {}).get("items", [])
        return items if isinstance(items, list) else []
    except Exception as exc:
        write_log("WARN", f"Failed reading active queue from {STATE_FILE}: {exc}")
        return []


def load_archived_items():
    if not os.path.isfile(ARCHIVE_TASKS_FILE):
        return []
    try:
        with open(ARCHIVE_TASKS_FILE, "r", encoding="utf-8") as f:
            items = json.load(f)
        return items if isinstance(items, list) else []
    except Exception as exc:
        write_log("WARN", f"Failed reading archive queue from {ARCHIVE_TASKS_FILE}: {exc}")
        return []


def list_tasks(mode="all"):
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    filter_mode = (mode or "all").strip().lower()
    if filter_mode not in ("all", "pending", "completed", "archived"):
        filter_mode = "all"

    active_items = load_active_items()
    archived_items = load_archived_items()

    if filter_mode == "pending":
        selected = [x for x in active_items if isinstance(x, dict) and x.get("status") == "PENDING"]
    elif filter_mode == "completed":
        selected = [x for x in active_items if isinstance(x, dict) and x.get("status") == "COMPLETED"]
    elif filter_mode == "archived":
        selected = [x for x in archived_items if isinstance(x, dict)]
    else:
        selected = [x for x in active_items if isinstance(x, dict)]

    report = {
        "generated_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "isolation_mode": "STANDALONE_CORE",
        "filter": filter_mode,
        "matched_count": len(selected),
        "active_total": len(active_items),
        "archived_total": len(archived_items),
        "tasks": selected,
    }

    with open(LIST_REPORT_FILE, "w", encoding="utf-8") as rf:
        json.dump(report, rf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f" {SERVER_NAME.upper()} — TASK QUEUE LISTER ({MODULE_VERSION}) ")
    print("=" * 78)
    print(f"  Server Identity : {SERVER_NAME} (Standalone)")
    print(f"  Filter Mode     : {filter_mode.upper()} | Matched={len(selected)} | Archived={len(archived_items)}")
    print("-" * 78)
    if not selected:
        print("  (No tasks matched this filter)")
    else:
        for t in selected:
            tid = t.get("id", "?")
            prio = t.get("priority", "NORMAL")
            status = t.get("status", "UNKNOWN")
            title = t.get("title", "")
            print(f"  • #{tid} [{prio:6}] [{status:9}] {title}")
    print("=" * 78)
    print(f"  View Saved To   : {LIST_REPORT_FILE}")
    write_log("INFO", f"Listed tasks | filter={filter_mode} | matched={len(selected)} | archived={len(archived_items)}")


def main():
    args = sys.argv[1:]
    mode = args[0] if args else "all"
    list_tasks(mode)


if __name__ == "__main__":
    main()
