import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.142.0-sho556-maintenance-snapshot-verifier"
LOG_FILE = "apex_node_core.log"
SNAPSHOT_ARCHIVE_FILE = "apex_node_maintenance_snapshot_v1_141.json"
SNAPSHOT_VERIFY_FILE = "apex_node_maintenance_snapshot_verify_v1_142.json"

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


def file_sha256_and_size(path):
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


def verify_maintenance_snapshot():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    snap = load_json_safe(SNAPSHOT_ARCHIVE_FILE)
    if snap is None:
        err = (
            f"[ERROR] Snapshot archive '{SNAPSHOT_ARCHIVE_FILE}' missing or invalid. "
            f"Run v1.141 first."
        )
        print(red_text(err))
        write_log("ERROR", err)
        return

    snap_status = str(snap.get("status", ""))
    chain_head = str(snap.get("verified_chain_head", ""))
    snap_digest = str(snap.get("sho556_maintenance_snapshot_digest", ""))
    archived_files = snap.get("archived_files", {}) if isinstance(snap.get("archived_files"), dict) else {}

    issues = []
    if snap_status != "MAINTENANCE_SNAPSHOT_ARCHIVED_HIGH_ASSURANCE":
        issues.append(f"SNAPSHOT_NOT_HIGH_ASSURANCE({snap_status or 'UNKNOWN'})")
    if not is_valid_hex_digest(chain_head):
        issues.append("INVALID_VERIFIED_CHAIN_HEAD")
    if not is_valid_hex_digest(snap_digest):
        issues.append("INVALID_SNAPSHOT_DIGEST")
    if len(archived_files) == 0:
        issues.append("NO_ARCHIVED_FILES_FOUND")

    verified_count = 0
    for path, expected in archived_files.items():
        if not isinstance(expected, dict):
            issues.append(f"MALFORMED_ARCHIVED_ENTRY:{path}")
            continue
        cur = file_sha256_and_size(path)
        if cur is None:
            issues.append(f"MISSING_ARCHIVED_FILE:{path}")
            continue
        if (
            cur.get("sha256") != expected.get("sha256")
            or cur.get("size") != expected.get("size")
        ):
            issues.append(f"SNAPSHOT_FILE_MISMATCH:{path}")
        else:
            verified_count += 1

    has_alert = len(issues) > 0
    verify_status = (
        "MAINTENANCE_SNAPSHOT_VERIFICATION_FAILED"
        if has_alert
        else "MAINTENANCE_SNAPSHOT_VERIFIED_HIGH_ASSURANCE"
    )
    verify_proof = sho556_digest(
        f"MAINT_SNAP_VERIFY:{verify_status}:{chain_head}:{verified_count}/{len(archived_files)}:{snap_digest}:{now_str}"
    )

    report = {
        "verified_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "snapshot_source": SNAPSHOT_ARCHIVE_FILE,
        "status": verify_status,
        "files_verified": f"{verified_count}/{len(archived_files)}",
        "issue_count": len(issues),
        "issues": issues,
        "verified_chain_head": chain_head,
        "sho556_maintenance_snapshot_verify_proof": verify_proof,
    }

    with open(SNAPSHOT_VERIFY_FILE, "w", encoding="utf-8") as rf:
        json.dump(report, rf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 MAINTENANCE SNAPSHOT VERIFIER ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Verify Status   : {red_text(verify_status) if has_alert else green_text(verify_status)}")
    print(f"  Files Verified  : {verified_count}/{len(archived_files)}")
    print(f"  SHO-556 Proof   : {verify_proof[:44]}...")
    print(f"  Report Saved    : {SNAPSHOT_VERIFY_FILE}")
    print("=" * 78)

    if has_alert:
        err = f"[ERROR] Maintenance snapshot verification failed -> {issues}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log(
            "INFO",
            f"Maintenance snapshot verified ({verified_count}/{len(archived_files)} files intact) -> {SNAPSHOT_VERIFY_FILE}",
        )


if __name__ == "__main__":
    verify_maintenance_snapshot()
