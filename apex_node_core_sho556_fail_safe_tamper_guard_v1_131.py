import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.131.0-sho556-fail-safe-tamper-guard"
LOG_FILE = "apex_node_core.log"
MASTER_VERIFY_FILE = "apex_node_cross_chain_master_verify_v1_130.json"
GUARD_REPORT_FILE = "apex_node_fail_safe_tamper_guard_v1_131.json"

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


def file_sha512(path):
    if not os.path.isfile(path):
        return ""
    h = hashlib.sha512()
    with open(path, "rb") as f:
        while True:
            chunk = f.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def run_fail_safe_tamper_guard():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    master = load_json_safe(MASTER_VERIFY_FILE)
    if master is None:
        err = f"[ERROR] Cross-chain master verification '{MASTER_VERIFY_FILE}' missing or invalid. Run v1.130 first."
        print(red_text(err))
        write_log("ERROR", err)
        return

    master_ok = master.get("status") == "CROSS_CHAIN_MASTER_VERIFIED_HIGH_ASSURANCE"
    layers = master.get("layers", {}) if isinstance(master.get("layers"), dict) else {}

    tracked_files = [
        MASTER_VERIFY_FILE,
        "apex_node_continuity_baseline_v1_110.json",
        "apex_node_continuity_baseline_seal_v1_118.json",
        "apex_node_continuity_baseline_anchor_v1_120.json",
        "apex_node_continuity_baseline_anchor_ledger_v1_122.json",
        "apex_node_continuity_baseline_anchor_pulse_v1_124.json",
        "apex_node_continuity_baseline_anchor_report_v1_126.json",
        "apex_node_continuity_baseline_anchor_seal_v1_128.json",
    ]
    for info in layers.values():
        if isinstance(info, dict) and isinstance(info.get("file"), str):
            if info["file"] not in tracked_files:
                tracked_files.append(info["file"])

    fingerprints = {}
    missing_or_corrupt = []
    for path in tracked_files:
        exists = os.path.isfile(path)
        parsed = load_json_safe(path) if exists else None
        digest = file_sha512(path) if exists else ""
        size_bytes = os.path.getsize(path) if exists else 0
        ok = bool(exists and parsed is not None and len(digest) == 128)
        fingerprints[path] = {
            "exists": exists,
            "json_valid": parsed is not None,
            "size_bytes": size_bytes,
            "sha512": digest,
        }
        if not ok:
            missing_or_corrupt.append(path)

    guard_ok = master_ok and (len(missing_or_corrupt) == 0)
    guard_status = (
        "FAIL_SAFE_TAMPER_GUARD_ARMED_HIGH_ASSURANCE"
        if guard_ok
        else "FAIL_SAFE_TAMPER_GUARD_TRIPPED_ISOLATE"
    )
    action_policy = "ALLOW_PROGRESSION" if guard_ok else "HALT_AND_ISOLATE_ON_TAMPER"
    master_head = str(master.get("master_verified_chain_head", ""))
    guard_digest = sho556_digest(
        f"TAMPER_GUARD:{guard_status}:{action_policy}:{master_head}:{sorted(fingerprints.keys())}:{now_str}"
    )

    report = {
        "guarded_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "guard_status": guard_status,
        "action_policy": action_policy,
        "master_verified": master_ok,
        "tracked_files_count": len(tracked_files),
        "missing_or_corrupt_files": missing_or_corrupt,
        "master_verified_chain_head": master_head,
        "fingerprints": fingerprints,
        "sho556_fail_safe_tamper_guard_digest": guard_digest,
    }

    with open(GUARD_REPORT_FILE, "w", encoding="utf-8") as gf:
        json.dump(report, gf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 FAIL-SAFE TAMPER GUARD ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Guard Status    : {green_text(guard_status) if guard_ok else red_text(guard_status)}")
    print(f"  Action Policy   : {action_policy}")
    print(f"  Tracked Files   : {len(tracked_files) - len(missing_or_corrupt)}/{len(tracked_files)} intact")
    print(f"  SHO-556 Digest  : {guard_digest[:44]}...")
    print(f"  Report Saved    : {GUARD_REPORT_FILE}")
    print("=" * 78)

    if not guard_ok:
        err = f"[ERROR] Fail-safe tamper guard tripped; master_ok={master_ok}, bad_files={missing_or_corrupt}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log("INFO", f"Fail-safe tamper guard armed ({len(tracked_files)} files fingerprinted) -> {GUARD_REPORT_FILE}")


if __name__ == "__main__":
    run_fail_safe_tamper_guard()
