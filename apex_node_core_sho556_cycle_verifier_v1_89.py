import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.89.0-sho556-cycle-verifier"
LOG_FILE = "apex_node_core.log"
CYCLE_FILE = "apex_node_maintenance_cycle_v1_88.json"
CYCLE_VERIFY_FILE = "apex_node_cycle_verify_v1_89.json"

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


def verify_maintenance_cycle():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    cy = load_json_safe(CYCLE_FILE)
    if cy is None:
        err = f"[ERROR] Maintenance cycle report '{CYCLE_FILE}' missing or invalid. Run v1.88 first."
        print(red_text(err))
        write_log("ERROR", err)
        return

    rec_status = str(cy.get("cycle_status", ""))
    rec_head = str(cy.get("active_verified_chain_head", ""))
    rec_proof = str(cy.get("sho556_maintenance_cycle_proof", ""))
    heads_consistent = cy.get("chain_heads_consistent") is True
    failed_stages = cy.get("failed_stages", [])
    stages = cy.get("stages", {}) if isinstance(cy.get("stages"), dict) else {}

    expected_stages = [
        "handover_verify",
        "maintenance_sentinel",
        "baseline_verify",
        "archive_verify",
        "readiness_verify",
        "anchor_verify",
    ]

    issues = []
    if rec_status != "MAINTENANCE_CYCLE_HEALTHY_HIGH_ASSURANCE":
        issues.append("CYCLE_STATUS_NOT_HEALTHY")
    if not heads_consistent:
        issues.append("CHAIN_HEADS_NOT_CONSISTENT")
    if isinstance(failed_stages, list) and len(failed_stages) > 0:
        issues.append("FAILED_STAGES_PRESENT")
    if not is_valid_hex_digest(rec_head):
        issues.append("INVALID_ACTIVE_CHAIN_HEAD")
    if not is_valid_hex_digest(rec_proof):
        issues.append("INVALID_CYCLE_PROOF_FORMAT")

    for st in expected_stages:
        info = stages.get(st)
        if not isinstance(info, dict) or info.get("passed") is not True:
            issues.append(f"STAGE_NOT_PASSED:{st}")

    has_alert = len(issues) > 0
    status = "CYCLE_VERIFICATION_FAILED" if has_alert else "CYCLE_VERIFIED_HIGH_ASSURANCE"
    verify_proof = sho556_digest(f"CYC_VERIFY:{status}:{rec_head}:{rec_proof}:{now_str}")

    report = {
        "verified_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "cycle_source": CYCLE_FILE,
        "status": status,
        "issue_count": len(issues),
        "issues": issues,
        "verified_chain_head": rec_head,
        "sho556_cycle_verify_proof": verify_proof,
    }

    with open(CYCLE_VERIFY_FILE, "w", encoding="utf-8") as vf:
        json.dump(report, vf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 MAINTENANCE CYCLE VERIFIER ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Verify Status   : {red_text(status) if has_alert else green_text(status)}")
    print(f"  Checks Result   : {red_text(str(len(issues)) + ' issue(s)') if has_alert else 'All 6 stages & chain head verified'}")
    print(f"  SHO-556 Proof   : {verify_proof[:44]}...")
    print(f"  Report Saved    : {CYCLE_VERIFY_FILE}")
    print("=" * 78)

    if has_alert:
        err = f"[ERROR] Cycle verification failed -> {issues}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log("INFO", f"Maintenance cycle verified -> {CYCLE_VERIFY_FILE} (head={rec_head[:16]}...)")


if __name__ == "__main__":
    verify_maintenance_cycle()
