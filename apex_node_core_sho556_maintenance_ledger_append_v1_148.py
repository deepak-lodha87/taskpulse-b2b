import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.148.0-sho556-maintenance-ledger-append"
LOG_FILE = "apex_node_core.log"
CYCLE_VERIFY_FILE = "apex_node_maintenance_cycle_verify_v1_147.json"
LEDGER_FILE = "apex_node_maintenance_ledger_v1_148.jsonl"
LEDGER_STATE_FILE = "apex_node_maintenance_ledger_v1_148.json"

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


def read_last_ledger_entry(path):
    if not os.path.isfile(path):
        return None
    last_obj = None
    try:
        with open(path, "r", encoding="utf-8") as f:
            for line in f:
                s = line.strip()
                if s:
                    obj = json.loads(s)
                    if isinstance(obj, dict):
                        last_obj = obj
        return last_obj
    except Exception:
        return None


def append_maintenance_ledger():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    cver = load_json_safe(CYCLE_VERIFY_FILE)
    if cver is None:
        err = (
            f"[ERROR] Cycle verification report '{CYCLE_VERIFY_FILE}' missing or invalid. "
            f"Run v1.147 first."
        )
        print(red_text(err))
        write_log("ERROR", err)
        return

    verify_status = str(cver.get("status", ""))
    steps_verified = str(cver.get("steps_verified", "0/7"))
    chain_head = str(cver.get("verified_chain_head", ""))
    verify_proof = str(cver.get("sho556_maintenance_cycle_verify_proof", ""))
    issues = cver.get("issues", []) if isinstance(cver.get("issues"), list) else []

    prev_entry = read_last_ledger_entry(LEDGER_FILE)
    prev_index = int(prev_entry.get("index", 0)) if isinstance(prev_entry, dict) else 0
    prev_hash = str(prev_entry.get("entry_hash", "GENESIS_MAINTENANCE_LEDGER")) if isinstance(prev_entry, dict) else "GENESIS_MAINTENANCE_LEDGER"
    new_index = prev_index + 1

    has_alert = (verify_status != "MAINTENANCE_CYCLE_VERIFIED_HIGH_ASSURANCE") or (len(issues) > 0)
    entry_status = (
        "MAINTENANCE_LEDGER_RECORDED_WITH_ALERTS"
        if has_alert
        else "MAINTENANCE_LEDGER_APPENDED_HIGH_ASSURANCE"
    )

    entry_hash = sho556_digest(
        f"LEDGER:{new_index}:{prev_hash}:{entry_status}:{verify_status}:{steps_verified}:{chain_head}:{verify_proof}:{now_str}"
    )

    entry = {
        "index": new_index,
        "recorded_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "status": entry_status,
        "cycle_verify_status": verify_status,
        "steps_verified": steps_verified,
        "verified_chain_head": chain_head,
        "issue_count": len(issues),
        "issues": issues,
        "prev_entry_hash": prev_hash,
        "entry_hash": entry_hash,
    }

    with open(LEDGER_FILE, "a", encoding="utf-8") as lf:
        lf.write(json.dumps(entry, ensure_ascii=False) + "\n")

    state_doc = {
        "updated_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "ledger_file": LEDGER_FILE,
        "total_entries": new_index,
        "latest_status": entry_status,
        "verified_chain_head": chain_head,
        "latest_entry_hash": entry_hash,
    }
    with open(LEDGER_STATE_FILE, "w", encoding="utf-8") as sf:
        json.dump(state_doc, sf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 MAINTENANCE LEDGER APPEND ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Ledger Status   : {red_text(entry_status) if has_alert else green_text(entry_status)}")
    print(f"  Entry Index     : #{new_index}")
    print(f"  Entry Hash      : {entry_hash[:44]}...")
    print(f"  Ledger File     : {LEDGER_FILE}")
    print(f"  State Saved     : {LEDGER_STATE_FILE}")
    print("=" * 78)

    if has_alert:
        err = f"[ERROR] Maintenance ledger recorded with alerts -> {issues}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log(
            "INFO",
            f"Maintenance ledger entry #{new_index} appended -> {LEDGER_FILE}",
        )


if __name__ == "__main__":
    append_maintenance_ledger()
