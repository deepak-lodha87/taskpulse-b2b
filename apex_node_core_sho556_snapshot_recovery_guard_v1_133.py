import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.133.0-sho556-snapshot-recovery-guard"
LOG_FILE = "apex_node_core.log"
GUARD_VERIFY_FILE = "apex_node_fail_safe_tamper_guard_verify_v1_132.json"
RECOVERY_REPORT_FILE = "apex_node_snapshot_recovery_guard_v1_133.json"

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


def run_snapshot_recovery_guard():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    gv = load_json_safe(GUARD_VERIFY_FILE)
    if gv is None:
        err = f"[ERROR] Tamper guard verification '{GUARD_VERIFY_FILE}' missing or invalid. Run v1.132 first."
        print(red_text(err))
        write_log("ERROR", err)
        return

    guard_verified = gv.get("status") == "FAIL_SAFE_TAMPER_GUARD_VERIFIED_HIGH_ASSURANCE"
    rec_head = str(gv.get("verified_chain_head", ""))

    checkpoints = [
        (
            "continuity_baseline_seal_verify",
            "apex_node_continuity_baseline_seal_verify_v1_119.json",
            "CONTINUITY_BASELINE_SEAL_VERIFIED_HIGH_ASSURANCE",
            "sho556_continuity_baseline_seal_verify_proof",
        ),
        (
            "continuity_baseline_anchor_verify",
            "apex_node_continuity_baseline_anchor_verify_v1_121.json",
            "CONTINUITY_BASELINE_ANCHOR_VERIFIED_HIGH_ASSURANCE",
            "sho556_continuity_baseline_anchor_verify_proof",
        ),
        (
            "continuity_baseline_anchor_seal_verify",
            "apex_node_continuity_baseline_anchor_seal_verify_v1_129.json",
            "CONTINUITY_BASELINE_ANCHOR_SEAL_VERIFIED_HIGH_ASSURANCE",
            "sho556_continuity_baseline_anchor_seal_verify_proof",
        ),
    ]

    valid_checkpoints = []
    missing_or_invalid = []
    for name, path, expected_status, proof_key in checkpoints:
        doc = load_json_safe(path)
        obs = str(doc.get("status", "")) if doc else ""
        head = str(doc.get("verified_chain_head", "")) if doc else ""
        proof = str(doc.get(proof_key, "")) if doc else ""
        ok = bool(
            doc is not None
            and obs == expected_status
            and is_valid_hex_digest(head)
            and is_valid_hex_digest(proof)
        )
        if ok:
            valid_checkpoints.append({
                "checkpoint": name,
                "file": path,
                "chain_head": head,
                "proof": proof,
            })
        else:
            missing_or_invalid.append(name)

    anchor_seal_ok = any(c["checkpoint"] == "continuity_baseline_anchor_seal_verify" for c in valid_checkpoints)
    recovery_ready = guard_verified and anchor_seal_ok and (len(missing_or_invalid) == 0)

    recovery_status = (
        "SNAPSHOT_RECOVERY_GUARD_READY_HIGH_ASSURANCE"
        if recovery_ready
        else "SNAPSHOT_RECOVERY_GUARD_ROLLBACK_REQUIRED"
    )
    fallback_target = (
        valid_checkpoints[-1]["checkpoint"]
        if len(valid_checkpoints) > 0
        else "NONE_AVAILABLE"
    )
    recovery_digest = sho556_digest(
        f"RECOVERY_GUARD:{recovery_status}:{rec_head}:{fallback_target}:{len(valid_checkpoints)}:{now_str}"
    )

    report = {
        "evaluated_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "recovery_status": recovery_status,
        "recovery_ready": recovery_ready,
        "tamper_guard_verified": guard_verified,
        "fallback_checkpoint_target": fallback_target,
        "valid_checkpoints_count": len(valid_checkpoints),
        "missing_or_invalid_checkpoints": missing_or_invalid,
        "verified_chain_head": rec_head,
        "valid_checkpoints": valid_checkpoints,
        "sho556_snapshot_recovery_guard_digest": recovery_digest,
    }

    with open(RECOVERY_REPORT_FILE, "w", encoding="utf-8") as rf:
        json.dump(report, rf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 SNAPSHOT RECOVERY GUARD ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Recovery Status : {green_text(recovery_status) if recovery_ready else red_text(recovery_status)}")
    print(f"  Fallback Target : {fallback_target}")
    print(f"  Valid Checkpts  : {len(valid_checkpoints)}/{len(checkpoints)}")
    print(f"  SHO-556 Digest  : {recovery_digest[:44]}...")
    print(f"  Report Saved    : {RECOVERY_REPORT_FILE}")
    print("=" * 78)

    if not recovery_ready:
        err = f"[ERROR] Snapshot recovery guard requires rollback; guard_ok={guard_verified}, bad={missing_or_invalid}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log("INFO", f"Snapshot recovery guard ready (target={fallback_target}) -> {RECOVERY_REPORT_FILE}")


if __name__ == "__main__":
    run_snapshot_recovery_guard()
