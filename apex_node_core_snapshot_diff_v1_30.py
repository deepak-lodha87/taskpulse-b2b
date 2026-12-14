import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.30.0-snapshot-diff"
LOG_FILE = "apex_node_core.log"
MANIFEST_FILE = "apex_node_manifest_v1_29.json"
DIFF_REPORT_FILE = "apex_node_diff_v1_30.json"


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


def run_snapshot_diff():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    workspace = os.getcwd()

    if not os.path.isfile(MANIFEST_FILE):
        print("=" * 78)
        print(f" {SERVER_NAME.upper()} — SNAPSHOT DIFF ({MODULE_VERSION}) ")
        print("=" * 78)
        print(f"  Baseline Missing : {MANIFEST_FILE} not found. Run v1.29 first.")
        print("=" * 78)
        write_log("WARN", f"Snapshot diff skipped: baseline {MANIFEST_FILE} missing.")
        return

    with open(MANIFEST_FILE, "r", encoding="utf-8") as mf:
        baseline = json.load(mf)

    artifacts = baseline.get("artifacts", []) if isinstance(baseline, dict) else []
    if not isinstance(artifacts, list):
        artifacts = []

    changes = []
    unchanged_count = 0
    modified_count = 0
    missing_count = 0

    for item in artifacts:
        if not isinstance(item, dict) or not item.get("file"):
            continue
        fname = item["file"]
        prev_sha = item.get("sha256")
        prev_size = item.get("size_bytes", 0)
        full_path = os.path.join(workspace, fname)

        if not os.path.isfile(full_path):
            missing_count += 1
            changes.append({
                "file": fname,
                "diff_status": "MISSING",
                "prev_size_bytes": prev_size,
                "curr_size_bytes": 0,
            })
            continue

        curr_size = os.path.getsize(full_path)
        curr_sha = compute_sha256(full_path)

        if prev_sha == curr_sha and prev_size == curr_size:
            unchanged_count += 1
            changes.append({
                "file": fname,
                "diff_status": "UNCHANGED",
                "size_bytes": curr_size,
                "sha256": curr_sha,
            })
        else:
            modified_count += 1
            changes.append({
                "file": fname,
                "diff_status": "MODIFIED",
                "prev_size_bytes": prev_size,
                "curr_size_bytes": curr_size,
                "prev_sha256": prev_sha,
                "curr_sha256": curr_sha,
            })

    report = {
        "compared_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "isolation_mode": "STANDALONE_CORE",
        "baseline_manifest": MANIFEST_FILE,
        "summary": {
            "total_checked": len(changes),
            "unchanged": unchanged_count,
            "modified": modified_count,
            "missing": missing_count,
        },
        "entries": changes,
    }

    with open(DIFF_REPORT_FILE, "w", encoding="utf-8") as df:
        json.dump(report, df, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f" {SERVER_NAME.upper()} — SNAPSHOT DIFF ({MODULE_VERSION}) ")
    print("=" * 78)
    print(f"  Server Identity : {SERVER_NAME} (Standalone)")
    print(f"  Diff Summary    : Unchanged={unchanged_count} | Modified={modified_count} | Missing={missing_count}")
    print("-" * 78)
    for c in changes:
        if c["diff_status"] != "UNCHANGED":
            print(f"  • [{c['diff_status']:8}] {c['file']}")
    print("=" * 78)
    print(f"  Diff Saved To   : {DIFF_REPORT_FILE}")
    write_log(
        "INFO",
        f"Snapshot diff complete | unchanged={unchanged_count} | modified={modified_count} | missing={missing_count}",
    )


if __name__ == "__main__":
    run_snapshot_diff()
