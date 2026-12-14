import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.75.0-sho556-release-manifest"
LOG_FILE = "apex_node_core.log"
MANIFEST_FILE = "apex_node_release_manifest_v1_75.json"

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


def build_release_manifest():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    sv = load_json_safe("apex_node_snapshot_verify_v1_71.json")
    rg = load_json_safe("apex_node_release_gate_v1_72.json")
    cv = load_json_safe("apex_node_audit_chain_verify_v1_74.json")

    missing = []
    if sv is None:
        missing.append("apex_node_snapshot_verify_v1_71.json")
    if rg is None:
        missing.append("apex_node_release_gate_v1_72.json")
    if cv is None:
        missing.append("apex_node_audit_chain_verify_v1_74.json")

    snapshot_ok = bool(sv and sv.get("status") == "SNAPSHOT_VERIFIED_HIGH_ASSURANCE")
    gate_ok = bool(rg and rg.get("gate_decision") == "RELEASE_GATE_APPROVED_FAIL_SAFE")
    chain_ok = bool(cv and cv.get("status") == "AUDIT_CHAIN_VERIFIED_HIGH_ASSURANCE")

    all_ready = (len(missing) == 0) and snapshot_ok and gate_ok and chain_ok
    manifest_status = "RELEASE_MANIFEST_READY_HIGH_ASSURANCE" if all_ready else "RELEASE_MANIFEST_HOLD_WITH_ALERTS"

    chain_head = str(cv.get("computed_chain_head", "")) if cv else ""
    gate_proof = str(rg.get("sho556_gate_proof", "")) if rg else ""
    snap_proof = str(sv.get("sho556_snapshot_verify_proof", "")) if sv else ""

    manifest_digest = sho556_digest(
        f"MANIFEST:{manifest_status}:{chain_head}:{gate_proof}:{snap_proof}:{now_str}"
    )

    manifest_doc = {
        "generated_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "manifest_status": manifest_status,
        "checks": {
            "snapshot_verified": snapshot_ok,
            "release_gate_approved": gate_ok,
            "audit_chain_verified": chain_ok,
        },
        "missing_inputs": missing,
        "references": {
            "snapshot_verify_proof": snap_proof,
            "release_gate_proof": gate_proof,
            "verified_chain_head": chain_head,
        },
        "sho556_release_manifest_digest": manifest_digest,
    }

    with open(MANIFEST_FILE, "w", encoding="utf-8") as mf:
        json.dump(manifest_doc, mf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 RELEASE MANIFEST ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Manifest Status : {green_text(manifest_status) if all_ready else red_text(manifest_status)}")
    print(f"  Core Checks     : snapshot={snapshot_ok} | gate={gate_ok} | chain={chain_ok}")
    print(f"  SHO-556 Digest  : {manifest_digest[:44]}...")
    print(f"  Manifest Saved  : {MANIFEST_FILE}")
    print("=" * 78)

    if not all_ready:
        err = f"[ERROR] Release manifest on hold; missing={missing}, snapshot={snapshot_ok}, gate={gate_ok}, chain={chain_ok}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log("INFO", f"Release manifest ready -> {MANIFEST_FILE} (head={chain_head[:16]}...)")


if __name__ == "__main__":
    build_release_manifest()
