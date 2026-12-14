import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.70.0-sho556-snapshot-archiver"
LOG_FILE = "apex_node_core.log"
SNAPSHOT_FILE = "apex_node_snapshot_v1_70.json"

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


def archive_snapshot():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    state_files = [
        "apex_node_control_plane_v1_61.json",
        "apex_node_drift_remediation_v1_62.json",
        "apex_node_auto_heal_v1_63.json",
        "apex_node_ledger_attestation_v1_64.json",
        "apex_node_release_bundle_v1_65.json",
        "apex_node_bundle_verify_v1_66.json",
        "apex_node_release_seal_v1_67.json",
        "apex_node_seal_audit_v1_68.json",
        "apex_node_health_pulse_v1_69.json",
    ]

    captured = {}
    missing = []
    errors = []
    chain = [SERVER_NAME, MODULE_VERSION, now_str]

    for path in state_files:
        if not os.path.isfile(path):
            missing.append(path)
            continue
        try:
            with open(path, "r", encoding="utf-8") as sf:
                parsed = json.load(sf)
            raw_txt = json.dumps(parsed, sort_keys=True, ensure_ascii=False)
            dig = sho556_digest(f"{path}:{raw_txt}")
            captured[path] = {
                "sho556_digest": dig,
                "data": parsed,
            }
            chain.append(f"{path}:{dig}")
        except Exception as exc:
            err = f"[ERROR] Snapshot parse failed for '{path}': {exc}"
            errors.append({"file": path, "error": str(exc)})
            print(red_text(err))
            write_log("ERROR", err)

    snap_digest = sho556_digest("|".join(chain))
    has_alert = bool(missing or errors)
    status = "SNAPSHOT_INCOMPLETE_WITH_ALERTS" if has_alert else "SNAPSHOT_ARCHIVED_HIGH_ASSURANCE"

    archive_doc = {
        "archived_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "snapshot_status": status,
        "captured_count": f"{len(captured)}/{len(state_files)}",
        "missing_files": missing,
        "errors": errors,
        "states": captured,
        "sho556_snapshot_digest": snap_digest,
    }

    with open(SNAPSHOT_FILE, "w", encoding="utf-8") as out:
        json.dump(archive_doc, out, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 RUNTIME SNAPSHOT ARCHIVER ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Snapshot Status : {red_text(status) if has_alert else green_text(status)}")
    print(f"  States Captured : {len(captured)}/{len(state_files)}")
    print(f"  SHO-556 Digest  : {snap_digest[:44]}...")
    print(f"  Snapshot Saved  : {SNAPSHOT_FILE}")
    print("=" * 78)

    if has_alert:
        warn = f"[WARN] Snapshot incomplete: missing={missing}, errors={len(errors)}"
        print(red_text(warn))
        write_log("WARN", warn)
    else:
        write_log("INFO", f"Runtime snapshot archived -> {SNAPSHOT_FILE} ({len(captured)}/{len(state_files)} states)")


if __name__ == "__main__":
    archive_snapshot()
