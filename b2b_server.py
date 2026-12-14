import hashlib, json, os, secrets, shutil, sqlite3
from datetime import datetime
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler

DB_PATH = os.environ.get("TASKPULSE_DB", "taskpulse_v5.db")
PORT = int(os.environ.get("PORT", "8096"))
BACKUP_DIR = os.environ.get("TASKPULSE_BACKUP_DIR", "backups")

def conn():
    c = sqlite3.connect(DB_PATH, check_same_thread=False)
    c.row_factory = sqlite3.Row
    return c

def log_audit(c, org_id, actor_id, action, entity_type, entity_id, detail):
    cols = [r["name"] for r in c.execute("PRAGMA table_info(audit_logs)").fetchall()]
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    if "actor_username" in cols:
        u = c.execute("SELECT username FROM users WHERE id=?", (actor_id,)).fetchone() if actor_id else None
        uname = u["username"] if u else "system"
        c.execute(
            "INSERT INTO audit_logs (org_id, actor_id, actor_username, action, entity_type, entity_id, detail, created_at) VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
            (org_id, actor_id, uname, action, entity_type, str(entity_id or ""), detail, now)
        )
    else:
        c.execute(
            "INSERT INTO audit_logs (org_id, actor_id, action, entity_type, entity_id, detail, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (org_id, actor_id, action, entity_type, str(entity_id or ""), detail, now)
        )

class B2BHandler(SimpleHTTPRequestHandler):
    def _json(self, code, obj):
        raw = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, X-API-Key")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PATCH, OPTIONS")
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, X-API-Key")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, PATCH, OPTIONS")
        self.end_headers()

    def _auth_user(self):
        key = (self.headers.get("X-API-Key") or "").strip()
        if not key:
            return None
        c = conn()
        try:
            r = c.execute("SELECT * FROM users WHERE api_token=? AND token_active=1", (key,)).fetchone()
            return dict(r) if r else None
        finally:
            c.close()

    def _body(self):
        ln = int(self.headers.get("Content-Length") or "0")
        raw = self.rfile.read(ln) if ln > 0 else b"{}"
        try:
            return json.loads(raw.decode("utf-8") or "{}")
        except Exception:
            return {}

    def _query_params(self):
        if "?" not in self.path:
            return {}
        qs = self.path.split("?", 1)[1]
        out = {}
        for part in qs.split("&"):
            if "=" in part:
                k, v = part.split("=", 1)
                out[k] = v
        return out

    def do_GET(self):
        path = self.path.split("?", 1)[0]
        if path == "/api/health":
            return self._json(200, {"status": "ok", "service": "TaskPulse B2B", "port": PORT})

        if path == "/api/orgs":
            u = self._auth_user()
            if not u:
                return self._json(401, {"error": "Unauthorized"})
            c = conn()
            try:
                rows = c.execute("SELECT id, name, plan, created_at FROM organizations ORDER BY id ASC").fetchall()
                return self._json(200, {"organizations": [dict(r) for r in rows], "active_org_id": u["org_id"]})
            finally:
                c.close()

        if path == "/api/tasks":
            u = self._auth_user()
            if not u:
                return self._json(401, {"error": "Unauthorized"})
            qs = self._query_params()
            st_filter = (qs.get("status") or "").strip()
            c = conn()
            try:
                sql = """
                    SELECT t.id, t.title, t.priority, t.status, t.assigned_to,
                           COALESCE(au.username, 'unassigned') AS assignee_name,
                           t.created_at, t.updated_at
                    FROM tasks t
                    LEFT JOIN users au ON au.id = t.assigned_to
                    WHERE t.org_id=?
                """
                params = [u["org_id"]]
                if st_filter in ("pending", "in_progress", "done"):
                    sql += " AND t.status=?"
                    params.append(st_filter)
                sql += " ORDER BY t.id DESC"
                rows = c.execute(sql, params).fetchall()
                return self._json(200, {"tasks": [dict(r) for r in rows]})
            finally:
                c.close()

        if path == "/api/users":
            u = self._auth_user()
            if not u:
                return self._json(401, {"error": "Unauthorized"})
            c = conn()
            try:
                rows = c.execute(
                    "SELECT id, username, role, org_id, token_active FROM users WHERE org_id=? ORDER BY id ASC",
                    (u["org_id"],)
                ).fetchall()
                return self._json(200, {"users": [dict(r) for r in rows]})
            finally:
                c.close()

        if path == "/api/audit":
            u = self._auth_user()
            if not u:
                return self._json(401, {"error": "Unauthorized"})
            c = conn()
            try:
                rows = c.execute(
                    "SELECT * FROM audit_logs WHERE org_id=? ORDER BY id DESC LIMIT 20",
                    (u["org_id"],)
                ).fetchall()
                return self._json(200, {"audit_logs": [dict(r) for r in rows]})
            finally:
                c.close()

        if path == "/api/stats":
            u = self._auth_user()
            if not u:
                return self._json(401, {"error": "Unauthorized"})
            c = conn()
            try:
                rows = c.execute(
                    "SELECT status, priority, COUNT(*) AS cnt FROM tasks WHERE org_id=? GROUP BY status, priority",
                    (u["org_id"],)
                ).fetchall()
                total = sum(r["cnt"] for r in rows)
                by_status = {"pending": 0, "in_progress": 0, "done": 0}
                by_prio = {"low": 0, "normal": 0, "high": 0}
                for r in rows:
                    by_status[r["status"]] = by_status.get(r["status"], 0) + r["cnt"]
                    by_prio[r["priority"]] = by_prio.get(r["priority"], 0) + r["cnt"]
                return self._json(200, {
                    "app": "TaskPulse B2B",
                    "org_id": u["org_id"],
                    "user": u["username"],
                    "role": u["role"],
                    "stats": {"total_tasks": total, "by_status": by_status, "by_priority": by_prio}
                })
            finally:
                c.close()

        if path == "/":
            self.path = "/taskpulse_app.html"
        return super().do_GET()

    def do_POST(self):
        path = self.path.split("?", 1)[0]
        data = self._body()

        if path == "/api/orgs/switch":
            u = self._auth_user()
            if not u:
                return self._json(401, {"error": "Unauthorized"})
            if (u.get("role") or "member") != "admin":
                return self._json(403, {"error": "Admin role required"})
            org_id = data.get("org_id")
            c = conn()
            try:
                org = c.execute("SELECT id, name, plan FROM organizations WHERE id=?", (org_id,)).fetchone()
                if not org:
                    return self._json(404, {"error": "Organization not found"})
                c.execute("UPDATE users SET org_id=? WHERE id=?", (org["id"], u["id"]))
                log_audit(c, org["id"], u["id"], "SWITCH_ORG", "organization", org["id"], f"Switched active workspace to {org['name']}")
                c.commit()
                return self._json(200, {"status": "ok", "active_org_id": org["id"], "organization": dict(org)})
            finally:
                c.close()

        if path == "/api/orgs":
            u = self._auth_user()
            if not u:
                return self._json(401, {"error": "Unauthorized"})
            if (u.get("role") or "member") != "admin":
                return self._json(403, {"error": "Admin role required"})
            name = (data.get("name") or "").strip()
            plan = (data.get("plan") or "b2b_pro").strip()
            if len(name) < 2:
                return self._json(400, {"error": "Organization name required"})
            now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            c = conn()
            try:
                cur = c.execute(
                    "INSERT INTO organizations (name, plan, created_at) VALUES (?, ?, ?)",
                    (name, plan, now)
                )
                oid = cur.lastrowid
                log_audit(c, u["org_id"], u["id"], "CREATE_ORG", "organization", oid, f"Created org: {name} ({plan})")
                c.commit()
                return self._json(201, {"status": "ok", "organization": {"id": oid, "name": name, "plan": plan}})
            except sqlite3.IntegrityError:
                return self._json(409, {"error": "Organization already exists"})
            finally:
                c.close()

        if path == "/api/backup":
            u = self._auth_user()
            if not u:
                return self._json(401, {"error": "Unauthorized"})
            if (u.get("role") or "member") not in ("admin", "manager"):
                return self._json(403, {"error": "Admin or manager role required"})
            os.makedirs(BACKUP_DIR, exist_ok=True)
            stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            dest = os.path.join(BACKUP_DIR, f"taskpulse_backup_{stamp}.db")
            shutil.copy2(DB_PATH, dest)
            c = conn()
            try:
                log_audit(c, u["org_id"], u["id"], "BACKUP_DB", "database", dest, f"Created backup: {dest}")
                c.commit()
            finally:
                c.close()
            return self._json(201, {"status": "ok", "backup_file": dest})

        if path == "/api/users":
            u = self._auth_user()
            if not u:
                return self._json(401, {"error": "Unauthorized"})
            if (u.get("role") or "member") not in ("admin", "manager"):
                return self._json(403, {"error": "Admin or manager role required"})
            username = (data.get("username") or "").strip()
            role = (data.get("role") or "member").strip()
            if role not in ("admin", "manager", "member"):
                role = "member"
            if len(username) < 2:
                return self._json(400, {"error": "Username required"})
            pw_hash = hashlib.sha256((data.get("password") or "secret").encode("utf-8")).hexdigest()
            tok = secrets.token_hex(24)
            c = conn()
            try:
                cur = c.execute(
                    "INSERT INTO users (username, password_hash, api_token, token_active, org_id, role) VALUES (?, ?, ?, 1, ?, ?)",
                    (username, pw_hash, tok, u["org_id"], role)
                )
                uid = cur.lastrowid
                log_audit(c, u["org_id"], u["id"], "CREATE_USER", "user", uid, f"Added {username} ({role})")
                c.commit()
                return self._json(201, {"status": "ok", "user": {"id": uid, "username": username, "role": role, "org_id": u["org_id"], "api_token": tok}})
            except sqlite3.IntegrityError:
                return self._json(409, {"error": "Username already exists"})
            finally:
                c.close()

        if path == "/api/login":
            username = (data.get("username") or "").strip()
            password = data.get("password") or ""
            c = conn()
            try:
                r = c.execute("SELECT * FROM users WHERE username=? AND token_active=1", (username,)).fetchone()
                if not r:
                    return self._json(401, {"error": "Invalid credentials"})
                if not password:
                    return self._json(401, {"error": "Password required"})
                pw_hash = hashlib.sha256(password.encode("utf-8")).hexdigest()
                if r["password_hash"] != pw_hash:
                    return self._json(401, {"error": "Invalid password"})
                log_audit(c, r["org_id"], r["id"], "LOGIN", "user", r["id"], f"User {username} logged in")
                c.commit()
                return self._json(200, {"user": {
                    "id": r["id"], "username": r["username"], "org_id": r["org_id"],
                    "role": r["role"], "api_token": r["api_token"]
                }})
            finally:
                c.close()

        if path == "/api/tasks":
            u = self._auth_user()
            if not u:
                return self._json(401, {"error": "Unauthorized"})
            title = (data.get("title") or "").strip()
            prio = (data.get("priority") or "normal").strip()
            if prio not in ("low", "normal", "high"):
                prio = "normal"
            if not title:
                return self._json(400, {"error": "Title required"})
            assigned_to = data.get("assigned_to") or u["id"]
            now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            c = conn()
            try:
                cur = c.execute(
                    "INSERT INTO tasks (user_id, org_id, assigned_to, title, priority, status, created_at, updated_at) VALUES (?, ?, ?, ?, ?, 'pending', ?, ?)",
                    (u["id"], u["org_id"], assigned_to, title, prio, now, now)
                )
                tid = cur.lastrowid
                log_audit(c, u["org_id"], u["id"], "CREATE_TASK", "task", tid, f"Created task: {title} (assigned={assigned_to})")
                c.commit()
                return self._json(201, {"status": "ok", "task": {"id": tid, "title": title, "priority": prio, "status": "pending", "assigned_to": assigned_to}})
            finally:
                c.close()

        return self._json(404, {"error": "Not found"})

    def do_PATCH(self):
        path = self.path.split("?", 1)[0]
        u = self._auth_user()
        if not u:
            return self._json(401, {"error": "Unauthorized"})
        if path.startswith("/api/tasks/"):
            tid = path.rsplit("/", 1)[-1]
            data = self._body()
            c = conn()
            try:
                updates = []
                params = []
                if "status" in data and data["status"]:
                    status = str(data["status"]).strip()
                    if status not in ("pending", "in_progress", "done"):
                        return self._json(400, {"error": "Invalid status"})
                    updates.append("status=?")
                    params.append(status)
                if "assigned_to" in data and data["assigned_to"]:
                    updates.append("assigned_to=?")
                    params.append(data["assigned_to"])
                if not updates:
                    updates.append("status=?")
                    params.append("done")
                now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                updates.append("updated_at=?")
                params.append(now)
                params.extend([tid, u["org_id"]])
                cur = c.execute(f"UPDATE tasks SET {', '.join(updates)} WHERE id=? AND org_id=?", params)
                if cur.rowcount == 0:
                    return self._json(404, {"error": "Task not found"})
                log_audit(c, u["org_id"], u["id"], "UPDATE_TASK", "task", tid, f"Updated task {tid}: {data}")
                c.commit()
                return self._json(200, {"status": "ok", "id": tid, "updated": data})
            finally:
                c.close()
        return self._json(404, {"error": "Not found"})

if __name__ == "__main__":
    print(f"B2B Server running on http://0.0.0.0:{PORT} ({DB_PATH})")
    ThreadingHTTPServer(("0.0.0.0", PORT), B2BHandler).serve_forever()
