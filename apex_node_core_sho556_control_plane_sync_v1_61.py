import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.61.0-sho556-control-plane-sync"
LOG_FILE = "apex_node_core.log"
CONTROL_PLANE_FILE = "apex_node_control_plane_v1_61.json"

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


def load_json_safe(path):
    if not os.path.isfile(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else None
    except Exception:
        return None


def sync_control_plane():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    sources = {
        "config": "apex_node_config_v1_56.json",
        "edge": "apex_node_global_edge_v1_48.json",
        "region": "apex_node_region_routing_v1_49.json",
        "throttle": "apex_node_throttle_v1_50.json",
        "circuit": "apex_node_circuit_v1_51.json",
        "drain": "apex_node_drain_v1_59.json",
        "mesh": "apex_node_service_mesh_v1_60.json",
    }

    loaded = {}
    missing_sources = []
    for key, path in sources.items():
        obj = load_json_safe(path)
        if obj is None:
            missing_sources.append(path)
        else:
            loaded[key] = obj

    cfg = loaded.get("config") or {}
    reg = loaded.get("region") or {}
    thr = loaded.get("throttle") or {}
    cir = loaded.get("circuit") or {}
    drn = loaded.get("drain") or {}
    msh = loaded.get("mesh") or {}

    default_region = cfg.get("default_region", "ap-south-1")
    active_region = reg.get("active_region", default_region)
    max_rps = cfg.get("max_rps", thr.get("max_rps_limit", 250))
    cb_thresh = cfg.get("circuit_breaker_threshold", cir.get("failure_threshold", 3))
    node_state = drn.get("node_state", "ACTIVE_SERVING")
    mesh_status = msh.get("mesh_status", "MESH_ACTIVE_VERIFIED")

    has_alerts = bool(missing_sources) or ("OPEN" in str(cir.get("circuit_state", ""))) or ("DEGRADED" in str(mesh_status))
    sync_status = "CONTROL_PLANE_SYNC_WITH_ALERTS" if has_alerts else "CONTROL_PLANE_SYNCED_VERIFIED"

    proof = sho556_digest(
        f"CP_SYNC:{active_region}:rps={max_rps}:cb={cb_thresh}:node={node_state}:mesh={mesh_status}:miss={len(missing_sources)}:{now_str}"
    )

    state = {
        "synced_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "sync_status": sync_status,
        "synced_sources_count": f"{len(loaded)}/{len(sources)}",
        "missing_sources": missing_sources,
        "effective_policy": {
            "default_region": default_region,
            "active_region": active_region,
            "max_rps": max_rps,
            "circuit_breaker_threshold": cb_thresh,
            "node_state": node_state,
            "mesh_status": mesh_status,
        },
        "sho556_control_plane_proof": proof,
    }

    with open(CONTROL_PLANE_FILE, "w", encoding="utf-8") as cpf:
        json.dump(state, cpf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 CONTROL PLANE POLICY SYNC ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Sync Status     : {red_text(sync_status) if has_alerts else green_text(sync_status)}")
    print(f"  Sources Synced  : {len(loaded)}/{len(sources)} | Active Region: {active_region}")
    print(f"  Policy Snapshot : max_rps={max_rps} | cb={cb_thresh} | node={node_state}")
    print(f"  SHO-556 Proof   : {proof[:44]}...")
    print(f"  State Saved     : {CONTROL_PLANE_FILE}")
    print("=" * 78)

    for ms in missing_sources:
        warn = f"[WARN] Control plane source missing during sync: {ms}"
        print(red_text(warn))
        write_log("WARN", warn)

    if not has_alerts:
        write_log("INFO", f"Control plane synced -> {CONTROL_PLANE_FILE} (active_region={active_region}, max_rps={max_rps})")


if __name__ == "__main__":
    sync_control_plane()
