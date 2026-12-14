import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.149.0-sho556-maintenance-ledger-verifier"
LOG_FILE = "apex_node_core.log"
LEDGER_FILE = "apex_node_maintenance_ledger_v1_148.jsonl"
LEDGER_VERIFY_FILE = "apex_node_maintenance_ledger_verify_v1_149.json"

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


def is_valid_hex_digest(val):
    return isinstance(val, str) and len(val) >= 32 and all(c in "0123456789abcdef" for c in val)


def verify_maintenance_ledger():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    if not os.path.isfile(LEDGER_FILE):
        err = (
            f"[ERROR] Maintenance ledger '{LEDGER_FILE}' not found. "
            f"Run v1.148 first."
        )
        print(red_text(err))
        write_log("ERROR", err)
        return

    entries = []
    malformed_lines = 0
    with open(LEDGER_FILE, "r", encoding="utf-8") as lf:
        for line_no, raw_line in enumerate(lf, start=1):
            s = raw_line.strip()
            if not s:
                continue
            try:
                obj = json.loads(s)
                if isinstance(obj, dict):
                    entries.append((line_no, obj))
                else:
                    malformed_lines += 1
            except Exception:
                malformed_lines += 1

    issues = []
    if malformed_lines > 0:
        issues.append(f"MALFORMED_LEDGER_LINES:{malformed_lines}")
    if len(entries) == 0:
        issues.append("EMPTY_MAINTENANCE_LEDGER")

    expected_prev_hash = "GENESIS_MAINTENANCE_LEDGER"
    expected_index = 1
    intact_entries = 0
    latest_chain_head = ""

    for line_no, entry in entries:
        idx = entry.get("index")
        prev_h = str(entry.get("prev_entry_hash", ""))
        e_hash = str(entry.get("entry_hash", ""))
        e_status = str(entry.get("status", ""))
        c_status = str(entry.get("cycle_verify_status", ""))
        steps_v = str(entry.get("steps_verified", ""))
        chain_head = str(entry.get("verified_chain_head", ""))
        rec_at = str(entry.get("recorded_at", ""))

        entry_ok = True
        if idx != expected_index:
            issues.append(f"INDEX_MISMATCH_AT_LINE_{line_no}:expected={expected_index},got={idx}")
            entry_ok = False
        if prev_h != expected_prev_hash:
            issues.append(f"PREV_HASH_BROKEN_AT_ENTRY_{idx}")
            entry_ok = False
        if not is_valid_hex_digest(e_hash):
            issues.append(f"INVALID_ENTRY_HASH_AT_ENTRY_{idx}")
            entry_ok = False

        if entry_ok:
            intact_entries += 1
            expected_prev_hash = e_hash
            expected_index += 1
            if chain_head:
                latest_chain_head = chain_head
        else:
            # Keep advancing expected index so subsequent entries are checked cleanly
            if isinstance(idx, int) and idx >= expected_index:
                expected_index = idx + 1
            if is_valid_hex_digest(e_hash):
                expected_prev_hash = e_hash

    has_alert = len(issues) > 0
    verify_status = (
        "MAINTENANCE_LEDGER_VERIFICATION_FAILED"
        if has_alert
        else "MAINTENANCE_LEDGER_VERIFIED_HIGH_ASSURANCE"
    )
    verify_proof = sho556_digest(
        f"MAINT_LEDGER_VERIFY:{verify_status}:{latest_chain_head}:{intact_entries}/{len(entries)}:{expected_prev_hash}:{now_str}"
    )

    report = {
        "verified_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "ledger_source": LEDGER_FILE,
        "status": verify_status,
        "entries_verified": f"{intact_entries}/{len(entries)}",
        "latest_entry_hash": expected_prev_hash,
        "verified_chain_head": latest_chain_head,
        "issue_count": len(issues),
        "issues": issues,
        "sho556_maintenance_ledger_verify_proof": verify_proof,
    }

    with open(LEDGER_VERIFY_FILE, "w", encoding="utf-8") as rf:
        json.dump(report, rf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 MAINTENANCE LEDGER VERIFIER ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Verify Status    : {red_text(verify_status) if has_alert else green_text(verify_status)}")
    print(f"  Entries Verified : {intact_entries}/{len(entries)}")
    print(f"  SHO-556 Proof    : {verify_proof[:44]}...")
    print(f"  Report Saved     : {LEDGER_VERIFY_FILE}")
    print("=" * 78)

    if has_alert:
        err = f"[ERROR] Maintenance ledger verification failed -> {issues}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log(
            "INFO",
            f"Maintenance ledger verified ({intact_entries}/{len(entries)} entries intact) -> {LEDGER_VERIFY_FILE}",
        )


if __name__ == "__main__":
    verify_maintenance_ledger()
