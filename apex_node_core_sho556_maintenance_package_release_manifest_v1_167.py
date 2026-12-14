import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.167.0-sho556-maintenance-package-release-manifest"
LOG_FILE = "apex_node_core.log"
LOCK_VERIFY_FILE = "apex_node_maintenance_package_lock_verify_v1_166.json"
HEALTH_GATE_FILE = "apex_node_maintenance_package_health_gate_v1_163.json"
PACKAGE_MANIFEST_FILE = "apex_node_maintenance_package_v1_157.json"
PACKAGE_LOCK_FILE = "apex_node_maintenance_package_lock_v1_165.json"
RELEASE_MANIFEST_FILE = "apex_node_maintenance_package_release_v1_167.json"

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

    lock_v = load_json_safe(LOCK_VERIFY_FILE)
    gate_d = load_json_safe(HEALTH_GATE_FILE)
    manifest_d = load_json_safe(PACKAGE_MANIFEST_FILE)
    lock_d = load_json_safe(PACKAGE_LOCK_FILE)

    reasons = []
    if lock_v is None:
        reasons.append(f"MISSING_OR_INVALID:{LOCK_VERIFY_FILE}")
    elif str(lock_v.get("gate_result", "")) != "PASS":
        reasons.append(f"LOCK_VERIFY_NOT_PASS({lock_v.get('status', 'UNKNOWN')})")

    if gate_d is None:
        reasons.append(f"MISSING_OR_INVALID:{HEALTH_GATE_FILE}")
    elif str(gate_d.get("gate_result", "")) != "PASS":
        reasons.append(f"HEALTH_GATE_NOT_PASS({gate_d.get('status', 'UNKNOWN')})")

    if manifest_d is None:
        reasons.append(f"MISSING_OR_INVALID:{PACKAGE_MANIFEST_FILE}")
    if lock_d is None:
        reasons.append(f"MISSING_OR_INVALID:{PACKAGE_LOCK_FILE}")

    gate_result = "PASS" if len(reasons) == 0 else "FAIL"
    release_status = (
        "MAINTENANCE_PACKAGE_RELEASE_READY_HIGH_ASSURANCE"
        if gate_result == "PASS"
        else "MAINTENANCE_PACKAGE_RELEASE_BLOCKED_FAIL_SAFE"
    )
    release_tag = "apex-node-maintenance-pkg-v1.157-v1.167"
    release_digest = sho556_digest(
        f"MAINT_PKG_RELEASE:{release_tag}:{gate_result}:{release_status}:{len(reasons)}:{now_str}"
    )

    short_guide = {
        "run_command": "python3 apex_node_core_sho556_maintenance_package_release_manifest_v1_167.py",
        "check_result": "Look for Gate Result : PASS and apex_node_maintenance_package_release_v1_167.json",
        "on_fail": "Check reasons list, fix failing step, re-run v1.163 -> v1.165 -> v1.166, then re-run v1.167.",
    }

    release_doc = {
        "released_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "release_tag": release_tag,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "gate_result": gate_result,
        "status": release_status,
        "package_dir": str(manifest_d.get("package_dir", "apex_node_maintenance_pkg_v1_157")) if manifest_d else "apex_node_maintenance_pkg_v1_157",
        "files_verified": str(lock_v.get("files_verified", "0/7")) if lock_v else "0/7",
        "reason_count": len(reasons),
        "reasons": reasons,
        "short_guide": short_guide,
        "sho556_maintenance_package_release_digest": release_digest,
    }

    with open(RELEASE_MANIFEST_FILE, "w", encoding="utf-8") as rf:
        json.dump(release_doc, rf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 MAINTENANCE PACKAGE RELEASE MANIFEST ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Gate Result     : {green_text(gate_result) if gate_result == 'PASS' else red_text(gate_result)}")
    print(f"  Release Status  : {green_text(release_status) if gate_result == 'PASS' else red_text(release_status)}")
    print(f"  Release Tag     : {release_tag}")
    print(f"  Files Verified  : {release_doc['files_verified']}")
    print(f"  Release Saved   : {RELEASE_MANIFEST_FILE}")
    print("=" * 78)

    if gate_result == "FAIL":
        err = f"[ERROR] Maintenance package release manifest blocked -> {reasons}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log(
            "INFO",
            f"Maintenance package release ready ({release_tag}, {release_doc['files_verified']}) -> {RELEASE_MANIFEST_FILE}",
        )


if __name__ == "__main__":
    build_package_release_manifest()
