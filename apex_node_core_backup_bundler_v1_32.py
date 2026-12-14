import os
import json
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.32.0-backup-bundler"
LOG_FILE = "apex_node_core.log"
BACKUP_INDEX_FILE = "apex_node_backup_index_v1_32.json"

BACKUP_SOURCES = [
    "apex_node_state_v1.json",
    "apex_node_state_v1.json.bak",
    "apex_node_config_v1_10.json",
    "apex_node_summary_v1_6.json",
    "apex_node_completed_tasks_v1_12.json",
    "apex_node_deleted_tasks_v1_23.json",
    "apex_node_queue_stats_v1_24.json",
    "apex_node_diagnostic_v1_28.json",
    "apex_node_manifest_v1_29.json",
    "apex_node_diff_v1_30.json",
    "apex_node_log_rotate_v1_31.json",
    "apex_node_core.log",
]


def write_log(level, message):
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{stamp}] [{SERVER_NAME}] [{MODULE_VERSION}] [{level}] {message}"
    print(line)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def read_file_content(path):
    if not os.path.isfile(path):
        return None
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as f:
            return f.read()
    except Exception as exc:
        return f"<READ_ERROR: {exc}>"


def create_backup_bundle():
    now_dt = datetime.datetime.now()
    now_str = now_dt.strftime("%Y-%m-%d %H:%M:%S")
    stamp_slug = now_dt.strftime("%Y%m%d_%H%M%S")
    workspace = os.getcwd()
    bundle_filename = f"apex_node_backup_{stamp_slug}.json"

    files_payload = {}
    included_count = 0
    missing_count = 0

    for fname in BACKUP_SOURCES:
        full_path = os.path.join(workspace, fname)
        if os.path.isfile(full_path):
            included_count += 1
            files_payload[fname] = {
                "present": True,
                "size_bytes": os.path.getsize(full_path),
                "content": read_file_content(full_path),
            }
        else:
            missing_count += 1
            files_payload[fname] = {
                "present": False,
                "size_bytes": 0,
                "content": None,
            }

    bundle = {
        "created_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "isolation_mode": "STANDALONE_CORE",
        "workspace_dir": workspace,
        "summary": {
            "total_candidates": len(BACKUP_SOURCES),
            "included": included_count,
            "missing": missing_count,
        },
        "files": files_payload,
    }

    with open(bundle_filename, "w", encoding="utf-8") as bf:
        json.dump(bundle, bf, indent=2, ensure_ascii=False)

    index_entry = {
        "created_at": now_str,
        "bundle_file": bundle_filename,
        "included": included_count,
        "missing": missing_count,
        "bundle_size_bytes": os.path.getsize(bundle_filename),
    }

    index_list = []
    if os.path.isfile(BACKUP_INDEX_FILE):
        try:
            with open(BACKUP_INDEX_FILE, "r", encoding="utf-8") as idx_r:
                loaded = json.load(idx_r)
                if isinstance(loaded, list):
                    index_list = loaded
        except Exception:
            index_list = []

    index_list.append(index_entry)
    with open(BACKUP_INDEX_FILE, "w", encoding="utf-8") as idx_w:
        json.dump(index_list, idx_w, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f" {SERVER_NAME.upper()} — PORTABLE BACKUP BUNDLER ({MODULE_VERSION}) ")
    print("=" * 78)
    print(f"  Server Identity : {SERVER_NAME} (Standalone)")
    print(f"  Sources Bundled : {included_count} included | {missing_count} missing")
    print(f"  Backup Bundle   : {bundle_filename} ({index_entry['bundle_size_bytes']} bytes)")
    print(f"  Backup Index    : {BACKUP_INDEX_FILE}")
    print("=" * 78)
    write_log(
        "INFO",
        f"Created backup bundle {bundle_filename} | included={included_count}/{len(BACKUP_SOURCES)}",
    )


if __name__ == "__main__":
    create_backup_bundle()
