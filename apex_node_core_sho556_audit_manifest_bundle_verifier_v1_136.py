import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.136.0-sho556-audit-manifest-bundle-verifier"
LOG_FILE = "apex_node_core.log"
MANIFEST_FILE = "apex_node_audit_manifest_bundle_v1_135.json"
MANIFEST_VERIFY_FILE = "apex_node_audit_manifest_bundle_verify_v1_136.json"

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


def is_valid_hex_digest(val):
    return isinstance(val, str) and len(val) >= 32 and all(c in "0123456789abcdef" for c in val)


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


def verify_audit_manifest_bundle():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    manifest = load_json_safe(MANIFEST_FILE)
    if manifest is None:
        err = f"[ERROR] Audit manifest bundle '{MANIFEST_FILE}' missing or invalid. Run v1.135 first."
        print(red_text(err))
        write_log("ERROR", err)
        return

    rec_status = str(manifest.get("bundle_status", ""))
    rec_head = str(manifest.get("verified_chain_head", ""))
    rec_digest = str(manifest.get("sho556_audit_manifest_bundle_digest", ""))
    artifacts = manifest.get("artifacts", {}) if isinstance(manifest.get("artifacts"), dict) else {}

    issues = []
    if rec_status != "AUDIT_MANIFEST_BUNDLE_SEALED_HIGH_ASSURANCE":
        issues.append(f"BUNDLE_NOT_SEALED({rec_status})")
    if not is_valid_hex_digest(rec_head):
        issues.append("INVALID_VERIFIED_CHAIN_HEAD")
    if not is_valid_hex_digest(rec_digest):
        issues.append("INVALID_BUNDLE_DIGEST_FORMAT")
    if len(artifacts) == 0:
        issues.append("EMPTY_ARTIFACTS_MAP")

    verified_count = 0
    for path, meta in artifacts.items():
        if not isinstance(meta, dict):
            issues.append(f"INVALID_ARTIFACT_META:{path}")
            continue
        expected_sha = str(meta.get("sha512", ""))
        expected_size = meta.get("size_bytes")
        exists = os.path.isfile(path)
        actual_sha = file_sha512(path) if exists else ""
        actual_size = os.path.getsize(path) if exists else -1

        if (
            not exists
            or not is_valid_hex_digest(expected_sha)
            or actual_size != expected_size
            or actual_sha != expected_sha
        ):
            issues.append(f"ARTIFACT_HASH_OR_SIZE_MISMATCH:{path}")
        else:
            verified_count += 1

    has_alert = len(issues) > 0
    status = (
        "AUDIT_MANIFEST_BUNDLE_VERIFICATION_FAILED"
        if has_alert
        else "AUDIT_MANIFEST_BUNDLE_VERIFIED_HIGH_ASSURANCE"
    )
    verify_proof = sho556_digest(
        f"MANIFEST_VERIFY:{status}:{rec_head}:{verified_count}/{len(artifacts)}:{rec_digest}:{now_str}"
    )

    report = {
        "verified_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "manifest_source": MANIFEST_FILE,
        "status": status,
        "artifacts_verified": f"{verified_count}/{len(artifacts)}",
        "issue_count": len(issues),
        "issues": issues,
        "verified_chain_head": rec_head,
        "sho556_audit_manifest_bundle_verify_proof": verify_proof,
    }

    with open(MANIFEST_VERIFY_FILE, "w", encoding="utf-8") as vf:
        json.dump(report, vf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 AUDIT MANIFEST BUNDLE VERIFIER ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Verify Status   : {red_text(status) if has_alert else green_text(status)}")
    print(f"  Artifacts OK    : {verified_count}/{len(artifacts)}")
    print(f"  SHO-556 Proof   : {verify_proof[:44]}...")
    print(f"  Report Saved    : {MANIFEST_VERIFY_FILE}")
    print("=" * 78)

    if has_alert:
        err = f"[ERROR] Audit manifest bundle verification failed -> {issues}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log("INFO", f"Audit manifest bundle verified ({verified_count}/{len(artifacts)} artifacts intact) -> {MANIFEST_VERIFY_FILE}")


if __name__ == "__main__":
    verify_audit_manifest_bundle()
