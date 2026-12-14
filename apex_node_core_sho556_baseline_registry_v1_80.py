import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.80.0-sho556-baseline-registry"
LOG_FILE = "apex_node_core.log"
REGISTRY_FILE = "apex_node_baseline_registry_v1_80.json"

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


def register_baseline():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    baseline_files = [
        "apex_node_release_bundle_v1_65.json",
        "apex_node_release_seal_v1_67.json",
        "apex_node_snapshot_v1_70.json",
        "apex_node_audit_chain_v1_73.json",
        "apex_node_release_manifest_v1_75.json",
        "apex_node_release_handover_v1_77.json",
        "apex_node_maintenance_sentinel_v1_79.json",
    ]

    entries = {}
    missing = []
    errors = []
    chain = [SERVER_NAME, MODULE_VERSION, now_str]

    for path in baseline_files:
        if not os.path.isfile(path):
            missing.append(path)
            continue
        try:
            with open(path, "r", encoding="utf-8") as bf:
                parsed = json.load(bf)
            canonical = json.dumps(parsed, sort_keys=True, ensure_ascii=False)
            dig = sho556_digest(f"{path}:{canonical}")
            entries[path] = {
                "size_bytes": os.path.getsize(path),
                "sho556_digest": dig,
            }
            chain.append(f"{path}:{dig}")
        except Exception as exc:
            err = f"[ERROR] Baseline read failed for '{path}': {exc}"
            errors.append({"file": path, "error": str(exc)})
            print(red_text(err))
            write_log("ERROR", err)

    registry_digest = sho556_digest("|".join(chain))
    has_alert = bool(missing or errors)
    status = "BASELINE_REGISTERED_WITH_ALERTS" if has_alert else "BASELINE_REGISTERED_HIGH_ASSURANCE"

    registry_doc = {
        "registered_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "registry_status": status,
        "registered_count": f"{len(entries)}/{len(baseline_files)}",
        "missing_files": missing,
        "errors": errors,
        "baseline_artifacts": entries,
        "sho556_baseline_registry_digest": registry_digest,
    }

    with open(REGISTRY_FILE, "w", encoding="utf-8") as rf:
        json.dump(registry_doc, rf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 STABLE BASELINE REGISTRY ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Registry Status : {red_text(status) if has_alert else green_text(status)}")
    print(f"  Artifacts       : {len(entries)}/{len(baseline_files)} registered")
    print(f"  SHO-556 Digest  : {registry_digest[:44]}...")
    print(f"  Registry Saved  : {REGISTRY_FILE}")
    print("=" * 78)

    if has_alert:
        warn = f"[WARN] Baseline registry incomplete: missing={missing}, errors={len(errors)}"
        print(red_text(warn))
        write_log("WARN", warn)
    else:
        write_log("INFO", f"Baseline registered -> {REGISTRY_FILE} ({len(entries)}/{len(baseline_files)} artifacts)")


if __name__ == "__main__":
    register_baseline()
