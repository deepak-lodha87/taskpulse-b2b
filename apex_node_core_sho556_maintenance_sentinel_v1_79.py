import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.79.0-sho556-maintenance-sentinel"
LOG_FILE = "apex_node_core.log"
SENTINEL_FILE = "apex_node_maintenance_sentinel_v1_79.json"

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


def run_maintenance_sentinel():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    pl = load_json_safe("apex_node_health_pulse_v1_69.json")
    cv = load_json_safe("apex_node_audit_chain_verify_v1_74.json")
    mf = load_json_safe("apex_node_release_manifest_v1_75.json")
    hv = load_json_safe("apex_node_handover_verify_v1_78.json")

    checks = {
        "health_pulse_optimal": bool(pl and pl.get("health_score_pct") == 100.0),
        "audit_chain_intact": bool(cv and cv.get("status") == "AUDIT_CHAIN_VERIFIED_HIGH_ASSURANCE"),
        "release_manifest_ready": bool(mf and mf.get("manifest_status") == "RELEASE_MANIFEST_READY_HIGH_ASSURANCE"),
        "handover_verified": bool(hv and hv.get("status") == "HANDOVER_VERIFIED_HIGH_ASSURANCE"),
    }

    head_hv = str(hv.get("verified_chain_head", "")) if hv else ""
    head_cv = str(cv.get("computed_chain_head", "")) if cv else ""
    chain_head_aligned = bool(head_hv and head_cv and head_hv == head_cv)
    checks["chain_head_aligned"] = chain_head_aligned

    degraded = [k for k, ok in checks.items() if not ok]
    is_alert = len(degraded) > 0
    sentinel_status = "MAINTENANCE_DRIFT_DETECTED" if is_alert else "STABLE_STATE_VERIFIED_FAIL_SAFE"

    proof = sho556_digest(
        f"SENTINEL:{sentinel_status}:{head_hv}:{len(checks) - len(degraded)}/{len(checks)}:{now_str}"
    )

    report = {
        "checked_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "sentinel_status": sentinel_status,
        "checks_passed": f"{len(checks) - len(degraded)}/{len(checks)}",
        "degraded_checks": degraded,
        "checks": checks,
        "verified_chain_head": head_hv,
        "sho556_sentinel_proof": proof,
    }

    with open(SENTINEL_FILE, "w", encoding="utf-8") as sf:
        json.dump(report, sf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 MAINTENANCE SENTINEL ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Sentinel Status : {red_text(sentinel_status) if is_alert else green_text(sentinel_status)}")
    print(f"  Checks Passed   : {len(checks) - len(degraded)}/{len(checks)}")
    print(f"  SHO-556 Proof   : {proof[:44]}...")
    print(f"  Report Saved    : {SENTINEL_FILE}")
    print("=" * 78)

    if is_alert:
        warn = f"[WARN] Maintenance sentinel detected deviation -> {degraded}"
        print(red_text(warn))
        write_log("WARN", warn)
    else:
        write_log("INFO", f"Stable-state maintenance verified -> {SENTINEL_FILE} (head={head_hv[:16]}...)")


if __name__ == "__main__":
    run_maintenance_sentinel()
