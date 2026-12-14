import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.185.0-sho556-maintenance-package-release-manifest"
LOG_FILE = "apex_node_core.log"
BASELINE_VERIFY_FILE = "apex_node_maintenance_package_baseline_verify_v1_184.json"
CLOSURE_VERIFY_FILE = "apex_node_maintenance_package_closure_verify_v1_181.json"
TRAIL_VERIFY_FILE = "apex_node_maintenance_package_audit_trail_verify_v1_178.json"
RELEASE_MANIFEST_FILE = "apex_node_maintenance_package_release_manifest_v1_185.json"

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


def build_package_release_manifest():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    base_v = load_json_safe(BASELINE_VERIFY_FILE)
    close_v = load_json_safe(CLOSURE_VERIFY_FILE)
    trail_v = load_json_safe(TRAIL_VERIFY_FILE)

    reasons = []
    if base_v is None:
        reasons.append(f"MISSING_OR_INVALID:{BASELINE_VERIFY_FILE}")
    elif str(base_v.get("gate_result", "")) != "PASS":
        reasons.append(f"BASELINE_VERIFY_NOT_PASS({base_v.get('status', 'UNKNOWN')})")

    if close_v is None:
        reasons.append(f"MISSING_OR_INVALID:{CLOSURE_VERIFY_FILE}")
    elif str(close_v.get("gate_result", "")) != "PASS":
        reasons.append(f"CLOSURE_VERIFY_NOT_PASS({close_v.get('status', 'UNKNOWN')})")

    if trail_v is None:
        reasons.append(f"MISSING_OR_INVALID:{TRAIL_VERIFY_FILE}")
    elif str(trail_v.get("gate_result", "")) != "PASS":
        reasons.append(f"TRAIL_VERIFY_NOT_PASS({trail_v.get('status', 'UNKNOWN')})")

    gate_result = "PASS" if len(reasons) == 0 else "FAIL"
    manifest_status = (
        "MAINTENANCE_PACKAGE_RELEASE_MANIFEST_READY_HIGH_ASSURANCE"
        if gate_result == "PASS"
        else "MAINTENANCE_PACKAGE_RELEASE_MANIFEST_BLOCKED_FAIL_SAFE"
    )
    manifest_id = "apex-node-maintenance-pkg-manifest-v1.157-v1.185"
    manifest_digest = sho556_digest(
        f"MAINT_PKG_RELEASE_MANIFEST:{manifest_id}:{gate_result}:{manifest_status}:{len(reasons)}:{now_str}"
    )

    short_guide = {
        "run_command": "python3 apex_node_core_sho556_maintenance_package_release_manifest_v1_185.py",
        "check_result": "Look for Gate Result : PASS and Manifest Status : MAINTENANCE_PACKAGE_RELEASE_MANIFEST_READY_HIGH_ASSURANCE",
        "on_fail": "Check reasons list, re-run v1.178 -> v1.184, then re-run v1.185.",
    }

    manifest_doc = {
        "manifested_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "manifest_id": manifest_id,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "gate_result": gate_result,
        "status": manifest_status,
        "steps_passed": str(base_v.get("steps_passed", "10/10")) if base_v else "0/10",
        "artifacts_ok": str(base_v.get("artifacts_ok", "7/7")) if base_v else "0/7",
        "reason_count": len(reasons),
        "reasons": reasons,
        "short_guide": short_guide,
        "sho556_maintenance_package_release_manifest_digest": manifest_digest,
    }

    with open(RELEASE_MANIFEST_FILE, "w", encoding="utf-8") as mf:
        json.dump(manifest_doc, mf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 MAINTENANCE PACKAGE RELEASE MANIFEST ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Gate Result     : {green_text(gate_result) if gate_result == 'PASS' else red_text(gate_result)}")
    print(f"  Manifest Status : {green_text(manifest_status) if gate_result == 'PASS' else red_text(manifest_status)}")
    print(f"  Manifest ID     : {manifest_id}")
    print(f"  Steps Passed    : {manifest_doc['steps_passed']}")
    print(f"  Artifacts OK    : {manifest_doc['artifacts_ok']}")
    print(f"  Manifest Saved  : {RELEASE_MANIFEST_FILE}")
    print("=" * 78)

    if gate_result == "FAIL":
        err = f"[ERROR] Maintenance package release manifest blocked -> {reasons}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log(
            "INFO",
            f"Maintenance package release manifest ready ({manifest_id}, {manifest_doc['artifacts_ok']}) -> {RELEASE_MANIFEST_FILE}",
        )


if __name__ == "__main__":
    build_package_release_manifest()
