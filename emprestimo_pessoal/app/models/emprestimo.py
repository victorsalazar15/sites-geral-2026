import enum
from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import Date, DateTime, Enum, ForeignKey, Integer, Numeric, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

if TYPE_CHECKING:
    from app.models.cliente import Cliente
    from app.models.contrato import Contrato
    from app.models.parcela import Parcela


class SistemaAmortizacao(str, enum.Enum):
    PRICE = "price"
    SAC = "sac"

    @property
    def rotulo(self) -> str:
        return {"price": "Price (parcela fixa)", "sac": "SAC (amortizacao constante)"}[self.value]


class StatusEmprestimo(str, enum.Enum):
    ATIVO = "ativo"
    QUITADO = "quitado"
    CANCELADO = "cancelado"

    @property
    def rotulo(self) -> str:
        return {"ativo": "Ativo", "quitado": "Quitado", "cancelado": "Cancelado"}[self.value]


class Emprestimo(Base):
    __tablename__ = "emprestimos"

    id: Mapped[int] = mapped_column(primary_key=True)
    cliente_id: Mapped[int] = mapped_column(
        ForeignKey("clientes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    valor_principal: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    taxa_juros_mensal: Mapped[Decimal] = mapped_column(Numeric(7, 4), nullable=False, default=0)
    num_parcelas: Mapped[int] = mapped_column(Integer, nullable=False)
    sistema: Mapped[SistemaAmortizacao] = mapped_column(
        Enum(SistemaAmortizacao, values_callable=lambda e: [i.value for i in e]),
        default=SistemaAmortizacao.PRICE,
        nullable=False,
    )
    data_liberacao: Mapped[date] = mapped_column(Date, nullable=False)
    data_primeiro_vencimento: Mapped[date] = mapped_column(Date, nullable=False)
    status: Mapped[StatusEmprestimo] = mapped_column(
        Enum(StatusEmprestimo, values_callable=lambda e: [i.value for i in e]),
        default=StatusEmprestimo.ATIVO,
        nullable=False,
        index=True,
    )
    observacoes: Mapped[str | None] = mapped_column(Text)
    criado_em: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)

    cliente: Mapped["Cliente"] = relationship(back_populates="emprestimos")
    parcelas: Mapped[list["Parcela"]] = relationship(
        back_populates="emprestimo",
        cascade="all, delete-orphan",
        order_by="Parcela.numero",
    )
    contrato: Mapped["Contrato | None"] = relationship(
        back_populates="emprestimo", cascade="all, delete-orphan", uselist=False
    )

    @property
    def total_previsto(self) -> Decimal:
        return sum((p.valor_previsto for p in self.parcelas), Decimal("0.00"))

    @property
    def total_pago(self) -> Decimal:
        return sum((p.valor_pago for p in self.parcelas), Decimal("0.00"))

    @property
    def saldo_aberto(self) -> Decimal:
        return self.total_previsto - self.total_pago

    @property
    def total_juros(self) -> Decimal:
        return self.total_previsto - self.valor_principal

    @property
    def assinado(self) -> bool:
        return self.contrato is not None and self.contrato.assinado

    @property
    def parcelas_pagas(self) -> int:
        return sum(1 for p in self.parcelas if p.status.value == "paga")

    def __repr__(self) -> str:
        return f"<Emprestimo #{self.id} cliente={self.cliente_id}>"
