"""
SQLite persistence layer for Scholaris.

We use the Python standard library's sqlite3 module directly (no ORM) so the
project has the absolute minimum number of third-party dependencies. The
pattern mirrors Flask's own documented recommendation: one connection per
request context, stored on `flask.g`, closed automatically when the request
ends.
"""

import sqlite3
from datetime import datetime, timezone

import click
from flask import current_app, g

SCHEMA = """
PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS students (
    id                  INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name           TEXT NOT NULL,
    registration_number TEXT NOT NULL UNIQUE,
    course              TEXT NOT NULL,
    year_of_study       INTEGER NOT NULL,
    password_hash       TEXT NOT NULL,
    created_at          TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS results (
    id              INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id      INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
    academic_year   INTEGER NOT NULL,
    semester        INTEGER NOT NULL,
    unit_name       TEXT NOT NULL,
    score           REAL NOT NULL,
    credit_hours    INTEGER NOT NULL DEFAULT 1,
    created_at      TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_results_student ON results(student_id);

CREATE TABLE IF NOT EXISTS chat_messages (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    student_id  INTEGER NOT NULL REFERENCES students(id) ON DELETE CASCADE,
    sender      TEXT NOT NULL CHECK(sender IN ('student', 'advisor')),
    message     TEXT NOT NULL,
    created_at  TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_chat_student ON chat_messages(student_id);
"""


def get_db():
    """Return a request-scoped SQLite connection, creating it if needed."""
    if "db" not in g:
        g.db = sqlite3.connect(
            current_app.config["DATABASE_PATH"],
            detect_types=sqlite3.PARSE_DECLTYPES,
        )
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


def close_db(_exc=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    db = get_db()
    db.executescript(SCHEMA)
    db.commit()


def now_iso():
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def init_app(app):
    """Register database lifecycle hooks and CLI command with the Flask app."""
    app.teardown_appcontext(close_db)
    app.cli.add_command(init_db_command)

    with app.app_context():
        import os

        os.makedirs(os.path.dirname(app.config["DATABASE_PATH"]), exist_ok=True)
        init_db()

        if app.config.get("SEED_DEMO_DATA"):
            from .seed_data import seed_if_empty

            seed_if_empty(get_db())


@click.command("init-db")
def init_db_command():
    """Flask CLI command: `flask --app backend.app init-db`."""
    init_db()
    click.echo("Scholaris database initialised.")
