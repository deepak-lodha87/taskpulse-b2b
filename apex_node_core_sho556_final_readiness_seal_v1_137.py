import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.137.0-sho556-final-readiness-seal"
LOG_FILE = "apex_node_core.log"
FINAL_SEAL_FILE = "apex_node_final_readiness_seal_v1_137.json"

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


def is_valid_hex_digest(val):
    return isinstance(val, str) and len(val) >= 32 and all(c in "0123456789abcdef" for c in val)


def issue_final_readiness_seal():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    gates = [
        (
            "cross_chain_master_verify",
            "apex_node_cross_chain_master_verify_v1_130.json",
            "CROSS_CHAIN_MASTER_VERIFIED_HIGH_ASSURANCE",
            "sho556_cross_chain_master_verify_proof",
        ),
        (
            "fail_safe_tamper_guard_verify",
            "apex_node_fail_safe_tamper_guard_verify_v1_132.json",
            "FAIL_SAFE_TAMPER_GUARD_VERIFIED_HIGH_ASSURANCE",
            "sho556_fail_safe_tamper_guard_verify_proof",
        ),
        (
            "snapshot_recovery_guard_verify",
            "apex_node_snapshot_recovery_guard_verify_v1_134.json",
            "SNAPSHOT_RECOVERY_GUARD_VERIFIED_HIGH_ASSURANCE",
            "sho556_snapshot_recovery_guard_verify_proof",
        ),
        (
            "audit_manifest_bundle_verify",
            "apex_node_audit_manifest_bundle_verify_v1_136.json",
            "AUDIT_MANIFEST_BUNDLE_VERIFIED_HIGH_ASSURANCE",
            "sho556_audit_manifest_bundle_verify_proof",
        ),
    ]

    gate_results = {}
    failed_gates = []
    heads = set()
    chain_parts = [SERVER_NAME, MODULE_VERSION, now_str]

    for name, path, expected_status, proof_key in gates:
        doc = load_json_safe(path)
        obs = str(doc.get("status", "")) if doc else ""
        head = str(doc.get("verified_chain_head", "")) if doc else ""
        proof = str(doc.get(proof_key, "")) if doc else ""

        ok = bool(
            doc is not None
            and obs == expected_status
            and is_valid_hex_digest(head)
            and is_valid_hex_digest(proof)
        )
        if head:
            heads.add(head)

        gate_results[name] = {
            "file": path,
            "passed": ok,
            "observed_status": obs or "MISSING_OR_INVALID",
            "verified_chain_head": head,
            "proof": proof,
        }
        chain_parts.append(f"{name}:{ok}:{obs}:{head}:{proof}")
        if not ok:
            failed_gates.append(name)

    heads_aligned = len(heads) == 1
    if not heads_aligned:
        failed_gates.append("chain_head_alignment")

    final_head = next(iter(heads)) if heads_aligned else ""
    all_passed = len(failed_gates) == 0
    final_status = (
        "FINAL_READINESS_SEAL_LOCKED_HIGH_ASSURANCE"
        if all_passed
        else "FINAL_READINESS_SEAL_HELD_GATE_FAILURE"
    )
    final_digest = sho556_digest("|".join(chain_parts))

    seal_doc = {
        "sealed_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "maintenance_mode": "STABLE_STATE_MAINTENANCE",
        "final_status": final_status,
        "gates_passed": f"{len(gates) - sum(1 for g in gate_results.values() if not g['passed'])}/{len(gates)}",
        "failed_gates": failed_gates,
        "chain_heads_aligned": heads_aligned,
        "final_verified_chain_head": final_head,
        "gates": gate_results,
        "sho556_final_readiness_seal_digest": final_digest,
    }

    with open(FINAL_SEAL_FILE, "w", encoding="utf-8") as sf:
        json.dump(seal_doc, sf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 FINAL READINESS SEAL ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Final Status    : {green_text(final_status) if all_passed else red_text(final_status)}")
    print(f"  Gates Passed    : {len(gates) - len(failed_gates) if heads_aligned else sum(1 for g in gate_results.values() if g['passed'])}/{len(gates)}")
    print(f"  SHO-556 Digest  : {final_digest[:44]}...")
    print(f"  Seal Saved      : {FINAL_SEAL_FILE}")
    print("=" * 78)

    if not all_passed:
        err = f"[ERROR] Final readiness seal held; failed_gates={failed_gates}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log("INFO", f"Final readiness seal locked -> {FINAL_SEAL_FILE} (head={final_head[:16]}...)")


if __name__ == "__main__":
    issue_final_readiness_seal()
