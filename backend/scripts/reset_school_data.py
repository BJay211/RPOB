"""Back up and clear SQLite school data while preserving Admin/Principal accounts.

Run from the backend directory: python -m scripts.reset_school_data
"""

from __future__ import annotations

import argparse
import sqlite3
from datetime import datetime
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
DEFAULT_DATABASE = BACKEND_DIR / "school_results.db"
DEFAULT_UPLOADS = BACKEND_DIR / "uploads"


def reset_database(database: Path, uploads: Path) -> Path:
    if not database.is_file():
        raise FileNotFoundError(f"SQLite database not found: {database}")

    backup_directory = database.parent / "backups"
    backup_directory.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    backup_path = backup_directory / f"{database.stem}-{timestamp}{database.suffix}.bak"
    with sqlite3.connect(database) as source, sqlite3.connect(backup_path) as backup:
        source.backup(backup)

    with sqlite3.connect(database) as connection:
        connection.execute("PRAGMA foreign_keys = OFF")
        tables = [
            row[0]
            for row in connection.execute(
                "SELECT name FROM sqlite_master WHERE type = 'table' "
                "AND name NOT LIKE 'sqlite_%' AND name != 'alembic_version'"
            )
        ]
        if "users" not in tables:
            raise RuntimeError("Database has no users table; refusing to reset it")
        authority_count = connection.execute(
            "SELECT COUNT(*) FROM users WHERE role IN ('admin', 'principal')"
        ).fetchone()[0]
        if not authority_count:
            raise RuntimeError("No Admin/Principal account exists; refusing to lock out the school")

        for table in tables:
            if table != "users":
                connection.execute(f' DELETE FROM "{table}"')
        connection.execute("DELETE FROM users WHERE role NOT IN ('admin', 'principal')")
        connection.execute("UPDATE users SET active = 1 WHERE role IN ('admin', 'principal')")
        if "sqlite_sequence" in {
            row[0]
            for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
        }:
            connection.execute("DELETE FROM sqlite_sequence WHERE name != 'users'")
        connection.commit()

    if uploads.is_dir():
        for item in uploads.iterdir():
            if item.is_file() or item.is_symlink():
                item.unlink()

    return backup_path


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--database", type=Path, default=DEFAULT_DATABASE)
    parser.add_argument("--uploads", type=Path, default=DEFAULT_UPLOADS)
    args = parser.parse_args()

    confirmation = input(
        "This will clear classes, students, subjects, results, documents, and teacher accounts. "
        "Admin/Principal accounts will be retained and activated. Type RESET to continue: "
    )
    if confirmation != "RESET":
        print("Reset cancelled; no data was changed.")
        return

    backup = reset_database(args.database.resolve(), args.uploads.resolve())
    print(f"School data cleared. Backup saved to: {backup}")
    print("Admin/Principal accounts were retained. Teacher accounts were removed.")


if __name__ == "__main__":
    main()
