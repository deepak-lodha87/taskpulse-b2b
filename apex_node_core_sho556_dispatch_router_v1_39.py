import os
import sys
import json
import time
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.39.0-sho556-dispatch-router"
LOG_FILE = "apex_node_core.log"
LEDGER_FILE = "apex_node_metering_v1_37.json"
CLUSTER_FILE = "apex_node_cluster_v1_36.json"
DISPATCH_FILE = "apex_node_dispatch_v1_39.json"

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


def load_json_dict(path):
    if not os.path.isfile(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else None
    except Exception as exc:
        write_log("ERROR", f"Failed to parse JSON '{path}': {exc}")
        return None


def save_json_dict(path, payload):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)


def select_best_node(cluster_data):
    nodes = cluster_data.get("nodes", {}) if isinstance(cluster_data, dict) else {}
    if not isinstance(nodes, dict) or not nodes:
        return None

    candidates = []
    for nid, info in nodes.items():
        if not isinstance(info, dict):
            continue
        if info.get("status") != "ONLINE":
            continue
        max_c = max(1, int(info.get("max_concurrency", 1)))
        cur_l = max(0, int(info.get("active_load", 0)))
        util = cur_l / max_c
        if cur_l < max_c:
            candidates.append((util, cur_l, nid, info))

    if not candidates:
        return None

    candidates.sort(key=lambda item: (item[0], item[1]))
    return candidates[0][2], candidates[0][3]


def dispatch_job(api_key, job_type="compute_batch", units=5, client_ip="10.0.0.50"):
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    clean_units = max(1, int(units))

    ledger = load_json_dict(LEDGER_FILE)
    if ledger is None:
        print(red_text(f"[ERROR] {LEDGER_FILE} missing or corrupt. Run v1.37 first."))
        write_log("ERROR", f"Dispatch aborted: {LEDGER_FILE} unavailable.")
        return

    cluster = load_json_dict(CLUSTER_FILE)
    if cluster is None:
        print(red_text(f"[ERROR] {CLUSTER_FILE} missing or corrupt. Run v1.36 first."))
        write_log("ERROR", f"Dispatch aborted: {CLUSTER_FILE} unavailable.")
        return

    clients = ledger.setdefault("clients", {})
    if api_key not in clients:
        msg = f"[ERROR] Invalid SHO-556 API Key '{api_key}' from {client_ip}"
        print(red_text(msg))
        write_log("ERROR", msg)
        return

    client = clients[api_key]
    curr_min = int(time.time() // 60)
    if client.get("window_minute") != curr_min:
        client["window_minute"] = curr_min
        client["window_requests"] = 0

    if client.get("window_requests", 0) >= int(client.get("rate_per_min", 20)):
        msg = f"[ERROR] Rate limit exceeded for '{client.get('client_name')}' ({client.get('window_requests')}/{client.get('rate_per_min')} per min)"
        print(red_text(msg))
        write_log("ERROR", msg)
        return

    if int(client.get("requests_count", 0)) + 1 > int(client.get("monthly_quota", 500)):
        msg = f"[ERROR] Monthly quota exceeded for '{client.get('client_name')}'"
        print(red_text(msg))
        write_log("ERROR", msg)
        return

    picked = select_best_node(cluster)
    if not picked:
        msg = "[ERROR] No ONLINE cluster node with available capacity for dispatch."
        print(red_text(msg))
        write_log("ERROR", msg)
        return

    node_id, node_info = picked
    job_id = "job-" + sho556_digest(f"{api_key}:{job_type}:{now_str}:{time.time_ns()}")[:14]
    route_proof = sho556_digest(f"{job_id}:{node_id}:{clean_units}:{now_str}")

    client["window_requests"] = int(client.get("window_requests", 0)) + 1
    client["requests_count"] = int(client.get("requests_count", 0)) + 1
    client["units_used"] = int(client.get("units_used", 0)) + clean_units
    client["last_seen_at"] = now_str
    client["accrued_amount"] = round(
        (client["units_used"] / 1000.0) * float(client.get("price_per_1k_units", 0.0)), 2
    )

    totals = ledger.setdefault("totals", {
        "total_requests_allowed": 0,
        "total_requests_denied": 0,
        "total_units_consumed": 0,
        "estimated_billable_amount": 0.0,
    })
    totals["total_requests_allowed"] = int(totals.get("total_requests_allowed", 0)) + 1
    totals["total_units_consumed"] = sum(
        int(c.get("units_used", 0)) for c in clients.values() if isinstance(c, dict)
    )
    totals["estimated_billable_amount"] = round(
        sum(float(c.get("accrued_amount", 0.0)) for c in clients.values() if isinstance(c, dict)), 2
    )

    node_info["active_load"] = int(node_info.get("active_load", 0)) + 1
    node_info["last_heartbeat"] = now_str
    cluster["updated_at"] = now_str

    dispatch_record = {
        "job_id": job_id,
        "dispatched_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "client_name": client.get("client_name"),
        "plan": client.get("plan"),
        "job_type": job_type,
        "units": clean_units,
        "client_ip": client_ip,
        "target_node_id": node_id,
        "target_node_name": node_info.get("name"),
        "target_endpoint": node_info.get("endpoint"),
        "sho556_route_proof": route_proof,
        "status": "DISPATCHED",
    }

    existing_log = load_json_dict(DISPATCH_FILE) or {"jobs": []}
    jobs_list = existing_log.get("jobs", []) if isinstance(existing_log.get("jobs"), list) else []
    jobs_list.append(dispatch_record)

    save_json_dict(LEDGER_FILE, ledger)
    save_json_dict(CLUSTER_FILE, cluster)
    save_json_dict(DISPATCH_FILE, {
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "updated_at": now_str,
        "total_jobs": len(jobs_list),
        "jobs": jobs_list[-100:],
    })

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 MULTI-NODE DISPATCH ROUTER ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Job ID          : {job_id} | Type: {job_type} | Units: +{clean_units}")
    print(f"  Client & Plan   : {client.get('client_name')} [{client.get('plan')}] | Bill: {client['accrued_amount']} {ledger.get('currency', 'INR')}")
    print(f"  Routed To Node  : {green_text(node_id)} ({node_info.get('name')} @ {node_info.get('endpoint')})")
    print(f"  Node Load       : {node_info['active_load']}/{node_info.get('max_concurrency', 1)}")
    print(f"  SHO-556 Proof   : {route_proof[:44]}...")
    print(f"  Dispatch Saved  : {DISPATCH_FILE}")
    print("=" * 78)
    write_log(
        "INFO",
        f"DISPATCHED {job_id} | client={client.get('client_name')} | node={node_id} ({node_info.get('endpoint')}) | units=+{clean_units}",
    )


def main():
    args = sys.argv[1:]
    if not args:
        print(red_text("[ERROR] Usage: python3 apex_node_core_sho556_dispatch_router_v1_39.py <api_key> [job_type] [units] [ip]"))
        return

    api_key = args[0].strip()
    job_type = args[1].strip() if len(args) > 1 else "compute_batch"
    units = int(args[2]) if len(args) > 2 and args[2].isdigit() else 5
    ip = args[3].strip() if len(args) > 3 else "10.0.0.50"
    dispatch_job(api_key=api_key, job_type=job_type, units=units, client_ip=ip)


if __name__ == "__main__":
    main()
