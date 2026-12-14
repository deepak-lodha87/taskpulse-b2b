import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.78.0-sho556-handover-verifier"
LOG_FILE = "apex_node_core.log"
HANDOVER_FILE = "apex_node_release_handover_v1_77.json"
HANDOVER_VERIFY_FILE = "apex_node_handover_verify_v1_78.json"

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


def verify_release_handover():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    ho = load_json_safe(HANDOVER_FILE)
    if ho is None:
        err = f"[ERROR] Handover file '{HANDOVER_FILE}' missing or invalid. Run v1.77 first."
        print(red_text(err))
        write_log("ERROR", err)
        return

    mv = load_json_safe("apex_node_manifest_verify_v1_76.json")

    rec_status = str(ho.get("handover_status", ""))
    rec_head = str(ho.get("verified_chain_head", ""))
    rec_manifest_digest = str(ho.get("release_manifest_digest", ""))
    rec_handover_digest = str(ho.get("sho556_handover_digest", ""))

    live_head = str(mv.get("verified_chain_head", "")) if mv else ""

    issues = []
    if rec_status != "RELEASE_HANDOVER_COMPLETE_HIGH_ASSURANCE":
        issues.append("HANDOVER_STATUS_NOT_COMPLETE")
    if mv is None or mv.get("status") != "MANIFEST_VERIFIED_HIGH_ASSURANCE":
        issues.append("MANIFEST_VERIFY_NOT_HIGH_ASSURANCE")
    if not rec_head or (live_head and rec_head != live_head):
        issues.append("CHAIN_HEAD_MISMATCH")

    digest_ok = len(rec_handover_digest) >= 32 and all(c in "0123456789abcdef" for c in rec_handover_digest)
    if not digest_ok:
        issues.append("INVALID_HANDOVER_DIGEST_FORMAT")

    has_alert = len(issues) > 0
    status = "HANDOVER_VERIFICATION_FAILED" if has_alert else "HANDOVER_VERIFIED_HIGH_ASSURANCE"
    proof = sho556_digest(f"HO_VERIFY:{status}:{rec_head}:{rec_manifest_digest}:{now_str}")

    report = {
        "verified_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "handover_source": HANDOVER_FILE,
        "status": status,
        "issue_count": len(issues),
        "issues": issues,
        "verified_chain_head": rec_head,
        "sho556_handover_verify_proof": proof,
    }

    with open(HANDOVER_VERIFY_FILE, "w", encoding="utf-8") as vf:
        json.dump(report, vf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 HANDOVER VERIFIER ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Verify Status   : {red_text(status) if has_alert else green_text(status)}")
    print(f"  Checks Result   : {red_text(str(len(issues)) + ' issue(s)') if has_alert else 'Handover & chain head verified'}")
    print(f"  SHO-556 Proof   : {proof[:44]}...")
    print(f"  Report Saved    : {HANDOVER_VERIFY_FILE}")
    print("=" * 78)

    if has_alert:
        err = f"[ERROR] Handover verification failed -> {issues}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log("INFO", f"Handover verified -> {HANDOVER_VERIFY_FILE} (head={rec_head[:16]}...)")


if __name__ == "__main__":
    verify_release_handover()
