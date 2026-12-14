import os
import json
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.9.0-state-verifier"
LOG_FILE = "apex_node_core.log"
STATE_FILE = "apex_node_state_v1.json"
VERIFY_FILE = "apex_node_verify_v1_9.json"

ARTIFACTS = [
    STATE_FILE,
    LOG_FILE,
    "apex_node_health_v1_2.json",
    "apex_node_snapshot_v1_3.json",
    "apex_node_registry_v1_4.json",
    "apex_node_audit_v1_5.json",
    "apex_node_summary_v1_6.json",
    "apex_node_checkpoint_v1_7.json",
    "apex_node_dispatch_v1_8.json",
]


def write_log(level, message):
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{stamp}] [{SERVER_NAME}] [{MODULE_VERSION}] [{level}] {message}"
    print(line)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def verify_state_consistency():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    mismatches = []
    computed_metrics = {"total_queued_tasks": 0, "completed_tasks": 0, "pending_tasks": 0}
    recorded_metrics = {}

    if not os.path.isfile(STATE_FILE):
        mismatches.append(f"Missing {STATE_FILE}")
    else:
        try:
            with open(STATE_FILE, "r", encoding="utf-8") as f:
                state = json.load(f)
            if not isinstance(state, dict):
                mismatches.append(f"{STATE_FILE} root is not a JSON object")
            else:
                items = (
                    state.get("layers", {})
                    .get("task_queue", {})
                    .get("items", [])
                )
                if not isinstance(items, list):
                    items = []
                    mismatches.append("task_queue.items is not a list")

                computed_metrics["total_queued_tasks"] = len(items)
                computed_metrics["completed_tasks"] = sum(
                    1 for x in items if isinstance(x, dict) and x.get("status") == "COMPLETED"
                )
                computed_metrics["pending_tasks"] = sum(
                    1 for x in items if isinstance(x, dict) and x.get("status") == "PENDING"
                )

                recorded_metrics = state.get("metrics", {}) if isinstance(state.get("metrics"), dict) else {}
                for key in ("total_queued_tasks", "completed_tasks", "pending_tasks"):
                    if recorded_metrics.get(key) != computed_metrics[key]:
                        mismatches.append(
                            f"Metric '{key}' mismatch: recorded={recorded_metrics.get(key)} vs computed={computed_metrics[key]}"
                        )
        except Exception as exc:
            mismatches.append(f"Error parsing {STATE_FILE}: {exc}")

    artifact_status = {name: os.path.isfile(name) for name in ARTIFACTS}
    consistent = len(mismatches) == 0

    report = {
        "verified_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "isolation_mode": "STANDALONE_CORE",
        "consistent": consistent,
        "mismatches": mismatches,
        "computed_metrics": computed_metrics,
        "recorded_metrics": recorded_metrics,
        "artifacts_present": artifact_status,
    }

    with open(VERIFY_FILE, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f" {SERVER_NAME.upper()} — STATE VERIFIER ({MODULE_VERSION}) ")
    print("=" * 78)
    print(f"  Server Identity : {SERVER_NAME} (Standalone)")
    print(f"  State Consistent: {consistent}")
    print(
        f"  Computed Metrics: Total={computed_metrics['total_queued_tasks']} | "
        f"Pending={computed_metrics['pending_tasks']} | "
        f"Completed={computed_metrics['completed_tasks']}"
    )
    if mismatches:
        print("-" * 78)
        for m in mismatches:
            print(f"    - {m}")
    print("=" * 78)
    print(f"  Verification Saved : {VERIFY_FILE}")
    write_log("INFO", f"State verification completed | consistent={consistent} | mismatches={len(mismatches)}")


if __name__ == "__main__":
    verify_state_consistency()
