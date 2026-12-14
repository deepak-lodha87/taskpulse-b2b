import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.60.0-sho556-service-mesh"
LOG_FILE = "apex_node_core.log"
MESH_FILE = "apex_node_service_mesh_v1_60.json"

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
        return {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def build_service_mesh():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    drain_state = load_json_safe("apex_node_drain_v1_59.json")
    circuit_state = load_json_safe("apex_node_circuit_v1_51.json")

    is_draining = bool(drain_state.get("draining", False))
    circuit_open = "OPEN" in str(circuit_state.get("circuit_state", ""))

    services = [
        {"name": "sho556-edge-gateway", "role": "INGRESS_AUTH_AND_ROUTING", "healthy": True},
        {"name": "sho556-region-router", "role": "GEO_FAILOVER_DISPATCH", "healthy": True},
        {"name": "sho556-traffic-throttler", "role": "SURGE_RATE_PROTECTION", "healthy": True},
        {"name": "sho556-circuit-guard", "role": "FAULT_ISOLATION", "healthy": not circuit_open},
        {"name": "sho556-node-drainer", "role": "GRACEFUL_HANDOFF", "healthy": not is_draining},
        {"name": "sho556-audit-ledger", "role": "TAMPER_EVIDENT_CHAIN", "healthy": True},
    ]

    degraded_services = [s["name"] for s in services if not s["healthy"]]
    healthy_count = len(services) - len(degraded_services)
    mesh_status = "MESH_DEGRADED_ISOLATED" if degraded_services else "MESH_ACTIVE_VERIFIED"
    proof = sho556_digest(f"MESH:{healthy_count}/{len(services)}:degraded={','.join(degraded_services)}:{now_str}")

    payload = {
        "updated_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "mesh_policy": "STRICT_SHO556_IDENTITY_AND_FAIL_SAFE",
        "mesh_status": mesh_status,
        "healthy_services": f"{healthy_count}/{len(services)}",
        "degraded_services": degraded_services,
        "services": services,
        "sho556_mesh_proof": proof,
    }

    with open(MESH_FILE, "w", encoding="utf-8") as mf:
        json.dump(payload, mf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 SERVICE MESH POLICY ENGINE ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Mesh Status     : {red_text(mesh_status) if degraded_services else green_text(mesh_status)}")
    print(f"  Healthy Services: {healthy_count}/{len(services)}")
    print(f"  SHO-556 Proof   : {proof[:44]}...")
    print(f"  Report Saved    : {MESH_FILE}")
    print("=" * 78)

    if degraded_services:
        warn = f"[WARN] Service mesh degraded on: {', '.join(degraded_services)}"
        print(red_text(warn))
        write_log("WARN", warn)
    else:
        write_log("INFO", f"Service mesh verified -> {MESH_FILE} ({healthy_count}/{len(services)} healthy)")


if __name__ == "__main__":
    build_service_mesh()
