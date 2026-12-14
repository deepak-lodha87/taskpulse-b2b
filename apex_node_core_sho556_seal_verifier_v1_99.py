import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.99.0-sho556-seal-verifier"
LOG_FILE = "apex_node_core.log"
SEAL_FILE = "apex_node_maintenance_seal_v1_98.json"
SEAL_VERIFY_FILE = "apex_node_seal_verify_v1_99.json"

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


def verify_maintenance_seal():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    sl = load_json_safe(SEAL_FILE)
    if sl is None:
        err = f"[ERROR] Maintenance seal '{SEAL_FILE}' missing or invalid. Run v1.98 first."
        print(red_text(err))
        write_log("ERROR", err)
        return

    av = load_json_safe("apex_node_anchor_verify_v1_87.json")
    lv = load_json_safe("apex_node_maintenance_ledger_verify_v1_91.json")
    sv = load_json_safe("apex_node_snapshot_verify_v1_93.json")
    sumv = load_json_safe("apex_node_summary_verify_v1_97.json")

    rec_status = str(sl.get("seal_status", ""))
    rec_head = str(sl.get("verified_chain_head", ""))
    rec_seal_digest = str(sl.get("sho556_maintenance_seal_digest", ""))
    proofs = sl.get("proofs", {}) if isinstance(sl.get("proofs"), dict) else {}

    rec_anchor_proof = str(proofs.get("anchor_verify_proof", ""))
    rec_ledger_proof = str(proofs.get("ledger_verify_proof", ""))
    rec_snap_proof = str(proofs.get("snapshot_verify_proof", ""))
    rec_summary_proof = str(proofs.get("summary_verify_proof", ""))

    live_anchor_proof = str(av.get("sho556_anchor_verify_proof", "")) if av else ""
    live_ledger_proof = str(lv.get("sho556_ledger_verify_proof", "")) if lv else ""
    live_snap_proof = str(sv.get("sho556_snapshot_verify_proof", "")) if sv else ""
    live_summary_proof = str(sumv.get("sho556_summary_verify_proof", "")) if sumv else ""

    issues = []
    if rec_status != "MAINTENANCE_SEAL_LOCKED_HIGH_ASSURANCE":
        issues.append("SEAL_STATUS_NOT_LOCKED")
    if not is_valid_hex_digest(rec_seal_digest):
        issues.append("INVALID_SEAL_DIGEST_FORMAT")
    if not is_valid_hex_digest(rec_head):
        issues.append("INVALID_VERIFIED_CHAIN_HEAD")
    if av is None or rec_anchor_proof != live_anchor_proof or not is_valid_hex_digest(rec_anchor_proof):
        issues.append("ANCHOR_VERIFY_PROOF_MISMATCH")
    if lv is None or rec_ledger_proof != live_ledger_proof or not is_valid_hex_digest(rec_ledger_proof):
        issues.append("LEDGER_VERIFY_PROOF_MISMATCH")
    if sv is None or rec_snap_proof != live_snap_proof or not is_valid_hex_digest(rec_snap_proof):
        issues.append("SNAPSHOT_VERIFY_PROOF_MISMATCH")
    if sumv is None or rec_summary_proof != live_summary_proof or not is_valid_hex_digest(rec_summary_proof):
        issues.append("SUMMARY_VERIFY_PROOF_MISMATCH")

    has_alert = len(issues) > 0
    status = "SEAL_VERIFICATION_FAILED" if has_alert else "SEAL_VERIFIED_HIGH_ASSURANCE"
    verify_proof = sho556_digest(f"SEAL_VERIFY:{status}:{rec_head}:{rec_seal_digest}:{now_str}")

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
        "sho556_seal_verify_proof": verify_proof,
    }

    with open(SEAL_VERIFY_FILE, "w", encoding="utf-8") as vf:
        json.dump(report, vf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 MAINTENANCE SEAL VERIFIER ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Verify Status   : {red_text(status) if has_alert else green_text(status)}")
    print(f"  Checks Result   : {red_text(str(len(issues)) + ' issue(s)') if has_alert else 'Seal & all 4 proofs verified'}")
    print(f"  SHO-556 Proof   : {verify_proof[:44]}...")
    print(f"  Report Saved    : {SEAL_VERIFY_FILE}")
    print("=" * 78)

    if has_alert:
        err = f"[ERROR] Seal verification failed -> {issues}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log("INFO", f"Maintenance seal verified -> {SEAL_VERIFY_FILE} (head={rec_head[:16]}...)")


if __name__ == "__main__":
    verify_maintenance_seal()
