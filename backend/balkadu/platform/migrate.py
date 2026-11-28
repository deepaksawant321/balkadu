"""SQL-first migration runner.

Applies database/migrations/NNNN_*.sql in order, recording each file and its SHA-256 in
public.schema_migrations. A recorded file whose content later changes is an error
(migrations are immutable once applied; write a new one instead).

Usage:  python -m balkadu.platform.migrate [--dsn postgresql://...] [--dir PATH]
"""

from __future__ import annotations

import argparse
import hashlib
import re
import sys
from pathlib import Path

import psycopg

DEFAULT_DIR = Path(__file__).resolve().parents[3] / "database" / "migrations"
_NAME = re.compile(r"^(\d{4})_[a-z0-9_]+\.sql$")


class MigrationError(RuntimeError):
    pass


def discover(directory: Path) -> list[Path]:
    files = [p for p in directory.iterdir() if _NAME.match(p.name) and not p.name.startswith("9999")]
    return sorted(files, key=lambda p: p.name)


def apply_all(dsn: str, directory: Path = DEFAULT_DIR) -> list[str]:
    applied: list[str] = []
    with psycopg.connect(dsn, autocommit=True) as conn:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS public.schema_migrations (
              filename   text PRIMARY KEY,
              sha256     text NOT NULL,
              applied_at timestamptz NOT NULL DEFAULT now()
            )
            """
        )
        done = dict(conn.execute("SELECT filename, sha256 FROM public.schema_migrations").fetchall())
        for path in discover(directory):
            sql = path.read_text(encoding="utf-8")
            digest = hashlib.sha256(sql.encode("utf-8")).hexdigest()
            if path.name in done:
                if done[path.name] != digest:
                    raise MigrationError(f"{path.name} changed after it was applied")
                continue
            # Each file manages its own BEGIN/COMMIT.
            conn.execute(sql)
            conn.execute(
                "INSERT INTO public.schema_migrations (filename, sha256) VALUES (%s, %s)",
                (path.name, digest),
            )
            applied.append(path.name)
    return applied


def _sync_dsn(url: str) -> str:
    return url.replace("postgresql+psycopg://", "postgresql://")


def main(argv: list[str] | None = None) -> int:
    from balkadu.platform.config import get_settings

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dsn", default=None)
    parser.add_argument("--dir", type=Path, default=DEFAULT_DIR)
    args = parser.parse_args(argv)
    dsn = args.dsn or _sync_dsn(get_settings().database_url)
    for name in apply_all(dsn, args.dir):
        print(f"applied {name}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
