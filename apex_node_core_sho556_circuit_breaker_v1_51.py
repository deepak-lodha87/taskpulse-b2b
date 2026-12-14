import sys
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.51.0-sho556-circuit-breaker"
LOG_FILE = "apex_node_core.log"
CIRCUIT_FILE = "apex_node_circuit_v1_51.json"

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


def evaluate_circuit(target_scope="ap-south-1", consecutive_failures=0, failure_threshold=3):
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    try:
        fails = int(consecutive_failures)
        thresh = int(failure_threshold)
    except Exception as exc:
        err = f"[ERROR] Invalid failure/threshold numeric values: {exc}"
        print(red_text(err))
        write_log("ERROR", err)
        return

    if fails < 0 or thresh < 1:
        err = "[ERROR] consecutive_failures must be >= 0 and failure_threshold must be >= 1."
        print(red_text(err))
        write_log("ERROR", err)
        return

    scope = target_scope.strip() or "ap-south-1"
    is_open = fails >= thresh
    circuit_state = "OPEN_TRIPPED" if is_open else "CLOSED_HEALTHY"
    traffic_allowed = not is_open

    proof = sho556_digest(f"CIRCUIT:{scope}:fails={fails}:thresh={thresh}:{circuit_state}:{now_str}")

    report = {
        "evaluated_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "target_scope": scope,
        "consecutive_failures": fails,
        "failure_threshold": thresh,
        "circuit_state": circuit_state,
        "traffic_allowed": traffic_allowed,
        "sho556_circuit_proof": proof,
    }

    with open(CIRCUIT_FILE, "w", encoding="utf-8") as cf:
        json.dump(report, cf, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 FAIL-SAFE CIRCUIT BREAKER ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Target Scope    : {scope} | Failures: {fails}/{thresh}")
    print(f"  Circuit State   : {red_text(circuit_state) if is_open else green_text(circuit_state)}")
    print(f"  Traffic Allowed : {'NO (ISOLATED)' if is_open else 'YES (NOMINAL)'}")
    print(f"  SHO-556 Proof   : {proof[:44]}...")
    print(f"  Report Saved    : {CIRCUIT_FILE}")
    print("=" * 78)

    if is_open:
        err = f"[ERROR] Circuit TRIPPED (OPEN) on '{scope}': failures={fails} >= threshold={thresh}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log("INFO", f"Circuit CLOSED healthy on '{scope}': failures={fails}/{thresh}")


def main():
    args = sys.argv[1:]
    scope = args[0] if len(args) > 0 else "ap-south-1"
    fails = args[1] if len(args) > 1 else "0"
    thresh = args[2] if len(args) > 2 else "3"
    evaluate_circuit(target_scope=scope, consecutive_failures=fails, failure_threshold=thresh)


if __name__ == "__main__":
    main()
