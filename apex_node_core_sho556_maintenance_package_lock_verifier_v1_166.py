import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.166.0-sho556-maintenance-package-lock-verifier"
LOG_FILE = "apex_node_core.log"
PACKAGE_LOCK_FILE = "apex_node_maintenance_package_lock_v1_165.json"
LOCK_VERIFY_FILE = "apex_node_maintenance_package_lock_verify_v1_166.json"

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


def verify_package_lock():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    lock_doc = load_json_safe(PACKAGE_LOCK_FILE)
    reasons = []
    verified_files = 0
    locked_hashes = {}

    if lock_doc is None:
        reasons.append(f"MISSING_OR_INVALID:{PACKAGE_LOCK_FILE}")
    else:
        if str(lock_doc.get("gate_result", "")) != "PASS":
            reasons.append(f"LOCK_NOT_PASS({lock_doc.get('status', 'UNKNOWN')})")
        hashes_obj = lock_doc.get("locked_hashes", {})
        if not isinstance(hashes_obj, dict) or len(hashes_obj) == 0:
            reasons.append("NO_LOCKED_HASHES_FOUND")
        else:
            locked_hashes = hashes_obj
            for path, expected_hash in locked_hashes.items():
                cur_hash = file_sha256_safe(path)
                if cur_hash is None:
                    reasons.append(f"MISSING_LOCKED_FILE:{path}")
                    continue
                if not expected_hash or cur_hash != expected_hash:
                    reasons.append(f"LOCK_HASH_MISMATCH:{path}")
                else:
                    verified_files += 1

    total_locked = len(locked_hashes)
    gate_result = "PASS" if len(reasons) == 0 else "FAIL"
    verify_status = (
        "MAINTENANCE_PACKAGE_LOCK_VERIFIED_HIGH_ASSURANCE"
        if gate_result == "PASS"
        else "MAINTENANCE_PACKAGE_LOCK_VERIFY_FAILED"
    )
    verify_proof = sho556_digest(
        f"MAINT_PKG_LOCK_VERIFY:{gate_result}:{verify_status}:{verified_files}/{total_locked}:{len(reasons)}:{now_str}"
    )

    short_guide = {
        "run_command": "python3 apex_node_core_sho556_maintenance_package_lock_verifier_v1_166.py",
        "check_result": "Look for Gate Result : PASS and apex_node_maintenance_package_lock_verify_v1_166.json",
        "on_fail": "Check reasons list, fix changed/missing file, re-run v1.164 -> v1.165, then re-run v1.166.",
    }

    report = {
        "verified_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "lock_source": PACKAGE_LOCK_FILE,
        "gate_result": gate_result,
        "status": verify_status,
        "files_verified": f"{verified_files}/{total_locked}",
        "reason_count": len(reasons),
        "reasons": reasons,
        "short_guide": short_guide,
        "sho556_maintenance_package_lock_verify_proof": verify_proof,
    }

    with open(LOCK_VERIFY_FILE, "w", encoding="utf-8") as vf:
        json.dump(report, vf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 MAINTENANCE PACKAGE LOCK VERIFIER ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Gate Result     : {green_text(gate_result) if gate_result == 'PASS' else red_text(gate_result)}")
    print(f"  Verify Status   : {green_text(verify_status) if gate_result == 'PASS' else red_text(verify_status)}")
    print(f"  Files Verified  : {verified_files}/{total_locked}")
    print(f"  Reasons Count   : {len(reasons)}")
    print(f"  Report Saved    : {LOCK_VERIFY_FILE}")
    print("=" * 78)

    if gate_result == "FAIL":
        err = f"[ERROR] Maintenance package lock verification failed -> {reasons}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log(
            "INFO",
            f"Maintenance package lock verified ({verified_files}/{total_locked} files intact) -> {LOCK_VERIFY_FILE}",
        )


if __name__ == "__main__":
    verify_package_lock()
