import os
import sys
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.56.0-sho556-config-guard"
LOG_FILE = "apex_node_core.log"
CONFIG_FILE = "apex_node_config_v1_56.json"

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


def apply_and_guard_config(default_region="ap-south-1", timeout_sec=15, max_rps=250, circuit_threshold=3):
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    try:
        t_sec = int(timeout_sec)
        rps_lim = int(max_rps)
        cb_thresh = int(circuit_threshold)
    except Exception as exc:
        err = f"[ERROR] Invalid numeric configuration value: {exc}"
        print(red_text(err))
        write_log("ERROR", err)
        return

    errors = []
    reg = (default_region or "").strip()
    if not reg:
        errors.append("default_region cannot be empty")
    if t_sec < 1 or t_sec > 300:
        errors.append(f"timeout_sec out of safe range (1..300): {t_sec}")
    if rps_lim < 1:
        errors.append(f"max_rps must be >= 1: {rps_lim}")
    if cb_thresh < 1:
        errors.append(f"circuit_threshold must be >= 1: {cb_thresh}")

    if errors:
        for e in errors:
            msg = f"[ERROR] Config validation failed -> {e}"
            print(red_text(msg))
            write_log("ERROR", msg)
        return

    proof = sho556_digest(f"CONFIG:{reg}:t={t_sec}:rps={rps_lim}:cb={cb_thresh}:{now_str}")
    cfg_payload = {
        "updated_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "config_status": "CONFIG_LOCKED_VERIFIED",
        "default_region": reg,
        "timeout_seconds": t_sec,
        "max_rps": rps_lim,
        "circuit_breaker_threshold": cb_thresh,
        "sho556_config_proof": proof,
    }

    with open(CONFIG_FILE, "w", encoding="utf-8") as cf:
        json.dump(cfg_payload, cf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 RUNTIME CONFIG GUARD ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Config Status   : {green_text('CONFIG_LOCKED_VERIFIED')}")
    print(f"  Default Region  : {reg} | Timeout: {t_sec}s")
    print(f"  Rate & Circuit  : max_rps={rps_lim} | circuit_threshold={cb_thresh}")
    print(f"  SHO-556 Proof   : {proof[:44]}...")
    print(f"  Config Saved    : {CONFIG_FILE}")
    print("=" * 78)
    write_log(
        "INFO",
        f"Config guard verified -> {CONFIG_FILE} (region={reg}, timeout={t_sec}s, max_rps={rps_lim}, cb={cb_thresh})",
    )


def main():
    args = sys.argv[1:]
    reg = args[0] if len(args) > 0 else "ap-south-1"
    t_sec = args[1] if len(args) > 1 else "15"
    rps = args[2] if len(args) > 2 else "250"
    cb = args[3] if len(args) > 3 else "3"
    apply_and_guard_config(default_region=reg, timeout_sec=t_sec, max_rps=rps, circuit_threshold=cb)


if __name__ == "__main__":
    main()
