import os
import json
import hashlib
import datetime
import subprocess

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.158.0-sho556-maintenance-package-runner"
LOG_FILE = "apex_node_core.log"
PACKAGE_MANIFEST_FILE = "apex_node_maintenance_package_v1_157.json"
PACKAGE_RUN_REPORT_FILE = "apex_node_maintenance_package_run_v1_158.json"

DEFAULT_STEPS = [
    {"order": 1, "step_id": "v1.147", "script": "apex_node_core_sho556_maintenance_cycle_verifier_v1_147.py", "artifact": "apex_node_maintenance_cycle_verify_v1_147.json", "expected_status": "MAINTENANCE_CYCLE_VERIFIED_HIGH_ASSURANCE"},
    {"order": 2, "step_id": "v1.148", "script": "apex_node_core_sho556_maintenance_ledger_append_v1_148.py", "artifact": "apex_node_maintenance_ledger_v1_148.jsonl", "expected_status": "MAINTENANCE_LEDGER_APPENDED_HIGH_ASSURANCE"},
    {"order": 3, "step_id": "v1.149", "script": "apex_node_core_sho556_maintenance_ledger_verifier_v1_149.py", "artifact": "apex_node_maintenance_ledger_verify_v1_149.json", "expected_status": "MAINTENANCE_LEDGER_VERIFIED_HIGH_ASSURANCE"},
    {"order": 4, "step_id": "v1.150", "script": "apex_node_core_sho556_maintenance_ledger_compactor_v1_150.py", "artifact": "apex_node_maintenance_ledger_summary_v1_150.json", "expected_status": "MAINTENANCE_LEDGER_SUMMARY_READY_HIGH_ASSURANCE"},
    {"order": 5, "step_id": "v1.151", "script": "apex_node_core_sho556_maintenance_ledger_compactor_verifier_v1_151.py", "artifact": "apex_node_maintenance_ledger_summary_verify_v1_151.json", "expected_status": "MAINTENANCE_LEDGER_SUMMARY_VERIFIED_HIGH_ASSURANCE"},
    {"order": 6, "step_id": "v1.152", "script": "apex_node_core_sho556_maintenance_bundle_archiver_v1_152.py", "artifact": "apex_node_maintenance_bundle_v1_152.json", "expected_status": "MAINTENANCE_BUNDLE_ARCHIVED_HIGH_ASSURANCE"},
    {"order": 7, "step_id": "v1.153", "script": "apex_node_core_sho556_maintenance_bundle_verifier_v1_153.py", "artifact": "apex_node_maintenance_bundle_verify_v1_153.json", "expected_status": "MAINTENANCE_BUNDLE_VERIFIED_HIGH_ASSURANCE"},
    {"order": 8, "step_id": "v1.154", "script": "apex_node_core_sho556_maintenance_release_tagger_v1_154.py", "artifact": "apex_node_maintenance_release_v1_154.json", "expected_status": "MAINTENANCE_RELEASE_TAGGED_HIGH_ASSURANCE"},
    {"order": 9, "step_id": "v1.155", "script": "apex_node_core_sho556_maintenance_release_verifier_v1_155.py", "artifact": "apex_node_maintenance_release_verify_v1_155.json", "expected_status": "MAINTENANCE_RELEASE_VERIFIED_HIGH_ASSURANCE"},
    {"order": 10, "step_id": "v1.156", "script": "apex_node_core_sho556_maintenance_drift_watch_v1_156.py", "artifact": "apex_node_maintenance_drift_watch_v1_156.json", "expected_status": "MAINTENANCE_NO_DRIFT_HIGH_ASSURANCE"},
]

RED = "\033[91m"
GREEN = "\033[92m"
CYAN = "\033[96m"
BOLD = "\033[1m"
RESET = "\033[0m"


def red_text(msg):
    return f"{RED}{BOLD}{msg}{RESET}"


def green_text(msg):
    return f"{GREEN}{msg}{RESET}"


def write_log(level, message):
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{stamp}] [{SERVER_NAME}] [{MODULE_VERSION}] [{level}] {message}"
    if level in ("ERROR", "WARN", "CRITICAL"):
        print(red_text(line))
    else:
        print(line)
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass


def sho556_digest(material_str):
    raw = material_str.encode("utf-8")
    h1 = hashlib.sha512(b"SHO556:A:" + raw).hexdigest()
    h2 = hashlib.sha3_512(b"SHO556:B:" + raw).hexdigest()
    return (h1 + h2)[:139]


def load_steps_from_manifest():
    if not os.path.isfile(PACKAGE_MANIFEST_FILE):
        return DEFAULT_STEPS, False
    try:
        with open(PACKAGE_MANIFEST_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        items = data.get("pipeline_order", [])
        if isinstance(items, list) and len(items) > 0:
            cleaned = []
            for idx, item in enumerate(items, start=1):
                if isinstance(item, dict) and item.get("script"):
                    cleaned.append({
                        "order": int(item.get("order", idx)),
                        "step_id": str(item.get("step_id", f"step_{idx}")),
                        "script": str(item.get("script")),
                        "artifact": str(item.get("artifact", "")),
                        "expected_status": str(item.get("expected_status", "")),
                    })
            if cleaned:
                return cleaned, True
    except Exception:
        pass
    return DEFAULT_STEPS, False


def check_artifact_status(path, expected_status):
    if not path or not os.path.isfile(path):
        return False, "MISSING_ARTIFACT"
    try:
        if path.endswith(".jsonl"):
            last_obj = None
            with open(path, "r", encoding="utf-8") as f:
                for raw in f:
                    s = raw.strip()
                    if s:
                        obj = json.loads(s)
                        if isinstance(obj, dict):
                            last_obj = obj
            if not isinstance(last_obj, dict):
                return False, "EMPTY_OR_INVALID_JSONL"
            actual = str(last_obj.get("status", ""))
        else:
            with open(path, "r", encoding="utf-8") as f:
                obj = json.load(f)
            if not isinstance(obj, dict):
                return False, "INVALID_JSON_OBJECT"
            actual = str(obj.get("status", ""))

        if expected_status and actual != expected_status:
            return False, f"STATUS_MISMATCH(got={actual},expected={expected_status})"
        return True, actual
    except Exception as e:
        return False, f"READ_ERROR({e})"


def execute_step_script(script_name):
    if not os.path.isfile(script_name):
        return False, f"MISSING_SCRIPT:{script_name}"
    try:
        proc = subprocess.run(
            ["python3", script_name],
            capture_output=True,
            text=True,
            timeout=120,
        )
        if proc.returncode != 0:
            detail = (proc.stderr or proc.stdout or "").strip().splitlines()
            tail = detail[-1] if detail else f"exit_code={proc.returncode}"
            return False, f"SCRIPT_FAILED({tail})"
        return True, "SCRIPT_OK"
    except Exception as e:
        return False, f"EXEC_EXCEPTION({e})"


def run_maintenance_package():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    steps, used_manifest = load_steps_from_manifest()

    step_results = []
    failures = []
    passed_count = 0

    for step in steps:
        sid = step["step_id"]
        script_name = step["script"]
        artifact_name = step["artifact"]
        expected_status = step["expected_status"]

        # Read-only verifiers/watchers run cleanly; avoid re-appending ledger if already valid
        if sid == "v1.148" and os.path.isfile(artifact_name):
            ok_art, detail = check_artifact_status(artifact_name, expected_status)
            if ok_art:
                passed_count += 1
                step_results.append({"step_id": sid, "result": "PASS", "detail": f"EXISTING:{detail}"})
                continue

        ok_run, run_detail = execute_step_script(script_name)
        if not ok_run:
            failures.append(f"{sid}:{run_detail}")
            step_results.append({"step_id": sid, "result": "FAIL", "detail": run_detail})
            continue

        ok_art, art_detail = check_artifact_status(artifact_name, expected_status)
        if not ok_art:
            reason = f"{sid}:{art_detail}"
            failures.append(reason)
            step_results.append({"step_id": sid, "result": "FAIL", "detail": art_detail})
        else:
            passed_count += 1
            step_results.append({"step_id": sid, "result": "PASS", "detail": art_detail})

    total_steps = len(steps)
    gate_result = "PASS" if len(failures) == 0 else "FAIL"
    run_status = (
        "MAINTENANCE_PACKAGE_RUN_PASSED_HIGH_ASSURANCE"
        if gate_result == "PASS"
        else "MAINTENANCE_PACKAGE_RUN_FAILED_FAIL_SAFE"
    )
    run_digest = sho556_digest(
        f"MAINT_PKG_RUN:{gate_result}:{run_status}:{passed_count}/{total_steps}:{len(failures)}:{now_str}"
    )

    report = {
        "ran_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "used_manifest": used_manifest,
        "gate_result": gate_result,
        "status": run_status,
        "steps_passed": f"{passed_count}/{total_steps}",
        "failure_count": len(failures),
        "failures": failures,
        "step_results": step_results,
        "sho556_maintenance_package_run_digest": run_digest,
    }

    with open(PACKAGE_RUN_REPORT_FILE, "w", encoding="utf-8") as rf:
        json.dump(report, rf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 MAINTENANCE PACKAGE RUNNER ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Gate Result     : {green_text(gate_result) if gate_result == 'PASS' else red_text(gate_result)}")
    print(f"  Package Status  : {green_text(run_status) if gate_result == 'PASS' else red_text(run_status)}")
    print(f"  Steps Passed    : {passed_count}/{total_steps}")
    print(f"  Manifest Used   : {'YES' if used_manifest else 'DEFAULT_FALLBACK'}")
    print(f"  Report Saved    : {PACKAGE_RUN_REPORT_FILE}")
    print("=" * 78)

    if gate_result == "FAIL":
        err = f"[ERROR] Maintenance package run failed -> {failures}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log(
            "INFO",
            f"Maintenance package run passed ({passed_count}/{total_steps}) -> {PACKAGE_RUN_REPORT_FILE}",
        )


if __name__ == "__main__":
    run_maintenance_package()
