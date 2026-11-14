import enum
from datetime import date
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import Date, Enum, ForeignKey, Integer, Numeric, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

if TYPE_CHECKING:
    from app.models.emprestimo import Emprestimo
    from app.models.pagamento import Pagamento


class StatusParcela(str, enum.Enum):
    PENDENTE = "pendente"
    PARCIAL = "parcial"
    PAGA = "paga"

    @property
    def rotulo(self) -> str:
        return {"pendente": "Pendente", "parcial": "Parcial", "paga": "Paga"}[self.value]


class Parcela(Base):
    __tablename__ = "parcelas"
    __table_args__ = (UniqueConstraint("emprestimo_id", "numero", name="uq_parcela_emprestimo"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    emprestimo_id: Mapped[int] = mapped_column(
        ForeignKey("emprestimos.id", ondelete="CASCADE"), nullable=False, index=True
    )
    numero: Mapped[int] = mapped_column(Integer, nullable=False)
    vencimento: Mapped[date] = mapped_column(Date, nullable=False, index=True)
    valor_previsto: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    valor_juros: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, default=0)
    valor_amortizacao: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, default=0)
    saldo_devedor: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, default=0)
    valor_pago: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False, default=0)
    data_pagamento: Mapped[date | None] = mapped_column(Date)
    status: Mapped[StatusParcela] = mapped_column(
        Enum(StatusParcela, values_callable=lambda e: [i.value for i in e]),
        default=StatusParcela.PENDENTE,
        nullable=False,
        index=True,
    )

    emprestimo: Mapped["Emprestimo"] = relationship(back_populates="parcelas")
    pagamentos: Mapped[list["Pagamento"]] = relationship(
        back_populates="parcela", cascade="all, delete-orphan", order_by="Pagamento.id"
    )

    @property
    def saldo_a_pagar(self) -> Decimal:
        restante = self.valor_previsto - self.valor_pago
        return restante if restante > 0 else Decimal("0.00")

    @property
    def em_atraso(self) -> bool:
        return self.status != StatusParcela.PAGA and self.vencimento < date.today()

    @property
    def dias_atraso(self) -> int:
        if not self.em_atraso:
            return 0
        return (date.today() - self.vencimento).days

    def __repr__(self) -> str:
        return f"<Parcela {self.numero}/{self.emprestimo_id}>"
