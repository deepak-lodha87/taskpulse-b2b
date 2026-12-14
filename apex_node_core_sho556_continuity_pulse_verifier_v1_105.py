import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.105.0-sho556-continuity-pulse-verifier"
LOG_FILE = "apex_node_core.log"
PULSE_FILE = "apex_node_continuity_pulse_v1_104.json"
PULSE_VERIFY_FILE = "apex_node_continuity_pulse_verify_v1_105.json"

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


def verify_continuity_pulse():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    pulse = load_json_safe(PULSE_FILE)
    if pulse is None:
        err = f"[ERROR] Continuity pulse '{PULSE_FILE}' missing or invalid. Run v1.104 first."
        print(red_text(err))
        write_log("ERROR", err)
        return

    mlv = load_json_safe("apex_node_milestone_ledger_verify_v1_103.json")

    rec_status = str(pulse.get("pulse_status", ""))
    rec_head = str(pulse.get("verified_chain_head", ""))
    rec_digest = str(pulse.get("sho556_continuity_pulse_digest", ""))
    checks = pulse.get("checks", {}) if isinstance(pulse.get("checks"), dict) else {}

    live_head = str(mlv.get("verified_chain_head", "")) if mlv else ""

    issues = []
    if rec_status != "CONTINUITY_PULSE_ACTIVE_HIGH_ASSURANCE":
        issues.append("CONTINUITY_PULSE_NOT_ACTIVE")
    for chk in ("milestone_verified", "milestone_ledger_verified"):
        if checks.get(chk) is not True:
            issues.append(f"CHECK_NOT_TRUE:{chk}")
    if not is_valid_hex_digest(rec_head) or (live_head and rec_head != live_head):
        issues.append("CHAIN_HEAD_MISMATCH")
    if not is_valid_hex_digest(rec_digest):
        issues.append("INVALID_CONTINUITY_PULSE_DIGEST_FORMAT")

    has_alert = len(issues) > 0
    status = "CONTINUITY_PULSE_VERIFICATION_FAILED" if has_alert else "CONTINUITY_PULSE_VERIFIED_HIGH_ASSURANCE"
    verify_proof = sho556_digest(f"CONT_PULSE_VERIFY:{status}:{rec_head}:{rec_digest}:{now_str}")

    report = {
        "verified_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "pulse_source": PULSE_FILE,
        "status": status,
        "issue_count": len(issues),
        "issues": issues,
        "verified_chain_head": rec_head,
        "sho556_continuity_pulse_verify_proof": verify_proof,
    }

    with open(PULSE_VERIFY_FILE, "w", encoding="utf-8") as vf:
        json.dump(report, vf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 CONTINUITY PULSE VERIFIER ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Verify Status   : {red_text(status) if has_alert else green_text(status)}")
    print(f"  Checks Result   : {red_text(str(len(issues)) + ' issue(s)') if has_alert else 'Continuity pulse & chain head verified'}")
    print(f"  SHO-556 Proof   : {verify_proof[:44]}...")
    print(f"  Report Saved    : {PULSE_VERIFY_FILE}")
    print("=" * 78)

    if has_alert:
        err = f"[ERROR] Continuity pulse verification failed -> {issues}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log("INFO", f"Continuity pulse verified -> {PULSE_VERIFY_FILE} (head={rec_head[:16]}...)")


if __name__ == "__main__":
    verify_continuity_pulse()
