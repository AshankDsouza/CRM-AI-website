"""SQLite access with Python's built-in sqlite3 module: plain SQL, no ORM.

Every query in the app is a SQL string with ? or :name placeholders. Values are always passed as
parameters, never formatted into the SQL, so user input cannot change a query.

Transactions: sqlite3 opens one automatically before the first INSERT/UPDATE/DELETE. Call
db.commit() to save, db.rollback() to undo; anything not committed is discarded when the connection closes.
"""

import sqlite3
from collections.abc import Iterator
from datetime import date, datetime, timezone
from pathlib import Path

from .config import DATABASE_URL

SCHEMA_FILE = Path(__file__).with_name("schema.sql")


def _sqlite_path(url: str) -> str:
    """'sqlite:///./crm.db' -> './crm.db', 'sqlite:////data/crm.db' -> '/data/crm.db'."""
    prefix = "sqlite:///"
    if not url.startswith(prefix):
        raise ValueError(f"DATABASE_URL must start with {prefix} (got {url!r})")
    return url[len(prefix):]


DB_PATH = _sqlite_path(DATABASE_URL)

# Python date/datetime values are stored as ISO-8601 text ("2026-07-21", "2026-07-21T10:00:00+00:00")...
sqlite3.register_adapter(date, date.isoformat)
sqlite3.register_adapter(datetime, datetime.isoformat)
# ...and columns declared DATE / DATETIME in schema.sql are turned back into date / datetime when read.
sqlite3.register_converter("DATE", lambda raw: date.fromisoformat(raw.decode()))
sqlite3.register_converter("DATETIME", lambda raw: datetime.fromisoformat(raw.decode()))


def connect() -> sqlite3.Connection:
    # check_same_thread=False: FastAPI may open the connection in one worker thread and use it in another;
    # each request still gets its own connection (see get_db).
    conn = sqlite3.connect(DB_PATH, detect_types=sqlite3.PARSE_DECLTYPES, check_same_thread=False)
    conn.row_factory = sqlite3.Row  # rows can be read by column name: row["status"]
    conn.execute("PRAGMA foreign_keys = ON")  # SQLite ignores FOREIGN KEY constraints unless this is set
    return conn


def init_db(conn: sqlite3.Connection) -> None:
    """Create any missing tables and indexes."""
    conn.executescript(SCHEMA_FILE.read_text())


def get_db() -> Iterator[sqlite3.Connection]:
    """FastAPI dependency: one connection per request, closed afterwards."""
    conn = connect()
    try:
        yield conn
    finally:
        conn.close()


def utcnow() -> datetime:
    return datetime.now(timezone.utc)
