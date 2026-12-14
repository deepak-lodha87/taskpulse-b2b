import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.147.0-sho556-maintenance-cycle-verifier"
LOG_FILE = "apex_node_core.log"
CYCLE_REPORT_FILE = "apex_node_maintenance_cycle_v1_146.json"
CYCLE_VERIFY_FILE = "apex_node_maintenance_cycle_verify_v1_147.json"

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


def verify_maintenance_cycle():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    cycle = load_json_safe(CYCLE_REPORT_FILE)
    if cycle is None:
        err = (
            f"[ERROR] Maintenance cycle report '{CYCLE_REPORT_FILE}' missing or invalid. "
            f"Run v1.146 first."
        )
        print(red_text(err))
        write_log("ERROR", err)
        return

    cycle_status = str(cycle.get("status", ""))
    steps_passed = str(cycle.get("steps_passed", ""))
    alert_status = str(cycle.get("alert_status", ""))
    chain_head = str(cycle.get("verified_chain_head", ""))
    cycle_digest = str(cycle.get("sho556_maintenance_cycle_digest", ""))
    failed_steps = cycle.get("failed_steps", []) if isinstance(cycle.get("failed_steps"), list) else []
    steps = cycle.get("steps", {}) if isinstance(cycle.get("steps"), dict) else {}

    issues = []
    if cycle_status != "MAINTENANCE_CYCLE_OPTIMAL_HIGH_ASSURANCE":
        issues.append(f"CYCLE_STATUS_NOT_OPTIMAL({cycle_status or 'UNKNOWN'})")
    if steps_passed != "7/7":
        issues.append(f"STEPS_NOT_7_OF_7({steps_passed or 'UNKNOWN'})")
    if alert_status != "NO_ACTION_REQUIRED_HEALTHY":
        issues.append(f"ALERT_STATUS_NOT_HEALTHY({alert_status or 'UNKNOWN'})")
    if len(failed_steps) > 0:
        issues.append(f"FAILED_STEPS_PRESENT({len(failed_steps)})")
    if not is_valid_hex_digest(chain_head):
        issues.append("INVALID_VERIFIED_CHAIN_HEAD")
    if not is_valid_hex_digest(cycle_digest):
        issues.append("INVALID_CYCLE_DIGEST")

    healthy_step_count = 0
    for s_name, s_info in steps.items():
        if isinstance(s_info, dict) and s_info.get("ok") is True and s_info.get("exit_code") == 0:
            healthy_step_count += 1
        else:
            issues.append(f"STEP_NOT_OK:{s_name}")

    has_alert = len(issues) > 0
    verify_status = (
        "MAINTENANCE_CYCLE_VERIFICATION_FAILED"
        if has_alert
        else "MAINTENANCE_CYCLE_VERIFIED_HIGH_ASSURANCE"
    )
    verify_proof = sho556_digest(
        f"MAINT_CYCLE_VERIFY:{verify_status}:{chain_head}:{healthy_step_count}/{len(steps)}:{cycle_digest}:{now_str}"
    )

    report = {
        "verified_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "cycle_source": CYCLE_REPORT_FILE,
        "status": verify_status,
        "steps_verified": f"{healthy_step_count}/{len(steps)}",
        "issue_count": len(issues),
        "issues": issues,
        "verified_chain_head": chain_head,
        "sho556_maintenance_cycle_verify_proof": verify_proof,
    }

    with open(CYCLE_VERIFY_FILE, "w", encoding="utf-8") as rf:
        json.dump(report, rf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 MAINTENANCE CYCLE VERIFIER ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Verify Status   : {red_text(verify_status) if has_alert else green_text(verify_status)}")
    print(f"  Steps Verified  : {healthy_step_count}/{len(steps)}")
    print(f"  SHO-556 Proof   : {verify_proof[:44]}...")
    print(f"  Report Saved    : {CYCLE_VERIFY_FILE}")
    print("=" * 78)

    if has_alert:
        err = f"[ERROR] Maintenance cycle verification failed -> {issues}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log(
            "INFO",
            f"Maintenance cycle verified ({healthy_step_count}/{len(steps)} steps intact) -> {CYCLE_VERIFY_FILE}",
        )


if __name__ == "__main__":
    verify_maintenance_cycle()
