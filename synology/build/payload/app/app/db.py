"""SQLite persistence and board logic for Dino Done."""

from __future__ import annotations

import os
import random
import sqlite3
from datetime import datetime, timezone, timedelta
from typing import TypedDict

from app import seed_data

DEFAULT_DISPLAY_FROM = "1970-01-01T00:00:00Z"


class ChoreVariant(TypedDict):
    id: int
    icon_path: str


class ChoreEntry(TypedDict):
    id: int
    name: str
    variants: list[ChoreVariant]


def utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def utc_now_offset(seconds: int) -> str:
    return (
        (datetime.now(timezone.utc) + timedelta(seconds=seconds))
        .replace(microsecond=0)
        .isoformat()
        .replace("+00:00", "Z")
    )


def connect(db_path: str) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(conn: sqlite3.Connection) -> None:
    cur = conn.cursor()
    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS actors (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL,
            icon_path TEXT NOT NULL
        );
        CREATE TABLE IF NOT EXISTS chores (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT UNIQUE NOT NULL
        );
        CREATE TABLE IF NOT EXISTS chore_variants (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            chore_id INTEGER NOT NULL,
            icon_path TEXT NOT NULL,
            FOREIGN KEY(chore_id) REFERENCES chores(id)
        );
        CREATE TABLE IF NOT EXISTS chore_copies (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            chore_id INTEGER NOT NULL,
            icon_path TEXT NOT NULL,
            rotation_deg INTEGER NOT NULL,
            actor_id INTEGER,
            created_at TEXT NOT NULL,
            last_moved_at TEXT NOT NULL,
            archived INTEGER NOT NULL DEFAULT 0,
            FOREIGN KEY(chore_id) REFERENCES chores(id),
            FOREIGN KEY(actor_id) REFERENCES actors(id)
        );
        CREATE TABLE IF NOT EXISTS history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            timestamp TEXT NOT NULL,
            copy_id INTEGER NOT NULL,
            from_actor_id INTEGER,
            to_actor_id INTEGER,
            action TEXT NOT NULL,
            FOREIGN KEY(copy_id) REFERENCES chore_copies(id)
        );
        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        );
        """
    )
    conn.commit()


def ensure_settings(conn: sqlite3.Connection) -> None:
    cur = conn.cursor()
    cur.execute("SELECT value FROM settings WHERE key = ?", ("display_from",))
    if cur.fetchone() is None:
        cur.execute(
            "INSERT INTO settings (key, value) VALUES (?, ?)",
            ("display_from", DEFAULT_DISPLAY_FROM),
        )
    conn.commit()


def ensure_seed_data(conn: sqlite3.Connection, rng: random.Random) -> None:
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) AS count FROM actors")
    if cur.fetchone()["count"] == 0:
        for actor in seed_data.ACTORS:
            cur.execute(
                "INSERT INTO actors (name, icon_path) VALUES (?, ?)",
                (actor, seed_data.actor_icon_path(actor)),
            )

    cur.execute("SELECT COUNT(*) AS count FROM chores")
    if cur.fetchone()["count"] == 0:
        for chore in seed_data.CHORES:
            cur.execute(
                "INSERT INTO chores (name) VALUES (?)",
                (chore,),
            )

    cur.execute("SELECT COUNT(*) AS count FROM chore_variants")
    if cur.fetchone()["count"] == 0:
        cur.execute("SELECT id, name FROM chores")
        for row in cur.fetchall():
            paths = seed_data.chore_variant_paths(row["name"], variants=3)
            for path in paths:
                cur.execute(
                    "INSERT INTO chore_variants (chore_id, icon_path) VALUES (?, ?)",
                    (row["id"], path),
                )

    cur.execute("SELECT COUNT(*) AS count FROM chore_copies")
    if cur.fetchone()["count"] == 0:
        spawn_pool_copies(conn, rng)

    conn.commit()


def spawn_pool_copies(conn: sqlite3.Connection, rng: random.Random) -> None:
    cur = conn.cursor()
    cur.execute("SELECT id, name FROM chores")
    chores = cur.fetchall()
    for chore in chores:
        cur.execute(
            "SELECT icon_path FROM chore_variants WHERE chore_id = ?",
            (chore["id"],),
        )
        variants = [row["icon_path"] for row in cur.fetchall()]
        if not variants:
            continue
        icon_path = rng.choice(variants)
        rotation = rng.randint(-45, 45)
        now = utc_now()
        cur.execute(
            """
            INSERT INTO chore_copies
                (chore_id, icon_path, rotation_deg, actor_id, created_at, last_moved_at, archived)
            VALUES (?, ?, ?, ?, ?, ?, 0)
            """,
            (chore["id"], icon_path, rotation, None, now, now),
        )
    conn.commit()


def init_database(db_path: str, rng: random.Random) -> None:
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    conn = connect(db_path)
    try:
        init_db(conn)
        ensure_settings(conn)
        ensure_seed_data(conn, rng)
    finally:
        conn.close()


def get_display_from(conn: sqlite3.Connection) -> str:
    cur = conn.cursor()
    cur.execute("SELECT value FROM settings WHERE key = ?", ("display_from",))
    row = cur.fetchone()
    return row["value"] if row else DEFAULT_DISPLAY_FROM


def set_display_from(conn: sqlite3.Connection, value: str | None) -> str:
    display_from = value or DEFAULT_DISPLAY_FROM
    cur = conn.cursor()
    cur.execute(
        "INSERT INTO settings (key, value) VALUES (?, ?) "
        "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
        ("display_from", display_from),
    )
    conn.commit()
    return display_from


def clear_board(conn: sqlite3.Connection) -> str:
    # Push the display-from ahead of any current timestamps to hide the board.
    return set_display_from(conn, utc_now_offset(1))


def refresh_pool(conn: sqlite3.Connection, rng: random.Random) -> None:
    cur = conn.cursor()
    cur.execute(
        "UPDATE chore_copies SET archived = 1 WHERE actor_id IS NULL AND archived = 0"
    )
    conn.commit()
    spawn_pool_copies(conn, rng)


def move_copy(conn: sqlite3.Connection, copy_id: int, actor_id: int | None) -> None:
    cur = conn.cursor()
    cur.execute(
        "SELECT actor_id FROM chore_copies WHERE id = ?",
        (copy_id,),
    )
    row = cur.fetchone()
    if row is None:
        raise ValueError("Copy not found")
    from_actor_id = row["actor_id"]
    now = utc_now()
    cur.execute(
        "UPDATE chore_copies SET actor_id = ?, last_moved_at = ? WHERE id = ?",
        (actor_id, now, copy_id),
    )
    cur.execute(
        "INSERT INTO history (timestamp, copy_id, from_actor_id, to_actor_id, action) "
        "VALUES (?, ?, ?, ?, ?)",
        (now, copy_id, from_actor_id, actor_id, "move"),
    )
    conn.commit()


def get_board(conn: sqlite3.Connection) -> dict:
    display_from = get_display_from(conn)
    cur = conn.cursor()
    cur.execute("SELECT id, name, icon_path FROM actors ORDER BY id")
    actors = [dict(row) for row in cur.fetchall()]

    cur.execute(
        """
        SELECT chore_copies.id, chore_copies.icon_path, chore_copies.rotation_deg,
               chore_copies.actor_id, chore_copies.last_moved_at,
               chores.name AS chore_name
        FROM chore_copies
        JOIN chores ON chores.id = chore_copies.chore_id
        WHERE chore_copies.archived = 0
          AND chore_copies.last_moved_at >= ?
        ORDER BY chore_copies.id
        """,
        (display_from,),
    )
    copies = [dict(row) for row in cur.fetchall()]

    pool = []
    by_actor = {actor["id"]: [] for actor in actors}

    for copy in copies:
        item = {
            "id": copy["id"],
            "chore": copy["chore_name"],
            "icon_path": copy["icon_path"],
            "rotation": copy["rotation_deg"],
            "last_moved_at": copy["last_moved_at"],
            "actor_id": copy["actor_id"],
        }
        if copy["actor_id"] is None:
            pool.append(item)
        else:
            by_actor.setdefault(copy["actor_id"], []).append(item)

    return {
        "actors": actors,
        "pool": pool,
        "by_actor": by_actor,
        "display_from": display_from,
        "generated_at": utc_now(),
    }


def get_chores(conn: sqlite3.Connection) -> list[ChoreEntry]:
    cur = conn.cursor()
    cur.execute(
        """
        SELECT chores.id AS chore_id, chores.name AS chore_name,
               chore_variants.id AS variant_id, chore_variants.icon_path AS icon_path
        FROM chores
        LEFT JOIN chore_variants ON chore_variants.chore_id = chores.id
        ORDER BY chores.name, chore_variants.id
        """
    )
    chores = {}
    for row in cur.fetchall():
        chore_id = row["chore_id"]
        chore = chores.setdefault(
            chore_id,
            {"id": chore_id, "name": row["chore_name"], "variants": []},
        )
        if row["variant_id"] is not None:
            chore["variants"].append(
                {"id": row["variant_id"], "icon_path": row["icon_path"]}
            )
    return list(chores.values())
