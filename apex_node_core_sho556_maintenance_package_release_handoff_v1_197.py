import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.197.0-sho556-maintenance-package-release-handoff"
LOG_FILE = "apex_node_core.log"
FINAL_SEAL_VERIFY_FILE = "apex_node_maintenance_package_final_seal_verify_v1_196.json"
FINAL_SEAL_FILE = "apex_node_maintenance_package_final_seal_v1_195.json"
FINAL_ARCHIVE_VERIFY_FILE = "apex_node_maintenance_package_final_archive_verify_v1_194.json"
RELEASE_HANDOFF_FILE = "apex_node_maintenance_package_release_handoff_v1_197.json"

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


def create_release_handoff():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    seal_v = load_json_safe(FINAL_SEAL_VERIFY_FILE)
    seal_d = load_json_safe(FINAL_SEAL_FILE)
    arch_v = load_json_safe(FINAL_ARCHIVE_VERIFY_FILE)

    reasons = []
    handoff_id = "apex-node-maintenance-pkg-release-handoff-v1.157-v1.197"

    if seal_v is None:
        reasons.append(f"MISSING_OR_INVALID:{FINAL_SEAL_VERIFY_FILE}")
    else:
        if str(seal_v.get("gate_result", "")) != "PASS":
            reasons.append(f"FINAL_SEAL_VERIFY_NOT_PASS({seal_v.get('status', 'UNKNOWN')})")
        sv_proof = str(seal_v.get("sho556_maintenance_package_final_seal_verify_proof", ""))
        if not is_valid_hex_digest(sv_proof):
            reasons.append("INVALID_FINAL_SEAL_VERIFY_PROOF")

    if seal_d is None:
        reasons.append(f"MISSING_OR_INVALID:{FINAL_SEAL_FILE}")
    elif str(seal_d.get("gate_result", "")) != "PASS":
        reasons.append(f"FINAL_SEAL_NOT_PASS({seal_d.get('status', 'UNKNOWN')})")

    if arch_v is None:
        reasons.append(f"MISSING_OR_INVALID:{FINAL_ARCHIVE_VERIFY_FILE}")
    elif str(arch_v.get("gate_result", "")) != "PASS":
        reasons.append(f"FINAL_ARCHIVE_VERIFY_NOT_PASS({arch_v.get('status', 'UNKNOWN')})")

    gate_result = "PASS" if len(reasons) == 0 else "FAIL"
    handoff_status = (
        "MAINTENANCE_PACKAGE_RELEASE_HANDOFF_READY_HIGH_ASSURANCE"
        if gate_result == "PASS"
        else "MAINTENANCE_PACKAGE_RELEASE_HANDOFF_BLOCKED_FAIL_SAFE"
    )
    handoff_digest = sho556_digest(
        f"MAINT_PKG_RELEASE_HANDOFF:{handoff_id}:{gate_result}:{handoff_status}:{len(reasons)}:{now_str}"
    )

    short_guide = {
        "run_command": "python3 apex_node_core_sho556_maintenance_package_release_handoff_v1_197.py",
        "check_result": "Look for Gate Result : PASS and Release Handoff : MAINTENANCE_PACKAGE_RELEASE_HANDOFF_READY_HIGH_ASSURANCE",
        "on_fail": "Run auto-heal v1.194b or re-run v1.194 -> v1.195 -> v1.196, then re-run v1.197.",
        "resume_point": "Next module after v1.197 (v1.198)",
    }

    report = {
        "handed_off_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "handoff_id": handoff_id,
        "last_completed_checkpoint": "v1.197",
        "next_planned_checkpoint": "v1.198",
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "gate_result": gate_result,
        "status": handoff_status,
        "steps_passed": str(seal_v.get("steps_passed", "10/10")) if seal_v else "0/10",
        "artifacts_ok": str(seal_v.get("artifacts_ok", "7/7")) if seal_v else "0/7",
        "reason_count": len(reasons),
        "reasons": reasons,
        "short_guide": short_guide,
        "sho556_maintenance_package_release_handoff_digest": handoff_digest,
    }

    with open(RELEASE_HANDOFF_FILE, "w", encoding="utf-8") as hf:
        json.dump(report, hf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 MAINTENANCE PACKAGE RELEASE HANDOFF ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Gate Result     : {green_text(gate_result) if gate_result == 'PASS' else red_text(gate_result)}")
    print(f"  Release Handoff : {green_text(handoff_status) if gate_result == 'PASS' else red_text(handoff_status)}")
    print(f"  Handoff ID      : {handoff_id}")
    print(f"  Next Checkpoint : {report['next_planned_checkpoint']}")
    print(f"  Report Saved    : {RELEASE_HANDOFF_FILE}")
    print("=" * 78)

    if gate_result == "FAIL":
        err = f"[ERROR] Maintenance package release handoff blocked -> {reasons}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log(
            "INFO",
            f"Maintenance package release handoff ready ({handoff_id}, next={report['next_planned_checkpoint']}) -> {RELEASE_HANDOFF_FILE}",
        )


if __name__ == "__main__":
    create_release_handoff()
