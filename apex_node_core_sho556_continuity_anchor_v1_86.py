import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.86.0-sho556-continuity-anchor"
LOG_FILE = "apex_node_core.log"
ANCHOR_FILE = "apex_node_continuity_anchor_v1_86.json"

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


def create_continuity_anchor():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    bv = load_json_safe("apex_node_baseline_verify_v1_81.json")
    av = load_json_safe("apex_node_archive_verify_v1_83.json")
    rv = load_json_safe("apex_node_readiness_verify_v1_85.json")

    missing = []
    if bv is None:
        missing.append("apex_node_baseline_verify_v1_81.json")
    if av is None:
        missing.append("apex_node_archive_verify_v1_83.json")
    if rv is None:
        missing.append("apex_node_readiness_verify_v1_85.json")

    base_ok = bool(bv and bv.get("status") == "BASELINE_VERIFIED_HIGH_ASSURANCE")
    arch_ok = bool(av and av.get("status") == "ARCHIVE_VERIFIED_HIGH_ASSURANCE")
    ready_ok = bool(rv and rv.get("status") == "READINESS_VERIFIED_HIGH_ASSURANCE")

    all_ok = (len(missing) == 0) and base_ok and arch_ok and ready_ok
    anchor_status = "CONTINUITY_ANCHOR_LOCKED_HIGH_ASSURANCE" if all_ok else "CONTINUITY_ANCHOR_DEGRADED"

    chain_head = str(rv.get("verified_chain_head", "")) if rv else ""
    ready_proof = str(rv.get("sho556_readiness_verify_proof", "")) if rv else ""
    arch_proof = str(av.get("sho556_archive_verify_proof", "")) if av else ""
    base_proof = str(bv.get("sho556_baseline_verify_proof", "")) if bv else ""

    anchor_digest = sho556_digest(
        f"ANCHOR:{anchor_status}:{chain_head}:{ready_proof}:{arch_proof}:{base_proof}:{now_str}"
    )

    anchor_doc = {
        "anchored_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "continuity_mode": "STABLE_STATE_MAINTENANCE",
        "anchor_status": anchor_status,
        "checks": {
            "baseline_verified": base_ok,
            "archive_verified": arch_ok,
            "readiness_verified": ready_ok,
        },
        "missing_inputs": missing,
        "resume_point": {
            "last_verified_module": "v1.85.0-sho556-readiness-verifier",
            "verified_chain_head": chain_head,
            "baseline_verify_proof": base_proof,
            "archive_verify_proof": arch_proof,
            "readiness_verify_proof": ready_proof,
        },
        "sho556_continuity_anchor_digest": anchor_digest,
    }

    with open(ANCHOR_FILE, "w", encoding="utf-8") as af:
        json.dump(anchor_doc, af, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 CONTINUITY ANCHOR ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Anchor Status   : {green_text(anchor_status) if all_ok else red_text(anchor_status)}")
    print(f"  Resume Point    : {chain_head[:24]}..." if chain_head else "  Resume Point    : N/A")
    print(f"  SHO-556 Digest  : {anchor_digest[:44]}...")
    print(f"  Anchor Saved    : {ANCHOR_FILE}")
    print("=" * 78)

    if not all_ok:
        err = f"[ERROR] Continuity anchor degraded; missing={missing}, base={base_ok}, arch={arch_ok}, ready={ready_ok}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log("INFO", f"Continuity anchor locked -> {ANCHOR_FILE} (head={chain_head[:16]}...)")


if __name__ == "__main__":
    create_continuity_anchor()
