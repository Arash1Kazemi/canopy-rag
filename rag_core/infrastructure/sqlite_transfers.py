"""Persist transfer attempts and retrieve the latest eligible package."""
import sqlite3
from contextlib import closing
from dataclasses import astuple

from ..workflows.transfers import TransferPackage

SCHEMA = """
CREATE TABLE IF NOT EXISTS transfer_packages (
    sequence INTEGER PRIMARY KEY,
    run_id TEXT NOT NULL UNIQUE,
    source_node_id TEXT NOT NULL,
    target_node_id TEXT NOT NULL,
    detail_level TEXT NOT NULL,
    content TEXT NOT NULL,
    lowest_score INTEGER,
    hold_reason TEXT NOT NULL,
    CHECK (hold_reason <> '' OR (lowest_score IS NOT NULL AND lowest_score BETWEEN 0 AND 20))
);
"""
COLUMNS = "run_id, source_node_id, target_node_id, detail_level, content, lowest_score, hold_reason"


def save_transfer(path, package):
    with closing(sqlite3.connect(path)) as db:
        db.execute(SCHEMA)
        with db:
            db.execute(f"INSERT INTO transfer_packages ({COLUMNS}) VALUES (?, ?, ?, ?, ?, ?, ?)", astuple(package))


def latest_transfer(path, source_node_id, target_node_id, detail_level, threshold):
    with closing(sqlite3.connect(path)) as db:
        db.execute(SCHEMA)
        pair = (source_node_id, target_node_id)
        # Both reads share a snapshot, so a concurrent prepare cannot change the fallback warning.
        db.execute("BEGIN")
        newest = db.execute(
            "SELECT run_id FROM transfer_packages WHERE source_node_id = ? AND target_node_id = ? ORDER BY rowid DESC LIMIT 1",
            pair,
        ).fetchone()
        eligible = db.execute(
            f"""SELECT {COLUMNS} FROM transfer_packages
                WHERE source_node_id = ? AND target_node_id = ? AND detail_level = ?
                  AND hold_reason = '' AND lowest_score >= ?
                ORDER BY rowid DESC LIMIT 1""",
            (*pair, detail_level, threshold),
        ).fetchone()
    if eligible is None:
        return None, False
    package = TransferPackage(*eligible)
    return package, package.run_id != newest[0]
