import enum
from datetime import datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import DateTime, Enum, ForeignKey, Integer, Numeric, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

if TYPE_CHECKING:
    from app.models.cliente import Cliente
    from app.models.emprestimo import Emprestimo


class StatusSolicitacao(str, enum.Enum):
    NOVA = "nova"
    EM_ANALISE = "em_analise"
    APROVADA = "aprovada"
    RECUSADA = "recusada"

    @property
    def rotulo(self) -> str:
        return {
            "nova": "Nova",
            "em_analise": "Em analise",
            "aprovada": "Aprovada",
            "recusada": "Recusada",
        }[self.value]


class Solicitacao(Base):
    """Proposta enviada pelo formulario publico da landing page."""

    __tablename__ = "solicitacoes"

    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str] = mapped_column(String(160), nullable=False)
    cpf: Mapped[str | None] = mapped_column(String(14), index=True)
    telefone: Mapped[str] = mapped_column(String(20), nullable=False)
    email: Mapped[str | None] = mapped_column(String(160))
    valor_desejado: Mapped[Decimal] = mapped_column(Numeric(14, 2), nullable=False)
    parcelas_desejadas: Mapped[int] = mapped_column(Integer, nullable=False)
    finalidade: Mapped[str | None] = mapped_column(String(120))
    renda_mensal: Mapped[Decimal | None] = mapped_column(Numeric(14, 2))
    observacoes: Mapped[str | None] = mapped_column(Text)
    status: Mapped[StatusSolicitacao] = mapped_column(
        Enum(StatusSolicitacao, values_callable=lambda e: [i.value for i in e]),
        default=StatusSolicitacao.NOVA,
        nullable=False,
        index=True,
    )
    parecer: Mapped[str | None] = mapped_column(Text)
    cliente_id: Mapped[int | None] = mapped_column(ForeignKey("clientes.id", ondelete="SET NULL"))
    emprestimo_id: Mapped[int | None] = mapped_column(
        ForeignKey("emprestimos.id", ondelete="SET NULL")
    )
    criado_em: Mapped[datetime] = mapped_column(
        DateTime, server_default=func.now(), nullable=False, index=True
    )

    cliente: Mapped["Cliente | None"] = relationship()
    emprestimo: Mapped["Emprestimo | None"] = relationship()

    @property
    def convertida(self) -> bool:
        return self.emprestimo_id is not None

    def __repr__(self) -> str:
        return f"<Solicitacao #{self.id} {self.nome}>"
