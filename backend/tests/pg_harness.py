"""PGlite test database harness.

Starts PostgreSQL-in-WebAssembly (PGlite) over TCP with the extensions the
BALKADU schema needs, so integration tests run without Docker or a local
PostgreSQL install. PGlite serves ONE connection at a time, so every client in
the test process must share a single connection (see conftest.py).
"""

from __future__ import annotations

import shutil
import socket
import subprocess
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from py_pglite import PGliteConfig, PGliteManager
from py_pglite import extensions as _ext

# py-pglite only registers a few contrib extensions; PGlite ships more.
_ext.SUPPORTED_EXTENSIONS.setdefault("citext", {"module": "@electric-sql/pglite/contrib/citext", "name": "citext"})

EXTENSIONS = ["pgvector", "pg_trgm", "citext"]
WORK_DIR = Path(__file__).resolve().parent / ".pglite"


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


_PACKAGE_JSON = """{
  "name": "balkadu-pglite-test-env",
  "private": true,
  "dependencies": {
    "@electric-sql/pglite": "^0.3.0",
    "@electric-sql/pglite-socket": "^0.0.8"
  }
}
"""


def _ensure_node_deps() -> None:
    """Install PGlite npm packages once. py-pglite's own installer cannot find
    `npm` on Windows (it is `npm.cmd`), so we do it here and disable its check."""
    WORK_DIR.mkdir(exist_ok=True)
    pkg = WORK_DIR / "package.json"
    if not pkg.exists():
        pkg.write_text(_PACKAGE_JSON, encoding="utf-8")
    if not (WORK_DIR / "node_modules" / "@electric-sql" / "pglite").exists():
        npm = shutil.which("npm") or shutil.which("npm.cmd")
        if npm is None:
            raise RuntimeError("npm is required to run integration tests (installs PGlite)")
        subprocess.run([npm, "install", "--no-audit", "--no-fund"], cwd=WORK_DIR, check=True)  # noqa: S603


@contextmanager
def pglite_server() -> Iterator[PGliteConfig]:
    _ensure_node_deps()
    # py-pglite reuses an existing server script, which embeds the TCP port and
    # extension list; remove it so each run gets a fresh one.
    (WORK_DIR / "pglite_manager.js").unlink(missing_ok=True)
    config = PGliteConfig(
        auto_install_deps=False,
        use_tcp=True,
        tcp_port=_free_port(),
        extensions=EXTENSIONS,
        work_dir=WORK_DIR,
        timeout=120,
        log_level="WARNING",
    )
    manager = PGliteManager(config)
    manager.start()
    try:
        if not manager.wait_for_ready_basic(max_retries=60, delay=1.0):
            raise RuntimeError("PGlite did not become ready")
        yield config
    finally:
        manager.stop()
