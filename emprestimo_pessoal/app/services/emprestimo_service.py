"""Regras de negocio de emprestimos, parcelas e pagamentos."""

from datetime import date
from decimal import Decimal

from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.models import (
    Cliente,
    Emprestimo,
    Pagamento,
    Parcela,
    SistemaAmortizacao,
    StatusEmprestimo,
    StatusParcela,
)
from app.services.amortizacao import gerar_tabela


def criar_emprestimo(
    db: Session,
    *,
    cliente_id: int,
    valor_principal: Decimal,
    taxa_juros_mensal: Decimal,
    num_parcelas: int,
    sistema: SistemaAmortizacao,
    data_liberacao: date,
    data_primeiro_vencimento: date,
    observacoes: str | None = None,
) -> Emprestimo:
    """Cria o emprestimo e ja gera todas as parcelas da tabela de amortizacao."""
    if data_primeiro_vencimento < data_liberacao:
        raise ValueError("O primeiro vencimento nao pode ser anterior a data de liberacao.")

    linhas = gerar_tabela(
        principal=valor_principal,
        taxa_percentual_mensal=taxa_juros_mensal,
        num_parcelas=num_parcelas,
        primeiro_vencimento=data_primeiro_vencimento,
        sistema=sistema,
    )

    emprestimo = Emprestimo(
        cliente_id=cliente_id,
        valor_principal=valor_principal,
        taxa_juros_mensal=taxa_juros_mensal,
        num_parcelas=num_parcelas,
        sistema=sistema,
        data_liberacao=data_liberacao,
        data_primeiro_vencimento=data_primeiro_vencimento,
        status=StatusEmprestimo.ATIVO,
        observacoes=observacoes,
    )
    emprestimo.parcelas = [
        Parcela(
            numero=linha.numero,
            vencimento=linha.vencimento,
            valor_previsto=linha.valor_previsto,
            valor_juros=linha.valor_juros,
            valor_amortizacao=linha.valor_amortizacao,
            saldo_devedor=linha.saldo_devedor,
            status=StatusParcela.PENDENTE,
        )
        for linha in linhas
    ]

    db.add(emprestimo)
    db.commit()
    db.refresh(emprestimo)

    # O contrato nasce junto, ainda sem assinatura. O valor so e creditado na
    # conta do cliente quando ele assina.
    from app.services import contrato_service

    contrato_service.obter_ou_criar(db, emprestimo)
    db.refresh(emprestimo)
    return emprestimo


def registrar_pagamento(
    db: Session,
    *,
    parcela_id: int,
    valor: Decimal,
    data_pagamento: date,
    forma: str | None = None,
    observacoes: str | None = None,
) -> Pagamento:
    """Registra um pagamento (total ou parcial) e atualiza os status derivados."""
    parcela = db.get(Parcela, parcela_id)
    if parcela is None:
        raise ValueError("Parcela nao encontrada.")
    if valor <= 0:
        raise ValueError("O valor do pagamento deve ser maior que zero.")

    pagamento = Pagamento(
        parcela_id=parcela.id,
        valor=valor,
        data_pagamento=data_pagamento,
        forma=forma,
        observacoes=observacoes,
    )
    db.add(pagamento)

    parcela.valor_pago = parcela.valor_pago + valor
    if parcela.valor_pago >= parcela.valor_previsto:
        parcela.status = StatusParcela.PAGA
        parcela.data_pagamento = data_pagamento
    else:
        parcela.status = StatusParcela.PARCIAL
        parcela.data_pagamento = None

    db.flush()
    _atualizar_status_emprestimo(db, parcela.emprestimo_id)
    db.commit()
    db.refresh(pagamento)
    return pagamento


def estornar_pagamento(db: Session, pagamento_id: int) -> None:
    """Remove um pagamento e recalcula a parcela."""
    pagamento = db.get(Pagamento, pagamento_id)
    if pagamento is None:
        raise ValueError("Pagamento nao encontrado.")

    parcela = pagamento.parcela
    emprestimo_id = parcela.emprestimo_id
    db.delete(pagamento)
    db.flush()

    total = db.scalar(
        select(func.coalesce(func.sum(Pagamento.valor), 0)).where(Pagamento.parcela_id == parcela.id)
    )
    parcela.valor_pago = Decimal(total or 0)
    if parcela.valor_pago <= 0:
        parcela.status = StatusParcela.PENDENTE
        parcela.data_pagamento = None
    elif parcela.valor_pago >= parcela.valor_previsto:
        parcela.status = StatusParcela.PAGA
    else:
        parcela.status = StatusParcela.PARCIAL
        parcela.data_pagamento = None

    db.flush()
    _atualizar_status_emprestimo(db, emprestimo_id)
    db.commit()


def _atualizar_status_emprestimo(db: Session, emprestimo_id: int) -> None:
    emprestimo = db.get(Emprestimo, emprestimo_id)
    if emprestimo is None or emprestimo.status == StatusEmprestimo.CANCELADO:
        return

    pendentes = db.scalar(
        select(func.count(Parcela.id)).where(
            Parcela.emprestimo_id == emprestimo_id,
            Parcela.status != StatusParcela.PAGA,
        )
    )
    emprestimo.status = StatusEmprestimo.ATIVO if pendentes else StatusEmprestimo.QUITADO


def cancelar_emprestimo(db: Session, emprestimo_id: int) -> None:
    emprestimo = db.get(Emprestimo, emprestimo_id)
    if emprestimo is None:
        raise ValueError("Emprestimo nao encontrado.")
    emprestimo.status = StatusEmprestimo.CANCELADO
    db.commit()


def listar_emprestimos(db: Session, *, cliente_id: int | None = None, status: str | None = None):
    stmt = (
        select(Emprestimo)
        .options(selectinload(Emprestimo.cliente), selectinload(Emprestimo.parcelas))
        .order_by(Emprestimo.id.desc())
    )
    if cliente_id:
        stmt = stmt.where(Emprestimo.cliente_id == cliente_id)
    if status:
        stmt = stmt.where(Emprestimo.status == status)
    return list(db.scalars(stmt).all())


def parcelas_em_atraso(db: Session, limite: int | None = None) -> list[Parcela]:
    stmt = (
        select(Parcela)
        .join(Emprestimo)
        .options(selectinload(Parcela.emprestimo).selectinload(Emprestimo.cliente))
        .where(
            Parcela.status != StatusParcela.PAGA,
            Parcela.vencimento < date.today(),
            Emprestimo.status == StatusEmprestimo.ATIVO,
        )
        .order_by(Parcela.vencimento)
    )
    if limite:
        stmt = stmt.limit(limite)
    return list(db.scalars(stmt).all())


def proximos_vencimentos(db: Session, limite: int = 10) -> list[Parcela]:
    stmt = (
        select(Parcela)
        .join(Emprestimo)
        .options(selectinload(Parcela.emprestimo).selectinload(Emprestimo.cliente))
        .where(
            Parcela.status != StatusParcela.PAGA,
            Parcela.vencimento >= date.today(),
            Emprestimo.status == StatusEmprestimo.ATIVO,
        )
        .order_by(Parcela.vencimento)
        .limit(limite)
    )
    return list(db.scalars(stmt).all())


def resumo_dashboard(db: Session) -> dict:
    """Numeros consolidados da carteira, ignorando emprestimos cancelados."""
    ativos = (StatusEmprestimo.ATIVO, StatusEmprestimo.QUITADO)

    total_emprestado = db.scalar(
        select(func.coalesce(func.sum(Emprestimo.valor_principal), 0)).where(
            Emprestimo.status.in_(ativos)
        )
    )
    total_previsto = db.scalar(
        select(func.coalesce(func.sum(Parcela.valor_previsto), 0))
        .join(Emprestimo)
        .where(Emprestimo.status.in_(ativos))
    )
    total_recebido = db.scalar(
        select(func.coalesce(func.sum(Parcela.valor_pago), 0))
        .join(Emprestimo)
        .where(Emprestimo.status.in_(ativos))
    )
    valor_atraso = db.scalar(
        select(func.coalesce(func.sum(Parcela.valor_previsto - Parcela.valor_pago), 0))
        .join(Emprestimo)
        .where(
            Parcela.status != StatusParcela.PAGA,
            Parcela.vencimento < date.today(),
            Emprestimo.status == StatusEmprestimo.ATIVO,
        )
    )
    qtd_atraso = db.scalar(
        select(func.count(Parcela.id))
        .join(Emprestimo)
        .where(
            Parcela.status != StatusParcela.PAGA,
            Parcela.vencimento < date.today(),
            Emprestimo.status == StatusEmprestimo.ATIVO,
        )
    )

    total_previsto = Decimal(total_previsto or 0)
    total_recebido = Decimal(total_recebido or 0)

    return {
        "total_clientes": db.scalar(select(func.count(Cliente.id))) or 0,
        "emprestimos_ativos": db.scalar(
            select(func.count(Emprestimo.id)).where(Emprestimo.status == StatusEmprestimo.ATIVO)
        )
        or 0,
        "total_emprestado": Decimal(total_emprestado or 0),
        "total_previsto": total_previsto,
        "total_recebido": total_recebido,
        "a_receber": total_previsto - total_recebido,
        "juros_previstos": total_previsto - Decimal(total_emprestado or 0),
        "valor_em_atraso": Decimal(valor_atraso or 0),
        "parcelas_em_atraso": qtd_atraso or 0,
    }
