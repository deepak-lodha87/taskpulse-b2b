import os
import sys
import json
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.11.0-log-rotator"
LOG_FILE = "apex_node_core.log"
ROTATE_REPORT_FILE = "apex_node_rotation_v1_11.json"


def write_log(level, message):
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{stamp}] [{SERVER_NAME}] [{MODULE_VERSION}] [{level}] {message}"
    print(line)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def rotate_log(force=False, min_lines=1):
    now_dt = datetime.datetime.now()
    now_str = now_dt.strftime("%Y-%m-%d %H:%M:%S")
    stamp_slug = now_dt.strftime("%Y%m%d_%H%M%S")

    exists = os.path.isfile(LOG_FILE)
    lines = []
    if exists:
        with open(LOG_FILE, "r", encoding="utf-8", errors="replace") as f:
            lines = [line.rstrip("\r\n") for line in f if line.strip()]

    rotated = False
    archive_name = None
    reason = "Condition not met"

    if not exists or len(lines) == 0:
        reason = "Log file missing or already empty"
    elif force or len(lines) >= min_lines:
        archive_name = f"apex_node_core_archive_{stamp_slug}.log"
        with open(archive_name, "w", encoding="utf-8") as af:
            for line in lines:
                af.write(line + "\n")
        with open(LOG_FILE, "w", encoding="utf-8") as lf:
            lf.write(
                f"[{now_str}] [{SERVER_NAME}] [{MODULE_VERSION}] [INFO] "
                f"Log rotated into '{archive_name}' ({len(lines)} lines archived)\n"
            )
        rotated = True
        reason = f"Archived {len(lines)} lines to {archive_name}"
    else:
        reason = f"Line count ({len(lines)}) below threshold ({min_lines})"

    report = {
        "rotated_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "isolation_mode": "STANDALONE_CORE",
        "rotated": rotated,
        "archived_lines": len(lines) if rotated else 0,
        "archive_file": archive_name,
        "reason": reason,
    }

    with open(ROTATE_REPORT_FILE, "w", encoding="utf-8") as rf:
        json.dump(report, rf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f" {SERVER_NAME.upper()} — LOG ROTATOR ({MODULE_VERSION}) ")
    print("=" * 78)
    print(f"  Server Identity : {SERVER_NAME} (Standalone)")
    print(f"  Rotated         : {rotated}")
    print(f"  Archive File    : {archive_name or 'None'}")
    print(f"  Details         : {reason}")
    print(f"  Report Saved    : {ROTATE_REPORT_FILE}")
    print("=" * 78)

    if not rotated:
        write_log("INFO", f"Log rotation skipped | reason={reason}")


def main():
    args = sys.argv[1:]
    force = any(a.strip().lower() in ("--force", "force") for a in args)
    min_lines = 1
    for a in args:
        if a.strip().isdigit():
            min_lines = max(1, int(a.strip()))
            break
    rotate_log(force=force, min_lines=min_lines)


if __name__ == "__main__":
    main()
