import hashlib
import secrets
from datetime import timedelta

from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.email import build_password_reset_email_html, send_email
from app.core.security import hash_password
from app.core.timezone import now_brazil
from app.models.password_reset_token import PasswordResetToken
from app.models.user import User

RESET_TOKEN_TTL = timedelta(hours=1)


class InvalidResetTokenError(Exception):
    pass


def _hash_token(raw_token: str) -> str:
    return hashlib.sha256(raw_token.encode()).hexdigest()


def trigger_password_reset(db: Session, user: User, issued_by: str) -> tuple[str, bool]:
    """Generates a reset token for the user, emails it if SMTP is configured, and always
    returns (reset_link, email_sent) so the caller (an admin panel) can show the link as
    a manual-delivery fallback regardless of whether the email actually went out."""
    raw_token = secrets.token_urlsafe(32)
    token = PasswordResetToken(
        user_id=user.id,
        token_hash=_hash_token(raw_token),
        expires_at=now_brazil() + RESET_TOKEN_TTL,
        issued_by=issued_by,
    )
    db.add(token)
    db.commit()

    reset_link = f"{settings.public_web_base_url}/redefinir-senha?token={raw_token}"
    email_sent = send_email(
        to_email=user.email,
        subject="Redefinição de senha — AçaíBank",
        html_body=build_password_reset_email_html(user.name, reset_link),
    )
    return reset_link, email_sent


def redeem_reset_token(db: Session, raw_token: str, new_password: str) -> User:
    token = db.query(PasswordResetToken).filter(PasswordResetToken.token_hash == _hash_token(raw_token)).first()
    # expires_at round-trips from SQLite as a naive datetime even though it was written
    # from an aware now_brazil() value, so compare against a naive "now" too.
    if token is None or token.used_at is not None or token.expires_at < now_brazil().replace(tzinfo=None):
        raise InvalidResetTokenError("Link de redefinição inválido ou expirado")

    user = db.query(User).filter(User.id == token.user_id).first()
    if user is None:
        raise InvalidResetTokenError("Link de redefinição inválido ou expirado")

    user.hashed_password = hash_password(new_password)
    token.used_at = now_brazil()
    db.commit()
    return user
