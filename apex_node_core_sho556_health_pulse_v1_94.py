import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.94.0-sho556-health-pulse"
LOG_FILE = "apex_node_core.log"
PULSE_FILE = "apex_node_health_pulse_v1_94.json"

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


def emit_health_pulse():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    cv = load_json_safe("apex_node_cycle_verify_v1_89.json")
    lv = load_json_safe("apex_node_maintenance_ledger_verify_v1_91.json")
    sv = load_json_safe("apex_node_snapshot_verify_v1_93.json")

    missing = []
    if cv is None:
        missing.append("apex_node_cycle_verify_v1_89.json")
    if lv is None:
        missing.append("apex_node_maintenance_ledger_verify_v1_91.json")
    if sv is None:
        missing.append("apex_node_snapshot_verify_v1_93.json")

    cycle_ok = bool(cv and cv.get("status") == "CYCLE_VERIFIED_HIGH_ASSURANCE")
    ledger_ok = bool(lv and lv.get("status") == "MAINTENANCE_LEDGER_VERIFIED_HIGH_ASSURANCE")
    snap_ok = bool(sv and sv.get("status") == "SNAPSHOT_VERIFIED_HIGH_ASSURANCE")

    all_ok = (len(missing) == 0) and cycle_ok and ledger_ok and snap_ok
    pulse_status = "HEALTH_PULSE_NOMINAL_HIGH_ASSURANCE" if all_ok else "HEALTH_PULSE_ALERT_DEGRADED"

    chain_head = str(sv.get("verified_chain_head", "")) if sv else ""
    snap_proof = str(sv.get("sho556_snapshot_verify_proof", "")) if sv else ""
    ledger_proof = str(lv.get("sho556_ledger_verify_proof", "")) if lv else ""
    cycle_proof = str(cv.get("sho556_cycle_verify_proof", "")) if cv else ""

    pulse_digest = sho556_digest(
        f"HEALTH_PULSE:{pulse_status}:{chain_head}:{cycle_proof}:{ledger_proof}:{snap_proof}:{now_str}"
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
            "cycle_verified": cycle_ok,
            "ledger_verified": ledger_ok,
            "snapshot_verified": snap_ok,
        },
        "missing_inputs": missing,
        "verified_chain_head": chain_head,
        "sho556_health_pulse_digest": pulse_digest,
    }

    with open(PULSE_FILE, "w", encoding="utf-8") as pf:
        json.dump(pulse_doc, pf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 HEALTH PULSE ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Pulse Status    : {green_text(pulse_status) if all_ok else red_text(pulse_status)}")
    print(f"  Chain Head      : {chain_head[:24]}..." if chain_head else "  Chain Head      : N/A")
    print(f"  SHO-556 Digest  : {pulse_digest[:44]}...")
    print(f"  Pulse Saved     : {PULSE_FILE}")
    print("=" * 78)

    if not all_ok:
        err = f"[ERROR] Health pulse degraded; missing={missing}, cycle={cycle_ok}, ledger={ledger_ok}, snap={snap_ok}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log("INFO", f"Health pulse nominal -> {PULSE_FILE} (head={chain_head[:16]}...)")


if __name__ == "__main__":
    emit_health_pulse()
