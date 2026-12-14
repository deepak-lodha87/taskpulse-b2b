import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.69.0-sho556-health-pulse"
LOG_FILE = "apex_node_core.log"
PULSE_FILE = "apex_node_health_pulse_v1_69.json"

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


def emit_health_pulse():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    cp = load_json_safe("apex_node_control_plane_v1_61.json")
    hl = load_json_safe("apex_node_auto_heal_v1_63.json")
    lg = load_json_safe("apex_node_ledger_attestation_v1_64.json")
    bd = load_json_safe("apex_node_release_bundle_v1_65.json")
    au = load_json_safe("apex_node_seal_audit_v1_68.json")

    checks = {
        "control_plane_synced": bool(cp and "SYNCED" in str(cp.get("sync_status", ""))),
        "auto_healer_ready": bool(hl and hl.get("heal_status") in ("HEALTHY_NO_HEALING_NEEDED", "SELF_HEALED_AND_RESTORED")),
        "ledger_attested": bool(lg and lg.get("attestation_status") == "LEDGER_ATTESTED_HIGH_ASSURANCE"),
        "release_bundle_packaged": bool(bd and bd.get("bundle_status") == "BUNDLE_PACKAGED_VERIFIED"),
        "seal_audit_passed": bool(au and au.get("audit_status") == "SEAL_AUDIT_PASSED_HIGH_ASSURANCE"),
    }

    failed_checks = [k for k, ok in checks.items() if not ok]
    passed_count = len(checks) - len(failed_checks)
    health_pct = round((passed_count / len(checks)) * 100.0, 2)
    is_alert = len(failed_checks) > 0

    pulse_status = "CLUSTER_PULSE_DEGRADED" if is_alert else "CLUSTER_PULSE_OPTIMAL_FAIL_SAFE"
    proof = sho556_digest(f"HEALTH_PULSE:{pulse_status}:{passed_count}/{len(checks)}:{health_pct}%:{now_str}")

    pulse = {
        "pulsed_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "pulse_status": pulse_status,
        "health_score_pct": health_pct,
        "checks_passed": f"{passed_count}/{len(checks)}",
        "failed_checks": failed_checks,
        "checks": checks,
        "sho556_pulse_proof": proof,
    }

    with open(PULSE_FILE, "w", encoding="utf-8") as pf:
        json.dump(pulse, pf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 CLUSTER HEALTH PULSE ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Pulse Status    : {red_text(pulse_status) if is_alert else green_text(pulse_status)}")
    print(f"  Health Score    : {passed_count}/{len(checks)} ({health_pct}%)")
    print(f"  SHO-556 Proof   : {proof[:44]}...")
    print(f"  Pulse Saved     : {PULSE_FILE}")
    print("=" * 78)

    if is_alert:
        warn = f"[WARN] Cluster health pulse degraded ({health_pct}%); failed={failed_checks}"
        print(red_text(warn))
        write_log("WARN", warn)
    else:
        write_log("INFO", f"Cluster health pulse optimal ({health_pct}%) -> {PULSE_FILE}")


if __name__ == "__main__":
    emit_health_pulse()
