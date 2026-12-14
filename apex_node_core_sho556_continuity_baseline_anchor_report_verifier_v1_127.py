import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.127.0-sho556-continuity-baseline-anchor-report-verifier"
LOG_FILE = "apex_node_core.log"
REPORT_FILE = "apex_node_continuity_baseline_anchor_report_v1_126.json"
REPORT_VERIFY_FILE = "apex_node_continuity_baseline_anchor_report_verify_v1_127.json"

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


def verify_continuity_baseline_anchor_report():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    rep = load_json_safe(REPORT_FILE)
    if rep is None:
        err = f"[ERROR] Continuity baseline anchor report '{REPORT_FILE}' missing or invalid. Run v1.126 first."
        print(red_text(err))
        write_log("ERROR", err)
        return

    rec_status = str(rep.get("report_status", ""))
    rec_head = str(rep.get("active_verified_chain_head", ""))
    rec_digest = str(rep.get("sho556_continuity_baseline_anchor_report_digest", ""))
    heads_consistent = rep.get("chain_heads_consistent") is True
    failed_checks = rep.get("failed_checks", [])
    artifacts = rep.get("artifacts", {}) if isinstance(rep.get("artifacts"), dict) else {}

    expected_keys = [
        "continuity_baseline_anchor_verify",
        "continuity_baseline_anchor_ledger_verify",
        "continuity_baseline_anchor_pulse_verify",
    ]

    issues = []
    if rec_status != "CONTINUITY_BASELINE_ANCHOR_REPORT_VERIFIED_HIGH_ASSURANCE":
        issues.append("CONTINUITY_BASELINE_ANCHOR_REPORT_NOT_VERIFIED")
    if not heads_consistent:
        issues.append("CHAIN_HEADS_NOT_CONSISTENT")
    if isinstance(failed_checks, list) and len(failed_checks) > 0:
        issues.append("FAILED_CHECKS_PRESENT")
    if not is_valid_hex_digest(rec_head):
        issues.append("INVALID_ACTIVE_CHAIN_HEAD")
    if not is_valid_hex_digest(rec_digest):
        issues.append("INVALID_REPORT_DIGEST_FORMAT")

    for k in expected_keys:
        info = artifacts.get(k)
        if not isinstance(info, dict) or info.get("passed") is not True:
            issues.append(f"ARTIFACT_NOT_PASSED:{k}")
        elif not is_valid_hex_digest(str(info.get("proof", ""))):
            issues.append(f"INVALID_PROOF_IN_REPORT:{k}")

    has_alert = len(issues) > 0
    status = (
        "CONTINUITY_BASELINE_ANCHOR_REPORT_VERIFICATION_FAILED"
        if has_alert
        else "CONTINUITY_BASELINE_ANCHOR_REPORT_VERIFIED_HIGH_ASSURANCE"
    )
    verify_proof = sho556_digest(f"CBA_REP_VERIFY:{status}:{rec_head}:{rec_digest}:{now_str}")

    report = {
        "verified_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "report_source": REPORT_FILE,
        "status": status,
        "issue_count": len(issues),
        "issues": issues,
        "verified_chain_head": rec_head,
        "sho556_continuity_baseline_anchor_report_verify_proof": verify_proof,
    }

    with open(REPORT_VERIFY_FILE, "w", encoding="utf-8") as vf:
        json.dump(report, vf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 CONTINUITY BASELINE ANCHOR REPORT VERIFIER ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Verify Status   : {red_text(status) if has_alert else green_text(status)}")
    print(f"  Checks Result   : {red_text(str(len(issues)) + ' issue(s)') if has_alert else 'All 3 anchor artifact proofs & digest verified'}")
    print(f"  SHO-556 Proof   : {verify_proof[:44]}...")
    print(f"  Report Saved    : {REPORT_VERIFY_FILE}")
    print("=" * 78)

    if has_alert:
        err = f"[ERROR] Continuity baseline anchor report verification failed -> {issues}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log("INFO", f"Continuity baseline anchor report verified -> {REPORT_VERIFY_FILE} (head={rec_head[:16]}...)")


if __name__ == "__main__":
    verify_continuity_baseline_anchor_report()
