import os
import glob
import json
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.202a-sho556-error-auditor"
LOG_FILE = "apex_node_core.log"
AUDIT_REPORT_FILE = "apex_node_core_error_audit_report.json"

RED = "\033[91m"
GREEN = "\033[92m"
YELLOW = "\033[93m"
CYAN = "\033[96m"
BOLD = "\033[1m"
RESET = "\033[0m"


def load_json_safe(path):
    if not os.path.isfile(path):
        return None, "FILE_NOT_FOUND"
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            return data, "OK"
        return None, "INVALID_JSON_ROOT"
    except Exception as exc:
        return None, f"JSON_PARSE_ERROR:{exc}"


def audit_apex_node_errors():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    findings = []

    expected_chain = [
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

    for ver, fname in expected_chain:
        data, state = load_json_safe(fname)
        if data is None:
            findings.append({
                "source": "CHAIN_CHECK",
                "version": ver,
                "file": fname,
                "issue": state,
                "reasons": [state],
            })
        else:
            gate = str(data.get("gate_result", ""))
            reasons = data.get("reasons", [])
            if gate != "PASS" or len(reasons) > 0:
                findings.append({
                    "source": "CHAIN_CHECK",
                    "version": ver,
                    "file": fname,
                    "issue": f"GATE_{gate or 'UNKNOWN'}",
                    "status": data.get("status", ""),
                    "reasons": reasons,
                })

    all_json = sorted(glob.glob("apex_node_*.json"))
    checked_set = {f for _, f in expected_chain}
    for jpath in all_json:
        if jpath in checked_set:
            continue
        data, state = load_json_safe(jpath)
        if data is None:
            findings.append({
                "source": "EXTRA_JSON",
                "version": str(data.get("module_version", "")) if isinstance(data, dict) else "",
                "file": jpath,
                "issue": state,
                "reasons": [state],
            })
        else:
            gate = str(data.get("gate_result", ""))
            reasons = data.get("reasons", [])
            if gate == "FAIL" or len(reasons) > 0:
                findings.append({
                    "source": "EXTRA_JSON",
                    "version": str(data.get("module_version", "")),
                    "file": jpath,
                    "issue": f"GATE_{gate or 'UNKNOWN'}",
                    "status": data.get("status", ""),
                    "reasons": reasons,
                })

    log_errors = []
    if os.path.isfile(LOG_FILE):
        try:
            with open(LOG_FILE, "r", encoding="utf-8", errors="replace") as lf:
                for idx, line in enumerate(lf, start=1):
                    up = line.upper()
                    if "[ERROR]" in up or "[WARN]" in up or "[CRITICAL]" in up:
                        log_errors.append({"line": idx, "text": line.strip()})
        except Exception as exc:
            log_errors.append({"line": 0, "text": f"LOG_READ_ERROR:{exc}"})

    audit_doc = {
        "audited_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "total_issues_found": len(findings),
        "total_log_warnings_or_errors": len(log_errors),
        "chain_or_json_issues": findings,
        "recent_log_errors": log_errors[-20:],
    }

    with open(AUDIT_REPORT_FILE, "w", encoding="utf-8") as af:
        json.dump(audit_doc, af, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — FULL ERROR & GAP AUDITOR ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  JSON/Chain Issues : {RED + BOLD if findings else GREEN}{len(findings)}{RESET}")
    print(f"  Log Err/Warn Lines: {YELLOW + BOLD if log_errors else GREEN}{len(log_errors)}{RESET}")
    print(f"  Audit Report Saved: {AUDIT_REPORT_FILE}")
    print("=" * 78)

    if not findings and not log_errors:
        print(f"{GREEN}कोई बाकी एरर या मिसिंग चेन फ़ाइल नहीं मिली। सब ठीक है।{RESET}")
    else:
        for i, item in enumerate(findings, start=1):
            print(f"{RED}{BOLD}[{i}] {item.get('version') or 'JSON'} -> {item['file']} ({item['issue']}){RESET}")
            if item.get("reasons"):
                print(f"    Reasons: {item['reasons']}")
        if log_errors:
            print(f"\n{YELLOW}{BOLD}--- Latest Log Errors/Warnings (Last 10) ---{RESET}")
            for le in log_errors[-10:]:
                print(f"  L{le['line']}: {le['text']}")


if __name__ == "__main__":
    audit_apex_node_errors()
