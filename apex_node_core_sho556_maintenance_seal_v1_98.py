import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.98.0-sho556-maintenance-seal"
LOG_FILE = "apex_node_core.log"
SEAL_FILE = "apex_node_maintenance_seal_v1_98.json"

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


def issue_maintenance_seal():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    av = load_json_safe("apex_node_anchor_verify_v1_87.json")
    lv = load_json_safe("apex_node_maintenance_ledger_verify_v1_91.json")
    sv = load_json_safe("apex_node_snapshot_verify_v1_93.json")
    sumv = load_json_safe("apex_node_summary_verify_v1_97.json")

    missing = []
    if av is None:
        missing.append("apex_node_anchor_verify_v1_87.json")
    if lv is None:
        missing.append("apex_node_maintenance_ledger_verify_v1_91.json")
    if sv is None:
        missing.append("apex_node_snapshot_verify_v1_93.json")
    if sumv is None:
        missing.append("apex_node_summary_verify_v1_97.json")

    anchor_ok = bool(av and av.get("status") == "ANCHOR_VERIFIED_HIGH_ASSURANCE")
    ledger_ok = bool(lv and lv.get("status") == "MAINTENANCE_LEDGER_VERIFIED_HIGH_ASSURANCE")
    snap_ok = bool(sv and sv.get("status") == "SNAPSHOT_VERIFIED_HIGH_ASSURANCE")
    summary_ok = bool(sumv and sumv.get("status") == "SUMMARY_VERIFIED_HIGH_ASSURANCE")

    all_ok = (len(missing) == 0) and anchor_ok and ledger_ok and snap_ok and summary_ok
    seal_status = "MAINTENANCE_SEAL_LOCKED_HIGH_ASSURANCE" if all_ok else "MAINTENANCE_SEAL_HELD_VERIFICATION_FAILED"

    chain_head = str(sumv.get("verified_chain_head", "")) if sumv else ""
    anchor_proof = str(av.get("sho556_anchor_verify_proof", "")) if av else ""
    ledger_proof = str(lv.get("sho556_ledger_verify_proof", "")) if lv else ""
    snap_proof = str(sv.get("sho556_snapshot_verify_proof", "")) if sv else ""
    summary_proof = str(sumv.get("sho556_summary_verify_proof", "")) if sumv else ""

    seal_digest = sho556_digest(
        f"MAINT_SEAL:{seal_status}:{chain_head}:{anchor_proof}:{ledger_proof}:{snap_proof}:{summary_proof}:{now_str}"
    )

    seal_doc = {
        "sealed_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "maintenance_mode": "STABLE_STATE_MAINTENANCE",
        "seal_status": seal_status,
        "checks": {
            "anchor_verified": anchor_ok,
            "ledger_verified": ledger_ok,
            "snapshot_verified": snap_ok,
            "summary_verified": summary_ok,
        },
        "missing_inputs": missing,
        "verified_chain_head": chain_head,
        "proofs": {
            "anchor_verify_proof": anchor_proof,
            "ledger_verify_proof": ledger_proof,
            "snapshot_verify_proof": snap_proof,
            "summary_verify_proof": summary_proof,
        },
        "sho556_maintenance_seal_digest": seal_digest,
    }

    with open(SEAL_FILE, "w", encoding="utf-8") as sf:
        json.dump(seal_doc, sf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 MAINTENANCE SEAL ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Seal Status     : {green_text(seal_status) if all_ok else red_text(seal_status)}")
    print(f"  Chain Head      : {chain_head[:24]}..." if chain_head else "  Chain Head      : N/A")
    print(f"  SHO-556 Digest  : {seal_digest[:44]}...")
    print(f"  Seal Saved      : {SEAL_FILE}")
    print("=" * 78)

    if not all_ok:
        err = f"[ERROR] Maintenance seal held; missing={missing}, anchor={anchor_ok}, ledger={ledger_ok}, snap={snap_ok}, summary={summary_ok}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log("INFO", f"Maintenance seal locked -> {SEAL_FILE} (head={chain_head[:16]}...)")


if __name__ == "__main__":
    issue_maintenance_seal()
