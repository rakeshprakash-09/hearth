"""Upload limits: the household storage cap (MAX_TOTAL_STORAGE_MB) rejects an
upload with 507 and leaves no blob behind on disk.

Run with: python -m app.test_files
"""

import io
import os
import tempfile
from datetime import datetime, timezone

from fastapi import BackgroundTasks, HTTPException, UploadFile

from . import config
from .db import get_connection, init_db
from .routes import files


def upload(conn, size):
    return files.upload_file(
        BackgroundTasks(),
        recipient_device_id="b",
        file=UploadFile(file=io.BytesIO(b"x" * size), filename="f.bin"),
        device={"id": "a"},
        conn=conn,
    )


def main():
    tmp_dir = tempfile.mkdtemp()
    config.DB_PATH = os.path.join(tmp_dir, "test.db")
    # files.py binds these at import time, so patch the module, not config
    files.FILES_DIR = os.path.join(tmp_dir, "files")
    files.MAX_TOTAL_STORAGE_BYTES = 1000
    init_db()

    conn = get_connection()
    for device_id in ("a", "b"):
        conn.execute(
            "INSERT INTO devices (id, name, token_hash, created_at) VALUES (?, ?, 'unused', ?)",
            (device_id, device_id, datetime.now(timezone.utc).isoformat()),
        )
    conn.commit()

    assert upload(conn, 600).kind == "file"
    try:
        upload(conn, 600)
        raise AssertionError("expected 507 once the storage cap is exceeded")
    except HTTPException as e:
        assert e.status_code == 507, e.status_code
    assert len(os.listdir(files.FILES_DIR)) == 1, os.listdir(files.FILES_DIR)
    conn.close()
    print("storage cap OK: over-limit upload rejected, no blob left behind")
    print("files self-check OK")


if __name__ == "__main__":
    main()
