"""Portal do cliente: cadastro, acesso, contrato, saldo e saques."""

from datetime import datetime
from decimal import Decimal
from urllib.parse import quote

from fastapi import APIRouter, Depends, Form, HTTPException, Request
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.config import settings
from app.database import get_db
from app.dependencies import cliente_atual, flash, render_conta
from app.models import (
    Cliente,
    ContaBancaria,
    Emprestimo,
    Parcela,
    Solicitacao,
    StatusEmprestimo,
    StatusSolicitacao,
    TipoChavePix,
    TipoRecebimento,
)
from app.security import gerar_hash, verificar_senha
from app.services import conta_service, contrato_service
from app.services.validadores import (
    cpf_valido,
    formatar_cpf,
    formatar_telefone,
    idade_em_anos,
    parse_data_br,
    parse_valor_br,
    telefone_valido,
)
from app.routers.publico import FINALIDADES

router = APIRouter(prefix="/conta", tags=["portal"])

SENHA_MINIMA = 8


def _empresa_limites() -> dict:
    return {
        "valor_min": settings.valor_minimo,
        "valor_max": settings.valor_maximo,
        "parcelas_max": settings.parcelas_maximo,
        "taxa": Decimal(str(settings.taxa_padrao)),
    }


def _ip(request: Request) -> str | None:
    encaminhado = request.headers.get("x-forwarded-for")
    if encaminhado:
        return encaminhado.split(",")[0].strip()
    return request.client.host if request.client else None


# --------------------------------------------------------------------------
# Cadastro e acesso
# --------------------------------------------------------------------------

def _redirecionar_destino(proximo: str) -> RedirectResponse:
    """So aceita destino interno do portal: assim o parametro nao vira open redirect."""
    destino = proximo if proximo.startswith("/conta") else "/conta"
    return RedirectResponse(destino, status_code=303)


@router.get("/criar")
def form_criar(request: Request, proximo: str = "", valor: str = "", parcelas: str = ""):
    if request.session.get("cliente_id"):
        return _redirecionar_destino(proximo)
    return render_conta(
        request, "conta/criar.html", secao="criar",
        proximo=proximo, valor=valor, parcelas=parcelas, limites=_empresa_limites(),
    )


@router.post("/criar")
def criar(
    request: Request,
    nome: str = Form(...),
    cpf: str = Form(...),
    data_nascimento: str = Form(...),
    telefone: str = Form(...),
    email: str = Form(...),
    senha: str = Form(...),
    confirmar_senha: str = Form(...),
    proximo: str = Form(""),
    valor: str = Form(""),
    parcelas: str = Form(""),
    db: Session = Depends(get_db),
):
    dados = {
        "nome": nome, "cpf": cpf, "data_nascimento": data_nascimento,
        "telefone": telefone, "email": email,
    }

    def erro(mensagem: str):
        return render_conta(
            request, "conta/criar.html", secao="criar", dados=dados, erro=mensagem,
            proximo=proximo, valor=valor, parcelas=parcelas, limites=_empresa_limites(),
        )

    if len(nome.strip().split()) < 2:
        return erro("Informe o nome completo, com sobrenome.")
    if not cpf_valido(cpf):
        return erro("O CPF informado nao e valido.")
    if not telefone_valido(telefone):
        return erro("Informe um telefone valido com DDD.")

    try:
        nascimento = parse_data_br(data_nascimento)
    except ValueError as exc:
        return erro(str(exc))
    if nascimento is None:
        return erro("Informe a data de nascimento.")

    idade = idade_em_anos(nascimento)
    if idade < 18:
        return erro("E preciso ter 18 anos ou mais para contratar credito.")
    if idade > 110:
        return erro("Confira a data de nascimento.")

    if len(senha) < SENHA_MINIMA:
        return erro(f"A senha precisa de pelo menos {SENHA_MINIMA} caracteres.")
    if senha != confirmar_senha:
        return erro("As senhas nao sao iguais.")

    email_limpo = email.strip().lower()
    cpf_fmt = formatar_cpf(cpf)

    if db.scalar(select(Cliente).where(Cliente.email == email_limpo)):
        return erro("Ja existe uma conta com este e-mail. Use a opcao de entrar.")

    existente = db.scalar(select(Cliente).where(Cliente.cpf == cpf_fmt))
    if existente is not None:
        if existente.tem_acesso:
            return erro("Ja existe uma conta com este CPF. Use a opcao de entrar.")
        # Cliente cadastrado pelo balcao ativando o acesso online agora.
        existente.senha_hash = gerar_hash(senha)
        existente.acesso_ativo = True
        existente.email = email_limpo
        existente.telefone = formatar_telefone(telefone)
        existente.data_nascimento = nascimento
        existente.ultimo_acesso = datetime.now()
        db.commit()
        request.session["cliente_id"] = existente.id
        flash(request, "Acesso ativado para o seu cadastro que ja existia.")
        return _redirecionar_destino(proximo)

    cliente = Cliente(
        nome=nome.strip(),
        cpf=cpf_fmt,
        email=email_limpo,
        telefone=formatar_telefone(telefone),
        data_nascimento=nascimento,
        senha_hash=gerar_hash(senha),
        acesso_ativo=True,
        ultimo_acesso=datetime.now(),
    )
    db.add(cliente)
    db.commit()
    db.refresh(cliente)

    request.session["cliente_id"] = cliente.id
    flash(request, f"Conta criada. Bem-vindo, {cliente.primeiro_nome}.")
    return _redirecionar_destino(proximo)


@router.get("/entrar")
def form_entrar(request: Request, proximo: str = ""):
    if request.session.get("cliente_id"):
        return _redirecionar_destino(proximo)
    return render_conta(request, "conta/entrar.html", secao="entrar", proximo=proximo)


@router.post("/entrar")
def entrar(
    request: Request,
    email: str = Form(...),
    senha: str = Form(...),
    proximo: str = Form(""),
    db: Session = Depends(get_db),
):
    cliente = conta_service.cliente_por_email(db, email)
    if cliente is None or not cliente.tem_acesso or not verificar_senha(senha, cliente.senha_hash):
        return render_conta(
            request, "conta/entrar.html", secao="entrar",
            erro="E-mail ou senha invalidos.", email=email, proximo=proximo,
        )

    cliente.ultimo_acesso = datetime.now()
    db.commit()

    request.session["cliente_id"] = cliente.id
    return _redirecionar_destino(proximo)


@router.get("/sair")
def sair(request: Request):
    request.session.pop("cliente_id", None)
    return RedirectResponse("/", status_code=303)


# --------------------------------------------------------------------------
# Visao geral
# --------------------------------------------------------------------------

@router.get("")
def visao_geral(
    request: Request,
    db: Session = Depends(get_db),
    cliente: Cliente = Depends(cliente_atual),
):
    emprestimos = list(
        db.scalars(
            select(Emprestimo)
            .options(selectinload(Emprestimo.parcelas), selectinload(Emprestimo.contrato))
            .where(Emprestimo.cliente_id == cliente.id)
            .order_by(Emprestimo.id.desc())
        ).all()
    )
    solicitacoes = list(
        db.scalars(
            select(Solicitacao)
            .where(Solicitacao.cliente_id == cliente.id)
            .order_by(Solicitacao.id.desc())
        ).all()
    )
    pendentes_assinatura = [e for e in emprestimos if not e.assinado]
    proximas = sorted(
        (p for e in emprestimos if e.status == StatusEmprestimo.ATIVO for p in e.parcelas
         if p.status.value != "paga"),
        key=lambda p: p.vencimento,
    )[:5]

    return render_conta(
        request, "conta/visao_geral.html", cliente=cliente, secao="inicio",
        saldo=conta_service.saldo(db, cliente.id),
        emprestimos=emprestimos,
        solicitacoes=solicitacoes,
        pendentes_assinatura=pendentes_assinatura,
        proximas=proximas,
        tem_conta_recebimento=bool(cliente.contas_bancarias),
        limites=_empresa_limites(),
    )


@router.get("/extrato")
def extrato(
    request: Request,
    db: Session = Depends(get_db),
    cliente: Cliente = Depends(cliente_atual),
):
    return render_conta(
        request, "conta/extrato.html", cliente=cliente, secao="extrato",
        saldo=conta_service.saldo(db, cliente.id),
        movimentacoes=conta_service.extrato(db, cliente.id),
        saques=cliente.saques,
    )


# --------------------------------------------------------------------------
# Solicitacao de credito
# --------------------------------------------------------------------------

@router.get("/solicitar")
def form_solicitar(
    request: Request,
    valor: str = "",
    parcelas: str = "",
    cliente: Cliente = Depends(cliente_atual),
):
    return render_conta(
        request, "conta/solicitar.html", cliente=cliente, secao="solicitar",
        valor=valor or settings.valor_minimo,
        parcelas=parcelas or 12,
        finalidades=FINALIDADES,
        limites=_empresa_limites(),
    )


@router.post("/solicitar")
def solicitar(
    request: Request,
    valor_desejado: str = Form(...),
    parcelas_desejadas: int = Form(...),
    finalidade: str = Form(""),
    renda_mensal: str = Form(""),
    observacoes: str = Form(""),
    db: Session = Depends(get_db),
    cliente: Cliente = Depends(cliente_atual),
):
    def erro(mensagem: str):
        return render_conta(
            request, "conta/solicitar.html", cliente=cliente, secao="solicitar",
            valor=valor_desejado, parcelas=parcelas_desejadas, finalidades=FINALIDADES,
            limites=_empresa_limites(), erro=mensagem,
        )

    try:
        valor = parse_valor_br(valor_desejado)
    except ValueError as exc:
        return erro(str(exc))

    if not (settings.valor_minimo <= valor <= settings.valor_maximo):
        return erro(
            f"O valor deve ficar entre R$ {settings.valor_minimo} e R$ {settings.valor_maximo}."
        )
    if not (1 <= parcelas_desejadas <= settings.parcelas_maximo):
        return erro(f"O prazo deve ser de 1 a {settings.parcelas_maximo} parcelas.")

    renda = None
    if renda_mensal.strip():
        try:
            renda = parse_valor_br(renda_mensal)
        except ValueError as exc:
            return erro(str(exc))
        if renda < 0:
            return erro("Renda mensal invalida.")

    em_aberto = db.scalar(
        select(Solicitacao).where(
            Solicitacao.cliente_id == cliente.id,
            Solicitacao.status.in_((StatusSolicitacao.NOVA, StatusSolicitacao.EM_ANALISE)),
        )
    )
    if em_aberto is not None:
        return erro(
            f"Voce ja tem a proposta #{em_aberto.id:05d} em analise. "
            "Aguarde o retorno antes de enviar outra."
        )

    solicitacao = Solicitacao(
        cliente_id=cliente.id,
        nome=cliente.nome,
        cpf=cliente.cpf,
        telefone=cliente.telefone or "",
        email=cliente.email,
        valor_desejado=valor,
        parcelas_desejadas=parcelas_desejadas,
        finalidade=finalidade.strip() or None,
        renda_mensal=renda,
        observacoes=observacoes.strip() or None,
        status=StatusSolicitacao.NOVA,
    )
    db.add(solicitacao)
    db.commit()
    db.refresh(solicitacao)

    flash(request, f"Proposta #{solicitacao.id:05d} enviada. Vamos analisar e entrar em contato.")
    return RedirectResponse("/conta", status_code=303)


# --------------------------------------------------------------------------
# Emprestimos e contrato
# --------------------------------------------------------------------------

def _emprestimo_do_cliente(db: Session, emprestimo_id: int, cliente: Cliente) -> Emprestimo:
    emprestimo = db.scalar(
        select(Emprestimo)
        .options(
            selectinload(Emprestimo.parcelas).selectinload(Parcela.pagamentos),
            selectinload(Emprestimo.contrato),
            selectinload(Emprestimo.cliente),
        )
        .where(Emprestimo.id == emprestimo_id, Emprestimo.cliente_id == cliente.id)
    )
    if emprestimo is None:
        raise HTTPException(status_code=404, detail="Emprestimo nao encontrado")
    return emprestimo


@router.get("/emprestimos/{emprestimo_id}")
def emprestimo_detalhe(
    request: Request,
    emprestimo_id: int,
    db: Session = Depends(get_db),
    cliente: Cliente = Depends(cliente_atual),
):
    emprestimo = _emprestimo_do_cliente(db, emprestimo_id, cliente)
    return render_conta(
        request, "conta/emprestimo.html", cliente=cliente, secao="inicio",
        emprestimo=emprestimo,
    )


@router.get("/emprestimos/{emprestimo_id}/contrato")
def contrato(
    request: Request,
    emprestimo_id: int,
    db: Session = Depends(get_db),
    cliente: Cliente = Depends(cliente_atual),
):
    emprestimo = _emprestimo_do_cliente(db, emprestimo_id, cliente)
    contrato = contrato_service.obter_ou_criar(db, emprestimo)

    return render_conta(
        request, "conta/contrato.html", cliente=cliente, secao="inicio",
        emprestimo=emprestimo, contrato=contrato, credor=_credor(),
    )


def _credor() -> dict:
    return {
        "nome": settings.empresa_nome,
        "telefone": settings.empresa_telefone,
        "email": settings.empresa_email,
    }


@router.post("/emprestimos/{emprestimo_id}/contrato/assinar")
def assinar_contrato(
    request: Request,
    emprestimo_id: int,
    confirmo: str = Form(""),
    db: Session = Depends(get_db),
    cliente: Cliente = Depends(cliente_atual),
):
    emprestimo = _emprestimo_do_cliente(db, emprestimo_id, cliente)
    contrato = contrato_service.obter_ou_criar(db, emprestimo)
    destino = f"/conta/emprestimos/{emprestimo_id}/contrato"

    if not confirmo:
        flash(request, "Marque a confirmacao de leitura para assinar.", "erro")
        return RedirectResponse(destino, status_code=303)

    if contrato.assinado:
        flash(request, "Este contrato ja estava assinado.", "aviso")
        return RedirectResponse(destino, status_code=303)

    contrato_service.aceitar(
        db, contrato,
        nome=cliente.nome,
        ip=_ip(request),
        agente=request.headers.get("user-agent"),
    )
    conta_service.creditar_emprestimo(db, emprestimo)

    flash(
        request,
        f"Contrato assinado. R$ {emprestimo.valor_principal} foram creditados no seu saldo.",
    )
    return RedirectResponse("/conta", status_code=303)


# --------------------------------------------------------------------------
# Dados de recebimento
# --------------------------------------------------------------------------

@router.get("/recebimento")
def recebimento(
    request: Request,
    db: Session = Depends(get_db),
    cliente: Cliente = Depends(cliente_atual),
):
    return render_conta(
        request, "conta/recebimento.html", cliente=cliente, secao="recebimento",
        contas=cliente.contas_bancarias,
        tipos_chave=list(TipoChavePix),
    )


@router.post("/recebimento")
def adicionar_recebimento(
    request: Request,
    tipo: str = Form(...),
    apelido: str = Form(""),
    tipo_chave: str = Form(""),
    chave_pix: str = Form(""),
    banco: str = Form(""),
    agencia: str = Form(""),
    conta: str = Form(""),
    tipo_conta: str = Form("corrente"),
    db: Session = Depends(get_db),
    cliente: Cliente = Depends(cliente_atual),
):
    destino = "/conta/recebimento"

    def erro(mensagem: str):
        flash(request, mensagem, "erro")
        return RedirectResponse(destino, status_code=303)

    if tipo not in ("pix", "bancaria"):
        return erro("Escolha PIX ou conta bancaria.")

    registro = ContaBancaria(
        cliente_id=cliente.id,
        tipo=TipoRecebimento(tipo),
        apelido=apelido.strip() or None,
        titular=cliente.nome,
        cpf_titular=cliente.cpf,
        principal=not cliente.contas_bancarias,
    )

    if tipo == "pix":
        if tipo_chave not in [t.value for t in TipoChavePix]:
            return erro("Escolha o tipo da chave PIX.")
        if not chave_pix.strip():
            return erro("Informe a chave PIX.")

        chave = chave_pix.strip()
        if tipo_chave == "cpf":
            if not cpf_valido(chave):
                return erro("A chave PIX do tipo CPF precisa ser um CPF valido.")
            chave = formatar_cpf(chave)
            if chave != cliente.cpf:
                return erro("A chave PIX de CPF precisa ser o seu proprio CPF.")
        elif tipo_chave == "telefone":
            if not telefone_valido(chave):
                return erro("Informe um telefone valido com DDD.")
            chave = formatar_telefone(chave)
        elif tipo_chave == "email" and "@" not in chave:
            return erro("Informe um e-mail valido como chave PIX.")

        registro.tipo_chave = TipoChavePix(tipo_chave)
        registro.chave_pix = chave
    else:
        if not banco.strip() or not agencia.strip() or not conta.strip():
            return erro("Preencha banco, agencia e conta.")
        registro.banco = banco.strip()
        registro.agencia = agencia.strip()
        registro.conta = conta.strip()
        registro.tipo_conta = tipo_conta

    db.add(registro)
    db.commit()

    flash(request, "Dados de recebimento cadastrados.")
    return RedirectResponse(destino, status_code=303)


@router.post("/recebimento/{conta_id}/principal")
def tornar_principal(
    request: Request,
    conta_id: int,
    db: Session = Depends(get_db),
    cliente: Cliente = Depends(cliente_atual),
):
    registro = db.get(ContaBancaria, conta_id)
    if registro is None or registro.cliente_id != cliente.id:
        raise HTTPException(status_code=404, detail="Conta nao encontrada")

    conta_service.definir_conta_principal(db, cliente.id, conta_id)
    flash(request, "Destino principal atualizado.")
    return RedirectResponse("/conta/recebimento", status_code=303)


@router.post("/recebimento/{conta_id}/excluir")
def excluir_recebimento(
    request: Request,
    conta_id: int,
    db: Session = Depends(get_db),
    cliente: Cliente = Depends(cliente_atual),
):
    registro = db.get(ContaBancaria, conta_id)
    if registro is None or registro.cliente_id != cliente.id:
        raise HTTPException(status_code=404, detail="Conta nao encontrada")

    db.delete(registro)
    db.commit()
    flash(request, "Destino removido.", "aviso")
    return RedirectResponse("/conta/recebimento", status_code=303)


# --------------------------------------------------------------------------
# Saque
# --------------------------------------------------------------------------

@router.get("/sacar")
def form_sacar(
    request: Request,
    db: Session = Depends(get_db),
    cliente: Cliente = Depends(cliente_atual),
):
    return render_conta(
        request, "conta/sacar.html", cliente=cliente, secao="sacar",
        saldo=conta_service.saldo(db, cliente.id),
        contas=cliente.contas_bancarias,
        minimo=conta_service.SAQUE_MINIMO,
    )


@router.post("/sacar")
def sacar(
    request: Request,
    valor: str = Form(...),
    conta_bancaria_id: int = Form(...),
    db: Session = Depends(get_db),
    cliente: Cliente = Depends(cliente_atual),
):
    try:
        valor_decimal = parse_valor_br(valor)
        saque = conta_service.solicitar_saque(
            db, cliente_id=cliente.id, conta_bancaria_id=conta_bancaria_id, valor=valor_decimal
        )
    except ValueError as exc:
        db.rollback()
        flash(request, str(exc), "erro")
        return RedirectResponse("/conta/sacar", status_code=303)

    flash(request, f"Saque de R$ {saque.valor} solicitado. O pagamento sera processado em breve.")
    return RedirectResponse("/conta/extrato", status_code=303)


def url_criar_conta(destino: str) -> str:
    return f"/conta/criar?proximo={quote(destino, safe='')}"
