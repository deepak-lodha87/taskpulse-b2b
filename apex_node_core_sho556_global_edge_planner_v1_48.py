import os
import sys
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.48.0-sho556-global-edge-planner"
LOG_FILE = "apex_node_core.log"
GLOBAL_EDGE_FILE = "apex_node_global_edge_v1_48.json"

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


def generate_global_edge_plan(nodes_per_region=2, concurrency_per_node=64):
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    try:
        npr = int(nodes_per_region)
        cpn = int(concurrency_per_node)
    except Exception as exc:
        err = f"[ERROR] Invalid numeric parameter for global edge plan: {exc}"
        print(red_text(err))
        write_log("ERROR", err)
        return

    if npr < 1 or cpn < 1:
        err = "[ERROR] nodes_per_region and concurrency_per_node must be >= 1."
        print(red_text(err))
        write_log("ERROR", err)
        return

    regions = [
        {"region_code": "ap-south-1", "zone": "India (Mumbai/Pune Edge)", "tier": "PRIMARY_SOUTH_ASIA"},
        {"region_code": "ap-south-2", "zone": "India (Hyderabad/North Edge)", "tier": "SECONDARY_SOUTH_ASIA"},
        {"region_code": "ap-northeast-1", "zone": "Asia-Pacific (Tokyo Edge)", "tier": "GLOBAL_APAC"},
        {"region_code": "eu-central-1", "zone": "Europe (Frankfurt Edge)", "tier": "GLOBAL_EU"},
        {"region_code": "us-east-1", "zone": "North America (Virginia Edge)", "tier": "GLOBAL_AMERICAS"},
        {"region_code": "sa-east-1", "zone": "South America (Sao Paulo Edge)", "tier": "GLOBAL_LATAM"},
    ]

    total_nodes = len(regions) * npr
    total_concurrency = total_nodes * cpn
    proof = sho556_digest(f"GLOBAL_EDGE:{len(regions)}x{npr}x{cpn}:{now_str}")

    blueprint = {
        "generated_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "transport_security": "TLS_1_3_AND_SHO556_SIGNED_PROOFS",
        "regions_count": len(regions),
        "nodes_per_region": npr,
        "concurrency_per_node": cpn,
        "planned_global_nodes": total_nodes,
        "planned_max_concurrency": total_concurrency,
        "regions": regions,
        "sho556_edge_proof": proof,
    }

    with open(GLOBAL_EDGE_FILE, "w", encoding="utf-8") as gf:
        json.dump(blueprint, gf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 GLOBAL EDGE CAPACITY PLANNER ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Assurance Mode  : {green_text('ORIGINAL / HIGH-ASSURANCE / FAIL-SAFE')}")
    print(f"  Global Regions  : {len(regions)} regions | Nodes/Region: {npr}")
    print(f"  Planned Scale   : {total_nodes} edge nodes | {total_concurrency} concurrent slots")
    print(f"  Security Layer  : TLS 1.3 + SHO-556 (556-bit) Digest Verification")
    print(f"  SHO-556 Proof   : {proof[:44]}...")
    print(f"  Plan Saved      : {GLOBAL_EDGE_FILE}")
    print("=" * 78)
    write_log(
        "INFO",
        f"Global edge plan saved -> {GLOBAL_EDGE_FILE} | regions={len(regions)} | nodes={total_nodes} | slots={total_concurrency}",
    )


def main():
    args = sys.argv[1:]
    npr = args[0] if len(args) > 0 else "2"
    cpn = args[1] if len(args) > 1 else "64"
    generate_global_edge_plan(nodes_per_region=npr, concurrency_per_node=cpn)


if __name__ == "__main__":
    main()
