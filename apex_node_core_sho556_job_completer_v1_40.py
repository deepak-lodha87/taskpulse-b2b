import os
import sys
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.40.0-sho556-job-completer"
LOG_FILE = "apex_node_core.log"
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
        msg = f"[ERROR] Failed to parse '{path}': {exc}"
        print(red_text(msg))
        write_log("ERROR", msg)
        return None


def save_json_dict(path, payload):
    with open(path, "w", encoding="utf-8") as f:
        json.dump(payload, f, indent=2, ensure_ascii=False)


def complete_job(job_id=None, outcome="COMPLETED", latency_ms=142):
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    clean_outcome = outcome.strip().upper()
    if clean_outcome not in ("COMPLETED", "FAILED"):
        clean_outcome = "COMPLETED"
    clean_latency = max(1, int(latency_ms))

    dispatch_data = load_json_dict(DISPATCH_FILE)
    if dispatch_data is None:
        msg = f"[ERROR] {DISPATCH_FILE} not found or invalid. Run v1.39 first."
        print(red_text(msg))
        write_log("ERROR", msg)
        return

    cluster_data = load_json_dict(CLUSTER_FILE)
    if cluster_data is None:
        msg = f"[ERROR] {CLUSTER_FILE} not found or invalid. Run v1.36 first."
        print(red_text(msg))
        write_log("ERROR", msg)
        return

    jobs = dispatch_data.get("jobs", [])
    if not isinstance(jobs, list) or not jobs:
        msg = "[ERROR] No dispatched jobs found in dispatch ledger."
        print(red_text(msg))
        write_log("ERROR", msg)
        return

    target_job = None
    if job_id and job_id.strip().lower() not in ("latest", "last"):
        wanted = job_id.strip()
        for item in reversed(jobs):
            if isinstance(item, dict) and str(item.get("job_id", "")) == wanted:
                target_job = item
                break
        if target_job is None:
            msg = f"[ERROR] Job ID '{wanted}' not found in {DISPATCH_FILE}."
            print(red_text(msg))
            write_log("ERROR", msg)
            return
    else:
        for item in reversed(jobs):
            if isinstance(item, dict) and item.get("status") == "DISPATCHED":
                target_job = item
                break
        if target_job is None:
            msg = "[ERROR] No active DISPATCHED job left to settle."
            print(red_text(msg))
            write_log("ERROR", msg)
            return

    if target_job.get("status") != "DISPATCHED":
        msg = f"[ERROR] Job '{target_job.get('job_id')}' is already in state '{target_job.get('status')}'."
        print(red_text(msg))
        write_log("ERROR", msg)
        return

    jid = target_job.get("job_id")
    nid = target_job.get("target_node_id")
    proof = sho556_digest(f"{jid}:{nid}:{clean_outcome}:{clean_latency}:{now_str}")

    target_job["status"] = clean_outcome
    target_job["settled_at"] = now_str
    target_job["latency_ms"] = clean_latency
    target_job["sho556_completion_proof"] = proof

    nodes = cluster_data.get("nodes", {})
    released_to = "N/A"
    if isinstance(nodes, dict) and nid in nodes and isinstance(nodes[nid], dict):
        prev_load = max(0, int(nodes[nid].get("active_load", 0)))
        new_load = max(0, prev_load - 1)
        nodes[nid]["active_load"] = new_load
        nodes[nid]["last_heartbeat"] = now_str
        released_to = f"{new_load}/{nodes[nid].get('max_concurrency', 1)}"

    cluster_data["updated_at"] = now_str
    dispatch_data["updated_at"] = now_str

    save_json_dict(DISPATCH_FILE, dispatch_data)
    save_json_dict(CLUSTER_FILE, cluster_data)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 JOB COMPLETER & LOAD RELEASE ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Job ID          : {jid} -> {green_text(clean_outcome) if clean_outcome == 'COMPLETED' else red_text(clean_outcome)}")
    print(f"  Latency         : {clean_latency} ms | Settled At: {now_str}")
    print(f"  Target Node     : {nid} | Updated Load: {released_to}")
    print(f"  SHO-556 Proof   : {proof[:44]}...")
    print("=" * 78)

    log_level = "INFO" if clean_outcome == "COMPLETED" else "ERROR"
    write_log(
        log_level,
        f"SETTLED {jid} outcome={clean_outcome} latency={clean_latency}ms node={nid} load={released_to}",
    )


def main():
    args = sys.argv[1:]
    job_id = args[0] if len(args) > 0 else "latest"
    outcome = args[1] if len(args) > 1 else "COMPLETED"
    latency = int(args[2]) if len(args) > 2 and args[2].isdigit() else 142
    complete_job(job_id=job_id, outcome=outcome, latency_ms=latency)


if __name__ == "__main__":
    main()
