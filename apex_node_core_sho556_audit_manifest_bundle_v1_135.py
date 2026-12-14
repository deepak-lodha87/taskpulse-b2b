import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.135.0-sho556-audit-manifest-bundle"
LOG_FILE = "apex_node_core.log"
RECOVERY_VERIFY_FILE = "apex_node_snapshot_recovery_guard_verify_v1_134.json"
MANIFEST_FILE = "apex_node_audit_manifest_bundle_v1_135.json"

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


def build_audit_manifest_bundle():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    rv = load_json_safe(RECOVERY_VERIFY_FILE)
    if rv is None:
        err = f"[ERROR] Snapshot recovery guard verification '{RECOVERY_VERIFY_FILE}' missing or invalid. Run v1.134 first."
        print(red_text(err))
        write_log("ERROR", err)
        return

    rec_ok = rv.get("status") == "SNAPSHOT_RECOVERY_GUARD_VERIFIED_HIGH_ASSURANCE"
    master_head = str(rv.get("verified_chain_head", ""))

    bundle_files = [
        "apex_node_continuity_baseline_v1_110.json",
        "apex_node_continuity_baseline_verify_v1_111.json",
        "apex_node_continuity_baseline_ledger_v1_112.json",
        "apex_node_continuity_baseline_ledger_verify_v1_113.json",
        "apex_node_continuity_baseline_pulse_v1_114.json",
        "apex_node_continuity_baseline_pulse_verify_v1_115.json",
        "apex_node_continuity_baseline_report_v1_116.json",
        "apex_node_continuity_baseline_report_verify_v1_117.json",
        "apex_node_continuity_baseline_seal_v1_118.json",
        "apex_node_continuity_baseline_seal_verify_v1_119.json",
        "apex_node_continuity_baseline_anchor_v1_120.json",
        "apex_node_continuity_baseline_anchor_verify_v1_121.json",
        "apex_node_continuity_baseline_anchor_ledger_v1_122.json",
        "apex_node_continuity_baseline_anchor_ledger_verify_v1_123.json",
        "apex_node_continuity_baseline_anchor_pulse_v1_124.json",
        "apex_node_continuity_baseline_anchor_pulse_verify_v1_125.json",
        "apex_node_continuity_baseline_anchor_report_v1_126.json",
        "apex_node_continuity_baseline_anchor_report_verify_v1_127.json",
        "apex_node_continuity_baseline_anchor_seal_v1_128.json",
        "apex_node_continuity_baseline_anchor_seal_verify_v1_129.json",
        "apex_node_cross_chain_master_verify_v1_130.json",
        "apex_node_fail_safe_tamper_guard_v1_131.json",
        "apex_node_fail_safe_tamper_guard_verify_v1_132.json",
        "apex_node_snapshot_recovery_guard_v1_133.json",
        "apex_node_snapshot_recovery_guard_verify_v1_134.json",
    ]

    entries = {}
    missing_files = []
    manifest_chain = [SERVER_NAME, MODULE_VERSION, master_head, now_str]

    for path in bundle_files:
        exists = os.path.isfile(path)
        parsed = load_json_safe(path) if exists else None
        digest = file_sha512(path) if exists else ""
        size_bytes = os.path.getsize(path) if exists else 0
        valid = bool(exists and parsed is not None and len(digest) == 128)
        entries[path] = {
            "exists": exists,
            "json_valid": parsed is not None,
            "size_bytes": size_bytes,
            "sha512": digest,
        }
        manifest_chain.append(f"{path}:{valid}:{size_bytes}:{digest}")
        if not valid:
            missing_files.append(path)

    bundle_ok = rec_ok and (len(missing_files) == 0)
    bundle_status = (
        "AUDIT_MANIFEST_BUNDLE_SEALED_HIGH_ASSURANCE"
        if bundle_ok
        else "AUDIT_MANIFEST_BUNDLE_INCOMPLETE_ALERT"
    )
    bundle_digest = sho556_digest("|".join(manifest_chain))

    manifest_doc = {
        "bundled_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "bundle_status": bundle_status,
        "recovery_guard_verified": rec_ok,
        "total_artifacts": len(bundle_files),
        "valid_artifacts": len(bundle_files) - len(missing_files),
        "missing_or_invalid_artifacts": missing_files,
        "verified_chain_head": master_head,
        "artifacts": entries,
        "sho556_audit_manifest_bundle_digest": bundle_digest,
    }

    with open(MANIFEST_FILE, "w", encoding="utf-8") as mf:
        json.dump(manifest_doc, mf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 AUDIT MANIFEST BUNDLE ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Bundle Status   : {green_text(bundle_status) if bundle_ok else red_text(bundle_status)}")
    print(f"  Artifacts OK    : {len(bundle_files) - len(missing_files)}/{len(bundle_files)}")
    print(f"  SHO-556 Digest  : {bundle_digest[:44]}...")
    print(f"  Manifest Saved  : {MANIFEST_FILE}")
    print("=" * 78)

    if not bundle_ok:
        err = f"[ERROR] Audit manifest bundle incomplete; rec_ok={rec_ok}, bad={missing_files}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log("INFO", f"Audit manifest bundle created ({len(bundle_files)}/{len(bundle_files)} artifacts) -> {MANIFEST_FILE}")


if __name__ == "__main__":
    build_audit_manifest_bundle()
