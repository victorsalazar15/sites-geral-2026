"""Geracao e aceite do contrato de emprestimo."""

from datetime import datetime

from sqlalchemy.orm import Session

from app.models import Contrato, Emprestimo


def numero_contrato(emprestimo: Emprestimo) -> str:
    ano = emprestimo.data_liberacao.year
    return f"CT-{ano}-{emprestimo.id:05d}"


def obter_ou_criar(db: Session, emprestimo: Emprestimo, *, commit: bool = True) -> Contrato:
    if emprestimo.contrato is not None:
        return emprestimo.contrato

    contrato = Contrato(emprestimo_id=emprestimo.id, numero=numero_contrato(emprestimo))
    db.add(contrato)
    db.flush()
    if commit:
        db.commit()
        db.refresh(contrato)
    return contrato


def aceitar(
    db: Session,
    contrato: Contrato,
    *,
    nome: str,
    ip: str | None,
    agente: str | None,
) -> Contrato:
    if contrato.assinado:
        raise ValueError("Este contrato ja foi assinado.")

    contrato.aceito_em = datetime.now()
    contrato.aceito_nome = nome
    contrato.aceito_ip = ip
    contrato.aceito_agente = (agente or "")[:255] or None
    db.commit()
    db.refresh(contrato)
    return contrato
