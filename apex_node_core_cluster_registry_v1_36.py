import os
import sys
import json
import socket
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.36.0-cluster-registry"
LOG_FILE = "apex_node_core.log"
CLUSTER_FILE = "apex_node_cluster_v1_36.json"
DEFAULT_LEASE_TTL_SEC = 60


def write_log(level, message):
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{stamp}] [{SERVER_NAME}] [{MODULE_VERSION}] [{level}] {message}"
    print(line)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def generate_node_id(node_name, endpoint):
    raw = f"{SERVER_NAME}:{node_name}:{endpoint}".encode("utf-8")
    return "node-" + hashlib.sha256(raw).hexdigest()[:12]


def load_or_init_cluster():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    host_name = socket.gethostname() if hasattr(socket, "gethostname") else "termux-node"
    primary_id = generate_node_id("primary-core", f"{host_name}:8787")

    default_cluster = {
        "cluster_name": "apex-mesh-global",
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "scale_mode": "DISTRIBUTED_READY",
        "created_at": now_str,
        "updated_at": now_str,
        "lease_ttl_seconds": DEFAULT_LEASE_TTL_SEC,
        "leader_node_id": primary_id,
        "nodes": {
            primary_id: {
                "node_id": primary_id,
                "name": "primary-core",
                "role": "LEADER",
                "endpoint": f"{host_name}:8787",
                "region": "local-edge-01",
                "status": "ONLINE",
                "max_concurrency": 16,
                "active_load": 0,
                "last_heartbeat": now_str,
                "lease_ttl_seconds": DEFAULT_LEASE_TTL_SEC,
            }
        },
        "routing_table": {
            "task_dispatch": primary_id,
            "state_sync": primary_id,
            "telemetry_sink": primary_id,
        },
    }

    if not os.path.isfile(CLUSTER_FILE):
        return default_cluster

    try:
        with open(CLUSTER_FILE, "r", encoding="utf-8") as cf:
            data = json.load(f)
        if not isinstance(data, dict):
            return default_cluster
        data.setdefault("cluster_name", "apex-mesh-global")
        data.setdefault("scale_mode", "DISTRIBUTED_READY")
        data.setdefault("lease_ttl_seconds", DEFAULT_LEASE_TTL_SEC)
        data.setdefault("nodes", {})
        data.setdefault("routing_table", {})
        if not data["nodes"]:
            data["nodes"] = default_cluster["nodes"]
            data["leader_node_id"] = primary_id
        return data
    except Exception as exc:
        write_log("WARN", f"Cluster registry read fallback: {exc}")
        return default_cluster


def save_cluster(cluster):
    cluster["updated_at"] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cluster["module_version"] = MODULE_VERSION
    with open(CLUSTER_FILE, "w", encoding="utf-8") as cf:
        json.dump(cluster, cf, indent=2, ensure_ascii=False)


def register_or_heartbeat_node(name, role="WORKER", endpoint="127.0.0.1:8788", region="edge-pool-01", max_concurrency=8):
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cluster = load_or_init_cluster()

    clean_name = name.strip()
    clean_role = role.strip().upper()
    clean_endpoint = endpoint.strip()
    clean_region = region.strip()
    clean_conc = max(1, int(max_concurrency))

    node_id = generate_node_id(clean_name, clean_endpoint)
    nodes = cluster["nodes"]
    existed = node_id in nodes

    existing_load = nodes[node_id].get("active_load", 0) if existed else 0
    nodes[node_id] = {
        "node_id": node_id,
        "name": clean_name,
        "role": clean_role,
        "endpoint": clean_endpoint,
        "region": clean_region,
        "status": "ONLINE",
        "max_concurrency": clean_conc,
        "active_load": existing_load,
        "last_heartbeat": now_str,
        "lease_ttl_seconds": cluster.get("lease_ttl_seconds", DEFAULT_LEASE_TTL_SEC),
    }

    if clean_role == "LEADER" or not cluster.get("leader_node_id"):
        cluster["leader_node_id"] = node_id
        cluster["routing_table"]["task_dispatch"] = node_id
        cluster["routing_table"]["state_sync"] = node_id

    if clean_role == "STORAGE":
        cluster["routing_table"]["state_sync"] = node_id

    if clean_role == "TELEMETRY":
        cluster["routing_table"]["telemetry_sink"] = node_id

    save_cluster(cluster)

    action_label = "HEARTBEAT_UPDATED" if existed else "NODE_REGISTERED"
    print("=" * 78)
    print(f" {SERVER_NAME.upper()} — DISTRIBUTED CLUSTER REGISTRY ({MODULE_VERSION}) ")
    print("=" * 78)
    print(f"  Cluster Name    : {cluster['cluster_name']} ({cluster['scale_mode']})")
    print(f"  Event           : {action_label}")
    print(f"  Node ID         : {node_id} [{clean_name}]")
    print(f"  Role & Endpoint : {clean_role} @ {clean_endpoint} ({clean_region})")
    print(f"  Capacity / Load : max_concurrency={clean_conc} | active_load={existing_load}")
    print(f"  Active Leader   : {cluster.get('leader_node_id')}")
    print(f"  Total Nodes     : {len(nodes)} registered -> {CLUSTER_FILE}")
    print("=" * 78)
    write_log(
        "INFO",
        f"{action_label}: {node_id} ({clean_name}, role={clean_role}, endpoint={clean_endpoint}) | cluster_size={len(nodes)}",
    )


def print_cluster_overview():
    cluster = load_or_init_cluster()
    save_cluster(cluster)
    nodes = cluster.get("nodes", {})
    online_count = sum(1 for n in nodes.values() if isinstance(n, dict) and n.get("status") == "ONLINE")
    total_cap = sum(int(n.get("max_concurrency", 1)) for n in nodes.values() if isinstance(n, dict))

    print("=" * 78)
    print(f" {SERVER_NAME.upper()} — CLUSTER MESH OVERVIEW ({MODULE_VERSION}) ")
    print("=" * 78)
    print(f"  Cluster Name    : {cluster.get('cluster_name')} ({cluster.get('scale_mode')})")
    print(f"  Leader Node ID  : {cluster.get('leader_node_id')}")
    print(f"  Registered Nodes: {len(nodes)} total | {online_count} ONLINE | Total Capacity={total_cap}")
    print(f"  Routing Table   : {json.dumps(cluster.get('routing_table', {}), ensure_ascii=False)}")
    print("-" * 78)
    for nid, info in nodes.items():
        if not isinstance(info, dict):
            continue
        print(
            f"  • {nid} | {info.get('name')} | role={info.get('role')} | "
            f"{info.get('endpoint')} | load={info.get('active_load')}/{info.get('max_concurrency')} | HB={info.get('last_heartbeat')}"
        )
    print("=" * 78)


def main():
    args = sys.argv[1:]
    if not args or args[0].lower() in ("status", "list", "overview"):
        print_cluster_overview()
        return

    node_name = args[0]
    role = args[1] if len(args) > 1 else "WORKER"
    endpoint = args[2] if len(args) > 2 else "127.0.0.1:8788"
    region = args[3] if len(args) > 3 else "edge-pool-01"
    max_conc = int(args[4]) if len(args) > 4 and args[4].isdigit() else 8

    register_or_heartbeat_node(
        name=node_name,
        role=role,
        endpoint=endpoint,
        region=region,
        max_concurrency=max_conc,
    )


if __name__ == "__main__":
    main()
