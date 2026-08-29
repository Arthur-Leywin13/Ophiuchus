import sqlite3
import time
from contextlib import contextmanager

import config

DB_PATH = "ophiuchus.db"


def _connect():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


@contextmanager
def get_conn():
    conn = _connect()
    try:
        yield conn
        conn.commit()
    finally:
        conn.close()


def init_db():
    with get_conn() as conn:
        conn.executescript("""
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT
        );

        -- Une ligne par Business Connection (un compte connecté au bot via Secretary Mode)
        CREATE TABLE IF NOT EXISTS business_connections (
            connection_id TEXT PRIMARY KEY,
            business_user_id INTEGER,
            is_enabled INTEGER DEFAULT 1,
            can_reply INTEGER DEFAULT 0,   -- issu du champ 'rights.can_reply' (Bot API >= 9.0)
            ai_enabled INTEGER DEFAULT 1,
            mode TEXT DEFAULT 'auto',       -- 'auto' ou 'manual'
            system_prompt TEXT,
            absence_mode INTEGER DEFAULT 0,
            absence_message TEXT,
            absence_sticker_file_id TEXT,
            connected_at INTEGER
        );

        -- Un enregistrement par (connexion, correspondant) : date du dernier
        -- message d'absence envoyé, pour ne pas le renvoyer avant 1h de silence.
        CREATE TABLE IF NOT EXISTS absence_state (
            connection_id TEXT,
            chat_id TEXT,
            last_sent_at INTEGER,
            PRIMARY KEY (connection_id, chat_id)
        );

        -- Historique par conversation (chat_id à l'intérieur d'une business connection)
        CREATE TABLE IF NOT EXISTS history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            connection_id TEXT,
            chat_id TEXT,
            role TEXT,
            content TEXT,
            created_at INTEGER
        );

        -- Pause manuelle par conversation : le propriétaire a repris la main
        CREATE TABLE IF NOT EXISTS paused_chats (
            connection_id TEXT,
            chat_id TEXT,
            PRIMARY KEY (connection_id, chat_id)
        );
        """)


# ---------- Réglages globaux ----------

def get_setting(key, default=None):
    with get_conn() as conn:
        row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
        return row["value"] if row else default


def set_setting(key, value):
    with get_conn() as conn:
        conn.execute("""
            INSERT INTO settings (key, value) VALUES (?, ?)
            ON CONFLICT(key) DO UPDATE SET value = excluded.value
        """, (key, str(value)))


# ---------- Business connections ----------

def upsert_business_connection(connection_id, business_user_id, is_enabled, can_reply):
    with get_conn() as conn:
        conn.execute("""
            INSERT INTO business_connections
                (connection_id, business_user_id, is_enabled, can_reply, connected_at)
            VALUES (?, ?, ?, ?, ?)
            ON CONFLICT(connection_id) DO UPDATE SET
                business_user_id = excluded.business_user_id,
                is_enabled = excluded.is_enabled,
                can_reply = excluded.can_reply
        """, (connection_id, business_user_id, int(is_enabled), int(can_reply), int(time.time())))


def get_business_connection(connection_id):
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM business_connections WHERE connection_id = ?", (connection_id,)
        ).fetchone()
        return dict(row) if row else None


def get_latest_business_connection():
    """Renvoie la connexion active la plus récente (usage interne/fallback)."""
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM business_connections WHERE is_enabled = 1 ORDER BY connected_at DESC LIMIT 1"
        ).fetchone()
        return dict(row) if row else None


def get_connection_by_owner(user_id):
    """
    Renvoie la connexion active appartenant au compte Telegram donné.
    Chaque utilisateur ayant connecté son propre compte au bot ne gère que sa
    propre connexion — c'est ce qui permet à chacun de définir son propre
    message/sticker d'absence indépendamment des autres.
    """
    with get_conn() as conn:
        row = conn.execute(
            "SELECT * FROM business_connections WHERE business_user_id = ? AND is_enabled = 1 "
            "ORDER BY connected_at DESC LIMIT 1",
            (user_id,)
        ).fetchone()
        return dict(row) if row else None


def set_connection_field(connection_id, field, value):
    assert field in {
        "ai_enabled", "mode", "system_prompt", "is_enabled", "can_reply",
        "absence_mode", "absence_message", "absence_sticker_file_id"
    }
    with get_conn() as conn:
        conn.execute(f"UPDATE business_connections SET {field} = ? WHERE connection_id = ?", (value, connection_id))


def disable_business_connection(connection_id):
    set_connection_field(connection_id, "is_enabled", 0)


# ---------- Mode Absence : throttle par correspondant ----------

def get_last_absence_sent(connection_id, chat_id):
    with get_conn() as conn:
        row = conn.execute(
            "SELECT last_sent_at FROM absence_state WHERE connection_id = ? AND chat_id = ?",
            (connection_id, str(chat_id))
        ).fetchone()
        return row["last_sent_at"] if row else None


def set_last_absence_sent(connection_id, chat_id, timestamp):
    with get_conn() as conn:
        conn.execute("""
            INSERT INTO absence_state (connection_id, chat_id, last_sent_at)
            VALUES (?, ?, ?)
            ON CONFLICT(connection_id, chat_id) DO UPDATE SET last_sent_at = excluded.last_sent_at
        """, (connection_id, str(chat_id), timestamp))


# ---------- Historique ----------

def add_history(connection_id, chat_id, role, content, max_messages):
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO history (connection_id, chat_id, role, content, created_at) VALUES (?, ?, ?, ?, ?)",
            (connection_id, str(chat_id), role, content, int(time.time()))
        )
        conn.execute("""
            DELETE FROM history WHERE id IN (
                SELECT id FROM history
                WHERE connection_id = ? AND chat_id = ?
                ORDER BY created_at DESC
                LIMIT -1 OFFSET ?
            )
        """, (connection_id, str(chat_id), max_messages))


def get_history(connection_id, chat_id):
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT role, content FROM history WHERE connection_id = ? AND chat_id = ? ORDER BY created_at ASC",
            (connection_id, str(chat_id))
        ).fetchall()
        return [dict(r) for r in rows]


# ---------- Pause manuelle (le propriétaire reprend la conversation) ----------

def pause_chat(connection_id, chat_id):
    with get_conn() as conn:
        conn.execute(
            "INSERT OR IGNORE INTO paused_chats (connection_id, chat_id) VALUES (?, ?)",
            (connection_id, str(chat_id))
        )


def resume_chat(connection_id, chat_id):
    with get_conn() as conn:
        conn.execute(
            "DELETE FROM paused_chats WHERE connection_id = ? AND chat_id = ?",
            (connection_id, str(chat_id))
        )


def is_chat_paused(connection_id, chat_id):
    with get_conn() as conn:
        row = conn.execute(
            "SELECT 1 FROM paused_chats WHERE connection_id = ? AND chat_id = ?",
            (connection_id, str(chat_id))
        ).fetchone()
        return row is not None
