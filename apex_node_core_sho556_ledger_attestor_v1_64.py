import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.64.0-sho556-ledger-attestor"
LOG_FILE = "apex_node_core.log"
ATTESTATION_FILE = "apex_node_ledger_attestation_v1_64.json"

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


def attest_ledger():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    tracked_files = [
        "apex_node_release_manifest_v1_54.json",
        "apex_node_manifest_verify_v1_55.json",
        "apex_node_config_v1_56.json",
        "apex_node_control_plane_v1_61.json",
        "apex_node_drift_remediation_v1_62.json",
        "apex_node_auto_heal_v1_63.json",
    ]

    records = []
    missing = []
    chain_parts = [SERVER_NAME, MODULE_VERSION, now_str]

    for path in tracked_files:
        if not os.path.isfile(path):
            missing.append(path)
            continue
        try:
            with open(path, "rb") as fb:
                raw = fb.read()
            digest = sho556_digest(f"{path}:{len(raw)}:{raw.decode('utf-8', errors='replace')}")
            records.append({"file": path, "bytes": len(raw), "sho556_digest": digest})
            chain_parts.append(f"{path}:{digest}")
        except Exception as exc:
            err = f"[ERROR] Ledger read failed for '{path}': {exc}"
            print(red_text(err))
            write_log("ERROR", err)
            return

    attestation_proof = sho556_digest("|".join(chain_parts))
    status = "ATTESTED_WITH_MISSING_FILES" if missing else "LEDGER_ATTESTED_HIGH_ASSURANCE"

    payload = {
        "attested_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "attestation_status": status,
        "attested_count": f"{len(records)}/{len(tracked_files)}",
        "missing_files": missing,
        "records": records,
        "sho556_attestation_proof": attestation_proof,
    }

    with open(ATTESTATION_FILE, "w", encoding="utf-8") as af:
        json.dump(payload, af, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 LEDGER ATTESTOR ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Attestation     : {red_text(status) if missing else green_text(status)}")
    print(f"  Tracked Files   : {len(records)}/{len(tracked_files)} attested")
    print(f"  SHO-556 Proof   : {attestation_proof[:44]}...")
    print(f"  Report Saved    : {ATTESTATION_FILE}")
    print("=" * 78)

    if missing:
        warn = f"[WARN] Ledger attestation missing file(s): {', '.join(missing)}"
        print(red_text(warn))
        write_log("WARN", warn)
    else:
        write_log("INFO", f"Ledger attested -> {ATTESTATION_FILE} ({len(records)}/{len(tracked_files)} files)")


if __name__ == "__main__":
    attest_ledger()
