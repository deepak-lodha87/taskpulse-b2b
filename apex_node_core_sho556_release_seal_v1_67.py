import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.67.0-sho556-release-seal"
LOG_FILE = "apex_node_core.log"
SEAL_FILE = "apex_node_release_seal_v1_67.json"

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


def seal_release():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    sealed_artifacts = []
    errors = []
    chain = [SERVER_NAME, MODULE_VERSION, now_str]

    for fname in sorted(os.listdir(".")):
        if fname.startswith("apex_node_") and (fname.endswith(".py") or fname.endswith(".json")):
            if os.path.isfile(fname):
                try:
                    with open(fname, "rb") as fb:
                        data = fb.read()
                    digest = sho556_digest(f"{fname}:{len(data)}:{data.decode('utf-8', errors='replace')}")
                    sealed_artifacts.append({"file": fname, "bytes": len(data), "sho556_digest": digest})
                    chain.append(f"{fname}:{digest}")
                except Exception as exc:
                    err = f"[ERROR] Failed to seal '{fname}': {exc}"
                    errors.append({"file": fname, "error": str(exc)})
                    print(red_text(err))
                    write_log("ERROR", err)

    log_lines = 0
    log_bytes = 0
    if os.path.isfile(LOG_FILE):
        try:
            with open(LOG_FILE, "rb") as lf:
                ldata = lf.read()
            log_bytes = len(ldata)
            log_lines = ldata.count(b"\n")
        except Exception as exc:
            err = f"[ERROR] Failed reading log '{LOG_FILE}': {exc}"
            errors.append({"file": LOG_FILE, "error": str(exc)})
            print(red_text(err))
            write_log("ERROR", err)

    seal_digest = sho556_digest("|".join(chain))
    status = "SEAL_FAILED_WITH_ERRORS" if errors else "RELEASE_SEALED_HIGH_ASSURANCE"

    seal_doc = {
        "sealed_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "seal_status": status,
        "sealed_artifact_count": len(sealed_artifacts),
        "live_log_summary": {"file": LOG_FILE, "lines": log_lines, "bytes": log_bytes},
        "error_count": len(errors),
        "artifacts": sealed_artifacts,
        "errors": errors,
        "sho556_release_seal_digest": seal_digest,
    }

    with open(SEAL_FILE, "w", encoding="utf-8") as sf:
        json.dump(seal_doc, sf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 RELEASE SEALER ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Seal Status     : {red_text(status) if errors else green_text(status)}")
    print(f"  Sealed Files    : {len(sealed_artifacts)} (.py/.json) | Log lines: {log_lines}")
    print(f"  SHO-556 Seal    : {seal_digest[:44]}...")
    print(f"  Seal Saved      : {SEAL_FILE}")
    print("=" * 78)

    if not errors:
        write_log("INFO", f"Release sealed -> {SEAL_FILE} ({len(sealed_artifacts)} artifacts)")


if __name__ == "__main__":
    seal_release()
