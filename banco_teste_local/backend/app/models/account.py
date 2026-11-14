from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Numeric, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.core.timezone import now_brazil


class Account(Base):
    __tablename__ = "accounts"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), unique=True, nullable=False)
    account_number: Mapped[str] = mapped_column(String(20), unique=True, index=True, nullable=False)
    balance: Mapped[Decimal] = mapped_column(Numeric(14, 2), default=Decimal("0.00"), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=now_brazil)
    referred_by_sub_admin_id: Mapped[int | None] = mapped_column(
        ForeignKey("sub_admins.id"), nullable=True, index=True
    )

    user: Mapped["User"] = relationship(back_populates="account")
    referred_by_sub_admin: Mapped["SubAdmin | None"] = relationship(back_populates="referred_accounts")

    @property
    def owner_name(self) -> str:
        return self.user.name
