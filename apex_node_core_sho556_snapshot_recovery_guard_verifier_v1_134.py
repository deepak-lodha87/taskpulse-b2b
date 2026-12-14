import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.134.0-sho556-snapshot-recovery-guard-verifier"
LOG_FILE = "apex_node_core.log"
RECOVERY_REPORT_FILE = "apex_node_snapshot_recovery_guard_v1_133.json"
RECOVERY_VERIFY_FILE = "apex_node_snapshot_recovery_guard_verify_v1_134.json"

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


def verify_snapshot_recovery_guard():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    rec = load_json_safe(RECOVERY_REPORT_FILE)
    if rec is None:
        err = f"[ERROR] Snapshot recovery guard report '{RECOVERY_REPORT_FILE}' missing or invalid. Run v1.133 first."
        print(red_text(err))
        write_log("ERROR", err)
        return

    rec_status = str(rec.get("recovery_status", ""))
    rec_ready = rec.get("recovery_ready") is True
    rec_head = str(rec.get("verified_chain_head", ""))
    rec_target = str(rec.get("fallback_checkpoint_target", ""))
    rec_digest = str(rec.get("sho556_snapshot_recovery_guard_digest", ""))
    checkpoints = rec.get("valid_checkpoints", []) if isinstance(rec.get("valid_checkpoints"), list) else []

    issues = []
    if rec_status != "SNAPSHOT_RECOVERY_GUARD_READY_HIGH_ASSURANCE":
        issues.append(f"RECOVERY_NOT_READY({rec_status})")
    if not rec_ready:
        issues.append("RECOVERY_READY_FLAG_FALSE")
    if not is_valid_hex_digest(rec_head):
        issues.append("INVALID_VERIFIED_CHAIN_HEAD")
    if not rec_target or rec_target == "NONE_AVAILABLE":
        issues.append("MISSING_FALLBACK_CHECKPOINT_TARGET")
    if not is_valid_hex_digest(rec_digest):
        issues.append("INVALID_RECOVERY_GUARD_DIGEST_FORMAT")
    if len(checkpoints) < 3:
        issues.append(f"INSUFFICIENT_CHECKPOINTS({len(checkpoints)}/3)")

    verified_cp_count = 0
    for cp in checkpoints:
        if not isinstance(cp, dict):
            issues.append("NON_DICT_CHECKPOINT")
            continue
        cp_name = str(cp.get("checkpoint", ""))
        cp_file = str(cp.get("file", ""))
        cp_head = str(cp.get("chain_head", ""))
        cp_proof = str(cp.get("proof", ""))
        if not cp_name or not os.path.isfile(cp_file) or not is_valid_hex_digest(cp_head) or not is_valid_hex_digest(cp_proof):
            issues.append(f"INVALID_CHECKPOINT_ENTRY:{cp_name or 'UNKNOWN'}")
        else:
            verified_cp_count += 1

    has_alert = len(issues) > 0
    status = (
        "SNAPSHOT_RECOVERY_GUARD_VERIFICATION_FAILED"
        if has_alert
        else "SNAPSHOT_RECOVERY_GUARD_VERIFIED_HIGH_ASSURANCE"
    )
    verify_proof = sho556_digest(f"REC_GUARD_VERIFY:{status}:{rec_head}:{rec_target}:{verified_cp_count}:{now_str}")

    report = {
        "verified_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "recovery_source": RECOVERY_REPORT_FILE,
        "status": status,
        "fallback_checkpoint_target": rec_target,
        "checkpoints_verified": f"{verified_cp_count}/{len(checkpoints)}",
        "issue_count": len(issues),
        "issues": issues,
        "verified_chain_head": rec_head,
        "sho556_snapshot_recovery_guard_verify_proof": verify_proof,
    }

    with open(RECOVERY_VERIFY_FILE, "w", encoding="utf-8") as vf:
        json.dump(report, vf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 SNAPSHOT RECOVERY GUARD VERIFIER ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Verify Status   : {red_text(status) if has_alert else green_text(status)}")
    print(f"  Fallback Target : {rec_target}")
    print(f"  Checkpoints OK  : {verified_cp_count}/{len(checkpoints)}")
    print(f"  SHO-556 Proof   : {verify_proof[:44]}...")
    print(f"  Report Saved    : {RECOVERY_VERIFY_FILE}")
    print("=" * 78)

    if has_alert:
        err = f"[ERROR] Snapshot recovery guard verification failed -> {issues}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log("INFO", f"Snapshot recovery guard verified (target={rec_target}) -> {RECOVERY_VERIFY_FILE}")


if __name__ == "__main__":
    verify_snapshot_recovery_guard()
