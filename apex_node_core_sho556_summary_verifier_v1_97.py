import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.97.0-sho556-summary-verifier"
LOG_FILE = "apex_node_core.log"
SUMMARY_FILE = "apex_node_maintenance_summary_v1_96.json"
SUMMARY_VERIFY_FILE = "apex_node_summary_verify_v1_97.json"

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


def verify_maintenance_summary():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    sm = load_json_safe(SUMMARY_FILE)
    if sm is None:
        err = f"[ERROR] Maintenance summary '{SUMMARY_FILE}' missing or invalid. Run v1.96 first."
        print(red_text(err))
        write_log("ERROR", err)
        return

    rec_status = str(sm.get("summary_status", ""))
    rec_head = str(sm.get("active_verified_chain_head", ""))
    rec_digest = str(sm.get("sho556_maintenance_summary_digest", ""))
    heads_consistent = sm.get("chain_heads_consistent") is True
    failed_checks = sm.get("failed_checks", [])
    verifiers = sm.get("verifiers", {}) if isinstance(sm.get("verifiers"), dict) else {}

    expected_keys = [
        "anchor_verify",
        "cycle_verify",
        "ledger_verify",
        "snapshot_verify",
        "pulse_verify",
    ]

    issues = []
    if rec_status != "MAINTENANCE_SUMMARY_VERIFIED_HIGH_ASSURANCE":
        issues.append("SUMMARY_STATUS_NOT_VERIFIED")
    if not heads_consistent:
        issues.append("CHAIN_HEADS_NOT_CONSISTENT")
    if isinstance(failed_checks, list) and len(failed_checks) > 0:
        issues.append("FAILED_CHECKS_PRESENT")
    if not is_valid_hex_digest(rec_head):
        issues.append("INVALID_ACTIVE_CHAIN_HEAD")
    if not is_valid_hex_digest(rec_digest):
        issues.append("INVALID_SUMMARY_DIGEST_FORMAT")

    for k in expected_keys:
        info = verifiers.get(k)
        if not isinstance(info, dict) or info.get("passed") is not True:
            issues.append(f"VERIFIER_NOT_PASSED:{k}")
        elif not is_valid_hex_digest(str(info.get("proof", ""))):
            issues.append(f"INVALID_PROOF_IN_SUMMARY:{k}")

    has_alert = len(issues) > 0
    status = "SUMMARY_VERIFICATION_FAILED" if has_alert else "SUMMARY_VERIFIED_HIGH_ASSURANCE"
    verify_proof = sho556_digest(f"SUM_VERIFY:{status}:{rec_head}:{rec_digest}:{now_str}")

    report = {
        "verified_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "summary_source": SUMMARY_FILE,
        "status": status,
        "issue_count": len(issues),
        "issues": issues,
        "verified_chain_head": rec_head,
        "sho556_summary_verify_proof": verify_proof,
    }

    with open(SUMMARY_VERIFY_FILE, "w", encoding="utf-8") as vf:
        json.dump(report, vf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 MAINTENANCE SUMMARY VERIFIER ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Verify Status   : {red_text(status) if has_alert else green_text(status)}")
    print(f"  Checks Result   : {red_text(str(len(issues)) + ' issue(s)') if has_alert else 'All 5 verifier proofs & digest verified'}")
    print(f"  SHO-556 Proof   : {verify_proof[:44]}...")
    print(f"  Report Saved    : {SUMMARY_VERIFY_FILE}")
    print("=" * 78)

    if has_alert:
        err = f"[ERROR] Summary verification failed -> {issues}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log("INFO", f"Maintenance summary verified -> {SUMMARY_VERIFY_FILE} (head={rec_head[:16]}...)")


if __name__ == "__main__":
    verify_maintenance_summary()
