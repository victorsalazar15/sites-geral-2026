from contextlib import asynccontextmanager
from pathlib import Path
from urllib.parse import quote

from fastapi import FastAPI, Request
from fastapi.responses import RedirectResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy import select
from starlette.middleware.sessions import SessionMiddleware

from app import migracoes
from app import models  # noqa: F401  (garante o registro dos modelos no metadata)
from app.config import settings
from app.database import Base, SessionLocal, criar_database_se_nao_existir, engine
from app.dependencies import RedirecionarParaConta, RedirecionarParaLogin
from app.models import Usuario
from app.routers import (
    auth,
    clientes,
    conta,
    dashboard,
    emprestimos,
    parcelas,
    publico,
    saques,
    simulador,
    solicitacoes,
)
from app.security import gerar_hash

BASE_DIR = Path(__file__).resolve().parent


def preparar_banco() -> None:
    criar_database_se_nao_existir()
    Base.metadata.create_all(bind=engine)
    migracoes.aplicar(engine)

    with SessionLocal() as db:
        email = settings.admin_email.strip().lower()
        if db.scalar(select(Usuario).where(Usuario.email == email)) is None:
            db.add(
                Usuario(
                    nome="Administrador",
                    email=email,
                    senha_hash=gerar_hash(settings.admin_senha),
                )
            )
            db.commit()
            print(f"Usuario administrador criado: {email}")


@asynccontextmanager
async def lifespan(app: FastAPI):
    preparar_banco()
    yield


app = FastAPI(
    title="Emprestimo Pessoal",
    description="Sistema de gestao de emprestimos pessoais",
    version="1.0.0",
    lifespan=lifespan,
    docs_url="/api/docs" if settings.debug else None,
    redoc_url=None,
)

app.add_middleware(
    SessionMiddleware,
    secret_key=settings.secret_key,
    session_cookie="emprestimo_sessao",
    same_site="lax",
    https_only=False,
    max_age=60 * 60 * 8,
)

app.mount("/static", StaticFiles(directory=str(BASE_DIR / "static")), name="static")

app.include_router(publico.router)
app.include_router(conta.router)
app.include_router(auth.router)
app.include_router(dashboard.router)
app.include_router(solicitacoes.router)
app.include_router(saques.router)
app.include_router(clientes.router)
app.include_router(emprestimos.router)
app.include_router(parcelas.router)
app.include_router(simulador.router)


@app.exception_handler(RedirecionarParaLogin)
async def redirecionar_login(request: Request, exc: RedirecionarParaLogin):
    return RedirectResponse("/login", status_code=303)


@app.exception_handler(RedirecionarParaConta)
async def redirecionar_conta(request: Request, exc: RedirecionarParaConta):
    """Quem tenta usar o portal sem sessao cai no cadastro, que e o objetivo do funil."""
    destino = exc.destino or request.url.path
    if request.url.query:
        destino = f"{destino}?{request.url.query}"
    return RedirectResponse(f"/conta/criar?proximo={quote(destino, safe='')}", status_code=303)
