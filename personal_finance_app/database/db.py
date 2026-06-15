"""SQLite veritabanı bağlantı ve işlem yönetimi."""

import os
import sqlite3
from contextlib import contextmanager
from typing import Any, Dict, List, Optional, Tuple

from database.schema import CREATE_TABLES, run_migrations

APP_NAME = "KisiselFinansMerkezi"
DB_FILE_NAME = "finance.db"


def get_data_dir() -> str:
    """Kullanıcı verilerinin saklanacağı kalıcı klasör."""
    local_appdata = os.environ.get("LOCALAPPDATA")
    if local_appdata:
        return os.path.join(local_appdata, APP_NAME)
    return os.path.join(os.path.expanduser("~"), APP_NAME)


def get_db_path() -> str:
    return os.path.join(get_data_dir(), DB_FILE_NAME)


class Database:
    def __init__(self, db_path: Optional[str] = None):
        self.db_path = db_path or get_db_path()
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        self._connection: Optional[sqlite3.Connection] = None

    def connect(self) -> sqlite3.Connection:
        if self._connection is None:
            self._connection = sqlite3.connect(self.db_path)
            self._connection.row_factory = sqlite3.Row
            self._connection.execute("PRAGMA foreign_keys = ON")
        return self._connection

    def close(self) -> None:
        if self._connection is not None:
            self._connection.close()
            self._connection = None

    def initialize(self) -> None:
        conn = self.connect()
        for sql in CREATE_TABLES:
            conn.execute(sql)
        run_migrations(conn)
        conn.commit()

    def execute(self, sql: str, params: Tuple = ()) -> sqlite3.Cursor:
        return self.connect().execute(sql, params)

    def execute_rowcount(self, sql: str, params: Tuple = ()) -> int:
        cursor = self.execute(sql, params)
        return cursor.rowcount if cursor.rowcount is not None else 0

    def executemany(self, sql: str, params_list: List[Tuple]) -> None:
        conn = self.connect()
        conn.executemany(sql, params_list)
        conn.commit()

    def fetchone(self, sql: str, params: Tuple = ()) -> Optional[Dict[str, Any]]:
        cursor = self.execute(sql, params)
        row = cursor.fetchone()
        return dict(row) if row else None

    def fetchall(self, sql: str, params: Tuple = ()) -> List[Dict[str, Any]]:
        cursor = self.execute(sql, params)
        return [dict(row) for row in cursor.fetchall()]

    def commit(self) -> None:
        self.connect().commit()

    def rollback(self) -> None:
        self.connect().rollback()

    @contextmanager
    def transaction(self):
        conn = self.connect()
        try:
            conn.execute("BEGIN IMMEDIATE")
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise

    def last_insert_id(self) -> int:
        row = self.fetchone("SELECT last_insert_rowid() AS id")
        return row["id"] if row else 0


_db_instance: Optional[Database] = None


def get_db() -> Database:
    global _db_instance
    if _db_instance is None:
        _db_instance = Database()
        _db_instance.initialize()
    return _db_instance
