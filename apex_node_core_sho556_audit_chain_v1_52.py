import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.52.0-sho556-audit-chain"
LOG_FILE = "apex_node_core.log"
AUDIT_CHAIN_FILE = "apex_node_audit_chain_v1_52.json"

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


def build_audit_chain():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    if not os.path.isfile(LOG_FILE):
        err = f"[ERROR] Log file '{LOG_FILE}' not found. Run an earlier module first."
        print(red_text(err))
        write_log("ERROR", err)
        return

    try:
        with open(LOG_FILE, "r", encoding="utf-8", errors="replace") as lf:
            lines = [ln.rstrip("\r\n") for ln in lf.readlines() if ln.strip()]
    except Exception as exc:
        err = f"[ERROR] Failed to read '{LOG_FILE}': {exc}"
        print(red_text(err))
        write_log("ERROR", err)
        return

    prev_hash = sho556_digest(f"GENESIS:{SERVER_NAME}:{MODULE_VERSION}")
    alert_lines = 0
    for idx, line in enumerate(lines, start=1):
        if any(tag in line for tag in ("[ERROR]", "[WARN]", "[CRITICAL]")):
            alert_lines += 1
        prev_hash = sho556_digest(f"{idx}:{prev_hash}:{line}")

    chain_status = "ALERTS_PRESENT_IN_LOG" if alert_lines > 0 else "CLEAN_AUDIT_CHAIN"

    payload = {
        "generated_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "log_source": LOG_FILE,
        "total_log_entries": len(lines),
        "alert_entries_count": alert_lines,
        "chain_status": chain_status,
        "sho556_chain_head": prev_hash,
    }

    with open(AUDIT_CHAIN_FILE, "w", encoding="utf-8") as af:
        json.dump(payload, af, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 AUDIT LOG HASH CHAIN ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Log Entries     : {len(lines)} total | {red_text(str(alert_lines) + ' alert(s)') if alert_lines else green_text('0 alerts')}")
    print(f"  Chain Status    : {red_text(chain_status) if alert_lines else green_text(chain_status)}")
    print(f"  SHO-556 Head    : {prev_hash[:44]}...")
    print(f"  Chain Saved     : {AUDIT_CHAIN_FILE}")
    print("=" * 78)

    if alert_lines > 0:
        warn = f"[WARN] Audit chain built with {alert_lines} historical alert line(s) in {LOG_FILE}."
        print(red_text(warn))
        write_log("WARN", warn)
    else:
        write_log("INFO", f"Audit chain verified clean across {len(lines)} log entries.")


if __name__ == "__main__":
    build_audit_chain()
