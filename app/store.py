import json
import os
import re
import secrets
import sqlite3
import threading
import time
from contextlib import contextmanager
from pathlib import Path


class Conflict(ValueError):
    pass


class CloudRow:
    """The two row access forms used by sqlite3.Row in this project."""

    def __init__(self, columns, values):
        self.columns = columns
        self.values = values

    def __getitem__(self, key):
        return self.values[self.columns.index(key)] if isinstance(key, str) else self.values[key]

    def keys(self):
        return self.columns


class CloudCursor:
    def __init__(self, cursor):
        self.cursor = cursor
        self.columns = [column[0] for column in (cursor.description or [])]

    def fetchone(self):
        row = self.cursor.fetchone()
        return CloudRow(self.columns, row) if row is not None else None

    def fetchall(self):
        return [CloudRow(self.columns, row) for row in self.cursor.fetchall()]


class CloudConnection:
    TABLES = re.compile(r'\b(game|actions|deliveries|jobs|events|rehearsal)\b', re.IGNORECASE)

    def __init__(self, connection, namespace):
        self.connection = connection
        self.namespace = namespace.replace('-', '_')

    def execute(self, sql, parameters=()):
        scoped = self.TABLES.sub(lambda match: self.namespace + '_' + match[0].lower(), sql)
        return CloudCursor(self.connection.execute(scoped, parameters))

    def executescript(self, script):
        # libsql's remote driver has no executescript(). The schema contains
        # only simple statements; each CREATE is idempotent.
        for statement in script.split(';'):
            statement = statement.strip()
            if statement and not statement.upper().startswith('PRAGMA JOURNAL_MODE'):
                self.execute(statement)


class PostgresConnection(CloudConnection):
    """Expose the small SQLite statement subset used by Store on Render Postgres."""

    def execute(self, sql, parameters=()):
        scoped = self.TABLES.sub(lambda match: self.namespace + '_' + match[0].lower(), sql)
        if scoped.upper().startswith('PRAGMA JOURNAL_MODE'):
            return None
        scoped = re.sub(r'\bINTEGER PRIMARY KEY AUTOINCREMENT\b', 'SERIAL PRIMARY KEY', scoped, flags=re.I)
        scoped = re.sub(r'\bREAL\b', 'DOUBLE PRECISION', scoped, flags=re.I)
        scoped = re.sub(r'^INSERT OR IGNORE INTO ', 'INSERT INTO ', scoped, flags=re.I)
        if sql.upper().startswith('INSERT OR IGNORE INTO '):
            scoped += ' ON CONFLICT DO NOTHING'
        if sql.upper().startswith('INSERT OR REPLACE INTO DELIVERIES '):
            scoped = re.sub(r'^INSERT OR REPLACE INTO ', 'INSERT INTO ', scoped, flags=re.I)
            scoped += ' ON CONFLICT (key) DO UPDATE SET value=EXCLUDED.value, created=EXCLUDED.created'
        scoped = re.sub(r':([a-z_]+)', lambda match: '%(' + match[1] + ')s', scoped)
        scoped = scoped.replace('?', '%s')
        return CloudCursor(self.connection.execute(scoped, parameters))

    def executescript(self, script):
        for statement in script.split(';'):
            statement = statement.strip()
            if statement and not statement.upper().startswith('PRAGMA JOURNAL_MODE'):
                self.execute(statement)


class Store:
    def __init__(self, path):
        self.path = str(path)
        self.namespace = Path(path).stem
        self.cloud_url = os.environ.get('QUEST_TURSO_DATABASE_URL', '')
        self.cloud_token = os.environ.get('QUEST_TURSO_AUTH_TOKEN', '')
        self.postgres_url = os.environ.get('QUEST_DATABASE_URL', '')
        if bool(self.cloud_url) != bool(self.cloud_token):
            raise ValueError('Для облачной базы нужны адрес и токен Turso.')
        if self.postgres_url and self.cloud_url:
            raise ValueError('Выберите только одну облачную базу.')
        self.lock = threading.RLock()
        with self.connect() as db:
            db.executescript("""
            PRAGMA journal_mode=WAL;
            CREATE TABLE IF NOT EXISTS game (id INTEGER PRIMARY KEY CHECK(id=1), value TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS actions (key TEXT PRIMARY KEY, value TEXT NOT NULL);
            CREATE TABLE IF NOT EXISTS deliveries (key TEXT PRIMARY KEY, value TEXT NOT NULL, created REAL NOT NULL);
            CREATE TABLE IF NOT EXISTS jobs (id TEXT PRIMARY KEY, epoch INTEGER NOT NULL, status TEXT NOT NULL,
              question TEXT NOT NULL, result TEXT, created REAL NOT NULL);
            CREATE TABLE IF NOT EXISTS events (id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT, value TEXT, created REAL);
            """)
            initial = {"phase": "idle", "chapter": 1, "revision": 0, "epoch": 0, "found": [], "hypotheses": [],
                       "hints": {}, "last_clip": None, "intro_played": False, "pending": None, "played": [], "last_job": None}
            db.execute("INSERT OR IGNORE INTO game VALUES (1, ?)", (json.dumps(initial, ensure_ascii=False),))
            db.execute("UPDATE jobs SET status='cancelled' WHERE status='running'")

    @contextmanager
    def connect(self):
        with self.lock:
            if self.postgres_url:
                import psycopg
                connection = psycopg.connect(self.postgres_url, connect_timeout=15)
                db = PostgresConnection(connection, self.namespace)
            elif self.cloud_url:
                import libsql
                connection = libsql.connect(self.cloud_url, auth_token=self.cloud_token, timeout=15)
                db = CloudConnection(connection, self.namespace)
            else:
                connection = sqlite3.connect(self.path, timeout=5)
                connection.row_factory = sqlite3.Row
                db = connection
            try:
                with connection:
                    yield db
            finally:
                connection.close()

    @staticmethod
    def _game(db):
        return json.loads(db.execute("SELECT value FROM game WHERE id=1").fetchone()[0])

    @staticmethod
    def _save(db, game):
        db.execute("UPDATE game SET value=? WHERE id=1", (json.dumps(game, ensure_ascii=False),))

    @staticmethod
    def _event(db, kind, value):
        db.execute("INSERT INTO events(kind,value,created) VALUES (?,?,?)", (kind, json.dumps(value, ensure_ascii=False), time.time()))

    def get(self):
        with self.connect() as db:
            return self._game(db)

    def action_seen(self, key):
        with self.connect() as db:
            return bool(db.execute("SELECT 1 FROM actions WHERE key=?", (key,)).fetchone())

    def clarify(self, kind=None, topic=None):
        with self.connect() as db:
            g = self._game(db)
            g["clarification"] = {"kind": kind, "topic": topic, "epoch": g["epoch"], "expires": time.time()+180} if kind else None
            self._save(db, g)

    def act(self, action, key, *, clip=None, chapter=None, evidence=None, found=True, text=None):
        if not key or len(key) > 200:
            raise ValueError("Нужен уникальный ключ команды")
        with self.connect() as db:
            old = db.execute("SELECT value FROM actions WHERE key=?", (key,)).fetchone()
            if old:
                return json.loads(old[0])
            g = self._game(db)
            if action in {"play", "start", "repeat"}:
                if not clip:
                    raise ValueError("Не выбрана запись")
                if g["pending"] and g["pending"]["expires"] > time.time():
                    raise Conflict("Предыдущая запись уже ожидает запуска. Сначала остановите её.")
                if g.get("busy_until", 0) > time.time():
                    raise Conflict("Предыдущая реплика ещё может звучать. Нажмите «Остановить» перед новой.")
                g["epoch"] += 1
                g["phase"] = "active"
                if chapter:
                    g["chapter"] = chapter
                g["last_clip"] = clip["id"]
                g["pending"] = {"id": secrets.token_hex(12), "clip": clip["id"], "expires": time.time()+90,
                                "epoch": g["epoch"], "status": "queued"}
                db.execute("UPDATE jobs SET status='cancelled' WHERE status IN ('running','ready')")
            elif action in {"pause", "stop"}:
                g["phase"] = "paused"
                g["epoch"] += 1
                g["pending"] = None
                g["busy_until"] = 0
                db.execute("UPDATE jobs SET status='cancelled' WHERE status IN ('running','ready')")
            elif action == "resume":
                g["phase"] = "active"
            elif action == "evidence":
                if not evidence:
                    raise ValueError("Не выбрана улика")
                g["found"] = sorted(set(g["found"]) | {evidence}) if found else [x for x in g["found"] if x != evidence]
                g["epoch"] += 1
                db.execute("UPDATE jobs SET status='cancelled' WHERE status IN ('running','ready')")
            elif action == "hypothesis":
                if text and text not in g["hypotheses"]:
                    g["hypotheses"] = (g["hypotheses"] + [text[:500]])[-30:]
            elif action == "hint":
                task, level = evidence, int(chapter)
                if not 1 <= level <= 3:
                    raise ValueError("Неверный уровень подсказки")
                g["hints"][task] = max(level, g["hints"].get(task, 0))
            else:
                raise ValueError("Неизвестное действие")
            g["revision"] += 1
            self._save(db, g)
            self._event(db, action, {"clip": clip["id"] if clip else None, "evidence": evidence, "text": text})
            db.execute("INSERT INTO actions VALUES (?,?)", (key, json.dumps(g, ensure_ascii=False)))
            return g

    def delivery_status(self, pending_id, status):
        with self.connect() as db:
            g = self._game(db)
            if g["pending"] and g["pending"]["id"] == pending_id:
                g["pending"]["status"] = status
                self._save(db, g)

    def claim_pending(self, request_key, duration, expected_id=None):
        with self.connect() as db:
            g = self._game(db)
            p = g["pending"]
            if not p or p["expires"] < time.time() or (expected_id is not None and p["id"] != expected_id):
                return None
            g["pending"] = None
            g["intro_played"] |= p["clip"] == "A01"
            g["played"].append(p["clip"])
            g["busy_until"] = time.time() + duration + 2
            self._save(db, g)
            self._event(db, "audio_response", {"clip": p["clip"], "request": request_key})
            return p["clip"]

    def cached(self, key):
        with self.connect() as db:
            row = db.execute("SELECT value FROM deliveries WHERE key=?", (key,)).fetchone()
            return json.loads(row[0]) if row else None

    def cache(self, key, response):
        with self.connect() as db:
            db.execute("INSERT OR REPLACE INTO deliveries VALUES (?,?,?)", (key, json.dumps(response, ensure_ascii=False), time.time()))
            db.execute("DELETE FROM deliveries WHERE created < ?", (time.time()-86400,))

    def create_job(self, question):
        with self.connect() as db:
            g = self._game(db)
            row = db.execute("SELECT * FROM jobs WHERE id=?", (g.get("last_job"),)).fetchone()
            if row and row["status"] == "running" and row["epoch"] == g["epoch"]:
                return dict(row), False
            job = {"id": secrets.token_hex(12), "epoch": g["epoch"], "status": "running", "question": question[:1200], "created": time.time()}
            db.execute("INSERT INTO jobs(id,epoch,status,question,created) VALUES (:id,:epoch,:status,:question,:created)", job)
            g["last_job"] = job["id"]
            self._save(db, g)
            return job, True

    def finish_job(self, job_id, result):
        with self.connect() as db:
            g = self._game(db)
            db.execute("UPDATE jobs SET status='ready',result=? WHERE id=? AND status='running' AND epoch=?",
                       (json.dumps(result, ensure_ascii=False), job_id, g["epoch"]))

    def job(self, job_id=None):
        with self.connect() as db:
            g = self._game(db)
            row = db.execute("SELECT * FROM jobs WHERE id=?", (job_id or g.get("last_job"),)).fetchone()
            if not row:
                return None
            value = dict(row)
            if value["epoch"] != g["epoch"]:
                value["status"] = "cancelled"
            value["result"] = json.loads(value["result"]) if value.get("result") else None
            return value

