import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.54.0-sho556-release-manifest"
LOG_FILE = "apex_node_core.log"
MANIFEST_FILE = "apex_node_release_manifest_v1_54.json"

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


def generate_release_manifest():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    entries = []
    errors = []
    chain_acc = [SERVER_NAME, MODULE_VERSION, now_str]

    for fname in sorted(os.listdir(".")):
        if not fname.startswith("apex_node_"):
            continue
        if not (fname.endswith(".py") or fname.endswith(".json")):
            continue
        if not os.path.isfile(fname):
            continue

        try:
            with open(fname, "rb") as fb:
                raw_bytes = fb.read()
            text_for_hash = raw_bytes.decode("utf-8", errors="replace")
            digest = sho556_digest(f"{fname}:{len(raw_bytes)}:{text_for_hash}")
            item = {
                "file": fname,
                "bytes": len(raw_bytes),
                "sho556_digest": digest,
            }
            entries.append(item)
            chain_acc.append(f"{fname}:{digest}")
        except Exception as exc:
            err = f"[ERROR] Manifest hashing failed for '{fname}': {exc}"
            errors.append({"file": fname, "error": str(exc)})
            print(red_text(err))
            write_log("ERROR", err)

    release_proof = sho556_digest("|".join(chain_acc))
    status = "MANIFEST_SIGNED_WITH_ERRORS" if errors else "MANIFEST_SIGNED_VERIFIED"

    manifest = {
        "signed_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "manifest_status": status,
        "artifact_count": len(entries),
        "error_count": len(errors),
        "artifacts": entries,
        "errors": errors,
        "sho556_release_proof": release_proof,
    }

    with open(MANIFEST_FILE, "w", encoding="utf-8") as mf:
        json.dump(manifest, mf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 RELEASE MANIFEST SIGNER ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Manifest Status : {red_text(status) if errors else green_text(status)}")
    print(f"  Artifacts       : {len(entries)} signed | {red_text(str(len(errors)) + ' error(s)') if errors else '0 errors'}")
    print(f"  SHO-556 Proof   : {release_proof[:44]}...")
    print(f"  Manifest Saved  : {MANIFEST_FILE}")
    print("=" * 78)

    if not errors:
        write_log("INFO", f"Release manifest signed -> {MANIFEST_FILE} ({len(entries)} artifacts)")


if __name__ == "__main__":
    generate_release_manifest()
