"""SQLite：存常備調味料清單（含上次有沒有勾選）。
每個瀏覽器有自己的匿名編號（owner），放到線上時大家的清單不會混在一起。"""
import sqlite3
from collections.abc import Iterator
from contextlib import contextmanager

from .config import settings

DEFAULT_SEASONINGS = ["鹽", "醬油", "糖", "沙拉油", "白胡椒粉"]


class DuplicateNameError(Exception):
    pass


class NotFoundError(Exception):
    pass


@contextmanager
def get_conn() -> Iterator[sqlite3.Connection]:
    conn = sqlite3.connect(settings.db_path)
    conn.row_factory = sqlite3.Row
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db() -> None:
    settings.db_path.parent.mkdir(parents=True, exist_ok=True)
    with get_conn() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS owners (
                owner      TEXT PRIMARY KEY,
                created_at TEXT NOT NULL DEFAULT (datetime('now', 'localtime'))
            );
            CREATE TABLE IF NOT EXISTS user_seasonings (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                owner      TEXT    NOT NULL,
                name       TEXT    NOT NULL,
                checked    INTEGER NOT NULL DEFAULT 1,
                created_at TEXT    NOT NULL DEFAULT (datetime('now', 'localtime')),
                UNIQUE (owner, name)
            );
            """
        )


def _ensure_owner(conn: sqlite3.Connection, owner: str) -> None:
    """第一次看到這個使用者時，幫他放入預設調味料。"""
    cur = conn.execute("INSERT OR IGNORE INTO owners (owner) VALUES (?)", (owner,))
    if cur.rowcount == 1:
        conn.executemany(
            "INSERT INTO user_seasonings (owner, name) VALUES (?, ?)",
            [(owner, name) for name in DEFAULT_SEASONINGS],
        )


def _row_to_dict(row: sqlite3.Row) -> dict:
    return {"id": row["id"], "name": row["name"], "checked": bool(row["checked"])}


def list_seasonings(owner: str) -> list[dict]:
    with get_conn() as conn:
        _ensure_owner(conn, owner)
        rows = conn.execute(
            "SELECT id, name, checked FROM user_seasonings WHERE owner = ? ORDER BY id", (owner,)
        ).fetchall()
    return [_row_to_dict(r) for r in rows]


def add_seasoning(owner: str, name: str, checked: bool = True) -> dict:
    try:
        with get_conn() as conn:
            _ensure_owner(conn, owner)
            cur = conn.execute(
                "INSERT INTO user_seasonings (owner, name, checked) VALUES (?, ?, ?)",
                (owner, name, int(checked)),
            )
            new_id = cur.lastrowid
    except sqlite3.IntegrityError as e:
        raise DuplicateNameError(name) from e
    return {"id": new_id, "name": name, "checked": checked}


def update_seasoning(
    owner: str, seasoning_id: int, *, name: str | None = None, checked: bool | None = None
) -> dict:
    try:
        with get_conn() as conn:
            if name is not None:
                conn.execute(
                    "UPDATE user_seasonings SET name = ? WHERE id = ? AND owner = ?",
                    (name, seasoning_id, owner),
                )
            if checked is not None:
                conn.execute(
                    "UPDATE user_seasonings SET checked = ? WHERE id = ? AND owner = ?",
                    (int(checked), seasoning_id, owner),
                )
            row = conn.execute(
                "SELECT id, name, checked FROM user_seasonings WHERE id = ? AND owner = ?",
                (seasoning_id, owner),
            ).fetchone()
    except sqlite3.IntegrityError as e:
        raise DuplicateNameError(name or "") from e
    if row is None:
        raise NotFoundError(seasoning_id)
    return _row_to_dict(row)


def delete_seasoning(owner: str, seasoning_id: int) -> None:
    with get_conn() as conn:
        cur = conn.execute(
            "DELETE FROM user_seasonings WHERE id = ? AND owner = ?", (seasoning_id, owner)
        )
        if cur.rowcount == 0:
            raise NotFoundError(seasoning_id)
