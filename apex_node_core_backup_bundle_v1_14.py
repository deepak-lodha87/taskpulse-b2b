import os
import json
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.14.0-backup-bundle"
LOG_FILE = "apex_node_core.log"
BUNDLE_FILE = "apex_node_bundle_v1_14.json"

TARGET_ARTIFACTS = [
    "apex_node_state_v1.json",
    "apex_node_health_v1_2.json",
    "apex_node_snapshot_v1_3.json",
    "apex_node_registry_v1_4.json",
    "apex_node_audit_v1_5.json",
    "apex_node_summary_v1_6.json",
    "apex_node_checkpoint_v1_7.json",
    "apex_node_dispatch_v1_8.json",
    "apex_node_verify_v1_9.json",
    "apex_node_config_v1_10.json",
    "apex_node_rotation_v1_11.json",
    "apex_node_completed_tasks_v1_12.json",
    "apex_node_pipeline_v1_13.json",
    LOG_FILE,
]


def write_log(level, message):
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{stamp}] [{SERVER_NAME}] [{MODULE_VERSION}] [{level}] {message}"
    print(line)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def build_backup_bundle():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    included = []
    missing = []

    for fname in TARGET_ARTIFACTS:
        if os.path.isfile(fname):
            size_bytes = os.path.getsize(fname)
            entry = {
                "file": fname,
                "size_bytes": size_bytes,
            }
            if fname.endswith(".json"):
                try:
                    with open(fname, "r", encoding="utf-8") as f:
                        entry["data"] = json.load(f)
                except Exception as exc:
                    entry["parse_error"] = str(exc)
            elif fname == LOG_FILE:
                try:
                    with open(fname, "r", encoding="utf-8", errors="replace") as f:
                        lines = [ln.rstrip("\r\n") for ln in f if ln.strip()]
                    entry["line_count"] = len(lines)
                    entry["tail_lines"] = lines[-15:]
                except Exception as exc:
                    entry["read_error"] = str(exc)
            included.append(entry)
        else:
            missing.append(fname)

    bundle = {
        "bundled_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "isolation_mode": "STANDALONE_CORE",
        "included_count": len(included),
        "missing_count": len(missing),
        "missing_files": missing,
        "artifacts": included,
    }

    with open(BUNDLE_FILE, "w", encoding="utf-8") as bf:
        json.dump(bundle, bf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f" {SERVER_NAME.upper()} — BACKUP BUNDLE ({MODULE_VERSION}) ")
    print("=" * 78)
    print(f"  Server Identity : {SERVER_NAME} (Standalone)")
    print(f"  Included Files  : {len(included)}/{len(TARGET_ARTIFACTS)}")
    print(f"  Missing Files   : {len(missing)}")
    print(f"  Bundle Saved To : {BUNDLE_FILE}")
    print("=" * 78)
    write_log(
        "INFO",
        f"Backup bundle created at {BUNDLE_FILE} | included={len(included)}/{len(TARGET_ARTIFACTS)} | missing={len(missing)}",
    )


if __name__ == "__main__":
    build_backup_bundle()
