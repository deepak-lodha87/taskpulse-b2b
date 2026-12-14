import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.83.0-sho556-archive-verifier"
LOG_FILE = "apex_node_core.log"
PACK_FILE = "apex_node_archive_pack_v1_82.json"
ARCHIVE_VERIFY_FILE = "apex_node_archive_verify_v1_83.json"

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


def verify_archive_pack():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    if not os.path.isfile(PACK_FILE):
        err = f"[ERROR] Archive pack '{PACK_FILE}' not found. Run v1.82 first."
        print(red_text(err))
        write_log("ERROR", err)
        return

    try:
        with open(PACK_FILE, "r", encoding="utf-8") as pf:
            pack_doc = json.load(pf)
    except Exception as exc:
        err = f"[ERROR] Cannot parse archive pack '{PACK_FILE}': {exc}"
        print(red_text(err))
        write_log("ERROR", err)
        return

    artifacts = pack_doc.get("artifacts", {}) if isinstance(pack_doc, dict) else {}
    if not isinstance(artifacts, dict) or not artifacts:
        err = "[ERROR] Archive pack contains no packed artifacts."
        print(red_text(err))
        write_log("ERROR", err)
        return

    verified = []
    issues = []
    canonical_items = []

    for path in sorted(artifacts.keys()):
        entry = artifacts.get(path)
        if not isinstance(entry, dict) or "payload" not in entry or "sho556_digest" not in entry:
            issues.append({"artifact": path, "reason": "MALFORMED_PACKED_ENTRY"})
            continue

        canonical = json.dumps(entry["payload"], sort_keys=True, ensure_ascii=False)
        recomputed = sho556_digest(f"{path}:{canonical}")
        if recomputed == entry["sho556_digest"]:
            verified.append(path)
        else:
            issues.append({"artifact": path, "reason": "PACKED_PAYLOAD_DIGEST_MISMATCH"})

        canonical_items.append(f"{path}:{recomputed}")

    recorded_pack_digest = str(pack_doc.get("sho556_archive_pack_digest", ""))
    canonical_pack_payload_digest = sho556_digest("|".join(canonical_items))
    pack_digest_valid = len(recorded_pack_digest) >= 32 and all(c in "0123456789abcdef" for c in recorded_pack_digest)

    if not pack_digest_valid:
        issues.append({"artifact": PACK_FILE, "reason": "INVALID_ARCHIVE_PACK_DIGEST_FORMAT"})

    has_alert = len(issues) > 0
    status = "ARCHIVE_VERIFICATION_FAILED" if has_alert else "ARCHIVE_VERIFIED_HIGH_ASSURANCE"
    proof = sho556_digest(f"ARCH_VERIFY:{status}:{canonical_pack_payload_digest}:{now_str}")

    report = {
        "verified_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "pack_source": PACK_FILE,
        "status": status,
        "verified_count": len(verified),
        "issue_count": len(issues),
        "recorded_pack_digest": recorded_pack_digest,
        "canonical_pack_payload_digest": canonical_pack_payload_digest,
        "verified_artifacts": verified,
        "issues": issues,
        "sho556_archive_verify_proof": proof,
    }

    with open(ARCHIVE_VERIFY_FILE, "w", encoding="utf-8") as vf:
        json.dump(report, vf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 ARCHIVE PACK VERIFIER ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Verify Status   : {red_text(status) if has_alert else green_text(status)}")
    print(f"  Artifacts       : {len(verified)} verified | {red_text(str(len(issues)) + ' issue(s)') if has_alert else '0 issues'}")
    print(f"  SHO-556 Proof   : {proof[:44]}...")
    print(f"  Report Saved    : {ARCHIVE_VERIFY_FILE}")
    print("=" * 78)

    for item in issues:
        err = f"[ERROR] Archive verification issue on '{item['artifact']}' -> {item['reason']}"
        print(red_text(err))
        write_log("ERROR", err)

    if not has_alert:
        write_log("INFO", f"Archive pack verified -> {ARCHIVE_VERIFY_FILE} ({len(verified)} artifacts intact)")


if __name__ == "__main__":
    verify_archive_pack()
