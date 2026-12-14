import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.128.0-sho556-continuity-baseline-anchor-seal"
LOG_FILE = "apex_node_core.log"
SEAL_FILE = "apex_node_continuity_baseline_anchor_seal_v1_128.json"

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


def issue_continuity_baseline_anchor_seal():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    ancv = load_json_safe("apex_node_continuity_baseline_anchor_verify_v1_121.json")
    anc_lv = load_json_safe("apex_node_continuity_baseline_anchor_ledger_verify_v1_123.json")
    anc_pv = load_json_safe("apex_node_continuity_baseline_anchor_pulse_verify_v1_125.json")
    anc_rv = load_json_safe("apex_node_continuity_baseline_anchor_report_verify_v1_127.json")

    missing = []
    if ancv is None:
        missing.append("apex_node_continuity_baseline_anchor_verify_v1_121.json")
    if anc_lv is None:
        missing.append("apex_node_continuity_baseline_anchor_ledger_verify_v1_123.json")
    if anc_pv is None:
        missing.append("apex_node_continuity_baseline_anchor_pulse_verify_v1_125.json")
    if anc_rv is None:
        missing.append("apex_node_continuity_baseline_anchor_report_verify_v1_127.json")

    anchor_ok = bool(ancv and ancv.get("status") == "CONTINUITY_BASELINE_ANCHOR_VERIFIED_HIGH_ASSURANCE")
    ledger_ok = bool(anc_lv and anc_lv.get("status") == "CONTINUITY_BASELINE_ANCHOR_LEDGER_VERIFIED_HIGH_ASSURANCE")
    pulse_ok = bool(anc_pv and anc_pv.get("status") == "CONTINUITY_BASELINE_ANCHOR_PULSE_VERIFIED_HIGH_ASSURANCE")
    report_ok = bool(anc_rv and anc_rv.get("status") == "CONTINUITY_BASELINE_ANCHOR_REPORT_VERIFIED_HIGH_ASSURANCE")

    all_ok = (len(missing) == 0) and anchor_ok and ledger_ok and pulse_ok and report_ok
    seal_status = (
        "CONTINUITY_BASELINE_ANCHOR_SEAL_LOCKED_HIGH_ASSURANCE"
        if all_ok
        else "CONTINUITY_BASELINE_ANCHOR_SEAL_HELD_VERIFICATION_FAILED"
    )

    chain_head = str(anc_rv.get("verified_chain_head", "")) if anc_rv else ""
    anchor_proof = str(ancv.get("sho556_continuity_baseline_anchor_verify_proof", "")) if ancv else ""
    ledger_proof = str(anc_lv.get("sho556_continuity_baseline_anchor_ledger_verify_proof", "")) if anc_lv else ""
    pulse_proof = str(anc_pv.get("sho556_continuity_baseline_anchor_pulse_verify_proof", "")) if anc_pv else ""
    report_proof = str(anc_rv.get("sho556_continuity_baseline_anchor_report_verify_proof", "")) if anc_rv else ""

    seal_digest = sho556_digest(
        f"CBA_SEAL:{seal_status}:{chain_head}:{anchor_proof}:{ledger_proof}:{pulse_proof}:{report_proof}:{now_str}"
    )

    seal_doc = {
        "sealed_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "maintenance_mode": "STABLE_STATE_MAINTENANCE",
        "anchor_label": "v1.120-continuity-baseline-anchor",
        "seal_status": seal_status,
        "checks": {
            "continuity_baseline_anchor_verified": anchor_ok,
            "continuity_baseline_anchor_ledger_verified": ledger_ok,
            "continuity_baseline_anchor_pulse_verified": pulse_ok,
            "continuity_baseline_anchor_report_verified": report_ok,
        },
        "missing_inputs": missing,
        "verified_chain_head": chain_head,
        "proofs": {
            "continuity_baseline_anchor_verify_proof": anchor_proof,
            "continuity_baseline_anchor_ledger_verify_proof": ledger_proof,
            "continuity_baseline_anchor_pulse_verify_proof": pulse_proof,
            "continuity_baseline_anchor_report_verify_proof": report_proof,
        },
        "sho556_continuity_baseline_anchor_seal_digest": seal_digest,
    }

    with open(SEAL_FILE, "w", encoding="utf-8") as sf:
        json.dump(seal_doc, sf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 CONTINUITY BASELINE ANCHOR SEAL ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Seal Status     : {green_text(seal_status) if all_ok else red_text(seal_status)}")
    print(f"  Chain Head      : {chain_head[:24]}..." if chain_head else "  Chain Head      : N/A")
    print(f"  SHO-556 Digest  : {seal_digest[:44]}...")
    print(f"  Seal Saved      : {SEAL_FILE}")
    print("=" * 78)

    if not all_ok:
        err = f"[ERROR] Continuity baseline anchor seal held; missing={missing}, anchor={anchor_ok}, ledger={ledger_ok}, pulse={pulse_ok}, report={report_ok}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log("INFO", f"Continuity baseline anchor seal locked -> {SEAL_FILE} (head={chain_head[:16]}...)")


if __name__ == "__main__":
    issue_continuity_baseline_anchor_seal()
