import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.161.0-sho556-maintenance-package-snapshot-verifier"
LOG_FILE = "apex_node_core.log"
SNAPSHOT_FILE = "apex_node_maintenance_package_snapshot_v1_160.json"
SNAPSHOT_VERIFY_FILE = "apex_node_maintenance_package_snapshot_verify_v1_161.json"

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
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass


def sho556_digest(material_str):
    raw = material_str.encode("utf-8")
    h1 = hashlib.sha512(b"SHO556:A:" + raw).hexdigest()
    h2 = hashlib.sha3_512(b"SHO556:B:" + raw).hexdigest()
    return (h1 + h2)[:139]


def file_sha256_safe(path):
    if not os.path.isfile(path):
        return None
    try:
        h = hashlib.sha256()
        with open(path, "rb") as f:
            while True:
                chunk = f.read(65536)
                if not chunk:
                    break
                h.update(chunk)
        return h.hexdigest()
    except Exception:
        return None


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


def verify_package_snapshot():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    snap = load_json_safe(SNAPSHOT_FILE)
    if snap is None:
        err = f"[ERROR] Snapshot file '{SNAPSHOT_FILE}' missing or invalid. Run v1.160 first."
        print(red_text(err))
        write_log("ERROR", err)
        return

    snap_status = str(snap.get("status", ""))
    snap_gate = str(snap.get("gate_result", ""))
    snap_digest = str(snap.get("sho556_maintenance_package_snapshot_digest", ""))
    source_hashes = snap.get("source_hashes", {}) if isinstance(snap.get("source_hashes"), dict) else {}

    reasons = []
    if snap_gate != "PASS" or snap_status != "MAINTENANCE_PACKAGE_SNAPSHOT_READY_HIGH_ASSURANCE":
        reasons.append(f"SNAPSHOT_NOT_READY(gate={snap_gate},status={snap_status or 'UNKNOWN'})")
    if not is_valid_hex_digest(snap_digest):
        reasons.append("INVALID_SNAPSHOT_DIGEST")
    if len(source_hashes) == 0:
        reasons.append("NO_SOURCE_HASHES_RECORDED")

    verified_sources = 0
    for src_path, expected_hash in source_hashes.items():
        cur_hash = file_sha256_safe(src_path)
        if cur_hash is None:
            reasons.append(f"MISSING_SOURCE_FILE:{src_path}")
            continue
        if not expected_hash or cur_hash != expected_hash:
            reasons.append(f"SOURCE_HASH_MISMATCH:{src_path}")
        else:
            verified_sources += 1

    gate_result = "PASS" if len(reasons) == 0 else "FAIL"
    verify_status = (
        "MAINTENANCE_PACKAGE_SNAPSHOT_VERIFIED_HIGH_ASSURANCE"
        if gate_result == "PASS"
        else "MAINTENANCE_PACKAGE_SNAPSHOT_VERIFY_FAILED"
    )
    verify_proof = sho556_digest(
        f"MAINT_PKG_SNAP_VERIFY:{gate_result}:{verify_status}:{verified_sources}/{len(source_hashes)}:{snap_digest}:{now_str}"
    )

    short_guide = {
        "run_command": "python3 apex_node_core_sho556_maintenance_package_snapshot_verifier_v1_161.py",
        "check_result": "Look for Gate Result : PASS and apex_node_maintenance_package_snapshot_verify_v1_161.json",
        "on_fail": "Check reasons list, re-run v1.160 snapshot exporter or fix changed source report, then re-run v1.161.",
    }

    report = {
        "verified_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "snapshot_source": SNAPSHOT_FILE,
        "gate_result": gate_result,
        "status": verify_status,
        "sources_verified": f"{verified_sources}/{len(source_hashes)}",
        "reason_count": len(reasons),
        "reasons": reasons,
        "short_guide": short_guide,
        "sho556_maintenance_package_snapshot_verify_proof": verify_proof,
    }

    with open(SNAPSHOT_VERIFY_FILE, "w", encoding="utf-8") as vf:
        json.dump(report, vf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 MAINTENANCE PACKAGE SNAPSHOT VERIFIER ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Gate Result     : {green_text(gate_result) if gate_result == 'PASS' else red_text(gate_result)}")
    print(f"  Verify Status   : {green_text(verify_status) if gate_result == 'PASS' else red_text(verify_status)}")
    print(f"  Sources OK      : {verified_sources}/{len(source_hashes)}")
    print(f"  Reasons Count   : {len(reasons)}")
    print(f"  Report Saved    : {SNAPSHOT_VERIFY_FILE}")
    print("=" * 78)

    if gate_result == "FAIL":
        err = f"[ERROR] Maintenance package snapshot verification failed -> {reasons}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log(
            "INFO",
            f"Maintenance package snapshot verified ({verified_sources}/{len(source_hashes)} sources intact) -> {SNAPSHOT_VERIFY_FILE}",
        )


if __name__ == "__main__":
    verify_package_snapshot()
