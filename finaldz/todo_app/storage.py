import os
from contextlib import asynccontextmanager, closing
from pathlib import Path
from sqlite3 import Connection, Row, connect

from fastapi import FastAPI, HTTPException

DATABASE_PATH = Path(
    os.getenv("DATABASE_PATH", os.getenv("DB_PATH", str(Path(__file__).parent / "data" / "todo.db")))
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
            connection.execute("""CREATE TABLE IF NOT EXISTS items (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                description TEXT,
                completed INTEGER NOT NULL DEFAULT 0 CHECK (completed IN (0, 1))
            )""")
    yield


def get_item(db: Connection, item_id: int) -> dict:
    row = db.execute("SELECT * FROM items WHERE id = ?", (item_id,)).fetchone()
    if row is None:
        raise HTTPException(status_code=404, detail="Task not found")
    return dict(row)


def create_item(db: Connection, item) -> dict:
    cursor = db.execute(
        "INSERT INTO items (title, description, completed) VALUES (?, ?, ?)",
        (item.title, item.description, item.completed),
    )
    return get_item(db, cursor.lastrowid)


def list_items(db: Connection) -> list[dict]:
    return [dict(row) for row in db.execute("SELECT * FROM items ORDER BY id")]


def update_item(db: Connection, item_id: int, item) -> dict:
    cursor = db.execute(
        "UPDATE items SET title = ?, description = ?, completed = ? WHERE id = ?",
        (item.title, item.description, item.completed, item_id),
    )
    if cursor.rowcount == 0:
        raise HTTPException(status_code=404, detail="Task not found")
    return get_item(db, item_id)


def delete_item(db: Connection, item_id: int) -> None:
    cursor = db.execute("DELETE FROM items WHERE id = ?", (item_id,))
    if cursor.rowcount == 0:
        raise HTTPException(status_code=404, detail="Task not found")
