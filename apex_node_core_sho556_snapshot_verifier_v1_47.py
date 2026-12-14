import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.47.0-sho556-snapshot-verifier"
LOG_FILE = "apex_node_core.log"
SNAPSHOT_FILE = "apex_node_snapshot_v1_46.json"
VERIFY_FILE = "apex_node_verify_v1_47.json"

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


def verify_against_snapshot():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    if not os.path.isfile(SNAPSHOT_FILE):
        err = f"[ERROR] Snapshot file '{SNAPSHOT_FILE}' not found. Run v1.46 first."
        print(red_text(err))
        write_log("ERROR", err)
        return

    try:
        with open(SNAPSHOT_FILE, "r", encoding="utf-8") as sf:
            snap = json.load(sf)
    except Exception as exc:
        err = f"[ERROR] Cannot read snapshot '{SNAPSHOT_FILE}': {exc}"
        print(red_text(err))
        write_log("ERROR", err)
        return

    states = snap.get("states", {}) if isinstance(snap, dict) else {}
    if not isinstance(states, dict) or not states:
        err = "[ERROR] Snapshot contains no state entries to verify."
        print(red_text(err))
        write_log("ERROR", err)
        return

    matched = []
    mismatched = []

    for path, entry in states.items():
        if not isinstance(entry, dict) or not entry.get("present") or not entry.get("valid_json"):
            continue
        expected_hash = entry.get("sho556_file_digest")
        if not os.path.isfile(path):
            mismatched.append({"file": path, "reason": "FILE_MISSING"})
            continue
        try:
            with open(path, "r", encoding="utf-8") as f:
                raw_text = f.read()
            json.loads(raw_text)
            current_hash = sho556_digest(f"{path}:{raw_text}")
            if current_hash == expected_hash:
                matched.append(path)
            else:
                mismatched.append({"file": path, "reason": "DIGEST_MISMATCH"})
        except Exception as exc:
            mismatched.append({"file": path, "reason": f"PARSE_ERROR: {exc}"})

    has_mismatch = len(mismatched) > 0
    status = "DRIFT_OR_TAMPER_DETECTED" if has_mismatch else "INTEGRITY_VERIFIED"
    proof = sho556_digest(f"VERIFY:{status}:ok={len(matched)}:bad={len(mismatched)}:{now_str}")

    report = {
        "verified_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "snapshot_source": SNAPSHOT_FILE,
        "status": status,
        "matched_files": matched,
        "mismatched_files": mismatched,
        "sho556_verify_proof": proof,
    }

    with open(VERIFY_FILE, "w", encoding="utf-8") as vf:
        json.dump(report, vf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 SNAPSHOT INTEGRITY VERIFIER ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Verification    : {red_text(status) if has_mismatch else green_text(status)}")
    print(f"  Files Matched   : {len(matched)} | Mismatched: {len(mismatched)}")
    print(f"  SHO-556 Proof   : {proof[:44]}...")
    print(f"  Report Saved    : {VERIFY_FILE}")
    print("=" * 78)

    for item in mismatched:
        err = f"[ERROR] Integrity alert on '{item['file']}' -> {item['reason']}"
        print(red_text(err))
        write_log("ERROR", err)

    if not has_mismatch:
        write_log("INFO", f"Snapshot integrity VERIFIED ({len(matched)} files match SHO-556 digests).")


if __name__ == "__main__":
    verify_against_snapshot()
