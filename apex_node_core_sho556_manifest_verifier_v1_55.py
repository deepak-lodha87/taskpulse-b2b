import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.55.0-sho556-manifest-verifier"
LOG_FILE = "apex_node_core.log"
MANIFEST_FILE = "apex_node_release_manifest_v1_54.json"
VERIFY_OUT_FILE = "apex_node_manifest_verify_v1_55.json"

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


def verify_release_manifest():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    if not os.path.isfile(MANIFEST_FILE):
        err = f"[ERROR] Release manifest '{MANIFEST_FILE}' not found. Run v1.54 first."
        print(red_text(err))
        write_log("ERROR", err)
        return

    try:
        with open(MANIFEST_FILE, "r", encoding="utf-8") as mf:
            manifest = json.load(mf)
    except Exception as exc:
        err = f"[ERROR] Cannot read manifest '{MANIFEST_FILE}': {exc}"
        print(red_text(err))
        write_log("ERROR", err)
        return

    artifacts = manifest.get("artifacts", []) if isinstance(manifest, dict) else []
    if not isinstance(artifacts, list) or not artifacts:
        err = "[ERROR] Release manifest contains no signed artifacts."
        print(red_text(err))
        write_log("ERROR", err)
        return

    verified = []
    failed = []

    for item in artifacts:
        if not isinstance(item, dict):
            continue
        fname = item.get("file")
        expected = item.get("sho556_digest")
        if not fname or not os.path.isfile(fname):
            failed.append({"file": fname, "reason": "FILE_MISSING"})
            continue
        try:
            with open(fname, "rb") as fb:
                raw_bytes = fb.read()
            text_for_hash = raw_bytes.decode("utf-8", errors="replace")
            current = sho556_digest(f"{fname}:{len(raw_bytes)}:{text_for_hash}")
            if current == expected:
                verified.append(fname)
            else:
                failed.append({"file": fname, "reason": "DIGEST_MISMATCH"})
        except Exception as exc:
            failed.append({"file": fname, "reason": f"READ_ERROR: {exc}"})

    has_fail = len(failed) > 0
    status = "MANIFEST_DRIFT_DETECTED" if has_fail else "RELEASE_ARTIFACTS_VERIFIED"
    proof = sho556_digest(f"MANIFEST_VERIFY:{status}:ok={len(verified)}:fail={len(failed)}:{now_str}")

    report = {
        "verified_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "manifest_source": MANIFEST_FILE,
        "status": status,
        "verified_count": len(verified),
        "failed_count": len(failed),
        "verified_files": verified,
        "failed_files": failed,
        "sho556_manifest_verify_proof": proof,
    }

    with open(VERIFY_OUT_FILE, "w", encoding="utf-8") as vf:
        json.dump(report, vf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 RELEASE MANIFEST VERIFIER ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Verify Status   : {red_text(status) if has_fail else green_text(status)}")
    print(f"  Artifacts       : {len(verified)} verified | {red_text(str(len(failed)) + ' failed') if has_fail else '0 failed'}")
    print(f"  SHO-556 Proof   : {proof[:44]}...")
    print(f"  Report Saved    : {VERIFY_OUT_FILE}")
    print("=" * 78)

    for entry in failed:
        err = f"[ERROR] Release artifact check failed for '{entry['file']}' -> {entry['reason']}"
        print(red_text(err))
        write_log("ERROR", err)

    if not has_fail:
        write_log("INFO", f"All {len(verified)} release artifacts verified against {MANIFEST_FILE}.")


if __name__ == "__main__":
    verify_release_manifest()
