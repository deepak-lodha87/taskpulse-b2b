import os
import json
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.38.0-sho556-audit-telemetry"
LOG_FILE = "apex_node_core.log"
LEDGER_FILE = "apex_node_metering_v1_37.json"
CLUSTER_FILE = "apex_node_cluster_v1_36.json"
TELEMETRY_FILE = "apex_node_sho556_telemetry_v1_38.json"


def write_log(level, message):
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{stamp}] [{SERVER_NAME}] [{MODULE_VERSION}] [{level}] {message}"
    print(line)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def read_json_safe(path):
    if not os.path.isfile(path):
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as exc:
        return {"_error": str(exc)}


def build_telemetry_report():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    ledger = read_json_safe(LEDGER_FILE) or {}
    cluster = read_json_safe(CLUSTER_FILE) or {}

    clients = ledger.get("clients", {}) if isinstance(ledger.get("clients"), dict) else {}
    audit_list = ledger.get("request_audit", []) if isinstance(ledger.get("request_audit"), list) else []
    totals = ledger.get("totals", {}) if isinstance(ledger.get("totals"), dict) else {}
    nodes = cluster.get("nodes", {}) if isinstance(cluster.get("nodes"), dict) else {}

    denied_reasons = {}
    for entry in audit_list:
        if not isinstance(entry, dict):
            continue
        st = str(entry.get("status", "UNKNOWN"))
        if st.startswith("DENIED"):
            denied_reasons[st] = denied_reasons.get(st, 0) + 1

    client_breakdown = []
    for key, c in clients.items():
        if not isinstance(c, dict):
            continue
        quota = max(1, int(c.get("monthly_quota", 1)))
        used_req = int(c.get("requests_count", 0))
        quota_pct = round((used_req / quota) * 100.0, 2)
        client_breakdown.append({
            "client_name": c.get("client_name", "unknown"),
            "plan": c.get("plan", "FREE"),
            "zone": c.get("zone", "PUBLIC_API"),
            "key_prefix": str(key)[:24],
            "requests_used": used_req,
            "monthly_quota": quota,
            "quota_used_pct": quota_pct,
            "units_used": int(c.get("units_used", 0)),
            "accrued_amount": float(c.get("accrued_amount", 0.0)),
            "last_seen_at": c.get("last_seen_at"),
        })

    online_nodes = sum(1 for n in nodes.values() if isinstance(n, dict) and n.get("status") == "ONLINE")

    report = {
        "generated_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "cluster_summary": {
            "cluster_name": cluster.get("cluster_name", "uninitialized"),
            "scale_mode": cluster.get("scale_mode", "DISTRIBUTED_READY"),
            "total_nodes": len(nodes),
            "online_nodes": online_nodes,
        },
        "metering_summary": {
            "currency": ledger.get("currency", "INR"),
            "total_clients": len(client_breakdown),
            "total_requests_allowed": int(totals.get("total_requests_allowed", 0)),
            "total_requests_denied": int(totals.get("total_requests_denied", 0)),
            "total_units_consumed": int(totals.get("total_units_consumed", 0)),
            "estimated_billable_amount": float(totals.get("estimated_billable_amount", 0.0)),
            "denied_breakdown": denied_reasons,
        },
        "clients": client_breakdown,
        "recent_audit": audit_list[-15:],
    }

    with open(TELEMETRY_FILE, "w", encoding="utf-8") as tf:
        json.dump(report, tf, indent=2, ensure_ascii=False)

    m = report["metering_summary"]
    print("=" * 78)
    print(f" {SERVER_NAME.upper()} — SHO-556 AUDIT & TELEMETRY ({MODULE_VERSION}) ")
    print("=" * 78)
    print(f"  Cluster Mesh    : {report['cluster_summary']['cluster_name']} | Nodes={online_nodes}/{len(nodes)} ONLINE")
    print(f"  Clients Tracked : {m['total_clients']} | Currency: {m['currency']}")
    print(f"  Requests        : Allowed={m['total_requests_allowed']} | Denied={m['total_requests_denied']}")
    print(f"  Units & Revenue : Units={m['total_units_consumed']} | Est. Billable={m['estimated_billable_amount']} {m['currency']}")
    print(f"  Telemetry Saved : {TELEMETRY_FILE}")
    print("=" * 78)
    write_log(
        "INFO",
        f"SHO-556 telemetry generated -> {TELEMETRY_FILE} | clients={m['total_clients']} | allowed={m['total_requests_allowed']} | rev={m['estimated_billable_amount']} {m['currency']}",
    )


if __name__ == "__main__":
    build_telemetry_report()
