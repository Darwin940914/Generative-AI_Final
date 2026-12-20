"""SQLite：存個人常備調味料清單（含上次有沒有勾選），下次打開不用重打。"""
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
    """建表；第一次啟動時塞入預設調味料。"""
    settings.db_path.parent.mkdir(parents=True, exist_ok=True)
    with get_conn() as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS seasonings (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                name       TEXT    NOT NULL UNIQUE,
                checked    INTEGER NOT NULL DEFAULT 1,
                created_at TEXT    NOT NULL DEFAULT (datetime('now', 'localtime'))
            )
            """
        )
        (count,) = conn.execute("SELECT COUNT(*) FROM seasonings").fetchone()
        if count == 0:
            conn.executemany(
                "INSERT INTO seasonings (name) VALUES (?)",
                [(name,) for name in DEFAULT_SEASONINGS],
            )


def _row_to_dict(row: sqlite3.Row) -> dict:
    return {"id": row["id"], "name": row["name"], "checked": bool(row["checked"])}


def list_seasonings() -> list[dict]:
    with get_conn() as conn:
        rows = conn.execute("SELECT id, name, checked FROM seasonings ORDER BY id").fetchall()
    return [_row_to_dict(r) for r in rows]


def add_seasoning(name: str, checked: bool = True) -> dict:
    try:
        with get_conn() as conn:
            cur = conn.execute(
                "INSERT INTO seasonings (name, checked) VALUES (?, ?)", (name, int(checked))
            )
            new_id = cur.lastrowid
    except sqlite3.IntegrityError as e:
        raise DuplicateNameError(name) from e
    return {"id": new_id, "name": name, "checked": checked}


def update_seasoning(seasoning_id: int, *, name: str | None = None, checked: bool | None = None) -> dict:
    try:
        with get_conn() as conn:
            if name is not None:
                conn.execute("UPDATE seasonings SET name = ? WHERE id = ?", (name, seasoning_id))
            if checked is not None:
                conn.execute(
                    "UPDATE seasonings SET checked = ? WHERE id = ?", (int(checked), seasoning_id)
                )
            row = conn.execute(
                "SELECT id, name, checked FROM seasonings WHERE id = ?", (seasoning_id,)
            ).fetchone()
    except sqlite3.IntegrityError as e:
        raise DuplicateNameError(name or "") from e
    if row is None:
        raise NotFoundError(seasoning_id)
    return _row_to_dict(row)


def delete_seasoning(seasoning_id: int) -> None:
    with get_conn() as conn:
        cur = conn.execute("DELETE FROM seasonings WHERE id = ?", (seasoning_id,))
        if cur.rowcount == 0:
            raise NotFoundError(seasoning_id)
