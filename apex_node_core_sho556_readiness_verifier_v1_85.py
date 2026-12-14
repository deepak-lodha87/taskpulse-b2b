import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.85.0-sho556-readiness-verifier"
LOG_FILE = "apex_node_core.log"
READINESS_FILE = "apex_node_operational_readiness_v1_84.json"
READINESS_VERIFY_FILE = "apex_node_readiness_verify_v1_85.json"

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


def verify_operational_readiness():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    rd = load_json_safe(READINESS_FILE)
    if rd is None:
        err = f"[ERROR] Readiness report '{READINESS_FILE}' missing or invalid. Run v1.84 first."
        print(red_text(err))
        write_log("ERROR", err)
        return

    av = load_json_safe("apex_node_archive_verify_v1_83.json")

    rec_status = str(rd.get("readiness_status", ""))
    rec_head = str(rd.get("verified_chain_head", ""))
    rec_arch_proof = str(rd.get("archive_verify_proof", ""))
    rec_ready_proof = str(rd.get("sho556_readiness_proof", ""))
    gates = rd.get("gates", {}) if isinstance(rd.get("gates"), dict) else {}

    required_gates = [
        "handover_verified",
        "sentinel_stable",
        "baseline_verified",
        "archive_verified",
    ]

    issues = []
    if rec_status != "OPERATIONAL_READY_HIGH_ASSURANCE":
        issues.append("READINESS_STATUS_NOT_READY")

    for g in required_gates:
        if gates.get(g) is not True:
            issues.append(f"GATE_NOT_TRUE:{g}")

    if not is_valid_hex_digest(rec_head):
        issues.append("INVALID_VERIFIED_CHAIN_HEAD")

    live_arch_proof = str(av.get("sho556_archive_verify_proof", "")) if av else ""
    if av is None or rec_arch_proof != live_arch_proof or not is_valid_hex_digest(rec_arch_proof):
        issues.append("ARCHIVE_VERIFY_PROOF_MISMATCH")

    if not is_valid_hex_digest(rec_ready_proof):
        issues.append("INVALID_READINESS_PROOF_FORMAT")

    has_alert = len(issues) > 0
    status = "READINESS_VERIFICATION_FAILED" if has_alert else "READINESS_VERIFIED_HIGH_ASSURANCE"
    proof = sho556_digest(f"RD_VERIFY:{status}:{rec_head}:{rec_ready_proof}:{now_str}")

    report = {
        "verified_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "readiness_source": READINESS_FILE,
        "status": status,
        "issue_count": len(issues),
        "issues": issues,
        "verified_chain_head": rec_head,
        "sho556_readiness_verify_proof": proof,
    }

    with open(READINESS_VERIFY_FILE, "w", encoding="utf-8") as vf:
        json.dump(report, vf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 OPERATIONAL READINESS VERIFIER ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Verify Status   : {red_text(status) if has_alert else green_text(status)}")
    print(f"  Checks Result   : {red_text(str(len(issues)) + ' issue(s)') if has_alert else 'All 4 gates & digests verified'}")
    print(f"  SHO-556 Proof   : {proof[:44]}...")
    print(f"  Report Saved    : {READINESS_VERIFY_FILE}")
    print("=" * 78)

    if has_alert:
        err = f"[ERROR] Readiness verification failed -> {issues}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log("INFO", f"Readiness verified -> {READINESS_VERIFY_FILE} (head={rec_head[:16]}...)")


if __name__ == "__main__":
    verify_operational_readiness()
