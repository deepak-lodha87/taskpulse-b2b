import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.90.0-sho556-maintenance-ledger-append"
LOG_FILE = "apex_node_core.log"
LEDGER_FILE = "apex_node_maintenance_ledger_v1_90.json"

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


def append_maintenance_ledger():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    cy = load_json_safe("apex_node_maintenance_cycle_v1_88.json")
    cv = load_json_safe("apex_node_cycle_verify_v1_89.json")

    missing = []
    if cy is None:
        missing.append("apex_node_maintenance_cycle_v1_88.json")
    if cv is None:
        missing.append("apex_node_cycle_verify_v1_89.json")

    cycle_ok = bool(cy and cy.get("cycle_status") == "MAINTENANCE_CYCLE_HEALTHY_HIGH_ASSURANCE")
    verify_ok = bool(cv and cv.get("status") == "CYCLE_VERIFIED_HIGH_ASSURANCE")
    ready = (len(missing) == 0) and cycle_ok and verify_ok

    existing_ledger = load_json_safe(LEDGER_FILE)
    entries = existing_ledger.get("entries", []) if (existing_ledger and isinstance(existing_ledger.get("entries"), list)) else []
    prev_hash = str(existing_ledger.get("ledger_head_digest", "GENESIS_SHO556_MAINTENANCE_LEDGER")) if existing_ledger else "GENESIS_SHO556_MAINTENANCE_LEDGER"

    seq = len(entries) + 1
    chain_head = str(cv.get("verified_chain_head", "")) if cv else ""
    cycle_proof = str(cy.get("sho556_maintenance_cycle_proof", "")) if cy else ""
    verify_proof = str(cv.get("sho556_cycle_verify_proof", "")) if cv else ""

    entry_status = "LEDGER_APPENDED_HIGH_ASSURANCE" if ready else "LEDGER_BLOCKED_VERIFICATION_FAILED"
    entry_digest = sho556_digest(
        f"LEDGER:{seq}:{entry_status}:{prev_hash}:{chain_head}:{cycle_proof}:{verify_proof}:{now_str}"
    )

    new_entry = {
        "sequence": seq,
        "recorded_at": now_str,
        "module_version": MODULE_VERSION,
        "entry_status": entry_status,
        "ready": ready,
        "missing_inputs": missing,
        "prev_ledger_digest": prev_hash,
        "verified_chain_head": chain_head,
        "cycle_proof": cycle_proof,
        "cycle_verify_proof": verify_proof,
        "sho556_entry_digest": entry_digest,
    }

    entries.append(new_entry)
    ledger_head = sho556_digest(f"LEDGER_HEAD:{seq}:{entry_digest}:{now_str}")

    ledger_doc = {
        "updated_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "total_entries": len(entries),
        "ledger_head_digest": ledger_head,
        "entries": entries,
    }

    with open(LEDGER_FILE, "w", encoding="utf-8") as lf:
        json.dump(ledger_doc, lf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 MAINTENANCE LEDGER APPEND ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Entry Status    : {green_text(entry_status) if ready else red_text(entry_status)}")
    print(f"  Sequence #      : {seq} (Total: {len(entries)})")
    print(f"  SHO-556 Digest  : {entry_digest[:44]}...")
    print(f"  Ledger Saved    : {LEDGER_FILE}")
    print("=" * 78)

    if not ready:
        err = f"[ERROR] Maintenance ledger entry #{seq} blocked; missing={missing}, cycle_ok={cycle_ok}, verify_ok={verify_ok}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log("INFO", f"Maintenance ledger entry #{seq} appended -> {LEDGER_FILE}")


if __name__ == "__main__":
    append_maintenance_ledger()
