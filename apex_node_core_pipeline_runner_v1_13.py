import os
import sys
import json
import datetime
import subprocess

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.13.0-pipeline-runner"
LOG_FILE = "apex_node_core.log"
PIPELINE_FILE = "apex_node_pipeline_v1_13.json"

PIPELINE_STEPS = [
    {"name": "health_monitor", "script": "apex_node_core_health_monitor_v1_2.py", "args": []},
    {"name": "scope_storage", "script": "apex_node_core_scope_storage_v1_3.py", "args": []},
    {"name": "module_registry", "script": "apex_node_core_module_registry_v1_4.py", "args": []},
    {"name": "log_auditor", "script": "apex_node_core_log_auditor_v1_5.py", "args": []},
    {"name": "summary_dashboard", "script": "apex_node_core_summary_dashboard_v1_6.py", "args": []},
    {"name": "state_verifier", "script": "apex_node_core_state_verifier_v1_9.py", "args": []},
]


def write_log(level, message):
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{stamp}] [{SERVER_NAME}] [{MODULE_VERSION}] [{level}] {message}"
    print(line)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def run_pipeline():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    py_exec = sys.executable or "python3"
    results = []
    passed_count = 0
    missing_count = 0
    failed_count = 0

    print("=" * 78)
    print(f" {SERVER_NAME.upper()} — PIPELINE RUNNER ({MODULE_VERSION}) ")
    print("=" * 78)

    for step in PIPELINE_STEPS:
        script_path = step["script"]
        step_name = step["name"]
        if not os.path.isfile(script_path):
            missing_count += 1
            entry = {
                "step": step_name,
                "script": script_path,
                "status": "MISSING",
                "return_code": None,
            }
            results.append(entry)
            print(f"  • {step_name:18} : MISSING ({script_path})")
            continue

        proc = subprocess.run(
            [py_exec, script_path] + step["args"],
            capture_output=True,
            text=True,
        )
        ok = proc.returncode == 0
        if ok:
            passed_count += 1
            status = "PASSED"
        else:
            failed_count += 1
            status = "FAILED"

        entry = {
            "step": step_name,
            "script": script_path,
            "status": status,
            "return_code": proc.returncode,
        }
        results.append(entry)
        print(f"  • {step_name:18} : {status:7} (rc={proc.returncode})")

    overall = "ALL_PASSED" if (failed_count == 0 and missing_count == 0) else "PARTIAL_OR_ISSUES"

    report = {
        "executed_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "isolation_mode": "STANDALONE_CORE",
        "overall_status": overall,
        "summary": {
            "total_steps": len(PIPELINE_STEPS),
            "passed": passed_count,
            "failed": failed_count,
            "missing": missing_count,
        },
        "steps": results,
    }

    with open(PIPELINE_FILE, "w", encoding="utf-8") as pf:
        json.dump(report, pf, indent=2, ensure_ascii=False)

    print("-" * 78)
    print(
        f"  Pipeline Status : {overall} | Passed={passed_count}/{len(PIPELINE_STEPS)} | "
        f"Failed={failed_count} | Missing={missing_count}"
    )
    print(f"  Report Saved    : {PIPELINE_FILE}")
    print("=" * 78)
    write_log(
        "INFO",
        f"Pipeline finished | status={overall} | passed={passed_count}/{len(PIPELINE_STEPS)} | failed={failed_count} | missing={missing_count}",
    )


if __name__ == "__main__":
    run_pipeline()
