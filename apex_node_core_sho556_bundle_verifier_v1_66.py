import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.66.0-sho556-bundle-verifier"
LOG_FILE = "apex_node_core.log"
BUNDLE_FILE = "apex_node_release_bundle_v1_65.json"
BUNDLE_VERIFY_FILE = "apex_node_bundle_verify_v1_66.json"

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


def verify_release_bundle():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    if not os.path.isfile(BUNDLE_FILE):
        err = f"[ERROR] Release bundle '{BUNDLE_FILE}' not found. Run v1.65 first."
        print(red_text(err))
        write_log("ERROR", err)
        return

    try:
        with open(BUNDLE_FILE, "r", encoding="utf-8") as bf:
            bundle = json.load(bf)
    except Exception as exc:
        err = f"[ERROR] Cannot read bundle '{BUNDLE_FILE}': {exc}"
        print(red_text(err))
        write_log("ERROR", err)
        return

    items = bundle.get("items", []) if isinstance(bundle, dict) else []
    if not isinstance(items, list) or not items:
        err = "[ERROR] Release bundle has no packaged items."
        print(red_text(err))
        write_log("ERROR", err)
        return

    verified = []
    mismatches = []

    for entry in items:
        if not isinstance(entry, dict):
            continue
        path = entry.get("path")
        expected_digest = entry.get("sho556_digest")
        if not path or not os.path.isfile(path):
            mismatches.append({"path": path, "reason": "MISSING_FILE"})
            continue
        try:
            with open(path, "rb") as fb:
                raw = fb.read()
            cur_digest = sho556_digest(f"{path}:{len(raw)}:{raw.decode('utf-8', errors='replace')}")
            if cur_digest == expected_digest:
                verified.append(path)
            else:
                mismatches.append({"path": path, "reason": "SHO556_DIGEST_MISMATCH"})
        except Exception as exc:
            mismatches.append({"path": path, "reason": f"READ_ERROR: {exc}"})

    has_mismatch = len(mismatches) > 0
    status = "BUNDLE_INTEGRITY_FAILED" if has_mismatch else "BUNDLE_VERIFIED_HIGH_ASSURANCE"
    proof = sho556_digest(f"BUNDLE_VERIFY:{status}:ok={len(verified)}:bad={len(mismatches)}:{now_str}")

    report = {
        "verified_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "bundle_source": BUNDLE_FILE,
        "status": status,
        "verified_count": len(verified),
        "mismatch_count": len(mismatches),
        "verified_items": verified,
        "mismatches": mismatches,
        "sho556_bundle_verify_proof": proof,
    }

    with open(BUNDLE_VERIFY_FILE, "w", encoding="utf-8") as vf:
        json.dump(report, vf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 RELEASE BUNDLE VERIFIER ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Verify Status   : {red_text(status) if has_mismatch else green_text(status)}")
    print(f"  Items Checked   : {len(verified)} verified | {red_text(str(len(mismatches)) + ' mismatch(es)') if has_mismatch else '0 mismatches'}")
    print(f"  SHO-556 Proof   : {proof[:44]}...")
    print(f"  Report Saved    : {BUNDLE_VERIFY_FILE}")
    print("=" * 78)

    for mm in mismatches:
        err = f"[ERROR] Bundle verification failed for '{mm['path']}' -> {mm['reason']}"
        print(red_text(err))
        write_log("ERROR", err)

    if not has_mismatch:
        write_log("INFO", f"Release bundle verified -> {BUNDLE_VERIFY_FILE} ({len(verified)} items intact)")


if __name__ == "__main__":
    verify_release_bundle()
