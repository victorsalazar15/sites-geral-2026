from fastapi import APIRouter, Depends, Request
from sqlalchemy.orm import Session

from sqlalchemy import func, select

from app.database import get_db
from app.dependencies import render, usuario_atual
from app.models import Solicitacao, StatusSolicitacao, Usuario
from app.services.emprestimo_service import (
    parcelas_em_atraso,
    proximos_vencimentos,
    resumo_dashboard,
)

router = APIRouter(tags=["painel"])


@router.get("/painel")
def painel(
    request: Request,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_atual),
):
    novas = db.scalar(
        select(func.count(Solicitacao.id)).where(Solicitacao.status == StatusSolicitacao.NOVA)
    )
    ultimas = list(
        db.scalars(
            select(Solicitacao)
            .where(Solicitacao.status.in_((StatusSolicitacao.NOVA, StatusSolicitacao.EM_ANALISE)))
            .order_by(Solicitacao.criado_em.desc())
            .limit(5)
        ).all()
    )

    return render(
        request,
        "dashboard.html",
        usuario=usuario,
        secao="dashboard",
        resumo=resumo_dashboard(db),
        atrasadas=parcelas_em_atraso(db, limite=10),
        proximas=proximos_vencimentos(db, limite=10),
        solicitacoes_novas=novas or 0,
        ultimas_solicitacoes=ultimas,
    )
