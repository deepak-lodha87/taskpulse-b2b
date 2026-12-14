import os
import sys
import json
import time
import threading
import datetime
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

SERVER_NAME = "Apex-Node Core"
MODULE_VERSION = "v1.15.0-local-http-gateway"
LOG_FILE = "apex_node_core.log"
STATE_FILE = "apex_node_state_v1.json"
SUMMARY_FILE = "apex_node_summary_v1_6.json"
HTTP_REPORT_FILE = "apex_node_http_v1_15.json"

DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 8787


def write_log(level, message):
    stamp = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    line = f"[{stamp}] [{SERVER_NAME}] [{MODULE_VERSION}] [{level}] {message}"
    print(line)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(line + "\n")


def load_json_safe(path):
    if not os.path.isfile(path):
        return {}
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


class ApexLocalHTTPHandler(BaseHTTPRequestHandler):
    def _send_json(self, status_code, payload):
        body = json.dumps(payload, indent=2, ensure_ascii=False).encode("utf-8")
        self.send_response(status_code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def log_message(self, format_str, *args):
        return

    def do_GET(self):
        now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        route = self.path.split("?")[0].rstrip("/") or "/"
        state = load_json_safe(STATE_FILE)
        summary = load_json_safe(SUMMARY_FILE)

        if route in ("/", "/ping"):
            self._send_json(200, {
                "timestamp": now_str,
                "server_name": SERVER_NAME,
                "module_version": MODULE_VERSION,
                "isolation_mode": "STANDALONE_CORE",
                "status": "ONLINE",
                "endpoints": ["/ping", "/status", "/queue", "/layers"],
            })
        elif route == "/status":
            self._send_json(200, {
                "timestamp": now_str,
                "server_name": SERVER_NAME,
                "module_version": MODULE_VERSION,
                "health_status": summary.get("health_status", "UNKNOWN"),
                "scope_isolated": summary.get("scope_isolated", True),
                "module_registry": summary.get("module_registry", "UNKNOWN"),
                "metrics": state.get("metrics", {}),
            })
        elif route == "/queue":
            tq = state.get("layers", {}).get("task_queue", {})
            self._send_json(200, {
                "timestamp": now_str,
                "metrics": state.get("metrics", {}),
                "items": tq.get("items", []),
            })
        elif route == "/layers":
            layers = state.get("layers", {})
            self._send_json(200, {
                "timestamp": now_str,
                "layer_count": len(layers),
                "layers": sorted(list(layers.keys())),
            })
        else:
            self._send_json(404, {
                "timestamp": now_str,
                "error": "Endpoint not found",
                "requested": route,
                "available": ["/ping", "/status", "/queue", "/layers"],
            })


def run_self_test(host=DEFAULT_HOST, port=DEFAULT_PORT):
    now_str = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    httpd = ThreadingHTTPServer((host, port), ApexLocalHTTPHandler)
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()
    time.sleep(0.2)

    checked = {}
    all_ok = True
    for ep in ("/ping", "/status", "/queue", "/layers"):
        url = f"http://{host}:{port}{ep}"
        try:
            with urllib.request.urlopen(url, timeout=3) as resp:
                code = resp.getcode()
                data = json.loads(resp.read().decode("utf-8"))
                checked[ep] = {"http_code": code, "keys": sorted(list(data.keys()))}
                if code != 200:
                    all_ok = False
        except Exception as exc:
            checked[ep] = {"error": str(exc)}
            all_ok = False

    httpd.shutdown()
    httpd.server_close()

    report = {
        "tested_at": now_str,
        "server_name": SERVER_NAME,
        "module_version": MODULE_VERSION,
        "isolation_mode": "STANDALONE_CORE",
        "bind_address": f"http://{host}:{port}",
        "self_test_passed": all_ok,
        "endpoints_checked": checked,
    }
    with open(HTTP_REPORT_FILE, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=2, ensure_ascii=False)

    print("=" * 78)
    print(f" {SERVER_NAME.upper()} — LOCAL HTTP GATEWAY ({MODULE_VERSION}) ")
    print("=" * 78)
    print(f"  Server Identity : {SERVER_NAME} (Standalone)")
    print(f"  Bind Endpoint   : http://{host}:{port}")
    print(f"  Self-Test Passed: {all_ok}")
    print("-" * 78)
    for ep, info in checked.items():
        print(f"  • {ep:10} -> {json.dumps(info, ensure_ascii=False)}")
    print("=" * 78)
    print(f"  Report Saved To : {HTTP_REPORT_FILE}")
    write_log("INFO", f"Local HTTP self-test finished | passed={all_ok} | bind={host}:{port}")


def serve_forever(host=DEFAULT_HOST, port=DEFAULT_PORT):
    httpd = ThreadingHTTPServer((host, port), ApexLocalHTTPHandler)
    print("=" * 78)
    print(f" {SERVER_NAME.upper()} — LOCAL HTTP GATEWAY LIVE ({MODULE_VERSION}) ")
    print("=" * 78)
    print(f"  Listening On : http://{host}:{port}")
    print("  Endpoints    : /ping | /status | /queue | /layers")
    print("  Stop Server  : Press CTRL + C")
    print("=" * 78)
    write_log("INFO", f"Local HTTP gateway started on http://{host}:{port}")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\nStopping Local HTTP Gateway...")
    finally:
        httpd.shutdown()
        httpd.server_close()
        write_log("INFO", "Local HTTP gateway stopped cleanly")


def main():
    args = [a.strip().lower() for a in sys.argv[1:]]
    if "serve" in args or "--serve" in args:
        serve_forever()
    else:
        run_self_test()


if __name__ == "__main__":
    main()
