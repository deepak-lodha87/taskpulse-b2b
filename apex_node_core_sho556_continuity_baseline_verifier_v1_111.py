import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.111.0-sho556-continuity-baseline-verifier"
LOG_FILE = "apex_node_core.log"
BASELINE_FILE = "apex_node_continuity_baseline_v1_110.json"
BASELINE_VERIFY_FILE = "apex_node_continuity_baseline_verify_v1_111.json"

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


def verify_continuity_baseline():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    bl = load_json_safe(BASELINE_FILE)
    if bl is None:
        err = f"[ERROR] Continuity baseline '{BASELINE_FILE}' missing or invalid. Run v1.110 first."
        print(red_text(err))
        write_log("ERROR", err)
        return

    mlv = load_json_safe("apex_node_milestone_ledger_verify_v1_103.json")
    cpv = load_json_safe("apex_node_continuity_pulse_verify_v1_105.json")
    crv = load_json_safe("apex_node_continuity_report_verify_v1_107.json")
    csv = load_json_safe("apex_node_continuity_seal_verify_v1_109.json")

    rec_status = str(bl.get("baseline_status", ""))
    rec_head = str(bl.get("verified_chain_head", ""))
    rec_digest = str(bl.get("sho556_continuity_baseline_digest", ""))
    proofs = bl.get("proofs", {}) if isinstance(bl.get("proofs"), dict) else {}

    rec_ledger_proof = str(proofs.get("milestone_ledger_verify_proof", ""))
    rec_pulse_proof = str(proofs.get("continuity_pulse_verify_proof", ""))
    rec_report_proof = str(proofs.get("continuity_report_verify_proof", ""))
    rec_seal_proof = str(proofs.get("continuity_seal_verify_proof", ""))

    live_ledger_proof = str(mlv.get("sho556_milestone_ledger_verify_proof", "")) if mlv else ""
    live_pulse_proof = str(cpv.get("sho556_continuity_pulse_verify_proof", "")) if cpv else ""
    live_report_proof = str(crv.get("sho556_continuity_report_verify_proof", "")) if crv else ""
    live_seal_proof = str(csv.get("sho556_continuity_seal_verify_proof", "")) if csv else ""

    issues = []
    if rec_status != "CONTINUITY_BASELINE_LOCKED_HIGH_ASSURANCE":
        issues.append("CONTINUITY_BASELINE_NOT_LOCKED")
    if not is_valid_hex_digest(rec_digest):
        issues.append("INVALID_CONTINUITY_BASELINE_DIGEST_FORMAT")
    if not is_valid_hex_digest(rec_head):
        issues.append("INVALID_VERIFIED_CHAIN_HEAD")
    if mlv is None or rec_ledger_proof != live_ledger_proof or not is_valid_hex_digest(rec_ledger_proof):
        issues.append("MILESTONE_LEDGER_VERIFY_PROOF_MISMATCH")
    if cpv is None or rec_pulse_proof != live_pulse_proof or not is_valid_hex_digest(rec_pulse_proof):
        issues.append("CONTINUITY_PULSE_VERIFY_PROOF_MISMATCH")
    if crv is None or rec_report_proof != live_report_proof or not is_valid_hex_digest(rec_report_proof):
        issues.append("CONTINUITY_REPORT_VERIFY_PROOF_MISMATCH")
    if csv is None or rec_seal_proof != live_seal_proof or not is_valid_hex_digest(rec_seal_proof):
        issues.append("CONTINUITY_SEAL_VERIFY_PROOF_MISMATCH")

    has_alert = len(issues) > 0
    status = "CONTINUITY_BASELINE_VERIFICATION_FAILED" if has_alert else "CONTINUITY_BASELINE_VERIFIED_HIGH_ASSURANCE"
    verify_proof = sho556_digest(f"CONT_BASE_VERIFY:{status}:{rec_head}:{rec_digest}:{now_str}")

    report = {
        "verified_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "baseline_source": BASELINE_FILE,
        "status": status,
        "issue_count": len(issues),
        "issues": issues,
        "verified_chain_head": rec_head,
        "sho556_continuity_baseline_verify_proof": verify_proof,
    }

    with open(BASELINE_VERIFY_FILE, "w", encoding="utf-8") as vf:
        json.dump(report, vf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 CONTINUITY BASELINE VERIFIER ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Verify Status   : {red_text(status) if has_alert else green_text(status)}")
    print(f"  Checks Result   : {red_text(str(len(issues)) + ' issue(s)') if has_alert else 'Continuity baseline & all 4 proofs verified'}")
    print(f"  SHO-556 Proof   : {verify_proof[:44]}...")
    print(f"  Report Saved    : {BASELINE_VERIFY_FILE}")
    print("=" * 78)

    if has_alert:
        err = f"[ERROR] Continuity baseline verification failed -> {issues}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log("INFO", f"Continuity baseline verified -> {BASELINE_VERIFY_FILE} (head={rec_head[:16]}...)")


if __name__ == "__main__":
    verify_continuity_baseline()
