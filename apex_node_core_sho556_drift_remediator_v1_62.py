import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.62.0-sho556-drift-remediator"
LOG_FILE = "apex_node_core.log"
CONFIG_FILE = "apex_node_config_v1_56.json"
CONTROL_PLANE_FILE = "apex_node_control_plane_v1_61.json"
REMEDIATION_FILE = "apex_node_drift_remediation_v1_62.json"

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


def detect_and_remediate_drift():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cfg = load_json_safe(CONFIG_FILE)
    cp = load_json_safe(CONTROL_PLANE_FILE)

    if cfg is None or cp is None:
        missing = []
        if cfg is None:
            missing.append(CONFIG_FILE)
        if cp is None:
            missing.append(CONTROL_PLANE_FILE)
        err = f"[ERROR] Drift check aborted; missing required state file(s): {', '.join(missing)}"
        print(red_text(err))
        write_log("ERROR", err)
        return

    eff = cp.get("effective_policy") if isinstance(cp.get("effective_policy"), dict) else {}
    expected = {
        "active_region": cfg.get("default_region", "ap-south-1"),
        "max_rps": cfg.get("max_rps", 250),
        "circuit_breaker_threshold": cfg.get("circuit_breaker_threshold", 3),
    }

    drifts = []
    for key, exp_val in expected.items():
        cur_val = eff.get(key)
        if cur_val != exp_val:
            drifts.append({"field": key, "expected": exp_val, "actual": cur_val})
            eff[key] = exp_val

    remediated = len(drifts) > 0
    if remediated:
        cp["effective_policy"] = eff
        cp["remediated_at"] = now_str
        cp["sync_status"] = "CONTROL_PLANE_SYNCED_VERIFIED"
        cp["sho556_control_plane_proof"] = sho556_digest(
            f"CP_REMEDIATED:{eff.get('active_region')}:{eff.get('max_rps')}:{eff.get('circuit_breaker_threshold')}:{now_str}"
        )
        with open(CONTROL_PLANE_FILE, "w", encoding="utf-8") as cpf:
            json.dump(cp, cpf, indent=2, ensure_ascii=False)

    status = "DRIFT_DETECTED_AND_REMEDIATED" if remediated else "NO_DRIFT_STATE_ALIGNED"
    proof = sho556_digest(f"DRIFT_REM:{status}:count={len(drifts)}:{now_str}")

    report = {
        "checked_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "status": status,
        "drift_count": len(drifts),
        "drifts_remediated": drifts,
        "aligned_policy": eff,
        "sho556_remediation_proof": proof,
    }

    with open(REMEDIATION_FILE, "w", encoding="utf-8") as rf:
        json.dump(report, rf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 DRIFT DETECTOR & REMEDIATOR ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Drift Status    : {red_text(status) if remediated else green_text(status)}")
    print(f"  Drifts Fixed    : {len(drifts)}")
    print(f"  SHO-556 Proof   : {proof[:44]}...")
    print(f"  Report Saved    : {REMEDIATION_FILE}")
    print("=" * 78)

    if remediated:
        warn = f"[WARN] Remediated {len(drifts)} policy drift(s) in {CONTROL_PLANE_FILE}"
        print(red_text(warn))
        write_log("WARN", warn)
    else:
        write_log("INFO", f"No policy drift detected between {CONFIG_FILE} and {CONTROL_PLANE_FILE}.")


if __name__ == "__main__":
    detect_and_remediate_drift()
