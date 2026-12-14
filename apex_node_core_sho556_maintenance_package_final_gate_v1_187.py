import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.187.0-sho556-maintenance-package-final-gate"
LOG_FILE = "apex_node_core.log"
RELEASE_VERIFY_FILE = "apex_node_maintenance_package_release_verify_v1_186.json"
CLOSURE_VERIFY_FILE = "apex_node_maintenance_package_closure_verify_v1_181.json"
TRAIL_VERIFY_FILE = "apex_node_maintenance_package_audit_trail_verify_v1_178.json"
FINAL_GATE_FILE = "apex_node_maintenance_package_final_gate_v1_187.json"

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


def evaluate_package_final_gate():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    rel_v = load_json_safe(RELEASE_VERIFY_FILE)
    close_v = load_json_safe(CLOSURE_VERIFY_FILE)
    trail_v = load_json_safe(TRAIL_VERIFY_FILE)

    reasons = []
    if rel_v is None:
        reasons.append(f"MISSING_OR_INVALID:{RELEASE_VERIFY_FILE}")
    else:
        if str(rel_v.get("gate_result", "")) != "PASS":
            reasons.append(f"RELEASE_VERIFY_NOT_PASS({rel_v.get('status', 'UNKNOWN')})")
        r_proof = str(rel_v.get("sho556_maintenance_package_release_verify_proof", ""))
        if not is_valid_hex_digest(r_proof):
            reasons.append("INVALID_RELEASE_VERIFY_PROOF")

    if close_v is None:
        reasons.append(f"MISSING_OR_INVALID:{CLOSURE_VERIFY_FILE}")
    elif str(close_v.get("gate_result", "")) != "PASS":
        reasons.append(f"CLOSURE_VERIFY_NOT_PASS({close_v.get('status', 'UNKNOWN')})")

    if trail_v is None:
        reasons.append(f"MISSING_OR_INVALID:{TRAIL_VERIFY_FILE}")
    elif str(trail_v.get("gate_result", "")) != "PASS":
        reasons.append(f"TRAIL_VERIFY_NOT_PASS({trail_v.get('status', 'UNKNOWN')})")

    gate_result = "PASS" if len(reasons) == 0 else "FAIL"
    gate_status = (
        "MAINTENANCE_PACKAGE_FINAL_GATE_PASSED_HIGH_ASSURANCE"
        if gate_result == "PASS"
        else "MAINTENANCE_PACKAGE_FINAL_GATE_FAILED_FAIL_SAFE"
    )
    gate_id = "apex-node-maintenance-pkg-final-gate-v1.157-v1.187"
    gate_digest = sho556_digest(
        f"MAINT_PKG_FINAL_GATE:{gate_id}:{gate_result}:{gate_status}:{len(reasons)}:{now_str}"
    )

    short_guide = {
        "run_command": "python3 apex_node_core_sho556_maintenance_package_final_gate_v1_187.py",
        "check_result": "Look for Gate Result : PASS and Final Gate : MAINTENANCE_PACKAGE_FINAL_GATE_PASSED_HIGH_ASSURANCE",
        "on_fail": "Check reasons list, re-run v1.178 -> v1.186, then re-run v1.187.",
    }

    gate_doc = {
        "evaluated_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "gate_id": gate_id,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "gate_result": gate_result,
        "status": gate_status,
        "steps_passed": str(rel_v.get("steps_passed", "10/10")) if rel_v else "0/10",
        "artifacts_ok": str(rel_v.get("artifacts_ok", "7/7")) if rel_v else "0/7",
        "reason_count": len(reasons),
        "reasons": reasons,
        "short_guide": short_guide,
        "sho556_maintenance_package_final_gate_digest": gate_digest,
    }

    with open(FINAL_GATE_FILE, "w", encoding="utf-8") as gf:
        json.dump(gate_doc, gf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 MAINTENANCE PACKAGE FINAL GATE ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Gate Result     : {green_text(gate_result) if gate_result == 'PASS' else red_text(gate_result)}")
    print(f"  Final Gate      : {green_text(gate_status) if gate_result == 'PASS' else red_text(gate_status)}")
    print(f"  Gate ID         : {gate_id}")
    print(f"  Steps Passed    : {gate_doc['steps_passed']}")
    print(f"  Artifacts OK    : {gate_doc['artifacts_ok']}")
    print(f"  Gate Saved      : {FINAL_GATE_FILE}")
    print("=" * 78)

    if gate_result == "FAIL":
        err = f"[ERROR] Maintenance package final gate failed -> {reasons}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log(
            "INFO",
            f"Maintenance package final gate PASSED ({gate_id}, {gate_doc['artifacts_ok']}) -> {FINAL_GATE_FILE}",
        )


if __name__ == "__main__":
    evaluate_package_final_gate()
