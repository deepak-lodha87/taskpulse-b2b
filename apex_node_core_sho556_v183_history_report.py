import os
import json
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.202b-sho556-v183-history"
LOG_FILE = "apex_node_core.log"
HISTORY_FILE = "apex_node_v183_to_v202_history.json"

STEPS_183_TO_202 = [
    ("v1.183", "apex_node_maintenance_package_baseline_v1_183.json"),
    ("v1.184", "apex_node_maintenance_package_baseline_verify_v1_184.json"),
    ("v1.185", "apex_node_maintenance_package_release_manifest_v1_185.json"),
    ("v1.186", "apex_node_maintenance_package_release_verify_v1_186.json"),
    ("v1.187", "apex_node_maintenance_package_final_gate_v1_187.json"),
    ("v1.188", "apex_node_maintenance_package_final_gate_verify_v1_188.json"),
    ("v1.189", "apex_node_maintenance_package_post_gate_guard_v1_189.json"),
    ("v1.190", "apex_node_maintenance_package_post_gate_verify_v1_190.json"),
    ("v1.191", "apex_node_maintenance_package_final_cert_v1_191.json"),
    ("v1.192", "apex_node_maintenance_package_final_cert_verify_v1_192.json"),
    ("v1.193", "apex_node_maintenance_package_final_archive_index_v1_193.json"),
    ("v1.194", "apex_node_maintenance_package_final_archive_verify_v1_194.json"),
    ("v1.195", "apex_node_maintenance_package_final_seal_v1_195.json"),
    ("v1.196", "apex_node_maintenance_package_final_seal_verify_v1_196.json"),
    ("v1.197", "apex_node_maintenance_package_release_handoff_v1_197.json"),
    ("v1.198", "apex_node_maintenance_package_release_cert_v1_198.json"),
    ("v1.199", "apex_node_maintenance_package_release_cert_verify_v1_199.json"),
    ("v1.200", "apex_node_maintenance_package_milestone_close_v1_200.json"),
    ("v1.201", "apex_node_maintenance_package_milestone_close_verify_v1_201.json"),
    ("v1.202", "apex_node_maintenance_package_post_close_guard_v1_202.json"),
]


def inspect_path(path):
    if not os.path.isfile(path):
        return "MISSING", []
    try:
        data = json.load(open(path, encoding="utf-8"))
        if not isinstance(data, dict):
            return "INVALID_JSON_ROOT", ["INVALID_JSON_ROOT"]
        gate = str(data.get("gate_result", "UNKNOWN"))
        reasons = data.get("reasons", [])
        return gate, reasons if isinstance(reasons, list) else [str(reasons)]
    except Exception as exc:
        return "JSON_PARSE_ERROR", [str(exc)]


def run_history():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    step_rows = []
    for ver, fname in STEPS_183_TO_202:
        state, reasons = inspect_path(fname)
        step_rows.append({
            "version": ver,
            "file": fname,
            "state": state,
            "reasons": reasons,
        })

    logged_183_plus = []
    if os.path.isfile(LOG_FILE):
        with open(LOG_FILE, encoding="utf-8", errors="replace") as lf:
            for idx, line in enumerate(lf, start=1):
                up = line.upper()
                if "[ERROR]" in up or "[WARN]" in up or "[CRITICAL]" in up:
                    if any(f"V1.{n}" in up or f"V1_{n}" in up for n in range(183, 205)):
                        logged_183_plus.append({"line": idx, "text": line.strip()})

    out_doc = {
        "generated_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "scope": "v1.183 to v1.202",
        "steps_183_to_202": step_rows,
        "logged_errors_v183_plus": logged_183_plus,
    }
    open(HISTORY_FILE, "w", encoding="utf-8").write(json.dumps(out_doc, indent=2, ensure_ascii=False))

    print(f"=== {SERVER_NAME} : v1.183 -> v1.202 HISTORY & ERRORS ===")
    for r in step_rows:
        mark = "OK/PASS" if r["state"] == "PASS" else r["state"]
        extra = f" -> {r['reasons']}" if r["reasons"] else ""
        print(f"  {r['version']} | {mark} | {r['file']}{extra}")

    print(f"\n=== LOG ERRORS/WARNINGS FOR v1.183+ ({len(logged_183_plus)}) ===")
    for item in logged_183_plus:
        print(f"  L{item['line']}: {item['text']}")
    print(f"\nSaved history JSON: {HISTORY_FILE}")


if __name__ == "__main__":
    run_history()
