import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.169.0-sho556-maintenance-package-drift-guard"
LOG_FILE = "apex_node_core.log"
RELEASE_VERIFY_FILE = "apex_node_maintenance_package_release_verify_v1_168.json"
LOCK_VERIFY_FILE = "apex_node_maintenance_package_lock_verify_v1_166.json"
PACKAGE_LOCK_FILE = "apex_node_maintenance_package_lock_v1_165.json"
DRIFT_GUARD_FILE = "apex_node_maintenance_package_drift_guard_v1_169.json"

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


def guard_package_drift():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    rel_v = load_json_safe(RELEASE_VERIFY_FILE)
    lock_v = load_json_safe(LOCK_VERIFY_FILE)
    lock_d = load_json_safe(PACKAGE_LOCK_FILE)

    drift_reasons = []
    checked_count = 0
    matched_count = 0

    if rel_v is None:
        drift_reasons.append(f"MISSING_OR_INVALID:{RELEASE_VERIFY_FILE}")
    elif str(rel_v.get("gate_result", "")) != "PASS":
        drift_reasons.append(f"RELEASE_VERIFY_NOT_PASS({rel_v.get('status', 'UNKNOWN')})")

    if lock_v is None:
        drift_reasons.append(f"MISSING_OR_INVALID:{LOCK_VERIFY_FILE}")
    elif str(lock_v.get("gate_result", "")) != "PASS":
        drift_reasons.append(f"LOCK_VERIFY_NOT_PASS({lock_v.get('status', 'UNKNOWN')})")

    if lock_d is None:
        drift_reasons.append(f"MISSING_OR_INVALID:{PACKAGE_LOCK_FILE}")
    else:
        hashes_obj = lock_d.get("locked_hashes", {})
        if isinstance(hashes_obj, dict) and len(hashes_obj) > 0:
            for path, expected_hash in hashes_obj.items():
                checked_count += 1
                cur_hash = file_sha256_safe(path)
                if cur_hash is None:
                    drift_reasons.append(f"MISSING_LOCKED_ARTIFACT:{path}")
                elif not expected_hash or cur_hash != expected_hash:
                    drift_reasons.append(f"ARTIFACT_DRIFTED:{path}")
                else:
                    matched_count += 1
        else:
            drift_reasons.append("NO_LOCKED_HASHES_IN_LOCKFILE")

    has_drift = len(drift_reasons) > 0
    gate_result = "FAIL" if has_drift else "PASS"
    guard_status = (
        "MAINTENANCE_PACKAGE_DRIFT_DETECTED_FAIL_SAFE"
        if has_drift
        else "MAINTENANCE_PACKAGE_NO_DRIFT_HIGH_ASSURANCE"
    )
    guard_digest = sho556_digest(
        f"MAINT_PKG_DRIFT_GUARD:{gate_result}:{guard_status}:{matched_count}/{checked_count}:{len(drift_reasons)}:{now_str}"
    )

    short_guide = {
        "run_command": "python3 apex_node_core_sho556_maintenance_package_drift_guard_v1_169.py",
        "check_result": "Look for Gate Result : PASS and Guard Status : MAINTENANCE_PACKAGE_NO_DRIFT_HIGH_ASSURANCE",
        "on_fail": "Inspect drift_reasons, restore/re-run affected step, re-lock (v1.165 -> v1.168), then run v1.169.",
    }

    guard_doc = {
        "guarded_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "gate_result": gate_result,
        "status": guard_status,
        "artifacts_matched": f"{matched_count}/{checked_count}",
        "drift_count": len(drift_reasons),
        "drift_reasons": drift_reasons,
        "short_guide": short_guide,
        "sho556_maintenance_package_drift_guard_digest": guard_digest,
    }

    with open(DRIFT_GUARD_FILE, "w", encoding="utf-8") as gf:
        json.dump(guard_doc, gf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 MAINTENANCE PACKAGE DRIFT GUARD ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Gate Result     : {green_text(gate_result) if gate_result == 'PASS' else red_text(gate_result)}")
    print(f"  Guard Status    : {red_text(guard_status) if has_drift else green_text(guard_status)}")
    print(f"  Artifacts OK    : {matched_count}/{checked_count}")
    print(f"  Drift Count     : {len(drift_reasons)}")
    print(f"  Guard Saved     : {DRIFT_GUARD_FILE}")
    print("=" * 78)

    if has_drift:
        err = f"[ERROR] Maintenance package drift detected -> {drift_reasons}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log(
            "INFO",
            f"Maintenance package drift guard clean ({matched_count}/{checked_count} matched) -> {DRIFT_GUARD_FILE}",
        )


if __name__ == "__main__":
    guard_package_drift()
