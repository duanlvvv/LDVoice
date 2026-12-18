"""First start on LDVoice's own data directory: copy what the shared one holds.

Until 1.0.2 LDVoice stored its data in the same ``OmniVoice`` folder as the
other apps built from the same source, so whichever app opened second attached
to the first one's backend. The old folder is only read: the other app may be
running on it right now, and it stays a fallback.
"""
from __future__ import annotations

import logging
import os
from pathlib import Path
import shutil
import sqlite3

logger = logging.getLogger("omnivoice.data_seed")

_DB = "omnivoice.db"
# Outlives the database: deleting your content in Settings must not bring it back.
_MARKER = ".shared-data-copied"
# Media whose absolute paths are stored in the database. Engines are not here:
# they are shared in place through OMNIVOICE_ENGINES_DIR, never copied.
_MEDIA_DIRS = ("voices", "outputs", "dub_jobs", "preview")


def _skipped(name: str) -> bool:
    """State of the other process or of one exact folder, or multi-GB engines."""
    return (
        name in {"engines", "run_sentinel.json", "gpu_self_test.json", "crash_log.txt"}
        or name.startswith((_DB, "omnivoice.log"))
        or name.endswith((".lock", "-data-identity.json"))
    )


def _repoint_media(db: sqlite3.Connection, source: Path, target: Path) -> None:
    """Point stored absolute media paths at the copies, plain and JSON-escaped."""
    pairs = []
    for name in _MEDIA_DIRS:
        old, new = str(source / name) + os.sep, str(target / name) + os.sep
        pairs.append((old, new))
        if "\\" in old:
            pairs.append((old.replace("\\", "\\\\"), new.replace("\\", "\\\\")))
    tables = db.execute(
        "select name from sqlite_master where type='table' and name not like 'sqlite_%'"
    ).fetchall()
    for (table,) in tables:
        for column in db.execute(f'pragma table_info("{table}")').fetchall():
            for old, new in pairs:
                db.execute(
                    f'update "{table}" set "{column[1]}" = replace("{column[1]}", ?, ?) '
                    f'where typeof("{column[1]}") = \'text\' and instr("{column[1]}", ?) > 0',
                    (old, new, old),
                )


def seed_data_dir(source: str | os.PathLike[str], target: str | os.PathLike[str]) -> bool:
    """Copy *source* into *target* once. The marker is written after the database,
    which lands last, so an interrupted copy is simply repeated on the next start."""
    source, target = Path(source).resolve(), Path(target).resolve()
    marker = target / _MARKER
    if source == target or marker.exists():
        return False
    if (target / _DB).exists():
        marker.touch()
        return False
    if not (source / _DB).is_file():
        return False
    target.mkdir(parents=True, exist_ok=True)
    for entry in source.iterdir():
        if _skipped(entry.name):
            continue
        if entry.is_dir():
            shutil.copytree(entry, target / entry.name, dirs_exist_ok=True)
        else:
            shutil.copy2(entry, target / entry.name)
    partial = target / f"{_DB}.partial"
    partial.unlink(missing_ok=True)
    # The backup API gives a consistent copy even while the other app writes.
    live = sqlite3.connect(f"{(source / _DB).as_uri()}?mode=ro", uri=True, timeout=30)
    copy = sqlite3.connect(partial)
    try:
        live.backup(copy)
        _repoint_media(copy, source, target)
        copy.commit()
        copy.execute("pragma wal_checkpoint(truncate)")
        copy.execute("pragma journal_mode=delete")
    finally:
        copy.close()
        live.close()
    os.replace(partial, target / _DB)
    marker.touch()
    logger.info("Copied the shared data folder into LDVoice's own")
    return True


def seed_from_environment(target: str) -> None:
    """The desktop shell names the old folder; nothing happens without it."""
    source = os.environ.get("OMNIVOICE_SEED_DATA_DIR", "").strip()
    if source:
        seed_data_dir(source, target)
