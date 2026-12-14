import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.159.0-sho556-maintenance-package-finalizer"
LOG_FILE = "apex_node_core.log"
PACKAGE_MANIFEST_FILE = "apex_node_maintenance_package_v1_157.json"
PACKAGE_RUN_REPORT_FILE = "apex_node_maintenance_package_run_v1_158.json"
DRIFT_WATCH_FILE = "apex_node_maintenance_drift_watch_v1_156.json"
PACKAGE_FINAL_REPORT_FILE = "apex_node_maintenance_package_final_v1_159.json"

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


def finalize_maintenance_package():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    manifest = load_json_safe(PACKAGE_MANIFEST_FILE)
    run_rep = load_json_safe(PACKAGE_RUN_REPORT_FILE)
    drift_rep = load_json_safe(DRIFT_WATCH_FILE)

    reasons = []

    if manifest is None:
        reasons.append(f"MISSING_OR_INVALID:{PACKAGE_MANIFEST_FILE}")
    elif str(manifest.get("gate_result", "")) != "PASS":
        reasons.append(f"MANIFEST_NOT_PASS({manifest.get('status', 'UNKNOWN')})")

    if run_rep is None:
        reasons.append(f"MISSING_OR_INVALID:{PACKAGE_RUN_REPORT_FILE}")
    elif str(run_rep.get("gate_result", "")) != "PASS":
        reasons.append(f"RUN_NOT_PASS({run_rep.get('status', 'UNKNOWN')})")

    if drift_rep is None:
        reasons.append(f"MISSING_OR_INVALID:{DRIFT_WATCH_FILE}")
    elif str(drift_rep.get("status", "")) != "MAINTENANCE_NO_DRIFT_HIGH_ASSURANCE":
        reasons.append(f"DRIFT_ACTIVE({drift_rep.get('status', 'UNKNOWN')})")

    final_gate = "PASS" if len(reasons) == 0 else "FAIL"
    final_status = (
        "MAINTENANCE_PACKAGE_COMPLETE_HIGH_ASSURANCE"
        if final_gate == "PASS"
        else "MAINTENANCE_PACKAGE_FINAL_CHECK_FAILED"
    )

    final_digest = sho556_digest(
        f"MAINT_PKG_FINAL:{final_gate}:{final_status}:{len(reasons)}:{now_str}"
    )

    short_guide = {
        "run_command": "python3 apex_node_core_sho556_maintenance_package_finalizer_v1_159.py",
        "check_result": "Look for Gate Result : PASS and apex_node_maintenance_package_final_v1_159.json",
        "on_fail": "Check reasons list, re-run v1.158 runner or fix missing/drifted file, then run v1.159 again.",
    }

    final_doc = {
        "finalized_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "gate_result": final_gate,
        "status": final_status,
        "reason_count": len(reasons),
        "reasons": reasons,
        "package_dir": str(manifest.get("package_dir", "apex_node_maintenance_pkg_v1_157")) if manifest else "apex_node_maintenance_pkg_v1_157",
        "steps_passed": str(run_rep.get("steps_passed", "0/10")) if run_rep else "0/10",
        "short_guide": short_guide,
        "sho556_maintenance_package_final_digest": final_digest,
    }

    with open(PACKAGE_FINAL_REPORT_FILE, "w", encoding="utf-8") as ff:
        json.dump(final_doc, ff, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 MAINTENANCE PACKAGE FINALIZER ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Gate Result     : {green_text(final_gate) if final_gate == 'PASS' else red_text(final_gate)}")
    print(f"  Final Status    : {green_text(final_status) if final_gate == 'PASS' else red_text(final_status)}")
    print(f"  Steps Passed    : {final_doc['steps_passed']}")
    print(f"  Reasons Count   : {len(reasons)}")
    print(f"  Final Report    : {PACKAGE_FINAL_REPORT_FILE}")
    print("=" * 78)

    if final_gate == "FAIL":
        err = f"[ERROR] Maintenance package final check failed -> {reasons}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log(
            "INFO",
            f"Maintenance package finalized ({final_doc['steps_passed']}) -> {PACKAGE_FINAL_REPORT_FILE}",
        )


if __name__ == "__main__":
    finalize_maintenance_package()
