import os
import json
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.5.0-log-auditor"
LOG_FILE = "apex_node_core.log"
AUDIT_FILE = "apex_node_audit_v1_5.json"


def write_log(level, message):
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{stamp}] [{SERVER_NAME}] [{MODULE_VERSION}] [{level}] {message}"
    print(line)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def audit_server_log():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    if not os.path.isfile(LOG_FILE):
        report = {
            "audited_at": now_str,
            "server_name": SERVER_NAME,
            "module_version": MODULE_VERSION,
            "isolation_mode": "STANDALONE_CORE",
            "log_exists": False,
            "total_lines": 0,
            "level_counts": {"INFO": 0, "WARN": 0, "ERROR": 0, "OTHER": 0},
            "recent_entries": [],
        }
        with open(AUDIT_FILE, "w", encoding="utf-8") as f:
            json.dump(report, f, indent=2, ensure_ascii=False)

        print("=" * 78)
        print(f" {SERVER_NAME.upper()} — LOG AUDITOR ({MODULE_VERSION}) ")
        print("=" * 78)
        print(f"  Log File Missing : {LOG_FILE}")
        print(f"  Audit Saved To   : {AUDIT_FILE}")
        print("=" * 78)
        return

    with open(LOG_FILE, "r", encoding="utf-8", errors="replace") as f:
        lines = [line.rstrip("\r\n") for line in f if line.strip()]

    counts = {"INFO": 0, "WARN": 0, "ERROR": 0, "OTHER": 0}
    for line in lines:
        if "[INFO]" in line:
            counts["INFO"] += 1
        elif "[WARN]" in line:
            counts["WARN"] += 1
        elif "[ERROR]" in line:
            counts["ERROR"] += 1
        else:
            counts["OTHER"] += 1

    recent_entries = lines[-5:]

    report = {
        "audited_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "isolation_mode": "STANDALONE_CORE",
        "log_exists": True,
        "total_lines": len(lines),
        "level_counts": counts,
        "recent_entries": recent_entries,
    }

    with open(AUDIT_FILE, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f" {SERVER_NAME.upper()} — LOG AUDITOR ({MODULE_VERSION}) ")
    print("=" * 78)
    print(f"  Server Identity : {SERVER_NAME} (Standalone)")
    print(f"  Total Log Lines : {len(lines)}")
    print(
        f"  Severity Counts : INFO={counts['INFO']} | WARN={counts['WARN']} | "
        f"ERROR={counts['ERROR']} | OTHER={counts['OTHER']}"
    )
    print("-" * 78)
    print("  Recent Log Entries:")
    for entry in recent_entries:
        print(f"    {entry}")
    print("=" * 78)
    print(f"  Audit Report Saved : {AUDIT_FILE}")
    write_log(
        "INFO",
        f"Log audit completed | lines={len(lines)} | INFO={counts['INFO']} | WARN={counts['WARN']} | ERROR={counts['ERROR']}",
    )


if __name__ == "__main__":
    audit_server_log()
