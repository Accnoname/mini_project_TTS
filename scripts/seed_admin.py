import argparse
from getpass import getpass
from pydantic import ValidationError
from sqlmodel import Session, select
from database import engine
from models.user_models import Role, User
from schemas.user_schema import UserRegister
from services.rbac import seed_roles
from utils.password_hash import hash_password


def seed_admin(db: Session, data: UserRegister) -> bool:
    seed_roles(db)
    existing = db.exec(select(User).where(User.email == str(data.email))).first()
    if existing:
        if existing.role != "admin":
            db.rollback()
            raise ValueError("Email already belongs to a regular user.")
        db.commit()
        return False
    role = db.exec(select(Role).where(Role.name == "admin")).one()
    db.add(User(email=str(data.email), username=data.username or str(data.email),
                password_hash=hash_password(data.password), full_name=data.full_name, roles=[role]))
    db.commit()
    return True


def main():
    parser = argparse.ArgumentParser(description="Seed RBAC and create an admin (migrate first)")
    parser.add_argument("email")
    args = parser.parse_args()
    try:
        data = UserRegister(email=args.email, password=getpass("Admin password (8+ characters): "))
        with Session(engine) as db:
            created = seed_admin(db, data)
    except (ValidationError, ValueError) as error:
        parser.exit(1, f"{error}\n")
    print("Admin created." if created else "Admin already exists.")


if __name__ == "__main__":
    main()
