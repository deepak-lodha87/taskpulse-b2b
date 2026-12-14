import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.84.0-sho556-operational-readiness"
LOG_FILE = "apex_node_core.log"
READINESS_FILE = "apex_node_operational_readiness_v1_84.json"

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


def evaluate_operational_readiness():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    hv = load_json_safe("apex_node_handover_verify_v1_78.json")
    ms = load_json_safe("apex_node_maintenance_sentinel_v1_79.json")
    bv = load_json_safe("apex_node_baseline_verify_v1_81.json")
    av = load_json_safe("apex_node_archive_verify_v1_83.json")

    gates = {
        "handover_verified": bool(hv and hv.get("status") == "HANDOVER_VERIFIED_HIGH_ASSURANCE"),
        "sentinel_stable": bool(ms and ms.get("sentinel_status") == "STABLE_STATE_VERIFIED_FAIL_SAFE"),
        "baseline_verified": bool(bv and bv.get("status") == "BASELINE_VERIFIED_HIGH_ASSURANCE"),
        "archive_verified": bool(av and av.get("status") == "ARCHIVE_VERIFIED_HIGH_ASSURANCE"),
    }

    failed_gates = [name for name, passed in gates.items() if not passed]
    all_passed = len(failed_gates) == 0
    readiness_status = "OPERATIONAL_READY_HIGH_ASSURANCE" if all_passed else "OPERATIONAL_HOLD_GATE_FAILED"

    chain_head = str(hv.get("verified_chain_head", "")) if hv else ""
    arch_proof = str(av.get("sho556_archive_verify_proof", "")) if av else ""
    readiness_proof = sho556_digest(
        f"OP_READY:{readiness_status}:{chain_head}:{arch_proof}:{len(gates) - len(failed_gates)}/{len(gates)}:{now_str}"
    )

    report = {
        "evaluated_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "readiness_status": readiness_status,
        "gates_passed": f"{len(gates) - len(failed_gates)}/{len(gates)}",
        "failed_gates": failed_gates,
        "gates": gates,
        "verified_chain_head": chain_head,
        "archive_verify_proof": arch_proof,
        "sho556_readiness_proof": readiness_proof,
    }

    with open(READINESS_FILE, "w", encoding="utf-8") as rf:
        json.dump(report, rf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 OPERATIONAL READINESS ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Readiness       : {green_text(readiness_status) if all_passed else red_text(readiness_status)}")
    print(f"  Gates Passed    : {len(gates) - len(failed_gates)}/{len(gates)}")
    print(f"  SHO-556 Proof   : {readiness_proof[:44]}...")
    print(f"  Report Saved    : {READINESS_FILE}")
    print("=" * 78)

    if not all_passed:
        err = f"[ERROR] Operational readiness hold -> failed gates: {failed_gates}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log("INFO", f"Operational readiness confirmed -> {READINESS_FILE} (head={chain_head[:16]}...)")


if __name__ == "__main__":
    evaluate_operational_readiness()
