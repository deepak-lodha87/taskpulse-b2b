import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.145.0-sho556-maintenance-alert-dispatch"
LOG_FILE = "apex_node_core.log"
HEALTH_REPORT_FILE = "apex_node_maintenance_health_report_v1_144.json"
ALERT_RECORD_FILE = "apex_node_maintenance_alert_v1_145.json"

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


def dispatch_maintenance_alert():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    health = load_json_safe(HEALTH_REPORT_FILE)
    if health is None:
        err = (
            f"[ERROR] Maintenance health report '{HEALTH_REPORT_FILE}' missing or invalid. "
            f"Run v1.144 first."
        )
        print(red_text(err))
        write_log("ERROR", err)
        return

    health_status = str(health.get("status", ""))
    stages_healthy = str(health.get("stages_healthy", "0/6"))
    chain_head = str(health.get("verified_chain_head", ""))
    issues = health.get("issues", []) if isinstance(health.get("issues"), list) else []

    alert_required = (health_status != "MAINTENANCE_HEALTH_OPTIMAL_HIGH_ASSURANCE") or (len(issues) > 0)
    dispatch_status = (
        "MAINTENANCE_ALERT_RAISED"
        if alert_required
        else "NO_ACTION_REQUIRED_HEALTHY"
    )
    recommended_actions = (
        [
            "Inspect degraded stages in apex_node_maintenance_audit_summary_v1_143.json",
            "Re-run guards/verifiers (v1.131-v1.144) if a file or chain head drifted",
        ]
        if alert_required
        else ["Continue scheduled stable-state maintenance checks"]
    )

    alert_digest = sho556_digest(
        f"MAINT_ALERT:{dispatch_status}:{chain_head}:{stages_healthy}:{len(issues)}:{now_str}"
    )

    alert_doc = {
        "dispatched_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "health_source": HEALTH_REPORT_FILE,
        "status": dispatch_status,
        "alert_required": alert_required,
        "stages_healthy": stages_healthy,
        "verified_chain_head": chain_head,
        "issue_count": len(issues),
        "issues": issues,
        "recommended_actions": recommended_actions,
        "sho556_maintenance_alert_digest": alert_digest,
    }

    with open(ALERT_RECORD_FILE, "w", encoding="utf-8") as af:
        json.dump(alert_doc, af, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 MAINTENANCE ALERT DISPATCH ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Alert Status    : {red_text(dispatch_status) if alert_required else green_text(dispatch_status)}")
    print(f"  Stages Healthy  : {stages_healthy}")
    print(f"  Issue Count     : {len(issues)}")
    print(f"  SHO-556 Digest  : {alert_digest[:44]}...")
    print(f"  Record Saved    : {ALERT_RECORD_FILE}")
    print("=" * 78)

    if alert_required:
        err = f"[ERROR] Maintenance alert raised -> {issues}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log(
            "INFO",
            f"Maintenance healthy; no alert required ({stages_healthy}) -> {ALERT_RECORD_FILE}",
        )


if __name__ == "__main__":
    dispatch_maintenance_alert()
