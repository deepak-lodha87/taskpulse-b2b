import os
import sys
import json
import shutil
import tempfile
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.27.0-atomic-state-guard"
LOG_FILE = "apex_node_core.log"
STATE_FILE = "apex_node_state_v1.json"
BACKUP_STATE_FILE = "apex_node_state_v1.json.bak"
GUARD_REPORT_FILE = "apex_node_atomic_guard_v1_27.json"


def write_log(level, message):
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{stamp}] [{SERVER_NAME}] [{MODULE_VERSION}] [{level}] {message}"
    print(line)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def atomic_write_json(target_path, payload):
    abs_target = os.path.abspath(target_path)
    target_dir = os.path.dirname(abs_target) or "."
    os.makedirs(target_dir, exist_ok=True)

    fd, tmp_path = tempfile.mkstemp(prefix=".apex_tmp_", suffix=".json", dir=target_dir)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as tmp_file:
            json.dump(payload, tmp_file, indent=2, ensure_ascii=False)
            tmp_file.flush()
            os.fsync(tmp_file.fileno())
        os.replace(tmp_path, abs_target)
    except Exception:
        if os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass
        raise


def verify_and_guard_state(restore_from_bak=False):
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    if restore_from_bak:
        if not os.path.isfile(BACKUP_STATE_FILE):
            print("=" * 78)
            print(f" {SERVER_NAME.upper()} — ATOMIC STATE GUARD ({MODULE_VERSION}) ")
            print("=" * 78)
            print(f"  Result : Backup file missing ({BACKUP_STATE_FILE})")
            print("=" * 78)
            write_log("WARN", f"Backup restore skipped: {BACKUP_STATE_FILE} missing.")
            return

        with open(BACKUP_STATE_FILE, "r", encoding="utf-8") as bf:
            bak_data = json.load(bf)
        if not isinstance(bak_data, dict):
            write_log("ERROR", f"Backup file {BACKUP_STATE_FILE} is not a valid JSON object.")
            return

        bak_data["restored_from_bak_at"] = now_str
        atomic_write_json(STATE_FILE, bak_data)
        print("=" * 78)
        print(f" {SERVER_NAME.upper()} — ATOMIC STATE GUARD ({MODULE_VERSION}) ")
        print("=" * 78)
        print(f"  Action          : Restored {STATE_FILE} atomically from {BACKUP_STATE_FILE}")
        print("=" * 78)
        write_log("INFO", f"Restored {STATE_FILE} atomically from {BACKUP_STATE_FILE}")
        return

    if not os.path.isfile(STATE_FILE):
        print("=" * 78)
        print(f" {SERVER_NAME.upper()} — ATOMIC STATE GUARD ({MODULE_VERSION}) ")
        print("=" * 78)
        print(f"  State File Missing : {STATE_FILE}")
        print("=" * 78)
        write_log("WARN", f"Atomic guard check skipped: {STATE_FILE} missing.")
        return

    try:
        with open(STATE_FILE, "r", encoding="utf-8") as sf:
            state = json.load(sf)
        if not isinstance(state, dict):
            raise ValueError("Root JSON is not an object")
    except Exception as exc:
        write_log("ERROR", f"Corrupted state JSON detected in {STATE_FILE}: {exc}")
        print("=" * 78)
        print(f" {SERVER_NAME.upper()} — ATOMIC STATE GUARD ({MODULE_VERSION}) ")
        print("=" * 78)
        print(f"  Integrity Check : FAILED ({exc})")
        print(f"  Recovery Hint   : Run with --restore-bak if {BACKUP_STATE_FILE} exists")
        print("=" * 78)
        return

    shutil.copy2(STATE_FILE, BACKUP_STATE_FILE)

    state.setdefault("integrity", {})
    state["integrity"]["atomic_guard_version"] = MODULE_VERSION
    state["integrity"]["last_verified_at"] = now_str
    state["integrity"]["backup_snapshot"] = BACKUP_STATE_FILE

    atomic_write_json(STATE_FILE, state)

    report = {
        "checked_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "isolation_mode": "STANDALONE_CORE",
        "state_file": STATE_FILE,
        "backup_file": BACKUP_STATE_FILE,
        "json_valid": True,
        "atomic_write_verified": True,
    }
    atomic_write_json(GUARD_REPORT_FILE, report)

    print("=" * 78)
    print(f" {SERVER_NAME.upper()} — ATOMIC STATE GUARD ({MODULE_VERSION}) ")
    print("=" * 78)
    print(f"  Server Identity : {SERVER_NAME} (Standalone)")
    print(f"  JSON Integrity  : VALID ({STATE_FILE})")
    print(f"  Backup Snapshot : {BACKUP_STATE_FILE} updated")
    print(f"  Atomic Write    : Verified via temp-file + fsync + os.replace()")
    print(f"  Report Saved To : {GUARD_REPORT_FILE}")
    print("=" * 78)
    write_log("INFO", f"Atomic state guard verified {STATE_FILE} and updated {BACKUP_STATE_FILE}")


def main():
    args = [a.strip().lower() for a in sys.argv[1:]]
    restore_mode = "--restore-bak" in args or "restore" in args
    verify_and_guard_state(restore_from_bak=restore_mode)


if __name__ == "__main__":
    main()
