import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.82.0-sho556-archive-pack"
LOG_FILE = "apex_node_core.log"
PACK_FILE = "apex_node_archive_pack_v1_82.json"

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


def build_archive_pack():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    pack_sources = [
        "apex_node_audit_chain_v1_73.json",
        "apex_node_audit_chain_verify_v1_74.json",
        "apex_node_release_manifest_v1_75.json",
        "apex_node_manifest_verify_v1_76.json",
        "apex_node_release_handover_v1_77.json",
        "apex_node_handover_verify_v1_78.json",
        "apex_node_maintenance_sentinel_v1_79.json",
        "apex_node_baseline_registry_v1_80.json",
        "apex_node_baseline_verify_v1_81.json",
    ]

    packed = {}
    missing = []
    errors = []
    chain = [SERVER_NAME, MODULE_VERSION, now_str]

    for path in pack_sources:
        if not os.path.isfile(path):
            missing.append(path)
            continue
        try:
            with open(path, "r", encoding="utf-8") as pf:
                data = json.load(pf)
            canonical = json.dumps(data, sort_keys=True, ensure_ascii=False)
            dig = sho556_digest(f"{path}:{canonical}")
            packed[path] = {
                "sho556_digest": dig,
                "payload": data,
            }
            chain.append(f"{path}:{dig}")
        except Exception as exc:
            err = f"[ERROR] Archive pack read failed for '{path}': {exc}"
            errors.append({"file": path, "error": str(exc)})
            print(red_text(err))
            write_log("ERROR", err)

    pack_digest = sho556_digest("|".join(chain))
    has_alert = bool(missing or errors)
    pack_status = "ARCHIVE_PACK_INCOMPLETE_ALERTS" if has_alert else "ARCHIVE_PACK_SEALED_HIGH_ASSURANCE"

    pack_doc = {
        "packed_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "pack_status": pack_status,
        "packed_count": f"{len(packed)}/{len(pack_sources)}",
        "missing_files": missing,
        "errors": errors,
        "artifacts": packed,
        "sho556_archive_pack_digest": pack_digest,
    }

    with open(PACK_FILE, "w", encoding="utf-8") as out:
        json.dump(pack_doc, out, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 ARCHIVE PACK ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Pack Status     : {red_text(pack_status) if has_alert else green_text(pack_status)}")
    print(f"  Artifacts       : {len(packed)}/{len(pack_sources)} packed")
    print(f"  SHO-556 Digest  : {pack_digest[:44]}...")
    print(f"  Pack Saved      : {PACK_FILE}")
    print("=" * 78)

    if has_alert:
        warn = f"[WARN] Archive pack incomplete: missing={missing}, errors={len(errors)}"
        print(red_text(warn))
        write_log("WARN", warn)
    else:
        write_log("INFO", f"Archive pack sealed -> {PACK_FILE} ({len(packed)}/{len(pack_sources)} artifacts)")


if __name__ == "__main__":
    build_archive_pack()
