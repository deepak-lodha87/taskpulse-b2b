import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.74.0-sho556-audit-chain-verifier"
LOG_FILE = "apex_node_core.log"
CHAIN_FILE = "apex_node_audit_chain_v1_73.json"
CHAIN_VERIFY_FILE = "apex_node_audit_chain_verify_v1_74.json"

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


def verify_audit_chain():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    chain_doc = load_json_safe(CHAIN_FILE)
    if chain_doc is None:
        err = f"[ERROR] Audit chain file '{CHAIN_FILE}' missing or invalid. Run v1.73 first."
        print(red_text(err))
        write_log("ERROR", err)
        return

    links = chain_doc.get("links", [])
    if not isinstance(links, list) or not links:
        err = "[ERROR] Audit chain contains no links to verify."
        print(red_text(err))
        write_log("ERROR", err)
        return

    expected_prev = sho556_digest(f"GENESIS:{SERVER_NAME}:v1.73.0-sho556-audit-chain-exporter")
    verified_links = []
    broken_links = []

    for idx, link in enumerate(links, start=1):
        if not isinstance(link, dict):
            broken_links.append({"index": idx, "reason": "MALFORMED_LINK"})
            continue
        stage = str(link.get("stage", ""))
        src_file = str(link.get("source_file", ""))
        stage_proof = str(link.get("stage_proof", ""))
        rec_prev = str(link.get("prev_link_digest", ""))
        rec_digest = str(link.get("link_digest", ""))

        src_obj = load_json_safe(src_file)
        if src_obj is None:
            broken_links.append({"index": idx, "stage": stage, "reason": f"MISSING_SOURCE:{src_file}"})
            continue

        payload_str = json.dumps(src_obj, sort_keys=True, ensure_ascii=False)
        recomputed_digest = sho556_digest(f"{expected_prev}|{stage}|{src_file}|{stage_proof}|{payload_str}")

        if rec_prev != expected_prev:
            broken_links.append({"index": idx, "stage": stage, "reason": "PREV_LINK_DIGEST_MISMATCH"})
        elif rec_digest != recomputed_digest:
            broken_links.append({"index": idx, "stage": stage, "reason": "LINK_DIGEST_MISMATCH"})
        else:
            verified_links.append(stage or f"link_{idx}")

        expected_prev = recomputed_digest

    recorded_head = str(chain_doc.get("chain_head_sho556_digest", ""))
    head_matches = (expected_prev == recorded_head) and (len(broken_links) == 0)
    if not head_matches and len(broken_links) == 0:
        broken_links.append({"index": "HEAD", "stage": "chain_head", "reason": "CHAIN_HEAD_DIGEST_MISMATCH"})

    has_alert = len(broken_links) > 0
    status = "AUDIT_CHAIN_BROKEN_OR_TAMPERED" if has_alert else "AUDIT_CHAIN_VERIFIED_HIGH_ASSURANCE"
    proof = sho556_digest(f"CHAIN_VERIFY:{status}:ok={len(verified_links)}:bad={len(broken_links)}:{expected_prev}:{now_str}")

    report = {
        "verified_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "chain_source": CHAIN_FILE,
        "status": status,
        "verified_link_count": len(verified_links),
        "broken_link_count": len(broken_links),
        "head_digest_verified": head_matches,
        "computed_chain_head": expected_prev,
        "verified_links": verified_links,
        "broken_links": broken_links,
        "sho556_chain_verify_proof": proof,
    }

    with open(CHAIN_VERIFY_FILE, "w", encoding="utf-8") as vf:
        json.dump(report, vf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 AUDIT CHAIN VERIFIER ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Verify Status   : {red_text(status) if has_alert else green_text(status)}")
    print(f"  Links Checked   : {len(verified_links)} verified | {red_text(str(len(broken_links)) + ' issue(s)') if has_alert else '0 issues'}")
    print(f"  SHO-556 Proof   : {proof[:44]}...")
    print(f"  Report Saved    : {CHAIN_VERIFY_FILE}")
    print("=" * 78)

    for item in broken_links:
        err = f"[ERROR] Audit chain issue at {item.get('index')} ({item.get('stage', '')}) -> {item.get('reason')}"
        print(red_text(err))
        write_log("ERROR", err)

    if not has_alert:
        write_log("INFO", f"Audit chain verified -> {CHAIN_VERIFY_FILE} ({len(verified_links)} links intact)")


if __name__ == "__main__":
    verify_audit_chain()
