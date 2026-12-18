"""LDVoice's own data folder starts from the shared one without changing it."""
import json
import sqlite3

from core.data_seed import seed_data_dir


def _shared(root):
    (root / "voices").mkdir(parents=True)
    (root / "engines" / "cosyvoice").mkdir(parents=True)
    (root / "voices" / "a.wav").write_bytes(b"wav")
    (root / "engines" / "cosyvoice" / "big.bin").write_bytes(b"x")
    (root / "prefs.json").write_text("{}", encoding="utf-8")
    for name in (".runtime.lock", "omnivoice.log", ".voicestudio-data-identity.json"):
        (root / name).write_text("x", encoding="utf-8")
    db = sqlite3.connect(root / "omnivoice.db")
    db.execute("pragma journal_mode=wal")
    db.execute("create table t (n integer, plain text, doc text)")
    voice = str(root / "voices" / "a.wav")
    engine = str(root / "engines" / "cosyvoice")
    db.execute("insert into t values (1, ?, ?)", (voice, json.dumps({"v": voice, "e": engine})))
    db.commit()
    return db, voice, engine


def test_copies_once_and_repoints_media_while_source_is_open(tmp_path):
    source, target = tmp_path / "shared", tmp_path / "own"
    live, voice, engine = _shared(source)
    assert seed_data_dir(source, target) is True
    assert sorted(p.name for p in target.iterdir()) == [
        ".shared-data-copied", "omnivoice.db", "prefs.json", "voices",
    ]
    copy = sqlite3.connect(target / "omnivoice.db")
    plain, doc = copy.execute("select plain, doc from t").fetchone()
    copy.close()
    moved = str(target.resolve() / "voices" / "a.wav")
    assert plain == moved
    assert json.loads(doc) == {"v": moved, "e": engine}
    assert live.execute("select plain from t").fetchone() == (voice,)
    live.close()
    (target / "prefs.json").write_text('{"mine": 1}', encoding="utf-8")
    assert seed_data_dir(source, target) is False
    assert "mine" in (target / "prefs.json").read_text(encoding="utf-8")


def test_nothing_to_copy(tmp_path):
    assert seed_data_dir(tmp_path / "missing", tmp_path / "own") is False
    assert not (tmp_path / "own").exists()


def test_deleted_content_is_not_copied_back(tmp_path):
    source, target = tmp_path / "shared", tmp_path / "own"
    _shared(source)[0].close()
    assert seed_data_dir(source, target) is True
    # Settings -> Reset & remove deletes these, then restarts the backend.
    (target / "omnivoice.db").unlink()
    (target / "voices" / "a.wav").unlink()
    assert seed_data_dir(source, target) is False
    assert not (target / "voices" / "a.wav").exists()


def test_folder_already_in_use_counts_as_seeded(tmp_path):
    source, target = tmp_path / "shared", tmp_path / "own"
    _shared(source)[0].close()
    target.mkdir()
    (target / "omnivoice.db").write_bytes(b"")
    assert seed_data_dir(source, target) is False
    (target / "omnivoice.db").unlink()
    assert seed_data_dir(source, target) is False
