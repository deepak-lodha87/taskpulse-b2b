import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.129.0-sho556-continuity-baseline-anchor-seal-verifier"
LOG_FILE = "apex_node_core.log"
SEAL_FILE = "apex_node_continuity_baseline_anchor_seal_v1_128.json"
SEAL_VERIFY_FILE = "apex_node_continuity_baseline_anchor_seal_verify_v1_129.json"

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


def verify_continuity_baseline_anchor_seal():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    sl = load_json_safe(SEAL_FILE)
    if sl is None:
        err = f"[ERROR] Continuity baseline anchor seal '{SEAL_FILE}' missing or invalid. Run v1.128 first."
        print(red_text(err))
        write_log("ERROR", err)
        return

    ancv = load_json_safe("apex_node_continuity_baseline_anchor_verify_v1_121.json")
    anc_lv = load_json_safe("apex_node_continuity_baseline_anchor_ledger_verify_v1_123.json")
    anc_pv = load_json_safe("apex_node_continuity_baseline_anchor_pulse_verify_v1_125.json")
    anc_rv = load_json_safe("apex_node_continuity_baseline_anchor_report_verify_v1_127.json")

    rec_status = str(sl.get("seal_status", ""))
    rec_head = str(sl.get("verified_chain_head", ""))
    rec_seal_digest = str(sl.get("sho556_continuity_baseline_anchor_seal_digest", ""))
    proofs = sl.get("proofs", {}) if isinstance(sl.get("proofs"), dict) else {}

    rec_anchor_proof = str(proofs.get("continuity_baseline_anchor_verify_proof", ""))
    rec_ledger_proof = str(proofs.get("continuity_baseline_anchor_ledger_verify_proof", ""))
    rec_pulse_proof = str(proofs.get("continuity_baseline_anchor_pulse_verify_proof", ""))
    rec_report_proof = str(proofs.get("continuity_baseline_anchor_report_verify_proof", ""))

    live_anchor_proof = str(ancv.get("sho556_continuity_baseline_anchor_verify_proof", "")) if ancv else ""
    live_ledger_proof = str(anc_lv.get("sho556_continuity_baseline_anchor_ledger_verify_proof", "")) if anc_lv else ""
    live_pulse_proof = str(anc_pv.get("sho556_continuity_baseline_anchor_pulse_verify_proof", "")) if anc_pv else ""
    live_report_proof = str(anc_rv.get("sho556_continuity_baseline_anchor_report_verify_proof", "")) if anc_rv else ""

    issues = []
    if rec_status != "CONTINUITY_BASELINE_ANCHOR_SEAL_LOCKED_HIGH_ASSURANCE":
        issues.append("CONTINUITY_BASELINE_ANCHOR_SEAL_NOT_LOCKED")
    if not is_valid_hex_digest(rec_seal_digest):
        issues.append("INVALID_CONTINUITY_BASELINE_ANCHOR_SEAL_DIGEST_FORMAT")
    if not is_valid_hex_digest(rec_head):
        issues.append("INVALID_VERIFIED_CHAIN_HEAD")
    if ancv is None or rec_anchor_proof != live_anchor_proof or not is_valid_hex_digest(rec_anchor_proof):
        issues.append("CONTINUITY_BASELINE_ANCHOR_VERIFY_PROOF_MISMATCH")
    if anc_lv is None or rec_ledger_proof != live_ledger_proof or not is_valid_hex_digest(rec_ledger_proof):
        issues.append("CONTINUITY_BASELINE_ANCHOR_LEDGER_VERIFY_PROOF_MISMATCH")
    if anc_pv is None or rec_pulse_proof != live_pulse_proof or not is_valid_hex_digest(rec_pulse_proof):
        issues.append("CONTINUITY_BASELINE_ANCHOR_PULSE_VERIFY_PROOF_MISMATCH")
    if anc_rv is None or rec_report_proof != live_report_proof or not is_valid_hex_digest(rec_report_proof):
        issues.append("CONTINUITY_BASELINE_ANCHOR_REPORT_VERIFY_PROOF_MISMATCH")

    has_alert = len(issues) > 0
    status = (
        "CONTINUITY_BASELINE_ANCHOR_SEAL_VERIFICATION_FAILED"
        if has_alert
        else "CONTINUITY_BASELINE_ANCHOR_SEAL_VERIFIED_HIGH_ASSURANCE"
    )
    verify_proof = sho556_digest(f"CBA_SEAL_VERIFY:{status}:{rec_head}:{rec_seal_digest}:{now_str}")

    report = {
        "verified_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "seal_source": SEAL_FILE,
        "status": status,
        "issue_count": len(issues),
        "issues": issues,
        "verified_chain_head": rec_head,
        "sho556_continuity_baseline_anchor_seal_verify_proof": verify_proof,
    }

    with open(SEAL_VERIFY_FILE, "w", encoding="utf-8") as vf:
        json.dump(report, vf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 CONTINUITY BASELINE ANCHOR SEAL VERIFIER ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Verify Status   : {red_text(status) if has_alert else green_text(status)}")
    print(f"  Checks Result   : {red_text(str(len(issues)) + ' issue(s)') if has_alert else 'Continuity baseline anchor seal & all 4 proofs verified'}")
    print(f"  SHO-556 Proof   : {verify_proof[:44]}...")
    print(f"  Report Saved    : {SEAL_VERIFY_FILE}")
    print("=" * 78)

    if has_alert:
        err = f"[ERROR] Continuity baseline anchor seal verification failed -> {issues}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log("INFO", f"Continuity baseline anchor seal verified -> {SEAL_VERIFY_FILE} (head={rec_head[:16]}...)")


if __name__ == "__main__":
    verify_continuity_baseline_anchor_seal()
