import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.108.0-sho556-continuity-seal"
LOG_FILE = "apex_node_core.log"
SEAL_FILE = "apex_node_continuity_seal_v1_108.json"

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


def issue_continuity_seal():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    mv = load_json_safe("apex_node_milestone_verify_v1_101.json")
    mlv = load_json_safe("apex_node_milestone_ledger_verify_v1_103.json")
    cpv = load_json_safe("apex_node_continuity_pulse_verify_v1_105.json")
    crv = load_json_safe("apex_node_continuity_report_verify_v1_107.json")

    missing = []
    if mv is None:
        missing.append("apex_node_milestone_verify_v1_101.json")
    if mlv is None:
        missing.append("apex_node_milestone_ledger_verify_v1_103.json")
    if cpv is None:
        missing.append("apex_node_continuity_pulse_verify_v1_105.json")
    if crv is None:
        missing.append("apex_node_continuity_report_verify_v1_107.json")

    milestone_ok = bool(mv and mv.get("status") == "MILESTONE_VERIFIED_HIGH_ASSURANCE")
    ledger_ok = bool(mlv and mlv.get("status") == "MILESTONE_LEDGER_VERIFIED_HIGH_ASSURANCE")
    pulse_ok = bool(cpv and cpv.get("status") == "CONTINUITY_PULSE_VERIFIED_HIGH_ASSURANCE")
    report_ok = bool(crv and crv.get("status") == "CONTINUITY_REPORT_VERIFIED_HIGH_ASSURANCE")

    all_ok = (len(missing) == 0) and milestone_ok and ledger_ok and pulse_ok and report_ok
    seal_status = "CONTINUITY_SEAL_LOCKED_HIGH_ASSURANCE" if all_ok else "CONTINUITY_SEAL_HELD_VERIFICATION_FAILED"

    chain_head = str(crv.get("verified_chain_head", "")) if crv else ""
    milestone_proof = str(mv.get("sho556_milestone_verify_proof", "")) if mv else ""
    ledger_proof = str(mlv.get("sho556_milestone_ledger_verify_proof", "")) if mlv else ""
    pulse_proof = str(cpv.get("sho556_continuity_pulse_verify_proof", "")) if cpv else ""
    report_proof = str(crv.get("sho556_continuity_report_verify_proof", "")) if crv else ""

    seal_digest = sho556_digest(
        f"CONT_SEAL:{seal_status}:{chain_head}:{milestone_proof}:{ledger_proof}:{pulse_proof}:{report_proof}:{now_str}"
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
            "milestone_verified": milestone_ok,
            "milestone_ledger_verified": ledger_ok,
            "continuity_pulse_verified": pulse_ok,
            "continuity_report_verified": report_ok,
        },
        "missing_inputs": missing,
        "verified_chain_head": chain_head,
        "proofs": {
            "milestone_verify_proof": milestone_proof,
            "milestone_ledger_verify_proof": ledger_proof,
            "continuity_pulse_verify_proof": pulse_proof,
            "continuity_report_verify_proof": report_proof,
        },
        "sho556_continuity_seal_digest": seal_digest,
    }

    with open(SEAL_FILE, "w", encoding="utf-8") as sf:
        json.dump(seal_doc, sf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 CONTINUITY SEAL ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Seal Status     : {green_text(seal_status) if all_ok else red_text(seal_status)}")
    print(f"  Chain Head      : {chain_head[:24]}..." if chain_head else "  Chain Head      : N/A")
    print(f"  SHO-556 Digest  : {seal_digest[:44]}...")
    print(f"  Seal Saved      : {SEAL_FILE}")
    print("=" * 78)

    if not all_ok:
        err = f"[ERROR] Continuity seal held; missing={missing}, milestone={milestone_ok}, ledger={ledger_ok}, pulse={pulse_ok}, report={report_ok}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log("INFO", f"Continuity seal locked -> {SEAL_FILE} (head={chain_head[:16]}...)")


if __name__ == "__main__":
    issue_continuity_seal()
