import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.92.0-sho556-maintenance-snapshot"
LOG_FILE = "apex_node_core.log"
SNAPSHOT_FILE = "apex_node_maintenance_snapshot_v1_92.json"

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


def capture_maintenance_snapshot():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    av = load_json_safe("apex_node_anchor_verify_v1_87.json")
    cv = load_json_safe("apex_node_cycle_verify_v1_89.json")
    lv = load_json_safe("apex_node_maintenance_ledger_verify_v1_91.json")

    missing = []
    if av is None:
        missing.append("apex_node_anchor_verify_v1_87.json")
    if cv is None:
        missing.append("apex_node_cycle_verify_v1_89.json")
    if lv is None:
        missing.append("apex_node_maintenance_ledger_verify_v1_91.json")

    anchor_ok = bool(av and av.get("status") == "ANCHOR_VERIFIED_HIGH_ASSURANCE")
    cycle_ok = bool(cv and cv.get("status") == "CYCLE_VERIFIED_HIGH_ASSURANCE")
    ledger_ok = bool(lv and lv.get("status") == "MAINTENANCE_LEDGER_VERIFIED_HIGH_ASSURANCE")

    all_ok = (len(missing) == 0) and anchor_ok and cycle_ok and ledger_ok
    snap_status = "MAINTENANCE_SNAPSHOT_SEALED_HIGH_ASSURANCE" if all_ok else "MAINTENANCE_SNAPSHOT_DEGRADED"

    chain_head = str(lv.get("verified_chain_head", "")) if lv else ""
    anchor_proof = str(av.get("sho556_anchor_verify_proof", "")) if av else ""
    cycle_proof = str(cv.get("sho556_cycle_verify_proof", "")) if cv else ""
    ledger_proof = str(lv.get("sho556_ledger_verify_proof", "")) if lv else ""

    snap_digest = sho556_digest(
        f"MAINT_SNAP:{snap_status}:{chain_head}:{anchor_proof}:{cycle_proof}:{ledger_proof}:{now_str}"
    )

    snapshot_doc = {
        "captured_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "maintenance_mode": "STABLE_STATE_MAINTENANCE",
        "snapshot_status": snap_status,
        "checks": {
            "anchor_verified": anchor_ok,
            "cycle_verified": cycle_ok,
            "ledger_verified": ledger_ok,
        },
        "missing_inputs": missing,
        "verified_chain_head": chain_head,
        "proofs": {
            "anchor_verify_proof": anchor_proof,
            "cycle_verify_proof": cycle_proof,
            "ledger_verify_proof": ledger_proof,
        },
        "sho556_maintenance_snapshot_digest": snap_digest,
    }

    with open(SNAPSHOT_FILE, "w", encoding="utf-8") as sf:
        json.dump(snapshot_doc, sf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 MAINTENANCE SNAPSHOT ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Snapshot Status : {green_text(snap_status) if all_ok else red_text(snap_status)}")
    print(f"  Chain Head      : {chain_head[:24]}..." if chain_head else "  Chain Head      : N/A")
    print(f"  SHO-556 Digest  : {snap_digest[:44]}...")
    print(f"  Snapshot Saved  : {SNAPSHOT_FILE}")
    print("=" * 78)

    if not all_ok:
        err = f"[ERROR] Maintenance snapshot degraded; missing={missing}, anchor={anchor_ok}, cycle={cycle_ok}, ledger={ledger_ok}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log("INFO", f"Maintenance snapshot sealed -> {SNAPSHOT_FILE} (head={chain_head[:16]}...)")


if __name__ == "__main__":
    capture_maintenance_snapshot()
