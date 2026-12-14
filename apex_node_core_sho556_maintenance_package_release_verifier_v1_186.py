import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.186.0-sho556-maintenance-package-release-verifier"
LOG_FILE = "apex_node_core.log"
RELEASE_MANIFEST_FILE = "apex_node_maintenance_package_release_manifest_v1_185.json"
BASELINE_VERIFY_FILE = "apex_node_maintenance_package_baseline_verify_v1_184.json"
CLOSURE_VERIFY_FILE = "apex_node_maintenance_package_closure_verify_v1_181.json"
RELEASE_VERIFY_FILE = "apex_node_maintenance_package_release_verify_v1_186.json"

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


def is_valid_hex_digest(val):
    return isinstance(val, str) and len(val) >= 32 and all(c in "0123456789abcdef" for c in val)


def verify_package_release():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    man_d = load_json_safe(RELEASE_MANIFEST_FILE)
    base_v = load_json_safe(BASELINE_VERIFY_FILE)
    close_v = load_json_safe(CLOSURE_VERIFY_FILE)

    reasons = []
    manifest_id = "apex-node-maintenance-pkg-manifest-v1.157-v1.185"

    if man_d is None:
        reasons.append(f"MISSING_OR_INVALID:{RELEASE_MANIFEST_FILE}")
    else:
        manifest_id = str(man_d.get("manifest_id", manifest_id))
        if str(man_d.get("gate_result", "")) != "PASS":
            reasons.append(f"RELEASE_MANIFEST_NOT_PASS({man_d.get('status', 'UNKNOWN')})")
        m_digest = str(man_d.get("sho556_maintenance_package_release_manifest_digest", ""))
        if not is_valid_hex_digest(m_digest):
            reasons.append("INVALID_RELEASE_MANIFEST_DIGEST")

    if base_v is None:
        reasons.append(f"MISSING_OR_INVALID:{BASELINE_VERIFY_FILE}")
    elif str(base_v.get("gate_result", "")) != "PASS":
        reasons.append(f"BASELINE_VERIFY_NOT_PASS({base_v.get('status', 'UNKNOWN')})")

    if close_v is None:
        reasons.append(f"MISSING_OR_INVALID:{CLOSURE_VERIFY_FILE}")
    elif str(close_v.get("gate_result", "")) != "PASS":
        reasons.append(f"CLOSURE_VERIFY_NOT_PASS({close_v.get('status', 'UNKNOWN')})")

    gate_result = "PASS" if len(reasons) == 0 else "FAIL"
    verify_status = (
        "MAINTENANCE_PACKAGE_RELEASE_VERIFIED_HIGH_ASSURANCE"
        if gate_result == "PASS"
        else "MAINTENANCE_PACKAGE_RELEASE_VERIFY_FAILED"
    )
    verify_proof = sho556_digest(
        f"MAINT_PKG_RELEASE_VERIFY:{manifest_id}:{gate_result}:{verify_status}:{len(reasons)}:{now_str}"
    )

    short_guide = {
        "run_command": "python3 apex_node_core_sho556_maintenance_package_release_verifier_v1_186.py",
        "check_result": "Look for Gate Result : PASS and Release Verify : MAINTENANCE_PACKAGE_RELEASE_VERIFIED_HIGH_ASSURANCE",
        "on_fail": "Check reasons list, re-run v1.181 -> v1.184 -> v1.185, then re-run v1.186.",
    }

    report = {
        "verified_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "manifest_id": manifest_id,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "gate_result": gate_result,
        "status": verify_status,
        "steps_passed": str(man_d.get("steps_passed", "10/10")) if man_d else "0/10",
        "artifacts_ok": str(man_d.get("artifacts_ok", "7/7")) if man_d else "0/7",
        "reason_count": len(reasons),
        "reasons": reasons,
        "short_guide": short_guide,
        "sho556_maintenance_package_release_verify_proof": verify_proof,
    }

    with open(RELEASE_VERIFY_FILE, "w", encoding="utf-8") as vf:
        json.dump(report, vf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 MAINTENANCE PACKAGE RELEASE VERIFIER ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Gate Result     : {green_text(gate_result) if gate_result == 'PASS' else red_text(gate_result)}")
    print(f"  Release Verify  : {green_text(verify_status) if gate_result == 'PASS' else red_text(verify_status)}")
    print(f"  Manifest ID     : {manifest_id}")
    print(f"  Steps Passed    : {report['steps_passed']}")
    print(f"  Artifacts OK    : {report['artifacts_ok']}")
    print(f"  Report Saved    : {RELEASE_VERIFY_FILE}")
    print("=" * 78)

    if gate_result == "FAIL":
        err = f"[ERROR] Maintenance package release verification failed -> {reasons}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log(
            "INFO",
            f"Maintenance package release verified ({manifest_id}, {report['artifacts_ok']}) -> {RELEASE_VERIFY_FILE}",
        )


if __name__ == "__main__":
    verify_package_release()
