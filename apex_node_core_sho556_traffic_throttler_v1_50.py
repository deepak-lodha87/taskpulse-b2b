import sys
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.50.0-sho556-traffic-throttler"
LOG_FILE = "apex_node_core.log"
THROTTLE_FILE = "apex_node_throttle_v1_50.json"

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


def evaluate_traffic_burst(burst_rps=120, max_rps=250, region="ap-south-1"):
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    try:
        incoming = int(burst_rps)
        limit = int(max_rps)
    except Exception as exc:
        err = f"[ERROR] Invalid RPS numeric arguments: {exc}"
        print(red_text(err))
        write_log("ERROR", err)
        return

    if incoming < 0 or limit < 1:
        err = "[ERROR] burst_rps must be >= 0 and max_rps must be >= 1."
        print(red_text(err))
        write_log("ERROR", err)
        return

    clean_region = region.strip() or "ap-south-1"
    throttled = incoming > limit
    allowed_rps = min(incoming, limit)
    dropped_or_queued_rps = max(0, incoming - limit)
    decision = "THROTTLED_429" if throttled else "ALLOWED_NOMINAL"

    proof = sho556_digest(f"THROTTLE:{clean_region}:in={incoming}:limit={limit}:{decision}:{now_str}")

    report = {
        "evaluated_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "region": clean_region,
        "incoming_rps": incoming,
        "max_rps_limit": limit,
        "allowed_rps": allowed_rps,
        "throttled_rps": dropped_or_queued_rps,
        "decision": decision,
        "sho556_throttle_proof": proof,
    }

    with open(THROTTLE_FILE, "w", encoding="utf-8") as tf:
        json.dump(report, tf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 GLOBAL TRAFFIC THROTTLER ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Region          : {clean_region} | Incoming: {incoming} RPS / Limit: {limit} RPS")
    print(f"  Allowed / Drop  : {allowed_rps} RPS allowed | {dropped_or_queued_rps} RPS throttled")
    print(f"  Decision        : {red_text(decision) if throttled else green_text(decision)}")
    print(f"  SHO-556 Proof   : {proof[:44]}...")
    print(f"  Report Saved    : {THROTTLE_FILE}")
    print("=" * 78)

    if throttled:
        warn = f"[WARN] Traffic throttled in {clean_region}: incoming={incoming} RPS > limit={limit} RPS (throttled={dropped_or_queued_rps})"
        print(red_text(warn))
        write_log("WARN", warn)
    else:
        write_log("INFO", f"Traffic nominal in {clean_region}: incoming={incoming}/{limit} RPS")


def main():
    args = sys.argv[1:]
    burst = args[0] if len(args) > 0 else "120"
    limit = args[1] if len(args) > 1 else "250"
    reg = args[2] if len(args) > 2 else "ap-south-1"
    evaluate_traffic_burst(burst_rps=burst, max_rps=limit, region=reg)


if __name__ == "__main__":
    main()
