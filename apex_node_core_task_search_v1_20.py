import os
import sys
import json
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.20.0-task-search"
LOG_FILE = "apex_node_core.log"
STATE_FILE = "apex_node_state_v1.json"
ARCHIVE_TASKS_FILE = "apex_node_completed_tasks_v1_12.json"
SEARCH_REPORT_FILE = "apex_node_search_v1_20.json"


def write_log(level, message):
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{stamp}] [{SERVER_NAME}] [{MODULE_VERSION}] [{level}] {message}"
    print(line)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def load_list_safe(path, from_state=False):
    if not os.path.isfile(path):
        return []
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if from_state:
            if not isinstance(data, dict):
                return []
            items = data.get("layers", {}).get("task_queue", {}).get("items", [])
            return items if isinstance(items, list) else []
        return data if isinstance(data, list) else []
    except Exception as exc:
        write_log("WARN", f"Search read fallback for {path}: {exc}")
        return []


def search_tasks(query_text):
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    q = (query_text or "").strip()
    q_lower = q.lower()

    active_items = load_list_safe(STATE_FILE, from_state=True)
    archived_items = load_list_safe(ARCHIVE_TASKS_FILE, from_state=False)

    matches = []
    for source_label, pool in (("ACTIVE", active_items), ("ARCHIVED", archived_items)):
        for item in pool:
            if not isinstance(item, dict):
                continue
            tid_str = str(item.get("id", ""))
            title_str = str(item.get("title", ""))
            prio_str = str(item.get("priority", ""))
            status_str = str(item.get("status", ""))
            haystack = f"#{tid_str} {title_str} {prio_str} {status_str}".lower()
            if not q_lower or q_lower in haystack:
                entry = dict(item)
                entry["source_pool"] = source_label
                matches.append(entry)

    report = {
        "searched_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "isolation_mode": "STANDALONE_CORE",
        "query": q,
        "match_count": len(matches),
        "matches": matches,
    }

    with open(SEARCH_REPORT_FILE, "w", encoding="utf-8") as rf:
        json.dump(report, rf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f" {SERVER_NAME.upper()} — TASK SEARCH ({MODULE_VERSION}) ")
    print("=" * 78)
    print(f"  Server Identity : {SERVER_NAME} (Standalone)")
    print(f"  Query           : '{q}'")
    print(f"  Matches Found   : {len(matches)}")
    print("-" * 78)
    if not matches:
        print("  (No matching tasks found)")
    else:
        for m in matches:
            print(
                f"  • [{m.get('source_pool', 'ACTIVE'):8}] #{m.get('id', '?')} "
                f"[{m.get('priority', 'NORMAL'):6}] [{m.get('status', 'UNKNOWN'):9}] {m.get('title', '')}"
            )
    print("=" * 78)
    print(f"  Report Saved To : {SEARCH_REPORT_FILE}")
    write_log("INFO", f"Task search query='{q}' | matches={len(matches)}")


def main():
    args = sys.argv[1:]
    if not args:
        print("Usage: python3 apex_node_core_task_search_v1_20.py <keyword_or_id>")
        return
    search_tasks(" ".join(args))


if __name__ == "__main__":
    main()
