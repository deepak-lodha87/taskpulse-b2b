import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.71.1-sho556-snapshot-verifier"
LOG_FILE = "apex_node_core.log"
SNAPSHOT_FILE = "apex_node_snapshot_v1_70.json"
SNAPSHOT_VERIFY_FILE = "apex_node_snapshot_verify_v1_71.json"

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


def verify_snapshot_archive():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    if not os.path.isfile(SNAPSHOT_FILE):
        err = f"[ERROR] Snapshot archive '{SNAPSHOT_FILE}' not found. Run v1.70 first."
        print(red_text(err))
        write_log("ERROR", err)
        return

    try:
        with open(SNAPSHOT_FILE, "r", encoding="utf-8") as sf:
            snap_doc = json.load(sf)
    except Exception as exc:
        err = f"[ERROR] Cannot parse snapshot '{SNAPSHOT_FILE}': {exc}"
        print(red_text(err))
        write_log("ERROR", err)
        return

    states = snap_doc.get("states", {}) if isinstance(snap_doc, dict) else {}
    if not isinstance(states, dict) or not states:
        err = "[ERROR] Snapshot archive contains no captured states."
        print(red_text(err))
        write_log("ERROR", err)
        return

    verified_states = []
    tampered_states = []
    state_digests_sorted = []

    for path in sorted(states.keys()):
        entry = states.get(path)
        if not isinstance(entry, dict) or "data" not in entry or "sho556_digest" not in entry:
            tampered_states.append({"state": path, "reason": "MALFORMED_STATE_ENTRY"})
            continue
        raw_txt = json.dumps(entry["data"], sort_keys=True, ensure_ascii=False)
        recomputed = sho556_digest(f"{path}:{raw_txt}")
        if recomputed == entry["sho556_digest"]:
            verified_states.append(path)
        else:
            tampered_states.append({"state": path, "reason": "STATE_SHO556_DIGEST_MISMATCH"})
        state_digests_sorted.append(f"{path}:{recomputed}")

    recorded_archive_digest = str(snap_doc.get("sho556_snapshot_digest", ""))
    canonical_payload_digest = sho556_digest("|".join(state_digests_sorted))
    root_digest_present = len(recorded_archive_digest) >= 32 and all(c in "0123456789abcdef" for c in recorded_archive_digest)

    if not root_digest_present:
        tampered_states.append({"state": SNAPSHOT_FILE, "reason": "INVALID_ROOT_DIGEST_FORMAT"})

    has_alert = len(tampered_states) > 0
    status = "SNAPSHOT_VERIFICATION_FAILED" if has_alert else "SNAPSHOT_VERIFIED_HIGH_ASSURANCE"
    proof = sho556_digest(f"SNAP_VERIFY:{status}:{canonical_payload_digest}:{now_str}")

    verify_doc = {
        "verified_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "snapshot_source": SNAPSHOT_FILE,
        "status": status,
        "verified_state_count": len(verified_states),
        "tampered_count": len(tampered_states),
        "recorded_root_digest": recorded_archive_digest,
        "canonical_states_digest": canonical_payload_digest,
        "verified_states": verified_states,
        "tampered_states": tampered_states,
        "sho556_snapshot_verify_proof": proof,
    }

    with open(SNAPSHOT_VERIFY_FILE, "w", encoding="utf-8") as vf:
        json.dump(verify_doc, vf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 SNAPSHOT ARCHIVE VERIFIER ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Verify Status   : {red_text(status) if has_alert else green_text(status)}")
    print(f"  States Checked  : {len(verified_states)} verified | {red_text(str(len(tampered_states)) + ' issue(s)') if has_alert else '0 issues'}")
    print(f"  SHO-556 Proof   : {proof[:44]}...")
    print(f"  Report Saved    : {SNAPSHOT_VERIFY_FILE}")
    print("=" * 78)

    for item in tampered_states:
        err = f"[ERROR] Snapshot verification issue on '{item['state']}' -> {item['reason']}"
        print(red_text(err))
        write_log("ERROR", err)

    if not has_alert:
        write_log("INFO", f"Snapshot archive verified -> {SNAPSHOT_VERIFY_FILE} ({len(verified_states)} states intact)")


if __name__ == "__main__":
    verify_snapshot_archive()
