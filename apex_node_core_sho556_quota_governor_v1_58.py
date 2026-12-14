import sys
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.58.0-sho556-quota-governor"
LOG_FILE = "apex_node_core.log"
QUOTA_FILE = "apex_node_quota_v1_58.json"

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


def evaluate_quota(scope_id="tenant-global-01", used_units=320, quota_limit=1000):
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    try:
        used = float(used_units)
        limit = float(quota_limit)
    except Exception as exc:
        err = f"[ERROR] Invalid quota numeric arguments: {exc}"
        print(red_text(err))
        write_log("ERROR", err)
        return

    if used < 0 or limit <= 0:
        err = "[ERROR] used_units must be >= 0 and quota_limit must be > 0."
        print(red_text(err))
        write_log("ERROR", err)
        return

    clean_scope = (scope_id or "tenant-global-01").strip()
    util_pct = round((used / limit) * 100.0, 2)
    exceeded = used > limit
    near_limit = util_pct >= 85.0
    is_alert = exceeded or near_limit

    if exceeded:
        status = "QUOTA_EXCEEDED_BLOCKED"
        level = "ERROR"
    elif near_limit:
        status = "QUOTA_NEAR_LIMIT_WARN"
        level = "WARN"
    else:
        status = "QUOTA_HEALTHY"
        level = "INFO"

    proof = sho556_digest(f"QUOTA:{clean_scope}:used={used}:limit={limit}:{status}:{now_str}")

    report = {
        "evaluated_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "scope_id": clean_scope,
        "used_units": used,
        "quota_limit": limit,
        "utilization_pct": util_pct,
        "quota_status": status,
        "sho556_quota_proof": proof,
    }

    with open(QUOTA_FILE, "w", encoding="utf-8") as qf:
        json.dump(report, qf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 RESOURCE QUOTA GOVERNOR ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Scope ID        : {clean_scope} | Usage: {used}/{limit} ({util_pct}%)")
    print(f"  Quota Status    : {red_text(status) if is_alert else green_text(status)}")
    print(f"  SHO-556 Proof   : {proof[:44]}...")
    print(f"  Report Saved    : {QUOTA_FILE}")
    print("=" * 78)

    if is_alert:
        msg = f"[{level}] Quota alert on '{clean_scope}': {used}/{limit} ({util_pct}%) -> {status}"
        print(red_text(msg))
        write_log(level, msg)
    else:
        write_log("INFO", f"Quota healthy on '{clean_scope}': {used}/{limit} ({util_pct}%)")


def main():
    args = sys.argv[1:]
    scope = args[0] if len(args) > 0 else "tenant-global-01"
    used = args[1] if len(args) > 1 else "320"
    limit = args[2] if len(args) > 2 else "1000"
    evaluate_quota(scope_id=scope, used_units=used, quota_limit=limit)


if __name__ == "__main__":
    main()
