import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.68.0-sho556-seal-auditor"
LOG_FILE = "apex_node_core.log"
SEAL_FILE = "apex_node_release_seal_v1_67.json"
AUDIT_FILE = "apex_node_seal_audit_v1_68.json"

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


def audit_sealed_release():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    if not os.path.isfile(SEAL_FILE):
        err = f"[ERROR] Seal file '{SEAL_FILE}' not found. Run v1.67 first."
        print(red_text(err))
        write_log("ERROR", err)
        return

    try:
        with open(SEAL_FILE, "r", encoding="utf-8") as sf:
            seal_doc = json.load(sf)
    except Exception as exc:
        err = f"[ERROR] Cannot read seal '{SEAL_FILE}': {exc}"
        print(red_text(err))
        write_log("ERROR", err)
        return

    artifacts = seal_doc.get("artifacts", []) if isinstance(seal_doc, dict) else []
    if not isinstance(artifacts, list) or not artifacts:
        err = "[ERROR] No sealed artifacts found in release seal."
        print(red_text(err))
        write_log("ERROR", err)
        return

    passed = []
    violations = []

    for item in artifacts:
        if not isinstance(item, dict):
            continue
        fname = item.get("file")
        expected = item.get("sho556_digest")
        if not fname or not os.path.isfile(fname):
            violations.append({"file": fname, "reason": "MISSING_ARTIFACT"})
            continue
        try:
            with open(fname, "rb") as fb:
                data = fb.read()
            current = sho556_digest(f"{fname}:{len(data)}:{data.decode('utf-8', errors='replace')}")
            if current == expected:
                passed.append(fname)
            else:
                violations.append({"file": fname, "reason": "SEAL_DIGEST_TAMPERED_OR_CHANGED"})
        except Exception as exc:
            violations.append({"file": fname, "reason": f"READ_ERROR: {exc}"})

    has_violation = len(violations) > 0
    status = "SEAL_AUDIT_VIOLATION_DETECTED" if has_violation else "SEAL_AUDIT_PASSED_HIGH_ASSURANCE"
    proof = sho556_digest(f"SEAL_AUDIT:{status}:ok={len(passed)}:bad={len(violations)}:{now_str}")

    audit_doc = {
        "audited_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "seal_source": SEAL_FILE,
        "audit_status": status,
        "passed_count": len(passed),
        "violation_count": len(violations),
        "passed_files": passed,
        "violations": violations,
        "sho556_seal_audit_proof": proof,
    }

    with open(AUDIT_FILE, "w", encoding="utf-8") as af:
        json.dump(audit_doc, af, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 SEAL INTEGRITY AUDITOR ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Audit Status    : {red_text(status) if has_violation else green_text(status)}")
    print(f"  Artifacts       : {len(passed)} passed | {red_text(str(len(violations)) + ' violation(s)') if has_violation else '0 violations'}")
    print(f"  SHO-556 Proof   : {proof[:44]}...")
    print(f"  Report Saved    : {AUDIT_FILE}")
    print("=" * 78)

    for v in violations:
        err = f"[ERROR] Seal violation on '{v['file']}' -> {v['reason']}"
        print(red_text(err))
        write_log("ERROR", err)

    if not has_violation:
        write_log("INFO", f"Seal audit passed -> {AUDIT_FILE} ({len(passed)} artifacts verified)")


if __name__ == "__main__":
    audit_sealed_release()
