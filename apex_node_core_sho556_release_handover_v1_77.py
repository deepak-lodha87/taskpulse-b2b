import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.77.0-sho556-release-handover"
LOG_FILE = "apex_node_core.log"
HANDOVER_FILE = "apex_node_release_handover_v1_77.json"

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


def generate_release_handover():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    mf = load_json_safe("apex_node_release_manifest_v1_75.json")
    mv = load_json_safe("apex_node_manifest_verify_v1_76.json")

    missing = []
    if mf is None:
        missing.append("apex_node_release_manifest_v1_75.json")
    if mv is None:
        missing.append("apex_node_manifest_verify_v1_76.json")

    manifest_verified = bool(mv and mv.get("status") == "MANIFEST_VERIFIED_HIGH_ASSURANCE")
    chain_head = str(mv.get("verified_chain_head", "")) if mv else ""
    manifest_digest = str(mf.get("sho556_release_manifest_digest", "")) if mf else ""

    ready = (len(missing) == 0) and manifest_verified
    handover_status = "RELEASE_HANDOVER_COMPLETE_HIGH_ASSURANCE" if ready else "RELEASE_HANDOVER_BLOCKED"

    handover_digest = sho556_digest(
        f"HANDOVER:{handover_status}:{chain_head}:{manifest_digest}:{now_str}"
    )

    handover_doc = {
        "handover_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "handover_status": handover_status,
        "manifest_verified": manifest_verified,
        "missing_inputs": missing,
        "verified_chain_head": chain_head,
        "release_manifest_digest": manifest_digest,
        "sho556_handover_digest": handover_digest,
    }

    with open(HANDOVER_FILE, "w", encoding="utf-8") as hf:
        json.dump(handover_doc, hf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 RELEASE HANDOVER ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Handover Status : {green_text(handover_status) if ready else red_text(handover_status)}")
    print(f"  Manifest Check  : {'PASSED' if manifest_verified else 'FAILED/MISSING'}")
    print(f"  SHO-556 Digest  : {handover_digest[:44]}...")
    print(f"  Handover Saved  : {HANDOVER_FILE}")
    print("=" * 78)

    if not ready:
        err = f"[ERROR] Release handover blocked; missing={missing}, manifest_verified={manifest_verified}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log("INFO", f"Release handover complete -> {HANDOVER_FILE} (head={chain_head[:16]}...)")


if __name__ == "__main__":
    generate_release_handover()
