from datetime import date
from decimal import Decimal, InvalidOperation

from dateutil.relativedelta import relativedelta
from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.database import get_db
from app.dependencies import flash, render, usuario_atual
from app.models import Cliente, Emprestimo, Pagamento, Parcela, SistemaAmortizacao, Usuario
from app.services import conta_service, contrato_service
from app.services.emprestimo_service import (
    cancelar_emprestimo,
    criar_emprestimo,
    listar_emprestimos,
)

router = APIRouter(prefix="/emprestimos", tags=["emprestimos"])


def _clientes_ordenados(db: Session) -> list[Cliente]:
    return list(db.scalars(select(Cliente).order_by(Cliente.nome)).all())


@router.get("")
def listar(
    request: Request,
    cliente_id: int | None = None,
    status: str = "",
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_atual),
):
    return render(
        request, "emprestimos/lista.html", usuario=usuario, secao="emprestimos",
        emprestimos=listar_emprestimos(db, cliente_id=cliente_id, status=status or None),
        clientes=_clientes_ordenados(db),
        cliente_id=cliente_id,
        status=status,
    )


@router.get("/novo")
def form_novo(
    request: Request,
    cliente_id: int | None = None,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_atual),
):
    return render(
        request, "emprestimos/novo.html", usuario=usuario, secao="novo-emprestimo",
        clientes=_clientes_ordenados(db),
        cliente_id=cliente_id,
        primeiro_vencimento_padrao=(date.today() + relativedelta(months=1)).isoformat(),
    )


@router.post("/novo")
def criar(
    request: Request,
    cliente_id: int = Form(...),
    valor_principal: str = Form(...),
    taxa_juros_mensal: str = Form(...),
    num_parcelas: int = Form(...),
    sistema: str = Form("price"),
    data_liberacao: date = Form(...),
    data_primeiro_vencimento: date = Form(...),
    observacoes: str = Form(""),
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_atual),
):
    dados = {
        "valor_principal": valor_principal,
        "taxa_juros_mensal": taxa_juros_mensal,
        "num_parcelas": num_parcelas,
        "sistema": sistema,
        "data_liberacao": data_liberacao.isoformat(),
        "data_primeiro_vencimento": data_primeiro_vencimento.isoformat(),
        "observacoes": observacoes,
    }

    def erro(mensagem: str):
        return render(
            request, "emprestimos/novo.html", usuario=usuario, secao="novo-emprestimo",
            clientes=_clientes_ordenados(db), cliente_id=cliente_id, dados=dados,
            primeiro_vencimento_padrao=(date.today() + relativedelta(months=1)).isoformat(),
            erro=mensagem,
        )

    if db.get(Cliente, cliente_id) is None:
        return erro("Cliente nao encontrado.")

    try:
        principal = Decimal(valor_principal.replace(",", "."))
        taxa = Decimal(taxa_juros_mensal.replace(",", "."))
    except (InvalidOperation, AttributeError):
        return erro("Valor ou taxa em formato invalido.")

    try:
        emprestimo = criar_emprestimo(
            db,
            cliente_id=cliente_id,
            valor_principal=principal,
            taxa_juros_mensal=taxa,
            num_parcelas=num_parcelas,
            sistema=SistemaAmortizacao(sistema),
            data_liberacao=data_liberacao,
            data_primeiro_vencimento=data_primeiro_vencimento,
            observacoes=observacoes.strip() or None,
        )
    except ValueError as exc:
        db.rollback()
        return erro(str(exc))

    flash(request, f"Emprestimo #{emprestimo.id} lancado com {num_parcelas} parcelas.")
    return RedirectResponse(f"/emprestimos/{emprestimo.id}", status_code=303)


@router.get("/{emprestimo_id}")
def detalhe(
    request: Request,
    emprestimo_id: int,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_atual),
):
    emprestimo = db.scalar(
        select(Emprestimo)
        .options(
            selectinload(Emprestimo.cliente),
            selectinload(Emprestimo.parcelas).selectinload(Parcela.pagamentos),
        )
        .where(Emprestimo.id == emprestimo_id)
    )
    if emprestimo is None:
        raise HTTPException(status_code=404, detail="Emprestimo nao encontrado")

    # Emprestimos anteriores a existencia do contrato ganham o seu aqui.
    contrato_service.obter_ou_criar(db, emprestimo)

    pagamentos = db.scalars(
        select(Pagamento)
        .join(Parcela)
        .options(selectinload(Pagamento.parcela))
        .where(Parcela.emprestimo_id == emprestimo_id)
        .order_by(Pagamento.data_pagamento.desc(), Pagamento.id.desc())
    ).all()

    return render(
        request, "emprestimos/detalhe.html", usuario=usuario, secao="emprestimos",
        emprestimo=emprestimo, pagamentos=list(pagamentos),
    )


@router.post("/{emprestimo_id}/registrar-assinatura")
def registrar_assinatura(
    request: Request,
    emprestimo_id: int,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_atual),
):
    """Aceite registrado pelo operador, para contratos assinados fora do portal."""
    emprestimo = db.get(Emprestimo, emprestimo_id)
    if emprestimo is None:
        raise HTTPException(status_code=404, detail="Emprestimo nao encontrado")

    destino = f"/emprestimos/{emprestimo_id}"
    contrato = contrato_service.obter_ou_criar(db, emprestimo)

    if contrato.assinado:
        flash(request, "Este contrato ja estava assinado.", "aviso")
        return RedirectResponse(destino, status_code=303)

    contrato_service.aceitar(
        db, contrato,
        nome=emprestimo.cliente.nome,
        ip=None,
        agente=f"Registrado no painel por {usuario.nome}",
    )
    conta_service.creditar_emprestimo(db, emprestimo)

    flash(
        request,
        f"Assinatura registrada e R$ {emprestimo.valor_principal} creditados no saldo do cliente.",
    )
    return RedirectResponse(destino, status_code=303)


@router.post("/{emprestimo_id}/cancelar")
def cancelar(
    request: Request,
    emprestimo_id: int,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_atual),
):
    try:
        cancelar_emprestimo(db, emprestimo_id)
    except ValueError as exc:
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    flash(request, f"Emprestimo #{emprestimo_id} cancelado.", "aviso")
    return RedirectResponse(f"/emprestimos/{emprestimo_id}", status_code=303)


@router.post("/{emprestimo_id}/excluir")
def excluir(
    request: Request,
    emprestimo_id: int,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_atual),
):
    emprestimo = db.get(Emprestimo, emprestimo_id)
    if emprestimo is None:
        raise HTTPException(status_code=404, detail="Emprestimo nao encontrado")

    cliente_id = emprestimo.cliente_id
    db.delete(emprestimo)
    db.commit()

    flash(request, f"Emprestimo #{emprestimo_id} excluido.", "aviso")
    return RedirectResponse(f"/clientes/{cliente_id}", status_code=303)
