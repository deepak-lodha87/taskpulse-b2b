import os
import json
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.26.0-queue-pruner"
LOG_FILE = "apex_node_core.log"
STATE_FILE = "apex_node_state_v1.json"
ARCHIVE_TASKS_FILE = "apex_node_completed_tasks_v1_12.json"
PRUNE_REPORT_FILE = "apex_node_prune_v1_26.json"


def write_log(level, message):
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{stamp}] [{SERVER_NAME}] [{MODULE_VERSION}] [{level}] {message}"
    print(line)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def load_list_safe(path):
    if not os.path.isfile(path):
        return []
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, list) else []
    except Exception as exc:
        write_log("WARN", f"Archive load fallback for {path}: {exc}")
        return []


def prune_completed_tasks():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    if not os.path.isfile(STATE_FILE):
        print("=" * 78)
        print(f" {SERVER_NAME.upper()} — COMPLETED QUEUE PRUNER ({MODULE_VERSION}) ")
        print("=" * 78)
        print(f"  State File Missing : {STATE_FILE}")
        print("=" * 78)
        write_log("WARN", f"Prune skipped: {STATE_FILE} missing.")
        return

    with open(STATE_FILE, "r", encoding="utf-8") as f:
        state = json.load(f)

    if not isinstance(state, dict):
        write_log("ERROR", f"Invalid state JSON in {STATE_FILE}")
        return

    items = state.get("layers", {}).get("task_queue", {}).get("items", [])
    if not isinstance(items, list):
        items = []

    remaining_items = []
    newly_archived = []

    for item in items:
        if isinstance(item, dict) and item.get("status") == "COMPLETED":
            entry = dict(item)
            entry["archived_at"] = now_str
            entry["archived_by"] = MODULE_VERSION
            newly_archived.append(entry)
        else:
            remaining_items.append(item)

    archive_pool = load_list_safe(ARCHIVE_TASKS_FILE)
    if newly_archived:
        archive_pool.extend(newly_archived)
        with open(ARCHIVE_TASKS_FILE, "w", encoding="utf-8") as af:
            json.dump(archive_pool, af, indent=2, ensure_ascii=False)

    state.setdefault("layers", {})
    state["layers"].setdefault(
        "task_queue",
        {"status": "ACTIVE", "role": "Ordered task dispatch & execution tracking", "items": []},
    )
    state["layers"]["task_queue"]["items"] = remaining_items

    total = len(remaining_items)
    completed = sum(1 for x in remaining_items if isinstance(x, dict) and x.get("status") == "COMPLETED")
    pending = sum(1 for x in remaining_items if isinstance(x, dict) and x.get("status") == "PENDING")

    state["metrics"] = {
        "total_queued_tasks": total,
        "completed_tasks": completed,
        "pending_tasks": pending,
    }
    state["last_updated_at"] = now_str

    with open(STATE_FILE, "w", encoding="utf-8") as sf:
        json.dump(state, sf, indent=2, ensure_ascii=False)

    report = {
        "pruned_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "isolation_mode": "STANDALONE_CORE",
        "pruned_count": len(newly_archived),
        "remaining_active_count": total,
        "total_archived_count": len(archive_pool),
        "pruned_tasks": newly_archived,
    }

    with open(PRUNE_REPORT_FILE, "w", encoding="utf-8") as pf:
        json.dump(report, pf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f" {SERVER_NAME.upper()} — COMPLETED QUEUE PRUNER ({MODULE_VERSION}) ")
    print("=" * 78)
    print(f"  Server Identity : {SERVER_NAME} (Standalone)")
    print(f"  Archived Now    : {len(newly_archived)} completed task(s)")
    print(f"  Active Remaining: Total={total} | Pending={pending} | Completed={completed}")
    print(f"  Archive Total   : {len(archive_pool)} in {ARCHIVE_TASKS_FILE}")
    print(f"  Report Saved To : {PRUNE_REPORT_FILE}")
    print("=" * 78)
    write_log(
        "INFO",
        f"Pruned {len(newly_archived)} completed task(s) to {ARCHIVE_TASKS_FILE} | remaining_active={total}",
    )


if __name__ == "__main__":
    prune_completed_tasks()
