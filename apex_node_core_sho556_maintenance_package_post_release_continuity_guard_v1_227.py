import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.227.0-sho556-maintenance-package-post-release-continuity-guard"
LOG_FILE = "apex_node_core.log"
RELEASE_LOCK_VERIFY_FILE = "apex_node_maintenance_package_continuity_release_lock_verify_v1_226.json"
RELEASE_LOCK_FILE = "apex_node_maintenance_package_continuity_release_lock_v1_225.json"
POST_AUDIT_GUARD_VERIFY_FILE = "apex_node_maintenance_package_post_audit_continuity_guard_verify_v1_224.json"
POST_RELEASE_GUARD_FILE = "apex_node_maintenance_package_post_release_continuity_guard_v1_227.json"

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


def guard_post_release_continuity():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    rlv_d = load_json_safe(RELEASE_LOCK_VERIFY_FILE)
    rl_d = load_json_safe(RELEASE_LOCK_FILE)
    pagv_d = load_json_safe(POST_AUDIT_GUARD_VERIFY_FILE)

    reasons = []
    guard_id = "apex-node-maintenance-pkg-post-release-continuity-guard-v1.227"

    if rlv_d is None:
        reasons.append(f"MISSING_OR_INVALID:{RELEASE_LOCK_VERIFY_FILE}")
    else:
        if str(rlv_d.get("gate_result", "")) != "PASS":
            reasons.append(f"CONTINUITY_RELEASE_LOCK_VERIFY_NOT_PASS({rlv_d.get('status', 'UNKNOWN')})")
        rlv_proof = str(rlv_d.get("sho556_maintenance_package_continuity_release_lock_verify_proof", ""))
        if not is_valid_hex_digest(rlv_proof):
            reasons.append("INVALID_CONTINUITY_RELEASE_LOCK_VERIFY_PROOF")

    if rl_d is None:
        reasons.append(f"MISSING_OR_INVALID:{RELEASE_LOCK_FILE}")
    elif str(rl_d.get("gate_result", "")) != "PASS":
        reasons.append(f"CONTINUITY_RELEASE_LOCK_NOT_PASS({rl_d.get('status', 'UNKNOWN')})")

    if pagv_d is None:
        reasons.append(f"MISSING_OR_INVALID:{POST_AUDIT_GUARD_VERIFY_FILE}")
    elif str(pagv_d.get("gate_result", "")) != "PASS":
        reasons.append(f"POST_AUDIT_CONTINUITY_GUARD_VERIFY_NOT_PASS({pagv_d.get('status', 'UNKNOWN')})")

    gate_result = "PASS" if len(reasons) == 0 else "FAIL"
    guard_status = (
        "MAINTENANCE_PACKAGE_POST_RELEASE_CONTINUITY_GUARD_INTACT_HIGH_ASSURANCE"
        if gate_result == "PASS"
        else "MAINTENANCE_PACKAGE_POST_RELEASE_CONTINUITY_GUARD_BLOCKED_FAIL_SAFE"
    )
    guard_digest = sho556_digest(
        f"MAINT_PKG_POST_RELEASE_CONTINUITY_GUARD:{guard_id}:{gate_result}:{guard_status}:{len(reasons)}:{now_str}"
    )

    short_guide = {
        "run_command": "python3 apex_node_core_sho556_maintenance_package_post_release_continuity_guard_v1_227.py",
        "check_result": "Look for Gate Result : PASS and Post Release Guard : MAINTENANCE_PACKAGE_POST_RELEASE_CONTINUITY_GUARD_INTACT_HIGH_ASSURANCE",
        "on_fail": "Run v1.225 -> v1.226 so both PASS, then re-run v1.227.",
        "resume_point": "Next module after v1.227 (v1.228)",
    }

    report = {
        "guarded_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "post_release_continuity_guard_id": guard_id,
        "last_completed_checkpoint": "v1.227",
        "next_planned_checkpoint": "v1.228",
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "gate_result": gate_result,
        "status": guard_status,
        "steps_passed": str(rlv_d.get("steps_passed", "10/10")) if rlv_d else "0/10",
        "artifacts_ok": str(rlv_d.get("artifacts_ok", "7/7")) if rlv_d else "0/7",
        "reason_count": len(reasons),
        "reasons": reasons,
        "short_guide": short_guide,
        "sho556_maintenance_package_post_release_continuity_guard_digest": guard_digest,
    }

    with open(POST_RELEASE_GUARD_FILE, "w", encoding="utf-8") as gf:
        json.dump(report, gf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 MAINTENANCE PACKAGE POST RELEASE CONTINUITY GUARD ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Gate Result        : {green_text(gate_result) if gate_result == 'PASS' else red_text(gate_result)}")
    print(f"  Post Release Guard : {green_text(guard_status) if gate_result == 'PASS' else red_text(guard_status)}")
    print(f"  Next Checkpoint    : {report['next_planned_checkpoint']}")
    print(f"  Guard Saved        : {POST_RELEASE_GUARD_FILE}")
    print("=" * 78)

    if gate_result == "FAIL":
        err = f"[ERROR] Maintenance package post release continuity guard blocked -> {reasons}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log(
            "INFO",
            f"Maintenance package post release continuity guard intact ({guard_id}, next={report['next_planned_checkpoint']}) -> {POST_RELEASE_GUARD_FILE}",
        )


if __name__ == "__main__":
    guard_post_release_continuity()
