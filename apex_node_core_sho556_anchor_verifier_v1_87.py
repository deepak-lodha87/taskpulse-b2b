import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.87.0-sho556-anchor-verifier"
LOG_FILE = "apex_node_core.log"
ANCHOR_FILE = "apex_node_continuity_anchor_v1_86.json"
ANCHOR_VERIFY_FILE = "apex_node_anchor_verify_v1_87.json"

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


def verify_continuity_anchor():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    anc = load_json_safe(ANCHOR_FILE)
    if anc is None:
        err = f"[ERROR] Continuity anchor '{ANCHOR_FILE}' missing or invalid. Run v1.86 first."
        print(red_text(err))
        write_log("ERROR", err)
        return

    bv = load_json_safe("apex_node_baseline_verify_v1_81.json")
    av = load_json_safe("apex_node_archive_verify_v1_83.json")
    rv = load_json_safe("apex_node_readiness_verify_v1_85.json")

    rec_status = str(anc.get("anchor_status", ""))
    rec_digest = str(anc.get("sho556_continuity_anchor_digest", ""))
    resume = anc.get("resume_point", {}) if isinstance(anc.get("resume_point"), dict) else {}

    rec_head = str(resume.get("verified_chain_head", ""))
    rec_base_proof = str(resume.get("baseline_verify_proof", ""))
    rec_arch_proof = str(resume.get("archive_verify_proof", ""))
    rec_ready_proof = str(resume.get("readiness_verify_proof", ""))

    live_head = str(rv.get("verified_chain_head", "")) if rv else ""
    live_base_proof = str(bv.get("sho556_baseline_verify_proof", "")) if bv else ""
    live_arch_proof = str(av.get("sho556_archive_verify_proof", "")) if av else ""
    live_ready_proof = str(rv.get("sho556_readiness_verify_proof", "")) if rv else ""

    issues = []
    if rec_status != "CONTINUITY_ANCHOR_LOCKED_HIGH_ASSURANCE":
        issues.append("ANCHOR_STATUS_NOT_LOCKED")
    if not is_valid_hex_digest(rec_digest):
        issues.append("INVALID_ANCHOR_DIGEST_FORMAT")
    if not is_valid_hex_digest(rec_head) or (live_head and rec_head != live_head):
        issues.append("CHAIN_HEAD_MISMATCH")
    if bv is None or rec_base_proof != live_base_proof or not is_valid_hex_digest(rec_base_proof):
        issues.append("BASELINE_PROOF_MISMATCH")
    if av is None or rec_arch_proof != live_arch_proof or not is_valid_hex_digest(rec_arch_proof):
        issues.append("ARCHIVE_PROOF_MISMATCH")
    if rv is None or rec_ready_proof != live_ready_proof or not is_valid_hex_digest(rec_ready_proof):
        issues.append("READINESS_PROOF_MISMATCH")

    has_alert = len(issues) > 0
    status = "ANCHOR_VERIFICATION_FAILED" if has_alert else "ANCHOR_VERIFIED_HIGH_ASSURANCE"
    proof = sho556_digest(f"ANC_VERIFY:{status}:{rec_head}:{rec_digest}:{now_str}")

    report = {
        "verified_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "anchor_source": ANCHOR_FILE,
        "status": status,
        "issue_count": len(issues),
        "issues": issues,
        "verified_chain_head": rec_head,
        "sho556_anchor_verify_proof": proof,
    }

    with open(ANCHOR_VERIFY_FILE, "w", encoding="utf-8") as vf:
        json.dump(report, vf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 CONTINUITY ANCHOR VERIFIER ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Verify Status   : {red_text(status) if has_alert else green_text(status)}")
    print(f"  Checks Result   : {red_text(str(len(issues)) + ' issue(s)') if has_alert else 'Anchor & resume proofs verified'}")
    print(f"  SHO-556 Proof   : {proof[:44]}...")
    print(f"  Report Saved    : {ANCHOR_VERIFY_FILE}")
    print("=" * 78)

    if has_alert:
        err = f"[ERROR] Anchor verification failed -> {issues}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log("INFO", f"Continuity anchor verified -> {ANCHOR_VERIFY_FILE} (head={rec_head[:16]}...)")


if __name__ == "__main__":
    verify_continuity_anchor()
