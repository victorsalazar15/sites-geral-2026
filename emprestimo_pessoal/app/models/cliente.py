from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, Date, DateTime, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base

if TYPE_CHECKING:
    from app.models.conta_bancaria import ContaBancaria
    from app.models.emprestimo import Emprestimo
    from app.models.movimentacao import Movimentacao
    from app.models.saque import Saque


class Cliente(Base):
    """Cliente da carteira e, ao mesmo tempo, titular da conta no portal."""

    __tablename__ = "clientes"

    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str] = mapped_column(String(160), nullable=False, index=True)
    cpf: Mapped[str] = mapped_column(String(14), unique=True, nullable=False, index=True)
    telefone: Mapped[str | None] = mapped_column(String(20))
    email: Mapped[str | None] = mapped_column(String(160), unique=True, index=True)
    data_nascimento: Mapped[date | None] = mapped_column(Date)
    endereco: Mapped[str | None] = mapped_column(String(255))
    observacoes: Mapped[str | None] = mapped_column(Text)

    # Acesso ao portal. Fica vazio quando o cadastro nasce pelo admin.
    senha_hash: Mapped[str | None] = mapped_column(String(255))
    acesso_ativo: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    ultimo_acesso: Mapped[datetime | None] = mapped_column(DateTime)

    criado_em: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), nullable=False)

    emprestimos: Mapped[list["Emprestimo"]] = relationship(
        back_populates="cliente", cascade="all, delete-orphan"
    )
    contas_bancarias: Mapped[list["ContaBancaria"]] = relationship(
        back_populates="cliente", cascade="all, delete-orphan", order_by="ContaBancaria.id.desc()"
    )
    movimentacoes: Mapped[list["Movimentacao"]] = relationship(
        back_populates="cliente", cascade="all, delete-orphan", order_by="Movimentacao.id.desc()"
    )
    saques: Mapped[list["Saque"]] = relationship(
        back_populates="cliente", cascade="all, delete-orphan", order_by="Saque.id.desc()"
    )

    @property
    def tem_acesso(self) -> bool:
        return bool(self.senha_hash) and self.acesso_ativo

    @property
    def saldo(self) -> Decimal:
        return sum((m.valor for m in self.movimentacoes), Decimal("0.00"))

    @property
    def primeiro_nome(self) -> str:
        return self.nome.split()[0] if self.nome else ""

    def __repr__(self) -> str:
        return f"<Cliente {self.nome}>"
