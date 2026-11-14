from datetime import date, timedelta
from decimal import Decimal, InvalidOperation

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.database import get_db
from app.dependencies import flash, render, usuario_atual
from app.models import Emprestimo, Parcela, StatusEmprestimo, StatusParcela, Usuario
from app.services.emprestimo_service import (
    estornar_pagamento,
    parcelas_em_atraso,
    registrar_pagamento,
)

router = APIRouter(tags=["parcelas"])


@router.get("/cobrancas")
def cobrancas(
    request: Request,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_atual),
):
    atrasadas = parcelas_em_atraso(db)
    limite = date.today() + timedelta(days=30)
    proximas = list(
        db.scalars(
            select(Parcela)
            .join(Emprestimo)
            .options(selectinload(Parcela.emprestimo).selectinload(Emprestimo.cliente))
            .where(
                Parcela.status != StatusParcela.PAGA,
                Parcela.vencimento >= date.today(),
                Parcela.vencimento <= limite,
                Emprestimo.status == StatusEmprestimo.ATIVO,
            )
            .order_by(Parcela.vencimento)
        ).all()
    )

    return render(
        request, "cobrancas.html", usuario=usuario, secao="cobrancas",
        atrasadas=atrasadas,
        proximas=proximas,
        total_atraso=sum((p.saldo_a_pagar for p in atrasadas), Decimal("0.00")),
        total_proximas=sum((p.saldo_a_pagar for p in proximas), Decimal("0.00")),
    )


@router.post("/parcelas/{parcela_id}/pagar")
def pagar(
    request: Request,
    parcela_id: int,
    valor: str = Form(...),
    data_pagamento: date = Form(...),
    forma: str = Form(""),
    observacoes: str = Form(""),
    destino: str = Form(""),
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_atual),
):
    parcela = db.get(Parcela, parcela_id)
    if parcela is None:
        raise HTTPException(status_code=404, detail="Parcela nao encontrada")

    volta_para = destino if destino.startswith("/") else f"/emprestimos/{parcela.emprestimo_id}"

    try:
        valor_decimal = Decimal(valor.replace(",", "."))
    except (InvalidOperation, AttributeError):
        flash(request, "Valor de pagamento invalido.", "erro")
        return RedirectResponse(volta_para, status_code=303)

    try:
        registrar_pagamento(
            db,
            parcela_id=parcela_id,
            valor=valor_decimal,
            data_pagamento=data_pagamento,
            forma=forma.strip() or None,
            observacoes=observacoes.strip() or None,
        )
    except ValueError as exc:
        db.rollback()
        flash(request, str(exc), "erro")
        return RedirectResponse(volta_para, status_code=303)

    flash(request, f"Pagamento de R$ {valor_decimal} registrado.")
    return RedirectResponse(volta_para, status_code=303)


@router.post("/pagamentos/{pagamento_id}/estornar")
def estornar(
    request: Request,
    pagamento_id: int,
    emprestimo_id: int = Form(...),
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_atual),
):
    try:
        estornar_pagamento(db, pagamento_id)
    except ValueError as exc:
        db.rollback()
        raise HTTPException(status_code=404, detail=str(exc)) from exc

    flash(request, "Pagamento estornado.", "aviso")
    return RedirectResponse(f"/emprestimos/{emprestimo_id}", status_code=303)
