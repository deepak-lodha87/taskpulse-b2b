import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.81.1-sho556-baseline-verifier"
LOG_FILE = "apex_node_core.log"
REGISTRY_FILE = "apex_node_baseline_registry_v1_80.json"
BASELINE_VERIFY_FILE = "apex_node_baseline_verify_v1_81.json"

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


def verify_baseline():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    if not os.path.isfile(REGISTRY_FILE):
        err = f"[ERROR] Baseline registry '{REGISTRY_FILE}' not found. Run v1.80 first."
        print(red_text(err))
        write_log("ERROR", err)
        return

    try:
        with open(REGISTRY_FILE, "r", encoding="utf-8") as rf:
            reg_doc = json.load(rf)
    except Exception as exc:
        err = f"[ERROR] Cannot parse baseline registry '{REGISTRY_FILE}': {exc}"
        print(red_text(err))
        write_log("ERROR", err)
        return

    artifacts = reg_doc.get("baseline_artifacts", {}) if isinstance(reg_doc, dict) else {}
    if not isinstance(artifacts, dict) or not artifacts:
        err = "[ERROR] Baseline registry contains no registered artifacts."
        print(red_text(err))
        write_log("ERROR", err)
        return

    verified = []
    drifted = []
    canonical_items = []

    for path in sorted(artifacts.keys()):
        meta = artifacts.get(path, {})
        rec_size = meta.get("size_bytes")
        rec_digest = str(meta.get("sho556_digest", ""))

        if not os.path.isfile(path):
            drifted.append({"artifact": path, "reason": "MISSING_ARTIFACT_FILE"})
            continue

        try:
            live_size = os.path.getsize(path)
            with open(path, "r", encoding="utf-8") as af:
                parsed = json.load(af)
            canonical = json.dumps(parsed, sort_keys=True, ensure_ascii=False)
            live_digest = sho556_digest(f"{path}:{canonical}")
        except Exception as exc:
            drifted.append({"artifact": path, "reason": f"READ_OR_PARSE_ERROR:{exc}"})
            continue

        if live_size != rec_size:
            drifted.append({"artifact": path, "reason": f"SIZE_CHANGED({rec_size}->{live_size})"})
        elif live_digest != rec_digest:
            drifted.append({"artifact": path, "reason": "SHO556_DIGEST_MISMATCH"})
        else:
            verified.append(path)

        canonical_items.append(f"{path}:{live_digest}")

    recorded_reg_digest = str(reg_doc.get("sho556_baseline_registry_digest", ""))
    canonical_artifacts_digest = sho556_digest("|".join(canonical_items))
    reg_digest_valid = len(recorded_reg_digest) >= 32 and all(c in "0123456789abcdef" for c in recorded_reg_digest)

    if not reg_digest_valid:
        drifted.append({"artifact": REGISTRY_FILE, "reason": "INVALID_REGISTRY_DIGEST_FORMAT"})

    has_alert = len(drifted) > 0
    status = "BASELINE_DRIFT_OR_TAMPER_DETECTED" if has_alert else "BASELINE_VERIFIED_HIGH_ASSURANCE"
    proof = sho556_digest(f"BASE_VERIFY:{status}:{canonical_artifacts_digest}:{now_str}")

    report = {
        "verified_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "registry_source": REGISTRY_FILE,
        "status": status,
        "verified_count": len(verified),
        "drifted_count": len(drifted),
        "recorded_registry_digest": recorded_reg_digest,
        "canonical_artifacts_digest": canonical_artifacts_digest,
        "verified_artifacts": verified,
        "drifted_artifacts": drifted,
        "sho556_baseline_verify_proof": proof,
    }

    with open(BASELINE_VERIFY_FILE, "w", encoding="utf-8") as vf:
        json.dump(report, vf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 BASELINE INTEGRITY VERIFIER ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Verify Status   : {red_text(status) if has_alert else green_text(status)}")
    print(f"  Artifacts       : {len(verified)} verified | {red_text(str(len(drifted)) + ' issue(s)') if has_alert else '0 issues'}")
    print(f"  SHO-556 Proof   : {proof[:44]}...")
    print(f"  Report Saved    : {BASELINE_VERIFY_FILE}")
    print("=" * 78)

    for item in drifted:
        err = f"[ERROR] Baseline issue on '{item['artifact']}' -> {item['reason']}"
        print(red_text(err))
        write_log("ERROR", err)

    if not has_alert:
        write_log("INFO", f"Baseline verified -> {BASELINE_VERIFY_FILE} ({len(verified)} artifacts intact)")


if __name__ == "__main__":
    verify_baseline()
