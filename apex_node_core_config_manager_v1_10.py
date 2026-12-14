import os
import sys
import json
import datetime

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.10.0-config-manager"
LOG_FILE = "apex_node_core.log"
CONFIG_FILE = "apex_node_config_v1_10.json"

DEFAULT_CONFIG = {
    "server_name": SERVER_NAME,
    "module_version": MODULE_VERSION,
    "isolation_mode": "STANDALONE_CORE",
    "max_batch_limit": 5,
    "low_disk_threshold_mb": 50,
    "audit_recent_lines": 5,
    "default_dispatch_command": "ping",
}


def write_log(level, message):
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{stamp}] [{SERVER_NAME}] [{MODULE_VERSION}] [{level}] {message}"
    print(line)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def parse_typed_value(raw_val):
    lower = raw_val.strip().lower()
    if lower == "true":
        return True
    if lower == "false":
        return False
    try:
        return int(raw_val)
    except ValueError:
        pass
    try:
        return float(raw_val)
    except ValueError:
        pass
    return raw_val


def load_or_init_config():
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    if not os.path.isfile(CONFIG_FILE):
        cfg = dict(DEFAULT_CONFIG)
        cfg["created_at"] = now_str
        cfg["updated_at"] = now_str
        with open(CONFIG_FILE, "w", encoding="utf-8") as f:
            json.dump(cfg, f, indent=2, ensure_ascii=False)
        return cfg

    try:
        with open(CONFIG_FILE, "r", encoding="utf-8") as f:
            cfg = json.load(f)
        if not isinstance(cfg, dict):
            cfg = dict(DEFAULT_CONFIG)
        for k, v in DEFAULT_CONFIG.items():
            cfg.setdefault(k, v)
        cfg["module_version"] = MODULE_VERSION
        cfg["isolation_mode"] = "STANDALONE_CORE"
        return cfg
    except Exception as exc:
        write_log("WARN", f"Config load fallback used: {exc}")
        cfg = dict(DEFAULT_CONFIG)
        cfg["created_at"] = now_str
        cfg["updated_at"] = now_str
        return cfg


def save_config(cfg):
    cfg["updated_at"] = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    with open(CONFIG_FILE, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2, ensure_ascii=False)


def show_config(cfg):
    print("=" * 78)
    print(f" {SERVER_NAME.upper()} — CONFIG MANAGER ({MODULE_VERSION}) ")
    print("=" * 78)
    print(f"  Server Identity : {SERVER_NAME} (Standalone)")
    print(f"  Config File     : {CONFIG_FILE}")
    print("-" * 78)
    for k, v in cfg.items():
        if k not in ("server_name", "module_version"):
            print(f"  • {k:24} : {v}")
    print("=" * 78)


def main():
    args = sys.argv[1:]
    cfg = load_or_init_config()

    if len(args) >= 3 and args[0].strip().lower() == "set":
        key = args[1].strip()
        raw_val = " ".join(args[2:]).strip()
        typed_val = parse_typed_value(raw_val)
        cfg[key] = typed_val
        save_config(cfg)
        show_config(cfg)
        write_log("INFO", f"Updated config '{key}' = {repr(typed_val)} in {CONFIG_FILE}")
    else:
        save_config(cfg)
        show_config(cfg)
        write_log("INFO", f"Config verified/loaded from {CONFIG_FILE}")


if __name__ == "__main__":
    main()
