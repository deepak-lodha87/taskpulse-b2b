import os
import json
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.164.0-sho556-maintenance-package-audit-index"
LOG_FILE = "apex_node_core.log"
AUDIT_INDEX_FILE = "apex_node_maintenance_package_audit_index_v1_164.json"

PACKAGE_ARTIFACTS = [
    {"version": "v1.157", "name": "package_manifest", "path": "apex_node_maintenance_package_v1_157.json", "expected_gate": "PASS"},
    {"version": "v1.158", "name": "package_run_report", "path": "apex_node_maintenance_package_run_v1_158.json", "expected_gate": "PASS"},
    {"version": "v1.159", "name": "package_final_report", "path": "apex_node_maintenance_package_final_v1_159.json", "expected_gate": "PASS"},
    {"version": "v1.160", "name": "package_snapshot", "path": "apex_node_maintenance_package_snapshot_v1_160.json", "expected_gate": "PASS"},
    {"version": "v1.161", "name": "snapshot_verify", "path": "apex_node_maintenance_package_snapshot_verify_v1_161.json", "expected_gate": "PASS"},
    {"version": "v1.162", "name": "status_summary", "path": "apex_node_maintenance_package_status_v1_162.json", "expected_gate": "PASS"},
    {"version": "v1.163", "name": "health_gate", "path": "apex_node_maintenance_package_health_gate_v1_163.json", "expected_gate": "PASS"},
]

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
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass


def sho556_digest(material_str):
    raw = material_str.encode("utf-8")
    h1 = hashlib.sha512(b"SHO556:A:" + raw).hexdigest()
    h2 = hashlib.sha3_512(b"SHO556:B:" + raw).hexdigest()
    return (h1 + h2)[:139]


def file_sha256_safe(path):
    if not os.path.isfile(path):
        return None
    try:
        h = hashlib.sha256()
        with open(path, "rb") as f:
            while True:
                chunk = f.read(65536)
                if not chunk:
                    break
                h.update(chunk)
        return h.hexdigest()
    except Exception:
        return None


def inspect_artifact(entry):
    path = entry["path"]
    expected_gate = entry["expected_gate"]
    fhash = file_sha256_safe(path)

    if fhash is None:
        return {
            "version": entry["version"],
            "name": entry["name"],
            "path": path,
            "present": False,
            "gate_result": "MISSING",
            "status": "MISSING_FILE",
            "sha256": None,
            "ok": False,
        }

    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            return {
                "version": entry["version"],
                "name": entry["name"],
                "path": path,
                "present": True,
                "gate_result": "INVALID",
                "status": "INVALID_JSON_OBJECT",
                "sha256": fhash,
                "ok": False,
            }
        gate = str(data.get("gate_result", ""))
        status = str(data.get("status", ""))
        ok = (gate == expected_gate)
        return {
            "version": entry["version"],
            "name": entry["name"],
            "path": path,
            "present": True,
            "gate_result": gate or "UNKNOWN",
            "status": status or "UNKNOWN",
            "sha256": fhash,
            "ok": ok,
        }
    except Exception as e:
        return {
            "version": entry["version"],
            "name": entry["name"],
            "path": path,
            "present": True,
            "gate_result": "ERROR",
            "status": f"PARSE_ERROR({e})",
            "sha256": fhash,
            "ok": False,
        }


def build_package_audit_index():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")

    entries = []
    reasons = []
    ok_count = 0

    for item in PACKAGE_ARTIFACTS:
        info = inspect_artifact(item)
        entries.append(info)
        if info["ok"]:
            ok_count += 1
        else:
            reasons.append(f"{info['version']}:{info['path']}({info['gate_result']}:{info['status']})")

    total = len(PACKAGE_ARTIFACTS)
    gate_result = "PASS" if len(reasons) == 0 else "FAIL"
    index_status = (
        "MAINTENANCE_PACKAGE_AUDIT_INDEX_PASS_HIGH_ASSURANCE"
        if gate_result == "PASS"
        else "MAINTENANCE_PACKAGE_AUDIT_INDEX_FAIL_SAFE"
    )
    index_digest = sho556_digest(
        f"MAINT_PKG_AUDIT_IDX:{gate_result}:{index_status}:{ok_count}/{total}:{len(reasons)}:{now_str}"
    )

    short_guide = {
        "run_command": "python3 apex_node_core_sho556_maintenance_package_audit_index_v1_164.py",
        "check_result": "Look for Gate Result : PASS and Artifacts OK : 7/7",
        "on_fail": "Check reasons list, run missing/failed step from v1.157..v1.163, then re-run v1.164.",
    }

    index_doc = {
        "indexed_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "assurance_mode": "GLOBAL_ORIGINAL_HIGH_ASSURANCE_FAIL_SAFE",
        "gate_result": gate_result,
        "status": index_status,
        "artifacts_ok": f"{ok_count}/{total}",
        "reason_count": len(reasons),
        "reasons": reasons,
        "short_guide": short_guide,
        "entries": entries,
        "sho556_maintenance_package_audit_index_digest": index_digest,
    }

    with open(AUDIT_INDEX_FILE, "w", encoding="utf-8") as af:
        json.dump(index_doc, af, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f"{CYAN}{BOLD} {SERVER_NAME.upper()} — SHO-556 MAINTENANCE PACKAGE AUDIT INDEX ({MODULE_VERSION}) {RESET}")
    print("=" * 78)
    print(f"  Gate Result     : {green_text(gate_result) if gate_result == 'PASS' else red_text(gate_result)}")
    print(f"  Index Status    : {green_text(index_status) if gate_result == 'PASS' else red_text(index_status)}")
    print(f"  Artifacts OK    : {ok_count}/{total}")
    print(f"  Reasons Count   : {len(reasons)}")
    print(f"  Audit Saved     : {AUDIT_INDEX_FILE}")
    print("=" * 78)

    if gate_result == "FAIL":
        err = f"[ERROR] Maintenance package audit index failed -> {reasons}"
        print(red_text(err))
        write_log("ERROR", err)
    else:
        write_log(
            "INFO",
            f"Maintenance package audit index PASS ({ok_count}/{total}) -> {AUDIT_INDEX_FILE}",
        )


if __name__ == "__main__":
    build_package_audit_index()
