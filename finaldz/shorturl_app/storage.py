import os
import secrets
from contextlib import asynccontextmanager, closing
from pathlib import Path
from sqlite3 import Connection, IntegrityError, Row, connect

from fastapi import FastAPI, HTTPException

DATABASE_PATH = Path(
    os.getenv("DATABASE_PATH", os.getenv("DB_PATH", str(Path(__file__).parent / "data" / "shorturl.db")))
)


def _connect() -> Connection:
    connection = connect(DATABASE_PATH, timeout=30)
    connection.row_factory = Row
    return connection


def get_db():
    with closing(_connect()) as connection:
        with connection:
            yield connection


@asynccontextmanager
async def lifespan(_app: FastAPI):
    DATABASE_PATH.parent.mkdir(parents=True, exist_ok=True)
    with closing(_connect()) as connection:
        with connection:
            connection.execute("""CREATE TABLE IF NOT EXISTS links (
                short_id TEXT PRIMARY KEY,
                full_url TEXT NOT NULL
            )""")
    yield


def get_link(db: Connection, short_id: str) -> dict:
    row = db.execute("SELECT * FROM links WHERE short_id = ?", (short_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Link not found")
    return dict(row)


def create_link(db: Connection, full_url: str) -> dict:
    for _ in range(10):
        short_id = secrets.token_urlsafe(6)
        try:
            db.execute("INSERT INTO links (short_id, full_url) VALUES (?, ?)", (short_id, full_url))
            return {"short_id": short_id, "full_url": full_url}
        except IntegrityError:
            continue
    raise HTTPException(status_code=503, detail="Could not allocate short ID")
