import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.150.0-sho556-maintenance-ledger-compactor"
LOG_FILE = "apex_node_core.log"
LEDGER_FILE = "apex_node_maintenance_ledger_v1_148.jsonl"
LEDGER_VERIFY_FILE = "apex_node_maintenance_ledger_verify_v1_149.json"
LEDGER_SUMMARY_FILE = "apex_node_maintenance_ledger_summary_v1_150.json"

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


def compact_maintenance_ledger():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    lver = load_json_safe(LEDGER_VERIFY_FILE)
    if lver is None:
        err = (
            f"[ERROR] Ledger verification report '{LEDGER_VERIFY_FILE}' missing or invalid. "
            f"Run v1.149 first."
        )
        print(red_text(err))
        write_log("ERROR", err)
        return

    if not os.path.isfile(LEDGER_FILE):
        err = (
            f"[ERROR] Ledger file '{LEDGER_FILE}' not found. "
            f"Run v1.148 first."
        )
        print(red_text(err))
        write_log("ERROR", err)
        return

    entry_count = 0
    latest_entry = None
    with open(LEDGER_FILE, "r", encoding="utf-8") as lf:
        for raw_line in lf:
            s = raw_line.strip()
            if not s:
                continue
            try:
                obj = json.loads(s)
                if isinstance(obj, dict):
                    entry_count += 1
                    latest_entry = obj
            except Exception:
                pass

    lver_status = str(lver.get("status", ""))
    entries_verified = str(lver.get("entries_verified", "0/0"))
    chain_head = str(lver.get("verified_chain_head", ""))
    latest_hash = str(lver.get("latest_entry_hash") or (latest_entry.get("entry_hash") if isinstance(latest_entry, dict) else "") or "")
    lver_issues = lver.get("issues", []) if isinstance(lver.get("issues"), list) else []

    has_alert = (lver_status != "MAINTENANCE_LEDGER_VERIFIED_HIGH_ASSURANCE") or (len(lver_issues) > 0) or (entry_count == 0)
    compactor_status = (
        "MAINTENANCE_LEDGER_SUMMARY_DEGRADED"
        if has_alert
        else "MAINTENANCE_LEDGER_SUMMARY_READY_HIGH_ASSURANCE"
    )

    summary_digest = sho556_digest(
        f"MAINT_LEDGER_SUMMARY:{compactor_status}:{chain_head}:{entry_count}:{latest_hash}:{now_str}"
    )

    summary_doc = {
        "compacted_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "ledger_source": LEDGER_FILE,
        "ledger_verify_source": LEDGER_VERIFY_FILE,
        "status": compactor_status,
        "total_ledger_entries": entry_count,
        "entries_verified": entries_verified,
        "verified_chain_head": chain_head,
        "latest_entry_hash": latest_hash,
        "latest_recorded_at": str(latest_entry.get("recorded_at", "")) if isinstance(latest_entry, dict) else "",
        "issue_count": len(lver_issues),
        "issues": lver_issues,
        "sho556_maintenance_ledger_summary_digest": summary_digest,
    }

    with open(LEDGER_SUMMARY_FILE, "w", encoding="utf-8") as sf:
        json.dump(summary_doc, sf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 MAINTENANCE LEDGER COMPACTOR ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Summary Status  : {red_text(compactor_status) if has_alert else green_text(compactor_status)}")
    print(f"  Ledger Entries  : {entry_count} (verified: {entries_verified})")
    print(f"  Latest Hash     : {latest_hash[:44] if latest_hash else 'N/A'}...")
    print(f"  SHO-556 Digest  : {summary_digest[:44]}...")
    print(f"  Summary Saved   : {LEDGER_SUMMARY_FILE}")
    print("=" * 78)

    if has_alert:
        err = f"[ERROR] Maintenance ledger summary degraded -> {lver_issues}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log(
            "INFO",
            f"Maintenance ledger summary ready ({entry_count} entries) -> {LEDGER_SUMMARY_FILE}",
        )


if __name__ == "__main__":
    compact_maintenance_ledger()
