import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.96.0-sho556-maintenance-summary"
LOG_FILE = "apex_node_core.log"
SUMMARY_FILE = "apex_node_maintenance_summary_v1_96.json"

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


def generate_maintenance_summary():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    verifier_specs = [
        ("anchor_verify", "apex_node_anchor_verify_v1_87.json", "ANCHOR_VERIFIED_HIGH_ASSURANCE", "sho556_anchor_verify_proof"),
        ("cycle_verify", "apex_node_cycle_verify_v1_89.json", "CYCLE_VERIFIED_HIGH_ASSURANCE", "sho556_cycle_verify_proof"),
        ("ledger_verify", "apex_node_maintenance_ledger_verify_v1_91.json", "MAINTENANCE_LEDGER_VERIFIED_HIGH_ASSURANCE", "sho556_ledger_verify_proof"),
        ("snapshot_verify", "apex_node_snapshot_verify_v1_93.json", "SNAPSHOT_VERIFIED_HIGH_ASSURANCE", "sho556_snapshot_verify_proof"),
        ("pulse_verify", "apex_node_pulse_verify_v1_95.json", "PULSE_VERIFIED_HIGH_ASSURANCE", "sho556_pulse_verify_proof"),
    ]

    verifiers = {}
    failed_checks = []
    heads = set()
    chain_items = [SERVER_NAME, MODULE_VERSION, now_str]

    for key, path, expected_status, proof_field in verifier_specs:
        doc = load_json_safe(path)
        obs_status = str(doc.get("status", "")) if doc else ""
        passed = bool(doc is not None and obs_status == expected_status)
        head = str(doc.get("verified_chain_head", "")) if doc else ""
        proof = str(doc.get(proof_field, "")) if doc else ""
        if head:
            heads.add(head)

        verifiers[key] = {
            "file": path,
            "present": doc is not None,
            "passed": passed,
            "observed_status": obs_status or "MISSING_OR_INVALID",
            "expected_status": expected_status,
            "proof": proof,
        }
        chain_items.append(f"{key}:{passed}:{obs_status}:{head}:{proof}")
        if not passed:
            failed_checks.append(key)

    head_consistent = len(heads) == 1
    if len(heads) > 1:
        failed_checks.append("chain_head_mismatch")

    active_head = next(iter(heads)) if len(heads) == 1 else ""
    has_alert = len(failed_checks) > 0
    summary_status = "MAINTENANCE_SUMMARY_ALERT" if has_alert else "MAINTENANCE_SUMMARY_VERIFIED_HIGH_ASSURANCE"
    summary_digest = sho556_digest("|".join(chain_items))

    summary_doc = {
        "summarized_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "maintenance_mode": "STABLE_STATE_MAINTENANCE",
        "summary_status": summary_status,
        "checks_passed": f"{len(verifier_specs) - len(failed_checks)}/{len(verifier_specs)}",
        "failed_checks": failed_checks,
        "chain_heads_consistent": head_consistent,
        "active_verified_chain_head": active_head,
        "verifiers": verifiers,
        "sho556_maintenance_summary_digest": summary_digest,
    }

    with open(SUMMARY_FILE, "w", encoding="utf-8") as sf:
        json.dump(summary_doc, sf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 MAINTENANCE SUMMARY ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Summary Status  : {green_text(summary_status) if not has_alert else red_text(summary_status)}")
    print(f"  Verifiers OK    : {len(verifier_specs) - len(failed_checks)}/{len(verifier_specs)}")
    print(f"  SHO-556 Digest  : {summary_digest[:44]}...")
    print(f"  Summary Saved   : {SUMMARY_FILE}")
    print("=" * 78)

    if has_alert:
        err = f"[ERROR] Maintenance summary alert -> failed/mismatched: {failed_checks}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log("INFO", f"Maintenance summary verified -> {SUMMARY_FILE} (head={active_head[:16]}...)")


if __name__ == "__main__":
    generate_maintenance_summary()
