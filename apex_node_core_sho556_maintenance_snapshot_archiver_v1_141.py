import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.141.0-sho556-maintenance-snapshot-archiver"
LOG_FILE = "apex_node_core.log"
MAINTENANCE_STATE_FILE = "apex_node_stable_state_maintenance_v1_139.json"
MAINTENANCE_VERIFY_FILE = "apex_node_maintenance_guard_verify_v1_140.json"
SNAPSHOT_ARCHIVE_FILE = "apex_node_maintenance_snapshot_v1_141.json"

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


def archive_maintenance_snapshot():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    maint = load_json_safe(MAINTENANCE_STATE_FILE)
    verify = load_json_safe(MAINTENANCE_VERIFY_FILE)

    if maint is None or verify is None:
        err = (
            f"[ERROR] Missing required inputs ('{MAINTENANCE_STATE_FILE}', '{MAINTENANCE_VERIFY_FILE}'). "
            f"Run v1.139 and v1.140 first."
        )
        print(red_text(err))
        write_log("ERROR", err)
        return

    maint_status = str(maint.get("status", ""))
    verify_status = str(verify.get("status", ""))
    chain_head = str(verify.get("verified_chain_head") or maint.get("verified_chain_head") or "")
    maint_digest = str(maint.get("sho556_maintenance_digest", ""))
    verify_proof = str(verify.get("sho556_maintenance_guard_verify_proof", ""))
    tracked_fps = maint.get("tracked_fingerprints", {}) if isinstance(maint.get("tracked_fingerprints"), dict) else {}

    issues = []
    if maint_status != "STABLE_STATE_MAINTENANCE_ACTIVE":
        issues.append(f"MAINTENANCE_NOT_ACTIVE({maint_status or 'UNKNOWN'})")
    if verify_status != "MAINTENANCE_GUARD_VERIFIED_HIGH_ASSURANCE":
        issues.append(f"MAINTENANCE_VERIFY_NOT_PASSED({verify_status or 'UNKNOWN'})")
    if not chain_head:
        issues.append("MISSING_VERIFIED_CHAIN_HEAD")

    bundle_files = [MAINTENANCE_STATE_FILE, MAINTENANCE_VERIFY_FILE] + [
        p for p in tracked_fps.keys() if isinstance(p, str) and p not in (MAINTENANCE_STATE_FILE, MAINTENANCE_VERIFY_FILE)
    ]

    archived_entries = {}
    for path in bundle_files:
        info = file_sha256_and_size(path)
        if info is None:
            issues.append(f"MISSING_BUNDLE_FILE:{path}")
        else:
            archived_entries[path] = info

    has_alert = len(issues) > 0
    archive_status = (
        "MAINTENANCE_SNAPSHOT_DEGRADED"
        if has_alert
        else "MAINTENANCE_SNAPSHOT_ARCHIVED_HIGH_ASSURANCE"
    )
    snapshot_digest = sho556_digest(
        f"MAINT_SNAPSHOT:{archive_status}:{chain_head}:{maint_digest}:{verify_proof}:{len(archived_entries)}:{now_str}"
    )

    snapshot_doc = {
        "archived_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "status": archive_status,
        "verified_chain_head": chain_head,
        "archived_count": len(archived_entries),
        "issue_count": len(issues),
        "issues": issues,
        "source_maintenance_digest": maint_digest,
        "source_maintenance_verify_proof": verify_proof,
        "archived_files": archived_entries,
        "sho556_maintenance_snapshot_digest": snapshot_digest,
    }

    with open(SNAPSHOT_ARCHIVE_FILE, "w", encoding="utf-8") as sf:
        json.dump(snapshot_doc, sf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 MAINTENANCE SNAPSHOT ARCHIVER ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Archive Status   : {red_text(archive_status) if has_alert else green_text(archive_status)}")
    print(f"  Archived Files   : {len(archived_entries)}")
    print(f"  SHO-556 Digest   : {snapshot_digest[:44]}...")
    print(f"  Snapshot Saved   : {SNAPSHOT_ARCHIVE_FILE}")
    print("=" * 78)

    if has_alert:
        err = f"[ERROR] Maintenance snapshot archived with issues -> {issues}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log(
            "INFO",
            f"Maintenance snapshot archived ({len(archived_entries)} files) -> {SNAPSHOT_ARCHIVE_FILE}",
        )


if __name__ == "__main__":
    archive_maintenance_snapshot()
