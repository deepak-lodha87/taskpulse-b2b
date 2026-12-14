import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.121.0-sho556-continuity-baseline-anchor-verifier"
LOG_FILE = "apex_node_core.log"
ANCHOR_FILE = "apex_node_continuity_baseline_anchor_v1_120.json"
ANCHOR_VERIFY_FILE = "apex_node_continuity_baseline_anchor_verify_v1_121.json"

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


def is_valid_hex_digest(val):
    return isinstance(val, str) and len(val) >= 32 and all(c in "0123456789abcdef" for c in val)


def verify_continuity_baseline_anchor():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    anc = load_json_safe(ANCHOR_FILE)
    if anc is None:
        err = f"[ERROR] Continuity baseline anchor '{ANCHOR_FILE}' missing or invalid. Run v1.120 first."
        print(red_text(err))
        write_log("ERROR", err)
        return

    bllv = load_json_safe("apex_node_continuity_baseline_ledger_verify_v1_113.json")
    blpv = load_json_safe("apex_node_continuity_baseline_pulse_verify_v1_115.json")
    blrv = load_json_safe("apex_node_continuity_baseline_report_verify_v1_117.json")
    blsv = load_json_safe("apex_node_continuity_baseline_seal_verify_v1_119.json")

    rec_status = str(anc.get("anchor_status", ""))
    rec_head = str(anc.get("verified_chain_head", ""))
    rec_anchor_digest = str(anc.get("sho556_continuity_baseline_anchor_digest", ""))
    proofs = anc.get("proofs", {}) if isinstance(anc.get("proofs"), dict) else {}

    rec_ledger_proof = str(proofs.get("continuity_baseline_ledger_verify_proof", ""))
    rec_pulse_proof = str(proofs.get("continuity_baseline_pulse_verify_proof", ""))
    rec_report_proof = str(proofs.get("continuity_baseline_report_verify_proof", ""))
    rec_seal_proof = str(proofs.get("continuity_baseline_seal_verify_proof", ""))

    live_ledger_proof = str(bllv.get("sho556_continuity_baseline_ledger_verify_proof", "")) if bllv else ""
    live_pulse_proof = str(blpv.get("sho556_continuity_baseline_pulse_verify_proof", "")) if blpv else ""
    live_report_proof = str(blrv.get("sho556_continuity_baseline_report_verify_proof", "")) if blrv else ""
    live_seal_proof = str(blsv.get("sho556_continuity_baseline_seal_verify_proof", "")) if blsv else ""

    issues = []
    if rec_status != "CONTINUITY_BASELINE_ANCHOR_LOCKED_HIGH_ASSURANCE":
        issues.append("CONTINUITY_BASELINE_ANCHOR_NOT_LOCKED")
    if not is_valid_hex_digest(rec_anchor_digest):
        issues.append("INVALID_CONTINUITY_BASELINE_ANCHOR_DIGEST_FORMAT")
    if not is_valid_hex_digest(rec_head):
        issues.append("INVALID_VERIFIED_CHAIN_HEAD")
    if bllv is None or rec_ledger_proof != live_ledger_proof or not is_valid_hex_digest(rec_ledger_proof):
        issues.append("CONTINUITY_BASELINE_LEDGER_VERIFY_PROOF_MISMATCH")
    if blpv is None or rec_pulse_proof != live_pulse_proof or not is_valid_hex_digest(rec_pulse_proof):
        issues.append("CONTINUITY_BASELINE_PULSE_VERIFY_PROOF_MISMATCH")
    if blrv is None or rec_report_proof != live_report_proof or not is_valid_hex_digest(rec_report_proof):
        issues.append("CONTINUITY_BASELINE_REPORT_VERIFY_PROOF_MISMATCH")
    if blsv is None or rec_seal_proof != live_seal_proof or not is_valid_hex_digest(rec_seal_proof):
        issues.append("CONTINUITY_BASELINE_SEAL_VERIFY_PROOF_MISMATCH")

    has_alert = len(issues) > 0
    status = (
        "CONTINUITY_BASELINE_ANCHOR_VERIFICATION_FAILED"
        if has_alert
        else "CONTINUITY_BASELINE_ANCHOR_VERIFIED_HIGH_ASSURANCE"
    )
    verify_proof = sho556_digest(f"CB_ANCHOR_VERIFY:{status}:{rec_head}:{rec_anchor_digest}:{now_str}")

    report = {
        "verified_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "anchor_source": ANCHOR_FILE,
        "status": status,
        "issue_count": len(issues),
        "issues": issues,
        "verified_chain_head": rec_head,
        "sho556_continuity_baseline_anchor_verify_proof": verify_proof,
    }

    with open(ANCHOR_VERIFY_FILE, "w", encoding="utf-8") as vf:
        json.dump(report, vf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 CONTINUITY BASELINE ANCHOR VERIFIER ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Verify Status   : {red_text(status) if has_alert else green_text(status)}")
    print(f"  Checks Result   : {red_text(str(len(issues)) + ' issue(s)') if has_alert else 'Continuity baseline anchor & all 4 proofs verified'}")
    print(f"  SHO-556 Proof   : {verify_proof[:44]}...")
    print(f"  Report Saved    : {ANCHOR_VERIFY_FILE}")
    print("=" * 78)

    if has_alert:
        err = f"[ERROR] Continuity baseline anchor verification failed -> {issues}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log("INFO", f"Continuity baseline anchor verified -> {ANCHOR_VERIFY_FILE} (head={rec_head[:16]}...)")


if __name__ == "__main__":
    verify_continuity_baseline_anchor()
