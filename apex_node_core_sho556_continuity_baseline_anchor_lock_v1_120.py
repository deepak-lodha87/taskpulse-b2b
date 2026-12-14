import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.120.0-sho556-continuity-baseline-anchor-lock"
LOG_FILE = "apex_node_core.log"
ANCHOR_FILE = "apex_node_continuity_baseline_anchor_v1_120.json"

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


def lock_continuity_baseline_anchor():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    bllv = load_json_safe("apex_node_continuity_baseline_ledger_verify_v1_113.json")
    blpv = load_json_safe("apex_node_continuity_baseline_pulse_verify_v1_115.json")
    blrv = load_json_safe("apex_node_continuity_baseline_report_verify_v1_117.json")
    blsv = load_json_safe("apex_node_continuity_baseline_seal_verify_v1_119.json")

    missing = []
    if bllv is None:
        missing.append("apex_node_continuity_baseline_ledger_verify_v1_113.json")
    if blpv is None:
        missing.append("apex_node_continuity_baseline_pulse_verify_v1_115.json")
    if blrv is None:
        missing.append("apex_node_continuity_baseline_report_verify_v1_117.json")
    if blsv is None:
        missing.append("apex_node_continuity_baseline_seal_verify_v1_119.json")

    ledger_ok = bool(bllv and bllv.get("status") == "CONTINUITY_BASELINE_LEDGER_VERIFIED_HIGH_ASSURANCE")
    pulse_ok = bool(blpv and blpv.get("status") == "CONTINUITY_BASELINE_PULSE_VERIFIED_HIGH_ASSURANCE")
    report_ok = bool(blrv and blrv.get("status") == "CONTINUITY_BASELINE_REPORT_VERIFIED_HIGH_ASSURANCE")
    seal_ok = bool(blsv and blsv.get("status") == "CONTINUITY_BASELINE_SEAL_VERIFIED_HIGH_ASSURANCE")

    all_ok = (len(missing) == 0) and ledger_ok and pulse_ok and report_ok and seal_ok
    anchor_status = (
        "CONTINUITY_BASELINE_ANCHOR_LOCKED_HIGH_ASSURANCE"
        if all_ok
        else "CONTINUITY_BASELINE_ANCHOR_HELD_VERIFICATION_FAILED"
    )

    chain_head = str(blsv.get("verified_chain_head", "")) if blsv else ""
    ledger_proof = str(bllv.get("sho556_continuity_baseline_ledger_verify_proof", "")) if bllv else ""
    pulse_proof = str(blpv.get("sho556_continuity_baseline_pulse_verify_proof", "")) if blpv else ""
    report_proof = str(blrv.get("sho556_continuity_baseline_report_verify_proof", "")) if blrv else ""
    seal_proof = str(blsv.get("sho556_continuity_baseline_seal_verify_proof", "")) if blsv else ""

    anchor_digest = sho556_digest(
        f"CB_ANCHOR:{anchor_status}:{chain_head}:{ledger_proof}:{pulse_proof}:{report_proof}:{seal_proof}:{now_str}"
    )

    anchor_doc = {
        "anchored_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "anchor_label": "v1.120-continuity-baseline-anchor",
        "anchor_status": anchor_status,
        "checks": {
            "continuity_baseline_ledger_verified": ledger_ok,
            "continuity_baseline_pulse_verified": pulse_ok,
            "continuity_baseline_report_verified": report_ok,
            "continuity_baseline_seal_verified": seal_ok,
        },
        "missing_inputs": missing,
        "verified_chain_head": chain_head,
        "proofs": {
            "continuity_baseline_ledger_verify_proof": ledger_proof,
            "continuity_baseline_pulse_verify_proof": pulse_proof,
            "continuity_baseline_report_verify_proof": report_proof,
            "continuity_baseline_seal_verify_proof": seal_proof,
        },
        "sho556_continuity_baseline_anchor_digest": anchor_digest,
    }

    with open(ANCHOR_FILE, "w", encoding="utf-8") as af:
        json.dump(anchor_doc, af, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 CONTINUITY BASELINE ANCHOR LOCK ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Anchor Status   : {green_text(anchor_status) if all_ok else red_text(anchor_status)}")
    print(f"  Chain Head      : {chain_head[:24]}..." if chain_head else "  Chain Head      : N/A")
    print(f"  SHO-556 Digest  : {anchor_digest[:44]}...")
    print(f"  Anchor Saved    : {ANCHOR_FILE}")
    print("=" * 78)

    if not all_ok:
        err = f"[ERROR] Continuity baseline anchor held; missing={missing}, ledger={ledger_ok}, pulse={pulse_ok}, report={report_ok}, seal={seal_ok}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log("INFO", f"Continuity baseline anchor locked -> {ANCHOR_FILE} (head={chain_head[:16]}...)")


if __name__ == "__main__":
    lock_continuity_baseline_anchor()
