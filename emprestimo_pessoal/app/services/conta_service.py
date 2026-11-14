"""Saldo, extrato e saques da conta do cliente."""

from datetime import datetime
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import (
    Cliente,
    ContaBancaria,
    Movimentacao,
    Saque,
    StatusSaque,
    TipoMovimentacao,
)

SAQUE_MINIMO = Decimal("10.00")


def saldo(db: Session, cliente_id: int) -> Decimal:
    """Soma do extrato. Debitos ja estao gravados como negativos."""
    total = db.scalar(
        select(func.coalesce(func.sum(Movimentacao.valor), 0)).where(
            Movimentacao.cliente_id == cliente_id
        )
    )
    return Decimal(total or 0)


def lancar(
    db: Session,
    *,
    cliente_id: int,
    tipo: TipoMovimentacao,
    valor: Decimal,
    descricao: str,
    emprestimo_id: int | None = None,
    saque_id: int | None = None,
    commit: bool = True,
) -> Movimentacao:
    movimentacao = Movimentacao(
        cliente_id=cliente_id,
        tipo=tipo,
        valor=valor,
        descricao=descricao,
        emprestimo_id=emprestimo_id,
        saque_id=saque_id,
    )
    db.add(movimentacao)
    db.flush()
    if commit:
        db.commit()
        db.refresh(movimentacao)
    return movimentacao


def creditar_emprestimo(db: Session, emprestimo, *, commit: bool = True) -> Movimentacao | None:
    """Credita o valor liberado na conta do cliente, uma unica vez."""
    ja_creditado = db.scalar(
        select(func.count(Movimentacao.id)).where(
            Movimentacao.emprestimo_id == emprestimo.id,
            Movimentacao.tipo == TipoMovimentacao.CREDITO_EMPRESTIMO,
        )
    )
    if ja_creditado:
        return None

    return lancar(
        db,
        cliente_id=emprestimo.cliente_id,
        tipo=TipoMovimentacao.CREDITO_EMPRESTIMO,
        valor=Decimal(emprestimo.valor_principal),
        descricao=f"Credito do emprestimo #{emprestimo.id}",
        emprestimo_id=emprestimo.id,
        commit=commit,
    )


def solicitar_saque(
    db: Session,
    *,
    cliente_id: int,
    conta_bancaria_id: int,
    valor: Decimal,
) -> Saque:
    """Cria o pedido e ja debita o valor, para o saldo nao ser sacado duas vezes."""
    if valor < SAQUE_MINIMO:
        raise ValueError(f"O valor minimo para saque e R$ {SAQUE_MINIMO}.")

    conta = db.get(ContaBancaria, conta_bancaria_id)
    if conta is None or conta.cliente_id != cliente_id:
        raise ValueError("Conta de recebimento nao encontrada.")

    disponivel = saldo(db, cliente_id)
    if valor > disponivel:
        raise ValueError(f"Saldo insuficiente. Disponivel: R$ {disponivel}.")

    saque = Saque(
        cliente_id=cliente_id,
        conta_bancaria_id=conta.id,
        valor=valor,
        status=StatusSaque.SOLICITADO,
        destino_descricao=conta.resumo,
    )
    db.add(saque)
    db.flush()

    lancar(
        db,
        cliente_id=cliente_id,
        tipo=TipoMovimentacao.SAQUE,
        valor=-valor,
        descricao=f"Saque #{saque.id} para {conta.resumo}",
        saque_id=saque.id,
        commit=False,
    )

    db.commit()
    db.refresh(saque)
    return saque


def marcar_saque_pago(db: Session, saque_id: int, comprovante: str | None = None) -> Saque:
    saque = db.get(Saque, saque_id)
    if saque is None:
        raise ValueError("Saque nao encontrado.")
    if saque.status != StatusSaque.SOLICITADO:
        raise ValueError(f"Este saque ja esta {saque.status.rotulo.lower()}.")

    saque.status = StatusSaque.PAGO
    saque.processado_em = datetime.now()
    if comprovante:
        saque.comprovante = comprovante
    db.commit()
    db.refresh(saque)
    return saque


def recusar_saque(db: Session, saque_id: int, motivo: str) -> Saque:
    """Recusa o pedido e devolve o valor ao saldo."""
    saque = db.get(Saque, saque_id)
    if saque is None:
        raise ValueError("Saque nao encontrado.")
    if saque.status != StatusSaque.SOLICITADO:
        raise ValueError(f"Este saque ja esta {saque.status.rotulo.lower()}.")

    saque.status = StatusSaque.RECUSADO
    saque.processado_em = datetime.now()
    saque.observacoes = motivo

    lancar(
        db,
        cliente_id=saque.cliente_id,
        tipo=TipoMovimentacao.ESTORNO_SAQUE,
        valor=Decimal(saque.valor),
        descricao=f"Estorno do saque #{saque.id}: {motivo}",
        saque_id=saque.id,
        commit=False,
    )

    db.commit()
    db.refresh(saque)
    return saque


def extrato(db: Session, cliente_id: int, limite: int = 100) -> list[Movimentacao]:
    return list(
        db.scalars(
            select(Movimentacao)
            .where(Movimentacao.cliente_id == cliente_id)
            .order_by(Movimentacao.id.desc())
            .limit(limite)
        ).all()
    )


def definir_conta_principal(db: Session, cliente_id: int, conta_id: int) -> None:
    for conta in db.scalars(
        select(ContaBancaria).where(ContaBancaria.cliente_id == cliente_id)
    ).all():
        conta.principal = conta.id == conta_id
    db.commit()


def saques_pendentes(db: Session) -> list[Saque]:
    return list(
        db.scalars(
            select(Saque)
            .where(Saque.status == StatusSaque.SOLICITADO)
            .order_by(Saque.solicitado_em)
        ).all()
    )


def cliente_por_email(db: Session, email: str) -> Cliente | None:
    return db.scalar(select(Cliente).where(Cliente.email == email.strip().lower()))
