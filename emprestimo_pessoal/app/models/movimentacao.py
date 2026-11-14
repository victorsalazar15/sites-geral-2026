import enum
from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Enum, ForeignKey, Numeric, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

if TYPE_CHECKING:
    from app.models.cliente import Cliente


class TipoMovimentacao(str, enum.Enum):
    CREDITO_EMPRESTIMO = "credito_emprestimo"
    SAQUE = "saque"
    ESTORNO_SAQUE = "estorno_saque"
    AJUSTE = "ajuste"

    @property
    def rotulo(self) -> str:
        return {
            "credito_emprestimo": "Credito do emprestimo",
            "saque": "Saque",
            "estorno_saque": "Estorno de saque",
            "ajuste": "Ajuste manual",
        }[self.value]


class Movimentacao(Base):
    """Extrato da conta do cliente. O saldo e a soma destes lancamentos.

    Creditos entram com valor positivo e debitos com valor negativo, de modo que
    somar a coluna sempre devolve o saldo correto.
    """

    __tablename__ = "movimentacoes"

    id: Mapped[int] = mapped_column(primary_key=True)
    cliente_id: Mapped[int] = mapped_column(
        ForeignKey("clientes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    tipo: Mapped[TipoMovimentacao] = mapped_column(
        Enum(TipoMovimentacao, values_callable=lambda e: [i.value for i in e]),
        nullable=False,
    )
    valor: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    descricao: Mapped[str] = mapped_column(String(200), nullable=False)
    emprestimo_id: Mapped[int | None] = mapped_column(
        ForeignKey("emprestimos.id", ondelete="SET NULL")
    )
    saque_id: Mapped[int | None] = mapped_column(ForeignKey("saques.id", ondelete="SET NULL"))
    criado_em: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False, index=True
    )

    cliente: Mapped["Cliente"] = relationship(back_populates="movimentacoes")

    @property
    def entrada(self) -> bool:
        return self.valor >= 0

    def __repr__(self) -> str:
        return f"<Movimentacao {self.tipo.value} {self.valor}>"
