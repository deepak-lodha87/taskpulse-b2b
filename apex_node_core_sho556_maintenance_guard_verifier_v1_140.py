import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.140.0-sho556-maintenance-guard-verifier"
LOG_FILE = "apex_node_core.log"
MAINTENANCE_STATE_FILE = "apex_node_stable_state_maintenance_v1_139.json"
MAINTENANCE_VERIFY_FILE = "apex_node_maintenance_guard_verify_v1_140.json"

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
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")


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


def file_fingerprint(path):
    if not os.path.isfile(path):
        return None
    h = hashlib.sha256()
    size = 0
    with open(path, "rb") as f:
        while True:
            chunk = f.read(65536)
            if not chunk:
                break
            size += len(chunk)
            h.update(chunk)
    return {"path": path, "size": size, "sha256": h.hexdigest()}


def is_valid_hex_digest(val):
    return isinstance(val, str) and len(val) >= 32 and all(c in "0123456789abcdef" for c in val)


def verify_maintenance_guard():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    maint = load_json_safe(MAINTENANCE_STATE_FILE)
    if maint is None:
        err = (
            f"[ERROR] Maintenance state file '{MAINTENANCE_STATE_FILE}' missing or invalid. "
            f"Run v1.139 first."
        )
        print(red_text(err))
        write_log("ERROR", err)
        return

    maint_status = str(maint.get("status", ""))
    maint_mode = str(maint.get("maintenance_mode", ""))
    drift_count = maint.get("drift_count", -1)
    drift_issues = maint.get("drift_issues", []) if isinstance(maint.get("drift_issues"), list) else []
    chain_head = str(maint.get("verified_chain_head", ""))
    maint_digest = str(maint.get("sho556_maintenance_digest", ""))
    tracked_fps = maint.get("tracked_fingerprints", {}) if isinstance(maint.get("tracked_fingerprints"), dict) else {}

    issues = []
    if maint_status != "STABLE_STATE_MAINTENANCE_ACTIVE":
        issues.append(f"MAINTENANCE_NOT_ACTIVE({maint_status or 'UNKNOWN'})")
    if maint_mode != "STABLE_STATE_MAINTENANCE":
        issues.append(f"INVALID_MAINTENANCE_MODE({maint_mode or 'UNKNOWN'})")
    if drift_count != 0 or len(drift_issues) > 0:
        issues.append(f"RECORDED_DRIFT_PRESENT({drift_count})")
    if not is_valid_hex_digest(chain_head):
        issues.append("INVALID_VERIFIED_CHAIN_HEAD")
    if not is_valid_hex_digest(maint_digest):
        issues.append("INVALID_MAINTENANCE_DIGEST")
    if len(tracked_fps) == 0:
        issues.append("NO_TRACKED_FINGERPRINTS")

    verified_artifacts = 0
    for path, expected_fp in tracked_fps.items():
        if not isinstance(expected_fp, dict):
            issues.append(f"MALFORMED_FINGERPRINT_ENTRY:{path}")
            continue
        cur_fp = file_fingerprint(path)
        if cur_fp is None:
            issues.append(f"MISSING_ARTIFACT:{path}")
            continue
        if (
            cur_fp.get("sha256") != expected_fp.get("sha256")
            or cur_fp.get("size") != expected_fp.get("size")
        ):
            issues.append(f"FINGERPRINT_MISMATCH:{path}")
        else:
            verified_artifacts += 1

    has_alert = len(issues) > 0
    verify_status = (
        "MAINTENANCE_GUARD_VERIFICATION_FAILED"
        if has_alert
        else "MAINTENANCE_GUARD_VERIFIED_HIGH_ASSURANCE"
    )
    verify_proof = sho556_digest(
        f"MAINT_VERIFY:{verify_status}:{chain_head}:{verified_artifacts}/{len(tracked_fps)}:{maint_digest}:{now_str}"
    )

    report = {
        "verified_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "maintenance_source": MAINTENANCE_STATE_FILE,
        "status": verify_status,
        "artifacts_verified": f"{verified_artifacts}/{len(tracked_fps)}",
        "issue_count": len(issues),
        "issues": issues,
        "verified_chain_head": chain_head,
        "sho556_maintenance_guard_verify_proof": verify_proof,
    }

    with open(MAINTENANCE_VERIFY_FILE, "w", encoding="utf-8") as rf:
        json.dump(report, rf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 MAINTENANCE GUARD VERIFIER ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Verify Status      : {red_text(verify_status) if has_alert else green_text(verify_status)}")
    print(f"  Artifacts Verified : {verified_artifacts}/{len(tracked_fps)}")
    print(f"  SHO-556 Proof      : {verify_proof[:44]}...")
    print(f"  Report Saved       : {MAINTENANCE_VERIFY_FILE}")
    print("=" * 78)

    if has_alert:
        err = f"[ERROR] Maintenance guard verification failed -> {issues}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log(
            "INFO",
            f"Maintenance guard verified ({verified_artifacts}/{len(tracked_fps)} artifacts intact) -> {MAINTENANCE_VERIFY_FILE}",
        )


if __name__ == "__main__":
    verify_maintenance_guard()
