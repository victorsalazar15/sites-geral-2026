import secrets
from decimal import Decimal

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.core.security import hash_password
from app.models.account import Account
from app.models.sub_admin import SubAdmin


class UsernameAlreadyExistsError(Exception):
    pass


def _generate_referral_code(db: Session) -> str:
    while True:
        candidate = secrets.token_hex(4).upper()
        exists = db.query(SubAdmin).filter(SubAdmin.referral_code == candidate).first()
        if not exists:
            return candidate


def create_sub_admin(db: Session, username: str, password: str, name: str) -> SubAdmin:
    if db.query(SubAdmin).filter(SubAdmin.username == username).first():
        raise UsernameAlreadyExistsError(f"Usuário {username} já existe")

    sub_admin = SubAdmin(
        username=username,
        hashed_password=hash_password(password),
        name=name,
        referral_code=_generate_referral_code(db),
    )
    db.add(sub_admin)
    db.commit()
    db.refresh(sub_admin)
    return sub_admin


def list_sub_admins_with_stats(db: Session) -> list[dict]:
    sub_admins = db.query(SubAdmin).order_by(SubAdmin.created_at).all()

    rows = (
        db.query(
            Account.referred_by_sub_admin_id,
            func.count(Account.id),
            func.coalesce(func.sum(Account.balance), 0),
        )
        .filter(Account.referred_by_sub_admin_id.isnot(None))
        .group_by(Account.referred_by_sub_admin_id)
        .all()
    )
    stats_by_id = {sub_admin_id: (count, total) for sub_admin_id, count, total in rows}

    return [
        {
            "sub_admin": sub_admin,
            "account_count": stats_by_id.get(sub_admin.id, (0, Decimal("0")))[0],
            "total_balance": stats_by_id.get(sub_admin.id, (0, Decimal("0")))[1],
        }
        for sub_admin in sub_admins
    ]
