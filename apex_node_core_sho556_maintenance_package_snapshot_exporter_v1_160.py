import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.160.0-sho556-maintenance-package-snapshot-exporter"
LOG_FILE = "apex_node_core.log"
FINAL_REPORT_FILE = "apex_node_maintenance_package_final_v1_159.json"
MANIFEST_FILE = "apex_node_maintenance_package_v1_157.json"
RUN_REPORT_FILE = "apex_node_maintenance_package_run_v1_158.json"
SNAPSHOT_FILE = "apex_node_maintenance_package_snapshot_v1_160.json"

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


def load_json_safe(path):
    if not os.path.isfile(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else None
    except Exception:
        return None


def export_package_snapshot():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    final_doc = load_json_safe(FINAL_REPORT_FILE)
    manifest_doc = load_json_safe(MANIFEST_FILE)
    run_doc = load_json_safe(RUN_REPORT_FILE)

    reasons = []
    if final_doc is None:
        reasons.append(f"MISSING_OR_INVALID:{FINAL_REPORT_FILE}")
    elif str(final_doc.get("gate_result", "")) != "PASS":
        reasons.append(f"FINAL_GATE_NOT_PASS({final_doc.get('status', 'UNKNOWN')})")

    if manifest_doc is None:
        reasons.append(f"MISSING_OR_INVALID:{MANIFEST_FILE}")
    if run_doc is None:
        reasons.append(f"MISSING_OR_INVALID:{RUN_REPORT_FILE}")

    source_hashes = {
        MANIFEST_FILE: file_sha256_safe(MANIFEST_FILE),
        RUN_REPORT_FILE: file_sha256_safe(RUN_REPORT_FILE),
        FINAL_REPORT_FILE: file_sha256_safe(FINAL_REPORT_FILE),
    }

    gate_result = "PASS" if len(reasons) == 0 else "FAIL"
    snap_status = (
        "MAINTENANCE_PACKAGE_SNAPSHOT_READY_HIGH_ASSURANCE"
        if gate_result == "PASS"
        else "MAINTENANCE_PACKAGE_SNAPSHOT_DEGRADED_FAIL_SAFE"
    )
    snap_digest = sho556_digest(
        f"MAINT_PKG_SNAP:{gate_result}:{snap_status}:{len(reasons)}:{now_str}"
    )

    short_guide = {
        "run_command": "python3 apex_node_core_sho556_maintenance_package_snapshot_exporter_v1_160.py",
        "check_result": "Look for Gate Result : PASS and apex_node_maintenance_package_snapshot_v1_160.json",
        "on_fail": "Check reasons list, run v1.157 -> v1.158 -> v1.159, then re-run v1.160.",
    }

    snapshot = {
        "exported_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "gate_result": gate_result,
        "status": snap_status,
        "reason_count": len(reasons),
        "reasons": reasons,
        "package_dir": str(final_doc.get("package_dir", "apex_node_maintenance_pkg_v1_157")) if final_doc else "apex_node_maintenance_pkg_v1_157",
        "steps_passed": str(final_doc.get("steps_passed", "0/10")) if final_doc else "0/10",
        "source_hashes": source_hashes,
        "short_guide": short_guide,
        "sho556_maintenance_package_snapshot_digest": snap_digest,
    }

    with open(SNAPSHOT_FILE, "w", encoding="utf-8") as sf:
        json.dump(snapshot, sf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 MAINTENANCE PACKAGE SNAPSHOT EXPORTER ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Gate Result     : {green_text(gate_result) if gate_result == 'PASS' else red_text(gate_result)}")
    print(f"  Snapshot Status : {green_text(snap_status) if gate_result == 'PASS' else red_text(snap_status)}")
    print(f"  Steps Passed    : {snapshot['steps_passed']}")
    print(f"  Reasons Count   : {len(reasons)}")
    print(f"  Snapshot Saved  : {SNAPSHOT_FILE}")
    print("=" * 78)

    if gate_result == "FAIL":
        err = f"[ERROR] Maintenance package snapshot exported with issues -> {reasons}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log(
            "INFO",
            f"Maintenance package snapshot exported ({snapshot['steps_passed']}) -> {SNAPSHOT_FILE}",
        )


if __name__ == "__main__":
    export_package_snapshot()
