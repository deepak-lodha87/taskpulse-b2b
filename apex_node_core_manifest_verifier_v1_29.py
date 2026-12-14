import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.29.0-manifest-verifier"
LOG_FILE = "apex_node_core.log"
MANIFEST_FILE = "apex_node_manifest_v1_29.json"

TARGET_ARTIFACTS = [
    "apex_node_state_v1.json",
    "apex_node_state_v1.json.bak",
    "apex_node_config_v1_10.json",
    "apex_node_summary_v1_6.json",
    "apex_node_http_v1_15.json",
    "apex_node_tasks_view_v1_18.json",
    "apex_node_search_v1_20.json",
    "apex_node_batch_v1_21.json",
    "apex_node_deleted_tasks_v1_23.json",
    "apex_node_queue_stats_v1_24.json",
    "apex_node_prune_v1_26.json",
    "apex_node_atomic_guard_v1_27.json",
    "apex_node_diagnostic_v1_28.json",
    "apex_node_core.log",
]


def write_log(level, message):
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{stamp}] [{SERVER_NAME}] [{MODULE_VERSION}] [{level}] {message}"
    print(line)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def compute_sha256(filepath):
    digest = hashlib.sha256()
    with open(filepath, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            digest.update(chunk)
    return digest.hexdigest()


def verify_manifest():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    workspace = os.getcwd()

    entries = []
    present_count = 0
    missing_count = 0

    for fname in TARGET_ARTIFACTS:
        full_path = os.path.join(workspace, fname)
        if os.path.isfile(full_path):
            present_count += 1
            size_bytes = os.path.getsize(full_path)
            sha = compute_sha256(full_path)
            entries.append({
                "file": fname,
                "status": "PRESENT",
                "size_bytes": size_bytes,
                "sha256": sha,
            })
        else:
            missing_count += 1
            entries.append({
                "file": fname,
                "status": "MISSING",
                "size_bytes": 0,
                "sha256": None,
            })

    manifest = {
        "verified_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "isolation_mode": "STANDALONE_CORE",
        "workspace_dir": workspace,
        "summary": {
            "total_tracked": len(TARGET_ARTIFACTS),
            "present": present_count,
            "missing": missing_count,
        },
        "artifacts": entries,
    }

    with open(MANIFEST_FILE, "w", encoding="utf-8") as mf:
        json.dump(manifest, mf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f" {SERVER_NAME.upper()} — ARTIFACT MANIFEST VERIFIER ({MODULE_VERSION}) ")
    print("=" * 78)
    print(f"  Server Identity : {SERVER_NAME} (Standalone)")
    print(f"  Artifacts Check : {present_count} PRESENT | {missing_count} MISSING (Total={len(TARGET_ARTIFACTS)})")
    print(f"  Manifest Saved  : {MANIFEST_FILE}")
    print("=" * 78)
    write_log(
        "INFO",
        f"Manifest verified | present={present_count}/{len(TARGET_ARTIFACTS)} | missing={missing_count} -> {MANIFEST_FILE}",
    )


if __name__ == "__main__":
    verify_manifest()
