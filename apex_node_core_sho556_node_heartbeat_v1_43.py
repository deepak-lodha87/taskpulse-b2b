import os
import sys
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.43.0-sho556-node-heartbeat"
LOG_FILE = "apex_node_core.log"
CLUSTER_FILE = "apex_node_cluster_v1_36.json"
HEARTBEAT_FILE = "apex_node_heartbeat_v1_43.json"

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
        msg = f"[ERROR] Failed to read '{path}': {exc}"
        print(red_text(msg))
        write_log("ERROR", msg)
        return None


def save_json_dict(path, payload):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)


def renew_heartbeat(target="primary-core", ttl_sec=60):
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    clean_ttl = max(5, int(ttl_sec))

    cluster = load_json_dict(CLUSTER_FILE)
    if cluster is None:
        msg = f"[ERROR] {CLUSTER_FILE} missing or corrupt. Run v1.36 first."
        print(red_text(msg))
        write_log("ERROR", msg)
        return

    nodes = cluster.get("nodes", {})
    if not isinstance(nodes, dict) or not nodes:
        msg = "[ERROR] Cluster registry has no nodes to renew."
        print(red_text(msg))
        write_log("ERROR", msg)
        return

    matched_id = None
    query = target.strip()
    if query in nodes and isinstance(nodes[query], dict):
        matched_id = query
    else:
        for nid, info in nodes.items():
            if isinstance(info, dict) and str(info.get("name", "")).strip() == query:
                matched_id = nid
                break

    if not matched_id:
        msg = f"[ERROR] Node '{query}' not found in cluster registry."
        print(red_text(msg))
        write_log("ERROR", msg)
        return

    node_info = nodes[matched_id]
    was_offline = node_info.get("status") != "ONLINE"
    node_info["status"] = "ONLINE"
    node_info["last_heartbeat"] = now_str
    node_info["lease_ttl_seconds"] = clean_ttl
    cluster["lease_ttl_seconds"] = clean_ttl

    routing = cluster.setdefault("routing_table", {})
    role = str(node_info.get("role", "WORKER")).upper()

    if not cluster.get("leader_node_id") or role == "LEADER":
        cluster["leader_node_id"] = matched_id

    if not routing.get("task_dispatch") and cluster.get("leader_node_id"):
        routing["task_dispatch"] = cluster["leader_node_id"]
    if not routing.get("state_sync"):
        routing["state_sync"] = cluster.get("leader_node_id") or matched_id
    if not routing.get("telemetry_sink"):
        routing["telemetry_sink"] = cluster.get("leader_node_id") or matched_id

    cluster["updated_at"] = now_str
    save_json_dict(CLUSTER_FILE, cluster)

    proof = sho556_digest(f"HB:{matched_id}:{now_str}:ttl={clean_ttl}")
    hb_record = {
        "renewed_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "node_id": matched_id,
        "node_name": node_info.get("name"),
        "role": role,
        "previous_status": "OFFLINE" if was_offline else "ONLINE",
        "current_status": "ONLINE",
        "lease_ttl_seconds": clean_ttl,
        "active_leader": cluster.get("leader_node_id"),
        "routing_table": routing,
        "sho556_heartbeat_proof": proof,
    }
    save_json_dict(HEARTBEAT_FILE, hb_record)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 NODE HEARTBEAT & LEASE RENEWAL ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Node            : {matched_id} ({node_info.get('name')}) | Role: {role}")
    print(f"  Status          : {green_text('ONLINE')} (TTL={clean_ttl}s, HB={now_str})")
    print(f"  Active Leader   : {cluster.get('leader_node_id')}")
    print(f"  Routing Table   : {json.dumps(routing, ensure_ascii=False)}")
    print(f"  SHO-556 Proof   : {proof[:44]}...")
    print(f"  Heartbeat Saved : {HEARTBEAT_FILE}")
    print("=" * 78)
    write_log(
        "INFO",
        f"HEARTBEAT RENEWED {matched_id} ({node_info.get('name')}) -> ONLINE (ttl={clean_ttl}s) | leader={cluster.get('leader_node_id')}",
    )


def main():
    args = sys.argv[1:]
    target = args[0] if len(args) > 0 else "primary-core"
    ttl = int(args[1]) if len(args) > 1 and args[1].isdigit() else 60
    renew_heartbeat(target=target, ttl_sec=ttl)


if __name__ == "__main__":
    main()
