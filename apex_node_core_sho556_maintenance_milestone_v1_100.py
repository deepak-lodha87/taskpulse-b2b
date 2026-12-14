import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.100.0-sho556-maintenance-milestone"
LOG_FILE = "apex_node_core.log"
MILESTONE_FILE = "apex_node_maintenance_milestone_v1_100.json"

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


def record_maintenance_milestone():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    lv = load_json_safe("apex_node_maintenance_ledger_verify_v1_91.json")
    sv = load_json_safe("apex_node_snapshot_verify_v1_93.json")
    pv = load_json_safe("apex_node_pulse_verify_v1_95.json")
    sumv = load_json_safe("apex_node_summary_verify_v1_97.json")
    sealv = load_json_safe("apex_node_seal_verify_v1_99.json")

    missing = []
    if lv is None:
        missing.append("apex_node_maintenance_ledger_verify_v1_91.json")
    if sv is None:
        missing.append("apex_node_snapshot_verify_v1_93.json")
    if pv is None:
        missing.append("apex_node_pulse_verify_v1_95.json")
    if sumv is None:
        missing.append("apex_node_summary_verify_v1_97.json")
    if sealv is None:
        missing.append("apex_node_seal_verify_v1_99.json")

    ledger_ok = bool(lv and lv.get("status") == "MAINTENANCE_LEDGER_VERIFIED_HIGH_ASSURANCE")
    snap_ok = bool(sv and sv.get("status") == "SNAPSHOT_VERIFIED_HIGH_ASSURANCE")
    pulse_ok = bool(pv and pv.get("status") == "PULSE_VERIFIED_HIGH_ASSURANCE")
    summary_ok = bool(sumv and sumv.get("status") == "SUMMARY_VERIFIED_HIGH_ASSURANCE")
    seal_ok = bool(sealv and sealv.get("status") == "SEAL_VERIFIED_HIGH_ASSURANCE")

    all_ok = (len(missing) == 0) and ledger_ok and snap_ok and pulse_ok and summary_ok and seal_ok
    milestone_status = "MAINTENANCE_MILESTONE_RECORDED_HIGH_ASSURANCE" if all_ok else "MAINTENANCE_MILESTONE_HELD"

    chain_head = str(sealv.get("verified_chain_head", "")) if sealv else ""
    ledger_proof = str(lv.get("sho556_ledger_verify_proof", "")) if lv else ""
    snap_proof = str(sv.get("sho556_snapshot_verify_proof", "")) if sv else ""
    pulse_proof = str(pv.get("sho556_pulse_verify_proof", "")) if pv else ""
    summary_proof = str(sumv.get("sho556_summary_verify_proof", "")) if sumv else ""
    seal_proof = str(sealv.get("sho556_seal_verify_proof", "")) if sealv else ""

    milestone_digest = sho556_digest(
        f"MAINT_MILESTONE:{milestone_status}:{chain_head}:{ledger_proof}:{snap_proof}:{pulse_proof}:{summary_proof}:{seal_proof}:{now_str}"
    )

    milestone_doc = {
        "recorded_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "maintenance_mode": "STABLE_STATE_MAINTENANCE",
        "milestone_label": "v1.100-maintenance-checkpoint",
        "milestone_status": milestone_status,
        "checks": {
            "ledger_verified": ledger_ok,
            "snapshot_verified": snap_ok,
            "pulse_verified": pulse_ok,
            "summary_verified": summary_ok,
            "seal_verified": seal_ok,
        },
        "missing_inputs": missing,
        "verified_chain_head": chain_head,
        "proofs": {
            "ledger_verify_proof": ledger_proof,
            "snapshot_verify_proof": snap_proof,
            "pulse_verify_proof": pulse_proof,
            "summary_verify_proof": summary_proof,
            "seal_verify_proof": seal_proof,
        },
        "sho556_maintenance_milestone_digest": milestone_digest,
    }

    with open(MILESTONE_FILE, "w", encoding="utf-8") as mf:
        json.dump(milestone_doc, mf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 MAINTENANCE MILESTONE ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Milestone Status: {green_text(milestone_status) if all_ok else red_text(milestone_status)}")
    print(f"  Chain Head      : {chain_head[:24]}..." if chain_head else "  Chain Head      : N/A")
    print(f"  SHO-556 Digest  : {milestone_digest[:44]}...")
    print(f"  Milestone Saved : {MILESTONE_FILE}")
    print("=" * 78)

    if not all_ok:
        err = f"[ERROR] Maintenance milestone held; missing={missing}, ledger={ledger_ok}, snap={snap_ok}, pulse={pulse_ok}, summary={summary_ok}, seal={seal_ok}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log("INFO", f"Maintenance milestone recorded -> {MILESTONE_FILE} (head={chain_head[:16]}...)")


if __name__ == "__main__":
    record_maintenance_milestone()
