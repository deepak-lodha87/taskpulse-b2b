import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.123.0-sho556-continuity-baseline-anchor-ledger-verifier"
LOG_FILE = "apex_node_core.log"
LEDGER_FILE = "apex_node_continuity_baseline_anchor_ledger_v1_122.json"
LEDGER_VERIFY_FILE = "apex_node_continuity_baseline_anchor_ledger_verify_v1_123.json"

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


def verify_continuity_baseline_anchor_ledger():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    if not os.path.isfile(LEDGER_FILE):
        err = f"[ERROR] Continuity baseline anchor ledger '{LEDGER_FILE}' not found. Run v1.122 first."
        print(red_text(err))
        write_log("ERROR", err)
        return

    try:
        with open(LEDGER_FILE, "r", encoding="utf-8") as lf:
            ledger_doc = json.load(lf)
    except Exception as exc:
        err = f"[ERROR] Cannot parse continuity baseline anchor ledger '{LEDGER_FILE}': {exc}"
        print(red_text(err))
        write_log("ERROR", err)
        return

    entries = ledger_doc.get("entries", []) if isinstance(ledger_doc, dict) else []
    if not isinstance(entries, list) or len(entries) == 0:
        err = "[ERROR] Continuity baseline anchor ledger has no entries to verify."
        print(red_text(err))
        write_log("ERROR", err)
        return

    verified_seqs = []
    issues = []
    expected_prev = "GENESIS_SHO556_CONTINUITY_BASELINE_ANCHOR_LEDGER"
    last_entry_digest = ""

    for idx, entry in enumerate(entries, start=1):
        if not isinstance(entry, dict):
            issues.append({"sequence": idx, "reason": "NON_DICT_ENTRY"})
            continue

        seq = entry.get("sequence")
        rec_prev = str(entry.get("prev_ledger_digest", ""))
        rec_entry_status = str(entry.get("entry_status", ""))
        rec_entry_digest = str(entry.get("sho556_entry_digest", ""))

        entry_ok = True
        if seq != idx:
            issues.append({"sequence": idx, "reason": f"SEQUENCE_MISMATCH(got={seq})"})
            entry_ok = False
        if rec_prev != expected_prev:
            issues.append({"sequence": idx, "reason": "PREV_LEDGER_DIGEST_BROKEN"})
            entry_ok = False
        if rec_entry_status != "CONTINUITY_BASELINE_ANCHOR_LEDGER_APPENDED_HIGH_ASSURANCE" or entry.get("ready") is not True:
            issues.append({"sequence": idx, "reason": f"ENTRY_NOT_READY({rec_entry_status})"})
            entry_ok = False
        if not is_valid_hex_digest(rec_entry_digest):
            issues.append({"sequence": idx, "reason": "INVALID_ENTRY_DIGEST_FORMAT"})
            entry_ok = False

        if entry_ok:
            verified_seqs.append(idx)

        expected_prev = sho556_digest(
            f"CBA_LEDGER_HEAD:{idx}:{rec_entry_digest}:{entry.get('recorded_at', '')}"
        )
        last_entry_digest = rec_entry_digest

    ledger_head = str(ledger_doc.get("ledger_head_digest", ""))
    if not is_valid_hex_digest(ledger_head):
        issues.append({"sequence": "HEAD", "reason": "INVALID_LEDGER_HEAD_DIGEST"})

    last_head = str(entries[-1].get("verified_chain_head", "")) if isinstance(entries[-1], dict) else ""
    has_alert = len(issues) > 0
    status = (
        "CONTINUITY_BASELINE_ANCHOR_LEDGER_VERIFICATION_FAILED"
        if has_alert
        else "CONTINUITY_BASELINE_ANCHOR_LEDGER_VERIFIED_HIGH_ASSURANCE"
    )
    verify_proof = sho556_digest(f"CBA_LED_VERIFY:{status}:{len(verified_seqs)}/{len(entries)}:{last_entry_digest}:{now_str}")

    report = {
        "verified_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "ledger_source": LEDGER_FILE,
        "status": status,
        "total_entries": len(entries),
        "verified_entries": len(verified_seqs),
        "issue_count": len(issues),
        "issues": issues,
        "verified_chain_head": last_head,
        "sho556_continuity_baseline_anchor_ledger_verify_proof": verify_proof,
    }

    with open(LEDGER_VERIFY_FILE, "w", encoding="utf-8") as vf:
        json.dump(report, vf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 CONTINUITY BASELINE ANCHOR LEDGER VERIFIER ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Verify Status   : {red_text(status) if has_alert else green_text(status)}")
    print(f"  Ledger Entries  : {len(verified_seqs)}/{len(entries)} verified")
    print(f"  SHO-556 Proof   : {verify_proof[:44]}...")
    print(f"  Report Saved    : {LEDGER_VERIFY_FILE}")
    print("=" * 78)

    for item in issues:
        err = f"[ERROR] Continuity baseline anchor ledger issue at seq={item['sequence']} -> {item['reason']}"
        print(red_text(err))
        write_log("ERROR", err)

    if not has_alert:
        write_log("INFO", f"Continuity baseline anchor ledger verified -> {LEDGER_VERIFY_FILE} ({len(entries)} entry/entries intact)")


if __name__ == "__main__":
    verify_continuity_baseline_anchor_ledger()
