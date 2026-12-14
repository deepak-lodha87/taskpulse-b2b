import os
import json
import shutil
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_TAG = "MODULE_2_HEALTH_DOCTOR_V1"
LOG_FILE = "apex_node_core.log"
FREEZE_FILE = "apex_freeze_v1_235.json"
TASKS_FILE = "apex_tasks_queue.json"
SERVER_FILE = "apex_server.py"
HEALTH_REPORT_FILE = "apex_health_report.json"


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


def check_disk():
    try:
        total, used, free = shutil.disk_usage(os.getcwd())
        gb = 1024 ** 3
        free_gb = round(free / gb, 2)
        total_gb = round(total / gb, 2)
        used_pct = round((used / total) * 100, 1) if total > 0 else 0.0
        status = "OK" if free_gb >= 1.0 else "LOW_SPACE"
        return {
            "status": status,
            "total_gb": total_gb,
            "free_gb": free_gb,
            "used_percent": used_pct,
        }
    except Exception as exc:
        return {"status": "ERROR", "error": str(exc)}


def check_freeze():
    if not os.path.isfile(FREEZE_FILE):
        return {"status": "WARN", "detail": "apex_freeze_v1_235.json not found"}
    try:
        with open(FREEZE_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict) and data.get("stopped_at_checkpoint") == "v1.235":
            return {"status": "OK", "freeze_tag": data.get("freeze_tag", "FROZEN")}
        return {"status": "WARN", "detail": "Unexpected freeze file format"}
    except Exception as exc:
        return {"status": "ERROR", "detail": str(exc)}


def check_logs():
    if not os.path.isfile(LOG_FILE):
        return {"status": "WARN", "error_count": 0, "warn_count": 0, "total_lines": 0}
    try:
        with open(LOG_FILE, "r", encoding="utf-8") as f:
            lines = [ln.strip() for ln in f.readlines() if ln.strip()]
        err_cnt = sum(1 for ln in lines if "[ERROR]" in ln or "[CRITICAL]" in ln)
        warn_cnt = sum(1 for ln in lines if "[WARN]" in ln)
        return {
            "status": "OK" if err_cnt == 0 else "HAS_ERRORS",
            "total_lines": len(lines),
            "error_count": err_cnt,
            "warn_count": warn_cnt,
        }
    except Exception as exc:
        return {"status": "ERROR", "detail": str(exc)}


def check_tasks():
    if not os.path.isfile(TASKS_FILE):
        return {"status": "OK", "total": 0, "queued": 0, "done": 0}
    try:
        with open(TASKS_FILE, "r", encoding="utf-8") as f:
            tasks = json.load(f)
        if not isinstance(tasks, list):
            return {"status": "WARN", "detail": "Tasks file is not a list"}
        queued = sum(1 for t in tasks if t.get("status") == "QUEUED")
        done = sum(1 for t in tasks if t.get("status") == "DONE")
        return {"status": "OK", "total": len(tasks), "queued": queued, "done": done}
    except Exception as exc:
        return {"status": "ERROR", "detail": str(exc)}


def run_doctor():
    stamp = now_stamp()
    disk = check_disk()
    freeze = check_freeze()
    logs = check_logs()
    tasks = check_tasks()
    server_present = os.path.isfile(SERVER_FILE)

    issues = []
    if not server_present:
        issues.append("MISSING_APEX_SERVER_PY")
    if disk.get("status") not in ("OK",):
        issues.append(f"DISK_{disk.get('status')}")
    if freeze.get("status") == "ERROR":
        issues.append("FREEZE_FILE_ERROR")
    if logs.get("error_count", 0) > 0:
        issues.append(f"LOG_ERRORS:{logs.get('error_count')}")

    overall = "HEALTHY" if len(issues) == 0 else "ATTENTION_REQUIRED"

    report = {
        "checked_at": stamp,
        "server_name": SERVER_NAME,
        "module": MODULE_TAG,
        "overall_health": overall,
        "issues": issues,
        "server_engine_present": server_present,
        "disk": disk,
        "freeze_chain": freeze,
        "logs": logs,
        "tasks": tasks,
    }

    with open(HEALTH_REPORT_FILE, "w", encoding="utf-8") as rf:
        json.dump(report, rf, indent=2, ensure_ascii=False)

    print("=" * 72)
    print(f" {SERVER_NAME.upper()} — {MODULE_TAG} ")
    print("=" * 72)
    print(f"  Overall Health : {overall}")
    print(f"  Server Engine  : {'PRESENT' if server_present else 'MISSING'}")
    print(f"  Disk Free      : {disk.get('free_gb', '?')} GB ({disk.get('status')})")
    print(f"  Freeze Chain   : {freeze.get('status')} ({freeze.get('freeze_tag', freeze.get('detail', ''))})")
    print(f"  Log Errors     : {logs.get('error_count', 0)} | Warnings: {logs.get('warn_count', 0)}")
    print(f"  Tasks (Q/Done) : {tasks.get('queued', 0)} queued / {tasks.get('done', 0)} done")
    print(f"  Report Saved   : {HEALTH_REPORT_FILE}")
    print("=" * 72)

    write_log("INFO", f"Doctor check completed -> {overall} (issues={len(issues)}) -> {HEALTH_REPORT_FILE}")


if __name__ == "__main__":
    run_doctor()
