from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

if TYPE_CHECKING:
    from app.models.emprestimo import Emprestimo


class Contrato(Base):
    """Contrato do emprestimo e o registro do aceite eletronico."""

    __tablename__ = "contratos"

    id: Mapped[int] = mapped_column(primary_key=True)
    emprestimo_id: Mapped[int] = mapped_column(
        ForeignKey("emprestimos.id", ondelete="CASCADE"), nullable=False, unique=True, index=True
    )
    numero: Mapped[str] = mapped_column(String(30), nullable=False, unique=True)

    aceito_em: Mapped[datetime | None] = mapped_column(DateTime)
    aceito_ip: Mapped[str | None] = mapped_column(String(45))
    aceito_nome: Mapped[str | None] = mapped_column(String(160))
    aceito_agente: Mapped[str | None] = mapped_column(String(255))

    criado_em: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)

    emprestimo: Mapped["Emprestimo"] = relationship(back_populates="contrato")

    @property
    def assinado(self) -> bool:
        return self.aceito_em is not None

    def __repr__(self) -> str:
        return f"<Contrato {self.numero}>"
