import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.53.0-sho556-global-readiness"
LOG_FILE = "apex_node_core.log"
READINESS_FILE = "apex_node_readiness_v1_53.json"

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


def safe_load(path):
    if not os.path.isfile(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else None
    except Exception:
        return None


def evaluate_global_readiness():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    artifacts = {
        "cluster": safe_load("apex_node_cluster_v1_36.json"),
        "snapshot": safe_load("apex_node_snapshot_v1_46.json"),
        "verify": safe_load("apex_node_verify_v1_47.json"),
        "edge": safe_load("apex_node_global_edge_v1_48.json"),
        "region": safe_load("apex_node_region_routing_v1_49.json"),
        "throttle": safe_load("apex_node_throttle_v1_50.json"),
        "circuit": safe_load("apex_node_circuit_v1_51.json"),
        "audit": safe_load("apex_node_audit_chain_v1_52.json"),
    }

    checks = {
        "cluster_registry_present": artifacts["cluster"] is not None,
        "snapshot_verified": (artifacts["snapshot"] or {}).get("snapshot_status") == "VERIFIED_SNAPSHOT",
        "integrity_verified": (artifacts["verify"] or {}).get("status") == "INTEGRITY_VERIFIED",
        "global_edge_plan_ready": artifacts["edge"] is not None,
        "region_routing_active": (artifacts["region"] or {}).get("active_region") is not None,
        "traffic_throttler_ready": artifacts["throttle"] is not None,
        "circuit_breaker_ready": artifacts["circuit"] is not None,
        "audit_chain_built": (artifacts["audit"] or {}).get("sho556_chain_head") is not None,
    }

    passed = sum(1 for ok in checks.values() if ok)
    total = len(checks)
    score = round((passed / total) * 100.0, 1)
    failed_checks = [k for k, ok in checks.items() if not ok]
    historical_alerts = int((artifacts["audit"] or {}).get("alert_entries_count", 0))

    readiness_status = "GLOBAL_HIGH_ASSURANCE_READY" if not failed_checks else "PARTIAL_READINESS_REVIEW"
    proof = sho556_digest(f"READINESS:{score}%:passed={passed}/{total}:alerts={historical_alerts}:{now_str}")

    report = {
        "evaluated_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "readiness_score_pct": score,
        "checks_passed": f"{passed}/{total}",
        "readiness_status": readiness_status,
        "historical_log_alerts": historical_alerts,
        "checks": checks,
        "failed_checks": failed_checks,
        "sho556_readiness_proof": proof,
    }

    with open(READINESS_FILE, "w", encoding="utf-8") as rf:
        json.dump(report, rf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 GLOBAL READINESS SCORECARD ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Readiness Score : {score}% ({passed}/{total} checks passed)")
    print(f"  System Status   : {red_text(readiness_status) if failed_checks else green_text(readiness_status)}")
    print(f"  Log Alerts      : {red_text(str(historical_alerts) + ' historical alert(s)') if historical_alerts else green_text('0')}")
    print(f"  SHO-556 Proof   : {proof[:44]}...")
    print(f"  Report Saved    : {READINESS_FILE}")
    print("=" * 78)

    for fc in failed_checks:
        err = f"[WARN] Readiness check pending/failed: {fc}"
        print(red_text(err))
        write_log("WARN", err)

    if not failed_checks:
        write_log("INFO", f"Global readiness {score}% ({passed}/{total}) | historical_alerts={historical_alerts}")


if __name__ == "__main__":
    evaluate_global_readiness()
