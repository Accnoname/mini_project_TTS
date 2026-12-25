"""Explicit, read-only import of week-1 SQLite accounts; sessions require login again."""
import argparse
from pathlib import Path
import sqlite3
from sqlmodel import Session, select
from database import engine
from models.user_models import Role, User
from services.rbac import seed_roles


def import_users(source: Path, target_engine=engine):
    source = source.resolve(strict=True)
    # SQLite URI mode=ro prevents accidental source modification or creation.
    with sqlite3.connect(source.as_uri() + "?mode=ro", uri=True) as old:
        rows = old.execute('SELECT email, hashed_password, role FROM "user"').fetchall()
    count = 0
    with Session(target_engine) as db:
        seed_roles(db)
        for email, password_hash, role_name in rows:
            if db.exec(select(User).where(User.email == email)).first():
                continue
            role = db.exec(select(Role).where(Role.name == ("admin" if role_name == "admin" else "user"))).one()
            db.add(User(email=email, username=email, password_hash=password_hash, roles=[role]))
            count += 1
        db.commit()
    return count


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    args = parser.parse_args()
    print(f"Imported {import_users(args.source)} accounts; source unchanged. Log in again.")


if __name__ == "__main__":
    main()
