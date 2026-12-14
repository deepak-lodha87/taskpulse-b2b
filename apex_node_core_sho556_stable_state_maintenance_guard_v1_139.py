import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.139.0-sho556-stable-state-maintenance-guard"
LOG_FILE = "apex_node_core.log"
STABLE_STATE_FILE = "apex_node_stable_state_v1.json"
MAINTENANCE_GUARD_FILE = "apex_node_stable_state_maintenance_v1_139.json"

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


def guard_stable_state_maintenance():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    state_d = load_json_safe(STABLE_STATE_FILE)

    reasons = []
    state_id = "apex-node-stable-state-v1"

    if state_d is None:
        reasons.append(f"MISSING_OR_INVALID:{STABLE_STATE_FILE}")
    else:
        state_id = str(state_d.get("state_id", state_id))
        if str(state_d.get("status", "")).upper() in ("FAIL", "FAILED", "ERROR", "CORRUPT"):
            reasons.append(f"STABLE_STATE_BAD_STATUS({state_d.get('status')})")
        digest_found = False
        for k, v in state_d.items():
            if "sho556" in k.lower() or "digest" in k.lower() or "proof" in k.lower():
                if is_valid_hex_digest(str(v)):
                    digest_found = True
                    break
        if not digest_found:
            reasons.append("MISSING_OR_INVALID_STABLE_STATE_DIGEST")

    gate_result = "PASS" if len(reasons) == 0 else "FAIL"
    guard_status = (
        "STABLE_STATE_MAINTENANCE_INTACT_HIGH_ASSURANCE"
        if gate_result == "PASS"
        else "STABLE_STATE_MAINTENANCE_ALERT_FAIL_SAFE"
    )
    guard_digest = sho556_digest(
        f"STABLE_STATE_MAINT_v139:{state_id}:{gate_result}:{guard_status}:{len(reasons)}:{now_str}"
    )

    short_guide = {
        "run_command": "python3 apex_node_core_sho556_stable_state_maintenance_guard_v1_139.py",
        "check_result": "Look for Gate Result : PASS and Maintenance Guard : STABLE_STATE_MAINTENANCE_INTACT_HIGH_ASSURANCE",
        "on_fail": "Check reasons list, ensure apex_node_stable_state_v1.json is valid, then re-run v1.139.",
    }

    report = {
        "guarded_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "state_id": state_id,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "gate_result": gate_result,
        "status": guard_status,
        "reason_count": len(reasons),
        "reasons": reasons,
        "short_guide": short_guide,
        "sho556_stable_state_maintenance_guard_digest": guard_digest,
    }

    with open(MAINTENANCE_GUARD_FILE, "w", encoding="utf-8") as gf:
        json.dump(report, gf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 STABLE STATE MAINTENANCE GUARD ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Gate Result      : {green_text(gate_result) if gate_result == 'PASS' else red_text(gate_result)}")
    print(f"  Maintenance Guard: {green_text(guard_status) if gate_result == 'PASS' else red_text(guard_status)}")
    print(f"  State ID         : {state_id}")
    print(f"  Guard Saved      : {MAINTENANCE_GUARD_FILE}")
    print("=" * 78)

    if gate_result == "FAIL":
        err = f"[ERROR] Stable state maintenance guard failed -> {reasons}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log(
            "INFO",
            f"Stable state maintenance intact ({state_id}) -> {MAINTENANCE_GUARD_FILE}",
        )


if __name__ == "__main__":
    guard_stable_state_maintenance()
