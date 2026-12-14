import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.110.0-sho556-continuity-baseline-lock"
LOG_FILE = "apex_node_core.log"
BASELINE_FILE = "apex_node_continuity_baseline_v1_110.json"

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


def lock_continuity_baseline():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    mlv = load_json_safe("apex_node_milestone_ledger_verify_v1_103.json")
    cpv = load_json_safe("apex_node_continuity_pulse_verify_v1_105.json")
    crv = load_json_safe("apex_node_continuity_report_verify_v1_107.json")
    csv = load_json_safe("apex_node_continuity_seal_verify_v1_109.json")

    missing = []
    if mlv is None:
        missing.append("apex_node_milestone_ledger_verify_v1_103.json")
    if cpv is None:
        missing.append("apex_node_continuity_pulse_verify_v1_105.json")
    if crv is None:
        missing.append("apex_node_continuity_report_verify_v1_107.json")
    if csv is None:
        missing.append("apex_node_continuity_seal_verify_v1_109.json")

    ledger_ok = bool(mlv and mlv.get("status") == "MILESTONE_LEDGER_VERIFIED_HIGH_ASSURANCE")
    pulse_ok = bool(cpv and cpv.get("status") == "CONTINUITY_PULSE_VERIFIED_HIGH_ASSURANCE")
    report_ok = bool(crv and crv.get("status") == "CONTINUITY_REPORT_VERIFIED_HIGH_ASSURANCE")
    seal_ok = bool(csv and csv.get("status") == "CONTINUITY_SEAL_VERIFIED_HIGH_ASSURANCE")

    all_ok = (len(missing) == 0) and ledger_ok and pulse_ok and report_ok and seal_ok
    baseline_status = "CONTINUITY_BASELINE_LOCKED_HIGH_ASSURANCE" if all_ok else "CONTINUITY_BASELINE_HELD_VERIFICATION_FAILED"

    chain_head = str(csv.get("verified_chain_head", "")) if csv else ""
    ledger_proof = str(mlv.get("sho556_milestone_ledger_verify_proof", "")) if mlv else ""
    pulse_proof = str(cpv.get("sho556_continuity_pulse_verify_proof", "")) if cpv else ""
    report_proof = str(crv.get("sho556_continuity_report_verify_proof", "")) if crv else ""
    seal_proof = str(csv.get("sho556_continuity_seal_verify_proof", "")) if csv else ""

    baseline_digest = sho556_digest(
        f"CONT_BASE:{baseline_status}:{chain_head}:{ledger_proof}:{pulse_proof}:{report_proof}:{seal_proof}:{now_str}"
    )

    baseline_doc = {
        "locked_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "baseline_label": "v1.110-continuity-baseline",
        "baseline_status": baseline_status,
        "checks": {
            "milestone_ledger_verified": ledger_ok,
            "continuity_pulse_verified": pulse_ok,
            "continuity_report_verified": report_ok,
            "continuity_seal_verified": seal_ok,
        },
        "missing_inputs": missing,
        "verified_chain_head": chain_head,
        "proofs": {
            "milestone_ledger_verify_proof": ledger_proof,
            "continuity_pulse_verify_proof": pulse_proof,
            "continuity_report_verify_proof": report_proof,
            "continuity_seal_verify_proof": seal_proof,
        },
        "sho556_continuity_baseline_digest": baseline_digest,
    }

    with open(BASELINE_FILE, "w", encoding="utf-8") as bf:
        json.dump(baseline_doc, bf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 CONTINUITY BASELINE LOCK ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Baseline Status : {green_text(baseline_status) if all_ok else red_text(baseline_status)}")
    print(f"  Chain Head      : {chain_head[:24]}..." if chain_head else "  Chain Head      : N/A")
    print(f"  SHO-556 Digest  : {baseline_digest[:44]}...")
    print(f"  Baseline Saved  : {BASELINE_FILE}")
    print("=" * 78)

    if not all_ok:
        err = f"[ERROR] Continuity baseline held; missing={missing}, ledger={ledger_ok}, pulse={pulse_ok}, report={report_ok}, seal={seal_ok}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log("INFO", f"Continuity baseline locked -> {BASELINE_FILE} (head={chain_head[:16]}...)")


if __name__ == "__main__":
    lock_continuity_baseline()
