import os
import re
import glob
import json
import ast
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.202c-sho556-zero-to-now-scanner"
LOG_FILE = "apex_node_core.log"
REPORT_FILE = "apex_node_zero_to_now_error_scan.json"

RED = "\033[91m"
GREEN = "\033[92m"
YELLOW = "\033[93m"
CYAN = "\033[96m"
BOLD = "\033[1m"
RESET = "\033[0m"


def extract_ver_num(name):
    m = re.search(r"v(\d+)(?:_(\d+))?", name)
    if not m:
        return (999999, 999999, name)
    maj = int(m.group(1))
    min_v = int(m.group(2)) if m.group(2) else 0
    return (maj, min_v, name)


def scan_zero_to_now():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    py_files = sorted(glob.glob("apex_node_*.py"), key=extract_ver_num)
    json_files = sorted(glob.glob("apex_node_*.json"), key=extract_ver_num)

    py_issues = []
    for p in py_files:
        try:
            src = open(p, encoding="utf-8", errors="replace").read()
            ast.parse(src, filename=p)
        except SyntaxError as se:
            py_issues.append({
                "type": "PYTHON_SYNTAX_ERROR",
                "file": p,
                "line": se.lineno,
                "detail": str(se.msg),
            })
        except Exception as exc:
            py_issues.append({
                "type": "PYTHON_READ_ERROR",
                "file": p,
                "detail": str(exc),
            })

    json_issues = []
    for j in json_files:
        if j == REPORT_FILE:
            continue
        try:
            data = json.load(open(j, encoding="utf-8"))
        except Exception as exc:
            json_issues.append({
                "type": "JSON_PARSE_ERROR",
                "file": j,
                "detail": str(exc),
            })
            continue

        if not isinstance(data, dict):
            json_issues.append({
                "type": "INVALID_JSON_ROOT",
                "file": j,
                "root_type": type(data).__name__,
            })
            continue

        gate = str(data.get("gate_result", ""))
        reasons = data.get("reasons", [])
        if gate == "FAIL" or (isinstance(reasons, list) and len(reasons) > 0):
            json_issues.append({
                "type": f"JSON_GATE_{gate or 'UNKNOWN'}",
                "file": j,
                "module_version": data.get("module_version", ""),
                "status": data.get("status", ""),
                "reasons": reasons,
            })

    log_issues = []
    if os.path.isfile(LOG_FILE):
        with open(LOG_FILE, encoding="utf-8", errors="replace") as lf:
            for idx, line in enumerate(lf, start=1):
                up = line.upper()
                if "[ERROR]" in up or "[WARN]" in up or "[CRITICAL]" in up:
                    log_issues.append({"line": idx, "text": line.strip()})

    total_code_json_issues = len(py_issues) + len(json_issues)
    summary = {
        "scanned_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "total_py_modules_found": len(py_files),
        "total_json_files_found": len([x for x in json_files if x != REPORT_FILE]),
        "python_issues_count": len(py_issues),
        "json_issues_count": len(json_issues),
        "log_error_warn_lines_count": len(log_issues),
        "python_issues": py_issues,
        "json_issues": json_issues,
        "all_log_errors_warnings": log_issues,
    }
    open(REPORT_FILE, "w", encoding="utf-8").write(json.dumps(summary, indent=2, ensure_ascii=False))

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — ZERO TO NOW FULL ERROR SCAN ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  PY Modules Scanned : {len(py_files)} | PY Syntax/Read Issues : {RED + BOLD if py_issues else GREEN}{len(py_issues)}{RESET}")
    print(f"  JSON Files Scanned : {len([x for x in json_files if x != REPORT_FILE])} | JSON Gate/Root Issues : {RED + BOLD if json_issues else GREEN}{len(json_issues)}{RESET}")
    print(f"  Log Err/Warn Lines : {YELLOW + BOLD if log_issues else GREEN}{len(log_issues)}{RESET}")
    print(f"  Full Report Saved  : {REPORT_FILE}")
    print("=" * 78)

    if total_code_json_issues == 0:
        print(f"{GREEN}{BOLD}सभी .py और .json फ़ाइलों में कोई सक्रिय एरर या FAIL स्टेट नहीं बचा है।{RESET}")
    else:
        for item in py_issues + json_issues:
            print(f"{RED}{BOLD}- [{item['type']}] {item['file']}{RESET}")
            if item.get("reasons"):
                print(f"    Reasons: {item['reasons']}")
            elif item.get("detail"):
                print(f"    Detail : {item['detail']}")

    if log_issues:
        print(f"\n{YELLOW}{BOLD}--- Log Errors/Warnings ({len(log_issues)}) ---{RESET}")
        for litem in log_issues:
            print(f"  L{litem['line']}: {litem['text']}")


if __name__ == "__main__":
    scan_zero_to_now()
