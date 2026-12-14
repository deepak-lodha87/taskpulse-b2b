import os
import sys
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.42.0-sho556-auto-failover-watchdog"
LOG_FILE = "apex_node_core.log"
CLUSTER_FILE = "apex_node_cluster_v1_36.json"
FAILOVER_FILE = "apex_node_failover_v1_42.json"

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


def parse_timestamp(ts_str):
    if not ts_str or not isinstance(ts_str, str):
        return None
    for fmt in ("%Y-%m-%d %H:%M:%S", "%Y-%m-%dT%H:%M:%S"):
        try:
            return datetime.datetime.strptime(ts_str.strip(), fmt)
        except ValueError:
            continue
    return None


def load_json_dict(path):
    if not os.path.isfile(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else None
    except Exception as exc:
        msg = f"[ERROR] Failed to read '{path}': {exc}"
        print(red_text(msg))
        write_log("ERROR", msg)
        return None


def save_json_dict(path, payload):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)


def run_watchdog(max_stale_sec=60):
    now_dt = datetime.datetime.now()
    now_str = now_dt.strftime("%Y-%m-%d %H:%M:%S")
    ttl_limit = max(5, int(max_stale_sec))

    cluster = load_json_dict(CLUSTER_FILE)
    if cluster is None:
        msg = f"[ERROR] {CLUSTER_FILE} missing or invalid. Run v1.36 first."
        print(red_text(msg))
        write_log("ERROR", msg)
        return

    nodes = cluster.get("nodes", {})
    if not isinstance(nodes, dict) or not nodes:
        msg = "[ERROR] No nodes found in cluster registry."
        print(red_text(msg))
        write_log("ERROR", msg)
        return

    expired_nodes = []
    healthy_nodes = []

    for nid, info in nodes.items():
        if not isinstance(info, dict):
            continue
        node_ttl = int(info.get("lease_ttl_seconds", ttl_limit))
        effective_ttl = min(ttl_limit, max(5, node_ttl))
        hb_dt = parse_timestamp(info.get("last_heartbeat"))

        is_stale = False
        age_sec = None
        if hb_dt is None:
            is_stale = True
        else:
            age_sec = int((now_dt - hb_dt).total_seconds())
            if age_sec > effective_ttl:
                is_stale = True

        if is_stale:
            info["status"] = "OFFLINE"
            expired_nodes.append({
                "node_id": nid,
                "name": info.get("name"),
                "role": info.get("role"),
                "endpoint": info.get("endpoint"),
                "age_seconds": age_sec,
                "ttl_seconds": effective_ttl,
            })
        else:
            info["status"] = "ONLINE"
            healthy_nodes.append((nid, info))

    routing = cluster.setdefault("routing_table", {})
    failover_events = []

    def pick_replacement(preferred_role=None):
        if preferred_role:
            for nid, info in healthy_nodes:
                if str(info.get("role", "")).upper() == preferred_role.upper():
                    return nid
        return healthy_nodes[0][0] if healthy_nodes else None

    current_leader = cluster.get("leader_node_id")
    leader_alive = any(nid == current_leader for nid, _ in healthy_nodes)
    if not leader_alive:
        new_leader = pick_replacement("LEADER")
        if new_leader:
            cluster["leader_node_id"] = new_leader
            failover_events.append({
                "event": "LEADER_FAILOVER",
                "from_node": current_leader,
                "to_node": new_leader,
                "at": now_str,
            })
        else:
            cluster["leader_node_id"] = None
            failover_events.append({
                "event": "NO_HEALTHY_LEADER_AVAILABLE",
                "from_node": current_leader,
                "to_node": None,
                "at": now_str,
            })

    healthy_ids = {nid for nid, _ in healthy_nodes}
    for route_key, target_nid in list(routing.items()):
        if target_nid not in healthy_ids:
            role_hint = "STORAGE" if "sync" in route_key else ("TELEMETRY" if "telemetry" in route_key else "LEADER")
            replacement = pick_replacement(role_hint)
            routing[route_key] = replacement
            failover_events.append({
                "event": "ROUTE_FAILOVER",
                "route": route_key,
                "from_node": target_nid,
                "to_node": replacement,
                "at": now_str,
            })

    cluster["updated_at"] = now_str
    save_json_dict(CLUSTER_FILE, cluster)

    proof = sho556_digest(
        f"{now_str}:healthy={len(healthy_nodes)}:expired={len(expired_nodes)}:failovers={len(failover_events)}"
    )

    report = {
        "checked_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "ttl_threshold_seconds": ttl_limit,
        "healthy_online_count": len(healthy_nodes),
        "expired_offline_count": len(expired_nodes),
        "active_leader": cluster.get("leader_node_id"),
        "routing_table": routing,
        "expired_nodes": expired_nodes,
        "failover_events": failover_events,
        "sho556_watchdog_proof": proof,
    }
    save_json_dict(FAILOVER_FILE, report)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 AUTO-FAILOVER WATCHDOG ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  TTL Threshold   : {ttl_limit} sec | Active Leader: {cluster.get('leader_node_id') or 'NONE'}")
    print(
        f"  Cluster Health  : {green_text(str(len(healthy_nodes)) + ' ONLINE')} | "
        f"{red_text(str(len(expired_nodes)) + ' OFFLINE/EXPIRED') if expired_nodes else '0 OFFLINE'}"
    )
    print(f"  Routing Table   : {json.dumps(routing, ensure_ascii=False)}")
    print(f"  SHO-556 Proof   : {proof[:44]}...")
    print(f"  Report Saved    : {FAILOVER_FILE}")
    print("=" * 78)

    for exp in expired_nodes:
        err_msg = (
            f"[ERROR] Node lease expired -> {exp['node_id']} ({exp['name']}) "
            f"marked OFFLINE (age={exp['age_seconds']}s > ttl={exp['ttl_seconds']}s)"
        )
        print(red_text(err_msg))
        write_log("ERROR", err_msg)

    for ev in failover_events:
        if ev.get("to_node"):
            warn_msg = f"[WARN] Failover {ev['event']}: {ev['from_node']} -> {ev['to_node']}"
            print(red_text(warn_msg))
            write_log("WARN", warn_msg)
        else:
            crit_msg = f"[CRITICAL] Failover failed ({ev['event']}): no healthy node online!"
            print(red_text(crit_msg))
            write_log("CRITICAL", crit_msg)

    if not expired_nodes and not failover_events:
        write_log("INFO", f"Watchdog healthy | online={len(healthy_nodes)} | leader={cluster.get('leader_node_id')}")


def main():
    args = sys.argv[1:]
    ttl = int(args[0]) if args and args[0].isdigit() else 60
    run_watchdog(max_stale_sec=ttl)


if __name__ == "__main__":
    main()
