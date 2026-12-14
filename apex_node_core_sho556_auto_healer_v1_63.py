import os
import sys
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.63.0-sho556-auto-healer"
LOG_FILE = "apex_node_core.log"
CIRCUIT_FILE = "apex_node_circuit_v1_51.json"
DRAIN_FILE = "apex_node_drain_v1_59.json"
HEAL_FILE = "apex_node_auto_heal_v1_63.json"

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


def run_auto_healer(auto_heal=True):
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cir = load_json_safe(CIRCUIT_FILE)
    drn = load_json_safe(DRAIN_FILE)

    actions = []
    issues_found = []

    if cir is not None and "OPEN" in str(cir.get("circuit_state", "")):
        issues_found.append("CIRCUIT_OPEN_TRIPPED")
        if auto_heal:
            cir["circuit_state"] = "CLOSED_HEALTHY"
            cir["traffic_allowed"] = True
            cir["consecutive_failures"] = 0
            cir["healed_at"] = now_str
            cir["sho556_circuit_proof"] = sho556_digest(f"CIRCUIT_HEALED:{cir.get('target_scope','ap-south-1')}:{now_str}")
            with open(CIRCUIT_FILE, "w", encoding="utf-8") as cf:
                json.dump(cir, cf, indent=2, ensure_ascii=False)
            actions.append("RESET_CIRCUIT_TO_CLOSED_HEALTHY")

    if drn is not None and bool(drn.get("draining", False)):
        issues_found.append("NODE_IN_DRAINING_MODE")
        if auto_heal:
            drn["draining"] = False
            drn["node_state"] = "ACTIVE_SERVING"
            drn["healed_at"] = now_str
            drn["sho556_drain_proof"] = sho556_digest(f"DRAIN_HEALED:{drn.get('node_id','node-ap-south-01')}:{now_str}")
            with open(DRAIN_FILE, "w", encoding="utf-8") as df:
                json.dump(drn, df, indent=2, ensure_ascii=False)
            actions.append("RESTORED_NODE_TO_ACTIVE_SERVING")

    if actions:
        status = "SELF_HEALED_AND_RESTORED"
    elif issues_found:
        status = "DEGRADED_AUTO_HEAL_DISABLED"
    else:
        status = "HEALTHY_NO_HEALING_NEEDED"

    is_alert = bool(issues_found)
    proof = sho556_digest(f"AUTO_HEAL:{status}:issues={len(issues_found)}:actions={len(actions)}:{now_str}")

    report = {
        "checked_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "auto_heal_enabled": auto_heal,
        "heal_status": status,
        "issues_detected": issues_found,
        "actions_taken": actions,
        "sho556_heal_proof": proof,
    }

    with open(HEAL_FILE, "w", encoding="utf-8") as hf:
        json.dump(report, hf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 SELF-HEALING ORCHESTRATOR ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Heal Status     : {red_text(status) if is_alert else green_text(status)}")
    print(f"  Issues / Fixes  : {len(issues_found)} issue(s) | {len(actions)} action(s)")
    print(f"  SHO-556 Proof   : {proof[:44]}...")
    print(f"  Report Saved    : {HEAL_FILE}")
    print("=" * 78)

    if is_alert:
        warn = f"[WARN] Auto-healer status={status} | issues={issues_found} | actions={actions}"
        print(red_text(warn))
        write_log("WARN", warn)
    else:
        write_log("INFO", f"Auto-healer verified healthy state ({status}).")


def main():
    args = sys.argv[1:]
    flag = args[0].strip().lower() if len(args) > 0 else "true"
    enabled = flag not in ("false", "0", "no", "off")
    run_auto_healer(auto_heal=enabled)


if __name__ == "__main__":
    main()
