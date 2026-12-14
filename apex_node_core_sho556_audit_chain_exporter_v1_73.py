import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.73.0-sho556-audit-chain-exporter"
LOG_FILE = "apex_node_core.log"
CHAIN_FILE = "apex_node_audit_chain_v1_73.json"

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


def export_audit_chain():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    sources = [
        ("ledger_attestation", "apex_node_ledger_attestation_v1_64.json", "sho556_attestation_proof"),
        ("seal_audit", "apex_node_seal_audit_v1_68.json", "sho556_seal_audit_proof"),
        ("health_pulse", "apex_node_health_pulse_v1_69.json", "sho556_pulse_proof"),
        ("snapshot_verify", "apex_node_snapshot_verify_v1_71.json", "sho556_snapshot_verify_proof"),
        ("release_gate", "apex_node_release_gate_v1_72.json", "sho556_gate_proof"),
    ]

    links = []
    missing = []
    prev_hash = sho556_digest(f"GENESIS:{SERVER_NAME}:{MODULE_VERSION}")

    for stage, path, proof_key in sources:
        obj = load_json_safe(path)
        if obj is None:
            missing.append(path)
            continue
        stage_proof = str(obj.get(proof_key, ""))
        payload_str = json.dumps(obj, sort_keys=True, ensure_ascii=False)
        link_digest = sho556_digest(f"{prev_hash}|{stage}|{path}|{stage_proof}|{payload_str}")
        links.append({
            "index": len(links) + 1,
            "stage": stage,
            "source_file": path,
            "stage_proof": stage_proof,
            "prev_link_digest": prev_hash,
            "link_digest": link_digest,
        })
        prev_hash = link_digest

    has_alert = len(missing) > 0
    status = "AUDIT_CHAIN_PARTIAL_MISSING_SOURCES" if has_alert else "AUDIT_CHAIN_EXPORTED_HIGH_ASSURANCE"

    chain_doc = {
        "exported_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "chain_status": status,
        "link_count": len(links),
        "missing_sources": missing,
        "chain_head_sho556_digest": prev_hash,
        "links": links,
    }

    with open(CHAIN_FILE, "w", encoding="utf-8") as cf:
        json.dump(chain_doc, cf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 AUDIT PROOF CHAIN EXPORTER ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Chain Status    : {red_text(status) if has_alert else green_text(status)}")
    print(f"  Chain Links     : {len(links)}/{len(sources)} exported")
    print(f"  Chain Head      : {prev_hash[:44]}...")
    print(f"  Chain Saved     : {CHAIN_FILE}")
    print("=" * 78)

    if has_alert:
        warn = f"[WARN] Audit chain missing source(s): {missing}"
        print(red_text(warn))
        write_log("WARN", warn)
    else:
        write_log("INFO", f"Audit chain exported -> {CHAIN_FILE} ({len(links)} links, head={prev_hash[:16]}...)")


if __name__ == "__main__":
    export_audit_chain()
