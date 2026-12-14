import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.151.0-sho556-maintenance-ledger-compactor-verifier"
LOG_FILE = "apex_node_core.log"
LEDGER_FILE = "apex_node_maintenance_ledger_v1_148.jsonl"
LEDGER_VERIFY_FILE = "apex_node_maintenance_ledger_verify_v1_149.json"
LEDGER_SUMMARY_FILE = "apex_node_maintenance_ledger_summary_v1_150.json"
SUMMARY_VERIFY_FILE = "apex_node_maintenance_ledger_summary_verify_v1_151.json"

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


def is_valid_hex_digest(val):
    return isinstance(val, str) and len(val) >= 32 and all(c in "0123456789abcdef" for c in val)


def verify_ledger_summary():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    summary = load_json_safe(LEDGER_SUMMARY_FILE)
    lver = load_json_safe(LEDGER_VERIFY_FILE)

    if summary is None or lver is None:
        err = (
            f"[ERROR] Missing required inputs ('{LEDGER_SUMMARY_FILE}', '{LEDGER_VERIFY_FILE}'). "
            f"Run v1.149 and v1.150 first."
        )
        print(red_text(err))
        write_log("ERROR", err)
        return

    actual_entries = 0
    last_entry_hash = ""
    if os.path.isfile(LEDGER_FILE):
        with open(LEDGER_FILE, "r", encoding="utf-8") as lf:
            for raw_line in lf:
                s = raw_line.strip()
                if not s:
                    continue
                try:
                    obj = json.loads(s)
                    if isinstance(obj, dict):
                        actual_entries += 1
                        last_entry_hash = str(obj.get("entry_hash", ""))
                except Exception:
                    pass

    sum_status = str(summary.get("status", ""))
    sum_entries = summary.get("total_ledger_entries", -1)
    sum_head = str(summary.get("verified_chain_head", ""))
    sum_latest_hash = str(summary.get("latest_entry_hash", ""))
    sum_digest = str(summary.get("sho556_maintenance_ledger_summary_digest", ""))

    lver_status = str(lver.get("status", ""))
    lver_head = str(lver.get("verified_chain_head", ""))
    lver_latest_hash = str(lver.get("latest_entry_hash", ""))

    issues = []
    if sum_status != "MAINTENANCE_LEDGER_SUMMARY_READY_HIGH_ASSURANCE":
        issues.append(f"SUMMARY_STATUS_NOT_READY({sum_status or 'UNKNOWN'})")
    if lver_status != "MAINTENANCE_LEDGER_VERIFIED_HIGH_ASSURANCE":
        issues.append(f"LEDGER_VERIFY_NOT_HIGH_ASSURANCE({lver_status or 'UNKNOWN'})")
    if sum_entries != actual_entries or actual_entries <= 0:
        issues.append(f"ENTRY_COUNT_MISMATCH(summary={sum_entries},actual={actual_entries})")
    if not is_valid_hex_digest(sum_head):
        issues.append("INVALID_VERIFIED_CHAIN_HEAD")
    if lver_head and sum_head != lver_head:
        issues.append("CHAIN_HEAD_MISMATCH_WITH_LEDGER_VERIFY")
    if not is_valid_hex_digest(sum_latest_hash):
        issues.append("INVALID_LATEST_ENTRY_HASH")
    if last_entry_hash and sum_latest_hash != last_entry_hash:
        issues.append("LATEST_HASH_MISMATCH_WITH_LEDGER")
    if lver_latest_hash and sum_latest_hash != lver_latest_hash:
        issues.append("LATEST_HASH_MISMATCH_WITH_LEDGER_VERIFY")
    if not is_valid_hex_digest(sum_digest):
        issues.append("INVALID_SUMMARY_DIGEST")

    has_alert = len(issues) > 0
    verify_status = (
        "MAINTENANCE_LEDGER_SUMMARY_VERIFICATION_FAILED"
        if has_alert
        else "MAINTENANCE_LEDGER_SUMMARY_VERIFIED_HIGH_ASSURANCE"
    )
    verify_proof = sho556_digest(
        f"MAINT_LEDGER_SUM_VERIFY:{verify_status}:{sum_head}:{actual_entries}:{sum_latest_hash}:{sum_digest}:{now_str}"
    )

    report = {
        "verified_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "summary_source": LEDGER_SUMMARY_FILE,
        "status": verify_status,
        "total_ledger_entries": actual_entries,
        "verified_chain_head": sum_head,
        "latest_entry_hash": sum_latest_hash,
        "issue_count": len(issues),
        "issues": issues,
        "sho556_maintenance_ledger_summary_verify_proof": verify_proof,
    }

    with open(SUMMARY_VERIFY_FILE, "w", encoding="utf-8") as rf:
        json.dump(report, rf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 MAINTENANCE LEDGER COMPACTOR VERIFIER ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Verify Status   : {red_text(verify_status) if has_alert else green_text(verify_status)}")
    print(f"  Ledger Entries  : {actual_entries}")
    print(f"  Latest Hash     : {sum_latest_hash[:44] if sum_latest_hash else 'N/A'}...")
    print(f"  SHO-556 Proof   : {verify_proof[:44]}...")
    print(f"  Report Saved    : {SUMMARY_VERIFY_FILE}")
    print("=" * 78)

    if has_alert:
        err = f"[ERROR] Maintenance ledger summary verification failed -> {issues}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log(
            "INFO",
            f"Maintenance ledger summary verified ({actual_entries} entries) -> {SUMMARY_VERIFY_FILE}",
        )


if __name__ == "__main__":
    verify_ledger_summary()
