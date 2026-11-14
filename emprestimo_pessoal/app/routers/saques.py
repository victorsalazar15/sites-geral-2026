"""Area administrativa dos saques solicitados pelos clientes."""

from decimal import Decimal

from fastapi import APIRouter, Depends, Form, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.database import get_db
from app.dependencies import flash, render, usuario_atual
from app.models import Saque, StatusSaque, Usuario
from app.services import conta_service

router = APIRouter(prefix="/saques", tags=["saques"])


@router.get("")
def listar(
    request: Request,
    status: str = "",
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_atual),
):
    stmt = (
        select(Saque)
        .options(selectinload(Saque.cliente), selectinload(Saque.conta_bancaria))
        .order_by(Saque.solicitado_em.desc())
    )
    if status:
        stmt = stmt.where(Saque.status == status)

    pendentes = db.scalar(
        select(func.count(Saque.id)).where(Saque.status == StatusSaque.SOLICITADO)
    )
    total_pendente = db.scalar(
        select(func.coalesce(func.sum(Saque.valor), 0)).where(
            Saque.status == StatusSaque.SOLICITADO
        )
    )

    return render(
        request, "saques/lista.html", usuario=usuario, secao="saques",
        saques=list(db.scalars(stmt).all()),
        status=status,
        pendentes=pendentes or 0,
        total_pendente=Decimal(total_pendente or 0),
    )


@router.post("/{saque_id}/pagar")
def pagar(
    request: Request,
    saque_id: int,
    comprovante: str = Form(""),
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_atual),
):
    try:
        saque = conta_service.marcar_saque_pago(db, saque_id, comprovante.strip() or None)
    except ValueError as exc:
        db.rollback()
        flash(request, str(exc), "erro")
        return RedirectResponse("/saques", status_code=303)

    flash(request, f"Saque #{saque.id} marcado como pago.")
    return RedirectResponse("/saques", status_code=303)


@router.post("/{saque_id}/recusar")
def recusar(
    request: Request,
    saque_id: int,
    motivo: str = Form(...),
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_atual),
):
    if not motivo.strip():
        flash(request, "Informe o motivo da recusa.", "erro")
        return RedirectResponse("/saques", status_code=303)

    try:
        saque = conta_service.recusar_saque(db, saque_id, motivo.strip())
    except ValueError as exc:
        db.rollback()
        flash(request, str(exc), "erro")
        return RedirectResponse("/saques", status_code=303)

    flash(request, f"Saque #{saque.id} recusado e o valor voltou ao saldo do cliente.", "aviso")
    return RedirectResponse("/saques", status_code=303)
