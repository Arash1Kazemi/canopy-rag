"""Import the project datasets once and read them from SQLite."""
import csv
import os
import sqlite3
from contextlib import closing
from pathlib import Path

from .registry_csv import hierarchy_from_rows
from .sqlite_hierarchy import SqliteHierarchyRepository

PROJECT = Path(__file__).resolve().parents[2]
SEED_FOLDERS = ("architecture", "case_study", "experiments", "glossary", "metrics",
                "models", "prompts", "registry", "scope")
DOCUMENT_MANIFEST = Path("case_study/documents_manifest.csv")
REAL_FILE_COLUMNS = ("real_file", "real_format")


def database_path():
    return Path(os.environ.get("RAG_DATA_DB", PROJECT / "data" / "project.sqlite"))


def read_csv_file(path):
    with Path(path).open(encoding="utf-8", newline="") as handle:
        return list(csv.DictReader(handle))


def table_name(relative_path):
    return str(relative_path.with_suffix("")).replace("/", "_").replace("\\", "_")


def identifier(name):
    return '"' + name.replace('"', '""') + '"'


def missing_manifest_columns(db):
    table = identifier(table_name(DOCUMENT_MANIFEST))
    columns = {row[1] for row in db.execute(f"PRAGMA table_info({table})")}
    return [column for column in REAL_FILE_COLUMNS if column not in columns]


def upgrade_manifest(db, source):
    missing = missing_manifest_columns(db)
    if not missing:
        return
    table = identifier(table_name(DOCUMENT_MANIFEST))
    rows = read_csv_file(source / DOCUMENT_MANIFEST)
    for column in missing:
        name = identifier(column)
        db.execute(f"ALTER TABLE {table} ADD COLUMN {name} TEXT NOT NULL DEFAULT ''")
        db.executemany(f'UPDATE {table} SET {name} = ? WHERE "file" = ?',
                       ((row.get(column, ""), row["file"]) for row in rows))


def migrate(path=None, *, source=PROJECT):
    """Import new datasets and upgrade old manifests in one transaction."""
    path = database_path() if path is None else Path(path)
    with closing(SqliteHierarchyRepository(path)) as repository:
        db = repository.db
        with db:
            db.execute("BEGIN IMMEDIATE")
            db.execute("CREATE TABLE IF NOT EXISTS seed_datasets (path TEXT PRIMARY KEY)")
            seeded = {row[0] for row in db.execute("SELECT path FROM seed_datasets")}
            for folder in SEED_FOLDERS:
                for file in sorted((source / folder).glob("*.csv")):
                    relative = file.relative_to(source)
                    if relative.as_posix() in seeded:
                        continue
                    table = identifier(table_name(relative))
                    with file.open(encoding="utf-8", newline="") as handle:
                        reader = csv.reader(handle)
                        columns = next(reader)
                        fields = ", ".join(f"{identifier(column)} TEXT NOT NULL" for column in columns)
                        db.execute(f"CREATE TABLE {table} ({fields})")
                        placeholders = ", ".join("?" for _ in columns)
                        db.executemany(f"INSERT INTO {table} VALUES ({placeholders})", reader)
                    db.execute("INSERT INTO seed_datasets VALUES (?)", (relative.as_posix(),))
            if DOCUMENT_MANIFEST.as_posix() in seeded:
                upgrade_manifest(db, source)
            if not seeded and repository.is_empty():
                nodes = _rows(db, Path("registry/node_layer_registry.csv"))
                layers = _rows(db, Path("registry/layer_registry.csv"))
                repository._replace(hierarchy_from_rows(nodes, layers))
    return path


def _rows(db, relative):
    db.row_factory = sqlite3.Row
    return [dict(row) for row in db.execute(f"SELECT * FROM {identifier(table_name(relative))} ORDER BY rowid")]


def project_rows(path):
    """Use SQLite for project datasets and CSV for explicit external inputs."""
    path = Path(path)
    relative = path.resolve().relative_to(PROJECT) if path.resolve().is_relative_to(PROJECT) else None
    if relative is None or len(relative.parts) != 2 or relative.parts[0] not in SEED_FOLDERS:
        return read_csv_file(path)
    database = database_path()
    if not database.is_file():
        migrate(database)
    with closing(sqlite3.connect(database)) as db:
        has_seed_table = db.execute(
            "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = 'seed_datasets'"
        ).fetchone()
        seeded = has_seed_table and db.execute(
            "SELECT 1 FROM seed_datasets WHERE path = ?", (relative.as_posix(),)
        ).fetchone()
        if seeded and (relative != DOCUMENT_MANIFEST or not missing_manifest_columns(db)):
            return _rows(db, relative)
    migrate(database)
    with closing(sqlite3.connect(database)) as db:
        return _rows(db, relative)
