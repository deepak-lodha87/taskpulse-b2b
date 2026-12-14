import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.130.0-sho556-cross-chain-master-verifier"
LOG_FILE = "apex_node_core.log"
MASTER_VERIFY_FILE = "apex_node_cross_chain_master_verify_v1_130.json"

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


def verify_cross_chain_master():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    checks = [
        (
            "continuity_baseline_verify",
            "apex_node_continuity_baseline_verify_v1_111.json",
            "CONTINUITY_BASELINE_VERIFIED_HIGH_ASSURANCE",
            "sho556_continuity_baseline_verify_proof",
        ),
        (
            "continuity_baseline_ledger_verify",
            "apex_node_continuity_baseline_ledger_verify_v1_113.json",
            "CONTINUITY_BASELINE_LEDGER_VERIFIED_HIGH_ASSURANCE",
            "sho556_continuity_baseline_ledger_verify_proof",
        ),
        (
            "continuity_baseline_pulse_verify",
            "apex_node_continuity_baseline_pulse_verify_v1_115.json",
            "CONTINUITY_BASELINE_PULSE_VERIFIED_HIGH_ASSURANCE",
            "sho556_continuity_baseline_pulse_verify_proof",
        ),
        (
            "continuity_baseline_report_verify",
            "apex_node_continuity_baseline_report_verify_v1_117.json",
            "CONTINUITY_BASELINE_REPORT_VERIFIED_HIGH_ASSURANCE",
            "sho556_continuity_baseline_report_verify_proof",
        ),
        (
            "continuity_baseline_seal_verify",
            "apex_node_continuity_baseline_seal_verify_v1_119.json",
            "CONTINUITY_BASELINE_SEAL_VERIFIED_HIGH_ASSURANCE",
            "sho556_continuity_baseline_seal_verify_proof",
        ),
        (
            "continuity_baseline_anchor_verify",
            "apex_node_continuity_baseline_anchor_verify_v1_121.json",
            "CONTINUITY_BASELINE_ANCHOR_VERIFIED_HIGH_ASSURANCE",
            "sho556_continuity_baseline_anchor_verify_proof",
        ),
        (
            "continuity_baseline_anchor_ledger_verify",
            "apex_node_continuity_baseline_anchor_ledger_verify_v1_123.json",
            "CONTINUITY_BASELINE_ANCHOR_LEDGER_VERIFIED_HIGH_ASSURANCE",
            "sho556_continuity_baseline_anchor_ledger_verify_proof",
        ),
        (
            "continuity_baseline_anchor_pulse_verify",
            "apex_node_continuity_baseline_anchor_pulse_verify_v1_125.json",
            "CONTINUITY_BASELINE_ANCHOR_PULSE_VERIFIED_HIGH_ASSURANCE",
            "sho556_continuity_baseline_anchor_pulse_verify_proof",
        ),
        (
            "continuity_baseline_anchor_report_verify",
            "apex_node_continuity_baseline_anchor_report_verify_v1_127.json",
            "CONTINUITY_BASELINE_ANCHOR_REPORT_VERIFIED_HIGH_ASSURANCE",
            "sho556_continuity_baseline_anchor_report_verify_proof",
        ),
        (
            "continuity_baseline_anchor_seal_verify",
            "apex_node_continuity_baseline_anchor_seal_verify_v1_129.json",
            "CONTINUITY_BASELINE_ANCHOR_SEAL_VERIFIED_HIGH_ASSURANCE",
            "sho556_continuity_baseline_anchor_seal_verify_proof",
        ),
    ]

    layer_results = {}
    issues = []
    heads = set()
    proof_chain = [SERVER_NAME, MODULE_VERSION, now_str]

    for name, path, expected_status, proof_key in checks:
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

        layer_results[name] = {
            "file": path,
            "verified": ok,
            "observed_status": obs or "MISSING_OR_INVALID",
            "verified_chain_head": head,
            "proof": proof,
        }
        proof_chain.append(f"{name}:{ok}:{obs}:{head}:{proof}")
        if not ok:
            issues.append(f"LAYER_FAILED:{name}")

    heads_consistent = len(heads) == 1
    if not heads_consistent:
        issues.append(f"CHAIN_HEAD_DIVERGENCE(count={len(heads)})")

    master_head = next(iter(heads)) if heads_consistent else ""
    has_alert = len(issues) > 0
    status = (
        "CROSS_CHAIN_MASTER_VERIFICATION_FAILED"
        if has_alert
        else "CROSS_CHAIN_MASTER_VERIFIED_HIGH_ASSURANCE"
    )
    master_proof = sho556_digest("|".join(proof_chain))

    report = {
        "verified_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "status": status,
        "layers_checked": len(checks),
        "layers_verified": sum(1 for v in layer_results.values() if v["verified"]),
        "chain_heads_consistent": heads_consistent,
        "master_verified_chain_head": master_head,
        "issue_count": len(issues),
        "issues": issues,
        "layers": layer_results,
        "sho556_cross_chain_master_verify_proof": master_proof,
    }

    with open(MASTER_VERIFY_FILE, "w", encoding="utf-8") as mf:
        json.dump(report, mf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 CROSS-CHAIN MASTER VERIFIER ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Master Status   : {red_text(status) if has_alert else green_text(status)}")
    print(f"  Layers Verified : {report['layers_verified']}/{report['layers_checked']}")
    print(f"  Heads Consistent: {green_text('YES') if heads_consistent else red_text('NO')}")
    print(f"  SHO-556 Proof   : {master_proof[:44]}...")
    print(f"  Report Saved    : {MASTER_VERIFY_FILE}")
    print("=" * 78)

    if has_alert:
        err = f"[ERROR] Cross-chain master verification failed -> {issues}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log("INFO", f"Cross-chain master verified ({report['layers_verified']}/{report['layers_checked']} layers) -> {MASTER_VERIFY_FILE}")


if __name__ == "__main__":
    verify_cross_chain_master()
