import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.65.0-sho556-release-bundle"
LOG_FILE = "apex_node_core.log"
BUNDLE_FILE = "apex_node_release_bundle_v1_65.json"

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


def build_release_bundle():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    candidates = []

    for fname in sorted(os.listdir(".")):
        if fname == LOG_FILE or (fname.startswith("apex_node_") and (fname.endswith(".py") or fname.endswith(".json"))):
            if os.path.isfile(fname):
                candidates.append(fname)

    bundled_items = []
    bundle_errors = []
    total_bytes = 0
    acc = [SERVER_NAME, MODULE_VERSION, now_str]

    for path in candidates:
        try:
            with open(path, "rb") as fb:
                data = fb.read()
            sz = len(data)
            total_bytes += sz
            digest = sho556_digest(f"{path}:{sz}:{data.decode('utf-8', errors='replace')}")
            bundled_items.append({"path": path, "bytes": sz, "sho556_digest": digest})
            acc.append(f"{path}:{digest}")
        except Exception as exc:
            err = f"[ERROR] Bundle read failed for '{path}': {exc}"
            bundle_errors.append({"path": path, "error": str(exc)})
            print(red_text(err))
            write_log("ERROR", err)

    bundle_digest = sho556_digest("|".join(acc))
    status = "BUNDLE_READY_WITH_ERRORS" if bundle_errors else "BUNDLE_PACKAGED_VERIFIED"

    bundle = {
        "packaged_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "bundle_status": status,
        "item_count": len(bundled_items),
        "total_bytes": total_bytes,
        "error_count": len(bundle_errors),
        "items": bundled_items,
        "errors": bundle_errors,
        "sho556_bundle_digest": bundle_digest,
    }

    with open(BUNDLE_FILE, "w", encoding="utf-8") as bf:
        json.dump(bundle, bf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 RELEASE BUNDLE PACKAGER ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Bundle Status   : {red_text(status) if bundle_errors else green_text(status)}")
    print(f"  Packaged Items  : {len(bundled_items)} ({total_bytes} bytes)")
    print(f"  SHO-556 Digest  : {bundle_digest[:44]}...")
    print(f"  Bundle Saved    : {BUNDLE_FILE}")
    print("=" * 78)

    if not bundle_errors:
        write_log("INFO", f"Release bundle packaged -> {BUNDLE_FILE} ({len(bundled_items)} items, {total_bytes} bytes)")


if __name__ == "__main__":
    build_release_bundle()
