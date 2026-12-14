import os
import json
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.24.0-queue-stats"
LOG_FILE = "apex_node_core.log"
STATE_FILE = "apex_node_state_v1.json"
ARCHIVED_FILE = "apex_node_completed_tasks_v1_12.json"
DELETED_FILE = "apex_node_deleted_tasks_v1_23.json"
STATS_FILE = "apex_node_queue_stats_v1_24.json"


def write_log(level, message):
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{stamp}] [{SERVER_NAME}] [{MODULE_VERSION}] [{level}] {message}"
    print(line)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def load_json_safe(path, expect_type):
    if not os.path.isfile(path):
        return expect_type()
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, expect_type) else expect_type()
    except Exception as exc:
        write_log("WARN", f"Stats read fallback for {path}: {exc}")
        return expect_type()


def build_queue_stats():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    state = load_json_safe(STATE_FILE, dict)
    archived = load_json_safe(ARCHIVED_FILE, list)
    deleted = load_json_safe(DELETED_FILE, list)

    items = state.get("layers", {}).get("task_queue", {}).get("items", [])
    if not isinstance(items, list):
        items = []

    prio_counts = {"HIGH": 0, "MEDIUM": 0, "NORMAL": 0, "OTHER": 0}
    status_counts = {"PENDING": 0, "COMPLETED": 0, "OTHER": 0}
    pending_by_prio = {"HIGH": 0, "MEDIUM": 0, "NORMAL": 0}

    for task in items:
        if not isinstance(task, dict):
            continue
        p = str(task.get("priority", "NORMAL")).upper()
        s = str(task.get("status", "PENDING")).upper()

        if p in ("HIGH", "MEDIUM", "NORMAL"):
            prio_counts[p] += 1
        else:
            prio_counts["OTHER"] += 1

        if s in ("PENDING", "COMPLETED"):
            status_counts[s] += 1
        else:
            status_counts["OTHER"] += 1

        if s == "PENDING" and p in pending_by_prio:
            pending_by_prio[p] += 1

    stats = {
        "generated_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "isolation_mode": "STANDALONE_CORE",
        "active_queue": {
            "total": len(items),
            "by_status": status_counts,
            "by_priority": prio_counts,
            "pending_by_priority": pending_by_prio,
        },
        "historical_pools": {
            "archived_completed_count": len(archived),
            "deleted_record_count": len(deleted),
        },
    }

    with open(STATS_FILE, "w", encoding="utf-8") as sf:
        json.dump(stats, sf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f" {SERVER_NAME.upper()} — QUEUE STATISTICS ({MODULE_VERSION}) ")
    print("=" * 78)
    print(f"  Server Identity   : {SERVER_NAME} (Standalone)")
    print(f"  Active Queue      : Total={len(items)} | Pending={status_counts['PENDING']} | Completed={status_counts['COMPLETED']}")
    print(
        f"  Pending Priority  : HIGH={pending_by_prio['HIGH']} | "
        f"MEDIUM={pending_by_prio['MEDIUM']} | NORMAL={pending_by_prio['NORMAL']}"
    )
    print(f"  History Pools     : Archived={len(archived)} | Deleted-Records={len(deleted)}")
    print(f"  Stats Saved To    : {STATS_FILE}")
    print("=" * 78)
    write_log(
        "INFO",
        f"Queue stats generated | active={len(items)} (pending={status_counts['PENDING']}, completed={status_counts['COMPLETED']}) | archived={len(archived)} | deleted={len(deleted)}",
    )


if __name__ == "__main__":
    build_queue_stats()
