import os
import sys
import json
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.1.0-gateway-queue"
LOG_FILE = "apex_node_core.log"
STATE_FILE = "apex_node_state_v1.json"


def write_log(level, message):
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{stamp}] [{SERVER_NAME}] [{MODULE_VERSION}] [{level}] {message}"
    print(line)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def load_state():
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
        data["layers"]["gateway"] = {"status": "ONLINE", "role": "Command & request intake"}
        data["layers"]["task_queue"]["status"] = "ACTIVE"
        data.setdefault("metrics", default_state["metrics"])
        return data
    except Exception as exc:
        write_log("WARN", f"State read fallback triggered: {exc}")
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


def save_state(state):
    refresh_metrics(state)
    state["last_updated_at"] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with open(STATE_FILE, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2, ensure_ascii=False)


def print_banner(action_name):
    print("=" * 78)
    print(f" {SERVER_NAME.upper()} — GATEWAY & TASK QUEUE ({MODULE_VERSION}) ")
    print("=" * 78)
    print(f"  Server Identity : {SERVER_NAME} (Standalone)")
    print(f"  Gateway Action  : {action_name}")
    print(f"  State Artifact  : {STATE_FILE}")
    print("-" * 78)


def enqueue_task(title, priority="NORMAL"):
    prio = priority.upper()
    if prio not in ("HIGH", "MEDIUM", "NORMAL"):
        prio = "NORMAL"

    state = load_state()
    items = state["layers"]["task_queue"]["items"]
    next_id = (max([x.get("id", 0) for x in items] + [0])) + 1
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    entry = {
        "id": next_id,
        "title": title,
        "priority": prio,
        "status": "PENDING",
        "created_at": now_str,
    }
    items.append(entry)
    save_state(state)

    print_banner("ENQUEUE")
    print(f"  Queued Task #{next_id} [{prio}] : {title}")
    print(f"  Queue Summary         : {state['metrics']['pending_tasks']} pending / {state['metrics']['total_queued_tasks']} total")
    print("=" * 78)
    write_log("INFO", f"Enqueued task #{next_id} [{prio}] '{title}'")


def run_next_task():
    state = load_state()
    items = state["layers"]["task_queue"]["items"]
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    prio_order = {"HIGH": 0, "MEDIUM": 1, "NORMAL": 2}
    pending_candidates = [
        (idx, item) for idx, item in enumerate(items) if item.get("status") == "PENDING"
    ]
    pending_candidates.sort(key=lambda pair: (prio_order.get(pair[1].get("priority", "NORMAL"), 2), pair[1].get("id", 0)))

    print_banner("RUN-NEXT")
    if not pending_candidates:
        print("  No PENDING tasks in queue.")
        print("=" * 78)
        write_log("INFO", "Gateway run-next checked queue: no PENDING task.")
        return

    target_idx, target_item = pending_candidates[0]
    items[target_idx]["status"] = "COMPLETED"
    items[target_idx]["completed_at"] = now_str
    save_state(state)

    print(f"  Executed Task #{target_item['id']} [{target_item.get('priority', 'NORMAL')}] : {target_item['title']}")
    print(f"  New Status            : COMPLETED at {now_str}")
    print(f"  Queue Summary         : {state['metrics']['completed_tasks']} completed / {state['metrics']['pending_tasks']} pending")
    print("=" * 78)
    write_log("INFO", f"Completed task #{target_item['id']} '{target_item['title']}'")


def show_status():
    state = load_state()
    items = state["layers"]["task_queue"]["items"]
    refresh_metrics(state)

    print_banner("STATUS")
    print(
        f"  Metrics : Total={state['metrics']['total_queued_tasks']} | "
        f"Pending={state['metrics']['pending_tasks']} | "
        f"Completed={state['metrics']['completed_tasks']}"
    )
    print("-" * 78)
    if not items:
        print("  Queue is empty.")
    else:
        for item in items:
            print(
                f"  #{item['id']:2} [{item.get('priority', 'NORMAL'):6}] "
                f"[{item.get('status', 'PENDING'):9}] {item.get('title')}"
            )
    print("=" * 78)
    write_log("INFO", f"Gateway status viewed | metrics={state['metrics']}")


def main():
    args = sys.argv[1:]
    if not args:
        enqueue_task("Verify standalone server gateway and queue pipeline", "HIGH")
        show_status()
        return

    cmd = args[0].strip().lower()
    if cmd == "enqueue":
        title = " ".join(args[1:]).strip() or "General Apex-Node Core task"
        enqueue_task(title, "NORMAL")
    elif cmd == "enqueue-high":
        title = " ".join(args[1:]).strip() or "Priority Apex-Node Core task"
        enqueue_task(title, "HIGH")
    elif cmd == "run-next":
        run_next_task()
    elif cmd == "status":
        show_status()
    else:
        enqueue_task(" ".join(args).strip(), "NORMAL")


if __name__ == "__main__":
    main()
