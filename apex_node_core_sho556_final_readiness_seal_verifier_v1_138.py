import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.138.0-sho556-final-readiness-seal-verifier"
LOG_FILE = "apex_node_core.log"
FINAL_SEAL_FILE = "apex_node_final_readiness_seal_v1_137.json"
FINAL_SEAL_VERIFY_FILE = "apex_node_final_readiness_seal_verify_v1_138.json"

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


def verify_final_readiness_seal():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    seal = load_json_safe(FINAL_SEAL_FILE)
    if seal is None:
        err = f"[ERROR] Final readiness seal '{FINAL_SEAL_FILE}' missing or invalid. Run v1.137 first."
        print(red_text(err))
        write_log("ERROR", err)
        return

    final_status = str(seal.get("final_status", ""))
    gates_passed_str = str(seal.get("gates_passed", ""))
    failed_gates = seal.get("failed_gates", []) if isinstance(seal.get("failed_gates"), list) else []
    heads_aligned = seal.get("chain_heads_aligned") is True
    final_head = str(seal.get("final_verified_chain_head", ""))
    seal_digest = str(seal.get("sho556_final_readiness_seal_digest", ""))
    gates = seal.get("gates", {}) if isinstance(seal.get("gates"), dict) else {}

    issues = []
    if final_status != "FINAL_READINESS_SEAL_LOCKED_HIGH_ASSURANCE":
        issues.append(f"SEAL_NOT_LOCKED({final_status})")
    if gates_passed_str != "4/4":
        issues.append(f"GATES_NOT_4_OF_4({gates_passed_str or 'UNKNOWN'})")
    if len(failed_gates) > 0:
        issues.append(f"FAILED_GATES_PRESENT({','.join(str(x) for x in failed_gates)})")
    if not heads_aligned:
        issues.append("CHAIN_HEADS_NOT_ALIGNED")
    if not is_valid_hex_digest(final_head):
        issues.append("INVALID_FINAL_VERIFIED_CHAIN_HEAD")
    if not is_valid_hex_digest(seal_digest):
        issues.append("INVALID_FINAL_SEAL_DIGEST")

    expected_gate_names = [
        "cross_chain_master_verify",
        "fail_safe_tamper_guard_verify",
        "snapshot_recovery_guard_verify",
        "audit_manifest_bundle_verify",
    ]
    verified_gates_count = 0
    for gname in expected_gate_names:
        ginfo = gates.get(gname)
        if not isinstance(ginfo, dict):
            issues.append(f"MISSING_GATE_ENTRY:{gname}")
            continue
        g_passed = ginfo.get("passed") is True
        g_file = str(ginfo.get("file", ""))
        g_head = str(ginfo.get("verified_chain_head", ""))
        g_proof = str(ginfo.get("proof", ""))
        if not g_passed or not os.path.isfile(g_file) or g_head != final_head or not is_valid_hex_digest(g_proof):
            issues.append(f"GATE_INTEGRITY_MISMATCH:{gname}")
        else:
            verified_gates_count += 1

    has_alert = len(issues) > 0
    status = (
        "FINAL_READINESS_SEAL_VERIFICATION_FAILED"
        if has_alert
        else "FINAL_READINESS_SEAL_VERIFIED_HIGH_ASSURANCE"
    )
    verify_proof = sho556_digest(
        f"FINAL_SEAL_VERIFY:{status}:{final_head}:{verified_gates_count}/4:{seal_digest}:{now_str}"
    )

    report = {
        "verified_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "seal_source": FINAL_SEAL_FILE,
        "status": status,
        "gates_verified": f"{verified_gates_count}/4",
        "issue_count": len(issues),
        "issues": issues,
        "verified_chain_head": final_head,
        "sho556_final_readiness_seal_verify_proof": verify_proof,
    }

    with open(FINAL_SEAL_VERIFY_FILE, "w", encoding="utf-8") as vf:
        json.dump(report, vf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 FINAL READINESS SEAL VERIFIER ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Verify Status   : {red_text(status) if has_alert else green_text(status)}")
    print(f"  Gates Verified  : {verified_gates_count}/4")
    print(f"  SHO-556 Proof   : {verify_proof[:44]}...")
    print(f"  Report Saved    : {FINAL_SEAL_VERIFY_FILE}")
    print("=" * 78)

    if has_alert:
        err = f"[ERROR] Final readiness seal verification failed -> {issues}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log("INFO", f"Final readiness seal verified (4/4 gates intact) -> {FINAL_SEAL_VERIFY_FILE}")


if __name__ == "__main__":
    verify_final_readiness_seal()
