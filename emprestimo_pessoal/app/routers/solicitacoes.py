"""Area administrativa das propostas recebidas pela landing page."""

from datetime import date
from decimal import Decimal, InvalidOperation

from dateutil.relativedelta import relativedelta
from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session, selectinload

from app.config import settings
from app.database import get_db
from app.dependencies import flash, render, usuario_atual
from app.models import Cliente, SistemaAmortizacao, Solicitacao, StatusSolicitacao, Usuario
from app.services.amortizacao import gerar_tabela
from app.services.emprestimo_service import criar_emprestimo
from app.services.validadores import cpf_valido, formatar_cpf

router = APIRouter(prefix="/solicitacoes", tags=["solicitacoes"])


@router.get("")
def listar(
    request: Request,
    status: str = "",
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_atual),
):
    stmt = (
        select(Solicitacao)
        .options(selectinload(Solicitacao.cliente), selectinload(Solicitacao.emprestimo))
        .order_by(Solicitacao.criado_em.desc())
    )
    if status:
        stmt = stmt.where(Solicitacao.status == status)

    contagens = dict(
        db.execute(select(Solicitacao.status, func.count(Solicitacao.id)).group_by(Solicitacao.status)).all()
    )

    return render(
        request, "solicitacoes/lista.html", usuario=usuario, secao="solicitacoes",
        solicitacoes=list(db.scalars(stmt).all()),
        status=status,
        contagens={k.value if hasattr(k, "value") else k: v for k, v in contagens.items()},
    )


@router.get("/{solicitacao_id}")
def detalhe(
    request: Request,
    solicitacao_id: int,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_atual),
):
    solicitacao = db.get(Solicitacao, solicitacao_id)
    if solicitacao is None:
        raise HTTPException(status_code=404, detail="Solicitacao nao encontrada")

    # Previa com a taxa padrao, so para orientar a analise.
    previa = None
    try:
        linhas = gerar_tabela(
            principal=solicitacao.valor_desejado,
            taxa_percentual_mensal=Decimal(str(settings.taxa_padrao)),
            num_parcelas=solicitacao.parcelas_desejadas,
            primeiro_vencimento=date.today() + relativedelta(months=1),
            sistema=SistemaAmortizacao.PRICE,
        )
        previa = {
            "parcela": linhas[0].valor_previsto,
            "total": sum(linha.valor_previsto for linha in linhas),
        }
    except ValueError:
        previa = None

    cliente_existente = None
    if solicitacao.cpf:
        cliente_existente = db.scalar(select(Cliente).where(Cliente.cpf == solicitacao.cpf))

    return render(
        request, "solicitacoes/detalhe.html", usuario=usuario, secao="solicitacoes",
        solicitacao=solicitacao,
        previa=previa,
        cliente_existente=cliente_existente,
        taxa_padrao=settings.taxa_padrao,
        primeiro_vencimento_padrao=(date.today() + relativedelta(months=1)).isoformat(),
    )


@router.post("/{solicitacao_id}/status")
def mudar_status(
    request: Request,
    solicitacao_id: int,
    novo_status: str = Form(...),
    parecer: str = Form(""),
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_atual),
):
    solicitacao = db.get(Solicitacao, solicitacao_id)
    if solicitacao is None:
        raise HTTPException(status_code=404, detail="Solicitacao nao encontrada")

    try:
        solicitacao.status = StatusSolicitacao(novo_status)
    except ValueError:
        flash(request, "Status invalido.", "erro")
        return RedirectResponse(f"/solicitacoes/{solicitacao_id}", status_code=303)

    if parecer.strip():
        solicitacao.parecer = parecer.strip()
    db.commit()

    flash(request, f"Proposta marcada como {solicitacao.status.rotulo.lower()}.")
    return RedirectResponse(f"/solicitacoes/{solicitacao_id}", status_code=303)


@router.post("/{solicitacao_id}/converter")
def converter(
    request: Request,
    solicitacao_id: int,
    cpf: str = Form(...),
    valor_principal: str = Form(...),
    taxa_juros_mensal: str = Form(...),
    num_parcelas: int = Form(...),
    sistema: str = Form("price"),
    data_liberacao: date = Form(...),
    data_primeiro_vencimento: date = Form(...),
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_atual),
):
    """Aprova a proposta, cria (ou reaproveita) o cliente e lanca o emprestimo."""
    solicitacao = db.get(Solicitacao, solicitacao_id)
    if solicitacao is None:
        raise HTTPException(status_code=404, detail="Solicitacao nao encontrada")

    destino = f"/solicitacoes/{solicitacao_id}"

    if solicitacao.convertida:
        flash(request, "Esta proposta ja foi convertida em emprestimo.", "aviso")
        return RedirectResponse(destino, status_code=303)

    try:
        principal = Decimal(valor_principal.replace(",", "."))
        taxa = Decimal(taxa_juros_mensal.replace(",", "."))
    except (InvalidOperation, AttributeError):
        flash(request, "Valor ou taxa em formato invalido.", "erro")
        return RedirectResponse(destino, status_code=303)

    # Propostas enviadas pelo portal ja nascem ligadas a uma conta.
    cliente = db.get(Cliente, solicitacao.cliente_id) if solicitacao.cliente_id else None
    criou_cliente = False

    if cliente is None:
        if not cpf_valido(cpf):
            flash(request, "Informe um CPF valido para cadastrar o cliente.", "erro")
            return RedirectResponse(destino, status_code=303)

        cpf_fmt = formatar_cpf(cpf)
        cliente = db.scalar(select(Cliente).where(Cliente.cpf == cpf_fmt))
        if cliente is None:
            cliente = Cliente(
                nome=solicitacao.nome,
                cpf=cpf_fmt,
                telefone=solicitacao.telefone,
                email=solicitacao.email,
                observacoes=(
                    f"Cadastrado a partir da proposta #{solicitacao.id}."
                    + (f" Finalidade: {solicitacao.finalidade}." if solicitacao.finalidade else "")
                ),
            )
            db.add(cliente)
            db.commit()
            db.refresh(cliente)
            criou_cliente = True

    try:
        emprestimo = criar_emprestimo(
            db,
            cliente_id=cliente.id,
            valor_principal=principal,
            taxa_juros_mensal=taxa,
            num_parcelas=num_parcelas,
            sistema=SistemaAmortizacao(sistema),
            data_liberacao=data_liberacao,
            data_primeiro_vencimento=data_primeiro_vencimento,
            observacoes=f"Originado da proposta #{solicitacao.id}.",
        )
    except ValueError as exc:
        db.rollback()
        flash(request, str(exc), "erro")
        return RedirectResponse(destino, status_code=303)

    solicitacao.status = StatusSolicitacao.APROVADA
    solicitacao.cliente_id = cliente.id
    solicitacao.emprestimo_id = emprestimo.id
    db.commit()

    aviso = "Cliente cadastrado e emprestimo lancado." if criou_cliente else (
        "Emprestimo lancado para o cliente ja cadastrado."
    )
    if cliente.tem_acesso:
        aviso += " O cliente ja pode assinar o contrato pelo portal."
    flash(request, aviso + " O valor sera creditado no saldo apos a assinatura do contrato.")
    return RedirectResponse(f"/emprestimos/{emprestimo.id}", status_code=303)


@router.post("/{solicitacao_id}/excluir")
def excluir(
    request: Request,
    solicitacao_id: int,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_atual),
):
    solicitacao = db.get(Solicitacao, solicitacao_id)
    if solicitacao is None:
        raise HTTPException(status_code=404, detail="Solicitacao nao encontrada")

    db.delete(solicitacao)
    db.commit()

    flash(request, f"Proposta #{solicitacao_id} excluida.", "aviso")
    return RedirectResponse("/solicitacoes", status_code=303)
