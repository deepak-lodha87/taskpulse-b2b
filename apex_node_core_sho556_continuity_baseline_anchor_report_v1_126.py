import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.126.0-sho556-continuity-baseline-anchor-report"
LOG_FILE = "apex_node_core.log"
REPORT_FILE = "apex_node_continuity_baseline_anchor_report_v1_126.json"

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


def build_continuity_baseline_anchor_report():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    sources = [
        ("continuity_baseline_anchor_verify", "apex_node_continuity_baseline_anchor_verify_v1_121.json", "CONTINUITY_BASELINE_ANCHOR_VERIFIED_HIGH_ASSURANCE", "sho556_continuity_baseline_anchor_verify_proof"),
        ("continuity_baseline_anchor_ledger_verify", "apex_node_continuity_baseline_anchor_ledger_verify_v1_123.json", "CONTINUITY_BASELINE_ANCHOR_LEDGER_VERIFIED_HIGH_ASSURANCE", "sho556_continuity_baseline_anchor_ledger_verify_proof"),
        ("continuity_baseline_anchor_pulse_verify", "apex_node_continuity_baseline_anchor_pulse_verify_v1_125.json", "CONTINUITY_BASELINE_ANCHOR_PULSE_VERIFIED_HIGH_ASSURANCE", "sho556_continuity_baseline_anchor_pulse_verify_proof"),
    ]

    artifacts = {}
    failed = []
    heads = set()
    chain_parts = [SERVER_NAME, MODULE_VERSION, now_str]

    for key, path, expected_status, proof_field in sources:
        doc = load_json_safe(path)
        obs = str(doc.get("status", "")) if doc else ""
        passed = bool(doc is not None and obs == expected_status)
        head = str(doc.get("verified_chain_head", "")) if doc else ""
        proof = str(doc.get(proof_field, "")) if doc else ""
        if head:
            heads.add(head)

        artifacts[key] = {
            "file": path,
            "present": doc is not None,
            "passed": passed,
            "observed_status": obs or "MISSING_OR_INVALID",
            "expected_status": expected_status,
            "proof": proof,
        }
        chain_parts.append(f"{key}:{passed}:{obs}:{head}:{proof}")
        if not passed:
            failed.append(key)

    heads_ok = len(heads) == 1
    if len(heads) > 1:
        failed.append("chain_head_mismatch")

    active_head = next(iter(heads)) if len(heads) == 1 else ""
    has_alert = len(failed) > 0
    report_status = (
        "CONTINUITY_BASELINE_ANCHOR_REPORT_ALERT"
        if has_alert
        else "CONTINUITY_BASELINE_ANCHOR_REPORT_VERIFIED_HIGH_ASSURANCE"
    )
    report_digest = sho556_digest("|".join(chain_parts))

    report_doc = {
        "reported_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "anchor_label": "v1.120-continuity-baseline-anchor",
        "report_status": report_status,
        "artifacts_verified": f"{len(sources) - len(failed)}/{len(sources)}",
        "failed_checks": failed,
        "chain_heads_consistent": heads_ok,
        "active_verified_chain_head": active_head,
        "artifacts": artifacts,
        "sho556_continuity_baseline_anchor_report_digest": report_digest,
    }

    with open(REPORT_FILE, "w", encoding="utf-8") as rf:
        json.dump(report_doc, rf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 CONTINUITY BASELINE ANCHOR REPORT ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Report Status   : {green_text(report_status) if not has_alert else red_text(report_status)}")
    print(f"  Artifacts OK    : {len(sources) - len(failed)}/{len(sources)}")
    print(f"  SHO-556 Digest  : {report_digest[:44]}...")
    print(f"  Report Saved    : {REPORT_FILE}")
    print("=" * 78)

    if has_alert:
        err = f"[ERROR] Continuity baseline anchor report alert -> failed/mismatched: {failed}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log("INFO", f"Continuity baseline anchor report generated -> {REPORT_FILE} (head={active_head[:16]}...)")


if __name__ == "__main__":
    build_continuity_baseline_anchor_report()
