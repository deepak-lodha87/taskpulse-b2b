import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.183.0-sho556-maintenance-package-baseline-snapshot"
LOG_FILE = "apex_node_core.log"
POST_CLOSURE_GUARD_FILE = "apex_node_maintenance_package_post_closure_guard_v1_182.json"
CLOSURE_VERIFY_FILE = "apex_node_maintenance_package_closure_verify_v1_181.json"
DRIFT_GUARD_FILE = "apex_node_maintenance_package_drift_guard_v1_169.json"
BASELINE_SNAPSHOT_FILE = "apex_node_maintenance_package_baseline_snapshot_v1_183.json"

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


def load_json_safe(path):
    if not os.path.isfile(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else None
    except Exception:
        return None


def capture_package_baseline_snapshot():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    post_d = load_json_safe(POST_CLOSURE_GUARD_FILE)
    close_v = load_json_safe(CLOSURE_VERIFY_FILE)
    guard_d = load_json_safe(DRIFT_GUARD_FILE)

    reasons = []
    if post_d is None:
        reasons.append(f"MISSING_OR_INVALID:{POST_CLOSURE_GUARD_FILE}")
    elif str(post_d.get("gate_result", "")) != "PASS":
        reasons.append(f"POST_CLOSURE_NOT_PASS({post_d.get('status', 'UNKNOWN')})")

    if close_v is None:
        reasons.append(f"MISSING_OR_INVALID:{CLOSURE_VERIFY_FILE}")
    elif str(close_v.get("gate_result", "")) != "PASS":
        reasons.append(f"CLOSURE_VERIFY_NOT_PASS({close_v.get('status', 'UNKNOWN')})")

    if guard_d is None:
        reasons.append(f"MISSING_OR_INVALID:{DRIFT_GUARD_FILE}")
    elif str(guard_d.get("gate_result", "")) != "PASS":
        reasons.append(f"DRIFT_GUARD_NOT_PASS({guard_d.get('status', 'UNKNOWN')})")

    gate_result = "PASS" if len(reasons) == 0 else "FAIL"
    baseline_status = (
        "MAINTENANCE_PACKAGE_BASELINE_CAPTURED_HIGH_ASSURANCE"
        if gate_result == "PASS"
        else "MAINTENANCE_PACKAGE_BASELINE_BLOCKED_FAIL_SAFE"
    )
    baseline_id = "apex-node-maintenance-pkg-baseline-v1.157-v1.183"
    baseline_digest = sho556_digest(
        f"MAINT_PKG_BASELINE:{baseline_id}:{gate_result}:{baseline_status}:{len(reasons)}:{now_str}"
    )

    short_guide = {
        "run_command": "python3 apex_node_core_sho556_maintenance_package_baseline_snapshot_v1_183.py",
        "check_result": "Look for Gate Result : PASS and Baseline Status : MAINTENANCE_PACKAGE_BASELINE_CAPTURED_HIGH_ASSURANCE",
        "on_fail": "Check reasons list, re-run v1.169 -> v1.182, then re-run v1.183.",
    }

    baseline_doc = {
        "captured_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "baseline_id": baseline_id,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "gate_result": gate_result,
        "status": baseline_status,
        "steps_passed": str(close_v.get("steps_passed", "10/10")) if close_v else "0/10",
        "artifacts_ok": str(post_d.get("artifacts_ok", "7/7")) if post_d else "0/7",
        "reason_count": len(reasons),
        "reasons": reasons,
        "short_guide": short_guide,
        "sho556_maintenance_package_baseline_snapshot_digest": baseline_digest,
    }

    with open(BASELINE_SNAPSHOT_FILE, "w", encoding="utf-8") as bf:
        json.dump(baseline_doc, bf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 MAINTENANCE PACKAGE BASELINE SNAPSHOT ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Gate Result     : {green_text(gate_result) if gate_result == 'PASS' else red_text(gate_result)}")
    print(f"  Baseline Status : {green_text(baseline_status) if gate_result == 'PASS' else red_text(baseline_status)}")
    print(f"  Baseline ID     : {baseline_id}")
    print(f"  Steps Passed    : {baseline_doc['steps_passed']}")
    print(f"  Artifacts OK    : {baseline_doc['artifacts_ok']}")
    print(f"  Snapshot Saved  : {BASELINE_SNAPSHOT_FILE}")
    print("=" * 78)

    if gate_result == "FAIL":
        err = f"[ERROR] Maintenance package baseline snapshot blocked -> {reasons}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log(
            "INFO",
            f"Maintenance package baseline captured ({baseline_id}, {baseline_doc['artifacts_ok']}) -> {BASELINE_SNAPSHOT_FILE}",
        )


if __name__ == "__main__":
    capture_package_baseline_snapshot()
