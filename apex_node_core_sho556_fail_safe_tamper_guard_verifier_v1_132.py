import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.132.0-sho556-fail-safe-tamper-guard-verifier"
LOG_FILE = "apex_node_core.log"
GUARD_REPORT_FILE = "apex_node_fail_safe_tamper_guard_v1_131.json"
GUARD_VERIFY_FILE = "apex_node_fail_safe_tamper_guard_verify_v1_132.json"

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


def file_sha512(path):
    if not os.path.isfile(path):
        return ""
    h = hashlib.sha512()
    with open(path, "rb") as f:
        while True:
            chunk = f.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def verify_fail_safe_tamper_guard():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    guard = load_json_safe(GUARD_REPORT_FILE)
    if guard is None:
        err = f"[ERROR] Fail-safe tamper guard report '{GUARD_REPORT_FILE}' missing or invalid. Run v1.131 first."
        print(red_text(err))
        write_log("ERROR", err)
        return

    rec_status = str(guard.get("guard_status", ""))
    rec_policy = str(guard.get("action_policy", ""))
    rec_head = str(guard.get("master_verified_chain_head", ""))
    rec_digest = str(guard.get("sho556_fail_safe_tamper_guard_digest", ""))
    fingerprints = guard.get("fingerprints", {}) if isinstance(guard.get("fingerprints"), dict) else {}

    issues = []
    if rec_status != "FAIL_SAFE_TAMPER_GUARD_ARMED_HIGH_ASSURANCE":
        issues.append(f"GUARD_NOT_ARMED({rec_status})")
    if rec_policy != "ALLOW_PROGRESSION":
        issues.append(f"UNSAFE_POLICY({rec_policy})")
    if not is_valid_hex_digest(rec_head):
        issues.append("INVALID_MASTER_CHAIN_HEAD")
    if not is_valid_hex_digest(rec_digest):
        issues.append("INVALID_GUARD_DIGEST_FORMAT")
    if len(fingerprints) == 0:
        issues.append("EMPTY_FINGERPRINT_SET")

    verified_count = 0
    for path, meta in fingerprints.items():
        if not isinstance(meta, dict):
            issues.append(f"INVALID_META:{path}")
            continue
        expected_sha = str(meta.get("sha512", ""))
        expected_size = meta.get("size_bytes")
        exists = os.path.isfile(path)
        actual_sha = file_sha512(path) if exists else ""
        actual_size = os.path.getsize(path) if exists else -1

        if not exists or actual_size != expected_size or actual_sha != expected_sha or not is_valid_hex_digest(expected_sha):
            issues.append(f"TAMPER_OR_DRIFT:{path}")
        else:
            verified_count += 1

    has_alert = len(issues) > 0
    status = (
        "FAIL_SAFE_TAMPER_GUARD_VERIFICATION_FAILED"
        if has_alert
        else "FAIL_SAFE_TAMPER_GUARD_VERIFIED_HIGH_ASSURANCE"
    )
    verify_proof = sho556_digest(f"GUARD_VERIFY:{status}:{rec_head}:{verified_count}/{len(fingerprints)}:{now_str}")

    report = {
        "verified_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "guard_source": GUARD_REPORT_FILE,
        "status": status,
        "files_verified": f"{verified_count}/{len(fingerprints)}",
        "issue_count": len(issues),
        "issues": issues,
        "verified_chain_head": rec_head,
        "sho556_fail_safe_tamper_guard_verify_proof": verify_proof,
    }

    with open(GUARD_VERIFY_FILE, "w", encoding="utf-8") as vf:
        json.dump(report, vf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 FAIL-SAFE TAMPER GUARD VERIFIER ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Verify Status   : {red_text(status) if has_alert else green_text(status)}")
    print(f"  Files Intact    : {verified_count}/{len(fingerprints)}")
    print(f"  SHO-556 Proof   : {verify_proof[:44]}...")
    print(f"  Report Saved    : {GUARD_VERIFY_FILE}")
    print("=" * 78)

    if has_alert:
        err = f"[ERROR] Fail-safe tamper guard verification failed -> {issues}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log("INFO", f"Fail-safe tamper guard verified ({verified_count}/{len(fingerprints)} files intact) -> {GUARD_VERIFY_FILE}")


if __name__ == "__main__":
    verify_fail_safe_tamper_guard()
