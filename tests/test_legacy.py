import sqlite3
from sqlmodel import Session, select
from models.user_models import User
from scripts.import_legacy import import_users
from utils.password_hash import hash_password


def test_legacy_import_is_idempotent_and_preserves_source(engine, tmp_path):
    path = tmp_path / "old.db"
    password_hash = hash_password("old-password")
    with sqlite3.connect(path) as db:
        db.execute('CREATE TABLE user (id INTEGER PRIMARY KEY, email TEXT, hashed_password TEXT, role TEXT)')
        db.execute('INSERT INTO user VALUES (1, ?, ?, ?)', ("old@example.com", password_hash, "admin"))
    original = path.read_bytes()
    assert import_users(path, engine) == 1
    assert import_users(path, engine) == 0
    assert path.read_bytes() == original
    with Session(engine) as db:
        user = db.exec(select(User)).one()
        assert user.password_hash == password_hash
        assert user.role == "admin"
