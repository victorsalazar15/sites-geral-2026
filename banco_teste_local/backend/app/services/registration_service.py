from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models.sub_admin import SubAdmin
from app.models.user import User
from app.services.account_service import create_account_for_user


class EmailAlreadyRegisteredError(Exception):
    pass


def register_new_user(
    db: Session,
    name: str,
    email: str,
    password: str,
    referral_code: str | None = None,
) -> User:
    if db.query(User).filter(User.email == email).first():
        raise EmailAlreadyRegisteredError("Email já cadastrado")

    sub_admin_id = None
    if referral_code:
        sub_admin = (
            db.query(SubAdmin)
            .filter(SubAdmin.referral_code == referral_code, SubAdmin.is_active.is_(True))
            .first()
        )
        # An unknown/inactive referral code doesn't block registration — it's just ignored.
        sub_admin_id = sub_admin.id if sub_admin else None

    user = User(name=name, email=email, hashed_password=hash_password(password))
    db.add(user)
    db.flush()
    create_account_for_user(db, user.id, referred_by_sub_admin_id=sub_admin_id)
    db.commit()
    db.refresh(user)
    return user
