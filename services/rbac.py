from sqlmodel import Session, select
from models.user_models import Permission, Role

PERMISSIONS = ("products.create", "products.update", "products.delete", "categories.create", "users.read", "sync.run")


def seed_roles(db: Session):
    """Explicit seed command; never executed for each HTTP request."""
    permissions = {}
    for code in PERMISSIONS:
        permission = db.exec(select(Permission).where(Permission.code == code)).first()
        if not permission:
            permission = Permission(name=code, code=code)
            db.add(permission)
        permissions[code] = permission
    db.flush()
    for name in ("user", "admin"):
        role = db.exec(select(Role).where(Role.name == name)).first()
        if role is None:
            role = Role(name=name, description=f"Built-in {name}")
            db.add(role)
        if name == "admin":
            existing = {p.code for p in role.permissions}
            role.permissions.extend(p for code, p in permissions.items() if code not in existing)
    db.flush()
