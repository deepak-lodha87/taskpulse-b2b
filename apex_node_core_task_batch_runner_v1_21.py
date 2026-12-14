import os
import sys
import json
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.21.0-task-batch-runner"
LOG_FILE = "apex_node_core.log"
STATE_FILE = "apex_node_state_v1.json"
CONFIG_FILE = "apex_node_config_v1_10.json"
BATCH_REPORT_FILE = "apex_node_batch_v1_21.json"

PRIO_RANK = {"HIGH": 0, "MEDIUM": 1, "NORMAL": 2}


def write_log(level, message):
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{stamp}] [{SERVER_NAME}] [{MODULE_VERSION}] [{level}] {message}"
    print(line)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def get_default_batch_limit():
    if os.path.isfile(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r", encoding="utf-8") as f:
                cfg = json.load(f)
            if isinstance(cfg, dict):
                val = cfg.get("max_batch_limit", 5)
                if isinstance(val, int) and val > 0:
                    return val
        except Exception:
            pass
    return 5


def run_task_batch(batch_limit):
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    if not os.path.isfile(STATE_FILE):
        print("=" * 78)
        print(f" {SERVER_NAME.upper()} — TASK BATCH RUNNER ({MODULE_VERSION}) ")
        print("=" * 78)
        print(f"  State File Missing : {STATE_FILE}")
        print("=" * 78)
        write_log("WARN", f"Batch runner skipped: {STATE_FILE} missing.")
        return

    with open(STATE_FILE, "r", encoding="utf-8") as f:
        state = json.load(f)

    if not isinstance(state, dict):
        write_log("ERROR", f"Invalid state JSON in {STATE_FILE}")
        return

    items = state.get("layers", {}).get("task_queue", {}).get("items", [])
    if not isinstance(items, list):
        items = []

    pending_indices = [
        idx for idx, item in enumerate(items)
        if isinstance(item, dict) and item.get("status") == "PENDING"
    ]
    pending_indices.sort(
        key=lambda i: (
            PRIO_RANK.get(str(items[i].get("priority", "NORMAL")).upper(), 2),
            items[i].get("id", i),
        )
    )

    selected_indices = pending_indices[: max(0, int(batch_limit))]
    completed_now = []

    for idx in selected_indices:
        task = items[idx]
        task["status"] = "COMPLETED"
        task["completed_at"] = now_str
        task["completed_by"] = MODULE_VERSION
        completed_now.append({
            "id": task.get("id"),
            "priority": task.get("priority", "NORMAL"),
            "title": task.get("title", ""),
            "completed_at": now_str,
        })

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

    report = {
        "executed_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "isolation_mode": "STANDALONE_CORE",
        "batch_limit": batch_limit,
        "processed_count": len(completed_now),
        "remaining_pending": pending,
        "processed_tasks": completed_now,
    }

    with open(BATCH_REPORT_FILE, "w", encoding="utf-8") as rf:
        json.dump(report, rf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f" {SERVER_NAME.upper()} — TASK BATCH RUNNER ({MODULE_VERSION}) ")
    print("=" * 78)
    print(f"  Server Identity : {SERVER_NAME} (Standalone)")
    print(f"  Batch Limit     : {batch_limit}")
    print(f"  Completed Now   : {len(completed_now)} task(s)")
    print(f"  Queue Metrics   : Total={total} | Pending={pending} | Completed={completed}")
    print("-" * 78)
    if not completed_now:
        print("  (No pending tasks to process)")
    else:
        for t in completed_now:
            print(f"  • #{t.get('id')} [{t.get('priority', 'NORMAL'):6}] {t.get('title', '')}")
    print("=" * 78)
    print(f"  Report Saved To : {BATCH_REPORT_FILE}")
    write_log(
        "INFO",
        f"Batch completed {len(completed_now)}/{batch_limit} pending task(s) | remaining_pending={pending}",
    )


def main():
    args = sys.argv[1:]
    limit = get_default_batch_limit()
    for a in args:
        if a.strip().isdigit():
            limit = max(1, int(a.strip()))
            break
    run_task_batch(limit)


if __name__ == "__main__":
    main()
