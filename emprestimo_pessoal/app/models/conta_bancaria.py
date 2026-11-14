import enum
from datetime import datetime
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, DateTime, Enum, ForeignKey, String, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

if TYPE_CHECKING:
    from app.models.cliente import Cliente


class TipoRecebimento(str, enum.Enum):
    PIX = "pix"
    BANCARIA = "bancaria"

    @property
    def rotulo(self) -> str:
        return {"pix": "Chave PIX", "bancaria": "Conta bancaria"}[self.value]


class TipoChavePix(str, enum.Enum):
    CPF = "cpf"
    EMAIL = "email"
    TELEFONE = "telefone"
    ALEATORIA = "aleatoria"

    @property
    def rotulo(self) -> str:
        return {
            "cpf": "CPF",
            "email": "E-mail",
            "telefone": "Telefone",
            "aleatoria": "Chave aleatoria",
        }[self.value]


class ContaBancaria(Base):
    """Destino de recebimento cadastrado pelo cliente dentro do portal."""

    __tablename__ = "contas_bancarias"

    id: Mapped[int] = mapped_column(primary_key=True)
    cliente_id: Mapped[int] = mapped_column(
        ForeignKey("clientes.id", ondelete="CASCADE"), nullable=False, index=True
    )
    tipo: Mapped[TipoRecebimento] = mapped_column(
        Enum(TipoRecebimento, values_callable=lambda e: [i.value for i in e]),
        nullable=False,
    )
    apelido: Mapped[str | None] = mapped_column(String(60))

    # PIX
    tipo_chave: Mapped[TipoChavePix | None] = mapped_column(
        Enum(TipoChavePix, values_callable=lambda e: [i.value for i in e])
    )
    chave_pix: Mapped[str | None] = mapped_column(String(140))

    # Conta bancaria
    banco: Mapped[str | None] = mapped_column(String(80))
    agencia: Mapped[str | None] = mapped_column(String(15))
    conta: Mapped[str | None] = mapped_column(String(25))
    tipo_conta: Mapped[str | None] = mapped_column(String(20))

    titular: Mapped[str] = mapped_column(String(160), nullable=False)
    cpf_titular: Mapped[str] = mapped_column(String(14), nullable=False)

    principal: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    criado_em: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)

    cliente: Mapped["Cliente"] = relationship(back_populates="contas_bancarias")

    @property
    def resumo(self) -> str:
        if self.tipo == TipoRecebimento.PIX:
            return f"PIX {self.tipo_chave.rotulo}: {self.chave_pix}"
        return f"{self.banco} - Ag. {self.agencia} - Conta {self.conta}"

    def __repr__(self) -> str:
        return f"<ContaBancaria #{self.id} {self.tipo.value}>"
