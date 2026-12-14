import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.101.0-sho556-milestone-verifier"
LOG_FILE = "apex_node_core.log"
MILESTONE_FILE = "apex_node_maintenance_milestone_v1_100.json"
MILESTONE_VERIFY_FILE = "apex_node_milestone_verify_v1_101.json"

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


def verify_maintenance_milestone():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    ms = load_json_safe(MILESTONE_FILE)
    if ms is None:
        err = f"[ERROR] Maintenance milestone '{MILESTONE_FILE}' missing or invalid. Run v1.100 first."
        print(red_text(err))
        write_log("ERROR", err)
        return

    lv = load_json_safe("apex_node_maintenance_ledger_verify_v1_91.json")
    sv = load_json_safe("apex_node_snapshot_verify_v1_93.json")
    pv = load_json_safe("apex_node_pulse_verify_v1_95.json")
    sumv = load_json_safe("apex_node_summary_verify_v1_97.json")
    sealv = load_json_safe("apex_node_seal_verify_v1_99.json")

    rec_status = str(ms.get("milestone_status", ""))
    rec_head = str(ms.get("verified_chain_head", ""))
    rec_digest = str(ms.get("sho556_maintenance_milestone_digest", ""))
    proofs = ms.get("proofs", {}) if isinstance(ms.get("proofs"), dict) else {}

    rec_ledger_proof = str(proofs.get("ledger_verify_proof", ""))
    rec_snap_proof = str(proofs.get("snapshot_verify_proof", ""))
    rec_pulse_proof = str(proofs.get("pulse_verify_proof", ""))
    rec_summary_proof = str(proofs.get("summary_verify_proof", ""))
    rec_seal_proof = str(proofs.get("seal_verify_proof", ""))

    live_ledger_proof = str(lv.get("sho556_ledger_verify_proof", "")) if lv else ""
    live_snap_proof = str(sv.get("sho556_snapshot_verify_proof", "")) if sv else ""
    live_pulse_proof = str(pv.get("sho556_pulse_verify_proof", "")) if pv else ""
    live_summary_proof = str(sumv.get("sho556_summary_verify_proof", "")) if sumv else ""
    live_seal_proof = str(sealv.get("sho556_seal_verify_proof", "")) if sealv else ""

    issues = []
    if rec_status != "MAINTENANCE_MILESTONE_RECORDED_HIGH_ASSURANCE":
        issues.append("MILESTONE_STATUS_NOT_RECORDED")
    if not is_valid_hex_digest(rec_digest):
        issues.append("INVALID_MILESTONE_DIGEST_FORMAT")
    if not is_valid_hex_digest(rec_head):
        issues.append("INVALID_VERIFIED_CHAIN_HEAD")
    if lv is None or rec_ledger_proof != live_ledger_proof or not is_valid_hex_digest(rec_ledger_proof):
        issues.append("LEDGER_VERIFY_PROOF_MISMATCH")
    if sv is None or rec_snap_proof != live_snap_proof or not is_valid_hex_digest(rec_snap_proof):
        issues.append("SNAPSHOT_VERIFY_PROOF_MISMATCH")
    if pv is None or rec_pulse_proof != live_pulse_proof or not is_valid_hex_digest(rec_pulse_proof):
        issues.append("PULSE_VERIFY_PROOF_MISMATCH")
    if sumv is None or rec_summary_proof != live_summary_proof or not is_valid_hex_digest(rec_summary_proof):
        issues.append("SUMMARY_VERIFY_PROOF_MISMATCH")
    if sealv is None or rec_seal_proof != live_seal_proof or not is_valid_hex_digest(rec_seal_proof):
        issues.append("SEAL_VERIFY_PROOF_MISMATCH")

    has_alert = len(issues) > 0
    status = "MILESTONE_VERIFICATION_FAILED" if has_alert else "MILESTONE_VERIFIED_HIGH_ASSURANCE"
    verify_proof = sho556_digest(f"MS_VERIFY:{status}:{rec_head}:{rec_digest}:{now_str}")

    report = {
        "verified_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "milestone_source": MILESTONE_FILE,
        "status": status,
        "issue_count": len(issues),
        "issues": issues,
        "verified_chain_head": rec_head,
        "sho556_milestone_verify_proof": verify_proof,
    }

    with open(MILESTONE_VERIFY_FILE, "w", encoding="utf-8") as vf:
        json.dump(report, vf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 MAINTENANCE MILESTONE VERIFIER ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Verify Status   : {red_text(status) if has_alert else green_text(status)}")
    print(f"  Checks Result   : {red_text(str(len(issues)) + ' issue(s)') if has_alert else 'Milestone & all 5 proofs verified'}")
    print(f"  SHO-556 Proof   : {verify_proof[:44]}...")
    print(f"  Report Saved    : {MILESTONE_VERIFY_FILE}")
    print("=" * 78)

    if has_alert:
        err = f"[ERROR] Milestone verification failed -> {issues}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log("INFO", f"Maintenance milestone verified -> {MILESTONE_VERIFY_FILE} (head={rec_head[:16]}...)")


if __name__ == "__main__":
    verify_maintenance_milestone()
