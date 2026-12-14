import os
import sys
import json
import time
import hashlib
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.37.0-sho556-gateway-metering"
LOG_FILE = "apex_node_core.log"
LEDGER_FILE = "apex_node_metering_v1_37.json"

PLAN_RATES = {
    "FREE": {"monthly_quota": 500, "rate_per_min": 20, "price_per_1k_units": 0.0},
    "STARTER": {"monthly_quota": 25000, "rate_per_min": 120, "price_per_1k_units": 15.0},
    "PRO": {"monthly_quota": 250000, "rate_per_min": 600, "price_per_1k_units": 10.0},
    "ENTERPRISE": {"monthly_quota": 2000000, "rate_per_min": 3000, "price_per_1k_units": 6.0},
}


def write_log(level, message):
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{stamp}] [{SERVER_NAME}] [{MODULE_VERSION}] [{level}] {message}"
    print(line)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def sho556_digest(material_str):
    """
    Generates a 556-bit digest (139 hex characters) derived from SHA-512 + SHA3-512
    for SHO-556 key/request verification.
    """
    raw = material_str.encode("utf-8")
    h1 = hashlib.sha512(b"SHO556:A:" + raw).hexdigest()
    h2 = hashlib.sha3_512(b"SHO556:B:" + raw).hexdigest()
    combined = h1 + h2
    # 556 bits = 139 hex nibbles (139 * 4 = 556 bits)
    return combined[:139]


def load_ledger():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    default_ledger = {
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "crypto_standard": "SHO-556 (556-bit)",
        "architecture_split": {
            "public_api_layer": "ACTIVE",
            "private_enterprise_core": "ISOLATED",
        },
        "created_at": now_str,
        "updated_at": now_str,
        "currency": "INR",
        "clients": {},
        "request_audit": [],
        "totals": {
            "total_requests_allowed": 0,
            "total_requests_denied": 0,
            "total_units_consumed": 0,
            "estimated_billable_amount": 0.0,
        },
    }

    if not os.path.isfile(LEDGER_FILE):
        return default_ledger

    try:
        with open(LEDGER_FILE, "r", encoding="utf-8") as lf:
            data = json.load(f)
        if not isinstance(data, dict):
            return default_ledger
        data.setdefault("clients", {})
        data.setdefault("request_audit", [])
        data.setdefault("totals", default_ledger["totals"])
        return data
    except Exception as exc:
        write_log("WARN", f"Metering ledger load fallback: {exc}")
        return default_ledger


def save_ledger(ledger):
    ledger["updated_at"] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    ledger["module_version"] = MODULE_VERSION

    clients = ledger.get("clients", {})
    total_units = sum(int(c.get("units_used", 0)) for c in clients.values() if isinstance(c, dict))
    total_amount = round(sum(float(c.get("accrued_amount", 0.0)) for c in clients.values() if isinstance(c, dict)), 2)

    ledger["totals"]["total_units_consumed"] = total_units
    ledger["totals"]["estimated_billable_amount"] = total_amount

    with open(LEDGER_FILE, "w", encoding="utf-8") as lf:
        json.dump(ledger, lf, indent=2, ensure_ascii=False)


def issue_client_key(client_name, plan="STARTER", zone="PUBLIC_API"):
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    clean_plan = plan.strip().upper()
    if clean_plan not in PLAN_RATES:
        clean_plan = "STARTER"

    ledger = load_ledger()
    key_seed = f"{client_name}:{clean_plan}:{zone}:{now_str}:{time.time_ns()}"
    sho_hash = sho556_digest(key_seed)
    api_key = "apx_sho556_" + sho_hash[:24]

    plan_cfg = PLAN_RATES[clean_plan]
    ledger["clients"][api_key] = {
        "api_key": api_key,
        "client_name": client_name.strip(),
        "plan": clean_plan,
        "zone": zone.strip().upper(),
        "sho556_fingerprint": sho_hash,
        "sho556_bits": 556,
        "monthly_quota": plan_cfg["monthly_quota"],
        "rate_per_min": plan_cfg["rate_per_min"],
        "price_per_1k_units": plan_cfg["price_per_1k_units"],
        "requests_count": 0,
        "units_used": 0,
        "accrued_amount": 0.0,
        "window_minute": int(time.time() // 60),
        "window_requests": 0,
        "created_at": now_str,
        "last_seen_at": None,
    }
    save_ledger(ledger)

    print("=" * 78)
    print(f" {SERVER_NAME.upper()} — SHO-556 API KEY ISSUED ({MODULE_VERSION}) ")
    print("=" * 78)
    print(f"  Client / Org    : {client_name} | Plan: {clean_plan} | Zone: {zone}")
    print(f"  API Key         : {api_key}")
    print(f"  SHO-556 (556-b) : {sho_hash[:48]}... (len={len(sho_hash)})")
    print(f"  Quota & Rate    : {plan_cfg['monthly_quota']} req/mo | {plan_cfg['rate_per_min']} req/min")
    print(f"  Rate Card       : {plan_cfg['price_per_1k_units']} {ledger['currency']} per 1,000 units")
    print("=" * 78)
    write_log("INFO", f"Issued SHO-556 API key {api_key} for client '{client_name}' on plan {clean_plan}")


def authorize_and_meter(api_key, endpoint="/v1/tasks/dispatch", units=1, client_ip="127.0.0.1"):
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    ledger = load_ledger()
    clients = ledger.get("clients", {})
    clean_units = max(1, int(units))

    if api_key not in clients:
        ledger["totals"]["total_requests_denied"] += 1
        ledger["request_audit"].append({
            "timestamp": now_str,
            "api_key": api_key,
            "endpoint": endpoint,
            "client_ip": client_ip,
            "status": "DENIED_INVALID_KEY",
            "units": 0,
        })
        save_ledger(ledger)
        print(f"[DENIED] Invalid API key: {api_key}")
        write_log("WARN", f"API request denied for unknown key {api_key} from {client_ip}")
        return

    client = clients[api_key]
    curr_minute = int(time.time() // 60)
    if client.get("window_minute") != curr_minute:
        client["window_minute"] = curr_minute
        client["window_requests"] = 0

    if client["window_requests"] >= client["rate_per_min"]:
        ledger["totals"]["total_requests_denied"] += 1
        ledger["request_audit"].append({
            "timestamp": now_str,
            "api_key": api_key,
            "client_name": client["client_name"],
            "endpoint": endpoint,
            "client_ip": client_ip,
            "status": "DENIED_RATE_LIMIT",
            "units": 0,
        })
        save_ledger(ledger)
        print(f"[DENIED] Rate limit exceeded for {client['client_name']} ({api_key})")
        write_log("WARN", f"Rate limit hit for {api_key} ({client['client_name']})")
        return

    if client["requests_count"] + 1 > client["monthly_quota"]:
        ledger["totals"]["total_requests_denied"] += 1
        ledger["request_audit"].append({
            "timestamp": now_str,
            "api_key": api_key,
            "client_name": client["client_name"],
            "endpoint": endpoint,
            "client_ip": client_ip,
            "status": "DENIED_QUOTA_EXCEEDED",
            "units": 0,
        })
        save_ledger(ledger)
        print(f"[DENIED] Monthly quota reached for {client['client_name']} ({api_key})")
        write_log("WARN", f"Monthly quota exceeded for {api_key} ({client['client_name']})")
        return

    req_sig = sho556_digest(f"{api_key}:{endpoint}:{clean_units}:{now_str}:{time.time_ns()}")
    client["window_requests"] += 1
    client["requests_count"] += 1
    client["units_used"] += clean_units
    client["last_seen_at"] = now_str
    client["accrued_amount"] = round((client["units_used"] / 1000.0) * float(client["price_per_1k_units"]), 2)

    ledger["totals"]["total_requests_allowed"] += 1
    ledger["request_audit"].append({
        "timestamp": now_str,
        "api_key": api_key,
        "client_name": client["client_name"],
        "endpoint": endpoint,
        "client_ip": client_ip,
        "status": "ALLOWED",
        "units": clean_units,
        "sho556_sig_prefix": req_sig[:24],
    })
    save_ledger(ledger)

    print("=" * 78)
    print(f" {SERVER_NAME.upper()} — SHO-556 API GATEWAY & METERING ({MODULE_VERSION}) ")
    print("=" * 78)
    print(f"  Client / Plan   : {client['client_name']} [{client['plan']}] | Zone: {client['zone']}")
    print(f"  Request Route   : {endpoint} (IP: {client_ip}) -> ALLOWED")
    print(f"  SHO-556 Proof   : {req_sig[:44]}...")
    print(f"  Usage & Quota   : {client['requests_count']}/{client['monthly_quota']} req | Units: {client['units_used']} (+{clean_units})")
    print(f"  Metered Bill    : {client['accrued_amount']} {ledger['currency']} (@ {client['price_per_1k_units']}/1k units)")
    print("=" * 78)
    write_log(
        "INFO",
        f"API ALLOWED | client={client['client_name']} | route={endpoint} | units=+{clean_units} | bill={client['accrued_amount']} {ledger['currency']}",
    )


def show_metering_summary():
    ledger = load_ledger()
    totals = ledger.get("totals", {})
    clients = ledger.get("clients", {})
    print("=" * 78)
    print(f" {SERVER_NAME.upper()} — SHO-556 REVENUE & USAGE LEDGER ({MODULE_VERSION}) ")
    print("=" * 78)
    print(f"  Crypto Standard : {ledger.get('crypto_standard')}")
    print(
        f"  Global Totals   : Allowed={totals.get('total_requests_allowed', 0)} | "
        f"Denied={totals.get('total_requests_denied', 0)} | Units={totals.get('total_units_consumed', 0)}"
    )
    print(f"  Est. Metered Rev: {totals.get('estimated_billable_amount', 0.0)} {ledger.get('currency', 'INR')}")
    print("-" * 78)
    for k, c in clients.items():
        if not isinstance(c, dict):
            continue
        print(
            f"  • {c.get('client_name')} [{c.get('plan')}] | Key={k[:26]}... | "
            f"Req={c.get('requests_count')}/{c.get('monthly_quota')} | Units={c.get('units_used')} | Bill={c.get('accrued_amount')} {ledger.get('currency', 'INR')}"
        )
    print("=" * 78)


def main():
    args = sys.argv[1:]
    if not args or args[0].lower() in ("summary", "status", "ledger"):
        show_metering_summary()
        return

    cmd = args[0].lower()
    if cmd == "issue":
        cname = args[1] if len(args) > 1 else "Partner-Org-01"
        plan = args[2] if len(args) > 2 else "STARTER"
        zone = args[3] if len(args) > 3 else "PUBLIC_API"
        issue_client_key(cname, plan=plan, zone=zone)
    elif cmd == "req":
        api_key = args[1] if len(args) > 1 else ""
        endpoint = args[2] if len(args) > 2 else "/v1/tasks/dispatch"
        units = int(args[3]) if len(args) > 3 and args[3].isdigit() else 1
        ip = args[4] if len(args) > 4 else "10.20.30.40"
        authorize_and_meter(api_key, endpoint=endpoint, units=units, client_ip=ip)
    else:
        show_metering_summary()


if __name__ == "__main__":
    main()
