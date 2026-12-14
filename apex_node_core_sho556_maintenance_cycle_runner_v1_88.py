import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.88.0-sho556-maintenance-cycle-runner"
LOG_FILE = "apex_node_core.log"
CYCLE_FILE = "apex_node_maintenance_cycle_v1_88.json"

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


def run_maintenance_cycle():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    stage_specs = [
        ("handover_verify", "apex_node_handover_verify_v1_78.json", "status", "HANDOVER_VERIFIED_HIGH_ASSURANCE"),
        ("maintenance_sentinel", "apex_node_maintenance_sentinel_v1_79.json", "sentinel_status", "STABLE_STATE_VERIFIED_FAIL_SAFE"),
        ("baseline_verify", "apex_node_baseline_verify_v1_81.json", "status", "BASELINE_VERIFIED_HIGH_ASSURANCE"),
        ("archive_verify", "apex_node_archive_verify_v1_83.json", "status", "ARCHIVE_VERIFIED_HIGH_ASSURANCE"),
        ("readiness_verify", "apex_node_readiness_verify_v1_85.json", "status", "READINESS_VERIFIED_HIGH_ASSURANCE"),
        ("anchor_verify", "apex_node_anchor_verify_v1_87.json", "status", "ANCHOR_VERIFIED_HIGH_ASSURANCE"),
    ]

    stage_results = {}
    failed_stages = []
    chain_heads = set()
    chain_material = [SERVER_NAME, MODULE_VERSION, now_str]

    for label, path, key, expected in stage_specs:
        doc = load_json_safe(path)
        actual = str(doc.get(key, "")) if doc else ""
        passed = bool(doc is not None and actual == expected)
        head = str(doc.get("verified_chain_head", "")) if doc else ""
        if head:
            chain_heads.add(head)

        stage_results[label] = {
            "file": path,
            "present": doc is not None,
            "passed": passed,
            "observed_state": actual or "MISSING_OR_INVALID",
            "expected_state": expected,
        }
        chain_material.append(f"{label}:{passed}:{actual}:{head}")

        if not passed:
            failed_stages.append(label)

    heads_consistent = len(chain_heads) == 1
    if not heads_consistent and len(chain_heads) > 1:
        failed_stages.append("chain_head_divergence")

    active_head = next(iter(chain_heads)) if len(chain_heads) == 1 else ""
    has_alert = len(failed_stages) > 0
    cycle_status = "MAINTENANCE_CYCLE_ALERT" if has_alert else "MAINTENANCE_CYCLE_HEALTHY_HIGH_ASSURANCE"

    cycle_proof = sho556_digest("|".join(chain_material))

    cycle_doc = {
        "executed_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "cycle_status": cycle_status,
        "stages_passed": f"{len(stage_specs) - len(failed_stages)}/{len(stage_specs)}",
        "failed_stages": failed_stages,
        "chain_heads_consistent": heads_consistent,
        "active_verified_chain_head": active_head,
        "stages": stage_results,
        "sho556_maintenance_cycle_proof": cycle_proof,
    }

    with open(CYCLE_FILE, "w", encoding="utf-8") as cf:
        json.dump(cycle_doc, cf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 MAINTENANCE CYCLE RUNNER ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Cycle Status    : {red_text(cycle_status) if has_alert else green_text(cycle_status)}")
    print(f"  Stages Passed   : {len(stage_specs) - len(failed_stages)}/{len(stage_specs)}")
    print(f"  SHO-556 Proof   : {cycle_proof[:44]}...")
    print(f"  Report Saved    : {CYCLE_FILE}")
    print("=" * 78)

    if has_alert:
        err = f"[ERROR] Maintenance cycle alert -> failed/diverged: {failed_stages}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log("INFO", f"Maintenance cycle healthy -> {CYCLE_FILE} (head={active_head[:16]}...)")


if __name__ == "__main__":
    run_maintenance_cycle()
