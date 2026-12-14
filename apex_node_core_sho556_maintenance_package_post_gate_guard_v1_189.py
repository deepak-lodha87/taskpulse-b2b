import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.189.0-sho556-maintenance-package-post-gate-guard"
LOG_FILE = "apex_node_core.log"
FINAL_GATE_VERIFY_FILE = "apex_node_maintenance_package_final_gate_verify_v1_188.json"
POST_CLOSURE_GUARD_FILE = "apex_node_maintenance_package_post_closure_guard_v1_182.json"
PACKAGE_LOCK_FILE = "apex_node_maintenance_package_lock_v1_165.json"
POST_GATE_GUARD_FILE = "apex_node_maintenance_package_post_gate_guard_v1_189.json"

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


def file_sha256_safe(path):
    if not os.path.isfile(path):
        return None
    try:
        h = hashlib.sha256()
        with open(path, "rb") as f:
            while True:
                chunk = f.read(65536)
                if not chunk:
                    break
                h.update(chunk)
        return h.hexdigest()
    except Exception:
        return None


def load_json_safe(path):
    if not os.path.isfile(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else None
    except Exception:
        return None


def guard_post_gate_state():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    gate_v = load_json_safe(FINAL_GATE_VERIFY_FILE)
    post_c = load_json_safe(POST_CLOSURE_GUARD_FILE)
    lock_d = load_json_safe(PACKAGE_LOCK_FILE)

    reasons = []
    checked_count = 0
    matched_count = 0

    if gate_v is None:
        reasons.append(f"MISSING_OR_INVALID:{FINAL_GATE_VERIFY_FILE}")
    elif str(gate_v.get("gate_result", "")) != "PASS":
        reasons.append(f"FINAL_GATE_VERIFY_NOT_PASS({gate_v.get('status', 'UNKNOWN')})")

    if post_c is None:
        reasons.append(f"MISSING_OR_INVALID:{POST_CLOSURE_GUARD_FILE}")
    elif str(post_c.get("gate_result", "")) != "PASS":
        reasons.append(f"POST_CLOSURE_NOT_PASS({post_c.get('status', 'UNKNOWN')})")

    if lock_d is None:
        reasons.append(f"MISSING_OR_INVALID:{PACKAGE_LOCK_FILE}")
    else:
        hashes_obj = lock_d.get("locked_hashes", {})
        if isinstance(hashes_obj, dict) and len(hashes_obj) > 0:
            for path, expected_hash in hashes_obj.items():
                checked_count += 1
                cur_hash = file_sha256_safe(path)
                if cur_hash is None:
                    reasons.append(f"MISSING_LOCKED_ARTIFACT:{path}")
                elif not expected_hash or cur_hash != expected_hash:
                    reasons.append(f"POST_GATE_DRIFT:{path}")
                else:
                    matched_count += 1
        else:
            reasons.append("NO_LOCKED_HASHES_IN_LOCKFILE")

    gate_result = "PASS" if len(reasons) == 0 else "FAIL"
    post_gate_status = (
        "MAINTENANCE_PACKAGE_POST_GATE_INTACT_HIGH_ASSURANCE"
        if gate_result == "PASS"
        else "MAINTENANCE_PACKAGE_POST_GATE_ALERT_FAIL_SAFE"
    )
    post_gate_digest = sho556_digest(
        f"MAINT_PKG_POST_GATE:{gate_result}:{post_gate_status}:{matched_count}/{checked_count}:{len(reasons)}:{now_str}"
    )

    short_guide = {
        "run_command": "python3 apex_node_core_sho556_maintenance_package_post_gate_guard_v1_189.py",
        "check_result": "Look for Gate Result : PASS and Post-Gate Status : MAINTENANCE_PACKAGE_POST_GATE_INTACT_HIGH_ASSURANCE",
        "on_fail": "Inspect reasons list, restore/re-run affected step, re-verify v1.184 -> v1.188, then re-run v1.189.",
    }

    post_gate_doc = {
        "guarded_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "gate_result": gate_result,
        "status": post_gate_status,
        "artifacts_ok": f"{matched_count}/{checked_count}",
        "reason_count": len(reasons),
        "reasons": reasons,
        "short_guide": short_guide,
        "sho556_maintenance_package_post_gate_guard_digest": post_gate_digest,
    }

    with open(POST_GATE_GUARD_FILE, "w", encoding="utf-8") as pf:
        json.dump(post_gate_doc, pf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 MAINTENANCE PACKAGE POST-GATE GUARD ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Gate Result      : {green_text(gate_result) if gate_result == 'PASS' else red_text(gate_result)}")
    print(f"  Post-Gate Status : {green_text(post_gate_status) if gate_result == 'PASS' else red_text(post_gate_status)}")
    print(f"  Artifacts OK     : {matched_count}/{checked_count}")
    print(f"  Reasons Count    : {len(reasons)}")
    print(f"  Guard Saved      : {POST_GATE_GUARD_FILE}")
    print("=" * 78)

    if gate_result == "FAIL":
        err = f"[ERROR] Maintenance package post-gate check failed -> {reasons}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log(
            "INFO",
            f"Maintenance package post-gate INTACT ({matched_count}/{checked_count}) -> {POST_GATE_GUARD_FILE}",
        )


if __name__ == "__main__":
    guard_post_gate_state()
