"""Safe Online SQLite Database Backup Utility for WAL Mode.

WAL Concurrency & Backup Safety Explanation:
---------------------------------------------
In SQLite Write-Ahead Logging (WAL) mode:
1. Active transactions write changes into `<dbname>-wal`.
2. Reader concurrency is coordinated via shared-memory index `<dbname>-shm`.
3. Performing a naive filesystem copy (`cp` or `shutil.copy`) of `<dbname>` while
   writers are active can produce a corrupt or inconsistent snapshot because:
   - Modifications in the `-wal` file may be in-flight or uncommitted.
   - Pages in the main database file may be updated mid-copy (torn pages).
   - The copied file lacks the corresponding `-wal` frame state.

The correct, production-safe approach:
--------------------------------------
1. Use the SQLite Online Backup API (`sqlite3.Connection.backup()`):
   - SQLite locks pages momentarily on a per-page basis during the copy.
   - Concurrent writers and readers are NOT blocked.
   - Any writes occurring during the backup automatically trigger retry on
     modified pages so the destination is guaranteed to be a point-in-time,
     transactionally consistent database file.
2. Optionally issue `PRAGMA wal_checkpoint(PASSIVE)` to flush committed transactions
   into the main database file before streaming.
3. Validate the backup with `PRAGMA integrity_check` upon completion.
"""

import os
import sys
import sqlite3
import logging
from datetime import datetime, timezone
from typing import Optional, Tuple

logger = logging.getLogger(__name__)


def get_default_db_path() -> str:
    if os.path.exists("ibvap.db"):
        return "ibvap.db"
    elif os.path.exists("backend/ibvap.db"):
        return "backend/ibvap.db"
    return os.getenv("SQLITE_DB_PATH", "ibvap.db")


def create_safe_backup(
    source_path: Optional[str] = None,
    dest_path: Optional[str] = None,
    checkpoint: bool = True,
) -> Tuple[str, bool, str]:
    """Creates a point-in-time, transactionally consistent backup of an active SQLite database.

    Args:
        source_path: Path to live SQLite database.
        dest_path: Path for destination backup file (defaults to data/backups/ibvap_backup_<timestamp>.db).
        checkpoint: Whether to execute PRAGMA wal_checkpoint(PASSIVE) before backup.

    Returns:
        Tuple of (destination_filepath, is_valid, integrity_message)
    """
    src = source_path or get_default_db_path()
    if not os.path.exists(src):
        raise FileNotFoundError(f"Source database '{src}' does not exist.")

    if not dest_path:
        backup_dir = "data/backups" if os.path.exists("data") else "backend/data/backups"
        os.makedirs(backup_dir, exist_ok=True)
        ts = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        dest = os.path.join(backup_dir, f"ibvap_backup_{ts}.db")
    else:
        dest = dest_path
        os.makedirs(os.path.dirname(os.path.abspath(dest)), exist_ok=True)

    # 1. Connect to live database
    src_conn = sqlite3.connect(src)

    # 2. Optional passive checkpoint to flush committed WAL frames without waiting for locks
    if checkpoint:
        try:
            src_conn.execute("PRAGMA wal_checkpoint(PASSIVE);")
        except Exception as err:
            logger.warning("Passive WAL checkpoint encountered exception: %s", err)

    # 3. Open destination database and invoke SQLite Online Backup API
    dest_conn = sqlite3.connect(dest)
    try:
        # Pages=-1 copies all pages in a single call with atomic page lock
        src_conn.backup(dest_conn, pages=-1)
    finally:
        dest_conn.close()
        src_conn.close()

    # 4. Verify backup integrity
    verify_conn = sqlite3.connect(dest)
    try:
        status = verify_conn.execute("PRAGMA integrity_check;").fetchone()[0]
        is_valid = (status.lower() == "ok")
    finally:
        verify_conn.close()

    return dest, is_valid, status


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    dest_arg = sys.argv[1] if len(sys.argv) > 1 else None
    print("Initiating safe SQLite online backup...")
    out_file, ok, msg = create_safe_backup(dest_path=dest_arg)
    print(f"Backup destination : {out_file}")
    print(f"File size          : {os.path.getsize(out_file)} bytes")
    print(f"Integrity check    : {msg} (Valid: {ok})")
    sys.exit(0 if ok else 1)
