import argparse
from getpass import getpass

from pydantic import ValidationError
from sqlmodel import Session, select

from database import create_db_and_tables, engine
from models.user_models import User
from schemas.user_schema import UserRegister
from utils.password_hash import hash_password


def seed_admin(db: Session, data: UserRegister) -> bool:
    existing = db.exec(select(User).where(User.email == data.email)).first()
    if existing:
        if existing.role != "admin":
            raise ValueError("Email already belongs to a regular user.")
        return False
    db.add(User(email=str(data.email), hashed_password=hash_password(data.password), role="admin"))
    db.commit()
    return True


def main():
    parser = argparse.ArgumentParser(description="Create an admin account for GET /users/all")
    parser.add_argument("email")
    args = parser.parse_args()
    try:
        data = UserRegister(email=args.email, password=getpass("Admin password (8+ characters): "))
    except ValidationError:
        parser.exit(1, "Enter a valid email and a password with at least 8 characters.\n")
    create_db_and_tables()
    with Session(engine) as db:
        try:
            created = seed_admin(db, data)
        except ValueError as error:
            parser.exit(1, f"{error}\n")
    print("Admin created." if created else "Admin already exists.")


if __name__ == "__main__":
    main()
