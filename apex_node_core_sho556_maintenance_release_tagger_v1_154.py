import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.154.0-sho556-maintenance-release-tagger"
LOG_FILE = "apex_node_core.log"
RELEASE_TAG = "APEX-MAINT-STABLE-v1.154-SHO556"
RELEASE_FILE = "apex_node_maintenance_release_v1_154.json"

REQUIRED_FILES = {
    "cycle_verify_v147": "apex_node_maintenance_cycle_verify_v1_147.json",
    "ledger_summary_verify_v151": "apex_node_maintenance_ledger_summary_verify_v1_151.json",
    "bundle_archive_v152": "apex_node_maintenance_bundle_v1_152.json",
    "bundle_verify_v153": "apex_node_maintenance_bundle_verify_v1_153.json",
}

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


def tag_maintenance_release():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    loaded = {}
    artifacts = {}
    issues = []
    chain_heads = set()

    for key, path in REQUIRED_FILES.items():
        doc = load_json_safe(path)
        fhash = file_sha256(path)
        if doc is None or fhash is None:
            issues.append(f"MISSING_OR_INVALID_FILE:{path}")
            continue
        loaded[key] = doc
        artifacts[path] = fhash
        head = str(doc.get("verified_chain_head", ""))
        if head:
            chain_heads.add(head)

    expected_statuses = {
        "cycle_verify_v147": "MAINTENANCE_CYCLE_VERIFIED_HIGH_ASSURANCE",
        "ledger_summary_verify_v151": "MAINTENANCE_LEDGER_SUMMARY_VERIFIED_HIGH_ASSURANCE",
        "bundle_archive_v152": "MAINTENANCE_BUNDLE_ARCHIVED_HIGH_ASSURANCE",
        "bundle_verify_v153": "MAINTENANCE_BUNDLE_VERIFIED_HIGH_ASSURANCE",
    }

    for key, req_st in expected_statuses.items():
        if key in loaded:
            cur_st = str(loaded[key].get("status", ""))
            if cur_st != req_st:
                issues.append(f"STATUS_MISMATCH:{key}={cur_st}")

    if len(chain_heads) == 0:
        issues.append("MISSING_VERIFIED_CHAIN_HEAD")
        resolved_head = ""
    elif len(chain_heads) > 1:
        issues.append("CHAIN_HEAD_DIVERGENCE")
        resolved_head = sorted(chain_heads)[0]
    else:
        resolved_head = next(iter(chain_heads))

    has_alert = len(issues) > 0
    release_status = (
        "MAINTENANCE_RELEASE_TAG_REJECTED"
        if has_alert
        else "MAINTENANCE_RELEASE_TAGGED_HIGH_ASSURANCE"
    )
    release_digest = sho556_digest(
        f"MAINT_RELEASE:{RELEASE_TAG}:{release_status}:{resolved_head}:{len(artifacts)}:{now_str}"
    )

    release_doc = {
        "tagged_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "release_tag": RELEASE_TAG,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "status": release_status,
        "verified_chain_head": resolved_head,
        "issue_count": len(issues),
        "issues": issues,
        "anchored_artifacts": artifacts,
        "sho556_maintenance_release_digest": release_digest,
    }

    with open(RELEASE_FILE, "w", encoding="utf-8") as rf:
        json.dump(release_doc, rf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 MAINTENANCE RELEASE TAGGER ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Release Tag     : {RELEASE_TAG}")
    print(f"  Release Status  : {red_text(release_status) if has_alert else green_text(release_status)}")
    print(f"  Anchored Files  : {len(artifacts)}/{len(REQUIRED_FILES)}")
    print(f"  SHO-556 Digest  : {release_digest[:44]}...")
    print(f"  Release Saved   : {RELEASE_FILE}")
    print("=" * 78)

    if has_alert:
        err = f"[ERROR] Maintenance release tagging rejected -> {issues}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log(
            "INFO",
            f"Maintenance release tagged ({RELEASE_TAG}) -> {RELEASE_FILE}",
        )


if __name__ == "__main__":
    tag_maintenance_release()
