import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.165.0-sho556-maintenance-package-bundle-lock"
LOG_FILE = "apex_node_core.log"
AUDIT_INDEX_FILE = "apex_node_maintenance_package_audit_index_v1_164.json"
PACKAGE_LOCK_FILE = "apex_node_maintenance_package_lock_v1_165.json"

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


def lock_maintenance_package():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    audit = load_json_safe(AUDIT_INDEX_FILE)
    reasons = []
    locked_hashes = {}

    if audit is None:
        reasons.append(f"MISSING_OR_INVALID:{AUDIT_INDEX_FILE}")
    else:
        if str(audit.get("gate_result", "")) != "PASS":
            reasons.append(f"AUDIT_INDEX_NOT_PASS({audit.get('status', 'UNKNOWN')})")
        entries = audit.get("entries", [])
        if not isinstance(entries, list) or len(entries) == 0:
            reasons.append("NO_ENTRIES_IN_AUDIT_INDEX")
        else:
            for item in entries:
                if not isinstance(item, dict):
                    continue
                path = str(item.get("path", ""))
                ver = str(item.get("version", ""))
                ok = bool(item.get("ok", False))
                cur_hash = file_sha256_safe(path)
                if not path or cur_hash is None:
                    reasons.append(f"MISSING_FILE_ON_LOCK:{ver}:{path}")
                    continue
                if not ok:
                    reasons.append(f"ENTRY_NOT_OK:{ver}:{path}({item.get('status', 'UNKNOWN')})")
                locked_hashes[path] = cur_hash

    gate_result = "PASS" if len(reasons) == 0 else "FAIL"
    lock_status = (
        "MAINTENANCE_PACKAGE_LOCKED_HIGH_ASSURANCE"
        if gate_result == "PASS"
        else "MAINTENANCE_PACKAGE_LOCK_REJECTED_FAIL_SAFE"
    )
    lock_digest = sho556_digest(
        f"MAINT_PKG_LOCK:{gate_result}:{lock_status}:{len(locked_hashes)}:{len(reasons)}:{now_str}"
    )

    short_guide = {
        "run_command": "python3 apex_node_core_sho556_maintenance_package_bundle_lock_v1_165.py",
        "check_result": "Look for Gate Result : PASS and apex_node_maintenance_package_lock_v1_165.json",
        "on_fail": "Check reasons list, fix failing artifact, re-run v1.164 audit index, then re-run v1.165.",
    }

    lock_doc = {
        "locked_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "audit_source": AUDIT_INDEX_FILE,
        "gate_result": gate_result,
        "status": lock_status,
        "locked_files_count": len(locked_hashes),
        "reason_count": len(reasons),
        "reasons": reasons,
        "locked_hashes": locked_hashes,
        "short_guide": short_guide,
        "sho556_maintenance_package_lock_digest": lock_digest,
    }

    with open(PACKAGE_LOCK_FILE, "w", encoding="utf-8") as lf:
        json.dump(lock_doc, lf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 MAINTENANCE PACKAGE BUNDLE LOCK ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Gate Result     : {green_text(gate_result) if gate_result == 'PASS' else red_text(gate_result)}")
    print(f"  Lock Status     : {green_text(lock_status) if gate_result == 'PASS' else red_text(lock_status)}")
    print(f"  Locked Files    : {len(locked_hashes)}")
    print(f"  Reasons Count   : {len(reasons)}")
    print(f"  Lock Saved      : {PACKAGE_LOCK_FILE}")
    print("=" * 78)

    if gate_result == "FAIL":
        err = f"[ERROR] Maintenance package lock rejected -> {reasons}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log(
            "INFO",
            f"Maintenance package locked ({len(locked_hashes)} files) -> {PACKAGE_LOCK_FILE}",
        )


if __name__ == "__main__":
    lock_maintenance_package()
