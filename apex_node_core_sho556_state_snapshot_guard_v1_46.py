import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.46.0-sho556-state-snapshot-guard"
LOG_FILE = "apex_node_core.log"
SNAPSHOT_FILE = "apex_node_snapshot_v1_46.json"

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


def create_state_snapshot():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    state_files = [
        "apex_node_cluster_v1_36.json",
        "apex_node_metering_v1_37.json",
        "apex_node_dispatch_v1_39.json",
        "apex_node_failover_v1_42.json",
        "apex_node_heartbeat_v1_43.json",
        "apex_node_compliance_v1_45.json",
    ]

    captured = {}
    missing_files = []
    corrupt_files = []
    chain_material = [SERVER_NAME, MODULE_VERSION, now_str]

    for path in state_files:
        if not os.path.isfile(path):
            missing_files.append(path)
            captured[path] = {"present": False, "valid_json": False, "data": None}
            continue

        try:
            with open(path, "r", encoding="utf-8") as f:
                raw_text = f.read()
            parsed = json.loads(raw_text)
            file_hash = sho556_digest(f"{path}:{raw_text}")
            captured[path] = {
                "present": True,
                "valid_json": True,
                "bytes": len(raw_text.encode("utf-8")),
                "sho556_file_digest": file_hash,
                "data": parsed,
            }
            chain_material.append(f"{path}:{file_hash}")
        except Exception as exc:
            corrupt_files.append({"file": path, "error": str(exc)})
            captured[path] = {"present": True, "valid_json": False, "error": str(exc), "data": None}

    master_proof = sho556_digest("|".join(chain_material))
    has_issues = bool(missing_files or corrupt_files)
    snap_status = "DEGRADED_SNAPSHOT" if has_issues else "VERIFIED_SNAPSHOT"

    snapshot_payload = {
        "created_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "snapshot_status": snap_status,
        "files_checked": len(state_files),
        "missing_files": missing_files,
        "corrupt_files": corrupt_files,
        "sho556_master_proof": master_proof,
        "states": captured,
    }

    with open(SNAPSHOT_FILE, "w", encoding="utf-8") as sf:
        json.dump(snapshot_payload, sf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 STATE SNAPSHOT & INTEGRITY GUARD ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Snapshot Status : {red_text(snap_status) if has_issues else green_text(snap_status)}")
    print(f"  State Files     : {len(state_files) - len(missing_files) - len(corrupt_files)}/{len(state_files)} healthy")
    print(f"  SHO-556 Proof   : {master_proof[:44]}...")
    print(f"  Snapshot Saved  : {SNAPSHOT_FILE}")
    print("=" * 78)

    for mf in missing_files:
        err = f"[ERROR] State file missing during snapshot: {mf}"
        print(red_text(err))
        write_log("ERROR", err)

    for cf in corrupt_files:
        err = f"[ERROR] Corrupt JSON state file '{cf['file']}': {cf['error']}"
        print(red_text(err))
        write_log("ERROR", err)

    if not has_issues:
        write_log("INFO", f"Verified state snapshot saved -> {SNAPSHOT_FILE} ({len(state_files)}/{len(state_files)} healthy)")


if __name__ == "__main__":
    create_state_snapshot()
