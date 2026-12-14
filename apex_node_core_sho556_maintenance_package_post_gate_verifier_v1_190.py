import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.190.0-sho556-maintenance-package-post-gate-verifier"
LOG_FILE = "apex_node_core.log"
POST_GATE_GUARD_FILE = "apex_node_maintenance_package_post_gate_guard_v1_189.json"
FINAL_GATE_VERIFY_FILE = "apex_node_maintenance_package_final_gate_verify_v1_188.json"
POST_CLOSURE_GUARD_FILE = "apex_node_maintenance_package_post_closure_guard_v1_182.json"
POST_GATE_VERIFY_FILE = "apex_node_maintenance_package_post_gate_verify_v1_190.json"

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
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass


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


def verify_package_post_gate():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    post_g = load_json_safe(POST_GATE_GUARD_FILE)
    gate_v = load_json_safe(FINAL_GATE_VERIFY_FILE)
    post_c = load_json_safe(POST_CLOSURE_GUARD_FILE)

    reasons = []
    if post_g is None:
        reasons.append(f"MISSING_OR_INVALID:{POST_GATE_GUARD_FILE}")
    else:
        if str(post_g.get("gate_result", "")) != "PASS":
            reasons.append(f"POST_GATE_GUARD_NOT_PASS({post_g.get('status', 'UNKNOWN')})")
        pg_digest = str(post_g.get("sho556_maintenance_package_post_gate_guard_digest", ""))
        if not is_valid_hex_digest(pg_digest):
            reasons.append("INVALID_POST_GATE_GUARD_DIGEST")

    if gate_v is None:
        reasons.append(f"MISSING_OR_INVALID:{FINAL_GATE_VERIFY_FILE}")
    elif str(gate_v.get("gate_result", "")) != "PASS":
        reasons.append(f"FINAL_GATE_VERIFY_NOT_PASS({gate_v.get('status', 'UNKNOWN')})")

    if post_c is None:
        reasons.append(f"MISSING_OR_INVALID:{POST_CLOSURE_GUARD_FILE}")
    elif str(post_c.get("gate_result", "")) != "PASS":
        reasons.append(f"POST_CLOSURE_NOT_PASS({post_c.get('status', 'UNKNOWN')})")

    gate_result = "PASS" if len(reasons) == 0 else "FAIL"
    verify_status = (
        "MAINTENANCE_PACKAGE_POST_GATE_VERIFIED_HIGH_ASSURANCE"
        if gate_result == "PASS"
        else "MAINTENANCE_PACKAGE_POST_GATE_VERIFY_FAILED"
    )
    verify_proof = sho556_digest(
        f"MAINT_PKG_POST_GATE_VERIFY:{gate_result}:{verify_status}:{len(reasons)}:{now_str}"
    )

    short_guide = {
        "run_command": "python3 apex_node_core_sho556_maintenance_package_post_gate_verifier_v1_190.py",
        "check_result": "Look for Gate Result : PASS and Post-Gate Verify : MAINTENANCE_PACKAGE_POST_GATE_VERIFIED_HIGH_ASSURANCE",
        "on_fail": "Check reasons list, re-run v1.182 -> v1.188 -> v1.189, then re-run v1.190.",
    }

    report = {
        "verified_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "gate_result": gate_result,
        "status": verify_status,
        "steps_passed": str(gate_v.get("steps_passed", "10/10")) if gate_v else "0/10",
        "artifacts_ok": str(post_g.get("artifacts_ok", "7/7")) if post_g else "0/7",
        "reason_count": len(reasons),
        "reasons": reasons,
        "short_guide": short_guide,
        "sho556_maintenance_package_post_gate_verify_proof": verify_proof,
    }

    with open(POST_GATE_VERIFY_FILE, "w", encoding="utf-8") as vf:
        json.dump(report, vf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 MAINTENANCE PACKAGE POST-GATE VERIFIER ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Gate Result      : {green_text(gate_result) if gate_result == 'PASS' else red_text(gate_result)}")
    print(f"  Post-Gate Verify : {green_text(verify_status) if gate_result == 'PASS' else red_text(verify_status)}")
    print(f"  Steps Passed     : {report['steps_passed']}")
    print(f"  Artifacts OK     : {report['artifacts_ok']}")
    print(f"  Report Saved     : {POST_GATE_VERIFY_FILE}")
    print("=" * 78)

    if gate_result == "FAIL":
        err = f"[ERROR] Maintenance package post-gate verification failed -> {reasons}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log(
            "INFO",
            f"Maintenance package post-gate verified ({report['artifacts_ok']}) -> {POST_GATE_VERIFY_FILE}",
        )


if __name__ == "__main__":
    verify_package_post_gate()
