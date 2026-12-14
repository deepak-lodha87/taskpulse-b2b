import os
import sys
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.49.0-sho556-region-health-router"
LOG_FILE = "apex_node_core.log"
GLOBAL_EDGE_FILE = "apex_node_global_edge_v1_48.json"
REGION_ROUTING_FILE = "apex_node_region_routing_v1_49.json"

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


def route_global_region(preferred_region="ap-south-1", load_pct=42, degrade_region=""):
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    if not os.path.isfile(GLOBAL_EDGE_FILE):
        err = f"[ERROR] {GLOBAL_EDGE_FILE} missing. Run v1.48 first."
        print(red_text(err))
        write_log("ERROR", err)
        return

    try:
        with open(GLOBAL_EDGE_FILE, "r", encoding="utf-8") as gf:
            plan = json.load(gf)
        pct = float(load_pct)
    except Exception as exc:
        err = f"[ERROR] Failed to load '{GLOBAL_EDGE_FILE}' or parse load_pct: {exc}"
        print(red_text(err))
        write_log("ERROR", err)
        return

    if pct < 0 or pct > 100:
        err = f"[ERROR] Invalid load_pct '{pct}'. Must be between 0 and 100."
        print(red_text(err))
        write_log("ERROR", err)
        return

    regions = plan.get("regions", []) if isinstance(plan, dict) else []
    if not isinstance(regions, list) or not regions:
        err = "[ERROR] No regions found in global edge plan."
        print(red_text(err))
        write_log("ERROR", err)
        return

    codes = [r.get("region_code") for r in regions if isinstance(r, dict) and r.get("region_code")]
    pref = preferred_region.strip()
    if pref not in codes:
        err = f"[ERROR] Unknown region '{pref}'. Available: {', '.join(codes)}"
        print(red_text(err))
        write_log("ERROR", err)
        return

    degraded = degrade_region.strip()
    overload_threshold = 85.0
    rerouted = False
    reason = "NOMINAL"
    active_region = pref

    if degraded and degraded == pref:
        rerouted = True
        reason = f"REGION_DEGRADED ({degraded})"
    elif pct > overload_threshold:
        rerouted = True
        reason = f"LOAD_OVER_THRESHOLD ({pct}% > {overload_threshold}%)"

    if rerouted:
        fallback_order = [c for c in codes if c != pref and c != degraded]
        active_region = fallback_order[0] if fallback_order else None

    if active_region is None:
        crit = "[CRITICAL] No healthy global region available to serve traffic!"
        print(red_text(crit))
        write_log("CRITICAL", crit)
        return

    proof = sho556_digest(f"REGION_ROUTE:{pref}->{active_region}:load={pct}:reason={reason}:{now_str}")

    result = {
        "routed_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "preferred_region": pref,
        "active_region": active_region,
        "rerouted": rerouted,
        "route_reason": reason,
        "incoming_load_pct": pct,
        "overload_threshold_pct": overload_threshold,
        "degraded_region": degraded or None,
        "sho556_region_proof": proof,
    }

    with open(REGION_ROUTING_FILE, "w", encoding="utf-8") as rf:
        json.dump(result, rf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 GLOBAL REGION HEALTH ROUTER ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Preferred Region: {pref} | Incoming Load: {pct}%")
    print(f"  Active Region   : {red_text(active_region) if rerouted else green_text(active_region)}")
    print(f"  Route Status    : {red_text('REROUTED (' + reason + ')') if rerouted else green_text('DIRECT_HEALTHY')}")
    print(f"  SHO-556 Proof   : {proof[:44]}...")
    print(f"  Report Saved    : {REGION_ROUTING_FILE}")
    print("=" * 78)

    if rerouted:
        warn = f"[WARN] Global traffic rerouted {pref} -> {active_region} due to {reason}"
        print(red_text(warn))
        write_log("WARN", warn)
    else:
        write_log("INFO", f"Global route nominal -> {active_region} (load={pct}%)")


def main():
    args = sys.argv[1:]
    pref = args[0] if len(args) > 0 else "ap-south-1"
    load_pct = args[1] if len(args) > 1 else "42"
    degrade = args[2] if len(args) > 2 else ""
    route_global_region(preferred_region=pref, load_pct=load_pct, degrade_region=degrade)


if __name__ == "__main__":
    main()
