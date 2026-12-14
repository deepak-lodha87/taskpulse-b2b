import os
import sys
import json
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.16.0-task-enqueue"
LOG_FILE = "apex_node_core.log"
STATE_FILE = "apex_node_state_v1.json"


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
        data["layers"].setdefault("task_queue", default_state["layers"]["task_queue"])
        data["layers"]["task_queue"].setdefault("items", [])
        data.setdefault("metrics", default_state["metrics"])
        return data
    except Exception as exc:
        write_log("WARN", f"State load fallback in enqueue: {exc}")
        return default_state


def enqueue_task(title, priority="NORMAL"):
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    prio = (priority or "NORMAL").strip().upper()
    if prio not in ("HIGH", "MEDIUM", "NORMAL"):
        prio = "NORMAL"

    clean_title = (title or "").strip()
    if not clean_title:
        clean_title = "General standalone maintenance task"

    state = load_or_init_state()
    items = state["layers"]["task_queue"].get("items", [])
    if not isinstance(items, list):
        items = []

    max_id = 0
    for it in items:
        if isinstance(it, dict) and isinstance(it.get("id"), int) and it["id"] > max_id:
            max_id = it["id"]

    new_task = {
        "id": max_id + 1,
        "title": clean_title,
        "priority": prio,
        "status": "PENDING",
        "created_at": now_str,
    }
    items.append(new_task)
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

    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f" {SERVER_NAME.upper()} — TASK ENQUEUE ({MODULE_VERSION}) ")
    print("=" * 78)
    print(f"  Server Identity : {SERVER_NAME} (Standalone)")
    print(f"  Added Task      : #{new_task['id']} [{new_task['priority']}] {new_task['title']}")
    print(f"  Queue Metrics   : Total={total} | Pending={pending} | Completed={completed}")
    print(f"  State Updated   : {STATE_FILE}")
    print("=" * 78)
    write_log("INFO", f"Enqueued task #{new_task['id']} [{prio}] '{clean_title}' | pending={pending}")


def main():
    args = sys.argv[1:]
    if not args:
        enqueue_task("Verify standalone server queue workflow", "NORMAL")
        return

    first_upper = args[0].strip().upper()
    if first_upper in ("HIGH", "MEDIUM", "NORMAL") and len(args) >= 2:
        prio = first_upper
        title = " ".join(args[1:])
    else:
        prio = "NORMAL"
        title = " ".join(args)

    enqueue_task(title=title, priority=prio)


if __name__ == "__main__":
    main()
