import os
import sys
import json
import time
import shutil
import threading
import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs

SERVER_NAME = "Apex-Node Core"
MODULE_TAG = "MODULE_1_SERVER_ENGINE_V1"
DEFAULT_PORT = int(os.environ.get("APEX_PORT", "8080"))
LOG_FILE = "apex_node_core.log"
FREEZE_FILE = "apex_freeze_v1_235.json"
TASKS_FILE = "apex_tasks_queue.json"
START_TIME = time.time()


def now_stamp():
    return datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")


def log_event(level, msg):
    line = f"[{now_stamp()}] [{SERVER_NAME}] [{MODULE_TAG}] [{level}] {msg}"
    print(line, flush=True)
    try:
        with open(LOG_FILE, "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass


def load_tasks():
    if not os.path.isfile(TASKS_FILE):
        return []
    try:
        with open(TASKS_FILE, "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, list) else []
    except Exception:
        return []


def save_tasks(tasks):
    with open(TASKS_FILE, "w", encoding="utf-8") as f:
        json.dump(tasks, f, indent=2, ensure_ascii=False)


def add_task(command_text, source="http"):
    tasks = load_tasks()
    next_id = max([t.get("id", 0) for t in tasks], default=0) + 1
    item = {
        "id": next_id,
        "command": command_text.strip(),
        "source": source,
        "status": "QUEUED",
        "created_at": now_stamp(),
        "completed_at": None,
    }
    tasks.append(item)
    save_tasks(tasks)
    log_event("INFO", f"Task queued #{item['id']}: {item['command']}")
    return item


def complete_task(task_id):
    tasks = load_tasks()
    for t in tasks:
        if t.get("id") == task_id:
            t["status"] = "DONE"
            t["completed_at"] = now_stamp()
            save_tasks(tasks)
            log_event("INFO", f"Task completed #{task_id}: {t.get('command')}")
            return t
    return None


def get_disk_metrics():
    try:
        total, used, free = shutil.disk_usage(os.getcwd())
        gb = 1024 ** 3
        return {
            "total_gb": round(total / gb, 2),
            "used_gb": round(used / gb, 2),
            "free_gb": round(free / gb, 2),
            "used_percent": round((used / total) * 100, 1) if total > 0 else 0.0,
        }
    except Exception:
        return {"error": "disk_usage_unavailable"}


def tail_logs(limit=20):
    if not os.path.isfile(LOG_FILE):
        return []
    try:
        with open(LOG_FILE, "r", encoding="utf-8") as f:
            lines = [ln.rstrip("\n") for ln in f.readlines()]
        return lines[-limit:]
    except Exception:
        return []


def get_system_summary():
    cwd = os.getcwd()
    json_files = [fn for fn in os.listdir(cwd) if fn.endswith(".json")]
    freeze_state = "NOT_FROZEN"
    if os.path.isfile(FREEZE_FILE):
        try:
            with open(FREEZE_FILE, "r", encoding="utf-8") as f:
                fd = json.load(f)
            freeze_state = fd.get("freeze_tag", "FROZEN")
        except Exception:
            freeze_state = "FROZEN_READ_ERROR"

    tasks = load_tasks()
    queued_count = sum(1 for t in tasks if t.get("status") == "QUEUED")
    done_count = sum(1 for t in tasks if t.get("status") == "DONE")

    return {
        "server_name": SERVER_NAME,
        "module": MODULE_TAG,
        "timestamp": now_stamp(),
        "uptime_seconds": int(time.time() - START_TIME),
        "python_version": sys.version.split()[0],
        "chain_state": freeze_state,
        "working_dir": cwd,
        "json_artifact_count": len(json_files),
        "disk": get_disk_metrics(),
        "tasks": {
            "total": len(tasks),
            "queued": queued_count,
            "done": done_count,
        },
        "endpoints": [
            "/",
            "/health",
            "/status",
            "/metrics",
            "/logs",
            "/tasks",
            "/task?cmd=...",
            "/complete?id=1",
            "/shutdown",
        ],
    }


class ApexHandler(BaseHTTPRequestHandler):
    def _send_json(self, code, payload):
        body = json.dumps(payload, indent=2, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def _send_html(self, html_text):
        body = html_text.encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        qs = parse_qs(parsed.query)

        if path == "/":
            summary = get_system_summary()
            html = f"""<!doctype html>
<html>
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>{SERVER_NAME}</title>
<style>
body{{background:#0d1117;color:#e6edf3;font-family:monospace;padding:16px;}}
.card{{background:#161b22;border:1px solid #30363d;border-radius:8px;padding:14px;margin-bottom:12px;}}
a{{color:#58a6ff;text-decoration:none;margin-right:10px;}}
</style></head>
<body>
<h2>{SERVER_NAME} — {MODULE_TAG}</h2>
<div class="card">
<b>Uptime:</b> {summary['uptime_seconds']}s | <b>Chain:</b> {summary['chain_state']}<br>
<b>Disk Free:</b> {summary['disk'].get('free_gb', '?')} GB | <b>Tasks Queued:</b> {summary['tasks']['queued']}
</div>
<div class="card">
<b>Quick Endpoints:</b><br><br>
<a href="/health">/health</a>
<a href="/status">/status</a>
<a href="/metrics">/metrics</a>
<a href="/logs">/logs</a>
<a href="/tasks">/tasks</a>
</div>
</body></html>"""
            self._send_html(html)

        elif path == "/health":
            self._send_json(200, {
                "ok": True,
                "server": SERVER_NAME,
                "module": MODULE_TAG,
                "uptime_seconds": int(time.time() - START_TIME),
                "timestamp": now_stamp(),
            })

        elif path == "/status":
            self._send_json(200, get_system_summary())

        elif path == "/metrics":
            self._send_json(200, {
                "timestamp": now_stamp(),
                "uptime_seconds": int(time.time() - START_TIME),
                "disk": get_disk_metrics(),
                "python_version": sys.version.split()[0],
            })

        elif path == "/logs":
            self._send_json(200, {"recent_logs": tail_logs(20)})

        elif path == "/tasks":
            self._send_json(200, {"tasks": load_tasks()})

        elif path == "/task":
            cmd_list = qs.get("cmd", [])
            if not cmd_list or not cmd_list[0].strip():
                self._send_json(400, {"ok": False, "error": "Missing 'cmd' query parameter"})
                return
            item = add_task(cmd_list[0], source="get")
            self._send_json(201, {"ok": True, "queued_task": item})

        elif path == "/complete":
            id_list = qs.get("id", [])
            if not id_list or not id_list[0].isdigit():
                self._send_json(400, {"ok": False, "error": "Provide numeric 'id' parameter"})
                return
            updated = complete_task(int(id_list[0]))
            if not updated:
                self._send_json(404, {"ok": False, "error": "Task ID not found"})
                return
            self._send_json(200, {"ok": True, "completed_task": updated})

        elif path == "/shutdown":
            self._send_json(200, {"ok": True, "message": "Server shutting down cleanly"})
            log_event("INFO", "Shutdown requested via /shutdown endpoint")
            threading.Thread(target=self.server.shutdown, daemon=True).start()

        else:
            self._send_json(404, {"ok": False, "error": "Unknown endpoint"})

    def do_POST(self):
        parsed = urlparse(self.path)
        length = int(self.headers.get("Content-Length", "0"))
        raw_body = self.rfile.read(length).decode("utf-8") if length > 0 else ""

        cmd_val = ""
        if raw_body:
            try:
                obj = json.loads(raw_body)
                if isinstance(obj, dict):
                    cmd_val = str(obj.get("cmd", "")).strip()
            except Exception:
                cmd_val = raw_body.strip()

        if parsed.path == "/task":
            if not cmd_val:
                self._send_json(400, {"ok": False, "error": "Provide 'cmd' in JSON or request body"})
                return
            item = add_task(cmd_val, source="post")
            self._send_json(201, {"ok": True, "queued_task": item})
        else:
            self._send_json(404, {"ok": False, "error": "Unsupported POST path"})

    def log_message(self, fmt, *args):
        return


def main():
    server = ThreadingHTTPServer(("127.0.0.1", DEFAULT_PORT), ApexHandler)
    log_event("INFO", f"Server started on http://127.0.0.1:{DEFAULT_PORT} (Ctrl+C or /shutdown to stop)")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        log_event("INFO", "Server stopped cleanly by user")
    finally:
        server.server_close()


if __name__ == "__main__":
    main()
