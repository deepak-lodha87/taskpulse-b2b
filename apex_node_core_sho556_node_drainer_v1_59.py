import sys
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.59.0-sho556-node-drainer"
LOG_FILE = "apex_node_core.log"
DRAIN_FILE = "apex_node_drain_v1_59.json"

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


def manage_node_drain(node_id="node-ap-south-01", drain_flag="false", fallback_region="ap-south-2"):
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    flag_str = (drain_flag or "false").strip().lower()
    if flag_str not in ("true", "false", "1", "0", "yes", "no"):
        err = f"[ERROR] Invalid drain flag '{drain_flag}'. Use true/false."
        print(red_text(err))
        write_log("ERROR", err)
        return

    is_draining = flag_str in ("true", "1", "yes")
    clean_node = (node_id or "node-ap-south-01").strip()
    clean_fallback = (fallback_region or "ap-south-2").strip()
    state = "DRAINING_SAFE_HANDOFF" if is_draining else "ACTIVE_SERVING"

    proof = sho556_digest(f"DRAIN:{clean_node}:draining={is_draining}:fallback={clean_fallback}:{now_str}")

    payload = {
        "updated_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "node_id": clean_node,
        "draining": is_draining,
        "node_state": state,
        "fallback_region": clean_fallback,
        "sho556_drain_proof": proof,
    }

    with open(DRAIN_FILE, "w", encoding="utf-8") as df:
        json.dump(payload, df, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 GRACEFUL NODE DRAINER ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Node ID         : {clean_node} | Fallback: {clean_fallback}")
    print(f"  Node State      : {red_text(state) if is_draining else green_text(state)}")
    print(f"  SHO-556 Proof   : {proof[:44]}...")
    print(f"  Report Saved    : {DRAIN_FILE}")
    print("=" * 78)

    if is_draining:
        warn = f"[WARN] Node '{clean_node}' set to DRAINING; traffic handoff -> {clean_fallback}"
        print(red_text(warn))
        write_log("WARN", warn)
    else:
        write_log("INFO", f"Node '{clean_node}' ACTIVE_SERVING (fallback={clean_fallback})")


def main():
    args = sys.argv[1:]
    nid = args[0] if len(args) > 0 else "node-ap-south-01"
    dflag = args[1] if len(args) > 1 else "false"
    fb = args[2] if len(args) > 2 else "ap-south-2"
    manage_node_drain(node_id=nid, drain_flag=dflag, fallback_region=fb)


if __name__ == "__main__":
    main()
