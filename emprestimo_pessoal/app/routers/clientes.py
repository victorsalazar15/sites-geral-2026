from decimal import Decimal

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from app.database import get_db
from app.dependencies import flash, render, usuario_atual
from app.models import Cliente, Emprestimo, StatusEmprestimo, Usuario
from app.services.validadores import (
    cpf_valido,
    formatar_cpf,
    formatar_telefone,
    parse_data_br,
    somente_digitos,
)

router = APIRouter(prefix="/clientes", tags=["clientes"])


def _dados_form(
    nome: str,
    cpf: str,
    telefone: str,
    email: str,
    endereco: str,
    observacoes: str,
    data_nascimento: str = "",
) -> dict:
    return {
        "nome": nome,
        "cpf": cpf,
        "telefone": telefone,
        "email": email,
        "endereco": endereco,
        "observacoes": observacoes,
        "data_nascimento": data_nascimento,
    }


@router.get("")
def listar(
    request: Request,
    busca: str = "",
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_atual),
):
    stmt = (
        select(Cliente)
        .options(selectinload(Cliente.emprestimos).selectinload(Emprestimo.parcelas))
        .order_by(Cliente.nome)
    )
    if busca:
        termo = f"%{busca.strip()}%"
        digitos = somente_digitos(busca)
        condicoes = [Cliente.nome.like(termo), Cliente.telefone.like(termo)]
        if digitos:
            condicoes.append(Cliente.cpf.like(f"%{digitos}%"))
            condicoes.append(Cliente.cpf.like(f"%{formatar_cpf(digitos)}%"))
        stmt = stmt.where(or_(*condicoes))

    clientes = []
    for cliente in db.scalars(stmt).all():
        ativos = [e for e in cliente.emprestimos if e.status != StatusEmprestimo.CANCELADO]
        clientes.append(
            {
                "cliente": cliente,
                "qtd_emprestimos": len(ativos),
                "saldo_aberto": sum((e.saldo_aberto for e in ativos), Decimal("0.00")),
            }
        )

    return render(
        request, "clientes/lista.html", usuario=usuario, secao="clientes",
        clientes=clientes, busca=busca,
    )


@router.get("/novo")
def form_novo(request: Request, usuario: Usuario = Depends(usuario_atual)):
    return render(request, "clientes/form.html", usuario=usuario, secao="clientes", cliente=None)


@router.post("/novo")
def criar(
    request: Request,
    nome: str = Form(...),
    cpf: str = Form(...),
    telefone: str = Form(""),
    email: str = Form(""),
    data_nascimento: str = Form(""),
    endereco: str = Form(""),
    observacoes: str = Form(""),
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_atual),
):
    dados = _dados_form(nome, cpf, telefone, email, endereco, observacoes, data_nascimento)

    def erro(mensagem: str):
        return render(
            request, "clientes/form.html", usuario=usuario, secao="clientes",
            cliente=None, dados=dados, erro=mensagem,
        )

    if not cpf_valido(cpf):
        return erro("CPF invalido.")

    try:
        nascimento = parse_data_br(data_nascimento)
    except ValueError as exc:
        return erro(str(exc))

    cpf_fmt = formatar_cpf(cpf)
    if db.scalar(select(Cliente).where(Cliente.cpf == cpf_fmt)):
        return erro("Ja existe um cliente com este CPF.")

    email_limpo = email.strip().lower() or None
    if email_limpo and db.scalar(select(Cliente).where(Cliente.email == email_limpo)):
        return erro("Ja existe um cliente com este e-mail.")

    cliente = Cliente(
        nome=nome.strip(),
        cpf=cpf_fmt,
        telefone=formatar_telefone(telefone) if telefone.strip() else None,
        email=email_limpo,
        data_nascimento=nascimento,
        endereco=endereco.strip() or None,
        observacoes=observacoes.strip() or None,
    )
    db.add(cliente)
    db.commit()
    db.refresh(cliente)

    flash(request, f"Cliente {cliente.nome} cadastrado.")
    return RedirectResponse(f"/clientes/{cliente.id}", status_code=303)


@router.get("/{cliente_id}")
def detalhe(
    request: Request,
    cliente_id: int,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_atual),
):
    cliente = db.get(Cliente, cliente_id)
    if cliente is None:
        raise HTTPException(status_code=404, detail="Cliente nao encontrado")

    ativos = [e for e in cliente.emprestimos if e.status != StatusEmprestimo.CANCELADO]
    totais = {
        "emprestado": sum((e.valor_principal for e in ativos), Decimal("0.00")),
        "pago": sum((e.total_pago for e in ativos), Decimal("0.00")),
        "aberto": sum((e.saldo_aberto for e in ativos), Decimal("0.00")),
    }

    return render(
        request, "clientes/detalhe.html", usuario=usuario, secao="clientes",
        cliente=cliente, totais=totais,
    )


@router.get("/{cliente_id}/editar")
def form_editar(
    request: Request,
    cliente_id: int,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_atual),
):
    cliente = db.get(Cliente, cliente_id)
    if cliente is None:
        raise HTTPException(status_code=404, detail="Cliente nao encontrado")
    return render(request, "clientes/form.html", usuario=usuario, secao="clientes", cliente=cliente)


@router.post("/{cliente_id}/editar")
def editar(
    request: Request,
    cliente_id: int,
    nome: str = Form(...),
    cpf: str = Form(...),
    telefone: str = Form(""),
    email: str = Form(""),
    data_nascimento: str = Form(""),
    endereco: str = Form(""),
    observacoes: str = Form(""),
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_atual),
):
    cliente = db.get(Cliente, cliente_id)
    if cliente is None:
        raise HTTPException(status_code=404, detail="Cliente nao encontrado")

    dados = _dados_form(nome, cpf, telefone, email, endereco, observacoes, data_nascimento)

    def erro(mensagem: str):
        return render(
            request, "clientes/form.html", usuario=usuario, secao="clientes",
            cliente=cliente, dados=dados, erro=mensagem,
        )

    if not cpf_valido(cpf):
        return erro("CPF invalido.")

    try:
        nascimento = parse_data_br(data_nascimento)
    except ValueError as exc:
        return erro(str(exc))

    cpf_fmt = formatar_cpf(cpf)
    if db.scalar(select(Cliente).where(Cliente.cpf == cpf_fmt, Cliente.id != cliente.id)):
        return erro("Ja existe outro cliente com este CPF.")

    email_limpo = email.strip().lower() or None
    if email_limpo and db.scalar(
        select(Cliente).where(Cliente.email == email_limpo, Cliente.id != cliente.id)
    ):
        return erro("Ja existe outro cliente com este e-mail.")

    cliente.nome = nome.strip()
    cliente.cpf = cpf_fmt
    cliente.telefone = formatar_telefone(telefone) if telefone.strip() else None
    cliente.email = email_limpo
    cliente.data_nascimento = nascimento
    cliente.endereco = endereco.strip() or None
    cliente.observacoes = observacoes.strip() or None
    db.commit()

    flash(request, "Cadastro atualizado.")
    return RedirectResponse(f"/clientes/{cliente.id}", status_code=303)


@router.post("/{cliente_id}/excluir")
def excluir(
    request: Request,
    cliente_id: int,
    db: Session = Depends(get_db),
    usuario: Usuario = Depends(usuario_atual),
):
    cliente = db.get(Cliente, cliente_id)
    if cliente is None:
        raise HTTPException(status_code=404, detail="Cliente nao encontrado")

    nome = cliente.nome
    db.delete(cliente)
    db.commit()

    flash(request, f"Cliente {nome} excluido.", "aviso")
    return RedirectResponse("/clientes", status_code=303)
