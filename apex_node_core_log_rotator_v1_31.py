import os
import sys
import json
import shutil
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.31.0-log-rotator"
LOG_FILE = "apex_node_core.log"
ROTATE_REPORT_FILE = "apex_node_log_rotate_v1_31.json"

DEFAULT_MAX_LINES = 250
DEFAULT_MAX_BYTES = 65536


def write_log(level, message):
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{stamp}] [{SERVER_NAME}] [{MODULE_VERSION}] [{level}] {message}"
    print(line)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def rotate_log(max_lines=DEFAULT_MAX_LINES, max_bytes=DEFAULT_MAX_BYTES, force=False):
    now_dt = datetime.datetime.now()
    now_str = now_dt.strftime("%Y-%m-%d %H:%M:%S")
    stamp_slug = now_dt.strftime("%Y%m%d_%H%M%S")

    if not os.path.isfile(LOG_FILE):
        with open(LOG_FILE, "w", encoding="utf-8") as f:
            f.write(f"[{now_str}] [{SERVER_NAME}] [{MODULE_VERSION}] [INFO] Initialized fresh {LOG_FILE}\n")
        print("=" * 78)
        print(f" {SERVER_NAME.upper()} — APPEND-ONLY LOG ROTATOR ({MODULE_VERSION}) ")
        print("=" * 78)
        print(f"  Server Identity : {SERVER_NAME} (Standalone)")
        print(f"  Action          : Created new {LOG_FILE} (no prior log found)")
        print("=" * 78)
        return

    size_bytes = os.path.getsize(LOG_FILE)
    with open(LOG_FILE, "r", encoding="utf-8", errors="replace") as lf:
        lines = lf.readlines()
    line_count = len(lines)

    should_rotate = force or (line_count >= max_lines) or (size_bytes >= max_bytes)
    archive_name = None

    if should_rotate:
        archive_name = f"apex_node_core_log_{stamp_slug}.bak"
        shutil.copy2(LOG_FILE, archive_name)
        with open(LOG_FILE, "w", encoding="utf-8") as lf:
            lf.write(
                f"[{now_str}] [{SERVER_NAME}] [{MODULE_VERSION}] [INFO] "
                f"Rotated previous log ({line_count} lines, {size_bytes} bytes) -> {archive_name}\n"
            )

    report = {
        "checked_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "isolation_mode": "STANDALONE_CORE",
        "log_file": LOG_FILE,
        "previous_line_count": line_count,
        "previous_size_bytes": size_bytes,
        "thresholds": {
            "max_lines": max_lines,
            "max_bytes": max_bytes,
            "forced": force,
        },
        "rotated": should_rotate,
        "archive_file": archive_name,
    }

    with open(ROTATE_REPORT_FILE, "w", encoding="utf-8") as rf:
        json.dump(report, rf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f" {SERVER_NAME.upper()} — APPEND-ONLY LOG ROTATOR ({MODULE_VERSION}) ")
    print("=" * 78)
    print(f"  Server Identity : {SERVER_NAME} (Standalone)")
    print(f"  Log Inspection  : {line_count} line(s) | {size_bytes} byte(s)")
    print(f"  Thresholds      : max_lines={max_lines} | max_bytes={max_bytes} | force={force}")
    if should_rotate:
        print(f"  Rotation Status : ROTATED -> {archive_name}")
    else:
        print(f"  Rotation Status : KEPT IN PLACE (below rotation thresholds)")
    print(f"  Report Saved To : {ROTATE_REPORT_FILE}")
    print("=" * 78)

    if should_rotate:
        write_log("INFO", f"Rotated log ({line_count} lines, {size_bytes} bytes) to {archive_name}")
    else:
        write_log("INFO", f"Log check passed ({line_count} lines, {size_bytes} bytes); no rotation needed")


def main():
    args = [a.strip() for a in sys.argv[1:]]
    force = any(a.lower() in ("--force", "-f", "force") for a in args)
    max_lines = DEFAULT_MAX_LINES
    for a in args:
        if a.isdigit():
            max_lines = max(10, int(a))
            break
    rotate_log(max_lines=max_lines, max_bytes=DEFAULT_MAX_BYTES, force=force)


if __name__ == "__main__":
    main()
