import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.93.0-sho556-snapshot-verifier"
LOG_FILE = "apex_node_core.log"
SNAPSHOT_FILE = "apex_node_maintenance_snapshot_v1_92.json"
SNAPSHOT_VERIFY_FILE = "apex_node_snapshot_verify_v1_93.json"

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


def verify_maintenance_snapshot():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    snap = load_json_safe(SNAPSHOT_FILE)
    if snap is None:
        err = f"[ERROR] Maintenance snapshot '{SNAPSHOT_FILE}' missing or invalid. Run v1.92 first."
        print(red_text(err))
        write_log("ERROR", err)
        return

    av = load_json_safe("apex_node_anchor_verify_v1_87.json")
    cv = load_json_safe("apex_node_cycle_verify_v1_89.json")
    lv = load_json_safe("apex_node_maintenance_ledger_verify_v1_91.json")

    rec_status = str(snap.get("snapshot_status", ""))
    rec_head = str(snap.get("verified_chain_head", ""))
    rec_snap_digest = str(snap.get("sho556_maintenance_snapshot_digest", ""))
    proofs = snap.get("proofs", {}) if isinstance(snap.get("proofs"), dict) else {}

    rec_anchor_proof = str(proofs.get("anchor_verify_proof", ""))
    rec_cycle_proof = str(proofs.get("cycle_verify_proof", ""))
    rec_ledger_proof = str(proofs.get("ledger_verify_proof", ""))

    live_anchor_proof = str(av.get("sho556_anchor_verify_proof", "")) if av else ""
    live_cycle_proof = str(cv.get("sho556_cycle_verify_proof", "")) if cv else ""
    live_ledger_proof = str(lv.get("sho556_ledger_verify_proof", "")) if lv else ""

    issues = []
    if rec_status != "MAINTENANCE_SNAPSHOT_SEALED_HIGH_ASSURANCE":
        issues.append("SNAPSHOT_STATUS_NOT_SEALED")
    if not is_valid_hex_digest(rec_snap_digest):
        issues.append("INVALID_SNAPSHOT_DIGEST_FORMAT")
    if not is_valid_hex_digest(rec_head):
        issues.append("INVALID_VERIFIED_CHAIN_HEAD")
    if av is None or rec_anchor_proof != live_anchor_proof or not is_valid_hex_digest(rec_anchor_proof):
        issues.append("ANCHOR_VERIFY_PROOF_MISMATCH")
    if cv is None or rec_cycle_proof != live_cycle_proof or not is_valid_hex_digest(rec_cycle_proof):
        issues.append("CYCLE_VERIFY_PROOF_MISMATCH")
    if lv is None or rec_ledger_proof != live_ledger_proof or not is_valid_hex_digest(rec_ledger_proof):
        issues.append("LEDGER_VERIFY_PROOF_MISMATCH")

    has_alert = len(issues) > 0
    status = "SNAPSHOT_VERIFICATION_FAILED" if has_alert else "SNAPSHOT_VERIFIED_HIGH_ASSURANCE"
    verify_proof = sho556_digest(f"SNAP_VERIFY:{status}:{rec_head}:{rec_snap_digest}:{now_str}")

    report = {
        "verified_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "snapshot_source": SNAPSHOT_FILE,
        "status": status,
        "issue_count": len(issues),
        "issues": issues,
        "verified_chain_head": rec_head,
        "sho556_snapshot_verify_proof": verify_proof,
    }

    with open(SNAPSHOT_VERIFY_FILE, "w", encoding="utf-8") as vf:
        json.dump(report, vf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 MAINTENANCE SNAPSHOT VERIFIER ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Verify Status   : {red_text(status) if has_alert else green_text(status)}")
    print(f"  Checks Result   : {red_text(str(len(issues)) + ' issue(s)') if has_alert else 'Snapshot & all 3 proofs verified'}")
    print(f"  SHO-556 Proof   : {verify_proof[:44]}...")
    print(f"  Report Saved    : {SNAPSHOT_VERIFY_FILE}")
    print("=" * 78)

    if has_alert:
        err = f"[ERROR] Snapshot verification failed -> {issues}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log("INFO", f"Maintenance snapshot verified -> {SNAPSHOT_VERIFY_FILE} (head={rec_head[:16]}...)")


if __name__ == "__main__":
    verify_maintenance_snapshot()
