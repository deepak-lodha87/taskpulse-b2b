import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.155.0-sho556-maintenance-release-verifier"
LOG_FILE = "apex_node_core.log"
RELEASE_FILE = "apex_node_maintenance_release_v1_154.json"
RELEASE_VERIFY_FILE = "apex_node_maintenance_release_verify_v1_155.json"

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


def file_sha256(path):
    if not os.path.isfile(path):
        return None
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while True:
            chunk = f.read(65536)
            if not chunk:
                break
            h.update(chunk)
    return h.hexdigest()


def is_valid_hex_digest(val):
    return isinstance(val, str) and len(val) >= 32 and all(c in "0123456789abcdef" for c in val)


def verify_maintenance_release():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    rel = load_json_safe(RELEASE_FILE)
    if rel is None:
        err = (
            f"[ERROR] Maintenance release record '{RELEASE_FILE}' missing or invalid. "
            f"Run v1.154 first."
        )
        print(red_text(err))
        write_log("ERROR", err)
        return

    release_tag = str(rel.get("release_tag", ""))
    rel_status = str(rel.get("status", ""))
    chain_head = str(rel.get("verified_chain_head", ""))
    rel_digest = str(rel.get("sho556_maintenance_release_digest", ""))
    anchored = rel.get("anchored_artifacts", {}) if isinstance(rel.get("anchored_artifacts"), dict) else {}

    issues = []
    if not release_tag:
        issues.append("MISSING_RELEASE_TAG")
    if rel_status != "MAINTENANCE_RELEASE_TAGGED_HIGH_ASSURANCE":
        issues.append(f"RELEASE_NOT_HIGH_ASSURANCE({rel_status or 'UNKNOWN'})")
    if not is_valid_hex_digest(chain_head):
        issues.append("INVALID_VERIFIED_CHAIN_HEAD")
    if not is_valid_hex_digest(rel_digest):
        issues.append("INVALID_RELEASE_DIGEST")
    if len(anchored) == 0:
        issues.append("NO_ANCHORED_ARTIFACTS_FOUND")

    verified_count = 0
    for path, expected_hash in anchored.items():
        cur_hash = file_sha256(path)
        if cur_hash is None:
            issues.append(f"MISSING_ANCHORED_FILE:{path}")
            continue
        if cur_hash != expected_hash:
            issues.append(f"ANCHORED_HASH_MISMATCH:{path}")
        else:
            verified_count += 1

    has_alert = len(issues) > 0
    verify_status = (
        "MAINTENANCE_RELEASE_VERIFICATION_FAILED"
        if has_alert
        else "MAINTENANCE_RELEASE_VERIFIED_HIGH_ASSURANCE"
    )
    verify_proof = sho556_digest(
        f"MAINT_REL_VERIFY:{release_tag}:{verify_status}:{chain_head}:{verified_count}/{len(anchored)}:{rel_digest}:{now_str}"
    )

    report = {
        "verified_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "release_tag": release_tag,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "release_source": RELEASE_FILE,
        "status": verify_status,
        "artifacts_verified": f"{verified_count}/{len(anchored)}",
        "issue_count": len(issues),
        "issues": issues,
        "verified_chain_head": chain_head,
        "sho556_maintenance_release_verify_proof": verify_proof,
    }

    with open(RELEASE_VERIFY_FILE, "w", encoding="utf-8") as rf:
        json.dump(report, rf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 MAINTENANCE RELEASE VERIFIER ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Release Tag      : {release_tag or 'N/A'}")
    print(f"  Verify Status    : {red_text(verify_status) if has_alert else green_text(verify_status)}")
    print(f"  Artifacts OK     : {verified_count}/{len(anchored)}")
    print(f"  SHO-556 Proof    : {verify_proof[:44]}...")
    print(f"  Report Saved     : {RELEASE_VERIFY_FILE}")
    print("=" * 78)

    if has_alert:
        err = f"[ERROR] Maintenance release verification failed -> {issues}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log(
            "INFO",
            f"Maintenance release verified ({release_tag}, {verified_count}/{len(anchored)} artifacts intact) -> {RELEASE_VERIFY_FILE}",
        )


if __name__ == "__main__":
    verify_maintenance_release()
