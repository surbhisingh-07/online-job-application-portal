import os
import sqlite3
import time
import pymysql
from pymysql.cursors import DictCursor
from flask import current_app, g
from werkzeug.security import generate_password_hash


class DatabaseConnectionError(Exception):
    """Raised when the application cannot connect to the configured database."""


class _SQLiteDictCursorWrapper:
    """Thin wrapper around sqlite3 connection so parameterized %s queries work in pytest."""

    def __init__(self, conn):
        self._conn = conn

    def execute(self, query, params=None):
        sql = query.replace("%s", "?")
        cur = self._conn.cursor()
        cur.execute(sql, params or ())
        return cur

    def fetchall(self, query, params=None):
        cur = self.execute(query, params)
        return [dict(row) for row in cur.fetchall()]

    def fetchone(self, query, params=None):
        cur = self.execute(query, params)
        row = cur.fetchone()
        return dict(row) if row is not None else None

    def insert(self, query, params=None):
        cur = self.execute(query, params)
        self._conn.commit()
        return cur.lastrowid

    def modify(self, query, params=None):
        cur = self.execute(query, params)
        self._conn.commit()
        return cur.rowcount

    def close(self):
        self._conn.close()


class _MySQLWrapper:
    """Thin wrapper around PyMySQL connection using DictCursor and parameterized queries."""

    def __init__(self, conn):
        self._conn = conn

    def fetchall(self, query, params=None):
        with self._conn.cursor() as cur:
            cur.execute(query, params or ())
            return cur.fetchall()

    def fetchone(self, query, params=None):
        with self._conn.cursor() as cur:
            cur.execute(query, params or ())
            return cur.fetchone()

    def insert(self, query, params=None):
        with self._conn.cursor() as cur:
            cur.execute(query, params or ())
            self._conn.commit()
            return cur.lastrowid

    def modify(self, query, params=None):
        with self._conn.cursor() as cur:
            cur.execute(query, params or ())
            self._conn.commit()
            return cur.rowcount

    def close(self):
        self._conn.close()


def _is_sqlite_test_mode(app_config=None):
    cfg = app_config or current_app.config
    return bool(cfg.get("TESTING") and cfg.get("TEST_SQLITE_PATH"))


def get_db():
    """Return a per-request database wrapper stored in Flask's `g`."""
    if "db" not in g:
        if _is_sqlite_test_mode():
            conn = sqlite3.connect(
                current_app.config["TEST_SQLITE_PATH"],
                detect_types=sqlite3.PARSE_DECLTYPES,
            )
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA foreign_keys = ON;")
            g.db = _SQLiteDictCursorWrapper(conn)
        else:
            try:
                conn = pymysql.connect(
                    host=current_app.config["MYSQL_HOST"],
                    port=current_app.config["MYSQL_PORT"],
                    user=current_app.config["MYSQL_USER"],
                    password=current_app.config["MYSQL_PASSWORD"],
                    database=current_app.config["MYSQL_DATABASE"],
                    charset="utf8mb4",
                    cursorclass=DictCursor,
                    connect_timeout=5,
                )
                g.db = _MySQLWrapper(conn)
            except pymysql.MySQLError as exc:
                raise DatabaseConnectionError(
                    f"Unable to connect to MySQL database: {exc}"
                ) from exc
    return g.db


def close_db(exception=None):
    """Close the per-request database connection if opened."""
    db = g.pop("db", None)
    if db is not None:
        db.close()


SQLITE_SCHEMA_STATEMENTS = [
    """
    CREATE TABLE IF NOT EXISTS users (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        name TEXT NOT NULL,
        email TEXT NOT NULL UNIQUE,
        password TEXT NOT NULL,
        phone TEXT NOT NULL,
        role TEXT NOT NULL DEFAULT 'job_seeker'
            CHECK (role IN ('job_seeker', 'employer', 'admin')),
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS job_seeker_profiles (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL UNIQUE,
        education TEXT DEFAULT '',
        skills TEXT DEFAULT '',
        experience TEXT DEFAULT '',
        location TEXT DEFAULT '',
        resume TEXT DEFAULT '',
        profile_summary TEXT DEFAULT '',
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS employer_profiles (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        user_id INTEGER NOT NULL UNIQUE,
        company_name TEXT NOT NULL DEFAULT '',
        company_description TEXT DEFAULT '',
        company_website TEXT DEFAULT '',
        location TEXT DEFAULT '',
        FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS jobs (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        employer_id INTEGER NOT NULL,
        title TEXT NOT NULL,
        description TEXT NOT NULL,
        requirements TEXT NOT NULL,
        location TEXT NOT NULL,
        job_type TEXT NOT NULL,
        salary TEXT NOT NULL,
        category TEXT NOT NULL,
        deadline DATE NULL,
        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        FOREIGN KEY (employer_id) REFERENCES users(id) ON DELETE CASCADE
    )
    """,
    """
    CREATE TABLE IF NOT EXISTS applications (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        job_id INTEGER NOT NULL,
        applicant_id INTEGER NOT NULL,
        resume TEXT NOT NULL,
        cover_letter TEXT DEFAULT '',
        status TEXT NOT NULL DEFAULT 'Applied'
            CHECK (status IN ('Applied', 'Shortlisted', 'Rejected', 'Selected')),
        applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
        UNIQUE (job_id, applicant_id),
        FOREIGN KEY (job_id) REFERENCES jobs(id) ON DELETE CASCADE,
        FOREIGN KEY (applicant_id) REFERENCES users(id) ON DELETE CASCADE
    )
    """,
]


def init_db(app, retries=1, delay=1):
    """Initialize database tables and optionally seed an admin user from env vars."""
    schema_path = os.path.join(
        os.path.dirname(os.path.abspath(__file__)), "database", "schema.sql"
    )

    if _is_sqlite_test_mode(app.config):
        conn = sqlite3.connect(app.config["TEST_SQLITE_PATH"])
        conn.execute("PRAGMA foreign_keys = ON;")
        for stmt in SQLITE_SCHEMA_STATEMENTS:
            conn.execute(stmt)
        conn.commit()
        conn.close()
        return

    with open(schema_path, "r", encoding="utf-8") as fh:
        raw_sql = fh.read()
    statements = [
        stmt.strip()
        for stmt in raw_sql.split(";")
        if stmt.strip() and not stmt.strip().startswith("--")
    ]

    last_error = None
    for attempt in range(retries):
        try:
            conn = pymysql.connect(
                host=app.config["MYSQL_HOST"],
                port=app.config["MYSQL_PORT"],
                user=app.config["MYSQL_USER"],
                password=app.config["MYSQL_PASSWORD"],
                database=app.config["MYSQL_DATABASE"],
                charset="utf8mb4",
                cursorclass=DictCursor,
                connect_timeout=2,
            )
            with conn.cursor() as cur:
                for stmt in statements:
                    cur.execute(stmt)
                conn.commit()
                _seed_admin_from_env(cur, conn)
            conn.close()
            return
        except pymysql.MySQLError as exc:
            last_error = exc
            if attempt < retries - 1:
                time.sleep(delay)

    if last_error:
        app.logger.warning("Database initialization deferred: %s", last_error)


def _seed_admin_from_env(cur, conn):
    """Create an admin account if ADMIN_EMAIL and ADMIN_PASSWORD env vars are set."""
    admin_email = os.environ.get("ADMIN_EMAIL", "").strip().lower()
    admin_password = os.environ.get("ADMIN_PASSWORD", "").strip()
    if not admin_email or not admin_password:
        return

    cur.execute("SELECT id FROM users WHERE email = %s", (admin_email,))
    if cur.fetchone():
        return

    hashed = generate_password_hash(admin_password)
    cur.execute(
        """
        INSERT INTO users (name, email, password, phone, role)
        VALUES (%s, %s, %s, %s, %s)
        """,
        ("System Admin", admin_email, hashed, "0000000000", "admin"),
    )
    conn.commit()
