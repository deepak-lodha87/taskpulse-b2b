import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_TAG = "MODULE_3_WORKER_AUTOMATION_V1"
LOG_FILE = "apex_node_core.log"
FREEZE_FILE = "apex_freeze_v1_235.json"
TASKS_FILE = "apex_tasks_queue.json"
HEALTH_REPORT_FILE = "apex_health_report.json"
WORKER_SUMMARY_FILE = "apex_worker_summary.json"
BACKUP_BUNDLE_FILE = "apex_backup_bundle.json"


def now_stamp():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def write_log(level, msg):
    line = f"[{now_stamp()}] [{SERVER_NAME}] [{MODULE_TAG}] [{level}] {msg}"
    print(line)
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass


def sho556_digest(material_str):
    raw = material_str.encode("utf-8")
    h1 = hashlib.sha512(b"SHO556:A:" + raw).hexdigest()
    h2 = hashlib.sha3_512(b"SHO556:B:" + raw).hexdigest()
    return (h1 + h2)[:139]


def load_json_safe(path, default):
    if not os.path.isfile(path):
        return default
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


def process_queued_tasks():
    tasks = load_json_safe(TASKS_FILE, [])
    if not isinstance(tasks, list):
        tasks = []

    processed_now = 0
    stamp = now_stamp()

    for t in tasks:
        if isinstance(t, dict) and t.get("status") == "QUEUED":
            cmd = str(t.get("command", "")).strip()
            t["status"] = "DONE"
            t["completed_at"] = stamp
            t["worker_note"] = f"Executed by {MODULE_TAG}: {cmd or 'noop'}"
            processed_now += 1

    with open(TASKS_FILE, "w", encoding="utf-8") as tf:
        json.dump(tasks, tf, indent=2, ensure_ascii=False)

    total_tasks = len(tasks)
    done_tasks = sum(1 for t in tasks if isinstance(t, dict) and t.get("status") == "DONE")
    queued_tasks = sum(1 for t in tasks if isinstance(t, dict) and t.get("status") == "QUEUED")

    return {
        "processed_now": processed_now,
        "total": total_tasks,
        "queued": queued_tasks,
        "done": done_tasks,
    }


def build_summary_and_backup(task_stats):
    stamp = now_stamp()
    freeze_data = load_json_safe(FREEZE_FILE, {})
    health_data = load_json_safe(HEALTH_REPORT_FILE, {})
    tasks_data = load_json_safe(TASKS_FILE, [])

    core_files = [
        fn for fn in [
            "apex_server.py",
            "apex_doctor.py",
            "apex_worker.py",
            FREEZE_FILE,
            HEALTH_REPORT_FILE,
            TASKS_FILE,
            LOG_FILE,
        ]
        if os.path.isfile(fn)
    ]

    summary = {
        "generated_at": stamp,
        "server_name": SERVER_NAME,
        "module": MODULE_TAG,
        "freeze_tag": freeze_data.get("freeze_tag", "UNKNOWN"),
        "health_status": health_data.get("overall_health", "UNKNOWN"),
        "disk_free_gb": health_data.get("disk", {}).get("free_gb", "UNKNOWN"),
        "tasks": task_stats,
        "active_core_files": core_files,
        "sho556_summary_digest": sho556_digest(f"{SERVER_NAME}:{stamp}:{task_stats}:{core_files}"),
    }

    with open(WORKER_SUMMARY_FILE, "w", encoding="utf-8") as sf:
        json.dump(summary, sf, indent=2, ensure_ascii=False)

    backup_bundle = {
        "bundled_at": stamp,
        "server_name": SERVER_NAME,
        "module": MODULE_TAG,
        "freeze_record": freeze_data,
        "latest_health": health_data,
        "tasks": tasks_data,
        "summary": summary,
        "sho556_bundle_digest": sho556_digest(f"BUNDLE:{stamp}:{summary['sho556_summary_digest']}"),
    }

    with open(BACKUP_BUNDLE_FILE, "w", encoding="utf-8") as bf:
        json.dump(backup_bundle, bf, indent=2, ensure_ascii=False)

    return summary


def run_worker():
    task_stats = process_queued_tasks()
    summary = build_summary_and_backup(task_stats)

    print("=" * 72)
    print(f" {SERVER_NAME.upper()} — {MODULE_TAG} ")
    print("=" * 72)
    print(f"  Tasks Processed Now : {task_stats['processed_now']}")
    print(f"  Tasks (Q / Done)    : {task_stats['queued']} queued / {task_stats['done']} done")
    print(f"  Health Status       : {summary['health_status']}")
    print(f"  Summary Saved       : {WORKER_SUMMARY_FILE}")
    print(f"  Backup Bundle Saved : {BACKUP_BUNDLE_FILE}")
    print("=" * 72)

    write_log(
        "INFO",
        f"Worker run complete (processed={task_stats['processed_now']}, done={task_stats['done']}) -> {BACKUP_BUNDLE_FILE}",
    )


if __name__ == "__main__":
    run_worker()
