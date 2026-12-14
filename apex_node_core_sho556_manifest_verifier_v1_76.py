import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.76.0-sho556-manifest-verifier"
LOG_FILE = "apex_node_core.log"
MANIFEST_FILE = "apex_node_release_manifest_v1_75.json"
MANIFEST_VERIFY_FILE = "apex_node_manifest_verify_v1_76.json"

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


def verify_release_manifest():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    mf = load_json_safe(MANIFEST_FILE)
    if mf is None:
        err = f"[ERROR] Release manifest '{MANIFEST_FILE}' missing or invalid. Run v1.75 first."
        print(red_text(err))
        write_log("ERROR", err)
        return

    sv = load_json_safe("apex_node_snapshot_verify_v1_71.json")
    rg = load_json_safe("apex_node_release_gate_v1_72.json")
    cv = load_json_safe("apex_node_audit_chain_verify_v1_74.json")

    refs = mf.get("references", {}) if isinstance(mf.get("references"), dict) else {}
    rec_snap_proof = str(refs.get("snapshot_verify_proof", ""))
    rec_gate_proof = str(refs.get("release_gate_proof", ""))
    rec_chain_head = str(refs.get("verified_chain_head", ""))
    rec_manifest_digest = str(mf.get("sho556_release_manifest_digest", ""))

    live_snap_proof = str(sv.get("sho556_snapshot_verify_proof", "")) if sv else ""
    live_gate_proof = str(rg.get("sho556_gate_proof", "")) if rg else ""
    live_chain_head = str(cv.get("computed_chain_head", "")) if cv else ""

    mismatches = []
    if mf.get("manifest_status") != "RELEASE_MANIFEST_READY_HIGH_ASSURANCE":
        mismatches.append("MANIFEST_STATUS_NOT_READY")
    if sv is None or rec_snap_proof != live_snap_proof or not rec_snap_proof:
        mismatches.append("SNAPSHOT_VERIFY_PROOF_MISMATCH")
    if rg is None or rec_gate_proof != live_gate_proof or not rec_gate_proof:
        mismatches.append("RELEASE_GATE_PROOF_MISMATCH")
    if cv is None or rec_chain_head != live_chain_head or not rec_chain_head:
        mismatches.append("VERIFIED_CHAIN_HEAD_MISMATCH")

    digest_valid = len(rec_manifest_digest) >= 32 and all(c in "0123456789abcdef" for c in rec_manifest_digest)
    if not digest_valid:
        mismatches.append("INVALID_MANIFEST_DIGEST_FORMAT")

    has_alert = len(mismatches) > 0
    status = "MANIFEST_VERIFICATION_FAILED" if has_alert else "MANIFEST_VERIFIED_HIGH_ASSURANCE"
    proof = sho556_digest(f"MANIFEST_VERIFY:{status}:{rec_chain_head}:{rec_manifest_digest}:{now_str}")

    report = {
        "verified_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "manifest_source": MANIFEST_FILE,
        "status": status,
        "mismatch_count": len(mismatches),
        "mismatches": mismatches,
        "verified_chain_head": rec_chain_head,
        "sho556_manifest_verify_proof": proof,
    }

    with open(MANIFEST_VERIFY_FILE, "w", encoding="utf-8") as out:
        json.dump(report, out, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 RELEASE MANIFEST VERIFIER ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Verify Status   : {red_text(status) if has_alert else green_text(status)}")
    print(f"  Checks Result   : {red_text(str(len(mismatches)) + ' mismatch(es)') if has_alert else 'All references & proofs matched'}")
    print(f"  SHO-556 Proof   : {proof[:44]}...")
    print(f"  Report Saved    : {MANIFEST_VERIFY_FILE}")
    print("=" * 78)

    if has_alert:
        err = f"[ERROR] Manifest verification failed -> {mismatches}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log("INFO", f"Release manifest verified -> {MANIFEST_VERIFY_FILE} (head={rec_chain_head[:16]}...)")


if __name__ == "__main__":
    verify_release_manifest()
