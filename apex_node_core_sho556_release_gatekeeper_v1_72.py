import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.72.0-sho556-release-gatekeeper"
LOG_FILE = "apex_node_core.log"
GATE_FILE = "apex_node_release_gate_v1_72.json"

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


def evaluate_release_gates():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    cp = load_json_safe("apex_node_control_plane_v1_61.json")
    dr = load_json_safe("apex_node_drift_remediation_v1_62.json")
    hl = load_json_safe("apex_node_auto_heal_v1_63.json")
    lg = load_json_safe("apex_node_ledger_attestation_v1_64.json")
    sl = load_json_safe("apex_node_release_seal_v1_67.json")
    au = load_json_safe("apex_node_seal_audit_v1_68.json")
    pl = load_json_safe("apex_node_health_pulse_v1_69.json")
    sv = load_json_safe("apex_node_snapshot_verify_v1_71.json")

    gates = {
        "gate_control_plane": bool(cp and "SYNCED" in str(cp.get("sync_status", ""))),
        "gate_drift_clean": bool(dr and dr.get("status") in ("NO_DRIFT_STATE_ALIGNED", "DRIFT_DETECTED_AND_REMEDIATED")),
        "gate_auto_healer": bool(hl and hl.get("heal_status") in ("HEALTHY_NO_HEALING_NEEDED", "SELF_HEALED_AND_RESTORED")),
        "gate_ledger_attestation": bool(lg and lg.get("attestation_status") == "LEDGER_ATTESTED_HIGH_ASSURANCE"),
        "gate_release_seal": bool(sl and sl.get("seal_status") == "RELEASE_SEALED_HIGH_ASSURANCE"),
        "gate_seal_audit": bool(au and au.get("audit_status") == "SEAL_AUDIT_PASSED_HIGH_ASSURANCE"),
        "gate_health_pulse": bool(pl and pl.get("health_score_pct") == 100.0),
        "gate_snapshot_verify": bool(sv and sv.get("status") == "SNAPSHOT_VERIFIED_HIGH_ASSURANCE"),
    }

    failed_gates = [g for g, ok in gates.items() if not ok]
    passed_gates = len(gates) - len(failed_gates)
    is_blocked = len(failed_gates) > 0

    gate_decision = "RELEASE_GATE_BLOCKED" if is_blocked else "RELEASE_GATE_APPROVED_FAIL_SAFE"
    proof = sho556_digest(f"GATE:{gate_decision}:{passed_gates}/{len(gates)}:{now_str}")

    gate_doc = {
        "evaluated_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "gate_decision": gate_decision,
        "gates_passed": f"{passed_gates}/{len(gates)}",
        "failed_gates": failed_gates,
        "gates": gates,
        "sho556_gate_proof": proof,
    }

    with open(GATE_FILE, "w", encoding="utf-8") as gf:
        json.dump(gate_doc, gf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 RELEASE GATEKEEPER ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Gate Decision   : {red_text(gate_decision) if is_blocked else green_text(gate_decision)}")
    print(f"  Gates Passed    : {passed_gates}/{len(gates)}")
    print(f"  SHO-556 Proof   : {proof[:44]}...")
    print(f"  Gate Saved      : {GATE_FILE}")
    print("=" * 78)

    if is_blocked:
        err = f"[ERROR] Release gate blocked; failed={failed_gates}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log("INFO", f"Release gate approved ({passed_gates}/{len(gates)}) -> {GATE_FILE}")


if __name__ == "__main__":
    evaluate_release_gates()
