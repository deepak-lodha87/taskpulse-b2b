import os
import sys
import json
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.34.0-retention-cleaner"
LOG_FILE = "apex_node_core.log"
RETENTION_REPORT_FILE = "apex_node_retention_v1_34.json"
DEFAULT_KEEP_LAST = 5


def write_log(level, message):
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{stamp}] [{SERVER_NAME}] [{MODULE_VERSION}] [{level}] {message}"
    print(line)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def find_matching_files(prefix, suffix):
    workspace = os.getcwd()
    matched = [
        fn for fn in os.listdir(workspace)
        if fn.startswith(prefix) and fn.endswith(suffix) and os.path.isfile(os.path.join(workspace, fn))
    ]
    matched.sort()
    return matched


def prune_group(prefix, suffix, keep_last):
    files = find_matching_files(prefix, suffix)
    if keep_last <= 0:
        to_keep = []
        to_remove = files
    else:
        to_keep = files[-keep_last:]
        to_remove = files[:-keep_last] if len(files) > keep_last else []

    removed_details = []
    for fname in to_remove:
        full_path = os.path.join(os.getcwd(), fname)
        size_bytes = os.path.getsize(full_path) if os.path.isfile(full_path) else 0
        try:
            os.remove(full_path)
            removed_details.append({"file": fname, "size_bytes": size_bytes})
        except Exception as exc:
            write_log("WARN", f"Failed to remove old artifact {fname}: {exc}")

    return {
        "pattern": f"{prefix}*{suffix}",
        "total_found": len(files),
        "kept_count": len(to_keep),
        "removed_count": len(removed_details),
        "kept_files": to_keep,
        "removed_files": removed_details,
    }


def run_retention_cleanup(keep_last=DEFAULT_KEEP_LAST):
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    safe_keep = max(1, int(keep_last))

    backup_result = prune_group("apex_node_backup_", ".json", safe_keep)
    log_bak_result = prune_group("apex_node_core_log_", ".bak", safe_keep)

    total_removed = backup_result["removed_count"] + log_bak_result["removed_count"]
    total_reclaimed_bytes = sum(x["size_bytes"] for x in backup_result["removed_files"]) + sum(
        x["size_bytes"] for x in log_bak_result["removed_files"]
    )

    report = {
        "cleaned_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "isolation_mode": "STANDALONE_CORE",
        "keep_last_per_group": safe_keep,
        "total_removed": total_removed,
        "reclaimed_bytes": total_reclaimed_bytes,
        "groups": {
            "backups": backup_result,
            "rotated_logs": log_bak_result,
        },
    }

    with open(RETENTION_REPORT_FILE, "w", encoding="utf-8") as rf:
        json.dump(report, rf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f" {SERVER_NAME.upper()} — ARTIFACT RETENTION CLEANER ({MODULE_VERSION}) ")
    print("=" * 78)
    print(f"  Server Identity : {SERVER_NAME} (Standalone)")
    print(f"  Keep Policy     : Latest {safe_keep} file(s) per artifact group")
    print(
        f"  Backups Group   : Found={backup_result['total_found']} | "
        f"Kept={backup_result['kept_count']} | Removed={backup_result['removed_count']}"
    )
    print(
        f"  Rotated Logs    : Found={log_bak_result['total_found']} | "
        f"Kept={log_bak_result['kept_count']} | Removed={log_bak_result['removed_count']}"
    )
    print(f"  Space Reclaimed : {total_reclaimed_bytes} byte(s)")
    print(f"  Report Saved To : {RETENTION_REPORT_FILE}")
    print("=" * 78)
    write_log(
        "INFO",
        f"Retention cleanup finished | keep_last={safe_keep} | removed={total_removed} | reclaimed_bytes={total_reclaimed_bytes}",
    )


def main():
    args = [a.strip() for a in sys.argv[1:] if a.strip()]
    keep_last = DEFAULT_KEEP_LAST
    for a in args:
        if a.isdigit():
            keep_last = max(1, int(a))
            break
    run_retention_cleanup(keep_last=keep_last)


if __name__ == "__main__":
    main()
