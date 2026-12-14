import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.104.0-sho556-continuity-pulse"
LOG_FILE = "apex_node_core.log"
PULSE_FILE = "apex_node_continuity_pulse_v1_104.json"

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


def emit_continuity_pulse():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    mv = load_json_safe("apex_node_milestone_verify_v1_101.json")
    mlv = load_json_safe("apex_node_milestone_ledger_verify_v1_103.json")

    missing = []
    if mv is None:
        missing.append("apex_node_milestone_verify_v1_101.json")
    if mlv is None:
        missing.append("apex_node_milestone_ledger_verify_v1_103.json")

    milestone_ok = bool(mv and mv.get("status") == "MILESTONE_VERIFIED_HIGH_ASSURANCE")
    ledger_ok = bool(mlv and mlv.get("status") == "MILESTONE_LEDGER_VERIFIED_HIGH_ASSURANCE")
    all_ok = (len(missing) == 0) and milestone_ok and ledger_ok

    pulse_status = "CONTINUITY_PULSE_ACTIVE_HIGH_ASSURANCE" if all_ok else "CONTINUITY_PULSE_ALERT_DEGRADED"
    chain_head = str(mlv.get("verified_chain_head", "")) if mlv else ""
    milestone_proof = str(mv.get("sho556_milestone_verify_proof", "")) if mv else ""
    ledger_proof = str(mlv.get("sho556_milestone_ledger_verify_proof", "")) if mlv else ""

    pulse_digest = sho556_digest(
        f"CONT_PULSE:{pulse_status}:{chain_head}:{milestone_proof}:{ledger_proof}:{now_str}"
    )

    pulse_doc = {
        "pulsed_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "operational_mode": "STABLE_STATE_MAINTENANCE",
        "pulse_status": pulse_status,
        "checks": {
            "milestone_verified": milestone_ok,
            "milestone_ledger_verified": ledger_ok,
        },
        "missing_inputs": missing,
        "verified_chain_head": chain_head,
        "sho556_continuity_pulse_digest": pulse_digest,
    }

    with open(PULSE_FILE, "w", encoding="utf-8") as pf:
        json.dump(pulse_doc, pf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 CONTINUITY PULSE ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Pulse Status    : {green_text(pulse_status) if all_ok else red_text(pulse_status)}")
    print(f"  Chain Head      : {chain_head[:24]}..." if chain_head else "  Chain Head      : N/A")
    print(f"  SHO-556 Digest  : {pulse_digest[:44]}...")
    print(f"  Pulse Saved     : {PULSE_FILE}")
    print("=" * 78)

    if not all_ok:
        err = f"[ERROR] Continuity pulse degraded; missing={missing}, milestone={milestone_ok}, ledger={ledger_ok}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log("INFO", f"Continuity pulse active -> {PULSE_FILE} (head={chain_head[:16]}...)")


if __name__ == "__main__":
    emit_continuity_pulse()
