import enum
from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Enum, ForeignKey, Numeric, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

if TYPE_CHECKING:
    from app.models.cliente import Cliente
    from app.models.conta_bancaria import ContaBancaria


class StatusSaque(str, enum.Enum):
    SOLICITADO = "solicitado"
    PAGO = "pago"
    RECUSADO = "recusado"

    @property
    def rotulo(self) -> str:
        return {"solicitado": "Solicitado", "pago": "Pago", "recusado": "Recusado"}[self.value]


class Saque(Base):
    """Pedido de retirada do saldo para uma conta ou chave PIX do cliente."""

    __tablename__ = "saques"

    id: Mapped[int] = mapped_column(primary_key=True)
    cliente_id: Mapped[int] = mapped_column(
        ForeignKey("clientes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    conta_bancaria_id: Mapped[int | None] = mapped_column(
        ForeignKey("contas_bancarias.id", ondelete="SET NULL")
    )
    valor: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    status: Mapped[StatusSaque] = mapped_column(
        Enum(StatusSaque, values_callable=lambda e: [i.value for i in e]),
        default=StatusSaque.SOLICITADO,
        nullable=False,
        index=True,
    )
    # Snapshot do destino, para o comprovante nao mudar se a conta for editada.
    destino_descricao: Mapped[str] = mapped_column(String(200), nullable=False)
    observacoes: Mapped[str | None] = mapped_column(Text)
    comprovante: Mapped[str | None] = mapped_column(String(200))
    solicitado_em: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False, index=True
    )
    processado_em: Mapped[datetime | None] = mapped_column(DateTime)

    cliente: Mapped["Cliente"] = relationship(back_populates="saques")
    conta_bancaria: Mapped["ContaBancaria | None"] = relationship()

    def __repr__(self) -> str:
        return f"<Saque #{self.id} {self.valor} {self.status.value}>"
