import os
import json
import shutil
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.157.0-sho556-maintenance-package-builder"
LOG_FILE = "apex_node_core.log"
PACKAGE_DIR = "apex_node_maintenance_pkg_v1_157"
PACKAGE_MANIFEST_FILE = "apex_node_maintenance_package_v1_157.json"

PIPELINE_ORDER = [
    {
        "order": 1,
        "step_id": "v1.147",
        "role": "Maintenance Cycle Verifier",
        "script": "apex_node_core_sho556_maintenance_cycle_verifier_v1_147.py",
        "artifact": "apex_node_maintenance_cycle_verify_v1_147.json",
        "expected_status": "MAINTENANCE_CYCLE_VERIFIED_HIGH_ASSURANCE",
    },
    {
        "order": 2,
        "step_id": "v1.148",
        "role": "Maintenance Ledger Append",
        "script": "apex_node_core_sho556_maintenance_ledger_append_v1_148.py",
        "artifact": "apex_node_maintenance_ledger_v1_148.jsonl",
        "expected_status": "MAINTENANCE_LEDGER_APPENDED_HIGH_ASSURANCE",
    },
    {
        "order": 3,
        "step_id": "v1.149",
        "role": "Maintenance Ledger Verifier",
        "script": "apex_node_core_sho556_maintenance_ledger_verifier_v1_149.py",
        "artifact": "apex_node_maintenance_ledger_verify_v1_149.json",
        "expected_status": "MAINTENANCE_LEDGER_VERIFIED_HIGH_ASSURANCE",
    },
    {
        "order": 4,
        "step_id": "v1.150",
        "role": "Maintenance Ledger Compactor",
        "script": "apex_node_core_sho556_maintenance_ledger_compactor_v1_150.py",
        "artifact": "apex_node_maintenance_ledger_summary_v1_150.json",
        "expected_status": "MAINTENANCE_LEDGER_SUMMARY_READY_HIGH_ASSURANCE",
    },
    {
        "order": 5,
        "step_id": "v1.151",
        "role": "Maintenance Ledger Compactor Verifier",
        "script": "apex_node_core_sho556_maintenance_ledger_compactor_verifier_v1_151.py",
        "artifact": "apex_node_maintenance_ledger_summary_verify_v1_151.json",
        "expected_status": "MAINTENANCE_LEDGER_SUMMARY_VERIFIED_HIGH_ASSURANCE",
    },
    {
        "order": 6,
        "step_id": "v1.152",
        "role": "Maintenance Bundle Archiver",
        "script": "apex_node_core_sho556_maintenance_bundle_archiver_v1_152.py",
        "artifact": "apex_node_maintenance_bundle_v1_152.json",
        "expected_status": "MAINTENANCE_BUNDLE_ARCHIVED_HIGH_ASSURANCE",
    },
    {
        "order": 7,
        "step_id": "v1.153",
        "role": "Maintenance Bundle Verifier",
        "script": "apex_node_core_sho556_maintenance_bundle_verifier_v1_153.py",
        "artifact": "apex_node_maintenance_bundle_verify_v1_153.json",
        "expected_status": "MAINTENANCE_BUNDLE_VERIFIED_HIGH_ASSURANCE",
    },
    {
        "order": 8,
        "step_id": "v1.154",
        "role": "Maintenance Release Tagger",
        "script": "apex_node_core_sho556_maintenance_release_tagger_v1_154.py",
        "artifact": "apex_node_maintenance_release_v1_154.json",
        "expected_status": "MAINTENANCE_RELEASE_TAGGED_HIGH_ASSURANCE",
    },
    {
        "order": 9,
        "step_id": "v1.155",
        "role": "Maintenance Release Verifier",
        "script": "apex_node_core_sho556_maintenance_release_verifier_v1_155.py",
        "artifact": "apex_node_maintenance_release_verify_v1_155.json",
        "expected_status": "MAINTENANCE_RELEASE_VERIFIED_HIGH_ASSURANCE",
    },
    {
        "order": 10,
        "step_id": "v1.156",
        "role": "Maintenance Drift Watch",
        "script": "apex_node_core_sho556_maintenance_drift_watch_v1_156.py",
        "artifact": "apex_node_maintenance_drift_watch_v1_156.json",
        "expected_status": "MAINTENANCE_NO_DRIFT_HIGH_ASSURANCE",
    },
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


def file_sha256_safe(path):
    if not os.path.isfile(path):
        return None
    try:
        h = hashlib.sha256()
        with open(path, "rb") as f:
            while True:
                chunk = f.read(65536)
                if not chunk:
                    break
                h.update(chunk)
        return h.hexdigest()
    except Exception:
        return None


def read_artifact_status(path):
    if not os.path.isfile(path):
        return ("MISSING", None)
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
            if isinstance(last_obj, dict):
                return ("PRESENT", str(last_obj.get("status", "")))
            return ("INVALID_JSONL", None)
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            return ("PRESENT", str(data.get("status", "")))
        return ("INVALID_JSON", None)
    except Exception:
        return ("CORRUPT", None)


def stage_clean_package_files():
    scripts_dir = os.path.join(PACKAGE_DIR, "scripts")
    artifacts_dir = os.path.join(PACKAGE_DIR, "artifacts")
    os.makedirs(scripts_dir, exist_ok=True)
    os.makedirs(artifacts_dir, exist_ok=True)

    staged_records = []
    issues = []

    for item in PIPELINE_ORDER:
        script_name = item["script"]
        artifact_name = item["artifact"]
        step_id = item["step_id"]

        script_present = os.path.isfile(script_name)
        art_state, actual_status = read_artifact_status(artifact_name)
        art_hash = file_sha256_safe(artifact_name) if art_state == "PRESENT" else None

        if script_present:
            try:
                shutil.copy2(script_name, os.path.join(scripts_dir, script_name))
            except Exception as e:
                issues.append(f"COPY_SCRIPT_FAILED:{script_name}({e})")
        else:
            issues.append(f"MISSING_SCRIPT:{step_id}:{script_name}")

        if art_state == "PRESENT":
            try:
                shutil.copy2(artifact_name, os.path.join(artifacts_dir, artifact_name))
            except Exception as e:
                issues.append(f"COPY_ARTIFACT_FAILED:{artifact_name}({e})")
            if actual_status != item["expected_status"]:
                issues.append(
                    f"STATUS_MISMATCH:{step_id}:{artifact_name}(got={actual_status},expected={item['expected_status']})"
                )
        else:
            issues.append(f"ARTIFACT_{art_state}:{step_id}:{artifact_name}")

        staged_records.append({
            "order": item["order"],
            "step_id": step_id,
            "role": item["role"],
            "script": script_name,
            "script_present": script_present,
            "artifact": artifact_name,
            "artifact_state": art_state,
            "actual_status": actual_status,
            "expected_status": item["expected_status"],
            "artifact_sha256": art_hash,
        })

    short_guide = {
        "working_directory_check": "pwd && ls -la apex_node_core_sho556_*.py",
        "safe_write_pattern": "cat << 'EOF' > <script_name.py>",
        "execution_order": [f"{x['order']}. {x['step_id']} -> python3 {x['script']}" for x in PIPELINE_ORDER],
        "verification_check": "Confirm expected status in each output JSON and run next verifier/builder step.",
    }

    return staged_records, short_guide, issues


def build_maintenance_package():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    staged_records, short_guide, issues = stage_clean_package_files()

    ready_steps = sum(
        1 for r in staged_records
        if r["script_present"] and r["artifact_state"] == "PRESENT" and r["actual_status"] == r["expected_status"]
    )
    total_steps = len(PIPELINE_ORDER)
    has_issues = len(issues) > 0

    package_status = (
        "MAINTENANCE_PACKAGE_INCOMPLETE_FAIL_SAFE"
        if has_issues
        else "MAINTENANCE_PACKAGE_READY_HIGH_ASSURANCE"
    )
    gate_result = "FAIL" if has_issues else "PASS"

    pkg_digest = sho556_digest(
        f"MAINT_PKG:{package_status}:{gate_result}:{ready_steps}/{total_steps}:{len(issues)}:{now_str}"
    )

    manifest = {
        "built_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "package_dir": PACKAGE_DIR,
        "gate_result": gate_result,
        "status": package_status,
        "steps_ready": f"{ready_steps}/{total_steps}",
        "issue_count": len(issues),
        "issues": issues,
        "short_guide": short_guide,
        "pipeline_order": staged_records,
        "sho556_maintenance_package_digest": pkg_digest,
    }

    with open(PACKAGE_MANIFEST_FILE, "w", encoding="utf-8") as mf:
        json.dump(manifest, mf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 MAINTENANCE PACKAGE BUILDER ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Gate Result     : {red_text(gate_result) if has_issues else green_text(gate_result)}")
    print(f"  Package Status  : {red_text(package_status) if has_issues else green_text(package_status)}")
    print(f"  Steps Ready     : {ready_steps}/{total_steps}")
    print(f"  Package Folder  : {PACKAGE_DIR}/")
    print(f"  Manifest Saved  : {PACKAGE_MANIFEST_FILE}")
    print("=" * 78)

    if has_issues:
        err = f"[ERROR] Maintenance package built with gaps -> {issues}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log(
            "INFO",
            f"Maintenance package ready ({ready_steps}/{total_steps} steps) -> {PACKAGE_MANIFEST_FILE}",
        )


if __name__ == "__main__":
    build_maintenance_package()
