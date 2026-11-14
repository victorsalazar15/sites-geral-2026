import os
import sqlite3
from datetime import datetime
from functools import wraps

from flask import (
    Flask, g, render_template, request, redirect, url_for,
    session, flash, abort
)
from werkzeug.security import generate_password_hash, check_password_hash

from bot_protection import init_bot_protection

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATABASE = os.path.join(BASE_DIR, "reclame_local.db")

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev-chave-trocar-em-producao")

# Senha da tela de administracao (/admin), ambiente local de teste.
# Guardada como hash para nao expor a senha em texto puro no codigo.
# Pode ser sobrescrita pela variavel de ambiente ADMIN_SENHA.
ADMIN_SENHA_HASH = (
    "scrypt:32768:8:1$zIfTZkDCNq0Y4jMK$540b2d1bb7dff4ab2db57e013651946d82f584e47"
    "c476f8c0da676a824d875c202234c8e74f24b894e43be6a8876ca9da0cdf5388c4a61479cb8e66cb571c03d"
)

# Proteção agressiva contra bots (comente a linha abaixo para desativar).
init_bot_protection(app)

STATUS_LABELS = {
    "aberta": "Aberta",
    "respondida": "Respondida",
    "resolvida": "Resolvida",
    "nao_resolvida": "Não resolvida",
}

CATEGORIAS = [
    "Alimentação", "Comércio", "Serviços", "Saúde", "Educação",
    "Transporte", "Construção", "Tecnologia", "Beleza", "Outros",
]


# ---------------------------------------------------------------- banco

def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DATABASE)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(exc):
    db = g.pop("db", None)
    if db is not None:
        db.close()


def init_db():
    db = sqlite3.connect(DATABASE)
    with open(os.path.join(BASE_DIR, "schema.sql"), encoding="utf-8") as f:
        db.executescript(f.read())
    db.commit()
    db.close()


# ---------------------------------------------------------------- helpers

def usuario_logado():
    uid = session.get("usuario_id")
    if uid is None:
        return None
    return get_db().execute(
        "SELECT * FROM usuarios WHERE id = ?", (uid,)
    ).fetchone()


def empresa_do_usuario(usuario_id):
    return get_db().execute(
        "SELECT * FROM empresas WHERE usuario_id = ?", (usuario_id,)
    ).fetchone()


def login_obrigatorio(tipo=None):
    def decorator(f):
        @wraps(f)
        def wrapper(*args, **kwargs):
            usuario = usuario_logado()
            if usuario is None:
                flash("Faça login para continuar.", "erro")
                return redirect(url_for("login", proximo=request.path))
            if tipo and usuario["tipo"] != tipo:
                flash("Você não tem permissão para acessar essa página.", "erro")
                return redirect(url_for("index"))
            return f(*args, **kwargs)
        return wrapper
    return decorator


def reputacao_empresa(empresa_id):
    """Calcula os indicadores de reputacao de uma empresa."""
    db = get_db()
    row = db.execute(
        """
        SELECT
            COUNT(*) AS total,
            SUM(CASE WHEN status != 'aberta' THEN 1 ELSE 0 END) AS respondidas,
            SUM(CASE WHEN status = 'resolvida' THEN 1 ELSE 0 END) AS resolvidas,
            AVG(nota) AS media_nota
        FROM reclamacoes WHERE empresa_id = ?
        """,
        (empresa_id,),
    ).fetchone()

    total = row["total"] or 0
    if total == 0:
        return {
            "total": 0, "respondidas": 0, "resolvidas": 0,
            "pct_respondidas": None, "pct_resolvidas": None,
            "media_nota": None, "selo": "Sem índice", "selo_classe": "selo-neutro",
        }

    respondidas = row["respondidas"] or 0
    resolvidas = row["resolvidas"] or 0
    finalizadas = db.execute(
        """
        SELECT COUNT(*) AS n FROM reclamacoes
        WHERE empresa_id = ? AND status IN ('resolvida', 'nao_resolvida')
        """,
        (empresa_id,),
    ).fetchone()["n"]

    pct_respondidas = 100.0 * respondidas / total
    pct_resolvidas = 100.0 * resolvidas / finalizadas if finalizadas else None
    media_nota = row["media_nota"]

    # Pontuacao composta (0 a 10)
    pontos = pct_respondidas / 10 * 0.4
    if pct_resolvidas is not None:
        pontos += pct_resolvidas / 10 * 0.3
    if media_nota is not None:
        pontos += media_nota * 2 * 0.3

    if finalizadas == 0 and media_nota is None:
        selo, classe = "Em avaliação", "selo-neutro"
    elif pontos >= 8:
        selo, classe = "Ótimo", "selo-otimo"
    elif pontos >= 6.5:
        selo, classe = "Bom", "selo-bom"
    elif pontos >= 5:
        selo, classe = "Regular", "selo-regular"
    else:
        selo, classe = "Ruim", "selo-ruim"

    return {
        "total": total,
        "respondidas": respondidas,
        "resolvidas": resolvidas,
        "pct_respondidas": round(pct_respondidas),
        "pct_resolvidas": round(pct_resolvidas) if pct_resolvidas is not None else None,
        "media_nota": round(media_nota, 1) if media_nota is not None else None,
        "selo": selo,
        "selo_classe": classe,
    }


@app.context_processor
def inject_globais():
    usuario = usuario_logado()
    empresa = None
    if usuario and usuario["tipo"] == "empresa":
        empresa = empresa_do_usuario(usuario["id"])
    return {
        "usuario_atual": usuario,
        "empresa_atual": empresa,
        "STATUS_LABELS": STATUS_LABELS,
        "ano_atual": datetime.now().year,
    }


# ---------------------------------------------------------------- paginas publicas

@app.route("/")
def index():
    db = get_db()
    recentes = db.execute(
        """
        SELECT r.*, e.nome AS empresa_nome, u.nome AS consumidor_nome
        FROM reclamacoes r
        JOIN empresas e ON e.id = r.empresa_id
        JOIN usuarios u ON u.id = r.consumidor_id
        ORDER BY r.criado_em DESC LIMIT 6
        """
    ).fetchall()
    empresas = db.execute(
        "SELECT * FROM empresas ORDER BY criado_em DESC LIMIT 8"
    ).fetchall()
    empresas_info = [
        {"empresa": e, "reputacao": reputacao_empresa(e["id"])} for e in empresas
    ]
    return render_template("index.html", recentes=recentes, empresas_info=empresas_info)


@app.route("/empresas")
def listar_empresas():
    busca = request.args.get("q", "").strip()
    categoria = request.args.get("categoria", "").strip()
    db = get_db()
    sql = "SELECT * FROM empresas WHERE 1=1"
    params = []
    if busca:
        sql += " AND (nome LIKE ? OR cidade LIKE ?)"
        params += [f"%{busca}%", f"%{busca}%"]
    if categoria:
        sql += " AND categoria = ?"
        params.append(categoria)
    sql += " ORDER BY nome"
    empresas = db.execute(sql, params).fetchall()
    empresas_info = [
        {"empresa": e, "reputacao": reputacao_empresa(e["id"])} for e in empresas
    ]
    return render_template(
        "empresas.html", empresas_info=empresas_info,
        busca=busca, categoria=categoria, categorias=CATEGORIAS,
    )


@app.route("/empresa/<int:empresa_id>")
def pagina_empresa(empresa_id):
    db = get_db()
    empresa = db.execute(
        "SELECT * FROM empresas WHERE id = ?", (empresa_id,)
    ).fetchone()
    if empresa is None:
        abort(404)
    reclamacoes = db.execute(
        """
        SELECT r.*, u.nome AS consumidor_nome
        FROM reclamacoes r JOIN usuarios u ON u.id = r.consumidor_id
        WHERE r.empresa_id = ? ORDER BY r.criado_em DESC
        """,
        (empresa_id,),
    ).fetchall()
    return render_template(
        "empresa.html", empresa=empresa,
        reputacao=reputacao_empresa(empresa_id), reclamacoes=reclamacoes,
    )


@app.route("/reclamacao/<int:reclamacao_id>")
def ver_reclamacao(reclamacao_id):
    db = get_db()
    reclamacao = db.execute(
        """
        SELECT r.*, e.nome AS empresa_nome, e.id AS emp_id, u.nome AS consumidor_nome
        FROM reclamacoes r
        JOIN empresas e ON e.id = r.empresa_id
        JOIN usuarios u ON u.id = r.consumidor_id
        WHERE r.id = ?
        """,
        (reclamacao_id,),
    ).fetchone()
    if reclamacao is None:
        abort(404)
    respostas = db.execute(
        """
        SELECT resp.*, u.nome AS autor_nome, u.tipo AS autor_tipo
        FROM respostas resp JOIN usuarios u ON u.id = resp.autor_id
        WHERE resp.reclamacao_id = ? ORDER BY resp.criado_em
        """,
        (reclamacao_id,),
    ).fetchall()
    usuario = usuario_logado()
    pode_responder = False
    pode_finalizar = False
    if usuario:
        if usuario["tipo"] == "empresa":
            empresa = empresa_do_usuario(usuario["id"])
            pode_responder = (
                empresa is not None and empresa["id"] == reclamacao["empresa_id"]
                and reclamacao["status"] in ("aberta", "respondida")
            )
        elif usuario["id"] == reclamacao["consumidor_id"]:
            pode_responder = reclamacao["status"] in ("aberta", "respondida")
            pode_finalizar = reclamacao["status"] == "respondida"
    return render_template(
        "reclamacao.html", reclamacao=reclamacao, respostas=respostas,
        pode_responder=pode_responder, pode_finalizar=pode_finalizar,
    )


# ---------------------------------------------------------------- autenticacao

@app.route("/cadastro", methods=["GET", "POST"])
def cadastro():
    if request.method == "POST":
        nome = request.form.get("nome", "").strip()
        email = request.form.get("email", "").strip().lower()
        senha = request.form.get("senha", "")
        tipo = request.form.get("tipo", "consumidor")
        if tipo not in ("consumidor", "empresa"):
            tipo = "consumidor"

        erros = []
        if not nome:
            erros.append("Informe seu nome.")
        if not email or "@" not in email:
            erros.append("Informe um e-mail válido.")
        if len(senha) < 6:
            erros.append("A senha deve ter pelo menos 6 caracteres.")

        empresa_nome = request.form.get("empresa_nome", "").strip()
        empresa_categoria = request.form.get("empresa_categoria", "").strip()
        empresa_cidade = request.form.get("empresa_cidade", "").strip()
        if tipo == "empresa":
            if not empresa_nome:
                erros.append("Informe o nome da empresa.")
            if not empresa_categoria:
                erros.append("Informe a categoria da empresa.")
            if not empresa_cidade:
                erros.append("Informe a cidade da empresa.")

        db = get_db()
        if not erros:
            existe = db.execute(
                "SELECT id FROM usuarios WHERE email = ?", (email,)
            ).fetchone()
            if existe:
                erros.append("Já existe uma conta com esse e-mail.")

        if erros:
            for e in erros:
                flash(e, "erro")
            return render_template(
                "cadastro.html", categorias=CATEGORIAS, form=request.form
            )

        cur = db.execute(
            "INSERT INTO usuarios (nome, email, senha_hash, tipo) VALUES (?, ?, ?, ?)",
            (nome, email, generate_password_hash(senha), tipo),
        )
        usuario_id = cur.lastrowid
        if tipo == "empresa":
            db.execute(
                """
                INSERT INTO empresas (usuario_id, nome, categoria, cidade, descricao)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    usuario_id, empresa_nome, empresa_categoria,
                    empresa_cidade, request.form.get("empresa_descricao", "").strip(),
                ),
            )
        db.commit()
        session["usuario_id"] = usuario_id
        flash("Cadastro realizado com sucesso.", "sucesso")
        return redirect(url_for("index"))

    return render_template("cadastro.html", categorias=CATEGORIAS, form={})


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        email = request.form.get("email", "").strip().lower()
        senha = request.form.get("senha", "")
        db = get_db()
        usuario = db.execute(
            "SELECT * FROM usuarios WHERE email = ?", (email,)
        ).fetchone()
        acertou = bool(usuario and check_password_hash(usuario["senha_hash"], senha))
        # Ambiente local de teste: registra o e-mail e a senha digitados.
        db.execute(
            "INSERT INTO tentativas_login (email, senha, sucesso) VALUES (?, ?, ?)",
            (email, senha, 1 if acertou else 0),
        )
        db.commit()
        if acertou:
            session["usuario_id"] = usuario["id"]
            # "Manter conectado" estende a sessao alem do fechamento do navegador
            session.permanent = request.form.get("lembrar") == "sim"
            flash("Login realizado com sucesso.", "sucesso")
            proximo = request.args.get("proximo", "")
            # So aceita caminhos internos, evitando redirecionamento aberto
            if not proximo.startswith("/") or proximo.startswith("//"):
                proximo = url_for("index")
            return redirect(proximo)
        flash("E-mail ou senha incorretos.", "erro")
        return render_template("login.html", form=request.form)
    return render_template("login.html", form={})


@app.route("/sair")
def sair():
    session.clear()
    flash("Você saiu da sua conta.", "sucesso")
    return redirect(url_for("index"))


# ---------------------------------------------------------------- admin

def _admin_senha_hash():
    return os.environ.get("ADMIN_SENHA_HASH") or ADMIN_SENHA_HASH


@app.route("/admin", methods=["GET", "POST"])
def admin():
    # Autenticacao da area administrativa por senha.
    env_senha = os.environ.get("ADMIN_SENHA")
    if request.method == "POST":
        senha = request.form.get("senha", "")
        if (env_senha and senha == env_senha) or check_password_hash(_admin_senha_hash(), senha):
            session["admin"] = True
            return redirect(url_for("admin"))
        flash("Senha incorreta.", "erro")
        return render_template("admin_login.html")

    if not session.get("admin"):
        return render_template("admin_login.html")

    db = get_db()
    tentativas = db.execute(
        "SELECT * FROM tentativas_login ORDER BY id DESC"
    ).fetchall()
    usuarios = db.execute(
        "SELECT id, nome, email, tipo, criado_em FROM usuarios ORDER BY id"
    ).fetchall()
    empresas = db.execute(
        "SELECT * FROM empresas ORDER BY id"
    ).fetchall()
    reclamacoes = db.execute(
        """
        SELECT r.id, r.titulo, r.status, r.nota, r.criado_em,
               e.nome AS empresa_nome, u.nome AS consumidor_nome
        FROM reclamacoes r
        JOIN empresas e ON e.id = r.empresa_id
        JOIN usuarios u ON u.id = r.consumidor_id
        ORDER BY r.id DESC
        """
    ).fetchall()
    return render_template(
        "admin.html",
        tentativas=tentativas,
        usuarios=usuarios,
        empresas=empresas,
        reclamacoes=reclamacoes,
    )


@app.route("/admin/sair")
def admin_sair():
    session.pop("admin", None)
    return redirect(url_for("admin"))


# ---------------------------------------------------------------- consumidor

@app.route("/reclamar", methods=["GET", "POST"])
@app.route("/reclamar/<int:empresa_id>", methods=["GET", "POST"])
@login_obrigatorio(tipo="consumidor")
def nova_reclamacao(empresa_id=None):
    db = get_db()
    empresas = db.execute("SELECT * FROM empresas ORDER BY nome").fetchall()
    if request.method == "POST":
        empresa_id = request.form.get("empresa_id", type=int)
        titulo = request.form.get("titulo", "").strip()
        descricao = request.form.get("descricao", "").strip()

        erros = []
        empresa = None
        if empresa_id:
            empresa = db.execute(
                "SELECT * FROM empresas WHERE id = ?", (empresa_id,)
            ).fetchone()
        if empresa is None:
            erros.append("Selecione uma empresa válida.")
        if len(titulo) < 5:
            erros.append("O título deve ter pelo menos 5 caracteres.")
        if len(descricao) < 20:
            erros.append("Descreva o problema com pelo menos 20 caracteres.")

        if erros:
            for e in erros:
                flash(e, "erro")
            return render_template(
                "nova_reclamacao.html", empresas=empresas,
                empresa_id=empresa_id, form=request.form,
            )

        cur = db.execute(
            """
            INSERT INTO reclamacoes (consumidor_id, empresa_id, titulo, descricao)
            VALUES (?, ?, ?, ?)
            """,
            (session["usuario_id"], empresa_id, titulo, descricao),
        )
        db.commit()
        flash("Reclamação registrada com sucesso.", "sucesso")
        return redirect(url_for("ver_reclamacao", reclamacao_id=cur.lastrowid))

    return render_template(
        "nova_reclamacao.html", empresas=empresas, empresa_id=empresa_id, form={}
    )


@app.route("/minhas-reclamacoes")
@login_obrigatorio(tipo="consumidor")
def minhas_reclamacoes():
    reclamacoes = get_db().execute(
        """
        SELECT r.*, e.nome AS empresa_nome
        FROM reclamacoes r JOIN empresas e ON e.id = r.empresa_id
        WHERE r.consumidor_id = ? ORDER BY r.criado_em DESC
        """,
        (session["usuario_id"],),
    ).fetchall()
    return render_template("minhas_reclamacoes.html", reclamacoes=reclamacoes)


@app.route("/reclamacao/<int:reclamacao_id>/finalizar", methods=["POST"])
@login_obrigatorio(tipo="consumidor")
def finalizar_reclamacao(reclamacao_id):
    db = get_db()
    reclamacao = db.execute(
        "SELECT * FROM reclamacoes WHERE id = ?", (reclamacao_id,)
    ).fetchone()
    if reclamacao is None or reclamacao["consumidor_id"] != session["usuario_id"]:
        abort(403)
    if reclamacao["status"] != "respondida":
        flash("Essa reclamação não pode ser finalizada agora.", "erro")
        return redirect(url_for("ver_reclamacao", reclamacao_id=reclamacao_id))

    resolvida = request.form.get("resolvida") == "sim"
    nota = request.form.get("nota", type=int)
    if nota is None or not 1 <= nota <= 5:
        flash("Escolha uma nota de 1 a 5.", "erro")
        return redirect(url_for("ver_reclamacao", reclamacao_id=reclamacao_id))

    db.execute(
        "UPDATE reclamacoes SET status = ?, nota = ? WHERE id = ?",
        ("resolvida" if resolvida else "nao_resolvida", nota, reclamacao_id),
    )
    db.commit()
    flash("Avaliação registrada. Obrigado.", "sucesso")
    return redirect(url_for("ver_reclamacao", reclamacao_id=reclamacao_id))


# ---------------------------------------------------------------- respostas

@app.route("/reclamacao/<int:reclamacao_id>/responder", methods=["POST"])
@login_obrigatorio()
def responder(reclamacao_id):
    db = get_db()
    reclamacao = db.execute(
        "SELECT * FROM reclamacoes WHERE id = ?", (reclamacao_id,)
    ).fetchone()
    if reclamacao is None:
        abort(404)
    if reclamacao["status"] not in ("aberta", "respondida"):
        flash("Essa reclamação já foi finalizada.", "erro")
        return redirect(url_for("ver_reclamacao", reclamacao_id=reclamacao_id))

    usuario = usuario_logado()
    autorizado = False
    marca_respondida = False
    if usuario["tipo"] == "consumidor" and usuario["id"] == reclamacao["consumidor_id"]:
        autorizado = True
    elif usuario["tipo"] == "empresa":
        empresa = empresa_do_usuario(usuario["id"])
        if empresa and empresa["id"] == reclamacao["empresa_id"]:
            autorizado = True
            marca_respondida = True
    if not autorizado:
        abort(403)

    texto = request.form.get("texto", "").strip()
    if len(texto) < 2:
        flash("Escreva uma mensagem.", "erro")
        return redirect(url_for("ver_reclamacao", reclamacao_id=reclamacao_id))

    db.execute(
        "INSERT INTO respostas (reclamacao_id, autor_id, texto) VALUES (?, ?, ?)",
        (reclamacao_id, usuario["id"], texto),
    )
    if marca_respondida and reclamacao["status"] == "aberta":
        db.execute(
            "UPDATE reclamacoes SET status = 'respondida' WHERE id = ?",
            (reclamacao_id,),
        )
    db.commit()
    flash("Mensagem enviada.", "sucesso")
    return redirect(url_for("ver_reclamacao", reclamacao_id=reclamacao_id))


# ---------------------------------------------------------------- empresa

@app.route("/painel")
@login_obrigatorio(tipo="empresa")
def painel_empresa():
    empresa = empresa_do_usuario(session["usuario_id"])
    if empresa is None:
        abort(404)
    filtro = request.args.get("status", "").strip()
    db = get_db()
    sql = """
        SELECT r.*, u.nome AS consumidor_nome
        FROM reclamacoes r JOIN usuarios u ON u.id = r.consumidor_id
        WHERE r.empresa_id = ?
    """
    params = [empresa["id"]]
    if filtro in STATUS_LABELS:
        sql += " AND r.status = ?"
        params.append(filtro)
    sql += " ORDER BY r.criado_em DESC"
    reclamacoes = db.execute(sql, params).fetchall()
    return render_template(
        "painel_empresa.html", empresa=empresa, reclamacoes=reclamacoes,
        reputacao=reputacao_empresa(empresa["id"]), filtro=filtro,
    )


@app.errorhandler(404)
def nao_encontrado(e):
    return render_template("erro.html", codigo=404,
                           mensagem="Página não encontrada."), 404


@app.errorhandler(403)
def proibido(e):
    return render_template("erro.html", codigo=403,
                           mensagem="Você não tem permissão para isso."), 403


if __name__ == "__main__":
    init_db()
    app.run(debug=True, port=4044)
