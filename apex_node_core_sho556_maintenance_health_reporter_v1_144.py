import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.144.0-sho556-maintenance-health-reporter"
LOG_FILE = "apex_node_core.log"
AUDIT_SUMMARY_FILE = "apex_node_maintenance_audit_summary_v1_143.json"
HEALTH_REPORT_FILE = "apex_node_maintenance_health_report_v1_144.json"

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


def generate_maintenance_health_report():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    audit = load_json_safe(AUDIT_SUMMARY_FILE)
    if audit is None:
        err = (
            f"[ERROR] Audit summary '{AUDIT_SUMMARY_FILE}' missing or invalid. "
            f"Run v1.143 first."
        )
        print(red_text(err))
        write_log("ERROR", err)
        return

    audit_status = str(audit.get("status", ""))
    stages_healthy = str(audit.get("stages_healthy", "0/6"))
    chain_head = str(audit.get("verified_chain_head", ""))
    audit_issues = audit.get("issues", []) if isinstance(audit.get("issues"), list) else []
    stages = audit.get("stages", {}) if isinstance(audit.get("stages"), dict) else {}

    degraded_stages = []
    for key, info in stages.items():
        if isinstance(info, dict):
            if info.get("present") is not True:
                degraded_stages.append(f"{key}:MISSING")
            elif str(info.get("status", "")).endswith(("FAILED", "DEGRADED", "MISSING")):
                degraded_stages.append(f"{key}:{info.get('status')}")

    all_issues = list(audit_issues) + [
        f"DEGRADED_STAGE:{item}" for item in degraded_stages if f"DEGRADED_STAGE:{item}" not in audit_issues
    ]

    has_alert = audit_status != "MAINTENANCE_AUDIT_HEALTHY_HIGH_ASSURANCE" or len(all_issues) > 0
    health_status = (
        "MAINTENANCE_HEALTH_ATTENTION_REQUIRED"
        if has_alert
        else "MAINTENANCE_HEALTH_OPTIMAL_HIGH_ASSURANCE"
    )
    report_digest = sho556_digest(
        f"MAINT_HEALTH:{health_status}:{chain_head}:{stages_healthy}:{len(all_issues)}:{now_str}"
    )

    report = {
        "reported_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "audit_source": AUDIT_SUMMARY_FILE,
        "status": health_status,
        "stages_healthy": stages_healthy,
        "verified_chain_head": chain_head,
        "issue_count": len(all_issues),
        "issues": all_issues,
        "sho556_maintenance_health_digest": report_digest,
    }

    with open(HEALTH_REPORT_FILE, "w", encoding="utf-8") as hf:
        json.dump(report, hf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 MAINTENANCE HEALTH REPORTER ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Health Status   : {red_text(health_status) if has_alert else green_text(health_status)}")
    print(f"  Stages Healthy  : {stages_healthy}")
    print(f"  Issue Count     : {len(all_issues)}")
    print(f"  SHO-556 Digest  : {report_digest[:44]}...")
    print(f"  Report Saved    : {HEALTH_REPORT_FILE}")
    print("=" * 78)

    if has_alert:
        err = f"[ERROR] Maintenance health attention required -> {all_issues}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log(
            "INFO",
            f"Maintenance health optimal ({stages_healthy} stages healthy) -> {HEALTH_REPORT_FILE}",
        )


if __name__ == "__main__":
    generate_maintenance_health_report()
