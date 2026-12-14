import os
import sys
import json
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.33.0-backup-restorer"
LOG_FILE = "apex_node_core.log"
BACKUP_INDEX_FILE = "apex_node_backup_index_v1_32.json"
RESTORE_REPORT_FILE = "apex_node_restore_v1_33.json"


def write_log(level, message):
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{stamp}] [{SERVER_NAME}] [{MODULE_VERSION}] [{level}] {message}"
    print(line)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def resolve_bundle_path(explicit_path=None):
    if explicit_path:
        return explicit_path.strip()

    if os.path.isfile(BACKUP_INDEX_FILE):
        try:
            with open(BACKUP_INDEX_FILE, "r", encoding="utf-8") as idx_f:
                entries = json.load(idx_f)
            if isinstance(entries, list) and entries:
                latest = entries[-1]
                if isinstance(latest, dict) and latest.get("bundle_file"):
                    return latest["bundle_file"]
        except Exception as exc:
            write_log("WARN", f"Backup index read fallback: {exc}")

    candidates = [
        fn for fn in os.listdir(".")
        if fn.startswith("apex_node_backup_") and fn.endswith(".json")
    ]
    candidates.sort()
    return candidates[-1] if candidates else None


def restore_from_bundle(explicit_path=None):
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    bundle_path = resolve_bundle_path(explicit_path)

    if not bundle_path or not os.path.isfile(bundle_path):
        print("=" * 78)
        print(f" {SERVER_NAME.upper()} — BACKUP BUNDLE RESTORER ({MODULE_VERSION}) ")
        print("=" * 78)
        print(f"  Result          : No backup bundle found ({bundle_path or 'none'})")
        print("=" * 78)
        write_log("WARN", f"Restore skipped: backup bundle not found ({bundle_path}).")
        return

    with open(bundle_path, "r", encoding="utf-8") as bf:
        bundle = json.load(bf)

    files_map = bundle.get("files", {}) if isinstance(bundle, dict) else {}
    if not isinstance(files_map, dict):
        write_log("ERROR", f"Invalid files section inside {bundle_path}")
        return

    restored_files = []
    skipped_files = []

    for fname, meta in files_map.items():
        if not isinstance(meta, dict) or not meta.get("present"):
            skipped_files.append(fname)
            continue
        content = meta.get("content")
        if not isinstance(content, str):
            skipped_files.append(fname)
            continue

        safe_name = os.path.basename(fname)
        with open(safe_name, "w", encoding="utf-8") as out_f:
            out_f.write(content)
        restored_files.append({
            "file": safe_name,
            "size_bytes": os.path.getsize(safe_name),
        })

    report = {
        "restored_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "isolation_mode": "STANDALONE_CORE",
        "source_bundle": bundle_path,
        "restored_count": len(restored_files),
        "skipped_count": len(skipped_files),
        "restored_files": restored_files,
        "skipped_files": skipped_files,
    }

    with open(RESTORE_REPORT_FILE, "w", encoding="utf-8") as rf:
        json.dump(report, rf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f" {SERVER_NAME.upper()} — BACKUP BUNDLE RESTORER ({MODULE_VERSION}) ")
    print("=" * 78)
    print(f"  Server Identity : {SERVER_NAME} (Standalone)")
    print(f"  Source Bundle   : {bundle_path}")
    print(f"  Files Restored  : {len(restored_files)} restored | {len(skipped_files)} skipped")
    print(f"  Restore Report  : {RESTORE_REPORT_FILE}")
    print("=" * 78)
    write_log(
        "INFO",
        f"Restored {len(restored_files)} file(s) from {bundle_path} -> {RESTORE_REPORT_FILE}",
    )


def main():
    args = [a.strip() for a in sys.argv[1:] if a.strip()]
    target = args[0] if args else None
    restore_from_bundle(target)


if __name__ == "__main__":
    main()
